# Consistent Deny Response: Returning Uniform Access Denial Responses

## 1. The Problem: Denying Correctly but Replying Improperly Can Still Leak Data

In an authorized system, a `DENY` decision is a valid outcome when a caller is not permitted to perform an action on a specific resource. However, **how the API expresses the denial** is also part of access control. Two requests denied by the same policy that return different messages, JSON structures, headers, or HTTP status codes can inadvertently disclose the existence of resources, tenants, accounts, and confidential access relationships.

For example, an application stores contracts for two tenants, `Acme` and `Beta`. A user belonging to `Acme` attempts to access:

- `GET /api/contracts/7001`: contract 7001 genuinely does not exist.
- `GET /api/contracts/7002`: contract 7002 exists, but belongs to `Beta`.
- `GET /api/contracts/7003`: contract 7003 belongs to `Acme`, but is a private record not shared with the caller.

If the API returns **404 "not found"**, **403 "belongs to Beta"**, and **403 "owned by another employee"** respectively, the caller can probe contract IDs and deduce information they have no right to know. Just because an endpoint prevented downloading the content does not mean the response is safe.

This lesson in the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, chapter **Error handling**, focuses on **consistent deny responses**: building denial responses that are uniform, informative enough for legitimate clients, yet disclose no authorization-check details to unauthorized parties. Learners will apply the **subject – action – resource – context** model, RBAC, ABAC, object-level and tenant-level permissions, server-side enforcement, policies, auditing, and access-vulnerability testing.

After this lesson, you will be able to:

1. Distinguish responses for missing authentication, missing permissions, resources requiring concealment, and authorization-service failures.
2. Design a consistent error contract for APIs, applications, and data-access flows.
3. Choose among HTTP 401, 403, 404, and 5xx according to a specific information-disclosure policy.
4. Prevent leaks through messages, status codes, bodies, headers, response times, and derived data.
5. Log sufficient detail for investigation without returning sensitive information to clients.
6. Write tests confirming that every access path denies safely.

## 2. Why Does "DENY" Differ from "ERROR"?

An authorization system typically has three logical outcomes:

| Outcome | Meaning | Server-Side Handling |
| --- | --- | --- |
| `ALLOW` | Policy permits the action for the current resource and context | Proceed, exposing only permitted data fields |
| `DENY` | Policy evaluated successfully and does not permit the action | Stop the action, return a denial response per the contract |
| `INDETERMINATE` / `ERROR` | Cannot make a reliable decision due to missing facts, timeout, or system failure | **Do not execute the action**; return an appropriate service error, monitor, and handle the incident |

The **deny by default** rule means the system permits access only on an explicit `ALLOW` decision. It does not require turning every infrastructure failure into an HTTP 403. If the policy service (PDP) loses connectivity, the action must still be blocked (**fail closed**), yet operations teams need to know it is a system outage. The API can return HTTP 503 with a generic body that reveals no internal details.

Similarly, **authentication** and **authorization** are not the same:

- Authentication answers *"Who is sending the request?"*.
- Authorization answers *"Is this subject permitted to perform that action on that resource in the current context?"*.
- Error handling determines *"What should be disclosed about the check result over this response channel?"*.

Successfully clicking "Log in," holding a valid token, or being allowed to view a UI page does not grant permission to read, edit, delete, or approve resources.

## 3. Principles of a Consistent Deny Response

**Consistency** means that cases with the same level of permitted disclosure share the same response contract. It does **not** mean every error uses a single status code.

A sound response policy maintains these invariants:

- **Block at the server:** middleware and handlers must perform permission checks. Hiding buttons or altering messages on the client only improves UX, not security.
- **Do not leak forbidden data:** responses, headers, links, previews, counts, error messages, and derived data must not contain information about resources the caller is not authorized to know about.
- **Uniformly structured responses:** use stable error codes, a predictable JSON format, and a `requestId` for investigation; never return stack traces or policy expressions.
- **Clear disclosure boundaries:** 403 is for cases where you may inform the caller they lack permission; 404 is appropriate when policy requires concealing the object's existence.
- **Do not grant access on failure:** missing authorization facts, PDP timeouts, or bad caches must never turn into `ALLOW`.
- **Record decisions internally:** detailed denial reasons are stored in access-controlled logs/audits rather than sent to end users.
- **No state changes on denial:** a `DENY` on a sensitive action must not write data, emit business events, or invoke external services to execute that action.

A decision and a response can be separate objects:

~~~text
decision = authorize(subject, action, resource, context)

if decision == ALLOW:
    serve_authorized_result()
else:
    response = denialPresenter.map(decision, disclosurePolicy, requestContext)
    send(response)
~~~

`denialPresenter` must receive enough information to pick a safe response, without making authorization decisions contrary to policy.

## 4. Choosing HTTP Codes: 401, 403, 404, and Operational Errors

| Scenario | Typical HTTP Status | Information That May Be Disclosed | Notes |
| --- | --- | --- | --- |
| Unauthenticated or invalid credentials | **401 Unauthorized** | Authentication is required to access the API | With HTTP authentication, 401 responses should include an appropriate `WWW-Authenticate` challenge |
| Authenticated, lacks permission for an action whose denial may be public | **403 Forbidden** | Action is not permitted | Do not describe confidential roles/ACLs if the caller is not allowed to know them |
| Resource does not exist or existence must be concealed | **404 Not Found** | No accessible resource found | An existing object the caller has no right to know about can be returned as "not found" |
| Malformed request or invalid ID format | **400 Bad Request** | Invalid parameter | Return syntax errors independently of object existence and permissions |
| Business state disallows an authorized operation | **409 Conflict** or appropriate code | Inappropriate state, if state disclosure is permitted | Evaluate/disclose only after resource permission is verified |
| Authorization decision service unavailable | **503 Service Unavailable** or appropriate 5xx | Service temporarily unable to process | Enforce fail closed; do not interpret as granted |
| API rate limit exceeded | **429 Too Many Requests** | Rate-limited | Do not use as a substitute for `403` when permissions are actually missing |

**401 and 403 differ fundamentally.** Someone with a valid token who lacks the `document.delete` permission should typically receive 403, not 401. Returning 401 for every denial can trigger login loops and cause clients to misbehave.

**404 is used for concealment when appropriate.** When a user queries a specific resource ID they are not permitted to know exists, the exact same 404 response should be returned for both *ID does not exist* and *ID exists but is invisible*. Returning 404 instead of 403 should be a disclosure-policy decision applied consistently across the API, not an ad-hoc rule by individual developers.

**403 remains useful.** If a user is permitted to see a contract but not edit it, `PATCH /contracts/{id}` can return 403 "You do not have permission to perform this action," because the contract's existence is already within what the user may know. Do not force clients to interpret every denial as 404.

**A PDP error is not "not found."** If the policy service times out, returning 404 can hide the outage and cause clients to cache false beliefs about the object. Maintain an internal distinction between `DENY` and `ERROR`, while ensuring 5xx responses do not leak service names, network addresses, or policy structure.

## 5. Designing a Uniform Error Contract

A common option is JSON following **Problem Details for HTTP APIs (RFC 9457)** with `Content-Type: application/problem+json`. You can include `type`, `title`, `status`, `detail`, `instance`, and extension fields, provided any application-added fields contain no secrets. If your API already uses another error contract, apply the same principles without rewriting the entire system solely to change the format.

Example response for an authenticated but unauthorized operation:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: 01JEXAMPLE6KMGW91HNX

{
  "type": "https://api.example.test/problems/access-denied",
  "title": "Access denied",
  "status": 403,
  "detail": "You do not have permission to perform this action.",
  "code": "ACCESS_DENIED",
  "requestId": "01JEXAMPLE6KMGW91HNX"
}
~~~

`type` in the example is an illustrative URL for the application's public error catalog, not an internal policy page. `requestId` must be a controlled correlation ID containing no tokens or personal data.

For endpoints reading private objects, return the **same 404 response** for nonexistent resources and existing resources the caller is not allowed to know about:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: 01JEXAMPLE8MQQA110V0

{
  "type": "https://api.example.test/problems/resource-not-found",
  "title": "Resource not found",
  "status": 404,
  "detail": "No accessible resource was found.",
  "code": "RESOURCE_NOT_FOUND",
  "requestId": "01JEXAMPLE8MQQA110V0"
}
~~~

The `status`, `title`, `detail`, and `code` fields must reflect the same state. Never return status 404 with `code: "ACL_DENIED"` or `detail: "Document 7002 belongs to tenant Beta"`. Do not embed confidential `resourceId`s, forbidden tenant IDs, owner names, contract amounts, ACLs, or rule IDs in the response.

You can define a stable public code table:

| `code` | Meaning for Client | HTTP |
| --- | --- | --- |
| `AUTHENTICATION_REQUIRED` | Valid login/authentication session required | 401 |
| `ACCESS_DENIED` | Not permitted to perform the requested action | 403 |
| `RESOURCE_NOT_FOUND` | No accessible resource found | 404 |
| `AUTHORIZATION_UNAVAILABLE` | Temporarily unable to process request | 503 |

Across releases, clients should rely on status and `code` rather than string-matching localized `detail` text. Prevent stack traces, table names, SQL, internal paths, or policy expressions from leaking into responses on unexpected errors.

## 6. Existence-Hiding Policy: Applying RBAC, ABAC, ACL, and Tenant

Safe responses must rely on a **context-complete authorization decision**:

~~~text
subject  = user.id, active_tenant, roles, groups, employment_status
action   = document.read | document.update | document.delete
resource = document.id, tenant_id, owner_id, classification, ACL
context  = verified_session, membership, policy_version, request_time
~~~

Suppose the system has these documents:

| Document | Attributes | An's Permissions (in Acme) |
| --- | --- | --- |
| `D1` | Tenant Acme, shared with An | Read permitted |
| `D2` | Tenant Acme, owned by Binh, private document | Read denied |
| `D3` | Tenant Beta, Beta internal document | Read denied |
| `D4` | Tenant Acme, An can read, but role disallows editing | Read permitted, edit denied |

RBAC governs `document.read` and `document.update` by role; ABAC checks membership status, document classification, or time; ACL checks specific grants on `D1/D2`; tenant checks prevent cross-organization access. None of these conditions may be trusted from client-supplied claims in the request.

Applying the response policy:

- `GET /documents/D2`: 404, same message as an ID that has never existed, because An may not know about `D2`.
- `GET /documents/D3`: 404, avoiding disclosure of tenant Beta's document.
- `PATCH /documents/D4`: 403, since An has permission to read `D4` but not to edit it.
- `GET /documents/D1`: 200 with the fields An is authorized to read.

In another application, policy may choose 403 for an existing resource the user already knows about. What matters is building a **disclosure matrix** by resource type and action, applied uniformly across endpoints rather than decided merely by whether "the document exists in the database."

One way to express the policy:

~~~text
canSeeExistence(subject, resource, context)
canPerform(subject, action, resource, context)

if NOT canSeeExistence(...) then
    response = RESOURCE_NOT_FOUND (404)
else if NOT canPerform(...) then
    response = ACCESS_DENIED (403)
else
    response = ALLOW
~~~

In practice, queries can filter directly by tenant and visibility before materializing the object to prevent data leaks. Also consider the case where a user lacks permission to query the collection at all: the API can return 403 at the collection level without checking individual IDs.

## 7. Enforcing Permission Checks Before Processing and Returning Data

Every call path that can affect or reveal resources must perform server-side permission checks. **PEP (Policy Enforcement Point)** is the gatekeeper; **PDP (Policy Decision Point)** returns the decision; **PIP (Policy Information Point)** provides trusted memberships, ACLs, and attributes.

~~~mermaid
flowchart TD
    A[Client sends request] --> B[Authenticate and extract subject]
    B --> C{Valid?}
    C -- No --> R401[401: Authentication required]
    C -- Yes --> D[Verify tenant and action]
    D --> E[Look up resource within tenant scope]
    E --> F{Resource visible?}
    F -- No --> R404[404: Not found]
    F -- Yes --> G[PDP checks action permission]
    G --> H{Decision?}
    H -- ALLOW --> I[Execute business logic and return allowed data]
    H -- DENY --> R403[403: Forbidden]
    H -- ERROR --> R503[503: Temporarily unavailable]
~~~

The diagram illustrates the case where visibility permission is evaluated separately from action permission. When the visibility check also depends on the PDP, any PDP error **must take the safe error branch**, never defaulting to 404 due to missing facts.

Pseudocode example close to an HTTP API implementation:

~~~ts
async function updateDocument(request: Request) {
  const subject = await requireAuthenticatedSubject(request);
  // Returns 401 if there is no valid identity.

  const tenant = await requireActiveTenantMembership(
    subject, request.activeTenantId
  );
  // Tenant is verified on the server; do not trust self-asserted role/tenant from body.

  const documentId = parseDocumentId(request.params.id);
  // Malformed ID may return 400; do not query existence before verifying tenant.

  const document = await documentRepo.findByIdAndTenant(documentId, tenant.id);
  if (!document) throw publicError("RESOURCE_NOT_FOUND");

  const readDecision = await policy.authorize({
    subject, action: "document.read", resource: document, tenant
  });
  if (readDecision.kind === "ERROR") {
    throw publicError("AUTHORIZATION_UNAVAILABLE");
  }
  if (readDecision.kind !== "ALLOW") {
    throw publicError("RESOURCE_NOT_FOUND"); // conceal existence
  }

  const updateDecision = await policy.authorize({
    subject, action: "document.update", resource: document, tenant
  });
  if (updateDecision.kind === "ERROR") {
    throw publicError("AUTHORIZATION_UNAVAILABLE");
  }
  if (updateDecision.kind !== "ALLOW") {
    throw publicError("ACCESS_DENIED"); // allowed to see the document
  }

  // Only after the checks above are authorized changes applied.
  const result = await documentService.applyAuthorizedUpdate({
    subject, tenant, documentId, input: request.validatedBody
  });
  return pickReadableFields(result, subject);
}
~~~

This is contract-illustrative code; a real implementation must unify error types, transactions, field-level policies, and re-verify conditions at write time against concurrent modifications. `requireActiveTenantMembership` must not disclose confidential tenants in its error message. `documentService.applyAuthorizedUpdate` must also guard internal callers so handlers cannot be bypassed to modify records directly.

### Avoiding Traps in Checks and Exception Handling

An error-prone pattern:

~~~ts
try {
  const doc = await repo.get(id);
  await policy.requireRead(user, doc); // may DENY or time out
  return doc;
} catch (_error) {
  throw notFound(); // turns every error into 404
}
~~~

That `catch` block turns database failures, PDP errors, and programming bugs into "not found," hindering monitoring and causing inconsistent behavior. Map only **confirmed authorization denials** to the appropriate public error. Unexpected errors must go through the central error handler, log sanitized internal diagnostics, and return a generic 5xx response.

## 8. Centralized Error Handling and Response Contracts

Do not let every controller craft its own error JSON. A **centralized error handler** standardizes HTTP status, `code`, `title`, `detail`, `requestId`, and safe headers.

~~~text
AuthenticationError         -> 401 AUTHENTICATION_REQUIRED
ExplicitAuthorizationDeny   -> 403 ACCESS_DENIED
ConcealedResourceDeny        -> 404 RESOURCE_NOT_FOUND
MissingVisibleResource      -> 404 RESOURCE_NOT_FOUND
AuthorizationDependencyError -> 503 AUTHORIZATION_UNAVAILABLE
UnexpectedException         -> 500 INTERNAL_ERROR
~~~

The error handler must:

1. Accept explicit internal error types rather than inferring status from `error.message` strings.
2. Use the public code table and a single schema, never adding "debug-only" fields to production responses.
3. Generate an opaque `requestId` sufficient for log correlation; never embed forbidden resource identifiers inside the ID.
4. Apply `Cache-Control: no-store` to responses containing user- or tenant-dependent information unless a safer, verified caching model is designed.
5. Define authentication error mapping tailored to how clients receive tokens/cookies; for HTTP Bearer, return the `WWW-Authenticate` challenge per contract.
6. Ensure middleware, route handlers, uploads, downloads, exports, and services all adhere to the mapping.

A common mistake is returning HTTP 200 with a body containing `success: false` and `error: "forbidden"`. Proxies, caches, and clients may then treat the request as successful, and error metrics become skewed. If an API uses HTTP semantics, return the proper HTTP status.

When using GraphQL, gRPC, or WebSockets, provide an equivalent mechanism: stable authorization errors that do not leak confidential objects. In GraphQL, do not let `errors[].path` or `extensions` expose private field names/IDs, and prevent forbidden data from appearing in `data`. In gRPC, distinguish `UNAUTHENTICATED`, `PERMISSION_DENIED`, and `NOT_FOUND` per policy. In WebSockets, check permissions upon subscription and whenever permissions may change, not solely during the handshake.

## 9. Leak Channels Even When Error Bodies Are Identical

Standardizing `message` is necessary but insufficient. An attacker can compare responses across many dimensions:

| Channel | Example Issue | Mitigation |
| --- | --- | --- |
| HTTP status | 404 for nonexistent ID, 403 for ID in another tenant | Use uniform 404 when policy requires concealing existence |
| JSON body | `ownerName` or `resourceType` appears only when resource exists | Use identical schema and detail level for equivalent cases |
| Headers | `ETag`, `Last-Modified`, `Content-Disposition` reveal metadata of forbidden files | Emit resource-dependent headers only after authorization |
| Redirects and paths | Redirecting to `/tenant/beta/login` or URLs containing internal IDs | Use appropriate generic error routes without leaking tenant or object |
| Response time | "Not found" returns immediately; "forbidden" evaluates complex ACLs | Avoid large exploitable flow differences; measure and assess by risk |
| Counts, facets, suggestions | Search returns `total: 1` even when results are forbidden to read | Compute all derived data within the permitted scope |
| Caches | Admin's response served to a viewer at the same URL | Partition by identity, tenant, and permissions, or disable caching appropriately |
| File download URLs | Even if the API returns 403, a static CDN URL remains accessible | Enforce permissions on the download path or issue scoped, expiring URLs |
| UI messages | Displaying "Manager's record is not shared yet" | Use friendly messages without leaking ACL details |

**Response time** is a statistical signal; two code paths cannot be guaranteed to take the exact same time. Prioritize checking permissions before loading large payloads, minimize large discrepancies between "missing" and "concealed," enforce rate limits, and monitor enumeration attempts. Adding random `sleep` calls does not substitute for consistent design.

APIs providing lists, search, counts, facets, or autocomplete must apply **security trimming** before computing totals, rankings, and pagination. When a user lacks permission to know a document exists, its presence must not alter visible metadata in a way that reveals existence.

## 10. Error Responses and Tenant Boundaries in Multi-Tenant Systems

Tenants are a core security boundary. An endpoint receiving `tenantId` from a client must never assume by default that the caller has permissions in that tenant.

Reference flow:

~~~text
1. Authenticate user.
2. Verify active membership in the selected tenant.
3. Verify the action is permitted on the collection or resource.
4. Query the resource within the verified tenant scope.
5. Enforce authorization policies by resource, group, owner, and classification.
6. Map DENY per concealment policy to 403 or 404.
7. Return only authorized data; log detailed reasons server-side.
~~~

For example, when An in tenant Acme sends a contract ID belonging to Beta, the server should not return `"tenant Beta exists but you are not a member"`. For contracts that must be concealed, return a generic 404 identical to a nonexistent ID. If the user is unauthenticated, return 401 before revealing anything about the contract.

Do not use denial responses to confirm tenant memberships, tenant names, project groups, or data classification profiles. Whether **tenant existence** itself must be concealed should also be specified per endpoint type: an admin tenant-management page may display certain details that a regular document API must not.

## 11. Deny Responses for High-Risk Operations

A denial on a read API usually only needs to prevent disclosure. A denial when **transferring funds, granting admin privileges, exporting data, or deleting resources** must also prevent all side effects.

For example, a `POST /payments/approve` request is denied because the creator is attempting self-approval. The server must ensure no valid approval record is created, no `PaymentApproved` event is emitted, and no payment command is sent. Logs may record the denied attempt, which is not a business side effect.

Key points:

- Check `payment.approve` or `role.grant` on the exact resource and tenant, not merely whether the user is logged in.
- Verify ABAC constraints such as limits, account status, separation of duties, and approval timing.
- If a workflow requires step-up authentication, indicate the need for stronger authentication only when disclosing that information to the caller is permitted. Completing step-up does not automatically turn `DENY` into `ALLOW`.
- For high-risk actions, re-check permissions at execution/commit time to avoid acting on stale decisions.
- Upon encountering `INDETERMINATE`, abort the operation and return an appropriate error; never bypass constraints because "the policy service is slow."
- Tag audit events with request/transaction ID, internal decision code, policy version, and execution outcome.

A user might receive the public message "Unable to perform this action," while internal logs record `reason_code: "MAKER_CHECKER_VIOLATION"`. Separating these two channels protects policy details while supporting investigation.

## 12. Logging and Auditing: Detailed Internally, Minimal Externally

Low-detail public responses do not mean sacrificing investigative capability. Systems need two channels:

**Client channel:** status, public error code, generic message, request ID.

**Server channel:** subject identity, tenant, action, resource type, protected ID, PDP outcome, internal denial reason, policy version, timestamp, correlation ID, and error source. Only authorized systems/personnel may access this data.

Example internal log for a document edit attempt:

~~~json
{
  "event": "authorization_decision",
  "requestId": "01JEXAMPLE6KMGW91HNX",
  "subjectId": "user-17",
  "tenantId": "tenant-acme",
  "action": "document.update",
  "resourceType": "document",
  "resourceId": "document-7004",
  "decision": "DENY",
  "reasonCode": "ROLE_MISSING_PERMISSION",
  "policyVersion": "2026-11-v2"
}
~~~

The client response from the same event may simply be `403 ACCESS_DENIED`. Do not include internal `reasonCode` values in public JSON if they could help an attacker figure out how to bypass policy.

Audits must ensure:

- Never log plaintext tokens, passwords, OTPs, session cookies, card data, sensitive payloads, or stack traces into broadly accessible logs.
- Control log read/modify permissions and define retention periods.
- Use stable reason codes for operations; `403` can stem from many distinct rules.
- Track denial rates, PDP errors, and sequential ID attempts to detect resource probing, while avoiding treating every 403 as an attack.
- Do not include other tenants' resource IDs in telemetry/responses visible to end users or unauthorized personnel.

## 13. Caching, Login Sessions, and Permission Changes

A consistent response can still fail if a cache serves data generated for another subject. For instance, an admin views a contract first; a CDN caches `200` by URL; a viewer hits the same URL and receives the document even though policy requires `404` for the viewer. This is a **cache-layer authorization flaw**, which message uniformity alone cannot fix.

For permission-dependent APIs, consider `Cache-Control: no-store` or a caching strategy that strictly isolates by subject, tenant, role, ACL, and policy version. `Vary: Authorization` may help in some cases, but is not a complete solution for cookies, tenant context, or invalidation.

When memberships, roles, or ACLs change:

- Cached permissions may become stale; define explicit TTLs and invalidation mechanisms.
- The system must decide how to handle in-flight requests when permissions are revoked.
- For actions with side effects, re-check permissions at commit time to satisfy consistency requirements.
- Never return `200` when the PDP is unreachable with the intention of "checking later."
- Never turn cache-miss errors into messages disclosing "document exists but permissions expired."

When a session expires, handle it as an authentication issue (typically 401), without automatically disclosing resources the previous session could access.

## 14. Testing Contracts and Enumeration Attacks

Create a fixture with two tenants Acme/Beta, two users in Acme (An/Binh), one document An can view but not edit, one private document belonging to Binh, one document belonging to Beta, and one ID that has never existed.

| Test Case | Expected Result |
| --- | --- |
| Calling protected API without an authenticated session | 401 with appropriate schema and challenge; no resource metadata returned |
| Expired or invalid token | Handled uniformly as authentication error; no resource state leaked |
| An calls GET with a nonexistent ID | Generic 404 |
| An calls GET with an ID belonging to Beta | 404 with identical status, error code, and public message as nonexistent ID |
| An calls GET on Binh's private document | 404 per object-concealment policy |
| An has `document.read` but lacks `document.update` | PATCH returns 403, no data modified |
| An alters `tenant_id`, `user_id`, or role in JSON body | Cannot cross tenant boundary; client-supplied facts grant no permissions |
| Account deactivated or grant revoked | Subsequent decision denies; stale cached 200 is not served |
| PDP timeout | Action is not executed; returns appropriate generic 5xx, incident logged |
| GET/HEAD on concealed resource | No ETag, filename, document content length, or metadata leaked |
| Search, count, facets, autocomplete | Reflects only permitted resources |
| Export/download API or file URL | Access blocked if lacking permissions; no side channel leaks data |
| Two concurrent requests while permission is revoked | Consistency enforced per policy; no unauthorized write |
| Sending sequential IDs in bulk | Cannot easily distinguish existing/forbidden objects via responses; probing monitored |

Compare responses **across the set of comparable fields**. `requestId` and timestamps may differ because each request is unique; they are not object-disclosure signals if generated independently. In a concealing 404 test, you can assert:

~~~text
missing = GET /documents/non-existing-id by user-An
hidden  = GET /documents/other-tenant-id by user-An

assert missing.status == 404
assert hidden.status == 404
assert missing.body.code == hidden.body.code
assert missing.body.title == hidden.body.title
assert missing.body.detail == hidden.body.detail
assert samePublicSchema(missing.body, hidden.body)
assert noForbiddenResourceMetadata(hidden)
assert noForbiddenResourceHeaders(hidden)
~~~

In addition to unit tests for mappers, run **integration tests** invoking the real API with multiple users and tenants. Pure unit tests will not catch misordered middleware, routes skipping permission checks, misconfigured CDN caching, or a download endpoint using a different handler.

Also evaluate behavior under concurrent load, response times for "missing" vs. "hidden," counts in search results, and logging policies. You do not need to prove responses take identical durations down to the microsecond; focus on detecting systematic differences exploitable to distinguish confidential resources.

## 15. Practical Exercise: Building a Denial Contract for a Document API

Given `GET /documents/{id}` and `PATCH /documents/{id}` with the following conditions:

- Each document belongs to a tenant, has an owner, read/edit ACLs, and a classification level.
- Users hold one or more roles (RBAC), tenant memberships, and clearance (ABAC).
- Users may hold object-level read/edit grants (ACL).
- The API must conceal the existence of documents the user has no permission to read.
- Users who can read but cannot edit receive 403 when calling PATCH.

**Practice requirements:**

1. Write `authorize(subject, action, resource, context)` to decide read and edit access based on role, clearance, ACL, and tenant.
2. Write `toPublicError(decision, visibilityPolicy)` to map denials to 403/404 without leaking internal reasons.
3. Design a uniform JSON error schema containing `code` and `requestId`.
4. Ensure the API does not mutate data if permission is denied; define how PDP errors are handled.
5. Write tests for nonexistent IDs, IDs in another tenant, private documents, read-only permissions, revoked grants, and stale caches.
6. Add internal logs/audits sufficient to correlate every denial response with policy version and reason code, without logging secrets.

**Pre-release checklist:**

- Does the API distinguish authentication, authorization, existence concealment, and PDP outages?
- Are 403/404 rules documented as policy per resource/action?
- Do API paths, downloads, exports, GraphQL/gRPC, and search enforce the same policy?
- Do equivalent responses share identical status, code, body, safe headers, and cache rules?
- Do any fields in responses, redirects, metadata, or public logs expose forbidden resources?
- Are denied sensitive actions guaranteed to produce zero business side effects?
- Are tests covering multiple subjects, tenants, roles, ACLs, revoked permissions, and infrastructure failures?

**Remember:** `DENY` must truly block access, while **consistent deny responses** govern what information may appear in the reply. A uniform policy across servers, APIs, and data channels helps clients handle errors cleanly, supports auditing, and prevents attackers from inferring confidential resources from denial behavior itself.
