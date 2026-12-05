# Designing Caching

**Designing caching** for opaque access tokens is an authentication architecture decision: where to cache, which results to store, which context to key on, how long entries live, how invalidation works, and how the system must react when the cache or Authorization Server (AS) fails. A good cache reduces how often the Resource Server (RS) calls token introspection per RFC 7662, cutting latency and AS load. A flawed cache can keep accepting revoked tokens, mix up audiences/tenants, or turn dependency errors into fabricated access.

With opaque tokens, the RS does not read claims directly from the token string as is commonly done with JWTs. The RS queries the AS for token status; the response may contain active, scope, client_id, sub, aud, exp, and metadata per contract. Caches should store only **verified introspection results**, within defined time limits and trust contexts. They do not make tokens permanently valid, do not replace domain authorization, and are no reason to skip the AS when revalidation is needed.

This lesson belongs to the chapter **Token Security Design**, topic **Designing Caching**, of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The module helps understand opaque access tokens in OAuth 2.0, distinguish them from JWTs, how RS verifies validity via introspection, and manage scopes, audiences, lifetimes, revocations, caching, and resilience.

> **Design principle:** Cache verified metadata, never cache unbounded trust. Positive TTL must be bounded by token expiry and revocation-freshness policies. Cache keys must properly isolate AS/resource-server/audience/tenant contexts. Timeouts, AS errors, and unknown states must never be converted into active=false or active=true.

**Scope:** OAuth 2.0 opaque Bearer access tokens, RFC 7662 introspection, Spring Security Resource Server, and local/distributed caches. Formulas, Java/YAML, and metric names are examples; adapt them to your actual AS, Spring Security/Boot, cache engine, and deployment topology. SPECIAL_NOTE was passed empty so there are no additional constraints.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain why an RS needs to cache introspection results and when not to cache.
2. Choose no-cache, local cache, distributed cache, or hybrid based on latency, throughput, revocation, and topology.
3. Distinguish caching introspection metadata from caching authorization decisions.
4. Design cache keys with HMAC fingerprints and trust-context isolation.
5. Compute positive TTL from configured max TTL, token exp, and revoke-freshness SLO.
6. Decide whether to use negative caching for verified inactive tokens.
7. Handle timeouts, malformed responses, HTTP 401/429/5xx, and cache outages without failing open.
8. Design invalidation, revocation events, fencing/versioning, and multi-region consistency.
9. Prevent cache stampedes with singleflight, TTL jitter, and concurrency limits.
10. Integrate caching with OpaqueTokenIntrospector in Spring Security.
11. Estimate memory, AS QPS, hit ratio, eviction, and connection-pool capacity.
12. Build metrics, test matrices, rollout plans, and production checklists.

## 2. Why do opaque tokens often need caching?

If every protected API request calls AS introspection, the RS adds a remote dependency to the authentication path.

```mermaid
flowchart TD
    REQ["Protected API request"] --> RS["Resource Server"]
    RS --> CACHE{"Verified introspection cache"}
    CACHE -- "hit and fresh" --> POLICY["Audience / scope / tenant checks"]
    CACHE -- "miss or expired" --> AS["Authenticated AS introspection"]
    AS --> RESULT{"Valid response?"}
    RESULT -- "active true + metadata" --> STORE["Store bounded verified entry"]
    STORE --> POLICY
    RESULT -- "active false" --> DENY["Reject credential"]
    RESULT -- "timeout / 5xx / malformed" --> UNKNOWN["Unknown dependency state"]
    POLICY --> ACL["Domain and object authorization"]
    ACL --> DATA["Business resource"]
```

Caching can help:

- Reduce AS introspection QPS when a token is reused repeatedly.
- Reduce network round-trips and tail latency on cache hits.
- Reduce load on the AS database/token lookup.
- Improve availability during brief AS blips, **only while the verified cache remains valid per policy**.
- Dampen bursts when multiple requests share a token if request coalescing exists.

Yet caching also introduces costs:

- Memory, eviction, serialization, network, and operating a cache cluster.
- Freshness window: a token may have been revoked while the RS has not yet revalidated.
- Invalidation propagation and race conditions.
- Risks of cache poisoning, key collisions, and cross-resource/tenant reuse.
- Another dependency if using Redis/distributed caching.
- Harder observability if looking only at API p95 without cache/AS metrics.

**Caching is not mandatory by default.** Choose it when performance/availability gains outweigh the costs and revoke/authorization freshness can stay within required limits.

## 3. Start with security requirements, not with Redis

Before picking an engine, lock in requirements:

| Requirement | Question to answer |
|---|---|
| Revocation freshness | After AS revokes, how long at most may RS keep accepting? |
| Token lifetime | What is the max access token lifetime? Does AS return reliable exp? |
| Latency | What are the authentication budget and API p95/p99? |
| Throughput | Protected request rate, unique token rate, checks/request? |
| AS capacity | How many introspection attempts/s can AS sustain? |
| Availability | When AS/cache is down, how are cache hits and cache misses handled? |
| Consistency | How quickly must invalidation reach every RS/region? |
| Isolation | Is cache partitioned by AS, RS client, audience, tenant, policy? |
| Privacy | Which metadata may be stored; which PII must be omitted? |
| Retention | Maximum entry lifespan; must entries be deleted on logout/revoke? |
| Cost | Memory, Redis nodes, cross-zone traffic, and operational burden? |
| Compliance | Region, encryption, access control, audit, and deletion requirements? |

### Illustrative assumed requirements

- Max access token lifetime: 10 minutes.
- Revocation-to-deny SLO: at most 15 seconds.
- API p95 target: 100 ms.
- AS introspection p95: 35 ms.
- Protected traffic: 2.000 requests/s.
- Target cache hit ratio: 90% in steady-state workload.

With a 15-second revoke SLO, a 60-second positive cache TTL fails without reliable invalidation. Even though the token has 10 minutes left, the cache must not hold active state beyond the allowed revocation window. These are illustrative examples, not general recommended configurations.

## 4. Distinguish three types of caches/decisions

A common design mistake is calling everything a “token cache”, leading to storing too many permissions in a single entry.

### A. Introspection metadata cache

Stores verified AS results: active status, issuer, audience, scope, expiry, client/subject references, and necessary metadata.

- Goal: reduce remote introspection calls.
- Freshness: token expiry, AS revocation policy, invalidation.
- Key: token fingerprint + AS/RS/resource context.
- Must not contain raw tokens if avoidable.

### B. Authentication principal cache

Stores principals/authorities mapped from introspection results to reuse created objects.

- Goal: reduce mapping/serialization work.
- Must ensure principals hold no raw credentials or mutable shared state.
- Authorities reflect only token metadata and policy version at verification time.
- Do not cache SecurityContext or Authentication globally by user ignoring request/session context.

### C. Authorization decision cache

Stores decisions like “subject X is allowed to read order Y”.

- This is a **domain authorization** cache, not simply token introspection.
- Key must include resource/object identity, tenant, action, principal, entitlement/policy revision, and required context.
- Freshness may be shorter than token metadata because ownership/membership changes independently of tokens.
- Do not deduce that a token cache hit permits caching object ACLs for just as long.

**Recommendation:** Start with a metadata cache. Add principal/authorization caches only when benchmarks and separate freshness contracts exist. Never conflate token validity with object permissions.

## 5. A cache hit does not mean the request is permitted

An introspection cache hit only tells the RS it holds verified token metadata still inside its freshness window. The RS must still check:

1. Is audience/resource intended for the current API?
2. Is scope sufficient for the action?
3. Does tenant context match?
4. Is the subject/client actor allowed to use this endpoint?
5. Do object owner/ACL/domain rules permit it?
6. Is the mTLS/DPoP sender proof of the **current request** valid?
7. Is the token still within expiry and policy freshness?

```text
Cache hit:
  active = true
  aud = orders-api
  scope = orders:read

Request:
  GET /api/orders/42
  route tenant = tenant-b
  order owner = tenant-a

Expected:
  introspection metadata may be valid
  tenant/object authorization = DENY
```

Do not cache a single global boolean allowed=true across APIs simply because introspection returned active=true.

## 6. No-cache, local, distributed, and hybrid: four main choices

| Type | Characteristics | Advantages | Costs/risks |
|---|---|---|---|
| No-cache | Every request calls AS (barring other mechanisms) | Simpler freshness, little RS state | High AS QPS, network latency, AS dependency |
| Local in-memory | Cached inside each RS instance | Fast, no cache network hop, easy to deploy | Not shared across pods, hard invalidation, cold starts |
| Distributed | Shared Redis/compatible cache | Shared entries, centralized invalidation/visibility | Network dependency, serialization, cluster ops, failure modes |
| Hybrid L1+L2 | Local near-cache + distributed cache | Very fast hits and cross-node sharing | Two-tier invalidation, stale races, highest complexity |

### Quick selection by need

- Very tight revocation, fast AS with ample capacity: no-cache or very short TTL.
- Single RS instance, moderate traffic, tolerable revoke SLO: bounded local cache.
- Many RS instances needing sharing and high AS QPS: distributed cache.
- Many pods, latency-sensitive, reliable invalidation events: hybrid.
- Multiple regions, network partitions: consider per-region caches with freshness ceilings and consistency contracts; do not assume a global distributed cache is always consistent.

No option is automatically right. Test against real topology, AS latency, token reuse distribution, and revoke SLO.


## 7. Local in-memory cache: Caffeine or equivalent

Local caches live in each RS process's memory. For Java/Spring, Caffeine is a popular choice for bounded in-process caching; similar principles apply to other local caches.

### When appropriate

- One instance or a small number of instances.
- High token reuse within the same process.
- Latency budget sensitive to Redis network hops.
- Revocation SLO allows short local TTLs.
- Acceptable for each pod to re-introspect tokens after restart/cold start.

### Advantages

- Lookups are usually very fast.
- No extra network dependency on cache hits.
- Built-in eviction/maximum size and expiry policies.
- Easy to integrate within a single service.
- No network serialization if storing immutable in-memory values.

### Limitations

- Each pod maintains its own cache; one token may be introspected multiple times across pods.
- Revoke events must broadcast to every process for fast invalidation.
- Restarts/scale-outs create cold caches and AS bursts.
- Memory pressure/GC increases under high token cardinality.
- Local caches do not guarantee consistent state across regions.
- If an app runs multiple security chains/contexts, ownership and lifecycle must be checked.

### Caffeine example

```java
Cache<CacheKey, CachedIntrospection> cache =
    Caffeine.newBuilder()
        .maximumSize(100_000)
        .expireAfterWrite(Duration.ofSeconds(10))
        .recordStats()
        .build();
```

This is only a bounded local cache example with a 10-second hard cap. Per-token TTLs require variable-expiry APIs (e.g., Caffeine Expiry) or storing an absolute expiresAt and rechecking on every read; never rely solely on a fixed expireAfterWrite. Entries must never outlive token expiry/revocation SLO. Maximum size must be sized to the heap budget and measured in practice.

## 8. Distributed cache: Redis and equivalents

Distributed caches allow multiple RS instances to share one introspection result. Redis is a common choice, yet the cache service must be evaluated as a production dependency.

### When appropriate

- Many RS pods/instances.
- Significant AS introspection latency/cost.
- Token reuse occurs across nodes.
- Centralized cache visibility/invalidation is needed.
- A team operates the cluster, monitoring, backups/security, and capacity.

### Advantages

- Shares entries across instances.
- Can cut duplicate introspection calls.
- Supports per-key TTL and eviction policies.
- Can use pub/sub or streams/events to fan out invalidations (delivery/ordering guarantees still needed).
- Easy to measure key counts, memory, evictions, and cache-tier latency.

### Costs/risks

- Every cache hit incurs a network hop.
- Redis outages/partitions degrade caching.
- Serialization/deserialization and schema compatibility.
- Cluster memory pressure/eviction.
- Cross-zone/region latency and data transfer.
- Credentials, TLS, ACLs, network policies, encryption at rest.
- Pub/sub should not be assumed to be a durable invalidation log by default.
- Redis persistence/backups may retain sensitive metadata longer than intended.

### Rules

- Never store raw tokens in keys/values when an HMAC fingerprint can be used.
- Use dedicated ACLs/service identities; do not share cache credentials across all apps.
- TLS and network isolation.
- Bounded TTL and memory policies.
- Strict serializer/schema allowlist; avoid unsafe polymorphic deserialization.
- Never cache full request/response objects.
- Have explicit fallback policies on cache read/write errors.
- Set separate max connection pools, timeouts, and bulkheads.
- Never treat a Redis hit as authorization; still validate resource/domain context.

## 9. Hybrid L1 + L2: faster but requires controlling two tiers

One model:

```mermaid
flowchart TD
    REQ["RS request"] --> L1{"L1 local cache"}
    L1 -- "hit and fresh" --> CHECK["Resource policy / ACL"]
    L1 -- "miss" --> L2{"L2 distributed cache"}
    L2 -- "hit and fresh" --> FILL["Fill L1 with remaining TTL"]
    FILL --> CHECK
    L2 -- "miss" --> AS["AS introspection"]
    AS --> VALIDATE["Validate strict response"]
    VALIDATE --> WRITE["Write L2 then L1"]
    WRITE --> CHECK
    EVENT["Authenticated revocation event"] --> INVALIDATE["Invalidate L1 and L2"]
```

### Two-tier invariants

- L1 TTL must not exceed the L2 entry's remaining TTL.
- L2 TTL must not exceed token expiry/revoke-freshness ceiling.
- Invalidation must clear both L1 and L2; not just Redis.
- Delayed events must not allow stale active responses to be written back after revocation.
- On L1 miss and L2 hit, do not reset TTL from scratch; use **remaining lifetime**.
- If L2 is unavailable, L1 entries may only be used within policy-permitted bounds.
- If the invalidation channel is down, hard TTL remains the freshness ceiling.
- Cold starts across many pods need jitter/coalescing/rate limits to avoid AS spikes.
- L1/L2 schemas/versions must stay compatible during rolling deployments.

### Why must TTL not be reset?

Suppose an L2 entry has 2 seconds left, yet L1 writes a fresh 10-second TTL. L1 could hold active state for 8 extra seconds after L2 expires, violating revoke policy. When promoting L2→L1, TTL must be min(L1 max TTL, L2 remaining TTL, token exp remaining, freshness remaining).

## 10. No-cache: a valid choice for high-freshness requirements

No-cache is not poor design. If revoke-to-deny requirements are very tight and AS has ample capacity/availability, calling introspection on every request can be the right choice.

### When to consider no-cache

- High-risk operations: money movement, privilege escalation, sensitive admin actions.
- AS latency is low enough and capacity is provisioned.
- Revocation freshness outweighs throughput.
- Token reuse is low so cache hit ratios are poor.
- Cache invalidation cannot be guaranteed.
- Policy requires revalidation on every operation/request.

### Caveats still apply

- AS propagation/replication may still be inconsistent even if RS does not cache.
- A single request might retry or call AS multiple times.
- On AS outage/cache miss there is no cache fallback, so fail closed.
- Transport connections/JWKS/configs can be cached; that is not caching active token verdicts.
- No-cache can create latency/availability bottlenecks and DoS pressure on the AS.

### Selective caching

| Operation | Suggested policy |
|---|---|
| Read-only low-risk, high token reuse | Short positive cache |
| Standard API | Cache per revoke SLO |
| Sensitive admin action | Very short TTL or introspect every request |
| Financial write | Revalidation per risk/business policy, idempotency, and domain authorization |
| DPoP/mTLS request | Token metadata may be cached; always verify current sender proof |
| Tenant membership-sensitive | Metadata cache + authoritative tenant/ACL freshness check |

Do not let caller-controlled route paths alter the cache trust profile. Policies are chosen by server-side endpoint/resource configuration.

## 11. Cache key: must isolate the exact trust context

A cache key based only on subject or token suffix is wrong. Two tokens with the same subject can differ in scope, audience, client, expiry, or revocation state.

### Components of an introspection metadata key

A logical form:

```text
cache-key =
  schema-version
  + AS-profile-id
  + introspection-client-profile
  + resource/audience-context
  + HMAC(token)
```

Tenant or policy context may need to be added if AS returns different metadata per tenant/resource or cached decisions depend on that context. Do not add raw request attributes arbitrarily; every dimension must have clear security significance.

### Why are AS profile and RS client profile needed?

- Multiple issuers may serve the same RS.
- AS may return different metadata depending on the introspection caller.
- A token reference only has meaning within its corresponding issuer/AS namespace.
- Two RSs may have different introspection permissions/response filtering.
- Resource indicator/audience can affect the verdict.
- Multi-tenant AS may scope introspection by tenant.

**Do not use one global cache shared across all issuers/RSs** unless the contract proves metadata and caller permissions are equivalent, with explicit isolation and review.

## 12. Use HMAC fingerprints instead of raw tokens in cache keys

Raw tokens should not appear in cache keys visible via Redis CLI, monitoring, slowlogs, keyspace notifications, or diagnostic dumps.

Compute:

\[
K_{\text{token}} =
\operatorname{HMAC\_SHA256}(K_{\text{cache}}, T)
\]

- T: raw access token received from the Authorization header.
- K_cache: secret key dedicated to cache-key derivation.
- HMAC result: fingerprint stable within a key version, not a credential.

### Why HMAC instead of plain hash?

If tokens have high entropy and randomness, plain SHA-256 is harder to brute-force; however, HMAC adds a secret boundary, reducing the chance an entity with only a cache dump can precompute dictionary fingerprints. Even so, HMAC fingerprints can still correlate requests and are pseudonymous data.

### Managing HMAC keys

- Dedicated key; never reuse signing/encryption/client secrets.
- Stored in secret manager/KMS, never in source code.
- Include key version prefix in cache keys.
- Plan rotation: dual-read or accept cold cache after rotation.
- Never log HMAC keys or fingerprints into metrics.
- Restrict cache dump/key-listing access.
- Truncate fingerprints only after collision/risk analysis; keep sufficient entropy.
- Never use fingerprints to authenticate/revoke tokens or as public identifiers.

### Do not put tokens in keys via “base64 encode”

Base64 is neither hashing nor encryption. Encoding raw tokens merely obscures appearances and can be decoded back. Never use reversible encoding as redaction.

## 13. Cache the minimum necessary metadata

Do not cache the entire response if the RS only needs a small subset.

### May be needed

- Verified active state (positive entries).
- Verified issuer/AS profile.
- Audience/resource identifiers.
- Scopes/authorities required by RS.
- Subject/client reference if needed for authorization.
- Expiration timestamp.
- Sender-binding metadata like certificate thumbprints if required by profile.
- Schema/policy version and verified-at time.
- Revocation/version marker if present.

### Usually unnecessary

- Raw access token.
- Full introspection HTTP request/response.
- Unused PII like email/phone/address.
- Internal AS database identifiers.
- Debug payloads.
- Arbitrary custom claims unused by RS.
- HTTP headers, client secrets, or transport details.

**Data minimization:** Caching is no reason to store extra claims “just in case they are needed later”. If an attribute is unneeded for current authentication/resource policy, exclude it from the cache object.

## 14. Cache value and serialization

Local caches can store immutable DTOs. Distributed caches require stable schemas and controlled serializers.

### Recommendations

- Explicit DTO fields, explicit types, bounded string/list sizes.
- Schema version for rolling deployment upgrades.
- Standardized UTC/epoch timestamps with defined units.
- Authorities as a list of bounded normalized strings.
- Never deserialize arbitrary Java classes/polymorphic types from untrusted caches.
- Avoid Java native serialization unless necessary and gadget/deserialization risks are assessed.
- Redis ACLs permitting only authorized services to read the key namespace.
- Encrypt transport; evaluate encryption-at-rest per platform.
- Never serialize HttpServletRequest, Authentication, SecurityContext, HTTP responses, or token client objects.
- Never use mutable collections shared across threads/requests.

### Cache value example

```json
{
  "schema_version": 2,
  "verified": true,
  "issuer_profile": "main-as",
  "audiences": ["orders-api"],
  "scopes": ["orders:read"],
  "subject_ref": "sub-ref-7d2",
  "client_profile": "orders-bff",
  "expires_at_epoch_seconds": 1956528000,
  "verified_at_epoch_millis": 1956527900000,
  "policy_revision": 12
}
```

This is an illustrative example. subject_ref is a simulated reference, not raw PII; store only if needed. verified=true does not replace checking expiry, audience, and authorization upon reading the entry.


## 15. Positive TTL: take the smallest bound, not an easy-to-remember number

A positive cache entry means the AS returned active true and the RS validated required metadata. TTL should not be picked based solely on a cache hit target.

A general safe bound:

\[
TTL_{\text{effective}} =
\min(TTL_{\text{configured}},
     T_{\text{exp remaining}},
     T_{\text{revocation freshness}},
     T_{\text{policy freshness}})
\]

Where:

- Configured TTL: operational maximum.
- Exp remaining: time left until token expiration per AS contract.
- Revocation freshness: maximum acceptable window after revocation.
- Policy freshness: how long metadata/entitlements may remain stale per policy.

### Example

Suppose:

- Configured max TTL = 30 seconds.
- Token has 8 minutes left.
- Revocation SLO = 10 seconds.
- Policy metadata freshness = 20 seconds.

Maximum effective TTL is 10 seconds. If the token has only 4 seconds left before exp, maximum TTL is 4 seconds. A cache entry must never be used past expiry even if AS introspection previously returned active true.

### What if AS does not return exp?

RFC 7662 does not require metadata beyond active in every response. If the RS needs expiration to decide, the AS contract must provide a reliable field. If exp is absent yet policy allows introspection, positive TTL must be capped by a short hard maximum and approved revoke SLO; if the validity window cannot be proven, do not cache positive verdicts or do not accept that profile.

## 16. Expiration, clock skew, and boundary conditions

Token expiration and cache TTL are two distinct milestones. Caching must never extend a token.

### Rules

- Read exp per unit/format contract; RFC 7662 typically represents NumericDate as epoch seconds.
- Never confuse seconds with milliseconds.
- Use synchronized clocks with an explicit skew policy.
- Compute remaining TTL from a trusted clock and verified exp.
- If remaining TTL ≤ 0, do not cache/do not accept.
- A safety margin can be subtracted for clock skew/network delay.
- Never add skew margins to extend past expiration.
- Compute TTL at write time; cache reads still verify expiry.
- Never reset TTL when promoting L2 to L1.
- Test boundaries exp−1s, exact exp, exp+1s.

### Pseudocode example

```java
Duration effectiveTtl(
        Instant now,
        Instant tokenExpiresAt,
        Duration configuredMax,
        Duration revokeBudget,
        Duration policyFreshness,
        Duration safetyMargin) {

    Duration untilExpiry =
        Duration.between(now, tokenExpiresAt).minus(safetyMargin);

    return Stream.of(
            configuredMax,
            untilExpiry,
            revokeBudget,
            policyFreshness
        )
        .min(Duration::compareTo)
        .filter(ttl -> !ttl.isNegative() && !ttl.isZero())
        .orElse(Duration.ZERO);
}
```

This is pseudocode. Production code needs to handle overflows, null/missing exp, trusted clocks, monotonic durations, and policy-specific leeway. Duration.ZERO means do not store the entry, not a valid cache TTL.

## 17. Revocation freshness: TTL is the maximum stale window

If an RS caches active true for 30 seconds, a token revoked right after cache fill may still be accepted for nearly 30 seconds (plus propagation/processing if other systems also cache).

### Definition

\[
L_{\text{revoke}} =
t_{\text{last RS deny}} - t_{\text{AS revoke effective}}
\]

Measure maximum/percentiles by RS, region, and resource profile; never rely solely on averages.

### Two models

**TTL-only:**

- RS receives no revoke events.
- Every positive cache entry expires within the revoke SLO limit.
- Simple, yet AS QPS is higher and revocation is not immediate.

**Event invalidation + TTL ceiling:**

- AS emits authenticated events to the RS/cache invalidation channel.
- RS evicts entries when events arrive.
- TTL remains the hard ceiling when events are lost/lag.
- Requires ordering, replay protection, idempotency, retries, and reconciliation.

### Do not claim immediate revocation if

- RS local caches do not receive invalidation.
- Gateways/meshes hold separate caches.
- Multi-region propagation has no upper bound.
- Stale-on-error caching permits continuing to use entries past TTL.
- Delayed active responses can overwrite revoke tombstones.

## 18. Invalidation events and race conditions

A revoke event can arrive before or after an introspection response in flight on the network.

### Illustrative race

```mermaid
sequenceDiagram
    participant RS as Resource Server
    participant AS as Authorization Server
    participant EVT as Revocation Event Bus
    RS->>AS: Introspect token T
    AS-->>RS: active=true (delayed)
    AS->>EVT: Revoke token T, version 8
    EVT-->>RS: Revocation version 8
    Note over RS: Cache tombstone version 8
    RS->>RS: Delayed active response arrives
    Note over RS: Must not overwrite newer revoke version
```

### Fencing/version strategy

- AS attaches a version/sequence/revocation timestamp to the token/family or event stream if supported by the implementation.
- RS stores a tombstone/revocation version with an appropriate retention window.
- When an active response arrives, write only if it is not older than the version already seen.
- Invalidation events are authenticated, integrity-protected, and replay-safe.
- Event consumers are idempotent.
- Reconciliation detects event gaps.
- Hard TTL ceiling still applies during event bus outages.

If the AS does not provide monotonic versions or ordering guarantees, an explicitly designed equivalent mechanism is needed. Never fabricate local timestamps to assume system-wide ordering.

## 19. Negative caching: cache only verified inactive results

Negative caching can cut AS load when nonexistent or revoked tokens are sent repeatedly. However, it requires its own policy.

### May be cached

- AS returns HTTP 200 with valid JSON and active false.
- RS verifies the response belongs to the right AS profile/caller.
- Short, bounded negative TTL.
- Same key context as positive cache.
- AS contract guarantees inactive results do not turn active within the TTL, or accepts the false-negative window.

### Must never be cached as inactive

- Connect/read timeouts.
- DNS/TLS failures.
- AS HTTP 401 caused by RS credentials.
- AS HTTP 429/5xx.
- Malformed JSON/schema.
- Open circuit breaker.
- Cache backend errors.
- Unknown issuer/profile.

These are **unknown/dependency errors**, not inactive tokens.

### Negative TTL risks

A newly issued token may not yet have synced to an AS replica; an inactive response from replica lag can create a false negative. Long negative TTLs prolong rejection of active tokens. By default, negative caching may be omitted, or only a very short TTL used after evaluating consistency.

## 20. Unknown state: must never become positive or negative cache

Three outcomes to separate:

| Outcome | Verified verdict? | Cache? | Authentication |
|---|---|---|---|
| active true, valid schema/policy | Yes | Bounded positive TTL | May create principal |
| active false, valid response | Yes | Optional short negative TTL | Reject token |
| timeout/5xx/401 caller/protocol error | No | No | No principal on cache miss |

Do not:

- Timeout → cache inactive.
- Timeout → cache active to “maintain availability”.
- AS 401 → invalid user token.
- AS 503 → skip introspection.
- Malformed response → trust partially parsed fields.
- Open circuit → return anonymous principal yet permit protected routes.

### Cache hit when AS is unknown

A previously verified positive entry may be used while AS is down **only within the approved TTL/freshness policy**. This is a pre-defined availability/security trade-off decision. Never extend TTL or stale-while-error past the hard ceiling when AS is unavailable.

## 21. TTL jitter and cache stampede

Multiple entries created in one wave or sharing identical TTLs can expire simultaneously, sending a burst of introspections to the AS.

### TTL jitter

TTL can be randomly shortened by a small amount, e.g.:

```text
base_ttl = min(configured_max, exp_remaining, revoke_budget)
effective_ttl = base_ttl * random(0.80, 1.00)
```

Jitter here **only shortens TTL**, never adding time past the freshness ceiling. Never randomize in a way that lets an entry live longer than max.

### Singleflight/request coalescing

Concurrent requests missing the same key can wait together on one introspection request:

- Key must be HMAC fingerprint + trust context.
- Only one leader calls the AS per key within a process/coordination scope.
- Followers wait with a deadline.
- Results are published after strict validation.
- Leader failure creates no cached success.
- Follower timeouts do not use stale entries past TTL.
- Bound the number of in-flight keys and waiters.
- Do not hold locks long during AS calls when async coordination is possible.
- Distributed locks require leases/fencing and failure recovery; never assume simple Redis locks are always safe.

### When singleflight is not enough

Local singleflight only coalesces within one JVM. If multiple pods miss simultaneously, each pod still calls the AS. Distributed request coalescing can be used, yet lock/lease complexity may outweigh benefits; sometimes AS capacity/rate limits and short TTL jitter are better choices.

## 22. Cache refresh-ahead and stale-while-revalidate

Refresh-ahead can fetch fresh introspection before an entry expires to cut request latency. Yet validity boundaries must hold.

### Refresh-ahead

- Refresh only active entries before expiry when clear traffic/priority exists.
- Background refreshes have concurrency/rate limits.
- Old entries are used only up to original hard expiry.
- New responses pass the same strict validation.
- Revoke events/tombstones win over delayed active refreshes.
- Do not generate token metadata if the request is no longer valid per exp.
- Never refresh all keys simultaneously after a restart.

### Stale-while-revalidate

Allowing stale entries while AS is unavailable or refreshes are slow can improve availability, yet for revocation-sensitive access tokens it widens the acceptance window for revoked credentials.

Consider only if the security owner accepts **a quantified stale window**, with an absolute max-stale, risk-class restrictions, alerts, and audits. Never use unbounded stale-while-error. For admin/financial/high-risk operations, fail closed once the freshness deadline passes.

## 23. Cache eviction and memory sizing

Caches must be bounded. Otherwise, token spray or unique-token workloads can grow RS heap/Redis memory without limit.

### Estimating entry count

A simple model:

\[
N \approx \lambda_{\text{unique token}} \times TTL_{\text{effective}}
\]

With 300 unique tokens/s and an average 10-second TTL, steady state is roughly 3.000 entries before burst/headroom. This is an estimate; actual token issuance/reuse and eviction distributions vary.

### Estimating memory

\[
M \approx N \times (S_{\text{key}} + S_{\text{value}} + S_{\text{overhead}})
\]

- Include object headers, hash table/Redis metadata, allocator fragmentation, replication, and serialization.
- Use representative scope/audience/claim sizes.
- Measure actual retained heap and Redis memory; not just JSON bytes.
- Reserve headroom for bursts, deployment overlaps, and replicas.
- Set maximum entries/bytes and eviction policies.
- Monitor evictions, rejected writes, OOMs, GC pauses, and hit ratios.

### LRU or LFU?

- LRU fits when recency of reuse matters.
- LFU helps when hot tokens repeat steadily.
- TTL expiry remains the security boundary; eviction policy does not replace TTL.
- Early eviction only increases AS calls; it must never alter authorization.
- Do not cache negative/high-cardinality random tokens long enough for attackers to fill the cache.

## 24. Cache stampede, token spray, and admission control

An attacker can send many distinct opaque strings to force the RS to introspect the AS on every request. Caching does not help when every key is unique.

### Controls

- Request rate limits prior to introspection.
- Max token length and strict Bearer parsing.
- Per-RS/per-client AS quotas.
- Bounded in-flight introspection concurrency.
- Circuit breakers/bulkheads and short overall deadlines.
- Cache only after verified responses.
- Short negative caches only for verified inactive, if allowed by policy.
- Never create cache entries for timeouts/unknowns.
- Admission control for low-trust/anonymous sources.
- AS-side rate limiting and anomaly detection.
- Never log raw tokens when token spray is detected.

### Distinguishing token spray from normal traffic

Use bounded metrics like invalid-token outcome rates, unique fingerprint counts in restricted telemetry if approved, request rates by client/network class, and AS attempts/s. Never use raw tokens or fingerprints as Prometheus labels.


## 25. Cache outage: distinguish read failure and write failure

Cache backends can fail in many ways. Do not use a single catch-all fallback for every scenario.

| Scenario | Acceptable handling | What must not be done |
|---|---|---|
| Cache read timeout | Call AS directly if authn budget and AS bulkhead permit | Wait forever or fabricate active |
| Cache connection refused | Rate-limited direct AS fallback; if AS fails, no principal | Bypass AS validation |
| Cache write failure after valid AS active response | May use verified result for current request; do not cache | Turn write failure into invalid token |
| Cache read returns expired entry | Discard entry, re-introspect | Use stale entry |
| Cache deserialize/schema error | Evict/quarantine entry, revalidate with AS | Trust partially parsed fields |
| Cache cluster partition | Per regional policy; budgeted direct AS or fail closed | Serve stale beyond ceiling |
| Cache credentials/TLS error | Alert/security incident; controlled fallback | Disable TLS/ACL to keep running |

### Two distinct questions

1. **Is the cache available?** This is cache-backend availability.
2. **Is there verified token state?** This is an authentication decision.

Cache down does not make a token invalid, nor does it make a token active. If neither cache entry nor AS can be obtained, state is unknown and RS creates no principal.

## 26. AS outage on cache hit and cache miss

A verified positive cache hit can allow continuation within the approved freshness window. A cache miss needs the AS to determine state.

| AS state | Cache state | Outcome |
|---|---|---|
| Healthy | Fresh verified positive | Use cache, continue resource checks |
| Healthy | Miss | Introspect, validate, cache bounded result |
| Healthy | Expired | Re-introspect |
| Down | Fresh positive within policy | May use per approved availability policy |
| Down | Miss | Unknown, fail closed |
| Down | Expired positive | Do not use stale |
| Down | Verified inactive negative | Reject per negative-cache policy |
| Down | Unknown/error record | Do not use as verdict |

### Do not extend caches during outages

An anti-pattern is temporarily raising TTL or ignoring expiry when AS is down to keep availability. That eliminates the revoke SLO at the exact moment the system has the least visibility.

If business requires a degraded mode, define upfront:
- Which resources/actions are allowed.
- Absolute max stale age.
- Which scopes/tenants/clients apply.
- Who approves and audits.
- How it disables automatically past deadline.
- Which risks the security owner accepts.

The default for protected APIs is **fail closed on cache miss/expired when AS cannot verify**.

## 27. Multi-Resource Server: caches must not cross trust boundaries

A token can be used by multiple RSs if AS issues multi-audience tokens, yet metadata/authorization contexts must not be assumed identical.

### Example

- Orders RS introspection client may be allowed to see metadata A.
- Billing RS introspection client may receive metadata B.
- AS policy may filter claims per caller/resource.
- Orders tokens cannot implicitly be used at Billing.
- The same token string in two AS namespaces does not share meaning.

### Cache isolation

- Namespace by AS/issuer profile.
- Namespace by introspection client/RS profile if AS responses depend on caller.
- Attach resource/audience context when metadata or decisions depend on resource.
- Never share cache entries across environments (dev/staging/prod).
- Never share across tenants if AS policy partitions token state/metadata.
- Never let RS A's service account read RS B's cache namespace without approval.
- Version cache key/value schemas.

**One global Redis cluster can still host multiple namespaces**, but access controls, key prefixes, ACLs, and serializers must enforce isolation. A shared cluster does not mean shared trust.

## 28. Multi-tenant: separate token metadata and tenant authorization

A token can represent a user belonging to multiple tenants or a client of one tenant. Tenant context must be verified per contract.

### Two patterns

**Tenant-specific audience/resource:**
- Token audience/resource specifies the API or tenant-specific resource.
- Cache key/validation context must retain the exact resource.
- Tenant A's token cannot be used at tenant B.

**Shared API audience + tenant membership:**
- Shared token audience for the API.
- Tenant membership/entitlements are checked from AS metadata or authoritative domain sources.
- May require rechecking membership every request or using a separate domain cache with its own freshness SLO.
- Token introspection cache does not replace membership cache.

### Do not

- Take tenant from URL/header and treat it as the token's tenant.
- Cache a principal by subject and reuse across all tenants.
- Cache an allowed boolean for tenant A and reuse in tenant B.
- Omit tenant from keys when AS introspection results are caller/tenant-specific.
- Put high-cardinality raw tenant IDs into metric labels.

### Mandatory tests

Using the same token T_A:
- Request tenant A + valid ACL: allow if all policies pass.
- Request tenant B: deny.
- Cache hit in tenant A does not alter results in tenant B.
- Revoking tenant membership is enforced within the freshness SLO.
- Invalidating tenant A's cache does not wrongly delete/overwrite other tenants' metadata.

## 29. Multi-region: low latency does not imply good consistency

Global distributed caches can increase latency and suffer replication lag. Per-region local caches cut round-trips yet make invalidation harder.

### Options

| Topology | Advantages | Risks |
|---|---|---|
| One central cache region | Single place to manage state | Cross-region latency/availability |
| Independent cache per region | Low latency, fault isolation | Revoke event fan-out and state divergence |
| Global distributed cache | Shared keyspace | Replication consistency/partition complexity |
| Regional L1 + regional L2 | Local latency, bounded blast radius | Requires per-region invalidation/versioning |

### Decisions needed

- Where are AS revoke events published?
- How fast do events reach every region?
- During region partitions, which hard TTL ceiling applies?
- Can cache failover read stale replicas?
- How is clock skew measured across regions?
- Is there a global token family/version sequence?
- Is the revoke SLO measured per region or in aggregate?
- When a region loses connectivity, do high-risk routes fail closed?

Do not assume Redis replication or pub/sub provides global linearizability. Read the consistency/HA documentation of the specific engine and test real failovers.

## 30. Spring Security: where to place the cache?

In Spring Security Resource Server, opaque-token validation integrates via OpaqueTokenIntrospector. The original introspector can be wrapped with a decorator/cache adapter, or an application-managed implementation used.

### Suggested flow

```mermaid
flowchart TD
    FILTER["BearerTokenAuthenticationFilter"] --> INTROSPECTOR["Caching OpaqueTokenIntrospector"]
    INTROSPECTOR --> KEY["Build context-bound HMAC key"]
    KEY --> CACHE{"Cache lookup"}
    CACHE -- "fresh hit" --> PRINCIPAL["Rebuild immutable principal"]
    CACHE -- "miss" --> DELEGATE["Delegate to trusted AS introspector"]
    DELEGATE --> VALIDATE["Strict response and resource validation"]
    VALIDATE --> SNAPSHOT["Minimal immutable cache DTO"]
    SNAPSHOT --> STORE["Bounded TTL cache"]
    STORE --> PRINCIPAL
    PRINCIPAL --> AUTHZ["Spring authorization + domain ACL"]
```

### Key points to preserve

- Cache at the introspection layer, before building Authentication/principal for the request.
- Never cache SecurityContext, servlet requests, or shared mutable Authentication objects.
- Decorator calls delegate on miss and caches only after strict validation.
- Inactive token exceptions must not be caught together with dependency exceptions.
- Cache key is derived from token HMAC and trust context.
- Cache value is an immutable DTO/allowlisted attributes, not raw token.
- Authorities are mapped consistently and policy version is checked.
- Domain authorization still executes per request/object context.

### Spring API/version caveat

Class names, constructors, default HTTP clients, and DSLs vary by Spring Security version. Verify real APIs in your application's version. Do not assume the framework provides a distributed cache with exact TTL/revocation semantics out of the box for every deployment.

## 31. Pseudocode for Caching OpaqueTokenIntrospector

Illustrative local-cache decorator example. This is **pseudocode**; concurrency, TTL, metrics, exception mapping, immutable principals, and cache backends must be completed per application.

```java
final class CachingOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final Cache<CacheKey, CachedMetadata> cache;
    private final CacheKeyFactory keyFactory;
    private final Clock clock;

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        CacheKey key = keyFactory.from(token);

        CachedMetadata cached = cache.getIfPresent(key);
        if (cached != null && cached.isFresh(clock.instant())) {
            return cached.toPrincipal();
        }

        OAuth2AuthenticatedPrincipal principal =
            delegate.introspect(token);

        ValidatedMetadata metadata =
            validateAndSnapshot(principal, clock.instant());

        Duration ttl = calculateEffectiveTtl(metadata);
        if (!ttl.isZero() && !ttl.isNegative()) {
            cache.put(key, CachedMetadata.from(metadata, ttl));
        }

        return principal;
    }
}
```

### Gaps not solved by this pseudocode

- Spring exception types for inactive vs. AS dependency errors per version.
- Singleflight for concurrent misses.
- Cache key HMAC secret/version rotation.
- Multi-tenant/resource context.
- Atomic revoke tombstones/fencing.
- L1/L2 remaining TTL.
- Distributed serialization/schema.
- Cache read/write failure policy.
- Metrics/tracing redaction.
- Per-request sender proofs.

Do not copy pseudocode into production skipping these items. Especially never catch broad exceptions and return a fabricated principal.

## 32. Cache key factory: pseudocode

```java
CacheKey from(String rawToken) {
    byte[] fingerprint = hmacSha256(cacheKeySecret, rawToken);

    return new CacheKey(
        schemaVersion,
        asProfileId,
        introspectionClientProfile,
        resourceContext,
        keyVersion,
        base64UrlNoPadding(fingerprint)
    );
}
```

- HMAC secret comes from secret manager/KMS.
- rawToken exists only temporarily in memory to send to AS/compute HMAC; never log it.
- Fingerprints are not stored in metric labels.
- Key prefix includes version for rotation/migration.
- resourceContext is a server-side configured value, never taken directly from untrusted headers.
- If responses/decisions depend on tenant/policy, add corresponding context or separate the domain authorization cache.
- Never use raw subject as a key instead of token fingerprint.

## 33. Invalidation integration in a Spring application

If the AS provides revocation events, the application needs an adapter to process events and perform invalidation.

### Event contract to define

- Issuer/AS profile.
- Token reference or keyed fingerprint mappable to cache key.
- Token family/session reference if revoking by family.
- Event ID, version/sequence, effective time.
- Producer integrity/authentication.
- Replay protection and idempotency.
- Ordering guarantees/partition keys.
- Retry/dead-letter/reconciliation.
- Event retention and consumer lag SLO.

### Caution with raw tokens in events

Do not put raw bearer tokens onto the event bus unnecessarily. Use an AS internal token reference or a protected keyed fingerprint contract. The RS must know how to map the reference to a cache key without turning the event bus into a credential distribution channel.

### Without event support

TTL-only can still be used if the revoke SLO permits. If the SLO requires faster rejection than a feasible hard TTL, change the AS/RS architecture or remove positive caching on that route.


## 34. Observability: measuring cache and AS together

Looking only at API latency or cache hit ratio is insufficient. Full visibility of the authentication path is required:

| Metric | Meaning | Suggested bounded labels |
|---|---|---|
| Introspection cache requests | Total cache lookups | RS profile, cache tier |
| Cache hits | Fresh entries used | RS profile, tier |
| Cache misses | AS revalidation needed | RS profile, AS profile |
| Cache expired | Entry existed but exceeded TTL/exp | RS profile |
| Cache evictions | Entries evicted before expiry | Cache tier, reason |
| Cache read/write errors | Backend availability | Cache tier, error class |
| Introspection remote attempts | Actual AS calls, including retries | RS profile, AS profile, outcome |
| Logical token checks | Final result per validation | active/inactive/unknown |
| Introspection duration | Outbound latency to AS | AS profile, outcome |
| Cache lookup duration | Local/distributed latency | Tier |
| Effective TTL | Actual TTL on insert | TTL bucket, no token ID |
| Revoke-to-deny lag | Actual freshness | Bounded RS/region profile |
| Singleflight waiters | Coalescing pressure | RS profile |
| In-flight introspection | Concurrency of AS calls | AS profile |
| Cache memory/entries | Capacity and growth | Cache tier |
| Circuit/bulkhead state | Failure containment | AS profile |

### Separate logical checks and remote attempts

One logical check can trigger multiple remote attempts due to retries. A cache hit creates zero remote attempts. Dashboards need two separate denominators:

- Remote attempt error ratio = remote failed attempts / remote attempts.
- Logical unknown ratio = final unknown checks / logical checks.
- User-facing valid-request availability = valid test requests served / valid requests offered.

Do not use zero remote timeouts to conclude the AS is healthy if the circuit is open and no calls are being made.

### Illustrative metric names

```promql
sum by (rs, as_profile) (
  rate(oauth_introspection_remote_attempts_total[5m])
)

sum by (rs, cache_tier) (
  rate(oauth_introspection_cache_requests_total{result="hit"}[5m])
)

histogram_quantile(
  0.95,
  sum by (le, rs, as_profile) (
    rate(oauth_introspection_duration_seconds_bucket[5m])
  )
)
```

Metric names are custom examples, not claims that Spring Security emits them automatically. Histogram queries work only when buckets are properly instrumented/exported. Never create labels from tokens, fingerprints, subjects, emails, request IDs, or high-cardinality tenants.

## 35. Capacity planning: calculating AS QPS from cache misses

API RPS does not equal AS introspection RPS. Initial estimate:

\[
\lambda_{AS} \approx
\lambda_{API} \times k \times (1-H) \times A
\]

Where:

- \(\lambda_{API}\): protected API requests per second.
- \(k\): average logical token checks per request.
- \(H\): verified introspection cache hit ratio.
- \(A\): average remote attempts per cache miss, including retries.

### Example

Suppose:

- 2.000 protected API requests/s.
- 1,0 token check/request.
- 92% cache hit ratio.
- 1,1 attempts/miss retry amplification.

\[
2.000 \times 1,0 \times 0,08 \times 1,1 = 176
\]

The AS receives roughly 176 remote attempts/s in this steady-state profile. This is only an estimate; cold caches, unique tokens, expiry bursts, multiple RSs, and retries can push load higher.

### Capacity to calculate

- AS token lookup QPS and database/index latency.
- Cache read/write QPS and p95/p99.
- Cache memory by entry size and active unique-token count.
- RS HTTP connection pools, pending acquires, and in-flight attempts.
- Network RTT/TLS handshakes.
- Singleflight efficiency and duplicate misses across pods.
- Retry amplification and rate limits.
- Multi-region replication/invalidation traffic.
- Rolling deployment/cold-start bursts.
- Headroom when an RS/region fails over to the rest.

**Never increase positive TTL past the revoke SLO to reduce AS QPS.** Scale the AS, optimize lookups/indexes, improve cache topology, bound retries, and shape workloads instead.

## 36. Measuring cache effectiveness: hit ratio is not the sole goal

A high cache hit ratio can cut latency while harming revocation freshness if TTLs are long. A low hit ratio can be expected for unique-token workloads or strict freshness requirements.

### Measure simultaneously

- Hit ratio by token reuse profile and cache tier.
- AS remote attempts/s and AS p95/p99.
- End-to-end authentication latency.
- Cache memory/evictions.
- Max revocation-to-deny lag.
- Valid-request availability during AS outages.
- Unknown outcomes and cache errors.
- Unauthorized successes/side effects.
- Cross-tenant/resource isolation.
- Cost per verified request.

### Comparison example

| Configuration | Hit ratio | API auth p95 | AS attempts/s | Revoke-to-deny | Conclusion |
|---|---:|---:|---:|---:|---|
| A: no-cache | 0% | 55 ms | 2.000 | Per AS propagation | Higher freshness, heavy AS load |
| B: local TTL 5s | 80% | 14 ms | 400 | Up to ~TTL + propagation | Can meet 10s SLO if propagation fits budget |
| C: Redis TTL 60s | 95% | 22 ms | 100 | Could approach 60s + propagation | Fails 10s revoke SLO without invalidation |
| D: L1+L2 event invalidation | 94% | 8 ms | 120 | Per event delivery + hard TTL | Complex; must prove event reliability |

Numbers are simulated to illustrate tradeoffs, not benchmarks. Do not pick C solely for the highest hit ratio if security freshness requires 10 seconds.

## 37. Test matrix for cache correctness

| # | Scenario | Expected |
|---:|---|---|
| 1 | Fresh positive cache hit | No AS call, resource checks still run |
| 2 | Cold miss + AS active true | Strict validation, bounded positive entry |
| 3 | AS active false | Deny, optional short negative entry |
| 4 | AS timeout + miss | Unknown, no principal, no cache |
| 5 | AS HTTP 401 caller credential | Caller/config error, no negative cache |
| 6 | AS HTTP 429 | Rate-limited unknown, bounded retry policy |
| 7 | AS HTTP 5xx | Unknown, no principal on miss |
| 8 | Malformed JSON | Protocol error, no cache |
| 9 | Active response missing required audience | Deny, no positive cache |
| 10 | Exp exactly now | Expired, no cache |
| 11 | Exp remaining shorter than configured TTL | TTL capped to remaining expiry |
| 12 | Clock skew at expiry boundary | Safety margin enforced |
| 13 | TTL-only revoke | Deny within configured freshness ceiling |
| 14 | Revoke event invalidates L1 and L2 | No later cache hit |
| 15 | Event arrives before delayed active response | Stale response cannot overwrite tombstone |
| 16 | Duplicate revoke event | Idempotent invalidation |
| 17 | Event gap/consumer lag | Alert/reconcile; TTL ceiling remains |
| 18 | Cache read timeout | AS direct fallback only within budget |
| 19 | Cache write failure after active AS result | Current verified request can proceed by policy; no cache |
| 20 | Cache deserialize error | Evict/revalidate, never partial trust |
| 21 | Redis outage + fresh local L1 | Use only within approved L1 TTL |
| 22 | Redis outage + L1 miss | AS direct fallback or fail closed |
| 23 | AS outage + fresh verified cache | Use within hard TTL if policy permits |
| 24 | AS outage + expired cache | Fail closed |
| 25 | L2 hit promoted to L1 | Preserve remaining TTL; do not reset |
| 26 | L1 invalidation event lost | Hard TTL still bounds stale state |
| 27 | Same token, two AS profiles | Separate keys |
| 28 | Same token, two RS client identities | Separate unless contract explicitly equivalent |
| 29 | Same token, two audiences | Correct resource context enforced |
| 30 | Same token, tenant A then tenant B | Deny B if not authorized |
| 31 | Singleflight same key, 100 callers | Remote calls bounded; followers deadline-bound |
| 32 | Singleflight leader fails | No fabricated success |
| 33 | High-cardinality random tokens | Memory/in-flight/AS calls bounded |
| 34 | Cache eviction before TTL | Re-introspect, no authorization change |
| 35 | HMAC key rotation | No cross-version collision/trust confusion |
| 36 | Cache schema rolling upgrade | Unknown schema rejected/revalidated |
| 37 | DPoP proof replay with cache hit | Deny replay |
| 38 | mTLS certificate mismatch with cache hit | Deny sender binding |
| 39 | Tenant membership revoked while token cache hit | Domain freshness policy denies |
| 40 | Metrics/logs during token spray | No raw token/fingerprint label or log |

### Key test assertions

- Check not only status codes; check principals, authorities, AS call counts, and business side effects.
- Cache hits must never skip method security, tenant ACLs, or sender proofs.
- Cache outages must never create active principals.
- Expected inactive must not be miscounted as timeout.
- Timeouts must not be cached as inactive.
- Revocation races require concurrency tests, not only sequential tests.

## 38. Load, soak, and chaos tests for caches

### Load profiles

1. Warm cache, hot-token reuse.
2. Cold cache, unique tokens.
3. Mixed hot/cold per realistic distribution.
4. Token expiry bursts.
5. Rolling restarts making L1 cold.
6. Cache cluster failovers.
7. AS slow/timeout/429/5xx.
8. Revocation event bursts.
9. Multi-RS aggregate traffic.
10. High-cardinality invalid token spray in an authorized test environment.

### Soak

- Do cache memory/entry counts stay bounded?
- Are evictions stable or climbing continuously?
- Do Redis connection pools show leaks/pending growth?
- Does local caching cause GC pauses?
- Does invalidation consumer lag accumulate?
- Do HMAC key rotations/schema deployments cause cold bursts?
- Does max revocation-to-deny lag stay within SLO?
- Does AS QPS remain stable across multiple TTL cycles?

### Chaos

- Drop cache network packets.
- Delay invalidation events.
- Restart Redis primary/replica per test plan.
- Delay AS responses.
- Partition a region.
- Reorder/deliver duplicate revocation events.
- Expire an HMAC key version in a controlled rotation.
- Inject malformed cache payloads.

Never execute chaos/token spray against production or unauthorized endpoints. Use synthetic tokens, approved targets, and hard stop conditions.

## 39. Decision matrix: choosing caching by risk profile

| Condition | No-cache | Local | Distributed | Hybrid |
|---|---|---|---|---|
| Very tight revocation SLO | **Fits if AS has capacity** | Only very short TTL/reliable events | Needs strong invalidation | Needs strong invalidation on both L1/L2 |
| One RS instance | Possible | **Usually simplest** | May be overkill | Usually unnecessary |
| Many RS pods | High AS QPS | Each pod duplicates | **Shares entries** | Shares + fast L1 |
| Very low latency | Depends on AS RTT | **Very good** | Cache network hop | **Best if events are stable** |
| Limited AS capacity | Unsuitable if every request | Cuts load per pod | **Cuts duplicates across pods** | Can cut further |
| Multi-region | Revalidate via AS | Per-region local cache | Must understand replication | Most complex |
| Low ops maturity | Simple caching, heavy AS dependency | **Less ops burden** | Cluster ops require expertise | Complex ops |
| No cache invalidation | Clear freshness via AS | TTL hard ceiling | TTL hard ceiling | L1/L2 TTL hard ceiling |

### How to decide

1. Lock in revoke-to-deny SLO and risk classes.
2. Measure AS latency/capacity uncached.
3. Measure actual token reuse/hit ratio.
4. Calculate memory/AS QPS with candidate TTLs.
5. Pick the smallest topology meeting the SLO and capacity.
6. Test outages, invalidation, cross-context isolation, and cold starts.
7. Increase complexity only when data proves it is necessary.


## 40. Anti-patterns in choosing and operating caches

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Choosing TTL just to hit a hit ratio | Revoked tokens still accepted | TTL per exp/revoke/policy freshness |
| Caching raw tokens as keys | Credentials appear in Redis tooling/dumps | Keyed HMAC fingerprint |
| Keying only by subject | Different scopes/audiences/tokens merged | Key by token fingerprint + trust context |
| Caching active true infinitely | Tokens never revalidate | Hard TTL and exp ceiling |
| Caching timeouts as inactive | AS outage causes false negatives | Unknown is its own outcome, uncached |
| Caching timeouts as active | Fail-open authentication | No principal on cache miss/AS unknown |
| Caching full Authentication/SecurityContext | Mutable state/cross-request leakage | Cache immutable metadata DTO |
| Caching global authorization boolean | Cross-tenant/object privilege leak | Separate authorization cache with full context key |
| Resetting TTL on L2→L1 | Stale window exceeds policy | Copy remaining TTL |
| Invalidating only Redis, forgetting L1 | Pods keep serving stale positives | Invalidate all tiers + TTL ceiling |
| Treating pub/sub as durable | Lost events go undetected | Durable streams/reconciliation if needed |
| Unbounded stale-while-error | Revoked tokens keep being accepted | Absolute max stale or fail closed |
| Negative-caching timeouts | AS recovery still denies tokens | Cache only verified inactive |
| Caching every random token | Memory/AS pressure via token spray | Admission control, bounded cache |
| Plain Base64 token as key | Reversible back to raw credential | HMAC, no reversible encoding |
| Logging cache keys/fingerprints | Correlation/privacy/cardinality leak | Do not log keys; bounded metrics |
| Sharing one global cache across all RSs | Cross-issuer/RS metadata confusion | Namespace/ACL/profile isolation |
| Not testing cold starts | AS bursts after deployments | Cold-cache load tests |
| Skipping sender proofs on cache hits | DPoP/mTLS binding bypass | Verify proof per request |
| Cache hits skipping tenant ACLs | Cross-tenant access | Domain authorization still runs |

## 41. Case study A — 5-minute TTL causes 15-second revoke SLO failure

**Simulated context:** API p95 dropped sharply after adding a Redis cache with a 5-minute positive TTL. A token was revoked, yet an RS kept accepting cached active metadata.

### Why

TTL was chosen for latency/AS QPS, not the revoke-to-deny requirement. Invalidation events did not exist or did not reach all pods/regions.

### Resolution

1. Set hard positive TTL not exceeding remaining revoke SLO after propagation budget.
2. If longer TTLs are needed, deploy authenticated invalidation with delivery/ordering/reconciliation.
3. Keep a TTL hard ceiling even with events.
4. Test revocation while requests and introspection responses are in flight.
5. Measure max revoke-to-deny at every RS/region.
6. Check gateways/meshes/other local caches outside Redis.

**Lesson:** Good cache hit ratios and p95s do not prove revocation correctness.

## 42. Case study B — Redis keys contain raw opaque tokens

**Simulated context:** A team used raw tokens as Redis keys for simplicity. During an incident, an operator ran key scans/slowlogs/debug dumps and tokens appeared in the output.

### Why

Cache keys frequently surface in CLIs, diagnostics, monitoring, support screenshots, and backups. Opaque tokens remain bearer credentials.

### Resolution

- Replace key derivation with HMAC-SHA-256 using a dedicated secret.
- Add a key version prefix.
- Delete/expire old raw-token keys per incident/data policy.
- Rotate/revoke tokens if credentials might have been read.
- Restrict Redis ACLs/commands and key listing.
- Canary scan Redis diagnostics and logs with synthetic tokens.
- Never log fingerprints as metric labels.

**Lesson:** Keys are data too; never assume cache keys stay secret.

## 43. Case study C — Multi-tenant cache collision enables privilege misuse

**Simulated context:** An application used a cache key by subject only. A user belonged to tenants A and B, yet an authority cache entry from A was reused in B.

### Root cause

The cache mixed identity, token metadata, and tenant authorization. Same subject does not mean same token, audience, tenant, or policy.

### Resolution

- Use token fingerprint + AS/RS/resource context for introspection metadata.
- Tenant membership/ACLs belong in a separate cache with its own key/freshness contract.
- Route tenant is only requested context, not an identity source.
- Never reuse boolean allows across tenants.
- Test the same token in A/B across cache misses and hits.
- Verify DB queries/row-level security include tenant predicates.

**Lesson:** Cache isolation is part of authorization security.

## 44. Case study D — Cache timeouts recorded as inactive

**Simulated context:** An adapter caught all cache/AS exceptions and stored negative entries. When Redis or the AS blipped, active tokens were rejected for the entire negative TTL.

### Root cause

The implementation lumped cache backend failures, AS timeouts, malformed responses, and AS active false into a single exception path.

### Resolution

- Separate verified inactive from unknown/dependency errors.
- Negative-cache only HTTP 200 responses with active false and valid schema.
- Never cache read/write cache failures or AS timeouts.
- Provide bounded direct AS fallback on cache read errors when deadline remains.
- Measure cache_error, AS_error, inactive, and unknown separately.
- Test AS recovery after outages so active tokens are re-verified.

**Lesson:** Inactive is a verdict; timeout is unknown. The two states cannot be shared.

## 45. Case study E — L1 local cache misses revoke events

**Simulated context:** Redis L2 was invalidated properly, yet one pod held an L1 active entry for 20 more seconds. The team assumed pub/sub meant instant revocation.

### Root cause

The L1 invalidation subscriber disconnected or rolling deployments dropped events. There was no reconciliation; L1 TTL exceeded the revoke SLO.

### Resolution

- L1 TTL shorter than the hard revoke freshness ceiling.
- Event consumers support reconnect/replay/reconciliation.
- Invalidation events are idempotent, authenticated, and versioned.
- L1 entries must not reset TTL when refilled from L2.
- Monitor consumer lag/disconnects and stale entry counts.
- Test pod partitions, restarts, and missed-event recovery.

**Lesson:** Event invalidation optimizes freshness; hard TTL is the final bound when events fail.

## 46. Runbook when caches or introspection fail

### Scenario A — Cache hit ratio drops suddenly

1. Check deployments/restarts/cold-starts and cache evictions.
2. Check token issuance/reuse distribution.
3. Check key schema/HMAC key version rotation.
4. Check cache TTL/exp boundaries and policy revisions.
5. Check Redis connectivity, latency, memory, and evictions.
6. Check singleflight/coalescing and request concurrency.
7. Check AS attempts/s, pending pools, 429/5xx.
8. Shed cohorts/load if AS exceeds capacity.
9. Never raise TTL past the revoke SLO to mask hit ratio.
10. Never enable stale fallbacks outside policy.

### Scenario B — Revoked tokens are still accepted

- Identify effective revoke time and last RS accept/deny time.
- Check L1, L2, gateway, mesh, and authorization caches.
- Check event delivery, ordering, consumer lag, and tombstones.
- Check whether delayed active introspection responses are reinserting cache entries.
- Check whether TTL resets on L2→L1 promotion.
- Check token families/descendant tokens and multiple regions.
- Hold/roll back rollout; stop high-risk routes if freshness SLO fails.
- Revoke/invalidate per incident plan.
- Add concurrency regression tests.
- Resume only after proving max revoke-to-deny meets SLO.

### Scenario C — Redis outage

1. Distinguish cache read vs. write errors.
2. Check whether local L1 entries are still fresh.
3. On L1 miss, call AS directly only within budget/bulkhead/quota.
4. If AS cannot verify, fail closed.
5. Rate-limit direct fallback to avoid AS overload.
6. Never serve stale entries past hard TTL.
7. Never disable Redis ACLs/TLS as a quick fix.
8. Monitor AS QPS, circuits, unknown logical checks, and valid-request availability.
9. Restore cache cluster and verify schema.
10. Never warm caches from raw tokens/log dumps.

### Scenario D — Cache key/serializer deployment failure

- Identify schema/key versions per RS release.
- Never deserialize unrecognized payloads.
- Evict/quarantine malformed entries.
- Fall back directly to AS within budget or fail closed.
- Never partially parse and trust active/audience.
- Roll back to compatible code/config while retaining still-needed key versions.
- Measure cold-start AS QPS and cache miss bursts.
- Check whether HMAC key rotation shifted the keyspace.
- Canary test both old/new schemas.
- Confirm no raw tokens in diagnostics.

### Scenario E — AS outage with valid positive cache

- Use previously verified entries only within the approved freshness window.
- Never extend TTL or turn on new stale-while-error.
- Fail closed on cache misses/expired entries.
- High-risk operations may still require revalidation despite fresh entries.
- Alert on AS dependency and logical unknown outcomes.
- When AS recovers, revalidate at a controlled rate to prevent thundering herds.
- Do not flush the entire cache simultaneously if it triggers an AS burst.
- Confirm backlogged invalidation events are replayed/reconciled.


## 47. Production checklist when choosing caching

### Security requirements and contracts

- [ ] Revoke-to-deny SLO approved by security owner.
- [ ] Max access-token lifetime and explicit exp contract defined.
- [ ] Known which metadata AS returns; required fields validated.
- [ ] Active false distinguished from timeouts/AS caller 401/429/5xx/malformed.
- [ ] Resource/audience, issuer, client, scope, and tenant contexts defined.
- [ ] Sender-bound mTLS/DPoP proofs still verified per request when used.
- [ ] Domain/object authorization not replaced by token cache hits.
- [ ] Caching cannot make authorization decisions stale beyond policy.

### Cache architecture

- [ ] No-cache, local, distributed, and hybrid compared with metrics.
- [ ] Cache tier selected per topology, latency, AS capacity, and ops maturity.
- [ ] Cache stores only minimal verified metadata.
- [ ] No raw tokens in keys/values/logs.
- [ ] Cache keys include HMAC fingerprints and AS/RS/resource trust contexts.
- [ ] Dedicated, versioned HMAC keys stored in secret manager/KMS.
- [ ] Cache namespaces/ACLs separate environments, RS profiles, and trust domains.
- [ ] Cache values are immutable, schema-versioned, bounded, and strictly serialized.
- [ ] Cache max size/memory/eviction are sized and monitored.
- [ ] Local/distributed/hybrid TTLs do not reset on entry promotion.

### TTL, invalidation, and failures

- [ ] Positive TTL equals min(config max, exp remaining, revoke freshness, policy freshness).
- [ ] Missing/untrusted exp handled per explicit contract.
- [ ] Clock skew/safety margin defined; never extends past exp.
- [ ] Negative cache used only for verified inactive with short TTL if approved.
- [ ] Timeouts/AS errors/cache errors never cached as active or inactive.
- [ ] Unknown state on cache miss creates no principal.
- [ ] Revocation events are authenticated, idempotent, replay-safe, with ordering/reconciliation.
- [ ] Delayed active responses cannot overwrite newer tombstones/versions.
- [ ] TTL remains hard ceiling when invalidation channel is down.
- [ ] Both L1 and L2 invalidated; L1 TTL never exceeds L2 remaining TTL.
- [ ] Stale-while-error never exceeds approved max-stale.
- [ ] Cache outages have bounded direct AS fallback or fail closed.
- [ ] Circuits/bulkheads/retry budgets protect AS from fallback storms.

### Performance and observability

- [ ] Cache hit/miss/expired/eviction/read/write errors measured.
- [ ] Logical checks measured separately from remote attempts/retries.
- [ ] AS QPS/p95/p99, cache latency, and API authn latency measured.
- [ ] Revoke-to-deny max lag measured per RS/region.
- [ ] Cache memory, entry counts, pool pending, and in-flight measured.
- [ ] Bounded metric labels; no tokens/fingerprints/subs/emails/request IDs.
- [ ] No logging of cache keys/HMAC fingerprints or raw introspection bodies.
- [ ] Dashboards/alerts exist for event lag, open circuits, and unknown outcomes.
- [ ] Capacity headroom exists for cold starts, token spray, and multi-RS load.

### Testing and operations

- [ ] Fresh hits, misses, expiry, inactive, and unknown tested.
- [ ] Revocation races and L1/L2 invalidation tested.
- [ ] Cache backend outages, AS outages, and recovery tested.
- [ ] HMAC key rotation/schema rolling upgrades tested.
- [ ] Singleflight, stampedes, evictions, and high-cardinality tokens tested.
- [ ] Cross-AS/RS/audience/tenant isolation tested.
- [ ] DPoP/mTLS proofs on cache hits tested.
- [ ] No unauthorized side effects when AS/cache is unknown tested.
- [ ] Synthetic token canaries exist for logs/traces/metrics.
- [ ] Runbooks, rollbacks, owners, and security release gates exist.
- [ ] Cold/warm/soak/spike/chaos measured in an approved environment.
- [ ] Evidence exists that cache TTL does not violate revoke SLO.

## 48. 30 self-check questions

**1. Why does opaque-token introspection often use caching?**

To reduce remote AS calls, network latency, and AS load when tokens are reused repeatedly; caches must uphold freshness policies.

**2. Does a cache hit mean the request is permitted?**

No. It only supplies verified token metadata; audience, scope, tenant, sender proof, and object ACLs must still be verified.

**3. When is no-cache a valid choice?**

When revoke freshness is very tight, AS has ample capacity/availability, and per-request revalidation outweighs latency/throughput.

**4. What are the advantages of local caching?**

Fast lookups, no cache network hop, simple operations; in return, entries are not shared across pods and invalidation is harder.

**5. What are the benefits of distributed caching?**

Multiple RS instances share entries and invalidation/visibility; in return, it adds network dependency, serialization, and cluster operations.

**6. Which invariants must hybrid L1/L2 uphold?**

L1 TTL never exceeds L2 remaining TTL; both tiers must be invalidated; TTL does not reset on promotion.

**7. How does metadata caching differ from authorization decision caching?**

Metadata caches hold introspection results; authorization caches hold decisions by resource/action/tenant/ACL with their own freshness contracts.

**8. How should positive TTL be calculated?**

Take the minimum of configured max TTL, remaining token exp, revoke-freshness budget, and policy-freshness budget.

**9. If a token has 5 minutes left but the revoke SLO is 10 seconds, what is the max TTL?**

No more than 10 seconds unless reliable invalidation delivers faster freshness; a hard ceiling must still be defined.

**10. What if the AS does not return exp?**

Require a contract update or do not cache/accept the profile if the validity window cannot be proven; if policy allows, use a very short hard maximum.

**11. Why must TTL not reset when promoting L2 to L1?**

L1 could keep active state longer than L2's remaining freshness, breaching exp/revoke ceilings.

**12. Is a cache key by subject alone valid?**

No. The same subject can hold multiple tokens with different scopes, audiences, clients, and expiries.

**13. Why are HMAC fingerprints better than raw token keys?**

Raw tokens stay out of Redis key diagnostics; HMAC with a dedicated secret resists dictionary computation from cache dumps, though fingerprints remain pseudonymous.

**14. Is Base64-encoding a token considered redaction?**

No. Base64 is reversible encoding; anyone reading it can decode the token back.

**15. Should full Authentication or SecurityContext be cached?**

Not by default. Cache immutable verified metadata DTOs; Authentication/SecurityContext are bound to request contexts and may contain sensitive state.

**16. How does active false differ from a timeout?**

active false is a valid verdict from the AS; a timeout is an unknown dependency state. Only inactive may be negative-cached per policy.

**17. Should AS HTTP 401/429/503 be negative-cached?**

No. These are caller/dependency/rate-limit errors, not verified inactive tokens.

**18. What happens when the AS is down and a cache hit is still fresh?**

It can be used within the approved TTL/freshness policy; it must never serve stale past the hard ceiling.

**19. What happens when the AS is down and a cache miss occurs?**

There is no verified state; fail closed, no principal.

**20. What problem does singleflight solve?**

Coalesces concurrent misses for the same key into one remote introspection call within a coordination scope, curbing stampedes.

**21. Does local singleflight coalesce across pods?**

No. It is intra-process only; cross-pod coordination needs other mechanisms or accepts duplicate calls.

**22. Which direction must TTL jitter go?**

It may shorten TTL to spread expirations; it must never add time past max TTL/revoke/exp.

**23. Why does event invalidation need fencing/versioning?**

So delayed active introspection responses do not overwrite newer revocation events.

**24. When pub/sub events are lost, what does the system fall back on?**

Hard TTL ceilings, event lag monitoring, and durable replay/reconciliation if high freshness is required.

**25. May a cache outage bypass AS validation?**

No. Call AS directly within bounded budgets; if AS cannot verify, fail closed.

**26. Why not share a global cache across all RSs?**

AS responses/caller permissions/resource audiences may differ; isolate namespaces and ACLs by trust context.

**27. Is a tenant membership cache identical to an introspection cache?**

No. Membership/ACLs are domain state changing independently of token validity, needing separate keys and freshness.

**28. Can DPoP proofs be skipped on introspection cache hits?**

No. Proofs bind the current request and must be verified on every request.

**29. Which metrics must be separated?**

Cache hits/misses, logical checks, remote attempts/retries, unknown outcomes, AS latency/errors, revoke lag, and cache backend errors.

**30. What are the criteria for adopting caching in production?**

Cache topology meets latency/capacity, key isolation is sound, TTL/invalidation meets the revoke SLO, outages fail closed, no cross-tenant access occurs, and tests/observability prove the behavior.

## Takeaways

**Choosing caching for opaque tokens is choosing a freshness contract.** No-cache reduces RS state yet raises AS QPS/latency; local caches are fast and simple yet pods keep separate state; distributed caches share entries yet add network/cluster dependencies; hybrid L1/L2 is faster yet complicates invalidation. Pick the smallest topology meeting the revoke SLO, capacity, latency, and operations.

**Caches store only verified introspection results with context and bounded TTL.** Positive TTL never exceeds configured maximum, token expiration, revoke freshness, and policy freshness. Keys must distinguish AS/RS/resource/audience/tenant contexts and use HMAC fingerprints instead of raw tokens. Negative caching applies only to verified inactive; timeouts, HTTP 401 caller, 429/5xx, malformed responses, and cache errors are unknown and must never become active or inactive.

**A cache hit is not authorization.** The RS still checks audience, scope, tenant, owner/ACL, and current sender proof. Revocation events require authentication, ordering, idempotency, replay protection, fencing, and reconciliation; TTL remains the hard ceiling. When cache misses/expires and AS cannot verify, fail closed. Evaluate caches by latency, AS attempts, memory, revocation lag, and security correctness simultaneously.

### References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection metadata, active state, caller authorization, and caching considerations.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer credential handling and token protection.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint semantics.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): token audience, replay, and OAuth security recommendations.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restriction.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS-bound tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained proof validation.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): OpaqueTokenIntrospector and resource-server integration.
- [Spring Security — Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/index.html): request/method authorization.
- [Caffeine Cache](https://github.com/ben-manes/caffeine/wiki): local bounded cache, eviction, and expiration.
- [Redis Documentation](https://redis.io/docs/latest/): distributed cache, persistence, ACL, eviction, and cluster operations.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): latency distributions and aggregation.
- [Micrometer — Cache Instrumentation](https://docs.micrometer.io/micrometer/reference/reference/cache.html): cache metrics integration.
- [OWASP Caching](https://cheatsheetseries.owasp.org/cheatsheets/): general application security guidance; apply cache-specific controls in conjunction with OAuth standards.

**Technical note:** Sizing formulas, TTL values, sample cache keys, Java pseudocode, metric names, and topologies in this lesson are examples, not production benchmarks/configurations already run. Verify actual cache APIs/serializers, Spring Security versions, AS response contracts, event consistency, Redis/Caffeine behavior, and deployment topologies. The lesson completes **drafting STEP 4 content**; it does not replace **STEP 6 specialist Content QA**.
