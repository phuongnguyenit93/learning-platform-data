# Safe Responses on Deny — Refusing Access Without Leaking Information

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, authorization answers whether a **subject** may perform an **action** on a **resource** within the current **context**. When the outcome is negative, the system must not only *block the operation*—it must also return a **safe response**: semantically accurate, disclosing no protected data or enforcement internals, producing no business side effects, and carrying enough information for server-side operations and auditing.

This topic belongs to the **Fail-safe** chapter. The goal is not returning the same error code every time, but ensuring **every denied or indeterminate path ends in a non-privileged state**, while the client receives a consistent message sufficient to keep using the application.

## 1. What Does a Safe Response on Deny Mean?

Suppose Bob calls `GET /documents/doc_17` when only Alice is permitted to view the document. A safe response must satisfy basic conditions:

1. **Return no document contents** or metadata Bob is unauthorized to see.
2. **Execute no protected action**: for write APIs, do not update documents, grant ACLs, send data externally, or process payments.
3. **Expose no sensitive details through errors**, such as "Document doc_17 owned by Alice belongs to M&A, only admins can read it."
4. **Return status code, structure, and message per API contract** that clients can handle; never mask errors with `200 OK` and fake data.
5. **Write appropriate server-side audits** identifying actor, action, resource, policy, and internal cause without exposing all of that externally.

Core point:

> **Safe deny = no action executed + no unauthorized information disclosed + consistent response + auditable.**

A `403` response containing document content inside JSON is still a vulnerability; conversely, an API returning `404` to hide an object while still sending a share email or writing to the DB is equally unsafe.

## 2. Distinguishing Authentication, Authorization, and Dependency Errors

The system must distinguish scenarios because appropriate handling can differ:

| Scenario | Example | Business outcome |
| --- | --- | --- |
| **Unauthenticated** | No valid session/token | Cannot build a trusted principal to check permissions |
| **Authenticated but insufficient permission** | `viewer` calls `document:share` | Authorization decision `Deny` |
| **No applicable allow rule** | Action not yet permitted by policy | Not `Permit` (may be `NotApplicable` at PDP) |
| **Unable to decide with certainty** | PIP times out loading ACL/tenant, policy evaluation error | `Indeterminate` or infrastructure error; not `Permit` |
| **Resource does not exist** | Document ID matches no record | No resource on which to run the action |
| **Invalid business state** | Invoice already approved when re-approval requested | Operation disallowed by business preconditions |

**Authentication** identifies the calling principal. **Authorization** determines whether that principal may act on the specific object. A validly verified JWT does not by itself grant read access to every document of that type.

### From PDP Outcomes to PEP Behavior

| PDP result | Meaning | PEP behavior |
| --- | --- | --- |
| `Permit` | Policy permits under valid data | May execute after satisfying mandatory obligations and needed consistency checks |
| `Deny` | Policy forbids | **Do not execute**, return appropriate denial response |
| `NotApplicable` | No matching policy/rule per engine semantics | **Do not execute** when system uses deny-by-default |
| `Indeterminate` | Cannot evaluate with certainty | **Do not execute**; handle error safely, may return infrastructure dependency error |

**Fail closed** governs execution rights, not forcing `403` everywhere. When unauthenticated, `401` usually fits; when the policy engine fails, `503` may reflect service health more accurately. Yet no case may ever turn an error into `Permit`.

## 3. Choosing Safe and Consistent HTTP Status Codes

| HTTP | When to use | Notes |
| --- | --- | --- |
| **401 Unauthorized** | Request requires auth without valid credentials | Despite the name "Unauthorized," usually relates to **authentication**; Bearer schemes need suitable challenge |
| **403 Forbidden** | Actor identified yet lacks permission for action | Use when disclosing endpoint or object existence does not violate policy |
| **404 Not Found** | Resource absent **or** existence of unauthorized object must be hidden | Must be applied consistently across cases sharing the same security policy |
| **400 Bad Request** | Malformed payload/schema when safe to distinguish | Never use validation details to leak resource metadata caller cannot view |
| **409 Conflict** | Violates disclosable business state precondition | Never leak state of out-of-scope resources; prefer checking permission first |
| **429 Too Many Requests** | Rate limiting | Anti-abuse control, **does not** replace authorization checks |
| **503 Service Unavailable** | Dependency needed for permission decision is down, cannot authorize safely | Never reuse stale `Permit` to "keep service up"; consider info leakage via response differences |

Exact status codes depend on protocol, security policy, and API contract. For example, admin API `POST /tenants/A/members` can return `403` when an authenticated user lacks rights to add members. Conversely, `GET /documents/{id}` may return `404` for both non-existent documents and documents in another tenant, limiting ID enumeration.

**Avoid returning `200 OK` with `{ "success": false }` for HTTP denials** when API design relies on HTTP status semantics: clients, gateways, caches, and observability tools may misread the request as succeeding.

### Note on `401` and `WWW-Authenticate`

For endpoints using standard HTTP authentication schemes, a `401` response should include a matching `WWW-Authenticate` challenge. For instance, a Bearer-token API might return:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="documents"
Cache-Control: no-store
Content-Type: application/json

{"error":{"code":"UNAUTHENTICATED","message":"Authentication required to continue."}}
```

Challenges and error details must follow the protocol in use; never expose token contents, signature validation rules, key lists, or sensitive account states in responses.

## 4. Preventing Resource, Tenant, and User Enumeration

### 4.1. Do Not Disclose Whether an Object Exists When Caller May Not Know

Consider two requests:

```text
GET /documents/doc_private_23   → real document, caller lacks permission
GET /documents/doc_unknown_98   → ID does not exist in system
```

If the first returns `403` saying "This document belongs to Beta org" while the second returns `404`, outsiders can tell which IDs exist. One option **for private object read endpoints** is returning the exact same minimal status and message:

```http
HTTP/1.1 404 Not Found
Cache-Control: no-store
Content-Type: application/json

{"error":{"code":"NOT_FOUND","message":"Requested resource not found."}}
```

This is a design choice, not a mandate that every API return `404`. For admin pages where callers already know the tenant or object exists, `403` can be clearer and more fitting.

**Merely swapping 403 for 404 does not eliminate enumeration.** Responses may still differ in size, headers, `ETag`, caching, relationship query errors, or latency. Constant-time guarantees across every request are rarely required, yet you should **minimize exploitable differences**, apply rate limits, restrict client-visible log details, and test existing vs. non-existing variants.

### 4.2. Preventing Membership and Permission Enumeration

Replies like the following often disclose far too much:

```json
{
  "error": "FORBIDDEN",
  "ownerEmail": "alice@example.com",
  "tenant": "org_secret",
  "requiredRoles": ["tenant_admin", "security_officer"],
  "currentRoles": ["viewer"]
}
```

Callers can use this information to map tenants, privilege groups, and data owners. Clients normally only need to know **the operation could not be completed**. Details like "missing permission," "active roles," or "document ACL members" belong in access-controlled security/audit logs, not default responses.

Endpoints for `recipient search`, user invitations, credential resets, or membership checks also need consistent messaging and rate limits to prevent inferring whether an email exists in the system or belongs to a given tenant.

## 5. Designing Public Error Contracts and Internal Reason Codes

An API can maintain two layers of information:

1. **Public error contract:** HTTP status, stable client error code, neutral message, support request ID.
2. **Internal authorization record:** actor, action, resource, tenant, `Deny`/`Indeterminate` decision, rule/policy version, internal cause, and failure source when safe to log.

Example public response:

```json
{
  "error": {
    "code": "ACCESS_DENIED",
    "message": "You do not have permission to perform this operation.",
    "requestId": "req_f28d6b"
  }
}
```

Example **server-only** audit event:

```json
{
  "requestId": "req_f28d6b",
  "actorId": "usr_42",
  "action": "document:share",
  "resourceId": "doc_17",
  "tenantId": "org_a",
  "decision": "Deny",
  "reasonCode": "ACTOR_MISSING_SHARE_PERMISSION",
  "policyVersion": "share-policy-4",
  "timestamp": "2026-11-28T10:00:00Z"
}
```

This is illustrative data, not real IDs or events. In multi-tenant apps, even internal audit data needs scoped read access; never automatically let every support agent view sensitive audit trails.

**Never log** access tokens, session cookies, bearer share links, passwords, full documents, entire sensitive payloads, or unnecessary personal data. `requestId` should be generated or validated by server infrastructure; never trust an unbounded caller-supplied string that could inject log payloads or forge request correlations.

## 6. Ensuring Denial Occurs Before Any Side Effects

An API is truly safe only when execution ordering is right:

```mermaid
flowchart TD
    A[API receives request] --> B[Authenticate principal]
    B -->|Unauthenticated| U[401 and stop]
    B --> C[Validate input, load trusted resource]
    C --> D[PDP evaluates subject-action-resource-context]
    D -->|Deny or NotApplicable| E[Do not execute and respond safely]
    D -->|Indeterminate| F[Do not execute, return safe error]
    D -->|Permit| G[Verify obligations and consistency]
    G -->|Unmet| E
    G -->|Met| H[Execute business logic via transaction/guard]
    H --> I[Audit and return success]
    E --> J[Appropriate denial audit]
    F --> J
```

For `POST /documents/doc_17/shares`, **never** create ACLs, send invitations, schedule jobs, or emit business events before checking `document:share`. For `invoice:approve`, never update invoice status before verifying approver, limits, and tenant. A denial audit log is an intentional **security-support effect**, not the denied business mutation.

### TOCTOU and Concurrent Operations

Permissions can be revoked between policy returning `Permit` and transaction commit (*time-of-check to time-of-use*). For sensitive writes, read state and verify conditions consistently within a transaction, using locks or conditional/versioned updates per design. If a guard detects state has changed, **never write the remainder** and return a safe response.

If side effects have already been sent to external systems before checking permissions, returning an error later cannot guarantee rollback. Design appropriate transactions/outboxes and order the flow so **authorization precedes side effects**.

### Streaming, Exports, and Batches

- **Streaming / download:** verify permissions before sending headers and **before the first data byte**. If authz fails mid-stream, data may already have leaked despite closing the connection.
- **Report exports:** never query across the whole tenant or email files before checking whether the actor has `export`.
- **Batches:** define policy upfront: reject the entire batch or process item-by-item only if allowed by product rules with protections against leaking denied items. Never return IDs/statuses of all denied items by default.
- **Response caches/CDNs:** never serve private content from a shared cache just because a prior request was allowed; one principal's denial must not revoke another's access. For sensitive responses, consider `Cache-Control: no-store` and matching proxy config.

## 7. TypeScript Example: PEP Proceeds Only on Permit

Suppose `GET /documents/:documentId` requires:

- An authenticated principal from a server-verified session/token.
- Document's real `tenantId` loaded from datastore, not client-supplied tenant.
- PDP evaluating `document:read` on the exact object using active roles/memberships and ACLs.
- When the document is missing or the caller cannot know it exists, API returns the same `404`. When the system cannot evaluate due to dependency failure, never read using stale permissions.

This is an **illustrative policy**, not a drop-in production template. Integration functions below are application-defined.

```ts
type AuthzDecision =
  | { effect: "Permit"; policyVersion: string }
  | { effect: "Deny"; reason: string; policyVersion: string }
  | { effect: "NotApplicable"; policyVersion: string }
  | { effect: "Indeterminate"; reason: string; policyVersion?: string };

type PublicCode =
  | "UNAUTHENTICATED"
  | "NOT_FOUND"
  | "ACCESS_DENIED"
  | "AUTHORIZATION_UNAVAILABLE";

// Omit implementation details of the HTTP framework.
function safeFailure(
  reply: {
    header: (name: string, value: string) => void;
    status: (statusCode: number) => { send: (body: unknown) => unknown };
  },
  statusCode: number,
  publicCode: PublicCode,
  requestId: string
) {
  const messages: Record<PublicCode, string> = {
    UNAUTHENTICATED: "Authentication required to continue.",
    NOT_FOUND: "Requested resource not found.",
    ACCESS_DENIED: "You do not have permission to perform this operation.",
    AUTHORIZATION_UNAVAILABLE: "Unable to process request right now.",
  };

  reply.header("Cache-Control", "no-store");
  return reply.status(statusCode).send({
    error: {
      code: publicCode,
      message: messages[publicCode],
      requestId,
    },
  });
}

async function getPrivateDocument(request: Request, reply: Reply) {
  const requestId = createTrustedRequestId();
  const principal = await authenticateRequest(request);
  if (!principal) {
    // For real Bearer schemes, add appropriate WWW-Authenticate.
    return safeFailure(reply, 401, "UNAUTHENTICATED", requestId);
  }

  const documentId = parseDocumentId(request.params.documentId);
  if (!documentId) {
    return safeFailure(reply, 404, "NOT_FOUND", requestId);
  }

  let document: Document | null;
  try {
    document = await documentRepository.loadById(documentId);
  } catch (error) {
    await recordInternalFailure({ requestId, stage: "document-load" });
    return safeFailure(reply, 503, "AUTHORIZATION_UNAVAILABLE", requestId);
  }

  if (!document) {
    return safeFailure(reply, 404, "NOT_FOUND", requestId);
  }

  let decision: AuthzDecision;
  try {
    decision = await policyDecisionPoint.evaluate({
      subjectId: principal.id,
      action: "document:read",
      resourceId: document.id,
      resourceTenantId: document.tenantId,
      requestContext: getTrustedContext(request),
    });
  } catch (error) {
    decision = { effect: "Indeterminate", reason: "PDP_UNAVAILABLE" };
  }

  await auditDecision({
    requestId,
    actorId: principal.id,
    action: "document:read",
    resourceId: document.id,
    effect: decision.effect,
  });

  if (decision.effect === "Indeterminate") {
    return safeFailure(reply, 503, "AUTHORIZATION_UNAVAILABLE", requestId);
  }
  if (decision.effect !== "Permit") {
    // Same response as missing ID on this private endpoint.
    return safeFailure(reply, 404, "NOT_FOUND", requestId);
  }

  return reply.status(200).send({
    document: projectAuthorizedDocument(document),
  });
}
```

`Request`, `Reply`, `Document`, `authenticateRequest`, `documentRepository`, `policyDecisionPoint`, `getTrustedContext`, `projectAuthorizedDocument`, and audit functions are **illustrative integration points**, not a standalone runnable TypeScript file. They require framework-appropriate authentication, queries, error schemas, and exception handling.

**Critical condition:** The example returns `503` when the PDP fails to evaluate, whereas missing resources return `404`. If your threat model requires **not even hinting at resource existence during dependency failures**, design a more uniform response and query order rather than assuming the snippet stops all side channels. Likewise, protect returned content after `Permit` against TOCTOU state changes.

### For Administrative APIs

When an authenticated actor calls `POST /tenants/{tenantId}/members` without `member:invite` on the target tenant, `403 ACCESS_DENIED` is usually appropriate if the caller already knows this admin endpoint exists. Never return missing roles or other users' memberships. If the target tenant must remain secret, choose an appropriate `404` policy applied consistently across the endpoint.

## 8. GraphQL, gRPC, and Protocols Not Using HTTP Status Directly

Not all APIs express authorization errors through standard HTTP status codes:

| Protocol | Common representation | Unchanged security requirement |
| --- | --- | --- |
| REST/HTTP | `401`, `403`, `404`, `503` with minimal body | No unauthorized data or side effects |
| GraphQL | `errors` with suitable `extensions.code`, sometimes HTTP `200` | `data`/partial results must not contain unauthorized fields |
| gRPC | `UNAUTHENTICATED`, `PERMISSION_DENIED`, `NOT_FOUND`, `UNAVAILABLE` | No sensitive metadata in status/details |
| Async job / message consumer | Rejected/failed status per contract, dead-letter when fitting | Never run denied side effects; preserve audit and bounded retries |

In GraphQL, `HTTP 200` can be valid transport when a response carries both `data` and `errors`; a rigid "every error must be HTTP 4xx" rule cannot be applied blindly. At the security layer, however, denied fields **must never appear in returned data**. Pay special attention to nested resolvers, aliases, and batched queries.

In gRPC, `PERMISSION_DENIED` differs from `UNAUTHENTICATED`, and `NOT_FOUND` can hide objects when appropriate. As with HTTP, never send stack traces or internal policy details in metadata or status details.

## 9. Communicating Denials to Users Without Leaking Information

API responses and UI messages can be phrased differently:

| UI context | Recommended message | Info to avoid |
| --- | --- | --- |
| Not signed in | "Please sign in to continue." | Identity/roles the system thinks the user has |
| Lacks permission on known feature | "You do not have permission to perform this action." | "Only `super_admin` can do this; you are `viewer`" if sensitive |
| Inaccessible private resource | "Resource not found or you cannot access it." | Owner, tenant, classification, or whether ID exists |
| Authorization system temporarily failing | "Unable to process request. Please try again later." | Which PIP failed, ACL table names, or stack traces |

Never encourage users to "try switching tenants" or "change document IDs" to hunt for access. If the product has a **Request access** flow, show it only when the user is allowed to know about and use it; never auto-display owner identities or emails that could disclose the resource.

## 10. Logging, Observability, and Anti-Abuse

The more minimal the public response, the more vital server-side diagnostics become. `Deny` or `Indeterminate` events can be logged/audited with privacy-reviewed fields:

- `requestId`, trusted subject/actor, normalized action, resource ID, and tenant when log policy allows.
- Decision effect and internal reason code, policy/version, timestamp, and failing PIP/PDP source info.
- Indicators of blocks due to missing membership, wrong action, or cross-tenant resource, when safe to record.
- Routing/instance info for investigating stale decision caches or inconsistencies.

Still, never turn logs into a sensitive data dump. Restrict audit readers, retention, encryption, and tamper resistance according to risk level.

Useful monitoring signals include: `401`/`403`/`404` rates on sensitive endpoints, `Indeterminate` rates, `PDP_timeout` counts, cross-tenant denied attempts, abnormally fast resource ID cycling, and repeated failures on sharing or admin endpoints. Those signals assist abuse and misconfiguration detection yet **never** replace enforcement.

## 11. Common Mistakes When Building Denial Responses

| Mistake | Example | Harm |
| --- | --- | --- |
| **Leaking internal cause** | "Missing `tenant_admin` role in tenant `org_secret`" | Exposes permission structure and tenant |
| **Leaking resources via status** | Existing ID → `403`, missing ID → `404` | Aids enumeration when caller shouldn't know existence |
| **Using 200 for HTTP authz errors** | `200` with `{"error":"denied"}` | Gateways/clients/caches may misinterpret as success |
| **Side effects before deny** | Creating grant before calling PDP | Error returned after permission already granted |
| **Returning partial data** | Streaming 10 KB before checking ACL | Content already leaked |
| **Leaks via headers/caches** | `ETag` or `Location` only present if doc exists | Allows inferring resources |
| **Using stale Permit on PDP error** | `catch { return true }` | Opens access without current grounds |
| **Sending stack traces** | Returning exception text / SQL query | Exposes architecture, table names, paths, or data |
| **Inconsistent responses across routes** | GET blocked yet export returns data | Secondary execution path bypasses policy |
| **Client inferring roles from errors** | UI raises privileges after reading error | Authorization shifted to client |

## 12. Safe Denial Response Test Matrix

Testing must cover both **business effects** and **information leaked via responses**:

| Scenario | Expected |
| --- | --- |
| Unauthenticated call to auth-required API | `401`/appropriate challenge; private resource not read |
| Authenticated user lacking `document:share` | No grant created, no invite sent; neutral error returned |
| Caller shouldn't know document A exists | Response confirms neither owner, tenant, nor status of doc A |
| Missing document ID vs. existing inaccessible ID | Status, body, and headers consistent per hiding policy |
| `viewer` calls admin endpoint directly | Does not run; returns `403` or defined hiding response |
| `tenant_admin` A requests resource B | No tenant B metadata leaked; business logic unexecuted |
| PDP returns `NotApplicable` | Never converts to Permit |
| PDP/PIP timeout or `Indeterminate` | Action not executed; safe error returned, no stack trace |
| Cache holds prior `Permit` after role revoked | Old permission unused past committed revocation lag |
| Stream or export API encounters deny | Zero unauthorized content bytes sent |
| Batch with permitted and denied resources | Follows batch policy; does not leak blocked items |
| Responses with `ETag`, `Location`, `Cache-Control`, or proxy cache | No ID/metadata leak channel via headers/caching |
| Server denial logs | Has suitable reason/trace codes; logs no tokens, secrets, or document contents |
| Two concurrent requests, permission revoked between check and write | Guard/transaction blocks no-longer-permitted side effect |
| Nested GraphQL resolver or alternate RPC on same resource | Does not bypass policy, returns no partial secrets |
| User cycles IDs rapidly | Reveals no enumeration results; appropriate rate limiting applied |
| Error responses across API versions | Consistent contract, leaks no new info after changes |

### Practicing Denial Error Verification

Set up a private document `doc_private` in tenant A and two principals: Alice with read permission, Bob without. Also create a non-existent `doc_missing`. Test:

1. Bob reads `doc_private` and `doc_missing`; compare status, body, headers, and any differences that could reveal existence.
2. Bob calls `document:share` with Alice's document ID; confirm **no** ACL record, invitation, job, or event was created.
3. Force a PIP timeout and verify the endpoint does not return `Permit` from an unsafe fallback path.
4. Using a valid account in tenant B, try the same ID; confirm no tenant A metadata is received.
5. Check audits contain `requestId` and appropriate internal reason code; response contains no rules, tokens, or table names.

Evaluate results against the **product's specific policy**; timing differences may need analysis and mitigation if within the threat model, without claiming the entire system is "constant time" by default.

### Self-Assessment Questions

**Q1.** Why can a `403` response still be unsafe?

**A:** Because body/headers might leak document, tenant, role, or rule details; or the API already ran side effects before returning 403. The right status code alone does not guarantee safety.

**Q2.** When Bob accesses Alice's private document, should you return `403` or `404`?

**A:** It depends on the existence-disclosure policy. If Bob is not allowed to know the document exists, a `404` uniform with missing documents fits. If existence is already disclosable, `403` can be clearer.

**Q3.** When the PDP fails to load authorization attributes, should you use a prior `Permit` because its cache TTL hasn't expired?

**A:** Only if the cache can be proven still valid against freshness requirements, policy version, and authoritative data; otherwise **grant no access**. For sensitive actions, re-evaluate or deny safely.

**Q4.** Why can a GraphQL response with HTTP `200` still represent an authorization failure?

**A:** Because GraphQL has its own `data` and `errors` response contract. What matters is that resolvers return no unauthorized fields and no side effects occur—do not look solely at the outer HTTP status.

**Q5.** A write API creates an ACL, then discovers the actor lacks `share` permission and returns `403`. What is wrong?

**A:** Side effects occurred before enforcement. Check permissions prior to creating the ACL and use transactions/guards so concurrent changes cannot invalidate the decision.

## 13. Implementation Checklist

- [ ] Does the PEP halt execution on `Deny`, `NotApplicable`, `Indeterminate`, or unauthenticated requests?
- [ ] Are `401`/`403`/`404`/`503` chosen per contract and information-disclosure policy?
- [ ] Are error bodies/headers minimal, leaking no owner, tenant, ACL, policy, or stack trace?
- [ ] Do existing hidden resources respond consistently with non-existent resources?
- [ ] Do business side effects run **only after** a `Permit` and valid consistency preconditions?
- [ ] Are leaks prevented across streaming, exports, batches, GraphQL resolvers, and response caches?
- [ ] Are PDP/PIP errors handled fail-closed without relying on unproven stale permissions?
- [ ] Do audits capture enough reason/trace details to investigate without logging tokens, secrets, or unauthorized data?
- [ ] Do clients receive helpful messages without nudging users to probe IDs/roles?
- [ ] Are direct-API negative tests in place for BOLA/IDOR, cross-tenant, privilege escalation, and infrastructure failures?

## 14. Conclusion

**A safe response on deny is part of authorization enforcement, not UI decoration.** Whether policies use RBAC, ABAC, object-level, or tenant permissions, whenever no trustworthy `Permit` exists the PEP must ensure no action occurs, no data leaks, and responses disclose nothing the caller is unauthorized to know.

Distinguish **unauthenticated**, **insufficient permission**, **missing resource**, and **policy evaluation errors** accurately; select `401`, `403`, `404`, or infrastructure error codes under a consistent contract; curb enumeration; avoid side effects before authorization; and keep detailed causes in server-side audits. Testing bodies, headers, caches, streaming, alternate protocols, and concurrency turns denial responses into a **true security barrier**, rather than just an error message.
