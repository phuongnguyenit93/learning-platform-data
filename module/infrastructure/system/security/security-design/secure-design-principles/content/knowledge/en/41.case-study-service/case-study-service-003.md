# Least Privilege for Database Accounts

> **Chapter:** Case study service  
> **Module:** SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES  
> **Scope:** Apply least privilege, secure defaults, defense in depth, and fail securely; identify trust boundaries, reduce attack surface, and evaluate architectural decisions prior to deployment.

## 1. The problem: one database account can become a single point of failure for the entire system

A microservice may validate JWTs, check tenant permissions, and enforce full TLS, yet still connect using a database account holding `SUPERUSER`, `CREATEDB`, or unrestricted privileges across all schemas. If the service is compromised, has a SQL injection flaw, or leaks its connection string, an attacker can bypass application-layer controls to read, modify, or delete data far beyond the service's actual responsibility.

**Least privilege for database accounts** is a design where the identity used to connect to the database holds **only the exact permissions required to perform legitimate tasks**, on **the right resources**, in **the right environment**, for **the required duration**. Any privilege not proven necessary must be denied by default.

This encompasses:

- Which databases may it **connect** to?
- Which schemas may it have **USAGE** on, and which tables, views, sequences, and functions may it access?
- Which data may it **SELECT**, **INSERT**, **UPDATE**, or **DELETE**; can this be constrained to columns or rows?
- May it **CREATE**, **ALTER**, or **DROP** tables/schemas, or alter others' permissions?
- Can it use extensions, execute privileged stored procedures, or gain rights through role membership?
- Who holds the credentials; how long do they live, and how can they be revoked?
- If the account is compromised, what is the maximum blast radius?

**The primary goal is not to block every query.** It is to ensure legitimate users can still perform the service's intended work while a flaw in one service cannot escalate into administrative control over all data.

### Learning outcomes

After this lesson, learners will be able to:

1. Draw application–database trust boundaries and assess the impact of credential exposure.
2. Design an operation–table–permission matrix and separate accounts by service/purpose.
3. Distinguish access permissions across databases, schemas, tables, columns, sequences, and functions from object ownership.
4. Read and write PostgreSQL `GRANT`/`REVOKE` examples without using superuser in runtime.
5. Explain the role of Row-Level Security (RLS), views, stored procedures, and transactions in defense in depth.
6. Establish migration, key rotation, rollout, and permission verification workflows in production.
7. Test success cases, permission denials, cross-tenant data, leaked credentials, and service dependency failures.

## 2. Case study: Enrollment Service in an online learning platform

Suppose a system has three services:

- **Enrollment Service:** creates enrollment orders, activates learning access after payment confirmation, and queries the courses a user has enrolled in.
- **Payment Service:** owns transactions, payment method details, and reconciliation results.
- **Reporting Worker:** reads approved aggregated data to export reports for schools.

Data is stored in one PostgreSQL cluster with schemas `enrollment`, `payment`, and `reporting`. Initially, every service uses the same `platform_app` account with read/write access across the entire database.

### Incident scenario

An endpoint in Reporting Worker has an injection flaw in a filter expression. If the account could only read an aggregated view, the leak scope would be bounded. However, because the account is `platform_app` with privileges on `payment.card_tokens` and `enrollment.enrollments`, an attacker can access tables unrelated to reporting.

Similarly, Enrollment Service could be compromised via a dependency. If its credential can alter schemas, an attacker can modify permission-control tables themselves to establish persistence instead of only executing ordinary enrollment actions.

### Target architecture

```mermaid
flowchart LR
  U["Learner / school admin"] --> G["API Gateway + Authn"]
  G --> E["Enrollment Service + Authz"]
  G --> R["Reporting API / Worker"]
  P["Payment Service"] --> PD[("payment schema")]
  E -->|enrollment_runtime| ED[("enrollment schema")]
  E -->|Approved API/projection| P
  R -->|reporting_reader| RV[("approved reporting views")]
  M["Migration pipeline"] -->|time-bounded migration role| DB[("Database control / DDL")]
  IAM["Identity + secret manager"] -.-> E
  IAM -.-> P
  IAM -.-> R
  IAM -.-> M
```

The design aims for **each principal to have a clear responsibility**, avoiding shared accounts across runtime, migrations, and backups. Because Payment Service owns its schema, Enrollment Service should query payment status via a trusted API or a strictly contracted view/projection rather than holding broad privileges on the entire `payment` schema.

## 3. Threat model: how can database accounts be misused?

| Actor | Assumed control | Damage when account is over-privileged |
|---|---|---|
| Low-privilege user | Sends input to an injection-vulnerable endpoint | Queries or alters out-of-scope tables, reads other tenants' data |
| Compromised workload | Reads runtime connection string/credentials | Exercises account privileges directly against the DB |
| Careless developer/operator | Puts owner account in runtime, logs secrets | Accidentally alters schema or leaks credentials |
| Faulty reporting integration | Executes arbitrary queries with reporting credentials | Reads payment tables or unnecessary PII |
| Compromised CI/CD | Uses migration account against production | Alters schemas, grants permissions, or drops tables |
| Malicious tenant | Exploits queries lacking tenant scoping | Reads/writes another tenant's rows despite valid table rights |
| Support personnel | Uses direct console/SQL access | Views or modifies data outside duty without audit |
| Secret store outage | Service falls back to a high-privilege "backup" credential | Every request runs with elevated DB rights |

**Assumption to avoid:** "The account is only reachable from the internal network, so it cannot be exposed." Network isolation limits reachability, but does not replace SQL permissions. An injection bug in a permitted service still executes queries **with that service account's privileges**.

### Boundaries that must be protected

1. User → API: authentication, authorization, validation.
2. API → database: service identity, connection, SQL privileges, network.
3. Service A → data owned by service B: ownership separation and sharing contracts.
4. Tenant A → tenant B: row/resource permissions beyond table-level grants.
5. CI/CD/operator → production DDL: time-bound and approved migration privileges.
6. Secret manager → runtime: credential issuance, rotation, revocation, and audit.
7. Database → backup/log/export: data leaving the operational environment.
8. System failure → fallback: never elevate privileges to ride through an outage.

## 4. Defining security invariants before granting permissions

A **security invariant** is a condition that must remain true across all normal flows, error paths, retries, and single-component compromises within the assumed model.

| Code | Invariant | Verification method |
|---|---|---|
| DB-PRIV-01 | Runtime roles are not superusers and lack `CREATEDB`, `CREATEROLE`, `BYPASSRLS` | Check role attributes and negative tests |
| DB-PRIV-02 | Enrollment runtime has no DDL rights on business schemas | Attempt CREATE/ALTER/DROP in controlled tests |
| DB-PRIV-03 | Enrollment runtime cannot read/write sensitive payment tables | Check effective privileges and negative queries |
| DB-PRIV-04 | Reporting role reads only data published for reporting | Block writes and direct reads of source tables outside approved views |
| DB-PRIV-05 | Tenant A cannot read/write Tenant B's private rows | Enforce authorization at service and appropriate data layers |
| DB-PRIV-06 | Migration credentials are absent from runtime/worker configs | Inspect deployment and secret access policies |
| DB-PRIV-07 | KMS/secret store failures never fall back to admin accounts | Fault-injection testing |
| DB-PRIV-08 | Every privilege change has an owner, purpose, evidence, and history | Review IaC/DDL and audit logs |
| DB-PRIV-09 | No new permissions are granted automatically when new objects are created | Check default privileges and role memberships |
| DB-PRIV-10 | Access denials create zero unauthorized side effects | Inspect data, outbox, logs, and transactions |

A single test returning `permission denied` on one table does not prove an account is safe. You must also evaluate inherited rights via other roles, ownership, high-privilege functions, default privileges, and indirect query paths.

## 5. Classifying accounts by responsibility

An auditable design typically separates accounts that actually connect (`LOGIN`) from roles used to bundle permissions (`NOLOGIN`), while also separating operational accounts from runtime accounts.

| Identity | Required permissions | Permissions to exclude |
|---|---|---|
| `enrollment_runtime` | `CONNECT`, schema `USAGE`, `SELECT` on specific tables, `INSERT`/`UPDATE` on specific columns | `SUPERUSER`, DDL, reading payment secrets, grant privileges |
| `payment_runtime` | Access payment data per task | Modifying enrollments outside contract, reading other services' secrets |
| `reporting_reader` | `SELECT` on approved views/projections | `INSERT`/`UPDATE`/`DELETE`, reading raw PII tables, DDL |
| `enrollment_migrator` | Create/alter objects in `enrollment` schema when authorized | Running in routine API pods, cluster-wide rights |
| `backup_agent` | Backup privileges matching technology and defined scope | Writing business data or unnecessary DDL |
| `db_operator` | Approved administrative tasks with audit | Shared credential across all developers and workloads |
| `tenant_scoped_worker` | Business permissions scoped by tenant/object | Any other tenant without explicit authorization |

**One account per service** is usually a sensible starting point; further separation by read/write function, sensitive job, tenant, or trust domain can be applied as risk requires. An account per HTTP request is unnecessary if operationally impractical, whereas one shared account across all services destroys isolation and forensics.

### Role membership is also privilege

An account without a direct `GRANT SELECT` can still hold access via role membership. Always verify **effective privileges**, not just direct grant statements.

In PostgreSQL, privilege inheritance also depends on role attributes and membership settings; with certain memberships, a user can run `SET ROLE` to assume another role's privileges. Reviews must check both inherited privileges and role-switching ability, especially for owner/migration roles.

## 6. Separating data privileges from schema management privileges

A core principle: **the request-serving account should not own the tables**.

### Why is object ownership particularly sensitive?

In PostgreSQL, an object owner holds administrative capabilities over that object—such as altering its definition, dropping it, or granting related privileges; an owner cannot be modeled as a user holding only `SELECT`/`UPDATE`. If the runtime account is the owner, running `REVOKE UPDATE` from itself may fail to achieve the intended privilege reduction.

Separation pattern:

- `enrollment_owner`: a `NOLOGIN` role owning schemas/tables, used exclusively by approved migration workflows.
- `enrollment_runtime`: a `LOGIN` role used by the application, **not** the owner and **not** a member of the owner role.
- `reporting_reader`: a dedicated read-only account for approved views.
- `enrollment_migrator`: an identity used in a separate pipeline, permitted to assume owner privileges during approved deployments, absent from runtime images/environments.

### Privileges across layers

| Layer | Relevant PostgreSQL privilege | Meaning |
|---|---|---|
| Database | `CONNECT`, `CREATE`, `TEMPORARY` | Connect, create schemas, or create temp tables within scope |
| Schema | `USAGE`, `CREATE` | Resolve object names, create objects inside schema |
| Table/view | `SELECT`, `INSERT`, `UPDATE`, `DELETE`, etc. | Read data and modify records |
| Column | `SELECT(col)`, `UPDATE(col)`, `INSERT(col)` where appropriate | Restrict columns where supported |
| Sequence | `USAGE`, `SELECT`, `UPDATE` | Review separately for identity/sequence-backed values |
| Function/procedure | `EXECUTE` | May invoke logic running under elevated privileges |
| Role | membership, `SET ROLE`, and admin attributes | Can expand effective permissions |
| Object ownership | owner-specific capabilities | Can alter definitions/grant/drop objects |
| Default privileges | Auto-granted privileges on future objects | Can unintentionally widen access scope |

During review, never stop at table grants. A `SECURITY DEFINER` function or a sequence with `UPDATE` can introduce unintended side effects.

## 7. Design starting point: operation → SQL privilege matrix

Engineering teams should start from business operations, never from `GRANT ALL ON ALL TABLES`.

| Use case | Related tables/objects | Needed SQL operations | Objects not needed |
|---|---|---|---|
| Learner views own enrollments | `enrollment.enrollments` | `SELECT` with owner/tenant filter | Payment card tokens, schema migration |
| Create enrollment request | `enrollment.enrollments` | `INSERT` on allowed columns | `DELETE`, modifying admin roles |
| Activate once paid | `enrollment.enrollments` and confirmed payment record | `SELECT`/`UPDATE` status columns; call payment API or narrow projection | `UPDATE` payment tables, DDL |
| Emit event after commit | `enrollment.outbox` | `INSERT` event, worker `SELECT`/`UPDATE` processing | Writing events to other sensitive topics |
| Export aggregate report | `reporting.enrollment_summary` | `SELECT` approved view or summary table | Reading raw PII tables or modifying data |
| Migration adding column/index | `enrollment` schema | Approved DDL during deploy window | DDL rights in application pool |
| Backup and restore | Data/snapshots per procedure | Rights fitting backup mechanism | Sharing the application's read account |

When a service only needs to update a single column, consider **column-level grants** or controlled stored procedures. When a business flow spans multiple tables in a transaction, balance granularity with schema maintainability without resorting to broad wildcards.

### Note: SQL privileges do not replace business rules

`UPDATE(status)` on a table still permits updating status across many rows unless row constraints/authorization exist. A database role with `SELECT` on a table can still read another tenant's rows unless proper data policies exist. Therefore, defense in depth is required: service-level authorization, transaction/business invariants, RLS when matching the threat model, auditing, and account least privilege.

## 8. PostgreSQL: creating roles/owners and initial grants

The examples below are **reference templates** for PostgreSQL, not scripts to run directly in production. Execute them in a test environment with verified database/schema names, owners, privileges, and credentials. Role/schema DDL is executed by a DBA or an authorized pipeline; **never** execute administrative commands using the service runtime.

### Role structure example

```sql
-- Run using an approved admin account, never in runtime.
CREATE ROLE enrollment_owner NOLOGIN;
CREATE ROLE enrollment_runtime LOGIN;
CREATE ROLE reporting_reader LOGIN;

-- Runtime credentials are provisioned separately via secret manager/identity provider;
-- never hardcode sample passwords or real credentials in migration SQL.

CREATE SCHEMA enrollment AUTHORIZATION enrollment_owner;
CREATE SCHEMA reporting AUTHORIZATION enrollment_owner;

-- Restrict default database-level rights, then grant explicitly to principals.
-- learning_prod is an example name; check impact on other roles.
REVOKE ALL ON DATABASE learning_prod FROM PUBLIC;
GRANT CONNECT ON DATABASE learning_prod
  TO enrollment_runtime, reporting_reader;

-- Restrict public schema privileges per deployment requirements.
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
```

**Applicability conditions:** `REVOKE ALL ON DATABASE ... FROM PUBLIC` can break other services sharing the database if they lack explicit grants; run only after inventory and migration testing. Owners and DB admin roles must never double as runtime identities. Restricting `public` also requires checking existing extensions/functions and `search_path`.

For `LOGIN` accounts created without a password in `CREATE ROLE`, the environment must provision credentials via a separate process or managed authentication configuration. The snippet does not create usable login credentials on its own.

### Minimal grants after table creation

Suppose the schema contains two tables: `enrollment.enrollments` and `enrollment.outbox`. If `enrollment_runtime` needs to read records, create enrollments, update status, and write to the outbox:

```sql
GRANT USAGE ON SCHEMA enrollment TO enrollment_runtime;

GRANT SELECT ON TABLE enrollment.enrollments
  TO enrollment_runtime;

GRANT INSERT (
  id, tenant_id, student_id, course_id, status, created_at
) ON enrollment.enrollments
  TO enrollment_runtime;

GRANT UPDATE (status, updated_at)
  ON enrollment.enrollments
  TO enrollment_runtime;

GRANT INSERT (
  id, aggregate_id, event_type, payload, created_at
) ON enrollment.outbox
  TO enrollment_runtime;

-- If IDs use a dedicated sequence, verify minimal GRANT USAGE
-- for that exact sequence; identity/sequences may need separate privileges.
```

This is an **illustrative privilege layout**, depending on actual schemas, default expressions, triggers, constraints, and application queries. In particular, an app holding broad `SELECT` on `enrollments` can still read all rows/columns unless constrained at another layer. Before production, test exact SQL generated by ORMs/drivers to catch unintended auxiliary privilege requirements such as `RETURNING`.

### Separating the outbox worker

Create `outbox_dispatcher` with `SELECT` and column-scoped `UPDATE` on `enrollment.outbox`, rather than allowing every API instance to mutate dispatch state. Function-scoped privileges contain compromise blast radius and clarify audit attribution.

## 9. GRANT/REVOKE: subtle details that cause misconceptions

### `REVOKE` must match the privilege source

If a role receives privileges via membership or `PUBLIC`, `REVOKE SELECT ON TABLE ... FROM enrollment_runtime` may be insufficient. Check:

1. Privileges granted directly to the account.
2. Privileges granted to `PUBLIC`.
3. Privileges inherited via role memberships or accessible via `SET ROLE`.
4. Owner privileges and object owner roles.
5. Privileges exposed via views, functions, or stored procedures.
6. Default privileges applying to future objects.

**Revoking in one place does not guarantee an absolute deny** if another grant path remains open. Inspect **effective privileges**, then test behavior using the exact identity the application uses.

### `GRANT ALL ON ALL TABLES` is neither "fast nor safe"

```sql
-- Anti-pattern: overly broad, never use for runtime services.
-- GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public
--   TO platform_app;
```

`ALL TABLES` affects existing tables; paired with broad default privileges, accounts can automatically gain rights on newly created tables later. A new table holding PII or credential hashes would inadvertently fall into a legacy service's read/write reach.

### Default privileges are scoped to the object creator

In PostgreSQL, `ALTER DEFAULT PRIVILEGES` applies to **future objects created by a specific role**, optionally scoped to a schema. It does not alter privileges on existing objects and does not simply inherit across all memberships as one might assume.

For example, if reporting must read **every new table in a verified projection schema**, it can be defined carefully:

```sql
-- Execute for the actual owner creating tables, inside a dedicated schema.
ALTER DEFAULT PRIVILEGES
  FOR ROLE enrollment_owner
  IN SCHEMA reporting
  GRANT SELECT ON TABLES TO reporting_reader;
```

**Warning:** this is appropriate only when `reporting` holds data vetted for reporting. If the schema also holds unclassified PII, auto-granting on all future tables is inappropriate. Prefer explicit grants in reviewed migrations over default grants.

If tables are created by `migration_executor` rather than `enrollment_owner`, default privileges configured for `enrollment_owner` will not apply automatically. Always verify the **actual role creating objects**, ownership, and resulting privileges after each migration.

## 10. Privilege boundaries by column, view, and function

### Column-level privileges

PostgreSQL supports granting `SELECT`, `INSERT`, and `UPDATE` on specific columns where appropriate. This limits permissible operations—for instance, allowing runtime to update `status` without altering `tenant_id` or `owner_id`.

However, table-wide `SELECT` negates column-level read restrictions. Review every grant path; ORMs sometimes emit `RETURNING` or fetch more columns than expected.

### Views for shared data

Instead of letting Reporting Worker read tables containing sensitive fields, create a view exposing only required fields:

```sql
-- Created by an owner/migration account with appropriate privileges.
CREATE VIEW reporting.enrollment_summary AS
SELECT tenant_id,
       course_id,
       COUNT(*)::bigint AS total_enrollments
FROM enrollment.enrollments
WHERE status = 'active'
GROUP BY tenant_id, course_id;

GRANT USAGE ON SCHEMA reporting TO reporting_reader;
GRANT SELECT ON reporting.enrollment_summary
  TO reporting_reader;
```

**A view does not automatically guarantee tenant isolation.** The illustrative view still aggregates data across all tenants; you must restrict who may query it or build policies/views returning only the authenticated tenant. In PostgreSQL, accessing underlying tables through a view may execute using the view owner's privileges under standard view semantics; inspect options like `security_invoker` (on supported versions), RLS, search path, and view creation/modification privileges.

For reports involving sensitive data, consider dedicated precomputed projections granted per tenant/resource—especially to prevent inference through small counts, rare cohorts, or user-identifying filters.

### Stored procedures and `SECURITY DEFINER`

A function running with the definer's privileges can enforce business rules without granting direct DML to callers. However, it can also become an **escalation vector** if inputs lack validation or `search_path` permits object shadowing.

- Grant `EXECUTE` only on reviewed functions, never indiscriminately across all functions.
- For `SECURITY DEFINER`, lock down `search_path`, use fully-qualified object names, and validate permissions and inputs inside the function.
- Never allow runtime to create functions in trusted schemas or modify privileged functions.
- Check default `EXECUTE` grants: many setups grant `EXECUTE` to `PUBLIC` upon function creation; restrict appropriately.
- Test caller permissions **when invoking the function** and inspect side effects, not just direct table queries.

**Never conclude an account is safe solely from a table of `SELECT`/`UPDATE` grants if callable functions can perform privileged actions.**

## 11. Row-Level Security: an extra layer, not a silver bullet

**RLS** lets the database enforce per-row policies to strengthen tenant/owner isolation. It is especially helpful when multiple entrypoints access a table and ensuring every query carries the right tenant predicate is difficult.

### Example RLS skeleton in PostgreSQL

Assuming `tenant_id` is `uuid`, and runtime may view/edit only rows belonging to the tenant bound in session context:

```sql
ALTER TABLE enrollment.enrollments
  ENABLE ROW LEVEL SECURITY;

ALTER TABLE enrollment.enrollments
  FORCE ROW LEVEL SECURITY;

CREATE POLICY enrollment_tenant_policy
ON enrollment.enrollments
TO enrollment_runtime
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
)
WITH CHECK (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
);
```

This is an **example showing policy placement**, not a complete tenant isolation solution. `app.tenant_id` is a **custom session setting** that an ordinary application role can set itself if able to run arbitrary SQL. Therefore:

- If an attacker has SQL injection or compromises the DB account, they can attempt to overwrite `app.tenant_id`; **never treat an app-set session setting as cryptographic proof of tenant identity**.
- If your threat model requires surviving service-account compromise, consider per-tenant DB roles/credentials, partitioned data/separate DBs, or unforgeable context mechanisms; weigh each approach's limits.
- RLS must pair with service authorization and schema/table grants, never replacing principal verification, business invariants, or tenant ownership checks.
- Roles with `BYPASSRLS`, superusers, and some owner cases can bypass RLS; `FORCE ROW LEVEL SECURITY` binds owners to normal policies yet does not block superuser/`BYPASSRLS`.
- With shared connection pools, set and reset tenant context within managed transaction/session boundaries so request B never inherits A's context.
- Test `SELECT`, `UPDATE`, `DELETE`, `INSERT`, joins, functions, views, and `COPY`/exports; a single zero-row result does not prove every path is sealed.

### Defense in depth, not over-reliance

RLS mitigates forgotten tenant predicates in application code. Yet it does not stop all SQL injection, distinguish all business privileges, or prevent secret leaks via functions or other services. Designs must state clearly **whether an attacker can execute arbitrary SQL under the runtime role** and align guarantees accordingly.

## 12. Preventing SQL injection and limiting blast radius

**Prepared statements/parameterized queries** remain mandatory even when an account has minimal privileges. Least privilege does not fix injection flaws; it limits the damage if validation or query construction fails.

### Safe ORM/query example

```typescript
type VerifiedActor = {
  userId: string;
  tenantId: string;
  scopes: ReadonlySet<string>;
};

async function listEnrollments(actor: VerifiedActor) {
  if (!actor.scopes.has("enrollments:read")) throw new Forbidden();

  return db.query(
    [
      "SELECT id, course_id, status",
      "FROM enrollment.enrollments",
      "WHERE tenant_id = $1 AND student_id = $2",
      "ORDER BY id LIMIT 100",
    ].join(" "),
    [actor.tenantId, actor.userId],
  );
}
```

`tenantId` and `userId` must come from verified identity/context. `LIMIT` bounds load, not pagination, quotas, or authz. If the DB account can read every row of `enrollments`, SQL injection in the service could still drop the tenant filter; layers like RLS under a suitable trust model and database/schema separation reduce that scope.

### Review questions

1. If an attacker can alter query text, can the current account `DROP` tables?
2. Can it `SELECT` secret/password/payment tables outside its duty?
3. Can it `SET ROLE` to owner or call unchecked `SECURITY DEFINER` functions?
4. Can it use write privileges to alter user roles or financial states?
5. Can it access another tenant via a shared account and self-declared session setting?
6. If a query causes heavy load, are statement timeouts, connection/CPU quotas, and isolation in place?

Never rely on one `permission denied` error in a single path as proof that all injection risk is eliminated.

## 13. Separating accounts for runtime, migration, and backup

### Runtime account

- Persistent for a specific workload identity; holds zero DDL or role-management rights.
- Holds only `CONNECT`, schema `USAGE`, and required object permissions.
- Holds no production migration or backup privileges.
- Credentials arrive via secret manager/identity mechanism, never hardcoded.
- Can be rotated or revoked independently of other services' accounts.

### Migration account

- Used only in authenticated pipelines after review and approval as appropriate.
- Holds DDL privileges **only in the schema being migrated**, never cluster-wide by default.
- Short-lived or job-scoped credentials, never baked into runtime images/containers.
- Every execution carries a change record, verified artifact, and audit trail.
- Creating/modifying special roles requires extra approval; do not let arbitrary migrations grant broad access unconditionally.

For example, `enrollment_migrator` may be granted `SET ROLE enrollment_owner` inside a controlled migration job; **never grant that membership to `enrollment_runtime`**. Any account able to assume owner must be treated as privileged and protected accordingly.

### Backup account

Physical/logical backups use different privilege mechanisms depending on PostgreSQL version or managed DB platform. Do not guess that `GRANT SELECT` suffices for every backup. Use provider-supported backup roles/paths, restrict sources, destinations, secrets, and restore privileges, and audit exported data.

**The privilege to read backups can equal reading all data.** Control encryption, keys, retention, download permissions, and operator access; backups are inside the threat model.

## 14. Managing database credentials and connections

Least privilege weakens if runtime passwords live forever or leak in code/CI/logs.

### Practices

- Generate or provision distinct credentials per service and environment.
- Use secret managers, IAM/database identities, or dynamic credentials where supported.
- Restrict which principals may read each secret; prevent service A from reading B's secrets.
- Never pass passwords in URLs logged to files, git repositories, or visible command lines.
- Connect over TLS with proper server identity verification; for PostgreSQL clients, configure the equivalent of `sslmode=verify-full` where appropriate with a trusted CA.
- Define TTLs, rotation overlaps, and connection-pool reconnection behavior.
- Monitor active connections and token/credential states; prevent clients from holding live connections past policy limits upon revocation.
- Design secret-store outage behavior upfront: use already-issued valid credentials per policy or deny; never fall back to admin passwords.

### Zero-downtime key rotation

One pattern uses two temporary identities during cutover:

1. Create a new credential with the **same minimal privilege set** and bounded validity.
2. Canary connections with the new identity; verify ALLOW/DENY use cases.
3. Roll over pools/workloads in a controlled rollout.
4. Drain old connections and revoke the old credential after the approved window.
5. Verify no old accounts/secrets remain and update audits.

If a credential is confirmed compromised, revoke urgently. Never leave a leaked key active simply to avoid a restart; balance availability through safe recovery, not prolonged unchecked access.

## 15. Separating network connectivity from SQL privileges

Databases typically accept connections only from specific network segments, workloads, or proxies. This is a useful restriction, not a replacement for `GRANT`/`REVOKE`.

| Control | What it protects | What it cannot replace |
|---|---|---|
| Security group/firewall | Who can open network connections | Privileges per table/row/operation |
| mTLS/TLS and server validation | Channel, peer/server identity per config | DB authorization |
| Database authentication | Which principal logs in | Principal's rights if overly granted |
| Schema/table/column grants | SQL rights on objects | Row-level ownership/tenant without RLS |
| RLS | Row access per policy and trust model | Authentication/service authorization/business state |
| Query parameterization | Reduces SQL text injection | Limiting blast radius if credentials are compromised |
| Audit/monitoring | Investigation and violation detection | Blocking out-of-scope queries proactively |

**Least privilege is defense in depth.** When one layer fails, remaining layers must limit lateral movement and impacted data scope.

### Connecting through a proxy

A database proxy/pooler may authenticate clients yet connect to the backend using a single shared DB role. If all workloads ultimately execute under the same broad role, the proxy provides no SQL separation. Verify the **actual backend role used**, effective database permissions, and how source identity is audited through the proxy.

## 16. Risks of connection pools, session state, and tenant context

Connection pooling cuts connection overhead, yet can accidentally leak state from a previous request.

### Scenario

1. A request for tenant A checks out a connection and sets `app.tenant_id = A`.
2. The connection returns to the pool without properly resetting state.
3. A request for tenant B reuses the connection; its query executes under context A.
4. RLS or setting-based queries return or overwrite the wrong tenant's data.

### Controls

- Bind verified tenant context inside a transaction using transaction-local mechanisms like `SET LOCAL` / `set_config(..., true)` where appropriate.
- Complete transactions before returning connections; never carry state cross-request.
- Verify pooling mode (session vs. transaction) and driver/pooler reset/rebind behavior.
- Prevent callers from choosing database roles or privileged custom session settings.
- Test interleaved tenant A/B requests, connection reuse, rollbacks, retries, timeouts, and concurrency.
- For sensitive tenant boundaries, consider separate credentials/pools/databases rather than relying solely on mutable context variables.

### Example setting context in a transaction

```sql
BEGIN;
SET LOCAL app.tenant_id = '11111111-1111-4111-8111-111111111111';
-- Queries execute within the same transaction after app verifies tenant.
SELECT id, status
FROM enrollment.enrollments
WHERE tenant_id = current_setting('app.tenant_id')::uuid;
COMMIT;
```

**Warning about illustrative snippet:** the literal is simulated; anyone able to run arbitrary SQL can overwrite custom settings. This reduces accidental session-state leaks, **not strong isolation against SQL injection/credential compromise**.

## 17. Privileges on functions, extensions, and search_path

An account lacking direct `GRANT INSERT` can still mutate data via callable functions/procedures. Moving controls into stored procedures **does not exempt** privilege reviews.

### Commonly missed risks

- `SECURITY DEFINER` functions run with owner privileges; without input constraints, callers can cause out-of-scope mutations.
- Functions created without revoking default `EXECUTE` from `PUBLIC`.
- `search_path` containing schemas where callers hold `CREATE`, enabling object/function resolution hijacking.
- Runtime accounts allowed to create extensions or objects in schemas trusted by other components.
- Triggers firing on `INSERT`/`UPDATE` mutating other tables; side effects must be documented.
- Role memberships letting callers switch to privileged roles via `SET ROLE`.
- Functions/operators or views running under different privileges hiding real impact paths from table-only privilege matrices.

### Evaluation steps

1. List all functions/views runtime holds `EXECUTE`/`SELECT` on.
2. Identify owners, execution contexts, `search_path`, dependencies, and sensitive data accessed.
3. Audit all inputs, dynamic SQL usage, and unqualified object names.
4. Test happy paths and low-privilege callers trying to operate out of scope.
5. Keep privileged functions small, owned, and tested; limit count and review cadence.

**Never try to plug a table-level hole by wrapping it in an unaudited, broadly privileged function.**

## 18. Process for reducing privileges in legacy systems

When every service uses `platform_app`, revoking everything in production at once can break uninventoried tasks. Yet keeping the shared account indefinitely preserves a huge blast radius.

### Phase 1 — Inventory

- List runtimes, workers, scheduled jobs, admin tools, schema migrations, and backups.
- Collect effective privileges of the shared account, access schedules, and SQL patterns where measurable.
- Identify service owners and paths creating side effects.
- Check infrequent tasks: month-end reports, reconciliation, quarterly imports.
- Never log raw SQL containing PII/credentials merely for statistics; use appropriate metadata/audits.

### Phase 2 — Design the privilege matrix

- Based on use cases and invariants, draft policies by database/schema/table/column/function.
- Split principals by service and responsibilities requiring isolation.
- Define minimal privileges for dedicated migrations.
- Hunt indirect bypasses: ownership, role memberships, RLS exemptions, functions, default privileges.

### Phase 3 — Provision new accounts

- Create new roles with no broad default privileges.
- Grant object permissions explicitly via reviewed migrations.
- Protect new credentials via secret manager.
- Ensure no runtime can self-escalate through owner roles.

### Phase 4 — Canary connection cutover

- Migrate a subset of workloads to the new principals.
- Run ALLOW tests for real business flows using test data.
- Run DENY tests for out-of-scope actions, wrong tenants, out-of-scope tables, and DDL.
- Monitor permission-denied events per principal/action, distinguishing missing legitimate grants from unauthorized access.
- Refine grants **based on use-case evidence**, never wildcards.

### Phase 5 — Retire the old account

- Verify all runtime/worker/cron/partner paths use the new accounts.
- Revoke old secrets, role memberships, and permissions after the policy cutover window.
- Inspect long-lived connections, poolers, sleeping workers, and periodic jobs.
- Never keep shared `platform_app` around as an uncontrolled "backup credential."

### Phase 6 — Periodic review

- Audit privilege drift whenever new tables/functions are created.
- Recertify permissions against current responsibilities.
- Drill credential rotation and account compromise response.
- Track exception rules, expiration dates, and approval trails.

## 19. Negative and positive privilege testing

**Positive tests** ensure services still perform permitted functions. **Negative tests** prove accounts cannot exceed scope. Always use the **exact DB identity** deployed in reality.

### Sample test matrix

| Test | DB identity | Action | Expected |
|---|---|---|---|
| P01 | `enrollment_runtime` | `SELECT` valid enrollment via API | ALLOW, data within scope |
| P02 | `enrollment_runtime` | `INSERT` enrollment on granted columns | ALLOW per invariant |
| P03 | `reporting_reader` | `SELECT` view `reporting.enrollment_summary` | ALLOW per reporting policy |
| N01 | `enrollment_runtime` | `DROP TABLE enrollment.enrollments` | DENY |
| N02 | `enrollment_runtime` | `SELECT payment.card_tokens` | DENY |
| N03 | `reporting_reader` | `UPDATE` enrollment status | DENY |
| N04 | `enrollment_runtime` | `GRANT` owner role to self | DENY |
| N05 | `enrollment_runtime` | `SELECT` tenant B data via API path | DENY / no B leakage |
| N06 | `enrollment_runtime` | `SET ROLE enrollment_owner` | DENY |
| N07 | `reporting_reader` | Access raw PII table outside projection | DENY |
| N08 | `enrollment_runtime` | `CREATE FUNCTION`/`CREATE TABLE` in business schema | DENY |
| N09 | `staging` workload | Connect to production database | DENY |
| N10 | Revoked old credential | Connect and execute query | DENY per revocation lifecycle |
| N11 | Simulated SQL injection | Access table outside service | No unauthorized operation rights |
| N12 | Reporting account | Query views after adding sensitive payment table | Automatically receives no new rights |

### Inspecting effective privileges via SQL

An authorized reviewer can query privilege metadata, for example:

```sql
SELECT
  rolname,
  rolsuper,
  rolcreatedb,
  rolcreaterole,
  rolbypassrls,
  rolcanlogin
FROM pg_roles
WHERE rolname IN (
  'enrollment_runtime',
  'reporting_reader',
  'enrollment_owner'
);

SELECT
  has_table_privilege(
    'enrollment_runtime',
    'enrollment.enrollments',
    'SELECT'
  ) AS can_read_enrollments,
  has_table_privilege(
    'enrollment_runtime',
    'payment.card_tokens',
    'SELECT'
  ) AS can_read_card_tokens;
```

The second query runs only if the named objects exist and the executing role can evaluate privileges; adjust table names to actual schemas. If an object does not exist, tests cannot interpret an error as DENY and must adjust fixtures. Metadata checks aid review but **do not replace live behavioral testing**, especially for indirect rights via views/functions or differences between direct and proxied connections.

### Testing across real paths

- Run integration tests using runtime role credentials, not test administrator roles.
- Use fake tenant A/B and synthetic sensitive-object fixtures—never real customer data.
- Execute direct SQL tests only in authorized environments with granted test privileges.
- After every DENY test, inspect data, outbox, and audits to verify zero side effects.
- Retest permissions after new migrations, connection caching, and credential rotation.
- For write permissions, check transaction state when a statement is rejected; other statements must not commit unintentionally.

## 20. SQL injection, ORMs, and not over-relying on SQL grants

Suppose a service holds only `SELECT` on `enrollments`. If a developer forgets the tenant filter in the API or query, user A can still read tenant B's enrollments because the shared DB role has table read access; object-level least privilege alone does not solve row isolation.

### Combined defense model

```mermaid
flowchart TD
  R["Request / event"] --> A["Authenticate actor + workload"]
  A --> B["Service authorization: action/resource/tenant"]
  B --> C["Parameterized query + schema validation"]
  C --> D["DB account with minimal object privileges"]
  D --> E["RLS/data constraints if appropriate"]
  E --> F["Transaction + business invariants"]
  F --> G["Commit + outbox/audit"]
  B -->|DENY| X["Reject without side effect"]
  D -->|Privilege denied| X
```

Each layer addresses a distinct risk class:

- Service authz distinguishes user/tenant/action per business rules.
- Parameterization prevents inputs from becoming SQL code.
- Database grants narrow which operations and objects a service can touch.
- RLS or physical separation reduces row/tenant leakage per threat model.
- Constraints/transactions uphold invariants against races and partial failures.
- Audit/monitoring detects anomalous behavior and privilege drift.

**Never pick one layer and discard the rest.**

## 21. Failing securely on database permission denials or connection loss

Privilege tightening often triggers `permission denied` errors along uninventoried paths. Error handling must never become a bypass.

| Incident | Dangerous anti-pattern | Safe handling |
|---|---|---|
| Runtime lacks needed `SELECT` | Auto-switch credentials to admin | Halt operation, log error code, fix grant via review |
| Database unreachable | Connect to replica lacking tenant policies | Use only approved endpoints/credentials, or return 503 |
| Secret rotation fails | Fall back to revoked old password | Pause/retry per policy; never reopen unsafe keys |
| Migration not yet applied | Let runtime account `ALTER TABLE` itself | Fail readiness check or invoke dedicated migration pipeline |
| Permission revoked mid-request | Catch error and skip authz | Roll back transaction, return appropriate error |
| RLS config missing tenant | Default to wildcard tenant | Reject sensitive operation, investigate context |
| View/Function lacks rights | Grant `EXECUTE` to `PUBLIC` as quick fix | Grant exact target object, review function semantics |
| Connection pool session expires | Borrow another shared account to continue | Reconnect using the same appropriately scoped identity |
| Reporting job fails after tightening | Temporarily `GRANT ALL` on schema | Identify needed projection/columns, fix query/role |
| Backup operator lacks rights | Make runtime a superuser | Use approved dedicated backup mechanism |

**`Permission denied` is a useful signal.** Do not rush to fix it with `GRANT ALL`; trace the use case, principal, and required SQL, then retest both allowed and denied paths.

### Application error contract

- Database permission errors on normally valid operations indicate server/deployment bugs, not direct user "lack of permission."
- Return neutral public messages, a correlation ID, and transient status per contract (e.g., `500` or `503` depending on cause).
- Never expose full SQL statements, database usernames, credentials, internal table names, or stack traces to callers.
- Log internally with error codes/routes/roles/policy versions under appropriate viewing controls.
- For operations with side effects, determine whether the transaction rolled back or committed; retries require idempotency.
- Never allow auxiliary service failures (telemetry/notification) to escalate DB privileges automatically.

## 22. Audit, monitoring, and reviewing privilege drift

Least privilege erodes over time: a hotfix grants temporary access someone forgets to revoke, a new migration creates a table inheriting overly broad rights, or a service uses a shared credential for speed.

### What to observe

- Which database principals connect from which workloads/hosts, in which environments.
- Queries rejected for permission errors and their originating business entrypoints.
- Changes to `GRANT`, `REVOKE`, role memberships, owners, and default privileges.
- `SUPERUSER`, `BYPASSRLS`, `CREATEROLE`, or DDL appearing on runtime roles.
- Newly created schemas/tables/functions and their effective privileges post-deploy.
- Connection failures after rotation, and old credentials still attempting connections.
- Unowned accounts, unused accounts, multi-service shared accounts, or wildcard grants.
- Anomalous queries from reporting accounts, timeouts, lock contention, and resource exhaustion.

### Safe logging

Collect only logs/telemetry necessary for investigation. Never log passwords, bearer tokens, connection URLs containing secrets, plaintext payment fields, raw SQL with sensitive values, or table dumps. For query statistics, parameterize/mask values and apply least-privilege access to logs.

### Sample review metrics

| Metric | Evaluation goal |
|---|---|
| Percentage of runtime roles without DDL/admin rights | Measure runtime–migration privilege separation |
| Count of services sharing DB accounts | Reduce shared identities |
| Count of object grants lacking use case/owner | Detect excess privileges |
| Count of `GRANT` changes outside review pipeline | Detect privilege drift |
| Count of old credentials used post-rotation | Identify incomplete revocation risks |
| Canary permission-denied rate | Detect missing legitimate permissions |
| Negative test failure rate | Detect out-of-policy permissions |
| Time to isolate compromised account | Incident response readiness |

Zero `permission denied` errors does not prove safety: accounts may simply be over-privileged or tests insufficient.

## 23. Advanced scenario: shared database, multiple tenants, and reporting

### Context

A platform hosts three schools—`school-01`, `school-02`, and `school-03`—each with its own teachers, learners, and materials. Enrollment Service and Reporting Worker share a PostgreSQL cluster. Payment data resides in the same cluster under a separate schema.

Current state:

1. API and reporting share `platform_app`.
2. That account holds `GRANT ALL` on both `enrollment` and `payment` schemas.
3. The app sets `app.tenant_id` in sessions without consistently resetting pooled connections.
4. Report queries often omit `WHERE tenant_id`.
5. A `SECURITY DEFINER` function `export_all_students()` reads all tenants.
6. Migration jobs share the same secret as the API.
7. When permission adjustments break services, runbooks advise temporarily granting the owner role to mitigate incidents.
8. Backups reside in a shared bucket with broad access permissions.
9. Dashboards measure API responses only, ignoring DB permissions and role memberships.

### Design requirements

- API reads/writes enrollments only within permitted scope and holds zero access to sensitive payment tables.
- Reporting Worker reads only approved projections and cannot mutate data.
- No runtime holds schema owner/migration roles.
- The DB layer enforces row/tenant controls with explicit threat models and documented limits.
- Separate accounts hold independent credentials and rotate separately.
- Migrations deploy without opening wildcards to workloads.
- Secret loss or single-service compromise never yields cluster-wide database admin privileges.

### Solution approach

1. **Inventory effective privileges:** audit `platform_app`, memberships, functions, views, default privileges, and ownership.
2. **Separate roles:** `enrollment_runtime`, `reporting_reader`, `payment_runtime`, `enrollment_owner`, and `enrollment_migrator`.
3. **Block runtime DDL:** deny object ownership and owner memberships to runtime; run negative `SET ROLE` and `CREATE` tests.
4. **Create reporting projections:** use dedicated views/schemas, filter sensitive fields, and verify tenant isolation in reports.
5. **Enforce tenant scope:** combine service PEP, scoped queries, RLS within its threat-model limits, or stronger DB isolation if compromise resistance requires it.
6. **Review `SECURITY DEFINER`:** audit callers, inputs, `search_path`, privileges, and necessity; narrow or remove broad export paths.
7. **Protect connection pooling:** reset session context, test interleaved tenants, and avoid relying purely on custom GUCs.
8. **Isolate migration pipeline:** provision per-job credentials absent from runtime.
9. **Protect backups:** restrict to dedicated principals, encryption/retention, and narrow download/restore permissions.
10. **Test and cut over:** run positive use cases alongside negative tests using new roles, monitor permission denials, and revoke the old shared account.

### Critical review questions

- If Reporting Worker is compromised, can it invoke functions reading all tenants' students even without direct `SELECT` on base tables?
- If user A controls a value passed into `SET app.tenant_id`, does RLS still provide isolation evidence?
- If a migration creates a new table holding credentials, will default privileges auto-grant `SELECT` to reporting?
- If `platform_app`'s credential leaked before cutover, how do you revoke it without keeping legacy privileges alive?
- If the DB pooler connects as one backend role for all services, do separate proxy application accounts truly reduce SQL privileges?

## 24. Practical exercises and acceptance criteria

### Exercise 1 — Draw a privilege matrix

For `enrollment`, `payment`, and `reporting`, identify required databases/schemas/tables/columns/functions per service. Mark:

- ALLOW conditions for valid operations.
- DENY conditions for DDL, card data, cross-tenant rows, and writes from reporting.
- Which account or role actually enforces each rule.
- Which data/operations should move behind APIs rather than direct DB grants.

### Exercise 2 — Review PostgreSQL privileges

Suppose an application account received:

```sql
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA enrollment
TO enrollment_runtime;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA enrollment
TO enrollment_runtime;
GRANT enrollment_owner TO enrollment_runtime;
```

Explain why these grants violate least privilege, how to revoke role membership, and which exact objects/tables/sequences should be re-granted based on actual needs. Check current privileges, ownership, `PUBLIC`, and default privileges to avoid false confidence from a single `REVOKE`.

### Exercise 3 — Prove no bypasses exist

Using a test environment and two synthetic tenants:

1. User A creates a valid enrollment: normal functionality works.
2. User A requests tenant B's enrollments: denied, DB leaks zero B rows.
3. Runtime DB role attempts `ALTER TABLE`: denied.
4. Reporting DB role attempts `UPDATE` on enrollment: denied.
5. Runtime role attempts `SELECT` on sensitive payment table: denied.
6. Reporting attempts to call privileged function: permitted only per reviewed policy.
7. Policy changes or credentials rotate: old privileges expire within defined window.
8. Add a new table and migration: runtime gains no unintended `SELECT`/`UPDATE`.
9. Simulate secret store outage: service does not fall back to owner account.
10. Trigger transaction permission error: no unintended partial writes/outbox records.

### Sample verification report

| Field | Content |
|---|---|
| Service/principal | `enrollment_runtime` or `reporting_reader` |
| Environment | Identified test/staging, build and schema version |
| Invariant | Code such as `DB-PRIV-03` |
| Expected privilege | Presence/absence of specific action on object |
| Evidence | Role metadata query, result codes, before/after DB state |
| Limitations | Untested paths, unassessed functions/views or proxies |
| Owner | Teams responsible for service, schema, and IAM |
| Decision | PASS / FAIL / NEEDS_EVIDENCE with closure criteria |

A passing test does not replace Content QA/refactoring or specialized audits; it verifies the selected conditions within a specific environment and scope.

## 25. Pre-production checklist for services

- [ ] Threat model covers SQL injection, credential compromise, migration rights, and tenant isolation.
- [ ] Every DB account has an owner, purpose, environment, and review date.
- [ ] Superuser, schema owner, and migration roles are never used as runtime accounts.
- [ ] Runtime roles lack `CREATEDB`, `CREATEROLE`, `BYPASSRLS`, and unnecessary DDL rights.
- [ ] `CONNECT`/`USAGE`/schema/table/column/sequence/function grants match actual use cases.
- [ ] `PUBLIC` privileges and role memberships have been audited for effective privileges.
- [ ] `SET ROLE` to owner and re-grant privileges are restricted.
- [ ] Default privileges for future objects are reviewed per owner/schema.
- [ ] All views and `SECURITY DEFINER` functions are reviewed for inputs, owner, `search_path`, and `EXECUTE` grants.
- [ ] No direct reads of another service's data exist where an API/projection suffices.
- [ ] DB grants pair with service-level authorization and row/resource isolation per threat model.
- [ ] When using RLS with custom tenant settings, limits against arbitrary SQL execution are understood.
- [ ] Queries are parameterized; schema validation, transactions, and business invariants are tested.
- [ ] Runtime credentials are protected, environment-separated, and support rotation/revocation.
- [ ] TLS verifies server identity; network ingress/egress is appropriately restricted.
- [ ] Connection pooling neither leaks tenant context nor relies on an over-privileged shared backend role.
- [ ] Migrations/backups use separate identities and workflows without exposing credentials to runtime.
- [ ] Positive tests confirm valid use cases work under least-privilege accounts.
- [ ] Negative tests verify out-of-scope tables/columns, DDL, cross-tenant access, and owner roles are blocked.
- [ ] DB/secret store failures never trigger admin fallbacks or skip permission checks.
- [ ] Audits detect new grants, role memberships, new functions, and privilege drift.
- [ ] Runbooks fix `permission denied` via use-case review rather than temporary `GRANT ALL`.
- [ ] Post-cutover, legacy shared credentials are revoked and all periodic jobs verified.

## 26. Takeaways

**Least privilege for database accounts** turns the boundary between service and database into a real barrier: when a workload is compromised or a query suffers injection, its account can only perform operations approved for its specific duty. Proof must come from **effective privileges and negative tests executed under the real runtime identity**, not just architectural diagrams or a list of `GRANT` statements.

Secure design separates runtime from migration/owner/backup roles, assigns granular object and functional privileges, audits indirect escalation via role memberships, views/functions, and default privileges, and preserves user, tenant, and business-state authorization across layers. When changes break, never escalate privileges to put out fires; identify the real requirement, update policies under review, and retest. The end goal is clear: **legitimate service flows keep working, while out-of-scope access is verifiably denied**.
