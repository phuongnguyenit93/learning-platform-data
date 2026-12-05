# Distributed Caching

An OAuth 2.0 system using **opaque access tokens** typically requires the **Resource Server (RS)** to call the **Authorization Server (AS)** via **token introspection (RFC 7662)** to know whether a token is `active`, which `audience` it belongs to, what `scope` it has, and whether it has expired/been revoked. If there are multiple RS instances, querying the AS on every request increases bandwidth, connection count, latency, and the risk of overloading the AS. **Distributed caching** allows multiple replicas to share verified introspection results, while simultaneously creating a **window in which authorization data may be stale**.

In the **Introspection caching** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, **Distributed Caching** is not simply adding Redis and setting `TTL=60s`. It is a problem combining **token security, revocation state, cross-region consistency, per-caller isolation, concurrency, and fault tolerance**. A token may be revoked by the AS after an `active:true` result has already entered the cache; two RS instances may observe different versions; an in-flight introspection call may write active data back **after** a revocation event has deleted the cache entry.

> **Critical invariant:** The cache may only reuse **verification evidence created by a trusted AS that is still within validity according to policy**. It is not a token issuer, does not decide grants, and must not “rescue” a token when the AS/Redis fails by fabricating `active:true`. **RFC 7662 explicitly states that results containing `exp` must not be cached beyond the `exp` timestamp.** For a sender-constrained token, introspection caching also **does not replace** checking the DPoP/mTLS proof on every HTTP request.

This lesson uses Spring Security Servlet/MVC and Redis/Spring Data Redis examples, but the principles apply similarly to Go, .NET, Node.js, gateways, and other distributed cache implementations. The code snippets clearly distinguish between **integrable patterns** and **pseudocode that must be implemented according to infrastructure**; do not treat the illustrative code as a complete revocation system.

## 1. What is distributed caching in the opaque token authentication flow?

A **local cache** resides in the JVM of a single RS replica; a **distributed cache** is accessed over the network by multiple replicas, typically Redis or an equivalent cache cluster.

| Type | Storage location | Advantages | Limitations |
| --- | --- | --- | --- |
| **No cache** | Calls AS on every request | Maximizes freshness from AS | Latency, cost, and AS dependency |
| **L1 local** | Memory of each RS pod | Fast, no network needed | Each pod has different staleness; invalidation is hard |
| **L2 distributed** | Shared Redis/cache cluster | Shares hits across multiple pods, centralized TTL | Adds Redis dependency, consistency, and privacy concerns |
| **L1 + L2** | Local first, Redis second | Reduces load on Redis/AS | Two layers of TTL + invalidation, more complex |
| **Authoritative token store** | AS/token database | Source of grant/revoke state | **Not identical** to the cache at the RS |

For example, four Orders API pods all serve T1. Without a shared cache, all four may introspect T1 almost simultaneously. With L2 Redis, pod A verifies and then stores short-lived metadata; other pods use the verified record **within the exact scope permitted by policy**.

**By default, Spring Security opaque Resource Server does not have built-in Redis caching or revocation invalidation.** `OpaqueTokenIntrospector` is the token verification interface; to cache, you must design/wire an appropriate implementation or decorator, and then verify it on the exact Spring Security version.

## 2. Multi-RS replica architecture and trust boundaries

```mermaid
flowchart LR
    CLIENT["OAuth Client"] --> GW["Trusted Gateway / TLS"]
    GW --> R1["RS pod A"]
    GW --> R2["RS pod B"]
    GW --> R3["RS pod C"]
    R1 --> REDIS[("Redis distributed introspection cache")]
    R2 --> REDIS
    R3 --> REDIS
    R1 --> AS["Authorization Server /introspect"]
    R2 --> AS
    R3 --> AS
    AS --> DB[("Authoritative token/grant store")]
    AS --> OUTBOX["Revocation outbox / event stream"]
    OUTBOX -. "Authenticated invalidation" .-> REDIS
```

**Four distinct data domains:**

1. **Raw access token** sent by the client is a **bearer secret**, not a cache key allowed to be logged.
2. **AS token/grant store** is the authoritative source of state for `active`, revoke, expiry, and scope/audience.
3. **RS distributed cache** is a **time-bounded** copy that may be stale; it is used as evidence within the limits of AS–RS policy.
4. **RS authorization** decides API scope, audience, tenant, and object ownership for the current request; it must not be skipped just because of a cache hit.

A shared Redis cluster may serve multiple applications, but that **does not allow** RS A's token metadata to be automatically used or viewed by RS B. Introspection under RFC 7662 may restrict metadata by **authenticated caller**; the cache must preserve this boundary.

## 3. How far does RFC 7662 allow caching?

**RFC 7662 Section 4 — Security Considerations** allows a Resource Server to cache introspection responses and requires weighing the trade-off between freshness and cost. Key points:

- Short cache → increases AS queries but reduces the duration of using stale token information.
- Long cache → reduces AS traffic but increases the window in which a **revoked token is still accepted by the RS**.
- Sensitive environments may **disable caching** to reduce the risk of stale information.
- If the response contains an `exp` field, the RS **MUST NOT cache beyond the `exp` timestamp**.
- An `active:false` response does not indicate why the token was rejected: invalid, unknown, expired, revoked, or the caller is not permitted to inspect the token.

### Two different axes of “success”

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

HTTP 200 means the **introspection query was processed at the protocol layer**; it does **not** mean the token is active. Conversely, an AS HTTP 401 due to wrong **RS introspection credentials** is a caller authentication error, not evidence that the client's access token has been revoked.

**Do not cache HTTP 200 as `active:true` without parsing the `active` Boolean.** Do not cache AS timeouts, 401 client credentials, TLS errors, or HTTP 5xx as an `active:false` result. Caching must be based on a **verified token conclusion** and a trusted source.

## 4. Design goals and security invariants

Before choosing Redis/TTL, write a **cache contract**:

| Invariant | Implementation requirement | Verification test |
| --- | --- | --- |
| **Bounded freshness** | Do not use positive results after expiry/TTL | Clock test and Redis TTL test |
| **No cross-token reuse** | Two tokens with the same `sub` do not share authorization records | Token A/B with different scopes |
| **Caller isolation** | Partition by AS/issuer and RS introspection caller | RS A cannot read RS B's metadata |
| **No fail-open** | Cache/AS outage does not fabricate a principal | Fault injection |
| **Revocation bound** | Stale window has an SLO and invalidation when feasible | Revoke across all pods/regions |
| **Cache value integrity** | Metadata cannot be arbitrarily modified by clients or less-privileged pods | ACL/AEAD/integrity tests |
| **Per-request authorization** | Cache hit still checks audience/scope/object | Wrong audience/tenant |
| **Sender proof validation** | DPoP/mTLS checked separately per request | Valid token but wrong proof |
| **No secret leakage** | Cache keys/logs/metrics do not expose raw tokens | Redaction tests |
| **Failure isolation** | Redis/AS failure does not cause unbounded retry/stampede | Load/chaos tests |

**A limitation to acknowledge:** using only Redis TTL and async invalidation **cannot promise absolute instant revocation across all regions**. If a business operation requires near-instantaneous revocation, it needs online AS validation, a strongly consistent trusted revocation ledger/generation store, or an equivalent guarantee mechanism.

## 5. Choosing an architecture: shared Redis, per-region Redis, or L1+L2?

| Architecture | Latency | Invalidation | Weaknesses |
| --- | --- | --- | --- |
| **One Redis cluster for all pods in the same region** | Usually low within region | One centralized invalidation point | Redis outage affects all pods |
| **Separate Redis per region** | Good for local data | Requires event fan-out and regional reconciliation | Event lag, clock skew, network partition |
| **L1 local + L2 Redis in the same region** | Best for hot tokens | Deleting L2 does not necessarily clear L1 | Two revocation latencies must be summed |
| **Redis active/passive with failover** | Depends on failover | Must check replica lag/old snapshots | Revoked records may reappear |
| **No cache for high-risk routes** | Slower | Direct to AS | AS availability/capacity becomes the critical path |

**L2 Redis does not turn data into strongly consistent token truth**. Redis replication, failover, multi-master setups, and event buses have their own semantics. Even if a Redis write is ACKed, that **does not mean** every RS/region has received the invalidation. If reading from an asynchronous replica, an RS may see a stale positive entry after the primary has already deleted it.

**Planning suggestion:** start with a shared cache **within the same trust boundary/region**, verify TTL/revocation SLOs, and only then scale out. Only add L1 if the benefit is measured and there is a clear invalidation/risk management mechanism; do not introduce L1 just because a Redis network call “still takes a few milliseconds”.

## 6. Cache keys: do not use the verbatim token, user ID, or client ID

Wrong cache keys:

```text
introspection:user-123
introspection:Bearer opq_secret_token_abc
introspection:client_id=sales-portal
```

These keys introduce risks:

- `sub` or `client_id` **does not uniquely identify a token**: a user may have multiple tokens with different scopes, audiences, expirations, and sender bindings.
- A raw Bearer token in a Redis key can be exposed via monitoring, command tracing, key scans, backups, slowlog, ACL audits, and incident exports.
- The same token string across multiple AS/caller contexts **is not guaranteed to have the same metadata**.

### Purpose-built key design

```text
H = BASE64URL_NO_PADDING(HMAC-SHA256(cacheKeySecret, rawAccessToken))

KEY = oi:v4:<trustedIssuerId>:<trustedRsCallerId>:<policyProjectionVersion>:<H>
```

**Meaning of each part:**

- `oi:v4` is the namespace/schema version.
- `trustedIssuerId` is taken from **trusted RS/server routing configuration**, not from a client-asserted `X-Issuer`.
- `trustedRsCallerId` is the RS identity authorized by the AS to introspect, **different** from the `client_id` of the OAuth application issued the token.
- `policyProjectionVersion` allows separating cache entries when field projection/authority policies change.
- `H` is an **HMAC token fingerprint** using a dedicated secret for cache keys.

Do not treat the HMAC key as “encrypting the value”: it only protects key derivation and resists guessing the token from the key better than a plain hash. **The cache payload still needs separate protection**; anyone with permission to write values could tamper with metadata if integrity controls are missing.

## 7. Java: creating a token fingerprint with HMAC-SHA256

Example of a helper independent of Spring Security:

```java
package example.security;

import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class CacheTokenFingerprint {
    private final byte[] hmacKey; // Từ secret manager; không log.

    public CacheTokenFingerprint(byte[] secretKeyBytes) {
        Objects.requireNonNull(secretKeyBytes, "cache HMAC key");
        if (secretKeyBytes.length < 32) {
            throw new IllegalArgumentException("HMAC key must be strong");
        }
        this.hmacKey = secretKeyBytes.clone();
    }

    public String of(String rawToken) {
        if (rawToken == null || rawToken.isEmpty()) {
            throw new IllegalArgumentException("token required");
        }
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(hmacKey, "HmacSHA256"));
            byte[] digest = mac.doFinal(
                rawToken.getBytes(StandardCharsets.US_ASCII));
            return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(digest);
        } catch (java.security.GeneralSecurityException e) {
            throw new IllegalStateException("HMAC unavailable", e);
        }
    }
}
```

**Example scope:** OAuth Bearer tokens per RFC 6750 consist of ASCII characters; implementations must validate the header/parser before calling the helper. The illustrative code clones the key at initialization, but real operations must have a **secret manager, key versioning, rotation, and memory hygiene**.

**Do not use the token fingerprint as a log/metric label**: even though it is not the raw token, it is a stable identifier that can correlate requests/identities and cause high cardinality. The key string should only appear **inside the cache**, not in URLs, responses, or unprivileged observability tools.

## 8. What should the cache value store?

**Do not serialize the default `Authentication`/`SecurityContext`/`OAuth2AuthenticatedPrincipal` whole Java object**. Those objects depend on implementation classes/versions and may contain unnecessary credentials or metadata; Java native serialization also creates a dangerous deserialization attack surface.

A projection **with an explicit schema**:

```json
{
  "schemaVersion": 4,
  "issuerId": "issuer-a",
  "rsCallerId": "orders-introspection-client",
  "policyVersion": "orders-v7",
  "active": true,
  "verifiedAtEpochMs": 1790000000000,
  "cacheExpiresAtEpochMs": 1790000008000,
  "tokenExpiresAtEpochMs": 1790000100000,
  "principalName": "user-123",
  "subject": "user-123",
  "clientId": "sales-portal",
  "audiences": ["orders-api"],
  "scopes": ["orders.read"],
  "confirmation": {"jkt": "PUBLIC_KEY_THUMBPRINT_PLACEHOLDER"}
}
```

**Timestamps are illustrative only.** `verifiedAt` is when introspection completed / the AS returned a trusted response, while `cacheExpiresAt` is the **absolute expiration of the cached evidence**, not the token's expiration time. `tokenExpiresAt` reflects the AS's `exp` if present. Some AS implementations return `scope` as a string over HTTP, which libraries normalize into a `Collection<String>`.

### What must be ensured when serializing?

1. Only store **fields needed by the RS**; do not store raw tokens, refresh tokens, introspection Basic credentials, sensitive access token IDs, or the full AS JSON if unnecessary.
2. Fields `aud`, `sub`, `scope`, `exp`, and `cnf` must be **schema-validated** against the contract and never fabricated when missing.
3. Fields needed for object/tenant authorization must have trusted **provenance**; never take them from client query parameters/headers.
4. The cache payload needs **integrity**: Redis ACL/TLS + writer restrictions; when required by the trust boundary, use **key-managed AEAD/MAC** with AAD binding namespace/issuer/caller/policy.
5. When decoding, **do not enable Jackson default typing/polymorphic deserialization for untrusted JSON**.
6. `schemaVersion` and `policyVersion` must be checked; do not “attempt” to decode unknown formats and allow access.
7. If the projection cannot preserve required `cnf`/audience or actor/tenant metadata, **do not cache** that token type until the contract is clear.

**In a cached record, `active:true` is not enough.** You must check absolute validity, issuer, caller, and policy version **before** reconstructing the principal.

## 9. Calculate TTL from `exp` and the revocation SLO, not by guesswork

For a positive introspection cache, define:

- `t_verified`: the timestamp when the `active:true` result completed verification.
- `T_policy`: maximum TTL allowed by security policy for the RS/operation.
- `T_revoke`: maximum acceptable stale window for the AS/RS.
- `t_exp`: the token `exp` timestamp if provided by the AS.
- `delta`: safety margin for clock skew, network delay, and processing.

**Absolute cache deadline**:

\[
t_{\text{cache-end}} = \min\left(
t_{\text{verified}} + T_{\text{policy}},
t_{\text{verified}} + T_{\text{revoke}},
t_{\text{exp}} - \delta
\right)
\]

If `exp` is absent, **do not** treat the token as having infinite lifetime: the application must have an explicit contract regarding lifetime and TTL for that profile, or **skip positive caching**. When `t_cache-end ≤ now`, do not write to the cache and enforce token-level expiration policy if required.

**Note:** `T_revoke` must be the **portion of time allocated to the cache within the overall revocation SLO**, after budgeting for AS state/replica lag, events, clocks, and other cache layers. Do not set `T_revoke` equal to the entire SLO and then add event delay on top, because in practice that can exceed the SLO.

### Calculation example

Hypothetical scenario:

```text
AS trả active=true lúc 10:00:00
exp của token lúc 10:00:50
T_policy = 20 giây
T_revoke = 12 giây
delta    = 2 giây

Hạn theo policy  = 10:00:20
Hạn theo revoke  = 10:00:12
Hạn theo exp     = 10:00:48
=> cacheExpiresAt = 10:00:12
=> TTL tại 10:00:02 = 10 giây, không phải 12 giây.
```

**Set the TTL at write time**, subtracting the time elapsed since verification. Do not run `EXPIRE key 12s` on every cache hit or rewrite the same record with a fresh TTL, as that creates **sliding expiration** and extends the window during which a revoked token can be used.

**Clock skew:** the system must use synchronized clocks and verify the epoch timestamp inside the payload as well. Redis TTL relies on the server; checking absolute `cacheExpiresAt` and `exp` in the application helps prevent keys from surviving beyond limits due to failover/config/skew. If clocks cannot be trusted, fail closed.

## 10. Java: computing a bounded cache deadline and checking exp

An example of computing TTL from a normalized response; use `Instant` or epoch seconds according to the introspector's schema:

```java
package example.security;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Optional;

final class PositiveCacheTtl {

    static Optional<Instant> deadline(
        Instant verifiedAt,
        Instant tokenExpiresAt,
        Duration maxPolicyTtl,
        Duration revocationTtl,
        Duration skewSafety,
        Clock clock
    ) {
        if (tokenExpiresAt == null) {
            return Optional.empty(); // No exp: không cache theo policy này.
        }
        if (maxPolicyTtl.isZero() || maxPolicyTtl.isNegative()
                || revocationTtl.isZero() || revocationTtl.isNegative()) {
            return Optional.empty();
        }
        Instant deadline = verifiedAt.plus(maxPolicyTtl);
        Instant revocationDeadline = verifiedAt.plus(revocationTtl);
        Instant expirationDeadline = tokenExpiresAt.minus(skewSafety);
        if (revocationDeadline.isBefore(deadline)) deadline = revocationDeadline;
        if (expirationDeadline.isBefore(deadline)) deadline = expirationDeadline;

        return Instant.now(clock).isBefore(deadline)
            ? Optional.of(deadline) : Optional.empty();
    }

    static Optional<Duration> ttl(
        Instant verifiedAt, Instant tokenExpiresAt,
        Duration maxPolicyTtl, Duration revocationTtl,
        Duration skewSafety, Clock clock
    ) {
        return deadline(
            verifiedAt, tokenExpiresAt, maxPolicyTtl,
            revocationTtl, skewSafety, clock
        ).map(end -> Duration.between(Instant.now(clock), end))
         .filter(d -> !d.isZero() && !d.isNegative()); // Java 17.
    }
}
```

**Note:** The code uses `Duration.isNegative()` and `Duration.isZero()` for Java 17 compatibility (avoiding `Duration.isPositive()` introduced in Java 18). These examples are **illustrative algorithms**; production code needs protection against overflow, nulls, negative skew, excessively large/malformed `exp` responses, and `nbf` policies. Crucially, **you must never write a Redis TTL larger than the remaining time until the absolute deadline**.

## 11. Positive cache and negative cache have different semantics

| Record type | Valid source | Policy-suggested TTL | Behavior on hit |
| --- | --- | --- | --- |
| **Positive** | AS returns `active:true`, metadata satisfies contract | Bounded by `exp`, revoke SLO | Construct principal from verified record, continue authorization |
| **Negative** | AS returns `active:false` for an authenticated request | Short, size/rate-limited | Reject token; do not disclose reason |
| **Dependency failure** | Timeout, TLS, AS 401 caller, 429/5xx | **Not a token-state cache entry** | Do not grant access, dependency unavailable |
| **Malformed response** | Missing `active`/wrong JSON types | **Do not create positive/negative** | Do not grant access, alert on contract violation |
| **Policy denial** | Audience/scope/object unmet | Do not store as AS token state | Handle at RS, avoid cross-RS confusion |

**The AS returning `active:false` is a successful remote call**, even though the token is rejected. Do not turn every negative result into an infrastructure error that causes a circuit breaker to OPEN when many requests present invalid tokens.

### Why does a negative cache need separate protection?

An attacker can send millions of random tokens. If every `active:false` creates a long-lived record, Redis suffers **cache pollution/DoS**. Limit **maximum entries, per-caller rate limits, short TTLs, and admission policies**, and do not store metadata about nonexistent tokens.

**Do not assume `active:false` is always permanent:** some tokens that have not reached `nbf` or have different visibility policies may become active later. Therefore, negative caches must have a conservative TTL grounded in the AS contract.

## 12. Spring Security: how should caching wrap OpaqueTokenIntrospector?

Core interface:

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@FunctionalInterface
public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

This is the main signature, not a complete copy of Spring Security source code. **Returning a principal means the token has been verified as valid in context**. Therefore, a distributed cache decorator **must verify that the record is still valid/matches the context before returning a principal**, not merely that `Redis GET` returned data.

Spring Security provides `SpringOpaqueTokenIntrospector` (builder `withIntrospectionUri` in modern versions, 6.5+) which calls the AS per RFC 7662. A minimally invasive layout:

```text
BearerTokenAuthenticationFilter
  -> OpaqueTokenAuthenticationProvider
     -> TokenPolicyDecorator               (issuer/audience/expiry, authorities)
        -> DistributedCachingIntrospector   (cache-aside)
           -> SpringOpaqueTokenIntrospector (HTTPS POST introspection)
```

**Do not cache the entire `SecurityContext`**, do not cache a default-constructed `BearerTokenAuthentication` containing the raw token, and do not persist framework `Authentication` objects across requests. Cache a **verified projection**, then construct the principal/authorities according to the contract and the active RS policy.

## 13. Java cache-aside pattern: separating codec, transport, and policy

Design a decorator with clear responsibilities:

- **`CacheKeyFactory`** derives the HMAC key from the token and configured namespace.
- **`VerifiedRecordCodec`** converts the verified principal into a **typed, integrity-checked payload**; validates schema/issuer/caller/absolute deadlines on decode.
- **`StringRedisTemplate`** atomically stores/reads values with TTL.
- **`delegate`** is the AS introspector.
- **`Clock`** enables unit testing of TTL and expiry.

```java
package example.security;

import java.time.Duration;
import java.time.Instant;
import java.time.Clock;
import java.util.Objects;
import java.util.Optional;

import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class DistributedCachingIntrospector implements OpaqueTokenIntrospector {

    // Contract bắt buộc của codec:
    // - projection typed, chỉ thuộc tính AS-verified được phép;
    // - authentication/integrity check cho value khi cần;
    // - kiểm schema, issuer, RS caller, policyVersion;
    // - kiểm absolute cacheExpiresAt, exp, audience/confirmation fields;
    // - decode không chấp nhận Java default typing hoặc class tùy ý.
    public interface VerifiedRecordCodec {
        Optional<OAuth2AuthenticatedPrincipal> decodeValid(
            String value, Instant now);
        String encode(OAuth2AuthenticatedPrincipal principal,
            Instant verifiedAt, Instant cacheExpiresAt);
        Optional<Instant> tokenExpiration(OAuth2AuthenticatedPrincipal principal);
    }

    public interface CacheKeyFactory {
        String forToken(String rawToken);
    }

    private final OpaqueTokenIntrospector delegate;
    private final StringRedisTemplate redis;
    private final VerifiedRecordCodec codec;
    private final CacheKeyFactory keys;
    private final Clock clock;
    private final Duration maxPositiveTtl;
    private final Duration revokeBudget;
    private final Duration skew;

    public DistributedCachingIntrospector(
        OpaqueTokenIntrospector delegate,
        StringRedisTemplate redis,
        VerifiedRecordCodec codec,
        CacheKeyFactory keys,
        Clock clock,
        Duration maxPositiveTtl,
        Duration revokeBudget,
        Duration skew
    ) {
        this.delegate = Objects.requireNonNull(delegate);
        this.redis = Objects.requireNonNull(redis);
        this.codec = Objects.requireNonNull(codec);
        this.keys = Objects.requireNonNull(keys);
        this.clock = Objects.requireNonNull(clock);
        this.maxPositiveTtl = Objects.requireNonNull(maxPositiveTtl);
        this.revokeBudget = Objects.requireNonNull(revokeBudget);
        this.skew = Objects.requireNonNull(skew);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        String key = keys.forToken(token); // HMAC namespace; never raw token.
        try {
            String payload = redis.opsForValue().get(key);
            if (payload != null) {
                Optional<OAuth2AuthenticatedPrincipal> cached =
                    codec.decodeValid(payload, Instant.now(clock));
                if (cached.isPresent()) {
                    return cached.get(); // Chỉ verified, unexpired projection.
                }
            }
        } catch (DataAccessException cacheUnavailable) {
            // Availability policy: thử AS trực tiếp nếu được phép.
            // Không lấy stale payload hoặc tự tạo principal.
        }

        // Nếu AS trả active:false hoặc lỗi: exception được propagate.
        OAuth2AuthenticatedPrincipal verified = delegate.introspect(token);
        Instant verifiedAt = Instant.now(clock);

        Optional<Instant> tokenExpiry = codec.tokenExpiration(verified);
        if (tokenExpiry.isEmpty()) {
            return verified; // Contract chọn không cache khi thiếu exp.
        }
        Optional<Instant> cacheDeadline = PositiveCacheTtl.deadline(
            verifiedAt, tokenExpiry.get(),
            maxPositiveTtl, revokeBudget, skew, clock);

        if (cacheDeadline.isPresent()) {
            String safeValue = codec.encode(
                verified, verifiedAt, cacheDeadline.get());
            // Tính TTL sát lúc ghi, không reset absolute deadline.
            Duration remaining = Duration.between(
                Instant.now(clock), cacheDeadline.get());
            if (remaining.isNegative() || remaining.isZero()) {
                return verified;
            }
            try {
                // Redis SET với expiry trong một lệnh; không sliding refresh.
                redis.opsForValue().set(key, safeValue, remaining);
            } catch (DataAccessException cacheUnavailable) {
                // AS vừa xác minh thành công: có thể dùng verified cho request này.
            }
        }
        return verified;
    }
}
```

**This is a skeleton with extension interfaces, not a complete production implementation.** `VerifiedRecordCodec` and `CacheKeyFactory` must be implemented, tested, and hardened for secrets, schema, and integrity. The code intentionally **does not implement negative caching, anti-stampede locking, or revocation fencing** — those layers require atomics covered in later sections.

### Two things to fix before using in environments requiring strict invalidation

1. The `redis.opsForValue().set(...)` line can cause a **stale write after revoke**; production must use **version/generation CAS + tombstone or an authoritative invalidation channel** from Sections 18–19, rather than an unconditional write.
2. `cacheDeadline` is computed **once** and stored in the payload, while the Redis TTL is recomputed right before the `SET` command. In production, add a safety margin for processing/network time between computing `remaining` and Redis executing it; never re-add TTL when retrying a write. `cacheExpiresAt` must be checked independently on read.

**A cache write failure** is not evidence that the token is invalid. If the AS just verified the token immediately beforehand and policy permits, the current request may proceed; however, if the system uses Redis to check a **mandatory revocation marker**, bypassing Redis is **not** safe. Strict revocation cases must fail closed when the marker cannot be read.

## 14. Implementing the codec: typed data only, never deserialize Authentication

A record structure contract (Java 17+ record):

```java
import java.time.Instant;
import java.util.List;

record VerifiedTokenCacheRecord(
    int schemaVersion,
    String issuerId,
    String rsCallerId,
    String policyVersion,
    Instant verifiedAt,
    Instant cacheExpiresAt,
    Instant tokenExpiresAt,
    String principalName,
    String subject,
    String clientId,
    List<String> audiences,
    List<String> scopes,
    String confirmationJkt,
    String confirmationCertificateThumbprint
) {}
```

**The codec must validate data before `new DefaultOAuth2AuthenticatedPrincipal(...)`**:

1. `schemaVersion` matches a supported version; do not fall back to unknown old schemas.
2. `issuerId`, `rsCallerId`, and `policyVersion` match trusted configuration **and never client headers**.
3. `now.isBefore(cacheExpiresAt)` and `now.isBefore(tokenExpiresAt - safetySkew)`; do not rely on Redis `PTTL` alone.
4. Scope/audience match **exact strings** and schema; do not do substring matching or derive custom roles from self-asserted values.
5. Only construct authorities from verified `scope`, e.g., `SCOPE_orders.read`; custom permission mappings must use an allowlist.
6. `cnf.jkt` or `cnf["x5t#S256"]` is preserved if the token is sender-constrained; **do not** treat the presence of `cnf` as a valid proof.
7. Never pass payloads containing JSON type/class metadata into Jackson `enableDefaultTyping`.
8. Integrity: verify the MAC/AEAD tag if the cache value resides within a non-absolute trust boundary.

**A cached value without a valid `active` state or missing data required by the RS must be rejected**, optionally deleted best-effort, and re-queried from the AS. Do not patch missing data with `Map.put("scope","*")` or assign audience from the HTTP Host header.

## 15. Spring Boot wiring with Redis and introspector

For a Spring Boot Servlet application:

```xml
<!-- Fragment dependencies, versions do BOM tương thích quản lý. -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-redis</artifactId>
</dependency>
```

Configuration example (Redis property names must match your Spring Boot version):

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-api-introspection
          client-secret: ${INTROSPECTION_CLIENT_SECRET}
  data:
    redis:
      host: cache.internal.example.test
      port: 6379
      ssl:
        enabled: true
app:
  security:
    expected-audience: orders-api
    introspection-cache:
      positive-ttl: 12s
      revocation-budget: 12s
      expiry-skew: 2s
      policy-version: orders-v7
```

**This is a configuration sample**, not a claim that Boot automatically creates a distributed introspection cache when the Redis starter is present. `app.security.introspection-cache.*` are **custom application properties and must be bound to a bean**. The Redis client needs appropriate authentication/ACL, TLS verification, connect/command timeouts, and secret management; simply enabling `ssl.enabled` does not replace all hardening steps.

Typical bean wiring:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.beans.factory.annotation.Value;
import java.time.Clock;
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class IntrospectionCacheConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
        StringRedisTemplate redis,
        DistributedCachingIntrospector.VerifiedRecordCodec codec,
        DistributedCachingIntrospector.CacheKeyFactory keys,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
        String introspectionUri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
        String introspectionClientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
        String introspectionClientSecret,
        @Value("${app.security.introspection-cache.positive-ttl}")
        Duration maxPositiveTtl,
        @Value("${app.security.introspection-cache.revocation-budget}")
        Duration revocationBudget,
        @Value("${app.security.introspection-cache.expiry-skew}")
        Duration expirySkew) {

        // Codec và key factory là beans có implementation thực tế riêng.
        OpaqueTokenIntrospector asDelegate = SpringOpaqueTokenIntrospector
            .withIntrospectionUri(introspectionUri)
            .clientId(introspectionClientId)
            .clientSecret(introspectionClientSecret)
            .build();

        return new DistributedCachingIntrospector(
            asDelegate, redis, codec, keys, Clock.systemUTC(),
            maxPositiveTtl, revocationBudget, expirySkew);
    }
}
```

**This is illustrative wiring with complete signatures**, but you must implement and register **`VerifiedRecordCodec` and `CacheKeyFactory`**, load HMAC/AEAD secrets securely, and add fencing if using event-based revocation. You can convert `@Value` to validated `@ConfigurationProperties`. The `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` builder is available in Spring Security 6.5+; older versions or reactive stacks must choose the corresponding API. **Do not** define a cached bean and then configure `SecurityFilterChain` to use a different `introspector(...)`; verify in tests that the filter chain actually invokes the wrapper.

## 16. Cache stampede and distributed single-flight

When a hot token's TTL expires, **100 RS threads** simultaneously see a miss and each thread calls the AS. This is a **cache stampede**; shared Redis does not prevent it automatically.

```mermaid
sequenceDiagram
    autonumber
    participant A as RS pod A
    participant B as RS pod B
    participant R as Redis
    participant AS as Authorization Server
    A->>R: GET key T1 -> miss
    B->>R: GET key T1 -> miss
    A->>R: SET lock:T1 nonceA NX PX 2000
    R-->>A: acquired
    B->>R: SET lock:T1 nonceB NX PX 2000
    R-->>B: not acquired
    A->>AS: Introspect T1 (bounded timeout)
    AS-->>A: active=true
    A->>R: conditional write positive entry + TTL
    A->>R: release lock if owner nonceA
    B->>R: bounded poll/read cache
    R-->>B: verified entry if still valid
```

### Redis SET NX PX

```redis
SET oi:{fingerprint}:lock random-owner-nonce NX PX 2000
```

Meaning: only create the lock if the key does not exist (**NX**), while setting an expiration **PX** so the lock does not persist forever if the pod crashes. This is a **technical suggestion**; it does not by itself solve cache value errors, revocation races, or failover consistency.

**Do not**:

- Use a lock without a TTL and let a crash cause a deadlock.
- When failing to acquire the lock, wait forever or return an expired cached positive entry.
- Use a single global lock across all tokens, bottlenecking the entire API.
- Use a raw token in lock names or logs.
- Generate continuous retries every few milliseconds from every pod, overloading Redis/AS.

**If the lock cannot be acquired and the cache still misses:** try reading/polling with a **very short deadline**; if no verified entry arrives by the deadline, depending on budget, either **call the AS directly with bounded concurrency** or return dependency unavailable. **Never construct a principal from unverified data**.

## 17. Releasing the lock: avoid deleting another pod's lock

When pod A's lock TTL expires before the AS responds, pod B may acquire a new lock. Pod A must not blindly `DEL` the lock because it would delete pod B's lock.

An illustrative Lua script:

```lua
-- KEYS[1] = lock key, ARGV[1] = owner nonce của caller
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

Modern Redis versions have equivalent conditional delete capabilities, but **version and semantics must be verified**. If using Lua/transactions on Redis Cluster, keys participating in an atomic operation must belong to the **same hash slot** when multiple keys are involved.

**Even safe lock release does not prevent stale writes:** an AS result returned from before a revocation may still be written by a pod after the invalidation event has deleted the cache. Therefore, **fencing/versioning/tombstone** is required rather than relying solely on a single-flight lock.

## 18. The most critical race condition: stale fill after revoke

Scenario:

```mermaid
sequenceDiagram
    autonumber
    participant A as RS pod A
    participant AS as Authorization Server
    participant E as Revocation consumer
    participant R as Redis
    A->>R: Cache miss cho T1
    A->>AS: POST introspect T1
    AS-->>A: active=true (snapshot trước revoke)
    AS->>AS: Revoke T1 commit
    AS-->>E: Revocation event
    E->>R: DEL cached-positive:T1
    Note over R: Cache không còn T1
    A->>R: SET cached-positive:T1 active=true TTL=20s
    Note over R: Stale entry được tái tạo SAU revoke!
```

**Simply calling `DEL` on the cache key when receiving an event is not enough.** If a request is mid-introspection or waiting on a lock, it can write the cached positive entry back after invalidation. A common solution is a **generation/fencing token**:

1. Before calling the AS, read the **generation `g0`** of the token/context in the trusted store.
2. When the AS revokes and the event is processed, the consumer **increments the generation**, sets a **tombstone/revoked** marker, and then deletes the positive entry.
3. Before writing `active:true` to the cache, the writer uses an **atomic compare-and-set**: write only if the generation still equals `g0` **and no tombstone exists**.
4. If the generation changed or a tombstone exists, **do not write the positive entry**; depending on risk, require re-introspection or reject that request.

**Important limitation:** if an AS revocation event **has not yet been sent or has not reached that region**, Redis cannot know about the change. Fencing only resolves **races after the store has recorded the invalidation**; it does not by itself provide “instant global revocation”. TTL must still bound the stale window, and event pipeline lag must be measured.

## 19. Pseudocode: generation, tombstone, and atomic write

Suppose there are three Redis keys for an HMAC-hashed token/context:

```text
oi:v4:<issuer>:<caller>:{<fingerprint>}:positive    -> verified result
oi:v4:<issuer>:<caller>:{<fingerprint>}:generation  -> monotonic integer
oi:v4:<issuer>:<caller>:{<fingerprint>}:revoked     -> tombstone marker
```

**The components inside `{...}` are a Redis Cluster hash tag**, ensuring keys of the **same token/context** map to the same hash slot for Lua atomic operations; `fingerprint` is the HMAC output, not the raw token. `issuer`/`caller` in the example are trusted, normalized identifiers; production should also include a policy/issuance version when appropriate to avoid key collisions. Even though tokens from two issuers may hash to the same slot, **the prefix still produces distinct keys**; do not forget this prefix when computing/invalidating cache entries.

### Safer positive write flow

```text
g0 = redis.GET(generationKey) OR 0

verified = AS.introspect(rawToken)  # remote call đáng tin
if verified.active != true:
    reject

result = redis.EVAL(atomicWriteIfUnchanged,
                    positiveKey, generationKey, revokedKey,
                    expectedGeneration=g0,
                    serializedVerifiedRecord,
                    remainingTtlMs)

if result == 0:
    # Có invalidate/revoke đồng thời hoặc state không chắc chắn.
    # Không lưu active result; recheck AS hoặc fail closed theo policy.
    reject_or_reverify
else:
    # Vẫn cần kiểm aud/scope/object khi request đi vào API.
    continue_authorization
```

### Illustrative atomic script

```lua
-- KEYS[1] positiveKey, KEYS[2] generationKey, KEYS[3] revokedKey
-- ARGV[1] expectedGeneration, ARGV[2] cache payload
-- ARGV[3] remainingTtlMs (đã tính nhỏ hơn absolute deadline)
local current = redis.call("GET", KEYS[2])
if not current then current = "0" end
if current ~= ARGV[1] then return 0 end
if redis.call("EXISTS", KEYS[3]) == 1 then return 0 end
local ttl = tonumber(ARGV[3])
if not ttl or ttl <= 0 then return 0 end
redis.call("SET", KEYS[1], ARGV[2], "PX", ttl)
return 1
```

### Illustrative atomic invalidation

```lua
-- KEYS[1] positiveKey, KEYS[2] generationKey, KEYS[3] revokedKey
-- ARGV[1] tombstoneTtlMs (>= token remaining lifetime + race margin)
redis.call("INCR", KEYS[2])
redis.call("PSETEX", KEYS[3], ARGV[1], "1")
redis.call("DEL", KEYS[1])
return 1
```

**Implementation warnings:**

- `generationKey` must have a lifecycle guaranteeing **it does not reset to 0 while old writers are still running**; if the key expires/resets, there is an **ABA** risk. Use a monotonic durable generation/version or a TTL/bounded in-flight window that is long enough, and test it.
- Tombstone TTL must cover the remaining time the token could still be recognized by the AS, event/in-flight delays, and key reuse risks. Do not let tombstones expire too early and then accept stale records.
- Redis Cluster atomic scripts require keys in the same hash slot; do not use transactions spanning multiple slots and assume atomicity.
- If the AS reissues the **same raw token value** after revocation (not recommended), an issuance version/token identifier is needed to separate generations.
- If Redis failover restores an old snapshot, generation/tombstone may be lost; for strict SLOs, a durable ledger/AS source-of-truth check is required, not just volatile Redis cache.
- Pseudocode **is not a complete production implementation**: it lacks idempotency, outbox delivery, authenticated event signatures, leases/retries/observability, and differing policy mappings.

## 20. Revoke events, outbox, and idempotent invalidation

**Do not** send raw bearer tokens over the message bus just to locate cache keys. The AS can publish a **protected token handle**, an issued token ID, or a mapping key that only trusted invalidation consumers can resolve. Events should include:

| Field | Role |
| --- | --- |
| `eventId` | Idempotency/deduplication for at-least-once delivery |
| `issuerId` | Selects the right AS/trust namespace |
| `tokenId` or protected cache reference | Identifies the entry to invalidate without **emitting the raw token** |
| `revokedAt` | Auditing and measuring propagation lag |
| `generation` / sequence | Drops stale events, preserves monotonic state |
| `grantId` / token family (if authorized) | Invalidates multiple tokens upon grant revocation |
| Authenticated producer metadata | Prevents trusting forged external events |

**AS commits first, then publishes** is the ordering that must be guaranteed via a **transactional outbox or equivalent mechanism**. If publishing happens before DB commit, the RS may delete the cache while the AS still returns active from an old replica and a writer refills it. If DB commits and publish fails, the token is revoked while the RS does not know; an outbox enables durable retries.

**Idempotent consumer:** duplicate events must not decrement generation or “unrevoke” a token. For out-of-order events, use a monotonic sequence/version per token/grant. **Lossy pub/sub is not enough** to guarantee revocation; a durable stream/queue and **periodic reconciliation** may be used.

**Do not claim absolute guarantees for revoke events:** delayed events, consumer lag, partitions, or Redis failovers can still allow stale cache entries to survive within the TTL. Measure and publish the **maximum acceptable window**, rather than replacing it with an unconditional “real-time” promise.

## 21. Multi-region: same token, potentially two different answers

Suppose there are two regions:

```text
Region A: RS-A -> Redis-A -> AS replica-A
Region B: RS-B -> Redis-B -> AS replica-B
Revocation event bus phân phối từ AS primary đến cả hai vùng.
```

When token T1 is revoked, the following may happen:

- Redis-A has deleted the positive entry, while Redis-B has not yet received the event.
- AS replica-A returns `active:false`, while AS replica-B still sees the old grant due to replication lag.
- RS-B reads the stale positive entry from Redis-B and allows access within the TTL.
- The event reaches B, but an in-flight writer refills `active:true` if fencing is missing.
- Failing over to an older Redis replica causes a revoked key thought to be deleted to **reappear**.

| Multi-region issue | Mitigation |
| --- | --- |
| Event propagation lag | Durable stream, monitored consumer lag, reconciliation |
| AS replica consistency | AS ensures token-state semantics and owns `active` |
| Multi-tier L1/L2 staleness | L1 TTL ≤ L2, event invalidation, and local deadline checks |
| Redis failover/data resurrection | Absolute `cacheExpiresAt`, durable revocation ledger if needed |
| Region isolation | Key namespace by issuer/caller/policy; ACL by tenancy |
| Network partition | Do not fail open; cache hit only within approved TTL |
| Clock skew | NTP, safety margin, absolute expiry check; fail closed if uncertain |
| Event ordering/duplicates | Monotonic generation and idempotent consumer |

**Do not try to guarantee “instant” global revocation using only two asynchronous Redis clusters**. If a sensitive operation cannot tolerate propagation delay, it requires **fresh authoritative validation** or a strongly consistent revocation state system.

## 22. Redis outage and AS outage: fail-closed matrix

| Redis | AS | Cache data | Acceptable decision |
| --- | --- | --- | --- |
| Healthy | Healthy | Positive hit within TTL | May use valid record and continue authorization |
| Healthy | Healthy | Miss | Call AS, check active, cache with TTL if contract met |
| Healthy | AS timeout | Positive hit within TTL | May use **only if approved by policy**, do not extend |
| Healthy | AS timeout | Miss/expired TTL | **Do not grant access**, dependency unavailable |
| Healthy | AS returns active:false | Miss | **401**; short negative cache if policy permits |
| Redis down | AS healthy | Cannot read cache | May introspect **directly** if Redis is only an optimization |
| Redis down | AS down | Cannot read cache | **Do not grant access**, may return 503 |
| Redis down | AS healthy | Mandatory revocation tombstone in Redis | **Do not bypass tombstone**, must fail closed or use another authoritative source |
| Redis stale replica | AS healthy | Positive version uncertain | Do not trust cache as source of truth; revalidate |
| Redis data corrupted | AS healthy | Invalid schema/MAC | Do not create principal; discard record and check AS |

**A Redis error is not a `BadOpaqueTokenException`**: it does not prove the token is inactive. **An AS error is also not `active:false`**. Neither may be “rescued” with a default principal.

### Circuit breaker around the AS

A **CircuitBreaker** should count **AS timeouts/5xx/TLS errors**, not `active:false` tokens as infrastructure failures. Cache hits do not need to pass through the AS breaker. When the breaker is OPEN and the cache misses, the RS **has no fresh evidence**; fail closed. Retries must be bounded and must not retry invalid tokens or 401 client credentials.

## 23. Audience, scope, principal, and object permissions must still be checked

Example T1:

```json
{
  "active": true,
  "sub": "user-123",
  "client_id": "sales-portal",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1999999999
}
```

Even on a cache hit:

```mermaid
flowchart TD
    H["Cache hit verified record"] --> TTL{"Cache deadline + exp còn hạn?"}
    TTL -- "Không" --> MISS["Không dùng cached principal"]
    TTL -- "Có" --> ASID{"Issuer/RS caller/policy version đúng?"}
    ASID -- "Không" --> MISS
    ASID -- "Có" --> AUD{"aud bao gồm orders-api?"}
    AUD -- "Không" --> DENY["Reject wrong audience"]
    AUD -- "Có" --> SCOPE{"SCOPE_orders.read đúng operation?"}
    SCOPE -- "Không" --> FORBIDDEN["403 insufficient_scope"]
    SCOPE -- "Có" --> OBJ{"Đúng user/tenant/order owner?"}
    OBJ -- "Không" --> DOMAIN["403/404 theo domain policy"]
    OBJ -- "Có" --> OK["Allow theo business logic"]
```

**Do not cache “permission to access `/orders/42`” indefinitely per token**. Object permissions can change independently of the token grant. Domain authorization must read current data or use a separate domain cache designed with appropriate consistency/SLOs.

**Client Credentials tokens do not always have a user subject**. `client_id` in the introspection response is the OAuth client, distinct from the RS introspection caller credential. Do not automatically assign `sub=client_id` and use it as order ownership.

## 24. DPoP/mTLS: distributed caching does not replace sender proof

An opaque token may be sender-constrained by the AS:

- **DPoP (RFC 9449)**: `cnf.jkt` metadata; the RS verifies the **DPoP proof JWT** signed with the private key on the current request, checking `htm`, `htu`, `iat`, `jti`, `ath`, and nonce when required.
- **mTLS (RFC 8705)**: `cnf["x5t#S256"]` metadata; the RS verifies the authenticated client certificate and matching thumbprint.

**A cached introspection record** may contain verified `cnf`, but:

1. `cnf.jkt` only **binds the token to a public key**; it does not prove the current client possesses the private key.
2. DPoP proof `jti` requires a replay cache/atomic check **separately per request**; do not cache “proof valid” once and reuse it.
3. Client certificate headers from the Internet **are untrusted**; a trusted TLS gateway context is required.
4. If the cache codec drops `cnf`, **do not downgrade a sender-bound token to Bearer**.
5. A cached active token is still rejected if the proof is invalid/expired/replayed.

**Two distinct cache types:** the distributed **introspection cache** stores token state with TTL per the revocation SLO; the **DPoP replay store** stores proof `jti`/nonce within the anti-replay window and needs separate atomicity. Do not arbitrarily share the same key/TTL semantics.

## 25. Privacy, encryption, and Redis security hardening

A distributed cache is typically accessible to more operators, pods, and backup tools than local memory. A single ACL misconfiguration could allow an actor to write `active:true` metadata or read subject data.

| Protection layer | What to do |
| --- | --- |
| **Network** | Private Redis endpoint, firewall/allowlist, TLS verification, never expose to Internet |
| **Authentication** | Per-app/service Redis ACL user, credential rotation, TLS/mTLS if applicable |
| **Authorization** | Read/write restricted to the RS prefix; disallow `KEYS *`/unnecessary admin commands |
| **Data minimization** | Store only the trusted projection required by the AS–RS contract |
| **Data integrity** | AEAD/MAC for records if required by trust boundary; strict schema/version |
| **At-rest encryption** | Encrypted storage snapshots/backups, restricted operator access |
| **Secrets** | HMAC/AEAD keys in a secret manager with key versioning/rotation |
| **Logs/APM** | Redact command args, raw tokens, cache values, subject/client/tenant |
| **Eviction** | Do not rely on Redis eviction to “invalidate tokens”; misses must re-introspect |
| **Retention** | Appropriate TTLs, backup retention/privacy deletion requirements |

### HMAC key rotation

Changing the HMAC secret changes fingerprints/keys; use a **new namespace version** and accept a controlled cold-cache miss/AS load spike. **Do not** try to guess old tokens from cache keys, and do not dump all of Redis to migrate to a new key. For key rotation, consider short TTLs, per-region rollout, and AS quotas.

**Redis key HMAC does not protect the cache value from modification.** If an actor can write values, they can alter scope/audience/exp in the record. To prevent forged data, enforce **trusted writer ACLs** and, where appropriate, use **authenticated serialization** (AEAD with AAD binding issuer/caller/policy/key version).

## 26. Monitoring, SLOs, and auditing distributed caches

| Metric | Meaning | Pitfalls to avoid |
| --- | --- | --- |
| `cache_hit_total{result=positive/negative}` | Hit ratio, effectiveness | Do not attach token/user/client ID |
| `cache_miss_total` | Volume of calls that may reach AS | Do not confuse miss with invalid token |
| `cache_decode_rejected_total` | Records failing schema/deadline/MAC | Do not auto-accept malformed data |
| `cache_write_skipped_total{reason}` | TTL≤0, stale generation, missing exp | Reason must use a fixed allowlist |
| `cache_stampede_lock_contention` | Concurrency level on hot keys | Do not record raw keys in metrics |
| `introspection_request_total{outcome}` | active/inactive/timeout/AS 401 | AS `active:false` is a remote-call success |
| `introspection_latency_seconds` | AS availability/performance | Separate hits vs remote calls |
| `redis_command_latency_seconds` | Redis dependency | Correlate with pool saturation |
| `revocation_event_lag_seconds` | Delay from AS commit to invalidation | Measure across every region |
| `revoked_token_acceptance_window` | Time RS still accepts token after revoke | Security SLO target |
| `cache_tombstone_conflict_total` | Stale fills blocked by fencing | Check duplicate/out-of-order events |
| `redis_failover_total` | Risk of record resurrection | Verify generation persistence |

**Do not treat P95 cache hit latency as proof of safe revocation**. Good latency can coexist with stale authorization. You must measure **from AS revoke commit until every RS in scope rejects the token**, including L1/L2, replica lag, events, and region failover.

### Suggested alerts

- Abnormal drop in positive cache hit rate, sudden spike in AS RPS.
- Redis pool saturation/timeouts, AS circuit breaker OPEN simultaneously.
- Revocation event consumer lag exceeding budget.
- High number of stale generation writes rejected, indicating rising event race conditions.
- Redis failover/restore without verified tombstone consistency.
- L1 or Redis instance holding a positive entry past its absolute deadline.
- Raw Bearer token/client secret appearing in logs or metrics.

## 27. Unit testing TTL, key isolation, and codec

Unit tests should verify **core logic** without spinning up a real AS/Redis. Table:

| Unit test | Expected result |
| --- | --- |
| HMAC with same token/key | Deterministic fingerprint |
| Token T1 different from T2 | Different cache keys |
| Same token but different issuer | Different key namespaces |
| Same token but different RS caller | Different cache keys |
| Key rotation/new version | Different cold-cache namespace |
| `t_exp` near present | TTL capped, never exceeds `exp` |
| `exp` already past | Not cached; token-level validation must reject |
| `exp` missing when required by policy | No positive cache |
| `maxPolicyTtl` longer than revoke budget | Shorter revoke budget is used |
| Value has `cacheExpiresAt` in the past | Decode rejects even if Redis key still exists |
| Value has wrong `issuerId` | No principal created |
| Value has wrong `policyVersion` | No principal created |
| Cache value JSON violates schema | No Authentication created; revalidate or error |
| Unknown scope | Does not auto-generate `ROLE_ADMIN` |
| `cnf` required for DPoP but dropped by codec | Test fails/does not cache |
| Cache store fails after AS just verified successfully | May use AS result per optimization policy |
| Redis used as mandatory revocation ledger is unreadable | **Fail closed**, no bypass |

### Unit test checking TTL with a fixed Clock

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class PositiveCacheTtlTest {

    @Test
    void cacheTtlIsCappedByRevocationBudgetAndExp() {
        Instant now = Instant.parse("2026-12-05T10:00:00Z");
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);

        var result = PositiveCacheTtl.ttl(
            now,
            now.plusSeconds(60),
            Duration.ofSeconds(30),
            Duration.ofSeconds(8),
            Duration.ofSeconds(2),
            clock);

        assertTrue(result.isPresent());
        assertEquals(Duration.ofSeconds(8), result.get());
    }

    @Test
    void neverCachesBeyondExpirationSafetyMargin() {
        Instant now = Instant.parse("2026-12-05T10:00:00Z");
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);

        var result = PositiveCacheTtl.ttl(
            now, now.plusSeconds(3),
            Duration.ofSeconds(30),
            Duration.ofSeconds(20),
            Duration.ofSeconds(2),
            clock);

        assertEquals(Duration.ofSeconds(1), result.orElseThrow());
    }

    @Test
    void missingExpirationDisablesPositiveCache() {
        Instant now = Instant.parse("2026-12-05T10:00:00Z");
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);

        assertTrue(PositiveCacheTtl.ttl(
            now, null,
            Duration.ofSeconds(30),
            Duration.ofSeconds(20),
            Duration.ofSeconds(2),
            clock).isEmpty());
    }
}
```

**Integration tests must be added** for TTL atomics/Redis command semantics and real/stub AS systems; Clock unit tests do not prove that Redis and pod clocks are synchronized.

## 28. Integration testing Redis + AS stub and fault injection

```mermaid
sequenceDiagram
    autonumber
    participant T as Test runner
    participant A as RS pod A
    participant B as RS pod B
    participant R as Test Redis
    participant AS as Introspection stub
    T->>A: Bearer T_ACTIVE
    A->>R: Cache miss
    A->>AS: POST introspect T_ACTIVE
    AS-->>A: active=true, aud=orders-api, exp, scope
    A->>R: SET verified projection + TTL
    T->>B: Bearer T_ACTIVE
    B->>R: Cache hit verified entry
    Note over AS: Chỉ một AS query (nếu single-flight hiệu lực)
    T->>AS: Revoke T_ACTIVE (trên stub state)
    AS-->>R: Invalidation event / generation bump
    T->>B: Bearer T_ACTIVE sau invalidate
    B->>R: Cache miss/tombstone
    B->>AS: Recheck hoặc reject theo revocation policy
    AS-->>B: active=false
    B-->>T: 401 invalid_token
```

**A valid integration suite needs:**

1. **Use HTTP through the real `SecurityFilterChain`**, not `with(opaqueToken())` to mock Authentication; the latter does not test introspection/caching.
2. Have a **real Redis in the test environment** or an equivalent instance accurately simulating TTL, Lua, and atomicity; in-memory fakes only suffice for unit tests.
3. Have an AS stub accepting the proper POST and **RS introspection caller credentials**, not production secrets.
4. RS pod A introspects T1; RS pod B hits L2 and **does not call AS again** within the TTL if the scope/caller contract matches.
5. RS A and RS B belonging to **different callers/policies** do not share principals even if the token string is identical.
6. An active token with a different aud/scope is rejected by RS policy after a cache hit.
7. AS returns `active:false` → no positive entry is created; negative caching, if enabled, must be bounded.
8. Cache TTL expires → AS is called again; if AS has revoked → request is rejected.
9. AS timeout with a valid-TTL cache hit → behavior per policy; miss → fail closed.
10. Redis down, AS healthy → may verify directly if Redis does not have a mandatory tombstone policy.
11. Redis down, AS down → no `Authentication` created.
12. While an AS call is in flight, an invalidation event arrives → stale writer is blocked by **CAS generation**.
13. Redis replica lag/failover → does not restore permissions beyond cache deadline/revocation policy.
14. Sender-bound token: cache hit without DPoP/mTLS proof is still rejected.
15. Logs, Redis keys, and metrics contain no raw tokens/secrets.

**Do not test only the happy path.** The hardest part of distributed caching is **interleavings**: revocation events, AS responses, Redis invalidation, writer timeouts, Redis primary failover, and policy version changes.

## 29. Security and consistency testing matrix

| Test | Expected result |
| --- | --- |
| First-time active token | AS verifies, positive record stored with TTL |
| Second active token request on another pod | Hits L2, does not skip policy |
| Token revoked while positive TTL remains | Accepted only within approved SLO |
| Token revoked, positive TTL expired | No longer grants access |
| Token expired while Redis key still exists | Local absolute deadline check rejects |
| T1/T2 with same `sub`, different scopes | Does not mix cached authorities |
| Token T1 with same value across issuers A/B | Namespace isolation |
| One token, different introspection callers A/B | No cross-leakage of metadata |
| Token with `aud=billing-api` at Orders RS | Rejected despite cache hit |
| Missing `orders.write` scope calling POST | 403 even though token is active |
| Object belonging to different tenant | 403/404 even if token has `orders.read` |
| AS active:false | No positive record stored |
| AS 401 due to wrong RS credentials | Not negative-cached as invalid token |
| AS HTTP 429/5xx/timeout | No fabricated positive/negative state |
| Malformed cache JSON/invalid MAC | No principal created; check AS or fail closed |
| Cache key using raw access token | Security audit fails |
| `HMAC` key rotated | Correct namespace version and not logged |
| Redis SET without expiry | Test fails, key must have TTL |
| Cache hit refreshes its own TTL | Test fails, absolute deadline must not slide |
| Redis evicts an entry | Miss → re-introspection, do not auto-deny as revoked |
| Single-flight lock has TTL | Crash does not hold lock forever |
| Lock owner A expires, B acquires lock | A does not delete B's lock |
| 1000 pod threads miss same T1 | Bounded AS calls and concurrency |
| Revoke event arrives while AS call in flight | Stale fill blocked by generation fence |
| Revoke event arrives before DB commit | Test catches outbox ordering bug |
| Duplicate or out-of-order events | Consumer is idempotent/monotonic |
| Generation key expires and resets to 0 | No ABA stale write |
| Tombstone expires too early | Must not restore revoked token access |
| Redis failover restores old positive | Deadline/revocation ledger blocks or fails closed |
| Region B receives revoke event late | Propagation lag measured against SLO |
| L1 hit after L2 invalidation | L1 TTL/invalidation bounds stale window |
| AS unavailable, cache miss | Verification unavailable, do not grant access |
| Redis unavailable, AS available | Direct verification if cache is optimization only |
| Redis unavailable with mandatory tombstone | Do not bypass ledger |
| Cached DPoP-bound token, wrong proof | Reject request |
| Cached mTLS-bound token, forged cert | Reject request |
| Authentication serialization contains raw Bearer | Test fails, use typed projection |
| Monitoring labels contain token ID | Test fails, cardinality/privacy violation |
| Deploy new policy version | Do not read old records violating policy |
| High-risk endpoint requires fresh validation | Cache hit does not bypass fresh policy |

**All tests require synthetic tokens, fake metadata, and approved environments**. Do not send production bearer credentials to cache test systems, logging/tracing pipelines, or benchmark tools without guaranteed access boundaries.

## 30. End-to-end scenario: two regions and a revoked token

Suppose the AS issues T1 for Orders API:

```text
T1:
  active = true
  aud    = orders-api
  scope  = orders.read
  sub    = user-123
  exp    = 10:03:00

Cache policy:
  maxPositiveTtl = 20 giây
  revokeBudget   = 10 giây
  skewSafety     = 2 giây
```

| Time | Region A | Region B | Consequence |
| --- | --- | --- | --- |
| **10:00:00** | AS verifies T1, Redis-A stores `active:true` until **10:00:10** | No record yet | Cached evidence valid for at most 10 seconds |
| **10:00:02** | Cache hit | AS verifies T1, Redis-B stores until **10:00:12** | The two regions have **different** cache deadlines |
| **10:00:04** | AS commits revoke of T1 | Event in transit | AS is the authoritative source of revocation |
| **10:00:05** | Receives event: tombstone/generation/invalidate | Has not received event yet | A blocks stale fill; B may still have cache |
| **10:00:08** | T1 rejected per marker/AS policy | B still cache-hits within TTL | **Revocation lag** exists in region B |
| **10:00:10** | A's entry would also expire by TTL | B still has entry until **10:00:12** if not invalidated | TTLs are not synchronized across regions |
| **10:00:11** | A continues rejecting | B receives revoke event, deletes positive, and writes marker | Both regions reject T1 |
| **10:00:13** | If AS/Redis fails, no new access granted | Same | No fallback to stale `active:true` |

**Key takeaway:** tentatively region B still accepts T1 until 10:00:11 → **7 seconds after AS commit**. If the event were completely lost, B's TTL lasts until 10:00:12 → **8 seconds after commit** in this scenario, within `revokeBudget=10s`. However, that **only holds if Redis has no old-record resurrection, L1 does not extend TTL, clocks are accurate, and AS state consistency is sound**.

The revocation SLO **cannot be measured from TTL config alone**. You must test end-to-end across all regions, including retries/events, cache failover, policy versions, in-flight requests, and the exact moment the AS actually commits the revocation.

## 31. Runbook when distributed caching slows revocation or causes an AS storm

### Step 1 — Determine scope

Using correlation IDs/AS cluster/region, inspect cache hit rate, Redis command latency, positive TTL, missing exp, revocation event lag, AS introspection QPS, and circuit-breaker state. Do not put raw tokens/keys on dashboards.

### Step 2 — Classify the incident

- **AS storm**: multiple pods miss simultaneously, lock is not working, or TTL is too short/synchronized.
- **Stale authorization**: cache deadline too long, L1 forgot to invalidate, AS replica lag, event has not arrived, or a writer refilled after `DEL`.
- **Cross-context leak**: key missing issuer/RS caller/policy version, codec holds overly broad metadata.
- **Fail-open**: AS/Redis failed, yet code returned a stale or default principal.
- **Data resurrection**: Redis failover/restore brought back an old positive record or generation.

### Step 3 — Safe containment

Reduce retries, enable bulkheads, cap AS introspection concurrency, and fix single-flight and TTL according to SLO. For suspected stale grants, **do not use stale cache entries**; temporarily switch to authoritative online AS verification if the AS can handle the load and the network is trusted, or **fail closed** if not guaranteed. Never use `permitAll()` and never fabricate `SCOPE_*`.

### Step 4 — Verify revocation propagation

Measure timestamps of AS commit, outbox publish, event consumer ack, Redis invalidation, L1 invalidation, and the last request that still accepted the token. Test **stale fill** with concurrency tests, monotonic generation, tombstone retention, and event deduplication.

### Step 5 — Verified recovery

After fixing the bug, run AS-stub + Redis multi-pod tests, test revoking while an AS call is in flight, Redis failover, and network partitions. If a cache flush is needed, **forecast AS load** and roll out with rate limiting; flushing all of Redis at once can trigger a system-wide cache stampede.

### Step 6 — Record and prevent recurrence

Determine security impact by audience/scope/tenant/operations, staleness duration, and number of requests within the window. Add a revocation SLO dashboard, race condition tests, event lag alerts, and a key rotation runbook. Do not record raw tokens/client secrets in incident tickets.

## 32. Pre-production implementation checklist

- [ ] Cache is an **optimization with TTL**, not a replacement for the AS authoritative token/grant store.
- [ ] L1/L2/shared/per-region architecture is decided based on **revocation SLO** and failure domains.
- [ ] Keys use an **HMAC token fingerprint**, separating issuer, RS caller, and policy/schema version.
- [ ] Never key by raw token, `sub`, `client_id`, or user alone.
- [ ] Cached values are typed projections, never serialized `Authentication` or arbitrary Java objects.
- [ ] Values contain absolute `verifiedAt`/`cacheExpiresAt`/`exp` and verify schema/integrity on read.
- [ ] Positive TTL **never exceeds `exp`** per RFC 7662, bounded by policy/revoke SLO and skew margin.
- [ ] Cache hits **never** reset/slide the TTL.
- [ ] Tokens missing `exp` under this contract **are not positively cached**; never infer infinite lifetime.
- [ ] Negative cache, if enabled, has a short TTL and size limits; never cache AS transport/client credential errors as token state.
- [ ] Redis `SET` stores payload and expiry atomically; never leave keys without expiration.
- [ ] Cache stampede mitigation uses **single-flight/bounded concurrency**, lock owner nonce, and TTL.
- [ ] Lock release verifies the owner; never blindly `DEL`.
- [ ] Revocation events from AS have outbox/durable delivery, authentication, and idempotency/sequence numbers.
- [ ] Generation/tombstone/CAS is in place if policy requires preventing **stale fill after revoke**.
- [ ] Tombstone/generation does not expire before in-flight/expiry risk; no ABA hazard.
- [ ] Multi-region event lag, AS replica consistency, and Redis failover have been fault-tested.
- [ ] Redis down + AS healthy: direct verification only when Redis is not a mandatory revocation ledger.
- [ ] Redis/AS down: never create `Authentication` or extend cache past expiration.
- [ ] When AS circuit breaker is OPEN, only cache hits still within TTL may proceed per policy.
- [ ] Audience, scope, tenant, and object authorization are re-applied on every request.
- [ ] DPoP/mTLS sender proof is checked **on every request**; never store a shared “proof valid” flag per token.
- [ ] Redis TLS/ACL, at-rest encryption, value integrity, and key rotation are managed.
- [ ] Metrics contain no tokens/fingerprints/user IDs; revocation propagation SLO dashboard exists.
- [ ] Unit tests, AS stub integration, Redis atomic Lua tests, and multi-pod/region chaos tests all pass.

## 33. Self-check questions

1. How does a distributed cache differ from a local cache in Spring Resource Server?
2. Under what conditions does RFC 7662 allow caching introspection responses, and what is the mandatory limit when the response includes `exp`?
3. Why is `cacheKey=sub` wrong if a user has two tokens with different scopes?
4. What does an HMAC key do for a token fingerprint, and why does it **not** automatically protect the cache value?
5. Why must the key separate issuer/AS, RS introspection caller, and policy version?
6. How does a positive cache differ from a negative cache in data source and TTL?
7. When the AS returns `active:false`, does that prove the token was revoked?
8. Why must an AS timeout not be negative-cached as `active:false`?
9. If a Redis key still exists but `cacheExpiresAt` has passed, may the RS construct a principal?
10. Why must a Redis hit not re-run `EXPIRE` with the initial TTL?
11. If the cache codec drops the `cnf.jkt` field of a DPoP-bound token, what is the risk?
12. How does a cache stampede happen when 100 pods miss a hot token simultaneously?
13. What does `SET key value NX PX 2000` help with; why does the lock still not solve stale fill?
14. Why must lock release verify the owner nonce before `DEL`?
15. What sequence of events causes a positive cache entry to be written back **after** a revocation event deleted it?
16. Under what conditions does generation/fencing CAS protect against stale writes, and what does it **not** solve?
17. Why can using only Redis Pub/Sub without an outbox/reconciliation lose invalidations?
18. When Redis-A receives a revoke but Redis-B has not yet received it, how must the revocation SLO be measured?
19. When Redis is down but the AS is still running, in which cases can direct introspection be used?
20. If Redis is used as a **mandatory revocation ledger**, why must it not be skipped when Redis is down?
21. Why must a cached token that already has `SCOPE_orders.read` still check object ownership?
22. How do a DPoP `jti` replay store and a distributed introspection cache differ?
23. In what way can a Redis failover cause a revoked positive entry to “resurrect”?
24. Why does MockMvc's `with(opaqueToken())` not prove that Redis/introspection caching is working?
25. Which metrics directly reflect stale authorization risk rather than performance alone?

**Remember:** **Distributed caching reduces introspection load across multiple Resource Server replicas, but introduces a security state system with latency**. To use it safely, you must **cache per exact token/issuer/RS caller, store only verified metadata, bound TTL by `exp` and the revocation SLO, mitigate cache stampedes, prevent stale writes after revocation via controlled fencing/invalidation, and never fail open when AS/Redis encounters errors**. Redis does not replace the AS, a positive cache does not replace tenant/object authorization, and cached `cnf` does not replace per-request DPoP/mTLS proofs. **Always test multi-pod, multi-region, Redis failover, and revocation races** rather than only measuring hit ratio.

**Official documentation and RFC references:**

- RFC 7662 — *OAuth 2.0 Token Introspection*, Section 4 on caching: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- RFC 8707 — *Resource Indicators for OAuth 2.0*: https://www.rfc-editor.org/rfc/rfc8707.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
- Spring Security — *Servlet OAuth2 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *OpaqueTokenIntrospector API*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html
- Spring Data Redis — *Reference Documentation*: https://docs.spring.io/spring-data/redis/reference/
- Redis — *SET command (NX/PX/EX)*: https://redis.io/docs/latest/commands/set/
- Redis — *EXPIRE command*: https://redis.io/docs/latest/commands/expire/
- Redis — *Transactions and scripting*: https://redis.io/docs/latest/develop/interact/transactions/
- Redis — *Cluster specification*: https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/
