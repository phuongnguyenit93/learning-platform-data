# Do Not Bypass Layer Enforcement in Modularity and Layering

## 1. The Problem: "Checked at the Previous Layer" Is Not Sufficient Proof

A modern system is typically divided into **gateway, API, business services, workers, databases, caches, and object storage**. Layering separates responsibilities, yet it also fosters a dangerous assumption: *"The request passed through an authenticating gateway, so downstream layers no longer need to check."*

Suppose a document-management SaaS exposes `GET /tenants/A/documents/123`. The gateway validates a legitimate token and forwards the request to the Document Service. The service fetches the record by `document_id=123` and returns the file. If document 123 belongs to Tenant B, **gateway authentication does not stop cross-tenant access**. In another case, the API checks permissions properly, yet the report-export worker or object-storage download path can be invoked directly without touching the API. The system has multiple layers, yet **the actual access path dodges the policy enforcement point**.

The **Modularity and Layering** principle encourages dividing systems into components with explicit contracts, trust boundaries, and per-layer security responsibilities. In this lesson, **"Do not bypass layer enforcement"** means:

> Every path capable of reaching a protected asset must traverse the required policy enforcement points; no secondary path may permit an equivalent operation under weaker security conditions.

This connects closely with:

- **Complete mediation:** checking appropriate authorization on every security-relevant access.
- **Non-bypassability:** disallowing detours through bulk APIs, queues, admin tools, CDNs, or storage to evade controls.
- **Least privilege:** even when one layer fails, downstream identities lack permissions beyond their task.
- **Secure by default and fail securely:** missing identity or policy never turns into default access.
- **Defense in depth:** distinct types of controls limit the impact of a single flaw rather than repeating checks tied to the same flawed source.

Within the **Secure Design Principles** module, the goal is to **identify trust boundaries, reduce attack surface, and evaluate architectural decisions before deployment**. By the end of this lesson, learners can map enforcement points, find bypass paths, design inter-layer contracts, and build test suites verifying requests down to stored data.

## 2. Clarifying Concepts Before Designing

### 2.1. Module, Layer, Boundary, and Enforcement

| Concept | Meaning | Example |
|---|---|---|
| **Module** | Component with clear function and interface, relatively independent to review/replace | `report-api`, `export-worker`, `authorization` |
| **Layer** | Tier of responsibility in the processing flow | Edge, identity, domain, data, storage |
| **Trust boundary** | Point where data/authority crosses from one trust domain to another | Internet → API, API → worker, worker → DB |
| **Policy** | Rule describing when an action is permitted | "Only subjects with `document:export` may export documents in granted scope" |
| **PEP** (Policy Enforcement Point) | Where an action is **actually blocked or permitted** | API handler, worker, database policy, storage IAM |
| **PDP** (Policy Decision Point) | Logic/component producing permission decisions | Policy library or authorization service |
| **Enforcement coverage** | Set of asset access paths protected by appropriate PEPs | Single API, batch, job, download, admin |
| **Bypass path** | A path to the same asset lacking equivalent protection | Calling backend directly via NodePort, accessing public file |

**A PDP does not replace a PEP.** Having a strong authorization service is insufficient if an endpoint fails to query it, a worker ignores the decision, or a cache serves data prior to the checkpoint. Conversely, scattering ad-hoc policies across every layer without unified management can produce conflicting **ALLOW/DENY** outcomes.

### 2.2. Authentication, Authorization, and Scope Are Not the Same

A decision chain typically includes:

1. **Authentication:** who is the caller or workload? Is identity evidence valid at this time and context?
2. **Authorization:** which **action** is the subject permitted to execute on which **resource**?
3. **Scope enforcement:** is the actual operation confined to the permitted tenant, records, files, and fields?
4. **Business validation:** is the resource in a state allowing the operation, and is the effect valid for the business?

A valid login token **does not automatically grant permission** to read every object. A service account with DB access **does not automatically prove** a user legitimately authorized the task. An internal IP address **is not by itself proof of identity or permission**.

### 2.3. Do Not Misinterpret as "Repeat Every Check Verbatim at Every Layer"

The database does not need to know how to verify user MFA, and the gateway does not need to know every rule like "locked invoices cannot be edited." Good design **assigns responsibilities** while ensuring no path completes a sensitive operation missing mandatory conditions.

For example: the gateway verifies tokens and blocks invalid request sources; Document Service checks permissions on the specific object; the database enforces tenant scope and workload privileges; object storage is private by default. These are **complementary constraints**, not four copies of one vague check.

## 3. Mapping the Layers That Actually Touch Assets

Consider a SaaS with customers **Tenant A** and **Tenant B**, providing document reading, editing, and exporting.

~~~mermaid
flowchart LR
    U["Client / Internet"] --> E["CDN / Gateway"]
    E --> API["Document API"]
    API --> PDP["Policy logic"]
    API --> CACHE[("Private cache")]
    API --> DB[("Database")]
    API --> JOB["Export job store"]
    JOB --> W["Export worker"]
    W --> DB
    W --> STORE[("Private object storage")]
    U --> DL["Download endpoint"]
    DL --> STORE
    API --> AUDIT["Audit / telemetry"]
    W --> AUDIT
~~~

Note that arrows in the diagram depict **intended flow**, not proof that each connection enforces policy. Check alternate entry paths such as internal endpoints, gRPC, DB admin accounts, support tools, backups, scripts, and direct object URLs.

### 3.1. Enforcement Responsibility Matrix

| Layer | Primary security decision/control | Should not be expected to handle alone |
|---|---|---|
| **CDN/edge** | Separate public/private responses, cache policy, TLS termination where appropriate, traffic throttling | Per-document business permissions |
| **Gateway/ingress** | Authenticate callers where appropriate, check issuer/audience, routing, request limits | Actual tenant ownership of each record |
| **Service/API** | Subject–action–resource–context permissions, state checks, field filtering | Limiting all SQL rights if the service is compromised |
| **Domain/policy module** | Define consistent permission rules, distinguish actions | Blocking access automatically if a route fails to call it |
| **Database** | Technical privileges, tenant-scoped queries, RLS/constraints where appropriate | All approval workflows, permissions on cached responses |
| **Cache/search** | Prevent mixing data and permissions across tenants/principals; TTL/invalidation | Fully replacing authorization when returning sensitive data |
| **Queue/job store** | Producer origin, task state, and metadata integrity | Guaranteeing the initiator still holds permission when the worker runs |
| **Worker** | Verify job and resource authority; distrust client-influenced payloads | Using service identity as unlimited authority |
| **Object storage/download** | Private objects, IAM scope, download expiry/conditions | Knowing a user's membership was just revoked if relying solely on presigned URLs |
| **Control plane/admin** | Authorize operational actions, policy edits, break-glass, and auditing | Bypassing permissions by default for "internal staff" |

### 3.2. Defining an Access Path Accurately

An access path is not merely a URL. It can be described as:

~~~text
ENTRY POINT -> PRINCIPAL -> ACTION -> RESOURCE
           -> POLICY DECISION -> ENFORCEMENT POINT
           -> DATA/EXTERNAL SIDE EFFECT -> AUDIT
~~~

For instance, `POST /documents/{id}/export` and the `export-document` job reach the **same document**, yet happen at different times, under different identities, and may generate files from different data. Both must have proper authorization contracts so neither becomes a bypass path.

## 4. Trust Boundaries: Data Passing One Layer Is Not Automatically Trustworthy

At every boundary, ask **who can create or alter information used as authority**.

| Boundary | Values to distrust | Risk if wrongly trusted |
|---|---|---|
| Client → gateway | Unverified tokens, `X-User`, `X-Tenant`, path/query/body | Impersonation or choosing Tenant B |
| Gateway → service | Forwarded headers, claims missing audience, requests bypassing gateway | Bypassing authentication via direct service access |
| Service → policy | Client-sent resource ID, stale metadata | Granting access to wrong object or stale version |
| Service → database | Self-declared tenant context, unscoped queries | BOLA/IDOR, cross-tenant reads/writes |
| Service → cache | Unscoped keys, values written by another producer | Cache hit returns data for wrong principal |
| API → queue | `job_id`, `tenant_id`, `approved=true` | Worker runs unauthorized job |
| Worker → storage | Self-declared object key, wrongly scoped signed URL | Reading/modifying another tenant's files |
| Operator → system | Shared admin accounts, bypass flags, backfill scripts | Disabling all enforcement without approval |

**A verified field may only be trusted within a limited scope.** A token proving identity by issuer and audience does not prove permission to edit a document. A valid webhook signature proves a message matches the partner's key under relevant assumptions, not that the merchant named in the body belongs to that partner.

### 4.1. Identity Headers Injected by Gateway

If the backend relies on `X-Authenticated-User` injected by the gateway, ensure:

1. The gateway **strips or overwrites** any value the client might send.
2. The backend accepts calls only from verified gateway/workload channels.
3. Direct backend connections, debug ports, and service aliases do not create bypass paths.
4. The header has a contract covering format, scope, lifetime, and is never trusted beyond what the gateway verified.

In complex environments, verifying tokens/identities at the service or using service-to-service authentication may fit better than trusting a header forwarded across uncontrolled infrastructure. Select the solution based on the threat model.

## 5. Common Layer Enforcement Bypass Patterns

| Bypass pattern | Normal path | Overlooked path | Consequence |
|---|---|---|---|
| **Direct backend access** | Internet → gateway → service | Calling dedicated service/port bypassing gateway | Evades auth rules, rate limits, or network policy |
| **Sibling route** | `GET /documents/{id}` has authz | `/documents/{id}/preview` lacks authz | Content leaked via preview |
| **Bulk/import** | Single-document edit API checks object | CSV/batch checks only coarse role | Mass unauthorized modifications |
| **Async worker** | API checks permission at job creation | Worker trusts `tenant_id` in message | Exports another tenant's data |
| **Cache-hit bypass** | API authorizes then reads DB | CDN/shared cache serves before auth | Returns another user/tenant's data |
| **GraphQL nested resolver** | Root query has authz | Child resolver fetches attachment by ID | Exposes out-of-scope resources |
| **Storage direct access** | Download via authorizing API | Public object or unrestricted signed URL | Bypasses download/revocation checks |
| **Admin/support** | Users via restricted API | Support script uses global DB admin | Unaudited/unscoped data access/edits |
| **Fallback path** | Policy service up → checks | Timeout → `ALLOW` to preserve uptime | Outage becomes privilege grant |
| **Legacy version** | v2 enforces new policy | v1/old endpoint stays open | Attacker picks weaker version |
| **Event/webhook** | API requires resource permission | Event handler trusts signed body without mapping object | Mutates wrong tenant state |
| **Data pipeline** | App goes through policy service | ETL/backfill writes directly to tables | Skips business invariants and audit |

A list of HTTP routes alone **is not enough**. Inventory protocols, ports, job types, consumers, storage keys, database roles, and admin/restore flows capable of modifying assets.

## 6. Placing Permission Conditions in the Domain, Not Scattered Across Controllers

A common architectural flaw is controller A calling `checkPermission()`, controller B forgetting to call it, and worker C using a different rule set. Proper modularization allows **reusing a unified policy model** while keeping enforcement at distinct execution points.

### 6.1. Unified Policy Model

~~~text
ALLOW document:read if:
  principal is authenticated and valid;
  principal holds membership/grant matching document.tenant_id;
  resource exists and belongs to granted scope;
  classification and additional conditions hold.

ALLOW document:export if:
  all required read conditions hold;
  principal has document:export permission;
  job/resource/snapshot falls within granted scope.

ALLOW document:update if:
  principal has document:update permission on resource;
  document is not locked;
  modified fields fall within permitted scope.

Default: DENY, including when critical decision data is missing.
~~~

This is an **illustrative policy**. In a real product, read conditions are not necessarily a subset of export; write exact business rules. Every critical condition needs a trusted data source and test cases.

### 6.2. Pseudocode Illustrating Enforcement for Document Read API

~~~python
def read_document(request, document_id):
    principal = authenticate(request)
    if principal is None:
        return response(401)

    requested_tenant = request.route_params["tenant_id"]
    try:
        # Tenant from URL is only a selection, not proof of permission.
        if not policy.has_tenant_access(principal, requested_tenant):
            return response(404)

        # Metadata source is server-side, not client body/headers.
        doc = repository.find_metadata(
            document_id=document_id,
            tenant_id=requested_tenant,
        )
        if doc is None:
            return response(404)

        if not policy.can(principal, "document:read", doc):
            audit.denied(principal.id, "document:read", document_id)
            return response(404)

        # Read call still binds object and tenant.
        data = repository.read_document_scoped(
            document_id=doc.id,
            tenant_id=doc.tenant_id,
            expected_version=doc.version,
        )
        if data is None:
            return response(409)
    except PolicyUnavailable:
        audit.policy_unavailable(principal.id, "document:read")
        return response(503)  # Do not open access when decision is missing.

    return response(200, serialize_authorized_fields(principal, data))
~~~

**Pseudocode, not production code:** handle metadata-vs-data consistency, field-level permissions, DB errors, membership revocation, and proper auditing. Returning `404` instead of `403` can reduce object-existence disclosure under some contracts, yet **does not create authorization by itself**. Cache hits, previews, exports, and downloads still require matching permissions.

### 6.3. What the Policy Module Must Provide

- **Clear interface** such as `can(principal, action, resource, context)` with specified return types and errors.
- **Authoritative sources** for membership, ownership, roles, grants, classification, and state.
- **Distinction between DENY and inability to decide**; sensitive callers never convert errors into ALLOW.
- **Versioning/testing** so multiple services deploy consistent logic.
- **Freshness** of permissions across caching, revocation, tenant transfers, and policy updates.
- **Safe contextual auditing** to explain decisions without leaking confidential data.

A central policy service can reduce duplicated logic but introduces a shared dependency. A shared library can be simpler if deployed/tested in sync. Choose based on risk, operability, and required revocation speed.

## 7. Gateway Enforcement: Necessary but Insufficient

Gateways see most requests, making them convenient for authentication and cross-cutting policies. However, a gateway often **lacks full business data** to know which tenant `document_id=123` belongs to or whether Alice may export a document marked sensitive.

### 7.1. Reasonable Division of Labor

| Gateway is typically suited for | Domain service remains responsible for |
|---|---|
| Validating tokens by issuer, audience, expiry, allowed algorithms | Permissions on specific objects/operations |
| Payload limits, rate limits, protecting public routes | Business invariants, ownership, and data fields |
| Blocking non-public admin routes | Checking operator/support scopes |
| TLS termination and contracted forwarding | Distrusting forwarded identity unless origin is proven |
| Access telemetry and coarse technical policies | Business-change and resource-owner auditing |

### 7.2. Direct Backend Invocation

Even when ingress does not expose a Service publicly, inspect:

- Secondary load balancers, legacy ports, alternate DNS/hostnames, IPv6, and test endpoints.
- Kubernetes `NodePort`, host networking, port-forwarding, or admin paths **by effective permissions**.
- Service-to-service traffic from compromised workloads.
- gRPC endpoints or internal APIs accepting the same action without authz.
- Health/debug routes capable of reading data or mutating state.

NetworkPolicies, firewalls, and service meshes reduce unauthorized connectivity; **verify runtime enforcement** and remember network policies do not understand per-document permissions. If a request reaches the service over an allowed channel, the service must still check business permissions.

## 8. Data Layer: Enforcement Directly at Read and Write Time

A service layer might omit a tenant condition in a new query. The data layer should apply complementary bounds depending on storage choices and threat model.

### 8.1. Query Scoping Is Practical Protection

~~~sql
-- :tenant_id comes from server-verified context.
SELECT document_id, tenant_id, title, classification
FROM documents
WHERE document_id = :document_id
  AND tenant_id = :tenant_id;

-- Scope is needed at write time too, not only when reading metadata.
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE document_id = :document_id
  AND tenant_id = :tenant_id
  AND version = :expected_version
  AND status = 'EDITABLE';
~~~

Check the affected row count and `document:update` permission before writing. The queries above **do not cover** sharing permissions or sensitivity labels; apply additional logic accordingly. `:tenant_id` must come from an authoritative source, never blindly bound to client-supplied values.

### 8.2. Row-Level Security, Separate Schemas, or Separate Databases

Comparison of approaches:

| Data design | Benefits | Common bypass pitfalls |
|---|---|---|
| Scoped queries in repository | Easy to integrate into service and test | Developer writes another query forgetting tenant filter |
| Database RLS | Blocks out-of-scope row access at DB | DB role bypass/ownership, forged tenant context, pooled connection state leaks |
| Per-tenant schema/database | Reduces shared state and blast radius | Wrong-tenant router/credential, migrations/backfills using global admin |
| Per-operation separate service/credential | Narrower technical privileges | Workload still retains broad privileges if misgranted or data policy is missing |

**RLS is not a security silver bullet.** With session-variable mechanisms, ensure principals cannot arbitrarily set another tenant context via SQL injection or untrusted paths; ensure application roles lack bypass privileges; ensure pooled connections do not leak context across requests. Having RLS does not mean the service can skip `document:export` or `document:approve` checks.

### 8.3. Preventing TOCTOU and Concurrent State Changes

Suppose Alice is permitted to edit document D in Tenant A at `t0`, but before the write runs, D moves to Tenant B. If the data layer updates solely by ID, it could overwrite Tenant B's document under stale permission. Use conditional writes, transactions, versions/revisions, or appropriate locking to bind permission scope to **the actual mutation**.

No single transaction pattern fits every flow; specify what happens if membership or object ownership changes between reading, verifying, and writing. Asynchronous actions especially require clear expiration rules.

## 9. Cache Is Also an Enforcement Path

A system can check permissions accurately in the service and DB yet still leak data if a **CDN, gateway, or application cache serves a response before the service is invoked**.

### 9.1. Anti-Pattern: Cache-Hit Permission Bypass

~~~python
# UNSAFE: private data returned before authentication/authorization.
def get_document_bad(request, doc_id):
    cached = cache.get("doc:" + doc_id)
    if cached is not None:
        return response(200, cached)

    principal = authenticate(request)
    if principal is None:
        return response(401)
    return response(200, repository.read(doc_id))
~~~

Check permissions before serving private data or design caching **strictly bound to scope and permission freshness**. A cache key containing tenant is still insufficient if users in the same tenant have differing permissions or permissions were revoked.

### 9.2. Cache Design Rules

- **Classify responses:** public, tenant-scoped, user-scoped, or secret.
- Private data must never be shared-cached by a CDN under a generic URL without matching controls.
- Cache keys use **verified tenant/resource/scope**, never treating self-declared `X-Tenant` as authority.
- Cache hits must still satisfy **authorization and field filtering** per contract.
- Cached `ALLOW` decisions need bounded TTL/invalidation so revocations apply within SLA.
- When the policy service is down, never serve sensitive data from cache as an unbounded "fallback."
- Run A → B and B → A tests across cache miss, hit, stale, multi-replica, and real CDN configurations.

Example header for responses disallowed from HTTP caching:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"document_id":"doc-A","title":"Confidential"}
~~~

`Cache-Control: no-store` instructs HTTP-compliant caches; **it does not replace authorization** and does not guarantee a misconfigured CDN with overrides will obey it. When using `Vary` or custom cache keys, still verify live runtime configurations.

## 10. Queues and Workers: Boundaries Must Not Be Circumvented

An export job usually has three security checkpoints:

1. **Job creation:** who requested it, and which resources are they permitted to export?
2. **Job execution:** is this a verified job, matching the right resource/tenant, with policy still valid per contract?
3. **Result download:** who is allowed to fetch the generated file, or what scope/expiry does the issued capability hold?

~~~mermaid
sequenceDiagram
    participant U as User
    participant API as Report API
    participant J as Job store
    participant W as Export worker
    participant DB as Database
    participant OS as Object storage
    U->>API: POST export(document_id)
    API->>API: Authenticate + object/action authz
    API->>J: Save job, requester, scope, revision
    J-->>W: job_id / processing signal
    W->>J: Read job source + status + delegated authority
    W->>W: Verify permissions and state at execution time
    W->>DB: Read with tenant/resource scope
    DB-->>W: Scoped data
    W->>OS: Store private file by job and scope
    W->>J: Update status, audit
    U->>API: GET export(job_id)
    API->>API: Check download permission/capability
    API-->>U: Restricted file/URL
~~~

### 10.1. Do Not Trust an "Already Checked at API" Flag

A job containing `authorized=true` or `tenant_id=B` **is not authority itself** when those fields can be forged or modified. Workers must verify producer, authoritative job store, state, version, verified tenant/resource scope, and time-validity policy. Queue ACLs/IAM reduce unauthorized job injection, but **queue messages do not guarantee business authorization**.

### 10.2. Permissions at Creation Time vs. Execution Time

Two contracts fit different business models:

- **Reauthorize at execution:** worker requires the initiator's permission to still be active before reading/writing.
- **Time-bounded authorized snapshot:** an approved job may complete within a defined scope and window even if membership changes, if the product has a valid reason and clear revocation controls.

Never quietly pick the second merely because it is easier to code. For sensitive data or privilege changes, consider re-checking close to execution time and tightening temporary grants.

### 10.3. Duplicates, Retries, and Replays

Messages can duplicate, jobs can run concurrently, and workers can crash after causing a side effect but before marking `COMPLETED`. Implement a job state machine, idempotency keys/durable constraints, conditional transitions, retry limits, and reconciliation. Administrative replay tools **must not skip authorization** merely for incident recovery.

## 11. Storage and Download Paths: Prevent Object URL Bypasses

Suppose the API serves files through an endpoint enforcing `document:download`, while the bucket holding export outputs is public. Anyone holding the URL can fetch the file **without going through the API**. Application authorization has become optional.

Design requirements:

- Keep buckets/objects private by default; grant no anonymous access beyond reviewed purposes.
- API/worker identities only get read/write access to needed objects; verify effective IAM.
- Never treat an object key/file ID as proof of permission merely because it is hard to guess.
- Store `job → tenant → resource → output` mappings in a trusted source rather than letting users specify keys.
- API download paths must verify principal/action/resource and revocation policies.
- If using **presigned URLs**, acknowledge they are generally **bearer capabilities**: anyone holding the URL can download within its lifetime without necessarily retaining an active API session.
- Narrow URL action/object/duration, avoid logging sensitive URLs, and choose another mechanism if near-instant revocation is required.

**Storage-side authorization does not completely replace domain authorization**; the two layers carry different responsibilities and must coordinate so no detour exists.

## 12. Modularity: Designing Explicit Inter-Module Contracts Instead of Hidden Assumptions

A layer should **provide properties that downstream layers can verify**, rather than merely attaching a "safe" flag.

### 12.1. Identity and Context Contract

Example design-level request context contract:

~~~text
AuthenticatedContext {
  principal_id: verified ID;
  identity_source: trusted issuer/workload;
  audience: permitted service/flow;
  authenticated_at / expires_at: applicable window if needed;
  requested_tenant: selection matched against memberships;
  trace_id: investigative identifier, NOT a permission.
}
~~~

**Never accept client-declared JSON and rename it `AuthenticatedContext`.** Context must be built from server-verified data or verifiable evidence at a trust boundary. Receiving services must know which fields are trusted, within what scope, and what happens if missing.

### 12.2. Contract Between Policy Module and Service

~~~text
Decision {
  principal;
  action;
  resource_id;
  resource_tenant_id;
  applicable_constraints;
  policy_revision;
  result: ALLOW | DENY;
  expiry / freshness: if caching decisions;
}
~~~

Key points:

- Decisions must bind **subject, action, resource, and context**, not merely `isAdmin=true`.
- Never let a service treat `ALLOW document:read` as implicitly granting `document:export`.
- Return explicit results when required data cannot be verified; callers never assume `ALLOW` on dependency errors.
- Document whether policy checks require atomicity with data mutations.
- Version security conditions when multiple services deploy asynchronously.

### 12.3. Worker Contract

A job contract may include `job_id`, verified `initiator_id`, server-mapped `tenant_id`/resource, `action`, `snapshot_revision`, `state`, `expires_at`, `policy_version`, `idempotency_key`. Do not copy long-lived user tokens into queues; avoid giving workers global privileges for a single task.

When authorization must outlive the initiator's session, a **delegated authority** model needs explicit scope, TTL, issuer, and revocation mechanics.

## 13. Defense in Depth Is Not Duplicating a Single Point of Failure

A design with gateway, application middleware, and DB policy appears to have three layers. Yet if all three trust an unverified `tenant_id` supplied by the client, **the same bad input** defeats all three.

### 13.1. Assessing Layer Independence

| Situation | Why it is weak defense in depth | Improvement |
|---|---|---|
| Gateway and service both trust client `X-Role` header | Both layers rely on the same forged evidence | Authenticate header origin and real resource permissions |
| Service and RLS use `tenant_id` from body | Same bad source causes both to permit | Derive tenant membership/ownership from authoritative source |
| Two middlewares call one policy with flawed logic | Doubles the same wrong decision | Negative-test policies and apply independent data boundaries |
| Worker IAM allows all buckets because worker is "internal" | One worker flaw creates system-wide blast radius | True least privilege at storage/DB |
| Gateway has authn but debug port is public | Bypass path skips gateway | Lock down entry points; verify routes/runtime |
| CDN serves personalized cache before API call | Application PEP never executes | Classify responses and disable out-of-scope shared caching |

### 13.2. Balancing Layer Count and Operability

Do not add layers merely for a "pretty" diagram if they mitigate no real risk or create unmaintainable configuration sprawl. An effective PEP needs:

- **Clear goal:** which access does it restrict, under which policy?
- **Mandatory nature:** can any path avoid it?
- **Trust source:** is decision input verified?
- **Failure behavior:** do missing policies/timeouts turn into permissive access?
- **Evidence:** do runtime tests prove it, or is it just config on paper?

This connects **economy of mechanism** with **layering**: layer count is not the measure of security. Right layers, right boundaries, and verifiable enforcement are the goal.

## 14. Fail Securely: Every Layer Needs a Failure Contract

When a layer cannot verify a security condition, **sensitive paths must never fall back into a broader-privilege mode**.

| Failure | Anti-pattern | Design behavior required |
|---|---|---|
| Missing/invalid token | Gateway passes through "because internal route" | Deny or route through separate verified identity flow |
| PDP timeout | Service defaults to `ALLOW` | Do not execute sensitive actions; return appropriate error |
| Tenant metadata fails to load | Use tenant from query/body as fallback | Do not decide permissions without authoritative data |
| Cache unavailable | Fall back to unscoped global cache | Bypass cache safely or degrade while still authorizing |
| Worker job store fails | Worker treats queue event as approved job | Stop/retry per policy; produce no side effects |
| DB RLS/schema config error | Use owner/admin role "to keep running" | Block rollout or halt dependent functionality |
| Storage IAM denies | Retry with higher-privilege service credential | Fix scoped permissions; never bypass |
| Audit pipeline fails | Silently drop mandatory audit logs | Per policy: buffer/degrade/deny sensitive actions |
| Version rollback | Restore legacy route lacking authz | Block unsafe rollbacks or perform controlled migration |

**Fail securely does not mean every failure must shut down the entire platform.** Public or low-sensitivity functions can stay available if isolated and unable to reach protected assets. High-security-impact actions must prioritize **granting no access without proving all conditions**.

### 14.1. "Denial" Must Account for Side Effects

An API returning `403` does not mean enforcement succeeded if an export job was already created, a message pushed to the queue, or a role granted beforehand. Tests must inspect **DB, queue, object storage, events, audit, and external systems**. For multi-service transactions, use outbox/idempotency/compensation appropriately; never promise atomic rollback where none exists.

## 15. Control Plane and Admin Paths Must Remain on the Enforcement Map

Operational tasks typically carry higher privileges than normal request paths: editing IAM, running migrations, viewing customer data, replaying jobs, flushing caches, modifying firewalls, and deploying older versions.

### 15.1. Support and Break-Glass Paths

If support staff need to read tenant data to resolve a ticket, scope permissions by **identity, tenant, ticket, action, and duration** if required by the business model. Never build a `support=true` flag that automatically skips authorization.

For emergency (*break-glass*) access:

- Dedicated identity with minimal privileges capable of addressing the incident.
- Explicit activation criteria and expiration, restricting recipients.
- Auditing/alerting and post-incident review.
- Procedures that still operate when a dependency fails, without becoming a permanent bypass path.

### 15.2. Backfills, ETL, and Recovery

An ETL script writing directly to the DB can skip business validation or mutate the wrong tenant. Define data owners, scope, execution conditions, pre/post checks, rollback/compensation, and audits. **"Internal" script status does not replace authority.** For sensitive data, run through controlled pipelines with reviews and evidence.

### 15.3. Debug, Health, and Legacy Routes

Health endpoints should disclose only necessary status; never return tokens, secrets, configs, or user data. Debug routes, Swagger UI, admin endpoints, metrics, and legacy API versions must be inventoried; observability tools can hold sensitive data and require dedicated authorization.

## 16. Security Invariants for Multi-Layer Architecture

Establish measurable requirements before deployment:

| ID | Invariant to uphold | Evidence |
|---|---|---|
| ML-01 | Every entry path capable of operating on sensitive assets is inventoried with appropriate PEPs | Route, protocol, queue, storage, and admin inventory |
| ML-02 | No direct backend route grants broader impact than the primary path | Direct/alternate entry point tests, network policies |
| ML-03 | Business permissions evaluate trusted principal–action–resource–context | Unit/integration policy tests |
| ML-04 | Tenant/resource ownership never derives from unverified client info | Cross-tenant ID/header/body tests |
| ML-05 | Effective workload/DB/storage permissions limit blast radius | IAM, RLS/scoped query, and object policy tests |
| ML-06 | Cache hits never bypass permission checks or mix tenant data | A → B, B → A, permission revocation tests |
| ML-07 | Workers, batches, and imports enforce the same invariants as single-item APIs | Differential tests and job state tests |
| ML-08 | File download links never exceed scope, lifetime, or revocation model | Presigned URL, direct object access tests |
| ML-09 | Missing permission data or policy failures create no unauthorized side effects | Fault injection and side-effect checks |
| ML-10 | Permission/owner changes between check and use never write the wrong resource | Conditional writes, concurrency/TOCTOU tests |
| ML-11 | Approvals, support, admin, ETL, and backfills have no hidden bypasses | Role/scope review, audit, admin path tests |
| ML-12 | Each module defines explicit trust sources and error contracts | Interface review, threat model, ADR |
| ML-13 | Rollouts, rollbacks, feature flags, and policy updates never re-expose weak legacy paths | CI gates, effective config, regression tests |
| ML-14 | Audits capture sensitive actions and control changes without leaking secrets | Log/permission checks and mock investigations |

These invariants are **illustrative requirements** for a SaaS system, not verified production status.

## 17. Test Suite for Finding Layer Enforcement Bypasses

### 17.1. Scenario Matrix

| Test | Scenario | Expectation | Related |
|---|---|---|---|
| T01 | User A reads authorized document A via gateway | Succeeds, only authorized data/fields returned | ML-03 |
| T02 | User A sends Tenant B document ID via API | Denied, no Tenant B data leaked | ML-04 |
| T03 | User A swaps `X-Tenant`, `X-Role`, or claims admin in body | No privilege escalation | ML-04 |
| T04 | Direct backend call via alternate host/port | Does not bypass authentication/authorization | ML-01, ML-02 |
| T05 | Uses preview/thumbnail endpoint on document B | Does not retrieve unauthorized content | ML-01, ML-03 |
| T06 | Bulk API contains documents A and B | Does not modify/read B; atomicity per contract | ML-07 |
| T07 | GraphQL nested resolver loads attachment B via relation | Resolver leaks no out-of-scope objects | ML-01, ML-03 |
| T08 | Tenant A populates cache; Tenant B requests same URL | Receives neither A's data nor metadata | ML-06 |
| T09 | User loses permission then reads cached data | Obeys defined revocation window | ML-06 |
| T10 | Write runs when tenant metadata changed between check and use | Does not write wrong tenant; safe conflict | ML-10 |
| T11 | Rogue producer pushes export job onto queue | Worker refuses unauthorized job | ML-07 |
| T12 | User had job-creation permission but revoked before execution | Behaves per explicit snapshot/reauthorization policy | ML-07 |
| T13 | Queue replays an already COMPLETED job | Creates no side effects beyond idempotency contract | ML-07 |
| T14 | Worker uses IAM to try reading another tenant's objects/tables | Restricted at data layer by design | ML-05 |
| T15 | Direct object storage access using guessable key | No unauthorized anonymous access | ML-08 |
| T16 | User B uses A's export URL/file | Cannot download unless valid capability per contract | ML-08 |
| T17 | PDP/membership service timeout | Does not default to `ALLOW`, creates no job/DB edits | ML-09 |
| T18 | Cache error or key missing tenant | Does not serve wrongly scoped cache; leaks no data | ML-06, ML-09 |
| T19 | User has read permission but lacks export/delete | Cannot execute unauthorized action | ML-03 |
| T20 | Support operator attempts viewing out-of-ticket tenant | Denied, properly audited | ML-11, ML-14 |
| T21 | Script/backfill or admin API run without authority | Blocked or requires matching permission/approval | ML-11 |
| T22 | Rollback to old route version lacking authz | Gate blocks or prevents old route from serving | ML-13 |
| T23 | Gateway/mesh policy not applied at runtime | Test detects failure; does not report control active | ML-02, ML-13 |
| T24 | Valid token with wrong audience/issuer substituted | Not accepted as identity for target service | ML-02, ML-03 |
| T25 | Properly signed webhook references another tenant's resource | Does not update outside assigned merchant/tenant | ML-04, ML-07 |
| T26 | Service returns 403 after already creating queue message | Test catches unauthorized side effect | ML-09 |
| T27 | Valid share grant exists on one document B | Only action and resource in grant are permitted | ML-03 |
| T28 | Policy version updated in one service while worker lags | Drift detected, does not silently open access | ML-12, ML-13 |

T27 is a positive test: **explicitly granted cross-tenant sharing should not be broken**. Proper isolation and enforcement must support **scoped grants**, rather than turning temporary rights into global ones.

### 17.2. Testing Each PEP Alone Is Insufficient; Test Full Paths

A unit test for `policy.can()` can PASS while a controller forgets to invoke it. A DB RLS test can PASS while a CDN serves cache before hitting the service. Therefore, at minimum run:

1. **Unit tests** for policies and data conditions.
2. **Integration tests** for each API/worker/query/queue path.
3. **End-to-end negative tests** matching the routing, CDN, gateway, and identity topology of the target environment.
4. **Fault injection** for timeouts, missing configs, permission changes, and restarts.
5. **Runtime verification** for live network, IAM, DB role, cache rule, and object ACL enforcement.

Mark `PASS` only after inspecting **responses and actual side effects**; never treat mocked function-call tests as proof of non-bypassability.

### 17.3. Pseudocode for Consistent Cross-Path Testing

~~~python
# Pseudocode outlining a test plan; not executed code for a real app.
cases = [
    ("alice_A", "document:read", "doc_A_public", "ALLOW"),
    ("alice_A", "document:read", "doc_B_public", "DENY"),
    ("alice_A", "document:export", "doc_A_public", "DENY"),
    ("alice_A", "document:update", "doc_A_locked", "DENY"),
]

for principal, action, resource, expected in cases:
    paths = discover_applicable_paths(action)
    for path in paths:
        result = execute_in_test_environment(path, principal, resource)
        if expected == "DENY":
            assert not result.authorized
            assert no_forbidden_database_queue_or_storage_side_effect(result)
        else:
            assert result.authorized
            assert only_expected_scoped_effects(result)
~~~

`discover_applicable_paths` must draw from a **managed inventory**, not guess from route names. Path contracts can impose additional conditions (for instance, export requires higher permission than read); tests must reflect actual rules rather than assuming every ALLOW is identical.

## 18. Change Control to Avoid Accidentally Creating New Layer Bypasses

### 18.1. Before Designing/Writing Code

- Identify assets, attacker capabilities, trust boundaries, and permission requirements.
- Enumerate direct, gateway, queue, data pipeline, admin, and file paths.
- Diagram **PEPs and side effects**; identify the policy owner for each action/resource.
- Select authoritative identity/tenant/ownership sources and error contracts.
- Write an ADR: why the control sits in that layer, risks if it fails, and which complementary layers contain impact.

### 18.2. In CI/CD

A pipeline can verify:

| Gate | What to confirm |
|---|---|
| Route/job inventory | New paths declare resource/action, owner, and authorization point |
| Policy tests | Positive/negative cases, roles, tenants, object-level scope |
| Configuration review | Gateway/mesh, cache, DB/IAM/storage match intended effective permissions |
| Cross-path regression | Single API vs. bulk/import/worker/download enforce consistent protection |
| Error/TOCTOU tests | No ALLOW on failure, no side effects before preconditions hold |
| Release/rollback | Do not re-enable old ports, bypass flags, or broader policies |
| Evidence | Build, policy version, environment, results, and residual risks |

### 18.3. In Operations

- Monitor denials at each boundary, policy service errors, out-of-scope data access, and policy drift.
- Alert when new admin/public routes appear or storage/DB credentials expand.
- Inspect access logs at both gateway and application; never assume "no strange requests" if direct paths skip gateway logging.
- Maintain runbooks to investigate/contain incidents, revoke permissions, and handle queued jobs without disabling security controls.
- Re-review the enforcement map when adding services, transferring ownership, or changing CNI, cache/CDN, database, or async workflows.

## 19. Practical Exercise: Finding Bypasses in a Reporting System

A SaaS has two tenants: **Lotus** and **Harbor**. User Minh belongs to Lotus with `report:read` on public Lotus reports; user Lan belongs to Harbor with `report:read` and `report:export` in Harbor. The system:

- Gateway authenticates all `/api/reports/*` requests, yet an internal service port is reachable from many other workloads.
- `GET /reports/{id}` checks tenant, while `GET /reports/{id}/preview` looks up only by ID.
- The export API checks role and sends `tenant_id` in the body to a queue; the worker uses a credential able to read all reports.
- Redis keys use only `report_id`; CDN caches `GET /api/reports/*` for 15 minutes.
- Export files are written to a shared bucket and downloadable via 24-hour URLs.
- Support team has `/admin/report/reprocess` taking a job ID with no audit logging.
- When the policy service fails, a legacy branch returns `200` from stale cache.

### 19.1. Exercise Tasks

1. List at least **eight bypass paths** or misplaced enforcement points.
2. Build a matrix for gateway, report service, policy, cache, worker, DB, and object storage: what does each layer enforce?
3. Identify **trusted sources** for principal, tenant, report owner, and delegated authority.
4. Propose an export/download flow with proper authorization, idempotency, and revocation policy.
5. Write **six negative tests** and **two dependency-fault/rollback tests**; inspect side effects too.
6. Record an architectural decision: why use a shared policy module while keeping enforcement at service/worker/data?

### 19.2. Suggested Solution

**Notable bypasses:** unblocked direct service port or missing workload identity; preview lacking object authorization; worker trusting self-declared tenant; overly broad service credential; Redis key mixing tenants; CDN serving cache prior to API; download URLs misaligned with desired permission/revocation model; admin reprocess lacking authorization/audit; legacy fail-open on PDP failure.

**Proposed matrix:**

| Layer | Primary responsibility | Evidence |
|---|---|---|
| Gateway/ingress | Authentication, routing, deny public admin, request limits | Token and direct-route tests, effective network |
| Report service | Membership, `report:read/export` on real report/tenant, field limits | BOLA/IDOR and permission matrix tests |
| Policy module | One consistent permission contract, versioned, explicit errors | Unit/integration policy cases |
| Cache | Private scoped keys, authorize on hit/miss, revocation TTL, CDN no-store | A → B, stale cache, grant revocation tests |
| Job store/worker | Verify job origin, scope, expiry, resource, and idempotency | Fake/replay/revoked job tests |
| DB/storage | Scoped queries/IAM, private objects, permission/capability download paths | Effective role, out-of-scope object tests |
| Admin/support | Identity, ticket/scope/time/audit, no implicit bypass | Unauthorized reprocess and audit tests |

**Proposed tests:** Minh opens Harbor preview; Minh swaps `tenant_id` to Harbor in job; Minh hits direct backend route; Lan hits cache right after Lotus request; worker receives forged message; Minh tries downloading Harbor file; policy times out with stale ALLOW cache present; rollback re-enables unauthorized legacy export. For each test, verify **no content disclosed, no file created, no DB mutated, no unauthorized job queued**.

**Architectural decision:** use a shared policy module to eliminate divergence across `report:*` rules; place PEPs at Report Service and Worker because they trigger business effects, add tenant scope/least privilege at data and storage, separate public/private caches, and verify direct paths. A central policy server cannot protect a route that never calls it; network isolation alone does not understand report ownership.

## 20. Final Pre-Deployment Checklist

- [ ] Every entry point to data and actions is inventoried: gateway, direct service, sibling APIs, GraphQL, batch, import, worker, admin, and storage.
- [ ] A trust boundary diagram and module/layer → asset → action → PEP → owner matrix exist.
- [ ] Authentication, authorization, tenant scope, business validation, and data access are clearly separated.
- [ ] Principal/tenant/resource owner are verified from authoritative sources rather than trusting self-declared headers/bodies.
- [ ] No sensitive route relies solely on an "already passed gateway" assumption.
- [ ] Domain service verifies exact action/resource; read does not implicitly grant export/update/delete.
- [ ] Queries/DB roles/RLS/constraints restrict real access; tested across tenants and state changes.
- [ ] Cache hits, CDN, search, counts, and export artifacts never serve data ahead of valid mediation.
- [ ] Queues/jobs/workers verify producer, job permissions, object, state, and freshness of authority.
- [ ] Object storage is private by default; download permissions/presigned URLs/TTLs follow explicit contracts.
- [ ] Workload identities, network, IAM, and data permissions follow least privilege.
- [ ] Policy module has explicit contract, versioning, trusted data sources, and non-fail-open error behavior.
- [ ] Complementary layers do not trust the same flawed parameter; common-mode failures have been evaluated.
- [ ] Admin/support/ETL/backfill/replay/break-glass paths have permissions, scope, expiration, and audit.
- [ ] Direct-route, cross-tenant, sibling-endpoint, cache-hit, fake-job, direct-storage, and policy-timeout tests passed.
- [ ] Every denial test verifies zero side effects in DB/queue/storage and external services.
- [ ] Rollouts/rollbacks, feature flags, and legacy versions cannot resurrect bypass paths.
- [ ] Evidence exists for effective runtime configuration, policy version, build, owner, and residual risks.
- [ ] A re-evaluation process exists when adding services or changing trust boundaries, caches, IAM, topology, or business actions.

**Conclusion:** **Modularity and layering** make systems easier to design and maintain, yet a security layer has value only when **every required access path genuinely traverses its enforcement**. Never equate "authenticated request" with "authorized action on resource," nor "internal service" with "trusted source." Separate responsibilities clearly across gateway, domain, data, worker, cache, and storage; define permission and failure contracts; eliminate unnecessary access paths; and test **normal, secondary, and failure paths** to assemble secure-design evidence prior to deployment.
