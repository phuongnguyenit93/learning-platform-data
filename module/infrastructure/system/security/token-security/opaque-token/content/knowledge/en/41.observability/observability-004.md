# Latency Metrics

## 1. Why measure latency for opaque tokens?

A payment management API uses an **OAuth 2.0 opaque access token**. The Resource Server (RS) does not read and verify claims directly via signature as with a suitable JWT access token; instead, the RS typically calls the **Authorization Server (AS)** via **token introspection** per RFC 7662 to receive the `active` status along with metadata used for audience, scope, expiration, and policy checks. Therefore, **network latency**, queues, pools, timeouts, retries, and caching of the introspection flow can lie directly on the HTTP response path.

```http
GET /api/payments/42 HTTP/1.1
Host: payments.example.com
Authorization: Bearer opq_SYNTHETIC_TOKEN
```

Suppose the RS processes a request as follows:

| Component on the request path | Illustrative time |
|---|---:|
| Extract/validate Bearer header | 0.3 ms |
| L1 cache lookup, miss | 0.2 ms |
| L2 Redis lookup, miss | 1.5 ms |
| HTTP pool wait | 8 ms |
| Introspection HTTP to AS (wire + processing) | 35 ms |
| Parse/validate AS metadata | 0.7 ms |
| Tenant/scope/object authorization | 2 ms |
| Business handler + DB | 21 ms |
| Serialization/send response | 3 ms |
| **Total across accounted parts** | **71.7 ms** |

If the system only records `http.server.requests` total latency, we see the request takes about 72 ms but do not yet know where the authentication cost lies. If it only records the AS HTTP client latency of 35 ms, we miss the 8 ms waiting for the pool and the other authn parts. If we only observe **cache hit** requests, the dashboard can give the impression that the system is very fast even while **cache miss** requests are exceeding their deadlines en masse.

**Objective:** Define **latency metrics** with clear denominators, timestamps, and boundaries; interpret p50/p95/p99 correctly; relate them to timeouts, retries, caching, revocation, and business SLOs; and avoid leaking tokens or user/tenant metadata when measuring.

This lesson belongs to the **Observability** chapter, topic **Latency Metrics**, module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. The module scope covers opaque access tokens in OAuth 2.0, differences from JWT, RS introspection, scope/audience/expiration management, revocation, caching, and fail-closed resilience.

> **Invariant:** Latency metrics are an observation tool, **not proof that a token has authorization**. An AS timeout does not permit returning `active=true` on its own; a fast cache must not bypass `exp` or the revocation SLO; and a pretty p99 must not be traded for dropping failed requests from the measurement.

## 2. Learning objectives

After this lesson, the reader will be able to:

1. Identify the start/end points of authentication, introspection, and end-to-end API latency.
2. Distinguish **logical verification operation**, **individual HTTP attempts**, and **protected API requests**.
3. Define timers, histograms, counters, and gauges that are consistent in units and cardinality.
4. Separate L1 hit, L2 hit, miss, negative hit, coalesced waiter, bypass, and AS outage latencies.
5. Explain p50, p95, p99, tail latency, long tail, and why p99 values cannot be summed to obtain total p99.
6. Use Prometheus histograms and `histogram_quantile` correctly, knowing bucket limitations and uncertainty.
7. Compute average, rate, error ratio, and slow-request budget using appropriate counters/sums.
8. Define SLIs/SLOs that properly measure **failed/time-out requests** as well, not only successful AS calls.
9. Build Spring Boot 3.x Micrometer instrumentation for cache, introspection, and authorization.
10. Use trace spans to find queue time, TLS, DNS, retries, and remote AS processing.
11. Design data protection: do not record raw tokens, subjects, tenant IDs, queries, or credentials in tags.
12. Explain the latency–freshness–revocation trade-off of positive introspection caching.
13. Test metrics using fake Clock/test registry/fake AS, along with concurrency and chaos tests.
14. Design dashboards, alerts, and runbooks when authentication p99 increases.
15. Distinguish HTTP 401 invalid token, HTTP 403 insufficient scope, and AS network unavailable when analyzing latency.

**Technical scope:** Java 17+, Spring Boot 3.x, Spring Security 6.x, Micrometer, Prometheus, and OpenTelemetry depending on the deployment. Metric names/tags and configurations in this lesson are **application proposals**, not guarantees available out of the box in every Spring Boot version. Formulas use **seconds** for Prometheus and **milliseconds** for illustrative examples when explicitly stated.

## 3. Three processing paths that alter latency

```mermaid
flowchart TD
    A[HTTP request arrives at RS] --> B[BearerTokenAuthenticationFilter]
    B --> C{Verified L1 snapshot eligible?}
    C -->|Yes| L1[Use L1 snapshot, validate context/expiry/revoke]
    C -->|No| D{Verified L2 snapshot eligible?}
    D -->|Yes| L2[Use L2 snapshot, validate fixed deadline]
    D -->|No| E{Same token verification in-flight?}
    E -->|Yes| W[Wait for coalesced verification]
    E -->|No| Q[Queue/pool + AS introspection]
    Q --> R{AS result}
    R -->|active true| V[Validate metadata, maybe cache]
    R -->|active false| N[Reject token / bounded negative cache]
    R -->|timeout or failure| F[Fail closed or policy eligible cached snapshot]
    W --> V
    W --> N
    L1 --> P[Scope, audience, tenant and object authorization]
    L2 --> P
    V --> P
    P --> S[Business handler and response]
```

The branches have **different latency distributions**. A single `p99` aggregating all requests can hide bad cache-miss conditions if misses account for only 0.5% of traffic. Conversely, during a cache cold start, aggregate latency rises even though the AS is processing normally.

### 3.1. A cache hit does not skip validation

Reading a verified snapshot does not mean it can be used immediately: you must check issuer/audience, token kind, `exp`, absolute cache deadline, known revocation/tombstone, per-request sender proof if required, scope, and downstream tenant/object policy.

### 3.2. A cache miss does not always mean one AS HTTP call

A miss may undergo **single-flight coalescing** (waiting on another request's call), encounter retries after timeout, or be blocked by a circuit breaker; therefore `cache_miss` differs from `AS_attempt`.

### 3.3. AS returns 200 but the token is inactive

According to RFC 7662, `HTTP 200 {"active":false}` is a successful introspection response at the HTTP layer but a **negative token-state result**. Do not lump it into the `as_http_5xx` metric; nor treat AS HTTP 401 caller auth as an inactive token.

## 4. Layering time: request, authn, verification, HTTP attempt

| Measurement layer | Start | End | Includes |
|---|---|---|---|
| **Protected request E2E** | RS receives request (server filter/instrumentation mark) | RS completes response per defined boundary | Authentication + authorization + business + serialization; does not necessarily include external client-network time. |
| **Authentication latency** | Start extracting/verifying bearer token | Token is accepted or concluded unacceptable | Resolver, cache, coalescing, introspection, claim/context validation. |
| **Logical token verification latency** | Start of one time RS needs to verify token | Has verified active/inactive or fail-closed outcome | Cache/miss path, queue, all retries/attempts of the operation. |
| **Single AS HTTP attempt latency** | Before one HTTP client call | Receive response or error/timeout of the attempt | Depending on measurement boundary, with or without pool acquisition and body parse. |
| **HTTP pool acquire latency** | Waiting for connection slot | Connection granted or timeout | Client-side queue/connection pressure. |
| **AS wire/remote latency** | Start network request | Receive full HTTP response | DNS/connect/TLS and AS processing depending on connection reuse/instrumentation. |
| **Authorization policy latency** | Authenticated principal available | End of scope/tenant/object policy | IAM/database/ACL queries (if any). |
| **Cache lookup latency** | Before cache `get` | Cache `get` success/miss/error | Local L1 or network Redis L2. |
| **Coalesced wait latency** | Request starts waiting on shared future | Shared verification resolved/timeout | Waiter does not create a new HTTP attempt itself. |

**Define the exact measurement boundary in operational documentation.** If HTTP instrumentation only measures `execute` after the pool has granted a connection, it will not include the 8 ms waiting for the pool. Do not label a metric that only measures the AS network as `end_to_end`.

## 5. How many times is a single request counted?

Example of 1,000 protected requests:

```text
700  L1 positive hits
100  L2 positive hits
 50  negative hits (already known inactive)
100  miss leaders (start new remote verification)
 40  coalesced waiters (join leaders)
 10  fail-closed bypass / unavailable outcomes
----
1000 API requests
```

Suppose the 100 remote verification leaders make 120 HTTP attempts due to retries. Then:

| Counter | Value | Meaning |
|---|---:|---|
| `protected_requests_total` | 1,000 | Total incoming API requests. |
| `authn_verifications_total` | 1,000 | One outcome per request if instrumentation is placed per request. |
| `remote_logical_verifications_total` | 100 | Remote logical leaders. |
| `remote_http_attempts_total` | 120 | Outbound attempts, including 20 retries. |
| `coalesced_waiters_total` | 40 | Requests waiting on a leader, not calling AS themselves. |
| `cache_l1_hit_total` | 700 | Requests using an L1 snapshot. |
| `cache_l2_hit_total` | 100 | Requests using an L2 snapshot. |

**Do not add `120 attempts` to the `1,000 requests` count.** They belong to different populations. Every histogram and denominator in SLIs/SLOs must explicitly state the measurement layer.

### 5.1. Outcome boundaries

An `authn_verification` can end as `active`, `inactive`, `resource_rejected`, `unavailable`, or `protocol_error`. Do not merge `401 invalid_token` with `AS timeout` if you want to know the latency of users whose tokens were actually verified as not active.

### 5.2. One Client retry can generate multiple protected requests

If a Client receives 503 and retries twice, the server sees three requests. One *user action* can take more than 3× longer; measuring user-action latency requires a separate Client/distributed tracing metric, not inferring from per-request p99.

## 6. Latency metrics are not synonymous with throughput

- **Latency:** time to execute an operation/request, e.g., p99 authentication = 120 ms.
- **Throughput:** number of requests/operations per second, e.g., 4,000 RPS.
- **Concurrency:** number of operations currently executing/waiting, e.g., 600 in-flight.
- **Error rate:** proportion of timeouts/unavailable/denied across cause groups.
- **Saturation:** connection pool used/waiters, AS request queue, executor exhaustion.

A system with an average of 15 ms at 100 RPS but p99 of 800 ms at 5,000 RPS may be experiencing saturation; monitoring latency alone without checking queue/concurrency makes it hard to find the root cause.

### 6.1. Little's Law as an estimation tool

In steady state and when the assumptions apply:

\[
L = \lambda W
\]

`L` is the average number of operations in the system, `λ` is the average throughput, and `W` is the average latency. With 200 logical AS verifications/s and an average latency of 0.1 s, there are roughly 20 concurrent logical operations. **This is a relationship between mean values; do not plug p99 directly in place of `W`.**

## 7. Measuring p50, p95, p99, and the long tail

Given N latency observations of a specific population within a window:

- **p50:** roughly 50% of samples do not exceed this quantile value.
- **p95:** roughly 95% of samples do not exceed it; 5% may be slower.
- **p99:** roughly 99% of samples do not exceed it; 1% are slower.
- **Max:** the largest observed value, often noisy and unstable.
- **Mean:** total latency / number of events, useful for capacity but can hide the tail.

For example, out of 10,000 authentication attempts, p99 = 180 ms means about 100 observations were slower than this threshold by percentile definition/estimation, **not that 99% of users have an SLA under 180 ms across all time**.

### 7.1. Why does p99 matter for opaque introspection?

The AS network, connection pool, retries, and cache misses often create a long tail. Rare requests taking 1–2 seconds can dominate user experience, queue pressure, and Client timeouts.

### 7.2. Do not sum p99 values to get E2E p99

`p99(authn) + p99(business)` **does not equal** `p99(total request)`. Percentiles do not add linearly because the two variables may be correlated and the sample rankings differ. Measure the total directly at the appropriate boundary.

### 7.3. Do not average p99 across pods

`average(p99_podA, p99_podB)` is not the global p99, especially when pods have different request volumes. You must **merge histogram buckets** or raw observations according to proper aggregation semantics.

### 7.4. p99 from few samples can be heavily noisy

If there are only 40 cache misses in 5 minutes, p99 is unreliable for interpreting the tail. Always accompany it with `count` and window; for low sample counts, use a longer window, threshold counts, or trace analysis.

## 8. Tracing and metrics are two complementary sides

Metrics answer: "How much has authn p99 increased? What is the timeout/remote attempt rate?" Traces answer: "Was Request 73 slow due to queue, DNS, AS, Redis, or DB?"

```mermaid
sequenceDiagram
    autonumber
    participant RS as Resource Server
    participant L1 as L1 Cache
    participant L2 as Redis L2
    participant Pool as HTTP Pool
    participant AS as Authorization Server
    participant Policy as Tenant/Scope Policy

    Note over RS: Start authn span and timer
    RS->>L1: cache.get(HMAC(token))
    L1-->>RS: miss
    RS->>L2: lookup verified snapshot
    L2-->>RS: miss
    RS->>Pool: acquire connection
    Note over Pool: 8 ms queue
    Pool->>AS: POST /introspect over HTTPS
    Note over AS: 35 ms remote attempt
    AS-->>RS: active=true + trusted metadata
    RS->>Policy: validate exp/aud/scope/tenant
    Policy-->>RS: allow
    Note over RS: Stop authn timer after validation
```

### 8.1. Do not put raw tokens into spans

`Authorization: Bearer T`, AS form `token=T`, raw token hash, `sub`, email, arbitrary tenant ID, and Client secret can be sensitive data. Do not place them into span attributes, URL queries, or trace baggage.

### 8.2. Trace sampling can drop slow outliers

1% head-based sampling may fail to capture the p99 request. Consider tail-based sampling by latency/error **with data protection and an overhead budget**, yet full metrics histograms remain the primary SLI source.

### 8.3. Safe correlation

Use a random request/trace ID with retention/access controls. If token linkage is needed in restricted forensics, use a keyed HMAC fingerprint only inside approved audit systems, never in metric labels and never in public errors.

## 9. Distinguishing opaque and JWT when measuring latency

| Characteristic | Opaque access token, RS introspects | Signed JWT access token, RS locally validates |
|---|---|---|
| Token validation path | May require AS HTTP/introspection cache. | Local crypto signature/key/claims validation (may fetch/cache JWK). |
| Network dependency on each miss | Usually present. | Usually not needed per request if keys are available. |
| Revocation freshness | Can be fast online if policy and AS availability suit; cache introduces staleness. | Offline validation typically relies on expiry or a supplemental revoke check. |
| Latency components | L1/L2, queue, AS HTTP, JSON metadata, authz. | Parsing, crypto, key lookup, claims, and authz. |
| DoS bottleneck | AS capacity and pool/connection concurrency. | CPU/key lookup, crypto/claims path. |

**Do not compare "JWT p99 = 1 ms" with "Opaque p99 = 40 ms" if measured at different boundaries or choosing only successful fast paths.** A meaningful comparison requires the same route, action, load, issuer, audience, policy, and request population.

## 10. Units, naming, and principles for reliable measurement

Prometheus histograms for duration usually use **seconds**; application logs may use **milliseconds**. Avoid naming a label `latency_ms` while recording seconds, or vice versa.

Proposed metric convention:

```text
oauth_opaque_authn_duration_seconds
oauth_opaque_verification_duration_seconds
oauth_opaque_as_http_attempt_duration_seconds
oauth_opaque_cache_lookup_duration_seconds
oauth_opaque_coalesced_wait_duration_seconds
oauth_opaque_authorization_duration_seconds
oauth_opaque_as_pool_wait_duration_seconds
```

These are the exported Prometheus names; **Micrometer meter names may use dot notation** such as `oauth.opaque.authn.duration`, and the Prometheus registry converts dots to underscores and may append the `_seconds` suffix depending on meter type/version. **Verify the actual names via `/actuator/prometheus` on the deployed version**.

### 10.1. Name according to the measured boundary

`oauth_opaque_as_http_attempt_duration_seconds` measures each HTTP attempt; do not label it as end-to-end authentication. `oauth_opaque_authn_duration_seconds` starts from Bearer processing and ends after verified principal/denial per contract.

### 10.2. Monotonic timestamps

Elapsed duration requires a monotonic timer (Micrometer `Timer` uses the appropriate registry clock). Wall-clock timestamps are used for epoch `exp`/audit; do not subtract `System.currentTimeMillis()` across NTP changes or clock jumps to calculate latency when a monotonic option exists.

## 11. Building a latency metric taxonomy by operation, not by token string

A foundational schema:

| Suggested meter (Micrometer) | Type | Sample population | Low-cardinality labels |
|---|---|---|---|
| `oauth.opaque.authn.duration` | Timer/histogram | All protected requests entering the authn boundary | `result`, `route_tier`, `issuer_alias` (trusted). |
| `oauth.opaque.verify.duration` | Timer/histogram | Logical verification per request | `path`=l1/l2/remote/coalesced/bypass, `result`. |
| `oauth.opaque.as.attempt.duration` | Timer/histogram | Each HTTP introspection attempt | `as_alias`, `outcome`=http2xx/http4xx/http5xx/timeout/tls. |
| `oauth.opaque.as.pool.wait.duration` | Timer | Each connection acquisition | `as_alias`, `result`. |
| `oauth.opaque.cache.lookup.duration` | Timer | Each L1/L2 lookup | `layer`=l1/l2, `result`=hit/miss/error. |
| `oauth.opaque.singleflight.wait.duration` | Timer | Coalesced waiters | `result`=resolved/timeout/cancelled. |
| `oauth.opaque.authz.duration` | Timer | Post-authn policy evaluations | `policy_class`, `result`. |
| `oauth.opaque.as.http.attempts` | Counter | One outbound HTTP attempt | `as_alias`, `status_class`/`failure_class`. |
| `oauth.opaque.authn.results` | Counter | One authn outcome per protected request | `result`. |
| `oauth.opaque.inflight` | LongTaskTimer or gauge | Currently verifying/waiting | `stage`, `as_alias`. |

These names/tags are **instrumentation contract examples**, not default Spring Security metrics.

### 11.1. Do not attach "tenant_id" as a label indiscriminately

If there are 100,000 tenants and 50 scopes, `tenant_id × scope × route × pod` creates millions of series. Use `route_tier`, allowlisted `as_alias`, bounded `policy_class`, and `result`; when investigating a specific tenant is truly needed, use controlled restricted audits/traces.

### 11.2. Do not attach raw error messages or original URIs

`error=IOException: Connect timed out to 10.1.2.3` has high cardinality and leaks topology. `uri=/api/documents/9f...` exposes resource IDs. Use a fixed `failure_class=timeout|tls|connection|protocol|caller_auth|none` and a templated route.

### 11.3. Metric schemas must be stable

Do not change `result=error` from "AS timeout" to "token inactive" across a deploy while keeping the same metric name; the SLO will lose its meaning. Review semantic changes via versioning/contract review.

## 12. Token outcomes and AS HTTP outcomes must be classified separately

| Event | AS HTTP | Token outcome | SLI availability/authn interpretation |
|---|---|---|---|
| Token active | 200 | `active` | Authn may succeed after context checks. |
| Token inactive | 200 | `inactive` | AS token verification succeeded, credential rejected. |
| RS introspection Client secret error | 401 | `unavailable/caller_auth_error` | Dependency/config failure, do not treat token as revoked. |
| AS rate-limited | 429 | `unavailable/rate_limited` | Dependency availability failure. |
| AS internal error | 5xx | `unavailable/server_error` | Dependency availability failure. |
| TCP/TLS/timeout | No HTTP response | `unavailable/transport_error` | Dependency/trust failure. |
| AS returns `"active":"true"` | 200 | `protocol_error` | Do not create principal, fail closed. |
| Active but wrong audience | 200 | `resource_rejected` | Security validation reject, do not measure as AS outage. |
| Active but insufficient scope | 200 | `active`, then `authz_denied` | Token state valid, authorization result deny. |

### 12.1. Invalid tokens can be very fast

The AS may return `active=false` faster than for a valid token, so measuring only successful tokens biases the mean/p99. For API SLIs, track **both request outcome and latency**, though separate SLOs can be kept for authenticated valid traffic vs abuse token spray.

### 12.2. A timeout does not automatically produce a "3 ms" observation

If an AS call times out after 500 ms, the Timer must record ~500 ms up to the timeout point on the attempt metric (if the boundary fits), and logical verification must include queue/retry time. If instrumentation only records inside `onSuccess`, the p99 dashboard will **drop artificially** when the system is failing heavily.

### 12.3. Do not call HTTP 200 "validation successful"

AS HTTP status 200 with `active=false` is a request transport success but an invalid bearer result. These two dimensions need separate metrics.

## 13. Histograms vs summaries vs percentiles

Micrometer/Prometheus offers several ways to measure distributions:

| Approach | Advantages | Limitations |
|---|---|---|
| **Timer count + totalTime** | Computes mean/throughput, fewer series than histograms. | Cannot derive p95/p99 from count+sum alone. |
| **Classic histogram buckets** | Aggregates across pods/regions via bucket counts then `histogram_quantile`. | Percentile result is approximated by buckets, increases cardinality. |
| **Client-side percentile summary** | Displays local quantiles per instance. | Cannot properly aggregate percentiles across pods. |
| **Native histogram** (if stack supports) | Dynamic buckets, can be more efficient for distributions. | Prometheus/remote write/query/migration compatibility must be verified. |
| **Trace samples** | Explains a specific tail request. | Sampling does not replace the full SLI population. |

### 13.1. Why are histograms usually suitable for multi-pod SLOs?

Classic Prometheus `_bucket` counters by `le` allow summing buckets across instances **before** computing the quantile. Computing quantiles separately in Java and then taking `avg()` is wrong.

### 13.2. Percentile estimation depends on bucket width

If p99 falls inside the 100–250 ms bucket, `histogram_quantile` interpolates within that range. Do not interpret "p99 accurate to 1 ms" from a single 150 ms-wide bucket.

### 13.3. Publishing histograms has overhead

Each dimension combination creates multiple bucket series, plus `_sum` and `_count`. Choose buckets according to the latency range/SLO, limit tag cardinality, and measure memory/scrape size/remote write volume.

### 13.4. Does changing histogram config break comparisons?

If buckets differ across instances, summing classic buckets can produce hard-to-interpret results or missing buckets. Roll out with version compatibility and migrate SLO queries carefully.

## 14. Prometheus classic histogram semantics

Suppose the meter `oauth_opaque_authn_duration_seconds` is exposed as:

```text
oauth_opaque_authn_duration_seconds_bucket{le="0.005",result="active"} 12000
oauth_opaque_authn_duration_seconds_bucket{le="0.01",result="active"} 22000
oauth_opaque_authn_duration_seconds_bucket{le="0.025",result="active"} 28000
oauth_opaque_authn_duration_seconds_bucket{le="0.05",result="active"} 29500
oauth_opaque_authn_duration_seconds_bucket{le="+Inf",result="active"} 30000
oauth_opaque_authn_duration_seconds_count{result="active"} 30000
oauth_opaque_authn_duration_seconds_sum{result="active"} 480.0
```

The `_bucket` counters are **cumulative**: the `le="0.05"` bucket includes all observations with latency ≤ 0.05 s, not only the 0.025–0.05 s range. The `+Inf` bucket equals the count.

### 14.1. Mean from `_sum` and `_count`

Total duration 480 seconds / 30,000 operations = 0.016 s = **16 ms**. The mean does not tell the tail; two systems with a 16 ms mean can have very different p99s.

### 14.2. Reading bucket coverage

`29,500/30,000 = 98.33%` of observations are ≤50 ms. **This is an exact threshold ratio according to the measured buckets**, unlike interpolated p99. If the SLO is 99% ≤50 ms, this example does not meet it.

### 14.3. Buckets for negative results

Do not mix `result=inactive` with `result=active` if you need to know the normal user path; however, the overall dashboard should still report **all outcomes** to detect timeouts/circuit breakers. Segment rather than deleting hard samples from the metric.

## 15. PromQL: correct p50, p95, p99 across multiple instances

Suppose classic histogram `oauth_opaque_authn_duration_seconds_bucket` and `route_tier` are bounded tags:

```promql
histogram_quantile(
  0.95,
  sum by (le, route_tier) (
    rate(oauth_opaque_authn_duration_seconds_bucket[5m])
  )
)
```

p99:

```promql
histogram_quantile(
  0.99,
  sum by (le, route_tier) (
    rate(oauth_opaque_authn_duration_seconds_bucket[5m])
  )
)
```

p50:

```promql
histogram_quantile(
  0.50,
  sum by (le, route_tier) (
    rate(oauth_opaque_authn_duration_seconds_bucket[5m])
  )
)
```

### 15.1. `le` is mandatory when aggregating classic histograms

`sum by (le, route_tier)` preserves the upper bucket bound; omitting `le` loses the bucket distribution and `histogram_quantile` lacks valid data.

### 15.2. Use `rate` for counters

`_bucket` is a monotonically increasing counter per process, requiring `rate(...[5m])` or `increase(...[window])` for windowed distributions. Do not compute quantiles directly over cumulative counters since pod startup if you want the last 5 minutes' p99.

### 15.3. `rate` first, then `sum`

Prometheus counter resets are handled more accurately when `rate` is applied per series before aggregating, rather than `rate(sum(...))` which loses individual pod reset information.

### 15.4. Native histogram syntax differs

If the entire stack is verified to support native histograms, the syntax can be `histogram_quantile(0.99, sum by (route_tier) (rate(metric[5m])))` **without `le`**. Do not mix classic and native queries without verifying types/backends.

## 16. PromQL: traffic, mean, timeouts, and remote attempt amplification

Number of logical authn operations/s:

```promql
sum(rate(oauth_opaque_authn_duration_seconds_count[5m]))
```

Mean authentication latency (seconds):

```promql
sum(rate(oauth_opaque_authn_duration_seconds_sum[5m]))
/
clamp_min(
  sum(rate(oauth_opaque_authn_duration_seconds_count[5m])),
  1e-9
)
```

AS HTTP attempt rate:

```promql
sum(rate(oauth_opaque_as_http_attempts_total[5m]))
```

Attempts per protected authentication operation:

```promql
sum(rate(oauth_opaque_as_http_attempts_total[5m]))
/
clamp_min(
  sum(rate(oauth_opaque_authn_duration_seconds_count[5m])),
  1e-9
)
```

Note that attempts/request includes **cache hits** and can be lower than 1; attempts per **remote leader** should divide by `remote_leaders_total` if you want to know retry amplification on remote work.

### 16.1. `clamp_min` does not turn "no data" into "healthy"

When the denominator truly has no traffic, an expression using `clamp_min` can produce a confusing zero/NaN-like signal; add a traffic gate to alerts. Do not conclude p99 meets the SLO when there are no samples.

### 16.2. Success-only metrics need a separate timeout counter

If an AS client Timer only records successful calls, `_count` will not equal `attempts_total`. Design the Timer in `finally`/completion handlers to record timeout elapsed time and tag a safe outcome; verify with fault-injection tests.

### 16.3. Do not add sum duration and queue if they overlap

The AS HTTP Timer may include pool waiting depending on client instrumentation. When decomposing latency, check boundaries to avoid double-counting `HTTP duration + pool wait` if the HTTP Timer already includes the wait.

## 17. PromQL: ratio under threshold instead of percentiles alone

An SLO: **99% of protected authn operations complete within 50 ms** (internal assumption). With bucket `le="0.05"`:

```promql
sum(rate(
  oauth_opaque_authn_duration_seconds_bucket{le="0.05"}[5m]
))
/
clamp_min(
  sum(rate(oauth_opaque_authn_duration_seconds_count[5m])),
  1e-9
)
```

### 17.1. Threshold must match the actual bucket

If `le="0.05"` does not exist, the query outputs no data; do not arbitrarily pick the `le="0.1"` bucket and call it 50 ms. Configure histograms, service-level objectives, or appropriate buckets from the start.

### 17.2. Result segmentation

A `result=inactive` may be faster than `active`; an authenticated application workload SLO may compute only `result="active"` (with supplemental availability/error SLIs), while simultaneously tracking **all requests** to avoid hiding errors.

### 17.3. If the SLO measures completed under 50 ms, a timeout is "bad"

If an operation times out after 500 ms and the Timer still records 0.5 s, the threshold SLI will count it in the denominator without counting it in the 50 ms bucket. If timeouts are not recorded, the SLI is artificially inflated. Use success/fail counters and an independent availability SLI to prevent missing timeout samples.

## 18. Latency SLO and availability SLO must coexist

Examples of targets **chosen by the business itself**, not OAuth RFC mandates:

| SLI | Definition | Illustrative target |
|---|---|---|
| Authn p95 | p95 of logical authn duration on protected requests | ≤30 ms over 30 days. |
| Authn p99 | p99 on the same population | ≤100 ms. |
| Fast-authn ratio | Fraction of authn ≤50 ms, including recorded timeouts | ≥99%. |
| AS success transport | AS HTTP attempts with valid/trustworthy responses (not synonymous with `active=true`) | ≥99.95%. |
| Dependency-unavailable rate | Protected authn outcomes unavailable / authn outcomes | ≤0.1%. |
| Revocation effective delay | AS authoritative revoke commit → last RS deny | ≤5 s for a given risk tier. |
| Critical fresh path | High-risk routes always fresh introspect per policy | 100% without using stale fallback. |

### 18.1. A pretty p99 does not guarantee proper revocation

Increasing cache TTL can lower p99 but extends the time during which revoked tokens are still accepted. **Evaluate latency alongside the revocation SLO and unauthorized acceptance probes.**

### 18.2. Fail-open creates fake good metrics

If the AS has an outage and the RS "allows all Bearer requests" in 1 ms, p99 may improve but the system loses security. Security correctness is an invariant, not to be put into an arbitrary trade-off.

### 18.3. Set SLOs by operation tier

`read_public_summary` may accept a 5 s verified cache; `admin_change_roles` requires fresh evidence. Do not force a single target/strategy on all routes when risk differs, but `route_tier` labels must be bounded and governed.

## 19. Choosing bucket boundaries by latency budget and workload reality

A configuration for authn with latency around 1–500 ms:

```text
1ms, 2ms, 5ms, 10ms, 20ms, 30ms, 50ms,
75ms, 100ms, 150ms, 250ms, 500ms, 1s, +Inf
```

The `50ms` bucket is the anchor if the SLO is 99% under 50 ms. Add buckets around the expected p95/p99 so `histogram_quantile` estimates better. Dense buckets at every millisecond are not necessary.

### 19.1. Different stages need different buckets

- L1 lookup: 10–500 microseconds may be suitable.
- L2 lookup: 0.2–20 ms.
- Remote AS HTTP: 5–2,000 ms.
- Total authn: 1–3,000 ms.

Do not force one ultra-wide bucket set for all metrics if it wastes series and reduces resolution in critical regions.

### 19.2. Multi-tenancy and histogram cardinality

100 buckets × 20 routes × 15 regions × 6 outcomes × 100 tenants = **180 million** potential bucket series, not counting `_count/_sum`. Do not attach raw tenant IDs; group by risk tier/region with bounded labels.

### 19.3. Histogram enablement must be verified in practice

Having a `Timer` in Micrometer does not automatically mean the Prometheus exporter has the right `le` buckets; configure histograms/`serviceLevelObjectives`, export metrics, and verify the scrape.

## 20. Measuring time carefully with async/thread pools

With Servlet `MockMvc`/Spring Security, introspection may be blocking; however, some AS clients/caches are async or use `CompletableFuture`.

### 20.1. Timer scope across async must not stop too early

If measuring from before `future = introspectAsync()` until right when the future is returned, the metric only measures scheduling latency, **not** completion. Stop the Timer inside `whenComplete` or a lifecycle callback upon completion/failure.

### 20.2. Do not stop a Timer twice

A `Timer.Sample` stopped on both response success and finally causes double counting if the code lacks a guard. Record only **one outcome** per logical operation; tests should assert `count==1`.

### 20.3. HTTP cancellation and client disconnect

A client disconnecting does not mean the AS attempt disappears. Define a cancellation outcome and measure up to the cancellation deadline/cleanup per boundary; avoid leaking the in-flight gauge if the callback does not run.

### 20.4. Queue wait must be separate

Queueing before the HTTP pool or thread semaphore can account for 90% of p99 when the AS is saturated. If the metric only measures after a connection is acquired, AS latency looks normal while authn E2E is slow.

## 21. Micrometer in Spring Boot 3: required dependencies

An example `build.gradle.kts` (Spring Boot manages versions via BOM):

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

`Actuator` helps expose the registry if configured. Do not use the Prometheus scrape endpoint as public diagnostics without access control.

### 21.1. Example application YAML for metrics and introspection

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH2_INTROSPECTION_URI}
          client-id: ${OAUTH2_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH2_INTROSPECTION_CLIENT_SECRET}

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  metrics:
    distribution:
      percentiles-histogram:
        "oauth.opaque.authn.duration": true
        "oauth.opaque.as.attempt.duration": true
      slo:
        "oauth.opaque.authn.duration": 5ms,10ms,20ms,30ms,50ms,100ms,250ms,500ms,1s
        "oauth.opaque.as.attempt.duration": 10ms,25ms,50ms,100ms,250ms,500ms,1s,2s
```

This is an **illustrative configuration**: key naming/properties compatible with the Spring Boot/Micrometer version must be confirmed on the application in use. Configuring `slo` or `percentiles-histogram` can create additional buckets/series and cost. Export/prometheus access must be restricted via network/authenticated monitoring roles; do not leak Client secrets via `/actuator/env`.

### 21.2. Do not assume metrics are generated automatically

`http.server.requests` or some HTTP client meters may be instrumented by Spring Boot/Micrometer depending on version, but **custom `oauth.opaque.authn.duration` does not appear automatically** if the app does not place a Timer. Proper implementation and scrape testing are required.

### 21.3. Units in Prometheus

Micrometer `Timer` accepts a Duration with `TimeUnit` at the API, but the Prometheus duration meter typically exports seconds. Test `/actuator/prometheus` to confirm the actual `_seconds`, `_bucket`, `_sum`, and `_count` names.

### 21.4. The Prometheus endpoint is sensitive infrastructure

Dashboards can reveal route/service structure. Use authenticated monitoring ingress and allowlists, TLS, scrape permissions, and retention. Do not expose the endpoint publicly assuming metric labels are completely harmless.

## 22. Java: timer with low-cardinality outcomes for logical verification

A simple Spring bean helper:

```java
package example.security.metrics;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public final class OpaqueLatencyMetrics {

    private final MeterRegistry registry;

    public OpaqueLatencyMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public Timer.Sample start() {
        return Timer.start(registry);
    }

    public void stop(
        Timer.Sample sample,
        String path,
        String result
    ) {
        // Chỉ nhận values đã chuẩn hóa từ enum/allowlist.
        Timer timer = Timer.builder(
                "oauth.opaque.authn.duration"
            )
            .description(
                "Elapsed bearer authentication duration"
            )
            .tag("path", path)
            .tag("result", result)
            .register(registry);

        sample.stop(timer);
    }

    public void recordAttempt(
        java.time.Duration elapsed,
        String asAlias,
        String outcome
    ) {
        Timer.builder("oauth.opaque.as.attempt.duration")
            .description(
                "Single introspection HTTP attempt duration"
            )
            .tag("as_alias", asAlias)
            .tag("outcome", outcome)
            .register(registry)
            .record(elapsed);
    }
}
```

**This is an illustrative helper.** It only measures accurately when the caller starts/stops at the defined boundary and **does not call `stop` twice**. Histogram buckets must be configured via registry settings or the appropriate builder; `Timer.builder(...).register(...)` by itself **does not guarantee** Prometheus classic histograms export enough buckets per the SLO.

### 22.1. Restrict tag cardinality in real code

`path` and `result` must come from enums:

```java
enum AuthPath {
    L1, L2, REMOTE, COALESCED, BYPASS
}

enum AuthResult {
    ACTIVE, INACTIVE, RESOURCE_REJECTED,
    UNAVAILABLE, PROTOCOL_ERROR
}
```

Do not pass `path=tokenValue`, `result=e.getMessage()`, raw tenant IDs, or URL paths containing resource IDs.

### 22.2. Outcome on exception

In the caller, the timer must be recorded with `result=UNAVAILABLE` or `PROTOCOL_ERROR` when the remote AS fails. A `finally` block can ensure recording once, but must preserve the right outcome in catch blocks and not leak raw exceptions:

```java
Timer.Sample sample = metrics.start();
String result = "unavailable";
String path = "remote";

try {
    VerifiedPrincipal principal = verifyOpaqueToken(token);
    result = "active";
    return principal;
} catch (KnownInactiveToken ex) {
    result = "inactive";
    throw ex;
} catch (ResourceContextMismatch ex) {
    result = "resource_rejected";
    throw ex;
} finally {
    metrics.stop(sample, path, result);
}
```

`VerifiedPrincipal`, `verifyOpaqueToken`, `KnownInactiveToken`, and `ResourceContextMismatch` are **illustrative application-defined types**. What matters is that `finally` stops the Timer on both success **and** failure; production code needs type-safe outcomes and correlation, not catching and permitting.

### 22.3. What segment does Timer.Sample measure?

If `verifyOpaqueToken` calls the cache, HTTP AS, parsing, and policy, the total timer will include those steps. If the caller starts after the cache lookup, the metric **does not** measure cache latency; set the boundary from the start of the request per contract.

### 22.4. Keep metric registry overhead low

Calling `register(registry)` per request with the same meter ID usually reuses the existing meter, but still incurs lookup overhead. For hot paths, timers can be cached by enums/tags using a bounded map or sensible pre-registration; do not cache by raw token.

## 23. How to measure AS HTTP attempt, pool wait, and retries?

A logical introspection leader might execute:

```text
Logical verification v1:
  wait for HTTP pool: 10 ms
  HTTP attempt #1:   100 ms (read timeout)
  backoff:           20 ms
  wait pool again:    5 ms
  HTTP attempt #2:    30 ms (HTTP 200 active=true)
  parse/validate:     1 ms
  total:             166 ms
```

**Correct metric breakdown:**

- `remote_logical_verify_duration` ~166 ms (includes all attempts + backoff).
- `as_http_attempt_duration`: 100 ms and 30 ms if measuring the attempt **excluding** pool wait.
- `as_pool_wait_duration`: 10 ms and 5 ms.
- `retry_backoff_duration`: 20 ms if present.
- `as_attempts_total` increments by **2**, `remote_leaders_total` increments by **1**.
- `authn_result=active` is only determined after attempt 2 and metadata validation.

### 23.1. Do not record "AS 200 latency = 30ms" as the total

The request just had to wait 166 ms to be authenticated; you cannot report authn p99 as 30 ms just because the final attempt was fast. The logical Timer must cover the entire retry chain.

### 23.2. Connection pool queue is Client-side latency

The AS team may see handler p95 of 20 ms while the RS measures p95 of 400 ms. The discrepancy may be due to RS-side pool starvation, TLS handshake, networking, or proxy, not necessarily slow AS business logic.

### 23.3. Retries must not grant extra authority

Retrying after a timeout must still fail closed if there is no active verified result; an AS 5xx attempt does not turn into an active token on its own. Retry metrics must distinguish transport failures from known `active=false`, and not arbitrarily retry confirmed inactive tokens.

### 23.4. Deadline must cover all retries

If the authn deadline is 200 ms, you cannot run 3 attempts each with a 200 ms timeout plus a 500 ms backoff. Measure latency up to the overall deadline and the number of attempts; if exceeded, the operation must terminate according to policy.

## 24. Measuring cache lookup latency separately for L1, L2, and single-flight

A cache wrapper can instrument:

```java
Timer.Sample l1Sample = Timer.start(registry);
CacheLookupResult l1Result = null;
String l1Outcome = "error";

try {
    l1Result = l1.lookup(protectedTokenKey);
    l1Outcome = l1Result.hit() ? "hit" : "miss";
} finally {
    l1Sample.stop(registry.timer(
        "oauth.opaque.cache.lookup.duration",
        "layer", "l1",
        "result", l1Outcome
    ));
}
```

`CacheLookupResult` and `l1.lookup` are application-specific; `protectedTokenKey` should be a server-keyed HMAC digest containing no raw access token. Measure L2 using `layer="l2"` and bounded outcome types.

### 24.1. Cache hit ratio and latency are two different metrics

A cache can have 99% hits yet `p99 L1 lookup` is 50 ms due to lock contention; conversely, a 50% hit ratio with an extremely fast AS can still have a good p99. Measure both hit/eligible rate and latency.

### 24.2. Negative cache hit

`active=false` confirmed by the AS can be cached for a bounded short period to mitigate token spray. However, a `negative hit` is not an authenticated success; requests returning a fast 401 should still be included in the all-outcomes authn distribution.

### 24.3. Single-flight waiter

Waiter latency is the time spent waiting on a shared leader; do not count it as an L1/L2 hit or an HTTP attempt. Waiter count and waiter p99 help detect hot-token contention/cancellation.

### 24.4. Bypass/fresh-only

Admin actions may require fresh AS validation and intentionally skip the positive cache. `path="bypass"` or `route_tier="critical"` helps separate performance; do not lower measured times by disabling fresh-only when a dashboard turns red.

## 25. Tracing: span boundaries and controlled attributes

A reference trace schema:

```text
HTTP SERVER /api/documents/{id}
  security.bearer.resolve
  security.opaque.authn
    cache.l1.lookup
    cache.l2.lookup
    as.pool.acquire
    as.introspection.http
      HTTP CLIENT POST /oauth2/introspect
    security.opaque.metadata.validate
  security.authorization
    tenant.policy.check
    object.acl.check
  business.document.read
```

It is not necessary to create every span for every request (instrumentation overhead); for some high-QPS caches, one can measure only with a Timer and use sampled traces.

### 25.1. Allowed span attributes

- `as_alias="primary"` (trusted alias), `auth_path="remote"`, `outcome="timeout"`.
- `http.route="/api/documents/{id}"`, do not use raw URI paths.
- `retry_attempt_index` is a small number and **must not** be made an arbitrary Prometheus label.

### 25.2. Forbidden/sensitive attributes

- Raw `Authorization` header or `token=...` introspection form.
- Client secret, TLS private key, DPoP private key.
- `sub`/email/usernames without privacy controls.
- Raw tenant/customer IDs, resource IDs, session IDs in public telemetry.
- Raw cache key/digest as a trace link across users.

### 25.3. AS and RS trace linking may cross trust domains

Not every AS accepts/inherits trace context from the RS; if sending distributed headers to the AS, check whether policy permits correlation metadata. Do not push token fingerprints into baggage to "stitch traces."

## 26. What should a useful latency dashboard contain?

**Tier 1: overview** — E2E p50/p95/p99 for protected APIs, authn p95/p99, RPS, 401/403 vs 5xx/unavailable, AS HTTP attempts/s, circuit breaker state, and AS error ratio.

**Tier 2: breakdown** — distributions by `route_tier`, `auth_path`=l1/l2/remote/coalesced/bypass; AS HTTP attempt latency & HTTP status; pool wait p95/p99; L2 Redis lookup p95/p99; retry count/operation.

**Tier 3: correctness guardrails** — known revoked token acceptance alarms, `exp` boundary probes, invalid audience/issuer acceptance, membership-removal SLO, no raw-token leakage, fresh-only route compliance.

### 26.1. Do not use one aggregated p99 chart for everything

If cache hits are 99.9% and remote misses are 0.1%, the overall p99 may consist entirely of cache hits, while remote p99 = 2s. Display the **remote path** separately along with the traffic % of each path.

### 26.2. Display sample counts alongside p99

On a dashboard, the p99 of 30 samples should not look as meaningful as the p99 of 3 million samples. Use `count/rate`, alert gating, and annotations when traffic is low.

### 26.3. Annotate deploys and policy changes

When releasing a new cache TTL, increasing the AS retry budget, shifting traffic to another region, or rotating Client credentials, annotate that timestamp to explain latency shifts. Do not infer a causal link solely from coinciding graph timestamps.

## 27. PromQL examples for dashboards by auth path

p99 per path:

```promql
histogram_quantile(
  0.99,
  sum by (le, path) (
    rate(oauth_opaque_authn_duration_seconds_bucket[5m])
  )
)
```

Traffic share per path (if Timer uses `path` label):

```promql
sum by (path) (
  rate(oauth_opaque_authn_duration_seconds_count[5m])
)
/
clamp_min(
  sum(
    rate(oauth_opaque_authn_duration_seconds_count[5m])
  ),
  1e-9
)
```

AS attempt p99 by outcome class:

```promql
histogram_quantile(
  0.99,
  sum by (le, outcome) (
    rate(
      oauth_opaque_as_attempt_duration_seconds_bucket[5m]
    )
  )
)
```

**Requirement:** The app must record `path` and `outcome` labels and configure histograms. If exporter naming differs, queries must be adjusted to match actual scraped names. Do not use `instance` as the default dimension for global SLOs if the target is service-wide.

### 27.1. All attempts or only successful?

p99 of AS successful calls shows normal AS performance; **all attempts p99** reflects timeout/circuit issues. Dashboards should include both so failures are not overlooked.

### 27.2. Labels with cardinality risk

`outcome` should be an enum like `http2xx`, `http4xx_caller`, `http5xx`, `timeout`, `tls`, `connection`, `protocol`. Do not use raw exception classes with dynamic messages/URLs.

## 28. High p99 alerts: do not use a single rule

An illustrative alert (recording rules should aggregate sufficient traffic and the right route tier):

```yaml
groups:
  - name: opaque-authn-latency
    rules:
      - alert: OpaqueAuthnP99High
        expr: |
          histogram_quantile(
            0.99,
            sum by (le) (
              rate(oauth_opaque_authn_duration_seconds_bucket[5m])
            )
          ) > 0.1
          and
          sum(rate(
            oauth_opaque_authn_duration_seconds_count[5m]
          )) > 10
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Opaque authentication p99 > 100ms"
```

This is an **internal example**: 100 ms/10 RPS/10 minutes must be chosen according to workload and risk tier. Percentiles from histograms are estimates; supplement them with threshold SLIs/errors, AS availability, and freshness guardrails.

### 28.1. Multi-window burn-rate alerts

For threshold-based SLOs such as 99% authn ≤50ms, measure the **bad fraction** from the bucket and `_count`; use short/long windows to avoid alerting on minor spikes alone or missing sustained degradation. Prometheus recording rules will help reduce query cost.

### 28.2. Alerts must not turn no-traffic into OK

No data when Prometheus scraping/exporters break or traffic is low needs a separate alert (telemetry missing, scrape down); do not treat an absent histogram as p99=0.

### 28.3. Root-cause alerts

- AS HTTP 429/5xx/caller auth failures.
- High HTTP pool queue p99, high waiters/in-flight.
- Redis L2 timeouts/errors.
- Increased remote miss share after cache eviction.
- Retry amplification and circuit breaker OPEN.
- Revocation SLO violated or fresh-only bypass.

### 28.4. Do not use p99 as a simple "SLO error budget"

An SLO defined by p99 has a different interpretation than a fraction-of-requests threshold; if you want burn rate, it is best to model **bad events / total events** with a histogram bucket threshold. Explicitly document SLI and alert semantics.

## 29. Latency during AS timeouts: reflecting failures in histograms

A scenario:

```text
Successful AS attempt #1: 25 ms
Successful AS attempt #2: 28 ms
Timeout attempt #3:       500 ms
Successful AS attempt #4: 24 ms
```

If the Timer only records successes, mean = (25+28+24)/3 = 25.67 ms, making operators think "the AS is fast", while 25% of attempts time out after 500 ms. Record the elapsed time of the timeout attempt **and** the `timeout` outcome tag; the logical authn request must also record completion up to fail-closed.

### 29.1. Censored observations

If the timeout is set to 500 ms, an elapsed value of ~500 ms only tells us the operation did not complete before the deadline; we do not know how long the AS would have taken if we kept waiting. This is **censored latency** in statistics; report the timeout rate rather than treating 500 ms as successful completion latency.

### 29.2. A low timeout threshold creates a fake pretty p99

Lowering the timeout from 500 to 50 ms can make maximum latency look shorter, but the unavailable rate rises. Do not optimize metrics by failing fast when users need successful authentication; evaluate availability/UX/SLO together.

### 29.3. Do not record zero duration for rejected requests

When the AS dependency fails, a metric wrapper hit by an exception before `Timer.stop` may miss a sample or use 0 ms. Ensure stop-on-all-outcomes, without dropping failures.

## 30. Latency and revocation: boundaries that must not be broken

A caching decision has two goals:

- Reduce `authn p95/p99` and AS HTTP attempts.
- Do not accept tokens beyond the **security freshness/revocation policy**.

Suppose policy requires the RS to stop accepting a revoked token within ≤5 seconds from authoritative AS commit. If the positive cache TTL is 60 seconds and there is no guaranteed invalidation/online check, **pretty latency does not justify the risk**.

### 30.1. Measure both latency and revocation effective delay

```text
Revocation commit at AS:       12:00:00.000
RS-1 denies T from:            12:00:01.100
RS-2 denies T from:            12:00:02.400
RS-3 denies T from:            12:00:03.200

Last known acceptance boundary: before all nodes deny
Observed effective delay: 3.2s (within polling resolution)
```

Measure across **all serving nodes/regions**, using synthetic tokens and safe endpoints. Do not record raw tokens in metric labels.

### 30.2. Fixed cache deadline

`cacheNotAfter` is computed from the most recent trusted AS verification, clamped by `exp`, revocation budget, and policy epoch. L1/L2 promotion does not reset the deadline. An AS timeout does not automatically extend the TTL.

### 30.3. Critical fresh path

A key/role management endpoint may require fresh introspection; a higher p99 than cached paths is acceptable if the SLO has been set per risk tier. Do not let optimization automatically disable fresh-only.

### 30.4. Authn latency does not represent authorization correctness

An `active=true` token with broad scope but the wrong audience or tenant must be rejected. If skipping those checks lowers the timer, that is a security regression, not a performance win.

## 31. Comparing cache configurations: choose by Pareto, not p99 alone

A hypothetical experiment on the same workload:

| Configuration | Positive cache TTL | Overall authn p99 | AS attempts / 1,000 requests | Revoke effective delay p99 |
|---|---:|---:|---:|---:|
| A: No cache | 0 s | 125 ms | 1,000 | 0.8 s |
| B: Short cache | 2 s | 80 ms | 220 | 2.1 s |
| C: Medium cache | 5 s | 30 ms | 110 | 4.8 s |
| D: Long cache | 60 s | 9 ms | 30 | 58 s |

**These figures are simulated for illustration, not a Spring/AS benchmark.** If the security requirement is revoke ≤5 s, configuration D fails despite having excellent latency. Among configurations that meet security constraints, choose based on latency, AS capacity, availability, and operational cost.

### 31.1. Analyze the miss tail as well

If a long TTL makes misses only 0.1% of requests, the overall p99 may consist entirely of cache hits. Yet misses still take ~125 ms; use `path="remote"` p95/p99 and miss traffic share.

### 31.2. Positive cache and negative cache have different TTLs

A negative confirmed-inactive cache may need a short TTL and bounded admission against random token spray. Do not take the latency savings of negative caching to assume an AS negative state is safe to cache indefinitely.

### 31.3. Multi-region variation

A region near the AS has 10 ms RTT, while a distant region has 120 ms. Overall latency can look good if the nearby region accounts for 95% of traffic, while the distant region's p99 is terrible. Segment by trusted `region` and traffic share.

## 32. A mathematical model to understand hit ratio and latency

Let:

- `h` = fraction of requests using a **usable positive cache hit**.
- `L_hit` = average latency on the hit path.
- `L_remote` = average latency on the remote path (after all retries).
- `L_other` = average latency of the negative hit/coalesced/failures group if separated further.

In a model **with only two groups, hit/remote**, the overall expectation:

\[
E[L] = h \cdot E[L_{\text{hit}}] + (1-h) \cdot E[L_{\text{remote}}].
\]

For example `h=0.8`, `E[L_hit]=2ms`, `E[L_remote]=50ms`:

\[
E[L] = 0.8 \cdot 2 + 0.2 \cdot 50 = 11.6 \text{ ms}.
\]

This is a **weighted mean**; do not apply a similar formula to p99.

### 32.1. Why can p99 not be derived simply from h?

If `h=0.99` and remote requests are slow, p99 sits near the distribution boundary between hit and remote; the result depends on the exact shapes and quantile convention. Do not use `p99 = 0.99*p99_hit + 0.01*p99_remote`.

### 32.2. Empirical testing beats modeling

Use the same token popularity, request rate, time window, AS state/latency, and cache cold/warm conditions to measure configurations. If user load differs, the comparison does not fairly reflect the cache effect.

### 32.3. A high cache hit ratio is not enough to evaluate

One token reused millions of times can inflate the hit ratio, while 10,000 unique tokens from small customers still go remote on every request. Segment load/population by Client type/risk tier without exposing individual clients/tenants.

## 33. Coordinated omission: load tests skipping when the system stalls

A benchmark loop sends the next request **only after the previous request finishes**. When the server stalls for 2 seconds, the generator also stops sending requests for 2 seconds; the requests real users would send during that time are never measured. `p99` can be lower than the real experience.

### 33.1. Closed-loop vs open-loop load

- **Closed-loop:** each virtual user sends a request after the prior response; realistic for some interaction flows, but can mask queuing at a fixed request rate.
- **Open-loop:** arrivals follow a schedule/rate independent of completion; reveals saturation and backlog when real load arrives on an independent cadence.
- **Mixed workload:** simulates token popularity (heavy reuse + unique tokens), L1/L2 cache, and multiple regions.

### 33.2. Measure client-side latency too

The server-side Timer starts after the request is accepted at the server boundary; if load generator socket wait/network queue is already high, server metrics may not see it. Use load test Client metrics and network path traces as a supplement.

### 33.3. Corrected latency is not a universal standard number for every workload

Tools have corrected histogram/coordinated omission compensation methods, which require describing the arrival model and assumptions; do not arbitrarily add a "fixed delay" without evidence.

## 34. Cold start, warmup, and deployment rollouts

Cache warmup can alter latency right after a deploy:

```text
00:00 new RS pods start, L1 empty
00:01 remote AS introspection calls spike, p99 rises
00:02 L2 cache warmed, p99 falls
00:05 steady state reached
```

### 34.1. Do not remove cold-start from all SLOs

If real users still experience slowness during rollouts, cold start is part of the experience. You can create segmented cold/warm dashboards to understand the cause, but **public/all-traffic SLOs** must follow the contract and not cherry-pick only steady-state.

### 34.2. Cache stampede on rollout

Hundreds of pods missing simultaneously upon restart can storm the AS. Combine request coalescing, jittered refresh-ahead (if policy allows), bounded concurrency, and AS capacity planning; do not extend cache expiry beyond the security budget.

### 34.3. AS rate limiting during warming

When the AS returns 429, logical latency can increase and fail-closed requests appear. Metrics need `as_attempts_total{outcome="rate_limited"}` and an authn availability SLI, without dropping counts because requests were throttled.

## 35. Latency components for multi-region AS

Suppose an RS is in region HN and the AS is in region SG:

```text
RS request:
    route selection 0.2ms
    local L1 lookup 0.1ms
    cross-region RTT + AS processing 95ms
    validate scope 0.5ms
```

### 35.1. Measure trusted AS alias and region

`as_alias="primary_sg"`, `rs_region="hn"` are bounded tags; do not tag arbitrary AS URLs supplied by the Client. Separate client pool, network, and AS server handler spans if the AS permits. Do not log internal hostnames in public errors.

### 35.2. Fallback between AS replicas

A failover replica may have stale revocation state. Latency decreases by being closer, but it must satisfy authoritative issuer/revocation consistency. Do not pick an unfamiliar AS replica just because it responds quickly.

### 35.3. New DNS/TLS vs pooled connections

When keep-alive is lost or certificates rotate, DNS/connect/TLS handshakes raise p99. An HTTP client Timer may hide or merge these steps; instrument connection establishment and network telemetry.

## 36. Pool starvation, thread starvation, and downstream latency

An RS Servlet has 200 request threads but the HTTP introspection pool has only 10 connections. When 150 requests concurrently cache-miss:

- 10 attempts are sent.
- 140 requests may wait for the pool.
- AS handler latency remains ~15 ms.
- RS authn p99 rises due to queueing, sometimes timing out before a connection is granted.

### 36.1. Separate metrics for pool wait/in-use

Record `http_pool_wait_duration`, `pool_pending`, `pool_in_use`, `pool_max`, and queue rejections. Bounded gauges avoid creating series per connection ID.

### 36.2. Capacity planning

Bound concurrency/queue size appropriately; load-shed fail-closed when verification cannot complete before the deadline. Skipping token verification to shrink the queue is forbidden.

### 36.3. Do not confuse executor duration with AS processing

If the AS processes in 10 ms but a thread waits 500 ms before processing the completion callback, client-observed duration is still long. Instrument event-loop/executor scheduling delay when using async IO.

## 37. Error latency: fast yet potentially bad

An OPEN circuit breaker can return fail-closed in 1 ms. If many requests that were previously verified successfully by the AS now all become unavailable:

- `p99 authn` may **decrease**.
- `availability SLI` drops sharply.
- `business 2xx throughput` drops.
- `circuit_breaker_open` rises.
- User experience is worse even though p99 is fast.

### 37.1. Attach outcome labels to the Timer

`result="unavailable"` is a sample to keep; do not fold it into "successful authentication p99" and claim performance improved. Display the latency of successful verified requests **and** all completed outcomes side by side.

### 37.2. Fail-fast is valid but must be interpreted properly

Fast fail-closed protects resources, yet it is not a user action success. A system with 2 ms p99 and 99% 503s cannot meet a user-facing availability SLO.

### 37.3. Error budget burn during an AS outage

A latency SLO threshold alone does not reflect the unavailable fraction if errors are very fast. Combine good/bad availability events with the latency threshold for complete detection.

## 38. Latency budgets by route: designing SLIs without mixing different policies

An **illustrative** allocation example:

| Route tier | AS verification strategy | Authn p99 target | Security constraint |
|---|---|---:|---|
| Public GET requiring token | L1/L2 short cache allowed | 30 ms | Verified token, scope, exp. |
| Standard account write | Short cache/fresh per policy | 80 ms | Tenant/object ACL, revoke ≤5 s. |
| Critical role change | Fresh-only introspection | 180 ms | No stale fallback, step-up/audit. |
| Emergency admin | Fresh + higher assurance | 250 ms | Sender proof, approval, no fail-open. |

### 38.1. Do not use route paths containing IDs as labels

The `route_tier` tag is an enum, not `http.path=/api/accounts/123/roles/456`. HTTP server observations can provide route templates; verify metric cardinality.

### 38.2. Weighted company-wide p99 can hide the critical path

Critical role change is only 0.01% of traffic; global p99 typically will not see it. Maintain separate tier dashboards, threshold alerts, and error budgets.

### 38.3. SLOs must be accompanied by route compliance

A fresh-only route whose p99 suddenly drops 150→10 ms may be due to a bypassed security filter. Track `fresh_verification_required` vs actual remote attempts, security tests, and known revoked-token probes.

## 39. Prioritizing root-cause analysis by symptoms

| Symptom | Check first | Likely cause |
|---|---|---|
| Authn p99 rises, AS handler p99 does not rise. | Pool wait, client HTTP, DNS/TLS, Redis. | RS-side queue/network. |
| Authn p99 rises alongside AS attempt p99. | AS server load, replicas, retries. | AS capacity/network slowdown. |
| Overall p99 rises after rollout. | Cold cache, hit ratio, pods/region distribution. | Cache warmup/cold starts. |
| Remote p99 rises, overall p99 unchanged. | Remote path share, p99 threshold position. | Rare misses hidden in aggregate. |
| Overall p99 drops, authn unavailable rises. | Circuit breaker/fast failures. | Fail-closed faster, availability worse. |
| AS attempts/request rises. | Retry counts, cache miss, single-flight. | Retry amplification/cache breakdown. |
| L2 p99 rises, L1 normal. | Redis network, pool, bandwidth/evictions. | L2 saturation. |
| Revoke SLO violation, p99 good. | TTL/invalidation/event lag. | Unsafe cache freshness. |
| One region p99 high. | Cross-region RTT, AS endpoint, routing. | Geography/network. |
| Grafana p99 drops after histogram change. | Buckets/schema/exporter data. | Measurement artifact. |

### 39.1. Do not conclude causality from correlation alone

Rising AS CPU and rising RS authn p99 may both be driven by the same traffic spike. Use traces, staged experiments, load tests, and AS logs to verify the critical path.

### 39.2. Latency can come from business authz

An AS p95 of 20 ms while tenant policy calls the database taking 200 ms. A separate `authz_duration` timer is needed so the AS is not blamed.

## 40. Performance test protocol and fair comparison conditions

Before running a cache vs no-cache benchmark:

1. Pin Spring Boot/Security, Micrometer, AS client, and JVM versions.
2. Pin test token distribution, active/inactive ratio, repeat/unique mix, and scope/audience/tenant categories.
3. Pin route mix, request sizes, region, AS backend state, and TLS/pool settings.
4. Simulate realistic arrival rate and burstiness; distinguish open/closed loop.
5. Record cold-start, warmup, and steady-state windows.
6. Measure all of cache hit/miss/negative/coalesced, AS attempts/retries, authn p99, E2E p99, and errors.
7. Run synthetic token revocations to check the freshness SLO before and after optimization.
8. Use multiple repetitions/seeds when possible, reporting confidence/variability rather than a single p99 number.
9. Keep identical clock/timeouts/overall deadline; do not measure a "fast config" by dropping failure observations.
10. Record telemetry/exporter/trace sampling overhead; instrumentation can affect performance.

**Do not publish benchmark results from incomparable conditions.** "Cache reduces p99 5×" is only meaningful when security, workload, and measurement are equivalent.

## 41. Latency metric test matrix: 100 scenarios

Each case clearly defines population, start/stop boundary, tags, expected counts/durations, histogram/SLO semantics, and privacy guardrails. Use `SimpleMeterRegistry` and a fake Clock for unit tests, fake AS/Redis and a concurrency harness for integration tests, and load/chaos + synthetic revoke probes for E2E.

| # | Group | Scenario | Required result |
|---|---|---|---|
| 1 | Boundary | Valid token has L1 positive hit. | One authn sample, path=l1. |
| 2 | Boundary | L1 miss, L2 positive hit. | Two separate lookup durations, path=l2. |
| 3 | Boundary | L1/L2 miss, remote AS active. | Logical latency includes queue and HTTP. |
| 4 | Boundary | AS HTTP 200 active=false. | Timer still records, result=inactive. |
| 5 | Boundary | AS HTTP 401 caller auth. | Unavailable/config, not inactive. |
| 6 | Boundary | AS HTTP 429. | Timer records rate limit elapsed. |
| 7 | Boundary | AS HTTP 503. | Fail-closed outcome still has duration. |
| 8 | Boundary | AS timeout after 500ms. | Duration ~500ms, not 0/missing. |
| 9 | Boundary | AS TLS hostname mismatch. | Trust error, no principal created. |
| 10 | Boundary | AS JSON `active` non-Boolean. | Protocol error, no positive cache. |
| 11 | Units | Timer records Duration 25ms. | Prometheus seconds ~0.025. |
| 12 | Units | Java log ms, Prometheus seconds. | No 1,000× confusion. |
| 13 | Units | `now==exp` while cache still holds entry. | Token expired, deny. |
| 14 | Units | NTP clock rollback. | Monotonic elapsed is non-negative. |
| 15 | Units | Timer stopped twice. | Regression detects count=2. |
| 16 | Units | Async future returns before completion. | Stop timer on complete. |
| 17 | Units | Cancel request during introspection. | Record cancelled duration and clean up gauge. |
| 18 | Units | HTTP attempt duration excludes pool wait. | Measure pool separately. |
| 19 | Units | HTTP duration already includes pool wait. | No double counting when decomposing. |
| 20 | Units | One logical verify has 2 retries. | Leaders=1, attempts=3. |
| 21 | Histogram | Classic bucket quantile p95. | `sum by(le) rate(bucket)`. |
| 22 | Histogram | Average p99 of two pods. | Do not treat as global p99. |
| 23 | Histogram | Omit `le` from `sum by`. | Query fails to compute valid quantile. |
| 24 | Histogram | `rate(sum(bucket))` across pod resets. | Fix to rate before sum. |
| 25 | Histogram | SLO 50ms but 50ms bucket missing. | Config/query test fails. |
| 26 | Histogram | 50ms threshold has exact bucket. | Computes good/count accurately. |
| 27 | Histogram | 5 minutes with only 20 samples. | Gate low-volume p99. |
| 28 | Histogram | Large pod p99 differs from small pod. | Aggregate buckets weighted by volume. |
| 29 | Histogram | Bucket config differs during rollout. | Compatibility review. |
| 30 | Histogram | Native histogram enabled. | Use native query semantics. |
| 31 | Cache | High L1 hits yet slow p99. | L1 lookup Timer detects lock. |
| 32 | Cache | L2 Redis lookup timeout. | L2 error duration recorded. |
| 33 | Cache | Negative confirmed inactive hit. | Deny token, latency still recorded. |
| 34 | Cache | AS timeout recorded as negative inactive. | Security+metric regression fails. |
| 35 | Cache | L2→L1 promotion resets TTL. | Immutable deadline test fails. |
| 36 | Cache | Hot token reused many times. | Accurate hit ratio, no token tag. |
| 37 | Cache | Unique-token spray. | Negative entries bounded, AS rate visible. |
| 38 | Cache | 50 requests same token miss. | Single-flight leader=1, waiters=49 if policy allows. |
| 39 | Cache | Waiter timeout, leader still running. | Wait latency and cancellation recorded. |
| 40 | Cache | Raw token present in Redis key. | Redaction/security test fails. |
| 41 | AS | Pool wait 200ms, AS handler 10ms. | Authn p99 attributed to pool wait. |
| 42 | AS | Slow DNS lookup on new connect. | Transport stage visible. |
| 43 | AS | Slow TLS handshake. | HTTP client network overhead visible. |
| 44 | AS | Attempt 1 timeout, attempt 2 success. | Logical count=1, attempt count=2. |
| 45 | AS | Retries exceed overall deadline. | Bounded termination, fail closed. |
| 46 | AS | Very fast HTTP 200 active=false. | Not counted as AS 5xx. |
| 47 | AS | HTTP 401 caller credentials. | Caller-auth class separate from inactive. |
| 48 | AS | 429 during cold start. | Rate-limit and failure latency visible. |
| 49 | AS | Circuit breaker OPEN, 1ms failure. | Availability red even though p99 drops. |
| 50 | AS | Replica failover stale revoked token. | Must not violate revocation SLO. |
| 51 | Authz | Token active, wrong audience. | Reject, measure validation outcome. |
| 52 | Authz | Token active, wrong issuer. | Reject; no dynamic AS from Client. |
| 53 | Authz | Scope read, route write. | 403 and authz duration. |
| 54 | Authz | Alpha token into tenant Beta. | Tenant deny, data isolation. |
| 55 | Authz | Valid scope/tenant, private object. | ACL deny, no data leak. |
| 56 | Authz | DPoP token missing proof. | Reject, no cache bypass. |
| 57 | Authz | mTLS token wrong certificate. | Reject, no fallback. |
| 58 | Authz | Critical route fresh-only. | AS verified on every request per policy. |
| 59 | Authz | Critical route AS outage, active cache. | Deny, no stale acceptance. |
| 60 | Authz | Tenant policy DB slow 300ms. | Authz timer rises, AS timer does not. |
| 61 | Privacy | Path contains document ID. | Templated route, no raw ID label. |
| 62 | Privacy | Raw token used as tag. | Test forbids metric label. |
| 63 | Privacy | Token HMAC digest as tag. | No stable token key in public labels. |
| 64 | Privacy | 100k tenant IDs as tags. | Cardinality guardrail. |
| 65 | Privacy | Exception message used as outcome. | Map to bounded enum. |
| 66 | Privacy | Trusted AS alias as tag. | Allowlisted stable value. |
| 67 | Metric | Timer exists but histogram not enabled. | Scrape missing buckets, detect. |
| 68 | Metric | Histogram config differs per pod. | Alert/schema review. |
| 69 | Metric | Pod not scraped. | `up`/telemetry-missing alert. |
| 70 | Metric | Registry lookup consumes CPU. | Instrumentation overhead benchmark. |
| 71 | PromQL | Cross-pod p99 by route tier. | Rate then sum buckets by `le`. |
| 72 | PromQL | Aggregate per-pod summary quantiles. | Test rejects method. |
| 73 | PromQL | Mean from sum/count. | Numerator, denominator labels aligned. |
| 74 | PromQL | Zero-traffic window. | Do not treat p99=0 as healthy. |
| 75 | PromQL | `clamp_min` hides no samples. | Add traffic/no-data condition. |
| 76 | PromQL | AS attempts differ from protected requests. | Denominator matches population. |
| 77 | PromQL | Retry rate rises 3×. | Amplification alert. |
| 78 | PromQL | Bucket too wide around p99. | State approximation/threshold ratio. |
| 79 | PromQL | 10s window at low RPS. | Noise/sample gate. |
| 80 | PromQL | Scrape interval > query window. | Query warns of missing samples. |
| 81 | Load | Cache cold start after deploy. | p99 and AS attempts spike visible. |
| 82 | Load | Open-loop arrivals saturate AS. | Queue/p99/errors include backlog. |
| 83 | Load | Closed-loop generator reduces load when slow. | Coordinated omission risk. |
| 84 | Load | Imbalanced region traffic. | Segmented p99 + traffic share. |
| 85 | Load | 99.9% hits mask remote slow tail. | Separate remote path p99 dashboard. |
| 86 | Load | Timeout lowered 500→50ms. | Availability loss not masked. |
| 87 | Load | Active/inactive token mix changes. | Annotate cohort composition. |
| 88 | Load | Critical route share increases. | Route-tier stratification. |
| 89 | Load | 1% trace sampling drops rare slow. | All-traffic histogram SLI still accurate. |
| 90 | Load | 100k RPS and many tags. | CPU/scrape/cardinality bounded. |
| 91 | Security | Token revoked after positive cache. | All RS nodes deny within SLO. |
| 92 | Security | Old active write after tombstone. | Fencing prevents resurrection. |
| 93 | Security | `exp` expired while cache entry exists. | Deny even on fast cache hit. |
| 94 | Security | AS outage, cache miss. | Fail closed, duration recorded. |
| 95 | Security | Membership removed, token active. | Freshness/revoke measured. |
| 96 | Security | AS Client secret leaked in trace. | Privacy regression detected. |
| 97 | Security | Full introspection PII into logs. | Data-minimization test fails. |
| 98 | E2E | Issue→verify→revoke→all nodes deny. | Revoke-to-deny SLO measured. |
| 99 | E2E | AS outage→recovery, mixed cache paths. | No fail-open/false negative cache. |
| 100 | E2E | Cache TTL lowers p99 yet breaks revoke SLO. | Deployment rejected by security gate. |

### 41.1. Unit, integration, and E2E

- **Unit:** Timer count/duration, fixed deadlines, label enums, fake Clock, calculations.
- **Integration:** Spring Boot registry + fake AS, Prometheus exposition, cache lookup, HTTP pool/failures.
- **Concurrency:** single-flight, cancellation, stale-write fencing.
- **Load/chaos:** open-loop, 429/503/timeout, cold starts, region failover.
- **E2E:** serving RS nodes, AS revocation, authenticated scrape, TLS/gateway.

### 41.2. Guarding against "achieving latency by dropping failed requests"

When an authn operation times out/fails closed, there is still one Timer sample up to the end point. Do not record 0 ms, do not drop samples on exceptions, and do not count twice.

### 41.3. Test denominators

`AS HTTP attempts`, `remote leaders`, `coalesced waiters`, and `protected requests` are distinct populations. Dashboards/SLIs must take denominators from the same population as the numerator.

## 42. Case study A — AS timeouts rise yet the p99 dashboard drops

### 42.1. Context

An RS records the Timer only in the `try` branch when introspection succeeds:

```java
try {
    Principal p = introspector.introspect(token);
    timer.record(System.nanoTime() - started, TimeUnit.NANOSECONDS);
    return p;
} catch (Exception e) {
    throw e; // No timer sample!
}
```

The AS starts timing out at 500 ms for 20% of traffic. 80% of attempts succeed in ~20 ms, and metrics only record 20 ms. The p99 dashboard stays pretty while users begin seeing 503/timeouts.

### 42.2. Where is the mistake?

Instrumentation **filters out failed attempts**. The histogram population is no longer all verification attempts, only completed successful attempts. Successful-only p99 does not show degradation.

### 42.3. Fix

- Record the Timer in `finally`/completion handlers, attaching `result=timeout`.
- Measure logical end-to-end duration and single HTTP attempt duration.
- Dashboard displays p99 for **all outcomes**, p99 for successful outcomes, timeout rate, and availability SLI.
- Regression test AS timeout, asserting `Timer.count==1` and elapsed ≈ overall deadline.

### 42.4. Lesson

**Failing to observe failure latency can make metrics "improve" right when the system is at its worst.**

## 43. Case study B — Averaging p99 across pods hides a slow region

### 43.1. Context

Pod A receives 99,000 requests, p99 = 15 ms. Pod B receives 1,000 requests, p99 = 700 ms. A dashboard computes:

```promql
avg(instance:oauth_authn:p99_5m)
```

The result 357.5 ms is the mean of two percentile numbers, **not the service-wide p99**. If traffic proportions flip, the dashboard figure does not change even though the global experience changes dramatically.

### 43.2. Root cause

Quantiles are not associative via averaging; pods have different request volumes and different distributions.

### 43.3. Fix

Use a classic histogram:

```promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(oauth_opaque_authn_duration_seconds_bucket[5m])
  )
)
```

Simultaneously view p99 per region and traffic shares so outlier populations are not masked. Do not use the mean of p99s for SLOs.

### 43.4. Lesson

**Percentiles must be computed over the merged sample distribution, not by combining separately computed percentile numbers.**

## 44. Case study C — Ignored pool wait gets the AS blamed

### 44.1. Context

The AS performs introspection in 12 ms. The RS has an HTTP connection pool of 10 slots; during peak hours many remote misses cause requests to wait for the pool for 300 ms.

```text
RS authn p99:    360 ms
AS handler p99:   12 ms
HTTP attempt p99: 15 ms (timer begins after pool acquire)
Pool wait p99:   320 ms
```

### 44.2. Mistake

If looking only at `AS handler p99`, the team concludes "the AS is normal so request latency is not from authn." If looking only at `http_client duration`, the team also misses the queue before acquire.

### 44.3. Fix

- Instrument pool wait, pending connections, and in-flight logical verifications.
- Measure the authn E2E boundary.
- Single-flight repeated tokens, bounded concurrency, and AS/pool capacity planning.
- Load test realistic open-loop bursts and cache miss mixes.
- Do not grow the connection pool infinitely if AS capacity cannot handle it.

### 44.4. Lesson

**RS-side queueing can be many times larger than AS processing time; metrics must have the proper boundaries.**

## 45. Case study D — A 60-second cache TTL yields 9 ms p99 yet slows revocation

### 45.1. Context

To reduce AS HTTP calls, the team increases the positive cache TTL from 2s to 60s. Authn p99 drops from 80ms to 9ms, but AS token revocations lack guaranteed push invalidation to every RS.

### 45.2. Impact

A revoked token can continue to be accepted on the RS cache up to the TTL, violating the 5s security requirement. Dashboards only show latency, with no revoke-to-deny probes.

### 45.3. Fix

- Revert to a configuration meeting the revocation SLO or implement trusted invalidation/epoch.
- `cacheNotAfter` clamped by exp/revoke budget; no sliding extension.
- Tombstone/version fencing prevents stale writes.
- Test across all serving nodes/regions with synthetic revoked tokens.
- Put effective revoke delay and unauthorized acceptance into the release gate alongside p99.

### 45.4. Lesson

**Do not optimize latency by extending a token's validity beyond the accepted revocation limit.**

## 46. Case study E — Circuit breaker returning errors in 1ms creates an illusion of good performance

### 46.1. Context

An AS outage drags on. The circuit breaker is OPEN; the RS cannot verify tokens and fails closed quickly in 1 ms. Authn p99 drops from 120 ms to 1 ms.

### 46.2. Why is it wrong to report "120× speedup"?

Most requests fail, and users get no successful business response. Fail-fast latency only reflects the time to deny, not time-to-success.

### 46.3. Fix

Monitor simultaneously:
- All-outcome authn p99 and result breakdown.
- `authn_unavailable_ratio`, API 503/5xx, and business success rate.
- Circuit breaker state, AS pool timeouts, and retries.
- Verified cache fallback policy if approved; no fail-open.
- Distinct latency and availability SLOs, along with security correctness.

### 46.4. Lesson

**Returning errors quickly is not completing work quickly.**

## 47. Case study F — High-cardinality token tags overload Prometheus

### 47.1. Context

A developer wants to find slow tokens and adds:

```java
Timer.builder("oauth.opaque.authn.duration")
    .tag("token", rawOpaqueAccessToken)
    .register(registry);
```

Each token becomes a separate series; scrape size grows, Prometheus and JVM memory saturate, and Bearer credentials are even leaked via the metrics endpoint/remote write.

### 47.2. Root cause

A token is a secret with very high cardinality. Using an HMAC digest as a tag still has high cardinality and creates a stable linkable identifier, so it is not a safe label solution either.

### 47.3. Fix

- Use `path`, `result`, `route_tier`, `as_alias`, and `region` from an allowlist.
- Do not tag user IDs, arbitrary tenant IDs, Client secrets, or raw tokens/digests.
- When needing to investigate a request, use a restricted trace/request ID, without putting credentials into traces.
- Limit cardinality, scrape size, and alert on `SeriesCreated`/meter count growth.
- Scan telemetry configuration and historical data per incident response if tokens were leaked.

### 47.4. Lesson

**Latency metrics must not build a collection and distribution system for Bearer secrets.**

## 48. Case study G — Missing 50ms histogram bucket renders the SLO query meaningless

### 48.1. Context

The SLO specifies 99% authn ≤50ms. The metric registry only exports buckets 25ms, 100ms, +Inf. The dashboard uses:

```promql
sum(rate(
  oauth_opaque_authn_duration_seconds_bucket{le="0.05"}[5m]
))
/
sum(rate(
  oauth_opaque_authn_duration_seconds_count[5m]
))
```

Because there is no `0.05` bucket, the query returns no-data. One dashboard turns no-data into zero and reports falsely.

### 48.2. Fix

- Configure the Micrometer SLO 50ms histogram bucket; verify actual `/actuator/prometheus`.
- Attach an independent no-series/scrape-health alert.
- Use `_count` and `le="0.05"` consistently.
- Add tests verifying histogram bucket labels before release.

### 48.3. Lesson

**A threshold SLO intended to be measured accurately with a classic histogram needs a bucket at the exact threshold.**

## 49. Case study H — Closed-loop load test misses the queueing tail

### 49.1. Context

A load tool has 100 virtual users, each waiting for the previous request to finish before sending the next. When the AS becomes congested, the generator automatically lowers its arrival rate, making peak queue intervals rarely observed.

### 49.2. Where is the mistake?

If production traffic arrives on an external schedule/bursts, a closed-loop benchmark fails to reproduce it; coordinated omission causes p99 to be interpreted overly optimistically.

### 49.3. Fix

- Use open-loop or an arrival-rate model matching production when stressing capacity.
- Measure client-side end-to-end latency, in-flight requests, timeouts, and queues too.
- Record accepted/rejected requests and the latency of failed calls.
- A/B benchmark with identical token reuse patterns, AS state, and route mix.
- Do not sacrifice revoke/freshness security constraints to reduce queues.

### 49.4. Lesson

**P99 is only meaningful when the observed samples reflect the real workload and genuinely slowed requests.**

## 50. Runbook: when authentication latency p99 rises

### Step 1 — Verify metric names and units

Check `/actuator/prometheus`/Prometheus TSDB to see if the meter is `_seconds`, whether `_bucket`/`_sum`/`_count` exist, and whether sampling windows and labels are correct. If queries changed after a deploy, do not rush to conclude a performance regression.

### Step 2 — Check traffic volume and telemetry health

Check `up`, scrape interval, missing pods, error/timeout counts, and total request rate. A p99 of 20 samples or zero samples is not as trustworthy as a p99 of 1 million samples.

### Step 3 — Distinguish successful latency from fail-fast

Authn unavailable rises while p99 drops? Possibly the circuit breaker is OPEN. Check `result` outcome segmentation, HTTP 503/401/403, and business success rate; do not claim improvement from failing fast.

### Step 4 — Compare E2E and authn

If API E2E p99 rises while authn p99 is normal, prioritize DB/business/serialization. If authn rises, proceed to AS, cache, pool, and policy.

### Step 5 — Separate L1, L2, remote, and coalesced

Check `auth_path` distribution and counts. Did miss share increase or did L2 latency rise? Are single-flight waiters slow? If there is a cold start, separate warmup and steady-state without excluding user-facing impact from the SLO.

### Step 6 — Check remote AS HTTP attempts

Inspect per-attempt p95/p99, AS HTTP 2xx/401/403/429/5xx, timeouts, and retry attempts. Recall that **AS 200 inactive differs from AS 401 caller credentials**.

### Step 7 — Check pool waiting and queues

If the AS handler is fast while RS authn is slow, measure pool-acquire p99, active/pending connections, executor scheduling, DNS/TLS handshakes, and proxies. Inspect saturation instead of merely increasing timeouts.

### Step 8 — Check overall deadlines and retries

How many HTTP attempts does one operation make, and what is the total backoff/timeout? Do attempts continue after client cancellation? Record logical operation time including retries.

### Step 9 — Check AS health and region routing

Check AS capacity, CPU, store latency, replica lag, routing to primary/failover, and cross-region RTT. Do not select an untrusted AS to reduce latency or accept stale-revocation replicas.

### Step 10 — Check caching safety constraints

Even if hit ratio drops, do not extend the positive cache past `exp`/revoke budget; check TTL, immutable deadlines, invalidation lag, tombstones, and current membership epoch. Security correctness is a release gate.

### Step 11 — Check authz policy latency

If AS p95 is unchanged while authn+authz rises, inspect IAM/tenant DB/object ACL/policy queries. Do not label all security overhead as "AS latency."

### Step 12 — Check abnormal Client traffic

Random-token spray, wrong audience/issuer, Client refresh storms, repeated 401s, upstream retries, or a high-cardinality token population can increase load. Limit abuse without failing open.

### Step 13 — Investigate sampled traces safely

Open traces of slow requests by request ID and inspect queue/AS/Redis spans. Do not copy raw tokens/Client secrets/tenant PII into tickets. Sampling may miss the p99 request, so metrics remain the primary statistics.

### Step 14 — Run synthetic probes

Test active/expired/revoked/wrong-audience tokens, AS outage fail-closed, fresh-only routes, and revoke-to-last-RS-deny. If a latency fix breaks validation, roll back.

### Step 15 — Reduce load in permitted ways

You may tune bounded concurrency, single-flight, connection reuse, retry budget, AS capacity, or cache lookup implementation. TTL/freshness changes require security review and must meet the revoke SLO.

### Step 16 — Verify after changes

Monitor the same SLI definitions, traffic mix, AS attempts/request, remote vs aggregate p99, 401/403/503, revocation delay, scrape health, and cardinality. Do not change bucket configs mid-comparison without noting it.

### Step 17 — Postmortem and regression additions

Document the slow critical path, missed boundaries, hypothesis/evidence, mitigation, affected tenant tiers, benchmark results, SLO/revoke compliance, owner, and added test matrix cases.

## 51. Checklist for designing, implementing, and reviewing latency metrics

### 51.1. Metric definitions and populations

1. Are the start/end points of authn latency defined?
2. Are protected request E2E and authn latency distinguished?
3. Are logical verification and individual AS HTTP attempts distinguished?
4. Are L1/L2/negative/coalesced/bypass cache paths separated?
5. Are pool acquire wait and HTTP attempts measured separately?
6. Is authorization policy latency measured if domain policy has I/O?
7. Does each Timer record exactly one observation per operation?
8. Are failed/timeout/cancelled operations recorded?
9. Do timeouts record exact elapsed time to deadline, not zero?
10. Is monotonic elapsed time used instead of wall-clock subtraction?
11. Are seconds/milliseconds units clearly stated and exporter-validated?
12. Do counters for AS attempts, leaders, waiters, and requests have clear populations?
13. Are retries/queueing/backoff included in logical duration?
14. Are overlapping duration spans not summed when decomposing?
15. Are zero/low-volume traffic cases tested so they do not falsely report healthy?

### 51.2. Histograms, PromQL, and SLOs

16. Do key Timers have histograms enabled properly for the version?
17. Does `/actuator/prometheus` actually expose `_bucket`/`_sum`/`_count`?
18. Is there a bucket at the exact SLO threshold (e.g., 50ms)?
19. Does `histogram_quantile` apply `rate` before aggregating `sum by(le,...)`?
20. Are per-instance p95/p99 values never averaged?
21. Are AS, cache, and business p99 values never summed into E2E p99?
22. Does mean use consistent `rate(_sum)/rate(_count)`?
23. Is percentile estimation not confused with exact threshold ratios?
24. Is there a sample-count/traffic gate on alerts?
25. Is there a separate no-data/scrape-health alert?
26. Are native vs classic histogram queries never mixed?
27. Are bucket configs compatible across pods/rollouts?
28. Are metric semantics/labels never changed silently?
29. Are p50/p95/p99 and slow fraction reported, not just average?
30. Are there separate SLOs by route risk tier when needed?

### 51.3. Caching, security, and availability

31. Is token `active=false` not treated as an AS HTTP transport failure?
32. Is AS HTTP 401 caller error not negative-cached as inactive?
33. Are AS 429/5xx/timeouts never turned into `active=false` or `active=true`?
34. Do cache hits always check exp/aud/issuer/tenant/revocation policy?
35. Is `CacheNotAfter` an immutable deadline not reset via promotion?
36. Do known revokes/tombstones win over cached active snapshots?
37. Are in-flight stale writes prevented via versioning/fencing?
38. Do fresh-only critical routes never use stale fallback?
39. Does cache TTL optimization not violate the revocation SLO?
40. Does the RS fail closed when AS is unavailable and cache misses?
41. Is DPoP/mTLS sender proof still checked per request if required?
42. Does the retry budget not exceed the overall deadline?
43. Do AS caller credential/TLS trust failures have separate alerts?
44. Does multi-region AS failover respect issuer/revocation consistency?
45. Are synthetic revoke-to-deny probes run across all serving RS nodes?

### 51.4. Performance operations and privacy

46. Do metrics contain no raw Bearer tokens or Client secrets?
47. Are HMAC token fingerprints not used as public labels?
48. Are `sub`, email, arbitrary tenant IDs, or document IDs never tagged?
49. Do route names use templates/tiers, not raw paths?
50. Are outcomes, issuer aliases, and error classes allowlisted?
51. Is there a budget for cardinality/scrape size/registry overhead?
52. Are trace baggage and HTTP client request bodies redacted?
53. Does trace sampling not replace full histogram SLIs?
54. Are there segmented dashboards for all/active/inactive/unavailable?
55. Are region/pod/as alias separated without losing aggregate semantics?
56. Are cold starts, connection pool/Redis latency, and retries measured?
57. Are open-loop/arrival-correct load tests used when needed?
58. Are controlled A/B benchmarks run with identical token mix/route mix?
59. Are there rollback gates for security correctness and availability?
60. Are runbook/alert owners defined and tested via game days?

### 51.5. PASS rule for latency dashboards

A dashboard is trustworthy only when it **simultaneously** answers:

- How many events are in the population/window?
- Which events failed/timed out/were cancelled?
- How is p99 aggregated from buckets, and in what unit?
- Is the bottleneck in cache, pool, AS, retries, or authorization?
- Did speeding up break scope, audience, expiration, or revocation constraints?
- Does instrumentation keep credentials safe and cardinality bounded?

## 52. Self-check questions and answers

**1. Why can opaque token authentication be slower than local JWT validation?**  
Because the RS typically needs AS introspection over the network on a cache miss; a signed JWT can be verified offline if the RS has the appropriate keys and config. However, both still have to enforce audience/scope/expiry/object authorization and carry their own security trade-offs.

**2. Is AS HTTP 200 `active=false` counted as an AS transport success or user authentication success?**  
It is an HTTP introspection transport/protocol success but a negative token-state result. No principal is created.

**3. Does RS receiving AS HTTP 401 when calling introspection mean the token was revoked?**  
No. The RS caller credentials or permissions may be wrong; there is no token-state result yet.

**4. Why are separate timers needed for logical verification and individual AS HTTP attempts?**  
A logical operation may include pool waits, retries, backoff, and multiple HTTP attempts. The last attempt's timer does not reflect total authn delay.

**5. Does a single-flight waiter count as an AS HTTP call?**  
No. It waits on a shared verification leader; it incurs request latency but does not create its own attempt.

**6. Should an L1 cache hit always be permitted immediately?**  
No. A verified snapshot must still respect exp, immutable deadline, revoke/issuer/aud/scope, current sender proof, and downstream authz policy.

**7. Can p99 percentiles be summed across stages?**  
No. Stage p99s do not add linearly into total p99; measure the total over the request population.

**8. Why not average p99 across pods?**  
Because percentiles do not aggregate by averaging, and traffic/distributions differ across pods. Histogram buckets must be merged properly.

**9. Which label does `histogram_quantile` keep for classic histograms?**  
Keep `le` in `sum by(...)`, e.g., `sum by(le,route_tier)(rate(..._bucket[5m]))`.

**10. In Prometheus, what unit do latency histograms typically use?**  
Seconds. 0.05 s = 50 ms; verify the exported metric and do not confuse with application logs.

**11. What does `_sum/_count` compute?**  
Mean duration over the same population/window; exact p95/p99 cannot be derived from sum/count alone.

**12. To know whether 99% of operations are ≤50ms, what do you measure with?**  
If the classic histogram has a `le="0.05"` bucket, divide that bucket's rate by `_count` rate with matching labels/window.

**13. What if the 50ms bucket does not exist?**  
You cannot query that exact threshold ratio using that bucket. Configure the right bucket; no-data must not be turned into healthy.

**14. Why is p99 from 25 samples not as reliable as p99 from 1 million samples?**  
Very few samples lie in the tail; percentile estimates have high variance. Include count, windows, and traffic gates.

**15. Is a timeout a latency observation?**  
Yes, as elapsed time up to failure/deadline; however, it is a censored completion time, so report the timeout rate separately. Do not exclude it from all-outcome duration metrics.

**16. Can an OPEN circuit breaker make p99 drop while the system gets worse?**  
Yes. Fast fail-closed errors lower latency while the unavailable rate rises and business success drops.

**17. Why not use a raw access token as a metric label?**  
It is a sensitive Bearer credential with high cardinality and can leak via telemetry; a keyed HMAC digest is still unsuitable as a public label.

**18. Should tenant ID be tagged on every metric?**  
No. Arbitrary tenants cause series explosion and privacy issues; use bounded tiers/regions, and restricted audits when truly needed.

**19. Can traces replace latency SLI metrics?**  
No. Traces are typically sampled and may miss rare p99s; full histograms are suited to measuring the SLI population, while traces help find root causes.

**20. Should pool wait be measured separately even when the AS handler is fast?**  
Yes. The RS can spend hundreds of ms waiting for a connection before the AS processes for 10ms.

**21. Why not use a 60s cache TTL just to lower p99?**  
If a revoked token can still be accepted up to the TTL, it breaks the revocation SLO. TTL must stay within the verified security budget or have guaranteed invalidation.

**22. What happens when the AS times out and the RS has no verified snapshot?**  
Fail closed; do not fabricate an active principal, even if the latency SLO is impacted.

**23. Can L1→L2 or L2→L1 cache promotion reset the TTL?**  
No. The absolute deadline must be preserved; promotion must not make a token live longer than its verified validity.

**24. Why can AS attempts/request be `<1`?**  
Because many protected requests use the cache or wait on single-flight without sending their own AS HTTP attempt.

**25. Why are remote verification leaders and HTTP attempts unequal?**  
Retries can cause multiple attempts for one leader; circuit breakers/cancellations can result in zero HTTP attempts.

**26. Why can a closed-loop load test report a falsely pretty p99?**  
The load generator stops sending requests when the server slows down, omitting arrivals that would have queued; this is called coordinated omission under workload assumptions.

**27. When a rollout restarts pods, why can latency rise?**  
Cold L1/L2 caches, TLS connection setup, AS call stampede, and Redis/pool saturation. Use segmented cold/warm metrics and annotations.

**28. When authn p99 rises yet AS handler p99 does not, what do you check?**  
Pool wait, client network/DNS/TLS, local cache contention, retries, authz policy, and executor scheduling.

**29. Does a good metric prove authentication is secure?**  
No. You must have security tests/probes for issuer/audience, scope, exp, revoke, sender proof, and tenant/object policy.

**30. What is the core rule of Latency Metrics for opaque tokens?**  
**Measure the right population, timestamps, and failures; compute percentiles properly from distributions; optimize latency without breaking token validity, revocation, and privacy constraints.**

## 53. Hands-on labs by level

### 53.1. Lab A — Timer for a single verification request

Using Spring Boot + Micrometer `SimpleMeterRegistry`, implement `OpaqueLatencyMetrics`. A fake verified principal through `verifyOpaqueToken` must record count=1, duration>0; test that `KnownInactiveToken` exception still yields count=1.

**Output:** Unit tests proving `Timer.Sample` is stopped exactly once and bounded `result` enums.

### 53.2. Lab B — Histograms and Prometheus exposition

Configure `management.metrics.distribution.slo` for 5, 10, 25, 50, 100, 250ms. Register Timers, generate synthetic durations, scrape `/actuator/prometheus`, and confirm `_bucket{le="0.05"}`, `_sum`, `_count`.

**Output:** Histogram bucket contract test and milliseconds→seconds conversion.

### 53.3. Lab C — PromQL p95/p99 aggregated across pods

Create two synthetic histogram groups with different volumes; compare `avg(per_pod_p99)` with `histogram_quantile(0.99,sum by(le)(rate(bucket)))`. Explain why only the second properly estimates the global distribution.

**Output:** Recording/query rule using rate before sum, keeping `le`.

### 53.4. Lab D — Timeout latency is recorded

Fake AS returns HTTP 200 active=true in 20ms, then read timeout at 500ms. Assert `as.attempt.duration{outcome=timeout}` has an observation around 500ms and `authn.duration{result=unavailable}` has the right duration; never 0/missing.

**Output:** All-outcome latency integration test.

### 53.5. Lab E — Separating L1, L2, and remote

Create test cache L1 hit (1ms), L2 hit (5ms), remote leader (50ms), single-flight waiter (45ms). Verify Timer count/path and corresponding AS attempts; **a coalesced waiter is not a cache hit**.

**Output:** Timing table by paths and coherent counters.

### 53.6. Lab F — Pool wait + retry amplification

Mock a client pool with only one connection and generate 10 concurrent cache misses. Measure pool wait, attempt duration, logical verification, and AS attempts/leader; test an overall deadline of 200ms.

**Output:** Queue p99 growth and no unbounded retries.

### 53.7. Lab G — Revocation SLO vs TTL

Benchmark TTL 0s, 2s, 5s, 60s with the same token popularity. Measure p99 and AS calls while revoking synthetic token T and polling all RS nodes. Reject any config failing the revoke-to-last-deny SLO.

**Output:** Pareto table of latency/AS capacity/revocation correctness.

### 53.8. Lab H — Fast failure causing a latency illusion

Force circuit breaker OPEN, failing closed after 1ms on 80% of traffic. Compare all-outcome p99, successful-only p99, unavailable rate, and business success rate.

**Output:** Dashboard that does not conclude "improved" when success rate collapses.

### 53.9. Lab I — Low-cardinality labels

Generate 100,000 synthetic token values and instrument metrics. Assert registry meter cardinality stays bounded by enums; do not use raw tokens, HMAC digests, arbitrary tenant IDs, or URI paths as labels.

**Output:** Cardinality security test and registry count budget.

### 53.10. Lab J — Censored timeouts and histogram buckets

Generate successful samples at 10/20ms and timeouts at 500ms. Compare successful-only p99 with all-outcome p99, timeout ratio, and threshold SLO ≤50ms; explain the meaning of censored samples.

**Output:** Report with denominators that do not filter out timeouts.

### 53.11. Lab K — Cold start / open-loop load

Start an RS with empty L1 and rate-limited AS, generating open-loop synthetic arrivals. Measure warming, cache stampede, queues, 429s, errors, and p99 by path. Compare with a closed-loop generator and state the differences.

**Output:** Load report with arrival model, sample counts, and AS attempts.

### 53.12. Lab L — Dashboard & incident game day

Build a dashboard with authn p95/p99, AS HTTP attempt p99, pool wait, cache hits/misses, unavailable, `revoke_delay`, and synthetic probe status. Simulate AS timeout, Client secret rotation, Redis outage, and revoked-token stale cache, then execute the 17-step runbook.

**Output:** Dashboard + incident checklist proving performance and security guardrails simultaneously.

## 54. References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): AS returns `active` status, metadata, caller authentication, and caching/privileged context.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer usage/error semantics `invalid_token`/`insufficient_scope`.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): AS/RS/Client, scopes, grant model.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation and propagation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource restrictions.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): differences between JWT/JWK verification and opaque access tokens.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): modernizing OAuth security, sender constraints, and token leakage risks.
- [RFC 8705 — OAuth 2.0 Mutual-TLS](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound access tokens and mTLS caller auth.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): sender proof, `jti` replay, per-request verification.
- [Micrometer Reference — Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html): meters, timers, distribution statistics, histograms, and naming.
- [Micrometer Reference — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): Timer recording and durations.
- [Micrometer Reference — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): percentile histograms and service-level objective buckets.
- [Spring Boot Reference — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): MetricRegistry, Timers, distribution properties, and exporters.
- [Spring Security Reference — Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): RS introspection and custom validation.
- [Prometheus Documentation — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): classic histograms, summaries, and aggregation caveats.
- [Prometheus Documentation — Querying Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `histogram_quantile`, `rate`, `clamp_min`, and histogram querying.
- [Prometheus Documentation — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, alert conditions, and labels.
- [OpenTelemetry Documentation — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): spans, trace linking, and context propagation.
- [OpenTelemetry Documentation — Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/): metric aggregation and telemetry signals.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): avoiding secrets/PII in logs/traces.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): authz correctness/least privilege.

**Implementation note:** The metric names, SLO targets, cache TTLs, Spring Boot/Micrometer configurations, and Java snippets in this lesson are **illustrative academic models**, not benchmark results or code run on a repository. Cross-check exact versions and verify Prometheus exposition/naming/buckets on the real system; audit privacy, security, and load impact before enabling broadly.

## 55. Conclusion: Latency metrics are meaningful only when they do not distort safety

A trustworthy **opaque OAuth 2.0 access token** observability program must simultaneously ensure:

1. **Measure the right boundaries:** from request authentication to verified outcome, separating L1/L2 caches, logical verification, coalesced waiters, pool queues, HTTP attempts, retries, and authorization policies.
2. **Keep the full population:** active/inactive, denied, timeouts, AS 429/5xx, and cancellations are all recorded per boundary; do not count only successful AS calls.
3. **Compute distributions properly:** Prometheus classic histograms with `rate` and `sum by(le,...)`, no averaging pod percentiles, no summing per-stage p99s; threshold SLIs have exact buckets.
4. **Set SLOs with context:** p50/p95/p99, sample counts, availability, and revoke-to-deny SLO by route risk tier; do not judge cache misses via hit-heavy overall p99.
5. **Find root causes via instrumentation:** pool wait, AS handler, remote client, Redis, retries, cold start, and region are clearly distinguished; sampled traces help diagnose tail requests.
6. **Protect authorization properly:** a fast cache hit does not replace checking issuer, audience, scope, expiration, revocation, tenant/object ACLs, or DPoP/mTLS sender proof; an AS outage still fails closed.
7. **Keep data private:** do not log/tag raw Bearer tokens, RS Client secrets, arbitrary user/tenant IDs, or full introspection responses; cap metric cardinality and protect endpoints.
8. **Test with fault injection:** AS timeouts, caller HTTP 401, negative inactive, queue saturation, stale cache writes, revoked-token probes, cold starts, and open-loop load generators.

**A pretty p99 dashboard is valuable only when measured over the right request set, without dropping failures, and never "bought" by accepting opaque tokens with the wrong audience, past expiration, or already revoked.**
