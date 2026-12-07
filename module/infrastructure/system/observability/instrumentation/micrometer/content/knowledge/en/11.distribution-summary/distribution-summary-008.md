# Distinguishing DistributionSummary in Micrometer from Prometheus Summary Type

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, `DistributionSummary` is a Micrometer meter type used to record the distribution of non-time numeric values, such as payload size, item count in a batch, or processed data volume. Prometheus also has a metric type named `Summary`. The two names look similar, yet they belong to two different conceptual layers.

`DistributionSummary` describes the instrumentation API used by the Java application. Prometheus `Summary` describes a data structure exported in the Prometheus exposition format. When connecting the two systems, you should not infer the exported data type solely from the meter name. You must understand how Prometheus Summary and Histogram represent metrics, how the Micrometer registry is configured, and verify the actual output at the export endpoint.

## 1. Two Concepts at Different Layers

Micrometer provides a unified API for applications to record metrics without depending directly on a single backend. `DistributionSummary` accepts numeric values, maintains statistics such as recording count and total value, and can configure percentiles or histograms depending on registry support.

Prometheus defines two metric types commonly used to describe distributions:

- **Summary**: exports total observation count, sum of values, and optionally client-side computed quantiles.
- **Histogram**: groups observations into thresholded buckets; Prometheus stores bucket counts so quantiles can be aggregated and computed on the server side.

| Term | Which Layer? | Role |
| --- | --- | --- |
| Micrometer `DistributionSummary` | Instrumentation API | Records distribution of non-time numeric values |
| Prometheus `Summary` | Metric type in exposition | Exports `_count`, `_sum`, and optionally quantile samples |
| Prometheus `Histogram` | Metric type in exposition | Exports cumulative buckets along with `_count` and `_sum` |

A `DistributionSummary` is not synonymous with a Prometheus Summary. The registry can map the meter to an exposition form matching configuration and backend capabilities. Therefore, distinguish the API name in code from the metric name and type actually received by Prometheus.

## 2. What Does DistributionSummary Measure?

`DistributionSummary` fits a numeric quantity that can take varying values across recordings. For example, each request has a different payload and we want to know how payload sizes are distributed.

```java
DistributionSummary payloadSize = registry.summary(
    "orders.payload.size",
    "format", "json");

payloadSize.record(512);
payloadSize.record(2048);
payloadSize.record(1024);
```

After three recordings, the summary has `count` equal to 3 and `totalAmount` equal to 3584. The unit of values is determined by the application's convention; in this example they are bytes.

When description, unit, and statistical configuration are needed, use the builder:

```java
DistributionSummary payloadSize =
    DistributionSummary.builder("orders.payload.size")
        .description("Size of order request payloads")
        .baseUnit("bytes")
        .tag("format", "json")
        .register(registry);

payloadSize.record(payload.length);
```

Common use cases:

- Request or response size in bytes.
- Number of records in a batch.
- Number of items processed in a single run.
- Size of imported or exported files.
- Other numeric values whose distribution needs to be observed over time.

If the quantity to measure is a duration, use `Timer`. `DistributionSummary` does not automatically interpret numeric units as time.

## 3. How Does Prometheus Summary Represent Data?

A Prometheus Summary can export three groups of information:

1. Quantile samples, usually carrying a `quantile` label such as `0.5`, `0.9`, or `0.99`.
2. `_sum`: sum of observed values.
3. `_count`: total number of observations.

Illustrative example of a Summary for payload size:

```text
# TYPE request_payload_bytes summary
request_payload_bytes{quantile="0.5"} 1024
request_payload_bytes{quantile="0.9"} 4096
request_payload_bytes{quantile="0.99"} 8192
request_payload_bytes_sum 245760
request_payload_bytes_count 100
```

This is illustrative data to explain the structure, not a fixed metric name produced by Micrometer. Quantiles are computed on the client side according to the Summary's configuration and time window. `_sum` and `_count` allow computing an average over a time range, but are not sufficient to reconstruct the full distribution or compute a new quantile on the server.

An important point is that a Summary's quantiles are usually only meaningful within the scope of the instance that computed them. If multiple instances each export a p95 quantile, you cannot sum or average those p95 values to get an accurate p95 for the whole service. Quantiles are not additive quantities.

## 4. How Does Prometheus Histogram Represent Data?

A Histogram divides observed values into thresholded buckets. Each `le` bucket indicates the number of observations less than or equal to that threshold. Buckets are cumulative: the bucket with threshold 4096 also includes observations that already fell into bucket 1024.

Example:

```text
# TYPE orders_payload_size_bytes histogram
orders_payload_size_bytes_bucket{le="1024"} 40
orders_payload_size_bytes_bucket{le="4096"} 85
orders_payload_size_bytes_bucket{le="8192"} 97
orders_payload_size_bytes_bucket{le="+Inf"} 100
orders_payload_size_bytes_sum 245760
orders_payload_size_bytes_count 100
```

The buckets show observation counts up to each threshold; `_sum` and `_count` are still exported. The `_bucket` and `le` label example here describes classic histograms. Prometheus also supports native histograms with different storage and query behavior; check the data type used by the exporter and ingestion configuration. With classic histograms, bucket data can be summed across instances sharing the same bucket boundaries, allowing Prometheus to compute aggregated quantiles using `histogram_quantile()`.

Example querying p95 across all instances:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(orders_payload_size_bytes_bucket[5m])
  )
)
```

`rate()` is applied to each bucket time series before aggregating by `le`. If you need to break down by service or a low-cardinality tag, add that dimension to `sum by`, for example `sum by (service, le)`. Metric and label names in the query must match the actual exposition endpoint.

## 5. Configuring DistributionSummary to Export Histograms

With Prometheus, histograms are usually the right choice when you need aggregated quantiles across multiple instances. You can enable percentile histograms and declare SLO thresholds on `DistributionSummary`:

```java
DistributionSummary payloadSize =
    DistributionSummary.builder("orders.payload.size")
        .description("Size of order request payloads")
        .baseUnit("bytes")
        .publishPercentileHistogram()
        .minimumExpectedValue(1L)
        .maximumExpectedValue(65536L)
        .serviceLevelObjectives(1024, 4096, 8192)
        .register(registry);
```

Then record values in the same unit:

```java
payloadSize.record(requestBody.length);
```

`publishPercentileHistogram()` asks Micrometer to create buckets suitable for a histogram-capable registry. `serviceLevelObjectives(...)` adds specific bucket boundaries at thresholds the application cares about. `minimumExpectedValue(...)` and `maximumExpectedValue(...)` bound the exported bucket range, helping control bucket count and histogram memory. For `DistributionSummary`, there is no default min/max range; enabling percentile histograms without bounding the range can cause Micrometer to select all 276 pre-defined buckets. Choose min/max based on the real data range; the values in the example are only illustrative limits for payloads up to 64 KiB.

Not every registry exports the exact same structure. Builder configuration is a request to Micrometer; the registry and integration version determine how that request translates into backend metrics. After configuring, check `/actuator/prometheus` or the corresponding export endpoint to verify that `_bucket`, `_sum`, and `_count` series are actually present.

## 6. Client-Side Percentiles vs. Server-Side Histograms

Micrometer can configure client-side computed percentiles with `publishPercentiles(...)`:

```java
DistributionSummary payloadSize =
    DistributionSummary.builder("orders.payload.size")
        .baseUnit("bytes")
        .publishPercentiles(0.5, 0.9, 0.95, 0.99)
        .register(registry);
```

These percentiles are computed inside the application/registry for each meter. They are useful when a local view is needed, but cannot be aggregated accurately into a percentile across all instances. The registry determines how they are represented in the backend. With Prometheus Java Client 1.x, client-side percentiles and histograms cannot be exported under the same metric name in the older combined manner; verify the actual registry version and configuration.

Histograms provide buckets for the backend to aggregate observations and estimate quantiles on the server. Comparison:

| Criterion | Client-Side Percentiles | Histogram Buckets |
| --- | --- | --- |
| Where quantiles are computed | Inside the application/registry | In the monitoring system such as Prometheus |
| Scope | Individual meter/instance | Aggregatable across multiple instances |
| Can quantiles be combined? | No | Sum buckets before computing quantiles |
| Data cost | Configured percentiles | Multiple buckets per tag combination |
| Prometheus query | Do not use `histogram_quantile()` on quantile samples | Use `histogram_quantile()` on bucket rates |

If the goal is a p95/p99 dashboard at the service level running multiple replicas, prefer histogram buckets supported by the registry. If observing a single instance or needing local percentiles, client-side percentiles may fit. With Prometheus Java Client 1.x, client-side percentiles and histograms cannot be exported simultaneously under the same metric name; confirm version limits before combining configurations.

## 7. Querying Count, Sum, and Average

Whether using Summary or Histogram, `_count` and `_sum` generally allow computing observation throughput and average value over a time window.

Recordings per second:

```promql
sum(rate(orders_payload_size_bytes_count[5m]))
```

Total bytes recorded per second:

```promql
sum(rate(orders_payload_size_bytes_sum[5m]))
```

Average payload size over a 5-minute window:

```promql
sum(rate(orders_payload_size_bytes_sum[5m]))
/
sum(rate(orders_payload_size_bytes_count[5m]))
```

These queries assume the exporter names series as in the example. Confirm actual names at the export endpoint. If there are no observations in the window, the denominator may be 0 or the query may return no data; dashboards should reflect a no-samples state rather than assigning a fake average.

## 8. Why Summary Quantiles Cannot Be Used to Aggregate Multiple Instances

Suppose a service has two instances:

- Instance A processes 100 requests, with a p95 payload size of 2 KB.
- Instance B processes 10,000 requests, with a p95 payload size of 8 KB.

Averaging the two p95 values to 5 KB does not produce an accurate p95 for the entire service. Each p95 was computed from a local distribution and does not carry enough information about all observations. Even if both instances had equal sample counts, averaging quantiles is still not guaranteed to equal the quantile of the combined data.

Histograms solve the aggregation problem by storing observation counts in buckets with shared boundaries. You sum bucket counts across instances and then compute quantiles from the merged distribution. The result is an estimate based on bucket resolution; accuracy depends on how buckets are chosen.

Therefore, do not write PromQL queries taking `avg()` of p95 quantile series from a Summary and call that result the service-wide p95. If aggregated percentiles are needed, export histogram buckets.

## 9. Controlling Cardinality and Bucket Cost

Each histogram bucket is multiplied by every tag combination. If a meter has many values of `region`, `channel`, `result`, and unbounded tags like `customerId`, time series counts can grow rapidly. Enabling histograms multiplies series count by the number of buckets.

Choose tags with finite value sets, for example:

- `format`: `json`, `xml`, `protobuf`.
- `result`: `success`, `failure`.
- `operation`: a defined set of operations.
- `region`: a fixed list of deployment regions.

Do not use `orderId`, `userId`, raw URLs, request IDs, or user-entered text as tags. Avoid configuring excessive buckets without corresponding operational questions. SLO thresholds should focus around the value region where the system needs classification or alerting.

## 10. Testing DistributionSummary

`SimpleMeterRegistry` can verify that the application records the right observation count and total amount without needing a Prometheus backend:

```java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class PayloadSizeMetricsTest {
    @Test
    void recordsCountAndTotalAmount() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        DistributionSummary summary =
            DistributionSummary.builder("orders.payload.size")
                .baseUnit("bytes")
                .register(registry);

        summary.record(512);
        summary.record(2048);
        summary.record(1024);

        assertEquals(3, summary.count());
        assertEquals(3584.0, summary.totalAmount());
    }
}
```

This unit test verifies recording logic at the Micrometer layer. It does not prove whether Prometheus receives a Summary or a Histogram. To test backend mapping, use the corresponding Prometheus registry in an integration test or start the application and inspect the exposition endpoint, including metric type, labels, and bucket/quantile series.

## 11. Common Pitfalls

| Symptom | Cause to Check |
| --- | --- |
| Assuming `DistributionSummary` always exports a Prometheus Summary | Confusing Micrometer abstraction with exposition metric type; check actual config and registry |
| Unable to compute service-wide p95 | Exporting only client-side quantiles or using Summary quantiles instead of histogram buckets |
| `histogram_quantile()` returns no result | Missing `_bucket` series, wrong metric name, or wrong `le` label |
| Average has the wrong unit | Recording values in multiple units into the same meter or mismatched `baseUnit` |
| Series count spikes after enabling histogram | Too many buckets or high-cardinality tag combinations |
| Average has data while quantile is missing | `_sum`/`_count` exist but histogram buckets or quantile samples are not exported |
| Unit tests pass yet metric is missing on dashboard | `SimpleMeterRegistry` does not test the Prometheus registry's export format |

When numbers are not as expected, check in order: recorded values and units in `DistributionSummary`, histogram/percentile configuration, registry in use, exposition output, and finally PromQL. Looking only at the meter name in code is not enough to determine which Prometheus metric type was received.

## 12. Application Principles

`DistributionSummary` is a Micrometer meter for recording numeric value distributions; Prometheus Summary is a metric type with client-side quantiles along with `_sum` and `_count`; Prometheus Histogram stores buckets so they can be aggregated and quantiles computed on the server side. The three concepts are related, not identical.

If you need p95/p99 at the service-wide level, configure histogram buckets on `DistributionSummary`, keep bucket boundaries consistent across instances, and query with `histogram_quantile()` after summing buckets. Use client-side percentiles when local observation is needed and understand the aggregation limits. Finally, inspect the export endpoint to confirm the registry actually emits the data that dashboards query.

## References

- [Micrometer: Distribution Summaries](https://docs.micrometer.io/micrometer/reference/concepts/distribution-summaries.html)
- [Micrometer: Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html)
- [Prometheus: Histograms and Summaries](https://prometheus.io/docs/practices/histograms/)
- [Prometheus: Metric Types](https://prometheus.io/docs/concepts/metric_types/)
