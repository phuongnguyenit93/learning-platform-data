# Multiple Audiences

An application may need to call **multiple Resource Servers** within the same session. For example, a sales dashboard reads orders from the **Orders API** and checks stock at the **Inventory API**. A design question immediately arises: should you issue **one access token with multiple audiences**, or **a separate token for each API**?

In OAuth 2.0, **audience** describes the recipients for which an access token is intended. An access token with **multiple audiences** means the Authorization Server (AS) has deliberately permitted the token to be presented to **multiple specific Resource Servers**. This is completely different from “the token is valid at all APIs” or “the token has all permissions on those APIs”.

With **opaque access tokens**, audience is not inferred from the token string. The Resource Server must obtain information from **Token Introspection (RFC 7662)** or an equivalent authoritative state source, then verify **its own audience**, **scope**, **expiration**, **revocation status**, and **permissions on the resource**.

This lesson in the **Audience** chapter explains the multiple-audience mechanism, pros and cons, authorization flows, how Resource Servers verify, architectural options with gateways, caching, revocation, and security scenarios to test.

## 1. Concept of multiple audiences

Suppose there are three protected APIs:

| Resource Server | Registered audience identifier | Example scopes |
| --- | --- | --- |
| Orders API | `https://api.orders.example` | `orders.read`, `orders.write` |
| Inventory API | `https://api.inventory.example` | `inventory.read`, `inventory.adjust` |
| Billing API | `https://api.billing.example` | `billing.read`, `billing.refund` |

A single-audience access token may be issued for:

```text
audience = https://api.orders.example
scope    = orders.read
```

A multi-audience token may be intentionally issued by the AS as follows:

```text
audiences = [
  https://api.orders.example,
  https://api.inventory.example
]
scopes = [
  orders.read,
  inventory.read
]
```

With the second token:

- **Orders API** may accept the token at the audience step because it is one of the granted audiences.
- **Inventory API** may likewise accept the token at the audience step.
- **Billing API** must reject because Billing's audience **is not in the list**.
- Orders and Inventory **must still** check the scopes of the **exact endpoint being called**, token validity, and data permissions.

That is the practical meaning of **multiple audiences**: the set of Resource Servers intended to receive the token is **explicitly enumerated**, with no blanket permissions or fuzzy matching.

### 1.1. Distinguishing multiple audiences from easily confused concepts

| Concept | Definition | What **cannot** be inferred |
| --- | --- | --- |
| **Multiple audiences** | One token has multiple target Resource Servers approved by the AS | Token has every scope at each RS |
| **Multiple scopes** | One token has multiple granted operation permissions | Token works at multiple RSs |
| **Multiple clients** | Multiple applications participate in the system | One token is validly shared among clients automatically |
| **Multiple users/tenants** | Resources belong to multiple subjects or organizations | A multi-audience token allows cross-user/cross-tenant access |
| **One API gateway** | One HTTP entry point in front of multiple backends | Gateway is always the sole audience or tokens implicitly have multiple audiences |
| **One issuer** | APIs trust the same Authorization Server | Every token issued by the AS is valid at every API |

In particular, **issuer does not equal audience**. A token issued by `https://auth.example` may be intended only for the Orders API, even though the Billing API trusts that same Authorization Server.

### 1.2. Audience is a logical identifier, not required to equal the request URL

In an architecture with a gateway:

```text
Client -> https://api.example/v1/orders/123
           -> orders-service.internal

Client -> https://api.example/v1/inventory/sku-88
           -> inventory-service.internal
```

The AS and RSs can agree on logical audiences:

```text
Orders audience:    https://api.orders.example
Inventory audience: https://api.inventory.example
```

These two URIs can differ from the gateway URL and internal hostnames. Audience must come from **trusted configuration/registry**, not by arbitrarily slicing path strings or client-sent hostnames.

## 2. Why does a client need to call multiple audiences?

A sales dashboard often performs combined work:

1. Read order `ord-123` from the Orders API.
2. Check available stock from the Inventory API.
3. Display a unified screen to the user.

There are two typical token issuance models.

### 2.1. Model A — One separate token per Resource Server

```mermaid
flowchart LR
    C[Sales Dashboard] --> T1["Token Orders<br/>aud=Orders<br/>orders.read"]
    C --> T2["Token Inventory<br/>aud=Inventory<br/>inventory.read"]
    T1 --> O[Orders API]
    T2 --> I[Inventory API]
    O -.->|Introspection| AS[Authorization Server]
    I -.->|Introspection| AS
```

**Advantages:** each token has a clear target scope; if the Orders token leaks, it cannot be presented at Inventory under the audience design. Revoking the Orders token also does not necessarily invalidate the Inventory token if they are managed independently.

**Trade-offs:** the client and AS must manage multiple tokens and associated refresh/revocation flows; the application must ensure it always selects the right token for each API.

### 2.2. Model B — One token issued for multiple Resource Servers

```mermaid
flowchart LR
    C[Sales Dashboard] --> T["Một opaque access token<br/>aud=[Orders, Inventory]<br/>scopes=[orders.read, inventory.read]"]
    T --> O[Orders API]
    T --> I[Inventory API]
    O -.->|Introspection| AS[Authorization Server]
    I -.->|Introspection| AS
```

**Advantages:** the client can use one credential when accessing a deliberately authorized group of APIs; may reduce token management operations on the client.

**Security trade-offs:** a leaked token can be tried at **both Resource Servers**. All audiences in the token share the lifecycle of that token itself, unless the AS has an explicitly designed supplementary policy mechanism. Independent evaluation and revocation per API can be harder.

There is no rule that multi-audience is always wrong; however, **the more audiences, the larger the surface where the credential can be used**. The choice must weigh data sensitivity, permission isolation, architecture, and revocation requirements.

## 3. How does the Authorization Server issue a multi-audience token?

In OAuth 2.0, the **Authorization Server** is responsible for deciding which Resource Servers a token is intended to be used at. A client **has no right to add audiences itself** simply by sending a list.

**RFC 8707 — Resource Indicators for OAuth 2.0** defines the `resource` parameter to specify target resources in authorization/token requests, when supported by the AS.

### 3.1. Example requesting multiple resources

In the `client_credentials` flow, a request can specify multiple resources by repeating the `resource` parameter per RFC 8707:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials>

grant_type=client_credentials&scope=orders.read%20inventory.read&resource=https%3A%2F%2Fapi.orders.example&resource=https%3A%2F%2Fapi.inventory.example
```

Key points to understand:

- `resource` is a **client request**, not proof that the client was granted permission.
- The client is requesting two target resources and two scopes in the example.
- The AS must authenticate the client and check resource registration, grant, scopes, and policies of each API.
- **Not every AS supports issuing one token for multiple resources**. The AS may reject a multi-resource request or require the client to request separate tokens per resource under the product contract.
- When an AS supports multiple resources, it must explicitly determine the actual granted audiences. Never assume “client asked for two APIs” means every subsequent request is automatically valid.

If per-API isolation is needed, an often easier-to-control design is **two independent token requests**, each with one `resource` and corresponding scopes. The example above only illustrates the ability to **state multiple resources**, not a promise that a specific AS will issue a multi-audience token.

### 3.2. Authorization decision flow

```mermaid
flowchart TD
    A["Client xin Orders + Inventory"] --> B["AS xác định client, grant và resource indicators"]
    B --> C{"Các resource đã được đăng ký?"}
    C -->|Không| X["Từ chối theo policy/giao thức"]
    C -->|Có| D{"Client và grant được phép truy cập cả hai?"}
    D -->|Không| X
    D -->|Có| E{"Scope yêu cầu hợp lệ trên từng resource?"}
    E -->|Không| X
    E -->|Có| F{"Chính sách cho phép token đa audience?"}
    F -->|Không| Y["Yêu cầu token riêng hoặc từ chối"]
    F -->|Có| G["AS chọn audience và scope thực tế được duyệt"]
    G --> H["Phát hành opaque token có metadata ràng buộc"]
```

This is a **recommended policy model**; OAuth does not mandate that every AS use the same registry table or decision algorithm.

The AS should verify at least:

1. **Resource registration:** Orders and Inventory are resources managed by the trusted AS.
2. **Client permissions:** is the client allowed to request tokens for **each resource**?
3. **Grant/subject permissions:** do the grant type, subject, and delegated permissions allow each API?
4. **Scope mapping:** `orders.read` maps to Orders, `inventory.read` maps to Inventory; do not automatically swap scopes between resources.
5. **Token policy:** are multiple audiences allowed in one access token, how many audiences maximum, and what is the token lifetime?
6. **Sensitivity:** is it acceptable to combine ordinary business APIs with sensitive finance/HR APIs in the same token?
7. **Lifecycle:** when part of permissions is withdrawn, can the token be invalidated and a narrower token re-issued without creating gaps?

### 3.3. Multiple audiences do not mean fine-grained per-audience scope binding

Suppose a token has:

```json
{
  "active": true,
  "aud": [
    "https://api.orders.example",
    "https://api.inventory.example"
  ],
  "scope": "orders.read inventory.read"
}
```

This shared metadata **does not itself represent a structured mapping table** such as:

```text
Orders    -> orders.read
Inventory -> inventory.read
```

That depends on how **the parties interpret the scope contract**. Each RS must check scopes relevant to its own API; if there are generic scope names like `read`, extra care is needed to avoid inadvertently opening permissions in both places.

A risky design:

```text
aud   = [Orders, Billing]
scope = read
```

If Orders and Billing both interpret `read` as permission to read all corresponding resources, one token can have an unintentionally broad usage scope. Use namespaced scopes and narrow audiences when clear permission separation is needed.

## 4. Representing multiple audiences in an introspection response

With an **opaque token**, the token string is not a source of claims that the RS can parse itself:

```text
opq_h7A3d9...random-reference...
```

The RS typically uses **OAuth 2.0 Token Introspection (RFC 7662)** to query the AS. The `aud` parameter in the response describes one identifier or a list of identifiers of the services intended to receive the token.

### 4.1. Introspection request

```http
POST /introspect HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <resource-server-credentials>

token=opq_h7A3d9...random-reference...&token_type_hint=access_token
```

`token` is a required parameter; `token_type_hint` is an optional hint. The RS must use **HTTPS/TLS**, authenticate to the AS via a supported mechanism, and call only the trusted configured endpoint. Never take the URL from the token or a client-supplied header.

### 4.2. Response with an audience array

```json
{
  "active": true,
  "token_type": "Bearer",
  "iss": "https://auth.example",
  "client_id": "sales-dashboard",
  "sub": "user-42",
  "aud": [
    "https://api.orders.example",
    "https://api.inventory.example"
  ],
  "scope": "orders.read inventory.read",
  "exp": 1893456000
}
```

An array `aud` value is a **way to represent multiple audiences** aligned with the audience list concept in RFC 7662 and JWT `aud` (RFC 7519). However, the **AS–RS contract must define the exact accepted data types**.

You may encounter a single-audience token returned as a string:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read"
}
```

### 4.3. Is `aud` a required field?

**No.** In a successful introspection response, **`active` is a required field**, while `aud` and `scope` are **optional metadata per RFC 7662**.

This means:

- `{"active": true}` can be structurally valid at the protocol level.
- Yet if the RS must prove the token was issued for **its own audience**, `active: true` alone **does not provide enough information to ALLOW**.
- `aud` or **an equivalent trusted binding** designed with the AS and caller must exist.
- When evidence about audience is missing, **deny access** rather than inferring the token is for all APIs.

The AS can **restrict information by introspection caller**. An RS without permission to inspect token metadata should not receive full sensitive info just because it possesses the token string.

### 4.4. Example RS handling an audience array

Orders API knows from configuration:

```text
expectedAudience = "https://api.orders.example"
requiredScope    = "orders.read"
```

Upon receiving the response, the RS performs:

```text
1. Response đến từ AS tin cậy và được parse đúng.
2. active là boolean true.
3. aud chứa chính xác "https://api.orders.example".
4. scope chứa đúng phần tử "orders.read".
5. Token còn hạn và ràng buộc người trình thỏa mãn.
6. Subject/client có quyền đối với đơn hàng yêu cầu.
7. Nếu tất cả đúng: ALLOW; nếu bất kỳ điều kiện nào thiếu: DENY.
```

**The entire audience list does not need to match solely Orders** if the contract permits multi-audience tokens. However, Orders must be **one of the granted audiences**, and the remaining conditions must independently hold.

## 5. How to match audiences safely

Having multiple audiences makes parsers and policies more error-prone than a single audience.

### 5.1. Exact membership check, no substrings

Suppose:

```text
expected = "https://api.orders.example"
received = "https://api.orders.example.attacker.test"
```

**Wrong**:

```javascript
const allowed = received.startsWith("https://api.orders.example");
```

The attacker's string starts with that string too, yet **is not the same Resource Server**.

With an audience list, check for the **exact identifier**:

```javascript
const expected = "https://api.orders.example";
const audiences = [
  "https://api.orders.example",
  "https://api.inventory.example"
];
const audienceMatch = audiences.includes(expected);
```

Any URI normalization (trailing slash, port, case, scheme, path) must follow the **published contract**. Do not strip paths or relax matching merely to avoid configuration errors.

### 5.2. Data types and abnormal values

A strict parser may accept:

- A non-empty audience string.
- A non-empty array of non-empty audience strings.

It should reject when `aud` is `null`, a number, an object, an array with non-string elements, or an abnormally large/malformed structure, unless the trust contract specifies otherwise.

Example response that **must not be granted access**:

```json
{
  "active": true,
  "aud": [null, "https://api.orders.example"]
}
```

Do not coerce `null` or objects into strings and let them pass. If an AS returns single audiences only as a string while an RS only accepts arrays, compatibility issues can arise; thus schemas must be agreed upon, tested, and handled by policy, **never turning parser errors into skipping audience validation**.

### 5.3. Do not infer multiple audiences from domain names

Audiences:

```text
https://api.orders.example
https://api.inventory.example
```

do not mean every subdomain of `example` is permitted to receive the token. Likewise, a token with audience `https://api.example` is not automatically intended for every backend behind the `api.example` gateway, unless the architecture **defines a shared facade** and the gateway deliberately enforces authorization.

## 6. Scopes per Resource Server when a token has multiple audiences

A token:

```json
{
  "active": true,
  "aud": [
    "https://api.orders.example",
    "https://api.inventory.example"
  ],
  "scope": "orders.read inventory.read"
}
```

is presented to two APIs:

| Request | Right audience? | Right scope? | Conclusion |
| --- | --- | --- | --- |
| `GET /orders/ord-123` at Orders | Yes | Has `orders.read` | Proceed to check order permissions |
| `DELETE /orders/ord-123` at Orders | Yes | Missing `orders.delete` | Reject operation |
| `GET /inventory/sku-88` at Inventory | Yes | Has `inventory.read` | Proceed to check inventory permissions |
| `POST /inventory/adjust` at Inventory | Yes | Missing `inventory.adjust` | Reject operation |
| `GET /invoices/inv-1` at Billing | **No** | Regardless of scope | **Reject token** |

**Scope does not expand audience. Audience does not expand scope.** Both conditions must be met.

### 6.1. Generic scopes and risk of misinterpreting permissions

Avoid overly ambiguous scope names:

```text
aud = [Orders, Inventory]
scope = read
```

If both APIs define `read` differently, assessing true exposure becomes difficult and unintended permissions easily emerge. Prefer **domain-namespaced scope conventions** or explicitly published mapping policies.

Furthermore, even with scope `orders.read`, the Resource Server must still check **owner, tenant, sharing, ACL, and business rules** on each order. Scope is not permission to read every record.

### 6.2. Check scopes by whole elements

For example:

```text
granted = "orders.read inventory.read"
required = "orders.read"
```

The RS should split into a set of scopes and match exactly, rather than:

```text
if granted.includes("read"):
    allow  // Sai
```

`orders.read.private` does not automatically equal `orders.read`. For endpoints requiring multiple scopes, explicitly define **AND** vs. **OR** conditions rather than inferring from the number of audiences.

## 7. Multiple audiences and API gateway architectures

Microservice systems often have one gateway for multiple services:

```mermaid
flowchart TD
    C[Client] --> G[API Gateway]
    G --> O[Orders Service]
    G --> I[Inventory Service]
    G --> B[Billing Service]
    G -.-> AS[Authorization Server / Introspection]
```

There are at least two ways to design audience:

### 7.1. Audience per target Resource Server

The gateway receives a request and resolves the route:

```text
GET /orders/*      -> expected aud = https://api.orders.example
GET /inventory/*   -> expected aud = https://api.inventory.example
GET /billing/*     -> expected aud = https://api.billing.example
```

With a token carrying `aud=[Orders, Inventory]`:

- Orders route: gateway may accept at the audience step.
- Inventory route: likewise, if scopes and policy pass.
- Billing route: gateway must reject.

In this architecture, the gateway **must not assume** that because a token passed on the Orders route it has access to Billing on another request. It must **select expected audience per route and re-match**.

### 7.2. Audience of a shared API facade

Another option treats the gateway/facade as one logical Resource Server:

```text
aud = https://api.example
```

The gateway checks the token for the facade, then authorizes per route and passes trusted identity to backends. This **is not automatically a multi-audience token**: there is only **one logical audience** at the edge layer, even though the gateway reaches multiple backends.

Risk: a shared audience can create a broad permission zone if route and scope policies are loose. Backends still need **authenticated context** and resource permission checks. Never treat “same gateway” as grounds to allow all backends automatically.

### 7.3. Protecting identity metadata during forwarding

If the gateway introspected and wants to pass context down to services:

```http
GET /internal/orders/ord-123 HTTP/1.1
Host: orders.internal
X-Verified-Subject: user-42
X-Verified-Scopes: orders.read
X-Verified-Audience: https://api.orders.example
```

These headers **do not carry cryptographic authenticity on their own**. The gateway must strip/overwrite any client-supplied identity headers, while backends accept context only from an authenticated gateway (mTLS, service identity, or signed internal token, plus network policy). If a backend can be called directly, it must never trust such headers merely because their names start with `X-Verified-`.

## 8. Service-to-service: can a multi-audience token be forwarded?

Suppose a Client uses a token with Orders and Inventory audiences to call Orders Service. Then Orders Service wants to call Inventory Service.

**Inventory being in the audience list does not prove Orders Service is permitted to call Inventory on the client's behalf in all circumstances.** You must check:

- **Is the token Bearer or sender-constrained?** If DPoP or mTLS binding exists, Orders Service may lack the key/certificate proof required to present the token validly.
- **Does the delegation model allow forwarding?** A token is issued to a client, not automatically as a credential for a backend to use arbitrarily at another service.
- **Are scopes and data permissions appropriate?** Inventory may require `inventory.read` and separate tenant permissions.
- **Must original client identity, actor, and audit be preserved?** Uncontrolled token passing blurs accountability.

A safer model for many systems is:

1. Orders Service authenticates the request and caller permissions.
2. If calling Inventory on behalf of the caller is needed, use **OAuth 2.0 Token Exchange (RFC 8693)** when supported by the AS, or a separately authorized service-to-service flow.
3. The AS evaluates subject, client/actor, Inventory audience, and allowed scopes.
4. Orders Service receives a **token targeted to Inventory**, typically with minimal permissions and lifetime.
5. Inventory verifies the token/metadata and enforces its own resource permissions.

Token Exchange is **a new authorization decision**, not editing the `aud` array of the source token. When a system intentionally permits forwarding a multi-audience token, trust conditions and scope limits must be explicitly documented to prevent *confused deputy* issues.

## 9. How do multiple audiences affect revocation?

An opaque token with two audiences is still **one access token**. If the AS revokes the entire token, it generally **ceases to be active at all audiences** once Resource Servers observe the updated revocation state.

For example:

```text
Token T:
  audiences = [Orders, Inventory]
  expires   = 10:10
  active    = true

10:03 AS thu hồi token T
10:03+ Các RS introspect lại / invalidated cache -> active = false
```

Consequences:

- Revoking the token can disrupt both Orders and Inventory even if only one API needed blocking.
- “Revoke T's access at Inventory while keeping it valid at Orders” **is not a default capability of a multi-audience token**.
- Some ASs may apply introspection policies per caller or resource and return different statuses by context. If relying on that, explicit contracts, cache controls, and tests are required; **never assume support**.
- If independent per-API revocation is required, **issuing separate tokens per audience** is usually simpler and easier to prove.

### 9.1. When a user disconnects access for one API

For example, the user disconnects Inventory while continuing to use Orders:

**Separate-token model:** revoke the Inventory token, keep the Orders token if policy permits.

**Multi-audience token model:** it is safer to revoke the old token and issue a new token carrying only the Orders audience after evaluating grant/policy. Do not alter `aud` in cache or let RSs guess that one audience was “removed” while the old token remains active.

In systems with multiple replicas, measure how long it takes for revocation state to take effect across RSs. **Revoking at the AS does not mean all RSs immediately reject** if they still hold active cached results.

### 9.2. Refresh tokens and audience scope

A refresh token can be used to obtain new access tokens, yet the AS must ensure the new request **does not expand resource/audience/scope beyond the grant and policy**. A grant covering only Orders must not turn into multi-audience Orders + Inventory simply because the client added a `resource` parameter at the token endpoint.

If permissions change, the AS needs to narrow the audience on the next access token, manage refresh-token rotation/reuse per policy, and invalidate old tokens when needed. Never treat editing metadata of an RS-cached token as a valid refresh strategy.

## 10. Introspection caching with multiple audiences

Introspecting on every request adds latency and AS load. Gateways or RSs may cache results, but must preserve **trust context** and bound lifetime.

### 10.1. Cache keys and metadata

A reference cache key:

```text
cacheKey = HMAC(cacheSecret, rawOpaqueToken)
         + configuredIssuerNamespace
         + introspectionCallerOrResourceContext
```

This is a modeling approach, not a mandatory format. Including caller context matters if the AS **filters metadata per Resource Server** or scopes token status to the introspecting party.

For example, Orders API receives response:

```json
{
  "active": true,
  "aud": [
    "https://api.orders.example",
    "https://api.inventory.example"
  ],
  "scope": "orders.read inventory.read",
  "exp": 1893456000
}
```

Billing API must not reuse this response merely because `active: true`. Billing must check **its own** audience, even when cached metadata has not expired.

### 10.2. Cache TTL by expiration and revocation requirements

If `exp` is present, positive TTL should be bounded:

```text
remaining = max(0, exp - now - clockSkewMargin)
ttl = min(configuredMaxPositiveTtl, remaining)
```

`exp` is a Unix timestamp in seconds, not an `expires_in` duration. If `exp` is absent, use a finite max TTL per contract or skip caching for sensitive endpoints.

For example:

| Time | Event | Behavior RS may observe |
| --- | --- | --- |
| 10:00:00 | RS caches `active=true, aud=[Orders,Inventory]` for 30 seconds | Has unexpired metadata |
| 10:00:01 | AS revokes token | AS updates token state |
| 10:00:12 | Request arrives at Orders or Inventory | Cache may still show token active |
| 10:00:30 | Cache expires or is invalidated | RS re-introspects and rejects token |

A 30-second TTL is just an example. If the revocation target is **under 5 seconds**, using a 30-second cache alone without invalidation **does not meet it**. Multiple audiences mean invalidation must span **multiple Resource Servers**, not just one.

### 10.3. Do not use expired cache when AS fails

When the AS times out, returns HTTP 5xx, has DNS/TLS errors, or RS introspection authentication fails:

- If **unexpired, matching-issuer and caller/context cache** exists, the RS may use it per published policy.
- If no valid cache exists, **fail closed**.
- **Do not** treat a timeout as `active: true`.
- **Do not** extend a token's TTL merely to maintain availability during an AS outage.

Every cache hit must still undergo request audience, scope, and resource permission checks.

### 10.4. Multi-Resource Server cache invalidation

If the AS emits revocation events, you must:

1. Purge relevant entries across gateway/RS caches, including across multiple instances and regions.
2. Handle duplicate, delayed, or out-of-order events, and resynchronize after disconnects.
3. Avoid publishing raw Bearer tokens into event buses/logs unless strictly necessary; use derived identifiers or protected mechanisms.
4. Measure the time from when the AS persists revocation to when **every protected API** rejects the token.
5. Never resurrect an active entry from stale events or replicas after the token has been revoked.

## 11. Error handling when checking multi-audience tokens

The RS should not grant access when trusted audience evidence is lacking.

| Situation | Appropriate outcome |
| --- | --- |
| `active: false` | Reject token |
| `active: true` and `aud` contains exact RS audience | Continue checking other conditions |
| `active: true` yet `aud` lacks RS audience | Reject token |
| `aud` missing and no equivalent trusted binding | Reject |
| `aud` wrong type, empty array, null/object element | Deny access, log contract error |
| Right audience but missing scope | Reject operation |
| Right audience/scope but lacks object permission | Reject resource access |
| AS timeout, no valid cache | Deny access; return appropriate dependency error |
| AS returns `active: true` without RS-required metadata | Deny access |
| Validly signed JWT with wrong audience | Reject at RS |

Per **RFC 6750**, when a token is invalid for the current RS, 401 with a Bearer challenge may be used:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

If the token is valid for the RS yet lacks the required scope, 403 is typically used:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
Cache-Control: no-store
```

When the AS cannot provide introspection and no unexpired cache exists, **503 Service Unavailable** may be returned instead of misattributing token status. The key is that **requests must never enter the data-returning path** without verification grounds.

## 12. Safe multi-audience validation pseudocode

The following example illustrates an RS accepting `aud` as **string or string array per contract** and always checking scopes/permissions.

```text
function parseAudiences(rawAud):
    if rawAud is a nonempty string:
        return SET(rawAud)

    if rawAud is a nonempty array:
        if array length > MAX_ALLOWED_AUDIENCES:
            return INVALID
        for entry in rawAud:
            if entry is not a nonempty string:
                return INVALID
        return SET(entries)

    return INVALID

function validateForRoute(opaqueToken, route, request):
    expectedAudience = trustedRouteConfig(route).audience
    requiredScopes = trustedRouteConfig(route).scopes

    response = introspectOrUnexpiredContextCache(
        opaqueToken,
        trustedAsEndpoint,
        resourceCallerContext
    )

    if response unavailable:
        return DENY_DEPENDENCY_ERROR

    if response.active is not exactly boolean true:
        return DENY_INVALID_TOKEN

    audSet = parseAudiences(response.aud)
    if audSet == INVALID:
        return DENY_INVALID_TOKEN

    if expectedAudience not in audSet:
        return DENY_INVALID_TOKEN

    if not tokenTimeAndSenderBindingValid(response, request):
        return DENY_INVALID_TOKEN

    scopes = parseExactSpaceDelimitedScopeSet(response.scope)
    if not scopes satisfy requiredScopes:
        return DENY_INSUFFICIENT_SCOPE

    principal = constructVerifiedPrincipal(response)
    return CONTINUE_TO_OBJECT_AND_TENANT_AUTHORIZATION(principal)
```

A resource check function may proceed:

```text
function getOrder(request, verifiedPrincipal):
    order = ordersRepository.findById(request.orderId)
    if order does not exist:
        return 404

    if order.tenantId not authorized for verifiedPrincipal:
        return 403 or 404 by concealment policy

    if not policy.canReadOrder(verifiedPrincipal, order):
        return 403 or 404 by resource policy

    return 200 with permitted order fields
```

**Do not** treat `CONTINUE_TO_OBJECT_AND_TENANT_AUTHORIZATION` as ALLOW. Token verification and data authorization are two distinct steps. To prevent BOLA, especially in list/search/batch endpoints, check permissions on each object and constrain result sets before returning.

## 13. Comparing multi-audience in opaque and JWT access tokens

Audience does not depend on token format; the difference lies in how the RS **receives and verifies evidence**.

| Aspect | Opaque access token | JWS-format JWT access token |
| --- | --- | --- |
| Where is audience located? | AS state/metadata, should not be inferred from token string | Signed `aud` claim in JWT payload |
| How RS gets audience | Introspection/lookup from trusted source | Read claims after verifying signature |
| Single or multiple audiences | Per AS–RS contract; `aud` may be identifier/list | Per RFC 7519, `aud` may be string or array |
| Revocation status | Fresh introspection can see inactive; cache adds lag | Offline signature verification does not see revocation automatically |
| Scope check | Verified metadata via AS | Verified claims and applicable profile |
| Dangerous mistake | Trusting `active: true` and skipping audience | Only decoding JWT or verifying signature while forgetting `aud` |
| Resource permissions | Must be checked by RS | Must be checked by RS |

With JWTs, the Resource Server must verify **issuer, signing algorithm/key, audience, exp/nbf, and token profile**. A JWT validly signed for Inventory **must not be accepted at Billing** if Billing is not in the token's audience. Never confuse an OpenID Connect **ID token** with an access token simply because both can contain an `aud` claim.

Sender-constrained tokens (DPoP, mTLS-bound tokens) require additional key/certificate proof and binding verification at every presentation point as designed. Multiple audiences **do not relax** these requirements.

## 14. Design scenario: sales dashboard using Orders and Inventory

Business requirements:

- Employees view orders and inventory in one UI.
- Orders holds customer data; Inventory holds warehouse data.
- Employees must not view Billing data.
- Administrators can revoke Inventory access while keeping Orders access.
- The system needs to minimize how long a revoked token remains accepted.

Two solutions:

### 14.1. One token for Orders + Inventory

```text
aud   = [Orders, Inventory]
scope = orders.read inventory.read
ttl   = 5 phút (ví dụ)
```

Suitable if the AS can issue multi-audience, both APIs are allowed to share a credential, the client genuinely needs it, and operations accept **shared token revocation**. Yet when Inventory permission is withdrawn, a plan to terminate the existing token is needed (e.g., revoke the old token and issue a new Orders token) so Inventory does not keep accepting the token until `exp` or cache expiry.

### 14.2. Two narrow tokens per Resource Server

```text
Token O:
  aud = Orders
  scope = orders.read

Token I:
  aud = Inventory
  scope = inventory.read
```

This approach is easier to control when **independent revocation**, isolating sensitive data, and limiting damage if one token leaks are required. The application pays the cost of managing multiple tokens, yet the security isolation may be worth it.

**Design recommendation for this scenario:** if revoking Inventory while retaining Orders is important, prefer **separate tokens per Resource Server**. Multi-audience should be adopted only with clear justification and tested usage boundaries, caching, and revocation across all relevant APIs.

## 15. Common security mistakes

**Mistake 1 — Assuming any token from the same issuer works for every API.** Same issuing AS is not the same audience. Every RS must check expected audience.

**Mistake 2 — Checking only `active: true`.** An active token lacking the RS's audience must still be rejected.

**Mistake 3 — Using `startsWith` on audience URIs.** `https://api.orders.example.attacker.test` is not the Orders audience.

**Mistake 4 — Trusting a client-supplied `aud` array.** Metadata is only trusted when verified by the AS or passed through an authenticated internal context.

**Mistake 5 — Treating multiple audiences as multiple permissions.** `aud=[Orders,Inventory]` does not automatically grant `orders.write` or `inventory.adjust`.

**Mistake 6 — Using a generic `read` scope without resource bounds.** A token can unintentionally expand read access beyond expectations.

**Mistake 7 — Skipping resource permissions.** `orders.read` does not allow viewing another tenant's orders; RBAC/ABAC/ReBAC/ACL is required.

**Mistake 8 — Automatically forwarding tokens from service A to B.** Must evaluate delegation rights, audience, sender constraints, and audit; use token exchange when appropriate.

**Mistake 9 — Caching introspection with the wrong caller context.** Orders' result is not automatically valid for Billing. Re-verify audience on every request.

**Mistake 10 — Revoking one audience yet leaving the old token active indefinitely.** If multi-audience tokens do not support per-audience revocation, you must revoke/reissue or have an equivalent trusted AS–RS policy.

**Mistake 11 — Ignoring `aud` data types.** Null/object arrays or empty strings must never become valid audiences via type coercion.

**Mistake 12 — Skipping audience checks during AS errors.** A dependency outage is no basis for opening access; fail closed and use unexpired cache per policy.

## 16. Test matrix for multiple audiences

| Test case | Expected outcome |
| --- | --- |
| Active token, `aud=[Orders,Inventory]`, has `orders.read`, user authorized for order | Orders allowed after all checks pass |
| Same token calls Inventory with `inventory.read` and stock permissions | Inventory allowed after all checks pass |
| Same token calls Billing without Billing audience | Billing rejects |
| Active token, `aud=[Orders,Inventory]` lacking `orders.delete` | DELETE Orders rejected |
| Active token, `aud=Orders` only, calls Inventory | Inventory rejects |
| Inactive token even with matching audience | RS rejects |
| `aud` is a string of one registered audience | RS handles per corresponding schema |
| `aud` is an array of two valid strings | RS handles per multi-audience schema |
| `aud` is an empty array | Deny access if audience required |
| `aud` is an array with null/object/number | Deny access per strict parser |
| `aud` missing and no equivalent trusted binding | RS rejects |
| `aud` has matching URI prefix but different hostname | Reject |
| `aud` changes trailing slash contrary to contract | Reject until configuration aligns |
| AS does not support multiple `resource` values in one request | Handle error per contract; client requests separate tokens |
| Client not permitted for Inventory requests Orders + Inventory | AS denies authorization contrary to policy |
| Multi-audience token with generic `read` scope | Test that RSs do not misinterpret permissions |
| User has right scope but wrong order tenant | Reject at object authorization step |
| Gateway routes Inventory yet enforces Orders audience policy | Test detects and blocks bypass |
| Service A forwards client token to B outside delegation rules | B or policy layer rejects |
| mTLS/DPoP token missing valid proof at one RS | RS rejects despite matching audience |
| AS revokes token; both Orders and Inventory have cache | Measure and confirm revocation lag meets SLO |
| Revoke Inventory access while keeping Orders | Must have revoke/reissue process or equivalent trusted policy |
| AS timeout, cache expired | Deny access |
| AS timeout, valid context-matched cache | May use per policy and still check aud/scope |
| Introspection response HTTP 200 missing `active` | Deny access |
| JWT with valid signature missing RS audience | RS rejects |
| Flood of fake tokens | Rate limit/bulkhead protects AS, never fail open |

For production, monitor **audience mismatches**, number of active multi-audience tokens issued per client, introspection volume, cache hit/miss, time-to-enforce revocation across all RSs, and misrouted requests. Logs and audits must **never contain raw access tokens or introspection credentials**.

## 17. Checklist for safe multi-audience design

1. **Justify multi-audience need:** why must one token work across multiple RSs instead of multiple narrow tokens?
2. **Register audiences explicitly:** each Resource Server has a stable identifier, issuance policy, and owner.
3. **Define resource request protocol:** does the AS support RFC 8707, multiple `resource` parameters, and which policy responses?
4. **Verify client/grant:** the client has permission for **every audience**, not just the first one in the list.
5. **Restrict scopes:** domain-separated scopes or explicit mapping rules; avoid ambiguous generic scopes.
6. **Define introspection metadata:** string/array `aud`, accepted schema, size limits, behavior when metadata is missing.
7. **Check audience at RS/gateway:** exact match against route's expected audience, no prefix/substring.
8. **Never skip object authorization:** subject/client, tenant, owner, ACL, and business policy per record.
9. **Specify service-to-service rules:** when is forwarding allowed, when is token exchange or a separate token required?
10. **Account for sender constraints:** mTLS/DPoP must be checked at each presentation point when applied.
11. **Design revocation:** shared token revocation or independent per-RS revocation; choose separate tokens if lifecycles must diverge.
12. **Boundary-aware caching:** appropriate issuer/caller namespacing, finite TTL never exceeding `exp`, multi-replica invalidation.
13. **Fail closed on errors:** AS/JSON/cache failures never make a token active or add audiences.
14. **Negative testing:** right issuer but wrong audience, missing scope, wrong tenant, wrong-type arrays, gateway bypass.
15. **Monitoring and audit:** measure revocation lag, audience mismatches, never log credentials.

**Conclusion:** A token with **multiple audiences** is a token deliberately issued for **multiple specific Resource Servers**, not a token usable everywhere. With opaque access tokens, the RS obtains that info via **introspection or an equivalent trusted source**, then matches its own audience alongside **`active`, scope, expiration, presenter binding, and resource permissions**. Multi-audience can be convenient for clients, yet also expands risk exposure and complicates independent revocation. **Separate tokens per Resource Server** are usually the easier-to-control choice when isolating permissions and lifecycles.

### Related standards

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** OAuth roles, access tokens, scopes, and grants.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** using Bearer tokens and `invalid_token`, `insufficient_scope` errors.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active` and `aud` metadata in introspection responses.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** the `resource` parameter to indicate target resources, including multiple resources when supported.
- **RFC 8693 — OAuth 2.0 Token Exchange:** issuing new tokens per AS-approved audience/actor/delegation.
- **RFC 7519 — JSON Web Token (JWT):** `aud` as string or array.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** audience and validation in the JWT access token profile.
- **RFC 8725 — JSON Web Token Best Current Practices:** validating JWTs with trusted sources, algorithms, issuer, and audience.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking tokens and impact on multiple Resource Servers.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained tokens in protected requests.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** current security recommendations for OAuth 2.0.
