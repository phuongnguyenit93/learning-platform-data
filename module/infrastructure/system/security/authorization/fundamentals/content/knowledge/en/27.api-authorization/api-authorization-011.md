# API error response — Returning safe, consistent, and auditable authorization errors

## Learning objectives

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, an API must verify **principal, action, resource, and context** before reading or modifying data. Decisions may combine RBAC, ABAC, object-level rights, tenant scope, ownership relationships, and additional controls. The **API error response** lesson in the **API authorization** chapter focuses on **how an API responds when a request is unauthorized or permissions cannot be reliably evaluated**.

After this lesson, learners will be able to:

1. Precisely distinguish **401 Unauthorized, 403 Forbidden, 404 Not Found** and other common authorization-related status codes such as **400, 409, 412, 422, 429, 500, 503**.
2. Design responses that **disclose no out-of-scope resources**, while staying stable enough for clients to handle login, messaging, retries, and user support.
3. Distinguish **DENY**, **NOT_APPLICABLE**, **INDETERMINATE**, **authentication failure**, **resource not found**, and **business conflict** without turning internal errors into PERMIT.
4. Build an **error contract** with HTTP status, machine-readable error code, safe message, correlation/request ID, and appropriate guidance—without returning permission graphs or sensitive tokens.
5. Explain risks of **user/resource enumeration, BOLA/IDOR, cross-tenant metadata leaks, side channels, bad caching, and bad retries**, and how to test them.
6. Implement TypeScript error mappers and middleware with clear trust boundaries, combining **PEP/PDP/PIP**, auditing, negative tests, and scenario exercises.

## 1. Why is the error response part of security?

Consider the API:

~~~http
GET /api/tenants/north/invoices/inv-81
Authorization: Bearer <verified-access-token>
~~~

Suppose user An is logged into tenant **north** yet lacks permission to view invoice **inv-81**. The server may rightly withhold the invoice, yet **how it reports the error** still impacts security:

~~~text
Response A:
  403 Forbidden
  "Invoice inv-81 belongs to tenant south,
   owner is finance-chief, you lack role finance_admin."

Response B:
  404 Not Found
  "Resource not found."

Response C:
  403 Forbidden
  "You are not permitted to perform this operation."
~~~

Response A disclosed **tenant, owner, role structure, and the existence of the invoice**. Response B fits when policy requires hiding object existence. Response C fits when the client is allowed to know the object exists yet disallowed from performing the action.

**Protecting data goes beyond withholding document contents; it also protects existence, relationships, ownership, and authorization structure when sensitive.**

On the other hand, returning 404 for every failure makes it hard for users and operations to tell expired tokens, missing permissions, nonexistent resources, and authorization service outages apart. You need a **consistent contract aligned with how much information the caller is allowed to know**.

### 1.1. Error responses do not decide permissions in place of the PDP

Permission decisions generally flow as:

~~~text
Client
  -> authenticate actor / token
  -> determine action on server
  -> resolve real resource and tenant
  -> PDP evaluates policy and evidence
  -> PEP executes only on PERMIT
  -> success response or safe error
~~~

A **403**, **404**, or **503** is merely the *protocol representation* of the processing outcome, not the authorization algorithm itself. If the PDP returns **DENY** yet code still updates the database and then returns 403, the system **remains security-broken**.

**Invariant:** any request lacking a valid PERMIT must cause zero protected side effects and disclose zero protected data.

### 1.2. Distinguish three questions

1. **Authentication:** does the server know who is calling and whether the token is valid?
2. **Authorization:** is this principal allowed to perform the action on the current resource/context?
3. **Response disclosure:** how much may the caller learn about resource existence, denial reasons, or internal state?

These three questions are related yet not identical. A principal denied **document.read** might still be allowed to know the document exists via **document.discover**; another principal lacking both rights may receive 404 to avoid leaking metadata.

## 2. Core principles of authorization errors

A well-designed API authorization error achieves all of the following simultaneously:

| Principle | How to apply |
| --- | --- |
| **Fail closed** | DENY, NOT_APPLICABLE, or INDETERMINATE never turns into PERMIT |
| **Accurate semantics** | Separate missing authentication, missing permission, hidden object, and infrastructure failure |
| **No metadata leaks** | Disclose no unauthorized owner, tenant, group, policy path, role, or object classification |
| **Stable for clients** | Consistent error codes/response shapes; never force clients to parse localized prose |
| **Accept no client rights** | Tenant, owner, isAdmin, role, and decision come from trusted server/PIP |
| **Anti-enumeration** | Consistent 404/response shapes when existence must stay hidden |
| **Investigable** | Attach request ID; log/audit detailed reasons in protected storage, not public bodies |
| **Prevent bad retries** | Missing permissions cannot be fixed by repeating requests; outages have separate retry rules |
| **Protect caches** | Permission-dependent responses never share across wrong principals/tenants/contexts |
| **Do not rely on UI** | API still rejects even if clients bypass menus, disabled buttons, or call directly |

A friendly error message cannot compensate for a missing PEP. Nor should **"you lack permission"** be trusted blindly for every failure, since similar errors could reflect invalid tokens, hidden resources, or an unreachable policy service.

## 3. Important HTTP status codes

### 3.1. Guidance table

| HTTP status | Common meaning | API authorization example | What to avoid |
| --- | --- | --- | --- |
| **400 Bad Request** | Malformed syntax or unprocessable structure | Malformed ID; invalid JSON; schema-invalid action input | Never use as an excuse to skip authorization |
| **401 Unauthorized** | Missing or invalid authentication for protected resource | Missing Bearer token; expired or rejected token | Do not confuse "Unauthorized" in the status name with lacking permission |
| **403 Forbidden** | Server understood request yet refuses to execute | Authenticated actor lacks grant **invoice.approve** | Do not leak role/owner/tenant details caller may not know |
| **404 Not Found** | Resource not found, or intentionally hiding existence | Nonexistent ID; out-of-scope object hidden by policy | Never use 404 to mask a PDP outage |
| **409 Conflict** | Request conflicts with current state | Invoice already approved; optimistic locking conflict per contract | Never use instead of failing a permission check |
| **412 Precondition Failed** | HTTP conditional request precondition failed | **If-Match** ETag on resource is no longer valid | Do not leak protected object's ETag/state to unauthorized callers |
| **422 Unprocessable Content** | Syntactically valid payload failing business/validation rules | Field value invalid per contract | Do not call missing permissions a validation error |
| **429 Too Many Requests** | Request rate limit exceeded | Too many login/object probe requests | Rate limiting never replaces authorization |
| **500 Internal Server Error** | Unexpected server error | Unclassified internal bug or failure | Never return stack traces, queries, or secrets |
| **503 Service Unavailable** | Essential dependency temporarily unavailable | PDP/PIP outage prevents reliable permission decision | Never fall back to untrusted cached PERMITs |

Status codes serve as **guidance**, not a mechanical lookup table. Authentication standards, resource-hiding policies, API contracts, and actual failure causes shape the final choice.

### 3.2. 401: missing or invalid authentication

Bearer API example:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="documents"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example/problems/authentication-required",
  "title": "Authentication required",
  "status": 401,
  "detail": "Sign-in is required to perform this request.",
  "code": "AUTHENTICATION_REQUIRED",
  "requestId": "req-8fa2"
}
~~~

**401 usually needs an appropriate WWW-Authenticate header** for the authentication scheme, especially when using HTTP authentication schemes. For Bearer, invalid-token errors can use standard info like **invalid_token** per the matching profile; avoid placing raw tokens, claim contents, detailed key-verification reasons, or account structures in headers/bodies.

Do not return **403** solely because the user sent no token on an endpoint requiring authentication under the HTTP model. Clients typically use 401 to trigger login or bounded token refresh flows.

### 3.3. 403: request understood, yet disallowed

Example where a user holds a valid token allowing read only, not delete:

~~~http
DELETE /api/documents/doc-81 HTTP/1.1
Authorization: Bearer <valid-token>
~~~

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example/problems/action-forbidden",
  "title": "Forbidden",
  "status": 403,
  "detail": "You are not permitted to perform this operation.",
  "code": "ACTION_FORBIDDEN",
  "requestId": "req-c27e"
}
~~~

Never return:

~~~json
{
  "error": "User lacks finance_admin role and owner_team group",
  "resourceOwner": "usr-chief-finance",
  "tenantOfResource": "south"
}
~~~

if the caller is not permitted to know those details. If the app supports access requests, it may return stable code **INSUFFICIENT_PERMISSION**, adding specific action/scope details only when the disclosure policy permits.

### 3.4. 404: hiding existence when needed

Suppose user An in north tries accessing a document belonging only to tenant south. Returning:

~~~text
403: This document exists, but it belongs to south.
~~~

lets an attacker confirm the ID exists. When policy forbids An from knowing the document exists, returning the exact same **404** as a nonexistent ID makes sense:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example/problems/resource-not-found",
  "title": "Not Found",
  "status": 404,
  "detail": "Resource not found.",
  "code": "RESOURCE_NOT_FOUND",
  "requestId": "req-520b"
}
~~~

**404 does not mean the database definitely has no row.** Under the disclosure contract, it can deliberately avoid disclosing the existence of a forbidden resource. Internal logs retain the exact reason in protected audits.

### 3.5. 409 and 412: do not confuse permissions with data state

A user allowed to edit an invoice sends an outdated version:

~~~http
PATCH /api/invoices/inv-81 HTTP/1.1
If-Match: "invoice-v12"
~~~

The invoice is currently version 13, so **412 Precondition Failed** fits when the failure is an HTTP **If-Match** condition. If the API uses an **expectedVersion** body field and hits a workflow conflict, **409 Conflict** fits.

However, verify the caller is allowed to know about and perform the operation before disclosing **version/current state** details. For completely hidden resources, returning **412 with the current ETag** can leak existence, requiring careful check ordering and messaging policies.

### 3.6. 503: authorization dependency failure without opening access

Suppose the PDP or PIP times out:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 5

{
  "type": "https://api.example/problems/authorization-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "detail": "Unable to process request right now. Please try again later.",
  "code": "AUTHORIZATION_UNAVAILABLE",
  "requestId": "req-4e92"
}
~~~

**503 fits genuine temporary dependency outages**. For unexpected policy/configuration failures, **500** may be used; uncertain decisions due to missing evidence need distinct internal classification. The invariant is **zero PERMITs when required authorization cannot be verified by PDP/PIP**.

Do not return **403 Permission denied** for every outage if that misleads clients into thinking the user needs to request new permissions. Nor return **200** with data just because "the authorization service is down".

## 4. Response contract: machine-readable and human-safe errors

A solid response separates **HTTP status**, **machine-readable error code**, **public message**, and **internal reason**.

### 4.1. Using Problem Details

Media type **application/problem+json** following Problem Details (RFC 9457) offers familiar fields:

- **type:** identifier for the problem type; need not be a live reachable URL if using a contract-appropriate URI.
- **title:** short, stable summary for the error type.
- **status:** HTTP status matching the actual response status.
- **detail:** safe description for this occurrence.
- **instance:** occurrence identifier when policy uses it; need not be the real URL of the resource.
- **Extension members** such as **code** and **requestId** if defined by the API.

Example:

~~~json
{
  "type": "https://api.example/problems/forbidden",
  "title": "Forbidden",
  "status": 403,
  "detail": "You are not permitted to perform this operation.",
  "code": "ACTION_FORBIDDEN",
  "requestId": "req-1734"
}
~~~

This is a **sample contract**, not a mandate that all applications use this exact JSON. If a project already uses another error envelope, keep it consistent across endpoints and clearly document stable fields.

### 4.2. Machine codes must not leak secrets

Public codes might include:

~~~text
AUTHENTICATION_REQUIRED
INVALID_ACCESS_TOKEN
ACTION_FORBIDDEN
RESOURCE_NOT_FOUND
REQUEST_VALIDATION_FAILED
RESOURCE_VERSION_CONFLICT
RATE_LIMITED
AUTHORIZATION_UNAVAILABLE
INTERNAL_ERROR
~~~

Never put details like these into public codes:

~~~text
OWNER_IS_USR_782
TENANT_SOUTH_SECRET_PAYROLL_EXISTS
DENY_BY_GROUP_EXECUTIVE_FINANCE
USER_HAS_UNPAID_FRAUD_FLAG
PDP_DATABASE_CONNECTION_PASSWORD_INVALID
~~~

**Clients should branch on status and machine code**, never parsing localized prose strings. Messages can be localized; codes must stay stable and versioned under the contract.

### 4.3. Request ID is not an authentication token

**requestId** or **correlationId** lets users report issues and operators locate matching logs. It is not an access token, grants zero permissions, and must never contain PII, secrets, or exploitable internals.

If a client supplies **X-Request-ID**, the server must validate length/characters, prevent injection, and generate an independent server ID when needed. Never trust raw client-supplied strings directly as authoritative audit keys.

## 5. Deny, NotApplicable, Indeterminate, and authentication failures

A policy evaluator may yield distinct states:

| State | Meaning | PEP handling |
| --- | --- | --- |
| **PERMIT** | Policy confirms allowed | Proceed only after obligations are satisfied |
| **DENY** | Policy explicitly denies | Do not execute; 403 or 404 per disclosure policy |
| **NOT_APPLICABLE** | No matching rule / no grant issued | Default deny; 403/404 per contract |
| **INDETERMINATE** | Unable to evaluate reliably | Do not execute; 500/503 or source-appropriate error |
| **UNAUTHENTICATED** | Missing or invalid identity/credentials | Usually 401 on protected HTTP endpoints |
| **RESOURCE_NOT_FOUND** | Authoritative lookup confirms absent object | Usually 404 if existence check applicable |
| **RESOURCE_HIDDEN** | Object may exist yet caller lacks discover right | Usually 404 per disclosure policy |
| **BUSINESS_CONFLICT** | Permitted yet state disallows transition | 409 or 412 per contract |

Avoid collapsing **unknown** into **false** in a way that loses operational visibility. At execution time both mean **no PERMIT**, yet public responses and internal audits should reflect the true **failure nature** when safe.

### 5.1. Authentication errors first, authorization second

Normally the server verifies identity before evaluating grants. An invalid token should not cause the system to load sensitive resource data and return clues for probing objects.

Meanwhile, when an authenticated user lacks permission to **discover** an object, the application may intentionally return **404** even if the resource exists. That is a policy **disclosure decision**, not a database bug.

### 5.2. Do not treat NOT_APPLICABLE as PERMIT

Some systems treat "no deny rule matched" as permission enough. For APIs requiring authorization, that is dangerous:

~~~text
No matching allow rule
  -> NOT_APPLICABLE
  -> PEP must not execute protected action
~~~

**Default deny** demands valid ALLOW evidence, not just the absence of DENY. The exception is an explicitly published **public** API where another policy intentionally permits anonymous access for that action/resource—not because authz checks were forgotten.

### 5.3. Choose 403 vs. 404 based on right to know existence

A helpful rule of thumb:

~~~text
If caller is permitted to discover the object
  yet not allowed to perform the action:
    403 may fit.

If caller is not permitted to know the object exists:
    404 may fit.

If the object truly does not exist:
    404.

If policy/PIP cannot be verified due to error:
    do not execute; classify as 500/503 appropriately,
    never pretend it is a confirmed resource_not_found.
~~~

**Do not treat every 403 as an information leak.** In collaborative apps, knowing a document exists yet lacking edit rights can be normal UX; 403 is more helpful there. The key design question is **how much existence and reason the caller is allowed to know**.

## 6. Preventing resource existence leaks (enumeration)

An API can block reading data yet still leak existence through statuses and error messages.

Example:

~~~text
GET /api/payroll/employee-101 -> 404 "Does not exist"
GET /api/payroll/employee-102 -> 403 "Cannot view profile"
GET /api/payroll/employee-103 -> 404 "Does not exist"
~~~

If the caller must not know whether an employee has a payroll record, returning **403 for ID 102** emits an existence signal. Switching IDs from sequential integers to UUIDs does not solve this if attackers obtain IDs from other sources.

### 6.1. Exploitable signals

| Signal | Example | Risk reduction |
| --- | --- | --- |
| **Differing status** | 403 for existing, 404 for missing | Map hidden objects to 404 per policy |
| **Detailed message** | "HR department's invoice" | Use neutral messages for out-of-scope callers |
| **Differing error code** | RESOURCE_EXISTS_BUT_DENIED | Unify public code for hidden and nonexistent |
| **Response shape** | Hidden object includes `ownerId`, absent does not | Enforce uniform error schema |
| **Differing headers** | ETag, Last-Modified, resource version only when present | Return no protected metadata on error |
| **Timing** | Existing objects trigger many PIP relation lookups, missing exits fast | Keep paths comparable as needed and measure side channels |
| **Cache behavior** | Nonexistent 404 caches differently from hidden 404 | Scope caches by principal/tenant or no-store |
| **Pagination/search** | TotalHits/facets count unauthorized data | Filter results/aggregations by authorization |
| **Detailed validation** | "This invoice is already paid" before authz | Never expose business state prior to permission check |
| **Resource links** | DENY response still includes file/preview URL | Issue no protected links prior to PERMIT |

The goal is **minimizing signals about objects the caller cannot discover**. One need not claim perfect **constant-time** execution across networks, caches, databases, and policy engines. Yet you must test obvious discrepancies and avoid intentionally emitting unneeded data.

### 6.2. 404 for hidden and nonexistent must be consistent enough

For callers barred from discovery, both cases should share **status, body, and public error code** per contract:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example/problems/resource-not-found",
  "title": "Not Found",
  "status": 404,
  "code": "RESOURCE_NOT_FOUND",
  "detail": "Resource not found.",
  "requestId": "req-random"
}
~~~

**requestId** naturally differs per request; that difference must not encode "row existed vs. not". Internal audits can still record **denied_hidden** or **truly_missing** when confirmed by trusted data sources.

### 6.3. Avoid user/account enumeration leaks

Although this lesson focuses on object API authorization, the same rules apply to **user.invite**, **password.reset.request**, and **organization.member.lookup**:

- Never tell an unauthorized actor "this email has an account in another tenant".
- Avoid obvious differences between "user does not exist" and "user exists yet cannot be invited" unless the flow permits user lookup.
- Apply rate limiting, audit probing attempts, and enforce anti-abuse controls.

A password reset flow can return neutral copy like **"If the account is eligible, instructions will be sent"** per policy. However, email dispatch logic, rate limiting, and anti-abuse controls still need hardening; neutral copy alone does not solve everything.

### 6.4. Ordering validation and authorization

No single order fits every API. You can validate **request syntax, payload size, and token validity** before loading resources to protect infrastructure. Yet never validate **secret business state** and return detailed errors before checking whether the caller is allowed to know it.

Wrong example:

~~~text
Request DELETE /invoices/inv-81
  -> load invoice
  -> if invoice.paid return 409 "Invoice already paid"
  -> check delete permission

Unauthorized caller still infers invoice state.
~~~

Better design:

~~~text
Authenticate
  -> parse request safely
  -> resolve trusted minimal resource metadata
  -> evaluate discover/action permission
  -> if hidden: generic 404
  -> if missing action grant yet object discoverable: 403
  -> if PERMIT: check business preconditions
  -> if conflict: 409/412 with disclosable details
  -> execute action or return error
~~~

Note: for **read** and **discover**, some policies grant read without defining a separate discover permission. Establish a **consistent disclosure decision** for that endpoint without accidentally blocking valid users.

## 7. API scenario and error messaging table

Suppose a document system has tenants **north** and **south**. User An belongs to north, permitted to read **doc-81** yet not edit it; **doc-82** is in north outside An's ACL; **doc-s-99** belongs to south.

| Request | Verified condition | Response direction | What must not happen |
| --- | --- | --- | --- |
| An GETs doc-81 | Holds `document.read` grant | 200 with permitted projection | Return no out-of-scope fields |
| Missing token GET doc-81 | Missing authentication | 401 | Do not resolve/leak owner/tenant |
| Expired token | Invalid authentication | 401 | Never say "you lack role" when unauthenticated |
| An PATCHes doc-81 | Has discover/read, lacks update | 403 | Never update before returning error |
| An GETs doc-82 | Lacks discover/read | 404 if policy hides existence | Leak no title/owner of doc-82 |
| An GETs doc-s-99 | Lacks tenant/resource access | 404 if policy hides existence | Expose no south tenant |
| An GETs nonexistent ID | Source confirms missing | 404 | Differ publicly from hidden objects |
| An PUTs doc-81, version changed | Has update permission, stale precondition | 412/409 per contract | Expose no unauthorized current version |
| An DELETEs doc-81, legal hold | Has delete permission yet policy blocks | 403 or defined business-rule response | Do not delete; hide hold reason if restricted |
| PIP membership timeout | Unable to evaluate reliably | 503 for temporary outage | Never fall back to PERMIT |
| Role/grant has no rule | NOT_APPLICABLE | 403/404 | Never default-allow |
| API needs MFA yet no step-up | Authenticated, lacks ABAC condition | 403 or designed step-up flow | Never treat missing MFA as PERMIT |
| Malformed payload | Invalid request structure | 400 | Never parse SQL or execute action |
| Too many requests | Rate limit | 429 | Never treat rate limits as authorization |
| Worker batch contains out-of-scope object | One item DENIED | Reject batch or partial per contract | Never silently export forbidden item |

**The table assumes an explicit discover right.** An API may give different feedback to users allowed to know an object exists vs. those barred from knowing. Verify that the choice is **backed by policy, consistent, and leaks zero unauthorized data**.

### 7.1. When MFA step-up is needed

Some systems use **MFA_REQUIRED** or an interactive challenge for stronger verification. In standard bearer-token APIs, avoid issuing a 401 implying the access token itself is invalid if the token is valid yet **lacks the authentication assurance level for the action**.

You can use a **403** contract with machine code **STEP_UP_REQUIRED**, or a challenge aligned with your chosen identity standard/system, including safe metadata for the client to initiate step-up.

**MFA is an additional authorization condition, not proof the user holds permissions on every object.** After step-up, tenant, ACL/role, and resource still require checking.

### 7.2. When policy denies due to legal hold or separation of duties

Suppose an owner holds `invoice.delete`, yet the invoice is under legal hold. Denying remains a refusal to execute the action due to a **mandatory condition**, not a "broken API".

If the user is permitted to know the document is under legal hold, responses may include code **DELETE_BLOCKED_BY_RETENTION** and contact instructions. If not, return **ACTION_FORBIDDEN** or **RESOURCE_NOT_FOUND** per disclosure policy.

Similarly, an actor trying to approve their own transaction may hit SoD DENY. Never dump the identities of all approvers or internal groups just to explain the error.

### 7.3. When a resource moves tenant or changes owner

A previously cached PERMIT may become invalid when a document moves projects/tenants or owner/grants are revoked. If an API receives a stale version, never return **409** before checking current permissions.

The order and detail level depend on **what the caller is permitted to know right now**, not what they knew when they saved the ID.

## 8. API error responses and multi-tenant systems

Multi-tenant APIs must take extra care with error bodies.

An endpoint:

~~~http
GET /api/tenants/north/files/file-s-99
X-Tenant-Id: north
Authorization: Bearer <north-token>
~~~

while **file-s-99** actually belongs to south. A flawed response:

~~~json
{
  "status": 403,
  "error": "File belongs to south; contact tenant owner usr-900"
}
~~~

leaks unauthorized tenant details.

A better response when the **file must not be discovered**:

~~~json
{
  "type": "https://api.example/problems/resource-not-found",
  "title": "Not Found",
  "status": 404,
  "code": "RESOURCE_NOT_FOUND",
  "detail": "Resource not found.",
  "requestId": "req-1d31"
}
~~~

The server must take the **file's tenant from an authoritative source**, never trusting `X-Tenant-Id` or the path tenant to assume the resource belongs to north.

### 8.1. Random IDs do not solve enumeration via errors

Even hard-to-guess UUIDv4s can leak via logs, search, notifications, share links, or other users. **Once an attacker has a valid ID**, any discrepancy between hidden and nonexistent responses leaks extra information.

The goal is not **hiding URLs from guessing**, but **protecting them even when the ID is known**.

### 8.2. The hazard of "403 = resource definitely exists"

If an API always returns 403 for existing out-of-tenant objects, callers can use responses as an oracle checking whether known IDs exist in the system.

Choosing 404 to hide existence is a supporting measure. **If the PEP still allows reading objects whenever IDs are known**, returning 404 elsewhere fixes nothing; full authorization checks on the backend are mandatory.

## 9. Differences between public errors and internal data

Developers, support, and security teams need exact reasons to investigate, while unauthorized clients need only know the request cannot proceed.

### 9.1. Separating two information tiers

| Information | Public response | Authorized internal audit/log |
| --- | --- | --- |
| HTTP status | Yes | Yes |
| Stable error code | Yes, safe abstraction level | Yes, paired with internal reason |
| Human-readable message | Yes, secret-free | May include bounded technical context |
| requestId | Yes | Yes |
| principalId | Usually unnecessary | Yes, from identity layer |
| actor tenant/resource tenant | Only if caller may know | Yes, per log and privacy policies |
| action and resource type | Possibly when safe | Yes |
| resource owner/group/role path | Not by default | Only in restricted audits when needed |
| policyVersion/decision reason | Usually no details | Often needed for reproduction |
| PIP/PDP error details | No | Sanitized technical reason |
| JWT, refresh token, secret, private key | No | **Never log raw secrets** |
| SQL queries, stack traces | No | Scrubbed and access-restricted internal logs |
| execution outcome | Necessary notice | Must separate authorized vs. committed |

### 9.2. Example two records for the same event

Public:

~~~json
{
  "type": "https://api.example/problems/resource-not-found",
  "title": "Not Found",
  "status": 404,
  "detail": "Resource not found.",
  "code": "RESOURCE_NOT_FOUND",
  "requestId": "req-81ca"
}
~~~

Internal audit:

~~~json
{
  "eventId": "audit-714",
  "requestId": "req-81ca",
  "actorPrincipalId": "usr-an",
  "action": "document.read_summary",
  "resourceType": "document",
  "resourceReference": "doc-s-99",
  "actorTenantId": "north",
  "resourceTenantId": "south",
  "policyVersion": "document-policy-v12",
  "decision": "DENY",
  "internalReason": "cross_tenant_no_grant",
  "publicStatus": 404,
  "publicCode": "RESOURCE_NOT_FOUND",
  "enforcementOutcome": "blocked",
  "executionOutcome": "not_started"
}
~~~

**Public 404 and internal DENY do not contradict**: one serves the non-disclosure policy, the other serves access auditing. Yet audits also contain sensitive metadata, requiring tenant partitioning, retention, restricted access, and zero secret logging.

### 9.3. Never return raw exception messages

Wrong:

~~~typescript
// WRONG: exposes internals and potentially policy/DB structure.
catch (error) {
  response.status(500).json({
    message: String(error),
    stack: error.stack
  });
}
~~~

Right in principle:

~~~text
internal error:
  classify cause
  -> choose sanitized public status/code
  -> log safe diagnostic with requestId
  -> no protected side effect after failed authz
  -> send stable error envelope without stack/secret
~~~

Never treat **"hiding stack traces"** as enough. Failures along the data path might still emit partial protected bodies or stream files before permission checks; enforce early.

## 10. Error codes must stay consistent across API layers

An API request may traverse **gateway → authn middleware → authorization PEP → business service → database → asynchronous worker**. If each layer returns a different error format, clients handle failures inconsistently.

A contract should define:

- **Mapping table:** internal authn/authz/resource/business states → HTTP status and public code.
- **Mapping owner:** where sufficient decision evidence resides, typically the API/PEP layer or a centralized exception mapper.
- **Unified requestId:** across gateway, API, policy engine, and audit.
- **No dropped state:** a denied decision must never become HTTP 200 because middleware returned a default object.
- **Consistent error schema:** which fields exist, which are optional, and how localization works.
- **Security headers:** cache control, auth challenges, and CORS per contract.
- **Versioning:** changes to machine codes/statuses reviewed like API contract changes.
- **End-to-end tests:** covering REST, GraphQL, batch, workers, and legacy API versions.

### 10.1. Do not let the gateway return out-of-scope details

A gateway may verify tokens and block routes by coarse scope, yet **does not always know object owners, tenants, ACLs, or ABAC context**.

If the gateway returns 403 before loading the object, that may be a valid denial under coarse rules. However, **gateway forwarding** does not mean the business service may return protected data; the resource-level PEP must still check real permissions.

### 10.2. CORS and security headers do not replace authorization

CORS only governs how browsers may read cross-origin responses; it never stops attackers from sending non-browser HTTP requests. Never treat CORS as proof of authorization.

Important headers depending on scenario:

| Header | When to consider | Notes |
| --- | --- | --- |
| **WWW-Authenticate** | 401 using HTTP auth scheme | Never expose raw tokens or sensitive info |
| **Cache-Control: no-store** | Responses bound to identity, permissions, or sensitive metadata | Prevents accidental public caching |
| **Vary** | Header-dependent caching when intentionally enabled | Does not replace per-user authorization |
| **Retry-After** | 429 or 503 with useful retry interval | Avoid causing unbounded client retries |
| **Content-Type: application/problem+json** | Using Problem Details | Status/body must match |
| **X-Request-ID** | Correlate audit/debug | Server-validated or generated, not treated as a secret |

**Error bodies, even when "only errors", can still carry sensitive metadata**, so caching and cross-origin exposure require the same scrutiny as data responses.

## 11. TypeScript: mapping authorization failures to public responses

A common flaw is letting every route decide statuses/messages with scattered `if` statements. Use a **unified error mapper contract**, yet never let the mapper grant rights or trust client-supplied error reasons.

### 11.1. Classifying internal vs. public errors

~~~typescript
type PublicErrorCode =
  | "AUTHENTICATION_REQUIRED"
  | "INVALID_ACCESS_TOKEN"
  | "ACTION_FORBIDDEN"
  | "RESOURCE_NOT_FOUND"
  | "REQUEST_VALIDATION_FAILED"
  | "RESOURCE_VERSION_CONFLICT"
  | "RATE_LIMITED"
  | "AUTHORIZATION_UNAVAILABLE"
  | "INTERNAL_ERROR";

type PublicProblem = {
  type: string;
  title: string;
  status: number;
  detail: string;
  code: PublicErrorCode;
  requestId: string;
};

type HttpErrorResponse = {
  status: number;
  headers: Record<string, string>;
  body: PublicProblem;
};

type RejectReason =
  | "missing_authentication"
  | "invalid_authentication"
  | "permission_denied_visible"
  | "resource_hidden"
  | "resource_missing"
  | "bad_request"
  | "version_conflict"
  | "rate_limited"
  | "authorization_unavailable"
  | "unexpected_error";

const BASE = "https://api.example/problems/";

function problem(
  reason: RejectReason,
  requestId: string
): HttpErrorResponse {
  const commonHeaders: Record<string, string> = {
    "Content-Type": "application/problem+json",
    "Cache-Control": "no-store"
  };

  const table: Record<
    RejectReason,
    Pick<PublicProblem, "type" | "title" | "status" | "detail" | "code">
  > = {
    missing_authentication: {
      type: BASE + "authentication-required",
      title: "Authentication required",
      status: 401,
      detail: "Sign-in is required to perform this request.",
      code: "AUTHENTICATION_REQUIRED"
    },
    invalid_authentication: {
      type: BASE + "invalid-access-token",
      title: "Authentication failed",
      status: 401,
      detail: "Session or token is invalid or expired.",
      code: "INVALID_ACCESS_TOKEN"
    },
    permission_denied_visible: {
      type: BASE + "action-forbidden",
      title: "Forbidden",
      status: 403,
      detail: "You are not permitted to perform this operation.",
      code: "ACTION_FORBIDDEN"
    },
    resource_hidden: {
      type: BASE + "resource-not-found",
      title: "Not Found",
      status: 404,
      detail: "Resource not found.",
      code: "RESOURCE_NOT_FOUND"
    },
    resource_missing: {
      type: BASE + "resource-not-found",
      title: "Not Found",
      status: 404,
      detail: "Resource not found.",
      code: "RESOURCE_NOT_FOUND"
    },
    bad_request: {
      type: BASE + "invalid-request",
      title: "Invalid request",
      status: 400,
      detail: "Invalid request.",
      code: "REQUEST_VALIDATION_FAILED"
    },
    version_conflict: {
      type: BASE + "resource-version-conflict",
      title: "Conflict",
      status: 409,
      detail: "Resource changed. Please reload and try again.",
      code: "RESOURCE_VERSION_CONFLICT"
    },
    rate_limited: {
      type: BASE + "rate-limited",
      title: "Too Many Requests",
      status: 429,
      detail: "Too many requests. Please try again later.",
      code: "RATE_LIMITED"
    },
    authorization_unavailable: {
      type: BASE + "authorization-unavailable",
      title: "Service temporarily unavailable",
      status: 503,
      detail: "Unable to process request right now. Please try again later.",
      code: "AUTHORIZATION_UNAVAILABLE"
    },
    unexpected_error: {
      type: BASE + "internal-error",
      title: "Internal Server Error",
      status: 500,
      detail: "An error occurred. Please try again later.",
      code: "INTERNAL_ERROR"
    }
  };

  const selected = table[reason];
  const headers = { ...commonHeaders };

  if (
    reason === "missing_authentication" ||
    reason === "invalid_authentication"
  ) {
    // Example only for APIs using the HTTP Bearer scheme.
    headers["WWW-Authenticate"] = 'Bearer realm="api"';
  }

  return {
    status: selected.status,
    headers,
    body: { ...selected, requestId }
  };
}
~~~

### 11.2. What is guaranteed?

- **resource_hidden** and **resource_missing** share the exact same status, type, code, title, and detail.
- Responses contain no policy paths, owners, tenants of hidden objects, or grant lists.
- **401** includes `WWW-Authenticate` appropriate for a Bearer API example.
- HTTP status and `body.status` come from one table so they stay synchronized.
- **Cache-Control: no-store** lowers the risk of sharing identity-bound error responses.
- **Request ID** is attached to correlate with internal logs.

### 11.3. Limitations of the mapper

1. Never let clients send `reason='resource_hidden'` to steer permissions. Reasons must come from verified identity, PDP, resource store, and business layers.
2. **409** handles state/version conflicts per contract; for HTTP **If-Match**, add **412 Precondition Failed**. Do not map every version error to 409.
3. **400** illustrates invalid requests; projects may use 422 for semantically appropriate validation errors.
4. For standard Bearer token errors, apps may add `error="invalid_token"` to `WWW-Authenticate` per supported profile, without exposing raw tokens or claim contents.
5. When 503/429 carries a retry policy, add **Retry-After**; avoid forcing every client to retry automatically.
6. The mapper does not audit, validate principals, or execute authorization on its own.
7. **type URIs** and error codes use illustrative namespaces; production needs application-governed contracts/URIs.
8. Not every HTTP endpoint returns a JSON body: **HEAD**, redirects, streaming, and GraphQL/gRPC have their own conventions. Preserve semantics instead of forcing identical bodies.
9. Unexpected errors may be bugs or dependency failures; classify accurately from infrastructure without sending stack traces to clients.
10. Identical response formatting **does not protect against timing side channels** or bad caching by itself.

## 12. TypeScript: PEP reading a document and choosing 403 vs. 404

The next example models `document.read_summary` and a `document.discover` permission. Policy assumes **if the user is permitted to read, data returns directly**, whereas when read is not Permitted, discover permission determines whether the public response is 403 or 404.

### 12.1. Trust boundaries and dependencies

~~~typescript
type Decision =
  | "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

type VerifiedPrincipal = {
  id: string;
  activeTenantId: string;
  active: boolean;
};

type DocumentMetadata = {
  id: string;
  tenantId: string;
  projectId: string;
  deleted: boolean;
  version: number;
};

type DocumentSummary = {
  id: string;
  title: string;
  updatedAt: string;
};

type AuthenticationResult =
  | { kind: "valid"; principal: VerifiedPrincipal }
  | { kind: "missing" }
  | { kind: "invalid" };

type LookupResult =
  | { kind: "found"; document: DocumentMetadata }
  | { kind: "not_found" }
  | { kind: "unavailable" };

type ProjectionResult =
  | { kind: "ok"; view: DocumentSummary }
  | { kind: "stale" }
  | { kind: "unavailable" };

interface TrustedAuthn {
  authenticate(): Promise<AuthenticationResult>;
}

interface TrustedResourceStore {
  findDocumentById(id: string): Promise<LookupResult>;
  readSummary(
    id: string, tenantId: string, expectedVersion: number
  ): Promise<ProjectionResult>;
}

interface TrustedPDP {
  check(
    principal: VerifiedPrincipal,
    action: "document.read_summary" | "document.discover",
    resource: DocumentMetadata
  ): Promise<Decision>;
}

interface TrustedAudit {
  record(event: {
    requestId: string;
    principalId: string;
    action: string;
    resourceId?: string;
    resourceTenantId?: string;
    decision: string;
    publicStatus: number;
    enforcementOutcome: "blocked" | "allowed";
  }): Promise<void>;
}

type HttpSuccess = {
  status: 200;
  headers: Record<string, string>;
  body: DocumentSummary;
};

type HttpResult = HttpSuccess | HttpErrorResponse;
~~~

**Trusted** is a design contract, not a TypeScript proof. Adapters must actually derive principals from tokens/sessions, metadata from databases, policies from authoritative PDPs, and audits in protected sinks.

### 12.2. Controller

~~~typescript
async function readDocument(
  requestedId: string,
  requestId: string,
  authn: TrustedAuthn,
  store: TrustedResourceStore,
  pdp: TrustedPDP,
  audit: TrustedAudit
): Promise<HttpResult> {
  const authentication = await authn.authenticate();

  if (authentication.kind === "missing") {
    return problem("missing_authentication", requestId);
  }
  if (authentication.kind === "invalid") {
    return problem("invalid_authentication", requestId);
  }

  const principal = authentication.principal;
  if (!principal.active) {
    return problem("permission_denied_visible", requestId);
  }

  // Validates only ID length/format; not authorization.
  if (!/^[A-Za-z0-9_-]{1,128}$/.test(requestedId)) {
    return problem("bad_request", requestId);
  }

  const lookup = await store.findDocumentById(requestedId);

  if (lookup.kind === "unavailable") {
    return problem("authorization_unavailable", requestId);
  }
  if (lookup.kind === "not_found") {
    return problem("resource_missing", requestId);
  }

  const resource = lookup.document;

  // Sample policy: never expose another tenant's objects.
  if (resource.tenantId !== principal.activeTenantId) {
    await audit.record({
      requestId,
      principalId: principal.id,
      action: "document.read_summary",
      resourceId: resource.id,
      resourceTenantId: resource.tenantId,
      decision: "DENY_CROSS_TENANT",
      publicStatus: 404,
      enforcementOutcome: "blocked"
    });
    return problem("resource_hidden", requestId);
  }

  const readDecision = await pdp.check(
    principal, "document.read_summary", resource
  );

  if (readDecision === "INDETERMINATE") {
    return problem("authorization_unavailable", requestId);
  }

  if (readDecision !== "PERMIT") {
    // Ask discover permission only after read is not granted.
    const discoverDecision = await pdp.check(
      principal, "document.discover", resource
    );

    if (discoverDecision === "INDETERMINATE") {
      return problem("authorization_unavailable", requestId);
    }

    const canDiscover = discoverDecision === "PERMIT";
    const error = problem(
      canDiscover ? "permission_denied_visible" : "resource_hidden",
      requestId
    );

    await audit.record({
      requestId,
      principalId: principal.id,
      action: "document.read_summary",
      resourceId: resource.id,
      resourceTenantId: resource.tenantId,
      decision: readDecision,
      publicStatus: error.status,
      enforcementOutcome: "blocked"
    });
    return error;
  }

  const projection = await store.readSummary(
    resource.id, resource.tenantId, resource.version
  );

  if (projection.kind === "unavailable") {
    return problem("authorization_unavailable", requestId);
  }
  if (projection.kind === "stale") {
    return problem("version_conflict", requestId);
  }

  await audit.record({
    requestId,
    principalId: principal.id,
    action: "document.read_summary",
    resourceId: resource.id,
    resourceTenantId: resource.tenantId,
    decision: "PERMIT",
    publicStatus: 200,
    enforcementOutcome: "allowed"
  });

  return {
    status: 200,
    headers: { "Cache-Control": "no-store" },
    body: projection.view
  };
}
~~~

### 12.3. Safety interpretation of the example

**This is illustrative code, not a full production adapter.** Invariants to maintain:

1. **Authentication** executes before resources are exposed to clients. Never trust principalId or tenantId from bodies/headers.
2. **findDocumentById** retrieves only minimal server metadata; the client sees no content until PDP returns PERMIT.
3. **Cross-tenant 404** is an illustrative policy choice. If a product supports approved cross-tenant sharing, never hardcode rejecting all cross-tenant access; use trusted relations/delegations.
4. **Read PERMIT** suffices to return the modeled projection; when read is not PERMIT, **discover PERMIT** allows saying "Forbidden" without disclosing content.
5. **Discover INDETERMINATE** must not be treated as confirmed hidden; API does not execute and returns 503 here.
6. **Missing object and hidden object** map to the same public 404. To curb deeper enumeration, also inspect latency, headers, and caching.
7. **Projection.stale** shows the resource changed between reading metadata and loading the projection. Returning 409 is an illustrative choice for an authorized caller; code must ensure the projection never emits out-of-scope data.
8. **Resource version does not replace grant/policy revision**. If membership or ACL changes, defined freshness/consistency rules are required.
9. **Audits** in the example cover several main paths, yet production needs full auditing for authn failures, PDP outages, not-found, conflicts, and execution outcomes per policy while protecting logs.
10. **Audit failures** can reject Promises. The system needs safe global error handling; if auditing is a mandatory obligation, never silently drop audits and still return protected data.
11. **PDP/store exceptions** must pass through server sanitization handlers. Never catch errors and default to PERMIT, and never expose exception messages externally.
12. **DocumentSummary** contains only allowed fields. If a sensitive field is added to the DB model, never serialize it automatically into the view.
13. **RequestId** must be generated/validated at a trusted point, containing no PII or tokens.
14. **Active principal** and grant/tenant membership must have real policies, not just stale token booleans.
15. **HTTP status 409** applies only to data conflicts after disclosure is permitted; for HTTP conditional **If-Match**, use 412 semantics properly.
16. **PEP** must live in the real route/handler, not a helper called solely from one UI screen.

### 12.4. Error and decision flow

~~~mermaid
flowchart TD
    A["Client request"] --> B{"Valid Authn?"}
    B -->|"No"| C["401 + appropriate challenge"]
    B -->|"Yes"| D["Validate input, resolve real object"]
    D --> E{"PIP/resource store available?"}
    E -->|"No"| F["503/500, fail closed"]
    E -->|"Yes"| G{"Object exists?"}
    G -->|"No"| H["Generic 404"]
    G -->|"Yes"| I["PDP: action permission"]
    I -->|"INDETERMINATE"| F
    I -->|"PERMIT"| J["Safe projection/action + audit"]
    I -->|"DENY/NOT_APPLICABLE"| K["PDP: discover policy"]
    K -->|"PERMIT"| L["Generic 403"]
    K -->|"DENY/NOT_APPLICABLE"| H
    K -->|"INDETERMINATE"| F
~~~

The diagram focuses on reading a single object. For **writes**, add transactions/conditional updates, version checks, field permissions, SoD, ABAC, and execution-outcome audits.

## 13. PostgreSQL: blocking at data queries and keeping responses safe

Illustrative schema:

~~~text
documents(
  id, tenant_id, project_id, title, private_note,
  owner_user_id, deleted_at, version
)

tenant_memberships(
  tenant_id, user_id, active
)

document_grants(
  tenant_id, document_id, principal_id,
  action, active, expires_at
)
~~~

A scoped document-summary query:

~~~sql
-- $1: requested document ID
-- $2: verified principal ID
-- $3: verified active tenant ID
SELECT d.id, d.title, d.version
FROM documents AS d
WHERE d.id = $1
  AND d.tenant_id = $3
  AND d.deleted_at IS NULL
  AND EXISTS (
    SELECT 1 FROM tenant_memberships AS tm
    WHERE tm.tenant_id = d.tenant_id
      AND tm.user_id = $2
      AND tm.active = TRUE
  )
  AND (
    d.owner_user_id = $2
    OR EXISTS (
      SELECT 1
      FROM document_grants AS g
      WHERE g.tenant_id = d.tenant_id
        AND g.document_id = d.id
        AND g.principal_id = $2
        AND g.action = 'document.read_summary'
        AND g.active = TRUE
        AND (
          g.expires_at IS NULL
          OR g.expires_at > CURRENT_TIMESTAMP
        )
    )
  );
~~~

**Zero rows returned** can mean several things:

- Document does not exist.
- Document is in another tenant.
- Principal lacks membership or ACL.
- Document was soft-deleted.
- Grant expired.

The API must not conclude "zero rows = document definitely does not exist" and record that in audits requiring exact provenance. Yet if disclosure policy prescribes **public 404** for all of those cases, a scoped query like this can be useful.

**SQL limitations:** it models only owner/direct grants, omitting full role hierarchies, groups, ReBAC, ABAC, explicit denies, legal holds, or cross-tenant sharing. Never use this query as a general-purpose policy engine.

### 13.1. Zero rows from a query does not mean PDP outage, and vice versa

If the database/PIP **times out, drops connections, or throws query exceptions**, never turn the exception into an empty list and return **404 as if confirming nonexistence**. That is **unknown/unavailable**—fail closed and expose an appropriate technical error without leaking DB internals.

### 13.2. Never return current version when unauthorized to know

An UPDATE returning **0 rows** can result from version mismatch, tenant mismatch, missing permissions, deletion, or missing row. If a layer blindly returns:

~~~json
{
  "code": "VERSION_CONFLICT",
  "currentVersion": 27,
  "currentOwner": "finance-chief"
}
~~~

before checking disclosure/authorization, the response leaks the resource. Return conflict details only when the caller is permitted to know current state and policy allows it.

### 13.3. RLS is defense in depth, not the public status chooser

PostgreSQL Row-Level Security can restrict rows under trusted tenant/principal context. Yet RLS cannot know whether the API should return **403, 404, or 503**; that belongs to the application/PEP layer.

Audit database roles that can bypass RLS, ensure safe session contexts, and verify the app does not run as superuser on normal requests. Never treat zero rows returned under RLS as proof that the user "never had any resources".

## 14. GraphQL, gRPC, and protocols not using HTTP errors identically

Not every API uses REST responses with one HTTP status per business operation. Yet the authorization invariant **remains identical**: return data and execute actions only on a valid PERMIT.

### 14.1. GraphQL: HTTP 200 does not mean access succeeded

A GraphQL endpoint may return HTTP 200 with **errors** and null/partial **data**. Depending on version/spec and request handling, errors may also use other HTTP statuses.

Field-level error example:

~~~json
{
  "data": {
    "document": {
      "id": "doc-81",
      "title": "Project Alpha",
      "owner": null
    }
  },
  "errors": [
    {
      "message": "Cannot access the requested field.",
      "path": ["document", "owner"],
      "extensions": {
        "code": "ACTION_FORBIDDEN",
        "requestId": "req-4ac0"
      }
    }
  ]
}
~~~

This pattern is **safe only if the caller is permitted to know `document.id/title` and that the `owner` field exists in the schema/query**. If the caller must not discover the document at all, never return id/title or path details disclosing the object.

Requirements:

- **Resolvers for every object/field** must enforce corresponding permissions; top-level guards do not automatically secure all relations.
- **`data`** must never contain protected fields when **`errors`** reports missing permissions.
- **`extensions`** must never leak raw PDP traces, owner/group IDs, or stack traces to clients.
- With partial data, clients must handle null/permission errors cleanly rather than mistaking partial success for "all data loaded".
- If unauthenticated, an HTTP gateway layer may return 401 before resolvers; align this with your GraphQL contract.
- GraphQL query aliases/fragments must never alter authorization decisions based on principal/action/resource.

For instance, an **approvePayment** mutation must never return **200 + data.approvePayment.success=true** on PDP DENY while merely attaching a warning in `errors`. Business outcomes must match real enforcement.

### 14.2. gRPC status codes

In gRPC, status codes commonly carry these meanings:

| gRPC code | Scenario | Typical HTTP counterpart |
| --- | --- | --- |
| **UNAUTHENTICATED** | Missing/invalid identity credentials | 401 |
| **PERMISSION_DENIED** | Valid identity lacking permission | 403 |
| **NOT_FOUND** | Resource missing or hidden | 404 |
| **INVALID_ARGUMENT** | Schema-invalid request | 400 |
| **FAILED_PRECONDITION** | State fails business preconditions | 409/412 per contract, do not map mechanically |
| **ABORTED** | Transaction conflict/retry per semantics | Usually conflict group; understand gRPC semantics |
| **RESOURCE_EXHAUSTED** | Quota/rate limit | 429 |
| **UNAVAILABLE** | Dependency temporarily unavailable | 503 |
| **INTERNAL** | Internal error | 500 |

This is a **semantic guidance table**, not a mandatory 1–1 conversion. gRPC has its own statuses and metadata/trailers; ensure public error payloads are scrubbed and debug details never leak.

### 14.3. REST, GraphQL, and gRPC must enforce consistent policies

For the same actor, action, resource, and context:

~~~text
REST PATCH /documents/doc-81
GraphQL mutation updateDocument(id: "doc-81")
gRPC DocumentService.UpdateDocument(doc-81)
~~~

must enforce **the exact same business permission constraints**, even though protocol error representations differ.

Never let GraphQL/gRPC bypass checks merely because only REST middleware implemented permission checks and error formatting.

## 15. Batch and bulk APIs: one error or many errors?

A bulk request can touch multiple objects:

~~~http
POST /api/documents/export
Authorization: Bearer <verified-token>
Content-Type: application/json

{
  "documentIds": ["doc-A", "doc-B", "doc-s-99"]
}
~~~

Suppose the principal may export doc-A, cannot export doc-B, and doc-s-99 belongs to another tenant.

### 15.1. All-or-nothing contract

If the API requires the entire batch to be valid:

~~~text
If any item does not receive PERMIT
  -> export no items
  -> return generic error code: BATCH_NOT_AUTHORIZED
  -> never disclose hidden items if caller lacks discover right
~~~

Example:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example/problems/batch-forbidden",
  "title": "Forbidden",
  "status": 403,
  "code": "BATCH_NOT_AUTHORIZED",
  "detail": "Unable to execute request on the selected resource set.",
  "requestId": "req-317e"
}
~~~

**403 here is a batch-contract choice**; if IDs are hidden and policy forbids disclosing existence, design responses so ID lists, item counts, or differing statuses do not become an oracle.

### 15.2. Partial success contract

If the API processes each item independently:

~~~json
{
  "requestId": "req-317e",
  "results": [
    {
      "clientReference": "line-1",
      "status": "completed"
    },
    {
      "clientReference": "line-2",
      "status": "not_processed"
    },
    {
      "clientReference": "line-3",
      "status": "not_processed"
    }
  ]
}
~~~

Here **clientReference** is a caller-supplied label for correlation, not proof any object exists. An API may return per-item HTTP-like codes or 207 Multi-Status if intended by contract, though **207 is not mandatory**. Clearly define whole-request statuses and per-item semantics.

If policy prohibits disclosing existence, both **missing and hidden** should share equivalent public error codes. Never return name, owner, title, or tenant of a DENIED item.

### 15.3. Never check only the first item and assume for the batch

A PERMIT on doc-A **does not cover doc-B**. Check **document.export** permission per object and field, and preserve all-or-nothing when consistent transactions or file exports require it.

Even if all items were valid at enqueue time, workers later must follow a **scoped/time-bounded locked delegation** or re-check current permissions per contract—never using a global service principal to export unauthorized items.

## 16. Async tasks: 202 Accepted is not a permanent PERMIT

An API may accept a job:

~~~http
POST /api/reports/export HTTP/1.1
Authorization: Bearer <verified-token>
Content-Type: application/json

{"reportId":"report-81"}
~~~

and reply:

~~~http
HTTP/1.1 202 Accepted
Location: /api/jobs/job-971

{
  "jobId": "job-971",
  "status": "queued"
}
~~~

**202 only means the request was accepted for processing per contract**, not that export completed or that the user may read the output at any future time.

Separate:

1. **Permission enqueue:** does the actor have `report.export` on report-81 in the right tenant and scope?
2. **Permission execute:** worker reauthorizes at run time or relies on a narrowed, time-bounded/revocable delegated grant.
3. **Permission job.status.read:** may the caller know job-971 exists and read its status?
4. **Permission result.download:** may the caller read the output file and its fields?
5. **Execution outcome:** did the job run, get DENIED, hit a dependency failure, conflict, or succeed?

### 16.1. Errors in job status APIs

Never return:

~~~json
{
  "jobId": "job-971",
  "error": "Export denied: report is in south and owner is cfo-918",
  "internalSql": "SELECT * FROM sensitive_report ..."
}
~~~

to a caller lacking permission to view the report/job.

An appropriate public response might be:

~~~json
{
  "jobId": "job-971",
  "status": "failed",
  "error": {
    "code": "EXPORT_NOT_COMPLETED",
    "message": "Unable to complete task.",
    "requestId": "job-req-188"
  }
}
~~~

provided **the caller is allowed to know the job exists and view its status**. Otherwise the status endpoint must return **404/403 per policy**. Only internal audits record specific reasons like `delegated_scope_revoked`.

### 16.2. Job retries must not exceed permissions

Suppose a job was queued while the user held permission yet revoked before the worker ran. Never use an endlessly cached PERMIT. Workers must follow execution-time re-checking or valid locked delegated authorization policies, with auditing.

Worker error codes should map onto **job state** and the error contract; never pass raw worker exceptions straight into public responses.

## 17. Retries, caching, and proper client-side error handling

An API with accurate responses can still suffer abuse, overload, or duplicate side effects if clients retry improperly.

### 17.1. Guidance for clients

| Status/error | How clients should generally respond | Avoid |
| --- | --- | --- |
| **401** | Route user to auth flow; refresh per contract with retry limits | Infinite refresh loops |
| **403** | Show missing permission or access-request path if supported | Blindly retrying with unchanged privileges |
| **404** | Show neutral "not found / no access" message | Concluding the object was definitely deleted |
| **409** | Reload state if permitted, resolve conflict | Resubmitting mutation blindly |
| **412** | Refresh ETag/version precondition per contract | Dropping If-Match and overwriting |
| **422/400** | Fix input per safe field validation | Retrying identical invalid payloads |
| **429** | Back off per `Retry-After` if present | Bursting additional requests |
| **503** | Bounded retries with backoff/jitter when appropriate | Repeating financial actions without idempotency |
| **500** | Report error, save requestId, handle by action type | Blindly auto-retrying all POSTs indefinitely |

**Clients have no right to infer "404 definitely does not exist."** 404 may be deliberately hiding existence per policy.

### 17.2. Mutation retries require idempotency or clear state

For money transfers, order creation, or permission updates, timeouts can happen **after the transaction committed yet before the response reached the client**.

If the client auto-retries, duplicate actions occur. Design **idempotency keys**, transaction IDs, or authorized state-lookup endpoints. A **503/500** response does not prove a mutation did not occur unless the system contract guarantees it.

### 17.3. Never cache errors by ID alone

Wrong:

~~~text
cache["doc-81:GET"] = 403
cache["doc-82:GET"] = 404
~~~

If cached across users or tenants, an authorized principal may receive a stale 403, or an unauthorized user may glean metadata from another's response.

Even **404** can be the outcome of a **resource hidden** policy for a specific principal. Never negative-cache by resource ID alone across users if discover rights differ.

Factors to include in cache/revalidation keys:

~~~text
principalId, tenantId, action, resourceId,
policyVersion, grantRevision, membershipEpoch,
resourceVersion, disclosurePolicy, relevantContext
~~~

For identity-bound authentication and authorization errors, **`Cache-Control: no-store`** is simple and safe in most APIs. Where caching is intentional, use proper partitioning, `Vary` semantics, TTLs, and invalidation.

### 17.4. 429 rate limiting and enumeration

429 slows brute-force ID or token guessing. Yet it **does not replace permission checks**: an attacker needs only one known valid document ID to exploit an endpoint lacking authorization.

Never use 429 to mask all 403/404s. Rate limits still run before or alongside other defenses per policy and must not let clients infer secret objects through rate-limit signals where risky.

## 18. Error handling across middleware layers

A request may be rejected at multiple points:

~~~text
API gateway
  -> authn middleware
  -> route action guard
  -> resource loader
  -> PDP/PIP
  -> domain validation
  -> database transaction
  -> serializer
  -> response + audit
~~~

Align across layers:

- **Gateway authn failure:** appropriate 401; disclose no objects.
- **Resource PEP DENY:** 403 or 404 per discover policy.
- **PDP/PIP unavailable:** do not execute; safely classified 503/500.
- **Domain conflict after PERMIT:** 409 or 412 per contract.
- **Serialization error after read:** sanitized 500; never stream partial sensitive data prior to authorization.
- **Background worker failure:** write job state and audit, never expose raw worker exceptions.
- **GraphQL field error:** keep null data/projections aligned with permissions; never return protected fields alongside errors.
- **Legacy API endpoint:** apply the same policy and error mapping; never bypass on old routes.

### 18.1. Error boundaries must not turn DENY into success

One anti-pattern:

~~~typescript
// WRONG: catches all errors and returns default object, hiding policy failure.
try {
  await authorizeUser();
} catch (_) {
  return { success: true, data: await loadProtectedData() };
}
~~~

Another anti-pattern:

~~~typescript
// WRONG: response returns 403 yet mutation still executed.
const decision = await authorizeUser();
await database.deleteDocument(documentId);
if (decision !== "PERMIT") {
  return sendForbidden();
}
~~~

Rule: **authorize before the protected action**; any DENY/unknown must block, and transactions must guard state/permission changes between check and commit.

### 18.2. Errors during streaming responses

If a route downloading CSV/files starts streaming bytes before finishing authorization, returning an error later **cannot recall bytes already sent**.

Therefore verify permissions and projections **before opening protected data streams**, checking per-item rights if needed. When permissions change mid-stream, define a consistency model and termination behavior per policy rather than relying on sending 403 after data already went out.

## 19. Auditing, investigating, and monitoring authorization errors

A proper client-facing HTTP error is necessary yet insufficient to prove the system actually blocked the action properly.

### 19.1. What belongs in an audit event?

Illustrative event when hiding existence:

~~~json
{
  "eventId": "audit-authz-881",
  "requestId": "req-19a7",
  "occurredAt": "2026-11-28T10:30:00Z",
  "actorPrincipalId": "usr-an",
  "action": "document.read_summary",
  "resourceType": "document",
  "resourceReference": "doc-s-99",
  "actorTenantId": "north",
  "resourceTenantId": "south",
  "policyVersion": "document-policy-v12",
  "authorizationDecision": "DENY",
  "internalReasonCode": "CROSS_TENANT_NO_GRANT",
  "disclosureDecision": "HIDE_EXISTENCE",
  "publicHttpStatus": 404,
  "publicErrorCode": "RESOURCE_NOT_FOUND",
  "enforcementOutcome": "blocked",
  "executionOutcome": "not_started"
}
~~~

Example when the policy engine fails:

~~~json
{
  "eventId": "audit-authz-882",
  "requestId": "req-19a8",
  "actorPrincipalId": "usr-an",
  "action": "document.read_summary",
  "resourceType": "document",
  "policyVersion": "document-policy-v12",
  "authorizationDecision": "INDETERMINATE",
  "internalReasonCode": "PIP_TIMEOUT",
  "publicHttpStatus": 503,
  "publicErrorCode": "AUTHORIZATION_UNAVAILABLE",
  "enforcementOutcome": "blocked",
  "executionOutcome": "not_started"
}
~~~

These events are not mandatory schemas. Define **data minimization, tenancy, privacy, and retention** for audits. Never store raw access tokens, OTPs, private keys, passwords, document contents, or sensitive raw request bodies in authorization logs.

### 19.2. Three status layers that must stay separated

| Attribute | Question |
| --- | --- |
| **Authorization decision** | Did the PDP allow the action on the resource? |
| **Enforcement outcome** | Did the PEP let it proceed or block it? |
| **Execution outcome** | Did the side effect or response actually occur? |

Examples:

~~~text
Decision=DENY, Enforcement=blocked, Execution=not_started
  -> Proper.

Decision=PERMIT, Enforcement=allowed, Execution=transaction_conflict
  -> Authorized yet did not commit.

Decision=DENY, Enforcement=allowed, Execution=committed
  -> Potential PEP bypass or audit/enforcement bug: investigate urgently.
~~~

If permission was denied yet **the response still returned the document title**, the system leaked data even if the mutation execution outcome was `not_started`.

### 19.3. Useful metrics

| Metric | Purpose |
| --- | --- |
| **api_authn_401_total** | Authentication failures by endpoint/token group, no secrets |
| **api_authz_403_total** | Forbidden responses with permission denied |
| **api_authz_hidden_404_total** | Resources hidden under disclosure policy |
| **api_resource_missing_404_total** | Resources genuinely absent from data source |
| **api_authz_indeterminate_total** | PDP/PIP unable to decide |
| **api_authz_dependency_unavailable_total** | Temporary policy dependency outages |
| **api_authz_enforcement_mismatch_total** | DENY yet side effect/response occurred |
| **api_authz_cross_tenant_denied_total** | Requests blocked by tenant scope |
| **api_authz_error_schema_violation_total** | Body/status/code violating contract |
| **api_authz_error_leak_detected_total** | Errors containing disclosable-restricted metadata |
| **api_authz_stale_cache_total** | Decision or response cache mismatching revision |
| **api_authz_batch_item_denied_total** | Batch items not executed |
| **api_authz_retry_after_denial_total** | Clients repeatedly retrying after 403/404 |
| **api_authz_response_latency_ms** | Monitor performance and significant timing skews |

Never use `resourceId`/`userId`/raw tokens as high-cardinality metric labels. Metrics track aggregates; investigation details live in protected audits.

### 19.4. Alerts are signals, not conclusions

Spikes in 401s can come from mass token expiration. Spikes in 404s can come from stale links or ID probing. Spikes in 503s point to PDP/PIP outages.

Investigation correlates `requestId`, `policyVersion`, authenticated actor, action, resource type, tenant, rates, execution outcomes, and real PIP facts—never concluding solely from a public error code.

### 19.5. Protecting logs and correlation IDs

- Include server-generated/validated `requestId` in responses and audits.
- Use structured logs; never concatenate raw headers/queries causing log injection.
- Never log Bearer Authorization, cookies, signed download tokens, or credentials.
- Never let ordinary users query another tenant's audits merely by knowing a `requestId`.
- Verify audit sink permissions, retention, and integrity where needed.
- If auditing is a mandatory obligation for an action, use a **durable outbox or precondition**; never swallow audit failures in a silent `catch` and still run the action.

## 20. API error response test matrix

Hypothetical environment:

- Tenants **north** and **south**.
- User **An** has read/discover on north document **doc-81**, lacks delete.
- **doc-82** in north is managed by Binh; An lacks discover/read.
- **doc-s-99** is in south; An has no membership/grant.
- Document **doc-81** is versioned and policies may require MFA/retention.
- APIs include REST, GraphQL, gRPC, batch, export worker, PDP/PIP, audit, and response cache.

### 20.1. Authentication and authorization

| Scenario | Expected response | Invariant tested |
| --- | --- | --- |
| Protected GET without Bearer token | 401 | Proper challenge, zero data returned |
| Expired token | 401 | Expose no token claims/debug details |
| Token with invalid signature/issuer/audience | 401 | Do not report as missing role |
| Valid token, inactive principal per policy | 403 or 401 per authn/session contract | Grant no protected access |
| An GETs doc-81 with read grant | 200 | Return only permitted fields |
| An DELETEs doc-81 with read only | 403 | Do not delete |
| An GETs doc-82 without discover | Generic 404 per policy | Leak no owner/title |
| An GETs doc-s-99 in south | Generic 404 per policy | Expose no tenant |
| An GETs nonexistent ID | Generic 404 | Identical public code/body to hidden object |
| An has discover on doc-82 yet lacks read | 403 | Leak no content |
| An lacks action grant, PDP NOT_APPLICABLE | 403/404 per discover | Never default-PERMIT |
| PDP returns DENY yet middleware enters handler | Test must catch flaw | Zero side effects allowed |
| User tries setting `role=isAdmin` in request | Grants no PERMIT | Roles come from server identity/PIP |
| User alters path/header `tenantId` to north for doc-s-99 | 404/403 per policy | Server trusts real tenant |
| Client sends `action=read` on delete route | 403 | Server defines action |
| Soft-deleted target object | 404 or post-authz appropriate status | Leak no deleted data |
| Published public API | 200 if public policy Permits | Never rely on skipped authz middleware |

### 20.2. 403/404 and metadata controls

| Scenario | Expected |
| --- | --- |
| Hidden doc-82 vs. nonexistent ID | Identical public status, type, title, detail, code |
| Hidden 404 contains `ownerUserId` | Test catches metadata leak |
| Missing-permission 403 leaks group/role hierarchy | Never expose internal groups if restricted |
| Hidden 404 contains resource ETag/Last-Modified | Expose no protected metadata |
| Hidden response redirects to file URL | Issue no protected URLs |
| Error message contains SQL/stack trace | Sanitized 500/503, hide internals |
| Client-sent `requestId` contains injection characters | Validate/generate safe ID |
| Public response body schema varies by deny path | Contract test catches discrepancy |
| 403 has `body.status=404` while HTTP=403 | Contract test catches mismatch |
| HEAD on hidden object | Accurate status/headers, empty body |
| GraphQL errors contain resource owner/tenant | Strip unauthorized details |
| Error response leaks policy rule "VIP fraud score" | Use generic code; internal audit holds reason |
| Resource moved tenant yet stale 403/404 cached | Revalidate per policy/revision |
| Repeatable large timing gap hidden vs. nonexistent | Evaluate side channel and reduce per risk |

### 20.3. PDP/PIP failures and business state

| Scenario | Expected |
| --- | --- |
| PIP timeout | Do not execute; 503 if temporary outage |
| PDP network unreachable | Never reuse stale PERMIT past SLA; fail closed |
| PDP returns INDETERMINATE | Zero PERMITs |
| Missing policy data while document exists | Never infer "nonexistent" in audits |
| No policy rule matches | NOT_APPLICABLE → default deny |
| Unexpected route exception | Sanitized 500 |
| Database read timeout | Never convert into confirmed 404 |
| Delete doc-81 under legal hold | DENY/policy business response, do not delete |
| An has update permission yet stale `expectedVersion` | 409 or 412 per contract |
| PATCH with wrong `If-Match` | 412 if HTTP conditional semantics used |
| Missing `If-Match` when required by API | 428 Precondition Required may fit if contract chooses |
| Malformed validation body | 400 |
| Valid JSON failing business constraint | 422 or contract alternative, after disclosure check |
| Request exceeds rate limit | 429, `Retry-After` when available |
| Authorization service outage | 503 or classified 500, never 200 |
| Client gets 503 yet mutation committed | Investigate transaction boundary; retries must be idempotent |
| Audit sink fails on mandatory-audit action | Never bypass audit obligation |

### 20.4. Alternate API paths and auxiliary data

| Scenario | Expected |
| --- | --- |
| GraphQL top-level resolver DENY | Return no protected data in response |
| GraphQL nested field lacks permission | Null/omit + safe error per schema/contract |
| GraphQL query uses aliases/fragments | Cannot bypass authorization |
| GraphQL mutation DENY yet response `success=true` | Integration test catches flaw |
| gRPC missing authn | UNAUTHENTICATED, no protected data |
| gRPC missing permission | PERMISSION_DENIED or hidden NOT_FOUND |
| gRPC PDP outage | Appropriate UNAVAILABLE/INTERNAL, fail closed |
| All-or-nothing batch doc-81 + doc-s-99 | Execute zero against-policy items |
| Partial-success batch | Per-item outcomes leak no hidden metadata |
| Bulk response shows count of secret items | Disclose nothing out of scope |
| Search returns facets of out-of-ACL docs | Leak no facets/counts |
| Worker exports after actor revoked | Reauthorize or valid delegated scope |
| `Job.status` called by non-owner | 403/404 per discover policy |
| Failed job returns raw worker exception | Sanitized error with requestId |
| Response stream sends bytes before authz | Test catches protected data leak |
| CDN caches hidden 404 by ID across users | Never reuse cross-principal |
| Shared cache holds 403 by docId blocking owner | Never reuse across wrong contexts |
| Expired signed capability | Error per capability contract, emit no file |
| Retry payment creation after 503 | Idempotency prevents duplicates |
| Client endlessly retries 403 | Never treat missing permissions as transient |
| Client endlessly refreshes token after 401 | Enforce limits and re-login flow |
| Tight CORS yet API lacks PEP | Tests still catch authz bypass via non-browser client |

### 20.5. Testing public error codes and internal audits

A test can assert **identical public responses alongside distinct internal audit causes**:

~~~typescript
// Illustrative pseudocode; not a production test suite.
const hidden = problem("resource_hidden", "req-a");
const missing = problem("resource_missing", "req-b");

const comparable = (x: HttpErrorResponse) => ({
  status: x.status,
  type: x.body.type,
  title: x.body.title,
  code: x.body.code,
  detail: x.body.detail
});

if (JSON.stringify(comparable(hidden)) !==
    JSON.stringify(comparable(missing))) {
  throw new Error("Resource existence leak through public error");
}

if (problem("authorization_unavailable", "req-c").status !== 503) {
  throw new Error("Authorization outage mapped incorrectly");
}
~~~

**Testing error codes alone does not prove timing/caches are safe.** Run integration tests on real requests verifying response headers, bodies, database side effects, audits, queues, and retries.

## 21. Scenario exercise: 403 error leaks cross-tenant customers

**Background:** An invoicing SaaS has tenants **atlas** and **nova**.

- User An belongs to atlas with role **invoice_reader** in project **alpha**.
- Invoice **INV-A** belongs to atlas/alpha; An may read it.
- Invoice **INV-B** belongs to atlas/beta; An may not discover it.
- Invoice **INV-C** belongs to nova; An has no permissions or membership.
- **GET /invoices/{id}** uses UUIDv4 and returns 403 if the row exists without permission, 404 if absent.
- The 403 body currently prints **ownerUserId, tenantId, and requiredRole**.
- **PATCH /invoices/{id}** lets **invoice_editor** edit titles, yet checks version before checking object permissions.
- The authorization PDP occasionally times out; the API falls back to a 20-minute cached PERMIT.
- Search API counts all invoices before filtering results by role.
- Export API accepts an array of UUIDs and a worker runs using a service account permitted across all tenants.
- There is gRPC **InvoiceService.GetInvoice** and GraphQL resolver **invoice.owner.privateEmail**.
- On 401 the UI refreshes tokens infinitely; on 503 it auto-retries every POST.
- Audits log only public status, omitting policy version and enforcement outcome.
- Support wants exact error details returned to users to save investigation time.

**Questions:**

1. Why does UUIDv4 fail to stop An from probing INV-C once the ID is known?
2. What does a 403 body containing `tenantId` and `ownerUserId` leak?
3. When An may not discover INV-B or INV-C, which response should be considered and why?
4. What should An receive when GETting INV-A with an expired token? Should role details be included?
5. If An may discover an invoice yet not edit it, what should PATCH return?
6. Should version be checked and `currentVersion` returned for an invoice prior to evaluating permissions?
7. On PDP timeout, is relying on a 20-minute cached PERMIT automatically safe?
8. On PIP timeout, should the API return 404 "invoice does not exist"?
9. What can search `totalHits` computed pre-ACL disclose?
10. May the worker export all UUIDs merely because it runs under a broad service principal?
11. What must error handling on GraphQL nested fields protect?
12. How should gRPC distinguish UNAUTHENTICATED, PERMISSION_DENIED, and UNAVAILABLE?
13. Why can auto-retrying every POST after 503 cause duplicate payments/invoices?
14. Which fields must audits add to distinguish a proper DENY from a mutation that still committed?
15. If support needs to know "missing role X", should that go straight into 403 bodies for all clients?
16. Which priority tests prove hidden and nonexistent are indistinguishable in responses?
17. If a caller may know INV-B exists yet not see private fields, what response helps?
18. When INV-A moves projects, how must error/permission caches behave?

**Suggested answers:**

1. UUIDs are locators. IDs leak via emails/logs/search; once known, authorization must still check object/tenant.
2. The body lets An infer INV-C belongs to nova, who manages it, and internal roles—unauthorized metadata.
3. **Generic 404** fits when policy hides existence; keep identical code/body to nonexistent IDs.
4. **401** with an appropriate Bearer API challenge; return no role structure or token contents.
5. **403** when discovery is permitted yet update permission is missing.
6. **No**, if version/state is unauthorized metadata. Check disclosure/permission before exposing conflict details.
7. **Not by default**. Requires policy on token/grant revisions, TTL, and revocation SLAs; without trusted PERMIT evidence, fail closed.
8. **No.** Timeout is unknown/unavailable, not confirmed-missing. Return sanitized 503 for temporary outages.
9. Total invoice counts, tenant characteristics, or counts of sensitive records even without returning rows.
10. **No.** Workers must evaluate export permission per invoice or a scoped/expiring/revocable delegated grant.
11. Field-level permissions on owner profile, tenant, error extensions, partial data, and DataLoader/cache isolation.
12. Missing authn → UNAUTHENTICATED; missing permission → PERMISSION_DENIED or hidden NOT_FOUND; dependency outage → appropriate UNAVAILABLE.
13. Timeouts can happen after commit; non-idempotent retries produce duplicate actions.
14. Principal, action, trusted resource/tenant, policyVersion, decision/internal reason, public status, enforcement and execution outcomes, requestId.
15. **Not to every client**. Support can query authorized audit systems, while public responses remain bounded by disclosure policies.
16. Compare HTTP status, type/code, message, response shape, protected headers, caching, and significant timing differences.
17. Return 403 for forbidden actions and only permitted discovery metadata, withholding private fields.
18. Invalidate/revalidate by scope, resource/policy/grant revisions, and revocation SLAs; never cache by invoice ID alone.

## 22. API error response design checklist

- [ ] Authentication and authorization are clearly separated.
- [ ] 401 is used for missing/invalid credentials under the appropriate HTTP auth scheme.
- [ ] 403 is used when an action is forbidden and the caller is permitted that notice.
- [ ] 404 is considered to hide existence when callers lack discover permission.
- [ ] Hidden and nonexistent share consistent public schemas/statuses/codes/messages when required.
- [ ] 409/412 return conflict details only after ensuring disclosure/authorization.
- [ ] 400/422 represent validation errors, never replacing missing-permission errors.
- [ ] 429 never replaces permission checks; 503/500 on outages/bugs fail closed.
- [ ] NOT_APPLICABLE and INDETERMINATE are never treated as PERMIT.
- [ ] HTTP status and `body.status`/machine codes match the contract.
- [ ] Error bodies disclose no unauthorized tenant, owner, role, group, policy trace, or PII.
- [ ] Never return stack traces, SQL, access tokens, secrets, or raw exceptions in responses.
- [ ] Safe request IDs correlate responses with internal audits.
- [ ] Public errors are separated from internal reason codes and metadata.
- [ ] PEP checks principal, action, resource, and tenant/context before protected data/side effects.
- [ ] UI, unguessable IDs, or CORS are never used as authorization boundaries.
- [ ] Authorization dependency failures never fall back to ALLOW.
- [ ] Response headers/caching never leak existence or permissions across users.
- [ ] Clients do not infinitely retry 401/403/404; 503/429 retries are bounded with idempotency where needed.
- [ ] GraphQL partial data/errors never expose protected fields.
- [ ] gRPC statuses and metadata are standardized per protocol.
- [ ] Batch error contracts hide restricted items and execute zero unauthorized items.
- [ ] Async jobs separate enqueue/execute/status/download permissions and execution outcomes.
- [ ] Protected data streams start only after authorization is verified.
- [ ] Audits distinguish decisions, enforcement, and execution with policyVersion and requestId.
- [ ] Negative tests use valid IDs of others, cross-tenant attempts, and authz outages.
- [ ] Consistency is verified across REST, GraphQL, gRPC, workers, and legacy APIs.
- [ ] Enumeration signals are monitored without substituting rate limits for authorization.

## Key takeaways

**API error responses are part of secure authorization enforcement, not merely crafting pretty messages.** **401** signals invalid/missing authentication; **403** typically signals a denied action; **404** can conceal the existence of objects callers are not allowed to know about; **409/412** signal state conflicts when disclosable; and **500/503** reflect system failures or unavailable dependencies and **must never open access**. Whenever PDP/PIP returns **DENY, NOT_APPLICABLE, or INDETERMINATE**, the PEP must **fail closed** and execute zero protected actions. Use **consistent public error contracts, stable machine codes, requestIds, thorough internal audits, and tests checking both responses and side effects**, while safeguarding tenant/object metadata, caches, batches, workers, and alternate API paths so authorization errors **never become an information leak channel**.
