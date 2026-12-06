# API Gateway

When a system has multiple APIs, an **API gateway** is a common entry point that helps route traffic, control access, and enforce consistent security policies. With OAuth 2.0, the gateway is typically where **Bearer access tokens** are received, tokens are verified before forwarding requests to backend services, and invalid access is rejected early.

In the **opaque access token** security module, a gateway is especially useful because opaque tokens do not contain claims that the gateway can reliably read from the string. The gateway typically needs **token introspection** (RFC 7662) from the **Authorization Server**, and then checks **scope, audience, expiration, revocation status**, and route rules. However, checks at the gateway **do not replace** fine-grained authorization in the Resource Server, especially permissions on individual records.

This lesson explains the role of the gateway in an OAuth 2.0 system, how requests are processed step by step, how identity context is safely passed to backends, caching strategies, fault tolerance, and the risks of centralizing token verification in one layer.

## 1. What Role Does an API Gateway Play in OAuth 2.0?

OAuth 2.0 defines four primary roles: **Resource Owner**, **Client**, **Authorization Server (AS)**, and **Resource Server (RS)**. An API gateway **is not a fifth OAuth 2.0 role**; it is an architectural component that can sit in front of one or more Resource Servers.

| Component | Primary Responsibility | Example |
| --- | --- | --- |
| Resource Owner | Subject authorized to grant access to resources | A user allowing an application to view orders |
| Client | Application that obtains and sends access tokens | A reporting application |
| Authorization Server | Issues tokens, manages state/authorization, and provides introspection when supported | `https://auth.example` |
| API gateway | Receives requests, routes, applies token checks and edge policies | `https://api.example` |
| Resource Server / backend | Provides protected APIs, checks business and resource permissions | Orders Service, Billing Service |

The gateway can take on part of the **Resource Server's token verification** responsibility or act as a *policy enforcement point* (PEP) in front of RSes. The exact division of responsibility is determined by architecture. A downstream service must still ensure that requests it receives come from a trusted source and carry sufficient authorization grounds.

### 1.1. Two Complementary Control Layers

- **Gateway:** Is there a valid token, which API/route was the token issued for, are basic scopes sufficient, and does the request exceed rate limits?
- **Backend:** Is this user or client allowed to read **this specific order**, does the tenant match, and does the order's state allow modification/deletion?

For example, a token having the `orders.read` scope does not mean the subject can view **every order**. Even if the gateway lets the request `GET /orders/ord-999` through, the Orders Service must still verify permission to view `ord-999` specifically. This prevents **Broken Object Level Authorization (BOLA)**.

## 2. Position in the Architecture and Trust Boundaries

Reference deployment diagram:

```mermaid
flowchart LR
    C["Client<br/>Bearer access token"] --> G["API Gateway<br/>TLS + token checks + routing"]
    G --> O["Orders Service<br/>Authorization theo đơn hàng"]
    G --> B["Billing Service<br/>Authorization theo hóa đơn"]
    G --> P["Profile Service<br/>Authorization theo hồ sơ"]
    G -. "Introspection mTLS / client auth" .-> A["Authorization Server<br/>Trạng thái token / policy"]
    A -. "Quản lý grant & thu hồi" .-> T[("Token state")]
```

The gateway is the layer receiving requests from a lower-trust zone. Downstream services must be connected via controlled networking and service identities. **Do not allow clients to bypass the gateway and call backends directly** if backends rely entirely on the gateway for authentication.

However, merely “placing backends in an internal network” is **not enough** to trust every request. Environments with multiple services, multiple teams, or internal compromise risk should use **mTLS/service identity**, network policies, and mechanisms to verify context issued by the gateway.

### 2.1. The API Gateway Does Not Issue Tokens Itself

In the standard model, the gateway **receives and verifies** access tokens issued by the AS. Issuing, refreshing, and revoking tokens belong to the AS or authorized delegation components.

Some architectures perform **token exchange** or issue internal tokens at the edge. That is a separate workflow requiring clear definitions of issuer, audience, scope, and trust relationships. Do not assume that the gateway can mint access tokens merely because it just successfully introspected an opaque token.

## 3. Request Processing Flow with Opaque Access Tokens

Suppose the system has two APIs:

- **Orders API:** `https://api.example/orders/**`; requires audience `https://api.orders.example` and scope `orders.read` for read commands.
- **Billing API:** `https://api.example/billing/**`; requires audience `https://api.billing.example` and scope `billing.read` for read commands.

This is an example of **logical audience** attached to the target backend. The public gateway URL is not necessarily the exact `aud` value the token must carry. The AS and RS must agree on the exact audience in the integration contract.

### 3.1. Processing Sequence

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as API Gateway
    participant AS as Authorization Server
    participant O as Orders Service
    C->>G: GET /orders/ord-123 + Bearer opaque token
    G->>G: Chọn route và yêu cầu bảo mật
    G->>G: Trích token và tra cache còn hạn
    opt Cache miss
        G->>AS: POST /introspect + xác thực gateway
        AS-->>G: active, aud, scope, sub, exp...
    end
    G->>G: active + audience + scope + thời hạn
    alt Token không hợp lệ hoặc sai route
        G-->>C: 401 / 403 phù hợp
    else Đủ điều kiện ở gateway
        G->>O: Gửi request + ngữ cảnh đã xác minh
        O->>O: Kiểm tra quyền đọc đơn ord-123
        alt Được quyền
            O-->>G: Dữ liệu đơn hàng
            G-->>C: 200 OK
        else Không có quyền tài nguyên
            O-->>G: 403 Forbidden hoặc 404 theo chính sách
            G-->>C: Chuyển tiếp lỗi phù hợp
        end
    end
```

Recommended order:

1. **Receive request over HTTPS**, apply size limits, timeouts, and preliminary traffic controls. Anomalous requests can be blocked before calling introspection.
2. **Match a trusted route** from gateway configuration. The route determines whether the endpoint is public or protected, plus required audience and scopes.
3. **Read the Bearer token** from the `Authorization` header in a supported manner. Do not accept tokens from query strings without a compelling reason and special safeguards.
4. **Verify the token**: introspect via the configured AS or use a valid, context-matching cache entry.
5. **Check the result**: `active === true`, audience matches target backend/route, scope is sufficient, lifetime and other constraints are satisfied.
6. **Establish trusted identity context**: identify subject, client, and tenant if required by contract; never take those values from client-supplied headers.
7. **Forward to the backend** over a trusted channel, applying policies for passing tokens or metadata.
8. **The backend checks permissions on the specific resource**, returning data or an error. The gateway tracks metrics, request IDs, and protects sensitive responses.

A public route such as `GET /health/public` may not require a Bearer token; this must be **explicitly declared**. Do not default to “new routes are public” or bypass verification when route configuration does not match.

## 4. Introspection Between the Gateway and Authorization Server

Example opaque token:

```text
opq_AZ7mJv3...opaque-random-value...
```

The gateway must not infer `sub`, `scope`, `aud`, or `exp` on its own from this string. Per RFC 7662, it can send an introspection request:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <gateway-client-credentials>

token=opq_AZ7mJv3...opaque-random-value...&token_type_hint=access_token
```

`token_type_hint` is an **optional hint**; it neither authenticates the token nor determines a trustworthy token type. In practice, the token must be properly form-encoded. Client authentication in this example represents a mechanism the gateway has been authorized to use by the AS; it can be replaced with mTLS, private-key JWT, or another supported method.

Example response:

```json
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

The gateway must not check only the HTTP status of introspection. **An HTTP 200 response with `{"active": false}` still means the token is not accepted.** The `active` field is mandatory in a successful introspection response; other fields depend on the AS and integration contract.

### 4.1. How to Use Each Field

| Field | How the Gateway Should Use It | Mistake to Avoid |
| --- | --- | --- |
| `active` | Allow through only when boolean value is strictly `true` | Treating any HTTP 200 response as valid |
| `aud` | Match against the required audience of the **target route/backend** | Accepting tokens intended for another service |
| `scope` | Split the scope list per AS convention and check required permissions | Matching strings via substring inclusion, e.g., `read` matching `orders.read` |
| `sub` | Identify subject per grant semantics; use for additional policies | Assuming every token has an end user as its subject |
| `client_id` | Identify the client issued the token | Trusting a `client_id` self-supplied by the client via headers |
| `exp` | Ensure it is not used past expiration; bound cache lifetime | Caching longer than the token's lifetime |
| `iss` | If provided by the AS, verify per issuer/trusted-source contract | Using metadata from an untrusted AS |

**Audience and scope are independent:** `orders.read` indicates the type of operation; `aud` identifies the service intended to receive the token. Both must satisfy policy. If the AS does not provide necessary metadata, the gateway must have an equivalent trust binding; if missing, **it must not allow through by default**.

### 4.2. Protecting the Introspection Endpoint

- The gateway **authenticates to the AS** and accesses only configured endpoints. Never take the introspection URL from headers or parameters supplied by the client.
- Use HTTPS/TLS, verify certificates, manage credentials securely; restrict metadata access permissions per calling API.
- Configure timeouts, connection pools, retry limits, and traffic controls so each malicious request does not trigger excessive introspection calls.
- Do not log raw tokens, `Authorization` headers, credentials, or entire introspection responses containing sensitive data.
- Do not share introspection results from one gateway/Resource Server with another party if the AS contract defines metadata per caller or audience.

## 5. Routes, Scopes, and Audiences: Avoiding Access Confusion

Suppose the gateway has the following logical configuration:

| Route | Method | Required Audience | Base Scope |
| --- | --- | --- | --- |
| `/orders/{id}` | GET | `https://api.orders.example` | `orders.read` |
| `/orders/{id}` | DELETE | `https://api.orders.example` | `orders.delete` |
| `/billing/invoices/{id}` | GET | `https://api.billing.example` | `billing.read` |
| `/profile/me` | GET | `https://api.profile.example` | `profile.read` |

A token with `aud = https://api.orders.example` and `scope = orders.read` can only satisfy the basic check for **GET Orders API**. It is insufficient for `DELETE /orders/{id}` and is not intended for Billing API.

**Do not check scopes via substring matching.** For example, scope `orders.read.private` does not necessarily grant `orders.read`; scopes must be split into independent tokens per convention and matched exactly.

Paths and methods must be **normalized/interpreted consistently between the gateway and backend**. If the gateway interprets `/orders/../billing` differently from the backend, an attacker can find a bypass around route policies. URL decoding, encoded slashes, case sensitivity, and path rewriting must be controlled across layers.

### 5.1. Object-Level Authorization Remains with the Backend

The gateway may know **the token is valid and has `orders.read`**, yet usually does not know whether `user-42` is permitted to view `ord-123`. The backend has business data to verify against:

```text
allowReadOrder =
    tokenValidatedByTrustedEnforcementPoint
    AND audienceAllowedForOrders
    AND scopeIncludesExactly("orders.read")
    AND subjectHasAccessTo(request.orderId, request.tenant)
    AND currentBusinessPolicyAllowsRead
```

If the backend trusts the gateway completely, it must have a way to **verify proof that the gateway checked the token**, preserve request/tenant bindings, and block direct requests from other sources. When business permissions change rapidly, the backend should read current permission state rather than relying solely on stale role claims.

## 6. How to Pass Identity from Gateway to Backend Safely?

After the token is verified, the backend needs enough data to enforce authorization. There are two main models, which can be combined depending on architecture.

### 6.1. Forwarding the Raw Access Token

The gateway forwards `Authorization: Bearer ...`, and the backend validates the token itself or uses a designed internal verification mechanism.

**Pros:** the backend actively verifies the token, reducing reliance on gateway metadata; authorization relies on its own verification results.

**Risks:** the Bearer token appears at additional hops; TLS, logs, tracing, and permissions of each service must be protected. An access token intended for Orders API should not be forwarded to Billing API. If the token uses a sender constraint such as DPoP/mTLS, verifying the proof/binding across hops must be designed carefully rather than assuming forwarding the token suffices.

### 6.2. Passing Verified Context

The gateway can pass metadata such as `subject`, `client_id`, `scope`, and `tenant` in internal headers, or issue a **short-lived signed internal token** via a mechanism trusted by the system.

Example of context **generated by the gateway itself after verification**, not taken directly from client requests:

```http
GET /internal/orders/ord-123 HTTP/1.1
Host: orders.internal
X-Verified-Subject: user-42
X-Verified-Client: reporting-client
X-Verified-Scopes: orders.read
X-Request-Id: req-123
```

This is **illustrative only**; `X-Verified-*` headers do not inherently carry cryptographic authenticity. To be secure:

1. **The gateway strips/overwrites all client-sent identity headers**, including case variants, equivalent names, and headers normalized by other proxies.
2. **The backend trusts metadata only from an authenticated gateway**: mTLS/service identity + network policy, or an internal signed token with appropriate issuer/audience/expiration.
3. **Do not expose backend entry paths bypassing the gateway.** If multiple entry points exist, all must enforce equivalent trusted verification mechanisms.
4. **Pass only minimum information** needed by the backend; handle personal data and sensitive headers per policy.
5. **The backend enforces resource permissions itself.** Having `X-Verified-Subject` does not mean the subject is allowed to read every object.

When using internal tokens, it is necessary to define precisely who issues them, who is trusted, scope/audience, expiration, and how to prevent reuse at other services. “Exchanging” an external token for an internal token typically requires an OAuth token exchange contract or a custom authorization design with equivalent safeguards.

### 6.3. Rules for Multi-Tenant Systems

The gateway must not treat a client-supplied `tenant_id` as authorization grounds. If a route contains a tenant (e.g., `/tenants/{tenantId}/orders`), the requested tenant must be matched against **verified permissions from a trusted source**, and then the backend continues checking permissions on each record.

A client belonging to multiple tenants may need to actively select a tenant; that selection must still be cross-checked against the list of tenants the subject/client is authorized to access.

## 7. Caching Introspection: Trading Performance for State Freshness

If the gateway introspects every request, the AS can become a bottleneck. Caching reduces latency and load, yet allows **revoked** tokens to continue being accepted until the cache expires.

Example:

| Timestamp | Event | Possible Behavior |
| --- | --- | --- |
| 10:00:00 | Gateway introspects, `active: true`; cached for 30 seconds | Request passes token validation layer |
| 10:00:01 | AS revokes token | AS state changes |
| 10:00:10 | Old token is resent | Gateway may use unexpired cache |
| 10:00:30 | Cache TTL expires; gateway introspects again | Receives `active: false` and rejects |

This is a hypothetical example. If revocation is required to take effect within **5 seconds**, using a 30-second cache alone without invalidation **does not meet** that target.

### 7.1. Conditional Cache Configuration

Recommended rules:

- **Cache key:** take a cryptographic hash of the token with issuer/AS namespace, Resource Server, or caller context if needed. Do not store raw tokens as cache keys visible in logs/metrics.
- **TTL limit:** do not exceed remaining time until `exp` when present; use an internal security TTL and a clock-skew buffer.
- **Limit when `exp` is missing:** set a finite maximum TTL per contract or disable caching for sensitive endpoints.
- **Route/audience identity:** reuse results across routes only when context is proven equivalent; **check audience/scope on every request** even when metadata comes from cache.
- **Never cache `active: true` forever:** tokens can be revoked before expiration.
- **Caching negative responses:** if used, must have a short TTL and dedicated rules; do not confuse AS errors/timeouts with `active: false`.
- **Cache invalidation:** if the AS emits revocation events, evict entries across all relevant gateway instances, handling lost events and multi-region synchronization.

A simple TTL formula:

```text
remaining = max(0, exp - now - clockSkewMargin)
ttl = min(configuredMaxTtl, remaining)
```

`exp` and `now` use the same time unit. `clockSkewMargin` is a safety margin. Real systems need clock synchronization and must account for the AS contract when tokens lack `exp`.

### 7.2. Preventing Introspection Storms

A gateway is easily targeted by attackers sending bursts of random Bearer strings to overload the AS:

1. Limit token/header sizes and rate-limit requests from unauthenticated sources.
2. Maintain queues/connection pools and limit **concurrent introspection calls**.
3. Cache valid results with a TTL; for fake tokens, consider cautious negative caching to keep bad traffic from overflowing the cache.
4. Use single-flight/request coalescing for multiple uncached requests carrying the **same token**, if supported by the library.
5. Limit retries with backoff/jitter for transient errors; do not retry infinitely on the hot path.

Optimizations may be applied only within bounds ensuring **unchecked tokens are never treated as valid**.

## 8. Fault Tolerance: What Does the Gateway Do When the Authorization Server Fails?

Introspection places the AS on the API request processing path. If the AS is slow, has DNS/TLS failures, fails gateway authentication, or is overloaded, the gateway must have predefined behavior.

| Situation | Safe Decision |
| --- | --- |
| AS returns `active: false` | Reject token; do not treat this status response as an outage |
| AS returns `active: true` but lacks mandatory metadata | Reject or use an equivalently designed trusted source |
| AS timeout; **unexpired and context-matching** cache exists | May use per policy, accepting the defined revocation lag |
| AS timeout; no valid cache | **Deny access**; return an appropriate service error per policy |
| AS returns HTTP 5xx, gateway auth error, or TLS error | Do not assume token is valid; investigate and alert |
| Newly started gateway, empty cache, and AS unavailable | Protected endpoints must not pass merely due to dependency errors |
| Gateway loses connection to distributed cache | Follow defined fallback rules; if unable to verify, fail closed |
| Revocation event failure | Rely on designed TTL/invalidation reconciliation; do not allow indefinite stale caching |

**Fail closed** means that when mandatory verification evidence is missing, the gateway **does not grant access**. This does not require every verification failure to return HTTP 401: a **genuinely invalid token** typically receives 401, whereas **temporarily unavailable verification infrastructure** may receive 503 to express a service error while still blocking the request.

### 8.1. Ensuring One Protection Layer Does Not Become a Single Point of Failure

Measures that can be used:

- Multiple gateway instances, autoscaling, and controlled health checks.
- Multiple AS/introspection instances, connection pooling, circuit breakers.
- Distributed or local caches with appropriate TTLs and invalidation.
- Rate limiting before introspection; isolating access permissions for sensitive backends.
- Metrics for introspection p95/p99, cache hit ratio, rejected requests, AS errors, and revocation lag.
- Testing dependency failures before deployment.

Never enable a “**temporarily skip auth**” mode when the AS fails. If a maintenance or emergency access path exists, it must be a separate mechanism with clear identity, permissions, limits, and auditing.

## 9. How Does the Gateway Change If Access Tokens Are JWTs?

A gateway can also verify **digitally signed JWT access tokens (JWS)** at the edge. The difference lies in how the token is verified:

| Aspect | Opaque token | JWT access token (JWS) |
| --- | --- | --- |
| Verification method | Introspection/lookup from AS | Verify signature with trusted keys, check claims |
| Frequent network calls | Yes if uncached | Typically no, once keys/JWKS are cached |
| Early revocation status | Detected when introspection updates | Not automatically detected from signature/`exp` alone |
| Permission metadata | Received from AS | Read claims **after verifying** |
| Typical pitfalls | Trusting stale `active`, ignoring audience | Decoding without verifying, trusting wrong issuer/algorithm/key |
| Gateway loses AS connectivity | Relies on cache/fail-closed policy | Can continue verifying using still-trusted keys |

With JWTs, the gateway must restrict **issuer, audience, algorithms, token type, and JWKS URL**, and check `exp`, `nbf` if present, and requirements of the accepted profile. The `kid` header is a hint for selecting a key from the trusted set, not grounds to automatically fetch keys from an arbitrary URL inside the token. **A validly signed JWT sent with the wrong audience must still be rejected**.

If the gateway verifies JWTs offline only, a token revoked at the AS can still pass until `exp`. Stopping it early requires a denylist, JWT introspection, session/grant state sync, or another mechanism.

Whether JWT or opaque, the backend must still check fine-grained permissions. Do not let the gateway accept an **ID token** as an access token simply because it is a JWT with a valid signature.

## 10. Sender-Constrained Tokens Through the Gateway

With **Bearer tokens**, anyone holding the token string can use it while it remains valid. Some systems use **sender-constrained access tokens** such as OAuth mTLS or **DPoP** to bind the token to the presenter's key/certificate.

When the gateway terminates TLS or verifies DPoP, note:

- **mTLS-bound access tokens:** the gateway verifies the client certificate and matches the binding against the token. If the backend needs to confirm the sender constraint, there must be a tamper-proof mechanism to convey that proof.
- **DPoP-bound access tokens:** the gateway verifies the DPoP proof, target method/URI, timestamp, nonce if required, and linkage to the key in the token, per RFC 9449. Pay particular attention when the gateway **rewrites path, host, or scheme**, because the URI in the proof must match the HTTP request the proof protects.
- Do not blindly treat sender-constrained tokens as plain Bearer tokens when forwarding to backends. If changing trust models, binding must be designed per hop and tested against replay.

This is an advanced set of requirements. A gateway supporting only standard Bearer tokens **cannot claim support for DPoP/mTLS-bound tokens** without verifying presenter proof.

## 11. Example Gateway Policy Configuration and Pseudocode

The example below illustrates a **configuration contract**, not the syntax of a specific gateway product:

```yaml
security:
  token_mode: opaque
  introspection:
    url: "https://auth.example/oauth2/introspect"
    authentication: "mtls-or-confidential-client"
    timeout_ms: 500
    positive_cache_ttl_seconds: 15
    fail_policy: "deny"
  routes:
    - path: "/orders/{id}"
      method: "GET"
      audience: "https://api.orders.example"
      required_scopes: ["orders.read"]
      backend: "orders-service"
    - path: "/orders/{id}"
      method: "DELETE"
      audience: "https://api.orders.example"
      required_scopes: ["orders.delete"]
      backend: "orders-service"
    - path: "/billing/invoices/{id}"
      method: "GET"
      audience: "https://api.billing.example"
      required_scopes: ["billing.read"]
      backend: "billing-service"
```

Numbers such as `500 ms` or `15 seconds` are **example values**. Production must select values based on actual latency, AS capacity, and revocation reflection targets.

Request-processing pseudocode:

```text
function gatewayHandle(request):
    route = matchTrustedRoute(request.method, request.path)
    if route == NONE:
        return 404

    enforceUnauthenticatedRateLimitAndRequestLimits(request)

    if route.isPublic:
        return forwardWithPublicRoutePolicy(request, route)

    token = parseOneBearerTokenFromAuthorizationHeader(request)
    if token missing or malformed:
        return 401 with WWW-Authenticate: Bearer

    result = introspectOrGetUnexpiredCache(token, route.validationContext)
    if result is unavailable:
        return 503    // không cho request đi qua

    if result.active is not exactly true:
        return 401 with WWW-Authenticate: Bearer error="invalid_token"

    if !confirmedAudience(result, route.audience):
        return 401

    if !containsAllScopesExactly(result.scope, route.required_scopes):
        return 403 with Bearer insufficient_scope when appropriate

    if mandatoryContextMissing(result):
        return 401

    removeAllUntrustedIdentityHeaders(request)
    context = makeVerifiedContext(result, route)
    return forwardSecurelyToBackend(request, route.backend, context)
```

In an actual implementation, handle introspection HTTP errors, clock-skew bounds, distinguish invalid tokens from infrastructure failures, and check each method/path per policy. **The gateway must never construct a context treated as verified when introspection returns an error or the AS is unreachable.**

### 11.1. What the Backend Must Continue Checking

```text
function getOrder(request, verifiedContext):
    assert request originates from authenticated gateway
    assert verifiedContext is authentic and bound to this request
    assert verifiedContext audience and scope are acceptable here

    order = ordersRepository.findById(request.orderId)
    if order missing:
        return 404

    if !policy.canRead(
        verifiedContext.subject,
        verifiedContext.clientId,
        verifiedContext.tenant,
        order
    ):
        return 403 or 404 according to resource exposure policy

    return 200 with permitted order fields
```

The function above is a logical description. Depending on architecture, the backend may **re-verify the access token** instead of trusting gateway metadata, but there must be a clear contract so checks are not omitted on both sides.

## 12. Important Test Cases

| Case | Correct Result |
| --- | --- |
| Protected request missing `Authorization` header | Reject 401 |
| Nonexistent opaque token, introspection `active: false` | Reject 401 |
| Introspection HTTP 200 but missing `active` | Reject |
| Introspection HTTP 500 or timeout, no unexpired cache | Block access; return appropriate service error |
| Token revoked while positive cache has not expired | Behavior matches defined TTL/SLA; measure revocation lag |
| Token has right scope but `aud` of Billing API sent to Orders API | Reject |
| Token has right audience but scope is only `orders.read`, DELETE request | Reject 403 if token is authenticated |
| Valid token but user cannot view `ord-123` | Backend rejects |
| Client adds `X-Verified-Subject: admin` itself | Gateway must strip/overwrite; backend does not trust it |
| Client calls `orders.internal` directly and spoofs gateway metadata | Blocked by network/service identity or backend verification |
| Unmatched route, URL path with encoded slash or abnormal rewrite | No policy bypass |
| Token expired while introspection cache has not reached configured TTL | Do not accept token past `exp` |
| Gateway in one region receives revocation event, another region has not | Detected via testing; does not exceed revocation SLA |
| Burst of fake tokens sent to gateway | Rate limits/bulkheads protect introspection |
| JWT with valid signature but wrong issuer/audience/typ | Reject |
| DPoP/mTLS sender-constrained token lacking valid proof/binding | Reject per applicable profile |

Beyond pass/fail, test p95/p99 latency on cache hits/misses, request error rates when the AS goes down, introspection count per token, error distribution across multiple gateway instances, and revocation effective time across all related Resource Servers.

## 13. Common Architectural Mistakes

**Mistake 1: Gateway only checks that a token exists.** If it passes whenever a Bearer header is present, attackers can fabricate arbitrary strings. For opaque tokens, verify state via a trusted source; for JWTs, verify signature and claims.

**Mistake 2: Using one audience for all APIs.** A token issued for Orders API can be misused on Billing API. Contracted audiences are needed per Resource Server or purposefully protected resource group.

**Mistake 3: Backend trusts headers sent by any caller.** A request with `X-User-Id: admin` can be forged. Identity headers must be trusted only when emitted by an authenticated gateway and the backend has no unprotected bypass path.

**Mistake 4: Treating scopes as permissions on every record.** Scopes restrict operation types; the backend must still check tenant, object, and business rules.

**Mistake 5: Allowing requests through when introspection fails.** “Fail open” makes the API appear available but destroys the access control boundary. Instead, enforce fail-closed policies, unexpired cache rules, and clear service error responses.

**Mistake 6: Caching `active: true` for too long.** Revoked tokens remain usable. TTLs must be bounded by `exp`, revocation SLAs, and invalidation mechanisms if needed.

**Mistake 7: Treating the gateway as the sole layer of protection.** Backends with direct network paths or endpoints outside the gateway will skip verification. Protect network/service identity and define verification responsibilities at every entry point.

**Mistake 8: Inconsistent URL handling.** The gateway enforces policy on a different path than the backend receives after rewriting, leading to bypasses. Test canonicalization and routing right in integration tests.

**Mistake 9: Logging tokens.** Bearer tokens in logs/tracing are reusable credentials. Log request IDs, error classes, and policy-compliant issuer/subject identifiers without storing raw tokens.

## 14. Decisions to Align On When Designing a Gateway

For real-world deployment, the gateway, Authorization Server, and Resource Server teams must align on:

1. **Which routes require tokens**; which routes are public; how unmatched routes deny by default.
2. **Which token types are accepted**: opaque, which profile of JWT access tokens, whether sender constraints apply.
3. **Verification source**: introspection endpoint, gateway authentication method, trust store/JWKS if JWT.
4. **Audience per Resource Server** and scope per action; do not infer from arbitrary URL prefixes.
5. **Mandatory metadata**: subject/client/tenant, how it is passed to backends, how backends authenticate the source and enforce permissions.
6. **Caching and revocation**: TTL, token expiry, cache keys, multi-instance invalidation, revocation time targets.
7. **When the AS becomes unavailable**: timeouts, retries/bulkheads, unexpired cache fallback, HTTP errors returned to clients, fail closed.
8. **Testing and observability**: metrics, auditing, redacted tracing, gateway bypass tests, and resource-permission tests.

An API gateway is an advantageous place to **enforce consistent token policies and reduce duplicated load across services**, especially when Resource Servers use **opaque access tokens** and require introspection. Secure design requires the gateway to verify tokens properly, cache within bounds, handle failures without inadvertently opening access, and pass trustworthy context. **The Resource Server remains responsible for permissions on specific resources.**

### Related Standards

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** OAuth 2.0 roles and access token issuance.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** sending Bearer tokens, `invalid_token` and `insufficient_scope` errors.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active` status, metadata, and protecting the introspection endpoint.
- **RFC 7009 — OAuth 2.0 Token Revocation:** requesting token revocation and its relation to checked state.
- **RFC 7519 — JSON Web Token (JWT):** format and common claims.
- **RFC 8725 — JSON Web Token Best Current Practices:** verifying JWTs using trusted keys/algorithms and sources.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** specifying intended resources to support audience restriction.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** verifying JWT access tokens per profile.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** binding tokens to the sender's key.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth 2.0 security principles.
