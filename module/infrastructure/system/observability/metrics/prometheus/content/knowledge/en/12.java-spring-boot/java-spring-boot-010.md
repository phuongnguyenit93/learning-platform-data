# Publishing Latency Buckets and Verifying Actual Histogram Data

## 1. Why Histograms Instead of a Single Latency Number?

In an **OBSERVABILITY_METRICS_PROMETHEUS** system, Prometheus collects timing metrics from multiple instances, writes them to TSDB, and serves PromQL, recording/alerting rules, and Grafana. In Java and Spring Boot applications, Micrometer is the standard instrumentation layer, while the Prometheus registry and Spring Boot Actuator expose data over HTTP. A critical case is **request latency**: knowing the mean is 120 ms is not enough to conclude most users have a good experience.

Two services can share a 120 ms mean with completely different distributions: one serves nearly every request around 120 ms; another serves many fast requests plus a tail taking several seconds. Histograms let you answer questions such as:

- How many requests complete in **at most 300 ms**?
- What fraction of requests breached the 300 ms latency target over the last 5 minutes?
- What is the estimated **p95** or **p99** latency across all replicas?
- When scaling from 2 to 20 instances, can latency distributions be aggregated without breaking statistical meaning?
- Are we actually publishing real buckets, or only counts, total duration, and app-computed percentiles?

This lesson belongs to the **Java and Spring Boot** chapter and focuses on the workflow **instrument → enable buckets → generate traffic → inspect live exposition → query PromQL → validate accuracy and series cost**. Concepts apply to services running Spring Boot with the Micrometer Prometheus registry; exact auto-configuration details and metric names should be checked against your actual Spring Boot, Micrometer, and Prometheus client versions.

## 2. Distinguishing Timer, Histogram, Bucket, Quantile, and SLO

**Micrometer `Timer`** records event counts and durations. In Prometheus, normalized names typically carry the `_seconds` unit suffix. For example, code meter `http.server.requests` exported as a classic histogram may look like:

```text
http_server_requests_seconds_bucket{method="GET",uri="/orders/{id}",status="200",le="0.1"} 180
http_server_requests_seconds_bucket{method="GET",uri="/orders/{id}",status="200",le="0.3"} 240
http_server_requests_seconds_bucket{method="GET",uri="/orders/{id}",status="200",le="1.0"} 248
http_server_requests_seconds_bucket{method="GET",uri="/orders/{id}",status="200",le="+Inf"} 250
http_server_requests_seconds_count{method="GET",uri="/orders/{id}",status="200"} 250
http_server_requests_seconds_sum{method="GET",uri="/orders/{id}",status="200"} 32.6
```

These lines are **illustrative numbers with other labels simplified**, not fixed output across every version. A real exporter may add labels like `exception`, `outcome`, and scrape-added `instance`; boundary formatting such as `1.0` vs. `1` should also be checked directly at the endpoint.

| Component | Meaning | Things to Remember |
| --- | --- | --- |
| `_bucket{le="0.3"}` | Total observations with duration **≤ 0.3 seconds** since counter start | Classic buckets are **cumulative**, not just requests strictly in (0.1, 0.3] s |
| `_bucket{le="+Inf"}` | Total observations across all buckets | Normally equals `_count` for the same label set |
| `_count` | Total duration recordings | Can exist even when histogram buckets are **not enabled** |
| `_sum` | Cumulative recorded duration, in seconds | Used with `_count` for **mean**; insufficient to compute p95 |
| `le` | Bucket upper-bound label: "less or equal" | **Must be preserved** when using `histogram_quantile()` on classic histograms |
| p95 / 95th percentile | Approximate threshold below which 95% of observations fall | Computed from buckets via `histogram_quantile()` is an **estimate** whose error depends on bucket boundaries |
| SLO latency | Goal such as "≥ 99% of requests finish within 300 ms" | Should have an exact bucket at 300 ms to count compliance directly |

Histogram buckets do not appear automatically just because code uses a `Timer`. Depending on meter type and backend, `Timer` may always emit `_count`, `_sum`, or other stats, while `_bucket` series require enabling distribution configuration (percentile histograms or SLO buckets).

### 2.1. Reading the Illustrative Table

Suppose at inspection time 250 requests have completed:

- 180 requests had latency **≤ 100 ms**.
- 240 requests had latency **≤ 300 ms**; thus **60 requests fell in (100 ms, 300 ms]**.
- 248 requests had latency **≤ 1 second**; thus **8 requests fell in (300 ms, 1 second]**.
- 250 requests fell under `+Inf`; thus **2 requests took longer than 1 second**.
- Total duration is 32.6 seconds; sample mean latency is `32.6 / 250 = 0.1304 s` ≈ **130.4 ms**.

**Never add bucket values together directly:** `180 + 240 + 248 + 250` double-counts requests. Every bucket already includes all observations from smaller buckets.

## 3. Histogram Publishing Flow in Spring Boot

```mermaid
sequenceDiagram
    participant U as HTTP client
    participant A as Spring MVC / WebFlux
    participant M as Micrometer Timer
    participant E as Actuator /actuator/prometheus
    participant P as Prometheus
    participant T as TSDB / PromQL
    U->>A: GET /orders/123
    A->>M: Record completed request duration
    Note over M: Timer + histogram/SLO config
    P->>E: HTTP GET per scrape_interval
    E->>M: Read meter snapshot
    M-->>E: _bucket{le=...}, _sum, _count
    E-->>P: Prometheus exposition
    P->>T: Ingest series by instance + labels
    T-->>P: Serve PromQL/rules
```

In Spring Boot, Spring MVC/WebFlux request instrumentation typically integrates via Micrometer Observation and Actuator. The default meter name is commonly `http.server.requests`, though it can change if custom conventions or different instrumentation versions/libraries are configured.

Not every request to `/actuator/prometheus` automatically records into `http.server.requests` the way users might expect; many management endpoints may be excluded from business HTTP metrics. To test, **invoke a real business endpoint** such as `/orders/123`, then inspect that metric set.

## 4. Preparing Dependencies and the Scrape Endpoint

In an app using a compatible Spring Boot BOM, you need Actuator and the Prometheus registry. Maven **dependencies snippet** assuming the project inherits `spring-boot-starter-parent` or imports `spring-boot-dependencies`:

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
  </dependency>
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

With Gradle Groovy DSL, when the Spring Boot BOM is imported via Gradle native `platform()` or an appropriate dependency-management plugin:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

**Do not mix and match versions of `micrometer-core`, the registry, and Prometheus Java Client manually.** Use the versions managed by the Spring Boot BOM. When upgrading Spring Boot—especially across the Prometheus Java Client 0.x and 1.x generations—check the dependency tree and real registry output. This lesson focuses on **classic histograms**; native histograms follow different exposition and query paths.

Expose the endpoint in `application.properties`:

```properties
management.endpoints.web.exposure.include=health,info,prometheus
```

When running on HTTP port 8080, the default endpoint is:

```bash
curl -i http://localhost:8080/actuator/prometheus
```

If `management.server.port` is set or `management.endpoints.web.base-path` is changed, the URL changes. In production, expose metrics endpoints only over networks and auth policies designed for Prometheus; never expose all Actuator endpoints to the Internet.

### 4.1. Enabling Histograms for the Built-In HTTP Timer

This is a **reference configuration for Spring Boot/Micrometer using default meter name `http.server.requests`**:

```properties
# Publish aggregatable histogram buckets for quantile estimation.
management.metrics.distribution.percentiles-histogram.http.server.requests=true

# Add business-meaningful boundaries, e.g., 100/300/1000 ms.
management.metrics.distribution.slo.http.server.requests=100ms,300ms,1s

# Clamp percentile-histogram bucket generation range to reduce series count.
management.metrics.distribution.minimum-expected-value.http.server.requests=5ms
management.metrics.distribution.maximum-expected-value.http.server.requests=3s
```

Explanation:

1. `percentiles-histogram` tells Micrometer to emit buckets supporting aggregatable percentiles rather than just `_count`/`_sum`.
2. `slo` adds explicit upper bounds to track. Bucket `le="0.3"` directly checks "≤ 300 ms" with no interpolation.
3. `minimum-expected-value` and `maximum-expected-value` bound the range of buckets **published by the percentile-histogram generator**, reducing cost. They do not discard observations outside that range; out-of-range observations still fall into the appropriate enclosing bucket, including `+Inf`.
4. A configuration with only `slo` can suffice to emit **explicit SLO buckets**. To support flexible p95 queries across arbitrary thresholds, enable `percentiles-histogram` with a suitable range.

Depending on the Spring Boot line, per-meter configuration and auto-instrumentation details vary. Verify real meter names via Actuator `/actuator/metrics` (if safely exposed) and check `/actuator/prometheus`; **never assume everything works merely because the application booted cleanly**.

### 4.2. When Should One API Get Dedicated Settings?

Spring Boot auto-instrumentation tags the HTTP meter with framework-supported dimensions such as method, status, outcome, and URI template. `percentiles-histogram.http.server.requests=true` applies to **this entire HTTP meter**, not only `/orders`. If an API has many endpoints with high cardinality/cost, evaluate metric scope, filters/`ObservationConvention`, or a dedicated custom timer, and budget buckets accordingly. Never let dynamic URL parameters like `/orders/123` and `/orders/456` become distinct labels; use template `/orders/{id}`.

## 5. Creating a Histogram with a Custom Micrometer Timer

When tracking **business payment-processing duration** separately from overall HTTP duration, instrument a dedicated timer instead of relying on the default request timer. Java example using Micrometer `Timer.Sample`, recording each call once regardless of success or error:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

import java.time.Duration;
import java.util.concurrent.Callable;

@Component
public class PaymentLatencyMetrics {

    private final MeterRegistry registry;
    private final Timer successTimer;
    private final Timer errorTimer;

    public PaymentLatencyMetrics(MeterRegistry registry) {
        this.registry = registry;
        this.successTimer = buildTimer(registry, "success");
        this.errorTimer = buildTimer(registry, "error");
    }

    private static Timer buildTimer(MeterRegistry registry, String outcome) {
        return Timer.builder("checkout.payment.duration")
                .description("Time to process a payment")
                .tag("outcome", outcome)
                .publishPercentileHistogram()
                .serviceLevelObjectives(
                        Duration.ofMillis(100),
                        Duration.ofMillis(300),
                        Duration.ofSeconds(1))
                .minimumExpectedValue(Duration.ofMillis(5))
                .maximumExpectedValue(Duration.ofSeconds(3))
                .register(registry);
    }

    public <T> T record(Callable<T> action) throws Exception {
        Timer.Sample sample = Timer.start(registry);
        boolean successful = false;
        try {
            T result = action.call();
            successful = true;
            return result;
        } finally {
            sample.stop(successful ? successTimer : errorTimer);
        }
    }
}
```

Inside a business service, invoke:

```java
// Example call in service layer, assuming paymentGateway is injected:
PaymentReceipt receipt = paymentLatencyMetrics.record(
        () -> paymentGateway.charge(command)
);
```

Both timers share a name yet differ by `outcome`. Every `record(...)` call logs one observation into one of the two timers, even when `action.call()` throws. Both timers are constructed **once in the constructor**—never create fresh meters with request-ID tags per call. If you need finer error classification, use a **bounded value set** (such as `outcome=success/error`), never exception messages or personal transaction IDs.

Code name `checkout.payment.duration` is typically normalized by the Prometheus registry to:

```text
checkout_payment_duration_seconds_bucket{outcome="success",le="0.3"} ...
checkout_payment_duration_seconds_bucket{outcome="success",le="+Inf"} ...
checkout_payment_duration_seconds_count{outcome="success"} ...
checkout_payment_duration_seconds_sum{outcome="success"} ...
```

These lines illustrate metric names and label patterns only. With the Prometheus Java Client, label ordering and `le` formatting can differ; inspect real output. `_sum` and `_count` reflect observations since timer creation/reset, not a 5-minute window. The 5-minute window is computed **in Prometheus using `rate()` or `increase()`**.

**Do not double-measure one quantity without explanation:** the auto HTTP timer and custom business timer may both observe the same request while measuring different scopes. They are independent metrics—never add them together inside one SLI calculation.

## 6. Inspecting Histograms Directly at the Endpoint, Never Guessing

### 6.1. Verifying Registry and Meter Names

Fetch the endpoint:

```bash
curl -fsS http://localhost:8080/actuator/prometheus
```

Key signals:

- **404**: missing Actuator/registry, unexposed endpoint, or wrong URL/management port.
- **401/403**: guarded by Spring Security/proxy; grant proper scrape credentials instead of disabling security blindly.
- **200** with other metrics present, yet `http_server_requests_seconds_bucket` absent: no completed request yet, different meter name, histogram config mismatch, or registry not exporting classic buckets.
- `http_server_requests_seconds_count` and `_sum` exist yet **no `_bucket`**: clear evidence **classic histogram buckets are absent** while the Timer still runs.

On most Unix-like shells:

```bash
curl -fsS http://localhost:8080/actuator/prometheus \
  | grep -E '^http_server_requests_seconds_(bucket|count|sum)'
```

For the custom timer:

```bash
curl -fsS http://localhost:8080/actuator/prometheus \
  | grep -E '^checkout_payment_duration_seconds_(bucket|count|sum)'
```

**Required check:** confirm at least one `_bucket{...,le="..."}` line exists for the labels of a triggered request, along with `+Inf`, `_count`, and `_sum` sharing the exact same label set **except `le`**. Do not just grep the metric prefix and assume buckets are complete.

### 6.2. Generating Controlled Requests

A timer typically emits no series for label combinations that have never occurred. Call a business endpoint several times to ensure observations are recorded:

```bash
# Replace with a real test endpoint on your application.
for i in 1 2 3 4 5; do
  curl -fsS -o /dev/null http://localhost:8080/orders/demo
done

# Inspect exposition once data exists.
curl -fsS http://localhost:8080/actuator/prometheus \
  | grep -E '^http_server_requests_seconds_(bucket|count|sum)'
```

`/orders/demo` is just an example. If your app lacks that endpoint or requires authentication, use an appropriate authenticated lab request. Avoid generating heavy load in production just to "get enough samples." To simulate specific latencies, build a controlled-delay test endpoint **strictly in lab environments**, never exposing arbitrary sleep endpoints to external users.

### 6.3. Checking Bucket Monotonicity

For a given label set, suppose a scrape returns:

| Upper Bound (seconds) | Cumulative Requests |
| --- | ---: |
| `le="0.1"` | 180 |
| `le="0.3"` | 240 |
| `le="1.0"` | 248 |
| `le="+Inf"` | 250 |
| `_count` | 250 |

Buckets must be **non-decreasing** as the upper bound rises. The `+Inf` value must match `_count` in a consistent snapshot. Watch labels carefully: comparing a `method=GET,status=200` bucket against a `status=500` count makes no sense.

Buckets that saw no requests in their range still appear with the same cumulative count as the preceding bucket. **Adjacent buckets with equal counts are normal**, not an exporter bug.

### 6.4. Checking `Content-Type` and Histogram Format

Exposition can be Prometheus text or OpenMetrics depending on client version, HTTP negotiation, and config. Inspect headers:

```bash
curl -i http://localhost:8080/actuator/prometheus
```

This lesson covers **classic histograms** with `_bucket`, `_sum`, and `_count` series. If the app or Prometheus uses **native histograms** or ingests classic histograms converted to native histograms with custom buckets (NHCB), stored/queried data may no longer appear purely as separate classic series. Never misdiagnose "vanished buckets" simply because you are inspecting a different format—identify the active histogram type from the endpoint and ingest config.

## 7. Configuring Per-Instance Prometheus Scraping

Once the endpoint works, Prometheus must collect from **each application instance**. Example:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 5s

scrape_configs:
  - job_name: checkout-spring
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - 'checkout-1.internal:8080'
          - 'checkout-2.internal:8080'
        labels:
          service: checkout
          environment: staging
```

Each address must point to **one stable instance**, not a load balancer cycling across backends. Mixing buckets from different processes into a single series causes bucket counters to jump up and down and breaks `rate()`. In dynamic infrastructure, use service discovery/target relabeling to discover every Pod/instance with distinct `instance` labels.

Validate before and after loading configuration:

```bash
promtool check config prometheus.yml
```

After reloading, open **Status → Targets** to confirm the real endpoint, last scrape timestamp, and errors. Remember `up=1` proves the scrape succeeded—**not that all buckets or business metrics are present**.

## 8. PromQL Queries to Verify Ingested Histogram Data

Examples below assume the exporter publishes a **classic histogram** named `http_server_requests_seconds` with `job="checkout-spring"`; adjust names/labels to match live output.

### 8.1. Confirming Targets and Buckets Exist

```promql
up{job="checkout-spring"}
```

```promql
http_server_requests_seconds_bucket{job="checkout-spring"}
```

```promql
http_server_requests_seconds_count{job="checkout-spring"}
```

If `up=1` yet `_bucket` queries return empty, check three places: **HTTP exposition**, `metric_relabel_configs`, and PromQL metric/label names. If zero matching events happened after instrumentation, the meter may not have been created yet.

### 8.2. Request Rate from the Histogram

```promql
sum by (uri) (
  rate(http_server_requests_seconds_count{job="checkout-spring"}[5m])
)
```

`_count` behaves as a counter: request rate/second uses `rate()`, which inspects samples in the window and handles counter resets. Pick a range long enough relative to `scrape_interval`; starting with at least **four times the scrape interval** is typical, then tune for dashboard stability.

### 8.3. Fraction of Requests **≤ 300 ms**

When the exporter actually emits a `le="0.3"` bucket:

```promql
sum(
  rate(http_server_requests_seconds_bucket{
    job="checkout-spring",le="0.3"
  }[5m])
)
/
sum(
  rate(http_server_requests_seconds_count{
    job="checkout-spring"
  }[5m])
)
```

Explanation: the numerator is the rate of requests ≤ 0.3 seconds, and the denominator is the rate of **all** requests across the same label selection. Under consistent data, the ratio ranges from 0 to 1 (multiply by 100 for percentages if desired). If `le="0.3"` does not exist, the query returns no data or omits instances lacking that bucket; **no interpolation happens** in this division.

**Critical for SLOs:** if your goal is "99% of requests within 300 ms" while metrics include `status=500`, decide whether HTTP failures count in the measurement or are tracked separately. A real SLO defines eligible traffic (e.g., excluding synthetic traffic, health checks, or aborted requests) consistently across both numerator and denominator—never filter one side without the other.

### 8.4. Service-Wide p95 Estimate

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring"
    }[5m])
  )
)
```

For p95 per API URI template:

```promql
histogram_quantile(
  0.95,
  sum by (uri, le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring"
    }[5m])
  )
)
```

Three mistakes to avoid:

1. Apply **`rate()` before `sum()`** to compute accurate rates per bucket counter and handle individual instance resets.
2. When calling `histogram_quantile()` on **classic histograms**, the grouping must **keep `le`**. Dropping `le` strips the bucket boundaries needed for quantile calculation.
3. p95 from classic buckets is an **interpolated estimate** within the quantile-containing bucket; accuracy depends on bucket width and observation distribution.

Using Section 2's table, 95% × 250 = 237.5, which lies between the 100 ms bucket (180) and 300 ms bucket (240). Illustrative linear interpolation:

```text
p95 ≈ 0.1 + (237.5 - 180) / (240 - 180) × (0.3 - 0.1)
    ≈ 0.292 s
```

`292 ms` is only an **estimate**, not proof the true 95th-percentile request took exactly 292 ms. If observations inside `(100, 300]` cluster near 300 ms or near 100 ms, interpolation error can be substantial. Placing buckets near thresholds of interest yields more useful estimates.

### 8.5. Mean Latency from Sum/Count

```promql
sum(rate(http_server_requests_seconds_sum{job="checkout-spring"}[5m]))
/
sum(rate(http_server_requests_seconds_count{job="checkout-spring"}[5m]))
```

This returns mean duration **in seconds**, not p95. For non-negative durations, `_sum` increases monotonically like a counter; if negative observations occurred (atypical for latency), re-examine `rate()` applicability.

### 8.6. If the System Actually Uses Native Histograms

Native histograms supply a single histogram series without separate classic `_bucket` series. A p95 aggregation query looks like:

```promql
histogram_quantile(
  0.95,
  sum by (uri) (
    rate(http_server_requests_seconds{job="checkout-spring"}[5m])
  )
)
```

This query applies **when the base metric `http_server_requests_seconds` holds native histogram samples**—do not blindly swap it for classic `_bucket` queries if the source lacks native histograms. Native histograms and classic-to-NHCB conversion depend on client version, Prometheus version, and ingestion settings. During debugging, verify the actual sample type rather than guessing mechanically from metric names.

## 9. Verifying with Before-and-After Baseline Comparisons

Configuration changes are only trustworthy with a **baseline**. Create two states in lab/staging under nearly identical workloads:

| Check Item | Before Enabling Histogram | After Enabling Histogram | Expectation |
| --- | --- | --- | --- |
| Meter `http.server.requests` | May exist | Still exists | No unexpected rename |
| `_count` and `_sum` | Usually present once observed | Present | Totals retain prior meaning |
| `_bucket{le=...}` | May be **absent** | Multiple series per upper bound | Proof buckets are published |
| `+Inf` bucket | Absent without classic histogram | Present | Matches `_count` for same label set |
| 300 ms bucket | Not guaranteed | Present if 300 ms SLO applied properly | Supports "≤ 300 ms" queries |
| `up` and scrape duration | Endpoint working | Still working | Data arrives without overloading scrapes |
| TSDB series count | Lower | **Can increase substantially** | Stays within storage/cardinality budget |

To avoid skew from comparing mismatched periods:

1. Run a test workload generating enough requests with a consistent timing distribution.
2. Capture `/actuator/prometheus` output, checking both `_count` and `le` boundaries.
3. Compare before/after series via PromQL over windows spanning sufficient scrape ticks.
4. Recompute SLIs (≤ 300 ms ratio, p95) and confirm seconds units, labels, and traffic filters stay consistent.
5. Measure sample counts, scrape duration, and TSDB size before rolling histograms out broadly across services.

### 9.1. Counting Bucket Series in Prometheus

```promql
count(http_server_requests_seconds_bucket{job="checkout-spring"})
```

Count per instance:

```promql
count by (instance) (
  http_server_requests_seconds_bucket{job="checkout-spring"}
)
```

Large differences across instances may point to inconsistent histogram configs, extra label combinations occurring on one instance, or traffic not hitting certain endpoints there. **Do not assume every instance must have identical series counts**, because method/status/uri labels create series lazily as combinations occur.

### 9.2. Checking Sample Counts at the Scraper Layer

```promql
scrape_samples_scraped{job="checkout-spring"}
```

```promql
scrape_samples_post_metric_relabeling{job="checkout-spring"}
```

These two metrics show how many samples the exporter returned and how many survived metric relabeling, though **they do not directly verify histogram validity**. If `metric_relabel_configs` drops `_bucket`, the exporter still emits valid HTTP output while TSDB receives zero buckets.

## 10. Choosing Bucket Boundaries and Estimating Cardinality

Histograms are most valuable when buckets sit close to thresholds you analyze. Suppose checkout has an SLO of 99% of requests within 300 ms:

| Suggested Boundary | Purpose |
| --- | --- |
| 50 ms, 100 ms | Track fast request paths and network/cache shifts |
| 200 ms, **300 ms** | Observe tightly around the SLO boundary |
| 500 ms, 1 second | Spot slow requests still within tolerant bounds |
| 3 seconds, `+Inf` | Observe tail latency and severe threshold breaches |

These boundaries are only **suggestions**. If an API runs multi-second batch calls, 50 ms buckets add little value. If an API targets 20 ms, a 100 ms bucket is too coarse. Design buckets around your SLO and actual distribution rather than copying another service's config.

### 10.1. Estimating New Series Count

With classic histograms, each label combination emits **one series per bucket**, plus `_sum` and `_count`. For example, given:

- 20 URI templates.
- 4 HTTP methods.
- 5 observed status codes.
- 15 instances.
- 12 buckets (including `+Inf`).

Theoretical maximum series by illustrative multiplication:

```text
20 × 4 × 5 × 15 = 6,000 label combinations
6,000 × (12 buckets + _sum + _count) = 84,000 series
```

This is a **theoretical upper bound across those listed dimensions**, not a guarantee of 84,000 series: many combinations never occur, and real metrics/labels/buckets differ from this example. Yet the math shows how a small change in bucket count multiplies across URIs, statuses, methods, and replicas.

To optimize:

- Use **URI templates** like `/orders/{id}`, never raw URLs with order IDs.
- Never attach `user_id`, `session_id`, `request_id`, or `trace_id` to histogram labels.
- Enable detailed distributions only on critical meters, using sensible min/max bounds.
- Trim unneeded instrumentation tags where doing so preserves metric identity and meaning.
- Monitor application memory footprint (histograms hold counters in memory) plus Prometheus ingest and storage.

## 11. Subtle Mistakes When Verifying Histograms

| Symptom | Possible Cause | How to Verify |
| --- | --- | --- |
| `_sum` and `_count` present, no `_bucket` | Histogram not enabled for that meter or meter name mismatch | Check `application.properties`, Actuator meter name, and exposition |
| Buckets exist yet `le="0.3"` is missing | 300 ms SLO not configured or label format differs from expected | Inspect all `le` values at the endpoint to confirm an exact 300 ms bucket |
| Buckets appear on exporter yet missing in Prometheus | Job scrapes wrong endpoint, metric relabel dropped them, or scrape/ingest failed | Compare HTTP body against Status → Targets and PromQL |
| `histogram_quantile()` returns no result | Missing `_bucket`, `le` dropped in aggregation, insufficient samples, or overly tight filter | Inspect bucket series and use a long enough rate window |
| p95 differs sharply from mean | Skewed distribution, tail latency, or interpolation across wide bucket | Compare `_sum/_count`, buckets, and real distribution; never equate p95 with mean |
| Service-wide p95 breaks after scaling | Scraping through load balancer, stripping `instance` pre-ingest, or wrong aggregation order | Scrape each replica; run `rate` before `sum by (le)` |
| 100 ms bucket doesn't rise despite traffic | Requests slower than 100 ms, mismatched label set, or incomplete requests | Generate controlled traffic; check `_count` and every bucket of the same series |
| Series count surges unexpectedly | Too many buckets × URIs/statuses/instances, or dynamic labels | Measure `count(_bucket)` and label cardinality; trim at the source |
| Only `quantile="0.95"` metric appears | Exporting client-side percentiles rather than classic histogram | Distinguish `publishPercentiles` from `publishPercentileHistogram` |
| Histogram names change after client upgrade | Micrometer/Prometheus registry or naming convention changed | Diff control/candidate endpoints; update queries after verification |

### 11.1. Client-Side Percentiles Do Not Replace Aggregatable Histograms

Micrometer supports `publishPercentiles(0.5, 0.95)` or `management.metrics.distribution.percentiles...` to compute percentiles inside the app. Those percentiles **cannot be averaged across instances** to obtain overall traffic p95.

**Statistically invalid:**

```promql
avg(http_server_requests_seconds{quantile="0.95"})
```

This yields the average of local p95s (if that metric exists), **not** service-wide p95. For aggregatable p95, use histogram buckets and `histogram_quantile()` as shown in Section 8. Nor should you turn on both client-side percentiles and percentile histograms simultaneously "just to have everything": some Prometheus Java Client versions do not support both under the same metric name, and client-side percentiles add extra series and overhead.

### 11.2. Dropping the `le` Label Destroys Classic Histograms

Broken configuration example:

```yaml
metric_relabel_configs:
  - action: labeldrop
    regex: le
```

All buckets sharing the remaining labels collapse into the **exact same series identity** once the bucket boundary disappears. Prometheus does not merge them into a new histogram; depending on the situation, samples are dropped or ingestion errors occur. Never drop `le` to cut cardinality. To have fewer buckets, configure range and boundaries in Micrometer or trim unnecessary meters.

## 12. Practice Exercise: Inspecting a Histogram from Raw Data

### Scenario

The `orders` service has two instances scraped every 15 seconds. After enabling histograms for `http.server.requests`, you receive the following **baseline** snapshot for one instance, one URI, and one HTTP method/status (`job` and `instance` omitted):

```text
http_server_requests_seconds_bucket{uri="/orders/{id}",method="GET",status="200",le="0.1"} 180
http_server_requests_seconds_bucket{uri="/orders/{id}",method="GET",status="200",le="0.3"} 240
http_server_requests_seconds_bucket{uri="/orders/{id}",method="GET",status="200",le="1.0"} 248
http_server_requests_seconds_bucket{uri="/orders/{id}",method="GET",status="200",le="+Inf"} 250
http_server_requests_seconds_count{uri="/orders/{id}",method="GET",status="200"} 250
http_server_requests_seconds_sum{uri="/orders/{id}",method="GET",status="200"} 32.6
```

**Questions:**

1. How many requests are in the snapshot? How many took ≤ 300 ms? How many took > 1 second?
2. What is the mean latency in seconds and milliseconds?
3. Can we assert p95 is exactly 300 ms? If not, roughly where does the estimate lie?
4. Write PromQL for the fraction of requests ≤ 300 ms across **all instances** over 5 minutes.
5. Write PromQL estimating p95 for URI `/orders/{id}` alone across both instances.
6. If one instance lacks `le="0.3"`, is the ≤ 300 ms ratio query still complete?
7. If `up=1` yet `_bucket` is empty, list the first three troubleshooting steps.

### Answers and Reasoning

1. There are **250** requests; **240** requests ≤ 300 ms; **250 − 248 = 2** requests > 1 second.
2. Mean = `32.6 / 250 = 0.1304 s = 130.4 ms`.
3. No. The 95% mark is observation 237.5, inside bucket `(100 ms, 300 ms]`. Under classic histogram linear interpolation, p95 is roughly **292 ms**, though this remains a bucket-dependent estimate.

**Fraction ≤ 300 ms:**

```promql
sum(
  rate(http_server_requests_seconds_bucket{
    job="orders",uri="/orders/{id}",le="0.3"
  }[5m])
)
/
sum(
  rate(http_server_requests_seconds_count{
    job="orders",uri="/orders/{id}"
  }[5m])
)
```

**p95 across all instances for that URI:**

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      job="orders",uri="/orders/{id}"
    }[5m])
  )
)
```

6. **Not complete.** If one instance lacks `le="0.3"`, the numerator omits that instance while the `_count` denominator still includes both, skewing the ratio. Standardize bucket configs across all replicas before treating the metric as an SLI.
7. Check (a) whether the endpoint returns `_bucket`, (b) whether the meter name and `percentiles-histogram`/`slo` are enabled for that exact meter, and (c) whether `metric_relabel_configs` drops buckets before ingestion. Then check PromQL labels and confirm requests generated observations.

**Note:** snapshot numbers are cumulative counters, whereas `rate(...[5m])` computes **windowed rates**, so a 5-minute query does not necessarily equal `240/250` from a single point-in-time snapshot. Never use one isolated snapshot to assert an SLI over the past 5 minutes.

## 13. Operational Procedure Before Broad Rollout

1. **Define the SLI/SLO:** which timer, which endpoint, seconds unit, millisecond threshold, and which requests belong in the sample.
2. **Verify meter names:** Spring Boot auto HTTP timer or custom timer? Confirm against Actuator and code.
3. **Select buckets:** place buckets at SLO boundaries, set `minimumExpectedValue`/`maximumExpectedValue` to fit the distribution, and avoid needlessly wide bucket sets.
4. **Verify dependencies:** Actuator + Prometheus registry per Spring Boot BOM; never mix legacy and new clients unintentionally.
5. **Generate controlled traffic:** in lab/staging, generate enough requests for the meter and key label groups.
6. **Inspect live exposition:** check `_bucket`, `le`, `+Inf`, `_sum`, and `_count` on the same label set; verify cumulative ordering.
7. **Scrape per instance:** check `up`, target URLs, and `scrape_samples_scraped`; compare exporter data against PromQL.
8. **Verify queries:** `rate`, ≤ SLO ratio, p95, and mean; preserve `le` for classic histograms; ensure matching numerator/denominator scope.
9. **Evaluate cost:** bucket series count, scrape load, app CPU/heap, TSDB, and remote write if enabled.
10. **Canary and rollback:** compare data and dashboards before/after rather than flipping histograms on across every service blindly without knowing cardinality impact.

## 14. Conclusion

**A Timer does not automatically publish a histogram.** With Spring Boot/Micrometer, you must explicitly enable percentile histograms or SLO buckets, generate real observations, and verify `_bucket{le=...}`, `_count`, and `_sum` at the **live Prometheus endpoint**. Classic histograms are cumulative counters by upper bound: to measure ratios under a threshold, select the matching bucket; to compute p95 across multiple replicas, run `rate()` per series and `sum by (le)` before `histogram_quantile()`.

Data quality takes more than valid properties syntax: buckets must match SLOs, labels must remain bounded, scrapes must target individual instances, and cardinality costs must be measured. That foundation allows histograms to drive Grafana dashboards and alerting rules without creating an illusion of false precision.

### Official References

- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): `publishPercentileHistogram()`, `serviceLevelObjectives()`, `publishPercentiles()`, min/max, and bucket costs.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): HTTP server metrics, Prometheus Actuator endpoint, and `management.metrics.distribution.*` settings.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): classic/native histograms, cumulative buckets, SLO and quantile calculations, and interpolation limits.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `histogram_quantile()`, `rate()`, classic and native histogram handling.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, timeouts, relabeling, and metric filtering.
