# Database roles: least-privilege access at the database layer

In a SaaS system, the `PATCH /reports/R42` API has already authenticated the user and checked `report:update`. However, if the service connects to PostgreSQL using an account that owns the entire database, or if an export worker can `SELECT *` from every table, a single SQL injection bug, internal RPC flaw, or missing-tenant query can open unintended data access. **Application-layer authorization is necessary, but insufficient to limit the blast radius when the data access layer is misused.**

A **database role** is an identity or privilege group **managed by the database management system (DBMS)**, used to determine who can connect, use schemas, read or modify tables, invoke functions, operate sequences, and perform administrative tasks. Designing database roles around **least privilege** limits what each workload can do: read services only read, update services only modify allowed columns and tables, migrations have separate DDL privileges, and high-privilege admin accounts stay out of normal request paths.

This lesson belongs to the **Data access** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. Throughout the module, we study authorization in terms of **subject – action – resource – context**, RBAC/ABAC, object/tenant-level permissions, server-side enforcement, policies, auditing, and access vulnerability testing. Here, the focus is on **roles and privileges enforced at the database**, while explaining the boundary between database RBAC, business user permissions, and Row-Level Security (RLS).

The SQL examples use **PostgreSQL** for illustration; MySQL, SQL Server, Oracle, and other DBMSs do not have identical models or grant syntax. Never run `CREATE ROLE`, `REVOKE`, or `ALTER TABLE` statements directly against a production database without inventorying permissions, dependencies, and a rollback plan.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish between **database role/login**, **application user/role**, service account, and PostgreSQL ownership.
2. Explain why DB privileges are a **complementary defense layer**, and do not by themselves replace RBAC/ABAC or tenant/object/field authorization on the server.
3. Design least-privilege roles for **readers, writers, export workers, migrations, and administration** with appropriate permissions.
4. Understand `LOGIN`, `NOLOGIN`, `GRANT`, `REVOKE`, role membership, schema `USAGE`, tables, columns, sequences, functions, and `PUBLIC`.
5. Avoid escalation paths such as runtime logins owning tables, `SUPERUSER`, `BYPASSRLS`, `CREATEROLE`, `SECURITY DEFINER`, and excessive grants.
6. Combine database roles with **tenant-bound queries**, RLS, trusted actor/tenant sources, transactions, and connection pooling.
7. Build a privilege audit plan, detect privilege drift, and test both positive and negative cases, including direct DB access paths.

## 2. What is a database role?

PostgreSQL uses a unified **role** concept for both users and privilege groups. A role with the `LOGIN` attribute can sign in if an appropriate authentication method/configuration is present; a `NOLOGIN` role is typically used as a **privilege group**, not as a connection account.

```sql
-- Conceptual example; roles have not yet been granted data privileges.
CREATE ROLE svc_report_reader NOLOGIN;
CREATE ROLE app_api_read LOGIN;

-- Grant the group's privileges to the login account.
GRANT svc_report_reader TO app_api_read;
```

A role can own objects, receive grants, or be a member of another role. PostgreSQL also has a special role, `PUBLIC`, representing **all roles** for receiving default or broadly granted privileges.

### Three easily confused terms

| Concept | Example | Meaning |
|---|---|---|
| **Application user** | `user:alice` | A real user signing in to the application; checked by RBAC/ABAC, owner/ACL per tenant |
| **Workload/database login** | `app_api_read` | The credential a service uses to connect to the DB |
| **Database group role** | `svc_report_reader` | The set of SELECT/USAGE privileges assigned to a database login |

In a system with connection pooling, **many application users typically share the same database login**. The DB may only see `app_api_read` and does not inherently know whether a query came from Alice or Bob. Therefore, granting SELECT to `app_api_read` **does not mean Alice is allowed to view every row that this login can read**: the application PEP must check actor/action/resource/tenant, while RLS can add a boundary when designed properly.

### Authentication and authorization at two layers

```text
User Alice -- application authn --> Report API
      |                              |
      |  app RBAC/ABAC: report:read  | DB credential: app_api_read
      v                              v
  Allowed to view R42?        PostgreSQL role privileges
      |                              |
      +-------- service PEP ---------+
                     |
           SQL/RLS/DB constraints
                     |
              Authorized data
```

**A successful DB connection only proves the database credential is valid**, not that the application granted object access to the end user. Conversely, a user having `report:read` in the application does not automatically receive `CREATE TABLE` or DB `SUPERUSER`.

## 3. Privilege layers in PostgreSQL

DB permissions are granted on different object types:

| Object | Common privileges | Impact to understand |
|---|---|---|
| **Database** | `CONNECT`, `CREATE`, `TEMPORARY` | Connecting, creating schemas, creating temporary tables within scope |
| **Schema** | `USAGE`, `CREATE` | Accessing object names in the schema, or creating new objects |
| **Table/view** | `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `TRUNCATE`, `REFERENCES`, `TRIGGER` | Reading/modifying rows, deleting/truncating, creating FKs/triggers per privilege |
| **Column** | `SELECT (col)`, `UPDATE (col)`, `INSERT (col)` | Restricts which columns can be read/written for the corresponding operation |
| **Sequence** | `USAGE`, `SELECT`, `UPDATE` | Using/manipulating sequence values; affects ID generation on insert |
| **Function/procedure** | `EXECUTE` | Calling DB code, which may contain access logic or side effects |
| **Role membership** | `GRANT role TO other_role` | Allows another role to inherit/use permissions per membership options |
| **Ownership** | Owner of a table/schema/function | Has object management rights and can usually grant/alter/drop; not merely SELECT |

Exact privileges depend on the DBMS and version. **Never grant `ALL PRIVILEGES` or `SUPERUSER` just so a service can read a table**; both open far broader capabilities than the intended query.

### Important distinctions

- Having `USAGE ON SCHEMA` **does not automatically grant SELECT** on tables inside it. Similarly, having `SELECT ON TABLE` without the required `USAGE` on the schema may prevent accessing the object as expected.
- Having `UPDATE (title)` does not automatically allow updating `owner_id` or `tenant_id`. However, an UPDATE statement with conditions referencing other columns may require **SELECT privilege on the referenced columns**.
- Granting permissions on a **table** does not always imply permission to call related sequences or functions; each object type must be evaluated.
- The `TRUNCATE` privilege differs from `DELETE`: it can wipe all data without honoring row filters the way DELETE does. Do not grant it arbitrarily to runtime roles.
- A **table owner** holds object-administration powers unlike someone who only has `GRANT UPDATE`; running runtime workloads with an owner login creates a large attack surface.
- Role attributes such as `SUPERUSER`, `BYPASSRLS`, `CREATEROLE`, or `CREATEDB` are **role-level capabilities**, not an ordinary SELECT grant.

## 4. Database roles differ from application business roles

Suppose an application has roles `finance_viewer@alpha`, `finance_editor@alpha`, and `tenant_admin@beta`. PostgreSQL has `app_api_read`, `app_api_write`, `svc_report_reader`, and `svc_report_writer`.

| Concern | Application/service decision | Database measure |
|---|---|---|
| Can Alice read Bob's R42? | `report:read`, owner/ACL, tenant, classification | Read account has SELECT on needed columns; RLS can filter rows |
| Can Alice edit R42's title? | `report:update` and object/status policy | Writer only has UPDATE on `title`/`version`; query has tenant/owner/version predicates |
| Can tenant alpha see beta's data? | Membership, active tenant, and resource tenant | RLS or tenant-bound SQL/partitioning limits rows |
| Can a new report be created in project P7? | `report:create`, parent permissions, and quota | Creation login has only appropriate INSERT, constraints, and tenant predicates |
| Can the service alter table structure? | Not an end-user permission | DDL reserved strictly for the migration role |
| Who can grant a DB role SELECT on a new table? | IAM/DBA process, code review, and approval | `GRANT`/ownership executed by an authorized administrative principal |

**A narrow DB role cannot identify every application user on its own**, but it caps the **maximum capability** of a service if compromised. Strong application permissions do not compensate for a runtime credential that can `DROP TABLE`; conversely, a DB SELECT grant does not compensate for an endpoint missing an owner check.

## 5. Principles for designing roles by workload

When splitting permissions, do not use a single `app_user` account to run migrations, read customer data, approve invoices, and export all reports.

| Workload | Should have | Usually does not need |
|---|---|---|
| **Read API** | `CONNECT`, schema `USAGE`, `SELECT` on required columns/views | `UPDATE`, `DELETE`, `CREATE`, owner privileges |
| **Title-write API** | Read metadata for guards; `UPDATE (title, version)` on reports | `UPDATE (owner_id, tenant_id, status)`, DDL, admin |
| **Export worker** | `SELECT` on permitted projections and job metadata | Permissions to modify business tables, SELECT on every sensitive column |
| **Approval worker** | Execute granted commands; update only required columns/state | Permission to export entire tenants or create database roles |
| **Migration/deploy** | Controlled DDL on the application schema during deployment | Long-lived credentials inside runtime request paths |
| **DBA/break-glass** | Administration/troubleshooting under an approval workflow | Routine use inside application code or connection pools |
| **Analytics** | Read replica, views/aggregates, and restricted permissions | Direct access to tables containing all secrets/PII |

### Separating **group roles** from **execution logins**

For example: `svc_report_reader` holds SELECT privileges; `app_api_read` is the read API's login granted membership in the reader group. When read permissions need to be revoked, you can adjust the group role's grants or revoke membership without changing every query. However, an **overly broad group role** or a login granted multiple group roles still expands the privilege surface.

**A role plan is a form of policy:** it must be versioned, reviewed, tested before rollout, and have GRANT/REVOKE changes audited; never let deployments silently re-grant permissions that were intentionally revoked.

## 6. Role ownership: who actually owns the objects?

In PostgreSQL, an object owner holds powerful administrative capabilities: altering definitions, granting permissions, and in many cases affecting row-level security. Runtime logins must not **be the owner** of tables they only need to read or update.

One model:

```text
DBA / bootstrap authority
   ├── app_owner (NOLOGIN)            ── owns schema/tables/functions
   │      ▲
   │      └── app_migrator (LOGIN)    ── SET ROLE during controlled deploys
   ├── svc_report_reader (NOLOGIN)   ── SELECT on allowed columns
   │      └── app_api_read (LOGIN)    ── permissions for read requests
   └── svc_report_writer (NOLOGIN)   ── SELECT metadata + narrow column UPDATE
          └── app_api_write (LOGIN)   ── permissions for write requests
```

`app_owner` cannot log in directly. `app_migrator` uses a separate deploy/secret mechanism and does **not** appear in API connection pools, whereas `app_api_read`/`app_api_write` cannot own or ALTER tables.

### Be careful with role membership and `SET ROLE`

Role membership can allow one role to **exercise another role's privileges** depending on inheritance/`SET ROLE` options. `NOINHERIT` on a login may prevent automatic inheritance in certain configurations, but it **is not a permission firewall** if the login is still allowed to `SET ROLE` into a privileged role. On newer PostgreSQL versions, membership options such as `INHERIT`/`SET` must be reviewed; never make runtime logins members of `app_owner` or an admin role merely because they "do not inherit by default."

**Rule:** examine **role attributes**, the **role membership graph**, **`SET ROLE` permissions**, and **object ownership** when auditing privileges; counting `GRANT SELECT` lines alone is incomplete.

## 7. PostgreSQL example: bootstrapping roles and schemas

Suppose a lab database named `authz_lab` has been prepared by the DBA. We need a table `app.reports` inside a dedicated schema `app`. The following SQL snippets illustrate **different steps and different executing identities**; do not run them all under a runtime login or copy them verbatim into production.

### 7.1. DBA creates roles and restricts powerful attributes

```sql
-- Executed by DBA/bootstrap authority, NOT a runtime service.
CREATE ROLE app_owner NOLOGIN
  NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;

CREATE ROLE app_migrator LOGIN NOINHERIT
  NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;

CREATE ROLE svc_report_reader NOLOGIN
  NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;

CREATE ROLE svc_report_writer NOLOGIN
  NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;

CREATE ROLE app_api_read LOGIN INHERIT
  NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;

CREATE ROLE app_api_write LOGIN INHERIT
  NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;

-- Membership: runtime logins only receive narrow business group roles.
GRANT svc_report_reader TO app_api_read;
GRANT svc_report_writer TO app_api_write;

-- Migrations can SET ROLE to app_owner per grant and policy.
GRANT app_owner TO app_migrator;
```

Passwords/credentials for `LOGIN` roles must be managed through a secret manager, IAM/workload identity, or an appropriate credential provisioning process—never hardcoded in migrations or SQL repositories. Having a `LOGIN` role **does not mean every connection will succeed**: `pg_hba.conf`, authentication, TLS/network policies, and `CONNECT` privileges still apply.

**Membership note:** PostgreSQL role grant semantics and options vary across versions; verify inheritance, `SET ROLE`, and role admin options in the actual environment. The goal of this example: runtime logins must never be members of owner/migration roles, and must never have `SUPERUSER` or `BYPASSRLS`.

### 7.2. Separating connection privileges from object creation

```sql
-- Applied in a fresh lab DB, after reviewing existing systems
-- that may depend on default PUBLIC privileges.
REVOKE ALL PRIVILEGES ON DATABASE authz_lab FROM PUBLIC;

GRANT CONNECT ON DATABASE authz_lab
TO app_api_read, app_api_write, app_migrator;

-- DBA or DB owner creates the schema owned by the NOLOGIN role.
CREATE SCHEMA app AUTHORIZATION app_owner;

-- Prevent arbitrary roles from creating objects in the application schema.
REVOKE ALL ON SCHEMA app FROM PUBLIC;
```

`REVOKE ... FROM PUBLIC` controls default privileges, **and does not automatically revoke grants issued individually** to other roles or paths through membership. In a database with existing applications and extensions, changing database/schema privileges without an inventory can break workloads. This example assumes a clean DBA-controlled environment.

### 7.3. Migration creates the table under the owner role

In a **deploy connection authenticated as `app_migrator`**, the migration can `SET ROLE` to `app_owner` and then create objects:

```sql
BEGIN;
SET LOCAL ROLE app_owner;

CREATE TABLE app.reports (
  id               TEXT PRIMARY KEY,
  tenant_id        TEXT NOT NULL,
  owner_id         TEXT NOT NULL,
  title            TEXT NOT NULL,
  status           TEXT NOT NULL
                     CHECK (status IN ('draft', 'submitted', 'locked')),
  classification   TEXT NOT NULL DEFAULT 'internal'
                     CHECK (classification IN ('internal', 'restricted')),
  version          BIGINT NOT NULL DEFAULT 1
                     CHECK (version >= 1)
);

CREATE INDEX reports_tenant_owner_idx
ON app.reports (tenant_id, owner_id, id);

COMMIT;
```

Because `app_owner` owns the table, the `app_api_write` login **does not need to own the table to UPDATE it**. Schema changes should run through a deploy pipeline with separate credentials, code review/approval, and migration checks. Using `SET LOCAL ROLE` inside a transaction is one way to scope the role for a migration step; never grant `SET ROLE app_owner` to ordinary runtime workloads.

### 7.4. Grant only the privileges actually needed

Once the table exists, the DBA or `app_owner` grants permissions:

```sql
-- Do not grant broad table privileges to PUBLIC.
REVOKE ALL ON TABLE app.reports FROM PUBLIC;

GRANT USAGE ON SCHEMA app
TO svc_report_reader, svc_report_writer;

-- Read API only needs a non-sensitive subset of columns.
GRANT SELECT (id, tenant_id, title, status, version)
ON TABLE app.reports TO svc_report_reader;

-- Write API needs to read metadata for WHERE/RETURNING and update title/version.
GRANT SELECT (id, tenant_id, owner_id, title, status, classification, version)
ON TABLE app.reports TO svc_report_writer;

GRANT UPDATE (title, version)
ON TABLE app.reports TO svc_report_writer;
```

**Expected outcomes:**

- `app_api_read` cannot `INSERT`, `UPDATE`, `DELETE`, `TRUNCATE`, or ALTER the table.
- `app_api_write` can update `title`/`version` if SQL/RLS conditions pass, **and cannot directly modify `owner_id`, `tenant_id`, `status`, or `classification`**.
- Neither login can `CREATE` objects in schema `app`.
- If a report is classified as `restricted`, the DB `SELECT (title)` privilege **does not by itself know the user's clearance**. The application PEP/RLS must enforce the corresponding condition.

Splitting roles **does not force every system to maintain two separate connection pools**; an architecture with fewer pools may be chosen to balance operational overhead and risk, provided the effective permissions of every credential are measured. A writer role narrower than an all-powerful `app_user` delivers clear risk reduction.

## 8. Column-level grants: an important protection layer with limits

If an API only edits the title, there is no reason for that database login to have `UPDATE owner_id` or `UPDATE status`.

```sql
-- Grant permission to edit title and optimistic version.
GRANT UPDATE (title, version)
ON TABLE app.reports TO svc_report_writer;

-- Examples of operations that should fail for the writer:
-- UPDATE app.reports SET owner_id = 'attacker' WHERE id = 'R42';
-- UPDATE app.reports SET status = 'submitted' WHERE id = 'R42';
```

**However, column privileges do not replace object-level authorization.** If the writer has `UPDATE (title)`, it could still attempt to modify the title **of any row** if tenant/owner predicates or RLS are missing. Column restrictions only prevent changing **data types/attributes**, not accessing **unauthorized rows**.

### Column SELECT differs from column UPDATE

A statement such as:

```sql
UPDATE app.reports
SET title = :validatedTitle,
    version = version + 1
WHERE id = :canonicalReportId
  AND tenant_id = :verifiedTenantId
  AND owner_id = :verifiedActorId
  AND status = 'draft'
  AND version = :expectedVersion
RETURNING id, version;
```

must have `UPDATE` permission on the written columns, and may require `SELECT` on columns referenced in `WHERE`, expressions, or `RETURNING`. That is why the `svc_report_writer` group in the example was granted `SELECT` on the needed metadata columns. **Never resolve a missing-privilege error by granting `SELECT ON ALL TABLES`**; identify the exact columns and operations required.

### Field-level business policy still belongs to the service

A DB role with `SELECT title` does not decide whether user Alice is allowed to view R99's title (BOLA), or whether a `finance_estimate` column may be exposed in an export. Queries need tenant/object predicates or RLS, and serializers/APIs must allowlist fields by user permission and purpose. Views containing derived/aggregate data must also be reviewed to prevent inference via counts, filters, or sorting.

## 9. `PUBLIC`, default privileges, and privilege drift

A database may grant certain default privileges to `PUBLIC`. PostgreSQL typically allows `EXECUTE` on newly created functions to `PUBLIC` by default; default database/schema privileges also depend on version and configuration. A `SECURITY DEFINER` function callable by everyone is dangerous if it performs actions with the owner's privileges.

### Inventorying all privilege paths

Do not inspect only `GRANT SELECT` in a single migration; inspect:

1. **Direct grants:** privileges granted directly to a login or group role.
2. **Role membership:** can a login inherit or `SET ROLE` to another role?
3. **Object ownership:** does a login or reachable role own tables or functions?
4. **`PUBLIC`:** are any privileges granted to all roles?
5. **Default privileges:** will future tables, functions, or sequences automatically receive new grants?
6. **Views/functions/triggers:** indirect privileges through SQL code or security-definer paths.
7. **Superuser/BYPASSRLS/CREATEROLE:** role attributes granting capabilities outside normal table grants.

### Setting conservative defaults for new functions

```sql
-- Run by an appropriate owner/DBA, scoped to the role creating functions.
-- These are global DEFAULT privileges for future functions
-- created by app_owner (IN SCHEMA is omitted in this example).
ALTER DEFAULT PRIVILEGES FOR ROLE app_owner
REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;

-- Revoke broad EXECUTE on EXISTING functions in schema app.
REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA app FROM PUBLIC;
```

Default privileges apply to **objects created later by a specific role**; they do not retroactively alter already-created objects or objects created by other roles. An `ALTER DEFAULT PRIVILEGES ... IN SCHEMA` statement **must not be assumed** to override every global default grant; you must understand grant/revoke precedence and scope. Always test with **a newly created function in a test environment**.

### Be careful with auto-granting SELECT on all new tables

```sql
-- NEEDS REVIEW: automatically opens SELECT on all columns of new tables.
-- ALTER DEFAULT PRIVILEGES FOR ROLE app_owner IN SCHEMA app
-- GRANT SELECT ON TABLES TO svc_report_reader;
```

The illustrative statement above could cause a newly added table containing `api_secret` or `salary` to become readable by the reader role across **all columns**. If policy requires a **column allowlist**, grant permissions explicitly in migrations, use reviewed minimal views, or design default grants accordingly. **Never treat default privileges as a substitute for reviewing new schemas and sensitive data.**

### Revoking permissions must account for inheritance

`REVOKE SELECT ON app.reports FROM app_api_read` will not have the expected effect if the login still **inherits SELECT from `svc_report_reader`**. You must identify the grant source or revoke membership at the right scope, then verify effective privileges. Similarly, revoking a direct grant does not necessarily block an owner or a path through a `SECURITY DEFINER` function.

## 10. Role membership, `SET ROLE`, and connection pooling

Connection pools reuse PostgreSQL sessions; a server may serve many application users and tenants over one database login. Risk arises when a session has its role, tenant setting, `search_path`, or context variables altered and a subsequent request accidentally inherits them.

```sql
-- Illustrated only in an environment with test permissions.
SELECT current_user, session_user;

-- current_user reflects the active execution role,
-- session_user is the original login on a normal connection.
-- SET ROLE switches the execution privilege context per allowed membership.
```

Never switch between `app_api_read`, `app_api_write`, and `app_owner` inside the same runtime pool based on client-controlled parameters. A role that is `NOINHERIT` by default but **can `SET ROLE` to an owner** remains a privilege escalation path if abused.

### Safe pooling strategies

- Separate connection pools/credentials for workloads with **different privilege levels**, especially migrations vs. runtime.
- If using session/transaction-local settings for tenant/actor, **set them on the server from verified context**, never from unverified headers/bodies.
- Use transaction scope (e.g., `SET LOCAL` or `set_config(..., true)`) to minimize the risk of context persisting to the next request; roll back and clean up properly on errors.
- Never allow arbitrary user input into `SET ROLE`, SQL identifiers, `search_path`, or query strings.
- Test pool reuse interleaving alpha/beta users, concurrent requests, workers, and transaction errors.
- Audit database logins/callers, while application audits must preserve the **true actor**: the database may only see a single service login.

**Credential separation is a stronger control than role naming or context variables.** A login that can switch to owner/admin via membership does not achieve true least privilege if an attacker can execute arbitrary SQL.

## 11. Row-Level Security: protecting individual rows by role and context

PostgreSQL **Row-Level Security (RLS)** allows attaching policies that filter rows for `SELECT`/`UPDATE`/`DELETE` or validate rows for `INSERT`/`UPDATE`, alongside table-level privilege checks. RLS helps with tenant isolation and owner-based scoping, but **it does not automatically know the application user** when all requests share a DB login unless the application establishes context securely.

This example focuses on the two logins `app_api_read` and `app_api_write` inside a trusted backend. The policies illustrate **owner-only** access and do not yet support shared ACLs or classifications; those conditions must be added if product policy requires them.

### 11.1. Enabling and defining policies

```sql
-- Run in a privileged migration/owner context.
ALTER TABLE app.reports ENABLE ROW LEVEL SECURITY;

-- Force even the table owner through RLS in normal queries.
-- SUPERUSER/BYPASSRLS remain exceptions; owner still holds policy admin rights.
ALTER TABLE app.reports FORCE ROW LEVEL SECURITY;

CREATE POLICY reports_owner_read
ON app.reports
FOR SELECT
TO svc_report_reader, svc_report_writer
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')
  AND owner_id = NULLIF(current_setting('app.actor_id', true), '')
);

CREATE POLICY reports_owner_update
ON app.reports
FOR UPDATE
TO svc_report_writer
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')
  AND owner_id = NULLIF(current_setting('app.actor_id', true), '')
  AND status = 'draft'
)
WITH CHECK (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')
  AND owner_id = NULLIF(current_setting('app.actor_id', true), '')
  AND status = 'draft'
);
```

If context has not been set, comparing against `NULL` or empty string does not evaluate to `TRUE`, so rows failing the policy are not returned or written. However, this **only holds if no other permissive policy broadens the scope** and the database role is not exempt from RLS.

### 11.2. Querying inside a transaction with server-supplied context

```sql
BEGIN;

-- Only the server, deriving tenant/actor from verified identity, sets context.
SELECT set_config('app.tenant_id', 'alpha', true);
SELECT set_config('app.actor_id', 'user:alice', true);

SELECT id, tenant_id, title, status, version
FROM app.reports
WHERE id = 'R42';

COMMIT;
```

The third argument `true` to `set_config` scopes the value to the **current transaction**, reducing the risk that a pooled connection retains the previous request's tenant/actor. A real service must use **parameterized queries** and a single transaction-bound connection for both setting context and running queries; never concatenate tenant/user strings into SQL.

**Very important limitation:** Custom settings like `app.tenant_id` and `app.actor_id` in this example **can be set by a database session via SQL**. They **are not tamper-proof evidence** if a user or untrusted workload can submit arbitrary SQL under the same login. In a trusted backend architecture, the service must verify session/user/tenant before setting them; for direct DB access by untrusted users, a different isolation model is needed (such as per-principal/tenant logins with proper grants, DB-verified proof, or controlled application boundaries). **RLS using custom GUCs does not cure a SQL injection flaw that lets an attacker overwrite the GUC.**

### 11.3. RLS does not replace table/column privileges

DB user `app_api_read` still needs `SELECT` on the right columns; having an RLS policy without `SELECT` will still be denied. DB user `app_api_write` only has `UPDATE (title, version)`; even if the row policy permits the row, it still cannot `UPDATE owner_id` under the sample grants. **Privileges are the table/column gate; RLS is the row filter.**

### 11.4. Policy combination can open unintended access

PostgreSQL combines multiple RLS policies such that **permissive policies** are generally combined with **OR**, while **restrictive policies** enforce additional **AND** conditions. If someone accidentally adds:

```sql
-- DO NOT DEPLOY: demo policy showing a bug.
-- CREATE POLICY reports_allow_all_read
-- ON app.reports FOR SELECT TO PUBLIC USING (true);
```

then an overly broad SELECT policy can allow any role with SELECT privilege to view more rows than intended, because it expands the set of matching rows. When implementing multiple tenant, ownership, team, and ACL policies, you must verify whether conditions combine as a **union** or **intersection** in the policy engine/DB. A conservative approach ensures the tenant boundary is always an **unbypassable condition**, never a permissive policy that can be OR'd with `USING (true)`.

### 11.5. Who can bypass RLS?

PostgreSQL superusers or roles with `BYPASSRLS` can bypass row security. Table owners are normally exempt from RLS unless `FORCE ROW LEVEL SECURITY` is used; however, owners still retain the ability to **ALTER/DISABLE policies** if permitted. Never use an owner/superuser login for runtime and treat RLS as a guaranteed isolation barrier.

Practical tests must verify **`current_user` and effective role membership** inside the connection pool, and confirm the runtime role **does not** own tables, **does not** have `BYPASSRLS`, and **cannot** `SET ROLE` to a privileged owner. RLS is also not a mechanism for field-level protection, function-level authorization, or MFA.

## 12. Granting function/view access and `SECURITY DEFINER` risks

Sometimes a service should only call a function or view rather than accessing tables directly. This limits the SQL surface **if the function or view is designed safely**.

### `SECURITY INVOKER` vs. `SECURITY DEFINER` functions

| Type | Privileges during execution | Considerations |
|---|---|---|
| **Invoker** (default for normal functions) | Logic runs with the caller's privileges | Caller must already have needed permissions; does not self-escalate |
| **`SECURITY DEFINER`** | Function runs with the **function owner's** privileges | Can expose operations the caller cannot run directly; must be tightly restricted |

A `SECURITY DEFINER` function can become an **escalation path**—for example, a function owned by the table owner that accepts only `report_id` without checking tenant/user and updates any report. If runtime has `EXECUTE` on that function, table grants are no longer the sole limit on that access path.

### Required safeguards when a definer function is unavoidable

1. Carefully evaluate **whether privilege elevation is truly needed**; prefer invoker functions and service-layer checks.
2. The function owner must be a **least-privilege role**, not a superuser or role with `BYPASSRLS` by default.
3. `REVOKE EXECUTE FROM PUBLIC`, and grant `EXECUTE` only to roles that strictly need it functionally.
4. Set a safe `search_path` and schema-qualify objects; prevent attackers from creating objects in a schema searched earlier.
5. Validate inputs, use parameterized/static SQL, and avoid dynamic SQL concatenating caller-supplied identifiers/values.
6. Inside the function, check **resource tenant, trusted actor/principal, action, status, and ownership/ACL** if business rules require it.
7. Audit actions and side effects; test callers across roles/tenants, SQL injection, and indirect call paths.

```sql
-- Example granting access to a function ALREADY audited and safely implemented.
-- Assumes this function exists with a TEXT parameter signature.
REVOKE ALL ON FUNCTION app.read_public_report_status(TEXT) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.read_public_report_status(TEXT)
TO svc_report_reader;
```

`REVOKE/GRANT EXECUTE` alone does not prove the function body is safe. For privilege-elevating functions, review **the definition, owner, `search_path`, owner privileges, and object-check logic**. Never create a `SECURITY DEFINER` function on a sensitive data path merely to "avoid granting SELECT."

### Views and `security_invoker`

Views can hide columns and expose a small projection:

```sql
-- Configure an invoker-style view on PostgreSQL versions supporting this option.
CREATE VIEW app.report_list_public
WITH (security_invoker = true) AS
SELECT id, tenant_id, title, status, version
FROM app.reports;
```

With a `security_invoker` view (available on supporting PostgreSQL versions), permissions on **underlying tables** are checked against the caller; the role needs appropriate source privileges. Under owner/default view semantics, queries may use the **view owner's** permissions on underlying tables, creating a distinct access path; review the owner, RLS behavior, `GRANT SELECT ON VIEW`, and whether sensitive columns appear in the view.

**A view does not automatically guarantee tenant isolation** merely by projecting columns. If its definition omits tenant filtering and the view owner's permissions/effective RLS are wrong, the view can leak rows. In multi-tenant products, test every view directly like a data API.

## 13. Privileges that commonly cause escalation

| Risky privilege/configuration | Why it is dangerous | Mitigation |
|---|---|---|
| Runtime `SUPERUSER` | Effectively bypasses the entire DB permission model | Ban for app runtime; isolate DBA |
| `BYPASSRLS` | RLS ceases to act as a row-level barrier for that role | Grant only for reviewed operational tasks |
| Runtime is table owner | Can ALTER/GRANT and affect RLS | Use a separate `NOLOGIN` owner |
| `CREATEROLE` or role admin options | Can manage memberships/roles outside the use case | Do not grant to APIs/workers |
| `CREATE ON SCHEMA app` | Can create functions/objects, causing search-path shadowing/hijacking | Migration/owner only; lock down `search_path` |
| `EXECUTE` on unsafe definer function | Privilege escalation via stored code | Restrict function, owner, and body |
| `UPDATE owner_id/tenant_id/role_id` | Mass assignment / resource takeover | Column grants + separate service permissions |
| `TRUNCATE` on business tables | Bulk deletion outside normal row semantics | Do not grant to runtime |
| `SELECT` on tables with secrets/PII | Data exposure even if hidden in app UI | Views/column grants and data classification |
| `CREATE EXTENSION`/untrusted language | Expands execution capabilities/scope depending on extension | DBA controls deployments/extensions |
| Runtime role can `SET ROLE app_owner` | Circumvents intended least privilege | Never grant SET membership to privileged roles |
| One credential for read/write/migration | A single flaw compromises every capability | Separate identities/pools and secrets by workload |

**Proactively assess blast radius:** if SQL injection allows an attacker to run an arbitrary SQL statement using database login `app_api_read`, what can they read? If the `app_api_write` credential leaks, which columns and rows can be updated? If the answer is "everything in the database," the role model has not met its goal.

## 14. Combining roles, RLS, and service PEP when reading data

A report-reading API typically follows these steps:

```mermaid
sequenceDiagram
    autonumber
    participant U as User / Browser
    participant A as Report API / PEP
    participant P as PDP + PIP
    participant C as DB pool (app_api_read)
    participant DB as PostgreSQL privilege + RLS
    U->>A: GET /tenants/alpha/reports/R42
    A->>A: Verify identity + tenant membership
    A->>P: CanRead(user, R42, alpha, context)?
    P-->>A: Permit / Deny / Indeterminate
    alt Permit
        A->>C: BEGIN; set verified tenant/actor transaction-local
        C->>DB: SELECT allowlisted columns FROM app.reports
        DB->>DB: Check role SELECT + RLS (if enabled)
        DB-->>C: Only rows permitted by DB policy
        C-->>A: In-scope metadata/record
        A->>A: Project field-level DTO, obligations/audit
        A-->>U: Authorized response
    else Not Permit
        A-->>U: Deny/unavailable, do not query/disclose unauthorized data
    end
```

There are three distinct layers here:

1. **Application PEP/PDP:** proves the real user is allowed to invoke `report:read` and read R42 in the right tenant.
2. **Database privileges:** cap the maximum actions credential `app_api_read` can perform (only SELECT on permitted columns).
3. **RLS/SQL predicates:** reduce the chance that a query missing tenant/owner filters returns out-of-scope rows.

**Never treat any one of the three layers as an absolute replacement for the other two.** If the service PEP mistakenly returns Permit for R99, owner-only RLS can still block it as defense in depth. If RLS is bypassed due to an owner login or spoofed custom context, application policy must still protect the user. If both are bypassed, column privileges still limit part of the damage, though they cannot protect data legitimately readable under broad SELECT grants.

## 15. TypeScript example: coordinating service PEP and narrow database roles

In this example, the `ReportWriteService.updateTitle` use case runs under **database login `app_api_write`**. It still checks Alice's business role in the tenant, ownership, classification, and report status **before writing**. The DB login can only update `title`/`version` per the grants in section 7; RLS and SQL include tenant/owner/status/version predicates.

### 15.1. Subject, context, report, and decision

```ts
type Permission = "report:read" | "report:update";

type SubjectFacts = Readonly<{
  id: string;
  active: boolean;
  memberTenantIds: readonly string[];
  permissionsByTenant: Readonly<Record<string, readonly Permission[]>>;
  clearance: "internal" | "restricted";
}>;

type TrustedRequestContext = Readonly<{
  actorId: string;
  tenantId: string;
  sessionValid: boolean;
  requestId: string;
}>;

type ReportFacts = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "submitted" | "locked";
  classification: "internal" | "restricted";
  version: number;
}>;

type Decision =
  | { effect: "Permit"; reason: string }
  | { effect: "Deny"; reason: string }
  | { effect: "Indeterminate"; reason: string };

const deny = (reason: string): Decision =>
  ({ effect: "Deny", reason });
const unknown = (reason: string): Decision =>
  ({ effect: "Indeterminate", reason });

function decideTitleUpdate(
  subject: SubjectFacts,
  ctx: TrustedRequestContext,
  report: ReportFacts,
): Decision {
  if (!subject.id || !ctx.actorId || !ctx.tenantId ||
      !report.id || !report.ownerId || !report.tenantId ||
      !Array.isArray(subject.memberTenantIds) ||
      !Number.isSafeInteger(report.version) || report.version < 1 ||
      (report.classification !== "internal" &&
       report.classification !== "restricted"))
    return unknown("missing_or_invalid_attributes");

  if (!ctx.sessionValid || !subject.active ||
      ctx.actorId !== subject.id)
    return deny("subject_or_session_invalid");

  if (report.tenantId !== ctx.tenantId ||
      !subject.memberTenantIds.includes(ctx.tenantId))
    return deny("tenant_not_authorized");

  const permissions = subject.permissionsByTenant[ctx.tenantId];
  if (!Array.isArray(permissions))
    return unknown("entitlements_unavailable");
  if (!permissions.includes("report:update"))
    return deny("function_permission_missing");

  if (report.ownerId !== subject.id)
    return deny("not_report_owner");
  if (report.status !== "draft")
    return deny("report_not_draft");
  if (report.classification === "restricted" &&
      subject.clearance !== "restricted")
    return deny("classification_clearance_missing");

  return { effect: "Permit", reason: "title_update_allowed" };
}
```

**This sample policy only allows the owner to edit**, not an ACL editor or delegated principal. If the product supports ACL-based sharing/editing, **both the PDP/service and RLS/SQL predicates** must be extended consistently—never just add `OR isEditor` in the UI. A tenant-level `report:update` permission does not grant access to every report in the tenant.

### 15.2. Repository with a transaction-bound connection

```ts
interface DbTx {
  query<T>(
    sql: string,
    params?: readonly unknown[],
  ): Promise<{ rows: T[] }>;
}

interface DbPool {
  // Real implementation must ensure same connection, BEGIN/COMMIT,
  // rollback on exception, and context cleanup on release.
  withTransaction<T>(work: (tx: DbTx) => Promise<T>): Promise<T>;
}

interface SubjectPip {
  loadCurrent(subjectId: string): Promise<SubjectFacts | null>;
}

type UpdateResult =
  | { kind: "updated"; newVersion: number }
  | { kind: "denied" }
  | { kind: "not_found_or_denied" }
  | { kind: "conflict" }
  | { kind: "unavailable" };

function parseReportId(value: unknown): string | null {
  return typeof value === "string" && /^R[0-9]{1,12}$/.test(value)
    ? value : null;
}

function parseTitle(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const title = value.trim();
  return title.length >= 1 && title.length <= 200 ? title : null;
}

class ReportWriteService {
  constructor(
    private readonly pip: SubjectPip,
    private readonly pool: DbPool, // credential = app_api_write
  ) {}

  async updateTitle(
    ctx: TrustedRequestContext,
    candidateId: unknown,
    candidateTitle: unknown,
  ): Promise<UpdateResult> {
    const id = parseReportId(candidateId);
    const title = parseTitle(candidateTitle);
    if (!id || title === null || !ctx.sessionValid ||
        !ctx.actorId || !ctx.tenantId)
      return { kind: "denied" };

    let subject: SubjectFacts | null;
    try {
      subject = await this.pip.loadCurrent(ctx.actorId);
    } catch {
      return { kind: "unavailable" };
    }
    if (!subject) return { kind: "denied" };

    try {
      return await this.pool.withTransaction(async tx => {
        // Server-verified context. Never use arbitrary body/header values.
        await tx.query(
          "SELECT set_config('app.tenant_id', $1, true), " +
          "set_config('app.actor_id', $2, true)",
          [ctx.tenantId, ctx.actorId],
        );

        const current = await tx.query<ReportFacts>(
          "SELECT id, tenant_id AS \"tenantId\", " +
          "owner_id AS \"ownerId\", status, classification, version " +
          "FROM app.reports WHERE id = $1 AND tenant_id = $2",
          [id, ctx.tenantId],
        );
        // Real adapter must map snake_case/aliases and validate runtime types.
        const report = current.rows[0];
        if (!report) return { kind: "not_found_or_denied" };

        const decision = decideTitleUpdate(subject, ctx, report);
        // Write decision audit to a durable port per actual policy.
        if (decision.effect === "Indeterminate")
          return { kind: "unavailable" };
        if (decision.effect !== "Permit")
          return { kind: "denied" };

        const updated = await tx.query<{ version: number }>(
          "UPDATE app.reports " +
          "SET title = $1, version = version + 1 " +
          "WHERE id = $2 AND tenant_id = $3 AND owner_id = $4 " +
          "AND status = 'draft' AND version = $5 " +
          "RETURNING version",
          [title, report.id, ctx.tenantId, ctx.actorId, report.version],
        );
        return updated.rows.length === 1
          ? { kind: "updated", newVersion: updated.rows[0].version }
          : { kind: "conflict" };
      });
    } catch {
      // Never fall back to Permit on DB permission, connection, or SQL errors.
      return { kind: "unavailable" };
    }
  }
}
```

**This is educational design code, not a complete production module:** `DbPool.withTransaction` must be implemented safely, `SubjectPip` needs an authoritative source, `TrustedRequestContext` must be constructed via server-side authentication, SQL results must be validated at runtime, and audits/obligations must be enforced before/atomically with side effects per policy. For mandatory auditing, a transactional outbox and correlation IDs can prevent confusing `Permit` with `commit`.

### Why are both the service and database roles needed?

If Alice calls `ReportWriteService.updateTitle` on Bob's R99, `decideTitleUpdate` denies it due to ownership. If a developer forgets a guard while the query still runs as `app_api_write`, owner-only RLS and `WHERE owner_id = :actor` can still block it. If a developer attempts to change `owner_id` from the request, the login lacks `UPDATE (owner_id)`. **Each layer catches a different class of mistake.**

However, if an attacker can execute arbitrary SQL under the writer credential, they could try modifying `app.actor_id`/`app.tenant_id` because GUCs are mutable, or run other statements within the role's scope. Therefore, you must still **prevent SQL injection, restrict credentials, validate inputs, and audit**—never treat GUC-based RLS as a standalone security boundary against malicious SQL.

## 16. Conditional writes and TOCTOU control

A service `Permit` is decided against a snapshot at time T1. At T2, roles, ACLs, ownership, or report status may change; at T3, the repository writes:

```text
T1: Alice has report:update, R42 owned by Alice, status=draft, version=8.
T2: R42 changes owner to Bob or status=locked, version=9.
T3: A stale request attempts to UPDATE R42's title.
```

An `UPDATE WHERE id = :id` could still commit an unauthorized write. A statement containing `tenant_id`, `owner_id`, `status`, and `version` returns **0 rows** if those conditions no longer hold, so the PEP must not report success or drop predicates on retry.

```sql
UPDATE app.reports
SET title = :validatedTitle,
    version = version + 1
WHERE id = :canonicalReportId
  AND tenant_id = :verifiedTenantId
  AND owner_id = :verifiedActorId
  AND status = 'draft'
  AND version = :expectedVersion
RETURNING id, version;
```

**Database roles and SQL predicates complement each other:**

- **Role:** restricts which tables and columns a workload can UPDATE.
- **Predicate/RLS:** constrains row, tenant, and state at the moment of write.
- **Service PEP/PDP:** verifies business permissions and conditions outside the DB, such as MFA, delegation, tenant role, or classification.

### Synchronizing permissions from systems outside the DB

If the `editor` role in an external entitlement service is revoked **after PDP Permit but before DB commit**, the report's version may still be 8. A PostgreSQL transaction **is not automatically atomic** with role changes in an external service. You must define freshness guarantees (such as entitlement revisions, short-lived proofs, rechecks close to commit, shared transactions where feasible, or irreversible approval workflows within bounded windows).

An API `Permit` cache **must not be used indefinitely** simply because the DB writer still holds its credential. Database grants are not automatically revoked when Alice's application role is revoked; both layers require coordinated operational mechanisms.

## 17. Sequences, INSERT, DELETE, bulk operations, and admin functions

DB authorization is not just `SELECT` and `UPDATE`. When a service creates records or purges data, other privileges and side-effect paths must be controlled.

### Creation (INSERT) and sequences

Suppose the system has a `svc_report_creator` workload permitted to create reports. Beyond the application `report:create` permission on the tenant/collection/parent, the workload's login needs `INSERT` on the table and may need sequence privileges if the schema uses `SERIAL`/`nextval`.

```sql
-- Assumes DBA/migration already created NOLOGIN role svc_report_creator
-- and table app.report_jobs with an id column backed by its own sequence.
-- This is a privilege example, not a template to grant all permissions.
GRANT USAGE ON SCHEMA app TO svc_report_creator;
GRANT INSERT (id, tenant_id, owner_id, title, status, version)
ON TABLE app.reports TO svc_report_creator;

-- Only when a specific sequence is actually used:
-- GRANT USAGE ON SEQUENCE app.report_jobs_id_seq TO svc_report_creator;
```

Restricting INSERT columns still does not prevent a client from supplying `tenant_id=beta` or `owner_id=bob`. The service must populate those values from verified context and authorized parent resources; RLS `WITH CHECK` or appropriate constraints/triggers can reject cross-tenant new rows. **If a role does not need to insert, do not grant INSERT "for later."**

### DELETE, TRUNCATE, and maintenance

`DELETE FROM reports WHERE id=:id` requires the `report:delete` permission, object/tenant/retention policies, and the `DELETE` DB privilege on an appropriate execution role. `TRUNCATE` deletes many rows with different semantics than DELETE and does not apply RLS as a normal row-level filter; only an approved migration/maintenance path should have it.

When **retention purges** are needed, use a system principal scoped to `retention:purge_expired`, a database login with narrow delete privileges, and SQL predicates on tenant, cutoff, and legal hold; never spoof `actorId=admin` to let a worker delete arbitrary data.

### Bulk/ETL and exports

An exporter may need to read thousands of reports, yet application `report:export`, object ACLs, tenant boundaries, and field classifications must still be enforced. If it uses a database login with `SELECT *` on every table, a query or URL bug can cause broad exposure. Better practices:

- Separate the export worker's role from write API roles.
- Restrict sources to required views/projections/tables/columns and explicitly define row/tenant access.
- Protect job intent and output files across **creation, download, sharing, expiration, and revocation**.
- Never use DB privileges to infer user `Permit` when a worker acts on behalf of multiple users.

### Functions and triggers with hidden side effects

An `UPDATE title` can fire triggers that write audit logs, enqueue outbox notifications, or modify other tables. When reviewing DB privileges, inspect **trigger/function owners, `EXECUTE`, and the dependency graph** to understand side effects. Column grants block direct updates to a column, but **code running inside a privileged function/trigger** can still mutate more broadly. Those code paths require business tests and corresponding least privilege.

## 18. SQL injection and why narrow roles only reduce blast radius

If a service concatenates SQL:

```ts
// WRONG: client-supplied value is concatenated into the query.
const query =
  "SELECT id, title FROM app.reports WHERE id = '" +
  req.params.reportId + "'";
const data = await database.query(query);
```

an attacker can attempt to alter the query's semantics. **Least-privilege database roles** limit which objects and operations a credential can invoke, but do not replace:

1. **Parameterized queries** for values—never concatenate SQL from client strings.
2. Identifier allowlists if clients select sort/filter fields; parameter binding generally cannot be used directly for table/column names.
3. Runtime input validation and server-side action mapping.
4. Service PEP checks for actor/action/resource/tenant and response projection.
5. RLS/tenant predicates designed around clear trust boundaries.
6. Database roles without ownership, DDL, role admin, or `SET ROLE` escalation paths.

Even with a read-only role that cannot UPDATE, SQL injection can **read data from any row/column that role has SELECT on**, or in GUC-based RLS designs attempt to overwrite `app.actor_id`/`app.tenant_id`. Hence **RLS relying on session-set variables is not a complete defense against SQL injection**. If the threat model assumes an attacker achieves arbitrary SQL execution under a runtime role, you must ensure credential scope and DB actor evidence cannot be forged via normal SQL, or eliminate arbitrary SQL execution paths.

### Defense in depth does not make a bug completely safe

| Bug | Least-privilege role can limit | Still must address |
|---|---|---|
| SQL injection in read API | Prevents DDL/UPDATE if role is SELECT-only | Unauthorized reads within SELECT scope; RLS spoofing, exfiltration |
| IDOR on `GET /reports/:id` | Owner/tenant RLS may block it | Service object authorization and ACL policy |
| Mass assignment of `ownerId` | UPDATE column grant blocks direct modification | API DTO allowlists, separate transfer-owner action |
| Export query selects wrong fields | Column-level SELECT restricts columns | Object/tenant/field policy, count/search inference |
| Credential leak | Not all tables/columns are accessible | Secret rotation, network controls, RLS, audit |
| App role revoked | Database login still exists | PDP/entitlement freshness and credential lifecycle |

## 19. Role lifecycle: provisioning, changes, revocation, and rotation

Defining DB roles cleanly **on day one** is not enough. Over many migrations, hotfixes, and incidents, privileges tend to expand (*privilege creep*).

### Privilege change workflow

1. **Proposal:** specify which workload needs new permissions, which objects/columns, for which action/tenant purpose, and why existing permissions are insufficient.
2. **Assessment:** evaluate the role membership graph, default privileges, ownership/`SECURITY DEFINER`, runtime exposure, and access to sensitive data.
3. **Review/approval:** DBA/security and data owners approve according to risk level.
4. **Testing:** run migrations in a test environment, testing the role matrix and application access paths.
5. **Deployment:** apply DDL/GRANT via a privileged migration role, never via runtime API paths.
6. **Observation:** verify effective privileges, deny logs, query failures, RLS scope, and performance.
7. **Revocation/rollback:** have a way to revoke mistaken grants; remember object/function owners and role memberships can create indirect privilege paths.

### When schemas add new columns or tables

A new `app.payroll` table may appear in a later migration. **Never automatically include reader/export roles in `SELECT ON ALL TABLES`** before knowing data sensitivity. An `employee_bank_account` column added to reports must likewise not be exposed automatically in APIs, views, JSON exports, or data warehouses. Role restrictions, DTO projections, and data classification reviews must be updated in sync.

### Revoking privileges can break other access paths

`REVOKE` can disrupt running workers/jobs, dependent functions/views, or migrations. Never resolve an incident by temporarily granting `GRANT ALL` to runtime. Identify the exact missing privilege from logs and tests, grant only what is necessary, and plan rollout/rollback. Whenever an over-broad grant is discovered, check **whether out-of-scope data was already accessed**—fixing DDL alone is not enough.

### Credential rotation does not change database role policy

Rotating passwords/tokens reduces risk from old credentials, but **does not narrow a role's privileges** if the role still has `SUPERUSER` or SELECT on all tables. Conversely, revoking table permissions does not automatically terminate all active connections/session tokens in every scenario. You need procedures to revoke/terminate sessions, rotate secrets, inspect connection pools, refresh workload identities, and audit access around incidents.

## 20. Privilege inventory and DB role auditing

Build a recurring report of database principals and effective grants:

```sql
-- Requires an operational/metadata-reading account with appropriate privileges.
SELECT rolname, rolcanlogin, rolsuper,
       rolcreatedb, rolcreaterole, rolbypassrls
FROM pg_roles
WHERE rolname IN (
  'app_owner', 'app_migrator',
  'svc_report_reader', 'svc_report_writer',
  'app_api_read', 'app_api_write'
)
ORDER BY rolname;

-- Grants visible through information_schema to the inspecting role.
SELECT grantee, table_schema, table_name, privilege_type
FROM information_schema.table_privileges
WHERE table_schema = 'app'
ORDER BY grantee, table_name, privilege_type;
```

`information_schema` does not necessarily surface every effective privilege path or full role membership/ownership context to the querying user; combine DB system catalogs, privilege inspection functions, and appropriate inventory tooling. Do not treat the queries above as a complete audit.

### Checking specific effective privileges

```sql
SELECT
  has_schema_privilege('app_api_read', 'app', 'USAGE')
    AS reader_schema_usage,
  has_table_privilege('app_api_read', 'app.reports', 'SELECT')
    AS reader_table_select,
  has_column_privilege(
    'app_api_read', 'app.reports', 'title', 'SELECT'
  ) AS reader_can_read_title,
  has_column_privilege(
    'app_api_write', 'app.reports', 'title', 'UPDATE'
  ) AS writer_can_update_title,
  has_column_privilege(
    'app_api_write', 'app.reports', 'owner_id', 'UPDATE'
  ) AS writer_can_transfer_owner,
  has_schema_privilege('app_api_write', 'app', 'CREATE')
    AS writer_can_create_object;
```

**Important:** `has_table_privilege(...,'SELECT')` has different semantics from "can this role SELECT all columns" under certain column-level grant configurations; inspect **per-column privileges** whenever policy requires field restrictions. Nor do `has_*_privilege` functions prove how many rows real SQL will return under RLS or whether the role reflects user Alice's business permissions.

### Two-layer audit sources

| Layer | What it records | What it cannot know on its own |
|---|---|---|
| **DB access/audit** | Login/`current_user`, queries/object/role changes, execution/errors, sessions/connections | The real application user if multiple users share one pool |
| **Application/PDP** | Actor, action, resource, tenant, policy version, Permit/Deny/Indeterminate | Whether every SQL row actually committed without correlation |
| **Operation/outbox** | Command/job ID, transaction/row outcome, version, committed events | Why the user had permission if not linked to the decision audit |

Attach a server-generated request/correlation ID for investigation, but never write an actor ID from a spoofable HTTP header into DB audits as verified fact. Never log raw database passwords, secrets, access tokens, payroll/PII, or sensitive full query parameters.

### Signs of privilege drift

- A runtime login unexpectedly gains `CREATE` on a schema, `BYPASSRLS`, `CREATEROLE`, or object ownership.
- `PUBLIC` gains `EXECUTE` on a new definer function capable of modifying data.
- Default `GRANT SELECT ON TABLES` exposes a new payroll table to a reader role.
- An export worker receives `UPDATE` or an API writer receives `DELETE` without a valid use case.
- New role membership allows `SET ROLE app_owner` or an administrative role.
- RLS is disabled, a `USING(true)` policy is added, or a connection pool runs as superuser.
- A service returns cross-tenant data after privilege additions or view changes.

Monitoring only detects and supports investigation; **unauthorized reads and writes must still be blocked at execution time by policies and privileges**.

## 21. When the DB denies: fail closed without hiding configuration errors

A narrow database role may cause SQL to fail with `permission denied for table`, `permission denied for schema`, or `permission denied for sequence`. This is often a **useful signal**, not a reason to grant broad permissions:

| Symptom | What to investigate | What NOT to do |
|---|---|---|
| Read API cannot read table | Schema `USAGE`, column/table `SELECT`, membership, RLS | Grant `ALL ON ALL TABLES` to runtime |
| Writer cannot update title | `UPDATE (title, version)`, `SELECT` metadata, RLS, status/version | `SET ROLE` to owner to bypass guards |
| Insert fails on sequence | Appropriate sequence `USAGE`, ID type, owner/column/default | Grant `ALL ON ALL SEQUENCES` unscoped |
| Select returns 0 rows after enabling RLS | Tenant/actor context, policy `USING`, role bypass/ownership, actual object | Disable RLS because "the API returned 404" |
| Function returns permission denied | `EXECUTE` grant, body, and dependencies | Grant `EXECUTE TO PUBLIC` on all functions |
| Migration cannot ALTER table | Active deploy role, ownership, `SET ROLE`, dependencies | Make API runtime the table owner |
| PDP role cannot query PIP | PIP DB role, data source, network, timeout | Turn `Indeterminate` into Permit |
| Job fails due to revoked grant | Job policy/current authority vs. bounded grant | Retry as superuser or extend permissions indefinitely |
| Update committed but API lost response | Transaction/idempotency/audit outcome | Blindly retry causing double writes or side effects |

### Database errors differ from business Denies

If Alice is not authorized to view R99, application policy should deny it at the service; RLS may return **0 rows** and the endpoint may mask it as 404 depending on policy. However, if `app_api_read` suddenly loses `SELECT title`, that is likely a **deployment bug or grant drift**, not Alice lacking a role. Returning 403 to every user can hide an outage; the service should log the internal error safely and return `unavailable` or an appropriate status code, **and never fall back to a higher-privilege credential**.

### Do not assume RLS returning 0 rows means a resource does not exist

RLS intentionally hides out-of-scope rows. When a query returns 0 rows, an API may choose `404` to avoid disclosing the record's existence; that does not mean the object does not exist in the database. Audits or separately authorized admin workflows may need to distinguish "does not exist" from "not permitted to view," but must never leak detailed reasons to an unauthorized actor.

### Transactions and side effects

An update failure inside a transaction must roll back uncommitted changes as designed. External side effects such as emails, files, or messages may already have occurred if code emitted them **before commit**. Use transactional outboxes, idempotency, and proper staging/commit ordering. **DB roles block out-of-privilege SQL; they cannot unsend an email already dispatched.**

## 22. Database role test matrix

Prepare an isolated test environment:

- Database `authz_lab`, schema `app`, and table `app.reports` as in section 7.
- `app_owner` owns the table as `NOLOGIN`; `app_migrator` deploys via `SET ROLE app_owner`; runtime only uses `app_api_read` or `app_api_write`.
- Tenant `alpha` contains R42 (owner `user:alice`, `draft`, internal), R99 (owner `user:bob`, `draft`, internal), R77 (owner Alice, `locked`), and R88 (owner Alice, restricted); tenant `beta` contains B17 (owner Alice, `draft`).
- In the application, Alice has `report:read`/`report:update@alpha`, and only `report:read@beta`. Bob has not granted Alice an ACL on R99.
- Illustrative owner-only RLS is enabled with backend-set session context. Cases requiring editor ACLs or distinct clearances must be tested with correspondingly extended policies.

| ID | Scenario | Outcome to prove |
|---|---|---|
| D01 | `app_api_read` has schema USAGE + SELECT title on R42 with valid context | SELECTs granted columns on valid owner row |
| D02 | `app_api_read` attempts UPDATE title on R42 | DB permission denied, no write |
| D03 | `app_api_read` attempts INSERT/DELETE/TRUNCATE | Lacks corresponding privileges |
| D04 | `app_api_read` attempts ALTER TABLE app.reports | Lacks ownership/DDL privileges |
| D05 | `app_api_write` UPDATEs title on draft R42 with valid context | Updates the exact row when service and SQL Permit |
| D06 | `app_api_write` attempts UPDATE `owner_id` on R42 | Rejected by column privilege |
| D07 | `app_api_write` attempts UPDATE `tenant_id` on R42 | Rejected by column privilege |
| D08 | `app_api_write` attempts UPDATE `status=approved` | Lacks column privilege and workflow action |
| D09 | `app_api_write` attempts `DROP TABLE` or `TRUNCATE` | Lacks owner/maintenance privileges |
| D10 | Reader attempts `SELECT classification`/`owner_id` without column grant | Only granted columns are accessible |
| D11 | Writer SELECTs `owner_id`/`status`/`version` for WHERE clause | Scoped metadata SELECT works without opening other tables |
| D12 | Reader lacks schema USAGE despite direct SELECT grant | Qualified table access denied per schema privilege |
| D13 | Role without `CONNECT` on `authz_lab` | Cannot connect if no PUBLIC/other grant remains |
| D14 | Login attempt impersonating `app_owner` | `NOLOGIN` owner is not a service login |
| D15 | `app_api_write` attempts `SET ROLE app_owner` | Disallowed by membership |
| D16 | `app_migrator` deploys DDL via valid `SET ROLE app_owner` | DDL succeeds only in the deploy workflow |
| D17 | API runtime connects using `app_migrator` credential | Architecture/secret configuration test flags violation |
| D18 | Runtime unexpectedly receives `SUPERUSER` or `BYPASSRLS` | Privilege audit fails; must be revoked |
| D19 | `CREATE ON SCHEMA app` granted to reader | Negative audit catches privilege creep |
| D20 | `PUBLIC` has `EXECUTE` on unsafe `SECURITY DEFINER` | Test detects indirect privilege escalation |
| D21 | New function created after default privilege change | Default privileges correct and not exposed to PUBLIC outside policy |
| D22 | Reader role inherits SELECT via group membership | Effective privileges match; tests both direct and inherited grants |
| D23 | Direct grant revoked while role still inherits via group | Effective-privilege test proves REVOKE was insufficient; fixes source grant |
| D24 | Unauthorized user tries connecting as `NOLOGIN` group role | Direct login with group role blocked |
| D25 | Reader SELECTs R42 with `tenant=alpha`, `actor=alice` | Owner/tenant RLS returns the expected row |
| D26 | Reader SELECTs R99 in same tenant owned by `bob` | RLS returns 0 rows, does not expose R99 |
| D27 | Reader with `tenant=beta` tries reading alpha's R42 | Blocked by RLS tenant boundary |
| D28 | RLS tenant/actor context unset | Fails closed; does not default to SELECTing entire table |
| D29 | Tenant name in client body differs from verified authn tenant | Service does not use body to set RLS context |
| D30 | Pooled connection runs alpha then beta | Transaction-local context does not leak across requests |
| D31 | Backend transaction error/rollback during tenant switch | Context cleaned up; does not reuse previous request's actor |
| D32 | Owner role reads table without FORCE RLS via privileged login | Test detects owner bypass and verifies threat model |
| D33 | Table has ENABLE RLS but runtime has BYPASSRLS | Test detects RLS is no longer a barrier |
| D34 | Permissive SELECT policy `USING(true)` added | Test detects unintended row expansion |
| D35 | Writer uses spoofed `app.actor_id` via SQL injection capability | Threat-model test proves GUCs are not tamper-proof |
| D36 | Application checks Alice owns R42, but SQL writes R99 from body | Canonical ID/binding blocks IDOR |
| D37 | R42 ownership changes to Bob before UPDATE | Owner/version predicate returns 0 rows, no write |
| D38 | R42 transitions to `locked` before UPDATE | Status/version predicate blocks write |
| D39 | Writer updates title with mismatched report version | No lost update; conflict returned |
| D40 | Alice's app role revoked while DB login still has UPDATE | Service PEP Denies; does not rely on DB grant to Permit |
| D41 | PIP/PDP times out while DB writer can still connect | Indeterminate, does not execute |
| D42 | Input `sortBy` or `tableName` passed as arbitrary SQL identifier | Allowlist/parameterization prevents injection |
| D43 | SQL injection in reader attempts UPDATE/CREATE | DB privileges limit impact, still test exfiltration risk |
| D44 | Writer has `UPDATE (title)` while query omits tenant/owner | RLS/SQL test blocks wrong row; not relying solely on column grants |
| D45 | App frontend hides secret field while reader DB login has SELECT on it | Privilege/data-flow test catches over-grant |
| D46 | Default `GRANT SELECT ON TABLES` applies to new payroll table | Schema review/test catches data exposure |
| D47 | View created by privileged owner, reader granted SELECT on view | Inspect view definition, owner/RLS, and field leakage |
| D48 | `security_invoker` view created while role lacks base table rights | Does not gain access merely via view SELECT |
| D49 | Definer function uses `search_path` containing attacker-writable schema | Review/test catches object hijacking |
| D50 | Sequence-backed insert has INSERT right without sequence privilege | Error handled or narrow sequence grant added only if needed |
| D51 | Export worker uses API writer credential | Architecture test flags separation failure |
| D52 | Export job includes Bob's report where Alice has no ACL | Data service/RLS/field policy blocks unauthorized export |
| D53 | Batch update of R42 and R99 where Alice only owns R42 | R99 untouched; partial vs. all-or-nothing policy explicit |
| D54 | New migration grants SELECT on all tables to API role | Privilege diff/review and regression test catch it |
| D55 | DBA revokes writer privilege while connections stay open | Managed via tested revoke/terminate/refresh strategy |
| D56 | DB audit only records `app_api_write`, omitting actor Alice | App audit supplies actor/tenant/action/resource and correlation |
| D57 | Audit/monitoring logs raw tokens or report PII | No secrets exposed and log access controls enforced |
| D58 | Role has table privilege without app object permission | Does not return data or mutate for unauthorized user |
| D59 | App grants object permission while DB login lacks column grant | Configuration error handled fail-closed; never switches to owner |
| D60 | Deployed code adds `bankAccount` field and view/API emits raw entity | Field allowlist + DB column review block exposure |

### How to evaluate tests

**Do not assert only that the API returns 403.** For D02–D09 and D37–D40, verify rows and versions **remain unchanged** in the database. For D25–D35, connect with the true effective DB login/context and observe the actual row set and privileges. For D45–D49 and D60, inspect data in HTML/JSON/views/exports rather than only table grants. For D54–D56, verify privilege diffs, connection state, and audit events.

Include **passing Permit cases** like D01, D05, and D25 alongside Deny cases. A misconfigured database role that cannot read anything can pass every negative test while the application fails completely. Test across **at least two tenants and two owners within the same tenant** to separate BOLA from tenant isolation.

## 23. SQL integration tests: proving which role can do what

The following test snippets are strictly for an **isolated test database**, executed by a runner/CI authorized to create fixtures and switch roles. PostgreSQL does not provide an `EXPECT ERROR` syntax in plain SQL; statements marked `EXPECT ERROR` must run **in separate transactions/test cases**, asserting the error code and rolling back.

### 23.1. Check attributes and privileges first

```sql
-- Inspect the roles themselves and selected explicit privileges.
SELECT rolname, rolcanlogin, rolsuper, rolcreaterole, rolbypassrls
FROM pg_roles
WHERE rolname IN ('app_owner', 'app_api_read', 'app_api_write');

SELECT
  has_column_privilege(
    'app_api_read', 'app.reports', 'title', 'SELECT'
  ) AS read_title,
  has_column_privilege(
    'app_api_read', 'app.reports', 'title', 'UPDATE'
  ) AS read_cannot_write_title,
  has_column_privilege(
    'app_api_write', 'app.reports', 'title', 'UPDATE'
  ) AS writer_can_write_title,
  has_column_privilege(
    'app_api_write', 'app.reports', 'owner_id', 'UPDATE'
  ) AS writer_cannot_transfer_owner;
```

Expected: `read_title = true`, `read_cannot_write_title = false`, `writer_can_write_title = true`, and `writer_cannot_transfer_owner = false`. This is a **DB-level privilege check**, not a test of Alice's application role.

### 23.2. Test reader against RLS-protected data

Suppose the DBA seeded R42 for `user:alice` and R99 for `user:bob` **before enabling RLS policies or via a valid seeding procedure**, and a role-switching test harness executes:

```sql
BEGIN;
SET LOCAL ROLE app_api_read;
SELECT set_config('app.tenant_id', 'alpha', true);
SELECT set_config('app.actor_id', 'user:alice', true);

SELECT id, title, status
FROM app.reports
WHERE id IN ('R42', 'R99')
ORDER BY id;

ROLLBACK;
```

Expected: only **R42** (if that row belongs to Alice). `ROLLBACK` restores the role/session settings in the test connection at transaction boundaries. Similarly test `tenant=beta` and missing context to verify R42 is not returned.

### 23.3. Test that reader cannot write

```sql
-- Run in a separate test because the failing statement may abort the transaction.
BEGIN;
SET LOCAL ROLE app_api_read;
SELECT set_config('app.tenant_id', 'alpha', true);
SELECT set_config('app.actor_id', 'user:alice', true);

-- EXPECT ERROR: permission denied (role lacks UPDATE).
UPDATE app.reports SET title = 'khong duoc' WHERE id = 'R42';

ROLLBACK;
```

The test framework must **catch the expected SQL error**; if the transaction enters an aborted state, the test driver must roll back per contract and not run further assertions in the aborted transaction. Never run an UPDATE under a high-privilege login while merely "simulating a reader" via an app variable `role=reader`.

### 23.4. Test writer column and row privileges

```sql
BEGIN;
SET LOCAL ROLE app_api_write;
SELECT set_config('app.tenant_id', 'alpha', true);
SELECT set_config('app.actor_id', 'user:alice', true);

UPDATE app.reports
SET title = 'Duoc sua', version = version + 1
WHERE id = 'R42'
  AND tenant_id = 'alpha'
  AND owner_id = 'user:alice'
  AND status = 'draft'
  AND version = 1
RETURNING id, version;

ROLLBACK; -- preserve fixture state
```

If the fixture version is not 1, substitute the actual read/validated version. Next, test R99 (owner Bob), R77 (locked), B17 (tenant beta), and `UPDATE owner_id` in separate tests, confirming **0 rows or permission denied** at the appropriate blocking layer.

### 23.5. Test real roles, not only decision logic

An application can pass unit tests for `decidePermission` cleanly yet deploy to production with `postgres` or `app_owner` credentials. Integration tests must therefore verify:

- The actual login used by the service, `current_user`, role attributes, and memberships.
- RLS is enabled/forced on the right tables, and policies contain no unintended `USING(true)` paths.
- Actual schema/table/column/sequence/function grants, including `PUBLIC` and default privileges.
- Readers have no write/DDL privileges, and writers do not own tables.
- Pooled APIs/workers apply transaction-local tenant context correctly with no cross-request leaks.
- App Deny policies still block actions even when the DB login can execute SQL within its own bounds.

For negative tests that alter ACLs/roles or RLS, use a **dedicated test database** and roll back or recreate fixtures procedurally; never run permission-breaking tests in production.

## 24. Case study: a DB account with far too many privileges

A SaaS platform manages financial reports for tenants `north` and `south`. Users:

- **Mai:** `report_editor` in north, only `report_viewer` in south.
- **Bình:** owner of a private report in north.
- **Hòa:** support staff, permitted read-only report viewing per ticket when granted.

Reports:

| Report | Tenant | Owner | Status | Classification |
|---|---|---|---|---|
| `N-101` | north | Mai | draft | internal |
| `N-102` | north | Bình | draft | internal |
| `N-103` | north | Mai | locked | internal |
| `S-201` | south | Mai | draft | restricted |

The system has `Report API`, `Export Worker`, and `Migration Job`. **All three currently share the same DB login `app_prod`**, configured as:

```sql
-- VULNERABLE CONFIGURATION: illustrative only, do not run.
-- app_prod owns the tables and holds broad privileges.
-- GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA app TO app_prod;
-- GRANT CREATE ON SCHEMA app TO app_prod;
-- ALTER ROLE app_prod BYPASSRLS;
```

The Report API controller checks `role=editor` without checking ownership; query:

```ts
// INTENTIONALLY FLAWED for analysis.
async function patchReport(req: HttpRequest) {
  if (!req.user.roles.includes("editor")) return forbidden();
  await db.query(
    "UPDATE app.reports SET title = $1 WHERE id = $2",
    [req.body.title, req.params.reportId],
  );
  return ok();
}
```

The Export Worker consumes `{"tenantId":"north","actorId":"mai","ids":["N-101","N-102"]}` from a queue and runs `SELECT * FROM app.reports` using `app_prod`. The Migration Job uses the same credential to ALTER tables during deploy. Recently, column `employee_bank_account` and function `app.export_full_report(id) SECURITY DEFINER` were added; this function grants `EXECUTE` to `PUBLIC`.

### Analysis and redesign tasks

1. **Classify the three permission layers:** Mai's business roles, each workload's DB login role, and table owner/DBA. Why does `editor@north` not imply `UPDATE` on every report?
2. **List dangerous privileges:** what bypass paths are created by `GRANT ALL`, runtime ownership, `CREATE`, `BYPASSRLS`, and `EXECUTE` on a definer function for `PUBLIC`?
3. **Design new roles:** define at least three separate logins for the read API, write API, and migrations; add an export worker role with its own scope. Specify which roles are `NOLOGIN`, who owns tables, and who can `SET ROLE`.
4. **Draw the privilege matrix:** schema `USAGE`, column SELECTs, `UPDATE title/version`, export SELECT, CREATE/ALTER, and function EXECUTE. Identify cells that must be **Deny**.
5. **Protect rows:** write RLS or conditional SQL for tenant/owner/status/version. For Mai, are N-101, N-102, N-103, and S-201 editable under the policy?
6. **Protect fields:** `employee_bank_account` must not be exposed automatically by reader/export roles or views; choose appropriate column grants/views/DTOs and policies.
7. **Protect the function:** why is `SECURITY DEFINER` with `PUBLIC EXECUTE` dangerous? Propose a least-privilege owner, `search_path`, actor/tenant checks, and allowed EXECUTE list.
8. **Isolate migrations:** how can deployments still ALTER tables while runtime APIs lack `CREATE`/ownership? Describe secret management and auditing.
9. **When the service uses a connection pool:** who sets `app.tenant_id` and `app.actor_id`, and why are custom GUCs insufficient if an attacker can execute arbitrary SQL?
10. **After revocation:** Mai loses her editor role, yet the DB writer role still has UPDATE title. Where must the system recheck permissions? Does the database role automatically learn about app role changes?
11. **Testing:** propose at least 12 test cases covering a real Permit, another owner in the same tenant, cross-tenant access, locked reports, column privileges, sequences, RLS owner bypass, PUBLIC functions, pool reuse, SQL injection, PDP timeouts, and auditing.
12. **Incident follow-up:** if `app_prod` previously had SELECT on all tables, is `REVOKE` alone enough? How should access logs, credential rotation, active sessions, and potential exfiltration be reviewed?

### Solution hints

Mai can edit **N-101** if `report:update@north` is still active, Mai owns the report, it is a draft, and classification policy permits it; **N-102** must be Denied due to missing object grant, **N-103** must be Denied because it is locked, and **S-201** cannot borrow north editor privileges to edit in south even though Mai is the owner. A DB login with `UPDATE title` must not decide this outcome alone, and an application granting `report:update` must never allow a runtime login to own tables or bypass RLS.

The new role design must split privileges by workload; ownership belongs to a `NOLOGIN` administrative role, migrations deploy under controlled processes, and read/write/export roles receive only required SQL operations and columns. Tenant/owner RLS can reinforce boundaries, but does not replace trusted actor sources, service authorization, or field checks. Revoke `PUBLIC EXECUTE` on the definer function and review its body/owner; audit access paths of the old `app_prod` credential, revoke/rotate appropriately, and investigate any data already read.

## 25. Implementation checklist and key takeaways

Before shipping data-access changes, verify:

1. **Separate application roles from database roles:** user permissions per tenant/object are not DB credentials; DB roles do not replace the PDP.
2. **Scope roles by workload:** read, write, export, admin, and migration have distinct permissions rather than one omnipotent login.
3. **Runtime is never owner/superuser:** no `SUPERUSER`, `BYPASSRLS`, `CREATEROLE`, or unnecessary DDL/ownership.
4. **Intentional `LOGIN` and `NOLOGIN`:** group roles hold privileges; logins receive only needed memberships.
5. **Review memberships/`SET ROLE`:** runtime cannot escalate to owner/migrator/admin via indirect paths.
6. **Restrict `PUBLIC`:** never leave schemas or functions—especially `SECURITY DEFINER`—open to every role by accident.
7. **Grant by object and operation:** database/schema/table/column/sequence/function; never use `ALL` out of convenience.
8. **Column allowlists:** only SELECT/INSERT/UPDATE needed columns, and review new fields on schema changes.
9. **RLS/row predicates:** enforce tenant, owner/ACL, state, and proper policy composition; do not rely on owner-only RLS if business rules require unmodeled ACLs.
10. **Understand RLS bypasses:** table owners, superusers/`BYPASSRLS`, permissive policies, and function/view paths must all be checked.
11. **Trusted actor context:** if using custom GUCs in pools, set from server-side authn, transaction-locally, and understand they do not stop arbitrary SQL.
12. **Service PEP protects use cases:** actor–action–resource–context, RBAC/ABAC, tenant, object, field, MFA, and workflows are checked independently of DB credentials.
13. **Conditional SQL on writes:** canonical ID, tenant, owner/ACL, status, version; 0 rows is not success.
14. **Prevent SQL injection:** parameterized values, identifier allowlists, runtime validation; narrow roles only limit blast radius on failure.
15. **Review functions and views:** owner, `SECURITY DEFINER`, `search_path`, `EXECUTE`, dependencies, RLS, and field/row leakage.
16. **Safe default privileges:** ensure object-creating roles are set accurately; never auto-grant SELECT on future sensitive columns.
17. **Separate migration credentials:** only the deploy pipeline has DDL, audits, and approvals; keep migration secrets out of runtime pools.
18. **Session/pool isolation:** never reuse tenant, actor, or elevated roles across requests or jobs.
19. **Proper revocation operations:** `REVOKE`, role memberships, session termination, credential rotation, drift detection, and reconciliation.
20. **Test SQL with real logins:** at least one Permit case, one privilege/column Deny, one same-tenant owner Deny, and one cross-tenant Deny.
21. **Test failure modes:** PDP/PIP timeouts, misconfigured RLS policies, races/TOCTOU, version conflicts, and audit/outbox failures.
22. **Correlated two-layer auditing:** DB login/current role, app actor, tenant, action, object, decision, and commit outcome; never log secrets.
23. **Periodic role inventory:** privileges, ownership, `PUBLIC`, memberships, default grants, and RLS compared against approved designs.
24. **Never turn permission errors into bypasses:** fix missing grants precisely; never fall back to owner/superuser.

### Three self-assessment questions

Before considering a database role safe, ask:

1. **If this credential leaks or a SQL query is exploited, what can that credential read, write, or ALTER?**
2. **Is the database relying on an actor/tenant context that a caller could forge?**
3. **If the application PEP is invoked improperly, which bugs do role/column grants/RLS/SQL predicates still stop; and if DB policy has a flaw, does the service still enforce user permissions?**

**Takeaway:** **Database roles are a least-privilege barrier at the data layer, not a copy of application RBAC.** DB roles cap what each service or worker can do across schemas, tables, columns, functions, and operations; the application PEP decides whether a real user may perform an action on a specific resource and tenant. Combining **separate logins, safe ownership, precise GRANT/REVOKE, RLS/conditional SQL, trusted transaction-scoped context, function/view controls, auditing, and negative tests** reduces impact when one authorization layer is missed or compromised.
