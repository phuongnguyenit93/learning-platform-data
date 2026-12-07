# publishPercentiles for Computing Quantiles on the Application Side

When monitoring latency or data size, average values are usually insufficient to describe the real-world experience. An API may have an average processing time of 80 ms while a group of requests still takes several seconds. Percentiles provide visibility into the tail of the distribution: p95 is the threshold at or below which roughly 95% of observations fall, while roughly 5% of observations lie above that threshold.

Micrometer allows publishing quantiles computed directly inside the application using `publishPercentiles(...)`. This configuration is useful when you need to view p50, p95, or p99 per meter and per tag set. However, percentiles calculated on the application side cannot be accurately aggregated across multiple instances. If a single p95 is needed for the entire service, especially in Prometheus, a histogram is usually the better choice.

## 1. What does a percentile represent?

A percentile is a cutoff point in an observation distribution. For request processing time:

- **p50** is the median: roughly half of requests take no longer than this value.
- **p90** indicates that roughly 90% of requests take no longer than the threshold.
- **p95** indicates that roughly 95% of requests take no longer than the threshold.
- **p99** indicates that roughly 99% of requests take no longer than the threshold; this provides a view into the very slow tail.

For example, if an API's p95 is 420 ms in an observation window, it can be interpreted that roughly 95% of executions in the measured distribution had a duration not exceeding approximately 420 ms. The remaining roughly 5% were slower. This describes the distribution, not a guarantee that every request finishes within 420 ms.

A percentile is neither the maximum value nor the average. A few extremely slow requests can drive the max up sharply while having little effect on p95; conversely, if a significant portion of requests slows down, p95 will reflect that degradation.

### Why can averages hide problems?

Suppose there are 100 requests:

- 90 requests complete in 50 ms.
- 9 requests complete in 200 ms.
- 1 request completes in 5 seconds.

The average may look acceptable compared to the slowest request, whereas p95 shows the region where the slow group of requests begins to affect performance. When investigating user experience, examine multiple percentiles alongside throughput, error rate, and resource metrics.

## 2. Where does publishPercentiles execute?

`publishPercentiles(...)` instructs Micrometer to compute quantiles inside the application process. The distribution is tracked per meter identity—that is, the meter name combined with its tags. When the registry exports metrics, the calculated percentile values are published alongside the corresponding metric.

For example, suppose an application chooses to publish p50, p95, and p99 for a Timer. Each instance computes quantiles based on the observations that instance recorded for that meter. If there are multiple tag values, each tag combination can have its own set of percentile metrics.

This means:

- Computation happens on the application side without waiting for the backend to receive every raw sample.
- Results are tied to a specific meter and tag set.
- The backend receives precomputed percentile values, not the full distribution needed to reconstruct the whole.
- These values cannot be accurately aggregated into a global percentile by taking the average or max across instances.

Percentile values are estimates produced by Micrometer's distribution statistics mechanism; accuracy and sample retention depend on the implementation and configuration. A p95/p99 value should not be treated as an exact calculation over all historical requests.

Micrometer uses distribution statistics configuration to manage percentile publishing. The time scope and how data is maintained depend on the distribution statistics settings and library version. Therefore, a percentile value should not be understood as a cumulative statistic since application startup or over infinite history. When designing dashboards and alerts, determine the time window the data represents and verify the actual behavior of the version in use.

## 3. Configuring publishPercentiles for Timer

`Timer` is suitable for measuring execution duration. Percentiles can be selected when registering the meter:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class OrderMetrics {

    private final Timer processingTimer;

    public OrderMetrics(MeterRegistry registry) {
        this.processingTimer = Timer.builder("orders.processing")
                .description("Time spent processing an order")
                .publishPercentiles(0.50, 0.95, 0.99)
                .register(registry);
    }

    public void recordProcessing(Runnable operation) {
        processingTimer.record(operation);
    }
}
~~~

Each time `recordProcessing` is called, the Timer records the operation's duration. Micrometer updates the distribution and computes the requested percentiles. Register the Timer once in a bean and reuse it; do not create a new meter per request.

You can use `Timer.Sample` when you need to decide when to stop or record the outcome in a specific execution branch:

~~~java
Timer.Sample sample = Timer.start(registry);
try {
    processOrder(order);
} finally {
    sample.stop(processingTimer);
}
~~~

`Sample` measures the duration from start until stop. `finally` ensures the time is recorded even if the operation throws an exception. If you only need to measure a simple synchronous block of code, `Timer.record(...)` is usually more concise.

`Timer` normalizes durations to the unit used by the target registry. For Prometheus, durations are typically represented in seconds; do not manually convert percentile values to milliseconds in code if the backend already publishes them in another unit.

## 4. Configuring publishPercentiles for DistributionSummary

`DistributionSummary` is suitable for distributions of numeric quantities that are not necessarily time, such as payload size, number of records in a batch, or bytes written in a single operation.

~~~java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class PayloadMetrics {

    private final DistributionSummary payloadSize;

    public PayloadMetrics(MeterRegistry registry) {
        this.payloadSize = DistributionSummary.builder("http.request.payload")
                .description("Request payload size")
                .baseUnit("bytes")
                .publishPercentiles(0.50, 0.95, 0.99)
                .register(registry);
    }

    public void recordPayload(long bytes) {
        payloadSize.record(bytes);
    }
}
~~~

Each time it is called, `record(bytes)` adds an observation to the distribution. The p95 of payload size indicates the size threshold that roughly 95% of recorded payloads do not exceed. This differs from total bytes transferred; if you need total bytes, use a separate `Counter`.

Do not record the same quantity into a `DistributionSummary` with inconsistent units. For example, if some calls record bytes while others record kilobytes, the percentiles lose meaning. Normalize the unit before calling `record`.

## 5. Configuration with Spring Boot

In a Spring Boot application with a compatible Micrometer registry, percentiles can be configured per meter name in `application.yml`:

~~~yaml
management:
  metrics:
    distribution:
      percentiles:
        orders.processing: 0.5, 0.95, 0.99
        http.server.requests: 0.5, 0.95, 0.99
~~~

This configuration instructs Spring Boot to apply those percentiles to meters with matching names. The meter name must match the name registered in the registry; check the actual name when using framework auto-instrumentation because it may differ from names defined in business code.

If both in-code configuration and external configuration apply to the same meter, check the merging rules of the Spring Boot/Micrometer version in use. Avoid maintaining two inconsistent configuration sources that make it hard for operations teams to know which percentiles are actually published.

Enable only the percentiles you need. Publishing many quantiles across many meters and tag combinations increases the number of time series, scrape payload size, and storage cost.

## 6. Reading percentiles exported to Prometheus

With a Prometheus registry, percentiles computed on the application side are typically exported as summary quantiles—meaning with a `quantile` label on the corresponding metric. The exact name depends on the meter and the registry's naming normalization rules.

Illustrative example of a Timer metric exported as `orders_processing_seconds`:

~~~promql
orders_processing_seconds{quantile="0.95"}
~~~

This query reads the p95 value published by each instance. If an `instance` label is present, each instance can return its own percentile series. You can inspect instances individually to find a node with high latency.

Do not use `avg()` to get a service-wide p95 from individual p95 values. The average of percentiles is not the percentile of the combined dataset. `max()` likewise only shows the largest percentile among instances, not the global p95.

If you need to compare percentiles by route or service, retain the necessary tag dimensions and control cardinality. Avoid adding dynamic tags like user ID or full URL just to slice charts.

## 7. Important limitation: application-side percentiles cannot be aggregated

Suppose a service has two instances:

- Instance A handles 10,000 requests and has a p95 of 100 ms.
- Instance B handles 100 requests and has a p95 of 1,000 ms.

Averaging the two p95 values gives 550 ms, but 550 ms is not the p95 of the 10,100 requests. That calculation ignores the number of observations on each instance and the shape of the distribution within each instance.

Even if you know the request counts, you cannot accurately reconstruct the original distribution solely from each group's p95. A percentile is a summary cutoff point of a distribution; information about the remaining observations has already been lost.

Therefore:

- Use `publishPercentiles` when you need local percentiles per instance or per specific meter identity.
- Do not sum, average, or take the max of quantiles and call it a service-wide percentile.
- Use histograms when you need to aggregate distributions across multiple instances or multiple tag dimensions.

## 8. Comparing publishPercentiles vs. percentile histogram

Micrometer supports two common ways to publish distribution information:

| Criterion | publishPercentiles(...) | publishPercentileHistogram() |
| --- | --- | --- |
| Where percentiles are computed | Inside the application, per meter identity. | The backend can compute percentiles from exported histogram buckets. |
| Exported data | Precomputed quantile values. | Histogram buckets with cumulative observation counts per bucket. |
| Aggregating across instances | Precomputed quantiles cannot be accurately aggregated. | Buckets can be aggregated across instances before computing percentiles. |
| Query support | Read the published quantile directly. | Use functions such as `histogram_quantile` in Prometheus. |
| Cost | Creates an additional series per quantile and meter identity. | Can create many bucket series per meter identity. |
| Best suited for | Viewing local percentiles per instance. | Percentile dashboards and alerts at the service level or across multiple instances. |

Example configuring a Timer to export a histogram:

~~~java
Timer.builder("orders.processing")
        .description("Time spent processing an order")
        .publishPercentileHistogram()
        .register(registry);
~~~

With Prometheus, a query for p95 from the histogram looks like:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(orders_processing_seconds_bucket[5m])
  )
)
~~~

This query aggregates observation rates by the `le` bucket across the selected series and then estimates p95. In practice, retain the grouping labels needed by the dashboard, such as `service` or `route`:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, route, le) (
    rate(orders_processing_seconds_bucket[5m])
  )
)
~~~

Metric names in the examples must be replaced with the actual names from the application's Prometheus endpoint. If buckets at specific thresholds are needed for SLAs, you can configure service level objectives (SLO boundaries) rather than relying solely on default buckets.

You can enable both percentiles and histograms if there is a clear need for both purposes, though this increases cost. Prefer the single mechanism that matches the system's primary querying pattern.

## 9. Which percentiles should you choose?

Do not publish every percentile just because the API allows it. Every quantile adds more data and can make dashboards harder to read. Choose based on the question:

| Percentile | Common use |
| --- | --- |
| p50 | Track typical experience in the middle of the distribution. |
| p90 | Observe the group of requests slower than most requests. |
| p95 | Monitor tail latency for many APIs and SLOs. |
| p99 | Detect the very slow tail when traffic volume is high enough. |
| p99.9 | Use only when the system has sufficient volume and requires very high tail-latency analysis. |

High percentiles require many observations to stabilize. At low traffic, p99 can fluctuate wildly due to just a few requests. In that case, p95 or a histogram over a longer window may be more useful.

Tie percentiles to operational goals. If an SLO specifies that 95% of requests must complete under 300 ms, p95 is a direct metric for tracking that goal. If the goal focuses on the number of requests exceeding a threshold, a histogram with a bucket at the SLO threshold may support breach-rate queries better.

## 10. Statistical windows and result stability

Percentiles are computed from the distribution maintained by the meter in the application. The observation scope is not by default the entire history since application startup. Distribution statistics configuration can control the expiry and number of data buffers retained; default details depend on the Micrometer version and registry.

When interpreting dashboards:

- Identify which statistical window the percentile represents.
- Use the same configuration across instances for meaningful comparisons.
- Do not compare a percentile computed over a short window with one computed over a long window without noting the difference.
- Ensure traffic in the window is high enough for the monitored percentile to be meaningful.
- Check behavior when the application restarts or when a meter receives no new observations.

A percentile may have no useful value when there are not enough observations. Dashboards should represent the no-data state rather than substituting 0, because 0 ms can be misinterpreted as a very fast system.

## 11. Testing percentile configuration

`SimpleMeterRegistry` can be used to verify that a meter is created with the right name, tags, and records observations. However, verifying exact percentile values can depend on the statistical implementation and window configuration; avoid writing tests expecting an exact value when the algorithm only provides an estimate.

Example testing a Timer's registration and recording:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class PercentileTimerTest {

    @Test
    void registersTimerWithRequestedPercentiles() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();

        Timer timer = Timer.builder("orders.processing")
                .publishPercentiles(0.50, 0.95, 0.99)
                .register(registry);

        timer.record(() -> {
            // Simulate one completed operation.
        });

        assertThat(registry.find("orders.processing").timer()).isNotNull();
        assertThat(timer.count()).isEqualTo(1);
    }
}
~~~

To verify that percentile data is exported in the right format, include integration tests with the actual registry the application deploys. For Prometheus, inspect the exposition endpoint to confirm the `quantile` label appears and the metric name matches what queries and dashboards expect.

## 12. Common pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Thinking p95 is the maximum value | Misjudges tail latency. | Understand p95 is a distribution cutoff, not the max. |
| Averaging p95 across instances | Result is not the service-wide p95. | Use histograms to aggregate distributions. |
| Enabling too many quantiles | Increases series count and scrape/storage cost. | Choose percentiles based on SLOs and operational questions. |
| Using p99 at very low traffic | Results fluctuate strongly and are hard to interpret. | Check volume, pick an appropriate percentile or a different observation window. |
| Using local percentiles to compare across multiple pods | Does not reflect the combined request distribution. | Use percentile histograms and query on the backend. |
| Confusing percentiles with histograms | Selects the wrong export mechanism and query. | Distinguish precomputed quantiles from histogram buckets. |
| Not checking Timer units | Reads milliseconds as seconds or vice versa. | Verify units in exposition output and metric names. |
| Assuming percentiles span infinite history | Dashboards misinterpret the time scope. | Check distribution statistics window configuration. |
| Using high-cardinality tags | Creates many sets of percentiles and increases cost. | Restrict tags to finite value sets. |

## 13. Checklist before enabling publishPercentiles

- [ ] Identified the question to answer and the appropriate percentiles.
- [ ] Selected the right meter: `Timer` for durations, `DistributionSummary` for numeric quantities.
- [ ] Publishing only the percentiles actually needed.
- [ ] Identified the time scope of the distribution statistics.
- [ ] Evaluated the number of meter identities and tag values.
- [ ] Understood that percentiles computed per instance cannot be accurately aggregated.
- [ ] If service-wide percentiles are needed, selected histograms and appropriate bucket queries.
- [ ] Verified metric names, `quantile` labels, and units on the live endpoint.
- [ ] Dashboards clearly distinguish percentiles from max and average.
- [ ] Tests confirm the meter records observations and the registry exports data as expected.

`publishPercentiles(...)` is suitable when you need quantiles computed directly in the application for each meter identity. This mechanism gives a quick view of p50, p95, or p99 per instance. When the question requires a single shared percentile after combining data from multiple instances, export histograms so the backend has enough bucket data to compute global quantiles.
