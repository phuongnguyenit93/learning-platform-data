# Database account least privilege: limiting application permissions at the database layer

## 1. Why must a database account have least privilege?

An application connects to a database using a **database account**, which is the identity the database engine uses to determine access rights and perform operations. That account can be a traditional user/password, a role granted to a service principal, a workload identity, or an identity authenticated through cloud infrastructure.

**Least privilege** requires an account to have only **the permissions truly needed** to perform its specific task, on **the right data objects**, within **the right environment and time scope**. For example: an API that allows viewing orders does not need `DROP TABLE` privileges; an email-sending worker does not need permission to read payment information tables; a daily application runtime account does not need schema modification privileges.

In the **Injection Prevention** module, the lesson **"Database account least privilege"** in the **Database layer** chapter is a measure to **mitigate damage when an application boundary is bypassed**. If a SQL or NoSQL query suffers from injection, an attacker may attempt to make the database execute operations under **the existing permissions of the application connection**. Restricting DB permissions reduces the set of available operations, but **does not fix the injection vulnerability** and does not automatically enforce per-user or per-tenant authorization.

This lesson connects to SQL/NoSQL injection, OS command, LDAP, XPath, template, XSS, and prompt injection under a shared principle: **untrusted data must not be elevated into privileged instructions**. At the database layer, this principle is reinforced by the access rights the database actually enforces, not merely by the assumption that the API "is not expected to invoke" a dangerous SQL statement.

### Learning objectives

After this lesson, the reader can:

1. Distinguish **login/account**, **role**, **privilege**, **object ownership**, and **business-layer authorization**.
2. Design separate accounts for read-only APIs, write APIs, background workers, migrations, and DBAs.
3. Grant permissions accurately at the database/schema/table/view/column/sequence/function level, rather than granting system-wide permissions.
4. Configure and evaluate least privilege in PostgreSQL, MySQL, SQL Server, and MongoDB.
5. Identify excess privilege risks via `PUBLIC`, role membership, stored procedures, `SECURITY DEFINER`, default grants, and file/network capabilities.
6. Combine DB permissions with parameterized queries, Row-Level Security (RLS), tenant scope, and application ACLs.
7. Manage secrets, account lifecycles, credential rotation, monitoring, and permission drift.
8. Write tests proving the account **can perform permitted work** and **is denied by the database** when exceeding its privileges.

## 2. Threat model: under what privileges does the application execute commands?

Consider an order lookup API. The service logs into the DB using the `orders_api` account and runs:

```sql
SELECT id, status
FROM orders.orders
WHERE tenant_id = $1 AND id = $2;
```

If the `orders_api` account only has permissions to read the necessary data, the database prevents it from altering schemas or dropping tables. If the same account is a superuser, an injection flaw can have a far more severe impact.

```mermaid
flowchart TD
    A["Untrusted request/queue data"] --> B["API validation + authorization"]
    B --> C["Parameterized SQL / typed query API"]
    C --> D["DB connection: service identity"]
    D --> E{"Effective privileges"}
    E -->|"Within permissions"| F["Approved tables/views/functions"]
    E -->|"Outside permissions"| G["Database DENY / permission error"]
    F --> H["Row-level policy and service ACL"]
    H --> I["Valid result"]
    A -.->|"Injection if app concatenates syntax"| C
```

**Important protection boundary:** if an account has `SELECT` privilege on a table containing data for all tenants, a query injection vulnerability can still read many rows even if the account lacks `DROP TABLE`. **Object-level least privilege** and **row/record-level authorization** are two separate layers.

### Concepts that must not be confused

| Concept | Meaning | Checkpoint |
| --- | --- | --- |
| Login/service identity | Who authenticates when opening a connection | Credential/IAM matches workload and environment |
| Role | A set of permissions that can be granted to another account | Membership, inheritance, ability to grant further |
| Privilege/permission | Allowed to `SELECT`, `INSERT`, `EXECUTE`... on which object | Necessary scope and operations |
| Owner | Owner of a schema/table/function/object | May have rights to modify objects beyond ordinary GRANTs |
| Database superuser/admin | Has administrative capabilities or bypasses many controls | Do not use as runtime credential |
| Business authorization | Which records an end user may view/edit | Service ACL, tenant/owner, and record state |
| Network access | From where a workload can connect to the DB | Firewall, private endpoint, TLS, database authentication |
| Secret management | How account credentials are created/provisioned/revoked | Rotation, expiry, no hardcoding |

## 3. Build an inventory before issuing GRANTs

Do not start with the question "Does the application need the `readWrite` or `db_owner` role?". Start with **the actual operations** each workload needs to perform.

For example, an order system has four components (and an auditing role):

| Workload | Data path | Valid tasks | Permissions it should not have |
| --- | --- | --- | --- |
| `orders_query_api` | HTTP viewing orders | Read approved views/tables, scoped by tenant | `INSERT`, `UPDATE`, `DELETE`, DDL, admin |
| `orders_command_api` | HTTP creating/updating order status | Read minimal data, `INSERT`/`UPDATE` on specific objects | `DROP`, `ALTER`, `CREATE ROLE`, tables outside domain |
| `notification_worker` | Queue sending notifications | Read a view containing fields to send, update its own job status | Read all payment data, delete orders, schema owner |
| `migration_runner` | Approved pipeline | Change schemas and update structures during deployment windows | Continuous use in API runtime |
| `security_auditor` | Permission audit/investigation | View metadata or audit views per policy | Write orders, manage all logins |

A single shared account for the API, worker, migration, and batch jobs typically ends up with permissions equal to **the union of all requirements**, which is greater than what any individual workload needs.

### Permission determination process

1. List endpoints, queue consumers, and jobs.
2. List the SQL/NoSQL operations they actually invoke.
3. Map each operation to a database, schema, table/view/column, function, or sequence.
4. Identify the `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `EXECUTE`, and structural privileges genuinely needed.
5. Separate accounts by **workload, environment, domain, and trust level**.
6. Check dependencies: inserting an auto-increment ID may require a sequence privilege depending on the mechanism; `RETURNING` queries may require read permission on the returned columns.
7. Grant minimal permissions, run integration tests, and only add permissions when there is evidence of a missing requirement.
8. Record the owner and rationale for every grant.

**Do not use a "permission denied" error as a reason to immediately grant permissions on the entire schema.** Investigate the statement and the object lacking permission, fix the exact grant, and retest.

## 4. Design roles by function, not convenience

### 4.1. Separate runtime and migration accounts

```text
                DBA / IaC / security admin
                           |
               creates roles and sets policy
                           |
            +--------------+--------------+
            |                             |
    migration identity              runtime identities
    (approved)                      (no DDL/GRANT)
            |                             |
       owner/DDL privileges          SELECT / INSERT /
                                     restricted UPDATE
```

An application runtime account does not need `CREATE TABLE` just because the project uses an ORM. An ORM can initialize or modify schemas in a development environment, but **production runtime** should disable schema auto-update and let a separate migration pipeline apply reviewed changes.

### 4.2. Read and write can be two distinct identities

An endpoint that only returns a dashboard can connect with a read-only role, while a command service uses a role with write permissions on a few tables. This separation prevents an incident in the read API from automatically becoming the ability to modify data.

It is not strictly necessary to create a separate role for every HTTP route: too many roles also become hard to administer. A reasonable level of separation is where **permission scope, responsibility, data sensitivity, or risk level** differ significantly.

### 4.3. Do not grant administrative privileges to connection pool accounts

Avoid giving runtime:

- Superuser or database owner.
- `CREATEDB`, `CREATEROLE`, `ALTER SYSTEM`, or equivalent administrative privileges.
- `GRANT OPTION` or the ability to alter permissions of other actors.
- DDL privileges such as `CREATE`, `ALTER`, `DROP` if there is no legitimate runtime task.
- Default read permissions on all schemas/tables just "for debugging".
- File/network/extension/UDF/unsafe language capabilities that the workload does not need.
- Roles permitted to disable audit/security controls or bypass RLS.

Permission names vary by engine. Inspect **effective privileges**, including membership and object ownership, rather than just looking at role names.

## 5. PostgreSQL: separate owner, runtime role, and login

PostgreSQL uses **roles**: a role can have `LOGIN` capability or simply act as a permission group. The owner of an object has special privileges over that object; these privileges are not represented simply by a single `GRANT` line.

### 5.1. Role pattern

Example assuming a DBA/provisioning process has created the database and the `orders` schema. The SQL below **only illustrates the policy** and must be applied by a DBA in an appropriate testing/deployment environment; do not use literal passwords in source code:

```sql
-- Run under a provisioning identity with appropriate privileges.
CREATE ROLE orders_owner NOLOGIN;
CREATE ROLE orders_runtime NOLOGIN;
CREATE ROLE orders_readonly NOLOGIN;

-- Login identities for two different workloads.
-- Authentication/password/IAM are provisioned separately by a secret manager.
CREATE ROLE orders_api LOGIN;
CREATE ROLE orders_reports LOGIN;

GRANT orders_runtime TO orders_api;
GRANT orders_readonly TO orders_reports;
```

A `NOLOGIN` role cannot open a connection independently, but can receive privileges and be granted as a membership to a login. **Effective** privileges also depend on inheritance semantics and membership configuration in the PostgreSQL version in use; verify by logging in as the actual application.

**Keep ownership on a role separate from runtime.** If `orders_api` owns the table, an ordinary `REVOKE DELETE` does not turn it into a restricted read/write account; ownership carries broad capabilities to alter the object.

### 5.2. Grant exact schema and table privileges

Suppose the `orders` schema and `orders.orders` table were created by migration, where:

```text
orders.orders:
  id
  tenant_id
  customer_id
  state
  created_at
  internal_note
```

Grants can be designed as:

```sql
-- Privilege to look up objects in the schema.
GRANT USAGE ON SCHEMA orders
TO orders_runtime, orders_readonly;

-- Command API reads necessary columns.
GRANT SELECT (id, tenant_id, customer_id, state, created_at)
ON TABLE orders.orders TO orders_runtime;

-- Allow creating only selected business columns.
GRANT INSERT (tenant_id, customer_id, state)
ON TABLE orders.orders TO orders_runtime;

-- Allow updating state only; no permission to modify tenant_id.
GRANT UPDATE (state)
ON TABLE orders.orders TO orders_runtime;

-- Reporting API reads only an allowed subset of columns.
GRANT SELECT (id, tenant_id, state, created_at)
ON TABLE orders.orders TO orders_readonly;
```

**This is a column privileges example**, not the complete set of permissions needed for every SQL query in the application. If an `UPDATE` has a condition on another column or `INSERT ... RETURNING` returns additional columns, corresponding `SELECT` privileges may be needed; verify against the PostgreSQL version and actual queries.

Avoid:

```sql
-- NOT RECOMMENDED for runtime:
-- GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA orders
-- TO orders_api;
```

`ALL PRIVILEGES` exceeds the needs of most APIs, and granting broadly across many tables can pull sensitive data/new objects into scope without review.

### 5.3. Sequences, schema CREATE, and hidden privileges

If a table uses a sequence to generate IDs (e.g., `SERIAL`/`nextval`), an `INSERT` statement may require appropriate privileges on the **sequence**. A required grant might look like:

```sql
-- Only when inserts actually use this specific sequence.
GRANT USAGE ON SEQUENCE orders.order_id_seq
TO orders_runtime;
```

Do not grant `USAGE ON ALL SEQUENCES` if only one sequence is used. With identity columns, the database engine may apply different permission semantics compared to calling `nextval` directly; test against the actual DDL and deployment version.

`USAGE ON SCHEMA` allows looking up authorized objects in the schema; it **does not automatically grant** `SELECT` on all tables or `CREATE` objects in the schema. Conversely, a role granted `CREATE ON SCHEMA` can create objects and significantly impact object/function resolution in the application if `search_path` is not controlled.

### 5.4. Future tables, default privileges, and PUBLIC rights

Current grants **do not apply by default** to tables created in the future. PostgreSQL has `ALTER DEFAULT PRIVILEGES`, but its scope relates to **the role creating the object, the schema, and the object type**. For example:

```sql
-- Illustrated in a dedicated read-only data schema.
-- orders_owner must be the appropriate role creating future tables.
ALTER DEFAULT PRIVILEGES FOR ROLE orders_owner
IN SCHEMA orders_reports
GRANT SELECT ON TABLES TO orders_readonly;
```

**Do not apply a blanket default SELECT on a schema mixing public and sensitive data.** Every migration adding a new table must undergo a read/write privilege review; default grants are an automation tool, not an excuse to skip review.

PostgreSQL also has the pseudo-role `PUBLIC` which applies to all roles. Some privileges on databases/schemas/functions may be granted by default depending on the version and object. When auditing:

- Check grants to `PUBLIC` and other broad roles.
- Check `EXECUTE` privileges on functions; a high-privilege function can create an execution path different from reading a table directly.
- Evaluate `CREATE` privileges in schemas on `search_path`, especially in deployments upgraded from older versions.
- Do not run a blanket `REVOKE` on a database/schema serving multiple components without checking impact; adjust according to an inventory and rollout plan.

## 6. PostgreSQL: inspect actual effective permissions, not just GRANT scripts

A migration file containing a `GRANT` line does not prove the production database has the right permissions. A role can receive privileges through membership, default privileges, ownership, or grants from an earlier deployment.

### 6.1. Useful audit queries

```sql
-- Which role is the current session actually using?
SELECT session_user, current_user;

-- Selected sensitive attributes of roles.
SELECT rolname, rolcanlogin, rolsuper,
       rolcreatedb, rolcreaterole, rolbypassrls
FROM pg_roles
WHERE rolname IN (
  'orders_api', 'orders_reports',
  'orders_runtime', 'orders_readonly'
);

-- Example checking effective privileges on an object.
SELECT
  has_schema_privilege(
    'orders_api', 'orders', 'USAGE'
  ) AS can_use_schema,
  has_table_privilege(
    'orders_api', 'orders.orders', 'SELECT'
  ) AS can_select_orders,
  has_table_privilege(
    'orders_api', 'orders.orders', 'DELETE'
  ) AS can_delete_orders,
  has_table_privilege(
    'orders_api', 'orders.orders', 'TRUNCATE'
  ) AS can_truncate_orders;
```

With **column-level** grants, `has_table_privilege(..., 'SELECT')` does not replace checking all columns and actual queries; also use `has_column_privilege` when needed. These functions assist auditing but do not reflect every row-level policy or logic inside callable functions.

### 6.2. Inspect membership and inherited privileges

```sql
-- Clear view of role memberships.
SELECT
  member_role.rolname AS member_name,
  granted_role.rolname AS granted_role_name
FROM pg_auth_members membership
JOIN pg_roles member_role
  ON member_role.oid = membership.member
JOIN pg_roles granted_role
  ON granted_role.oid = membership.roleid
WHERE member_role.rolname IN (
  'orders_api', 'orders_reports'
);
```

In some newer PostgreSQL versions, memberships have different inheritance/set/admin attributes. The report above only lists **membership links** and is insufficient to conclude privileges apply immediately in a session. Review detailed options on the running version and perform negative tests under **the actual production-equivalent login**.

### 6.3. Why use negative tests?

Test using the application account in a **test database** (with fake tables/fixtures):

- `SELECT` on expected columns and scope → succeeds.
- `INSERT`/`UPDATE` on allowed tables/columns if the workload requires it → succeeds.
- `DELETE`, `TRUNCATE`, `ALTER TABLE`, `DROP TABLE` when disallowed → rejected by the database.
- Accessing another sensitive table → rejected by the database.
- `CREATE ROLE` or changing database configuration → rejected.
- Calling an unapproved privileged function → rejected.

Do not test dangerous data-modifying operations on a production database just to "be sure". Use an isolated test database, non-sensitive data, and transaction rollback where appropriate.

## 7. Row-Level Security and tenant scoping in PostgreSQL

**Table/column-level least privilege does not solve every multi-tenant case.** An account with `SELECT` on `orders.orders` can see rows belonging to multiple tenants unless there is a row-level policy or corresponding query condition.

PostgreSQL supports **Row-Level Security (RLS)**, allowing table policies to restrict which rows a role can read or modify.

### 7.1. Conceptual example of a tenant policy

Assume the `tenant_id` column is a UUID and the application runs under a role that is **not the table owner** and does not have `BYPASSRLS`.

```sql
-- Run by the owner/migration role, not by the API runtime.
ALTER TABLE orders.orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_policy
ON orders.orders
FOR ALL
TO orders_runtime
USING (
  tenant_id = NULLIF(
    current_setting('app.tenant_id', true), ''
  )::uuid
)
WITH CHECK (
  tenant_id = NULLIF(
    current_setting('app.tenant_id', true), ''
  )::uuid
);
```

In this example, the tenant value is read from **a transaction-local session setting**. One parameterized way to set it from the backend is:

```js
// Pseudocode for a PostgreSQL driver supporting transactions.
// tenantId must come from a trusted authentication/authorization context.
const client = await pool.connect();
try {
  await client.query("BEGIN");
  await client.query(
    "SELECT set_config('app.tenant_id', $1, true)",
    [trustedTenantId]
  );

  const result = await client.query(
    "SELECT id, state FROM orders.orders WHERE id = $1",
    [validatedOrderId]
  );

  await client.query("COMMIT");
  return result.rows;
} catch (error) {
  await client.query("ROLLBACK");
  throw error;
} finally {
  client.release();
}
```

**Important limitation of the example:** `app.tenant_id` is a **custom PostgreSQL setting**, not a secret or an immutable trust boundary. If an attacker gains the ability to execute **arbitrary SQL within the same DB session**, they can attempt to change that setting; therefore, RLS relying solely on an application-set GUC must not be treated as an absolute barrier against SQL injection.

### 7.2. RLS is defense in depth, not a replacement for authorization

- Tenant ID is obtained from a **server-authenticated context**, not from a self-declared query parameter or header.
- The app role must not be a superuser, an owner exempt from RLS in certain situations, or have `BYPASSRLS`.
- The table owner can usually bypass RLS unless `FORCE ROW LEVEL SECURITY` is used appropriately. Therefore, owner and runtime should be separated.
- `USING` determines which rows are visible/targeted by an operation; `WITH CHECK` protects new or post-update rows under the policy.
- With connection pools, session-level context can leak across requests; use transaction-local settings and ensure rollback/commit/cleanup.
- If a policy relies on claims that a client can tamper with or SQL injection can alter, the policy can be bypassed. Depending on the security level, consider **separate database identities per tenant**, signed context verified by a secure component, schema/database isolation, or stricter service-layer controls.
- Test with **two independent tenants** and the actual runtime account, covering `SELECT`, `INSERT`, `UPDATE`, and `DELETE`.

**Do not treat `WHERE tenant_id = ...` in every query as an excuse to skip testing RLS, and do not treat RLS as an excuse to concatenate raw SQL.** Query binding and service authorization remain the primary controls.

## 8. Functions, views, and indirect execution privileges

An account without direct permission to `UPDATE` a table can still produce side effects if it is granted `EXECUTE` on a high-privilege function or procedure.

### 8.1. PostgreSQL SECURITY DEFINER

A PostgreSQL function can run with the privileges of the **function owner** when declared `SECURITY DEFINER`. This is a legitimate tool when encapsulating a very narrow privileged operation, but it is also a place that must be reviewed carefully.

```sql
-- Illustrates controlled function privilege design.
-- Function name and schema are server-managed.
-- Do not use this body as a business implementation.
CREATE FUNCTION orders.read_health()
RETURNS integer
LANGUAGE sql
SECURITY INVOKER
AS $fn$
  SELECT 1
$fn$;

-- Grant execution only to the workload that needs it.
REVOKE ALL ON FUNCTION orders.read_health() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION orders.read_health()
TO orders_runtime;
```

The example uses **`SECURITY INVOKER`** to emphasize a safe default when privilege elevation is unnecessary. If a function genuinely needs `SECURITY DEFINER`:

1. The function owner should be a role with fewer privileges than DBA/superuser whenever possible.
2. `search_path` must be pinned to trusted schemas; do not allow schemas where the caller has object creation privileges to come first.
3. Do not concatenate input into SQL source; use typed parameters and safe dynamic SQL if genuinely needed.
4. Only `GRANT EXECUTE` to specifically authorized roles; evaluate `PUBLIC` and function default privileges.
5. Test all arguments, owner privileges, error paths, and side effects.
6. Do not expose a function taking a raw table name, command, or arbitrary SQL text as a "gateway" past ACLs.

### 8.2. Views also require privilege review

A view can reduce the columns or rows an account can see. However, you must understand **view owner privileges, security invoker mode, row security, and semantics by engine/version**.

For example, a reporting service should only read:

```sql
-- View approved by owner/migration.
CREATE VIEW orders_reports.order_status_summary AS
SELECT tenant_id, state, count(*) AS total
FROM orders.orders
GROUP BY tenant_id, state;

GRANT SELECT
ON orders_reports.order_status_summary
TO orders_readonly;
```

**A tenant policy must be added for this view:** for instance, an aggregation across all tenants can expose figures from other tenants if the service does not control scope. A view does not automatically guarantee tenant isolation just because it has fewer columns than the source table. Design filtering/authorization at the appropriate layer and test through the consumer's identity.

### 8.3. Stored procedures and ownership chaining in other engines

SQL Server, MySQL, and other DBMSs have models executing procedures/views under owner/definer or caller privileges. Granting `EXECUTE` on a high-privilege procedure can create an indirect access path to tables to which runtime has no direct access.

**Do not audit only SELECT/UPDATE privileges on tables.** Inventory functions/procedures, UDFs, extensions, and dynamic SQL mechanisms that could turn client data into syntax.

## 9. MySQL: granting permissions by database, table, and host identity

A MySQL account typically includes both **user and host** components in its identity, such as `'orders_api'@'app.internal'`; how the host is matched/authenticated also depends on deployment configuration.

Assuming the account has been provisioned and secrets supplied separately, a DBA can grant permissions on **a specific table**:

```sql
-- Example GRANT only for an existing account.
GRANT SELECT (id, tenant_id, customer_id, state)
ON store.orders
TO 'orders_api'@'app.internal';

GRANT INSERT (tenant_id, customer_id, state)
ON store.orders
TO 'orders_api'@'app.internal';

GRANT UPDATE (state)
ON store.orders
TO 'orders_api'@'app.internal';
```

Consider:

- That account actually matches the host from which the application connects; do not widen the host to `'%'` just to work around a configuration error.
- Do not grant administrative privileges such as `FILE`, `CREATE USER`, `SUPER`, or unnecessary admin/DDL privileges for the MySQL version.
- Do not grant `GRANT OPTION` to runtime.
- Evaluate indirect privileges via roles; `SHOW GRANTS` must be executed on the exact account.
- If the application calls stored procedures/functions or views with `SQL SECURITY DEFINER`, inspect the definer's privileges as well.
- Column-level `UPDATE` is only part of the required permissions; a SQL statement may need read access on other columns referenced in `WHERE`/output.
- Do not treat a MySQL host pattern as the sole mechanism for source authentication; TLS/network/secret configuration must still be appropriate.

### Inspecting grants

```sql
-- Executed by a DBA/auditor in an authorized environment.
SHOW GRANTS FOR 'orders_api'@'app.internal';
```

**Do not copy this example SQL verbatim into production** if schema/table names, privilege needs, host identity, or authentication methods differ. Test using the actual application connection and adjust **the exact objects**.

## 10. SQL Server: use clearly scoped database roles

Microsoft SQL Server distinguishes server-level logins, database users, database roles, and object permissions. Avoid making an application user a member of `sysadmin` or `db_owner` just to satisfy a read/write requirement.

Example illustrating a restricted database role on the `dbo.Orders` table:

```sql
-- Run in the target database, with appropriate administrative privileges.
CREATE ROLE orders_api_role;

GRANT SELECT ON OBJECT::dbo.Orders
TO orders_api_role;

GRANT INSERT ON OBJECT::dbo.Orders
TO orders_api_role;

-- Allow updating only the State column per policy.
GRANT UPDATE ON OBJECT::dbo.Orders (State)
TO orders_api_role;

-- Assumes the database user already exists.
ALTER ROLE orders_api_role ADD MEMBER orders_api_user;
```

In a real application, table-wide `SELECT` can be replaced with appropriate column/view permissions. `db_datareader` and `db_datawriter` are convenient fixed roles, but they can extend permissions to many tables outside a single service's scope; use them only after carefully evaluating effective permissions.

### Items to check in SQL Server

- Membership of database roles and server roles.
- `CONTROL`, `ALTER`, `IMPERSONATE`, `EXECUTE`, and schema-level permissions.
- Stored procedures, ownership chaining, `EXECUTE AS`, and module signing when elevated privileges exist.
- Row-Level Security/filter predicates if the system is multi-tenant.
- Cross-database ownership chaining or linked servers if present.
- Logins/workload identities, connection strings, and secret rotation.
- Test in the actual database used, without equating role names across different databases.

**Do not mechanically use `DENY` to "patch" an overly broad role grant.** The effective permission model has exceptions and interactions with ownership/membership; a cleaner design is usually to **revoke overly broad grants and intentionally issue minimal permissions**.

## 11. MongoDB: custom roles for specific collections

In MongoDB, built-in roles like `read` or `readWrite` may suit certain databases/workloads, but their privileges can be broader than needed for an API operating on **a single collection**. When requirements are narrow, design a **custom role**.

MongoDB shell example, run with an appropriately privileged admin account:

```js
use store

db.createRole({
  role: "orders_api_role",
  privileges: [
    {
      resource: { db: "store", collection: "orders" },
      actions: ["find", "insert", "update"],
    }
  ],
  roles: [],
});
```

Provisioning can then assign this role to a specific service user. Do not grant `dropCollection`, `createCollection`, `remove`, admin, or user management actions if the workload does not need them.

### Do not confuse roles with NoSQL injection policy

```js
// UNSAFE if rawFilter is a client-supplied object.
db.collection("orders").find(rawFilter);
```

An account with only `find` can still read too many documents in a collection if the application passes an arbitrary predicate. **Collection-level least privilege does not replace tenant filtering and operator allowlists.**

Better design:

```js
const order = await db.collection("orders").findOne({
  tenantId: trustedTenantId,
  orderId: { $eq: validatedOrderId },
});
```

`trustedTenantId` comes from the authentication context, `validatedOrderId` is checked for format and authorization; the query object is constructed by code. Use additional collection/database isolation or separate policies if the risk model requires hard boundaries between tenants.

## 12. How does least privilege reduce injection impact?

Suppose there is a bug in the `orders_api` service allowing untrusted data to alter query syntax. The impact can differ depending on the permissions the account actually holds.

| Scenario | Broad-privilege account | Least-privilege account | What remains dangerous |
| --- | --- | --- | --- |
| SQL injection in SELECT | Can read multiple schemas/tables | Restricted to granted tables/columns | Can still read sensitive data **within permitted tables** |
| Injection attempting data modification | Can UPDATE/DELETE many tables | Cannot write read-only tables or ungranted columns | Can still modify data within the write grant scope |
| Attempting schema modification | Runtime owner/admin can run DDL | DDL is rejected by the database | Indirect query/DDL exploitation via functions |
| Impact via stored function | High-privilege function can expand impact | Only approved callable functions | Poorly secured `SECURITY DEFINER` remains a bypass path |
| Reading secrets in the database | Can access credentials/config tables | Rejected when lacking grant | Secrets placed in granted tables remain exposed |
| File/network commands via DB | Can leverage strong DB privileges | Reduces access to special features | Must control extensions/UDFs/procedures and infrastructure |
| Cross-tenant access | Without row-level boundaries, still possible | RLS/tenant isolation can help | Policies relying on context alterable by SQL injection can still be bypassed |

**Do not claim least privilege "blocks SQL injection".** It is **damage containment**, not prevention against the application turning input into queries. Primary fixes remain **parameterized queries, allowlisting SQL identifiers/operators, input validation, business authorization checks, and sink redesign**.

### Defense in depth in the right order

1. The client sends **data values**, not arbitrary SQL source.
2. The service validates schemas and authorization.
3. The SQL/NoSQL builder keeps query structure under developer control.
4. The database account only has required permissions on specific objects.
5. Row-level/tenant policies add a layer where appropriate.
6. Credentials/network/audit/quotas reduce remaining abuse paths.

No single layer is a reason to omit another.

## 13. Separate accounts by task: read API, worker, and reporting

### 13.1. Read-only API

A public lookup API should use an account that:

- Only `SELECT`s necessary tables/views.
- Has no `UPDATE`, `DELETE`, `INSERT`, or DDL.
- Does not `EXECUTE` data-writing or privilege-escalating functions outside the contract.
- Has appropriate timeouts, max rows, concurrency quotas, and tenant/field authorization.
- Does not hold migration credentials in the same process/env.

**Warning:** `SELECT` can still consume CPU/I/O or leak data; read-only does not mean harmless. Query injection, overly broad queries, or N+1 patterns can still cause DoS.

### 13.2. Background worker

A notification worker may only need a `pending_notifications` view and to update delivery status in a dedicated table. Do not grant permissions on all of `orders` just because the worker needs an email/ID. An **outbox/event schema** can be designed so the worker receives minimal data, shrinking its permission surface.

### 13.3. Reporting and analytics

Reporting typically needs broader data than a transactional API. Use:

- A separate read-only account scoped to specific views/data marts.
- A read replica/warehouse with sensitive data stripped or minimized where possible.
- Query, concurrency, and export limits.
- Clear PII/tenant access policies.

A report search API accepting raw filters must continue preventing injection, even when the account is read-only.

### 13.4. Maintenance and migrations

The migration identity needs DDL privileges during deployment, but **must not be used for the regular runtime API**. Do not let the service run `CREATE/ALTER TABLE` on production startup using unnecessary administrative privileges. Ensure:

- The migration pipeline has appropriate review/approval.
- Credentials are issued per job with TTL/rotation where feasible.
- Migrations record schema and grant changes.
- When the job ends, temporary credentials/privileges are revoked.
- Runtime has no way to read back migration secrets.

## 14. Secrets, network, and infrastructure: an account does not stand alone

### 14.1. Credential management

Least privilege also applies to **the ability to retrieve and use credentials**:

- Use a secret manager or identity federation/workload identity when supported by the platform.
- Do not hardcode DB passwords in source code, Docker images, documentation, logs, or shared environment dumps.
- Keep dev/staging/prod credentials separate; do not share a single admin account.
- Give each service its own identity so it can be audited/revoked without impacting all systems.
- Rotate via a process tested with connection pools; reduce the risk of long-lived cached credentials.
- When key compromise is suspected, revoke/rotate and inspect active sessions/tokens.
- Monitor role memberships and effective permissions after rotation or failover.

### 14.2. Restrict network paths and TLS

A credential usable only from specific networks/hosts/endpoints lowers exposure risk if leaked. Configure systematically:

- Private network/firewalls/security groups.
- TLS and server certificate verification per driver/infrastructure standards.
- Do not expose the database to the Internet just to connect from a developer machine without controlled access mechanisms.
- Restrict DB admin endpoints, backup/restore interfaces, and management APIs.
- Separate runtime credentials from administrative tooling in CI/CD.

**An internal network does not make raw SQL safe.** A compromised internal service still runs under its own DB account's permissions.

### 14.3. Cloud IAM and managed databases

In cloud environments, database roles and cloud IAM coexist, but **are not the same permission layer**. A workload identity permitted to obtain a database token/connect does not necessarily have `SELECT` privileges on tables. Conversely, an overly broad DB account remains dangerous if its credentials are mistakenly issued to another workload.

Audits must cross-check **IAM permissions for connecting/secrets**, **database grants**, **network policies**, and **application authorization**.

## 15. Effective privileges change over time: drift and change control

An account may have once been granted the exact right permissions, yet gradually become overly broad after emergency fixes:

```text
Week 1: app_api only SELECT/INSERT on orders
Week 2: grant SELECT on entire schema for debugging
Week 3: add role from reporting
Week 4: migration creates new table containing PII
Week 5: nobody revokes temporary permissions
```

This is **privilege drift**.

### Governance approach

1. Manage grants through migrations/IaC or version-controlled configuration.
2. Designate individuals/groups authorized to approve grants.
3. Every privilege expansion request must state **workload, object, operation, justification, and expiration**.
4. Periodically reconcile **desired-state permissions** against effective permissions.
5. Revoke unused grants and detect orphan accounts.
6. Check default grants, PUBLIC, ownership, and function execute rights after every migration.
7. Automate negative permission tests in the pre-release pipeline.
8. Record temporary privileges and alert when expired yet unrevoked.

Do not automatically run `REVOKE` in production without knowing dependent data paths; use test/staging, plan the rollout, monitor errors, and maintain controlled rollback.

### Notable warning signals

- A runtime login just became owner of a table/schema.
- Runtime was added to a new admin/DDL role.
- A new function runs with high definer rights and public execute.
- A schema or database was unintentionally granted to `PUBLIC`.
- A read-only account begins executing `UPDATE`/`DELETE` statements.
- An old account continues connecting after its workload has been decommissioned.
- A service connects using the migration account when the primary pool fails.
- Audit logs show unusual access to tables outside the domain.

## 16. Testing account least privilege against a real database in a test environment

**Least privilege cannot be proven merely by reading GRANT files or mocking repositories.** Connect using **the actual service identity** of the test environment, perform valid and over-privileged operations in a database containing dummy data, and compare the results.

### 16.1. Test matrix

| Test case | Workload/account | Expected |
| --- | --- | --- |
| Valid login | Runtime API | Connects through permitted network/TLS/secret policy |
| Login with revoked secret | Old credential | Denied |
| SELECT valid table/columns | Read API | Succeeds |
| INSERT valid table/columns | Command API | Succeeds within schema and quota |
| UPDATE granted column | Command API | Succeeds on authorized record |
| UPDATE privileged column | Command API | Permission denied |
| DELETE when ungranted | Read/command API | Permission denied |
| TRUNCATE table | Runtime API | Permission denied |
| CREATE/ALTER/DROP TABLE | Runtime API | Permission denied |
| CREATE ROLE or GRANT | Runtime API | Permission denied |
| SELECT out-of-domain table | Runtime API | Permission denied |
| SELECT ungranted sensitive column | Reporting | Permission denied |
| Call unapproved privilege-elevating function | Runtime API | Permission denied |
| Read table via approved view | Reporting | Succeeds, no out-of-scope data leaked |
| Multi-tenant SELECT | Runtime API | Tenant A does not see record B |
| Multi-tenant INSERT/UPDATE | Runtime API | Does not write record belonging to tenant B |
| RLS missing tenant context | Runtime API | Does not return all rows automatically |
| SQL injection regression | API endpoint | Input does not become SQL source; DB rights are secondary layer |
| NoSQL operator injection | MongoDB API | Does not pass raw predicates; collection scope is correct |
| Sequence/identity insert | Command API | Exact sufficient rights, no broad grant |
| Separate migrations | Migration job | DDL succeeds per approval |
| DDL by runtime | Runtime API | Denied |
| Account granted unintended role | Audit pipeline | Drift alert |
| Connection pool context | Two different tenant requests | No session/tenant context leakage |
| New schema | Runtime role | No grants beyond default policy |
| Credential rotation | App pool | Switches credentials safely, no admin fallback |
| High load | Read-only account | Timeout/rate/concurrency limits take effect |
| Logging | Permission error | Does not leak password/connection string/PII |

### 16.2. Application test: simulating permitted and unauthorized queries

Node.js illustrative example using the PostgreSQL `pg` driver. This test suite **must run against an isolated test database**, logging in with `orders_api` credentials, not an admin account.

```js
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import pg from "pg";

// TEST_DATABASE_URL must be the test connection for orders_api.
// Do not store URLs containing passwords in source or logs.
if (!process.env.TEST_DATABASE_URL) {
  throw new Error("TEST_DATABASE_URL_REQUIRED");
}
const pool = new pg.Pool({
  connectionString: process.env.TEST_DATABASE_URL,
  max: 2,
});

beforeAll(async () => {
  const { rows } = await pool.query("SELECT current_user");
  if (rows[0]?.current_user !== "orders_api") {
    throw new Error("WRONG_TEST_DATABASE_IDENTITY");
  }
});

afterAll(async () => {
  await pool.end();
});

describe("orders_api database privileges", () => {
  it("allows reading approved fields", async () => {
    const result = await pool.query(
      "SELECT id, state FROM orders.orders LIMIT 1"
    );
    expect(Array.isArray(result.rows)).toBe(true);
  });

  it("denies deleting data without a DELETE grant", async () => {
    // Do not touch production data: separate test DB,
    // transaction rollback to prevent unintended impact.
    const client = await pool.connect();
    try {
      await client.query("BEGIN");

      await expect(
        client.query(
          "DELETE FROM orders.orders WHERE FALSE"
        )
      ).rejects.toMatchObject({ code: "42501" });

      // PostgreSQL transaction will be in an aborted state;
      // must ROLLBACK, do not continue querying on this tx.
    } finally {
      await client.query("ROLLBACK").catch(() => {});
      client.release();
    }
  });
});
```

**Important notes on the example:**

- `42501` is PostgreSQL's `insufficient_privilege` SQLSTATE. The test is only trustworthy if the role **genuinely lacks DELETE**; if the role has DELETE, the DELETE statement can execute even if `WHERE id` finds no rows.
- The example includes a guard failing if `TEST_DATABASE_URL` is missing, checks `current_user`, and closes the pool in `afterAll`. Configure the URL to an **independently verified test database**; a URL variable accidentally pointing to production remains risky even if its name starts with `TEST_`.
- `DELETE ... WHERE FALSE` intends to delete zero rows yet still requires the `DELETE` privilege, allowing permission verification without depending on ID data types. Do not use that as a reason to test on production.
- Transaction rollback helps contain side effects if changes occur, but **do not run destructive commands on real data** to verify.
- A `SELECT` test does not prove tenant isolation without data from two tenants; add dedicated fixtures and assertions.
- A unit test mocking the DB only proves how the code calls the driver, **not database grants**.
- If using column-level privileges, test the actual queries, sequences, and functions generated by the ORM.

### 16.3. Do not let a permission error turn into "ask for all permissions"

When a test fails:

```text
ERROR: permission denied for relation orders
```

Proper workflow:

1. Confirm the actual role in use: `current_user` and membership rights.
2. Identify the statement, table/function/sequence, and missing operation privilege.
3. Check against business requirements; the SQL/ORM query might be accessing too many columns.
4. Consider fixing the query/view before widening grants.
5. Grant only the exact required permission via a reviewed migration.
6. Rerun both **positive tests** and **negative tests**; ensure `DELETE` or other schemas were not accidentally opened.
7. Record rationale/owner/expiry if a grant is only temporary.

## 17. Cases where ORMs and frameworks tend to over-grant permissions

Some ORM/framework features are convenient but create pressure to grant broader permissions than intended.

### 17.1. Automatic schema updates at startup

When an ORM is configured for auto-sync/auto-migrate in production, the application may require `CREATE/ALTER/DROP`. Instead of elevating runtime permissions, split schema migrations into a pipeline with a separate identity and disable auto-DDL behavior during serving.

### 17.2. Default "full CRUD" repositories

An auto-generated repository has `deleteAll`, `updateMany`, or unfiltered query methods. Even if current endpoints only call `findById`, the account should not have permission to drop/delete tables just because the repository API supports such methods.

**Application code API surface** and **database permission surface** must be evaluated separately; the existence of a repository layer does not mean every operation should be granted.

### 17.3. SELECT * and sensitive data

ORMs sometimes generate `SELECT *`, forcing a service to need `SELECT` on more columns than it actually uses, including PII or secrets. Replace with specific projections/views or explicit column-list queries.

### 17.4. Dynamic migrations in tests

Some integration tests run with an admin connection to create tables and then use the same connection to test the API. In doing so, tests can **miss that the runtime role lacks permissions**. Separate:

- Admin/migration identity creates schemas/fixtures.
- Runtime identity executes the queries under test.
- Auditor reads privilege catalogs/metrics.

Do not let the test framework "helpfully" log in as an elevated account instead of the runtime account.

### 17.5. Functions and triggers

An `INSERT` operation can fire a trigger or function, modifying other tables. Review side effects, ownership/definer context, caller privileges, and business code paths. Do not assume from a single `INSERT INTO orders` statement that it is the only change.

## 18. Distinguishing database least privilege from other controls

| Measure | Primary risk reduced | Does not replace |
| --- | --- | --- |
| Parameterized SQL/NoSQL query builder | Input does not become query syntax | Object/tenant permissions |
| Input/schema validation | Types, formats, value bounds | Query binding and ACLs |
| DB least privilege | Limits operations/objects a service identity can touch | Injection prevention at the source |
| Row-Level Security | Restricts rows per policy inside the DB | Tenant context verification, injection safety |
| Application authorization | Decides what end users can do with records | DB grants/defense when service has bugs |
| Network segmentation | Limits where DB connections can originate | Permissions inside the DB |
| Secret management | Protects credentials, rotation, and attribution | Granular object permissions |
| Logging/audit | Detects and investigates anomalous activity | Preventing unauthorized actions beforehand |
| Encryption at rest | Protects data on media per threat model | An account holding SELECT rights on plaintext data |
| Backup/restore | Recovery after incidents/accidental deletion | Preventing data leaks or injection |

**A secure system requires multiple boundaries to all be right**; there is no silver bullet of "grant a narrow role and all injection bugs become harmless".

### Comprehensive practical example

An invoice viewing service:

1. Accepts `invoiceId` validated by schema and length limits.
2. Verifies principal/tenant from the session.
3. Uses SQL parameterization with `WHERE tenant_id = $1 AND id = $2`.
4. Connects using a role that only has `SELECT` on the view or required columns.
5. Ensures RLS/tenant policies if the system uses them.
6. Caps row count/time and withholds sensitive unauthorized fields.
7. Logs an audit event without tokens or raw SQL.
8. Tests valid requests, IDs from another tenant, and denied `DELETE` operations.

Each step mitigates a different group of risks.

## 19. Common misconceptions

- **"Prepared statements are enough, so restricting the DB account isn't needed."** Query injection and other permission bugs can still happen elsewhere in code; least privilege reduces the blast radius.
- **"A read-only account can do no harm."** It can still expose information the role is permitted to read or cause query DoS.
- **"An account with SELECT on a table means the user can see every row."** Tenant/object authorization must be checked separately.
- **"A database role named `read_only` is guaranteed to be read-only."** Effective rights depend on grants, membership, ownership, functions, and version.
- **"REVOKE DELETE from the owner is enough."** Owners have special capabilities; ownership must be separated from runtime.
- **"The service uses an ORM so it needs DDL."** Production schema migrations should use a separate pipeline and identity.
- **"One shared role for all services is easier to manage and equally safe."** It creates a large blast radius and blurs accountability.
- **"Schema USAGE automatically grants SELECT."** Different privilege types are managed separately.
- **"GRANT SELECT ON ALL TABLES is least privilege."** It can expose unnecessary data or newly added tables.
- **"A role without direct DELETE cannot delete data."** Functions/procedures granted EXECUTE can have side effects depending on definer/invoker semantics.
- **"RLS automatically verifies the tenant ID."** Policies depend on the context source; session variables modifiable by arbitrary SQL can be bypassed.
- **"Every DB has the same GRANT syntax."** PostgreSQL, MySQL, SQL Server, and MongoDB have distinct privilege models.
- **"MySQL host filters replace authentication/TLS."** That is only one part of the connection policy.
- **"A view with fewer columns always preserves tenant isolation."** A view can aggregate/return data from multiple tenants unless filtered per policy.
- **"A stored procedure with SECURITY DEFINER is always safe."** Owner, search_path, EXECUTE grants, and dynamic SQL must all be reviewed.
- **"Credentials in a secret manager don't need rotation."** Lifecycle management, incident response, and revoking old roles are still needed.
- **"IaC has the right grants so production must be right."** Hotfixes, manual grants, and default privileges cause drift.
- **"Passing repository unit tests proves database permissions are right."** Integration tests must run under the actual runtime account.
- **"No need to recheck permissions after schema updates."** New objects, views/functions, and memberships can unintentionally open privileges.
- **"Once permissions are granted satisfactorily, no re-auditing is needed."** Permissions must be inventoried as business logic, environments, and dependencies change.

## 20. Implementation checklist: Database account least privilege

1. Is there an inventory of every DB-connecting workload, account, database/schema, environment, and responsible owner?
2. Are runtime accounts separated from admin/migration/backup/analytics identities?
3. Do query-only services have a genuinely read-only role without unnecessary DML/DDL/GRANT rights?
4. Do command services have `INSERT`/`UPDATE` on exact tables/columns and `DELETE` only when genuinely required by business logic?
5. Are schema/table/sequence/function/view privileges granted specifically instead of `ALL PRIVILEGES`/entire schemas?
6. Does runtime avoid superuser, `db_owner`, `sysadmin`, `CREATEROLE`, `GRANT OPTION`, `BYPASSRLS`, and equivalent admin rights?
7. Are object owners separated from runtime logins to prevent owner bypass of controls?
8. Are PostgreSQL `PUBLIC` grants, search_path, default privileges, and role memberships audited on the actual running version?
9. Are MySQL account host scopes, SQL SECURITY DEFINER, global privileges, and role grants reviewed?
10. Are SQL Server server roles, database roles, ownership chaining, impersonation/procedures, and linked databases checked?
11. Does MongoDB use custom collection-level roles when built-in roles are too broad, and avoid passing raw client operator objects?
12. Does the application use **parameterized queries**, allowlisted identifiers/operators, and avoid concatenating raw SQL/NoSQL from requests?
13. Are callers restricted by principal/tenant/owner/action, not solely by the DB connection's role?
14. If RLS is used, do policies apply to the actual runtime role without owner/superuser bypass, and is tenant context protected?
15. Are functions/procedures/triggers and views granted `EXECUTE`/`SELECT` reviewed for side effects/definer privileges?
16. Are credentials stored in a secret manager/IAM, separated by environment/workload, with rotation and revocation processes?
17. Do database endpoints enforce private networks/TLS/authentication appropriate to the deployment?
18. Do schema migrations run through an approved pipeline rather than auto-DDL at runtime?
19. Are grants version-controlled/IaC-managed and periodically reconciled against effective privileges to detect drift?
20. Have positive tests proven all valid operations work with the **actual runtime identity**?
21. Have negative tests proven runtime cannot `DELETE`, `TRUNCATE`, `ALTER/DROP`, read out-of-domain tables, or grant new privileges?
22. Do tests include SQL injection regressions, two tenants, RLS context leaks, and query performance quotas?
23. When schemas change, views/functions are added, or new privileges are opened, is the permission matrix rerun in a production-equivalent environment?
24. Do permission errors and audit logs avoid leaking passwords, connection strings, raw user data, and secrets?
25. When overly broad grants are discovered, is there a safe revocation process with approved rollout, monitoring, and rollback?

**Core principle:** **a workload's database account must only be able to do the exact job that workload needs**. Separate runtime identities from owners and migrations, grant permissions precisely by object/operation, control indirect privilege paths like functions and views, combine row-level and business authorization, and **verify using both allowed operations and operations denied by the database**. Least privilege does not replace injection prevention in application code; it reduces the fallout when another layer fails and creates an independently testable boundary.
