# Problems Opaque Tokens Solve

**Chapter:** Opaque Token Overview  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

In OAuth 2.0, an **access token** is proof allowing an application to call a protected resource within the granted scope. However, when an API receives a token, it must answer harder questions than checking whether a string has the right format: is the token still valid, whom does it belong to, which API was it issued for, what is it allowed to do, and has it been revoked?

**Opaque access tokens** solve this problem by having the **Authorization Server** hold the information and decisions about the token, while the **Resource Server** looks up the token's state through a trusted mechanism, commonly **OAuth 2.0 Token Introspection**. This lesson places that mechanism in the broader security design picture: comparing with JWT, controlling `scope` and `audience`, handling expiration and revocation, and weighing caching and fault tolerance.

## 1. The Root Problem: APIs Need to Check *Current Validity*

Suppose an employee has logged into an order management application. The application has an access token to call the `orders-api` API. Later, the employee's account is locked due to leaving the job, yet the previously issued token has not expired.

The API must decide whether to allow the next request. Knowing only that the token **was once validly issued** is not enough: the current policy may have changed.

A Resource Server needs at least four groups of information:

1. **Validity:** Does the token exist, is it still within its lifetime, and has it not been invalidated?
2. **Intended recipient:** Is the token meant for `orders-api` or was it issued to call another service?
3. **Sufficient permissions:** Does the token have the `orders:read` scope to read orders, or only permissions on another API?
4. **Permission on the specific resource:** Is the user actually allowed to view *this order* under current business rules?

Opaque tokens give the Resource Server a trusted query point to resolve the first three questions, and provide the identity/context needed for the API to proceed with checking the fourth question. **Introspection does not replace business-layer authorization checks.**

### What Does Opaque Mean?

`Opaque` means **the recipient of the token string cannot infer meaningful claims from the string itself**. A typical opaque access token is an unpredictable random value acting as a **reference code** to a record or authorization state managed by the Authorization Server.

Illustrative example:

```text
Access token: 0aqF7nKpM4xW2rV9...
```

This is not a JSON that can be decoded to extract `sub`, `scope`, or `exp`. The Resource Server needs to ask an authoritative system to confirm the meaning and status of the string. The backend storage could be a database, a distributed store, or another implementation; **opaque does not mandate a specific storage architecture**.

OAuth 2.0 also does not require every access token to be opaque. An access token can be a JWT or another format. In this lesson, "opaque token" refers to a **reference access token**, which does not self-contain information for the Resource Server to verify completely independently.

## 2. Problems Opaque Tokens Help Solve

### 2.1. Revocation and State Changes After Issuance

With self-contained tokens like JWT, the Resource Server usually checks the signature and built-in claims. If a JWT has not expired and there is no additional state-checking mechanism, the API may continue accepting the token even when the user has been locked out.

With an opaque token, the Authorization Server can mark the token as no longer `active` or delete the validity record. The next introspection returns `active: false` and the API denies access.

This is useful for forced logout, token exposure incidents, revoking partner access, locking accounts, or terminating sessions. However, **near-instant revocation capability only holds when the Resource Server checks sufficiently fresh state**. If the API caches introspection results, it may continue trusting stale results until the cache expires or is invalidated.

Additionally, changing a role in the database does not automatically strip a token of its permissions. The Authorization Server must be designed to evaluate the new policy, update the state, or revoke affected tokens.

### 2.2. Keeping Token Information on the Issuing System Side

Common signed JWTs contain a header and payload **represented in Base64URL**, so the payload is usually **readable** by the token holder, even though it cannot be validly modified without the signing key. Secret data should not be placed in the payload just because a JWT is signed.

An opaque token carries no directly readable claims in the string handed to the client. The Authorization Server only discloses necessary information to an authenticated Resource Server via introspection. As a result, the system gains greater control over which services can learn the identity, permission scope, and token attributes.

However, **opaque is not end-to-end encryption** and does not protect a stolen bearer token. Anyone holding the bearer token can still use it while the token remains valid unless additional sender-constraining mechanisms like mTLS or DPoP are applied.

### 2.3. Centralizing Verification Policy Across Multiple APIs

In a system with `orders-api`, `payments-api`, and `reports-api`, each API does not need to understand how the Authorization Server internally creates, stores, or revokes opaque tokens. The APIs use a unified introspection contract to receive status and metadata.

This reduces the risk of individual APIs interpreting tokens differently, while helping govern authorization by `audience` and `scope`. In return, the API's authentication layer depends on the correctness and availability of the token lookup system.

### 2.4. Reducing the Lifetime of Stale Decisions

An authorization decision at the time of token issuance can become outdated. Introspection gives the Authorization Server an opportunity to evaluate the current situation before the Resource Server allows a request.

This capability is particularly useful for sensitive permissions or accounts whose status changes frequently. Even so, how "current" it is depends on how the Authorization Server computes the `active` field, how policies are updated, and how the Resource Server caches responses.

## 3. How Does Introspection Operate?

Main components:

| Component | Responsibility |
|---|---|
| **Client** | Requests an access token via an appropriate OAuth 2.0 flow, then sends the token when calling the API. |
| **Authorization Server (AS)** | Issues tokens; manages lifetime, status, scopes, and authorization info; provides the introspection endpoint. |
| **Resource Server (RS)** | Protects resources; verifies tokens and applies permission checks before processing requests. |
| **Introspection endpoint** | Receives tokens from authorized callers and returns status along with appropriate metadata. |

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server (orders-api)
    C->>AS: Xin cấp access token theo OAuth 2.0
    AS-->>C: Opaque access token
    C->>RS: GET /orders + Authorization: Bearer token
    RS->>AS: POST /introspect + xác thực RS
    AS-->>RS: active, scope, aud, exp, sub...
    alt Token còn hiệu lực, đúng audience, đủ quyền
        RS->>RS: Kiểm tra quyền trên đơn hàng
        RS-->>C: 200 OK nếu được phép
    else Token không hợp lệ hoặc không đủ quyền
        RS-->>C: 401 hoặc 403
    end
```

### Example Exchange According to RFC 7662

The client calls the API with the token:

```http
GET /orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer 0aqF7nKpM4xW2rV9
```

The Resource Server sends the token to the introspection endpoint **over HTTPS** and **authenticates itself** according to the Authorization Server's configuration:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=0aqF7nKpM4xW2rV9&token_type_hint=access_token
```

The endpoint address, authentication method, and access policy are configured between the AS and RS; `token_type_hint` is only a **hint**, and does not determine whether the token is valid. The values in the example are completely fictitious.

When the token is active, the AS may respond:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "web-shop",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000
}
```

`exp` represents the expiration time as seconds since the Unix epoch. Fields other than `active` depend on the AS and the agreed contract; do not assume every response contains all of `sub`, `aud`, or `scope`.

When the token is expired, revoked, or not recognized by the AS as active, the response may be:

```json
{
  "active": false
}
```

**Without `active: true`, access must not be granted.** Information about inactive tokens should generally be minimal to avoid leaking account or token status to unauthorized parties.

Distinguish between **an `active: false` result for a token** and **HTTP errors returned by the introspection endpoint** (for example, RS authentication failure, timeout, or AS outage). An introspection call failure does not allow inferring whether a token is valid; the RS must treat it as a verification error and apply a fail-closed policy.

### What Else Must the Resource Server Verify?

Introspection does not mean the API is allowed to accept every token with `active: true`. The policy of *the API itself* must be applied:

1. **Status:** accept only `active === true`; handle `exp` and `nbf` if provided, including controlled clock skew tolerance.
2. **Audience:** accept only tokens issued for `orders-api` per the contract with the AS; tokens for `payments-api` must not be used across services. If policy requires `aud` and the response lacks this field, reject.
3. **Scope:** check `orders:read` for read operations, `orders:write` for modification operations, according to the endpoint's rules. Scope is the boundary of granted authorization, not automatic proof that the user has permission on every record.
4. **Business context:** after authentication, check whether the user belongs to the organization owning the order, whether the order is locked, whether the account is suspended, etc.
5. **Source information:** only trust results from the configured introspection endpoint, over an appropriately protected connection; do not trust claims sent along by the client.

Typically, **401 Unauthorized** is for missing or unacceptable credentials; **403 Forbidden** is for a valid token lacking sufficient permissions. With bearer tokens, the API should use `WWW-Authenticate` according to the relevant rules in RFC 6750, avoiding unnecessary disclosure of internal details.

## 4. Opaque Tokens and JWTs Solve the Problem in Two Different Ways

| Criterion | Opaque access token (reference) | Self-contained JWT access token |
|---|---|---|
| String content | Does not let the recipient read meaningful claims. | Signed JWT payload is usually readable; trust comes from signature verification. |
| Source of truth for the token | AS or authorized state store, usually via introspection. | Signed claims in the JWT, after the RS verifies the signature and constraints. |
| Per-request check | Usually requires lookup; safe caching can be used. | Usually checked locally via signature, `iss`, `aud`, `exp`, etc. |
| Revocation before expiration | AS can make token `inactive`; effect at RS depends on lookup freshness. | Cannot inherently detect revocation via signature alone; early revocation requires extra state checks or short TTL. |
| Information exposed to token holder | Cannot read claims directly from the token string. | Signed JWT payload can be read; signing does not mean encryption. |
| Operational cost | Adds load, latency, and dependency on introspection channel availability. | Reduces AS calls per request; requires key/JWKS management, claim verification, and proper key rotation handling. |
| Design risks | Fail-open, caching too long, AS becoming a bottleneck, token exposure. | Using wrong algorithm/key, skipping audience, accepting revoked tokens, token exposure. |

**Neither type is automatically "more secure" in all circumstances.** JWTs can still be introspected or combined with revocation mechanisms; opaque tokens can also be verified via an internal state store instead of a remote HTTP endpoint. The key difference is *where authoritative state is stored* and *how the RS obtains verification information*.

For example: a system needing local API verification with very high traffic and infrequently changing permissions may suit short-lived JWTs. A system needing fast revocation and centralized permission control may suit opaque tokens and introspection. Both still need to check audience, scope, and business permissions.

## 5. Trading Off for Revocation Capability: Caching, Latency, and Availability

Networked introspection allows evaluating fresh state, but calling the AS on **every** request can increase latency and create a dependency point. Caching is a common choice, while simultaneously creating a window during which cached decisions can become stale.

### Cache Rules to Decide Clearly

- Only cache results returned by a trusted AS and validly processed. Cache by a **secure token identifier**, such as a hash/HMAC key, avoiding placing raw tokens in logs, metrics, or places where they could leak.
- For `active: true` results, TTL must not exceed the token's remaining lifetime: `TTL = min(policy_TTL, exp - current_time)`, if `exp` is present. When `exp` is missing, use a short TTL policy consistent with the AS contract.
- Negative caching (`active: false`) should be short or disabled depending on the system; avoid letting stale results override new states.
- For sensitive permissions requiring near-instant revocation, consider introspecting every request, a very short TTL, or cache invalidation event mechanisms. Each approach has its own costs and reliability requirements.
- Distinguish **valid token** from **business decision**: caching introspection does not mean caching order-viewing permissions forever.

Example: The RS caches `active: true` for 30 seconds. Right after writing the cache, the AS revokes the token. Without a cache-clearing signal, the RS may continue accepting that result for almost another 30 seconds. Therefore, the phrase "immediate revocation" must come with commitments on maximum stale time, cache architecture, and state synchronization.

### What to Do When the AS Does Not Respond?

Suppose introspection times out. **Do not interpret a timeout as `active: true`.** The standard policy for protected resources is **fail closed**: do not grant access without proof that the token is currently valid.

The system can return **503 Service Unavailable** for temporary dependency check failures, or an error code appropriate to the protocol and implementation; do not mistakenly report that the client definitely sent an invalid token. Configuring short timeouts, concurrency limits, bounded retries, and circuit breakers helps prevent AS outages from cascading. Do not retry indefinitely as that can overload the AS further.

Some systems choose to allow using **cached `active` results that are still within TTL and before token expiration** when the AS temporarily loses connectivity. This is a risk decision that must be approved per resource type; do not extend TTL indefinitely or use expired cache just to "keep the service running".

### Pseudocode for Checking at the Resource Server

```text
introspection = read_valid_cache(token)

if introspection is absent:
    introspection = call_trusted_introspection_endpoint(token)
    if request_failed:
        return 503  # Không cấp quyền khi không xác minh được
    if response_invalid_or_untrusted(introspection):
        return 503
    cache_with_bounded_ttl(token, introspection)

if introspection.active is not true:
    return 401
if token_expired_or_not_yet_valid(introspection):
    return 401
if not audience_matches("orders-api", introspection.aud):
    return 401
if not has_scope("orders:read", introspection.scope):
    return 403
if not business_policy_allows(introspection.sub, requested_order):
    return 403

return 200
```

The code above illustrates **decision order**, not a complete authentication library. Real implementations need to standardize handling of missing fields, clocks, network errors, cache keys, error classification, and the relationship between user identity and data objects.

## 6. Safeguards That Remain Mandatory

1. **Generate unpredictable tokens.** Reference access tokens must have sufficient entropy from a cryptographic random source; do not use sequential numbers or predictable data.
2. **Protect bearer tokens.** Use HTTPS from client to RS and from RS to AS; do not put tokens in URLs, logs, traces, analytics, or error messages. Restrict access to the token store and consider storing digests instead of raw tokens.
3. **Protect introspection.** The AS must authenticate and authorize introspection callers; responses should only contain necessary metadata. Do not expose this endpoint as a public token lookup service.
4. **Enforce least privilege.** Issue the smallest necessary `scope` and `audience`, set appropriate lifetimes, and distinguish read/write permissions and resource context.
5. **Design revocation as a workflow.** Revoking tokens, locking accounts, terminating sessions, or changing policies must have a clear impact on AS state; track propagation time to each RS.
6. **Monitor the right data.** Track introspection duration, error/timeout rates, cache hits, and aggregated validation outcomes; do not log or display real access tokens.

Opaque tokens reduce the need to place claims directly in the token, but **do not prevent reuse of an exposed bearer token**. For threat models requiring replay protection, consider sender-constrained tokens such as mTLS or DPoP alongside authentication and authorization mechanisms.

## 7. Applying to a Design Decision

An order management system has three requirements: departing employees must lose access quickly; `orders-api` must not accept tokens intended for `payments-api`; users may only view orders belonging to their department.

A design could be implemented as follows:

1. The AS issues opaque access tokens with `aud = orders-api`, `scope = orders:read`, and an appropriately short lifetime.
2. When `orders-api` receives a request, it validates the token via introspection (or cached results not past TTL), then checks `active`, `aud`, `scope`, and expiration.
3. The API further checks the relationship between `sub` and the department owning the order. A token with sufficient scope but lacking permission on the specific order is still rejected.
4. When an employee leaves the organization, the admin system disables the account and revokes related tokens. The AS returns `active: false`; RSs whose caches expire or that receive invalidation events stop accepting the token.
5. The operations team defines a **maximum revocation delay threshold** and monitors introspection endpoint load. If requirements do not permit cache-induced delay, the API needs an appropriate online checking policy and fails closed when verification is impossible.

The core point is that **authorization state can change after a token has been issued**. Opaque tokens provide a way to reference that state; final security effectiveness also depends on how the AS enforces policies and how the RS handles the results.

## 8. Key Takeaways

- An opaque access token is a **reference value that does not self-present claims**, not a token guaranteed safe just because it is hard to read.
- OAuth 2.0 Token Introspection (RFC 7662) helps the RS ask the AS whether a token is still `active` and receive permitted metadata.
- **`active: true` is a necessary condition, not sufficient.** The RS must check `audience`, `scope`, expiration, and resource-level permissions.
- Revocation at the AS takes effect at the RS when the RS has sufficiently fresh information; **caching and network failures determine revocation latency**.
- JWTs favor local verification when designed as self-contained tokens; opaque tokens favor server-held state lookups. The choice must stem from requirements around revocation, latency, load, distribution, and business risk.

### Standard Documents for Further Reading

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
