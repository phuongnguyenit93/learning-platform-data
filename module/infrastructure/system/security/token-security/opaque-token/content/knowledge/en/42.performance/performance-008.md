# Parallel Requests

## 1. The core problem: one token, hundreds of simultaneous requests

A browser opens a dashboard page. The client makes multiple parallel requests to APIs:

```http
GET /api/profile HTTP/1.1
Authorization: Bearer opq_SYNTHETIC_T
```

```http
GET /api/invoices HTTP/1.1
Authorization: Bearer opq_SYNTHETIC_T
```

```http
GET /api/notifications HTTP/1.1
Authorization: Bearer opq_SYNTHETIC_T
```

All three requests can reach the same Resource Server (RS) at the same moment. A cluster with thousands of users, each opening a page that fires 10–20 parallel requests, can cause introspection requests to the Authorization Server (AS) to spike if the RS calls `POST /introspect` for every request even when the token is identical.

With an **opaque access token**, the RS typically does not verify a signature and claims inside the token string itself like a signed JWT; the RS asks the AS via **OAuth 2.0 Token Introspection, RFC 7662**, or uses a verified snapshot still valid under cache policy. Verification must preserve these conditions: `active`, token kind, issuer/trust boundary, intended audience, expiration, scope, tenant/policy, sender constraint where applicable, and revocation freshness.

A commonly proposed optimization is **single-flight**: when multiple requests need to verify the **same token and same verification context**, one request performs remote introspection; the remaining requests wait for the verified result. However, if implemented wrong, single-flight can introduce severe bugs:

- Sharing an `active=true` result across incompatible audiences or tenants.
- Caching a revoked token because an older remote result arrived after invalidation.
- Leaving futures stuck in the map forever when the AS times out.
- Letting one waiter cancellation abort verification for all other requests.
- Waiting indefinitely on a Servlet request thread, starving the entire pool.
- Skipping DPoP proof/mTLS certificate checks per request because token state was shared.
- Exposing raw bearer tokens via keys in maps, Redis, logs, metrics, or traces.
- Creating a thundering herd across **many distinct tokens**, even when same-token single-flight works well.

This lesson belongs to the **Performance** chapter, under **Parallel Requests**, of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The module scope covers OAuth 2.0 opaque tokens (as distinct from JWTs), RS verification via introspection, scope/audience/expiration/revocation/caching, and resilience. **Parallel requests** are approached both as a performance problem and as a security boundary.

> **Principle:** Coalesce **token verification work** when sharing the same trust context, never coalesce business access rights across HTTP requests. Every request must still pass its own authorization and any sender proof for that specific request. When the AS cannot verify, fail closed; never infer `active=true`.

## 2. Learning objectives

After this lesson, you will be able to:

1. Explain why parallel request bursts generate many introspection calls.
2. Distinguish fan-out, concurrency, throughput, latency, queueing, and head-of-line blocking.
3. Distinguish **per-token single-flight**, positive caching, and distributed caching.
4. Identify safe coalescing conditions by issuer, audience, token kind, and verification policy.
5. Design token-key derivation using server-side HMAC, avoiding raw tokens in metrics/caches.
6. Use `ConcurrentHashMap`/`CompletableFuture` or an equivalent mechanism to coalesce calls and clean up entries on completion/exception.
7. Design a bounded in-flight map, per-AS bulkhead, HTTP connection pool, and global/per-tenant rate limits.
8. Use absolute deadlines, timeouts, and retry budgets that do not amplify load.
9. Handle waiter cancellation, interruption, partial failures, and client disconnects.
10. Distinguish single-flight active/inactive outcomes from AS 401/429/5xx/timeout errors.
11. Prevent stale `active=true` responses from resurrecting a revoked token after a tombstone/version update.
12. Check `exp`, audience/scope, and tenant/object authorization on every request.
13. Preserve DPoP proof or mTLS sender-binding validation per request.
14. Measure logical verification leaders, waiters, HTTP attempts, cache hits, queue wait, and p95/p99.
15. Build concurrency tests, load tests, chaos tests, and a runbook for stampede events.

Examples use **Java 17+, Spring Boot 3.x, and Spring Security 6.x Servlet** with `OpaqueTokenIntrospector`. API/framework versions must be checked against real applications. Do not treat illustrative code as a complete production implementation without testing races, AS profiles, timeouts, revocation, sender proofs, and tracing.

## 3. Parallel request model

```mermaid
sequenceDiagram
    autonumber
    participant A as Request A - GET profile
    participant B as Request B - GET invoices
    participant C as Request C - GET notifications
    participant RS as RS Token Verification
    participant AS as Authorization Server

    par Request A
        A->>RS: Verify T
    and Request B
        B->>RS: Verify T
    and Request C
        C->>RS: Verify T
    end
    RS->>RS: One in-flight verification for same safe key
    RS->>AS: POST /introspect token=T once
    AS-->>RS: HTTP 200 active=true, metadata
    par Serve A
        RS-->>A: Verified principal; check profile authorization
    and Serve B
        RS-->>B: Verified principal; check invoices authorization
    and Serve C
        RS-->>C: Verified principal; check notifications authorization
    end
```

**Single-flight** reduces the number of concurrent remote *logical verifications* for the same identity/context. It does not decide that all three business operations are allowed: `profile:read`, `invoices:read`, and `notifications:read` can differ even when using the same token.

### 3.1. Introspection result is not API result

The AS returning `active=true` only reflects token state according to the AS; each RS/route must still check resource audience, scope, tenant, object-level ACLs, and sender constraints if applicable.

### 3.2. One token having multiple requests is normal behavior

A Bearer OAuth access token can be used multiple times within its validity period. **Do not treat every repeated access token as a replay attack.** Replay detection belongs to specific profiles: DPoP `jti` proofs, refresh token rotation reuse, or dedicated policies; they do not mean every use of an access token must be unique.

### 3.3. A different problem: many unique tokens at the same time

If 100,000 requests carry **100,000 distinct opaque tokens**, per-token single-flight coalesces almost nothing. In that case you need rate limits, bounded AS concurrency, queue management, cache admission, token-spray detection, and AS capacity.

## 4. Three common load patterns

| Workload | Token distribution | Common bottleneck | Appropriate tools |
|---|---|---|---|
| Fan-out within a web page | 5–30 requests with same token in a burst | Duplicate introspection, per-token contention | Single-flight + short verified cache. |
| M2M Client making 1,000 API requests/s | One/few stable tokens repeated heavily | Shared cache hot key, lock contention | Verified cache, bounded single-flight, per-client admission. |
| Token spray or high-cardinality users | Many unique/unknown tokens | AS overload, in-flight map memory, negative-cache cardinality | AS bulkhead, rate limits, bounded admission, fail closed. |
| Cross-region multi-RS burst | Same token hitting multiple pods/regions | Per-pod duplicate introspection, cache invalidation lag | Local single-flight + verified distributed cache; coordinated revoke. |
| Critical admin route | Few requests but fresh-only | Remote AS p99 and availability | Dedicated AS budget/pool, no stale fallback. |
| Browser refresh storm | Expired access token across many requests | AS token endpoint refresh rotation race | Client single-flight refresh; distinct from RS introspection single-flight. |

### 4.1. Do not conflate two kinds of single-flight

**RS introspection single-flight:** coalesces **access token verification** calls to the AS.

**Client refresh single-flight:** coalesces **refresh token usage** at the OAuth Client to obtain a new access token, preventing refresh token rotation reuse.

They live at two different points in the system and have separate failure/caching policies.

### 4.2. Concurrent M2M is not inherently safer than user traffic

A service Client can generate high request volume with the same token, yet its permissions remain bounded by audience, scope, and tenant/resource policies. Do not bypass verification because a `client_id` is on a friendly allowlist.

## 5. How do concurrency, parallelism, and throughput differ?

- **Concurrency:** multiple requests in an active/waiting state at the same time.
- **Parallelism:** multiple tasks actually executing simultaneously across CPU/threads/IO.
- **Throughput:** number of requests completed per unit of time, typically RPS.
- **Latency:** time a request takes from a start point to completion.
- **Queueing:** requests waiting for a thread, semaphore, connection, or AS capacity.
- **Backpressure/load shedding:** restricting admission of new work when resources are bounded.

A Servlet server with 200 worker threads does not mean it has 200 connections to the AS or 200 AS verification slots. Many threads can **block together** at the connection pool, driving up p99 due to saturation rather than slow AS processing.

### 5.1. Fan-out increases tail latency of a user action

A page needs 12 API responses to render; completion time usually depends on the **slowest response**, not the average latency of the 12 APIs. When each request has a 1% chance of being slow, the probability of at least one slow request among 12 independent requests is:

\[
1-(1-0.01)^{12} \approx 11.36\%.
\]

This is an **approximation assuming independent events**; in practice, sharing the same AS/pool/caches introduces correlation, so the tail can degrade together during an AS outage.

### 5.2. Do not use parallelism to skip policy

Running scope/tenant checks in parallel with AS introspection can be unsafe if, prior to verification, the RS uses untrusted subject/tenant identifiers. Non-sensitive work can run in parallel, but **never query or return protected data for an unverified principal**.

## 6. From serial introspection to duplicate parallel calls

A basic request authn path:

```text
Bearer resolve -> cache lookup -> AS introspection
 -> validate token metadata -> create principal
 -> scope/tenant/object authorization -> handler
```

When N concurrent requests share the same token:

```text
Without single-flight:
  Request A -> cache MISS -> AS call #1
  Request B -> cache MISS -> AS call #2
  Request C -> cache MISS -> AS call #3
  ...
  Request N -> cache MISS -> AS call #N
```

If an AS call averages 40 ms and 100 parallel requests arrive before the first call finishes, the system can send 100 network calls for **one token state**. The cache may only be populated after the first call returns: every request that missed before then still calls the AS.

### 6.1. Thundering herd from cache stampede

A cache stampede occurs when a wave of requests simultaneously observes a missing/expired entry and recomputes the data together. For opaque tokens, that data is the **verified introspection result**. Having a cache without coordination can still stampede.

### 6.2. Does TTL jitter help?

Jitter spreads out expirations across keys/instances, which helps reduce **synchronized** expiry. However, jitter does not replace single-flight for a hot key whose TTL expires simultaneously across concurrent requests. **Never extend TTL past absolute token expiry/revocation budgets just to avoid stampedes.**

### 6.3. Bursts can come from malicious traffic

An attacker does not need valid tokens to send thousands of random Bearer strings. Per-token coalescing does not help when every string differs; admission controls are required at the gateway/RS/AS.

## 7. What is single-flight, and how does it differ from a cache?

**Single-flight** holds an **in-flight promise/future** per verification key until the operation finishes. Waiters observe the same verified outcome.

A **cache** stores a **completed, previously verified result** for a duration allowed by security policy.

| Property | Single-flight | Positive introspection cache |
|---|---|---|
| What is stored? | Future of an ongoing operation. | Snapshot of verified active state and metadata/context. |
| When does it exist? | Only while the operation is in-flight. | After the operation completes, within TTL. |
| Does it extend validity? | No. | Must not exceed the absolute deadline. |
| Same-token requests arriving after leader completes? | May start a new operation if there is no cache. | Use the snapshot if still eligible. |
| Error sharing? | Waiters receive the same failure. | Dependency errors must not be cached as token inactive. |
| Reduces AS calls? | Reduces duplicate concurrent calls. | Reduces repeated calls over time. |
| Security risk | Cross-context coalescing, cancellation, stale future. | Stale active beyond exp/revoke, wrong negative caching. |

### 7.1. Single-flight is not a global `synchronized`

A global `synchronized` lock across **all** tokens forces token A to wait for token B even though the two are independent. Coalesce by **safe key** and bound total remote work with bounded admission; do not serialize all tokens through one lock.

### 7.2. Failures should usually not stay in the in-flight map

If a failed future remains in the map, the token can stay "stuck in failure" long after the AS recovers. Remove the entry upon completion (using conditional removal to avoid deleting a replacement entry), alongside independent retry/backoff/rate limits.

## 8. Define units of measurement before optimizing

Example with 1,000 incoming protected requests:

```text
600 usable L1 cache hits
150 usable L2 cache hits
 50 bounded confirmed-inactive negative hits
 70 remote verification leaders
100 in-flight waiters joined leaders
 30 unavailable/rejected before new AS work
-------------------------------------------
1000 protected API requests
```

Suppose the 70 leaders make 82 outbound HTTP attempts due to 12 retries:

| Counter | Value | Question it answers |
|---|---|---|
| Incoming protected requests | 1,000 | User-facing throughput. |
| Remote logical verification leaders | 70 | Number of unique remote jobs created. |
| In-flight waiters | 100 | Number of requests coalesced (no separate AS call). |
| AS HTTP attempts | 82 | Actual AS traffic, including retries. |
| Cache eligible hits | 750 | Requests served by verified L1/L2 snapshots. |
| Negative cached inactive | 50 | Requests denied from confirmed inactive cache. |

**Do not divide 82 attempts by 70 leaders and call that "AS calls per API request".** State denominators explicitly. A waiter's latency metric includes wait time, whereas the AS attempt timer belongs to the leader.

### 8.1. Measure queueing before the HTTP pool

If waiting for a connection takes 300 ms and AS HTTP processing takes 20 ms, reporting only AS HTTP p95 of 20 ms misses the queue bottleneck. Measure logical authn latency **including queueing**.

### 8.2. Measure success, inactive, and timeouts

AS HTTP 200 `active=false` is a negative token state; AS HTTP 429/5xx/timeouts are not inactive. Failures still need latency observations, otherwise p99 dashboards look artificially good during an AS outage.

## 9. Little's Law and concurrency limits

For a stable system, on average:

\[
L = \lambda W
\]

Where `L` is the average number of concurrent operations, `λ` is throughput/s, and `W` is average latency in seconds. If the AS receives 400 introspections/s and each call averages 0.05 s, the average number of in-flight AS operations is approximately 20.

### 9.1. Do not use p99 instead of mean in Little's Law

`L=λ×p99` is not the standard Little's Law relationship; it requires the mean and steady-state conditions. p99 helps choose buffers/deadlines, not directly substitute for `W`.

### 9.2. Sizing needs headroom

An AS client pool of exactly 20 slots for an average load of 20 concurrent calls can overload during bursts, retries, or elongated tails. You need headroom, bounded queues, and backpressure. Growing the pool without bound can overload the AS.

### 9.3. Rate limits and concurrency limits complement each other

Rate limits cap requests/s; semaphores/bulkheads cap concurrent remote introspections. A request holding a slot for 5 s can cause saturation even at low RPS; both are needed.

## 10. Invariants that must not be sacrificed when coalescing requests

1. **Issuer trust:** Tokens are verified against a trusted AS; never take endpoints from untrusted tokens/headers.
2. **Audience:** A verified token must match the resource; never use Billing results for Documents.
3. **Token kind:** Only OAuth access tokens matching the contract; never use refresh tokens/ID tokens as RS Bearer tokens.
4. **Expiry:** Never accept when `now >= exp`; caches/futures do not extend `exp`.
5. **Revocation:** Known revoke tombstones/epochs beat stale active results.
6. **Scope:** Each route needs sufficient scopes; single-flight does not share authorization results.
7. **Tenant/object policy:** Every request still checks tenant membership, ownership, and ACLs.
8. **Sender binding:** DPoP proof/mTLS certificate belongs to the **current request**, and is not automatically verified by a shared active token future.
9. **Availability:** Timeouts/AS 401 caller/429/5xx/protocol failures must never turn into fake `active=true` or `active=false`.
10. **Privacy:** Never log raw Bearer tokens, AS Client secrets, or arbitrary user/tenant IDs in metrics/traces.
11. **Resource bounds:** Never let in-flight maps/queues/pools grow unboundedly from Client-supplied token strings.
12. **Isolation:** One request's cancellation, retry, or error must not silently corrupt another request's outcome.

An optimization is considered **passing** only when measured reductions in p95/p99/AS load are achieved **and** all invariants above remain proven by tests.

## 11. Designing the processing path from request to AS

```mermaid
flowchart TD
    R[Incoming protected HTTP request] --> B[Bearer token resolver]
    B --> M{Valid Bearer request syntax?}
    M -->|No| X[400 invalid_request or 401 challenge]
    M -->|Yes| K[Trusted key and verification context]
    K --> C{Usable positive/negative snapshot?}
    C -->|Active verified| V[Revalidate expiry, audience, revoke and context]
    C -->|Confirmed inactive| N[Reject 401 invalid_token]
    C -->|No| IF{In-flight same safe key?}
    IF -->|Yes| W[Join waiter with own deadline]
    IF -->|No| CAP{Leader capacity available?}
    CAP -->|No| F[Fail closed / safe availability response]
    CAP -->|Yes| L[Register leader future]
    L --> H[AS HTTP pool, retries within deadline]
    H --> AS{Trusted introspection result}
    AS -->|active true| AV[Validate token metadata]
    AS -->|active false| N
    AS -->|Transport/protocol failure| F
    AV --> P[Publish verified result to same-key waiters]
    W --> P
    P --> V
    V --> A[Authorize scope, tenant, object and sender proof]
    A --> D{Allowed for this HTTP request?}
    D -->|Yes| OK[Business operation]
    D -->|No| DENY[403 or safe 404]
```

The arrows express logical flow, not a built-in Spring Security API. If cached state is checked before the AS, an exact invalidation policy is required so stale positive caches are never preferred over authoritative inactive/revocation state.

### 11.1. Which layer holds caching and single-flight?

Typically placed inside/as a custom decorator around `OpaqueTokenIntrospector` or a verification service, so request headers/filters continue operating normally. **Never** share application/controller responses across HTTP requests with the same token, because object authorization and responses may differ.

### 11.2. When to use the cache?

A positive cache may only be used if the snapshot has been validated, is not past `exp`, is within immutable `cacheNotAfter`, has no known revocation, matches the trust context, and the route tier permits caching. Negative caching is only for AS-confirmed inactive tokens, with bounded TTL/admission.

### 11.3. When to single-flight?

When cache misses occur or policy requires fresh verification while multiple requests are eligible to share the **same verification call**. Critical routes with fresh-only requirements may be barred by policy from joining stale/cached verifications; keys/coalescing policy must reflect this.

## 12. Single-flight key: not just `token.hashCode()`

Do not use:

```java
// PHẢN VÍ DỤ: hashCode không phải crypto và dễ collision.
String key = Integer.toHexString(rawToken.hashCode());
```

Do not use:

```java
// PHẢN VÍ DỤ: raw token là bearer secret và có thể rò.
Map<String, CompletableFuture<?>> inFlightByRawToken;
```

A safe verification key can include:

```text
HMAC-SHA256(server_secret, raw_access_token)
+ trusted AS alias
+ RS introspection-caller/authentication profile
+ required resource audience / token type
+ verification policy version / fresh-only mode
+ optional trusted tenant authority context
```

### 12.1. The HMAC and context parts play different roles

**HMAC** hides the raw token from string keys in maps/metrics/caches. **Context fields** isolate operations that must not coalesce with one another. All context fields must come from trusted/verified routing configuration, never directly from a Client-sent `X-Issuer`.

### 12.2. Why is `token.hashCode()` insufficient?

Java `hashCode()` has a small space, collides easily, and offers no confidentiality. An attacker can intentionally craft collisions so requests with different tokens wait on or share one future. Use a cryptographic keyed digest and an unambiguous key structure.

### 12.3. Issuer and audience are security boundaries

Token T introspected from AS-A is not automatically valid at AS-B. Results for Billing are not implicitly valid for Documents. If the AS tailors introspection by RS caller or resource, the key must distinguish those contexts.

### 12.4. Does per-route `scope` need to be in the key?

If single-flight shares only a **route-independent AS token verification result**, each API's scope does not necessarily belong in the key, because each request still checks scopes after receiving the principal. **However**, if the AS introspection request or response is customized by resource/action, the coalescing key must reflect that input; never assume every AS returns the same metadata to every caller.

### 12.5. Tenant identity and user context

Do not put an arbitrary tenant ID from an untrusted header into the HMAC key and treat it as authorization. If the AS authorizes introspection by tenant, use a trusted tenant/issuer context and an explicit key namespace, while still checking membership/ACLs after verification.

## 13. Java example: deriving a protected verification key

```java
package example.security.opaque;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class TokenKeyFactory {
    private static final String ALGORITHM = "HmacSHA256";

    private final SecretKeySpec secretKey;
    private final String trustedNamespace;

    public TokenKeyFactory(
        byte[] secret,
        String trustedNamespace
    ) {
        if (secret == null || secret.length < 32) {
            throw new IllegalArgumentException(
                "A secret with >=256 bits is required"
            );
        }
        this.secretKey =
            new SecretKeySpec(secret.clone(), ALGORITHM);
        this.trustedNamespace = trustedNamespace;
    }

    public String fromToken(String rawToken) {
        try {
            // Mac không thread-safe: tạo instance mới mỗi lần.
            Mac mac = Mac.getInstance(ALGORITHM);
            mac.init(secretKey);

            byte[] digest = mac.doFinal(
                rawToken.getBytes(StandardCharsets.UTF_8)
            );
            return trustedNamespace + ":" +
                HexFormat.of().formatHex(digest);
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException(
                "Unable to derive protected token key", e
            );
        }
    }
}
```

**This is an illustrative key factory** for **one fixed trusted verification namespace**. If the app has multiple ASs/audiences, construct the namespace from allowlisted structured values without ambiguity, or hash/HMAC a length-prefixed encoding of the entire tuple. Load the secret from a protected secret manager and rotate it per policy; never log it.

### 13.1. Local vs distributed key

If single-flight lives strictly inside one JVM, a safely managed per-process secret may suffice; if an L2 distributed cache needs stable keys across nodes, a shared secret/rotation strategy is required. Do not allow differing keys after rollout to cause silent cache misuse or cross-tenant leakage.

### 13.2. Do not use the digest as a metric label

Even a keyed HMAC token digest is a stable per-token identifier with high cardinality. It should be used internally only under controlled access, never in public Prometheus/Grafana labels or external tracing.

### 13.3. Do not set the trust namespace from Client input

An `X-AS-URL: https://attacker` header must never choose the introspection endpoint or cache namespace. Opaque tokens must be sent only to a **configured trusted AS**, avoiding SSRF and Bearer exfiltration.

## 14. Two semaphores to distinguish: leader admission and HTTP attempts

Single-flight solves duplicate calls for the same key, but **does not bound** the number of distinct keys. You can use:

- **Leader admission semaphore:** bounds the number of distinct in-flight verification leaders in the JVM/partition; prevents maps/futures from growing unboundedly.
- **AS HTTP concurrency bulkhead:** bounds active outbound AS calls per trusted endpoint; can live in the HTTP client/pool wrapper.
- **Bounded queue/deadline:** limits how long a leader/waiter may wait.
- **Per-client/IP/admission rate limit:** prevents token spray from generating unbounded unique keys.
- **Resource-aware prioritization:** critical fresh-only paths have reserved budget under security-approved policy.

### 14.1. Do not configure `maxConnections` alone

An HTTP pool of 20 connections can leave 2,000 Servlet threads waiting on the pool, causing queue explosion. Admission/semaphores before the network layer shed overload early instead of blocking all threads.

### 14.2. More semaphores require lock ordering

If one thread holds semaphore A and waits for B while another holds B and waits for A, deadlock is possible. Design a fixed acquisition order with as few layers as possible, and always release in `finally`.

### 14.3. AS rate limits are still needed

Concurrency limits do not stop 10,000 requests/s if each request finishes quickly. A token-bucket rate limiter per trusted AS/Client profile may be required; timeouts and 429s must have bounded retries.

## 15. Java: per-JVM single-flight decorator for `OpaqueTokenIntrospector`

The following pattern solves one specific problem: **coalescing concurrent introspection operations sharing the same trusted key**, bounding the number of leaders, and waiting with a timeout. It does **not** handle distributed caching, revocation invalidation, full token validation, sender-binding, or HTTP client timeouts for you.

```java
package example.security.opaque;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.function.Function;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class SingleFlightOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final Function<String, String> protectedKey;
    private final ConcurrentHashMap<
        String,
        CompletableFuture<OAuth2AuthenticatedPrincipal>
    > inFlight = new ConcurrentHashMap<>();

    private final Semaphore leaderSlots;
    private final long waiterTimeoutMillis;

    public SingleFlightOpaqueTokenIntrospector(
        OpaqueTokenIntrospector delegate,
        Function<String, String> protectedKey,
        int maxLeaders,
        long waiterTimeoutMillis
    ) {
        if (maxLeaders <= 0 || waiterTimeoutMillis <= 0) {
            throw new IllegalArgumentException(
                "Limits must be positive"
            );
        }
        this.delegate = delegate;
        this.protectedKey = protectedKey;
        this.leaderSlots = new Semaphore(maxLeaders);
        this.waiterTimeoutMillis = waiterTimeoutMillis;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(
        String token
    ) {
        String key = protectedKey.apply(token);
        var existing = inFlight.get(key);

        if (existing != null) {
            return await(existing);
        }

        // Admission giới hạn số *leaders* (unique active keys).
        // Khi hết slot, kiểm tra lần nữa để join leader
        // vừa được đăng ký trước khi fail closed.
        if (!leaderSlots.tryAcquire()) {
            existing = inFlight.get(key);
            if (existing != null) {
                return await(existing);
            }
            throw new OAuth2IntrospectionException(
                "Verification capacity exhausted"
            );
        }

        var created =
            new CompletableFuture<OAuth2AuthenticatedPrincipal>();

        existing = inFlight.putIfAbsent(key, created);
        if (existing != null) {
            leaderSlots.release();
            return await(existing);
        }

        try {
            // Delegate phải có remote HTTP connect/read/deadline
            // và token validation phù hợp policy trước khi publish.
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);
            created.complete(principal);
            return principal;
        } catch (RuntimeException | Error e) {
            created.completeExceptionally(e);
            throw e;
        } finally {
            // Conditional removal: không xoá entry mới cùng key.
            inFlight.remove(key, created);
            leaderSlots.release();
        }
    }

    private OAuth2AuthenticatedPrincipal await(
        CompletableFuture<OAuth2AuthenticatedPrincipal> shared
    ) {
        try {
            return shared.get(
                waiterTimeoutMillis,
                TimeUnit.MILLISECONDS
            );
        } catch (TimeoutException e) {
            // Không cancel shared future: các waiters khác
            // vẫn cần outcome của leader.
            throw new OAuth2IntrospectionException(
                "Verification wait exceeded deadline", e
            );
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new OAuth2IntrospectionException(
                "Verification wait interrupted", e
            );
        } catch (ExecutionException e) {
            Throwable root = e.getCause();
            if (root instanceof RuntimeException exception) {
                throw exception;
            }
            if (root instanceof Error fatal) {
                throw fatal;
            }
            throw new OAuth2IntrospectionException(
                "Verification failed", root
            );
        }
    }
}
```

### 15.1. Why not call the remote AS inside `computeIfAbsent`?

`ConcurrentHashMap.computeIfAbsent` mapping functions have restrictions on blocking/recursive updates and may hold synchronization during computation. **Do not place long-running blocking HTTP requests inside the mapping function.** Putting a future very quickly with `putIfAbsent` and then calling the delegate **outside the atomic map operation** is easier to control.

### 15.2. Assumptions of the example

- `protectedKey` is derived from the token via HMAC and trusted verification context, not `String.hashCode()`.
- The delegate already implements strict validation (active/aud/issuer/kind/expiry/context), never returning a principal if policy is not satisfied.
- Callers configure checked HTTP timeouts/deadlines; `get(waiterTimeout)` does **not** bound the **leader's** execution time.
- A future in the map represents only unfinished work. Completed futures are removed; there is no positive cache in the snippet.
- Capacity rejection is **dependency overload/unavailable**, not confirmed `active=false`; external HTTP mapping requires separate handling.
- In this demo, `leaderSlots` bounds in-flight logical leaders, and does **not** automatically bound AS attempt concurrency if the delegate performs multiple retries/parallel AS requests internally.

### 15.3. In-flight keys may need version/revoke fencing

An AS response `active=true` that started before revocation but finishes after a tombstone can be stale; production requires checking authoritative revocation epoch/version and cache write fencing **before publishing a verified principal**. This pattern focuses only on basic single-flight and does not solve the revocation race yet.

### 15.4. Errors from the leader are shared, not converted to invalid token

If the delegate throws `BadOpaqueTokenException` for AS-confirmed inactive, waiters receive the same exception. If the delegate throws `OAuth2IntrospectionException` due to an AS timeout, waiters also receive that failure; do not convert all errors into revoked/`active=false`.

## 16. Detailed correctness analysis of `putIfAbsent`

Two threads A/B concurrently verify key K:

```text
A: inFlight.get(K) -> absent
B: inFlight.get(K) -> absent

A: acquire leader slot
B: acquire leader slot (tạm thời)

A: putIfAbsent(K, futureA) -> absent; A is leader
B: putIfAbsent(K, futureB) -> futureA; B releases slot

A: delegate.introspect(T) -> verified result
A: complete futureA -> wakes B
A: remove(K, futureA)
A: release leader slot

B: await(futureA) -> same verified result
```

### 16.1. Why does B temporarily acquire a slot?

B acquired before knowing A registered a future; after losing `putIfAbsent`, B releases immediately and becomes a waiter. Despite slight admission overhead, this pattern prevents the map from holding unbounded leaders.

### 16.2. When permits run out right as a key is created

If `leaderSlots.tryAcquire()` fails, the code checks `inFlight.get(key)` again. A race can occur where A is about to put the key but has not yet done so; B will fail closed quickly rather than waiting indefinitely. This is a **conservative availability trade-off**, not an authentication bypass.

### 16.3. Double completion?

Only the leader owns `created` and completes it. Waiters never complete or cancel the shared future. Conditional `remove(key, created)` ensures a replacement future from a race/retry is not removed.

### 16.4. Visibility/happens-before

`ConcurrentHashMap` and `CompletableFuture` provide concurrency primitives for safe publication provided the object is treated as immutable/read-only. **Do not mutate principal authorities/attributes after publication**; if an implementation uses mutable maps/lists, copy them into an immutable snapshot before sharing.

## 17. Cancellation and interruption: waiters do not own the leader

A Client closes a browser tab while waiting on the AS. If the waiter request calls:

```java
sharedFuture.cancel(true); // PHẢN VÍ DỤ
```

it can cause other requests using the same token to be cancelled because they share the future. Properly, the waiter stops **its own** wait and releases request resources, letting the shared operation continue if other waiters or the leader still need the result.

### 17.1. Waiter timeout

`CompletableFuture.get(timeout)` only bounds the **wait** duration. After timeout, the waiter is rejected per policy while the leader's future may still complete to serve other requests; it never extends access token TTL.

### 17.2. Leader timeout

The leader can block in a network call if connect/read/overall deadlines are not configured. Separate HTTP client timeouts and queue deadlines are required; single-flight does not stop a hung AS call by itself.

### 17.3. Servlet thread pool

With synchronous `OpaqueTokenIntrospector`, every waiter blocks a Servlet worker thread. With 1,000 waiters on the same token, AS calls drop, yet thread starvation can still occur. Bound waiters/admission and consider an async/reactive architecture with accurate instrumentation/timing.

### 17.4. Interrupted leader

An interrupted leader must complete the future exceptionally, release the semaphore, and remove the map entry in `finally`. Exception paths include checked/interruption exceptions from the underlying HTTP client; test them, not only the success path.

## 18. Coalesced results must be immutable and scoped

`OAuth2AuthenticatedPrincipal` holds attributes/authorities from introspection. When returning the same object reference to multiple waiters, prevent downstream code from mutating it:

```java
// PHẢN VÍ DỤ: request A sửa shared attributes,
// request B có thể thấy authority/tenant bị thay đổi.
principal.getAttributes().put(
    "tenant_id",
    clientSuppliedTenant
);
```

Not every implementation of `getAttributes()` is mutable; the code above might throw, but the key point is **do not design around mutating shared state**.

### 18.1. Clone/copy when needed

Use an immutable verified snapshot for shared state, and construct request-specific security context/authentication objects per the framework. Never place request-scoped audit fields or DPoP proofs into the shared principal.

### 18.2. Per-request policy must not be skipped

If A GETs profile, B POSTs payments, and C DELETEs account, the same active token does not automatically grant all permissions; after single-flight, each request still authorizes by method/resource/object.

### 18.3. Context mismatch must reject

Do not reuse the same future if the AS introspection request context differs: different RS caller permissions, different audience, different trusted AS, or different token type/tenant binding per contract.

## 19. Do not use a global synchronized lock for introspection

```java
// PHẢN VÍ DỤ: mọi token phải xếp hàng toàn cục.
public synchronized OAuth2AuthenticatedPrincipal introspect(
    String token
) {
    return delegate.introspect(token);
}
```

With 100 unique tokens and each AS call taking 40 ms, a global lock can create a 4-second queue before even considering pool/AS capacity. It reduces concurrency to 1, destroying throughput and p99.

### 19.1. Per-key coalescing vs bulkhead

Per-key future coalescing lets requests with the same token share work. A bulkhead prevents the whole system from issuing too many concurrent remote calls. The two tools solve **different** problems.

### 19.2. Per-key lock cleanup

If using separate map locks per token, lock objects require proper cleanup; never keep locks indefinitely keyed by Client-supplied raw tokens. In practice, future-based single-flight typically expresses results/exceptions to waiters more cleanly than manual lock maps.

## 20. Positive cache combined with single-flight

A practical pipeline typically looks like:

```text
request T
  -> validate Bearer syntax
  -> lookup verified cache snapshot
      -> usable active: validate current request policy
      -> confirmed inactive: deny
      -> absent/expired: join/start in-flight verification
  -> leader calls trusted AS
      -> active=true: validate strict context; maybe cache fixed-TTL snapshot
      -> active=false: deny; maybe cache short negative
      -> AS error: fail closed; do not negative-cache as inactive
  -> release waiters
  -> per-request authorization (scope/tenant/object/sender)
```

### 20.1. Cache admission only after validation

Do not cache `active=true` directly from HTTP status 200. An AS response `{"active":false}` is also HTTP 200. Strictly parse Boolean `active`, resource audience/type/issuer/exp contracts, and revocation policy before issuing a verified snapshot.

### 20.2. `exp` and cache deadline

A positive cache entry is usable when `now < cacheNotAfter` and `now < exp` (if trusted `exp` is required), with no known revocation. TTL must be clamped to the security-approved revocation freshness budget; if the AS does not provide `exp`, do not cache indefinitely.

### 20.3. Caching and "parallel" can create races

Leader A starts before revocation, and leader B may be created after A times out; if B receives inactive first while A's active returns later, the old active response must not overwrite the revocation tombstone. Fencing/epochs are required.

## 21. Revocation race in parallel requests: stale active must not resurrect

A race can happen even when the key and single-flight logic are correct:

```mermaid
sequenceDiagram
    autonumber
    participant R as RS
    participant AS as Authorization Server
    participant C as Cache with tombstone

    R->>AS: Introspect T (started at revocation epoch 11)
    Note over AS: In-flight read sees active=true
    AS->>AS: Commit revocation T at epoch 12
    AS-->>C: Trusted revoke/invalidation event epoch 12
    C->>C: Tombstone(T, 12)
    AS-->>R: Old response active=true, epoch 11
    R->>C: Try store active snapshot epoch 11
    C-->>R: Reject stale write (11 < 12)
    R-->>R: Deny according to fresh revoke state
```

If code only calls `cache.put(key, active)` and ignores versions/tombstones, a revoked token can be **resurrected**.

### 21.1. Distinguish issuance/AS epoch from cache version

Version/fencing token state must come from a trusted source or a monotonic epoch mechanism with a clear contract. Do not assume the AS always returns `revocation_epoch` under RFC 7662; this is **extension/architecture-specific**.

### 21.2. Compare-and-set, tombstones, and fencing

A cache write may only be permitted if the new version is not older than the authoritative revoked epoch. If the AS does not provide a sequence/version, another consistency approach is needed: epochs from a revocation log, fixed-TTL active snapshots within the SLO, invalidate + no stale admission, or fresh introspection. Instantaneous revocation cannot be guaranteed by single-flight alone.

### 21.3. Leader with many waiters

A stale leader active response must not complete many waiters as authenticated principals once the RS already knows about the revocation. Check validity/revocation state **before publishing** the result to the future, and recheck before per-request authorization if the race boundary requires it.

### 21.4. Measure SLO across all RS nodes

AS revoke HTTP 200 does not by itself prove all RS nodes deny simultaneously. Use a synthetic token, and measure `AS authoritative commit → last serving RS deny` along with polling resolution. Never use raw tokens in logs/metrics.

## 22. Expiration while multiple requests are waiting

A token expires at 12:00:00Z:

```text
11:59:59.950  A starts introspection
11:59:59.970  B joins A's future
12:00:00.010  AS responds active=true with exp=12:00:00Z
12:00:00.012  A/B receive completion
```

By the time A/B receive the result, `now >= exp`. If the RS only checked `exp` at start time and not at publish/authorization time, an expired token could be accepted.

### 22.1. Cache deadline is not the HTTP request deadline

`cacheNotAfter` governs verified snapshot eligibility; `requestDeadline` bounds request latency; `tokenExp` is the validity cutoff. Do not treat them as the same timestamp or reset `exp` when the AS responds slowly.

### 22.2. AS might not return `exp`

RFC 7662 does not require every introspection response to include `exp`. If the RS requires a bound for caching or high-assurance operations, an AS contract or trusted alternative is needed; do not invent "token expires in 60s" from request start and treat it as AS-authoritative.

### 22.3. Waiter returning a principal after `exp`

Test using a fake Clock to advance time to `now == exp` when the future completes. Expected: reject per policy (no authenticated access) even when the AS response previously contained `active=true`.

## 23. Classifying AS errors properly with concurrent waiters

Waiters need to know whether the operation **could not be verified** or **the AS confirmed inactive**. Separate:

| AS response/scenario | Leader outcome | What waiters receive | Cache policy |
|---|---|---|---|
| `HTTP 200 {"active":true}` + required metadata valid | Verified active | Scoped verified result | Positive cache if TTL/freshness permits. |
| `HTTP 200 {"active":false}` | Confirmed inactive | Authentication reject | Bounded negative cache per policy. |
| AS HTTP 401 RS caller secret | Caller-auth/config failure | Dependency failure, no principal | Do **not** negative-cache token. |
| AS HTTP 403 caller permission | Permission/config failure | Dependency failure | Do not negative-cache. |
| AS HTTP 429 | Rate-limited/unavailable | Dependency failure | Do not negative-cache active/inactive. |
| AS HTTP 500/502/503 | Transport/server unavailable | Dependency failure | Do not fabricate `active=false`. |
| Timeout/circuit OPEN | Unavailable | Deadline failure | Do not fabricate token state. |
| TLS mismatch/untrusted redirect | Trust/integrity failure | Fail closed, security alert | Do not fall back to untrusted AS. |
| `active` string/null/missing | Protocol error | Fail closed | Do not coerce Boolean. |
| Active but aud/type mismatch | Resource credential rejected | No authenticated principal | Reject, do not widen audience. |
| Active with insufficient route scope | Token verified, authz denied | Per-request 403 | Do not negative-cache token globally. |

### 23.1. HTTP response toward the OAuth Client

RFC 6750 defines `invalid_request`/400, `invalid_token`/401, and `insufficient_scope`/403 in their appropriate contexts. AS dependency unavailability has no dedicated standard Bearer error code; APIs may use a safe 503 via custom mapping, though Spring Security default exception handling requires integration tests. Do not turn every unavailability into a public `invalid_token` just to make it "easy for the Client".

### 23.2. One leader failure can fan out to many requests

Single-flight reduces remote AS calls, yet a single AS outage can cause 100 waiters to fail together. Metrics should record **one remote failure** and **100 failed protected requests**, across two separate populations; do not report "the AS failed 100 times".

### 23.3. Inactive results do not need retries

If a trusted AS has already returned `active=false`, retrying immediately with the same token usually just adds load and can create a token oracle. Do not use AS `active=false` to trigger an automatic retry to another AS.

## 24. Retry amplification and deadline budgets

If an incoming request can retry introspection 3 times and 100 parallel requests with the same token each call the AS separately, the worst case can reach **300 HTTP attempts**. Single-flight can bring that down to 3 attempts for the same key, but with 100 unique keys it is still 300 attempts. Hence a **global/per-AS retry budget** is required.

```text
Request authentication deadline:   250 ms
Queue wait already used:            40 ms
Attempt 1 timeout:                 100 ms
Remaining budget:                  110 ms
Retry backoff:                      20 ms
Attempt 2 allowed max:             90 ms
=> Stop at deadline if not verified; fail closed.
```

### 24.1. Which error types should be retried?

- Transient network/AS 502/503/429 errors may be retried within bounds per idempotent semantics, `Retry-After`, and policy.
- AS-confirmed `active=false` is **not** retried to look for active.
- Wrong AS HTTP 401 caller credentials require config/secret rotation, not retry spam.
- TLS trust failures require a security/config fix, not disabling cert validation.
- Protocol errors with malformed JSON require alerts/deploy fixes, not treating the token as revoked.

### 24.2. Exponential backoff and jitter

Jitter prevents multiple leaders from retrying in lockstep. Backoff must fit inside the overall deadline; do not keep Servlet threads sleeping too long. If the AS sends a `Retry-After` exceeding the deadline, the request may fail closed instead of waiting.

### 24.3. Positive cache fallback

During an AS outage, only use a previously verified snapshot still permitted by **absolute TTL/exp/revoke/route policy**; never synthesize a new active state from failure, and never extend TTL. High-risk routes may forbid fallback.

### 24.4. Requests already cancelled by the Client

Do not keep running N retries by default when no waiters remain and the leader no longer needs the result; cancellation policy must ensure cleanup without causing shared future leaks or AS call cascades.

## 25. Bounded admission: prefer fail-closed over unbounded queues

A multi-layered setup:

```text
Incoming API request
  -> Gateway rate limit / WAF
  -> Bearer resolver / header size guard
  -> L1 and L2 verified cache
  -> per-key in-flight lookup
  -> bounded leader admission (no unbounded map)
  -> bounded AS concurrency + connection pool
  -> bounded deadline/retry budget
  -> verified outcome or fail-closed failure
```

### 25.1. What can admission failure return?

When the RS runs out of verification capacity, the request does not yet have a verified credential. Do not return authenticated 200 or fabricate `active=false`. With application-specific error translation, a safe 503/429 can be returned per profile/admission policy; do not assume Spring automatically picks that code just by throwing an exception.

### 25.2. Per-AS bulkhead

If the system trusts multiple ASs/issuers, a slow AS-B must not consume all slots for AS-A. Use bounded per-trusted-AS resources and trusted tenant/issuer routing; never let Clients specify arbitrary AS endpoints.

### 25.3. Queue length and timeouts

A 10,000-slot queue can block thousands of Servlet threads for too long, causing tail latency and memory pressure. Queues must be bounded and have a **time budget**, rejecting early when completion is unlikely.

### 25.4. Fairness across Clients/tenants

One hot Client must not starve verification for all other Clients. You can use per-client quotas/weighted fair scheduling keyed by **trusted authenticated/contextual identity**; never rely solely on spoofable headers before authentication. IP-based admission at the gateway is an anti-spray guardrail, not a replacement for OAuth policy.

## 26. Connection pool: thread count does not equal AS connections

Suppose:

```text
Servlet worker threads:            200
AS HTTP max connections:            20
Max concurrent remote leaders:     100
Average AS attempt duration:        50 ms
```

There can be 80 leaders waiting on the connection pool even with only 20 active AS calls. Increasing max leaders from 100 to 200 does not necessarily improve throughput: it may simply increase queueing and request timeouts.

### 26.1. Measure pool wait separately

Micrometer/HTTP client instrumentation should distinguish:
- `as_http_attempt_duration`.
- `as_pool_wait_duration`.
- `as_leaders_inflight`.
- `as_pool_pending` and `pool_in_use`.
- `verification_waiters`.
- `authn_end_to_end_duration`.

An AS server handler p95 of 15 ms can accompany an RS authn p99 of 500 ms due to pool wait; do not misattribute blame.

### 26.2. Do not instantiate an HTTP client per request

HTTP connection pooling, keep-alive, TLS session reuse, and bounded timeouts require a lifecycle-managed client. Creating a new client/TLS handshake on every introspection incurs severe performance/capacity costs.

### 26.3. HTTP/2 multiplexing does not remove all limits

One HTTP/2 connection can multiplex streams, yet still has max concurrent streams, per-server rate limits, flow control, and AS capacity. Never treat "HTTP/2" as a replacement for bulkheads/backpressure.

## 27. Spring Security Resource Server: integrate at the right layer

Base configuration (Spring Boot 3.x):

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH2_INTROSPECTION_URI}
          client-id: ${OAUTH2_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH2_INTROSPECTION_CLIENT_SECRET}
```

A Servlet `SecurityFilterChain`:

```java
@Configuration
public class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(
        HttpSecurity http
    ) throws Exception {
        http
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(s -> s
                .sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS
                )
            )
            .authorizeHttpRequests(a -> a
                .requestMatchers(
                    HttpMethod.GET, "/api/documents/**"
                ).hasAuthority("SCOPE_documents:read")
                .requestMatchers(
                    HttpMethod.POST, "/api/documents"
                ).hasAuthority("SCOPE_documents:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            );
        return http.build();
    }
}
```

**Note:** Imports are omitted from the snippet; production Java requires appropriate imports and route/method tests. Disabling CSRF is only suitable for stateless APIs using Bearer headers, not automatically for browser cookie auth/BFFs.

### 27.1. Do not replace the Bearer filter with permissive custom middleware

`BearerTokenAuthenticationFilter` and `OpaqueTokenAuthenticationProvider` own the authentication path. Optimize by decorating `OpaqueTokenIntrospector`/the verification service to preserve filter/entry point semantics, rather than parsing headers manually and setting `permitAll`.

### 27.2. Do not omit an Audience validator

Many AS introspection responses carry `aud`/`scope`/`exp` metadata depending on the AS contract. Spring's opaque resource server auto-configuration does not automatically enforce all custom audience/tenant constraints. Write a validation decorator and test the actual bean.

### 27.3. Client credentials and the AS HTTP client

Configure the RS introspection Client secret through a secret manager; never log keys/tokens. HTTP client pool/timeout/retry configuration depends on your Spring Security version and builder/`RestOperations` support; verify the exact API.

## 28. Bean wiring: order of validation and single-flight

An illustrative Spring bean:

```java
@Configuration
class OpaqueVerificationConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret,
        TokenKeyFactory tokenKeyFactory
    ) {
        // Constructor/example valid for Spring Security versions
        // that expose NimbusOpaqueTokenIntrospector(String,String,String).
        OpaqueTokenIntrospector remote =
            new NimbusOpaqueTokenIntrospector(
                uri, clientId, clientSecret
            );

        OpaqueTokenIntrospector validated =
            raw -> validateForThisResource(
                remote.introspect(raw)
            );

        return new SingleFlightOpaqueTokenIntrospector(
            validated,
            tokenKeyFactory::fromToken,
            64,
            250
        );
    }

    private static OAuth2AuthenticatedPrincipal
        validateForThisResource(
            OAuth2AuthenticatedPrincipal p
        ) {
        // Actual implementation must enforce trusted issuer,
        // token kind, exact audience, exp/revoke version, etc.
        return p;
    }
}
```

**Lesson on decorator order:** The remote AS call, strict metadata validation, and resource-context checks must complete before the future is published to waiters. `validateForThisResource` here is a **placeholder**, not a production security validator. If the real application has multi-resource verification contexts, a full key and per-request checks are required.

### 28.1. Custom beans and Boot auto-config

When an application declares its own `OpaqueTokenIntrospector`, Boot auto-configuration may back off; ensure the bean wiring injects the intended dependency into `SecurityFilterChain`. Test with raw Bearer headers hitting the real bean, not only `with(opaqueToken())`.

### 28.2. Cryptographic key configuration

`TokenKeyFactory` uses a server secret ≥256 bits, safely protected and injected. Never generate a new random secret per HTTP request. Rotating the secret across rollouts may drop shared cache hits; this does not affect token validity as long as verification checks the AS, though a migration policy is needed.

### 28.3. Which layer handles caching?

If adding a cache, it can wrap outside single-flight so cache-hitting requests never enter the in-flight map; inside the leader, validation must still run before publishing. Ordering also depends on revocation and policy so stale cache entries are never served when a revoke tombstone is already known.

### 28.4. Spring API version note

Some `NimbusOpaqueTokenIntrospector` constructors or HTTP client extension points may be deprecated or changed; consult the exact Spring Security reference/Javadocs for your version when implementing. **No Gradle/build was run in STEP 4**, so snippets are illustrative.

## 29. Client-side fan-out: the same access token does not require requesting a new token

A Browser SPA using access token T can execute:

```javascript
const [profile, invoices, notifications] = await Promise.all([
  fetch("/api/profile", {
    headers: { Authorization: "Bearer " + token }
  }),
  fetch("/api/invoices", {
    headers: { Authorization: "Bearer " + token }
  }),
  fetch("/api/notifications", {
    headers: { Authorization: "Bearer " + token }
  })
]);
```

**This example lacks error handling**; real applications must check status codes, JSON parsing, cancellation, refresh/retry policies, and never embed tokens in URLs/logs. Using one token across multiple requests is normal when AS/RS policy allows.

### 29.1. When T expires: refresh storm

If all three requests receive `401 invalid_token`, the Client must not call the token endpoint 3 times in parallel with the same rotated refresh token. Client-side single-flight refresh per session/grant with a bounded single retry prevents refresh token reuse detection. That is a **different** problem from single-flight introspection in the RS.

### 29.2. Do not auto-retry POST without idempotency

The first request may have already written data while the response was lost. Retrying after refresh requires idempotency/transaction design, and never uses `Idempotency-Key` as authentication proof.

### 29.3. Batching requests instead of fan-out?

A backend-for-frontend can reduce HTTP requests from the Browser via aggregation, yet the backend must still verify scope/audience/object authorization for all returned data. A batch endpoint using token T does not automatically authorize every subresource.

## 30. How do blocking Servlet, async, and reactive differ?

### 30.1. Spring MVC + blocking introspector

`OpaqueTokenIntrospector.introspect(String)` is a synchronous contract. A leader blocks on the AS call; waiters calling `future.get` also block request threads. Single-flight reduces **remote AS calls**, not necessarily the number of occupied threads.

### 30.2. Servlet async request processing

Servlet async primitives and a nonblocking HTTP client can reduce thread occupancy while waiting, but require proper integration of Spring Security context, cancellation, deadlines, error translation, and after-completion hooks. Do not slap `@Async` on and assume everything becomes nonblocking.

### 30.3. Spring WebFlux/`ReactiveOpaqueTokenIntrospector`

Reactive Resource Servers follow a different model and can use `Mono.cache`/in-flight sharing per policy. **Do not copy** Servlet blocking `CompletableFuture.get` into a Reactor event loop; you must account for cancellation, replay of cached signals, bounded lifetimes, context propagation, and memory bounds.

### 30.4. Virtual threads

Java virtual threads can lower the cost of thread blocking for some operations, yet they do not increase AS capacity or connection pool limits indefinitely. A workload of 100,000 unique tokens can still overload the AS; bulkheads and rate limits remain necessary.

### 30.5. Do not conflate timeout semantics

HTTP client connect/read timeout, waiter timeout, leader overall deadline, and upstream Client timeout are distinct points. They must coordinate so no orphan requests remain and security-relevant freshness budgets are never exceeded.

## 31. Multiple RS instances: local single-flight does not automatically become distributed single-flight

With 20 RS pods, if token T is requested concurrently on each pod:

```text
pod-1: single-flight leader for T -> 1 AS call
pod-2: single-flight leader for T -> 1 AS call
...
pod-20: single-flight leader for T -> 1 AS call

Total AS calls for T ≈20, not 1.
```

Local single-flight coalesces only **within a JVM/pod**. To reduce cross-pod duplicate work, you can add an L2 verified introspection cache, whereas distributed locking to enforce strictly one call cluster-wide brings its own cost/failure modes.

### 31.1. Distributed cache + local single-flight

A common pragmatic pattern:

```text
L1 memory verified cache
 -> L2 Redis verified cache
 -> per-JVM in-flight map
 -> bounded AS introspection
```

If all pods miss L2 simultaneously, duplicate AS calls still occur, bounded per pod. This trade-off can be preferable to complex distributed locks with stale-owner/fencing issues.

### 31.2. If using a distributed lock

It requires lease expiry, owner fencing, deadlines, error handling when the lock holder dies, and handling stale AS responses. A bare Redis `SET NX PX` does not guarantee revoke-atomic updates; never treat lock ownership expiring at TTL as proof the token is still active.

### 31.3. Cross-region caching

Each region has different RTT, AS replica consistency, and revocation lag. An active snapshot issued in region A is not implicitly usable in B if issuer/audience/tenant context is incompatible or the revocation budget has expired.

### 31.4. Disaster recovery

When L2 Redis or the primary AS is unavailable, fail closed if no eligible verified snapshot exists; never create a new distributed lock on an untrusted store or disable audience validation to boost throughput.

## 32. DPoP/mTLS: token state is shared, sender proof is not

For sender-constrained access tokens, `active=true` from introspection only reports token state, and **does not prove the sender of the current HTTP request possesses the key/certificate**.

### 32.1. DPoP (RFC 9449)

A DPoP request carries its own proof JWT with `htm`, `htu`, `iat`, `jti`, `ath`, and key binding. `jti` proof replay protection must be checked per request/profile.

You **may** share token introspection state for T within an allowed context; you must **not** share a Boolean `dpop_proof_valid=true` between requests A and B that have different `jti`, method, or URL.

### 32.2. mTLS certificate-bound tokens (RFC 8705)

The RS must verify the verified client certificate binding on the current request. An AS-active token with a mismatched certificate must be rejected. Never trust `X-Client-Cert` supplied by an Internet Client; the gateway must strip/attest certificate context.

### 32.3. Performance trade-off

DPoP proof verification has CPU and replay-store overhead; any sender-proof caching must preserve per-proof semantics and nonce/`jti` validity, rather than coalescing like token-state introspection. Never drop sender proofs to lower p99.

### 32.4. Mixed Bearer and sender-bound clients

Enforce strictly by profile; never downgrade a DPoP-bound token to ordinary Bearer when the proof/header is missing. Write tests for scheme mismatches as well as scope/audience.

## 33. Cross-tenant and multi-AS isolation in parallel requests

Suppose a token is issued by AS-A with `tenant_id=alpha`, audience Documents, and scope `documents:read`. Multiple requests with the same token hit:

```http
GET /api/tenants/alpha/documents/1
Authorization: Bearer opq_SYNTHETIC_T
```

```http
GET /api/tenants/beta/documents/2
Authorization: Bearer opq_SYNTHETIC_T
```

Both may **join the same verified token introspection** if the AS response is not route-specific. However, the Beta request must still be denied by tenant/ACL checks. Never take an active token state and conclude `tenantAllowed=true` for every resource.

### 33.1. Separate verification cache from authorization cache

A verification result says "T is active and has trusted metadata". An authorization decision says "request A is currently allowed to read object X". If caching authorization, the key needs subject/tenant/action/object/permission version and appropriate freshness; it is typically more sensitive than caching token state.

### 33.2. Multi-AS routing

Do not introspect T in parallel across multiple arbitrary ASs and pick whichever returns `active=true` first. That can leak raw tokens and RS Client credentials, and expose attackers to token confusion. Routing must rely on trusted configuration/issuance context.

### 33.3. Issuer-specific capacity

One tenant group's AS can become overloaded; bound per-AS pools/semaphores so other ASs are unaffected. Tag metrics only with allowlisted AS aliases, never raw issuer URIs from Clients.

### 33.4. Membership changes

If a user is removed from Beta while the token is active, per-request membership checks/epochs must update per policy; single-flight token verification must never cache an old authorization decision indefinitely.

## 34. Priority, fairness, and starvation

Not all requests are equal:

- User-facing reads may use a verified short cache.
- Standard writes require scope and object policies.
- Admin role mutations may be fresh-only.
- Public system health endpoints do not need Bearer introspection.
- Token spray must be throttled before consuming all AS slots.

### 34.1. Do not prioritize by untrusted headers

Before a token is verified, `X-Client-Priority: admin` or `X-Tenant: vip` from the Internet is not evidence. Prioritization can follow protected route tiers combined with gateway policy/trusted identity after verification.

### 34.2. Bounded queues protect critical work

If remote leader slots fill up with low-priority tasks, critical requests may need reserved capacity or an isolated pool. Keep the fresh-only security policy intact; never turn critical routes into cached-anything.

### 34.3. Starvation from hot tokens

An ultra-hot token can spawn 10,000 waiters; even with one leader, waiting threads and HTTP responses carry major cost. Cap waiters, in-flight requests, and upstream rates per route/client.

### 34.4. Cancellation fairness

When a waiter times out, release resources immediately; do not keep a pending entry in registries/metrics indefinitely. Yet do not abort the shared leader while other waiters still need it.

## 35. Performance metrics: distinguish populations

| Proposed meter | Population | Bounded labels |
|---|---|---|
| `oauth.opaque.authn.duration` | Each protected HTTP request authn outcome | `path`, `result`, `route_tier`. |
| `oauth.opaque.verification.leaders` | One unique verification leader accepted | `as_alias`, `result`. |
| `oauth.opaque.verification.waiters` | Request joining an in-flight future | `as_alias`, `outcome`. |
| `oauth.opaque.verification.wait.duration` | Waiter time waiting on future | `result`. |
| `oauth.opaque.as.http.attempts` | Each outbound HTTP introspection attempt | `as_alias`, `status_class`. |
| `oauth.opaque.as.attempt.duration` | One AS HTTP attempt | `as_alias`, `outcome`. |
| `oauth.opaque.as.pool.wait.duration` | One pool acquire operation | `as_alias`, `result`. |
| `oauth.opaque.inflight.leaders` | Current number of leaders | `as_alias`. |
| `oauth.opaque.inflight.waiters` | Current number of waiters | `as_alias`. |
| `oauth.opaque.cache.lookup.duration` | Each L1/L2 lookup | `layer`, `result`. |
| `oauth.opaque.admission.rejections` | Requests without verification capacity | `stage`, `route_tier`. |

**This is an application-defined schema**, not built-in default Spring Security metrics. Counters/timers must record both successful and failed outcomes, never hiding AS timeouts.

### 35.1. Logical leaders vs attempts

One leader may perform 2 retries → 3 AS attempts. A waiter creates 0 attempts. `attempts / leaders` reflects retry amplification, whereas `attempts / incoming API requests` reflects AS load intensity after caching/coalescing.

### 35.2. Route p99 and caching-path p99

If 99.5% of requests hit cache, overall p99 can mask the remote tail since misses are <1%. Display `path=remote` p95/p99 separately, alongside volume and miss share.

### 35.3. Do not average pod p99

Aggregate classic Prometheus histogram buckets before calling `histogram_quantile`. Percentiles cannot be computed accurately by averaging per-pod p99 values.

### 35.4. Privacy labels

Never metric-tag raw Bearer tokens, HMAC token fingerprints, subjects, emails, arbitrary tenant IDs, or request URIs containing resource IDs; use bounded `route_tier`, `as_alias`, `path`, and `result` enums.

## 36. Prometheus/Micrometer: metric and PromQL examples

Spring Boot with Micrometer `Timer` can export a Prometheus duration histogram (once buckets are enabled):

```text
oauth_opaque_authn_duration_seconds_bucket{le="0.01",path="remote"} 128
oauth_opaque_authn_duration_seconds_bucket{le="0.05",path="remote"} 300
oauth_opaque_authn_duration_seconds_bucket{le="+Inf",path="remote"} 350
oauth_opaque_authn_duration_seconds_count{path="remote"} 350
oauth_opaque_authn_duration_seconds_sum{path="remote"} 11.4
```

These are **illustrative values**; actual names/tags depend on meter names and exporter configuration. To compute p99 by path:

```promql
histogram_quantile(
  0.99,
  sum by (le, path) (
    rate(oauth_opaque_authn_duration_seconds_bucket[5m])
  )
)
```

Remote leader RPS:

```promql
sum(rate(oauth_opaque_verification_leaders_total[5m]))
```

AS attempts per remote leader:

```promql
sum(rate(oauth_opaque_as_http_attempts_total[5m]))
/
clamp_min(
  sum(rate(oauth_opaque_verification_leaders_total[5m])),
  1e-9
)
```

Waiters per leader:

```promql
sum(rate(oauth_opaque_verification_waiters_total[5m]))
/
clamp_min(
  sum(rate(oauth_opaque_verification_leaders_total[5m])),
  1e-9
)
```

### 36.1. `rate` before `sum`

Prometheus counters reset per pod; `sum(rate(...))` preserves counter-reset semantics better than `rate(sum(...))`. Classic `histogram_quantile` requires preserving the `le` label.

### 36.2. 50ms bucket and SLO

If the SLO is 99% authn ≤50 ms, you must have an `le="0.05"` bucket and compute the good fraction as bucket divided by count. Interpolating a p99 histogram is only an approximation, not a substitute for the exact threshold ratio.

### 36.3. No traffic/no data

Do not treat `0 attempts` or an absent `_bucket` as a healthy system. Set up scrape-health, no-data alerts, and a traffic minimum gate, especially since leader/waiter metrics being 0 at times is normal.

## 37. Load testing parallel requests: fix the workload, not just RPS

A benchmark should specify:

| Factor | Question to answer |
|---|---|
| Access token cardinality | How many unique tokens per 1,000 requests? |
| Reuse distribution | Does one hot token account for 80% of traffic? |
| Arrival pattern | Open-loop rate, bursts, or closed-loop virtual users? |
| Concurrent fan-out | How many requests does each user action generate? |
| Token states | What are the active/inactive/expired/revoked ratios? |
| AS behavior | p50/p99, 429/5xx/timeouts, caller auth failures? |
| Cache state | Cold/warm, positive/negative hit rates, TTL? |
| Route tiers | Standard read, write, critical fresh-only? |
| Pool/bulkhead | Max leaders, HTTP connections/streams, queue deadlines? |
| Clusters | One JVM, multiple pods, multi-region? |
| Error handling | Fail closed, retry budget, no fabricated inactive? |
| Security | Are exp/revoke/audience/scope/sender constraints enforced? |

### 37.1. Do not benchmark with only one hot token

Single-flight can show ~1 AS call when 10,000 requests share one token, yet real systems have thousands of unique tokens. Benchmark uniform-unique, skewed/Zipf-like, and mixed token distributions.

### 37.2. Do not drop failed requests from latency statistics

A 500 ms AS timeout must be recorded in the logical duration outcome; measuring only completed successes can artificially lower p99 when the system is overloaded.

### 37.3. Coordinated omission

Closed-loop load generators that send the next request only after the previous one completes lower the actual arrival rate when the server slows down, hiding queueing tails. For independent workload arrivals, use open-loop scheduled arrivals and measure generator lag/rejections.

### 37.4. Before/after benchmarks must maintain equivalent security

A configuration that is faster because it bypasses audience/expiry/revocation checks is not a valid optimization. Include synthetic revoke/wrong-audience probes in the same performance test suite.

## 38. A simple quantitative model for single-flight

Suppose within a 40 ms window there are `N` requests for the same token T, all cache misses, and no request leaves before the leader completes:

- Without single-flight: up to roughly `N` remote introspection logical calls.
- With per-JVM single-flight: ideally 1 remote logical call + `N−1` waiters.
- With `K` independent RS pods and no shared in-flight state: ideally up to `K` remote calls for the same T when every pod sees concurrent requests.
- If each leader makes `R` retries, outbound AS attempts can reach `K×(R+1)`.

This model gives **ideal upper/lower bounds**, not guaranteed actual numbers, due to timing, caching, AS errors, waiting deadlines, load distribution, and requests falling outside the window.

### 38.1. Remote cost reduction

If `N=100` on one pod, a 100:1 coalescing ratio is great for the AS. Still, the RS must authenticate/authorize **100 HTTP requests**, each carrying memory/CPU/thread/network overhead.

### 38.2. Do not equate "leader=1" with "waiter latency=0"

Waiters still wait for the leader ~40 ms; single-flight reduces AS load and can indirectly reduce tail latency by avoiding overload, but does not necessarily make the first cache-miss request faster.

### 38.3. Capacity consequences

Collapsing 100 AS calls into 1 can reduce AS saturation and cluster-wide p99. However, if all tokens are unique, leader caps/circuit breakers govern throughput; single-flight is not magic scaling.

## 39. Evaluating optimizations along two axes

| Change | Performance that may improve | Risks to check |
|---|---|---|
| Add per-JVM single-flight | Reduces duplicate concurrent AS calls | Future leaks, cancellation, cross-context keys. |
| Add L1 short cache | Reduces latency/calls for hot tokens | Stale exp/revoke snapshots. |
| Add L2 distributed cache | Shares verified snapshots cross-pod | Consistency, HMAC keys, tenancy isolation, Redis outages. |
| Increase HTTP pool size | Reduces pool wait if AS has capacity | AS overload, socket/memory exhaustion. |
| Increase max leaders | Increases unique token verification concurrency | Queue/AS saturation. |
| Reduce timeout | Reduces fail-closed duration | Higher unavailable rate, worse UX. |
| Increase retry count | Increases success under transient errors | Retry amplification, tail latency, AS overload. |
| Increase cache TTL | Reduces p99 and AS work | Revocation freshness SLO violation. |
| Add rate limiter | Stops token spray | Legitimate requests shed, fairness. |
| Switch blocking to reactive | Reduces occupied request threads | Cancellation/lifetime bugs, does not increase AS capacity. |

### 39.1. Pareto frontier

Evaluate configurations across `authn p99`, `AS HTTP attempts/request`, unavailable rate, memory/threads, and **revocation effective delay**. Compare only configurations that **satisfy security constraints**, then choose the performance trade-off.

### 39.2. Critical fresh-only routes

Critical admin p99 may be higher than standard reads due to fresh AS checks. Never permit cached stale evidence just to make dashboards look pretty.

## 40. Deterministic concurrency testing: barriers, fake AS, and fake clock

Instead of `Thread.sleep` and hoping two threads overlap:

```text
1. Create CountDownLatch leaderEntered(1).
2. Create CountDownLatch releaseLeader(1).
3. Fake AS/delegate:
       leaderEntered.countDown()
       releaseLeader.await()
       return verified principal
4. Submit request A; wait until leaderEntered.
5. Submit requests B..Z with exactly same safe key.
6. Verify AS delegate still has only one active call.
7. releaseLeader.countDown()
8. Verify all requests complete with their own authz outcomes.
9. Verify inFlight map removes key and semaphore released.
```

### 40.1. Unit tests for the single-flight class

You can use `ExecutorService`/`CountDownLatch` with a fake introspector; assert one leader call, no deadlock, no leaked futures, and that waiters receive the same verified result/error. Never use production bearer tokens.

### 40.2. MockMvc raw-header integration test

Send `Authorization: Bearer synthetic-token` through the full `SecurityFilterChain` with a mocked `OpaqueTokenIntrospector`; if you want to test the actual single-flight decorator, **do not mock the decorator itself**. Use a fake underlying AS client/delegate and verify same-key fan-out. `with(opaqueToken())` injects a principal and can bypass introspection; it suits authz tests, not proving coalescing.

### 40.3. Multi-pod end-to-end test

A single-JVM test does not prove Redis L2, cross-pod invalidation, or per-region AS capacity. Use synthetic tokens and traffic load through ingress across multiple RS pods; verify AS attempts, critical fresh-only semantics, and revocation SLO.

### 40.4. Testing timeouts and interruptions

Block the fake leader, let a waiter time out, assert the shared future still remains for another waiter, and verify the fail-closed request creates no principal. Release the leader and verify map cleanup.

## 41. Parallel request test matrix: 100 scenarios

This matrix is a suggested set of test requirements, not an automated script. Each case should define the **trusted verification context**, leader/waiter counts, AS HTTP attempt count, public response, security outcome, cache state, and side effects. Split across test layers: unit concurrency, Spring raw-Bearer integration, fake AS/Redis, load/chaos, and multi-region E2E.

| # | Group | Scenario | Invariant/expectation |
|---|---|---|---|
| 1 | Single-flight | 20 requests with same T, same trusted context, cache miss. | One leader, 19 waiters when truly overlapping. |
| 2 | Single-flight | 20 requests using 20 distinct tokens. | No mixing of results across keys. |
| 3 | Single-flight | Two threads concurrently call `putIfAbsent`. | One winner; loser releases slot. |
| 4 | Single-flight | Leader completes before waiter looks up future. | Future cleaned up; next request may use cache/new call. |
| 5 | Single-flight | Leader throws `BadOpaqueTokenException`. | Waiters receive inactive rejection, no permit leak. |
| 6 | Single-flight | Leader AS timeout. | Waiters fail closed, no false inactive. |
| 7 | Single-flight | Leader throws `RuntimeException`. | Future completes exceptionally, map/permit cleaned up. |
| 8 | Single-flight | Leader throws `Error`/fatal exception. | Cleanup runs, no future left pending indefinitely. |
| 9 | Single-flight | Waiter times out before leader completes. | Waiter fails, does not cancel shared future. |
| 10 | Single-flight | Waiter hits `InterruptedException`. | Restore interrupt flag, fail closed. |
| 11 | Single-flight | One waiter calls `cancel(true)` on shared future. | Test catches flawed design; must not cancel shared leader. |
| 12 | Single-flight | Future completes, entry remains in map. | Test catches memory leak/stale outcome. |
| 13 | Single-flight | Conditional remove with different future identity. | Does not remove newer future under the same key. |
| 14 | Single-flight | Leader capacity exhausted. | Bounded rejection, no principal created. |
| 15 | Single-flight | Key already has a future when capacity is exhausted. | Can still join existing key per policy. |
| 16 | Single-flight | Capacity check fails right as new future appears in race. | Safe conservative deny, no bypass. |
| 17 | Single-flight | 10,000 waiters on the same hot token. | Waiter/thread limits enforced, no unbounded memory. |
| 18 | Single-flight | Mutable principal mutated in request A. | B does not see altered authorities/tenant. |
| 19 | Single-flight | AS responds `active=true` but validation is incomplete. | Do not publish principal prematurely. |
| 20 | Single-flight | Two trust contexts share the same raw token string. | No cross-context coalescing. |
| 21 | Key | Raw token used as `Map` key. | Privacy regression detected. |
| 22 | Key | `String.hashCode()` collisions. | Not used as security identity. |
| 23 | Key | Protected HMAC-SHA256 secret. | Stable key/namespace per policy. |
| 24 | Key | HMAC output placed into metric label. | Cardinality/privacy test rejects. |
| 25 | Key | Issuer AS-A vs AS-B. | Two separate verification namespaces. |
| 26 | Key | Billing audience vs Documents audience. | Do not reuse future across audiences. |
| 27 | Key | Different RS introspection caller profiles. | Do not mix metadata/permissions. |
| 28 | Key | Client sends `X-Issuer: attacker`. | Do not route token to attacker AS. |
| 29 | Key | AS response varies by tenant introspection context. | Key includes trusted tenant/AS context. |
| 30 | Key | Security policy version bumped. | Old context snapshot not silently reused. |
| 31 | Cache | L1 positive hit. | Do not start remote leader if eligible. |
| 32 | Cache | L2 positive hit. | Respect exact fixed deadline and scope/aud validation. |
| 33 | Cache | L1/L2 miss for same T. | Coalescing path is invoked. |
| 34 | Cache | Negative confirmed inactive hit. | 401, no authenticated principal. |
| 35 | Cache | AS HTTP 401 caller error negative-cached. | Regression catches invalid classification. |
| 36 | Cache | AS HTTP 429/5xx negative-cached. | Must fail test. |
| 37 | Cache | AS 200 `active=false` after cached active. | Invalidate/tombstone, deny. |
| 38 | Cache | `now == exp`. | Reject even if cache entry exists. |
| 39 | Cache | `now == cacheNotAfter`. | Snapshot is ineligible. |
| 40 | Cache | L2→L1 promotion extends TTL. | Deadline invariant test fails. |
| 41 | Cache | Stale active write arrives after revoke. | Fencing/tombstone blocks resurrection. |
| 42 | Cache | Cache snapshot missing required aud metadata. | Do not allow by default. |
| 43 | Cache | Positive cache under wrong issuer. | Reject; trust partition. |
| 44 | Cache | Redis unavailable, L1 cache miss. | Fail closed or approved policy, no fake active. |
| 45 | Cache | Random token spray fills negative cache. | Bounded admission/TTL/eviction. |
| 46 | AS | HTTP 200 `active=true`. | Strict metadata validation before sharing. |
| 47 | AS | HTTP 200 `active=false`. | Confirmed inactive, no retry for active. |
| 48 | AS | HTTP 401 wrong RS Client secret. | Dependency/config failure, not token revoked. |
| 49 | AS | HTTP 403 RS caller unauthorized. | Fail closed, no negative token cache. |
| 50 | AS | HTTP 429 with `Retry-After`. | Deadline-aware backoff/retry cap. |
| 51 | AS | HTTP 503 transient error. | Bounded retry, no fail-open. |
| 52 | AS | Connect timeout. | Leader deadline respected and map cleaned. |
| 53 | AS | Read timeout. | Elapsed recorded, no ghost leader. |
| 54 | AS | TLS cert hostname mismatch. | No trust-all/fallback to untrusted. |
| 55 | AS | HTTP 307 redirect to attacker. | No token/secret forwarded. |
| 56 | AS | Malformed `active:"true"` string. | Protocol failure, not Boolean coercion. |
| 57 | AS | Oversized introspection JSON. | Size limits, no memory exhaustion. |
| 58 | AS | 2 HTTP attempts for one leader. | Attempts counter=2, leader=1. |
| 59 | AS | Retry backoff exceeds overall deadline. | Fail at bounded deadline. |
| 60 | AS | Two AS aliases, one is slow. | Bulkhead isolates healthy AS. |
| 61 | Security | Token active, wrong audience. | 401 invalid credential for resource. |
| 62 | Security | Token active, wrong issuer. | Reject trust boundary mismatch. |
| 63 | Security | Refresh token submitted to RS. | Reject token-kind substitution. |
| 64 | Security | Token active, read scope on write route. | 403 insufficient_scope, no mutation. |
| 65 | Security | Alpha token requests Beta document. | Tenant/object authorization denies. |
| 66 | Security | Token authorized for A but not B. | Shared token verify, independent policy decisions. |
| 67 | Security | DPoP-bound token missing proof. | Deny despite shared active token state. |
| 68 | Security | DPoP proof `jti` replay. | Reject proof, no global false revoke. |
| 69 | Security | mTLS-bound token cert mismatch. | Deny, no ordinary Bearer downgrade. |
| 70 | Security | Critical fresh-only route shares stale cache result. | Regression/security gate fails. |
| 71 | Security | AS unavailable, no verified snapshot. | Fail closed, no principal. |
| 72 | Security | Waiter result arrives after `exp`. | Deny at authorization boundary. |
| 73 | Security | Revocation committed before leader completes. | No stale active publish. |
| 74 | Security | User membership revoked during wait. | Current tenant policy denies. |
| 75 | Security | Client spoofs priority header. | Does not get privileged verification. |
| 76 | Capacity | 200 Servlet threads, AS pool 20. | Pool wait measured, bounded queue. |
| 77 | Capacity | 100 unique tokens burst, max leaders 64. | Leader count ≤64, remaining requests bounded deny/wait. |
| 78 | Capacity | One hot token with 1,000 waiters. | AS calls low, request threads still bounded. |
| 79 | Capacity | Pool saturation causes p99 1s. | Queue vs AS handler isolated in metrics. |
| 80 | Capacity | AS circuit breaker OPEN. | Fast fail closed, availability metric red. |
| 81 | Capacity | L1 cache cold after rolling deploy. | AS attempt spike measured; no revoke relaxation. |
| 82 | Capacity | AS handles only 100 RPS, Client sends 1,000 RPS. | Backpressure protects AS, no infinite queue. |
| 83 | Capacity | Unique invalid token flood. | Rate limit, bounded map, no raw-token logs. |
| 84 | Capacity | Multi-pod same token burst. | Per-pod leaders documented, not falsely global. |
| 85 | Capacity | L2 distributed cache stale after revoke. | Invalidation/expiry prevents unsafe acceptance. |
| 86 | Metrics | Leaders vs waiters mislabeled. | Correct populations and counters. |
| 87 | Metrics | HTTP attempts include retries. | Attempts/leader identifies amplification. |
| 88 | Metrics | p99 averaged across pods. | Correct histogram aggregate with `le`. |
| 89 | Metrics | Timeout not recorded in Timer. | Detect missing slow samples. |
| 90 | Metrics | Raw token/tenant in time-series labels. | Privacy/cardinality regression. |
| 91 | Client | Parallel 401s trigger parallel refresh calls. | Single-flight refresh per grant. |
| 92 | Client | Refresh token rotation reuse. | Atomic update; avoid stale refresh replay. |
| 93 | Client | Retry POST after lost response. | No duplicates without idempotency design. |
| 94 | Client | Client cancels one of 3 API requests. | No unnecessary shared leader cancellation. |
| 95 | Client | Client sends token in URL query. | Refuse unsafe transport per policy, prevent leaks. |
| 96 | Test | Test uses `with(opaqueToken())` only. | Cannot claim raw introspection exercised. |
| 97 | Test | Fake AS blocked by latch, 20 waiters. | Exact expected coalescing, no deadlock. |
| 98 | Test | Warm cache benchmark vs cold baseline. | Comparison labeled/controlled. |
| 99 | E2E | Issue→verify→revoke→all pods deny. | Revoke SLO and no old active resurrection. |
| 100 | E2E | AS outage→recovery under burst. | No fail-open, no sticky false negative cache. |

### 41.1. Minimum assertions

- Logical leader count and AS HTTP attempt count are accurate.
- Waiter count matches actual overlap; all finish before deadline or fail closed.
- In-flight map is clean after success, inactive, timeout, interruption, and fatal failure.
- No tokens/secrets/PII in logs/metrics/cache keys.
- Each HTTP request performs its own scope/tenant/object/sender validation, with no unauthorized side effects.
- On AS timeout, no principal is created; on AS `active=false`, no fallback to cached active.
- Cache TTL, `exp`, and revocation epoch/tombstones are not violated.
- p95/p99 latency, pool wait, capacity rejection, and timeout rates are measured under the same traffic profile.

### 41.2. Do not use `Thread.sleep` as concurrency proof

To guarantee requests overlap, use `CountDownLatch` or barriers; block the delegate until waiters have joined (using internal metrics/test hooks if helpful), then release. Sleep-based tests are flaky under CI scheduling.

### 41.3. Test assertions must cover both correctness and throughput

An `AS calls=1` test can PASS even when authorization returns 200 for the wrong tenant's token. Good optimization reduces remote calls while preserving all security policies and avoiding side effects.

## 42. Case study A — Opening a dashboard causes 500 duplicate introspections

### 42.1. Context

A portal opens 25 widgets, each calling 2 APIs. The gateway simultaneously routes 50 requests from one session to the same RS pod. Each request carries opaque access token T whose cache entry has just expired.

```text
Without single-flight:
  50 cache misses
  50 AS HTTP introspections
  AS pool max connections = 10
  40 calls queue; authn p99 = 900ms
```

### 42.2. Optimization approach

- Cache lookup before single-flight.
- Per-safe-key future leader; 49 waiters join.
- Bounded leader admission, pool/queue/deadlines.
- Strict token validation before completing the future.
- Per-request scope/tenant/object policy after verification.
- Metrics separating leaders=1, waiters=49, AS attempts=1, and waiter p99.

### 42.3. Results that must be verified in practice

AS HTTP attempts can drop significantly and pool wait drops. **However**, all 50 HTTP requests still need to be processed, every waiter incurs latency ~leader verification, and if the AS returns inactive they must return 401, not 200.

### 42.4. Lesson

**Coalescing remote verification saves duplicate work, not permissions or responses across HTTP requests.**

## 43. Case study B — Single-flight key using only token prefix leaks tenant

### 43.1. Context

A developer sets the key to:

```java
String key = rawToken.substring(0, 8);
```

In a multi-AS/multi-tenant system, two distinct tokens accidentally share the same prefix. An active operation for tenant Alpha is shared with Beta's request, producing the wrong principal.

### 43.2. Root cause

- A prefix is not a cryptographic identity.
- Raw token substrings still appear in memory keys/logging contexts.
- Trust dimensions (issuer/audience/AS caller profile) were omitted from the key.
- Code reused the same principal without revalidating tenant/object policy.

### 43.3. Fix

Use HMAC-SHA256(secret, full raw access token) with full trusted verification context and collision-resistant serialization. Protect the secret, and never use the digest as a public metric label. Test two tokens with the same prefix, two issuers, and two audiences; assert no coalescing or cross-authorization.

### 43.4. Lesson

**The single-flight key is a security boundary; a collision or context mix-up can be far worse than a few extra AS calls.**

## 44. Case study C — Timed-out AS future stays in the map forever

### 44.1. Context

A custom introspector:

```java
inFlight.computeIfAbsent(key, k ->
    CompletableFuture.supplyAsync(
        () -> delegate.introspect(token)
    )
);
```

There is no cleanup on success/failure, no leader timeout, and it runs on the common pool with no bulkhead. An AS outage causes futures to fail or hang; after recovery, every request with the same token keeps joining the old failed/pending future.

### 44.2. Impact

The app remembers an error state without AS evidence, causing persistent unavailability; an in-flight map unbounded by token cardinality causes memory pressure and potential OOM.

### 44.3. Fix

- The map holds only in-flight operations.
- Conditional `remove(key, future)` during cleanup.
- Bounded leader count, AS client timeouts, and waiter deadlines.
- Never run blocking IO inside unbounded `supplyAsync` on a shared executor.
- Test AS timeout → cleanup → AS recovery for the same T.
- Never negative-cache transport failures as token revoked.

### 44.4. Lesson

**A future must never become an infinite cache for AS errors or deadlocks.**

## 45. Case study D — Stale active leader overwrites a revoked tombstone

### 45.1. Context

A starts introspecting T before the AS commits revocation. B on another RS receives the invalidation and writes a tombstone. A returns `active=true` late and writes a new positive cache entry without checking version.

### 45.2. Impact

The revoked token can still be used, violating the revocation freshness SLO. Dashboard p99 and cache hit ratio look great while security correctness is broken.

### 45.3. Fix

- Versioned active snapshots and trusted revoke epochs/tombstones.
- Atomic compare-and-set/fencing prevents stale writers.
- Recheck known revocations before completing the future and before request authorization per policy.
- Clamp `exp`/TTL to the revocation budget.
- E2E synthetic revoke probes across all RSs, including cross-region.

### 45.4. Lesson

**Concurrency correctness is not only "avoiding duplicate calls"; it must prevent stale access from resurrecting after revocation.**

## 46. Case study E — Increasing only the HTTP pool overloads the AS

### 46.1. Context

AS p99 rises, and the operations team sees 1,000 Servlet threads waiting on a 20-connection pool. They raise the pool to 1,000 connections and max leaders to 2,000 without rate limits/bulkheads.

### 46.2. Impact

RS-side queues shrink temporarily, but the AS gets hit by a stampede, HTTP 429/503s spike, retries amplify load, and connection/memory consumption climbs too high. User p99 does not sustainably improve.

### 46.3. Fix

- Measure AS capacity, pool wait, remote attempt p99, and leaders.
- Per-token single-flight, verified caching, and bounded leader admission.
- Connection pool sized to AS concurrency, with backpressure and overall deadlines.
- Retry budgets with jitter; never retry confirmed inactive.
- Load test mixed hot/unique tokens instead of hot tokens only.
- Never let token validation fail open during outages.

### 46.4. Lesson

**Increasing concurrency beyond downstream capacity can make the system slower and less stable.**

## 47. Case study F — One waiter cancellation fails 99 requests

### 47.1. Context

100 requests with token T join one `CompletableFuture`. Request A closes its connection; A's cancellation handler calls `sharedFuture.cancel(true)`. All 99 other waiters receive cancellation even though the AS leader could still return `active=true`.

### 47.2. Root cause

Request A does not own the shared verification future. One waiter's cancellation was propagated to the entire group.

### 47.3. Fix

- Future ownership stays strictly with the leader/verification coordinator.
- Waiters use their own wait deadlines and never cancel the shared future.
- Leader cancellation policy must track waiter count/need for the result and avoid inconsistent ownership.
- Test one waiter timing out/cancelling while other waiters still receive the verified outcome.
- Clean up metrics/in-flight waiter counts even on cancellation.

### 47.4. Lesson

**Shared verification work must have a lifecycle independent of any single HTTP Client.**

## 48. Case study G — Parallel refresh token rotation reuse on the Client

### 48.1. Context

An SPA page calls 20 APIs in parallel with an expired access token. Each API receives `401 invalid_token` and every HTTP interceptor calls the AS token endpoint with the same refresh token family. The AS uses refresh token rotation; some calls send an older refresh token that was already rotated.

### 48.2. Impact

The AS can detect reuse/replay per policy, invalidate the refresh family, and force re-login; the Client reports "session expired" when the root cause was a refresh storm. RS introspection single-flight does **not** fix this because the failure occurs during Client token refresh.

### 48.3. Fix

- Client-side per-session/grant **single-flight refresh**.
- Atomic update of the new access/refresh token pair and limit to one retry.
- Never share refresh tokens across multiple insecure origins.
- Never retry non-idempotent business POSTs solely due to token refresh.
- Test 20 parallel 401s resulting in only 1 AS refresh request.

### 48.4. Lesson

**Client refresh coalescing and RS introspection coalescing are two separate safeguards, both needed for parallel requests.**

## 49. Case study H — Token active state shared while DPoP proof is skipped

### 49.1. Context

The AS issues a DPoP-bound token. An RS developer caches a Boolean `authenticated=true` after `active=true` introspection and reuses it for every request with the same token without checking a new proof JWT.

### 49.2. Risk

An attacker who obtains the raw access token without the DPoP key can send requests and be allowed by the RS, rendering sender constraint useless.

### 49.3. Fix

- Shared futures hold only verified token-state metadata/context.
- DPoP proof `htm/htu/iat/jti/ath`, nonce, and signature are checked on **every HTTP request**.
- `cnf` key thumbprint binding must match the proof key.
- mTLS token binding is likewise checked per request via verified TLS/cert context.
- Test missing/wrong/replayed proofs across requests sharing a token under single-flight.

### 49.4. Lesson

**Single-flight never authorizes bypassing proof-of-possession, audience, scope, tenant, or object-level authorization.**

## 50. Runbook when parallel introspection overloads RS/AS

### Step 1 — Identify the affected population

Inspect protected API RPS, authn p50/p95/p99, remote leaders/s, waiters/s, AS HTTP attempts/s, and unavailable rate. Distinguish user-facing requests, remote logical operations, and individual AS HTTP attempts.

### Step 2 — Inspect Bearer token distribution

Is one hot token causing 10,000 concurrent requests, or are there 10,000 unique tokens from many Clients? Use aggregate cardinality estimates/privacy-safe counters; **never** print raw tokens/hashes into logs or metric labels.

### Step 3 — Verify `single-flight` is running

Check the waiters/leaders ratio and AS calls per leader; if a same-token burst still produces AS calls equal to incoming RPS, check key derivation/context, cache-miss races, bean wiring, and hidden retries.

### Step 4 — Check cache eligibility

Check L1/L2 hit ratio, cache misses, fixed TTL, `exp`, tombstones, invalidation lag, and negative-cache entries. Never extend TTL past the revocation SLO just to cut calls.

### Step 5 — Separate pool wait from AS server duration

Inspect HTTP pool pending/in-use, acquire p95/p99, connection errors, TLS/DNS handshakes, and AS server handler latency. High pool wait does not mean the AS application handler is slow.

### Step 6 — Measure unique leaders and bulkhead saturation

If `maxLeaders=64` and all 64 slots are busy, rising admission rejects are expected overload defense. Check waiter count, queue depth, and fail-closed outcomes; do not raise max without checking AS capacity.

### Step 7 — Inspect outbound attempts and retries

How many retries, backoffs, and timeouts does one leader perform? Are AS 429/503s triggering a retry storm? Enforce an overall deadline and jitter; never retry `active=false` or AS HTTP 401 caller configs.

### Step 8 — Check AS caller credentials/trust errors

AS HTTP 401 on introspection can result from RS Client secret rotation, not an invalid user access token. TLS mismatch is a trust failure; never disable certificate verification or call an AS URL from the Client.

### Step 9 — Check Servlet thread starvation

If many waiters block on `CompletableFuture.get`, threads can exhaust even when AS calls are low. Bound in-flight waiters, request admission, and per-request deadlines; consider async/reactive architectures only with proper implementation and tests.

### Step 10 — Check timeouts and cleanup

Trace/inspect waiter timeouts, leader cancellations, and failed futures; verify semaphore permits are released, map entries removed, and timers/gauges decremented even on exceptions. Never leave failed futures indefinitely.

### Step 11 — Assess attacker token spray

Many random strings drive unique key cardinality up where single-flight cannot help. Enforce rate limits, header limits, reject malformed Bearer headers before calling the AS, bounded negative caching, and AS capacity budgets.

### Step 12 — Check security isolation

Could one future inadvertently serve two different AS/issuer/audience/tenant contexts? HMAC namespaces, trusted routing, and metadata validation must be exact. Test that wrong-audience/wrong-tenant never return 200.

### Step 13 — Check sender proofs

DPoP/mTLS-bound tokens must still verify proof/certificate on every request. If token-state cache optimization disabled DPoP proofs, roll back immediately.

### Step 14 — Check revoke/expiry races

Probe a token revoked before an in-flight stale active AS response arrives; verify tombstone/version fencing. Use a fake Clock to test waiter completion after token `exp`. Unauthorized acceptance is a security incident, prioritized above p99.

### Step 15 — Mitigate within bounds

You may trim retries, tighten deadlines, add single-flight, cache per contract, reuse pooled connections, apply backpressure, scale AS capacity, and roll out in stages. Never switch to `anyRequest().permitAll()`, drop scope/audience checks, or extend TTL against security policy.

### Step 16 — Verify before/after on the same workload

Benchmark mixed hot/unique token distributions, identical route tiers, identical request rates, AS latency/error profiles, and cold/warm caches. Compare p99, AS calls, queues, timeouts/503s, memory, and revocation SLO.

### Step 17 — Verify recovery

Once the AS returns, same-token requests must re-verify cleanly; they must not remain stuck on failed futures or negative-cached from AS 401/timeouts. Recovery must not trigger an AS reconnection stampede.

### Step 18 — Postmortem

Record root cause from evidence, affected user-actions/regions, security correctness, leader/waiter counts, actual HTTP attempts, error semantics, cache TTL, fixes/tests, and owners. Turn observed races into deterministic concurrency tests.

## 51. Parallel request design and review checklist

### 51.1. Security boundary correctness

1. Is the verification context clearly defined for every opaque token?
2. Does single-flight avoid mixing trusted AS/issuer namespaces?
3. Do keys avoid mixing different audiences or RS caller profiles?
4. Do keys use server-keyed HMAC rather than raw tokens/substrings/`hashCode()`?
5. Is the HMAC secret managed and rotated safely?
6. Is the AS introspection URL never taken from untrusted Client input?
7. Are business authorization decisions never shared across requests with the same token?
8. Does every route still check exact required scopes?
9. Does every request still check tenant membership/object ACLs?
10. Are wrong audience/issuer/type still rejected even when AS returns `active=true`?
11. Is token `exp` checked at completion/use boundaries?
12. Do known revoked tombstones beat active snapshots?
13. Can stale in-flight active responses be fenced/rejected?
14. Are DPoP proofs/mTLS certificates verified per request?
15. Is critical fresh-only policy never bypassed by caches or joining stale results?

### 51.2. Concurrency primitives and lifecycle

16. Does `putIfAbsent`/future ownership ensure one leader per safe key?
17. Are blocking AS calls kept out of `computeIfAbsent` mapping functions?
18. Do losing threads release temporary leader permits?
19. Does map conditional removal use `remove(key, expectedFuture)`?
20. Does each future complete with success/exception exactly once?
21. Do failure/timeout/interruption paths always clean up the map/semaphore?
22. Do waiter timeouts avoid cancelling the shared future for other waiters?
23. Does the leader have its own actual remote HTTP timeout/overall deadline?
24. Are there no indefinite futures left after an AS outage?
25. Are shared principals/metadata treated as immutable and never mutated across requests?
26. Are there deterministic concurrency tests using barriers rather than relying solely on `sleep`?
27. Is max in-flight unique leaders bounded?
28. Are waiters/threads/requests and queue deadlines bounded?
29. Is backpressure/load shedding applied when AS capacity runs out?
30. Is there fair isolation per trusted AS/resource tier?

### 51.3. HTTP introspection, caching, and resilience

31. Is AS `HTTP 200 {"active":false}` rejected properly?
32. Is AS HTTP 401 caller error never treated as token revoked?
33. Are AS HTTP 429/5xx/timeouts never written to a negative inactive cache?
34. Is malformed AS JSON never coerced to `active=true`?
35. Is the AS response strictly validated before publishing to the future?
36. Does the positive cache enforce an immutable `cacheNotAfter`?
37. Does L1/L2 promotion avoid extending token validity?
38. Is cache TTL clamped to token `exp` and the revocation budget?
39. Does negative caching store only trusted confirmed inactive tokens with bounded TTL/size?
40. Are AS HTTP client pools/retries/deadlines configured and measured?
41. Do AS 429/`Retry-After` responses avoid causing retry storms?
42. Is there no fallback to untrusted ASs/HTTP redirects?
43. Does the distributed cache enforce issuer/audience/tenant isolation?
44. Is the cross-region invalidation/revocation SLO tested?
45. Do AS outage cache misses fail closed?

### 51.4. Telemetry, testing, and operations

46. Do metrics separate protected requests, leaders, waiters, and attempts?
47. Are L1/L2 hits/misses, negative hits, and single-flight wait durations measured?
48. Is AS pool acquire wait measured separately where possible?
49. Is logical authn p95/p99 measured including failures/timeouts?
50. Are pod p99 values not wrongly averaged; are histogram buckets used?
51. Are raw Bearer tokens, HMAC digests, users, or arbitrary tenants excluded from metric tags?
52. Do hot-token burst tests prove AS call reduction?
53. Do unique-token burst tests prove bounded memory/AS admission?
54. Do waiter timeout/leader failure tests verify leak-free cleanup?
55. Are AS 401/429/5xx, malformed JSON, and TLS trust errors tested?
56. Are expiry/revocation races tested during in-flight completion?
57. Are mixed scope/tenant routes tested with the same active token?
58. Are DPoP/mTLS sender proofs tested under parallel requests?
59. Are multi-pod/revocation E2E and open-loop load tests in place?
60. Do rollout/rollback gates include latency, availability, **and security correctness**?

### 51.5. PASS criteria

An optimization is considered a PASS when:
- **Performance evidence:** under the same workload, p95/p99/AS calls/queues/memory improve or meet targets.
- **Concurrency evidence:** accurate leader/waiter counts, no deadlocks/future leaks, bounded admission and deadlines.
- **Security evidence:** no acceptance of inactive/expired/revoked/wrong-audience tokens, no skipped scope/tenant/object/sender proofs, fail closed on AS outage.
- **Privacy evidence:** no raw access tokens, client secrets, or stable token keys in public telemetry/logs.

## 52. Self-check questions and answers

**1. Why can a single web page trigger 50 AS introspections for one token?**  
Because many HTTP requests arrive in parallel before the cache holds a verified entry; without single-flight, each cache miss can initiate its own AS call.

**2. How do single-flight and positive caching differ?**  
Single-flight shares **in-flight verification work** over a brief moment; positive caching shares **verified completed state** up to a fixed deadline. One does not automatically replace the other.

**3. Is a repeated token automatically a replay attack?**  
No. Bearer access tokens are normally used across many requests; DPoP proof `jti` replay and refresh token rotation reuse are separate concerns.

**4. Can a raw token string be used as a `ConcurrentHashMap` key?**  
No; raw bearer credentials are secrets at risk of exposure via debugging/logs/dumps. Use a keyed HMAC and trusted context.

**5. Is Java `String.hashCode()` sufficient as a verification identity?**  
No, it collides easily and is insecure.

**6. Why does the single-flight key need audience/issuer/AS caller context?**  
To prevent sharing metadata or permissions across different trust contexts.

**7. Can READ and WRITE requests with the same AS and audience join?**  
If the AS verification result is route/action-independent, they can join token verification; afterward each request must check its own scope. If the AS introspection response depends on the input/action, the key must distinguish contexts.

**8. Does single-flight make AS HTTP pool capacity infinite?**  
No. It reduces duplicate same-key calls; unique tokens still require global/per-AS bulkheads and rate limits.

**9. Why not put blocking HTTP introspection inside `computeIfAbsent`?**  
Mapping functions are unsuitable for long blocking work, may hold synchronization, and complicate concurrency; publish the future with atomic `putIfAbsent` and call the AS outside.

**10. Two threads call `putIfAbsent` concurrently; who gets to call the AS?**  
Only the winner becomes leader; the loser releases its slot and joins the existing future.

**11. Why is `remove(key, expectedFuture)` better than `remove(key)`?**  
It avoids accidentally removing a newer future placed under the same key during a race.

**12. If the AS times out, can we return `active=false` to waiters?**  
No. Timeout means unavailable, with no token-state result; fail closed and do not negative-cache as inactive.

**13. What if the AS returns HTTP 200 `{"active":false}`?**  
That is confirmed inactive from trusted introspection; the RS must reject the credential, typically 401 `invalid_token` per RFC 6750.

**14. Is AS HTTP 401 on introspection an expired user token?**  
No. The RS caller secret/permissions may be wrong. Do not treat it as a revoked token.

**15. Why should a waiter timeout not call `cancel(true)` on the shared future?**  
Waiters do not own the work; cancelling the future can disrupt other requests sharing that token.

**16. Does a waiter timeout automatically bound the leader's AS call duration?**  
No. The leader needs independent HTTP connect/read/overall deadlines.

**17. Does single-flight stop a 100,000 unique-token spray?**  
It is ineffective when every token is unique; bounded leaders, AS concurrency, rate limits, admission, and bounded negative caching are needed.

**18. Can you raise the pool from 20 to 2,000 to fix 429s?**  
Not by default. That can amplify AS overload; inspect AS capacity, queues, retries, and bounded concurrency.

**19. Can a cache hit skip `exp`/revocation checks?**  
No. Snapshots must remain eligible under the absolute deadline, `exp`, revocation/tombstones, and trust policy.

**20. What if an old AS active response arrives after a revoke tombstone?**  
Use epoch/version fencing or an equivalent consistency policy so stale active snapshots cannot resurrect the token.

**21. Does an active DPoP token allow all requests with the same token without new proofs?**  
No. DPoP proof/`jti`/`ath`/method/URL are verified per request; mTLS also binds the current certificate.

**22. What is the cost of a Spring MVC waiter using `CompletableFuture.get`?**  
It blocks a Servlet worker thread; AS calls drop, yet thread starvation can still occur. Bounded waiters/deadlines and an appropriate architecture are still needed.

**23. Do virtual threads solve AS overload?**  
No. They can reduce thread-blocking overhead, but do not replace AS capacity, connection pools, or bulkheads.

**24. Does a per-JVM single-flight collapse all pods into one AS call?**  
No. Each pod has its own map; an L2 verified cache or distributed coordination (with its own consistency risks) is needed.

**25. Why can authn p99 increase when AS handler p99 is unchanged?**  
RS-side connection pool wait, cache contention, retries, DNS/TLS, queueing, and thread starvation can dominate latency.

**26. Why should pod p99s not be averaged?**  
Percentiles do not aggregate by averaging; aggregate histogram buckets first and then compute the quantile.

**27. Does using only `with(opaqueToken())` test remote single-flight?**  
No. That test helper injects an authenticated principal and can bypass actual introspection. You need a raw Bearer filter/integration test with the real single-flight decorator and a fake AS.

**28. What should AS retries be bounded by?**  
Per-attempt timeout, overall deadline, bounded retry count/budget, jittered backoff, per-AS concurrency, and AS `Retry-After` when appropriate.

**29. Can a cache TTL configuration that lowers p99 yet violates the revoke SLO be deployed?**  
No. Security correctness/freshness is a hard gate; choose only among configurations meeting the revocation budget.

**30. What is the foundational principle of parallel opaque requests?**  
**Share only verified token work under the exact trust context; every HTTP request still proves its own scope, audience, tenant, object, and sender policy; all failures/timeouts fail closed with bounded resources.**

## 53. Hands-on labs

### 53.1. Lab A — Compare naive vs single-flight

Create a fake `OpaqueTokenIntrospector` delayed by 100 ms, and use a barrier for 20 threads sharing T. Before single-flight, verify AS delegate calls ≈ 20; with the decorator, verify leader calls = 1 and waiters = 19 when requests properly overlap.

**Output:** Workload-accurate benchmark, no token leakage, every request runs per-route authz checks.

### 53.2. Lab B — Key collisions and trust context

Test two opaque tokens sharing a prefix and multiple audiences/issuers; with a `substring` key, show a dangerous collision. Replace with HMAC + trusted namespace, and assert distinct tokens/contexts never coalesce.

**Output:** Unit tests proving key partitioning and no raw tokens in diagnostic strings.

### 53.3. Lab C — Waiter timeout and cancellation

Block the leader with `CountDownLatch`, give one waiter a 50 ms timeout and another a 250 ms wait; release the leader after 100 ms. Assert the first waiter fails closed without cancelling the shared future, and the second waiter receives the verified result.

**Output:** Deterministic concurrency test, no leaked futures/permits.

### 53.4. Lab D — AS 401 caller ≠ inactive token

Have the fake AS return `HTTP 200 {"active":false}` for T-invalid, and HTTP 401 for a wrong RS Client secret. Measure leaders/waiters/AS attempts, and assert only trusted inactive is negative-cached.

**Output:** HTTP contract test classifying errors and returning appropriate client-facing challenges.

### 53.5. Lab E — Bulkhead and unique-token spray

Send 1,000 different synthetic tokens simultaneously with max leaders 64. Assert in-flight leaders ≤ 64, rejected requests fail closed, the AS pool does not open 1,000 connections, and memory remains bounded.

**Output:** Capacity test with counts/timers for admission rejections and AS attempts.

### 53.6. Lab F — Connection pool wait

Mock the AS handler at 20 ms with only 2 HTTP pool slots and 30 unique leaders. Measure AS handler duration, pool acquire wait, and logical authn p99. Increase the pool under control and observe queueing vs AS 429s.

**Output:** Analysis with clear measurement boundaries, not equating AS latency with RS-side queueing.

### 53.7. Lab G — TTL, expiry, and completion race

Token `exp` is T0+50 ms; the leader returns `active=true` at T0+60 ms after the waiter starts. Using a fake Clock, assert no principal if `now >= exp` and no positive caching of the expired token.

**Output:** Boundary tests for request start, leader completion, and cache reuse.

### 53.8. Lab H — Revocation tombstone fencing

An in-flight AS response has active version 11, revoke commits at version 12, then the old active response arrives. Verify compare-and-set/tombstones block the stale positive write and never complete waiters as authenticated principals once revoked.

**Output:** Security regression test with deterministic event ordering.

### 53.9. Lab I — Multi-tenant authorization on the same token

With T having scope `documents:read` for tenant Alpha, run 20 Alpha GETs and 20 Beta GETs in parallel. Allow token-state verification coalescing in the right context, while Alpha routes may return 200 and Beta must deny; assert no unauthorized DB reads.

**Output:** Proof that single-flight does not cache route authorization.

### 53.10. Lab J — DPoP/mTLS under concurrent requests

Use a sender-bound synthetic token; send multiple requests with the same token, each with a distinct DPoP proof `jti`. Inject a missing/replayed proof into one request and assert that request is denied even while the shared AS token state is active and the other requests succeed.

**Output:** Tests separating token state from sender proof.

### 53.11. Lab K — Spring Security raw Bearer + concurrency

Use `@SpringBootTest`, `@AutoConfigureMockMvc`, the actual single-flight bean, and a fake underlying introspector/AS. Send raw `Authorization: Bearer synthetic-token` through the filter chain from multiple threads; verify the provider calls the decorator, AS leader count, 401/403, and cleanup.

**Output:** Do not rely only on `with(opaqueToken())`; test the actual authentication filter path.

### 53.12. Lab L — Open-loop load + chaos game day

Simulate 80% hot-token reuse, 20% unique tokens, AS p99 100 ms, 429 spikes, and region failover. Compare p99, AS attempts, waiters, bulkhead rejections, memory, and revoke-to-last-RS-deny. Walk through the 18-step runbook.

**Output:** Performance report **paired with** security correctness/availability, rolling back if stale tokens are accepted.

## 54. References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection `active`, AS metadata, caller authentication, and caching considerations.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer tokens, `WWW-Authenticate`, `invalid_token`/`insufficient_scope` semantics.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Clients, AS/RS, scopes, grants, and access tokens.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation lifecycle and propagation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource constraints.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth security, refresh rotation, and token leakage.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS-bound tokens/client authentication.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): per-request sender proof, replay, and binding.
- [Spring Security Reference — Servlet Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector` and resource server configuration.
- [Spring Security Reference — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `SecurityFilterChain`/`BearerTokenAuthenticationFilter`.
- [Spring Security Reference — Testing OAuth2 Resource Server](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): MockMvc `opaqueToken()` and mock principal limitations.
- [Spring Boot Reference — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer/Prometheus instrumentation.
- [Micrometer Reference — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): elapsed time sampling.
- [Micrometer Reference — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): p95/p99 distribution reporting.
- [Prometheus Documentation — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): correct cross-instance quantile aggregation.
- [OpenTelemetry Documentation — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): tracing spans and context propagation.
- [Java SE — ConcurrentHashMap API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): atomic operations and concurrent map semantics.
- [Java SE — CompletableFuture API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html): completion, cancellation, and exception handling.
- [Java SE — Semaphore API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Semaphore.html): bounded admission and permits.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege/default deny and object authorization.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): avoid logging bearer secrets/PII.

These Java snippets are **illustrative models**, not compiled/tested against this repository. Single-flight/cache effectiveness, introspector constructors, Micrometer meters, and deadline handling depend on Spring/AS/HTTP client versions. Bounds like `maxLeaders=64`, timeout `250ms`, and TTLs are example figures, **not RFC standards**. Before production, verify the AS profile, trusted routing, authentication behavior, HMAC key lifecycle, revocation consistency, privacy, load capacity, and security tests.

## 55. Conclusion: safe parallelism is more than fewer AS calls

In OAuth 2.0 opaque access tokens, **Parallel Requests** is a two-sided problem: optimizing many concurrent HTTP requests while ensuring **every request is still verified and authorized properly**.

1. **Distinguish the two types of work:** RS single-flight for token introspection, Client single-flight for refresh token rotation; never confuse them.
2. **Coalesce within the exact trust context:** use a per-token cryptographic HMAC key + trusted AS/issuer/audience/type/policy namespace; never use raw tokens/prefixes/`hashCode`.
3. **Share verified token state, never share API permissions:** scope, audience, tenant/object authorization, and DPoP/mTLS sender proofs remain per-request.
4. **Bounded concurrency:** leader admission, AS pools/bulkheads, per-client rate limits, waiter deadlines, and AS HTTP timeouts; single-flight does not solve unique-token spray.
5. **Race/cancellation safety:** `putIfAbsent` future ownership, `remove(key,future)` cleanup, releasing permits, never letting one waiter cancellation break all requests.
6. **Never resurrect tokens:** fixed cache deadlines ≤ `exp`/revocation budget, tombstone/epoch fencing before publishing active results, no stale fallback on fresh-only routes.
7. **Preserve error semantics:** `active=false` ≠ AS HTTP 401 caller/429/5xx/timeout; never fabricate token state, fail closed without verified evidence.
8. **Measure performance accurately:** incoming requests, leaders, waiters, attempts/retries, pool wait, and p95/p99 by path; never drop failed operations or average pod p99s.
9. **Test with realistic workloads:** hot-token and unique-token bursts, multiple pods, cold cache starts, token spray, AS 429/timeouts, open-loop load, and revoke-to-deny SLOs.

**A sound parallel system does not merely collapse 100 same-token requests down to one introspection call; it also guarantees all 100 requests are authorized independently, within deadline, and can never use an expired or revoked token.**
