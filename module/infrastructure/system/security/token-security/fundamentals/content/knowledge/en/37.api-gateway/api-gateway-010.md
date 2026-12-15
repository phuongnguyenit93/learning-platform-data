# Gateway Caching and Token Lifetime

An API Gateway typically sits between thousands of clients and multiple resource servers. Every request may require validating an access token, looking up a JWT signing key, querying the Authorization Server (AS) about an opaque token, or checking access permissions. **Caching** reduces latency and load on identity infrastructure; **token lifetime** bounds how long an authorization credential may be used. If coordinated poorly, the gateway can keep accepting expired, revoked, or wrong-API tokens.

The **Gateway caching and token lifetime** lesson belongs to the **API gateway** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Its scope covers trust models and the secure token lifecycle, distinguishing JWTs/opaque tokens, access/refresh tokens, claims, scopes, audiences, storage, revocation, and replay defenses in OAuth 2.0/OIDC. This lesson focuses on **what can be cached, for how long, and when re-verification is mandatory**.

After this lesson, you will be able to:

- Distinguish **JWKS** caching, **introspection** result caching, **OAuth2 authorized client** caching, **authorization decision** caching, and **HTTP response** caching.
- Calculate cache TTLs that never exceed token lifetime or the acceptable revocation-delay budget.
- Explain the differences among token expiration, token revocation, permission changes, and signing key rotation.
- Design safe caches across multi-instance gateways, AS outages, and key rotations.
- Test for mis-authorized access, replay, tenant isolation, and cache-based data leaks.

## 1. Two Independent Time Axes: Token Lifetime and Cache Lifetime

**Token lifetime** is the validity window of a token per AS and resource server rules. For a JWT access token, `exp` usually indicates expiration time; `nbf` may specify when the token becomes valid. For an opaque access token, resource servers typically learn status and expiry via **introspection**, when the AS supplies those fields.

**Cache lifetime** is how long the gateway may reuse fetched data or computed results—such as public keys, introspection responses, an authorized client holding an access token, or authorization policy data.

For example, at 10:00, an access token expires at 10:05:

```text
10:00              10:03             10:05
  |------------------|-----------------|
  | Token valid per exp (unless revoked early)
  |
  +-- Introspection result cached 60 seconds --> 10:01
  +-- JWKS key set cached 10 minutes ----------------> 10:10
```

That the JWKS remains cached until 10:10 **does not mean** the access token may be used until 10:10. Signing keys verify integrity and origin; **access token expiration must be verified independently on every request** or via a verification cache with a strict expiry bound.

Conversely, if a token has `exp` at 10:05 yet the AS revokes it at 10:02, an offline-checked JWT can still be accepted until 10:05 unless revocation checks exist. With introspection caching, the post-revocation acceptance window depends on cache freshness.

### Common Time Markers

| Marker or Field | Meaning | Mistake to Avoid |
|---|---|---|
| `iat` | Time the token was issued (if present) | Using `iat` instead of `exp` to decide remaining validity |
| `nbf` | Token must not be used before this time (if present) | Caching a "not yet valid" result and treating it as valid without rechecking |
| `exp` | Token expiration; represented as a NumericDate in JWTs | Letting an active/valid cache entry outlive `exp` |
| `jti` | Token identifier aiding lookup when revocation tracking is designed | Assuming presence of `jti` means revocation was checked |
| `Cache-Control` or JWKS TTL | Duration to retain metadata/public keys | Inferring access token validity from JWKS cache TTL |
| Introspection cache TTL | Duration to reuse token status results | Caching `active=true` indefinitely after the AS revoked the token |
| Refresh token lifetime | Window/conditions for requesting new tokens | Relaying refresh tokens to resource servers |
| Session lifetime | Client session validity with BFF/gateway | Treating a valid session cookie as an unexpired access token |

**A single request can simultaneously involve an unexpired `exp` token, an ended BFF session, and a JWKS cache holding an old key.** You must explicitly define which component determines validity at each trust boundary.

## 2. What Should and Should Not Be Cached at the Gateway

| Cache Type | Stored Data | Goal | Security Principle |
|---|---|---|---|
| **JWKS / discovery metadata** | Public keys and metadata from trusted issuers | Avoid fetching JWKS on every JWT check | Bind to issuer, refresh within limits; never extend token lifetime |
| **Opaque token introspection** | `active`, `sub`, `aud`, `scope`, `exp` if returned by AS | Reduce calls to AS | Short bounded TTL; honor cache policies and revocation budgets |
| **JWT verification result** | Normalized signature/claim verification result | Reduce verification CPU at high traffic | Expires before token; bound to issuer, audience, and validation config |
| **OAuth2 authorized client** | Access token, metadata, and possibly refresh token at BFF | Maintain sessions and obtain new tokens | Encrypt/protect store; scope by subject and client registration |
| **Policy/permissions** | Roles, scope mappings, ACL/feature policies | Reduce policy lookups | Version/invalidation; never confuse scope with record-level permission |
| **HTTP response** | Response body/status/headers returned to clients | Offload backends | Prevent user/tenant cross-leakage; do not cache sensitive data by default |

Not all data follows one caching formula. **A JWKS cache holds public keys**, fundamentally different from caching tokens or authentication results tied to personal identity. A cache with the wrong key or TTL can introduce security vulnerabilities even when JWT signature algorithms are sound.

### 2.1. JWKS Cache: Caching Keys, Not Permissions

A signed JWT typically carries a header:

```json
{
  "alg": "RS256",
  "kid": "key-2026-01",
  "typ": "at+jwt"
}
```

The gateway identifies a trusted issuer from configuration and token, then picks the corresponding public key from **that issuer's** JWKS. Sequence:

1. Fetch and cache JWKS over HTTPS from a configured URL or trusted issuer metadata.
2. Select the key by `kid` inside **the trusted issuer's key set**; enforce allowed algorithms.
3. Verify signature and `iss`, `aud`, `exp`, `nbf`, token type, scopes, etc.
4. Decide whether the request passes the gateway per route policy; the backend still verifies resource permissions.

The gateway **must never** fetch arbitrary URLs from `jku`, `x5u`, or `kid` values supplied by the token for uncontrolled key retrieval. Keys and issuers must remain pinned to trusted configuration to prevent **JWT key confusion** and SSRF/arbitrary URL fetches.

**JWKS TTL** may exceed a single access token's lifetime because their caching purposes are completely distinct. Yet too long a TTL can prevent the gateway from picking up new keys or keep compromised keys around too long. Implement refresh, cache invalidation, and unknown-key handling:

- During normal **AS key rotation**, the AS should publish the new key before signing with it, while retaining the old key long enough for still-valid older tokens per policy.
- Upon seeing an unknown `kid`, the gateway may refresh JWKS with rate limiting; never trigger unbounded outbound fetches for every unknown `kid`, as that invites DoS attacks.
- During **emergency key revocation due to compromise**, maintain an urgent workflow to refresh/evict the key faster than the regular TTL. Never allow "infinite stale keys" here.
- When trusted keys needed for verification cannot be obtained, reject unverified requests and log the incident; never bypass checks merely because the JWKS service is failing.

Some systems allow using **already-trusted JWKS within a strictly defined stale-grace limit** during transient JWKS endpoint outages. This must be a time-bounded, risk-assessed policy—never a "skip verification" mode.

### 2.2. Introspection Cache: Storing Mutable State

With an **opaque access token**, the gateway generally cannot verify signatures or decode claims locally. It calls the AS's introspection endpoint:

```http
POST /oauth2/introspect HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>
```

Illustrative response body (abbreviated):

```json
{
  "active": true,
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456000,
  "client_id": "frontend"
}
```

This response is trustworthy only when the gateway calls the right AS over a secure channel, authenticates the endpoint, authenticates itself as required by the AS, and validates the response per profile. `active=true` **does not replace** audience, scope, expiry, or tenant policies. The AS is not obligated to return every desired claim: if a required decision field is missing, deny or handle it per the designed auth contract rather than inventing client-favorable defaults.

Caching `active=true` means the gateway relies on a past state snapshot for a period. If the AS revokes the token right after cache fill, the gateway will not notice until the cache entry expires. Therefore, **introspection TTL is part of the revocation latency commitment** and must be approved by security and business owners.

Cache only if AS/policy permits. If the response includes `Cache-Control: no-store`, do not store it in cache. If the AS caps freshness via directives or API contracts, TTL must honor those limits. Never guess `exp` from cache duration.

**Caching negative results (`active=false`):** usually unnecessary, or cached only very briefly when permitted to absorb token-spam scans. Guard against memory exhaustion from millions of random token strings by bounding cache size and cardinality. Never treat a timeout/`5xx` error as an `active=true` result.

### 2.3. Caching JWT Verification Results: A Conditional Optimization

If JWT signature verification CPU becomes a bottleneck, you may cache **verification results** after signature, issuer, audience, and time checks pass. Still, confirm which computation caching actually saves.

Unsafe example:

```text
key = hash(token)
value = "ALLOW"
ttl = 1 hour
```

The token might expire in 3 minutes, route policy might change, or the user might lose privileges in 10 minutes. A generic `ALLOW` fails to say **which route, audience, or permissions** the token is valid for.

If you do cache, store structured verification context (issuer, token fingerprint, validation profile/version, audience, absolute expiry timestamp), cap TTL at or before `exp`, and **re-verify** current route/scope/ownership on every request. Invalidate affected entries whenever issuers, keys, validators, or policies change.

In many systems, offline JWT verification with a JWKS cache is already fast enough. Start by measuring latency/CPU; avoid adding complex `ALLOW` caches until proven necessary.

### 2.4. OAuth2 Authorized Client: A Session Token Store

In Spring Cloud Gateway/BFF setups logging in via OAuth 2.0/OIDC, an `OAuth2AuthorizedClient` may hold access and refresh tokens issued by the AS for a user/client registration. The gateway reads the access token from this store to call downstream—e.g., via `TokenRelay`.

This is not an opaque-token `active=true` cache. Its core job is storing **usable credentials** and managing their lifecycle:

- Partition by **principal/user** and **client registration**; never serve user A's token for user B.
- Protect tokens at rest (encryption/secret storage, access restrictions); exclude from logs and debug dumps.
- Never relay **refresh tokens** to resource servers; use refresh tokens solely in AS refresh flows.
- When an access token expires, the authorized-client manager must be configured to refresh properly or return a re-login state; never assume every `TokenRelay` version refreshes automatically.
- On logout, session revocation, or permission changes, explicitly delete/invalidate authorized client records and account for already-issued access tokens.
- Across multiple gateway instances, use a consistent session/token store; node-local in-memory records disappear on restarts or fail across nodes.

## 3. Designing Safe Cache TTLs

### 3.1. TTL Bounding Formula

Suppose the gateway receives a valid introspection result at `now`. The bounds are:

- `ttl_config`: maximum TTL configured locally for introspection results.
- `ttl_as`: maximum freshness permitted by the AS (if provided); `no-store` means **do not cache**.
- `ttl_revocation`: maximum staleness window the business accepts after revocation.
- `exp - now - safety_margin`: remaining time until token expiration, minus a small safety margin for clock skew and processing latency.

A conservative TTL policy can be computed as:

\[
TTL_{\text{cache}} =
\max\left(0,\min\left(
TTL_{\text{config}},
TTL_{\text{AS}},
TTL_{\text{revocation}},
exp-now-\delta
\right)\right)
\]

where `δ` is the safety margin. If `exp` is absent, **do not treat validity as infinite**: apply a very short TTL approved by AS/resource server policy, or do not cache. If AS directives forbid caching, skip the formula and do not store the entry.

For systems with strict revocation-delay budgets, also factor in revocation event propagation delay, node synchronization, refresh lag, and clock measurement; `TTL_revocation` must be small enough that **total end-to-end lag** stays within requirements.

**Calculation example** at 14:06:00:

| Parameter | Value |
|---|---:|
| Access token `exp` | 14:10:00 |
| Remaining time before `exp` | 240 seconds |
| `ttl_config` | 60 seconds |
| `ttl_as` | 45 seconds |
| `ttl_revocation` | 30 seconds |
| `safety_margin` | 5 seconds |

Thus `TTL_cache = min(60, 45, 30, 240 - 5) = 30 seconds`. This cache entry expires at **14:06:30**, even though the token's `exp` runs until 14:10.

If the same token is introspected again at 14:09:58 with 2 seconds left before `exp` and a 5-second margin, the computed TTL is **0**. The gateway can still verify the remaining requests individually per policy, but must not create an `active=true` cache entry extending past `exp`.

### 3.2. Absolute TTL, Never Extending on Cache Hits

For token validation results, bind an **absolute expiration timestamp** to each entry:

```text
createdAt = 14:06:00
expiresAt = 14:06:30

cache hit at 14:06:25 -> expiresAt stays 14:06:30
cache hit at 14:06:29 -> expiresAt stays 14:06:30
after 14:06:30        -> must re-fetch or reject per policy
```

Never use **sliding expiration** that extends the entry by another 30 seconds on every cache hit, because heavy traffic could keep `active=true` alive forever via continuous hits. Only a **valid re-verification** may write a fresh entry, with TTL recalculated against `exp` and current rules.

Note on clock skew: JWT validation often permits a small `clock skew/leeway` to absorb boundary jitter on `nbf`/`exp`. Leeway is a validator setting, **not** license to arbitrarily stretch cache TTLs. Use synchronized trusted clocks and cap `expiresAt` so caches never exceed approved time bounds.

### 3.3. Cache Keys and Trust Partitioning

A cache key containing only `sub=user-42` is dangerous: the same user can hold multiple tokens with different scopes, audiences, tenants, clients, or revocation states. Validation/introspection caches must isolate **the exact token** and verification scope.

Concept of a sufficiently strict cache key:

```text
cache_key =
    trusted_issuer_id
    + token_fingerprint
    + validation_profile_version
    + audience_context_if_result_depends_on_audience
```

For high-sensitivity tokens, use **HMAC-SHA-256 with an internal secret** to derive the fingerprint; never let raw tokens appear as keys in logs, dashboards, metrics, or error messages. The HMAC secret itself must be managed as a secret. When policies change, invalidate by version or flush relevant caches.

**Authorization decisions cannot be cached solely by token** when they depend on HTTP method, route, tenant, resource ID, order state, newly updated roles, or live policies. You may cache verified claims, while record-ownership checks should continue at the backend using fresh required data.

### 3.4. Distributed Caches and Expiration Timestamps

In multi-gateway deployments:

- All nodes must share consistent issuer, policy, and audience configurations.
- Node-local caches are fast yet give each node its own staleness window; distributed caches cut duplicate introspection calls yet add network/cache dependencies.
- TTLs must use **absolute deadlines**; when replicating/pushing entries, never reset TTLs to full duration.
- A restarting instance must never reload stale cache snapshots from disk/backup that have expired or belong to an older validator version.
- Cache outages must **fail closed** when authentication lacks trusted confirmation.
- Enforce size caps, controlled eviction, and request coalescing/single-flight for concurrent requests sharing a token to prevent AS overload.

**Single-flight** ensures 100 simultaneous requests needing introspection for one token trigger only one AS call at a time. It optimizes load without relaxing token verification or TTL bounds.

## 4. Token Lifetimes in OAuth 2.0/OIDC

There is no single "standard token lifetime" fitting every system. Exact lifetimes are determined by the AS and security policy based on client, user, sensitivity, and grant type.

### 4.1. Access Tokens

An access token is a credential permitting access to a **resource server** within defined scopes. It can be a JWT (typically carrying `exp`, `iss`, `aud`, `scope`) or an opaque token (whose permissions and validity are resolved by the resource server via the AS).

Choose lifetimes based on risk:

- **Shorter** limits the usage window of a stolen token, yet increases refresh frequency and sensitivity to AS outages.
- **Longer** reduces refresh overhead, yet prolongs exposure if an access token leaks or lacks active revocation.
- Narrow scopes and audiences limit what can be abused, yet **do not** replace expiration/revocation.
- For highly sensitive APIs, use opaque/introspection or short-lived JWTs paired with revocation status checks.

When relaying tokens downstream, **the gateway must never modify `exp`**, add scopes, or rewrite audiences in a JWT for convenience. If the token was not issued for the backend, obtain a valid one via an appropriate OAuth flow—such as token exchange when supported by the AS.

### 4.2. Refresh Tokens

A refresh token is used to ask the AS for new access tokens; it is **not** an access token for `orders-api`. Refresh tokens may carry absolute lifetimes, idle timeouts, rotation rules, client bindings, and separate revocation policies.

With a gateway/BFF managing an OAuth2 authorized client:

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser/Client
    participant G as API Gateway/BFF
    participant A as Authorization Server
    participant R as Resource Server
    B->>G: Request + session cookie
    Note over G: Access token T has expired
    G->>A: Refresh grant if permitted and refresh token available
    A-->>G: Access token T2 (and possibly new refresh token)
    Note over G: Update authorized client securely
    G->>R: Request + Bearer T2
    Note over R: Verify T2, scope, and data permissions
    R-->>G: Response
    G-->>B: Response
```

The gateway must handle **refresh token rotation** accurately per the AS response; when the AS issues a new refresh token, the old one may become invalid. In multi-instance deployments, update atomically so two concurrent refreshes do not reuse the old refresh token. When refresh fails, never fall back to reusing an expired access token from an old cache.

### 4.3. ID Tokens and Login Sessions

An **OpenID Connect** ID token supplies authentication proof to the client handling login; never send an ID token instead of an access token to a resource server. An ID token's `exp` and an access token's lifetime can differ.

A BFF **session cookie** also has its own lifetime. An active session does not guarantee the stored access token is still valid; the BFF must fetch a fresh valid token or send the user through re-authentication. Conversely, user logout does not automatically invalidate issued JWT access tokens if resource servers only verify offline and the tokens have not reached `exp`.

### 4.4. Token Exchange and New Tokens for Downstream

When the gateway is permitted to exchange tokens via **OAuth 2.0 Token Exchange (RFC 8693)**, the AS can issue a new token with audience/scope tailored to the backend. The new token may have a **different** `exp` than the inbound token.

If caching exchanged tokens, the key must include all context on which the result depends: subject/actor, client, requested audience/resource, scope, policy/tenant, and required constraints. Never serve user A's T2 to user B or for a different audience. An exchanged-token cache entry must expire before T2's `exp` and respect AS delegation conditions. If the source token is revoked, the design must define the effect on already-exchanged tokens.

## 5. Token Revocation: What Makes Caching Dangerous?

**Expiration** occurs on a fixed schedule. **Revocation** is a premature state change—for example, user logout, account lock, client app deauthorization, or operators detecting token compromise.

### 5.1. Offline-Verified Signed JWTs

Suppose an access token has `exp=15:00`, leaks at 14:30, and is revoked by the AS at 14:35. A resource server checking only signature and `exp` will **not automatically know** about the revocation. It may continue accepting the token until 15:00, depending on leeway and other constraints.

Ways to shrink the post-revocation acceptance window:

1. Use short-lived access tokens and secure refresh flows.
2. Maintain a denylist/revocation registry keyed by `jti` or fingerprint, with TTL until token expiration.
3. Query session/authorization status from the AS or a trusted state store when rapid revocation is required.
4. Push revocation events to gateways and backends, updating versioned cache/token state with recovery for missed events.
5. Switch to opaque tokens/introspection for APIs requiring fresher revocation state.

Each option entails different latency, cost, and failure modes. Never claim "JWTs are revoked instantaneously" without an actual state-updating mechanism.

### 5.2. Opaque Tokens with Introspection Caching

Suppose an opaque token introspects as `active=true` at 10:00 and is cached for 90 seconds. The AS revokes it at 10:00:01; the gateway may still accept the token until nearly 10:01:30 unless it receives and processes an invalidation signal. If business rules mandate revocation within **30 seconds**, a 90-second TTL violates the requirement.

Therefore, specify a **revocation SLO**: "After a revocation event is confirmed by the AS, all gateways/resource servers stop accepting the token within at most X seconds," provided the system can actually measure and enforce that SLA. Account for event propagation, caching, clock skew, outages, and direct backend paths.

| Scenario | Mechanism | Revocation Delay Window |
|---|---|---|
| Offline JWT, no status check | Signature and expiry only | Up to `exp` |
| Opaque token introspected per request | Queries AS on every incoming request | Typically close to current AS state; depends on AS consistency |
| Opaque token with 30s introspection cache | Caches `active=true` with absolute TTL | Up to 30 seconds plus propagation/sync overhead |
| JWT + distributed denylist | Checks token ID per request | Depends on update latency and denylist availability |
| Short-lived JWT + refresh rotation | Caps access token lifespan | Up to access token expiry unless supplemented by revocation |

When connectivity to the AS or revocation state cache fails, define an explicit policy for protected endpoints. **Fail closed** means never allowing unverified requests by default; depending on architecture, trusted data **within its valid TTL** may be used, yet expired entries must never be extended merely because an external system is down.

### 5.3. Key Rotation Is Not Normal Token Revocation

Routine JWT key rotation can keep old keys around long enough to verify valid older tokens. By contrast, when a private signing key is compromised, removing the old key from JWKS or policy must be treated as a security incident. An overly stale JWKS cache lets the gateway keep validating tokens signed with the compromised key.

The gateway must distinguish:

- **Refreshing JWKS on a new `kid`**: rate-limited refresh strictly from the trusted issuer endpoint.
- **AS publishing a new key set**: refresh cache per directives and key lifecycle.
- **Emergency key revocation**: forced invalidation capability; assess impact on older tokens.
- **Persistent unknown `kid`**: reject requests and protect against JWKS fetch flooding; never fall back to arbitrary keys.

## 6. Authorization and HTTP Response Caching: Two Different Kinds of "ALLOW"

### 6.1. Scope Does Not Equal Resource Permission

Suppose the gateway verified an access token with `scope=orders:read`. The user requests:

```http
GET /orders/123 HTTP/1.1
Authorization: Bearer <access-token>
```

The gateway can let the request pass because the token satisfies the route. Yet `orders-api` must check whether order 123 belongs to the authorized subject and tenant. **Never cache a generic `ALLOW` per user/token and apply it to every `orderId`.**

If caching a resource-specific authorization decision, the key must include at minimum principal, tenant, action, resource, policy version, and permission-relevant attributes; TTL/invalidation must react when owners/roles change. For frequently changing data, querying directly at the backend may be more accurate.

### 6.2. HTTP Response Caching and Personal Data

Caching token validation results is not caching **HTTP responses**. A reverse proxy or CDN might cache the response of `GET /orders/123`. If the cache key includes only the path without isolating user/tenant, user B could receive user A's order body despite B holding a valid access token.

Safe default rule for sensitive data:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json
```

`no-store` instructs compliant caches not to store the response. `private` restricts only shared caches and does not forbid private browser caches; thus `private` cannot always replace `no-store` for sensitive data.

If you intentionally cache authorized HTTP responses, design an explicit policy for cache keys (principal/tenant/authorization variation), revalidation, resource state, permission changes, and sensitive data. Apply HTTP caching headers like `Vary` and `Cache-Control` deliberately. Never rely on a URI or client-sent `userId` parameter to distinguish identity.

## 7. Reference Workflow at the Gateway

The pseudocode below sketches an opaque-token verifier with caching; it is **not production code**. Real JWT/OAuth libraries and caches must be configured and tested separately:

```text
authorizeRequest(req):
    route = selectRouteAndPolicy(req.method, normalizedPath(req.path))
    token = parseSingleBearerHeader(req.headers)
    if token is missing or malformed:
        return 401

    if route.tokenType == "jwt":
        jwks = trustedJwksCache.get(route.expectedIssuer)
        if jwks cannot be trusted:
            return 401
        claims = verifySignatureIssuerAudienceTypeAndTime(
            token, jwks, route.allowedAlgorithms,
            route.expectedIssuer, route.expectedAudience, now()
        )
    else:
        key = hmacFingerprint(token, route.expectedIssuer,
                              route.validationProfileVersion)
        entry = introspectionCache.lookup(key)
        if entry exists AND entry.expiresAt > now():
            claims = entry.claims
        else:
            response = trustedAs.introspect(token)
            if response unavailable:
                return 401  // unverified, fail closed
            if response.active != true:
                return 401

            claims = validateIntrospectionResponse(response, route)
            ttl = calculateBoundedTtl(
                now(), claims.exp, response.cachePolicy,
                route.maxCacheTtl, route.revocationBudget,
                route.safetyMargin
            )
            if ttl > 0 and cachingAllowed(response):
                introspectionCache.putWithAbsoluteDeadline(
                    key, claims, now() + ttl
                )

    // Executed on EVERY request, including cache hits:
    if claims invalid or expired or notYetValid:
        return 401
    if route.expectedAudience not in claims.audience:
        return 401
    if not hasRequiredScopes(claims.scopes, route.requiredScopes):
        return 403

    removeClientSuppliedIdentityHeaders(req)
    return forwardToAllowlistedBackend(req, token)

ordersApi(req):
    user = verifyAccessTokenOrTrustedGatewayContext(req)
    requirePermission(user, "orders:read")
    requireOrderBelongsToAuthorizedSubjectAndTenant(req.orderId, user)
    return getOrder(req.orderId)
```

The core principle is that **a cache hit replaces only fetching verified metadata**, never audience/scope verification or resource authorization. For mTLS/DPoP-bound tokens, verify **the proof on the current request** rather than reusing a valid proof check from a previous request.

### Policy-Driven Cache Configuration Example

**Illustrative** YAML configuration, not the default schema of Spring Cloud Gateway, Kong, Envoy, or any specific product:

```yaml
security:
  trustedIssuer: https://id.example.com
  expectedAudience: orders-api

  jwksCache:
    maxTtlSeconds: 600
    refreshOnUnknownKeyId: true
    minSecondsBetweenForcedRefreshes: 30
    allowArbitraryJkuOrX5u: false

  introspectionCache:
    enabled: true
    maxTtlSeconds: 60
    revocationFreshnessBudgetSeconds: 30
    expirySafetyMarginSeconds: 5
    cacheNegativeResults: false
    respectAuthorizationServerCachePolicy: true
    useAbsoluteExpiration: true

  routes:
    - method: GET
      path: /orders/**
      upstream: orders-api
      requiredAudience: orders-api
      requiredScopes: [orders:read]
    - method: POST
      path: /orders
      upstream: orders-api
      requiredAudience: orders-api
      requiredScopes: [orders:write]
```

Every parameter must match your chosen framework's capabilities; never copy examples directly as product configs. Gateway components must accurately handle path normalization, route precedence, HTTP methods, and protected/public endpoints. On HTTP clients, configure redirect handling so bearer tokens are never sent to unknown hosts.

## 8. Common Implementation Mistakes

| Scenario | Consequence | Fix |
|---|---|---|
| Caching `active=true` for 1 hour when token has 5 minutes left | Expired token accepted if cache is trusted blindly | Never let TTL exceed `exp`; check time on every request |
| Introspection cache TTL exceeds revocation budget | Revoked tokens keep working | Shorten TTL, add invalidation, or use real-time introspection |
| Sliding TTL resets on cache hits | Entry never expires under steady traffic | Use absolute deadline from the successful verification |
| Cache key uses `sub` alone | Mixes up scopes, tokens, or tenants | Include token fingerprint and validation context |
| Caching a single `ALLOW` decision across all routes | Read access turns into implied write access | Verify method, route, audience, and scope per request |
| Gateway uses `aud=profile-api` token to call `orders-api` | Token used at wrong resource server | Enforce audience checks or token exchange |
| Gateway caches JWT validation without tracking policy changes | Stale permissions remain honored | Version/invalidate caches and verify resource permissions |
| Gateway caches JWKS without refreshing on key rotation | 401s on valid newly signed tokens | Rate-limited refresh from trusted issuer |
| Gateway loads `jku` keys from arbitrary token URLs | Forced to trust attacker keys or SSRF | Pin JWKS source and allowed algorithms |
| Allowing requests on introspection timeout | Fail open, bypassing authentication | Fail closed; monitor outages and honor only still-valid data per policy |
| Introspection cache ignores issuer | Token confusion across trust domains | Key by issuer/profile/token fingerprint |
| HTTP response cache serves user A's response to user B | Leaked orders/tenant data | `no-store` by default for sensitive data; control cache keys |
| BFF puts refresh token in logs or unprotected memory | Refresh token theft | Secure token store, rotate, delete on session end |
| Gateway relays DPoP-bound token without checking proof | Sender constraint defeated | Verify proofs per profile/hop or exchange for valid token |
| Replicating cache entry from older node resets TTL | Stale state persists longer than policy | Preserve absolute expiration during replication or migration |

## 9. Scenario-Based Cache and Lifetime Testing

Before moving the gateway to production, test both positive and negative paths with test tokens:

1. **Expiration while entry is cached:** token `exp` in 15 seconds, default cache 60 seconds; must reject after `exp`, even under continuous cache hits.
2. **Revocation immediately after cache fill:** AS returns `active=true`, then revokes 1 second later. Measure lag from revocation until **all gateway nodes** reject, and verify against the revocation budget.
3. **Different tokens for the same subject:** two tokens sharing `sub` with distinct scopes, audiences, or tenants. Cache must never mix permissions.
4. **Mid-flight policy change:** downgrade `orders:write` to `orders:read` in the configured authority source; the new decision must take effect within SLA.
5. **JWKS key addition/revocation:** verify tokens signed with new `kid`, older keys, and emergency-removed keys; ensure no arbitrary URL fetches occur.
6. **AS timeout/500:** requests without trusted verification are blocked; whether still-valid cache entries apply follows explicit policy, never "stale forever."
7. **Clock skew:** test `exp`, `nbf`, and bounded clock skew; caches must never regenerate TTL past `exp`.
8. **Concurrent refresh:** simultaneous requests when BFF access token expires; prevent multiple uses of old refresh tokens from breaking rotation.
9. **Multi-node and restarts:** load balance across multiple gateways and restart nodes; session/authorized client state and cache deadlines remain intact.
10. **Response caching:** user A views order 123, user B requests the same URL; B must never receive A's body or private metadata.
11. **Proof-of-possession:** with DPoP/mTLS, expired proofs or proofs for another request are rejected even while token metadata cache remains valid.
12. **Replay and tracing:** confirm tokens never appear in request URLs, logs, traces, metric labels, error pages, or incident reports.

Monitoring metrics should include cache hit/miss rates by *cache type* (never by token value), introspection latency, JWT verification errors, AS timeouts, 401/403 distributions, forced JWKS refresh counts, near-expiry tokens, and revocation detection lag. Avoid using token fingerprints as high-cardinality metric labels or linkable personal identifiers in observability systems.

## 10. Time-Based Reasoning Exercise

At **09:00:00 on 2026-11-24 (UTC+07)**, an API Gateway introspects opaque access token T and receives:

```json
{
  "active": true,
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1795485900
}
```

The `exp` value (Unix timestamp in seconds) corresponds to **09:05:00 the same day**, leaving exactly 300 seconds. The gateway configures a max introspection TTL of 120 seconds, the AS allows caching for up to 60 seconds, revocation must take effect within 30 seconds, and the safety margin is 5 seconds. The token is revoked at **09:00:10**. There is no push invalidation.

**Question 1:** How long at most may the first `active=true` result be cached? Why?

**Answer:** `min(120, 60, 30, 300-5) = 30 seconds`, so the entry expires at **09:00:30**. The TTL is bounded by the revocation budget, not by token expiration. Assuming the AS updates revocation state promptly and all components follow policy, requests after cache expiry re-introspect and receive `active=false`.

**Question 2:** If the gateway used a 30-second sliding expiration and saw a cache hit every 5 seconds, what would happen?

**Answer:** The `active=true` result could be extended indefinitely even though the token was revoked. That is a design flaw because a cache hit is not a fresh verification.

**Question 3:** If the gateway still caches JWKS for 10 minutes, may it accept T until 09:10?

**Answer:** No. T is an **opaque token**, so JWKS provides no introspection state for T; and even for a JWT, caching signing keys never replaces `exp` and revocation checks. Keep three data types distinct: public keys, token status, and resource permissions.

## 11. Design Checklist

- **Define exactly which caches exist:** JWKS, introspection, verified claims, authorized client, policy, or HTTP response; each needs its own keying and invalidation strategy.
- **Compute TTLs from the tightest bound:** never exceed token expiry, AS cache policy, operational limits, or revocation budget. Use absolute deadlines, never extending on cache hits.
- **Maintain strict trust boundaries:** pin issuers and algorithms, check audience/scope per API, protect backends, never misuse token types, and never trust client-supplied identity headers.
- **Separate refresh tokens from access tokens:** refresh tokens go only to the AS via proper flows, BFFs store them safely, and rotation plus concurrency errors are handled.
- **Handle outages and key rotation:** fail closed when unverified; refresh JWKS from trusted sources with rate limits; have an emergency key-revocation path.
- **Protect cached data:** never place raw tokens in logs or visible keys, encrypt token stores, partition by user/client/tenant, and govern multi-node caches.
- **Never mis-cache permissions or responses:** verify record permissions at backends; avoid caching sensitive responses shared across users.
- **Measure and test revocation windows:** test revoked tokens, boundary `exp` tokens, policy updates, restarts, clock skew, AS timeouts, and sender-constrained tokens.

**Concluding principle:** *caching only lets you reuse a verified fact for a finite time; it never extends token validity or creates new permissions.* A gateway is secure when it can clearly answer **what data is cached**, **who and what conditions the key binds to**, **which deadline caps the TTL**, **when invalidation occurs**, and **what the backend must still verify**.

### Reference Standards

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111)
