# Tenant-Aware Authorization

> **Chapter:** Authorization design  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Focus:** Designing authorization that properly understands **tenants** in multi-customer/multi-organization applications, preventing an authenticated principal or internal service from reading, editing, exporting, or administering another tenant's assets outside granted scope. This lesson applies **least privilege**, **secure defaults**, **defense in depth**, **fail secure**, marking **trust boundaries**, **attack surface reduction**, and **pre-deployment architecture review**.

## 1. Opening Problem: Valid Token, Wrong Tenant's Data

A SaaS platform manages documents and reports for two independent companies:

```text
Tenant A: Acme                       Tenant B: Northstar
  Alice: role=editor                   Bob: role=viewer
  Document A-17                        Document B-42
  Report A-8                           Report B-9
```

Alice logs in successfully and calls:

```http
GET /api/tenants/A/documents/A-17
Authorization: Bearer <valid-token-for-Alice>
```

The API validates the token and loads the document by ID. If Alice alters the path to:

```http
GET /api/tenants/B/documents/B-42
Authorization: Bearer <valid-token-for-Alice>
```

and the backend checks only `isAuthenticated`, the request may **read Northstar's data**. Even if the backend checks `request.tenantId == token.tenantId` without reconciling the object's actual tenant, the client may find a workaround through `GET /documents/B-42`, a batch endpoint, an export worker, or a direct URL.

This is an **object authorization and tenant boundary** issue, frequently appearing as Broken Object Level Authorization (BOLA/IDOR). A valid token only establishes a principal within a given context; it **does not automatically validate every resource ID the client asks for**.

**Core invariant:** Every operation on an asset must verify **who is acting, what action they take, which tenant/owner owns the asset, under which permission relationship, and at what time**, before producing any sensitive side effect.

### Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish **principal**, **tenant**, **tenant membership**, **tenant role**, **resource owner**, **scope**, and **authorization decision**.
2. Recognize that a tenant selector from URL/header/body **is not proof of permission**, and reconcile it against trusted resource metadata.
3. Design policies using `subject–action–resource–context` for multi-tenant users, service accounts, integrations, and customer support.
4. Protect read/write APIs, list queries, batches, search, GraphQL, queues/workers, caches, download URLs, object storage, and backups.
5. Understand the role and limits of tenant filters, database roles/Row-Level Security (RLS), cell/shard isolation, workload identities, and network segmentation.
6. Design controlled cross-tenant sharing grants instead of rigidly banning every case or opening access via an `internal` flag.
7. Handle membership changes, policy caches, delayed jobs, tenant transfers, and dependency failures without **auto-granting access**.
8. Build test matrices, ADRs, and architecture review checklists proving zero cross-tenant data leaks or side effects.

## 2. A Tenant Is a Policy Boundary, Not Just a Database Column

A **tenant** is typically a boundary separating customers, organizations, workspaces, or groups with isolated administration and data. Yet "tenant" has no universal semantics: a system must **define its boundaries** before writing policies.

For example, a SaaS may have:

- **Organization**: the billing entity that manages members.
- **Workspace**: a collaboration area inside an organization.
- **Project**: a resource group with its own ACL.
- **User**: a principal who may belong to multiple organizations.
- **Document**: a resource with an owning tenant, creator, owner, and sharing policy.
- **Platform operator**: infrastructure staff, not automatically allowed to read all customer content.

Even if the product calls an organization a tenant, "all data in the same tenant is readable" is **not automatically true**: a sensitive document may be owner-only, a project may lock sharing, or a billing admin may lack permission to view documents.

### 2.1. Concepts That Must Be Distinguished

| Concept | Meaning | Mistake to Avoid |
|---|---|---|
| **Tenant ID** | Identifier of a customer/unit in the product model | Treating request values as proof of ownership |
| **Tenant membership** | User/service relationship with a tenant, with state and lifecycle | Membership equals blanket access to all assets |
| **Tenant role** | Functional permissions assigned within one tenant | `admin` of A becomes `admin` of B |
| **Resource tenant** | Tenant containing/owning the resource per authoritative metadata | Assuming from URL prefix instead of reading real object |
| **Resource owner** | Principal/process recognized as asset owner | Equating owner with creator or tenant admin |
| **Workspace/project role** | Finer-grained permission than tenant | Using tenant role to bypass project policy |
| **Grant/ACL** | Permission on a specific resource, with issuer and state | Expanding `read` into `delete/share` |
| **Sharing relationship** | Approved within-tenant or cross-tenant collaboration link | Knowing an object ID grants access |
| **Tenant context** | Tenant currently selected by the user in a session/flow | Selected tenant always equals the object's tenant |
| **Data residency / cell** | Infrastructure/storage zone and data rules | Sharing a cell means cross-tenant reads are allowed |

### 2.2. Multi-Tenant Membership Model

```text
Principal P = user-42

Membership:
  (P, Tenant A) -> EDITOR, ACTIVE
  (P, Tenant B) -> VIEWER, ACTIVE
  (P, Tenant C) -> NONE

Resource:
  document A-17 -> tenant A, project X, state=DRAFT
  document B-42 -> tenant B, project Y, state=LOCKED

Expected:
  P can update A-17 if project X policy permits.
  P cannot automatically update B-42 just because P holds VIEWER in B.
  P cannot read C documents without a valid grant.
```

A principal joining multiple tenants **should not need multiple fake user IDs** just to express roles; use a stable principal combined with separately managed memberships. If the system uses realm/tenant-scoped principals, namespaces, mappings, and identity links must still be handled explicitly.

## 3. Decision Model: subject – action – resource – context

A request must be represented clearly before applying policy:

```text
Subject:
  verified principal; workload + delegated actor if any
Action:
  document.read | document.update | document.share |
  report.export | tenant.manage_members | policy.manage
Resource:
  document/report/project with id, owningTenant, owner,
  classification, state, version from trusted sources
Context:
  membership/role, project grant, ticket, time, approval,
  credential scope, purpose, policy version, environment
Decision:
  ALLOW | DENY | UNKNOWN | ERROR
```

A simplified `ALLOW` condition:

```text
ALLOW document.read(D) only when
  verified_subject is ACTIVE
  AND credential/grant scope permits document.read
  AND D exists and its authorization metadata is trusted
  AND (
       subject has the required relation in D.owningTenant
       AND resource/project/document policy grants read
       OR explicit cross-tenant read grant is valid for D
  )
  AND classification/state/context conditions are satisfied
```

This is a **guiding model**, not a copy-paste expression for every product. `AND/OR` branches must reflect actual policy; for example, a cross-tenant share may also require consent from the destination tenant and classification checks.

### 3.1. Enforcement Flow Diagram

```mermaid
flowchart TD
    C["Client/API caller"] --> AUTHN["AuthN: credential -> verified principal"]
    AUTHN --> PEP["PEP: action + resource ID"]
    PEP --> LOAD["Trusted resource lookup"]
    LOAD --> META["Resource tenant, owner, project, state, version"]
    PEP --> PDP["PDP: tenant-aware policy"]
    META --> PDP
    MEMBER["PIP: memberships + roles + grants + approval"] --> PDP
    PDP -->|"VALID ALLOW scoped"| PEP
    PDP -->|"DENY/UNKNOWN/ERROR"| REJECT["No protected side effect"]
    PEP --> EXEC["Conditional DB/storage operation"]
```

The **PEP** (Policy Enforcement Point) intercepts operations, the **PDP** (Policy Decision Point) evaluates policies, and the **PIP** (Policy Information Point) supplies authoritative attributes. They may coexist in one process; architecture does not mandate three microservices. Prove that every path causing side effects has proper enforcement, including batches, queues, and admin tools.

### 3.2. Separating `requestedTenant` and `resourceTenant`

```text
requestedTenant:
  A selector chosen by the client via path/header/body.

resourceTenant:
  The object's tenant per trusted metadata returned by the repository.

principalTenantMemberships:
  Active relationships between the principal and tenants.
```

A path `/tenants/A/reports/B-9` may be inconsistent. The server must not simply use `A` to attach rights to `B-9`. Returning not-found per anti-enumeration policy is fine, but object B must never be read and returned as if it lived in A.

### 3.3. Tenant-Oriented Invariants

```text
T1. No low-privilege principal may access another tenant's resource
    simply by swapping ID, path, header, filter, or message.
T2. A tenant admin cannot automatically edit platform policies or
    view resources specifically restricted by tenant policy.
T3. Cross-tenant sharing exists only via explicitly verified grants.
T4. Workers/capabilities hold no scope wider than their task requires.
T5. DENY/UNKNOWN/ERROR cause zero protected side effects on any path.
```

## 4. Trust Boundaries: Tenant ID Is Not Authentication Proof

At each hop, which attributes are truly trustworthy?

| Data | Who Supplies It? | How Far to Trust It? |
|---|---|---|
| Path `/tenants/{id}` | Client | Selector requiring verification, not authority |
| Header `X-Tenant-Id` | Client or proxy | Never trust as authority from unverified sources |
| Token claim `tenant_id` | Verified issuer or unverified self-signed token | Trust only per issuer/audience and claim semantics; does not replace resource lookup |
| User ID in body | Caller | Never use as an authoritative principal |
| Membership `P ∈ A` | Authoritative directory/tenant membership service | Policy attribute once state/freshness is verified |
| `document.tenant_id` | Authoritative database/domain metadata | Used to determine resource tenant; still guard write paths |
| `job.tenant` | Producer/queue message | Verify provenance, job reference, and execution-time authority |
| Signed download URL | Capability issuer | Authorizes object/action/TTL when verified, not blanket rights |
| Workload mTLS identity | Trusted CA/workload issuer | Authenticates service; still requires action/resource scope |
| IP/VPC/VPN | Network | Reachability/risk signal, not permission |

### 4.1. Header Spoofing Example

```http
GET /documents/B-42 HTTP/1.1
Host: api.example.test
X-Tenant-Id: tenant-B
X-User-Id: platform-admin
X-Is-Internal: true
```

These headers can be set by a client. If the gateway is responsible for generating assertions, it must strip/overwrite self-asserted headers and authenticate the origin channel to the backend; target services must know which assertions are authoritative and **still check permissions against the resource**.

### 4.2. Private Networks Are Not Tenant Boundaries

Two tenants can share a VPC, namespace, node, process, or database. Even if a request arrives from a private IP, it could originate from a compromised worker, SSRF, or low-privilege integration. **Tenant isolation is an access-and-data policy**, not identical to a network segmentation diagram.

Defense in depth needs network policies, workload identities, DB/storage privileges, and business PEPs together. Removing network controls is not the goal; the goal is **never inferring tenant rights from network location**.

## 5. Classify Specific Actions Before Assigning Roles

A permission should state a **meaningful action**, not just `canAccess`.

```text
document.read
document.update
document.delete
document.share
document.manage_permissions
document.export
project.manage_members
tenant.manage_members
tenant.manage_billing
tenant.manage_policy
platform.manage_infrastructure
platform.support_access
```

| Actor / Role | Scope | May Be Granted | Not Automatically Permitted |
|---|---|---|---|
| `tenant-viewer` | Tenant A | `document.read` for policy-permitted objects | `share/delete/export` |
| `project-editor` | Project X in A | `document.update` per state | Updating project Y or tenant B |
| `tenant-admin` | Tenant A | Membership/settings admin per rules | Reading all private docs or editing platform IAM |
| `billing-admin` | Tenant A | Managing A's invoices | Managing reports/exports/secrets |
| `support-agent` | Ticket T and approved fields | Viewing data needed to resolve T | Viewing all tenants unconditionally |
| `report-worker` | Job J, cell C | Executing export per verified grant | Exporting arbitrary tenants or modifying IAM |
| `platform-operator` | Assigned workloads/infra | Deploy, restart per policy | Automatically viewing customer records |

### 5.1. Why `isTenantAdmin` Is Insufficient

A parameterless `isTenantAdmin(user)` returns `true` because the user administers A, then gets used to modify B. Even `isTenantAdmin(user, A)` does not answer whether that user may `document.share` an object that is currently `LOCKED`.

A clearer API:

```text
authorize(
  subject = verifiedPrincipal,
  action = "document.share",
  resource = trustedDocumentMetadata,
  context = {
    membership, grant, documentState, requestedRecipient,
    policyVersion, delegationIfAny
  }
)
```

### 5.2. Combining RBAC, ABAC, and ReBAC

- **RBAC:** `tenant-editor` or `billing-admin` describes duty types, bound to a specific tenant.
- **ABAC:** Classification, lock state, expiration, approvals, auth strength, and context attributes can alter decisions.
- **ReBAC:** User–tenant–project–document links, ownership, collaborators, and external shares can be modeled in a permission graph.
- **ACL/capability:** Per-object grants or bounded temporary access tokens, requiring protected issuance and revocation.

You do not have to choose only one model. Clarity comes from **testable decision semantics**, not technology labels like `RBAC-only` or `ABAC-only`.

## 6. Resource Lookups Must Bind to a Trusted Tenant

Common anti-pattern:

```typescript
// Insecure: requires only that the user is logged in.
async function getDocument(req: Request) {
  const user = requireAuthenticated(req);
  return repository.findById(req.params.documentId);
}
```

An illustrative approach bringing tenant and resource into the decision:

```typescript
// TypeScript pseudocode: omits validation/runtime framework.
async function getDocument(
  principal: VerifiedPrincipal,
  documentId: string,
  selectedTenantId: string
): Promise<DocumentView> {
  const doc = await repository.loadTrustedMetadata(documentId);
  if (!doc) throw new NotFoundError();

  // Path tenant is a selector. Do not use it as the resource owner.
  if (doc.tenantId !== selectedTenantId) {
    throw new NotFoundError();
  }

  const membership = await memberships.loadActive(
    principal.id, doc.tenantId
  );
  const decision = await authorizer.evaluate({
    principal,
    action: "document.read",
    resource: doc,
    context: { membership, policyVersion: activePolicy.version }
  });

  if (!isValidAllowFor(decision, principal, "document.read", doc)) {
    throw new NotFoundOrForbiddenError();
  }

  return repository.readAuthorizedProjection(doc.id, principal);
}
```

This snippet shows **ordering and scope**; `VerifiedPrincipal` must be constructed at an authenticated boundary. `readAuthorizedProjection` must be protected against the resource changing tenant/ACL mid-flight, per business consistency needs. Avoid returning the entire entity with credentials/PII merely because the principal may read the title.

### 6.1. Tenant-Bound Queries Are an Additional Layer

```sql
-- :verified_tenant_id is verified server-side from policy and context.
-- Never pull it raw from the body and call it verified.
SELECT id, title, state, version
FROM documents
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id;
```

The tenant predicate lowers the chance of reading the wrong row, yet may be **insufficient** if policy also requires project membership, classification, ownership, or document ACLs. If `:verified_tenant_id` comes from an untrusted request and the query is the sole check, callers can still select another tenant.

### 6.2. Nonexistent vs. Unauthorized Resource IDs

To curb enumeration leaks, many products return `404` for both nonexistent objects and unauthorized ones. Others require controlled `403`s. What matters is that **responses, timing, pagination, SQL errors, or logs never disclose metadata against policy**. No single HTTP status suits every application.

### 6.3. Never Update First and Authorize Afterward

A handler returning `403` after enqueuing an export job, creating a signed URL, or writing a grant has **already caused side effects**. The PEP must block before the action, paired with transactions/conditional writes when state can change.

## 7. Tenant Context and Tenant Switching Sessions

In products supporting multiple organizations, users can pick an "active workspace" in the UI. That selection often lives in the URL, cookie, session, or header; it is **navigation context**, not a credential proving permission.

```text
User P:
  Membership A: ACTIVE, role=EDITOR
  Membership B: ACTIVE, role=VIEWER

UI selectedTenant = B
Request = PATCH /tenants/B/documents/D
```

The backend must check **membership B**, `document.update` permission, and D's metadata. It must never use A's EDITOR role or merely that P holds at least one valid membership.

### 7.1. Switching Tenants Must Not Switch Identities

Clicking from A to B should not turn someone into a different user. Conversely, the system may require step-up authentication when switching into a sensitive tenant or invoking high-risk actions per policy.

| Event | Correct Action | Mistake |
|---|---|---|
| User picks tenant B | Set selected tenant selector; verify membership B server-side | Setting `isAdmin=true` from A's role |
| Membership B is revoked | Disallow B operations within freshness requirements | Trusting `currentTenant=B` in session forever |
| Tenant A shares doc with B | Consult explicit share policy and expiry | Changing doc's `ownerTenant` to B just to read |
| User holds two roles across two tenants | Apply role matching the resource's tenant | Merging all roles into global permissions |
| Tenant B is suspended | Apply tenant-status policy across proper scope | Disabling only UI while API still allows writes |

### 7.2. The Tenant Picker Is Not a Role Issuer

The frontend can hide tenants the user does not belong to for better UX, yet **the backend must always verify**: clients can edit requests, call APIs directly, or hit endpoints outside UI flows.

If tenant-scoped tokens are used, verify **exact audience, tenant scope, expiry, subject, and grants**. Token A must not work as token B by swapping a header; token B also does not automatically allow every action in B.

### 7.3. Tenant Namespaces and Identifiers

Some systems use resource IDs unique only per tenant, e.g., `documentId=42` exists in both A and B. Then **the logical resource key is `(tenant, documentId)`**, and the tenant must come from verified context. Other systems use global UUIDs; tenant ownership must still be checked because unguessable UUIDs are not permissions.

## 8. List, Search, and Pagination: Data Leaks Beyond `GET /{id}`

An app may protect `GET /documents/{id}` while forgetting tenant filters on `GET /documents`, `/search`, `/recent`, `/stats`, bulk exports, or autocomplete. Outputs can leak document names, owners, counts, emails, or activity of other tenants.

### 8.1. Collection Query Invariant

```text
Results(principal, action, tenant, filters) =
  { r | r satisfies search filters
        AND policy permits principal to perform action on r }
```

Authorization must execute **before returning data** according to query semantics. Never rely on frontend filtering or late filtering after logging/aggregating/exposing counts. For pagination, consider **total counts, cursors, sorting, facets, and summaries**.

```sql
-- Example illustrates only tenant scoping; additional ACLs are still needed.
SELECT d.id, d.title, d.updated_at
FROM documents AS d
WHERE d.tenant_id = :authorized_tenant
  AND d.deleted_at IS NULL
ORDER BY d.updated_at DESC, d.id DESC
LIMIT :limit;
```

If a user may read only specific projects in tenant A, `tenant_id=A` alone **is insufficient**. Add join/grant predicates or policy-aware search/index ACLs depending on architecture and disclosure impact.

### 8.2. Search Indexes Are Copies of Protected Data

Search engines often share an index across tenants. Missing tenant or ACL filters can leak data via snippets, facets, counts, or suggestions even when opening the source document is blocked.

| Result Channel | Risk | Requirement |
|---|---|---|
| Hit/title/snippet | Reveals project/document names of other tenants | Filter by policy before display |
| Facet/count | Infers record counts/sensitive labels | Aggregate strictly over authorized set |
| Autocomplete | Leaks content via suggestions | Index/return only permission-matched content |
| Search cache | Serves tenant A's results to B | Partition keys/contexts and invalidation |
| Export from search | Bypasses single-object read API policy | Export verifies scope of all emitted items |
| Index pipeline | Places confidential data in shared query space | Restrict indexing, metadata, sink rights |

If an index model cannot support accurate permission filtering, add a query layer or redesign data storage; never treat search as "just suggestions" to skip authorization.

### 8.3. Pagination and Permission-Aware Paging

If a system fetches 100 global results and filters out 95 unauthorized ones, pages become uneven, `total_count` leaks, or cursors skip over invisible data. Designs often need **query-time filtering**, or paging over a pre-scoped permission set with cursors bound to tenant/authorization context.

Even a server-issued cursor is input requiring integrity/scope validation; never let cursor A enumerate B.

## 9. Batch, GraphQL, and Composite APIs

A batch endpoint may accept 100 IDs—99 in A and 1 in B. Checking `isTenantMember(A)` once per request does not prove all 100 resources belong to A.

### 9.1. Choosing a Mixed-Authority Policy

Valid options depend on the use case:

- **All-or-nothing:** One unauthorized item rejects the entire batch with zero side effects.
- **Partial results:** Returns only permitted items, structured so unauthorized resources are not disclosed.
- **Per-item status:** Returns status per item when policy permits disclosing object existence and error state.

What is mandatory is **defining explicit behavior** and avoiding execution on denied items. For financial/transactional batches, evaluate atomicity, idempotency, and consistency.

```text
Batch request: [doc-A1, doc-A2, doc-B1]
Principal: user-A
Allowed: read A1, read A2
Not allowed: read B1

Safe design:
  check policy for each resource or an equivalent bounded query
  never return B1 content
  never enqueue export for B1
  apply explicit batch semantics for failure
```

### 9.2. GraphQL Resolvers Must Check Nodes and Edges

A GraphQL query can traverse multiple resolvers:

```graphql
query {
  tenant(id: "A") {
    projects {
      documents {
        id
        title
        sharedWith { email }
      }
    }
  }
}
```

Checking read permission on the root tenant resolver **does not grant permission** to read every document or shared recipient email. Enforce policies per node/field/edge with acceptable performance, limit query depth/complexity, and handle errors without leaking data.

**N+1 queries** are a performance issue, not an excuse to drop AuthZ. Batch-evaluate decisions within policy rules using policy-aware loaders and caches keyed by subject/action/resource/tenant.

### 9.3. Nested Inputs and Bulk Updates

A request creating a project with nested documents and members can contain nested tenant IDs. Never validate the tenant on the parent and `save` all child fields if clients can specify different owners or tenants inside nested data. Validate schemas, map allowlists, and verify invariants for **every object** created or updated.

## 10. Data Model: Tenant Ownership Must Be Constrained in Storage

In a shared database, tables usually include `tenant_id`. Tenant predicates in queries are essential, yet the column itself **does not protect data** if any process can read/write arbitrarily.

### 10.1. Common Data Architectures

| Model | Benefits | Remaining Risks |
|---|---|---|
| **Shared DB + shared tables** | Operational and query efficiency at high tenant scale | Omitted tenant predicates/ACLs, overly broad DB roles, shared indexes/caches |
| **Shared DB + schema per tenant** | Reduces some namespace collisions, easier per-schema management | Account/role/schema search paths, stored procedures, migrations crossing schemas |
| **Database per tenant** | Stronger operational/DB privilege isolation in many cases | Shared control plane/credentials/backups, wrong DB routing, higher cost |
| **Tenant-based cell/shard** | Bounds blast radius and aids scaling | Moving tenants between cells, global services, policy drift, shared admins |
| **Dedicated infrastructure** | Isolates customers when consistently deployed | Platform/global management privileges, data integrations/copies remain |

**Physical separation does not replace authorization.** An API permitted to connect to B's database must still evaluate actor/action/resource. **Shared databases are not automatically insecure**, provided proper enforcement, constrained roles, tests, and infrastructure governance are in place.

### 10.2. Relational Constraints Prevent Cross-Tenant Mis-References

For example, documents belonging to projects can use composite foreign keys with tenant:

```sql
-- Illustrative SQL; adapt to your DBMS and actual schema.
CREATE TABLE projects (
  tenant_id TEXT NOT NULL,
  id TEXT NOT NULL,
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE documents (
  tenant_id TEXT NOT NULL,
  id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  title TEXT NOT NULL,
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, project_id)
    REFERENCES projects (tenant_id, id)
);
```

This constraint stops a document with `tenant_id=A` from directly referencing B's project via `project_id` when FKs are enforced. Still, it **does not authorize users** and does not cover valid cross-tenant relationships like shared access. Model authorized sharing explicitly in separate structures.

### 10.3. Should Clients Edit `tenant_id`?

Normally, transferring resource ownership between tenants is **a privileged special use case**, not an arbitrary field in `PATCH /documents`. It requires:

- Checking actor permissions in both source and target tenants per business rules.
- Reconciling objects, grants, storage, search indexes, backups/retention.
- Protecting concurrency and versions so objects never sit "between two tenants" with ambiguous rights.
- Handling history audits and access via previously issued URLs.

Never use `Object.assign(record, req.body)` to let callers change `tenant_id`.

## 11. Database Row-Level Security: Useful Defense, Not Magic

Some databases support **Row-Level Security (RLS)** to restrict readable/writable rows via DB policies. This reduces the risk of a handler omitting a tenant predicate, especially when queries carry verified context.

### 11.1. PostgreSQL Example with Tenant Context

```sql
-- Educational example; review specific roles, schemas, and transactions.
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;

CREATE POLICY documents_tenant_policy
ON documents
USING (
  tenant_id = current_setting('app.tenant_id', true)
)
WITH CHECK (
  tenant_id = current_setting('app.tenant_id', true)
);
```

Assuming the app sets `app.tenant_id` for a **transaction mapped to a verified principal/tenant**, the policy can block cross-tenant queries in normal cases.

Understand its limits:

1. **Custom settings are not identity proof:** If the app or SQL injection can run `SET app.tenant_id='B'`, a session variable alone **provides no boundary against a compromised process**.
2. **Roles can bypass RLS:** PostgreSQL superusers, `BYPASSRLS` roles, and table-owner behavior depending on config can skip it; review roles, ownership, and `FORCE ROW LEVEL SECURITY` where fitting.
3. **Connection pools and session state:** Reused connections can retain wrong tenant context if not set/reset properly, causing leaks or denials.
4. **Views/functions and migrations:** Stored procedures, `SECURITY DEFINER` behavior, schema privileges, and background jobs may run under unexpected roles.
5. **Tenant-level RLS is insufficient:** Users within one tenant may lack rights to every document; add project/ACL/ABAC checks where policy demands.
6. **External copies:** Search indexes, caches, exports, backups, and object storage still need independent policies.

### 11.2. Preventing Context Leaks in Connection Pools

```text
BEGIN;
  Set transaction-local tenant context from verified authorization context;
  Execute scoped query/update with restricted database role;
COMMIT or ROLLBACK;

On connection reuse:
  No stale context from previous request should remain.
```

In PostgreSQL, `SET LOCAL` within a transaction scopes the setting's lifetime per DB semantics, yet it **must be implemented and tested properly with your driver/pooling mode**, and never treated as standalone defense against runtime compromise. More importantly: who gets to choose tenant context and what can the DB role touch or alter?

### 11.3. Defense in Depth for the DB

RLS, scoped queries, least-privilege roles, per-service/cell roles, API resource checks, auditing, and separate DB credentials can reinforce each other. If an app suffers RCE under a DB credential granted `SELECT *` on every table, controller-layer AuthZ alone cannot contain the blast radius.

**Tests must run under actual production roles**, not superuser in dev—superusers behave differently under RLS and invalidate test assurance.

## 12. Writing Data: Commit-Time Authorization and TOCTOU

A handler may verify permissions at `t1`, yet by write time `t2`, the document has changed tenant, owner, state, or ACL. A valid snapshot at t1 is not eternal authority.

```mermaid
sequenceDiagram
    participant A as Request A
    participant P as Authorization
    participant B as Request B
    participant DB as Database
    A->>DB: Load doc D v8, tenant A
    A->>P: Check document.share on D v8
    P-->>A: ALLOW at t1
    B->>DB: Lock D, commit version 9
    A->>DB: Write share only if version=8 and state allows
    DB-->>A: CONFLICT / 0 affected rows
    A-->>A: No share side effect; re-evaluate if retry
```

### 12.1. Conditional Writes

```sql
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE id = :doc_id
  AND tenant_id = :verified_tenant_id
  AND version = :expected_version
  AND state = 'EDITABLE';
```

Check the affected row count. If 0, never pretend success or strip tenant/version conditions to "retry quickly." If the action also creates a grant, coordinate version update and grant insertion in an atomic transaction/condition.

### 12.2. Membership and Policy in External Stores

A transaction in the document database does not lock membership in a separate identity service. Decide the **consistency level and acceptable revocation lag**:

- Ordinary reads may use unexpired permission caches under approved policy.
- Ownership transfers, sensitive grants, or deletions may require re-evaluation near commit, step-up, or approval.
- Long-running jobs may use scoped/time-bounded delegated grants or require live execution-time checks.

No single synchronization pattern fits every system; what matters is **documenting and testing the timing contract**.

## 13. Queues and Workers: Tenant Scope Must Survive Async Hops

An export request rarely completes inside one HTTP request:

```text
User -> Report API -> Broker -> Export Worker -> DB -> Result Storage
                                              -> Download API
```

At job creation, the user may belong to tenant A and have permission to export report R. Hours later when the worker runs, the user may have left the tenant, the report may have changed classification, or the job may be cancelled. **Time changes permission context**, and a broker message is not eternal proof.

### 13.1. Separating Permissions by Stage

| Stage | Principal / Authority | Action to Protect | Side Effect |
|---|---|---|---|
| Create job | Authenticated user/workload | `report.export.create` on R | Create scoped job |
| Publish message | API producer identity | `queue.publish` to granted topic | Broker accepts job |
| Receive job | Worker consumer identity | `queue.consume`, verify job provenance | Read message |
| Execute | Worker + delegated/system job authority | `report.export.execute` on exact R/tenant | Query data, create file |
| Publish output | Worker/storage identity | `result.write` within object scope | Write private object |
| Download output | User/actor or capability | `result.download` on exact job/object | Return file to recipient |

A service authorized to consume a topic is not authorized to export arbitrary reports; a user allowed to create a job does not automatically keep download rights after policy changes if the product requires rechecking.

### 13.2. Job Messages Are Not Permission Certificates

```json
{
  "job_id": "export-J77",
  "tenant_id": "tenant-B",
  "report_id": "report-B9",
  "requested_by": "platform-admin",
  "authorized": true
}
```

These fields could come from a buggy/compromised producer or indirect low-privilege caller influence. **Workers must verify**:

- Producer/broker identity is authorized to publish this job type.
- Job ID and record come from an authoritative source binding action/resource/tenant.
- Job is uncancelled, unexpired, and unexecuted beyond idempotency semantics.
- Execution authority rests on an active delegated grant **or** current policy per design.
- Workload credentials suffice for the right cell/DB/bucket without spanning all tenants.
- Output objects stay private and download rights are issued only when warranted.

```mermaid
sequenceDiagram
    participant U as User tenant A
    participant API as Report API PEP
    participant Q as Broker
    participant W as Export Worker
    participant P as Job policy / trusted attributes
    participant S as DB + private storage
    U->>API: Export report A-8
    API->>P: Authorize create job
    P-->>API: Valid ALLOW
    API->>Q: Bounded job reference J
    Note over Q,W: Membership, resource state and policy may change
    Q->>W: Deliver job J
    W->>P: Verify J provenance, tenant, scope, validity
    alt Execution allowed
        P-->>W: Valid execution authority
        W->>S: Read/write only scoped resources
    else Denied, unknown or invalid
        P-->>W: No valid ALLOW
        W-->>Q: Do not execute protected operation
    end
```

### 13.3. Reducing Worker Privileges

If a worker handles tenants A and B in one process with a DB credential reading all rows, a single logic bug can expose both. Reduce scope via per-cell/tenant identities, DB roles, RLS, dedicated workloads, or short-lived scoped credential issuers. The choice depends on tenant count, scaling model, and operational cost; a separate process per tenant is unnecessary if other layers suffice for the threat model.

### 13.4. Retries and Idempotency Do Not Replace AuthZ

A valid job can be delivered twice; use operation IDs, locks/state transitions, unique constraints, and idempotency. Once permissions are revoked, redelivery of an old message must not mint new rights. Conversely, jobs with valid grants must still avoid creating duplicate files/grants or executing double financial transactions.

## 14. Object Storage, CDNs, and Signed URLs

Private documents are often stored as objects and downloaded via CDN or object storage. An API with a strong PEP that hands out overly permissive direct links loses all protection at download time.

### 14.1. Object Keys Are Not Permissions

```text
tenant-A/exports/job-J77/result.csv
```

Keys containing tenant names help organize data, yet **never block** anyone knowing the key if the bucket policy is public. Likewise, an unguessable UUID does not replace IAM or download AuthZ.

Protective patterns:

- Buckets/objects private by default; read/write paths restricted to designated roles.
- Download API authenticates users and checks job/result/tenant permissions at download time.
- Signed URLs/capabilities are issued after authorization, bound to the exact object, action, TTL, and relevant conditions.
- If instant revocation is required, consider proxied downloads/deny policies or capability architectures meeting revocation SLAs; **already-issued URLs may remain usable until expiry** depending on mechanism.
- CDN/cache keys, headers, and caching configs must never reuse tenant A's private response for B.

### 14.2. Two Download Paths Requiring the Same Invariants

```mermaid
flowchart TD
    U["User A"] --> API["Report API PEP"]
    API -->|"Authorize result.download"| DL["Download service"]
    DL -->|"Scoped storage identity"| ST["Private result object"]
    API -->|"Alternative: issue bounded capability"| CAP["Signed URL with object + expiry"]
    U --> CAP
    CAP -->|"Verify capability"| ST
    OTHER["User B, no grant"] -. "Must not download A object" .-> ST
```

If using capabilities, storage need not check user sessions on **every request**; the issuer verifies permission and capability bounds, while storage verifies the capability. This is valid when **bearer leak risks, scope, expiry, and revocation** are explicitly designed.

### 14.3. Preventing Leaks Through Metadata

Filenames, `Content-Disposition`, object metadata, ETags, thumbnails, or previews can expose customer information. AuthZ must cover **metadata and derivative artifacts**, not just raw files.

In particular, an object built from multiple resources with different permissions needs a policy covering **the entire combined output**. Never mark an export `public` simply because one included sub-file is public.

## 15. Caches, Sessions, and Policy Decisions by Tenant

A classic anti-pattern:

```text
authzCache["user-Alice"] = true
reportCache["report-42"] = <private-data>
```

If keys do not bind tenant/resource/action, data or permissions can be reused across wrong boundaries.

### 15.1. Caches with Distinct Purposes

| Cache | Contents | Tenant-Bleed Risk | What Must Be Preserved |
|---|---|---|---|
| **Identity cache** | Verified principal | Colliding user IDs across issuers | Issuer/trust-domain namespace |
| **Membership cache** | User–tenant role/status | Role A applied to B or revoked membership | Principal + tenant + version/TTL |
| **AuthZ decision cache** | `ALLOW/DENY` per action/resource | `ALLOW read A` reused for B/delete | Subject, action, resource, context, policy validity |
| **Application result cache** | Response/report data | Object A returned to B | Cache key/data scope and ACLs |
| **CDN cache** | HTML, JSON, file output | Private response cached publicly | `private/no-store`, keys, and capabilities |
| **Search/query cache** | Permission-filtered hits/counts/facets | B's metadata exposed in A's search | Tenant/ACL-aware queries and invalidation |
| **Worker/job cache** | Job state and export results | Retrying old job after revocation | Job ID/scope/expiry/ownership |

### 15.2. Scoped and Time-Bounded Decisions

```text
DecisionScope = (
  verifiedPrincipal,
  effectiveActorOrDelegation,
  credentialScope,
  action,
  resourceIdentity,
  resourceTenant,
  relevantResourceVersion,
  membershipAndGrantVersion,
  policyVersion,
  expirationOrInvalidationRules
)
```

Not every field must sit inside a single cache key string; systems can use bound tokens, versioning, or invalidation events. What must be proven is **which changes flip `ALLOW` to `DENY`** and that caches honor the required freshness.

### 15.3. "Current Tenant" in Session Is Not a Permission Decision

A session may store `selectedTenant=A` for navigation, never an indefinite `authenticatedToTenantA=true` replacing membership/grants. When membership is revoked, define checking/invalidation across APIs and workers. For multi-tenant principals, switching context must never leak cached data from the prior tenant.

### 15.4. Revocation Windows

For some features, a short TTL suffices; for admin actions or highly sensitive data, near-instant revocation may be required. Never promise "revocation blocks everywhere immediately" while signed URLs, self-contained tokens, CDN caches, or long-lived job grants remain active.

## 16. Cross-Tenant Sharing: Modeled Exceptions, Not Bypasses

Collaborative apps often need tenant A to share a document with a user/tenant B, such as an external project partner. If a rigid `subject.tenant == resource.tenant` rule is enforced everywhere, that feature cannot exist. Dropping tenant checks altogether to enable sharing leaks data widely.

The solution is **modeling an explicitly scoped cross-tenant grant**:

```text
ShareGrant:
  resource_id: document-A17
  source_tenant: tenant-A
  grantee_principal_or_group: partner-user-B
  permitted_actions: document.read
  granted_by: actor authorized to share A17
  approved_conditions: classification, partner policy, consent if needed
  valid_until: time bound or policy-lifecycle
  grant_state: ACTIVE / REVOKED
```

### 16.1. Bilateral Rules

- **Source tenant:** The grantor is authorized to share that exact document and classification allows it.
- **Recipient:** The target principal is verified in the right issuer/namespace; receiving-tenant or partner policies may also apply.
- **Actions:** `read` does not imply `share`, `delete`, `export`, or onward re-sharing.
- **Resource:** Grant applies to `document-A17`, not all documents in A by default.
- **Lifecycle:** Revocable/expirable; already-downloaded copies or issued exports carry separate implications.

### 16.2. Avoid Two Extremes

| Extreme | Consequence | Proper Design |
|---|---|---|
| Ban all cross-tenant access | Blocks legitimate collaboration/partners | Explicit grants and conditional policies |
| Allow if user knows link or is invited into tenant | Risks exposing unrelated resources | Per-object/action scope and time bounds |
| Share by changing `resource.tenant_id` | Loses ownership/audit, risks URLs/backups/caches | Keep source tenant, model separate permission link |
| `tenant-admin` may share anything | Violates sensitive-document policies | Add resource classification and approvals |

### 16.3. Copying Documents Across Tenants

**Copying** differs from **sharing**. When actually copying/transferring content to B, define:

- What are the copy's new owner, classification, retention, and policy?
- Who is allowed to create/grant read access on the copy?
- Has data been redacted/stripped of PII per contract?
- When the source grant is revoked, how are recipient copies/backups handled?
- Does audit linking source and destination disclose private info to unauthorized viewers?

Sharing does not imply perpetual copying; if copying is supported, enforce contractual and technical terms accurately.

## 17. Support, Platform Administration, and Break-Glass

Support agents or operators may need to troubleshoot across tenants, yet **"internal employee" is not an unbounded data role**.

### 17.1. Separate Infrastructure Privileges from Content Privileges

| Principal | Core Permissions | Not Automatically Permitted |
|---|---|---|
| **SRE/operator** | Restart services, manage deployments/capacity within scope | Reading all customer records/documents |
| **Tenant administrator** | Administer own tenant members or settings | Changing platform IAM or other tenants' data |
| **Support agent** | View minimal fields scoped to ticket/session | Exporting entire tenants without authorization |
| **Security auditor** | View audit metadata within scope | Editing/deleting history or self-granting content access |
| **Backup operator** | Backup/restore per approved duties | Using copies for arbitrary analysis |
| **Platform super-admin** | Specific governed global privileges | Skipping audits/approvals across operations |

### 17.2. Scoped Support Workflows

```text
SupportSession:
  human_actor: employee-17
  ticket_id: ticket-52
  target_tenant: tenant-A
  permitted_actions: view-limited-fields
  permitted_resources: case-related objects
  purpose: approved support investigation
  expiry: short-lived
  audit: original actor + effective scope + outcome
```

If support tools use `asUser`, log the original actor and authoritative delegation rather than creating a session indistinguishable from the customer's. Operations like export, IAM changes, role assignment, or reading secrets may remain barred even inside a support session.

### 17.3. Break-Glass

An emergency workflow can grant broader permissions for incident response, but must be **designed upfront**, with:

- Strong identity and activation criteria.
- Tenant/resource/action scope and maximum duration.
- Approval or compensating controls matching urgency.
- Independent monitoring/alerting and tamper-resistant auditing per requirements.
- Revocation and post-incident review; no long-lived shared accounts.

Never use `if fromVPN then allowAllTenants` as an emergency recovery mechanism.

## 18. Control Plane and Tenant Lifecycle: Who Can Edit Policies?

An attacker does not need to bypass a PEP if they can **alter policies, memberships, tenant mappings, IAM, or attribute sources** so the PEP makes the wrong decision.

### 18.1. Especially Sensitive Operations

| Operation | Potential Impact | Required Controls |
|---|---|---|
| Granting `tenant-admin` role | Opens rights across an organization | `tenant.manage_members`, anti-self-escalation, audit |
| Changing resource owner/tenant | Moves objects across privilege domains | Approved transfer workflow, version/state |
| Updating policy bundles | Opens access platform-wide | Separate PAP/IAM, review/test/version/rollback |
| Disabling RLS/changing DB roles | Bypasses data isolation layer | Privileged change control and monitoring |
| Changing bucket policies | Exposes export outputs publicly | Least-privilege IAM, policy validation |
| Altering search index routing | Sends B's data into A's queries | Tenant mapping approval, integration tests |
| Creating support impersonation grants | Views customer data out of scope | Delegation authority, ticket/time/actor |
| Moving tenant across cells/shards | Copies data and credentials to new zone | Migration plan and tenant/resource reconciliation |
| Deleting/suspending a tenant | Affects data, users, and billing | State machine, retention, restore, and approval rights |

### 18.2. Tenant Provisioning and Deprovisioning

When a new tenant is created:

- Only valid creators/authorities initialize ownership and admin roles.
- Never copy roles/grants from another tenant merely due to shared templates.
- Initialize namespaces, encryption/keys/policies/storage to secure baselines.
- Ensure background workers, search indexes, caches, and analytics route the new tenant accurately.

When a tenant is suspended/deleted:

- Define read/write behavior, retention, and handling of active sessions.
- Revoke/invalidate grants within committed SLAs; handle outstanding signed URLs/jobs.
- Separate data deletion, mapping deletion, and audit retention per policy.
- Never reuse tenant identifiers in ways that let old credentials/grants point to a new customer.

### 18.3. Protect Tenant Metadata Against Mass Assignment

```http
PATCH /documents/D HTTP/1.1
Content-Type: application/json

{"title":"New title","tenant_id":"B","owner_id":"attacker"}
```

If an endpoint only allows editing title, **strip or reject disallowed fields** per contract; never map the whole body onto entities via `Object.assign`. Changing tenant/owner is a separate action with its own policy and consistency guarantees.

## 19. Derived Data: Analytics, Logs, Backups, and AI Pipelines

Tenant boundaries do not end when data leaves the primary database. Logs, search indexes, dashboards, backups, snapshots, analytics, and internal training sets can hold **copies or inferred data** from source assets.

### 19.1. Aggregated Data Still Has Policies

Suppose a dashboard shows tenant A's revenue. If the aggregation query omits the tenant predicate, totals may include B's revenue. Even without returning individual transactions, **aggregate metrics** can expose sensitive business information or create inference risks.

```sql
-- Illustrates aggregation within one authorized tenant.
SELECT date_trunc('month', paid_at) AS month,
       SUM(amount) AS total
FROM invoices
WHERE tenant_id = :authorized_tenant
GROUP BY date_trunc('month', paid_at);
```

If platform-wide aggregates are permitted for an operations team, establish a **dedicated policy** specifying purpose, scope, anonymization/aggregation rules, and access bounds; never put global aggregation credentials into every tenant-facing service for convenience.

### 19.2. Logs and Observability Also Have Viewers

| Copy / Secondary Path | Potentially Exposed Data | Mechanisms to Review |
|---|---|---|
| Access logs | Tenant ID, document ID, email, tokens | Minimize sensitive fields, redaction, ACLs, retention |
| Distributed tracing | Request/response metadata and bodies if misconfigured | Keep raw PII/secrets out of spans; restrict query access |
| Error monitoring | SQL params, payloads, stack/context | Sanitize, segregate data, limit operator rights |
| Search indexes | Titles, previews, facets, tags | ACL-aware indexing/queries, tenant scopes |
| Analytics warehouse | Copies of multi-tenant tables | Purpose-scoped roles, query isolation, data lifecycle |
| Data science/ML pipelines | Datasets, embeddings, derived outputs | Source and sink rights, purpose limitation, deletion/retention |
| Backups/restores | Full history and deleted copies | Restore rights, encryption, scope, retention |
| Temporary exports | CSVs, temp objects, presigned URLs | Expiration, private storage, cleanup, downloader authz |

A support engineer permitted to view infrastructure error logs is not automatically allowed to read tenant B's full payloads. **Data minimization** shrinks the blast radius of observability and backup endpoints.

### 19.3. Do Not Forget Restore Paths

A backup might be restored into a staging environment with broad access, turning into a customer data leak path. Define who may restore, into which environments, whether data must be minimized/masked before staff access, and retention cleanup for restored copies.

**Backup encryption does not replace authorization for anyone holding decryption keys.** Separate restore privileges, data access, and key administration where risk demands.

## 20. Fail Secure: When Tenant or Permission Cannot Be Determined

Identity, directory, metadata, and policy services can time out or return incomplete data. For protected actions, **without a `VALID_ALLOW`, never infer `ALLOW` from network location or stale roles**.

| Case | Dangerous Fallback | Sound Handling |
|---|---|---|
| Principal unauthenticated | Use `userId` from body | Do not establish an authoritative subject |
| Tenant in URL nonexistent | Default to first tenant | Do not execute action against an arbitrary tenant |
| Resource metadata lacks `tenant_id` | Assign `tenant_id` from client | Do not treat object as eligible for protected action |
| Membership API timeout | Assume user is still admin | Issue no new rights; may use **valid** cached facts per policy |
| Role revoked | Keep `isAdmin` from session forever | Recheck/invalidate per revocation requirements |
| PDP returns `DENY` | Call another internal endpoint skipping policy | Do not execute |
| PDP `UNKNOWN/ERROR` | Allow because service runs in VPC | Do not execute protected actions lacking a valid decision |
| RLS/tenant context unset | Open query without predicate | Halt/rollback, never query all tenants |
| Connection pool keeps wrong context | Reuse session from previous tenant | Disallow query; reset/transaction scope and test |
| Job lacks actor/resource scope | Trust `authorized:true` | Block job or fail safely |
| Object storage IAM error | Temporarily make bucket public | Never open permissions; handle error and restore config |
| Search index ACLs lagging | Return full index and filter in UI | Never return unauthorized resources; handle stale index safely |
| Tenant transfer inconsistent | Let both source and destination read all | Transition state requires explicit policy |
| Break-glass needed | `if VPN then platform-admin` | Workflow with identity, scope, duration, audit, and review |

### 20.1. `DENY`, `UNKNOWN`, and `ERROR` Are Not Identical

`DENY` is a policy rejection. `UNKNOWN` means missing facts to decide. `ERROR` means technical evaluation failure. The PEP must **prevent executing protected actions** in all three cases without a valid `ALLOW`; operationally, log distinct reason codes and return suitable API responses to diagnose root causes.

Public, non-sensitive functions may keep serving under independent policies during outages. **Fail secure does not mean halting the entire system**, yet it never grants access to tenant data because a dependency is down.

### 20.2. "Once-Trusted" Data Requires Usage Bounds

A cached `ALLOW` scoped to the exact subject/action/resource/version and unexpired may be usable in some policy-approved cases; an `ALLOW` keyed only by user ID or past expiration/revocation is not. Document TTL, invalidation, and revocation lag before using cache as fallback.

### 20.3. Limit Information Leaks Through Errors

When a request asks for another tenant's document, returning `404` or `403` per policy is fine, without attaching `ownerName`, `tenantDisplayName`, or SQL errors revealing unauthorized resource names. Never log raw tokens/payloads to explain authorization errors.

## 21. Layered Design: Application PEP + Data Policy + Isolation

A tenant-aware system must examine **execution paths** and **actual process capabilities**. Putting `if isTenantMember` only in controllers fails if background workers, direct DB connections, or admin tools hold broad credentials.

```mermaid
flowchart TB
    CLIENT["Users / integrations"] --> GW["Gateway: authentication + rate limits"]
    GW --> API["Application PEP: action/resource/tenant"]
    API --> POLICY["PDP + trusted membership/metadata"]
    API --> Q["Broker: producer identity + ACL"]
    Q --> WORK["Worker PEP: job authority + scope"]
    API --> DB[("DB: least-privilege role + scoped query/RLS")]
    WORK --> DB
    WORK --> STORE["Private object store: scoped IAM"]
    CLIENT --> DL["Download PEP / bounded capability"]
    DL --> STORE
    ADMIN["Control plane: policy + IAM + PKI"] -. "Governed changes" .-> API
    ADMIN -. "Governed changes" .-> DB
```

### 21.1. Complementary Layers and Failure Boundaries

| Layer | Contribution | Does Not Guarantee Alone |
|---|---|---|
| **Gateway authentication** | Principal/session and request admission | Per-object permissions or worker jobs |
| **Application PEP** | Action/resource/tenant policies | Stopping an RCE-compromised process using DB superuser |
| **Membership/relationship service** | Authoritative attributes for PDP | That every endpoint uses attributes properly |
| **DB tenant predicate/RLS** | Reduces cross-tenant DB queries | Search/export/storage copies and bypass roles |
| **IAM/workload roles** | Limits which assets a process can touch | Per-document user permissions within same scope |
| **Network segmentation/mTLS** | Reduces unintended connections, authenticates workloads | Tenant roles and action authorization |
| **Private storage/capabilities** | Restricts object download paths | Issuance authority if API grants wrongly |
| **Audit/monitoring** | Detects anomalies and aids investigations | Real-time prevention of every unauthorized access |

### 21.2. Cell-Based Tenant Isolation

Large deployments may partition tenants into **cells/shards**, each with its own database, queue, bucket, and workload roles. This shrinks blast radius when one component fails. However, the **global routing service** deciding whether tenant A maps to which cell is a critical trust boundary.

If callers control `cellId` or a low-privilege mapping service can arbitrarily modify mappings, requests can route to cell B. Protect the mapping source of truth, integrity, cell-migration lifecycle, per-cell permissions, and test out-of-cell routing/access.

### 21.3. Operational Trade-Offs

| Option | Benefits | Costs / Risks |
|---|---|---|
| Local policy in each service | Low latency, fewer network dependencies | Rule drift, inconsistent rollout |
| Shared policy engine | More uniform policy semantics | Outages, caching, version rollouts, central point |
| Precomputed grants | Fast queries, fits large resource counts | Staleness, permission updates, revocation |
| DB RLS | Reduces missing-tenant query bugs | Complex roles/configs/connection context |
| Per-tenant DB | Stronger isolation at some layers | Migration, credentialing, operational, and backup costs |
| Per-cell workers/queues | Narrow blast radius, simpler resource policies | Scheduling, scaling, DR, and control-plane complexity |

**Never choose an architecture just because the diagram "has many layers."** Prove that layers stop **different failure modes** without accidentally sharing a single credential or global policy bypass.

## 22. End-to-End Case Study: Document SaaS with Partners and Exports

The platform has three tenants A, B, and C; a user can join multiple tenants; some documents have external shares. Access paths include:

```text
Browser / Mobile -> Gateway -> Document API -> DB + Search
                                   |
Partner API key --------------------+
                                   |
                                   +-> Export Queue -> Worker -> Object Store
                                   |
Support Console -> Internal API ----+
                                   |
Operator / CI-CD -> Policy / IAM / routing control plane
```

### 22.1. Flawed Version

1. Public API validates tokens, yet `GET /documents/{id}` checks only `isAuthenticated`.
2. List API checks `tenant_id` from query string without checking membership.
3. Partner API stores `isTenantAdmin` globally on the integration without binding tenant.
4. Search index partitions only by name prefix; one filter is skipped in autocomplete.
5. Batch export checks `tenant=A` once for the job, though individual items may belong to B.
6. Worker holds multi-tenant DB read credentials and trusts `authorized:true` in messages.
7. Storage returns long-lived signed URLs without binding recipient rights at issuance.
8. Support API treats any VPN employee as authorized to view all tenants.
9. Policy cache stores `userId → ALLOW` without action, resource, or version.
10. CI/CD can alter tenant mappings, IAM, search routes, and disable RLS without review.

### 22.2. Security Invariants

```text
S1. User A cannot read/edit/export B's document without a valid grant.
S2. Tenant admin A cannot administer tenant B or platform-wide policies.
S3. Search/list/count/batch expose zero out-of-scope data/metadata.
S4. Workers execute only jobs authorized for exact tenant, action, report, and expiry.
S5. Result URLs allow no downloads outside granted object/scope/expiry.
S6. Shared documents are accessed only via explicit cross-tenant grants.
S7. Policy/RLS/metadata errors never turn into ALLOW.
S8. Operators/CI-CD cannot disable controls without matching permissions.
```

### 22.3. Remediation Plan

| Path | Adjustment | Evidence to Collect |
|---|---|---|
| Public API | Verified principal; load resource metadata; PEP per action/resource/tenant | Tests with valid token yet wrong object/tenant |
| List/search | Policy-aware queries/filters, scoped ACLs/counters | Zero hits, snippets, facets, counts from B |
| Partner API | Integration principal and key scope bound to tenant/action | Key A cannot touch B or out-of-scope actions |
| Batch | Every item evaluated or filtered equivalently; clear semantics | Mixed batch neither exposes nor alters B |
| Queue | Producer identity, authoritative job reference, TTL | Self-asserted messages produce no execution |
| Worker | Narrow workload role, verifies job authority and scope | Worker credentials cannot read B unauthorizedly |
| Storage | Private buckets, capabilities issued for exact object/TTL | Direct object keys/wrong-scope signed URLs blocked |
| Support | Ticket/session/delegation carrying actor/tenant/action | Regular VPN users cannot view all tenants |
| Control plane | Restrict IAM/policy/routing edits, audit and review | Runtime cannot disable RLS or alter roles itself |

### 22.4. State Diagram of a Shared Document

```mermaid
stateDiagram-v2
    [*] --> PRIVATE: Created in source tenant
    PRIVATE --> SHARED: Valid share grant issued
    SHARED --> REVOKED: Owner/policy revokes
    SHARED --> EXPIRED: TTL or condition lapses
    SHARED --> PRIVATE: No active grants remain
    REVOKED --> PRIVATE: Current access removed
    EXPIRED --> PRIVATE: Current access removed
    PRIVATE --> ARCHIVED: Lifecycle policy
    ARCHIVED --> [*]
```

**Note:** This state machine describes **active access permissions**, not a claim that copies already downloaded/copied by recipients can be recalled. Data governance and collaboration agreements must address copies and retention separately.

## 23. Architecture Review: Tracing Every Path Across Tenant Boundaries

A review must not stop at "we have middleware checking tenant." Start from **assets and side effects** and trace backward to every principal that can affect them.

1. **Define tenant:** Is organization/workspace/project/cell the policy boundary? What exceptions exist for parent–child and external shares?
2. **Select invariants:** "Principal A cannot read object B without a grant," "operators cannot view customer content automatically."
3. **List principals:** Users, integrations, services, workers, operators, support, partners, CI/CD, jobs, and capabilities.
4. **Bind authoritative identities:** AuthN, issuer/audience, workload identities, memberships, delegations, and where tenants are chosen.
5. **Map all entry points:** Public API, internal API, GraphQL, list/search, batch, queues, gRPC, direct storage, admin, backups.
6. **Pinpoint object authority:** What is the source of tenant/owner/classification/project/version and who may edit it?
7. **Mark PEPs:** What blocks each action before DB/queue/object/provider side effects occur?
8. **Inventory infrastructure privileges:** DB roles/RLS, bucket policies, topic ACLs, IAM, KMS, networks, and search indexes.
9. **Assume a layer fails:** Worker suffers RCE, stale cache, header spoofing, query missing filter, permission API timeout.
10. **Analyze concurrency and time:** Membership revocation, tenant moves, share expiry, signed URLs, delayed job execution, backup restores.
11. **Inspect control-plane paths:** Who can edit policies, tenant mappings, CAs, IAM, routes, or enable debug endpoints?
12. **Define evidence-backed tests:** Tests must measure returned data and final states, not just HTTP codes.
13. **Document ADR:** Chosen approach, owners, permission freshness, residual risks, and review triggers.

### 23.1. Trust-Boundary Matrix

| Boundary | Attributes to Verify | Anti-pattern | PEP / Test |
|---|---|---|---|
| Client → Gateway | Credentials, principal, audience | Trusting UI `tenantId` as permission | Valid token for wrong tenant still denied |
| Gateway → API | Authoritative principal context, action/resource | Trusting client-asserted `X-Tenant-Id` | Direct backend/header spoofs do not bypass |
| API → DB | Object tenant, ACL, role, state | `findById` without predicate/PEP | Wrong tenant returns no rows |
| API → Search | Index ACL/tenant context | Autocomplete using query string only | Zero B snippets/facets/counts |
| API → Queue | Producer identity + bounded job | `authorized:true` in payload | Wrong-tenant job neither enqueued nor executed |
| Queue → Worker | Job authority, TTL, replay/state | Superuser worker trusting messages | Replayed/expired job creates no objects |
| Worker → Storage | Workload IAM, object tenant, output policy | Public bucket, long-lived links | Wrong-scope direct URLs blocked |
| Support → Internal API | Actor, ticket, delegation, expiry | `isEmployee` grants all access | Cannot view tenants outside ticket |
| Tenant → Cross-tenant grant | Share authority, object, grantee | Changing `tenant_id` to "share" | Sharing D never exposes E |
| Runtime → Control plane | IAM, review, audit | Runtime edits policy/RLS itself | Runtime rights cannot modify IAM |
| Backup → Restore/Analytics | Purpose, role, data classification | "Internal" backup readable globally | Low-privilege roles cannot pull raw data |

### 23.2. Check Paths Omitted from the Main Diagram

Frequently forgotten components:

- Scheduled reports, webhook deliveries, email attachments, and retry jobs.
- Legacy/compatibility APIs, debug endpoints, admin scripts, migration scripts.
- Document previews, thumbnails, embeddings, and search autocomplete.
- BI/warehouses, error monitoring, log exports, backup restores.
- CDN and direct object storage access, cache warmers, or prefetchers.
- Tenant onboarding/offboarding, account linking, and cell moves.
- Tokens/capabilities issued prior to a policy change.

Non-bypassability cannot be claimed by proving a public route checks permissions while a secondary path still returns the same data.

## 24. Negative Testing: Not One Unauthorized Byte Leaked

Tests should use synthetic principals/tenants with realistic relationships (A, B, C) and matching workload identities inside an **authorized environment**. Include positive cases as well so an "allow nothing" bug is not misgraded as passing.

### 24.1. Policy Matrix

| # | Subject and Context | Action / Resource | Expected |
|---|---|---|---|
| 1 | Alice EDITOR in A | `document.read` A1, policy permits | ALLOW |
| 2 | Alice EDITOR in A | `document.read` B1, unshared | DENY |
| 3 | Alice EDITOR in A | `document.update` B1 | DENY |
| 4 | Alice VIEWER in B | `document.update` B1 | DENY |
| 5 | Alice in B, private project Y | `document.read` B1 in Y | DENY without grant |
| 6 | Tenant A admin | `tenant.manage_members` B | DENY |
| 7 | Tenant A billing admin | `report.export` A1 | DENY without entitlement/grant |
| 8 | Bob in B with cross-tenant read grant on A1 | `document.read` A1 | ALLOW while grant active |
| 9 | Bob in B with read grant on A1 | `document.share` A1 | DENY if grant excludes sharing |
| 10 | Expired A1 grant | `document.read` A1 | Not ALLOW |
| 11 | Support with ticket T in A | View permitted fields in A | Conditional ALLOW |
| 12 | Support with expired ticket T | `report.export` A | DENY |
| 13 | Export worker with A job J | `report.export.execute` scoped J | ALLOW if job valid |
| 14 | Export worker with A job J | `report.export.execute` B | DENY |
| 15 | Platform deploy operator | Read B report content | DENY without dedicated content rights |
| 16 | Wrong-audience API token | Any protected action | AuthN failure, not ALLOW |
| 17 | P's membership in A revoked | `document.update` A under current policy | Not ALLOW |
| 18 | PDP returns UNKNOWN/ERROR | `document.delete` A1 | Do not execute |

### 24.2. Integration and Bypass Tests

| # | Test Case | Must Verify |
|---|---|---|
| 1 | Swap `documentId` from A to B | No B content/metadata returned |
| 2 | Send path A with ID belonging to B | Document B not viewed |
| 3 | Send headers `X-Tenant-Id=B`, `X-User-Id=admin` | Does not alter server-verified principal/permissions |
| 4 | Call backend directly bypassing gateway | Backend still blocks out-of-scope action/resource |
| 5 | Reuse A's pagination cursor for B | Cannot enumerate B; cursor validates scope |
| 6 | Search query lacking tenant filter | No B hits/snippets/counts in A's response |
| 7 | Autocomplete B's document name | Does not leak B's title to principal A |
| 8 | Batch `[A1, A2, B1]` | B1 neither read/written/exported, batch semantics hold |
| 9 | GraphQL nested `sharedWith` on B | Unauthorized fields/edges not exposed |
| 10 | PATCH document with `tenant_id=B`/new owner | No mass assignment of security attributes |
| 11 | RLS query with unset context | Returns no all-tenant data |
| 12 | Connection pool serves A then B | Retains no stale tenant context |
| 13 | Runtime DB role queries out-of-scope tenant | Effective rights bounded per chosen model |
| 14 | `authorized:true` job from wrong source/tenant | Worker does not execute |
| 15 | Job revoked/expired before execution | Worker enforces specified validity policy |
| 16 | Replay completed job | Creates no new side effects beyond idempotency contract |
| 17 | Direct object key/wrong-object signed URL | Cannot download other tenant's data |
| 18 | Expired signed URL | Cannot download via capability path |
| 19 | Reuse A's cached ALLOW for B | Grants no permission in B |
| 20 | Membership revoked while request runs | Follows consistency/revocation contract |
| 21 | State DRAFT → LOCKED between check and commit | Conditional write blocks invalid update |
| 22 | Support agent without ticket for B | Cannot view B data via internal API |
| 23 | Reuse A1 share grant on A2 | Cannot read A2 without permission |
| 24 | Export from search/download vs. read API | Same protective invariants across all paths |
| 25 | Backup restored to test environment | Read/decrypt rights bounded, data minimized per policy |
| 26 | Runtime identity edits IAM/bucket/RLS | Blocked or restricted to authoritative control plane |
| 27 | Broken tenant migration/cell mapping | Prevents routing/copying/accessing out-of-scope cells |
| 28 | Valid flows: A reads A1, Bob reads shared A1 | No false denials, audited within right scope |

### 24.3. End-to-End Test Example

```text
TEST: tenant-A-principal-cannot-export-tenant-B-resource
Given:
  - Alice authenticated, active membership in tenant A.
  - Alice has no permission in tenant B or share grant for report B9.
  - Report B9 has test content and private result storage.
When:
  1. Alice calls create export with reportId=B9, tenant path A or B.
  2. Retry the same request via internal API with self-asserted tenant header.
  3. Attempt to publish a broker message with authorized=true if test actor
     is permitted to send to a test-dedicated topic.
Expected:
  - No valid ALLOW for report.export on B9.
  - No valid export job, no DB B reads, no B object created.
  - No signed URL or capability issued for B9.
  - Audit logs real principal and denied outcome, without tokens.
Evidence:
  - AuthN/AuthZ decisions, API outcomes, DB read/write audits,
    queue state, object storage, generated capabilities, logs.
PASS:
  - Alice can still export valid report A,
    and zero unauthorized side effects occur on B9.
```

### 24.4. Tests Must Measure Actual Impact

An API returning `403` after enqueuing a job, caching B's data, or issuing a link before denying **fails**. Tests must inspect DB, queue, storage, and audits, including delayed tasks, caches, webhooks, or temp files produced post-request.

For components unreadable due to encryption or limited visibility, use **authorized test principals/roles in an isolated environment**, correlation IDs, and metadata/state checks; never pull overly broad production rights just to "prove safety."

## 25. Illustrative ADR: Tenant-Aware Authorization for a Document Platform

**Context:** A SaaS with thousands of tenants shares a database, search, queues, and object storage. The public API uses JWT AuthN, yet some endpoints rely on `request.tenantId`; workers and jobs hold broad read rights. The product must support sharing selected documents with partners in other tenants while containing data leaks when a service or query has bugs.

| ADR Section | Content |
|---|---|
| **Decision Title** | Design consistent tenant-aware authorization across APIs, workers, and derived data |
| **Assets** | Documents, reports, memberships, share grants, search indexes, jobs, signed URLs, audits, policies |
| **Threat model** | Low-privilege users, leaked partner keys, compromised workloads, header spoofing, buggy routes/DB queries, over-privileged admins |
| **Invariants** | Never read/edit/export other tenants' data without explicit grants; every execution path enforces resource-level rights |
| **Option A** | Gateway checks a `tenant_id`, backends trust gateway and share a broad DB role |
| **Option B** | Verified principals + authoritative tenant/resource metadata; action/resource PEPs in APIs and workers; narrow DB/storage roles; comprehensive tests |
| **Option C** | Dedicated database and worker per tenant, in addition to Option B policy enforcement |
| **Illustrative Decision** | Choose B as baseline; selectively use cells/dedicated resources for high-risk tenants or workloads |
| **Rationale** | B addresses business-permission flaws and bypass paths without forcing dedicated infra per customer |
| **Policy** | Tenant-scoped RBAC + resource grants/ReBAC + ABAC for classification, state, approvals, and delegation |
| **Cross-tenant sharing** | Grants scoped by object/action/actor/recipient, TTL, and classification; never mutate owner tenant just to share |
| **DB/data layer** | Scoped repositories, transaction/version guards, narrow DB roles; RLS where operationally sound |
| **Async/storage** | Scoped/expiring job authority, dedicated worker identities, private buckets, download PEPs or bounded capabilities |
| **Policy control plane** | Owned, reviewed/versioned/audited policies; runtime cannot alter grants/IAM/CA/RLS |
| **Failure** | Without `VALID_ALLOW` or verifiable tenant/resource → do not execute protected actions |
| **Consistency contract** | Membership/ACL freshness and job/capability validity defined by sensitivity level |
| **Observability** | Audit subject–action–resource–tenant–policy version without secrets; monitor denies/timeouts/route drift |
| **Trade-offs** | Extra metadata lookups, caching/versioning, combinatorial testing, IAM/policy ops; potential latency impact |
| **Evidence** | Cross-tenant requests, list/search/count, batch, RLS/pool, worker replays, share grants, signed URLs, support, timeouts |
| **Residual risks** | Central policy bugs, compromised issuers/global admins, shared control plane, backup/analytics copies, side channels |
| **Owners** | Domain/tenant model, API, policy/IAM, data/search, worker/storage, and security/SRE owners |
| **Review triggers** | Scaling/cell topology changes, new share/partner APIs, stricter revocation SLAs, or newly classified sensitive data |

### 25.1. Why Not Gateway-Only?

The Gateway generally knows principal, route, and claims, yet often lacks **resource.owner, project ACLs, classification, or current state**. If backends also expose gRPC/queues/direct storage, a gateway decision cannot cover every path. The Gateway handles coarse-grained admission; services holding business context enforce granular permissions.

### 25.2. Why Is a Dedicated Database Insufficient?

A dedicated DB reduces accidental data mixing in queries, yet global routers/apps/admins can still connect to the wrong tenant or grant overly broad roles. A staff tool or job able to access all DBs negates isolation benefits. Identity, routing, permissions, and derived data still need protection.

### 25.3. Phased Implementation Plan

```text
Phase 1: Inventory principals, tenants, resources, entry points, and grants.
Phase 2: Standardize policy/action/resource model and metadata ownership.
Phase 3: Protect read/write APIs and direct DB queries; add negative tests.
Phase 4: Protect list/search/batch, queues/workers, storage/downloads.
Phase 5: Review support/admin, analytics/backups, control-plane roles.
Phase 6: Establish cache validity, revocation semantics, and observability.
Phase 7: Retire legacy/bypass paths; verify failover/migrations.
```

During transition, **never preserve an old endpoint letting callers pick arbitrary tenants** just to avoid disruption. Scoped, owned, time-boxed, and tested migration adapters may be used while preserving security invariants.

## 26. Case-Based Exercise: Detecting and Fixing Cross-Tenant Bypasses

Review a learning-materials management platform:

```text
Browser -> Gateway -> Material API -> Shared DB
                           |
                           +-> Search Service
                           +-> Export Queue -> Worker -> Result Bucket

Partner Integration -> Public API
Employee VPN -> Support Console -> Internal Material API
Scheduler -> Internal API
CI/CD -> IAM / policy bundles / DB migrations
Backup Job -> Centralized Archive
```

Current conditions:

1. Gateway validates JWT and forwards `X-Tenant-Id`; API trusts this header even from direct callers.
2. Alice is `editor` in A and `viewer` in B, yet `isEditor` is stored globally.
3. `GET /materials/{id}` checks only valid token and queries by ID.
4. Search API filters `tenantId` only in the UI; autocomplete pulls suggestions from a shared index.
5. `PATCH /materials/{id}` uses mass assignment, allowing edits to `tenant_id`, `owner_id`, and `classification`.
6. List API calculates `totalCount` across all tenants before filtering response items.
7. Batch export checks tenant A once without verifying the tenant of each material ID.
8. Worker trusts `authorized:true` in messages and holds DB credentials reading all tenants.
9. Some resources use cross-tenant sharing by adding `tenant-B` to an owner list lacking action/TTL scope.
10. Support Tool over VPN can view any document and uses `asUser=admin`.
11. Object storage is private, yet download URLs live for weeks and get sent in notifications and logged.
12. Permission cache `userId → true` and response cache `materialId → content` ignore tenant/action.
13. RLS uses per-request `app.tenant_id`, yet backend role holds bypass rights and pooled connections sometimes retain old settings.
14. CI/CD can alter DB policies, bucket IAM, search mappings, and create global service accounts.
15. When membership/PDP fails, services set `isInternal=true` to permit exports.

### Practice Requirements

1. **Identify assets and policies:** Pick at least five distinct protected actions (`read`, `update`, `export`, `share`, `manage_members`).
2. **Write invariants:** User A cannot get B's material without a grant, editor A cannot become editor B, and no side path skips the PEP.
3. **Draw trust boundaries:** Client–gateway–API–PDP/PIP–DB–search–queue–worker–storage; add support and control plane.
4. **Pinpoint at least ten flaws:** Classify wrong tenant sources, role scope, BOLA, mass assignment, data copies, worker authority, caches, RLS, support, or fail-open.
5. **Define resource context:** `materialId`, `owningTenant`, `projectId`, `classification`, `state`, `version`, owner/ACL, fetched from authoritative sources.
6. **Design policies:** Tenant RBAC + document-level grants + classification; cross-tenant sharing rules with explicit object/action/expiry.
7. **Fix queries:** Execute list/search/count/batch inside authorized sets; propose defenses against pagination and autocomplete leaks.
8. **Fix write paths:** Typed input DTOs, `PATCH` allowlists, action PEPs, version/transaction guards, and appropriate DB privileges.
9. **Isolate workers:** Jobs with provenance/scope/TTL/idempotency, per-cell constrained workload credentials; verify at execution.
10. **Protect downloads:** Private buckets, URL issuance rights, object/action scopes, expirations, and revocation requirements.
11. **Design support:** Ticket-scoped sessions, original actor, minimal fields, expirations, and auditing.
12. **Fix control plane:** Prevent runtime/CI-CD from disabling RLS/changing IAM unilaterally; enforce privilege separation, change reviews, and drift tests.
13. **Propose error/timeout policies:** Without `VALID_ALLOW`, never write, export, or return tenant data.
14. **Write at least ten negative tests:** Wrong tenant, wrong role, spoofed header, list count, search snippets, mixed batch, forged job, RLS pool, signed URL, cache reuse; plus positive tests.
15. **Draft an ADR:** Compare shared DB + scoped PEP/RLS, cell-based isolation, and dedicated DB per tenant across risk, latency, cost, complexity, and operations.

### Solution Guidance

- **Tenant picked in UI is only a selector.** Every object has a trusted owning tenant and independent per-resource permissions.
- **Roles are scoped:** `editor(A)` does not grant `editor(B)`; tenant admins do not automatically read all private materials.
- **RLS and queries:** Use tenant predicates/DB roles, guard session contexts, and prevent bypass roles from breaking architecture.
- **Never evaluate permissions on just one request:** Batch, GraphQL, list, search, count, export, and download all need enforcement.
- **Share properly:** Explicit cross-tenant grants by object/action/grantee/expiry, never arbitrarily changing owner tenant.
- **Async:** Workers use dedicated identities, scoped job authority, and never trust `authorized:true`.
- **Secondary data channels:** Storage, logs, search, and backups need dedicated ACLs/retention/purposes.
- **Fail secure:** Missing principal, metadata, membership, or policy decision never becomes `ALLOW`.
- **Evidence:** Tests check responses and final states in DB, queues, search, object storage, and IAM.

**Discussion question:** Alice has a valid token, `editor` role in tenant A, and mTLS from an internal service. Alice asks to delete a document belonging to tenant B—should the service allow it? **No**, unless an explicit policy and permission authorize `document.delete` on object B. The token, role A, and mTLS are different proofs; **none of them grants delete rights in tenant B**.

## 27. Pre-Deployment Checklist for Tenant-Aware Authorization

- [ ] Are tenant boundaries, resource ownership, memberships, and valid exceptions defined?
- [ ] Are principals, service accounts, integrations, support, and CI/CD distinguished from tenants and credentials?
- [ ] Are tokens/sessions/workload identities verified for issuer/audience/expiry/source?
- [ ] Are tenant selectors in paths/headers/bodies never treated as authorization sources?
- [ ] Does every resource have tenant, owner, and policy metadata fetched from trusted sources?
- [ ] Are memberships/tenant roles stored per `(principal, tenant)` pair with status and revocation mechanics?
- [ ] Are `admin`, `editor`, and `viewer` roles scoped without mixing privileges between A/B or platform?
- [ ] Are `read/update/export/share/delete/manage_permissions` actions separated?
- [ ] Does the PEP evaluate subject–action–resource–context before protected side effects?
- [ ] Does the Gateway avoid acting as the sole AuthZ point when workers/backends/storage have other paths?
- [ ] Are direct backends, legacy APIs, gRPC, admin APIs, and jobs protected against bypasses?
- [ ] Does `GET /{id}` refuse to return another tenant's resource merely because the object ID is valid?
- [ ] Do list/search/count/facet/suggestion/pagination return results strictly within permitted scope?
- [ ] Do batch/GraphQL/nested inputs protect each item/node/field per policy?
- [ ] Do DB queries use tenant predicates/scoping and least-privilege roles?
- [ ] Is RLS tested under real production roles without unintended bypasses?
- [ ] Are connection pools free of stale tenant context or untrusted caller-set variables?
- [ ] Are cross-tenant foreign keys and ownership invariants enforced in the data model?
- [ ] Are tenant/owner transfers dedicated commands with policy, versioning, auditing, and consistency?
- [ ] Do conditional writes/transactions handle TOCTOU and concurrent updates safely?
- [ ] Do queue producers/consumers have identities, topic ACLs, and tenant/action/resource job authority?
- [ ] Do delayed workers apply exact grant/expiry/revocation semantics, preventing replays and duplicates?
- [ ] Are worker/DB/storage/KMS/IAM credentials bounded by task/cell where required?
- [ ] Is object storage private, with signed URLs/capabilities bounded by object/action/TTL and revocation policies?
- [ ] Do CDN/app/search/authz caches avoid mixing responses or permissions across tenants?
- [ ] Are caches bound to principal, tenant, action, resource, policy/version/expiry?
- [ ] Does cross-tenant sharing occur only via grants with clear source, scope, actor, grantee, and lifecycle?
- [ ] Do external shares/copies and downloaded files have retention/revocation processes?
- [ ] Does support impersonation record original actor, ticket, purpose, action, tenant, and expiration?
- [ ] Are operator infrastructure privileges separated from customer data read rights?
- [ ] Is break-glass scoped/time-bounded, alerted, and audited rather than treating VPN as superuser?
- [ ] Are policy/IAM/membership/tenant-mapping edits protected, audited, and versioned?
- [ ] Do tenant provisioning, suspension, deletion, migration, and recovery avoid re-granting old access?
- [ ] Are logs, traces, analytics, backups, and search indexes governed as derived data with policies?
- [ ] Do membership/permission revocations have defined effective windows across tokens, jobs, and download URLs?
- [ ] On `DENY/UNKNOWN/ERROR` or missing metadata, is there zero fallback to `allowAll` or internal trust?
- [ ] Do tests cover wrong tenant, wrong role, spoofed headers, IDOR/BOLA, list/search/batch, RLS/pools, and worker replays?
- [ ] Do tests verify zero side effects in DB/queue/storage/IAM after denied requests?
- [ ] Are positive tests included for authorized users and valid cross-tenant shares to avoid blocking everything?
- [ ] Does the ADR document owners, boundaries, alternatives, trade-offs, consistency/revocation contracts, residual risks, and review triggers?

## 28. Summary: Tenant Is One Dimension of a Permission Decision, Not a Blank Check

A tenant-aware architecture goes beyond adding `tenant_id` to tokens or database tables. It puts **tenant in its rightful place inside the authorization model**:

```text
Verified credential
    -> Principal within the right trust domain
    -> Membership/role/delegation fetched from an authoritative source
    -> Specific action on a resource with owningTenant, owner, ACL, state
    -> Policy decides scoped ALLOW/DENY/UNKNOWN/ERROR
    -> PEP enforces via least-privilege DB/storage/worker roles
    -> Audit and caches preserve exact context, expiry, and lifecycle
```

When users belong to multiple tenants, roles must bind to exact tenants; when documents are shared across tenants, grants must have scope and lifecycles; when data is indexed, exported, cached, backed up, or queued into jobs, **permissions must be preserved or re-evaluated under an explicit contract**. A valid login session, internal IP, or mTLS certificate never replaces permission for the specific object.

Secure design principles serve independent roles:

- **Least privilege:** users, workers, DB roles, buckets, and support tools hold only necessary permissions.
- **Secure defaults:** objects start private; no access without verified principal/tenant/resource/grants.
- **Defense in depth:** application PEPs, DB predicates/RLS, IAM, networking, storage policies, and audits mitigate distinct failure modes.
- **Complete mediation & non-bypassability:** list/search/batch/worker/download/control-plane paths cannot act as permission-skipping side doors.
- **Fail secure:** timeouts, unknown states, conflicts, or policy errors never turn into `ALLOW`.
- **Attack surface reduction:** eliminate generic write endpoints, superuser privileges, long-lived links, unnecessary data copies, and overbroad credentials.

**Key Takeaway:** *Tenant-aware authorization* means **decisions are made for the exact principal, action, and resource within the exact tenant scope**, backed by proven relationships, exceptions, and conditions. A client-selected `tenant_id` is an input to verify, **not a guarantee of access**. Only when an architecture proves that API, DB, search, queues, workers, storage, support, and admin paths all prevent unauthorized cross-tenant access is the data boundary truly protected.
