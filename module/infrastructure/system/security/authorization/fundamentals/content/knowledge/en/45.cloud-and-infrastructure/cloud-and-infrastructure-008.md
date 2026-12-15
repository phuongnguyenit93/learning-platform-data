# Database Cloud Policy: Authorization Policies for Cloud Databases

A SaaS application may enforce RBAC/ABAC properly at the REST API yet still leak data if the application runtime account can query every table in the database, a worker accesses the wrong tenant, or a cloud administrator account can create a snapshot and export data externally. A **database cloud policy** is the set of rules and mechanisms controlling **who can administer the database service, who can connect, which SQL operations can be executed, and which records within what scope can be accessed**.

This lesson belongs to the **Cloud and Infrastructure** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. It connects the **subject – action – resource – context** model across IAM layers, database roles, object/tenant permissions, ABAC conditions, operational policies, auditing, and unauthorized-access testing. The goal is not merely configuring one cloud rule, but building a **complete, explainable, and verifiable permission enforcement chain**.

Running example: a document management service runs on a cloud platform using managed PostgreSQL. Tenants A and B share a database, with data carrying `tenant_id`. The API runs under a workload identity and connects to the database using a least-privileged database principal. An `editor` user in tenant A may only modify documents they own that are unlocked, and may not modify tenant B documents even when knowing the exact ID.

## 1. Policy Layers to Distinguish

Saying "we already have Cloud IAM, so the database is safe" is a misconception. An architecture typically has multiple control layers:

| Layer | Core Question | Example |
| --- | --- | --- |
| **Cloud control plane** | Who can create, delete, reconfigure, back up, or export the database? | Workload A cannot create snapshots or edit firewalls |
| **Network boundary** | Which connections can reach the database? | Private network, firewall, security group, mTLS/TLS |
| **Database authentication** | Which connections are recognized as a database principal? | Database account/role or cloud-identity-federated login |
| **Database authorization** | Which commands may the database principal run on schemas/tables/views/functions? | `GRANT SELECT`, `UPDATE(title)`, no `DROP TABLE` |
| **Row-/column-level control** | On which rows/columns are reads or writes permitted? | PostgreSQL RLS by tenant; only `title` column updatable |
| **Application authorization** | Which actions may the business user perform on the real object? | `editor` and owner permitted `document:update` while unlocked |
| **Auditing and monitoring** | Who granted permissions, read/modified data, changed policies, or created backups? | Cloud audit + database audit + application decision log |

**Authentication differs from authorization:** successfully logging in to a database only proves the connection identity was accepted; it does not mean the connection can `SELECT` every table. A valid user JWT likewise does not prove that user may view a specific document.

**Network policy does not replace data policy:** restricting connections to an internal network reduces attack surface, yet if an internal workload is compromised, the database still needs operation and data-scope limits.

## 2. Assets, Subjects, Actions, and Context in Cloud Databases

The same `subject – action – resource – context` structure applies across layers, while avoiding mixing up identities across them.

| Component | Cloud Control Plane | Database/Data Plane | Application |
| --- | --- | --- | --- |
| Subject | Cloud identity of admin/pipeline/workload | Database role/principal of the connection | User, service actor, tenant membership |
| Action | Create instance, change config, snapshot, export | Connect, SELECT, INSERT, UPDATE, DELETE, EXECUTE | `document:read`, `document:update`, `report:export` |
| Resource | DB instance/cluster, snapshot, key, backup | Database, schema, table, row, column, function | Document, report, project, sharing relationship |
| Context | Environment, project/account, tags, workload trust | Session role, transaction, tenant scope, row state | Owner, membership, classification, MFA, time |
| Policy source | Cloud IAM/resource policy | GRANT/REVOKE, RLS, view, role | PDP, RBAC/ABAC, object grants |

A workload identity for `document-service` may be granted permission to connect to the DB while having **no** permission to create snapshots, alter security settings, or read secrets of other services. Once connected, database role `app_runtime` holds only permissions on necessary schemas/tables. Thereafter, the application still must verify the end subject, action, and real resource to protect customer data.

These layers provide **defense in depth**: a failure in one layer should not become unlimited access across all remaining layers. However, extra layers must never be used as an excuse to skip service-level authorization.

## 3. Data Flow Diagram and Trust Boundaries

```mermaid
flowchart TD
    U[User / Client] -->|Session or access token| API[API PEP]
    API --> AUTH[Authentication + tenant membership]
    AUTH --> PDP[PDP: RBAC / ABAC / object policy]
    API -->|Workload identity| IAM[Cloud IAM / credential broker]
    IAM -->|DB authentication| POOL[DB connection pool]
    API -->|Trusted subject + tenant context| POOL
    POOL -->|Parameterized SQL / transaction| DB[(Managed cloud database)]
    DB --> RLS[DB grants + RLS + constraints]
    RLS --> DATA[(Rows / Columns)]
    ADMIN[Cloud admins / IaC pipeline] -->|Control-plane policies| CP[DB instance, snapshots, networking]
    CP --> DB
    API --> AUDIT[Application authorization audit]
    DB --> DBAUDIT[Database activity audit]
    CP --> CAUDIT[Cloud management audit]
```

Boundaries that must be verified:

1. **Client → API:** `tenantId`, `ownerId`, and `roles` in body/query/headers are not permission authorities; verify identity and membership on the server.
2. **API → cloud identity:** workloads must use service-assigned identities, not developer admin credentials or root/admin accounts.
3. **Application → DB pool:** database connections use a dedicated least-privilege database role; tenant/user context must be set trustworthily and isolated across requests.
4. **DB role → table/row:** a role with `SELECT` on a table cannot necessarily see every row if RLS is configured; conversely, RLS can be bypassed if the role holds elevated privileges.
5. **Cloud management → snapshot/export:** accounts able to back up or export data via the control plane must be controlled independently from in-database `GRANT`s.
6. **Database → backups, replicas, analytics:** every copy, read replica, export, and ETL pipeline creates another data-access path requiring separate authorization, encryption, and auditing.

## 4. Cloud IAM: Service Administration vs. Data Access

**Control-plane IAM** generally restricts infrastructure administration APIs: creating/deleting instances, modifying networking, changing configs, managing backups/snapshots, restores, exports, reading configs, or changing encryption keys. These operations can directly impact data security.

Illustrative authorization matrix, not syntax portable across every cloud:

| Principal | Connect/Use Database | Configure Instance | Create/Export Snapshot | Change Network | Manage IAM |
| --- | --- | --- | --- | --- | --- |
| `document-service` | Only needed app DB | Deny | Deny | Deny | Deny |
| `report-worker` | Only granted report data | Deny | Deny | Deny | Deny |
| `migration-pipeline` | Within approved migration window | Very narrow per need | Deny by default | Deny | Deny |
| `db-operator` | Per task and procedure | Approved within scope | Special permission, audited | Per authorization | Cannot self-escalate |
| `security-auditor` | Appropriate log/metadata read access | Deny | Deny | Deny | Deny |

Principles:

- **Least privilege:** grant only needed actions, resources, environments, and duration.
- **Separation of duties:** code deployers do not implicitly administer IAM, KMS, or export full snapshots.
- **Workload identity:** prefer workload-bound identities and short-lived credentials/supported federation mechanisms, reducing reliance on static secrets.
- **Control sensitive operations:** backups, snapshots, restores, exports, admin accounts, encryption keys, and network changes require approval/monitoring.
- **Block indirect privilege escalation:** permissions to assign roles to workloads, modify policies, or read secrets can lead to data access even if the principal cannot `SELECT` directly.
- **Environment scoping:** staging principals must never automatically exercise production permissions; CI/CD permissions stay separate from runtime permissions.

Cloud IAM **does not automatically translate a user's business `editor` role into a database role with exact document permissions**. Most applications use one or a few service principals to connect to the database and then enforce per-user checks in the application/PDP and/or RLS.

## 5. Database Authentication and Connection Permissions

Managed databases support multiple authentication methods: passwords/secrets, certificates, cloud-identity-linked logins, or short-lived connection tokens. Names and support details depend on provider, engine, and specific configuration.

Regardless of method chosen, verify:

- The database accepts principals only from the right environment, instance, DB name, and intended purpose.
- The application never holds admin credentials or an account owning all schemas.
- Credentials and tokens are time-bounded and rotated/revoked; connection pools handle refresh without widespread outages.
- Connections use appropriate encrypted channels, verifying server identity/certificates per selected security configuration.
- Rejected connections never fall back to a higher-privilege user or alternate connection string.
- Connection counts, timeouts, and quotas are bounded to mitigate pool exhaustion during DB failures.

**A successful connection does not prove row-level authorization:** a service may hold `CONNECT` to the database yet lack permission to read sensitive tables, or only be permitted to read rows matching a verified tenant.

## 6. Designing Database Roles and `GRANT`s

In PostgreSQL, dedicated database roles can serve specific needs:

| Role (Illustrative) | Purpose | Intended Permissions |
| --- | --- | --- |
| `app_runtime` | API reading/updating documents | Only required tables/columns and operations |
| `report_readonly` | Worker/reporting | Read policy-filtered views/datasets |
| `migration_owner` | Controlled schema/RLS migrations | Procedural DDL, never used at runtime |
| `audit_writer` | Recording audit events | Append-only on appropriate tables/outboxes |
| `ops_break_glass` | Special incident handling | Temporary permissions, approval, logging, and revocation |

A statement like `GRANT SELECT ON app.documents TO app_runtime` may be needed for reads, yet table-level GRANT alone is **not enough** to restrict rows. Combine column privileges, reviewed views/procedures, RLS, and business logic.

Example runtime role needing only to view basic columns and edit titles:

```sql
-- Assumes role app_runtime was created by provisioning and does NOT
-- hold SUPERUSER, BYPASSRLS, CREATE ROLE, or table ownership.
GRANT USAGE ON SCHEMA app TO app_runtime;

GRANT SELECT (id, tenant_id, owner_id, title, locked)
  ON app.documents TO app_runtime;

GRANT UPDATE (title)
  ON app.documents TO app_runtime;

-- Do not grant UPDATE(tenant_id), UPDATE(owner_id),
-- UPDATE(locked), DELETE, or TRUNCATE just because the API can rename titles.
```

For services with diverse functionality, a single role may not fit everything. Runtime roles can be split by workload type, resource, and risk. However, adding many roles requires lifecycle management and accurate mapping; having more roles alone does not guarantee sound policies.

**Note:** `TRUNCATE`, DDL, calling `SECURITY DEFINER` functions, file/snapshot exports, or reading through other views can bypass expected checks. Audit all access paths, not only `SELECT` and `UPDATE`.

## 7. Row-Level Security (RLS) in PostgreSQL

RLS enables the database to enforce read/write conditions **per row**. Simple example on a documents table with columns `id`, `tenant_id`, `owner_id`, `title`, and `locked`:

```sql
-- Assumes schema/table and role app_runtime already exist,
-- and table is owned by migration_owner.
ALTER TABLE app.documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.documents FORCE ROW LEVEL SECURITY;

-- Tenant context must be verified by the application before setting.
-- Missing setting => NULL => matches no rows; invalid UUID => error.
CREATE POLICY documents_read_tenant
ON app.documents
FOR SELECT TO app_runtime
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
);

-- Rename title only if subject is owner, same tenant, and unlocked.
CREATE POLICY documents_update_owner_unlocked
ON app.documents
FOR UPDATE TO app_runtime
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
  AND owner_id = NULLIF(current_setting('app.subject_id', true), '')::uuid
  AND locked = false
)
WITH CHECK (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
  AND owner_id = NULLIF(current_setting('app.subject_id', true), '')::uuid
  AND locked = false
);
```

**Understanding `USING` and `WITH CHECK`:**

- For `SELECT`, `USING` restricts which rows are visible.
- For `UPDATE`, `USING` checks existing rows the operation may touch; `WITH CHECK` validates that the updated row still satisfies constraints.
- If no policy applies, PostgreSQL RLS defaults to deny for roles subject to RLS.
- Policies combine under PostgreSQL's permissive/restrictive semantics. Adding another permissive `UPDATE` policy can create an unintended **OR** branch; review the combination of all policies, not just each policy in isolation.
- `GRANT UPDATE(title)` restricts modifiable columns; `WITH CHECK` protects row conditions. Both are needed, and the application still must determine the real action to block invalid business operations.

**Critical limitations:**

1. Roles with `BYPASSRLS` or superuser privileges bypass RLS. Table owners are typically exempt from RLS without `FORCE ROW LEVEL SECURITY`; `FORCE` does not turn superuser/`BYPASSRLS` into an ordinary role.
2. `current_setting('app.tenant_id', true)` merely reads session/transaction settings. **This value is not an independent proof of tenant.** If a client can execute arbitrary SQL under the same DB role, it can attempt to alter settings and break isolation.
3. Only a trusted backend may set context from verified sessions/memberships; prevent SQL injection, disallow direct customer connections with runtime credentials, and restrict `EXECUTE` on functions capable of altering context.
4. RLS alone does not protect every asset: cloud admin actions, backups, functions/views running with other privileges, logging, file exports, and queries via other services all require separate controls.
5. The example is an **illustrative partial config**; production must account for RLS on `INSERT`/`DELETE`, other roles, views, functions, migrations, and live policy versions.

Never treat RLS as a "magic layer" that automatically fixes authorization bugs in the API. If the application supplies the wrong subject or tenant, syntactically valid RLS will enforce the **wrong context**.

## 8. Connection Pooling: Preventing Tenant Context Leaks Across Requests

Cloud databases are typically accessed through connection pools to reduce connection setup overhead. One physical connection may be reused across multiple users and tenants.

Anti-pattern:

```text
Tenant A request:
  SET app.tenant_id = 'tenant-A';    -- setting persists on session
  SELECT ...;
  return connection to pool

Tenant B request:
  forgets to reset tenant context
  SELECT ...;                       -- accidentally inherits tenant-A
```

A safer approach sets context **within the same transaction** using `SET LOCAL` or `set_config(name, value, true)`, ensuring the local value is cleared when the transaction ends:

```sql
BEGIN;

SELECT set_config('app.tenant_id', :verified_tenant_uuid, true);
SELECT set_config('app.subject_id', :verified_subject_uuid, true);

-- Use the same connection in the transaction and parameterized queries.
SELECT id, title
FROM app.documents
WHERE id = :document_id;

COMMIT;
```

Even on transaction rollback, ensure connections are properly returned to the pool. In real applications, verify whether your driver and pooler support transaction-local settings under the active pooling mode; never assume session affinity under transaction pooling or statement pooling.

**Do not rely solely on a tenant GUC to protect a system allowing users to submit raw SQL.** In that trust model, stronger mechanisms are required—such as separate roles/credentials, policies at a trusted gateway/proxy, or a different database isolation model. If SQL injection exists in the backend, an attacker can break many context assumptions even with RLS enabled.

## 9. TypeScript Example: Updating a Document via Transaction and RLS

Illustrative Node.js example using the `pg` library. `VerifiedContext` must be produced by server middleware and membership services; never accept subject/tenant directly from a JSON body. `authorizeDocumentUpdate` is the PDP/application authorization verifying proper role, grants, and action before running the update query.

```ts
import type { Pool, PoolClient } from "pg";

type VerifiedContext = Readonly<{
  subjectId: string;        // UUID from authenticated identity
  tenantId: string;         // UUID verified against membership
  requestId: string;
}>;

type Ports = {
  pool: Pool;
  // Inside port, load real document in trusted tenant, check owner,
  // locked, role/grants, and policy; never decide solely from documentId.
  authorizeDocumentUpdate(input: {
    subjectId: string;
    tenantId: string;
    documentId: string;
    action: "document:update";
    requestId: string;
  }): Promise<"Permit" | "Deny" | "Indeterminate">;
};

class Forbidden extends Error {}
class AuthorizationUnavailable extends Error {}
class NotFoundOrForbidden extends Error {}
class InvalidInput extends Error {}

export async function renameDocument(
  ctx: VerifiedContext,
  documentId: string,
  title: string,
  ports: Ports
): Promise<{ id: string; title: string }> {
  if (!ctx.subjectId || !ctx.tenantId || !documentId) {
    throw new InvalidInput();
  }
  if (!title.trim() || title.length > 200) {
    throw new InvalidInput();
  }

  const decision = await ports.authorizeDocumentUpdate({
    subjectId: ctx.subjectId,
    tenantId: ctx.tenantId,
    documentId,
    action: "document:update",
    requestId: ctx.requestId
  });

  if (decision === "Indeterminate") {
    throw new AuthorizationUnavailable();
  }
  if (decision !== "Permit") throw new Forbidden();

  const client: PoolClient = await ports.pool.connect();
  try {
    await client.query("BEGIN");

    // Only trusted backend may invoke with verified context.
    // true: setting applies only within the current transaction.
    await client.query(
      "SELECT set_config('app.tenant_id', $1, true), " +
      "set_config('app.subject_id', $2, true)",
      [ctx.tenantId, ctx.subjectId]
    );

    const result = await client.query<{ id: string; title: string }>(
      "UPDATE app.documents " +
      "SET title = $1 " +
      "WHERE id = $2 AND tenant_id = $3 AND owner_id = $4 " +
      "AND locked = false " +
      "RETURNING id, title",
      [title, documentId, ctx.tenantId, ctx.subjectId]
    );

    if (result.rowCount !== 1) {
      // Primary key ID yields 0 or 1 row; 0 may result from
      // non-existence, wrong tenant, wrong owner, locked, or RLS.
      throw new NotFoundOrForbidden();
    }

    await client.query("COMMIT");
    return result.rows[0];
  } catch (error) {
    await client.query("ROLLBACK").catch(() => undefined);
    throw error;
  } finally {
    client.release();
  }
}
```

This pattern establishes three boundaries:

1. **Application PDP** determines `Permit` for action `document:update` based on roles, grants, and policy; a valid token alone is insufficient.
2. **WHERE clause** explicitly specifies tenant, owner, lock state, and ID, limiting risk if policy/RLS layers are misconfigured.
3. **RLS + column GRANT** constrain what the database role may alter, even if another route accidentally runs a broader query.

**Additional requirements for production:**

- Bind verified tenant/subject to session and membership, controlling revocation/grant freshness; prevent clients from modifying `VerifiedContext`.
- Define a consistency strategy when permissions/owner/lock change between `authorizeDocumentUpdate` and `COMMIT`. The `WHERE` clause guards against changes to row owner/lock/tenant, yet **does not independently detect revoked roles/memberships**. Grant version/epoch, appropriate transactions, or re-checks may be needed per security requirements.
- Handle `COMMIT`/network errors where write outcome is unknown; use operation IDs/idempotency for retryable operations.
- Record application and business audits accurately reflecting commit outcomes, potentially using a transactional outbox for sensitive actions. The example above omits durable auditing.
- Ensure `app_runtime` does not own tables, holds no `BYPASSRLS`/superuser privileges, cannot run migrations/DDL, and cannot invoke privilege-escalating functions unexpectedly.
- Account for poolers switching connections, transaction timeouts, context resets, SQL injection, and DB errors; never conclude safety solely from this snippet.

## 10. Multi-Tenant Databases: Three Isolation Models

Multi-tenant data in the cloud can be stored in several ways:

| Model | Advantages | Risks and Requirements |
| --- | --- | --- |
| **Shared DB, shared schema, `tenant_id`** | Cost-effective, simple to operate across many tenants | Every query needs tenant-scope; RLS/PEP/testing are critical |
| **Shared DB, separate schema per tenant** | Partitions objects by schema | Must control `search_path`, database roles, migrations, cross-schema access |
| **Dedicated database or instance per tenant** | Stronger isolation of data/config/failure domains | Higher cost, provisioning, credential, and ops overhead; control-plane access still must be restricted |

No model exempts application authorization. Even with tenants A/B in separate databases, a user in A can still attempt to access another user's documents in A, or a service might select the wrong database connection.

With shared schemas, **never omit tenant filters** in list/search/bulk/export queries; RLS helps defend but must be tested using the real runtime role. With separate schemas, tenant schema resolution must derive from trusted context with properly allowlisted/quoted identifiers, preventing SQL injection and wrong `search_path`. With dedicated instances, manage per-tenant identities/credentials, routing, snapshots, and backups.

If residency or regional separation requirements exist, backups/replicas/exports must also uphold committed boundaries; placing the primary DB in the right region does not prove every copy stays there.

## 11. Policies for Sensitive Operations Beyond Ordinary SQL

Cloud database controls must cover **non-SQL paths**:

| Operation | Risk | Required Protections |
| --- | --- | --- |
| Create snapshot/backup | Copies all tenants' data | Separate IAM admin, encryption, audit, retention |
| Restore snapshot | Restores into inappropriate environment or network | Approval, scope, credentials, network, data-handling checks |
| Export to object storage | Leaks many rows bypassing RLS/API | IAM on both DB and storage, bucket policy, encryption, lifecycle |
| Create read replica | Copy may have different policies/roles | Consistent IAM provisioning, networking, database authorization |
| Change security settings/firewall | Widens DB access paths | Change control, review, and drift detection |
| Change parameter groups/extensions | Alters execution privilege surface | Approval, function/extension permission testing |
| Run migrations | DDL can drop/alter RLS or GRANTs | Dedicated pipeline role, SQL migration review, rollback |
| Manage encryption keys | Can impact access or decrypt backups | Separate KMS policies, key usage auditing |
| Rotate secrets/credentials | Workloads may lose connectivity or receive wrong permissions | Safe rotation, secret partitioning, recovery |

**Encryption at rest and in transit are necessary, yet do not decide who may read rows.** An entity allowed to export snapshots or create full-privilege credentials can access data via paths bypassing the application PEP. Hence IAM, secret stores, backup/restore, and data-plane policies must all be threat-modeled together.

## 12. Workload Permissions, Secrets, and Secure Connections

A cloud architecture typically involves multiple principals: API, background workers, report export jobs, migration pipelines, DBAs, and security auditors. Sharing one all-powerful database credential across all components amplifies impact if one workload is compromised.

Design guidelines:

1. **Per-workload identity:** separate `document-api`, `report-worker`, and `migration-job`; never hardcode secrets in source code or container images.
2. **Task-based DB principals/roles:** API runtime has no DDL; report worker cannot update tables; migrations hold schema privileges via a separate workflow.
3. **Secret manager/credential broker:** issue scoped credentials with rotation and auditing; restrict secret-read access no broader than required.
4. **Restricted networking:** private endpoints or appropriate firewalls, TLS, restricted egress; never treat internal IP as SQL authorization proof.
5. **Per-environment connections:** staging must not use production secrets/DB principals; never reuse admin connection strings in applications.
6. **Pool/quota limits:** reduce connection exhaustion and cross-tenant/worker disruption.
7. **Revocation and incident response:** maintain capability to disable workload credentials, terminate sessions, and audit granted permissions.

When using Cloud IAM federation for database login, know **which database role** is mapped and its `GRANT/RLS` permissions. Merely replacing passwords with IAM tokens does not automatically give the database role fewer permissions.

## 13. Policy Management, Schema Changes, and Drift

A system configured securely at launch can lose protection after migrations:

- Creating a `documents_archive` table while forgetting to enable RLS.
- Adding a new permissive policy that widens `SELECT`/`UPDATE` scope unintentionally.
- Granting `GRANT SELECT` on a new schema/table to `PUBLIC` or runtime roles unintentionally.
- Putting migration-owner credentials into the app's deployment secrets.
- Adding a high-privilege view/function and exposing it through an API.
- Restoring a snapshot carrying a policy version, roles, or data mismatched with the target environment.

A change management workflow should include:

```mermaid
flowchart TD
    A[Propose IAM / DB policy or migration] --> B[Review privilege diff and tenant impact]
    B --> C[Validate schema and policy]
    C --> D[Run authorization and negative tests]
    D --> E[Approve change and record revision]
    E --> F[Deploy with separate migration identity]
    F --> G[Verify deployed GRANT / RLS / IAM posture]
    G --> H[Monitor audit and drift]
    H -->|Unexpected change| I[Investigate / remediate / rollback]
```

**Drift detection** compares live state against approved configuration: Cloud IAM bindings, security groups/firewalls, database roles/grants, RLS-enabled tables, policy definitions, privileged functions, and secret access. Never treat Git/IaC as sole proof: runtime state can be modified via console or emergency operations.

When rolling back a database migration, verify whether **both data and policies** can return to a consistent state. Never drop RLS for a "quick recovery" if doing so opens permissions. Once data changes occur, rolling back schemas can be more complex than rolling back a policy file.

## 14. Fail Closed, Incidents, and Decision Freshness

Availability must coexist with authorization correctness:

| Incident | Unsafe Behavior | Recommended Behavior |
| --- | --- | --- |
| Membership service timeout | Assume user has high default role | Disallow operation if permissions cannot be verified |
| PDP error | Skip checks to keep HTTP 200 | Fail closed, return appropriate dependency error |
| Cloud identity token expires | Fall back to backup admin credentials | Refresh via proper mechanism or reject connection |
| Pool returns connection holding tenant A context | Tenant B query reads tenant A rows | Transaction-local context, isolation tests |
| Database lacks tenant setting | View all rows | RLS defaults to matching nothing, reject request |
| Broken RLS policy after migration | Temporarily use `BYPASSRLS` role | Halt rollout, controlled rollback/repair |
| Read replica lags membership updates | Use revoked grant to allow updates | Guarantee freshness or read authoritative permission source |
| Mandatory audit fails to save | Commit role change without trace | Transactional outbox/rollback when mandatory |
| Backup/export mis-scoped | Send data to overly broad storage | Verify IAM, location, encryption prior to operation |

If the application caches roles or policies, specify **max staleness**, `grantsVersion`, and `policyRevision`. Cache hit does not equate to active permission. For sensitive operations like changing roles, exporting customer data, or altering DB configs, require authorization freshness closer to commit time.

Distinguish legitimate `Deny` (403/404 per policy) from `Indeterminate` or infrastructure errors (5xx/503). Neither permits unauthorized side effects, yet they require distinct auditing and operational handling.

## 15. Auditing from Cloud to Row

No single log source covers the entire authorization chain:

| Audit Source | Reveals | Cannot Alone Conclude |
| --- | --- | --- |
| Cloud management audit | Who changed IAM, firewall, instance, snapshot, export | Which business user was authorized to view a row |
| Database activity audit | Which DB principal ran which statement/table/function | End principal/user context if app did not pass it trustworthily |
| Application authorization audit | Subject/action/resource/tenant, decision, and policy revision | Whether data commit succeeded without action outcome |
| Business/outbox audit | Which business operations committed | All decisions denied at API |
| Secret/KMS audit | Principal reading secret or using key per supported logs | Whether row content was properly authorized |

Illustrative application event:

```json
{
  "eventType": "authorization.decision",
  "requestId": "req-doc-824",
  "subjectId": "user-A-12",
  "tenantId": "tenant-A",
  "action": "document:update",
  "resourceId": "doc-A-7",
  "decision": "deny",
  "policyRevision": "authz-21",
  "reasonCode": "NOT_OWNER",
  "databaseRole": "app_runtime"
}
```

Audits require least-privilege access, retention, and protection against unauthorized modification/deletion. Avoid logging passwords, DB connection tokens, access tokens, cookies, encryption keys, or full customer records. If durable auditing is mandatory for permission or sensitive data changes, design appropriate transaction/outbox mechanisms.

Metrics should track connection error rates, RLS queries returning 0 rows, timeouts, policy decisions, drift, snapshot/export operations, and credential rotations. Never put `userId`, `resourceId`, tokens, or request IDs into high-cardinality metric labels.

## 16. Threat Model: Privilege-Bypass Paths to Consider

| Threat | Condition Leading to Bug | Key Controls |
| --- | --- | --- |
| BOLA/IDOR | API loads document by ID without checking owner/tenant | Tenant-scoped query, PDP, and RLS |
| Cross-tenant read | Pool reuse retains previous tenant context | `SET LOCAL` in transaction, reset/verify |
| Mass assignment | Request body maps into `ownerId`, `tenantId` | Field allowlists, separate action permissions, column GRANT |
| Excessive DB privilege | Runtime uses migration owner | Principal without DDL/BYPASSRLS |
| RLS bypass | Superuser/BYPASSRLS role, high-privilege functions | Role audits, function/view review, unprivileged runtime |
| SQL injection | Caller can execute unexpected SQL | Parameterized queries, restricted roles, input and DB permission controls |
| Backup exfiltration | IAM allows overly broad snapshot/export | IAM resource/operation constraints, audits, and reviews |
| Unauthorized schema change | Migration adds table or permissive policy | IaC/migration review, drift tests |
| Unscoped analytics | Worker exports dataset skipping object policy | Dedicated export permissions, filtered datasets, job revalidation |
| Credential theft | Secrets/tokens leaked from logs or images | Secret manager, rotation, short-lived credentials |
| Stale grant | Replica/cache misses revoked role | Revocation SLO, version/epoch, fail closed |
| Function privilege escalation | `SECURITY DEFINER` runs as owner with unsafe search path | Review and restrict EXECUTE, define safe `search_path` |

Examples of hypotheses to test in an authorized staging environment: tenant A editor token + tenant B document ID, role lacking DDL, alternating A/B pool usage, RLS under the real runtime role, grant revoked while token remains valid, and a migration accidentally adding a table without RLS.

Do not check only HTTP status codes; verify DB state, export files, audits, and post-operation state. An API returning 403 after modifying the document in the database still has an authorization vulnerability.

## 17. Cloud Database Policy Testing Matrix

| Test Case | Setup | Expectation |
| --- | --- | --- |
| Runtime role tries `DROP TABLE` | Connect as `app_runtime` | Denied |
| Runtime role tries editing `tenant_id` | `UPDATE(tenant_id)` | Denied by column privileges |
| Editor A reads authorized document A | Verified principal and tenant | Returns only allowed fields |
| Editor A edits owned, unlocked document A | Valid RBAC/ABAC | Updates only exact row/fields |
| Editor A edits unowned document A | No object grant | Denied; DB unchanged |
| Tenant A admin tries editing document B | Valid role in A, resource in B | Blocked/hidden; DB B unchanged |
| Locked document | Valid owner/editor but `locked=true` | Not updated |
| Pool reuse A then B | Same physical DB connection, new transaction | Does not reuse tenant A context |
| Tenant context unset | Transaction lacks `app.tenant_id` | Sees no rows or returns safe error |
| Tenant GUC holds invalid UUID | Malformed input | Errors, returns no data |
| RLS policy widened | Migration test | Detects Permit scope expansion |
| New table lacks RLS | CI schema security check | Build/deploy blocked by guardrail |
| Runtime has `BYPASSRLS` | Inspect effective role attributes | Misconfiguration detected, fails check |
| Readonly worker tries update | Reporting principal | Denied |
| Editor permission just revoked | Using valid token/session | Blocked within revocation target |
| PDP/membership timeout | Inject dependency failure | Fail closed, no side effects |
| Cloud workload tries snapshot | Runtime service principal | IAM denies and logs appropriately |
| Pipeline creates authorized snapshot | Granted ops principal | Proper approval/scope/encryption/audit |
| Restore/backup to unauthorized region | Target in disallowed region/scope | Blocked by policy/governance constraint |
| Privileged SQL function | Runtime calls mis-granted function | Tests catch escalation path |
| Multi-tenant export file | Worker given dataset request | Only exact authorized data included |
| Mandatory audit/outbox fails | Role-change transaction | Sensitive change does not commit |

### 17.1. Testing with the Real Database Role

A unit test calling `canEditDocument()` proves only app-layer logic. For RLS and GRANTs, run **integration tests connecting to the database using the actual runtime role**. Running tests as superuser or table owner does not reflect real application permissions.

For PostgreSQL, use a dedicated test harness creating tenants A/B and connecting through a production-like pool, setting context in transactions. Test direct queries and API flows—including SELECT, UPDATE, functions, views, bulk operations, and mid-commit failures. If the role holds `BYPASSRLS` or test setup accidentally uses the migration owner, the test must fail rather than silently pass.

### 17.2. Reconciling User Policies with Database Permissions

A PDP `Permit` for `document:update` does not grant SQL permission to modify every column/table. Conversely, a database `GRANT UPDATE` does not permit a business user to operate on arbitrary objects. Test **both layers** to ensure the final result is the intersection of conditions:

```text
Executable =
  authenticated principal
  AND authorized application action for this resource
  AND valid tenant / object / ABAC context
  AND DB principal has limited SQL privilege
  AND row / column policy permits operation
  AND transaction state and required obligations remain valid
```

If any mandatory condition is missing, no unauthorized side effect may occur.

## 18. Practice Exercise: Cloud Document SaaS

The `DocsCloud` application has two tenants A and B on a managed PostgreSQL database. Principals:

- `api-runtime`: API service, connects as role `app_runtime`.
- `report-worker`: generates per-tenant reports.
- `migration-job`: manages schema and RLS via an approved pipeline.
- `cloud-operator`: administers database infrastructure resources.
- User `u1`: `editor` in tenant A, `viewer` in tenant B.

Four test documents exist: `doc-A-1` owned by u1/unlocked, `doc-A-2` owned by someone else/unlocked, `doc-A-3` owned by u1/locked, and `doc-B-1` in tenant B.

Design a database cloud policy satisfying:

1. Write a Cloud IAM control-plane matrix for the 4 principals, covering snapshot/export, firewall, migration, secrets, and audits.
2. Propose least-privilege database roles and GRANTs for API, report worker, and migrations; explain why runtime must not hold `BYPASSRLS` or DDL.
3. Design RLS for `SELECT` by tenant and `UPDATE(title)` by tenant + owner + unlocked; distinguish `USING` and `WITH CHECK`.
4. Write pseudocode for request → authenticate user → membership → PDP → transaction `SET LOCAL` tenant/user → parameterized SQL → commit.
5. Test three negative cases: u1 edits `doc-A-2`, `doc-A-3`, and `doc-B-1`; verify DB stays unchanged. Add a pool test alternating tenant A then B.
6. Simulate u1's `editor` role in A being revoked between PDP and commit; describe how to verify permission freshness per application contract.
7. Simulate a migration creating a new table or overly permissive policy; explain how to detect drift and block deployment.
8. Identify audits collected when a cloud admin creates a backup, when PDP denies a request, and when an update commits.

**Evaluation hint:** a proper design connects **Cloud IAM → database role/GRANT → RLS/column policy → application authorization** without conflating principals. In a shared schema, tenant context must be server-verified, safely scoped in connection pools, and never treat a caller-modifiable GUC as authorization proof.

## 19. Cloud Database Policy Deployment Checklist

Before deploying to production, confirm:

1. **Cloud control plane, DB login, database GRANT/RLS, and application authorization** are clearly separated and individually controlled.
2. Workload identities, secret access, and database users/roles follow least privilege and separate environments.
3. Runtime owns no tables, has no superuser/BYPASSRLS/DDL beyond need; migration accounts are separate.
4. RLS is enabled/tested on target tables, roles, and operations; combined policies do not accidentally widen access.
5. Session/transaction tenant/user context is server-verified and cannot leak across connection pools.
6. Parameterized SQL, tenant-scoped queries, DTO/column allowlists, and real-object permission checks are enforced.
7. Never trust client-asserted roles/tenants, and never substitute hard-to-guess UUIDs for authorization checks.
8. Backups, snapshots, replicas, exports, object storage, and KMS all have proper IAM, scoping, encryption, and audits.
9. Policy/GRANT/IAM changes go through review, migration CI, negative testing, and drift detection.
10. Timeouts, grant revocation, cache/policy freshness, TOCTOU, and audit failures follow business fail-closed rules.
11. Control-plane, database activity, authorization decision, and commit outcome audits exist with protected log data.
12. Integration tests run under the **actual runtime database role**, covering cross-tenant, owner, lock, pool reuse, bypass, and field-edit permissions.
13. Incident response runbooks cover revoking principals, rotating credentials, checking backups/exports, and re-verifying permissions post-incident.

**Core takeaway:** A database cloud policy is not a single `GRANT` statement or standalone IAM role. It is a clearly bounded policy chain from infrastructure administration down to individual rows. A system is secure when **every layer grants only necessary capabilities, tenants and resources are server-verified, secondary paths are guarded, and any missing authorization facts never turn into Permit**.
