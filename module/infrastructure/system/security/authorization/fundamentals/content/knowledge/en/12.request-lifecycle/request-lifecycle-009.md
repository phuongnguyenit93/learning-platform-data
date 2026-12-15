# Returning a Response — Completing the Request Lifecycle After Authorization Decisions

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, a request is processed by authenticating the **subject**, identifying the **action**, loading trusted **resource** and **context**, evaluating authorization policy (RBAC, ABAC, object- or tenant-level permissions), and executing on the server. **Returning a response** is the final step: turning the decision and execution outcome into the data, status code, and headers the client is allowed to receive.

This step may look like a simple `reply.send(...)` call, yet it can break the entire authorization system if it returns excess data fields, leaks IDs of unreadable resources, misuses response caches, starts streaming before checking ACLs, or reports success when the underlying transaction rolled back.

**Lesson objective:** design and test responses so they **accurately reflect the processing outcome**, **disclose only data the caller is authorized to know**, **create no extra permissions**, and **remain observable/auditable** without leaking security-sensitive details.

## 1. Where Does the Response Sit in the Request Lifecycle?

Overview flow:

```mermaid
flowchart TD
    A[HTTP request] --> B[Authenticate and resolve principal]
    B -->|Invalid| C[401 / safe authentication response]
    B --> D[Parse input, identify action]
    D --> E[Load resource and context from server sources]
    E --> F[PDP evaluates policy]
    F -->|Deny / NotApplicable| G[PEP blocks, normalizes error]
    F -->|Indeterminate / dependency error| H[Do not execute, safe error]
    F -->|Permit| I[PEP checks obligations and executes]
    I --> J{Business outcome}
    J -->|Committed / valid data| K[Projection, status, and headers]
    J -->|Conflict / rollback / error| L[Do not report false success]
    K --> M[Response to client]
    G --> M
    H --> M
    L --> M
    C --> M
```

Here:

- **PEP (Policy Enforcement Point)** enforces decisions in the API/service; clients must never bypass checks by calling endpoints directly.
- **PDP (Policy Decision Point)** returns a policy decision: `Permit`, `Deny`, `NotApplicable`, or `Indeterminate`.
- **PIP (Policy Information Point)** provides roles/memberships, ACLs, owner, classification, tenant, and context attributes from trusted sources.
- **PAP (Policy Administration Point)** manages policies and versions; policy changes can change the response to an identical request at another time.

**Invariant:** protected data may be returned, or an action allowed to occur, only when valid authorization exists and all mandatory constraints are satisfied. The response step is never the place to "override" a `Deny` into a `Permit`.

### Distinguishing Three Outcomes

| Layer | Question | Example |
| --- | --- | --- |
| **Authorization decision** | Is the subject **allowed** to perform the action? | PDP returns `Permit` for `document:update` |
| **Execution outcome** | Did the operation **happen** and commit? | DB updated version 8 → 9, or rolled back |
| **Response** | What is the client **allowed to learn** about the outcome? | `200` with permitted DTO; `409` on version conflict |

`Permit` does not guarantee `200 OK`. Someone permitted to approve an invoice can still hit `409 Conflict` if another user approved it first. Conversely, returning `200` is not proof that policy was evaluated correctly.

## 2. Principles for Designing Authorized Responses

1. **Authorization before data egress:** never send a single byte of sensitive content or unauthorized metadata before obtaining a valid decision.
2. **Disclose only permitted data:** even on `Permit`, restrict attributes, relationships, and list scopes to what the actor is allowed to view.
3. **Accurate protocol semantics:** HTTP status, body, headers, and timing reflect the true business state.
4. **Deny by default and fail closed:** without a trustworthy `Permit`, on PDP/PIP errors or unclear tenant info, never run protected operations.
5. **No unauthorized side effects:** writes, events, grant creation, and notifications run only after proper checks.
6. **Minimal responses:** never leak internal policies, sensitive role names, stack traces, tokens, tenants/owners, or resource IDs the caller may not know.
7. **Auditability:** record server-side decisions and outcomes, never substituting public audit logs for filtered responses.

Example: a user may view a document's **title** without permission to view its **content** or **share list**. If the API serializes a raw ORM object containing `content` and `shares[]` simply because `document:read-metadata` was granted, that response still violates authorization.

## 3. Mapping Decisions to HTTP Status Codes and Behavior

No single status code fits every case; this table gives guidelines to lock down in an **API contract** aligned with your threat model:

| State | Common HTTP code | Server-side guarantee |
| --- | --- | --- |
| Unauthenticated or invalid credentials | **401 Unauthorized** | No resource disclosed; HTTP auth requires matching `WWW-Authenticate` |
| Valid auth but insufficient permission for action | **403 Forbidden** | No execution; no sensitive ACL/role details returned |
| Resource does not exist or existence must be hidden | **404 Not Found** | Response must not distinguish non-existent IDs from unauthorized IDs |
| Invalid payload where safe error disclosure applies | **400 Bad Request**, sometimes **422** per contract | Do not reveal details of unauthorized objects |
| Actor authorized yet business state no longer valid | **409 Conflict** or **412 Precondition Failed** | Do not report committed; avoid leaking state if caller may not know it |
| Required policy/attributes cannot be loaded | **503 Service Unavailable** or safe error | Never reuse an unverified stale `Permit` |
| Request rate exceeded | **429 Too Many Requests** | Rate limiting does not replace authorization |

PDP values `NotApplicable` and `Indeterminate` must never be treated as `Permit`. They may map to different operational errors, yet **never grant access** at the PEP.

### 401 Is Not 403

**Authentication** answers "who is calling?". **Authorization** answers "what may they do on which object?". A validly signed JWT establishes only the principal; it does not grant access to read every document. For Bearer APIs, a `401` response may include:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="documents"
Cache-Control: no-store
Content-Type: application/json

{"error":{"code":"UNAUTHENTICATED","message":"Authentication required."}}
```

Challenge details must match the active scheme and protocol. Never put access tokens, secrets, signing configs, or key lists in error bodies.

### 403 vs. 404 When a Resource Exists Without Caller Permission

Example:

```text
GET /documents/doc_17   → exists in tenant A, caller in tenant B
GET /documents/doc_99   → does not exist
```

If `doc_17`'s very existence is private, return **404 with the same neutral body** in both cases. If the caller already has permission to know the resource exists yet cannot perform the action, **403** is usually clearer for the client.

Switching `403` to `404` alone is not enough to stop **enumeration**: body size, headers, cache behavior, `ETag`, response timing, and client-visible logs can still leak differences. Rate-limit ID probing, evaluate your threat model, and test consistently.

## 4. Returning Success Responses: Choose Status Based on Outcome

A `Permit` only authorizes the system to **proceed** with business logic; success responses must reflect the **real outcome**:

| Action type | Common response | Conditions and bounds |
| --- | --- | --- |
| Read one resource | **200 OK** + permitted DTO | Verify permissions on real resource before returning |
| Resource creation committed | **201 Created** | Return `Location` and resource details only if caller may know them |
| Async task accepted | **202 Accepted** | Confirms request accepted/persisted per contract; does not mean job finished |
| Update succeeded, with body | **200 OK** | Body reflects post-update state caller is allowed to read |
| Update/delete succeeded, no body | **204 No Content** | No response body; verify version and commit before returning |
| Partial data via HTTP Range | **206 Partial Content** | Authorize entire object or requested range before sending bytes |
| Conditional GET with matching ETag | **304 Not Modified** | Must still check authz and right to disclose validator/metadata; never bypass via 304 |

These are **contract patterns**, not universal rules for every API. In particular, `202` does not prove permissions will still hold when the job later runs. If execution-time checks are required, the worker must re-evaluate using trusted sources.

### 201 and `Location` Can Also Leak Information

After `POST /documents`, a `201 Created` response might carry:

```http
HTTP/1.1 201 Created
Location: /documents/doc_new_21
Cache-Control: no-store
Content-Type: application/json

{"data":{"id":"doc_new_21","title":"Team Plan"}}
```

Issue `Location` only after the real resource is created and the caller is authorized to receive that identifier. Never embed secret tokens or IDs of another tenant's resources in the URL. If an actor may **create but not read** the newly created resource, do not return detailed contents in the body by default.

### 204, 304, and Response Bodies

`204 No Content` has no body. `304 Not Modified` likewise carries no representation body; yet when permissions have changed, the API **must not** return 304 merely because an old ETag matches. Check access conditions first, then evaluate conditional requests within the scope of resources the caller may see.

When `If-Match` or optimistic locking fails on a write, `412 Precondition Failed` can be more accurate than `409` depending on protocol semantics. Never send `204` before transaction commit; rollbacks must return appropriate errors/state transitions.

## 5. Viewing a Resource Does Not Mean Viewing Every Field

Object-level and field/attribute-level permissions can coexist:

```json
{
  "id": "doc_17",
  "tenantId": "org_a",
  "title": "Internal Report",
  "body": "Private content",
  "ownerEmail": "owner@example.com",
  "securityLabels": ["restricted"],
  "shares": ["usr_a", "usr_b"],
  "internalReviewNotes": "Do not publish"
}
```

An actor with `document:read-summary` may receive only `id` and `title`; an actor with `document:read-content` may view `body`. Visibility of `shares` or `securityLabels` should be governed separately when sensitive.

### Rules for Data Projection (Response Projection)

1. **Use allowlisted DTOs/serializers** per response type; never send raw ORM entities or database objects directly.
2. **Evaluate field-level policies** when fields have different protection levels; never hide fields only in the UI.
3. **Minimize data at the query source** where possible: select only needed columns/edges rather than loading everything and accidentally serializing it.
4. **Do not leak relationships** via `ownerEmail`, `shares`, `groupMembers`, or `tenantConfig` merely because title access was granted.
5. **Protect response metadata**: total counts, pagination, sort order, stats, facets, validation errors, and headers can all expose dataset details.

TypeScript example:

```ts
type Document = {
  id: string;
  title: string;
  body: string;
  ownerEmail: string;
  tenantId: string;
  shares: string[];
};

type SummaryDto = Readonly<{ id: string; title: string }>;
type ContentDto = Readonly<{ id: string; title: string; body: string }>;

function toSummaryDto(doc: Document): SummaryDto {
  return { id: doc.id, title: doc.title };
}

function toContentDto(doc: Document): ContentDto {
  return { id: doc.id, title: doc.title, body: doc.body };
}

// DO NOT use: return reply.send(doc);
// Must check permission to read "summary" or "content" before calling the right DTO.
```

This snippet **only illustrates building the response**, not proving permission to read the fields. The PEP/PDP must distinguish `document:read-summary` from `document:read-content` (or an equivalent `redact` obligation) before applying projection.

### Lists, Search, and Pagination

For `GET /documents`, filter **the set of resources the actor may know about** before computing `total`, facets, page counts, search suggestions, or exports. If a query returns 1,000 rows across all tenants and strips unauthorized items from `items[]` while still returning `total: 1000`, callers can infer out-of-scope information.

Collection-level and item-level checks must align: `document:list` does not automatically authorize reading every document's contents. When queries support pagination, sorting, or aggregation, ensure those operators run over the access-scoped dataset or have equivalent safeguards.

## 6. Headers and Caching Are Part of the Authorization Boundary

Getting the response body right is not enough. HTTP headers and proxies/CDNs are also data-egress surfaces:

| Component | Risk | Approach |
| --- | --- | --- |
| `Cache-Control` | Proxy caches private representation and serves it to another user | For sensitive data, `no-store`; for private caches, design `private` and scoped keys |
| `ETag` / `Last-Modified` | Probing resource/version or using `304` to bypass authz | Issue and evaluate validators only after verifying corresponding permissions |
| `Location` | Leaking IDs or paths of unauthorized resources/tenants | Use only for resources created/known under policy |
| `Content-Disposition` | Download filenames may carry sensitive metadata or control chars | Sanitize filenames; watch disclosure level and standard encoding |
| `Vary` | Cache key fails to distinguish responses by principal/context | Configure caches by identity, tenant, authz context; `Vary` alone does not replace authz |
| `Access-Control-Allow-Origin` | Browser lets other origins read response via CORS | Allow only appropriate origins; CORS is **not** server-side authorization |
| `Set-Cookie` | Session exposed or used insecurely | Use `Secure`, `HttpOnly`, `SameSite` properly and limit scope |
| Security headers | HTML/files embedded or sniffed unexpectedly | Apply `Content-Type`, `X-Content-Type-Options: nosniff`, CSP where appropriate |

A response for an internal document might set:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json
X-Content-Type-Options: nosniff

{"data":{"id":"doc_17","title":"Team Document"}}
```

This is an illustrative configuration. `no-store` does not erase already downloaded copies, prevent screenshots, or remove the need to control every application cache layer. When using CDNs or shared response caches, watch out for URLs with resource IDs, bearer links, and differing permissions across tenants.

### CORS, CSRF, and Client-Side Routing

**CORS** governs when a browser allows cross-origin scripts to read responses; it **does not verify** whether the user holds `document:read`. Requests from scripts or HTTP clients can still hit the API. With cookie-based authentication, write actions need **CSRF** defenses; a proper CORS header does not make a mutating endpoint safe if CSRF or authorization checks are missing.

## 7. Streaming, File Downloads, HTTP Range, and Presigned URLs

Streaming is prone to ordering bugs: the server might flush headers and initial bytes before receiving the PDP decision.

### Safe Sequence for File Downloads

```text
1. Authenticate actor; verify real ID, tenant, and resource state
2. Verify document:download / file:read permission on the object
3. Check obligations (redaction, watermarking, download limits...) if required by policy
4. Validate permitted metadata, range, content type, and response form
5. Only then open the stream and send data bytes
6. Track outcome/cancellation per audit policy
```

For `Range` and `206 Partial Content`, permission checks **cannot be skipped** when a client requests a small slice. If the API allows previewing without full download, policies must bind preview actions/scopes separately from download endpoints. `HEAD` or `If-None-Match` can also leak resource size or existence; apply matching permission rules.

A **presigned URL** to object storage acts as a capability valid for its URL scope, TTL, and issuing conditions. Generate URLs only after checking `download`; enforce short lifetimes, tight resource scopes, and appropriate revocation policies. An already issued URL may remain usable until expiration if storage lacks instant revocation.

### Permissions Changing Mid-Stream

There is no single answer for permissions revoked mid-download. Define system requirements: check at start, check per chunk, or issue short-lived capabilities, matching sensitivity and revocation SLAs. **Sent bytes cannot be recalled**, so ultra-sensitive resources require dedicated streaming and export designs.

## 8. Write Responses Must Reflect Commit

A common bug:

```ts
// WRONG: client receives success before DB finishes.
database.updateInvoice(id, changes); // Unawaited promise
return reply.status(200).send({ status: "APPROVED" });
```

Even after `Permit`, a transaction can fail due to version, state, tenant limits, or concurrent permission changes (**TOCTOU** — time of check to time of use).

Safe order:

```text
Authenticate
  -> Load resource + policy context
  -> Authorization check
  -> Recheck/guard in transaction if state can change
  -> Commit business change and required outbox/audit evidence
  -> Build response using committed result
  -> Send success
```

If commit fails, respond according to the cause—usually `409`/`412` or a sanitized infrastructure error—**never** report `200`. When writing events via transactional outbox, distinguish **outbox commit** from downstream consumer delivery.

### Idempotency and Retries

When a client retries a `POST` after a timeout, the business operation may have committed even though the response was lost. For consequential actions like payments or permission grants, use **idempotency keys** and state re-checks. **Never** replay an old success response for a different principal or when permissions changed merely because the idempotency key matches; bind keys to actor, action, scope, payload, and expiry, and re-authenticate/authorize when retrieving results.

## 9. Returning 202 for Background Tasks: Accepted Does Not Mean Executed

An API `POST /reports/exports` may take a long time, so it returns `202 Accepted`:

```http
HTTP/1.1 202 Accepted
Cache-Control: no-store
Content-Type: application/json

{"data":{"jobId":"job_729","status":"queued"}}
```

To keep it safe:

1. **Before enqueuing:** authenticate actor, check permission to request the export and data scope, and validate client input.
2. **Inside the job:** apply policy appropriate for **execution time**, or use explicitly designed scoped/time-bounded delegation/capabilities. Never treat an earlier `202` as permanent permission.
3. **When polling status:** `GET /jobs/job_729` must check whether the caller may view the job, tenant scope, and related metadata.
4. **When downloading output:** `GET /jobs/job_729/download` must check read permission on the output, never relying solely on knowing the job ID.
5. **When permissions are revoked:** have a strategy to cancel jobs, re-evaluate, or limit results aligned with security requirements.

If the task fails, never mark the job `completed` merely because the queue accepted the message. Viewing status, requesting export, and downloading output are **three potentially distinct actions**.

## 10. TypeScript Example: Response Handler Returning Only Authorized Data

Example `GET /documents/:documentId` API with hypothetical policy:

- Actor must authenticate via valid session/token; document's `tenantId` is loaded by the server.
- PDP checks `document:read-summary` by active role, ACL, owner, or membership, plus policy version/context.
- On `Permit`, handler returns only `id` and `title`, not the full record.
- On `Deny`/`NotApplicable`, the private endpoint returns the same `404` response as a non-existent ID.
- On `Indeterminate` or PIP/PDP failure, return a safe error without relying on an unverified cached `Permit`.

### Data Types and Response Helpers

```ts
type Effect = "Permit" | "Deny" | "NotApplicable" | "Indeterminate";
type Decision =
  | { effect: "Permit"; policyVersion: string }
  | { effect: "Deny"; reasonCode: string; policyVersion: string }
  | { effect: "NotApplicable"; policyVersion: string }
  | { effect: "Indeterminate"; reasonCode: string; policyVersion?: string };

type DocumentRecord = {
  id: string;
  tenantId: string;
  title: string;
  body: string; // excluded from read-summary permission
  ownerEmail: string; // excluded from read-summary permission
  authzVersion: number;
};

type HttpReply = {
  header(name: string, value: string): void;
  status(code: number): { send(body?: unknown): unknown };
};

type ErrorCode =
  | "UNAUTHENTICATED"
  | "NOT_FOUND"
  | "AUTHORIZATION_UNAVAILABLE";

function errorReply(
  reply: HttpReply,
  status: number,
  code: ErrorCode,
  requestId: string
) {
  reply.header("Cache-Control", "no-store");
  reply.header("X-Content-Type-Options", "nosniff");
  return reply.status(status).send({
    error: { code, requestId },
  });
}

function summaryDto(d: DocumentRecord) {
  return { id: d.id, title: d.title } as const;
}
```

### Endpoint Combining Authorization and Response

```ts
// Server pseudocode; integration helpers and Request types defined by app.
async function getDocumentSummary(request: Request, reply: HttpReply) {
  const requestId = createServerRequestId();
  const principal = await authenticateAndVerifySession(request);

  if (!principal) {
    // For Bearer auth, implement WWW-Authenticate matching the scheme.
    return errorReply(reply, 401, "UNAUTHENTICATED", requestId);
  }

  const documentId = parseDocumentId(request.params.documentId);
  if (!documentId) {
    return errorReply(reply, 404, "NOT_FOUND", requestId);
  }

  let document: DocumentRecord | null;
  try {
    document = await documents.loadFromTrustedStore(documentId);
  } catch {
    await auditInternalFailure(requestId, "RESOURCE_LOAD");
    return errorReply(reply, 503, "AUTHORIZATION_UNAVAILABLE", requestId);
  }

  if (!document) {
    return errorReply(reply, 404, "NOT_FOUND", requestId);
  }

  let decision: Decision;
  try {
    decision = await pdp.evaluate({
      subjectId: principal.id,
      action: "document:read-summary",
      resourceId: document.id,
      resourceTenantId: document.tenantId,
      resourceAuthzVersion: document.authzVersion,
      context: getServerVerifiedContext(request),
    });
  } catch {
    decision = { effect: "Indeterminate", reasonCode: "PDP_UNAVAILABLE" };
  }

  await auditAuthorization({
    requestId,
    actorId: principal.id,
    action: "document:read-summary",
    resourceId: document.id,
    effect: decision.effect,
  });

  if (decision.effect === "Indeterminate") {
    return errorReply(reply, 503, "AUTHORIZATION_UNAVAILABLE", requestId);
  }
  if (decision.effect !== "Permit") {
    // Do not reveal resource existence when actor lacks read permission.
    return errorReply(reply, 404, "NOT_FOUND", requestId);
  }

  reply.header("Cache-Control", "no-store");
  reply.header("X-Content-Type-Options", "nosniff");
  return reply.status(200).send({
    data: summaryDto(document),
    requestId,
  });
}
```

This is **architectural pseudocode**, not a runnable standalone endpoint: `Request`, data stores, `pdp`, audit, session checks, context, middleware, and HTTP framework are undefined here. In production, audit writes may use queues/outboxes with error handling per durability requirements; this snippet does not itself guarantee decision and data come from the same consistent snapshot.

### Security Properties of This Example

- Never uses `tenantId`, `isAdmin`, or `role` from the request body as permission proof.
- Separates **authentication** from **authorization evaluation** on the real document.
- Only `Permit` reaches the `200` branch; every other outcome withholds private data.
- Uses an allowlisted DTO, preventing accidental leaks of `body` or `ownerEmail`.
- Uses identical `404` responses for missing IDs and `Deny` under this concealment policy.
- Disables shared response caching for internal documents.

**Limitations:** `503` on PDP failure vs. `404` on missing resources can still create observable differences under failure scenarios; if the threat model requires stricter concealment, design uniform query ordering and error handling. Audit logs must never be readable by unauthorized callers. When policies attach **obligations** such as watermarking, masking, or consent conditions, the PEP must fulfill them **before** sending the response rather than returning raw data upon `Permit`.

## 11. GraphQL, gRPC, WebSockets, and Other Protocols

Do not look solely at transport-layer HTTP status codes while ignoring application semantics:

| Protocol | How outcome is represented | Authorization constraint |
| --- | --- | --- |
| REST/HTTP | `200/201/202/204/401/403/404/503` per contract | Check action and projection; no unauthorized side effects |
| **GraphQL** | May return HTTP `200` with `data` and `errors` | Nested resolvers/fields must not leak unauthorized data; mutations check before side effects |
| **gRPC** | `OK`, `UNAUTHENTICATED`, `PERMISSION_DENIED`, `NOT_FOUND`, `UNAVAILABLE` | Keep policy details and PII out of status details or metadata |
| **WebSocket / SSE** | Handshake, subscription, continuous messages | Check permissions on subscribe and per re-evaluation/revocation strategy during session |
| **Async worker** | Job status, event, or task output | Permissions at enqueue and/or execution per policy; output-read permission independent |

In GraphQL, `data` may contain permitted parts alongside `errors` for blocked fields if the schema/policy supports safe partial results. Never let resolver errors leak resource names or internal permissions. In WebSockets, a successful handshake does not grant access to all channels; subscribing is an action requiring tenant/resource authorization, and permissions may change while the connection remains open.

## 12. Logging, Auditing, and Observing Responses

Responses should be clear enough for clients to handle, while **sensitive reasons** belong in server-side audits:

| Storage/display location | Should include | Should NOT include |
| --- | --- | --- |
| **Public response** | Stable error code, neutral message, `requestId` | Missing role lists, ACLs, owner, secret tenants, raw exceptions |
| **Audit event** | Actor, action, safely loggable resource/tenant, effect, outcome, policy version | Access tokens, cookies, secrets, full document contents |
| **Metrics** | 2xx/4xx/5xx rates by route/action, latency, denied/indeterminate | Personal identifiers or high-cardinality resource IDs as metric labels |
| **Internal traces** | Correlation ID, processing steps, error origin, commit/outbox state | Sensitive payloads or session credentials |

Never equate `PDP Permit` with `PEP executed` or `DB committed`. Proper authorization logs distinguish **decision** from **outcome** where needed, enabling investigations when an API returned success yet the transaction didn't commit, or the response failed to reach the client after commit.

`requestId` must be generated/verified by server infrastructure. Never use arbitrary client strings to inject log entries or infer tenant/policy. For denied responses, clients must never use `requestId` to read someone else's audit records directly.

## 13. Common Mistakes When Returning Responses

| Mistake | Scenario | Consequence |
| --- | --- | --- |
| **Returning raw ORM entities** | Summary API sends `body`, `shares`, and `ownerEmail` too | Broken Object Property Level Authorization / field leak |
| **Counting before filtering lists** | `items[]` authorized yet `total` counts all tenants | Information disclosure via metadata |
| **Authorizing after streaming** | First bytes flushed before PDP returns `Deny` | Data already leaked, cannot be recalled |
| **Conditional GET bypass** | Returning `304` from ETag without checking ACL | Existence/version leak; serving cached data past revocation |
| **Shared CDN cache by URL** | Actor A views document, actor B gets cached copy | Cross-user/cross-tenant leak |
| **201 before commit** | `Location` points to non-existent resource | Client gets wrong state, may leak ID |
| **202 without job protection** | Export authorized at creation, output download unauthenticated | Exported file or task exposure |
| **200 on failed business logic** | Transaction rolled back yet reply says `APPROVED` | Wrong state and corrupted audit |
| **Turning PDP errors into success** | `catch(() => true)` or fallback to stale `Permit` | Fail-open and privilege escalation |
| **Leaking failure specifics** | Response names exact missing role, tenant, or ACL list | Enumeration and security-model exposure |
| **Treating CORS as authorization** | Skipping permission checks because only one origin is allowed | Callers can send requests outside browsers |
| **Inconsistent responses across endpoints** | `GET` protected while `download`/`export` skipped | BOLA/IDOR or action-level bypass |

## 14. Response Testing Matrix in the Request Lifecycle

Tests must inspect **status, body, headers, side effects, caches, transaction outcomes, and audits**:

| Case | Expectation |
| --- | --- |
| No valid session/token | No private data sent; `401`/proper challenge |
| `viewer` actor reads permitted summary | `200`, summary DTO only, no `body`/ACL/ownerEmail |
| Actor with `read-summary` requests `read-content` | Content withheld; action checked independently |
| Tenant A actor accesses tenant B document | No cross-tenant data or metadata returned |
| Non-existent ID vs. unauthorized ID | Concealed responses match in code/body/headers per policy |
| PDP returns `Deny` or `NotApplicable` | No unauthorized side effects or representations |
| PIP/PDP timeout or `Indeterminate` | No access granted; safe error response, no stack trace |
| Resource-creation API commits | `201` and `Location` only if permitted, no excess body fields |
| Update API rolls back / hits version conflict | Never reports false `200`/`204` success |
| Successful `DELETE` returns `204` | Empty body and no unauthorized metadata leaked |
| `If-None-Match` matches ETag after ACL revoked | Never returns `304` to bypass authorization |
| `HEAD` / `Range` / `206` | Does not leak unauthorized size, validators, or bytes |
| Batch has only some permitted resources | Never leaks items or aggregates of blocked resources |
| Proxy/CDN/cache responses | Never serves another principal's/tenant's representation |
| `202` enqueues export, then actor's role is revoked | Job, status, and download obey defined revocation policy |
| File download via presigned URL | URL generated only when authorized; TTL and scope tested |
| Open WebSocket loses subscribe permission | Messages stop flowing in line with revocation contract |
| Nested GraphQL resolver receives `Deny` | Field data withheld, even in partial results |
| Client passes spoofed `role=admin` or `tenantId` | Ignored for decision and data projection |
| Audit endpoint or `requestId` probed cross-tenant | Public responses never leak internal traces |

### Scenario Exercises

**Scenario A.** `GET /documents` includes only permitted documents in `items[]`, yet returns `total=7000` computed before tenant filtering. Is this safe?

**Answer:** No, if out-of-scope record counts are sensitive. Aggregates, pagination, and facets must reflect only the dataset the caller may know about or follow an explicit disclosure policy.

**Scenario B.** Alice is permitted to read a document and sends `If-None-Match`. Later Alice's access is revoked, yet the API still returns cached `304 Not Modified`. Where is the bug?

**Answer:** Conditional response handling skipped or used stale authorization state. Evaluate effective permissions before issuing validators or `304`.

**Scenario C.** An invoice-approval API received `Permit` yet the DB rolled back; the handler returns `200 APPROVED` because "permission was valid." Why is this wrong?

**Answer:** `Permit` only authorizes execution, it does not guarantee success. Responses must reflect the committed outcome, and audits must separate decision from outcome.

**Scenario D.** An API returns `202` for an export, and the user's permissions are revoked soon after. The worker still exports all data and issues an unexpiring public download URL. What are the issues?

**Answer:** Job creation permission is not permanent permission. Enforce execution-time and result-reading policies, narrowly scoped expiring URLs, and revocation handling.

**Scenario E.** Is an HTTP `403` whose body lists the owner name, ACL, and missing roles considered a safe response?

**Answer:** No. The status code is right, yet the error payload still leaks security information. Return minimal public errors and keep internal causes in controlled audits.

## 15. Implementation Checklist and Conclusion

- [ ] Responses are built only after authentication and permission evaluation on the **real resource**?
- [ ] HTTP codes and bodies accurately reflect **decision** and **business outcome**?
- [ ] Every DTO/serializer includes only fields the caller may view, including nested objects?
- [ ] Search/list/pagination/aggregates expose only the authorized dataset?
- [ ] Headers, ETags, `Location`, `Content-Disposition`, and caches create no leakage channels?
- [ ] `HEAD`, `304`, `Range`, `206`, and streams check permissions before sending data/metadata?
- [ ] Write actions return success only after valid commit/guards; rollbacks are never reported as success?
- [ ] `202` jobs, background workers, and result downloads have independent policies, including revocation?
- [ ] CORS, UI hiding, client roles, or stale caches never replace a server-side PEP?
- [ ] Logs/audits suffice for investigation without sending secrets, roles, tenants, or stack traces to clients?
- [ ] Negative tests cover BOLA/IDOR, privilege escalation, cross-tenant leaks, caching, and dependency errors?

**Returning a response is the final data-egress checkpoint of the request lifecycle.** A secure system sends only what the caller is authorized to know, at the permitted time and state, under accurate protocol semantics. The `Permit` decision, execution outcome, and client-facing representation are **three layers that must each be controlled independently**.

By combining server-side enforcement, RBAC/ABAC, object- and tenant-level permissions, field projection, transactional integrity, safe caching/streaming, and auditing, the response stage preserves security boundaries from request ingress down to the very last byte sent out.
