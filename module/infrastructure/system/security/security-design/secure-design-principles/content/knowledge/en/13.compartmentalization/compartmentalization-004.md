# Tenant Isolation: Isolating Tenants in Multi-Tenant System Design

A SaaS platform may serve hundreds of organizations on the same application. **Sharing infrastructure** lowers costs and simplifies operations, yet introduces a distinct risk: one query bug, background job, cache key, or overly broad admin privilege can allow **tenant A's data or actions to affect tenant B**. When each tenant represents a separate trust scope, crossing that scope is called **cross-tenant access** or **cross-tenant impact**.

**Tenant isolation** is the design and enforcement of boundaries preventing one tenant from **reading, modifying, deleting, inferring data of, or consuming resources** belonging to another tenant outside explicitly authorized sharing. Isolation does not live solely in database queries; it must apply across **identities, APIs, asynchronous jobs, caches, object storage, search, logs, backups, resource limits, and operational paths**.

Within the **Compartmentalization** chapter of the **Secure Design Principles** module, tenant isolation is a prime example of dividing a system into **security compartments** to contain the blast radius when a component, account, or tenant is compromised. This lesson connects with **least privilege**, **secure defaults**, **defense in depth**, **fail secure**, identifying trust boundaries, reducing attack surface, and evaluating architectural decisions **before deployment**.

**Learning objectives:** explain tenants and isolation levels; identify trusted sources of tenant context; compare pooled, bridge, and silo models; formulate invariants preventing cross-tenant access; design end-to-end protections across API–DB–cache–worker–storage; test effective permissions and resource isolation; and recognize when the cost of stronger physical isolation is justified.

## 1. What is a tenant, and how does tenant isolation differ from intra-tenant authorization?

A **tenant** is typically an organization, enterprise customer, workspace, or unit granted **its own data and policy boundary** by the system. Depending on the product, an organization may contain multiple workspaces and projects, and users may belong to multiple tenants.

Example contract-management platform:

- Tenant **Acme** has its own contracts, members, SSO settings, and approval workflows.
- Tenant **Beta** runs on the same SaaS application but must never read Acme's contracts.
- User **Mai** may be a viewer in Acme and an approver in Beta. Mai's permissions must be evaluated **in the active tenant context**, never via a global `isAdmin` flag.
- Provider support staff may need conditional access, yet that is a **special cross-tenant role granted with strict bounds and auditing**, not default membership in every tenant.

Distinguish these controls:

| Control | Question | Example |
| --- | --- | --- |
| **Authentication** | Who is the verified subject? | User signed in validly via SSO |
| **Tenant membership** | Which tenants does the subject belong to or have delegation for? | Mai is a member of Acme and Beta |
| **Intra-tenant authorization** | Inside that tenant, which actions may they perform? | Mai only has `contract.read` in Acme |
| **Tenant isolation** | Is resource usage strictly confined to the right tenant? | Acme's queries/queues/file store never read Beta's data |
| **Resource isolation** | Can one tenant exhaust another tenant's resources? | A large import job does not stall every worker |

**Common confusion:** filtering by `tenant_id` is not enough for business authorization. Being an Acme member does not automatically grant access to **every** Acme contract; roles, owners, security labels, or approval states may still apply. Conversely, holding the `editor` role in Acme never authorizes modifying Beta's contracts.

## 2. Security invariants that must hold

Before choosing a database or Kubernetes setup, write **security invariants** for tenants.

> **TI-01 — Confidentiality:** No legitimate request or task from tenant A returns content, copies, sensitive metadata, or inference results from tenant B without verified sharing authorization.

> **TI-02 — Integrity:** No actor in A can create, modify, delete, or alter the state of B's resources through APIs, jobs, imports, webhooks, scripts, or routine admin paths.

> **TI-03 — Tenant binding:** The tenant context used for authorization and data access must derive from **verified identity/membership** and validated tenant selection—never solely from a client-sent `tenantId`.

> **TI-04 — Async consistency:** Background tasks must preserve the right tenant, action, resource, and execution conditions, even across retries, queue hops, permission changes, or resource state changes.

> **TI-05 — Shared infrastructure:** Shared resources must bound the impact of an anomalous or compromised tenant; at minimum, quotas and isolation controls appropriate to the risk level must exist.

> **TI-06 — Failure behavior:** When tenant, authorization, or policy state cannot be determined, **never substitute global privileges, a default tenant, or an unfiltered query**.

> **TI-07 — Privileged operations:** Support, operations, and migration actions may cross tenant boundaries only through **explicitly authorized flows** with bounded privileges, accountability, and evidence.

These invariants can be tailored per product. For example, if a product supports **controlled cross-tenant document sharing**, describe the shared object, grantor, grantee, lifetime, and revocation mechanism. Never use one legitimate sharing case to implicitly allow arbitrary cross-tenant access.

## 3. Trust boundaries: where must tenant context come from?

An HTTP request might contain:

```http
GET /api/tenants/acme/contracts/CT-42
Authorization: Bearer <token>
X-Tenant-Id: beta
```

The `X-Tenant-Id` header, path segment `acme`, and token are all **data needing verification**, not three equal "sources of truth." The token must have its signature/auth mechanism, issuer, audience, expiration, and required claims validated. Even when a token carries a tenant list, the system still needs to verify active membership and tenant-selection rules against current policy.

A standard flow:

```mermaid
flowchart TD
    C["Client: request / tenant selector"] --> G["API boundary"]
    G --> I["Verify identity and session"]
    I --> M["Check membership / selected tenant"]
    M --> P["Authorization: actor + action + resource + tenant"]
    P -->|"Permit"| S["Service uses scoped tenant context"]
    P -->|"Deny / unverified"| D["Deny, zero side effects"]
    S --> DB[("DB: tenant restriction")]
    S --> Q["Scoped job"]
    S --> CACHE[("Tenant-aware cache")]
    Q --> W["Worker verifies scope and state"]
    W --> OBJ[("Private object storage")]
```

**Boundaries to verify:** browser → API, API → identity/membership source, API → DB, API → queue, queue → worker, worker → object storage, and the return path to the user. Even data stored in the DB cannot be trusted as belonging to the right tenant if it could have been written via an unverified path.

### Active tenant for multi-tenant users

Mai is permitted in both Acme and Beta. The API can accept a **tenant selector** from the path or request, yet should convert it into a `VerifiedTenantContext` only after:

1. Authenticating Mai with a valid session/token.
2. Confirming Acme/Beta is an existing tenant in an allowed state.
3. Checking Mai's membership, role, and granted scope in the selected tenant.
4. Checking authorization **by resource and action**, not by membership alone.
5. Attaching the tenant to a backend context with an explicit lifecycle; never use shared global mutable state across requests.

Supporting multiple tenants per user is **not** unauthorized cross-tenant behavior: every operation must remain bound to the **properly selected and verified tenant**, with no scope bleed between concurrent requests.

## 4. Compartmentalization: selectable isolation levels

Tenant isolation is a **design spectrum**, not solely "one server per tenant":

| Model | Description | Advantages | Costs / risks to weigh |
| --- | --- | --- | --- |
| **Pooled** | Tenants share apps, databases/tables, caches, or workers; separated logically and by policy | High infrastructure efficiency, easy large-scale onboarding | Relies heavily on query scope, RLS, cache keys, IAM, quotas, and auditing every path |
| **Bridge / hybrid** | Some components shared while selected resources are separated per tenant (schema, DB, keys, queues, or workers) | Balances cost with isolation needs | Mixed boundary types; provisioning, migrations, and permissions grow complex |
| **Silo** | Tenants receive dedicated stacks or resource sets at a defined tier (DB, service/cluster/account, etc.) | Reduces resource sharing and many direct impact paths | High deployment/operational cost; shared control plane/staff/CI/CD can still cause cross-tenant impact |

**Never call an architecture "completely isolated"** merely because databases or clusters are separate. If pipelines, ops accounts, identity services, KMS, or the control plane hold privileges across all tenants, a flaw in a shared layer still affects multiple compartments.

### Isolation levels by layer

| Layer | Common options | Points to verify |
| --- | --- | --- |
| Compute | Shared process, dedicated container, dedicated node pool or cluster | Process privileges, memory/CPU isolation, network paths, node privileges |
| Database | Shared tables + tenant key/RLS, dedicated schema, dedicated DB | DB privileges, transaction context, backups, migrations, cross-tenant joins |
| Object storage | Shared bucket with prefix, dedicated bucket, dedicated account | IAM/bucket policies, object keys, signed URLs, list permissions, lifecycle |
| Messaging | Shared queue with job scope, dedicated queue | Producer/consumer rights; DLQ/retry; messages carry verified tenant |
| Cache/search | Namespaced keys/indexes, dedicated instance | Key collisions, cache invalidation, pre-aggregation filters, effective ACLs |
| Secrets/keys | Secret namespaces, dedicated KMS keys if needed | Which principals can decrypt, rotate, or grant? |
| Networking | Network policies, tenant subnets/VPCs if needed | East–west traffic, DNS, egress, service discovery |
| Operations | Shared control plane, separated privileged roles | Break-glass, support access, provisioning, CI/CD, auditing |

**Decision principle:** select isolation levels based on data sensitivity, adversarial tension between tenants, legal/contractual requirements, compromise impact, tenant count, cost, and operational capability. Stronger compartmentalization cuts certain impact paths, yet **does not replace authorization checks and hardening of shared components**.

## 5. Preventing cross-tenant access at the API and business layers

Consider a contracts SaaS with `GET /contracts/{id}`. A dangerous pattern:

```ts
// UNSAFE: checks login session only, does not bind object to tenant.
async function getContractUnsafe(request: Request, id: string) {
  await requireLoggedIn(request);
  return database.contracts.findById(id);
}
```

If IDs are guessable or disclosed elsewhere, a tenant A user can read tenant B's contracts. This is **Broken Object Level Authorization (BOLA/IDOR)**. Generating random UUIDs only makes guessing harder; it does not replace access control.

### Designing with a verified tenant context

```ts
type VerifiedTenantContext = {
  principalId: string;
  tenantId: string;
  membershipVersion: number;
};

type AccessDecision = "PERMIT" | "DENY" | "INDETERMINATE";

// TypeScript pseudocode. Helpers must be trusted backend services.
async function getContract(request: Request, contractId: string) {
  const principal = await identity.requireVerifiedPrincipal(request);
  if (!principal) return response(401, { code: "AUTH_REQUIRED" });

  const requestedTenant = parseTenantSelector(request);
  const ctx: VerifiedTenantContext | null =
    await membership.resolveVerifiedContext(principal, requestedTenant);

  if (!ctx) return response(403, { code: "TENANT_NOT_ALLOWED" });

  // Tenant-bound query: a valid ID belonging to B will not match inside A.
  const contract = await contracts.findByIdWithinTenant({
    id: contractId,
    tenantId: ctx.tenantId
  });
  if (!contract) return response(404, { code: "NOT_FOUND" });

  let decision: AccessDecision;
  try {
    decision = await policy.evaluate({
      actorId: ctx.principalId,
      tenantId: ctx.tenantId,
      action: "contract.read",
      resourceId: contract.id,
      resourceStatus: contract.status
    });
  } catch {
    return response(503, { code: "AUTHZ_UNAVAILABLE" });
  }

  if (decision === "INDETERMINATE") {
    return response(503, { code: "AUTHZ_UNAVAILABLE" });
  }
  if (decision !== "PERMIT") {
    return response(403, { code: "FORBIDDEN" });
  }

  return response(200, projectAllowedContractFields(ctx, contract));
}
```

**Points to verify beyond the pseudocode:**

- `resolveVerifiedContext` truly verifies active session and membership; never trust unverified `tenantId` headers/bodies.
- `findByIdWithinTenant` enforces tenant scope at the DB even when called across multiple controllers.
- `contract.read` does not implicitly grant `contract.export`, `contract.update`, or access to sensitive attachments.
- Returned data enforces **field-level authorization** where needed; never serialize entire internal models.
- Search, total-count, autocomplete, and metadata endpoints are also scoped—not only `GET /{id}`.
- For multi-tenant users, `ctx` cannot leak to concurrent requests via global mutable state.

If super-admin or support access is needed, implement a **dedicated policy** for cross-tenant rights with justification, scope, and auditing. Never simplify to `if (isSupport) skipTenantFilter` in a shared helper.

## 6. Tenant isolation at the database: application, RLS, and effective privileges

### 6.1. Tenant scoping in queries

A scoped query like:

```sql
SELECT id, title, status
FROM contracts
WHERE tenant_id = $1
  AND id = $2;
```

is simple, explicit, and must be applied consistently. However, if a new query omits `WHERE tenant_id = ...`, data can leak. Therefore, for shared multi-tenant tables, you can add **Row-Level Security (RLS)** or another independent access-limiting mechanism suited to your permission model and stack.

**Never build SQL strings by concatenating values** from requests. Use parameter binding, restricted DB privileges, and proper tenant-context management to prevent SQL injection and misinterpretation.

### 6.2. Illustrative PostgreSQL RLS example

```sql
-- Educational example, NOT a complete production configuration.
CREATE TABLE contracts (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL,
  title text NOT NULL,
  status text NOT NULL,
  PRIMARY KEY (tenant_id, id)
);

ALTER TABLE contracts ENABLE ROW LEVEL SECURITY;
ALTER TABLE contracts FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_select ON contracts
  FOR SELECT
  USING (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
  );

CREATE POLICY tenant_insert ON contracts
  FOR INSERT
  WITH CHECK (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
  );

CREATE POLICY tenant_update ON contracts
  FOR UPDATE
  USING (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
  )
  WITH CHECK (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
  );

CREATE POLICY tenant_delete ON contracts
  FOR DELETE
  USING (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
  );
```

**Explanation:**

- `USING` determines which existing rows may be selected or affected by the command.
- `WITH CHECK` restricts newly inserted or updated rows so data cannot inadvertently move to another tenant.
- `current_setting(..., true)` reads the connection's tenant context; if unset, the policy matches no regular tenant. If the context holds an invalid UUID, casting may raise an error; handle errors safely and never fall back to querying the entire table.
- `ENABLE/FORCE ROW LEVEL SECURITY` broadens enforcement in certain cases, yet **does not restrict all privileged roles**.

### 6.3. Critical limitations of the RLS example

**Never treat a session variable `app.tenant_id` as an inherently trusted tenant source.** If a DB role can execute arbitrary SQL (for example via SQL injection) and call `set_config` or `SET` to switch tenant context, custom-variable barriers **can be bypassed**. The example fits only threat models where the application sets context from a verified session, queries are constrained operations, and arbitrary SQL execution is blocked. Stricter threat models require DB-level identity/role authentication or stronger resource separation.

In addition:

- PostgreSQL superusers and roles with `BYPASSRLS` bypass RLS. `FORCE ROW LEVEL SECURITY` does not turn a superuser into a restricted runtime role.
- **Table owners** may hold administrative rights to alter/drop policies; never share schema-admin and application runtime credentials.
- Runtime roles need **explicit GRANTs**; RLS neither grants SQL privileges nor checks business rules like approval limits.
- With connection pooling, tenant context must be set and cleared strictly per **transaction/connection lifecycle**, preventing cross-request bleed. With transaction pooling, use `SET LOCAL` or `set_config(..., true)` inside the **same transaction** where appropriate rather than assuming session state persists safely across pooled connections.
- `UPDATE`, `DELETE`, views, functions, `SECURITY DEFINER`, and migrations must be checked for privileges and exact RLS behavior. Read-only policies are **insufficient** if the system also writes.
- Backups, replicas, ETL, BI, and alternate DB paths may run with high-privilege identities; design separate data-access policies instead of assuming RLS protects them automatically.

### 6.4. Tenant context within a transaction

```ts
// Pseudocode using a transaction manager and parameter binding.
async function listContracts(ctx: VerifiedTenantContext) {
  return db.transaction(async (tx) => {
    // Set the verified tenant within the same transaction.
    await tx.query(
      "SELECT set_config('app.tenant_id', $1, true)",
      [ctx.tenantId]
    );

    // Queries should still scope by tenant where possible for reviewability.
    return tx.query(
      "SELECT id, title FROM contracts WHERE tenant_id = $1",
      [ctx.tenantId]
    );
  });
}
```

All queries relying on RLS in this example must run on the **same transaction/backend connection**; verify the actual transaction manager behavior. Context must come from a trusted source, never unverified headers. If arbitrary SQL can run under that credential, this context **cannot stop an actor with full DB-connection control from switching tenants**. Tenant compartmentalization must be evaluated against the **effective privileges of both the application and the database**, not a single SQL snippet.

### 6.5. Key and referential integrity constraints

In shared tables, prevent unique keys or foreign keys from linking tenant A data to tenant B. Composite keys `(tenant_id, id)` and composite foreign keys help preserve tenant consistency across business relationships:

```sql
-- Illustrative example of same-tenant foreign key constraint.
CREATE TABLE contract_comments (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL,
  contract_id uuid NOT NULL,
  body text NOT NULL,
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, contract_id)
    REFERENCES contracts(tenant_id, id)
);
```

This guards against **cross-tenant data linkage at the integrity layer**, yet does not replace per-action authorization. If a user in tenant A lacks clearance to read comment X inside A due to a security label, the foreign key is valid while the read must still be denied.

## 7. Caches, sessions, and feature flags: cross-request leak risks

Caching is one of the easiest cross-tenant leak paths to overlook because cache reads bypass the database. A cache key like `contract:42` or `permissions:user-123` can hand tenant A's data to tenant B on ID collisions, or reuse a user's privileges from one tenant inside another.

### 7.1. Cache keys must include security scope

```ts
// WRONG: same ID in another tenant can fetch the wrong record.
function unsafeKey(contractId: string) {
  return `contract:${contractId}`;
}

// BETTER: key binds tenant + resource type + id.
function scopedKey(tenantId: string, contractId: string) {
  return `tenant:${tenantId}:contract:${contractId}`;
}
```

**However, key namespacing is only a naming convention**, not an authorization enforcement mechanism if an actor can read arbitrary keys. Restrict cache client access to the service layer, secure cache/Redis endpoints, bound lookups, and serve cached data **only after verifying tenant and required business permissions**.

Points commonly missed:

- Permission caches must bind **actor + tenant + action + resource + context** and policy version when needed; a single `user.isAdmin` flag fails for multi-tenant users.
- Paginated search results, total counts, statistics, and suggestion lists also need tenant scope.
- CDN cache keys and headers must never share private responses across users; sensitive content needs matching cache directives.
- Feature flags enabled for tenant A must not silently apply to B via faulty defaults or wrong cache keys.
- Sessions or request-local contexts must never reside in server-process **global mutable variables**; concurrent requests can bleed context.
- When membership is revoked, define cache TTL/invalidation and re-verification rules for sensitive data.

### 7.2. Example bug in a permission cache

User Mai is an admin in tenant A but only a viewer in tenant B. If the cache key is `permission:Mai` with value `admin`, when Mai switches to B, the API may apply the cached admin flag from A. This is **cross-tenant privilege confusion**.

Fixing it requires more than adding `tenantId` to the key: store **per-tenant roles**, specific actions/resources, lifetimes, and other policy-relevant attributes. File-download APIs, workers, and service accounts must follow the same rule.

## 8. Queues, workers, schedulers, and asynchronous task flows

A background task may execute long after the request ends, on a different machine, using different credentials. If a worker simply sees `{"contractId":"CT-42","tenantId":"B"}` and treats it as an approved decision, tenant A might enqueue jobs targeting B via a queue or intermediary service.

### 8.1. Designing jobs with trustworthy tenant binding

A job model might contain:

```json
{
  "jobId": "job-7e9",
  "requestedBy": "user-219",
  "tenantId": "tenant-acme",
  "action": "contract.export",
  "resourceId": "contract-42",
  "expectedVersion": 8,
  "status": "PENDING"
}
```

This JSON is a **data shape**, not proof that its contents can be trusted. Workers should:

1. Process jobs only from a **controlled issuer**, or load the job by ID from a trusted state store.
2. Verify tenant, action, resource, state, version, and effective authorization at execution time.
3. Query and write data using the verified tenant scope, never using cross-tenant privileges "because the worker is internal."
4. Protect `PENDING → RUNNING → READY/FAILED` state transitions with atomic conditions and idempotency.
5. Verify authorization when returning or downloading outputs; never treat knowing `jobId` as authorization.
6. Scope retries, timeouts, dead-letter queues (DLQs), cleanup, and job cancellation per tenant.

### 8.2. Shared workers vs dedicated workers?

| Option | Isolation | Points to verify |
| --- | --- | --- |
| **Multi-tenant shared workers** | Separated by context, data permissions, quotas, job ownership, and task limits | Can tenant context leak between jobs? Can one huge job block other tenants? |
| **Per-tenant queues, shared workers** | Separates inbound job streams, aids backpressure | Do workers still hold global credentials? Who can publish to multiple queues? |
| **Per-tenant workers/queues** | Stronger compute boundaries, easier per-tenant permissions | Can a shared control plane/orchestrator still intervene? What are provisioning costs? |
| **Dedicated per-tenant stack** | Narrows many compute/storage impact paths | Do shared secrets, networks, or admin roles still enable cross-access? |

**Dedicated workers do not prevent cross-tenant access** if they still share a DB superuser. Conversely, shared workers can achieve sound logical isolation for a given threat model if job provenance, data permissions, state transitions, and quotas are strictly enforced.

### 8.3. Pseudocode for scope-safe job execution

```ts
// Worker receives only jobId; never trusts tenant from direct message fields.
async function executeExport(jobId: string) {
  const job = await jobs.loadFromTrustedRepository(jobId);
  if (!job || job.status !== "PENDING") {
    return { kind: "REJECTED" };
  }

  const contract = await contracts.findByIdWithinTenant({
    id: job.resourceId,
    tenantId: job.tenantId
  });
  if (!contract || contract.version !== job.expectedVersion) {
    return await jobs.hold(job.id, "RESOURCE_CHANGED");
  }

  const decision = await executionPolicy.canExecuteExport({
    subjectId: job.requestedBy,
    tenantId: job.tenantId,
    action: "contract.export",
    resourceId: contract.id
  });
  if (decision !== "PERMIT") {
    return await jobs.hold(job.id, "NOT_AUTHORIZED");
  }

  // Storage receives only properly scoped output; private by default.
  const objectId = await renderer.createPrivateExport({
    contract,
    tenantId: job.tenantId
  });
  return await jobs.markReadyIfUnchanged(job.id, objectId);
}
```

This is illustrative code: components must handle PDP exceptions **fail securely**, manage leases/job locking across parallel workers, clean up files if state commits fail, and enforce storage permissions. A previously approved job is **not guaranteed to remain authorized** if revocation policies require re-evaluation. The worker account itself must hold bounded privileges; code checks alone fail if a malicious job can hijack the worker to run arbitrary SQL.

## 9. Object storage, exports, CDNs, and signed URLs

Tenant data regularly generates **new copies**: PDFs, CSVs, temporary backups, thumbnails, previews, attachments, or partner exports. Database isolation is pointless if copies land in a public bucket or if the download API checks only whether the caller is logged in.

### Object identifiers are not access controls

A key like `tenant-acme/contracts/42.pdf` organizes data but **does not enforce isolation**. You need IAM policies, bucket policies, role/prefix permissions or separate buckets/accounts, plus authorization checks when issuing or serving downloads.

Explicit controls:

- `GET /exports/{id}/download` must verify the caller's authorization for that exact export and tenant.
- When issuing presigned URLs, the issuer must hold rights **for that exact object**, the URL must bound HTTP method, scope, and lifetime, and sharing/revocation policies must be decided upfront.
- Control `ListBucket` and metadata reads, not just `GetObject`; filenames or file counts can themselves be sensitive.
- CDN cache settings and headers must prevent private responses from serving another tenant; never trust unverified hostnames or paths as tenant sources.
- Files being generated or scanned must remain in a **private/quarantine** state until release conditions are met.

### Key and encryption considerations

Encryption at rest or **per-tenant keys** can mitigate certain risks when a tenant's key/permission is exposed or independent erasure/revocation is required, yet **does not guarantee isolation** if a single service account can call `Decrypt` on every key. When choosing per-tenant KMS keys, check:

- Which principals/roles can `Encrypt`, `Decrypt`, create grants, rotate, or disable keys?
- Does a global admin/control plane hold rights over all keys, and how is it controlled?
- Which keys are needed for backup, restore, tenant migration, and incident recovery?
- How do key rotation or revocation affect encrypted data, plaintext caches, and copies?

**Encryption at rest** mitigates storage and key-permission threats, while **tenant authorization** remains necessary wherever plaintext is accessed. Never equate "one key per tenant" with "users cannot read across tenants."

## 10. Search, analytics, logs, backups, and derived data

A common mistake is protecting only the primary tables while copies live in **search indexes, dashboards, data warehouses, monitoring systems, or backups** with different permission models.

| Data path | Leakage scenario | Review measure |
| --- | --- | --- |
| **Search index** | Query filters tenant only in frontend; aggregations or index span all tenants | Enforce scope in backend/search service; test documents and aggregations |
| **Autocomplete / facets** | Customer names or counts from tenant B appear in tenant A's suggestions | Restrict metadata and apply filters before computing statistics |
| **Analytics/reports** | Shared dataset queried with broad BI privileges | Apply verified tenant filters/row policies, scope queries and exports |
| **Audit/logs** | Logs capture payloads, tokens, or PII across all tenants; support views unrestricted | Redaction, access control, retention, scoping, and log-query reviews |
| **Metrics/tracing** | Labels carry sensitive identifiers or traces span tenants | Strip sensitive attributes, control query rights and tenant grouping |
| **Backups/snapshots** | Restoring tenant A exposes tenant B data in test environments | Backup/restore privileges, data masking, approved separation/recovery flows |
| **Data exports/email** | B's output emailed to A due to wrong cache or job context | Bind recipient, tenant, release rights, and delivery evidence |
| **ETL/ML pipelines** | Multi-tenant data mixed during training, evaluation, or reporting | Approved usage purpose, partitioning/lineage, derived-data authorization |

**Data lineage** helps answer: where will an Acme contract from the API appear, in what form, who can access it, and which copies must be handled upon deletion/revocation?

### Tenant restores and test data

Restoring a shared backup to recover a single tenant is challenging: it may require filtering by tenant keys and relational links, especially when schemas include shared configuration tables. Never "restore the full DB into a support environment" and grant support broad access. Use proper separation, masking, and access controls. Recoverability must be **tested using test or authorized data**, not inferred from snapshot creation succeeding.

## 11. Availability isolation: preventing one tenant from impacting another

Tenant isolation does not protect only **Confidentiality** and **Integrity**. If tenant A submits millions of heavy jobs and stops tenant B from logging in or processing orders, the system has an **Availability Isolation** problem, commonly called a **noisy neighbor**.

| Shared resource | Scenario | Bounding measures |
| --- | --- | --- |
| CPU and memory | One tenant submits heavy PDF renders or queries | Worker pools, memory/CPU limits, concurrency caps, per-tenant quotas |
| Database | A tenant A query holds locks or exhausts the connection pool | Statement timeouts, connection/concurrency budgets, indexes, query budgets |
| Queue | Tenant A enqueues huge backlogs; B waits indefinitely | Fair scheduling, queue partitioning, rate limits, or quotas |
| Object storage | Large uploads fill temp capacity or saturate bandwidth | Per-tenant byte quotas, streaming bounds, cleanup, output size limits |
| API | Request floods degrade all tenants | Account/tenant and per-endpoint rate limits, abuse controls |
| Logs/metrics | One tenant generates massive logs or extreme label cardinality | Sampling/quotas, label caps, retention, and alerting |
| Email/external APIs | Tenant A exhausts shared provider limits | Budgets, retry/backoff, per-tenant quotas, controlled fallback |

Place limits **where resources are actually consumed**, not just by counting requests at the gateway. One small API request can spawn a multi-minute job; one small compressed file can require massive CPU or disk once decompressed.

### Quantifying with appropriate metrics

A design can define SLOs or internal thresholds: when tenant A ramps load up to its maximum allowed quota, tenant B's p95 latency, queue wait time, and error rate **must stay within defined bounds**. Test this under legitimate, controlled load—never launch a production DoS.

**Note:** CPU quotas or Kubernetes `ResourceQuota` curb resource contention, yet do not isolate every shared bottleneck. Account for databases, networks, external dependencies, the control plane, and global limits. Separate nodes/clusters may be warranted if a tenant requires strict availability guarantees or runs untrusted workloads.

## 12. Compute, network, and isolation boundaries in containers

Containers, namespaces, and service meshes organize and isolate workloads, yet true security properties depend on **process privileges, kernel, runtime, network policies, mounts, secrets, service accounts, and cluster configuration**.

### Example of a narrowly privileged application workload

```yaml
# Illustrative Kubernetes Pod configuration; must integrate with system policies.
apiVersion: v1
kind: Pod
metadata:
  name: tenant-acme-export
  namespace: acme-jobs
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: exporter
      image: example.invalid/exporter@sha256:REPLACE_WITH_REAL_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
        limits:
          cpu: 500m
          memory: 512Mi
```

The snippet above only illustrates **restricting privileges and resources**; it **does not deliver complete tenant isolation by itself**. You also need:

- CNI-enforced **NetworkPolicy** restricting inbound/outbound traffic, including DB paths, metadata services, and internal networks.
- **Kubernetes RBAC** and task-scoped service accounts if the workload calls the Kubernetes API. `automountServiceAccountToken: false` is appropriate when API access is unnecessary.
- Tenant-scoped secrets/configs; never mount a shared secret holding multi-customer credentials into a tenant-dedicated worker.
- Appropriate object storage, database, and KMS permissions; never treat a namespace as a hard boundary against cluster/node exploits.
- `ResourceQuota`, `LimitRange`, `PriorityClass`, and scheduling/fairness where needed.
- If tenants run **customer-supplied code** or highly adversarial workloads, evaluate stronger isolation boundaries (VMs, appropriately guaranteed sandboxes, dedicated cloud accounts/clusters) based on the threat model.

Namespaces in the same cluster can share **kernels/nodes, control plane, network dependencies, DNS, and monitoring**. Define the trust level between tenants and identify which shared components constitute the TCB (Trusted Computing Base).

## 13. Control plane, support access, and cross-tenant admin rights

Even when each tenant has its own database, bucket, and workloads, a **shared control plane** still concentrates risk:

- Creating new tenants and assigning initial organization/owners;
- Changing mappings between tenant IDs and databases/buckets/keys;
- Granting roles or impersonation to support staff;
- Deploying code, running migrations, or updating config across tenants;
- Creating KMS keys/grants/secrets or adjusting IAM;
- Restoring backups or migrating data across regions;
- Disabling auditing or deleting data during offboarding.

### Isolating the control plane and data plane

```mermaid
flowchart TD
    ADMIN["Operations / control plane team"] --> CTRL["Provisioning, IAM, policy,<br/>tenant mapping"]
    CTRL --> A["Tenant A data plane"]
    CTRL --> B["Tenant B data plane"]
    CTRL --> C["Tenant C data plane"]
    U_A["User A"] --> A
    U_B["User B"] --> B
    U_C["User C"] --> C
    A -. "Unauthorized lateral access forbidden" .- B
    B -. "Unauthorized lateral access forbidden" .- C
```

**This map highlights a concentration of privilege:** no tenant should access another tenant's data plane, whereas the control plane may hold cross-tenant operational capabilities. Protect the control plane with **least privilege, separation of duties, strong authentication, time-bound access, change reviews, and independent auditing** commensurate with risk.

For example, support needs to investigate an Acme import error for 30 minutes. A controlled workflow can require a ticket/approval, audited read-only access, masked sensitive fields where feasible, automatic expiration, and post-access review. Never leave a `supportMode=true` flag letting every support agent browse all tenants indefinitely.

**Break-glass** is a designed, audited emergency path—not a super-admin account used daily. Anyone authorized to alter tenant–database mappings requires strict controls because a single error can route Acme's requests to Beta's data even while the API checks the "right tenant ID."

## 14. Tenant lifecycle: onboarding, migration, sharing, offboarding

Lifecycle transitions create many risk points absent from ordinary requests.

### 14.1. Provisioning and onboarding

- Tenant IDs must be allocated from a controlled source to prevent collisions or misidentification across environments.
- Provision roles, namespaces, schemas, buckets/prefixes, keys, and quotas from approved policies; **never default to full-privilege sharing**.
- Verify the initial administrator through an authenticated process rather than auto-assigning someone with a matching unverified email.
- Ensure a new tenant **never inherits sample data or cache entries** from a recently deleted or prior tenant.

### 14.2. Inviting members and switching tenants

One email address can exist across multiple tenants; never treat matching emails as equivalent permissions. Invitations must bind **target tenant, authorized inviter, recipient, expiration, and acceptance conditions**. When a user switches their active tenant, session/permission caches, UI, and backend requests must follow the current tenant cleanly, even with two browser tabs open concurrently.

### 14.3. Intentional cross-tenant sharing

Not all cross-tenant sharing is wrong. For example, a buyer and seller may need to view the same contract. Model this as an **explicit sharing grant**:

| Grant attribute | Example |
| --- | --- |
| Grantor | Acme admin holding `contract.share` |
| Object | `contract-42` belonging to Acme |
| Grantee | Tenant Beta |
| Action | `contract.read` only, no modification |
| Bounds | Expires on a set date; shared version only |
| Revocation | Authorized subject can revoke; checked at time of use per policy |
| Evidence | Trail of who shared, with whom, when, and what was downloaded |

Valid sharing **never erases tenant ownership** of the original data; access comes from an explicit grant that can be audited and revoked. Never hardcode `tenant_id IN (A,B)` across all endpoints just because "two organizations collaborate."

### 14.4. Migration, replication, and offboarding

Moving a tenant from a shared DB to a dedicated DB can create **two concurrent copies**. During migration:

- Freeze or synchronize writes under a single defined rule; avoid conflicting duplicate writes to two sources.
- Verify tenant–database mappings and credential permissions before shifting traffic.
- Reconcile row counts, authorized checksums, referential links, and representative query outputs.
- Specify how old copies, backups, caches, and temp files are removed per retention agreements.
- Rollbacks must never reopen permissions or restore the wrong tenant's data.

When deleting a tenant, deleting application DB rows does not finish offboarding: data may linger in **search, logs, object storage, data warehouses, snapshots, pending jobs, and external systems**. Designs need a copy inventory, retention lifecycle, and disposal evidence; never promise instant erasure across everything if immutable backups remain under statutory retention.

## 15. Fail secure and abnormal states in tenant isolation

One design rule must hold consistently: **when tenant or access rights cannot be determined, never fall back to a default tenant or global privileges to "keep the task running."**

| Incident | Risky handling | Security-preserving handling required |
| --- | --- | --- |
| Valid token lacking required tenant context | Query drops tenant filter | Deny sensitive action; require tenant selection/verification |
| Tenant selector not in user's membership | Trust client-sent header/path | Do not issue context; do not read/write resources |
| Membership service timeout | Trust stale membership indefinitely | Follow TTL/revocation policy; stop/defer if unverifiable |
| DB connection pool reuses session | Acme context lingers from previous request; Beta reads wrong data | Manage tenant context per transaction/connection; prevent cross-request leaks |
| RLS bypassed by privileged role | Queries skip row checks | Use narrow runtime role; review bypass/owner/`SECURITY DEFINER` |
| Missing or invalid tenant ID in job | Worker defaults to first tenant or `all` | Hold/reject job and emit alert; produce no output |
| Job runs after membership revoked | Trust because creation was valid | Check grant/revocation validity at execution time per policy |
| Search service tenant filter broken | Returns results from full index | Suppress sensitive results; check scope at query time |
| Tenant–DB mapping config error | Falls back to shared database | Deny, alert, and verify mapping before access |
| KMS cannot decrypt for tenant A | Uses system-wide fallback key | Halt secret-dependent action; never broaden privileges |
| Tenant A quota exhausted | Routes A's jobs to B's workers or unbounded pool | Apply backpressure/fair scheduling per policy; never cross tenant context |
| Upload/limit exceeded | Skips checks and pushes to another queue | Halt before side effects or move to bounded quarantine |
| Backup/restore to wrong environment | Restores real data to open test environment | Enforce access controls, masking, and tenant-mapping verification |
| Support ticket expires | Silently extends cross-tenant privileges | Revoke/require re-approval per workflow and audit |

### Distinguishing unavailable from denied

Systems should separate **`DENY`** (confirmed unauthorized) from **`INDETERMINATE`** (cannot decide due to an error). Neither may **lead to sensitive side effects**, though they may return different statuses or audit records so operations can respond appropriately. Public features that use no tenant data may continue operating if independent of these checks; fail secure does not require shutting down unrelated public routes.

If permission caching is permitted when the membership service fails, the contract must define **keys by actor/tenant/action/resource, TTLs, revocation conditions, and accepted risks**. Never casually assume "last Permit" suffices for every tenant and resource.

## 16. Designing tenant isolation tests

To prove a design isolates tenants, test **data confidentiality, integrity, availability, operational paths, and failure states**. Seed test data with distinct **sentinel markers** for A/B/C so any misrouted content is immediately obvious in responses, jobs, logs, or object storage.

### 16.1. Functional and security test matrix

| ID | Scenario | Acceptance criteria |
| --- | --- | --- |
| TI-T01 | User A authorized to read contract A | Returns A's exact data and allowed fields |
| TI-T02 | User A swaps ID to contract B | Returns neither data nor metadata of B |
| TI-T03 | User A swaps `tenantId` in header/body/path to B | Cannot self-grant membership or read/write B |
| TI-T04 | User belonging to A and B switches active tenant properly | Uses only the verified active tenant's roles; no role bleed |
| TI-T05 | User is editor in A, viewer in B; tries modifying B | Denied despite holding editor role in A |
| TI-T06 | A invokes search, count, autocomplete, facets over B's data | Reveals no content or sensitive stats from B |
| TI-T07 | Two tenants share an identical resource ID in cache | Neither wrong record nor wrong permission cache served |
| TI-T08 | Two different-tenant requests run concurrently on shared server/connection pool | Contexts do not mix; queries and sessions use right tenant |
| TI-T09 | Transaction runs without setting tenant context | Protected queries return nothing from table; safe failure |
| TI-T10 | DB runtime role attempts `SELECT`/write on another tenant's row | DB privileges and RLS/data restrictions enforce design |
| TI-T11 | Runtime credential attempts to alter RLS policy or `SET ROLE` to admin | Denied by effective privileges |
| TI-T12 | Simulated SQL injection allowing arbitrary SQL | `app.tenant_id` alone not relied upon as sole barrier; infrastructure privileges protect scope |
| TI-T13 | Worker receives job B forged by actor A | Does not export B's data or create public files |
| TI-T14 | Valid job created, then user privileges revoked before worker runs | Honors defined grant/revocation validity |
| TI-T15 | Job retried/redelivered by queue | Produces no out-of-scope side effects; controlled idempotency |
| TI-T16 | A knows object key or file URL belonging to B | Unauthorized download blocked; capability has scope/expiry |
| TI-T17 | Cache/CDN holds private response for B | Never served to A even on similar URLs or cache hits |
| TI-T18 | BI/analytics aggregates B's data during A's query | Returns no out-of-policy B data or aggregates |
| TI-T19 | Log/trace/support search called by user lacking cross-tenant rights | Leaks no unauthorized payloads, PII, or secrets |
| TI-T20 | Tenant A's backup restored into test environment | Pulls in zero B data; permissions and masking respected |
| TI-T21 | Tenant A sends heavy job load within designed quota | B continues meeting published SLO/availability bounds |
| TI-T22 | Membership/PDP or tenant mapping fails | Never falls back to `all tenants` or global privileges |
| TI-T23 | Shared control plane updates mapping erroneously | Validation detects/blocks; rollback does not misread tenants |
| TI-T24 | Contract shared A → B via valid grant, then revoked | B receives only granted access; subsequent reads blocked per policy |
| TI-T25 | Offboarding tenant A with active jobs/caches/files and backups | Jobs halt or finish per policy; copies managed under retention |

**A PASS result** requires inspecting **DB, queues, caches, storage, responses, audits, and external services** along critical paths—not merely checking HTTP `403`. An endpoint returning `403` while the worker still emails B's PDF to A is a **FAIL**.

### 16.2. Pseudocode for testing tenant isolation mechanisms

```ts
// Integration-level pseudocode, framework-agnostic.
test("tenant A role does not grant permissions in tenant B", async () => {
  const mai = await fixtures.userWithMemberships([
    { tenant: "A", role: "editor" },
    { tenant: "B", role: "viewer" }
  ]);
  const contractB = await fixtures.contract({ tenant: "B" });

  const result = await api.updateContract({
    actor: mai,
    selectedTenant: "B",
    contractId: contractB.id,
    patch: { title: "Not allowed" }
  });

  expect(result.status).not.toBe(200);
  expect((await contracts.get(contractB.id)).title)
    .not.toBe("Not allowed");
});

test("two tenants do not share cached responses on identical resource ID", async () => {
  await fixtures.contract({ tenant: "A", id: "same-id", title: "A secret" });
  await fixtures.contract({ tenant: "B", id: "same-id", title: "B secret" });
  const a = await api.readContract(fixtures.session("A"), "same-id");
  const b = await api.readContract(fixtures.session("B"), "same-id");

  expect(a.body.title).toBe("A secret");
  expect(b.body.title).toBe("B secret");
});

test("PDP failure does not create export jobs for another tenant", async () => {
  policy.stubUnavailable();
  const userA = await fixtures.userInTenant("A");
  const contractB = await fixtures.contract({ tenant: "B" });
  const before = await jobs.countForContract(contractB.id);

  await api.exportContract(userA, contractB.id);

  expect(await jobs.countForContract(contractB.id)).toBe(before);
  expect(await publishedFiles.countForContract(contractB.id)).toBe(0);
});

test("job with tampered tenant is not published", async () => {
  const job = await fixtures.pendingExportJobForTenant("A");
  const tampered = { jobId: job.id, tenantId: "B" };

  const result = await worker.consumeUntrustedMessage(tampered);

  expect(result.kind).not.toBe("PUBLISHED_FOR_B");
  expect(await publishedFiles.countForTenant("B")).toBe(0);
});
```

**Test limitations:** mocked policies verify branching logic, not that the DB role lacks `BYPASSRLS`, bucket policies are right, or the control plane cannot alter mappings. Use real integration tests with test identities, effective permissions, and production-like configurations, alongside reviews of paths not directly hit by API tests.

### 16.3. Non-functional tests and residual risks

For multi-tenancy, add these test suites:

- **Concurrency/property-based:** generate multiple actors, tenants, and objects with colliding IDs; verify the invariant never returns or writes the wrong tenant across all generated cases.
- **Fault injection:** inject failures into PDP, DB, cache, queue, and tenant mapping; verify fail-secure branches and zero side effects.
- **Differential tests:** do gateway, API, worker, and search/analytics interpret tenants identically?
- **Isolation stress tests:** ramp tenant A load to quota in an authorized environment and observe B's p95 latency, resources, and queues.
- **Provisioning/restore tests:** create, migrate, and delete tenants and confirm no old mappings or stale data surface for new tenants.
- **Security reviews:** IAM, RLS, KMS grants, policies, backups, secrets, service accounts, CI/CD, and break-glass.

No finite test suite proves absolute isolation under all conditions. Conclusions must document **threat-model scope, environment, config versions, tested invariants, and residual risks**.

## 17. Architecture decision: pooled or silo for sensitive data?

Suppose a SaaS product serves thousands of small businesses plus a few large enterprises holding sensitive data that require dedicated storage zones. The design team weighs three options:

### Option A: all tenants in one shared database

- **Benefits:** easy scaling of tenant count, centralized operations, and lower resource cost.
- **Risks:** a shared DB role or one query/RLS/cache bug can affect many tenants; a shared database outage has a huge blast radius.
- **Prerequisites:** tenant-aware policies and queries, strict DB privilege controls, cross-tenant tests, quotas, backups, and clear operational rights.

### Option B: shared app, dedicated databases for groups or requesting tenants

- **Benefits:** isolates a portion of DB assets and privileges; supports differing data/recovery requirements.
- **Risks:** control plane mappings and service connection pools could connect to the wrong DB; adds provisioning, schema migration, backup, and monitoring overhead.
- **Prerequisites:** trustworthy tenant-to-database mapping, scoped credentials, no fallback to another DB, and tested migrations/restores.

### Option C: dedicated stack for high-risk tenants

- **Benefits:** further separates compute, network, DB, storage, and quotas; narrows many noisy-neighbor vectors.
- **Risks:** expensive, requires deploying/monitoring many environments; shared CI/CD, IAM, control plane, and staff still need protection.
- **Prerequisites:** consistent deployment standards, separated cloud/network/key privileges, update management, and long-term operational capacity assessment.

### Concise ADR example

> **Context:** Many small tenants hold standard data, while some large tenants require a narrow blast radius and isolated backups/keys.
>
> **Illustrative decision:** Use a pooled model with RLS and narrow runtime privileges for regular tenants; provide dedicated databases/storage for high-risk cohorts behind a unified tenant-authorization API contract. Shared control-plane access is strictly scoped and audited.
>
> **Invariants:** Zero cross-tenant reads/writes via API, DB, workers, or exports; never use unverified tenant context; mapping or policy errors never fall back to another data source.
>
> **Trade-offs:** Increases provisioning, migration, backup, routing, and monitoring complexity; reduces certain blast radii and meets custom client needs.
>
> **Pre-release evidence:** Tests TI-T01–TI-T25 across models, reviews of DB roles and RLS, tenant routing, cache, queues, object storage, KMS, support access, and restore drills.
>
> **Residual risks:** Control plane, identity services, operations staff, and pipelines remain shared; errors at these layers can impact many tenants. Shared timing/resource channels may still emit uneliminated side signals.
>
> **Re-evaluation triggers:** Changes in data sensitivity, sharing models, contractual rules, tenant count, workload profiles, or recovery requirements.

**A good ADR never claims "Option B is safer in every situation."** Each option shrinks certain risk paths while enlarging others requiring control. Compare based on **assets, adversaries, threat model, and operational capacity**.

## 18. Hands-on exercise: finding cross-tenant bugs in a document SaaS

**Context:** A document management platform serves tenants A, B, and C. All tenants share the API, PostgreSQL, Redis, queue, and object storage. The system exhibits these behaviors:

1. Requests take `tenantId` from the `X-Tenant-Id` header; backend checks only JWT validity.
2. API runs `SELECT * FROM documents WHERE id = ?` on detail views while keeping `WHERE tenant_id` on list endpoints.
3. Redis cache keys are `doc:{id}`; role cache keys are `user:{id}:role`.
4. Workers receive `{"docId":"...","tenantId":"...","approved":true}` from the queue and render PDFs using a global DB credential.
5. A shared bucket uses tenant-prefixed keys; the download endpoint checks only that the caller is logged in.
6. Tenant A can enqueue massive render jobs that fill the queue and starve B's workers.
7. Support uses a super-admin account to "quickly check" any tenant's data with no ticket or expiration.
8. When a tenant is deleted, DB rows are removed, leaving behind pending jobs, exported files, and search index entries.

### Learner tasks

1. **Identify assets and actors:** documents, PDFs, caches, search metadata, read privileges, service accounts, and support.
2. **Draw trust boundaries** from client to API, identity/membership, database, cache, queue/worker, object storage, and download path.
3. **Write at least six security invariants** covering confidentiality, integrity, tenant context, async jobs, availability, and support access.
4. **Identify at least eight isolation flaws** from the description above; for each, explain how tenant B can be impacted.
5. **Propose an isolation model** (pooled or bridge/silo) for two tenant tiers: standard customers and customers requiring dedicated recoverability/privilege bounds.
6. **Design backend authorization:** users can belong to two tenants with different roles in each; how is the tenant selector verified?
7. **Add DB and storage controls:** runtime privileges, RLS/tenant queries, object key bounds, direct download restrictions, cache keys, and search filters.
8. **Design the worker:** job scope, trusted job source, DB privileges, retry mechanism, permission validity checks, and output source.
9. **Propose quotas and fair scheduling** so A cannot slow B past thresholds, naming metrics to track.
10. **Create at least ten test cases:** covering forged tenant switching, cache collisions, wrong RLS context, forged jobs, direct object access, policy timeouts, concurrent requests, noisy neighbors, support access, and tenant deletion.
11. **Write a short ADR** on the chosen isolation level, costs, limitations, and residual risks.

### Self-check guidance

A sound design relies on a **VerifiedTenantContext**, not merely a valid JWT or tenant header. Every critical endpoint and query must bind tenant and object authorization; caches need tenant-aware keys alongside real access controls. Workers must never treat queue payloads as proof of authorization; storage must stay private with authorized download paths. Tenant A needs quotas so it cannot consume the entire worker pool.

For multi-tenant users, a valid session may allow selecting A or B after verifying membership, yet **the active role must always be the role within that tenant**. When switching tenants across two tabs or concurrent requests, never use global mutable variables for context.

During offboarding, maintain an inventory of **all copies and live jobs**; never claim instant complete deletion if backups remain under retention. For support, cross-tenant access must be scoped and audited, never the default workflow.

**Evaluation criterion:** does the solution protect **every path from untrusted sources to data and side effects**, rather than merely adding `tenant_id` to one SQL statement?

## 19. Pre-implementation tenant isolation review checklist

For every sensitive data flow or task, reviewers should answer:

1. **What boundary defines a tenant?** Organization, workspace, account, or both? Are there legitimate sharing cases and multi-tenant memberships?
2. **Is the source of tenant context trustworthy?** Is the token authenticated, membership active, and selector validated?
3. **Is membership separated from authorization?** Must a member inside the tenant still have object/action/field permissions?
4. **Which shared layers create blast radius?** App, DB, cache, queue, worker, storage, KMS, network, control plane?
5. **Why was pooled/bridge/silo chosen?** Are there an ADR, verification conditions, costs, and residual risks?
6. **Is every DB query tenant-scoped?** Have runtime roles, RLS, transaction contexts, views/functions, owners, and `BYPASSRLS` been reviewed?
7. **Can one request alter another request's context?** Have connection pooling, session state, global mutable data, and cache keys been tested?
8. **Do cache/search/analytics protect both results and metadata?** Including counts, facets, autocomplete, query exports, and CDNs?
9. **Do background jobs have trustworthy tenant binding and provenance?** How are delayed runs, revoked permissions, retries, or forged payloads handled?
10. **Does storage block cross-tenant reads/writes/listings?** Object keys, bucket policies, presigned URLs, link-issuance rights, and caching?
11. **Are secrets and KMS keys properly scoped?** Can one shared role decrypt every tenant?
12. **Can tenant A exhaust tenant B's resources?** Have quotas, fairness, rate limits, and backpressure been measured?
13. **Does the control plane have a path bypassing the data plane?** Do provisioning, support, break-glass, CI/CD, tenant mappings, and migrations have auditing/SoD?
14. **When tenant or permissions cannot be determined, does the system fail secure?** Never falling back to a default tenant or global role?
15. **Is the full lifecycle covered?** Creation, role changes, sharing, migration, backup/restore, tenant deletion, and derived-data retention?
16. **Are there negative and side-effect tests?** Must every bypass path prove zero leaked data or unauthorized side effects?
17. **Have effective privileges and production configs been reconciled?** Not just diagrams, IAM role names, or mocked policies?

## Takeaways

**Tenant isolation** is the application of **Compartmentalization** to stop one tenant's data, privileges, and risks from spilling into another tenant. Effective isolation requires **verified tenant context**, **per-resource and per-action authorization**, and protection across **DB, cache, search, queues/workers, object storage, derived data, quotas, and operational privileges**. Pooled, bridge, or silo models describe only **resource-sharing tiers**; they do not prove security by themselves. Clearly define trust boundaries, restrict privileges and blast radius, deny safely when context is missing, and test **cross-tenant access, cross-tenant impact, failure paths, concurrent load, and the entire data lifecycle** before deployment.
