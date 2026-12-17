# What Is a Trust Boundary? Identifying and Protecting Trust Boundaries in System Design

A web application may work properly in standard tests yet still suffer privilege escalation if the backend **trusts an `isAdmin` field sent by the browser**, or if a worker **trusts the message body in a queue** as an approved decision. In both cases, information originating from a low-trust zone has been **elevated into authority** in a higher-privilege zone without proper verification.

A **trust boundary** is **a boundary between components, principals, environments, or data that have different trust assumptions and privileges**. When data, requests, or execution authority cross that boundary, the system must determine **who is providing the information, what information can be trusted, which actions are permitted, and which controls are mandatory before use**.

In the **Trust Boundaries** chapter of the **Secure Design Principles** module, understanding and identifying trust boundaries is a foundational skill for applying **least privilege, secure defaults, fail secure, defense in depth**, and reducing the **attack surface**. It is also an important part of **threat modeling and evaluating architectural decisions before deployment**.

**Learning objectives:** After this lesson, learners can explain trust boundaries with examples, distinguish a boundary from a trust zone and a network perimeter, identify data/privilege paths on a DFD diagram, detect where the system trusts the wrong source, design controls at boundary crossings, test failure cases, and record architecture review evidence.

## 1. Trust Boundary: Definition Through Three Components

To find a trust boundary, ask three questions:

1. **Who are the two sides?** For example, the user's browser and the API; the API and the database; service A and service B; the deployment pipeline and production; tenant A and tenant B.
2. **Do privilege levels and assumptions differ?** The browser can modify any request; the API has credentials to read the DB; a worker has permission to create files; KMS has permission to decrypt keys; an operator can change configuration.
3. **What crosses the boundary?** Data, claimed identity, tokens, execution privileges, files, messages, query results, configuration, or a side effect.

If an unverified input or result from the less-trusted side is used as **authenticated data, an authorization decision, a system path, or an execution command** on the higher-privilege side, that is where controls are required.

### Simple example

A user calls:

```http
POST /api/orders/842/approve
Authorization: Bearer <access-token>
Content-Type: application/json

{"approverId":"ceo","approved":true}
```

The API **cannot** accept the approval request solely because the body states `approved: true`. Instead, the backend must verify identity from valid authentication evidence, evaluate whether the actor has the `order.approve` permission on **order 842**, check state and business rules, and only then produce side effects. When the backend lets the `approverId` field from the request self-identify the approver, it has **equated a claim with authority**.

### Trust in a source is not a fixed attribute

An external system is not by default completely trustworthy or completely worthless. We can **trust a specific piece of information** after verification while **not trusting other information**:

| Source | What can be verified/trusted? | What must not be inferred automatically |
| --- | --- | --- |
| Properly validated access token | Identity, issuer/audience, expiration, and appropriately signed claims | Permissions on every object, roles in another tenant, or permissions valid forever |
| Webhook with a valid signature | The message came from the party holding the corresponding signing key, and content integrity is protected per the protocol | That a business state transition is allowed, or that the event has never been processed |
| Queue message with ACL | The broker only allows authorized producers to publish messages into the corresponding stream | That every field in the message is valid or that the job has been authorized |
| Data returned by the DB | The record stored in the DB at the time of the query | That the data always belongs to the right tenant, is free of tainted old input, or is permitted to be returned to the caller |
| TLS/mTLS service connection | Channel and peer identity according to verified certificates | That the peer has permission to perform all business actions |
| Separate container/namespace | Certain resource and OS boundaries if configured properly | That there is no escape path, or no shared kernel or cloud privileges |

**Trust is a relationship scoped by purpose and context**, not a `trusted=true` label attached to an entire network or service.

## 2. How Trust Boundaries Differ from Trust Zones, API Boundaries, and Network Boundaries

Related terms often appear on the same diagram, but they are not synonymous.

| Term | Meaning | Example |
| --- | --- | --- |
| **Trust zone / security domain** | A zone with a relatively uniform set of assumptions and policies | Internet client; backend runtime; private data plane; admin/control plane |
| **Trust boundary** | Where communication/privilege transfer occurs between two zones with different assumptions | Browser sending a request to the API; worker writing to object storage |
| **Network boundary** | Connectivity/routing boundary, typically controlled by a firewall or NetworkPolicy | Internet → VPC; namespace A → B |
| **API boundary** | The point exposing the call contract and receiving data | REST/RPC endpoint, webhook, SDK |
| **Privilege boundary** | Where a lower-privilege actor affects higher-privilege functionality/permissions | API user → worker with service credentials; app → KMS |
| **Data classification boundary** | Where information moves to a different sensitivity scope or recipient | Internal information → export/download; logs → partner dashboard |

**An "internal" network is not automatically a uniform trust zone.** Service A and B in the same VPC may process data for two tenants or hold very different privileges. A public API may require both authentication and authorization; an API running solely in a private network must still enforce business authorization when callers have different privilege scopes.

### A boundary is an architectural concept, not just a border on a diagram

Drawing a rectangle around "backend" helps illustrate the layout, but it **does not prove** controls exist there. It is necessary to specify the endpoint, middleware, identity verifier, policy enforcement point (PEP), IAM, database constraints, or validation that actually **blocks unauthorized operations**.

Conversely, a boundary **can exist within the same process**: user-supplied data entering a parser or template engine; untrusted plugin code calling a host API; a multi-tenant service sharing memory/cache. Having no external firewall does not mean no trust boundary exists.

## 3. Why Do Trust Boundaries Matter?

Most architectural boundary flaws occur when a system **overestimates the trust level of one side**:

- **Client-side authorization:** hiding an admin button in the UI while the backend allows direct requests.
- **Header spoofing:** the backend trusts `X-User-Id`, `X-Tenant-Id`, or `X-Admin` sent by the client without verification by a trusted gateway.
- **BOLA/IDOR:** a valid user swaps an ID to access another object because the backend only checks whether they are logged in.
- **Untrusted deserialization:** uploaded data is deserialized or decompressed using a parser capable of executing dangerous actions.
- **SSRF:** a user controls a URL that a high-privilege backend fetches, leading to internal networks, metadata/credentials, or third-party services.
- **Queue/job forgery:** a broadly privileged worker trusts a message containing `approved: true` or a self-declared tenant.
- **Cross-tenant cache leakage:** a cache key lacks tenant scope, serving tenant B's data to A.
- **Control-plane bypass:** a deployment or support role can modify IAM, policies, routing, or backups without change controls.

Identifying boundaries early helps designers ask **"what information must be verified before transitioning into a higher-privilege scope?"** instead of waiting for a pentest to uncover a specific endpoint flaw.

## 4. Invariants Required at Every Trust Boundary

A **security invariant** is a condition that must continue to hold across all execution paths and failure cases within the chosen scope.

> **TB-01 — Identity:** Do not turn a self-declared `userId`, role, or tenant into an authenticated principal without the required authentication evidence and checks.

> **TB-02 — Authorization:** Do not turn "having a session" into permission to act on every resource. Permission depends on the verified actor, action, resource, and context.

> **TB-03 — Data integrity:** Input from a less-trusted zone must not become SQL, system commands, file paths, policies, or business decisions without appropriate controls.

> **TB-04 — Output confidentiality:** Sensitive data must not cross to a less-privileged recipient, including via responses, downloads, logs, errors, caches, analytics, or metadata.

> **TB-05 — Asynchronous flow:** Jobs, webhooks, and events may only execute according to verified scope/permissions/state; a message by itself is not a `Permit`.

> **TB-06 — Failure behavior:** Missing identity, timeouts, policy errors, parse errors, or unclear context must stop/defer sensitive operations; never fall back to admin/global scope.

> **TB-07 — Privilege separation:** When a low-privilege component is compromised, its IAM/DB/storage/secret permissions must not automatically unlock all data or the control plane.

> **TB-08 — Auditability:** Critical decisions and actions have appropriate evidence without logging exposed secrets or unnecessary sensitive data.

Invariants must be accompanied by **scope**. For example, a public website can return content to unauthenticated users; that does not allow returning private reports. A trust boundary does not mean every piece of data must be authenticated before it can be used.

## 5. Drawing a Data Flow Diagram (DFD) to Find Boundaries

A **Data Flow Diagram** is a useful way to represent a system prior to implementation. A common model consists of:

- **External entity:** browser, partner application, operator, or external service.
- **Process:** API, worker, identity service, payment service, parser, policy engine.
- **Data store:** database, object storage, cache, queue/job registry, secret store.
- **Data flow:** HTTP request, event, file, DB query, token, policy result, or control message.
- **Trust boundary:** a line separating zones with different assumptions and privileges.

### Example: multi-tenant report export application

```mermaid
flowchart TD
    EXT["External: client A/B<br/>untrusted input"] --> EDGE["Entry: API / gateway"]
    EDGE --> ID["Identity + membership verification"]
    EDGE --> API["Business API / PEP"]
    API --> PDP["PDP / authorization"]
    API --> DB[("DB: reports and tenant scope")]
    API --> Q["Job registry / queue"]
    Q --> WORKER["Dedicated worker identity<br/>verifies job and scope"]
    WORKER --> DB
    WORKER --> OBJ[("Private object storage")]
    EXT --> DOWNLOAD["Download API / download permission"]
    DOWNLOAD --> OBJ
    OPS["Operator / control plane"] --> POLICY["IAM / config / policy"]
    POLICY --> API
    POLICY --> WORKER
```

In this diagram there are at least four **boundary types**: client–API; API–data store; queue–worker; and control plane–data plane. Reviewers need to **mark boundaries on every arrow where privileges change**, not only on Internet-facing paths.

### Companion table for the diagram

| Flow across boundary | Data/privilege crossing | Mandatory control | Failure behavior |
| --- | --- | --- | --- |
| Client → API | Token, resource ID, tenant selector, JSON | Authentication, membership, schema, object/action authz | Reject, no side effects |
| API → DB | Tenant-scoped query | Scoped queries, narrow DB privileges, RLS when appropriate | Do not drop filter to retry |
| API → Queue | Job ID, actor, action, resource, tenant | Only trusted sources may create scoped jobs | Do not enqueue if not approved |
| Queue → Worker | Message and task context | Verify job from trusted source, state, scope, and permissions | Hold/reject job |
| Worker → Storage | Output file and metadata | Private write permissions, object/prefix limits | Do not publish wrong output |
| Download → User | Private report content | Current download permission or valid capability | Do not disclose file |
| Operator → Config | IAM, policy, routing | Administrative authorization, approval, audit | Rollback/halt dangerous changes |

**Sufficiency table:** For every arrow involving sensitive data or privileged actions, the reviewer must be able to identify **which source is the authority**, **what needs to be verified**, **who enforces it**, and **the denial outcome**. An arrow without an accountable control owner is a gap that needs clarification.

## 6. Crossing the Boundary from Client to API: Verifying Identity, Tenant, and Permissions

A browser or mobile app **is not a trusted environment just because it was released by the same development team**. Users can modify requests, proxy HTTP, replay tokens, change parameters, bypass the frontend, or write custom clients. A secure backend does not take privileged decisions from UI state.

### 6.1. Distinguishing claims, evidence, and authorization decisions

Suppose an endpoint receives:

```json
{
  "tenantId": "tenant-B",
  "reportId": "R-42",
  "role": "admin",
  "exportAllowed": true
}
```

This is **request data**, not an authorization decision. Three distinct steps must occur:

1. **Authentication:** Which identity is using valid credentials, and does the token have the appropriate issuer/audience/expiry?
2. **Tenant binding:** Is that person permitted to operate in the selected tenant?
3. **Authorization:** With the verified actor and tenant, do they have `report.export` permission on **specifically** report R-42 in its current state?

A user with permissions in tenant A does not thereby have permissions in tenant B. A logged-in user is not automatically permitted to read every ID.

### 6.2. TypeScript example: turning untrusted input into verified context

```ts
type VerifiedContext = {
  principalId: string;
  tenantId: string;
  membershipVersion: number;
};

type Decision = "PERMIT" | "DENY" | "INDETERMINATE";

// Illustrative pseudocode, not an existing library/framework.
async function exportReport(request: Request, reportId: string) {
  const principal = await identity.requireVerifiedPrincipal(request);
  if (!principal) return response(401, { code: "AUTH_REQUIRED" });

  // Client may propose a tenant, not self-confirm membership.
  const selectedTenant = parseTenantSelector(request);
  const context: VerifiedContext | null =
    await membership.resolveForPrincipal(principal, selectedTenant);
  if (!context) return response(403, { code: "TENANT_FORBIDDEN" });

  const report = await reports.findWithinTenant({
    tenantId: context.tenantId,
    reportId
  });
  if (!report) return response(404, { code: "NOT_FOUND" });

  let decision: Decision;
  try {
    decision = await policy.evaluate({
      subject: context.principalId,
      tenantId: context.tenantId,
      action: "report.export",
      resource: report.id,
      state: report.state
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

  const job = await jobs.createScoped({
    requestedBy: context.principalId,
    tenantId: context.tenantId,
    action: "report.export",
    reportId: report.id,
    expectedVersion: report.version
  });
  return response(202, { jobId: job.id });
}
```

**Review checkpoints:** `resolveForPrincipal` does not trust self-declared headers; `findWithinTenant` actually scopes the query; authorization controls reside on the backend; only a valid `PERMIT` creates a job; and the service account's job-creation permission does not automatically open global scope. If the service exposes `GET /exports/{jobId}/download`, the download path needs independent controls—never assume knowing a job ID is sufficient.

### 6.3. Why placing middleware does not prove full protection

Authentication middleware may run on `/v2` yet be missing on `/v1`, a GraphQL resolver, RPC, or a debug route. **Non-bypassability** requires every path reaching the same data and side effects to undergo corresponding controls. Testing must cover **route inventory and alternative paths**, not just inspecting one controller.

## 7. Input Boundary: Syntactically Valid Data Is Not Necessarily Semantically Safe

When data enters a process, it transitions from an **externally controlled representation** into structures that code relies on. This boundary is especially critical for JSON, XML, archives, templates, SQL, shell commands, URLs, images, or complex formats.

### 7.1. Different layers of checks are not interchangeable

| Check type | Example | What has not yet been proved |
| --- | --- | --- |
| **Parsing** | JSON is syntactically valid | Whether fields hold valid permissions or avoid side effects |
| **Schema validation** | `count` is an integer 1–100 | Whether the user is allowed to use that action or resource |
| **Canonicalization** | Path is normalized according to rules | Whether the target path lies within an allowed directory |
| **Authorization** | Actor has `document.read` on document X | Whether document X's content is safe to use as commands/code |
| **Content handling** | File is PDF/image per format check | Whether the parser is bug-free or the file contains malicious content |
| **Output encoding** | Text is escaped for HTML context | Whether every field in the response may be disclosed or is authorized |

A request with a valid UUID `tenantId` can still point to someone else's tenant; **schema validation does not replace authorization**. A payload with a valid signature can still request an invalid business state transition.

### 7.2. Questions for parsers and canonicalization

- Are there limits on **byte size, depth, element count, and CPU/time/memory** before parsing?
- Does the system have **multiple parsers or encodings** causing the gateway and backend to interpret the request differently?
- Are files/paths/URLs normalized using consistent rules before the scope verification step?
- When unknown fields, duplicate JSON keys, or mismatched types appear, does the system **reject or arbitrarily interpret** them?
- Is XML parsed with unnecessary dangerous features, excessive decompression allowed, or untrusted object deserialization used?
- If a parser fails, is there a fallback to a less safe mechanism to "try to process it anyway"?

**Reducing the attack surface** can be more effective than building overly complex fallback parsers/formats. Only support business formats that are truly needed and test error paths before accepting external files.

### 7.3. Protecting data used as statements/commands

```ts
// WRONG: directly concatenating input into SQL.
const sqlUnsafe = "SELECT * FROM reports WHERE id = '" + reportId + "'";

// BETTER: parameterized query with verified scope.
const report = await db.query(
  "SELECT id, tenant_id FROM reports WHERE id = $1 AND tenant_id = $2",
  [reportId, verifiedContext.tenantId]
);
```

Parameterized queries reduce SQL injection, but **do not by themselves prove scope is verified**; `verifiedContext` must be built from a trusted source. Similarly, never concatenate user input into shell commands, dynamic code, or overly broad IAM configurations.

## 8. Service-to-Service Boundary: Internal Network Does Not Mean Every Caller Is Trusted

Microservice A calls Microservice B over a private network. Both may be operated by the same company, yet **their capabilities and business permissions differ**.

**Common misconception:** "A uses mTLS, so B automatically trusts `X-User-Is-Admin` sent by A." mTLS can tell B **workload A's identity**, but it does not automatically prove a specific user **is authorized to perform an action on a resource**. If A serves multiple tenants or is compromised, B can become a **confused deputy**: a higher-privilege component exploited to execute requests beyond the caller's authority.

### Contract when crossing a service boundary

1. **Peer identity:** B authenticates workload A using an appropriate mechanism (mTLS, workload identity, tokens with audience/scope).
2. **Delegated authority:** If B acts on behalf of a user, there must be proper evidence/delegation for **principal, tenant, action, and target**; do not merely trust plain text headers.
3. **Resource authorization:** B checks permissions at the point of use; do not treat "A already checked" as a permanent guarantee when other call paths exist.
4. **Least privilege:** A's credentials may only call the APIs of B it needs; B does not expose admin endpoints to the entire VPC by default.
5. **Replay/expiry:** Delegated tokens, requests, or jobs have appropriate lifetimes, audiences, and revocation mechanisms.
6. **Error handling:** Missing evidence or authorization dependency failures must not lead to execution.

For systems with a **trusted API gateway** issuing identity context, the backend may accept headers set by the gateway **only when** there are guarantees that the backend cannot be called directly by clients, client-supplied headers are stripped/overwritten, and the gateway → backend connection is authenticated. This rule must be verified through configuration and bypass testing, not just documentation.

## 9. Queue and Worker: The Boundary Between "a Request" and "an Action"

A message in a queue is typically processed later, in a different process, with **broader service privileges than the user who submitted the request**. The boundary does not lie solely at the network; it lies at the moment data from the queue is turned into a DB read, an email send, or file creation.

```json
{
  "jobId": "job-28",
  "tenantId": "tenant-B",
  "reportId": "R-42",
  "approved": true
}
```

The message above **does not self-prove** that the job is valid. If a producer is compromised or misconfigured with publish rights, the `approved` field is a forgeable claim.

### Proper boundary-handling flow

```mermaid
sequenceDiagram
    actor C as Client
    participant API as API/PEP
    participant R as Trusted Job Registry
    participant Q as Queue
    participant W as Worker
    participant P as Policy/DB
    participant S as Private Storage
    C->>API: Request export
    API->>P: Verify actor, tenant, permission, and resource
    P-->>API: Permit
    API->>R: Save scoped job, state, version
    API->>Q: Enqueue jobId
    Q->>W: JobId
    W->>R: Read job from trusted source
    W->>P: Verify scope/validity before execution
    alt Valid
        W->>S: Create private file
        W->>R: Mark READY if job/state unchanged
    else Invalid or unverifiable
        W->>R: HOLD/REJECT, do not publish result
    end
```

**Additional conditions:** Only eligible producers may create jobs, the worker has restricted DB/storage permissions, job transitions use transactions/leases/idempotency, outputs remain private if commit fails, and the download path checks permissions per policy. If a user's permission is revoked between job creation and execution, a **grant validity rule** must be defined rather than implicitly using stale permissions indefinitely.

### Preventing trust-context leakage

A shared worker may process A immediately after B. If tenant context is stored in a global variable, a connection pool is not reset, or temporary directories are not cleaned up, B's data can appear in A's output. Every job must carry trusted context with its **own lifecycle**, reset mechanisms, and testing with interleaved jobs.

## 10. Webhook Boundary: Source Verification Is Not Enough to Trust Business Outcomes

External webhooks can be a valid integration mechanism, but the request still crosses the boundary between a **partner system and the internal application**. A `{"paid":true}` payload cannot automatically update a transaction without verifying source, integrity, and business relationships.

### Conditions to specify in a webhook contract

- **Source and integrity:** Verify signature/MAC or appropriate authentication over the specified bytes; protect keys and rotation.
- **Freshness/anti-replay:** Timestamps, event IDs, deduplication, time window limits; handle duplicates and out-of-order delivery.
- **Resource context:** Which partner account, merchant, tenant, and transaction does the event belong to; never trust an unverified standalone ID.
- **State transition:** An event with a valid signature does not automatically allow `PENDING → PAID` if the amount, currency, or reconciliation state is wrong.
- **Idempotency and side effects:** Delivering an event twice must not fulfill goods or transfer money twice outside the rules.
- **Error codes and audit:** Clients receive generic errors while internal records retain sufficient forensic evidence without logging secrets.

**Verifying message integrity** is one boundary control; **authorizing state changes** is another. Both are needed because even a legitimate partner can send buggy data, replays, or wrong account references.

## 11. Outbound Boundary and SSRF: High-Privilege Server Receiving a URL from the Client

A trust boundary also appears when **the server actively makes outbound connections**. For example, an application has an "import document from URL" feature:

```http
POST /imports/from-url
Content-Type: application/json

{"sourceUrl":"https://example.invalid/document.pdf"}
```

If the server can reach a private network or cloud metadata service, letting **the client freely choose the URL** can turn the server into a **confused deputy**. **Server-Side Request Forgery (SSRF)** risk is not just reading an odd URL, but borrowing the **backend's network position and execution privileges** to access places the client is not allowed to reach.

### Control layers to consider

| Boundary | Rule to clarify |
| --- | --- |
| **User input → URL parser** | Allow only required schemes; restrict URL, credentials, ports, and syntax |
| **Domain/DNS → network destination** | Verify destination address against policy; do not inspect only the hostname string |
| **Redirect → new destination** | Re-validate every destination after a redirect; disable redirects if unnecessary |
| **Backend → internal network** | Egress firewall/proxy and restricted network privileges; block unnecessary access to metadata/admin endpoints |
| **Remote response → parser** | Limit time/size/content-type, prevent excessive decompression, do not execute content |
| **Stored result → user** | Only publish files that pass checks and match permissions; keep contents out of wrong-scope logs/responses |

**DNS rebinding, alternate IP representations, redirects, and discrepancies between check time and connection time** must be considered in the design. When only fixed partner sources are needed, **domain/endpoint allowlists and restricted egress** are far easier to evaluate than "allowing any public URL."

### Compact decision diagram

```mermaid
flowchart TD
    INPUT["Untrusted URL"] --> PARSE["Parse, validate scheme/port/host"]
    PARSE --> POLICY{"Is source allowed?"}
    POLICY -->|"No"| BLOCK["Reject"]
    POLICY -->|"Yes"| NETWORK["Egress policy / proxy controlling destination"]
    NETWORK --> RESPONSE["Limit bytes, time, type; parse safely"]
    RESPONSE --> STORE["Store private / check before release"]
```

Do not claim **"SSRF is blocked" using only a URL regex check**. You must verify DNS, redirects, actual destination IP, outbound connection paths, and the process's internal network privileges.

## 12. Data Boundary: Database, Object Storage, Cache, and Outputs

### 12.1. Stored data does not automatically share the reader's privileges

A DB record may contain data previously submitted by a client or partner. When a service reads it back, the data **does not become semantically trustworthy** just because it was stored in an internal table. For example, filenames, recipient emails, markdown, HTML, or URLs in records still need validation/encoding before use in another context.

Likewise, a syntactically valid SQL query result can return **tenant B's** data for a **tenant A** request if the data access layer lacks tenant scoping.

### 12.2. Execution privileges beneath the API

In a shared-DB model, controller-level checks can be combined with scoped queries and Row-Level Security (RLS) where appropriate. However, understand the limits:

```sql
-- Illustrative query binding tenant with verified data.
SELECT id, tenant_id, title
FROM reports
WHERE id = $1
  AND tenant_id = $2;
```

- `$2` must be the tenant context verified by the backend, **not a self-declared header**.
- Runtime roles should not hold admin, superuser, `BYPASSRLS`, or unnecessary policy-modification privileges.
- An RLS policy relying on a custom session variable can be subverted if the same DB role allows arbitrary SQL that alters that variable; evaluate the **context source and effective privileges**.
- With connection pools, tenant context must be set and cleared accurately per **transaction and physical connection**; never leak across two requests.
- Backups, ETL, reporting, migrations, and support tools are **separate boundary crossings** if they use different credentials, and are not automatically protected by controllers.

### 12.3. Storage and capabilities

A PDF in a shared bucket must not be public merely because its filename is hard to guess. The download API path must **authenticate/authorize on the specific object**, or use a **signed URL/bearer capability** explicitly designed for permissions, scope, lifetime, and revocation.

**Capability URLs are not inherently a bypass**: if permission is represented directly by an unforgeable URL, the holder receives a bounded capability per policy. However, issuing the URL must be authorized; tokens can leak via logs/referrers/email; and revocation within the validity window must be evaluated.

### 12.4. Output and metadata

**Data leaving the system also crosses a boundary.** Response projection, field-level authorization, output encoding, cache-control, log redaction, and sharing policies are corresponding controls. An error returning a stack trace containing tokens, a `count` endpoint revealing another tenant's customer count, or a CDN serving private responses between two users are all information boundary failures.

| Data leaving the protected zone | Checkpoints |
| --- | --- |
| JSON API | Only allowed fields; do not serialize internal models containing secrets |
| HTML/template | Context-aware encoding; do not trust previously stored content |
| Downloads/exports | Download permission, object ownership, content disposition/type, private storage |
| Search/analytics | Apply data scoping before computing aggregations or sensitive facets |
| Logs/traces/metrics | Minimize PII, do not log credentials or tokens, scope viewer permissions |
| Outbound email/webhook | Verified recipients/destinations; do not send another tenant's content |

## 13. Tenant Boundary: Same Service Does Not Mean Same Trust Domain

In SaaS, the API, database, queue, and workers may be shared between tenants A and B. In that case, the trust boundary **does not necessarily align with the physical boundary of the service**. A shared process must still distinguish identities, data, and permissions between tenants.

### Common trust-transition paths

1. User A selects `tenant=B` in the body → the backend must verify membership and action/resource permissions, not use it directly.
2. API A reads report `B-42` by ID → the DB/repository must enforce tenant and object permissions.
3. A shared worker just finished job B → the next job A must not inherit B's context, temp files, or DB connection state.
4. Cache key `report:42` → can collide across tenants; must be namespaced by tenant and have cache read authorization.
5. A shared search index/analytics engine → filters, aggregations, and exports must retain the verified tenant scope.
6. Support tools able to read multiple tenants → require separate privilege policies, not default access for all staff.

### Example risk from cache and state

```ts
// WRONG: the same ID can exist in tenants A and B.
const unsafeKey = (reportId: string) => `report:${reportId}`;

// Better namespacing when tenantId is verified.
const scopedKey = (tenantId: string, reportId: string) =>
  `tenant:${tenantId}:report:${reportId}`;
```

**A namespace is not an ACL**. If an actor can connect to Redis and read any key, the `tenant:A` prefix does not isolate data. You must check **service privileges, request scope, keys/TTLs, data classification, and cache invalidation**.

### A single user may belong to multiple tenants

They may be an admin of A but a viewer of B. The tenant selector is a **selection input**, whereas membership, roles, and current permissions are **verification outputs**. The backend must not reuse `isAdmin=true` cached for A when acting in B. This is a context boundary even though both requests use the same access token or login session.

## 14. Control Plane Boundary: When Configuration Becomes Privileged Behavior

An easily overlooked trust boundary is **from configuration/orchestration to production execution privileges**. Someone modifying IAM, KMS grants, tenant routing, container images, deployment pipelines, firewalls, or backups can affect data they cannot access directly via the API.

```mermaid
flowchart TD
    DEV["Developer / build pipeline"] --> APPROVAL["Review / policy / artifact validation"]
    OPS["Operator / support"] --> APPROVAL
    APPROVAL --> CTRL["Control plane with deployment privilege"]
    CTRL --> IAM["IAM / KMS / tenant routing"]
    CTRL --> PROD["Production workloads / data plane"]
    IAM --> PROD
    ENDUSER["End user"] --> API["API business authorization"]
    API --> PROD
```

Boundary questions to ask:

- **Who can grant permissions to themselves?** Can a single shared role modify policies, approve them, and execute them?
- **Who can deploy a build that alters authz?** How are source code review, artifact signing, pipeline controls, and production environments protected?
- **Who can change tenant routing or key mapping?** A single mistake could route tenant A to B's DB/bucket.
- **Who can disable audit or delete logs?** Monitored actors should not be able to easily destroy all evidence.
- **Are break-glass procedures bounded?** Emergency access requires identity, purpose, scope, time limit, and post-incident review.
- **Are service permissions managed as code?** A single infrastructure IAM misconfiguration can nullify business-layer checks.

**Not every operator is an attacker**; you must still threat-model mistakes, compromised credentials, or insider abuse. When services hold broad privileges, boundaries need **separation of duties, least privilege, strong authentication, change approval, independent logging, and safe rollback**.

## 15. Choosing the Right Control for the Boundary Type

There is no "single middleware protecting every boundary." Identify **what needs to be trusted** and select the appropriate mechanism:

| Question at the boundary | Typically appropriate mechanism | Cannot be replaced by |
| --- | --- | --- |
| Who is the caller? | Authentication, verified signed tokens, mTLS/workload identity | Internal hostname, `userId` in body |
| What is the caller allowed to do? | Authorization by actor/action/object/tenant, PEP and policy | Token authentication alone or hiding UI buttons |
| Is the input well-formed/in-scope? | Schema validation, bounded parsers, canonicalization, parameter binding | Checking only that the request is valid JSON |
| Is the outbound path safe? | Egress policy, allowlists, URL/DNS/redirect checking, HTTP client restrictions | Simple URL regex or assuming "Internet URL" |
| Is the output going to the right recipient? | Field projection, download permissions, data classification, redaction | `200 OK` or HTTPS alone |
| Which job may the worker execute? | Trusted job registry, scope, state, idempotency, narrow runtime permissions | `approved=true` in the message |
| How far are Storage/DB restricted? | SQL scoping, IAM/DB grants, threat-model-appropriate RLS, private object policy | Prefixes or hard-to-guess filenames |
| What if a component is compromised? | Isolation, network restrictions, sandboxing, least privilege, defense in depth | A single controller check |
| What if policy fails? | Fail secure, timeouts, bounded retries, hold/reject, audit | Indefinitely using `lastPermit` |
| How do operators change configuration? | Change control, SoD, secrets/IAM review, audit, break-glass | Trusting all admin accounts equally |

### When must re-checking occur?

A trust boundary is not just a single verification step at login. **Complete mediation** requires checking permissions on meaningful accesses: new actions, new objects, deferred jobs, downloading files after permission revocation, or resource state changes. Caching/temporary privileges may be used when policy explicitly permits **scope, lifetime, and revocation**, but never turn an old decision into a global `Permit`.

## 16. Fail Secure at the Boundary: Never Elevate Trust on Error

A well-designed boundary must preserve security invariants on **error paths**, not just when all dependencies are healthy. Many boundary breaches occur not from a missing security feature, but from a fallback branch that silently **bypasses mandatory controls**.

| Incident | Unsafe behavior | Boundary-protecting handling |
| --- | --- | --- |
| Expired token or wrong issuer/audience | Treat user ID in body as verified | Do not create a privileged principal |
| Membership service unavailable | Trust tenant selector directly | Stop/defer actions requiring membership |
| PDP timeout or `Indeterminate` | Treat as `Permit` to preserve uptime | Do not perform sensitive side effects; log incident separately |
| Malformed JSON input or missing fields | Default to `isAdmin=true` or scope `all` | Reject input / do not escalate privileges |
| Gateway skips middleware on a new route | Backend assumes gateway always authenticates | Block at business/data boundary and test route coverage |
| Worker receives job missing tenant | Take "latest" tenant from global variable | Hold/reject, do not read/write data |
| DB connection pool retains stale context | Request B runs with A's scope | Transaction-scoped tenant context, reset tests |
| KMS key or tenant secret unreachable | Use shared admin credentials | Do not expand privileges; handle incident separately |
| File upload parse failure | Fall back to a less safe unrestricted parser | Reject or quarantine file, do not publish |
| Signed URL signature unverifiable | Skip verification or serve file by object key | Do not serve content |
| External URL redirects to private network | Follow redirect without re-checking | Block via egress policy and verify new destination |
| Audit/transaction failure | Falsely record approved; side effects released | Uphold audit contract, keep output private or recover safely |

**Distinguish `Deny` from `Indeterminate`**: neither permits sensitive operations, but they may require different error codes, logs, and operational actions. For genuinely public content requiring no special permissions, serving may continue during a PDP outage; that is a flow **independent of the failed decision**, not opening access to sensitive data.

### Race conditions and TOCTOU

If an API checks "order is approvable" and a worker executes minutes later, the state may have changed. **Time of Check to Time of Use (TOCTOU)** occurs when a previously true condition is no longer true at the point of use. Solutions depend on business needs:

- Re-verify permissions and state at execution time.
- Bind decisions to specific resource versions and limit validity windows.
- Verify state at the **transaction/write point** using optimistic concurrency or appropriate locking.
- If using grants valid after the caller leaves, explicitly define the target, lifetime, and revocation conditions.

No single re-check frequency fits every case, but **asynchrony must never inadvertently turn into indefinite authority**.

## 17. Process for Identifying Trust Boundaries Before Deployment

### Step 1 — Choose the feature and assets to protect

For example, **financial report export**, with assets including customer data, export permissions, tokens, CSV files, and storage access. Identify **side effects** such as file download emails, DB writes, webhook dispatches, or payment approvals.

### Step 2 — List actors, privileges, and data sources

Not just end users: browsers, partners, API services, workers, admins, CI/CD, IdP, PDP, database roles, KMS, and support accounts. Document **who can control fields, messages, files, or configs**.

### Step 3 — Draw the DFD and delineate trust zones

Draw external entities, processes, data stores, and **all data arrows**, including retries, event callbacks, file download paths, backups, and support tools. Mark where data or privileges cross between zones with different assumptions.

### Step 4 — Identify the "trust assertion" on each arrow

Each boundary must answer:

- What is the receiving side **trusting**? Identity, tenant, permissions, schema, path, state, or validated data?
- **Who** has authority to assert that? User, IdP, policy, data store, or approval workflow?
- Is there **another path** through which data enters without undergoing checks?
- If the information is wrong, replayed, or a dependency fails, what is the impact on assets?

### Step 5 — Derive threats using STRIDE

STRIDE is a useful set of questions, **not an exclusive checklist or automated formula**:

| Threat category | Boundary question |
| --- | --- |
| **Spoofing** | Can one impersonate another user/admin/service/tenant? |
| **Tampering** | Can requests, jobs, events, policies, or object keys be altered before a component trusts them? |
| **Repudiation** | Is there reliable evidence of who requested/approved/executed and the outcome? |
| **Information Disclosure** | Can sensitive data leak into responses, logs, caches, CDNs, or metadata? |
| **Denial of Service** | Can a single actor exhaust parsers, queues, DB pools, or shared services? |
| **Elevation of Privilege** | Can input or a low-privilege service turn into global admin/DB operations? |

### Step 6 — Select controls and write invariants

Attach **PEP/authentication, schema validation, IAM/DB/storage, sandbox/egress, quotas, logging, and fail-secure responses** at the point of use. Write concrete invariants like "User A cannot create a tenant B export even if knowing the job ID and URL" so tests can be designed.

### Step 7 — Verify against reality and test

Do not stop at diagrams. Verify route mappings, runtime credentials, policy versions, DB grants, object policies, network routes, and direct service callability. Test both valid paths and **boundary-crossing paths** using authorized test accounts and data.

### Step 8 — Record decisions and re-review triggers

Record the boundary list, assumptions, owners, protections, evidence, residual risks, and which changes trigger re-review: new endpoints, new queues, new sensitive data, new roles, adding caches/CDNs, gateway changes, migrations, or broader control-plane privileges.

## 18. Trust Boundary Test Matrix

A well-reviewed design does not only test "valid request returns 200"; it needs many tests proving **unverified data or privileges cannot cross the boundary**.

| ID | Scenario | Outcome to prove |
| --- | --- | --- |
| TB-T01 | User with permission reads valid report | Returns only allowed fields and tenant |
| TB-T02 | Unauthenticated user calls private API | No data returned and no side effects |
| TB-T03 | Token with invalid issuer/audience/expiry | Does not become an authenticated principal |
| TB-T04 | User A swaps resource ID to tenant B | Cannot read/modify/export B's data |
| TB-T05 | Client adds `role=admin` or `approved=true` | No privilege escalation from self-declared data |
| TB-T06 | Client spoofs gateway identity headers | Headers stripped/blocked; no direct service path bypassing auth |
| TB-T07 | Multi-tenant user, admin in A / viewer in B | Role from A does not apply when operating in B |
| TB-T08 | Invalid schema, duplicate keys, or oversized input | Safely rejected/bounded, no parser fallback opened |
| TB-T09 | Resource ID contains anomalous characters | Parameter binding and validation prevent data becoming SQL/commands |
| TB-T10 | User-supplied URL points to private IP or metadata | Egress policy/validation blocks disallowed destinations |
| TB-T11 | Allowed URL redirects to disallowed destination | Re-checked or redirects disabled |
| TB-T12 | Service A authenticates via mTLS but calls out-of-scope action | Service B still enforces business/delegated authorization |
| TB-T13 | Partner webhook has bad signature or replayed event | Does not alter state or trigger unauthorized side effects |
| TB-T14 | Webhook has valid signature but wrong tenant/amount | Signature is not treated as authority to modify transaction |
| TB-T15 | Forged queue message with self-declared tenant/approved | Worker does not publish output |
| TB-T16 | Valid job but permissions/state changed before execution | Respects chosen re-check/grant policy |
| TB-T17 | Worker processes A immediately after B | No leakage of tenant context, connections, or temp files |
| TB-T18 | Runtime DB role attempts to read/write wrong tenant | Effective privileges/data boundary block per design |
| TB-T19 | Redis cache holds same ID in A and B | No cross-tenant result or permission mix-up |
| TB-T20 | Knowing B's object URL or B's job ID | No unauthorized download; capability maintains scope/expiry |
| TB-T21 | CDN/cache holds B's private response | Not served to A |
| TB-T22 | PDP timeout / `Indeterminate` | No new `Permit`, no jobs/files issued |
| TB-T23 | API fails after worker creates draft file | File stays private, appropriate cleanup/reconciliation |
| TB-T24 | Concurrent approval requests for the same state | No rule-violating state transition executed |
| TB-T25 | Operator attempts to modify tenant mapping/IAM outside role | Blocked or goes through dedicated workflow and audit |
| TB-T26 | Compromised service holds only narrow-privilege credentials | Cannot read system-wide secrets/DB/storage |
| TB-T27 | Tenant A sends workload at maximum quota | Does not push B beyond designed availability threshold |
| TB-T28 | New API version or batch path added | Does not create permission bypass or unguarded boundary |

**A PASS result** must include evidence from **actual state** in the DB, job registry, queue, storage, cache, and audit; checking only HTTP status codes is insufficient. Scenario TB-T26 and role/infrastructure checks must be executed in an authorized environment; never attempt privilege escalation on out-of-scope infrastructure.

### Integration test examples derived from boundaries

```ts
// Pseudocode; fixtures, API, registry, and storage require real implementation.
test("self-declared tenant header does not allow cross-tenant read", async () => {
  const userA = await fixtures.userInTenant("A");
  const reportB = await fixtures.reportInTenant("B");

  const res = await api.readReport({
    user: userA,
    reportId: reportB.id,
    headers: { "X-Tenant-Id": "B" }
  });

  expect(res.status).not.toBe(200);
  expect(JSON.stringify(res.body)).not.toContain(reportB.secretMarker);
});

test("PDP error does not create export job", async () => {
  policy.stubDecision("INDETERMINATE");
  const user = await fixtures.userInTenant("A");
  const report = await fixtures.reportInTenant("A");
  const before = await jobs.countForReport(report.id);

  const res = await api.exportReport(user, report.id);

  expect(res.status).not.toBe(202);
  expect(await jobs.countForReport(report.id)).toBe(before);
  expect(await publishedFiles.countForReport(report.id)).toBe(0);
});

test("forged job in queue does not become a file", async () => {
  const before = await publishedFiles.countForTenant("B");
  const message = { jobId: "unknown", tenantId: "B", approved: true };

  const result = await worker.consumeUntrustedMessage(message);

  expect(result.kind).not.toBe("READY");
  expect(await publishedFiles.countForTenant("B")).toBe(before);
});
```

These examples illustrate **how to turn invariants into evidence**. Unit tests with a mocked PDP do not prove DB privileges, bucket policies, or network segmentation are correct; **integration tests, effective-permission checks, and controlled fault injection** are also needed.

## 19. Case Study: Redesigning Trust Boundaries in a Reporting SaaS

A SaaS admin application had the following initial architecture:

- The client sent `X-Tenant-Id` and `isAdmin`; the API only checked whether the user was logged in.
- `GET /reports/{id}` queried `WHERE tenant_id`, but the export endpoint used only `reportId`.
- The API invoked the worker via a queue, passing `{"approved":true, "tenantId":"..."}`; the worker trusted the message.
- The worker had full DB read access and wrote files to a bucket with guessable paths.
- A legacy route allowed downloading files by `jobId` without checking ownership.
- The search service accepted a client-supplied URL and could reach internal networks.
- Support used a single role that could both change tenant–DB mappings and disable auditing.

### Unprotected boundaries

| Broken boundary | Wrong assumption | Potential impact | Fix |
| --- | --- | --- | --- |
| Client → API | Header and `isAdmin` prove permission | Privilege escalation, reading/modifying other tenants | Verified principal, membership, and object/action authz |
| API → export | Read access or knowing ID grants export | Bypassing export permissions, generating out-of-scope data | `report.export` contract, resource state, tenant binding |
| Queue → worker | `approved=true` message is a trusted decision | Forged jobs, abusing worker privileges across tenants | Trusted job registry, ACLs, worker scope/authorization |
| Worker → DB/storage | Global role and shared bucket are safe enough | Compromised worker can read multiple tenants | Least privilege, DB/storage scope, and effective permissions |
| Storage → legacy download | Knowing job ID grants download permission | Cross-tenant file leakage | Download PEP or scoped capabilities |
| URL → private network | Client URL only points to Internet | SSRF, access to internal services | URL/redirect validation and egress network policy |
| Support → control plane | Support staff can do everything | Altering mappings, deleting evidence, escalating privilege | Role separation, approval, audit, and time-bounded access |

### Target design

1. **Authentication and tenant binding:** The API accepts a tenant selector but converts it into verified context only after confirming principal and membership.
2. **Action-based controls:** Viewing, exporting, deleting, and downloading are distinct permissions; every route protects the specific resource.
3. **Data scoping:** Repositories/queries always enforce tenant scope, DB credentials do not hold unnecessary unlimited privileges; RLS where suited to the threat model.
4. **Job handling:** Only authorized APIs create jobs; workers retrieve scope from a trusted source and verify state before execution; retries never change tenants.
5. **Storage restrictions:** Private files; downloads check permissions or use capabilities with clear scope/expiry; never treat job ID as a credential.
6. **Egress control:** User-supplied URLs cannot direct the backend to call metadata services, private admin APIs, or non-allowlisted networks.
7. **Operations separation:** Support only accesses approved tenants/tickets; changing routing and auditing are separate privileged duties.
8. **Evidence and change triggers:** Every boundary has an owner, tests, and metrics; new endpoints or roles trigger impact assessments.

**Trade-offs:** Additional checks at workers and downloads increase request overhead and availability design complexity; egress restrictions may require maintaining partner allowlists; narrow DB roles may require separate service accounts for batch jobs. These are **intentional costs** to eliminate implicit trust and reduce blast radius.

## 20. Architecture Decision Record: Boundary Between API and Worker

> **Problem:** The report export API already performs authorization. Can the worker behind the queue trust `approved` in the message and use a broadly privileged DB account?
>
> **Scope:** Tenant report data, PDF/CSV outputs, job metadata, worker runtime permissions, and download paths.
>
> **Option A — Authenticate/authorize only at the API:** Less logic, but another producer or forged job can bypass it; a broadly privileged worker widens the blast radius.
>
> **Option B — API issues scoped jobs and worker verifies before execution:** Two control points with distinct responsibilities; jobs are fetched from a trusted source, binding actor/action/tenant/resource/version and expiration or revocation policy.
>
> **Option C — Dedicated worker/storage infrastructure per tenant:** Reduces some cross-tenant paths, but increases provisioning, quotas, monitoring, and operational overhead; still requires job and execution controls.
>
> **Illustrative decision:** Choose B for standard workloads, with narrow DB/storage permissions; allow C for high-isolation tenant groups or untrusted code/input types. Queue messages carry only trusted job identifiers, never `Permit`.
>
> **Invariants:** Workers never generate out-of-scope output; failed/unclear-permission jobs never execute; outputs never become public prior to confirmed state; knowing a job ID never grants download permission.
>
> **Acceptance evidence:** Tests for forged messages, revoked/expired jobs, tenant swaps, policy timeouts, concurrent retries, direct storage access, runtime DB/IAM permission audits, and file cleanup on commit failure.
>
> **Residual risks:** Control plane/CI-CD, broker admins, policy services, databases, and storage fabric may remain shared components. Compromised admin credentials can cross logical boundaries and require independent controls.
>
> **Re-review triggers:** Adding new producers, changing queues, modifying worker privileges, opening new download/CDN paths, adding tenant sharing, changing revocation policies, or allowing customers to run arbitrary code.

An ADR is not "we have two layers so it must be safe"; it must prove **the two control points do not depend on the same untrusted value** and that underlying privileges cannot defeat the protection goal.

## 21. Practical Exercise: Identifying Trust Boundaries for a Learning Platform

**Context:** A multi-organization learning platform lets students upload assignments, instructors grade them, workers generate certificates, and an integrated system sends payment webhooks. Components:

- Browser sends `userId`, `organizationId`, `role`, and assignment file to the API.
- The API verifies the token but trusts `organizationId` in the request to select the database.
- Files can be ZIP/PDF; the worker extracts and processes them on a machine with access to shared secrets.
- Upon course completion, the API pushes `{"certificateId":"...","approved":true}` to a queue; the worker does not query learning state.
- Certificates are stored at `/certificates/{id}.pdf`; a legacy route permits downloading without login.
- The `payment/completed` webhook accepts status JSON without verifying signatures.
- An "import document from URL" feature fetches arbitrary URLs from a backend with internal network access.
- Support has an account that can switch a user's organization and disable auditing.
- Redis caches student achievements by `userId` without organization scope.

### Learner tasks

1. **List assets:** grades, submissions, certificates, organization data, secrets, payment status, and audit evidence.
2. **Distinguish actors and trust zones:** students, instructors, payment partner, API, parser, worker, DB, storage, support, and control plane.
3. **Draw a DFD** covering requests, uploads, queues, webhooks, outbound URLs, exported files, and admin paths; mark boundaries by data/privileges.
4. **Write at least six security invariants** covering identity, organization-scoped permissions, uploads/parsers, workers, downloads, webhooks, and failures.
5. **Identify at least eight misplaced trust points**, categorizing them as Spoofing, Tampering, Disclosure, Elevation of Privilege, or DoS.
6. **Propose contracts for the two most critical boundaries**, specifying identity source, schema, action/resource, blocking point, and timeout handling.
7. **Design limits for the ZIP/PDF worker:** CPU/RAM/time, filesystem, sandboxing, secret privileges, egress, and malicious file handling steps.
8. **Propose webhook verification** alongside tenant/transaction relationship checks and anti-replay.
9. **Redesign the certificate download path** using object-level authorization or clearly scoped/time-limited capabilities.
10. **Propose at least ten tests** including invalid tokens, spoofed roles, cross-tenant access, malformed zips, forged messages, revoked jobs, webhook replays, SSRF/redirects, cache collisions, direct download URLs, and support privileges.
11. **Draft an ADR** explaining the decision between shared workers vs. isolated sandboxes/VMs, risk priorities, and re-evaluation triggers.

### Self-check hints

A good design **never treats client-sent roles or organization IDs as authority**. The API authenticates the principal and checks membership/permissions before creating jobs; workers pull valid jobs from a trusted source and run with narrow permissions; uploads are processed inside sandboxes/resource limits; certificates are not public just because URLs are hard to guess; webhooks must be authenticated and checked against business state; outbound URLs need egress/redirect policies; support has scoped permissions, approvals, and audits.

**Tricky point:** The same actor can be a student in organization A and an instructor in organization B. Here, the tenant selector is data requiring verification—a valid token must not allow using B's instructor role to grade in A. This is an example of a **boundary within the permission context of a single identity**, not just between two servers.

## 22. Pre-Deployment Trust Boundary Review Checklist

1. **Are all principals and sensitive assets listed?** Users, integrations, workers, service accounts, support, DBs, and configs.
2. **Are all critical data flows mapped?** Requests, RPCs, queues, webhooks, uploads, outbound URLs, downloads, backups, and operational paths.
3. **Is every arrow involving a trust/privilege change marked?** Not just drawing circles around Internet and VPC.
4. **Which source is the authority on the receiving side?** Where do tokens, IdP, membership, policies, stored data, configs, and business decisions come from?
5. **Is authentication confused with authorization?** Is a valid principal actually permitted to perform the action on that resource?
6. **Can headers/bodies/queue payloads self-declare roles/tenants/approvals?** Are untrusted claims verified or ignored?
7. **Is input parsed/validated/canonicalized for its context?** Are there parser, size, file type, redirect, and outbound limits?
8. **Is output protected for the intended recipient?** Response projections, files, signed URLs, logs, analytics, cache/CDN, and metadata.
9. **Are all execution paths under control?** Legacy API versions, RPCs, resolvers, workers, batches, DBs, storage, and admin tools.
10. **Does service-to-service verify both workload identity and business permission?** Never assume mTLS = permission on every resource.
11. **Where could a confused deputy arise?** Can a backend, worker, or control plane be tricked into lending privileges to a lower-privilege actor?
12. **Do runtime permissions follow least privilege?** DB roles, KMS grants, service accounts, egress, bucket policies, sandboxes.
13. **Do dependency failures fail secure?** PDP, IdP, parsing, tenant mapping, KMS, queues, connection pools, token expiry.
14. **Are there race conditions or state leaks?** TOCTOU, job retries, concurrent requests, shared sessions/caches, and shared workers.
15. **Can one actor exhaust resources on the other side?** CPU, RAM, queues, DB pools, rate limits, output sizes, and quotas.
16. **Are boundary-crossing paths tested?** Swapped IDs/roles, direct requests, forged messages, webhook replays, SSRF, bad files, worker permissions.
17. **Are side effects observed instead of only HTTP status codes?** DB, jobs, files, emails, audits, and external actions.
18. **Is appropriate infrastructure evidence collected?** Enforced NetworkPolicy, DB grants, IAM, storage policies, route mappings, control-plane roles.
19. **Are shared dependencies and residual risks documented?** Never promise absolute isolation if shared roles/CI-CD/kernel/identities remain.
20. **Are owners and re-review triggers defined?** Changing endpoints, formats, policies, routes, service accounts, workers, or sensitive data.

## Key Takeaways

**A trust boundary is where information, requests, or actions cross between two zones with different trust assumptions and privileges.** Data becomes **safe to use** only after purpose-specific verification; it never becomes **authority** simply because it arrived from an internal network, queue, database, or logged-in service. To design securely, **draw DFDs, identify actors and assets, locate where privileges or data scopes shift, attach controls at execution points, and specify fail-secure error behavior**. Test boundaries with unauthorized requests, malformed data, forged messages, dependency failures, infrastructure permissions, and final side effects. An explainable, provable boundary is the foundation for applying secure design principles consistently.
