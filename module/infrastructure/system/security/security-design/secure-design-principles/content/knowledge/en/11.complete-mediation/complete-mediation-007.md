# Checking at the Service and Repository Layers

## Learning Objectives

After completing this lesson, you will be able to:

1. Explain the **complete mediation** principle: every access to sensitive resources must pass through an appropriate authorization decision, not merely be checked at login or at a first endpoint.
2. Distinguish responsibilities of the **HTTP/API layer**, **service/application layer**, **repository/data access layer**, and **database** when enforcing authentication and authorization.
3. Design read, edit, delete, search, and batch APIs so permissions on **action, resource, tenant, and current state** are checked completely.
4. Identify control-bypass paths: direct repository calls, background workers, caches, exports, signed URLs, admin endpoints, unscoped tenant queries, and **TOCTOU** flaws.
5. Apply conditional queries, tenant scoping, database constraints where appropriate, and negative tests to reduce authorization bugs.
6. Evaluate trade-offs across multi-layer checks, performance, consistency, and resilience while documenting architectural decisions.

## 1. The Problem: Checking Once Is Not Enough for Every Access

A document management application exposes `GET /documents/:id`. The gateway authenticates the user token and forwards the request to the Document Service. If the service fetches the record by `documentId` without checking **whether the caller is permitted to read that document**, a logged-in user can still guess another organization's document IDs and view unauthorized data.

Another scenario: a document-update endpoint performs full authorization checks. Later, the team adds bulk export, and a worker executes `SELECT * FROM documents` using a database account with broad privileges. The new export path bypasses all authorization logic implemented in the older endpoint.

The **complete mediation** principle reminds us that a system must not infer “previously checked means subsequent accesses are implicitly allowed.” **Every access path and every significant operation** must be governed according to the context and resource it actually touches.

> **Core question:** Whether a request goes through the main API, a background job, an admin tool, a cache, or a repository, is there any path retrieving or modifying sensitive resources without enforcing the corresponding authorization policy?

A practical system does not necessarily have to call a **remote authorization service for every SQL statement**. What must be achieved is that every security-relevant access faces **effective enforcement**: potentially combining service-layer checks with resource/tenant-scoped queries, database policies, credential privileges, and checks at data distribution points.

## 2. What Is Complete Mediation, and What Is It Not?

**Complete mediation** is the principle that every action accessing a protected object must be evaluated by an authoritative access control mechanism. A past check must never turn into an **indefinite free pass** for other actions or resources.

In a layered architecture, complete mediation aligns closely with:

- **Least privilege:** granting only the actions and resources genuinely needed.
- **Fail securely:** without sufficient evidence or when permissions cannot be decided, grant no new access.
- **Secure defaults:** new resources default to private; new endpoints never default to public.
- **Defense in depth:** a missing check in a service does not easily turn into an out-of-scope data query.
- **Trust boundaries:** every place accepting data or requests from a less-trusted zone authenticates and constrains privileges appropriately.
- **Separation of duties:** a data-reading workload cannot modify its own grant policies or database account.

### 2.1. Easily Misunderstood Cases

| Misconception | Issue | Better design |
| --- | --- | --- |
| “Gateway already authenticated, so service just trusts user ID.” | Authentication does not decide document permissions | Service verifies trusted identity context and evaluates object permissions |
| “Just hide the edit button in the UI.” | Clients can call APIs directly | Permissions are enforced at API/service and data layers |
| “Checked permissions when enqueueing the job.” | Permissions or document state can change before worker runs | Define re-check policies and per-job/resource grants at execution time |
| “Having a `tenantId` predicate in one endpoint is enough.” | Other endpoints, exports, or new queries may omit the predicate | Build data-access APIs taking mandatory scope and test all paths |
| “RLS always blocks every access.” | Bypass/owner roles, wrong context, or direct DB credentials can weaken RLS | Configure roles, context, and effective privileges; verify inside DB |
| “Cache holds data from an authorized API, so skip checking next time.” | Cache keys, ACLs, tenants, and permissions can change | Control permissions at retrieval and distribution; define invalidation strategy |

## 3. Responsibilities of Each Layer

In a multi-tenant document management API, layers play distinct roles:

| Layer | Primary responsibility | What never to trust implicitly |
| --- | --- | --- |
| **Gateway / authentication** | Verify identity proof, reject malformed requests, limit origins/traffic | A valid token does not imply permission on all documents |
| **Controller / API handler** | Validate input, route, obtain principal from verified source | Never take client-sent `userId`, `role`, `tenantId` as authority |
| **Service / use case** | Make business decisions on action, resource, state, and actor; coordinate mutations | Never permit merely because the repository returned data |
| **Repository / data access** | Enforce data scope in queries; never expose global access functions on normal paths | Never use tenantless `findById(id)` in multi-tenant contexts |
| **Database / storage** | Account privileges, transactions, constraints, RLS, or data partitioning where suitable | Never assume the application account needs all privileges |
| **Background job / integration** | Use dedicated identity, job scope, and check permissions/conditions at execution time | Never treat queue metadata as self-proving authority |

Checks in the service and repository serve **complementary purposes**, rather than duplicating identical expressions:

- **Service** understands *who is permitted to perform which action in which business situation*. For example, only the owner or an authorized editor may export an unpublished document.
- **Repository** constrains *which records may be read or modified* by tenant, ID, and defined conditions; reducing the risk that a query forgetting a predicate exposes another organization.

If both service and repository run in the same process with an all-powerful DB credential, those two layers are especially effective against **ordinary programming bugs**, yet **are not fully independent against an attacker capable of arbitrary code execution in the process**. Under stronger threat models, add DB role boundaries, properly configured RLS, data partitioning, or a dedicated data-access service.

## 4. Request Flow and Decision Points

```mermaid
flowchart LR
    U["Untrusted User / Client"]
    G["Gateway<br/>AuthN, rate limit"]
    C["API Controller<br/>validate input"]
    S["Document Service<br/>action / resource policy"]
    R["Document Repository<br/>tenant/resource scoped query"]
    DB[("Database<br/>roles, RLS/constraints when used")]
    A[("Audit<br/>separate privileges")]
    U --> G --> C --> S --> R --> DB
    S -. "Permission decision events" .-> A
    DB -. "Controlled mutations" .-> A
```

A document read flow might be:

1. Gateway or API authenticates the request under the chosen method; principal **is constructed from server-verified proof**.
2. Controller validates `documentId` format, refusing client-asserted `tenantId` or permissions.
3. Service retrieves data within the **principal's tenant scope**, applying ownership, sharing, state, and `document:read` policies.
4. Repository forces all use-case data queries through the verified scope; the database enforces account privileges and remaining constraints.
5. Only after permission is granted does data enter the response; logs/audits omit unnecessary content or credentials.

Controllers must not arbitrarily bypass the service and call generic repository methods to “optimize” a new endpoint.

### 4.1. Finding the True Resource Boundaries

Boundaries go beyond **HTTP requests**. Also inspect:

- Attachments stored in object storage.
- Search results or multi-document lists.
- CSV/PDF export data and export download signed URLs.
- Data streams pushed over WebSocket or SSE.
- Background workers reading documents after queuing delays.
- Cache copies that could be returned to the wrong tenant.
- Admin endpoints, maintenance CLIs, batch migrations, scheduled jobs, and integrations.

All of these can touch the **same asset** through different technical paths.

## 5. Design Foundation: Principal and Scope Must Be Trusted

To avoid each function rebuilding identification logic, a system can construct a single `VerifiedPrincipal` object at the authentication boundary and pass it down to services and repositories.

```ts
type VerifiedPrincipal = {
  userId: string;
  tenantId: string;
  roles: ReadonlyArray<string>;
};

type DocumentAction = "document:read" | "document:edit" | "document:delete";

// Only trusted authentication middleware creates VerifiedPrincipal.
// Never instantiate principal from req.body or query string.
```

This is a **descriptive data type**, not a cryptographic guarantee. In TypeScript, clients or application code could still construct an object shaped like `VerifiedPrincipal`. Trust comes from **the principal construction path and runtime boundaries**, not the type name.

If another service calls the API, verify **workload identity** or designed delegation proof; never trust `X-User-Id` or `X-Tenant-Id` headers sent by arbitrary clients. Setting headers has value only when a trusted gateway strips client-sent headers, resets them from verified proof, and connects to a protected backend.

### 5.1. Do Not Mix Identity with Permissions

A principal may belong to tenant A yet not automatically be allowed to read all tenant A data. Conversely, a user might have a document from another tenant shared with them via a valid workflow. That sharing policy must be modeled **explicitly**, never solved by removing all tenant filters.

Separate into:

- **Ownership scope:** which tenant and version the document belongs to.
- **Subject:** who the verified user/service is.
- **Action:** read, edit, delete, export, share, or administer.
- **Relationships/rules:** owner, project member, share grant, lifetime, and state.
- **Context:** organization, time, additional auth requirements, or legal conditions.

## 6. TypeScript Example: Service Policy Combined with Scoped Repository

Suppose documents belong to exactly one tenant and current requirements do not support cross-tenant sharing. The repository is designed to **omit bare ID-only lookup methods** for normal use cases.

```ts
type DocumentRecord = {
  id: string;
  tenantId: string;
  ownerUserId: string;
  visibility: "private" | "tenant";
  status: "draft" | "published";
  content: string;
};

interface DocumentRepository {
  findInTenant(tenantId: string, documentId: string):
    Promise<DocumentRecord | null>;
}

interface DocumentPolicy {
  canRead(principal: VerifiedPrincipal, doc: DocumentRecord):
    Promise<boolean>;
}

async function readDocument(
  principal: VerifiedPrincipal,
  documentId: string,
  repository: DocumentRepository,
  policy: DocumentPolicy
): Promise<DocumentRecord> {
  if (!principal.userId || !principal.tenantId) {
    throw new UnauthorizedError();
  }

  const doc = await repository.findInTenant(
    principal.tenantId,
    documentId
  );
  if (!doc) {
    throw new NotFoundError();
  }

  if (!(await policy.canRead(principal, doc))) {
    // NotFound can be used to limit revealing resource existence;
    // choose response behavior consistent with API policy.
    throw new NotFoundError();
  }

  return doc;
}
```

**Properties of the example:**

- Query binds `tenantId` and `documentId`; a tenant A user cannot fetch a tenant B record simply by swapping IDs.
- Service policy checks rules `tenantId` alone cannot fully express: ownership, state, share rights, action.
- No `catch` branch turns policy failures into `ALLOW`.
- If business models add cross-tenant sharing, build explicit queries/grants for shared documents; never loosen the common method into a global `findById`.

**Limitations:** Two functions—repository and policy—in the same process are not two strictly independent boundaries. If the application process suffers code execution and the DB credential is overly broad, an attacker can query the DB directly. Evaluate actual data isolation and DB privileges.

### 6.1. Repository Queries Must Include Scope

Illustrative SQL example (parameters safely bound via database driver, never string-concatenated from input):

```sql
SELECT id, tenant_id, owner_user_id, visibility, status, content
FROM documents
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id
LIMIT 1;
```

The two parameters must not share the same trust origin:

- `:document_id` comes from the request and is merely the **requested resource identifier**.
- `:verified_tenant_id` comes from verified identity context, not a client-asserted `tenantId` field.

Putting `tenant_id` into the query avoids loading out-of-scope documents before the service applies policy. It also reduces the chance of leaking object existence in error branches.

## 7. Check Both Edit Permissions and Current Data Conditions

Reading data differs from modifying data. For updates, a common problem is:

1. Service reads the document.
2. Service checks that the caller is allowed to edit.
3. Another request revokes permission or transitions the document to a locked state.
4. The first request still updates the record because it relies on a **stale authorization decision**.

This is a form of **time-of-check to time-of-use (TOCTOU)**. Complete mediation requires considering consistency between **the moment of permission decision and the moment of mutation**.

### 7.1. Use Conditions Inside the Update Operation

Illustrative example of an update restricted to the owner of a `draft` record in the right tenant:

```sql
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND owner_user_id = :verified_user_id
  AND status = 'draft'
  AND version = :expected_version
RETURNING id, version;
```

The query enforces multiple predicates **at write time**, rather than relying solely on initial checks. If no row is returned, the service must not assume update success; the document might not exist, changed state, have a stale version, or lack permission.

The example assumes a simple “owner may edit draft” rule. In real systems, policies may span memberships, grants, tenant status, and multiple tables. That requires a transaction or appropriate data mechanism to preserve consistency between reading permission conditions and updating; **simply adding a tenant predicate to UPDATE does not solve every TOCTOU**.

### 7.2. When to Use Transactions or Locks?

| Scenario | Risk | Options to consider |
| --- | --- | --- |
| Edit title based on record version | Overwriting concurrent edits | Optimistic locking with `version` |
| Permission depends on revocable membership | Membership changes post-check | Transactions and suitable isolation level; policy enforced inside operation |
| Moving assets between two tenants | Inconsistent read/write | Transactions, constraints, and transfer action approval |
| Deducting balance or quota limit | Two requests exceed limit due to race | Atomic updates/locks and DB invariants |
| Writing external files post-check | Permission changes or out-of-transaction op | Scoped/time-bound grants, object-store checks, consistency handling |

**Note:** Transactions do not create authorization automatically. They provide consistency tools; rules on **who may do what** must still be written accurately and enforced at usage points.

## 8. Repositories Must Not Become Uncontrolled “Backdoors”

A service might expose methods:

```text
GET /documents/:id          -> DocumentService.read()
PUT /documents/:id          -> DocumentService.update()
POST /documents/export      -> ExportService.export()
POST /admin/reindex         -> MaintenanceService.reindex()
Queue: generate-preview     -> PreviewWorker.run()
```

If `DocumentService.read()` checks permissions while `ExportService.export()` or `PreviewWorker.run()` calls a repository “find all” method directly with broad credentials, complete mediation breaks.

### 8.1. Design Constrained Repository Interfaces

Rather than exposing generic `findAll()`, `findById()`, `deleteById()` across the application, consider interfaces expressing **usage scope**:

- `findInTenant(verifiedTenantId, documentId)`
- `listVisibleInTenant(verifiedTenantId, filters, page)`
- `updateDraftIfOwned(principalScope, documentId, expectedVersion, patch)`
- `deleteIfAuthorizedScope(scope, documentId)`
- `findForApprovedExport(exportGrant, pagination)`

Interfaces can accept `TenantScope` or `ExportScope` objects to reduce passing raw strings by mistake, yet those objects must be constructed via trusted verification paths; **renaming types does not replace authentication/authorization**.

### 8.2. Separate High-Privilege Maintenance Paths

Some legitimate operations need system-wide scope, such as data migrations, recovery, or corrupt-data detection. They must not casually share the same interfaces and credentials as user requests.

Use separate job identities and execution paths, controlling **who can trigger them, affected resources, lifetimes, batch scope, and audits**. Global maintenance privileges must be managed exceptions, never repository defaults.

## 9. Database Row-Level Security: Useful Defense Layer with Caveats

In supporting DBMSs, **Row-Level Security (RLS)** can prevent applications from accidentally accessing rows of other tenants if policies and identities are configured properly.

Illustrative PostgreSQL example assuming each request has a trusted tenant context set within a transaction:

```sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_documents_policy
ON documents
USING (
  tenant_id = current_setting('app.tenant_id', true)
)
WITH CHECK (
  tenant_id = current_setting('app.tenant_id', true)
);
```

The example assumes `tenant_id` is a text column and `app.tenant_id` is properly set before querying; adapt data types, roles, privileges, and policies to your system. When the setting is absent, comparing with `NULL` does not yield `TRUE`, matching zero rows under policy.

**Do not treat this example as a complete tenant isolation system.** Specifically:

1. PostgreSQL has special roles like superusers, `BYPASSRLS` roles, and table owners that may not be subject to RLS normally. Verify the exact account used by the app, table ownership, and require `FORCE ROW LEVEL SECURITY` where appropriate.
2. If an application process can freely set `app.tenant_id` to any value and run arbitrary SQL, an attacker compromising the process can switch tenant contexts. This RLS primarily protects against **omitted filter bugs in code**, not automatically against every RCE case.
3. With connection pooling, tenant context must be set in trusted **transaction/request scope** and never leak to subsequent requests. Never let a connection keep the previous user's tenant.
4. Policies must cover SELECT, INSERT, UPDATE, DELETE, default behaviors, constraints, and maintenance-path privileges.
5. Privileged queries or roles used for migrations must be managed separately and audited.

If the threat model demands stronger isolation against compromised services, consider per-tenant database roles/credentials, data partitioning, separate policy-enforcing data services, or other boundaries. Complexity and performance trade-offs must be evaluated.

## 10. Lists, Search, Exports, and Bulk Operations

Checking per-document permissions on detail views while omitting permission filtering in lists and search is a common architectural bug.

### 10.1. Lists and Search

Search can expose titles, metadata, snippets, or record counts even when the detail API blocks reading contents. Scope and authorization policies must be enforced at the **query layer or search service** before returning results.

Incorrect example:

```ts
// Wrong: searches globally and returns raw data.
async function unsafeSearch(term: string) {
  return searchIndex.search({ term });
}
```

Design direction:

```ts
async function searchDocuments(
  principal: VerifiedPrincipal,
  term: string,
  search: ScopedSearchIndex
) {
  if (!principal.tenantId || !principal.userId) {
    throw new UnauthorizedError();
  }

  // Search layer must verify active scope;
  // this filter is not a client-defined string.
  return search.searchVisibleTo({
    tenantId: principal.tenantId,
    userId: principal.userId,
    term,
    limit: 50
  });
}
```

This is **pseudocode**: `searchVisibleTo` must actually enforce policies at the index or a trusted data layer. If a user is permitted to view only a subset of documents within a tenant, tenant filtering alone **is not enough**. Indexes can also lag behind permission changes; define refresh rules, re-checking at distribution time, or acceptable lag bounds.

### 10.2. Bulk Operations

One request may contain 100 `documentId` values. Never check permissions on the first record and implicitly allow operating on the whole list.

Business choices include:

- **All-or-nothing:** execute only if every item is permitted and satisfies conditions; avoid unexpected partial updates.
- **Partial success:** process valid items, returning per-item outcomes without exposing data on unauthorized resources.

Whichever model is chosen, check **each object or an equivalently enforced scope**, apply tenant scope in queries, and handle permission/state changes mid-execution.

### 10.3. Exports and Downloads

Data export is typically higher risk than viewing a single record because large volumes can be read. Check:

- Who may create export jobs, within what scope and maximum quantity?
- Does the job re-check permissions at start and per batch read?
- Can the exported output contain out-of-scope tenants/documents?
- Who may download results, for how long; can download links leak?
- When permissions or jobs are revoked, does the system stop releasing new data?

A signed URL protects only according to the **URL's scope/TTL**; it does not update itself when user permissions are revoked. If rapid revocation is required, check at the delivery point or add an appropriate invalidation mechanism. Data already downloaded cannot be “revoked” by locking future URLs.

## 11. Background Jobs and Message Queues: Check Where Operations Execute

A job may be queued while a user still holds permission, yet processed hours later after role changes. Or a worker may hold credentials reading all data, even though the payload names one `tenantId`.

```mermaid
sequenceDiagram
    participant U as User
    participant API as Document API
    participant Q as Queue
    participant W as Export Worker
    participant AUTH as Policy / Grant Service
    participant DB as Scoped Data Store

    U->>API: Request document export
    API->>API: Authenticate and verify job creation permission
    API->>Q: Job ID + recorded scope
    W->>Q: Claim job with workload identity
    W->>AUTH: Verify job and request scoped grant
    AUTH->>AUTH: Check job status/permissions/policy
    AUTH-->>W: Scoped grant by object, action, and TTL
    W->>DB: Read data using grant/scope
    DB->>DB: Enforce scope and permission state
    DB-->>W: Permitted data or denial
```

**Architectural points needing explicit decisions:**

1. Are permissions “locked in” at enqueue time or re-evaluated at processing time? Choose based on business nature and sensitivity, never implicitly.
2. Should the worker have access to read all documents when valid jobs request only a small subset?
3. When a job is canceled, can issuing new grants be stopped and active grants invalidated in acceptable time?
4. If a job runs long and memberships change, are checkpoints or per-batch grants needed?
5. If the policy service is unavailable, may the worker proceed with sensitive operations?

A legitimately authorized job need not necessarily be canceled simply because a browser session ended; it may hold **job-specific business authority**. However, that authority must have explicit scope, lifetime, conditions, and audits, rather than copying raw user credentials into a queue for indefinite reuse.

## 12. Caches, Sessions, and Stale Authorization Decisions

Complete mediation does not mean “never cache,” it means caches must not turn old decisions into unbounded new permissions.

### 12.1. Cache Layers to Examine

| Cache | Risk | Controls to consider |
| --- | --- | --- |
| **Data cache** | Keying only by `documentId` serves tenant B's data to tenant A | Key/scope by tenant and object properly; AuthZ before returning |
| **Policy result cache** | ACL revoked, yet `ALLOW` remains active | Short TTL, invalidation, policy version, lag limits |
| **Search index** | Index retains old data post-permission change | Query scoping and/or re-check before delivery |
| **CDN / reverse proxy** | Private responses cached publicly | Proper Cache-Control, contextual keys, no unintended caching |
| **Session/token** | Old roles remain active after changes | Revocation/refresh and required policy checks |
| **Signed URL** | Link remains valid after creator loses access | TTL, scope, and invalidation capability per requirements |

### 12.2. Example of a Cache Key Missing Tenant

```ts
// Wrong: identical documentId can collide in non-global ID models;
// or an authorized response gets reused for an unauthorized actor.
const unsafeKey = "document:" + documentId;

// Partial illustration only: adding tenant reduces collisions,
// yet read permission on the document must still be checked before returning.
const scopedKey = "tenant:" + principal.tenantId + ":document:" + documentId;
```

If permissions within the same tenant also depend on the user, a per-tenant cache is still **insufficient** to serve contents directly to any user. Cache data and apply authorization on retrieval, or use scoped caches with proven invalidation.

## 13. Error Messages, Audits, and Avoiding Information Leakage

Authorization denial is itself a sensitive behavior:

- **401 Unauthorized** typically indicates missing or invalid authentication proof per protocol/API rules.
- **403 Forbidden** indicates the request was identified, yet the action is not permitted.
- **404 Not Found** is sometimes used to avoid revealing whether a resource exists.

Choose a **consistent** response strategy per product requirements, avoiding random discrepancies between service and repository that let callers deduce another tenant's document exists.

Logs/audits may include `subjectId`, `tenantId`, action, resource, outcome, general reason, correlation ID, and timestamp. Never log access tokens, passwords, raw secrets, or document contents. For sensitive events, the application account should not have permission to delete its own audit logs.

Not every denied request requires saving the full payload; logging excessive data also widens the exposure surface.

## 14. Fail Securely: When Policies or Repositories Return Errors

| Scenario | Safe behavior for sensitive operations | Common design flaw |
| --- | --- | --- |
| Missing verified principal | Deny before reading data | Defaulting to an `anonymous-admin` user |
| Cannot resolve tenant or resource | Deny / return appropriate error | Dropping tenant predicate so query runs |
| Policy service unresponsive | Grant no new access when unverifiable | `catch { return true; }` |
| Repository reports error | Return no data and confirm no mutation | Falling back to unscoped `findAll()` |
| Membership recently revoked | Evaluate state at enforcement time per policy | Trusting decisions from hours earlier |
| Cache miss / expired | Check permissions and reload via official path | Returning global cache without AuthZ |
| Worker receives invalid job | Halt processing, log event, do not use global credentials | Reading data anyway because job is in internal queue |
| Batch contains one unauthorized item | Apply designed all-or-nothing or partial success | Checking first item, mutating whole list |
| Data changes state inside transaction | Refuse action violating invariant | Dropping update predicates to avoid conflicts |

**It is not necessary to halt the entire system** when the authorization service fails. Public resources or features independent of that policy can keep running. However, never widen permissions on sensitive data to “maintain availability.”

## 15. Evaluating Layer Independence and Privilege Limits

Combining service and repository is important, yet we must understand **what happens if the service suffers code execution**.

| Boundary | Protects well against | Does not automatically solve |
| --- | --- | --- |
| Controller passes only `VerifiedPrincipal` | Client spoofing `userId`/`tenantId` fields | Compromised server process fabricating principals |
| Service policy | Endpoints forgetting state/ownership checks when use-case paths are designed well | Out-of-service queries or malicious code bypassing policy |
| Tenant-scoped repository | Query bugs forgetting tenant filters | Attacker using broad DB credentials directly |
| Limited DB role | Service accidentally touching unneeded tables/actions | Accessing data within that DB role's reach |
| Properly configured RLS | Ordinary SQL forgetting tenant predicates | RLS bypass roles or context set by a compromised service |
| Per-tenant partitioning/identities | Reduces blast radius on single credential leak | Key management, migrations, ops, and centralized control rights |
| Dedicated audit | Detects unauthorized access and suspicious edits | Cannot block actions immediately without enforcement |

A database account with system-wide privileges is a **concentration of risk**. Consider least privilege by function, resource, lifetime, and separation of duties. Never mistake two check calls in the same process for two completely independent mechanisms.

## 16. Negative Testing: Access Must Be Denied on Every Path

To prove complete mediation, a test matrix based on **resource, action, and entry path** is needed.

| Access path | Test scenario | Expected outcome |
| --- | --- | --- |
| `GET /documents/:id` | Tenant A user uses tenant B document ID | Returns no unauthorized content/metadata |
| `PUT /documents/:id` | User with read access lacks edit access | Record remains unchanged |
| `DELETE /documents/:id` | Non-owner sends delete request | Denied per policy |
| `GET /documents` | Search/filter for another user's private document | Absent from results and sensitive counts |
| Bulk export | List includes 1 unauthorized document | Unauthorized document excluded from export |
| Worker | Canceled job or mismatched tenant | Reads/writes no out-of-grant resources |
| Cache | User B requests data previously cached for user A | Returns no unauthorized data |
| Signed URL | Link expired or revoked per design | Storage/gateway denies |
| RLS/DB | App DB role attempts reading another tenant | Rejected by DB policy as modeled |
| Admin endpoint | Ordinary user calls admin path directly | Denied; no self-escalation |
| Policy outage | Disable policy service in test environment | No new sensitive access granted |
| TOCTOU | Revoke permission/change state while update pending | Update never violates defined conditions |

### 16.1. Testing Service and Repository Independently

In **service tests**, use fake repositories returning data to verify policy denies invalid actions properly. In **repository integration tests**, use a real database or compatible environment, create two tenants and multiple permission levels, and prove methods return no out-of-scope data even when the caller knows IDs.

In **end-to-end tests**, invoke real entry points: REST, admin, queues, exports, search, signed URLs. A unit test merely asserting `canRead()` returns `false` does not prove a new endpoint actually **calls** that function.

### 16.2. Property and Mutation Testing

A testable property:

> For every document in tenant B and every principal in tenant A lacking a valid sharing grant, ordinary read/export paths must return zero bytes of tenant B document data.

To verify tests catch flaws, intentionally remove the `tenant_id` predicate or policy check in a test branch and confirm the test **fails**. This catches false-green suites testing only the “happy path.”

Never perform unauthorized penetration testing or cause unauthorized changes outside permitted environments.

## 17. Review Process When Adding Data-Access Features

A pull request adding `POST /documents/bulk-export` should be evaluated across these steps:

1. **Assets:** which documents, metadata, attachments, and tenant data can be read or modified?
2. **Entry points:** do requests originate from clients, schedulers, jobs, CLIs, or integrations?
3. **Identity:** where are principal/service identities verified? Is any client-asserted info used as authority?
4. **Actions:** do read, edit, delete, export, or share have distinct policies?
5. **Service:** which business conditions and data states does the use case verify?
6. **Repository:** do all queries scope by required resource/tenant/conditions?
7. **Concurrent changes:** are TOCTOU controls, optimistic locking, transactions, or checkpoints needed?
8. **Secondary paths:** can search, caches, exports, webhooks, signed URLs, or workers bypass controls?
9. **Failure behavior:** if policy, DB, cache, or dependencies fail, does it become `ALLOW`?
10. **Evidence:** are positive/negative tests present at service, repository, and real APIs?

### 17.1. Security Invariants for Reviews

- Never read data outside verified tenant/grant scope.
- Never execute edit/delete actions unless permitted by service policy.
- No ordinary entry point may bypass data-access scope.
- Never infer permissions from client-supplied `role` or `tenantId`.
- When permission or data conditions cannot be verified, sensitive operations are denied.
- Critical operations must be checked at time of use with consistent transaction/job policies.

## 18. Hands-On Exercise: Finding Paths That Bypass Service Policy

### Hypothetical System

A report management platform has:

```text
HTTP:
  GET /reports/:id
    -> ReportService.read(principal, reportId)
    -> ReportRepository.findByTenantAndId(tenantId, reportId)

  POST /reports/export
    -> ExportService.createJob(principal, reportIds)
    -> Queue: { tenantId, reportIds }

WORKER:
  ExportWorker.process(job)
    -> ReportRepository.findByIds(reportIds)
    -> write CSV to object storage
    -> return 7-day signed URL

DATABASE:
  app_user has SELECT/UPDATE on all reports across all tenants

CACHE:
  key = "report:" + reportId
  no permission check when reading cache
```

**Tasks:**

1. Point out at least **four flaws or unproven safety points** related to complete mediation.
2. Redraw the authorization flow across read endpoint, export job, repository, cache, and result download path.
3. Propose a safer repository method than `findByIds(reportIds)` for a tenant-specific job; explain parameter scoping.
4. Determine when permissions need re-checking if a job sits in the queue for 12 hours and user permissions are revoked post-enqueue.
5. Write at least three negative tests, one TOCTOU test, and one positive test proving functionality still works.
6. State remaining limitations if `app_user` still has read privileges across all tenants even when all code checks properly.

### Solution Guide

**Risk points:** worker uses unscoped `findByIds`; queue payload contains `tenantId` without proving origin/delegation; creator permissions can change before processing; signed URL may outlive download permissions; cache keys only by report ID with no permission check; broad app DB role widens blast radius if service/worker is compromised.

**Alternative design:** at enqueue, API authenticates principal and checks job creation rights; system persists job record with verified scope and subject. At execution, worker uses workload identity, verifies job validity, and requests properly scoped/TTL grants. Repository queries only with tenant/resource predicates, applying policies where needed. Cache checks permissions at delivery without mixing tenants. Export download links carry lifetime/recipient/scope bounds plus sensitivity-aligned revocation strategies.

**Example tests:** tenant A user requesting export of tenant B IDs is denied or gets no out-of-scope data; job canceled before worker runs reads no documents; user A's cache returns no data to user B; update fails if document state changed post-check; valid request from authorized user still creates and downloads reports within scope.

Reducing database privileges or enabling RLS alone without service-policy checks is insufficient when users inside the same tenant hold differing permissions. **Two layers solve different parts of the same problem.**

## 19. Example Architecture Decision Record

```text
ADR-046: Complete Mediation at Document Service and Data Access

Context:
- Multi-tenant SaaS using REST, search, exports, and background workers.
- Endpoints access the same documents through multiple distinct paths.
- One unscoped query can expose data outside an organization.

Decision:
- Controllers never implicitly trust client-sent role/tenant values.
- Services check permissions by action, resource, and state.
- Repositories expose mandatory-scope APIs; global query paths
  are disallowed for ordinary requests.
- Critical mutations enforce tenant/permission/state predicates at write time
  via appropriate transactions/atomic updates.
- Background jobs carry workload identity, scope, and permission re-check rules.
- Search/cache/exports/signed URLs enforce controls at delivery points.
- DB roles/RLS/partitioning are evaluated to limit blast radius.
- Policy or data errors never default to permitting.

Trade-offs:
- Additional scope logic, tests, and handling permission changes across steps.
- Some queries and jobs must be redesigned to check properly while staying fast.

Verification:
- Every endpoint and job rejects out-of-tenant/out-of-scope access.
- Repository integration tests prove tenant scope cannot be bypassed.
- Data cannot be modified if permissions/state change before write.
- Caches, search, and exports leak no cross-tenant data.
- Policy/DB errors emit no sensitive data.

Residual risks:
- In-process checks can be bypassed if the process suffers code execution
  and the DB account is overly broad.
- Additional bounds needed on DB privileges, worker identities, networks, and auditing.
```

## 20. Pre-Deployment Checklist

- [ ] Inventoried all entry points able to read/write resources: APIs, search, exports, caches, workers, admin, integrations.
- [ ] Principal built from verified identity, never client-asserted data.
- [ ] Service decides permissions by subject, action, resource, and business state.
- [ ] Repository receives verified scope; ordinary queries always carry tenant and resource predicates.
- [ ] Cross-tenant shared documents traverse dedicated grants/rules without bypassing general filters.
- [ ] Mutations use write-time conditions or appropriate transactions/locks to prevent TOCTOU.
- [ ] Bulk operations check per-item permissions or enforce equivalent scopes.
- [ ] Search indexes, counts, snippets, metadata, and lists expose no unauthorized resources.
- [ ] Cache keys/invalidation and delivery-time checks never mix data across users/tenants.
- [ ] Background jobs have explicit enqueue/execution policies, job-scoped privileges, and time bounds.
- [ ] Signed URLs/download paths have scope, lifetimes, and revocation strategies matching requirements.
- [ ] Database privileges/roles/RLS verified against threat model, not merely role names.
- [ ] Privileged maintenance accounts separated from user request paths and audited.
- [ ] On policy, DB, or dependency failures, never fall back to global queries or `ALLOW`.
- [ ] Logs/audits record significant decisions without leaking tokens, secrets, or sensitive data.
- [ ] Negative tests executed across controller, service, repository, and end-to-end entry points.
- [ ] Tests cover races/TOCTOU, cache failures, revoked permissions, and resource state changes.
- [ ] Protection boundaries, trade-offs, and residual risks recorded in an ADR.

## 21. Self-Assessment Questions

1. Why does a valid token at the Gateway not prove a user may read a specific document?
2. How do service-layer policy checks and repository-layer scoping differ?
3. What risks does a repository exposing only `findById(id)` create in a multi-tenant system?
4. Why must TOCTOU be examined when permissions or document state can change between read and write?
5. When do transactions or conditional updates help preserve invariants?
6. Does RLS always stop a compromised application process from accessing another tenant? Why or why not?
7. Why can search indexes and result counts still leak data if only the detail API checks permissions?
8. When a worker runs a job hours after enqueue, at which moments must authorization policies be decided?
9. Why is a per-tenant cache not guaranteed to protect private documents within the same tenant?
10. If a user may export one document but not another, how must bulk export handle it?
11. Why can an unexpired signed URL become a bypass path after user permissions are revoked?
12. Which test would you use to prove a new endpoint actually invokes policy rather than merely having a `canRead` function in the codebase?

**Key takeaway:** **Complete mediation requires every access path to sensitive resources to pass through valid authorization control.** Services understand business policies across subject–action–resource; repositories restrict query data scope; databases, caches, jobs, and object storage require corresponding complementary boundaries. Evaluating permissions at time of use, handling concurrent changes, failing closed when evidence is missing, and testing unexpected access paths prevent a single new endpoint or query from breaking the entire security design.
