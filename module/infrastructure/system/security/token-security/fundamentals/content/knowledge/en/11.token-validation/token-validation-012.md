# Caching Validation Results and Stale Risks

In a system handling thousands of requests per second, **token checks** execute repeatedly. A resource server (RS) must verify JWT signatures and fetch or use JWKS key sets; for opaque access tokens, the RS may need to call the authorization server (AS) for **introspection**. Caching results cuts latency and system load, yet introduces a risk: **a "valid" result computed in the past may no longer hold at the time of the current request**.

For example, an opaque token is introspected at 10:00 and returns `active=true`. At 10:00:10, an administrator revokes the token due to suspected compromise. If the RS keeps `active=true` cached for 5 minutes, it can keep accepting that token until cache expiry, **even though the AS already revoked it**. This is **stale validation**: cached verification data is outdated relative to real-world state.

In the **Token validation** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, this lesson covers deciding **what may be cached**, **bounding cache durations**, **reflecting expiration/revocation/permission changes**, and **never using caches to skip conditions that must be evaluated per request**. It connects to JWTs, opaque tokens, access tokens, refresh tokens, claims, scope, audience, OAuth 2.0/OIDC, and defenses against stolen or replayed tokens.

**Most important principle:** caching is purely a performance optimization. It **must never extend** token lifetimes, audiences, scopes, resource permissions, or the validity of an expired security credential.

## 1. "Validation caching" can refer to four very different caches

Before setting `TTL=300`, know precisely what is being cached:

| Cache type | Cached content | Data source | Prominent stale risk |
| --- | --- | --- | --- |
| **JWKS/key cache** | Public keys, issuer key-selection metadata | Trusted JWKS endpoint/metadata | New keys unseen; removed/compromised keys remain trusted |
| **JWT verification cache** | Signature check results, parser outputs, partially verified claims | RS JWT validator | `valid=true` retained past `exp`/`nbf`, profile changes, or revocation policy shifts |
| **Opaque token introspection cache** | Responses `active`, `scope`, `aud`, `client_id`, `exp`, etc. | AS/introspection endpoint | Token revoked or downgraded, yet stale `active=true` remains accepted |
| **Authorization decision cache** | `allow/deny` verdicts for actions/resources | Policy engine, user/resource data | User loses role, tenant changes owner, or transaction state shifts while stale allow persists |

Avoid lumping all four under one name like `tokenCache` and assuming identical rules. A **public key** can be reused to verify signatures across many tokens, whereas an **authorization decision** may depend on resources, timestamps, and policies changing within seconds.

### 1.1. What about access tokens and refresh tokens?

- **Access tokens** are presented to the RS. RS validation caching directly affects accepting API requests.
- **Refresh tokens** are normally presented to the **AS/token endpoint**, not the RS. Refresh token status, rotation, and reuse detection must be checked on the AS side per policy; never use cached access-token results to decide whether a refresh token remains usable.
- **OIDC ID tokens** target the client/Relying Party (RP). The RP verifies them per OIDC Core. **Never use an ID token as an access token** at an RS simply because the token passed a shared JWT cache.
- **Opaque tokens** can be checked online via introspection, so result freshness depends heavily on TTLs and status guarantees from the AS.

## 2. Defining stale and acceptable bounds

**Stale** describes a cache state that no longer reflects the conditions required at the current moment. Distinguish two forms:

1. **Predictable time-based staleness:** token reached `exp` while cache retains `valid=true`; permission expires at 17:00 while cache retains `allow` past 17:00. These boundaries are known ahead of time and **TTLs must never exceed them**.
2. **Event-driven external staleness:** token is revoked, client disabled, role changed, signing key retired, or risk engine raises risk score. Absent immediate notification to the RS, the cache may honor old rights within a **stale window**.

Suppose:

```text
10:00:00  RS introspects token: active=true, scope=orders:read
10:00:10  AS revokes token
10:00:20  Client calls API using revoked token
10:05:00  Cache TTL finally expires
```

If the RS permits the 10:00:20 call due to a 5-minute cache, **AS revocation does not take immediate effect at this RS**. Whether that window is acceptable must come from **risk policy**, not from a desire to shave off a few milliseconds of latency.

### 2.1. "Instant revocation" requires an operational definition

If an organization promises "revoked tokens are blocked within 5 seconds," it must substantiate **end-to-end latency**, including:

- Time for the AS to persist revocation status.
- Time for invalidation events to reach RS nodes/caches.
- Remaining TTL at each node if events arrive late or drop.
- Cache layers across gateways, libraries, services, introspection proxies, and AS.
- Network failure scenarios and fallback behaviors.

**Instant revocation cannot be promised** merely by shortening JWT `exp` or picking an arbitrary small cache TTL. For offline self-verified JWTs, blocking before `exp` generally requires an extra state mechanism (denylists, online permission checks, event distribution, etc.) or explicitly accepting a documented risk window.

## 3. JWT validation cache: signatures may stay stable, time does not

For JWT access tokens, the RS typically checks:

1. Format and token type/profile.
2. Signature with issuer-approved key/algorithm.
3. `iss`, `aud`, `exp`, `nbf`, mandatory claims, and other constraints.
4. Scope and permissions on specific resources.

In many systems, **verifying JWT signatures at the RS is already fast enough**; caching per-token verification verdicts is not always worth the added complexity and risk. Caching **JWKS** instead of caching whole `allow` decisions is often preferable.

### 3.1. Why caching "JWT valid=true" goes wrong easily

Suppose a JWT has:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "iat": 1893456000,
  "nbf": 1893456000,
  "exp": 1893456060
}
```

This is an **illustrative payload only**, not a signed token. If a validator verifies the token at second 30 and caches `valid=true` for 5 minutes, requests after second 60 will be wrongly accepted unless the RS **re-checks `exp`**.

Similarly:

- **`nbf`:** a token not yet valid at 09:59 becomes valid at 10:00. Caching `invalid` too long triggers false rejections; caching `valid` must not skip effective-time shifts.
- **`iss`/`aud`:** verifying a token's signature does not prove it is valid for **every** resource server. Sharing caches across `orders-api` and `billing-api` without partitioning by audience causes token substitution.
- **Token type:** a valid signature on an OIDC ID token never turns it into an API access token. Caches must preserve profile/type boundaries.
- **Keys/policy:** if an algorithm or signing key is pulled from trust due to an incident, cached verifications must not continue trusting the token unconditionally.

### 3.2. What can be cached?

If caching is needed after benchmarking, you can store **cryptographically verified claims along with verification metadata**, while still evaluating time- and context-dependent conditions on every request:

```text
CachedJwtVerification {
  token_digest,
  verified_issuer,
  verified_audience,
  verified_profile,
  verified_signature_key_id,
  verified_claims,
  signature_checked_at,
  token_expires_at,
  validation_policy_version
}
```

A cache hit **never** translates directly into `authorized=true`. The RS must still confirm:

- The cache entry was produced by the right **validator and issuer** under current policy.
- Audience, token type, and token status fit the current RS.
- `now < exp` and `now >= nbf` within validator clock-skew limits.
- **Non-cacheable checks** like the current request's DPoP proof and resource-level authorization.
- Revocation rules or key-trust changes per risk tier.

For offline JWTs without an additional revocation source, caching verification **never makes tokens easier to revoke**. It only saves CPU cycles, while tokens remain accepted until `exp` under active policy.

## 4. JWKS caching: distinct from caching "token is valid"

When an RS validates asymmetric JWTs, it fetches **JSON Web Key Sets (JWKS)** from configured or trusted-discovery metadata. JWKS are routinely cached to avoid fetching keys on every request.

```mermaid
sequenceDiagram
    participant C as Client
    participant RS as Resource Server
    participant K as AS JWKS endpoint
    C->>RS: JWT access token
    alt Matching key exists in JWKS cache
        RS->>RS: Verify signature + claims
    else Missing kid/key per config
        RS->>K: Controlled JWKS refresh
        K-->>RS: Trusted key set
        RS->>RS: Verify JWT or reject
    end
    RS-->>C: Response per validation + authorization
```

### 4.1. Characteristic risks

| Scenario | Impact if cache is poorly designed | Mitigation |
| --- | --- | --- |
| AS rotates signing key, new `kid` appears | RS lacks new key and rejects valid tokens | Bounded JWKS refresh, old/new key overlap |
| Old key removed due to compromise | RS continues trusting cached old key | Emergency key revocation, invalidation/reconfig, bounded TTL |
| Attacker sends tokens with random `kid` values | RS hammers JWKS endpoint, causing DoS | Throttle refreshes on unknown `kid`, cap misses and request rates |
| Token header carries attacker `jku` or `x5u` | Validator fetches keys from untrusted URLs | Never use URLs in tokens to expand trusted key sources |
| JWKS endpoint network error | RS cannot fetch keys for new tokens | Clear failure policy; never accept unverified tokens |

**`kid` is solely a key-selection hint within an already trusted set**, never an authorization to trust arbitrary keys or confirm an issuer. When multiple issuers are supported, each issuer needs a **dedicated key cache/namespace**, mapping issuer → JWKS → configured algorithms/profiles.

To keep rotation smooth, ASs usually publish new keys **before signing with them** and retain old keys long enough for unexpired tokens; RSs refresh on reasonable TTLs. During key compromise, blocking risky tokens can outweigh compatibility; have an emergency plan rather than waiting out normal TTLs.

### 4.2. Never cache "valid signature" as a permanent promise

A signature verified with a trusted key at 10:00 can become unacceptable **under updated policy** if that key is emergency-revoked at 10:01. An issuer may need to invalidate every token signed by a compromised key. If cached signature verdicts ignore trust-policy updates, the RS continues accepting untrusted tokens.

Hence, cache metadata should record the **key-set/validation-policy version**, and major trust changes must trigger invalidation or re-verification.

## 5. Opaque access tokens: introspection cache is a major risk point

An opaque access token carries no RS-readable claims. The RS typically invokes **token introspection** per RFC 7662:

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <credentials-of-authorized-rs>

token=<opaque-access-token>
```

This is an illustrative request; real endpoints require HTTPS and proper RS authentication, never logging real credentials/tokens in logs or docs. The AS may respond:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "client_id": "shop-web",
  "scope": "orders:read",
  "exp": 1893456900
}
```

If the RS caches this response, subsequent calls avoid querying the AS. That saves latency yet **reduces freshness of active status, scope, client, and token-bound permissions**.

### 5.1. Introspection cache lifetime must be bounded

A safer TTL policy than "cache everything for 5 minutes":

```text
positive_cache_ttl <= min(
    configured_max_introspection_ttl,
    remaining_token_lifetime,
    relevant_policy_or_attribute_freshness_limit,
    time_until_known_policy_boundary
)
```

These bounds reflect **known** limits. For instance, if a token has 40 seconds left, positive TTL must not be 60 seconds. If an entitlement expires at 17:00, a cache TTL authorizing that right must not outlive 17:00.

**For unannounced revocations**, this formula alone does not guarantee instant blocking: max TTL is **part of the accepted risk window** absent invalidation or mandatory online checks.

If introspection omits `exp`, the RS needs an **explicit contract on freshness and token lifetime**, or must skip positive caching on high-assurance endpoints. Never treat `active=true` as permission to cache indefinitely.

### 5.2. Do not treat `active=true` as sufficient to allow

Especially when an AS serves multiple resource servers:

- `active=true` only means the token is active **in the context of the AS reply**.
- The RS must confirm the token targets **its own audience/resource**, via metadata or RS-identity-bound introspection guarantees.
- The RS must verify `scope`, client/principal, and authorization policy on the current request.

A **shared** introspection cache across `orders-api` and `payments-api` without identity/context isolation can let an orders-only token succeed at payments. If the AS tailors responses per calling RS, sharing one RS's cache entry with another is even more dangerous.

### 5.3. Stale window: working through the numbers

Suppose:

```text
10:00:00  RS caches active=true, TTL=60s
10:00:15  AS revokes token
10:00:45  Client resends token
10:01:00  Cache expires; next request re-introspects
```

Without invalidation, the 10:00:45 request **can still be accepted**, creating a stale window up to nearly 60 seconds from cache write. Cutting TTL to 5 seconds shrinks the window theoretically, yet raises introspection traffic and AS load; measure latency, QPS, and define **acceptable revocation lag**.

If an admin account is locked at 10:00:15, administrative access may require **online permission checks on every sensitive action**, rather than relying on an earlier token introspection cache.

## 6. TTL: calculate from actual validity, not config alone

### 6.1. Maximum TTL capped by `exp`

For a token expiring at `exp`, the nominal cache TTL at write time must not exceed:

```text
remaining = exp - now
ttl = max(0, min(configuredTtl, remaining))
```

In practice, handle **seconds vs. milliseconds** carefully. If a cache library rounds TTLs upward, entries can survive past `exp`. Store an **absolute expiration timestamp in metadata** rather than trusting the cache engine's eviction alone, and still enforce `now < exp` upon reads.

With additional constraints, TTL may need to be shorter still:

```text
ttl = min(
    configuredMaxTtl,
    exp - now - safetyMargin,
    policyDeadline - now,
    sourceAttributeFreshnessDeadline - now
)
```

If any term is **non-positive**, do not positive-cache and either reject or re-evaluate per policy. `safetyMargin` is an operational safeguard against clock drift/cache expiry edge cases; it never extends `exp`.

### 6.2. `nbf` and negative result caching

A token with `nbf=10:00` checked at 09:59:50 is rejected as **not yet valid**. Caching `invalid` for 5 minutes without recording the reason keeps rejecting the valid token until 10:04:50 even past `nbf`.

Therefore:

- When caching **negative results**, account for failure types that change over time.
- `not_yet_valid` results must never outlive `nbf`.
- Bad signatures/untrusted issuers differ fundamentally from not-yet-valid tokens or transient introspection outages.
- Never turn infrastructure errors like "AS timeout" into permanent `token revoked` entries.

Negative caching can help shed load against repeated bad-token floods, yet requires short TTLs, size caps, and protections against **cache pollution/DoS** from millions of random tokens. An attacker can churn huge numbers of new cache keys if the RS caches every invalid token unboundedly.

### 6.3. Clock skew and TTL

The RS relies on synchronized backend clocks. JWT validators may permit small clock skew on `exp`/`nbf` per profile; apply it **consistently** with TTLs and policies.

For example, if 30 seconds of `exp` leeway is permitted, decide clearly whether tokens stay valid until `exp + 30s` or stop at `exp`; avoid accidentally compounding extra 30-second buffers across multiple cache layers. Under strict security requirements, never treat clock skew as a general "grace period" retaining revoked tokens.

## 7. Cache keys: the same token does not guarantee the same validation context

A common yet dangerous design:

```text
cache[tokenString] = true
```

This risks storing **raw bearer tokens** in memory/logs/traces while failing to distinguish:

- Which RS is verifying and which expected audience applies.
- Which issuer/profile or token type is allowed.
- Current validation/authorization policy version.
- Client/device bindings or request context.
- Requested scopes and resource conditions.

### 7.1. A better cache key pattern

For opaque tokens or verified metadata, keys can use **HMAC-SHA-256 over the token with a cache-system secret key**, combined with namespace/config identifiers:

```text
cacheKey =
  "introspection:v2:"
  + resourceServerId
  + ":"
  + issuerId
  + ":"
  + HMAC_SHA256(cacheKeySecret, rawAccessToken)
```

HMAC here prevents exposing **raw bearer token values in cache keys and logs**, rather than verifying the token or proving validity. Protect the HMAC key separately from JWT signing keys with a rotation plan. For high-entropy secret tokens, a cryptographic hash digest can also serve as a cache key; HMAC helps prevent unwanted correlation/preimage probing.

More importantly, the cached **value** should retain only minimal verified metadata, e.g.:

```json
{
  "active": true,
  "issuer": "https://auth.example.test",
  "audiences": ["orders-api"],
  "scope": ["orders:read"],
  "subject": "user-123",
  "expires_at": 1893456900,
  "validated_at": 1893456000,
  "policy_version": 12
}
```

Array-typed `scope` in internal cache objects simply reflects post-parse representation per contract; it does not imply standard introspection returns `scope` as an array. This record **contains no raw token**, passwords, refresh tokens, or unneeded personal claims.

### 7.2. Validation cache differs from authorization cache

A verified token with `orders:read` does not mean every subsequent request may read all orders. Caching authorization decisions requires keys capturing **subject, client, tenant, action, resource ID/state, policy version, and relevant context**—often impractical when objects mutate rapidly.

Example:

```text
10:00  Token has orders:read; Order 42 belongs to user A -> allow
10:01  Order 42 legitimately transfers ownership to user B
10:02  user A calls /orders/42 again
```

If an `allow` cache keys solely on token + URL, user A continues reading an order they no longer own. **Resource state and live permissions must be checked per policy**, even after token validation hits cache.

## 8. Revocation and permission changes: how does invalidation help?

Caches can be invalidated ahead of TTL via events:

- AS revokes an access token through its status mechanism.
- User is locked; session or grant is terminated.
- Client is disabled or allowed scopes are narrowed.
- User or service principal roles/permissions are removed.
- Resource policy changes or tenant is suspended.
- Signing keys/JWKS or validation policies undergo emergency updates.

```mermaid
sequenceDiagram
    participant Admin as Administrator
    participant AS as Authorization Server
    participant Bus as Event Bus
    participant RS as Resource Server
    participant Cache as Validation Cache

    RS->>AS: Introspect token
    AS-->>RS: active=true
    RS->>Cache: Cache result with short TTL
    Admin->>AS: Revoke token
    AS->>AS: Persist revoked state
    AS->>Bus: Emit revoke token ID/digest event
    Bus-->>RS: Deliver invalidation
    RS->>Cache: Evict/mark invalid
    Note over AS,RS: Events can lag/drop: TTL and online checks remain necessary
```

### 8.1. Limits of event-driven invalidation

Event invalidation helps, yet is no silver bullet:

1. Events can **arrive late**, be duplicated, or be dropped during network faults.
2. Disconnected RS instances miss fresh revocations.
3. Distributed and local caches across nodes update at different instants.
4. Putting raw tokens in events turns the event bus into a **bearer-token leak point**.
5. Invalidation by `jti` works only if token/profile and all stores track that identifier consistently.

Mitigations include **token IDs/digests**, sequence/version numbers, acks/retries, periodic reconciliation, and hard TTL caps on all nodes. For ultra-sensitive operations needing near-instant revocation, the RS may need to **query the authoritative state source** per request or per transaction.

### 8.2. When the AS or introspection endpoint is unavailable

Never write:

```java
// DANGEROUS: AS error -> unconditional access granted.
try {
    return introspectionService.validate(token);
} catch (Exception e) {
    return true;
}
```

When lacking a trustworthy validation outcome, **never grant access merely because a backend is failing**. For critical APIs, return `503 Service Unavailable` when tokens cannot be verified, or a suitable protocol error—distinct from claiming "token was revoked" or "user lacks permission." Separate infra failures, invalid tokens, and insufficient scopes for sound operations.

Some systems permit **stale-while-revalidate** during brief AS outages, yet for bearer access tokens this is an explicitly approved security trade-off: it requires a **hard upper bound**, must never exceed `exp`, must not bypass known revocations/policies, and must tolerate stale risk. **Never make stale cache a default fallback** on money-moving, admin-granting, or sensitive-export endpoints.

## 9. DPoP, mTLS, and replay: what must never be cached?

An access token may be bound to a client key via **DPoP** (RFC 9449) or a certificate via **OAuth mTLS** (RFC 8705). Verifying the token and verifying sender proof are related yet **must never collapse into a reusable `valid=true` decision**.

### 9.1. DPoP proofs bind to individual requests

A DPoP proof carries method, URI, timestamp, and proof identifier (`jti`), and binds to the access token via `ath`. The RS must verify the proof matches the current request and token key while blocking **proof replay** within the time window.

Never do:

```text
Call 1: access token A + DPoP proof P -> valid
Cache[A] = true
Call 2: access token A + stale proof P -> allow because Cache[A] = true
```

Even when metadata/signatures for access token A are cached, **every new request's proof must be verified**, and anti-replay `jti` tracking needs an atomic/consistent store suited to the architecture. Proof validity depends on `htm`, `htu`, timestamps, and profile rules; one valid proof can never be cached across arbitrary methods/URLs.

### 9.2. mTLS binds to the connection/certificate

If an access token binds to a certificate thumbprint, the RS or trusted proxy must verify the **authenticated connection's** certificate per contract. Caching token metadata can help, yet never reuse a "right certificate seen" conclusion for another connection/request without checking the certificate at the proper boundary.

### 9.3. Caching never replaces storage protection

Stolen bearer tokens can be replayed at the right audience until rejected. Short cache TTLs **do not protect tokens from theft**; a stolen token might even verify faster via cache hits.

Combine HTTPS, proper client storage, XSS prevention, refresh token protection, rotation/reuse detection, narrow scope/audience, revocation, and sender-constrained tokens as needed. Never put raw access tokens, refresh tokens, or ID tokens into cache keys, logs, metrics, or distributed traces.

## 10. Java model: introspection cache with re-checked expiration

This is **Java-like pseudocode** illustrating design structure. `IntrospectionClient`, `TokenCache`, `Clock`, and `VerifiedMetadata` are conceptual interfaces, **not off-the-shelf APIs**. It demonstrates isolating cache keys, bounding TTLs, checking audience/type/scope, and never treating cache hits as full authorization.

```java
final class CachedIntrospectionValidator {
    private static final String ISSUER = "https://auth.example.test";
    private static final String AUDIENCE = "orders-api";
    private static final Duration MAX_CACHE_TTL = Duration.ofSeconds(15);

    private final Clock clock;
    private final IntrospectionClient as;
    private final TokenCache cache;
    private final TokenKeyHmac cacheKeyHmac;

    VerifiedMetadata validate(String rawAccessToken) {
        Instant now = clock.instant();
        // HMAC is a cache identifier, NOT token validation.
        String key = "introspect:v3:orders-api:" + ISSUER + ":"
                   + cacheKeyHmac.of(rawAccessToken);

        VerifiedMetadata metadata = cache.get(key);
        if (metadata != null) {
            // Cache hit may still be expired or invalidated.
            if (!metadata.cacheExpiresAt().isAfter(now)
                    || !metadata.tokenExpiresAt().isAfter(now)
                    || !metadata.policyVersion().equals(
                        currentValidationPolicyVersion())) {
                cache.evict(key);
                metadata = null;
            }
        }

        if (metadata == null) {
            // Call AS over TLS with RS authentication and resource binding.
            IntrospectionResponse response = as.introspect(rawAccessToken);
            if (!response.active()) {
                throw invalidToken("inactive");
            }

            // Never accept active=true for the wrong resource.
            VerifiedMetadata fresh = verifyIntrospectionContract(
                response, ISSUER, AUDIENCE, "access_token"
            );
            if (fresh.tokenExpiresAt() == null
                    || !fresh.tokenExpiresAt().isAfter(now)) {
                throw invalidToken("missing or expired token deadline");
            }

            Instant cacheDeadline = minInstant(
                now.plus(MAX_CACHE_TTL),
                fresh.tokenExpiresAt(),
                fresh.attributeFreshnessDeadline(),
                fresh.policyBoundaryDeadline()
            );

            metadata = fresh.withCacheExpiresAt(cacheDeadline);
            if (cacheDeadline.isAfter(now)) {
                cache.put(key, metadata, Duration.between(now, cacheDeadline));
            }
        }

        // Never skip validation on the current request.
        if (!metadata.audiences().contains(AUDIENCE)) {
            throw invalidToken("wrong audience");
        }
        if (!metadata.tokenExpiresAt().isAfter(clock.instant())) {
            throw invalidToken("expired");
        }
        return metadata;
    }
}
```

Assumptions to understand accurately:

- `verifyIntrospectionContract` is **not** a built-in function. It represents verifying a trusted AS, `active`, token type, issuer, resource binding, claim schema, and metadata semantics per the AS–RS contract.
- If the AS **does not provide `exp`**, deliberately **skip positive caching** rather than inventing an `exp` bound, or rely on an AS-guaranteed lifetime mechanism. This snippet chooses **fail-closed** to highlight never caching indefinitely.
- `attributeFreshnessDeadline` and `policyBoundaryDeadline` apply only when reliable bounds exist; if absent, a real `minInstant` implementation must handle nulls explicitly (never substituting infinity and bypassing policy).
- In practice, checking scope, tenant, owner, device bindings, and actions **sits outside metadata caching**; never treat `validate` returning metadata as an `allow` verdict.
- On concurrent cache misses, **single-flight/request coalescing** can reduce AS load, provided there is no global lock across all tokens and timeouts/rate limits apply.
- **Cache keys never use raw tokens**; HMAC implementations must use dedicated protected secrets, secure algorithms, and proper namespaces.

### 10.1. Authorizing at the resource server after a cache hit

```java
Response readOrder(String rawToken, String orderId) {
    VerifiedMetadata token = validator.validate(rawToken);

    // Valid metadata does not authorize every action.
    if (!token.scopes().contains("orders:read")) {
        return forbidden("insufficient_scope");
    }

    Order order = orderRepository.findById(orderId);
    if (order == null) {
        return notFound();
    }
    if (!order.tenantId().equals(token.tenantId())
            || !authorization.canRead(token.subject(), order)) {
        return forbidden("object_access_denied");
    }
    return ok(order);
}
```

In real systems, when user privileges can change rapidly, `authorization.canRead` must read current data/policies with matching freshness, never caching `allow` indefinitely just because the token was introspected.

## 11. When should positive validation NOT be cached?

Caching may be unsuitable or require ultra-short TTLs when:

- APIs perform **fund transfers, privilege approvals, admin key issuance**, or account security changes.
- Policy demands **near-instant revocation** without reliable invalidation delivery.
- Tokens/policies depend on **real-time** conditions: shift schedules, risk scores, device posture, account state.
- Introspection omits expiration, resource binding, or reliably sourced metadata.
- Results bind to **specific requests** such as DPoP proofs, transaction nonces, or mutable resource state.
- The system cannot partition caches by issuer, audience, token type, and security policy.

A balanced middle ground is **caching JWKS** (cutting key-fetch overhead) while validating JWTs fully per request; for opaque tokens, use very short TTLs only for stable metadata while querying AS/PDP live for sensitive operations.

### 11.1. Never "cache every error" for performance

When the AS times out, the RS does not know whether the token is valid: that is an **unverifiable error**, not proof the token does not exist. Caching a timeout error for 10 minutes blocks legitimate users long after the AS recovers.

Conversely, holding onto stale `active=true` entries throughout an AS outage to permit access can ignore revocations. Separate **positive**, **substantiated negative**, and **unknown/transient error** outcomes with distinct handling.

## 12. Observability, metrics, and operational procedures

To verify caching remains safe, measure more than cache hit rate:

| Metric | Operational question |
| --- | --- |
| `cache_hit_rate` per validator/RS | How many lookups or verifications is the cache saving? |
| `cache_age_at_use` | How old was the cached data when a token was accepted? |
| `introspection_latency` / `error_rate` | Is the AS becoming a bottleneck? |
| `revocation_propagation_lag` | How long until every RS rejects a revoked token? |
| `jwks_refresh_age` / `unknown_kid_rate` | Are there key rotation issues or forged-token floods? |
| `validation_reject_reason` | Were tokens rejected for expired, wrong audience, inactive, or bad signature? |
| `authorization_denied_after_valid_token` | Are valid-token denials for business policy spiking? |
| `cache_eviction_by_policy_change` | Do trust/policy updates evict entries properly across nodes? |

Audits should log **check timestamp, normalized issuer/profile, RS audience, validation outcome, cache vs. fresh introspection source, cache age, policy version, and request ID**; never log raw tokens or unneeded PII. For ID tokens or sensitive claims, enforce appropriate data-protection rules.

### 12.1. Response procedure upon detecting a leaked token

A sound drill scenario:

1. AS marks token/grant revoked via its status mechanism.
2. Broadcast invalidation events or update state policy.
3. Verify every RS stops accepting the token within the **committed time bound**.
4. Test a node **disconnected from the event bus** to verify TTL/hard stops still block the token past the risk threshold.
5. Verify gateways, local caches, distributed caches, and introspection proxies behave consistently.
6. Inspect metrics and audits without needing raw token extraction.

If end-to-end revocation lag has not been measured, never state in security documentation that the system supports "instant revocation."

## 13. Test matrix for stale validation

| Scenario | Simulation | Expected outcome |
| --- | --- | --- |
| JWT expires while cached | Cache valid result at `t0`, request at `t >= exp` | Reject despite cache hit |
| JWT not yet at `nbf` | Negative cache at `t < nbf`, request after `t >= nbf` | No prolonged false negatives |
| JWT wrong audience | Token `aud=payments-api` at `orders-api` | Never reuse cached verdict from another RS |
| ID token sent to API | Same-issuer/signed ID token for client | Reject due to token type/audience |
| JWT revoked via denylist | Cached `valid` before denylist update | New denylist/policy takes effect per SLA |
| JWKS rotation | AS publishes new `kid` then begins signing | RS refreshes cleanly and verifies |
| Compromised signing key | Key removed/denied per incident | Cached verification does not bypass trust policy |
| Unknown `kid` flood | Thousands of random `kid` tokens | Does not trigger unbounded JWKS loads |
| Opaque revoked mid-TTL | Introspection `active=true`, AS revokes 10s later | Rejection lag within policy; online check if instant required |
| Opaque token right AS, wrong audience | Introspection active, `aud` targets another API | Reject |
| Opaque introspection missing `exp` | `active=true`, no deadline | No uncontrolled positive caching |
| Scope narrowed post-issuance | Old cache holds broader scope | Enforce policy reflecting change per SLA |
| Role/owner/tenant changed | Token valid, resource changed owner | Authorization re-checks; never reuse stale `allow` |
| Client disabled | AS/policy updated | Cached metadata respects freshness/revocation rules |
| AS introspection timeout | No fresh response | Never fail-open; handle infra failure distinctly |
| Redis/cache outage | Mass cache misses | Never auto-permit; throttle AS load and respond safely |
| DPoP proof `jti` replayed | Same proof + same token on second request | Reject proof replay despite token metadata cache hit |
| DPoP proof sent to different path | `htu` mismatches URI | Reject proof |
| mTLS token from client without matching cert | Valid token metadata in cache | Reject sender binding |
| Cache key collision/missing context | Same token hitting two different RS/issuer policies | Never share wrong verdicts |
| Rounded-up TTL | Cache entry survives at `now >= exp` | Still rejected by absolute deadline |
| Dropped invalidation event | One RS misses revoke event | TTL/hard cap or online check meets risk target |
| Retry after transient failure | AS recovers after timeout | Never keep timeout-induced `invalid` too long |
| Concurrent cache misses | Hundreds of simultaneous calls for same token | Bounded stampede, validation never skipped |

Use an injectable `Clock` to test exact `exp`/`nbf` boundaries, simulate bounded clock skew, and run concurrency tests across **multiple instances** if caches are distributed. Do not test cache hits only when tokens stay valid; the hard part is **when truth changes before cache expiration**.

## 14. Production validation-cache design checklist

1. **Categorize caches:** Are you caching JWKS, cryptographic verdicts, introspection metadata, or authorization decisions? Avoid collapsing everything into `valid=true`.
2. **Trust boundaries:** Does cached data come from verified JWTs or authenticated ASs; are issuer, audience, token type, and profile isolated?
3. **TTL/hard expiry:** Are caches bounded by `exp`, `nbf`, policy deadlines, and attribute freshness; are absolute deadlines re-checked on read?
4. **Revocation:** Does policy define max stale windows, invalidation events, local/distributed cache handling, and behavior when events drop?
5. **Scope/permissions:** After cache hits, does the API still check live permissions for tenant, owner, resource state, and business policies?
6. **Key rotation:** Does JWKS caching refresh promptly, resist refresh floods, and support emergency key invalidation?
7. **Replay/sender binding:** Are DPoP proofs/nonces/`jti` and mTLS certificates verified per request/connection rather than reusing a token verdict?
8. **Storage:** Are raw bearer/refresh/ID tokens kept out of cache keys, logs, metrics, and traces? Is a dedicated HMAC key used if generating fingerprints?
9. **Failure modes:** Can AS/cache errors ever become `allow`? Are invalid tokens distinguished from unavailable backends and stale fallbacks controlled?
10. **Negative caching:** Are TTLs, capacity, and error classes bounded so `not_before`/timeouts are never prolonged wrongly?
11. **Performance:** Were latency/QPS, hit rates, and thundering-herd misses measured before optimizing?
12. **Testing:** Are mid-TTL revocation, wrong audience, expiry boundaries, key rotation, proof replay, owner changes, and dropped events tested?

## Summary

**Caching token validation results** lowers latency yet widens how long **stale** data remains trusted. Risks differ across **JWKS caches**, **JWT verification caches**, **opaque introspection caches**, and **authorization decision caches**. For JWTs, signature verification caching must never skip per-request checks of `exp`, `nbf`, audience, and token type. For opaque tokens, caching `active=true` delays revocation visibility; TTLs, invalidation, and online check requirements must follow risk levels. Even on validation cache hits, **scopes, tenants, resource permissions, and request-bound proofs like DPoP still require contextual verification**. Caching is a performance choice with strict security bounds, never an open-ended license to accept tokens.

**References:** RFC 7519 (JSON Web Token, `exp`/`nbf`); RFC 7517 (JSON Web Key); RFC 8725 (JWT Best Current Practices); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 7662 (OAuth 2.0 Token Introspection); RFC 7009 (OAuth 2.0 Token Revocation); RFC 9449 (DPoP); RFC 8705 (OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens); RFC 9700 (OAuth 2.0 Security Best Current Practice); OpenID Connect Core 1.0.
