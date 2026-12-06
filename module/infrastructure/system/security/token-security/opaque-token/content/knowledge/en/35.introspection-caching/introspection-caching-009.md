# Cache Stampede

> **Chapter:** Introspection caching  
> **Lesson:** Cache stampede  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Objective:** Identify and prevent **cache stampede (thundering herd)** when multiple concurrent requests need to check the **same opaque access token** whose cached introspection result does not exist, has been evicted, or has just expired its TTL. Understand **single-flight/request coalescing**, cache keys by token and trust context, TTL capped by expiration/revocation budget, jitter, negative caching, multi-replica caching, Redis distributed lease, preload/refresh, and interactions with **Bulkhead, Timeout, Rate Limiter, Circuit Breaker**. Practice a Spring Security **OpaqueTokenIntrospector** decorator using Caffeine, concurrency testing, AS outage, and the **fail closed** principle; distinguish token errors from temporary verification errors and do not bypass audience/scope/sender proof.

## 1. What is a cache stampede?

A **cache stampede** is the phenomenon where a large number of concurrent requests simultaneously detect that a cache entry is missing or has just expired, and then **call the upstream source system all at once** to recompute/re-fetch the same result.

In the opaque access token model:

- **Resource Server (RS)** receives an HTTP request with an access token.
- RS checks the cache for a verified introspection result.
- On a cache miss, RS usually must send an HTTPS request to the **Authorization Server (AS)** via the introspection endpoint per **RFC 7662**.
- When many requests use the **same token** and the corresponding entry is absent, all of them may call the AS together, even though a single authoritative result can serve many requests within the allowed freshness budget.

Example:

~~~text
100 requests đồng thời, cùng mang Token T
       |
       +--> cache miss T --> AS call #1
       +--> cache miss T --> AS call #2
       +--> cache miss T --> AS call #3
       ...
       +--> cache miss T --> AS call #100
~~~

If 100 calls check the same token sharing the same context, this is **duplicate work**. The **single-flight** technique allows one request to act as the **leader** calling the AS, while other requests act as **followers** waiting together for the verified result:

~~~text
100 requests, cùng Token T
       |
       +--> one in-flight validation for key(T)
                |
                +--> AS introspection 1 call
                |
                +--> verified principal/result
                |
                +--> all waiting requests get result (if still valid)
~~~

**However, the same token can only share a result when the requests belong to the same verification context**: the right AS/issuer, introspection caller, resource audience, policy version, and expiration. Sharing across the wrong context is a security flaw, not an optimization.

### 1.1. Cache stampede differs from a normal cache miss

- **Normal cache miss:** One request misses the cache, calls the AS, and stores the result.
- **Cache stampede:** Many requests miss the same entry **concurrently**, generating many equivalent AS calls.
- **Cache expiry wave:** Many hot entries expire their TTL together, causing a wave of keys to miss within a short window.
- **Random-token flood:** Many **different** tokens, each creating a new key; per-key single-flight **cannot coalesce** these calls.

### 1.2. Why does introspection carry special risk?

Introspection sits on the **critical path of authentication**. If the AS is slow:

1. Increases API latency even before the controller runs.
2. Holds Servlet worker threads and HTTP client connections.
3. Triggers retries or opens the circuit breaker.
4. When multiple replicas cache miss simultaneously, total AS load surges sharply.
5. If errors are handled incorrectly, it can cause **authentication bypass** or prolong acceptance of a revoked token.

Therefore, **stampede prevention must go hand in hand with token security policy**, and must not be treated as a pure cache optimization.

## 2. OAuth context: how is an opaque token verified?

Client request:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

RS extracts the raw token using a Bearer token filter/resolver. With Spring Security Servlet, the introspector receives this token string:

~~~java
OAuth2AuthenticatedPrincipal introspect(String token);
~~~

A standard introspector typically calls the AS:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <RS_INTROSPECTION_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

The AS may respond:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "sub": "user-42",
  "client_id": "orders-web",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

If the token is not active for the caller context, the AS usually returns:

~~~json
{"active": false}
~~~

### 2.1. Do not confuse the access token and the RS caller credential

- **Access token** is the bearer credential the Client uses when calling the Resource API.
- **RS introspection caller credential** is the secret or authentication method RS uses when querying the AS.

A cache stampede can increase the AS authentication workload for the RS caller, not only the token lookup cost.

### 2.2. What should be cached?

You can cache:

- **Verified introspection metadata**: active, aud, exp, scope, sub, client_id, token class, confirmation metadata.
- **Verified principal** created by OpaqueTokenIntrospector, including mapped authorities.
- A dedicated **validated token state** designed for policy checks on every request.

Do not cache the raw HTTP response while skipping parsing/validation. Do not store an **AS timeout** as an active=true response.

### 2.3. Authentication does not stop at active=true

RS must also ensure:

- The token class is an allowed access token.
- The AS/issuer and introspection caller are trusted.
- The audience matches **orders-api** or the AS has enforced it per the contract.
- The token is not expired and not revoked within the freshness window.
- The scope matches the operation.
- Tenant/ownership/domain access is checked.
- DPoP/mTLS sender proof is enforced if the token is sender-constrained.

**A cache hit must not skip checks that still depend on the current request.**

## 3. Four common causes that trigger a stampede

| Cause | Example in opaque introspection | Coalescing capability |
|---|---|---|
| **Cold start** | New RS deployment, empty Caffeine | Yes, misses with the same key in one instance |
| **Synchronized expiration** | Many entries cached with the same fixed 30 s TTL | Yes per key; jitter can spread out the wave |
| **Cache eviction** | Cache too small, hot token gets evicted | Yes, but admission/capacity needs tuning |
| **Multi-replica cache misses** | 20 replicas each with its own local cache | Local single-flight reduces within a replica, not across replicas |
| **Cache reset/deployment** | Rollout causes all replicas to lose entries simultaneously | Coordinate rollout, cache topology, and rate budget |
| **Burst requests with one service token** | Batch job uses the same access token for many calls | Single-flight is very effective |
| **Attack with unique tokens** | 100,000 different fake token strings | No; requires rate limiter/bulkhead/AS quota |
| **AS latency spike** | 30 ms becomes 2 s, many requests pile up | Same-key coalescing + bounded concurrency |

### 3.1. Hot service token

Especially common in **machine-to-machine**: many workers share one access token from a client_credentials grant and call the API concurrently. When that token's cache entry expires, most workers can produce the same introspection miss.

### 3.2. User/browser traffic

Each user usually has their own token, but parallel HTTP requests from a single SPA can still use the same token. A page loading multiple resources at once causes local cache misses on the same key.

### 3.3. Deploy and rolling restart

When all replicas restart at the same time, local caches are empty and the AS is hit with a sudden spike of token verification requests. Rolling deployments help spread the load, but do not replace single-flight or AS quota.

### 3.4. Policy updates

When incrementing **mapping_policy_version** changes cache keys, all entries under the new version miss. If deployed simultaneously, this creates a cache cold wave. A rollout/rate budget and recovery capability are needed without reusing old permissions beyond the freshness budget.

## 4. Stampede diagram: without protection and with single-flight

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Request A
    participant B as Request B
    participant C as Request C
    participant K as Introspection Cache
    participant S as Authorization Server

    Note over A,C: Không có single-flight
    par A
      A->>K: Lookup token T
      K-->>A: MISS
      A->>S: introspect(T)
    and B
      B->>K: Lookup token T
      K-->>B: MISS
      B->>S: introspect(T)
    and C
      C->>K: Lookup token T
      K-->>C: MISS
      C->>S: introspect(T)
    end
    S-->>A: active=true
    S-->>B: active=true
    S-->>C: active=true
    Note over A,C: Cùng token, ba calls trùng
~~~

With single-flight:

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Request A
    participant B as Request B
    participant C as Request C
    participant F as Single-flight per key
    participant S as Authorization Server

    A->>F: validate Token T
    F->>F: Create in-flight entry
    F->>S: introspect(T)
    B->>F: validate Token T
    F-->>B: Join pending result
    C->>F: validate Token T
    F-->>C: Join pending result
    S-->>F: Verified metadata
    F-->>A: Principal/policy result
    F-->>B: Same verified result
    F-->>C: Same verified result
    F->>F: Remove in-flight entry
~~~

**A result can only be used for followers if their policy and verification time are still valid**. If a follower has waited past its deadline, it must be released/rejected; do not force all followers to wait indefinitely.

## 5. Amplification factor and AS load calculation

Suppose each RS replica receives **λ = 200 requests/s** using the **same token**, average AS latency **W = 0.2 s**, and the cache is currently missing.

Without coalescing, the number of overlapping introspection calls is approximately:

\[
L \approx \lambda \times W = 200 \times 0.2 = 40
\]

This is an **in-flight concurrency estimate** per Little’s Law when the arrival pattern is steady; bursts can be higher.

### 5.1. Single replica

~~~text
Same-token requests/sec:       200
AS validation latency:         200 ms
Without single-flight:         ~40 concurrent duplicate calls
With single-flight:            ~1 in-flight call per same key
~~~

After the leader returns the result, the valid cache greatly reduces subsequent AS calls.

### 5.2. Multiple replicas

~~~text
Number of RS replicas: 12
Same hot token across replicas
Each replica local single-flight

Worst-case synchronized cold miss:
  Up to 12 AS calls (one per replica), not just one globally.
~~~

Reducing from hundreds of calls down to at most roughly the number of replicas is already a major improvement, but **it is not equivalent to cluster-wide distributed single-flight**.

### 5.3. Do not apply a fixed savings factor

Single-flight only coalesces **calls with the same key that overlap in time**. If every request presents a different token or tokens do not overlap in time, the savings ratio can be close to 0.

### 5.4. Sizing based on actual introspection traffic

Measure:

- API requests/s.
- Proportion of requests requiring remote authentication.
- Verified cache hits/misses.
- Number of concurrent misses on the same key.
- AS latency p50/p95/p99.
- Number of replicas and per-AS concurrency quota.
- Number of AS calls eliminated by single-flight.

Do not treat API RPS as AS RPS once caching/single-flight is active.

## 6. Before preventing stampedes: define the right cache key

**Single-flight is only safe when requests truly share the same verification decision.** A key that is too broad can **mix identities or permissions** across tokens/tenants/issuers.

### 6.1. Do not cache by subject

Wrong:

~~~text
cache_key = sub
~~~

Two access tokens for the same user can differ in scopes, audience, expiration, Client, and sender binding.

~~~text
Token A: sub=user-42, scope=orders:read
Token B: sub=user-42, scope=profile:read
~~~

If cached by user-42, Token B can inherit SCOPE_orders:read from Token A: **authorization bypass**.

### 6.2. Do not use the raw token as a public key

Wrong:

~~~text
redis-key = "Bearer:" + raw_access_token
metric_label = raw_access_token
log_token = raw_access_token
~~~

A Bearer token is a secret; cache keys can appear in Redis diagnostics, tracing, slow logs, or incident support.

### 6.3. Cache key with a protected fingerprint

A conceptual structure:

~~~text
token_fingerprint = HMAC-SHA256(cache_secret, raw_access_token)

cache_key = encode_unambiguously(
    trusted_issuer_id,
    introspection_caller_identity,
    expected_audience,
    token_policy_version,
    mapping_policy_version,
    token_fingerprint
)
~~~

**HMAC-SHA256** avoids putting the raw token in the key; the HMAC secret must be managed as an internal secret. **encode_unambiguously** is a structured encoding with explicit lengths/types, not a built-in Java/Spring API.

### 6.4. Which context needs to be in the key?

| Component | Why |
|---|---|
| **Token fingerprint** | Distinguish access tokens |
| **Trusted issuer/AS** | Avoid merging token namespaces across different ASes |
| **RS introspection caller** | AS may return different metadata depending on the caller |
| **Expected audience/resource** | Do not reuse a verified result for payments-api at orders-api |
| **Policy version** | Avoid reusing results/authorities under an old policy |
| **Tenant/profile context** | Only when it actually affects verification and is already trusted |

Do **not** take context from an arbitrary Client-sent header to open unbounded cache partitions.

### 6.5. Token case and encoding

Do not lowercase the raw token, Base64-decode, or trim speculatively before HMAC. A token is an opaque credential with exact byte/character meaning per the AS contract. Divergent transformations at proxy/cache/RS can cause key collisions or false cache misses.

### 6.6. HMAC key rotation

When changing cache-secret, fingerprints also change and the cache goes cold. Plan rollout/AS capacity for the cold wave; do not retain raw tokens to “preserve old cache keys”. You can use a key identifier and controlled namespace if migration is needed.

## 7. TTL of cached introspection result: safe bounds

A positive cache entry may contain an AS-verified principal, but the right to use it only exists within the **approved freshness window**.

Different milestones:

- **exp**: token expiration issued by the AS.
- **AS active**: state at the time of introspection.
- **Cache TTL**: how long RS is willing to reuse that result.
- **Revocation lag budget**: maximum acceptable delay between AS revocation and RS stopping acceptance of the token.
- **Mapping policy freshness**: how long authority mapping is allowed to be kept.
- **Sender proof**: condition that must be checked on each new request, never cached as having happened forever.

### 7.1. Positive TTL formula

An illustrative rule:

\[
TTL_{positive} =
\max\left(0,\;\min(TTL_{policy},\;exp-now-safetyMargin,\;TTL_{revocationBudget})\right)
\]

Do not set TTL greater than the remaining valid lifetime of the token. **Cache TTL is not a new token TTL**.

### 7.2. What if the AS does not return exp?

RFC 7662 requires **active**; other metadata may not be returned in every system. If RS policy mandates exp, **reject responses missing exp**. If the system has a different contract, you must define a strict cache TTL and trust basis; do not default to assuming the token lives for another 24 hours.

### 7.3. The now = exp case

Under the common expiration rule, at **now >= exp**, the token is no longer valid. If a cached principal is returned right as exp arrives, RS must re-check expiration at use time; do not trust the cache to self-evict down to the exact nanosecond.

### 7.4. TTL may need to be shorter than the revocation budget

Example:

~~~text
Token còn sống: 15 phút
AS/RS chấp nhận độ trễ revoke tối đa: 10 giây
Cache safety margin: 2 giây
=> Positive cache TTL không quá 10 giây,
   và không vượt (exp - now - 2 giây).
~~~

These numbers are illustrative only, not an OAuth rule requiring a 10-second cache.

### 7.5. Jitter must not extend TTL past limits

If you want to reduce the wave when many keys expire their TTL together, use **negative jitter** or a random TTL **shorter** than the safe TTL.

~~~text
safe_ttl = min(policy_cap, until_exp, revocation_budget)
effective_ttl = safe_ttl - random(0, jitter_window)
~~~

Ensure effective_ttl is non-negative and does not extend exp or the revocation window. In particular, do not add +random to set a TTL beyond the safe cap.

## 8. Revocation: a constraint to remember before any optimization

A **positive introspection cache** can always create a gap between AS state and RS decision.

~~~text
09:00:00 AS trả active=true, RS cache T trong 8 giây.
09:00:03 AS revoke T.
09:00:04 RS cache hit có thể vẫn cho T qua.
09:00:08 Cache hết TTL.
09:00:09 RS introspect, AS trả active=false.
~~~

This is **revocation lag**. Single-flight does not eliminate this window; it only reduces concurrent redundant lookups.

### 8.1. Do not extend TTL due to overload

Wrong:

~~~text
AS timeout -> extend cached active=true by 60 seconds
Bulkhead full -> refresh expiry of old entry
Circuit breaker open -> keep old principal forever
~~~

This is **fail-open via cache**. Once an entry passes its security TTL, there is no longer sufficient evidence to authenticate a new request.

### 8.2. Revalidation is not enough if revoked immediately afterward

Introspection returning active=true is a snapshot of state at the time the AS returned the result. Revocation can happen afterward; TTL must be chosen based on risk, with event invalidation/near-real-time revocation for sensitive APIs if the contract supports it.

### 8.3. Role/scope changes

If the AS withdraws a scope or the app changes role mapping, a cached principal containing stale authorities may persist until TTL or invalidation. Policy version and source-of-truth role checks are crucial.

### 8.4. Do not treat exp as the sole indicator

An unexpired but revoked token must still not be accepted past what the freshness budget permits. Checking only exp on cache hits without ever re-introspecting is wrong.

## 9. Single-flight: coalescing for the same cache key

**Single-flight** is a mechanism ensuring that within a coordination scope (typically **one JVM instance**), there is at most one **running loader per cache key**.

### 9.1. Distinguish three states

~~~text
1. CACHE HIT:
   return verified cached result if still valid.

2. CACHE MISS, NO LOADER:
   register in-flight loader -> call AS once -> publish result.

3. CACHE MISS, LOADER EXISTS:
   join the same in-flight result -> no extra AS call.
~~~

### 9.2. In-flight entry must be removed when finished

The in-flight state table must not grow without bound. When the leader succeeds or fails, followers must be completed and the entry cleaned up appropriately, avoiding hung futures or a stale failed result persisting forever.

### 9.3. Failure sharing is not positive caching

If an AS call returns active=false, followers on the same key can receive the same invalid error during the ongoing flight; however, do not cache that error long-term by default.

If the AS times out, all followers of the flight receive an unavailable error, must **not** be granted a principal, and must not negative-cache the timeout as an invalid token.

### 9.4. Do not wait indefinitely

Followers waiting on a leader also consume request threads/context. You must attach deadlines and set a bulkhead/timeout for the leader; do not create thousands of followers waiting indefinitely when the AS hangs.

### 9.5. Scope of single-flight

- **Per process/JVM:** Easy to implement, no distributed lock needed.
- **Per RS replica:** Each replica has its own leader for the same token.
- **Cross-replica:** Requires shared coordination/cache, more complex; not built-in when using local Caffeine alone.

### 9.6. Why is a global mutex wrong?

If you lock all introspection behind a single mutex, Token A waiting on the AS can block an entirely different Token B. Single-flight must be **per key**, combined with a global concurrency cap to defend against many distinct keys.

## 10. Caffeine: cache.get atomic loading and request coalescing

**Caffeine** is an in-memory cache library for Java. When using **Cache.get(key, mappingFunction)**, the mapping function is executed atomically for the key and callers with the same key can wait together on one computation, avoiding multiple concurrent loaders on one key within **one cache instance**.

### 10.1. The check-then-act anti-pattern

Wrong:

~~~java
CachedPrincipal entry = cache.getIfPresent(key);
if (entry == null) {
    CachedPrincipal loaded = introspectAndVerify(rawToken);
    cache.put(key, loaded);
    return loaded;
}
return entry;
~~~

Two or more threads can observe null simultaneously and call the AS all at once, causing a stampede.

### 10.2. Use atomic get

~~~java
CachedPrincipal entry = cache.get(
    key,
    ignored -> introspectAndVerify(rawToken)
);
~~~

Callers using the **same key** on the same Caffeine cache typically run the loader only once on a cache miss. Note:

- **The loader must have a timeout**, otherwise followers can be held for a long time.
- **Do not re-enter the same key** from inside the mapping function, as this can cause deadlock/undefined recursive update.
- Do not make the cache key depend on the raw token or wrong untrusted caller context.
- Return a result only after verification; an exception must not become a positive entry.
- Cache size/TTL are finite, and security policy is re-applied when using the result.

### 10.3. Single-flight does not automatically reduce total distinct-key load

If 10,000 requests carry 10,000 different tokens, there are 10,000 keys and up to 10,000 loaders unless other limits exist. **Bulkhead**, **Rate Limiter**, request budgets, and AS quota are needed to prevent overload.

### 10.4. Caffeine is not automatically a distributed cache

Each JVM has its own Caffeine cache. Replicas experiencing a cold miss on the same token simultaneously can still call the AS together. Coalescing cluster-wide requires a different shared topology/coordination, which adds complexity and trust-context risks.

## 11. Designing a safe Caffeine caching decorator

To prevent cache stampedes in Spring Security, you can wrap the standard **OpaqueTokenIntrospector** with a layer backed by a Caffeine cache. When many requests share the same token and miss the cache, this layer lets only **one loader per cache key** call the AS; followers wait together for the result.

~~~text
Resource Server
  -> Cache key = HMAC token fingerprint + trusted context
  -> Caffeine Cache.get(key, mappingFunction)
       -> HIT: trả verified entry còn hạn
       -> MISS:
            Caffeine phối hợp một loader theo key
            -> delegate.introspect(rawToken)
            -> validate aud, exp, token class/policy
            -> cache principal với TTL giới hạn
  -> re-check exp tại thời điểm trả
  -> scope/domain authorization vẫn áp
~~~

### 11.1. Invariants

1. **The delegate is where authoritative state is verified**: do not decide a token is active based on token format.
2. **The cache key carries full trust context**, not merely the subject.
3. **Do not record the raw token** in cache keys, metrics, or logs.
4. **Only positive validated entries** are stored; AS errors must not treat the token as valid.
5. **The Caffeine instance must be shared** across requests of the same RS instance.
6. **Per-key atomic loading** avoids duplicate AS calls for the same token/context.
7. **TTL has a hard cap** from exp, policy cap, and revocation budget.
8. Cache hits still need expiration checked against the current time.
9. Caching does not replace scope, tenant, ownership, or sender proof.
10. Requests with different keys still need Bulkhead/Rate Limiter.

### 11.2. What does the entry contain?

One representation:

~~~java
record CachedPrincipal(
    OAuth2AuthenticatedPrincipal principal,
    Instant expiresAt,
    long cacheTtlNanos
) {}
~~~

Do not store the raw token. However, principal attributes may contain **sub, client_id, tenant_id, roles**, so there must also be policies for data retention, heap dumps, serialization, and access control.

### 11.3. Do not cache only active=true

If you only keep a Boolean true, a module could accidentally skip audience, exp, scope, and token class. The cache must serve a **verification decision with sufficient metadata**, and domain authorization must still be applied on each new request.

## 12. Java code: Caffeine cache.get atomic loading

The example below is for a **synchronous Spring Security Servlet OpaqueTokenIntrospector**, using Caffeine Cache.get(key, mappingFunction) to coalesce misses for the same key **within one JVM**.

### 12.1. Illustrative implementation

~~~java
package example.security;

import java.time.Clock;
import java.time.DateTimeException;
import java.time.Duration;
import java.time.Instant;
import java.util.Collection;
import java.util.Objects;
import java.util.function.Function;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class CachingOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    public record CacheKey(
        String trustedAsId,
        String introspectionCallerId,
        String resourceAudience,
        String policyVersion,
        String tokenFingerprint) {}

    public record CachedPrincipal(
        OAuth2AuthenticatedPrincipal principal,
        Instant expiresAt,
        long ttlNanos) {}

    private final OpaqueTokenIntrospector delegate;
    private final Cache<CacheKey, CachedPrincipal> cache;
    private final Function<String, String> fingerprinter;
    private final Clock clock;
    private final String asId;
    private final String callerId;
    private final String audience;
    private final String policyVersion;
    private final Duration maxPositiveTtl;
    private final Duration revocationBudget;
    private final Duration safetyMargin;

    public CachingOpaqueTokenIntrospector(
        OpaqueTokenIntrospector delegate,
        Function<String, String> fingerprinter,
        Clock clock,
        String asId,
        String callerId,
        String audience,
        String policyVersion,
        Duration maxPositiveTtl,
        Duration revocationBudget,
        Duration safetyMargin,
        long maximumEntries) {

        this.delegate = Objects.requireNonNull(delegate);
        this.fingerprinter = Objects.requireNonNull(fingerprinter);
        this.clock = Objects.requireNonNull(clock);
        this.asId = requireText(asId);
        this.callerId = requireText(callerId);
        this.audience = requireText(audience);
        this.policyVersion = requireText(policyVersion);
        this.maxPositiveTtl = positiveBounded(maxPositiveTtl);
        this.revocationBudget = positiveBounded(revocationBudget);
        this.safetyMargin = Objects.requireNonNull(safetyMargin);

        if (safetyMargin.isNegative() || maximumEntries <= 0) {
            throw new IllegalArgumentException("Invalid cache policy");
        }

        this.cache = Caffeine.newBuilder()
            .maximumSize(maximumEntries)
            .expireAfter(new Expiry<CacheKey, CachedPrincipal>() {
                @Override
                public long expireAfterCreate(
                    CacheKey key, CachedPrincipal value,
                    long nowNanos) {
                    return value.ttlNanos();
                }

                @Override
                public long expireAfterUpdate(
                    CacheKey key, CachedPrincipal value,
                    long nowNanos, long currentDuration) {
                    return currentDuration;
                }

                @Override
                public long expireAfterRead(
                    CacheKey key, CachedPrincipal value,
                    long nowNanos, long currentDuration) {
                    return currentDuration;
                }
            })
            .build();
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        // All context fields are trusted service configuration.
        CacheKey key = new CacheKey(
            asId, callerId, audience, policyVersion,
            fingerprinter.apply(rawToken)
        );

        // Atomic mapping per key in this cache instance.
        CachedPrincipal entry = cache.get(
            key,
            ignored -> loadAndValidate(rawToken)
        );

        // Defense in depth: use-time expiration check.
        if (!clock.instant().isBefore(entry.expiresAt())) {
            cache.invalidate(key);
            throw new BadOpaqueTokenException("Token expired");
        }

        return entry.principal();
    }

    private CachedPrincipal loadAndValidate(String rawToken) {
        OAuth2AuthenticatedPrincipal verified =
            delegate.introspect(rawToken);

        if (!hasAudience(verified.getAttribute("aud"), audience)) {
            throw new BadOpaqueTokenException("Wrong resource audience");
        }

        Instant expiresAt = toInstant(verified.getAttribute("exp"));
        Instant now = clock.instant();
        if (expiresAt == null || !now.isBefore(expiresAt)) {
            throw new BadOpaqueTokenException(
                "Missing or expired access token"
            );
        }

        Duration remaining = Duration.between(now, expiresAt);
        Duration usableWindow = remaining.minus(safetyMargin);

        long ttlNanos = 0L;
        if (!usableWindow.isNegative() && !usableWindow.isZero()) {
            Duration ttl = minimum(
                maxPositiveTtl, revocationBudget, usableWindow
            );
            ttlNanos = ttl.toNanos();
        }

        // TTL=0 means no reusable positive entry.
        return new CachedPrincipal(
            verified, expiresAt, ttlNanos
        );
    }

    private static boolean hasAudience(Object raw, String expected) {
        if (raw instanceof String value) {
            return expected.equals(value);
        }
        if (raw instanceof Collection<?> values) {
            return values.stream().anyMatch(expected::equals);
        }
        return false;
    }

    private static Instant toInstant(Object raw) {
        if (raw instanceof Instant instant) {
            return instant;
        }
        try {
            if (raw instanceof Long seconds) {
                return Instant.ofEpochSecond(seconds);
            }
            if (raw instanceof Integer seconds) {
                return Instant.ofEpochSecond(seconds.longValue());
            }
        } catch (DateTimeException invalid) {
            return null;
        }
        return null;
    }

    private static Duration minimum(
        Duration a, Duration b, Duration c) {
        Duration result = a.compareTo(b) <= 0 ? a : b;
        return result.compareTo(c) <= 0 ? result : c;
    }

    private static String requireText(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing cache context");
        }
        return value;
    }

    private static Duration positiveBounded(Duration value) {
        Objects.requireNonNull(value);
        if (value.isNegative() || value.isZero()
                || value.compareTo(Duration.ofHours(1)) > 0) {
            throw new IllegalArgumentException(
                "Cache cap must be positive and bounded"
            );
        }
        return value;
    }
}
~~~

### 12.2. Why does this example prevent stampedes?

The key call:

~~~java
CachedPrincipal entry = cache.get(
    key, ignored -> loadAndValidate(rawToken));
~~~

**Caffeine Cache.get(key, mappingFunction)** executes the computation atomically per key within the same instance. Multiple threads with the same key do not call the loader all at once during a miss wave, unlike **getIfPresent + manual call + put** which easily creates races.

### 12.3. Mandatory assumptions

- The standard delegate actually verifies the **AS active state** via introspection and ensures the **access token class** per the AS–RS contract.
- RS policy **requires aud and exp**; RFC 7662 does not require these two fields to be present in every response.
- The aud/exp types accepted by the example are **String/Collection** and **Instant/Long/Integer epoch seconds**; other claim converters must be supported with tests.
- This cache **must not be used to replace DPoP/mTLS proof validation on every HTTP request**.
- Caffeine lives in **one JVM**; multiple replicas can still call the AS concurrently.
- **There is no negative cache** in the example; errors do not become cached principals.
- Config maxEntries/TTL depend on memory/AS budget; the numbers are not OAuth defaults.

### 12.4. TTL=0 does not mean an invalid token

A token with exp in the future that does not have enough safety margin to cache can still be valid at the current moment. The loader returns an entry with TTL 0, Caffeine does not retain it for long; the introspect method checks now < exp before returning the principal.

If the token policy requires **early rejection before exp**, enforce a separate policy and check it on cache hits as well.

### 12.5. Why does expireAfterRead not extend TTL?

If every hit bumped the new TTL by another 10 seconds, a hot token could remain in the cache forever after revocation. In this pattern, expireAfterRead keeps **currentDuration** (remaining time), without automatically extending the freshness window.

### 12.6. Why is a Bulkhead still needed?

Single-flight helps with the **same key**; an attacker can send 10,000 unique tokens corresponding to 10,000 keys. You need limits on in-flight AS calls and request rates, not just atomic cache loads.

### 12.7. A performance limitation

Caffeine Cache.get with a synchronous loader can hold **followers waiting on the loader** while the AS is slow. This is normal for a Servlet-style API; request deadlines, HTTP timeouts, and bounded worker threads are needed. Do not treat Caffeine as an automatic non-blocking solution.

## 13. HMAC-SHA256 token fingerprinter for cache keys

**A raw access token is a Bearer secret**. A Redis/cache key logged or queried by operations systems can become a leak source.

An illustrative Java helper:

~~~java
package example.security;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacTokenFingerprinter {

    private final SecretKeySpec key;

    public HmacTokenFingerprinter(byte[] secret) {
        if (secret == null || secret.length < 32) {
            throw new IllegalArgumentException(
                "HMAC secret is missing or too short"
            );
        }
        this.key = new SecretKeySpec(
            secret.clone(), "HmacSHA256"
        );
    }

    public String fingerprint(String rawToken) {
        try {
            // Mac is mutable; create per invocation.
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(key);
            return HexFormat.of().formatHex(
                mac.doFinal(rawToken.getBytes(StandardCharsets.UTF_8))
            );
        } catch (GeneralSecurityException error) {
            throw new IllegalStateException(
                "Unable to generate cache fingerprint", error
            );
        }
    }
}
~~~

### 13.1. Where does the secret come from?

Obtain the secret from a trusted secret manager/KMS or a protected configuration environment. Do not hardcode a fixed byte array across all deployments. The HMAC key is **distinct** from the AS introspection caller credential.

### 13.2. Thread safety

**javax.crypto.Mac** is a mutable object and is not thread-safe by default. The example creates a new Mac for each invocation to avoid races. A pooling mechanism can optimize this, but adds complexity/key rotation semantics.

### 13.3. Should the fingerprint be logged?

An HMAC fingerprint does not contain the raw token, but is still a stable pseudonymous ID of the token. Do not put it into public logs/metrics labels, unless there is a strict audit process with retention, access control, and a legitimate reason.

### 13.4. HMAC rotation creates a cold cache

When the secret changes, the same token gets a new fingerprint, leading to cache misses. Plan AS capacity for the rollout, especially when rotating keys across the whole cluster at the same time. Do not keep raw tokens to “restore” old keys.

## 14. Spring Boot wiring: wrapping the standard introspector

### 14.1. Maven dependencies

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
    </dependency>
    <dependency>
        <groupId>com.github.ben-manes.caffeine</groupId>
        <artifactId>caffeine</artifactId>
    </dependency>
</dependencies>
~~~

Use Spring Boot dependency management/BOM matching your Java and Spring Security version.

### 14.2. Illustrative application.yml

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.vn/oauth2/introspect
          client-id: orders-rs
          client-secret: REPLACE_WITH_SECRET_REFERENCE

security:
  introspection-cache:
    max-entries: 50000
    max-positive-ttl: 8s
    revocation-budget: 8s
    safety-margin: 2s
    expected-audience: orders-api
    policy-version: orders-v3
~~~

**security.introspection-cache** is an application-defined namespace, **not a default property** of Spring Security. You need to create @ConfigurationProperties binding/validation, load secrets from a secure place, and avoid putting real credentials in source.

### 14.3. Bean wiring

~~~java
@Configuration
class OpaqueResourceSecurityConfig {

    @Bean
    Clock tokenClock() {
        return Clock.systemUTC();
    }

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            IntrospectionSettings settings,
            Clock tokenClock,
            HmacTokenFingerprinter fingerprinter) {

        OpaqueTokenIntrospector standard =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(settings.uri())
                .clientId(settings.clientId())
                .clientSecret(settings.clientSecret())
                .build();

        return new CachingOpaqueTokenIntrospector(
            standard,
            fingerprinter::fingerprint,
            tokenClock,
            settings.trustedAsId(),
            settings.callerId(),
            settings.audience(),
            settings.policyVersion(),
            Duration.ofSeconds(8),
            Duration.ofSeconds(8),
            Duration.ofSeconds(2),
            50_000
        );
    }
}
~~~

**IntrospectionSettings** is an application-defined configuration bean/record, not a built-in Spring type. Imports belong to Spring Context, Java Time, and the Spring Security introspection package. **SpringOpaqueTokenIntrospector.withIntrospectionUri** varies by version: check the actual Javadoc/BOM.

### 14.4. HmacTokenFingerprinter bean

This bean must receive the cache HMAC secret from a secret manager; do not log the secret or the entire configuration object. If rotating the secret, plan a cold cache rollout and clear/rotate old cache entries in a controlled manner.

### 14.5. SecurityFilterChain

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(authz -> authz
            .requestMatchers(HttpMethod.GET, "/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .anyRequest().authenticated()
        )
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(Customizer.withDefaults()))
        .build();
}
~~~

Verify that Spring Resource Server actually selects the **caching wrapper bean** on the /orders/** route. If there are multiple beans/FilterChains or a different test profile, there is a risk of bypassing the wrapper. Scope/tenant/object-level authorization still needs to be enforced.

### 14.6. Caching does not automatically create a web login session

Caching verified introspection results only helps RS reuse token verification within the validity period. The client must still present the Bearer access token on every protected request; caching does not turn a token into a web cookie or an infinite session.

## 15. Local Caffeine and limitations across multiple replicas

A Caffeine cache in a JVM only coalesces loaders with the same key **within that JVM**:

~~~mermaid
flowchart TD
    C["OAuth Clients"] --> G["API Gateway"]
    G --> R1["RS replica 1 / Caffeine local"]
    G --> R2["RS replica 2 / Caffeine local"]
    G --> R3["RS replica 3 / Caffeine local"]
    R1 --> A["Authorization Server"]
    R2 --> A
    R3 --> A
~~~

If all three replicas cold-miss Token T at the same time, each replica can create **its own leader**, totaling three AS calls.

### 15.1. Still a major improvement

With 100 concurrent requests for the same token on each replica, local coalescing can reduce 300 duplicate calls down to roughly 3 calls; however, it does not achieve strictly one call across the entire cluster.

### 15.2. Approaches to reduce cross-replica stampedes

- Rolling deployments instead of restarting all replicas simultaneously.
- A shared distributed cache storing verified metadata keyed with the right context.
- Distributed single-flight/lease when a real need is measured.
- AS-side caching/rate/concurrency budgets.
- Local Caffeine + Bulkhead + bounded positive TTL.
- Pacing batch workers sharing the same service token.

### 15.3. Distributed locks are not needed in every system

If local single-flight already reduces AS load below capacity, adding a Redis lock can increase latency, failure modes, coordination overhead, and the risk of wrong freshness policy with little benefit. Decide based on AS QPS, peak misses, and incident data.

### 15.4. Shared caches can propagate wrong permissions

If an entry with the wrong audience, expired exp, or revoked roles is shared across all RS replicas, the security flaw spreads wider than with a local cache. A shared cache requires integrity, access control, TTL, context namespacing, and policy re-checks.

## 16. Distributed single-flight with a Redis lease

When many replicas check a hot key together, you can use a Redis cache and a **distributed lease** to designate the leader.

### 16.1. Illustrative workflow

~~~text
Replica A:
  L1 local verified cache MISS
  L2 Redis verified cache MISS
  Try acquire lease(T)
  Lease acquired -> leader -> AS call

Replica B:
  L1 MISS, L2 MISS
  Lease held by A -> follower
  Bounded backoff/poll -> L2 re-read

Leader A:
  AS validates active token
  RS checks aud/exp/policy
  Write positive entry with bounded TTL
  Release lease safely if still owner

Follower B:
  See verified entry
  Revalidate context/exp and request-specific policy
  Use only if still within freshness budget
~~~

### 16.2. Redis SET NX PX

Illustrative command:

~~~text
SET intro:lease:<HMAC_CONTEXT_FINGERPRINT> <RANDOM_OWNER_ID> NX PX 3000
~~~

- **NX** only creates the lease if the key does not already exist.
- **PX 3000** uses a 3-second expiration for the lease (illustrative).
- **RANDOM_OWNER_ID** distinguishes the current leader from an old leader.
- The key does not contain the raw access token.

**Lease TTL is a coordination limit, not the OAuth token TTL or cached principal TTL.**

### 16.3. Only the owner may release

Do not delete the lease with an unconditional DEL. If A pauses causing the lease to expire and B becomes the new owner, A must not delete B's lease.

A Lua compare-and-delete snippet:

~~~lua
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

The comparison and deletion must be executed atomically on Redis. However, this is **not yet a complete distributed coordination protocol**; write ordering, lock ownership, and failure handling are still required.

### 16.4. Followers must have a deadline

When the leader crashes or Redis/AS times out, followers must not wait forever. Use bounded polling, jitter, an overall HTTP deadline, and a fail-closed policy. Do not create a principal from the fact that “a lease exists”.

### 16.5. Redis is a new dependency

If Redis goes down, caching/locking can fail. The design decides whether to allow falling back to **bounded direct introspection** with a local Bulkhead; if verification is no longer possible, it must fail closed. Never return active=true just because the cache service is unavailable.

## 17. Stale leader, fencing tokens, and stale-write

A distributed lease TTL does not guarantee there is only one leader for the entire duration of an AS call. A call may take longer than the lease.

### 17.1. Dangerous race

~~~text
t0 A lấy lease cho Token T, bắt đầu introspect.
t1 AS trả active=true nhưng response tới A chậm.
t2 Lease A hết hạn.
t3 B lấy lease mới và gọi AS.
t4 Token T đã bị revoke; AS trả active=false cho B.
t5 A hoàn thành muộn và ghi positive active=true.
~~~

If the store does not check write ordering, **an old positive result can overwrite the new state**.

### 17.2. Fencing token / generation

One protective approach:

1. Each leader gets a **monotonically increasing generation**.
2. The cache store accepts a write **only if the generation matches**.
3. Generation comparison and write must be atomic.
4. When there is a revocation/invalidation event, use an appropriate barrier/version to prevent the old positive state from reappearing.
5. Keep short TTLs and per-request expiration checks even with solid coordination.

### 17.3. Fencing does not guarantee immediate revocation

Even with only one writer, the AS may return active=true at t0 and the token may be revoked at t1. The cached result will be stale until TTL/invalidation. Fencing prevents an **older writer from overwriting newer state**; it does not replace a revocation mechanism.

### 17.4. Requirements for production use

Review Redis failover, network partitions, monotonic versions, lease renewals, cancel/outage behavior, unauthorized cache clients, serialization, and data confidentiality. Do not treat three lines of SET/GET/DEL as a complete distributed lock.

## 18. TTL jitter helps reduce expiry waves

If very many keys are created on the same tick and the TTL is always 30 seconds, they can expire simultaneously:

~~~text
t0: create entries A, B, C, D with TTL=30s
t30: all expire -> burst of AS lookups
~~~

**TTL jitter** staggers each entry's expiration time, reducing load concentration.

### 18.1. Compute jitter within the safe TTL

~~~text
safeTTL = min(
    maxPositiveTTL,
    exp - now - safetyMargin,
    revocationBudget
)

jitter = uniformRandom(0, jitterRange)
effectiveTTL = max(0, safeTTL - jitter)
~~~

Use **negative jitter** so you never extend the expiration/revocation window.

### 18.2. Example

~~~text
Policy cap:        20 giây
Jitter:             0..4 giây
Effective TTL:     16..20 giây
~~~

These are illustrative numbers. Do not treat “20 seconds” as an RFC/Spring Security default.

### 18.3. Jitter does not replace single-flight

When a **hot Token T** expires, it can still receive 100 concurrent requests within 50 ms; jitter only shifts when it expires, it does not coalesce 100 cache misses for the same key. Single-flight is still needed.

### 18.4. Jitter does not handle a unique-key flood

Each request having a different token makes the key always new; there is no expiration wave to spread out. The solution is admission control, rate limits, bounded cache, and Bulkhead.

## 19. Refresh-ahead: proactively re-introspecting hot entries

To avoid a cache miss right when the TTL expires, you can **refresh before hard expiry**, but a strict security policy is required.

### 19.1. Soft refresh differs from hard expiry

~~~text
AS verifies T at t0.
Entry valid until t0+10s.

At t0+7s:
  start one bounded background refresh.

During refresh:
  serve existing entry only while within original hard TTL.

If refresh succeeds:
  replace with newly verified entry and bounded new TTL.

If refresh fails:
  do not extend original hard TTL.
~~~

### 19.2. Refreshes for the same key must also coalesce

If every request sees “refresh due” and calls the AS on its own, it will create a **refresh stampede**. You need a per-key in-flight refresh marker/future, capped concurrency, and a timeout.

### 19.3. Only refresh hot keys

Do not schedule refreshes for every junk token sent by an attacker. Select keys by access frequency with bounds; do not create unbounded background jobs.

### 19.4. Do not refresh to extend the token itself

**Introspection only checks status**, it does not issue a new access token. If the token expires, the OAuth Client needs a new access token via the proper grant/refresh flow. Do not let a cached principal live longer than exp.

### 19.5. How refresh affects revocation lag

If the AS returns active=false during a background refresh, the old positive entry must be invalidated quickly and must not continue to be used. If the AS times out, the entry can only survive until the **old hard security expiry**.

## 20. Stale-while-revalidate: distinguishing “soft stale” and “security stale”

Web content caching often uses **stale-while-revalidate (SWR)**: serve expired-TTL data and refresh in the background. For an access token, an entry past its **security TTL** may represent a revoked, expired, or de-privileged token.

### 20.1. A valid design may have two milestones

~~~text
softRefreshAt < hardSecurityExpiresAt

Before soft refresh:
  use verified entry normally.

Between soft and hard:
  initiate bounded refresh once;
  use existing entry only while hard TTL still valid.

At/after hard:
  do not reuse entry without new authoritative verification.
~~~

This is **refresh-ahead within the security deadline**, not serving stale past hard expiry.

### 20.2. Dangerous fallbacks

~~~text
AS timeout -> extend positive cache entry for 60 seconds
Circuit breaker open -> serve last known principal forever
Bulkhead full -> return cached principal by subject
~~~

These choices can become a **fail-open authentication bypass**.

### 20.3. If extremely high availability is required

Design AS HA, introspection topology, and risk-based caching, or consider a different token validation architecture; do not arbitrarily skip authentication in application code.

## 21. Stampede caused by many different tokens: add Bulkhead/Rate Limiter

**Single-flight is not a Rate Limiter.** An attacker can send 50,000 random opaque token strings; each token produces a different HMAC key and each key gets its own leader.

### 21.1. Additional layers

| Mechanism | Addresses |
|---|---|
| **Single-flight** | Duplicate calls for the same token/context |
| **Bulkhead** | Limits concurrent AS calls across different keys |
| **Rate Limiter** | Limits incoming attempts over time |
| **Timeout** | Bounds call/leader/follower wait duration |
| **Circuit Breaker** | Stops calling a temporarily failing dependency |
| **Bounded Cache** | Prevents memory DoS from unbounded keys |
| **AS-side quota** | Protects the AS from all RS replicas |
| **Request/header size limit** | Blocks oversized token strings before parsing/AS |

### 21.2. Illustrative decorator order

~~~text
AudienceExpiryPolicy(
    CaffeineCacheWithSingleFlight(
        CircuitBreaker(
            SemaphoreBulkhead(
                TimedStandardOpaqueTokenIntrospector
            )
        )
    )
)
~~~

This is an **architecture diagram**, not a built-in API. The cache only holds verified results and RS policy must recheck on hits. Depending on breaker/bulkhead placement, error predicates, AS quota, and retries, behavior can differ; test rather than assuming every chain is right.

### 21.3. Cache before Bulkhead

Placing the Bulkhead **inside** the cache ensures cache hits do not consume AS permits. A Bulkhead **outside** the cache can be useful if you want to bound total token-verification work, but it will spend permits on cache hits.

### 21.4. Retries must avoid load storms

Do not retry **BadOpaqueTokenException/active=false**, wrong audience, or missing scope. For AS timeouts, if retrying, there must be a total deadline, backoff/jitter, and bounded attempts/capacity. In many authentication paths, **no retry** is the simpler choice.

### 21.5. Circuit breaker must not count invalid tokens as AS failures

The AS returning active=false is a valid outcome about token state. If an attacker sends many fake tokens, it should not trip the breaker as if the AS were dead. Classify credential-invalid vs real transport/AS-unavailable.

### 21.6. Cluster scale needs a shared budget

If each RS replica allows 24 concurrent AS calls and there are 20 replicas, the aggregate max can reach 480. AS quotas and cluster capacity plans must account for that; local single-flight does not replace the total budget.

## 22. Follower cancellation, deadlines, and synchronous blocking

With **synchronous Cache.get**, threads with the same key can wait for the loader to finish. The number of AS calls drops, but the **number of waiting threads** can still be large.

### 22.1. The leader must have bounded HTTP timeouts

Connect timeout, response/read timeout, and total validation deadline are required. If the HTTP client hangs indefinitely, one leader can make all followers wait indefinitely.

### 22.2. Followers have their own deadlines

In a custom async/future model, followers should have deadlines independent of the leader. A follower timing out does not necessarily have to cancel the leader (since other followers still need the result).

### 22.3. Cancellation must not break the shared result

If one Client closes its connection, canceling its own task should not arbitrarily abort the shared in-flight AS call that 30 other Clients are waiting on. Refcount/owner semantics or a coalescer abstraction with a clear lifecycle is needed.

### 22.4. Coalescing is not an infinite queue

Ingress rate limits, max pending callers, bounded HTTP request threads, and backpressure are required. If a hot token has one leader and 100,000 followers in Servlet, the AS receives only one call, but RS can still exhaust threads.

### 22.5. Thread-pool bulkhead does not automatically make an introspector non-blocking

If you submit the AS call to an executor and then call **Future.get()** synchronously in a servlet filter, the request thread still waits. To free caller threads, you must design an end-to-end async/reactive pipeline with proper policy/security context propagation.

## 23. WebFlux/reactive: differs from Servlet caching

Spring Security **OpaqueTokenIntrospector** is a synchronous contract. WebFlux uses **ReactiveOpaqueTokenIntrospector** and a reactive security chain.

### 23.1. Do not block the Reactor event loop

Do not call a **blocking Caffeine loader + synchronous HTTP delegate** directly on the Reactor event loop. You need a reactive introspection client and a single-flight/cache abstraction supporting non-blocking, or a controlled scheduler strategy.

### 23.2. Reactive coalescing must manage errors

A **Mono cache** or memoized pending signal can share completion, but you must explicitly decide:

- Duration for caching success.
- Whether to cache error signals (usually do **not** cache unavailable as invalid token).
- Whether canceling one subscriber affects others.
- Bounded entries and refresh.
- Token/issuer/audience/policy key.
- Revocation/expiration checks.
- Context propagation through Reactor.

### 23.3. Do not use unbounded .cache()

If you cache a reactive signal forever for an access token, the token may be revoked/expired while the cached principal is still used. A dynamic TTL based on exp/security budget and invalidation is needed; do not assume parameterless cache() is safe.

### 23.4. Test with WebTestClient

Separate tests using a mocked authenticated principal from tests calling a real **ReactiveOpaqueTokenIntrospector** or stub AS. Specifically test same-key concurrency, cancellation, timeouts, and invalid-token handling.

### 23.5. Servlet and reactive differ in where SecurityContext is held

Servlet typically relies on SecurityContextHolder; reactive uses Reactor Context. Do not use an ad-hoc ThreadLocal token/principal cache as a bridge and cause identity leakage across requests.

## 24. Unit test: multiple requests with the same token only run one loader

A proper test for cache stampede needs to verify the **number of loaders that actually run in a concurrent miss situation**, not just check a cache hit after one request has completed.

### 24.1. Test environment

- **Clock.fixed** so exp checks are repeatable.
- **Synthetic access token** with no real privileges.
- **CountDownLatch** to create a waiting leader.
- **AtomicInteger** to count AS delegate calls.
- **ExecutorService** to simulate concurrency.
- **Future.get(timeout)** so CI does not hang indefinitely.

### 24.2. Illustrative JUnit 5

~~~java
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

import static org.junit.jupiter.api.Assertions.*;

class CachingOpaqueTokenIntrospectorTest {

    private static final Clock CLOCK = Clock.fixed(
        Instant.parse("2030-01-01T00:00:00Z"),
        ZoneOffset.UTC
    );

    static OAuth2AuthenticatedPrincipal principal() {
        return new DefaultOAuth2AuthenticatedPrincipal(
            "user-42",
            Map.of(
                "sub", "user-42",
                "aud", List.of("orders-api"),
                "exp", Instant.parse("2030-01-01T00:05:00Z")
            ),
            List.of(new SimpleGrantedAuthority(
                "SCOPE_orders:read"
            ))
        );
    }

    static CachingOpaqueTokenIntrospector subject(
            OpaqueTokenIntrospector delegate) {

        byte[] secret = (
            "test-only-secret-at-least-32-bytes-long"
        ).getBytes(StandardCharsets.UTF_8);

        HmacTokenFingerprinter hmac =
            new HmacTokenFingerprinter(secret);

        return new CachingOpaqueTokenIntrospector(
            delegate, hmac::fingerprint, CLOCK,
            "test-as", "orders-rs",
            "orders-api", "policy-test-v1",
            Duration.ofSeconds(8),
            Duration.ofSeconds(8),
            Duration.ofSeconds(1),
            1000
        );
    }

    @Test
    void twentyConcurrentSameTokenRequestsLoadOnce()
            throws Exception {

        AtomicInteger delegateCalls = new AtomicInteger();
        CountDownLatch loaderEntered = new CountDownLatch(1);
        CountDownLatch finishLoader = new CountDownLatch(1);
        CountDownLatch start = new CountDownLatch(1);

        OpaqueTokenIntrospector delegate = token -> {
            delegateCalls.incrementAndGet();
            loaderEntered.countDown();
            try {
                if (!finishLoader.await(3, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "Loader test timeout");
                }
            } catch (InterruptedException error) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(
                    "Loader interrupted", error);
            }
            return principal();
        };

        var cachingIntrospector = subject(delegate);
        ExecutorService pool = Executors.newFixedThreadPool(20);
        List<Future<OAuth2AuthenticatedPrincipal>> futures =
            new ArrayList<>();

        try {
            for (int i = 0; i < 20; i++) {
                futures.add(pool.submit(() -> {
                    if (!start.await(3, TimeUnit.SECONDS)) {
                        throw new IllegalStateException(
                            "Task start timeout");
                    }
                    return cachingIntrospector.introspect(
                        "TEST_SAME_TOKEN");
                }));
            }

            start.countDown();
            assertTrue(loaderEntered.await(
                2, TimeUnit.SECONDS));

            finishLoader.countDown();

            for (Future<OAuth2AuthenticatedPrincipal> future
                    : futures) {
                assertEquals(
                    "user-42",
                    future.get(3, TimeUnit.SECONDS).getName()
                );
            }

            assertEquals(1, delegateCalls.get());
        } finally {
            start.countDown();
            finishLoader.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

### 24.3. What the test means

The test uses the **same cache instance** and the same synthetic token across 20 requests. If all use Cache.get atomic loading, **delegateCalls = 1** is expected during one cache miss flight.

If a new caching introspector is created per request, they do not share a cache and can produce 20 calls. In production, a bean/registry with the right lifecycle is required.

### 24.4. What does the unit test not prove yet?

It does not test real HTTP introspection, TLS/caller credentials, AS active=false, cluster-wide coordination, or the gateway. Those layers require integration/chaos tests.

### 24.5. Test token A distinct from token B

Two different synthetic tokens must produce **different HMAC fingerprints**; return two principals with different scopes and assert identities/authorities are not mixed up. A fingerprinter returning the same fingerprint for every token is a dangerous design if used in production.

## 25. Unit tests for AS errors, audience, expiration, and TTL

### 25.1. Invalid tokens must not be positive-cached

An illustrative test:

~~~java
AtomicInteger calls = new AtomicInteger();

OpaqueTokenIntrospector invalid = token -> {
    calls.incrementAndGet();
    throw new BadOpaqueTokenException("inactive");
};

CachingOpaqueTokenIntrospector cache = subject(invalid);

assertThrows(BadOpaqueTokenException.class,
    () -> cache.introspect("TEST_INVALID"));

assertThrows(BadOpaqueTokenException.class,
    () -> cache.introspect("TEST_INVALID"));

assertEquals(2, calls.get());
~~~

The calls above are **sequential**, so when the loader fails and creates no positive cache entry, the next call invokes the delegate again. A group of concurrent errors **does not automatically always coalesce into strictly one failed call**, because a loader failure can let subsequent callers start retrying loading.

### 25.2. AS timeout is not an invalid token

~~~java
OpaqueTokenIntrospector unavailable = token -> {
    throw new OAuth2IntrospectionException(
        "AS temporarily unavailable");
};

assertThrows(OAuth2IntrospectionException.class,
    () -> subject(unavailable).introspect("TEST_ONLY"));
~~~

Do not cache this exception as active=true and do not synthesize a fallback principal. Classify unavailable differently from BadOpaqueTokenException.

### 25.3. Wrong audience

Delegate returns a principal with **aud=["payments-api"]** while the decorator requires orders-api. The wrapper must reject it and must not cache a verified-positive entry for orders-api.

### 25.4. Fixed Clock and exp boundary

With now=2030-01-01T00:00:00Z:

- exp before now → reject.
- exp equal to now → reject.
- exp after now → can be valid.
- exp missing/wrong type → reject if required by policy.
- Cache TTL does not exceed exp-now-safetyMargin.
- On a cache hit when the clock has already passed exp → reject.

### 25.5. Testing cache expiration without Thread.sleep

Caffeine expiration uses **Ticker/monotonic time**, while the exp security policy uses **Clock**. To test deterministic TTL, you can refactor the constructor to allow injecting a **Caffeine Ticker** and a fake ticker in tests, then assert:

~~~text
t=0s:  delegate called -> entry stored.
t=3s:  same token cache hit -> no second call.
t=TTL: next request -> new delegate call.
t>exp: reject even if storage entry somehow exists.
~~~

Avoid multi-second Thread.sleep in CI; it easily causes flakiness.

### 25.6. Testing multi-context

The same token fingerprint with a different **issuer**, **resource audience**, **introspection caller**, or **policy version** must not reuse an entry from the wrong context. If the app runs multiple ASes in the same process, explicitly test positive/negative isolation.

### 25.7. Testing HMAC rotation

Changing the HMAC secret makes the new cache key differ from the old key and creates cold misses; verify there are no raw tokens/secrets in logs, metrics, and Redis keys.

## 26. MockMvc: real HTTP Authorization must be tested

### 26.1. The opaqueToken() helper does not test the introspection cache

~~~java
mvc.perform(get("/orders/123")
    .with(opaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read")
    )))
    .andExpect(status().isOk());
~~~

The test helper from Spring Security Test creates a test Authentication/principal, **and does not automatically invoke the real OpaqueTokenIntrospector**. It is suitable for checking method/HTTP authorization once an authority is present, and is not sufficient to test cache stampedes.

### 26.2. Sending a raw header with the real filter chain

~~~java
mvc.perform(get("/test/me")
    .header(HttpHeaders.AUTHORIZATION,
        "Bearer TEST_ONLY_OPAQUE_TOKEN"))
    .andExpect(status().isOk());
~~~

Use the real Spring Security FilterChain and test the caching introspector bean wrapping a fake delegate/AS stub. Send the same token a second time and verify delegate calls remain 1 within the TTL.

### 26.3. Required negative cases

- Missing Authorization: does not pick up a cached principal from the previous request.
- Different token: does not inherit authorities of the old token.
- active=false: not authenticated.
- AS unavailable: fail closed.
- Wrong aud or exp: reject.
- Cache hit with expired token: reject.
- Missing scope: protected route denies.
- Wrong domain tenant/ownership: deny.
- Invalid DPoP/mTLS sender proof: reject if the token profile applies.

### 26.4. Status mapping must be tested on the exact Spring version

An AS timeout may be handled by the **authentication filter/AuthenticationEntryPoint**, without going through @ControllerAdvice. If you want 503 for validation unavailable, you must design/test end-to-end rather than just throwing a RuntimeException and assuming Spring interprets it properly.

### 26.5. Test data

Use synthetic tokens or a low-privilege staging AS; do not put live tokens, Client secrets, or raw Authorization headers into CI logs/support exports.

## 27. AS HTTP integration and chaos tests

### 27.1. Each AS response branch needs a fixture

| AS response | What must be verified |
|---|---|
| 200 active=true, valid aud/exp | Cache validated positive entry |
| 200 active=false | Do not create a principal |
| 200 active=true but wrong aud | RS rejects |
| 200 but missing exp when required | RS rejects |
| 200 malformed JSON | Do not create a trusted cache entry |
| 401/403 RS introspection caller | Caller authentication/config error |
| 429 rate-limited | Bounded retry/AS quota, fail closed |
| 500 | Infrastructure failure, no positive cache |
| Timeout/connect reset | No principal fallback |
| Invalid TLS cert/hostname | Do not trust AS |
| Token revoked within cache TTL | Stale window within budget |
| Invalid sender proof | Do not bypass binding |

### 27.2. Slow AS chaos

Simulate AS latency rising from 50 ms to 2 seconds and send a burst of requests with the same token. Check that actual AS calls decrease, while also monitoring **Servlet threads waiting on the leader** to see whether the system needs admission control.

### 27.3. Rolling cold-start

Restart RS replicas sequentially; verify cross-replica misses, AS connection pool, caller quota, and cache warm-up. Local single-flight does not guarantee only one AS call across the entire cluster.

### 27.4. AS outage after a cache hit

If an entry is still within its **security TTL**, it may be reused per policy; once TTL expires, do not extend it automatically. New unverified tokens must fail closed. Error metrics distinguish AS unavailable and inactive token.

### 27.5. Redis failover

If using a distributed cache/lock, test Redis unavailable, failover, lost lease, and fallback to bounded direct introspection. If neither Redis nor the AS is sufficient to verify, **do not grant Authentication**.

### 27.6. Stale leader race

Have leader A pause past lease expiry, B acquire a new lease, and then A resume. Verify fencing/write ordering prevents the old positive from overwriting the new state; TTL alone does not guarantee safety.

## 28. Observability: measuring stampedes without exposing tokens

The goal is not only to increase cache hit rate. You need to prove **actual AS calls decrease** without losing token revocation capability or granting wrong permissions.

### 28.1. Proposed metrics

| Metrics / event | Meaning |
|---|---|
| introspection_cache_hit_total | Requests using cached verified entries |
| introspection_cache_miss_total | Requests without a valid entry |
| introspection_loader_started_total | Number of times the cache loader actually ran |
| introspection_singleflight_join_total | Requests waiting together on one loader |
| introspection_loader_duration_ms | Leader AS validation latency |
| introspection_inflight_keys | Number of distinct keys currently loading |
| introspection_waiters | Number of waiting followers |
| introspection_as_requests_total | Number of HTTP calls to the AS |
| introspection_as_latency_ms | p50/p95/p99 AS latency |
| introspection_cache_evictions_total | Cache churn and capacity pressure |
| introspection_invalid_token_total | Tokens reported inactive by the AS |
| introspection_unavailable_total | AS timeout/5xx/TLS/caller auth errors |
| introspection_bulkhead_rejected_total | Rejected unique-key overload |
| introspection_expired_at_use_total | Entries rejected at use-time exp check |
| introspection_policy_version | Rollout tracking |
| introspection_revocation_lag_ms | Observed lag after revocation |

The names are **proposed metric designs**, without claiming Caffeine/Spring/Micrometer automatically provide every metric out of the box.

### 28.2. Measuring single-flight savings

~~~text
coalescing_savings =
    same_key_miss_attempts - actual_loader_starts
~~~

If there are 1,000 concurrent misses but only 50 leaders, around 950 requests did not spawn their own loader. Metrics must be clearly defined so cache hits or retries are not miscounted in miss attempts.

### 28.3. Safe structured event

~~~json
{
  "event": "introspection_singleflight_join",
  "service": "orders-api",
  "trusted_as_id": "primary-as",
  "policy_version": "orders-v3",
  "request_id": "req-a792",
  "wait_ms": 18,
  "outcome": "verified"
}
~~~

Do not log the raw token, HMAC secret, full principal attributes, Authorization header, AS Client secret, or DPoP proof.

### 28.4. Cardinality must be bounded

Do not use the raw token, token fingerprint, sub, arbitrary tenant header, or full introspection URL as labels. Use trusted AS ID, policy version, route template, and outcome enum.

### 28.5. Signs of a stampede

- Cache misses spike at the exact TTL cadence and drop right after filling.
- AS QPS spikes unusually while the unique-token rate does not increase correspondingly.
- P99 RS/AS latency rises around cache expiry.
- Cache evictions occur right before burst misses.
- Many requests share the same key, yet loader count is higher than expected within one process.
- Requests joined per leader are high, and follower wait duration increases.

If most keys are different, it may be a unique-token flood rather than a same-key stampede.

## 29. Capacity planning: request rate, misses, and AS calls differ

Hypothetical example:

~~~text
API requests/sec:                    3000
Requests needing token validation:   2700
Verified cache hit ratio:            90%
Miss attempts/sec:                   ~270
Actual AS calls/sec:                 <= miss attempts/sec
~~~

Actual AS calls also depend on single-flight joins, positive/negative caching, retries, and error paths. Do not apply a fixed savings factor across every workload.

### 29.1. Little's Law for actual AS loaders

If actual AS calls **λ=80 calls/s** and mean latency **W=0.1s**:

\[
L \approx \lambda W = 8 \text{ in-flight calls}
\]

When the AS slows to 0.8s and the arrival rate remains unchanged, average demand can reach around 64 concurrent calls if unbounded. Bulkhead prevents unlimited in-flight calls; single-flight reduces redundant same-key calls.

### 29.2. Cluster budget

~~~text
AS per-caller budget: 400 introspection calls/s
RS max replicas:       10
Initial average:      ~40 AS calls/s per replica
Headroom:              required for bursts/failover
~~~

The numbers are only a starting point. You must test p95/p99, burstiness, retries, replicas, and actual AS quota.

### 29.3. Maximum cache size

Cache too small → eviction of hot entries and frequent stampedes. Cache too large → heap/GC pressure or metadata exposure in heap dumps. Measure **cache entry weight**, churn, and capacity; avoid increasing maximumSize indefinitely.

### 29.4. The AS bottleneck still needs fixing

RS caching does not replace optimizing AS persistence/indexes, TLS/session reuse, caller authentication, HA, and networking. If the introspection endpoint is too slow, every cold miss is still affected.

### 29.5. Policy version and HMAC secret rollout

Changing the policy version or HMAC secret changes cache keys and creates a **cold wave**. Deploy in stages, canary, watch AS QPS, and have a rollback plan; do not use authorities from an old policy past the freshness budget to avoid cold starts.

## 30. DPoP/mTLS: cache token state, do not cache proof for every request

An opaque access token can be sender-constrained, not pure Bearer.

### 30.1. DPoP-bound access token

~~~http
Authorization: DPoP <DPOP_BOUND_ACCESS_TOKEN>
DPoP: <SIGNED_PROOF_JWT>
~~~

AS introspection may return:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "cnf": {
    "jkt": "<JWK_THUMBPRINT>"
  }
}
~~~

Per **RFC 9449**, RS must verify the DPoP proof signature, key thumbprint, htm, htu, ath, iat, jti/nonce, and replay policy.

### 30.2. A cache hit cannot skip proof

Even when token T has cached active=true, a new request **must still prove key possession**. Skipping proof verification because of a cache hit invalidates the sender constraint.

### 30.3. mTLS-bound access token

If the AS returns **cnf.x5t#S256**, RS must verify the Client certificate on a trusted connection and match the thumbprint. A cached principal does not prove the certificate was presented on the new request.

### 30.4. Cache key and sender context

AS token metadata can be coalesced by token and trusted AS/resource/caller context, but **each request's sender proof** must be verified individually. If the introspection result depends on sender identity, the key must be partitioned by trusted sender context or not shared.

### 30.5. Do not downgrade DPoP to Bearer

Do not treat a DPoP-bound token as a simple Bearer because introspection returns active=true. Spring opaque Bearer defaults do not equate to full DPoP proof support per RFC 9449.

## 31. Case study 1: a very hot service token

### 31.1. Context

A batch service has 100 workers sharing **one opaque access token** for the batch-order-sync workload. Each worker sends 10 requests/s to orders-api.

~~~text
Workers:                   100
Requests/worker/s:          10
Total API requests/s:     1000
Shared token:                T
RS replicas:                 5
AS introspection latency:  150 ms
Positive cache TTL:          8 s
~~~

### 31.2. Without single-flight

While the same Token T misses the cache, each replica may receive roughly 200 requests/s. At 150 ms AS latency, many duplicate calls for Token T can exist concurrently.

### 31.3. When using Caffeine per replica

Each replica has a Caffeine instance with Cache.get atomic loader; the same key in one instance has **one pending load**. If all five replicas cold-miss at the exact same moment, there can still be five AS calls — **strictly one across the cluster is not guaranteed**.

### 31.4. Followers still consume resources

AS QPS can drop sharply, but hundreds of Servlet threads still have to wait on the pending loader. Request thread budgets, HTTP timeouts, backpressure, connection limits, and p99 latency measurements are needed.

### 31.5. If the AS revokes Token T

A cached active=true entry still within its security TTL may continue to be accepted until the TTL expires; the revocation-lag budget must be measured and approved. Do not refresh the TTL indefinitely because the token is hot.

### 31.6. Lesson learned

This is a textbook **same-key stampede**: single-flight is very useful, but does not replace availability, sender proof, authorization, or revocation controls.

## 32. Case study 2: an attacker sends many different fake tokens

### 32.1. Context

An attacker sends many requests with different token strings:

~~~http
GET /orders/123 HTTP/1.1
Authorization: Bearer random-token-001

GET /orders/123 HTTP/1.1
Authorization: Bearer random-token-002
~~~

With 50,000 different tokens, the system can create 50,000 **independent cache keys**.

### 32.2. Why cannot single-flight save the system?

Each key has at most one leader, but there are no same-key followers to coalesce. Without a Bulkhead/Rate Limiter, 50,000 loaders can overload the AS or RS.

### 32.3. Defensive design

- Limit HTTP Authorization header size.
- Rate limits per trusted Client/source/IP with anti-spoofing.
- Per-AS Bulkhead limiting concurrent introspection calls.
- Timeouts + bounded connection pools.
- AS-side caller quotas.
- Cache maximumSize/weight, admission policy.
- Consider very short, bounded negative caching **only for authoritative active=false**.
- Do not retry invalid tokens.
- Track distinct-key miss rate, AS QPS, and rejection metrics.

### 32.4. Does negative caching help?

If an attacker always uses **brand-new tokens that have never appeared before**, a negative cache barely helps because there are no hits. On the contrary, it can cause memory churn/DoS. Use negative caching only when repeated patterns are proven and with strict bounds.

### 32.5. Lesson learned

**Single-flight = eliminate duplicate work for the same key. Bulkhead/Rate Limiter = control the amount of new work.** The two mechanisms address different threats.

## 33. Case study 3: stale Redis lease writes positive cache after revocation

### 33.1. Scenario

~~~text
t0 Replica A lấy lease(T), gọi AS.
t1 AS trả active=true; A bị pause trước khi ghi cache.
t2 Lease A hết hạn.
t3 Replica B lấy lease mới, hỏi AS.
t4 AS đã revoke T; B nhận active=false.
t5 A resume, ghi active=true cũ vào Redis.
~~~

### 33.2. Cause

Lease TTL expiry does not automatically prevent an old writer from continuing to write. If the shared cache does not check generation, **an old positive result can reappear after a newer inactive observation**.

### 33.3. Risk mitigation mechanisms

- Monotonically increasing generation/fencing token.
- Atomic compare-write by generation.
- Revocation barrier/invalidation event if available.
- Bounded TTL and exp check at use time.
- Check lease ownership without deleting another owner's lease.
- Chaos test pausing a leader past lease timeout and then letting it resume.
- Scope trust context by issuer/audience/caller.

### 33.4. Limits of fencing

Fencing only prevents **stale leader write ordering** under a properly designed mechanism. If the AS returns active=true and the token is revoked immediately afterward, the result can still be stale within the cache TTL. Do not promise instant revocation via a distributed lock.

### 33.5. Lesson learned

Distributed coalescing can reduce AS calls across the cluster, but **a coordination or cache freshness bug can become an authentication bypass**. Unless there is a sufficiently large performance requirement, local single-flight is usually easier to control.

## 34. Table of common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| getIfPresent then AS call then put | Many threads miss together and call the AS | Atomic loading/single-flight |
| Creating a new cache per HTTP request | No coalescing, no hits | Shared singleton/registry |
| Global mutex for all tokens | Token A blocks token B | Coalesce per key |
| Cache key by sub | Low-scope token borrows privileges from high-scope token | Per-token fingerprint + context |
| Cache key = raw token | Credential leak via Redis/metrics | HMAC-SHA256, dedicated secret |
| Unkeyed SHA256 as public token ID | Can be correlated/guessed | HMAC + restrict logging |
| Omitting issuer/audience/caller from key | Cross-resource verification reuse | Explicit context key |
| Omitting policy version from key | Stale authorities after deployment | Invalidate/version |
| Lowercasing token before hashing | Token collision/wrong lookup | Preserve token value verbatim |
| Storing active=true without aud/exp | Missing policy, easy to over-grant privileges | Validated metadata/principal |
| Sliding cache expiration on every hit | Hot revoked token persists too long | Hard non-sliding TTL |
| TTL exceeding exp | Expired token still authenticated | TTL min bound + use-time check |
| TTL exceeding revoke budget | Unapproved revocation delay | Short max TTL/invalidation |
| Positive-caching AS timeout | Accepting an unverified token | Fail closed |
| Negative-caching timeout as inactive | Rejecting valid tokens due to outage | Classify AS errors |
| Caching failed loader as principal | Authentication bypass | Do not cache errors as success |
| Followers waiting on leader indefinitely | Thread exhaustion | Deadlines + bounded load |
| Every follower canceling the leader | Aborting shared work needed by other requests | Shared cancellation policy |
| No Bulkhead for distinct tokens | Unique-token flood crashes AS | Per-AS concurrency cap |
| Negative-caching every random token | Memory churn/DoS | Bounded, justified negative caching |
| Positive cache without maximumSize | OOM/capacity leak | Weighted/size-bounded cache |
| Jitter adding TTL past safe cap | Extending token validity | Negative jitter only |
| Unbounded refresh-ahead jobs | Refresh stampede | Per-key in-flight + quotas |
| SWR past hard security TTL | Accepting a revoked token | No serving past security deadline |
| Using Redis SET NX as the whole protocol | Stale leader race | Owner check + fencing/write order |
| Redis down falling back to active=true | Authentication bypass | Bounded direct verify or reject |
| All replicas restarting simultaneously | Cross-cluster cold wave | Rolling rollout/quota |
| DPoP token cache hit skipping proof | Sender binding bypass | Verify proof every request |
| mTLS token not checking cert | Key binding bypass | Check certificate per connection/request |
| Using only MockMvc opaqueToken() | Does not test real introspector | Raw-header/filter tests |
| Logging raw token or full principal | Credential/PII leakage | Safe structured telemetry |
| Not distinguishing AS 500 and active=false | Wrong breaker/retry/client behavior | Error taxonomy |
| Increasing TTL when AS is slow | Increasing revocation lag | Optimize AS/HA, do not fail open |

### 34.1. A tip for code review

When reviewing caching introspection, ask three independent questions:

1. **Key:** Are two requests genuinely permitted to share this entry?
2. **Freshness:** At use time, do the token and policy still have sufficient valid evidence?
3. **Concurrency:** When 1,000 requests miss together, how are actual AS calls/threads/queues bounded?

Only when all three have clear answers is the cache both safe and effective.

## 35. Test matrix for cache stampede and token security

| Scenario | Expected result |
|---|---|
| Single token miss on one request | Calls AS via delegate once |
| 20 concurrent requests with same token/context | One in-flight loader in one cache instance |
| 20 requests using two different tokens | Two independent keys, no principal mix-up |
| One token with 2 different audiences | Do not share verified entry across wrong audience |
| One token via two different introspection callers | Cache keys separated by caller context |
| Two ASes with same token string | Do not share result across different trust domains |
| Mapping policy version change | Do not reuse old principal if policy is incompatible |
| HMAC secret rotation | Generates new cache key; does not log raw token |
| Missing Authorization | Does not pick up cached principal from previous request |
| Raw token with different casing | Do not auto lower/upper-case token |
| Cache.get with same key | Atomic loader does not duplicate AS calls |
| Unsynchronized getIfPresent + put | Stress test detects duplicate calls |
| Fake delegate always active=true in tests | Must not be deployed to production |
| AS active=true and valid aud/exp | Cache validated principal with bounded TTL |
| AS active=false | Do not create positive cache entry |
| AS timeout | Do not create positive cache entry |
| AS 500 | Do not create fallback principal |
| AS returns malformed JSON | No trusted cache entry |
| AS caller credential 401/403 | Do not confuse with invalid end-user token |
| AS TLS verification fails | Do not trust response |
| Wrong audience | Reject, do not cache valid for this resource |
| Missing exp when RS requires | Reject |
| exp=now | Reject |
| exp after now but near safety margin | Can use now, do not cache beyond safe window |
| Cache hit after exp | Use-time check rejects |
| Cache hit after positive TTL | New verification required |
| Many requests just as cache entry expires | Same-key single-flight |
| Many entries with same TTL | Jitter reduces expiry wave |
| Jitter exceeding safe TTL | Test must fail |
| Sliding TTL keeping hot token alive too long | Test must fail |
| Refresh-ahead on one hot key | Only one in-flight refresh |
| Refresh-ahead AS active=false | Invalidate previous positive entry |
| Refresh-ahead AS timeout | Do not extend hard security TTL |
| Cache TTL expires during AS outage | Fail closed |
| Verified cache still valid during AS outage | Can use per policy, check exp |
| AS revocation within TTL | Stale window stays within budget |
| Scope/role policy change | Versioned cache or recheck policy |
| Token A same sub as Token B but different scope | Do not borrow authorities |
| DPoP-bound token and cache hit | Still check DPoP proof every request |
| Invalid DPoP proof / jti replay | Reject |
| mTLS-bound token wrong cert | Reject |
| 10,000 unique random tokens | Bulkhead/rate limiter protects AS |
| Negative caching unique invalid strings | No OOM/unbounded cache churn |
| Negative-cache AS unavailable | Do not mark inactive |
| Leader AS call timeout | Followers do not wait indefinitely |
| Follower timeout | Do not cancel leader if others still need it |
| Retry wave when leader fails | Bounded retry/backoff, no loop |
| Single replica hot-key miss | One loader per key on the replica |
| Multiple replicas concurrent cold miss | AS calls within cluster quota |
| Redis shared entry wrong audience | Reject |
| Redis lease expires before AS call | Correct owner/fencing handling |
| Old leader writes after new leader | Reject stale positive overwrite |
| Redis unavailable | Bounded verification or fail closed |
| AS unavailable + Redis unavailable | Do not synthesize principal |
| SecurityFilterChain uses wrong bean | Integration test detects it |
| MockMvc opaqueToken() helper | Treated only as authorization test |
| MockMvc raw Authorization | Filter and caching introspector invoked |
| WebFlux loader blocking on event loop | Test/config review detects it |
| Metrics labels containing token/fingerprint | Privacy/security test fails |
| Logs dumping Authorization/principal | Security test fails |
| Cache maximumSize too large | Memory/capacity test detects it |
| Simultaneous rollout changing policy version | Cold-wave load test/AS quota |
| AS recovers after timeout | Verified fresh state and throughput recovers |

### 35.1. Three levels of testing

~~~text
Unit tests:
  Caffeine atomic loader,
  HMAC cache keys,
  TTL/Clock boundaries,
  false positives and error propagation.

Spring integration:
  Bearer filter + raw Authorization header,
  custom OpaqueTokenIntrospector bean,
  scope/audience/exp/ownership authorization,
  HTTP exception mapping.

AS/infrastructure/chaos:
  HTTP introspection, TLS, caller auth,
  AS slow/timeout/revocation,
  Redis failover/lease fencing,
  multi-replica cold wave and unique-token flood.
~~~

### 35.2. Do not skip concurrency assertions

A test that merely calls token T twice sequentially and observes delegate calls=1 **does not prove stampede protection**. You must issue concurrent requests while the loader is waiting and assert the actual number of AS calls.

### 35.3. Do not use production secrets

Use synthetic tokens or a low-privilege staging AS; do not copy real access tokens into fixtures, screenshots, test logs, or issue trackers.

## 36. Production deployment checklist

### 36.1. Token verification boundary

- [ ] Standard OpaqueTokenIntrospector actually verifies the token via the AS.
- [ ] Introspection caller credential and AS TLS endpoint are protected.
- [ ] AS active state and token class are verified.
- [ ] Resource audience/issuer/expiration are enforced per the AS–RS contract.
- [ ] No principal is granted when the AS times out or the token is invalid.
- [ ] Scope and domain ownership are still checked at the authorization layer.
- [ ] DPoP/mTLS sender proof is still checked on every new request.

### 36.2. Cache key and data

- [ ] Cache key is based on an **HMAC token fingerprint** instead of the raw token.
- [ ] HMAC secret comes from a secure source and has a rotation plan.
- [ ] Cache key is partitioned by trusted AS/issuer.
- [ ] Cache key is partitioned by introspection caller/resource audience.
- [ ] Mapping/token policy version is included in key/invalidation.
- [ ] sub/client_id is not used as a cache key representing the token.
- [ ] Token value is kept verbatim, without speculative lowercasing/decoding.
- [ ] Untrusted HTTP headers are not used as trusted cache partitions.
- [ ] Principal attributes in memory/cache are protected.
- [ ] Cache has clear maximumSize/weight and eviction policy.

### 36.3. TTL, revocation, and refresh

- [ ] Positive TTL is capped by exp, policy TTL, and revocation budget.
- [ ] No infinite sliding TTL on cache hits.
- [ ] Cache hits are checked for exp at use time.
- [ ] Missing required exp is not fabricated.
- [ ] Jitter does not push TTL past safe bounds.
- [ ] AS timeout is not negative-cached as an inactive token.
- [ ] Stale positive entries are not extended past the hard security TTL.
- [ ] Refresh-ahead applies only to bounded hot entries.
- [ ] Refresh uses single-flight, without creating a background stampede.
- [ ] Revocation/role changes have clear invalidation or freshness budget.
- [ ] Cache policy rollout has versioning/canary.

### 36.4. Stampede/overload protection

- [ ] Atomic per-key cache loading or single-flight is actually tested.
- [ ] A shared cache instance is used per RS replica.
- [ ] Leader has AS HTTP connect/read/total timeouts.
- [ ] Followers have deadlines and do not wait indefinitely.
- [ ] Follower cancellation does not arbitrarily abort the shared leader.
- [ ] Rate limits throttle unique-token flood traffic.
- [ ] Bulkhead limits concurrent AS calls from different keys.
- [ ] Circuit breaker does not count active=false as an AS outage.
- [ ] Retries have a total deadline, and invalid tokens are not retried.
- [ ] AS-side caller quota and cluster-wide concurrency budget are measured.
- [ ] Rolling deployment avoids a synchronized cold-cache wave.
- [ ] Redis coordination, if any, is tested for leases/fencing/races.
- [ ] Redis outage does not make the system fail open.

### 36.5. Testing and operations

- [ ] Unit test: 20 concurrent same-key requests run only one loader.
- [ ] Unit test: two tokens do not share a principal.
- [ ] Test active=false, wrong audience, expired, and missing metadata.
- [ ] Test TTL with a fake ticker/Clock, without relying on long sleeps.
- [ ] Test MockMvc raw header invokes the right caching introspector.
- [ ] Test AS HTTP stub for 200/401/429/500/timeout/TLS.
- [ ] Load test cold start, synchronized expiry, and multiple replicas.
- [ ] Stress test unique random tokens and memory limits.
- [ ] Chaos test revocation while cache still holds a positive entry.
- [ ] Chaos test Redis lease stale leader/fencing.
- [ ] Monitor cache hits, loader starts, joins, AS QPS, and waiters.
- [ ] Logs/metrics do not contain raw tokens, RS secrets, or principal dumps.
- [ ] Runbook exists for load shedding/rollback when the AS experiences a stampede.
- [ ] Verify Spring Security/Caffeine Javadoc against the project's version.

## 37. Self-check questions and exercises

### 37.1. Conceptual questions

1. What is a cache stampede and why does it often occur when a cache entry expires?
2. How does a single cache miss differ from a same-key cache stampede?
3. How does a cold start differ from a synchronized expiry wave?
4. Why does a same-token miss across multiple replicas still cause multiple AS calls?
5. What is single-flight? What do the leader and followers in this mechanism do?
6. Why must single-flight be per cache key rather than using a global lock?
7. What advantage does Cache.get(key, loader) have over getIfPresent followed by put?
8. Does a single Caffeine cache instance provide distributed single-flight?
9. Why is a many-unique-token flood not solved by single-flight?
10. How does a Rate Limiter differ from a Bulkhead when AS latency increases?
11. What trusted-context dimensions does the cache key need?
12. Why can caching by sub cause privilege escalation?
13. Why is an HMAC fingerprint safer than a raw token key?
14. How does HMAC secret rotation impact cold cache behavior?
15. Does RFC 7662 require the AS to always return aud/exp?
16. How does caching a principal differ from caching raw introspection metadata?
17. How does positive TTL relate to exp and the revocation budget?
18. Why must now=exp be rejected under the expiration policy?
19. Why can sliding cache expiration allow a revoked token to remain usable for a long time?
20. How does negative-caching active=false differ from negative-caching an AS timeout?
21. Can TTL jitter replace single-flight?
22. How does refresh-ahead differ from serve-stale-after-hard-expiry?
23. Why are follower deadlines and cancellation necessary?
24. Can DPoP/mTLS proof be cached as verified forever?
25. Is Redis SET NX PX sufficient to guarantee no stale writer?
26. What problem does a fencing token solve and what does it not solve?
27. When the AS returns active=false but clients keep retrying, should the circuit breaker open as an AS outage?
28. Why does MockMvc opaqueToken() not prove cache stampede handling?
29. Which metrics are needed to prove actual AS calls decreased?
30. If cache hits increase but stale-revoked-token acceptance increases, can the optimization be considered successful?

### 37.2. Concurrency calculation exercise

An RS replica receives 600 requests/s, of which 50% require token verification. The cache hit ratio is 80%; average AS latency is 250 ms. Assume no retries.

Tasks:

1. Estimate the number of miss attempts/s.
2. Calculate concurrency using Little’s Law if every miss becomes an AS call.
3. Suppose 50% of misses are concurrent duplicates of the same hot keys and single-flight coalesces them; discuss why the actual AS call rate may decrease but not necessarily by exactly 50% across every timeline.
4. Choose a Bulkhead cap and explain how to test p95/p99 instead of taking the average result as the default.
5. State what can happen when AS latency rises to 2 seconds.

**Hint:** 600 × 50% × 20% = 60 miss attempts/s; if all call the AS, average L≈60 × 0.25 = 15 concurrent calls.

### 37.3. Authentication bypass detection exercise

~~~java
OAuth2AuthenticatedPrincipal validate(String rawToken) {
    CachedPrincipal old = cache.getIfPresent(key(rawToken));
    if (old != null) {
        return old.principal();
    }

    try {
        return delegate.introspect(rawToken);
    } catch (Exception asUnavailable) {
        return mostRecentPrincipalForSameUser();
    }
}
~~~

Find at least four flaws:

- getIfPresent/loader is not atomic, making stampedes easy.
- No exp/TTL/aud check on cache hit.
- Most recent principal by user may belong to a **token with different scopes/audience**.
- An AS timeout was turned into a fake authenticated principal.
- Verified result or explicit cache policy/version is not stored.
- Error taxonomy between invalid token vs unavailable is masked.

**Fix:** use atomic cache loading per token/context, bounded verified TTL, use-time exp check, fail closed, and no fallback principal.

### 37.4. Distributed lock exercise

Suppose leader A acquires a lease, then pauses. The lease expires, and leader B receives active=false for a revoked token. A resumes and writes the old active=true.

Draw the timeline, propose generation/fencing + atomic compare-write, and explain why even with correct fencing **revocation lag within the positive TTL** still remains.

### 37.5. Monitoring design exercise

A system has high AS QPS. Write three hypotheses and metrics to verify them:

- Same-key stampede due to synchronized TTL.
- Unique-token flood from an attacker.
- Cache churn because maximumSize is too small.

Do not use raw tokens/subjects as labels. You can measure distinct-key counts via aggregation or privacy-preserving telemetry.

**Takeaway:** **A cache stampede is multiple concurrent requests duplicating the work of re-verifying one cache key.** With OAuth 2.0 opaque access tokens, a stampede causes a burst of **RS → AS introspection** calls, increases API latency, and exhausts threads/connections. **Single-flight/Caffeine atomic loading** should allow only one leader per token/context in one instance; followers share the still-valid verified result. **Cache keys must be safe and sufficiently contextual**, TTL must not exceed exp/revocation budget, AS errors must not treat a token as valid, and a cached principal does not replace domain authorization or per-request DPoP/mTLS proof. For many unique tokens, use **Bulkhead/Rate Limiter/timeouts**; for multiple replicas, account for the cluster budget and only use distributed coordination once leases/fencing/freshness are fully verified. When valid authentication evidence no longer exists, **fail closed**, and never use a fallback principal or stale result past the security deadline.

## Official references

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active and metadata response, caller authorization.
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer credential and token security considerations.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth access token, Client/RS/AS.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): target resource/audience restriction.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender constraint and DPoP proof.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound access tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security recommendations.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection/principal configuration.
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): introspect(String) contract.
- [Spring Security — SpringOpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html): standard HTTP introspection.
- [Spring Security — Spring MVC OAuth 2.0 Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): fake opaqueToken test principal and testing limitations.
- [Spring Security — Reactive Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): ReactiveOpaqueTokenIntrospector.
- [Caffeine Wiki — Population](https://github.com/ben-manes/caffeine/wiki/Population): atomic cache loading and cache.get.
- [Caffeine Wiki — Eviction](https://github.com/ben-manes/caffeine/wiki/Eviction): expiration and bounded cache policies.
- [Caffeine — Expiry Java API](https://www.javadoc.io/doc/com.github.ben-manes.caffeine/caffeine/latest/com.github.ben-manes.caffeine/com/github/benmanes/caffeine/cache/Expiry.html): variable expiration per entry.
- [Redis — SET command](https://redis.io/docs/latest/commands/set/): NX/PX lease primitives.
- [Resilience4j — Bulkhead](https://resilience4j.readme.io/docs/bulkhead): bounded AS concurrency.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): access-control risks.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): avoiding credential logging.

**Version note:** Java/Spring Security/Caffeine/Redis APIs change by BOM and runtime. The examples present architecture and contracts on modern Spring Security; during implementation, check specific Javadocs/versions, build the AS–RS metadata contract, check cache settings, timeout/error mapping, and run concurrency + integration/chaos tests. This article only completes STEP 4 on content and does not replace the STEP 6 specialist Content QA pass.