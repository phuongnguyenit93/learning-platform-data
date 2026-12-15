# Least privilege for databases

An invoice management API only needs to read a user's invoices and update the status of certain approved invoices. Yet the application connects to the database using an account that can read every table, delete data, create users, and alter schemas. If the API has a vulnerability or its credentials are leaked, an attacker inherits those overly broad privileges.

**Least privilege for databases** is the principle of granting each database identity **only the privileges required for its defined task, on the right data, in the right environment, and for an appropriate duration**. Privilege scope covers connections, schemas, tables, columns, rows, functions, sequences, views, and administrative operations.

Within the **Least privilege** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, this lesson connects SQL privilege management with the **subject – action – resource – context** authorization foundation. We will design privileges for APIs, workers, and migrations; practice GRANT/REVOKE and Row-Level Security (RLS); and design auditing and permission tests over multi-tenant data.

> **Example scope:** SQL examples use PostgreSQL. MySQL, SQL Server, Oracle, and managed database services have their own role rules, privileges, and row-filtering mechanisms. Examples must be adapted and tested on your actual platform.

## 1. Learning objectives

After this lesson, you will be able to:

1. Identify a database principal and distinguish it from user/workload principals in the application.
2. Design task-specific roles for read APIs, write APIs, export workers, migrations, backups, and administration.
3. Grant exact privileges on databases, schemas, tables, columns, functions, and sequences; detect broad permissions inherited via role membership, PUBLIC, or ownership.
4. Explain the risks of runtime connections using superuser, owner, BYPASSRLS roles, or migration credentials.
5. Combine SQL privileges with RLS, tenant checks, and server-side object-level authorization; understand the security limitations of custom session settings.
6. Implement credential controls, temporary privileges, auditing, and privilege change workflows.
7. Build test cases proving legitimate actions are allowed while unauthorized access is blocked with no side effects.

## 2. Why do databases need least privilege?

A service may suffer from coding bugs, SQL injection, or compromise. The service's database account defines what data and operations an attacker can reach once they bypass the application layer.

| Scenario | Overly broad credential | Least-privilege credential |
|---|---|---|
| Order-reading API is exploited | Can read HR tables, config keys, or all tenants | Has only SELECT on required tables/columns; data remains tenant-constrained |
| Report export worker password leaks | Can modify or delete source data | Read-only within the allowed scope |
| Code bug calls DELETE | Mass-deletes records | DB rejects because role lacks DELETE |
| API executes unexpected SQL | Can ALTER/DROP tables | Runtime role has no DDL privileges |
| Staging credential leaks | Can connect to production if shared | Environments and DB identities are isolated |
| Operator needs to handle an incident | Uses permanent full admin | Time-bound privileges audited per task |

**Least privilege reduces blast radius**, though it does not replace parameterized queries, input validation, application access control, encrypted connections, or monitoring. If a role still has SELECT on all tenant invoices, an attacker able to run arbitrary SQL can still exploit that granted scope.

## 3. Two types of principals: application and database

In a typical web application:

- **Application principal:** Authenticated user U-17 or workload invoice-export-worker. Application authorization evaluates permission to view/edit **Invoice I-500** by tenant, owner, status, role, and context.
- **Database principal:** A role such as **billing_api_read** used by the service to connect to PostgreSQL. The database checks whether that role has SQL privileges on **billing.invoices**.

A validly logged-in user is not implicitly allowed to view all invoices. Likewise, a service having SELECT on a table does not mean it may return every row and column to every user.

~~~mermaid
flowchart TD
    A["User or workload sends API request"] --> B["Server-side AuthN"]
    B --> C["AuthZ: subject, action, resource, context"]
    C --> D{"Policy permits?"}
    D -- "No" --> E["Deny before returning or writing data"]
    D -- "Yes" --> F["Use least-privilege database role"]
    F --> G{"GRANT and RLS permit?"}
    G -- "No" --> H["Database denies"]
    G -- "Yes" --> I["Execute query, filter returned data"]
~~~

**Business RBAC roles** such as InvoiceApprover and **PostgreSQL roles** such as billing_api_write belong to different layers. They can be mapped in a controlled way, but identical role names must never be treated as proof of identical permission scope.

## 4. Build a task-based privilege matrix

Before granting privileges, list every workload, query, and required data object.

| Identity | Responsibility | Target DB privileges | Privileges to avoid |
|---|---|---|---|
| **billing_api_read** | List and view invoice details | CONNECT, schema USAGE, SELECT on required columns/views | UPDATE, DELETE, DDL |
| **billing_api_write** | Transition valid invoice statuses | SELECT on condition columns; UPDATE(status) | UPDATE tenant_id, amount; DROP; TRUNCATE |
| **billing_export_worker** | Export approved reports | SELECT per job/tenant or via dedicated view/API | Source write permissions; out-of-scope data |
| **billing_migrator** | Apply reviewed schema migrations | Required DDL within owned schemas | Credentials placed inside the web API |
| **billing_backup** | Scheduled backups | Privileges required by the backup method | Unnecessary modify/delete privileges |
| **billing_analyst** | Analytical queries | SELECT via controlled views/aggregates | Reading PII columns when unnecessary |
| **billing_security_admin** | Grant/revoke DB privileges | Governed administrative privileges | Being used as the per-request runtime account |

Ask one question for every GRANT: **if this privilege is not granted, which specific task fails to run?** If you cannot name one, reconsider the request. When hitting a permission error, do not rush to `GRANT ALL`: check which specific table, column, sequence, or function privilege the actual SQL needs.

### 4.1. Separate accounts by environment

Production, staging, and development should have distinct credentials and privileges. A staging worker must not be able to log into the production DB simply because it shares a password or account name. Enforce separation at the database/network level, store secrets separately, and control cloud service IAM as well.

### 4.2. Separate accounts by responsibility

An invoice-reading service does not need ALTER TABLE. A migration pipeline should not serve API requests. An export job may only need to read a set of reports and must not be able to delete invoices. Separating roles makes privilege management, rotation, credential revocation, and investigation far more accurate.

## 5. PostgreSQL privileges span multiple layers

| DB object | Example privileges | Meaning |
|---|---|---|
| Database | CONNECT, CREATE, TEMPORARY | Connect, create schemas, create temporary objects if allowed |
| Schema | USAGE, CREATE | Look up objects in schema or create new objects |
| Table/View | SELECT, INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER | SQL operations and related constraints/triggers |
| Column | SELECT, INSERT, UPDATE, REFERENCES | Narrow certain operations down to specific columns |
| Sequence | USAGE, SELECT, UPDATE | Access sequences for IDs or other operations |
| Function/Procedure | EXECUTE | Invoke routines, which may have effects beyond direct SQL privileges |
| Object owner | Owner privileges | Can manage the object; affects RLS |
| Row-Level Security | USING / WITH CHECK policies | Restrict which rows can be viewed or modified |

**USAGE on a schema does not automatically grant SELECT on tables.** Likewise, GRANT SELECT on a table does not automatically grant write privileges. However, privileges can also be inherited from **role membership**, PUBLIC, default privileges, or ownership. Therefore, reading only the last GRANT statement is not enough to know effective privileges.

Pay special attention to:

- **TRUNCATE** differs from DELETE: it can remove all rows and is not subject to normal RLS row-filtering semantics.
- Tables using **sequences** such as serial columns may require separate sequence privileges on INSERT.
- **EXECUTE** on privileged functions can be dangerous even if the role lacks direct privileges on the underlying tables.
- Table owners, superusers, or roles with **BYPASSRLS** may be exempt from RLS; FORCE RLS subjects normal table owners to policies, but does not disable superuser/BYPASSRLS.

## 6. Example GRANT/REVOKE restricting privileges

Suppose a DBA has created database **billingdb**, schema **billing**, and table **billing.invoices** with columns **id, tenant_id, owner_id, status, amount**. The following statements illustrate configuring two runtime roles; run them from an appropriate administrative identity in a controlled environment.

~~~sql
-- Credentials are provisioned separately via IAM or a secret manager;
-- do not store real passwords in migration files or source code.
CREATE ROLE billing_api_read LOGIN;
CREATE ROLE billing_api_write LOGIN;

-- Adjust PUBLIC only after auditing other connections.
REVOKE CONNECT ON DATABASE billingdb FROM PUBLIC;
GRANT CONNECT ON DATABASE billingdb
  TO billing_api_read, billing_api_write;

-- Allow schema object lookup; do not grant CREATE.
GRANT USAGE ON SCHEMA billing
  TO billing_api_read, billing_api_write;

-- Prevent PUBLIC from holding general privileges on the target table.
REVOKE ALL PRIVILEGES ON TABLE billing.invoices FROM PUBLIC;

-- Read API only needs published columns.
GRANT SELECT (id, tenant_id, owner_id, status, amount)
  ON TABLE billing.invoices TO billing_api_read;

-- Write API only needs key/condition reads and updates to status.
GRANT SELECT (id, tenant_id, owner_id, status),
      UPDATE (status)
  ON TABLE billing.invoices TO billing_api_write;
~~~

**Do not blindly run REVOKE FROM PUBLIC on a shared production database.** Verify dependent connections and plan privilege changes carefully. A narrower new GRANT **does not automatically revoke** broad privileges previously granted to the role through another path.

After this configuration, expected behavior:

- **billing_api_read** can read allowed columns, but has no DELETE, UPDATE, DROP, or ALTER.
- **billing_api_write** can only update **status**, and cannot alter **tenant_id/owner_id/amount** with its granted column privileges.
- Both roles remain subject to tenant policies and business conditions, since column privileges alone do not restrict rows.

If the application uses **UPDATE ... WHERE**, **RETURNING**, JOINs, or expressions referencing other columns, PostgreSQL may require SELECT on the referenced columns. Test the actual queries and grant only the specific privileges needed.

### 6.1. INSERT and sequence privileges

When a service needs to insert records, grant INSERT on the exact table/columns. If the primary key uses a sequence such as a serial type, ID generation may require **USAGE** or equivalent privileges on the sequence. Do not assume GRANT INSERT on a table automatically grants all sequence privileges.

Do not grant arbitrary update privileges on **tenant_id** or **owner_id** merely for convenience during record creation. The backend must derive and verify tenant/owner from the principal, policy, and business rules before writing.

### 6.2. Runtime, owner, and migration roles must be separated

Runtime roles should not be **table owners**, superusers, or have **BYPASSRLS**. One design uses a **NOLOGIN** owner role to own objects and a migration identity authorized to apply required changes via the pipeline. Membership/SET ROLE rules must be evaluated for your exact PostgreSQL version and operational workflow.

Migrations may need ALTER, CREATE, or DROP within a clear scope; APIs usually only need DML. Never place migrator/admin passwords in the web server's environment variables.

### 6.3. New tables and default privileges

When a migration creates a new table, review its GRANTs and RLS alongside the schema change. PostgreSQL supports **ALTER DEFAULT PRIVILEGES**, but automatically granting SELECT on every new table can expand access when sensitive data appears. If used, scope it strictly by owner/schema and control which privileges future tables inherit.

## 7. Combining DB privileges with row- and tenant-level authorization

A multi-tenant system may store all invoices in one table. **SELECT on the table** does not by itself prevent a query from reading another tenant's rows. The application must scope queries and enforce object-level permissions, while RLS can add row-level protection.

| Layer | Question | Control mechanism |
|---|---|---|
| API Authentication | Who is the caller? | Verify session/token, build trusted principal |
| API Authorization | Is the caller allowed to read I-500? | RBAC/ABAC, owner, tenant, status, and action |
| Query/repository | Which data does the query restrict? | Server-side tenant and policy filters |
| SQL privileges | Does the DB account have table/column rights? | GRANT/REVOKE |
| RLS | Which rows can the role view/modify? | Row policies and trusted context |
| Response | Which fields are disclosed? | DTOs, field-level controls, never arbitrary `SELECT *` |

### 7.1. PostgreSQL RLS: a tenant protection layer

Assume `tenant_id` is of type UUID. Both runtime roles are neither table owners nor granted BYPASSRLS.

~~~sql
-- Admin/owner role defines the policies.
ALTER TABLE billing.invoices ENABLE ROW LEVEL SECURITY;
ALTER TABLE billing.invoices FORCE ROW LEVEL SECURITY;

CREATE POLICY invoice_select_same_tenant
ON billing.invoices
FOR SELECT
TO billing_api_read, billing_api_write
USING (
  tenant_id = current_setting('app.tenant_id', true)::uuid
);

CREATE POLICY invoice_update_draft
ON billing.invoices
FOR UPDATE
TO billing_api_write
USING (
  tenant_id = current_setting('app.tenant_id', true)::uuid
  AND status = 'draft'
)
WITH CHECK (
  tenant_id = current_setting('app.tenant_id', true)::uuid
  AND status IN ('draft', 'approved')
);
~~~

**USING** restricts existing rows that can be read or updated, while **WITH CHECK** constrains new row values after UPDATE. The writer role only has UPDATE(status), so it cannot change `tenant_id` via column privileges in this example. When the tenant context is unset, **current_setting(..., true)** returns NULL and the comparison does not evaluate to TRUE, so the policy exposes no rows.

Key caveats:

- RLS **does not grant SELECT to roles lacking SQL privileges**: the role still needs appropriate GRANTs.
- When RLS is enabled with no policy for an operation and role, the default behavior for RLS-subject roles is to deny rows.
- With multiple policies, **permissive policies** combine with OR while **restrictive policies** apply AND; carefully check any added policy.
- FORCE RLS subjects normal owners to RLS, but does not disable superuser/BYPASSRLS.
- Tenant-based RLS solves only one condition. Rules like "owner-only read," "no self-approval," or "approved cannot be edited" must be enforced through appropriate policies as well.
- Constraints, foreign keys, unique indexes, TRUNCATE, and views have their own semantics; do not treat RLS as an absolute barrier against all forms of access or data inference.

### 7.2. Setting tenant context within a transaction

Once the backend verifies the user's tenant, it can pass the tenant context into the DB transaction:

~~~sql
BEGIN;

-- :verified_tenant_id comes from the verified principal/membership.
-- Scope context to the transaction only to prevent leaking across a pool.
SELECT set_config('app.tenant_id', :verified_tenant_id, true);

SELECT id, status, amount
FROM billing.invoices
WHERE status = 'draft'
ORDER BY id
LIMIT 50;

COMMIT;
~~~

The **true** argument scopes the setting to the transaction. On error, ROLLBACK and return the connection to the pool in a clean state; never leave session-wide settings persisting across requests from other tenants.

**Critical limitation:** The custom setting **app.tenant_id** is a value settable by the SQL account itself—**not cryptographic proof of tenant identity**. If an attacker can run arbitrary SQL under the database role (via SQL injection or stolen credentials), they can change the setting themselves and attempt to read another tenant. Therefore, this mechanism fits only a threat model where the backend controls SQL construction and the principal; it must not be treated as tenant isolation against full DB credential compromise.

When stronger isolation is required, consider separate databases/roles per tenant, an authentication/authorization model where the SQL caller cannot forge context, or an intermediary service layer restricting direct DB access. Each option carries its own cost, scalability, and risk trade-offs.

### 7.3. Owner- and resource-state permissions

Suppose U-17 has the **invoice:approve:tenant** permission, but created invoice I-500 themselves. Even if the DB role has UPDATE(status) and the invoice is in a valid tenant, business policy may **Deny self-approval**.

Similarly, a user permitted to read their own invoices may not be permitted to read a colleague's invoices in the same tenant. If enforcing user-level constraints in RLS, a trustworthy user identity source is needed; a custom setting **app.user_id** set by the same SQL role has the same limitation as `app.tenant_id`. Application and DB checks must share consistent semantics.

## 8. Privileges on columns, views, routines, and derived data

### 8.1. Sensitive columns

A `customers` table might contain `id`, `name`, `email`, `tax_identifier`, and `internal_notes`. A list API needs only `id`/`name`/`email`. Granting **column-level SELECT**, using a restricted view, or splitting sensitive columns into a separate table reduces unnecessary exposure risk.

However, filtering and sorting on sensitive fields can still leak information through result sets or ordering. Column-level SQL privileges must work alongside query and response policies.

### 8.2. Views and owner privileges

PostgreSQL view evaluation semantics depend on how the view is defined and the DB version. A view may execute with the owner's or caller's privileges; depending on PostgreSQL version, options such as **security_invoker** exist.

A view owned by a privileged role can inadvertently expose data beyond the caller's scope. Always test views **under the actual runtime database role**, using multi-tenant data and sensitive fields.

### 8.3. Functions and SECURITY DEFINER

**EXECUTE** privileges on functions also require review. A **SECURITY DEFINER** function runs with the privileges of the function owner, creating a data access path even when the caller lacks direct SELECT on the underlying table.

When SECURITY DEFINER is truly required, restrict EXECUTE, validate inputs, pin a safe `search_path`, audit any dynamic SQL, limit side effects, and enforce business authorization checks. Pay particular attention to EXECUTE privileges granted via PUBLIC or default privileges in your environment.

### 8.4. Search, export, reporting, and backups

Search indexes, materialized views, CSV exports, and backups are derived data sources. Each can contain records or columns absent from the detail API.

- Search indexes must filter or re-check permissions before disclosing snippets, titles, or metadata.
- Export workers must verify authorization on the job and allowed invoice set, not merely that the SQL identity has SELECT.
- Reporting views and aggregates need explicit disclosure policies.
- Backup roles may require broad privileges specific to the backup method; credentials, backup data, and restore privileges must be governed separately.

## 9. Workload identity and DB credential management

Least privilege must be tied to **the actual workload using the role**, not merely to a SQL table.

1. **Separate identities across services:** APIs, workers, migrations, CI, and support tools should have accounts/credentials matching their responsibilities.
2. **Isolate environments:** Production secrets must never be used in staging or dev.
3. **Prefer well-scoped credential lifecycles:** IAM/database authentication, short-lived tokens, or a secret manager where supported; proper GRANTs are still required.
4. **Rotation and revocation:** Maintain procedures to rotate credentials, revoke old ones, drain/handle active connections, and verify application health.
5. **Protect transport:** Enforce TLS and verify the database endpoint appropriately; never log secrets in logs, traces, or container images.
6. **Network and resource controls:** Allow connections only from authorized workloads; cap connections and resources to limit abuse impact.
7. **Never trust self-declared service/tenant names:** HTTP headers or pod names do not prove principal or scope when entering the DB.

For jobs running on behalf of a user, record both the **workload actor** and the **verified initiator**. A worker holding valid DB credentials is not implicitly allowed to export all invoices or bypass the job's authorization scope.

### 9.1. Time-bound administrative privileges

When operations require temporary privilege elevation for incident response, govern the request, approver, scope, duration, audit log, and revocation. **Just-in-time access** can replace standing admin privileges. Never use emergency accounts as permanent web API or CI credentials.

## 10. Inspecting effective privileges and auditing

Reviews must account for direct grants, role memberships, PUBLIC, ownership, default privileges, and recently created objects.

Example checks in PostgreSQL:

~~~sql
SELECT
  has_table_privilege(
    'billing_api_read', 'billing.invoices', 'SELECT'
  ) AS table_select,
  has_table_privilege(
    'billing_api_read', 'billing.invoices', 'UPDATE'
  ) AS table_update,
  has_table_privilege(
    'billing_api_read', 'billing.invoices', 'DELETE'
  ) AS table_delete;

SELECT
  has_column_privilege(
    'billing_api_read', 'billing.invoices', 'amount', 'SELECT'
  ) AS can_read_amount;
~~~

**Important:** When SELECT is granted only at the column level, table-level privilege checks do not reflect column read privileges. Combine **has_column_privilege** with running real queries under the target role before drawing conclusions.

RLS tests must run under the runtime role (not owner/superuser), with context set and multi-tenant test data. Also inspect privilege catalogs, memberships, policies, and operations that can bypass RLS.

### 10.1. Application and database auditing

| Field | Example | Purpose |
|---|---|---|
| applicationPrincipalId | U-17 | Initiating user/workload |
| databasePrincipal | billing_api_write | Role executing SQL |
| action | invoice:approve | Business action |
| resourceId / tenantId | I-500 / T-ALPHA | Target object and scope |
| decision | DENY | Authorization outcome |
| policyVersion | v8 | Explains the decision |
| requestId / jobId | req-21c | Correlates API, worker, and DB |

If all requests share one database account, DB logs only see the DB role and **do not know which user initiated the request**. Correlate application audits with DB activity. Log only minimal necessary data; never log passwords, access tokens, secrets, or sensitive invoice contents.

### 10.2. Signs of overly broad privileges

- Runtime role is superuser, owner, or holds BYPASSRLS, CREATEROLE, or CREATEDB unnecessarily.
- GRANT ALL PRIVILEGES across all tables/schemas for an API account.
- One credential shared across multiple services or environments.
- SECURITY DEFINER functions with overly broad EXECUTE.
- Decommissioned roles still retaining privileges and secrets.
- Newly created tables missing RLS, GRANT review, or cross-tenant tests.
- Migration/admin credentials embedded in the runtime application.
- Temporary privileges persisting past their needed duration.

Production privilege changes should go through review, a rollout plan, and dependency checks; REVOKE can break legitimate workloads if active privileges are poorly understood.

## 11. Privilege grant and revocation workflow

1. **Identify requirements:** Which role needs to run which SQL, on which objects, and in which environment?
2. **Assess risk:** If the credential leaks, what additional data can the new privilege read, modify, or delete?
3. **Author the change:** Use narrowly scoped GRANT/REVOKE statements along with RLS, view, or routine privilege updates as needed.
4. **Verify in staging:** Run under the actual role, covering both allowed cases and cases that must be denied.
5. **Review and approve:** Security/business owners review added or removed privileges.
6. **Deploy and audit:** Monitor permission errors, runtime privileges, and anomalous access.
7. **Revoke legacy access:** Remove abandoned roles, old secrets, and unneeded privileges.
8. **Re-test:** Verify forbidden operations produce no side effects.

A new privilege can inadvertently open access through views, functions, or background jobs; testing a single endpoint is insufficient. Policy and GRANT changes should be versioned, owned, and regression-tested.

## 12. Common pitfalls

### Pitfall 1: Using superuser for the API

If the web API connects as superuser, many DB enforcement layers can be bypassed. A single SQL injection flaw can compromise the entire system. Use runtime roles with no administrative privileges and scoped by task.

### Pitfall 2: GRANT ALL to fix permission errors

~~~sql
-- DO NOT DO THIS: overly broad privilege grant for a read-only role.
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA billing
TO billing_api_read;
~~~

Replace with explicit GRANTs for the identified tables, columns, and actions. Check role memberships and PUBLIC to determine effective privileges rather than inspecting a single statement.

### Pitfall 3: Treating table SELECT as full business read permission

User U-17 may only be allowed to read invoices they own, even though the service uses a DB role with SELECT. The server must check subject, action, resource, and context. Never return the entire table to the frontend to filter client-side.

### Pitfall 4: Filtering using a header-supplied tenantId

A client can alter a `tenantId` header and resend the request. The active tenant must be verified server-side via membership/authorization and used to scope queries and policies. If the SQL role can modify RLS custom settings itself, understand that protection boundary.

### Pitfall 5: Enabling RLS while connecting as owner or BYPASSRLS

For roles exempt from RLS, tenant filters do not behave as expected. Test privileges under the exact runtime role, and audit ownership, FORCE RLS, and bypass attributes.

### Pitfall 6: Protecting only the base table

Views, SECURITY DEFINER functions, materialized views, search indexes, export jobs, or reports can still leak data. Test every path to sensitive data.

### Pitfall 7: Failing to separate runtime and migration roles

API credentials must not hold ALTER/DROP/CREATE TABLE when the application does not need them. Migration/CI pipelines must use a distinct identity with its own privilege and lifecycle controls.

### Pitfall 8: Assuming an HTTP Deny is sufficient

An endpoint returning HTTP 403 after already executing a DB UPDATE is still a severe bug. Authorization checks must precede side effects; under concurrent changes, use transactions or conditional updates.

### Pitfall 9: Storing DB secrets in source code or logs

Secrets get copied across repositories, container images, build systems, or traces. Use a secret manager, restrict read access, rotate secrets, and monitor for leaks.

### Pitfall 10: Skipping privilege checks after migrations

New schemas or default privileges can grant unexpected access. Include GRANT/RLS/test checks in migration reviews and post-release audits.

## 13. Database least-privilege test matrix

Assume **billing.invoices** holds Invoice I-101 in T-ALPHA and I-201 in T-BETA; the read role has SELECT only on allowed columns; the write role has SELECT on condition columns and UPDATE(status); tenant RLS is enabled. Application AuthZ still enforces owner and action rules.

| # | Scenario | Expected outcome |
|---|---|---|
| 1 | Read role connects to the right database | CONNECT succeeds per policy |
| 2 | Role without CONNECT when PUBLIC is locked down | Connection denied |
| 3 | Read role SELECTs granted columns | Succeeds on RLS-permitted rows |
| 4 | Read role UPDATE(status) | Permission denied |
| 5 | Read role DELETEs an invoice | Permission denied |
| 6 | Read role ALTER/DROP table | Permission denied |
| 7 | Write role UPDATE(status) on a valid draft invoice | Succeeds when business AuthZ permits |
| 8 | Write role UPDATE(amount) | Permission denied |
| 9 | Write role UPDATE(tenant_id) | Permission denied |
| 10 | Read role SELECTs ungranted column | Permission denied |
| 11 | Role queries ungranted `payroll` table | Permission denied |
| 12 | Tenant context T-ALPHA, SELECT without WHERE tenant | No T-BETA rows returned |
| 13 | Tenant context T-ALPHA, query with WHERE tenant=T-BETA | No T-BETA rows returned |
| 14 | Transaction without tenant context set | RLS returns no rows due to missing valid context |
| 15 | SQL role sets `app.tenant_id` itself | Confirms custom setting limit under the threat model |
| 16 | User U-17 requests T-BETA invoice via API | Denied by tenant, no data leaked |
| 17 | User in same tenant lacks permission to read colleague's invoice | Denied at application AuthZ |
| 18 | Runtime role owns table without FORCE RLS | Test catches bypass risk |
| 19 | Runtime role has BYPASSRLS | Test catches unacceptable privilege configuration |
| 20 | SECURITY DEFINER function has broad EXECUTE | Catches unintended access path |
| 21 | View runs with privileged owner rights | No unauthorized rows/columns exposed |
| 22 | Connection pool reuses connection between T-ALPHA and T-BETA | No tenant context leaks across requests |
| 23 | Export worker receives wrong-tenant job | No unauthorized data exported |
| 24 | Staging credential targets production database | Denied by design |
| 25 | Runtime attempts CREATE in schema | Permission denied |
| 26 | Migration creates a new table | Runtime role does not automatically gain out-of-scope access |
| 27 | Role's SELECT privilege is revoked | Out-of-scope queries fail once revocation takes effect |
| 28 | Invoice transitions to approved before UPDATE | Not modified based on stale draft status |
| 29 | Stale unused role exists | Detected and credentials/privileges revoked |
| 30 | Request denied after reaching server | No unauthorized data read or DB side effects |

Run destructive test statements **only against test databases/schemas**. Verify SQLSTATE/permission errors, returned rows and columns, DB state changes, API responses, export files, and audit logs. Test real queries under the runtime role; reading privilege catalogs alone does not prove runtime behavior.

### 13.1. Example decision table for testing

~~~text
database_role      action                target                        expected
billing_api_read   SELECT allowed cols   invoices, T-ALPHA             Allow by GRANT/RLS
billing_api_read   UPDATE status         invoices                       Deny by SQL
billing_api_read   SELECT secret_notes   invoices                       Deny by column grants
billing_api_write  UPDATE status         draft invoice, T-ALPHA         Allow if AuthZ allows
billing_api_write  UPDATE tenant_id      invoices                       Deny by SQL
billing_api_write  DELETE invoice        invoices                       Deny by SQL
billing_api_read   SELECT row T-BETA     RLS context T-ALPHA           No row returned
~~~

When updating `draft` to `approved`, test both **USING** on the existing row and **WITH CHECK** on the new row; in this example the writer cannot modify owner/tenant.

## 14. Case study exercise

A SaaS serves two tenants, T-ALPHA and T-BETA, in the same `invoices` table. The backend uses a superuser account **app_root** for its read API, invoice approval API, export worker, and migrations. `tenantId` is taken from the frontend and passed into SQL. The team plans to enable RLS using **app.tenant_id**.

**Tasks:** (1) List at least five risks; (2) propose a role and GRANT matrix; (3) explain the limitations of session-variable-based RLS; (4) specify three key test cases; (5) propose audit fields when a worker exports invoices on behalf of a user.

**Suggested approach:**

1. One overly broad credential, shared across multiple workloads, no staging/production separation, trusting client-supplied `tenantId`, superuser bypassing RLS, DDL/DELETE capability, and difficulty tracing actors.
2. Separate `billing_api_read`, `billing_api_write`, `billing_export_worker`, `billing_migrator`, and admin; grant by table/column/action, never using admin for routine requests.
3. Custom-setting RLS can help guard against queries missing a tenant filter if the backend retains control over SQL, but **cannot stop someone who can set the setting themselves**. Reinforce with server AuthZ and stronger isolation depending on your threat model.
4. Test that the read role cannot DELETE; querying T-BETA under T-ALPHA context returns no rows; a user lacking permission on an invoice within the same tenant is blocked at the API.
5. Record workload principal, verified initiating user, DB role, jobId, tenant, resource, action, decision, and policyVersion; never log passwords/tokens.

## 15. Implementation checklist

- [ ] Inventory all DB accounts across users, APIs, workers, CI, migrations, backups, and admins.
- [ ] Identify required actions and data for each workload.
- [ ] Separate runtime, migration, environment, and emergency privileges.
- [ ] Avoid granting superuser/owner/BYPASSRLS to runtime roles unless truly required.
- [ ] Grant reviewed CONNECT, USAGE, and table/column/function/sequence privileges.
- [ ] Audit privileges inherited via PUBLIC, role memberships, ownership, and default privileges.
- [ ] Review views, SECURITY DEFINER routines, new tables, search, exports, and backups.
- [ ] Authenticate principals and enforce RBAC/ABAC, owner, and tenant checks on the server.
- [ ] Test RLS under the actual runtime role, checking multiple policies and FORCE RLS.
- [ ] Never treat client-supplied `tenantId` or self-settable SQL custom settings as unforgeable proof.
- [ ] Ensure connection pools do not leak state across tenants.
- [ ] Protect, rotate, environment-isolate, and revoke credentials.
- [ ] Enforce review, auditing, permission tests, and error-handling plans for GRANT/REVOKE changes.
- [ ] Verify Deny test cases produce no unauthorized data or side effects.

## Key takeaways

**Least privilege for databases** restricts each database principal to the **exact database, schema, table, column, and action** needed for its task, while separating runtime roles from migrations and administration. RLS can add row-level defense, provided you account for privileged-role exemptions and the limits of SQL-account-settable context. **Server-side business authorization** must still evaluate subject, action, resource, tenant, and real conditions, paired with secure credentials, auditing, and negative access testing.
