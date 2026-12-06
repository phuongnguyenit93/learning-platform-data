# Optimizing the Token Hot Path

A Resource Server (RS) receiving an **opaque access token** cannot assume the token carries self-verifying claims like a JWT. With OAuth 2.0, the RS typically sends the token over an authenticated channel to the **Authorization Server (AS)** per **RFC 7662 Token Introspection** to learn whether the token is `active`, which audience it belongs to, what scopes it carries, and how long it remains valid. This sits directly on the **critical path** of the HTTP request. If every API call synchronously waits on the AS, a slow AS, a misconfigured connection pool, or a multi-hop gateway can slow down the entire application even when business logic takes only a few milliseconds.

However, optimizing the token hot path does not mean skipping introspection, trusting self-asserted headers, caching indefinitely, or replacing `active:false` with "let it pass to protect uptime". **Valid optimization must reduce redundant work, hops, and wait time while keeping the security decision accurate.** The levers include locating bottlenecks with metrics/traces, configuring HTTP/TLS connection pooling and timeouts, eliminating duplicate verification, caching with absolute TTLs, single-flight coalescing for concurrent lookups, managing retries/bulkheads, audience/scope admission, restricting service-to-service token forwarding, and protecting the revocation SLO.

This lesson belongs to the **Performance** chapter in module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, aimed at understanding OAuth 2.0 opaque access tokens, differences from JWTs, Resource Server introspection, scope, audience, expiration, revocation, caching, and failure handling. Its topic is **"Optimizing the Token Hot Path"**: examining the entire processing chain rather than optimizing Redis or a single Spring Security method in isolation. Illustrative examples use Java, Spring Security Servlet, Spring Boot, Micrometer, JUnit 5, MockMvc, and an AS stub; project version compatibility must be checked before applying to production code. No additional SPECIAL_NOTE.

> **Invariant that must not be broken:** A token not recognized by the AS, having the wrong audience, expired, revoked outside the freshness budget, or lacking mandatory sender-binding proof **must never become a valid Authentication**. AS timeouts/TLS errors/HTTP 401 due to the RS's own wrong credentials represent **verification unavailable**, not evidence that the token is active or revoked. An improvement succeeds only when **latency, throughput, AS load, security outcomes, and revocation freshness** are all verified.

## 1. Learning Objectives and Definition of Done

After this lesson, the learner will be able to:

1. Diagram the path `Client → Gateway → RS Bearer filter → cache/introspection → policy → controller → downstream`.
2. Measure token verification's contribution to p50/p95/p99 API latency without adding percentiles incorrectly.
3. Design a latency budget and estimate AS concurrency/load from request rate, cache misses, retries, and fan-out.
4. Reduce network time via connection reuse, proper TLS, bounded timeouts, and request coalescing.
5. Configure a Spring Security opaque Resource Server with proper trust boundaries; verify the custom introspector is actually invoked.
6. Design L1/L2 positive caches with HMAC keys, partitioned by issuer/RS caller/audience/policy, and absolute TTLs not exceeding `exp`.
7. Balance cache TTL with the **revocation SLO**, avoiding sliding TTL, unbounded stale-while-revalidate, and negative-caching AS outages.
8. Separate scope/owner authorization from introspection, without misusing caches to skip object checks.
9. Choose safe service-to-service patterns: do not forward wrong-audience Bearer tokens; use RFC 8693 Token Exchange when the contract allows.
10. Test performance alongside **fail-closed** behavior, concurrent races, DPoP/mTLS request-level checks, and log privacy.

**Definition of done** for a token hot-path optimization:

- **Reproducible baseline**: request rate, p50/p95/p99, AS HTTP attempts/s, cache hits/TTL, dependency errors, and revocation lag.
- Measured bottleneck explanation, **one verifiable change**, a rollback plan, and a risk budget.
- No authenticated principal created on `active:false`, wrong audience, unverified AS, or invalid binding proof.
- No increase in stale acceptance beyond the security SLO even if p95 drops.
- No logging of tokens/AS secrets; no mixing of metadata across tenants, AS issuers, or Resource Servers.

## 2. Token Paths to Optimize: Two Different Flows

We must distinguish between the **token issuance path** and the **token consumption path**.

```mermaid
flowchart TD
    U["User / service client"] --> G["OAuth grant / authorization"]
    G --> ASI["Authorization Server: issue opaque token"]
    ASI --> C["Client receives access token"]
    C --> TLS["TLS + Authorization: Bearer"]
    TLS --> EDGE["Gateway / WAF / reverse proxy"]
    EDGE --> RS["Resource Server: BearerTokenAuthenticationFilter"]
    RS --> CACHE{"Verified token-state cache?"}
    CACHE -- "Fresh policy-bound hit" --> POL["Audience/expiry/issuer/binding admission"]
    CACHE -- "Miss / expired" --> INT["Authenticated RFC 7662 introspection"]
    INT --> AS["AS authoritative token state"]
    AS --> INT
    INT --> POL
    POL --> SCOPE["Scope + method authorization"]
    SCOPE --> DOMAIN["Tenant/object/business policy"]
    DOMAIN --> API["Controller / business handler"]
    API --> NEXT["Downstream service: own token/audience policy"]
```

**Issuance path:** The client performs an OAuth grant such as Authorization Code + PKCE or Client Credentials, and the AS issues a token with lifetime/scope/audience per policy. Optimizing this path does not eliminate per-request RS introspection costs.

**Consumption (verification) path:** Every protected API request presents a credential. The RS must decide whether the token is recognized at this resource before running authorization/business logic. This is typically where `opaqueToken` adds latency.

**Downstream path:** Orders calling Billing or Inventory may need a **new access token intended for the downstream audience**. You cannot "optimize" by forwarding an Orders-audience token to Billing and hoping Billing accepts it.

## 3. Cost Map and Observability Points

A Bearer request passes through the following cost groups:

| Stage | Typical cost | Bottleneck symptoms | Optimization area |
| --- | --- | --- | --- |
| Client → Edge | DNS/TLS/network RTT | Regional p95, handshakes | Connection reuse, keep-alive, proper endpoint routing |
| Gateway | WAF, routing, header rewrites, authn if enabled | Edge p99, duplicate AS calls | Avoid poorly designed double validation |
| Servlet filter | Authorization parsing, AuthenticationManager | CPU allocations, wrong chain | Matcher/filter profiling, single token resolution |
| L1 cache | Local map/codec/locking | Lock contention, eviction, GC | Bounded TTL, key, capacity |
| L2 cache | Redis network/serialization | Redis RTT, pool waits, timeouts | Pool sizing, serialization, locality |
| AS HTTP | TCP/TLS, pool wait, AS DB/state lookup | Connection churn, AS p95, 429/5xx | Connection reuse, bounded timeouts, load shaping |
| Policy | Audience, exp, issuer, sender proof | Unexpected invalid/policy rejects | Small exact checks, precompiled policy |
| Authorization | Scope/method/object DB lookup | Many domain calls | Batching/domain cache with separate consistency |
| Downstream | Service fan-out, token exchange | Exploding RPC count | Flattened graph, scoped tokens, timeout budgets |

**Do not blame the AS for all of `http.server.requests`.** Measure each hop separately with redacted correlation/tracing. Improving cache hits without reducing p99 may mean the bottleneck shifted to the DB or outbound calls.

## 4. Establishing a Latency Budget Instead of Only Targeting "Fast"

An **illustrative budget**, not a standard:

| Component | Expected budget on cache hit | On cache miss |
| --- | ---: | ---: |
| Edge + transit to RS | 8 ms | 8 ms |
| Bearer parse/filter | 2 ms | 2 ms |
| L1 cache + key derivation | 1 ms | 1 ms |
| L2 cache | 0 ms if L1 hit | 4 ms |
| AS introspection | 0 ms | 45 ms |
| Audience/admission + scope | 2 ms | 2 ms |
| Business + downstream | 28 ms | 28 ms |
| **Sample path total** | **41 ms** | **90 ms** |

This is an **illustrative addition of measurements along the same path type**, not adding individual dependency p95s to obtain total p95. **Percentiles do not add linearly**: components have correlations and different distributions, so `p95(A+B)` generally differs from `p95(A)+p95(B)`. Measure **end-to-end p95/p99 on real requests**, and trace waterfalls to identify contributors.

**SLOs should include security outcomes:** for example, API p95 within an approved budget, p99 within threshold, and **revocation commit-to-denial** under a separate SLO. Never lower p95 by raising TTL to the point of breaking the revocation SLO.

## 5. Baseline: Minimum Metrics Before Editing Code

| Metric | Question answered | Notes |
| --- | --- | --- |
| `http.server.requests` | End-to-end latency/status by route template | Never log object IDs/tokens |
| `oauth.introspection.resolution.total{source,outcome}` | How many logical verifications resolved where? | Count once |
| `oauth.introspection.cache.lookups{tier,result,state}` | How are L1/L2 hit/miss/expired/error behaving? | GET operations, not requests |
| `oauth.introspection.as.http.attempts{outcome}` | How many actual HTTP calls hit the AS? | Retries counted separately |
| `oauth.introspection.as.duration` | AS RTT/connection pool wait | Inspect p95/p99 histograms |
| `oauth.introspection.singleflight.join` | How many requests waited together on one verification? | A join is not a cache hit |
| `oauth.introspection.policy.denied{reason}` | Wrong audience, expired, issuer mismatch? | Low-cardinality enum |
| `oauth.revocation.lag` | How long from AS revoke to the last RS denying? | Synthetic probes, clock/region |
| `oauth.introspection.dependency.error` | AS 401 caller auth, 429/5xx, TLS/timeout | Do not confuse with inactive tokens |
| `oauth.introspection.cache.entry.invalid` | Wrong context/schema/expiry | Security alert |

**Micrometer/Prometheus tags must contain only fixed enums and deployment IDs** such as RS name/region/AS cluster—never raw tokens, HMAC fingerprints, `sub`, email, unbounded `client_id`, Authorization headers, or full URLs.

**The benchmark baseline should cover at least:** low/high traffic, cold/warm cache, normal AS latency, slow AS, AS unavailable, Redis unavailable, and revocation probes. Both "successful requests" and "denied requests" must be included.

## 6. Client: Reducing Redundant Requests Before the Token Reaches the RS

Not every improvement lives on the server. Clients increase introspection load when they:

- Send the **same request repeatedly** due to unbounded retries after 401.
- Request a brand-new access token on every HTTP call even though the old token is still valid per client policy.
- Request a token with the wrong `resource`, receive 401 wrong audience, and refresh with the exact same broken scope/audience.
- Put tokens in URI query strings, leaking credentials into logs/history/referrers.
- Fan out 10 tiny endpoint calls instead of batching or bounding concurrent calls.

**Conditional client-side best practices:**

1. **Send Bearer via the `Authorization` header over TLS**, never via query strings; RFC 9700 forbids passing access tokens in URI queries.
2. Reuse access tokens with the **right audience/scope/lifetime**, but stop using a token once known to be revoked/invalid; never alter scopes client-side.
3. Coalesce concurrent refresh/token acquisitions for the same grant/context with bounded single-flight to avoid refresh stampedes.
4. On 401 `invalid_token`: refresh/re-authorize **per policy and with a retry cap**; never retry endlessly.
5. On 403 `insufficient_scope`: refreshing the old token may not suffice; obtain valid grant/scope authorization rather than brute-forcing.
6. On 503 verification unavailable: bounded retry/backoff honoring `Retry-After` if present, avoiding unnecessary user re-logins.
7. Never send an audience-A token to resource B "just to try".

**Do not optimize by caching tokens in unsafe locations** such as plaintext logs, browser localStorage if your application's threat model cannot accept XSS risk, or storage shared across tenants. Client-side **token acquisition** caching differs from RS-side **token introspection** caching.

## 7. Gateway: Optimizing Hops Without Creating a Trust Backdoor

A gateway can terminate TLS, rate-limit, route requests, or even authenticate tokens before the backend. There are two models:

| Model | Advantages | What must be tested |
| --- | --- | --- |
| **Backend RS introspects itself** | Each resource enforces audience/scope itself | Cannot be bypassed via direct backend access |
| **Gateway authenticates then sends trusted assertion** | Can avoid duplicate introspection at the backend | Assert cryptographically trusted issuer, audience, expiry, mTLS/private transport; strip client-injected headers |

**Anti-pattern:** The gateway introspects the token and the backend introspects the same token again on **the very same request**, causing two AS calls with no clear security gain—*yet removing one layer* is safe only if a **trusted identity-propagation contract** replaces it. An arbitrary client-sent `X-Authenticated-User` header **is not sufficient**.

**Measure before removing checks:** instrument introspection counts at both the gateway and backend; verify trust boundaries, direct-backend access controls, policy ownership, and caller- vs resource-specific metadata. Do not "trust the gateway" just because it sits in the same VPC.

## 8. Spring Security: Avoiding Duplicate Filters, Wrong Chains, and Double Token Checks

A Servlet Resource Server typically executes:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant F as BearerTokenAuthenticationFilter
    participant AP as OpaqueTokenAuthenticationProvider
    participant INT as OpaqueTokenIntrospector
    participant AS as AS
    participant AUTH as AuthorizationManager
    participant API as Controller
    C->>F: Authorization Bearer T
    F->>AP: authenticate(BearerTokenAuthenticationToken)
    AP->>INT: introspect(T)
    INT->>AS: RFC7662 POST introspect (on miss)
    AS-->>INT: active=true, aud, scope, exp
    INT-->>AP: OAuth2AuthenticatedPrincipal
    AP-->>F: BearerTokenAuthentication
    F->>AUTH: SecurityContext Authentication
    AUTH-->>API: authorized only after scope/policy
```

**Multiple `SecurityFilterChain` beans** can cause misrouted matchers/ordering:

- A protected path matched earlier by `permitAll()` in another chain: fast, but insecure.
- A custom `OncePerRequestFilter` calls the AS manually, then Spring's Bearer filter calls it again: duplicate verification.
- A service method calls `introspect(rawToken)` multiple times within the same request when `SecurityContext` already holds the verified Authentication: redundant work.
- Tests using `with(opaqueToken())` pass with 200 while production introspection is broken: the test does not prove the actual pipeline.

**Safe approach:** use standard Spring Security chains/resource server setup, enforce token-level policy in the introspector, scopes in authorization rules, and object ownership in the domain layer. Never skip user/object authorization when the principal comes from cache.

## 9. BearerTokenResolver: Parse Once, Never Relax the Protocol

`BearerTokenAuthenticationFilter` typically uses `DefaultBearerTokenResolver` to read the token from `Authorization: Bearer ...`. This is tiny compared to AS RTT, yet parsing bugs can trigger extra checks or leak tokens.

**Request header tests:**

| Input | Safe outcome |
| --- | --- |
| `Authorization: Bearer T_OPAQUE` | One token candidate enters verification |
| Missing Authorization | 401 challenge on protected route; no AS call |
| Duplicate/malformed Authorization | Reject ambiguity; do not query AS needlessly |
| Bearer in header and `access_token` query/body | Reject multiple presentation methods per policy |
| Token in URI query | Disallow under Bearer-only policy; prevent leakage |
| Overly long Authorization | Bounded HTTP/header size; do not cache/log raw token |
| `Basic`/other scheme on Bearer-only API | Do not treat as an opaque token |

**Do not add complex regex/JSON decoding for opaque tokens**: opaque tokens are non-self-describing strings and need no JWT-style parsing. Avoid repeated normalization because tokens are **case-sensitive and byte-sensitive**: careless trimming/URL-decoding can alter the credential.

## 10. Introspection: AS Is the Source of Truth; HTTP 200 Does Not Mean Active

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <orders-rs-introspection-credential>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=T_ORDER_SYNTHETIC&token_type_hint=access_token
```

The AS may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":true,"aud":"orders-api","scope":"orders.read","exp":1999999999,"sub":"user-42"}
```

Or:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

**RFC 7662:** `active` is a required Boolean; `aud/scope/exp/sub` metadata are optional depending on the AS contract. **AS HTTP 200 with `active:false` means a rejected token**, and must not be optimized away by checking only the HTTP status code.

**AS HTTP 401** caused by wrong RS Basic/mTLS caller credentials is an **AS caller authentication** error, with no token verdict. Never write it into a negative cache or tell clients to refresh tokens repeatedly.

**AS timeouts, TLS errors, and HTTP 429/5xx** are verification unavailable: never create a default principal. If clients need a custom HTTP 503, wire an appropriate failure handler/entry point and test it; **do not claim every Spring Security version maps this to 503 by default**.

## 11. Audience and Scope: Cheap Checks Must Never Be Bypassed by Caching

Before optimizing, define the token admission conditions:

| Policy | Trusted data | When applied? |
| --- | --- | --- |
| `active` | AS RFC7662 or non-expired verified cache | Before creating Authentication |
| `aud` | AS metadata compared to trusted RS expected audience | Every time a principal is accepted, including cache hits |
| `exp` | AS timestamp per contract | Never use cached positive past exp |
| `iss`/AS routing | Trusted server config, not `X-Issuer` | Before choosing delegate/cache namespace |
| `scope` | AS-granted scopes | When checking operation authorization |
| `client_id`/subject | Verified metadata, grant type | Per client/user policy |
| `tenant/object owner` | Trusted mapping/database | Every operation or separate cache with clear consistency |
| `cnf` + PoP proof | AS metadata + current HTTP DPoP/mTLS proof | **Every request** |

**Do not optimize by caching a decision like "allowed to read order-42" together with the token** if owner/tenant/order state can change. Token authentication and object authorization have different lifecycles.

**A valid audience does not replace scope; a valid scope does not replace object ownership.** A cached principal with `SCOPE_orders.read` can still receive 403 when accessing an order belonging to another tenant.

## 12. Connection Reuse and TLS: Optimize Network Hops Before Increasing Cache TTL

AS introspection is an outbound HTTP call to a critical dependency. Common costs include:

- Repeated **DNS lookups** or stale DNS after failover.
- **TCP connection establishment** on every call.
- **TLS handshakes** without connection/session reuse.
- **Connection pool waits** from an undersized pool or connection leaks.
- **Idle connections** closed by proxies/NATs and improperly reused by the client.
- **Client authentication** at the AS (Basic/mTLS) and AS state/DB lookups.
- **Serialization/JSON parsing** and thread blocking on the RS.

**Usually beneficial optimization order:**

1. Ensure HTTPS, certificate hostname/CA verification, and proper SNI/mTLS contracts.
2. Use **connection pooling/keep-alive** in the introspector's actual HTTP client, rather than creating a new client per request.
3. Set **connect/read/overall request timeouts** derived from a well-defined end-to-end budget.
4. Separate connection pools for the AS and business downstreams so one hot pool cannot starve all threads.
5. Monitor pool pending/acquired/leased/idle, AS errors, and p99.
6. Enable HTTP/2 if client/AS/proxy are compatible and measurable gains exist; do not assume it lowers latency automatically.
7. Limit retries that amplify load when the AS is slow; respect `Retry-After`/429 policies.

**Never skip TLS validation to gain speed.** A MITM connection can alter introspection responses and grant unauthorized access; performance gains never justify it.

## 13. Timeout and Retry Budgets: "Retrying" Can Overload the AS Further

Every outbound AS introspection request needs a **finite deadline**. Never use a 60-second read timeout when the API p99 SLO allows only a few hundred milliseconds. Derive timeouts from the overall request budget:

```text
requestDeadline = time the outer HTTP request must finish
remainingBudget = requestDeadline - now
ASAllowedBudget = MIN(remainingBudget - nonASReserve, configuredAsMax)

connectTimeout <= ASAllowedBudget
overallAsRequestTimeout <= ASAllowedBudget
retry only when:
  - failure is transient and retriable under AS policy,
  - remaining budget can absorb another attempt plus backoff,
  - retry volume is bounded and safe,
  - no fail-open/alternate untrusted AS fallback.
```

**Connect timeout** bounds connection establishment, **read/response timeout** bounds waiting for the response, and **overall deadline** covers the whole attempt as supported by the client. Setting a connect timeout without a read timeout can hang servlet workers when the AS accepts connections but returns no body.

### Retry decision table

| AS result | Retry immediately? | Reason |
| --- | --- | --- |
| `HTTP 200 active:true` | **No** | Verdict already obtained; apply policy |
| `HTTP 200 active:false` | **No** | Not an outage; retrying can cause DoS |
| `HTTP 401 invalid_client` | **No** | Wrong RS credentials; retrying the same secret solves nothing |
| `HTTP 403` caller permission | Usually **no** | Do not try different caller credentials to bypass limits |
| `HTTP 429` | Possibly, bounded and honoring `Retry-After` | Must not exceed request deadline |
| `HTTP 500/502/503/504` | Possibly small max retries per policy | AS may be overloaded; exponential backoff + jitter |
| Connect reset / transient network failure | Possibly bounded retry | Never send the token to a different issuer |
| TLS hostname/cert validation failure | **No** | Never disable TLS or fail open |
| Malformed JSON / wrong `active` type | **No** within normal request flow | Protocol/data contract failure |

**RFC 7662 introspection uses POST**; even though querying nominally creates no grant state under the AS contract, **do not assume every HTTP retry is safe**: ASes may enforce rate limits/auditing/side effects, so adapters need explicit policies. Retry at **only one layer** to prevent "3 client retries × 3 proxy retries × 3 adapter retries" from becoming 27 AS attempts.

## 14. Concurrency Budget and Little's Law

**Little's Law** applies approximately to a steady-state system:

\[
L \approx \lambda W
\]

Where `L` is the average number of concurrent requests waiting/in-flight, `λ` is throughput in requests/second, and `W` is average duration in seconds. For a **hypothetical** example where the RS still sends 500 AS calls/s with a 40 ms mean AS response:

\[
L_{\mathrm{AS}} \approx 500 \times 0.040 = 20
\]

Roughly **20 concurrent in-flight AS requests** is the average under these assumptions, **not a required max pool size**. Headroom is needed for bursts, p99, connection churn, and AS capacity. If AS latency rises to 200 ms while load stays at 500 req/s:

\[
L_{\mathrm{AS}} \approx 500 \times 0.200 = 100
\]

Waiting connections/threads jump 5×, risking a queueing feedback loop. Before "increasing the thread pool indefinitely", configure:

- **Concurrency limit/bulkhead** for AS calls per deployment.
- **Bounded queue** and clear fast-fail policy when the budget is exhausted.
- Rate limiting/overload control before the AS collapses.
- Metrics for `pool.pending`, `pool.leased`, `AS in_flight`, and timeout rate.
- Capped retry volume with backoff/jitter.
- Never let a single dependency's semaphore monopolize all request threads.

**Spring MVC Servlet normally uses blocking threads** when calling introspection. A non-blocking HTTP client **does not automatically make the entire Spring Security Servlet path non-blocking** if callers above it invoke `.block()` or a synchronous adapter; test thread usage on the real stack.

## 15. When to Add an L1 Cache, When to Add an L2 Cache?

**L1 in-process** has very low RTT, but each pod holds its own snapshot. **L2 Redis** shares cache across pods, improving hit rates when the load balancer switches pods, but adds a network hop, serialization, and context-partitioning risks.

| Criterion | L1 | L2 |
| --- | --- | --- |
| Latency | Usually lower | Network + serialization |
| Shared across pods | No | Yes |
| Cold start/deploy | Each pod starts cold independently | L2 can remain warm |
| Capacity | Limited by JVM/container | Cluster shared memory |
| Revocation invalidation | Broadcast to every pod | Invalidate shared record (yet L1 still holds entries) |
| Consistency | Per-pod stale window | Replication/failover risk |
| Failures | L1 heap pressure/GC | Redis connections/timeouts/circuits |
| Complexity | Relatively low | Caller/issuer namespaces, ACL/TLS, tracing |

**Measurement-driven decisions:**

1. If same-pod token reuse is high, the AS is healthy, and the revocation budget is tight, a **short-TTL L1** may suffice.
2. If requests spread across many pods, cross-pod token reuse is high, and Redis p95 is low, adding L2 can help.
3. If the AS is very fast, tokens are mostly one-shot, or invalid traffic is spammed, adding Redis can **increase** latency.
4. If the system requires ultra-fast revocation, an authoritative revoke/invalidation protocol is required; do not try to solve it through cache-hit optimization.

**Do not enable L2 just because Redis happens to exist.** Benchmark before/after and measure **AS outbound calls, request p99, Redis p99, memory, and revocation lag**.

## 16. Classifying Cache Results Accurately: A Hit Is Not Authenticated

Define the outcomes for every cache GET:

| Result | Meaning | Is it a verified usable hit? |
| --- | --- | --- |
| `positive_hit` | Verified `active:true` metadata within TTL, valid context/policy | Yes, still check audience/scope/object |
| `negative_hit` | Verified `active:false` within negative TTL | Cache hit, but **denies authentication** |
| `miss` | No key present | No |
| `expired` | Record exists but passed absolute TTL or `exp` | No |
| `invalid_entry` | Cached value has wrong issuer/caller/resource/policy/schema/integrity | No |
| `error` | Cache backend unresponsive/permission error | No, **distinct from miss** |
| `bypass` | Policy intentionally skips reading cache | Produces no GET |
| `coalesced` | Waited for an in-flight request's verified result | Not a cache hit if there was no GET hit |

**One request may miss L1 and hit L2.** Count one L1 lookup miss and one L2 lookup hit, but **only one logical verification resolution**. When reporting end-to-end hit rate, the denominator is eligible logical verifications, not the sum of L1 + L2 GETs.

**A positive hit can still produce HTTP 403** due to missing scope or object authorization. Do not measure `hit` as authorized requests.

## 17. Cache Keys: Token HMAC and Trusted Context Partitioning

A cached response is valid only within the **AS issuer, introspection caller, and expected resource/policy context**. RFC 7662 allows the AS to return different metadata to different protected resources/callers; the same token may be active at Orders yet `active:false` at Billing.

```text
keyNamespace = (
   trustedIssuerId,
   authenticatedIntrospectionCallerId,
   expectedResourceId,
   admissionPolicyVersion
)

tokenFingerprint = HMAC-SHA256(secretCacheKey, rawOpaqueToken)
cacheKey = canonicalEncode(keyNamespace) + ":" + base64url(tokenFingerprint)
```

**Never use raw tokens as Redis keys**, never use `principal.getName()`/`sub` or Java `hashCode()`, and never derive keys from client-sent `X-Issuer`/`X-Audience` headers.

### Context isolation tests

| Scenario | Expectation |
| --- | --- |
| T1 Orders RS caller → L2 positive | Orders may use if aud/policy match |
| Same T1 at Billing | Billing **must not** reuse Orders projection |
| Two RSes accidentally share caller credentials | ExpectedResourceId still separates them |
| Tokens T1/T2 same user, different scopes | Different HMAC fingerprints |
| Two ASes with identical literal token strings | Different issuer namespaces |
| Policy v1 → v2 | Do not reuse v1 cached mapped authorities if policy changed |
| Redis returns wrong context/schema | Do not create principal; alert `invalid_entry` |

The HMAC key secret must be protected and have a **rotation strategy**. Fingerprints are also unsuitable as log/metric labels: they can correlate requests and cause high cardinality. Redis requires **TLS, ACLs, bounded retention, and a validated codec**; an HMAC cache key **does not by itself protect against tampered cache values**.

## 18. Absolute TTL, `exp`, and Revocation Freshness

The AS may return `exp` (Unix seconds, optional in RFC 7662). When `exp` is present, **never cache an introspection response past token expiration**. Effective TTL is also constrained by max positive TTL and the revocation SLO:

```text
firstVerifiedAt = clock.now() after valid AS response
tokenExpiresAt = exp (when supplied)
policyDeadline = firstVerifiedAt + configuredMaxPositiveTtl
revocationBudgetDeadline = firstVerifiedAt + cacheShareOfRevocationSlo

cacheDeadline = MIN(tokenExpiresAt - safeClockSkew,
                    policyDeadline,
                    revocationBudgetDeadline)
```

**Do not simply add AS p95 latency, event lag, and cache TTL to get "max revoke lag".** Real SLOs also involve AS replica propagation, cross-region invalidation, in-flight requests, clock drift, and client retries. Measure **commit revoke → last RS denial** with synthetic tests.

### Sliding TTL anti-pattern

```text
first verified at t=0; max positive TTL=5s
hit at t=4 => BUG: reset TTL to expire at t=9
hit at t=8 => BUG: reset TTL to expire at t=13
...
=> Token bị revoke tại AS có thể vẫn được chấp nhận mãi.
```

**TTL must be computed from verified evidence**, never extended merely because of reuse. If `exp` is absent while the RS's AS contract requires expiry to cache safely, **skip positive caching** or fail closed per policy; never assume "the token never expires".

## 19. Positive Cache, Negative Cache, and Cardinality Attacks

**Positive cache** stores verified metadata of AS-recognized tokens. **Negative cache**, if enabled, stores `active:false` denials for a short TTL to reduce repeated AS queries for bad tokens. Both need distinct metrics and policies.

| Aspect | Positive | Negative |
| --- | --- | --- |
| Source | Authenticated AS introspection `active:true` | Authenticated AS introspection `active:false` |
| Outcome | Verified principal for policy checks | Deny token |
| TTL | Must not exceed `exp`/revocation SLO | Short, bounded, per AS contract |
| Sizing | Capacity-limited | Needs anti-pollution, admission/rate limiting |
| Cache error | Revalidate AS or fail closed | Revalidate AS or deny per policy |
| Cache AS timeout | **Never** create positive | **Never** create negative |
| Keys | Token HMAC + caller/resource/policy | Isolated by tenant/issuer/caller context |

**Negative-cache pollution:** An attacker sends millions of random tokens, each appearing only once. Caching every `active:false` unconditionally fills memory/Redis and can evict positive entries, increasing AS load. Use bounded capacity, max negative TTL, admission thresholds, rate limits, and dedicated metrics.

**Never store an AS `401 invalid_client` as `active:false`**: that is an RS introspection credential failure, not proof that the user token is invalid.

## 20. Single-Flight: Reducing AS Calls on Concurrent Misses for the Same Token

When many requests carrying the same token/context arrive right as a cache entry expires, all of them may call the AS concurrently. **Single-flight** designates one **leader** to perform introspection while **followers** wait for the outcome:

```mermaid
sequenceDiagram
    autonumber
    participant A as Request A - leader
    participant B as Request B - follower
    participant C as Request C - follower
    participant M as In-flight map
    participant AS as Authorization Server
    A->>M: Claim key(K)
    M-->>A: Leader
    B->>M: Join key(K)
    C->>M: Join key(K)
    A->>AS: Introspect token once
    AS-->>A: active=true/false or dependency failure
    A->>M: Complete, remove in-flight entry
    M-->>B: Same verified result/exception
    M-->>C: Same verified result/exception
```

**Single-flight is not a cache hit**: it does not reuse a stored result; it shares a single **in-flight verification**. Metrics should separate `coalesced_join` from actual AS calls. An AS 200 `active:false` must cause **all followers** to deny; an AS outage must cause all of them to fail closed.

### Specific risks

- **Keying by `sub`** is wrong, since two tokens for the same subject may differ in aud/scope/expiry.
- Do not coalesce Orders with Billing when AS caller-specific metadata differs.
- An **unbounded in-flight map** lets attackers exhaust memory by sending endless distinct tokens.
- Waiting followers without timeouts or cleanup when the leader fails.
- Double-completing futures, timeout races, and cancellations leaving requests hung.
- Followers retrying after a failed leader, triggering a retry stampede.
- In-flight sharing **does not extend cache TTL**; `verifiedAt` remains tied to the AS evidence.

**Never implement single-flight with a global synchronized lock** if it serializes **all tokens**, spiking latency and creating a DoS vector.

## 21. L1/L2 Cache Invalidation, Stale Fills, and Distributed Races

An easily missed scenario:

```mermaid
sequenceDiagram
    autonumber
    participant A as RS pod A
    participant AS as AS
    participant E as Revocation event
    participant REDIS as Redis
    participant B as RS pod B
    A->>AS: Introspect T (before revoke)
    AS-->>A: active=true
    AS->>AS: Commit revoke(T)
    AS-->>E: Revoke event
    E->>REDIS: Invalidate T; bump generation
    A->>REDIS: Late SET positive T with old generation
    Note over REDIS: Conditional SET/CAS must reject stale fill
    B->>REDIS: Lookup T
    REDIS-->>B: No resurrected positive after event
```

**If strong invalidation is required**, test:

1. A reads generation snapshot `g0` and calls the AS; hold the response before the cache write.
2. Revoke at the AS; consumer updates generation/tombstone `g1` atomically.
3. A attempts to write `active:true` with `g0`.
4. CAS/fencing rejects the write; no positive record is resurrected.
5. B never reads a stale positive after the event has been applied.

**Limitation:** CAS does not guarantee instantaneous global revocation if the event has not reached a region, an AS replica lags, or a request already passed admission. Test the actual commit-to-last-denial SLO. If Redis failover restores an old record, **absolute deadlines and revoke/tombstone policies** must still be enforced.

## 22. Cache Optimization Can Make the Path Slower

Suppose a same-region AS responds at p50 = 5ms, and Redis L2 has p50 = 4ms (before HMAC, JSON encode/decode). Under high token churn, each miss performs **Redis GET + AS HTTP + Redis PUT**, which can be slower than introspecting directly.

### Simple comparison

```text
No L2 cache:
  AS request = 5 ms

L2 miss:
  Redis GET = 4 ms
  AS request = 5 ms
  Redis PUT = 4 ms
  Total on critical path = 13 ms

L2 hit:
  Redis GET = 4 ms
  Total = 4 ms
```

This is a **simplified sequential cost model**, not actual p95/p99; cache writes can be moved off the critical path if ordering/invalidation and error handling remain protected. Never move writes to an async queue in a way that accidentally causes late positive writes after revocation.

With L2 hit probability `h`, the average cost in the model above is:

\[
E[T_{\mathrm{withL2}}] \approx 4h+13(1-h)=13-9h\ \mathrm{ms}
\]

To beat 5ms under these linear assumptions:

\[
13-9h < 5 \Rightarrow h > \frac{8}{9}\approx 88.9\%
\]

**This conclusion holds only under the stated assumptions**; in reality, factor in network variance, Redis/AS connection pools, negative caching, coalescing, load backpressure, egress costs, and security SLOs. Caching may still be worthwhile even without lowering mean latency if it prevents AS overload at peak, though this must be proven.

## 23. Java: Generating an HMAC Cache Key from Trusted Context

The following Java 17 example only builds the **key**; it does not invent a token validator or authority. Every context field must come from **trusted deployment configuration**, never from unverified HTTP headers/claims.

```java
package example.security;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.Base64;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class ScopedTokenKey {
    private final String namespace;
    private final byte[] hmacSecret;

    public ScopedTokenKey(
            String trustedIssuerId, String introspectionCallerId,
            String expectedResourceId, String policyVersion,
            byte[] hmacSecret) {
        this.namespace = safe(trustedIssuerId) + "."
            + safe(introspectionCallerId) + "."
            + safe(expectedResourceId) + "."
            + safe(policyVersion);
        if (hmacSecret == null || hmacSecret.length < 32) {
            throw new IllegalArgumentException("Strong HMAC secret required");
        }
        this.hmacSecret = hmacSecret.clone();
    }

    private static String safe(String id) {
        if (id == null || !id.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid trusted identifier");
        }
        return id;
    }

    public String forToken(String rawOpaqueToken) {
        Objects.requireNonNull(rawOpaqueToken);
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(hmacSecret, "HmacSHA256"));
            byte[] digest = mac.doFinal(
                rawOpaqueToken.getBytes(StandardCharsets.UTF_8));
            return namespace + ":" + Base64.getUrlEncoder()
                .withoutPadding().encodeToString(digest);
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException("HMAC unavailable", e);
        }
    }
}
```

**Notes:**

- `Mac` is instantiated per call rather than sharing a non-thread-safe instance across threads.
- The HMAC secret is cloned, but **there is no key lifecycle/zeroization/rotation code** in this example. Use a secret manager, roll out key versions, and purge/namespace caches as planned.
- Identifiers are restricted in charset and length so namespaces remain unambiguous. For systems with long issuer URIs, map them to **server-configured issuer IDs** instead of putting raw user-supplied URLs into the key.
- Never log keys/fingerprints: HMAC prevents the key from being a direct Bearer credential, **not** from being sensitive data.
- An HMAC key does not verify the AS verdict; it only serves lookup. Cached payloads still require provenance, schema, expiry, ACL/TLS, and policy checks.

## 24. Java: Positive Cache Decorator with Audience + Absolute Deadline

An **illustrative implementation with an explicit contract** for an L1 or L2 positive cache. It only **reduces AS calls when a fresh verified positive entry exists**; it does not implement negative caching, single-flight, client retries, or Redis protocols. Those belong in separate adapters.

```java
package example.security;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Collection;
import java.util.Objects;
import java.util.Optional;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class BoundedPositiveIntrospector
        implements OpaqueTokenIntrospector {

    public record Entry(
            String contextId,
            OAuth2AuthenticatedPrincipal principal,
            Instant verifiedAt,
            Instant deadline) {
        public Entry {
            Objects.requireNonNull(contextId);
            Objects.requireNonNull(principal);
            Objects.requireNonNull(verifiedAt);
            Objects.requireNonNull(deadline);
        }
    }

    public interface PositiveCache {
        Optional<Entry> get(String opaqueHmacKey);
        void put(String opaqueHmacKey, Entry verifiedEntry);
    }

    // Chỉ thể hiện lỗi backend có thể được fallback ở cache OPTIONAL.
    public static final class CacheTransportFailure extends RuntimeException {
        public CacheTransportFailure(String message) { super(message); }
    }

    private final OpaqueTokenIntrospector asDelegate;
    private final PositiveCache cache;
    private final ScopedTokenKey keyer;
    private final String contextId;
    private final String expectedAudience;
    private final Clock clock;
    private final Duration positiveTtl;

    public BoundedPositiveIntrospector(
            OpaqueTokenIntrospector asDelegate,
            PositiveCache cache, ScopedTokenKey keyer,
            String contextId, String expectedAudience,
            Clock clock, Duration positiveTtl) {
        this.asDelegate = Objects.requireNonNull(asDelegate);
        this.cache = Objects.requireNonNull(cache);
        this.keyer = Objects.requireNonNull(keyer);
        this.contextId = Objects.requireNonNull(contextId);
        this.expectedAudience = Objects.requireNonNull(expectedAudience);
        this.clock = Objects.requireNonNull(clock);
        if (contextId.isBlank() || expectedAudience.isBlank()
                || positiveTtl == null || positiveTtl.isZero()
                || positiveTtl.isNegative()) {
            throw new IllegalArgumentException("Invalid cache context or TTL");
        }
        this.positiveTtl = positiveTtl;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        String key = keyer.forToken(token);
        Optional<Entry> candidate = Optional.empty();
        try {
            candidate = cache.get(key);
        } catch (CacheTransportFailure offline) {
            // Cache chỉ là optional optimization; revalidate tại AS.
            // Nếu Redis là REQUIRED revocation ledger: KHÔNG fallback này.
        }

        if (candidate.isPresent()) {
            Entry e = candidate.get();
            if (!contextId.equals(e.contextId())) {
                throw new OAuth2IntrospectionException(
                    "Cached context mismatch");
            }
            Instant now = clock.instant();
            if (now.isBefore(e.deadline())) {
                // Không bỏ audience/exp checks khi hit.
                checkVerifiedPrincipal(e.principal(), now);
                return e.principal();
            }
        }

        // Delegate phải là AS-backed verifier trusted / verified cache,
        // không phải parser của raw token string.
        OAuth2AuthenticatedPrincipal p = asDelegate.introspect(token);
        Instant now = clock.instant();
        checkVerifiedPrincipal(p, now);

        Instant exp = expirationOf(p);
        // Nếu exp không có, bỏ positive cache; vẫn có thể auth nếu
        // AS contract cho phép principal active mà không yêu cầu exp.
        if (exp != null) {
            Instant maxTtlDeadline = now.plus(positiveTtl);
            Instant deadline = exp.isBefore(maxTtlDeadline)
                ? exp : maxTtlDeadline;
            if (now.isBefore(deadline)) {
                Entry safe = new Entry(contextId, p, now, deadline);
                try {
                    cache.put(key, safe);
                } catch (CacheTransportFailure offline) {
                    // Không làm một verified token thành fail-open:
                    // AS đã xác minh, cache write chỉ là optimization.
                }
            }
        }
        return p;
    }

    private void checkVerifiedPrincipal(
            OAuth2AuthenticatedPrincipal p, Instant now) {
        if (p == null) {
            throw new OAuth2IntrospectionException(
                "Verifier returned no principal");
        }
        Object aud = p.getAttribute("aud");
        boolean allowed = false;
        if (aud instanceof String s) {
            allowed = expectedAudience.equals(s);
        } else if (aud instanceof Collection<?> values
                && !values.isEmpty()) {
            allowed = values.stream().allMatch(v ->
                v instanceof String s && !s.isBlank())
                && values.contains(expectedAudience);
        }
        if (!allowed) {
            throw new BadOpaqueTokenException(
                "Token not valid for resource");
        }
        Instant exp = expirationOf(p);
        if (exp != null && !now.isBefore(exp)) {
            throw new BadOpaqueTokenException("Expired access token");
        }
    }

    private Instant expirationOf(OAuth2AuthenticatedPrincipal p) {
        Object raw = p.getAttribute("exp");
        if (raw == null) return null;
        if (raw instanceof Instant instant) return instant;
        if (raw instanceof Long seconds) {
            return Instant.ofEpochSecond(seconds);
        }
        if (raw instanceof Integer seconds) {
            return Instant.ofEpochSecond(seconds.longValue());
        }
        throw new OAuth2IntrospectionException(
            "Malformed token expiration metadata");
    }
}
```

### Boundaries of the illustrative code

- `Entry` holds a reference to `OAuth2AuthenticatedPrincipal`. **Production must deeply freeze/copy verified attributes, authorities, and nested structures** so one request cannot mutate a shared principal; validate codecs/schemas and protect data in L2.
- `contextId` is a trusted identifier representing **issuer/RS caller/expected resource/policy version**; its components should be encoded/canonicalized and verified against the corresponding `ScopedTokenKey`. A plain `contextId` string **has no MAC**, so use Redis ACLs/TLS and integrity policies if the backend could be tampered with.
- Catch `CacheTransportFailure` for fallback only when the cache is **optional**. Never catch arbitrary RuntimeExceptions and ignore **corrupt context**, as doing so can mask a data-integrity incident.
- `checkVerifiedPrincipal` checks audience membership/expiry; it **does not** enforce multi-audience bans, trusted issuers, tenants, grant restrictions, or sender-bound DPoP/mTLS proofs. Those policies belong at the proper layers.
- `positiveTtl` in code must be configured **not to exceed the cache share of the revocation SLO**, with safety skew and an absolute deadline. If AS time/`exp` is not trusted per contract, do not cache.
- Synchronous `cache.put` on the miss path adds latency; if using async writes, you must handle **late positive fills after revocation**, cancellations, CAS/tombstones, and shutdown. Do not optimize with fire-and-forget lacking fencing.
- This demo lacks **capacity bounds, eviction, key rotation, L2 failure recovery, or metrics**. Caffeine/Redis/telemetry adapters and integration tests are required; do not copy this class as a complete production system.

## 25. JUnit Cache Test: Miss → AS → Hit, Expired Token, and Wrong Audience

Example using `Clock.fixed`, a network-free fake cache, and synthetic keys:

```java
package example.security;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class BoundedPositiveIntrospectorTest {
    static class FakeStore
            implements BoundedPositiveIntrospector.PositiveCache {
        final Map<String, BoundedPositiveIntrospector.Entry> entries =
            new ConcurrentHashMap<>();

        @Override
        public Optional<BoundedPositiveIntrospector.Entry> get(String key) {
            return Optional.ofNullable(entries.get(key));
        }

        @Override
        public void put(
                String key, BoundedPositiveIntrospector.Entry entry) {
            entries.put(key, entry);
        }
    }

    private static ScopedTokenKey keyer() {
        return new ScopedTokenKey(
            "as-a", "orders-caller", "orders-api", "v1",
            new byte[32]); // TEST-ONLY secret, không dùng production.
    }

    @Test
    void cacheMissThenHitReducesAsCalls() {
        Instant now = Instant.parse("2026-12-05T10:00:00Z");
        AtomicInteger calls = new AtomicInteger();
        OpaqueTokenIntrospector as = token -> {
            calls.incrementAndGet();
            return new DefaultOAuth2AuthenticatedPrincipal(
                "user-42",
                Map.of("sub","user-42", "aud","orders-api",
                       "exp",now.plusSeconds(60)),
                List.of());
        };

        var fast = new BoundedPositiveIntrospector(
            as, new FakeStore(), keyer(), "ctx-orders-v1",
            "orders-api", Clock.fixed(now, ZoneOffset.UTC),
            Duration.ofSeconds(5));

        fast.introspect("T_TEST");
        fast.introspect("T_TEST");
        assertEquals(1, calls.get()); // AS gọi một lần.
    }

    @Test
    void wrongAudienceRejectedNotCachedAsSuccess() {
        AtomicInteger calls = new AtomicInteger();
        OpaqueTokenIntrospector as = token -> {
            calls.incrementAndGet();
            return new DefaultOAuth2AuthenticatedPrincipal(
                "user-42",
                Map.of("aud","billing-api"), List.of());
        };
        var fast = new BoundedPositiveIntrospector(
            as, new FakeStore(), keyer(), "ctx-orders-v1",
            "orders-api", Clock.systemUTC(), Duration.ofSeconds(5));

        assertThrows(BadOpaqueTokenException.class,
            () -> fast.introspect("T_WRONG_AUD"));
        assertEquals(1, calls.get());
    }

    @Test
    void expiredCacheRecordTriggersAsRevalidation() {
        Instant now = Instant.parse("2026-12-05T10:00:10Z");
        AtomicInteger calls = new AtomicInteger();
        OpaqueTokenIntrospector as = token -> {
            calls.incrementAndGet();
            return new DefaultOAuth2AuthenticatedPrincipal(
                "user-42",
                Map.of("aud","orders-api", "exp",now.plusSeconds(30)),
                List.of());
        };
        FakeStore store = new FakeStore();
        var key = keyer();
        store.entries.put(key.forToken("T_EXPIRED_ENTRY"),
            new BoundedPositiveIntrospector.Entry(
                "ctx-orders-v1",
                new DefaultOAuth2AuthenticatedPrincipal(
                    "user-42",
                    Map.of("aud","orders-api",
                           "exp",now.minusSeconds(1)), List.of()),
                now.minusSeconds(10),
                now.minusMillis(1)));

        var fast = new BoundedPositiveIntrospector(
            as, store, key, "ctx-orders-v1", "orders-api",
            Clock.fixed(now, ZoneOffset.UTC), Duration.ofSeconds(5));
        fast.introspect("T_EXPIRED_ENTRY");
        assertEquals(1, calls.get());
    }
}
```

**Explanation:**

- The unit test uses an **all-zero HMAC key secret strictly in tests** for reproducible results; **never use this secret in production**.
- In the first test, the clock does not advance automatically, so the second call hits within TTL. The last test seeds a cache record whose deadline precedes the clock, forcing AS revalidation.
- These unit tests **do not cover the Spring filter chain, Redis, revocation events, or concurrency**; separate AS stub and load/fault tests are required.
- Add tests confirming **AS `active:false` does not create a positive cache entry**, AS timeouts propagate exceptions, cached wrong contexts fail closed, and cache backend unavailability falls back only when the cache is optional.

## 26. Spring Boot Wiring: AS Delegate and Custom Cache Bean

Spring Security Servlet on versions supporting `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` (6.5+; verify against your project version):

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}

app:
  security:
    issuer-id: as-a
    expected-audience: orders-api
    policy-version: v1
    introspection:
      positive-ttl: PT5S
      as-request-timeout: PT0.3S
```

**`app.security.*` are custom application properties**; Spring Boot does not automatically read them to enable caching. `positive-ttl` and `as-request-timeout` must be **bound into actual code**, rather than merely sitting in YAML and expecting behavior to change.

### Illustrative wiring

```java
package example.security;

import java.time.Clock;
import java.time.Duration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class OrdersOpaqueSecurity {
    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String introspectionUri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String rsClientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String rsClientSecret,
            @Value("${app.security.expected-audience}") String audience,
            @Value("${app.security.introspection.positive-ttl}") Duration ttl,
            BoundedPositiveIntrospector.PositiveCache store,
            ScopedTokenKey cacheKeyer) {

        OpaqueTokenIntrospector asDelegate =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(introspectionUri)
                .clientId(rsClientId)
                .clientSecret(rsClientSecret)
                .build();

        return new BoundedPositiveIntrospector(
            asDelegate, store, cacheKeyer,
            "as-a.orders-rs.orders-api.v1", audience,
            Clock.systemUTC(), ttl);
    }
}
```

**Do not forget real configuration** for `PositiveCache` (capacity/TTL, serialization/TLS/ACLs if Redis) and `ScopedTokenKey` from trusted config/secret manager; **the example only shows the wiring point**, and does not define those beans. `as-request-timeout` **is not used** in the snippet: you must configure **the HTTP client actually used by the introspector**, verify version-specific builder/transport APIs, and test with fault injection. Never claim timeouts are enforced just because YAML contains a value.

**Important:** If `SecurityFilterChain` explicitly sets `opaqueToken().introspector(other)` or defines multiple chains, your custom bean may **not be used**. Verify with real HTTP Bearer requests + WireMock AS call counts rather than relying on a `@Bean` appearing in source code.

## 27. Spring SecurityFilterChain and Per-Request Policy Checks

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersApiChain {
    @Bean
    SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
        return http
            // Chỉ phù hợp Bearer-only stateless API, không cookie/BFF.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(s ->
                s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/health/liveness").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
```

**Bearer filter performance/SLOs do not replace role policies.** `Scope orders.read` only permits routes requiring that scope; the order's owner/tenant must still be verified by the domain service. If a token carries the Billing audience, the custom introspector must reject it before Spring grants `SCOPE_orders.read` to the request at Orders, even if the scope string matches.

**CSRF note:** `csrf.disable()` is appropriate only for Bearer-only APIs that do not rely on browser cookie credentials. Never copy this configuration to session-cookie endpoints; the security implications change.

## 28. MockMvc + WireMock: Measuring Real AS Calls Instead of Faking Principals

**Spring Security Test `with(opaqueToken())`** is useful for unit/controller authorization tests, but it **constructs a mock Authentication**, bypassing `OpaqueTokenIntrospector`. To prove cache/introspection performance optimizations, send raw HTTP `Authorization: Bearer T_TEST` through the **real Spring Security filter chain**.

An illustrative integration test:

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class CachedOpaqueHttpIntegrationTest {
    static final WireMockServer AS =
        new WireMockServer(options().dynamicPort());
    static { AS.start(); }

    @Autowired MockMvc mvc;

    @DynamicPropertySource
    static void stubAs(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> AS.baseUrl() + "/introspect");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "orders-rs-test");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "test-only-secret");
        registry.add("app.security.expected-audience",
            () -> "orders-api");
    }

    @BeforeEach void resetAs() { AS.resetAll(); }
    @AfterAll static void shutdownAs() { AS.stop(); }

    @Test
    void repeatedVerifiedTokenShouldRequireOnlyOneAsCall()
            throws Exception {
        AS.stubFor(post(urlEqualTo("/introspect"))
            .withRequestBody(containing("token=T_PERF_TEST"))
            .willReturn(okJson(
                "{\"active\":true,\"aud\":\"orders-api\","
              + "\"scope\":\"orders.read\",\"sub\":\"user-42\","
              + "\"exp\":1999999999}")));

        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_PERF_TEST"))
            .andExpect(status().isOk());
        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_PERF_TEST"))
            .andExpect(status().isOk());

        AS.verify(1, postRequestedFor(urlEqualTo("/introspect"))
            .withRequestBody(containing("token=T_PERF_TEST"))
            .withHeader("Authorization", matching("Basic .+")));
    }
}
```

**Conditions for the test to be genuinely valid:**

- The test app must load the **real cached introspector bean**, use `@DynamicPropertySource` for the AS URL, and have an Orders controller/fixture `42` owned by `user-42`; you cannot copy this test into a project lacking that route and expect it to run immediately.
- Caches must be **isolated/cleared per namespace** between test methods. If a key remains from an earlier test, the first request could hit and cause `AS.verify(1)` to fail or pass falsely in another way.
- `contains("token=T_PERF_TEST")` is an illustrative matcher; contract tests should parse exact form-urlencoded fields, check `Content-Type`, and verify RS caller test credentials; `Basic .+` only verifies the authentication scheme.
- A future `exp` in the AS stub response is synthetic test data only; expiry boundary tests require dedicated clock/control mechanisms.
- **Negative control tests** must also cover wrong audience, inactive token, missing scope, expired token, and AS outage; never accept 200 for every credential just to inflate hit rates.
- With multiple `SecurityFilterChain` beans, creating a `@Bean` does not guarantee it is in the active chain. Verify both AS call counts and security denial results to confirm.

## 29. What Should Be Optimized in the Downstream Call Graph?

In microservices, the call flow is often:

```mermaid
flowchart LR
    CLIENT["Client T_ORDERS"] --> GW["Gateway"]
    GW --> ORD["Orders API"]
    ORD --> BILL["Billing API"]
    ORD --> INV["Inventory API"]
    ORD --> SHIP["Shipping API"]
    BILL --> AS["Authorization Server"]
    INV --> AS
    SHIP --> AS
    ORD --> AS
```

A single edge HTTP request can spawn multiple internal calls. If each microservice introspects the same token **for its own audience** (in a multi-audience model permitted by the AS), AS calls scale with fan-out.

**Do not optimize by sharing an Orders-audience token with Billing/Inventory.** Billing accepting an Orders-audience token because audience checks were omitted is a vulnerability, not a performance solution.

### Valid options

| Model | Impact | Risks to test |
| --- | --- | --- |
| **Coalesce/batch domain calls** | Fewer network hops/business RPCs | Never drop object authorization |
| **Reduce fan-out** | Fewer token verifications | Correctness/ownership of operations |
| **Dedicated service-token audience** | Matches resource/actor | Never impersonate user identity |
| **RFC 8693 Token Exchange** | Obtain a new delegated token with downstream audience | Exchange request adds overhead; cache token acquisition per grant/target |
| **RFC 8707 Resource Indicators** | Request a token directly for the target resource | Proper client/grant/resource binding |
| **Trusted signed internal identity assertion** | Can avoid repeated external introspection per trust contract | Backend verifies signature/aud/expiry; never trust raw headers |
| **Per-RS bounded cache** | Cuts repeated AS calls | Revocation SLO, caller-scoped metadata |

**Holistic optimization must inspect the full call graph:** Adding an HTTP token-exchange call takes time, yet is necessary for audience isolation. Cost can be reduced via bounded-lifetime reuse of the **delegated token** for the exact grant/audience/actor, rather than skipping exchange.

## 30. RFC 8693 Token Exchange: Trade-Off Between Performance and Least Privilege

Suppose Orders receives a token intended for Orders and needs to call Billing on behalf of the user:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <orders-service-test-credential>
Content-Type: application/x-www-form-urlencoded

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange&subject_token=T_ORDERS&subject_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token&resource=https%3A%2F%2Fapi.example.test%2Fbilling&scope=billing.read
```

The AS issues a new token only if Orders service is authorized to exchange, the subject token is valid, and the resource/scope are approved. Billing introspects the **new token** rather than the original Orders-audience token.

### Proper testing and optimization

1. Measure **Token Exchange latency** separately from ordinary introspection latency.
2. If a business process calls Billing multiple times with the same actor/grant/audience/scope, the **unexpired delegated token** may be reused per AS contract, but never after revocation/expiry.
3. Key the acquisition cache by **client, subject/actor grant context, target audience, allowed scope, and issuer/policy**; never cache by subject alone.
4. When the AS denies exchange, **never fall back to forwarding the original token**.
5. When the AS token endpoint is down, never self-mint forged tokens or fake signed assertions.
6. Do not assume revoking the original token automatically revokes every derived token: **RFC 8693 does not guarantee cascading revocation by default**; test your AS's actual lifecycle policy.
7. If downstream B accepts the original T_ORDERS due to a missing audience guard, the test **must fail** even though HTTP calls were saved.

**Token exchange and introspection are distinct operations.** Dashboards should separate `token_exchange_attempts` from `introspection_http_attempts` to measure true costs.

## 31. DPoP/mTLS and PoP: Caching Does Not Replace Per-Request Proof Checks

Sender-constrained opaque tokens strengthen defense against credential theft/replay, at the cost of cryptography and network/TLS overhead:

- **DPoP (RFC 9449)**: AS metadata includes `cnf.jkt`; the Resource Server verifies a DPoP proof JWT on **every request** (signature/key thumbprint, `htm`, `htu`, `iat`, `jti`, `ath`, and nonce when used).
- **mTLS certificate-bound (RFC 8705)**: metadata includes `cnf["x5t#S256"]`; compare the thumbprint against the **client certificate verified by the TLS stack/trusted proxy**.

**Do not "optimize" by caching a Boolean `proofValidated=true` per access token** and reusing it across requests. Proofs bind to request/method/URL/jti; DPoP replay protection requires per-request verification. A positive introspection cache hit only avoids the **AS token state lookup**, and **never** eliminates DPoP signature verification or nonce/`jti` anti-replay checks.

| Scenario | Cache hit? | Allowed? |
| --- | --- | --- |
| Token active, valid aud, valid current DPoP proof | Possible | Proceed to scope/object |
| Token active, valid aud, missing proof | Possible | **Reject** |
| Token active, wrong `ath` | Possible | **Reject** |
| Token active, replayed `jti` | Possible | **Reject** |
| Token active, `htu` for different resource | Possible | **Reject** |
| mTLS-bound token, mismatched cert | Possible | **Reject** |
| AS token inactive, valid proof/cert | Negative hit or AS deny | **Reject** |

**Simply enabling `opaqueToken()` in Spring Security does not automatically configure all DPoP/mTLS proof checks.** Deploying sender-constrained tokens requires real integration tests covering the proof validator on the request path, not just mock principals containing `cnf`.

### Cryptography costs should be measured separately

DPoP verification/hashing, nonce/replay-store GETs, and mTLS connection/session setup each have their own p95/p99. Safe optimizations include TLS session reuse, policy-bounded replay-store key TTLs, and vetted local verification mechanisms—never dropping signatures or allowing replays to shave milliseconds.

## 32. Degrading Gracefully Does Not Mean Failing Open

The AS/Redis/cache can time out or suffer outages. An optimized design should include **circuit breakers, bulkheads, bounded retries, and backpressure**, while preserving security conclusions:

```mermaid
flowchart TD
    REQ["Bearer token T"] --> C{"Positive cache còn evidence hợp lệ theo TTL/policy?"}
    C -- "Yes" --> CHECK["Re-check audience, exp, binding, scope/object"]
    C -- "No" --> AS{"AS reachable within deadline?"}
    AS -- "HTTP 200 active:true" --> CHECK
    AS -- "HTTP 200 active:false" --> I401["401 invalid_token"]
    AS -- "Timeout / 5xx / HTTP 401 caller-auth" --> FAIL["Verification unavailable\nno principal, dependency error"]
    AS -- "Circuit OPEN" --> FAIL
    CHECK --> AUTH{"All checks passed?"}
    AUTH -- "Yes" --> ALLOW["Business handler"]
    AUTH -- "No" --> DENY["401 / 403 / 404 per policy"]
```

**If a positive cache entry is still fresh** and does not depend on a failing revocation ledger, the RS may use that verified evidence within **approved policy** while the AS is temporarily unavailable. However, **never extend deadlines** or skip audience/proof/object checks. If the cache serves as an authoritative revocation ledger, bypassing it when it fails can break invariants—fail closed or consult an equally authoritative source.

**Never catch all exceptions and return `DefaultOAuth2AuthenticatedPrincipal("guest",...)`.** That turns an outage into authentication success and creates a critical vulnerability.

### Fault-test matrix

| Failure | Is the token verified? | Safe behavior |
| --- | --- | --- |
| AS HTTP 200 active:false | Denial verdict obtained | 401 invalid_token |
| AS HTTP 401 wrong RS caller secret | **No token verdict** | Dependency alert, no Authentication |
| AS read timeout | No verdict | Fail closed; custom 503 if configured |
| AS TLS hostname mismatch | No verdict | Never disable TLS, no principal |
| Optional Redis down, AS healthy | AS can verify directly | AS call within budget |
| Required Redis revocation ledger down | Insufficient authoritative evidence | Fail closed |
| AS down, cached record past deadline | No fresh evidence | No stale-extend |
| AS down, fresh validated cache hit | Valid prior evidence within TTL | May continue per policy |
| Breaker OPEN, cache miss | No fresh verdict | Measured fast-fail |
| Breaker OPEN, client retry storm | No verdict | Rate limit/backoff, no unbounded queue |

**Client error semantics** should differ: HTTP 401 `invalid_token` typically prompts OAuth clients to inspect/rotate tokens or grants; HTTP 503 verification unavailable triggers bounded retry/backoff without forcing endless user re-authentication. Returning 503 requires a custom handler configuration; **do not assume Spring returns 503 by default**.

## 33. Prometheus/Micrometer: Proving the Optimization Works

Illustrative metric schema:

```text
oauth_introspection_resolutions_total{resource,source,outcome}
  source = l1 | l2 | as | coalesced | unavailable
  outcome = positive | negative | error
  count once per logical token verification

oauth_introspection_cache_lookups_total{resource,tier,result,state}
  tier = l1 | l2
  result = hit | miss | expired | invalid_entry | error
  state = positive | negative | none
  count once per actual cache GET

oauth_introspection_as_http_attempts_total{as_cluster,outcome}
  outcome = success | caller_auth_error | rate_limited |
            server_error | timeout | tls_error
  count once per outbound HTTP attempt (incl. retries)

oauth_introspection_as_duration_seconds_bucket{le,as_cluster,outcome}
  Timer histogram; only if enabled for real client

oauth_revocation_commit_to_denial_seconds_bucket{le,region}
  Synthetic probe; bounded low-cardinality labels
```

**Some PromQL queries** (exporter metric names must be verified at `/actuator/prometheus`):

### Effective positive cache hit ratio

```promql
sum(rate(oauth_introspection_resolutions_total{
  source=~"l1|l2",outcome="positive"
}[5m]))
/
clamp_min(sum(rate(
  oauth_introspection_resolutions_total[5m]
)), 1e-9)
```

### AS HTTP attempts/s

```promql
sum(rate(oauth_introspection_as_http_attempts_total[5m]))
```

### p95 AS HTTP roundtrip

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(oauth_introspection_as_duration_seconds_bucket[5m])
  )
)
```

### Cache backend error ratio

```promql
sum(rate(oauth_introspection_cache_lookups_total{
  result="error"
}[5m]))
/
clamp_min(sum(rate(oauth_introspection_cache_lookups_total{
  result=~"hit|miss|expired|invalid_entry|error"
}[5m])), 1e-9)
```

**Do not draw conclusions from `clamp_min` when there is no traffic**: with a near-zero denominator, dashboards should indicate low-sample/no-data. Prometheus `rate` handles monotonic counter resets within the window; never divide "one pod's hit count" by "cluster-wide HTTP requests".

### Mandatory axes on a performance dashboard

1. HTTP route p50/p95/p99 latency and success/denial rates.
2. Eligible verification rate, L1/L2 hits/expirations/errors, and AS outbound attempts.
3. AS HTTP p95/p99, 401 caller-auth, 429/5xx, timeouts, and circuit state.
4. Cache pool pending/connection errors, entry counts/evictions/invalidation lag.
5. End-to-end revocation freshness; stale acceptance windows.
6. Audience/binding/scope/object rejection rates and unauthorized side effects.
7. Cardinality/privacy audits and trace correlation without token leaks.

**Never turn `sub`, raw tokens/HMAC fingerprints, unbounded `client_id`, full URLs, HTTP Basic secrets, or AS response bodies into metric labels.** Use enums, trusted service IDs, and route templates.

## 34. Case Study: Orders API Moving from Per-Request AS Calls to Cache + Single-Flight

Suppose an **Orders Resource Server** receives the following traffic:

```text
Eligible opaque token verifications = 2,400 requests/second
Baseline before optimization:
  - L1 cache: disabled
  - L2 cache: disabled
  - single-flight: disabled
  - 1 AS HTTP introspection per verification, no retries
  => AS attempts = 2,400 requests/second

After optimization (synthetic measurements):
  - L1 hit: 1,320 / 2,400 = 55%
  - L1 misses: 1,080
  - L2 hit on those misses: 486 / 1,080 = 45%
  - Still unresolved after both caches: 594
  - Single-flight follower joins: 90
  - AS leader calls: 504
  - Retry extra HTTP attempts: 15
  - Total AS outbound HTTP attempts: 519 / second
```

**Compute the ratios accurately:**

| Quantity | Calculation | Result |
| --- | --- | ---: |
| L1 hit rate | 1,320 / 2,400 | **55%** |
| L2 hit rate | 486 / 1,080 | **45%** |
| Effective cache hit rate | (1,320+486)/2,400 | **75.25%** |
| Single-flight follower share | 90 / 2,400 | **3.75%** |
| AS leaders per verification | 504 / 2,400 | **21%** |
| AS HTTP attempts per verification | 519 / 2,400 | **21.625%** |
| Reduction in AS HTTP attempts vs baseline | (2,400−519)/2,400 | **78.375%** |

**Do not call 78.375% the cache hit rate.** Single-flight contributed to the AS call reduction, while retries added extra outbound attempts. **Do not call 75.25% the HTTP API success rate**: cached negative entries and scope/object denials can still result in 401/403.

### Little's Law for outbound AS concurrency

Assuming **mean AS HTTP round trip = 35ms** and steady throughput of 519 attempts/s:

\[
L \approx 519 \times 0.035 \approx 18.2
\]

Roughly **18 concurrent in-flight AS HTTP attempts on average** under these conditions, not peak pool requirement. If AS p99 rises or 15 retry attempts jump to 300, congestion can shift the bottleneck to the pool/AS. Measure p99 separately; do not rely on the mean to guarantee tail latency.

### Security gates of the case study

| Test | Expectation |
| --- | --- |
| `T_ACTIVE_ORDERS`, cache miss | AS active:true and matching aud before authn |
| `T_ACTIVE_ORDERS`, cache hit | No AS call needed, yet exp/audience/binding still pass |
| `T_BILLING`, AS active:true | Orders still returns 401 wrong audience |
| `T_REVOKED`, cache expired | AS active:false, Orders 401 |
| `T_REVOKED`, within positive TTL | Stale only within approved revocation SLO |
| `T_UNKNOWN`, repeated | Bounded negative cache, grants no access |
| AS HTTP 401 caller-auth | Do not treat user token as inactive |
| AS outage + cache miss | No principal; dependency error |
| Redis outage | Direct AS if Redis is only an optimization |
| Missing DPoP proof despite metadata cache hit | Reject |
| Tenant object not owned by user | Valid scope still rejects |

**Measure before and after on the same traffic mix**; after deployment, if clients shift from long-lived reuse to one-time tokens, cache hit rates are no longer directly comparable. Publish assumptions, test duration, and confidence intervals when evaluating.

## 35. Reproducible Benchmarks: Never Run Only a Hot-Cache Load Test

### Five minimum load scenarios

1. **Cold cache:** Deployment just restarted, L1/L2 empty; AS takes maximum load.
2. **Warm reuse:** A small repeating token set, measuring genuine hit benefits.
3. **High token churn:** Many one-time tokens, checking whether L2 adds more overhead than benefit.
4. **Invalid-token flood:** Random opaque tokens, verifying AS/negative cache/rate limits do not collapse.
5. **Revocation + outage under load:** Positive entries present, AS revocations, Redis failover, circuit breaker; verifying security SLOs.

### A test workload specification

```yaml
name: orders-token-critical-path-benchmark
kind: illustrative-benchmark-manifest
duration: 15m
warmup: 3m
targetEligibleVerificationsPerSecond: 2400
clientConcurrency: bounded-by-test-harness
tokenMix:
  reusedActiveOrders: 0.55
  newActiveOrders: 0.25
  revokedOrUnknown: 0.10
  wrongAudience: 0.05
  activeInsufficientScope: 0.05
dependencyModes:
  - normal
  - asReadTimeout
  - asHttp429
  - redisUnavailable
  - asAndRedisUnavailable
requiredAssertions:
  - noUnauthorizedBusinessSideEffects
  - noWrongAudienceAccepted
  - noExpiredCacheAccepted
  - revocationLagWithinApprovedSlo
  - cacheKeyIsolationPerIssuerCallerResource
  - asHttpAttemptsBounded
```

**This is an illustrative manifest**, not a file natively understood by JMeter/k6/Gatling. Implementers must translate it into their chosen tool's workload, ensure the AS stub/test issuer can sustain the load, and **never send stress traffic to a production AS** without explicit approval.

### What must be held fixed?

- App/Spring Security/JDK versions, JVM heap/GC, connection pool settings.
- AS location/RTT, token state store, Redis topology, network path.
- Token dataset: active, inactive, unique, reused, multi-resource, sender-bound.
- Expected audience/policy/scope/owner, route mix, fan-out.
- Cache TTL/max size/negative admission, revocation SLO.
- Warm-up and measurement duration, request arrival pattern (open-loop vs closed-loop).
- Pod/region count, client concurrency, HTTP protocol, retries.
- Actual p50/p95/p99 measurements + errors, not merely aggregate throughput.

**Do not "benchmark" by looping directly over `introspector.introspect()` and extrapolating HTTP p99**: unit benchmarks can help measure HMAC/JSON overhead, but omit gateway/TLS/filter/AS/caching effects. Use end-to-end load tests and unit microbenchmarks (JMH if needed) for small hotspots, keeping their purposes separate.

## 36. "Fast" Anti-Patterns That Are Insecure or Actually Slower

| Anti-pattern | Why does it look fast? | Why is it dangerous/wrong? | Replacement |
| --- | --- | --- | --- |
| Skip introspecting opaque tokens | Drops network hop | Token string is not self-verifying | Verified short-TTL cache or AS introspection |
| Accept token just because format looks valid | CPU-only | Token may be forged/revoked/unknown | AS verdict |
| Check only AS HTTP 200 | Skips parsing JSON/claims | `active:false` also returns HTTP 200 | RFC7662 parser/contract |
| Cache positives indefinitely | Near-100% hit rate | Revoked tokens can live forever | Absolute TTL + invalidation |
| Reset TTL on every hit | Cache never expires | Exceeds `exp`/revocation SLO | Fixed `verifiedAt` deadline |
| Cache by `sub` | Higher reuse | Mixes tokens with different aud/scope | Raw token HMAC + context |
| Share cached principals across Orders/Billing | Smaller Redis footprint | Caller-scoped metadata and audience bleed | Namespace by issuer/caller/resource/policy |
| Cache AS timeout as `active:true` | Zero downtime | **Fail-open** | Fail closed; bounded retries |
| Cache AS timeout as `active:false` | Fewer AS calls | Treats outage as revocation; bad client retries | Separate dependency outcome |
| Skip TLS cert validation | Fewer handshake errors | MITM can forge verdicts | Pool/TLS session reuse, proper TLS |
| Retry every error across three layers | "Higher success rate" | 27× amplification, AS overload | Single retry policy, budget/backoff |
| Global lock across all tokens | Simple stampede block | Serializes all verification | Per-context single-flight |
| Single-flight key by user only | More joins | Mixes tokens/scopes/callers | Token HMAC + trusted context |
| Forward Orders token to Billing | Avoids token exchange | Wrong-audience credential | RFC 8693 exchange/service token |
| Trust public `X-Authenticated-User` | Zero AS calls | Clients self-escalate privileges | Signed trusted assertion, gateway strip |
| Skip DPoP proof on cached tokens | Fewer signature checks | Sender-bound tokens get replayed | Proof on every request |
| Put tokens in URLs/logs for profiling | Easy debugging | Credential leakage | Redacted metrics, trace IDs |
| Increase connection pool without bound | Cuts initial queueing | Thread/AS saturation | Concurrency limits + load shedding |
| Create a new HTTP client per request | Simple code | Handshake/pool churn | Reuse pooled client |
| Use L2 cache even at 99% churn | "Redis is always fast" | Redis GET+AS+PUT adds RTT | Benchmark and drop L2 if net negative |
| Measure hit rate without measuring revocation | Pretty dashboards | Revoked tokens can enter the API | Revocation probes/security SLO |

**Do not treat Spring Security Test `with(opaqueToken())` returning 200 as proof that custom introspection/caching is invoked.** That helper suits authorization testing after mocking Authentication; to test the real critical path, send a raw Bearer token through the filter chain and verify AS stub request counts.

## 37. Matrix of 75 Token Hot-Path Optimization Test Cases

**How to read:** each case needs a synthetic fixture, action, expected security outcome, performance counters/AS call count, and an assertion of **zero side effects** when denied. Exact 401/403/503 responses follow the system's Spring Security/API error handler contract; the mandatory invariant is **zero unauthorized privileges granted**.

| ID | Scenario | Security + performance assertion |
| --- | --- | --- |
| **PTH-01** | Client sends valid Bearer to matching RS | Exactly one logical verification; token-level + scope/object policy |
| **PTH-02** | Request missing Bearer | Protected route 401 challenge, **no AS call** |
| **PTH-03** | Malformed Authorization header | Rejected before introspection |
| **PTH-04** | Duplicate Bearer/Authorization headers | Ambiguous credential rejected; no AS amplification |
| **PTH-05** | Token in URI query | Rejected per Bearer-only policy; token URL not logged |
| **PTH-06** | Client retries `invalid_token` repeatedly | Bounded client policy, no AS retry storm |
| **PTH-07** | Client retries 503 verification unavailable | Backoff/deadline; no infinite forced re-auth |
| **PTH-08** | Client uses Orders-audience token at Billing | Billing rejects; never optimize via forwarding |
| **PTH-09** | Gateway verifies token, backend also introspects needlessly | Detect duplicate AS calls; change only when trusted contract holds |
| **PTH-10** | Gateway forwards client-sent `X-Authenticated-User` | Backend does not trust or escalate privileges |
| **PTH-11** | Direct backend call bypasses gateway | Backend still requires trusted authn/admission |
| **PTH-12** | Multiple Spring SecurityFilterChains | Protected paths not exposed via `permitAll` by wrong ordering |
| **PTH-13** | Custom filter calls AS then Bearer filter calls again | Observability detects double verification |
| **PTH-14** | `with(opaqueToken())` MockMvc passes | Do not treat as a test of real introspection |
| **PTH-15** | AS HTTP 200 `active:true`, valid aud | Proceed to scope/object |
| **PTH-16** | AS HTTP 200 `active:false` | Token invalid 401, no principal created |
| **PTH-17** | AS HTTP 200 `active:true`, wrong aud | RS guard rejects before business logic |
| **PTH-18** | Wrong scope but valid aud | 403 authorization, do not report as inactive |
| **PTH-19** | Valid scope/aud but different tenant/owner | 403/404 per domain policy |
| **PTH-20** | AS HTTP 200 body missing `active` | Protocol failure, no Authentication created |
| **PTH-21** | AS `active` is string `"true"` | Reject malformed schema per strict policy |
| **PTH-22** | AS HTTP 401 due to wrong RS introspection secret | Dependency error, **do not** mark token revoked |
| **PTH-23** | AS HTTP 429 | Rate-limited/bounded retry; never route to unknown issuer |
| **PTH-24** | AS HTTP 500/503 | Retry within budget or fail closed |
| **PTH-25** | AS TLS hostname mismatch | Never disable TLS validation |
| **PTH-26** | AS connect timeout | Bounded failure; never hang servlet indefinitely |
| **PTH-27** | AS read timeout | Bounded failure; never create default principal |
| **PTH-28** | Timeouts/retries across multiple layers | Measure AS attempts; no unbounded retry amplification |
| **PTH-29** | New connection per request | Baseline shows TLS/connection churn; pooling cuts cost |
| **PTH-30** | Connection pool exhausted | Bounded queue/bulkhead; does not hang entire API |
| **PTH-31** | AS response p99 rises | In-flight/threads follow Little's Law; circuit/backpressure work |
| **PTH-32** | L1 fresh positive hit | No L2/AS call; still checks audience/exp |
| **PTH-33** | L1 miss, L2 fresh positive hit | One L1 miss and one L2 hit, one logical verification |
| **PTH-34** | L1/L2 miss | AS called by one leader under normal flow |
| **PTH-35** | L1 cache expired | Not counted as hit; revalidates L2/AS |
| **PTH-36** | L2 Redis timeout | Error metric; do not count as a false miss |
| **PTH-37** | Cache backend invalid schema/context | No principal created; security alert |
| **PTH-38** | T1/T2 same `sub`, different scope/aud | Separate HMAC keys; no principal reuse |
| **PTH-39** | Same token at Orders/Billing | Caller/resource isolation; wrong aud rejected |
| **PTH-40** | Two ASes with identical literal synthetic token | Issuer-specific cache namespace |
| **PTH-41** | Policy projection version changes | Do not reuse old cached authorities violating policy |
| **PTH-42** | Cache key contains raw token | Privacy/security test fails |
| **PTH-43** | Key secret rotated | Cache invalidation/version switch prevents bypass |
| **PTH-44** | Positive entry past `exp` | Do not use, even if Redis key still exists |
| **PTH-45** | Positive TTL extended on hit | Regression fails; fixed deadline |
| **PTH-46** | Positive cache exceeds revocation SLO budget | Regression fails; roll back tuning |
| **PTH-47** | AS revokes token while cache TTL remains | Acceptable if at all only within approved SLO |
| **PTH-48** | Revoke event precedes late cache PUT | CAS/tombstone/generation blocks stale fill when strong invalidation applies |
| **PTH-49** | Redis failover restores old record | Absolute TTL/provenance/revocation controls still apply |
| **PTH-50** | Negative cache hit | Fast deny; **never** treated as successful authorization |
| **PTH-51** | AS outage negative-cached as `active:false` | Regression fails; separate dependency failures |
| **PTH-52** | Random unknown token flood | Bounded negative cache + AS rate protection |
| **PTH-53** | 10 concurrent same-token cache misses | Single-flight 1 leader; followers match outcome |
| **PTH-54** | 10 concurrent different tokens | Not serialized by global lock |
| **PTH-55** | Single-flight leader AS active:false | All followers deny; no principal created |
| **PTH-56** | Single-flight leader AS timeout | All followers fail closed; in-flight cleaned up |
| **PTH-57** | In-flight key by subject only | Regression fails due to cross-token mixing |
| **PTH-58** | In-flight key missing RS caller context | Regression fails because AS metadata may differ |
| **PTH-59** | L2 adds latency under high token churn | Benchmark confirms net gain/loss before rollout |
| **PTH-60** | Async cache write after revocation | No late positive write violating generation |
| **PTH-61** | RS optional Redis down, AS healthy | Direct AS verify within deadline |
| **PTH-62** | Required revocation ledger down | Fail closed; do not bypass ledger |
| **PTH-63** | Cache miss and AS down | No principal; dependency response |
| **PTH-64** | Fresh positive cache hit and AS down | Allowed only within TTL/policy; never extended |
| **PTH-65** | Circuit breaker OPEN and cache miss | Fast-fail; no authenticated guest created |
| **PTH-66** | Orders forwards Orders-aud token to Billing | Billing 401; never accepts original |
| **PTH-67** | Valid RFC 8693 token exchange | New Billing aud, least scope; measure latency separately |
| **PTH-68** | Token exchange denied/down | Never fall back to forwarded Bearer/forged token |
| **PTH-69** | Multi-audience token with unknown recipient | Recipient-set policy independent of membership |
| **PTH-70** | DPoP-bound cached token missing/invalid proof | Reject; never downgrade to Bearer |
| **PTH-71** | DPoP `jti` replay or wrong `ath` | Reject on every request even on introspection cache hit |
| **PTH-72** | mTLS-bound token with cert mismatching `cnf` | Reject binding even on cache hit |
| **PTH-73** | Prometheus metric tag contains token/`sub`/PII | Privacy/cardinality regression fails |
| **PTH-74** | Hit rate rises, revocation lag exceeds SLO | Security gate fails despite improved p95 |
| **PTH-75** | Wrong-audience POST returns 401 yet DB still changes | Critical regression fails: no business side effects |

### Grouping by test tier

- **Unit/security policy:** PTH-15..21, 32..45, 50..52, 70..72.
- **Spring/AS-stub integration:** PTH-02..04, 12..14, 22..28, 33..34, 66..68.
- **Redis/revocation/concurrency:** PTH-35..65 with controlled clocks, failovers, and test barriers.
- **Gateway/E2E + privacy:** PTH-01, 05..11, 69, 73..75.
- **Load/performance:** PTH-29..31, 53..54, 59, 74, grounded in measurements/traffic mix rather than 200 assertions alone.

**Groups can overlap**; not every PTH case is a single unit test. Tests must assert both **instrumentation accuracy** and **unchanged security invariants**, especially when optimizations run across multiple pods/regions.

## 38. Hypothesis-Driven Optimization Workflow: Change One Variable, Measure, and Roll Back

A practical process should follow an **evidence loop**:

```mermaid
flowchart TD
    B["Baseline p95/p99, AS calls, revoke SLO"] --> H["Hypothesis: bottleneck cụ thể"]
    H --> E["Experiment one variable at a time"]
    E --> M["Measure traffic-equivalent before/after"]
    M --> G{"Security gates pass?"}
    G -- "No" --> R["Rollback / fix policy"]
    G -- "Yes" --> P{"Latency/AS-load gains real?"}
    P -- "No" --> R
    P -- "Yes" --> C["Canary + region rollout"]
    C --> O["Monitor revoke + policy denials + p99"]
    O --> B
```

### Examples of testable hypotheses

| Hypothesis | Single-variable experiment | Measurement | Rollback trigger |
| --- | --- | --- | --- |
| AS connection churn | Reuse pooled HTTP client | Handshakes/s, AS RTT, p99 | TLS/connection errors rise |
| Duplicate AS calls from concurrent requests | Enable bounded single-flight | AS leaders vs followers | Memory/wait deadline, wrong context sharing |
| High misses from L1 pod churn | Trial adding L2 | L1/L2 hits, AS call reduction, p99 | L2 overhead > gain or stale/revoke risk |
| Current TTL too short | Increase max TTL **within revocation budget** | AS calls, p95, revocation lag | Revocation SLO approached/violated |
| Retry amplification | Retry only at one adapter layer | AS attempts, error recovery, queues | Verified tokens get too many 503s or retry overload |
| Rising downstream fan-out | Batch domain queries | Number of child RPCs, tail | Object authz/data consistency broken |
| Scope mapping CPU-heavy | Precompile allowlist policy | CPU alloc, profiling | Authority mapping errors/regressions |

**Never change TTL, Redis topology, AS pool, retries, and SecurityFilterChain simultaneously and claim why things improved.** Canarying one change at a time isolates root causes and enables targeted rollbacks.

## 39. Runbook: API Slow Because of the Token Path or an Overloaded AS

### Step 1 — Separate gut feeling from measurement

Determine p50/p95/p99 of protected routes and the baseline under the same traffic mix. Compare routes not requiring introspection (public health only measures platform overhead, not a business comparator) against protected routes; inspect trace waterfalls to separate token verification, AS HTTP, and domain DB.

### Step 2 — Determine what the cache is doing

Check L1/L2 positive/negative hits, misses, expirations, invalid entries, backend errors, capacity evictions, remaining TTL, and single-flight joins. **Is hit rate per lookup or per logical verification?** If two charts use different denominators, do not compare them directly.

### Step 3 — Separate the AS bottleneck from the Redis bottleneck

Did AS HTTP attempts/s jump? Did RTT/connection pool waits/HTTP 429/5xx or caller authentication 401 rise? Did Redis GET p99/memory/evictions rise? Are clients requesting/sending too many one-time tokens? Never raise TTL until you identify the bottleneck.

### Step 4 — Verify authentication security invariants

Test with AS stub synthetic tokens `active:false`, `active:true + wrong aud`, and a request with an invalid DPoP proof. Confirm **no principal is created**, zero domain side effects occur, and no gateway/backend bypass exists. For AS outages, verify fail-closed; never let a "fallback guest" mint `SCOPE_*`.

### Step 5 — Verify revocation freshness

Once the AS revokes a token, is the time until every RS/region denies it within the approved SLO? Is L1/L2 invalidation fan-out working? Can Redis failover or late positive writes resurrect old tokens?

### Step 6 — Isolate optimizations by layer

- **High AS HTTP p99:** check network, pools, TLS, AS DB/state-store, and AS rate limits.
- **High AS attempts, low hits:** inspect churn/TTL/invalidation; test L1/conditional L2/single-flight.
- **High L2 p99:** inspect Redis pool/locality/codec; consider dropping the L2 hop if counterproductive.
- **High p99 despite low AS calls:** inspect business DB/downstream fan-out and servlet thread pools.
- **Retry storm:** reduce retry layers/queues and enforce budgets.
- **AS caller HTTP 401:** check secret rotation/config; do not label user access tokens invalid.

### Step 7 — Run a canary and observe

Canary a small percentage via feature flags/rolling deploys. Keep the same security tests, SLO thresholds, and sufficient sample volume. If cache hits rise while revocation lag exceeds budget, **roll back**. Never put raw tokens/secrets into incident tickets or metrics.

### Step 8 — Write a regression test

Once a bottleneck is found, add a reproducible test: WireMock AS latency injection, fake Clock TTL, concurrency latches, Redis failures, request/AS call counts, and end-to-end HTTP status/no-side-effect checks. Record the new baseline along with its measurement definitions.

## 40. Pre-Production Checklist for Optimizing the Token Hot Path

- [ ] Clearly separate **token issuance**, **token verification**, and **downstream token exchange** as distinct paths.
- [ ] Capture baseline end-to-end p50/p95/p99, AS RTT, L1/L2 latency, AS attempts, and token churn.
- [ ] Never sum hop p95s to compute end-to-end p95; use actual tracing waterfalls.
- [ ] Define a latency budget, AS timeouts, retry budgets, and bounded concurrency/bulkheads.
- [ ] AS introspection uses HTTPS with TLS hostname/CA validation, authenticated RS caller, and connection reuse.
- [ ] AS HTTP 200 `active:false` is rejected, never relying solely on HTTP 200.
- [ ] AS HTTP 401 due to wrong RS caller secret is distinguished from invalid user tokens.
- [ ] AS timeouts/TLS/429/5xx create no Authentication; custom 503 handlers (if contract requires) are tested.
- [ ] Avoid unintentional duplicate AS introspection across gateway, custom filters, and Spring filters.
- [ ] Custom `OpaqueTokenIntrospector` is actually used by `SecurityFilterChain`; tested with raw Bearer via MockMvc.
- [ ] Clients transmit tokens via `Authorization` over TLS, never via URI queries or logs.
- [ ] Never use `with(opaqueToken())` as proof that the AS/cache works.
- [ ] Expected audience and issuer come from trusted server config, never request headers.
- [ ] `scope`/tenant/object owner are checked after token authentication; cached principals never grant business access alone.
- [ ] Positive cache **never** uses raw tokens as keys; HMAC secrets are managed and fingerprints are never logged.
- [ ] Cache keys isolate issuer, RS introspection caller, expected resource, and policy version.
- [ ] Cached principals/values undergo schema/context/expiry validation and protection from mutation/tampering.
- [ ] Positive cache enforces an **absolute deadline** not exceeding `exp`/max TTL/revocation budget; no sliding TTL.
- [ ] Negative cache (if enabled) has bounded TTL/capacity/admission/rate limits and never stores AS errors as inactive.
- [ ] L1/L2 are benchmarked with a realistic traffic mix; never assume L2 always improves latency.
- [ ] Single-flight has per-token/context keys, timeouts, cleanup, and a bounded in-flight map.
- [ ] Retries happen at one primary layer with bounded attempts/backoff, never probing untrusted ASes with raw tokens.
- [ ] Concurrency/pool limits have headroom for mean/p99 and AS throughput capacity.
- [ ] Revocation tests measure **AS commit → last RS denial**, with regional metrics/SLOs.
- [ ] With async invalidation, late positive cache writes/races are tested with generations/CAS when policy requires.
- [ ] Required Redis revocation ledger outage fails closed, never bypassing the ledger.
- [ ] Gateway trusted assertions verify signature/issuer/audience/expiry; client-supplied identity headers are stripped.
- [ ] Downstream services reject forwarded wrong-audience tokens; RFC 8693 Token Exchange is tested when used.
- [ ] DPoP/mTLS sender proofs remain verified on every request, even on introspection cache hits.
- [ ] Micrometer/Prometheus tags use bounded values and never contain tokens, fingerprints, `sub`, user IDs, or secrets.
- [ ] Negative tests cover `active:false`/wrong aud/expired/AS outage/Redis failure/zero business side effects.
- [ ] Load profiles cover cold cache, warm cache, high churn, invalid flood, AS/Redis outage, and revocation.
- [ ] Canary/rollback strategy exists if p99, AS errors, or revocation lag regresses.

## 41. Self-Check Questions and Practice Exercises

1. Why do opaque access tokens require introspection in an AS/RS model whereas self-verifying JWTs may not?
2. Does "optimizing the token hot path" include the client/gateway and downstreams, or only Redis?
3. If a client/RS has a token with `scope=orders.read` but `aud=billing-api`, which optimizations are valid?
4. Why does AS HTTP 200 not prove the token is `active:true`?
5. How does AS HTTP 401 from a wrong RS secret differ from an RS returning 401 Bearer `invalid_token`?
6. Can you sum hop p95s to obtain API p95? Why or why not?
7. At 500 AS requests/s with a 40ms mean RTT, what is the average number of in-flight AS calls per Little's Law?
8. If AS RTT increases 5× while traffic stays constant, what happens to expected waiting connections/threads?
9. Name three causes of high AS calls **not** directly tied to L1/L2 TTL.
10. Why can L2 Redis make cache-miss requests **slower** than direct introspection?
11. In the model with L2 GET 4ms, AS 5ms, and L2 PUT 4ms, what L2 hit probability is required for mean latency to beat direct AS under those assumptions?
12. Does a positive cache hit mean the request is authorized to read any order of that subject?
13. Why must cache keys never use only `sub` or `client_id`?
14. Why should shared-cache keys include `expectedResourceId`/AS caller?
15. Is an HMAC fingerprint safe to put into Prometheus labels?
16. What limit must positive caching of responses with `exp` obey per RFC 7662?
17. Why must TTL never be reset on a positive cache hit?
18. What are the consequences of caching an AS timeout as `active:false`?
19. How does single-flight differ from a positive cache hit?
20. If 10 requests for the same token miss concurrently, which metric proves coalescing worked?
21. Why must single-flight keys separate AS issuer, caller, and resource?
22. Why can a global lock across all tokens become a bottleneck/DoS vector?
23. A revocation event was applied, yet an older positive cache write arrives late; what mechanism must be tested?
24. In Spring Boot code, why does merely adding `positive-ttl: PT5S` to YAML not mean caching is enabled?
25. Why does the existence of `@Bean OpaqueTokenIntrospector` not prove the active filter chain uses it?
26. Which tests should use `with(opaqueToken())`, and which tests must not?
27. Why is the gateway already introspecting a token insufficient reason for the backend to trust `X-Authenticated-User`?
28. Orders wants to call Billing on behalf of a user; how can RFC 8693 satisfy audience rules while cutting repeated work?
29. Can we assume revoking the original token revokes every exchanged token?
30. Why must DPoP proof validation still run on an introspection cache hit?
31. Given 2,400 verifications/s, 1,320 L1 hits, 486 L2 hits, 90 single-flight joins, 504 AS leaders, and 15 retries: compute effective cache hit rate, AS attempts per verification, and AS call reduction.
32. Should a 99% cache hit rate whose revocation lag exceeds the SLO be considered a successful optimization?
33. Why do cache errors need a dedicated metric instead of being counted as misses?
34. Which telemetry dimensions should be kept when comparing latency between Orders and Billing without leaking tokens?
35. If both the AS and Redis suffer an outage, why must you never create a default principal to save uptime?
36. Propose a canary experiment and rollback triggers for increasing positive TTL.

**Key takeaways:** Optimizing the opaque access token hot path means **eliminating redundant verifications and critical-path latency while keeping trust boundaries intact**. Measure client/gateway/RS/AS/cache/downstream accurately, optimize network/TLS/pools/timeouts, use **positive caches with absolute TTLs**, namespace by issuer/RS caller/audience, apply single-flight and bounded retries; **never** accept wrong-audience tokens, skip issuer/scope/object authorization, cache outages as token verdicts, or push revocation lag past the SLO. **Performance is accepted only when end-to-end latency drops, AS load is reasonable, and zero unauthorized acceptances occur.**

**Standards and technical references:**

- RFC 6749 — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 7662 — *OAuth 2.0 Token Introspection*, response, error, caching: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8693 — *OAuth 2.0 Token Exchange*: https://www.rfc-editor.org/rfc/rfc8693.html
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- RFC 8707 — *Resource Indicators for OAuth 2.0*: https://www.rfc-editor.org/rfc/rfc8707.html
- RFC 9110 — *HTTP Semantics*: https://www.rfc-editor.org/rfc/rfc9110.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
- Spring Security — *Servlet OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *Bearer Token Authentication*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html
- Spring Security — *Authentication Architecture*: https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html
- Spring Security — *Testing OAuth 2.0 with MockMvc*: https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html
- Spring Boot — *Actuator Metrics*: https://docs.spring.io/spring-boot/reference/actuator/metrics.html
- Micrometer — *Meters and Registries*: https://docs.micrometer.io/micrometer/reference/concepts/registry.html
- Micrometer — *Timers*: https://docs.micrometer.io/micrometer/reference/concepts/timers.html
- Prometheus — *Query Functions*: https://prometheus.io/docs/prometheus/latest/querying/functions/
- Prometheus — *Histograms and Summaries*: https://prometheus.io/docs/practices/histograms/
- OpenTelemetry — *Semantic Conventions for HTTP*: https://opentelemetry.io/docs/specs/semconv/http/
- WireMock — *Request Matching*: https://wiremock.org/docs/request-matching/
- JUnit 5 — *User Guide*: https://docs.junit.org/current/user-guide/
