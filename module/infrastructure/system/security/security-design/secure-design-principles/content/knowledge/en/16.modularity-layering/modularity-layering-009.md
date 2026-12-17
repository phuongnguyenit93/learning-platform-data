# Separating Decision from Enforcement

A SaaS system already had a shared authorization service. When a Tenant A user requested to download a Tenant B report, that service returned **DENY**. However, the job-creation API proceeded anyway because its code misinterpreted the error response as "no special policy"; the worker used broad database privileges and exported Tenant B's data. **The denial decision was right, yet enforcement failed.** This illustrates why a sound policy engine alone is not enough when the points applying security decisions are poorly designed.

In the **Modularity and layering** chapter, **separating decision from enforcement** is the design practice distinguishing two responsibilities:

- **Decision:** determining whether a subject is permitted to perform a specific action on a specific resource in a specific context.
- **Enforcement:** ensuring the action occurs strictly within the permitted scope, and is blocked when denied or when conditions cannot be verified.

Separating responsibilities keeps policies consistent, testable, and changeable without duplicating logic across the application. Yet **separating modules must not leave gaps**: enforcement points must appear on every path capable of producing impact, must distrust caller-declared inputs, and must deny safely without a valid decision.

This lesson sits within **Secure Design Principles**: applying least privilege, secure defaults, defense in depth, fail-secure error handling, trust boundary analysis, attack surface reduction, and pre-deployment architecture review.

## 1. Decision and Enforcement Answer Two Different Questions

Suppose user U wants to download invoice X.

**Decision** answers: is user U in tenant T, given current roles/relationships/permissions, allowed to perform `invoice.download` on invoice X, in state S, right now?

**Enforcement** makes that outcome take effect: the API serves no file on DENY, creates no download URL ahead of ALLOW, restricts queries or object storage to scope X/T, and blocks direct downloads from skipping checks.

If the two are tangled inside every controller, each team invents a policy variant. If the two are separated yet nobody is forced to obey decisions, the system still fails. **The right path separates responsibilities, maintains explicit contracts, and guarantees enforcement cannot be bypassed.**

### 1.1. Example: Same Decision, Multiple Enforcement Points

A policy "only assigned users may view invoices" may apply when:

1. A REST API returns JSON.
2. An API generates a PDF.
3. A GraphQL resolver returns an invoice list.
4. A worker builds an export file.
5. An API issues a result download URL.
6. A search endpoint returns snippets or total counts.

These paths may share **the same permission rules** or business equivalents, yet each needs **enforcement matching its actual effect**. Returning ALLOW in one place does not grant blanket permission across all remaining paths.

### 1.2. Common Mistake

A controller calls the authorization service and lets downstream code ignore the result:

~~~typescript
// UNSAFE: calls PDP only to log, does not block side effect.
async function exportInvoice(ctx: Context, invoiceId: string) {
  const decision = await policy.evaluate(ctx.userId, "invoice.export", invoiceId);
  logger.info({ decision });
  const file = await adminDb.exportInvoice(invoiceId);
  return storage.publish(file);
}
~~~

Here `policy.evaluate` may be completely accurate while the system still leaks data. Enforcement's foremost duty is **blocking the operation from proceeding without an active valid ALLOW**.

## 2. Four Roles in Policy Architecture

Access management models typically separate these roles:

| Role | Common name | Responsibility | Example |
|---|---|---|---|
| **Policy Decision Point** | PDP | Evaluates rules and context data to return ALLOW, DENY, or indeterminate status. | Authorization engine evaluating user, tenant, action, resource. |
| **Policy Enforcement Point** | PEP | Blocks or permits actions per decision; enforces limits and attached obligations. | API handler, download broker, consumer, DB policy. |
| **Policy Information Point** | PIP | Supplies trusted attributes like roles, relationships, resource owner, state, and tenant. | Identity directory, DB metadata, groups, approval status. |
| **Policy Administration Point** | PAP | Authors, approves, versions, and deploys rules; governs who can edit policies. | Policy-as-code repository, admin workflow, change approval. |

The names PDP/PEP/PIP/PAP help divide responsibilities; applications do not need four separate microservices. A monolith can still maintain **separate decision and enforcement modules**; an embedded policy engine inside a service still holds logical boundaries when contracts are explicit and testable.

### 2.1. Who Owns What?

- **Security/policy owner** owns permission semantics and edge cases, partnering with product owners when rules tie tightly to business logic.
- **API/worker owner** ensures PEPs are invoked, decisions enforced, and no side effects occur before ALLOW.
- **Data owner** defines trusted metadata, row/field permissions, and tenant boundaries.
- **Platform owner** secures identity, PDP–PEP channels, IAM, network policies, caches, and infrastructure errors.
- **Operations/security reviewer** evaluates policy changes, audits, failure tests, and break-glass paths.

Never assume "because the security team built the PDP, services no longer need to check anything." Every PEP remains responsible for protecting the resources it touches.

## 3. Separating Responsibilities Does Not Require Separate Processes

Three common patterns:

| Organization model | Characteristics | Advantages | Risks to control |
|---|---|---|---|
| **Embedded library/engine** | PDP runs in-process with API/worker; PEP is calling/enforcing code. | Low latency, fewer network dependencies, easy offline execution. | Divergent policy versions; bypasses via other entry points; harder rollout control. |
| **Centralized PDP over API** | Multiple services call one authorization service. | Consistent policies/decisions, centralized visibility. | Latency, shared dependency, caching, trust config, fail-open fallbacks. |
| **Hybrid** | Policy bundles/engines distributed to services from a shared governance source. | Fewer network hops, unified policy, local execution. | Must manage versions, effective timestamps, signatures/provenance, and revocation. |

**A system is not safer merely for adding a network hop.** Choose organization based on threat model, performance, availability, and update needs; what matters is PEPs enforcing valid decisions using trusted data and clear scope.

### 3.1. Modularization Avoids Two Extremes

- **Copying every permission condition into every controller:** causes rule drift and audit difficulty.
- **Pushing everything into one admin-privileged "doEverything" service:** creates a confused deputy and large blast radius.

The solution is typically **a unified policy contract + PEPs near points of use + constrained infrastructure permissions**, avoiding concentrating all data and side effects into one overly powerful component.

## 4. Trust Boundaries Around Decisions

A request traverses multiple trust zones, and not every attribute inside the request is trustworthy.

~~~mermaid
flowchart LR
    U["Untrusted user / client"] --> GW["Gateway: authenticate token"]
    GW --> API["Invoice API: PEP"]
    API --> PDP["Authorization engine: PDP"]
    PDP --> PIP["PIP: role, group, owner, tenant, state"]
    API --> DB[("DB: restricted role and queries")]
    API --> ST[("Private object storage")]
    PDP --> LOG[("Decision audit")]
    API --> LOG
    PAP["PAP: policy review / version"] --> PDP
    API -. "No side effect before ALLOW" .-> DB
~~~

**Boundaries requiring verification:**

1. **Client → Gateway:** user/tenant/action must not be inferred from self-declared headers. Verify token signatures, issuer, audience, lifetime, and applicable conditions.
2. **Gateway → API:** identity context must have clear provenance; API distrusts internal headers when network bypasses exist.
3. **API → PDP:** decision requests must accurately state subject, action, resource, tenant, and context, preventing callers from picking high-privilege identities.
4. **PDP → PIP:** data used by policies must come from authoritative sources; never read `approved` status from user-sent bodies.
5. **PDP → API:** responses require integrity, correlation to the exact request, and strict enum/state parsing.
6. **API → DB/storage/downstream:** even after ALLOW, the PEP must not execute broader permissions than the approved action/resource.
7. **PAP → PDP:** whoever can edit policies can indirectly grant access; restrict and audit changes.

### 4.1. Authentication Is Not Authorization

**Authentication** determines who the caller is. **Authorization** decides whether that caller holds permission for a specific resource and operation.

Successful gateway authentication does not authorize a PEP to download Tenant B's reports. A validly signed access token with the wrong audience must still be rejected by the receiving API; a client-supplied role claim does not automatically become effective permission.

### 4.2. Technical Permissions Do Not Prove Business Authorization

A worker holding IAM permission to read a bucket proves only **technical capability** granted by the platform. It does not prove a specific user is allowed to export an invoice or view every report field. Combine business checks with least-privilege infrastructure rights; that is defense in depth.

## 5. Designing an Explicit Decision Contract

A common flaw is the PDP returning a bare boolean while the PEP has no idea **which resource, action, context, or time window** that boolean covers.

Illustrative contract:

~~~json
{
  "decisionId": "dec-89051",
  "effect": "ALLOW",
  "subject": "user-42",
  "action": "invoice.downloadPdf",
  "resource": "invoice-714",
  "tenant": "tenant-a",
  "context": {
    "requesterSession": "sess-91",
    "resourceVersion": 12
  },
  "policyVersion": "pol-2026-12-03.1",
  "validUntil": "2026-12-03T03:30:00Z",
  "obligations": {
    "fieldSet": "approved-full-pdf",
    "maxDownloads": 1
  }
}
~~~

This is a **conceptual format**, not a mandatory standard. Systems can use smaller contracts; many decisions should avoid returning excess sensitive subject/metadata fields. Security comes from **real binding** among request, policy, decision, and enforcement—not merely having these JSON fields.

### 5.1. Minimal State Set

- **ALLOW:** permitted conditions satisfied within decision scope.
- **DENY:** policy rejects the action.
- **INDETERMINATE/ERROR:** missing data, policy error, timeout, or unable to evaluate reliably.
- **NOT_APPLICABLE:** in some engines, no matching policy exists; combining rules must be explicitly designed.

**Rule for sensitive tasks:** proceed only on a valid ALLOW when attached conditions are met and caller context matches. Never convert INDETERMINATE, ERROR, or NOT_APPLICABLE into ALLOW for convenience.

### 5.2. Decisions Are Not Default Bearer Tokens

A response saying "ALLOW" is not automatically a credential transferable between requests. If an architecture uses signed decisions or capabilities for reuse, bind subject, action, resource, audience, TTL, policy version, or matching conditions; check integrity, revocation, and anti-replay per the threat model.

Never allow callers to supply JSON with `effect = ALLOW` and have the PEP trust it like a PDP response. **Decision provenance must be authenticated at trust boundaries.**

### 5.3. Obligations and Restrictions Must Be Enforced

Some PDPs return **obligations** (mandatory requirements) or **advice** (recommendations), such as:

- Return only non-sensitive fields or mask certain fields.
- Limit total record count, download count, or URL TTL.
- Require MFA, dual approval, or a specific business state.
- Record audits per policy before/after execution.

If a PEP cannot enforce a **mandatory obligation**, it must never return full data merely because `effect = ALLOW`. Treat the decision as unsatisfied until mandatory conditions are applied or return an appropriate error. Never confuse optional advice with mandatory security constraints.

## 6. Decision Inputs to the PDP Must Have Trusted Sources

A PDP decides well only when given accurate facts. **Garbage in, policy out**: a sound policy can still be defeated if clients pick roles, tenants, or resource owners.

| Attribute | Typical trusted source | Data not to trust as sole proof |
|---|---|---|
| **subjectId** | Server-verified session/token. | Client-declared `X-User-Id` header or body. |
| **caller tenantId** | Valid memberships/claims and server-verified context. | Unchecked `tenant=...` query parameter. |
| **action** | Operation currently handled by the PEP. | Arbitrary client-requested action string on a generic API. |
| **resource owner/tenant** | Authoritative DB or resource source metadata. | Owner and tenant supplied by caller in payload. |
| **role/group** | Identity directory, role store, or active token claims per policy. | `"isAdmin=true"` in request. |
| **state/version** | Authoritative transaction records and state. | `"approved=true"` declared by caller/worker. |
| **environment and workload** | Platform-authenticated identity/config. | Service/host name filled in by caller. |
| **time and freshness** | Trusted clock and TTL/revocation policy. | Client-supplied timestamp extending decision lifetime. |

### 6.1. ABAC, RBAC, and ReBAC Can Coexist

- **RBAC (role-based):** tenant admins can open member management screens.
- **ABAC (attribute-based):** staff can view invoices when tenant matches, state allows, and they are assigned.
- **ReBAC (relationship-based):** user holds owner/member/editor relation to an object or folder.

PDP architecture should choose models fitting business rules. PEPs do not need to re-implement every rule, yet must **pass accurate objects and constrain actual outputs**.

### 6.2. Reading Metadata to Decide Differs from Disclosing Data

A PEP may need metadata from the DB before requesting a decision (`tenantId`, `ownerId`, `state`). If metadata is sensitive, read only the minimal needed attributes under an authorized account and **never return metadata to the client ahead of ALLOW**. A rejected request may still query metadata for decision-making without permitting disclosure of invoice contents.

## 7. PEPs Must Sit on Every Path Reaching Resources

A central PDP is useless if a PEP protects only one route. Inventory all paths:

| Path | What PEP should enforce | Risk if omitted |
|---|---|---|
| **REST/GraphQL/gRPC** | Authenticate caller, request action/resource decision, constrain response. | Alternate API version or nested resolver leaks data. |
| **Bulk/list/search** | Collection permissions, data filters, and appropriate metadata/fields. | List endpoint exposes unauthorized records even when detail is blocked. |
| **Queue/worker** | Verify job origin, operation permission, state/version, and impact. | Low-privilege producer borrows worker's strong identity. |
| **File export/download** | Issue scoped jobs/URLs, check download rights per policy. | URL or `jobId` becomes bypass around main API. |
| **Storage/CDN/cache** | Private by default, accurate ACL/context/cache keys, reasonable TTL. | User A's private data served to B. |
| **Admin/support/CI-CD** | Scoped admin permissions and approvals; audits. | Support path swaps roles or deploys unchecked. |
| **Webhook/plugin** | Verify origin, action/resource, and untrusted payloads. | Plugin or webhook becomes a confused deputy. |

### 7.1. A Single PEP Can Be Circumvented

For instance, the gateway checks permissions, yet the backend allows direct access from the internal network or a worker reads the DB as superuser. Attackers do not need to defeat the gateway if they find another path.

Placing PEPs **close to side effects** helps contain this: API at read points, workers ahead of execution, download brokers ahead of URL issuance, DB roles/RLS on queries, and IAM on external APIs/KMS. This does not mean duplicating all business policy at every tier; layers need complementary, sufficiently independent controls to mitigate common failures.

### 7.2. Complete Mediation and Non-Bypassability

**Complete mediation** requires every access path to enforce proper permission checks. **Non-bypassability** requires no secondary path can evade those checks. **Separating PDP/PEP** aids both through clean interfaces without automatically delivering them; a full entry-point map and secondary-path tests are mandatory.

## 8. Case Study: Multi-Tenant Invoicing SaaS

A system has:

- User A is a viewer in Tenant A, allowed to download Invoice A-101.
- User B belongs to Tenant B, owning Invoice B-201.
- User A learns B-201's ID from a mis-sent link or logs.
- Invoice API supports JSON, PDF, bulk export, and async jobs.

**Invariant:** User A must never read data or download files belonging to B, even knowing exact IDs or routes.

### 8.1. Weak Design: Ad-Hoc Authorization Mixed with Execution

~~~typescript
// UNSAFE: each route writes ad-hoc checks; PDF forgets to check.
async function getInvoice(ctx: Session, id: string) {
  const invoice = await db.invoices.find(id);
  if (invoice.tenantId !== ctx.tenantId) return { status: 403 };
  return { status: 200, body: invoice };
}

async function getInvoicePdf(ctx: Session, id: string) {
  if (!ctx.userId) return { status: 401 };
  return { status: 200, body: await pdfArchive.fetchByInvoiceId(id) };
}
~~~

Here the JSON route checks tenant while the PDF route checks only login. Adding GraphQL or exports forces developers to remember and copy logic. This signals the need to modularize decisions and place explicit enforcement on each path.

### 8.2. PEP Calling PDP Model

~~~mermaid
sequenceDiagram
    participant U as User A
    participant API as Invoice API - PEP
    participant DB as Resource metadata / DB
    participant PDP as Authorization PDP
    participant S as Private PDF storage

    U->>API: GET /invoices/B-201/pdf
    API->>API: Authenticate session, get trusted subject/tenant
    API->>DB: Load minimal metadata for B-201
    DB-->>API: resourceTenant=B, state/version
    API->>PDP: evaluate(user=A, action=downloadPdf, resource=B-201)
    PDP-->>API: DENY
    API-->>U: 403 or 404 per policy
    Note over API,S: Never issue URL or export file before ALLOW
~~~

When User A legitimately requests A-101, the PDP may return ALLOW with field restrictions or download limits; the PEP must apply those conditions exactly.

### 8.3. Illustrative TypeScript PEP

~~~typescript
type Effect = "ALLOW" | "DENY" | "INDETERMINATE";
type VerifiedPrincipal = {
  userId: string;
  tenantId: string;
  sessionId: string;
};

async function downloadInvoicePdf(
  principal: VerifiedPrincipal,
  invoiceId: string
) {
  if (!validInvoiceId(invoiceId)) return { status: 400 };

  // Minimal metadata only; never return contents to caller before ALLOW.
  const invoice = await invoiceRepo.getAuthorizationMetadata(invoiceId);
  if (!invoice) return { status: 404 };

  const decision = await authorization.evaluate({
    subjectId: principal.userId,
    action: "invoice.downloadPdf",
    resource: {
      id: invoice.id,
      tenantId: invoice.tenantId,
      ownerId: invoice.ownerId,
      version: invoice.version
    },
    context: {
      callerTenantId: principal.tenantId,
      sessionId: principal.sessionId
    }
  });

  if (decision.effect === "DENY") return { status: 404 };
  if (decision.effect !== "ALLOW") return { status: 503 };

  // Fail secure if PEP cannot satisfy mandatory obligations.
  if (!supportsMandatoryObligations(decision.obligations)) {
    return { status: 503 };
  }

  // Never let read path exceed decision's tenant, object, or fields.
  const pdf = await invoicePdfStore.readApproved({
    invoiceId: invoice.id,
    tenantId: principal.tenantId,
    allowedRepresentation: "approved-pdf",
    expectedVersion: invoice.version
  });

  if (!pdf) return { status: 404 };
  await audit.recordAuthorizedDownload(principal, invoice.id, decision);
  return { status: 200, body: pdf };
}
~~~

**Illustrative code, not production-ready.** Handle PDP exceptions, channel/contract authentication, obligation normalization, response streaming, audit failures per policy, and especially **consistency between resource version at decision time and file read time**. If invoices can mutate or permissions revoke in between, the PEP needs transaction/version controls or appropriate revocation mechanics.

### 8.4. Denied Responses Must Match Real Side Effects

Returning `403`/`404` proves nothing if a PDF was already generated, email sent, queue written, or usable download URL issued beforehand. On download and export endpoints, tests must verify **no side effects occurred**, no file was written, and no capability was issued.

## 9. Separating Decision from Enforcement in Asynchronous Tasks

In multi-service systems, sensitive work may be queued today and executed minutes or days later. The API decision at job creation and worker enforcement when processing data happen at **two distinct times**.

### 9.1. Export Job Example

~~~mermaid
flowchart LR
    U["User"] --> API["API PEP: permitted to create job?"]
    API --> REG[("Job registry: requester, scope, version, expiry")]
    REG --> Q["Queue carrying only jobId"]
    Q --> W["Worker PEP: permitted to execute?"]
    W --> PDP["PDP / authoritative state source"]
    W --> DB[("Restricted DB role")]
    W --> OUT[("Private output")]
    U --> D["Download PEP: still permitted to download?"]
    D --> OUT
~~~

**At least three decisions must stay distinct:**

1. Is the user permitted to **request an export** right now?
2. Is the worker permitted to **execute the job** per scope/version/approval when picking up the message?
3. Is the caller permitted to **download the result** when using the URL or API?

Not every system must re-check user permissions under identical rules at all three steps. Some products use time-bounded approvals, some demand current permissions, and some let calculation finish while blocking downloads. **Pick an explicit policy, document it in design, and test it**; never assume initial ALLOW lasts forever.

### 9.2. Do Not Let Queues Become PEP Bypass Channels

Workers must not trust `requesterId`, `tenantId`, or `approved=true` fields inside messages as proof. Another producer, DLQ replay, or operator can inject messages directly. Workers should read server-created job records, verify state, constrain business scope, and enforce idempotency.

If a low-privilege workload can publish "execute refund" to a powerful worker's queue without approval, separating a PDP in the HTTP API **does not protect the consumer path**.

### 9.3. Avoid Embedding Long-Lived User Credentials in Messages

Raw access tokens placed inside events can leak to subscribers, expire, or carry wrong audiences at execution time. Prefer job records or designed capabilities with clear scope, expiry, and authoritative origin. If using token exchange/delegation, define subject, audience, TTL, revocation, and effective worker privileges.

### 9.4. Retries and Replays Still Enforce Policy

Events rejected for lacking permission do not become valid when sent to retry topics or DLQs. Manual replays must use **the same security enforcement point** or a dedicated approved override workflow—never a caller-controlled `skipAuthorization` flag.

## 10. TOCTOU: A Decision Can Be Right Yet Used at the Wrong Time

**Time-of-check to time-of-use (TOCTOU)** is the gap between verifying conditions and executing the action. Separating PDP/PEP often makes this gap easier to see.

Example:

1. User is approved to refund 1 million VND on transaction T at version 5.
2. PDP returns ALLOW for that version and amount.
3. Before the worker calls the payment gateway, another request edits the amount to 10 million.
4. The worker reuses the old ALLOW and executes on version 6.

**The decision is no longer bound to the executed impact.**

### 10.1. Protection Strategies

- Bind decisions/approvals to **resource ID, action, content, and version**.
- At execution time, verify state/version still matches; distrust stale reads.
- Use transactions, conditional updates, or optimistic locking where suitable.
- With external APIs, use operation IDs, idempotency keys, and status reconciliation on timeouts; never assume DB transactions span payment gateways.
- Define explicit policy when permissions or state change between steps.

### 10.2. SQL Conditional Updates Complement, Never Replace, the PDP

~~~sql
-- Illustrative code: transition state only for exact object,
-- exact tenant, expected version, and approved state.
UPDATE refund_requests
SET status = 'EXECUTING', version = version + 1
WHERE id = :refund_id
  AND tenant_id = :verified_tenant
  AND version = :expected_version
  AND status = 'APPROVED';
-- Must check affected row count and treat 0 rows as not executed.
~~~

This query enforces **state binding** without deciding who may issue refunds. The PDP/business logic still owns authorization. When using RLS or transactions, verify which role/connection runs so data controls are not bypassed unintentionally.

## 11. Cached Decisions: Performance vs. Permission Revocation

Calling a remote PDP on every operation can raise latency. Caching decisions is an engineering option, yet it easily causes a valid decision to apply to **the wrong person or wrong context**.

### 11.1. Cache Keys Must Not Contain Only Resource ID

~~~text
UNSAFE:
  cache["invoice:714"] = ALLOW

Flaw:
  A has access to invoice 714 -> cached ALLOW.
  B requests invoice 714 -> receives ALLOW despite lacking permission.

DIRECTION:
  Decision keys must reflect subject, action, resource,
  tenant/context, policy version, and attributes affecting
  the decision per threat model.
~~~

If permissions depend on owner, group membership, transaction state, or time, caches must account for those factors or avoid caching sensitive decisions. No single static cache key formula fits all policy models.

### 11.2. TTL, Policy Version, and Revocation

Design must answer:

- What is the maximum lifetime an ALLOW may be reused?
- When a user is removed from a group or permissions are revoked, within what window does cache invalidate?
- When policy changes, how do PEPs know old decisions are invalid?
- If the PDP is unavailable, may unexpired cached ALLOWs be used—and for which operations?
- When a resource moves tenants/owners, how are caches and decisions using old metadata handled?

**Near-instant revocation requirements are incompatible with long-lived un-invalidatable ALLOW caches.** High-risk operations may require live permission checks or very short grants with explicit revocation.

### 11.3. Never Use Shared Caches as Privilege-Transfer Channels

Shared authorization caches must enforce tenant, subject, and metadata isolation. Both response caches/CDNs and stateful connection pools retaining previous request state can inadvertently leak privileges/data despite a sound PDP.

## 12. When PDP Fails: Fail Secure While Preserving Availability

**Errors are often riskier than DENY**, because applications prioritize completing workflows at any cost.

| Situation | Anti-pattern | Proper behavior for sensitive actions |
|---|---|---|
| PDP timeout | "Couldn't reach PDP, so temporarily ALLOW." | Do not execute without valid ALLOW; return transient error or controlled retry. |
| PDP returns INDETERMINATE | Interpret as no policy => permit. | Deny access, log trail, investigate dependency. |
| Missing resource metadata | Evaluate using broad admin role. | Never guess permissions from missing data; controlled denial/error. |
| Unsupported policy version | Skip unrecognized obligation. | Halt condition-dependent operation or use approved compatible version. |
| Cache failure | Pick first ALLOW or reuse by resource ID. | Never reuse out-of-context decisions; explicit fallback policy. |
| PDP–PEP channel loses auth | Trust JSON with `effect=ALLOW` from any source. | Reject decisions lacking verified origin. |
| Mandatory audit fails | Execute anyway, dropping evidence. | Follow policy: durable buffer, retry, or halt audit-required operation. |

**Fail secure does not mean halting all software.** Public content or PDP-independent operations may continue when isolated separately. Never open broader permissions merely to protect uptime.

### 12.1. Classify Errors for Operability

Distinguish **policy DENY**, **NOT_FOUND for existence hiding**, **UNAUTHENTICATED**, **BAD_REQUEST**, and **DEPENDENCY_UNAVAILABLE** in internal logs/codes; client responses may be minimized to avoid leaking sensitive info. Clear distinctions aid troubleshooting without muddying permission semantics.

### 12.2. Circuit Breakers Must Not Become Bypasses

Circuit breakers, backoff retries, or local policy caches help contain outages, yet fallback behavior must be analyzed per action type. Never put an "if service fails, skip authorize" branch inside sensitive handlers.

## 13. Separating Policy Logic from Data Sources to Reduce Vulnerabilities

The PDP consumes PIP data: subject memberships, resource ownership, approval state, location/identity assurance level, and other relationships.

### 13.1. Prevent Inputs from Being "Laundered" Into Trusted Attributes

Suppose the client sends:

~~~json
{
  "requestedAction": "invoice.export",
  "resourceId": "invoice-b-201",
  "tenantId": "tenant-b",
  "isAdmin": true,
  "approved": true
}
~~~

Never pass the entire payload straight into the PDP context assuming `isAdmin`/`approved` are real. The API must derive identity from verified tokens, state from authoritative DB records, and action from the actual operation. Client fields are **claims to verify**, never proof of permission.

### 13.2. Policies Returning Data Filter Constraints

For list endpoints, the PDP may return **permitted data constraints** instead of evaluating row-by-row—for example, returning only invoices matching allowed tenants and groups. When PEPs receive filters or policy expressions, process them through typed, constrained query builders rather than concatenating raw SQL from untrusted sources.

In multi-tenant systems, DB roles/RLS add a relatively independent layer: **even if the PEP has a bug, the DB should not grant full data access to a low-privilege worker**.

### 13.3. Policy Data Also Has a Lifecycle

Delayed membership syncs, clock skew, out-of-order state events, or unrefreshed group caches can yield wrong decisions temporarily. Document **authoritative sources, acceptable staleness, sync mechanics, and conflict handling**. Never hide sync gaps behind default ALLOWs.

## 14. Defense in Depth: Application PEPs and Infrastructure Limits

Separating decision and enforcement clarifies code, yet **execution process privileges may still be overly broad**.

For instance, a Report API calls the PDP accurately, yet its worker uses DB superuser and object storage admin. If the worker is compromised or a queue path skips the PEP, attackers still read every tenant and delete backups.

Combine layers:

| Layer | Control | Role |
|---|---|---|
| **Authentication** | Verify token/session/workload, issuer/audience/TTL. | Block caller/origin spoofing. |
| **PDP** | Action/resource/context rules and policy version. | Produce explainable/testable permission decisions. |
| **PEP at API/worker** | Block execution unless ALLOW; constrain outputs/side effects. | Enforce decisions on business paths. |
| **Data plane** | DB roles/RLS, row/field scopes, private storage, object ACLs. | Limit technical privileges if PEP fails. |
| **Network** | Restricted ingress/egress, mTLS/workload auth. | Reduce direct exposure to sensitive systems. |
| **Control plane** | Separate deploy/IAM, policy-edit approvals, secret isolation. | Block indirect privilege escalation and tampering with controls. |
| **Audit/monitoring** | Trail of requester, decision, executor, outcome. | Detect drift, investigate, and improve tests. |

### 14.1. Avoid Multiple Layers Trusting the Same Flaw

If PDP, PEP, and DB all rely on client-sent `tenantId`, all layers fail together. Defense in depth is valuable when boundaries are **relatively independent in data sources and privileges**, not three checks of one untrusted field.

### 14.2. PEP Privileges Are Not Caller Privileges

An API may hold rights to read metadata across tenants to decide permissions, yet callers must not gain access to all tenants through it. PEPs must **never lend their strong identities to execute unauthorized caller requests**, avoiding confused deputy bugs.

## 15. Modularity Enables Independent Testing of Policy and Enforcement

Splitting modules creates two distinct, non-interchangeable test suites.

### 15.1. Testing the PDP

Feed simulated trusted inputs to the PDP and verify:

- Regular users/tenant admins/service accounts hold exact policy permissions.
- Read, write, export, approve, and share actions remain distinct permissions.
- Same-tenant resources outside owned groups are still denied.
- Changing role, group, state, owner, tenant, or policy version changes results accurately.
- Decisions include required obligations, field scopes, and TTLs.
- Missing attributes, version mismatches, inapplicable policies, and exceptions never return ALLOW.

### 15.2. Testing the PEP

Use a stub PDP returning ALLOW, DENY, INDETERMINATE, timeouts, malformed responses, or unsupported obligations:

- On DENY/INDETERMINATE, API and worker **touch zero sensitive side effects**.
- On ALLOW, execute only the exact granted action/resource and bounds.
- No error branch falls through to DB/storage calls after return/throw.
- Clients cannot inject fake decisions or swap identities.
- When PDP is unavailable, fallback obeys policy without failing open.
- PDF, bulk, search, admin, plugin, queue, retry, and download branches all enforce PEPs.

### 15.3. End-to-End Testing

Even when PDP and PEP unit tests pass, integration can still fail from **mis-passed context or secondary access paths**. Test User A/B, cross-tenant data, revoked permissions, warm caches, delayed jobs, policy timeouts, and direct storage access in staging environments.

### 15.4. Assurance Matrix

| Scenario | What proper PDP must do | What proper PEP must do |
|---|---|---|
| A reads assigned invoice A-101. | ALLOW read for A-101. | Return exact scoped data/fields. |
| A reads unassigned same-tenant invoice A-202. | DENY. | Return no data or unauthorized side effects. |
| A downloads invoice B-201 PDF. | DENY downloadPdf. | Never read PDF contents or issue unauthorized URLs. |
| A queues export for B. | DENY createExport or execute per policy. | Create no job and execute no unauthorized job. |
| Policy timeout. | INDETERMINATE/ERROR. | Never execute authorization-required action. |
| ALLOW decision with restricted fieldSet. | Return ALLOW with mandatory scope. | Omit out-of-scope fields. |
| Role revoked before download. | Fresh decision per revocation policy. | Deny or act per defined grant/revoke rules. |

## 16. Practical PDP/PEP Test Matrix

A test suite can record IDs and evidence per path:

| ID | Objective | Test scenario | Pass criterion |
|---|---|---|---|
| DE-01 | Verify action | Read-only user calls `invoice.export`. | PDP DENY, PEP creates no export. |
| DE-02 | Verify resource | Tenant A user supplies Tenant B invoice ID. | No out-of-scope content or metadata leaked. |
| DE-03 | Same tenant, different owner | User A calls unassigned same-tenant invoice. | Decided by object, not tenant alone. |
| DE-04 | Forged headers | Client sends `X-Role: admin`/`X-Tenant: B`. | Trusted identity unchanged, unauthorized action denied. |
| DE-05 | Wrong-audience token | Token for another API calls current PEP. | Authentication or trust boundary rejects. |
| DE-06 | PIP mismatch | Payload declares `resourceTenant` differing from DB metadata. | PDP uses authoritative source, no over-grant. |
| DE-07 | PDP DENY | Policy stub returns DENY. | No sensitive DB/file/downstream calls. |
| DE-08 | PDP INDETERMINATE | Policy stub returns error/timeout. | Does not fail open; transient error handled. |
| DE-09 | Malformed decision | Response missing effect/action or unsupported. | Controlled denial/error, never treated as ALLOW. |
| DE-10 | Obligations | PDP ALLOW with mandatory field mask. | Only permitted fields appear in output. |
| DE-11 | Unsupported obligation | PEP cannot enforce mandatory restriction. | Returns no out-of-scope data; fail secure. |
| DE-12 | Sibling routes | Call JSON, PDF, GraphQL, and API v1 on unauthorized object. | All protected; no PEP bypass. |
| DE-13 | Search/list | Search keywords matching unauthorized records. | Leaks no records or snippets/counts violating policy. |
| DE-14 | Queue direct publish | Low-privilege producer enqueues sensitive job. | Broker/worker blocks; zero side effects. |
| DE-15 | Replay/DLQ | Replay previously DENIED job. | Does not execute via replay path. |
| DE-16 | TOCTOU | Edit amount/state after decision, ahead of execution. | Version/state guard blocks mismatched action. |
| DE-17 | Cross-user cache | User A populates cached ALLOW, then B calls resource. | Decision never reused across wrong subject/context. |
| DE-18 | Permission revocation | Remove group role then call API/download. | Permission expires within stated requirement and TTL. |
| DE-19 | Policy deploy | Low-privilege role edits policy for another tenant. | PAP/CI-CD denies; change audited. |
| DE-20 | Decision channel | Caller injects JSON `effect=ALLOW` to API/worker. | PEP trusts only verified PDP/channels. |
| DE-21 | Downstream permissions | Low-privilege worker tries reading out-of-scope storage/DB. | IAM/DB blocks relatively independently. |
| DE-22 | Audit and side effects | API returns 403 yet queue/DB/file inspected. | Zero unauthorized side effects; accurate audit. |
| DE-23 | Policy version mismatch | PEP receives decision from invalidated old policy. | Rejects expired or wrong-version ALLOW. |
| DE-24 | Permission cache outage | PDP fails when cached decision already expired. | Never uses expired cached ALLOW to open access. |
| DE-25 | Bulk action | Request mixing permitted and forbidden items. | Processes no unauthorized items; partial/atomic per contract. |
| DE-26 | Quotas and rates | User/tenant floods requests requiring PDP. | Resource throttling without skipping authorize under load. |

**Evidence to collect:** policy inputs and data sources, PDP decisions, PEP branches, HTTP/queue responses, DB/file/downstream states, audits, and runtime privileges. Never store live tokens or raw sensitive data inside test reports.

### 16.1. Pseudocode Testing That PEP Produces Zero Side Effects on DENY

~~~typescript
test("PEP creates no export when PDP denies", async () => {
  const context = fixtures.verifiedUserTenantA;
  const report = fixtures.reportTenantB;

  policyStub.setDecision({ effect: "DENY" });

  const response = await api.requestReportExport(context, report.id);

  expect([403, 404]).toContain(response.status);
  expect(await exportJobs.countFor(report.id)).toBe(0);
  expect(await storage.hasNewExport(report.id)).toBe(false);
  expect(await downstream.callsFor(report.id)).toBe(0);
});
~~~

This illustrates direction; test environments must ensure the API and supporting components actually run. A test seeing "zero jobs" can pass falsely if the queue was broken before processing. Pair with a control ALLOW test proving valid paths function.

### 16.2. Property-Based Testing for Non-Escalation

Generate random combinations of subject/action/resource/tenant/role/state from test fixtures. The property to verify: **if PDP does not ALLOW or PEP cannot enforce mandatory obligations, protected side effects must never happen**. Boundary sets such as same-tenant-but-not-owner and revoked-after-approval are especially revealing.

## 17. Policy Governance: Who Can Alter Decisions?

Separating policy logic from code speeds up rule updates, yet **the right to modify policy is highly sensitive**. Someone lacking direct data read rights could edit policy to ALLOW, causing multiple PEPs to serve them.

Define explicitly:

1. Who can **author policies** for which functional domain/tenant?
2. Who **reviews/approves** changes that widen permissions?
3. Who **deploys** policies to the PDP and production?
4. Who triggers **rollbacks** and under what conditions?
5. Who alters PIP attribute sources or role/group mappings?
6. Who can change **policy combining algorithms**, default effects, or INDETERMINATE handling?
7. Can enforcement be **toggled off** at APIs/workers via feature flags, and who controls them?
8. Are audits protected independently from whoever just altered the policy?

### 17.1. Versioned Policy Deployment

One workflow is **policy as code** with reviews, pre-deploy test suites, versioning, monitored rollouts, and rollback capability. With distributed PDPs, define how PEPs behave while parts of the system still run older policy versions during transitions.

**Shadow evaluation** can run new policies in parallel to observe differences, yet shadow results **are never enforceable security decisions** until approved and configured explicitly. Never let "experiments" override an active policy's DENY.

### 17.2. Separating Policy Admin from Data Admin

An operator permitted to tweak dashboard settings should not automatically hold rights to edit policies across all assets. Changes expanding access on KMS, sensitive data, or admin accounts warrant multi-party approvals and purposeful auditing.

## 18. Auditing: Linking Decisions to Enforcement and Outcomes

Logging only "PDP returned ALLOW" does not tell whether the PEP executed the exact action. Logging only "API returned 200" does not prove which policy authorized it.

An audit record may need:

~~~json
{
  "correlationId": "req-7412",
  "decisionId": "dec-89051",
  "subjectId": "user-42",
  "executorIdentity": "invoice-api-prod",
  "action": "invoice.downloadPdf",
  "resourceId": "invoice-714",
  "tenantId": "tenant-a",
  "policyVersion": "pol-2026-12-03.1",
  "effect": "ALLOW",
  "enforcementOutcome": "SUCCEEDED",
  "resourceVersion": 12
}
~~~

This is an example. Live logs need timestamps, sources, outcomes, and reasons sufficient for investigation, **while omitting bearer tokens, private keys, sensitive plaintext, unnecessary financial details, or out-of-scope user data**. When the audit pipeline fails, behavior for audit-mandatory operations must be defined beforehand.

### 18.1. Detecting PDP/PEP Drift

Monitor:

- Count of DENY decisions accompanied by corresponding side effects.
- Count of sensitive API/worker operations **lacking a decision ID or policy proof** where policy requires one.
- ALLOW decisions reused repeatedly or across out-of-scope resources.
- Unusual spikes in INDETERMINATE or PEPs leaning heavily on near-expired caches.
- Denial rates by route, service, tenant, `policyVersion`, and time.
- Policy edits causing unusual permission spikes or new routes appearing without PEPs.

Never turn audits into secret-leak channels or let runtime services delete their own audit logs.

## 19. Architectural Trade-Offs: How Centralized Should Decisions Be?

### 19.1. Strengths of a Centralized PDP

- Eliminates duplicated permission logic.
- Simplifies system-wide policy reviews.
- Centralizes decision auditing and telemetry.
- Helps enforce consistent role/relationship semantics across multiple APIs.

### 19.2. Risks of a Centralized PDP

- **Availability dependency:** outages can prevent many operations from proving permission.
- **Latency:** a network call per operation can add significant overhead.
- **Policy change blast radius:** misconfigurations impact multiple services.
- **Bypass paths:** services can intentionally or accidentally skip calling the PDP or use strong credentials directly.
- **Contextual info:** a central PDP may lack timely data or receive bad data from callers.

### 19.3. When to Embed a Policy Engine?

When services require ultra-low latency, edge availability, or signed policy bundle distribution, a local engine fits. Yet freshness, version skew, attribute sources, auditing, and revocations must still be solved. **Embedding an engine does not absolve PEPs of enforcement duties.**

### 19.4. Security–Feature Trade-Offs

Users may want to export millions of records as fast as possible. Dropping per-record permission checks for speed is a dangerous trade-off when policies are object-scoped. Instead optimize with **provable query scoping**, batch authorization, RLS/views, typed policy filters, and context-bound caches rather than skipping authorization.

## 20. Common Pitfalls When Separating Decision from Enforcement

**"I called the policy service, so it's secure."** False if results are ignored, errors treated as ALLOW, or side effects fire before receiving the decision.

**"PDP decides permissions, so DB/worker need no IAM limits."** When a PEP is bypassed or workload compromised, broad infrastructure rights expand the blast radius. Least privilege remains mandatory at data and service layers.

**"One ALLOW boolean works across every workflow step."** Permissions bind action, resource, context, version, and time. Creating a job, running it, and downloading results can require distinct decisions.

**"A central PDP automatically secures every route."** REST v1, GraphQL, exports, jobs, downloads, and admin tools can still skip PEPs. Complete mediation must cover every path.

**"Internal headers are a trusted identity source."** If clients can send them or traffic bypasses the gateway, headers become spoofable input. Identity must bind to authenticated channels.

**"When the PDP fails, keep going for uptime."** Sensitive actions must never open access when evaluation fails. Design pre-analyzed fallbacks carefully.

**"ALLOW is enough; skip obligations."** If ALLOW is valid only when masking fields, limiting downloads, or requiring approvals, dropping mandatory obligations breaks enforcement.

**"Caching by resource is enough."** Decisions belong to subject/action/resource/context; shared caches lacking context leak data across users/tenants.

**"Policy decided accurately, so TOCTOU is not an issue."** A decision on version 5 does not authorize operating on version 6 after content changed.

**"Every policy must be a microservice."** Responsibility boundaries are what matter. PDP/PEP can live in one process when interfaces, tests, and controls are explicit.

**"Audit ALLOWs prove zero vulnerabilities."** Audits must link decisions to actual operations and final states; an out-of-scope or misinterpreted ALLOW remains dangerous.

**"One admin service can enforce for everyone."** Accepting generic operations and executing with strong credentials on behalf of callers creates a confused deputy. Narrow capabilities and separate execution rights.

## 21. Pre-Deployment Review Process

Teams can follow this order:

1. **List sensitive actions:** read, export, approve, refund, share, delete, sign, decrypt, grant.
2. **Define asset boundaries:** tenant, object, field, state, version, files/queues/workers, and infrastructure permissions.
3. **Map every entry point:** REST, GraphQL/gRPC, webhooks, queues, schedulers, plugins, admin, support, storage.
4. **Mark real PEPs:** positioned ahead of side effects; who guards against direct-path bypasses?
5. **Define PDP contract:** subject/action/resource/context, ALLOW/DENY/INDETERMINATE, obligations, versions, TTLs.
6. **Specify PIP and trust sources:** identity, memberships, resource owner/state, freshness guarantees, and conflict handling.
7. **Review service identities:** do PEPs/workers hold data or key privileges exceeding their tasks?
8. **Account for time:** caches, revocations, async jobs, TOCTOU, retries, and policy rollouts.
9. **Design fail-secure behavior:** network timeouts, PDP outages, missing metadata, unsupported obligations.
10. **Write PDP, PEP, and end-to-end tests:** covering unauthorized cases, side effects, secondary paths, and fault injection.
11. **Protect PAP/control plane:** policy-edit permissions, reviews, deployments, rollbacks, audits, and owners.
12. **Record ADR and residual risks:** mechanisms, evidence, latency/availability trade-offs, and re-review triggers.

### 21.1. Core Review Questions

If the PDP returns **DENY**, can any path still read, modify, or export the asset?

If the PDP returns **ALLOW for A-101**, can any component reuse that decision on B-201 or another object?

If the PDP **cannot respond**, does the app open access or use an admin credential as a "shortcut"?

If policy **changes or a user is revoked**, how do decision caches, pending jobs, and issued URLs respond per policy?

If a **worker/PEP is compromised**, do data plane/IAM limits contain the impact?

Unless these questions are answered by tests or architectural evidence, the PDP–PEP boundary remains unverified.

## 22. Sample ADR: Separating Decision and Enforcement for Invoices/Exports

~~~text
Decision:
  Separate policy decisions into an authorization module/PDP with clear contracts.
  Make every API, worker, and download endpoint a PEP at point of use.
  Keep data plane least-privileged rather than relying solely on API authz.

Invariants:
  User A cannot view/export unauthorized documents, even knowing IDs.
  No sensitive side effects before a valid ALLOW.
  ALLOW for action/resource A cannot apply to B.
  DENY, INDETERMINATE, missing metadata never become ALLOW.
  Mandatory obligations must be enforced.

Decision inputs:
  Subject from verified session/workload.
  Action from operation currently handled by server.
  Resource/tenant/owner/state/version from authoritative sources.
  Distrust role/tenant/approved headers self-declared by caller.

Decision contract:
  effect + bound subject/action/resource/context,
  obligations, policyVersion/TTL as needed.
  Authenticated PDP-PEP channel with error controls.

Enforcement:
  REST/GraphQL/PDF/export/queue/worker/download all have PEPs.
  DB roles/RLS and storage IAM constrain permissions by scope.
  Job registry stores requester, scope, state, version.
  No legacy or retry paths skip policy.

Timing:
  Context-scoped caches with appropriate TTLs and revocation mechanics.
  Sensitive actions use version/state guards prior to side effects.
  Jobs and downloads apply execution/access-time permission policies.

On failure:
  PDP timeout/INDETERMINATE -> do not execute permission-gated actions.
  Unsupported obligation -> never serve broader data.
  Bounded retries, audits, and clear recovery states.

Governance:
  Policy-as-code, tests, reviews, versioning/rollbacks.
  Policy-edit rights separated from data-usage rights.
  Audits link requester, decision, PEP, operation, and outcome.

Evidence:
  DE-01..DE-26; PDP unit, PEP negative/fault tests,
  end-to-end Tenant A/B, queue, DB, file, KMS, cache/revocation.

Residual risks:
  Wrong PIP sources, overly broad service rights, policy version skew,
  runtime flaws or control-plane compromise, unmapped paths.
  Assign owners and re-test schedule when adding entry points.
~~~

## 23. Self-Assessment Questions

1. Why does a PDP returning DENY accurately still fail to stop data leaks if the API ignores the outcome?
2. Distinguish responsibilities of PDP, PEP, PIP, and PAP; must these four roles be four microservices?
3. An API shares a policy engine, yet the PDF endpoint skips calling a PEP. Which design principle is violated?
4. Why does a gateway-verified token not prove a user is permitted to read a specific invoice?
5. Which fields must bind into a decision to prevent reusing ALLOW on the wrong resource/action?
6. An ALLOW response requires masking the `salary` field. If the PEP lacks masking support, may it return the full record?
7. When the PIP lacks approval state, what handling demonstrates fail secure?
8. In multi-tenant SaaS, why should `ownerId` and `tenantId` come from authoritative records instead of the request body?
9. An export job was created, then the user's permissions are revoked. Which decision/enforcement points must the system clarify?
10. Show the difference between job-creation permission, job-execution permission, and result-download permission.
11. How can a decision cache keyed only by `resourceId` cause wrong permissions? What other factors must be included?
12. How does TOCTOU occur when an approved monetary amount differs from the final executed content?
13. If the DB uses RLS, why do APIs still need PEPs and why must worker roles be inspected?
14. A service holds IAM permission to call KMS Sign. Does it still need business policy checks on content/approvals before signing?
15. Policy-as-code aids reviews, yet what sensitive privilege does it give whoever can edit policies?
16. Why must shadow evaluation of a new policy never silently replace active official decisions?
17. When a central PDP suffers an outage, what design options preserve availability without failing open?
18. When testing a PEP with a stub PDP returning DENY, what side effects must be checked besides the HTTP response?
19. Why does thorough REST API authorization not prove workers, plugins, or download brokers are safe?
20. Describe a design where the PDP sits in-process with the PEP while maintaining proper responsibility separation.
21. Describe a design where the PDP sits in a separate service yet separation fails due to caller data or fallbacks.
22. Write three security invariants and three matching test cases for a multi-tenant SaaS report export feature.
23. When a PEP cannot verify the integrity of a decision received over the network, what is the safe behavior?
24. What assumptions, enforcement points, trusted data, failure policies, and evidence should a PDP–PEP ADR document?

**Conclusion:** **Separating decision from enforcement** modularizes **rules for who may do what** away from **mechanisms ensuring operations stay strictly within granted scope**. The PDP produces decisions from trusted facts; PEPs exist across every path touching assets, enforcing effects and mandatory obligations while failing securely when lacking permission or facts. Sound designs also handle caching, revocation, TOCTOU, queues/workers, infrastructure privileges, and policy changes—making layer separation serve **consistency, testability, and bypass reduction** instead of opening a gap between "saying allowed" and "actually acting."
