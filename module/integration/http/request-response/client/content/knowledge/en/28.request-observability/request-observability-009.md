# Alerting on Dependency Timeouts, Connection Errors, and Latency

An ordering system may keep returning HTTP `200 OK` on its own endpoint while spending 4.8 out of 5 seconds waiting on the Payment API. At low traffic, errors appear merely as occasional timeouts. Under load, requests wait for pool connections, retry repeatedly, pile up in worker queues, and degrade the entire service. Alerting only on “high CPU” or “app HTTP 500 rate” notifies operations **after customers are already experiencing delays**.

This lesson belongs to the **Request Observability** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module. The module focuses on designing reliable HTTP clients: URIs, headers, methods, responses, authentication, timeouts, retries, connection pooling, error handling, observability, and abnormal network testing on JDK `HttpClient` and Spring `RestClient`/`WebClient`. Here, the specific goal is building **actionable alerts** for timeouts, connection failures, and latency per outbound HTTP dependency — instead of merely collecting logs and metrics and hoping on-call engineers notice.

> **Principle:** Alerts must describe impact on a **specific business flow or SLO**, backed by a traffic denominator, observation window, grounded thresholds, and an explicit owner. Timeouts, connection errors, and latency are distinct signals; never collapse them into one `UNKNOWN_ERROR` label or let HTTP 5xx stand in for all network failures.

Endpoint names, systems, thresholds, and Prometheus examples in this lesson are **illustrative**. Before deploying to production, measure your baseline, verify the exact metric names and labels emitted by your Micrometer/Spring/Reactor Netty versions, and calibrate against provider SLAs and product SLOs.

## 1. What Are We Alerting On?

An outbound HTTP call can exhibit one of three main symptom groups:

| Symptom group | Typical observations | Practical meaning |
| --- | --- | --- |
| **Timeout** | `HttpTimeoutException`, connect timeout, response timeout, read-idle timeout, deadline exceeded | A phase or request failed to finish within its configured limit |
| **Connection error** | DNS resolution error, `ConnectException`, TLS handshake failure, connection reset/EOF, pool acquisition timeout | Could not establish or maintain a reliable communication channel |
| **High latency** | Rising p95/p99 latency, growing queue/pool pending waits, retries stretching end-to-end duration | Calls may still succeed yet are slow or nearing timeout |

Beyond those three groups, track **HTTP response statuses**: `429`, `502`, `503`, and `504` indicate rate limits or upstream errors even though the client **received an HTTP response**. Conversely, DNS errors typically **have no HTTP status**. Therefore, `status=500` must never be assigned when no response arrived.

### Alerts Must Be Actionable

A good alert answers five questions:

1. **Who is impacted?** Which business endpoint, allowed tenant scope, checkout flow, or product catalog?
2. **Which dependency is failing?** Payment API, Inventory API, CRM, token service, proxy, or internal DNS?
3. **What is the current impact?** Logical failure rate, p95/p99 breaching deadlines, queue backlog, or degraded optional enrichment?
4. **What is the evidence?** Request count in the window, error ratio, histogram, saturation, traces/error classes.
5. **Who acts and how?** On-call owner, dashboard, runbook, load shedding, rollback, or contacting the provider.

An alert saying “connection error detected” on every single DNS blip generates hundreds of useless notifications. An alert saying “Payment provider connection errors at 28% over 10 minutes affecting 680 attempts, breaching order checkout SLO, owner `integration-oncall`” is immediately actionable.

## 2. HTTP Request Lifecycle: Which Phase Timed Out?

Duration of a logical outbound call is more than server compute time. It can include:

```mermaid
flowchart LR
    A["Caller starts logical operation"] --> B["Wait for connection pool / queue"]
    B --> C["DNS resolution"]
    C --> D["TCP connect"]
    D --> E["TLS handshake"]
    E --> F["Write request headers/body"]
    F --> G["Wait for response headers / first byte"]
    G --> H["Read response body + decode"]
    H --> I["Map/validate domain response"]
    I --> J["Finish operation / retry/reconcile"]
```

An idle pooled connection can **skip DNS/TCP/TLS for that attempt**, yet the logical call can still stall on pool acquire, server response, body read, or parsing. HTTP/2 multiplexes multiple streams over one connection; never use “TCP connection count” as a sole proxy for “concurrent in-flight HTTP requests”.

### Error Taxonomy Useful for Alerting

| Phase / error category | Symptoms | Key distinction |
| --- | --- | --- |
| **Pool acquire timeout** | Unable to lease connection/stream within limit | Local saturation or slow provider holding slots; not necessarily DNS failure |
| **DNS error** | Hostname resolution failed; e.g., `UnknownHostException` | DNS config/cache/resolver or bad hostname; no response status |
| **TCP connect refused** | `ConnectException: Connection refused` | Endpoint/port/listener/firewall/load balancer; differs from connect timeout |
| **Connect timeout** | TCP connection failed to establish in time | Route/firewall/packet loss; differs from response timeout |
| **TLS handshake/certificate** | `SSLHandshakeException`, trust/hostname mismatch | Cert expiry/chain/SNI/proxy; rarely fixed by aggressive retries |
| **Write timeout/error** | Failed to send full request body or socket closed | For side-effecting POSTs, remote outcome may be `UNKNOWN` |
| **Response header timeout** | Request sent, headers not received in time | Slow provider, queue/load; does not prove unexecuted |
| **Read/idle timeout** | Body stalled mid-transfer | May already have received `200`, yet payload is incomplete |
| **Total deadline exceeded** | Whole operation exhausted budget including retries/backoff | Business orchestration issue, not necessarily one network timeout |
| **Connection reset/EOF** | Socket closed abruptly, lost response or truncated body | For HTTP writes, side effects may already have committed |
| **HTTP 408/429/504** | Received an HTTP response from server/proxy | Not identical to client-side timeout exceptions; check contract and `Retry-After` |
| **Cancelled by caller** | Request/publisher aborted | Often normal user navigation; do not blindly count as provider outage |

**One exception type does not always identify the phase.** The same `IOException` can be thrown during connect, body read, proxy reset, or JSON parsing wrappers. Prefer labels from transport/API phases and explicitly classified cause types; never regex `exception.getMessage()` into metric labels.

### Suggested Result Set

```text
result:
  success
  http_4xx_expected
  http_4xx_unexpected
  http_429
  http_5xx
  connect_timeout
  response_timeout
  read_timeout
  total_deadline
  pool_acquire_timeout
  dns_error
  connect_error
  tls_error
  connection_reset
  cancelled
  contract_error
  unknown_error
```

This is an **illustrative catalog**. In Prometheus, keep `result` values **bounded and governed**. Never put exception messages, arbitrary exception classes, raw paths, or user IDs into labels. Categories can be consolidated when dependencies are numerous, yet avoid merging `timeout` and `http_5xx` if they follow different runbooks.

## 3. Units of Measurement: HTTP Attempt, Logical Operation, and User Impact

Clicking “Place Order” once may produce:
- one successful HTTP attempt to the Payment API;
- or attempt 1 times out, attempt 2 returns `503`, attempt 3 returns `201`;
- or an attempt cancels because the caller deadline expired;
- or a POST sent bytes and lost the response, leaving business outcome `UNKNOWN`.

Looking only at HTTP **attempts**, operations sees a 1/3 success rate even though the final operation succeeded. Conversely, final operation success may look healthy thanks to retries while latency and provider load tripled.

### Two Metric Layers That Must Stay Separate

| Layer | Counter / timer | Used for |
| --- | --- | --- |
| **Attempt-level** | One outcome per **HTTP request attempt** | Catching DNS/TLS/pool/connect/read errors, upstream statuses, saturation |
| **Operation-level** | One terminal outcome per **logical business call** after retries/fallbacks/reconciliation | Measuring caller-impacting SLOs: succeeded, failed, pending, deadline |
| **Route-level ingress** | Application's own inbound HTTP API | Linking downstream faults to user experience |
| **Dependency health** | Synthetic checks, TLS expiry, rate-limit quota | Early detection during low traffic |

Example:

```text
checkout operation O-42:
   payment attempt 1 -> response_timeout
   payment attempt 2 -> http_503
   payment attempt 3 -> success
Result:
   outbound attempts: 3
   connection/timeouts: 1
   HTTP 503: 1
   logical operation: success
   extra latency/backoff: 1.4 s
   provider request amplification: 3x
```

Attempt error ratio = 2/3; logical operation error ratio = 0/1. **Both are useful and answer different questions.** Never divide attempt failures by logical operations—the ratio can exceed 100%.

For side-effecting POSTs, a transport timeout is not `payment_failed`. Metrics can emit `attempt_result="response_timeout"` and `operation_outcome="unknown"` until reconciliation confirms. Never fire a “Payment failure” alert from any arbitrary `IOException`.

### Denominator and Traffic Gating

Suppose Inventory API receives 2 calls in 5 minutes and 1 times out: a 50% timeout rate sounds catastrophic yet is **too small a sample** to declare a provider-wide outage. Meanwhile, Payment API handling 100,000 calls/5m at a 1% timeout rate affects **1,000 requests**.

Always consider:
- absolute request volume in the window;
- error ratio over total requests sharing the same definition;
- observation window length;
- workflow criticality and error budget.

Low-traffic sources need **synthetic probes or longer-window counts** rather than silently disabling alerts due to low sample counts.

## 4. Separating Client-Perceived Latency from Provider Latency

HTTP latency depends entirely on **start and end markers**:

| Metric | Start → end | Watch out for |
| --- | --- | --- |
| `pool.acquire.duration` | Wait for slot starts → slot granted | Measures client-side saturation |
| `connect.duration` | Connection creation → connect complete | Skipped on connection reuse |
| `tls.handshake.duration` | TLS start → handshake complete | Not per-request on keep-alive |
| `time_to_first_byte` | Request sent → first response byte | Excludes reading body |
| `http.attempt.duration` | Attempt starts → response body consumed/closed per contract | Can be very long for streaming |
| `http.headers.duration` | Attempt starts → response headers | Stopping at headers undercounts slow bodies |
| `logical.operation.duration` | Business action starts → success/fail/`UNKNOWN` per policy | Includes attempts, queues, backoff, fallbacks, mapping |
| `business.sla.duration` | User action → useful business response | Includes ingress, DB, HTTP, serialization/UI slice |

With `HttpResponse.BodyHandlers.ofInputStream()`, `HttpClient.send()` can return **before the app reads the body**. Stopping the timer right after `send()` underreports latency when the provider drips the body slowly. Conversely, a 2 GiB stream download needs its own throughput/duration SLO rather than sharing a threshold with a 2 KiB JSON GET.

### Histograms Instead of Simple Averages

Suppose 99 requests take 60 ms and 1 request takes 8 seconds:

- Mean latency ≈ 139 ms.
- p95 ≈ 60 ms.
- p99 depends on percentile definition, yet the long tail still severely hits one user.
- That 8-second request badly breached a 2-second deadline even though the mean looked fine.

Never rely solely on mean latency alerts. Align with SLOs by tracking:
- fraction of requests **exceeding 1 second** (threshold SLI);
- p95/p99 latency via histograms;
- timeout ratios and absolute counts;
- logical operation latency showing retry impact.

**p95 alone can miss rare severe failures**, while p99 with few samples fluctuates wildly. Prefer histogram distributions, traffic gating, and multi-window burn rates, paired with raw traces for extreme outliers.

### Histogram Buckets and Percentile Calculation

Prometheus classic histograms emit `..._bucket{le="..."}`, `..._count`, and `..._sum`. `histogram_quantile(0.95, ...)` estimates p95 from buckets, **not exact per-request measurements**. Place bucket boundaries near SLO thresholds (e.g., 0.1, 0.25, 0.5, 1, 2, 5 seconds) to measure threshold breaches accurately; sparse buckets distort p95.

Never average per-instance p95s to compute cluster p95. Sum **bucket rates** by `le` first, then apply `histogram_quantile`. Native histograms use slightly different queries; examples below use **classic histograms**.

### Latency Thresholds Must Vary by Dependency and Operation

A 100 ms token-exchange service should not share thresholds with a 30-second report-export API. Group by contract:

| Dependency / endpoint group | Meaning | Illustrative SLO target |
| --- | --- | --- |
| Payment authorization | Critical synchronous | 99% logical operations under 2 s |
| Inventory lookup | Synchronous enrichment | 95% attempts under 500 ms |
| CRM search | Read-only | 95% under 1.5 s |
| Bulk export | Batch/streaming | 2-minute deadline, throughput/size cap; do not share GET JSON p95 |
| Async job submission | Accepted, not finished | Separate time-to-accept from time-to-business-completion |

Values above are **illustrative only**; calibrate with real baselines and business SLAs. If one endpoint serves two vastly different response-size modes, split low-cardinality `operation` labels or define separate SLOs.


## 5. SLIs, SLOs, and Error Budgets Before Setting Thresholds

An **SLI** (Service Level Indicator) is the measured quantity, such as the fraction of logical payment operations completing validly within deadline. An **SLO** (Service Level Objective) is the target for that SLI over a window, e.g., 99.9% over 30 days. The **error budget** is the permitted deviation from target. These differ from a provider's legal SLA.

Example:

```text
Payment authorization SLO: 99.9% eligible logical operations
                           succeed within 2 seconds
Measurement window:        rolling 30 days
Error budget:              1 - 0.999 = 0.001 = 0.1%
Bad operation:
   - terminal FAILED, or
   - exceeded 2-second useful-response deadline, or
   - unresolved UNKNOWN when business deadline has passed
Excluded (by explicitly published eligibility policy):
   - caller sent invalid payload / lacked permissions,
   - requests cancelled before attempting provider for user reasons
```

**Define eligibility before measuring**—never cherry-pick failing requests out of the denominator after the fact to beautify SLOs. If users receive `202 Accepted` while business expects “paid”, do not count `202` as completed business success; measure **time-to-accept** and **time-to-payment-confirmation** as two separate SLIs.

### Error Ratio Formula

\[
\text{errorRate}(W)=
\frac{\text{eligible logical operations failed or over deadline in window }W}
     {\text{all eligible logical operations in window }W}
\]

For a 99.9% SLO, error budget fraction `B = 0.001`. Burn rate:

\[
\text{burnRate}(W)=\frac{\text{errorRate}(W)}{B}
\]

Suppose in the latest window, 2% of eligible operations fail:

\[
\text{burnRate}=\frac{0.02}{0.001}=20
\]

Sustained for 1 hour, this burns roughly `20 / 720 ≈ 2.78%` of the 30-day error budget (30 days = 720 hours), assuming steady traffic/eligibility. This is a **time-and-budget-based model estimate**, not the percentage of monthly customers impacted.

### Multi-Window, Multi-Burn-Rate

A common starting point uses paired windows:

| Burn rate | Long window | Short window | 30-day budget burned if sustained across long window |
| --- | --- | --- | --- |
| 14.4× | 1 hour | 5 minutes | ~2% of budget |
| 6× | 6 hours | 30 minutes | ~5% of budget |
| 1× | 3 days | 6 hours | ~10% of budget |

These pairs **illustrate time-based modeling** for a 30-day SLO and do not fit every workload automatically. Requiring **both long and short windows** to exceed the threshold catches active incidents while preventing lingering alerts after recovery.

For low-volume dependencies, 14.4× burn over 5 minutes is too noisy or lacks samples. Substitute event counts, synthetic probes, longer windows, or business-impact alerts.

### When to Alert on SLOs vs. Symptoms?

- **Page on-call** when user/business SLO budget burns rapidly or a critical path is blocked.
- **Warning/ticket** when p95 rises or DNS/connect errors appear while retries/fallbacks still keep user experience within SLO.
- **Preemptive alert** when pool pending or connection saturation climbs, even with few current HTTP errors, as deadline breaches are imminent.
- **Security alert** for invalid certificates, unapproved origins, or auth misconfigurations; never suppress under performance rules.
- **Synthetic failure** for critical low-traffic APIs lacking denominator volume.

Do not force every alert into SLO burn-rate math: an expiring TLS certificate needs an alert on **remaining cert validity**, not waiting until user requests start failing.

## 6. Designing Alert Thresholds: Ratios, Absolutes, Windows, and Severity

A minimal production alert rule should specify:

```yaml
name: Payment outbound timeout rate
signal: ratio(timeout_attempts / total_attempts)
dimension: payment provider, stable operation
short_window: 5m
long_window: 30m
threshold: 3%       # illustrative; calibrate to baseline/SLO
minimum_samples: 50 # prevent 1 failure out of 2 requests from paging
severity: warning
owner: integration-oncall
runbook: https://runbooks.example/payments/outbound-timeouts
```

This is an **alert specification template**, not a complete PrometheusRule CRD or PromQL file. Calibrate thresholds against traffic, provider SLAs, retry behavior, business criticality, and past incidents.

### Suggested Alert Matrix

| Signal | Example condition | Severity | Action |
| --- | --- | --- | --- |
| Payment logical operation SLO burn | 14.4× over 5m and 1h, sufficient samples | **Page** | Check checkout failure rate, fallback/kill switch, provider status |
| Dependency timeout attempts | >3% over 5m, ≥50 attempts, sustained 15m | Warning/Page per impact | Check phase and source deadline |
| DNS/connect/TLS failures | >5% attempts over 5m, ≥50 attempts | Page if critical | Check resolver, routing, cert, target |
| Pool acquire timeout | >1% attempts or fast-growing queue | Warning/Page | Check pool, leaked bodies, concurrency, dependency latency |
| p95 latency | >1s sustained 10m, ≥100 samples/5m | Warning | Compare baseline, pool pending, upstream TTFB |
| Critical p99 latency | >2s, sufficient volume, user SLO impacted | Page | Prioritize root-cause via spans/attempts |
| `429` / rate limit | >2% attempts + retry queue/backoff growing | Warning | Lower concurrency, check quota and `Retry-After` |
| Provider 5xx | >5% attempts, sufficient samples | Warning/Page | Check provider status, circuit breaker |
| Circuit breaker open | ≥N consecutive triggers or critical outage | Warning/Page | Check upstream outage; never force-close breaker |
| Missing telemetry | `up=0` sustained, exporter stops emitting | Monitoring alert | Inspect scrape/exporter pipeline |
| No requests | Meaningful only when traffic is **expected** | Warning | Check cron/scheduler/traffic path; do not assume provider down |
| Synthetic probe fails | 3/5 probes fail with route/region relevance | Page if critical | Isolate endpoint/config/outbound network |
| TLS cert expiring soon | Provider/egress cert nearing expiry | Ticket/Page by lead time | Renew trust/cert before outage |

**Never page solely on rising p95** when traffic is tiny, user SLOs are unaffected, and no action exists. Conversely, for critical low-traffic services, TLS or token-expiry failures still require dedicated alerts instead of meaningless p95s.

### Hysteresis, `for`, and Noise Control

- Use `for: 2m`, `for: 10m`, or sustained conditions to prevent threshold flapping.
- Split **critical vs. optional dependencies**: failing Inventory enrichment may degrade partially, whereas Payment capture failure blocks checkout.
- Alert on **sustained rates** and **minimum volumes**, never a single exception log.
- Separate **symptom alerts** (business SLO burning budget) from **cause indicators** (pool, DNS, TLS, 503); avoid paging 10 rules for one incident.
- Route by dependency owner/team + environment; enforce audited maintenance windows rather than broad ad-hoc mutes.
- Apply sensible cooldowns or grouping, yet **never suppress security/integrity incidents** behind performance rules.
- Verify alerts when telemetry drops; never append `or vector(0)` blindly to turn scrape failures into “0 errors”.

Good alerts are **decision triggers**; dashboards, traces, and logs supply diagnostic context rather than replacing policy-backed thresholds.

## 7. Prometheus Metric Conventions: Define Clearly Before Writing PromQL

To keep subsequent queries consistent, assume the system instruments and exports the following **custom normalized metric suite**:

| Metric (Prometheus) | Type | Low-cardinality labels | Interpretation |
| --- | --- | --- | --- |
| `outbound_http_attempts_total` | Counter | `dependency`, `operation`, `result` | Each attempt counted once on complete/timeout/cancel |
| `outbound_http_attempt_duration_seconds_bucket` | Classic histogram | `dependency`, `operation`, `result`, `le` | Duration of one attempt from start to defined outcome |
| `outbound_http_attempt_duration_seconds_count` | Histogram count | Same labels except `le` | Attempt count with duration samples |
| `dependency_operations_total` | Counter | `dependency`, `operation`, `eligible`, `outcome` | Each logical operation records **one terminal outcome** per policy/SLO deadline |
| `dependency_operation_duration_seconds_bucket` | Histogram | `dependency`, `operation`, `le` | Logical duration including retries/backoff |
| `outbound_pool_pending_acquires` | Gauge | `dependency`, `pool` | Requests waiting for a pool/stream slot |
| `outbound_pool_active_connections` | Gauge | `dependency`, `pool` | Active connections; distinct from HTTP/2 in-flight streams |
| `outbound_retries_total` | Counter | `dependency`, `operation`, `reason` | Extra sends caused by retries |
| `outbound_inflight_requests` | Gauge | `dependency`, `operation` | Attempts currently in progress |
| `dependency_probes_total` | Counter | `dependency`, `region`, `result` | Results of designed synthetic checks |

**These are lesson-defined metric names, not Spring Boot or Micrometer defaults.** Spring Boot, Micrometer, Reactor Netty, and OpenTelemetry each use distinct metric names and labels. Before copying PromQL, inspect internal `/metrics` or your metric catalog to confirm exact names and labels; if using default names like `http_client_requests_seconds_*`, adjust queries and recording rules consistently.

### Allowed `result` Labels

Assume `result` accepts only:

```text
success
http_4xx_expected
http_4xx_unexpected
http_429
http_5xx
connect_timeout
response_timeout
read_timeout
total_deadline
pool_acquire_timeout
dns_error
connect_error
tls_error
connection_reset
contract_error
cancelled
other_error
```

When an HTTP response arrives, you may add `status_class=2xx|4xx|5xx` **if** aligned with the same taxonomy. However, **never fake HTTP statuses for network errors**; network outcomes have no response code. A tag like `status="IO_EXCEPTION"` is a Micrometer-specific convention, not an HTTP status.

### Operation-Level Outcomes and SLO Eligibility

Assume operation-level conventions:
- `outcome="success"`: delivered useful business result within deadline.
- `outcome="failed"`: failed to complete per policy.
- `outcome="deadline"`: exceeded SLO time.
- `outcome="unknown"`: outcome still unresolved at SLO deadline.
- `eligible="true"`: belongs to the published SLO cohort.

**Never count a pending operation twice** (first `202` pending, then later succeeded) into the same terminal `dependency_operations_total` counter. For long-lived lifecycles, track state gauges/event counters and a separate time-to-finality SLI. Counters must handle instance restarts via Prometheus `rate()/increase()`.

### Cardinality Budget

Use `dependency="payments"`, `operation="authorize"`, `environment="prod"` rather than `uri="/payments/ORD-42"` or `customer_id="..."`. With 50 dependencies × 10 operations × 17 results × 20 histogram buckets × 100 pods, cardinality explodes quickly. Never put tenant/customer/token/idempotency key/raw URI/exception message into metric labels. Investigation IDs belong in **redacted, access-controlled traces and logs**, not time-series labels.

### Which Metrics to Emit Yourself?

- When Spring Boot Observability/Micrometer is enabled, **prefer built-in metrics** for HTTP attempts/latency and add a separate business logical operation metric.
- Never wrap a client in a custom `Timer` and export it under the built-in metric name, which **double-counts** attempts.
- Normalize labels across mixed stacks (JDK, Apache, Reactor) in a tested instrumentation layer; never lose `dependency` attribution when DNS fails before a status exists.
- Keep metrics rich enough to alert, yet lean enough for owners to maintain taxonomies; label churn breaks dashboards on upgrades.


## 8. PromQL: Computing Timeouts, Connection Errors, Latency, and Traffic Accurately

**Mandatory assumption:** the queries below reference the **lesson-defined normalized metrics** from Section 7. They do not exist automatically just by running Spring Boot; before deploying alerts, inspect `/actuator/prometheus`, your collector/exporter, and exact metric names.

### 8.1. 5-Minute Timeout Attempt Ratio

```promql
sum by (dependency) (
  rate(outbound_http_attempts_total{
    result=~"connect_timeout|response_timeout|read_timeout|pool_acquire_timeout|total_deadline"
  }[5m])
)
/
sum by (dependency) (
  rate(outbound_http_attempts_total[5m])
)
```

Pair with a **minimum denominator gate** before paging:

```promql
sum by (dependency) (
  increase(outbound_http_attempts_total[5m])
) >= 50
```

Join ratio and volume via `and on (dependency)`. For low-traffic dependencies, use probes or longer windows instead of treating 1 failure out of 2 requests as a global outage.

### 8.2. DNS / TCP / TLS / Reset Errors

```promql
sum by (dependency) (
  rate(outbound_http_attempts_total{
    result=~"dns_error|connect_error|tls_error|connection_reset"
  }[5m])
)
/
sum by (dependency) (
  rate(outbound_http_attempts_total[5m])
)
```

Never fake `status=500` on network exceptions since no HTTP response exists. Keep `pool_acquire_timeout` in the taxonomy, yet separate it from provider network errors during triage: it usually indicates **client-side saturation**.

### 8.3. Upstream 429 or 5xx Ratio

```promql
sum by (dependency) (
  rate(outbound_http_attempts_total{result=~"http_429|http_5xx"}[5m])
)
/
sum by (dependency) (
  rate(outbound_http_attempts_total[5m])
)
```

`429` usually indicates rate limiting; `502/503/504` may originate from proxies or gateways. Never fold `429` into “network timeout”, and never equate a proxy `504` response with a client-side `HttpTimeoutException`.

### 8.4. P95 Latency from Classic Histograms

```promql
histogram_quantile(
  0.95,
  sum by (dependency, le) (
    rate(outbound_http_attempt_duration_seconds_bucket{
      operation="authorize"
    }[5m])
  )
)
```

- Always retain `le` when summing histogram buckets.
- Sum bucket rates across pods/instances **before** computing quantiles.
- P95 is an estimate from buckets, not exact; align bucket boundaries near deadlines.
- Alert only with sufficient samples. P99 across 10 requests is highly unstable.
- If the metric ends at headers, it measures **headers latency**, not full-body latency. Document the time boundary explicitly.

For P99, replace `0.95` with `0.99`; never average per-instance P99s.

### 8.5. Fraction of Requests Slower Than 1 Second

With a classic histogram containing bucket `le="1"`:

```promql
(
  sum by (dependency) (
    rate(outbound_http_attempt_duration_seconds_count{
      operation="authorize"
    }[5m])
  )
  -
  sum by (dependency) (
    rate(outbound_http_attempt_duration_seconds_bucket{
      operation="authorize",le="1"
    }[5m])
  )
)
/
sum by (dependency) (
  rate(outbound_http_attempt_duration_seconds_count{
    operation="authorize"
  }[5m])
)
```

This counts **the fraction of durations >1s** without estimating from p95. If no exact `le="1"` bucket exists, configure buckets first rather than substituting the nearest bucket and claiming 1-second accuracy.

### 8.6. Connection Pools and Retry Amplification

```promql
max by (dependency, pool) (outbound_pool_pending_acquires)
```

Use `max` to spot a single congested pod, or `sum by (dependency)` for total cluster backlog. Under HTTP/2, active TCP connection count does not capture stream concurrency.

```promql
sum by (dependency) (
  rate(outbound_http_attempts_total[5m])
)
/
sum by (dependency) (
  rate(dependency_operations_total{eligible="true"}[5m])
)
```

The second ratio approximates **attempts per logical operation**, provided operation and attempt coverage match. A fan-out operation calling three APIs naturally yields ≥3 attempts; if the denominator counts only terminal operations while many operations remain in-flight, the ratio skews. Use `outbound_retries_total` or operation-specific metrics when proving retry amplification.

### 8.7. No Data Is Not Zero Errors

- `up{job="my-service"} == 0`: Prometheus failed to scrape a discovered target.
- `absent_over_time(outbound_http_attempts_total{dependency="payments"}[10m])`: series is missing (understand lifecycle/labels to avoid noisy false alerts).
- `increase(dependency_probes_total{dependency="payments",result="failed"}[10m]) > 0`: synthetic probes detected real errors.
- `increase(outbound_http_attempts_total[10m]) == 0`: meaningful only when calls are **expected**; could simply be off-hours or a silent deployment.

Never slap `or vector(0)` blindly to turn broken scrapes/missing metrics into “0 errors”. An empty histogram never means `p95=0 ms`.

## 9. Prometheus Recording and Alert Rules: Burn-Rate and Symptoms

The example Prometheus rules below use Section 7's metrics. Always verify **actual metric names, retention, cardinality, alert owners, and traffic baselines** before deployment.

### 9.1. Payment Authorization Error Budget Burn Rate

Assume a 99.9% Payment SLO (`error budget fraction = 0.001`), with eligible logical operations emitted exactly once on completion or business deadline breach.

```yaml
groups:
  - name: payment-outbound-slo
    interval: 30s
    rules:
      - record: payments:eligible_operations:increase5m
        expr: |
          sum(increase(dependency_operations_total{
            dependency="payments",operation="authorize",eligible="true"
          }[5m]))

      - record: payments:eligible_error_ratio:5m
        expr: |
          sum(rate(dependency_operations_total{
            dependency="payments",operation="authorize",
            eligible="true",outcome=~"failed|deadline|unknown"
          }[5m]))
          /
          sum(rate(dependency_operations_total{
            dependency="payments",operation="authorize",eligible="true"
          }[5m]))

      - record: payments:eligible_error_ratio:1h
        expr: |
          sum(rate(dependency_operations_total{
            dependency="payments",operation="authorize",
            eligible="true",outcome=~"failed|deadline|unknown"
          }[1h]))
          /
          sum(rate(dependency_operations_total{
            dependency="payments",operation="authorize",eligible="true"
          }[1h]))

      - alert: PaymentAuthorizationFastErrorBudgetBurn
        expr: |
          (payments:eligible_error_ratio:5m > 0.0144)
          and
          (payments:eligible_error_ratio:1h > 0.0144)
          and
          (payments:eligible_operations:increase5m >= 50)
        for: 2m
        labels:
          severity: critical
          team: integration
          dependency: payments
        annotations:
          summary: "Payment authorization is burning error budget rapidly"
          description: >-
            99.9% SLO; error ratio >1.44% over both 5m and 1h;
            at least 50 eligible logical operations / 5m.
          runbook_url: "https://runbooks.example/payments/error-budget"
```

Since `14.4 × (1 − 0.999) = 0.0144`, the high-burn threshold is a 1.44% error ratio. **Never copy this threshold onto a 99% SLO dependency**; a 99% SLO has a 0.01 budget and requires recalculating burn-rate thresholds.

**Important:** `outcome="unknown"` counts as bad only once **the SLO confirmation deadline passes**. An in-flight `202` pending response is not automatically a failure if the API defines time-to-accept and time-to-completion separately. An HTTP attempt timeout whose retry succeeds must not count as an operation failure when the business SLO is met.

### 9.2. Traffic-Gated Timeout Ratio Alert

```yaml
groups:
  - name: outbound-http-symptoms
    rules:
      - alert: DependencyTimeoutRatioHigh
        expr: |
          (
            sum by (dependency) (
              rate(outbound_http_attempts_total{
                result=~"connect_timeout|response_timeout|read_timeout|pool_acquire_timeout|total_deadline"
              }[5m])
            )
            /
            sum by (dependency) (
              rate(outbound_http_attempts_total[5m])
            )
          ) > 0.03
          and on (dependency)
          (
            sum by (dependency) (
              increase(outbound_http_attempts_total[5m])
            ) >= 50
          )
        for: 5m
        labels:
          severity: warning
          team: integration
        annotations:
          summary: "High outbound timeouts: {{ $labels.dependency }}"
          runbook_url: "https://runbooks.example/http/timeouts"

      - alert: DependencyConnectionErrorRatioHigh
        expr: |
          (
            sum by (dependency) (
              rate(outbound_http_attempts_total{
                result=~"dns_error|connect_error|tls_error|connection_reset"
              }[5m])
            )
            /
            sum by (dependency) (
              rate(outbound_http_attempts_total[5m])
            )
          ) > 0.05
          and on (dependency)
          (
            sum by (dependency) (
              increase(outbound_http_attempts_total[5m])
            ) >= 50
          )
        for: 3m
        labels:
          severity: warning
          team: integration
        annotations:
          summary: "High outbound connection errors: {{ $labels.dependency }}"
          runbook_url: "https://runbooks.example/http/connectivity"
```

If an application records **two outcome events for one attempt** (once `response_timeout`, then `other_error`), both numerator and denominator break. Instrument at a single ownership point so each attempt ends with **one outcome**. For critical TLS failures on low-traffic endpoints, add synthetic or TLS-specific alerts rather than waiting for 50 requests.

### 9.3. P95 Latency Alert

```yaml
groups:
  - name: outbound-http-latency
    rules:
      - alert: DependencyP95LatencyHigh
        expr: |
          (
            histogram_quantile(
              0.95,
              sum by (dependency, le) (
                rate(outbound_http_attempt_duration_seconds_bucket{
                  operation="authorize"
                }[10m])
              )
            ) > 1
          )
          and on (dependency)
          (
            sum by (dependency) (
              increase(outbound_http_attempt_duration_seconds_count{
                operation="authorize"
              }[10m])
            ) >= 100
          )
        for: 10m
        labels:
          severity: warning
          team: integration
        annotations:
          summary: "Outbound p95 latency >1s: {{ $labels.dependency }}"
          runbook_url: "https://runbooks.example/http/latency"
```

The `>1` threshold means **seconds**, matching the `_seconds` suffix. This threshold targets the `authorize` operation group. When endpoints have differing SLOs, keep `operation` low-cardinality or split rules—never share one threshold across bulk exports and token refreshes.

### 9.4. Combining Symptoms and SLOs Without Paging Storms

- **Page** on business error-budget burn or loss of a critical dependency.
- **Warn** on early timeouts/connection errors/p95 rises while resilience headroom still absorbs impact, allowing load shedding before customers fail.
- **Route** by owner/dependency/environment; configure Alertmanager grouping/inhibition when a critical SLO incident already fires for the same dependency (without silencing security alerts).
- **Never suppress** TLS/credential compromises, cross-tenant leaks, or integrity errors just because a performance alert is active.
- When HTTP statuses look clean yet logical deadlines fail due to retries/backoff, the SLO alert must still fire. When HTTP attempts fail heavily yet fallbacks recover within budget, symptom warnings expose the hidden cost.

Metric names and labels in these rules form a **compatibility contract between instrumentation and alerting**; version and test them on library upgrades.


## 10. Triage by Phase: A Timeout Alert Is Not Yet a Root Cause

A `timeout ratio 8%` alert is only the starting point. Inspect connection pools, DNS/TLS errors, statuses, retry attempts, and trace timings before declaring “the provider is slow”.

| Signal | Supporting evidence | Hypothesis to check |
| --- | --- | --- |
| `pool_acquire_timeout` rising | Pending acquire, active/idle pool, unclosed response bodies | Client saturation or leaked streams |
| `connect_timeout` rising while DNS resolves | Network/route, firewall, load balancer, connect duration | TCP route packet drops or unreachable listener |
| `dns_error` across multiple dependencies | Resolver/node/region metrics | Infra DNS issue or bad host config |
| `tls_error` rising after deploy | Cert validity, truststore, SNI, proxy interception | Invalid certificate or trust chain |
| `response_timeout` rising with idle pool | Upstream TTFB, server queues, provider status | Slow provider processing |
| `read_timeout` rising after `200` headers | Bytes read/expected, body size, gzip decode | Mid-stream drop; partial body unusable |
| `429` rising alongside retries/backoff | Quotas, merchant/account limits, `Retry-After` | Client exceeding provider quota |
| `503` rising while pool is normal | Provider response distribution, region | Remote overload or maintenance |
| p95 rising before errors appear | TTFB, body decode, retries, payload size | Early degradation |
| Logical latency rising while attempt p95 steady | Attempts per operation, fallback, backoff | Retry amplification |
| Pending high on only one pod | Per-pod pool, threads, GC, leaked bodies | Local pod bottleneck |
| Proxy returns `504` with zero `IOException` | Gateway traces, upstream/proxy policies | Gateway HTTP error, not client timeout |
| Zero metrics anywhere | `up`, target discovery, exporter, recent deploy | Telemetry pipeline outage, not zero errors |

### On-Call Decision Flow

```mermaid
flowchart TD
    A["Outbound HTTP timeout / connection / latency alert"] --> B{"Sufficient samples & telemetry?"}
    B -->|no| C["Synthetic probe, up, long-window, collector"]
    B -->|yes| D{"HTTP response received?"}
    D -->|no| E{"Which phase failed?"}
    E -->|pool| F["Pool acquire, active/pending, leaked bodies"]
    E -->|DNS/TCP/TLS| G["Resolver, route, cert, SNI, proxy"]
    E -->|headers/read| H["TTFB, server queue, stream, payload"]
    D -->|yes| I{"Status?"}
    I -->|429| J["Quota + Retry-After"]
    I -->|502/503/504| K["Upstream/gateway incidents"]
    I -->|2xx yet slow| L["Histograms, read/decode, pool"]
    F --> M["Check logical SLO + decide mitigation"]
    G --> M
    H --> M
    J --> M
    K --> M
    L --> M
```

### Actions to Reduce Impact

- **Pool saturation:** confirm response streams and Netty buffers close/release; trim fan-out or bound concurrency before endlessly enlarging pools.
- **Provider 429:** honor `Retry-After`, cut throughput and retries; never “fix” rate limits with a retry storm.
- **Provider 503:** evaluate circuit breaker/bulkhead, trim retry amplification, prioritize critical traffic, and open a provider incident.
- **DNS/TLS:** fix config/secrets/trust; never disable TLS verification just to silence alerts.
- **Critical SLOs:** degrade optional enrichments gracefully per contract; never serve stale sensitive data or turn payment `UNKNOWN` into success.
- **No data:** verify telemetry health before declaring an outage over.

A sound alert paired with a runbook saying “keep retrying until it succeeds” on a payment charge POST causes severe business damage. All mitigations must respect idempotency and **unresolved outcomes**.

## 11. Enabling HTTP Client Observations with Spring Boot, Micrometer, and Prometheus

Modern Spring Boot provides **Micrometer Observation** and HTTP client instrumentation depending on framework, transport, and configuration. The steps below outline a typical setup for **Spring Boot 3.x and Spring Framework 6.x**; verify properties, meter names, and labels on your exact deployed version. Never assume metrics exist solely because libraries are on the classpath.

### Example Dependencies

In Maven:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

Avoid pinning mismatched standalone versions when using Spring Boot dependency management. For distributed tracing, add a compatible tracing bridge/exporter (Micrometer Tracing with OpenTelemetry bridge and OTLP exporter, or a Java agent per org strategy) while avoiding enabling two overlapping auto-instrumentation layers that emit duplicate spans/metrics.

### Starting Application Properties

```properties
# Metrics must not be public on the Internet; expose only via
# network/auth policy to the Prometheus scraper.
management.endpoints.web.exposure.include=health,info,prometheus

# On Spring Boot/Micrometer versions supporting this property,
# enable histograms for HTTP client observations.
management.metrics.distribution.percentiles-histogram.http.client.requests=true

# SLO bucket parameters can be configured per meter.
# Verify actual metric names and le buckets after startup.
```

**Important:** protect `/actuator/prometheus` with network ACLs, auth, and monitoring policies; this is not public data. Instrumentation exposes URI templates, client names, status/error categories, and topology hints. Never expose all Actuator endpoints just to scrape metrics.

### Reusing Auto-Configured Client Builders

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration
class PartnerHttpClients {
    @Bean
    RestClient paymentRestClient(RestClient.Builder builder) {
        // Spring Boot injection supplies ObservationRegistry,
        // codecs/request factory, and matching customizers.
        return builder
                .baseUrl("https://pay.partner.example")
                .build();
    }

    @Bean
    WebClient inventoryWebClient(WebClient.Builder builder) {
        return builder
                .baseUrl("https://inventory.partner.example")
                .build();
    }
}
```

This illustrates two independent beans; in real projects, isolate transport, TLS, credentials, timeouts, proxies, pools, and circuit breakers per provider. If reusing a mutable builder across beans, prefer `builder.clone()` where supported or inject separate framework-managed builders to avoid unintended side effects.

**Why use Spring Boot-managed builders?** Clients instantiated casually via static factories or `WebClient` without an `ObservationRegistry` can **miss instrumentation and customizers** applied to other clients. Send a real test request and inspect actual metrics rather than guessing from class names.

### Post-Deployment Checks

1. Call a controlled sandbox/test dependency endpoint.
2. Query the internal metrics endpoint and check which HTTP client meters are exported.
3. Confirm `method`, `uri` (templated/low cardinality), `client.name` or `client_name`, `status`, `outcome`, and `error` labels per framework.
4. Trigger a DNS/connection failure and confirm **metrics still record when no HTTP response arrives**.
5. Trigger HTTP 503 and confirm it records as a **response status**, not a transport exception.
6. Enable histogram buckets and verify the timing boundary (headers vs. body consumption).
7. Verify PromQL queries use exact **post-Prometheus-normalization** names (e.g., `Timer` `http.client.requests` usually exports as `http_client_requests_seconds_*`, but check actual output).
8. Test multiple instances, pod restarts, and zero-traffic states so deployments do not trigger false alerts.
9. Build per-dependency/per-operation dashboards and trace linking.
10. Bound data retention, sampling, and route names to prevent cardinality explosions.

### Do Not Double-Emit Meters

If Spring already records `http.client.requests`, adding another `Timer.builder("http.client.requests")` inside an HTTP interceptor double-counts or distorts distributions for the same call. When you need a custom taxonomy, use a distinct name such as `outbound.http.attempts` with clear ownership and documented mapping between built-in metrics and normalized alert series.

**Micrometer Observation ≠ Business Success:** HTTP 200/201 defaults to transport success; JSON parsing failures or `202 Pending` responses require a **separate business-level outcome metric** after validation and reconciliation.

## 12. JDK `HttpClient`: Timing Request Attempts and Classifying Exceptions Manually

JDK `HttpClient` provides timeouts and HTTP responses yet does not automatically emit the custom Prometheus suite from Section 7. You can wrap **a single request attempt** using Micrometer `MeterRegistry`. The example below uses `BodyHandlers.ofByteArray()` strictly for **very small externally capped payloads**; production streaming requires byte/decoder caps and stopping full-body timers only after consuming and closing the stream.

### Instrumenting One Attempt in One Place

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.io.IOException;
import java.net.ConnectException;
import java.net.UnknownHostException;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpTimeoutException;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import javax.net.ssl.SSLException;

final class MeteredJdkHttpClient {
    private final HttpClient http;
    private final MeterRegistry metrics;
    private final String dependency;

    MeteredJdkHttpClient(
            HttpClient http,
            MeterRegistry metrics,
            String dependency) {
        this.http = http;
        this.metrics = metrics;
        this.dependency = dependency; // Allowlisted low-cardinality name.
    }

    HttpResponse<byte[]> sendSmall(
            HttpRequest request, String operation)
            throws IOException, InterruptedException {

        long startedNanos = System.nanoTime();
        String result = "other_error";

        try {
            HttpResponse<byte[]> response = http.send(
                    request, HttpResponse.BodyHandlers.ofByteArray());

            int status = response.statusCode();
            if (status == 429) {
                result = "http_429";
            } else if (status >= 500) {
                result = "http_5xx";
            } else if (status >= 400) {
                // Must be replaced by an operation-specific error policy.
                result = "http_4xx_unexpected";
            } else if (status >= 300 || status < 200) {
                // Redirect/protocol status is not domain success.
                result = "contract_error";
            } else {
                result = "success";
            }
            return response;
        } catch (HttpConnectTimeoutException e) {
            result = "connect_timeout";
            throw e;
        } catch (HttpTimeoutException e) {
            result = "response_timeout";
            throw e;
        } catch (UnknownHostException e) {
            result = "dns_error";
            throw e;
        } catch (ConnectException e) {
            result = "connect_error";
            throw e;
        } catch (SSLException e) {
            result = "tls_error";
            throw e;
        } catch (IOException e) {
            // Production also distinguishes resets, early EOF, proxy, etc.
            result = "other_error";
            throw e;
        } catch (InterruptedException e) {
            result = "cancelled";
            Thread.currentThread().interrupt();
            throw e;
        } finally {
            long elapsedNanos = System.nanoTime() - startedNanos;

            metrics.counter("outbound.http.attempts",
                    "dependency", dependency,
                    "operation", operation,
                    "result", result).increment();

            Timer.builder("outbound.http.attempt.duration")
                    .tags("dependency", dependency,
                          "operation", operation,
                          "result", result)
                    .publishPercentileHistogram()
                    .register(metrics)
                    .record(elapsedNanos, TimeUnit.NANOSECONDS);
        }
    }
}
```

In a Prometheus registry, Micrometer counter `outbound.http.attempts` typically exports as `outbound_http_attempts_total`; Timer `outbound.http.attempt.duration` exports as `outbound_http_attempt_duration_seconds_bucket/count/sum` when histograms are enabled. **Inspect your deployed registry/exporter**; never guess metric names purely from Java code.

### Snippet Limitations and Production Hardening

- `operation` must come from an allowlisted enum/name (e.g., `authorize`, `lookup`), never raw URIs or order IDs.
- `result` is assigned **once** in `finally` per attempt, preventing double-counting if exceptions traverse multiple interceptors.
- `BodyHandlers.ofByteArray` **does not protect memory** against large responses; this snippet is for small fixtures only. Production must use bounded streaming and measure full-body completion instead of stopping at headers.
- `HttpTimeoutException` can fire during sending or waiting and does not prove a specific `response_timeout` **sub-phase**. Production combines per-phase telemetry and exception origin for precise classification.
- `SSLException` is broader than `SSLHandshakeException`; classify broadly as `tls_error` while placing root causes in redacted traces/logs.
- Pool acquire timeouts are not guaranteed to throw a distinct public JDK `HttpClient` exception type; never label `pool_acquire_timeout` by parsing exception messages.
- `HttpClient` can perform automatic internal transport retries in some cases, so “one call to `send()`” does not strictly guarantee one physical wire attempt. If SLOs need exact wire counts, instrument at a tracing-capable transport or define this metric as **adapter attempt**.
- `IOException` during body parsing outside the wrapper must not be lumped with connect failures; add a typed `contract_error` metric after app-layer parsing.
- `HttpRequest.timeout` does not replace an absolute logical deadline across retries/backoff. A timed-out side-effecting POST leaves an **UNKNOWN outcome**, not a terminal failure.

### Call Example with Timeouts and Connection Reuse

```java
HttpClient transport = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

// This metric counter records only HTTP adapter outcomes,
// not final payment success.
MeteredJdkHttpClient metered =
        new MeteredJdkHttpClient(
                transport, meterRegistry, "payments");

HttpRequest request = HttpRequest.newBuilder(
        java.net.URI.create(
                "https://pay.partner.example/v1/health-check"))
        .timeout(Duration.ofSeconds(3))
        .GET()
        .build();

HttpResponse<byte[]> result = metered.sendSmall(
        request, "health_check");
```

Real requests require authentication, approved hosts, and never using a side-effecting endpoint for health checks. Never instantiate a new client per request; reuse transport/connection pools and enforce redirect and credential policies.


## 13. Spring `WebClient` / Reactor Netty: Pools, Phase Timeouts, and Cancellation

`WebClient` operates at the HTTP/reactive layer, while connection pools and TCP/TLS are typically managed by Reactor Netty. Thus a `Mono.timeout` at the service layer does not by itself reveal whether a failure came from **pool acquire**, **connect**, **TLS**, **response headers**, or **body read**. Pair HTTP Observations with transport metrics.

### Illustrative Per-Provider Pool Configuration

```java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration
class ReactivePartnerConfig {
    @Bean(destroyMethod = "dispose")
    ConnectionProvider inventoryPool() {
        return ConnectionProvider.builder("inventory")
                .maxConnections(80)
                .pendingAcquireMaxCount(160)
                .pendingAcquireTimeout(Duration.ofMillis(350))
                .metrics(true)
                .build();
    }

    @Bean
    WebClient inventoryClient(
            WebClient.Builder builder,
            ConnectionProvider inventoryPool) {
        HttpClient http = HttpClient.create(inventoryPool)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2000)
                .responseTimeout(Duration.ofSeconds(3));

        return builder
                .baseUrl("https://inventory.partner.example")
                .clientConnector(
                        new ReactorClientHttpConnector(http))
                .build();
    }
}
```

Thresholds of 80 connections, 160 pending, 350 ms acquire, and 3 s response are **illustrative only**. Size according to concurrency, replicas, provider quotas, HTTP/2 multiplexing, response sizes, and SLOs—never enlarge pools indefinitely to cure dependency problems.

`ConnectionProvider.metrics(true)` exports Reactor Netty pool metrics depending on version and registry. **These metric names differ from Section 7's normalized metrics**, so verify exact exported names and labels. When Boot's injected `WebClient.Builder` includes `ObservationRegistry`, request observations supply HTTP-level duration/status; avoid emitting duplicate meters overlapping transport observations.

### Configuration and Limits Table

| Mechanism | Primary bound | Does not replace |
| --- | --- | --- |
| `pendingAcquireTimeout` | Pool slot wait time | TCP connect, response, body |
| `CONNECT_TIMEOUT_MILLIS` | TCP connect time | DNS, pool wait, logical deadline |
| `responseTimeout` | Response read timeout per Reactor Netty semantics | Entire business operation |
| `Mono.timeout` | Publisher duration from operator position | Exact network phase classification |
| `maxInMemorySize` / `DataBuffer` cap | Memory allocation / codec bounds | Arbitrary deadlines or backpressure |
| Global deadline | Total retries, backoff, queues, domain mapping | Per-phase diagnostics |

### Classifying HTTP Statuses and Transport Exceptions

```java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientRequestException;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;

record StockReply(String sku, Integer quantity) {}

final class InventoryHttpAdapter {
    private final WebClient webClient;

    InventoryHttpAdapter(WebClient webClient) {
        this.webClient = webClient;
    }

    Mono<StockReply> lookup(String approvedSku) {
        return webClient.get()
                .uri("/v1/stock/{sku}", approvedSku)
                .exchangeToMono(response -> {
                    if (response.statusCode().is2xxSuccessful()) {
                        return response.bodyToMono(StockReply.class)
                                .switchIfEmpty(Mono.error(
                                        new IllegalStateException(
                                                "Missing required JSON body")));
                    }
                    return response.createException()
                            .flatMap(Mono::error);
                })
                .timeout(Duration.ofSeconds(2))
                .doOnError(WebClientRequestException.class,
                        this::recordTransportFailure)
                .doOnError(WebClientResponseException.class,
                        this::recordHttpStatus);
    }

    private void recordTransportFailure(
            WebClientRequestException ex) {
        // Safe classification from cause tree; never log tokens/URIs.
    }

    private void recordHttpStatus(
            WebClientResponseException ex) {
        // HTTP response received; separate 429, 5xx, and expected 4xx.
    }
}
```

This snippet is an illustrative adapter. `TimeoutException` from `Mono.timeout` does not extend either `WebClient...Exception` caught above: to emit a **terminal publisher outcome metric**, record once at a unified completion boundary. Never emit two attempt counters when Spring/Micrometer Observation already instruments underneath.

A `200` with `StockReply.quantity=null` or mismatched account/sku still needs schema/business validation; never mark `operation=success` solely because `bodyToMono` emitted an object.

### Retries Must Still Stay Inside the Total Deadline

```java
// Pseudocode once isApprovedTransientFailure is implemented:
Mono<StockReply> reply = adapter.lookup("SKU-42")
        .retryWhen(
                reactor.util.retry.Retry.backoff(
                    2, Duration.ofMillis(100))
                .filter(this::isApprovedTransientFailure))
        .timeout(Duration.ofSeconds(4));
```

`isApprovedTransientFailure` must enforce a typed exception/status policy and never retry arbitrary `Throwable`s. Invalid TLS certificates, 401/403, contract mismatches, and blocked outbound origins will not heal via retries. For side-effecting POSTs, `cancel` or `timeout` **never proves the remote operation aborted**; stable idempotency keys and reconciliation are required.

## 14. Linking Metrics, Traces, and Structured Logs Without Leaking Data

| Signal | Helps answer | Should not be used as |
| --- | --- | --- |
| Metrics | How many requests failed/slowed, and are SLOs impacted? | Storage for user IDs, tokens, or raw exception text |
| Distributed traces | Which phases/attempts/backoffs did one logical call traverse? | Exact SLO denominator when sampled |
| Structured logs | Which safe error codes/state transitions occurred on a call? | Raw dump of bodies, `Authorization`, `Cookie` |
| Synthetic probes | Is the dependency reachable when user traffic is absent? | Proof that every account/operation works |

### W3C Trace Context and Propagation

W3C Trace Context defines `traceparent` and `tracestate`; `baggage` is a separate mechanism requiring strict governance because it can carry sensitive metadata. When Micrometer Tracing / OpenTelemetry bridge or Java agent is properly wired, outbound HTTP spans and context propagation work automatically. **Never add a second tracing interceptor** if an agent or framework already instruments, to prevent duplicate spans.

```text
traceId = ...sanitized...
  POST /checkout                          2100 ms
    db.order.transaction                    45 ms
    HTTP payments.authorize attempt 1      500 ms -> timeout
    retry.backoff                          200 ms
    HTTP payments.authorize attempt 2      920 ms -> 201
    db.payment.confirm                      32 ms
    response.serialization                  10 ms
```

Metrics summarize **all attempts and operations**; traces explain **selected execution paths**. At 1% sampling, traces cannot yield accurate error ratios. When collectors support exemplars, link p95 spikes to sample traces while keeping access protected.

### Safe Log / Trace Fields

```json
{
  "event": "outbound_http_attempt_completed",
  "dependency": "payments",
  "operation": "authorize",
  "attemptNumber": 2,
  "durationMs": 1800,
  "result": "response_timeout",
  "deadlineRemainingMs": 500,
  "retryEligible": false,
  "logicalOutcome": "UNKNOWN",
  "providerRegion": "region-a",
  "errorCode": "UPSTREAM_RESPONSE_TIMEOUT",
  "traceId": "redacted-example"
}
```

`dependency`/`operation` are low-cardinality enums. Never log raw `Authorization`, cookies, OAuth tokens, payment/PAN data, user PII, request bodies, URLs with signed queries, or unsanitized exception messages. When logs/traces hold operation/correlation IDs, enforce ACLs, masking, and retention—and **never promote those IDs into metric labels**.

Apply dedicated policies for trace sampling and error-log rate limiting. A DNS/TLS failure can occur **before an HTTP application span starts**, making transport-level metrics and exporter health essential. Never let synchronous/blocking tracing exporter retries slow down HTTP clients during outages.

## 15. Alert Routing and Runbooks for Actionable On-Call Response

A Prometheus rule with only an expression and threshold **is not enough**: on-call engineers need impact, triage steps, and safe mitigations.

### Routing by Dependency and Severity

| Alert field | Example | Purpose |
| --- | --- | --- |
| `service` | `order-gateway` | Service initiating outbound calls |
| `dependency` | `payments` | Affected provider |
| `operation` | `authorize` | Specific flow |
| `environment` | `prod` | Prevent test traffic from paging prod |
| `severity` | `critical`/`warning` | Page vs. ticket |
| `team` | `integration` | Runbook owner |
| `runbook_url` | Internal runbook | Investigation procedure |
| `dashboard_url` | Latency/error/pool panels | Rapid evidence |

Alertmanager or equivalent paging systems should **group by service/dependency/environment**, inhibit redundant symptom alerts when a critical SLO incident is already firing for the same outage (never suppressing security alerts), and audit maintenance silences. Critical alerts escalate if unacknowledged; warnings route to tickets when user impact is absent.

### Sample Runbook: Rising Payment API Timeouts

1. **Verify signal.** Which window fired, how many eligible logical operations/attempts occurred, and are `up` and the exporter healthy? Are synthetic probes failing?
2. **Assess impact.** Are checkout SLOs, failed/deadline operations, job backlogs, and `UNKNOWN` payment counts rising?
3. **Isolate scope.** One provider region/pod or many dependencies? Which phase: pool, DNS, TCP, TLS, response/read, or global deadline?
4. **Check retry amplification.** Attempts per operation, 429/503s, `Retry-After`, circuit/bulkhead states, pending queues.
5. **Shed load safely.** Cut concurrency/retry budgets or disable optional enrichments; never rotate idempotency keys or mark `UNKNOWN` payments as terminally failed.
6. **Engage provider.** Share sanitized timestamps, route category, region, HTTP status/error class, and permitted correlation refs; never share tokens or bodies.
7. **Confirm recovery.** Error/latency back to baseline, pool pending drained, retries normalized, business SLO restored, `UNKNOWN` backlog reconciled.
8. **Postmortem.** Review false positives/negatives, time-to-detect/ack/mitigate, tune thresholds, and add regression tests.

### Severity Should Match Business Impact

- Payment/authorization critical: **page** on fast budget burn or checkout-blocking provider outages.
- Optional Inventory: warn and degrade gracefully per contract; page only if impacting core paths.
- Bulk export: alert on job age/deadline/capacity rather than GET JSON p95.
- Shared token issuer / TLS trust: warn early if multiple dependencies risk losing auth/connectivity together.
- Test/sandbox: route to dev tickets instead of production paging.

A runbook advising “raise timeouts and crank up retries” is dangerous: it hides provider degradation, bloats queues, and triggers duplicate side effects on non-idempotent writes.


## 16. Low Traffic, Synthetic Probes, Missing Telemetry, and Dynamic Baselines

A system might make zero Inventory calls for 30 minutes off-hours, yet still need confidence the Payment API is reachable before morning rush. Conversely, a `0 calls in 5m` alert might simply mean **no customer demand**, not a provider outage.

### Separating Four Distinct States

| State | Evidence | Right alert |
| --- | --- | --- |
| Normal off-peak zero user traffic | Synthetic probe healthy, app scraper up | Do not page merely on `0 requests` |
| Zero user traffic when cron/job **should** run | Scheduled job missing, queue growing | Job scheduling / integration pipeline alert |
| Zero metrics because exporter/scraper is down | `up=0`, target discovery error, remote-write failure | **Telemetry pipeline alert** |
| Provider truly unreachable during low traffic | Bounded synthetic GET/HEAD probe fails | Dependency availability alert |

### Designing Safe Synthetic Probes

A synthetic probe must **never** charge real cards, grant user permissions, create orders, or trigger side effects to test health. Use a read-only operation with dedicated scoped credentials, tight timeouts/budgets, and low frequency:

```text
GET https://status.partner.example/v1/health
  request frequency: 1/minute from approved egress region
  connect timeout: 1s
  response deadline: 2s
  expected: HTTP 200 + documented small schema
  authentication: scoped synthetic credential, if needed
  allowed host: fixed
  no user data, no payment side effect
```

A provider health endpoint can return 200 even while merchant authorization is broken. **Probes only prove the path and semantics they actively exercise**, never replacing canary or read-only business contract tests.

### Key Probe Considerations

- **Region:** probe from the real outbound egress network; probing from another region misses local network outages.
- **TLS:** enforce standard verification; never skip hostname/trust checks on probes.
- **DNS:** separate resolver failures from connect/TLS/HTTP failures.
- **Auth:** alert on probe credential rotation/expiry, and never reuse probe credentials for real business calls.
- **Sampling:** 1 probe/minute with 3/5 failures signals an availability problem, not a statistical error ratio across 10,000 user calls.
- **Quota:** probes consume provider quota; keep frequency compliant with contracts.

### When Series Disappear After a Deployment

Changing metric labels or route names can break old PromQL selectors. Before and after rollouts, verify:
- Healthy scrape target counts.
- HTTP attempt counters receiving samples.
- Metric names/labels after exporter migrations.
- Cardinality/churn and datasource permissions.
- Alert rule evaluation errors (Prometheus rule health).
- All new replicas are successfully scraped.

Never treat a “green dashboard with no red lines” as proof of recovery. Good dashboards display **No data** differently from **0 failures**; missing recording-rule series must never be read as zero without checking telemetry health.

### Hourly Baselines and Anomaly Detection

Dependencies exhibit hourly/daily cycles. 900 ms p95 at 19:00 might be normal for bulk exports yet unacceptable for 09:00 checkout. You can:
1. Establish **hard SLO ceilings** first.
2. Track historical baselines per operation, region, and low-cardinality payload-size class.
3. Add anomaly warnings when latency exceeds >2× baseline persistently.
4. Always enforce traffic/sample gates and hard SLO guards; anomaly detection never replaces error-budget alerts.
5. Check traffic-mix shifts, releases, payload growth, or SDK updates before assuming a provider outage.

Never alert purely on historical p95 without **absolute ceilings**: baselines drift slowly upward and normalize “getting slower every week”.

## 17. Testing Metrics and Alert Rules with Fault Injection

An untested alert can remain silently broken for months: renamed metrics, misclassified exceptions, dropped labels, or `for` delays outlasting incidents. Test across three layers:

1. **Instrumentation unit tests:** requests/timeouts/responses emit expected metrics and labels, counted once per attempt.
2. **HTTP integration tests:** `MockWebServer` simulates slow responses, HTTP 503, resets, and truncated bodies to verify adapter/transport behavior.
3. **Alert rule tests:** PromQL recording rules, volume gates, sustained windows, no-data, and severities fire/resolve accurately against synthetic time series.

### 17.1. JUnit Jupiter + `MockWebServer`: Timeouts Are Not 5xx

Using `MeteredJdkHttpClient` from Section 12, Micrometer `SimpleMeterRegistry`, and `MockWebServer` 4.x:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpTimeoutException;
import java.net.http.HttpResponse;
import java.time.Duration;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.SocketPolicy;
import org.junit.jupiter.api.Test;

class DependencyAttemptMetricsTest {
    @Test
    void responseTimeoutIsNotReportedAsHttp5xx() throws Exception {
        try (MockWebServer server = new MockWebServer();
             SimpleMeterRegistry registry = new SimpleMeterRegistry()) {

            // Server accepts socket but sends no response.
            server.enqueue(new MockResponse()
                    .setSocketPolicy(SocketPolicy.NO_RESPONSE));
            server.start();

            HttpClient transport = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofMillis(500))
                    .build();
            var metered = new MeteredJdkHttpClient(
                    transport, registry, "payments");

            HttpRequest request = HttpRequest.newBuilder(
                    server.url("/v1/health").uri())
                    .timeout(Duration.ofMillis(300))
                    .GET()
                    .build();

            assertThrows(HttpTimeoutException.class,
                    () -> metered.sendSmall(request, "health_check"));

            assertEquals(1.0,
                    registry.get("outbound.http.attempts")
                            .tags("dependency", "payments",
                                  "operation", "health_check",
                                  "result", "response_timeout")
                            .counter().count());
            assertEquals(1L,
                    registry.get("outbound.http.attempt.duration")
                            .tags("dependency", "payments",
                                  "operation", "health_check",
                                  "result", "response_timeout")
                            .timer().count());
        }
    }

    @Test
    void upstream503HasHttpStatusInsteadOfNetworkTimeout()
            throws Exception {
        try (MockWebServer server = new MockWebServer();
             SimpleMeterRegistry registry = new SimpleMeterRegistry()) {

            server.enqueue(new MockResponse()
                    .setResponseCode(503)
                    .addHeader("Retry-After", "2"));
            server.start();

            var transport = HttpClient.newHttpClient();
            var metered = new MeteredJdkHttpClient(
                    transport, registry, "payments");

            var request = HttpRequest.newBuilder(
                    server.url("/v1/health").uri())
                    .timeout(Duration.ofSeconds(2))
                    .GET()
                    .build();

            HttpResponse<byte[]> response =
                    metered.sendSmall(request, "health_check");

            assertEquals(503, response.statusCode());
            assertEquals(1.0,
                    registry.get("outbound.http.attempts")
                            .tags("dependency", "payments",
                                  "operation", "health_check",
                                  "result", "http_5xx")
                            .counter().count());
        }
    }
}
```

Short test timeouts can jitter on CI; keep production test budgets resilient and race-free. `SocketPolicy.NO_RESPONSE` creates an unresponsive server, yet **does not prove exact per-phase classification** if different environments throw different exception subtypes. For deterministic unit tests, inject a fake transport throwing typed exceptions to test taxonomy; for integration tests, verify **HTTP effects and counter ownership**.

### 17.2. Testing Connection Failures and Truncated Bodies

| Fault injection | Expected assertion |
| --- | --- |
| Unresolvable invalid host | DNS classification if adapter inspects cause accurately |
| Port with no listener | Connect refused, no HTTP status |
| Blocked / blackholed connection | Connect timeout in isolated network-test environment |
| Invalid TLS certificate/hostname | TLS error, never retried like transient 503 |
| Pool acquire deadline reached | Pool timeout, separated from provider response time |
| Server returns HTTP 503 | `http_5xx`, HTTP status preserved |
| Server returns HTTP 429 with `Retry-After` | `http_429`, retry policy honors delay and budget |
| Response headers slower than deadline | Response timeout or total deadline per class |
| 200 headers followed by cut body | Incomplete body error, never successful domain parse |
| Tiny gzip expanding past decoded cap | Decoded byte cap triggers, no OOM |
| Client cancels when user navigates away | `cancelled` per policy, not automatically provider outage |
| 3 attempts leading to 1 success | 3 attempt results, 1 logical success |
| HTTP 200 returning invalid JSON schema | Transport success possible, logical operation records contract error |
| POST timeout after server side-effect | Attempt timeout; business outcome `UNKNOWN` until reconciliation |
| Broken metrics exporter | Separate unhealthy-telemetry alert; never silently suppress business paging |

**Never run real POST charge tests** to measure networks or alerts; test write flows only against sandbox/fake providers with idempotency and zero financial side effects.

### 17.3. Testing Alert Expressions

With Prometheus, use:

```bash
promtool check rules outbound-alerts.yml
promtool test rules outbound-alerts-test.yml
```

These are commands **for learners to run in an appropriate environment**, not steps executed inside this lesson. Extract the example rule files into real config files with test fixtures before running.

Minimum checks:

| Test case | Expected alert behavior |
| --- | --- |
| Payment error ratio 2% over 5m & 1h, 200 ops/5m | Fast-burn fires after `for` |
| Error ratio 2% over 5m but 0.1% over 1h | Fast-burn does not fire |
| Error ratio 3% with 4 ops/5m | Timeout ratio gate stays silent; synthetic/low-traffic alert may fire |
| Healthy provider, 10,000 ops/5m | Does not fire |
| HTTP 503s spike, DNS errors flat | HTTP 5xx rule fires; connection-error rule stays silent |
| TLS errors spike, zero HTTP statuses | Connection-error alert fires if samples suffice |
| 0 requests off-hours | Never fabricates 0% error as measured data |
| Target vanishes, `up=0` | Monitoring/telemetry alert fires |
| `dependency` label renamed after SDK upgrade | Test catches no-data / unmatched rule |
| p95 >1s with 10 samples | Latency alert suppressed by sample gate |
| p95 >1s across 10m with ≥100 samples | Alert fires after `for:10m` |
| Issue recovers for 2m then recurs | Verifies `for` reset and flapping behavior |
| Alertmanager gets 20 pod alerts for same dependency | Grouping/inhibition behaves per policy |
| Backend exporter down | Never concludes “provider is healthy” from missing metrics |

### 17.4. Testing Post-Fault Recovery

After every fault injection, execute a **valid** request through the same client/pool to verify:
- Pooled connections and response streams released cleanly.
- No stuck requests/subscriptions or runaway pending acquires.
- Metrics continue updating properly for the new request.
- Retry counts do not remain permanently inflated.
- Error logs contain zero tokens, cookies, or bodies.
- Histogram observations did not double-count after exceptions/retries.
- Correlated traces maintain parent–child links with zero duplicate spans.

Dashboards and synthetic alerts can be tested by injecting controlled traffic into an **isolated test namespace**, avoiding paging production on-call engineers.


## 18. Case Study: Checkout Slowness Alert Even Before HTTP 500s Rise

An `order-gateway` calls:
- `payments.authorize` — mandatory, 2-second total logical operation timeout, 99.9% business SLO;
- `inventory.lookup` — supplementary, can degrade to “inventory unknown” per contract;
- `customer-profile.read` — optional, permits fallback without exposing wrong data.

Traffic just tripled during a campaign. Over 15 minutes, Payment API shows no increase in HTTP 500s, yet client-side timeouts, pool acquire queues, and overlapping retries surge.

### 18.1. Initial Observations

**Illustrative example with simulated data:**

| Metric | Pre-campaign | During incident |
| --- | --- | --- |
| Payment logical operations / 5m | 2,000 | 6,000 |
| Payment logical failures/deadlines / 5m | 2 | 120 |
| Payment SLI error ratio | 0.10% | **2.00%** |
| Error budget burn at 99.9% SLO | 1× | **20×** |
| Payment HTTP attempt p95 | 180 ms | 1,350 ms |
| Payment HTTP 5xx ratio | 0.3% | 0.4% |
| Connection pool pending acquisitions | 0–3 | 120 |
| Pool acquisition timeouts / 5m | 0 | 180 |
| Average attempts / logical operation | 1.03 | 2.4 |
| Inventory optional fallback ratio | 1% | 2% |

These numbers intentionally show **logical failures rising while provider HTTP 5xx stayed nearly flat**. Alerting solely on status 5xx misses most of the user impact.

### 18.2. Investigation Workflow

**Step A — Alert firing.** At a 2% error ratio, the 99.9% SLO experiences 20× burn. Once both 5m and 1h windows exceed 14.4× with sufficient volume, the fast-burn alert pages. If the incident is only 15 minutes old, the 1h window might **not yet** breach even though 5m is high; early timeout/pool-saturation warnings catch it sooner.

**Step B — Phase breakdown.** HTTP 5xx barely moved. Pool acquire pending jumped and acquisition timeouts appeared. Per-pod dashboards show clients waiting on pool slots; stretched HTTP call durations are keeping connections checked out longer.

**Step C — Root cause.** Traces show payment attempt 1 timing out after 700 ms, retry 2 waiting on backoff and pool acquisition, and retry 3 running until the global deadline expires. Retries amplify traffic and occupy slots, slowing incoming requests further.

**Step D — Controlled mitigation.** Trim retries, enforce a non-resetting per-operation deadline, cap concurrency via bulkhead, and keep provider HTTP pools/rate limiters within quota. Do not expand the pool indefinitely if the provider is genuinely overloaded. For side-effecting payment POSTs with ambiguous timeout results, never generate a new idempotency key; reconcile per provider contract.

**Step E — Recovery.** Watch logical operation success/deadline ratio, attempt p95, pending acquires, retries/operation, `UNKNOWN` backlog, and steady throughput. Synthetic probes help confirm the egress path, yet cannot prove every payment finished.

**Step F — Postmortem.** Tune the timeout hierarchy, retry budget, and alerts. Re-test with fault injection to confirm queues and performance recover after provider slowdowns, ensuring 5xx alerts are never the sole signal.

### 18.3. Three Common Mistakes Highlighted by This Case

1. **“HTTP 500 is still low, so the provider is fine.”** Wrong: timed-out requests receive no response so no status exists, and client pools can choke independently.
2. **“p95 latency is high, so raise client timeout to 30 seconds.”** Holds pool slots longer and worsens user experience; examine end-to-end budgets and root causes.
3. **“Add another retry to boost success rate.”** Under overload, retries inflate latency and amplify traffic—especially dangerous for non-idempotent POSTs.

### 18.4. Self-Check Questions

1. Does a DNS-failed request carry an HTTP status?
2. Do `ConnectTimeoutException` and HTTP `504` share the same semantics?
3. Why does a pool acquire timeout not necessarily mean the provider is down?
4. Is an HTTP 200 with headers received proof that the entire body was read?
5. How do HTTP attempt metrics and logical operation metrics differ on retries?
6. With 3 attempts—2 failures then 1 success—what are the attempt error ratio and operation error ratio?
7. Can an HTTP POST timeout be treated immediately as a terminal payment failure?
8. Should per-pod p95s be summed or averaged to get cluster p95?
9. What does histogram bucket `le="1"` measure?
10. Why require minimum samples / traffic gates before paging on p95 or error ratios?
11. For a 99.9% SLO, a 2% error rate corresponds to what burn rate?
12. Why does 14.4× burn correspond to a 1.44% error ratio only for a 99.9% SLO?
13. If the 5m window is very high while 1h has not breached threshold, has the two-window fast-burn alert triggered?
14. Should HTTP 429 be classified identically to a TLS handshake failure?
15. Does `up=0` prove the provider is down or merely that the monitoring target could not be scraped?
16. Is `0 requests` over 5m always a failure?
17. Why does a synthetic GET health check not guarantee the payment API works end-to-end?
18. Which fields must never be used as metric labels?
19. Can 1% trace sampling replace SLO counters?
20. With `WebClient`, does `Mono.timeout` pinpoint TCP vs. TLS vs. read phases?
21. Why test cancellation cleanup after an HTTP reset test?
22. If the framework already instruments `http.client.requests`, what happens if you add another Timer with the same name?
23. Which metadata and runbook details must an actionable alert include?
24. When Payment retries heavily yet succeeds finally, why do both symptom alerts and logical SLOs remain valuable?
25. Why must retrying a timed-out POST consider idempotency keys and `UNKNOWN` outcomes?
26. Are the timeout ratio denominator and business SLI denominator interchangeable?
27. Why can a histogram lacking `le="1"` not measure slow fraction >1s accurately?
28. When the exporter vanishes, may you default the error rate to 0?
29. Should a bulk-export p95 alert share the same threshold as a 2 KiB JSON GET?
30. What proves an incident is truly over besides falling p95?

**Suggested answers:** (1) No. (2) No—one is a client exception, the other an HTTP response. (3) Local pool saturation/leaks. (4) No. (5) Attempts count each send; operations count the logical outcome. (6) Attempts 2/3, operation 0/1. (7) No, may be `UNKNOWN`. (8) No; sum bucket rates then compute percentiles. (9) Requests taking ≤ 1 second if the bucket exists. (10) Prevent paging on tiny samples. (11) 20×. (12) 14.4×0.001=0.0144. (13) No; both windows must match. (14) No. (15) Monitoring scrape failure. (16) No. (17) Probes test only one path/credential. (18) Tokens, user IDs, raw URIs, exception messages, signed URLs. (19) No. (20) No. (21) Prevent pool/buffer/future leaks. (22) Double-counting / inconsistent metrics. (23) Dependency, impact, owner, severity, thresholds/window, dashboard/runbook. (24) Attempt degradation warns early; operation SLI tracks user impact. (25) Avoid duplicate side effects. (26) No. (27) Missing exact boundary. (28) No. (29) No. (30) Stabilized SLO/error ratios, drained retry/pool/`UNKNOWN` backlogs, and verified tests/probes.

## 19. Operational Checklists and References

### 19.1. Instrumentation Checklist

- [ ] Separate attempt-level HTTP metrics from **logical operation outcomes** and ingress SLOs.
- [ ] Define latency start/end boundaries: pool wait, connect, headers, full-body, retries, and business completion.
- [ ] Classify pool acquire, DNS, TCP connect, TLS, response/read timeouts, global deadlines, resets, cancellations, HTTP 429/5xx, and schema errors.
- [ ] Never fabricate HTTP statuses for network errors; never equate every 2xx with business success.
- [ ] Count each attempt **once** at a single instrumentation owner; prevent double-counting across interceptors/agents.
- [ ] Configure histogram buckets matching deadlines/SLOs; sum buckets before percentiles, never average pod p95s.
- [ ] Track retry amplification, pool pending/active, byte/codec limits, and operation deadlines.
- [ ] Keep metric labels low-cardinality: dependency, operation template, bounded result taxonomy, environment.
- [ ] Exclude raw URLs/IDs, bearer tokens/cookies, exception messages, and private bodies from metrics/traces/logs.
- [ ] Enable client observations on `RestClient`/`WebClient`/JDK transport and verify actual meter names post-deploy.
- [ ] Protect exporter/Actuator Prometheus endpoints with ACLs/auth—never public.
- [ ] Monitor telemetry/scrape health independently; never assume “no data = zero failures”.

### 19.2. Alerting Checklist

- [ ] Explicit SLIs/SLOs and error budgets per critical business operation, including eligibility and `UNKNOWN` handling.
- [ ] Page on rapid error-budget burn, critical dependency outages, or clear user impact.
- [ ] Warn on early timeout/connection/p95 degradation with minimum sample gates and sustained `for` durations.
- [ ] Use multi-window/multi-burn-rate alerting sized to the SLO's error budget rather than copying 14.4× blindly.
- [ ] Exclude/handle expected 4xx per business contract; never drop failures selectively to inflate SLOs.
- [ ] Separate 429/5xx, pool saturation, DNS/TLS, and timeout alerts.
- [ ] Scope latency thresholds by operation/payload-size class; cover low traffic with probes or longer windows.
- [ ] Alert on probe failures, scraper no-data, and certificate/token expiry per policy.
- [ ] Specify alert severity, owner, dependency, environment, dashboard, and runbook.
- [ ] Group/inhibit symptom storms cleanly and audit silences; never suppress integrity/security alerts.
- [ ] Re-verify alert firing/recovery and false positives/negatives when updating SDKs or metric labels.

### 19.3. Testing and Incident Response Checklist

- [ ] Mock HTTP response timeouts, connect refused, HTTP 429/503, TLS failures, dropped bodies, oversized payloads, and malformed JSON.
- [ ] Unit tests confirm HTTP 503 records status while DNS/TCP errors carry no status.
- [ ] Tests confirm a multi-retry logical operation records **one** terminal business result.
- [ ] End-to-end timeout/alert tests verify sample gates and `for` durations.
- [ ] Run `promtool check rules` and `promtool test rules` covering 5m/1h errors, outages, no-data, and recovery.
- [ ] Verify pool cleanup, `DataBuffer` release, JDK `InputStream` close, and worker concurrency after cancellations.
- [ ] Never run synthetic probes against real side-effecting payment endpoints.
- [ ] In runbooks, check business SLO, per-phase metrics, attempt retries, traces, provider status, and pool saturation before mitigating.
- [ ] On lost POST responses, never auto-retry with a fresh key; follow idempotency/reconciliation contracts.
- [ ] Post-incident reviews add tuned thresholds, regression tests, trace/log privacy checks, and updated SLO/error-budget policies.

### 19.4. References

- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — alert syntax, `for`, labels, and annotations.
- [Prometheus — Recording Rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — recording expressions and evaluation.
- [Prometheus — Querying: Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `increase`, `histogram_quantile`, `absent_over_time`.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/) — percentile estimation, histogram buckets, and aggregation.
- [Prometheus — Unit Testing for Rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/) — `promtool test rules`.
- [Prometheus — Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/) — grouping, inhibition, and silences.
- [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/) — multi-window, multi-burn-rate error-budget alerting.
- [Google SRE Book — Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/) — latency, traffic, errors, and saturation.
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — Micrometer, HTTP client observations, histogram config.
- [Spring Framework — Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html) — `ObservationRegistry` and HTTP client observations.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — reactive HTTP, status handling, and timeout lifecycle.
- [Micrometer — Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html) — counters, timers, histograms, and tags.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html) — observation contexts and instrumented boundaries.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — connection provider metrics, pool behavior, timeouts, and cancellation.
- [OpenTelemetry — Semantic Conventions for HTTP](https://opentelemetry.io/docs/specs/semconv/http/) — HTTP client metric/span attributes and naming conventions.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/) — `traceparent`/`tracestate` and propagation.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — 408, 429, 502/503/504, and `Retry-After` semantics.
- [Java SE — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — connect/request timeouts, response handlers, and lifecycle.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/#mockwebserver) — simulating HTTP responses, disconnects, no-response, and fault injection.
