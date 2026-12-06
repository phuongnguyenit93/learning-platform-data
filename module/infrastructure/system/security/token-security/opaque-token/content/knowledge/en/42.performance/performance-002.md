# Request Validation Latency

**Chapter:** Performance  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

An API might return data from a database in 8 ms yet take 80–200 ms, or even longer, to return the full request. The cause does not necessarily lie in business logic: when using an **OAuth 2.0 opaque access token**, the Resource Server (RS) typically must send an HTTP **token introspection** request to the Authorization Server (AS) to find out whether the credential is still `active`, which audience it was issued for, what scopes it carries, and whether it has expired or been revoked. **The latency of the authentication step sits on the critical path** if the business request must wait for the introspection result before accessing data.

The issue is not simply "opaque is slower than JWT" or "caching will eliminate all latency." Actual latency depends on AS–RS topology, connection pooling/TLS, AS token-store lookups, Gateway hop count, cache hit rate, queueing under load, timeouts, retries, authorization, distinct token cardinality, and **security freshness requirements**. A change that makes p50 look better can still make **p99** worse or extend the window during which a revoked token continues to be accepted.

**This lesson** focuses on understanding, measuring, modeling, and optimizing **request authentication latency** using opaque access tokens within a Spring Security and OAuth 2.0 architecture. Learners will know how to build a latency budget, read histograms/p50/p95/p99, calculate AS load with cache hit ratio and Little's Law, design timeouts/deadlines/circuit breakers, and run performance tests **without compromising the fail-closed principle**.

> **Assumptions:** Spring Security Servlet Resource Server, OAuth 2.0 Token Introspection per **RFC 7662**, Java 17+, and compatible versions of Spring Boot/Spring Security examples. All ms/RPS/TTL numbers below are labeled **illustrative assumptions**, not measured values or standard defaults. `active:true` from the AS is only an authentication condition; the RS must still check `aud`, `scope`, `iss`/tenant, expiration, and object permissions per the application profile.

## 1. What Is Request Validation Latency?

A protected API request can be divided into phases:

1. **Client/Gateway routing:** TLS, ingress, request forwarding, rate limiting at the Edge.
2. **Bearer extraction:** Spring Security locates `Authorization: Bearer` and checks syntax.
3. **Token verification:** HTTP introspection to the AS or a permitted cache lookup.
4. **Principal mapping:** converting the introspection response into `OAuth2AuthenticatedPrincipal`/authorities.
5. **Resource authorization:** checking scope/audience/issuer/tenant/owner and HTTP method.
6. **Business processing:** database, domain logic, downstream API calls.
7. **Response transfer:** serialization, network return, Gateway/Client.

**Authentication latency** is the time spent deciding whether the identity/credential is valid. **Authorization latency** is the permission check after authentication. **End-to-end request latency** includes both alongside business logic and network transit.

### Separating Three Types of SLOs

| SLO | Start/end points | Meaning |
|---|---|---|
| **AS introspection latency** | Before HTTP `POST /introspect` → response received/parsed. | Cost of remote token verification. |
| **RS authentication latency** | Bearer extraction → authentication created or rejected. | Includes introspection/cache and principal conversion. |
| **User-visible API latency** | Client starts request → receives response per measurement setup. | Includes Gateway, security, business, serialization, network; depends on vantage point. |

Do not use a single `/introspect` histogram to conclude that the **entire API** is fast or slow, and do not blame all API slowness on OAuth.

## 2. Critical Path Flow of Opaque-Token Authentication

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant G as API Gateway
    participant R as Spring Resource Server
    participant A as Authorization Server
    participant D as Orders Database
    C->>G: GET /orders/42 + Bearer A
    G->>R: Forward protected request
    R->>R: BearerTokenAuthenticationFilter parses header
    R->>A: POST /introspect token=A + RS credential
    Note over R,A: Network + queue + AS token lookup on critical path
    A-->>R: HTTP 200 active=true + scope/aud/exp
    R->>R: Map principal and validate policy
    R->>D: SELECT order WHERE tenant and owner match
    D-->>R: Authorized row
    R-->>G: HTTP 200
    G-->>C: Response
```

A delayed AS response will **hold the request in the authentication phase**, before reaching the protected Controller. This is **security-correct**, but makes AS cost directly affect the API user experience.

### Two Processing Paths to Measure Separately

```text
Cold / cache miss:
    HTTP request
      -> Bearer parsing
      -> remote AS introspection
      -> principal / authorization
      -> business
      -> response

Warm / permitted positive cache hit:
    HTTP request
      -> Bearer parsing
      -> cache lookup
      -> verify cache freshness + security policy
      -> principal / authorization
      -> business
      -> response
```

An API without caching enabled will **typically introspect every bearer request** under common Spring Security defaults. **Do not assume `opaqueToken()` includes a positive cache**; if caching lives in a custom introspector, Gateway, or AS, measure that exact layer.

## 3. Additive Component Latency Model

For a sequentially processed request, use an illustrative model:

\[
L_{\text{request}} =
L_{\text{gateway}} +
L_{\text{bearer}} +
L_{\text{authn}} +
L_{\text{authz}} +
L_{\text{business}} +
L_{\text{response}}
\]

If authentication uses remote introspection:

\[
L_{\text{authn}} =
L_{\text{cache lookup}} +
I_{\text{miss}}\cdot L_{\text{introspect}} +
L_{\text{principal mapping}}
\]

Where:

- \(I_{\text{miss}}\) is the indicator 1 on a cache miss requiring remote introspection, and 0 on a permitted cache hit.
- \(L_{\text{introspect}}\) includes request scheduling, pool acquisition, DNS when needed, connect/TLS when needed, write/read, AS processing, and response parsing.
- The quantities above are **latencies for one specific request**, not sums of statistical p99s.

### Beware of Concurrency

If the application runs independent tasks in parallel **after authentication has succeeded**, the parallel portion's latency can be close to `max(L1,L2)` rather than the sum. However, **do not run protected business operations in parallel before having trustworthy authentication/authorization** just to shave latency.

### Why Not Add Component p99s?

`p99(A+B)` does **not equal** `p99(A)+p99(B)` in general. Correlation, request mix, and individual component tails make summing quantiles invalid.

**Correct:** use per-request traces or collect the actual total distribution, then compute quantiles across the full pipeline samples. A "stage-by-stage latency budget" table is an **engineering allocation**, not an exact probability formula for total p99.

## 4. Latency Budget Example for an Orders API

Suppose a normal **cold-path** request observed via trace:

| Stage | Assumed time |
|---|---:|
| Gateway request handling | 5 ms |
| Parse Bearer/header | 1 ms |
| Pool acquire + HTTP introspection to AS | 48 ms |
| Map principal, check issuer/audience/scope | 2 ms |
| Domain/owner authorization | 4 ms |
| Database + business | 16 ms |
| Response serialization/network to gateway | 5 ms |
| **Total illustrative trace** | **81 ms** |

If the AS call jumps from 48 ms to 300 ms, the exact same simple trace becomes **333 ms**, even though the database did not change.

### Setting SLOs

For example, product sets **p95 API latency ≤200 ms** at the Gateway. You cannot simply demand 200 ms AS p95 because the API still has business logic and network overhead. You might set a **target authn budget** of 60 ms on the cold path and a 100 ms deadline for introspection, but:

- These are **illustrative targets/limits**; you must measure actual p95/p99.
- Depending on topology, cross-region RTT may make the target impossible.
- A 100 ms hard timeout will cause false denials when AS p99 exceeds 100 ms.
- Stretching timeouts too long ties up RS threads/connection pools when the AS is slow.

**Optimization is a balancing problem across latency, availability, capacity, and token revocation freshness**, not cutting every timeout down to 5 ms.

## 5. P50, p95, p99, and Tail Latency

If 100,000 request latencies are collected over a measurement window:

- **p50 = 20 ms**: roughly 50% of requests have latency ≤20 ms.
- **p95 = 120 ms**: roughly 95% of requests have latency ≤120 ms.
- **p99 = 420 ms**: roughly 99% of requests have latency ≤420 ms.
- **p99.9 = 900 ms**: roughly 99.9% of requests have latency ≤900 ms.

These figures are merely a **distribution example**, not benchmarks for OAuth or Spring Security.

### Why Is p99 Often More Important Than Average?

Authentication depends on an additional remote service. Some requests encounter:

- Connection acquisition queueing;
- Overloaded AS replicas;
- TLS/DNS refreshes or network retransmissions;
- Cache misses coinciding with traffic bursts;
- GC stop-the-world pauses or DB locks at the AS;
- Retry/backoff multiplying authn latency several times above normal.

A 30 ms mean can still accompany a 700 ms p99, leaving a slice of users seeing the API "occasionally hang."

### Why Not Optimize Only p50?

A positive cache can drop 90% of requests from 50 ms to 1 ms while the 10% cache misses still take 500 ms when the AS is overloaded. p50 looks far better yet p99 **does not improve**, and sometimes worsens due to cache refresh bursts.

**You must measure quantiles separately for cache hit/miss, active/inactive, issuer/tenant, and overall requests**, not just one global average.

## 6. Mixture Percentiles for Cache Hits and Misses

Suppose a request has two latency distributions:

```text
Cache hit:
    latency around 2 ms

Cache miss + introspection:
    latency around 120 ms

Traffic:
    94% cache hit
    6% cache miss
```

In a **fixed-value model just for easy math**: 94% of requests ~2ms, 6% ~120ms. Therefore:

- p50 ~2ms, since the majority are very fast;
- p95 ~120ms, since the 5% tail already reaches the miss group;
- p99 ~120ms.

At a 99.5% hit rate, p99 may sit in the hit group **under an ideal model**, yet p99.9 still belongs to the miss group.

### Statistical Trap

Do not compute:

\[
p99_{\text{total}} \stackrel{\text{wrong}}{=}
h\cdot p99_{\text{hit}}+(1-h)\cdot p99_{\text{miss}}
\]

The quantile of a **mixture distribution** must be derived from the CDF/histogram or samples:

\[
F_{\text{mix}}(t)=hF_{\text{hit}}(t)+(1-h)F_{\text{miss}}(t)
\]

where \(h\) is the hit ratio. **The quantile is the smallest value t such that `F_mix(t) ≥ q`**, not the weighted average of the two groups' quantiles.

### Why Separate Histograms?

If an API looks fast overall yet requests with low-reuse tokens are consistently slow, global reporting hides **fairness** across user classes. Measure cache hit/miss, AS cluster, and route class using low-cardinality labels to pinpoint the true tail source.

## 7. Opaque Token vs. JWT: Where Does Latency Differ?

| Factor | Opaque + remote introspection | Locally self-verified JWT |
|---|---|---|
| Typical auth path | RS→AS HTTP call or fresh cache. | Parse token, verify signature/key, validate claims at RS. |
| Runtime network cost | Present on cache miss; AS can become a bottleneck. | Usually not needed per request if JWK is cached, though JWKS refresh/miss still uses network. |
| Revocation freshness | Can query AS frequently, though cache/replica lag still adds delay. | Usually hard to revoke immediately with local-only verification; needs extra state/revocation layer. |
| CPU at RS | Principal parsing, HTTP stack/cache, policy. | Cryptographic verification + claim checks. |
| Privacy/metadata | Token string does not reveal claims directly; introspection response still holds PII to protect. | JWT payload is usually readable to token holders; encrypted JWT is a different profile. |
| Failure dependency | AS introspection availability affects auth on every miss. | JWKS/key management and local clock/policy still have failure modes. |

**Do not assume JWT is fast by default and opaque is slow by default.** If an opaque token gets 99% positive cache hits while JWT verification uses expensive algorithms/scarce CPU, the comparison depends on workload. Moreover, a system can send a **JWT-format access token through introspection**, so token format alone does not dictate verification strategy.

### Fair Benchmarking

Compare under identical:

- Traffic RPS and concurrency;
- API routes/authorization policies;
- Client token reuse distribution;
- AS/JWK warm state and key rotation;
- TLS and network location;
- Revocation consistency requirements;
- System under the same CPU/GC/memory/AS load budgets.

Do not benchmark cold-start local JWT vs. warm-cache opaque and conclude which format is superior.

## 8. Estimating Introspection Load and AS QPS

In a steady workload, without coalescing/retries and with each cache-miss request calling the AS once:

\[
QPS_{\text{AS}} \approx RPS_{\text{RS}}\cdot(1-h)
\]

Where \(h\) is the **cache hit ratio by requests**, not by unique tokens.

### Illustrative Example

```text
Incoming traffic RPS = 8,000 requests/second

No cache (hit=0%):
    AS introspection QPS ~ 8,000

Hit 90%:
    AS introspection QPS ~ 800

Hit 98%:
    AS introspection QPS ~ 160
```

### With Retries

An approximate engineering formula:

\[
QPS_{\text{AS attempts}}
\approx RPS_{\text{RS}}\cdot(1-h)
\cdot E[N_{\text{attempts per miss}}]
\]

For example, 90% hit rate, 8,000 RPS, and an average of 1.15 attempts per miss ⇒ **920 AS attempts/s**. This is an **expectation-based estimate**; traffic can burst, deadlines/circuits can block retries, and an AS call can be shared via single-flight. Measure actual attempts.

### Understanding Formula Limitations

- Each request might call the AS multiple times if misimplemented, which must be eliminated.
- Some requests lack a bearer token: rejected before the AS, not part of the introspected set.
- Token cache hit ratios vary by route/user/tenant.
- Cache TTLs can expire simultaneously causing a **thundering herd**; average QPS does not describe peaks.
- The AS may rate-limit by RS credentials or tenant rather than aggregate QPS.

**Raising hit rate from 90% to 98% lowers theoretical QPS from 800 to 160**, but is only safe if cache freshness/revocation policies allow it. Never raise TTL indefinitely just to hit an attractive number.

## 9. Little's Law and In-Flight HTTP Calls

**Little's Law** in a stable system:

\[
L = \lambda W
\]

where:

- \(L\): average number of operations in the system/waiting;
- \(\lambda\): average throughput in operations/s;
- \(W\): average time an operation spends in the system (seconds).

### AS Connection Concurrency Example

Suppose the AS handles **800 introspection calls/s** and each call averages **80ms**:

\[
L \approx 800 \times 0.08 = 64
\]

Roughly **64 in-flight calls** on average across this measured path. If AS latency rises to **300ms** before throughput drops:

\[
L \approx 800 \times 0.30 = 240
\]

The RS may have to sustain ~240 concurrent calls while the connection pool only has 100 slots: adding **queueing** and blowing up p99.

### Beware of Measurement Scope

If \(W\) includes queue time, \(L\) is the count across the **entire measured system** (queued + executing), not just active network sockets. If only counting AS service time, \(L\) approximates in-flight AS calls; define the boundary clearly before sizing pools.

**Do not use `L=λW` as a reason to set pool size to exactly 64**. Sizing also needs headroom for bursts/p99, tenant isolation, CPU/network/AS capacity, and backpressure. A larger pool does not make things faster if the AS is already saturated.

## 10. Tail Amplification with Multiple Remote Dependencies

Suppose after authentication, an API calls three other services. If each independent hop has a 1% probability of being "abnormally slow," the probability that **at least one hop is slow** across four remote calls is approximately:

\[
P(\text{at least one slow})
=1-(1-0.01)^4
\approx 3.94\%
\]

This is an illustrative calculation **assuming independence and equal 1% probability**. Correlated outages, shared networks, and shared AS/caches can make the risk larger or different.

### Implications for Opaque Tokens

Introspection is **another remote dependency on the critical path**, capable of noticeably degrading overall API p95/p99. When adding Service-to-Service calls or a Gateway with its own introspection, measure whether tokens are verified:

- Once at the Gateway with the backend receiving trusted proof per contract?
- Independently by each RS introspecting every incoming bearer?
- By a downstream RS re-introspecting a forwarded token?
- Via token exchange for a different audience?

**Do not skip downstream token checks just to drop a hop** without authenticated gateway assertions, proper audience/issuer/tenant checks, and object authorization. Architectural optimization must preserve trust boundaries.

## 11. Caching Trade-Offs Under RFC 7662

**RFC 7662, Section 4** allows a Resource Server to consider **caching introspection responses** to reduce load and improve performance, while warning that token information can become **stale** when revoked/invalidated. If the response includes `exp`, it must not be cached past that timestamp.

### Key Decision

```text
Short/no caching:
    + token state fresher
    + revocation observed sooner
    - AS QPS higher
    - per-request network latency higher

Longer caching:
    + AS QPS lower
    + warm path faster
    - token revoked may remain accepted until cache expiry
    - principal metadata may become stale
    - cache invalidation/tenant isolation harder
```

### Do Not Confuse "Active Token" with "Permanent Permission"

Even an `active:true` response with full `scope`/`aud`/`sub` is still only a **snapshot** from the AS at introspection time. The AS can revoke, a user can be suspended, a tenant can be disabled, or object-level policies can change.

**Do not cache per-object authorization decisions under the same introspection TTL** if domain permissions change faster and there is no invalidation contract.

## 12. Positive TTL Must Be Bounded by `exp` and the Revoke SLA

An illustrative positive cache policy:

\[
TTL_{\text{positive}} =
\min(
TTL_{\text{configured}},
TTL_{\text{AS allowed}},
T_{\text{exp}}-T_{\text{now}}-\delta,
W_{\text{revocation}}
)
\]

Here:

- `TTL_configured`: the RS cache cap by data class, e.g., 10 seconds.
- `TTL_AS allowed`: the limit permitted by the AS/introspection endpoint (per response directives/contract).
- `exp-now`: remaining token lifetime if `exp` is present.
- `δ`: safety margin for clock skew/scheduling per policy.
- `W_revocation`: maximum acceptable revocation observation delay.

If `Cache-Control: no-store` is present or caching is disallowed by the AS, **do not cache the response or derived principal against policy**. If `exp` is missing while the application profile requires expiration, **fail closed**; if another AS contract allows positive caching without `exp`, there must be a separate freshness/TTL contract rather than inventing `exp=now+3600`.

### TTL Calculation Example

```text
Local TTL cap:                   20 s
AS permitted cap:               30 s
Token expires in:               15 s
Safety margin:                   2 s
Revocation freshness budget:    5 s

TTL = min(20,30,15-2,5) = 5 s
```

For a token with only **3 seconds** of lifetime remaining and a 2-second safety margin, the expiration limit leaves 1 second. You must not use a 20-second cache TTL merely because `Caffeine.expireAfterWrite(20s)` was configured.

### A Small TTL Does Not Automatically Guarantee the Revoke SLA

If AS replicas propagate revocations 4 seconds late and the RS cache TTL is 5 seconds, a revocation can become visible **later than 5 seconds** depending on timeline and replica behavior. You must sum **end-to-end revoke→deny**, including:

```text
AS revoke commit
  + AS replica propagation
  + RS positive-cache freshness window
  + delayed in-flight introspection responses / invalidation races
  + downstream authorization/session caches
```

TTL is **one** parameter in a revocation SLA, not sufficient proof by itself.

## 13. Local Cache vs. Redis: How Does Latency Differ?

| Model | Hot-path overhead | Strengths | Risks/trade-offs |
|---|---|---|---|
| **No cache** | Remote AS HTTP on every request. | Fresh state; low caching complexity. | High AS load; p99 depends on network. |
| **In-memory per RS (Caffeine...)** | Local lookup is typically very fast. | No Redis network hop; simple for a single node. | Fragmented across replicas; each node warms cold; memory constraints. |
| **Redis/shared cache** | Network + serialization + pool/queue. | Shared across RS nodes per policy; reduces cold misses. | Redis becomes a dependency; ACL/TTL/isolation; stale data/cross-tenant risk. |
| **Gateway-scoped cache** | Gateway hit avoids AS call at Edge. | Cuts repeated auth at ingress. | Downstream still needs provenance/trust/authorization; gateway bypass risk. |
| **AS-side token-state cache** | RS still makes remote call, AS lookup is faster. | Cuts AS DB cost without changing RS semantics. | RS→AS RTT remains; AS replica/consistency issues. |

### When Can Redis Be Slower?

When RS and AS sit in the same high-speed network zone, a Redis network lookup can add several ms if the Redis cluster is slow, whereas per-RS local caching takes only microseconds in illustrative benchmarks. However, **do not treat those microseconds as a guarantee**—measure.

### Measure Cache Operation Latency Too

```text
auth.cache.lookup.duration
auth.cache.hit.ratio
auth.cache.entry.size
auth.cache.evictions
auth.cache.write.errors
auth.cache.pool.acquire.wait
auth.cache.tenant.namespace
```

These names are **application-defined example metrics**, not Spring/Micrometer defaults. The `tenant.namespace` label needs bounded values, not unbounded IDs.

## 14. Only Security-Correct Cache Keys Truly Help Performance

If an RS caches principals by raw token:

```text
BAD cache key:
    "opa-secret-access-token-value"
```

It can expose bearer credentials via Redis key dumps, traces/logs, or dashboards. Furthermore, keying solely on the token risks reusing metadata across a different AS/RS/audience.

### Recommended Namespace

```text
HMAC-SHA256(
    internal_cache_key_secret,
    length_prefixed_encode(
        trusted_AS_id,
        issuer_id,
        tenant_policy_id,
        RS_introspection_client_id,
        expected_audience,
        validation_policy_version,
        raw_access_token
    )
)
```

**Do not hash tokens with plain SHA-256 and assume that is enough** if the threat model includes low-entropy token brute-force risks; HMAC also prevents key lookups from publishing token digests correlatable across systems. **Never log the key secret** or place the digest into metric labels.

### Performance Benefits

Proper namespacing lets the cache achieve **valid hits** instead of:

- A positive result from issuer A getting rejected late by RS B;
- A negative result from AS A causing false denials on tenant B;
- Metadata verified by a high-privilege RS caller being reused at a low-privilege caller;
- Policy-version cache invalidation failing to purge the right scope cleanly.

**A hit in the wrong namespace is not an optimization win**: it is a potential authorization bug.

## 15. Negative Caching: Saves QPS but Easily Causes False Denials

The AS returns:

```json
{"active": false}
```

An RS may consider brief negative caching to defend against token guessing and repeated invalid requests, **only if the AS/policy permits it**. However:

- `active:false` may happen because a newly issued token has not replicated to an AS replica yet;
- It may occur because the RS caller lacks permission to see the token;
- It may be due to revocation, expiry, or unknown token;
- It may differ across issuers/RS identities.

### Do Not Cache These Errors as `active:false`

```text
AS HTTP 401 (RS credentials wrong)
AS HTTP 429 (rate limited)
AS HTTP 503 / 504 (unavailable)
AS timeout / DNS / TLS failure
Malformed response or missing "active" Boolean
Local audience/tenant/owner authorization denial
```

**Use error classification:** AS inactive is different from dependency unavailable. An AS outage recorded into negative cache for 60 seconds can cause users to receive bogus 401s after the AS recovers, while increasing AS load via Client refresh/login storms.

### Token Guessing Overflowing the Cache

An attacker can send millions of distinct random token strings. Per-token negative caching in that scenario yields almost **no hits** while consuming RAM and HMAC/serialization CPU. Put in place:

- Admission/rate limiting before the remote AS;
- Cache maximumSize/TTL;
- Per-client/tenant quotas keyed by trusted identity/trust;
- Unique-token cardinality monitoring **without logging raw tokens**;
- Never retry `active:false`.

## 16. Single-Flight Reduces Request Amplification on Cache Misses

Suppose the cache TTL just expired for a token used concurrently by many workers:

```text
At T=0:
    200 requests use token A
    no positive cache entry

Without coalescing:
    200 RS→AS POSTs for the same token/context

With single-flight:
    1 logical in-flight introspection for token A/context
    200 waiters reuse one verified result, then each authorizes its own request
```

### Invariants That Must Hold

1. Coalesce by **HMAC key containing AS/issuer/RS/tenant/audience/policy context**.
2. An AS `active:false` result completes the group—do not retry to "find active."
3. Waiters have **their own deadlines** and can cancel waiting; leader lifecycle must be bounded.
4. On AS timeout, **do not synthesize a positive or negative result**.
5. Each request still checks **DPoP/mTLS sender proofs, object authorization, and client context** individually.
6. The in-flight entry must be **evicted/cleaned up** even on exceptions/cancellations.
7. Never use one global lock for all tokens that queues the entire RS.

### Benchmark to Run

Measure the same 200-requests/same-token workload with a cold cache:

| Metric | Without single-flight | With single-flight |
|---|---|---|
| AS HTTP calls | Potentially ~200 | Potentially ~1 |
| Per-request waiting | AS load / pool queue rises | Waiters share one leader |
| Security checks | 200 requests | Still 200 request policies |
| Failure propagation | 200 potential errors | One shared failure; avoids retry stampede |

**These values are ideal cases**, depending on distribution, arrival timing, multi-node RS scaling, and cache topology. Across multiple instances, local single-flight **does not coalesce across nodes**; evaluate distributed coordination very carefully since it adds complexity/dependencies and can be slower.

## 17. Connection Reuse, TLS, and HTTP Pooling

Remote introspection latency often spikes when **each request opens a new TCP/TLS connection**:

```text
Cold connection:
    DNS resolution (when needed)
      + TCP connect
      + TLS handshake
      + HTTP write
      + AS work
      + HTTP read

Reused keep-alive connection:
    pool acquire
      + HTTP write
      + AS work
      + HTTP read
```

### Safe Optimizations

- Reuse the HTTP client/connection pool instead of constructing an instance per `introspect(...)`.
- Enable keep-alive per AS/load balancer contracts.
- Tune pool **max connections, per-route limits, max idle time, eviction, and acquire timeout** from real metrics.
- Use sensible DNS TTL/service discovery, avoiding pinning AS IPs across rolling updates.
- Ensure certificate/hostname validation and SNI are correct; **do not disable TLS because handshakes look slow**.
- If using RS→AS mTLS, optimize session reuse/certificate rotation lifecycles rather than removing client authentication.

### Connection Pools Do Not Solve AS Overload

If the AS handles at most 500 requests/s and the RS sends 5,000/s, raising the pool from 100→2,000 may simply **push the queue onto the AS**, worsening p99. You need rate limits/backpressure, horizontal AS capacity, and permitted cache freshness—not just more sockets.

### Look at the Histogram

Measure separately:

```text
introspection.http.pool_acquire_ms
introspection.http.connect_ms
introspection.http.tls_handshake_ms
introspection.http.time_to_first_byte_ms
introspection.http.read_body_ms
introspection.total_ms
```

Not every HTTP client exposes these spans out of the box; use transport/library telemetry or bounded custom instrumentation. **Do not log HTTP bodies containing tokens** to capture timing.

## 18. Timeout Budgets and Authentication Deadlines

A protected API request **cannot wait on the AS forever**. Set:

- **Connection timeout:** caps TCP/TLS establishment per transport semantics.
- **Read/response timeout:** caps waiting for data from the AS.
- **Pool acquisition timeout:** caps waiting for a connection slot.
- **Total authentication deadline:** caps the entire operation, including queue/DNS/connect/TLS/read/retries/backoff.
- **Caller deadline:** request limit supplied by Gateway/Client; the RS must reserve remaining time for business logic.

### Illustrative Budget Example

```text
Gateway request deadline:      1,500 ms
RS authn total budget:           350 ms
Per attempt HTTP cap:            250 ms
Optional retry backoff:          50 ms
Business processing reserve:    800 ms
Response/network margin:        350 ms
```

**These budgets are illustrative** and should not be copied mechanically. A second retry requires `remainingDeadline` sufficient for backoff + HTTP call; otherwise stop and **fail closed**. Do not configure `3×250ms + 2×100ms` and claim a 350ms total auth budget.

### Deadlines Must Actually Be Enforced

A 250ms `RestTemplate` read timeout does not by itself control:

- How long it waits for a connection from the pool;
- DNS resolution if blocked outside read timeout;
- Cumulative multiple attempts;
- Slow-streaming response bodies that can block indefinitely under per-read timeouts;
- Thread scheduling/GC.

**The total deadline needs its own guard** and proper HTTP adapter cancellation/timeouts; merely checking `System.nanoTime()` after a blocking call finishes does not enforce a hard deadline.

## 19. Retries: Improving Availability or Amplifying Tail Latency?

If the AS returns a transient 503, a retry may succeed:

```text
Attempt 1:
    120ms -> AS 503
Backoff:
    80ms
Attempt 2:
    150ms -> active:true

Authentication latency ~350ms
```

**This is an illustrative case**: retries raise the success ratio but push latency well above a 120ms failure. If the AS is overloaded, thousands of RS instances retrying simultaneously can **make the outage worse**.

### Do Not Retry Every Error

| Result | Retry introspection? | Reason |
|---|---|---|
| HTTP 200 + `active:true` | No. | Already received AS decision. |
| HTTP 200 + `active:false` | No. | AS already decided inactive. |
| AS HTTP 401/403 due to RS credential | No. | Auth/config error; fix credentials. |
| HTTP 400/malformed response | Not by default. | Protocol/config error, not a normal transient fault. |
| HTTP 429, 502/503/504 | Conditional, bounded. | Consult AS contract, deadline, and `Retry-After`. |
| Network reset/timeout | Conditional, bounded. | Repeat POST only when the AS introspection contract permits. |
| TLS cert validation failure | Never skip verify/fallback host. | MITM/token leak risk. |
| Scope/audience/tenant denial | No. | Local policy is not fixed by calling the AS repeatedly. |

### Retry-After

`Retry-After` specifies the **minimum wait time** in HTTP responses carrying that header; it may be an integer number of seconds or an HTTP-date. If the AS says wait 2 seconds while the request only has 300ms remaining, **do not retry** within this request.

**Do not send tokens to another issuer/AS to boost "availability"** without a trusted same-issuer failover contract; opaque strings do not prove the issuer and risk exfiltration.

## 20. Circuit Breakers, Bulkheads, and Failing Closed When the AS Is Slow

When AS p99 crosses thresholds, the RS must protect its capacity:

```mermaid
flowchart TD
    Q["Request + Bearer token"] --> C{"Fresh permitted cache hit?"}
    C -->|"yes"| AUTH["Validate exp/aud/scope/tenant/proof"]
    C -->|"no"| L["Rate limit / bulkhead / circuit"]
    L --> O{"Circuit closed and capacity?"}
    O -->|"yes"| AS["Bounded HTTP introspection"]
    O -->|"no"| DENY["Fail closed: dependency unavailable"]
    AS --> X{"AS decision"}
    X -->|"active=true"| AUTH
    X -->|"active=false"| INV["Reject token: invalid_token"]
    X -->|"timeout / 503 / protocol error"| DENY
    AUTH --> P{"Object authorization"}
    P -->|"allowed"| OK["Protected operation"]
    P -->|"denied"| DENY2["403 / privacy policy"]
```

### Circuit Breakers Protect Dependencies

If the circuit is OPEN:

- **Do not** synthesize an `OAuth2AuthenticatedPrincipal` for the raw token.
- You may use a **verified positive cache** only when the AS/policy permits and the entry is still within `exp`/TTL/revoke SLA.
- Without fresh evidence: **fail closed** and return a dependency error per the API contract.
- Do not count AS `active:false` as a transport failure so an attacker spamming invalid tokens cannot trip the breaker.

### Bulkhead/Concurrency Cap

For example, an RS caps in-flight introspection calls at 80 and pending operations at 100 based on workload. These figures must be measured, not treated as fixed best practices. When full, unbounded queueing can exhaust request threads and memory; **reject/apply backpressure early** per policy and alert.

### SLO Is Not Only Status 200

An RS returning 401 for every token while the AS is down might be "fast," yet **protected business availability is still zero**. Measure simultaneously:

- Auth decision success ratio for valid users;
- Dependency failures;
- Authn p95/p99;
- HTTP 401 invalid-token rate (AS explicit inactive);
- Authorization 403 rate;
- Queue/bulkhead/circuit metrics.

**Do not optimize latency by accidentally mapping AS outages to `active:false`**: Client refresh storms may erupt, hitting the AS even harder.

## 21. Authorization Server Cost Is More Than Just a Database Lookup

An AS handling an introspection call may execute:

```text
Incoming TLS/HTTP
  -> authenticate RS caller (Basic/mTLS/private_key_jwt)
  -> authorize RS introspection permission
  -> identify token/token type
  -> query token state / expiry / revocation / grant status
  -> join/lookup scopes, subject, client, audience, tenant
  -> filter claims based on RS privilege
  -> serialize minimal introspection response
  -> network response
```

**Do not assume the AS performs a single O(1) query**, because opaque token lookup often depends on storage/index/schema, crypto key handling, IAM policies, and downstream identity stores.

### Costs That Commonly Create Tail Latency

| AS stage | Symptom | Investigation direction |
|---|---|---|
| RS authentication mTLS/private-key JWT | High CPU/slow TLS handshakes | Pool/session reuse, key validation cost, certificate chain; never drop auth. |
| Token-state DB lookup | High DB p99/slow queries | Appropriate index on token lookup digest/identifier, query plan, connection pool. |
| Revocation/grant check | Cross-region replication lag | Consistency contract/region affinity; never skip revocation. |
| Authorization of introspection caller | Slow privilege service | Least-privilege data model, cached policy if still valid, measure cache freshness. |
| Serializing excessive claims | High JSON bytes/GC | Data minimization per RFC 7662 and RS needs, avoid superfluous PII. |
| Rate limiting/audit pipeline | Queue/backpressure | Nonblocking/queued audit per policy without losing security audit records. |
| Cluster load balancing | One replica has bad p99 | Per-instance metrics, load distribution, health checks. |

### Optimizing Payload While Preserving Correct Decisions

For example, Orders RS only needs:

```json
{
  "active": true,
  "iss": "https://login.example.test/realms/acme",
  "sub": "orders-user-17",
  "aud": ["api://orders"],
  "scope": "orders:read",
  "tenant_id": "acme",
  "exp": 2000000600
}
```

The AS does not need to return email, address, phone number, or every tenant membership for this API. Shrinking payload size can improve parsing/GC and **privacy**, while keeping sufficient claims for policy. `active` is a required Boolean in RFC 7662; other fields are governed by the AS–RS contract.

## 22. Network Topology and AS Locality

`POST /introspect` latency depends on the network path:

```text
Option A: RS and AS in same zone/region
    short RTT, low network variation

Option B: RS in Asia; AS in a distant region
    higher RTT and p99, cross-region dependency

Option C: RS selects AS via approved regional failover
    requires identical issuer/token-state visibility and trust contract
```

### Do Not "Optimize" by Arbitrarily Switching Endpoints

If the RS hits an AS A timeout, **do not** send the raw token to an arbitrary AS B or follow a Client-supplied `X-Issuer` header to guess where `active:true` comes back. Routing must follow a **trusted issuer/tenant registry**; AS failover is only valid within the same trust domain/protocol contract, keeping proper RS credentials and revocation consistency.

### Metrics to Compare Across Regions

- RTT per RS instance/zone → AS endpoint;
- TLS handshake time, keep-alive reuse ratio;
- AS p50/p99 processing time (server-side metric);
- End-to-end client-observed latency;
- Cross-region timeouts/packet loss;
- Revocation propagation lag;
- Availability of each AS trust domain.

**An AS cache replica close to the RS can reduce RTT**, but if it cannot observe revocations within the SLA, it is not an acceptable optimization.

## 23. Multi-Tenant and Multiple Resource Servers: Latency Fairness

A SaaS platform might have:

```text
Tenant Acme -> AS Acme, 20ms median
Tenant Globex -> AS Globex, 120ms median

Same Orders RS cluster, shared HTTP/worker pools
```

If all tenants share the same 100 threads/pool, a slow Globex can tie up resources so Acme gets queued as well.

### Proper Workload Isolation

1. Per-AS / per-tenant concurrency caps or weighted fairness per threat model.
2. Per-AS connection pools and circuit breakers if topology permits.
3. Per-AS retry budgets; do not let Globex 503s amplify load on Acme.
4. Timeouts tuned to AS SLO without extending token validity.
5. Cache namespaced by issuer/tenant/audience/RS caller.
6. Disabled/suspended tenants must be denied immediately per registry, even if a local positive cache still holds old data when policy requires.

### Metrics Cardinality

Do not attach raw `tenant_id` across millions of tenants to every histogram; that can overload the telemetry backend. Use:

```text
as_cluster = {acme-eu, globex-apac, shared-east}
service = {orders, payments, profile}
route_class = {read, write}
cache_outcome = {hit, miss, bypass}
```

If per-customer SLOs are needed, use controlled tenant grouping/top-N analytics or authorized audit logs rather than unbounded metric labels.

## 24. Scopes, Audience, and Data Permissions Have Latency but Cannot Be Skipped

An `active:true` request may still need:

```text
Validate expected issuer
Validate audience includes api://orders
Validate tenant is assigned to resource
Map scope "orders:read" -> SCOPE_orders:read
Validate method/endpoint policy
Validate requested order belongs to subject/tenant
Verify DPoP/mTLS proof if required
```

### Optimizing Authorization in the Right Places

- Parse `scope` once when building the principal if the contract permits, avoiding redundant regexes on every code path.
- Use exact audience set membership, not substring matching.
- If the principal has many attributes, retain only what the RS uses.
- Use database queries with `tenant_id` and `owner_sub` predicates backed by appropriate indexes.
- Avoid N+1 policy calls across multiple orders, without dropping object-level authorization.
- Cache roles/memberships only with a **policy invalidation/freshness contract**; do not use access token TTL to assume domain permissions have not changed.

### "Fast" but Wrong

```text
BAD:
    active=true -> skip aud/tenant/owner -> query by order_id only

GOOD:
    active=true
      -> verify aud/scope/tenant/subject
      -> query WHERE order_id=:id
                AND tenant_id=:verifiedTenant
                AND owner_sub=:verifiedSubject
```

**An endpoint returning 200 in 5 ms while leaking another tenant's order is a security bug, not a performance win.**

## 25. Spring Security Servlet: Where to Place Instrumentation

Spring Security opaque authentication typically follows:

```text
BearerTokenAuthenticationFilter
  -> AuthenticationManager / ProviderManager
  -> OpaqueTokenAuthenticationProvider
  -> OpaqueTokenIntrospector
  -> HTTP introspection request to AS
  -> OAuth2AuthenticatedPrincipal
  -> SecurityContextHolder
  -> HTTP + method authorization
```

### Measurement Layers

| Measurement point | Includes | Excludes |
|---|---|---|
| **HTTP server observation** | Request through Servlet server per instrumentation config. | Does not isolate AS latency/cache misses automatically. |
| **Timing around `OpaqueTokenIntrospector`** | Full delegate `introspect` call. | May include cache/decorators if wrapped outside; does not isolate network automatically. |
| **HTTP client metric** | AS `POST /introspect` attempts. | Does not always include cache waits/local policy. |
| **Cache meter** | Lookups/writes/hits/misses/evictions. | Does not measure business authorization. |
| **Business/database span** | Repository processing. | Does not measure AS verification. |

**Decorator order changes metric semantics**:

```text
TimedIntrospector(CachedIntrospector(RemoteAS))
    -> timing includes cache hits and misses

CachedIntrospector(TimedIntrospector(RemoteAS))
    -> timing around AS only for cache misses
```

Both measurements are valuable, but **they must not share the same metric name** and be compared directly. If using both, name them separately such as `authn.introspection.logical.duration` and `authn.introspection.remote.duration`.

## 26. Java: Measuring `OpaqueTokenIntrospector` with Micrometer

Example of a decorator measuring **logical introspection delegate duration**. It does not measure the entire HTTP request and **does not inspect the raw token** beyond forwarding it to the delegate:

```java
import java.util.Objects;
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class TimedOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final MeterRegistry registry;

    public TimedOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate, MeterRegistry registry) {
        this.delegate = Objects.requireNonNull(delegate);
        this.registry = Objects.requireNonNull(registry);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        long started = System.nanoTime();
        String outcome = "verified";
        try {
            return delegate.introspect(rawToken);
        }
        catch (BadOpaqueTokenException invalid) {
            outcome = "rejected";
            throw invalid;
        }
        catch (RuntimeException dependencyOrOther) {
            outcome = "error";
            throw dependencyOrOther;
        }
        finally {
            long duration = Math.max(0L,
                System.nanoTime() - started);

            Timer.builder("oauth.introspection.logical.duration")
                .description("Opaque-token introspection delegate duration")
                .tag("outcome", outcome)
                .publishPercentileHistogram()
                .register(registry)
                .record(duration, TimeUnit.NANOSECONDS);
        }
    }
}
```

### Notes for Accurate Measurement

1. `outcome=verified` only means the delegate **returned a principal**; it does not prove API object authorization is permitted.
2. `outcome=rejected` includes `BadOpaqueTokenException` thrown inside the delegate, which may be a **local audience/tenant denial**; do not assume AS `active:false`.
3. `outcome=error` does not separate AS timeout/5xx from bugs; deeper classification requires typed transport classification rather than catching every exception as inactive.
4. `System.nanoTime()` is for **elapsed duration**, not for checking `exp` epoch seconds.
5. Timers carry histogram/retention costs; configure SLO buckets/exports with your actual Micrometer/Prometheus pipeline.
6. Never add `rawToken`, `sub`, email, token hash, or dynamic request IDs to metric tags.

### Bean Wiring in Spring Boot

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class TimedIntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector introspector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
                String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
                String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
                String secret,
            MeterRegistry registry) {

        OpaqueTokenIntrospector remote =
            SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                .clientId(clientId)
                .clientSecret(secret)
                .build();

        return new TimedOpaqueTokenIntrospector(remote, registry);
    }
}
```

**Version requirement:** the `SpringOpaqueTokenIntrospector.withIntrospectionUri` builder was introduced in Spring Security **6.5**; check your active BOM. The example requires a configured Micrometer registry (e.g., Actuator + registry exporter). When defining an `OpaqueTokenIntrospector` bean manually, verify Spring Security actually uses this bean rather than another chain override. Do not define two unqualified `@Bean OpaqueTokenIntrospector` beans of the same type and expect auto-selection to work right.

## 27. Spring Boot Configuration and HTTP Timeouts

Baseline opaque Resource Server:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${INTROSPECTION_URI}
          client-id: ${INTROSPECTION_RS_CLIENT_ID}
          client-secret: ${INTROSPECTION_RS_CLIENT_SECRET}

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
```

If `/actuator/prometheus` is exposed, it requires **network/security controls**; do not expose admin/metric endpoints publicly without restriction. Some versions have different actuator endpoint behavior; verify against your exact Spring Boot BOM.

### Custom RestTemplate HTTP Client Configuration Example in Spring Security 6.x

Spring Security `SpringOpaqueTokenIntrospector(String, RestOperations)` accepts an HTTP client configured with its own **client authentication**. With Spring Boot 3.x:

```java
import java.time.Duration;

import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;
import org.springframework.web.client.RestTemplate;

@Bean
OpaqueTokenIntrospector introspectorWithTimeouts(
    RestTemplateBuilder builder,
    @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
        String uri,
    @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
        String clientId,
    @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
        String secret) {

    RestTemplate http = builder
        .basicAuthentication(clientId, secret)
        .setConnectTimeout(Duration.ofMillis(150))
        .setReadTimeout(Duration.ofMillis(300))
        .build();

    return new SpringOpaqueTokenIntrospector(uri, http);
}
```

**What to verify:**

- `RestTemplateBuilder.basicAuthentication(...)` sets RS→AS Basic credentials for introspection; it is not the OAuth Client's credential sending the token.
- Method names and request factory timeout semantics belong to **Spring Boot 3.x**; other versions have different APIs, especially Spring Boot 4.
- `SpringOpaqueTokenIntrospector(uri, RestOperations)` requires the HTTP client to **perform authentication itself** toward the AS.
- `setReadTimeout` does not guarantee a total deadline when DNS, pool waits, retries, or body streaming occur.
- A plain `RestTemplate` sample does not automatically configure modern connection pooling; production should select a request factory/HTTP client with pooling, mTLS/cert trust/timeouts/metrics, and test it explicitly.

### Spring Security 7.1+ Using `RestClientOpaqueTokenIntrospector`

Per Spring Security **7.1+** APIs, there is a `RestClientOpaqueTokenIntrospector` implementation using `RestClient`. Do not use this class on 6.x if your version lacks it. You can configure an HTTP client with Basic auth and timeouts:

```java
// Illustrative Spring Security 7.1+ and compatible Spring HTTP APIs.
SimpleClientHttpRequestFactory factory =
    new SimpleClientHttpRequestFactory();
factory.setConnectTimeout(Duration.ofMillis(150));
factory.setReadTimeout(Duration.ofMillis(300));

RestClient http = RestClient.builder()
    .requestFactory(factory)
    .defaultHeaders(headers ->
        headers.setBasicAuth(rsClientId, rsClientSecret))
    .build();

OpaqueTokenIntrospector remote =
    new RestClientOpaqueTokenIntrospector(introspectionUri, http);
```

Matching imports are `org.springframework.http.client.SimpleClientHttpRequestFactory`, `org.springframework.web.client.RestClient`, and `org.springframework.security.oauth2.server.resource.introspection.RestClientOpaqueTokenIntrospector`. For Java 17/Spring Security 6.x, use the 6.x-compatible sample above.

**Do not add automatic retries to an HTTP client shared with business POSTs**. If AS retries are needed, keep a dedicated retry policy for the introspection endpoint with max attempts/deadlines and typed error classification.

## 28. OpenTelemetry Tracing: Breaking Down Authn Latency

An illustrative trace (not a mandatory framework span hierarchy):

```text
http.server GET /api/orders/{id}         180ms
  security.authentication                 115ms
    cache.lookup                            2ms
    as.introspection                     110ms
      http.client POST /introspect       108ms
        network + AS processing          ...
    principal.mapping                      3ms
  security.authorization                   5ms
  orders.service                          40ms
    database.query                        27ms
  response.serialize+write                20ms
```

**Do not put raw tokens into span attributes**, headers, exception.message, or trace baggage. Use allowlisted `as_cluster` aliases and low-cardinality `auth.outcome`.

### Correlation Between Client, RS, and AS

Tracing helps distinguish whether the AS actually took 80ms processing or the RS spent 80ms waiting on pool/network. However, when propagating traces across the OAuth AS boundary, obey the **privacy/trust contract**: do not forward arbitrary Client-supplied trace baggage containing PII/tokens to the AS.

### Handling Sampling

- Full traces can consume heavy storage; use head/tail sampling aligned with SLOs.
- Tail sampling can retain slow traces, but **do not compute percentiles solely from biased sampled traces**.
- Latency percentiles need histograms collected from **all traffic** or properly weighted representative measurements, not just a few selected traces.

## 29. Prometheus/Micrometer Metrics and Reading p95/p99 Correctly

If Micrometer histograms export an `oauth_introspection_logical_duration_seconds_bucket` metric in your actual setup:

```promql
# Illustrative PromQL: p95 measured from histogram buckets.
histogram_quantile(
  0.95,
  sum by (le, outcome) (
    rate(oauth_introspection_logical_duration_seconds_bucket[5m])
  )
)
```

### Remote AS Latency Must Have Its Own Metric

```promql
# Illustrative metric name, not a Spring built-in promise.
histogram_quantile(
  0.99,
  sum by (le, as_cluster) (
    rate(oauth_introspection_remote_duration_seconds_bucket[5m])
  )
)
```

### Cache Hit Ratio

```promql
# If app exposes cache lookups with outcome=hit/miss.
sum(rate(oauth_introspection_cache_lookup_total{outcome="hit"}[5m]))
/
clamp_min(
  sum(rate(oauth_introspection_cache_lookup_total[5m])),
  1
)
```

**The PromQL above uses illustrative metric names**, not guaranteed defaults. In Prometheus, final metric names depend on Micrometer naming conventions, registry/version, and timer histogram config; verify actual names from `/actuator/prometheus` in your running app.

### Do Not Use Summary Percentiles to Aggregate Multiple Nodes

If each RS instance exports p99 as a gauge/summary, **averaging p99s** does not yield cluster-wide p99. Aggregate **histogram buckets by `le`** and apply `histogram_quantile`, keeping bucket precision and traffic skew in mind.

### Beware of Averages Hiding Cache Misses

Place metrics side-by-side on dashboards:

```text
API request p95/p99
Authentication logical p95/p99
Remote introspection p95/p99
Cache lookup hit rate
AS attempts and retry count
AS 429/503/timeout rate
RS HTTP client pool wait
Resource authorization p95/p99
AS error/revocation freshness
```

**Never put any bearer credential or HMAC key into metrics**. For distributed tracing, apply redaction to HTTP `Authorization` and form `token` bodies.

## 30. Benchmark Design: Do Not Measure the Wrong Workload

A benchmark that "sends 10,000 requests using the same access token" may only measure **warm cache**. Real traffic may have:

- 90% of requests from 1,000 high-reuse tokens;
- 10% of requests from single-use tokens;
- Login/token-issuance bursts creating cold caches;
- Background jobs using service tokens;
- Aged tokens near `exp` and cache invalidation;
- Attack traffic with bad tokens;
- Regional AS timeouts/503s.

### Workload Groups to Separate

| Workload | Token reuse | What to observe |
|---|---|---|
| **Baseline no-cache** | Any. | Every valid request calls AS; AS capacity and RTT. |
| **Warm fixed-token** | Very high. | Local/Redis cache hit performance; **not representative of the whole system**. |
| **Realistic token mix** | Based on anonymized production distribution. | Overall cache hit/miss, p95/p99, fairness. |
| **Cold-start burst** | Many new tokens. | Stampede, single-flight, pool queues, AS protection. |
| **Expiring-token wave** | TTLs nearing expiry. | Synchronized cache eviction and refresh storms. |
| **Invalid-token flood** | Unique invalid tokens. | Rate limits, bounded negative cache, circuit false positives. |
| **AS degraded** | 429/503/slow. | Deadlines/retries/backoff/bulkheads, fail-closed response latency. |
| **Multi-tenant mix** | ASs with different RTT/capacity. | Noisy-neighbor isolation. |

### Closed-Loop vs. Open-Loop Load Generation

- **Closed-loop:** fixed number of virtual users; each VU waits for a response before sending the next. When the API slows down, actual arrival rate drops, easily masking overload.
- **Open-loop/constant arrival rate:** tries to sustain incoming RPS, revealing queue buildup/tails; if the load generator itself lacks capacity, results are still skewed.

Benchmarks must record **offered load, achieved RPS, dropped iterations, and VU saturation**. Reporting p99 without actual request throughput is insufficient.

## 31. k6 Example for Measuring End-to-End HTTP with Test Tokens

This JavaScript example is for a **staging/test realm** authorized for load testing—do not use real user access tokens:

```javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    steady_requests: {
      executor: 'constant-arrival-rate',
      rate: 300,               // offered requests per second
      timeUnit: '1s',
      duration: '3m',
      preAllocatedVUs: 50,
      maxVUs: 200,
    },
  },
  thresholds: {
    http_req_duration: ['p(95)<200', 'p(99)<500'],
    http_req_failed: ['rate<0.01'],
  },
};

const baseUrl = __ENV.TARGET_BASE_URL;      // staging only
const token = __ENV.TEST_ACCESS_TOKEN;       // synthetic test credential

export default function () {
  if (!baseUrl || !token) {
    throw new Error('Missing staging URL or synthetic token');
  }

  const res = http.get(
    baseUrl + '/api/orders/42',
    {
      headers: { Authorization: 'Bearer ' + token },
      tags: { api_route: 'orders.read' },
      timeout: '2s',
    }
  );

  check(res, {
    'protected read succeeded': (r) => r.status === 200,
  });
}
```

### Why Must the Example Be Scoped?

This is a **happy-path benchmark** with a single highly reusable token, **not reflecting** cold token distributions. If you use one token while the RS has caching enabled, AS load will be lower than real production; tests need a scenario with a **pre-issued synthetic token pool of defined size**, rather than generating random unissued tokens and expecting 200.

### How to Benchmark Cache Misses

```text
Test AS issues synthetic tokens A1...A10000.
Configure AS to return active=true and correct scope/audience.
Load generator chooses token IDs by predefined distribution.
AS request journal counts introspection calls.
RS metrics measure cache hit/miss and authorization duration.
```

**Never let the load generator send test credentials to other URLs** or print tokens to stdout. In CI, keep secrets in a secret store with redaction; WireMock/test AS instances must never use production client credentials.

### Thresholds Do Not Prove Security

`p(95)<200` is only an illustrative threshold. An API can meet p95 yet still fail audience checks or fail open when the AS is down. HTTP status/AS authorization/expiry/revocation tests must run independently.

### Measurements to Record

```text
offered_rps=300
achieved_rps=<measured>
dropped_iterations=<measured>
http_p50_ms=<measured>
http_p95_ms=<measured>
http_p99_ms=<measured>
introspection_remote_p95_ms=<measured>
cache_hit_rate=<measured>
as_qps=<measured>
errors_401_403_503=<measured>
```

Do not fill in measured values by inference; QPS formulas are only predictions, whereas benchmarks must record **actual metrics**.

## 32. JUnit and WireMock: Measuring AS Delay at the Right Layer

An HTTP integration test can use **WireMock** to stub the AS, control delay, and verify the RS invokes introspection:

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;

// Test fixture: WireMockServer as starts on a random local port.
as.stubFor(post(urlEqualTo("/introspect"))
    .willReturn(okJson("""
        {
          "active": true,
          "iss": "https://login.example.test/realms/acme",
          "aud": ["api://orders"],
          "scope": "orders:read",
          "exp": 4102444800
        }
        """).withFixedDelay(120)));

// Issue GET /api/orders/42 with synthetic Bearer via real HTTP.
// Assert HTTP 200, exactly one AS POST, correct RS credential.
as.verify(1, postRequestedFor(urlEqualTo("/introspect")));
```

**This is a stub/verification fragment**, not a complete JUnit test. It requires a Spring Boot random-port app, WireMock dynamic port, Spring Resource Server configuration pointing at the stub AS, data fixtures/authorization policy, and HTTP client assertions.

### What Tests Should Verify

1. Cache OFF: one valid Bearer request generates **one** AS POST when no custom retry applies.
2. 120ms AS delay: measured authn logical duration reflects delay + overhead.
3. Cache ON/fresh hit: subsequent requests match the policy's AS call count, without assuming 0 if caching is bypassed.
4. AS `active:false`: 401, no retry, no principal, no protected side effects.
5. AS 503/timeout: **fail closed**, no negative marker cached, bounded latency.
6. Late response arriving after cache invalidation: does not overwrite revoked state if a version/invalidation contract exists.
7. Response with `Cache-Control: no-store`: derived principal is not stored against policy.

**Do not rely on `Thread.sleep(120)` in unit tests** to assert exact budgets: OS scheduling/CI affects timing. With fake clocks/test tickers, write deterministic tests for expiration/TTL; with real HTTP delays, assert with tolerances rather than exact millisecond equality.

## 33. Testing Caching and Expiration with Fake `Clock` / Tickers

Token expiration and TTL follow **two clock semantics**:

| Quantity | Which clock to use? |
|---|---|
| `exp`, `nbf`, `iat` from AS | Trusted **UTC/Instant wall clock** (epoch seconds). |
| Elapsed HTTP timeout/deadline | **Monotonic clock** (e.g., `System.nanoTime()`). |
| In-memory TTL | Monotonic ticker or cache library time source. |
| Revocation audit timestamp | Standard AS/RS clocks; check clock skew/consistency. |

### Unit Policy Example

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public final class PositiveTtlPolicy {
    private PositiveTtlPolicy() {}

    public static Duration allowedTtl(
            Instant expiresAt,
            Instant now,
            Duration localMaxTtl,
            Duration revocationBudget,
            Duration safetyMargin) {

        if (expiresAt == null
                || localMaxTtl == null
                || revocationBudget == null
                || safetyMargin == null) {
            return Duration.ZERO;
        }
        Duration untilExpiry =
            Duration.between(now, expiresAt).minus(safetyMargin);

        if (untilExpiry.isNegative() || untilExpiry.isZero()
                || localMaxTtl.isNegative() || localMaxTtl.isZero()
                || revocationBudget.isNegative() || revocationBudget.isZero()) {
            return Duration.ZERO;
        }
        return min(untilExpiry, min(localMaxTtl, revocationBudget));
    }

    private static Duration min(Duration a, Duration b) {
        return a.compareTo(b) <= 0 ? a : b;
    }
}
```

### JUnit Boundary Tests

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class PositiveTtlPolicyTest {

    @Test
    void ttlNeverExceedsExpirationOrRevokeBudget() {
        Instant now = Instant.parse("2030-01-01T00:00:00Z");
        Instant exp = now.plusSeconds(9);

        Duration ttl = PositiveTtlPolicy.allowedTtl(
            exp,
            now,
            Duration.ofSeconds(20),
            Duration.ofSeconds(5),
            Duration.ofSeconds(2));

        assertEquals(Duration.ofSeconds(5), ttl);
    }

    @Test
    void alreadyExpiredTokenCannotBeCachedAsPositive() {
        Instant now = Instant.parse("2030-01-01T00:00:00Z");

        Duration ttl = PositiveTtlPolicy.allowedTtl(
            now.minusSeconds(1),
            now,
            Duration.ofSeconds(20),
            Duration.ofSeconds(5),
            Duration.ofSeconds(2));

        assertEquals(Duration.ZERO, ttl);
    }
}
```

**This is an illustrative algorithm that does not yet read AS `Cache-Control: no-store`, AS maximum age, or scope/issuer policies**; the calling layer must enforce those additional limits. For caching libraries with dynamic per-entry TTL, test the **exact eviction moment**, never using forever-resetting `expireAfterAccess`.

### Type Conversion

Spring `OAuth2AuthenticatedPrincipal` may return `exp` already converted by an adapter into an `Instant`; another AS profile returns epoch seconds as a `Number`. Test the exact claim type for your Spring version; never cast `(Long)principal.getAttribute("exp")` without checking.

## 34. When the AS Is Slow, What Happens to the Servlet Thread Pool?

With a Servlet stack and blocking HTTP introspection:

```text
Incoming servlet worker
    -> waits for AS response
    -> thread remains occupied during remote blocking call
    -> cannot process another request on that thread
```

Suppose **2,000 requests/s** simultaneously need introspection and calls average **100ms** (uncached):

\[
L \approx 2000 \times 0.1 = 200
\]

Roughly 200 concurrent authn operations **on average**; when AS p99 hits 800ms, bursts can drive threads/queued requests far above the average. If Servlet max threads ≈200, the system can suffer head-of-line blocking before even reaching business logic.

### Should You Raise Thread Count to 2,000?

Not automatically. Every thread carries stack/context-switching and memory cost; more threads simply send more concurrent calls to the AS, potentially worsening queueing and p99. First:

1. Measure AS call p95/p99, in-flight/pool acquisition waits.
2. Confirm request arrival rate and token mix.
3. Consider permitted local caching/single-flight and AS capacity.
4. Set bulkheads/backpressure and deadlines.
5. Consider an async/non-blocking HTTP stack if the whole pipeline supports it and the team can operate it.

**Switching to WebFlux does not automatically make the AS faster**. Nonblocking helps optimize threads waiting on I/O, yet AS latency, invalidation, and security policies do not change. With WebFlux, use **ReactiveOpaqueTokenIntrospector** and reactive security APIs rather than copying Servlet code.

## 35. Maximum Throughput and Capacity Planning

Set up an illustrative sizing problem:

```text
Peak API traffic:                 12,000 RPS
Protected bearer requests:        80% = 9,600 RPS
Positive cache hit rate:          95%
AS attempts per miss (average):   1.02
Average AS remote duration:       90ms
AS sustainable QPS budget:        800/s
```

Expected AS attempts:

\[
9600 \cdot (1-0.95) \cdot 1.02
=489.6\ \text{attempts/s}
\]

Approximate average in-flight:

\[
489.6 \times 0.09 =44.064
\]

Under a **steady workload**, roughly 490 calls/s and ~44 in-flight remote calls on average, below the 800/s AS sustainable QPS budget.

### If Hit Rate Drops to 85%

\[
9600 \cdot (1-0.85) \cdot 1.02
=1468.8\ \text{attempts/s}
\]

Exceeding the assumed 800/s AS budget, causing throttling/queues/retries and likely spiking p99. **Just a 10-percentage-point drop in hit ratio nearly triples AS load** in this example.

### Avoiding Misconceptions

- A 95% global hit rate can mask tenant A at 99% and tenant B at 20%.
- AS QPS at 490/s below 800/s capacity **does not prove p99 meets SLO**.
- Average Little's Law does not replace peak concurrency and burst headroom.
- Permitted cache hit rate only counts under TTL policies meeting security requirements.
- Never load-test exclusively with random fake tokens and then raise AS rate limits to "pass" targets if policy forbids token guessing.

### What a Capacity Plan Must Include

```text
RPS peak / sustained
valid vs invalid bearer ratio
cache hit/miss distribution
unique token churn
AS calls per miss, retry multiplier
AS sustainable QPS per RS identity/tenant
AS latency p50/p95/p99, pool wait
RS concurrency/bulkhead/pool size
timeout/retry deadline and dependency error budget
revoke freshness SLA
```

## 36. Runbook: Sudden Spike in p99 Authentication Latency

### Step 1: Identify the Slow Layer

```text
API p99 slow
  |
  +-- authn p99 slow?
  |       |
  |       +-- cache hit latency high -> cache pool/GC/lock?
  |       +-- cache miss rate high -> token churn/TTL/eviction?
  |       +-- remote AS p99 high -> network/AS DB/rate limit?
  |       +-- pool acquisition high -> RS saturation?
  |       +-- retries high -> AS transient failures?
  |       +-- circuit/bulkhead reject -> dependency overload?
  |
  +-- authn p99 normal?
          -> check authz DB, business downstream, response write/Gateway
```

**Do not optimize the AS if traces show slowness in the object authorization DB**. Conversely, do not add database indexes to Orders when 80% of request latency sits inside the introspection HTTP pool.

### Step 2: Classify Traffic

- Increase in legitimate user traffic, or many invalid/guessed tokens?
- Did **fresh unique tokens** rise because Clients refresh too frequently?
- Did a deployment flush local caches across all pods simultaneously?
- Did AS/client secret rotation trigger AS 401s?
- Did AS 429/503s occur due to a shared quota across multiple RSs?
- Is the Gateway retrying on top of RS introspection retries?
- Is a distant-region tenant lifting cluster-wide p99?

### Step 3: Check Security Side Effects

- Is `active:false` being retried or negative-cached too long?
- Are AS HTTP timeouts being mapped to `invalid_token`, triggering a Client refresh storm?
- Are cached positive entries exceeding `exp` or the revocation SLA?
- Is an OPEN circuit creating stale "last-known-good" principals?
- Are tokens/RS secrets appearing in logs when DEBUG is turned on?
- Is an issuer fallback sending tokens to a different AS to "reduce timeouts"?

**If any of these signs appear, treat it as a security risk, not just a performance issue.**

### Step 4: Safe Actions

1. Eliminate **duplicate retries** at Gateway/HTTP client/RS.
2. Configure bounded connect/read/pool-acquire timeouts and overall deadlines.
3. Tune keep-alive/pools from metrics rather than blindly adding threads.
4. Inspect AS indexes/DB pools/replica health, autoscaling, and rate limits.
5. Enable single-flight or tune caching *within the approved freshness policy*.
6. Avoid simultaneous cache expiration with jittered cache refreshes if the AS contract allows, without stretching `exp`.
7. Isolate noisy tenants/AS regions with bulkheads and fair quotas.
8. Ensure fail closed and proper dependency responses when the AS is down.
9. Run a production-like mixed load test to confirm p95/p99, AS QPS, and revoke SLA after changes.

### Step 5: Verify Recovery

```text
authn p95/p99 back under measured SLO?
introspection AS p95/p99 normalized?
HTTP pool wait and circuit OPEN rate reduced?
AS attempts per logical call bounded?
cache hit/miss distribution stable?
expired/revoked tokens rejected within contract?
no new 401 refresh storm / credential leak?
```

## 37. SLOs, Error Budgets, and Before/After Comparison Methodology

An example engineering target:

```text
Protected API:
    p95 total request latency <= 200ms
    p99 total request latency <= 500ms

Resource authentication:
    p95 authn latency <= 80ms
    dependency error ratio <= 0.2%

Security:
    revoke-to-deny <= 5s when revocation contract applies
    zero known fail-open cases
```

**All of these are example targets**, not default SLOs of OAuth, Spring Security, or any specific system. Each API/tenant can have different targets and trade-offs.

### Controlled Comparison

| Factor | Baseline | Candidate |
|---|---|---|
| API RPS/traffic mix | Held fixed | Held fixed |
| Token reuse/expiry/revoke | Same fixture | Same fixture |
| AS region/availability | Same endpoint | Same endpoint |
| Cache hit ratio | Measured | Measured |
| p50/p95/p99 API latency | Measured | Measured |
| AS attempt QPS / retries | Measured | Measured |
| CPU/GC/memory/DB | Measured | Measured |
| Revocation freshness / no-store | Tested | Tested |
| Cross-tenant/issuer isolation | Tested | Tested |

### Do Not Claim Performance Gains from a Single Number

A candidate that drops p50 from 80ms to 10ms while raising p99 from 300ms to 900ms is not necessarily an improvement. And lowering authn p99 by **accepting tokens after revocation** is completely unacceptable regardless of how good every latency metric looks.

**Verification priority: correctness/security invariants → under-load SLO → cost/capacity → rollout**. Never invert the order into "latency first, authentication later."

## 38. Request Validation Performance Test Matrix

| ID | Scenario | What to measure? | Security invariant |
|---|---|---|---|
| **P01** | No-cache, healthy AS. | Remote p95/p99, AS QPS. | Allow only `active:true` with right context. |
| **P02** | Warm local positive cache. | Hit latency, hit rate, AS call count. | TTL never exceeds `exp`. |
| **P03** | Warm Redis cache. | Redis network/pool p95/p99. | ACL/no-store/tenant isolation. |
| **P04** | Cold cache after rollout. | AS burst QPS, pool wait. | No fail-open during AS queueing. |
| **P05** | 200 requests same token/cache miss. | AS duplicate calls, single-flight efficiency. | Each request still checks owner/proof. |
| **P06** | 200 distinct valid tokens. | AS calls, latency distribution. | Never share principals across wrong tokens. |
| **P07** | 200 distinct invalid tokens. | Rate limit/negative cache admission. | Never retry AS inactive. |
| **P08** | Cache hit ratio drops 95% to 85%. | AS QPS, queue growth. | Never auto-extend TTL to compensate. |
| **P09** | AS delays response headers. | Read timeout/deadline. | Never grant access before active. |
| **P10** | AS slow body streaming. | Total deadline, thread occupancy. | No fail-open. |
| **P11** | AS HTTP 503 → 200 active. | Attempts, backoff, total latency. | Scope/aud/exp still verified. |
| **P12** | Consecutive AS 503s. | Circuit/bulkhead, dependency errors. | No fabricated principal. |
| **P13** | AS 429 `Retry-After` > deadline. | Calls, waiting time. | Stop, no early retry. |
| **P14** | AS HTTP 401 due to wrong RS secret. | One call, alert latency. | Never tell Client token expired. |
| **P15** | AS `active:false`. | One call, auth denial latency. | Never retry inactive. |
| **P16** | Positive cache TTL > `exp` (fault injection). | Unauthorized acceptance detector. | Test must fail. |
| **P17** | Revocation occurs between two cache hits. | Revoke→deny delay. | Never exceed freshness SLA. |
| **P18** | AS `Cache-Control: no-store`. | AS calls after repeated token. | Never cache against directive. |
| **P19** | AS replicas lag issuance. | Negative cache false-denial window. | Never hold inactive too long. |
| **P20** | AS replicas lag revocation. | Stale active window. | Measure actually, apply mitigation. |
| **P21** | RS HTTP client does not reuse connections. | Connect/TLS share of latency. | TLS validation remains on. |
| **P22** | RS pool size too small. | Acquire waits/p99. | Bounded queue, no fail-open. |
| **P23** | RS pool size too large. | AS p99/429/concurrency. | Do not overload AS. |
| **P24** | Same-issuer regional failover. | Latency during failover. | Exact issuer/credentials, state consistency. |
| **P25** | Wrong-issuer fallback trap. | Unexpected AS request count. | 0 token egress to foreign AS. |
| **P26** | Tenant A noisy, B normal. | Per-tenant p99/fairness. | No shared tenant permissions/cache. |
| **P27** | Scope/owner DB query slow. | Authz vs. authn timing. | Never drop object-level policy. |
| **P28** | Token active but wrong audience. | Policy validation latency. | Deny despite AS active. |
| **P29** | DPoP-bound token, cache hit. | Sender proof CPU latency. | Per-request proof/replay verification. |
| **P30** | mTLS-bound token. | TLS/cert validation latency. | Never downgrade to Bearer. |
| **P31** | Both Gateway + RS retry. | AS request amplification. | Total attempts bounded. |
| **P32** | Load generator closed-loop vs. arrival-rate. | Offered/achieved RPS, dropped iterations. | No lost negative tests. |
| **P33** | Trace sampling changes. | Histogram vs. sampled traces. | Never log credentials/PII. |
| **P34** | AS outage, cache expired. | Time-to-fail/availability. | Fail closed. |
| **P35** | Redis cache unavailable. | Fallback AS load. | Never use stale principal against policy. |
| **P36** | Client refresh storm. | New token churn, AS workload. | No refresh token abuse. |
| **P37** | Unknown route/Bearer absent. | Auth filter overhead, AS calls. | 0 introspection without a token. |
| **P38** | 1% TLS handshake failures. | Authn dependency error p99. | Never disable TLS validation. |
| **P39** | Long service-to-service chain. | Number of AS calls, critical path. | Downstream audience correct. |
| **P40** | Canary cache/timeout change. | p95/p99 vs. baseline + revoke SLA. | Rollback if security invariant fails. |

### Selecting CI and Load-Test Suites

**Unit/deterministic CI:** P14–P18, P25, P28–P30, P37.  
**HTTP integration:** P01–P05, P09–P13, P19–P22, P34–P35.  
**Staging/load/chaos:** P04–P08, P20–P24, P26–P27, P31–P33, P36, P38–P40.

This grouping is only a suggestion. If a product is sensitive to immediate revocation, revoke→deny tests must run **more frequently**, not wait for weekly chaos.

## 39. Anti-Patterns When Optimizing Validation Latency

| Anti-pattern | Why it can be "fast yet wrong" | Alternative |
|---|---|---|
| **AS timeout → temporarily let token pass**. | Fail-open authentication; attackers can exploit outages. | Fail closed; only use verified cache entries still valid per contract. |
| **Cache `active:true` indefinitely**. | Revoked/expired tokens remain accepted. | Absolute TTL bounded by `exp`, AS directives, and revoke SLA. |
| **Use `expireAfterAccess` as the only limit**. | Steady requests extend auth cache past validity. | Expire by absolute deadline/ticker without resetting rights. |
| **Ignore `Cache-Control: no-store`**. | Violates AS privacy/freshness policy. | Never cache responses/derived principals prohibited from storage. |
| **Raise TTL for 99.9% hit rate regardless of SLA**. | Long reuse window for revoked tokens. | Prioritize revoke freshness, then optimize local/network paths. |
| **Cache `active:false` for 10 minutes unclassified**. | AS replica lag/permissions cause prolonged false denials. | Very short or zero negative caching per contract. |
| **Cache AS 503 as inactive**. | Valid users get 401 after AS recovery; refresh storms. | Separate AS dependency errors from token decisions. |
| **Cache key is only `sub`/tenant**. | Tokens with different scopes/issuers/RSs share principals. | Namespace by trusted AS/RS/audience/token/policy; HMAC token lookup. |
| **Redis key is raw bearer token**. | Credential leaks via cache dumps/telemetry. | Keyed HMAC, ACL/TLS, TTL, and zero token logging. |
| **Increase pool size without bound**. | Adds AS concurrency overload, worse p99. | Little's Law + capacity headroom, bulkhead/queue bounds. |
| **Create new HTTP client per request**. | Repeated connections/TLS, higher GC. | Reuse pooled client with eviction/trust. |
| **Disable TLS cert validation**. | MITM and raw token/RS secret exfiltration. | Keep TLS verification; tune reuse/AS proximity. |
| **Share one Basic RS secret across all tenants**. | Mixed trust/privileges, wide blast radius. | Per-AS/RS credentials per contract, secret rotation. |
| **Try another AS when current AS is slow**. | Token fishing, leaked bearer tokens. | Trusted same-issuer failover or fail closed. |
| **Retry every exception from introspector**. | Retries `active:false`/audience denials, adds AS load. | Typed transport errors, bounded retryable set. |
| **Per-attempt timeout instead of total deadline**. | Multiple attempts/backoff exceed API SLO. | Overall authn budget, cap per attempt. |
| **Skip scope/audience/owner checks**. | Active credential still reads data for wrong API/tenant. | Authn and AuthZ are two independent layers. |
| **Run protected DB work before authn finishes**. | Side effects can happen on invalid tokens. | Authenticate/authorize before business side effects. |
| **Treat one p50 metric as enough**. | p99 cache misses and AS outages are hidden. | p50/p95/p99 by hit/miss/AS/route. |
| **Add service p99s to predict full API p99**. | Quantiles do not add like single-trace measurements. | Measure end-to-end samples/histograms and per-request traces. |
| **Average p99s across RS nodes**. | Wrong fleet-wide quantile. | Aggregate histogram buckets, verify traffic weights. |
| **Measure with one cache-warm token and extrapolate to production**. | Hides unique-token churn/AS peaks. | Benchmark realistic token distributions/cold starts. |
| **Use only closed-loop load tests**. | RPS drops when API slows, hiding overload. | Include constant arrival rate; record offered/achieved/drops. |
| **Add token ID/`sub` to metrics labels**. | PII leakage, cardinality explosion. | Bounded safe labels, separate access-controlled audit logs. |
| **Skip revoked-token testing after cache optimization**. | Good SLOs while revoked access persists. | Revoke→deny tests and release gates. |
| **Rewrite all of Servlet to reactive to eliminate latency**. | AS stays slow; only concurrency model changes. | Measure bottlenecks; pick stack per workload/team capacity. |
| **Skip backend auth because Gateway already checked**. | Gateway bypass, forged headers, wrong audience. | Trusted assertions/mTLS, backend resource policy. |
| **Check DPoP proof only on cache miss**. | Cache hits skip per-request key possession/replay checks. | Verify sender proof on every HTTP request. |
| **Do not distinguish AS 401 and API 401**. | Wrong RS secret gets treated as expired user. | Error taxonomy/operational alerts; never turn into invalid-token cache. |

### An Unacceptable Trade-Off Example

```text
Before:
    p95 API latency = 150ms
    revocation observed within 3s

After cache TTL changed to 5 minutes:
    p95 API latency = 25ms
    revoked token may be accepted for up to minutes

Business requirement:
    revoke-to-deny must be <= 5s

Decision:
    REJECT candidate optimization despite faster p95.
```

These numbers are an **illustrative scenario**, not a claim that real AS or Redis deployments behave identically. **Security correctness is a hard constraint**; performance is an optimization target inside that constraint.

## 40. Production Checklist and Self-Check Questions

### Pre-Optimization Latency Checklist

1. **Clearly define SLOs:** endpoints, Client/Gateway/RS measurement boundaries, p50/p95/p99, and authn budgets; do not sum p99s arbitrarily.
2. **Measure the real path:** Bearer parse → introspection/cache → principal mapping → scope/issuer/audience/tenant/owner → business response.
3. **Separate cache hit and miss metrics**; distinguish logical introspection vs. remote AS HTTP attempts.
4. **Record AS QPS** and attempts per cache miss; measure open-loop offered load, achieved RPS, and dropped iterations.
5. **Apply Little's Law on the right boundary** to estimate in-flight/queues; never size pools from averages alone.
6. **Establish the security freshness contract:** AS active/inactive semantics, `exp`, revocation SLA, `Cache-Control: no-store`.
7. **Bound positive TTL** by `exp` and AS permissions; do not let sliding caches extend privileges.
8. **Negative-cache only strict inactive** when the contract allows; never cache 401/429/503/timeout dependency faults.
9. **Configure trusted cache keys** with issuer/AS/tenant/audience/RS identity/policy and token HMAC; never expose bearer tokens in keys/logs.
10. **Defend against token guessing**: rate limiting, quota/maximumSize, and no retries on `active:false`.
11. **Consider single-flight** to prevent cache stampedes while keeping per-request object authorization and DPoP/mTLS proofs.
12. **Reuse HTTP connections**, keep TLS/hostname verification enabled, and measure connect/TLS/pool acquisition/read breakdowns.
13. **Enforce a finite overall deadline**, not just per-attempt connect/read timeouts; test cancellation.
14. **Retry conditionally and boundedly** per AS contract with backoff/jitter/Retry-After; never retry terminal token decisions.
15. **Add bulkheads/circuits/rate limits** to protect RS/AS availability without failing open.
16. **Isolate multi-AS/multi-tenant dependencies** so one noisy AS does not queue the whole RS cluster; never token-fish.
17. **Optimize AS token-store lookups** via indexes/replica consistency/data minimization; never drop RS caller permissions.
18. **Do not weaken authorization**: `active:true` still requires aud/scope/exp/issuer/tenant/owner and sender-proof checks.
19. **Set up Micrometer/OpenTelemetry telemetry** with safe bounded labels containing no tokens/subjects/secrets.
20. **Benchmark realistic workloads**: token reuse mix, cold starts, unique invalid tokens, degraded AS, regional diversity.
21. **Verify revocation end-to-end** across caches, AS replicas, Gateway/Redis, and downstream RS; do not measure local TTL alone.
22. **Test 401/403/503 semantics**: AS outages must not be treated as expired tokens; fail closed per policy.
23. **Canary/rollback** on both latency/SLOs and security invariants; do not wait for a production incident to discover stale caching.
24. **Document remaining blind spots**: per-attempt DNS/TLS handshake metrics, AS server-side latency, consistency lag, or Client refresh behavior where telemetry is missing.

### Review Questions

**1. Why can opaque token authentication increase request latency?**  
Because the RS usually must call AS introspection over the network before knowing whether the token is active, unless an unexpired cache result permitted by policy exists. Added cost includes network RTT, HTTP client queueing/TLS, AS lookup, and metadata parsing.

**2. Is authentication latency the entire API latency?**  
No. The API also includes Gateway, authorization, database, business logic, serialization, and network transit to the Client. Measure each span and the real total request.

**3. Can you compute total p99 by adding cache p99 + AS p99 + DB p99?**  
That equality does not hold in general. The quantile of a sum depends on joint distribution/correlation. Measure whole-request histograms or per-request traces.

**4. Does a 95% hit rate mean p99 is always fast?**  
No. In a mixture distribution, the 5% cache misses can dictate p99, especially when the AS is slow or rate-limited. Measure p99 per group and for the whole API.

**5. At 8,000 RPS and a 90% hit rate, roughly how many calls/s must the AS handle?**  
Assuming every protected request needs a token and one call per miss: **800 calls/s**, before retries/coalescing and topology effects.

**6. How does Little's Law help when sizing an AS connection pool?**  
It estimates the average number of active operations as throughput × elapsed duration, helping spot pool-queueing risk when AS latency increases. It does not by itself determine optimal pool size.

**7. Why not raise cache TTL arbitrarily to achieve a low p95?**  
Because a revoked token can remain accepted by the RS until cache expiry, violating the revocation freshness SLA. RFC 7662 requires weighing this trade-off and never caching past `exp` when present.

**8. What is the impact of `Cache-Control: no-store`?**  
Responses or derived principals must not be stored against the AS directive/contract, even if that lowers the cache hit rate.

**9. Can AS HTTP 503 be cached as `active:false`?**  
No. 503 is a dependency failure, not an AS decision about the token. Negative-caching it as inactive causes false denials and Client refresh storms.

**10. Does single-flight reduce latency or only reduce AS QPS?**  
It primarily cuts duplicate AS calls and queue pressure on concurrent cache misses, which can improve p99. Waiters still wait for the leader result and run per-request authorization, so not every request is guaranteed faster.

**11. Why can increasing HTTP pool size worsen AS p99?**  
If the AS is already near capacity, a larger pool sends more concurrent calls to the AS, increasing queueing/throttling. You need bulkheads/backpressure and sizing aligned with the AS SLO.

**12. If the AS is down, can you use a "last known good principal" past its TTL to maintain availability?**  
No, unless a **dedicated security-approved contract** explicitly permits that freshness extension; by default never use stale positive entries. Without valid current evidence, fail closed.

**13. Does a 300ms timeout per AS call guarantee authn never exceeds 300ms?**  
No, if there are connection pool waits, DNS/TLS, retries/backoff, or body streaming. You need an overall authn deadline enforced by the HTTP client.

**14. Does Spring `OpaqueTokenIntrospector` automatically create optimal caching and retries?**  
Never assume so. Spring Security provides the verification pipeline, while custom caching/retries/timeouts/metrics depend on configuration, implementation/version, and AS policy. Verify wiring and test AS call counts.

**15. Can audience/owner validation be skipped to save 3–5ms?**  
No. An active token does not mean authorization for a specific API/object. Optimize lookups/indexes/precomputed policy while preserving security invariants.

**16. How do you compare opaque tokens against JWTs fairly?**  
Use the same request workload, cache/warm state, key/issuer setup, authorization policy, revocation requirements, and resources. Measure user-visible latency alongside freshness/availability, not just signature verification CPU or AS RTT.

**17. Why not attach `sub`, token digests, or unbounded tenant IDs to Prometheus labels?**  
It leaks PII/credential correlations and causes cardinality explosion, slowing or destabilizing telemetry. Use bounded safe labels; audit data belongs in a separate access-controlled store with retention.

**18. When authn p99 spikes, what is the first investigation step?**  
Break down cache hit/miss, remote AS p99, pool acquire wait, retries, AS errors, and authorization DB latency. Use traces/metrics to locate the slow stage rather than guessing from one API p99 number.

**19. Why should you test both AS outages and revocations after caching optimizations?**  
Because an optimization can meet a latency SLO by accidentally accepting tokens when the AS response is missing or using expired cached principals. Tests must prove fail-closed behavior and revoke-to-deny freshness.

**20. What metrics decide whether a performance change succeeded?**  
Not just p95/p99. You also need throughput/AS QPS/in-flight, error classification, cache freshness, revocation SLA, authorization correctness, zero token leakage, and zero fail-open cases.

**Core takeaway:** **Request validation latency with opaque tokens is the cost of a security decision that typically depends on a remote Authorization Server**. Measure the critical path and p95/p99 accurately; use caching **only within permitted validity/policy bounds**, single-flight/pooling to cut duplicate network work, deadlines and backpressure to protect capacity, while preserving **active, expiration, revocation, audience, scope, tenant, and object-level authorization**. A performance optimization succeeds only when **requests get faster without weakening token protection**.

### Official References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection (especially Section 4: Security Considerations)](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 9110 — HTTP Semantics (timeouts, Retry-After)](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111)
- [Spring Security — OAuth 2.0 Resource Server Opaque Tokens (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html)
- [Spring Security — SpringOpaqueTokenIntrospector API (builder from 6.5)](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html)
- [Spring Security — RestClientOpaqueTokenIntrospector API (from 7.1)](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/RestClientOpaqueTokenIntrospector.html)
- [Spring Security — Resource Server Multitenancy](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/multitenancy.html)
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html)
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/)
- [Prometheus — histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_quantile)
- [OpenTelemetry — Distributed Tracing](https://opentelemetry.io/docs/concepts/signals/traces/)
- [Grafana k6 — Constant Arrival Rate](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/)
- [WireMock — Simulating Faults](https://wiremock.org/docs/simulating-faults/)
