# Checking Token Well-Formedness

An application may send an access token string that is syntactically valid yet **no longer has permission to access the API**: the token has expired, been revoked, is intended for another Resource Server, or lacks the required scope. Therefore, **token validation** is mandatory work before the Resource Server processes an authentication-requiring request.

In OAuth 2.0, an **opaque access token** is a token whose string structure the client and Resource Server **must not rely on to infer content or validity on their own**. To verify, the Resource Server must ask the **Authorization Server** via **OAuth 2.0 Token Introspection (RFC 7662)**, or use a trusted state-lookup mechanism designed by the system. This is the core difference from digitally signed JWT access tokens, whose signatures and claims can be verified directly at the API.

This lesson belongs to the **Opaque Token Format** chapter, focusing on the question: **Which checks must a Resource Server perform to confirm that an opaque token is genuinely valid and usable for the current request?** Content also covers scope, audience, lifetime, revocation, caching, and fault tolerance to build a secure token verification system.

## 1. What does "valid token" actually mean?

Suppose a client calls:

```http
GET /v1/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_7p8XcN4v...opaque...
```

To make a decision, separate two layers:

**Layer 1 — Token validation:** the Resource Server needs to know whether the token is recognized by a trusted Authorization Server, is still active, is intended for this API, and satisfies time and usage constraints.

**Layer 2 — Request authorization:** once the token is valid, the Resource Server continues checking whether the client/subject has the corresponding scope and is genuinely authorized to access **order `ord-123`** under the system's permission policies.

A token with **`active: true` is not enough to conclude ALLOW**. Likewise, a subject who owns the order must not be granted access using a forged, expired, or wrong-audience token.

### 1.1. Questions to answer before granting access

| Condition | Question | Verification source |
| --- | --- | --- |
| Trusted issuer | Is the token verified by the AS system trusted by the API? | Trusted introspection channel, issuer/AS configuration |
| Status | Is the token active? | `active` in introspection result or authoritative state |
| Audience | Is the token intended for the current API? | `aud` or equivalent constraint per AS–RS contract |
| Scope | Does the token grant permission for the requested operation type? | Verified `scope` |
| Time | Is the token unexpired / within defined bounds? | AS status, `exp` if present, timing rules |
| Subject/client | Which subject/client does the token represent? | `sub`, `client_id`, or appropriate trusted source |
| Sender binding | Does the token require mTLS/DPoP or other conditions? | Verified metadata/binding and corresponding proof |
| Resource permission | Is the subject/client authorized to access the specific record? | ACL, RBAC/ABAC/ReBAC, tenant, and business policy |

Not every field in the table is mandatory in **every introspection response**. However, **every condition the API needs to decide must have trustworthy proof**; if missing, reject.

## 2. Why can't an opaque token be verified by reading the string?

An opaque token can be a random reference string, such as:

```text
opq_7p8XcN4vQz5b2...opaque-random-value...
```

The Authorization Server can use that value to locate a server-side record:

```text
Token lookup key
    |
    v
Authorization Server / Token Store
    |-- client_id: reporting-client
    |-- subject: user-42
    |-- audience: https://api.orders.example
    |-- scope: orders.read
    |-- expires_at: ...
    |-- state: active / revoked
```

This is an **illustrative storage model**, not a mandatory standard format. An AS may store token hashes, use distributed stores, or use an unpublished internal format.

Things that **do not prove** an opaque token is valid:

- A string having a "right-looking" length, `opq_` prefix, or consisting solely of Base64URL characters.
- A token containing two dots or looking like a JWT in shape.
- A client decoding part of the string and seeing `scope` or `sub`.
- A token that worked earlier without an unexpired verification result.
- A token lacking `exp` in its string being inferred as non-expiring.

**Opaque** describes a processing boundary: the recipient does not know or should not use internal structure to make decisions. It does not mean tokens are always purely random strings, nor does it guarantee tokens were generated securely on its own. **The Authorization Server must issue unpredictable/unforgeable tokens under its chosen mechanism**; the Resource Server must verify status via a trusted source.

### 2.1. Do not trust format, yet still filter input

The Resource Server should verify a token is present, follows the `Bearer` scheme, does not exceed size limits, and causes no processing errors. This is **syntax and resource-limit checking**, not a replacement for validation.

For example:

```text
"opq_abc..."     -> Có thể hợp cú pháp, nhưng chưa biết còn hiệu lực
"anything"       -> Chuỗi bất kỳ, không được cấp quyền
""               -> Không có credential hợp lệ
"Bearer Bearer"  -> Header/token malformed
```

Never use an AS implementation's length, prefix, or regex rules to **grant access on your own**. If bad inputs must be blocked before introspection to reduce load, treat that as a filter for **early rejection**, not an authentication mechanism.

## 3. Verification flow using OAuth 2.0 Token Introspection

**RFC 7662** standardizes how an authorized component asks the Authorization Server about a token's status and metadata.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: GET /orders/ord-123 + Bearer opaque token
    RS->>RS: Kiểm tra route/header và cache
    opt Cache miss hoặc cần trạng thái mới
        RS->>AS: POST /introspect, xác thực RS
        AS->>AS: Tra token, hạn, thu hồi, policy
        AS-->>RS: active + metadata được phép tiết lộ
    end
    RS->>RS: Kiểm tra active, aud, scope, exp, binding
    alt Token không hợp lệ hoặc sai phạm vi
        RS-->>C: 401 / 403 theo nguyên nhân
    else Token và scope hợp lệ
        RS->>RS: Kiểm tra quyền trên ord-123
        alt Có quyền tài nguyên
            RS-->>C: 200 OK
        else Không có quyền tài nguyên
            RS-->>C: 403 / 404 theo chính sách
        end
    end
```

### 3.1. Introspection request

Example of a Resource Server using client credentials issued by the AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=opq_7p8XcN4vQz5b2...opaque...&token_type_hint=access_token
```

Key points:

1. `POST` with **`application/x-www-form-urlencoded`** body per RFC 7662; the token must be encoded per form rules.
2. `token` is the required parameter holding the token to look up.
3. `token_type_hint` is an optional hint (e.g., `access_token`), **not proof the token is the right type**.
4. The Resource Server must **authenticate to the AS via a permitted mechanism**, such as confidential client authentication or mTLS, and receive only metadata within its allowed scope.
5. The introspection endpoint must be a **preconfigured trusted URL**, never a URL taken from headers/tokens sent by a client.
6. Use **HTTPS/TLS**, verify certificates, and bound timeouts. Never place Bearer tokens or RS auth credentials in query strings or logs.

In systems with an API gateway, the gateway can handle introspection on behalf of the RS if trust boundaries are clearly designed. Even then, the backend must still verify resource permissions or check gateway-protected proof.

### 3.2. Response for an active token

The AS may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "token_type": "Bearer",
  "client_id": "reporting-client",
  "sub": "user-42",
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "iss": "https://auth.example",
  "exp": 1893456000
}
```

Where:

| Field | Meaning and usage |
| --- | --- |
| **`active`** | Token status according to AS; **mandatory** in successful introspection responses |
| **`token_type`** | Token type, e.g., `Bearer`; verify if required by API/contract |
| **`client_id`** | Client issued the token; not identical to Resource Owner |
| **`sub`** | Subject, typically the user in user flows; may be the client in machine-to-machine flows |
| **`scope`** | Granted scope string, usually space-separated |
| **`aud`** | Intended Resource Server/token audience |
| **`iss`** | Issuer, if returned by AS; verifiable per contract |
| **`exp`** | Expiration timestamp in Unix **seconds**, if returned |

**Only `active` is mandatory under RFC 7662.** Other fields are metadata depending on the AS, token, caller permissions, and system configuration. The RS must know **which fields are mandatory in its API contract**. If access-deciding metadata is missing without an alternative trusted source, **access must not be allowed**.

Note: the `Cache-Control: no-store` header in the example is an HTTP transport protection policy for sensitive content; it **is not a directive forbidding all internal RS cache designs**. If implementing a dedicated introspection cache, caching must be designed and controlled at the application layer with suitable TTL, access controls, and revocation policy.

### 3.3. Inactive token

The AS may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

Cases yielding an inactive result can include nonexistent, expired, revoked tokens, or tokens invalid in the Resource Server's context. The AS may omit specific reasons to avoid leaking token information.

**Do not confuse HTTP 200 with a valid token.** The success status of the introspection request and the token's `active` value are two different things:

- `HTTP 200 + {"active": true}`: token is active per AS info, **continue** checking audience/scope/permission conditions.
- `HTTP 200 + {"active": false}`: **reject** token.
- `HTTP 200` missing `active` or wrong type: response violates contract, **deny access**.
- `HTTP 401` due to **RS failing authentication with the introspection endpoint**: RS integration/auth error, **do not conclude the user's token is invalid**.
- `HTTP 5xx`, timeout, or TLS error: lacks fresh proof, must be handled as a **dependency error**, never defaulting to `active: true`.

## 4. Layered validation workflow

A secure Resource Server can implement the sequence of conditions in order:

```mermaid
flowchart TD
    A[Nhận request API bảo vệ] --> B{Header Bearer hợp lệ về cú pháp?}
    B -->|Không| X[401: Không có token hợp lệ]
    B -->|Có| C[Kiểm tra cache còn hạn hoặc introspection]
    C --> D{Xác minh trạng thái đáng tin được không?}
    D -->|Không - dependency lỗi| Y[Không cấp quyền; lỗi dịch vụ phù hợp]
    D -->|Có| E{active === true?}
    E -->|Không| X
    E -->|Có| F{Audience đúng Resource Server?}
    F -->|Không| X
    F -->|Có| G{Thời hạn và binding hợp lệ?}
    G -->|Không| X
    G -->|Có| H{Đủ scope cho thao tác?}
    H -->|Không| Z[403: Insufficient scope]
    H -->|Có| I{Được quyền với tài nguyên cụ thể?}
    I -->|Không| W[403 hoặc 404]
    I -->|Có| J[ALLOW và chỉ trả dữ liệu được phép]
```

Notably, **rejection branches must terminate the request before reading/writing protected data**. Cache, gateway, and business authorization layers must coordinate so a failed step never causes processing to accidentally fall through into the ALLOW branch.

### 4.1. Checking `active` with exact type

A subtle bug in languages with weak type coercion:

```text
if introspection.active:
    allow  // SAI nếu "false" là chuỗi được coi truthy
```

The required condition is the **JSON boolean value `true`**, not the string `"true"` or an arbitrary truthy value:

```text
if introspection.active is exactly boolean true:
    continue_validation
else:
    reject_token
```

### 4.2. Checking audience independently of scope

Suppose an active token has:

```json
{
  "active": true,
  "aud": "https://api.billing.example",
  "scope": "orders.read",
  "sub": "user-42"
}
```

This token **must not be accepted at the Orders API** because `aud` is the Billing API, regardless of having the string `orders.read` in scope. Audience is the **token's target recipient**, while scope is **operation permissions**. Both must match under an explicit contract.

Never match audience by prefix:

```text
expected = "https://api.orders.example"
received = "https://api.orders.example.attacker.test"

received.startsWith(expected) == true   // SAI nếu dùng để cho phép
received == expected                     // Đúng ý nghĩa đối chiếu chính xác
```

Some contracts may permit multiple audiences. In that case, the RS checks **that the verified audience set contains the exact registered audience of the RS**. If introspection omits `aud` when the API must prove that condition, rely on an **equivalent trusted binding** or reject.

### 4.3. Checking scope accurately

For example, `GET /orders/{id}` requires `orders.read`. Introspection result:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read orders.export"
}
```

The RS must split scope into individual elements and match **exactly**:

```text
required_scope = "orders.read"
granted_scopes = split_on_spaces(response.scope)

if required_scope in granted_scopes:
    continue
else:
    reject_insufficient_scope
```

**Never use `response.scope.includes("read")`.** Scopes like `orders.read.private` or `billing.read` do not automatically grant `orders.read`. For endpoints requiring multiple scopes, policy must distinguish **all** vs. **at least one** scope rather than applying an unclear blanket check.

### 4.4. Lifetime and valid-from times

The AS has usually considered token expiry when returning `active`, yet the RS must still obey metadata and timing conditions required by its contract. For example, `exp` can be used to compute **cache TTL bounds**.

```text
exp = 1893456000  // Unix seconds
now = trusted_current_time_seconds

if now >= exp:
    reject_token
```

Do not confuse `exp` with `expires_in` (the remaining seconds of validity when the AS issued the token). If the token/binding carries additional time conditions, the RS checks the exact rules or relies on the AS per contract.

## 5. Scope does not replace record-level permissions

After a token is verified active, right audience, unexpired, and carrying scope `orders.read`, the request:

```http
GET /v1/orders/ord-999 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_7p8XcN4v...opaque...
```

must still be rejected if `user-42` is not permitted to view `ord-999`.

A reference authorization expression:

```text
canReadOrder(principal, order):
    return (
        principal.scopes containsExactly "orders.read"
        AND order.tenantId in principal.allowedTenants
        AND (
            order.ownerId == principal.subject
            OR sharingPolicy.isReader(principal.subject, order.id)
            OR businessPolicy.hasApprovedSupportAccess(principal, order)
        )
    )
```

The token only confirms **delegation bounds** and subject context. The Resource Server must still enforce **RBAC, ABAC, ReBAC**, ACLs, or appropriate business policies. Skipping this step creates *Broken Object Level Authorization* (BOLA): an attacker merely swaps IDs in the URL to read others' data.

In multi-tenant systems, tenant checks must happen at an authoritative place. **Never trust a client-supplied `X-Tenant-Id`** as proof the subject has rights in that tenant.

### 5.1. Comparing outcomes at an endpoint

| Introspection / policy outcome | Conclusion |
| --- | --- |
| `active: false` | Invalid token → reject |
| `active: true`, `aud` of another API | Not meant for current RS → reject |
| `active: true`, right audience, missing `orders.read` | Missing operation permission → reject |
| `active: true`, right audience/scope, subject lacks permission on order | Missing object permission → reject |
| `active: true`, right audience/scope, subject has permission and business policy satisfied | **Allow** |
| Introspection failed, no unexpired verification data | **Deny**, handle as dependency failure |

## 6. Introspection caching: speed and state freshness

Introspecting directly on every request adds a round trip to the AS. This improves state freshness yet adds latency and dependency on AS infrastructure. **Caching introspection results** reduces load, though it can delay detecting revoked tokens.

### 6.1. An example revocation window

| Time | Event | Risk |
| --- | --- | --- |
| 10:00:00 | RS introspects token, gets `active: true` and caches for 30 seconds | Token is being accepted |
| 10:00:01 | AS revokes token | AS state has changed |
| 10:00:15 | Old token sent to RS | RS **may still accept** because cache is unexpired |
| 10:00:30 | Cache expires; RS queries AS again | Receives `active: false`, rejects |

If the target is blocking revoked tokens within **5 seconds**, a 30-second cache without invalidation **does not meet requirements**. This is an architectural choice, not an inherent property of "opaque".

### 6.2. TTL for `active: true` results

One way to bound TTL when a response includes `exp`:

```text
remaining_seconds = max(0, exp - now - clock_skew_margin)
ttl_seconds = min(max_cache_ttl_seconds, remaining_seconds)
```

- `max_cache_ttl_seconds` is the system limit based on acceptable revocation delay.
- `exp` and `now` both use Unix seconds. Node clocks must be synchronized.
- When `exp` is not returned, there must be a **finite maximum TTL** or no positive caching on sensitive paths.
- Never use expired cached results when the AS fails.
- Policies needing near-real-time revocation may require fresh introspection or active invalidation.

**Cache only token validation results, never cache resource-level ALLOW conclusions.** Ownership, sharing, tenant, and order state can change independently of the token.

### 6.3. Cache key and verification context

A reference cache key:

```text
cacheKey = HMAC(cacheSecret, rawAccessToken)
           + issuerNamespace
           + resourceServerOrIntrospectionCallerContext
```

This is an illustrative model, not a mandatory schema. The purpose is avoiding logging verbatim Bearer token strings in cache keys while **never using API A's introspection result as proof for API B** when metadata/state depends on caller context.

Systems using centralized caches must protect cache data, enforce access controls, set proper TTLs, and avoid exposing token metadata to unauthorized services.

### 6.4. Invalidation on revocation

If the AS emits token/grant revocation events, RSs/gateways can invalidate caches immediately. Handle:

1. Execution across **all replicas** and relevant regions.
2. **Duplicate**, out-of-order, or late events: operations must be idempotent and avoid restoring stale state.
3. Lost events: still maintain finite TTLs and a reconciliation mechanism.
4. Protecting the event channel: never accept invalidation commands or metadata from untrusted sources.
5. Monitoring **latency from when AS commits revocation until RS rejects the token**.

## 7. What happens when the Authorization Server is unavailable?

When the AS times out, encounters DNS/TLS errors, returns HTTP 5xx, or the RS cannot authenticate to the introspection endpoint, **there is no fresh proof to allow the token**.

| Case | Safe behavior |
| --- | --- |
| AS responds `active: false` | Reject token |
| AS responds `active: true` with complete metadata | Proceed to check audience/scope/object permissions |
| AS response missing `active` | Reject, alert on integration contract error |
| AS times out, unexpired cache exists for right context | May use per policy accepting revocation delay |
| AS times out, no cache or cache expired | **Deny access**; return appropriate service error |
| RS authentication to AS fails | **Deny access**, inspect credentials/configuration |
| AS returns `active: true` yet lacks required metadata | Reject or verify from another designed trusted source |
| Cache system fails | Continue introspecting if available, or fail closed |

**Fail closed** means when required conditions cannot be proven, the API **does not treat the request as allowed**. That does not mean every error returns HTTP 401: genuinely bad tokens usually get 401, while temporarily unavailable introspection infrastructure can return 503.

### 7.1. Preventing introspection storms

When attackers send floods of fake tokens, each request can force the RS to call the AS. Measures include:

- Bounding token size, header count/anomalies, and request rate before introspecting.
- Using connection pooling, controlled short timeouts, concurrency limits, and bounded retries with backoff.
- Considering **short-lived** negative caching for `active: false` results, size-bounded to avoid eviction floods from random tokens.
- Using request coalescing/*single-flight* when multiple requests share the same token and cache key.
- Never converting 5xx/timeout errors into negative responses concluding a token was revoked.
- Monitoring latency, cache hit ratio, introspection count, and AS error rates.

## 8. HTTP responses when token validation fails

Per **OAuth 2.0 Bearer Token Usage (RFC 6750)**, Resource Servers use `WWW-Authenticate` to return appropriate challenges and error details.

### 8.1. Missing or invalid token

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

When a request **carries no authentication information at all**, the RS may return 401 with a Bearer challenge without attaching `error="invalid_token"`.

### 8.2. Valid token lacking scope

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
Cache-Control: no-store
```

If a token is valid with sufficient scope yet lacks permission to view a record, the API may return **403** or **404** when hiding resource existence per business policy. Never put sensitive details of unauthorized resources into responses.

### 8.3. Introspection endpoint failure

```http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
```

This is an operational policy example, not a mandatory error format for every implementation. The core rule is **never allow requests** without grounds to verify the token.

**Never leak** raw tokens, introspection client credentials, or AS internal details in responses sent to callers.

## 9. Safe opaque token validation pseudocode

The snippet below shows the general decision path for `GET /orders/{id}`. This is **pseudocode**, not complete HTTP/cryptographic implementation code.

```text
function authorizeGetOrder(request):
    routePolicy = strictRoutePolicy("GET", "/orders/{id}")
    if routePolicy missing:
        return denyByDefault()

    token = parseExactlyOneBearerToken(request.Authorization)
    if token missing or malformed or exceedsSizeLimit:
        return 401

    result = introspectFromTrustedASOrUnexpiredContextCache(
        token,
        expectedIssuer = CONFIGURED_AS,
        callerContext = ORDERS_RESOURCE_SERVER
    )

    if result unavailable:
        return 503   // không cho vào backend
    if result.active is not exactly boolean true:
        return 401

    if not audienceConfirmed(result, "https://api.orders.example"):
        return 401
    if not tokenTimeAndSenderBindingValid(result, request):
        return 401
    if requiredIdentityMetadataMissing(result):
        return 401

    grantedScopes = parseScopeTokensExactly(result.scope)
    if "orders.read" not in grantedScopes:
        return 403 with insufficient_scope

    principal = buildVerifiedPrincipal(result)
    order = findOrderInAuthorizedTenant(request.orderId, principal)
    if order absent:
        return 404

    if not businessPolicy.canRead(principal, order):
        return 403 or 404, per resource policy

    return 200 with only fields permitted for principal
```

In real code:

- `introspectFromTrustedASOrUnexpiredContextCache` requires TLS, client authentication, timeouts, error handling, and proper cache TTLs.
- `audienceConfirmed` must verify per the AS–RS contract, rejecting tokens intended for other services.
- `buildVerifiedPrincipal` takes subject/client from trusted metadata; **never** trust client `X-User-Id` or `X-Tenant-Id` headers.
- If the API uses a gateway to verify tokens, the backend must have a mechanism to trust and verify the authenticated context rather than accepting forged headers.
- Object-level permission checks must apply to **list/search/export/batch** and write operations, not only single-record read endpoints.

## 10. How are JWT access tokens validated differently?

A **JWS-style JWT access token** can be verified offline by an RS thanks to its signature:

```text
base64url(header).base64url(payload).base64url(signature)
```

After verifying the signature with a trusted key, the RS checks **issuer `iss`**, **audience `aud`**, **expiration `exp`**, **`nbf` if present**, token type/profile, scope, and other policies. **Base64URL-decoding** a payload without verifying the signature **is not validation**.

| Aspect | Opaque access token | JWS JWT access token |
| --- | --- | --- |
| Proof of validity | Introspection/state lookup from trusted source | Cryptographic signature and protected claims |
| AS dependency per request | Usually yes if uncached | Usually no, once trusted keys are available |
| Early revocation | Visible on next introspection; caching adds delay | Offline signature/`exp` verification does not automatically learn of revocation |
| Audience and scope | Metadata provided by AS or another trusted source | Claims after signature verification |
| Dangerous implementation bugs | Trusting string, checking only HTTP 200, skipping `active` or audience | Decoding only, skipping verify/issuer/audience/token type |
| Caching | Caches introspection metadata with TTL and context | Usually caches JWKS/trusted keys, still verifies token and claims |
| Resource permissions | **RS must always check** | **RS must always check** |

JWTs are not inherently safer than opaque tokens or vice versa. They differ in how the **RS establishes trust** and **observes current state**. JWTs can still use introspection or denylists to support revocation; opaque tokens can use internal lookups instead of HTTP introspection if the architecture offers equivalent guarantees.

## 11. Common security mistakes

**Mistake 1 — Reading opaque strings directly and trusting claims.** The RS tries Base64-decoding or JSON-parsing the token. Token strings are not a verification source; query the trusted AS/lookup.

**Mistake 2 — Treating introspection HTTP 200 as an active token.** An HTTP 200 response can contain `{"active": false}`. Check the boolean value of `active`.

**Mistake 3 — Checking only `active: true`.** The token may carry another audience, lack scope, or lack permission on the record. Every request must pass all conditions.

**Mistake 4 — Skipping audience when APIs share an AS.** A token meant for the Billing API can be replayed at the Orders API. The RS must verify its own resource identifier.

**Mistake 5 — Trusting expired cache entries.** A revoked token may keep getting accepted longer than policy permits. Cache with finite TTLs and within token expiry.

**Mistake 6 — "Letting through temporarily" when AS fails.** Lacking validation proof is never grounds for ALLOW. Fail closed, limit retries, and monitor outages.

**Mistake 7 — Leaving the introspection endpoint open to any client.** Attackers can probe token existence/status. The AS must authenticate and authorize callers and restrict returned metadata.

**Mistake 8 — Context-blind introspection caching.** Data verified for Resource Server A gets improperly reused at Resource Server B. Caches must bind to issuer and appropriate context, verifying audience per request.

**Mistake 9 — Trusting client identity headers.** `X-Verified-User: admin` forged by an attacker is not proof. Backends must trust an authenticated gateway or validate tokens themselves.

**Mistake 10 — Logging raw tokens verbatim.** Bearer tokens are credentials; anyone reading logs can use them while valid. Mask `Authorization` headers and keep tokens out of URLs, logs, tracing, and exceptions.

## 12. Testing valid and invalid token cases

| Test case | Expected result |
| --- | --- |
| Missing Bearer token | 401 with Bearer challenge |
| Malformed or oversized token | Rejected without overloading AS |
| Random opaque string nonexistent at AS | Introspection `active: false`, RS rejects |
| AS returns HTTP 200 + `active: false` | RS rejects |
| AS returns HTTP 200 missing `active` | RS denies access |
| AS returns `active: "true"` (string, wrong type) | RS rejects |
| AS returns `active: true`, wrong audience | RS rejects |
| AS returns `active: true`, missing required scope | RS rejects operation |
| Expired token | RS rejects, never uses cache to extend past `exp` |
| Revoked token while old cache is unexpired | Measure acceptance window per TTL/SLA, test invalidation |
| Active token with right aud/scope, subject lacks record permission | RS rejects 403/404 per policy |
| Active token meeting all conditions | RS allows only authorized fields |
| AS timeout, no valid cache | RS denies access; handles service error |
| AS timeout, unexpired cache in right context | Uses per cache policy if permitted |
| RS uses invalid introspection credentials | Denies access; fires configuration alert |
| Flood of bogus tokens arrives together | Rate limit/bulkhead, does not crash AS |
| Direct request to backend bypassing gateway | Blocked or backend enforces trusted auth itself |
| Tenant A token accessing Tenant B record | RS rejects |
| Same token calling multiple APIs with different audiences | Only APIs with valid audience accept per policy |
| JWT valid signature yet wrong `aud` / expired | RS rejects when JWT is supported |

Beyond pass/fail, measure **p95/p99 introspection latency**, cache hit ratio, rejection rate by audience/scope, AS errors, service-dependency failure rate, and **revocation enforcement latency across all RSs**.

## 13. Implementation checklist in Resource Servers

1. **Identify exact trusted AS and audience**: introspection endpoint, RS authentication method, Resource Server ID, and valid scopes.
2. **Constrain incoming requests**: HTTPS, single valid Bearer header, token size, rate limits, and explicit route policies.
3. **Never parse opaque tokens for claims**: consume only metadata from authoritative sources.
4. **Check `active` as a boolean**: never substitute HTTP status or truthiness.
5. **Verify audience/scope and required metadata**: never default to allow when data is missing.
6. **Enforce lifetime, revocation, and sender constraints** if required by token/profile.
7. **Authorize at the object level**: subject/client, tenant, ACLs, roles, sharing, and current business policies.
8. **Design bounded caching**: TTL per `exp` and revocation SLA, namespaced by context, multi-replica invalidation when needed.
9. **Fail closed on AS errors**: timeouts, bounded retries, circuit breakers, policy-compliant cache fallback.
10. **Return clear HTTP errors**: 401 bad token, 403 insufficient scope, 404 object hiding per policy, 503 when verification dependency fails.
11. **Protect audits/logging**: never store raw tokens, credentials, or sensitive responses outside authorized places.
12. **Test the entire path**: from request through gateway/RS to data, plus revocation, cross-tenant, outage, and stale-cache scenarios.

**Conclusion:** An opaque access token **is never considered valid based on string appearance**. The Resource Server must obtain **trusted introspection or lookup results**, verify `active` status, audience, lifetime, scope, and applicable bindings, and then evaluate permissions on the **specific resource**. Caching and fault tolerance are safe only when lack of proof never turns into granted access.

### Reference standards

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** access tokens, scopes, roles of Authorization Server and Resource Server.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer token usage, `invalid_token` and `insufficient_scope` error codes.
- **RFC 7662 — OAuth 2.0 Token Introspection:** introspection request/response and the `active` field.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking tokens before expiration.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** binding tokens to target APIs/resources.
- **RFC 7519 — JSON Web Token (JWT):** JWT format and claims.
- **RFC 8725 — JSON Web Token Best Current Practices:** requirements for secure JWT verification.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** token profile and JWT validation.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** current security recommendations for OAuth 2.0.
