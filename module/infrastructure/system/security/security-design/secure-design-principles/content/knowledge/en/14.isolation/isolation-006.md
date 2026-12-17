# Cross-Tenant Isolation: Designing Isolation Boundaries in Multi-Tenant Systems

In a SaaS service, two customers may share the same application, database, Kubernetes cluster, or storage platform. This sharing brings operational efficiency yet raises a critical security question: **if tenant A sends an invalid request, runs an overly heavy job, or is compromised, are tenant B's data and operations still protected?**

**Cross-tenant isolation** is the set of boundaries and enforcement mechanisms ensuring that one tenant **cannot access, modify, disproportionately impact, or exercise privileges belonging to another tenant** outside explicitly authorized sharing cases. Isolation must be enforced at the components that actually process data and resources, rather than merely being described by a `tenantId` field in JSON.

Within the **Isolation** chapter of the **Secure Design Principles** module, this lesson focuses on the **actual quality of isolation boundaries**: identity, policy enforcement points, processes, networks, databases, queues, file stores, shared resources, and operational paths. It is also how we apply **least privilege, secure defaults, defense in depth, fail secure**, attack surface reduction, and **pre-deployment** architecture reviews.

**After this lesson, learners can:** describe isolation levels and threat assumptions; distinguish logical isolation from resource isolation; design trusted tenant-context flows; identify components capable of cross-tenant reads; test boundaries using mis-authorized calls, dependency failures, and uneven load; and document trade-offs between shared and dedicated infrastructure.

## 1. What Are Tenants and Isolation Boundaries?

A **tenant** is typically an organization, enterprise account, or workspace for which the product commits to managing data, users, and policies within a dedicated scope. A tenant does not necessarily correspond to one database, one container, or one cloud account. One user may belong to multiple tenants, and one tenant may contain multiple groups with different permissions.

An **isolation boundary** is where the system prevents two zones with different trust levels or access rights from improperly affecting each other. Boundaries can be enforced with multiple technologies:

| Boundary | Example Mechanisms | Expected Protection Scope |
| --- | --- | --- |
| **Identity and privilege** | Session authentication, membership, per-object RBAC/ABAC | Users of A cannot act on B's resources merely by changing IDs |
| **Data** | Scoped queries, RLS, separate schemas/databases | Queries or tasks of A do not retrieve rows belonging to B |
| **Process/compute** | Dedicated workers, container sandboxes, VMs, or node pools | Bugs or malware in A's workload struggle to affect B's environment |
| **Network** | Firewalls, NetworkPolicies, workload identities, and mTLS | Workload A cannot directly call unauthorized services/metadata of B |
| **Storage and keys** | IAM/bucket policies, separate prefixes/buckets, KMS grants | A cannot read B's objects or decrypt B's data |
| **Performance** | CPU/RAM quotas, fair queues, rate limits, and connection budgets | A cannot monopolize shared resources to deny service to B |
| **Operations** | Scoped roles, control-plane protections, approvals, and audits | Support, CI/CD, and backups do not become paths bypassing all boundaries |

Distinguish **isolation** from **authorization**. Authorization answers who may do what on which resource. Isolation builds **enforced boundaries** so those decisions still hold across data layers, infrastructure layers, and failure states. A SQL statement with `WHERE tenant_id = A` may be one protection layer, yet it cannot stop a globally privileged DB account, colliding cache keys, or a public bucket.

### Properties to Protect

- **Confidentiality:** no leakage of B's contents, sensitive metadata, statistics, or data copies to A.
- **Integrity:** A cannot create, modify, delete, or alter the state of B's jobs/resources.
- **Availability:** workload A does not push B beyond designed disruption thresholds via CPU, I/O, queues, or shared dependencies.
- **Administrative isolation:** administrative privileges, secrets, and support tools do not leave cross-tenant privileges open indefinitely and unchecked.

Not every system demands full physical isolation. You must publish **specific assurance levels**, the assets and actors the model protects against, and the resources intentionally shared.

## 2. Threat Model Determines the Required Level of Isolation

No single approach protects every multi-tenant system. Distinguish the assumptions:

| Actor / Incident | Assumed Capability | Design Question |
| --- | --- | --- |
| Tenant A user with valid session | Modifies IDs, bodies, routes, API versions, and exceeds privileges | Do the API and DB scope the tenant from a trusted source? |
| Tenant A controls payloads/jobs | Submits files, webhooks, imports, or heavy queries | Do parsers, workers, and queues bound privileges and resources? |
| Tenant A's workload is compromised | Can exercise whatever permissions the compromised process/container holds | Do credentials, network, secrets, DB, and filesystem still block B? |
| Shared application code bug | Missing filter, cache mix-up, cross-request race | Is there an independent data-restriction layer or regression tests? |
| Operator or pipeline abused | Exercises provisioning, restore, log-reading, or migration privileges | How powerful is the control plane and how is it controlled? |
| Shared resources overloaded | One tenant creates heavy jobs, DB locks, or API floods | Do quotas, fairness, and dependency limits preserve B's SLO? |

**Example:** For a SaaS accepting only standard API requests, multiple tenants sharing processes and a DB with strict authorization can be reasonable. If the product lets customers **execute arbitrary code**, separating data namespaces inside one process is usually insufficient; evaluate sandboxes, VMs, dedicated cloud accounts or clusters, and workload breakout paths.

**Limits of promises:** "one namespace per tenant," "one schema per tenant," and "one container per tenant" are **infrastructure layout details**, not standalone proof that tenants cannot affect one another. Reviewers must inspect effective privileges and everything still shared.

## 3. Write Security Invariants Before Picking Technologies

A solid design starts with **security invariants** that can be proven or refuted by tests:

> **IS-01 — Scoped reads:** No request, search, export, or job belonging to tenant A may return tenant B's data without verified cross-tenant sharing permission.

> **IS-02 — Scoped writes:** Every resource-mutating action must bind tenant and object/action privileges; client-asserted data cannot elevate privileges.

> **IS-03 — End-to-end scope:** From request to DB, cache, queue, worker, and storage, the tenant identifier must be derived or verified from a trusted source and never mixed across tasks.

> **IS-04 — Fail securely:** Missing tenant context, membership, policy, routing config, or decryption keys must never fall back to a broad-privilege default tenant or full-table queries.

> **IS-05 — Damage containment:** Compromising A's workload does not grant DB, object storage, secret, or network privileges equivalent to B's workload.

> **IS-06 — Availability:** Tenant A scaling load up to its permitted quota must not push B beyond defined service-degradation thresholds without throttling or alerting.

> **IS-07 — Operational paths:** Cross-tenant read/write privileges for operators, backups, or control plane are exceptions with owners, expiration, restrictions, and appropriate audit trails.

> **IS-08 — Intentional sharing:** If A shares data with B, that permission must bind object, recipient, action, and revocation capability; never open the entire tenant.

The phrase "never affects" must be understood **within the defined threat model and asset scope**, since multiple tenants may still share availability of a network, cloud region, or identity provider. Rather than promising "100% independence," state **the specific faults and limits the architecture commits to handling**.

## 4. Identify Trust Boundaries and Trusted Tenant Context

Suppose a user belonging to both tenants A and B selects their active tenant. The system may take `tenantId` from a path or header as **tenant selection intent**, yet never as proof of authorization. Decisions must rely on **verified principal, active membership, and resource-level policy**.

```mermaid
flowchart TD
    U["Client: untrusted request and tenant selector"] --> API["API gateway / request entry"]
    API --> ID["Verify identity, session, token"]
    ID --> MEMBERSHIP["Verify membership of selected tenant"]
    MEMBERSHIP --> AUTHZ["Policy: actor + tenant + action + resource"]
    AUTHZ -->|"Permit"| CTX["Verified tenant context of request"]
    AUTHZ -->|"Deny / error"| REJECT["Deny, zero side effects"]
    CTX --> SERVICE["Service uses explicit scope"]
    SERVICE --> DB[("Data boundary: tenant role / RLS")]
    SERVICE --> CACHE[("Scoped cache")]
    SERVICE --> JOB["Job with verified scope"]
    JOB --> WORKER["Worker verifies job and execution privileges"]
    WORKER --> STORAGE[("Private object storage")]
```

Core boundaries include **client → identity**, **tenant selector → verified membership**, **API → persistence**, **API → queue → worker**, and **storage → downloader**. For each boundary, specify:

1. **Source of tenant context:** where it comes from and whether it is verified.
2. **Unit of authorization:** tenant, object, action, or an authorized dataset.
3. **Enforcement point:** which component actually denies out-of-scope operations.
4. **Failure state:** what happens if context is missing or policy is unavailable.
5. **Side effects:** who has permission to enqueue jobs, send emails, export files, or modify DB.

In particular, **never store active tenant in a mutable server global variable**. Two concurrent requests can overwrite each other's tenant if the process reuses unisolated state. With shared connection pools or workers, tenant scope must track the lifecycle of a **request, transaction, or job**, never "the most recent user."

### Comparing Paths With and Without Tenant Binding

| Flow | Error-Prone Approach | More Verifiable Approach |
| --- | --- | --- |
| Document read API | `findById(id)` after checking token | `findWithinTenant(id, verifiedTenant)` and per-object policy |
| Data export | Client sends `tenantId`, worker trusts `approved=true` | API issues scoped job; worker verifies source and authorization |
| Redis cache | Key `doc:{id}` or `admin:{userId}` | Key/value bound to tenant, role, resource, and policy version |
| DB transaction | Runs `SET tenant` on shared session then returns to pool | Context from trusted backend, transaction-bound and auto-reset |
| File download | Knowing object key is sufficient | Private IAM + download permission check or scoped/time-bounded capability |
| Search | Filtering only in the browser | Query/search tier restricts tenant before returning data and counts |

## 5. Isolation Models: Pooled, Bridge, Silo, and Real Boundaries

Three common models are chosen based on **cost, tenant density, data classification, performance needs, and consequences of a single tenant compromise**:

| Model | Example Layout | Advantages | Weaknesses Requiring Design |
| --- | --- | --- | --- |
| **Pooled** | Shared app cluster, shared DB tables and workers, separated by tenant context | Cost-effective, fast onboarding, centralized operations | Scope bugs, cache keys, broad DB rights, or noisy neighbors can affect many tenants |
| **Bridge/hybrid** | Shared API/control plane; dedicated databases or queues per tenant/tier | Separates critical data and resources while keeping app sharing benefits | Tenant → resource mapping, connection rights, and migrations grow complex |
| **Silo/dedicated** | Dedicated DB, compute, storage, or account/cluster per tenant | Can reduce many cross-tenant impacts and satisfy strict requirements | High cost; shared CI/CD, identity, control plane, and ops remain concentration points |

Each model has multiple deployment degrees. For instance, a "dedicated DB" might still share one DB server/cluster; a "dedicated worker" might share one IAM account; a "dedicated tenant namespace" might still run on shared nodes sharing a kernel. **List what is genuinely separated and what remains shared**, rather than relying solely on pooled/silo labels.

### Choosing by Data and Workload

- **Standard record-management APIs:** pooled with strict scope checks, RLS or proper DB privileges, safe caches/queues, and negative tests can satisfy the threat model.
- **Highly sensitive documents or dedicated-key requirements:** consider dedicated DBs or buckets/accounts, scoped KMS keys, and separate backup/restore processes.
- **Customer-supplied code:** workloads may be adversarial; consider sandbox/VM/host isolation, reduced kernel/network/secret rights, and separate accounts/clusters when needed.
- **Tenants with massive data tasks:** dedicated queues/worker pools or budgets may be needed to mitigate noisy neighbors.

**Explicit trade-off:** stronger isolation lowers certain blast radii yet raises provisioning, patching, policy change, monitoring, data migration, and recovery costs. A "dedicate everything" approach is not automatically better if operations teams cannot safely manage thousands of divergent configurations.

## 6. Enforcement at the API and Database

Suppose a document access API:

```ts
// Unsafe design: client-supplied ID goes straight to DB.
async function unsafeReadDoc(request: Request, id: string) {
  await identity.requireLogin(request);
  return db.docs.findById(id);
}
```

A tenant A user knowing a tenant B document's ID can retrieve data if the query lacks object/tenant bounds. Random IDs or unpublished routes **do not replace authorization**.

### 6.1. Building Verified Context and Enforcing Per Resource

```ts
type TenantContext = {
  subjectId: string;
  tenantId: string;
  membershipVersion: string;
};
type PolicyDecision = "PERMIT" | "DENY" | "INDETERMINATE";

// TypeScript pseudocode; functions require real implementation and framework testing.
async function readDocument(request: Request, id: string) {
  const principal = await identity.verifySession(request);
  if (!principal) return response(401, { code: "AUTH_REQUIRED" });

  // Tenant selector is input only; membership must be verified independently.
  const selectedTenant = getTenantSelector(request);
  const context: TenantContext | null =
    await memberships.resolveAuthorizedTenant(principal, selectedTenant);
  if (!context) return response(403, { code: "TENANT_FORBIDDEN" });

  const document = await documents.findByTenantAndId({
    tenantId: context.tenantId,
    id
  });
  if (!document) return response(404, { code: "NOT_FOUND" });

  let decision: PolicyDecision;
  try {
    decision = await policy.evaluate({
      subject: context.subjectId,
      tenantId: context.tenantId,
      action: "document.read",
      resource: document.id
    });
  } catch {
    return response(503, { code: "POLICY_UNAVAILABLE" });
  }
  if (decision === "INDETERMINATE") {
    return response(503, { code: "POLICY_UNAVAILABLE" });
  }
  if (decision !== "PERMIT") {
    return response(403, { code: "FORBIDDEN" });
  }

  return response(200, projectAuthorizedFields(context, document));
}
```

Clear layers to review: verified identity, membership for selected tenant, scoped query, object/action policy, and output projection. However, **pseudocode does not prove** export/search/worker endpoints carry the same checks or that the DB runtime cannot read cross-tenant on its own. Inspect effective privileges and secondary paths.

### 6.2. Protecting Data in SQL

```sql
-- Parameters $1, $2 supplied by backend, never concatenated from client.
SELECT id, title, classification
FROM documents
WHERE tenant_id = $1
  AND id = $2;
```

Scoped queries must apply to every read, write, and search statement. In pooled models, defense can be reinforced with **Row-Level Security (RLS)** or a scope-enforcing data-access layer. However, **RLS has value only when DB privileges and tenant context are properly protected**.

Conceptual example in PostgreSQL:

```sql
-- Illustrative example, not a complete production configuration.
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

CREATE POLICY documents_tenant_select ON documents
  FOR SELECT
  USING (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
  );
```

**Conditions and limitations:**

1. `app.tenant_id` must be set by the **backend from a trusted context** within the same transaction/connection in a controlled way. If a DB role can execute arbitrary SQL, it can overwrite a custom setting; in that case the setting is not a reliable barrier against that role.
2. Superusers and roles with `BYPASSRLS` bypass RLS; `FORCE ROW LEVEL SECURITY` does not restrict them. Table owners and privileged functions/views also require review.
3. Runtime roles receive only necessary `GRANT`s; migration/admin tasks use separate identities outside normal request paths.
4. Matching policies are needed for **INSERT, UPDATE, DELETE**, including `WITH CHECK` to forbid writing rows belonging to other tenants. A `SELECT` policy alone does not protect the full data lifecycle.
5. With connection pools, bind context to the exact **transaction and backend connection** so request B never reuses A's context. Under transaction pooling, never assume session state persists across transactions.
6. SQL injection or arbitrary SQL execution under strong privileges breaks many assumptions; parameterized queries, narrow DB roles, credential segmentation, and effective-privilege reviews add layers.

Never claim RLS provides "absolute tenant isolation" if an application role can freely set the tenant variable and read any row. Under high threat models, consider dedicated databases/accounts or data-layer tenant authentication independent of a setting alterable by an untrusted principal.

### 6.3. Co-Tenant Foreign Keys Prevent Wrong Links

When data shares tables, foreign keys can bind the tenant across both parent and child records:

```sql
CREATE TABLE documents (
  tenant_id uuid NOT NULL,
  document_id uuid NOT NULL,
  title text NOT NULL,
  PRIMARY KEY (tenant_id, document_id)
);

CREATE TABLE document_comments (
  tenant_id uuid NOT NULL,
  comment_id uuid NOT NULL,
  document_id uuid NOT NULL,
  body text NOT NULL,
  PRIMARY KEY (tenant_id, comment_id),
  FOREIGN KEY (tenant_id, document_id)
    REFERENCES documents(tenant_id, document_id)
);
```

This constraint stops A's comment from mistakenly referencing B's document via key pairs, though **it does not control who may create comments**. Business authorization and data constraints must be evaluated independently.

## 7. Processes, Containers, and VMs: Isolating Untrusted Workloads

If tenants only send requests to a shared app, provider-controlled server code represents one trust tier. If tenants can **upload plugins, run notebooks, evaluate complex templates, or execute scripts**, boundaries must also withstand potentially malicious tenant workloads.

### 7.1. Execution Separation Levels

| Option | Primary Boundary | Remaining Risk |
| --- | --- | --- |
| Functions/threads in same process | Language logic and data authorization | Memory, global state, credentials, and shared process privileges |
| Separate processes on same host | Address space and OS permissions when properly configured | Kernel, filesystem mounts, host rights, and shared resources |
| Separate containers | Namespaces/cgroups, filesystem, and network controls if applied | Shared kernel/node, escape potential, wrong service accounts and mounts |
| Strong sandbox or VM | Virtualization boundary and stronger kernel/host separation | Hypervisor, shared infrastructure, admin rights, backend services |
| Dedicated cloud account/cluster | More resources and roles separated | Shared control plane, identity, CI/CD, and ops teams can still impact |

None of the terms in this table automatically proves adequate security. **A container is a strong boundary only when configured and operated per an appropriate threat model**, not because the Pod name carries a tenant ID.

### 7.2. Controls Needed for Per-Tenant Workers

- Run **non-root**, drop Linux capabilities, forbid privilege escalation where possible, and apply seccomp/AppArmor/SELinux per platform.
- Never mount Docker/container runtime sockets, sensitive `hostPath`s, other tenants' secrets, or shared admin keys.
- Grant service accounts/roles strictly sufficient to call required APIs/DB/storage; never auto-grant cluster permissions.
- Restrict egress and DB connectivity; never let job A call B's private network services directly.
- Limit CPU, RAM, temp storage, process count, time, and concurrency.
- Manage images, base runtimes, and parser libraries; patch and test paths taking untrusted input.
- Clean or wipe temp data between jobs; avoid reusing workspaces without isolation measures.

**Kernel/host privileges and cloud privileges** typically belong to the shared TCB. For highly adversarial tenants, consider stronger isolation than merely creating namespaces inside a shared cluster.

## 8. Network Isolation: Stop Workload A from Calling Admin Paths or B's Services

Data isolation must not rely on "service B is obscure." If workload A can directly call B's DB, metadata service, control plane, or API, an attacker can probe authentication or configuration flaws at that layer.

### 8.1. Controls to Combine

| Mechanism | What It Protects | What It Does Not Protect Alone |
| --- | --- | --- |
| Network segmentation / firewalls | Restricts sources able to connect to services/resources | Valid clients can still send unauthorized actions |
| Kubernetes NetworkPolicy | Selects allowed ingress/egress by namespace/pod/IP | Does not check object-level authorization; requires CNI support |
| Workload mTLS | Mutual authentication and transport protection when properly deployed | An authenticated workload does not automatically get permission for every action |
| Workload identity/IAM | Binds service to granted identity/role | Wildcard permissions in the role still leave isolation weak |
| Egress policy | Restricts outbound Internet, internal endpoints, and metadata services | Must review DNS, proxies, and alternate access paths |

A good model lets tenant A's worker call only the required **DB endpoint, queue, object storage, or service API** with a valid identity, rather than automatically seeing every service in the cluster.

### 8.2. Example Default-Deny Kubernetes NetworkPolicy

```yaml
# Illustrates blocking ingress/egress for Pods in the current namespace.
# Requires a NetworkPolicy-enforcing CNI and explicit allow rules for valid traffic.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-for-namespace
  namespace: acme-jobs
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

This policy isolates traffic of selected Pods **according to Kubernetes NetworkPolicy semantics**, when enforced by underlying infrastructure. To let workloads function, add policies for allowed **DNS, backend DB, control APIs, or observability**. Allow rules must avoid opening `0.0.0.0/0` or arbitrary namespaces merely to work around connection errors unless genuinely needed and risk-assessed.

**Review points:** traffic to host, node, metadata services, or special paths may behave differently across runtimes/CNIs/clouds; test with real traffic rather than inferring from successful YAML application. NetworkPolicy also does not prevent an overly broad IAM role from reading storage directly over an allowed network path.

### 8.3. Do Not Confuse Service Identity with End-User Identity

Service B may authenticate service A via mTLS, yet if A serves multiple tenants, B still needs to know **which end user and tenant** the request represents, plus permitted actions/resources. Never treat A's shared workload certificate as authority to access all of B's resources.

When using **delegation or authorization tokens**, bind subject, audience, scope, expiration, and issuer path. Never forward `admin` roles or `tenantId` in unsigned headers and treat them as authentication results.

## 9. Off-DB Data Plane: Caches, Queues, Object Storage, and Search

### 9.1. Caches Must Isolate Content and Permissions

A Redis key like `doc:42` can collide between two tenants; a permission cache `admin:user-21` could apply tenant A's admin rights to a session in B.

```ts
// Unsafe if two tenants' IDs can collide:
const unsafeKey = (id: string) => `document:${id}`;

// Prevents collision once tenant context is verified:
const dataKey = (tenant: string, id: string) =>
  `tenant:${tenant}:document:${id}`;

// Permission caches also need actor, action, resource, conditions, and appropriate TTL.
const permissionKey = (
  tenant: string, actor: string, action: string, resource: string
) => `perm:${tenant}:${actor}:${action}:${resource}`;
```

**Key naming is not an ACL**: Redis or cache services still need restrictions on which components can read/modify keys. Cached permission decisions must handle revocation and role changes; if policy depends on resource state, keys/TTLs must reflect that or re-evaluate decisions.

### 9.2. Shared Queues and Workers

Queues are dangerous boundaries because **a message arriving from a system does not automatically become a trusted security decision**. If producer A can publish job `tenant=B`, a worker running as DB superuser could inadvertently process B's data.

Design requirements should mandate:

1. API creates jobs after verifying membership, action, and resource; never trust `approved=true` from clients.
2. Jobs are stored in a trusted store with **tenant, principal, resource, action, version, state, and idempotency key**.
3. Queues pass `jobId` or tightly verified payloads; workers retrieve trusted scope prior to execution.
4. Producer/consumer permissions are restricted; tenant A cannot add/modify B's jobs or view sensitive dead-letter queues.
5. Workers evaluate permissions at **execution time** per effective policies rather than treating Permits as permanent.
6. Retries never mix tenant contexts, double-publish files, or run A's job with B's credentials.

```mermaid
sequenceDiagram
    actor U as User A
    participant API as API
    participant Q as Queue
    participant W as Worker
    participant D as Data/Storage
    U->>API: Create export job in tenant A
    API->>API: Verify membership, permission, resource A
    API->>Q: Enqueue scoped jobId persisted in trusted store
    Q->>W: JobId
    W->>W: Fetch trusted job, check scope, state, permissions
    alt Valid
        W->>D: Read and store results within scope A
    else Unverified
        W-->>Q: Hold/reject; no published output
    end
```

**Dedicated per-tenant workers** reduce state and resource mixing, yet remain insufficient if they hold credentials able to read the entire DB. **Shared workers** are not inherently insecure: a low-privilege, stateless-between-jobs model with proper quotas and scopes can fit the threat model.

### 9.3. Object Storage and File Download Paths

An object key `tenant-A/report-42.pdf` organizes data but is not an authorization mechanism. Require **bucket policies/IAM**, prefix/object permissions or separate buckets/accounts, plus a file-download authorization contract.

- **Never make raw files public** or unvalidated outputs public merely because URLs are hard to guess.
- `GET /exports/{jobId}/download` must verify subject, tenant, job, and current permission unless using a properly designed **bearer capability**.
- Signed URLs/capabilities must be issued by an authorized source, scoped by object, method, and expiration; sharing/revocation risks must be accepted and documented.
- Check `ListBucket` rights, metadata, CDN caches, and analytics copies; object listings alone can disclose sensitive data.
- Bound service create/read/write/delete rights; never accidentally give a render job permission to delete the entire bucket.

### 9.4. Search, Analytics, and Derived Data

Tenant isolation also applies to **search indexes, autocomplete, facets, record counts, dashboards, CSVs, emails, logs, and warehouse copies**. Protecting the document-read API accomplishes nothing if search aggregation leaks names or counts from another tenant.

Pay special attention to **filtering at query execution time**, never merely hiding results in the frontend. Total counts computed across all tenants before filtering titles already leak information from B to A.

## 10. Availability Isolation: Defending Against Noisy Neighbors

A tenant does not need to read B's data to disrupt B: it can exhaust CPU, RAM, DB connections, queue capacity, or third-party email quotas. This is **resource and availability isolation**, essential whenever tenants share bottlenecks.

| Shared Resource | Abnormal Scenario | Isolation Measure |
| --- | --- | --- |
| API/gateway | A floods requests, overloading the entire service | Per-tenant/endpoint rate limiting and concurrency |
| DB pool and query executor | A runs expensive queries or holds long locks | Statement timeouts, query budgets, pool limits, transaction discipline |
| Queue | A generates millions of jobs, starving B | Tenant-aware queues, fair scheduling, quotas, and backpressure |
| Worker CPU/RAM | A uploads compressed bombs or massive multi-page renders | Memory/CPU caps, parallel task limits, time and size caps |
| Object storage and disk | A uploads excessively, filling temp storage | Per-tenant storage quotas, cleanup, decoded-output caps |
| Third-party services | A burns shared email/payment/AI quotas | Separate rates/budgets and shared-limit handling |
| Logging/metrics | A triggers huge log volume or high label cardinality | Quotas/sampling, log payload bounds, and retention policies |

### Setting SLOs and Testing Asymmetric Load

Rather than saying "CPU limits exist so tenant B is safe," state measurable thresholds. For instance, in a test environment:

> When tenant A executes the maximum workload allowed by its quota, tenant B's p95 latency, error rate, and job wait time remain within the defined SLO, excluding shared dependencies documented as residual risks.

Measure **indirect impact** as well. One tiny API request from A can launch a job occupying a worker for tens of minutes. API rate limits do not replace quotas on concurrent jobs, CPU, RAM, post-decompression bytes, or processing time.

**Noisy neighbors cannot always be eliminated completely**: tenants may still share regions, DNS, identity providers, or control planes. The goal is bounding risk to business-acceptable levels and knowing when to separate workers/nodes/DBs.

## 11. Shared Control Plane: A Point Able to Breach Multiple Compartments at Once

An architecture with independent **tenant A/B/C data planes** may still share a control plane that provisions databases, issues credentials, routes tenants, deploys code, and restores backups.

```mermaid
flowchart TD
    CTRL["Control plane: provisioning / tenant routing / IAM / CI-CD"] --> DA["Tenant A data plane"]
    CTRL --> DB["Tenant B data plane"]
    CTRL --> DC["Tenant C data plane"]
    UA["User A"] --> DA
    UB["User B"] --> DB
    UC["User C"] --> DC
    DA -. "No unauthorized direct access" .- DB
    DB -. "No unauthorized direct access" .- DC
```

To assess isolation, ask:

- Which roles can **change tenant → DB/bucket/cluster/key mappings**? One mistake here can route A to read B's data.
- Who can run migrations, view backups, edit IAM, or swap service accounts across **multiple tenants**?
- Does CI/CD hold global credentials able to deploy any build without change controls?
- Can support accounts toggle `impersonateTenant` without tickets, expiration, or auditing?
- Can real data be restored into dev environments with overly broad access?

**Corresponding controls:** least privilege, separating operator and pipeline identities, approvals for high-risk changes, short-lived credentials, independent logging, verifying tenant mappings, post-deployment checks, and defined break-glass paths. Never use root or full-privilege cloud admin accounts as the default credential for every worker.

### Break-Glass Does Not Mean "Drop All Boundaries"

During incidents, cross-tenant emergency access may be needed. This path must be **designed as a policy-governed exception**: strong authentication, activation conditions, scope, expiration, notifications, logging, and post-incident review. An arbitrarily toggleable `skipTenantCheck=true` flag is not a trustworthy isolation mechanism.

## 12. Isolation via Secrets and Encryption Keys: Benefits and Limits

Some platforms choose **per-tenant secrets** or **per-tenant KMS keys** to separate decryption scope and support independent data lifecycles. This can be a key defense layer when data has special protection or recovery needs.

However, **one key per tenant** does not prove isolation if a shared service account holds `Decrypt` permission across all keys.

| Decision | Expected Benefit | Items to Review |
| --- | --- | --- |
| Separate secrets for workloads A and B | Limits credential exposure if one secret leaks | Can A's pod/process mount B's secret? |
| Separate KMS key per tenant | Enables per-tenant grants and key policy management | Who can decrypt, create grants, alter key policies, or disable keys? |
| Storage encryption at rest | Protects stored data against certain physical/infrastructure risks | App still holds plaintext after decrypting; still needs per-tenant authz |
| Credential rotation and revocation | Shrinks usefulness window of leaked credentials | Do long-lived workers/jobs, backups, or caches retain old credentials? |
| Shared encrypted storage | Mitigates part of raw storage exposure | A service account able to read ciphertext and all keys can still read every tenant |

Map the **decryption flow**: who issues keys, who decrypts, which process holds plaintext, and which queues/logs/backups it traverses. If one control plane can grant access to every key, that point sits inside the **Trusted Computing Base** and needs dedicated monitoring and controls.

Encryption and authorization answer different questions: encryption protects data storage/transport; tenant isolation must verify **who may request data post-decryption**.

## 13. Tenant Lifecycle and Moments When Boundaries Easily Leak

Isolation is not verified only during steady-state operation. **Onboarding, switching, sharing, migration, and offboarding** are moments when mappings and privileges shift.

### 13.1. Provisioning New Tenants

- Allocate tenant IDs from a trusted source; never reuse retired IDs where data/cache mix-ups can occur.
- Apply roles, namespaces, DBs/schemas, buckets, secrets, and quotas under **secure defaults**, never leaving open rights for operators to fix later.
- Verify the **initial admin** holds legitimate ownership via a trusted workflow, never inferring solely from matching email domains.
- Test creating tenant A then B: zero sample data, sessions, caches, jobs, or leftover files from A appear in B.

### 13.2. Multi-Tenant Users and Intentional Sharing

A user can be admin of A yet only viewer of B. Roles must bind to the **active tenant**, never stored as a session-wide `isAdmin` boolean.

If A shares a document with B, issue an **explicit sharing grant** specifying grantor, object, recipient tenant, action, expiration, and revocation mechanism. A grant may permit reading one specific document without **opening all of A's documents to B**.

### 13.3. Migrating Between Isolation Levels

Moving A from a shared database to a dedicated database may transiently leave **two copies**, two connection strings, and in-flight jobs. Design for:

1. Freezing or synchronizing writes at one point under clear rules; avoid unreconciled dual-writes.
2. Verifying tenant–database routing and credentials before shifting traffic.
3. Reconciling record counts, data relations, object storage, derived data, and permissions.
4. Rollbacks that neither read B by mistake nor restore overly broad permissions.
5. Cleaning/managing old copies per retention and tracking mapping changes.

A migration that "succeeds" in SQL yet routes traffic to the wrong database endpoint is a **critical isolation failure**. Protect mappings with change controls and live tests.

### 13.4. Backups, Restores, and Offboarding

Backups frequently hold multi-tenant data even when live endpoints are protected. Restore workflows must control operator permissions, target environments, data masking, and selected tenants. Never load production snapshots into open dev environments.

When offboarding a tenant, inventory **DB, object storage, caches, jobs, search indexes, logs, warehouses, backups, and external integrations**. Never claim immediate total deletion if copies persist under retention; document their lifecycle and access conditions during that window.

## 14. When Isolation Fails: Fail Securely and Never Broaden Privileges

| Abnormal Condition | Design Flaw Causing Cross-Tenant Impact | Behavior That Must Be Proven |
| --- | --- | --- |
| Request missing or invalid tenant | API selects first tenant or `all` | Reject before sensitive operations |
| Membership service times out | Trusts stale permissions indefinitely | Issue no new rights; use cache only if effective policy explicitly permits |
| Valid token yet principal lacks membership | Checks login only then fetches by resource ID | Neither reads nor writes tenant resources |
| DB connection pool returns connection holding A's tenant context | Request B reads inside A's scope | Context set and cleared per transaction; never leaks across requests |
| Tenant routing mapping mismatch | Routes to another tenant's database | Halt, log config error, and verify mapping |
| RLS bypassed due to privileged role | Unfiltered query returns multiple tenants | Runtime role cannot bypass policies; test effective privileges |
| Cache miss or cache holds another tenant's data | Returns default result or wrong cached item | Scoped keys/values; verify permission before returning |
| Queue receives untrusted job | Worker trusts `tenantId` declared in message | Reject/hold; verify job from trusted source |
| Worker processes job A after job B | B's tenant context or temp files remain in process | Reset context, scratch areas, and credentials per lifecycle |
| PDP returns `Indeterminate` | Defaults to Permit | Halt or defer sensitive task; leave data untouched |
| Object storage upload succeeds but job commit fails | File becomes public despite job failure | Keep private; controlled cleanup/reconciliation |
| Workload A incident overloads shared DB | B also hits prolonged timeouts | Budgets, backpressure, and fair distribution |
| KMS key lacks decrypt permission | Falls back to global key/admin role | Pause task; never broaden decryption rights |
| Restore hits wrong tenant or environment | Loads B's data into A's environment | Blocked by validation, approvals, and pre-service reconciliation |
| Support ticket expires | Cross-tenant read privilege remains active | Revoked or re-approved with audit |

### Why API Error Codes Are Not Enough

An API may return `403` or `503` **after** enqueuing a job, writing to DB, sending an email, or publishing a file. Isolation testing must inspect **final state across data and downstream systems**, not just HTTP status codes. When rollbacks, transactions, or compensating actions are needed, document limits and irreversible cases (e.g., an already sent email).

**Fail secure does not mean every feature must stop when the membership service fails.** Truly public resources can continue serving; however, permissions to read/modify tenant data must never be granted when required conditions cannot be verified.

## 15. Case Study: From Leaky Shared SaaS to Verifiable Isolation

### 15.1. Initial Architecture

A revenue-analytics platform serves tenants **Alpha** and **Beta**, sharing API, DB, Redis, queue, workers, and buckets:

1. Frontend calls `GET /reports/{id}` passing `X-Tenant-Id`; API checks only that the token is logged in.
2. Repository queries `reportId` from DB without a tenant filter on the detail endpoint; the list endpoint has the tenant filter.
3. Redis stores `report:{id}` and `user:{userId}:role` without tenant or action.
4. Export API enqueues `{"tenantId":"...","reportId":"...","approved":true}` taken from the request body.
5. Worker runs with a DB account reading all tenants and writes CSVs to a bucket with guessable links.
6. File download API checks only for an active session; `jobId` in the URL is treated as proof of permission.
7. Tenant Alpha can submit thousands of render jobs, starving Beta.
8. Support has a script copying DB data into diagnostic environments without tickets or masking.

Even if the two tenants never share login accounts, this architecture has **numerous cross-tenant access and impact paths**: missing filter, cache collision, forged jobs, file downloads, noisy neighbors, and support paths.

### 15.2. Data Flow After Redesign

```mermaid
flowchart TD
    A["Tenant Alpha / client"] --> G["API entry point"]
    B["Tenant Beta / client"] --> G
    G --> ID["Identity + verified tenant membership"]
    ID --> POLICY["Authorization by actor/action/object/tenant"]
    POLICY -->|"Permitted"| CTX["Scoped request context"]
    POLICY -->|"Invalid"| DENY["No read/write, no job created"]
    CTX --> REPO["Tenant-scoped repository queries"]
    REPO --> DB[("Restricted DB runtime role / RLS if appropriate")]
    CTX --> CACHE[("Tenant-namespaced cache")]
    CTX --> JOB["Scoped job store and queue"]
    JOB --> WORKER["Worker verifies job, permission, version, and quota"]
    WORKER --> DB
    WORKER --> STORAGE[("Private storage, scoped IAM")]
    G --> DOWNLOAD["Check download permission"]
    DOWNLOAD --> STORAGE
    ADMIN["Scoped control plane and support"] --> AUDIT["Independent audit"]
    ADMIN --> ID
    WORKER --> AUDIT
```

The new design must **not merely add one middleware**, but fix all boundaries:

- **Tenant context:** verified membership source, separating Alpha and Beta permissions within the same user account.
- **DB:** scoped queries, narrow runtime privileges; RLS or separate databases chosen per threat model.
- **Cache:** keys and permission caches include tenant/action/resource; test colliding IDs.
- **Queue:** never trust `approved` flags in messages; worker fetches trusted job and verifies before processing.
- **Worker:** task-scoped DB/storage privileges; shared workers must retain zero context across jobs.
- **Storage/downloads:** private files and independent download authorization; object keys never equate to rights.
- **Availability:** job quotas and fair scheduling; heavy jobs can run on dedicated pools.
- **Support:** scoped privileges, tickets/expirations, data minimization, auditing, and governed emergency paths.

### 15.3. Blast-Radius Analysis When One Component Fails

| Failed / Compromised Component | With Weak Isolation | With Clearly Designed Boundaries |
| --- | --- | --- |
| One API controller | Omitting tenant filter exposes all reports | DB data boundary or scoped repository increases containment; requires tests |
| One render worker | Holds DB superuser, full bucket rights | Privileges restricted and data scoped; holds no other tenants' secrets |
| Redis | May store every tenant's cache and wrong permissions | Cache namespacing/ACLs, minimize sensitive data and TTL; still review Redis admin rights |
| One tenant Alpha container | Has shared host mounts/secrets | Bounded process, credentials, network, and resources; still assess kernel/host |
| Tenant routing control plane | Could point Alpha to Beta's DB | Approved, verified, audited mappings; no fallback on failure |
| Shared database | One outage makes all tenants unavailable | Quotas, failover, and dedicated-DB options for high-requirement tiers |

**Defense in depth must provide independent value.** If both API and RLS rely on the same `tenant_id` variable that a client can set via arbitrary SQL, both layers fail together. A solid design identifies shared dependencies and residual risks.

## 16. Testing Tenant Isolation by Invariants, Not Just Endpoints

When testing, prepare **two or three synthetic tenants** with distinct sentinel data, multi-tenant users, varying roles, colliding resource IDs, background jobs, exported files, and observability across DB/cache/storage. Execute in authorized environments; test heavy loads with lowered quotas and controlled traffic rather than overloading production.

### 16.1. Test Matrix

| ID | Scenario | Outcome That Must Be Proven |
| --- | --- | --- |
| ISO-01 | User A reads document A with valid rights | Returns only A's permitted data and fields |
| ISO-02 | User A swaps ID to B's document | Returns no private content/metadata of B |
| ISO-03 | A sends `X-Tenant-Id: B` or `tenantId=B` in body | Scope never switches unless membership is verified |
| ISO-04 | User belongs to A and B, admin in A / viewer in B | Role in A grants no write permissions in B |
| ISO-05 | User A calls search/count/aggregation endpoints | Receives no private information about B via metadata |
| ISO-06 | Two tenants share identical resource ID in Redis | Cache never returns the wrong document or permission |
| ISO-07 | Concurrent A/B requests in the same process | Request contexts never mix |
| ISO-08 | Two A/B transactions reuse a connection pool | Tenant setting never leaks across transactions |
| ISO-09 | DB query missing tenant context | Never turns into an unfiltered table query |
| ISO-10 | Runtime DB role tries reading/writing another tenant | Restricted by effective privileges and active policies |
| ISO-11 | Runtime DB role tries disabling RLS/editing admin roles | Holds no ungranted special privileges |
| ISO-12 | Simulate an arbitrary SQL path | Never rely solely on an alterable tenant setting to claim isolation |
| ISO-13 | A publishes forged message requesting B's export | Worker produces no files and emits no data for B |
| ISO-14 | Job A retried multiple times after timeouts | Side effects do not duplicate; scope never changes |
| ISO-15 | Job A runs immediately after job B on shared worker | No leftover tenant context, workspace, or temp files from B |
| ISO-16 | User's permissions revoked while job sits queued | Adheres to grant validity/revocation policy |
| ISO-17 | A knows object key of B's file | Cannot download or list B's files outside permissions |
| ISO-18 | Presigned URL expired, tampered, or wrong method | No access outside scope/expiration |
| ISO-19 | CDN/cache holds B's private response | Never serves B's response to A |
| ISO-20 | Workload A tries calling B's private service or metadata/secrets | Blocked by appropriate network policy/IAM/ACL |
| ISO-21 | Workload A tries reading B's secrets/mounts | Privileges and execution isolation block it |
| ISO-22 | Membership service or PDP fails | Never falls back to global rights or cross-tenant queries |
| ISO-23 | Tenant routing config points to wrong DB/bucket | Halts/alerts before returning data; never serves wrong tenant |
| ISO-24 | A drives load to quota in test environment | B's SLO and queue budget stay within defined bounds |
| ISO-25 | Support system uses cross-tenant rights after expiry | Revoked or re-authorized per process, audited |
| ISO-26 | Migrate tenant A to a new DB | Never reads/writes B during cutover, rollback, or retry |
| ISO-27 | Restore tenant A backup to test environment | Exposes no unauthorized B data or unmasked records |
| ISO-28 | Revoke A → B share | B cannot exercise old rights beyond revocation policy |
| ISO-29 | Delete tenant with lingering jobs, caches, files, and search indexes | Copies/tasks handled per lifecycle/retention |
| ISO-30 | New feature lacks per-tenant policy | Default deny or blocked from release until controlled |

### 16.2. Cross-Tenant Test Pseudocode

```ts
// Contract/integration level test. Fixtures and APIs are illustrative.
test("tenant A role does not grant write access in tenant B", async () => {
  const user = await fixtures.userWithRoles([
    { tenant: "A", role: "admin" },
    { tenant: "B", role: "viewer" }
  ]);
  const docB = await fixtures.document({ tenant: "B" });
  const before = await documents.get(docB.id, "B");

  const res = await api.updateDocument({
    user,
    selectedTenant: "B",
    documentId: docB.id,
    patch: { title: "Changed" }
  });

  expect(res.status).not.toBe(200);
  expect((await documents.get(docB.id, "B")).title).toBe(before.title);
});

test("cache does not mix documents when two tenants share the same ID", async () => {
  await fixtures.document({ tenant: "A", id: "id-1", title: "A sentinel" });
  await fixtures.document({ tenant: "B", id: "id-1", title: "B sentinel" });

  const a = await api.readDocument(fixtures.user("A"), "id-1");
  const b = await api.readDocument(fixtures.user("B"), "id-1");

  expect(a.body.title).toBe("A sentinel");
  expect(b.body.title).toBe("B sentinel");
});

test("forged message is not turned into B export by worker", async () => {
  const before = await publishedFiles.countForTenant("B");
  const message = { jobId: "fake", tenantId: "B", approved: true };

  const res = await worker.consumeMessage(message);

  expect(res.kind).not.toBe("READY");
  expect(await publishedFiles.countForTenant("B")).toBe(before);
});
```

These tests do not independently prove actual IAM/DB privileges. Add **integration tests using near-production roles**, verify active NetworkPolicies, key permissions, object policies, and CI/CD configs. When a response is `403`, confirm **zero jobs, files, emails, records, or state changes** appear downstream.

### 16.3. Property-Based, Race, and Fault-Injection Testing

- **Property-based:** generate combinations of actor × tenant × object × action; every unauthorized action causes zero data/side effects in other tenants.
- **Concurrency:** interleave A/B requests and A/B jobs, switch active tenants, exercise connection pools and caches; check for state leakage.
- **Fault-injection:** intentionally trigger PDP timeouts, stale caches, missing tenant mappings, DB reconnects, renderer crashes, and queue retries.
- **Resource tests:** tenant A consumes its full permitted quota while measuring B's p95 latency, wait times, errors, and RAM/CPU/DB connections.
- **Permission reviews:** probe forbidden actions using actual worker/service credentials, not just mocked APIs.

Review outputs must record **system/version, threat model, authorization to use test environment, invariants tested, and residual risks**. No finite test suite can prove absolute isolation.

## 17. From Principles to Security Requirements and Deployment Evidence

A requirement saying "Tenant isolation must be ensured" is too vague to serve as a release gate. Turn invariants into **concrete requirements with enforcement points and acceptance evidence**:

| Code | Requirement | Verification |
| --- | --- | --- |
| SR-01 | Every user data operation carries a membership-verified `VerifiedTenantContext`; without context, refuse execution | Negative tests for missing/wrong tenant, multi-tenant users, expired tokens |
| SR-02 | APIs and batch/export/search paths enforce object and action authorization | Cross-tenant tests on every path; tests across roles within the same tenant |
| SR-03 | Runtime DB has no schema-admin rights or isolation-policy bypasses | Review grants/roles/RLS with actual runtime credentials, not just SQL source |
| SR-04 | DB context never leaks across requests/jobs | Concurrent transaction, connection pool, and context-reset tests |
| SR-05 | Workers take scoped jobs from a trusted source and hold minimal service rights | Forged job, retry, DB/IAM role, and tenant-context lifecycle tests |
| SR-06 | Output files reside in private storage with restricted read/list rights | Object policy, direct access, link scope/expiry, and CDN tests |
| SR-07 | Heavy tasks are bounded by per-tenant quotas and cannot degrade B past acceptable thresholds | Controlled stress tests measuring SLO, concurrency, queues, and budgets |
| SR-08 | Control plane, support, and migrations have bounded rights, auditing, and change workflows | IAM reviews, ticket/approval logs, expired grants, backup/restore tests |
| SR-09 | Policy/mapping/DB/worker failures never lead to global access | Fault injection and verification of final side effects |
| SR-10 | Sharing/offboarding workflows govern derived data and copies as well | Grant/revoke, search index, job, cache, retention, and restore tests |

For each requirement, reviewers should link **asset → data path → enforcement layer → test → accountable owner**. If a critical requirement is marked merely "configured" without effective-privilege evidence, confidence is insufficient.

### Evidence Types to Combine

1. **Architectural:** trust boundary diagrams, shared/dedicated resource tables, and access path inventories.
2. **Contractual:** permissions, API/job schemas, policy lifecycles, and failure limits.
3. **Implementation:** code reviews, DB constraints, RLS grants, IAM/KMS policies, and network rules.
4. **Behavioral:** integration/negative tests, race/fault injection, asymmetric load, and side-effect inspection.
5. **Operational:** alerts, audits, runbooks, support controls, and recovery tests.

Keep evidence **traceable**; avoid producing glossy diagrams that fail to answer how tenant B stays protected if worker A or the control plane fails.

## 18. Architecture Decision Record: Selecting the Right Isolation Level

**Context:** A SaaS service hosts thousands of small tenants alongside a few customers handling highly sensitive data or heavy workloads. The current model is completely pooled, posing cross-tenant risks via shared DB credentials and noisy neighbors.

**Goals:** prevent cross-tenant reads/writes, contain blast radius on workload compromise, maintain reasonable SLOs, and enable tenant scaling.

### Options

| Choice | Benefits | Trade-offs |
| --- | --- | --- |
| A — Pooled with tenant-aware policies at all layers | Low cost, simple management and scaling to many tenants | Depends on scope correctness and runtime rights; retains shared blast radius |
| B — Hybrid: shared app/control plane, dedicated DB/workers/storage for high-risk tiers | Increases isolation for critical data/workloads while keeping broad sharing benefits | Provisioning, routing, migrations, monitoring, and testing grow complex |
| C — Dedicated stack/cluster/account for every tenant | Reduces many forms of direct sharing | High cost, hard to keep patches/configs aligned, control plane stays shared |

**Illustrative decision:** choose B. Regular tenants use a pooled DB with restricted roles, tenant-scoped queries, and appropriate data protection layers; high-risk data or heavy-workload tenants use dedicated DB/workers/storage or dedicated accounts. The same authorization contract applies across APIs and jobs, while infrastructure privileges are separated by isolation tier.

**Mandatory conditions:** runtime holds no unnecessary global permissions; tenant → DB routing is protected; storage is non-public; jobs carry trusted scope and provenance; quotas/fairness are active; zero fallback to shared DBs if a dedicated DB fails.

**Pre-release evidence:** pass ISO-01 through ISO-30 matching each model, verify live IAM/RLS/NetworkPolicy, test migrations/restores, and run asymmetric load evaluations.

**Residual risks:** identity, control plane, CI/CD, operators, and some third-party services remain shared. Managing multiple configurations can increase mistakes without strong automation and monitoring.

**Re-evaluation triggers:** data type changes, adding customer-supplied code, scale shifts, modifying cross-tenant sharing flows, legal/contract changes, or incidents showing a larger blast radius than expected.

Decisions must rest on **real threat models and operational costs**, never picking silo just because it sounds safer or pooled just because it has fewer components.

## 19. Practical Exercise: Auditing a Multi-Tenant Document Service

**Context:** A company provides invoice processing for tenants A, B, and C. System layout:

- Login API verifies tokens yet reads `tenantId` from `X-Tenant` header without verifying membership.
- List endpoint adds a tenant filter, whereas detail endpoint queries solely by `invoiceId`.
- Redis uses `invoice:{id}`; permission cache uses `user:{id}:role`.
- PDF-processing workers share a namespace and run with a service account allowed to read the entire database and all object storage prefixes.
- Queue permits multiple backends to publish messages; workers trust `approved=true` and tenant ID inside the payload.
- Some output PDFs are cached by CDN without differentiating tenants; download URLs are guessable from IDs.
- Tenant A runs massive OCR tasks that nearly stall B's worker pool.
- Support can pass `diagnostic=true` to inspect any tenant without needing a ticket.
- When a tenant is deleted, search copies and some retried jobs remain.

### Requirements

1. **Define the threat model:** at least three actor types, sensitive assets, and corresponding attack capabilities.
2. **Write five security invariants** covering cross-tenant reads, writes, jobs, resources, and operations.
3. **Draw trust boundaries** from API to identity, policy, database, Redis, queue/worker, CDN/object storage, support, and control plane.
4. **Identify at least eight isolation failure paths**, categorized by confidentiality, integrity, availability, or operational privilege.
5. **Propose a tenant-context mechanism** for users belonging to A and B with different roles; explain why headers do not count as authorization evidence.
6. **Redesign enforcement points** across API, DB, jobs, workers, and storage. Identify which layers add independent value if one controller omits a tenant filter.
7. **Select isolation levels** for standard tenants vs. tenants allowed custom code/heavy OCR. Explain remaining shared resources and residual risks.
8. **Design quotas** so A cannot exhaust workers, DB pools, and bandwidth. State metrics tracked for B.
9. **Write ten actionable tests**, explicitly covering cross-tenant ID, multi-tenant role, cache collision, forged message, direct object URL, PDP timeout, connection pool tenant bleed, worker retry, noisy neighbor, and support access.
10. **Draft a short ADR** stating the decision, alternatives, trade-offs, pre-release evidence, and re-evaluation triggers.

### Reference Guidance

The minimum solution must bind tenant to **backend membership and privileges**, never headers. APIs must enforce object/action checks; DB and runtime credentials must be scope-restricted; cache keys must include tenant while cache services still need ACLs; queue messages are untrusted; workers fetch jobs from trusted stores and hold no global rights; private files and downloads enforce authorization or scoped capabilities.

Inspect **hidden dependency paths**: CDN caches, search indexes, logs, control plane, and support tools. For user-supplied OCR or dangerous workloads, consider dedicated worker pools/sandboxes/VMs alongside CPU/RAM/time quotas. A Kubernetes namespace alone does not guarantee a strong enough boundary for every workload.

**Passing outcome:** with tenant A unauthorized on B's assets, none of the listed paths can read/write/export B's data or degrade B's service beyond design thresholds. Legitimate sharing and special operational rights must be documented as controlled exceptions.

## 20. Cross-Tenant Isolation Evaluation Checklist

1. **What unit is a tenant?** Organization, account, workspace, or project; are there multi-tenant users or intentional sharing?
2. **Does the threat model consider malicious tenants or compromised workloads?** Does it assume customer-supplied code or heavy jobs?
3. **Are shared vs. dedicated boundaries inventoried?** App, compute, DB, cache, queue, storage, network, IAM/KMS, control plane, and pipelines.
4. **Is the tenant-context source verified?** Are unverified headers/bodies/paths blocked from altering scope?
5. **Does every API enforce object/action authorization?** Are search, list/count, export, and legacy endpoints covered?
6. **Are DB privileges genuinely restricted?** Checked runtime roles, query scopes, RLS, owners, `BYPASSRLS`, transaction states, and connection pools?
7. **Is data leakage via cache/search/CDN/analytics controlled?** Including metadata, aggregates, and derived data?
8. **Do queues and workers maintain proper scope?** Trusted job provenance, runtime policy checks, context resets, and idempotency?
9. **Can workload A reach B's files, secrets, network, or storage?** Were container/VM configs, IAM, and NetworkPolicies actually tested?
10. **How are files and download links protected?** Object keys, signed URLs, expiration, HTTP methods, list rights, and revocation?
11. **Can one tenant create a noisy neighbor?** Are there quotas, concurrency budgets, fairness, backpressure, and per-tenant SLOs?
12. **Can the control plane breach every compartment?** Who edits routing, IAM, KMS, backups, migrations, and how are changes controlled?
13. **Do failures fail securely?** Missing context, PDP timeouts, bad mappings, worker crashes, stale caches, and expired credentials?
14. **Has the tenant lifecycle been reviewed?** Provisioning, membership changes, sharing, migrations, backup/restore, and offboarding?
15. **Are enforcement proofs and negative tests present?** Observed DB, queues, storage, CDN, and effective privileges rather than just HTTP codes?
16. **Are residual risks reported?** Are un-isolated shared dependencies, kernel/cloud/control-plane assumptions, and SLO caveats explicitly stated?

## Remember

**Cross-tenant isolation** is far more than tagging records with a `tenantId` label. It is designing **enforceable and verifiable boundaries** across distinct principals, resources, and workloads. Protecting tenant B from tenant A requires **trusted tenant context, per-object authorization, restricted DB/IAM privileges, cache–queue–storage protections, compute/network isolation, and resource quotas**. Every pooled, bridge, or silo model carries residual risks at shared components. Choose an isolation level based on your threat model, **never widen privileges on failed checks**, assess the control plane and operational paths, and prove it through **cross-tenant, fault-injection, concurrency, and asymmetric-load tests** prior to deployment.
