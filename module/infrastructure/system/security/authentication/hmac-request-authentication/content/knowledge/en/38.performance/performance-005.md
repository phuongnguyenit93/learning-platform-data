# Key Metadata Caching: Optimizing HMAC Key Lookup Without Weakening Security

## 1. Context and Goals

The `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module covers authenticating HTTP requests via **HMAC with a shared secret**. Client and server agree on a **canonical request** comprising the HTTP method, URI/query, headers, and/or body per the signing contract. The server locates the matching key, verifies the signature, checks timestamp/nonce for replay protection, manages key rotation, handles proxy/gateway transformations, and only then decides access rights.

In this workflow, key lookup can become a bottleneck. If every HTTP request queries a remote database or secret registry for HMAC key metadata, authentication latency rises with network delay, connection pool saturation, and system load. **Key metadata caching** cuts expensive lookups, yet stale cached entries can let a revoked key continue authenticating or cause a newly activated key to appear nonexistent.

This lesson belongs to the **Performance** chapter, specifically addressing **Key Metadata Caching**. It focuses on **caching HMAC key-management metadata**, not arbitrary "cache keys" used to index generic objects. After this lesson, learners can:

1. Distinguish metadata, secret material, key identifiers, authentication results, and nonce state.
2. Select cache scope, cache key, TTL, negative caching, and eviction suited to key rotation.
3. Understand precisely what TTL and invalidation **do not guarantee**, especially for emergency revocation.
4. Apply Caffeine/Spring to cut synchronous lookups and design asynchronous caches for WebFlux.
5. Avoid cache stampedes, sensitive data leaks, tenant confusion, and unbounded cardinality growth.
6. Measure hits/misses/latency, test refresh-vs-revoke races, and re-verify 401/403 behavior.

> Examples use Java 17+, Spring Security 6.x, Spring Boot 3.x, and Caffeine. TTL values, memory caps, and overlap durations are **illustrative parameters**, not mandatory production standards. Freshness policies must derive from actual key revocation requirements.

## 2. Where Does Key Lookup Sit in the HMAC Flow?

```mermaid
flowchart TD
    A["Client sends method, URI, headers, body, and HMAC"] --> B["Gateway / proxy if present"]
    B --> C["Spring Security authentication filter"]
    C --> D["Validate key ID and signed metadata"]
    D --> E{"Metadata cache"}
    E -- "HIT" --> H["Candidate key metadata"]
    E -- "MISS" --> F["Authoritative key registry"]
    F --> G{"FOUND?"}
    G -- "No" --> X["Authentication rejected"]
    G -- "Yes" --> E2["Cache if policy permits"]
    E2 --> H
    H --> I{"State, scope, validity, policy revision?"}
    I -- "Invalid" --> X
    I -- "Valid" --> J["Fetch secret safely and verify HMAC"]
    J --> K{"Signature, timestamp, nonce all valid?"}
    K -- "No" --> X
    K -- "Yes" --> L["Authenticated Authentication"]
    L --> M{"Authority / tenant / resource?"}
    M -- "No" --> N["403 Forbidden"]
    M -- "Yes" --> O["Handler / service"]
    X --> P["401 per authentication contract"]
```

A `metadata cache HIT` only states that the resolver found a **candidate record**. It **does not prove**:

- The key is currently permitted for use.
- The client actually possesses the corresponding shared secret.
- The canonical request and HMAC signature are valid.
- The timestamp is within the allowed window and the nonce is unused.
- The client has authority for the operation on the endpoint/tenant/resource.

Never construct `Authentication` solely from `keyId` or from a cached record. A key ID from an HTTP header is **untrusted input**, even when forwarded intact by a gateway.

## 3. What Gets Cached, and What Does Not?

### 3.1. Data Classification

| Data | Example | Should It Be Cached in Key-Metadata Cache? |
| --- | --- | --- |
| **Opaque key reference** | `key_version_004` | Yes, used internally; verify scope and bounds |
| **Client/key family reference** | `client_35a`, `family_b7` | Yes, as managed metadata |
| **Key lifecycle state** | `ACTIVE`, `RETIRING`, `REVOKED` | Yes, but **highly freshness-sensitive** |
| **Validity window** | `notBefore`, `acceptUntil` | Yes; must check against server clock on every request |
| **Policy/config revision** | `revision=187` | Yes, used to detect stale cache entries |
| **Registry-assigned permissions or scopes** | `ORDER_READ`, tenant scope | Can be short-cached, but needs separate invalidation on permission changes |
| **Vault secret reference** | Opaque vault identifier | Yes, with proper access controls; never log sensitive values |
| **Plaintext shared secret** | HMAC signing bytes | **Do not put in metadata cache by default** |
| **HMAC signature / expected signature** | Hex/base64 MAC | No; must compute/verify per request |
| **Full canonical request / raw body** | Method + URI + signed data | No; may contain sensitive data |
| **Used nonces** | Nonces from prior requests | No; use a replay store with atomic check-and-record |
| **Request `SecurityContext`/Authentication** | Authenticated principal | No; every HTTP request must be authenticated |

**Key point:** A key metadata cache and a secret-material cache have different risk boundaries. This lesson prioritizes caching **metadata and references**, not shared secrets. If performance requirements force in-memory secret caching, treat it as a separate security decision: restrict permissions/processes, TTL, encryption/infrastructure controls, clearing or swapping references on revocation, core-dump/swap/heap-dump policies, GC, and leak testing. Do not mistake overwriting a `byte[]` for guaranteed JVM memory erasure.

### 3.2. Why Caching Metadata Alone Does Not Solve All Latency

Latency of an HMAC request can be modeled as:

```text
T_authn =
    T_parse_and_canonicalize
  + T_metadata_lookup
  + T_secret_resolution
  + T_HMAC_and_compare
  + T_timestamp_validation
  + T_nonce_check_and_record
  + T_context_setup
```

Only `T_metadata_lookup` shrinks directly when metadata caching is added. If the secret is still fetched from a remote Vault on **every request**, `T_secret_resolution` can continue dominating latency. If the nonce store or HMAC canonicalization is the bottleneck, lengthening cache TTL will not fix the root cause and will raise stale-key risk.

### 3.3. Never Cache Authentication Decisions

Two requests can share the same `keyId` while differing in method, path, body, signature, timestamp, and nonce. Therefore:

```text
cache[keyId] -> KeyMetadata             // Allowed, if policy permits
cache[signature] -> "authenticated"     // No
cache[clientId] -> SecurityContext      // No
cache[nonce] -> "safe to replay"        // No
```

An `ACTIVE` key metadata record does not exempt a request from HMAC or replay checks. Caching `Authentication` outcomes by key ID breaks "every request must be signed" and can grant authority from a prior request to another.

## 4. Performance Model: Cache Benefits and Costs

Suppose a resolver has:

- `L_hit`: time to read metadata from the local cache.
- `L_miss`: time to read metadata from the registry, including network/decoding.
- `h`: cache hit probability, in `[0, 1]`.

Ignoring concurrency variance, mean lookup time is roughly:

\[
E[T_{\text{lookup}}] \approx h\,L_{\text{hit}} + (1-h)\,L_{\text{miss}}
\]

**Purely illustrative** example: 0.1 ms cache lookup, 20 ms registry lookup, and 95% hit ratio yield:

\[
0.95 \times 0.1 + 0.05 \times 20 = 1.095\ \text{ms}
\]

This is not a universal forecast. P95/P99 can still spike sharply during concurrent cache misses; a small fraction of expensive misses can turn tail latency, connection pools, and timeouts into major issues. Measure both **logical lookups** (cache + store) and **physical store calls**.

Caching also carries costs:

| Benefit | Cost/Risk |
| --- | --- |
| Fewer round-trips to the key registry | Metadata can go stale upon revocation or permission changes |
| Lower database/Vault load | Memory footprint and GC pressure |
| Lower authentication latency at peak | Cache stampede after bulk eviction/TTL expiry |
| Protects registry under traffic spikes | Negative caching can reject new keys after activation |
| Improves availability during brief registry blips within policy | Stale cache must never be treated as proof a key is still safe |

**Performance is a security-constrained problem:** choosing a TTL must balance cache hit ratio against **maximum accepted revocation staleness**, rather than optimizing throughput alone.

## 5. Cache Keys, Tenant Partitioning, and Preventing Identity Ambiguity

### 5.1. Key ID Is an Identifier, Not a Principal

A client may send:

```http
X-Hmac-Key-Id: billing-2026-b
X-Hmac-Timestamp: 2026-11-28T03:00:00Z
X-Hmac-Nonce: 4a896d64-1af5-4d9e-a31c-00e46f3bc2cf
X-Hmac-Signature: <base64-signature>
```

The key ID only selects a candidate secret; the request might still come from an attacker. The resolver must validate format/length/duplicate headers before using the identifier as a cache key, and **never attach raw key IDs to metric tags**.

### 5.2. Cache Keys Must Reflect an Authoritative Namespace

If the registry guarantees `keyId` is **globally unique**, the cache may use the normalized identifier. If identifiers are only unique **within a tenant**, the cache key must include a tenant namespace **established from a trusted boundary**, for instance:

```text
(trusted_tenant_namespace, key_id, protocol_version)
```

Never use a client-supplied `X-Tenant-Id` as a trusted namespace and assume the lookup result grants tenant access. Even when tenant is an input to lookup, HMAC verification must still bind tenant, client, and key owner against registry metadata and route policy. Never let tenant A's key resolve to tenant B via cache collision.

Avoid these mistakes:

- Lowercasing key IDs when the system defines IDs as **case-sensitive**; normalize strictly per the registry contract.
- Building cache keys from paths containing raw queries or signatures; unstable and creates massive cardinality.
- Joining multiple fields with unescaped delimiters such that two different tuples produce the same string.
- Using a non-thread-safe `HashMap` or mutable singleton field to store per-key metadata.
- Logging entire cache keys when they contain sensitive client/tenant IDs.

### 5.3. Bounding Client-Controlled Key Space

An attacker can send floods of nonexistent key IDs to trigger misses and overload the registry/cache. Put in place:

1. Byte/format caps on the key ID header at both ingress and backend.
2. Cache memory/size bounds and eviction policies.
3. Reasonable rate limits by verified source/route at the gateway, without treating IP as HMAC identity.
4. Timeouts, concurrency limits, and circuit breakers for the registry.
5. Monitoring `not_found`, `cache_miss`, and `store_error` with bounded labels.

## 6. TTL, Freshness, and Revocation: The Hardest Part

### 6.1. TTL Limits Staleness but Does Not Guarantee Immediate Revocation

Suppose key A is cached as `ACTIVE` at 10:00:00 with `expireAfterWrite=30s`. At the authoritative registry, an operator revokes key A at 10:00:05. Until local caches are invalidated, verifiers can still read the stale `ACTIVE` record until expiration.

```mermaid
sequenceDiagram
    participant C as Client
    participant V as Verifier cache
    participant R as Registry
    participant K as Rotation control
    C->>V: Request signed with key A
    V->>R: Cache miss, load ACTIVE
    R-->>V: ACTIVE / revision 17
    K->>R: Revoke key A / revision 18
    Note over V: Cache still holds ACTIVE / revision 17
    C->>V: New request signed with key A
    Note over V: Relying only on TTL can falsely accept
    R-->>K: REVOKED state committed
```

Hence `expireAfterWrite` **only caps cache record age under normal operation**; it does not synchronize with revocation timing. For a severe key compromise, accepting a revoked key for 30 seconds may violate policy.

### 6.2. Different Levels of Assurance

| Design | Characteristics | Limitations |
| --- | --- | --- |
| Short local TTL | Simple, cuts registry lookups | Stale window on revocation; no guarantee events reached all nodes |
| TTL + invalidation event | Faster reaction to state changes | Lost/delayed events and races with in-flight lookups |
| TTL + revision watermark | Detects metadata older than a known revision | Only as strong as watermark source trust and timeliness |
| Cache + authoritative revocation check | Stronger revocation if checked freshly per request | Adds store latency/dependency; must handle outages |
| Cache + synchronized barrier/ack before declaring revoke effective | Can satisfy strict policy when properly built | Complex; must handle unresponsive nodes, partitions, bypass paths |

Never describe "a cache with pub/sub invalidation" as a **guarantee** that all verifiers stop accepting a key immediately. Events can be dropped, arrive out of order, or an in-flight `load` that started before invalidation can finish afterward and write a stale snapshot back.

### 6.3. Fail-Closed Design When Metadata Freshness Is Insufficient

If policy mandates **strict revocation freshness**, the verifier must have an authoritative check or sufficiently strong synchronized state:

```text
candidate metadata found in cache
    |
    v
is metadata revision/freshness acceptable under current policy?
    |---- NO or UNKNOWN ---> refuse authentication / fail closed
    |
   YES
    |
    v
check key state + effective times + client scope
    |
    v
verify HMAC + timestamp + nonce atomically
```

**Never fall back to "serve stale cache to let requests through"** when revocation state cannot be determined and policy requires real-time checking. Distinguish credential errors (usually 401) from registry/revocation outages (usually 5xx per API contract) for operations, yet **neither may create an `Authentication`**.

### 6.4. Checking Validity Times on Every Request

Even while a metadata record remains in cache, the verifier must evaluate against the **current request's server clock**:

- `notBefore`: key must not be used before it takes effect.
- `acceptUntil`: expired keys must be rejected even if the cache entry has not expired.
- `REVOKED`: always reject; never "re-enable" due to a stale cache load.
- `RETIRING`: acceptable only within its explicitly defined overlap window.

Do not equate `cache TTL` with key acceptance lifetime. TTL is **record retention duration**, whereas lifecycle policy is an independent **security decision**.

## 7. Rotation and Invalidation Across Multiple Instances/Gateways

### 7.1. Controlled Key Rotation Workflow

A rotation may proceed through these steps:

1. Generate a new key version in the vault/secret store; metadata starts as `STAGED`.
2. Deliver the new secret to the client over a separate secure channel.
3. Switch new key state to `ACTIVE` and old key to `RETIRING` with a bounded overlap, committing a new revision.
4. Emit policy/invalidation events **after transaction commit**, or via a reliable outbox.
5. Verify verifier nodes and gateways have applied the new revision; monitor traffic still using the old key.
6. At the deadline or in an emergency, transition the old key to `REVOKED`; invalidate and confirm propagation per policy.

During overlap, both old and new keys may be accepted per policy, yet **every HTTP request must still be signed and replay-protected**. Sharing the same client identity does not allow skipping nonce checks or replacing idempotency on write requests.

### 7.2. Caching Different Key States

| Registry Transition | Stale Cache Risk | Action |
| --- | --- | --- |
| `STAGED` → `ACTIVE` | Cached `STAGED`/negative entry causes false 401s | Invalidate entry or check revision before prolonged rejections |
| `ACTIVE` → `RETIRING` | Cache lacks new deadline/overlap | Invalidate/refetch; enforce `acceptUntil` on every request |
| `RETIRING` → `REVOKED` | Stale cache accepts revoked key | Revocation freshness check and fail-closed per policy |
| Client scope/authorities change | Cache holds stale permissions | Invalidate scope/permission metadata or query sufficiently fresh policy |
| `secretRef`/key version changes | Wrong key material if cache key omits version | Select new version independently; evict properly scoped old snapshot |

### 7.3. Races Between Load, Invalidation, and Out-of-Order Events

A subtle race:

```text
T1: Node begins loading metadata revision=41
T2: Registry commits revoke revision=42
T3: Node receives invalidate/revision=42
T4: Load from T1 completes and writes revision=41 into cache
T5: New request reads cached revision=41
```

Calling `cache.invalidate(keyId)` at T3 **is not enough**. To mitigate races, use monotonically increasing policy watermarks/revisions and verify loaded revisions before using or populating the cache. Under strict requirements, decisions lacking sufficient freshness must be blocked rather than treating lower revisions as valid.

A watermark is only meaningful if the **source and freshness of the watermark** are trustworthy. If a node loses connectivity to the control plane, it cannot safely assume "no new revocations occurred." Define allowed offline durations and fail-closed incident behavior.

### 7.4. Multi-Region and Verification at the Gateway

If the gateway verifies HMAC itself, metadata caches may exist **at both the gateway and backend**. Each has its own revision, TTL, and trust boundary. A key revoked at the backend while still cached `ACTIVE` at the gateway creates a bypass if the backend trusts gateway-sent `X-Verified-Client` without verifying gateway identity and propagation.

Design must define **who is the source of truth for key state**, where signatures are verified, and who owns revocation/invalidation. Logs/audits should record key rotation ID, applied revision, and propagation status—not shared secrets or unnecessary raw key IDs.

## 8. Cache Stampede, Negative Caching, and Circuit Breakers

### 8.1. Cache Stampede When a Hot Key Expires

A single popular key can account for thousands of requests/second. If 1,000 requests simultaneously hit a cache miss and query the registry, one TTL expiry causes a **thundering herd**.

Load-shedding techniques:

- Use **per-key single-flight**: only one in-flight load per cache key inside an instance; concurrent callers await the same result.
- Bound registry concurrency and connection pools.
- Apply bounded timeouts/retries with jitter; never retry indefinitely.
- Avoid synchronized expiry via staggered refresh/TTL jitter.
- Consider `refreshAfterWrite`/stale-while-revalidate **only when** policy permits stale metadata; never use it as a way around revocation.
- Track physical registry calls, cache load duration, and timeouts—not just hit ratio.

**Local** single-flight does not guarantee one load cluster-wide. If 100 instances cold-start together, the registry can still receive 100 loads for a key; plan capacity, rate limits, and startup warmup accordingly.

### 8.2. Negative Caching

A nonexistent key ID may return `NOT_FOUND`. Briefly caching negative results reduces repeated queries when an attacker or misconfigured client loops on the same ID, but introduces risks:

1. A key staged/activated after `NOT_FOUND` was cached may be rejected until TTL expires.
2. An attacker sending endless distinct key IDs can fill the negative cache.
3. Caching malformed key IDs instead of rejecting before lookup increases abuse surface.
4. Confusing timeouts/registry errors with not-found and caching errors as "does not exist" masks outages.

Safe policy usually starts **without negative caching**, measures `not_found` load first, and only adds short-TTL, separately bounded negative entries with activation invalidation if genuinely needed. Never cache `ERROR` as `NOT_FOUND`.

### 8.3. Circuit Breakers and Fail Closed

During a registry outage, a circuit breaker prevents cascading overload. However:

- Never keep returning an old `ACTIVE` key indefinitely just because the circuit is open.
- If metadata freshness is mandatory and current state cannot be verified, safely reject authentication and return 5xx per policy for dependency errors.
- Never allow unsigned requests through just because the cache/store failed.
- Log scrubbed reasons and emit `store_unavailable` metrics to distinguish outages from invalid credentials.

## 9. Java Example: Caching Metadata with Caffeine

This example caches **metadata only**, without shared secrets. A separate `KeySecretProvider` (omitted here) remains responsible for securely supplying key material to the HMAC verifier after policy checks.

### 9.1. Immutable Metadata Model

```java
import java.time.Instant;

enum KeyState {
    STAGED, ACTIVE, RETIRING, REVOKED
}

record HmacKeyMetadata(
    String keyId,
    String principalRef,
    String tenantRef,
    KeyState state,
    Instant notBefore,
    Instant acceptUntil,
    long policyRevision
) {}
```

Using a `record` makes snapshot passing inside the JVM explicit, but **does not automatically make the data safe to log**. Never call `log.info("{}", metadata)` in production; client/tenant references may still be sensitive. Values must originate from a trusted registry and be validated before entering security decisions.

### 9.2. Bounded Cache, Short TTL, No Error Caching

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.Optional;
import java.util.regex.Pattern;
import org.springframework.security.authentication.BadCredentialsException;

interface HmacKeyMetadataRepository {
    Optional<HmacKeyMetadata> findById(String candidateKeyId);
}

public final class CachedKeyMetadataResolver {
    private static final Pattern KEY_ID =
        Pattern.compile("[A-Za-z0-9._-]{1,80}");

    private final HmacKeyMetadataRepository repository;
    private final Cache<String, HmacKeyMetadata> cache;

    public CachedKeyMetadataResolver(
        HmacKeyMetadataRepository repository
    ) {
        this.repository = repository;
        this.cache = Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofSeconds(15))
            .recordStats()
            .build();
    }

    public HmacKeyMetadata resolve(String candidateKeyId) {
        if (candidateKeyId == null ||
            !KEY_ID.matcher(candidateKeyId).matches()) {
            throw new BadCredentialsException(
                "Invalid HMAC credentials"
            );
        }

        HmacKeyMetadata metadata = cache.get(
            candidateKeyId,
            id -> repository.findById(id).orElse(null)
        );

        if (metadata == null) {
            throw new BadCredentialsException(
                "Invalid HMAC credentials"
            );
        }
        return metadata;
    }

    public void invalidateKey(String keyId) {
        cache.invalidate(keyId);
    }

    Cache<String, HmacKeyMetadata> cacheForMetrics() {
        return cache;
    }
}
```

Here:

- `maximumSize` bounds entry count, not exact total heap bytes.
- `expireAfterWrite` ages cache entries from write/load time, not from the client's HMAC timestamp.
- `recordStats` enables hit/miss/eviction statistics with observation overhead that should be measured.
- `cache.get(key, mappingFunction)` coordinates concurrent loads for the same cache key within **one cache instance**, curbing local stampedes.
- When the repository returns `Optional.empty()`, the mapping function returns `null`; this example **does not retain negative entries**.
- If the repository throws an exception, the code does not turn it into `null`/not-found; callers must classify dependency failures and fail closed.

**Security limitation of this snippet:** The resolver yields only a **candidate metadata snapshot**. It **does not yet guarantee revocation freshness**. Implementations must add state checks, effective-time checks, and sufficiently strong policy revision/invalidation checks per revocation requirements; do not treat `invalidateKey` alone as sufficient against races or dropped events.

### 9.3. Checking State and Deadlines on Every Request

Example helper checking time conditions **after confirming the snapshot is fresh enough**:

```java
import java.time.Clock;
import java.time.Instant;

final class HmacKeyLifecyclePolicy {
    private final Clock clock;

    HmacKeyLifecyclePolicy(Clock clock) {
        this.clock = clock;
    }

    boolean canUse(HmacKeyMetadata metadata) {
        Instant now = clock.instant();

        if (metadata.notBefore() != null &&
            now.isBefore(metadata.notBefore())) {
            return false;
        }
        if (metadata.state() == KeyState.REVOKED ||
            metadata.state() == KeyState.STAGED) {
            return false;
        }
        if (metadata.state() == KeyState.RETIRING) {
            return metadata.acceptUntil() != null &&
                now.isBefore(metadata.acceptUntil());
        }
        return metadata.state() == KeyState.ACTIVE &&
            (metadata.acceptUntil() == null ||
             now.isBefore(metadata.acceptUntil()));
    }
}
```

This separates **time/state rules** from **snapshot freshness**. If cached metadata is `ACTIVE` while the authoritative registry has already revoked it, this helper can still return `true`. Therefore verify **freshness/revocation policy before trusting state**. Never rely on this helper as complete protection where immediate revocation is required.

A verifier may execute in this order:

```text
1. Match route/method requiring HMAC.
2. Parse and validate signed metadata, key ID, signature format.
3. Resolve candidate HmacKeyMetadata (cache or registry).
4. Ensure metadata revision/freshness meets security requirements.
5. Check lifecycle, time window, key owner/tenant/scope.
6. Safely resolve secret; build canonical request and verify HMAC.
7. Check timestamp and atomically check-and-record nonce.
8. Construct Authentication from registry-side principal/authorities.
9. Authorization checks route and resource/tenant permissions.
```

Some systems verify the signature before freshness, or timestamp before lookup, to reduce attack cost; ordering may vary with threat model. However, **no step may be skipped**, and never expose whether a key exists or is revoked in responses where it aids enumeration.

## 10. WebFlux: Async Caching Without Blocking the Event Loop

In Spring WebFlux, key lookup occurs inside a `WebFilter`/`ReactiveAuthenticationManager` and must **compose** publishers into the request pipeline. Never call `.block()` on the Netty event loop and never call a standalone `.subscribe()` just to populate a cache while letting the request proceed.

### 10.1. Using `AsyncCache` for Asynchronous Repositories

If the key registry exposes a Java `CompletableFuture` API, Caffeine supports `AsyncCache`:

```java
import com.github.benmanes.caffeine.cache.AsyncCache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import org.springframework.security.authentication.BadCredentialsException;
import reactor.core.publisher.Mono;

interface AsyncHmacKeyRegistry {
    // null indicates not found, exception indicates dependency error.
    CompletableFuture<HmacKeyMetadata> findById(String keyId);
}

public final class ReactiveCachedKeyMetadataResolver {
    private final AsyncHmacKeyRegistry registry;
    private final AsyncCache<String, HmacKeyMetadata> cache;

    ReactiveCachedKeyMetadataResolver(AsyncHmacKeyRegistry registry) {
        this.registry = registry;
        this.cache = Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofSeconds(15))
            .buildAsync();
    }

    Mono<HmacKeyMetadata> resolve(String candidateKeyId) {
        // Must validate candidateKeyId with the same format/length policy
        // before calling this method.
        return Mono.defer(() -> Mono.fromFuture(
            cache.get(candidateKeyId,
                (keyId, executor) -> registry.findById(keyId))
        )).switchIfEmpty(Mono.error(
            new BadCredentialsException("Invalid HMAC credentials")
        ));
    }
}
```

This example illustrates only **per-key async caching**; it does not handle lifecycle, authorization, or body signing. `AsyncCache` can share an in-flight load for the same key per instance, cutting duplicate calls. On a `null` result, Caffeine retains no positive entry; failed futures must never be turned into "key does not exist."

**Cancellation caveat:** When multiple subscribers share a `CompletableFuture` from an async cache, Reactor adapter cancellation behavior can affect the shared future depending on version/operators. Wrap the future/adapter with a policy that **does not cancel shared loads when one request disconnects** and test it explicitly; on Reactor versions that support it, consider `Mono.fromFuture(future, true)` to suppress cancellation propagation to the future. Never let one client cancellation break a lookup awaited by other legitimate requests.

If the registry already returns `Mono<HmacKeyMetadata>` instead of a `Future`, do not convert it into a blocking API. Build an asynchronous adapter or per-key coalescing using framework-appropriate primitives, explicitly controlling cancellation, retries, and eviction.

### 10.2. Reactor Context Must Not Be Cached by Key

After successful HMAC verification, Spring Security WebFlux stores the identity in the Reactor Context:

```java
return chain.filter(exchange)
    .contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(authentication)
    );
```

This is scoped to the **current request subscription**, not data cached by key ID. Two requests using the same HMAC key still require distinct signatures/timestamps/nonces. Never store `Authentication` or `SecurityContext` in `AsyncCache` for reuse across requests.

## 11. Monitoring Caches: Which Metrics and Logs Help?

### 11.1. Distinguishing Different Measurements

| Metric | Meaning | Notes |
| --- | --- | --- |
| `hmac_key_metadata_cache_hit_total` | Cache returned candidate metadata | Does not yet prove the key is permitted |
| `hmac_key_metadata_cache_miss_total` | No valid entry in local cache | May trigger a registry call |
| `hmac_key_metadata_cache_eviction_total` | Eviction due to size/TTL/policy | Not synonymous with revocation |
| `hmac_key_metadata_cache_load_duration_seconds` | Time to load from registry on miss | Measure physical store latency separately |
| `hmac_key_registry_errors_total` | Registry/Vault errors | Do not mix with not-found |
| `hmac_key_policy_revision_applied` | Policy revision currently applied by node | Detect stale nodes/gateways |
| `hmac_key_policy_refresh_age_seconds` | Time since last successful policy refresh | Enables alerts on sync loss |
| `hmac_key_state_rejections_total` | Rejections for `revoked/expired/not_active` | Detects stale client keys, not cache bugs |
| `hmac_authentication_total` | Signature/timestamp/nonce successes or failures | Distinct from cache hits |
| `hmac_authorization_denied_total` | Valid HMAC but missing permissions | Typically maps to 403, not lookup error |

Micrometer provides a binder for Caffeine:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.cache.CaffeineCacheMetrics;

// Call after creating the cache with recordStats() enabled.
CaffeineCacheMetrics.monitor(
    meterRegistry,
    cachedResolver.cacheForMetrics(),
    "hmac_key_metadata"
);
```

This is a fragment where `meterRegistry` and `cachedResolver` are already initialized. Exact Prometheus series names depend on the Micrometer exporter, version, and configuration. Do not assume counters tagged with `keyId` exist or are desirable.

### 11.2. Cache Hit Ratio and Lookup Error Ratio

Hit ratio over a window is defined as:

\[
\text{hit ratio} =
\frac{\text{cache hits}}{\text{cache hits} + \text{cache misses}}
\]

If the system uses negative caching or multiple L1/L2 tiers, define whether negative hits are counted and measure each tier separately. A "99% hit ratio" can still mask a bug where **old keys remain accepted after revocation**.

Given an application-defined Prometheus counter `hmac_key_lookup_attempts_total`, you can compute the error ratio:

```promql
sum(rate(hmac_key_lookup_attempts_total{outcome="error"}[5m]))
/
clamp_min(
  sum(rate(hmac_key_lookup_attempts_total[5m])),
  0.000001
)
```

This measures **infrastructure lookup errors**, not authentication failure rate; `not_found`, `signature_invalid`, and `nonce_replay` require separate metrics. Adjust queries to your real metric names and `stage` labels when measuring both logical and physical lookups.

### 11.3. Avoid Unbounded Cardinality or Leaking Secrets

Safe tags are typically `cache_tier=L1`, `outcome=hit/miss/error`, fixed `region`, and enum `policy_state`. Avoid tags like:

```text
keyId, unauthenticated clientId, arbitrary tenantId, nonce,
signature, bodyDigest, rawUri, requestId, exceptionMessage
```

Even hashed key IDs can grow cardinality unboundedly with the number of keys an attacker invents. Use access-controlled audit logs/opaque references when tracing a specific key; reserve metrics for aggregate statistics with bounded labels.

## 12. Testing Caches: Right Performance Without Bypassing Revocation

### 12.1. Test Matrix

| Scenario | Expected Cache/Lookup | Expected Security |
| --- | --- | --- |
| First `ACTIVE` key request, valid metadata | MISS → registry load | Still verifies HMAC + timestamp + nonce |
| Same key, new valid request | HIT | Never reuses prior request's `Authentication` |
| Nonexistent key ID | MISS → not-found; no positive cache | 401 per contract, never discloses key existence |
| Overlong/malformed key ID / duplicate header | Rejected before lookup | No cache entry or input-derived metric tag created |
| Registry timeout | Lookup error, not stored as not-found | Fail closed; 5xx per policy |
| Cached `STAGED` key just transitioned to `ACTIVE` | Invalidation/refetch or freshness barrier | Accepts new key promptly per policy |
| Cached `ACTIVE` key `REVOKED` in registry | Stale snapshot caught per chosen guarantee | Never authenticates with revoked key outside freshness budget |
| `RETIRING` key past `acceptUntil` | Cache may HIT | Still rejected against current clock |
| Authorities/client scope changed | Refetch/invalidation per policy | Does not retain old permissions past allowed lag |
| Two tenants share the same local key ID | Namespaced cache keys do not collide | Tenant A cannot accidentally use tenant B metadata |
| Many concurrent misses on a hot key | Coalesced per key, store calls bounded | Never falls back to passing under overload |
| One thousand distinct nonexistent key IDs | Bounded cache, bounded cardinality | No memory/metrics DoS |
| Stale load finishes after revoke event | Revision guard catches stale snapshot | Never "resurrects" revoked key |
| Both gateway and backend verify the same key | Policy revision observed at both | Neither hop uses stale key outside policy |
| Valid HMAC but insufficient authority | Metadata HIT/FOUND | 403 after authorization, not treated as cache error |
| WebFlux request cancelled during shared async load | Other shared loads remain intact | Does not disrupt concurrent requests |

### 12.2. Testing TTL Without `sleep`

Caffeine supports a custom `Ticker` to control TTL clocks in tests. Example:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

AtomicLong elapsedNanos = new AtomicLong();

Cache<String, String> cache = Caffeine.newBuilder()
    .ticker(elapsedNanos::get)
    .expireAfterWrite(Duration.ofSeconds(5))
    .build();

cache.put("key-version-a", "metadata-revision-1");
assertThat(cache.getIfPresent("key-version-a"))
    .isEqualTo("metadata-revision-1");

elapsedNanos.addAndGet(TimeUnit.SECONDS.toNanos(6));
assertThat(cache.getIfPresent("key-version-a"))
    .isNull();
```

This snippet is a fragment inside an AssertJ test class. It proves only **TTL eviction semantics**, not the entire revocation mechanism. To test `notBefore`/`acceptUntil`, inject a dedicated `Clock.fixed`/controllable clock for lifecycle policy; do not substitute the cache ticker for real key validity time.

### 12.3. Testing Races and Key Revocation

To reproduce the race intentionally:

1. Registry returns revision 10 while holding an unfinished async load.
2. Control plane commits revoke revision 11.
3. Node receives invalidation/revision watermark 11.
4. Allow the old async load (revision 10) to complete after the event.
5. Send a new HMAC request and verify the policy **rejects** the revision 10 snapshot per guarantee.

If calling `cache.invalidate(...)` still lets the test request with the old key succeed, the design does not satisfy revocation freshness. Fix the policy/revision gate rather than merely lowering TTL to mask the race in tests.

### 12.4. Load Testing and Latency

A useful benchmark holds these variables constant:

- Identical key ID distribution and requests/second across configurations.
- Cache hit/miss/negative-hit ratios and registry error rate.
- Metadata size, concurrency, instance count, and memory limits.
- Separate latencies of metadata cache, secret provider, HMAC CPU, and nonce store.
- Timing of rotation/revocation and how event propagation occurs.
- Authentication pipeline p50/p95/p99, HTTP error ratio, and throughput.

Never declare "higher throughput" a success if tests detect `REVOKED` keys still being accepted. Performance is valid only when **security invariants hold**.

## 13. Key Metadata Caching Implementation Checklist

1. **Choose cached data:** only permitted metadata/references; separate secret material, nonce store, and per-request `Authentication`.
2. **Scope cache keys properly:** globally unique vs tenant-scoped key IDs, protocol version, never trusting pre-auth tenant/client headers.
3. **Validate inputs before lookup:** length/format/duplicate header bounds, never using raw input as a metric label.
4. **Configure capacity and TTL:** maximum size, measure memory/GC and hit/miss; TTL is not key validity lifetime.
5. **Lock down revocation freshness guarantee:** TTL-only vs invalidation/revision/barrier/authoritative check; fail closed when freshness does not meet policy.
6. **Check lifecycle on every request:** `STAGED`, `ACTIVE`, `RETIRING`, `REVOKED`, `notBefore`, and `acceptUntil` from trusted data.
7. **Design safe rotation and invalidation:** commit state, emit reliable events, monitor revisions across all verifiers/gateways, and handle load-after-invalidate races.
8. **Mitigate stampedes:** per-key single-flight, registry concurrency limits, timeouts/backoff, and cluster-wide cold-start testing.
9. **Weigh negative caching:** never cache infrastructure errors as not-found; cap TTL/capacity and refresh on activation.
10. **Keep authentication per request:** always verify canonical request/HMAC, timestamp/atomic nonce, key owner/scope, and clear 401/403 authorization.
11. **Instrument just enough:** cache metrics, store latency, revocation propagation, authn/authz outcomes; never log or export secrets/`keyId`/nonces/signatures.
12. **Test security and performance together:** TTL, stale snapshots, immediate revocation per policy, concurrency, WebFlux cancellation, gateway rewrites, and load tests.

**Key takeaway:** **Key metadata caching** optimizes one step of HMAC authentication: locating **candidate metadata** for a shared-secret key. A cache hit is not proof of an authenticated request; TTL is not a key revocation guarantee; and secrets, timestamps/nonces, and client permissions must still be verified on every request. A solid design lowers latency while bounding sensitive data exposure, keeping key policy freshness within allowed limits, and **safely rejecting** when key state cannot be confirmed.
