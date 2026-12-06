# Boundary Between Credential Transport Mechanisms and Business Validation

An application sends an HTTP request:

```http
POST /v1/orders/812/cancel HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
Content-Type: application/json
Accept: application/json, application/problem+json
Idempotency-Key: "cancel-812-req-7f3e"

{"reason":"Customer request"}
```

What happens if the Bearer token is valid, but the order has already been shipped and is therefore **no longer allowed to be cancelled under business rules**? The system cannot answer this merely by reading `Authorization`. A credential transported properly over HTTP **does not mean** the caller's identity has been verified, nor does it mean the caller is authorized to perform the operation or that the operation is valid in the current state.

At least four questions need to be separated:

1. **Credential transport:** Through which path does the credential travel — `Authorization`, `Cookie`, an API key header, a TLS client certificate, or another designed channel?
2. **Authentication (AuthN):** Is the credential genuine, still valid, matching the right issuer/audience/purpose, and mapped to a trusted principal?
3. **Authorization (AuthZ):** Does that principal have permission to perform **this action on this resource in the current tenant/context**?
4. **Business validation:** Do the order status, limits, data validity, preconditions, and business workflow permit executing the action right now?

For example, an Orders API can process the request as follows:

```text
Bearer token sent in the right header?       Yes
Token verified as valid?                     Yes
Principal is Alice?                          Yes
Alice allowed to act on order 812?           Yes
Order 812 is already SHIPPED, non-cancellable? Yes
Result: reject the operation per business rule
        (e.g., 409 Conflict per the API contract),
        do not treat the credential as invalid.
```

Conversely, a `POST /v1/orders/812/cancel` with an **invalid token** must be blocked at authentication **before exposing the internal state of the order**. Business rules should only be evaluated within an appropriate identity/authorization context.

The lesson **“Boundary Between Credential Transport Mechanisms and Business Validation”** belongs to the chapter **Authentication and Authorization**, in the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. It connects this boundary to the entire HTTP journey through **URL, method, status code, headers, body, protocol version, and connection**, along with caching, redirects, content negotiation, gateways, and transport error scenarios.

All hostnames like `example.test`, order IDs, tokens, keys, and data in this lesson are **hypothetical examples**, not real endpoints or credentials.

> **Core principle:** HTTP enables **carrying credentials** and expressing **processing outcomes**; a header, cookie, JWT claim, or HTTP status code by itself **does not replace** server-side identity verification, object/action permissions, and business invariants. Business authorization cannot be performed simply by checking whether a request “has a token”.

## 1. Four layers of responsibility: transport, identity, permission, business logic

### 1.1. Comparison table

| Layer | Question to answer | Relevant data | Failure example |
|---|---|---|---|
| **Credential transport** | Where did the client send the credential and is it protected from leakage? | HTTPS, header, cookie, mTLS, proxy hop | Token placed in URL query and leaked into logs |
| **Authentication** | Can a trusted identity/subject be verified? | Signature/introspection, issuer, audience, exp, session store | `401 Unauthorized` with Bearer `invalid_token` |
| **Authorization** | Does this subject have permission for the action/resource/tenant? | Scope, role, ownership, ABAC policy | `403 Forbidden` or masked `404` |
| **Business validation** | Is the operation valid according to current state and business rules? | Order status, inventory, limits, state transition, data | `409 Conflict`, `422 Unprocessable Content`, or business error per contract |

**Credential transport** is how the message reaches the server. **Authentication** is deciding whom to trust. **Authorization** is deciding who is allowed to do what. **Business validation** is deciding whether that action is valid given the current system and data.

### 1.2. Layers must cooperate without being conflated

```mermaid
flowchart TD
    A["HTTP request: URL, method, headers, body"] --> B["Transport / ingress checks: TLS, size, protocol"]
    B --> C{"Credential accepted?"}
    C -- "No" --> D["401 + WWW-Authenticate / 407 at proxy by layer"]
    C -- "Yes" --> E["Trusted principal / authentication context"]
    E --> F{"Principal allowed action/resource/tenant?"}
    F -- "No" --> G["403 or masked 404"]
    F -- "Yes" --> H["Parse / validate input + business state"]
    H --> I{"Business conditions satisfied?"}
    I -- "No" --> J["400/409/412/422/... per contract"]
    I -- "Yes" --> K["Execute transaction / side effect"]
    K --> L["200/201/202/204 or appropriate response"]
```

The diagram illustrates **boundaries of responsibility**, and does not require every framework to execute in a strict linear order. For example, minimal parsing to determine the method/route and protect request size can occur before authentication; some systems need a privacy policy so they **do not reveal a resource** prior to checking permissions.

### 1.3. “Having a credential” is merely a format observation

```http
Authorization: Bearer <UNTRUSTED_BYTES>
```

This header only states that the client **sent a value** formatted under the Bearer scheme. It **does not prove**:

- The token has not expired or been revoked.
- The signature, issuer, audience, and token purpose are correct.
- The user logged in with the required level of assurance.
- The user belongs to an authorized tenant.
- The scope permits the action on the specific order.
- The order is still cancellable.
- The JSON body is valid.

Even when a library has already validated the JWT, the server must still make **AuthZ and business** decisions.

### 1.4. “Status 200” also does not mean every business process is finished

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"orderId":812,"paymentStatus":"PENDING"}
```

HTTP 200 may mean **the status read request succeeded**, while the payment is still **PENDING**. Similarly, `202 Accepted` may mean the request was accepted for asynchronous processing, **without a final outcome yet**.

Do not conflate “authentication succeeded” with “HTTP success”, or “HTTP success” with “business process completed”.

## 2. Credential transport mechanisms: where information sits does not decide permissions

### 2.1. Bearer access token in Authorization

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ORDERS_ACCESS_TOKEN>
Accept: application/json

```

At the HTTP layer, `Authorization` carries credentials for a protected resource. For OAuth 2.0 Bearer (RFC 6750), the resource server must **verify the token according to the contract**, then evaluate scope, action, object, and tenant.

For example, a token with `scope=orders:read`:

- May allow GET on an order owned by the user.
- Does not by default allow PATCH/cancel on the order.
- Does not allow reading orders of another tenant merely because the token is valid.
- Does not bypass the policy “archived orders cannot be modified”.

### 2.2. A cookie only indicates the client sent a session identifier

```http
GET /v1/account HTTP/1.1
Host: app.example.test
Cookie: __Host-session=<SESSION_ID>

```

The server must look up the session store/verify the session token, evaluate idle/absolute expiry, logout/revocation, anti-CSRF policy for write requests, and establish the principal.

A browser can still retain a cookie even after the server session has expired. A valid session also does not automatically permit operations on every resource.

`Secure`, `HttpOnly`, and `SameSite` are attributes that **protect the scope/transmission/readability of cookies** under browser policy; they **do not replace authorization**.

### 2.3. An API key does not by itself prove end-user identity

```http
GET /v1/reports/monthly HTTP/1.1
Host: api.example.test
X-API-Key: <PROJECT_KEY>

```

If the provider uses a custom `X-API-Key` header, the key may identify a **client/project/service** rather than Alice or Bob. Do not treat a project key as proof that the operator is a specific user.

Even a key authorized to read reports still requires **business constraints** such as the report being in published state, the customer having an active contract, and time bounds.

### 2.4. mTLS client certificate

In mTLS, the server may request a client certificate at the TLS layer. A verified certificate can identify a **workload/device/service**, but does not necessarily identify the end-user using the application.

```text
TLS client certificate valid -> service identity known
Service calls /v1/orders/812/cancel
Still need action permission, tenant scope and business state.
```

If TLS termination sits at the gateway, the origin needs a **protected and trust-bound** mechanism to propagate identity context; never trust a self-declared `X-Client-Cert` header from an Internet client.

### 2.5. Origin 401 and proxy 407 are two separate authentication realms

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corp"
Content-Length: 0

```

`407` asks the client to authenticate to **use a forward proxy** via `Proxy-Authorization`. It **does not check business rules** of the Orders API. After CONNECT and TLS succeed, the origin may still send:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Length: 0

```

Do not copy the proxy password into `Authorization` or the origin access token into `Proxy-Authorization`. Distinguishing the **intended recipient** properly is part of boundary design.

### 2.6. Avoid credentials in URLs

**Avoid:**

```http
GET /v1/orders/812?access_token=<TOKEN> HTTP/1.1
Host: api.example.test

```

URLs can appear in browser history, access logs, tracing, analytics, redirects/referrers, and cache diagnostics. Moving tokens to headers/cookies per the contract avoids many URL risks, **but headers/cookies/bodies must also be redacted when logged**.

Some protocols temporarily use codes/signed capabilities in URLs, such as OAuth authorization code callbacks or presigned URLs. Those are **exceptions with dedicated purposes, lifetimes, and safeguards**, not the default pattern for Bearer API tokens.

### 2.7. Content-Type and Accept do not authenticate users

```http
POST /v1/orders/812/cancel HTTP/1.1
Content-Type: application/json
Accept: application/problem+json
Authorization: Bearer <ACCESS_TOKEN>

{"reason":"Customer request"}
```

`Content-Type` states **which media type the body belongs to**. `Accept` states which representations the client accepts. Neither field proves the user is authenticated, is authorized, or that the order state permits cancellation.

Even when the body is valid JSON, business policy may still reject it. Conversely, `401` might return an HTML body or `application/problem+json` depending on the gateway/contract; the client must inspect **the actual status and Content-Type received**.

## 3. Authentication: turning credential data into a trusted principal

### 3.1. Where verification happens

A request traverses:

```text
Client -> CDN/WAF -> API Gateway -> Orders Service
```

The gateway may verify the access token and pass a verified principal to the origin, or the origin may verify it directly. Regardless of the model, clearly define:

- Which component is **trusted** to verify credentials.
- Which **issuer/key/algorithm/audience** a JWT is verified against.
- Which **introspection/token store** is queried for opaque access tokens.
- How token expiration/revocation is handled.
- How the principal is represented and which hops it crosses.
- Who enforces object-level permissions.
- Who checks business invariants before writing data.

### 3.2. JWT validation must be comprehensive

Example of an **unverified** token payload:

```json
{
  "iss": "https://identity.example.test/",
  "aud": "orders-api",
  "sub": "alice",
  "scope": "orders:read orders:cancel",
  "iat": 1796000000,
  "exp": 1796003600
}
```

Base64URL decoding only reveals claims supplied by the sender. The resource server must verify the signature and allowed algorithm, trusted issuer/key source, audience, timestamps, purpose, and token profile conditions. **Never use a decoded payload as an authenticated identity**.

`scope` represents permissions granted by the issuer for the token, yet the server must still check **resource owner/tenant**, as well as business state.

### 3.3. OAuth 2.0, OIDC, and JWT serve different goals

- **OAuth 2.0:** authorization framework for accessing protected resources; access tokens are used with resource servers.
- **OIDC:** adds authentication for the client, using ID tokens to verify identity per OIDC.
- **JWT:** a claims/token format, not by itself a login workflow or permission engine.

Do not send an **OIDC ID token** to the Orders API as an access token merely because it has a valid signature. Do not send a refresh token to a resource API. Verify token purpose/audience specifically for the receiving component.

### 3.4. A Principal object should be created after verification

Example model:

```text
rawAuthorizationHeader: "Bearer <UNTRUSTED_TOKEN>"
             |
             v
TrustedAuthenticationVerifier
             |
             +-- FAIL -> 401 challenge
             |
             +-- PASS -> AuthenticatedPrincipal:
                        subjectId="alice"
                        tenantId="tenant-7"
                        issuerId="trusted-idp"
                        scopes=["orders:read","orders:cancel"]
                        authenticationStrength="..."
```

At the service layer, receive the **verified principal** rather than re-parsing the token string yourself or trusting a `sub` supplied in the request body.

### 3.5. Authentication strength is distinct from authorization

A user may be validly logged in with a password, while a “large transfer” action requires **fresh step-up authentication/MFA**. This is an **authentication assurance level** requirement tied to the action's policy, not merely a missing field in a JSON body.

Do not automatically treat any `amr` or `acr` claim as sufficient; interpret/validate them against the issuer, OIDC policy, and corresponding timestamps. After step-up, the server still checks account ownership and business limits.

### 3.6. Successful authentication does not grant unlimited permissions

A principal Alice with a valid session may still:

- Read Alice's orders but not Bob's.
- Be allowed to cancel an unshipped order, but not a shipped order.
- Be allowed to view an invoice, but not edit a reconciled amount.
- Access only data within her own tenant.
- Lack admin privileges despite having a corporate domain email.

**Permission controls must never be inferred from the ability to transport an authentication header.**

## 4. Authorization: subject, action, resource, and context

A complete authorization question takes the form:

```text
Can(subject, action, resource, context) ?

subject:
  principal Alice in tenant-7, authentication verified

action:
  orders.cancel

resource:
  order 812 belonging to tenant-7 and owner Alice

context:
  timestamp, authentication state, role, delegation,
  organization policy, access channel, risk score if present
```

### 4.1. Scope is not sufficient to determine object permission

Suppose a token is issued `orders:read`:

```http
GET /v1/orders/812 HTTP/1.1
Authorization: Bearer <ALICE_ACCESS_TOKEN>

```

The server must check **whether order 812 falls within the scope Alice is permitted to view**. A token with order-reading scope is not a license to read **every** order.

### 4.2. BOLA/IDOR: valid JWT but missing object-level check

A dangerous bug:

```text
Alice -> GET /v1/orders/812 -> 200 (Alice's order)
Alice -> GET /v1/orders/913 -> 200 (Bob's order)

Gateway:
  access token signature OK
  scope orders:read OK

Orders Service:
  looks up order by ID without checking owner/tenant
```

This is **Broken Object Level Authorization (BOLA)**, often associated with IDOR in APIs. Swapping the JWT library, moving the bearer token from query to header, or checking `exp` more strictly **does not fix this authorization gap**.

### 4.3. RBAC, ABAC, ownership, and policy

| Model | Example | Risk if used alone |
|---|---|---|
| **RBAC** | Role `SUPPORT` can view tickets | Role alone does not identify which customer's tickets |
| **ABAC** | Policy considers tenant, sensitivity, time, region | Untrusted claims/context or policy misconfiguration |
| **Ownership** | User only edits orders they own | Insufficient for delegated access/co-ownership |
| **Scope-based** | Token has `orders:cancel` | Scope does not tell whether the order has already shipped |
| **Relationship-based** | Delegate manages workspace | Relationships/expiry/revocation must be managed accurately |

Usually it is necessary to **combine** multiple criteria rather than choosing one model to replace all others.

### 4.4. Multi-tenant isolation

If the API uses:

```http
GET /v1/tenants/tenant-8/orders/812 HTTP/1.1
Authorization: Bearer <ALICE_TENANT_7_TOKEN>

```

the server must not trust `tenant-8` in the path simply because the user sent it. The tenant **must be bound to the verified principal and the actual resource**, or follow a verified delegation policy.

Even when a user holds the `ADMIN` role, determine **which tenant they administer**.

### 4.5. Return 403 or masked 404?

When a resource exists but the caller lacks permission, the server may return:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Forbidden","status":403}
```

or **404 Not Found** to avoid disclosing the object's existence:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Not Found","status":404}
```

The choice depends on the API contract and threat model. **A masked 404 does not replace permission checks**; it is merely how the outcome is presented to the caller.

### 4.6. Field-level authorization and response filtering

Alice may view an order summary while being barred from seeing:

- Payment card details.
- Internal fraud department notes.
- Recipient PII when unrelated to her role.
- Internal risk scores, system rule flags, or other tenants' data.

Do not serialize an entire entity into the JSON response just because GET is permitted. **Projection/field-level policies** and data minimization may be required.

### 4.7. AuthZ and business state have overlapping aspects

For example, the `orders.cancel` policy states:

- Alice can request cancellation of her own order.
- Support can cancel an order with internal delegation.
- An order in SHIPPED state cannot be cancelled.

The first two points concern **who may act**; the last concerns **business state**. Depending on design, a policy engine may evaluate both together, but code and tests must keep the **denial reason** clear so invalid states are not turned into “user lacks permission”.

### 4.8. Check permissions at the time of operation

A common bug:

```text
10:00  API verifies Alice is authorized and order is NEW.
10:01  Another worker transitions order to SHIPPED.
10:02  API still cancels order based on data read at 10:00.
```

This is a **time-of-check/time-of-use (TOCTOU)** hazard. The server needs to re-verify business invariants within a transaction, using optimistic locking/conditional updates or another concurrency mechanism. AuthZ at the start of the request **does not replace** write-time concurrency control.

## 5. Business validation: valid JSON and an authorized user are still not enough

Distinguish at least three groups of checks:

1. **Syntax and representation:** Is the body valid JSON? Is the media type supported? Do fields have the right types?
2. **Data and business semantics:** Is the amount valid, currency supported, inventory sufficient, order unshipped, payment method still valid?
3. **Consistency/concurrency:** Is the resource version still current, was the state unchanged by another request, was the idempotency key misused?

### 5.1. JSON can be syntactically valid yet fail business rules

```http
POST /v1/payments HTTP/1.1
Host: api.example.test
Authorization: Bearer <PAYMENT_ACCESS_TOKEN>
Content-Type: application/json

{"orderId":812,"amount":-250000,"currency":"VND"}
```

The token may be valid and the principal authorized to create payments, yet a **negative amount** violates business/data rules. The response may use `422 Unprocessable Content` when media type and syntax are understood but instructions cannot be processed semantically, or another status defined by the API contract.

Do not return `401` just because the body contains an invalid amount.

### 5.2. Order status is a state machine

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> CONFIRMED: confirm
    NEW --> CANCELLED: cancel
    CONFIRMED --> SHIPPED: ship
    CONFIRMED --> CANCELLED: cancel (if policy allows)
    SHIPPED --> DELIVERED: deliver
    DELIVERED --> RETURN_REQUESTED: request return
    CANCELLED --> [*]
```

If an order is already SHIPPED, `cancel` is no longer among valid transitions. This is a **business invariant**, even when the principal has `orders:cancel`.

SHIPPED state may lead to `409 Conflict` due to conflict with the resource's current state (per contract); it does not mean the token was revoked.

### 5.3. Business rules differ from authorization rules

| Scenario | AuthN | AuthZ | Business validation | Illustrative outcome |
|---|---|---|---|---|
| Missing access token on protected POST | Fails | Does not evaluate private resource | Does not leak order state | 401 + challenge |
| Forged token | Fails | Claims untrusted | Action not executed | 401 |
| Alice cancels Bob's order | Succeeds | Fails | Does not leak Bob's state | 403 or masked 404 |
| Alice cancels her own NEW order | Succeeds | Succeeds | Succeeds | 200/204 or contract status |
| Alice cancels her own SHIPPED order | Succeeds | Succeeds | Fails | 409 per contract |
| Alice creates payment with negative amount | Succeeds | Succeeds | Fails | 422 per contract |
| Alice sends malformed JSON | May be authenticated | May be authenticated | Cannot parse | 400 per contract |
| Alice PUTs with stale If-Match | Succeeds | Succeeds | Concurrency precondition fails | 412 |
| Valid API key but quota exceeded | Succeeds at key identity | Depends on API | Rate-limit policy | 429, possibly Retry-After |

### 5.4. Do not let business logic decode the Authorization header itself

**Avoid:**

```java
// WRONG PSEUDOCODE:
String rawToken = request.header("Authorization");
String userId = decodeJwtWithoutVerify(rawToken).get("sub");
Order order = orderRepository.findById(id);
order.cancel(); // missing permission and state checks
```

**Do** separate boundaries:

```text
HTTP security filter / gateway:
    parse credential -> verify -> trusted principal

Authorization layer:
    check principal/action/resource/tenant

Business application service:
    load current aggregate/version
    validate invariants
    execute atomic transition

HTTP adapter:
    map outcome -> status + safe response
```

Even if the same service handles multiple steps, **it still needs to keep logic and trusted input data distinct**.

### 5.5. “Client validated it” does not replace server validation

The frontend can disable the Cancel button when an order is SHIPPED, or show a limit warning. However:

- Another HTTP client can call the API directly.
- Users can modify requests via DevTools.
- Resource state can change after the UI renders.
- An older mobile app may not have received new business rules yet.
- Proxies/retries may re-send an unintended action.

**The server must enforce policies and invariants** using trusted data at processing time.

### 5.6. Do not trust self-declared business fields from the client

Example body:

```json
{
  "orderId": 812,
  "ownerId": "alice",
  "tenantId": "tenant-7",
  "status": "NEW",
  "amount": 250000
}
```

Never trust `ownerId`/`tenantId`/`status` merely because the body states them. The server must load owner/tenant/state **from protected storage**, check identity, and honor the update contract. For update/patch endpoints, prevent **mass assignment** where a client can modify owner, role, price, or risk score fields.

### 5.7. Protect transactions from races

Optimistic locking example:

```http
PATCH /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
If-Match: "order-v7"
Content-Type: application/json

{"shippingAddress":"..."}
```

If the order has already changed to `order-v8`, the server can return:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Precondition Failed","status":412}
```

`412` relates to a failed HTTP precondition; it does **not** prove the token is invalid. `428 Precondition Required` may be used by an API when requiring callers to provide a condition like `If-Match` prior to updating.

### 5.8. Idempotency protects business intent

```http
POST /v1/payments HTTP/1.1
Host: api.example.test
Authorization: Bearer <PAYMENTS_ACCESS_TOKEN>
Idempotency-Key: "pay-812-uuid-7a2b"
Content-Type: application/json

{"orderId":812,"amount":250000,"currency":"VND"}
```

If a request reaches the origin and the server commits, but the client loses the response, retrying the POST can create duplicate payments. An **idempotency key** per the API contract helps the server recognize the **same logical operation**:

- Retries must use the **same key** and consistent payload.
- New keys are used for new operations.
- The server needs atomic deduplication/operation fingerprinting and a retention policy.
- Deduplication does not replace AuthN/AuthZ; appropriate credential/tenant checks must still run when returning a cached outcome.
- Gateway/proxy retries must also respect retry budgets/idempotency.

**A successful token refresh does not prove the earlier payment POST was never processed**.

### 5.9. Do not conflate data validation errors with authorization errors

An error like `{"reason":"too long"}` or `amount < 0` should not be hidden under an `"unauthorized"` message just because an application conveniently returns a single code for all errors. Doing so:

- Causes clients to refresh tokens unnecessarily.
- Obscures the real business rule.
- Makes monitoring and contract tests harder.
- Causes SDKs to retry requests that cannot succeed with unchanged input.

Map errors to an appropriate **status and machine-readable code**, without leaking private resource information or unnecessary internal policy details.

## 6. Choosing HTTP status: transport, authentication, authorization, or business logic?

An HTTP status is the **protocol-layer result of an HTTP request**, not the entire business outcome. Still, choosing the right status helps the client know **whether to re-supply credentials, fix the request, resolve a conflict, or retry**.

### 6.1. Scenarios and interpretation table

| Status | Appropriate context | Should not be interpreted as |
|---|---|---|
| **`200 OK`** | GET succeeded or action returned a representation successfully | Every asynchronous workflow has finished |
| **`201 Created`** | Resource created successfully, possibly with `Location` | Credentials were granted for every new resource |
| **`202 Accepted`** | Request accepted for processing, no final result yet | Business process has definitely completed |
| **`204 No Content`** | Action succeeded with no response content | Missing body error requiring retry |
| **`400 Bad Request`** | Malformed syntax/invalid request framing or input unparseable per contract | Every error is due to authentication |
| **`401 Unauthorized`** | Protected resource requires valid credentials | Valid user whose order already shipped |
| **`403 Forbidden`** | Server understood request but refuses it; typically authorization/policy | Definitely an expired token |
| **`404 Not Found`** | Resource absent or existence concealed for permissions | Proof the object definitely never existed |
| **`405 Method Not Allowed`** | Resource does not support method; response needs `Allow` | Request is missing a token |
| **`406 Not Acceptable`** | Cannot produce representation matching negotiation per contract | Invalid credentials |
| **`407 Proxy Authentication Required`** | Proxy requires separate authentication | Orders API rejecting business logic |
| **`408 Request Timeout`** | Server did not receive complete request within allotted time | Expired token |
| **`409 Conflict`** | Operation conflicts with current resource state | Invalid JSON syntax or wrong API key |
| **`412 Precondition Failed`** | `If-Match`/request precondition failed | Missing scope |
| **`415 Unsupported Media Type`** | Request content media type unsupported | Business state error |
| **`422 Unprocessable Content`** | Media type/syntax understood but content cannot be processed semantically | Missing credentials |
| **`425 Too Early`** | Early-data replay risk per HTTP semantics | Authorization error |
| **`428 Precondition Required`** | Server requires conditional request | 401 from missing Bearer token |
| **`429 Too Many Requests`** | Rate limit/quota | Any issue fixed by getting a new token |
| **`500 Internal Server Error`** | Unhandled server error | Error client can definitely fix via different input |
| **`502 Bad Gateway` / `504 Gateway Timeout`** | Intermediary hit upstream error/timeout | Proof the origin did not perform side effects |
| **`503 Service Unavailable`** | Service temporarily unavailable | User lacking permission |

An API may pick different mappings for specific application errors. Keep the **contract consistent** and avoid subverting the fundamental meaning of status codes. For example, a resource that does not support `PUT` should not return `401` to mask every method error without an appropriate security reason; nor should private resource details be disclosed before AuthZ.

### 6.2. 401: origin authentication challenge

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Length: 0
Cache-Control: no-store

```

Under the HTTP authentication framework, a 401 response must include **at least one applicable `WWW-Authenticate` challenge**. For Bearer, when a token was sent but rejected, one may use:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Length: 0

```

`invalid_token` does not necessarily mean expired; it can also stem from revocation, wrong audience/purpose, or failed verification.

### 6.3. 403: insufficient permissions

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:cancel"
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Forbidden","status":403}
```

A valid token missing a scope is an example of an **authorization failure**. Depending on policy, rejection may stem from owner/tenant/role without exposing every detail. Do not refresh tokens endlessly or try admin credentials to bypass 403.

### 6.4. 409: authorized principal but action conflicts with state

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-9f31

{
  "type": "https://api.example.test/problems/order-not-cancellable",
  "title": "Order cannot be cancelled in its current state",
  "status": 409,
  "code": "ORDER_STATE_CONFLICT",
  "requestId": "req-9f31"
}
```

This is an **illustrative contract choice**: the order currently does not accept a cancel transition. Do not return `401 invalid_token` for this error, as the client may be using a completely valid credential.

### 6.5. 422: syntactically valid content violating business constraints

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-payment-amount",
  "title": "Invalid payment amount",
  "status": 422,
  "code": "INVALID_AMOUNT"
}
```

A value like `amount=-250000` is an example of checking data semantics. **`422` is not mandatory for every validation error**, but when used it must have clear meaning and omit sensitive internal details.

### 6.6. 400 and 415: must the body be read before knowing syntax errors?

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{"items": [
```

If JSON is malformed, `400` may be appropriate. If the request declares an unsupported media type:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/xml

<order><item>1</item></order>
```

the server may return `415 Unsupported Media Type`. These errors belong to **format/representation**, not Bearer token failure.

**Validation order must avoid side channels:** parse only minimally to protect HTTP framing/size and safely dispatch, without exposing business state/field-level errors to an unauthorized principal. Some endpoints require authentication before checking body details to avoid disclosing schemas.

### 6.7. 405 and the Allow header

```http
POST /v1/orders/812 HTTP/1.1
Host: api.example.test

HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PATCH
Content-Length: 0

```

`Allow` describes the methods supported by the target resource under HTTP semantics; it is **not a list of methods the current user is authorized to invoke**. That a method is allowed at the HTTP level does not prove Alice is authorized to PATCH Bob's order.

### 6.8. 412/428: concurrency precondition

```http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json

{"type":"about:blank","title":"Precondition Required","status":428}
```

The server may require updates based on `If-Match` to avoid overwriting someone else's changes. When a precondition is present but the ETag mismatches, `412` may be appropriate.

HTTP preconditions are evaluated according to **precondition semantics** and authorization; `If-Match` does not substitute for permissions. A client can be **authorized to modify** yet still receive 412 because its version of the data is stale.

### 6.9. 429/503 and Retry-After

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Length: 0

```

This is a **rate-limiting** issue, not an “expired token”. `Retry-After` can be a number of seconds or an HTTP-date, guiding wait time, while the client still needs a retry budget/deadline and method safety checks.

`503` signals temporary service unavailability. For a payment `POST` already sent that times out or hits 504, **the absence of a response does not prove no side effect occurred**; idempotency and reconciliation are needed.

### 6.10. 202 and asynchronous business outcomes

```http
HTTP/1.1 202 Accepted
Location: /v1/jobs/job-102
Content-Type: application/json
Cache-Control: no-store

{"jobId":"job-102","state":"QUEUED"}
```

`202` can indicate **the request was accepted but has not finished processing**. The client should not record the payment/order as completed solely because of status 202.

A design may offer a job/status endpoint, callback/webhook, and idempotency/reconciliation. Authorization to view job status must still be checked.

## 7. Problem Details: separating protocol status from business codes

**RFC 9457** defines `application/problem+json` to represent HTTP error details. The body may contain:

```json
{
  "type": "https://api.example.test/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "detail": "This operation is not available for the current state.",
  "instance": "/problems/occurrences/req-9f31",
  "code": "ORDER_NOT_CANCELLABLE",
  "requestId": "req-9f31"
}
```

**Notes:**

- `type` identifies the **problem type**, optionally an accessible documentation URI.
- `title` is a short summary of the error type.
- `status` in the body is **advisory**, not a replacement for the actual HTTP status.
- `detail` may vary by context/language; clients should not drive logic by matching free-form text.
- `instance` may identify the specific occurrence; do not include URLs containing tokens or unnecessary private data.
- `code` and `requestId` are **extension members per the API contract**, not mandatory parts of the standard.

### 7.1. Do not use error bodies to leak authentication data

**Avoid:**

```json
{
  "title": "Unauthorized",
  "detail": "Submitted token eyJ... is invalid",
  "ownerEmail": "bob@example.test",
  "stackTrace": "AuthFilter.parse(AuthFilter.java:91)"
}
```

**Do:** return concise responses, safe error codes, request ID, and appropriate HTTP challenges. Log internally via an **allowlist**; never write raw `Authorization`, `Cookie`, `Proxy-Authorization`, passwords, queries containing secrets, or refresh tokens.

### 7.2. Do not let clients infer errors from potentially localized messages

```text
HTTP status: 409
problem.type: /problems/order-state-conflict
problem.code: ORDER_NOT_CANCELLABLE
problem.title: "Không thể hủy đơn ở trạng thái hiện tại"
```

If `title` switches to English, the client still handles the error by **contracted status/type/code**. Business decisions must not depend on a fixed localized sentence.

### 7.3. AuthN/permission and business errors can both use problem+json

`Content-Type: application/problem+json` does **not** indicate which layer an error belongs to. A 401, 403, 409, 422, or 500 can all use Problem Details. Inspect **HTTP status + WWW-Authenticate if an auth challenge + type/code** per the contract.

### 7.4. Content negotiation does not change status meaning

A client may send:

```http
Accept: application/json, application/problem+json
Accept-Language: vi
```

The server may choose a response format per contract. A gateway or proxy may return HTML or an empty body even when the client requested JSON, so the client must inspect the **actual received Content-Type**. `Accept` does not renew tokens, elevate scopes, or change business state.

### 7.5. Responses without a body

- `HEAD`: no response content per method semantics.
- `204 No Content`: no content.
- `304 Not Modified`: no content, used for revalidation.

Do not force clients to parse JSON from HEAD/204/304. **A matching ETag does not grant access**; cache reuse of a body must obey authentication/authorization policies.

## 8. Java architecture: keeping boundaries across HTTP adapter, security layer, and domain service

A Java service can be organized as:

```text
HTTP request
  |
  +--> HTTP adapter:
  |      parse method, route, headers, body, content negotiation
  |
  +--> Authentication middleware:
  |      verify credential/session -> AuthenticatedPrincipal
  |
  +--> Authorization policy:
  |      action/resource/tenant/owner check
  |
  +--> Application service:
  |      validate business input and current state
  |      perform transaction / publish event via reliable pattern
  |
  +--> HTTP response adapter:
         map typed outcome to status + safe problem/representation
```

**Key point:** the business application service **does not trust raw HTTP headers on its own**. It receives a **verified principal** and parsed input, then checks additional conditions that the transport layer cannot know.

### 8.1. Java 11: business domain does not read the Authorization header

Standalone Java class example illustrating policy and business transition. **`Principal` in the demo is constructed manually to test rules; in production only a trusted security layer may create a principal after token/session verification.** Do not use this snippet as real authentication middleware.

```java
import java.util.Set;

public final class OrderAuthorizationAndBusinessDemo {
    enum OrderState {
        NEW, CONFIRMED, SHIPPED, DELIVERED, CANCELLED
    }

    enum Outcome {
        CANCELLED, UNAUTHENTICATED, FORBIDDEN,
        NOT_FOUND, INVALID_REASON, STATE_CONFLICT
    }

    // The trusted security layer is responsible for creating the principal.
    // This demo contains no JWT decoding or simulated token verification.
    static final class Principal {
        final String subjectId;
        final String tenantId;
        final Set<String> scopes;

        Principal(String subjectId, String tenantId,
                  Set<String> scopes) {
            this.subjectId = subjectId;
            this.tenantId = tenantId;
            this.scopes = Set.copyOf(scopes);
        }
    }

    static final class Order {
        final long id;
        final String ownerId;
        final String tenantId;
        OrderState state;

        Order(long id, String ownerId, String tenantId,
              OrderState state) {
            this.id = id;
            this.ownerId = ownerId;
            this.tenantId = tenantId;
            this.state = state;
        }
    }

    static Outcome cancel(
            Principal principal, Order order, String reason) {

        // AuthN: caller must have a verified principal.
        if (principal == null) {
            return Outcome.UNAUTHENTICATED;
        }

        if (order == null) {
            return Outcome.NOT_FOUND;
        }

        // AuthZ: do not disclose orders outside tenant/owner.
        if (!principal.tenantId.equals(order.tenantId)
                || !principal.subjectId.equals(order.ownerId)) {
            return Outcome.NOT_FOUND; // masked 404 per demo policy
        }

        // AuthZ: action permission.
        if (!principal.scopes.contains("orders:cancel")) {
            return Outcome.FORBIDDEN;
        }

        // Validation: input meets business requirements.
        if (reason == null || reason.isBlank()
                || reason.length() > 200) {
            return Outcome.INVALID_REASON;
        }

        // Business invariant: state must be cancellable.
        if (order.state != OrderState.NEW
                && order.state != OrderState.CONFIRMED) {
            return Outcome.STATE_CONFLICT;
        }

        // In-memory simulation only. In production,
        // state check + write must be atomic/transactional.
        order.state = OrderState.CANCELLED;
        return Outcome.CANCELLED;
    }

    static int httpStatus(Outcome outcome) {
        switch (outcome) {
            case CANCELLED:
                return 204;
            case UNAUTHENTICATED:
                return 401;
            case FORBIDDEN:
                return 403;
            case NOT_FOUND:
                return 404;
            case INVALID_REASON:
                return 422;
            case STATE_CONFLICT:
                return 409;
            default:
                return 500;
        }
    }

    public static void main(String[] args) {
        Principal alice = new Principal(
                "alice", "tenant-7",
                Set.of("orders:read", "orders:cancel"));

        Order ownNew = new Order(
                812, "alice", "tenant-7", OrderState.NEW);
        Order ownShipped = new Order(
                813, "alice", "tenant-7", OrderState.SHIPPED);
        Order bobOrder = new Order(
                914, "bob", "tenant-8", OrderState.NEW);

        System.out.println(httpStatus(
                cancel(alice, ownNew, "Customer request"))); // 204
        System.out.println(httpStatus(
                cancel(alice, ownShipped, "Late request")));  // 409
        System.out.println(httpStatus(
                cancel(alice, bobOrder, "Not mine")));        // 404
        System.out.println(httpStatus(
                cancel(null, ownNew, "No principal")));      // 401
    }
}
```

This code compiles on **Java 11+** using `Set.of` and `String.isBlank`. It intentionally avoids HTTP frameworks or databases to highlight that business steps **receive a trusted principal** rather than reading a raw Bearer token.

### 8.2. Why not return 200 for every Outcome?

An API might return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"success":false,"error":"TOKEN_EXPIRED"}
```

That hides an HTTP authentication failure and breaks HTTP client, caching, retry, and monitoring expectations. For a protected resource, use `401` and an appropriate challenge for missing/invalid credentials, `403` when unauthorized, and `409` for state conflicts per the contract.

However, a **business status inside the representation** remains valid when an HTTP GET **successfully reads data**, such as `{"paymentStatus":"PENDING"}`. Not every field named `status` in JSON is an error.

### 8.3. Processing order must avoid information disclosure

In the demo, the owner/tenant check occurs **before reporting a state conflict**. If reversed:

```java
// INTENTIONALLY WRONG PSEUDOCODE
if (order.state == SHIPPED) return STATE_CONFLICT;
if (!isOwner(principal, order)) return FORBIDDEN;
```

Alice could distinguish whether Bob's order is SHIPPED or NEW from the HTTP response. Checking authorization before returning **business details** helps limit side channels.

**Note:** Real systems must choose a resource concealment policy, enforce row-level tenant isolation, and avoid improper timing/data discrepancies, rather than merely ordering `if` statements.

### 8.4. Transaction boundaries do not sit in HTTP headers

The demo mutates `order.state` in memory without handling multiple threads or a database. Production requires:

- Loading resources with trusted tenant scoping.
- Checking permissions and business state close to the update point.
- Updating atomically or using optimistic locking/versioning.
- Preventing lost updates; adding unique constraints where needed.
- Handling events/outbox if downstream messages exist.
- Deduplicating logical operations across retries.
- Never treating a bearer token/session as a transaction lock.

### 8.5. AuthenticatedPrincipal must have a trusted origin

A public method accepting JSON:

```json
{"subjectId":"admin","tenantId":"tenant-1","scopes":["orders:cancel"]}
```

must not construct a trusted principal solely from this body. Likewise, client-sent headers:

```http
X-Authenticated-User: admin
X-Scopes: orders:cancel
```

do not replace security middleware. The gateway must **strip/overwrite identity headers**, and the origin only accepts verified identity context arriving across a protected connection/trust boundary.

### 8.6. Do not let exception serializers leak secrets

On validation failure, avoid:

```text
Invalid order request:
Authorization: Bearer <TOKEN>
body: {... "password": "<PASSWORD>" ...}
stackTrace: internal.auth.SignatureVerifier.java:112
```

Return safe Problem Details and log **request ID, route template, and policy reason code** on an allowlist basis. Never log raw URI/query strings, Cookies, Authorization headers, or token endpoint payloads.

## 9. Java 11 HTTP client: read status then act at the right layer

The following example illustrates a client sending GET, classifying statuses, and **not automatically refreshing tokens due to a business conflict**. Endpoints and tokens are hypothetical. This is not an OAuth library; applications must obtain tokens via valid flows.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class HttpLayerAwareClient {
    public static void main(String[] args) {
        String token = System.getenv("ACCESS_TOKEN");
        if (token == null || token.isBlank()) {
            System.err.println("Missing sandbox ACCESS_TOKEN");
            return;
        }

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://api.example.test/v1/orders/812"))
                .timeout(Duration.ofSeconds(10))
                .header("Authorization", "Bearer " + token)
                .header("Accept",
                        "application/json, application/problem+json")
                .GET()
                .build();

        try {
            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());
            int status = response.statusCode();

            if (status == 401) {
                System.out.println("Authentication challenge: "
                        + "verify credential flow, don't retry forever");
            } else if (status == 403) {
                System.out.println("Authorization denied; not a token refresh fix");
            } else if (status == 404) {
                System.out.println("Not found or intentionally concealed");
            } else if (status == 409 || status == 412
                    || status == 422) {
                System.out.println("Business/data/precondition issue");
            } else if (status == 429 || status == 503) {
                System.out.println("Rate/server availability; use bounded policy");
            } else if (status >= 300 && status < 400) {
                System.out.println("Inspect redirect before forwarding token");
            } else if (status >= 200 && status < 300) {
                System.out.println("HTTP request succeeded");
            } else {
                System.out.println("Handle HTTP " + status
                        + " by API contract");
            }
        } catch (IOException ex) {
            System.err.println("Transport error: "
                    + ex.getClass().getSimpleName());
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            System.err.println("Interrupted; do not continue retry");
        }
    }
}
```

### 9.1. Points this example intentionally highlights

1. `HttpResponse` carries an **actual HTTP status** when a response is received; `IOException` can happen when DNS/TLS/connect/stream fails and **is not automatically HTTP 401**.
2. `401` relates to credential authentication; `403` relates to permission/policy; `409/412/422` relate to business/data/preconditions per contract.
3. `429/503` require retry budgets/deadlines/backoff when appropriate; never swap credentials to bypass quotas.
4. `Redirect.NEVER` enables inspecting `Location` before sending `Authorization` to a new origin.
5. `BodyHandlers.discarding()` consumes a bounded response body; do not leave failed HTTP streams unclosed.
6. Never log raw Bearer tokens, raw request objects, or error bodies.
7. The code demonstrates **GET** only; do not apply the exact same retry policy to POST/PATCH requests with side effects.

### 9.2. What if the client wants to read Problem Details?

A client can use `BodyHandlers.ofString()` with **response size limits and Content-Type checks** per the library/contract, then parse `application/problem+json`. Error bodies may be HTML from a gateway or empty on 401/403/HEAD; do not parse JSON before checking.

`status` inside a Problem Details body is advisory and **must not be treated as the actual HTTP status** if it conflicts with `response.statusCode()`.

### 9.3. Do not automatically call the token endpoint on every 4xx

Example:

```text
401 Bearer invalid_token:
  may refresh/reauth via permitted flow, with retry limit

403 insufficient_scope / BOLA:
  check permissions, do not keep rotating tokens to bypass

409 order state conflict:
  display current state, do not call /token

412 stale ETag:
  re-read resource/merge per policy, do not call /token

422 invalid amount:
  fix input, do not call /token

429 quota:
  wait per Retry-After/budget, do not rotate tokens to increase quota
```

Knowing clearly **which layer is responsible** helps clients react properly and avoids turning business errors into security/reliability failures.

## 10. Full request journey: HTTP → identity → policy → business logic

Suppose Alice wants to cancel order 812 belonging to Alice herself. This is a `POST` request with side effects; the endpoint may use an idempotency key per contract to reduce duplication risk.

### 10.1. Sequence from client to database

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant S as Orders Service
    participant P as AuthZ Policy
    participant DB as Database
    C->>G: POST /orders/812/cancel + Bearer + JSON
    G->>G: Check TLS, request routing, verify credential (if responsible)
    alt Invalid credential
        G-->>C: 401 + WWW-Authenticate
    else Trusted principal
        G->>S: Forward request + protected identity context
        S->>DB: Load order scoped by tenant
        DB-->>S: Owner, current state, version
        S->>P: Can(principal, cancel, order, context)?
        alt Unauthorized
            P-->>S: DENY
            S-->>C: 403 or masked 404
        else Authorized
            P-->>S: ALLOW
            S->>S: Validate reason, state transition
            alt Order already SHIPPED
                S-->>C: 409 order-state-conflict
            else Order cancellable
                S->>DB: Atomic update + version/idempotency check
                DB-->>S: Commit success
                S-->>C: 204 No Content
            end
        end
    end
```

**Reading the diagram:** the gateway may verify credentials, yet **the Orders Service must still enforce resource ownership and business state**. If the gateway forwards the principal in an internal header, the origin must know it is a trusted context rather than accepting a forged header injected by a client.

### 10.2. Same request URL, different outcomes

| Request | Token/session | Alice's permission | Order state | Illustrative response |
|---|---|---|---|---|
| POST cancel order 812 | Absent | Unknown | Undisclosed | 401 |
| POST cancel order 812 | Wrong issuer/audience | Untrusted | Undisclosed | 401 |
| POST cancel order 812 | Valid | Missing `orders:cancel` | Undisclosed | 403 |
| POST cancel Bob's order 913 | Valid | Not owner | Undisclosed | 404 masked |
| POST cancel Alice's order 812 | Valid | Yes | SHIPPED | 409 |
| POST cancel Alice's order 812 | Valid | Yes | NEW | 204 |
| POST cancel Alice's order 812 | Valid | Yes | NEW but malformed JSON | 400 per contract |

Actual checking order must balance performance, request parsing, framework mechanics, and privacy. Never emit a **business state error** to a user not authorized to know about the resource.

### 10.3. Policy and business state changing between attempts

First request:

```text
10:00:00 Alice granted orders:cancel
10:00:01 Order 812 in NEW state
10:00:02 Server commits CANCELLED, response lost on network
```

Retry request:

```text
10:00:05 Client retries POST after seeing no response
10:00:06 Server sees order is already CANCELLED
```

If the endpoint uses a **stable idempotency key**, the server can return the stored result per contract without producing extra side effects. Without one, the retry may return 409 or trigger another unintended action.

**Transport uncertainty and business operation outcome are not the same.** Clients must not assert “the operation failed” merely due to a timeout, even if the bearer token remains valid.

## 11. Gateways, reverse proxies, and trust boundaries

### 11.1. Gateway authenticating on behalf of origin does not remove AuthZ responsibility

A common topology:

```text
Public client
    |
    v
API Gateway
    |-- verify token, reject 401
    |-- rate limit 429 / WAF policy 403
    |-- strip untrusted identity headers
    v
Orders Service
    |-- read verified principal
    |-- enforce owner/tenant/action
    |-- validate order state / input
    v
Data store
```

**Mistake:** skipping all owner/tenant checks in Orders Service because the gateway already verified the JWT. A valid Alice token could be used to access Bob's resources if the service omits object-level permission checks.

### 11.2. Trusted headers require a trusted source

A malicious client may send:

```http
GET /v1/orders/913 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ALICE_TOKEN>
X-Verified-User: bob
X-Tenant-ID: tenant-8

```

If the origin trusts a client-supplied `X-Verified-User`, an attacker can bypass authorization. The gateway must **strip/overwrite headers reserved for verified identity** at the trust boundary; the origin trusts them only over a protected channel, such as internal mTLS or a signed context with a proper validator.

**Never substitute header presence for verification.**

### 11.3. Forward proxy differs from API gateway

A forward proxy may demand:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corp"
Content-Length: 0

```

That checks permission to use the **proxy network path**, not the Order cancel policy. After the proxy accepts CONNECT and the client establishes TLS to the origin, the Orders API still requires its own authentication/authorization.

Specifically, a certificate/TLS failure before any HTTP response **is neither 401 nor 407**, and must not be fixed by disabling TLS validation.

### 11.4. Endpoint passes AuthN at gateway but fails in service

A request can pass through the gateway successfully and then receive:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{"type":"about:blank","title":"Conflict","status":409}
```

Do not log “JWT validation failed” for a 409, and do not blame gateway authentication when the Orders Service reports a state conflict.

Conversely, if the client receives 401 and the service controller has no request log, the gateway/WAF may have blocked it upstream of the origin. **Per-hop request IDs/traces** are far more reliable than guessing from a single status code.

### 11.5. Identity downstream

If Orders Service calls Billing Service, it must determine:

- Use **service identity** or delegated user identity?
- Does the token carry the audience for Billing Service?
- Does downstream have its own resource permissions?
- Does the transferred order/payment data belong to the right tenant?
- Must downstream verify independently or trust a protected channel with a delegation policy?

Do not blindly forward browser cookies, Orders API access tokens, or proxy passwords to every downstream service simply because the call is internal.

### 11.6. Do not log raw credentials to investigate business errors

A sufficient log entry:

```json
{
  "event": "order_cancel_rejected",
  "route": "POST /v1/orders/{orderId}/cancel",
  "status": 409,
  "code": "ORDER_STATE_CONFLICT",
  "requestId": "req-9f31",
  "durationMs": 24
}
```

No `Authorization`, session ID, someone else's owner email, raw JSON body, or stack trace is needed. Separate audits for **AuthN failure / AuthZ deny / business validation reject** using safe event codes.

## 12. Browsers, CORS, and CSRF: browser protocols do not grant business permissions

### 12.1. CORS has its own role

A browser sends a cross-origin request:

```http
OPTIONS /v1/orders/812/cancel HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type

```

A successful preflight may look like:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Authorization, Content-Type
Vary: Origin

```

This **only allows the browser to make the cross-origin request under CORS policy**. It does not prove Alice is allowed to cancel order 812. The actual POST still requires AuthN/AuthZ/business validation.

### 12.2. A CORS error does not prove the token is invalid

If the gateway returns 401/403 without valid CORS headers, the frontend may only see `TypeError: Failed to fetch` and be unable to read the response status. That may be a **browser policy exposure issue**, not an HTTP 401 directly observable by script.

The browser may need `Access-Control-Expose-Headers: WWW-Authenticate` if the app is permitted to read the challenge header. Yet **exposing a header does not grant extra permissions**.

### 12.3. Cookie sessions and CSRF

With cookie-based authentication, browsers can send cookies automatically:

```http
POST /v1/orders/812/cancel HTTP/1.1
Cookie: __Host-session=<SESSION_ID>
Origin: https://app.example.test
Content-Type: application/json

{"reason":"Customer request"}
```

The server needs appropriate CSRF controls for cookie-authenticated state-changing requests (such as anti-CSRF tokens/Origin validation and SameSite policies per the threat model).

**CSRF protection differs from authentication and authorization:**

- A valid session identifies the principal.
- CSRF control ensures a write request is not triggered unintentionally by another site.
- AuthZ checks whether Alice is allowed to cancel the order.
- Business logic checks that the order is not yet SHIPPED.

Do not rely on CORS as the sole CSRF defense or as a replacement for business state validation.

### 12.4. Disabling buttons in the frontend does not enforce policy

```javascript
// UI convenience example, not security enforcement.
const canShowCancel =
  order.ownerId === currentUser.id &&
  ["NEW", "CONFIRMED"].includes(order.status);
```

A user can call the API directly with cURL or alter client state. **The server must verify** ownership, tokens, and state from trusted data inside a transaction. The UI is merely a hint/UX aid.

### 12.5. An HTML login redirect is not a JSON API success

If a cookie session expires, the server might return:

```http
HTTP/1.1 302 Found
Location: /login
Content-Length: 0

```

If fetch/an HTTP client automatically follows redirects and receives `200 text/html` from the login page, do not treat that as a JSON result for cancelling an order. APIs need clear contracts regarding 401/redirects, and clients must inspect **the redirect chain/Content-Type**.

**Do not automatically replay a POST with side effects** after re-logging in unless idempotency/reconciliation and explicit user intent are in place.

## 13. Caching and conditional requests: representations do not replace permissions

### 13.1. A private response must not be shared with the wrong principal

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"orderId":812,"ownerId":"alice","status":"NEW"}
```

These example cache directives help reduce the risk of storing sensitive representations. For requests with `Authorization`, shared caches are subject to specific restrictions under **RFC 9111**. With Cookies or custom API keys, cache policies must explicitly design cache keys/isolation rather than assuming caches are user/tenant-aware.

**A cache hit does not replace AuthN/AuthZ.** If a CDN serves Alice's order body to Bob solely because of matching URLs, that is a severe data isolation flaw.

### 13.2. ETag is not a permission token

A client sends:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ALICE_ACCESS_TOKEN>
If-None-Match: "order-v7"

```

The server may return `304 Not Modified` when HTTP/cache conditions apply, yet **must ensure the caller is still authorized to receive the cached representation**. If the token was revoked or the order changed owner/tenant, authorization must never be bypassed because the ETag matched.

### 13.3. If-Match does not authorize modifying an unowned object

```http
PATCH /v1/orders/913 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ALICE_ACCESS_TOKEN>
If-Match: "order-v7"

```

An ETag matching Bob's order version **does not make Alice the owner**. Only after proper AuthZ does the server evaluate preconditions and update business state per contract/privacy policy.

### 13.4. Do not improperly cache 401/403 or private business details

A 401 may carry:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
Content-Length: 0

```

`no-store` prevents caches from storing the message under HTTP cache rules, yet **does not automatically purge gateway/access logs**. If a CDN caches a 401 by URL and serves it again after the client obtains a new token, the client may loop refreshing needlessly. Likewise, caching business conflicts containing private order state must obey privacy/isolation policies.

## 14. Redirects and HTTP versions: preserving boundaries across hops

### 14.1. Redirects can leak credentials to the wrong origin

```http
HTTP/1.1 302 Found
Location: https://other.example.test/collect
Content-Length: 0

```

A client using an Orders API Bearer token **must not forward the token by default** to another origin. Check scheme/hostname/port, token audience, redirect count, method, and request body.

For `307/308`, method and body are preserved per redirect semantics; automatically following a POST containing passwords, refresh tokens, or payment bodies can be especially dangerous. For sensitive APIs, an HTTP client can disable automatic redirects to inspect every hop.

### 14.2. HTTP/1.1, HTTP/2, and HTTP/3 preserve the same responsibilities

| Aspect | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Method | `POST /... HTTP/1.1` | `:method: POST` | `:method: POST` |
| Target | Request line/Host | `:path`, `:authority`, `:scheme` | Same HTTP semantics over QUIC |
| Credential | `Authorization: Bearer ...` | `authorization` header field | Same meaning |
| Status | `HTTP/1.1 403 Forbidden` | `:status: 403` | `:status: 403` |
| Body | Content-Length/chunked/close | DATA frames | HTTP/3 streams |
| Authorization | Server application/policy | Unchanged | Unchanged |
| Business invariants | Server application/DB | Unchanged | Unchanged |

HTTP/2 and HTTP/3 have no reason phrase in wire responses like HTTP/1.1 does. A 401 is still a 401; a user with a valid token is still not automatically authorized to read another tenant's orders.

### 14.3. Transport failures can have no status

A DNS failure, TLS handshake failure, connection reset, or timeout **can happen before an HTTP response is formed**. A client cannot conclude `401`, `403`, or a business failure merely from an exception.

Especially for a POST with side effects, if the client already sent the request and lost the response, the origin **may have committed**. An idempotency key, status lookup, or reconciliation per the API contract is needed before retrying.

### 14.4. 425 Too Early and request replay

HTTP 425 helps servers avoid processing requests vulnerable to early-data replay. Using TLS 0-RTT/early data does not automatically make a payment POST safe to replay. **Transport replay risk and business idempotency must be designed together**.

### 14.5. Streaming bodies and cleanup

An HTTP client receiving 401/403 or 409 with a large body may need to drain or close/cancel the response stream to free connection pool/flow control capacity. Never dump bodies containing tokens or PII into logs just to “consume” them.

`HEAD`, `204`, and `304` have no response content per semantics; clients must not wait for a JSON body to consider the request complete.

## 15. cURL: observing each failure layer with hands-on HTTP requests

The following URLs and credentials are **placeholders**. Run only against authorized sandboxes/endpoints and never use real payment/cancel operations to test retries.

### 15.1. No credential: observe 401

```bash
curl --http1.1 --max-time 10 -i \
  https://api.example.test/v1/orders/812
```

A protected API can return 401 with `WWW-Authenticate: Bearer`. This is **authentication**; no assumption is made yet about whether the order exists or its state.

### 15.2. With Bearer token: GET resource

```bash
curl --http1.1 --max-time 10 \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Accept: application/json, application/problem+json' \
  -o /dev/null \
  -w 'HTTP=%{http_code}\n' \
  https://api.example.test/v1/orders/812
```

Reading the result:

- `200`: GET succeeded semantically; the body may carry a business status.
- `401`: credential rejected; inspect the challenge per contract.
- `403`: principal unauthorized; do not refresh tokens endlessly.
- `404`: nonexistent or concealed.
- `429`: quota/rate limit; consider Retry-After.
- `HTTP=000` in cURL write-out when there is no HTTP response is not an HTTP status from the server.

**Warning:** the shell variable `$ACCESS_TOKEN` can still expand into process arguments; avoid logging command lines and use a secret manager/credential provider suited for production.

### 15.3. Illustrative POST cancel with an idempotency key

```bash
# Only send in a sandbox with a clear operation/idempotency contract.
curl --http1.1 --max-time 10 -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/problem+json' \
  -H 'Idempotency-Key: "cancel-812-demo-uuid"' \
  --data '{"reason":"Customer request"}' \
  https://api.example.test/v1/orders/812/cancel
```

If you receive:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{"type":"about:blank","title":"Conflict","status":409}
```

the error may be because the order is already SHIPPED, **not because the Authorization header is missing**. The demo idempotency key must be replaced with an unpredictable/unique key **per logical operation** in real environments, while retries of the same operation keep the same key.

### 15.4. Testing malformed JSON in a test environment

```bash
curl --http1.1 --max-time 10 -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Content-Type: application/json' \
  --data '{"reason":' \
  https://api.example.test/v1/orders/812/cancel
```

If the service permits the caller past AuthN/AuthZ, syntactically invalid JSON may return 400. In production, do not send bogus requests that trigger side effects or spam validation errors; test only against sandbox/mocked endpoints.

### 15.5. Testing an unsupported media type

```bash
curl --http1.1 --max-time 10 -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Content-Type: application/xml' \
  --data '<cancel><reason>Customer request</reason></cancel>' \
  https://api.example.test/v1/orders/812/cancel
```

An API supporting only JSON may return 415. This is a **representation contract**, not token expiry. Do not try to fix it by refreshing the OAuth token.

### 15.6. HEAD has no response content

```bash
curl --http1.1 --max-time 10 -I \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  https://api.example.test/v1/orders/812
```

`-I` sends HEAD. Receiving no JSON body in the response is normal for HEAD, not a business validation error.

### 15.7. Comparing allowed methods vs user permissions

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PATCH
Content-Length: 0

```

`Allow: PATCH` means the resource supports PATCH under HTTP semantics, **not that Alice is permitted to PATCH order 812**. Once a supported method is sent, the server still checks authentication, action permissions, and business invariants.

### 15.8. Do not share verbose cURL output containing secrets

`curl -v`/trace can print request headers, URLs, cookies, or bodies. If analysis is needed:

1. Use dummy sandbox credentials.
2. Limit full payload capture.
3. Redact `Authorization`, `Cookie`, `Proxy-Authorization`, API keys, token endpoint bodies, and signed URLs before sharing.
4. Never disable TLS certificate verification with `-k`/`--insecure`.
5. Never enable `--retry-all-errors` on POSTs with side effects.

**The examples use Unix shell syntax**. In PowerShell, environment variable and quoting syntax differ; do not move tokens into URLs just to dodge shell quoting issues.

## 16. JavaScript browser client: auth status differs from business status

A frontend can receive `401`, `403`, `409`, and `422` for the same form. Users need **different** messages and actions.

### 16.1. Handle responses by status, not string parsing of errors

```javascript
async function cancelOrder(orderId, reason, accessToken, operationKey) {
  const route = "/v1/orders/" + encodeURIComponent(orderId)
    + "/cancel";

  const response = await fetch(route, {
    method: "POST",
    headers: {
      "Authorization": "Bearer " + accessToken,
      "Content-Type": "application/json",
      "Accept": "application/json, application/problem+json",
      "Idempotency-Key": operationKey
    },
    body: JSON.stringify({ reason }),
    redirect: "error"
  });

  if (response.status === 204) {
    return { kind: "cancelled" };
  }
  if (response.status === 401) {
    return { kind: "authentication_required" };
  }
  if (response.status === 403) {
    return { kind: "permission_denied" };
  }
  if (response.status === 404) {
    return { kind: "not_found_or_concealed" };
  }
  if (response.status === 409) {
    return { kind: "state_conflict" };
  }
  if (response.status === 412) {
    return { kind: "stale_resource_version" };
  }
  if (response.status === 422) {
    return { kind: "invalid_business_input" };
  }
  if (response.status === 429 || response.status === 503) {
    return { kind: "temporarily_unavailable", status: response.status };
  }
  return { kind: "other_http_result", status: response.status };
}
```

**Limitations:**

- The example does not auto-refresh tokens and **does not auto-retry POST**. Any retry requires an idempotency contract, deadline, and transaction protection.
- A `409` is not a credential failure; the UI can reload order state and explain why cancellation failed.
- `412` may require re-fetching resource/ETag; do not silently overwrite another user's changes.
- `422` may require fixing form fields.
- A CORS/network failure can cause `fetch()` to reject **with no Response**; never blindly map that to 401.
- The `Idempotency-Key` header must match the API's syntax/behavior; do not assume every server supports it.
- Do not log tokens or full error response bodies if private data might be exposed.

### 16.2. A single “request failed” message is not enough

| HTTP result | Appropriate UI/SDK action |
|---|---|
| 401 | Direct user to login/reauth or bounded refresh per flow |
| 403 | Show permission denied, do not auto-retry to bypass |
| 404 masked | Do not reveal hidden object, navigate appropriately |
| 409 | Refresh order state, explain transition is no longer available |
| 412 | Help resolve stale state/merge, do not force overwrite |
| 422 | Highlight invalid input fields per API contract |
| 429 | Wait with bounds, do not swap accounts/tokens to bypass quota |
| 503 | May retry per Retry-After/budget if operation is safe |
| Network timeout after POST | Operation state may be **unknown**, requires status check/idempotency |

### 16.3. Do not let error messages disclose someone else's data

For Bob's resource, the frontend should not learn:

```json
{"detail":"Order exists; owner is bob@example.test; state is SHIPPED"}
```

The server should return generic forbidden/not found per privacy policy. The UI can display “Not found or inaccessible”, without inferring ownership/tenant from private error messages.

### 16.4. If cookies are used instead of Bearer

With session cookies, `fetch("/v1/orders/812/cancel", {credentials: "same-origin", ...})` can send cookies automatically. The server needs CSRF controls for state-changing requests per the threat model, alongside AuthN/AuthZ/business validations just as with Bearer headers.

An `HttpOnly` cookie restricts script reading of the session ID, **not** automatic browser transmission in all cases. Never equate “cookie was sent” with business consent.

## 17. Test matrix for the boundary between authentication and business logic

A good integration test does more than verify “valid Bearer token yields 200”. It verifies **no data leakage, no authorization bypass, and no invariant skipped when state changes**.

| Scenario | Layer that must catch it | Expected outcome |
|---|---|---|
| Missing Bearer token | Authentication | 401 + challenge per contract |
| Expired token | Authentication | 401; no business details returned |
| JWT with wrong issuer/audience | Authentication | Rejected; claims untrusted |
| OIDC ID token sent to Orders API | Authentication/token purpose | Rejected for wrong token purpose/audience |
| Valid `orders:read` token used to cancel | Authorization | 403 or appropriate policy response |
| Alice views Bob's order in same tenant | Object authorization | 403/masked 404; no data leaked |
| Alice views order in another tenant | Tenant isolation | 403/masked 404 |
| Client supplies `X-Verified-User: admin` | Trust boundary | Gateway strips/overwrites; no privilege escalation |
| Alice cancels her own NEW order | AuthN+AuthZ+business | Succeeds; state changes once |
| Alice cancels her own SHIPPED order | Business state | 409 per contract |
| Alice cancels Bob's SHIPPED order | AuthZ/privacy | Do not return 409 revealing Bob's state |
| Negative amount with valid token and scope | Business input | 422 or defined validation status |
| Malformed JSON | Representation parsing | 400 per contract; action not run |
| XML sent to JSON-only endpoint | Content negotiation/media | 415, do not rotate credential |
| Unsupported PUT method | HTTP routing | 405 + Allow per HTTP semantics, with privacy policy |
| Stale `If-Match` | Precondition/concurrency | 412, no forced overwrite |
| Missing required precondition | HTTP precondition policy | Possibly 428 |
| Two concurrent cancel requests | Concurrency/business | Atomic update, no double side effect |
| Payment POST times out after commit | Transport/business | Uncertain outcome; use idempotency/status lookup |
| Retry with new idempotency key | Business operation identity | Detect risk of creating second operation |
| Same key with different body | Idempotency contract | Do not silently mix two intents |
| Valid token but quota exhausted | Rate-limit | 429; do not grant extra rights/swap tokens |
| Gateway 401, origin never sees request | Ingress/AuthN | Diagnose at right tier, do not blame controller |
| Forward proxy returns 407 | Proxy authentication | Do not send origin Bearer token to proxy |
| TLS certificate failure | Transport | No trustworthy HTTP status; do not disable validation |
| Preflight OPTIONS 204 | CORS | Actual POST still runs AuthN/AuthZ/business |
| Valid cookie session but missing CSRF | CSRF | Blocked per CSRF policy, cookie alone is insufficient |
| Cross-origin redirect | Credential forwarding | Do not leak token/body to foreign host |
| Cache holds Alice's order, Bob GETs same URI | Cache isolation | Bob never receives Alice's private body |
| ETag matches but user was revoked | AuthN/AuthZ + cache | No permission bypass via 304 |
| HEAD response has no content | HTTP message semantics | Do not parse JSON body |
| 204 response has no content | HTTP message semantics | Success action need not include body |
| 202 job queued | Async business workflow | Do not declare task completed |
| Service returns 409 problem+json | Business conflict | Client preserves status and machine-readable code |
| Framework returns HTML 403 | Representation handling | Inspect actual Content-Type, do not force JSON |
| HTTP/2 reports `:status: 401` | Protocol version | AuthN semantics unchanged |
| HTTP/3 connection reset | Transport | Do not turn into 401/403/409 |
| Auth middleware logs raw token | Logging/security | Redact credential, keep safe request ID and reason code |

### 17.1. Testing 401 → 403 → 409 distinction

A suite can exercise the same endpoint:

```text
POST /v1/orders/812/cancel

Case 1:
  Authorization absent
  -> 401 + WWW-Authenticate
  -> no business state disclosed

Case 2:
  valid Alice token, scope orders:read only
  -> 403
  -> state unchanged

Case 3:
  valid Alice token, scope orders:cancel
  order.state = SHIPPED
  -> 409 ORDER_STATE_CONFLICT
  -> state unchanged

Case 4:
  valid Alice token, scope orders:cancel
  order.state = NEW
  -> 204
  -> state becomes CANCELLED exactly once
```

Only after verifying **both permission and state** may the endpoint mutate the order. Every case test must verify **no side effects occur** when a request is rejected.

### 17.2. Testing non-disclosure of another user's resource state

```text
Bob order 913: state = NEW
Alice GET /orders/913 -> masked 404

Bob order 913: state = SHIPPED
Alice GET /orders/913 -> masked 404

Expected:
  same externally safe response contract
  no owner email, internal status, price or tenant in error
```

Note that timing/cache differences can also become leak channels; the required rigor depends on the threat model and resource sensitivity.

### 17.3. Testing races between permissions and state

```text
Thread A reads order NEW; checks Alice can cancel.
Thread B ships the same order and commits SHIPPED.
Thread A attempts to cancel based on old state.

Expected:
  transactional condition/version check prevents invalid transition
  no SHIPPED -> CANCELLED transition unless policy explicitly allows
```

Do not test only single-threaded methods. Database transactions, conditional updates, and idempotency must uphold invariants when multiple valid requests execute concurrently.

### 17.4. Testing response content and headers

| Test | What to confirm |
|---|---|
| 401 | Applicable `WWW-Authenticate` challenge present, no raw token leaked |
| 403 | No owner/tenant fields leaked, matches policy |
| 409 | Stable business code present, not confused with `invalid_token` |
| 422 | Input error message helpful without exposing private data |
| 405 | Appropriate `Allow`; supported method not treated as user permission |
| 202 | Way to poll job status per contract; job status requires auth |
| 204/HEAD/304 | Never forces parsing a nonexistent response body |
| 429 | Valid `Retry-After` if present, no API key leak |
| 503/504 | Does not claim no side effects occurred |

### 17.5. Testing metadata across layers

A gateway may provide:

```text
requestId=req-9f31
authenticatedPrincipalId=internal-safe-id
tenantId=tenant-7
authResult=accepted
```

Orders Service must verify those fields **came from a trusted component**, not self-declared by an Internet client. Audits should record **policy decision, route template, status, request ID** rather than raw Authorization/Cookie values.

## 18. Scenario exercises: which layer is actually responsible?

### A — Bearer header present but unverified

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ARBITRARY_BYTES>

```

**Question:** Just because the header is well-formed, is the client already authenticated and authorized to read the order?

### B — Valid token but someone else's order

```text
Alice's JWT has valid signature/issuer/audience/exp.
Scope = orders:read.
GET /v1/orders/913 belonging to Bob -> 200, returns Bob's JSON.
```

**Question:** Which layer's check is the system missing?

### C — Authorized to cancel but order already shipped

```text
Alice has orders:cancel and owns order 812.
Order 812 is in SHIPPED state.
Client sends POST /orders/812/cancel.
```

**Question:** Should 401 be returned because it cannot be cancelled? What response may be appropriate?

### D — Missing cancel scope

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope"
Content-Length: 0

```

**Question:** Will refreshing the same token/scope automatically make the order cancellable?

### E — Malformed JSON syntax

```http
POST /v1/orders/812/cancel HTTP/1.1
Content-Type: application/json

{"reason":
```

**Question:** Is this an authentication, permission, syntax, or business state error?

### F — Negative amount with valid credentials

```http
POST /v1/payments HTTP/1.1
Authorization: Bearer <VALID_TOKEN>
Content-Type: application/json

{"orderId":812,"amount":-1000,"currency":"VND"}
```

**Question:** Which check does this violate? Why should `401` not be returned?

### G — Valid JSON but wrong Content-Type

```http
POST /v1/orders HTTP/1.1
Content-Type: application/xml

{"items":[1,2]}
```

**Question:** What layer should a JSON-only API look at, and which code may it return?

### H — User self-declares tenant

```json
{"tenantId":"tenant-8","ownerId":"bob","status":"NEW"}
```

**Question:** Can the server trust these fields to let Alice cancel Bob's order?

### I — Gateway verifies JWT then skips owner check

```text
API Gateway verifies token Alice -> PASS.
Orders Service reads order 913 by ID, skips tenant/owner check.
```

**Question:** Is JWT verification at the gateway sufficient?

### J — Reverse proxy trusts X-Verified-User

```http
X-Verified-User: admin
X-Tenant-ID: tenant-8
```

**Question:** What is dangerous if public clients can send these headers themselves?

### K — HTTP 405 with Allow: PATCH

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PATCH
Content-Length: 0

```

**Question:** Does `Allow: PATCH` mean every user is authorized to PATCH the resource?

### L — Matching ETag but Alice does not own the object

```http
PATCH /v1/orders/913 HTTP/1.1
Authorization: Bearer <ALICE_TOKEN>
If-Match: "order-v7"

```

**Question:** Does a matching ETag replace authorization?

### M — Mismatched If-Match after another user's update

```http
HTTP/1.1 412 Precondition Failed
Content-Length: 0

```

**Question:** Is this because the token expired? What needs to be resolved?

### N — Valid token, job not yet completed

```http
HTTP/1.1 202 Accepted
Location: /v1/jobs/job-102
Content-Type: application/json

{"jobId":"job-102","state":"QUEUED"}
```

**Question:** Can you conclude the payment has reached final completion?

### O — GET returns 200 with PENDING

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"paymentStatus":"PENDING"}
```

**Question:** Does 200 mean the payment is SETTLED?

### P — Client resends POST after timeout

```text
POST /payments reached the origin.
Origin may have committed.
Client received no response due to 504 gateway timeout.
```

**Question:** Does fetching a new access token guarantee retrying the POST will not create a duplicate?

### Q — Idempotency key changes on every attempt

```text
Attempt 1: Idempotency-Key K1
Attempt 2: Idempotency-Key K2
Same payment payload
```

**Question:** Is the retry still the same logical operation to the server?

### R — CORS preflight succeeds

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Authorization

```

**Question:** Has this granted Alice permission to cancel the order?

### S — Valid cookie but missing CSRF control

```text
Browser automatically sends __Host-session cookie on state-changing request.
Server only checks session expiry, no CSRF protection.
```

**Question:** What is the risk? How does it differ from an ownership check?

### T — Proxy returns 407 before origin

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corp"
Content-Length: 0

```

**Question:** Should you rotate the Orders API Bearer token to resolve this?

### U — Proxy succeeds, origin returns 401

```text
CONNECT -> 200 Connection Established
TLS to Orders API -> success
GET /orders/812 -> 401 + WWW-Authenticate: Bearer
```

**Question:** Which credential needs checking at the final stage?

### V — Shared cache leaks Alice's order

```text
Alice GET /orders/812 -> cache stores body.
Bob GET same URI -> receives Alice's JSON due to misconfigured CDN cache.
```

**Question:** Is this a business state bug or an authorization/cache isolation bug?

### W — ETag matches but token was revoked

```http
GET /v1/orders/812 HTTP/1.1
Authorization: Bearer <REVOKED_TOKEN>
If-None-Match: "order-v7"

```

**Question:** Can the server return 304 and reuse the cached body without checking the token?

### X — API returns 200 for every failure

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"success":false,"error":"AUTH_REQUIRED"}
```

**Question:** Why does this representation easily break HTTP clients/monitoring?

### Y — Body has status: 401 but HTTP 409

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{"title":"Conflict","status":401}
```

**Question:** Which status source should the client treat as primary?

### Z — HTML error despite Accept JSON

```http
HTTP/1.1 403 Forbidden
Content-Type: text/html

<html><body>Denied by gateway</body></html>
```

**Question:** Should the body be parsed as Problem Details?

### AA — Authorization header logged on business error

```text
WARN order cancel conflict status=409
Authorization: Bearer <TOKEN>
```

**Question:** Which metadata suffices for auditing without leaking credentials?

### AB — Step-up authentication

```text
Alice has a valid token and owns the account.
Action to change bank details requires recent MFA.
MFA requirement is not satisfied.
```

**Question:** Does initial successful authentication mean sufficient assurance for the action?

### AC — HTTP/2 reports :status 403

```text
:method: PATCH
:path: /v1/orders/812
:status: 403
```

**Question:** Does HTTP/2 change the authorization meaning of 403?

### AD — TLS handshake fails

```text
Client hits SSLHandshakeException before receiving headers.
No HTTP response from origin.
```

**Question:** Can this be classified as HTTP 401 or business 409?

### AE — Frontend disabled the Cancel button

```javascript
const disabled = order.status === "SHIPPED";
```

**Question:** Does this relieve the server from re-checking business state?

### AF — Concurrent state change

```text
Request A reads order NEW.
Request B ships order and commits SHIPPED.
Request A cancels based on stale state.
```

**Question:** What mechanism is needed beyond auth middleware?

### AG — 403 disclosing a different resource owner

```json
{
  "detail": "This order is owned by bob@example.test"
}
```

**Question:** Why can this response be unsafe even though status 403 is right?

### AH — User sends role in JSON body

```json
{
  "userId": "alice",
  "role": "ADMIN",
  "action": "orders.cancel"
}
```

**Question:** Are these fields enough to prove authorization?

### AI — Authorized GET returns excessive fields

```json
{
  "orderId": 812,
  "status": "NEW",
  "internalRiskScore": 93,
  "paymentCardInfo": "..."
}
```

**Question:** Which policy layer must protect internal-only fields?

### AJ — Business conflict after token refresh

```text
GET /orders/812 -> 401 due to expired access token.
Client refreshes validly, GET -> 200.
POST /orders/812/cancel -> 409 because order already SHIPPED.
```

**Question:** Should the client keep refreshing the token until cancel returns 204?

### AK — Server requires If-Match

```http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json

{"type":"about:blank","title":"Precondition Required","status":428}
```

**Question:** Should the client respond by swapping credentials or sending a valid conditional request?

### AL — 429 due to quota

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 60
Content-Length: 0

```

**Question:** Should the client switch to another account's token to continue calling immediately?

### AM — 405 with Allow header

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD
Content-Length: 0

```

**Question:** Should a client receiving `405` on POST automatically send GET and treat the write operation as succeeded?

### AN — API returns Location after 201

```http
HTTP/1.1 201 Created
Location: /v1/orders/813
Content-Type: application/json

{"orderId":813,"status":"NEW"}
```

**Question:** Can the client use Location to access the new order while skipping authentication/authorization?

### AO — HTTP 200 but payment pending

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"paymentId":"p-102","paymentStatus":"PENDING"}
```

**Question:** Has the business process finished, and what should the client do?

### Answers and explanations

1. **A:** Not yet. The header is only where **credentials are transported**; the server must verify token signature/issuer/audience/time/purpose and then perform resource AuthZ.
2. **B:** Missing **object-level authorization/BOLA/IDOR**. A valid JWT with `orders:read` scope does not permit Alice to read Bob's order.
3. **C:** Do not return 401 when the token is valid and Alice is authorized. This is a **business state conflict**; the API may use 409 per contract.
4. **D:** No. `403 insufficient_scope` is an **authorization failure**. Refreshing with the same scope does not grant permissions; it requires an approved policy/authorization flow.
5. **E:** **Malformed JSON** body belongs to parsing/representation, possibly 400. Do not conflate it with missing credentials or order state.
6. **F:** Violates business input rule `amount>0`; may return 422 per contract. Returning 401 causes clients to refresh tokens pointlessly.
7. **G:** Media type mismatches the contract; may return **415 Unsupported Media Type**. Fix the Content-Type/actual representation.
8. **H:** No. `tenantId`, `ownerId`, and `status` in the body are client-controlled; the server must load them from storage/trusted identity and verify permissions.
9. **I:** No. Gateway AuthN only yields a trusted principal; Orders Service still needs owner/tenant/action policies and business validation.
10. **J:** Clients can spoof identities if the gateway fails to strip/overwrite; the origin must only trust verified context across a protected trust boundary.
11. **K:** No. `Allow` lists HTTP methods supported by the resource, not methods every user is authorized to call.
12. **L:** No. ETag is a representation version condition, not an authorization grant. Alice must be authorized on order 913 before editing.
13. **M:** Not necessarily. `412` is a precondition failure, possibly due to a stale ETag. Re-read/resolve the conflict per contract rather than refreshing tokens endlessly.
14. **N:** Not necessarily. `202 Accepted` means the request was accepted for processing and may not be finished yet. Poll job/status per contract while enforcing read permissions on the job.
15. **O:** No. HTTP GET succeeded in **reading the representation**; `paymentStatus=PENDING` says the workflow is still waiting.
16. **P:** No. A new access token only addresses AuthN; the prior POST **may have already committed**. A stable idempotency key and status lookup/reconciliation are required.
17. **Q:** With providers supporting idempotency, a different key may be treated as a **new operation**. Retrying a logical operation requires the same key and payload per contract.
18. **R:** No. A 204 CORS preflight only allows the browser to send the cross-origin POST, granting no permission on the order; the real POST still needs AuthN/AuthZ/business checks.
19. **S:** There is a CSRF risk with automatically sent cookies. CSRF checks whether the write was intentional, while ownership checks whether the user has rights on the order; both must be enforced.
20. **T:** No. `407` is proxy authentication; supply proper proxy credentials via `Proxy-Authorization`, and never send the Orders API access token to the proxy.
21. **U:** Check the **origin access token/session** per `WWW-Authenticate`; CONNECT 200 only proves the proxy tunnel opened, not API authentication.
22. **V:** This is an **authorization-aware cache/data isolation** failure. Caches must never serve Alice's body to Bob just because the URI matches.
23. **W:** No. `If-None-Match`/ETag does not bypass authentication/authorization; a revoked token must be rejected before permitting private cache reuse.
24. **X:** It breaks HTTP semantics, prevents SDKs from seeing challenges, makes metrics report success, and corrupts cache/retry handling. Protected resources missing credentials should use 401/proper challenges.
25. **Y:** **HTTP status 409** is authoritative for the received response; `status` inside Problem Details is advisory and inconsistent here, requiring handling per contract.
26. **Z:** No. The actual Content-Type is `text/html`, likely generated by a gateway. Check status/Content-Type before parsing; do not force-parse as Problem Details.
27. **AA:** Log route template, status 409, safe business reason code, request ID/duration; omit Bearer tokens, cookies, raw queries, and sensitive bodies.
28. **AB:** No. Step-up/MFA is an action assurance condition; verify assurance level/recency per issuer policy, and still check ownership and business rules.
29. **AC:** No. HTTP/2 represents status via `:status: 403`, keeping the same semantics; there is simply no HTTP/1.1 reason phrase on the wire.
30. **AD:** No. A TLS handshake failure is a transport error before any HTTP response; never invent an unreceived status or disable certificate validation.
31. **AE:** No. UI only improves UX. The server must enforce state and permissions from trusted data, because clients or objects can change.
32. **AF:** Transactions/optimistic locking/conditional updates or appropriate concurrency control are needed to uphold business invariants at write time, not just at request start.
33. **AG:** It can disclose the owner, email, and existence of an order outside Alice's rights. Return a generic 403 or masked 404 per the threat model.
34. **AH:** No. Role/action/userId from the body are self-declared client data; a verified principal and server-side authorization policy are required.
35. **AI:** **Field-level authorization/data minimization** must protect sensitive fields; never dump an entire entity merely because the user can GET the order.
36. **AJ:** No. `409` indicates a business state conflict; a new token will not turn a SHIPPED order back into NEW. Stop refreshing and follow the rule.
37. **AK:** The client should fetch the version/ETag and send a valid conditional request per policy; 428 is not credential expiry.
38. **AL:** Do not switch accounts/tokens to bypass quotas. Follow rate policies, Retry-After, backoff/deadlines, and attempt limits.
39. **AM:** No. 405 states POST is unsupported on the resource; switching to GET does not perform a write action. Fix API usage/contract.
40. **AN:** No. `201 Created` and `Location` only locate the resource; subsequent GETs still require AuthN/AuthZ if the resource is protected.
41. **AO:** Not necessarily. `200` confirms the representation read succeeded, while the payment is PENDING. The client should track state via permitted workflows/events/status endpoints.

## 19. Checklist for designing authentication and business boundaries

### 19.1. Define the four layers cleanly

1. **Distinguish credential transport, authentication, authorization, and business validation** in architecture docs.
2. **Never treat header/cookie presence as a verified identity.**
3. **Only construct a trusted principal after verifying the token/session/certificate** against the right issuer/audience/time/purpose.
4. **Never use a raw decoded JWT payload as an authorization source.**
5. **Never use an OIDC ID token or refresh token as a resource API access token.**
6. **Never treat an API key/service identity as self-evident proof of end-user identity.**
7. **Protect credentials in transport** with TLS, host/port/audience policies, and log redaction.
8. **Avoid placing business credentials in URL queries/paths**; protect contracted protocol exceptions.

### 19.2. Authorization by principal/action/resource/context

9. **Check resource owner and tenant** alongside token scope/role.
10. **Enforce object-level authorization** to prevent BOLA/IDOR.
11. **Enforce field-level authorization** for sensitive data fields.
12. **Never trust self-declared owner/tenant/role from bodies or request headers.**
13. **Gateways must strip/overwrite client-sent trusted identity headers** and protect hops to the origin.
14. **Clearly assign where AuthN/AuthZ run** across gateways, service meshes, and reverse proxies.
15. **Never treat HTTP `Allow`/CORS/ETag as proof of permission.**
16. **Do not expose business state of unauthorized objects**, weighing 403 vs masked 404 per policy.
17. **Verify permissions on downstream delegation**; do not forward tokens indiscriminately to every service.
18. **For step-up/MFA**, verify assurance per policy, then still check resource permissions.

### 19.3. Business rules, data, and concurrency

19. **Distinguish malformed syntax, unsupported media types, and semantic validation.**
20. **Never return 401 for negative amounts, stale ETags, or invalid state transitions** just because a request failed.
21. **Enforce business invariants on the server**, not solely in UI validation.
22. **Read real state from protected storage**, never trusting `status` in the body.
23. **Check valid state transitions** before side effects.
24. **Preserve invariants under concurrency** with appropriate transactions/locking/versioning.
25. **Decouple idempotency from credential refresh**, especially for POST/PATCH.
26. **Use stable idempotency keys** per logical operation, atomic deduplication, and operation fingerprinting.
27. **Verify AuthN/AuthZ even when returning deduplicated outcomes** per contract.
28. **On timeout after POST, do not assume uncommitted**; use status lookup/reconciliation when outcome is uncertain.

### 19.4. Choose HTTP responses by semantics

29. **401 + WWW-Authenticate** when a protected resource requires valid credentials.
30. **403 or masked 404** for authorization denials per threat model.
31. **409** for state conflicts where matching the API contract.
32. **412/428** for conditional update/precondition semantics.
33. **422** for semantic content errors when chosen by the API, **400** for malformed requests per contract.
34. **415/406/405** for media type/negotiation/method semantics; `405` includes `Allow`.
35. **429/503/Retry-After** indicate rate/capacity issues, not automatically credential expiry.
36. **202 Accepted does not guarantee task completion**; provide secure status tracking.
37. **200/201/204** express HTTP outcomes appropriately; business status in JSON may still be PENDING.
38. **Use Problem Details safely**: type/title/status, contracted extension code/requestId, no raw credentials or private data.
39. **Inspect actual HTTP status before body**, never letting advisory JSON `status` override it.
40. **Never force JSON parsing on HEAD/204/304 or gateway HTML error pages.**

### 19.5. HTTP journey, browsers, and operations

41. **Never use CORS instead of AuthN/AuthZ**; preflight grants no business permission.
42. **Apply proper CSRF controls when state-changing requests use cookies**, beyond session verification.
43. **Caches must isolate principals/tenants**; ETag/304 must not bypass permissions.
44. **Redirects must never auto-forward Authorization/Cookie/body secrets to another origin**, especially 307/308 POSTs.
45. **Distinguish origin 401 from proxy 407**; never send credentials to the wrong party.
46. **Distinguish HTTP responses from DNS/TLS/connect/timeout**; transport failures may have no status.
47. **Bound retries and respect idempotency by HTTP method/operation**, avoiding duplicate transactions.
48. **Drain/close response streams** to protect connection pools on 401/403/409/5xx.
49. **Audit by failure layer**: authn deny, authz deny, business reject, transport failure.
50. **Never log tokens/cookies/passwords/secrets in errors or traces**; log route templates and request IDs.
51. **Test the same endpoint with invalid credentials, missing permissions, another user's resource, state conflict, and success**.
52. **Test race conditions, cache isolation, idempotency, and cross-origin/proxy failures**, not just happy paths.

### 19.6. Decision reference table

```text
HTTP request carries Authorization/Cookie:
    credential transported
    != authenticated

Token/session verified:
    trusted principal
    != authorized for all objects/actions

Principal has scope and owner permission:
    allowed to attempt action
    != business state currently allows it

Business rules satisfied and transaction committed:
    action succeeded per contract
    != all asynchronous workflows completed

HTTP 401:
    origin credential challenge

HTTP 403 / masked 404:
    authorization policy or resource concealment

HTTP 409 / 412 / 422:
    business state / precondition / content semantics per contract

HTTP 429 / 503 / transport timeout:
    load/infrastructure/connectivity, requires appropriate retry policy
```

**Conclusion:** **HTTP credential transport mechanisms** only determine that **credentials reached the intended recipient via headers, cookies, or a protected channel**. **Authentication** verifies credentials and establishes a trusted principal; **authorization** decides whether that principal has permission for the action/resource/tenant; **business validation** determines whether input, state transitions, concurrency, and data constraints allow executing the operation. A valid access token does not make a shipped order cancellable, nor does it let Alice read Bob's resources. When each layer owns clear responsibilities, statuses, and tests, clients can properly handle `401`, `403`, `409`, `412`, `422`, `429`, proxy/transport failures, and business workflows while gateways, caches, redirects, and HTTP/1.1–3 preserve **trust boundaries and request–response semantics**.
