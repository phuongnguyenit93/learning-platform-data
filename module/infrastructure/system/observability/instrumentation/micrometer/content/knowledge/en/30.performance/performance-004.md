# Cost of Histograms, Bucket Counts, and Client-Side Percentiles

Histograms and percentiles provide visibility into latency or size distributions, especially in the tail such as p95 and p99. However, each collection method carries its own cost: histograms produce many buckets and time series; client-side percentiles require data structures to approximate distributions and emit additional series for each percentile. When enabled across hundreds of meter IDs, memory, CPU, scraping, ingestion, and storage costs can increase substantially.

Micrometer provides two main approaches to observe percentiles for `Timer` and `DistributionSummary`: percentile histograms so the backend computes percentiles from buckets, and client-side percentiles where the application computes and publishes values directly. Choosing the right approach, bounding value ranges, and enabling them only for meters that truly need them helps balance accuracy, aggregability, and cost.

## 1. What Questions Do Histograms and Percentiles Answer?

A basic `Timer` or `DistributionSummary` typically provides `count`, total value (`sum`), and `max`. These measures are useful, yet they do not describe the full distribution:

- `Count` shows how many observations were recorded.
- `Sum` shows the total time or total value.
- `Max` shows the largest value within the corresponding statistical window.
- A percentile indicates that a proportion of observations falls below an approximate threshold.
- A histogram shows how many observations fall into defined value intervals.

For example, p95 = 250 ms means approximately 95% of calls took no longer than roughly 250 ms within the evaluated dataset and window. It does not mean every request took 250 ms, nor that the remaining 5% of requests were all equally slow.

A histogram partitions the value domain into buckets with fixed boundaries. When an observation is recorded, the corresponding bucket is updated. The backend can use those buckets to approximate percentiles or count observations meeting SLO limits.

## 2. Two Ways to Publish Percentiles in Micrometer

Micrometer supports two approaches:

| Approach | Where Percentiles Are Computed | Published Data | Aggregable Across Instances/Tags? |
| --- | --- | --- | --- |
| Percentile histogram | Backend computes from buckets. | Multiple buckets, plus count/sum and related data. | Can aggregate histograms and then compute approximate percentiles. |
| Client-side percentiles | Application computes from local data per Meter ID. | One series per requested percentile. | Cannot combine individual percentiles to compute system-wide percentiles. |

A Meter ID is the combination of meter name and all tags. Therefore, client-side p95 for route A on instance 1 and p95 for route A on instance 2 are two separate results. You cannot average those two p95 values to derive the service-wide p95.

With Prometheus or Atlas, histograms are usually the better choice when aggregating across multiple instances or dimensions. The backend uses PromQL `histogram_quantile` or an equivalent percentile calculation to derive quantiles from buckets.

Client-side percentiles remain useful when the backend does not support computing percentiles from histograms. In that case, the application exports pre-computed quantiles, but dashboards must keep them scoped to the exact Meter ID and never aggregate across other dimensions.

`publishPercentileHistogram` only takes effect with registries/backends that support percentile aggregation from histograms. If the backend does not support it, Micrometer does not export percentile histograms under this setting. Check your registry's capabilities before enabling it.

## 3. Configuring Both Approaches in Timer

Example enabling both approaches to illustrate the API:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;

Timer requestTimer = Timer.builder("checkout.request")
        .description("Checkout request duration")
        .publishPercentiles(0.50, 0.95, 0.99)
        .publishPercentileHistogram()
        .serviceLevelObjectives(
                Duration.ofMillis(100),
                Duration.ofMillis(300),
                Duration.ofSeconds(1))
        .minimumExpectedValue(Duration.ofMillis(1))
        .maximumExpectedValue(Duration.ofSeconds(5))
        .register(registry);

requestTimer.record(() -> checkoutService.process());
~~~

In production deployments, avoid enabling both client-side percentiles and percentile histograms by default. With a backend supporting histogram aggregation, histograms already provide the data needed to compute percentiles and aggregate across instances. Client-side percentiles are then typically redundant, adding extra series and consuming more memory.

If you only need per-instance percentiles and the backend does not support histogram queries, drop `publishPercentileHistogram` and use only `publishPercentiles`. If you need SLO buckets without a full percentile histogram, configure only `serviceLevelObjectives`.

## 4. How Are Buckets Generated?

For percentile histograms, Micrometer uses a predefined set of bucket boundaries. Current Micrometer documentation describes a generator with 276 potential boundaries. Only buckets falling between `minimumExpectedValue` and `maximumExpectedValue` are included in the published histogram.

These two bounds have two effects:

- They limit the number of buckets sent to the backend.
- They bound the value range the internal histogram structure must support, affecting memory and precision.

Avoid setting an overly wide range if business operations only record values within a narrow span. Conversely, setting `maximumExpectedValue` too low relative to actual data can leave tail behavior poorly represented.

`Timer` and `DistributionSummary` have different value domains:

- `Timer` records durations and uses `Duration` for expected value configuration.
- `DistributionSummary` records non-time numbers such as payload size, item count, or scaled ratios; expected values use the same unit as recorded values.

In particular, `DistributionSummary` does not have default min/max expected values like `Timer`. If you enable `publishPercentileHistogram` on a `DistributionSummary` without setting bounds, Micrometer may publish all 276 predefined buckets. Always bound the expected range for a summary when intentionally enabling percentile histograms.

## 5. SLO Buckets vs. Percentile Histograms

SLO buckets are boundaries chosen by the development team based on operational goals. For example, an API may need to complete within 100 ms, 300 ms, or 1 second. Percentile histograms use a broader set of buckets so the backend can approximate distributions and percentiles.

| Configuration | Result |
| --- | --- |
| Only `serviceLevelObjectives` | Histogram only includes the declared SLO boundaries. |
| Only `publishPercentileHistogram` | Micrometer selects buckets within the expected value range. |
| Both | Percentile buckets are published together with additional SLO boundaries. |

If the primary question is the percentage of requests meeting a 300 ms threshold, an SLO bucket at 300 ms may be sufficient. If you need p50, p95, p99, or want to slice percentiles across many dimensions, a broader histogram is usually more suitable.

Do not add dozens of SLO boundaries merely to make a histogram finer-grained. Every extra boundary can increase series counts and ingestion cost. Choose boundaries aligned with service objectives and the questions you need answered.

## 6. How Histograms Increase Time Series Count

With Prometheus, each combination of meter name and tags creates a Meter ID. Histograms add series per bucket boundary. Besides buckets, `Timer` also publishes `count`, `sum`, and `max` depending on registry settings.

Rough estimate:

\[
\text{Series} \approx
\text{Meter ID} \times
(\text{bucket count} + \text{count/sum/max})
\]

This is a budgeting estimate. Actual exposition may also include a `+Inf` bucket or differ across registries/clients, so check the actual scrape endpoint.

Suppose a `Timer` has:

- 10 normalized routes.
- 3 methods.
- 5 outcomes.
- 66 published buckets.

Number of Meter IDs:

\[
10 \times 3 \times 5 = 150
\]

Estimated series counting 66 buckets and 3 `count/sum/max` series:

\[
150 \times (66 + 3) = 10,350
\]

This does not yet count the `+Inf` bucket if the exporter represents it as a separate series. A single `Timer` in code can produce thousands of series when combining histograms with many tag values.

If you also add client-side p50, p95, and p99, the application emits three extra series per Meter ID. Series count scales with requested percentiles and tag combinations.

## 7. Cardinality Amplifies Histogram Cost

Histograms do not just cost per bucket. They multiply cost by the number of Meter IDs. Every new tag value can create another Meter ID and therefore an entire additional set of buckets.

Example:

| Tag Design | Tag Combinations | Impact |
| --- | ---: | --- |
| `method` + route template + `outcome` | Usually bounded | Easy to budget Meter ID count. |
| Add `customerId` | Can grow with customer count | Multiplies all buckets per customer. |
| Add `requestId` or `orderId` | Virtually unbounded | Cardinality and cost can explode. |
| Use full URL instead of route template | May contain dynamic IDs/paths | Creates many unnecessary series. |

Do not place user IDs, order IDs, request IDs, emails, or exception strings into `Timer`/`DistributionSummary` tags. When you need to link a metric to a specific request, consider traces/spans or exemplars rather than adding a new metric dimension.

Normalize routes into templates like `/orders/{id}`, outcomes into a finite set such as `success`/`error`, and methods into `GET`/`POST`/`PUT`/`DELETE`. Tags should reflect operationally meaningful dimensions.

## 8. Memory Cost of Internal Histograms

Micrometer maintains in-application data structures to update histograms during `record`. Cost depends on:

- Number of Meter IDs.
- Bucket count.
- Ring buffer length.
- Histogram type.
- Whether client-side percentiles are enabled.
- Percentile precision.
- Pause detection settings for `Timer`.
- Registry and specific implementation.

For fixed-boundary histograms, Micrometer documentation describes approximate storage with the formula:

\[
\text{Fixed boundary storage} \approx 8 \times B \times R\ \text{bytes}
\]

Where \(B\) is the number of buckets and \(R\) is the ring buffer length. This covers the bucket structure itself, not the full meter footprint.

Client-side percentiles use `HdrHistogram` to approximate quantiles. Higher precision consumes more memory. Micrometer defaults to a percentile precision of 1; typical values range from 0 to 3.

Windowed statistics like `max` and client-side percentiles expire according to `expiry` multiplied by `bufferLength`. `expiry` defaults to the registry's step interval unless configured otherwise; `bufferLength` defaults to 3. Histogram buckets remain cumulative for backends like Prometheus that expect buckets not to reset across windows.

### Reference Footprint Examples

The figures below are estimates from Micrometer documentation for a single meter with no tags and ring buffer length 3; actual implementations and registries may vary:

| DistributionSummary Configuration | Approximate Memory |
| --- | ---: |
| No histogram, no client-side percentile | 0.1 KB |
| Histogram bounded to ~66 buckets | 6 KB |
| Histogram plus one client-side p95 | 12.6 KB |

For `Timer`, pause detection—if enabled—adds an interval estimator of roughly 1.7 KB in the documentation example. A `Timer` configuration with pause detection, histogram, and client-side percentile can reach around 14.3 KB in that corresponding estimate table.

This is not a universal capacity guarantee for every application. Tags, ring buffer, precision, registry implementation, and Meter ID count all alter total memory. With 1,000 Meter IDs, the per-meter cost must be multiplied by the ID count before adding shared overhead.

For Prometheus, Micrometer uses a ring buffer length of 1 for cumulative histograms because Prometheus expects cumulative buckets not to reset over window lifecycles. Therefore, do not blindly take \(R=3\) from the example table and apply it mechanically to every Prometheus setup.

## 9. Client-Side Percentiles and HdrHistogram

When calling `publishPercentiles(0.50, 0.95, 0.99)`, Micrometer computes approximate percentiles inside the application for each Meter ID. `HdrHistogram` stores distribution data at configurable precision.

Contributing factors:

- Percentile precision: number of significant value digits retained; higher precision consumes more memory.
- Value range: the supported min/max span affects histogram structures.
- Ring buffer: number of windows retained as time-windowed statistics decay.
- Number of Meter IDs: each name and tag combination maintains its own distribution structure.

Client-side percentiles require `HdrHistogram` on the runtime classpath. If you only use percentile histograms for backend calculation and do not use client-side percentiles, `HdrHistogram` may not be needed solely for this feature.

Percentiles are gauge-like values over a statistical window, not counters. Do not apply `rate()` to p95/p99 series the way you do with counters. Read percentile values over time or keep each Meter ID separate.

## 10. Selective Configuration for Timers

Do not configure histograms on every `Timer` simply because the instrumentation library supports it. Select critical operations such as APIs with SLOs, key database queries, or message processing with clear latency requirements.

Example:

~~~java
Timer httpTimer = Timer.builder("http.server.requests.custom")
        .tag("route", "/orders/{id}")
        .tag("method", "GET")
        .publishPercentileHistogram()
        .minimumExpectedValue(Duration.ofMillis(1))
        .maximumExpectedValue(Duration.ofSeconds(3))
        .serviceLevelObjectives(
                Duration.ofMillis(100),
                Duration.ofMillis(300),
                Duration.ofSeconds(1))
        .register(registry);
~~~

A range of 1 ms to 3 seconds is an example for an API with short response targets. Replace it with the actual distribution and SLO bounds of your service. If the system runs multi-minute jobs, choose a different range and verify whether `Timer` is the right meter for that operation.

## 11. Configuring Bounded DistributionSummary

`DistributionSummary` is used for non-time values, such as payload size in bytes:

~~~java
import io.micrometer.core.instrument.DistributionSummary;

DistributionSummary payloadSize = DistributionSummary
        .builder("http.request.payload.size")
        .baseUnit("bytes")
        .publishPercentileHistogram()
        .minimumExpectedValue(1.0)
        .maximumExpectedValue(1_000_000.0)
        .serviceLevelObjectives(
                10_000.0,
                100_000.0,
                500_000.0)
        .register(registry);

payloadSize.record(requestBody.length);
~~~

This example bounds the payload range from 1 byte to 1 MB. If your real application allows larger payloads, adjust `maximumExpectedValue`. Do not guess min/max arbitrarily; derive bounds from API contracts, validation rules, and production load data.

For ratios between 0 and 1, you can scale values to 0–100 before selecting expected values and SLO boundaries. Example:

~~~java
DistributionSummary.builder("cache.hit.ratio")
        .scale(100)
        .publishPercentileHistogram()
        .minimumExpectedValue(0.0)
        .maximumExpectedValue(100.0)
        .serviceLevelObjectives(70.0, 80.0, 90.0)
        .register(registry);
~~~

`scale` only alters values recorded into `DistributionSummary`. Name the meter, set `baseUnit`, and configure dashboards according to the scaled units to avoid confusion.

## 12. Enabling Statistics via MeterFilter for a Group of Meters

When instrumentation lives in a shared library, the library may register basic `Timer`s. The host application selects which meters need histograms using a `MeterFilter`:

~~~java
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.distribution.DistributionStatisticConfig;

registry.config().meterFilter(new MeterFilter() {
    @Override
    public DistributionStatisticConfig configure(
            Meter.Id id,
            DistributionStatisticConfig config) {

        if (id.getType() == Meter.Type.TIMER
                && id.getName().startsWith("checkout.critical.")) {
            return DistributionStatisticConfig.builder()
                    .percentilesHistogram(true)
                    .minimumExpectedValue(1_000_000.0)
                    .maximumExpectedValue(5_000_000_000.0)
                    .serviceLevelObjectives(
                            100_000_000.0,
                            300_000_000.0,
                            1_000_000_000.0)
                    .build()
                    .merge(config);
        }

        return config;
    }
});
~~~

For `Timer`, numeric values in `DistributionStatisticConfig` are expressed in nanoseconds. The example above corresponds to a 1 ms min, 5-second max, and SLOs of 100 ms, 300 ms, and 1 second. With `Timer.Builder` directly, prefer the `Duration` API to avoid unit mistakes. For `DistributionSummary`, configuration values use the same unit as recorded samples.

The `MeterFilter` applies only to names prefixed with `checkout.critical.`. Other meters retain their existing configuration. This lets application teams enable detailed distributions for critical operations without forcing every library consumer to pay the same cost.

Spring Boot also supports property-based distribution configuration by meter name/prefix. Stick to one clear configuration mechanism and avoid simultaneously configuring the builder, `MeterFilter`, and application properties without knowing which takes precedence.

## 13. PromQL for Computing Percentiles from Histograms

With Prometheus, percentile histograms are exported as bucket series. To compute p95 of request duration aggregated across instances, use:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
~~~

The `sum` aggregates buckets by `le` and `route` before `histogram_quantile` computes the percentile. If you retain `method` or `outcome`, include those dimensions in both `sum by` and dashboards according to the question being answered.

If computing per-instance percentiles, keep `instance` in the grouping:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, instance, route) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
~~~

Never average per-instance p95 values to produce a service-wide p95. Always sum buckets first, then compute the percentile.

Exact metric names depend on instrumentation and Prometheus naming conventions. Inspect the scrape endpoint before copying queries.

## 14. Counting SLO Compliance Ratio Using Buckets

If a histogram has a 300 ms SLO boundary, the `le="0.3"` bucket can count requests completing in at most 300 ms:

~~~promql
sum by (route) (
  rate(http_server_requests_seconds_bucket{le="0.3"}[5m])
)
/
sum by (route) (
  rate(http_server_requests_seconds_count[5m])
)
~~~

The result is the fraction of requests meeting the 300 ms threshold per route over a 5-minute window. Multiply by 100 if a percentage is desired.

Histogram buckets are cumulative: the bucket at 300 ms contains all observations less than or equal to 300 ms, including lower buckets. Do not sum across all buckets to get the request count, as that double-counts observations.

## 15. Client-Side Percentiles in Prometheus

When using `publishPercentiles(0.50, 0.95)`, Micrometer exports percentiles computed on the application side. Exposition typically attaches a `quantile` label for each value, though metric names and formatting depend on the registry.

You can query p95 for an individual Meter ID:

~~~promql
checkout_request_seconds{quantile="0.95"}
~~~

Do not `sum` or `avg` `quantile` series across instances to derive service-wide p95. If cluster-wide percentiles are required, switch to percentile histograms and use `histogram_quantile`.

Client-side percentiles suit inspecting local distributions or backends that cannot calculate percentiles from histograms. Clearly label dashboards to indicate that these represent percentiles per individual Meter ID.

## 16. Choosing Histograms vs. Client-Side Percentiles

| Requirement | Typically Appropriate Choice |
| --- | --- |
| Aggregate p95/p99 across multiple pods or regions. | Percentile histogram. |
| Compute percentiles in Prometheus/Atlas. | Percentile histogram. |
| Backend does not support histogram quantiles. | Client-side percentile. |
| Only need compliance ratio for specific SLO thresholds. | SLO buckets may suffice. |
| Only need count, sum, max, and average. | Do not enable percentiles/histograms. |
| Need local percentiles for each Meter ID. | Client-side percentile. |
| Need multiple tag dimensions for slicing. | Histogram with controlled tag cardinality. |

With Prometheus/Atlas, do not enable client-side percentiles alongside histograms unless a specific question requires local percentiles. Prometheus Java Client 1.x does not support publishing both forms simultaneously under the same metric name.

## 17. Measure Actual Cost Rather Than Relying Only on Estimate Tables

Documentation footprints help with initial budgeting, yet you must measure in your application environment because actual costs depend on the JDK, Meter ID count, tags, registry, and recording load.

A controlled experiment should compare these setups:

1. Basic `Timer` with no histogram and no client-side percentiles.
2. Histogram with a narrow min/max range.
3. Histogram with a wide min/max range.
4. Client-side p95 and p99.
5. Histogram combined with many tag combinations.

Measure these metrics:

- Heap after warm-up and after creating all Meter IDs.
- Allocation rate and GC pressure.
- CPU when recording at identical throughput.
- Exposition size or sample count per scrape.
- Scrape duration and processing time in Prometheus.
- Ingestion rate and active series count at the backend.
- Number of meters rejected due to cardinality limits or filter rules.

Do not benchmark with a single Meter ID and extrapolate to production with hundreds of routes, methods, outcomes, and instances. Cardinality is the primary cost multiplier.

## 18. Scrape and Backend Storage Costs

Histograms increase the sample count in every scrape. With Prometheus pull, the endpoint must generate and serialize more bucket series. Prometheus must then receive, index, compress, and store each time series at every scrape interval.

If the series count increases 10x, costs do not rise only in the application. The backend also has to handle:

- Samples ingested per scrape.
- Active time series and label indexes.
- Block size and compaction.
- Query cost when summing many buckets.
- Response payload sizes and dashboard rendering times.

A single histogram with 66 buckets across 150 Meter IDs already totals over 10,000 series by rough estimate before accounting for special buckets. Across 20 instances at a 15-second scrape interval, accumulated samples grow rapidly with both instance count and series count.

When scaling horizontally, each instance typically emits the same set of series for that meter. Consequently, total backend cost scales with instance count even when meter configuration remains unchanged.

## 19. Common Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Enabling histograms on every `Timer` | Bucket and series counts inflate across the app. | Select meters needing percentile/SLO analysis. |
| Enabling both histograms and client-side percentiles by default | Increases memory and series, often producing redundant data. | Pick one based on backend capabilities. |
| Leaving `DistributionSummary` min/max unbounded | May emit the entire default bucket set. | Always set expected ranges when enabling percentile histograms. |
| Setting `maximumExpectedValue` too low | Tail distribution is no longer accurately represented. | Base ranges on contracts and real traffic data. |
| Using dynamic IDs as tags | Every ID creates a Meter ID and full bucket set. | Normalize tags to finite value sets. |
| Averaging p95 across pods | Result is not the cluster-wide percentile. | Aggregate histogram buckets, then calculate percentiles. |
| Summing buckets together | Observations get counted across multiple cumulative buckets. | Query the specific `le` bucket or use `histogram_quantile`. |
| Applying `rate()` to client-side percentiles | Treats gauge-like percentiles like counters. | Read percentile values directly per Meter ID. |
| Setting percentile precision too high | Increases `HdrHistogram` memory footprint. | Increase precision only when measurements prove it necessary. |
| Adding overly dense SLO boundaries | Creates unnecessary buckets and samples. | Choose boundaries matching actual SLOs. |
| Ignoring backend capabilities | Enables histograms that the backend cannot export or query. | Verify the registry supports aggregable percentiles. |

## 20. Checklist Before Enabling Histograms or Percentiles

- [ ] Identified the operational question to answer: percentiles, SLOs, or only count/sum.
- [ ] Confirmed the backend supports computing percentiles from histograms.
- [ ] Selected either histograms or client-side percentiles based on requirements.
- [ ] Avoided enabling both without a specific reason.
- [ ] Configured appropriate `minimumExpectedValue` and `maximumExpectedValue`.
- [ ] Set explicit expected ranges on `DistributionSummary` before enabling histograms.
- [ ] Chosen SLO boundaries aligned with service targets.
- [ ] Used finite tag value sets and normalized routes.
- [ ] Estimated Meter ID count and bucket count.
- [ ] Accounted for instance count and scrape interval impact.
- [ ] Evaluated memory, CPU, allocations, and GC.
- [ ] Checked exposition size and active series in the backend.
- [ ] Used histogram buckets to aggregate p95/p99 across instances.
- [ ] Avoided using `rate()` on client-side percentiles.
- [ ] Tested dashboards and alerts with realistic load data.

Histograms and client-side percentiles offer deeper insight into distributions, but costs scale with bucket count, Meter ID count, precision, and instance count. Start from the operational question, choose the right percentile approach, bound value ranges and tags, and measure actual footprint. With Prometheus/Atlas, histograms are generally preferred when aggregating percentiles; client-side percentiles should only be enabled for local values or when the backend cannot compute percentiles from buckets.

## References

- [Micrometer - Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html)
- [Micrometer - Timers and Memory Footprint](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Micrometer - Distribution Summaries and Memory Footprint](https://docs.micrometer.io/micrometer/reference/concepts/distribution-summaries.html)
- [Micrometer - Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html)
- [Micrometer - Prometheus Implementation](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html)
- [Micrometer Concepts and Runtime Dependencies](https://docs.micrometer.io/micrometer/reference/concepts.html)
