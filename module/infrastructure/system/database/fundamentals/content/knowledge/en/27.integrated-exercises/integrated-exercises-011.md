# Configuring Application Account Privileges and Testing Denied Access

## Practice Objectives

After this practical lesson, learners will be able to:

1. Distinguish authentication from authorization.
2. Design role groups following the principle of least privilege, separating schema ownership from runtime application accounts.
3. Grant and revoke privileges across database, schema, table, sequence, and function scopes.
4. Configure default privileges so newly created tables and objects inherit the intended permissions.
5. Verify both permitted operations and operations that must be denied using actual application accounts/roles.
6. Read `permission denied` errors and `SQLSTATE` codes to pinpoint which privilege layer caused the failure.
7. Identify risks arising from `PUBLIC` grants, high-privilege roles, object ownership, and Row-Level Security.

This lesson belongs to the **Integrated Exercises** chapter of the `DATABASE_FUNDAMENTALS` module. An application being able to connect to a database does not mean it should be permitted to read or alter all data. Access privileges must be granted strictly according to each component's responsibilities, and be auditable and revocable when roles change.

Examples use PostgreSQL. Execute them inside a test database managed by the learner, adjusting database and object names to your environment. Never place real passwords inside source code, migration files, or command history.

## 1. Scenario and Business Requirements

A retail application uses database **`shop_db`**, schema **`app`**, and tables:

- **`app.customer`**: customer details.
- **`app.sales_order`**: orders.
- **`app.order_item`**: order line items.
- **`app.payment`**: payment records.

The application has two components:

1. **Transactional application:** reads required data, creates orders, updates order status, and records payments.
2. **Reporting application:** read-only access for aggregation; must not modify or delete data.

The development team also needs an object-owning role to manage schemas and run migrations. Runtime application accounts must never create tables, alter schemas, create roles, or administer the database.

### 1.1. Target Permission Matrix

| Principal | Read Tables | Write Data | Create/Alter Structure | Administer Roles/Database |
| --- | --- | --- | --- | --- |
| `app_owner` | Yes | Yes | Yes, as object owner | No runtime login allowed |
| `app_writer` | Yes | `INSERT`/`UPDATE` within granted scope | No | No |
| `app_status_updater` | Read per dedicated grant | `UPDATE` only `status` column of `sales_order` | No | No |
| `app_reader` | Yes | No | No | No |
| `app_runtime` | Via `app_writer` | Via `app_writer` | No | No |
| `app_reporting` | Via `app_reader` | No | No | No |

This is a simplified model for practice. In real systems, additional roles can be scoped to write only specific tables or update only specific columns, like `app_status_updater`.

## 2. Authentication vs. Authorization

These two concepts answer distinct questions:

- **Authentication:** who is connecting? For example, verifying username/password, client certificates, or identity from an external auth provider.
- **Authorization:** what is that authenticated identity allowed to do? For example, connecting to a database, accessing a schema, reading a table, or updating rows.

A connection can pass authentication yet still receive a `permission denied` error when accessing an object. Conversely, a role granted table permissions cannot open a connection itself if it lacks login rights.

In PostgreSQL, roles with the `LOGIN` attribute can be used to log in. `NOLOGIN` roles typically serve as permission groups or object owners. Passwords, certificates, and connection authentication rules are managed separately from table `GRANT` statements.

### 2.1. Principle of Least Privilege

Grant only the minimum permissions needed for a job:

- Runtime applications should never run as `superuser`.
- Never grant `CREATEDB`, `CREATEROLE`, `REPLICATION`, or `BYPASSRLS` to standard application accounts.
- Never use the table-owning role as the application's runtime connection account.
- Never grant `ALL PRIVILEGES` across an entire database when the application needs only a few operations.
- Never grant `CREATE` on a schema to runtime accounts without an explicit requirement.
- Separate reporting read roles from transactional roles to limit blast radius if credentials leak.

Least privilege must be evaluated across objects, operations, and data scope. A table-wide `UPDATE` grant allows updating every column; when only certain columns need modification, use column-level grants.

## 3. Designing Application Roles

PostgreSQL uses roles for both login users and permission groups. You can create `NOLOGIN` group roles and grant them to `LOGIN` accounts.

The commands below must be executed by a database administrator or a role authorized to create roles:

```sql
CREATE ROLE app_owner NOLOGIN;
CREATE ROLE app_reader NOLOGIN;
CREATE ROLE app_writer NOLOGIN;
CREATE ROLE app_status_updater NOLOGIN;

CREATE ROLE app_runtime LOGIN;
CREATE ROLE app_reporting LOGIN;

GRANT app_writer TO app_runtime;
GRANT app_reader TO app_reporting;
```

Meaning:

- `app_owner` owns the schema and tables.
- `app_reader` bundles read permissions.
- `app_writer` bundles transactional read/write permissions.
- `app_runtime` is the connection identity of the transactional service.
- `app_reporting` is the connection identity of the reporting service.

Under PostgreSQL's default role membership inheritance, member accounts inherit group privileges. `INHERIT`, `SET ROLE` behavior, and membership options can be configured differently across PostgreSQL versions; verify if your system explicitly alters those attributes.

The two `LOGIN` roles above omit passwords. In deployment environments, configure authentication via a secret manager, certificates, or organization-approved mechanisms. Never put sample passwords or real secrets in Git.

### 3.1. Creating the Schema with a Dedicated Owner Role

Suppose database `shop_db` already exists. An administrator creates the schema and assigns ownership to the non-login role:

```sql
CREATE SCHEMA app AUTHORIZATION app_owner;
```

Runtime roles require `CONNECT` on the database and `USAGE` on the schema to access objects inside the schema. `USAGE` on a schema does not automatically grant `SELECT` or `INSERT` on tables.

```sql
GRANT CONNECT ON DATABASE shop_db
TO app_runtime, app_reporting;

GRANT USAGE ON SCHEMA app
TO app_reader, app_writer;
```

If the application does not need to create objects, never grant `CREATE ON SCHEMA app` to runtime roles. Table creation privileges belong to the owner role or a controlled migration role.

## 4. Granting Privileges on Tables and Sequences

### 4.1. Granting Read Access

The reporting role needs only `SELECT`:

```sql
GRANT SELECT ON ALL TABLES IN SCHEMA app
TO app_reader;
```

### 4.2. Granting Transactional Access

The writer role receives permissions matching its responsibilities:

```sql
GRANT SELECT, INSERT, UPDATE
ON ALL TABLES IN SCHEMA app
TO app_writer;
```

Not every application needs all four operations. If a service only creates orders and never deletes them, omit `DELETE`; if a table is read-only, grant `SELECT` specifically on that table rather than granting write rights across the entire schema.

### 4.3. Sequences and Auto-Generated Columns

For columns backed by sequences such as `serial` or directly invoked sequences, generating values may require sequence privileges. Example:

```sql
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA app
TO app_writer;
```

`USAGE` permits consuming sequences via operations like `nextval`; `SELECT` permits reading sequence state when required. Grant only the privileges required by how the application uses sequences. For `IDENTITY` columns, internal sequence privilege behavior has PostgreSQL-specific rules; test with the exact `INSERT` statement on your target PostgreSQL version rather than assuming all auto-generated columns need the same grant set.

### 4.4. Column-Level Privileges

If a group should only update order statuses, restrict `UPDATE` to specific columns:

```sql
GRANT USAGE ON SCHEMA app TO app_status_updater;

GRANT SELECT (order_id, status)
ON app.sales_order
TO app_status_updater;

GRANT UPDATE (status)
ON app.sales_order
TO app_status_updater;
```

This is a standalone role without `app_writer` membership and without table-wide `UPDATE`. If a role already holds table-wide `UPDATE`, a narrower column grant does not revoke the broader table grant. To enforce a strict restriction, avoid granting table-wide `UPDATE` or revoke it before issuing column-level grants.

## 5. Default Privileges for Newly Created Tables

A common operational mistake: existing tables receive grants, yet new tables created by later migrations fail to inherit those permissions automatically.

`GRANT ON ALL TABLES IN SCHEMA` applies solely to tables existing at execution time. To ensure future objects receive default grants, use `ALTER DEFAULT PRIVILEGES`.

```sql
ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
GRANT SELECT ON TABLES TO app_reader;

ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
GRANT SELECT, INSERT, UPDATE
ON TABLES TO app_writer;

ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
GRANT USAGE, SELECT ON SEQUENCES TO app_writer;
```

Crucial detail: default privileges apply to objects created by the specified role (`app_owner`). If a migration creates tables as a different role, those default privileges do not apply automatically. Migration pipelines must create objects using the right owner/role or configure default privileges for the role actually creating objects. This statement must run as `app_owner`, a role authorized to manage `app_owner`'s default privileges, or a superuser.

Verify table ownership:

```sql
SELECT
    schemaname,
    tablename,
    tableowner
FROM pg_tables
WHERE schemaname = 'app'
ORDER BY tablename;
```

If tables were created by a migration account instead of `app_owner`, verify ownership and default privileges before releasing the application.

## 6. Controlling `PUBLIC` and Function Execution Privileges

`PUBLIC` is a special pseudo-group encompassing all roles. Privileges granted to `PUBLIC` automatically apply even to application roles created in the future.

Never assume every database/schema shares identical default privileges across PostgreSQL versions. Inspect your environment's actual grants. If general users do not need to create objects in `public`, consider revoking `CREATE`:

```sql
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
```

Run this only after verifying that applications, migrations, and deployment tooling do not rely on `CREATE` in schema `public`. It does not delete existing objects and does not replace privilege checks inside schema `app`.

In PostgreSQL, functions typically grant `EXECUTE` to `PUBLIC` by default unless default privileges are altered. You can revoke public execution within the application schema:

```sql
REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA app
FROM PUBLIC;

ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;
```

Then grant `EXECUTE` specifically to the intended role when a function is meant for application calls:

```sql
GRANT EXECUTE ON FUNCTION app.calculate_order_total(BIGINT)
TO app_writer;
```

Function name and parameter types must match the real function. PostgreSQL distinguishes overloaded functions by parameter signature; granting on one signature does not cover other overloads.

## 7. Revoking Privileges When Roles Change

When an application no longer needs write privileges, revoke both direct grants and group memberships. If privileges were configured via default privileges, revoke those defaults too so future tables do not re-expose them.

If a role previously received delete privileges in an older setup, revoke that grant as follows:

```sql
REVOKE DELETE ON ALL TABLES IN SCHEMA app
FROM app_writer;

ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
REVOKE DELETE ON TABLES FROM app_writer;
```

Example revoking write membership from the runtime account:

```sql
REVOKE app_writer FROM app_runtime;
```

If the account still inherits rights via another role or `PUBLIC`, the commands above may not remove effective access. Audit every privilege path.

Points to remember:

- `REVOKE` removes the matching grant; it does not necessarily strip rights inherited via other memberships.
- Object ownership differs from `GRANT`ed privileges. Owners can administer objects and grant privileges to others.
- Superusers bypass most standard privilege checks.
- Never run `DROP OWNED` or drop roles lightly just to test permissions; those actions can affect far more objects than expected.

## 8. Hands-On: Creating Test Structures and Permissions

Run in a test database. Assume the roles from Section 3 and the schema from Section 3.1 already exist.

### Step 1 — Creating Tables as Owner

An administrator or authorized migration role switches to the owner role before creating tables:

```sql
SET ROLE app_owner;

CREATE TABLE app.customer (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE
);

CREATE TABLE app.sales_order (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES app.customer(customer_id),
    status TEXT NOT NULL
);

RESET ROLE;
```

`SET ROLE` requires the current session to have permission to switch to the target role. In production, migrations should execute under a dedicated, approved identity; never grant `app_owner` membership to runtime accounts for convenience.

### Step 2 — Granting Group Privileges

```sql
GRANT USAGE ON SCHEMA app TO app_reader, app_writer;

GRANT SELECT ON ALL TABLES IN SCHEMA app TO app_reader;

GRANT SELECT, INSERT, UPDATE
ON ALL TABLES IN SCHEMA app TO app_writer;

GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA app
TO app_writer;
```

In this example `app_writer` lacks `DELETE`. That is intentional: the transactional app can create and update records, not delete them. If the business requires deletion, add scoped privileges and evaluate audit/retention workflows.

### Step 3 — Inspecting Effective Privileges

PostgreSQL provides built-in privilege inspection functions:

```sql
SELECT
    has_database_privilege(
        'app_runtime', 'shop_db', 'CONNECT'
    ) AS can_connect,
    has_schema_privilege(
        'app_runtime', 'app', 'USAGE'
    ) AS can_use_schema,
    has_table_privilege(
        'app_runtime', 'app.customer', 'SELECT'
    ) AS can_read_customer,
    has_table_privilege(
        'app_runtime', 'app.customer', 'INSERT'
    ) AS can_insert_customer,
    has_table_privilege(
        'app_runtime', 'app.customer', 'DELETE'
    ) AS can_delete_customer;
```

Expected values in this setup: `can_connect`, `can_use_schema`, `can_read_customer`, and `can_insert_customer` are `true`; `can_delete_customer` is `false`. Actual outcomes depend on direct grants, memberships, `PUBLIC`, ownership, and other settings.

Inspect role attributes:

```sql
SELECT
    rolname,
    rolsuper,
    rolcreatedb,
    rolcreaterole,
    rolreplication,
    rolbypassrls
FROM pg_roles
WHERE rolname IN (
    'app_owner',
    'app_reader',
    'app_writer',
    'app_status_updater',
    'app_runtime',
    'app_reporting'
)
ORDER BY rolname;
```

Standard runtime roles must not hold superuser, database creation, role creation, replication, or RLS bypass privileges.

## 9. Testing Permitted and Denied Access

Permission verification must run using the application identity or an equivalent effective role. Never run privilege checks inside a `superuser` session: superusers bypass permission checks and invalidate tests. When using `SET LOCAL ROLE`, the session must be allowed to switch to that role; ideally re-verify using actual fresh connections as `app_reporting` or `app_runtime`.

### 9.1. Testing the Read-Only Reporting Role

Open a transaction and switch to the reporting role. The `SET LOCAL ROLE` example assumes the test session is a non-superuser permitted to switch to `app_reporting`. The most production-accurate test connects directly as `app_reporting` and omits `SET LOCAL ROLE`:

```sql
BEGIN;
SET LOCAL ROLE app_reporting;

SELECT COUNT(*) FROM app.customer;
```

`SELECT` must succeed if schema and table privileges are configured properly.

Test a write inside a savepoint:

```sql
SAVEPOINT before_denied_insert;

INSERT INTO app.customer (full_name, email)
VALUES ('Khach hang thu nghiem', 'denied@example.invalid');
-- Expected result: ERROR: permission denied for table customer

ROLLBACK TO SAVEPOINT before_denied_insert;
COMMIT;
```

`INSERT` must be rejected. When running in `psql` or a SQL client, ensure the client continues after errors so `ROLLBACK TO SAVEPOINT` executes; if a client aborts the entire script on error, run the rollback step interactively before closing the transaction.

### 9.2. Testing That Runtime Cannot Create Tables

The runtime role has only schema usage and granted table actions. It has no `CREATE` privilege:

```sql
BEGIN;
SET LOCAL ROLE app_runtime;

SAVEPOINT before_denied_ddl;

CREATE TABLE app.permission_probe (
    id INTEGER
);
-- Expected result: ERROR: permission denied for schema app

ROLLBACK TO SAVEPOINT before_denied_ddl;
COMMIT;
```

If `CREATE TABLE` succeeds, audit direct `CREATE` grants, group memberships, and `PUBLIC` privileges on the schema. Never leave probe tables behind inside the application schema.

### 9.3. Testing Permitted Operations for Runtime

```sql
BEGIN;
SET LOCAL ROLE app_runtime;

SELECT COUNT(*) FROM app.customer;

INSERT INTO app.customer (full_name, email)
VALUES ('Khach hang thu nghiem', 'test@example.invalid')
RETURNING customer_id;

ROLLBACK;
```

`SELECT` and `INSERT` are expected to succeed when privileges are properly granted. The transaction rolls back so test rows are not persisted.

To test real authentication, open a new connection as `app_runtime` or `app_reporting` through the configured auth flow. `SET ROLE` checks authorization within an active session; it does not test passwords, certificates, `pg_hba.conf`, DNS, or network reachability.

## 10. Reading `permission denied` Errors

When an operation is denied, diagnose which privilege layer is missing rather than blindly granting broad permissions.

| Common Error Message | Cause to Check |
| --- | --- |
| `permission denied for database shop_db` | Missing `CONNECT` or database connection restrictions. |
| `permission denied for schema app` | Missing `USAGE` to access objects or missing `CREATE` to create objects. |
| `permission denied for table customer` | Missing the respective `SELECT`/`INSERT`/`UPDATE`/`DELETE` privilege. |
| `permission denied for sequence ...` | Missing required privilege on the invoked sequence. |
| `permission denied for function ...` | Missing `EXECUTE` on that specific function. |
| `must be owner of ...` | Operation requires object owner or appropriate admin role. |
| `permission denied to set role ...` | Current session lacks membership/permission for `SET ROLE`. |

Insufficient privilege errors typically carry `SQLSTATE 42501` (`insufficient_privilege`). Distinguish this from:

- `42P01` — `undefined_table`: table does not exist or wrong name/schema.
- `3F000` — `invalid_schema_name`: schema does not exist.
- `28P01` — `invalid_password`: password authentication failure.
- Network errors or server unavailability: not a table `GRANT` issue.

Investigate in order:

1. Is the application connected to the right database and role?
2. Does the role have `CONNECT` on the database?
3. Does the role have `USAGE` on the schema?
4. Does the role hold the exact privilege on the right object and operation?
5. Are privileges coming from memberships, `PUBLIC`, or ownership?
6. Are `DEFAULT PRIVILEGES` set for new objects?
7. Are RLS policies or function security contexts affecting the outcome?

## 11. Row-Level Privileges with Row-Level Security

Table-level grants answer only whether a role can access the table. When multiple customers/tenants share one table and each tenant may see only its own rows, row-level control is required.

PostgreSQL supports **Row-Level Security (RLS)**. Enabling RLS and creating policies require the table owner or an appropriately privileged admin role:

```sql
ALTER TABLE app.customer ENABLE ROW LEVEL SECURITY;
```

Once RLS is enabled, policies govern which rows may be read or modified. With no matching policy, PostgreSQL defaults to denying all rows for roles subject to RLS.

Conceptual tenant policy example:

```sql
CREATE POLICY customer_tenant_policy
ON app.customer
TO app_runtime
USING (
    tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::BIGINT
)
WITH CHECK (
    tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::BIGINT
);
```

This illustrates the filter condition; the table requires a `tenant_id` column of a compatible type. `USING` restricts rows visible for reads/updates/deletes; `WITH CHECK` restricts rows allowed on inserts or post-update states.

**Critical trust boundary:** custom settings like `app.tenant_id` can be modified by a session. If end users can execute arbitrary SQL under the same database role, they could alter that setting and spoof tenants. Rely on session-passed tenant context only when a trusted application tier controls all SQL statements, connections, and context; in high-threat models, enforce non-spoofable tenant identities or isolate via dedicated roles/connections.

Table owners normally bypass RLS unless `FORCE ROW LEVEL SECURITY` is enabled; superusers and roles with `BYPASSRLS` also bypass RLS. Therefore runtime accounts must never own tables and must never hold `BYPASSRLS`.

## 12. Elevated Functions and `SECURITY DEFINER`

Functions can execute with the caller's privileges (`SECURITY INVOKER`, default) or the owner's privileges (`SECURITY DEFINER`). `SECURITY DEFINER` helps expose a narrow operation without granting full direct table privileges.

However, such functions require careful design:

- Set a safe `search_path` to prevent object shadowing.
- Use schema-qualified names for sensitive tables and functions.
- Validate and sanitize parameters.
- Grant `EXECUTE` only to roles that require it.
- Do not let untrusted users modify the function or any schemas it searches.
- Avoid dynamic SQL built from unvalidated string concatenation.

Never mark a function `SECURITY DEFINER` simply to silence a `permission denied` error. Understand which operation needs delegation and constrain its scope tightly.

## 13. Periodic Permission Audits

Application permissions evolve with features and deployment lifecycles. Maintain a periodic review process checking:

- Active `LOGIN` roles and their owners.
- Memberships between login roles and group roles.
- Roles carrying elevated privileges or unusual attributes.
- Direct grants on databases, schemas, tables, sequences, and functions.
- `PUBLIC` grants and default privileges.
- Newly added objects after each migration.
- Residual permissions of retired accounts or decommissioned services.
- Test results for both permitted and denied access.

Inspect visible table grants via `information_schema`:

```sql
SELECT
    grantee,
    table_schema,
    table_name,
    privilege_type
FROM information_schema.role_table_grants
WHERE table_schema = 'app'
ORDER BY grantee, table_name, privilege_type;
```

This view aids auditing but does not replace checking effective privileges. Memberships, ownership, `PUBLIC`, and other layers affect actual access. Functions like `has_database_privilege`, `has_schema_privilege`, `has_table_privilege`, and `has_sequence_privilege` verify concrete effective permissions.

## 14. Integrated Practice Exercise

Execute in order inside a test database:

1. Create owner, reader, and writer roles plus two `LOGIN` roles for runtime/reporting.
2. Create schema `app` owned by `app_owner`.
3. Create tables `customer` and `sales_order` using the owner role.
4. Grant `CONNECT`, `USAGE`, `SELECT`, and write privileges per the matrix in Section 1.
5. Configure default privileges for objects created by `app_owner`.
6. Verify `app_reporting` can read `customer` yet cannot `INSERT`.
7. Verify `app_runtime` can read/write yet cannot `CREATE TABLE` or `DELETE` when `DELETE` is ungranted.
8. Check effective permissions using `has_*_privilege` functions.
9. Revoke `app_writer` membership from `app_runtime`, rerun the `INSERT` test, and verify denial.
10. Log `SQLSTATE`, tested role, object, action, expected outcome, and actual outcome.

Results template:

| Tested Role | Object | Action | Expected Result | Actual Result |
| --- | --- | --- | --- | --- |
| `app_reporting` | `app.customer` | `SELECT` | Allowed | ... |
| `app_reporting` | `app.customer` | `INSERT` | Denied | ... |
| `app_runtime` | `app.customer` | `INSERT` | Allowed while in `app_writer` | ... |
| `app_runtime` | `app.customer` | `DELETE` | Denied in sample setup | ... |
| `app_runtime` | schema `app` | `CREATE TABLE` | Denied | ... |

Never record real passwords, tokens, or live customer data in lab reports.

## 15. Common Mistakes

**Mistake 1 — Using a `superuser` account for the application.**  
The application bypasses nearly every privilege check; a single SQL flaw or leaked credential exposes massive blast radius.

**Mistake 2 — Granting table rights while forgetting schema rights.**  
Roles need `USAGE` on the schema to access objects inside that schema.

**Mistake 3 — Thinking `USAGE` on a schema grants `SELECT` on tables.**  
`USAGE` only enables traversing/resolving names in the schema; table privileges must still be granted separately.

**Mistake 4 — Running `GRANT ON ALL TABLES` and expecting future tables to inherit permissions.**  
That statement applies only to existing tables; `ALTER DEFAULT PRIVILEGES` targeting the object-creating role is required.

**Mistake 5 — Setting default privileges for the wrong role.**  
Default privileges bind to the role creating the object; migrations running under a different role will not pick up `app_owner`'s defaults.

**Mistake 6 — Forgetting sequence grants when using `serial` or `nextval`.**  
`INSERT` can fail despite table grants; verify sequence privileges for your chosen key generation mechanism.

**Mistake 7 — Assuming one `REVOKE` removes all access.**  
A role may still inherit permissions from another group membership, `PUBLIC`, ownership, or another grant.

**Mistake 8 — Testing as `superuser`.**  
Superuser sessions do not reflect actual application role permissions; always test using the appropriate effective role.

**Mistake 9 — Thinking `SET ROLE` verifies authentication.**  
`SET ROLE` switches authorization context inside an existing session; it does not test passwords, certificates, or connection rules.

**Mistake 10 — Using RLS with a tenant context variable the caller can mutate.**  
If callers can set `tenant_id` themselves, policies relying on that variable provide no real trust boundary.

## 16. Self-Check Questions

**Question 1.** How do authentication and authorization differ?

*Suggested answer:* Authentication verifies identity; authorization determines which actions that identity may perform.

**Question 2.** Why use `NOLOGIN` roles as permission groups?

*Suggested answer:* Permissions can be bundled by function, granted cleanly to multiple login accounts, and revoked consistently.

**Question 3.** How do `CONNECT`, schema `USAGE`, and table `SELECT` differ?

*Suggested answer:* `CONNECT` permits connecting to the database; `USAGE` permits resolving/accessing object names inside the schema; `SELECT` permits reading table rows.

**Question 4.** Why must default privileges bind to the object-creating role?

*Suggested answer:* PostgreSQL evaluates default privileges per creator role; rules set for role A do not apply when role B creates tables.

**Question 5.** Why might sequence privileges be needed for `INSERT`?

*Suggested answer:* Sequence-backed key generation invokes `nextval`; the role requires corresponding sequence privileges.

**Question 6.** What does `PUBLIC` represent in PostgreSQL?

*Suggested answer:* A built-in group encompassing all roles; privileges granted to `PUBLIC` apply even to roles created later.

**Question 7.** Why shouldn't runtime accounts own tables?

*Suggested answer:* Owners have full administrative control over objects and can grant access; separating owners from runtime prevents unauthorized schema alterations.

**Question 8.** What error does `SQLSTATE 42501` typically represent?

*Suggested answer:* `insufficient_privilege`, meaning the role lacks permission for the requested action.

**Question 9.** Why is `SET ROLE` insufficient to verify authentication?

*Suggested answer:* It only switches privilege context within an already-authenticated session without opening a new connection or checking credentials.

**Question 10.** When is RLS needed beyond table-level privileges?

*Suggested answer:* When multiple users or tenants share one table and each identity may view or modify only a specific subset of rows.

## Summary

Application privilege design requires separating authentication from authorization and starting from a role-based permission matrix. Use `NOLOGIN` roles to bundle permissions, `LOGIN` roles for connections, a dedicated owner role for objects, and grant only the required `CONNECT`, `USAGE`, table, sequence, or function privileges. Configure default privileges for the actual object-creating role, and regularly audit `PUBLIC`, memberships, and ownership.

Privilege testing must verify both allowed operations and denied operations using actual application roles. A `permission denied` error is valuable confirmation when it matches policy; log the `SQLSTATE`, role, object, and operation for traceability. For multi-tenant tables, table grants alone are insufficient and require RLS backed by a trustworthy tenant-identification boundary.
