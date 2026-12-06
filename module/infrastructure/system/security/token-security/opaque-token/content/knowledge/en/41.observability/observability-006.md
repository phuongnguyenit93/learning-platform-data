# Cache Hit Metrics

**Cache hit rate** is a common metric when a Resource Server (RS) uses an **opaque access token** and must call the **Authorization Server (AS)** via **RFC 7662 Token Introspection**. Instead of querying the AS on every request, the RS can reuse a verified introspection result for a **very short duration and under a safe policy**. This reduces latency, reduces the number of HTTP calls to the AS, and can help the system handle load better. However, **a cache hit does not mean the token is definitely still active at the AS at the current moment**, nor does it mean the request has been authorized to access the resource.

A dashboard showing “**99% cache hit**” can hide many problems: returning an expired principal, keeping a revoked token beyond the SLO, mixing scopes across Resource Servers, having the negative cache filled by an attacker, or only counting lucky hit requests while excluding all errors/bypasses from the denominator. A system can also have a 55% cache hit rate yet be **secure and effective**, because token churn is high and revocation requires a short TTL. Therefore, learning **Cache Hit Metrics** is not about learning how to force a chart to 100%, but about learning exact definitions, instrumentation design, and measuring trade-offs among **latency, AS load, revocation freshness, availability, and security outcome**.

This lesson belongs to the **Observability** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module: understanding opaque access tokens in OAuth 2.0, how they differ from JWTs, verification via introspection, scope, audience, expiration, revocation, caching, and fault tolerance. The direct topic is **cache hit metrics**; examples use Spring Security Servlet, Micrometer/Actuator, Prometheus/Grafana, and JUnit testing. The URLs, tokens, and source code are educational examples; you must verify the exact framework version and security implementation of your system.

> **Core principle:** A cache hit is **the event where a cache lookup returns a record usable under the cache contract**; it is **not** the event where the Authorization Server confirms the token is currently active and is **not** a successful authorization decision. Every metric must clearly attach **tier, lookup outcome, positive/negative type, RS scope, and expiration**. Do **not** record raw tokens, stable fingerprints, `sub`, client secrets, or sensitive claims as metric labels.

## 1. Learning objectives and passing criteria

After this lesson, learners can:

1. Define `hit`, `miss`, `expired`, `bypass`, `cache_error`, and `negative_hit` without overlap.
2. Distinguish **L1 hit rate**, **L2 hit rate**, **end-to-end cache hit rate**, **positive hit rate**, and **AS call reduction**.
3. Build counters/timers with bounded cardinality, avoiding raw tokens or user IDs in tags.
4. Instrument `OpaqueTokenIntrospector` in Spring Security without altering authentication decisions.
5. Create PromQL queries with the right denominators and annotate when data is insufficient for conclusions.
6. Analyze hit metrics alongside **latency, AS errors, `active:false`, token expiration, revocation lag, and cache errors**.
7. Test counters using `SimpleMeterRegistry`, fake caches, and a fixed clock.
8. Partition metrics/cached projections by RS, AS issuer/caller, and policy version **without leaking token identity**.
9. Design dashboards/alerts to detect hit rate changes, stale caches, Redis outages, invalid AS credentials, and fail-open risks.
10. Distinguish **observability** conditions from **security evidence** when evaluating a revocation SLO.

**Content passing criterion:** Given 1,000 token verification requests, 640 L1 hits, 210 L2 hits, 25 coalesced requests, and 125 outbound AS calls, the learner must calculate each rate accurately; do not mistakenly add lookup counts as API request counts, and do not call the 25 coalesced requests cache hits.

## 2. Placing cache hits in the opaque token verification diagram

```mermaid
flowchart TD
    C["Client: Authorization Bearer T"] --> RS["Resource Server / Spring Security"]
    RS --> K["Context-bound HMAC cache key"]
    K --> L1{"L1 in-process cache"}
    L1 -- "fresh hit" --> P["Verify current RS token policy"]
    L1 -- "miss / expired" --> L2{"L2 Redis cache"}
    L2 -- "fresh hit" --> P
    L2 -- "miss / expired" --> SF{"Single-flight request in progress?"}
    SF -- "join" --> W["Wait for verified result"]
    SF -- "leader" --> AS["AS /oauth2/introspect HTTPS"]
    AS --> CHECK{"RFC7662 verdict?"}
    CHECK -- "active=true" --> STORE["Cache positive until absolute deadline"]
    STORE --> P
    CHECK -- "active=false" --> DENY["Invalid token; optional bounded negative cache"]
    CHECK -- "AS unavailable" --> FAIL["Fail closed; no default principal"]
    W --> P
    P --> AUTH["Authorization scope + tenant/object"]
    AUTH --> API["Business API"]
```

**Measurement layers that should be separated:**

- **API request counter:** how many Bearer requests enter protected endpoints.
- **Cache lookup counter:** each request tries reading L1 and may try L2; one request can generate **two lookups**.
- **Terminal resolution counter:** the authoritative source for **one logical token verification** is L1, L2, AS, single-flight, or error.
- **AS HTTP attempt counter:** total requests actually sent over the network to the AS, which can be higher than logical AS verifications due to retries.
- **Authorization outcome counter:** after the token is accepted, the API still checks scope and object; the outcome can be 403 even on a cache hit.

**Separate counters from the start** to avoid the common mistake: “L1 miss + L2 miss = 2 failed requests” when that is actually just **one** request that ultimately needed the AS.

## 3. Distinguishing L1 cache, L2 cache, AS, and negative cache

| Tier/component | Responsibility | What is measured | Trust boundary |
| --- | --- | --- | --- |
| **L1** | In-process cache inside the RS pod | `hit/miss/expired/error` | Verified record, short TTL, current RS/policy |
| **L2** | Shared Redis/Memcached cache | `hit/miss/expired/error` | Issuer/RS caller/resource/policy namespace, TLS/ACL |
| **AS introspection** | Authoritative source of token state | HTTP attempts, latency, active/inactive, dependency errors | RFC 7662, authenticated caller, TLS |
| **Negative cache** | Store `active:false` token verdict for a short TTL if policy allows | Negative hit, size/admission, evictions | **Do not** cache timeouts as inactive |
| **Single-flight** | One leader queries the AS; requests for the same token wait for the result | Joined/wait duration, leader count | Does not verify the token itself, does not extend TTL |
| **Token policy** | Audience/expiry/issuer/binding checks | Policy reject counters | Cache hit does not bypass policy |
| **Authorization** | Scope, method, tenant, owner | Allowed/denied by operation | Not inferred from a cache hit |

**An L1/L2 cache hit does not itself verify “currently active at the AS”.** The cache only reuses **previously verified evidence still within the cache contract duration**. For a token revoked at the AS, there may be a stale window bounded by the revocation SLO; if immediate revocation is required, cache-as-optimization must be adjusted or paired with an appropriate invalidation/authoritative ledger.

## 4. An implementable metric vocabulary

To prevent each team from defining terms differently, specify clearly:

| Lookup result | Counting definition | Counted as a cache hit? |
| --- | --- | --- |
| **`hit` / positive** | Verified positive entry exists **within its absolute deadline**, schema/context match | Yes |
| **`hit` / negative** | Verified `active:false` entry exists within negative TTL, matching namespace | Yes, but **not a successful authentication** |
| **`miss`** | Key not found | No |
| **`expired`** | Record exists but past absolute TTL/`exp`; not used | No |
| **`invalid_entry`** | Value has invalid schema, provenance, policy version, or integrity | No, requires an alert |
| **`error`** | Cache lookup encountered a network/timeout/permission exception | No; **distinct from miss** |
| **`bypass`** | Policy deliberately skips reading cache (high-risk route/no-cache mode) | Does not generate a lookup; measured in a separate counter |
| **`write_success`** | Entry stored successfully | Not a lookup hit |
| **`write_error`** | Cache write failed | Does not itself become an authentication failure if cache is optimization-only |
| **`eviction`** | Cache removes record due to capacity/TTL policy | Not a miss at the time of eviction |
| **`coalesced`** | Request waits for an in-flight AS call for the same key | No: avoids an AS call via single-flight, **not a cache hit** |

**A single lookup must be classified into only one of `hit/miss/expired/invalid_entry/error`** in a consistent evaluation order. If an expired record is encountered, **do not increment both miss and expired**, unless the metric schema **intentionally has two independent dimensions** and consumers clearly understand it.

**After a positive hit, a token failing audience/current policy** must be recorded as **`policy_reject`** at the admission layer, not silently turned into `authorized`. A cache hit only means data was found and passed cache validation.

## 5. Event counters: avoiding double counting within a single request

Minimal design:

```text
oauth.introspection.cache.lookups
  type: monotonic Counter
  tags: tier=l1|l2, result=hit|miss|expired|invalid_entry|error,
        state=positive|negative|none, resource=bounded-service-id
  increments: EXACTLY once per actual cache GET attempt

oauth.introspection.cache.bypass
  type: Counter
  tags: reason=policy|disabled|unsupported_context

oauth.introspection.resolutions
  type: Counter
  tags: source=l1|l2|as|coalesced|unavailable,
        outcome=positive|negative|error
  increments: EXACTLY once per terminal logical verification

oauth.introspection.as.http.requests
  type: Counter
  tags: outcome=success|client_auth_error|rate_limited|server_error|timeout|tls_error
  increments: once PER outbound HTTP attempt, including retries

oauth.introspection.cache.operations.duration
  type: Timer/Histogram
  tags: tier=l1|l2, operation=get|put, outcome=success|error
```

**When using Micrometer**, metric names like `oauth.introspection.cache.lookups` typically export to Prometheus as `oauth_introspection_cache_lookups_total`; a Timer typically exports as `..._seconds_sum/count` (histogram buckets are only present if histogram/SLO bucket publishing is enabled). **The actual exported name depends on the registry/naming convention**; verify against `/actuator/prometheus` instead of assuming.

**Do not use `status=hit` both as a lookup and as an authorization success**. For each metric, document the unit (events, requests, seconds), measurement boundary, labels, and when it increments.

## 6. Per-tier hit rate formulas

For a given observation window and the same label set:

\[
\operatorname{L1HitRate}=
\frac{H_1}{H_1+M_1+E_1+I_1}
\]

Where `H1` is **hit lookups** (positive + negative), `M1` is misses, `E1` is expired, and `I1` is invalid entries. This definition **excludes cache transport errors** from the denominator of “successful lookup outcomes”, though the error rate must be represented separately. If a team wants the denominator to be **all attempted lookups**, add `cache_error` to the denominator and **rename the metric** clearly. Do not mix these two definitions on the same dashboard.

Similarly:

\[
\operatorname{L2HitRate}=
\frac{H_2}{H_2+M_2+E_2+I_2}
\]

The L2 hit rate applies only to **requests that reached L2**, so it can differ substantially from L1. If L1 hit rate is very high, the subset of requests reaching L2 usually has new tokens/high churn; a low L2 hit rate is **not necessarily** a fault.

**Do not calculate hit rate as `hit/(hit+miss)` while forgetting `expired/invalid_entry`**, if the implementation records expired as an independent outcome. For example, 80 hits, 10 misses, and 10 expired → 80% under the definition above, not 88.9%.

## 7. Effective cache hit rate and AS call reduction: two different quantities

Because one Bearer request can query multiple tiers, **effective cache hit rate** answers: **How many logical verifications were resolved by a verified cache instead of waiting on the AS?**

\[
\operatorname{EffectiveCacheHitRate}
=\frac{H_{\mathrm{L1,final}}+H_{\mathrm{L2,final}}}{N_{\mathrm{eligible}}}
\]

`N_eligible` is the logical verifications **eligible for caching under policy**, counted **once per verification**, not the number of cache gets. If negative caching is not allowed to count toward positive effectiveness, separate it:

\[
\operatorname{PositiveCacheHitRate}
=\frac{H_{\mathrm{L1,positive}}+H_{\mathrm{L2,positive}}}{N_{\mathrm{eligible}}}
\]

**Outbound AS attempts** measure actual load on the AS, whereas **single-flight joins** can result in requests having no cache hit yet **not creating a new HTTP AS request**. Therefore:

\[
\operatorname{ASAttemptsPerVerification}
=\frac{N_{\mathrm{AS,HTTP\ attempts}}}{N_{\mathrm{eligible}}}
\]

Do not call `1 - ASAttemptsPerVerification` the hit rate: it includes the effects of single-flight, policy bypass, retries, and errors. If you want to call it “AS offload”, you must document a baseline assuming **no cache and no coalescing**, and separate retries and traffic mix. Reduction in **outbound HTTP attempts** can come from many sources other than caching.

### Denominators that cannot be interchanged

- Total `HTTP 2xx/4xx/5xx requests`: may include public endpoints, requests without tokens, and pre-cache auth failures.
- Total `Bearer authentication attempts`: may include malformed tokens rejected before cache or bypasses.
- Total **cache GET operations**: one request can generate two GETs (L1 then L2).
- Total **eligible logical verifications**: suitable for effective cache hit, provided instrumentation counts exactly once.
- Total **AS HTTP attempts**: each retry is a separate attempt, not identical to a logical verification.

## 8. Arithmetic example: 1,000 verifications, do not mis-sum L1/L2

Suppose in 5 minutes there are **1,000 eligible logical verifications**, all entering L1:

L1: 640 hits (580 positive, 60 negative), 360 misses.
L2 receives only the 360 L1-misses: 210 hits (195 positive, 15 negative), 150 misses.
Among the 150 L2-misses, 25 requests JOIN an in-progress single-flight.
125 requests become AS leaders, each calling the AS exactly once.
Assume no retries and no lookup errors/expired/bypass.

| Quantity | Calculation | Result |
| --- | --- | --- |
| **L1 hit rate** | 640 / 1,000 | **64%** |
| **L2 hit rate** | 210 / 360 | **58.33%** |
| **End-to-end cache hit rate** | (640 + 210) / 1,000 | **85%** |
| **Positive cache hit rate** | (580 + 195) / 1,000 | **77.5%** |
| **Negative cache hit contribution** | (60 + 15) / 1,000 | **7.5%** |
| **Single-flight join share** | 25 / 1,000 | **2.5%** |
| **Outbound AS attempts per verification** | 125 / 1,000 | **12.5%** |

**Mistake A:** calculating (640+210)/(1,000+360) = **62.5%** and calling it the end-to-end hit rate. That calculation measures **hits per cache lookup across all tiers**, not **per logical verification**.

**Mistake B:** averaging (64%+58.33%)/2 = 61.17% and calling it the effective hit rate. The two tiers have different denominators; an unweighted average does not have this meaning.

**Mistake C:** 1,000−125=875 and claiming **875 cache hits**. There are only **850 cache hits**; 25 requests avoided an AS call through **coalescing**.

**Mistake D:** treating 850 hits as 850 **authorized API requests**. Of these, 75 negative hits must **deny authentication**; positive hits can still be rejected by audience/scope/tenant/object authorization.

## 9. A negative cache hit is not a “valid token”

**RFC 7662** returns `HTTP 200 {"active":false}` when a token is not recognized by the AS under the query and caller policy. An RS may store the denial in a short negative cache depending on its threat model. When the token continues to be sent:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client/attacker
    participant RS as Resource Server
    participant CACHE as Negative cache
    participant AS as Authorization Server
    C->>RS: Bearer T_INVALID
    RS->>CACHE: Lookup T_INVALID
    CACHE-->>RS: Miss
    RS->>AS: introspect(T_INVALID)
    AS-->>RS: HTTP 200 active=false
    RS->>CACHE: Store bounded negative verdict
    RS-->>C: 401 invalid_token
    C->>RS: Retry same T_INVALID
    RS->>CACHE: Lookup T_INVALID
    CACHE-->>RS: Hit negative (still valid)
    RS-->>C: 401 invalid_token, no AS call
```

**Metrics must classify**:

- `result=hit, state=negative`: cache helps **reject fast**, does not create an `Authentication`.
- `result=hit, state=positive`: cache holds unexpired verified metadata, yet **policy still applies**.
- `outcome=negative` in terminal resolution is not synonymous with `result=miss`.

If positive and negative are mixed, an attacker spamming the same invalid token can produce a “99% hit rate” while business latency/success rate does not improve, or the negative cache becomes a memory attack vector. Measure **negative cache size, eviction pressure, unknown-token rate, and rate limiting**. Do not put token fingerprints/IDs into labels.

**Do not negative-cache** AS timeouts, HTTP 401 due to wrong RS credentials, HTTP 429/5xx, or TLS errors as `active:false`. These are **verification unavailable**, with no token verdict.

## 10. TTL, `exp`, and revocation: high hit rates come with a freshness budget

An opaque token can be revoked by the AS **while** L1/L2 still hold `active:true`. Positive caching introduces revocation detection delay and must be measured alongside the SLO.

```text
t0  AS trả active=true, exp=T_exp
t1  RS cache positive với absolute deadline D
t2  AS commit revoke token (D có thể chưa tới)
t3  RS positive cache hit còn hạn theo policy -> có thể stale
t4  TTL/invalidation hết hiệu lực cache -> RS hỏi AS
t5  AS trả active=false -> RS 401 invalid_token
```

**RFC 7662 forbids caching an introspection response beyond `exp` when `exp` is present**. In systems with AS revocation/replica lag, the practical `cacheDeadline` needs to be earlier:

```text
cacheDeadline = MIN(
    AS exp - allowedClockSkew,
    firstVerifiedAt + maxPositiveTtl,
    firstVerifiedAt + cachePortionOfRevocationSlo
)
```

**Do not reset `firstVerifiedAt` or the absolute deadline on every cache hit**. A hit can still be rejected by current audience/scope/issuer/DPoP/object policy. **Actual revocation lag** includes cache, AS replica lag, invalidation events, clock/network, and in-flight requests; do not infer the SLO from TTL alone.

### Metrics to measure alongside hit rate

| Metric | Reason |
| --- | --- |
| Positive cache TTL/remaining TTL distribution | See records being reused near their deadline |
| Expired lookup counter | Distinguish misses due to token/cache expiry from never-cached tokens |
| Revocation commit-to-last-RS-denial latency | Measure the real security SLO, not just hit rate |
| Invalidation events received/failed/lag | Catch lost revoke events |
| Stale-fill blocked by generation/CAS | Measure cache write races after revocation |
| Clock skew budget / AS replication lag | Explain gaps between exp/revoke and RS decisions |
| Positive hit authentication denied by new policy | Detect mismatched key/policy projections |

**A “cache hit” metric alone cannot prove a token is still active at the AS**; in practice, it often measures **reliance on a previous verification**.

## 11. Do not maximize hit rate at all costs

| Way to increase cache hits | Immediate effect | Risk |
| --- | --- | --- |
| Increase positive TTL from 5s to 60s | Fewer AS calls, lower latency | Revocations detected more slowly |
| Sliding TTL on hit | Higher long-term hit rate | Token can outlive `exp`/revocation SLO |
| Cache by `sub` instead of token | More hits | Mixes tokens with different aud/scope/binding |
| Share cache between Orders and Billing | Fewer misses | Caller-scoped metadata/policy bleed |
| Cache AS timeout as negative | Fewer AS calls | False 401s, masks AS outages |
| Cache AS timeout as positive | Fewer AS calls | Severe **fail-open** |
| Allow stale positive when Redis/AS is down | Better availability | Revoked/expired tokens continue entering the API |
| Disable cache on high-risk endpoints | Lower hit rate | Revocation freshness may be better |
| Single-flight for the same token | Fewer AS calls without extending TTL | Introduces wait latency/head-of-line to measure |

**Engineering measurement recommendation:** set **hit rate targets alongside** latency SLOs, AS capacity, revocation freshness SLOs, and **zero unauthorized acceptance**; there is no single “80% is safe” number applicable to every system.

## 12. Designing stable metric naming and tags

Proposed observability contract:

| Micrometer name | Type | Bounded tags | When recorded |
| --- | --- | --- | --- |
| `oauth.introspection.cache.lookups` | Counter | tier, result, state, resource | One GET attempted → one terminal lookup outcome |
| `oauth.introspection.cache.writes` | Counter | tier, outcome, state | After each PUT attempt |
| `oauth.introspection.cache.bypass` | Counter | resource, reason | Deliberate non-lookup |
| `oauth.introspection.resolutions` | Counter | source, outcome, resource | One final logical verification |
| `oauth.introspection.as.http.requests` | Counter | as_cluster, outcome | Each outbound HTTP attempt |
| `oauth.introspection.as.duration` | Timer | as_cluster, outcome | HTTP AS round-trip |
| `oauth.introspection.cache.duration` | Timer | tier, operation, outcome | GET/PUT latency |
| `oauth.introspection.cache.entries` | Gauge | tier, state | Estimated positive/negative entries if accessible |
| `oauth.introspection.cache.evictions` | Counter | tier, cause | TTL/size/policy eviction |
| `oauth.introspection.singleflight.join` | Counter | resource | Each follower join |
| `oauth.introspection.singleflight.wait` | Timer | resource, outcome | Follower wait time |
| `oauth.introspection.policy.denied` | Counter | resource, reason | Wrong audience/issuer/exp/binding |
| `oauth.introspection.revocation.lag` | Timer/Histogram | resource, region | Test/probe with a trusted commit timestamp |

**Do not use `oauth.cache.hit_rate` as a counter**: a ratio is a **derived metric** computed from counters over a time window. A precomputed hit rate Gauge can reset/freeze/lack a denominator; PromQL based on `rate(...)` is usually more reliable under continuous scraping.

**Separate AS HTTP results from the AS token-state verdict**: HTTP `200` can contain `active:false`; HTTP `401` due to wrong RS caller credentials is **not** an inactive token. Two separate metrics prevent dashboards from conflating them.

## 13. Tag cardinality: use only controlled value sets

Prometheus and Micrometer create a time series for every combination of tags. For example:

```text
2 tiers
  x 5 lookup results
  x 3 cache states
  x 8 Resource Server ids
= 240 possible series for lookup metric alone
```

240 series is manageable, but adding `tokenId` with millions of values can create a new time series on every request. The same risk applies to `sub`, email, full IP, request ID, `jti`, unbounded `client_id`, or URLs containing object IDs.

| Tag | Should it be used? | Condition |
| --- | --- | --- |
| `tier=l1/l2` | **Yes** | Static enum |
| `result=hit/miss/expired/invalid_entry/error` | **Yes** | Fixed enum |
| `state=positive/negative/none` | **Yes** | Fixed enum |
| `resource=orders-api/billing-api` | **Yes if bounded** | ID from trusted config, bounded count |
| `as_cluster=auth-a/auth-b` | **Yes if bounded** | Do not accept user-supplied URLs |
| `region=apac-a/eu-b` | **Yes if bounded** | By deployment |
| `cache_policy=v1/v2` | Consider | Do not attach continually changing random commit SHAs |
| `route=/api/orders/{id}` | Consider | Route template, not full request path |
| `token`, `token_digest`, `sub`, `email` | **No** | Credential/PII and high-cardinality |
| `client_id` from token | Avoid by default | Can have thousands of clients; separate policy if aggregated |
| `user_ip`, `user_agent` | Do not use as cache-hit label | High-cardinality/privacy |
| `error_description`, exception message | **No** | May contain secrets/tokens/hosts |

**Pragmatic rule:** tag values must come from an **allowlist or enum**; never interpolate request headers, token attributes, or error strings. A cardinality budget must calculate the **product of combinations** for each metric, multiplied by pods/instances, regions, and post-deploy variants.

### Anti-pattern example

```java
// TUYỆT ĐỐI TRÁNH: metrics có một series cho mỗi token.
registry.counter(
    "oauth.introspection.cache.lookups",
    "token", rawOpaqueToken,
    "result", "hit").increment();
```

Do not “fix” this by hashing the token and using it as a tag: a stable hash/fingerprint is still a high-cardinality identifier and can correlate requests across time/systems.

## 14. Privacy and data minimization in observability

**An access token is a bearer credential**: anyone holding the token can try presenting it to a compatible RS. Logging tokens through the application, Redis dumps, traces, `Authorization` header captures, or metric exemplars can lead to replay. “Opaque” only means the string does not self-describe claims; **it does not mean the token is safe to expose publicly**.

Distinguish clearly:

- **Metric tags:** use only outcome/tier/resource/AS cluster/region from trusted configuration.
- **Traces:** can use random correlation/trace IDs, but **do not** attach raw token/`sub`, client secrets, request form bodies, or full principal attributes as span attributes.
- **Security audit:** may require actor ID/tenant under access and retention policies, but store it in a separate data-protected system rather than copying it into metrics.
- **Cache keys:** use an HMAC token fingerprint with a secret and namespace by RS/issuer/caller/policy; **do not emit the key into metric labels or general logs**.
- **AS HTTP client:** redact `Authorization: Basic ...`, form `token=...`, query strings, mTLS material, and response metadata.

A good metric does not need to know **which token** got a cache hit. If you need to debug a specific request, use a **correlation ID** in an access-restricted log channel; never put tokens in URLs or support “debug by raw token”.

## 15. Spring Boot / Micrometer / Actuator: preparing the metric export path

Commonly used dependencies with Spring Boot:

```xml
<!-- Dùng BOM của dự án: không tự chốt version Spring/Micrometer. -->
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
  <groupId>io.micrometer</groupId>
  <artifactId>micrometer-registry-prometheus</artifactId>
  <scope>runtime</scope>
</dependency>
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
```

An `application.yml` configuration:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  metrics:
    tags:
      application: orders-api
    distribution:
      percentiles-histogram:
        oauth.introspection.delegate.duration: true
        oauth.introspection.cache.duration: true

app:
  security:
    expected-audience: orders-api
    cache:
      max-positive-ttl: PT5S
```

**Configuration notes:** `application` is a bounded tag from deployment config. If you want Prometheus to scrape histograms, verify `/actuator/prometheus` has suitable buckets/seconds counts. **Property names and histogram binding behavior may depend on the Spring Boot/Micrometer version**; test your actual deployment and do not claim the lines above guarantee every registry exports identical series.

**Securing Actuator:** Do not indiscriminately expose all management endpoints to the Internet. `/actuator/prometheus` should live on a management network/port with appropriate network ACLs or authentication; **do not make all management routes `permitAll()` just so Prometheus can scrape metrics**. Scrape target configs must also redact credentials.

## 16. Micrometer: building counters from enums/allowlists

A centralized helper prevents callers from arbitrarily attaching tokens to metrics:

```java
package example.observability;

import io.micrometer.core.instrument.MeterRegistry;
import java.util.Set;

public final class CacheMetrics {
    private static final Set<String> RESULTS =
        Set.of("hit", "miss", "expired", "invalid_entry", "error");
    private static final Set<String> STATES =
        Set.of("positive", "negative", "none");
    private static final Set<String> TIERS =
        Set.of("l1", "l2");

    private final MeterRegistry registry;
    private final String resource; // Trusted bounded deployment config.

    public CacheMetrics(MeterRegistry registry, String resource) {
        if (resource == null ||
            !Set.of("orders-api", "billing-api", "inventory-api")
                .contains(resource)) {
            throw new IllegalArgumentException("Unexpected resource tag");
        }
        this.registry = java.util.Objects.requireNonNull(registry);
        this.resource = resource;
    }

    public void lookup(String tier, String result, String state) {
        if (!TIERS.contains(tier) ||
                !RESULTS.contains(result) ||
                !STATES.contains(state)) {
            throw new IllegalArgumentException("Unbounded metric tag");
        }
        registry.counter(
            "oauth.introspection.cache.lookups",
            "tier", tier,
            "result", result,
            "state", state,
            "resource", resource
        ).increment();
    }

    public void write(String tier, String outcome) {
        if (!TIERS.contains(tier) ||
            !Set.of("success", "error", "skipped").contains(outcome)) {
            throw new IllegalArgumentException("Unbounded write tag");
        }
        registry.counter("oauth.introspection.cache.writes",
            "tier", tier, "outcome", outcome, "resource", resource)
            .increment();
    }
}
```

**Fixed metric values and metric names; enum tags only.** `resource` comes from trusted configuration, not from `X-Audience`/`Host`. The helper code intentionally shows three illustrative resources; production implementations can use a **validated service catalog**, rather than hardcoding and expanding per request.

**Do not call `Counter.builder(...)` with a token string in the name, tags, or description.** Do not create a `cache_hit_<resource>_<user>` counter per user.

## 17. Choosing the exact “measurement boundary” before writing code

Suppose a custom cache decorator calls:

```text
GET L1
  -> L1 hit positive -> validate audience/current deadline -> return principal
  -> L1 miss -> GET L2
      -> L2 hit negative -> reject token
      -> L2 miss -> AS introspection -> active true or false
```

If you instrument at the outermost **`OpaqueTokenIntrospector.introspect(...)`** and only count “success/exception”, you will not know:

- Whether the token was verified from cache or the AS.
- Whether an L1 miss proceeded to L2.
- Whether a 401 came from the **negative cache** or AS `active:false`.
- Whether caching encountered a network error or was deliberately bypassed.
- Whether an AS HTTP 401 caused by wrong RS caller credentials was recorded as negative.

**Therefore:**

1. **Measure `cache.lookups` at the actual GET point**, after the outcome is classified.
2. Measure `cache.writes` after the PUT result.
3. Measure `resolutions` **once** after a terminal verification decision is reached.
4. Measure **AS HTTP attempts** in the HTTP client/adapter, rather than inferring them from delegate invocations if the adapter has retries/circuit breakers.
5. Measure **authorization outcome** at SecurityFilterChain/Method Security, without lumping it into cache hits.
6. Measure cache expiry/revocation freshness using a separate policy clock/event stream, without inferring it from `result=hit`.

**A single request can generate multiple observability events but only one terminal resolution**. Documentation/dashboards must clearly state the measurement unit on each row.

## 18. Java illustration: semantically safe observed positive cache decorator

The following example implements only **L1 positive caching** with a **trusted context-bound key**, without implementing negative caching, Redis, single-flight, or AS retries. Its purpose is to illustrate **where to record metrics** and how to use `Clock`, `exp`, audience, and absolute TTL. Cache/keyer interfaces require safe production implementations.

```java
package example.security;

import example.observability.CacheMetrics;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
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

public final class ObservedCachingIntrospector implements OpaqueTokenIntrospector {

    public record PositiveEntry(
            OAuth2AuthenticatedPrincipal principal, Instant deadline) {
        public PositiveEntry {
            Objects.requireNonNull(principal);
            Objects.requireNonNull(deadline);
        }
    }

    public interface PositiveCache {
        Optional<PositiveEntry> get(String opaqueHmacKey);
        void put(String opaqueHmacKey, PositiveEntry entry);
    }

    public interface ScopedKeyer {
        String keyFor(String rawOpaqueToken);
    }

    private final OpaqueTokenIntrospector asDelegate;
    private final PositiveCache cache;
    private final ScopedKeyer keyer;
    private final CacheMetrics cacheMetrics;
    private final MeterRegistry registry;
    private final Clock clock;
    private final Duration maxPositiveTtl;
    private final String expectedAudience;

    public ObservedCachingIntrospector(
            OpaqueTokenIntrospector asDelegate,
            PositiveCache cache,
            ScopedKeyer keyer,
            CacheMetrics cacheMetrics,
            MeterRegistry registry,
            Clock clock,
            Duration maxPositiveTtl,
            String expectedAudience) {
        this.asDelegate = Objects.requireNonNull(asDelegate);
        this.cache = Objects.requireNonNull(cache);
        this.keyer = Objects.requireNonNull(keyer);
        this.cacheMetrics = Objects.requireNonNull(cacheMetrics);
        this.registry = Objects.requireNonNull(registry);
        this.clock = Objects.requireNonNull(clock);
        if (maxPositiveTtl == null || maxPositiveTtl.isZero()
                || maxPositiveTtl.isNegative()) {
            throw new IllegalArgumentException("Positive TTL required");
        }
        if (expectedAudience == null || expectedAudience.isBlank()) {
            throw new IllegalArgumentException("Expected aud required");
        }
        this.maxPositiveTtl = maxPositiveTtl;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // ScopedKeyer phải dùng HMAC + issuer/RS-caller/resource/policy
        // và KHÔNG lưu raw token trong key.
        String key = keyer.keyFor(token);
        try {
            Optional<PositiveEntry> found = cache.get(key);
            if (found.isPresent()) {
                PositiveEntry entry = found.get();
                if (clock.instant().isBefore(entry.deadline())) {
                    try {
                        verifyAdmission(entry.principal());
                    } catch (BadOpaqueTokenException badCacheEntry) {
                        cacheMetrics.lookup("l1", "invalid_entry", "none");
                        throw badCacheEntry; // Không fail-open.
                    }
                    cacheMetrics.lookup("l1", "hit", "positive");
                    return entry.principal();
                }
                cacheMetrics.lookup("l1", "expired", "none");
            } else {
                cacheMetrics.lookup("l1", "miss", "none");
            }
        } catch (CacheTransportException unavailable) {
            // Chỉ hợp lệ nếu cache là optimization,
            // KHÔNG phải authoritative revocation ledger.
            cacheMetrics.lookup("l1", "error", "none");
        }

        OAuth2AuthenticatedPrincipal principal = introspectAtAs(token);
        verifyAdmission(principal);
        Instant deadline = cacheDeadline(principal);
        if (deadline != null && clock.instant().isBefore(deadline)) {
            try {
                cache.put(key, new PositiveEntry(principal, deadline));
                cacheMetrics.write("l1", "success");
            } catch (CacheTransportException unavailable) {
                cacheMetrics.write("l1", "error");
                // AS đã xác minh thành công; cache optional được bỏ qua.
            }
        } else {
            cacheMetrics.write("l1", "skipped");
        }
        return principal;
    }

    private OAuth2AuthenticatedPrincipal introspectAtAs(String token) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "error";
        try {
            OAuth2AuthenticatedPrincipal p = asDelegate.introspect(token);
            if (p == null) {
                throw new OAuth2IntrospectionException(
                    "AS delegate returned no verified principal");
            }
            outcome = "active";
            return p;
        } catch (BadOpaqueTokenException inactive) {
            outcome = "inactive";
            throw inactive;
        } finally {
            sample.stop(Timer.builder(
                    "oauth.introspection.delegate.duration")
                .tag("outcome", outcome)
                .register(registry));
        }
    }

    private void verifyAdmission(OAuth2AuthenticatedPrincipal p) {
        Object aud = p.getAttribute("aud");
        boolean matches = false;
        if (aud instanceof String one) {
            matches = expectedAudience.equals(one);
        } else if (aud instanceof Collection<?> many && !many.isEmpty()) {
            matches = many.stream().allMatch(v ->
                v instanceof String s && !s.isBlank())
                && many.contains(expectedAudience);
        }
        if (!matches) {
            throw new BadOpaqueTokenException("Invalid token for resource");
        }
        Instant exp = parseExp(p.getAttribute("exp"));
        if (exp != null && !clock.instant().isBefore(exp)) {
            throw new BadOpaqueTokenException("Expired token");
        }
    }

    private Instant cacheDeadline(OAuth2AuthenticatedPrincipal p) {
        Instant now = clock.instant();
        Instant exp = parseExp(p.getAttribute("exp"));
        if (exp == null) return null; // Chưa có expiry contract: skip cache.
        Instant maxTtlDeadline = now.plus(maxPositiveTtl);
        return exp.isBefore(maxTtlDeadline) ? exp : maxTtlDeadline;
    }

    private static Instant parseExp(Object raw) {
        if (raw == null) return null;
        if (raw instanceof Instant instant) return instant;
        if (raw instanceof Long seconds) {
            return Instant.ofEpochSecond(seconds);
        }
        if (raw instanceof Integer seconds) {
            return Instant.ofEpochSecond(seconds.longValue());
        }
        throw new OAuth2IntrospectionException("Invalid exp metadata");
    }
}

// Project-specific, ví dụ này chỉ định nghĩa loại lỗi cache.
// Viết thành file riêng khi triển khai thực tế.
class CacheTransportException extends RuntimeException {
    CacheTransportException(String message) { super(message); }
}
```

**Limitations and checks needed for this example:**

- The snippet above **does not build a safe cache key**: `ScopedKeyer` needs an HMAC and namespace implementation (next section). Do not use `token` directly as a key.
- When `exp` is missing, the code **does not positive-cache**, but can accept an `active:true` token verified by the AS if RS policy allows missing `exp`. If the application requires `exp` for authn, switch to fail-closed; do not assume RFC 7662 mandates the field.
- Every cache access must honor **absolute TTL**, cache size limits, schema/codec validation, and evictions. A real implementation must bind `maxPositiveTtl` to the **revocation SLO/AS lag**.
- Only catch **`CacheTransportException`** when the cache is optional. Do not catch all `RuntimeException`s and fall back to the AS: bugs/integrity failures must be investigated, and Redis acting as a mandatory revocation ledger **cannot be bypassed**.
- `verifyAdmission` illustrates audience/expiry; it does not check issuer, client/tenant policy, DPoP/mTLS sender proof, or scope/object. Those layers need separate tests.
- `OAuth2AuthenticatedPrincipal` and attributes/authorities in cache need a **deep-enough immutable projection**, validated for schema/provenance, rather than reusing a mutable record and letting one request alter another request's permissions. Cache payloads must restrict fields and protect confidentiality.
- The `oauth.introspection.delegate.duration` timer measures **delegate invocation**, **not necessarily** a single AS HTTP attempt; if the adapter retries, outbound call counts differ. L2, negative cache, single-flight, and terminal resolution metrics must be instrumented where they actually occur.
- `CacheTransportException` and the record are part of the example code in the same listing to explain the contract; a project should split files/classes and handle `Instant` overflow, nulls, and malformed AS schemas per implementation standards.
- **Do not treat this code as production-ready caching**; it clarifies measurement boundaries and error classification and does not replace dedicated security testing/QA.

## 19. HMAC cache keys: reducing credential leakage without inflating metric cardinality

A key needs a **trusted namespace** and a keyed fingerprint, for example:

```text
namespace = (trustedIssuerId,
             authenticatedIntrospectionCallerId,
             expectedResourceId,
             policyProjectionVersion)
fingerprint = HMAC-SHA256(cacheKeySecret, rawOpaqueToken)
cacheKey = encode(namespace) + ":" + base64url(fingerprint)
```

To illustrate the fingerprint mechanism in Java:

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

final class TokenFingerprint {
    static String hmacSha256(byte[] keySecret, String rawToken) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(keySecret, "HmacSHA256"));
            byte[] digest = mac.doFinal(
                rawToken.getBytes(StandardCharsets.UTF_8));
            return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(digest);
        } catch (java.security.GeneralSecurityException ex) {
            throw new IllegalStateException("HMAC unavailable", ex);
        }
    }
}
```

**The HMAC key must be safeguarded like a secret**, with a rotation/cache invalidation plan; do not use hardcoded keys. `Mac` is not thread-safe: create an instance per invocation or manage it properly. The function only generates the fingerprint; **the caller must add the trusted namespace** (issuer/RS caller/resource/policy) using unambiguous encoding, and cache values must be protected with TLS/ACL/integrity.

**Do not record `fingerprint` in tags, request logs, or trace attributes**. HMAC only reduces the risk of raw tokens appearing in cache keys; it does not turn the key into publicly safe information or into an access token validator.

## 20. Prometheus and Micrometer: actual metric names must be verified

Once the application is instrumented and the management endpoint is exposed securely, Prometheus output may look like:

```text
# HELP oauth_introspection_cache_lookups_total ...
# TYPE oauth_introspection_cache_lookups_total counter
oauth_introspection_cache_lookups_total{tier="l1",result="hit",state="positive",resource="orders-api"} 580
oauth_introspection_cache_lookups_total{tier="l1",result="hit",state="negative",resource="orders-api"} 60
oauth_introspection_cache_lookups_total{tier="l1",result="miss",state="none",resource="orders-api"} 360

oauth_introspection_cache_lookups_total{tier="l2",result="hit",state="positive",resource="orders-api"} 195
oauth_introspection_cache_lookups_total{tier="l2",result="hit",state="negative",resource="orders-api"} 15
oauth_introspection_cache_lookups_total{tier="l2",result="miss",state="none",resource="orders-api"} 150
```

This is a **synthetic snapshot** for the example in Section 8; it is not output captured from a running app. In Prometheus, metric names may be suffixed/normalized depending on the Micrometer version and naming convention. If you use a Micrometer `Counter` whose name ends in `.total`, **check whether the registry appends another `_total`** to avoid misnaming.

**Counters are cumulative** and should not be subtracted across two arbitrary timestamps that might span a restart; use `rate(...)` or `increase(...)` over an appropriate window to handle counter resets. Add clearly named recording rules for ratios instead of storing a snapshot like “hit rate = 0.85” in a counter.

## 21. PromQL: L1/L2 hit rates with defined denominators

Assume the exporter names the metric `oauth_introspection_cache_lookups_total`, results are `hit/miss/expired/invalid_entry/error`, and each lookup records **exactly one** result.

### L1 hit rate — processable lookups only

```promql
sum(rate(oauth_introspection_cache_lookups_total{
  tier="l1",result="hit"
}[5m]))
/
clamp_min(
  sum(rate(oauth_introspection_cache_lookups_total{
    tier="l1",result=~"hit|miss|expired|invalid_entry"
  }[5m])),
  1e-9
)
```

### L2 hit rate — only lookups that actually queried L2

```promql
sum(rate(oauth_introspection_cache_lookups_total{
  tier="l2",result="hit"
}[5m]))
/
clamp_min(
  sum(rate(oauth_introspection_cache_lookups_total{
    tier="l2",result=~"hit|miss|expired|invalid_entry"
  }[5m])),
  1e-9
)
```

**Do not average L1 and L2**. If you want end-to-end effectiveness, you need a terminal resolution metric counted per **logical verification**, not using the total cache-GET denominator.

### Positive hit share across all L1 lookups

```promql
sum(rate(oauth_introspection_cache_lookups_total{
  tier="l1",result="hit",state="positive"
}[5m]))
/
clamp_min(
  sum(rate(oauth_introspection_cache_lookups_total{
    tier="l1",result=~"hit|miss|expired|invalid_entry"
  }[5m])),
  1e-9
)
```

### Cache error rate — **denominator includes error**

```promql
sum(rate(oauth_introspection_cache_lookups_total{
  tier="l2",result="error"
}[5m]))
/
clamp_min(
  sum(rate(oauth_introspection_cache_lookups_total{
    tier="l2",result=~"hit|miss|expired|invalid_entry|error"
  }[5m])),
  1e-9
)
```

**Note on `clamp_min(...,1e-9)`:** this avoids division by zero in demos; it **does not turn no traffic into sufficient data**. Dashboards must surface **no data/low sample volume** states, especially on newly deployed RS instances or when scrape targets are lost.

## 22. PromQL: effective hit rate, negative share, and AS load

**Precondition:** the application instruments `oauth.introspection.resolutions` **exactly once per eligible logical verification**; `source` can be `l1`, `l2`, `as`, `coalesced`, `unavailable`, and `outcome` is `positive`, `negative`, or `error`.

### Effective hit rate from cache, including positive and negative

```promql
sum(rate(oauth_introspection_resolutions_total{
  source=~"l1|l2",outcome=~"positive|negative"
}[5m]))
/
clamp_min(
  sum(rate(oauth_introspection_resolutions_total{
    source=~"l1|l2|as|coalesced|unavailable"
  }[5m])),
  1e-9
)
```

### Positive cache hit share, without negative attempts inflating the chart

```promql
sum(rate(oauth_introspection_resolutions_total{
  source=~"l1|l2",outcome="positive"
}[5m]))
/
clamp_min(
  sum(rate(oauth_introspection_resolutions_total{
    source=~"l1|l2|as|coalesced|unavailable"
  }[5m])),
  1e-9
)
```

### Negative cache contribution

```promql
sum(rate(oauth_introspection_resolutions_total{
  source=~"l1|l2",outcome="negative"
}[5m]))
/
clamp_min(
  sum(rate(oauth_introspection_resolutions_total{
    source=~"l1|l2|as|coalesced|unavailable"
  }[5m])),
  1e-9
)
```

### AS HTTP attempts per eligible verification

```promql
sum(rate(oauth_introspection_as_http_requests_total[5m]))
/
clamp_min(
  sum(rate(oauth_introspection_resolutions_total[5m])),
  1e-9
)
```

**Caveat on the last query:** if the HTTP client performs retries, the numerator can exceed the number of logical verifications; if there are cache bypasses or requests rejected before the introspection step, ensure the denominator and instrumentation scope match. The ratio can be **greater than 1**, which is not a Prometheus bug.

### Breakdown by resource, without invalid label “joins”

```promql
sum by (resource) (
  rate(oauth_introspection_resolutions_total{
    source=~"l1|l2",outcome="positive"
  }[5m])
)
/
clamp_min(
  sum by (resource) (
    rate(oauth_introspection_resolutions_total[5m])
  ),
  1e-9
)
```

**Per-resource calculation is valid only when both numerator and denominator share the `resource` label**. If L2 lookups have a `resource` tag while terminal resolutions do not, you cannot divide per resource with ad-hoc PromQL. Do not “fix” that by adding raw tokens or `client_id` as a join key.

## 23. AS latency, cache latency, and end-to-end authentication latency

A cache hit reduces the **number of network hops**, but actual Bearer authentication time has several components:

```text
Bearer HTTP request
  -> HTTP header parsing
  -> L1 lookup (local)
  -> L2 lookup (network, optional)
  -> single-flight wait (optional)
  -> AS TLS/HTTP introspection (optional)
  -> JSON decoding + metadata policy
  -> Spring Authentication conversion
  -> scope/object authorization
  -> application handler
```

### Distinguishing timers

| Timer | Start/end | Excludes |
| --- | --- | --- |
| `cache.duration{tier=l1,operation=get}` | L1 GET until result received | AS HTTP, business handler |
| `cache.duration{tier=l2,operation=get}` | Redis GET round-trip | AS call |
| `delegate.duration{outcome}` | `introspect()` delegate call | May include multiple HTTP attempts if delegate retries |
| `as.http.duration` | Each outbound AS HTTP request | Local cache |
| `singleflight.wait` | Follower waiting for verified result | Does not prove cache hit |
| `http.server.requests` | End-to-end HTTP server request | Must separate authentication vs business to attribute causes |

**Timer histogram buckets** must be enabled if you want Prometheus p95/p99 via `histogram_quantile`:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(oauth_introspection_delegate_duration_seconds_bucket{
      outcome="active"
    }[5m])
  )
)
```

If bucket metrics do not exist, enable histogram/SLO publishing in Micrometer; **do not apply `histogram_quantile` to `_sum`/`_count` arbitrarily**. Quantiles cannot be summed or averaged across pods like ordinary sums; bucket aggregation by `le` is the right approach.

**p95 auth latency may drop while the revocation SLO degrades** if TTL increases. You must observe **both latency and freshness**, and not finalize tuning based on performance alone.

## 24. Dashboard: a single page is more than one cache ratio

Suggested dashboard layout for analyzing opaque token introspection:

| Panel group | Charts | Operational question |
| --- | --- | --- |
| **Traffic** | Eligible verifications/s; Bearer auth failures/s | Is the traffic mix changing? |
| **L1/L2 cache** | L1/L2 hit rates; miss/expired/error; positive vs negative | Which cache tier is helping? |
| **Effective hit** | Positive/effective hits per logical verification | Is there double-counting? |
| **AS dependency** | HTTP attempts/s; active:false ratio; HTTP 401 caller error; 429/5xx | Is the AS overloaded or are many tokens invalid? |
| **Latency** | L1/L2 p95, delegate p95, AS HTTP p95, end-to-end authn | Where does the cache reduce delay? |
| **Cache health** | Entry counts, evictions, memory, connection-pool errors, saturation | Is the cache healthy or just being skipped? |
| **Security freshness** | Remaining TTL, revoke lag p95/p99/max, invalidation event failures | Are revoked tokens kept past the SLO? |
| **Policy** | Audience mismatch, local expired denial, insufficient scope | Do cache hits lead to authorization denials? |
| **Privacy/quality** | Sensitive logging violations, unexpected cardinality/series churn | Is data leaking or is there an instrumentation bug? |

**Each critical panel should break down by RS/region/AS cluster** using bounded tags. An “all services sum” dashboard can mask a failing Billing cluster when Orders has high traffic.

### Guide to reading three curves simultaneously

1. **Hit rate drops + AS calls rise + AS latency rises:** cache misses/churn/TTL changes may be driving AS load; investigate.
2. **Hit rate high + negative hits rise + 401s rise:** a client may be retrying invalid tokens or an attacker may be probing, not auth successes.
3. **Hit rate high + revoke lag rises:** caching is too long or invalidation is broken; this may be a security incident.
4. **Hit rate is 0 + cache errors rise + AS calls do not rise:** a circuit breaker or the AS may also be failing, or metrics are broken; do not conclude “no one is using the API”.
5. **Hit rate jumps to 100% + eligible traffic drops sharply:** the denominator is too small; not enough evidence of improvement.

## 25. Alerting: use conditional thresholds to avoid false alarms

Several **alerting principles**, not thresholds applicable to every organization:

- **Data-quality guard:** missing metrics/scrapes, counters stuck while traffic exists, unknown outcome enums, cardinality explosion.
- **Cache degradation:** L2 error ratio exceeds baseline **and** lookup volume is large enough to be meaningful; cross-check Redis health.
- **AS pressure:** outbound AS attempts/s rise alongside cache misses and p95 AS latency.
- **Credential rotation:** AS HTTP 401 for the RS caller increases—usually a configuration/secret error rather than expired user tokens.
- **Security SLO:** revoke commit-to-last-RS-denial exceeds the approved budget **regardless of how good the hit rate is**.
- **Unexpected negative hits:** negative hit share spikes, unknown-token count rises, or eviction pressure is high.
- **Policy anomaly:** cached positives are rejected by guards for wrong audience/issuer/policy version; investigate cache namespace/integrity.
- **Fail-open signal:** any unauthorized business access after an AS/Redis outage is high severity; metrics should pair with synthetic E2E audits, not just look at ratios.

### Example PromQL alert conditioned on sufficient traffic

```promql
(
  sum(rate(oauth_introspection_cache_lookups_total{
    tier="l2",result="error"
  }[10m]))
  /
  clamp_min(
    sum(rate(oauth_introspection_cache_lookups_total{
      tier="l2",result=~"hit|miss|expired|invalid_entry|error"
    }[10m])),
    1e-9
  )
) > 0.02
and
sum(increase(oauth_introspection_cache_lookups_total{
  tier="l2"
}[10m])) > 200
```

In this example, **2% and 200 lookups/10 minutes are illustrative parameters only**; calibrate them against your baseline, AS dependency impact, and organizational SLO. **If a metric has resource/region labels and you want per-resource alerts, keep `by(resource)` consistent on both sides**, rather than using a system-wide sum that hides a failing region.

**A standalone “low cache hit rate” alert should not page as a security incident**. A policy lowering TTL to improve revocation freshness may intentionally yield a low hit rate. Alerts must combine impact + sufficient sample volume.

## 26. Single-flight and retries: why AS offload does not equal cache hits

**Single-flight/coalescing** combines concurrent requests with the same token context into one HTTP AS call:

```mermaid
sequenceDiagram
    autonumber
    participant A as RS request A (leader)
    participant B as RS request B (follower)
    participant C as RS request C (follower)
    participant AS as Authorization Server
    A->>AS: Introspect T1
    B->>A: Join in-flight verification T1
    C->>A: Join in-flight verification T1
    AS-->>A: active=true, aud=orders-api
    A-->>B: Verified result within policy
    A-->>C: Verified result within policy
```

**Accurate accounting:** A, B, and C may all have **L1/L2 misses** yet produce only **1 AS HTTP attempt**. The two followers should increment `singleflight.join` and terminal resolution `source=coalesced`; do not increment `cache.hit` if they did not receive the record from the cache.

**HTTP client retries** do the opposite: one logical verification can generate **2 or 3 AS HTTP attempts** due to timeouts/429/5xx. You cannot calculate hit rate as `1 - as_http_attempts/requests` if retries are not measured and excluded.

**Single-flight security:** the key must separate issuer, RS caller, expected audience, and policy/binding context. Do not coalesce token verification between Orders and Billing if caller-specific metadata differs. When the leader fails due to an AS outage, followers **do not receive a fallback principal**; all requests must fail closed.

## 27. Multi-RS cache metrics: avoid “hit” meaning use of another RS's data

**RFC 7662** allows the AS to return introspection metadata tailored to the caller. The same opaque token T can behave as:

```text
Orders RS caller -> AS: active=true, aud=orders-api
Billing RS caller -> AS: active=false

Hoặc:
Billing RS caller -> AS: active=true, aud=orders-api
Billing vẫn phải reject wrong audience!
```

**A safe cache key** needs at least the following separation:

```text
trustedIssuerId
authenticatedIntrospectionCallerId
expectedResourceId
policyProjectionVersion
HMAC(cacheSecret, token)
```

**Metrics only record `resource=orders-api/billing-api` from server config**. Do not attach keys, raw tokens, `sub`, or client-supplied `aud` into tags.

### Scenarios that must be monitored

| Scenario | What to measure | Meaning |
| --- | --- | --- |
| High Orders L2 hits | Hits per resource | Normal if TTL/metadata are valid |
| Billing L2 hit with Orders positive record | `invalid_entry`/policy reject, security alert | Broken cache context isolation |
| Orders and Billing share caller credentials | Separate `resource` tags, cache namespaces still separated | Shared caller must not cause shared cache projections |
| Multi-AS cluster rotation | Bounded AS cluster/issuer dimension | No cross-issuer cache reuse |
| Redis failover rolls back old data | Expired/invalid records, revoke probes | Are TTL/invalidation guarantees violated? |
| Policy version rollout | Cache invalid entries rise | Schema migration/invalidation needed, do not allow stale reuse |

**A high hit rate is not a good sign if cached results are used for the wrong resource.** Instrumentation should **count security rejections** and raise alerts, rather than recording a “successful cache hit” and hiding a wrong-audience token.

## 28. AS `active:false`, revocation, and AS outages: three different outcomes

An observability pipeline must distinguish:

| AS interaction | Token verdict available? | Outcome metric | Suggested client-visible status |
| --- | --- | --- | --- |
| HTTP 200 `active:true` | Yes, token recognized by AS at call time | `active` | Proceed to aud/scope/object |
| HTTP 200 `active:false` | Yes, token not recognized by AS for caller | `inactive` | 401 `invalid_token` |
| HTTP 401 due to wrong Basic/mTLS introspection caller | **No user token verdict** | `client_auth_error` | Fail-closed, custom 5xx/503 |
| HTTP 429/503 | No | `rate_limited/server_error` | Fail-closed, bounded retry/backoff |
| Timeout/TLS validation error | No | `timeout/tls_error` | Fail-closed, do not disable TLS |
| Negative cache hit | Cached denial under contract | `negative_hit` | 401, no AS call |
| Positive cache hit | Cached previous unexpired positive evidence | `positive_hit` | Token/resource authorization still required |

**Do not turn an AS HTTP 401 into a negative cache hit** just to make the dashboard look nicer. An AS caller auth failure must trigger a **secret rotation/configuration** alert, not force clients to mass-refresh OAuth tokens.

**An AS HTTP 200 metric only measures network success**, not token `active` state: measure parser/verdict after reading JSON. The RFC 7662 response field `active` has type Boolean, with other fields per contract; malformed JSON is a protocol/error condition, not a revoked token.

## 29. Testing counters with SimpleMeterRegistry

Micrometer provides `SimpleMeterRegistry` to unit test **exact increment counts** without running Prometheus.

```java
package example.observability;

import static org.junit.jupiter.api.Assertions.*;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class CacheMetricsTest {
    @Test
    void eachLookupHasExactlyOneOutcome() {
        try (var registry = new SimpleMeterRegistry()) {
            var metrics = new CacheMetrics(registry, "orders-api");

            metrics.lookup("l1", "miss", "none");
            metrics.lookup("l1", "hit", "positive");
            metrics.lookup("l1", "hit", "negative");
            metrics.lookup("l2", "error", "none");

            assertEquals(1.0, registry.get(
                "oauth.introspection.cache.lookups")
                .tags("tier", "l1", "result", "miss",
                      "state", "none", "resource", "orders-api")
                .counter().count());

            assertEquals(1.0, registry.get(
                "oauth.introspection.cache.lookups")
                .tags("tier", "l1", "result", "hit",
                      "state", "positive", "resource", "orders-api")
                .counter().count());

            assertEquals(1.0, registry.get(
                "oauth.introspection.cache.lookups")
                .tags("tier", "l1", "result", "hit",
                      "state", "negative", "resource", "orders-api")
                .counter().count());

            assertEquals(1.0, registry.get(
                "oauth.introspection.cache.lookups")
                .tags("tier", "l2", "result", "error",
                      "state", "none", "resource", "orders-api")
                .counter().count());
        }
    }

    @Test
    void rejectsUnknownUnboundedTagValues() {
        try (var registry = new SimpleMeterRegistry()) {
            var metrics = new CacheMetrics(registry, "orders-api");
            assertThrows(IllegalArgumentException.class,
                () -> metrics.lookup("l1", "T_RAW_TOKEN", "none"));
            assertThrows(IllegalArgumentException.class,
                () -> metrics.lookup("l3", "hit", "positive"));
            assertThrows(IllegalArgumentException.class,
                () -> new CacheMetrics(registry, "user-supplied-resource"));
        }
    }
}
```

**What this helper unit test does not prove:** that the production cache instruments at the right place; calling `metrics.lookup(...)` manually only tests the metric API/tags. You must also add tests for the real **ObservedCachingIntrospector** and verify how many times the cache/AS is called.

## 30. JUnit: cache miss → write → hit, and expired entries not counted as hits

Example fake in-memory positive cache for testing (in the same package as `ObservedCachingIntrospector`):

```java
package example.security;

import example.observability.CacheMetrics;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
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
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

import static org.junit.jupiter.api.Assertions.*;

class ObservedCachingIntrospectorTest {
    static final class FakeCache
            implements ObservedCachingIntrospector.PositiveCache {
        final Map<String, ObservedCachingIntrospector.PositiveEntry> entries =
            new ConcurrentHashMap<>();

        @Override
        public Optional<ObservedCachingIntrospector.PositiveEntry> get(String key) {
            return Optional.ofNullable(entries.get(key));
        }

        @Override
        public void put(
                String key, ObservedCachingIntrospector.PositiveEntry entry) {
            entries.put(key, entry);
        }
    }

    @Test
    void firstMissThenFreshHitWithoutSecondAsCall() {
        Instant now = Instant.parse("2026-12-05T10:00:00Z");
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);
        AtomicInteger calls = new AtomicInteger();
        OpaqueTokenIntrospector as = token -> {
            calls.incrementAndGet();
            return new DefaultOAuth2AuthenticatedPrincipal(
                "user-42",
                Map.of("sub", "user-42", "aud", "orders-api",
                       "exp", now.plusSeconds(60)),
                List.of());
        };

        try (var meter = new SimpleMeterRegistry()) {
            var cache = new FakeCache();
            var observed = new ObservedCachingIntrospector(
                as,
                cache,
                // Chỉ cho test: key tổng hợp; production phải dùng HMAC.
                token -> "test-only-key-1",
                new CacheMetrics(meter, "orders-api"),
                meter, clock, Duration.ofSeconds(5), "orders-api");

            observed.introspect("T_TEST_SYNTHETIC");
            observed.introspect("T_TEST_SYNTHETIC");

            assertEquals(1, calls.get());
            assertEquals(1.0, meter.get(
                "oauth.introspection.cache.lookups")
                .tags("tier","l1","result","miss","state","none",
                      "resource","orders-api").counter().count());
            assertEquals(1.0, meter.get(
                "oauth.introspection.cache.lookups")
                .tags("tier","l1","result","hit","state","positive",
                      "resource","orders-api").counter().count());
            assertEquals(1.0, meter.get(
                "oauth.introspection.cache.writes")
                .tags("tier","l1","outcome","success",
                      "resource","orders-api").counter().count());
        }
    }

    @Test
    void expiredEntryNeverCountsAsHit() {
        Instant now = Instant.parse("2026-12-05T10:00:10Z");
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);
        AtomicInteger asCalls = new AtomicInteger();
        OpaqueTokenIntrospector as = token -> {
            asCalls.incrementAndGet();
            return new DefaultOAuth2AuthenticatedPrincipal(
                "user-42",
                Map.of("aud", "orders-api", "exp", now.plusSeconds(60)),
                List.of());
        };
        var cache = new FakeCache();
        cache.entries.put("test-only-key-1",
            new ObservedCachingIntrospector.PositiveEntry(
                new DefaultOAuth2AuthenticatedPrincipal(
                    "user-42",
                    Map.of("aud","orders-api",
                           "exp",now.minusSeconds(1)), List.of()),
                now.minusMillis(1)));

        try (var meter = new SimpleMeterRegistry()) {
            var observed = new ObservedCachingIntrospector(
                as, cache, token -> "test-only-key-1",
                new CacheMetrics(meter,"orders-api"), meter,
                clock, Duration.ofSeconds(5), "orders-api");
            observed.introspect("T_TEST_SYNTHETIC");

            assertEquals(1, asCalls.get());
            assertEquals(1.0, meter.get(
                "oauth.introspection.cache.lookups")
                .tags("tier","l1","result","expired","state","none",
                      "resource","orders-api").counter().count());
            assertEquals(0, meter.find(
                "oauth.introspection.cache.lookups")
                .tags("tier","l1","result","hit","state","positive",
                      "resource","orders-api")
                .counters().size());
        }
    }
}
```

**This is a test using a fake cache and `Clock`**, without Redis/TLS/production AS. It verifies **the exact order GET → AS → PUT → GET hit** and ensures expired records are not turned into hits. **Additional tests are needed** for cache transport exceptions/AS outages, wrong-audience cache entries, invalid `exp`, and ensuring multiple tokens do not share the same test key.

**Important note on `Clock.fixed`:** In the first test, time does not advance, so the hit remains valid. The second test **intentionally** creates an expired record. For testing expiry across a lifecycle, use a mutable injected clock or create a record with a deadline before `now`; do not rely on `Thread.sleep`/CI wall clocks.

## 31. Integration test: hit metrics must match the Bearer HTTP filter and AS stub

**Cache counter unit tests do not prove Spring Security uses the right cache decorator.** A `@Bean` may exist while `SecurityFilterChain` uses a different `OpaqueTokenIntrospector`. To verify end-to-end, use:

1. SpringBootTest + MockMvc with **`Authorization: Bearer T_SYNTHETIC`** instead of `with(opaqueToken())`.
2. WireMock as an AS stub, returning `active:true` or `active:false` depending on the token.
3. The cache adapter injected into the **actual Spring `OpaqueTokenIntrospector` bean**.
4. The app/test `MeterRegistry`, reading counters after the request.
5. Positive companion routes and negative routes, verifying no business side effects occur when the token is invalid.

### A minimal HTTP-to-metric scenario

```mermaid
sequenceDiagram
    autonumber
    participant T as MockMvc test
    participant F as Spring Security filters
    participant CACHE as Observed cache
    participant AS as WireMock AS
    participant MET as MeterRegistry
    T->>F: GET /api/orders/42 + Bearer T1
    F->>CACHE: introspect(T1)
    CACHE->>MET: L1 miss +1
    CACHE->>AS: POST /introspect token=T1
    AS-->>CACHE: HTTP 200 active=true aud=orders-api
    CACHE->>MET: write success +1
    CACHE-->>F: verified principal
    F-->>T: Result theo scope/owner
    T->>F: Request lần hai cùng Bearer T1
    F->>CACHE: introspect(T1)
    CACHE->>MET: L1 positive hit +1
    CACHE-->>F: cached verified principal
    F-->>T: Result theo scope/owner
    T->>AS: Verify exactly ONE introspection call
```

### Test fragment on an application with the cache wired properly

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import io.micrometer.core.instrument.MeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class CacheHitHttpContractTest {
    @Autowired MockMvc mvc;
    @Autowired MeterRegistry meter;

    private double positiveL1Hits() {
        var counter = meter.find("oauth.introspection.cache.lookups")
            .tags("tier","l1","result","hit","state","positive",
                  "resource","orders-api")
            .counter();
        // Counter chưa được đăng ký trước request đầu tiên là bình thường.
        return counter == null ? 0.0 : counter.count();
    }

    @Test
    void cacheHitIsObservedOnlyAfterFirstVerifiedMiss() throws Exception {
        // Setup required: isolated cache and a WireMock AS stub that
        // answers active=true, aud=orders-api for T_SYNTHETIC.
        // This is an integration fragment, not a standalone test fixture.

        double before = positiveL1Hits();

        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_SYNTHETIC"))
            .andExpect(status().isOk());
        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_SYNTHETIC"))
            .andExpect(status().isOk());

        double after = positiveL1Hits();
        assertEquals(before + 1.0, after);

        // WireMock stub must verify exactly one AS request.
        // Also verify expected resource, RS caller and no raw-token logging.
    }
}
```

**Important limitations:** This is an **integration fragment**; it does not set up WireMock, cache state, and controllers on its own. `positiveL1Hits()` handles the case where the series does not exist yet by returning 0; do not call `meter.get(...)` before the first request if the counter has not been registered. Every test must isolate cache namespaces and reset the AS stub, otherwise the first request might hit from a previous test.

**Do not use `with(opaqueToken())`** in tests intended to prove AS/cache behavior: that helper creates a synthetic `Authentication` and can **bypass the introspector completely**. In that case, metrics stay at 0 even though the controller returns 200.

## 32. Testing AS HTTP errors and accurately classifying metrics

The AS stub should have distinct responses:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"invalid_client"}
```

**They are not equivalent.** AS `200 active:false` means the token is not recognized for the RS caller; AS `401` can be caused by a wrong **RS client secret/certificate** and carries no verdict on the user access token.

| Stub response | `as.http.requests` | `resolutions` | Cache expectation |
| --- | --- | --- | --- |
| AS 200 active:true | `success` | `source=as,outcome=positive` | May positive-cache per exp/TTL |
| AS 200 active:false | `success` + separate inactive verdict | `source=as,outcome=negative` | May negative-cache with short TTL if policy allows |
| AS HTTP 401 caller auth | `client_auth_error` | `source=unavailable,outcome=error` | Do not negative-cache |
| AS HTTP 429 | `rate_limited` | `unavailable/error` if retries fail | Do not negative-cache |
| AS HTTP 500/503 | `server_error` | `unavailable/error` if unverifiable | Do not negative-cache |
| AS timeout | `timeout` | `unavailable/error` | Do not cache token verdict |
| AS TLS hostname/cert validation fail | `tls_error` | `unavailable/error` | Do not disable TLS |
| AS 200 malformed `active` | HTTP success, parser/protocol error | `unavailable/error` or policy-specific reject | Do not create principal |

**Outcome labels must come from adapter/handler layer code**, not by parsing free-form exception messages as tags. AS HTTP 200 can return a malformed payload, so **“transport success” does not equal “verified token”**. Verify both HTTP request counts and counter increments to avoid double counting under retries/circuit breakers.

## 33. Testing security metrics: do not reward invalid cache entries

A cache record can exist yet **not be permitted for use**:

```json
{
  "verified_issuer": "as-a",
  "introspection_caller": "billing-rs",
  "expected_resource": "billing-api",
  "policy_version": "v1",
  "expiry": "2026-12-05T10:00:00Z",
  "attributes": {
    "aud": "billing-api",
    "scope": "billing.read"
  }
}
```

If Orders receives this record when looking up its cache key, **do not record a valid positive hit**. Record `invalid_entry` + `policy.denied{reason="wrong_context"}` and trigger a cache isolation alert; even though the Redis key “hit”, the record is **not usable under the security cache contract**.

### Strong negative tests

- Warm Orders positive cache with T1.
- Perform a lookup from Billing with the **same token string** and a different RS caller/policy.
- Verify Billing does **not** reuse the Orders record.
- If a simulator forces returning the Orders record to Billing: it must **reject** and create no principal.
- Verify Billing's `hit` metric does **not** increase when the entry has the wrong context; increment `invalid_entry` or a security-specific metric.
- Verify no invoice/order side effects occur.

**Similarly:** cached positive records past `exp` or policy TTL, from a different issuer, with a malformed record schema, wrong HMAC key version, or a revocation tombstone present **must not count as usable hits**. Dashboards must reflect **true cache decisions**, not just “Redis GET returned bytes”.

## 34. Freshness metrics: test the revocation SLO instead of following hit rate alone

**RFC 7009 revocation** can make an AS token inactive, yet the cache may retain a positive entry for its configured TTL. A synthetic E2E probe:

```text
t0   AS test issuer cấp token T1, kiểm đúng audience/scope
t1   RS gọi AS -> active=true -> positive cache
t2   Revoke T1 tại AS; ghi trusted commit timestamp t_revoke
t3   Gửi T1 định kỳ theo bounded polling đến các RS regions
t4   RS cuối cùng trả 401 invalid_token theo contract
lag = t4 - t_revoke

assert lag <= approvedRevocationSlo
assert T1 không được chấp nhận sau absolute cache deadline
assert AS outage không làm positive TTL tự kéo dài
```

**Important:** A probe does not prove absolute absence of stale requests between two polling intervals. Measure polling intervals/error bars, AS replica lag, Redis invalidation queues, and in-flight requests. If stronger guarantees are needed, use an appropriate ledger/invalidation protocol and race integration tests.

### Additional metrics

| Metric | Usage |
| --- | --- |
| `oauth.revocation.commit_to_denial.seconds` | End-to-end stale acceptance window (test probe) |
| `oauth.cache.invalidation.events_total{result}` | Delivered/failed/duplicate events |
| `oauth.cache.stale_fill_blocked_total` | CAS/generation blocking late positive writes |
| `oauth.cache.positive.ttl_remaining.seconds` | Distribution on valid hits / samples |
| `oauth.cache.entry_expired_total` | Expired lookup volume |
| `oauth.policy.cached_positive_rejected_total{reason}` | Wrong audience/issuer/exp/binding on cache hit |

**Do not attach token IDs/fingerprints or `sub` to the labels of these metrics.** To correlate an E2E probe with a specific synthetic token, use controlled private test-harness logging rather than publishing it in public metrics.

## 35. Impact of DPoP/mTLS on the meaning of a cache hit

An opaque token can be sender-constrained:

- **DPoP (RFC 9449):** AS introspection metadata may contain `cnf.jkt`, yet every HTTP request still requires verifying a proof JWT (`htm`, `htu`, `iat`, `jti`, `ath`, and nonce per profile).
- **mTLS certificate-bound (RFC 8705):** the token carries `cnf["x5t#S256"]`, which must match the actual certificate verified by the TLS stack/trusted gateway.

**A positive cache hit only means token metadata was validly reused within TTL**; it does **not** mean the request's proof **has been verified**.

| Case | Cached token metadata | Sender proof | HTTP authorization |
| --- | --- | --- | --- |
| DPoP active, matching aud, fresh cache hit | Yes | Valid | May proceed to scope/object |
| DPoP active, fresh cache hit | Yes | **No proof** | Reject, do not downgrade to Bearer |
| DPoP active, fresh cache hit | Yes | `jti` replay | Reject |
| DPoP active, fresh cache hit | Yes | Wrong `ath` | Reject |
| DPoP active, fresh cache hit | Yes | `htu` points to another RS | Reject |
| mTLS-bound token, fresh cache hit | Yes | Client cert does not match `cnf` | Reject |
| Token inactive at AS while cache expired | No | Valid proof | Reject, do not extend TTL |

**Instrumentation should separate** `cache.hit` and `sender_proof_failure_total`. A dashboard counting only successful cache-hit lookups may climb while the API returns many 401s due to missing DPoP proofs; these are **two different layers**, not a broken cache.

## 36. Negative test and metric regression matrix (65 cases)

| ID | Test scenario | Guaranteed outcome |
| --- | --- | --- |
| **MCH-01** | L1 lookup returns fresh positive entry | `hit,positive` increments by exactly 1 |
| **MCH-02** | L1 lookup returns fresh negative entry | `hit,negative` increments by 1; no `Authentication` created |
| **MCH-03** | Key missing from L1 | `miss,none` increments by 1 |
| **MCH-04** | L1 record past deadline | `expired` increments; does **not** increment hit |
| **MCH-05** | L1 record invalid schema/integrity | `invalid_entry` or security-denial; no hit |
| **MCH-06** | L1 GET throws cache transport error | `error`, not simultaneously miss |
| **MCH-07** | L1 GET fails while cache is optional and AS is healthy | Direct AS, no fail-open |
| **MCH-08** | L1 GET fails and Redis is mandatory revoke ledger | Do not bypass ledger |
| **MCH-09** | L1 miss → L2 hit | L1 miss 1, L2 hit 1, terminal source L2 |
| **MCH-10** | L1 miss → L2 miss → AS | Two lookup misses; **one** logical AS resolution |
| **MCH-11** | L1 hit → no L2 lookup | L2 denominator does not increase |
| **MCH-12** | L1 expired → L2 hit | L1 expired, L2 hit, no L1 hit |
| **MCH-13** | L2 Redis timeout | L2 error, do not fake L2 miss |
| **MCH-14** | L2 wrong caller/resource record | Not a usable hit; security alert |
| **MCH-15** | L2 negative hit | Cache aids denial; not recorded as successful auth |
| **MCH-16** | L1 positive hit, missing scope | Cache hit can still yield HTTP 403 |
| **MCH-17** | L1 positive hit, wrong owner/tenant | Domain authorization still rejects |
| **MCH-18** | Cache hit on DPoP token, missing proof | Reject PoP, cache hit does not allow API access |
| **MCH-19** | Cache hit on mTLS token, wrong cert | Reject sender binding |
| **MCH-20** | Token `active:false` from AS | No positive cache; optional negative cache per policy |
| **MCH-21** | AS HTTP 401 due to wrong RS caller credentials | Do not negative-cache as invalid user token |
| **MCH-22** | AS 429/5xx/timeout | Dependency error, do not cache token verdict |
| **MCH-23** | AS HTTP 200 malformed JSON/`active` | No principal; protocol-error metric |
| **MCH-24** | Retry one logical verification twice | AS HTTP attempts increase by 2, resolution only 1 |
| **MCH-25** | Single-flight with 1 leader + 2 followers | AS attempts 1, join 2, cache hits 0 if all missed |
| **MCH-26** | Coalescing key mixes Orders/Billing | Cross-RS isolation test fails |
| **MCH-27** | L1/L2 hits are two operations on the same request | Do not sum both lookup totals as requests |
| **MCH-28** | 1,000 eligible requests, L1 640, L2 210 | Effective hit is exactly 85% |
| **MCH-29** | Same data, L2 denominator 360 | L2 hit is exactly 58.33% |
| **MCH-30** | Positive hits 580+195 | Positive cache share is exactly 77.5% |
| **MCH-31** | Negative hits 60+15 | Negative contribution is exactly 7.5% |
| **MCH-32** | AS 125 calls + 25 coalesced | Do not call 875 cache hits |
| **MCH-33** | Counter resets on pod restart | `rate/increase` does not plot fake negative deltas |
| **MCH-34** | No traffic for 5 minutes | Dashboard shows low/no data, does not claim 100% |
| **MCH-35** | Cache error rate calculated with errors | Denominator includes `error` |
| **MCH-36** | Cache hit rate calculated over successful lookups | Denominator `hit+miss+expired+invalid_entry` is explicit |
| **MCH-37** | Public request without token | Excluded from eligible opaque cache lookups |
| **MCH-38** | Malformed token transport rejected before cache | Does not generate fake “cache misses” |
| **MCH-39** | Route deliberately bypasses cache | Separate `bypass`, not called miss |
| **MCH-40** | Negative cache spammed with random tokens | Bounded size/admission, pressure metric |
| **MCH-41** | Cache write fails after AS `active:true` | `write_error`; optional cache may still return verified principal |
| **MCH-42** | Cache write fails when cache is revoke ledger | Do not silently bypass security |
| **MCH-43** | Cache TTL reset on every hit | Test fails: absolute deadline unchanged |
| **MCH-44** | Cache lifetime exceeds AS `exp` | Test fails |
| **MCH-45** | Cache lifetime exceeds revoke SLO budget | Test fails |
| **MCH-46** | AS revokes token while cache still fresh within allowed TTL | Measure stale acceptance window within SLO |
| **MCH-47** | Revoke event arrives then late positive PUT | CAS/tombstone blocks resurrection if strong invalidation designed |
| **MCH-48** | Redis failover restores stale record | Deadline/provenance/revoke controls block stale use |
| **MCH-49** | Two tokens with same `sub`, different aud/scope | Key is not by subject; principal not reused |
| **MCH-50** | Same raw token, two AS issuers | Cache namespaces separated |
| **MCH-51** | Same raw token, Orders/Billing callers | Namespaces separated |
| **MCH-52** | Same caller credential, different expected resource | Namespaces **still** separated |
| **MCH-53** | Policy projection version changes | Do not reuse old cached authorities |
| **MCH-54** | Cache key uses raw Bearer token | Security test fails, switch to HMAC |
| **MCH-55** | Metrics label uses raw token/fingerprint/`sub` | Privacy/cardinality test fails |
| **MCH-56** | Trace logs Basic RS secret or introspection form | Privacy test fails |
| **MCH-57** | Client sends `X-Audience` as resource metric tag | Reject untrusted label |
| **MCH-58** | Unbounded `client_id`/route-id tags | Series budget test fails |
| **MCH-59** | Probe calls `with(opaqueToken())` instead of Bearer header | Test must not be treated as AS/cache integration |
| **MCH-60** | Observability decorator bean not used by chain | AS request/metric integration test detects it |
| **MCH-61** | Actuator Prometheus endpoint exposed to Internet | Security exposure test fails |
| **MCH-62** | Cache hit rate high, revoke lag exceeds SLO | Security alert, do not treat dashboard as green |
| **MCH-63** | Cache hit high due to negative token retry loop | Dashboard separates negative vs positive |
| **MCH-64** | Cache hits rise, AS HTTP caller auth errors also rise | Do not pretend AS errors are inactive tokens |
| **MCH-65** | Simultaneous AS + Redis outage | Fail closed; 0 unauthorized business side effects |

**Turn every case into quantitative assertions**: which counter increments, which counter does **not** increment, number of AS calls, cache state, exceptions, HTTP outcome, and business side effects. No single `@Test` can cover all 65 cases; split across unit, component, AS-stub, Redis integration, gateway/E2E, and chaos tests.

## 37. Measuring metrics for policy bypass, unknown tokens, and traffic shifts

**Not every HTTP request reaches the opaque token cache.** For example:

- `GET /health/liveness` requires no Bearer token under public policy.
- A request missing `Authorization` gets a 401 from Spring Security before introspection.
- A request with a malformed `Authorization` header is rejected by `BearerTokenResolver`.
- An operation requiring **fresh introspection** can deliberately bypass the cache.
- A request with an invalid DPoP/mTLS proof may be rejected by another filter before cache or after token admission depending on architecture.
- A request protected at a gateway via a **trusted identity assertion** might not use Bearer introspection in the backend.

**Therefore, add two supplementary counters**:

```text
oauth.bearer.authentication.attempts
  Count requests attempting Bearer auth, with bounded result categories.

oauth.introspection.cache.bypass
  Count deliberate bypass (policy/disabled/unsupported_context).
  Do not increment miss if cache GET never happened.
```

### What if eligible traffic drops while hit rate rises?

For example, a route is misconfigured from `authenticated()` to `permitAll()`: the cache is no longer queried, `N_eligible` drops, and the remaining requests happen to use familiar tokens → hit rate can reach **100%**. The right conclusion is not “the cache became more optimal”, but that **the volume of requests passing through authentication may have changed**.

Dashboards should place side by side:

1. HTTP protected route request rate.
2. Bearer authentication attempts rate.
3. Eligible logical verifications rate.
4. Cache lookups/hits/misses rate.
5. AS HTTP attempts rate.
6. Authentication/authorization denied rate.

**Any abrupt shift between layers** must be explained by deployment/config/traces that altered traffic volume. Computing cache hit rate only from remaining events can hide a **filter-chain bypass**.

## 38. OpenTelemetry tracing and exemplars: correlating requests without leaking tokens

Micrometer can integrate with OpenTelemetry tracing via Spring Boot, but **tracing must not become an export channel for Bearer credentials**.

A sensible trace:

```text
HTTP GET /api/orders/{id}
  └── bearer.authentication
      ├── opaque.cache.lookup  tier=l1, result=miss
      ├── opaque.cache.lookup  tier=l2, result=miss
      ├── oauth.introspection.http  as_cluster=auth-a,
      │                           http.status=200, verdict=active
      ├── opaque.cache.write  outcome=success
      └── token.admission  outcome=accepted
  └── authorization  scope=allowed, object=denied
```

**Do not record raw `token`, token fingerprints, Basic authorization, `sub`, `client_id`, AS request bodies, full URLs containing query tokens, mTLS private keys, or DPoP proof JWTs in span attributes/baggage**. If you need to analyze a request, use an independently generated trace ID and the route template.

### Sampling and metric consistency

- Metric counters **must count all events** (whenever possible); do not derive hit rates from **sampled traces**. A 1% sampling rate can miss bursts of cache errors.
- Tracing may sample more heavily on dependency failures per policy, yet **must not** attach sensitive details for debugging convenience.
- Prometheus exemplars (if enabled) can link to traces; enforce privacy/ACL controls and keep tokens/user IDs out of exemplar labels.
- Do not infer from `http.status=200` on an AS span that `active:true`; the verdict needs a **data-minimized enum** attribute set after parser verification.
- If the telemetry backend goes down, **authentication policy must still hold**; metrics/tracing must never trigger a fallback principal or skip revocation checks.

**Observability is auxiliary; it is not the authority deciding whether a token is active**. Code should decouple metric side effects from the `OAuth2AuthenticatedPrincipal` outcome and fail safe on security when the collector disconnects.

## 39. Runbook when hit rate drops or spikes abnormally

### Step 1 — Verify whether metrics are still trustworthy

Confirm scrape targets are online, counters are not double-instrumented, check naming conventions after upgrades, valid `tier`/`result` tags, sufficient lookup denominators, and ensure series did not just reset during a rolling deploy. Read both raw counter rates and ratios.

### Step 2 — Correlate with traffic and token churn

Did traffic rise, are clients issuing many single-use tokens, or did the AS change TTL, token expiry, refresh rotation, or client behavior? Some OAuth flows involve many short-lived tokens, making a low hit rate the expected outcome.

### Step 3 — Check L1 vs L2

Low L1 with high L2 can result from rollouts/pod churn or memory evictions; both L1 and L2 being low can stem from invalidation/short TTLs, cold caches, or cache keys changing with policy versions. Rising L2 errors is a separate Redis issue—do not call every error a miss.

### Step 4 — Check AS load and failures

How much did AS HTTP attempts/s and p95 latency rise? Are there retries/coalescing? Is the AS returning `active:false` often because tokens are genuinely inactive, or HTTP 401 caller-auth errors after secret rotation? **Do not conflate AS 401 with Bearer user token 401**.

### Step 5 — Check cache safety

Are records honoring `exp`/TTL? Is there a broken sliding TTL? Does the cache namespace include issuer, caller, resource, and policy version? Are AS revoke lag and invalidation queues growing? Is the negative cache being spammed with random tokens?

### Step 6 — Test the “pretty metrics, broken service” hypothesis

Verify protected routes still traverse `SecurityFilterChain`, with no `permitAll()`/trusted-header bypass; verify positive cache hits still enforce audience/scope/object; verify DPoP/mTLS proofs have not been skipped. Send synthetic wrong-audience/inactive tokens and verify **HTTP denial + no business side effects**.

### Step 7 — Controlled recovery

Adjust TTL/capacity only after evaluating the revocation SLO; fix keys/invalidations where needed, but never raise TTL solely to boost hit rate. During an AS outage, stay fail-closed and apply bounded retries/bulkheads. If token leakage is suspected, revoke/rotate per AS policy.

### Step 8 — Regression and baseline updates

Write a test reproducing the case, and update counter definitions, recording rules, and documentation whenever measurement boundaries change. Do not compare hit rate baselines across two versions when one counts negative hits and the other does not.

### Incident triage examples

| Observation | Hypothesis to verify first | First action |
| --- | --- | --- |
| L1 hit 80% → 10%, L2 hit 70%, AS calls flat | Pod churn/L1 cache flush | Check rollouts, L1 memory |
| L1 80% → 10%, L2 70% → 5%, AS calls rise | Redis/key-version/TTL change | Check cache errors, namespaces |
| Hit 95%, Bearer `invalid_token` rises | Negative hit loop/token churn | Separate positive/negative; check client retries |
| Hit 99%, revoke SLO breached | Stale TTL/invalidation | Prioritize reducing stale acceptance |
| Hit 0%, AS 401 caller auth rises | Wrong RS introspection secret/config | Check AS caller credential rotation |
| Hit 95%, wrong-audience principal accepted | Cache isolation/guard bypass | Security incident, block cross-RS reuse |
| Hit changes after Micrometer upgrade | Metric schema/naming changed | Compare raw series and scrape config |
| No metrics yet API still accepts tokens | Collector/scrape/tracing outage | Keep authn intact; investigate telemetry path separately |

## 40. CI quality gates for cache hit metrics

Separate testing tiers:

```text
Fast PR tests:
  1. CacheMetrics enum/tags validation
  2. SimpleMeterRegistry: one lookup -> one result
  3. In-memory cache miss -> write -> hit
  4. Clock boundary: expired != hit
  5. Negative hit != authenticated principal
  6. Cache error != miss

Integration on PR:
  7. Spring raw Bearer header through filter chain
  8. WireMock AS active=true, active=false, caller-auth HTTP401
  9. L1/L2 resolution counters, single-flight and retry accounting
 10. Prometheus endpoint and metric labels/naming schema
 11. No controller side effects on invalid/wrong-aud token
 12. No raw token/PII/secret in metrics/traces/logs

Release / nightly:
 13. Redis TTL, capacity eviction and cache cold start
 14. Revoke event, stale positive race, Redis failover
 15. Multi-RS/caller/issuer partition test
 16. AS+Redis outages / circuit breaker
 17. DPoP/mTLS sender-proof negative suite
 18. Revocation SLO probes and dashboard query regression
 19. Load tests with bounded tags/cardinality
```

**Do not just test “the metric exists”**. Tests must assert **exact counts**, denominators, enum fields, correlation with AS call counts, and **rejection of policy-violating tokens**. A metric counter can increment accurately while `SecurityFilterChain` uses a different bean; integration tests must prove both behavior and instrumentation sit on the live path.

## 41. Pre-production checklist for Cache Hit Metrics

- [ ] Formal definitions exist for **hit/miss/expired/invalid_entry/error/bypass/coalesced**, without double-counting lookups.
- [ ] `positive_hit` and `negative_hit` are distinguished; negative hits are never treated as auth success.
- [ ] **L1 hit rate**, **L2 hit rate**, and **effective cache hit rate** per logical verification are defined.
- [ ] Denominators and eligibility conditions are documented, rather than arbitrarily using total HTTP requests.
- [ ] `AS HTTP attempts` and `single-flight joins` metrics exist to separate cache effectiveness from retries/coalescing.
- [ ] Counters are monotonic; dashboards use `rate/increase` with counter-reset handling.
- [ ] Histogram buckets are enabled if `histogram_quantile` is used; AS, cache, and end-to-end latencies are separated.
- [ ] Error rates exist for Redis/cache and AS; cache errors are never recorded as misses.
- [ ] AS `HTTP 200 active:false` is separated from AS HTTP 401 caller-auth and HTTP timeouts/5xx.
- [ ] Positive records never outlive `exp`/absolute TTL/revocation budget.
- [ ] Positive TTL is never reset on hits and never stale-extended when the AS is down.
- [ ] Negative cache (if enabled) is bounded and never caches outages as inactive.
- [ ] Cache namespace isolates trusted issuer/AS, introspection caller, expected RS resource, and policy version.
- [ ] Cache keys contain no raw tokens; fingerprints use HMAC with securely managed key secrets.
- [ ] Metric tags come only from enums/trusted service catalogs; no raw tokens, fingerprints, `sub`, emails, or client secrets.
- [ ] Trace spans/exemplars contain no Bearer/Basic headers, introspection form bodies, or full principals.
- [ ] Actuator/Prometheus endpoints are not publicly exposed without network/auth controls.
- [ ] Unit tests with `SimpleMeterRegistry` and fake `Clock` cover miss/hit/expired/error.
- [ ] WireMock + real Spring Bearer HTTP tests prove the cache decorator is used by the filter chain.
- [ ] Every cache hit still passes current audience, expiry, scope, and tenant/object authorization.
- [ ] DPoP/mTLS sender proof is verified on every request when tokens are sender-bound.
- [ ] Revocation SLO probes exist, measuring commit-to-last-RS-denial rather than inferring from TTL alone.
- [ ] Alerts exist for cache errors, AS credential errors, stale records, cardinality, and security bypasses.
- [ ] Dashboards warn on low/no traffic and scrape failures; never display 100% when the denominator is missing.
- [ ] Runbooks exist for investigating hit-rate shifts, cache partitions, AS outages, and credential rotations.

## 42. Self-check questions and exercises

1. Does a **cache hit** on opaque token introspection prove the token has not been revoked at the AS right now?
2. How does a **negative hit** differ from a positive hit in authentication outcome?
3. Why are an L1 miss and an L2 miss **not two API requests**?
4. Why must the L2 hit rate divide by **lookups reaching L2**, rather than total Bearer requests?
5. Given 1,000 eligible verifications, 640 L1 hits, 210 L2 hits, 25 single-flight joins, and 125 AS HTTP attempts: compute L1 hit rate, L2 hit rate, end-to-end cache hit rate, single-flight share, and AS attempts per verification.
6. Why cannot effective hit rate be computed as the simple average of L1 and L2 hit rates?
7. Why is `1 - ASAttempts/Eligible` not a pure cache hit rate?
8. Is there any contradiction when a request gets a positive cache hit yet the API returns 403?
9. In which cases should `expired`/`invalid_entry` be recorded instead of `miss`?
10. When Redis times out, should `miss` be incremented? Why or why not?
11. If a cache GET lookup fails while the AS is healthy and Redis is optimization-only, what can the RS do?
12. Why must AS timeouts or HTTP 401 introspection caller errors never be negative-cached as `active:false`?
13. According to RFC 7662, can a cached result with `exp` outlive `exp`?
14. If the AS revokes a token while a positive entry still has remaining TTL, which metric measures the actual risk?
15. What happens when every cache hit resets the TTL?
16. What security risk arises from keying the cache by `sub` instead of an HMAC token/context key?
17. Why must `expectedResourceId` be in the namespace even when Orders and Billing share an RS caller credential?
18. Why is an HMAC token fingerprint unsuitable as a Prometheus label?
19. Name five tags safe to use and five tags that must never be used for cache metrics.
20. Are metrics or tracing allowed to store `Authorization` headers for debugging?
21. What can `SimpleMeterRegistry` verify that an HTTP integration test does not directly replace?
22. Does `with(opaqueToken())` prove the cache decorator/AS HTTP client was called?
23. Why should terminal resolution be recorded once per logical verification, separate from cache GET events?
24. When the AS returns HTTP 200 `active:false`, how should transport success metrics and token verdict metrics represent it?
25. When a DPoP-bound token gets a cache hit, what must the RS still check on the current request?
26. When hit rate rises to 99% while revocation lag exceeds the SLO, what should the team prioritize?
27. Why should cache-hit rate be compared with Bearer authentication attempts and protected route request rates after a deploy?
28. When a dashboard has no traffic, does `clamp_min` prove the hit rate has enough data?
29. Propose 3 metrics to detect a broken AS secret rotation without leaking the secret.
30. In a mutation test that removes the audience guard, which metric might still look healthy while which security invariant fails?

**Remember:** **Cache hit metrics measure the efficiency of reusing opaque token verification results**, not whether a token is currently active or whether a request is authorized. Separate L1/L2 `hit/miss/expired/error`, positive/negative hits, effective hits per logical verification, single-flight, AS HTTP attempts, auth latency, and revocation freshness. Instrument at the **actual cache operations**, use **controlled low-cardinality tags**, never log tokens/PII/secrets, and use Spring/Micrometer tests, Prometheus, and synthetic revoke probes to ensure **caching is faster without weakening security**. **A high hit rate is only good when TTL/issuer/RS/audience policies hold and there is zero unauthorized acceptance.**

**Standards and tooling references:**

- RFC 7662 — *OAuth 2.0 Token Introspection*, Sections 2.2, 2.3, 4, and 5: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 6749 — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- RFC 8707 — *Resource Indicators for OAuth 2.0*: https://www.rfc-editor.org/rfc/rfc8707.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
- Spring Security — *Servlet OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *Bearer Token Authentication*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html
- Spring Boot Actuator — *Metrics*: https://docs.spring.io/spring-boot/reference/actuator/metrics.html
- Spring Boot Actuator — *Endpoints / Prometheus*: https://docs.spring.io/spring-boot/reference/actuator/endpoints.html
- Micrometer — *Counters*: https://docs.micrometer.io/micrometer/reference/concepts/counters.html
- Micrometer — *Timers*: https://docs.micrometer.io/micrometer/reference/concepts/timers.html
- Micrometer — *Meters and Registries*: https://docs.micrometer.io/micrometer/reference/concepts/registry.html
- Prometheus — *Query Functions*, `rate`, `increase`, `histogram_quantile`: https://prometheus.io/docs/prometheus/latest/querying/functions/
- Prometheus — *Histograms and Summaries*: https://prometheus.io/docs/practices/histograms/
- Prometheus — *Metric and Label Naming*: https://prometheus.io/docs/practices/naming/
- OpenTelemetry — *Semantic Conventions for HTTP*: https://opentelemetry.io/docs/specs/semconv/http/
- WireMock — *Request Matching*: https://wiremock.org/docs/request-matching/
- JUnit 5 — *User Guide*: https://docs.junit.org/current/user-guide/
