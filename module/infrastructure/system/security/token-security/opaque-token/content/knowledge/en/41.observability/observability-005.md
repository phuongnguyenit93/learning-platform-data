# Timeout Metrics

**Timeout metrics** in an OAuth 2.0 **opaque access token** architecture are a system of indicators showing **when, where, how frequently, and with what impact** a Resource Server (RS) fails to receive a token verification result from the Authorization Server (AS) within the allowed time. The goal is not merely to count a `SocketTimeoutException`: it is necessary to separate connection timeout, read timeout, connection pool acquisition timeout, overall call deadline exceeded, and post-retry timeout, while distinguishing them from **AS returning `active:false`**, AS authentication errors, protocol errors, and tokens rejected by audience/scope.

This lesson belongs to the **Observability** chapter, **Timeout Metrics** topic, of the **`SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`** module. Within the module scope, learners need to understand how opaque tokens differ from JWTs, how the RS verifies tokens via **RFC 7662 introspection**, as well as managing scope, audience, expiration, revocation, caching, and fault tolerance to design secure systems. Timeout metrics connect those concerns to **operational reliability**: an AS outage must not turn into a false `active:true`, and a "0 timeout" dashboard must not hide the fact that the application is no longer sending introspection requests because a circuit breaker is open.

> **Security invariant:** **Timeout = unknown verification state**, neither an active token nor proof of an inactive token. When there is no **valid, non-expired verified cache entry** permitted by policy, the RS must **fail closed**: do not create an authenticated principal or add `SCOPE_...`. Metrics and traces must only be used for observation, not to alter authorization decisions; **do not record raw tokens, client secrets, introspection request bodies, or personal data in labels/logs/spans**.

The examples mainly use Spring Security Servlet Resource Server, `OpaqueTokenIntrospector`, Micrometer, Prometheus, and OpenTelemetry. Metric names, SLO levels, timeout budgets, and illustrative code are **proposed designs**, not default metric names that Spring Security always emits automatically. Check your Spring Security/Boot/Micrometer versions and AS adapter before applying. The experimental numbers are **explicitly stated assumptions**, not general configuration recommendations for every system.

## 1. Learning Objectives

After this lesson, you can:

1. Interpret the role of timeout in the **Bearer extraction → introspection → authentication → scope/ACL authorization** chain.
2. Distinguish `connect_timeout`, `read_timeout`, `pool_acquire_timeout`, `overall_deadline_exceeded`, and timeouts caused by an upstream gateway.
3. Distinguish **verified inactive** from **unable to verify** due to AS 401/5xx/429, network, or JSON errors.
4. Design metrics at three levels: **logical token verification**, **remote introspection attempt**, and **protected HTTP request**.
5. Define the right numerator/denominator for timeout ratios, especially when caching and retries exist.
6. Use Micrometer `Counter` and `Timer`/histogram; write PromQL for rate, increase, and latency percentiles.
7. Set bounded-cardinality labels that do not contain Bearer tokens, PII, or unbounded tenant IDs.
8. Attach instrumentation at the right `OpaqueTokenIntrospector` or HTTP transport layer without altering authentication results.
9. Analyze **cache hits masking outages**, circuit breaker open, bulkhead rejection, retry amplification, and revocation lag.
10. Design SLIs/SLOs and alerts based on both ratio **and** volume, avoiding false alarms in low-traffic systems.
11. Build dashboards, trace correlation, runbooks, and verifiable fault-injection tests.
12. Accurately evaluate what "reduced timeouts" can and **cannot** prove about authentication security.

## 2. Context: Why Are Opaque Tokens Sensitive to AS Latency?

Unlike a JWT access token with a valid signature and a profile that allows local verification, where an RS can verify `iss`, `aud`, `exp`, signature, and claims without asking the AS on every request, an **opaque token does not self-provide verifiable claims to the RS from the token string**, so the RS typically needs to call **AS introspection (RFC 7662)** or use a **verified and non-expired** introspection result.

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.com
Authorization: Bearer <opaque-token>
```

The RS, in the case of a cache miss, sends:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-resource-server-credential>
Content-Type: application/x-www-form-urlencoded

token=<opaque-token>
```

The AS may return:

```json
{
  "active": true,
  "sub": "user-842",
  "client_id": "web-bff",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1956528000
}
```

In a real contract, `aud` and `exp` may be optional in RFC 7662; if the RS requires them, there must be a corresponding AS–RS contract and validation. When the AS returns `active:false`, the token is considered **not effective for the caller/resource context**; one does not necessarily know whether it was revoked, expired, or does not exist.

### What Needs to Be Measured

If an RS call to the AS takes 600 ms and the verification deadline is only 300 ms, the request has **failed to verify the token within the allowed budget**. That is a **timeout/unknown**, which cannot be turned into a 401 for "expired token" with evidence, much less let through to "reduce errors".

## 3. Request Chain Diagram and Where Metrics Are Emitted

```mermaid
flowchart TD
    C["Client sends opaque Bearer"] --> F["RS Bearer authentication filter"]
    F --> L["Logical token verification"]
    L --> CACHE{"Verified introspection cache hit?"}
    CACHE -- "Yes, within TTL and policy" --> V["Issuer / audience / scope / tenant validation"]
    CACHE -- "No" --> CALL["Remote introspection attempt(s)"]
    CALL --> AS["Trusted AS /introspect"]
    AS --> OUT{"Protocol outcome"}
    OUT -- "active:true" --> V
    OUT -- "active:false" --> DENY["Reject credential"]
    OUT -- "timeout, 5xx, 401 caller auth, invalid response" --> UNKNOWN["Unknown; fail closed"]
    CALL --> REM["Remote attempt count + duration histogram"]
    L --> CHECK["Logical checks / cache hit or miss"]
    F --> REQ["HTTP request result + end-to-end latency"]
    V --> AUTHZ["Scope, audience, tenant, ACL"]
    AUTHZ -- "Allowed" --> OK["Process request"]
    AUTHZ -- "Denied" --> DENY
    UNKNOWN --> DEP["Dependency error; no principal"]
```

**Three observation levels cannot be conflated**:

1. **Remote attempt**: each actual outbound HTTP introspection call, including retries. Used to evaluate the AS/network.
2. **Logical verification**: an RS request needing to verify the state of a token, which may be a cache hit, call the AS once, or retry multiple times. Used to evaluate the authentication experience.
3. **Protected request**: an external HTTP request; it may have no Bearer token, or be blocked earlier by a gateway, or perform multiple internal verifications. Used to evaluate end-user/API impact.

A `timeout_total` metric that does not state whether it counts **attempt**, **logical check**, or **request** easily causes misreporting.

## 4. Timeout Types That Must Be Distinguished

| Stage | Meaning | Typical Signs | What Must Not Be Inferred |
|---|---|---|---|
| `pool_acquire_timeout` | Failed to acquire a connection from the HTTP client pool within the limit | Pool exhausted, large pending queue | Does not prove the AS is slow |
| `dns_timeout` / name resolution | Failed to resolve the endpoint before the deadline | DNS outage, resolver stalls | Does not prove the token is invalid |
| `connect_timeout` | TCP connection was not established within the limit | Network ACL, route, endpoint down | Does not prove the AS returned `active:false` |
| `tls_handshake_timeout` | TLS handshake did not complete within the limit | Cert/path/handshake stalls | Does not prove user credentials are wrong |
| `write_timeout` | Failed to send the request fast enough | Socket/backpressure, payload, network | Must not blindly retry if the deadline has expired |
| `read_timeout` / response timeout | Request was sent, but waiting for bytes/response took too long | AS overload, network lag, proxy buffering | Does not prove the AS has not processed the request |
| `overall_deadline_exceeded` | Total operation time exceeded the deadline (including pool/DNS/TLS/retries) | Client-side time budget | Not necessarily a read timeout |
| `gateway_timeout` | Proxy/gateway terminated the request to the RS or AS (possibly HTTP 504) | Edge/upstream policy | Need to verify which hop emitted the 504 |
| `retry_budget_exhausted` | No retry/deadline budget remaining | Multiple attempts | Not a separate network timeout |

**Stage names depend on the HTTP client library and runtime**. Some transports only expose `SocketTimeoutException` or generic `ResourceAccessException`, **which is not enough to prove exactly connect vs. read**. When you only know "the operation timed out", record `timeout_stage="unknown"`. **Do not parse `exception.getMessage()` to assign a stage**.

### 504 Does Not Equal 401

If the AS gateway returns `504 Gateway Timeout`, the RS **has not verified the token**, so the token must not be treated as inactive. If a **client-facing gateway** returns 504 because the RS is slow, the timeout metric at the gateway differs from the outbound introspection metric at the RS. Both should be measured, but not summed together into "number of invalid tokens".

## 5. Semantically Accurate Introspection Outcome Classification

| RS→AS Result | What Evidence Exists? | Internal Outcome | Increment Timeout Metric? |
|---|---|---|---|
| AS 200 `active:true`, valid metadata | Token is active in the verified context | `verified_active` | No |
| AS 200 `active:false` | Token is inactive/not available to caller context | `verified_inactive` | No |
| AS 200 active true but wrong `aud` | Token is not intended for this RS | `policy_rejected` | No |
| AS 401 due to wrong RS credential | AS rejected the introspection caller | `as_client_auth_error` | No |
| AS 429 | Rate limit/throttling | `as_rate_limited` | No, unless the call also timed out |
| AS 5xx | AS server failure | `as_server_error` | No, unless an actual timeout occurred |
| TCP connect timeout | No introspection result | `timeout_connect` | Yes |
| Read timeout | No complete trustworthy response | `timeout_read` | Yes |
| Pool acquire deadline exceeded | Failed to call AS successfully | `timeout_pool` | Yes |
| Overall operation deadline | No conclusion within budget | `timeout_total` | Yes |
| AS 200 JSON `active:"true"` string | Protocol/schema invalid | `as_protocol_error` | No |
| Circuit breaker open before outbound | No AS request sent | `circuit_open` | **Not a remote timeout** |
| Bulkhead reject before outbound | No AS request sent | `bulkhead_rejected` | **Not a remote timeout** |
| Non-expired cache hit, verified metadata | Token state was previously verified per TTL/policy | `cache_hit_verified` | No remote attempt |

**Do not set `outcome="invalid_token"` for an AS timeout**. The HTTP status returned to the client may depend on Spring Security/custom handlers; internal metrics must preserve **the truth**: verified inactive is different from unknown dependency.

### One Outcome May Have Multiple Technical Causes

If a wrapper only looks at `BadOpaqueTokenException`, it may know **token rejected**, but not whether the rejection came from the AS's `active:false` or from the audience validator. If true separation is needed, instrument at the adapter layer that has the AS's **typed response** and the **separate** policy layer, rather than inferring from an under-informative exception class.

## 6. Defining Three Denominators: Do Not Divide Wrong

For a measurement window \(\Delta t\):

- \(N_L\): number of logical verification checks started by the RS.
- \(N_R\): number of **remote introspection attempts actually initiated** (including retries).
- \(N_H\): number of protected HTTP requests arriving at the RS.
- \(N_{TO,R}\): number of remote attempts ending in a timeout.
- \(N_{TO,L}\): number of logical checks that ultimately could not be verified due to timeout/deadline (with no valid fallback).
- \(N_{FAIL,H}\): number of protected requests that failed **because** the token could not be verified, after classification.

**Remote-attempt timeout rate:**

\[
R_{TO,R} = \frac{N_{TO,R}}{N_R}
\]

**Logical-check timeout impact rate:**

\[
R_{TO,L} = \frac{N_{TO,L}}{N_L}
\]

**End-user authentication dependency failure rate:**

\[
R_{AUTH,H} = \frac{N_{FAIL,H}}{N_H}
\]

These are **three different questions**. If an RS has 95% cache hits, a 20% remote-attempt timeout rate may still affect only a few HTTP requests in the short term; **however, expiring cache TTLs can cause errors to spike**. If a logical check retries three times and all time out, `N_TO,R=3` but `N_TO,L=1`.

### Concrete Calculation Example

In 5 minutes there are:

```text
Protected HTTP requests                     N_H = 10,000
Logical verifications                       N_L = 9,000
Verified cache hits                          8,100
Remote attempts (includes 2 retries)          902
Remote attempt timeouts                        92
Logical checks final failure due to timeout   90
HTTP requests failed due to that cause         90
```

Ratios:

- `Remote-attempt timeout rate = 92 / 902 ≈ 10.2%`.
- `Logical-check timeout impact = 90 / 9,000 = 1%`.
- `HTTP timeout impact = 90 / 10,000 = 0.9%`.

**These are illustrative numbers**; you must ensure metrics count at the same point in time/window and accurately per event. Do not sum the ratios or divide the attempts numerator by the logical checks denominator.

## 7. Proposed Metrics Catalog

Below are **team-designed Micrometer instrument names**, not default framework names. When the exporter is Prometheus, dots are typically normalized to underscores, Counters have `_total`, and Timers use seconds/buckets.

| Micrometer Instrument | Type | Unit | Purpose |
|---|---|---|---|
| `oauth.introspection.remote.attempts` | Counter | attempts | Each outbound attempt, with `outcome` |
| `oauth.introspection.remote.duration` | Timer/histogram | seconds on Prometheus | Latency of each remote attempt |
| `oauth.introspection.logical.checks` | Counter | checks | Each time the RS needs to verify a token, with final outcome |
| `oauth.introspection.cache.lookups` | Counter | lookups | `hit`/`miss`/`expired` |
| `oauth.introspection.cache.entries` | Gauge | entries | Number of cache entries; depends on cache implementation |
| `oauth.introspection.circuit.state` | Gauge | 0/1 or state-coded | Circuit open/half-open/closed per contract |
| `oauth.introspection.bulkhead.rejected` | Counter | rejections | Not permitted to send outbound |
| `oauth.introspection.retry.attempts` | Counter | retries | Actual retries initiated |
| `oauth.introspection.inflight` | Gauge | attempts | In-flight AS calls |
| `oauth.authn.decisions` | Counter | decisions | RS accept/reject/unknown verification |
| `oauth.authn.dependency.latency` | Timer | seconds | End-to-end authn decision (cache+network+retry) |
| `oauth.resource.requests` | Counter/HTTP server metric | requests | User-facing RS requests by outcome |
| `oauth.revocation.enforcement.delay` | Timer/measurement | seconds | Delay to observe revocation across multiple RSs, requires test/control |
| `oauth.introspection.response.validation.failures` | Counter | failures | Active/schema/audience/issuer contract failures |

**Practical choice:** Some metrics can leverage `http.server.requests`, HTTP client observations, `resilience4j.*`, or Micrometer/Spring Boot cache metrics. **Do not double-instrument** one event under two names and then add both.

### Why Not Just Use HTTP Client 5xx Metrics?

Timeouts can occur **before an HTTP response** and have no status code; HTTP client observations may use `status="IO_ERROR"` or `exception=...` depending on instrumentation. An additional **typed introspection outcome** helps distinguish AS protocol, invalid token, and unknown dependency.

## 8. Label Design: Low Cardinality and No Token Exposure

Labels are relatively safe when they are within an allowlist:

| Label | Example | Condition |
|---|---|---|
| `rs` | `orders-api`, `billing-api` | Trusted values, bounded count |
| `as_profile` | `main-as`, `tenant-enterprise-class` | Logical ID managed by server config |
| `operation` | `introspection` | Fixed enum |
| `outcome` | `verified_active`, `verified_inactive`, `timeout`, `error` | Enum/known taxonomy |
| `timeout_stage` | `connect`, `read`, `pool`, `overall`, `unknown` | Bounded enum |
| `cache_result` | `hit`, `miss`, `expired` | Bounded enum |
| `region` | `ap-southeast-1` | Actual deployment regions only |
| `deployment` | `blue`, `green` | Permitted by service discovery/config |

**Do not use as labels:**

- `token` or full token fingerprint/HMAC.
- `sub`, email, phone, username.
- Raw `client_id` if there are millions of third-party clients; use **client class** if needed.
- Unbounded `tenant_id` if there are hundreds of thousands of tenants; use tenant tier/profile or restricted audit.
- Full `aud` URL containing tenant/user-specific resources.
- `introspection_uri` containing unbounded host/path or query/credentials.
- `exception.getMessage()`, full request URL, `Authorization`.
- `request_id`/`trace_id` in metric tags (cardinality is nearly 1:1 with requests).

### Calculate Cardinality Before Deployment

Suppose 5 RS × 4 AS profiles × 3 regions × 8 outcomes × 5 stages:

\[
5 \times 4 \times 3 \times 8 \times 5 = 2{,}400
\]

That is **2,400 potential combinations for just a single metric**; a histogram also has multiple buckets per combination. Avoid attaching every dimension at once. Labels that do not apply to a metric should be **removed**; do not use an unbounded `tenant_id` tag just because it is "very useful for debugging".

**Micrometer `MeterFilter` and governance** can whitelist/deny unusual tags; this is defense in depth, not a replacement for code review.

## 9. Prometheus: Consistent Naming and Units

Suppose the application uses Micrometer:

```java
Counter.builder("oauth.introspection.remote.attempts")
    .tag("rs", "orders-api")
    .tag("as_profile", "main-as")
    .tag("outcome", "timeout")
    .register(registry)
    .increment();
```

The Prometheus exporter typically exposes the metric:

```text
oauth_introspection_remote_attempts_total{
  rs="orders-api",
  as_profile="main-as",
  outcome="timeout"
} 12.0
```

With Micrometer `Timer.builder("oauth.introspection.remote.duration")`, the exporter may create `oauth_introspection_remote_duration_seconds_count` and `_sum`; `_bucket` only appears when **histogram buckets are configured** (for example, appropriate `publishPercentileHistogram`/SLO boundaries). Do not pretend `histogram_quantile` works just because a Timer exists.

### Units

- Timeout counter: **occurrence count**, not milliseconds.
- Duration histogram: Prometheus conventionally uses **seconds**.
- Pool pending gauge: number of waiting requests.
- Circuit state: boolean/state, not request count.
- `exp`: Unix epoch **seconds** per the OAuth contract; do not confuse with millis.
- Counter is cumulative; dashboards typically use `rate()`/`increase()` over a window, rather than plotting the cumulative total directly as a "rate".

### Name Metrics by Semantics

A metric named `timeout_total` is not enough. Names with `remote.attempts`, `logical.checks`, and `outcome` are better because readers know **what object is being counted**. If your system already has another naming standard, use your organization's standard; most importantly, **unambiguous definitions and stable labels**.

## 10. PromQL: Remote Timeout Ratio with the Right Denominator

Suppose all remote attempts increment the counter `oauth_introspection_remote_attempts_total` and are tagged with an outcome in the allowlist.

**Remote timeout attempts per second:**

```promql
sum by (rs, as_profile) (
  rate(oauth_introspection_remote_attempts_total{
    outcome="timeout"
  }[5m])
)
```

**Total remote attempts per second:**

```promql
sum by (rs, as_profile) (
  rate(oauth_introspection_remote_attempts_total[5m])
)
```

**Proportional remote timeout rate**, shown only when there is sufficient traffic:

```promql
sum by (rs, as_profile) (
  rate(oauth_introspection_remote_attempts_total{
    outcome="timeout"
  }[5m])
)
/
sum by (rs, as_profile) (
  rate(oauth_introspection_remote_attempts_total[5m])
)
```

If the metric has no `outcome="timeout"` series when no timeout has ever occurred, the numerator may be **absent**, not necessarily zero. For production dashboards, you need a **recording rule/zero-series strategy and volume gating**. Do not blindly use `or vector(0)` causing RS/AS series with different labels to disappear or mismatch series.

**Count timed-out attempts over 10 minutes:**

```promql
sum by (rs, as_profile) (
  increase(oauth_introspection_remote_attempts_total{
    outcome="timeout"
  }[10m])
)
```

`increase` may return non-integer values due to Prometheus extrapolation; use it to measure trends/windows, not as an exact database audit count.

## 11. PromQL: Logical Failures and HTTP Impact

A logical verification may retry 3 times; you need to count **one final outcome** per logical check, not count 3 times.

Suppose:

```text
oauth_introspection_logical_checks_total{
  rs="orders-api",
  outcome="verified_active"
}
oauth_introspection_logical_checks_total{
  rs="orders-api",
  outcome="verified_inactive"
}
oauth_introspection_logical_checks_total{
  rs="orders-api",
  outcome="unknown_timeout"
}
oauth_introspection_logical_checks_total{
  rs="orders-api",
  outcome="unknown_as_error"
}
```

**Logical-check timeout impact ratio:**

```promql
sum by (rs) (
  rate(oauth_introspection_logical_checks_total{
    outcome="unknown_timeout"
  }[5m])
)
/
sum by (rs) (
  rate(oauth_introspection_logical_checks_total[5m])
)
```

**Protected HTTP request impact** requires a metric at the HTTP layer, such as `oauth_authn_decisions_total` by `cause="introspection_timeout"`; do not infer all HTTP 401s are timeouts:

```promql
sum by (rs) (
  rate(oauth_authn_decisions_total{
    cause="introspection_timeout"
  }[5m])
)
/
sum by (rs) (
  rate(oauth_resource_requests_total[5m])
)
```

**Note on cardinality and counting semantics:** If `oauth_authn_decisions_total` counts once per logical check while `oauth_resource_requests_total` counts HTTP requests, that **is not a valid request impact ratio** when one request performs multiple checks. To get HTTP impact, you must instrument **a counter for the outcome of the HTTP request itself** or use user-facing HTTP request metrics with a trusted low-cardinality cause.

## 12. Histograms/Percentiles: Timeout Metrics Are Not Only Counters

A Counter answers "how many attempts timed out?"; a Timer/histogram answers "how fast or slow is remote introspection before hitting the deadline?".

### Histogram Principles

- Record the duration of **every outbound attempt**, including failures/timeouts, with an outcome tag for analysis.
- Choose buckets suited to the SLO/timeout budget; hundreds of buckets are not necessarily needed.
- Publish server-side histograms so Prometheus has `_bucket`.
- `p95/p99` percentiles should be calculated from aggregated histograms when comparing across multiple pods, **do not average per-pod p95s**.
- Also measure **end-to-end logical validation latency**, including cache lookup, retries, and policy parsing, when a user-facing SLI is needed.
- Measure duration using a **monotonic clock** like `System.nanoTime()`, do not subtract wall-clock timestamps except for recording event times.

Example p95 remote latency:

```promql
histogram_quantile(
  0.95,
  sum by (le, rs, as_profile) (
    rate(oauth_introspection_remote_duration_seconds_bucket[5m])
  )
)
```

Example average latency:

```promql
sum by (rs, as_profile) (
  rate(oauth_introspection_remote_duration_seconds_sum[5m])
)
/
sum by (rs, as_profile) (
  rate(oauth_introspection_remote_duration_seconds_count[5m])
)
```

**Important point:** If the histogram includes timed-out requests, p95 may rise due to deadline truncation; if only successes are recorded, p95 **does not reflect** the longest waits. You should clearly declare the scope: all attempts, successful only, or timeouts separately.

## 13. Timeout Budget: A Deadline Can Be Spent Multiple Times

**Hypothetical example**, not a general recommendation:

```text
HTTP API total latency budget                 1000 ms
Business/domain work budget                    350 ms
OAuth authn total budget                       400 ms
Safety margin / serialization                   250 ms

Authn budget:
  pool acquire                                   40 ms
  connect + TLS                                 100 ms
  AS read                                       200 ms
  parse/validate                                 20 ms
  reserved margin                                40 ms
```

If the client has `readTimeout=500ms` and the application retries **3 times**, total AS wait may already exceed 1500ms, **not fitting** `authn budget=400ms`.

### Deadline Design

1. Determine the user-facing request deadline from the gateway/RS.
2. Allocate the remaining budget to authn, including pool/DNS/TLS/read/retry.
3. Choose per-attempt timeouts and an **overall deadline**, not just read timeout.
4. Retry at most within the remaining time; use backoff/jitter when appropriate.
5. Do not retry AS `active:false` as a transient dependency error.
6. Do not retry AS HTTP 401 infinitely due to wrong RS credentials; require alerting/operator fix.
7. When the deadline is exceeded, **no principal** (except a verified cache entry still within TTL per policy).
8. Instrument `deadline_exceeded` separately if distinguishable from the timeout adapter.
9. Measure user-facing p95/p99 to see if the authn budget causes API SLA violations.
10. Do not weaken security validation on your own to meet latency targets.

**Timeout does not replace the token's `exp`.** `exp` determines how long the token remains valid; timeout/deadline determines how long the RS waits for the AS to return its state.

## 14. Caching Can Mask an AS Outage or Cause Sudden Timeout Spikes

With opaque tokens, an RS may cache RFC 7662 results for a security-approved TTL. When the cache hit ratio is high, the **remote timeout ratio** does not fully reflect user impact at any given moment.

```text
Minute 00:
  95% introspection cache hit
  AS remote timeout rises from 0% to 70%
  User-facing auth failure still 3.5%

Minute 05:
  Many positive cache entries expire
  Cache miss volume grows
  AS remote timeout remains 70%
  User-facing auth failure now 45%
```

**This is an illustrative timeline**, not an exact numerical calculation model. A dashboard needs **cache hit ratio, hit freshness, remote attempt rate, logical outcome, and HTTP impact together**.

### Cache Metrics to Know

| Indicator | Question |
|---|---|
| `cache.lookup.result=hit` | How many logical verifications did not need to call the AS? |
| `cache.lookup.result=miss` | Source of load from the RS to the AS? |
| `cache.lookup.result=expired` | How many entries exceeded TTL/`exp`? |
| `cache.evictions` | Are there evictions due to capacity or policy change? |
| `cache.inflight_loads` | Is there stampede/singleflight when multiple requests carry the same token? |
| `cache.positive_ttl_seconds` (config) | Freshness/revocation budget of the RS? |
| `cache.policy_revision` (audit/config, not unbounded label) | Does the cache still match the trust policy? |
| `authn.final_outcome=unknown_timeout` | How many times did timeouts actually cause user-facing authn to fail? |

### Security Invariants

- Cache **only positive verified metadata**, do not cache `active:true` from unverified input.
- TTL must not be extended past `exp` if the response has an expiration.
- Cache key/context must be partitioned by AS/RS credential, audience, and tenant/policy when those factors affect the result.
- Sender-constrained proof (DPoP/mTLS) **must be verified on the current request**, do not treat a cache hit as proof.
- An AS outage **must not automatically extend stale cache**; if the cache TTL has expired, fail closed.
- Measure **revoke-to-deny lag**, do not treat "lower timeout" as an improvement if the system increases TTL indefinitely.

**A high cache hit metric does not prove tokens are secure**. If the implementation caches with the wrong key or TTL, users may see fewer errors while the security boundary has been weakened.

## 15. Retry: Distinguishing Attempt, Logical Result, and Amplification

A logical verification may perform multiple outbound calls:

```text
L1:
  attempt #1 -> read timeout
  attempt #2 -> read timeout
  attempt #3 -> active:true
  final logical outcome -> verified_active

L2:
  attempt #1 -> read timeout
  attempt #2 -> deadline exceeded before next outbound call
  final logical outcome -> unknown_timeout
```

When instrumenting:

- **Attempt metrics**: L1 has 3 attempts, 2 timeouts; L2 has 1 attempt timeout.
- **Logical metrics**: L1 **1 success**; L2 **1 unknown_timeout**.
- **Retry metrics**: L1 had 2 retries initiated; L2 may not have a second actual retry.
- **HTTP outcomes**: if L1 and L2 are two separate HTTP requests, L1 may return 200 after ACL, while L2 must fail closed.
- **Timeout stage**: `overall_deadline_exceeded` after #1 is not necessarily an additional AS attempt timeout.

### Retry Budget Must Be Counted Once

Do not place a retry interceptor inside the HTTP client and another retry outside the introspector, with each layer defaulting to 3 retries unaware of the other. This can turn **1 request into 9 remote attempts**, making an AS outage worse.

The `retry.attempts` metric must count **actual retries**, not scheduled attempts that were canceled before going outbound. A `retry.exhausted` logical outcome can be added. Retry policy should only retry justified transient failures, never retrying `active:false` or wrong audience/scope.

### Amplification Measure

\[
A_{retry} = \frac{\text{remote attempts}}{\text{logical cache misses requiring remote validation}}
\]

If \(A_{retry}=3.8\), that averages nearly 4 attempts per logical miss; check retry stacking, hedging, and the circuit breaker. With zero traffic, the denominator is 0: do not claim amplification = 0.

## 16. Circuit Breaker, Bulkhead, and Connection Pool: Three Different Types of Rejection

| Mechanism | Decision | Is There an Outbound AS Attempt? | Needed Metric |
|---|---|---|---|
| Circuit breaker **open** | Do not call AS | No | `circuit.reject_total` / `state` |
| Bulkhead rejected | No concurrency permit remaining | No | `bulkhead.rejected_total` |
| Pool acquire timeout | Failed to obtain HTTP connection in time | Has logical remote call but not necessarily network send | `timeout_stage=pool` |
| AS connect/read timeout | Attempt may have sent socket/HTTP | Yes | `timeout_stage=connect/read` |
| Local request deadline expired before AS call | Not enough time left to send | No | `deadline_exceeded_before_remote` |
| AS HTTP 429 | AS returned a response | Yes | `as_rate_limited` |
| AS HTTP 401 due to RS credential | AS rejected the caller | Yes | `as_client_auth_error` |

**Do not lump circuit open into `remote_timeout`**: if the circuit opens, outbound attempts drop, the dashboard timeout ratio may drop toward 0, yet **logical failures may rise**. An alert tracking only timeout attempts can vanish right when the outage becomes most severe.

### Monitoring Dependency Saturation

- `connection_pool_pending` and `pool_max` (if HTTP client is instrumented).
- `inflight`, `bulkhead.rejected`.
- `circuit.state`, transitions, and open duration.
- AS remote error/timeout ratio.
- AS logical auth failure impact.
- User-facing HTTP 5xx/503 error rates.
- Cache hit ratio and expiration bursts.

Circuit breakers help protect against load, **they do not allow falling back to a fake authenticated principal**.

## 17. Spring Security: Where to Attach Instrumentation?

With Servlet Resource Server, `OpaqueTokenIntrospector` is typically an interface:

```java
public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

An application can decorate the **remote delegate** with a timeout-measuring wrapper. However, there are at least **three different points**:

```text
Bearer filter
    |
    v
Trusted AS/RS resource profile selected
    |
    v
Logical verification timer + final outcome
    |
    v
Verified cache lookup
    | hit (still validate policy)
    | miss
    v
Observed REMOTE introspector  <-- count remote attempts / time
    |
    v
Authenticated AS over HTTPS
    |
    v
Issuer/audience/exp/tenant/scope validation
    |
    v
Cache only verified allowed state; return principal
```

The exact model of cache/validator may differ: if an AS adapter already enforces resource binding before returning `active:true`, the wrapping order changes per project. **What must hold** is *not counting cache hits as remote requests* and *not caching unvalidated state for another context*.

### Do Not Place the Wrapper at the Wrong Layer

- If wrapped **outside the cache** and the metric is called `remote_attempts`, cache hits will be counted as remote attempts.
- If wrapped **inside the retry layer** per HTTP call, each attempt will be seen accurately, but **overall logical deadline** is not measured.
- If wrapped **outside the retry layer** and the metric is called `remote_attempts`, one logical call with 3 retries is only counted as 1.
- If wrapped **after the permission validator** and every `BadOpaqueTokenException` is inferred as `active:false`, audience rejection will be misclassified.
- If only HTTP client `http.client.requests` is used, pool acquisition time/local deadline may be missing.

**Good plan:** One observed remote HTTP-attempt adapter; one observed logical-verification adapter; one user-facing request metric. Define ownership of each meter to avoid double counting.

## 18. Java Example: Micrometer `Timer` + `Counter` in an Introspector Decorator

Below is a skeleton measuring **each call to the delegate**. It should only be named **remote attempt** when `delegate` represents exactly **one outbound attempt**, without cache/retry. If the delegate already has internal retries, call it `remote operation` instead of attempt or instrument the actual HTTP transport.

```java
import java.net.SocketTimeoutException;
import java.net.http.HttpTimeoutException;
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class ObservedRemoteIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final MeterRegistry meters;
    private final String asProfile;
    private final String resourceServer;

    public ObservedRemoteIntrospector(
            OpaqueTokenIntrospector delegate,
            MeterRegistry meters,
            String asProfile,
            String resourceServer
    ) {
        this.delegate = java.util.Objects.requireNonNull(delegate);
        this.meters = java.util.Objects.requireNonNull(meters);
        // Values MUST originate from a bounded, trusted config registry.
        this.asProfile = requireApproved(asProfile);
        this.resourceServer = requireApproved(resourceServer);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        long startNanos = System.nanoTime();
        String outcome = "success";

        try {
            return delegate.introspect(rawToken);
        } catch (BadOpaqueTokenException rejected) {
            // Rejected by delegate, but this exception ALONE does not
            // prove AS active:false vs a resource-policy rejection.
            outcome = "rejected";
            throw rejected;
        } catch (RuntimeException failure) {
            outcome = containsTimeoutType(failure)
                ? "timeout"
                : "remote_error";
            throw failure; // Never fabricate an authenticated principal.
        } finally {
            long elapsedNanos = System.nanoTime() - startNanos;
            if (elapsedNanos < 0) {
                elapsedNanos = 0; // Defensive; nanosecond rollover rare.
            }

            Counter.builder("oauth.introspection.remote.attempts")
                .tag("as_profile", asProfile)
                .tag("rs", resourceServer)
                .tag("outcome", outcome)
                .register(meters)
                .increment();

            Timer.builder("oauth.introspection.remote.duration")
                .tag("as_profile", asProfile)
                .tag("rs", resourceServer)
                .tag("outcome", outcome)
                .publishPercentileHistogram()
                .register(meters)
                .record(elapsedNanos, TimeUnit.NANOSECONDS);
        }
    }

    private static boolean containsTimeoutType(Throwable failure) {
        // Typed cause traversal only. Never parse message strings.
        int depth = 0;
        for (Throwable cause = failure;
             cause != null && depth < 12;
             cause = cause.getCause(), depth++) {

            if (cause instanceof SocketTimeoutException
                    || cause instanceof HttpTimeoutException
                    || cause instanceof java.util.concurrent.TimeoutException) {
                return true;
            }
        }
        return false;
    }

    private static String requireApproved(String input) {
        if (input == null || !input.matches("[a-z0-9-]{1,40}")) {
            throw new IllegalArgumentException(
                "Only configured low-cardinality meter labels allowed");
        }
        return input;
    }
}
```

### Important Limitations

1. This is a **skeleton for Micrometer/Spring Security versions with corresponding APIs**; imports, classpath, and builder behavior must be verified against the BOM.
2. `SocketTimeoutException`/`HttpTimeoutException`/`TimeoutException` detect timeouts **wrapped along the cause chain**, but do not assign the exact stage. An HTTP client might throw a different exception; without typed proof, `remote_error` is more accurate than fabricating `timeout`.
3. `BadOpaqueTokenException` may represent an invalid token or a custom validation rejection. Instrument **at the protocol adapter** if `active:false` needs to be distinguished.
4. Do not log or tag `rawToken`; the code **only passes it through** to the delegate.
5. `publishPercentileHistogram()` creates many series; choose a bucket policy and label budget before using at large scale.
6. If `meters` recording throws an error in `finally`, production may need a guard so **telemetry failures do not alter the authentication result**; check the registry exporter's behavior in your project.
7. `elapsedNanos` measures total delegate time; if the delegate retries or caches, **the metric name must be corrected to match the semantics**.
8. Calling builder `register()` on every call typically looks up the meter by name+tags from the registry, but has overhead; on a hot path, fixed outcomes/timers can be pre-registered or an appropriate `MeterProvider` for your Micrometer version can be used.
9. `System.nanoTime()` is a monotonic clock for elapsed time, and has no token `exp` timestamp meaning.
10. A **separate logical timer** is needed to see the final user-facing impact after retries/cache.

**Do not treat a timeout wrapper as a resilience solution**. It only measures; it does not set read/connect timeouts, retry policies, or fail-closed authentication on its own.

## 19. Spring Boot Wiring: Going Through the Right Introspector

Application-specific configuration idea:

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration(proxyBeanMethods = false)
public class IntrospectionObservabilityConfiguration {

    @Bean
    OpaqueTokenIntrospector observedIntrospector(
            IntrospectionSettings settings,
            MeterRegistry metrics
    ) {
        OpaqueTokenIntrospector remote =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(settings.uri())
                .clientId(settings.clientId())
                .clientSecret(settings.clientSecret())
                .build();

        OpaqueTokenIntrospector observed =
            new ObservedRemoteIntrospector(
                remote, metrics,
                settings.trustedAsProfile(),
                settings.resourceServerId()
            );

        // Application-defined policy wrapper; must validate aud/issuer/
        // expiry, tenant if required, then cache only trusted results.
        return new StrictResourceValidatingIntrospector(
            observed, settings.resourcePolicy()
        );
    }
}
```

`IntrospectionSettings` and `StrictResourceValidatingIntrospector` are **application-specific types, not built-in Spring APIs**. The `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` builder exists in versions that support it; a project may use a constructor with `RestOperations`/`RestClientOpaqueTokenIntrospector` depending on its BOM.

### Configuration Safeguards

- Introspection URI points to an **allowlisted HTTPS AS**, not from a token, query, or header.
- RS client credentials reside in a secret manager, not hardcoded or in traces.
- HTTP client has real connect/read/deadline/pool timeouts configured; the wrapper does not set them.
- If using resilience retry/circuit breaker, place instrumentation at the **appropriate** layer: per attempt inside retry, logical outcome outside.
- If using caching, instrument lookup separately; the validator must run/ensure every cache hit still matches audience/tenant/policy.
- HTTP `SecurityFilterChain` must use **this exact observed validated bean**, not a different auto-configured bean.
- Spring Security filter challenge/error handling must not echo the AS response/exception/token.
- Prometheus/Micrometer registry must be the real production registry, without changing log semantics or causing excessive cardinality growth.

### Testing Exact Wiring

Test raw Bearer header → Spring filter → observed wrapper → remote fake AS. Assert **remote attempts=1**, logical checks=1, timer count=1; with a valid cache hit, remote attempts **do not increment**. Test a request with retry #2 must increment remote attempts by 2 (if instrumenting each attempt).

## 20. Separating Deadline Telemetry from Error-Classification Policy

In Spring `OpaqueTokenIntrospector`, callers may only see `OAuth2IntrospectionException`/`BadOpaqueTokenException` (depending on version and custom adapter). To classify network/protocol errors accurately, **do not parse exception text**.

A clearer design:

```text
TrustedASClientResult:
  VERIFIED_ACTIVE(metadata)
  VERIFIED_INACTIVE
  AS_CLIENT_AUTH_FAILURE
  AS_RATE_LIMIT
  AS_5XX
  AS_SCHEMA_FAILURE
  NETWORK_TIMEOUT(stage)
  NETWORK_OTHER_FAILURE
  CLIENT_DEADLINE_EXCEEDED
```

This is an **application-defined typed-result model**, not a standard Spring return type. The adapter decides the type based on HTTP status, strict JSON `active`, and transport typed exceptions. Then:

- **Metric**: record outcome/stage from the typed result.
- **Authn**: only active + resource checks create an authenticated principal.
- **Errors**: unknown dependency outcomes are not turned into "verified inactive".
- **HTTP**: public status (401/503) depends on the configured handler and RFC 6750 contract.
- **Logs**: record category/request ID, not exception message/raw body.

### AS HTTP 401 Differs from `active:false`

The AS returns 401 because the **RS introspection caller's** `client_id`/`client_secret` is wrong; there is no reason to attach `invalid_token` to the user's access token. `verified_inactive` only applies when a **valid** AS returns an `active:false` response per RFC 7662 or a trusted validation contract reaches an equivalent conclusion.

## 21. Instrumenting Real Timeouts at the HTTP Transport

If you want to know `connect` vs `read` vs `pool`, instrumentation only at the `OpaqueTokenIntrospector` wrapper may not be enough.

### Transport-Aware Strategy

- **Apache HttpClient**: instrument connection lease/acquire, connect, TLS, and response wait via version-appropriate APIs/events; measure pool pending/max.
- **Reactor Netty (reactive stack)**: record client pool acquire, connect, TLS, and response timeouts via metrics/observability hooks; different from Servlet `RestClient`.
- **Java HttpClient**: `HttpConnectTimeoutException` and `HttpTimeoutException` provide certain classifications per the API.
- **Spring RestClient/RestTemplate**: depending on the request factory/underlying HTTP client, exceptions may be wrapped in `ResourceAccessException`; inspect cause type, not message.
- **Service mesh/Envoy/Nginx**: have separate metrics for upstream connect/reset/504; do not automatically equate them with RS error classes.

### Important Note on DNS/TLS

An HTTP client does not necessarily measure DNS/TLS separately with default Micrometer observation. Without hooks/configuration, record `unknown_network_timeout` instead of guessing the stage. Do not turn metric instrumentation into an interceptor that reads/logs form bodies containing tokens.

### Timeout Configuration and Testing

- Configure a finite connect timeout.
- Configure a finite response/read timeout.
- If pooled, have an acquire timeout/queue cap.
- Configure an overall deadline/deadline propagation at the logical operation.
- Retries must not exceed the deadline.
- Circuit/bulkhead rejections are separate outcomes.
- Load test to confirm configured timeouts still actually apply after HTTP client upgrades.

## 22. OpenTelemetry: Traces Explain Why Metrics Increased

Metrics answer "how many timeouts?"; traces help explain **which hop and which dependency** caused the slowdown.

Safe trace example:

```text
trace_id: (opaque correlation identifier)
resource_server: orders-api
span: oauth.introspection
  as_profile: main-as
  operation: introspection
  attempt_index: 2
  outcome: timeout
  timeout_stage: read
  duration_ms: 305
span: oauth.authentication
  final_outcome: unknown_timeout
  cache_result: miss
  retry_count: 1
span: http.server
  route: GET /api/orders/{id}
  status_code: 503  // only if app explicitly maps dependency failures
```

### Do Not Add the Following Fields to Spans

```text
Authorization: Bearer <token>
introspection.form.token
Authorization: Basic <rs-secret>
client_secret
refresh_token
sub / user.email / phone
raw tenant_id at unbounded scale
http.url including access_token query parameter
exception.message that embeds token or AS response
```

**Sampling does not replace redaction**: a sampled trace can still contain a reusable token. Enable a safe allowlist **before the exporter/collector**, and test both proxies and APM agents, not just the service logger.

### Exemplars

Some Prometheus/OpenTelemetry integrations can link a metric sample to a trace ID via exemplars. Trace IDs are treated as correlation keys; **do not put raw tokens or emails in exemplar labels**, and protect access to the trace backend. Do not turn request ID/trace ID into an unauthenticated public log lookup.

## 23. Dashboard: Looking at Both Dependencies and Users

A useful dashboard should be divided into four main areas:

| Area | Panels | Meaning |
|---|---|---|
| **AS availability** | Remote attempts/s, timeout ratio, 5xx, 401 AS client, 429, histogram p95/p99 | Is there an AS/network issue? |
| **RS resilience** | Cache hit/miss/expired, retry amplification, circuit state, bulkhead reject, pool pending | Is the RS absorbing overload or masking errors? |
| **End-user impact** | Logical unknown rate, 401 vs 403 vs dependency failure, authenticated HTTP success %, authn latency p95 | Are users being rejected unexpectedly? |
| **Security freshness** | Token revocation-to-deny, policy invalidations, stale cache attempted, wrong audience/tenant denials | Is security being traded off to lower timeouts? |

### Dashboard Labels

- Filter by bounded `rs`, `as_profile`, `region`, `deployment`.
- Do not filter by raw token, unlimited tenant IDs, or token fingerprint.
- Use route templates instead of full URLs.
- Apply reasonable reporting windows: 5m for fast detection, 1h/24h for trends.
- Include an `up`/scrape success/no traffic panel: **missing metric** is different from **metric=0**.
- Annotate AS deployments, RS releases, registry credential rotations, cache policy changes, and regional incidents.

**A timeout panel showing 0 while the circuit breaker is 100% open is a bad signal**, not a perfect operational day.

## 24. Alert Examples: Ratio + Sufficient Volume + Logical Impact

The following thresholds are **illustrative proposals to discuss with SRE**, not universal thresholds:

```text
Warning:
  remote timeout ratio > 2% over 10m
  AND >= 20 remote attempts in 10m

Critical:
  logical unknown_timeout ratio > 5% over 5m
  AND >= 50 logical checks in 5m

Dependency urgent:
  circuit open OR bulkhead rejection high
  AND protected-request dependency failures sustained

Security urgent:
  revocation enforcement lag exceeds approved maximum
```

### Illustrative PromQL for AS Remote Timeout

```promql
(
  sum by (rs, as_profile) (
    increase(oauth_introspection_remote_attempts_total{
      outcome="timeout"
    }[10m])
  )
  /
  sum by (rs, as_profile) (
    increase(oauth_introspection_remote_attempts_total[10m])
  )
) > 0.02
and on (rs, as_profile)
sum by (rs, as_profile) (
  increase(oauth_introspection_remote_attempts_total[10m])
) >= 20
```

**This alert only works properly when the exporter always creates the required outcome series** or recording rules handle absent series intentionally. If there is no `outcome="timeout"` series, zero-fill logic with matching scope labels is needed; do not ignore this problem and call it "0 timeout".

### Burn Rate and SLO

If the remote-timeout reliability SLO targets ≤0.1% bad attempts, burn rate = observed bad-rate / 0.001. For example, observed 1% → 10× burn. **This is a dependency SLO**, not automatically equivalent to a user-facing availability SLO when caching/retries exist. Multi-window alerts (e.g., short 5m + long 1h) can filter noise; thresholds must be tuned against historical data and incident impact.

## 25. Low Traffic, Scrape Gaps, and "No Data" Is Not Zero

A low-traffic RS may receive only 3 remote attempts per 10 minutes:

```text
1 timeout / 3 attempts = 33.3%
```

The ratio is large, yet there are only 3 events; a continuous 33% alert can be noisy. Conversely, a critical RS having no metrics because the exporter died **must not be treated as 0 timeout**.

### Four Cases

1. **No traffic**: `N_R=0`, ratio is undefined; display `No traffic`, not 0% as an achievement.
2. **No scrape/metrics exporter outage**: data unknown; must alert on `up`/scrape timestamp/service health.
3. **No timeout samples**: must have a zero-series strategy or count outcome=success and ratio zero-fill against a trusted series set; distinguish from no scrape.
4. **Low volume**: prefer absolute count + longer window, and service-critical probes/synthetic monitoring where appropriate.

### PromQL Notes

`clamp_min(denominator, 1)` can avoid division by zero, but **hides the denominator=0 signal**; use it only if the dashboard simultaneously displays request volume and data availability. `or vector(0)` can create time series without proper `rs/as_profile` labels; for per-resource alerts, to zero-fill use a known denominator/metadata series to preserve labels, as there is no single formula for every topology.

**No data != healthy, and no AS calls != no AS outage.**

## 26. SLI/SLO: Do Not Equate Dependency Timeout with Availability

**SLI** (Service Level Indicator) is a measurement of a property customers or systems need; **SLO** (Service Level Objective) is a target for an SLI over a window. For opaque token introspection, possible SLIs include:

- **Dependency attempt availability**: % of attempts with a verified response or an inactive response from the AS per protocol, separated from timeouts/network failures.
- **Logical authentication availability**: % of token verification checks reaching a **trustworthy conclusion** within the deadline, including cache hits.
- **Protected request availability**: % of valid HTTP requests served within the time budget per policy; do not count a rightful 403 as an outage.
- **Authentication latency**: p95/p99 from receiving Bearer to final authn result.
- **Revocation freshness**: time interval from AS revocation until **every** relevant RS rejects the token.
- **Security decision correctness**: no fail-open when the AS is unavailable; typically verified by tests/audits rather than an error-rate metric.

### Hypothetical SLO Examples

```text
SLO A:
  >= 99.9% logical authn checks within 400 ms
  over rolling 30 days
  except expected invalid credentials, which are legitimate denies

SLO B:
  <= 0.1% remote introspection attempts timeout
  over rolling 7 days

SLO C:
  revoked token must be rejected at all target RS within 10s
  under defined operational conditions
```

**The three objectives have trade-offs**. Increasing positive cache TTL may make SLO A/B look better, but **worsens SLO C** without invalidation. Any resilience decision needs both an **availability budget** and a **security freshness budget**.

### Error Budget

If the target allows at most 0.1% of logical checks without a verified decision in 30 days, then **error budget equals 0.001 × number of eligible logical checks**, not counting protocol-valid invalid tokens as outages. Define `eligible` clearly: malformed tokens/invalid credentials may be excluded from the service reliability SLI, but must still be measured against abuse. The formula must tie to metrics with the right outcomes, not using the generic HTTP 401 count.

## 27. User-Facing HTTP Semantics and Timeout Metrics

When the RS has no verified cache still within TTL and the AS times out, the RS **must not authenticate** the token. Spring Security's default filter/entry-point may return HTTP 401 depending on configuration; a service may use custom mapping to **503 dependency unavailable** so clients do not misinterpret it as an expired token. **Do not claim 503 is Spring's default behavior**.

### Error Separation Table

| HTTP Outcome | Possible Cause | Metric That Helps Distinguish |
|---|---|---|
| 401 Bearer `invalid_token` | Verified inactive/expired/wrong audience | `authn.decision=token_rejected` |
| 401 due to default dependency exception mapping | AS outage can also be mapped this way | `authn.decision=unknown_dependency` and AS timeout |
| 403 `insufficient_scope` | Verified principal, missing permission | `authz.denial=scope` |
| 403/404 ACL deny | Verified principal without object permission | `authz.denial=object_acl` |
| 429 | RS rate limit | `http.rate_limited`, do not equate with AS 429 |
| 503 custom | RS failed to verify because AS unavailable | `authn.decision=unknown_timeout/as_error` |
| 504 gateway | Gateway request-to-RS timed out | Gateway-specific upstream metric |

**Do not conclude timeout rate = HTTP 401 rate**. Some 401s are security working properly; some 503s are business dependency errors unrelated to the AS; some AS timeouts are covered by verified caches without users seeing errors.

### Client Behavior

- For a verified `invalid_token`, the client may request a new token per OAuth policy.
- For `insufficient_scope`, the client should not refresh infinitely to "bypass" permissions.
- For dependency unavailable, the client retries with bounds and jitter if the request is idempotent or has an idempotency key; do not automatically log out users en masse.
- Do not include raw Bearer/refresh tokens in client telemetry upon receiving 401/503.
- Set an end-to-end request deadline; do not wait indefinitely due to RS retrying the AS.

## 28. Multi-Tenant and Multiple Resource Servers: Timeouts Must Have Context, Without Exposing PII

Suppose a system has:

```text
Orders RS           -> shared AS main
Billing RS          -> shared AS main
Inventory RS        -> tenant-specific AS profiles
Admin RS            -> enterprise AS
```

An AS region outage may affect all RSs, but **the impact and cache TTLs differ**. Track per-`rs`, `as_profile`, `region`, **not per-raw tenant/subject/token** in metrics.

### Dashboard Views

| View | Evidence Needed |
|---|---|
| AS-centric | Are multiple RSs timing out together on the same `as_profile`/region? |
| RS-centric | Does only Orders have pool acquire timeouts due to a small client pool? |
| Tenant class | Are enterprise tenants affected more than trial class? Use bounded tier label |
| Deploy-centric | After a release, did timeouts increase only on `deployment=green`? |
| Policy-centric | Did lowering cache TTL increase remote AS load? |
| Security-centric | Did timeouts push revocation-to-deny lag over the SLO? |

**Do not record a full audience URI containing a tenant slug in the `aud` label**. If a specific tenant must be investigated, use **restricted audit logs** with masked/pseudonymized identifiers and strict access control, rather than pumping high cardinality into Prometheus.

### Multi-RS AS Credentials

If Billing RS uses wrong credentials, the AS returns HTTP 401: this is **as_client_auth_error**, not a timeout. If all RSs time out together, focus on the shared AS/network dependency. If only one RS times out, check pool/TLS/timeout config/running near saturation. Metrics must allow distinguishing these without printing `client_secret`.

## 29. Revocation and Caching: More Secure Than Low p99

Suppose an AS revokes token T at `t=05s`:

```text
t=00  RS introspects T: active:true, exp in future
t=01  RS caches verified result, TTL 30s
t=05  AS revokes T
t=08  RS cache hit, can still accept until TTL unless invalidated
t=30  Cache entry expires
t=31  AS responds active:false
```

There may be:

- Remote timeout rate near 0 (cache hit).
- Very low user-facing authn latency.
- **Revocation lag of about 26 seconds**, failing a revoke ≤5 seconds SLO.

Thus dashboards need to measure **security freshness**, not just dependency latency.

### With Sender-Bound Tokens

mTLS (RFC 8705) or DPoP (RFC 9449) can restrict replay, but a cache hit **must not** skip the sender proof of the current request. If the AS times out while the cached token is still active, verifying audience/tenant/scope/expiry and sender binding remains mandatory.

### Measuring Revoke Enforcement Lag Correctly

This is not a metric that can be reliably computed solely from AS `revoked_at` and RS `cache.size`. You need:

1. Safe synthetic token/test account, dedicated to permitted environments.
2. Record the revoke event at the AS with a trusted clock.
3. Poll/call the RS at a reasonable frequency, without abusing prod.
4. Record the timestamp when each RS starts **denying** the token.
5. Compute the max lag across RSs, including AS replica/cache invalidation.
6. Have a procedure separating client refresh/gateway authn confusion.
7. Use low-cardinality aggregate metrics, and store detailed test traces/audits in a restricted system.
8. Do not use production user tokens as probes.

**Zero timeouts does not prove zero stale authorization**.

## 30. Fault Injection: Creating Each Timeout Type in a Controlled Way

Not every "AS error" is a timeout; tests must intentionally trigger the exact stage:

| Fault Injection | Expected Result | Notes |
|---|---|---|
| AS stub accepts connection but sends no response | Read/response timeout | Ensure request reached the AS |
| Blackhole TCP connect | Connect timeout | May be non-deterministic depending on OS |
| HTTP client pool max=1, hold connection busy | Pool acquire timeout | Requires concurrent test with latch |
| Delay DNS resolver test double | DNS/overall deadline | Do not affect production DNS |
| TLS handshake deliberately stalls | TLS/overall deadline | Requires test server supporting fault injection |
| AS sends HTTP 503 immediately | `as_server_error` | **Do not count as timeout** |
| AS sends HTTP 401 to RS client | `as_client_auth_error` | **Do not count as timeout** |
| AS sends JSON `{"active":false}` | `verified_inactive`/rejected | **Do not count as timeout** |
| AS returns JSON `active:"true"` | `as_protocol_error` | Fail closed |
| Client deadline=100ms, AS responds at 300ms | `overall_deadline_exceeded` | Requires real client deadline |
| Circuit breaker forced open | `circuit_open` | No outbound AS attempt |
| Bulkhead permit=0 | `bulkhead_rejected` | No outbound AS attempt |
| Cache verified hit | `cache_hit_verified` | Do not call AS |
| Cache expired + AS blackholed | `unknown_timeout` | No principal, no method execution |

### Tests Must Verify Many Things

1. Instrumentation records **one remote attempt** when there is one real outbound call.
2. Record `outcome=timeout` only when the timeout error has typed evidence.
3. Logical outcome is `unknown_timeout` when unable to verify within budget.
4. Public response does not echo raw token/AS URL/RS credential.
5. No `SCOPE_...` or authenticated principal is fabricated.
6. Protected method/domain repository is not called when unknown.
7. Retry count matches actual attempts, not incrementing for canceled planned retries.
8. Circuit open/overload metric is clear even when remote timeout count = 0.
9. Cache hit does not increment remote attempts.
10. After the test ends, no thread/pool/connection is left hanging or holding SecurityContext.

## 31. Unit Testing the Micrometer Wrapper with `SimpleMeterRegistry`

A test that only checks PromQL after deployment often discovers bugs too late. You can unit-test metric instrumentation with **Micrometer `SimpleMeterRegistry`**, Mockito, and synthetic exceptions.

```java
import static org.assertj.core.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.net.SocketTimeoutException;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class ObservedRemoteIntrospectorTests {

    @Test
    void timeoutCountsOneAttemptAndRethrows() {
        var registry = new SimpleMeterRegistry();
        OpaqueTokenIntrospector delegate =
            mock(OpaqueTokenIntrospector.class);

        var failure = new IllegalStateException(
            "Synthetic network failure",
            new SocketTimeoutException("synthetic-only")
        );

        when(delegate.introspect("synthetic-token"))
            .thenThrow(failure);

        var observed = new ObservedRemoteIntrospector(
            delegate, registry, "main-as", "orders-api"
        );

        assertThatThrownBy(
            () -> observed.introspect("synthetic-token")
        ).isSameAs(failure); // preserves fail-closed exception

        double count = registry.get(
            "oauth.introspection.remote.attempts")
            .tags("rs", "orders-api",
                  "as_profile", "main-as",
                  "outcome", "timeout")
            .counter()
            .count();

        assertThat(count).isEqualTo(1.0);

        long timerCount = registry.get(
            "oauth.introspection.remote.duration")
            .tags("rs", "orders-api",
                  "as_profile", "main-as",
                  "outcome", "timeout")
            .timer()
            .count();

        assertThat(timerCount).isEqualTo(1L);
        verify(delegate, times(1)).introspect("synthetic-token");
    }
}
```

### Other Very Important Tests

- Delegate returns active principal → outcome `success` 1, timer 1, timeout 0.
- Delegate throws `BadOpaqueTokenException` → outcome `rejected` 1, **timeout 0**.
- Delegate throws `IllegalStateException` without timeout cause → `remote_error` 1, **timeout 0**.
- Multi-layer wrapped exception with `SocketTimeoutException` cause → timeout 1.
- Fake token containing email/test canary → metric **has no token label**.
- No registry scrape/exporter failure changes principal or exception semantics; if meter recording can throw, the guarded telemetry boundary is tested.
- Success and timeout durations are recorded once, not twice by nested wrappers.
- Timer does not use wall-clock `Instant.now()` to compute elapsed time.
- Test that meter labels `rs/as_profile` are not taken from untrusted token/client requests.

**Warning:** SimpleMeterRegistry does not prove Prometheus buckets/exporter are correct. You also need an **exposition format** integration test when using histogram_quantile/recording rules.

## 32. AS HTTP Stub Integration: Proving Real Timeouts

A fake AS can respond per scenario, but traffic needs to go through the real HTTP client:

```text
Client raw Bearer
  -> Spring Security filter
  -> Observed resource-validation introspector
  -> AS HTTP test server
  -> Micrometer registry
  -> authenticated principal OR fail closed
```

### Scenario A — AS active:true

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":true,"scope":"orders:read","aud":["orders-api"],"exp":1956528000}
```

Expected: matching scope/audience/expiry contract → principal (if other required metadata is sufficient), `remote_attempts{outcome="success"}` increments, Timer count increments. **In real tests, generate `exp` using a fixed Clock** so it does not expire.

### Scenario B — AS active:false

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

Expected: no authenticated principal, not remote timeout; public invalid-token class; domain handler does not run.

### Scenario C — AS Does Not Respond Fast Enough

AS test server accepts TCP/HTTP and then intentionally delays the response longer than the read deadline. Expected:

```text
HTTP client read/overall timeout typed error
remote attempt outcome=timeout
logical outcome=unknown_timeout (if no verified cache)
no authenticated principal
business handler count=0
public safe dependency error per app contract
no token or AS credential in logs
```

### Scenario D — AS HTTP 401

AS stub returns 401 due to wrong test RS secret. Expected: **do not increment timeout**, typed `as_client_auth_error`/`remote_error` per adapter; no principal; do not copy AS `WWW-Authenticate`/body to client. Do not infer user token expired.

### Testing Exception Cause Chains

An HTTP transport may throw `ResourceAccessException` with cause `SocketTimeoutException` or `HttpTimeoutException`; you must test the exact underlying request factory in the real version. If the exception does not preserve a typed cause, `ObservedRemoteIntrospector` in example `## 18` records `remote_error` — this is a **measurement limitation to verify**, do not parse the message to fill the gap.

## 33. Load Testing and Chaos: Measuring Graceful Degradation Instead of Only Success

A production-like load test with a hypothetical AS latency profile:

```text
Normal: p50=20ms, p95=80ms, p99=150ms
Degraded: p50=80ms, p95=350ms, p99=700ms
Outage: connection/read timeouts, varied per region
```

**Not universal standard numbers**. Base budget selection on the real system; the goal is to observe graphs when timeouts are exceeded as well as cache/retry behavior.

### Load Patterns

- **Steady load**: baseline remote rate, cache hit ratio, p95/p99.
- **Burst**: 10× request concurrency; pool acquire/bulkhead behavior.
- **Cache cold start**: many first-time tokens, AS QPS spikes.
- **Cache stampede**: many requests with the same token when TTL expires.
- **High-cardinality token spray**: different token per request; guard against memory/AS overload.
- **AS slow response**: read deadlines and retry amplification.
- **AS down**: circuit opens, logical unknown increases, remote attempts decrease.
- **AS region failover**: only to trusted AS topology, do not try random endpoints.
- **Revocation during outage**: stale cache boundaries and deny lag.
- **Rolling deployment**: old/new pods having different timeout configs/metric tags.

### Results to Verify

Not just `p99 < budget`, but also:

- Protected request failure rate/latency.
- Remote attempt ratio vs. logical check ratio.
- AS QPS/connection pool saturation.
- Retry amplification, circuit rejection.
- Cache TTL/revocation freshness.
- No fail-open or token disclosure.
- Alerts fire/quiet appropriately.
- When the AS recovers, the breaker closes in a controlled way and backlog does not immediately overload the AS.

## 34. Logs and Privacy: Timeout Metrics Must Not Leak Tokens

An anti-pattern:

```java
log.warn("Introspection timeout for token={} at uri={}",
    rawToken, introspectionUri, exception);
```

**Wrong:** raw token can be replayed, private AS URL is exposed, and exception cause may contain Basic credentials or HTTP request body. A metric label on `token` also turns Prometheus into a secret store.

### Safe Event

```json
{
  "event": "oauth.introspection.remote_timeout",
  "resource_server": "orders-api",
  "as_profile": "main-as",
  "timeout_stage": "read",
  "attempt_index": 2,
  "duration_ms": 304,
  "request_id": "req-b5f2",
  "token_logged": false
}
```

**Note:** This event only makes sense if the adapter has evidence `stage=read`. `request_id` is for **restricted logs**, not for use as a metric label. Do not log full `sub`, email, tenant, scope, `aud`, HMAC fingerprint, or URL with query. Trace/span attributes must also be allowlisted, and `exception.message` may need to be stripped before export.

### A Correlation Mechanism Without Tokens

Use a server-generated request ID (random/unique, validated if from client), logical AS profile, and trace ID with access control. If you truly must correlate multiple requests involving the **same token**, use an HMAC fingerprint **only in a restricted incident channel** with a separate key and short retention—no public response/metric tag, and do not use a plain SHA-256 of the token as "anonymous" if policy forbids correlation.

## 35. Case Study A — Dashboard Reports No Timeouts Because the Circuit Breaker Opened

**Hypothetical context:**

```text
12:00 AS starts timing out.
12:01 Remote timeout ratio spikes to 60%.
12:02 Circuit breaker opens; no new remote calls.
12:03 Remote timeout attempts drop almost to 0.
12:03 Logical authn failures rise to 35%.
12:04 On-call sees "0 remote timeouts" and closes incident.
```

### Measurement Error

Only having a `rate(remote_timeout_total)` panel, without `circuit_open`/`logical_unknown`/protected HTTP impact. The circuit breaker works properly to protect the AS, but does not provide token validation for cache misses.

### Fix

- Remote attempts/s and timeouts/s, not only ratio.
- Circuit state + rejected calls.
- Logical verification final outcome unknown.
- Cache hit/miss/expiration rates.
- Protected request dependency failures.
- Alert when circuit is open alongside logical failures even if remote timeouts drop.
- Fail closed for cache misses that cannot be verified.
- Do not call timeout=0 "AS healthy" when there are no remote attempts.

**Lesson:** A metric easily misleads without the **state of the resilience mechanism**.

## 36. Case Study B — Connection Pool Starvation Misnamed "Slow AS"

**Hypothetical context:** An RS deployment changes concurrency with a max pool of only 10 connections. The AS server still processes in ~40ms; however, 500 incoming requests missing cache concurrently make pool waiting long.

```text
AS server processing p95       45 ms
RS HTTP pool wait p95         280 ms
RS total introspection p95    325 ms
RS deadline                   300 ms
```

### Error

The team only looks at AS server `p95 45ms` and concludes "cannot time out". In reality, the RS timed out **before acquiring a connection** or hit the overall deadline.

### Fix

1. Instrument pool pending/max/acquire duration; do not label every `SocketTimeoutException` as read.
2. Bounded concurrency, fair queue/bulkhead, size the pool for RS traffic/AS capacity.
3. Reasonable singleflight/caching to avoid stampede.
4. Separate AS service latency from RS-observed total time.
5. Do not increase all timeouts infinitely to hide pool starvation.
6. Load test bursts and cache cold starts.
7. No principal when there is no verified result.

**Lesson:** A timeout can occur **before the AS processes anything**, so measure the request path per stage when the client supports it.

## 37. Case Study C — AS HTTP 401 Labeled "Token Timeout" Causes a Refresh Storm

**Hypothetical context:** Orders RS's introspection secret is rotated at the AS, but the RS still uses the old version:

```text
Orders RS -> AS POST /introspect with old RS credential
AS -> RS HTTP 401 invalid_client
RS incorrectly classifies: "token expired"
RS -> OAuth client 401 invalid_token
Client SDK refreshes and retries request
AS still rejects RS credential, loop repeats
```

**There is an HTTP 401 response from the AS, with no timeout on the network call.** If the `oauth.introspection.timeout` metric increases because every non-200 is lumped into timeout, the dashboard is misreporting. If the RS fabricates `active:false` to "simplify", user-facing errors cause clients to log out/refresh unnecessarily.

### Investigating with Metrics

- `as_client_auth_error` rises, **remote timeout** does not necessarily rise.
- AS HTTP client 401 response count rises.
- `unknown_dependency` logical checks rise.
- Protected requests may become 401 due to default mapping, yet **there is no evidence the user token is invalid**.
- AS credential rotation event coincides with the error timestamp.
- Retry attempts/client refresh spikes rise, pushing AS load even higher.

### How to Fix

1. Classify AS 401 at the **introspection client authentication boundary**.
2. Do not pass the raw AS `WWW-Authenticate`/`invalid_client` body through to the public client.
3. Do not trigger a public API login/token refresh loop just because AS resource credentials are wrong.
4. Rotate/synchronize RS credentials safely via a secret manager.
5. Keep fail closed for the RS when unable to verify.
6. Metrics distinguish `as_client_auth_error` from `timeout`/`verified_inactive`.
7. Test an AS stub returning 401, assert **timeout count does not increment** and the domain handler does not run.

**Lesson:** Metric values must not be "guessed by HTTP status". Timeout is **a timing/transport state**, not synonymous with **introspection caller authentication failure**.

## 38. Case Study D — Retry Storm Worsens an AS Outage

**Hypothetical context:** AS p99 rises from 120 ms to 400 ms. RS sets read timeout 250 ms, retries 3 times; gateway request deadline is 800 ms.

```text
Original traffic: 400 logical cache misses/s
Per logical check: up to 3 AS attempts
Under outage: 1,200 attempts/s
AS queue increases
Read timeouts increase
Circuit eventually opens
```

All numbers are illustrative; not yet accounting for backoff, cache hits, or concurrent arrivals. If the remote attempt metric does not include retries, the ops team may miss the **3× amplification**.

### What Needs to Be Observed

| Metric | Symptom |
|---|---|
| `logical.checks` | 400 miss checks/s |
| `remote.attempts` | 1,200 attempts/s |
| `retry.amplification` | 3.0 |
| `remote.duration_seconds` | p95/p99 rises to deadline |
| `timeout ratio` | Increases |
| `pool.pending/inflight` | Increases |
| `logical.unknown_timeout` | May rise sharply |
| `breaker.open` | After circuit protection threshold |

### Remediation

- Set an **overall deadline** covering retries and backoff.
- Do not retry `active:false`, wrong audience/scope, or AS client credential 401.
- Limit retry count and concurrency; use jitter and rate limits/bulkheads when appropriate.
- Use verified cache within TTL, not infinite stale-while-error.
- AS HA/failover only to trusted replicas with a state/credential contract.
- Measure **remote attempts per logical miss** and user-facing impact.
- Test that system recovery does not cause a backlog stampede.

**Lesson:** Retries can improve some transient failures, yet they are **not free**; observability must count every actual attempt.

## 39. Case Study E — Low Timeouts Thanks to Caching, Yet Revoked Tokens Stay Alive

**Hypothetical context:** To reduce AS timeouts, a team increases positive cache TTL from 10 seconds to 15 minutes without invalidation.

```text
Before change:
  remote timeout rate = 2%
  AS QPS high
  revoke enforcement lag <= approx 10s under tested conditions

After change:
  remote timeout rate = 0.1%
  AS QPS low
  user-facing authn latency low
  revoked access token may remain accepted up to 15m
```

**This change cannot be automatically considered a success** if revocation within 30 seconds is required. RFC 7662 allows caching with trade-offs, but if the response has `exp`, **it must not be cached past `exp`**. Long TTLs can also be risky even before exceeding `exp`.

### Evaluation Criteria

1. Tie timeout metrics **together with the revoke-to-deny SLO**.
2. Have reliable event invalidation with revision/ordering/tombstones if used.
3. Test races: an old active AS response arriving after a revocation event must not reinsert a stale cache entry.
4. Partition cache by AS/RS/audience/tenant policy.
5. Authorization domain membership has appropriate freshness.
6. Sender constraints DPoP/mTLS still verify every request.
7. Do not use an HTTP response cache to replace an introspection cache.
8. Involve the security owner in TTL decisions, not just SRE latency targets.

**Lesson:** Reducing timeouts can reduce security if "fixed" by extending revoked privileges.

## 40. Runbook: When Introspection Timeouts Increase, What Order to Check?

### Step 1 — Verify Monitoring Data Is Real

- Is `up`/scrape health of the RS and AS working?
- Does the metric counter have **remote attempts >0** in the window?
- Did `timeout ratio` increase, or did only the numerator increase due to higher traffic?
- Was there a Micrometer/Prometheus schema rollout changing labels/series?
- Does the `rate/increase` window have enough samples/traffic?
- Is there an open circuit causing remote attempts to drop suddenly, creating a false "timeout=0"?
- Is a high cache hit ratio masking user impact, or is a cache expiration burst approaching?

**Do not open an incident based solely on a zero/blank line** without knowing whether it is zero or no data.

### Step 2 — Classify the Error Accurately

| Symptom | Investigation Direction |
|---|---|
| `timeout_stage=pool`, pending rising | RS pool max, leak, concurrency, connection reuse |
| `timeout_stage=connect` | Network route, DNS, SYN, firewall, AS endpoint |
| `timeout_stage=tls` | TLS negotiation, truststore, cert rotation |
| `timeout_stage=read` | AS processing, network jitter, upstream load |
| `timeout_stage=overall` | Budget/retry stacking, stalled upstream, executor |
| AS HTTP 401 rising | RS caller credentials/config, **not a timeout** |
| AS HTTP 429 rising | AS throttling, RS retry/traffic profile |
| AS 5xx rising | AS server outage |
| `circuit_open` rising, remote attempts falling | Breaker protection/no AS request |
| Cache misses/expired rising | TTL/config change, cold start, stampede |
| Logical unknown rising, remote timeouts not | Circuit/bulkhead/adapter mapping bugs |

If stage is `unknown`, keep it unknown: add instrumentation/traces at the right transport layer, **do not guess** from exception text.

### Step 3 — Assess Blast Radius

- Which RS? Orders/Billing/Admin?
- Which AS profile/region?
- Is only one RS/pod/deployment affected?
- When were client credentials rotated or TLS certs changed?
- Are all tenants affected together, or only a specific AS profile?
- Did protected HTTP requests fail due to authentication or business logic?
- How are the circuit/bulkhead pool, AS capacity, and cache hit/miss fluctuating?

**Do not tag raw tenant IDs/emails in Prometheus** to answer these questions; use bounded class/profile labels and restricted audits if deeper investigation is needed.

### Step 4 — Maintain Fail Closed, Shed Load in a Controlled Manner

1. If verified cache is still within TTL and permitted by policy, use that result within the **approved** duration, do not extend arbitrarily.
2. Ensure all RSs **do not create an authenticated principal when unknown**.
3. Bounded retries + jitter and circuit breaker/bulkhead per AS dependency.
4. Tune pool/timeouts within the authn budget; **do not increase indefinitely**.
5. Only fail over to a trusted AS replica with a state replication contract.
6. If load shedding is necessary, use rate limiting/admission control with safe error notifications, not `permitAll()`.
7. Do not disable issuer/audience/tenant/scope/sender proof validation.
8. Do not log HTTP introspection bodies/caller Basic secrets for "quick debugging".
9. If there is a client refresh storm, coordinate safe HTTP error classification and bounded client retries.
10. Monitor revocation freshness when changing cache/AS routing.

### Step 5 — Verify Recovery

- Remote attempt timeouts and p95/p99 histograms return to baseline.
- Logical unknown and HTTP dependency failures return to normal.
- Circuit breaker closes per state machine; bulkhead/pool pending stabilize.
- Retry amplification returns to expected levels.
- AS 401/429/5xx are not hidden under timeout metrics.
- Cache TTL/revoke SLO remains compliant, with no increase in stale accepted tokens.
- Synthetic raw Bearer valid/invalid tests pass; outage did not fail-open.
- No new traces/logs contain tokens/secrets/PII.
- Metric schema version did not drop alerts due to label changes.

### Step 6 — Data-Driven Postmortem

Document the timelines of the **AS dependency** and **user-facing impact** separately; state counter denominators, retries/circuit/cache behavior, fault stages with evidence, latency budgets, and security freshness outcomes. Do not attach unnecessary token/user/tenant identifiers to the report. Identify new regression tests/alerts, owners, and clear action items.

## 41. Threat Model for the Timeout Metrics System

| Threat | Scenario | Consequence | Defense |
|---|---|---|---|
| Wrong success classification | AS timeout is mapped to active:true | Authentication bypass | Typed results, fail closed |
| Conflating `active:false` and timeout | User/client errors are misreported | Refresh storm, bad support decisions | Distinct outcomes |
| Missing attempt retries | Retried 3× but metric counts 1 | Underestimate AS QPS | Measure at HTTP transport |
| Misleading zero | Circuit open, timeout=0 | False "healthy" | Circuit+logical impact dashboards |
| Cache stale masking | Long TTL hides timeouts and revocations | Unauthorized continued access | Revoke SLO + TTL limits |
| Cross-RS cache reuse | Billing uses Orders cached introspection | Wrong audience/resource acceptance | Cache partition and validation |
| Token exfiltration via tags | `token` label in Prometheus | Credential compromise | Label allowlist |
| PII cardinality explosion | `sub/tenant_id` as a tag | Resource exhaustion/privacy | Bounded dimensions |
| Exception message export | AS client secret/body into traces | Credential leak | Sanitize at source |
| Metric sabotage | Client-controlled `as_profile` tag | Metric injection/cardinality abuse | Trusted config IDs |
| AS enumeration | RS tries every AS until active | Cross-issuer token leak | Trusted routing |
| Timing oracle | Cache hit vs unknown timing reveals token existence | Token reconnaissance | Rate limits, uniform safe errors |
| Telemetry failure affecting auth | MeterRegistry throws in `finally` | Incorrect fail/error behavior | Safe instrumentation boundary |
| Unbounded retries | One request fans out many AS calls | AS overload/DoS | Overall deadline, retry budget |
| Misconfigured alert | No traffic interpreted as 0% | Missed outage | Scrape/no-data alerts |
| Pool starvation | Queue wait mislabeled as AS read timeout | Wrong remediation | Pool metrics, stage tags |
| Multi-tenant blast radius | One AS region down but all RS affected | SaaS outage | AS/RS/profile partitioned dashboard |
| Sender-proof skipped on cache hit | Bound token replay | Security bypass | Proof each request |
| Revocation event race | Old active response reinserted after invalidate | Stale privilege | Revisions/fencing tests |

**Key point:** The observability pipeline is also a trust boundary. Metrics/logs/traces can both **alert on security failures** and **create security incidents** if they contain tokens or allow attackers to control labels/correlation.

## 42. Matrix of 100 Test Cases for Timeout Metrics

The matrix below is a **test plan to implement**, not a claim that code has been executed. Combine unit instrumentation, AS HTTP stubs, Micrometer registries, Prometheus exposition, resilience fault injection, security integration, and production-like monitoring. Tests measure results **simultaneously** with the invariant **do not create a principal from an unknown token**.

| # | Scenario | Expected |
|---:|---|---|
| 1 | AS returns `active:true` per contract | Remote success, **not** timeout |
| 2 | AS returns `active:false` | Verified inactive/rejected, **not** timeout |
| 3 | AS returns `active:"false"` string | Protocol error, **not** timeout |
| 4 | AS returns `active:"true"` string | Protocol error, no principal |
| 5 | AS response missing `active` | Protocol reject, no principal |
| 6 | AS response `active:true` but wrong `aud` | Policy reject, **not** timeout |
| 7 | AS response wrong issuer/trust | Policy reject, **not** timeout |
| 8 | AS response token expired | Token reject, **not** timeout |
| 9 | AS HTTP 401 due to wrong RS credential | AS client auth error, **not** timeout |
| 10 | AS HTTP 403 from introspection caller | AS permission failure, not timeout |
| 11 | AS HTTP 429 | AS rate-limit outcome, not timeout |
| 12 | AS HTTP 500 | AS server error, not timeout |
| 13 | AS HTTP 503 | AS unavailable outcome, do not auto-assign timeout |
| 14 | AS HTTP 504 from upstream gateway | Gateway/remote failure, do not auto-treat as network timeout |
| 15 | DNS resolver does not respond before deadline | Typed DNS/overall timeout if evidence exists |
| 16 | TCP connect does not complete | Timeout stage connect if transport proves it |
| 17 | TLS handshake stalled | TLS/overall deadline outcome with evidence |
| 18 | HTTP pool acquire exceeded limit | Pool timeout, do not assign AS read |
| 19 | AS accepts TCP but sends no response | Read/response timeout |
| 20 | AS sends partial response then stalls | Read/protocol deadline, no principal |
| 21 | AS HTTP client throws SocketTimeoutException | Outcome timeout, cause chain preserved |
| 22 | HTTP client wraps timeout in ResourceAccessException | Cause traversal detects timeout |
| 23 | Untyped exception, message contains "timeout" | **Do not** classify by substring |
| 24 | Wrapped exception cause cycle/long chain | Traversal bounded, no infinite loop |
| 25 | Overall logical deadline expires before AS send | Logical deadline, **no** remote attempt |
| 26 | Logical deadline expires after AS attempt | Correct final outcome, no fake response |
| 27 | One remote attempt success | Counter attempts=1, Timer count=1 |
| 28 | One remote attempt timeout | Attempts timeout=1, Timer count=1 |
| 29 | One remote rejection `BadOpaqueTokenException` | Rejected count=1, timeout=0 |
| 30 | One remote error without timeout cause | remote_error=1, timeout=0 |
| 31 | One logical check cache miss success | Logical checks=1, remote attempt=1 |
| 32 | One logical check verified cache hit | Logical checks=1, remote attempt=0 |
| 33 | Cache expired then remote call | Cache expired/miss metric, remote attempt=1 |
| 34 | 3 retries timeout then success (4 attempts) | Attempts=4, final logical success=1 |
| 35 | Retry scheduled but deadline before send | Do not count planned retry as attempt |
| 36 | Retry exhaustion timeout | One final logical unknown, multiple true attempts |
| 37 | Retry AS `active:false` | No pointless retries |
| 38 | Retry AS HTTP 401 caller auth | No retry storm |
| 39 | Nested HTTP and outer retry both enabled | Test detects amplification exceeding budget |
| 40 | Circuit breaker open before AS call | Circuit reject=1, remote attempts=0 |
| 41 | Bulkhead denies request | Bulkhead reject=1, remote attempts=0 |
| 42 | Pool pending spikes while AS p95 is low | Stage/pool metric reflects bottleneck |
| 43 | Cache hit ratio high, AS remote timeout increases | Dashboard still shows AS timeout |
| 44 | Cache expires during AS outage | Logical unknown rises, fail closed |
| 45 | Circuit opens causing remote timeout count to drop | Dashboard does not falsely report healthy |
| 46 | Cache entry lives past `exp` | Security test fail, deny |
| 47 | Cache entry lives past TTL | Reject/revalidate, no stale allow |
| 48 | Cache key uses only raw token across two RSs | Security test cross-RS cache fail |
| 49 | Cached Orders result used by Billing | Audience validation deny |
| 50 | Cached tenant A result used by tenant B | Tenant isolation deny |
| 51 | AS revokes, cache still within TTL | Measure lag per security SLO |
| 52 | AS revokes, cache expired | AS active:false, method not reached |
| 53 | Revocation invalidation arrives before delayed active response | Do not reinsert stale entry |
| 54 | Cache event lost/multi-region lag | Freshness alert or clear fallback policy |
| 55 | Cache stampede 100 same-token requests | Bounded AS calls/singleflight if used |
| 56 | Cold cache after rollout | AS QPS/pool spikes are measured |
| 57 | Credential rotation error only at Billing | AS HTTP 401 metric isolated to Billing |
| 58 | DNS issue on one pod | Region/pod-level telemetry has evidence |
| 59 | AS region outage | RS+AS profile aggregation detects blast radius |
| 60 | RS HTTP error due to business DB timeout | Not miscounted as AS introspection timeout |
| 61 | N_R=0 in window | Ratio undefined/no traffic, not healthy=0 |
| 62 | Exporter/scrape down | No-data/up alert |
| 63 | No timeout series created | Zero handling matches label context |
| 64 | One timeout/3 attempts | Low-volume gating, avoids noisy percent alert |
| 65 | 100 timeouts/1000 attempts | Ratio 10% with right denominator |
| 66 | 3 timeouts per one logical check | Remote numerator 3, logical numerator 1 |
| 67 | AS retries create 9 attempts from one request | Amplification metric catches the bug |
| 68 | Prometheus Counter exported | `_total` per naming setup |
| 69 | Timer export has `_sum/_count` | Units seconds, accurate count |
| 70 | Timer histogram without buckets enabled | Do not run fake `histogram_quantile` |
| 71 | Histogram enabled, buckets have `le` | PromQL quantile valid |
| 72 | p95 aggregated across multiple pods | Use `sum by(le, ... )` before quantile |
| 73 | Average latency uses `_sum/_count` | Do not use sum of p95 |
| 74 | Duration timer records only successes | Test catches missing failed durations |
| 75 | Label `rs` bounded config | Registry accepts only approved values |
| 76 | Label `as_profile` taken from client input | Test blocks untrusted dynamic label |
| 77 | Raw Bearer placed as metric tag | Canary scan fail |
| 78 | Raw token HMAC/fingerprint placed as tag | Security/cardinality test fail |
| 79 | Email/subject ID metric label | Privacy test fail |
| 80 | Unlimited tenant_id label | Cardinality test fail |
| 81 | Full introspection URL label | Privacy/cardinality test fail |
| 82 | request_id/trace_id metric labels | Cardinality test fail |
| 83 | AS client Basic secret appears in trace | Redaction test fail |
| 84 | APM captures introspection POST form | Redaction test fail |
| 85 | Exception message contains `token=...` | Do not export message |
| 86 | Safe trace ID exemplar | Restricted trace access, no token |
| 87 | `Server-Timing` leaks private AS host | Public response security test fail |
| 88 | AS timeout public response echoes token | Security test fail |
| 89 | AS timeout, no cache | No authenticated principal |
| 90 | AS timeout and valid cache per policy | Scope/audience/expiry still enforced |
| 91 | DPoP token cache hit but wrong proof | Deny current request |
| 92 | mTLS-bound token wrong certificate | Deny |
| 93 | MeterRegistry recording throws | Authn result/exception is not turned into allow |
| 94 | Histogram with 1,000 unbounded tags | Cardinality budget/security test fail |
| 95 | Configured readTimeout > HTTP deadline | Budget contract test fail |
| 96 | Retry+backoff exceeds overall deadline | Budget test fail |
| 97 | Alert timeout ratio high but no traffic | Alert gating/no-data behavior accurate |
| 98 | Circuit open, logical unknown high | Alert fires even when remote timeouts=0 |
| 99 | Revocation lag exceeds SLO even with low AS timeouts | Security freshness alert |
| 100 | Full raw Bearer + AS fault + method test | No principal, no side effect, safe error |

### Recommended Test Layers

**A — Unit instrumentation:** Mockito `OpaqueTokenIntrospector` + `SimpleMeterRegistry` checking counter/timer/outcome/throwable preservation.

**B — HTTP transport contract:** Test real AS endpoint in synthetic environment, fault injection for read/connect/pool/deadline, validate `active`/status; do not always mock the HTTP client.

**C — Spring Security full chain:** Raw Bearer from client → filter → validated introspector → permission check; timeout does not reach controller/domain handler.

**D — Resilience:** Retry/circuit/bulkhead/cache singleflight, fake Clock/Ticker, TTL/revocation policy, and no stale allow.

**E — Metrics exporter:** Prometheus exposition, histogram buckets, PromQL recording/alert rules; do not assume all counters are built-in.

**F — Security/privacy:** Synthetic canaries through proxy/log/APM, cardinality control, and no credentials or PII in series labels.

### Acceptance Criteria for the Orders Endpoint

```text
Given raw Bearer token T and protected GET /api/orders/42:

If AS returns verified active and resource checks pass:
  -> SCOPE_orders:read plus domain ACL decide access

If AS returns verified inactive:
  -> no authenticated principal, invalid token response
  -> timeout counter does NOT increase

If AS times out and cache miss/expired:
  -> no authenticated principal
  -> remote timeout counter increases by true attempt count
  -> logical unknown timeout count increases once
  -> HTTP result follows safe dependency contract
  -> Orders handler/repository calls = 0
  -> logs/labels/traces contain NO raw token or RS secret

If circuit opens before outbound call:
  -> no remote attempt, no remote timeout increment
  -> circuit/unknown counters explain user impact
```

**Do not assert only HTTP status**: internal states (attempt, retry, cache, circuit, logical decision) and actual permissions must match.

## 43. Production Checklist for Timeout Metrics

### Metric Definition and Implementation

- [ ] Metric ownership clearly defines **remote attempt**, **logical verification**, and **protected HTTP request**.
- [ ] Remote attempts count **every actual outbound call**, including retries.
- [ ] Logical check has only **one final outcome**, not counting retries multiple times.
- [ ] Counter `outcome` distinguishes success, rejected, timeout, and remote error.
- [ ] AS HTTP 401/429/5xx are classified separately, not automatically called timeout.
- [ ] Verified `active:false` is treated as a valid AS protocol result, not a timeout.
- [ ] Timer records latency for successes/failures/timeouts within the defined boundary.
- [ ] Histogram bucket units are seconds and fit the authn deadline/SLO.
- [ ] Prometheus `_count/_sum/_bucket`/`_total` are verified through a real exporter.
- [ ] Tokens, subjects, emails, client secrets, and unbounded tenant IDs **are not metric labels**.
- [ ] `as_profile`/`rs`/`region`/`outcome` use allowlisted bounded values.
- [ ] HTTP client transport stage is labeled only when there is typed evidence.
- [ ] Exception messages are not parsed to classify timeouts or used as metric labels.
- [ ] MeterRegistry failures must not alter authn/authorization decisions.
- [ ] No-data/scrape health and low-traffic behavior are defined.
- [ ] PromQL examples, recording rules, and tests exist after Micrometer upgrades.

### Timeouts and Resilience

- [ ] Connect/read/pool/overall timeouts **are genuinely configured** on the HTTP client.
- [ ] Deadline is calculated on the end-to-end authn operation, including retries/backoff.
- [ ] Retries apply only to transient network/server outcomes permitted by policy.
- [ ] AS `active:false`, wrong audience, and AS caller credential 401 are not blindly retried.
- [ ] No nested retries creating amplification beyond budget.
- [ ] Circuit breaker/bulkhead/pool metrics exist separately, not merged into timeouts.
- [ ] When circuit opens, remote attempt metrics drop while logical unknown is measured.
- [ ] Cache verified hit/miss/expired are measured separately.
- [ ] AS outage/cache miss does not fail-open.
- [ ] Retry/circuit are tested under AS slow/overload and rolling deployments.
- [ ] Dependency AS failover only goes to allowlisted trust domains, not introspecting tokens at arbitrary ASs.

### Security Freshness and Privacy

- [ ] Resource Server checks issuer/audience/scope/expiry/tenant per the AS–RS contract.
- [ ] Cache TTL does not exceed `exp` when present and does not exceed revoke freshness SLO per policy.
- [ ] Invalidation event/revocation race has tests.
- [ ] Multi-RS/tenant cache keys are partitioned by AS/resource/policy.
- [ ] Sender proof mTLS/DPoP verifies the current request even on cache hit.
- [ ] User/object-level ACL still runs when remote introspection is cached.
- [ ] Raw Bearer, AS Basic secrets, and refresh tokens are absent from logs/traces/metrics.
- [ ] HTTP errors do not leak AS endpoints, internal caller credentials, or full introspection responses.
- [ ] `request_id` is used for restricted log correlation, not as a metric label.
- [ ] Trace sampling and exporters do not replace redaction.
- [ ] Synthetic credential canary scans exist in CI/staging/monitoring tests.
- [ ] Prometheus/trace access controls and retention are reviewed per data classification.

### Dashboards, Alerting, and Operations

- [ ] Dashboard AS remote timeout rate has the right **attempt denominator**.
- [ ] Dashboard logical unknown rate has the right **logical-check denominator**.
- [ ] User-facing HTTP impact is not inferred from 401 counts.
- [ ] Remote attempts/s, cache hit %, retry amplification, pool pending, and breaker state are present.
- [ ] p95/p99 latency exists for both remote and logical authn.
- [ ] Alerts combine ratio, absolute count, and traffic volume.
- [ ] No-data/scrape failures are tracked separately.
- [ ] Synthetic AS probes exist without using production tokens if needed.
- [ ] Alerts have annotations for rollout/AS credential rotation events.
- [ ] Security revocation-to-deny SLO is reviewed alongside availability SLO.
- [ ] Runbook clearly specifies pool/connect/TLS/read/overall error triage.
- [ ] Runbook forbids fail-open, infinite stale-while-error, and enabling raw body logging.
- [ ] Tests exist for alerting when circuit breaker is open while remote timeout=0.
- [ ] Postmortem template separates AS vs. RS vs. user impact and security freshness.
- [ ] Success is not declared merely because timeout counters dropped after increasing TTL/cache.

## 44. 28 Self-Check Questions on Timeout Metrics

**1. Why do opaque access tokens need introspection timeout metrics?**

Because the RS typically has to call the AS via RFC 7662 to obtain trusted state/metadata on cache misses; network, pool, AS overload, and deadlines directly affect whether the RS can verify the token within the allowed time.

**2. Does an AS timeout mean the token is expired or revoked?**

No. **Timeout is unknown**, with no evidence whether the token is inactive or active. Without a valid, non-expired verified cache entry permitted by policy, the RS must fail closed.

**3. Should AS `HTTP 200 {"active":false}` increment the timeout counter?**

No. This is a valid protocol response concluding the token is not active/not available in the AS caller context, not a network timeout.

**4. Does AS returning HTTP 401 to the RS introspection client mean the user access token expired?**

No. That is usually a credential/permission error of the **RS caller**. It needs an `as_client_auth_error` metric, not automatic classification as timeout or expired token.

**5. How do `read_timeout` and `connect_timeout` differ?**

Connect timeout occurs when a connection cannot be established within the limit; read timeout occurs when waiting for bytes/response from the connection/HTTP exchange exceeds the limit. The exact stage depends on transport instrumentation.

**6. What does `pool_acquire_timeout` tell us?**

The HTTP client failed to acquire a connection from the pool within the allowed time. The cause may be RS-side saturation or a connection leak, not necessarily slow AS processing.

**7. Why is `overall_deadline` needed in addition to `readTimeout`?**

Because a request can spend time in pool, DNS, TLS, connect, parsing, and retries; limiting only each read does not prevent total time from exceeding the user-facing SLA.

**8. What denominator does the remote-attempt timeout ratio have?**

The number of **initiated outbound introspection attempts** in the same window, **including retries**. Do not divide timed-out attempts by total HTTP requests.

**9. What denominator does the logical-check timeout impact ratio have?**

The number of logical token verifications performed by the RS, including cache hits and cache misses per the metric definition. Each check has one **final outcome**, even if there are multiple remote attempts.

**10. One logical call retries 3 times and all time out; how much should be incremented?**

**Three** remote-attempt timeout events, but **one** final logical unknown-timeout event if this is a single logical check.

**11. Why not use the HTTP 401 rate as the AS timeout rate?**

401s may be invalid credentials/wrong audience/expired; AS timeouts may be mapped to 401 or 503 depending on framework/custom handlers. You need typed causes at the authn adapter.

**12. Is a cache hit counted as a remote introspection attempt?**

No. A cache hit is a logical verification using previously verified metadata; there is no new outbound AS call.

**13. Why can the timeout ratio drop when the system gets worse?**

The circuit breaker opens and blocks outbound attempts, causing remote timeout counts to drop, while the number of logical verifications without a verified state may rise.

**14. Do circuit breaker open and AS read timeout share the same metric?**

No. Circuit open is a rejection **before the outbound call**; read timeout is a remote attempt that did not receive a response within the deadline.

**15. How does `Counter` differ from `Timer`?**

Counter counts cumulative events; Timer records count and duration (and optionally histograms). To get p95/p99, you need a duration histogram/appropriate configuration, not just a Counter.

**16. What data does Prometheus `histogram_quantile` need?**

`_bucket` time series with the `le` label, properly aggregated (e.g., `sum by(le, rs, as_profile)`). A Timer that does not publish buckets will not satisfy the query.

**17. Can you average the p95 across multiple pods to get the cluster-wide p95?**

Not reliably. You must aggregate histogram buckets before computing quantiles; averaging pod-level percentiles does not produce an accurate global percentile.

**18. Why should metric labels not contain raw tokens or `sub`?**

Bearer tokens are replayable credentials; subject is identifying data/PII, and both cause high cardinality. A metrics backend is not a token vault.

**19. Should request ID/trace ID be used as metric labels?**

No. They are usually unique per request and cause cardinality explosion; use them in restricted traces/logs or exemplars per policy.

**20. Can exception messages be parsed to determine the timeout stage?**

Not reliably. Messages vary across libraries/languages and may contain secrets; use typed exceptions/HTTP transport hooks, and tag `unknown` if unknown.

**21. Why measure duration with `System.nanoTime()` instead of `Instant.now()`?**

Because `nanoTime()` is suited for monotonic elapsed time measurement within the same JVM, unaffected by wall-clock adjustments like real-time clocks.

**22. If `rate` has no time series due to no traffic, should 0% be displayed?**

Not automatically. A denominator of 0 makes the ratio undefined; distinguish between no traffic, no scrape, and zero observed failures.

**23. Why do alerts need both ratio and count?**

One timeout out of three attempts produces 33%, which can trigger noisy alerts under low traffic. Volume gating and longer windows help reveal real impact.

**24. How do you distinguish a genuinely slow AS from a congested RS pool?**

Compare AS server processing latency with RS-observed remote duration, pool pending/acquire time, concurrency, and typed transport stage metrics.

**25. Can increasing cache TTL from 10 seconds to 15 minutes "fix" timeouts?**

It reduces remote AS calls, but can extend revocation lag, allowing revoked tokens to remain accepted. You must evaluate `exp`, invalidation, and the revoke SLO first.

**26. Does a DPoP/mTLS sender-bound token need proof verification on an introspection cache hit?**

Yes. A cache hit does not verify the sender proof of the current HTTP request. Verify proof/binding per RFC/profile at the request boundary.

**27. Can comprehensive timeout metric testing only mock `OpaqueTokenIntrospector`?**

No. Unit mocks verify Counter/Timer/cause classification; you need AS HTTP stubs/transport fault injection to prove real timeouts, exporter/PromQL tests, and raw Bearer security integration.

**28. During an AS outage, what three things must the system guarantee?**

**Do not authenticate unknown tokens**, **accurately observe and classify the dependency failure**, and **do not leak tokens/RS credentials/PII via labels, logs, or HTTP errors**; while keeping retries/circuits/caches bounded and compliant with security freshness.

## Key Takeaways

**Timeout metrics are a multi-level measurement system**, not just a single counter. In OAuth 2.0 opaque tokens, remote AS introspection attempts, logical token verifications, and protected HTTP requests have **different denominators**. A logical check may hit the cache, retry multiple remote attempts, or be rejected by a circuit breaker before calling the AS. Therefore, measure **remote timeout ratio, logical unknown impact, user-facing HTTP impact, latency histograms, and cache/retry/circuit/pool metrics** together.

**Keep protocol distinctions accurate:** `active:false` from RFC 7662 is verified inactive; AS client credential 401, 429/5xx, TLS/DNS/read/connect timeouts, and malformed response schemas are distinct causes. Timeout is **unknown**, and must not be turned into `active:true` or `active:false`. When there is no valid, non-expired verified cache entry matching AS/RS/audience/policy, the Resource Server must **fail closed** and create no principal. A long cache TTL can make p95 look prettier, yet **must not break revocation freshness and sender binding**.

**A safe dashboard includes both reliability and security signals.** Use bounded, low-cardinality labels; never record raw Bearer tokens, client secrets, `sub`, emails, or unbounded tenant identifiers in metrics/logs/traces. Alerts must consider **volume, ratio, no-data, circuit state, and security SLOs**. Test with `SimpleMeterRegistry`, AS HTTP stubs, fault injection, raw Bearer integration, synthetic canaries, and postmortems by failure stage. Only when both **measuring accurately** and **not granting unauthorized access** is observability useful.

### References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`/`scope`/`aud`/`exp`, Resource Server caller authorization, and caching.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer authentication, `WWW-Authenticate`, `invalid_token`, and `insufficient_scope`.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): audience restriction and protecting access tokens.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation and propagation trade-offs.
- [RFC 8705 — OAuth 2.0 mTLS Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained token checks.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): request-specific possession proof, replay restrictions.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, scope mapping, and trusted AS metadata.
- [Spring Boot — Production-ready Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer/Actuator integration, meters, and exporters.
- [Micrometer — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): Counter semantics.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): `Timer`, `record`, time units, and histogram publishing.
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): percentile histogram trade-offs and distribution.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): histogram aggregation and quantiles.
- [Prometheus — Querying Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`.
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alert expressions and rule evaluation.
- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): safe trace/metric attributes, semantic convention versioning.
- [OpenTelemetry — Collector](https://opentelemetry.io/docs/collector/): processing/export boundaries; does not replace redaction at the source.

**Technical Note:** Metric names, PromQL expressions, numeric SLO/timeout examples, and Java snippets in this article are **illustrative design**. Spring Boot, Spring Security, Micrometer, Prometheus exporter, HTTP client transports, and OpenTelemetry semantic conventions vary by version. When applying them, align AS profiles, schema/timeout exceptions, actual retry layers, Prometheus histogram buckets, cache ownership, and end-to-end tests. This article **completes the content authoring STEP 4**; Gradle has not been run, the codebase outside assigned files has not been accessed, and it does not replace **domain Content QA STEP 6**.
