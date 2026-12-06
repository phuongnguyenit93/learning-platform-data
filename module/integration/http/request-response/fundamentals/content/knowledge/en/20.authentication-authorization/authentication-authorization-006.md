# 403 and the case of identified identity but insufficient permissions

A client sent a valid access token, and the server identified the caller as Alice. Alice tries to edit an order:

```http
PATCH /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <VALID_READ_ONLY_TOKEN>
Content-Type: application/json
Accept: application/problem+json

{"note":"Deliver in the afternoon"}
```

However, Alice's current permissions allow only **viewing**, not **editing** orders. The server may return:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/access-denied",
  "title": "Forbidden",
  "status": 403,
  "code": "ORDER_UPDATE_DENIED"
}
```

This is a situation where **authentication succeeded yet authorization failed**: Alice's identity was established via a trusted credential, yet the access policy does not allow Alice to perform `PATCH` on order 812.

This topic belongs to the **Authentication and Authorization** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The lesson connects the meaning of `403 Forbidden` to the HTTP request–response journey: URL/method determine action and resource; headers carry credentials; status/headers/body describe outcomes; caching, redirects, content negotiation, connections, HTTP versions, and gateways can affect how clients receive and analyze responses.

> **Core takeaway:** **“Knowing who the caller is” is not “the caller is allowed to do everything.”** HTTP `403 Forbidden` expresses that the server understands the request yet **refuses to perform it** per policy. For authenticated endpoints, the typical case is an authenticated caller lacking permission for **action + resource + context**.

The `example.test` domain, accounts, tokens, roles, IDs, and data in this lesson are hypothetical examples. Never use these placeholders as real credentials.

## 1. Where does authentication differ from authorization?

**Authentication (AuthN)** answers: “Which principal is calling?”. **Authorization (AuthZ)** answers: “Is that principal allowed to perform the requested action on the specific resource, in the current context?”.

Example:

```text
HTTP request:
  GET /v1/orders/913
  Authorization: Bearer <TOKEN_CUA_ALICE>

Authentication:
  verify token = valid
  principal    = alice
  tenant       = shop-a
  => PASS

Authorization:
  action       = orders:read
  resource     = order 913, owner=bob, tenant=shop-b
  policy       = view orders only within permitted tenant
  => DENY

Response:
  403 Forbidden, or 404 when API chooses to conceal existence
```

If the server only checks that a token exists/is valid and returns orders by any ID, it can leak Bob's data even though **token authentication worked flawlessly**.

### 1.1. Who is a Principal?

A **principal** is a subject established by the system from a trusted authentication mechanism, e.g.:

- A user logged in via a session cookie.
- A user or application sending a Bearer access token accepted by the resource server.
- A service account using workload identity or mTLS.
- A client using Basic credentials over HTTPS with verified account details.

Never treat the following fields as a trusted principal source when self-declared by the client:

```http
X-User-ID: admin
X-Role: SUPER_ADMIN
X-Tenant-ID: shop-b
```

They are just text in the request. If a gateway emits trusted identity headers after verifying credentials, it must **strip/overwrite** matching client-supplied values, and the origin must accept them only across a protected trust boundary.

### 1.2. Permission is more than a single role

An authorization decision conceptually takes the form:

```text
allow = policy(subject, action, resource, context)

subject:  alice, tenant=shop-a, roles=[CUSTOMER]
action:   orders:update
resource: order=812, owner=alice, tenant=shop-a, state=SHIPPED
context:  timestamp, MFA condition, session state

policy:   CUSTOMER may edit own order only when state=DRAFT
decision: DENY
```

Even though Alice owns the order, the `SHIPPED` state can prohibit editing. This shows that **ownership** is still not an absolute right: resource state and business rules can restrict operations.

## 2. What does HTTP 403 Forbidden actually say?

Under HTTP semantics (RFC 9110), `403 Forbidden` means the server **understands the request yet refuses to authorize it**. If credentials were provided, the server considers them insufficient to grant access. In that case, the client **should not automatically resend the exact same request with the same credentials** without an appropriate change.

Common misconception: **403 does not strictly require a logged-in user every time**. A server can also refuse a request due to another policy independent of credentials, such as a blocked network source, geographic restriction, or security control.

Within this lesson, the focus is on the common scenario:

1. Client sends credentials.
2. Server verifies the identity or trusted principal.
3. Server identifies the action/resource requested by the client.
4. Policy **does not allow** the principal to perform the action on the resource.
5. Server returns `403`, or `404` if concealing the resource's existence.

### 2.1. Typical case: GET succeeds, PATCH is forbidden

Same principal and same order, yet the **method changes the action**:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <READ_ONLY_TOKEN>

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"id":812,"owner":"alice","state":"DRAFT"}
```

In a separate request:

```http
PATCH /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <READ_ONLY_TOKEN>
Content-Type: application/json

{"note":"Edit delivery address"}

HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Forbidden","status":403}
```

The token **is not considered invalid** just because PATCH was denied. It may hold `orders:read` yet lack `orders:write`.

### 2.2. 403 is not a transport error

A complete HTTP 403 response means the client received an **HTTP status** from an HTTP component. Contrast this with:

- DNS lookup failure.
- TLS certificate verification failure.
- Connection timeout before headers arrive.
- Connection reset before status is known.

Those errors **may have no HTTP status at all**. Never map network exceptions to 403 or assume the server evaluated permissions.

### 2.3. 403 is also not “malformed HTTP request”

If a JSON body is syntactically invalid, the server may return `400 Bad Request`. If `Content-Type` is unsupported, it may return `415 Unsupported Media Type`. If the method is unsupported on the resource, it may return `405 Method Not Allowed` with an appropriate `Allow` header.

**403 indicates refusal to authorize**, not a catch-all substitute for every 4xx error. Exact status choices also depend on processing order, non-disclosure requirements, and API contracts.

## 3. Accurately distinguishing 401, 403, and 404

| Status | Primary meaning | Example in a protected API | Reasonable client action |
|---|---|---|---|
| **`401 Unauthorized`** | Missing or invalid credentials to authenticate for the protected resource | No token sent; expired/wrong-audience token | Inspect `WWW-Authenticate`, request valid credentials if permitted |
| **`403 Forbidden`** | Server refuses to execute the request despite understanding it | Valid token lacking PATCH permission; account blocked by policy | Do not blindly retry same credentials; check policy/permissions |
| **`404 Not Found`** | Resource absent or server chooses not to disclose forbidden resource | Nonexistent order; cross-tenant order concealed by API | Do not assume whether the resource definitely exists |

### 3.1. When to use 401?

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
Content-Length: 0

```

For a protected resource using the HTTP authentication framework, **401 must carry at least one appropriate `WWW-Authenticate` challenge**. It does not mean “user identified yet lacking permission”; it signals **valid authentication information is missing**.

If a token was sent yet expired/invalid:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
Content-Length: 0

```

In Bearer Token Usage (RFC 6750), `invalid_token` relates to invalid credentials, **not** the default error code for missing scope.

### 3.2. When to use 403?

With a valid token lacking sufficient scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:write"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/insufficient-permission",
  "title": "Forbidden",
  "status": 403,
  "code": "ORDER_WRITE_DENIED"
}
```

`insufficient_scope` is an error code defined in **RFC 6750**. `scope="orders:write"` is an **example permission name per contract**, not a global HTTP default permission. An API may omit disclosing required scopes if that info is sensitive.

However, **not every 403 needs or should include WWW-Authenticate**. A 403 triggered by owner/tenant/state policies or a WAF might not correspond to a specific Bearer challenge.

### 3.3. When to conceal resources with 404?

Suppose Alice asks:

```http
GET /v1/orders/913 HTTP/1.1
Host: api.example.test
Authorization: Bearer <TOKEN_CUA_ALICE>

```

Order 913 belongs to Bob in another tenant. If the server returns:

```json
{
  "detail": "Bob's order 913 exists, but Alice lacks permission."
}
```

that message can leak private data. RFC 9110 allows an origin server to **return 404 instead of 403 to conceal the existence of a forbidden resource**.

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Not Found","status":404}
```

**A masking 404** must be the outcome of **enforced authorization**, never an excuse to skip permission checks. Keep body, caching info, latency, logs, pagination, search, and side signals consistent to reduce resource-existence guessing risks.

### 3.4. Do not confuse 403 and 407

`407 Proxy Authentication Required` involves a **forward proxy** demanding credentials:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="office-proxy"
Content-Length: 0

```

Proxies use `Proxy-Authenticate`/`Proxy-Authorization`; origins use `WWW-Authenticate`/`Authorization`. A proxy returning 407 **says nothing definitive** about order-editing permissions at the origin.

## 4. What makes permissions insufficient even when a token or session is valid?

There is no global definition for `orders:read` or role `ADMIN`. Each system must define policies grounded in its data sources and contracts.

| Constraint type | Authenticated principal | Why still 403? |
|---|---|---|
| **Scope** | Token has `orders:read` | Sending `PATCH` requires `orders:write` |
| **Role (RBAC)** | Role `CUSTOMER` | Refund approval requires role `FINANCE_APPROVER` |
| **Ownership** | Alice has valid token | Order belongs to Bob, not shared |
| **Tenant** | Alice belongs to `shop-a` | Order belongs to `shop-b` |
| **Attribute/state (ABAC)** | Alice owns the order | Order already shipped, no longer editable |
| **Relationship (ReBAC)** | Caller is a collaborator | Has view permission only, not delete permission |
| **Field-level permission** | Caller can view the order | Cannot view salary/PII fields or edit internal price |
| **Authentication level** | Password session still valid | Sensitive action requires fresh MFA/step-up |
| **Account/client status** | Principal authenticates | Account/tenant suspended per policy |
| **Time/region** | Principal belongs to granted group | Operation outside permitted window or blocked by source access policy |

Some resource conditions like workflow states may be represented by APIs as **409 Conflict** or another contract-defined status rather than 403. Distinguish **authorization policy denial** from **business state conflict**; the examples above describe cases where state genuinely acts as an authorization condition.

### 4.1. RBAC: role is one input, not the complete answer

**Role-Based Access Control** helps organize permission groups. Example:

```text
CUSTOMER       -> orders:read_own, orders:update_draft_own
TENANT_SUPPORT -> orders:read_tenant
FINANCE        -> refunds:approve_tenant
```

A common design bug is checking only `roles.contains("TENANT_SUPPORT")` and letting the caller read orders across **all tenants**. Roles must be checked alongside organizational and resource boundaries unless policy explicitly defines controlled exceptions.

### 4.2. ABAC: evaluating attributes of principal and resource

An illustrative update rule:

```text
canUpdateOrder(principal, order) =
    principal.authenticated
    AND principal.permissions contains "orders:write"
    AND principal.tenantId == order.tenantId
    AND principal.id == order.ownerId
    AND order.state == "DRAFT"
```

In this example, a valid `orders:write` token **still does not permit** Alice to update a `SHIPPED` order. That is an application-defined policy condition.

### 4.3. ReBAC and shared permissions

A document may be shared with Bob as a **viewer**, not an editor:

```text
document 62
  owner: alice
  viewer: bob
  editor: carol

Bob GET /documents/62        -> may return 200
Bob PATCH /documents/62      -> may return 403
Carol PATCH /documents/62    -> may return 200/204
```

The system must verify the **current relationship** between subject and object, not merely a generic `MEMBER` role.

### 4.4. Account status and MFA

A user may log in successfully yet be required to provide additional authentication to transfer funds or approve payments. Depending on the protocol/API, responses may use **403 with a stable error code** or a dedicated challenge/step-up flow. Do not assume “missing MFA = always 403” across all standards.

Crucially: **never let clients self-declare** `X-MFA-Complete: true` to bypass policy. Authentication level must come from a trusted security context.

## 5. Decision flow: AuthN → AuthZ → response

```mermaid
flowchart TD
    A["Receive method + URI + headers"] --> B{"Does endpoint require authentication?"}
    B -- "Yes" --> C{"Credential accepted?"}
    C -- "No" --> D["401 + appropriate WWW-Authenticate"]
    C -- "Yes" --> E["Establish trusted principal"]
    B -- "No" --> F["Apply public/anonymous policy"]
    E --> G["Identify action and resource"]
    F --> G
    G --> H{"Permission + tenant + owner + context allow?"}
    H -- "No" --> I["403 or 404 per disclosure policy"]
    H -- "Yes" --> J["Execute action"]
    J --> K["HTTP response per outcome"]
```

The diagram shows logical flow. In real applications, policy evaluation may need to query object metadata, validate tokens at the gateway and permissions at the origin, or use transactions to prevent permissions from changing between check and execution.

### 5.1. Enforce permissions at the right point, not just the frontend

Clients can hide a `Delete` button when a user lacks permission, yet that is only UI experience. Any HTTP client can still call:

```http
DELETE /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <TOKEN_CUA_ALICE>

```

Therefore, servers must protect **every entry point**: GET, PATCH, DELETE, exports, bulk endpoints, file downloads, webhooks, search, internal endpoints, and GraphQL resolvers if present. Leaving a secondary endpoint returning the same data unchecked still creates a vulnerability.

### 5.2. Object-level authorization: preventing BOLA/IDOR

**Broken Object Level Authorization (BOLA)** or **Insecure Direct Object Reference (IDOR)** occurs when a client swaps an ID and the server returns an unauthorized object:

```text
Alice GET /orders/812 -> 200 (Alice's order)
Alice GET /orders/913 -> 200 (Bob's order)

Root cause:
  validate token = PASS
  validate scope orders:read = PASS
  validate owner/tenant of order 913 = SKIPPED
```

Solution: scope queries by tenant/owner where suitable, enforce object-level policies, and filter allowed return fields. **Never rely on hard-to-guess IDs as a substitute for authorization**.

### 5.3. Least privilege and deny by default

A system stays safer when it:

1. Grants only minimum permissions needed for the task.
2. Denies by default unless policy explicitly allows.
3. Enforces permissions on **each action and object**, rather than a single global check.
4. Tracks role, tenant, and resource-state changes plus permission revocation.
5. Records permitted audit metadata without exposing secrets.

If policy data fails to load due to a system error, **never flip `DENY` to `ALLOW`**. The response then may be a server error like `503` depending on cause and contract; avoid falsely reporting that the user definitely lacks permission.

## 6. Bearer token: 403 and insufficient_scope

In **OAuth 2.0 Bearer Token Usage (RFC 6750)**, a resource server can emit `WWW-Authenticate` with error code `insufficient_scope` when the token is valid yet lacks the required permission scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:write"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/insufficient-scope",
  "title": "Forbidden",
  "status": 403,
  "code": "ACCESS_SCOPE_INSUFFICIENT"
}
```

### 6.1. Reading each component of the challenge

| Component | Meaning | What must **not** be inferred |
|---|---|---|
| `HTTP/1.1 403 Forbidden` | Server refuses to execute the request | Does not necessarily mean the token expired |
| `WWW-Authenticate` | Response header describing the scheme challenge | Not where the server issues a new access token |
| `Bearer` | Access token scheme | Does not mean all tokens are JWTs |
| `realm="orders"` | Protection space | Not an `orders` role or permission |
| `error="insufficient_scope"` | Bearer token lacks scope per rules | Not the error code for every 403 |
| `scope="orders:write"` | Scope described by server as required in example | Does not force servers to expose all internal policies |
| `application/problem+json` | Structured error body format | Does not replace status/challenge |

In RFC 6750, HTTP **403** is the recommended status for `insufficient_scope`. Error parameters like `error` carry machine-readable values; never rely on matching a fixed English/Vietnamese sentence inside `detail`.

### 6.2. 401 invalid_token differs from 403 insufficient_scope

**Request A: invalid token**

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
Content-Length: 0

```

The token is rejected for this API (perhaps expired, revoked, wrong audience, or bad signature). The client may run an authorized flow to obtain a valid token if supported.

**Request B: valid token, insufficient permission scope**

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:write"
Cache-Control: no-store
Content-Length: 0

```

The token is accepted yet was not granted the required permission scope. **Logging in again with the same account and re-requesting the exact same scope** will not automatically grant access; permission changes require legitimate authorization policies.

### 6.3. A cryptographically valid JWT may still be denied

Suppose a JWT access token has illustrative claims:

```json
{
  "iss": "https://identity.example.test/",
  "aud": "orders-api",
  "sub": "alice",
  "scope": "orders:read",
  "tenant": "shop-a"
}
```

This is **not a real JWT**; it merely illustrates a payload. The resource server must verify signature, issuer, audience, lifetime, and token profile before using claims. After verification, policy can still deny access because:

- Action is `PATCH` yet scope has only `orders:read`.
- Order belongs to a different tenant.
- Order does not belong to Alice.
- Account or permission was just revoked.
- Order state forbids modification.

Never treat a verified `"scope":"orders:write"` claim as a guarantee to access every order simply because cryptographic verification passed.

### 6.4. Opaque tokens can also result in 403

An **opaque** token may carry no readable claims. The resource server retrieves status/token metadata from a trusted auth system or **token introspection**. Once valid principal/scope details are obtained, it applies **the exact same action/object policies**.

Do not assume `403` only occurs with JWTs, or try to Base64-decode opaque tokens to inspect permissions. Verification methods depend on the issuer/resource server contract.

### 6.5. Never substitute ID tokens or refresh tokens for access tokens

An **OpenID Connect ID token** primarily proves an authentication event to a client under OIDC and is not by default an access token for resource APIs. A **refresh token** is used at the authorization server under a supported flow to request a new access token, never sent to the Orders API to “gain more permissions.”

Resource servers must check **token purpose/audience** and reject misused tokens. Responses to invalid-token requests normally belong to authentication failures (401 with an appropriate challenge), rather than defaulting to 403.

## 7. 403 by method, URI, body, and resource state

An HTTP request has at least three parts influencing permission decisions:

```text
METHOD request-target HTTP-version
headers (especially Authorization, Cookie, Content-Type, ...)

optional request body
```

- **Method** suggests the operation type, though final mapping follows the endpoint contract.
- **URI** identifies the object, collection, subresource, or operation.
- **Body** may propose modifying one or more sensitive attributes.
- **Server context** (principal, tenant, resource state, time, policy) decides allow/deny.

### 7.1. Same endpoint, different methods may require different permissions

| Request | Example permission | If principal only has read |
|---|---|---|
| `GET /v1/orders/812` | `orders:read` + object policy | May return `200` |
| `HEAD /v1/orders/812` | Usually same representation access policy as GET | May return `200`, **no response body** |
| `PATCH /v1/orders/812` | `orders:write` + state policy | May return `403` |
| `DELETE /v1/orders/812` | `orders:delete` + state policy | May return `403` |
| `POST /v1/orders/812/refund` | `refunds:create` + approval policy | May return `403` |

Permission names are illustrative conventions only. An API may require different permissions or combine multiple policies.

### 7.2. 403 differs from 405 Method Not Allowed

If a resource **does not support a method**:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD
Content-Length: 0

```

`405` indicates the **method is unsupported by the target resource** and requires an `Allow` header. `403` means the server **refuses** a request it understands—for example, PATCH is supported yet the user is not permitted to invoke it.

An API wishing to hide endpoint capabilities for security reasons may use a different response policy, yet never swap 403/405 arbitrarily: clients, caches, and monitoring rely on status semantics.

### 7.3. 403 differs from 409, 412, and 428

An API permits Alice to edit an order, yet discovers the order changed version:

```http
PATCH /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <VALID_WRITE_TOKEN>
If-Match: "order-812-v3"
Content-Type: application/json

{"note":"Add note"}
```

If the current ETag is already `"order-812-v4"`, the API may return:

```http
HTTP/1.1 412 Precondition Failed
Content-Length: 0

```

**412** relates to an unmet request precondition, **not proof that the principal lacks permission**. `428 Precondition Required` can ask clients to supply preconditions; `409 Conflict` typically fits business-state conflicts per contract.

It may be necessary to **check permissions before exposing ETags or object states** to avoid leaks. Never let `412` or `409` serve as a “side channel” revealing metadata of resources the client is not authorized to see.

### 7.4. Field-level authorization

A user may be allowed to update `note` yet forbidden from altering `price`:

```json
{
  "note": "Deliver in the afternoon",
  "price": 0
}
```

If the server only checks `orders:write` and deserializes the entire body onto the model, the client can modify sensitive fields (*mass assignment* / broken object property level authorization). Control:

1. Which fields the user may **read**.
2. Which fields the user may **write**.
3. Which values/transitions are valid.
4. Which role/tenant/context applies.

The API may reject the whole request with `403` or return an appropriate validation/contract error; never silently accept unauthorized fields. **The exact status must align with policy and API documentation.**

### 7.5. State-dependent permissions can change

If policy states only `DRAFT` orders can be edited, two concurrent requests can cause a race condition: checked as DRAFT, yet before writing, the order transitioned to SHIPPED.

When checking and modifying properties in a database, use transactions/locking/conditional updates to guarantee **policy holds at execution time**. Never treat a `canUpdate` check run minutes earlier as permanent proof of permission.

## 8. Designing structured 403 responses without leaking secrets

For JSON APIs, a `403` response can use **Problem Details (RFC 9457)**:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store
Vary: Accept

{
  "type": "https://api.example.test/problems/access-denied",
  "title": "Access denied",
  "status": 403,
  "detail": "You are not permitted to perform this operation.",
  "instance": "/v1/requests/req-82e9",
  "code": "ORDER_UPDATE_DENIED",
  "requestId": "req-82e9"
}
```

Fields:

| Member | Role |
|---|---|
| `type` | URI identifying the **problem type**, should be stable and documented |
| `title` | Short title of the problem type; may be localized appropriately |
| `status` | **Advisory status code in JSON**; does not replace actual received HTTP status |
| `detail` | Explanation for this occurrence; should not contain sensitive data |
| `instance` | Reference to the specific error occurrence per contract |
| `code` | Illustrative API extension, not a mandatory standard member |
| `requestId` | Illustrative extension for log correlation; not a credential |

`type` and `instance` **do not need to be live URLs clients can call**; in this example the URIs are illustrative. Never turn request IDs into access tokens or provide internal debug links containing sensitive data.

### 8.1. What not to return

Do not return:

```json
{
  "title": "Forbidden",
  "detail": "Order 913 exists and belongs to Bob, tenant shop-b.",
  "token": "<ACCESS_TOKEN>",
  "internalPolicy": "allow if serviceAdminKey=...",
  "stackTrace": "com.example.internal...."
}
```

Denial responses can inadvertently disclose:

- Whether an account/resource exists.
- Owners, tenants, and internal roles.
- Permission names or internal service paths meant to remain private.
- Tokens/cookies/passwords/hashes and personally identifiable data.
- Stack traces, policy engine configs, or secrets.

**Public messages** should give the client enough context to understand access was denied; deeper diagnostic details belong in access-controlled, redacted audit logs.

### 8.2. Not every 403 includes Problem Details

A WAF might return HTML:

```http
HTTP/1.1 403 Forbidden
Content-Type: text/html; charset=utf-8
Cache-Control: no-store

<html><body>Request denied</body></html>
```

Or a response with `Content-Length: 0`. Clients must inspect the **actual received status and Content-Type**, avoid parsing every 403 as JSON, and never assume request `Accept: application/json` guarantees JSON from every component.

### 8.3. Never hide a 403 inside an HTTP 200 body

Avoid:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"error":"FORBIDDEN"}
```

in normal APIs when a request is genuinely denied. HTTP 200 misleads monitoring, proxies, caching, and HTTP clients. When an operation is denied, return an **appropriate error status** and error-describing body if present.

### 8.4. Content negotiation for errors

`Accept` or `Accept-Language` headers can influence the format/language of error bodies per contract, e.g.:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <READ_TOKEN>
Accept: application/problem+json
Accept-Language: vi

```

They **do not grant additional permissions**. If the server varies representations based on a request header, consider an appropriate `Vary` header; **machine-readable error codes** such as `type`/`code` should stay stable regardless of localized `title`/`detail`.

## 9. 403 can originate from a gateway, WAF, or origin

In production systems, the processing chain might look like:

```text
Browser / SDK
     |
     | HTTPS request
     v
CDN / WAF / Load Balancer
     |----> 403 from firewall/rule/IP/rate policy
     v
API Gateway
     |----> 401 from invalid token
     |----> 403 from API product/scope policy
     v
Application / Resource Server
     |----> 403 from missing object/tenant/field permission
     v
Policy Engine / Database
```

**Receiving 403 does not pinpoint exactly who denied the request.** It could be:

- Application authorization policy: Alice's account cannot edit the order.
- API gateway: token passes authentication yet lacks the route's required scope.
- WAF/bot protection: security rule blocks an understood request.
- IP/network access policy: caller originates from a disallowed environment.
- Upload/path restriction module, geo restriction, or security middleware.

If the gateway rejects before forwarding, **the origin will have no log entry for that request**. When debugging, correlate request IDs and per-hop telemetry rather than inspecting only the Java controller.

### 9.1. Trust identity context only across a protected trust boundary

An API gateway may verify a Bearer token and forward metadata:

```http
X-Authenticated-User: alice
X-Tenant-ID: shop-a
```

Yet if an Internet client sends those two lines directly, they cannot be treated as truth. The gateway must strip/overwrite external identity headers; the origin must trust headers emitted only by an **authorized component** over an authenticated, protected link.

Even when the gateway confirms a valid token, the origin may still need to verify order-level permissions:

```text
Gateway:
  token valid? yes
  scope orders:read? yes

Origin:
  order 913 belongs to tenant shop-b
  request principal belongs to shop-a
  => deny (403/masked 404)
```

### 9.2. Service-to-service authentication does not mean unlimited permissions

Another backend using **mTLS** or workload identity may authenticate as service `billing-worker`. Yet that service must still access only the APIs/resources assigned to its role.

Service account permissions should be restricted by audience, action, and data scope; never assume the entire internal network holds administrator rights.

### 9.3. Distinguishing a WAF 403 from a business-logic 403

Useful signals, when provided by infrastructure:

| Signal | What it helps identify |
|---|---|
| Request ID / trace ID | Correlates path across layers |
| Response `Content-Type` | WAF HTML vs. API Problem Details |
| Gateway-designed response header | Emitting layer, though never trust unverified headers |
| Access-controlled policy logs | Which rule denied it, whether scope/tenant failed |
| Origin access logs | Whether the request ever reached the Java service |
| TLS termination/routing config | Exactly which service received the request |

Do not rely solely on text like “Access Denied” or an HTML page to guess a missing database role. **Protection rules and logs can misbehave or be rewritten by proxies**, so combine multiple pieces of evidence.

## 10. Caching, redirects, CORS, and browser behavior

### 10.1. 403 and caching

Do not allow shared caches to store and reuse a 403 response specific to Alice and serve it to Bob at the same URL if their permission policies differ.

Illustrative response:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: private, no-store
Vary: Accept

{"type":"about:blank","title":"Forbidden","status":403}
```

`no-store` instructs caches not to store the response; `private` specifies it is not for shared caches. This is a safe option for sensitive responses, **not mandatory on every 403**.

Under HTTP caching rules (RFC 9111):

- `403` **is not heuristically cacheable by default** merely because of its status; cacheability depends on cache directives and specific conditions.
- `404` is a status eligible for heuristic caching under permitted conditions. If an API uses **404 to conceal objects**, inspect caching policies even more carefully.
- Responses to requests containing `Authorization` follow special rules for **shared caches**; never assume the presence of an `Authorization` header guarantees every CDN handles it properly.
- Missing `Vary` or faulty cache keys can serve multiple principals the same representation or a stale 403.

Specifically, **granting or revoking permissions** can render an earlier 403 stale. Never let a mis-cached 403 keep reporting “permission denied” long after policy updates.

### 10.2. Conditional requests, ETag, and 304

Client sends:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <VALID_TOKEN>
If-None-Match: "order-812-v3"

```

The server/cache must enforce access controls and matching cache conditions before returning/applying `304 Not Modified`. **An ETag match does not prove the principal is permitted to read the resource**. If a new token no longer has permission on the object, never use `304` to reuse a cached body illicitly.

### 10.3. 403, redirects, and credentials

`403` is a denial response; it does not instruct the client to redirect to another URL. A website may use redirects separately within authentication/authorization workflows, yet `302` is not equivalent to `403` or `401`.

If a server returns:

```http
HTTP/1.1 302 Found
Location: https://other.example.test/request-access
Content-Length: 0

```

the client must check host, scheme, port, method, and how the library forwards credentials. **Never forward Bearer tokens or Basic passwords from `api.example.test` to `other.example.test` without an explicit permissive policy**. When debugging a protected API, disabling auto-follow redirects lets you inspect every response precisely.

### 10.4. CORS does not grant permission; 403 is not always just CORS

A browser at `https://app.example.test` calls a cross-origin API `https://api.example.test` with an Authorization header:

```http
OPTIONS /v1/orders/812 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization,content-type

```

The browser can send a **preflight OPTIONS** before the real request. The gateway can return an appropriate preflight response:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: PATCH
Access-Control-Allow-Headers: Authorization, Content-Type
Vary: Origin

```

An allowed preflight only means browser policy permits sending the cross-origin request under those conditions, **not that PATCH is authorized**. The actual PATCH request still needs a valid token/session and order-update permission.

If the gateway rejects the preflight with `403`, JavaScript may receive only a **CORS/network-style error** without being able to inspect the preflight's 403 status. Check both gateway CORS policies and authorization filter ordering instead of concluding the user definitely lacks permission to edit the order.

### 10.5. CORS and reading 403 responses

Even when an actual 403 response arrives, if it **lacks valid CORS headers**, browser scripts may be blocked from reading status/body. A 403 response intended for a cross-origin frontend needs proper CORS configuration **even on error paths**, if the app must inspect and handle it.

If the frontend needs to read `WWW-Authenticate` on a Bearer 403 response, it may need:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: WWW-Authenticate
Vary: Origin

```

Expose headers only per policy; never put secrets inside challenges. With cookies and credentialed requests, satisfy CORS credentials and exact-origin rules; **never treat `Access-Control-Allow-Origin: *` as a universal fix**.

### 10.6. Cookies, CSRF, and 403

A browser application using session cookies may return **403** when a state-changing request fails **CSRF token** or `Origin` validation. This is an example where the server understands the request yet rejects it by policy, **not necessarily an invalid session/login**.

When debugging a 403 on a web form, distinguish:

- Expired session credentials → may produce 401, login redirect, or another contract response.
- Failed CSRF validation → commonly produces 403.
- User lacks permission to edit the object → 403 or masked 404.
- CORS/preflight policy block → JavaScript may see a CORS error instead of a specific status.

Cookie attributes like `Secure`, `HttpOnly`, and `SameSite` matter, yet **do not replace full CSRF protection or object-level authorization**.

## 11. 403 across HTTP/1.1, HTTP/2, HTTP/3

The semantics of `403 Forbidden` remain identical across HTTP versions. Only response framing differs:

| Aspect | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Status | Status line `HTTP/1.1 403 Forbidden` | Pseudo-header `:status: 403` | Pseudo-header `:status: 403` |
| Headers | Textual field lines | HPACK-compressed header block | QPACK-compressed header block |
| Body | Content-Length, chunked, or connection close per rules | DATA frames ending stream | DATA/stream over QUIC |
| AuthN/AuthZ | Same HTTP semantics | Same HTTP semantics | Same HTTP semantics |
| No body on HEAD | True | True | True |

HTTP/2/3 omits the wire reason phrase `Forbidden` present in HTTP/1.1. When a Java app receives status code 403, do not assume descriptive text from the HTTP version.

### 11.1. HEAD and contentless responses

If `HEAD /v1/orders/812` is denied, the server can return `403` with headers and **no response content**:

```http
HTTP/1.1 403 Forbidden
Cache-Control: no-store
Content-Length: 0

```

Likewise, `204 No Content` and `304 Not Modified` carry no content body. Clients must check method/status to know whether a body exists rather than attempting to parse JSON simply because an API normally returns JSON.

### 11.2. Completing response bodies matters for connections

A 403 can carry a few hundred bytes of error body, or a gateway-generated HTML block page. If a client uses a streaming API and **fails to drain/close/cancel the stream**, repeated 403s can exhaust the connection pool.

Distinguish:

1. **HTTP headers and status 403 received:** can classify as HTTP authorization/policy denial.
2. **Full body received:** can parse error details if Content-Type matches.
3. **Body cut off mid-stream:** status may be known yet response content is incomplete.
4. **No headers received:** timeout/TLS failure is not a confirmed 403.

In HTTP/1.1, draining/closing governs connection reuse; in HTTP/2/3, stream cancellation and flow control have distinct semantics. Follow your HTTP client's contract; **never abandon error streams**.

### 11.3. Retrying after 403 is usually pointless

RFC 9110 recommends that clients **do not automatically repeat** requests with the same credentials once the server rejects them as insufficient. In practice:

- `403 insufficient_scope` → check required permissions/grant flow; **do not retry infinitely with the same token**.
- `403 object policy` → report denial; do not probe incrementing IDs or swap tenants to enumerate resources.
- `403 WAF/IP policy` → investigate configuration/security rules rather than treating it as a transient network glitch.
- If a user was just **granted new permissions**, a controlled retry may run after confirming policy/token updates.

For **POST/PATCH requests with side effects**, retry only when prior outcome is known and aligns with idempotency/contract. Especially if a **timeout or 504** occurred rather than a complete 403, the server may have already executed the operation; use an idempotency key or check status first.

## 12. Java 11+: handling 403 differently from 401 in HttpClient

Example using Java 11+ `java.net.http.HttpClient`, reading a test Bearer token from `ACCESS_TOKEN`. A `PATCH` request illustrates an operation requiring write permission. The snippet only **observes status and selected headers**; it does not escalate privileges or auto-refresh tokens on 403.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;

public class HandleForbiddenResponse {
    public static void main(String[] args) {
        String token = System.getenv("ACCESS_TOKEN");
        if (token == null || token.isBlank()) {
            System.err.println("ACCESS_TOKEN for test environment is required.");
            return;
        }

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        String payload = "{\"note\":\"Deliver in the afternoon\"}";
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.test/v1/orders/812"))
                .timeout(Duration.ofSeconds(10))
                .header("Authorization", "Bearer " + token)
                .header("Content-Type", "application/json")
                .header("Accept", "application/json, application/problem+json")
                .method("PATCH", HttpRequest.BodyPublishers.ofString(payload))
                .build();

        try {
            HttpResponse<String> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

            int status = response.statusCode();
            String contentType = response.headers()
                    .firstValue("Content-Type").orElse("");
            System.out.println("HTTP status: " + status);
            System.out.println("Media type: " + contentType);

            if (status == 401) {
                System.out.println("Valid authentication required.");
                List<String> challenges = response.headers()
                        .allValues("WWW-Authenticate");
                System.out.println("Auth challenges: " + challenges);
                // Consider acquiring a new token only via supported flow.
            } else if (status == 403) {
                System.out.println("Operation denied.");
                List<String> challenges = response.headers()
                        .allValues("WWW-Authenticate");
                if (!challenges.isEmpty()) {
                    System.out.println("Auth scheme hints: " + challenges);
                }
                // Do not retry with same token or switch to an admin account.
            } else if (status == 404) {
                System.out.println("Object does not exist or is masked.");
            } else if (status == 409 || status == 412) {
                System.out.println("State/precondition conflict.");
            } else if (status >= 300 && status < 400) {
                System.out.println("Redirect present; inspect Location first.");
            } else if (status >= 200 && status < 300) {
                System.out.println("HTTP success; verify business contract.");
            } else {
                System.out.println("Handle error per status and API contract.");
            }

            // Can parse Problem Details if Content-Type matches;
            // do not log raw body/token as they may contain sensitive data.
        } catch (IOException e) {
            System.err.println("Transport/response reading error: "
                    + e.getClass().getSimpleName());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("Request interrupted.");
        }
    }
}
```

**Key points:**

1. Java `HttpClient.send()` can return an `HttpResponse` with status `403`; it **does not throw IOException just because the HTTP status is 4xx/5xx**.
2. `401` and `403` need separate branches: authentication challenge differs from authorization denial.
3. Bearer `insufficient_scope` can appear in `WWW-Authenticate` even on a **403** response. Yet not every 403 carries this header.
4. `BodyHandlers.ofString()` **buffers the body in memory**; use only for small, bounded responses in trusted contexts. For large responses or streaming, use appropriate handlers/limits/stream closing.
5. `Redirect.NEVER` avoids forwarding credentials to an uninspected Location.
6. An environment token is still a secret; never hard-code, log, or disable TLS verification.
7. The example uses a hypothetical endpoint; you cannot use it to test a real API's policies without a test environment and matching contract.

### 12.1. Why not parse WWW-Authenticate by splitting on commas?

A Bearer response carries:

```http
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:write"
```

This is **one challenge with multiple auth-params**. If a server supports multiple authentication schemes, `WWW-Authenticate` can also hold **multiple challenges** across the same or multiple header fields. Because commas serve multiple grammatical roles in HTTP, never call `String.split(",")` assuming each piece is a separate challenge.

Simple clients may just log sanitized diagnostic info; clients selecting authentication schemes automatically must use a standards-compliant parser/library.

### 12.2. JavaScript fetch: HTTP 403 is not a network exception

```javascript
async function updateOrderNote(orderId, accessToken, note) {
  const response = await fetch(
    "/v1/orders/" + encodeURIComponent(orderId),
    {
      method: "PATCH",
      headers: {
        "Authorization": "Bearer " + accessToken,
        "Content-Type": "application/json",
        "Accept": "application/json, application/problem+json"
      },
      body: JSON.stringify({ note }),
      redirect: "error"
    }
  );

  if (response.status === 401) {
    throw new Error("Re-authentication required via supported flow");
  }
  if (response.status === 403) {
    throw new Error("No permission to edit this order");
  }
  if (response.status === 404) {
    throw new Error("Order not found or inaccessible");
  }
  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }
  if (response.status === 204) return null;

  const mediaType = (response.headers.get("content-type") ?? "")
    .split(";", 1)[0].trim().toLowerCase();
  if (mediaType !== "application/json") {
    throw new Error("Response is not JSON per contract");
  }
  return response.json();
}
```

`fetch` usually **resolves a Response** for status `403`; Promise rejections normally indicate network/CORS errors or blocked redirects, not status 403 by default. This code **does not address acquiring/storing access tokens**. In browsers, evaluate XSS, CSRF, and token storage per architecture.

## 13. Pseudocode and Java policy: enforcing on the server

### 13.1. HTTP endpoint pseudocode

```text
PATCH /v1/orders/{orderId}:
    credential = extractSupportedCredential(request)
    if missing or invalid:
        return 401 + WWW-Authenticate challenge

    principal = trustedSecurityContext(credential)
    if principal lacks "orders:write":
        return 403 + optional Bearer insufficient_scope

    order = repository.findWithinTenant(
        orderId, principal.tenantId
    )
    if order is not visible:
        return 404              # limit cross-tenant object disclosure

    if not accessPolicy.canUpdate(principal, order):
        return 403              # or masked 404 per policy

    if request precondition is not met:
        return 412              # e.g., If-Match no longer matches

    applyValidatedAllowedFields(request.body, order)
    persistAtomicallyIfPolicyStillApplies(order)
    return 204
```

The pseudocode assumes a trusted authentication framework. Never treat a `principal` built from request `X-User-ID` as valid. Never bind fields from a JSON body directly to an entire entity without field-level authorization.

### 13.2. Pure Java policy to understand object-level authorization

The snippet below is standalone **authorization logic**, not a complete HTTP server. Compatible with Java 11, it shows why `scope=orders:write` is **necessary yet insufficient**:

```java
import java.util.Set;

public final class OrderAccessPolicy {
    static final class Principal {
        final String userId;
        final String tenantId;
        final Set<String> permissions;
        final boolean authenticated;

        Principal(String userId, String tenantId,
                  Set<String> permissions, boolean authenticated) {
            this.userId = userId;
            this.tenantId = tenantId;
            this.permissions = permissions;
            this.authenticated = authenticated;
        }
    }

    static final class Order {
        final String ownerId;
        final String tenantId;
        final String state;

        Order(String ownerId, String tenantId, String state) {
            this.ownerId = ownerId;
            this.tenantId = tenantId;
            this.state = state;
        }
    }

    static boolean canUpdate(Principal principal, Order order) {
        return principal != null
                && principal.authenticated
                && principal.permissions != null
                && principal.permissions.contains("orders:write")
                && order != null
                && principal.tenantId != null
                && principal.tenantId.equals(order.tenantId)
                && principal.userId != null
                && principal.userId.equals(order.ownerId)
                && "DRAFT".equals(order.state);
    }

    public static void main(String[] args) {
        Principal alice = new Principal(
                "alice", "shop-a", Set.of("orders:write"), true);

        Order ownDraft =
                new Order("alice", "shop-a", "DRAFT");
        Order bobOrder =
                new Order("bob", "shop-b", "DRAFT");
        Order ownShipped =
                new Order("alice", "shop-a", "SHIPPED");

        System.out.println(canUpdate(alice, ownDraft));   // true
        System.out.println(canUpdate(alice, bobOrder));    // false
        System.out.println(canUpdate(alice, ownShipped)); // false
    }
}
```

Explanation:

- `alice` holds permission `orders:write` in all three checks.
- With `ownDraft`, tenant, owner, and state all match → allow.
- With `bobOrder`, tenant/owner differ → deny despite valid permission.
- With `ownShipped`, policy permits editing only when DRAFT → deny.

**Important caveat:** in production, `Principal` must be constructed by a trusted authentication component; `Order` must come from properly scoped retrieval; policies may also check special roles, sharing, field-level permissions, MFA, or time. The `authenticated=true` literal in this demo **is not an authentication mechanism**. Never let the client supply this boolean.

### 13.3. Avoiding TOCTOU when policy depends on state

If `canUpdate` is evaluated outside a transaction, the order could transition from DRAFT to SHIPPED before the write runs. In real systems, updates may require a **conditional UPDATE** checking tenant, owner, and state:

```sql
UPDATE orders
SET note = :new_note
WHERE id = :order_id
  AND tenant_id = :trusted_tenant_id
  AND owner_id = :trusted_user_id
  AND state = 'DRAFT'
  AND version = :expected_version;
```

This is **illustrative SQL**; `:` parameters must be bound via prepared statements/ORM, never string-concatenated from input. Inspect the updated row count and map outcomes to appropriate statuses. `trusted_*` values must come from the trusted principal, **not from client-declared queries**.

Implementation rules also depend on concurrency needs and non-disclosure: 0 rows updated could mean missing record, different tenant, wrong state, or version conflict. Never rush to leak the exact reason to callers lacking permission on the object.

## 14. cURL practice: distinguishing invalid tokens from insufficient permissions

The `example.test` endpoints are illustrative only. Use a test environment you control with an API-targeted token and legitimately granted permissions.

```bash
# A. No token sent: expect 401 and WWW-Authenticate.
curl --http1.1 -i \
  https://api.example.test/v1/orders/812

# B. With token, try reading a permitted order.
curl --http1.1 -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Accept: application/json' \
  https://api.example.test/v1/orders/812

# C. Same token requesting an edit, may get 403.
curl --http1.1 -i -X PATCH \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/problem+json' \
  --data '{"note":"Deliver in the afternoon"}' \
  https://api.example.test/v1/orders/812

# D. An object outside tenant scope (in test data only).
curl --http1.1 -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  https://api.example.test/v1/orders/913

# E. Observe status only, avoiding printing sensitive bodies.
curl --http1.1 -sS -o /dev/null \
  -w 'HTTP=%{http_code}\n' \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  https://api.example.test/v1/orders/812
```

When analyzing:

1. **No token**: protected endpoints may return `401` with a challenge.
2. **Invalid/expired token**: may return `401` and `invalid_token`.
3. **Valid token lacking scope**: may return `403` and `insufficient_scope`.
4. **Scope present yet object outside tenant**: may return `403` or masked `404`.
5. **Token has sufficient permissions and operation succeeds**: status per contract, e.g., `200` or `204`.
6. **TLS/timeout**: may yield no response status; never assume that means `403`.

Never run `PATCH` against production merely to test unless you have authorization and safe test data. In real systems, use modifiable test records or a sandbox endpoint.

### 14.1. Safety when using cURL

- `-i` prints response headers/body; bodies may contain private data.
- `-v` or traces can print `Authorization`/cookies. Never share raw logs.
- Never place real tokens directly in shell history or source control.
- Never use `-k`/`--insecure` to skip TLS verification.
- Never enable `-L` with sensitive credentials without understanding redirects and credential forwarding.
- `$ACCESS_TOKEN` and `/dev/null` follow Unix shell syntax. PowerShell has its own environment variable/path syntax.

### 14.2. Read the status rather than searching for the word “forbidden”

Never assume status from a body saying:

```json
{"message":"Forbidden"}
```

A misimplemented server/proxy could return `200` with that body. Conversely, `403` might return HTML, Problem Details, or an empty body. Inspect the **actual received HTTP status, media type, challenge, and response-generating layer** before drawing conclusions.

## 15. Testing 403 policies systematically

A single test checking “regular user calling admin API gets 403” is insufficient. Permissions often depend on **subject, method, resource, tenant, state, and field**; a scenario matrix is needed.

| Test data | Request | Typical expectation |
|---|---|---|
| No credentials on protected API | `GET /orders/812` | 401 + appropriate challenge |
| Expired Bearer token | `GET /orders/812` | 401, possibly `invalid_token` |
| Valid token, read-only | `GET /orders/812` owned by user | May be 200 |
| Same read-only token | `PATCH /orders/812` | 403, possibly `insufficient_scope` |
| Write token, another user's object | `PATCH /orders/913` | 403 or masked 404; no data modified |
| Write token, cross-tenant object | `DELETE /orders/913` | 403/404; owner not disclosed |
| Write permission, right owner, order DRAFT | `PATCH /orders/812` | May be 200/204 if payload valid |
| Write permission, right owner, order SHIPPED | `PATCH /orders/812` | Denied per policy; 403 or defined business status |
| Allowed to edit note, not price | `PATCH` including `price` | Denied/validated properly; price unchanged |
| User role/permission revoked | `PATCH /orders/812` | Updated policy takes effect within designed window |
| Client self-declares `X-Role: ADMIN` | `PATCH /orders/812` | Privilege escalation blocked |
| Valid browser preflight | `OPTIONS` with CORS headers | CORS allowed, yet real PATCH still enforces AuthN/AuthZ |
| API gateway/WAF blocks request | Request with valid token | Distinguish gateway-level 403 from origin 403 |
| Wrong `If-Match` after passing authz | `PATCH` with stale ETag | May return 412 per contract without leaking unauthorized metadata |
| Conditional GET, user permission revoked | Matching `If-None-Match` | Never use 304 to bypass authorization |
| 403 response with streaming body | Client receives error | Body consumed/closed/canceled properly |

### 15.1. Test “nothing happened,” not only status codes

When a `PATCH` is rejected, tests should confirm:

1. **Appropriate status** (e.g., 403).
2. **Data remains unmodified** in the database, cache, event stream, and downstream systems.
3. No secondary side effects such as sending emails, processing payments, or firing webhooks.
4. Response leaks no secrets, cross-tenant object info, or internal policies.
5. Audit logs capture necessary traces **without containing tokens/passwords**.
6. Alternate endpoints leading to the same action are likewise protected.

If a server returns 403 **after already applying an update**, that is a severe bug: a denial HTTP status cannot undo mutated data.

### 15.2. Check permissions at the point of execution

Checking permissions in middleware filters out under-scoped requests early, yet **middleware rarely knows object state**. Resource services or domain policies must check where authoritative data resides.

For critical actions, tie policy checks to transactions/atomic updates and verified principal info. Never compute permissions on stale data and reuse that outcome across subsequent operations.

## 16. Scenario exercises with answers

### A — Valid token, cannot edit

```http
PATCH /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <TOKEN_CO_ORDERS_READ>
Content-Type: application/json

{"note":"Deliver early"}

HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:write"
Content-Length: 0

```

**Question:** Is this an authentication failure or authorization failure? Should the client refresh and resend with **the same token/permissions** forever?

### B — Invalid credentials

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Length: 0

```

**Question:** Why is this 401 instead of 403? Can you determine who owns order 812?

### C — Tenant-scoped permissions

```text
Alice has orders:read and a valid-audience token.
Alice belongs to tenant shop-a.
Order 913 belongs to Bob at tenant shop-b.
Backend returns 200 and Bob's data when Alice changes URL to /orders/913.
```

**Question:** Is the bug in token verification or object-level permission checking? What should be verified?

### D — Valid role, unsuitable state

```text
Alice has role CUSTOMER and owns order 812.
Policy permits editing orders when state=DRAFT.
Order transitioned to state=SHIPPED.
Alice sends PATCH /orders/812.
```

**Question:** Why are role and ownership insufficient? Is 403 the only option?

### E — Self-declared role header

```http
PATCH /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <TOKEN_CUA_ALICE>
X-Role: ADMIN
X-Tenant-ID: shop-b

```

**Question:** Can the server trust those two headers to elevate privileges?

### F — 403 with HTML body

```http
HTTP/1.1 403 Forbidden
Content-Type: text/html
Cache-Control: no-store

<html><body>Request blocked</body></html>
```

**Question:** Should a client requesting `Accept: application/json` parse the HTML as Problem Details? Did the Java controller definitely generate the 403?

### G — 403 from WAF

```text
Client receives 403.
Origin application has no entry for that request in access logs.
WAF has a rule blocking the request pattern.
```

**Question:** Which component should you investigate? Should you immediately upgrade the role in the database?

### H — Wrong method

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD
Content-Length: 0

```

**Question:** Does this status indicate an unsupported method or that the user lacks PATCH permission? Why not replace it arbitrarily with 403?

### I — Write token with wrong ETag

```http
PATCH /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <VALID_WRITE_TOKEN>
If-Match: "old-etag"
Content-Type: application/json

{"note":"Change note"}

HTTP/1.1 412 Precondition Failed
Content-Length: 0

```

**Question:** Is this an insufficient-permission error? Which check must happen before deciding to expose object metadata?

### J — Masking a resource

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Not Found","status":404}
```

**Question:** Can you definitively claim the resource does not exist? Why might an API return 404 instead of 403?

### K — Allowed CORS preflight

```text
Browser passes OPTIONS preflight for PATCH + Authorization.
Actual PATCH request has valid token without orders:write.
```

**Question:** Will PATCH execute? Did preflight grant permission?

### L — Cross-origin 403, yet JavaScript reports CORS

```text
Origin sends HTTP 403.
Response lacks expected Access-Control-Allow-Origin per policy.
Browser does not expose response to frontend.
```

**Question:** What error does the user see? Which hop should you inspect?

### M — Shared cache serves wrong response

```text
Alice GET /orders/812 -> 403 (lacking permission yet).
Admin grants Alice read permission.
Shared cache keeps serving cached 403 to Alice.
```

**Question:** What conditions need investigation? Will simply refreshing the token fix it?

### N — 403 after partial body already sent

```text
Server returns 200 and streams part of sensitive JSON.
Application then realizes user lacks permission
and tries to switch status to 403.
```

**Question:** Why is this a design bug? When must authorization occur?

### O — Field-level permissions

```json
{
  "note": "Deliver in the afternoon",
  "price": 0
}
```

**Question:** Alice has permission to edit `note`, not `price`. If the API checks `orders:write` and updates both fields, what is the flaw?

### P — Request timeout after write operation

```text
Client sends POST /v1/payments with valid token.
No HTTP response received due to timeout.
Client labels it 403 and stops processing.
```

**Question:** Did the client actually receive 403? Can you tell whether the payment occurred?

### Answers and explanations

1. **A:** Authorization failure: token scope is insufficient; `403 insufficient_scope` is the classic case. Do not infinitely retry with the same token.
2. **B:** Invalid authentication (wrong/expired token) → `401` with challenge. No owner/resource details can be inferred from this error.
3. **C:** **BOLA/IDOR** from missing object/tenant checks. Valid JWT verification cannot fix a missing resource-level policy.
4. **D:** State is a policy attribute, so ownership/role alone is insufficient. The API may return `403` when policy denies, or another fitting status if treated as a workflow conflict per contract.
5. **E:** No. Client-supplied headers are not trusted principals/roles. Gateways must strip/overwrite them and origins must enforce trust boundaries.
6. **F:** Do not parse HTML as JSON. The 403 may originate from a gateway/WAF; inspect Content-Type, request ID, and per-hop logs.
7. **G:** Inspect WAF/gateway rules and telemetry first; altering database roles may be completely unrelated and dangerous.
8. **H:** `405` means the method is unsupported by the target and carries `Allow`. `403` is a policy-based refusal to execute.
9. **I:** `412` signals a failed precondition, not missing permission. Ensure ETags/resource states are not leaked to unauthorized principals.
10. **J:** No. 404 could mean the resource does not exist or is masked to avoid disclosing its existence outside authorized scope.
11. **K:** No. CORS preflight does not grant object-level authorization; the real PATCH still requires `orders:write`.
12. **L:** The frontend sees a CORS/network error and cannot read the 403 status. Inspect response CORS headers on the origin/gateway and the blocking policy.
13. **M:** Check cache keys, freshness, `Cache-Control`, Authorization forwarding, revalidation, and update policies. Refreshing a token will not fix a misconfigured shared cache.
14. **N:** Once headers/body are sent, you cannot retroactively “take back” data or change the response status to 403. Permissions must be verified **before executing or emitting sensitive data**.
15. **O:** **Broken object property level authorization / mass assignment**: token holds partial write access yet the backend updates disallowed fields. Enforce principal-based whitelists/field policies.
16. **P:** Without an HTTP response, it cannot be called 403. Payment may already have been processed; use an idempotency key or status lookup per contract before retrying.

## 17. Practical checklist when encountering or implementing 403

1. **Identify the actual request:** method, URI, headers, principal, target object, and environment.
2. **Separate authentication from authorization:** valid credentials do not grant unlimited rights.
3. **Classify HTTP statuses:** `401` with challenge for missing/invalid credentials; `403` for policy denial; `404` when absent or concealed; `407` for proxies.
4. **Understand 403 limits:** servers may deny based on non-credential policies; never assume every 403 stems from roles.
5. **With Bearer:** `invalid_token` on 401 differs from `insufficient_scope` on 403; never retry the same token infinitely.
6. **Verify tokens thoroughly:** issuer, audience, expiry, signature/introspection, revocation, and token purpose per contract.
7. **Enforce permissions on the server:** scope, role, owner, tenant, state, relationship, action, and context.
8. **Prevent BOLA:** scope queries and validate object/tenant properly; never rely on unguessable IDs instead of authorization.
9. **Enforce field-level permissions:** return and update only authorized properties.
10. **Block before side effects:** authorization must hold before updates, events, emails, and sensitive data responses.
11. **Use transactions/conditional updates when needed:** prevent state changes between check and write.
12. **Respond safely on errors:** Problem Details with stable type/code; never leak owner, tenant, secrets, tokens, or stack traces.
13. **Do not assume WWW-Authenticate is mandatory on every 403:** emit only when scheme/contract applies, e.g., Bearer `insufficient_scope`.
14. **Pinpoint the 403-generating layer:** origin, gateway, WAF, CORS preflight, policy engine, or network restrictions.
15. **Protect trust boundaries:** never trust self-declared identity headers; secure internal context propagation.
16. **Control caching:** prevent invalid shared caching of private responses, especially masked 404s and recently updated permissions.
17. **Control redirects:** never forward Basic/Bearer credentials to a new origin without evaluating policy.
18. **Read HTTP responses properly:** status, Content-Type, body (when present), HEAD behavior, and stream completion.
19. **Separate HTTP from transport:** TLS/DNS/timeouts before headers are not 403.
20. **Test an authorization matrix:** same user across methods/objects, multiple tenants, roles, states, fields, missing/invalid tokens, and revoked policies.

**Conclusion:** HTTP **`403 Forbidden`** expresses that the server **understands yet refuses to execute the request**. In the central scenario of this lesson, the server identified the caller, yet **the principal's permissions are insufficient for the specific action/resource/context**. That is the critical distinction from **`401 Unauthorized`** (missing or invalid credentials), and it can sometimes be expressed as **`404` to conceal resources**. To handle it right, combine **credential verification, scope/role, object/tenant/field/state checks, HTTP statuses/challenges, safe error messages**, and control over gateways, caching, redirects, browsers, and connections. **Being logged in does not mean being permitted to perform every operation.**
