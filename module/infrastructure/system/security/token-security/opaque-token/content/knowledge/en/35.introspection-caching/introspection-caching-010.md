# Measuring Cache Effectiveness

## 1. Why is measuring introspection cache effectiveness harder than measuring hit ratio?

A **Resource Server (RS)** receiving an OAuth 2.0 **opaque access token** typically needs to call the **Authorization Server (AS)** via token introspection (RFC 7662) to verify status and metadata. When request volume is high, making an HTTP call to the AS for every request can increase latency, put pressure on network/CPU/database, and make the API dependent on the availability of the AS.

An introspection cache layer can reduce load: once the same access token has been verified active by the AS, the RS keeps a **verified snapshot** for the duration allowed by policy and reuses it for subsequent requests. The important question is not just:

> "Is the cache hit ratio high?"

Rather, it must be:

> **"How much time and cost does the cache save while still maintaining authentication boundaries, audience/scope, expiry, and the revocation SLO?"**

Contrasting examples:

- **Cache A:** 96% hit ratio, API p99 drops noticeably; however, it still accepts a revoked token after 30 seconds, whereas the product requirement is 5 seconds → **fails**.
- **Cache B:** 65% hit ratio, moderate API p99 improvement; revoked tokens are rejected within 3 seconds, does not extend `exp`, uses little memory, and avoids thundering herd → **may be better**.
- **Cache C:** 99% hit ratio because it stores negative responses from millions of fake tokens; AS load does not decrease significantly for legitimate traffic, Redis is full, and metrics are manipulated by an attacker → **not truly effective**.

Therefore, measuring a cache requires a **simultaneous scorecard covering performance, availability, security, correctness, cost, and operations**.

This lesson belongs to the **Introspection caching** chapter, under the **Measuring Cache Effectiveness** topic, of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The scope covers opaque access tokens in OAuth 2.0, differences from JWT, how a Resource Server verifies via introspection, and managing scope, audience, expiration, revocation, caching, and fault tolerance.

> **Core rule:** Do not increase hit ratio by extending token validity beyond `exp`, exceeding the revocation budget, using a snapshot with the wrong issuer/audience, or caching an AS timeout as `active=false`. Any such "optimization" must be counted as a **security bug**, not a caching success.

## 2. Learning Objectives

After this lesson, learners can:

1. Define cache hit/miss/bypass/expired/stale/revalidated and consistent measurement points.
2. Calculate **positive/negative hit ratios**, effective AS call reduction, avoided call ratio, cache admission, and eviction rates.
3. Calculate p50/p95/p99 latency, end-to-end request latency, and time spent in remote HTTP.
4. Estimate network/AS/RS cost, memory, and connection-pool savings.
5. Separate the effects of **workload mix, traffic skew, cache warmup, retries, and single-flight** from cache effects.
6. Measure L1 local cache, L2 distributed cache, and the entire pipeline separately.
7. Determine how to measure **revocation effective delay** and **expired-token acceptance**.
8. Design tests that distinguish false positives (an unacceptable token still passes) from false negatives (a valid token is rejected).
9. Monitor AS outages, stale cache, cache key collisions, and multi-tenant/issuer/audience isolation.
10. Use Micrometer and Prometheus/Grafana with low-cardinality labels for safe production observability.
11. Write PromQL for hit ratio, AS requests per protected request, and failure/latency distributions.
12. Design controlled experiments from baseline → canary → rollout, benchmarks/chaos, and rollback criteria.
13. Create dashboards/on-call alerts balancing performance and security.
14. Report effectiveness with numbers that have clear denominators, clear time windows, and assumptions.
15. Understand why successful caching does not replace route/object authorization or sender-constrained proofs.

**Version scope:** Illustrative snippets use Java 17+, Spring Boot 3.x, Spring Security 6.x, and Micrometer/Prometheus following common APIs. They need to be compiled/tested against exact versions, and one should not assume Spring Security opaque introspection includes caching by default. With WebFlux, the filter/client stack is reactive and requires corresponding instrumentation.

## 3. Four questions to answer on the same dashboard

A useful conclusion should answer simultaneously:

| Evaluation Dimension | Question | Core Metrics |
|---|---|---|
| **Speed** | How much faster do user requests become, especially tail latency? | API p50/p95/p99; authn p95/p99; cache-hit latency. |
| **AS Load Reduction** | How many actual introspection calls are avoided? | AS calls/eligible request; absolute AS QPS; saved calls/s. |
| **Resource Efficiency** | How much RAM/CPU/network/connection/pool is needed for that benefit? | Hit per MB; eviction/churn; bytes/connection; cost/1k requests. |
| **Safety/Correctness** | Is access granted to expired/revoked/wrong-audience tokens? | Revocation SLO, stale-accept tests, expired acceptance = 0, trust isolation tests. |

You must also include **measurement confidence**: sampling, time window, traffic mix, regions, AS incidents, and experiment conditions.

## 4. Request flow and where cache outcomes are generated

```mermaid
flowchart TD
    C[OAuth Client: Authorization Bearer T] --> RS[Resource Server]
    RS --> V[Bearer token resolution / authentication]
    V --> POL{Protected route cache-eligible?}
    POL -->|No: fresh-only| AS[Trusted AS /token introspect]
    POL -->|Yes| K[Derive protected cache key from T + trusted context]
    K --> L1{L1 local lookup}
    L1 -->|Usable positive| AUTH[Validate policy then authz]
    L1 -->|Miss| L2{L2 distributed lookup}
    L2 -->|Usable positive| AUTH
    L2 -->|Miss| F{Single-flight / in-flight}
    F -->|Join| WAIT[Wait within deadline]
    WAIT --> AUTH
    F -->|Owner| AS
    AS --> RESP{AS response}
    RESP -->|active=true| META[Check issuer/audience/type/exp and cache TTL]
    META --> PUT[Store verified snapshot, bounded deadline]
    PUT --> AUTH
    RESP -->|active=false| DENY[Deny; negative cache if allowed]
    RESP -->|429/5xx/timeout| ERR[Dependency unavailable; fail closed or permitted verified fallback]
    AUTH --> OBJECT[Scope, tenant, object / sender proof policy]
    OBJECT -->|Allowed| OK[Business API response]
    OBJECT -->|Denied| DENY
```

**Distinguishing where measurements originate:**

- Cache lookup ≠ authorization decision.
- L1 hit, L2 hit, and effective hit (no AS call) are not identical.
- A single-flight waiter is not necessarily a cache hit.
- An AS remote call can occur more than once due to bounded retries.
- `active=true` from the AS is not sufficient on its own to allow access: audience/scope/object policy must also pass.
- A cached stale/revoked snapshot may exist in the store, but **must not be counted as a usable hit**.

## 5. Unambiguous measurement event definitions

| Outcome | Exact Meaning | Use cache to authenticate? |
|---|---|---|
| `HIT_POSITIVE_VALID` | Verified active snapshot exists, TTL/exp/trust/revoke rules pass. | Yes, followed by authorization checks. |
| `HIT_NEGATIVE_VALID` | Confirmed inactive snapshot exists and is still within negative TTL. | No, fast deny only. |
| `MISS_ABSENT` | No entry exists for the protected key yet. | No. |
| `MISS_EXPIRED` | Entry exists but is past `cacheNotAfter` or token `exp`. | No. |
| `MISS_POLICY_REJECTED` | Entry exists but lacks provenance or has wrong issuer/aud/type/tenant or freshness tier. | No. |
| `MISS_REVOKED` | Known revoke/tombstone overrides cached positive. | No. |
| `BYPASS_FRESH_REQUIRED` | Route requires online verification; cache may not be used. | No. |
| `BYPASS_NO_TOKEN` | No Bearer token present. | Do not look up token cache. |
| `BYPASS_MALFORMED` | Bearer header/parser rejected before lookup. | No. |
| `COALESCED_WAIT` | Request waits on another request's in-flight introspection. | Not a regular cache hit. |
| `REMOTE_VERIFIED_ACTIVE` | Trusted AS returned active=true matching schema/policy. | May write positive snapshot. |
| `REMOTE_CONFIRMED_INACTIVE` | Trusted AS returned Boolean active=false. | May write bounded negative. |
| `REMOTE_DEPENDENCY_ERROR` | AS 429/5xx/timeout/TLS/network error; no token-state result yet. | Do not treat as inactive. |
| `FALLBACK_VERIFIED_SNAPSHOT` | When remote is unavailable, use a prior still-valid snapshot per policy. | Yes, within bounded scope. |

This is a **proposed internal taxonomy**, not a standard Spring error enum.

### 5.1. At which step is a hit counted?

A request whose L1 lookup finds an entry that has the **wrong audience** or is past `exp` is not `HIT_POSITIVE_VALID`. You can record `lookup_found_total` separately, but the decision to use the cache must follow **usable/effective hit**.

### 5.2. Inactive is not an authenticated cache hit

`HIT_NEGATIVE_VALID` usually avoids an AS request by denying the token quickly, but it **does not prove successful authentication**. Mixing positive and negative hits will make the hit ratio look abnormally high during token-spray attacks.

### 5.3. Cache bypass is not a miss

A fresh-required admin route is not allowed to use the cache, so it counts as `BYPASS_FRESH_REQUIRED`. Putting it into the hit ratio denominator of eligible lookups would unfairly undervalue the cache; however, it must be included in **overall AS load**.

## 6. Fix the denominator before writing dashboards

Notation within a specific time window:

- \(R\): total protected requests entering the RS authentication path.
- \(E\): requests **eligible** for cache lookup per policy.
- \(H_p\): usable positive cache hits.
- \(H_n\): usable negative cache hits.
- \(M\): eligible cache misses (including absent, expired, policy reject).
- \(B\): bypasses due to fresh-only/missing/malformed under a separate category.
- \(C\): coalesced waiters served by a shared result, if measured separately.
- \(A\): number of actual **outbound HTTP introspection attempts** to the AS (including retries).
- \(U\): number of unique remote verification operations/logical call groups.

If using **one primary outcome per eligible request**, accounting must be designed so that:

\[
E = H_p + H_n + M + C
\]

Here `C` is reserved for requests waiting on an in-flight result and does not repeat cache hit/miss if this classification model is chosen. In another implementation, `C` may be counted as a subset of `M`; **the definition must be explicitly documented** and never double-counted.

### 6.1. Positive hit ratio

\[
\mathrm{PositiveHitRatio} =
\frac{H_p}{E}
\]

Indicates the probability that an eligible protected request uses a **verified active snapshot**. This is the key number for genuine API traffic.

### 6.2. Total cache hit ratio

\[
\mathrm{TotalHitRatio} =
\frac{H_p+H_n}{E}
\]

Used when analyzing remote call avoidance, but must not be treated as "percentage of authenticated requests". During a bot token spray, `H_n` can dominate.

### 6.3. Miss ratio

\[
\mathrm{EligibleMissRatio} = \frac{M}{E}
\]

Under separate `C` accounting, \(\mathrm{PositiveHitRatio}+\mathrm{NegativeHitRatio}+\mathrm{EligibleMissRatio}\) can be less than 1 because of waiters. Do not force the sum to 100% if the taxonomy does not guarantee a partition.

### 6.4. Effective AS request rate

\[
\mathrm{ASAttemptsPerProtectedRequest} =
\frac{A}{R}
\]

A configuration with retries can have `A/R > 1`. This measures actual workload, not just hit ratio.

### 6.5. AS call reduction against baseline

\[
\mathrm{RemoteAttemptReduction} =
1 -
\frac{A_{\mathrm{cache}}/R_{\mathrm{cache}}}
{A_{\mathrm{baseline}}/R_{\mathrm{baseline}}}
\]

This formula is only meaningful when **traffic mix and path/token reuse are normalized**, and baseline policy/AS conditions are comparable. Do not compare two different days while ignoring anonymous/malformed traffic volume.

### 6.6. Avoided calls

\[
\mathrm{AvoidedAttemptsPerSecond}
\approx \mathrm{BaselineExpectedAttemptsPerSecond}
-\mathrm{ObservedAttemptsPerSecond}
\]

You cannot infer the absolute number of avoided calls solely from `A` if the baseline is unnormalized or retries/single-flight/AS errors differ.

## 7. Numerical example: high hit ratio, but check AS and revocation

Suppose in 60 seconds there are **60,000 protected requests** (average 1,000 RPS). Among them:

| Group | Requests | Notes |
|---|---:|---|
| Eligible cache requests `E` | 48,000 | Low-risk routes. |
| Positive usable hits `H_p` | 34,800 | Verified active snapshot. |
| Negative usable hits `H_n` | 1,200 | Confirmed inactive denied. |
| Eligible misses `M` | 9,600 | May need to call AS. |
| Coalesced waiters `C` | 2,400 | Wait on 1 shared remote operation. |
| Bypass fresh-required | 12,000 | Critical routes must call AS. |
| **Total protected `R`** | **60,000** | 48,000 + 12,000. |

These numbers assume `E=H_p+H_n+M+C`.

**Positive hit ratio:** \(34800/48000=72{,}5\%\).

**Total hit ratio:** \(36000/48000=75\%\).

**Eligible miss ratio:** \(9600/48000=20\%\).

**Coalesced requests:** \(2400/48000=5\%\).

If actual remote logical operations are `9,600 misses + 12,000 fresh-only = 21,600` and there are **432 retry attempts**, total HTTP attempts to the AS are **22,032/60s = 367.2 attempts/s**. Compared to an assumed baseline of "every request calls AS once, no retries" at **1,000 attempts/s**, the relative reduction is approximately **63.3%**.

**But that is only performance:** If among 60,000 requests even 1 recently revoked token is accepted by the cache past the SLO, the cache **fails** security requirements despite reducing AS calls by 63.3%. And the assumed baseline needs to be **verified**; in practice, the baseline may already have had an L1 cache or single-flight.

### 7.1. Why group by tenant/route/region?

An overall figure of 72.5% can hide:

- Tenant A: 95% positive hits, very good latency.
- Tenant B: 20% hits due to high token turnover, p99 still poor.
- Admin route: 0% hits by **secure design**, not a bug.
- Region 1: L1 warm; Region 2: cache cold after deploy.

A dashboard with only a global ratio can encourage optimizing in the wrong direction.

## 8. Performance metrics: do not stop at averages

Some metrics to collect:

| Metric | Measurement Point | Meaning |
|---|---|---|
| `authn_total_duration` | From start of Bearer authentication to outcome. | Actual latency users experience for the authentication stage. |
| `cache_lookup_duration` | L1/L2 lookup and policy validation. | Is a cache hit actually fast? |
| `remote_introspection_duration` | Outbound HTTP to AS including/excluding retries per metric definition. | AS/network latency. |
| `cache_deserialization_duration` | L2 JSON/protobuf → verified snapshot. | Deserialization cost, schema compatibility. |
| `policy_validation_duration` | Check exp/issuer/aud/epoch/authorization metadata. | Do not skip policy just to lower latency. |
| `api_total_duration` | End-to-end HTTP API request. | Overall user experience. |
| `connection_acquire_duration` | Pool wait before remote HTTP. | Pool saturation/cascade. |
| `singleflight_wait_duration` | Time waiting on shared request. | Concurrency coordination overhead. |

### 8.1. Quantiles to prioritize

- **p50:** median.
- **p90/p95:** majority of users, alerts on tail trends.
- **p99/p99.9:** the tail, critical when AS timeouts drag out a subset of requests.

Example:

```text
Authn latency p50:  2 ms
Authn latency p95: 18 ms
Authn latency p99: 410 ms
```

Do not report "caching makes authn take only 2 ms" while ignoring the 1% of requests that have to wait 410 ms.

### 8.2. Avoid averaging p99 values

Taking p99 per instance/region and then averaging **does not equal** the overall p99 across all requests. Use summable histogram buckets with identical bucket boundaries and windows. Client-side precomputed percentiles usually cannot be aggregated directly.

### 8.3. Quantiles and bucket resolution

`histogram_quantile` on a Prometheus histogram is an estimate based on bucket boundaries; with coarse buckets near the SLO (e.g., 100ms), p99 may not be accurate enough. Choose service-level bucket boundaries upfront according to the latency SLO.

### 8.4. Amdahl's effect

If introspection accounts for 5% of request latency because a DB query takes 1s, reducing authn by 10ms may not noticeably reduce API p99. You must measure **end-to-end user-visible latency**, not just cache lookup.

## 9. L1/L2 cache: measuring each layer and effective hit

An RS may use:

```text
Bearer request
    |
    v
L1 in-process cache (microseconds)
    | miss
    v
L2 Redis/cluster cache (network + serialization)
    | miss
    v
AS HTTP introspection
```

Use three groups of metrics:

- L1: `l1_lookup_total{outcome=hit|miss|expired}` and `l1_lookup_duration`.
- L2: `l2_lookup_total{outcome=hit|miss|expired|error}` and `l2_lookup_duration`.
- Overall: `effective_verified_hit_total` for requests **not needing the AS**, after full policy validation.

### 9.1. Do not add L1 hit ratio and L2 hit ratio

L2 is only looked up after an L1 miss. Example:

```text
100 requests
  L1 hit: 60
  L1 miss: 40
  Trong 40 L1 miss:
    L2 hit: 30
    L2 miss: 10
```

- L1 hit ratio over all = 60/100 = 60%.
- L2 conditional hit ratio = 30/40 = 75%.
- Effective hit ratio = (60+30)/100 = **90%**.

**60% + 75% = 135%** is an incorrect calculation.

### 9.2. L2 hit ≠ usable positive hit if policy is invalid

If Redis returns an entry whose `exp` has passed or whose `aud` does not match, record `l2_lookup_found` but **do not increment `effective_verified_hit`**. Cached metadata does not prove permission on its own.

### 9.3. Cache promotion can extend TTL incorrectly

When promoting a snapshot from L2 to L1, **preserve the original immutable deadline**. Do not rewrite the L1 TTL to "5 seconds from promotion time" if the entry only had 1 second remaining.

### 9.4. Redundant two-tier cache

L1 hits increase, yet L2 Redis is still overloaded by cross-node invalidation? Measure RPC count, replication traffic, invalidation lag, and memory at each tier to know whether keeping L2 is worthwhile.

## 10. Hit ratio by token lifecycle and traffic pattern

**Token reuse pattern** determines cache benefit:

| Workload | Expected Hit Behavior | Measurement Risk |
|---|---|---|
| One user makes 100 API requests within token TTL. | Many hits if cache is warm. | Testing with one token makes hit ratio look overly rosy. |
| Millions of machines call each token once. | Low hit ratio. | Not a bug in the cache implementation. |
| SPA refreshes refresh/access tokens frequently. | Warmup misses as tokens rotate. | Failing to separate issuance rate/token churn. |
| Reused M2M Client Credentials token. | Hit ratio can be very high. | Audience/Client separation is critical. |
| Bots send random invalid tokens. | High negative-cache churn, little reuse. | Total hit ratio is skewed by attack traffic. |
| Rolling deployment restarts RS nodes. | L1 cold starts. | Comparing numbers before/after deploy can be skewed. |
| Region failover or autoscaling. | Uneven warm/cold caches. | Aggregates hide poorly performing regions. |

### 10.1. Measuring token churn without logging tokens

You can estimate **distinct protected keyed token fingerprints** via bounded sketches/counters with protected processing, without logging raw tokens or HMAC fingerprints as metric labels. Consider privacy, retention, re-identification, and cardinality estimator accuracy.

### 10.2. Skewed distribution laws

Token popularity often has **heavy hitters**: a few tokens account for many requests. Caching yields large benefits for this set; however, rate limiting is needed so one abused token does not consume all cache capacity.

### 10.3. Cold-start vs steady-state

With the same TTL configuration, a 10% hit ratio in the 60 seconds after rollout and 90% after 20 minutes can both be valid. Every report should record **warmup window** and **steady-state window** separately.

## 11. Cache miss cost and how "expensive" is it?

Not every miss has the same cost:

```text
MISS_ABSENT, AS healthy       => ~1 HTTP call
MISS_EXPIRED, AS healthy      => ~1 HTTP call
MISS_POLICY_REJECTED          => ~1 HTTP call hoặc immediate deny theo policy
MISS_ABSENT, AS unhealthy     => retries/timeout hoặc fail-fast
MISS coalesced with inflight  => waiter, không phát thêm HTTP
BYPASS_FRESH_REQUIRED         => ~1 HTTP call theo policy
```

### 11.1. Weighted miss cost

\[
\mathrm{ExpectedAuthnCost} =
P(H)\,C_H +
P(M)\,C_M +
P(C)\,C_C +
P(B)\,C_B
\]

Where \(C_H,C_M,C_C,C_B\) are the measured latency/cost for each type; the probabilities must form a **partition of the same population**. This is an expectation formula; p99 cannot be replaced by a simple multiplication of probabilities.

### 11.2. Why measure miss latency during an AS outage?

A cache that is very fast on hits but has misses waiting 5s can severely degrade p99. Prioritize timeouts/overall budgets/circuit breakers to bound miss impact, **never increase TTL indefinitely** to hide it.

## 12. AS call suppression: separating cache, single-flight, and retry

Measure actual HTTP requests sent to the AS:

```text
AS HTTP attempts = primary attempts + retries
                   + shadow-validation attempts
                   + explicit probes
```

Other sources may not serve user requests directly; classify `purpose=production|shadow|probe` using low-cardinality labels.

### 12.1. Miss suppression from single-flight

20 requests for the same T arrive right when the cache TTL expires:

- Without single-flight: may call the AS 20 times.
- With single-flight: 1 owner request calls the AS, 19 waiters wait.
- Cache hit ratio may still be 0 during the cold burst, yet **AS attempt reduction is large**.

Therefore, measure `singleflight_join_total` and `logical_remote_verifications_total` separately to avoid attributing the entire result to the cache.

### 12.2. Retry amplification

If the AS returns 503 and the RS performs 2 retries per logical call:

```text
logical remote verifications = 100/s
HTTP attempts to AS          = 300/s
retry amplification          = 3.0 attempts/logical verification
```

Cache hit ratio cannot capture a retry storm. Use the `attempts/logical remote calls` ratio and alert if it rises.

### 12.3. Circuit breaker

An OPEN breaker reduces AS attempts, but **that is not a cache saving** if a portion of requests fail closed. Distinguish:

- Saved by cache.
- Suppressed by single-flight.
- Suppressed by breaker/load shedding.
- Not attempted because of no token/freshness policy.

Simply reporting "AS traffic dropped 90%" during an AS outage may actually mean **failing to serve users**, not a cache optimization.

## 13. Measuring positive cache and negative cache accurately

### 13.1. Positive caching

`active=true` from the AS, verified context, and valid TTL. Key metrics:

- `positive_cache_hit_total`.
- `positive_cache_store_total`.
- `positive_cache_expired_total`.
- `positive_cache_policy_rejected_total`.
- `positive_cache_age_seconds` on hit.
- `positive_cache_ttl_remaining_seconds` on hit.
- `positive_cache_size`, `evictions_total`.

### 13.2. Negative caching

`active=false` confirmed by the AS, stored with bounded TTL/capacity if allowed by policy. Metrics:

- `negative_cache_hit_total`.
- `negative_cache_store_total`.
- `negative_cache_evictions_total`.
- `negative_cache_distinct_admissions_total` (coarse).
- `negative_cache_memory_bytes`.

**Do not** negative-cache timeouts, AS 401 caller errors, or 429/5xx responses as confirmed inactive. Conversely, caching active when the AS returns `active=false` is a critical bug.

### 13.3. Measurements that must not be misinterpreted

A 95% negative hit ratio can come from **one spammed junk token**, without indicating that legitimate users benefit. Likewise, a rising positive hit ratio accompanied by denials due to stale tokens must not be considered healthy.

### 13.4. DoS via negative cache

An attacker generates 10 million random token strings, causing the cache to store 10 million entries. Even at 100 B per entry, 1 GB is only the raw payload, before overhead/indices/replication. Admission filters, max size, bounded TTL, and rate limits are required.

## 14. Revocation correctness: measured differently from latency

An access token is revoked by the AS at time \(t_c\). The RS finally stops accepting the token per policy at \(t_d\).

\[
\Delta_{\mathrm{revoke}} = t_d - t_c
\]

**Revocation effective delay** is the time from the authoritative AS commit until the **last RS denial** within the scope that must be protected. If an RS receives no requests after revocation, you cannot infer "stopped accepting" merely from quiet logs; synthetic probes or reasonable state/TTL verification are needed.

### 14.1. Illustrative SLO example

Suppose the product requires:

> 99.9% of revocations take effect across all RS instances within **5 seconds** of the authoritative AS commit.

This is an **illustrative internal SLO**, not an RFC 7662 or Spring Security default. Both **node/region coverage, percentiles, and worst-case bounds** must be checked.

### 14.2. When does a cache violate the SLO?

- Positive cache TTL is 30s while the accepted revoke staleness budget is 5s.
- L1 TTL is renewed from L2 upon promotion.
- Revoke invalidation event is lost and TTL is not short enough.
- AS replica lag causes it to still return active=true after commit.
- In-flight introspection returns old state and repopulates the cache after revoke.
- Clock skew lets an expired snapshot live longer.
- Cache key mixes tenant/issuer/recipient, causing invalidation bypass.

### 14.3. Measure from AS commit, not from HTTP response

`POST /revoke` returning HTTP 200 does not necessarily reflect the moment every RS has received the revocation, nor does an AS returning 200 state whether the token existed beforehand (RFC 7009 notes privacy/idempotency). Capture the authoritative commit timestamp from AS audit logs or a controlled test harness.

### 14.4. Do not log raw tokens to measure

Synthetic tests can keep test-only tokens inside a secure harness; production metrics should record revoke latency by **region, issuer partition, and risk tier** using low-cardinality labels, without attaching token strings to metrics.

## 15. False acceptance and false denial in caching

A cache can cause two different types of errors:

| Error | Description | Severity |
|---|---|---|
| **False acceptance** | RS permits a request that current policy requires denying (e.g., expired/revoked/wrong aud). | **Security incident**. |
| **False denial** | RS denies a token that the AS/policy actually accepts. | Availability/correctness issue; may be caused by stale negative cache. |
| **Excessive permission** | RS grants broader authority than metadata/role permits. | **Privilege escalation**. |
| **Cross-domain cache reuse** | Snapshot from AS-A/aud Billing used on AS-B/Tasks. | **Trust isolation breach**. |
| **Stale but budget-allowed** | AS revoked recently, RS does not know yet, but within bounded policy. | An accepted risk; must still meet SLO. |
| **Stale beyond budget** | RS accepts past the deadline/SLO. | **Violation**, even if the token was previously active. |

### 15.1. You cannot detect all false acceptances from cache logs alone

If the RS uses a cached `active=true`, it does not know the AS just revoked T **unless there is an authoritative signal**. Therefore, do not claim "false acceptance metrics = 0" simply because no warnings appear. Ground-truth tests, AS audit correlation, revocation probes, and consistency mechanisms are required.

### 15.2. How does shadow introspection help?

A subset of cache hits can be rechecked **off the decision path** to estimate metadata freshness. However:

- Shadow requests must be rate-limited and must not send live tokens outside trusted AS instances.
- An AS policy returning `active=false` could be due to a different caller; ensure the same caller/trust context.
- Shadow responses should not retroactively alter an already completed authorization decision; if a revocation is detected, invalidate/alert according to security policy.
- Shadow calls affect AS QPS and have privacy/cost implications; separate traffic with `purpose=shadow`.
- Sampling can miss rare errors; do not treat shadow validation as a formal guarantee.

### 15.3. Expired tokens are bugs that can be tested proactively

If `now >= exp` and the RS still permits the request due to cache, that is a deterministic bug that does not require asking the AS. Write property tests for the `now==exp` boundary, clock skew, and L1/L2 promotions.

## 16. Operational SLOs: a proposed scorecard with guardrails

Example **hypothetical thresholds** for the Tasks API (must be calibrated per workload):

| Item | Hypothetical SLO/Guardrail | Why |
|---|---|---|
| Positive usable hit ratio | ≥ 70% on low-risk eligible steady-state traffic. | Ensures the cache is useful for the target workload. |
| AS HTTP attempts reduction | ≥ 50% compared to traffic-normalized baseline. | Real load reduction on the AS. |
| Authn p99 | ≤ 100 ms when AS is healthy and cache is warm. | Reduces user-facing tail latency. |
| API p99 | No regression vs. baseline; target ≥ 10% reduction. | End-to-end outcome. |
| Cache lookup p99 | ≤ 10 ms for combined L1/L2 within region. | Cache does not introduce a new bottleneck. |
| Revocation effective delay | ≤ 5s per approved risk policy. | Staleness stays within budget. |
| Expired token acceptance | **0** in deterministic tests. | Security correctness. |
| Cross-audience/issuer acceptance | **0** in negative tests. | Trust isolation. |
| Known-revoked token acceptance | **0** once authoritative tombstone is visible. | Do not override revocation. |
| Cache key/metric secret leakage | **0** per scanning/tests. | Protect bearer credentials. |
| AS outage cache miss behavior | **Fail closed**, do not create a principal. | Do not grant access from a dependency failure. |
| Memory per cache instance | Within capacity budget, no OOM. | Availability. |

**A multi-objective problem:** If hit ratio is high but the revocation SLO fails, do not trade away security to continue rollout just because latency looks good. Security guardrails are **gating criteria**, not something that can be offset by performance scores.

## 17. Measuring cache size, entry weight, and eviction

You need to know how much memory the cache consumes for each 1% hit gain.

### 17.1. Memory components

```text
Total cache memory ≈
    serialized metadata bytes
  + cache key/digest bytes
  + entry objects / map indices
  + TTL/expiry structures
  + allocator/GC overhead
  + replication/L1 copies
```

Do not take `JSON payload length * entry count` and treat it as actual RSS.

### 17.2. Memory metrics

- `cache_estimated_size`: number of entries.
- `cache_weighted_size_bytes`: weight estimate if supported by the implementation.
- `cache_eviction_total{cause=capacity|expired|manual}`.
- JVM heap usage / GC pause for L1 cache.
- Redis `used_memory`/`evicted_keys`/`expired_keys` for L2.
- L2 network egress and connection pool health.

### 17.3. Capacity eviction differs from TTL expiration

If the cache has a 5s TTL but lacks memory, entries get evicted after 1s → low hit ratio; increasing TTL in this case will not help if capacity/eviction policy is not fixed. Conversely, increasing capacity can reduce evictions, but **must not extend the deadline**.

### 17.4. Hits per MB

An analytical metric:

\[
\mathrm{HitsPerMBMinute} =
\frac{\mathrm{EffectivePositiveHitsInWindow}}
{\mathrm{AverageResidentMemoryMB}\times \mathrm{WindowMinutes}}
\]

This is a **reference** efficiency indicator, not a security policy. It does not replace revocation/expiry checks.

## 18. AS dependency cost and operational budget

AS introspection can involve:

```text
TLS + HTTP client processing
  -> AS authn of introspection caller
  -> token state DB/cache lookup
  -> grant/issuer/tenant/scope/expiry policy
  -> response JSON
```

Avoiding 1 AS request does not just save network; it can save database reads, CPU, connection pools, and autoscaling capacity.

### 18.1. Cost estimation

Suppose:

- Before caching: 1,000 AS attempts/s.
- After caching: 370 AS attempts/s under comparable traffic.
- Each AS attempt takes an average server-side CPU time = 3ms (assumed).

```text
CPU-seconds avoided per second
  = (1000 - 370) * 0.003
  = 1.89 CPU-seconds per second
```

This is an estimate of **CPU demand level**, not an exact reduction of 1.89 CPU cores/bill, because caching, idle capacity, instance sizes, DB, queueing, and autoscaling behave nonlinearly.

### 18.2. Include cache costs too

Caching adds:

- Redis instance/network.
- L1 heap and GC.
- Serialization/deserialization.
- Invalidation/event bus.
- Security operations for keys/secrets/cache ACLs.
- Observability/alerts/testing.
- Operational complexity and incident risk.

An effective design must demonstrate a **net gain** in latency/AS cost while security guarantees remain intact.

### 18.3. Break-even point

If the AS already has a highly optimized local token status cache and low RTT, a distributed L2 call can be **slower than direct introspection** in some regions. Benchmark in practice instead of assuming "having Redis is faster".

## 19. Design the metrics contract before instrumenting

A metric contract must specify **name, unit, event boundary, labels, denominator, and owner**. Never create a counter named `cache_hit` without knowing whether it represents an L1 hit, Redis found, or a validated positive snapshot actually used.

| Logical Metric | Type | Recording Point |
|---|---|---|
| `security.opaque.protected.requests` | Counter | Each protected request entering the authentication path. |
| `security.opaque.cache.decision` | Counter | One outcome per eligible request: positive_hit/negative_hit/miss/coalesced. |
| `security.opaque.cache.bypass` | Counter | Fresh-only/no-token/malformed. |
| `security.opaque.cache.layer.lookups` | Counter | L1/L2 lookup hit/miss/expired. |
| `security.opaque.cache.snapshot.age` | DistributionSummary/seconds | Age at the moment a valid snapshot is used. |
| `security.opaque.cache.snapshot.remaining` | DistributionSummary/seconds | Time until fixed deadline on hit. |
| `security.opaque.cache.entries` | Gauge/entries | Entry count at each layer. |
| `security.opaque.cache.evictions` | Counter | TTL/capacity/manual invalidation causes. |
| `security.opaque.as.logical.verifications` | Counter | Each execution of remote verification logic, excluding retries. |
| `security.opaque.as.attempts` | Counter | Each actual outbound HTTP attempt, including retries. |
| `security.opaque.as.duration` | Timer/seconds | Each outbound attempt, including failures. |
| `security.opaque.authn.duration` | Timer/seconds | Authentication path cache/AS/policy. |
| `security.opaque.singleflight.joins` | Counter | Request joins an in-flight verification. |
| `security.opaque.singleflight.wait` | Timer/seconds | Wait latency of coalesced requests. |
| `security.opaque.fallback.uses` | Counter | Verified cache used during AS outage. |
| `security.opaque.fallback.denied` | Counter | Deadline/route trust requirements not met. |
| `security.opaque.revocation.probe.delay` | Timer | Synthetic revoke commit → final RS denial. |
| `security.opaque.revocation.probe.failure` | Counter | Ground-truth probe violated SLO. |
| `security.opaque.as.caller.auth.errors` | Counter | AS HTTP 401/403 for RS caller context. |

These are **application-specific metric names**, not built-in Spring metrics guaranteed to exist. When exporting to Prometheus, Micrometer may convert dots to underscores and append `_total`/`_seconds` suffixes. Verify against the actual `/actuator/prometheus` endpoint of the deployment.

### 19.1. One eligible request has only one final cache decision

If the pipeline misses L1 and then hits L2, do not record two outcomes `MISS` + `HIT` into the **same final-decision counter**. To preserve the denominator:

```text
One eligible request:
  L1 outcome = miss           -> layer lookups
  L2 outcome = valid positive -> layer lookups
  Final cache decision        -> positive_hit (count once)
```

If the request waits on single-flight, define `coalesced` or `miss+coalesced` consistently; never double-count inadvertently.

### 19.2. Which labels are allowed?

```text
service      = tasks-api | billing-api
issuer_alias = auth-main | auth-legacy
region       = ap-southeast-1 | eu-central-1
cache_layer  = l1 | l2 | effective
outcome      = positive_hit | negative_hit | miss | coalesced
route_tier   = read_bounded | fresh_only | public
reason_class = expired | policy_reject | absent | capacity
```

All values must be **allowlisted enums/trusted deployment values**, never taken from unverified OAuth claims or client headers.

### 19.3. Forbidden labels

Raw tokens, token prefix/suffix, `sub`, email, `client_secret`, user ID, HMAC token fingerprint, full paths containing object IDs, arbitrary IPs, exception text. These values can leak data and cause cardinality explosion.

## 20. Micrometer instrumentation for cache decision and AS HTTP attempts

A minimal Spring/Micrometer helper:

```java
package example.tasks.security.metrics;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.util.Set;
import java.util.concurrent.TimeUnit;

public final class OpaqueCacheMetrics {

    private static final Set<String> ALLOWED_OUTCOMES = Set.of(
        "positive_hit", "negative_hit", "miss", "coalesced"
    );

    private final MeterRegistry registry;

    public OpaqueCacheMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordEligibleDecision(
        String outcome, String routeTier
    ) {
        if (!ALLOWED_OUTCOMES.contains(outcome)) {
            throw new IllegalArgumentException("Unknown outcome");
        }
        if (!Set.of("read_bounded", "fresh_only")
                .contains(routeTier)) {
            throw new IllegalArgumentException("Unknown tier");
        }

        registry.counter(
            "security.opaque.cache.decision",
            "outcome", outcome,
            "route_tier", routeTier
        ).increment();
    }

    public void recordHttpAttempt(
        long elapsedNanos,
        boolean receivedHttpResponse
    ) {
        String result = receivedHttpResponse
            ? "http_response" : "transport_failure";

        registry.counter(
            "security.opaque.as.attempts",
            "purpose", "production",
            "result", result
        ).increment();

        Timer.builder("security.opaque.as.duration")
            .description("Outbound introspection HTTP attempt")
            .tag("result", result)
            .publishPercentileHistogram()
            .register(registry)
            .record(elapsedNanos, TimeUnit.NANOSECONDS);
    }
}
```

**Limitations:** The helper does not provide caching, policy, an HTTP client, authorization, or security guarantees on its own; it is purely instrumentation. `receivedHttpResponse=true` **does not prove `active=true`**, because the AS can return HTTP 200 `active=false` or HTTP 500. To know the token state, a separate parser/authentication outcome metric is needed.

### 20.1. Measuring with a monotonic clock

```java
long start = System.nanoTime();
boolean receivedResponse = false;
try {
    // asClient là transport giả định, không phải Spring built-in.
    HttpResult result = asClient.postIntrospection(token);
    receivedResponse = true;
    return result;
} finally {
    metrics.recordHttpAttempt(
        System.nanoTime() - start,
        receivedResponse
    );
}
```

`HttpResult`/`asClient` are illustrative types. If the HTTP client throws an exception or times out, timing is still recorded in `finally`. For security expiry, use trusted timestamps/`Clock`, not monotonic duration instead of epoch `exp`.

### 20.2. Record exactly once

An eligible request traversing L1, L2, and a remote call must still **increment the final decision counter only once**. Each HTTP retry must increment the AS attempt counter separately. If the wrapper is invoked repeatedly in subfilters, double-counting must be prevented.

### 20.3. Do not attach token labels

Do not add `.tag("token", rawToken)` or `.tag("sub", principal.getName())`; it both leaks bearer credentials/PII and creates millions of time series.

### 20.4. Histograms have a cost

`publishPercentileHistogram()` creates additional series. Choose buckets aligned with the SLO and check storage/cardinality. Do not enable full histograms across thousands of arbitrary tenants.

## 21. PromQL: querying directly from counters with the right denominators

The queries below assume the Prometheus registry transforms metric names as described. **Actual names must be verified** as they depend on the Micrometer/Prometheus version and custom naming conventions.

### 21.1. Positive hit ratio on eligible read routes

```promql
sum(rate(security_opaque_cache_decision_total{
  route_tier="read_bounded",
  outcome="positive_hit"
}[5m]))
/
clamp_min(
  sum(rate(security_opaque_cache_decision_total{
    route_tier="read_bounded"
  }[5m])),
  1e-9
)
```

Accurate when each eligible read request records **one outcome**. If instrumentation is missing, the ratio can be wrong without the chart showing an error.

### 21.2. Negative hit ratio

```promql
sum(rate(security_opaque_cache_decision_total{
  route_tier="read_bounded",
  outcome="negative_hit"
}[5m]))
/
clamp_min(
  sum(rate(security_opaque_cache_decision_total{
    route_tier="read_bounded"
  }[5m])),
  1e-9
)
```

Do not merge this with the positive ratio to claim "percentage of valid tokens served via cache", because negative cache is only used to deny.

### 21.3. HTTP attempts to AS per protected request

```promql
sum(rate(security_opaque_as_attempts_total{
  purpose="production"
}[5m]))
/
clamp_min(
  sum(rate(security_opaque_protected_requests_total[5m])),
  1e-9
)
```

This is not a miss ratio: remote attempts also depend on retries, fresh-only routes, single-flight, and circuit breakers.

### 21.4. AS attempts/s broken down by trusted issuer

```promql
sum by (issuer_alias) (
  rate(security_opaque_as_attempts_total{
    purpose="production"
  }[5m])
)
```

Applicable only if the application **already instruments the `issuer_alias` label** from trusted config. The helper in section 20 does not declare this label yet, so it must be added in a controlled way if needed.

### 21.5. Retry amplification

If `security_opaque_as_logical_verifications_total` is present:

```promql
sum(rate(security_opaque_as_attempts_total{
  purpose="production"
}[5m]))
/
clamp_min(
  sum(rate(security_opaque_as_logical_verifications_total[5m])),
  1e-9
)
```

One logical verification can have multiple HTTP attempts; a ratio >1 is not automatically an error, but a sudden spike during an AS outage is a sign of a retry storm.

### 21.6. Authn latency p99

```promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(security_opaque_authn_duration_seconds_bucket[5m])
  )
)
```

Requires `security.opaque.authn.duration` instrumented as a Timer with histogram buckets. `_bucket` only exists when the registry/exporter is properly configured for histograms.

### 21.7. Authn latency p95 by region

```promql
histogram_quantile(
  0.95,
  sum by (region, le) (
    rate(security_opaque_authn_duration_seconds_bucket[5m])
  )
)
```

Requires a `region` label from infrastructure config, not from untrusted requests.

### 21.8. Revocation probe violations

```promql
sum(increase(
  security_opaque_revocation_probe_failure_total[10m]
)) > 0
```

This metric is only trustworthy when ground-truth probes are actually running and have coverage. "0 violations" when probes have stopped running does not prove safety.

### 21.9. When there is no denominator, report N/A

`clamp_min` avoids division-by-zero but can display 0% when there is no eligible traffic; pair it with a sample-count panel and an **insufficient sample / no traffic** state. Do not use 0% to claim "the cache is performing poorly".

## 22. Histograms: measure p99 properly, do not average p99 values

Examples that need measuring:

- Cache L1/L2 lookup latency.
- AS outbound HTTP attempt latency.
- Total authentication latency.
- Total API latency.
- Single-flight wait latency.
- Snapshot age/remaining TTL histograms.

### 22.1. Latency SLO formula with classic histograms

If the SLO is 99% of authn requests under **100ms**, and there is a `le="0.1"` bucket:

```promql
1 -
(
  sum(rate(security_opaque_authn_duration_seconds_bucket{
    le="0.1"
  }[5m]))
  /
  clamp_min(
    sum(rate(security_opaque_authn_duration_seconds_count[5m])),
    1e-9
  )
)
```

The result is an estimate of the fraction of **requests exceeding 100ms**; having the exact bucket is an important precondition. If using native histograms or buckets without a 100ms boundary, the query/interpolation changes.

### 22.2. Do not aggregate percentiles by averaging

Taking per-pod p99 and averaging **does not equal** cluster-wide p99. Use histogram buckets summed across `le`, with the same bucket scheme and window.

### 22.3. Tail latency can be bad even as hit ratio rises

If L2 Redis p99=300ms due to a hot shard, hit ratio goes up yet requests remain slow. Measure connection pools, serialization, GC, and total request latency. Do not look at cache hits in isolation.

### 22.4. Sample size

If there are only 10 requests in 5 minutes, p99 is close to the maximum value and unstable. Display request counts alongside 5m/1h windows or windows suited to the workload.

## 23. Measuring snapshot age and remaining TTL

Suppose:

```text
verified_at:     10:00:00.000
cache_not_after: 10:00:05.000
hit_time:        10:00:04.998

snapshot_age:    4.998s
remaining_ttl:   0.002s
```

A cache with an 80% positive hit ratio but 29s p99 snapshot age is a greater risk than a cache with a 70% hit ratio and 2s p99 age if the revocation SLO is 5s.

### 23.1. What to measure?

- `snapshot_age_seconds` p50/p95/p99 on **usable positive hits**.
- `cache_ttl_remaining_seconds` distribution.
- Fraction of hits in the last 10% of TTL.
- Proportion of misses due to token `exp` vs policy TTL.
- Ratio of fallback uses during an AS outage and their age.

### 23.2. Mean age is not enough

An average age of 1s can still hide a 30s tail. Policy must enforce an **absolute deadline** rather than relying on metric alerts.

### 23.3. Do not reset TTL on L2→L1 promotion

If an L2 entry has 2ms left and L1 gives it a fresh 5s TTL, that is a bug. Test preserving the original fixed `cacheNotAfter` and record expiry-related rejections.

## 24. Negative caching and token spray

Negative caching only avoids AS lookups if the **same invalid token** is presented repeatedly. With hundreds of thousands of random tokens per minute, there may be no reuse.

| Metric | Signal |
|---|---|
| `negative_cache_hits_total` | Avoids repeated AS lookups for confirmed inactive tokens. |
| `negative_cache_admissions_total` | Rate of adding new negative entries. |
| `negative_cache_evictions_total` | Cache churn/capacity pressure. |
| `negative_cache_bytes` | Memory cost. |
| `as_confirmed_inactive_total` | Count of reliable `active=false` conclusions. |
| `as_dependency_failure_total` | Do not mix with inactive. |
| `distinct_invalid_tokens_estimate` | Detect token spray via bounded sketch/sampling. |

### 24.1. DoS via cache

An attacker sends `T1, T2, ..., T1000000`, forcing the cache to add many keys. Max size/admission policies, low TTL, and rate limits are required, and raw tokens must not be used as Redis keys.

### 24.2. Do not cache outages as inactive

AS HTTP 500/429/timeouts are not confirmed `active=false`. Caching these errors as negative token state corrupts metrics and user experience after the outage.

### 24.3. Privacy of sketches

Count-Min Sketch/HyperLogLog or keyed hashes can estimate token reuse without storing raw values, but still constitute credential-related processing; protect the secret hash key and retention, and do not put fingerprints into metric labels.

## 25. Shadow introspection: comparing cached results against AS ground truth

To evaluate data staleness, a very small percentage of **verified cache hits** can be selected and sent as an additional introspection request to a **trusted AS** to compare active status and metadata.

```mermaid
flowchart LR
    REQ[Bearer request] --> HIT[Cache verified hit]
    HIT --> AUTH[Authorization decision theo policy]
    HIT --> SAMPLE{Selected for bounded shadow check?}
    SAMPLE -->|No| DONE[Normal metrics]
    SAMPLE -->|Yes| AS[Trusted AS introspection]
    AS --> COMPARE[Compare active/scope/aud/exp]
    COMPARE --> OBS[Sanitized mismatch metrics]
    COMPARE --> REVOKE[Invalidate/escalate if trusted revoke learned]
```

### 25.1. A shadow mismatch is not an AS dependency error

If the AS returns HTTP 200 `active=false` for a token cached as active, this is a **staleness signal**. If the AS times out, there is no ground truth to compare against, so record a dependency error and **do not infer the token is stale**.

### 25.2. Shadow checking is not a formal guarantee

1% sampling can miss rare violations. Report sampling fraction, matched requests, coverage, and uncertainty. For the revocation SLO, synthetic probes/authoritative events are needed.

### 25.3. Shadow calls have a cost

For example, at 800 cached hits/s, a 1% shadow sample = 8 extra AS calls/s. Count `purpose="shadow"` separately; do not hide this traffic during capacity planning.

### 25.4. Do not leak tokens to third parties

Shadow calls must use the same trust domain/client auth context. Never send raw bearer tokens to analytics vendors or debug servers; log sanitized outcomes only.

## 26. Synthetic revoke probes: measuring real delay

A probe with ground truth should:

1. Issue a synthetic opaque access token from a test-enabled AS.
2. Have the RS introspect and cache `active=true`.
3. Have the AS commit revocation; capture the **authoritative commit timestamp** via a protected audit/test hook.
4. Call a safe/no-side-effect protected probe endpoint across each RS node/region.
5. Identify the last node to stop accepting T.
6. Compute delay, record histograms/violations, and never record raw tokens in metrics.
7. Check cache TTL, AS replication, invalidation, and tombstones when delay exceeds the SLO.

### 26.1. Do not use AS HTTP 200 revoke as proof that RSs have denied

The AS completing `/revoke` does not prove every RS has observed the new state; measure end-to-end.

### 26.2. Probe resolution

If probing every 500ms, the result is only accurate within that interval and should not be advertised as 1ms resolution. Keep clocks synchronized and report the sampling interval.

### 26.3. Do not use payment/admin mutations to probe

Use a dedicated safe endpoint with no side effects. Account for routing to every node or sticky sessions to avoid missing an unprobed node and falsely declaring cluster SLO compliance.

### 26.4. Privacy

Use synthetic test tokens stored securely in the harness; never place token values into app logs, dashboards, or tickets.

## 27. Baseline: no cache, but still with security

When measuring "how much the cache saved", the baseline is **each eligible request still going through trusted AS introspection and full audience/scope/object checks**, not disabling authentication entirely.

### 27.1. Variables that must be kept identical

- Route/method distribution.
- Positive/negative token rate, token reuse, and churn.
- Traffic rate/concurrency and client retry pattern.
- AS health/region/network RTT.
- Token TTL and revocation/security policy.
- RS/AS instance CPU, memory, and connection pools.
- TLS session reuse and AS DB/cache conditions.
- Rolling deployments, autoscaling, and cache warmup.

### 27.2. Before/after is not enough

A 1,000 RPS day and a 200 RPS day cannot be compared by raw AS QPS. Normalize attempts per protected request, stratify by route tier, and use matched tests/canaries.

### 27.3. Do not use `permitAll` as a baseline

An unauthenticated endpoint returning 200 is only faster because it **skips security**, not because caching is better. Both control and treatment must enforce the same security contract.

## 28. Canary/A-B: isolating the true effect of caching

Roll out caching in stages rather than enabling it on all RS instances at once:

```mermaid
flowchart TD
    BASE[Baseline cùng security policy] --> TEST[Staging + functional/negative tests]
    TEST -->|Pass| CANARY[Canary 1–5% hoặc selected pods]
    TEST -->|Fail| STOP[Block rollout]
    CANARY --> EVAL{Latency/AS savings cải thiện?}
    EVAL -->|Không| STOP
    EVAL -->|Có| SEC{Expiry/revocation/trust guardrails đạt?}
    SEC -->|Không| STOP
    SEC -->|Có| RAMP[Gradual rollout + dashboards]
    RAMP --> REVIEW[Compare equal route/region/token mix]
    REVIEW --> FINAL[Adopt policy or rollback]
```

### 28.1. Fairness between cohorts

Control and treatment must maintain the **same scope/audience/issuer/object authorization**. If treatment skips validation to be faster, it is not a cache A/B test—it is a bypass.

### 28.2. Interference

Canary pods using a cache can reduce load on the AS and make **control pods faster too**. Since Redis/AS are shared resources, A/B estimates can suffer from interference; document the architecture and avoid claiming absolute effectiveness solely from the delta between cohorts.

### 28.3. Cohort selection and privacy

Select cohorts by deployment pod/route tier or a stable trusted assignment. Never put raw tokens/fingerprints/user IDs in metric labels. With sticky sessions, ensure cohorts have comparable traffic mix and are not biased toward hot clients.

### 28.4. Rollback criteria

Halt rollout immediately upon detecting:

- Expired/revoked/wrong-issuer/wrong-audience tokens accepted.
- Revocation SLO violation.
- L1/L2 cache key isolation or policy validation failure.
- AS attempts do not drop after normalizing traffic.
- Significant degradation in p99/GC/Redis/connection pool.
- Increased false denials or availability regressions.

## 29. Load testing: simulate diverse token patterns instead of just one hot token

| Scenario | Illustrative Workload | What to Measure |
|---|---|---|
| Hot token | 10 active tokens, 10,000 RPS. | L1 hits, lock contention, CPU. |
| Warm realistic | 10,000 tokens, Zipf-like popularity. | Realistic hit ratio and p95/p99. |
| One-shot | 100,000 tokens, 1 request per token. | Miss overhead, cost, churn. |
| Invalid spray | 100,000 random invalid tokens. | Negative cache admission/DoS, AS load. |
| Token rotation | Access tokens rotating continuously. | Warmup/miss rate vs issuance. |
| Mixed risk tiers | Read bounded + admin fresh-only. | Bypass accounting and security. |
| Multi-region | One region cache cold, one region warm. | L1/L2/AS RTT p99. |
| Revoke storm | Many tokens revoked simultaneously. | Invalidation throughput and lag. |
| AS 429/5xx | Throttling and temporary errors. | Retry/circuit/capacity, no false inactive. |
| AS slow tail | 1% of calls delayed by several seconds. | API p99, pool wait, single-flight. |
| Redis outage | L2 unreachable. | Stampede to AS or controlled shedding. |
| AS stale replica | Failover to replica that has not seen revoke. | Wrongly active responses/SLO. |

These workload numbers are test examples, not actual user traffic levels.

### 29.1. Open-loop vs closed-loop

A closed-loop generator that waits for a response before sending the next request can **hide backlog when the server slows down** (coordinated omission). To evaluate capacity/tail latency, test open-loop or constant-arrival-rate with recorded offered/completed traffic.

### 29.2. Warm-up and steady-state

Explicitly record when measurement starts, when the cache stabilizes, and any deployments/evictions/GC events. Do not compare the first 1-minute cold start against 1 hour later when warm and conclude the cache improved performance 100x.

### 29.3. Run on real API paths

A synthetic endpoint returning a fixed 200 easily makes authn appear to take a larger fraction of latency than in production. Test alongside realistic business paths, database latency, and object authorization.

### 29.4. Never put live tokens into load-test artifacts

A mock AS can issue synthetic tokens; never put production access/refresh tokens, RS client secrets, or introspection bodies into k6/JMeter logs and CI reports.

## 30. Optimizing TTL along the security-constrained frontier

Example table of **hypothetical** results for the same workload:

| Positive TTL | Positive Hit Ratio | AS Attempts/1,000 Req | Snapshot Age p99 | Worst Revoke-Probe Delay |
|---|---:|---:|---:|---:|
| 0 seconds | 0% | 1,000 | N/A | 0.8s |
| 1 second | 38% | 640 | 0.98s | 1.7s |
| 2 seconds | 58% | 450 | 1.96s | 2.7s |
| 3 seconds | 71% | 330 | 2.94s | 3.8s |
| 5 seconds | 79% | 240 | 4.88s | 6.1s |
| 10 seconds | 86% | 180 | 9.6s | 11.0s |

If the requirement is a maximum **5-second** revoke SLO, the 5s/10s TTL options in the table **fail**. Choose the 3s TTL even though its hit ratio is not the highest.

### 30.1. Adjusting TTL does not mean changing token lifetime

Token `exp` is another upper bound. The cache must not outlive `exp` even if the TTL policy is larger.

### 30.2. Marginal benefit

Going from a 3s TTL to 5s increases hits by 8 percentage points, but increases revoke delay by 2.3s and breaches the SLO. That is an **unacceptable** trade-off when the security guardrail is fixed.

### 30.3. Do not extend TTL during AS outages

An adaptive policy `if AS timeout then TTL += 30s` can resurrect revoked tokens past the budget. The deadline must be immutable from the verified result or clamped by an approved upper bound.

## 31. Evaluating memory and cache cost

A more aggressive cache can reduce AS calls, but costs L1 heap/L2 Redis and event bus resources:

```text
Memory ≈
  verified metadata + protected key + entry/header overhead
  + allocator/index/TTL structure + replicas + L1 copies
```

### 31.1. Memory/capacity metrics

- Cache entry count, bytes/weight.
- Evictions due to capacity vs TTL.
- JVM heap, GC pauses, and CPU for L1.
- Redis `used_memory`, `evicted_keys`, fragmentation, network traffic.
- Serialization/deserialization duration and failures.
- Connection pool/acquisition time if L2 is over the network.
- Invalidation queue lag/backlog.

### 31.2. Hits per MB

\[
\mathrm{EffectiveHitsPerMBMinute}
= \frac{\mathrm{EffectivePositiveHits}}
{\mathrm{AverageMemoryMB}\times\mathrm{Minutes}}
\]

Only an efficiency signal, **not a security objective**. Do not increase TTL in violation of the SLO just to improve this number.

### 31.3. Engineering and incident costs

Caching adds system complexity: versioned schemas, key rotation, cache ACL/TLS, invalidation delivery, observability, on-call, and disaster recovery. ROI must include maintenance costs and operational risk.

### 31.4. An L2 cache can be slower than the AS

If the AS already runs close to the RS with a very fast token store cache, cross-region Redis adding RTT might not be worth it. Benchmark end-to-end with the actual region topology.

## 32. Capacity planning for the AS from actual miss rates

Suppose expected peak load is:

```text
Protected requests/s     = 5,000
Eligible share           = 80% => 4,000/s
Usable cache hits        = 75% of eligible
Coalesced waiters        = 5% of eligible
Fresh-only requests      = 1,000/s

Remote logical operations/s:
  4,000 * (1 - 0.75 - 0.05) + 1,000
  = 1,800

Retry amplification = 1.1 attempts/logical operation
AS outbound HTTP attempts/s = 1,980
```

Assumes the groups are mutually exclusive and each logical operation involves one initial attempt before retries.

### 32.1. Little's Law

If AS average in-flight time is 50 ms:

\[
L = \lambda W = 1980 \times 0,05 = 99
\]

99 is the **ideal average concurrency**, not the pool size for peak; p99/bursts/retries can make max concurrency much larger.

### 32.2. Worst case when cache is completely lost

L1 cold starts, Redis outages, and traffic bursts can cause all 5,000 requests/s to need the AS. If the AS lacks capacity, the RS needs bounded queues/circuit breakers/fail-closed shedding. Do not size the AS for only 1,980 attempts/s without disaster scenarios.

### 32.3. Single-flight prevents miss stampedes

When 500 requests for the same token miss simultaneously, single-flight cuts remote calls, yet adds waiter delay and owner risk. Measure `coalesced_count`, `max_inflight`, `wait_duration`, and timeouts.

## 33. Hit ratio by operation/risk tier

Example:

```text
Read bounded routes:
  90% traffic
  eligible hit ratio = 85%

Fresh-only admin/financial routes:
  10% traffic
  intended cache hit = 0%
```

A global positive hit ratio over protected requests = 76.5% does **not** mean eligible caching only achieved 76.5%. Both denominators must be shown clearly.

### 33.1. Do not assume GET is low risk

A `GET /api/export-all-customers` can be more sensitive than many POSTs. Risk tier depends on data/side effects/consistency, not just the HTTP verb.

### 33.2. Scope does not replace object authorization

An active token with `SCOPE_tasks:read` still must not read another tenant's task. Measure route-level authorization denials separately and keep object checks even on a cache hit.

### 33.3. A fresh-only operation is not a cache miss

`POST /api/admin/rotate-keys` requiring online verification per policy must record `BYPASS_FRESH_REQUIRED`; do not use it to lower the eligible hit ratio and do not enable fallback via token cache.

## 34. Multi-region: aggregates easily hide issues

Example:

```text
Region A:
  positive hit ratio = 90%
  AS p99 = 80 ms
  revoke delay = 2 s

Region B:
  positive hit ratio = 30%
  AS p99 = 500 ms
  revoke delay = 7 s
```

With a 5s revoke SLO, Region B violates it. The global average cannot compensate.

### 34.1. Metrics by region and trusted issuer alias

Use deployment-controlled labels; never take the issuer string from raw client requests. Separate AS caller identity/endpoint clusters according to trusted config.

### 34.2. Failover to a stale replica

A backup AS can return `active=true` after an AS primary revoke commit. A new cache entry could be written from the stale response. Measure AS replication lag/version/tombstone consistency within AS capabilities; do not assume failover is always accurate.

### 34.3. Cross-region L2 Redis

A global Redis can make L2 p99 high. Compare local L1 hits, L2 network hits, and direct AS requests within the same region.

### 34.4. Cache warmup after rolling deploys

A region that has just scaled up nodes has heavy L1 misses; annotate deployment events on dashboards and compare warmed windows.

## 35. Measuring resilience during AS outages without rewarding fail-open

During an outage, AS attempts can drop 100% because the circuit breaker opens, while most protected requests fail closed. **Reduced QPS does not prove cache effectiveness.**

### 35.1. Additional metrics

| Metric | Meaning |
|---|---|
| `fallback_verified_uses_total` | Still-valid verified snapshot used while AS is unavailable. |
| `fallback_denied_total` | No eligible snapshot or fresh-only policy. |
| `as_dependency_failure_total` | Categorized timeout/429/5xx/TLS failures. |
| `breaker_open_seconds` | Duration spent halting calls to the AS. |
| `bulkhead_rejected_total` | Calls rejected due to resource bounds. |
| `authn_unavailable_total` | Unable to verify; protected request denied/unavailable. |
| `snapshot_deadline_exceeded_total` | Cached evidence expired and was not extended. |
| `api_authorized_success_total` | Business operations served after **full authz**, not just any HTTP 200. |

### 35.2. AS 401 is different from RS 401

An AS HTTP 401 to the RS introspection client caused by credential rotation does not prove the bearer token is invalid. Record `as_http_status` and `rs_status` separately by stage/outcome. Never negative-cache AS caller errors as `active=false`.

### 35.3. Fail closed is an invariant

Cache miss/expired during an AS outage → do not create an authenticated principal. A verified snapshot may only be used within its immutable deadline, matching issuer/audience/expiry/revoke policy and on approved routes.

### 35.4. Recovery time

Measure from when the AS becomes healthy again until the circuit breaker half-opens and token verification operates normally; verify no negative-cache outage entries or positive sliding TTLs remain.

## 36. Revocation event lag and stale-write race

A special edge case:

```text
T0: RS bắt đầu introspection T, AS replica version=4 trả active=true.
T1: AS commit revoke(T), version=5.
T2: Invalidation event xóa cache(T).
T3: In-flight response từ T0 về.
T4: RS ghi lại active=true/version=4 nếu không có fencing.
```

This is a **stale write** that can resurrect a token. Do not only measure hit ratio; measure invalidation age, authoritative version mismatches, and acceptance-probe failures.

### 36.1. Security counter for known revocation conflicts

A `cache_stale_write_blocked_total` counter signals that version fencing is working; **you must not infer from counter=0 that no race exists**. Test using deterministic barriers/a concurrency harness.

### 36.2. Lost events and tombstone retention

If an event is lost or a tombstone is purged before stale responses arrive, TTL must still bound staleness. Measure backlog, queue failures, propagation lag, and multi-region behavior.

### 36.3. No raw tokens needed to log invalidation

Use protected token/grant IDs or HMAC fingerprints in restricted security audits; never put bearer strings into a system-wide message/event bus or metric labels.

## 37. Alerts: prioritize security correctness over cache performance

| Alert | Recommended Level | Action |
|---|---|---|
| Synthetic expired token accepted. | **Security page**. | Disable affected cache path; check expiry guard. |
| Known-revoked token accepted after authoritative tombstone. | **Security page**. | Check stale writes/versions/caches. |
| Wrong issuer/audience accepted. | **Security page**. | Check trust partition and policy; invalidate affected entries. |
| Revoke delay exceeds security SLO. | **Security high**. | Diagnose AS replica/invalidation/TTL. |
| AS caller HTTP 401/403 spike. | **Config/security high**. | Check secret rotation/Client permissions. |
| AS 429/5xx/timeout spike. | **SRE availability high**. | Rate limits, breaker, fail-closed outcome. |
| Positive hit ratio drops sharply. | Performance warning. | Churn/cold start/evictions. |
| AS attempts per protected request rises. | Capacity warning. | Retry storm, misses, bypass changes. |
| API p99 rises despite high cache hits. | Performance warning. | Redis/network/GC/pool. |
| Cache memory/evictions rising continuously. | Capacity warning. | Entry weight/admission/TTL policy. |
| Negative token admission flood. | Abuse warning. | Rate limit/size bounds. |
| Probe coverage lost. | Observability high. | Do not treat zero violations as safe. |

### 37.1. Alert according to volume and traffic mix

Hit ratio fluctuates when there is no traffic or legitimate token churn; set a minimum sample count, compare by route tier/region, and annotate deployments. Do not page because of p99 over 3 samples.

### 37.2. Do not wait for multiple security breaches

One confirmed ground-truth expired/revoked/wrong-audience acceptance test can be enough to halt a rollout. Do not require the same bug to occur 100 times just to cross a metric threshold.

## 38. Three-layer dashboard layout

An effective dashboard can be divided into:

### Layer 1 — Current health

- API traffic RPS and authorized success rate.
- Effective positive hit ratio, negative hit ratio.
- AS attempts per protected request, AS dependency failures.
- Authn p95/p99 and API p95/p99.
- Security guardrails: expired acceptance, wrong audience acceptance, revoke probe SLO.

### Layer 2 — Root cause analysis

- L1/L2 lookup outcomes and latency.
- Cache memory, evictions, admission rate.
- Single-flight joins/wait, retry amplification.
- AS HTTP 200 active/inactive, AS 401 caller, 429/5xx/timeouts.
- Cache snapshot age/remaining TTL.
- Circuit breaker/bulkhead state.
- Route tier, trusted issuer alias, region breakdown.

### Layer 3 — Cost and security assurance

- AS saved calls/s and capacity model vs baseline.
- Cache infrastructure cost/resident memory.
- Revocation effective delay histogram by region.
- Failover/stale replica warnings.
- Probe run coverage, integrity mismatch results.
- Token/secret logging scans and key lifecycle indicators.

**Do not display a "Cache Healthy" badge when latency looks good but probes are down or the revoke SLO fails.** Security guardrails must sit on the same page as performance KPIs.

## 39. Reporting results with appropriate caveats

A technical report might state:

```text
Analysis window (illustrative):
  2026-12-05 09:00–10:00 UTC
  service/region: tasks-api / ap-southeast-1
  route tier: read_bounded
  eligible requests: 2.4 million
  positive usable hits: 73%
  negative hits: 2%
  AS attempts per protected request: 0.31
  authn p99 baseline/cache: 280 ms / 96 ms
  API p99 baseline/cache: 550 ms / 370 ms
  revoke SLO: 5 s
  observed synthetic worst delay: 3.8 s
  probe coverage: all 3 serving regions
  expired-token acceptance negative tests: 0 failures
  added L1 heap: 300 MB per pod
  added L2 Redis memory: 2 GB
  caveats: AS healthy, warm cache, matched canary,
           synthetic probe sampling interval 500 ms
```

**All figures here are hypothetical**, not actual user or production measurements.

### 39.1. Absolute and relative gains

Authn p99 dropped by `280−96=184ms`; relative `(280−96)/280 ≈ 65.7%`. API p99 dropped by `550−370=180ms`; relative `≈32.7%`. Percentiles **do not add linearly** across stages; these are two separate measurements, and one cannot be derived from the other.

### 39.2. Do not claim zero incidents without full observation

`0 probe failures` holds only for the synthetic probes actually executed at the stated coverage and resolution; it does not prove zero false acceptances across all tokens/regions/times.

### 39.3. Net benefit requires real costs

Counting saved calls does not mean the AS bill drops immediately; check autoscaling thresholds, instance reservations, DB load, Redis costs, and maintenance overhead.

## 40. Runbook when hit ratio drops suddenly

### Step 1 — Verify measurements are trustworthy

Check the exporter, sample count, counter resets, missing pods, labels, and rate window. A 0% dashboard due to no traffic is not a cache outage.

### Step 2 — Analyze the denominator

Check the eligible traffic ratio vs fresh-only bypasses. A routing change sending more admin requests can lower the global hit ratio even though the read cache is healthy.

### Step 3 — Compare positive and negative

Did positive hits drop due to token churn, or did negative admissions spike due to bots? Avoid lumping the two together; check legitimate traffic.

### Step 4 — Stratify L1/L2

Did L1 misses spike due to rolling restarts, L2 evictions rise due to memory, or is there a Redis latency/network issue? Read layer-specific metrics, not only effective hits.

### Step 5 — Check TTL/policy changes

Were `max-cache-ttl`, token `exp`, revoke staleness budget, issuer/audience/trust policies, or route risk tiers changed? Do not increase TTL past the SLO to "fix the metric".

### Step 6 — Check AS attempts and retries

If hits dropped but AS calls did not increase, the circuit breaker may be open or single-flight is suppressing calls; check logical verifications, attempts, and error outcomes.

### Step 7 — Check AS health

Distinguish an AS `active=false` spike, caller HTTP 401, 429, 5xx, and network timeouts. An AS credential rotation error is not token revocation.

### Step 8 — Check correctness

Check revoked/expired probes and trust isolation before re-tuning TTL. If security fails, disable the affected fallback/cache policy per incident response.

### Step 9 — Check capacity

Check L1 heap/GC, Redis memory/evictions, connection pools, serialization time, and hot keys. Cache hit ratio can be high while p99 is bad.

### Step 10 — Check traffic shifts

Login storms, refresh-token rotation, tenant/region changes, edge load redistribution, user behavior. The baseline must normalize the traffic mix.

### Step 11 — Attempt safe recovery

Roll back the deployment/config that broke correctness; keep remote AS verification or fail closed. Do not open `permitAll`, disable TLS, or raise TTL regardless of the revoke SLO.

### Step 12 — Conclusion and regression

Document the root cause, reproduction conditions, metric contract changes, new tests, and owner. When improving performance, re-verify revocation/expiry/audience guardrails.

## 41. Test matrix for measuring cache effectiveness: 80 scenarios

Tests must evaluate **accurate metrics and security behavior**, not merely confirm that an endpoint returns HTTP 200.

| # | Category | Scenario | Test Expectation |
|---|---|---|---|
| 1 | Accounting | Eligible request L1 positive hit. | Record one final `positive_hit`. |
| 2 | Accounting | L1 miss, L2 positive hit. | One final positive hit; separate layer counters. |
| 3 | Accounting | L1 miss, L2 miss, AS active. | One final miss; one AS attempt. |
| 4 | Accounting | AS `active=false` negative-cached. | Future negative hit denies, not counted as positive. |
| 5 | Accounting | Request missing Bearer. | Bypass/no-token, not an eligible miss. |
| 6 | Accounting | Malformed Bearer request. | Parser denies; do not look up token cache. |
| 7 | Accounting | Admin route fresh-only. | Bypass `fresh_required`; not counted as eligible. |
| 8 | Accounting | Single-flight waiter. | Coalesced accounting does not double-count miss. |
| 9 | Accounting | AS HTTP attempt retried 2 times. | Attempts=3, logical verification=1. |
| 10 | Accounting | Circuit breaker open. | No AS attempt, no fake cache success. |
| 11 | Math | Positive hit = 70/100 eligible. | Dashboard shows 70%, not 70/total API. |
| 12 | Math | Negative hit = 20/100 eligible. | Do not report 90% authenticated. |
| 13 | Math | L1 hit=60/100, L2 hit=30/40. | Effective hit=90/100, not 135%. |
| 14 | Math | Denominator equals 0. | N/A/no sample, not misleading 0%. |
| 15 | Math | Counter reset after pod restart. | `rate` handles reset, no negative RPS. |
| 16 | Math | One pod stops exporting metrics. | Coverage alert; do not compute cluster blindly. |
| 17 | Math | Region mix changes. | Stratified ratios, not attributed to cache. |
| 18 | Math | Fresh-only share increases by 20%. | Eligible hit metric is not distorted. |
| 19 | Math | Retry storm during AS 503. | Attempts/logical ratio rises and alerts. |
| 20 | Math | Shadow calls on 1% of hits. | Count `purpose=shadow` separately. |
| 21 | Performance | Warm L1 hit. | Low authn stage latency, no AS call. |
| 22 | Performance | Cold L1 + warm L2. | L2 latency and L1 promotion measured. |
| 23 | Performance | Cold L1/L2, AS healthy. | Miss latency/AS attempt measured. |
| 24 | Performance | High Redis p99 despite high hit ratio. | API p99 degradation detected. |
| 25 | Performance | AS p99 3s on 1% of requests. | Authn p99/overall deadline measured. |
| 26 | Performance | Slow single-flight owner. | Waiter latency tracked. |
| 27 | Performance | Pool acquisition timeout. | Correct error class and duration. |
| 28 | Performance | Histogram bucket missing 100ms. | SLO metric validation detects it. |
| 29 | Performance | Averaging pod p99 values. | Review/test rejects invalid aggregation. |
| 30 | Performance | Only 20 samples/5m. | Insufficient-sample warning. |
| 31 | Token | Active T with valid metadata. | Cache hit only when full validation passes. |
| 32 | Token | T expired, entry still present. | Deny; `MISS_EXPIRED`, zero false accepts. |
| 33 | Token | T at `now==exp` boundary. | Deny. |
| 34 | Token | Cache deadline equals now. | Deny. |
| 35 | Token | AS returns confirmed `active=false` after cached active. | Invalidate positive, deny. |
| 36 | Token | AS HTTP 500 gets negative-cached. | Negative-cache policy test fails. |
| 37 | Token | AS HTTP 401 due to wrong RS caller credentials. | Separate caller-auth error, not inactive. |
| 38 | Token | AS HTTP 429. | Throttled, bounded retry, not inactive. |
| 39 | Token | AS HTTP 200 missing Boolean `active`. | Malformed; do not positive-cache. |
| 40 | Token | AS HTTP 200 `"active":"true"`. | Reject schema, do not coerce. |
| 41 | Trust | Billing token at Tasks RS. | Exact audience rejects even if cache present. |
| 42 | Trust | AS-A token at RS trusting AS-B. | Reject cross-issuer. |
| 43 | Trust | Cache key missing issuer namespace. | Negative test detects trust mix-up. |
| 44 | Trust | Cache key uses only `sub`. | Reject cross-scope/expiry token reuse. |
| 45 | Trust | Tenant A token requests Tenant B object. | Business authorization denies. |
| 46 | Trust | Snapshot missing `exp` when contract requires it. | No indefinite positive fallback. |
| 47 | Trust | Refresh token presented as access token. | Reject token-type confusion. |
| 48 | Trust | DPoP-bound token missing current proof. | Deny; cache does not replace sender binding. |
| 49 | Trust | mTLS-bound token missing cert binding. | Deny. |
| 50 | Trust | Cache digest key leaks via metric labels. | Privacy/security test fails. |
| 51 | Revocation | AS commits revoke T. | Last RS probe denies within accepted SLO. |
| 52 | Revocation | L1 cache has not received invalidation yet. | TTL/version controls bound staleness. |
| 53 | Revocation | L2 invalidated, L1 still cached. | No unauthorized acceptance beyond SLO. |
| 54 | Revocation | Stale active write after tombstone. | CAS/version fencing rejects write. |
| 55 | Revocation | Revoke event is lost. | TTL still bounds worst-case staleness. |
| 56 | Revocation | AS replica returns stale active after revoke. | Ground-truth probes detect violation. |
| 57 | Revocation | Clock skew between RS nodes. | Expiry/revocation guardrails remain in effect. |
| 58 | Revocation | Old cache backup restored. | Does not resurrect expired/revoked tokens. |
| 59 | Revocation | Positive TTL > revoke budget. | Config validation/test fails. |
| 60 | Revocation | Emergency disable of cached fallback. | Fresh-only takes effect and is audited. |
| 61 | Capacity | Redis memory near maximum. | Eviction/bytes alerts. |
| 62 | Capacity | L1 GC pauses increase after cache rollout. | Cost/latency panel reflects it. |
| 63 | Capacity | Random invalid token flood. | Bounded negative cache/admission. |
| 64 | Capacity | 500 requests for same T miss cache. | Single-flight avoids stampede, bounded waiters. |
| 65 | Capacity | 500 requests for distinct tokens. | AS bulkhead/rate limit engages. |
| 66 | Capacity | L2 outage. | AS overload does not cause fail-open. |
| 67 | Capacity | AS circuit OPEN. | Breaker-saved calls not counted as cache hits. |
| 68 | Capacity | Token churn after login wave. | Hit ratio change has workload explanation. |
| 69 | Capacity | Rolling deploy cold L1. | Warmup window is annotated. |
| 70 | Capacity | Region B high RTT. | Region metrics and p99 surface the issue. |
| 71 | Observability | Labels contain raw token. | Reject instrumentation/deploy. |
| 72 | Observability | Labels contain `sub`/email. | Reject privacy/cardinality breach. |
| 73 | Observability | Untrusted tenant header used as label. | Reject unbounded tag values. |
| 74 | Observability | HTTP body `token=...` enters logs. | Redaction test fails. |
| 75 | Observability | AS response JSON containing PII is logged. | Redaction test fails. |
| 76 | Observability | Metrics pipeline outage. | Do not assume zero security failures. |
| 77 | Experiment | Control without cache still authenticates. | Same security policy; valid baseline. |
| 78 | Experiment | Treatment cache skips audience check. | Rollout blocked due to security divergence. |
| 79 | Experiment | Canary p99 good but revoke SLO fails. | Roll back, do not claim success. |
| 80 | E2E | Issue → cache → revoke/outage → deny. | Policy correctness + latency/cost reported. |

### 41.1. Do not check only an HTTP status

A test must verify:
- Is a principal created, and with the right authorities?
- Do controller/business side effects happen when denied?
- Are the AS HTTP call count and retry count accurate?
- Do cache hit/miss/bypass/coalesced metrics double-count?
- Is time-to-deny after revocation grounded in truth?
- Do logs/traces/metrics leak tokens or the RS Client secret?

### 41.2. Use a fake clock instead of long sleeps

Expiry tests should inject a `Clock`/monotonic time abstraction. Do not run `Thread.sleep(6000)` across hundreds of tests, which is both slow and flaky.

## 42. Boundary test example using Java Clock

A minimal test structure:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class SnapshotDeadlineTest {

    static boolean usable(Instant now,
                          Instant cacheNotAfter,
                          Instant tokenExpiresAt) {
        return now.isBefore(cacheNotAfter)
            && now.isBefore(tokenExpiresAt);
    }

    @Test
    void deadlineIsExclusive() {
        Instant verifiedAt =
            Instant.parse("2030-01-01T00:00:00Z");
        Instant deadline = verifiedAt.plusSeconds(3);
        Instant tokenExp = verifiedAt.plusSeconds(30);

        Clock before = Clock.fixed(
            deadline.minusNanos(1), ZoneOffset.UTC
        );
        Clock atDeadline = Clock.fixed(
            deadline, ZoneOffset.UTC
        );

        assertTrue(usable(
            before.instant(), deadline, tokenExp
        ));
        assertFalse(usable(
            atDeadline.instant(), deadline, tokenExp
        ));
    }

    @Test
    void expiredTokenCannotBeUsedEvenIfCacheStillLives() {
        Instant now = Instant.parse("2030-01-01T00:00:05Z");
        Instant cacheNotAfter = now.plusSeconds(10);
        Instant tokenExp = now.minusSeconds(1);

        assertFalse(usable(now, cacheNotAfter, tokenExp));
    }
}
```

This is only a **TTL/expiry boundary test**; it does not check issuer/aud/scope/revoke/sender proof yet. Production eligibility must additionally apply all security constraints and test races in the distributed cache.

### 42.1. Security policy assertions

For a synthetic T:

```text
when AS returns active=false:
  principal NOT created
  previous positive snapshot NOT accepted
  cache result = deny / invalidated

when AS times out and no verified snapshot:
  principal NOT created
  no fabricated negative active=false result

when AS times out and snapshot is within deadline:
  only allowed low-risk route may use it
  still check aud/scope/tenant/object
  cache deadline MUST NOT move forward
```

### 42.2. Integration tests must pass through the Bearer filter

Spring Security Test `opaqueToken()` mocks a principal in MockMvc, **it does not prove HTTP introspection/caching is invoked**. Use raw synthetic Bearer headers and a fake AS (WireMock/MockWebServer/equivalent) for HTTP/cache integration.

## 43. Case study A — 98% hit ratio, yet revoked tokens still work

### 43.1. Situation

Tasks RS stores positive introspection snapshots for 30s. Dashboard `cache.hit=98%`, and AS QPS drops sharply. However, an incident runbook measures that a revoked token continues to be accepted 22s after the AS commit.

### 43.2. Problem

Security policy requires a maximum revoke delay of 5s; the cache achieves performance but **violates correctness/security**.

### 43.3. Remediation

Bound TTL by the revocation budget, add authoritative invalidation/version fencing, and test lost events and replica lag. Run ground-truth revocation probes per region, not only on cluster averages.

### 43.4. Lesson

**A high hit ratio cannot compensate for an acceptance window for revoked tokens that exceeds the SLO.**

## 44. Case study B — Cache hit ratio rises because bots send junk tokens

### 44.1. Situation

The API repeatedly receives many invalid tokens. The negative cache hit ratio climbs from 10% to 90%. The dashboard uses combined positive+negative hit ratio and declares the cache a success.

### 44.2. Problem

The legitimate active-token hit ratio does not change, while the invalid-token spray increases Redis entries/evictions. Some legitimate clients suffer p99 impact.

### 44.3. Remediation

Separate positive and negative hits, measure admission cardinality/capacity and the AS confirmed inactive rate. Rate-limit abuse and bound negative caching. Report metrics over the defined eligible legitimate population and do not use raw token labels.

### 44.4. Lesson

**A cache quickly rejecting junk tokens does not mean user requests are being authenticated effectively.**

## 45. Case study C — L1 60% + L2 75% reported as 135%

### 45.1. Situation

An SRE adds `L1_hit_ratio=60%` and `L2_hit_ratio=75%` because both are "cache layers".

### 45.2. Problem

L2's denominator includes only the **40% of requests that missed L1**.

### 45.3. Correct calculation

Out of 100 requests, L1 hits 60; L1 misses 40; L2 hits 30 of the 40. Effective hit = `(60+30)/100=90%`. L2 conditional hit = 75%, never added directly.

### 45.4. Lesson

**Percentages with different denominators cannot be added.** Use a single final effective-hit counter recorded once per request to report on the full pipeline.

## 46. Case study D — 95% cache hit, yet API p99 is slower

### 46.1. Situation

The RS adds a distributed Redis L2 in a distant region. Cache hit ratio increases, yet L2 lookup p99 is 350ms. Direct AS introspection in the nearby region has only 120ms p99.

### 46.2. Problem

L2 adds RTT/serialization/pool wait to the request path; hit ratio does not describe response-time value.

### 46.3. Remediation

Measure L1/L2 latency separately, along with AS latency and authn/API end-to-end latency. Consider local Redis/near-cache or direct AS on miss per policy. Do not increase TTL to mask network latency.

### 46.4. Lesson

**A hit is not guaranteed to be cheaper than a miss**; actual latency and resource cost must be measured.

## 47. Case study E — AS outage cuts attempts by 99%, dashboard thinks it's an optimization

### 47.1. Situation

The AS suffers an outage and the circuit breaker opens. Outbound AS attempts drop 99%. At the same time, most API requests lack cached verified evidence and fail closed.

### 47.2. Problem

Grafana displays "99% AS cost saving" while the authorized success rate plunges. This is **suppression due to an outage/breaker**, not caching success.

### 47.3. Remediation

Separate `saved_by_cache`, `suppressed_by_breaker`, `authn_unavailable`, and `verified_fallback_uses`. Place the API success SLI and security guardrails right next to AS QPS on the dashboard.

### 47.4. Lesson

**Fewer calls to the AS is not a success if the Resource Server cannot verify tokens or serve users.**

## 48. Case study F — Stale-write resurrects a token after invalidation

### 48.1. Situation

The AS commits revoke T and the RS receives the event to delete the cache key. An introspection request that started before revocation returns an old `active=true` result and writes it back to the cache.

### 48.2. Problem

Deleting the Redis key is not enough when in-flight writes exist. Cache hit ratio does not detect unauthorized acceptance, because the entry looks like a normal positive hit.

### 48.3. Remediation

Use atomic version/tombstone/CAS fencing based on trusted AS state, TTL bounds, synthetic revoke race tests, and alerts on known-revoked acceptance. Measure the last RS denial after commit.

### 48.4. Lesson

**Verifying the correctness of cache writes is just as important as measuring the speed of cache reads.**

## 49. Case study G — Rolling deploy causes a false drop in cache effectiveness

### 49.1. Situation

50 new pods are deployed during peak hours; all L1 caches are cold while Redis L2 remains healthy. During the first 10 minutes, the L1 hit ratio drops sharply.

### 49.2. Problem

The dashboard takes 5 minutes of cold start and compares it to the previous day's steady state. There were no TTL/policy changes, yet it is concluded that the cache just regressed.

### 49.3. Remediation

Annotate deployments, separate warmup windows, examine L2 conditional hits and effective overall hits, AS QPS, and cache memory. Compare cohorts in the same warm/cold state.

### 49.4. Lesson

**Cache effectiveness depends on workload and instance lifecycle stage**, and cannot be read from a single snapshot number.

## 50. Safe cache measurement implementation checklist

1. Are `eligible request` and `protected request` defined separately?
2. Are positive/negative hits, misses, bypasses, and coalesced requests distinguished?
3. Does each eligible request emit exactly one final decision event?
4. Are layer lookups separated from effective usable hits?
5. Do positive hits genuinely pass exact audience/issuer/expiry/tenant policy?
6. Are `active=false` events prevented from being counted as authenticated hits?
7. Are timeouts/429/5xx/AS caller 401s prevented from being classified as inactive?
8. Are AS attempts and logical verifications measured separately?
9. Are retry attempts counted accurately in AS QPS?
10. Is circuit-open suppression excluded from `saved_by_cache`?
11. Do hit ratios have clear denominators and time windows?
12. Does the dashboard show sample counts/N/A when traffic is low?
13. Do p95/p99 use histograms with sufficient bucket resolution?
14. Are percentiles never averaged across pods/regions?
15. Are both total authn and API end-to-end latencies measured?
16. Are L1/L2 lookup latency, pool wait, and serialization duration tracked?
17. Are cache snapshot age and fixed-deadline remaining metrics tracked?
18. Are there false-acceptance ground-truth synthetic tests?
19. Is the authoritative AS revoke commit timestamp captured?
20. Is the revocation SLO measured up to the last RS to deny?
21. Is TTL checked not to exceed `exp` and the accepted revocation budget?
22. Are stale-write/invalidation races tested with versions/tombstones?
23. Are there L1/L2 shared cache invalidation tests?
24. Do cache keys have HMAC/trusted issuer/recipient isolation?
25. Are DPoP/mTLS sender proofs still checked on every request?
26. Does object/tenant authorization run on cache hits?
27. Are there negative-cache capacity/admission limits against floods?
28. Do logs and metrics avoid raw tokens/secrets/PII/fingerprints?
29. Are Micrometer tags bounded enums/trusted values?
30. Are Redis/heap/GC/evictions/cost measured?
31. Is there a baseline with the same security policy, not `permitAll`?
32. Is there a canary/controlled rollout and matched workload?
33. Are there cold/warm, hot/one-shot, and invalid-spray load tests?
34. Are there game days for AS outage, Redis outage, and revoke storms?
35. Are multiple TTL points evaluated on a security-constrained ROI frontier?
36. Is there a per-region/issuer/route-tier breakdown?
37. Is there an alert if synthetic probes stop running?
38. Is there a rollback policy if expired/revoked/wrong-audience tokens are accepted?
39. Is there a runbook distinguishing AS HTTP 401 caller errors from invalid tokens?
40. Is there an owner accountable for the metric contract and risk acceptance?

## 51. Self-check questions and answers

**1. Why is a 95% hit ratio not enough to claim an introspection cache is good?**  
Because you need to know whether the hits are usable/trusted, how much API p99 and AS attempts dropped, and whether revocation/expiry/trust SLOs are still met.

**2. How do positive hit ratio and total hit ratio differ?**  
Positive hits are cached verified active entries used for authentication; total hits may add negative cache hits used to deny. The two groups do not share the same meaning regarding user success.

**3. Is a cache bypass due to a fresh-required admin route counted as a miss?**  
No. The route is disallowed from caching by policy; record a separate bypass and still count the AS outbound attempts of fresh verification.

**4. If L1 hits 60/100 and L2 hits 30/40 L1 misses, what is the effective hit?**  
90/100 = 90%; L2 conditional hit is 75%, never add 60%+75%.

**5. Why are a request with a cache hit and a request with L2 lookup found not necessarily equivalent?**  
The L2 entry could be expired, have the wrong audience/issuer, or be revoked, making it unusable. Only count an effective hit after policy validation.

**6. Does AS HTTP 200 containing `{"active":false}` count as a cache authentication success?**  
No. This is confirmed inactive, and the RS must deny; negative caching can reduce remote calls but never grants a principal.

**7. What is an AS HTTP 401 to the introspection caller?**  
The RS Client ID/secret/permissions may be wrong, meaning there is no result about token state yet. Classify as a caller-auth error, not negative `active=false`.

**8. Why must AS HTTP 429/5xx/timeouts not be negative-cached as `active=false`?**  
Because they are dependency errors with no evidence that the token is inactive. Miscaching them creates false denials and masks incidents.

**9. Can HTTP attempts per protected request exceed 1?**  
Yes, when there are multiple retries for one logical verification or calls from another population are mis-instrumented. Separate retries, probes, and shadow traffic.

**10. Does an open circuit breaker cutting AS calls by 90% prove the cache avoided 90% of requests?**  
No. Requests may be failing closed and going unserved. Measure verified fallback uses, authn unavailable, and actual authorized successes.

**11. Why use p99 instead of only averages?**  
AS/cache stalls, connection pool exhaustion, and tail retries affect a small fraction of requests but have a major impact on API SLOs.

**12. Can you take per-pod p99 and average them to get cluster p99?**  
No. You must aggregate histograms or use the cluster-wide request distribution with a compatible bucket strategy.

**13. When a histogram lacks a 100ms bucket, can you accurately measure a 100ms SLO by counting buckets?**  
No. You need the exact bucket or a different method; histogram quantile is an estimate constrained by bucket resolution.

**14. If token `exp` has passed while cache TTL remains, can it still be used?**  
No. Token expiration is always the upper bound, and `now==exp` is also expired.

**15. From what point to what point is the revocation SLO measured?**  
From the authoritative AS revoke commit until the time every covered RS in scope stops accepting the token, verified with probe/ground-truth evidence.

**16. Does the AS returning HTTP 200 for `/revoke` prove all RSs have blocked the token?**  
No. RS caches/AS replicas/events have propagation lag; measure protected requests reaching each RS/region.

**17. Is a cache with a 30s TTL acceptable if the revocation SLO is 5s?**  
It cannot be guaranteed by TTL alone. If relying on strongly consistent invalidation, it must be proven end-to-end; otherwise, a TTL exceeding the budget is a risk.

**18. Why is deleting the Redis key alone insufficient on revocation?**  
An in-flight introspection returning an old active state can write the entry back after deletion; version/tombstone/CAS or equivalent consistency is required.

**19. Is measuring false acceptances from cache hit logs sufficient?**  
No. The cache does not know on its own that the AS revoked the token. Authoritative events, synthetic probes, and/or controlled shadow checks are needed.

**20. Can shadow introspection guarantee 0% absolute errors?**  
No. Sampling can miss rare cases and increases AS load. Coverage and uncertainty must be reported.

**21. Why does negative-caching random tokens pose a DoS risk?**  
An attacker creates many unique keys, causing memory/Redis entries to grow despite few hits. Bounded size, admission policy, and rate limits are needed.

**22. Should raw tokens or HMAC fingerprints be placed in Prometheus labels?**  
No. A token is a credential, a fingerprint can correlate identity, and both cause high cardinality. Use low-cardinality issuer aliases/route tiers.

**23. Is it contradictory if API p99 drops 20% while authn p99 drops 60%?**  
No. End-to-end latency includes business DB/network work, and quantiles do not combine linearly.

**24. Why must cache warmup be marked when comparing before/after?**  
A cold cache after a pod restart/deploy has a high miss ratio; comparing it directly to a warm cache is unfair.

**25. What is the most important condition to declare a cache effective?**  
**Latency/AS cost benefits are measured on the right traffic population, and all security correctness guardrails (expiry, revocation, issuer/audience/scope/object rights, sender proof) remain satisfied.**

## 52. Hands-on exercises you can apply right away

### 52.1. Exercise A — Build a metric contract

Create a table with all outcomes: `positive_hit`, `negative_hit`, `miss`, `coalesced`, `bypass`. Define the denominator for each ratio. Write a test proving an eligible request records only one final decision metric.

### 52.2. Exercise B — Manual L1/L2 calculation

Given 10,000 requests, L1 hits 6,000; of the 4,000 misses, L2 hits 3,000; of the 1,000 L2 misses, 200 are coalesced. Compute effective hit ratio, L2 conditional hit, and expected AS logical verifications. Compare results with dashboards.

*Hint:* Effective hit = (6,000 + 3,000)/10,000 = 90%; L2 conditional = 3,000/4,000 = 75%; if the 200 waiters do not issue separate HTTP calls, roughly 800 remote logical verifications remain before fresh-only bypasses/retries.

### 52.3. Exercise C — Micrometer + PromQL

Instrument the cache-decision counter and AS HTTP attempts, check actual naming from `/actuator/prometheus`, write a 5m positive hit query, p99 authn latency, and attempts/protected request. Add a sample count/N/A guard.

### 52.4. Exercise D — TTL frontier

Using the same workload, test TTLs of 0/1/2/3/5s with synthetic tokens. Measure hit ratio, AS calls, authn p99, snapshot age p99, and worst revoke-probe delay. Pick the optimal TTL **within SLO bounds**, not the highest hit ratio.

### 52.5. Exercise E — Multi-node revocation probe

Have the AS commit revoke T at an authoritative timestamp; poll a protected endpoint across 3 RS nodes using the fixed synthetic T. Record the last node to deny, the sampling interval, and each region's delay. Do not print tokens on dashboards.

### 52.6. Exercise F — Stale-write race

Using concurrency barriers:
1. Remote introspection for active T from an old replica starts.
2. AS revokes T and emits a higher tombstone version.
3. Release the old response to return.
4. Assert cache atomic write fencing rejects the stale snapshot.
5. Assert the protected API denies T.

### 52.7. Exercise G — Negative cache flood

Send tens of thousands of synthetic random inactive tokens to a mock AS. Measure cache admissions, size, eviction rate, CPU/heap, and AS request count. Verify max size/rate limits and zero raw token leakage.

### 52.8. Exercise H — AS outage and circuit breaker

Mock the AS returning 429/503/timeout in turn; the RS must classify dependency failures and not negative-cache them as inactive. For still-valid verified snapshots, only approved routes may use bounded fallback; cache misses/expired entries/fresh-only routes must fail closed.

### 52.9. Exercise I — A/B and warmup

Run a no-cache control and cached treatment on the same token/route distribution with sticky cohorts. Mark cold-start, warm-up, and steady-state, then compare p99/AS calls/revoke SLO. Identify cross-influence risks from sharing AS/Redis resources.

### 52.10. Exercise J — Privacy regression

Create tests scanning logs/tracing/metric labels upon invalid tokens, AS 401/429/5xx, and Redis failures. They must not contain raw `Authorization` headers, `token=` bodies, Client secrets, emails, subjects, or token fingerprints.

## 53. References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`/metadata, introspection caller authentication, and privacy implications.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer access token transport and `invalid_token`/`insufficient_scope` semantics.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): AS/Client/RS, token expiration/refresh, and scopes.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation behavior and propagation considerations.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): token leakage, refresh token rotation, audience/sender constraints.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience scoping.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT local verification and comparison with opaque introspection.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS token binding.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender constraints/replay proof; cached token status does not exempt proof.
- [Spring Security Reference — Servlet OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): Resource Server introspection, principal/authorities, customization.
- [Spring Security Reference — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `SecurityFilterChain` and authentication filter context.
- [Spring Boot Reference — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer instrumentation.
- [Micrometer Documentation](https://docs.micrometer.io/micrometer/reference/): counters, timers, gauges, distributions, and meter filters.
- [Prometheus Documentation — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): histogram quantiles, bucket aggregation, and SLO calculation.
- [Prometheus Documentation — Querying Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`.
- [Prometheus Documentation — Instrumentation](https://prometheus.io/docs/practices/instrumentation/): metric types, cardinality, and label discipline.
- [Resilience4j Documentation](https://resilience4j.readme.io/docs): retry/circuit breaker/bulkhead, distinguishing load suppression from cache hits.
- [OWASP Cheat Sheet — Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): security logging, token/PII redaction, and safe audit.
- [OWASP Cheat Sheet — Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): object/tenant authorization not replaced by an authenticated cache.

These references help verify framework/API specifics for exact versions; the metric names, TTLs, and SLOs in this lesson are **design examples**, not automatic Spring Security behavior or mandatory RFC requirements.

## 54. Conclusion: evaluate a cache by multiple constraints, not a single metric

When measuring **opaque token introspection caching** effectiveness, agree on the following:

1. **Define hit/miss/bypass accurately:** positive usable hits, negative hits, coalesced requests, L1/L2 conditional hits, and real outbound AS attempts with clear denominators.
2. **Measure real performance:** cache lookup, AS latency, authentication p50/p95/p99, API end-to-end p99, CPU/memory/Redis, and connection pools.
3. **Measure AS effectiveness:** attempts/protected request, retry amplification, and avoided calls normalized against baseline, rather than substituting cache hit ratio for actual load.
4. **Ensure security:** `active=false` must deny; never permit expired/revoked/wrong-issuer/wrong-audience/wrong-type tokens; fixed TTL must not exceed token `exp`/revocation budget; sender proof and object authorization are still required.
5. **Maintain ground truth:** synthetic revoke/expiry tests, bounded shadow sampling, per-region probes, and stale-write/failover tests; do not infer safety merely from the absence of warnings.
6. **Run fair experiments:** baseline with the same security policy, load tests with realistic token distributions, canary/A-B matched cohorts, checking warmup, outages, and data staleness.
7. **Secure observability:** low-cardinality Micrometer/PromQL metrics; never log bearer tokens, RS secrets, PII, or HMAC fingerprints in labels.
8. **Prioritize guardrails:** a real security violation can justify immediate rollback, regardless of how attractive the hit ratio or AS cost looks.

**A good introspection cache is not the one with the highest hit count. It is the cache that helps the Resource Server serve users faster, measurably reduces HTTP calls to the Authorization Server, and still upholds the authentication, authorization, expiration, and revocation boundaries of opaque access tokens.**
