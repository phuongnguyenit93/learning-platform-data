# Setting min/max expected values to control bucket count

When exporting Spring Boot Actuator metrics via Micrometer to Prometheus, a single histogram can generate more time series than expected. Cost grows with the number of bucket boundaries, actual label combinations, and application instances. If the value range is designed too broadly, the system has to maintain and collect many buckets that add little useful information.

This lesson walks through defining expected value ranges, configuring histograms for `Timer` and `DistributionSummary`, estimating cost, and verifying against exported output. The focus is on retaining enough granularity to detect incidents and evaluate SLOs while keeping observability resources under control.

## 1. Understanding expected value ranges accurately

A processing duration metric might take values from a few milliseconds to tens of seconds. However, the interval where you need fine-grained visibility under normal operating conditions may only be `5 ms` to `5 s`.

Micrometer provides two concepts:

- `minimumExpectedValue`: expected lower bound used when configuring the distribution.
- `maximumExpectedValue`: expected upper bound used when configuring the distribution.

For auto-generated percentile histograms, these bounds constrain the range of the pre-generated bucket boundary set. Narrowing the range can reduce the number of finite buckets exported and reduce resources spent tracking distributions. The exact bucket count depends on meter type, registry, Micrometer version, and any additional boundaries.

**Expected ranges are not input validation rules.** Setting an upper bound of `5 s` does not mean an `8 s` execution is clamped to `5 s`, discarded, or canceled. That value is still recorded in the timer's count and total duration. With Prometheus classic histograms, the `+Inf` bucket still covers observations beyond the finite upper bound.

To reject oversized payloads or abort overly slow requests, you need separate business validation, request limits, or timeouts. Histogram configuration only governs how data is measured and represented.

| Concept | What it controls | What cannot be inferred |
|---|---|---|
| Expected value range | Range of auto-generated buckets and distribution setup | That every observation falls within the range |
| SLO buckets | Boundaries serving specific business questions | That granularity is sufficient to estimate every percentile |
| Timeout | Wait or execution limit per the respective mechanism | That the histogram automatically has a bucket at the timeout |
| Input limit | Values accepted by business logic | That a metric's series count is already bounded |
| Meter labels | How data is partitioned into measurement sets | That a narrow value range reduces label values |

## 2. Why do buckets create significant cost?

With classic histograms, Prometheus typically receives series like:

```text
checkout_processing_seconds_bucket{operation="place_order",le="0.05"} 320
checkout_processing_seconds_bucket{operation="place_order",le="0.2"} 470
checkout_processing_seconds_bucket{operation="place_order",le="1.0"} 496
checkout_processing_seconds_bucket{operation="place_order",le="5.0"} 499
checkout_processing_seconds_bucket{operation="place_order",le="+Inf"} 500
checkout_processing_seconds_count{operation="place_order"} 500
checkout_processing_seconds_sum{operation="place_order"} 66.8
```

This is an illustrative example of a bucket set, not a guarantee of the entire output from the configurations below.

Buckets are **cumulative**: the value at `le="0.2"` counts all observations less than or equal to `0.2 s`, including observations already counted in the `0.05 s` bucket. One execution is not added only to a single disjoint bucket series.

Let:

- `B` be the number of bucket series per label combination, **including `+Inf`**.
- `L` be the number of label combinations actually occurring per instance.
- `R` be the number of scraped instances.

You can estimate the main histogram footprint as:

```text
Series count ≈ (B + 2) × L × R
                     └─ _count and _sum
```

This formula excludes auxiliary series like `_max` or other components provided by the registry/exporter. If `L` already accounts for labels across all targets, do not multiply by `R` again.

For example, in a system with `200` label combinations per instance and `10` instances:

| Illustrative option | Buckets per combination | Estimated series |
|---|---:|---:|
| Wide range | 80 | `(80 + 2) × 200 × 10 = 164,000` |
| Narrow range | 24 | `(24 + 2) × 200 × 10 = 52,000` |

The two bucket numbers in the table are for cost calculation only; always count actual output to see how many buckets your application configuration produces.

If scraped every `15 s`, each series produces roughly `5,760` samples/day when the target runs continuously. A difference of `112,000` series corresponds to roughly `645 million` samples/day. You cannot convert sample count directly into a fixed byte count: compression, label churn, WAL, indexes, retention, remote write, and backend storage mechanics all affect actual cost.

Narrowing the range can reduce:

- Memory used to track histograms inside the application.
- Prometheus endpoint response size and scrape duration.
- Number of series, samples, and remote write volume.
- Volume of data read when computing distributions.

The reduction is not necessarily linear across components. If labels still have high cardinality, optimizing the value range only solves part of the problem.

## 3. Choosing a range from operational questions

Suppose an ordering service needs to answer:

1. What percentage of requests complete within `200 ms`?
2. Are p95 and p99 rising in the range from tens of milliseconds to a few seconds?
3. Are any requests exceeding the expected `5 s` timeout?

An initial range could be `5 ms` to `5 s`, with SLO buckets at `50 ms`, `200 ms`, `1 s`, and `5 s`.

To choose bounds on solid footing:

1. Identify the unit and quantity being measured. Internal code execution, HTTP calls waiting on downstreams, and batch job completion follow different distributions.
2. Gather data representing peak hours, low traffic, startup, cache misses, and known incidents.
3. Place explicit boundaries at SLO thresholds, timeouts, or alert levels.
4. Pick a range wide enough to analyze the critical tail. Do not take p99 from a single quiet period as a rigid upper bound.
5. Estimate bucket count and series count, then verify against actual output.

If an operation normally takes `20 ms` to `800 ms`, an upper bound measured in hours is rarely useful on the same histogram. Conversely, a background job might run for minutes and should not share a range with HTTP requests.

The lower bound should also make sense. Choosing `1 ns` for a network operation only meaningful in milliseconds wastes resources on a region that informs no decision. Setting the lower bound too high sacrifices resolution for fast operations.

## 4. Configuring timers with Spring Boot

The examples below use Spring Boot Actuator and Micrometer's Prometheus registry. The project needs the corresponding dependencies, for instance with Gradle:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-actuator'
runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
```

Let Spring Boot manage dependency versions through the project's dependency management. Examples focus on classic histograms; if your system uses native histograms, evaluate format and cost under the actual native configuration.

Set the distribution policy in `application.yml`:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,prometheus"
  metrics:
    distribution:
      percentiles-histogram:
        checkout.processing: true
      minimum-expected-value:
        checkout.processing: 5ms
      maximum-expected-value:
        checkout.processing: 5s
      slo:
        checkout.processing: 50ms,200ms,1s,5s
```

The `checkout.processing` keys use the **Micrometer meter name**, not the name converted when exporting to Prometheus. For example, the `http.server.requests` meter is typically exported starting with `http_server_requests_seconds`, yet distribution config still uses `http.server.requests`.

Create and reuse the timer:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class CheckoutMetrics {
    private final Timer processingTimer;

    public CheckoutMetrics(MeterRegistry registry) {
        this.processingTimer = Timer.builder("checkout.processing")
                .description("Time spent processing an order")
                .tag("operation", "place_order")
                .register(registry);
    }

    public void observe(Runnable action) {
        processingTimer.record(action);
    }
}
```

The `observe` method measures how long `action` runs. Attaching `operation="place_order"` creates a finite label value; never put order IDs, email addresses, or dynamic URL content in labels.

Exposure config makes the endpoint publishable over web; access permissions still depend on security and network setup. In production environments, allow only the metrics collector to access necessary management endpoints while keeping application endpoint protections intact.

Policy changes should take effect when meters are initialized. Updating a configuration file does not guarantee an already-registered meter will rebuild itself; deploy or restart instances following your system's configuration lifecycle.

## 5. Configuring directly on the builder when needed

If only a single timer requires a dedicated policy, you can declare the policy at registration time:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;

public class CheckoutTimerFactory {
    public static Timer create(MeterRegistry registry) {
        return Timer.builder("checkout.processing")
                .description("Time spent processing an order")
                .tag("operation", "place_order")
                .minimumExpectedValue(Duration.ofMillis(5))
                .maximumExpectedValue(Duration.ofSeconds(5))
                .serviceLevelObjectives(
                        Duration.ofMillis(50),
                        Duration.ofMillis(200),
                        Duration.ofSeconds(1),
                        Duration.ofSeconds(5))
                .publishPercentileHistogram()
                .register(registry);
    }
}
```

This is an alternative to placing the same policy in YAML. Choose one owner for policy management so effective configuration is easy to audit. Avoid registering the same name and label set multiple times expecting each registration to yield a timer with a different range: the registry identifies meters by name and tags, and may return the existing meter.

In the example above:

- `publishPercentileHistogram()` requests generating a histogram for backend percentile computation.
- `minimumExpectedValue` and `maximumExpectedValue` bound the range of auto-generated buckets.
- `serviceLevelObjectives` adds exact boundaries needed to measure SLO requirements.

SLO buckets are configured separately from the auto-generated bucket set. Do not treat the maximum expected value as a tool that automatically strips out any SLO bucket outside the range. Keep SLOs inside the expected range and inspect the output to avoid unintentionally expanding the bucket set again.

If an organization wants to apply one policy across multiple meters, it can manage that via prefix configuration or a conditional `MeterFilter`. Scope conditions precisely to the target meter group so a multi-second HTTP range does not accidentally apply to a batch timer running for minutes.

## 6. When only SLOs are needed, reduce buckets further

If a dashboard only needs the completion rate within `200 ms` and the count exceeding `5 s`, a histogram with many auto-generated boundaries may be unnecessary.

One option is to configure only the required SLO buckets:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        checkout.processing: false
      slo:
        checkout.processing: 200ms,5s
```

With a Prometheus registry supporting this export mode, SLO boundaries can still produce histogram buckets without enabling the auto-generated percentile bucket set. Verify via the endpoint because export behavior depends on the registry and project configuration.

In return, two finite buckets do not provide enough resolution for flexible p95 or p99 analysis. `histogram_quantile` may still return a value from a sparse histogram, but accuracy and operational usefulness can be poor. Your choice should flow from the questions you need answered:

| Need | Suitable approach |
|---|---|
| Only need proportions under a few fixed thresholds | Explicitly chosen SLO buckets |
| Need aggregated percentiles across instances | Histogram with suitable range and resolution |
| Need to inspect every individual slow occurrence | Pair metrics with tracing or controlled logging |
| Need to cut costs caused by fast-growing dynamic labels | Fix labeling strategy first, then optimize buckets |

Do not replace a histogram with per-instance client-side percentiles if dashboards require cluster-wide percentiles. Averaging per-instance p99 values does not yield the p99 of all requests.

## 7. Applying to DistributionSummary

`Timer` measures duration; `DistributionSummary` fits quantities such as payload size or batch item count. The two meter types have different unit semantics.

Example tracking payload sizes from `1 KiB` to `10 MiB`:

```java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;

public class PayloadMetrics {
    private final DistributionSummary payloadSize;

    public PayloadMetrics(MeterRegistry registry) {
        this.payloadSize = DistributionSummary.builder("upload.payload.size")
                .description("Size of uploaded payloads")
                .baseUnit("bytes")
                .minimumExpectedValue(1_024)
                .maximumExpectedValue(10 * 1_024 * 1_024)
                .serviceLevelObjectives(
                        64 * 1_024,
                        1_024 * 1_024,
                        10 * 1_024 * 1_024)
                .publishPercentileHistogram()
                .register(registry);
    }

    public void recordPayload(long byteCount) {
        payloadSize.record(byteCount);
    }
}
```

Summary bounds are numeric values in the recorded unit. `baseUnit("bytes")` describes the unit; it does not automatically convert passed kilobytes into bytes. The application must record `byteCount` consistently.

A `12 MiB` payload is still recorded as `12 MiB`; configuring `10 MiB` does not cap upload size. If you need to enforce payload limits at the HTTP or business layer, configure those limits separately.

For measurements with very small ranges such as ratios from `0` to `1`, carefully consider scaling and explicit buckets. Never copy time values like `5ms` and `5s` onto a summary measuring bytes or ratios.

## 8. Reading out-of-range data accurately

Suppose the system records `1,000` executions, of which `995` take at most `5 s` and `5` take `8 s`.

When a finite `5 s` bucket exists, the corresponding output might look like:

```text
checkout_processing_seconds_bucket{operation="place_order",le="5.0"} 995
checkout_processing_seconds_bucket{operation="place_order",le="+Inf"} 1000
checkout_processing_seconds_count{operation="place_order"} 1000
```

The five slow observations still appear in count, sum, and `+Inf`. However, without finite buckets above `5 s`, the histogram cannot tell whether those five observations clustered around `6 s`, `8 s`, or `30 s`.

This is a resolution limit. When a target quantile falls into the `+Inf` bucket, classic histogram `histogram_quantile` may return the highest finite boundary per its handling rules. Therefore, a p99 curve sitting near the upper bound does not prove every request stayed below that bound.

To track out-of-range volume, also use bucket-based ratios. For instance, with a `200 ms` bucket exported as `le="0.2"`:

```promql
sum(rate(checkout_processing_seconds_bucket{le="0.2"}[5m]))
/
sum(rate(checkout_processing_seconds_count[5m]))
```

This query gives the proportion of observations taking at most `200 ms` over the recent window. When there is no traffic, the denominator is `0` and must be handled by dashboards or alerts per policy.

If the `5 s` bucket is exported as `le="5.0"`, the exceedance ratio can be computed as:

```promql
1 - (
  sum(rate(checkout_processing_seconds_bucket{le="5.0"}[5m]))
  /
  sum(rate(checkout_processing_seconds_count[5m]))
)
```

Verify the actual `le` string on the endpoint or in Prometheus before using the selector; numeric formatting can vary across export formats. Also add `job`, `service`, or appropriate environment labels so different applications sharing a metric name are not merged accidentally.

When sufficient buckets exist, an instance-aggregated p95 query looks like:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(checkout_processing_seconds_bucket[5m])
  )
)
```

Keep the `le` label when summing buckets. To break out results per operation, use `sum by (le, operation)` and filter to the proper service scope.

## 9. Verifying range and bucket counts after deployment

An effective verification workflow consists of the following steps.

### 9.1. Measure before changing

Record actual bucket count, series count, scrape size, and active queries. Specifically look for `le` selectors or recording rules that depend on boundaries about to be removed.

### 9.2. Apply configuration and generate representative traffic

Deploy the configuration, generate some traffic for the registered meter, and read the Prometheus endpoint over an authorized management access path. Meters or label combinations that have never been created may not appear in output yet.

For local testing with appropriate security configuration:

```text
GET http://localhost:8080/actuator/prometheus
```

Find lines starting with `checkout_processing_seconds_bucket`. Count `le` boundaries for **a single label combination and a single instance** before extrapolating to the entire system. Counting every bucket line across multiple tags and treating that as the bucket count of one histogram gives the wrong answer.

### 9.3. Test boundary and out-of-range points

In a test environment, record durations such as `2 ms`, `50 ms`, `200 ms`, `1 s`, `5 s`, and `8 s`. You can record `Duration` values directly onto a test timer; you do not need to force a real HTTP request to sleep for seconds just to test buckets.

Verify that:

- Count increases for all valid observations recorded, including values outside the expected range.
- Total duration reflects the original values.
- Cumulative buckets increment at the right boundaries.
- The `+Inf` bucket covers observations exceeding the finite upper bound.
- Critical SLO buckets are still present.

### 9.4. Cross-check series counts in Prometheus

Example counting bucket series within a job scope:

```promql
count(checkout_processing_seconds_bucket{job="checkout-service"})
```

Example viewing bucket counts per `instance` and `operation` combination:

```promql
count by (instance, operation) (
  checkout_processing_seconds_bucket{job="checkout-service"}
)
```

If the meter carries other varying labels, you must include them in the grouping or filter to a fixed label set. Otherwise, results merge multiple combinations and no longer reflect a single histogram's bucket count.

### 9.5. Monitor cost and usefulness

Compare series count, scrape payload, scrape duration, application memory, and backend cost before and after. Also check whether narrowing the range causes quantiles to pile up at the upper bound or drops buckets required by alerts.

Do not expect historical disk usage to drop immediately. Existing series and recorded data remain governed by retention and storage mechanics; dropping buckets primarily reduces newly generated data volume.

## 10. Notes when changing ranges in a multi-instance cluster

During a rolling deployment, some instances may still export the old bucket set while new instances export a different bucket set. When summing buckets across these instances, a boundary present on only a subset of instances can be mistaken as representing all traffic.

For example, suppose a `200 ms` bucket exists on all versions, while `300 ms` exists only on the older version. The `300 ms` bucket sum then misses requests from new instances, whereas larger buckets include requests from both versions. The combined distribution becomes inconsistent and percentile results can skew.

To reduce impact:

- Keep critical SLO buckets consistent across instances.
- Roll out configuration changes cleanly within controllable boundaries.
- When investigating during a transition window, group or filter by a deployment version label if one already exists in your system.
- Wait for instances and the `rate` window to stabilize before drawing conclusions about cluster-wide percentile shifts.

Do not add detailed build version tags to every meter just to handle a single transition if doing so introduces unnecessary cardinality. Prefer target labels or already-managed deployment metadata.

## 11. Common pitfalls

| Symptom | Common cause | How to resolve |
|---|---|---|
| Narrowed range, yet bucket count barely drops | Many SLO buckets remain, config misses meter, or meter was not recreated | Check Micrometer name, effective config, and output after restart |
| Configuring under `checkout_processing_seconds` has no effect | Used exported name instead of meter name | Use `checkout.processing` in Micrometer config |
| Count still rises for requests exceeding `5 s` | Mistook expected range for an observation filter | Keep the measurement; configure separate timeouts if needed |
| p99 frequently sits near the upper bound | Range too narrow or distribution tail exceeds last finite bucket | Check exceedance ratio and widen range deliberately |
| Series count remains huge after reducing buckets | Labels like user ID or dynamic paths create too many combinations | Normalize routes, remove dynamic labels, keep finite value sets |
| SLO query returns no data | Required bucket no longer exists or `le` mismatch | Declare SLO explicitly, inspect output and selector |
| Storage cost does not drop immediately | Old data remains within retention | Compare new ingestion rate and monitor over time |
| Percentiles jump sharply during rolling deploy | Instances export mismatched bucket sets | Check bucket consistency and query scope |

## 12. Hands-on exercise

Apply this to a `checkout.processing` timer in a test environment:

1. Enable a histogram with a relatively wide range, such as `1 ms` to `60 s`, and record the actual boundaries.
2. Generate a representative set of durations, including values below `5 ms` and above `5 s`.
3. Change the range to `5 ms` to `5 s`, keep SLO buckets at `200 ms` and `5 s`, then reinitialize the application.
4. Record the same duration set from the previous step in a clean run. Compare count, sum, and buckets sharing identical boundaries.
5. Count the series for one label combination, then calculate the impact for `20` label combinations and `8` instances of a hypothetical system.
6. Compute the ratio at or below `200 ms`, the ratio exceeding `5 s`, and p95. Explain why a percentile can lose resolution even though count remains exact.
7. Try keeping only SLO buckets and evaluate whether that still answers all dashboard questions.

Document the bounds, units, observed bucket count, tags used, and the operational question each bucket serves. Do not treat a fixed bucket count from documentation as the pass criterion across every registry version.

## 13. Completion criteria

A sensible value-range configuration satisfies all of the following conditions:

- Lower and upper bounds match the measured quantity, unit, and actual service behavior.
- Queryable SLO thresholds have explicit buckets.
- Out-of-range observations remain visible through count, sum, `+Inf`, and appropriate exceedance ratios.
- Bucket and series counts are measured from real output, accounting for tags and instances.
- Dashboards, alerts, and percentile queries retain enough resolution for operational decisions.
- Metrics endpoints are exposed and protected within the application's administrative access scope.

The goal is to spend granularity on the data region that helps detect and diagnose incidents. A narrow range is only valuable when it preserves the information needed to operate the service safely and understand its behavior accurately.
