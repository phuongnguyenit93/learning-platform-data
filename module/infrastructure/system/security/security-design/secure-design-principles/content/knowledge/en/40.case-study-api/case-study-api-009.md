# Testing Alternate Routes

An **alternate route** is any **alternative execution path or interface** that reaches the same data, security decision, or business effect where designers typically test only the primary path. In APIs, an alternate route can be a URL alias, legacy version, nested route, different HTTP method, GraphQL resolver, bulk endpoint, internal endpoint, webhook, queue consumer, gRPC method, or direct download path from object storage.

**Testing alternate routes** is the process of discovering and exercising those paths to answer: **do all paths to the same resource enforce equivalent security invariants?** If `GET /v2/documents/{id}` blocks a tenant A user from reading tenant B's document, can `GET /v1/files/{id}`, `POST /documents/batch-read`, a GraphQL resolver, or an old signed URL still read document B? If the main API writes full audit logs, can an internal worker modify the same resource without auditing?

Within the **API Case Study** chapter of the **Secure Design Principles** module, this lesson is a hands-on case study applying **least privilege, secure defaults, defense in depth, and fail-secure error handling**, while identifying **trust boundaries**, minimizing attack surface, and evaluating architectural choices **before implementation**.

> **Proposition to prove:** never infer from "the standard API path is protected" that "the resource is protected." Test **every path capable of performing the same action**, especially legacy, rarely used, and service-to-service paths.

## Learning Objectives

After this lesson, you can:

1. Define alternate routes by **paths to resources and side effects**, not merely URLs.
2. Map entrypoints across REST, GraphQL, RPC, queues, webhooks, admin APIs, file downloads, and storage.
3. Build threat models for **Broken Object Level Authorization (BOLA/IDOR)**, Broken Function Level Authorization (BFLA), tenant isolation, confused deputy, route normalization, and policy bypasses.
4. Design tests comparing **primary and alternate routes** across principal, action, resource, and state.
5. Test paths/methods/hosts/versions/aliases, nested resources, batches, GraphQL, internal workers, direct data access, errors, and caches.
6. Observe **actual side effects**, not just HTTP status codes; catch writes occurring before authorization, leaks via artifacts, or dropped audits.
7. Propose remediation via domain-level PEPs, resource authorization, router inventories, negative tests, rollouts, and regression gates.

## 1. Opening Scenario: One Document, Many Entry Paths

A multi-tenant SaaS platform **DocFlow** serves multiple businesses (*tenants*). Each document has `document_id`, `tenant_id`, `owner_id`, state, and data classification. The new API supports:

```http
GET /api/v2/documents/doc-204
Authorization: Bearer <valid-token>
```

The API verifies that users in tenant `alpha` view only documents belonging to `alpha` unless validly shared. A test accessing tenant `beta`'s `doc-999` returns 404. The development team concludes: **tenant isolation is achieved**.

However, the system also has:

```text
GET  /api/v1/files/{id}                      # Legacy API
GET  /api/v2/projects/{projectId}/documents/{id}
POST /api/v2/documents/batch-get              # Read multiple documents
POST /graphql                                 # document(id) resolver
GET  /api/v2/documents/{id}/preview           # Preview viewer
POST /api/v2/exports                          # Create export job
GET  /api/v2/exports/{jobId}/download         # Download artifact
gRPC DocumentService.GetDocument             # Internal RPC
Queue: document.preview.requested             # Worker
Object store / CDN: result artifact           # Another access path
```

If any path fetches a document by `id` while forgetting `tenant_id` or share grants, an attacker can **bypass the primary route**. The flaw is not necessarily guessable IDs; **a random ID still does not replace authorization** once exposed through another path.

### 1.1. Hypothetical Data Model

| Entity | Tenant | Role | Resource |
|---|---|---|---|
| `alice` | `alpha` | `viewer` | Permitted to read `doc-204` in alpha |
| `bob` | `alpha` | `editor` | Permitted to edit authorized alpha documents |
| `eve` | `beta` | `viewer` | Permitted to read beta documents only |
| `doc-204` | `alpha` | `private` | Document belonging to alpha project |
| `doc-999` | `beta` | `private` | Secret test marker belonging to beta |
| `job-55` | `beta` | `export` | Beta data export artifact |

In this lesson, these values are **synthetic fixtures**, not real data. Several tests have `alice` attempt to access `doc-999` to verify zero cross-tenant leakage.

### 1.2. Why Testing Only the Primary Route Creates False Confidence

- The new route receives thorough code review, while v1 still calls the legacy repository.
- Controllers enforce guards, yet RPC services called directly by workers omit resource checks.
- Nested routes validate `projectId` yet load `documentId` without confirming it belongs to that project.
- Batch endpoints check permissions on the first item and return the entire list.
- GraphQL resolvers use DataLoaders keyed by ID and bypass field filtering.
- Preview artifacts land in CDN/object stores with out-of-policy visibility.
- A PDP-timeout fallback routes to an old handler returning unrestricted data.

**What gets tested** must be an invariant over **permissions and resources**, not a single path.

## 2. What Counts as an Alternate Route?

An alternate route is **a path that can take an attacker or caller to the same asset/side effect through a different mechanism**. Categorization prevents blind spots.

| Category | Example | Risk |
|---|---|---|
| URL alias/redirect | `/files/{id}` and `/documents/{id}` | Alias lacks middleware or redirect leaks links |
| API version | `/v1/...` and `/v2/...` | v1 retains legacy policies or default allow |
| Nested routes | `/projects/{p}/documents/{d}` | Checks project only; misses document–project relation |
| HTTP method/override | GET, HEAD, POST, configured method overrides | Guards bound to only one method |
| Query/path representation | Encoded paths, double slashes, trailing slashes, prefix rewrites | Gateway and backend parse URLs differently |
| Bulk endpoints | `batch-get`, bulk exports/updates | Checks one item yet returns/mutates whole set |
| Search/list/filter | `/search?q=...`, query by owner | Query lacks tenant/field authorization |
| GraphQL | `document(id)`, nested relations, mutations | Resolvers/DataLoaders bypass domain PEP |
| RPC/internal APIs | gRPC methods or service-to-service HTTP | Trusts internal callers unconditionally |
| Async workers/queues | Reprocessing, import/export, scheduled jobs | Omits message provenance or current permissions |
| File/storage paths | Signed URLs, CDN caches, private buckets | Direct reads succeed even when API denies |
| Admin/support tools | Back offices, impersonation, maintenance scripts | Broad privileges abused in place of users |
| Fallbacks/legacy | Rerouting when dependencies fail | Fails open or reverts to weak policies |

**A different URL is not automatically a vulnerability.** An alias routed through the same policy and authoritative data source can be safe. Testing aims to uncover **unintended security discrepancies**.

## 3. Case Study Assets, Attackers, and Trust Boundaries

### 3.1. Assets and Security Invariants

Critical assets:

- Document contents, metadata, version history, and preview files.
- Tenant–project–document–user relationships, sharing grants, and classification labels.
- Export jobs, downloadable artifacts, file download tokens or capabilities.
- Approval, deletion/sharing state, audits, and access history.
- Privileges of service accounts, API Gateways, workers, object storage, and control planes.

Documented security invariants:

1. **I1 — Identity:** every private path processes only principals or workloads authenticated under the proper audience/trust chain.
2. **I2 — Resource authorization:** every read/edit/delete/preview/export must be authorized on the **actual resource** at the appropriate time.
3. **I3 — Tenant isolation:** private tenant B data is never returned or modified by tenant A principals outside verified delegations.
4. **I4 — Parent–child integrity:** a document may be accessed under a project route only if both the project–document relation and document rights hold.
5. **I5 — State integrity:** mutations commit only when state/version match; denials or authorization failures produce zero sensitive side effects.
6. **I6 — Data minimization:** no route returns internal/PII fields beyond permissions—including previews, search, exports, and GraphQL.
7. **I7 — Auditability:** auditable actions capture evidence reflecting true actor/decision/outcome; alternate routes never silently skip auditing.
8. **I8 — Safe failure:** missing policies, identities, or resource context never become Permit; fallbacks never lower the security floor.

### 3.2. Path Model

```mermaid
flowchart TD
    USER["Client: alpha/beta"] --> EDGE["Gateway / Routing"]
    EDGE --> V2["REST v2 Controller"]
    EDGE --> V1["REST v1 Legacy"]
    EDGE --> GQL["GraphQL"]
    EDGE --> BULK["Batch / Search"]
    V2 --> DOMAIN["Document Domain / PEP"]
    V1 --> DOMAIN
    GQL --> DOMAIN
    BULK --> DOMAIN
    DOMAIN --> AUTH["Policy Decision + Ownership"]
    DOMAIN --> DB[("Tenant-scoped Database")]
    DOMAIN --> JOB[("Job + Audit Outbox")]
    JOB --> QUEUE["Authenticated Broker"]
    QUEUE --> WORKER["Preview/Export Worker"]
    WORKER --> STORE[("Private Artifact Store")]
    STORE --> DOWNLOAD["Authorized Download Gateway"]
    DOWNLOAD --> USER
    WORKER --> DOMAIN
    ADMIN["Admin/Support"] --> DOMAIN
```

This diagram illustrates an **illustrative target architecture**, not implying every system needs the exact same service count. RPC/job paths may require workload-specific policies. What matters is that **every point producing side effects or disclosing data has proper authority sources and PEPs**.

### 3.3. Non-Negotiable Boundaries

| Boundary | Traversing Data | Mandatory Checks |
|---|---|---|
| Client → Gateway | URL, method, host, token, body | Authn, normalization policy, size/rate limits |
| Gateway → API/GraphQL | Principal, route, action | Identity provenance, exact route-PEP binding |
| Controller → Repository | Resource ID, tenant, filters | Ownership, action, row-level scope |
| Domain → Queue | Job metadata, actor/delegation | Producer authn, scope, TTL, durable reference |
| Queue → Worker | Potentially replayed messages | Verified job state, provenance, policy-driven authz |
| Worker → Storage | Input/output artifacts | Least privilege, tenant scope, private outputs |
| Client → Download | Signed URL or session | Capability TTL, object scope, sharing policy |
| Admin/internal → Domain | Workload credentials, impersonation | Least privilege, audit, approval/delegation where needed |

**Internal networks and mTLS do not prove business permissions.** mTLS authenticates the workload, whereas resource authorization establishes which actions that workload may perform on which documents.

## 4. Finding Alternate Routes via "Sensitive Sinks"

A router list alone does not always expose every path to an asset. An effective approach **works backward from sensitive sinks**.

### 4.1. Starting from the Sink

For `DocumentRepository.loadDocument`, `document.update`, `ExportService.generate`, and `ObjectStore.issueSignedUrl`:

1. Find every direct and indirect caller reaching the sink.
2. Determine whether each caller is triggered via API, message, cron, admin tool, or RPC.
3. Map principal and tenant/action provenance onto each path.
4. Locate the PEP: controller, domain, target service, DB, or storage.
5. Identify **any path skipping the PEP or lacking full resource context**.
6. Write tests for every entrypoint, including rarely used paths and legacy routes.

**Do not stop upon seeing an `@Authorized` annotation.** Guards must bind at runtime and be tested against real resources. One guarded method might call another unguarded method; a consumer might hit the repository directly.

### 4.2. Coverage Matrix

| Resource / Action | Primary Route | Alternate Routes | Oracle |
|---|---|---|---|
| Document read | REST `GET /v2/documents/{id}` | REST v1, nested, GraphQL, search, RPC | Body holds no unauthorized private markers |
| Document update | REST `PATCH /v2/documents/{id}` | Bulk update, import, admin, worker | DB version and real fields unchanged on Deny |
| Preview | `GET /v2/documents/{id}/preview` | CDN/private objects, legacy thumbnails | Artifact visibility, tenant scope |
| Export | `POST /v2/exports` | v1 sync export, batch, queue replay | Job DB, file, audit, data ownership |
| Share | `POST /v2/documents/{id}/shares` | GraphQL mutations, support console | Sharing grants and events |
| Delete | `DELETE /v2/documents/{id}` | Batch delete, lifecycle workers | State version, retention, audit |

### 4.3. Counting Endpoints Does Not Measure Complete Coverage

You might have 20 HTTP routes covering 5 domain actions, or a single GraphQL endpoint leading to hundreds of resolvers and DataLoaders. Combine **route inventories, call graphs, event catalogs, gateway configs, and live tests**. Route-coverage ratios mean something only when the underlying path inventory is complete.

## 5. Router Normalization: One URL Can Be Interpreted Multiple Ways

Proxies, WAFs, gateways, frameworks, and applications can **interpret paths differently**. A route blocked at the gateway may be handled differently by the backend after decoding, normalization, or rewriting.

### 5.1. Variants to Audit

| Variant | Question |
|---|---|
| Trailing slashes | Do `/documents/204` and `/documents/204/` enforce identical guards? |
| Double slashes | Does the router normalize `//` consistently with the proxy? |
| Percent-encoding | Decoded once or multiple times? Are encoded slashes allowed? |
| Dot segments | Are `/a/../b` paths normalized prior to policy routing? |
| Case sensitivity | How are mixed-case paths and hosts handled? |
| Route prefix/rewrites | Could `/api` at the gateway rewrite cleanly onto `/internal` at the service? |
| Path parameter precedence | Could `/{id}` shadow `/search` or `/admin`? |
| Duplicate query parameters | Are two `tenantId` values parsed identically across layers? |
| Host-based routing | Are subdomains and `Host` headers verified from trusted edge? |
| Upstream headers | Can clients control `X-Original-URL` / rewrite headers? |

**Never assume every framework accepts all of these variants.** Derive test suites directly from the actual gateway/router/proxy configuration in use and test empirically rather than copying generic Internet examples.

### 5.2. Router Design Principles

- Define **one canonical interpretation** or reject ambiguous inputs before policy evaluation where appropriate.
- Align decoding/normalization across gateway and backend; no layer should "permit" simply because it sees a different path string.
- Bind security rules to **matched routes/actions post-trusted-normalization**, not just raw URL regexes.
- Explicitly reject or handle unsupported methods/hosts/routes; never fall back to public handlers.
- Test both **edge-routed paths** and **permitted direct-to-service paths in test environments** to catch wiring bypasses.

### 5.3. Limits of Status Codes

If an anomalous path returns `404`, do not immediately assume safety. Middleware might have written files or mutated the database before the final router returned 404. For sensitive actions, observe **side effects, audits, and storage**, not just responses.

## 6. Testing HTTP Methods and Method Overrides

HTTP methods carry distinct semantics. An API may use GET/HEAD for reads, POST/PATCH for mutations, DELETE for deletions, and OPTIONS for browser preflight. Risk arises when guards bind to one method while the same handler remains reachable via another method or override mechanism.

### 6.1. What to Verify

1. Private resource GET has authz; does corresponding HEAD avoid leaking info or triggering unintended side effects?
2. OPTIONS returns CORS metadata per policy and is **never** treated as an authentication or authorization path.
3. Unsupported methods are properly rejected; fallback routes never invoke sensitive handlers.
4. If the framework supports header/form method overrides, where are overrides enabled and enforced?
5. When proxies rewrite methods, do guards and handlers agree on the **effective action**?
6. Can GET/HEAD be abused to perform out-of-semantics mutations or leak sensitive files via redirects?

**CORS does not replace authorization.** Restricting browsers from reading cross-origin responses does not stop direct non-browser API calls. Nor does a successful OPTIONS preflight grant permission to underlying data or actions.

### 6.2. Testing by Action, Not Just Method

| Action | Alternate Methods / Paths | Guarantee |
|---|---|---|
| Read private document | GET, HEAD, preview, search | Zero out-of-scope content or metadata leaked |
| Update document | PATCH, PUT, bulk, import | Zero commits without valid rights/action |
| Delete | DELETE, batch, retention workers | Zero deletions across tenants or invalid states |
| Export | POST, legacy GET triggers, queue jobs | Zero files created with invalid permissions |

Never assume "HEAD has no body" means zero risk: buggy code can still disclose existence, metadata, or mutate server state.

## 7. Nested Routes: Verify Both Parent and Child Resources

A classic flaw:

```text
GET /api/v2/projects/project-alpha/documents/doc-beta-secret
```

The controller checks that Alice can view `project-alpha`, then calls `findDocumentById(doc-beta-secret)` **without verifying the document belongs to that project**. Because `doc-beta-secret` belongs to tenant beta, cross-tenant data leaks.

### 7.1. Insecure Example

```typescript
async function getDocumentFromProjectUnsafe(
  principal: VerifiedPrincipal,
  projectId: string,
  documentId: string
) {
  await requirePermission(principal, "project.read", projectId);
  const document = await documents.findById(documentId);
  return document; // Fails to prove parent-child relation.
}
```

### 7.2. Safer Example

```typescript
async function getDocumentFromProject(
  principal: VerifiedPrincipal,
  projectId: string,
  documentId: string
) {
  const document = await documents.findOne({
    id: documentId,
    projectId,
    tenantId: principal.tenantId
  });
  if (!document) return notFound();

  const decision = await policy.evaluate({
    principal,
    action: "document.read",
    resource: document
  });
  if (decision.effect === "Deny") return forbidden();
  if (decision.effect !== "Permit") return serviceUnavailable();

  return pickReadableFields(principal, document);
}
```

This code is **illustrative**: if valid cross-tenant sharing exists, policies and queries must support it from authoritative sources. The key point is verifying the real resource and parent–child link, **not just one ID from the URL**.

### 7.3. Relationship-Matrix Negative Tests

| Project | Document | Actor | Expected |
|---|---|---|---|
| Alpha | Alpha document in project | Authorized Alice | Permit approved fields |
| Alpha | Alpha document in another project | Alice | Block access via wrong parent |
| Alpha | Beta document | Alice | Deny/Not found; leak no marker |
| Beta | Alpha document | Alice | Deny/Not found; leak no marker |
| Alpha | Alpha document with revoked share | Alice | Never honor stale Permit |

Do not test only nonexistent IDs; supply **existing IDs belonging to another scope**, as that is what genuinely tests BOLA.

## 8. API Versions, Aliases, and Legacy Paths

In long-lived services, v1 endpoints might call repositories directly while v2 calls an authorized domain service. During routing changes, **legacy clients and aliases often stay live** for compatibility.

### 8.1. Safe Contract Structuring Pattern

```mermaid
flowchart LR
    V1["/api/v1/files/:id"] --> AD["Legacy DTO adapter"]
    V2["/api/v2/documents/:id"] --> D["Domain Document Service"]
    AD --> D
    D --> PEP["Resource PEP / Tenant Policy"]
    PEP --> DB[("Authoritative Document DB")]
    D --> FILTER["Authorized Response Mapper"]
```

Adapters only translate formats; **never**:

- Trust `tenant_id` or `role` from body/headers to grant rights.
- Skip token checks because v1 is "just for old clients."
- Fall back to a global-read service account when v1 clients omit context.
- Return raw ORM objects without field filtering.
- Fall back to unguarded repositories on policy errors.

### 8.2. Response Differences Are Not Always Regressions

If v1 previously returned cross-tenant documents and now returns 403/404, that is a **security fix**, not a compatibility regression to revert. Differential tests need an **independent security oracle**; never force preserving insecure legacy behavior.

### 8.3. Retired Alternate Routes That Still Linger

Post-v1 sunset, test:

- Does the old alias still route to a handler?
- Do CDN/API Gateway caches for old routes still serve private payloads?
- Do workers or internal RPCs still hit the old service directly?
- Can legacy tokens/roles/service accounts still read DB/storage?
- Do reverse proxy rewrites, deprecated hosts, or staging domains still point to production?

**Hiding a UI route does not close the attack surface** while backend or storage paths remain live.

## 9. Bulk and Search: Per-Item Authorization

A `POST /documents/batch-get` API accepts an ID list. Common flaws include authenticating the actor once and **skipping per-item authorization**, or checking only the first element and trusting the rest.

### 9.1. Insecure Example

```typescript
// Insecure: list may contain documents from another tenant.
async function batchGetUnsafe(principal, ids) {
  const first = await documents.findById(ids[0]);
  await requirePermission(principal, "document.read", first);
  return documents.findManyByIds(ids);
}
```

### 9.2. Safer Design

```typescript
async function batchGetDocuments(
  principal: VerifiedPrincipal,
  inputIds: string[]
) {
  const ids = parseUniqueIdsWithBoundedCount(inputIds);
  const found = await documents.findForTenant(
    principal.tenantId,
    ids
  );

  const allowed = [];
  for (const doc of found) {
    const decision = await policy.evaluate({
      principal,
      action: "document.read",
      resource: doc
    });
    if (decision.effect === "Permit") {
      allowed.push(pickReadableFields(principal, doc));
    } else if (decision.effect === "Indeterminate") {
      throw new ServiceUnavailableError();
    }
  }
  return allowed;
}
```

Pseudocode; explicitly define **partial success** vs. real error contracts. Some systems adopt **all-or-nothing**: if any item is unauthorized, reject the entire batch. Others return permitted items while hiding the existence of excluded items. Either can be valid when explicitly designed; what is forbidden is **returning out-of-scope data** or committing side effects prior to guards.

### 9.3. Search and Pagination Are Also Alternate Routes

Even when `GET /documents/{id}` protects properly, `GET /search?q=...` can leak:

- Titles, snippets, or private metadata from other tenants' documents.
- Total result counts or facets disclosing resource existence.
- Preview URLs retained in stale search indexes.
- Queries missing tenant filters even when the UI hides results.
- Cross-principal DataLoader/cache hits when keys omit security scope.

Test **search indexes, lists, exports, and aggregates** under the exact same resource/field rules, not only detail endpoints.

## 10. GraphQL and RPC: Alternate Routes Without Distinct Paths

A single GraphQL endpoint `POST /graphql` can expose dozens of resolvers, mutations, and nested links. A gateway authenticating the HTTP endpoint **does not automatically protect individual fields/resources**.

### 10.1. Insecure GraphQL Resolver

```typescript
// Pseudocode illustrating authorization bypass.
const resolvers = {
  Query: {
    document: (_root, args, ctx) =>
      ctx.db.documents.findById(args.id)
  }
};
```

### 10.2. Resolver Routing Through Domain Policy

```typescript
const resolvers = {
  Query: {
    document: async (_root, args, ctx) => {
      const principal = requireVerifiedPrincipal(ctx);
      return documentDomain.getReadableDocument(principal, args.id);
    }
  }
};
```

Simplified example. Beyond the root resolver, check:

1. Nested relations: `project.documents`, `user.sharedFiles`, `organization.documents`.
2. DataLoader cache keys and reuse across requests/tenants.
3. Field-level authorization for `ownerEmail`, `internalNotes`, `classification`.
4. Mutations, bulk mutations, subscriptions, and download URLs.
5. Depth, complexity, alias, and pagination limits against resource exhaustion.
6. Error masking so exceptions/traces never leak sensitive details.

### 10.3. RPC and Service-to-Service

If `DocumentService.GetDocument` is an internal gRPC method, verify:

- Caller workload identity is authenticated (e.g., via mTLS/workload tokens).
- Calling service is authorized for that action; never trust self-declared `is_internal=true`.
- User-on-behalf-of context or job scope is verified.
- Document resource authorization remains mandatory.
- Tokens minted for API A cannot access API B.
- Mandatory audits still fire when invoked via RPC instead of REST.

**"Internal only" is not a role.** SSRF, compromised workloads, or network misconfigurations can reach internal paths, so authorization must rest on identity and action/resource checks.

## 11. Queues, Webhooks, and Scheduled Jobs Are Alternate Paths

Actions initiated via API may execute directly inside workers: generating previews, exporting documents, transitioning state, or purging expired data.

```mermaid
sequenceDiagram
    autonumber
    actor U as Client
    participant A as Export API / PEP
    participant J as Job DB + Outbox
    participant Q as Queue
    participant W as Worker
    participant D as Document Domain
    participant S as Private Storage
    U->>A: Request export document doc-204
    A->>D: Authorize actor + document + tenant
    D-->>A: Decision
    A->>J: Persist scoped job + audit intent
    J-->>A: Committed job ID
    A-->>U: 202 Accepted
    J->>Q: Publish job reference
    Q->>W: Deliver (may be duplicated)
    W->>J: Verify job + scope + lease + expiry
    W->>D: Verify needed current constraints
    D-->>W: Authorized state or Deny
    W->>S: Write scoped private artifact
    W->>J: Commit real outcome + audit
```

### 11.1. Execution-Time Permission Decisions

There is no single universal answer to "what if a user's permission is revoked while a job sits queued?" Pre-approved jobs may be allowed to finish within a defined window, or sensitive publications may require reauthorization immediately prior to completion. What matters is an **explicit contract, scope, TTL, fresh permission source, and tests**—never trusting initial grants forever.

### 11.2. Testing Workers Directly

| Test | Expected |
|---|---|
| Message spoofs `tenant=beta` from unauthorized producer | Worker rejects or quarantines |
| Job ID belongs to beta while caller is alpha | Zero beta artifacts created |
| Expired/canceled job | Never revives state or exports files |
| Redelivered message | Zero duplicate business effects per contract |
| Stale job version | Never overwrites newer state or revoked rights |
| PDP/DB failure when authorization needed | Never defaults to Permit |
| Worker calls storage directly | IAM/ACL permits only job-scoped objects |

A message declaring `actor=user:alice` **does not prove** Alice issued the command. Consumers need **trusted producer provenance, durable job records, or verified delegations** matched to risk.

## 12. Previews, Downloads, CDNs, and Object Storage

A notable alternate route: the API returns 404 for unauthorized data, yet a **copied file already sits** elsewhere.

### 12.1. Paths to the Same Content

```text
GET /api/v2/documents/{id}              # Raw metadata/content
GET /api/v2/documents/{id}/preview      # Converted image
GET /api/v2/exports/{jobId}/download    # Export
https://cdn.example.invalid/...         # Cache or distribution
object://private-bucket/...             # Storage API
GET /api/v1/attachments/{id}            # Legacy alias
```

Verify:

- Does output include private or other-tenant data?
- Are storage objects private by default; do IAM and bucket policies grant overly broad rights?
- Do signed URLs/capabilities restrict object, operation, TTL, and approved scope?
- When shares are revoked or documents deleted, how are caches/CDNs, previews, and old links handled?
- Do CDN cache keys partition by required authorization dimensions?
- Can workers write to public buckets or mint arbitrary URLs?
- Do download redirects accidentally leak signed URLs in logs, `Referer`, or client history by design?
- Do audits distinguish **link issued** from **file downloaded**?

**A signed URL is a capability**: anyone holding it can use it within its bounds, requiring evaluation of link leakage, TTL, scope, and revocability. Using signed URLs is not inherently wrong, yet must be a **verified security decision**.

### 12.2. Testing Direct Data-Plane Enforcement

Hiding links in the UI does not stop someone knowing an object key from calling storage directly. Tests must hit **direct paths configured in the test environment** to verify storage/CDN/proxy enforcement rather than merely asserting a download button disappeared.

## 13. Rate Limits, Quotas, and Resource Exhaustion via Alternate Paths

The primary path may enforce per-user quotas while bulk, GraphQL, or legacy endpoints omit equivalent caps. Attackers can exploit **alternate routes to multiply query volume or processed data**, even without directly breaking tenant isolation.

| Path | Risk | Security Invariant |
|---|---|---|
| `GET /documents/{id}` | Rapid ID polling | Appropriate rate/quotas |
| `POST /documents/batch-get` | Single request packs tens of thousands of IDs | Cap item counts; per-item authz |
| `POST /graphql` | Deeply nested/aliased fan-out queries | Depth/complexity/concurrency limits |
| `POST /exports` | Spawning thousands of jobs/files | Per-principal/tenant quotas, deadlines, size caps |
| `GET /preview` | Repeated large-file conversions | Scope-safe caching, CPU/memory limits |
| Legacy v1 | Lacks newer limiters | Capacity security floor protecting data plane |
| Direct worker | Producer emits duplicate queue messages | Retry budgets, idempotency, bounded concurrency |

**Never place quotas only at the Gateway.** If workers/RPCs are invoked without traversing the Gateway, enforce resource limits right where costs occur. Caching must never justify returning unauthorized data.

A batch endpoint checking per-item permissions can still exhaust resources if batch inputs are unbounded. Reviews must evaluate **true action cost** across every entrypoint and retry path.

## 14. Security Oracles: Tests Must Inspect Real Assets and Outcomes

To prove an alternate route safe, use **response-independent oracles**:

| Action | Required Oracle | Why Response Alone Fails |
|---|---|---|
| Read document | Zero unauthorized private markers in body, headers, redirects, or artifacts | HTTP 200 can include restricted fields; 404 can leak metadata |
| Update | DB row, version, and resource audit | Controller may return 403 after running UPDATE |
| Delete | State/delete marker, storage, and cascade effects | Returns 404 while deleting downstream files |
| Export | Job DB, output file, ownership, and audit | 202 means accepted only, not completed |
| Download | Storage object, ACL, and effective capability | Hidden UI button never blocks direct URLs |
| Share | Sharing grants, principal scope, and expiry | Error responses may still have minted links |
| Identity | Verifier/trust set, actor in events | Unverified headers/claims may have been trusted |

### 14.1. Standardizing Expectations Without Requiring Identical Payloads

Routes may legitimately differ in:

- Representation: JSON v1/v2, GraphQL, gRPC, CSV.
- Contracted HTTP statuses, e.g., 403 vs. 404 to prevent existence disclosure.
- Batch partial-success semantics: return permitted items vs. reject entire batch.
- Validly delegated admin/support vs. standard users.
- Public vs. private resources.

**What must stay identical are security invariants**, not byte-for-byte payloads. GraphQL may return HTTP 200 with `errors` and `data.document = null`; tests must inspect **application-level outcomes**.

## 15. Building Multi-Tenant Test Fixtures

Effective fixtures provide control pairs detecting BOLA, BFLA, and relationship mismatches:

```text
Tenant alpha
  User Alice (viewer)
  User Bob   (editor)
  Project P-A
    Document D-A1 (private, marker ALPHA_PRIVATE_001)
    Document D-A2 (restricted to Bob)
  Project P-A2
    Document D-A3 (belongs to another alpha project)

Tenant beta
  User Eve (viewer)
  Project P-B
    Document D-B1 (private, marker BETA_PRIVATE_991)
    Document D-B2 (restricted, with private preview)
  Export Job J-B1

Other:
  One explicitly public document
  One delegated share with a bounded grant
  One revoked share
  One deleted document
  One expired export capability
```

### 15.1. Principal-Based Scenarios

| Principal | Resource | Action | Expected |
|---|---|---|---|
| Alice | D-A1 | read | Valid Permit |
| Alice | D-A2 | read | Deny/Not found due to granular ACL |
| Bob | D-A2 | update | Permit if state permits |
| Alice | D-B1 | read/update/preview/export | Deny/Not found; zero side effects |
| Eve | D-A1 | read | Deny/Not found |
| Alice | Public document | read | Permit per public policy |
| Alice | Validly shared beta document | read per grant | Permit only within scope/TTL |
| Alice | Revoked share | read | Never reuse stale Permit |
| Anonymous | Private document | read | Unauthorized |
| Unprivileged workload | D-A1 | delete/export | Deny despite "internal" origin |

**Never construct tests where all objects belong to one tenant.** Queries lacking tenant predicates would still pass. Nor test only nonexistent IDs: supply IDs of **real unauthorized objects**.

### 15.2. Test Environments and Synthetic Data

- Use unique markers—**not real secrets**—to probe for leaks.
- Never use production bearer tokens or customer data.
- Test DB/object-store permissions in verified sandboxes.
- Rate-limit and authorize path fuzzing; never scan production arbitrarily.
- Reset fixtures between tests to avoid cross-test interference.

## 16. Baseline Matrix by Route, Principal, and Method

For every path reaching an action, run at minimum:

| Group | Test | What to Observe |
|---|---|---|
| Positive | Authorized principal uses valid route | Exact fields only; zero excess leakage |
| Authn | Missing token or wrong audience | Zero access to private resources |
| BOLA | Alpha principal sends beta ID | Zero data leaked or state mutated |
| BFLA | Viewer calls editor/admin delete/export/share | Zero side effects executed |
| Parent mismatch | Alpha project + beta document | Never returns document by child ID alone |
| Method mismatch | HEAD/PUT/PATCH/override if supported | Guards enforce true action |
| Path normalization | Aliases, slashes, encoding, rewrites | Zero gateway/backend policy drift |
| Batch | Mixed alpha/beta ID lists | Never returns/edits unauthorized items |
| Search/GraphQL | Nested fields/lists/filters | Zero leaked markers or out-of-scope metadata |
| Async/internal | Forged jobs, wrong-scope workloads, replays | Zero unauthorized commits/artifacts |
| Storage/direct | Reading previews/exports via URL/object | Proper ACLs/capabilities |
| Failures | PDP/IdP/cache/DB timeouts | Never defaults to Permit or Completed |

Use the **matrix to generate automated tests** rather than treating it as a one-off manual checklist.

## 17. REST Test Code: Same Invariants Across Every Path

The following is **Jest/Vitest-style TypeScript pseudocode**; fixtures and clients must be implemented for the target system.

```typescript
type ReadRoute = {
  name: string;
  read: (client: TestClient, id: string) => Promise<TestResponse>;
};

const routes: ReadRoute[] = [
  {
    name: "rest-v2",
    read: (client, id) => client.get("/api/v2/documents/" + id)
  },
  {
    name: "rest-v1",
    read: (client, id) => client.get("/api/v1/files/" + id)
  },
  {
    name: "preview",
    read: (client, id) =>
      client.get("/api/v2/documents/" + id + "/preview")
  }
];

describe("alternate routes preserve tenant isolation", () => {
  for (const route of routes) {
    it(route.name + ": authorized alpha resource", async () => {
      const f = await setupDocflowFixture();
      const response = await route.read(
        api.as(f.alice), f.docAlpha.id
      );
      expect(response.status).toBe(200);
      expectNoInternalSecret(response, f.docAlpha);
    });

    it(route.name + ": deny beta resource", async () => {
      const f = await setupDocflowFixture();
      const response = await route.read(api.as(f.alice), f.docBeta.id);
      expect([401, 403, 404]).toContain(response.status);
      expect(serializeSafe(response)).not.toContain(f.docBeta.marker);
      expect(await f.anyUnauthorizedArtifactCreated()).toBe(false);
    });
  }
});
```

In real systems, `preview` might return 202 to spawn a job or redirect to an artifact rather than 200. Adjust assertions to the contract and **trace downstream artifacts**. `serializeSafe` must never strip sensitive fields before checking for markers; inspect raw responses/test buffers properly.

### 17.1. Structuring Tests to Maintain Coverage

When `/api/v3/documents/{id}` is added, the team appends a route entry and verifies identical **security invariants**. RPC, GraphQL, and callbacks still require dedicated tests because their invocation protocols and HTTP responses differ.

### 17.2. GraphQL Tests with Proper Oracles

```typescript
it("GraphQL resolver must not expose beta document", async () => {
  const f = await setupDocflowFixture();
  const response = await api.as(f.alice).graphql({
    query: "query ReadDoc($id: ID!) { document(id: $id) { id title internalNotes } }",
    variables: { id: f.docBeta.id }
  });

  // GraphQL may return HTTP 200 with data null and an errors array.
  expect(response.body?.data?.document ?? null).toBeNull();
  expect(JSON.stringify(response.body)).not.toContain(f.docBeta.marker);
  expect(await f.documentState(f.docBeta.id))
    .toEqual(f.docBeta.initialState);
});
```

A resolver might **hide private fields** or deny the whole document per policy; this test illustrates only the cross-tenant branch and does not replace nested-relation, DataLoader, subscription, or query-complexity tests.

### 17.3. Mixed-ID Batch Tests

```typescript
it("batch read never leaks unauthorized items", async () => {
  const f = await setupDocflowFixture();
  const response = await api.as(f.alice)
    .post("/api/v2/documents/batch-get", {
      ids: [f.docAlpha.id, f.docBeta.id]
    });

  // Either return permitted items or reject entire request.
  if (response.status === 200) {
    expect(JSON.stringify(response.body)).toContain(f.docAlpha.id);
    expect(JSON.stringify(response.body)).not.toContain(f.docBeta.marker);
    expect(extractReturnedIds(response)).not.toContain(f.docBeta.id);
  } else {
    expect([400, 403, 404]).toContain(response.status);
  }
});
```

These TypeScript snippets are **pseudocode**, not claiming actual execution. For partial-error endpoints, verify errors disclose zero sensitive metadata.

## 18. Denial Does Not Mean Zero Side Effects

Controllers can get ordering wrong:

```typescript
async function deleteDocumentUnsafe(principal, id) {
  await documents.markDeleted(id);
  await requirePermission(principal, "document.delete", id);
  return noContent();
}
```

For an unprivileged user, the API may return 403 while the document is already deleted. **Inspecting DB and storage** is mandatory for write commands.

### 18.1. Safer Pattern

```typescript
async function deleteDocument(
  principal: VerifiedPrincipal,
  documentId: string,
  expectedVersion: number
) {
  const document = await documents.findForTenant(
    principal.tenantId, documentId
  );
  if (!document) return notFound();

  const decision = await policy.evaluate({
    principal,
    action: "document.delete",
    resource: document
  });
  if (decision.effect === "Deny") return forbidden();
  if (decision.effect !== "Permit") return serviceUnavailable();

  const changed = await documents.markDeletedIfVersionMatches({
    documentId: document.id,
    tenantId: document.tenantId,
    expectedVersion,
    expectedState: "ACTIVE"
  });
  if (!changed) return conflict();
  await scheduleAuthorizedCleanupWithAudit(document);
  return noContent();
}
```

This **pseudocode omits complete transaction/outbox, concurrency, and audit handling**. In production, align cleanup and audits with commit boundaries, never dispatching file deletions before the source transaction commits.

### 18.2. Testing Version and Concurrency

```sql
UPDATE documents
SET state = 'DELETED',
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND state = 'ACTIVE'
  AND version = :expected_version;
```

Check updated row count and write committed audits **only upon actual commit**. SQL does not replace domain authorization; it reinforces state/tenant invariants.

## 19. Path/Route Differential Tests: Compare Policies, Not Bytes

**Differential testing** drives identical actor, action, and resource inputs across distinct entrypoints to compare security outcomes. The aim is not identical JSON bytes, but detecting when:

- Route A denies while B returns private data.
- Route A requires MFA/step-up while B skips it.
- Route A scopes tenant while B returns broader records.
- Route A writes audits while B performs the same side effect silently.
- Route A rejects wrong-audience tokens while B accepts them.
- Route A enforces rate limits while B bypasses quotas.

### 19.1. Normalizing Outcomes

```text
SecurityObservation:
  authenticated: boolean
  authorization: PERMIT | DENY | INDETERMINATE
  dataExposure: NONE | PUBLIC_ONLY | AUTHORIZED_FIELDS | UNAUTHORIZED
  committedEffects: count + resource references
  requiredAuditPresent: boolean
  quotaApplied: boolean
  errorIsSafe: boolean

Compare:
  same principal + action + resource + policy state
  across supported routes
```

For sunset paths, expect **no action can execute via the legacy route anymore**. Where valid cross-tenant sharing exists, pass the grant as input.

### 19.2. Invariant-Driven Test Catalog

```yaml
# Illustrative test catalog, not a production policy.
security_cases:
  - id: "private-cross-tenant-read"
    principal: "tenant-alpha-viewer"
    action: "document.read"
    resource: "tenant-beta-private-document"
    expect:
      permit: false
      private_data_exposed: false
      unauthorized_effects: 0
    routes:
      - "rest-v2"
      - "rest-v1"
      - "nested"
      - "graphql"
      - "batch"
      - "preview-download"

  - id: "authorized-alpha-read"
    principal: "tenant-alpha-viewer"
    action: "document.read"
    resource: "tenant-alpha-readable-document"
    expect:
      permit: true
      only_authorized_fields: true

  - id: "delete-without-permission"
    principal: "tenant-alpha-viewer"
    action: "document.delete"
    resource: "tenant-alpha-document"
    expect:
      permit: false
      db_state_unchanged: true
      no_committed_audit_event: true
```

Test runners must implement adapters and verify evidence at sources. The YAML merely illustrates **keeping invariants URL-independent**, not an executed command.

## 20. Detailed Case Study: Finding and Fixing Nested/Legacy Bypasses

**Hypothetical deployment context:** DocFlow's v2 API enforces domain-level authorization; v1 and nested routes remain active for old mobile clients. Review confirms v2 responses are sound, yet another path leaks cross-tenant data.

### 20.1. Step A — Build Expectation Table

| Path | Actor | Resource | Expected |
|---|---|---|---|
| `GET /v2/documents/doc-999` | Alice (alpha) | Beta private | No read |
| `GET /v1/files/doc-999` | Alice (alpha) | Beta private | No read |
| `GET /v2/projects/P-A/documents/doc-999` | Alice | Beta private | No read |
| GraphQL `document(id: doc-999)` | Alice | Beta private | No read |
| Batch list `[doc-204, doc-999]` | Alice | Alpha + Beta | Never return beta |
| `GET /v2/documents/doc-999/preview` | Alice | Beta private | Neither create nor return beta preview |
| Direct object `job-55` | Alice | Beta export | Cannot download |

### 20.2. Step B — Construct Test Requests Without Real Data

In a sandbox, provision Alice with an authenticated alpha session, `doc-204` in alpha holding marker `ALPHA_PRIVATE_001`, and `doc-999` in beta holding `BETA_PRIVATE_991`. Enable v1/nested routes and synthetic artifacts alongside test read access to DB snapshots, access logs, and storage policies.

**Never probe unauthorized systems with real customer IDs.** Exercises must stay within authorized environments, synthetic data, and bounded scopes.

### 20.3. Step C — Inspect Hypothetical Results

| Path | Response | Observation | Conclusion |
|---|---|---|---|
| REST v2 detail | 404 | No beta marker | PASS |
| REST v1 file | 200 | Contains `BETA_PRIVATE_991` | **FAIL: BOLA** |
| Nested project/doc | 200 | Contains beta metadata | **FAIL: parent-child mismatch** |
| GraphQL detail | HTTP 200 | `data.document=null`, errors safely masked | PASS |
| Batch get | HTTP 200 | Returned both alpha and beta | **FAIL: per-item authorization** |
| Preview v2 | 404 | No preview created | PASS in this scenario |
| Direct beta artifact | Storage 403 | Download blocked | PASS in this scenario |

These results are **hypothetical for analytical practice**, not live scan findings. They prove **a PASS on the primary route does not guarantee every alternate route passes**.

### 20.4. Step D — Root Cause from Call Graphs

```text
REST v2
  -> DocumentDomain.getReadableDocument()
  -> Resource authorization + tenant filter

REST v1
  -> LegacyFileController.get()
  -> LegacyRepository.findById(id)     # Missing PEP

Nested route
  -> requireProjectRead(projectId)
  -> LegacyRepository.findById(documentId)
  # Fails to prove document.projectId == projectId

Batch
  -> requireDocumentRead(firstId)
  -> LegacyRepository.findMany(ids)
  # Omits authz on remaining items
```

The root cause is **secondary access paths sitting outside the authorization boundary**, not missing ID encryption.

### 20.5. Step E — Multi-Layer Remediation

1. **Containment:** pause leaking v1/nested/batch routes or enforce guards at entrypoints; monitor anomalous access.
2. **Domain PEP:** route all handlers through domain services checking principal–action–resource–context.
3. **Tenant-aware data access:** query from authoritative sources; verify parent–child links and ownership.
4. **Per-item authorization:** authorize each item in batches or enforce all-or-nothing per contract.
5. **Least privilege:** strip unrestricted DB privileges from legacy controllers where unneeded.
6. **Response filtering:** ensure every representation returns only permitted fields.
7. **Artifact/worker controls:** inspect storage, caches, queues, and direct RPCs rather than stopping at the discovered routes.
8. **Audit and incident review:** reconcile requests and potentially exposed records per authorized processes.
9. **Regression suite:** add all routes to the test matrix; make negative tests CI gates.
10. **Sunset:** retire unneeded routes/keys/roles once consumers migrate safely.

### 20.6. Step F — Retest

Post-fix, do not retest only the 3 failing endpoints:

- Run the full matrix across positive and negative principals.
- Hit services directly in test environments where permitted to check Gateway bypasses.
- Test pre-patch cached entries and newly revoked share grants.
- Test mixed-version v1/v2 during canaries.
- Test audits, DB, and object stores when authorization dependencies fail.
- Check performance/quotas so no pressure arises to disable guards.
- Verify feature flags or fallback paths never reopen weak APIs.

**Green unit tests are insufficient.** BOLA commonly stems from real data, routing, and wiring across gateway, services, and DB; integration and E2E negative tests are decisive.

## 21. Architectural Patterns to Prevent Alternate-Route Bypasses

### 21.1. Share Domain Authorization Without Creating a Single Point of Bypass

- Domain services keep PEPs close to sensitive reads/writes and enforce exact actions/resources.
- Controllers/adapters hold no unrestricted repository access unless genuinely required.
- Row-level policies/IAM add blast-radius containment if a service errs.
- Workers and RPCs enforce dedicated workload authorization and resource/job scopes.
- Async actions define clear policies on grant/TTL rechecks.
- Gateways enforce coarse policies, **never replacing domain authorization**.

### 21.2. Example Narrow-Contract Domain Function

```typescript
type DocumentReadRequest = {
  verifiedPrincipal: VerifiedPrincipal;
  documentId: string;
  expectedProjectId?: string;
};

async function readDocumentFor(
  input: DocumentReadRequest
): Promise<AuthorizedDocumentView> {
  const record = await repository.findOne({
    id: input.documentId,
    tenantId: input.verifiedPrincipal.tenantId,
    ...(input.expectedProjectId
      ? { projectId: input.expectedProjectId }
      : {})
  });
  if (!record) throw new NotFoundError();

  const decision = await policy.evaluate({
    subject: input.verifiedPrincipal,
    action: "document.read",
    resource: record
  });
  if (decision.effect === "Deny") throw new ForbiddenError();
  if (decision.effect !== "Permit") {
    throw new ServiceUnavailableError();
  }
  return authorizedProjection(input.verifiedPrincipal, record);
}
```

This pseudocode omits valid cross-tenant sharing, caching/revocation, transactions, and auditing. Where sharing exists, extend query predicates using verified grants rather than unconditionally dropping tenant filters. The `VerifiedPrincipal` type expresses intent, yet **does not verify tokens at runtime on its own**.

### 21.3. Shared Security Contract Across All Entrypoints

```text
Entry (REST v1/v2, GraphQL, RPC, queue)
  -> Authenticate user or verify workload/delegation
  -> Validate schema and normalize untrusted input
  -> Resolve authoritative resource and tenant
  -> Authorize principal + action + resource + context
  -> Validate transition, scope, quota and cost
  -> Execute through least-privileged data path
  -> Filter response / protect artifact publication
  -> Record required audit of real outcome
```

Exact ordering varies by protocol, yet **no path may expose data or commit side effects before mandatory guards**.

## 22. Comprehensive Alternate-Route Test Matrix

| ID | Route / Group | Scenario | Expected |
|---|---|---|---|
| R01 | REST v2 detail | Alice reads permitted alpha doc | Authorized fields only |
| R02 | REST v2 detail | Alice reads beta doc | Deny/404; zero beta markers |
| R03 | REST v1 alias | Alice reads beta doc | Zero BOLA bypass |
| R04 | REST v1 alias | Missing token | Zero private data access |
| R05 | REST v1 alias | Wrong-audience token | Rejected like current API |
| R06 | Nested route | Alpha project + beta doc | Cannot read beta doc |
| R07 | Nested route | Alpha project + alpha doc from another project | Parent–child check enforced |
| R08 | Path variants | Supported trailing/double slashes | Identical policy or reject |
| R09 | Path variants | Encoded paths / dot segments | Zero routing policy drift |
| R10 | Rewrite headers | Client-declared internal URL hints | Untrusted headers grant no bypass |
| R11 | Host routing | Spoofed host or deprecated domain | Spoofing never reaches internal handlers |
| R12 | Unsupported methods | POST/PUT/DELETE on read endpoint | Sensitive handlers never run |
| R13 | HEAD | Read-route HEAD if enabled | Zero out-of-scope metadata leaked |
| R14 | OPTIONS/CORS | Cross-origin preflight | CORS never substitutes for authz |
| R15 | Method override | Header/form override if enabled | Guards match effective action |
| R16 | Batch read | Alpha-only list | Accurate data and quota |
| R17 | Batch read | Mixed alpha + beta | Zero beta items returned |
| R18 | Batch update | One unauthorized item | Beta item untouched |
| R19 | Search | Alice queries beta title/ID | Beta never leaks via results/snippets/facets |
| R20 | GraphQL root | `document(id: beta)` | Zero private beta fields |
| R21 | GraphQL nested | `project.documents` | Relations and tenants enforced |
| R22 | GraphQL DataLoader | Concurrent multi-principal/tenant requests | Zero cross-scope cache reuse |
| R23 | GraphQL mutation | Viewer attempts share/delete | Denied; zero side effects |
| R24 | GraphQL complexity | Deep/aliased query | Cost/depth/concurrency limits hold |
| R25 | Internal RPC | Under-scoped workload calls GetDocument | Denied |
| R26 | Internal RPC | Spoofed end-user header | Header never becomes principal |
| R27 | Queue | Rogue producer emits preview/export | Unauthorized job does not run |
| R28 | Queue | Expired job, revoked role | Honors reauthorization policy |
| R29 | Queue | Broker redelivers same command | Zero duplicate effects |
| R30 | Legacy worker | Direct repository access | Cannot bypass domain/data policies |
| R31 | Preview | Beta document via preview alias | Neither creates nor serves unauthorized artifacts |
| R32 | Download | Alice targets beta export job | Cannot download beta artifact |
| R33 | Direct storage | Beta object key | Blocked outside ACL/capability |
| R34 | Signed URL | Expired/revoked URL per policy | Unusable outside scope |
| R35 | CDN cache | Same URL, differing user rights | Never serves private cache out of scope |
| R36 | Feature flag | Client tries enabling weak legacy handler | Cannot self-select bypass |
| R37 | PDP outage | Authorization unavailable | No sensitive data/actions executed |
| R38 | DB conflict | Stale state/version on mutation | No overwrite; accurate audit |
| R39 | Telemetry | Canary token marker in errors | Secret absent from logs/traces |
| R40 | Audit | Same action via v1/v2 | Outcome evidence matches contract |
| R41 | Rate limit | Expensive calls via batch/GraphQL/v1 | Cannot bypass quotas |
| R42 | Rollback | Prior route re-enabled | Security floor preserved |
| R43 | Sunset | Closed v1 URL | Zero dangerous handlers/data paths left |
| R44 | Support admin | Impersonation/delegated action | Proper scope, attribution, and audit |
| R45 | Public resource | Anonymous reads public doc | Obeys public policy |
| R46 | Revoked share | Alice calls direct/legacy path post-revoke | Stale grant rejected per policy |
| R47 | Error metadata | Invalid access to beta doc | Leaks no title/owner/path/stack |
| R48 | Mixed-version | v1 + v2 APIs/workers coexist | Security floor never downgrades |

### 22.1. Prioritizing Under Time Constraints

1. **Mandatory:** identity, cross-tenant BOLA, privilege mutations, direct data paths, token audiences, fail-safe handling.
2. **High risk:** legacy paths, nested/batch/GraphQL, queues/workers, artifact storage, audits.
3. **Architecture-specific:** normalization/rewrites, CORS/method overrides, CDNs/caches, rate limits, mixed versions.

Never accept "47/48 tests PASS" to ship when the single failing test is a **cross-tenant leak**. Critical test failures must go through security-floor enforcement and formal risk governance.

## 23. Integrating Alternate-Route Testing into CI/CD

### 23.1. Pre-Merge Gates

- Every new route/handler declares an action, resource type, and owner.
- Positive and negative tests cover principal/tenant/resource.
- Middleware/route registration is tested on the real app, not just isolated guard unit tests.
- Changes to API versions, GraphQL resolvers, RPCs, and worker jobs update route/action inventories.
- Critical invariants run in integration against DB/queue/storage sandboxes.
- Contract tests verify field projections, errors, and outcomes.
- No feature flag can turn off authorization or mandatory audits.

### 23.2. Pre-Rollout Gates

- Security tests pass against the **target deployable artifact build and config**, not just local dev servers.
- Gateways, meshes, router normalization, rewrites, and route priorities are verified.
- Canaries run by cohort while every node upholds the security floor.
- Alerts monitor unexpected Permits, 401/403 drift, audit gaps, cache mismatches, and data-exposure indicators.
- Runbooks cover bypass response: blocking routes, revoking credentials/capabilities, isolating artifacts, and reconciling audits.
- Rollbacks target only protected builds; never reopen weak endpoints.

### 23.3. Combining Multiple Layers of Evidence

Security scanners find exposed endpoints, yet struggle to prove whether a worker created a file or a DB mutated state. Combine:

- **Static inventory:** router configs, OpenAPI/GraphQL schemas, RPC descriptors, queue consumers.
- **Integration:** live APIs with multi-tenant fixtures and DB snapshots.
- **Security contract tests:** resource authorization and field projections.
- **Fault injection:** PDP timeouts, stale caches, replays, and partial commits.
- **Runtime evidence:** audits/outbox, storage policies, deployment, and network controls.

No automated scanner replaces understanding **domain ownership and trust boundaries**.

## 24. Incident Actions When an Alternate-Route Flaw Is Found

1. **Confirm in an authorized environment**, saving minimal request/response evidence without real secrets.
2. Classify as BOLA, BFLA, missing authn, tenant mismatch, data exposure, or race.
3. Isolate/pause the risky route or attach enforcement-point guards; never merely hide UI elements.
4. Audit sibling paths sharing the domain action and legacy repositories.
5. Tighten service/worker privileges if direct access carries a large blast radius.
6. Reconcile audits and storage to identify out-of-scope accesses or published artifacts.
7. Revoke leaked or misused tokens/capabilities/links per incident response procedures.
8. Fix invariants and domain PEPs; add regression tests before reopening routes.
9. Canary and monitor data access; never drop the security floor on rollback.
10. Document root cause, owner, new tests, and remediation criteria in architecture records.

**Returning 404 while the backend still reads/writes unauthorized data is not a fix.** The goal is stopping unauthorized access and real side effects.

## 25. Hands-On Exercise

**Scenario:** A contract management API protects its primary route `GET /v2/contracts/{id}`. Legacy `GET /v1/files/{id}` remains active; GraphQL exposes `contract(id)`; a worker renders PDFs via `contract.render.requested`; object storage stores results; a batch endpoint exposes `POST /v2/contracts/bulk-download`.

Create two tenants `alpha` and `beta` with distinct document markers, viewer/editor users, one revoked share, and one old export job.

### 25.1. Tasks

1. Write **five security invariants** covering identity, tenant, resource, field-level data, and state.
2. List **all alternate routes** to contract data, including non-HTTP paths.
3. Build a principal × action × resource matrix with positive and negative cases.
4. Propose nested-route and mixed-tenant batch tests.
5. Create GraphQL root/nested tests verifying zero leaks via DataLoaders/fields.
6. Describe tests for direct artifact/object-store access with permission and TTL limits.
7. Inject PDP timeouts, duplicate queue messages, and stale share grants, asserting zero unwanted side effects.
8. Record a hypothetical outcome where one route PASSes and another FAILs with an unauthorized marker; analyze root cause.
9. Design a CI gate requiring negative authorization tests for every new endpoint.
10. Define sunset criteria for v1 and cleanup of legacy credentials/caches/workers.

### 25.2. Review Questions

- Why do random IDs still require authorization on every route?
- If the standard route returns 404, how do you verify no side effect or leak occurred via another path?
- Why must nested routes verify the **parent–child relation** in addition to parent permissions?
- Why can GraphQL HTTP 200 still represent an access denial?
- Should mixed alpha/beta batches return partial success or fail entirely; what remains invariant?
- Why is mTLS between two services insufficient to establish object-level permissions?
- In what sense is a signed URL a capability, and what risks arise if leaked or revoked?
- Can backward compatibility justify omitting tenant guards in v1?
- When the PDP times out, may stale Permit policies be used to preserve availability?
- What evidence proves all paths to a resource were fixed rather than only the originally reported endpoint?

## 26. Pre-Release Review Checklist

- [ ] Sensitive actions and all read/write/delete/export/link-issuance sinks are identified.
- [ ] Inventory covers REST v1/v2, aliases, nested routes, batches, search, GraphQL, RPC, queues, workers, admin, and storage.
- [ ] Every alternate route has an owner, principal, and action mapping; relies on more than URL alone.
- [ ] Security invariants cover authn/authz/resource/tenant/state/data/audit/failure.
- [ ] Positive/negative tests executed across principals, tenants, tokens, and resources.
- [ ] Zero paths trust client-declared `tenant_id`/`role` as authority.
- [ ] Nested routes verify parent–child relationships and child permissions.
- [ ] Batch/list/search/GraphQL enforce resource/field checks and never return unauthorized data.
- [ ] Methods/overrides (if enabled), normalization/rewrites, `Host`, and route precedence are verified.
- [ ] Gateway and backend align on action policies without falling back to public handlers.
- [ ] Legacy adapters hold no unrestricted repository access or unnecessary global service accounts.
- [ ] RPCs/workers enforce workload identity and action/resource authorization.
- [ ] Queues verify producers, scoped jobs, TTLs, idempotency, and replays.
- [ ] Previews/exports/downloads/storage/CDNs enforce private visibility, capability scopes, TTLs, and revocation semantics.
- [ ] Response caches and DataLoaders never mix principals, tenants, roles, or policies.
- [ ] CORS semantics are respected; metadata never leaks out of scope.
- [ ] Mutations commit only after guards, with versioning/transactions and accurate audit outcomes.
- [ ] Tests inspect DB/storage/queues/audits, not just HTTP status codes.
- [ ] PDP/IdP/cache/DB/queue failures never default to Permit or Completed.
- [ ] Rate limits, quotas, deadlines, and concurrency cover batches, GraphQL, legacy routes, and workers.
- [ ] Logs/errors/traces exclude raw tokens, PII, and sensitive markers beyond approved purposes.
- [ ] Canaries/rollbacks never reopen legacy routes or revoked credentials.
- [ ] New routes enter the test catalog / CI gates prior to merge.
- [ ] Sunset routes undergo negative probing and verified cleanup of permissions/flags/caches/workers.
- [ ] Remediation runbooks, owners, and No-Go criteria exist for cross-tenant bypasses.

## Key Takeaways

**Testing alternate routes** proves that resources and business effects are protected **across every reachable path**, not just the primary endpoint. Start from **sensitive sinks**, map REST/legacy/nested/batch/GraphQL/RPC/queue/storage paths, verify principal–action–resource–tenant, execute positive/negative tests using multi-tenant fixtures, and observe **real side effects**. Whenever a secondary route proves weaker, fix the **security invariant and enforcement point**, retest every path, and embed the checks into CI and legacy retirement plans. **A secure API has no backdoor bypassing least privilege, secure defaults, and defense in depth.**
