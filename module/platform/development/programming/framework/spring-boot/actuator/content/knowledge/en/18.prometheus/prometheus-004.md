# Understanding _count, _sum, and _bucket series for Timers

When exporting metrics from Spring Boot Actuator to Prometheus, a `Timer` or `DistributionSummary` usually does not appear as a single value. The registry can produce `_count`, `_sum`, `_bucket`, and sometimes additional components depending on configuration.

These components answer different questions: how many observations occurred, what is the total measured quantity, and how are observations distributed? Misreading them can make dashboards show wrong units, compute wrong average durations, or report unfounded percentiles.

This lesson focuses on data exported to Prometheus, especially classic histograms. Registries using different mechanisms or native histograms may represent data differently from the `_bucket` lines illustrated here.

## 1. What do Timer and DistributionSummary measure?

`Timer` measures duration and invocation count of observed operations. Examples: HTTP handling time, partner calls, or executing a business step.

`DistributionSummary` measures the distribution of a non-time numeric quantity. Examples: payload size, batch item count, or message size.

| Meter type | One recording represents | Count | Sum |
|---|---|---|---|
| `Timer` | An operation with a duration | Number of recorded operations | Total duration |
| `DistributionSummary` | A numeric observation such as payload size | Number of recorded observations | Sum of recorded values |

For a summary measuring payload size, count is the number of payloads, not bytes. For a timer, sum is the total duration of measured operations, not wall-clock uptime of the process.

The Micrometer class name `DistributionSummary` does not guarantee the metric is exported as a Prometheus `summary` type under every configuration. When histograms are enabled, the registry may export a histogram structure with buckets. Always read configuration and actual output rather than inferring the entire export format from the Java class name.

## 2. Three core components

### 2.1. Count: how many observations were recorded?

Count increments with each valid observation recorded. For a timer recorded `5` times, count is `5`, whether each execution took `10 ms` or `10 s`.

In Prometheus, for example:

```text
checkout_processing_seconds_count{operation="place_order"} 5
```

The `_seconds_count` suffix does not mean count carries the unit seconds. The metric family name carries the time unit, while the count value remains an observation count.

### 2.2. Sum: what is the total measured quantity?

Example:

```text
checkout_processing_seconds_sum{operation="place_order"} 2.82
```

Five operations spent a combined total of `2.82 s` in timer-measured duration. From these two values, you can compute the average:

```text
Average = sum / count
        = 2.82 s / 5
        = 0.564 s
        = 564 ms
```

This is the average of observations over the scope represented by sum and count. With cumulative counters since instance startup, direct division usually gives the lifetime average since meter creation, not just the last five minutes.

### 2.3. Bucket: how many observations did not exceed a threshold?

Classic histograms use the `le` label, short for "less than or equal." Example:

```text
checkout_processing_seconds_bucket{operation="place_order",le="0.3"} 3
```

This means there are `3` observations less than or equal to `0.3 s`. It does not mean three observations fell between `0.1 s` and `0.3 s`, unless you have already subtracted the preceding bucket.

Each bucket boundary creates a separate series per label combination. Exact boundaries depend on distribution policy and registry.

## 3. Complete example with a Timer

Suppose five durations are recorded sequentially:

```text
50 ms, 120 ms, 250 ms, 800 ms, 1,600 ms
```

Converted to seconds:

```text
0.05 s, 0.12 s, 0.25 s, 0.8 s, 1.6 s
```

Total:

```text
0.05 + 0.12 + 0.25 + 0.8 + 1.6 = 2.82 s
```

If the histogram has boundaries `0.1 s`, `0.3 s`, `1 s`, and `2 s`, the corresponding data is:

| Boundary | Observations not exceeding boundary | Cumulative count |
|---|---|---:|
| `0.1 s` | `0.05` | 1 |
| `0.3 s` | `0.05`, `0.12`, `0.25` | 3 |
| `1 s` | Plus `0.8` | 4 |
| `2 s` | Plus `1.6` | 5 |
| `+Inf` | All observations | 5 |

Exposition excerpt:

```text
checkout_processing_seconds_bucket{operation="place_order",le="0.1"} 1
checkout_processing_seconds_bucket{operation="place_order",le="0.3"} 3
checkout_processing_seconds_bucket{operation="place_order",le="1.0"} 4
checkout_processing_seconds_bucket{operation="place_order",le="2.0"} 5
checkout_processing_seconds_bucket{operation="place_order",le="+Inf"} 5
checkout_processing_seconds_count{operation="place_order"} 5
checkout_processing_seconds_sum{operation="place_order"} 2.82
```

This is an illustrative boundary set. When Micrometer's auto-generated bucket set is enabled, output may contain many more boundaries.

Do not sum `1 + 3 + 4 + 5 + 5` to calculate request count. Because buckets are cumulative, one observation can be counted in multiple buckets. Total count is `5`, also reflected by the `+Inf` bucket of the same histogram.

To find the number of observations in the interval `(0.1 s, 0.3 s]`, subtract:

```text
bucket(0.3) - bucket(0.1) = 3 - 1 = 2
```

Brackets matter: an observation of exactly `0.1 s` already belongs to the lower bucket and is excluded by subtraction; an observation of exactly `0.3 s` remains in the resulting interval.

## 4. Example with a DistributionSummary measuring payloads

Suppose four payload sizes are recorded:

```text
1 KiB, 2 KiB, 3 KiB, 8 KiB
```

The application records values in bytes:

```text
1,024, 2,048, 3,072, 8,192 bytes
```

Then:

```text
count = 4
sum   = 14,336 bytes
mean  = 14,336 / 4 = 3,584 bytes = 3.5 KiB
```

For a meter named `upload.payload.size` with base unit bytes, exported names typically look like:

```text
upload_payload_size_bytes_count 4
upload_payload_size_bytes_sum 14336
upload_payload_size_bytes_bucket{le="1024.0"} 1
upload_payload_size_bytes_bucket{le="4096.0"} 3
upload_payload_size_bytes_bucket{le="8192.0"} 4
upload_payload_size_bytes_bucket{le="+Inf"} 4
```

Labels, numeric formatting, and the full bucket list must be verified from actual registry output.

Two common unit mistakes:

- Reading `_count = 4` as `4 bytes`, when it means four payloads.
- Recording `8` while declaring `baseUnit("bytes")` expecting the registry to understand `8 KiB`.

Base unit describes the unit of recorded values; it does not guess input units to convert them. If bytes is chosen as the unit, every call recording measurements must supply bytes.

## 5. Configuring and recording data in Spring Boot

The project needs Spring Boot Actuator and the Prometheus registry. Example Gradle dependencies:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-actuator'
runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
```

Expose the needed endpoints per your environment's administrative access rules:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,prometheus"
```

Example creating two meters with histograms and explicit SLO boundaries:

```java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;
import org.springframework.stereotype.Component;

@Component
public class WorkloadMetrics {
    private final Timer processing;
    private final DistributionSummary payloadSize;

    public WorkloadMetrics(MeterRegistry registry) {
        this.processing = Timer.builder("checkout.processing")
                .description("Time spent processing checkout")
                .tag("operation", "place_order")
                .minimumExpectedValue(Duration.ofMillis(10))
                .maximumExpectedValue(Duration.ofSeconds(2))
                .serviceLevelObjectives(
                        Duration.ofMillis(100),
                        Duration.ofMillis(300),
                        Duration.ofSeconds(1),
                        Duration.ofSeconds(2))
                .publishPercentileHistogram()
                .register(registry);

        this.payloadSize = DistributionSummary.builder("upload.payload.size")
                .description("Size of an uploaded payload")
                .baseUnit("bytes")
                .minimumExpectedValue(1_024)
                .maximumExpectedValue(8_192)
                .serviceLevelObjectives(1_024, 4_096, 8_192)
                .publishPercentileHistogram()
                .register(registry);
    }

    public void recordProcessing(Duration duration) {
        processing.record(duration);
    }

    public void recordPayload(long byteCount) {
        payloadSize.record(byteCount);
    }
}
```

Recording `Duration` directly is suitable for testing a controlled synthetic distribution. In real business logic, use `Timer.record(...)` or `Timer.Sample` to measure actual execution time rather than passing an estimated duration.

The builder here explicitly enables histograms. Not every timer or summary exports `_bucket` by default. Count and sum can exist even when histogram buckets do not.

If distribution policy is managed in `application.yml` or a `MeterFilter`, pick one clear owner so multiple layers do not set SLOs and expected ranges at the same time.

## 6. From cumulative values to windowed rates

In Prometheus, count, sum of non-negative observations, and classic buckets are typically cumulative quantities over an instance's lifetime. To inspect recent behavior, use windowed rates of increase rather than reading cumulative totals directly.

### 6.1. Operations per second

```promql
sum by (operation) (
  rate(checkout_processing_seconds_count{job="checkout-service"}[5m])
)
```

The result is in operations/second. The window must contain enough scrape samples to estimate a rate; right after startup or when scraping is interrupted, data may be insufficient.

### 6.2. Total measured duration per second

```promql
sum by (operation) (
  rate(checkout_processing_seconds_sum{job="checkout-service"}[5m])
)
```

The result means seconds of recorded processing duration per wall-clock second. It can exceed `1` when multiple operations execute concurrently.

For example, ten requests running in parallel for one second and each taking one second yield ten seconds of duration per second. This is not proof the application used `1,000%` CPU; timers can include I/O wait time and overlapping work.

### 6.3. Recent average duration

```promql
sum by (operation) (
  rate(checkout_processing_seconds_sum{job="checkout-service"}[5m])
)
/
sum by (operation) (
  rate(checkout_processing_seconds_count{job="checkout-service"}[5m])
)
```

Result unit is seconds/operation. Multiply by `1000` if a dashboard requires milliseconds, or let the dashboard convert units per panel settings.

When there are no operations, the denominator can be `0`. Display or handle no-traffic states per dashboard/alert policy; never treat missing data as `0` latency.

For a summary measuring bytes, the same division gives average size per observation. The rate of `_sum` gives bytes recorded per second, while the rate of `_count` gives payloads per second.

## 7. Multi-instance aggregation must be weighted

Suppose over the same time interval:

| Instance | Observations | Total duration | Average |
|---|---:|---:|---:|
| A | 100 | 10 s | 100 ms |
| B | 10 | 10 s | 1,000 ms |

The cluster-wide average is:

```text
(10 s + 10 s) / (100 + 10)
= 20 / 110 s
≈ 181.8 ms
```

Taking a simple average of `100 ms` and `1,000 ms` yields `550 ms`, which is wrong because the two instances handled different observation counts.

Therefore, sum both sum and count over the exact same scope before dividing. With cumulative counters, compute `rate` per series before summing so per-instance resets are handled.

Also preserve identical grouping dimensions in numerator and denominator. If the numerator groups by `operation` while the denominator only sums the entire service, the result is no longer the intended per-operation average duration.

## 8. Using buckets to evaluate SLOs

Suppose the requirement is "at least 95% of checkouts complete within 300 ms." With a `0.3 s` bucket, the pass ratio can be calculated as:

```promql
sum by (operation) (
  rate(checkout_processing_seconds_bucket{
    job="checkout-service",
    le="0.3"
  }[5m])
)
/
sum by (operation) (
  rate(checkout_processing_seconds_count{
    job="checkout-service"
  }[5m])
)
```

The ratio lies between `0` and `1` when data and scope align. Using the five-observation table above, the ratio at or below `300 ms` is `3/5 = 60%`.

The exceedance ratio equals `1 - pass_ratio`. "No more than" corresponds to `<=`; if a business requirement uses a different inequality, pay attention to how it maps to bucket boundaries.

The `le` selector must match how the registry formats values. For instance, `1 s` may export as `"1.0"` in a format; check actual output before copying selectors.

If the histogram lacks an exact bucket at `300 ms`, you cannot read the exact ratio under `300 ms` simply by picking a nearby bucket. Either add the boundary needed for the SLO or accept an explicitly documented approximation.

To obtain the rate of observations in the `(100 ms, 300 ms]` interval, subtract the rates of two buckets sharing all remaining labels:

```promql
sum by (operation) (
  rate(checkout_processing_seconds_bucket{
    job="checkout-service", le="0.3"
  }[5m])
)
-
sum by (operation) (
  rate(checkout_processing_seconds_bucket{
    job="checkout-service", le="0.1"
  }[5m])
)
```

Never add cumulative buckets together to form a new total request count.

## 9. Using histograms to estimate percentiles

Count and sum suffice for averages, yet reveal nothing about distribution shape. Two duration sets can share identical count and sum while one has a very slow tail.

With classic histograms, a p95 query looks like:

```promql
histogram_quantile(
  0.95,
  sum by (le, operation) (
    rate(checkout_processing_seconds_bucket{
      job="checkout-service"
    }[5m])
  )
)
```

Preserving the `le` label during aggregation is mandatory so boundaries remain distinguishable. Keep `operation` if you need a separate percentile per operation. Apply appropriate service, environment, or job filters to avoid merging unrelated distributions.

Percentiles from histograms are **bucket-based estimates**, not Prometheus receiving every raw duration. With a window matching the counts in our illustrative table, the 95th percentile position sits inside `(1 s, 2 s]`. Classic histogram linear interpolation estimates roughly `1.75 s`:

```text
Target rank = 0.95 × 5 = 4.75
Lower bucket has 4 observations, upper bucket has 5
Estimate = 1 + (4.75 - 4) / (5 - 4) × (2 - 1)
         = 1.75 s
```

This tiny example only illustrates interpolation, not enough data to evaluate p95 in production. Results depend on bucket boundaries and the assumed distribution inside the interval; histograms do not know exact positions of individual observations.

To raise resolution in critical regions, add buckets or tune the range. Enabling dense buckets across every region can spike costs substantially without improving actual operational decisions.

If pre-computed client-side percentiles with a `quantile` label are exported, never average per-instance p95 values to derive a cluster-wide p95. Histogram buckets can be aggregated when boundaries and measurement semantics align; pre-computed quantiles lack that additive property.

## 10. Understanding the +Inf bucket and out-of-range observations

The `+Inf` bucket covers all observations in the histogram. For the exact same label set and observation data, its count should mirror total count.

Suppose the finite upper bound is `2 s`, yet an `8 s` execution occurs:

```text
checkout_processing_seconds_bucket{operation="place_order",le="2.0"} 5
checkout_processing_seconds_bucket{operation="place_order",le="+Inf"} 6
checkout_processing_seconds_count{operation="place_order"} 6
checkout_processing_seconds_sum{operation="place_order"} 10.82
```

The `8 s` observation is still recorded. The expected range or last bucket does not clamp durations down to `2 s`.

However, without finite buckets above `2 s`, histogram data cannot tell whether out-of-range observations were `3 s`, `8 s`, or `30 s`. When a quantile lands in `+Inf`, the result is bounded by how the function handles the infinite bucket and no longer describes the out-of-range tail accurately.

Therefore, also monitor the ratio exceeding the highest finite boundary, along with logs or traces for slow operations. Do not interpret a p99 curve sitting near the upper bound as proof that no request exceeded that bound.

Comparing endpoints at different times while traffic is flowing can show differing counts. When checking the relationship between count and `+Inf`, use the same label scope and same snapshot or query window.

## 11. Distinguishing count, sum, max, and derived values

| Component | Question answered | What it cannot answer alone |
|---|---|---|
| `_count` | How many observations occurred? | How large/slow was each observation? |
| `_sum` | What is the total recorded quantity? | What does the distribution tail look like? |
| `_sum / _count` | What is the average over the scope? | What are p95, p99, or max? |
| `_bucket{le="x"}` | How many observations did not exceed `x`? | Exact value of each observation inside the bucket? |
| `_max` if exported | Maximum per meter's windowing rules | Permanent lifetime max or cluster percentile? |
| `histogram_quantile(...)` | Percentile estimated from buckets | Exact quantile from raw observations? |

Do not treat the highest finite bucket as max: bucket boundaries are configuration, whereas max is observed data. Do not treat sum as the latency of "the latest request": it is the total across many operations.

## 12. Resets, query windows, and consistency

When an instance restarts, cumulative meter counters can start over from low values. That is a normal reset, not the application recording negative requests.

Applying `rate` or `increase` per series handles resets. `increase` uses window extrapolation so results can be fractional; do not assume it is an exact integer ledger of every business event.

When a rolling deployment changes bucket boundaries, some instances may export the old bucket set while others export the new set. Summing them all immediately can cause one boundary to represent only part of the traffic. Check bucket consistency and wait for query windows to stabilize before concluding percentiles shifted due to performance.

Tags must also have consistent semantics. Never combine a timer measuring downstream call time with a timer measuring full request time simply because both metrics were renamed to the same string.

## 13. Bucket cost and choosing granularity

If a histogram has `B` bucket series, including `+Inf`, its main footprint usually has roughly `B + 2` series per label combination: buckets, count, and sum. Auxiliary components can raise the total further.

Simple estimate:

```text
Series ≈ (B + 2) × actual label combinations × instances
```

Do not multiply by instances again if your label combination count already spans all targets. Do not assume every theoretical combination occurs in practice.

To control cost:

- Enable histograms only on measurements needing distributions or percentiles.
- Place SLO buckets right on thresholds you need to evaluate.
- Pick expected ranges fitting the unit and workload behavior.
- Keep tags bounded; avoid request IDs, user IDs, or URLs with dynamic parameters.
- Count buckets and series from real output before extrapolating cluster-wide.

If only a few fixed SLO ratios are needed, a deliberate SLO bucket set may suffice. If flexible p95/p99 analysis is needed, keep adequate resolution around the observed region.

## 14. Hands-on exercise

In a test environment, use the two meters from the example:

1. Record five durations `50`, `120`, `250`, `800`, and `1,600 ms` into the timer.
2. Record four payloads `1,024`, `2,048`, `3,072`, and `8,192 bytes` into the summary.
3. Read `/actuator/prometheus` over an authorized management path, locating count, sum, and SLO buckets.
4. Verify the timer has count `5` and sum corresponding to `2.82 s`; verify the summary has count `4` and sum `14,336 bytes`.
5. Compute the timer ratio at or below `300 ms` and the observation count in `(100 ms, 300 ms]`.
6. Record an additional `8 s` duration, then inspect count, sum, the last finite bucket, and `+Inf`.
7. Send the data into Prometheus, generate more activity over time, and compare cumulative counts against `rate` over a window with sufficient scrapes.
8. Compute average and p95; explain why they are not the same quantity.

When comparing results, use the same instance and tag set. An application with prior observations will no longer match the exact totals of a clean run.

## 15. Completion criteria

After this lesson, you should be able to:

- Distinguish observation counts from total duration or total volume.
- Read exported units accurately for `Timer` and `DistributionSummary`.
- Explain cumulative buckets, `le` boundaries, and the role of `+Inf`.
- Compute weighted averages from sum and count over the same scope.
- Use buckets for threshold pass ratios and histograms for estimated percentiles.
- Identify the effects of resets, query windows, tags, and inconsistent boundaries.
- Choose enough buckets for operations while controlling series cost.

Count and sum tell you volume and averages; buckets add distribution shape. Only when each component is read accurately and aggregated over matching scopes do metrics reliably reflect how an application behaves under load.
