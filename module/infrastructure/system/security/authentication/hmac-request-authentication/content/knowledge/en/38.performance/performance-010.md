# Request Path Optimization in HTTP HMAC Authentication

## 1. The Problem: Reducing Latency Without Dropping Any Security Step

In the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module, each HTTP request from a client is authenticated via HMAC using a **shared secret** and an agreed **canonical request**. The signing contract may cover the method, URI, a set of headers, and/or the body digest. The system simultaneously verifies timestamps and nonces for anti-replay, manages key rotation, operates behind proxies/gateways, and **distinguishes authentication from authorization**.

The **Performance** chapter asks: given identical security guarantees, how do we **optimize the request path** from the gateway to the business handler to reduce p95/p99, increase throughput, and stop forged requests from consuming expensive resources?

Example: a partner calls `POST /api/signed/payments` with an 8 KiB JSON body. In an unoptimized implementation, a filter might allocate multiple body copies, parse JSON to compute the signature, query the key store and Redis synchronously, call an external secret manager on every request, and still execute the controller when the nonce store errors. This is not merely a latency issue; some choices even **break authentication guarantees**.

After this lesson, learners can:

1. Map the **critical path** of HMAC verification and time each segment rather than guessing.
2. Separate cheap pre-authentication input checks from **mandatory verification** steps, preventing any "fast path" from becoming a bypass.
3. Reduce redundant body serialization/hashing/copying, key lookups, network round-trips, and cache misses within strict bounds.
4. Design concurrency handling and backpressure for Servlet/Spring MVC and Spring WebFlux.
5. Test both performance and correctness through gateways, across replays, key revocations, and dependency failures.

> Code snippets and numbers are illustrative for learning. HMAC itself does not define a single universal HTTP canonical standard; check ordering, status codes, encoding, and caching policies must obey the **actual signing contract** and never be altered merely to optimize.

## 2. Inspecting the Complete Request Path

~~~mermaid
flowchart TD
    A[Client signs request] --> B[Gateway / ingress]
    B --> C{HMAC route + initial limits}
    C -- Invalid / overloaded --> X[400 / 413 / 429 per policy]
    C -- Pass --> D[Read canonical inputs and bounded body]
    D --> E[Validate timestamp / headers]
    E -- Invalid --> Y[401, stop]
    E -- Valid --> F[Key lookup + key state]
    F -- Invalid key --> Y
    F -- Store error --> Z[503; fail closed]
    F -- Valid key --> G[Canonicalize + SHA-256 + HMAC]
    G -- Mismatch --> Y
    G -- Match --> H[Atomic nonce claim]
    H -- Replay --> Y
    H -- Store error --> Z
    H -- Success --> I[Create Authentication]
    I --> J{Authorization}
    J -- Insufficient permission --> K[403]
    J -- Permitted --> L[Business handler]
~~~

In real systems, some steps may be reordered or executed concurrently **after precondition checks**. For example, key lookup can start alongside body hashing once request bounds and admission control are enforced and fake-request cost stays bounded. However, **never claim the nonce before the HMAC signature passes**, and never execute business logic prior to authn/authz.

### 2.1. Which Steps Lie on the Critical Path?

| Stage | Typical Cost | Guarantees to Preserve |
|---|---|---|
| TLS/gateway routing | Connections, proxy hops, queues, WAF | Never trust untrusted `original-target` headers |
| Read headers / format validation | String parsing and validation | Cap counts/lengths; reject duplicate signed headers |
| Read body | Network transfer, copies/buffers, memory | Never read unboundedly; sign exact contract bytes |
| Body SHA-256 and canonicalization | CPU per body byte | Never hash two different representations |
| Key lookup | Cache, DB/Redis/KMS/HSM I/O | Never accept stale/revoked keys or mix tenants |
| HMAC verify | CPU/crypto provider or remote HSM | Use exact selected key and safe byte comparison |
| Timestamp/nonce | Clock, one atomic store claim | Never skip nonces for timeouts or cost |
| Security context/authorization | Build principal, policy/resource checks | Never equate HMAC with access authorization |
| Handler | Business logic and downstream I/O | Runs only after authentication and authorization succeed |

A rough estimate:

~~~text
request_security_latency ≈ critical_path(
    input validation,
    body capture/digest,
    key resolution,
    MAC verification,
    nonce claim,
    authz checks
)
~~~

This is **not a mandatory arithmetic sum**: when tasks run concurrently, end-to-end time depends on the critical path, queueing, and backpressure. Use traces/spans to measure actual subscriptions/lifecycles rather than summing overlapping timers.

## 3. The Most Important Optimization Rule: Reject Early, Never Skip Verification

**Early rejection** belongs to cheap checks that can run before spending expensive resources:

- Unsupported route or disallowed HTTP method per server config.
- Missing required headers, duplicate values, or exceeded bounds.
- `X-Key-Id`, version, timestamp, nonce, and signature failing **syntax** checks (no secret is needed to see malformed Base64).
- Body exceeding maximum API payload size.
- Exhausted concurrency budget or rate limit at gateway/service.

These steps **are not proof the client is authenticated**. Never treat client-supplied `X-Key-Id` or `X-Tenant-Id` as a trusted identity before verifying the HMAC. Timestamps in unsigned headers can also be forged: if timestamps are checked early, metrics and logs must classify them as pre-auth data.

A two-tier admission control design:

~~~text
Gateway:
    TLS + route + connection limits + header/body size caps
    + rate limits on available trusted signals

Service:
    route matcher + strict parse + local concurrency budget
    + HMAC verification + nonce + authorization
~~~

The gateway sheds load, yet the service still enforces its own constraints because internal paths, config drift, or proxy discrepancies can exist. If requests reach the service over unauthorized paths, block them via network/mTLS and route policy—never let "the gateway already checked" become an excuse to drop HMAC.

### 3.1. Do Not Create Oracles When Fast-Rejecting

"Key ID does not exist," "key revoked," and "MAC invalid" may be combined into a generic **401 Unauthorized** per contract; avoid returning messages that reveal which key IDs are active. Processing time may also differ between cache hits and misses: assess enumeration risk and apply appropriate mitigations, without promising absolute constant-time behavior over a network.

If key/nonce infrastructure is unavailable, that is not evidence of bad credentials. Respond with **503** (for instance) and **fail closed**; never return 2xx by skipping verification. Legitimate rate limiting returns **429**, and oversized bodies return **413**. Valid HMAC with an unauthorized principal returns **403** from authorization.

## 4. Optimizing Canonical Requests and Body Handling

### 4.1. Sample Signing Contract

Suppose `HMAC-V1` agrees on:

~~~text
HMAC-V1
<HTTP_METHOD_UPPERCASE>
<PUBLIC_RAW_PATH>
<PUBLIC_RAW_QUERY_OR_EMPTY>
<KEY_ID>
<UTC_TIMESTAMP>
<NONCE>
<LOWERCASE_HEX_SHA256_ORIGINAL_BODY_BYTES>
~~~

~~~text
bodyHash = SHA-256(body bytes)
canonical = joinWithLF(version, method, rawPath, rawQuery,
                       keyId, timestamp, nonce, lowerHex(bodyHash))
expected = HMAC-SHA256(secretBytes, UTF8(canonical))
~~~

Signatures must use the **same representation** on client and server. `rawPath`, `rawQuery`, percent-encoding, signed headers, line endings, charset, and duplicate query handling must all follow contract normalization. A gateway rewriting `/public/v1/payments` to `/payments` must not make the service use the wrong signed URI; if receiving the public target via an internal header, the service must authenticate the source and check route mappings.

### 4.2. Avoid Parsing/Re-Serializing JSON Before Hashing

Do not do this:

~~~java
// Wrong if the contract signs raw body bytes.
MyCommand command = objectMapper.readValue(rawBody, MyCommand.class);
byte[] reserialized = objectMapper.writeValueAsBytes(command);
byte[] digest = MessageDigest.getInstance("SHA-256")
        .digest(reserialized);
~~~

Even with identical JSON semantics, re-serialization can change field order, whitespace, Unicode escapes, numbers, or newlines. Hash the **exact bytes signed by the client** before running business validation. Whenever JSON canonicalization is required, it must be a **versioned signing protocol** followed by both client and server—not a server-only optimization trick.

### 4.3. Cut Copies While Preserving the Body Downstream

Two cases:

| Model | Risk When Filter Reads Body | Handling |
|---|---|---|
| Spring MVC/Servlet | `ServletInputStream` consumed; controller loses body | True replayable wrapper, size cap, explicit byte lifecycle |
| Spring WebFlux | `Flux<DataBuffer>` may allow single subscription only; pooled buffer leaks | Bounded capture, proper buffer release, `ServerHttpRequestDecorator` replay |

In Servlet, `ContentCachingRequestWrapper` records bytes already read, yet **does not automatically make the request body re-readable** once a filter consumes the input stream. Evaluate your stack's wrapper/caching behavior before placing it in a security filter.

In WebFlux, `DataBufferUtils.join(body, maxByteCount)` works for **small bounded requests**, copying bytes once to compute the digest and emitting fresh buffers downstream. When the limit is exceeded, return 413 without forwarding to the handler. For streaming or huge file requests, never collect unboundedly on heap; use bounded streaming digests/spooling and a contract guaranteeing **authentication before any side effects**.

**"Zero-copy" optimizations are not automatically safe.** With pooled/Netty buffers, you must prove ownership, reference counts, and zero mutation during verification. A clear bounded copy is often simpler and safer than premature optimization that leaks buffers or corrupts signed bytes.

### 4.4. Hash Once, Reuse the Valid Result

If the contract needs a body digest to build the canonical request, compute SHA-256 **once** for the captured bytes and keep the digest scoped to the request:

~~~java
byte[] bodyHash = MessageDigest.getInstance("SHA-256")
        .digest(originalBodyBytes);
String bodyHashHex = HexFormat.of().formatHex(bodyHash);
// Use bodyHashHex when constructing the HMAC-V1 canonical request.
~~~

Do not repeat SHA-256 across three filters, interceptors, and controllers; if other components need the hash, share a controlled internal result or verify they operate on the same representation. Never use a client-sent digest **in place of** hashing the actual body: if the contract includes `Content-Digest`, the verifier must still check the digest header against the received body and bind it under HMAC.

## 5. Key Lookup: Reducing Remote I/O Within Bounds

Looking up a key by `X-Key-Id` may read a DB, Redis, secret manager, or HSM; tail latency and service quotas usually matter far more than a few Java string concatenations. Optimization techniques:

1. **Look up only one syntactically valid key ID**, never trying every secret in the system sequentially.
2. **Bounded cache** of metadata/key references (or secrets if policy allows): max size/weight, TTL, and eviction.
3. **Per-key single-flight** when a cache entry expires, preventing a thousand concurrent misses from triggering a thousand lookups.
4. **Bulkheads/concurrency limits** and timeouts on remote lookups to protect the system when the key store slows down.
5. **Short-TTL, size-capped negative cache** only for genuine `NOT_FOUND` responses—never cache timeouts as unknown keys.
6. **Invalidation/versioning** matching maximum allowed revocation lag; never allow stale keys when the store fails.

| Scenario | Mandatory Behavior |
|---|---|
| Cache hit with active key | Still check validity/revocation per policy and verify MAC on the current request |
| Cache miss, key exists | Look up from trusted origin, verify key status, then MAC |
| Key ID nonexistent | Generic 401; never reveal key status over HTTP |
| Backend lookup timeout | Fail closed, typically 503; never treat as not found |
| Key recently revoked | Stop accepting within published revocation SLA, including across cached replicas |
| Client floods random key IDs | Rate/concurrency limits, max negative entries; never bloat metrics/caches |

**Key ID is unauthenticated data.** Never use raw key IDs as metric tags due to cardinality and enumeration; never rely on self-declared `X-Tenant-Id` to grant access or mix keys across tenants. When key IDs are unique only per tenant, lookup scoping must derive from a trusted source, never unverified request claims.

### Key Rotation Must Never Be Sacrificed for Caching

During overlap, both `K1` and `K2` may remain valid per policy. Once `K1` is revoked, stale caches on one replica create a vulnerability if they continue validating signatures with `K1`'s secret. TTL bounds **staleness**, not immediate revocation. Where immediate revocation is required, enforce online state checks or reliable invalidation with explicit policies for channel outages.

**Never cache a successful `Authentication` to reuse on subsequent requests.** A matching key ID does not imply the method, URI, body, timestamp, and nonce of the next request are valid.

## 6. Nonce Replay Store: A Mandatory I/O Path

Once the MAC passes, the verifier must **atomically claim the nonce** within the authenticated key/client scope. With Redis, one option is equivalent to:

~~~text
SET hmac:nonce:<trusted-scope>:<hash(nonce)> 1 NX PX <ttl-ms>
~~~

`NX` and expiry must execute **in the same atomic operation**, never as two separate "GET then SET" commands; two concurrent requests hitting two replicas could both pass under check-then-write.

TTL must cover the **entire duration a received request can remain valid**. For instance, with a symmetric `now ± W` window, a request carrying a timestamp near the future edge can still be accepted for nearly `2W` from initial receipt; a TTL of `W` from claim time can expire too early. Set TTL from the timestamp/clock contract plus a safety margin.

**Never cache "nonce absent" in local memory.** That state mutates on every claim. Never skip the Redis round-trip just because it adds latency; doing so opens replay attacks on valid MACs. On store failures, return 503/fail closed rather than treating the check as `true`.

### Nonces and Idempotency Are Different

A payment request whose processing succeeded while the response was lost must not be retried with the exact same signature/nonce. Clients normally mint a fresh timestamp/nonce/signature for the retry; business logic uses a **separate idempotency key** to avoid creating two transactions. "Optimizing" by allowing a reused nonce when the body matches is not idempotency and breaks anti-replay guarantees.

## 7. Parallelization: Only When Preconditions Remain Intact

A common idea: run key lookup in parallel while reading the body to trim total latency.

~~~text
Sequential:
  validate input → bounded body capture/hash → lookup key → MAC → nonce → authz

Controlled overlap (only when policy allows):
  validate + enforce limits
           ├─ bounded body capture/hash ─┐
           └─ budgeted/timed-out key lookup ┤
                                            v
                                     verify MAC → nonce → authz
~~~

**Gains materialize only** when body transfer/hashing and lookup both sit on the critical path and genuinely overlap. **Costs and risks**: forged requests can trigger remote key lookups **before the body proves valid/within size**; increased concurrency can saturate connection pools/key stores and worsen p99. Consider:

- Enforcing rate limits and concurrency budgets **before starting lookup**.
- Validating client/key ID syntax so malformed inputs never trigger lookups.
- Checking `Content-Length` against policy while still enforcing **actual bytes read**, as `Content-Length` can be absent or untrusted.
- Propagating timeouts/deadlines and cancellation to reactive branches; failure on one branch should cancel the other when appropriate.
- Instrumenting key lookups to separate real lookups from cancelled requests.
- Shipping only after benchmarks prove p95/p99 improvements under realistic load.

In many systems, **sequential execution with tight bounds** is safer and more predictable than premature parallelization. Never optimize based solely on single-request speed against an idle key store.

## 8. Java 17+/Reactor Example: Keeping the Authentication Path Clear

This example assumes the WebFlux filter has already read the body **once within bounds**, restored the body for the handler, and extracted **single-valued** signed headers per contract. The logic below neither reads the body nor writes the HTTP response; it shows how to chain steps from key lookup to nonce claim **without blocking the event loop**.

~~~java
import java.time.Instant;

public record SignedRequestData(
        String method,
        String publicRawPath,
        String publicRawQuery,
        String keyId,
        String timestamp,
        String nonce,
        byte[] bodyBytes,
        byte[] receivedMac) {
    // Byte arrays are request-scoped snapshots, never mutated after signing.
}
~~~

~~~java
import org.springframework.security.core.Authentication;
import reactor.core.publisher.Mono;

public interface ActiveHmacKeyStore {
    // Returns key valid under policy; unavailable -> Mono.error(...).
    Mono<HmacKey> findActive(String keyId);
}

public interface AtomicNonceStore {
    // true = fresh claim succeeded; false = replay.
    // Store unreachable -> Mono.error(...), never default to true.
    Mono<Boolean> claimOnce(String trustedScope, String nonce, Instant expiresAt);
}

public interface HmacCrypto {
    // Computes canonical and compares MAC from bytes properly.
    // Never alters path/query/body for backend convenience.
    boolean matches(HmacKey key, SignedRequestData request);
}

public interface HmacPrincipalFactory {
    Authentication authenticated(HmacKey verifiedKey);
}
~~~

Coordinator pattern (assuming `HmacKey` holds `keyId`, `clientId`, and validity checked by the store):

~~~java
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.core.Authentication;
import reactor.core.publisher.Mono;

public final class ReactiveHmacAuthenticationService {
    private final ActiveHmacKeyStore keys;
    private final AtomicNonceStore nonces;
    private final HmacCrypto crypto;
    private final HmacPrincipalFactory principals;
    private final HmacFreshnessPolicy freshness;

    public ReactiveHmacAuthenticationService(
            ActiveHmacKeyStore keys, AtomicNonceStore nonces,
            HmacCrypto crypto, HmacPrincipalFactory principals,
            HmacFreshnessPolicy freshness) {
        this.keys = keys;
        this.nonces = nonces;
        this.crypto = crypto;
        this.principals = principals;
        this.freshness = freshness;
    }

    public Mono<Authentication> authenticate(SignedRequestData request) {
        // validateFormatAndLimits runs in the HTTP adapter before reaching here.
        // freshness must parse strictly per contract using the server clock.
        return Mono.defer(() -> {
            if (!freshness.accepts(request.timestamp())) {
                return Mono.error(new BadCredentialsException(
                        "Invalid HMAC credentials"));
            }

            return keys.findActive(request.keyId())
                    .switchIfEmpty(Mono.error(
                            new BadCredentialsException(
                                    "Invalid HMAC credentials")))
                    .flatMap(key -> {
                        if (!crypto.matches(key, request)) {
                            return Mono.error(new BadCredentialsException(
                                    "Invalid HMAC credentials"));
                        }

                        // Scope and expiry come from server/verified-key policy.
                        String scope = key.clientId() + ":" + key.keyId();
                        Instant expiry = freshness.nonceExpiry(
                                request.timestamp());

                        return nonces.claimOnce(scope, request.nonce(), expiry)
                                .flatMap(claimed -> claimed
                                        ? Mono.just(principals.authenticated(key))
                                        : Mono.error(new BadCredentialsException(
                                                "Invalid HMAC credentials")));
                    });
        });
    }
}
~~~

**This is an illustrative design, not complete production code.** `HmacKey` and `HmacFreshnessPolicy` are deliberately expressed as contracts; an implementation must add canonical normalization, key rotation, server clock, bounds, tenant isolation, atomic nonce claiming, error responses, and body replay. At the adapter layer:

- Key/nonce store errors must be **classified separately** and mapped to `AuthenticationServiceException` or equivalent to return 503; never turn them into invalid credentials (401) or ignore them.
- `HmacCrypto.matches` uses a per-request `Mac` or verified thread-safe implementation and compares MAC bytes safely (e.g., `MessageDigest.isEqual`).
- Only verified `Authentication` objects carrying server-side authorities enter Spring Security; **authorization** verifies scope, tenant, and resource afterward.
- In WebFlux, filters continue the chain via publishers and `ReactiveSecurityContextHolder`—never call `block()` or `subscribe()` manually. In Spring MVC, filters/managers use the appropriate API and prevent controllers from running on errors.

### 8.1. Avoid Turning `onErrorResume` into a Bypass

Wrong:

~~~java
// NEVER DO THIS: let the request pass when Redis fails.
return nonces.claimOnce(scope, nonce, expiry)
        .onErrorReturn(true);
~~~

Policy-correct:

~~~java
return nonces.claimOnce(scope, nonce, expiry)
        .onErrorMap(error -> new AuthenticationServiceException(
                "Nonce store unavailable", error));
~~~

If `false` because the nonce already exists, return a credential/replay error per contract; if the store emits an exception, return an infrastructure error and halt. Never pass an `AuthenticationServiceException` originating from the nonce store down into normal credential-error handling.

## 9. Optimizing Inside the Spring Security Filter Chain

**Protect only the right routes:** configure `SecurityFilterChain` / `SecurityWebFilterChain` with explicit matchers. Every route requiring HMAC must pass through the verifier; never move routes to `permitAll` or skip filters before verifying mappings just to trim latency.

**Filter ordering:** place authentication early enough before controllers run, yet late enough that required request components exist per contract. Never read the body across multiple filters. Authentication failure must halt the chain; only authentication success populates the principal into the appropriate `SecurityContext`.

**Separate authentication from authorization:** you can reuse client ID/authority data verified from the key record, yet never skip endpoint/resource permission checks. Return 401 for bad credentials; 403 for authenticated principals lacking permissions.

**Prevent double registration:** in WebFlux, avoid registering the same custom `WebFilter` globally and also adding it to `SecurityWebFilterChain`. In Servlet, explicitly control filter registration and Spring Security filter ownership so HMAC never runs twice.

**Never reuse `Authentication` across requests just because key IDs match.** Each new request has its own method/URI/body/timestamp/nonce requiring independent HMAC verification. Caching policy data is distinct from caching credential verification results.

## 10. Measure Performance with Metrics and Tracing, Never Guess

### 10.1. Useful Spans and Timers

| Metric / Span | What It Measures | Notes |
|---|---|---|
| `hmac_request_auth_duration` | Time from start to authn decision | Split accepted/rejected/unavailable |
| `hmac_body_capture_duration` | Bounded payload capture/hash time | Pair with controlled body size buckets |
| `hmac_key_lookup_duration` | Cache + remote key resolution | Outcomes hit/miss/found/not_found/error |
| `hmac_crypto_duration` | Canonical/hash/MAC if decomposed | Never log canonical bytes or secrets |
| `hmac_nonce_claim_duration` | Atomic claim on the store | Record rejected/replay/unavailable |
| `hmac_authorization_duration` | Policy/resource ownership post-authn | Never merge with "bad MAC" |
| `http_server_requests` | Total request latency, status, route | By route template, never raw URI |

For HMAC requests, **body hashing** time may sit inside body capture or the crypto timer; document exact boundaries so one operation is never double-counted. Custom metrics may sit in Spring filters, HTTP clients, Redis/database drivers, or Micrometer observations; avoid double-instrumenting a dependency.

**Never use** `X-Key-Id`, `X-Nonce`, signatures, body hashes, raw paths/queries, request IDs, or client IPs as metric labels. They have high cardinality, can leak sensitive data, or can be attacker-controlled before authentication. Use server-side route IDs/templates and bounded outcome/reason enums.

### 10.2. Micrometer Timer Example with Reactor

Wrapper timing key lookup subscriptions:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;
import reactor.core.publisher.Mono;

public final class KeyLookupTimer {
    private final MeterRegistry registry;
    private final ActiveHmacKeyStore delegate;

    public KeyLookupTimer(
            MeterRegistry registry, ActiveHmacKeyStore delegate) {
        this.registry = registry;
        this.delegate = delegate;
    }

    public Mono<HmacKey> findActive(String keyId) {
        return Mono.defer(() -> {
            long start = System.nanoTime();
            return delegate.findActive(keyId)
                    .doFinally(signal -> Timer.builder("hmac.key.lookup.duration")
                            .tag("phase", "repository")
                            .tag("signal", switch (signal) {
                                case ON_COMPLETE -> "complete";
                                case ON_ERROR -> "error";
                                case CANCEL -> "cancel";
                                default -> "other";
                            })
                            .register(registry)
                            .record(System.nanoTime() - start,
                                    TimeUnit.NANOSECONDS));
        });
    }
}
~~~

`ON_COMPLETE` here indicates only that the publisher **completed**, without distinguishing found from not-found; if that distinction is needed, track `doOnNext`/`switchIfEmpty` in controlled state. `doFinally` runs on completion or cancellation; when an operator is resubscribed via `retry`, each subscription records a measurement. That fits a **repository attempt** metric, which differs from a **per-HTTP-request** metric. Document the denominator before building dashboards.

### 10.3. Reading Dashboards Effectively

A solid dashboard tracks:

- Full-request p50/p95/p99 and authentication p95/p99, grouped by route template.
- Key cache hit ratio, remote lookup QPS, timeouts, evictions, and in-flight calls.
- Nonce store p95/p99, replay rejections, and unavailable rate.
- CPU/GC/memory/Netty event-loop or Servlet thread-pool saturation.
- 401/403/413/429/503 counts by controlled internal reason.
- Deployments, proxy route mapping changes, key rotations/revocations, and before/after baselines.

Never conclude key lookup is the bottleneck merely because request p99 is high if histograms show requests waiting in gateway queues or body reads. Likewise, a high cache hit ratio does not prove the cache handles revocation safely.

## 11. Realistic Benchmarks and Fault Injection

### 11.1. Methodology

To compare two versions, hold constant:

- Identical HMAC contract, algorithm/encoding, body sizes, signed headers, and gateway path.
- Identical replica counts, backend key/nonce stores, TLS, network latency, and connection pools.
- Identical hot/cold key distribution, nonexistent key rate, timestamp/nonce validity, and rejection rate.
- Identical concurrency, ramp-up, duration, CPU/memory limits, timeouts, and retry policies.
- Warm up JIT/caches, then observe TTL expiry, cache miss spikes, and key rotations—not just while caches remain warm.

**Never present synthetic numbers as real benchmarks.** State a hypothesis—e.g., "a bounded cache cuts lookup p99 but may raise stale-key risk"—measure before and after, and record both security limits and runtime environment.

### 11.2. Mandatory Test Matrix

| Workload / Failure | Correctness Requirement | Metrics to Measure |
|---|---|---|
| Valid request, small body | 2xx/201 per API, exactly one side effect | Total p95/p99, auth latency |
| Valid request, near-limit body | Body intact, exact byte signing | Body memory/copies, GC, throughput |
| Over-limit body | 413, no unbounded read/buffering | Memory, early reject latency |
| Hot key, warm cache | HMAC still verified **every request** | Cache hits, key lookup p99 |
| Cold key, cache miss | No skipped verification | Remote lookup p95/p99, in-flight |
| Random nonexistent key IDs | 401, does not exhaust key store/cache | Backend QPS, 429, max entries |
| Hot key TTL expires simultaneously | No unbounded stampede | In-flight lookups, single-flight hits |
| Key rotation K1→K2 | Accepts valid keys per policy | Refresh latency, cache invalidations |
| Key revoked under heavy load | All replicas reject per policy | Revocation staleness, reject rate |
| Key store timeout/down | Fail closed, 503, zero side effects | Circuit/bulkhead, timeout rate |
| Nonce store down | Fail closed, 503 | Availability/error rate |
| Same nonce replayed at two replicas | At most one claim succeeds | Nonce contention and latency |
| Expired or future timestamp | 401; no authentication granted | Early reject latency |
| Proxy rewrites path/query/body outside contract | Signature fails, no business execution | HMAC failures, gateway mapping |
| Valid HMAC, wrong authority | 403, zero side effects | Authz latency and status |
| Client retry with fresh nonce, old idempotency key | Does not create two transactions | Idempotency success |

Fault injection tests must verify **side-effect boundaries**: check not only HTTP status, but also DB writes, emitted events, downstream calls, and audits. If a filter returns 401 while the controller still executes, that is a critical flaw regardless of how low latency looks.

### 11.3. Optimization Priority Order

Suggested order, adjusted per profiling:

1. **Correct and observable:** canonical contract/test vectors, anti-replay, key revocation, authentication/authorization, end-to-end metrics.
2. **Cheap bounded input rejection:** route matchers, format, header/body sizes, rate/concurrency limits.
3. **Eliminate duplicate work:** single body capture/hash, no parse/re-serialization, no double-running filters.
4. **Cut genuine remote I/O:** policy-compliant key caching/invalidation, single-flight, pools, and timeouts; keep nonces atomic.
5. **Tune concurrency:** backpressure, bulkheads, connection limits, event-loop/Servlet thread pools.
6. **Consider overlap/pipelining:** only when safe against untrusted inputs and proven beneficial by benchmarks.
7. **Micro-optimizations:** object allocations, buffer copies, canonical string building, or crypto providers when profiling justifies them.

This ordering prevents "optimizing" a few Java allocations while p99 is dominated by remote key lookups or nonce claims.

## 12. Pre-Production Design Checklist

- [ ] Canonical request contract is versioned: method, public path/query, signed headers, body representation, timestamp/nonce, encoding, and algorithm.
- [ ] Gateway/reverse proxy never corrupts signed bytes/URIs; all forwarded original-target metadata comes from a trusted hop.
- [ ] Early checks enforce header/route/body bounds without deriving identity from unauthenticated key IDs.
- [ ] Body hash/capture handles one bounded representation; Servlet/WebFlux downstreams still read needed body bytes.
- [ ] Key lookup enforces timeouts, concurrency budgets, bounded caching, and clear revocation/invalidation policies.
- [ ] Cache hits still compute and compare MAC on the **current request**, never reusing prior authentications.
- [ ] Timestamp checks use a trusted clock; atomic nonce claims run after valid MAC with TTL covering the replay window.
- [ ] Key rotation, tenant isolation, and revocation verified across all replicas; stale keys never create bypasses.
- [ ] Key/nonce store outages fail closed; 401/403/413/429/503 follow documented semantics.
- [ ] Authorization still verifies authority/resource ownership before business logic.
- [ ] Metrics/tracing reflect true request boundaries without high-cardinality or secret tags.
- [ ] Load tests cover warm/cold caches, stampedes, unknown IDs, large bodies, concurrent replays, proxy rewrites, and fault injection.
- [ ] Parallelism/zero-copy optimizations used only after benchmarks prove benefit and tests prove buffer/cancellation safety.
- [ ] Zero logging of secrets, full signatures, nonces, or raw bodies; failures emit controlled generic reasons.

## 13. Conclusion

Optimizing the HMAC path does not mean finding ways to "strip out security filters," but rather **removing redundant work and unnecessary round-trips while keeping every mandatory check intact**. The biggest gains usually come from bounding bodies, cutting key-lookup misses, capping concurrency, and measuring the real bottleneck; sometimes fixing a single proxy rewrite or double filter solves the problem outright.

A system is well optimized when **latency and throughput show measurable gains** while every invariant holds: intact canonical requests, per-request MAC checks, atomic anti-replay nonces, policy-compliant key rotation/revocation, independent authorization, and **fail-closed** handling of unverifiable errors. That matters far more than a pretty p99 paired with a security bypass.
