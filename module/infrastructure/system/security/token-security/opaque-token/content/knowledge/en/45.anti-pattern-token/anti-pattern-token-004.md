# Caching for Too Long

**Chapter:** Token Anti-Patterns  
**Lesson:** Caching for Too Long  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

An opaque access token does not contain claims that a Resource Server (RS) can verify locally the way a JWT is typically verified by signature. The RS needs to query the Authorization Server (AS) via **token introspection** to know whether the token is still active and obtain the required metadata. To reduce calls to the AS, systems may cache introspection results. However, caching for too long causes the RS to keep using a stale authorization decision after the token has expired, been revoked, the client has been disabled, the tenant has been locked, or the policy has changed.

**This is an anti-pattern about the freshness of security decisions.** A cache entry may be valid when created yet wrong when used. If the AS revoked a token at 10:02 while the RS still holds a positive cache entry until 10:10, the system continues allowing requests during that interval. Meanwhile, the database and revocation endpoint may be completely healthy; the problem lies in the freshness contract between the AS and the RS.

This lesson explains how to cache introspection within bounds, how to calculate a safe TTL, how to separate token decisions from transport caches, how to avoid race conditions upon revocation, and how to prove revoke-to-deny with tests.

> **Core Principle:** Never let a positive cache lifetime exceed any of the following limits: **remaining token validity**, **AS-published freshness allowance**, **revocation freshness SLA**, and **maximum staleness approved by security policy**. If the AS specifies `no-store` or requires revalidation, do not unilaterally cache the result to optimize latency.

Times and values in this lesson are illustrative examples. Replace them with your system's actual AS cache contract, revoke SLA, and risk policy.

## 1. What does the anti-pattern look like?

An RS calls the AS for the first time and receives:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["api://orders"],
  "exp": 1796472000,
  "sub": "user-482"
}
```

The application caches the entire principal in Redis with a fixed 30-minute TTL. Later, the AS revokes the token or an administrator disables the user. The RS keeps reading the positive entry from Redis and allowing requests until the TTL expires.

```text
10:00:00  RS introspects token T -> active=true
10:00:01  RS stores positive result for 30 minutes
10:02:00  AS commits revocation of T
10:02:01  AS/RS invalidation does not reach this cache
10:05:00  Client reuses T; RS serves cached active=true
10:30:01  Cache expires; RS finally introspects again
```

In this example, the token was revoked yet the RS continued accepting it for nearly 28 more minutes. That duration is the **revocation exposure window**. A TTL number that seems reasonable for performance can violate the system's revocation requirements.

### Warning signs

- Positive introspection cache has a fixed TTL longer than the remaining access-token lifetime.
- Cache TTL ignores `Cache-Control`/`Expires` from the AS.
- The AS sends `no-store` yet a custom cache still writes the entry.
- The RS serves a stale positive entry on AS timeout or 503 without policy approval.
- The revoke API returns success yet the RS still accepts the token.
- The cache key is just the raw token or token hash, not namespaced by issuer/tenant/RS identity.
- The TTL resets each time the cache entry is read or copied to another cache tier.
- Revoke-to-deny is not measured; only cache hit ratio and latency are measured.

## 2. Why does introspection caching exist?

A protected API can receive thousands of requests using the same access token. If every request calls the AS, network, TLS, AS worker, token store, and database costs scale with the request rate. Caching can reduce:

- The number of introspection calls to the AS.
- Network round trips and TLS/HTTP overhead.
- Load on the token store/database.
- API latency when the AS is healthy yet remote calls are slow.
- The chance of an AS latency spike cascading into thread/connection pool exhaustion at the RS.

However, caching turns an authorization decision into **a time-bounded decision**. Performance improves by accepting a finite freshness window. The security owner must know and approve that limit.

### Caching is not token validation

A cache hit only means the RS is reusing a previous introspection result while it is still fresh. The RS must still enforce local checks on every request:

- Does the audience match the API/resource?
- Is the scope sufficient for the operation?
- Is the token unexpired at the current time?
- Does the tenant/issuer context match the request?
- Does the subject have access to the resource/object?
- Is the DPoP proof or mTLS sender binding verified for the current request?

Do not let a cache hit bypass application-layer authorization policies.

## 3. Introspection decision lifecycle

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Resource Server
    participant K as Introspection Cache
    participant A as Authorization Server
    participant S as Token State Store
    C->>R: API request + opaque Bearer token
    R->>K: Lookup scoped token decision
    alt Fresh positive entry
        K-->>R: active=true + metadata
    else Cache miss or expired
        R->>A: POST /introspect + RS authentication
        A->>S: Read token state
        S-->>A: Active / revoked / expired
        A-->>R: Introspection response + cache directives
        R->>R: Validate response and compute bounded TTL
        R->>K: Store only if policy permits
    end
    R->>R: Check audience, scope, tenant, expiry, ownership and proof
    R-->>C: API response
```

Key point: a cache entry may only be created **after a valid response from the right AS**, and may only be used while all freshness bounds hold. When the AS does not respond, do not fabricate a new positive entry from guesswork.

## 4. Cache layers that can prolong stale decisions

Caching does not necessarily live only in Redis. A deployment can have multiple tiers:

| Tier | Example | Risk |
|---|---|---|
| **AS internal cache** | Token-state lookup cache. | AS itself returns stale state if invalidation/replication fails. |
| **RS in-process cache** | Caffeine, local map. | Each pod has independent freshness and invalidation. |
| **RS distributed cache** | Redis/Memcached. | Multiple pods share entries; partitions can delay invalidation. |
| **API Gateway cache** | Gateway/plugin auth cache. | Requests may pass through before reaching the RS. |
| **Service mesh/proxy** | HTTP response cache/custom filter. | Unintended caching or misunderstanding POST introspection semantics. |
| **Application authorization cache** | Cached principal/permission/tenant context. | Even if introspection is fresh, stale policies are used. |
| **Client/BFF session cache** | Session holding access token or entitlements. | Client keeps sending old tokens; RS must still verify. |

**Check the entire path.** If the RS reduced its TTL to 20 seconds yet the Gateway retains a positive decision for 5 minutes, effective revoke-to-deny can still be 5 minutes.

### TTL across multiple tiers

Cache tiers must preserve the absolute expiration timestamp or recompute **remaining freshness**, rather than taking remaining TTL from a lower tier and resetting it to a full TTL at an upper tier.

```text
AS response at 10:00 with max-age=30s
Gateway stores until 10:00:30
RS receives cached response at 10:00:20

Correct RS remaining freshness: 10 seconds
Incorrect RS TTL reset: another 30 seconds
```

If each tier resets freshness upon receiving an entry, staleness acceptance accumulates. The cleanest design is usually **a single authoritative place to cache token decisions**, with other tiers not caching authorization decisions or obeying the exact same absolute expiry/`Date`/`Age`.

## 5. Freshness differs from cache hit ratio

A high cache hit ratio does not prove a cache is safe. A cache can achieve a 99.9% hit ratio by holding positive entries for hours and ignoring revocation. Metrics to optimize simultaneously:

- Latency p95/p99.
- AS introspection QPS and database load.
- Cache hit/miss/eviction.
- **Maximum positive decision age**.
- **Revocation commit -> last RS deny**.
- Expired/revoked token acceptance count, which must be 0 in tests.
- Invalidation delivery lag and event loss.

### Timestamps to distinguish

| Timestamp | Meaning |
|---|---|
| `issued_at` | When the token was issued by the AS (if metadata provides it). |
| `exp` | When the access token expires. |
| `introspected_at` | When the AS created / RS received the introspection response. |
| `cache_written_at` | When the entry was written to the cache. |
| `cache_expires_at` | When the entry may no longer be used. |
| `revoked_at` | When the AS committed the revocation. |
| `invalidated_at` | When the cache received invalidation. |
| `last_rs_denied_at` | When the last RS denied the token. |

Do not use `cache_written_at + maxAge` to reset an old entry copied from another cache tier. Preserve the absolute `cache_expires_at` or compute remaining age per HTTP caching semantics.

## 6. Formula for positive introspection result TTL

Do not set a fixed TTL without considering token expiry and AS directives. A conservative policy can calculate:

\[
TTL_{positive} =
\min(
  TTL_{AS,remaining},
  exp-now-\Delta_{clock},
  TTL_{revoke},
  TTL_{security},
  TTL_{application}
)
\]

Where:

- `TTL_AS,remaining` is the remaining freshness allowed by the AS after accounting for `Age`/`Date`.
- `exp - now` is the remaining time until token expiry.
- `Δ_clock` is the safety margin for clock skew, timestamp precision, and request/response transit.
- `TTL_revoke` is the maximum staleness compatible with the revoke freshness SLA.
- `TTL_security` is the cap set by security policy/tenant risk.
- `TTL_application` is the technical cap of the application.

If any required component cannot be determined, the default policy must be conservative: **do not cache the positive result** or use an approved short cap. Never treat a missing `exp` as an infinitely lived token.

### Numerical example

Suppose:

| Component | Value |
|---|---:|
| AS remaining max-age | 45 seconds |
| Token time left until `exp` | 70 seconds |
| Clock/transit safety margin | 5 seconds |
| Revoke freshness allowance | 20 seconds |
| Security policy maximum | 15 seconds |
| Application cap | 30 seconds |

\[
TTL_{positive} = \min(45,70-5,20,15,30)=15s
\]

If the AS returns `no-store`, TTL equals 0 regardless of the calculation above. If the response is already 35 seconds old within a 45-second max-age, remaining AS freshness is only 10 seconds; do not record 45 seconds again.

### Unbreakable rules

1. TTL must be positive to be cached.
2. Never cache past `exp`.
3. Never cache past the AS freshness directive.
4. Never cache past revoke freshness/security policy.
5. Never extend TTL upon reading, serializing, replicating, or re-caching.
6. When time/issuer/response cannot be verified, do not create a positive cache entry.

## 7. HTTP cache directives from the Authorization Server

Introspection responses are sensitive data and can contain metadata about subjects, clients, scopes, and audiences. The RS must understand cache directives from the AS instead of caching arbitrarily.

| Directive | Practical meaning | Handling for introspection |
|---|---|---|
| `Cache-Control: no-store` | Do not store the response per HTTP caching semantics. | Do not write the response to cache. |
| `Cache-Control: no-cache` | May be stored, but must revalidate before reuse. | Without suitable revalidation for the endpoint, do not reuse cached results. |
| `Cache-Control: private` | Do not allow shared caches; private caches may be permitted. | Cache privately only for the right RS/security context if other directives allow. |
| `Cache-Control: max-age=N` | Maximum freshness lifetime of the response. | Compute remaining age; still cap by `exp`/revoke/security policy. |
| `Cache-Control: s-maxage=N` | Freshness intended for shared caches. | Do not apply as `max-age` for private caches; follow HTTP semantics. |
| `must-revalidate` | Once stale, must not be used without revalidation. | Do not stale-serve positive results when the AS is unavailable. |
| `Expires` | Freshness expiry by HTTP date when not overridden by other directives. | Compute remaining time accounting for `Date`/`Age`/clock skew. |
| `Age` | Age the response spent in intermediate caches. | Subtract from freshness; do not reset age. |
| `Vary` | Lists request headers affecting representation. | Do not ignore `Vary`; cache keys must reflect relevant context. |

### Three critical cases

**`no-store`:** the response must not be stored. Custom Redis caches must not assume this is "only for HTTP browser caches".

**`no-cache`:** differs from `no-store`. The response may be stored, but must be revalidated before use. If the introspection endpoint does not support suitable revalidation, do not use cached entries to skip AS calls.

**No freshness directive:** do not assume the AS allows 5-minute caching. Default to no caching unless an explicit contract/profile is approved by the AS owner.

### Response directives do not override local policy

If the AS specifies `max-age=300` while your system's revoke SLA is 15 seconds, the RS must still cap at 15 seconds. If the AS specifies `max-age=5`, the RS must not extend it to 15 seconds just because local policy allows up to 15.

## 8. Handling `Date`, `Age`, and clock skew

HTTP freshness must be calculated from the age of the response, not just when the RS writes to the cache.

```http
HTTP/1.1 200 OK
Date: Sat, 05 Dec 2026 10:00:00 GMT
Age: 12
Cache-Control: max-age=30
Content-Type: application/json
```

The response is already 12 seconds old. Remaining freshness is approximately 18 seconds, and still must be capped by `exp`/revoke/security policies.

### Clocks

- Synchronize AS/RS/Redis/DB with NTP or a managed time service.
- Monitor clock offset; alert when exceeding the safety margin.
- Use UTC wall clock to interpret `exp`/HTTP dates.
- Use a monotonic clock to measure elapsed time in-process, preventing backward clock jumps from extending TTLs.
- With distributed caches, store absolute expiry/freshness deadlines and use cache TTL as an additional bound.
- Do not add the safety margin in a direction that makes tokens live longer; the margin must shorten the TTL.

### Example

If `exp` has 8 seconds left while AS `max-age` has 60 seconds left, maximum positive cache TTL is only a few seconds after subtracting the clock/transit margin. If clock uncertainty exceeds the remaining time, do not cache and do not accept tokens past expiry.

## 9. Designing cache keys with the right trust context

A cache key based solely on the token string is insufficient when an application serves multiple issuers, tenants, resource servers, or audiences.

A logical key should distinguish at least:

```text
cache namespace/version
trusted issuer / AS identity
RS introspection caller identity
tenant/security domain
resource server / audience context
token fingerprint
policy or metadata version when relevant
```

### Token fingerprint

Do not store raw opaque tokens in Redis keys, logs, metric labels, or traces. One way to reduce token exposure is computing an HMAC fingerprint:

```text
token_fingerprint = HMAC-SHA-256(cache_key_secret, raw_token)
cache_key = namespace || issuer_id || rs_client_id ||
            tenant_id || audience || token_fingerprint
```

The HMAC secret must be managed/rotated like a sensitive key. Version the key namespace upon rotation so old/new entries do not mix. Hashing/HMAC does not turn a token into public data; fingerprints can still be used for correlation, so do not log them arbitrarily.

### Why namespace?

- One token string must not be tried against another issuer on cache miss or inactive state.
- Responses may depend on RS caller permissions or resource context.
- Tenant A must not use Tenant B's cache entries.
- Orders API's audience does not automatically grant access to the Payments API.
- When client registrations/policies change, old entries may no longer be valid.

**Do not put user-controlled `Host`, `X-Issuer`, `X-Tenant`, or URLs into the key to determine trust.** Context must be resolved from trusted routing/authentication layers.

## 10. Store only minimal required metadata

A positive entry can contain:

- Verified `active` result.
- `exp` and AS freshness deadline.
- Scopes/authorities required by the RS.
- Audience/resource identifiers to validate.
- Issuer/tenant namespace.
- Subject/client identifier only if business policy requires it.
- Confirmation/sender-binding metadata such as `cnf` if used by the profile.
- Policy/config version to detect stale entries after policy updates.

Do not store raw tokens, refresh tokens, client secrets, private keys, or full request/response bodies unnecessarily. PII in principals requires data minimization, encryption/access controls, and retention.

### Do not confuse two client identities

- **OAuth Client ID in token metadata** identifies the client issued the token by the AS.
- **RS introspection caller ID** identifies the service querying the AS.

These two values are not the same. Cache namespaces must distinguish RS caller context; do not substitute the token's `client_id` for the RS's authenticated identity.

## 11. Positive caching and negative caching are two different decisions

| Result | Meaning | Cache policy |
|---|---|---|
| `active:true` | AS confirmed token active at lookup time. | May cache if directives/policy permit; TTL strictly capped. |
| `active:false` | AS confirmed token inactive. | Usually do not cache, or use a very short TTL per contract to avoid stale negatives after issuance/state changes. |
| HTTP 401 `invalid_client` | RS caller authentication failed. | Do not cache as token inactive. |
| HTTP 403 | RS caller lacks permission. | Do not cache as token inactive. |
| HTTP 429 | AS rate limit. | Do not cache as token inactive; handle quota/backpressure. |
| HTTP 5xx/timeout/network error | No token decision obtained. | Do not cache as active or inactive. |
| Malformed response/missing active | Protocol error. | Fail closed; do not cache. |

### Why does negative caching also need limits?

An inactive entry can become stale if the AS just issued a token or token state just transitioned. Long negative caching can deny users even with valid new tokens. Thus negative TTLs require a dedicated policy, freshness contract, and invalidation upon issuance/state transitions; otherwise, do not cache.

### Do not use boolean defaults

If the parser does not find `active`, do not map `null` to `false` and cache as an inactive token. That is a protocol error. Similarly, do not map exceptions to `active` to preserve availability.

## 12. Do not cache infrastructure errors as token decisions

The following errors do not prove a token is inactive:

- Connection timeout or pool lease timeout.
- DNS resolution failure.
- TLS certificate/hostname validation failure.
- HTTP 429, 500, 502, 503, or 504.
- AS HTTP 401 due to RS caller `invalid_client`.
- AS HTTP 403 due to RS introspection permissions.
- Malformed response body or JSON parse error.

**Separate three states in code and telemetry:**

```text
TOKEN_ACTIVE
TOKEN_INACTIVE
INTROSPECTION_UNAVAILABLE_OR_PROTOCOL_ERROR
```

Do not store the third state in the token decision cache. If a circuit breaker exists, circuit open only means the AS dependency is temporarily blocked; it says neither active nor inactive about the token.

## 13. Stale-while-revalidate and stale-if-error

HTTP caching supports mechanisms to serve stale responses while refreshing or when the origin errors. For authorization decisions, these are sensitive choices.

### Stale-while-revalidate

An RS might continue returning a cached positive decision while background introspection runs. If the token was revoked right after the previous introspection, requests during the stale window are still accepted.

### Stale-if-error

The AS is unavailable and the RS keeps using a stale positive result. This is literally fail-open behavior for a time window, even if the code does not call it fail-open.

### Safe policy

- By default, do not stale-serve positive authorization results.
- Never use `stale-if-error`/`stale-while-revalidate` to bypass `must-revalidate`, `no-cache`, or security freshness policies.
- Allow stale positive serving only with explicit risk acceptance, a maximum duration, restricted API/tenant types, and security owner approval.
- Stale windows must be included in revoke-to-deny SLAs and audits.
- For sensitive/high-risk data, require fresher introspection or no caching.

**Do not confuse "during an AS outage users cannot work" with "we should let old tokens pass".** Availability fallbacks must be explicitly designed and approved, never arise implicitly from a cache library.

## 14. Revocation propagation and cache invalidation

When the AS revokes a token, a path is needed so positive cache entries stop being used. Options include:

1. Short TTL as a fallback.
2. Event/push invalidation from the AS.
3. Periodic polling/reconciliation.
4. Cache namespace/policy version bumps on major changes.
5. Non-cached RS introspection for token types/operations requiring high freshness.

### Event invalidation flow

```mermaid
sequenceDiagram
    autonumber
    participant Admin as Admin / Client
    participant AS as Authorization Server
    participant DB as Token Store
    participant Bus as Revocation Event Bus
    participant RS1 as RS Pod A
    participant RS2 as RS Pod B
    Admin->>AS: Revoke token/grant
    AS->>DB: Commit revoked state
    DB-->>AS: Commit acknowledged
    AS->>Bus: Publish revocation event
    Bus-->>RS1: Token/namespace invalidation
    Bus-->>RS2: Token/namespace invalidation
    RS1->>RS1: Remove matching positive entry
    RS2->>RS2: Remove matching positive entry
    RS1-->>Admin: Subsequent request denied
    RS2-->>Admin: Subsequent request denied
```

### Events do not replace TTL bounds

Push invalidation lowers revoke-to-deny time when working. Yet events can be lost due to offline consumers, partitions, queue backlogs, or dead-lettering. Therefore, **positive TTL must still be capped by the revoke freshness SLA** to provide a safety bound when the event path breaks.

### What events need

- Authenticated issuer/tenant namespace.
- AS-issued token identifier/fingerprint for invalidation, not the raw token.
- Event type: token revoke, grant revoke, client disable, user/tenant disable, policy version change.
- Event ID/sequence/version, commit timestamp, and source of truth.
- Schema version and replay/idempotency semantics.

Do not put raw tokens/refresh tokens onto the event bus or into logs. If the AS does not provide a suitable token identifier, use a namespace invalidation/epoch strategy instead of inventing a weak token mapping.

## 15. Race condition: simultaneous revocation and introspection

A subtle bug:

1. RS cache misses and sends introspection.
2. AS reads token state as active.
3. Administrator revokes the token and AS commits.
4. Invalidation event arrives at RS; the cache entry does not exist yet so nothing is deleted.
5. The stale introspection response returns later and RS writes `active=true` to the cache.

Result: a positive entry is written **after** invalidation even though the decision was made before revocation.

### Defenses

- Attach version/epoch/sequence to token/grant/policy state.
- Cache writes must check the latest invalidation generation; do not write if the response is older than the revoke event.
- Invalidation tombstones have a TTL long enough to block in-flight stale writes during the needed window.
- Revocation versions can be checked before/after writing via atomic compare-and-set/Lua scripts.
- Ensure event consumers process idempotently and replay upon reconnection.
- Even with versioning, maintain a short fallback TTL per SLA.

### Generation model

```text
token generation at introspection: 41
revocation event generation:      42

cache write arrives with generation 41
current invalidation generation is 42

write rejected: response is older than revocation state
```

Not every AS provides generations/versions. Without them, you cannot assume the invalidation race is solved; use short TTL caps, appropriate synchronization, or omit positive caching for high-freshness requirements.

## 16. Multi-region and distributed caches

A multi-region RS fleet may have local caches per region and separate Redis clusters. Revocation events can reach regions at different times.

### Risks

- Cross-region event bus lag.
- Consumer restarts losing subscriptions/offsets.
- Redis replica promotion losing recent invalidation writes.
- Regional failover restoring an old cache snapshot.
- Clock skew between regions extending entry lifetimes.
- Region B using Region A's cache namespace or issuer config.

### Design

1. Every cache key carries issuer/tenant/RS/resource namespaces.
2. Use durable event streams/offsets or verified replay mechanisms.
3. Monitor invalidation lag per region.
4. Fallback TTL never exceeds revoke SLA even when the event path is dead.
5. Upon cache/AS failover, invalidate relevant namespaces or bump epoch/version.
6. Never restore old positive cache snapshots without proving freshness.
7. Run synthetic revoke-to-deny across every region and gateway.

### When a region misses events

If a region goes offline or lag exceeds the SLA:

- Mark the region degraded and stop serving protected requests if no fresh decision is available per policy.
- Traffic may be routed to a trusted region/AS per approved issuer registry, without changing the issuer.
- Upon reconnecting, replay invalidation events before reopening traffic or invalidate the namespace.
- Verify revoked tokens do not become active again after cache restores.

## 17. Cache keys with multiple audiences and multiple RSs

A token can have multiple audiences; each RS may use it only within its granted resource scope. If introspection results are cached without audience/resource context, one RS could reuse principal metadata fetched in a different context.

### Recommended key dimensions

| Dimension | Why needed |
|---|---|
| Issuer/AS identity | Same token string does not prove same trust domain. |
| RS caller identity | Introspection permissions/metadata can vary by caller. |
| Tenant/security domain | Prevents cross-tenant cache reuse. |
| Resource/audience context | Prevents reusing responses across different APIs/resources. |
| Token HMAC fingerprint | Identifies the token without storing raw strings. |
| Policy/version epoch | Invalidates when registration/authorization policies change. |

If a response is completely independent of a dimension per contract, that still must be proven before omitting the dimension from the key. Do not optimize keys by stripping issuer/tenant context and hoping token entropy solves isolation.

## 18. Authorization must run on every request

Introspection caching must not cache decisions for every authorization layer.

```text
Cached introspection metadata:
    active
    exp
    scope
    aud
    issuer
    tenant binding
    cnf (if applicable)

Per-request checks:
    exact issuer and audience
    required scope/authority
    token expiry at current time
    tenant context
    resource/object ownership
    DPoP proof or mTLS sender binding
    application policy and current account state where required
```

If a subject is disabled, a role is revoked, or ownership changes, positive token caches do not automatically reflect those changes unless AS/policy event invalidation is designed for them. Dynamic permissions need their own freshness policies; do not use token cache TTL as the lifetime of all authorization decisions.

## 19. DPoP and mTLS-bound tokens

Introspection responses may include sender-binding metadata like `cnf`. Caching this metadata does not mean the current request's proof has been verified.

- DPoP proofs must be checked on every request: signature, method, URI, time, nonce, and replay controls per profile.
- mTLS-bound tokens must be bound to the certificate identity of the current connection.
- Do not cache proof validation outcomes like token active results.
- Cache keys must distinguish issuer/RS/resource contexts; sender binding is still checked separately.
- When certificates/keys rotate or are compromised, handle cache metadata and token revocation per incident policy.

## 20. Spring Security: where does the cache live?

In Spring Security Resource Server, `OpaqueTokenIntrospector` is the extension point performing introspection. An application can wrap the introspector with a cache decorator, but must understand:

- The default introspector may not expose all HTTP response headers/`Cache-Control` to wrappers.
- Mapped principals/attributes may not preserve raw HTTP cache metadata.
- If a cache decorator sees only the principal, it cannot deduce how long the AS allowed caching.
- Local cache TTL configs must not override `no-store`/`no-cache` from the AS.
- Identify whether caching actually lives in the RS, Gateway, AS client, proxy, or service mesh.

### Three implementation approaches

| Approach | When suitable | Notes |
|---|---|---|
| **No caching at RS** | Strict freshness/revocation requirements, sufficient AS capacity. | Simplest, but increases AS QPS/latency. |
| **Cache-aware custom introspection client** | Need to honor headers, status, and full response metadata. | Must manually handle protocol, TLS, caller auth, TTL, errors, and privacy. |
| **Bounded principal cache decorator** | AS contract permits an approved hard TTL and response metadata suffices to cap by `exp`. | Must not pretend to honor `Cache-Control` if the decorator cannot read headers. |

**Do not slap on a cache decorator just to chase hit ratios.** First establish the AS cache contract, revoke SLA, and error semantics.

## 21. Pseudocode: cache only when the response permits

The following example describes policy; it is cache-library-agnostic pseudocode, not a drop-in Spring bean:

```text
function introspectWithBoundedCache(requestContext, rawToken):
    issuer = trustedIssuerRegistry.resolve(requestContext)
    rsIdentity = authenticatedResourceServerIdentity()
    tenant = trustedTenantContext(requestContext)
    audience = expectedResourceForThisRoute(requestContext)

    fingerprint = HMAC(cacheKeySecret, rawToken)
    key = version + issuer + rsIdentity + tenant + audience + fingerprint

    entry = cache.get(key)
    if entry exists and now < entry.absoluteExpiry:
        if entry.issuer == issuer and entry.tenant == tenant:
            return entry.metadata

    response = trustedAS.introspect(rawToken, rsIdentity)
    validateHTTPStatusAndProtocol(response)
    validateIssuerAndResponseShape(response)

    if response.active is not true:
        maybeCacheNegativeOnlyIfExplicitlyAllowed(response)
        rejectToken()

    validateAudienceAndTokenMetadata(response, audience, tenant)
    ttl = computeRemainingFreshness(response, now, policy)
    if ttl <= 0 or response.noStore or response.requiresRevalidation:
        return response.metadata without storing

    cache.put(key, minimizedMetadata(response), absoluteExpiry=now + ttl)
    return response.metadata
```

### Mandatory checks not to skip

- `trustedIssuerRegistry` must come from trusted config/tenant bindings.
- RS identity must come from workload authentication, not Client request headers.
- `validateHTTPStatusAndProtocol` must separate `active` false from `invalid_client`/403/429/5xx.
- `computeRemainingFreshness` must account for `Date`/`Age`/`Cache-Control`, `exp`, revoke SLA, and policy.
- Cache writes must guard against invalidation races.
- Authorization checks still run after a cache hit.

## 22. Conservative TTL calculation function example

This is a Java example for the **policy arithmetic**. Parsing HTTP headers, verifying AS responses, resolving issuer/tenant, cache keys, and invalidation must be implemented separately per actual contract.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Optional;

record CachePolicy(
        Duration maxLocalStaleness,
        Duration revokeFreshness,
        Duration clockSafetyMargin) {}

record FreshnessMetadata(
        boolean noStore,
        boolean requiresRevalidation,
        Optional<Duration> remainingAsFreshness,
        Optional<Instant> expiresAt) {}

final class IntrospectionTtl {

    static Optional<Duration> positiveTtl(
            Instant now,
            FreshnessMetadata metadata,
            CachePolicy policy) {

        if (metadata.noStore()) {
            return Optional.empty();
        }

        if (metadata.requiresRevalidation()) {
            return Optional.empty();
        }

        if (metadata.remainingAsFreshness().isEmpty()
                || metadata.expiresAt().isEmpty()) {
            return Optional.empty();
        }

        Duration untilExpiry = Duration.between(
            now, metadata.expiresAt().get())
            .minus(policy.clockSafetyMargin());

        Duration ttl = min(
            metadata.remainingAsFreshness().get(),
            min(untilExpiry,
                min(policy.revokeFreshness(),
                    policy.maxLocalStaleness())));

        if (ttl.isNegative() || ttl.isZero()) {
            return Optional.empty();
        }

        return Optional.of(ttl);
    }

    private static Duration min(Duration left, Duration right) {
        return left.compareTo(right) <= 0 ? left : right;
    }
}
```

### Limitations of the example

- `remainingAsFreshness` must be properly computed from `Cache-Control`/`Expires`/`Date`/`Age`; do not pass raw `max-age` if the response has already aged.
- If the AS response lacks `exp`, this example chooses not to cache positive results. A deployment can have a different contract, yet must set an approved hard cap.
- `requiresRevalidation` includes `no-cache` and `must-revalidate` per parser policy; this conservative example does not cache those responses.
- An implementation with a proper revalidation protocol may store responses while revalidating before every reuse; that behavior is outside this simple TTL example.
- Never cache responses if the AS specifies `no-store`, even when `exp` is hours away.
- TTL must still be capped by tenant/resource-specific risk policies.

## 23. Race-safe cache writes and invalidation

A cache implementation can use per-token generations:

```text
On introspection response:
    observedGeneration = current token generation
    fetch AS response
    compute bounded TTL
    atomically:
        if observedGeneration == current token generation:
            write positive entry with generation
        else:
            discard response (a newer invalidation happened)

On revocation event:
    atomically increment token generation
    delete positive entry
```

This is a logical model. In Redis, Lua/transactions/compare-and-set can manipulate generations and entries atomically. Handle cases where events arrive before generation keys exist, keys expire too early, or events replay; tombstone/version retention must cover maximum in-flight request durations plus event delay budgets.

### Without generations

Do not assume `DEL cacheKey` solves races. An already-running introspection request can write active back after `DEL` completes. Options:

- Do not cache positive results.
- Use short TTLs and accept approved bounds.
- Use namespace-level invalidation epochs/versions.
- Synchronize writes/invalidations with locks/fencing tokens if supported and tested.

## 24. Cache stampede is not a reason to extend TTL

When millions of entries expire simultaneously, RS pods can call the AS at once, causing a thundering herd. Mitigations:

- TTL jitter **may only subtract downward** within computed limits, never add time to extend freshness.
- Single-flight scoped to the exact cache key and trust context.
- Bounded concurrency/queues, per-AS circuit breakers, and rate limits.
- Prewarm only with synthetic/approved workloads; never introspect arbitrary tokens.
- Stagger rollouts/restarts so all local caches do not go cold together.
- AS autoscaling and DB capacity must be load-tested.

Do not serve stale positive results to mask cache stampedes without policy approval.

## 25. Correct and incorrect TTL examples

Suppose:

- AS returns `Cache-Control: max-age=60`.
- `Age: 20`.
- Token `exp` has 25 seconds left.
- Clock safety margin is 3 seconds.
- Revoke freshness SLA is 10 seconds.
- Local policy cap is 15 seconds.

Remaining AS freshness = 40 seconds. Token has 22 seconds left after the safety margin. Actual TTL:

\[
\min(40,22,10,15)=10\text{ seconds}
\]

| Approach | TTL | Assessment |
|---|---:|---|
| Cache strictly by min bounds. | 10 seconds | Meets assumed limits. |
| Use raw `max-age`. | 60 seconds | Exceeds `Age`, `exp`, revoke SLA, and local cap. |
| Cap only by `exp`. | 22 seconds | Still exceeds revoke SLA and local cap. |
| Use fixed local 5 minutes. | 300 seconds | Severely wrong. |
| AS returns `no-store`, local TTL 1 second. | 1 second | Still wrong: `no-store` means do not store. |
| AS returns `no-cache`, local TTL 10 seconds without revalidation. | 10 seconds | Violates semantics. |

## 26. Testing freshness and revocation

Unit tests for the TTL function should cover:

| Test | Input | Expected |
|---|---|---|
| **T01** | `no-store` | Do not cache. |
| **T02** | `no-cache`, no revalidation | Do not reuse cache. |
| **T03** | No freshness directive | TTL 0 per default policy. |
| **T04** | Large `max-age`, little `exp` left | TTL capped by `exp` margin. |
| **T05** | `exp` already passed | Do not cache/deny. |
| **T06** | AS `Age` near `max-age` | TTL equals remaining actual freshness. |
| **T07** | Revoke SLA smaller than `max-age` | TTL capped by revoke SLA. |
| **T08** | Large clock skew | Reduced TTL or do not cache. |
| **T09** | Missing `exp` | Never use infinite TTL. |
| **T10** | `must-revalidate` without revalidation | Do not stale-serve. |
| **T11** | Negative/zero TTL | Do not write to cache. |
| **T12** | Malformed AS response/missing `active` | Protocol error, do not cache. |
| **T13** | HTTP 401 `invalid_client` | Caller auth error, do not negative-cache. |
| **T14** | HTTP 429/503/timeout | Dependency error, not a token decision. |
| **T15** | Cache read after absolute expiry | Miss/deny; do not reset TTL. |

### Integration tests

1. Issue synthetic token T.
2. Introspect T active; confirm cache entry has a bounded absolute expiry.
3. Send multiple API requests; confirm cache hits while authorization still runs.
4. Revoke T at the AS.
5. Publish invalidation event to RS/Gateway.
6. Send requests immediately after revocation; all nodes must deny within policy.
7. Repeat test when event bus is slow/lost, consumer restarts, Redis fails over, and an introspection request is in-flight.
8. Confirm no stale positive write happens after invalidation.

### Testing AS unavailable

- Cache entry is still fresh and policy permits use: behavior matches approved contract.
- Cache entry is stale: deny/dependency error; no stale-serving by default.
- No entry: do not create a principal.
- AS returns 503: do not cache 503 as active or inactive.

## 27. Measure revoke-to-deny instead of measuring only TTL

Definition:

\[
T_{revoke\_to\_deny} =
last\_RS\_deny\_time - AS\_revocation\_commit\_time
\]

Measure end-to-end:

1. AS commits revocation and logs event/audit timestamp.
2. Event bus publish/consume timestamps.
3. Cache invalidation timestamps in each RS/Gateway region.
4. Synthetic protected requests from each region.
5. Record the timestamp of the last accepted request and the first denied request.
6. Compare against the SLA and maximum TTL.

### Suggested metrics

| Metric | Meaning |
|---|---|
| `oauth.introspection.cache.hit` | Cache hit count by bounded AS/RS alias. |
| `oauth.introspection.cache.miss` | Cache miss count. |
| `oauth.introspection.cache.entry_age` | Age of positive entry at time of use. |
| `oauth.introspection.cache.positive_ttl` | TTL granted when writing entry. |
| `oauth.introspection.cache.stale_reject` | Entries rejected due to expired freshness. |
| `oauth.revocation.event_lag` | Commit to event delivery. |
| `oauth.revocation.invalidation_lag` | Event to cache invalidation. |
| `oauth.revocation.to_deny` | Commit to RS deny. |
| `oauth.introspection.outcome` | `active`/`inactive`/`invalid_client`/`forbidden`/`rate_limited`/`unavailable`. |

Do not use raw tokens, token fingerprints, subjects, or arbitrary tenant IDs as labels. Use histograms and bounded aliases.

## 28. Incident response when caching too long is discovered

### Verification

- Which cache holds the positive decision: AS, RS local, Redis, Gateway, mesh, or application?
- Configured TTL and **remaining TTL** of the current entry?
- AS directives and token `exp`?
- Was the entry re-cached/age-reset at another tier?
- Is there a revocation event, replica lag, or invalidation failure?
- What is the blast radius by issuer/tenant/RS/resource?

### Containment

1. Trigger an incident per security impact; if revoked tokens were accepted beyond policy, consider SEV-1.
2. Stop creating positive entries beyond freshness bounds; deploy config changes with owner/approval.
3. If needed, disable positive caches per namespace/RS after checking AS capacity.
4. Invalidate entries scoped by issuer/tenant/RS namespace; do not blindly flush all caches.
5. Revoke related tokens/grants per incident policy.
6. Run synthetic revoke-to-deny across all RS/Gateway regions.
7. Preserve evidence/audits without logging raw tokens for investigation.

### Recovery

- TTL is computed from remaining AS freshness, `exp`, revoke SLA, and local cap.
- `no-store`/`no-cache` are honored.
- Invalidation races are mitigated or positive caching is disabled.
- AS/DB has capacity after cache TTL is reduced.
- Active/inactive/error outcomes are separated.
- Negative tests prove revoked/expired/cross-tenant tokens are denied.

## 29. Common anti-patterns

| Anti-pattern | Consequence | Right approach |
|---|---|---|
| Fixed 5–30 minute positive cache TTL. | Revoked/expired tokens stay active. | Min of AS freshness, `exp`, revoke SLA, policy caps. |
| Ignoring `Cache-Control`. | Ignores `no-store`/`no-cache`. | Cache-aware introspection client or no caching. |
| Using raw `max-age` despite `Age` header. | Entry outlives freshness. | Compute remaining freshness. |
| Resetting TTL at every cache layer. | Staleness accumulates. | Absolute expiry/`Age` propagation. |
| Positive `stale-while-revalidate`. | Requests allowed after revocation. | Revalidate before reuse or no stale-serving. |
| `stale-if-error` when AS is down. | Implicit fail-open. | Fresh cache only if policy allows. |
| Cache key by token only. | Cross-issuer/tenant/RS contamination. | Namespace by trust context + HMAC fingerprint. |
| Storing raw token in Redis key. | Credential exposure via dumps/metrics/logs. | HMAC fingerprint, access controls. |
| Caching active without `exp`. | Token outlives expiry. | Require `exp` or explicit hard cap contract. |
| Caching errors as inactive. | False denials, hides AS outages. | Separate error state, do not cache. |
| Long-term negative caching. | New/restored tokens falsely denied. | No caching or short explicit negative policy. |
| `DEL` key on revoke ignoring in-flight requests. | Stale response writes active back. | Generation/fencing/tombstone or short TTL. |
| Relying on push invalidation without TTL bounds. | Event loss leaves stale active indefinitely. | TTL fallback per revoke SLA. |
| Flushing entire cache on one token revocation. | Stampede/AS overload. | Scoped invalidation. |
| Caching DPoP proof results too. | Replay proofs or bypass request binding. | Verify sender proof per request. |
| Caching object-level authorization too. | Ownership/policy changes not reflected. | Local authorization per request or separate policy cache. |
| Increasing TTL during AS overload. | Hides latency by opening revocation window. | Backpressure, capacity, circuit breaker. |
| Measuring only hit ratio. | Blind to stale exposure. | Measure entry age and revoke-to-deny. |

## 30. Introspection cache design review checklist

### AS contract

- [ ] Does the AS define clear `Cache-Control`/`Expires` rules?
- [ ] Are `no-store`, `no-cache`, `private`, `max-age`, `Age`, and `Date` handled properly?
- [ ] When no freshness directive is present, does it default to no caching?
- [ ] Does the AS response provide `exp` or a defined hard lifetime?
- [ ] Are inactive tokens and infrastructure errors separated?

### TTL/freshness

- [ ] Is positive TTL capped by remaining AS freshness?
- [ ] Does TTL never exceed `exp` minus safety margin?
- [ ] Does TTL never exceed the revoke freshness SLA?
- [ ] Are clock skew/transit margins accounted for?
- [ ] Is TTL never reset across layers/restarts/replication?
- [ ] Are `no-store` responses never cached in any custom layer?
- [ ] Are `stale-if-error`/`stale-while-revalidate` forbidden by default?

### Keys/isolation

- [ ] Does the cache key include issuer/AS identity?
- [ ] Are RS caller identity and tenant/resource context included when needed?
- [ ] Are raw tokens never stored/logged?
- [ ] Does the HMAC key have versioning/rotation?
- [ ] Does the cache namespace avoid relying on user-controlled headers?
- [ ] Is response metadata minimal and protected at rest?

### Revocation/invalidation

- [ ] Is there a measurable revoke-to-deny SLA?
- [ ] Is event invalidation durable/replayable/idempotent?
- [ ] Are in-flight introspection responses prevented from overwriting newer revoke events?
- [ ] Is there a fallback TTL when the event bus/consumer fails?
- [ ] Does cache failover/restore avoid resurrecting revoked entries?
- [ ] Are all RS/Gateway regions tested?

### Authorization and resilience

- [ ] Are scope/audience/tenant/object ownership still checked per request?
- [ ] Are DPoP/mTLS proofs verified per request?
- [ ] Are timeouts/401/403/429/5xx prevented from being cached as token decisions?
- [ ] Do AS outages avoid triggering stale positive serving automatically?
- [ ] Is AS capacity load-tested with reduced TTLs/disabled cache?
- [ ] Do logs/metrics avoid leaking tokens, fingerprints, or PII?

## 31. Review Questions

**1. Why is caching introspection for too long a security anti-pattern?**  
Because a stale positive decision may continue being used after a token is revoked, expires, or policy/tenant changes. A cache hit does not prove current token state.

**2. Which factors must limit positive cache TTL?**  
Remaining AS freshness, remaining token `exp` minus safety margin, revoke freshness SLA, security policy, and application cap. Pick the minimum value.

**3. How does `no-store` differ from `no-cache`?**  
`no-store` forbids storing the response. `no-cache` permits storing but requires revalidation before reuse; without suitable revalidation, do not use cached entries to bypass the AS.

**4. Why not use raw `max-age` from the response?**  
The response may already carry an `Age` or come from an intermediate cache. You must compute remaining freshness and cap by `exp`/revoke SLA.

**5. Why must HTTP 503 not be cached as `active:false`?**  
503 indicates the AS dependency is unavailable, not a token decision. Caching it as inactive causes false denials; caching as active creates fail-open behavior.

**6. Why is push invalidation insufficient on its own?**  
Events can be lost, delayed, or consumers can be offline. A short positive TTL remains a fallback bound when the invalidation path fails.

**7. How can a race condition happen after revocation?**  
An active introspection response created before revocation arrives after the invalidation event, and the stale response writes to the cache. Generation/epoch/fencing or fallback TTLs prevent/limit this.

**8. Why do cache keys need issuer, tenant, and RS context?**  
To avoid reusing decisions across different trust domains, caller permissions, resource audiences, and tenants.

**9. Can DPoP proofs be cached alongside introspection metadata?**  
No. Proofs are bound to each individual request and must check signature, method, URI, time/nonce/replay per profile every time.

**10. Does a cache hit permit skipping scope/audience/object authorization?**  
No. Introspection caches store only token metadata within freshness bounds; policies and resource ownership are still checked per request.

**11. During an AS outage, can stale positive entries be used?**  
Not by default. Only if security policy/AS contract explicitly permits bounded staleness with risk acceptance; without fresh evidence, fail closed.

**12. Which metric proves revocation truly took effect?**  
Revoke-to-deny from AS commit to the last RS/Gateway denying the token, measured across all regions/cache paths; hit ratio alone is insufficient.

**Core Takeaway:** Introspection caching is a time-bounded optimization. **An `active=true` decision is only fresh within what the AS permits and security policy accepts.** TTL must be capped by `exp`, AS cache directives, revoke freshness, and local risk bounds; never reset age across tiers; never stale-serve on dependency failures unless approved; never use keys lacking issuer/tenant/RS context; and test revoke/invalidation races across all regions. When freshness cannot be proven, do not turn a stale result into current access.

## 32. Official References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [Spring Security — OAuth 2.0 Resource Server Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html)
- [Redis — EXPIRE command and key expiration](https://redis.io/docs/latest/commands/expire/)
- [Redis — EVAL command and Lua scripting](https://redis.io/docs/latest/commands/eval/)
- [Micrometer — Gauges and timers](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html)
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
