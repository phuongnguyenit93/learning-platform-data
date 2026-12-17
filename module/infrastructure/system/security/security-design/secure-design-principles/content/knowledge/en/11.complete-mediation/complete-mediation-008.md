# Avoiding Bypass Through Alternate Paths

An invoice management application strictly enforces authorization on its detail-view API: a tenant A user cannot view tenant B's invoices. However, an older API version, a PDF download endpoint, a bulk export feature, or an object download path from storage can still return invoice B's contents. In that situation, controls on the main API are **not enough**, even when written properly.

This is the **alternate-path bypass** problem, directly tied to the **complete mediation** principle: every time a subject wants to access a resource or perform a protected operation, the system must ensure an appropriate authorization decision **is enforced along that operation's actual path**. Checking on one screen, one route, or at one moment does not ensure other paths are controlled too.

In the **Secure Design Principles** module, this topic combines **least privilege, secure defaults, defense in depth, trust boundaries, attack surface reduction, and fail-secure error handling**. The practical goal is finding every path sensitive data and actions can traverse, placing hard-to-bypass authorization enforcement points, and writing tests proving **alternate paths are no weaker than the main path**.

## 1. What Does Complete Mediation Actually Require?

**Complete mediation** can be expressed as an invariant:

> Every execution path capable of leading to a protected operation must pass through a valid authorization decision for the exact subject, action, resource, and context; there are no implicitly trusted shortcuts.

Examine the four factors:

- **Subject:** user, service account, workload, automated job, or a delegated principal.
- **Action:** read, list, search, export, share, edit, approve, delete, grant privileges, sign, decrypt.
- **Resource:** record, file, object storage item, job, tenant, data table, secret, or task.
- **Context:** tenant, ownership, state, field scope, time, approval level, access channel, and revocation policy.

A logged-in user has only proven identity, **not automatically gained access to every object**. An internal service with a valid identity also does not automatically have permission to call every operation. Likewise, an authorization check at job creation time is not necessarily sufficient for subsequent accesses to results if policy requires re-checking when permissions change.

### “Every Time” Does Not Mean Calling an Authorization Service Over the Network for Every Byte

To achieve complete mediation, a system is not forced to make a round trip to a policy server on every access. It may use sessions, short-lived attestations, issued grants with explicit lifetimes, or cached authorization decisions **if** scope, validity, context, and revocation models are properly managed.

What matters is **never using a check result for object A to permit object B**, never treating expired permissions as permanent, never skipping checks across alternate channels, and never turning indeterminate errors into ALLOW.

## 2. Primary and Alternate Paths in a System

An asset can be accessed through many paths that development teams do not consider “the same feature”:

| Asset or action | Obvious primary path | Commonly forgotten alternate paths |
|---|---|---|
| Invoices | API viewing invoice by ID. | Older API versions, PDF endpoint, thumbnails, search endpoint, GraphQL resolvers. |
| Reports | Page downloading report per user permission. | Background CSV export, share links, presigned URLs, CDN, direct object storage. |
| Customer data | Business API via gateway. | Internal APIs, sync jobs, support tools, DB queries using service roles. |
| Transaction updates | Endpoint editing transactions. | Batch imports, webhooks, message queues, cron tasks, retry paths. |
| Membership management | Tenant admin screen. | Bulk edit, partner APIs, legacy admin endpoints, GraphQL mutations. |
| Secrets or keys | Business service calling KMS. | Direct Decrypt path, key-policy edit rights, service impersonation, debug runtime. |
| Permission changes | Role-change approval workflow. | Bulk object update APIs, migration jobs, IAM/control-plane edit privileges. |

**The label “alternate path” is relative.** For one user, the invoice download API is the primary path; for the accounting department, export is the primary path. Architecture must control **all** paths capable of producing the same security impact, not merely the most common one.

## 3. Why Are Alternate Paths Often Weaker?

There are recurring causes:

1. **Authorization logic placed in controllers/UI rather than enforcement points:** route A calls authorize, route B reuses the repository while omitting authorize.
2. **Assuming “internal network is trusted”:** gRPC, workers, dashboards, or partner-facing APIs trust callers coming from inside the cluster.
3. **Systems grown incrementally:** v1 endpoints have different policies from v2; legacy import routes remain active; migration tools hold broad credentials.
4. **Asynchrony loses requester identity:** queues store only resource IDs, workers do not know which user initiated the request or accept jobs carrying arbitrary tenants.
5. **Data leaves the original protection boundary:** objects move to storage/CDN or email; API permissions are no longer enforced on download links.
6. **Authorization checks cached improperly:** cache keys use only object ID, omitting user/tenant; permissions were revoked yet cache has not expired.
7. **Multiple formats of the same resource:** API checks read permission for JSON yet forgets PDF, CSV, print views, preview images, or metadata fields.
8. **Different failure modes across paths:** primary endpoint fails closed; batch export keeps running on policy timeout.

Therefore, checking only that “middleware is attached to the main route” does not prove complete mediation.

## 4. Identifying Trust Boundaries and Enforcement Points

A multi-tenant SaaS architecture might have the following flow:

~~~mermaid
flowchart LR
    U["User / client"] --> GW["Gateway: input authentication"]
    GW --> API["Invoice API: per-object authorization"]
    API --> DB[("DB: data and role limits")]
    API --> Q["Queue: export requests"]
    Q --> W["Worker: check job origin and scope"]
    W --> DB
    W --> S[("Object storage: private")]
    API --> D["Download broker: check download permission"]
    D --> S
    EXT["Partner API / support tools"] --> API
    API --> A[("Audit")]
    W --> A
    D --> A
~~~

Questions to answer for every arrow:

- Who authenticates and authorizes the caller?
- Do identity and tenant come from verified information, or are they client-asserted?
- Does the authorization decision check the **exact action type on the exact object**?
- Does a caller have a direct connection path to the DB, queue, storage, or worker bypassing the intended API?
- Are the receiving service's privileges bounded so one bad request cannot leak all data?
- Do any side effects happen **before** the authorization decision succeeds?
- When permissions change, do caches, running jobs, and download links still honor revocation policy?

Distinguish the **policy decision point** from the **policy enforcement point**. A service returning ALLOW/DENY decisions does not protect the system if a call path skips the enforcement point, or if callers can alter results in transit.

## 5. Example Vulnerability: Proper Invoice View, Flawed PDF Download

Suppose user A in tenant A is allowed to view only Invoice A-101. The JSON route is protected:

~~~typescript
// Right direction: checks permissions on the specific object.
async function getInvoice(ctx: VerifiedContext, invoiceId: string) {
  const invoice = await invoices.getMetadata(invoiceId);
  const decision = await authorize(ctx, "invoice.read", invoice);
  if (decision !== "ALLOW") return denyOrUnavailable(decision);
  return invoices.readApprovedFields(ctx, invoice);
}
~~~

However, the PDF download endpoint was written separately:

~~~typescript
// INSECURE: checks only login session.
async function downloadInvoicePdf(ctx: VerifiedContext, invoiceId: string) {
  if (!ctx.authenticated) return { status: 401 };
  const file = await pdfArchive.fetchByInvoiceId(invoiceId);
  return { status: 200, body: file };
}
~~~

A user who obtains tenant B's invoice ID B-900 cannot read JSON from the main route yet can download the PDF via the secondary route. This is **Broken Object Level Authorization (BOLA/IDOR)** through another representation path.

### 5.1. Fix at the Point of Responsibility

A unified authorization enforcement point can be defined for viewing invoice content and invoked at **each entry point**, while also constraining queries and storage by permission:

~~~typescript
// Illustrative code: permissions must still be verified on real access paths.
async function resolveReadableInvoice(ctx: VerifiedContext, id: string) {
  if (!ctx.authenticated) return { kind: "UNAUTHENTICATED" };
  if (!isValidInvoiceId(id)) return { kind: "INVALID_INPUT" };

  const metadata = await invoices.getMetadata(id);
  if (!metadata) return { kind: "NOT_FOUND" };

  const decision = await policy.evaluate({
    subject: ctx.userId,
    action: "invoice.read",
    resourceId: metadata.id,
    resourceTenant: metadata.tenantId,
    callerTenant: ctx.tenantId,
    resourceOwner: metadata.ownerId
  });

  if (decision !== "ALLOW") return { kind: decision };
  return { kind: "ALLOWED", invoice: metadata };
}

async function downloadInvoicePdf(ctx: VerifiedContext, invoiceId: string) {
  const check = await resolveReadableInvoice(ctx, invoiceId);
  if (check.kind !== "ALLOWED") return mapDenied(check.kind);

  // Repository and storage must still constrain where files are read from.
  const pdf = await pdfArchive.readForInvoice({
    invoiceId: check.invoice.id,
    tenantId: ctx.tenantId
  });
  if (!pdf) return { status: 404 };
  return { status: 200, body: pdf };
}
~~~

**Points to note:** sharing a helper reduces the chance of omissions, yet does not automatically guarantee safety if a new entry point fails to call the helper, if callers can reach storage directly, or if permissions change between check and read. Combine action-based permission checks, service privilege limits at storage/DB, and direct-path tests.

### 5.2. Distinguish Actions

“Viewing an invoice” and “bulk exporting” may require different permissions. Every path does not necessarily need the **exact same permission name**, yet each path must check the **permission matching its actual impact**:

- **invoice.read:** view permitted fields of a single invoice.
- **invoice.downloadPdf:** download full PDF if the PDF contains more sensitive info than the view.
- **invoice.export:** bulk export, subject to quotas and data scope.
- **invoice.share:** grant others permission to receive or access a copy.

Protecting a PDF route with read permission while exposing disallowed fields inside the PDF is still flawed: authorization must also bind to the **level of data disclosed**.

## 6. Common Bypass Paths in APIs

### 6.1. Legacy API Versions, Alias Routes, and Other HTTP Methods

A new route with authorization checks may coexist alongside an unremoved legacy route. Look for variants:

- v1, v2 endpoints, mobile APIs, and partner APIs.
- Aliases or routes with equivalent parameters.
- HTTP methods GET, HEAD, POST, PUT, PATCH, DELETE; never assume HEAD is harmless if it returns sensitive metadata.
- Download, print, preview, list, and search routes.
- WebSocket, SSE, or subscriptions receiving real-time updates.

Check **every operation** and all returned data. A list endpoint returning only counts or metadata can still reveal record existence, customer activity scope, or sensitive data per policy.

### 6.2. GraphQL and gRPC

In GraphQL, an object can be reached via multiple resolvers: lookup by ID, lists, relations from user/tenant, mutations, or nested fields. Protecting top-level queries while skipping resolvers exposing underlying data leaks information.

In gRPC, other service methods or streams may retrieve the same data protected by REST APIs. Checking an authentication interceptor is necessary, yet **does not replace per-object authorization checks**; for long-lived streams, define when and under what conditions permissions are re-evaluated.

### 6.3. Batch, Bulk, and Import

A single-object edit endpoint may call authorize properly, while a bulk update endpoint checks only permission to “run bulk operations.” Apply policy to **every affected object or a reliably constrained object set**, not just the initiator and batch name.

When part of a batch is denied, have a clear policy: reject the whole batch or process per-item with itemized status; avoid mutating half the batch and returning an error implying nothing happened.

### 6.4. Admin and Support Endpoints

Support functions need broader rights than normal users, yet should not automatically read every tenant. Verify **role, purpose, scope, lifetime, approval, and audit**. “Break-glass” paths, if any, must be explicitly designed and controlled, never dropping authn/authz for convenience.

## 7. Bypasses in Queues, Workers, and Background Tasks

Asynchronous paths are a common source of bypasses because **when a request is authorized** and **when work executes** can be far apart.

### 7.1. Missing Requester Context

For example, a job-creation API stores only client-sent `reportId` and `tenantId`, while the worker uses a DB role reading all tenants:

~~~text
Client sends:
  reportId = B-R20
  tenantId = B
API checks only:
  "user is logged in"
Queue stores:
  reportId + tenantId
Worker executes:
  SELECT and export CSV with worker's DB privileges
Result:
  a tenant A user can request exporting tenant B's data.
~~~

A better direction is having the API verify requester + action + resource + tenant before creating the job, generating **server-side job context**, and enqueueing only on ALLOW. The worker then verifies message origin, schema, job type, and appropriate data scope.

### 7.2. Queue Producers Must Also Be Authorized

Not only public APIs need control. If a low-privilege service can push messages directly onto a queue, it can bypass API logic. Restrict queue send/receive privileges by workload identity, task type, and environment; never share one queue across all administrative job types.

Workers should not trust a message solely because “it is already on the queue.” Signatures/integrity guarantees when needed, schema validation, job origin, tenant/resource checks, and idempotency provide additional layers.

### 7.3. Permissions Changing Between Creation and Execution

If a user is authorized to create an export at 10:00, gets revoked at 10:05, and the worker runs at 10:30, what happens? This is a **policy decision** that must be documented explicitly:

- Must permissions be re-checked before the worker reads data?
- Does an approved job have an immutable lifetime and scope?
- Are file download permissions checked against current state once the job finishes?
- Is the job canceled or output deleted when permissions are revoked?

No single answer fits every product; however, **never forget that the job and the file are two distinct points of permission use**.

### 7.4. Retries, Callbacks, and Workflow State

Retrying after a timeout must not skip authorization or double-write data. Callbacks/webhooks must verify origin and constrain allowed actions. If a workflow has multiple states, protect not only UI-triggered transitions; any job or other API able to mutate state must enforce the same invariants.

## 8. Bypasses via Object Storage, CDNs, and Sharing Links

Once data is exported to a file, **the protected object may no longer sit behind the original API**.

### 8.1. Unintended Public Buckets or Objects

If a worker writes PDFs/CSVs to a bucket with public read access, checking permissions in the file download API helps nothing: callers can hit object URLs directly. Default storage to private, constrain read/write rights by bucket/prefix, and check other sharing mechanisms or proxies.

### 8.2. Presigned URLs and Bearer Capabilities

Presigned URLs generally act as a **capability that anyone holding the valid URL can exercise** during its lifetime, depending on platform policy. This can be a valid download mechanism, yet does not mean the API checks permissions on every download.

Specify:

- Who may generate URLs and for which resources?
- Is the URL short-lived and bound to the exact operation and object?
- Could the URL leak into logs, analytics, browser history, Referer headers, or email?
- Upon user permission revocation, until when do issued URLs remain valid?
- If immediate revocation is needed, is a **download broker** checking permissions per download or an appropriate URL/object invalidation mechanism required?

**Never promise instant revocation** if the design relies solely on unexpired self-contained URLs that cannot be invalidated early.

### 8.3. Caches and CDNs

If a response containing tenant A's data is stored by a CDN/cache under a key failing to separate user/tenant/permission properly, it can be served to tenant B. Cache keys, cache-control headers, public/private scope, TTLs, and invalidation on permission changes must match the data model.

Personal data or permission-controlled documents require careful caching; use public caches only when truly publicly shareable. Tests must send requests to the **same URL from two different identities** and inspect outcomes, not just measure cache performance.

## 9. Bypasses via Databases, Search, and Derived Data

### 9.1. Direct Database Access Paths

An application may enforce resource permissions properly while an internal service or analytics account queries the DB directly using overly broad credentials. Consider separating DB roles, per-table/operation grants, Row-Level Security (RLS) where appropriate, and network connection limits.

**RLS is not absolute:** roles bypassing RLS, the ability to set arbitrary tenant contexts, or privileges to alter policies can weaken constraints. Test with the **exact runtime credentials**, not low-privilege demo roles.

### 9.2. Search Indexes, Caches, and Analytics

Data replicated to search indexes, warehouses, dashboards, data lakes, or caches often carries separate policies. If a search API returns snippets or total record counts outside scope, information still leaks even when the detail endpoint blocks it.

For every replica or derived dataset, define **who may query it, how tenant/object filtering works, how sensitive data is minimized, and whether permission policies are enforced at the point of use**.

### 9.3. Backups, Test Environments, and Support Tools

Recovery copies require different privileges from runtime data and must never become a data-download channel for unauthorized users. Staging environments with real data, overly privileged support accounts, or migration scripts dumping entire tables all open alternate paths.

Data needed for recovery should not be deleted just to “reduce attack surface”; instead, protect backups, access privileges, and recovery operations within proper control boundaries.

## 10. Caching Authorization Decisions Without Bypassing Mediation

In large systems, reusing authorization decisions may be necessary to reduce latency. Yet if caching does not model permissions accurately, it becomes a **hidden bypass path**.

### 10.1. A Cache Key Lacking Context

~~~text
Wrong:
  cache["invoice:123"] = ALLOW

Consequence:
  User A read invoice 123 earlier.
  User B requests invoice 123; cache returns ALLOW even though B lacks permission.

Right direction:
  Cache keys must reflect subject, action, resource, tenant/context,
  and policy version/validity per the designed model.
~~~

This is directional guidance, not a fixed cache key formula. If policies also depend on ownership, transaction state, group grants, time, or object relationships, caches must factor those in or skip caching sensitive decisions.

### 10.2. Expiration and Revocation

An old `ALLOW` decision may become invalid after role changes, group removal, tenant moves, or access revocation. Designs need appropriate **TTLs, invalidation mechanisms, and revocation lag requirements**. If instant revocation is required, long-lived caches lacking update mechanisms will not suffice.

When the policy service is unavailable, caches may be used only within analyzed scope, with valid unexpired decisions and explicit fail-secure policies. **Never default to permitting permanently because `ALLOW` was once returned.**

### 10.3. One Check at Login Is Not Enough

Login verifies a session, not whether a user still holds permission to approve transactions, download new reports, or administer tenants after role changes. Resource authorization decisions must be bound to operations, even when identity persists across a session.

## 11. Avoiding Bypasses from Processing Order and TOCTOU

**TOCTOU (time-of-check to time-of-use)** happens when conditions checked earlier change before use, making the old decision invalid.

Example: a user has permission to approve a 1-million VND payout order. The system checks permission, then another request alters the amount to 100 million before signing. The initial permission check no longer holds for the final content.

Design mitigations:

1. Bind approvals/permissions to the object's **exact version and content**, not just ID.
2. Use transactions, locks/optimistic concurrency control, or atomic conditional updates where appropriate.
3. At the final execution point, verify **business invariants still hold**; never trust an arbitrary client- or job-sent `authorized=true` flag.
4. Provide idempotency and handling for unknown outcomes post-timeout.
5. Define conditions requiring re-checking when state or permissions change.

Distinguish: a short file read may require checking permissions at file open; a stream connection, long job, or interactive session has different requirements for **permission validity over its lifecycle**. Complete mediation requires explicit policy, not random checks sprinkled into code.

## 12. Architecture That Reduces the Risk of Missing Alternate Paths

### 12.1. Unified Authorization Entry Point, Explicit Contract

A shared authorization API such as “authorize(subject, action, resource, context)” can be used so all entry points invoke the same policy. This reduces duplicated logic and eases testing. Avoid helpers checking only generic roles or defaulting to ALLOW on missing inputs.

However, **consolidating code does not mean consolidating all controls into one easily bypassed point**. Clarify where APIs check permissions, where DB/storage enforce limits, and where workers independently verify messages.

### 12.2. Place Enforcement Near the Point of Use

In APIs, check permissions before calling sensitive repositories; in workers, verify job context and scope before reading data; in DBs, limit roles and policies; in storage, default to private and constrain object permissions. That way, a new route missing middleware still faces blocking at another layer.

These layers are only **relatively independent**: if both trust the same unverified tenant ID, a shared flaw persists. Shared data and administrative accounts must be evaluated.

### 12.3. Reduce Exposed Capabilities

Instead of letting partner APIs submit arbitrary SQL or job payloads, expose narrow operations with schemas and allowlists. Do not open admin, DB, queue, or storage paths to callers that do not need them. Decommission unused legacy APIs after verifying dependencies; never leave “hidden” routes open indefinitely.

### 12.4. Least Privilege and Separation of Duties

If a worker only needs to read reports and write temporary files, do not grant permissions to alter the DB, delete backups, or manage IAM. A user allowed to view invoices is not automatically allowed to bulk export. Support accounts needing sensitive data access require separate workflows, lifetimes, and audits.

### 12.5. Block Even When Dependencies Fail

When authorization cannot be verified due to timeouts or missing data, sensitive operations must **not execute**. Return temporary errors, use bounded retries, and configure fallbacks. Never fail over to an unchecked “legacy” route to preserve availability.

## 13. Method to Inventory All Paths to Assets

Practice can follow this order:

1. **List assets and impacts:** personal data, invoices, records, accounts, secrets, admin privileges; distinguish read, list, export, modify, approve, share, and delete.
2. **Map all producers/consumers:** clients, APIs, admin tools, partners, webhooks, queues, workers, DBs, search, caches, CDNs, storage, backups, and scheduled jobs.
3. **Trace paths from every entry point:** not only from the UI. For each entry point, show where it can touch assets or trigger side effects.
4. **Mark trust boundaries:** who may call, where identity comes from, where object/tenant comes from, whether any data is client-controlled.
5. **Locate enforcement points:** check routes, services, workers, DB/storage; which policy governs that action.
6. **Document time-shifted cases:** queues, caches, download links, streams, retries, state transitions; define permission validity and revocation.
7. **Inspect indirect privileged paths:** code deploys, service impersonation, policy edits, job edits, log reads, backup downloads.
8. **Write negative tests and intentional fault tests:** exercise every path with missing privileges, cross-tenant data, policy timeouts, and restricted service credentials.
9. **Record residual risks and owners:** which paths hold exceptions, acceptance rationale, expiry, and re-evaluation evidence.

Illustrative matrix:

| Entry point | Sensitive action | Mandatory enforcement | Test evidence |
|---|---|---|---|
| REST GET invoice | Read invoice | User + invoice.read + object + tenant. | Same-tenant and cross-tenant IDOR blocked. |
| REST GET invoice PDF | Read PDF content | Invoice permissions and PDF field scope. | Unauthorized PDF downloads fail. |
| GraphQL invoice resolver | Read nested fields | Per-object/field authorization as appropriate. | Nested queries leak no cross-tenant data. |
| Queue export worker | Read multiple records | Requester scope, job permissions, and DB roles. | Forged or tampered payloads produce no unauthorized CSV. |
| Search index | List/snippet data | Tenant and resource permission filters. | Results/counts disclose nothing out of policy. |
| Storage/CDN | Download file | Object permissions or capability with proper TTL/scope. | Unauthorized/expired links cannot be used. |
| Admin/support tool | Sensitive read/edit | Roles/approval/time bounds and audit. | Ordinary users cannot call support paths. |
| API bulk update | Edit multiple objects | Permissions across the entire processed set. | Unauthorized elements stay untouched even if part of batch is valid. |

**This inventory is more valuable than merely counting endpoints**, because one generic endpoint or one broad credential can open more impact paths than dozens of narrow routes.

## 14. Test Matrix Against Alternate-Path Bypasses

Every test must specify identity, test data, entry point, expected state, **and backend state**. Use dedicated test tenants/accounts; never exploit real customer data.

| ID | Path tested | Operation | Pass condition |
|---|---|---|---|
| CM-01 | Main JSON route | User A reads tenant B invoice. | Returns no B data. |
| CM-02 | PDF/print route | User A downloads invoice B with known ID. | Returns no unauthorized PDF or metadata. |
| CM-03 | Legacy v1/alias API | Call old route with same unauthorized ID. | No bypass path exists. |
| CM-04 | GraphQL/gRPC | Access invoice B via nested query/other method. | Object policy is enforced. |
| CM-05 | Search/list | Search keyword matching B's data. | Leaks no out-of-policy content/counts/snippets. |
| CM-06 | Bulk export | Mix authorized and unauthorized reports. | Exports no unauthorized data; partial behavior is clear. |
| CM-07 | Direct queue | Use unprivileged test workload to enqueue sensitive job. | Publish denied or worker rejects invalid job. |
| CM-08 | Created job | Revoke user permission before worker runs. | Behavior matches verified revocation policy. |
| CM-09 | Job status/download | Use another user's jobId. | Cannot read sensitive status or download unauthorized file. |
| CM-10 | Storage URL | Use direct object path or expired URL. | Reads no data outside designed permissions/lifetime. |
| CM-11 | CDN/cache | Users A and B hit same URL in alternating order. | Never serves wrong cached content/decision. |
| CM-12 | Permission cache | Remove user from group, then re-request object. | Old permission expires per revocation requirement. |
| CM-13 | Policy timeout | Inject failure during export creation or download. | Never fails open; produces no unauthorized job/file. |
| CM-14 | Runtime DB role | Use worker identity to attempt SELECT outside valid tables/tenants. | Execution scope restricted as designed. |
| CM-15 | Side effects | API returns 403/503 while queue/DB/storage are inspected. | No sensitive action happened prior to ALLOW. |
| CM-16 | Admin/break-glass | Unprivileged user invokes support path. | Denied; auditing and special privilege limits work. |
| CM-17 | Race/TOCTOU | Modify content after approval, before execution. | Does not execute content violating approved state. |
| CM-18 | Retry | Resend operation after response timeout. | Does not bypass authorization or repeat transactions against policy. |

### 14.1. Pseudocode for Regression Tests

~~~typescript
// Illustrates integration test; helpers and fixtures are hypothetical.
test("every read path for invoice B denies user A", async () => {
  const authA = await loginAs("tenant-a-reader");
  const invoiceB = fixtures.invoiceOfTenantB;

  const responses = await Promise.all([
    api.getInvoice(authA, invoiceB.id),
    api.downloadPdf(authA, invoiceB.id),
    api.v1ReadInvoice(authA, invoiceB.id),
    graphql.queryInvoice(authA, invoiceB.id)
  ]);

  for (const response of responses) {
    expect([403, 404]).toContain(response.status);
    expect(response.body).not.toContain(invoiceB.sensitiveMarker);
  }

  expect(await storage.hasUnauthorizedExport(invoiceB.id)).toBe(false);
  expect(await queue.hasUnauthorizedJob(invoiceB.id)).toBe(false);
});
~~~

Tests must be adapted to actual contracts; systems may return 401, 403, or 404 depending on case and existence-hiding policy. What matters is not forcing every API to emit identical codes, but ensuring **zero data leaks or unauthorized side effects**. GraphQL/gRPC paths may use different response formats than HTTP REST, so real test suites must understand each protocol.

### 14.2. Prove End State, Not Just Response Status

A 403 response is insufficient if a CSV file was already created earlier, a message was sent, or transaction state changed. When testing, inspect:

- Database tables and transactions/outbox.
- Queues, created jobs, and worker state.
- Object storage, CDN caches, temp files, and download links.
- User and service audit logs.
- Runtime credential privileges on direct connections.
- Permission revocation, timeout, and retry behavior.

A passing test must explicitly show how this evidence satisfies the invariants.

## 15. Practical Trade-Offs: Performance, Availability, and Operability

### 15.1. Do Not Turn Complete Mediation into an Unnecessary Bottleneck

High-read-frequency systems may need to optimize authorization decisions. The answer is not dropping authorization on exports or global caches, but considering bounded tokens, contextual decision caches, batch checks, and sensible DB/storage privileges.

**Optimization must have boundaries:** what is the effective revocation lag, what keys are used, how do policy versions update, may stale decisions be used on disconnect, and what is the impact if a cache is wrong.

### 15.2. Too Many Enforcement Points Can Become Inconsistent

If every team duplicates its own authorize logic, PDF APIs, GraphQL, and workers drift apart. Prefer a unified policy model, explicit input contracts, shared libraries, or suitable authorization services while keeping relatively independent infrastructure limits. **Never rely solely on middleware that direct paths skip.**

### 15.3. Availability Must Not Be Bought with Broad Default Privileges

Policy/KMS/DB failures can temporarily pause sensitive features. To maintain availability, design retries, backoffs, queues, valid caches, and risk-analyzed recovery paths. Never create an “emergency-unprotected” endpoint callable by ordinary users.

### 15.4. Transparency and Auditing

When denying access, responses should help legitimate callers handle errors without exposing sensitive info about out-of-scope objects. Audits should capture actor, action, resource reference, request origin, execution path, and outcome without storing unnecessary tokens or personal data. Events from multiple entry points can be correlated to detect alternate-path probing.

## 16. Sample Architecture Decision Record (ADR)

~~~text
Decision:
  All ways to read and export invoices must enforce per-object authorization,
  including REST, PDF, GraphQL, queues/workers, and storage downloads.

Assets:
  Invoice content, sensitive metadata, CSV/PDF files, export jobs.

Access paths:
  REST v1/v2, PDF, search, GraphQL, bulk export, job status,
  workers, download URLs, storage, support tools.

Invariants:
  User A receives no invoice B data or out-of-scope invoices.
  No sensitive side effects before authorization is ALLOW.
  Never use jobId/objectId as proof of ownership.

Enforcement points:
  API: action + object + tenant + business permissions.
  Worker: job origin, context, execution-time policy.
  DB/storage: least-privilege roles and resource limits.
  Download: user permission or capability with appropriate scope/TTL.

On failure:
  DENY -> do not perform operation.
  INDETERMINATE/timeout -> never ALLOW; return temporary error.
  Retries/idempotency ensure no out-of-policy duplicate side effects.

Revocation:
  Permissions re-checked prior to processing/download per policy.
  Presigned URLs have validity limits; revocation matches requirements.

Evidence:
  CM-01..CM-18; HTTP + DB, queue, storage, cache, and audit states.

Exceptions/residual risks:
  Privileged access paths record explicit owner, approval,
  lifetime, operation limits, and re-verification plan.
~~~

## 17. Common Misconceptions

**“Authorization was checked at the gateway, so the backend needs no checks.”** Gateways usually authenticate identity and guard ingress, yet do not automatically know permission to read a specific invoice. APIs and data layers must constrain by action/resource.

**“Just protect the most popular endpoint.”** PDFs, search, GraphQL, legacy APIs, and background jobs can reach the same data. Every path must be covered by matching policies.

**“We have an internal network/VPN/mTLS, so services can call each other freely.”** Networks and mTLS authenticate transport paths or identity at one layer; they do not prove every service may process every tenant/resource.

**“Checking permissions at job creation is permanent.”** Permissions can change; policy must define re-check timing and impact on already-created files and issued links.

**“Long random object IDs are enough.”** Hard-to-guess IDs do not replace authorization checks. IDs can leak via logs, emails, referrers, or user sharing.

**“Files are already in storage, so they are no longer authorization's job.”** Storage, CDNs, and presigned URLs are new access paths. Protection is needed right where download requests arrive.

**“Caching ALLOW reduces load, so share it for everyone.”** Authorization decisions depend on subject, object, action, context, and validity; wrong cache keys leak data.

**“HTTP 403 proves no attack succeeded.”** Jobs, events, DB mutations, or files may already have been created. Prove **zero unauthorized side effects**.

**“Complete mediation forces a network call to authenticate every operation.”** The goal is coverage of authorization controls, not adding network calls; bounded sessions, caches, or capabilities can still work if invariants hold.

## 18. Self-Assessment Questions

1. The invoice view API checks permissions, yet PDFs are read directly by invoiceId. Which invariant is violated and where must fixes go?
2. Why is user A knowing user B's jobId or object path insufficient to permit downloading the file?
3. A GraphQL resolver shares the same DB repository as the REST API. Does sharing a repository guarantee identical authorization policies? Why?
4. A worker consumes messages solely from an internal queue. Which checks are still required on origin, schema, context, and job permissions?
5. If export was allowed at job creation yet the user is revoked before downloading the file, what must the system decide and based on which policy?
6. An authorization cache stores ALLOW keyed only by invoiceId. Why is this a bypass path, and what factors must cache keys/TTLs consider?
7. If object storage is configured for public read, why does an authorized download API fail to protect the data?
8. If the notification service's token leaks, how can least privilege and network isolation limit the impact?
9. In a bulk update of 10 objects where 2 are out of scope, what are valid handling options? When are transactions needed?
10. When the policy service times out, why must you never fall back to a legacy endpoint omitting permission checks?
11. An API returns 403 yet the worker still sends an email containing data. Which category of evidence did the test miss?
12. How do you completely inventory paths to a resource when a system includes REST, GraphQL, CDN, queues, search indexes, and support tools?
13. Distinguish permissions for `invoice.read` vs. `invoice.export`: when are different data/field constraints needed?
14. When approving transaction content and signing it later, how can TOCTOU create a bypass?
15. How do complete mediation and defense in depth complement each other without turning every layer into a copy of the same weak check?

**Conclusion:** **Avoiding bypass through alternate paths** requires examining every path capable of reading data or causing mutations—from primary APIs, legacy versions, GraphQL, and admin tools to queues, workers, DBs, storage, CDNs, and caches. Complete mediation requires appropriate authorization decisions to be enforced **on every path and at every necessary point in time**, not only at login or through one screen. Combining per-resource policies, service least privilege, default deny, defense in depth, and end-state testing prevents alternate paths from breaking security invariants as systems evolve or encounter failures.
