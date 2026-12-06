# Configuring histograms, percentiles, and SLO buckets

In the **Customizing Metrics** chapter of Spring Boot Actuator, choosing how to represent a distribution is just as important as recording processing times. An average can look low while a subset of users waits a very long time. Histograms preserve distribution information, percentiles describe the tail, and service level objective (SLO) boundaries directly count how many requests meet a committed threshold.

This lesson uses Micrometer to export timers to Prometheus. Query examples apply to **classic histograms**, which have time series with the `_bucket` suffix. Native histograms and other registries require their own formats and queries. Distribution configuration does not automatically create dashboards, alerts, or change health/readiness status.

## 1. Translating operational requirements into measurements

Suppose a service has the following target:

> At least 99% of POST requests to the /orders route, including both successful and failed requests, must complete within 250 ms over a 30-day evaluation window.

This is a **latency** objective. An error response returned in 20 ms still meets the timing condition under the definition above. If you need to measure "fast and successful," you must add a success condition to the definition and specify which requests belong in the denominator.

Three questions require three different measurements:

| Question | Data used | Example |
|---|---|---|
| How long does each request take on average? | Total duration and request count | Average over 5 minutes |
| What is the latency of the slow requests? | Observation distribution | p95 or p99 |
| How many requests meet the commitment? | Count at the exact threshold and total count | Percentage completed within 250 ms |

An **SLI** is the measured indicator, such as the proportion under 250 ms. An **SLO** is the target set on that indicator, such as at least 99% over 30 days. A 250 ms **histogram boundary** only produces the data needed to measure; it does not contain the 99% target or the 30-day window.

Do not use p95 as a substitute for every question. Achieving a p95 under 250 ms is not enough to prove that 99% of requests complete under 250 ms.

## 2. What does a histogram store?

Prometheus classic histograms use buckets with an `le` label representing an **inclusive upper bound**. Counts accumulate across bounds: an 80 ms observation contributes to the 100 ms, 250 ms, 500 ms, and `+Inf` buckets. Do not interpret buckets as disjoint intervals. See [Prometheus histogram metric types](https://prometheus.io/docs/concepts/metric_types/).

Suppose there are six observations:

```text
40 ms, 80 ms, 120 ms, 200 ms, 300 ms, 900 ms
```

| Upper bound | Cumulative count |
|---|---:|
| 100 ms | 2 |
| 250 ms | 4 |
| 500 ms | 5 |
| 1 s | 6 |
| +Inf | 6 |

The proportion meeting the 250 ms threshold is `4 / 6 ≈ 66.67%`. Summing all buckets would count a single observation multiple times.

A histogram also has a total count and a total duration sum. For timers exported to Prometheus, durations are represented in seconds. An illustrative excerpt of the data:

```text
http_server_requests_seconds_bucket{uri="/orders",method="POST",le="0.25"} 4
http_server_requests_seconds_count{uri="/orders",method="POST"} 6
http_server_requests_seconds_sum{uri="/orders",method="POST"} 1.64
```

This example omits other tags commonly present on HTTP timers for readability. The total of 1.64 seconds equals the sum of the six observations above. Timer suffixes are described in [Micrometer Prometheus](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html).

## 3. Two ways to produce percentiles

The 95th percentile, often written p95, is a value describing where roughly 95% of observations fall below it. Implementations typically use approximations; this value is not an absolute guarantee for every user.

| Collection approach | Where percentiles are computed | Aggregability |
|---|---|---|
| Client-side percentiles | The application computes p50, p95, p99 per meter and tag set | Individual percentiles cannot be merged to derive a service-wide percentile |
| Percentile histograms | The application exports buckets, the backend computes percentiles | Compatible buckets can be summed and a combined percentile computed |

Client-side percentiles are useful when the backend cannot compute percentiles from histograms or when you need values per individual meter. With Prometheus and multiple replicas, histograms fit aggregation requirements. Do not enable both by default: besides extra overhead, Prometheus Java Client 1.x does not support both modes simultaneously under the same metric name. See [Micrometer Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html).

### Do not average per-instance p95 values

Suppose instance A handles 10,000 fast requests and instance B handles 20 slow requests. Averaging the two p95 values gives equal weight to both instances despite the different traffic volumes. A weighted average also cannot recover the lost distribution.

The way to aggregate classic histograms is to compute the rate of increase for each bucket, sum the corresponding buckets, and then compute the quantile. The summed series must measure the same meaning and have compatible boundaries. If replicas use different boundary sets during a rollout, aggregated results may be skewed.

## 4. Per-meter configuration in Spring Boot

Spring Boot provides `management.metrics.distribution.*` properties to customize distributions. Configuration keys use Micrometer names such as `http.server.requests`, whereas the exported Prometheus name may be `http_server_requests_seconds_*`. Do not use the Prometheus-renamed metric name as the Boot configuration key.

| Property | Purpose |
|---|---|
| `percentiles-histogram` | Enables a bucket set for backend percentile estimation |
| `percentiles` | Selects percentiles computed inside the application |
| `slo` | Adds specific boundaries for service level objective measurement |
| `minimum-expected-value` | Lower bound of the auto-generated bucket range |
| `maximum-expected-value` | Upper bound of the auto-generated bucket range |
| `expiry`, `buffer-length` | Tunes local statistics that have an expiration mechanism |

See [Spring Boot: Per-meter customizations](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html). Do not assume the default number of buckets is identical across all Micrometer versions.

### 4.1. Histogram for viewing p95/p99 and measuring SLOs

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
  metrics:
    distribution:
      percentiles-histogram:
        "http.server.requests": true
      slo:
        "http.server.requests": 100ms,250ms,500ms,1s
      minimum-expected-value:
        "http.server.requests": 1ms
      maximum-expected-value:
        "http.server.requests": 5s
```

The application needs Actuator, the Prometheus registry, and HTTP instrumentation that actually records this timer. The Prometheus endpoint must be accessible to the monitoring system in accordance with the application's security policy.

In a Maven project using Spring Boot dependency management:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

Let Boot manage compatible versions of Micrometer and the registry. Generate some requests before inspecting, because meters or time series may not appear until recorded.

The configuration above exports a bucket set for percentiles and adds the SLO bounds. It does not mean only the four buckets listed in YAML are exported. Overlapping boundaries do not cause an observation to be counted extra times within the same bucket.

### 4.2. Measuring only a few fixed thresholds

If you only need the proportion under 250 ms and 1 s:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        "http.server.requests": false
      slo:
        "http.server.requests": 250ms,1s
```

With classic histograms exported to Prometheus, this keeps the required measurement bounds without enabling the entire auto-generated boundary set. Having fewer buckets reduces cost, but percentiles interpolated from a very sparse boundary set can be inaccurate. If you only need to know "how many requests meet 250 ms," compute the ratio directly at that bound.

### 4.3. Exporting only application-computed percentiles

This is an alternative choice, not something to add on top of a histogram configuration:

```yaml
management:
  metrics:
    distribution:
      percentiles:
        "checkout.payment": 0.5,0.95,0.99
```

`0.95` represents p95; `95` is not equivalent. Do not simultaneously enable `slo` or `percentiles-histogram` for the same metric if the registry requires choosing one export mode.

Each value is tied to an individual meter and tag set. Changing the Prometheus query window does not cause local percentiles to be recomputed from raw observations over that entire window.

### 4.4. Prefixes and units

Distribution keys match by meter name prefix; longer matches take precedence. The `all` key can apply broadly. An overly short key may affect more meters than expected. See [Spring Boot application properties appendix](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html).

For timers, write `250ms` or `1s` explicitly to avoid relying on the default unit for unitless numbers. For a `DistributionSummary` measuring payload size or business values, boundaries are numeric values in the summary's unit; `250ms` is not a universal setting for every meter type.

## 5. Expected range is not a timeout

`minimum-expected-value` and `maximum-expected-value` are for designing the distribution structure. They do not cancel requests, clamp actual durations to the maximum value, or replace timeouts on HTTP clients, gateways, or databases.

An expected range ending at 5 s does not turn a 12 s request into 5 s. For a Prometheus classic histogram timer, that request still contributes to count, sum, and the `+Inf` bucket. Lacking finite bounds far enough out reduces tail resolution.

Choose the range based on data and operational questions. If there is a 30 s timeout while finite buckets only reach 1 s, it becomes hard to distinguish 2 s latency from 20 s latency. Opening a very wide range across thousands of tag sets also increases cost. Do not use the maximum expected value as proof that no request exceeds that value.

## 6. Business timer with Java configuration

The HTTP timer reports processing time at the HTTP boundary. The phase that calls a payment gateway may need its own timer to pinpoint which part is slow.

```java
package com.example.observability;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class PaymentMetricsConfiguration {

    @Bean
    Timer paymentAuthorizationTimer(MeterRegistry registry) {
        return Timer.builder("checkout.payment.authorization")
                .description("Time spent authorizing a payment")
                .tag("provider", "primary")
                .publishPercentileHistogram()
                .serviceLevelObjectives(
                        Duration.ofMillis(100),
                        Duration.ofMillis(250),
                        Duration.ofSeconds(1))
                .minimumExpectedValue(Duration.ofMillis(1))
                .maximumExpectedValue(Duration.ofSeconds(5))
                .register(registry);
    }
}
```

In a synchronous business method where the timer has been injected:

```java
Timer.Sample sample = Timer.start();
try {
    paymentGateway.authorize(command);
} finally {
    sample.stop(paymentAuthorizationTimer);
}
```

The `finally` block also records the duration of failed calls. The example does not yet separate outcomes by tag. If needed, pick a finite set of values such as `success`, `timeout`, `error`; never use exception messages or transaction IDs as tags.

For asynchronous processing, stop the timer when the result actually completes. Stopping immediately upon returning a `CompletableFuture` or publisher measures task creation time rather than completion time.

Choose one owner for distribution policy: Boot configuration or the builder. If the same meter receives multiple configurations, you need to understand filter ordering and merge behavior. Do not assume re-registering a timer with the same name and tag set replaces an existing configuration. Time recording and window statistics are described at [Micrometer: Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html).

## 7. Querying on Prometheus

The queries below assume:

- The exported metric name is `http_server_requests_seconds`.
- Labels `application="orders-service"`, `uri="/orders"`, and `method="POST"` are present.
- The `application` label is added via a common tag or monitoring pipeline.
- Replicas use the same boundary set.
- A 5-minute window has enough scrapes and traffic to interpret.

The URI label may be a template like `/orders/{id}`, rather than a raw URL containing an ID. Use the exact value exported by the application.

### 7.1. Shared p95 across all replicas

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      application="orders-service",
      uri="/orders",
      method="POST"
    }[5m])
  )
)
```

Keep `le` when aggregating classic histograms. To get one result per route, use `sum by (uri, le)` and adjust the URI filter.

Order matters: `rate` processes each series' counter, `sum` combines across replicas, and finally the quantile is computed. Do not average per-pod p95 values. See [Prometheus histograms and summaries guide](https://prometheus.io/docs/practices/histograms/).

### 7.2. Proportion completing within 250 ms

```promql
sum(
  rate(http_server_requests_seconds_bucket{
    application="orders-service",
    uri="/orders",
    method="POST",
    le="0.25"
  }[5m])
)
/
sum(
  rate(http_server_requests_seconds_count{
    application="orders-service",
    uri="/orders",
    method="POST"
  }[5m])
)
```

A result of `0.997` means roughly 99.7% of measured requests in the window met the threshold. Multiply by 100 if the dashboard displays percentages.

This is a timing-only proportion matching the initial definition. If the SLI requires "fast and successful," add the success condition to the numerator and keep the proper eligible request set in the denominator. Do not filter errors out of the denominator just to make the ratio look better.

With a 99% SLO, the allowed failure budget is `1 - 0.99 = 0.01`. You can observe the proportion failing the threshold over 5 minutes via `1 - SLI_5m`. Dividing that ratio by `0.01` indicates relative error budget burn rate; alert design still requires windows, sustained duration, and sufficient traffic conditions.

A 5-minute window is a short-term signal, not a conclusion for a 30-day SLO. To compute a 30-day ratio, you can use `sum(increase(bucket[30d])) / sum(increase(count[30d]))` with the same filters, or recording rules that store counts under an appropriate design. Do not take an unweighted average of 5-minute ratios because each interval has a different request volume.

### 7.3. Average duration

```promql
sum(rate(http_server_requests_seconds_sum{
  application="orders-service",uri="/orders",method="POST"
}[5m]))
/
sum(rate(http_server_requests_seconds_count{
  application="orders-service",uri="/orders",method="POST"
}[5m]))
```

Average and p95 answer different questions. Place them alongside traffic volume and threshold pass rate to avoid drawing conclusions from a single curve.

### 7.4. No traffic

A denominator of 0 can turn a ratio into `NaN`. Quantiles are also meaningless when there are no observations. Do not arbitrarily convert a "no data" state into 100% SLO compliance.

Alerts can combine the ratio with a minimum count or minimum request rate condition. Thresholds must reflect the product: 10 requests/day and 10,000 requests/second require different interpretations.

## 8. Accuracy depends on boundaries

If p95 falls between 100 ms and 1 s, the backend must estimate its position inside a wide interval. Narrower buckets around the region of interest reduce value error while creating more series.

Separate two situations:

1. **Measuring the ratio at exactly 250 ms:** when a 250 ms bucket exists, the numerator is counted directly at that bound.
2. **Estimating p99:** the backend infers the value from buckets, so interpolation error remains.

Changing a p95 query to p99 does not require declaring `percentiles: 0.99` if an appropriate histogram already exists. If only client-side p95 is exported, the backend has no distribution from which to compute p99.

Keep measurement contract bounds consistent. Changing an SLO from 250 ms to 300 ms requires inspecting the data: two buckets at 250 ms and 500 ms do not tell you the exact count under 300 ms. You can estimate from the distribution, but you must call it an estimate.

Details on bucket handling, the infinite bound, and interpolation are described at [Prometheus: histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_quantile).

## 9. Distinguishing time windows

| Time span | Belongs to | Example |
|---|---|---|
| Scrape interval | How often Prometheus collects data | Every 15 seconds |
| Expiring statistics window | Micrometer in the application | `expiry` and `buffer-length` |
| Range selector | PromQL query | `rate(...[5m])` |

Statistics such as local max or local percentiles have an expiration mechanism. With ring-buffer structures, the time until samples expire completely relates to `expiry × buffer-length`; exact details depend on the registry.

Prometheus classic histograms use bucket counters that accumulate from process start and do not reset on every `expiry`. Setting `expiry: 5m` does not replace `rate(bucket[5m])` and does not make exported data contain only the last five minutes. See [Timer window statistics mechanics](https://docs.micrometer.io/micrometer/reference/concepts/timers.html).

Restarting the application resets local counters. Use `rate` or `increase` per series to handle resets; manual comparison of two scrapes must account for this.

## 10. Cost: bucket count multiplied by tag sets

One histogram produces multiple time series:

```text
Approximate series count =
    tag sets × (exported buckets + auxiliary series)
```

Auxiliary series typically include count, sum, and depending on the registry, max or metadata. This is an estimate, not an exact formula for every version.

For example, with 1,200 tag sets, each exporting 40 buckets and 3 auxiliary series: that metric alone has roughly `1,200 × 43 = 51,600` series. Adding a customer ID tag with thousands of values can cause costs to spike sharply.

Practical choices:

- Enable histograms only on timers tied to operational decisions.
- Keep tags bounded, such as HTTP method, templated route, and status group.
- Avoid raw URLs, request IDs, session IDs, and user IDs in tags.
- Use SLO-only buckets when only a few thresholds are needed.
- Narrow the range after understanding the tail, while tracking out-of-range counts.
- Measure actual series counts on the endpoint and backend after deployment.

Application memory also depends on internal histograms, percentile precision, and the registry. Do not infer cost solely from the number of lines on a dashboard. For non-time data, value range and scaling also affect bucket counts; see [Micrometer: Distribution Summaries](https://docs.micrometer.io/micrometer/reference/concepts/distribution-summaries.html).

## 11. Verifying along the data pipeline

1. **Confirm the meter is recorded.** Generate traffic on the exact route. If the metrics endpoint is exposed in a protected environment, check the raw name via `/actuator/metrics` and `/actuator/metrics/http.server.requests`.
2. **Inspect registry output.** Read `/actuator/prometheus` and locate `http_server_requests_seconds_bucket` and the `le="0.25"` bound.
3. **Check units.** `250ms` in YAML corresponds to 0.25 seconds in the Prometheus example, not `le="250"`.
4. **Verify scraping.** The target must be up and the backend must receive the exact series observed.
5. **Add filters incrementally.** Add application, URI, and method only after a raw query returns data, so label mismatches are easy to spot.
6. **Use a controlled observation set.** On a dedicated practice timer, record the six durations from section 2 and match every bucket. Real HTTP timers include other processing overhead, so they will not equal an injected sleep duration exactly.
7. **Verify replica consistency.** When changing buckets, do not use a mixed-configuration rollout phase to draw conclusions about combined distribution accuracy.

Example of inspecting data locally with PowerShell:

```powershell
$response = Invoke-WebRequest -Uri 'http://localhost:8080/actuator/prometheus'
$response.Content -split "\r?\n" |
    Select-String 'http_server_requests_seconds_(bucket|count|sum)'
```

If the endpoint requires authentication, use credentials granted by the system. Exposing Prometheus does not require opening sensitive endpoints such as `env` or `configprops`.

`/actuator/metrics` is for meter diagnostics; `/actuator/prometheus` shows the Prometheus registry's scrape output. Do not use the absence of buckets in the metrics endpoint JSON as sole proof that histograms are not working.

## 12. Common pitfalls

| Symptom | What to check | How to address |
|---|---|---|
| Count/sum exist, but no buckets | Meter name, distribution config, registry | Enable distribution on the exact Micrometer name and check the endpoint |
| No 250 ms bound | Only auto-generated buckets enabled | Add explicit SLO bounds |
| Shared p95 differs from average of pod p95s | Aggregation is measuring a different quantity | Sum buckets first, then compute quantile |
| Empty query | Wrong label, URI, or exported name | Inspect raw series before filtering |
| p99 near the highest finite bound | Range does not cover the tail enough | Widen the range appropriately and investigate slow requests |
| Ratio becomes NaN | No traffic | Display a no-data state |
| Series count spikes | Broad histogram, high-cardinality tags | Narrow meters, buckets, and tag sets |
| Changed YAML, but meter did not change immediately | Meter already registered, config loading lifecycle | Apply via deployment cycle and re-verify |
| Aggregated buckets are inconsistent | Replicas have different bounds | Synchronize configuration |
| Health stays UP while SLO drops | Health and SLIs serve different purposes | Alert on metrics; design readiness separately |

## 13. Hands-on exercise

Create a `demo.delivery.duration` timer in a lab environment with bounds of 100 ms, 250 ms, 500 ms, and 1 s.

1. Record observations of 40, 80, 120, 200, 300, and 900 ms.
2. Find the count and the count at each bucket.
3. Calculate the pass rate at 250 ms by hand before writing the query.
4. Also enable `percentiles-histogram` and observe how the series count changes.
5. Record an additional 8 s observation when the expected range ends at 5 s; inspect count, sum, `+Inf`, and tail resolution.
6. Run two instances with the same bounds, send uneven traffic across them, and compare summing histograms against averaging per-instance p95 values.

Make sure you can explain the following questions:

- Why is the sum of all buckets greater than the total request count?
- Why are a 250 ms bound, a 99% target ratio, and a 30-day window all required to define an SLO?
- Why can changing p95 to p99 in a histogram query require no application changes?
- Why is `maximum-expected-value: 5s` not a timeout?
- Why is having no traffic different from achieving 100% SLO compliance?

A meaningful configuration connects product requirements, distribution data, queries, and cost. With Spring Boot Actuator, choose the right timers, add the right SLO bounds, use histograms when aggregating percentiles, and verify exported data before building dashboards or alerts.
