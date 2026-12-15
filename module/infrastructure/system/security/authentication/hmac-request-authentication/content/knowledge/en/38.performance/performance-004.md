# Key Lookup Cost in HTTP Request HMAC Authentication

## 1. The Problem: Finding the Secret Before Verifying the Signature

In the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module, the client and server use a **shared secret** to generate and verify an HMAC over an agreed **canonical request**. The canonical request may include the HTTP method, URI, headers, and/or body digest. To block forged and replayed requests, the verifier must also validate the timestamp, nonce, and key state during rotation, and bind the correct client/tenant identity before passing the request to the **authorization** layer.

In the **Performance** chapter, the **Key Lookup Cost** lesson analyzes a practical question: **on each incoming request, how many resources does the server spend locating the key/secret used to verify the HMAC?**

Suppose a partner sends:

~~~http
POST /api/signed/payments?source=partner HTTP/1.1
X-Key-Id: merchant-a-key-v3
X-Timestamp: 2026-11-28T03:30:00Z
X-Nonce: 8f974195-8aa5-46f8-8ce0-00d693c46730
X-Signature: <base64-hmac-sha256>
Content-Type: application/json

{"amount":125000,"currency":"VND"}
~~~

The server must look up `merchant-a-key-v3` from a trusted source to obtain its secret, permitted algorithm, owning client/tenant, active/revoked status, and validity window. In most cases, computing HMAC-SHA256 over a small payload is relatively cheap compared to querying a database, Redis, secret manager, or HSM over the network. However, **there is no fixed ratio for all systems**: large bodies, remote HSMs, secret-management service quotas, network distance, and implementation details all shift the cost breakdown.

After this lesson, learners will be able to:

1. Decompose authentication latency to isolate how **key lookup** affects p50, p95, p99, and throughput.
2. Choose between direct lookup, bounded caching, preloading, single-flight, and secret management models.
3. Preserve **key rotation, revocation, tenant isolation, TTL, and fail-closed behavior** while optimizing.
4. Prevent attackers from turning unauthenticated `X-Key-Id` values into query storms or cache/metric cardinality explosions.
5. Design metrics, benchmarks, and tests to evaluate performance gains **without breaking HMAC correctness**.

> This lesson covers the performance **of the key retrieval step**, not how to bypass HMAC. Code snippets and figures below only illustrate the model; benchmark on your actual environment, payload sizes, and key store.

## 2. Where Does Key Lookup Sit in the Pipeline?

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Bound size and check headers]
    B --> C{Timestamp matches contract?}
    C -- No --> R[401; do not run business logic]
    C -- Yes --> D[Read untrusted key ID]
    D --> E{Lookup key per policy}
    E -- Cache hit --> F[Key metadata + still-permitted key material]
    E -- Cache miss --> G[Lookup store / KMS / HSM]
    G -- Not found --> R
    G -- Unavailable --> U[503; fail closed]
    G -- Found --> F
    F --> H[Check validity / key state]
    H -- Invalid --> R
    H -- Valid --> I[Build canonical and verify HMAC]
    I -- Invalid --> R
    I -- Valid --> J[Atomic nonce claim]
    J -- Replay --> R
    J -- Nonce store error --> U
    J -- Success --> K[Authentication from server data]
    K --> L{Authorization: scope / tenant / resource}
    L -- Insufficient permission --> M[403]
    L -- Permitted --> N[Business handler]
~~~

This order is **illustrative**. Timestamps may be checked before key lookup to drop clearly expired requests, or a contract may require signature verification before deciding on the timestamp to reduce observable differences. Regardless of order, an `X-Key-Id` not yet verified by HMAC remains **client-declared data**; lookup alone does not prove identity.

**Never copy client ID/tenant/authority directly from request headers into `Authentication`.** Metadata tied to the key must come from the key store and be used to authenticate/bound permissions. After HMAC, authorization still determines the actual allowed operations. The nonce should be claimed atomically **after the signature is valid** so attackers cannot consume nonces with forged requests.

## 3. Decomposing Cost to Measure the Right Bottleneck

For a single request, total security protection time can be broken down as:

~~~text
T_security =
    T_input_validation
  + T_key_resolution
  + T_canonicalization_and_hash
  + T_hmac_verify
  + T_nonce_claim
  + T_authentication_context
  + T_authorization
~~~

Some intervals may overlap in asynchronous designs, so the sum above is only a **critical-path explanatory model**, not a mandatory sum of every metric timer. If a filter reads the body and looks up the key in parallel, span and end-to-end latency measurements must reflect true dependencies.

`T_key_resolution` itself may comprise:

~~~text
T_key_resolution =
    T_cache_check
  + (if cache miss) T_network
  + T_store_queue
  + T_store_query_or_crypto_operation
  + T_deserialization
  + T_policy_and_validity_check
~~~

An approximate **mean** model when caching is used:

\[
E[T_{\mathrm{lookup}}] \approx h\,T_{\mathrm{hit}} + (1-h)\,T_{\mathrm{miss}}
\]

where `h` is the hit ratio of **lookups eligible to use the cache**. This formula does not predict p99: tail latency depends on miss clustering, concurrency, queueing, retries, connection limits, and stampede protection.

Purely hypothetical example: local cache hits are nearly instantaneous, whereas a small fraction of misses call a secret manager over the network. At thousands of requests per second, **even a small miss rate can generate significant I/O and cost**. Never treat illustrative numbers as SLO targets; measure actual hit/miss rates, lookup durations, and store load.

### 3.1. Do Not Look Only at p50

| Metric | What It Shows | What to Watch Out For |
|---|---|---|
| p50 lookup duration | Typical latency; usually reflects cache hits | Can hide very slow misses |
| p95/p99 lookup duration | Impact of remote lookups, overload, or cache churn | Needs adequate samples and proper histograms |
| Cache hit ratio | Fraction of requests avoiding backend lookup | A high ratio can still mask a low-traffic failing key group |
| Miss/eviction rate | Effectiveness of cache size and TTL | Spikes may stem from rollouts, rotations, or random key IDs |
| In-flight remote lookups | Concurrent load pressing DB/KMS | Multiple requests missing the same key cause a stampede |
| Lookup error/timeout rate | Do backend issues disrupt authentication? | Errors must never be treated as "key does not exist" |
| Key staleness/revocation lag | Does the cache accept keys no longer valid? | Latency gains must never override revocation requirements |
| End-to-end authentication latency | Performance actually experienced by callers | Nonce store and body hash may be separate bottlenecks |

When evaluating performance, **measure tail latency of both the request and the lookup**. A fast average lookup does not imply fast request p99, because requests may still read large bodies or claim nonces over Redis.

## 4. Key Retrieval Strategies and Trade-Offs

| Strategy | Pros | Risks / Costs | Appropriate When |
|---|---|---|---|
| Direct lookup every request | Very fresh key state; simple cache logic | Adds network I/O, load, latency, and service cost per request | Low QPS or ultra-strict key policy |
| In-memory TTL cache | Fast hits; reduces key-store load | Stale keys, heap usage, per-replica divergence | Keys are reused repeatedly with invalidation/revocation mechanisms |
| Distributed cache | Replicas share lookup results | Extra network hop, staleness at both cache and origin | High replica count, shared metadata, clear policy |
| Preload permitted keys | Eliminates hot-path misses | Hard to refresh, large key sets; spreads secrets widely | Small, controlled key set with safe updates |
| Direct secret manager/KMS | Secrets stay centralized or unexported; access audit | Latency, quotas, cost, availability, rate limiting | Required by policy/crypto boundary |
| Remote HSM/KMS MAC | Secrets never leave secure boundary | Every verify becomes a remote crypto op, limited throughput | High physical/regulatory key protection |

**Caching metadata and caching secrets are separate decisions.** An application may cache state/tenant/secret references while still calling an HSM to verify the MAC. If secrets are exported for local HMAC computation, secret caching must account for memory protection, process permissions, heap dumps, rotation/revocation, and multi-node copies. Do not pull secrets into every pod by default just to speed things up.

A common architecture:

~~~mermaid
flowchart LR
    R[Request with key ID] --> V[HMAC verifier]
    V --> L[Bounded in-memory key cache]
    L -->|Hit| A[Check validity + verify]
    L -->|Miss| S[Trusted key repository / secret manager]
    S -->|Found| L
    S -->|Unavailable| F[Fail closed]
    A --> N[Nonce store, authorization]
~~~

**Do not add a cache before verifying canonical contract correctness.** Caching cannot fix signing errors on method/URI/header/body through a gateway; it only changes how the key is fetched. The best optimization preserves exact semantics.

## 5. Key ID Is Untrusted Input: Protect Before Lookup

An attacker can send bursts of nonexistent `X-Key-Id` values to force the service to query the key store on every request. This is **lookup amplification**: each cheap HTTP request turns into an expensive internal query, potentially exhausting KMS or secret manager quotas.

Guardrails required:

1. **Require exactly one key ID**, validating size, charset, control characters, format, and version before any I/O. Reject duplicate headers rather than letting the framework pick first or last.
2. **Bound body, headers, and connections** at both ingress and service so body reading or unbounded parsing cannot exhaust resources before lookup.
3. **Rate limits and concurrency limits** on HMAC routes, especially pre-authentication; a limit keyed by self-declared key ID can be bypassed by randomizing key IDs.
4. **Never use raw key ID as a metric label**, cache name, thread name, or unsanitized log string. Metrics use bounded outcome, route ID, service, and error class.
5. **Cap cache entries** via maximum size/weight; do not let random key IDs fill millions of negative entries.
6. **Never scan all secrets in the system** when a key ID is missing. Key lookup must follow a deterministic identifier path restricted by access/tenant scope.

If key IDs are only unique within a tenant, determine the tenant **from a trusted source** (e.g., bound route/contract or an identifier authenticated at a separate layer) before looking up by composite key. Never trust a self-declared `X-Tenant-Id` to select the key namespace and construct a principal. An alternative design uses globally unique key IDs and derives the tenant from the server-side key record after verification.

## 6. Cache TTL, Rotation, and Revocation: The Security Trade-Off

Caching lowers latency but can cause a service to accept a recently revoked key. For HMAC, this is not merely stale dashboard data: **a revoked secret can still authenticate new requests** as long as the cache treats it as active.

### 6.1. Timestamps That Must Be Distinguished

- `notBefore`: when the key is allowed to start being used.
- `notAfter`: when the key expires per policy.
- `revokedAt`: when an administrator immediately disabled the key.
- `loadedAt`: when a cache entry was fetched from the trusted source.
- Cache `refreshAt/expiresAt`: when to re-query the source or reject stale copies.

**Cache TTL bounds data staleness, not key validity.** An unexpired cache entry does not guarantee the key is still active; before verification, check `notBefore`/`notAfter` and current validity state. Conversely, cache entry expiration does not mean the key was revoked: it simply must be resolved again before authenticating.

A cache policy may use:

~~~text
cacheLifetime = min(
    maximumConfiguredCacheTTL,
    timeUntilKeyNotAfter,
    maximumAcceptedRevocationStaleness
)
~~~

This is a conceptual model, **not an instant revocation solution**. If "immediate revocation" is required, TTL capping alone is insufficient; reliable push invalidation or online rechecks are needed, alongside defining behavior when the invalidation channel is severed. Never accept old keys under **stale-if-error** if doing so violates revocation policy.

### 6.2. Key Rotation and Multi-Replica Caches

Example with old key `K1` and new key `K2` belonging to one client:

~~~text
T0: K1 active
T1: create K2, begin overlap
T2: client switches to signing with K2
T3: K1 overlap ends or K1 is revoked
~~~

During overlap, the verifier accepts **only key IDs valid under policy**, never sequentially trying `K1`/`K2` until a MAC matches. Once `K1` is revoked, all replicas must apply the new state within the designed revocation lag; if one replica retains `K1` longer, authentication becomes inconsistent.

Critical tests: revoke a key then send requests to **all** replicas, simulate dropped invalidation messages, deployment rollbacks, warm/cold caches, and clock skew. If the key store stops responding, do not arbitrarily use stale keys just to preserve uptime.

### 6.3. Negative Caching: Useful Yet Easily Abused

When a key ID does not exist, a negative cache can avoid repeated lookups for the same value:

~~~text
resolve("unknown-id")
  → store returns NOT_FOUND
  → cache absence for a short bounded period
  → repeated identical requests avoid extra store lookup
~~~

Requirements:

- Use a **short TTL** and **maximum entry cap**, since newly created keys may remain rejected while negative entries persist.
- Never turn key-store timeouts/5xx into `NOT_FOUND` for caching. `NOT_FOUND` is recorded only when lookup succeeded and the origin confirmed absence.
- Rate-limit requests with random key IDs; negative caching cannot stop an attacker generating a fresh key ID every request.
- Do not let negative caching or HTTP responses reveal whether a key ID exists. Externally, unknown keys and bad MACs typically return a uniform 401 per policy.
- Account for consistency when creating/rotating keys: invalidate or cap negative TTL so newly issued keys are not rejected for long.

## 7. Thundering Herd, Single-Flight, and Backpressure

When a popular secret's TTL expires, thousands of concurrent requests may miss and query the same key ID. Without coalescing misses, a single cache expiry multiplies into thousands of queries, creating a **cache stampede**.

~~~text
Without single-flight:
  request 1 ─┐
  request 2 ─┼─> same key ID ─> N network lookups
  request N ─┘

With single-flight:
  request 1 ─┐
  request 2 ─┼─> same key ID ─> 1 in-flight lookup ─> many waiters
  request N ─┘
~~~

**Single-flight** coalesces in-flight lookups for the **same cache key** into one shared future/`Mono` within design bounds. It does not replace:

- Limits on how many distinct key IDs can be queried concurrently.
- Individual lookup timeouts and deadlines.
- Circuit breakers or bulkheads protecting the key store under overload.
- Cancellation policies when no waiters remain and bounded waiter queue memory.
- Timely invalidation handling; a slow lookup started before revocation must not overwrite newer state and resurrect the key.

When key IDs constantly vary, single-flight offers almost no benefit; **admission control** and rate limiting are required. When cache misses are very slow, piling up waiting requests can exhaust threads/connections/memory before HMAC CPU saturates.

### Spring MVC and Spring WebFlux

- **Servlet/MVC:** use bounded data sources and connection pools with explicit timeouts; prevent a request from holding a thread too long on lookup. Consider caching/single-flight before infinitely raising thread pools.
- **WebFlux:** use non-blocking reactive drivers/clients for Redis/database/key services; never call `block()` on the Netty event loop. If a dependency only offers a blocking API, isolate it on a bounded scheduler with load limits rather than wrapping `Mono.just(...)` and pretending synchronous I/O is reactive.

In both stacks, a healthy system **rejects in a controlled way** when unable to verify safely rather than falling back to "allow the request if key lookup is slow."

## 8. Java 17+ Example: Distinguishing Key Not Found from Store Unavailable

This example uses Spring WebFlux/Reactor to demonstrate the **asynchronous** path and lookup measurement. Key record, repository, and scoping are simplified; this snippet is not a full HMAC verifier implementation.

~~~java
import java.time.Instant;
import reactor.core.publisher.Mono;

public record HmacKeyMetadata(
        String keyId,
        String clientId,
        String tenantId,
        Instant notBefore,
        Instant notAfter,
        boolean revoked,
        String secretReference) {
    // secretReference is only an internal reference, not the shared secret.
}

public interface ReactiveHmacKeyRepository {
    // Mono.just(record): record found.
    // Mono.empty(): lookup succeeded and key does not exist.
    // Mono.error(...): infrastructure unavailable or lookup failed.
    Mono<HmacKeyMetadata> findByKeyId(String keyId);
}
~~~

The resolver class separates **key absent** from **unable to look up**:

~~~java
import java.time.Clock;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.authentication.BadCredentialsException;
import reactor.core.publisher.Mono;

public final class HmacKeyResolver {
    private final ReactiveHmacKeyRepository repository;
    private final Clock clock;

    public HmacKeyResolver(
            ReactiveHmacKeyRepository repository, Clock clock) {
        this.repository = repository;
        this.clock = clock;
    }

    public Mono<HmacKeyMetadata> resolveActive(String keyId) {
        return Mono.defer(() -> repository.findByKeyId(keyId))
                // Only infrastructure errors are later mapped to 503.
                .onErrorMap(error -> new AuthenticationServiceException(
                        "Key lookup unavailable", error))
                .switchIfEmpty(Mono.error(
                        new BadCredentialsException("Invalid HMAC credentials")))
                .flatMap(key -> {
                    var now = clock.instant();
                    boolean permitted = !key.revoked()
                            && !now.isBefore(key.notBefore())
                            && now.isBefore(key.notAfter());
                    return permitted
                            ? Mono.just(key)
                            : Mono.error(new BadCredentialsException(
                                    "Invalid HMAC credentials"));
                });
    }
}
~~~

Key points:

1. `Mono.empty()` means **"does not exist"** only when the repository actually returns a successful empty result. Timeouts/network drops must be `Mono.error(...)`; never use `onErrorReturn(null)` or turn errors into unknown key.
2. `onErrorMap` sits **before** `switchIfEmpty`/`flatMap` so it does not turn the resolver's own `BadCredentialsException` into a store outage.
3. Validity windows are checked at key-usage time, not just at cache-insertion time. If a separate revocation channel exists, correctness depends on reflecting revocations promptly.
4. The secret has not yet been fetched from `secretReference`; a real design requires a layer authorized to access secrets or a MAC-computing service. Never log secret references, raw key IDs, or key record details in HTTP errors.
5. The signature must still be verified over the **contract-compliant canonical request** with timing-safe byte comparison; only then claim the nonce and build `Authentication`. The resolver does not grant authority itself.

**Limitations of the example:** lacks body buffering, caching, nonce store, error handler, and distributed invalidation. Complete those components before production use. `keyId` must undergo format/size/single-header validation at the HTTP layer before calling `resolveActive`.

### 8.1. Instrumenting Lookup with Micrometer

Metrics should record outcomes from a bounded set of values, never using key ID/tenant ID as tags. You can instrument **repository lookup** separately from **cache lookup** to distinguish cache hits from remote misses:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import reactor.core.publisher.Mono;

public final class MeteredKeyLookup {
    private final ReactiveHmacKeyRepository repository;
    private final MeterRegistry registry;

    public MeteredKeyLookup(
            ReactiveHmacKeyRepository repository, MeterRegistry registry) {
        this.repository = repository;
        this.registry = registry;
    }

    public Mono<HmacKeyMetadata> find(String keyId) {
        // Mono.defer creates an independent measurement per subscription.
        return Mono.defer(() -> {
            long started = System.nanoTime();
            AtomicReference<String> outcome =
                    new AtomicReference<>("cancelled");

            return repository.findByKeyId(keyId)
                    .doOnNext(found -> outcome.set("found"))
                    .switchIfEmpty(Mono.defer(() -> {
                        outcome.set("not_found");
                        return Mono.empty();
                    }))
                    .doOnError(error -> outcome.set("error"))
                    .doFinally(signal -> Timer.builder("hmac.key.lookup.duration")
                            .description("Trusted key repository lookup duration")
                            .tag("outcome", outcome.get())
                            .register(registry)
                            .record(System.nanoTime() - started,
                                    TimeUnit.NANOSECONDS));
        });
    }
}
~~~

This class measures **repository lookup time** per subscription with `found/not_found/error/cancelled`. It does not measure cache hits automatically: to separate caching, instrument the cache layer separately and distinguish "request hit," "load," and "coalesced waiter" as distinct measurements. In production instrumentation, test cancellation behavior and terminal signals so each subscription records exactly one outcome.

In real observability systems, configure percentile histograms/SLO buckets as needed and avoid creating labels from raw requests. Investigation logs may correlate using a trusted gateway request ID, but **request ID must not be a metric tag**.

## 9. Illustrative Cache Design: Lookup, Refresh, and Invariants

Pseudocode for a bounded cache with single-flight:

~~~text
resolve(keyId):
    validateKeyIdShapeAndSize(keyId)
    scope = trustedLookupScope(keyId)      // never take authority from self-declared header
    cacheKey = scope + keyId

    if cache.getFresh(cacheKey) exists:
        assertKeyValidityAtCurrentTime(cacheEntry)
        return cacheEntry

    if concurrencyBudgetExhausted:
        failUnavailableOrRejectByPolicy   // never bypass

    result = singleFlight(cacheKey, () ->
        trustedRepository.lookup(cacheKey) with bounded timeout)

    if result == FOUND:
        checkVersionAndRevocationPolicy(result)
        cacheForBoundedTTL(result, keyNotAfter, allowedStaleness)
        return result

    if result == NOT_FOUND:
        optionallyNegativeCacheWithShortTTLAndBoundedSize(cacheKey)
        rejectAsInvalidCredential

    if result == UNAVAILABLE:
        doNotCacheAsNotFound
        failClosedAsServiceUnavailable
~~~

**Do not copy verbatim into production.** Choices of TTL, revocation propagation, single-flight, in-flight limits, and deadlines must align with security policy. In particular, a stale result returning **after a revocation message** must not be permitted to overwrite the cache with `active` status.

Questions to answer during review:

| Question | Why It Matters |
|---|---|
| Does the cache store secrets or only metadata/references? | Determines secret blast radius, heap dump exposure, and read permissions |
| Is the key ID globally unique? | Prevents picking the wrong tenant's key |
| Which entries must never be cached? | Infrastructure errors, malformed records, anomalous policy states |
| What are the max TTL and invalidation mechanism? | Bounds acceptance window of revoked/expired keys |
| If refresh fails, is stale data used? | Risks accepting a revoked credential |
| Max cache size/weight and eviction? | Defends against memory exhaustion via random key IDs |
| Is single-flight scoped by scope/version? | Prevents sharing results across tenants or key epochs |
| How are secrets cleared/replaced on invalidation? | Minimizes secret lifetime in process memory |
| Are concurrent remote calls capped? | Prevents taking down the secret store during stampedes |
| What if policy is out of sync across replicas? | Prevents inconsistent key acceptance across nodes |

## 10. Optimizations Must Not Break Security

### 10.1. Fast Reject Is Not Full Authentication

Checking missing headers, bad versions, out-of-window timestamps, or oversized bodies **can avoid expensive lookups**. However:

- Timestamp/nonce/headers at that stage do not yet carry a valid signature; logs/metrics must mark these as pre-auth, not confirmed partner identities.
- Invalid signatures, nonexistent keys, and revoked keys should produce sufficiently uniform HTTP responses per policy to avoid acting as a key enumeration oracle.
- Never skip signature verification even on a key cache hit; caching only replaces the secret source.
- Never skip the nonce to save one Redis I/O: a valid HMAC signature can still be replayed.
- Never reuse `Authentication` from a previous request solely because the key ID matches; each request must bind method/URI/headers/body/timestamp/nonce per contract.

### 10.2. Key Selection and Canonical Request Must Align

If the client signs `X-Key-Id` in the canonical string, the verifier must use the **exact agreed representation**. A proxy modifying the key ID, duplicate headers, or divergent parser normalization can cause the service to look up one secret while verifying against different data. That is a contract/trust-boundary bug, not a cache issue.

When a proxy rewrites a public URI to an internal path, the service must reconstruct the canonical request using the exact protected public target or agreed logical route—not merely cache the key and ignore path mismatches. A valid HMAC does not prove `payments:write` permission or resource ownership.

### 10.3. Infrastructure Failures Must Fail Closed

| Condition | Suggested Response | What Must Never Be Done |
|---|---|---|
| Key nonexistent or revoked | 401 per API | Disclosing whether the key exists |
| Wrong MAC with active key | 401 | Trying every key/secret to find a match |
| Invalid timestamp/nonce | 401 | Skipping replay checks for speed |
| Key store timeout/unavailable | 503 or corresponding system error | Using stale credentials against policy or treating errors as "not found" |
| Nonce store unavailable | 503 or corresponding system error | Letting signed requests through |
| Valid key but missing authority | 403 | Granting permission merely for cache hit or valid signature |
| Body exceeds limit | 413 | Unbounded buffering before lookup |

When both the key cache and secret manager fail, any decision to use cached data must **comply with a pre-evaluated staleness/revocation policy**; never automatically "serve stale on error" solely to improve p99. If the model requires immediate revocation, a sufficiently reliable mechanism to determine current state is mandatory.

## 11. Benchmark and Testing Plan

To compare strategies, test the same HMAC contract, client/key set, payloads, and nonce store configuration. Never use a mock repository returning instantaneously to draw conclusions about remote key lookup performance.

### 11.1. Recommended Workloads

| Workload | Goal |
|---|---|
| 100% hot keys, warm cache | Measure hit overhead and verification CPU |
| Mixed hot/cold keys with controlled hit ratio | Measure miss rate, backend QPS, and p95/p99 |
| Many distinct nonexistent key IDs | Evaluate random-key abuse and negative-cache churn |
| Hot key just expired TTL under spike | Test stampede/single-flight |
| Cold cache after deployment/scale-out | Test warm-up, store self-protection, and readiness |
| Add/revoke keys under heavy load | Measure policy propagation and acceptance correctness |
| KMS/DB elevated latency or partial timeouts | Verify deadlines, bulkheads, no hung requests |
| Complete key-store outage | Verify fail-closed behavior and status codes, zero side effects |
| Two or more replicas behind gateway | Test isolated caches, invalidation, tenants, and shared nonce store |
| Bodies from small up to limit | Identify whether body hashing or key lookup is the true bottleneck |

**Comparisons must hold conditions constant:** concurrency, ramp-up, duration, payload sizes, key distribution, network latency, replica count, rate limits, and crypto provider. Run long enough to observe cache expiry and refresh, not just while the cache is warm.

### 11.2. Metrics to Collect

- End-to-end HTTP latency: p50, p95, p99, throughput, error rate, and business completion rate.
- Key lookup latency split by `cache_hit/cache_miss` and `found/not_found/error`, with an explicit measurement schema.
- Secret manager/DB/KMS QPS, connection pool, quotas, throttling, and timeouts.
- Cache hits/misses, evictions, weight, entry count, stale/invalidation events, in-flight loads.
- CPU/memory/GC, thread pool or Netty event-loop saturation; queued requests.
- Nonce store latency and replay rejections to ensure key-lookup optimizations do not hide anti-replay costs.
- Security invariants: revoked keys rejected, tenant isolation, accurate 401/403/503 responses, **zero side effects on rejected requests**.

### 11.3. Key Lookup Testing Example in Java

Unit tests should use `Clock.fixed` and a fake repository to isolate branches:

~~~java
// Illustrative pseudocode using Reactor StepVerifier and a fake repository.
// Create an HmacKeyMetadata that is active at the fixed clock instant.
when(repository.findByKeyId("key-active"))
        .thenReturn(Mono.just(activeKey));
StepVerifier.create(resolver.resolveActive("key-active"))
        .expectNext(activeKey)
        .verifyComplete();

// Not found -> credential error, not 503.
when(repository.findByKeyId("key-unknown"))
        .thenReturn(Mono.empty());
StepVerifier.create(resolver.resolveActive("key-unknown"))
        .expectError(BadCredentialsException.class)
        .verify();

// Store failure -> AuthenticationServiceException, must fail closed.
when(repository.findByKeyId("key-timeout"))
        .thenReturn(Mono.error(new RuntimeException("store unavailable")));
StepVerifier.create(resolver.resolveActive("key-timeout"))
        .expectError(AuthenticationServiceException.class)
        .verify();

// Revoked / notBefore / notAfter -> reject even if entry remains in cache.
~~~

This is a **snippet**, not a standalone runnable JUnit file; declare the fake repository, `activeKey`, and resolver per fixture. In integration tests, use a production-like key store and gateway to catch cache staleness, invalidation races, and proxy signature mismatches.

### 11.4. Security and Performance Acceptance Checklist

- [ ] Baseline captured before optimization; p50/p95/p99 known for lookup, verification, and full request.
- [ ] Correct key/tenant/algorithm selected—no trial-and-error across secrets, and key ID never treated as identity before verification.
- [ ] `X-Key-Id` input bounded in length/syntax/uniqueness prior to lookup.
- [ ] Cache has max entries/weight, TTL, eviction metrics, and concurrent remote load limits.
- [ ] Infrastructure errors are never cached as "unknown key"; stale cache never bypasses revocation.
- [ ] Key rotation/revocation synchronizes fast enough across all replicas per defined requirements.
- [ ] Tests cover warm/cold cache, TTL expiry, stampede, random key IDs, and key-store timeouts.
- [ ] Authn still verifies canonical method/URI/headers/body, timestamp, and atomic nonce.
- [ ] Authz still checks scope/tenant/resource after signature success.
- [ ] 401/403/413/503 match root causes; error paths never invoke handlers or create side effects.
- [ ] Metrics use bounded tags (outcome, route ID, service)—never log secrets, raw signatures, or unauthenticated key IDs.
- [ ] Benchmarked with production-equivalent workloads and network paths; optimization not judged solely by cache hit ratio.

## 12. Summary

**Key lookup cost** is not just finding a key: it can entail network I/O, queueing, KMS/secret manager quotas, policy synchronization, and full-request tail latency. Caching, preloading, and single-flight lower this cost, yet introduce risks of **stale keys, delayed revocation, cache stampedes, and abuse via unauthenticated key IDs**.

A sound design measures the actual critical path, bounds resources before lookup, chooses appropriate TTL/invalidation policies, and preserves security boundaries: **keys must be valid, HMAC must match the canonical request, nonces must prevent replay, authorization must remain independent, and unverifiable failures must fail closed**. Consider an optimization successful only when it both lowers latency/backend load **and passes tests for key rotation, revocation, tenant isolation, and side effects**.
