# Histogram Support Scope Across Registries and Underlying Libraries

Micrometer provides a unified API for recording `Timer` and `DistributionSummary`, yet the ability to export histograms depends on the registry implementation, transport protocol, client library or agent, and receiving backend. Having a builder accept `publishPercentileHistogram()` does not automatically guarantee that the entire pipeline will preserve buckets, enable cross-instance aggregation, or support percentile queries.

To accurately evaluate support scope, distinguish three mechanisms: in-process computed percentiles, exported bucket histograms, and distribution statistics computed by a backend or agent. These three mechanisms differ in input data, cost, and aggregation capability. A registry may support one mechanism while not supporting the others.

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module. The module teaches how to instrument Java applications with Micrometer using counters, gauges, timers, distribution summaries, and controlled labels; integrate with Spring Boot; export metrics to monitoring systems; control cardinality; test instrumentation; and interpret operational measurements.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish Micrometer core, registry adapters, export protocols, clients/agents, and backends.
- Explain differences between client-side percentiles, bucket histograms, and backend distributions.
- Assess histogram capabilities of popular registries without assuming all registries offer identical support.
- Understand the roles of `publishPercentiles`, `publishPercentileHistogram`, and `serviceLevelObjectives`.
- Verify histograms in the actual output of registries and backends.
- Choose configurations aligned with query goals, cardinality, and operational costs.

## 1. Histograms are an end-to-end capability

An application can record values into a `DistributionSummary` or `Timer` without knowing the specific backend. Micrometer core manages the meter API and statistics configuration. The registry implementation translates meters into formats supported by the receiving system. The protocol, client, or agent determines how data is transmitted; the backend determines how it is stored, aggregated, and queried.

The flow can be pictured as follows:

```mermaid
flowchart LR
    A["Java Application<br/>Timer / DistributionSummary"] --> B["Micrometer core<br/>DistributionStatisticConfig"]
    B --> C["Registry adapter<br/>Prometheus / OTLP / StatsD..."]
    C --> D["Protocol, client, or agent"]
    D --> E["Metrics backend"]
    E --> F["Query, dashboard, alert"]
```

A histogram is only useful for querying when every layer along the path preserves the required distribution information. For example, an application may configure buckets in Micrometer, yet if the registry exports only a single summary value, the backend lacks buckets to compute global percentiles.

When evaluating a registry, ask these questions in order:

1. Does Micrometer core accept histogram or percentile configuration for that meter?
2. Does the registry adapter translate that configuration into distribution data?
3. Can the underlying protocol or library represent histograms or distributions?
4. Does the agent or collector preserve buckets and temporality?
5. Does the backend store and expose the required query operations?
6. Do instances use the same bucket boundaries and unit conventions?

Do not merely check that application code invoked the builder without errors and conclude histograms are working in production.

## 2. Three commonly confused mechanisms

### Client-side percentiles

`publishPercentiles(0.50, 0.95, 0.99)` asks Micrometer to compute the selected percentiles in-process. Results are exported as individual percentile values for the meter, subject to registry capabilities.

Advantages:

- Percentiles can be read without requiring the backend to recompute them from buckets.
- Useful with registries or backends that do not support histogram buckets.
- Lets you configure which percentiles to track.

Limitations:

- Percentiles are computed independently on each instance.
- You cannot sum or average p95 across multiple instances to derive a system-wide p95.
- Only preconfigured percentiles exist; arbitrary other percentiles cannot be computed later from discrete percentile values.
- Computing and exporting percentiles incurs memory, CPU, and metric series costs.

### Bucket-based percentile histograms

`publishPercentileHistogram()` asks Micrometer to publish a histogram as buckets suitable for supported registries. The backend can aggregate buckets from multiple instances sharing identical boundaries and then compute percentiles over the merged dataset.

Advantages:

- The backend can compute percentiles over time ranges and instance groups.
- Different percentiles can be queried from the same bucket set if supported by the backend.
- Well-suited for systems needing service-wide percentiles.

Limitations:

- Creates additional metric series per bucket and tag combination.
- Requires registry, protocol, and backend support for bucket histograms.
- Bucket boundaries and units must be consistent for aggregation to be meaningful.
- Not all backends use the same query syntax or histogram model.

### Service level objective buckets

`serviceLevelObjectives(...)` declares specific bucket boundaries aligned with business thresholds. For example, for payloads, you may care what percentage of payloads do not exceed 4 KiB or 64 KiB. For `Timer`, you may care how many requests finish within 100 ms, 250 ms, or 500 ms.

SLO buckets are useful when operational questions revolve around explicit thresholds. They do not create an end-to-end histogram system if the registry or backend does not support exporting and querying buckets.

| Mechanism | Where computed | Aggregable across instances? | When to use |
| --- | --- | --- | --- |
| Client-side percentiles | Inside the application process | Not by summing/averaging percentiles | Need per-instance percentiles or registry only exports quantile values |
| Percentile histogram | Buckets recorded, percentiles computed on backend | Yes, if backend supports it and buckets are compatible | Need service-wide percentiles |
| SLO buckets | Buckets at chosen thresholds | Yes, if backend retains buckets | Need to monitor compliance rates against specific thresholds |

## 3. Support scope by registry

There is no single support matrix true for every version. Exact capabilities depend on Micrometer version, registry artifact, transitive client libraries, configuration, and backend. The following table outlines how to evaluate common registry families; use it as an inspection guide, then confirm against the dependencies and documentation of your deployed version.

| Registry or protocol family | Supports aggregable percentile histograms in Micrometer | Usage and limitations |
| --- | --- | --- |
| Prometheus | Yes | Exports classic bucket histograms; backend uses `histogram_quantile`. Native histograms are a separate mechanism depending on Prometheus server, Java client, and registry version |
| Atlas | Yes | Can aggregate buckets and compute percentiles using Atlas's `:percentile` operator |
| Wavefront | Yes | Can aggregate buckets and compute percentiles using the `hs()` function |
| OTLP | Not listed among registries supporting aggregable percentile histograms in current Micrometer reference | The OTLP data model has Histogram, but protocol capability does not automatically mean the Micrometer registry translates `publishPercentileHistogram()` into OTLP histograms. Inspect the exact adapter version |
| Datadog, Dynatrace, Elastic, Influx, New Relic, SignalFx, Stackdriver, and other registries | Do not assume yes | Micrometer does not send percentile histograms generated by `publishPercentileHistogram()` to systems without aggregable percentile approximation support. Client-side percentiles or SLO buckets may be alternatives if supported by the registry |
| StatsD | Not listed under aggregable percentile histograms | Outcome depends on flavor and agent. DogStatsD's `distribution` metric is not automatically equivalent to Micrometer-generated histogram buckets |
| Graphite | No | Graphite accepts scalar series; percentiles must be computed on the client or via another pipeline that preserves distribution data |
| SimpleMeterRegistry | No backend histogram export | Used for testing statistics in memory; does not prove histogram export or querying |

The list of aggregable percentile histogram support above follows current Micrometer reference documentation. When a project uses a different version, consult that version's documentation and inspect real output. A backend may have its own distribution metric type while the Micrometer registry still does not map percentile histogram configuration to that type.

### Prometheus

Prometheus has a histogram metric type with cumulative buckets, count, and sum. With a compatible registry, Micrometer can export histogram buckets for Prometheus to scrape. The backend can then use those buckets to calculate quantiles over time ranges and instance groups.

Example builder configuration:

```java
Timer requestTimer = Timer.builder("http.server.requests")
        .description("HTTP request processing duration")
        .publishPercentileHistogram()
        .serviceLevelObjectives(
                Duration.ofMillis(100),
                Duration.ofMillis(250),
                Duration.ofMillis(500)
        )
        .register(registry);
```

With Prometheus classic histograms, output typically includes bucket series with an `le` label, plus `count` and `sum`. The final metric name may be transformed according to `NamingConvention` and registry units. For `Timer`, the backend typically receives normalized time units; never assume the final name always matches the builder name.

An illustrative PromQL query to compute p95 from buckets:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

In practice, the metric name must match the application's scrape output. When aggregating, retain the `le` label so buckets sum along matching boundaries; group only by necessary business dimensions.

Prometheus native histograms are a distinct mechanism from classic bucket histograms. Native histogram usage depends on the Prometheus server, Prometheus Java client, and Micrometer registry version. Do not assume enabling `publishPercentileHistogram()` automatically enables native histograms. Check documentation and settings for your exact client/server versions.

For Prometheus Java Client 1.x, Micrometer documentation notes that client-side percentiles and histograms cannot be exported simultaneously under the same metric name. If upgrading from an older client, review meter configuration and scrape endpoint output.

### Atlas

Atlas is one of the systems supported by Micrometer for aggregable percentile histograms. The registry can send buckets for Atlas to aggregate across dimensions and compute percentiles via the `:percentile` operator. This enables computing percentiles after combining data across multiple instances, provided they share the same metric, unit, and bucket boundaries.

When verifying, inspect buckets sent to Atlas and test a percentile query using Atlas syntax. Do not average percentiles precomputed individually on each instance.

### Wavefront

Wavefront also supports aggregable percentile histograms. Micrometer exports buckets for Wavefront to process; histogram percentile queries use the `hs()` function. Confirm that your registry uses the proper histogram mechanism and that bucket data reaching Wavefront is not flattened into isolated scalar values.

When testing, generate known data, verify buckets, and execute an `hs()` query on that metric. Exact syntax and series grouping must follow the deployed Wavefront version.

### OTLP

OTLP has its own `Histogram` data model, where a data point can carry count, sum, bucket counts, and explicit bounds. However, do not infer from the protocol model that the Micrometer OTLP registry supports `publishPercentileHistogram()` aggregable percentile histograms. Current Micrometer reference documentation lists only Prometheus, Atlas, and Wavefront for aggregable percentile histograms. For OTLP, check the registry version and actual exported `Histogram` data; if the adapter does not translate histogram settings, the collector cannot reconstruct buckets that were never sent.

When a registry does export an OTLP Histogram, the output is not necessarily represented as `_bucket`-suffixed series like Prometheus. A collector may receive the histogram, forward it, or transform it before sending to a backend. Check:

- Whether the registry exports histograms or only aggregated statistics.
- Whether temporality is cumulative or delta per configuration and pipeline.
- Whether the collector preserves explicit bounds, count, and sum.
- Whether the OTLP-receiving backend supports histograms and percentile computation.
- Whether resource attributes and metric attributes are normalized across instances.

If the collector transforms histograms into another format, verify that bucket data remains sufficient for aggregation. Do not judge support solely by an OTLP endpoint returning a success code.

### StatsD and its flavors

StatsD is a family of protocols, not a single uniform format for every distribution type. Flavors can support different metric types. For instance, some variants support `distribution` or `histogram`, whereas basic StatsD representations typically focus on counter, gauge, timing, and set.

With the Micrometer StatsD registry, identify the configured flavor and the syntax understood by the receiving agent. Check separately:

- Whether `Timer` is sent as timing, distribution, or another data type.
- Whether `DistributionSummary` is translated to distribution, histogram, or scalar values.
- Whether percentiles are computed in the application, agent, or backend.
- Whether the agent aggregates data across hosts and preserves buckets.
- How sampling, aggregation, and flush interval settings affect results.

Do not use a single generic percentile histogram configuration and assume all StatsD flavors emit identical data. Capture a sample metric packet at the agent or consult documentation for the corresponding flavor.

### Graphite

Graphite generally receives data points as named series with timestamps. This is a scalar time-series model, not a general histogram protocol carrying bucket bounds and bucket counts.

The registry may export statistical values of `Timer` or `DistributionSummary` as separate series depending on implementation. With only count, sum, mean, or max, the backend cannot accurately reconstruct the original distribution or compute an arbitrary percentile.

If requirements demand p95/p99 or service-wide percentiles, decide whether percentiles are precomputed in the application or switch to a registry/protocol/backend with histogram buckets. Do not treat multiple scalar series as equivalent to a histogram.

### SimpleMeterRegistry

`SimpleMeterRegistry` is suited for verifying meter registration and certain in-memory statistics. It does not send data to a monitoring system, so it cannot prove an exporter, collector, or backend supports histograms.

Use `SimpleMeterRegistry` for unit testing count, total amount, max, and mean. Use a real registry to test export format; use a backend or integration environment to verify percentile aggregation.

## 4. Underlying libraries can change outcomes

A registry adapter may depend on different client libraries or SDKs depending on version. Even under the same registry name, major versions of a client can differ in histogram model, configuration API, naming conventions, and native histogram support.

For example, with Prometheus, distinguish:

- Micrometer core: meter API and statistics configuration.
- Micrometer Prometheus registry: adapter connecting Micrometer to the Prometheus client.
- Prometheus Java client: library performing metric representation and export.
- Prometheus server: scrapes, stores, and queries data.

Similarly with OTLP:

- Micrometer OTLP registry: converts meters into OTLP data.
- OTLP exporter or HTTP client: sends data over transport.
- OpenTelemetry Collector: receives, processes, and forwards.
- Backend: stores and queries histograms.

Support in one layer does not guarantee the next layer preserves the data. When upgrading a registry or client, re-verify export format and active queries.

## 5. Configuring histograms in Micrometer

On `Timer` or `DistributionSummary`, statistics can be declared directly on the builder. Example for payload size:

```java
DistributionSummary payloadSize = DistributionSummary
        .builder("http.request.payload")
        .description("HTTP payload size")
        .baseUnit("bytes")
        .minimumExpectedValue(1)
        .maximumExpectedValue(1_000_000)
        .publishPercentileHistogram()
        .serviceLevelObjectives(1024, 4096, 16384, 65536)
        .register(registry);
```

This snippet illustrates two different requests:

- `publishPercentileHistogram`: requests histogram buckets according to registry capabilities.
- `serviceLevelObjectives`: declares specific bucket boundaries aligned with business thresholds.

If a registry does not support aggregable percentile histograms and only per-instance percentiles are needed, client-side percentiles can be configured:

~~~java
DistributionSummary payloadSize = DistributionSummary
        .builder("http.request.payload")
        .description("HTTP payload size")
        .baseUnit("bytes")
        .publishPercentiles(0.50, 0.90, 0.99)
        .register(registry);
~~~

Do not combine both approaches mechanically. For Prometheus Java Client 1.x, Micrometer documentation notes that client-side percentiles and histograms cannot be exported simultaneously under the same metric name.

For `DistributionSummary`, set `minimumExpectedValue` and `maximumExpectedValue` when enabling percentile histograms to bound the bucket range and memory required. According to current Micrometer reference documentation, `DistributionSummary` has no bounded min/max range by default; without clamping the value range, the histogram can use the entire predefined bucket set. For `Timer`, Micrometer uses a different default range; check the exact meter type and version in use.

You do not need to enable all three. If global percentiles are needed and the registry/backend supports histograms, bucket histograms are usually appropriate. If only checking ratios below concrete thresholds, SLO buckets may suffice; on registries not supporting aggregable percentile histograms, Micrometer may export a histogram containing only the SLO boundaries if the registry implements that mechanism. If the backend does not support buckets, client-side percentiles may fit per-instance needs while accepting aggregation limits.

### Global vs. per-meter configuration

Micrometer lets you configure statistics at the meter level via builders or apply global policies using `MeterFilter` and registry customization mechanisms. In Spring Boot, distribution properties can be configured by meter name; exact property names, binding rules, and capabilities depend on the Spring Boot/Micrometer version.

Avoid enabling histograms globally for all meters when only some metrics require percentiles. Each added bucket multiplies by tag combinations and instance count, driving up cardinality. Prefer enabling them on `Timer` or `DistributionSummary` meters serving concrete SLOs, dashboards, or performance investigations.

## 6. How to verify histograms are actually exported

A verification process should walk through every layer, from application to backend.

### Step 1: Confirm actual dependencies

Record versions of:

- `micrometer-core`.
- Registry artifact, e.g., Prometheus or OTLP.
- Prometheus Java client, OpenTelemetry SDK, or corresponding StatsD library if present.
- Agent/collector.
- Metrics backend.

Use your build tool's dependency insight or dependency tree to inspect actually resolved versions, including transitive dependencies. Do not look only at versions declared directly in the build file.

### Step 2: Confirm meter and configuration

Check that the meter has the right name, tags, type, and histogram configuration. Ensure the builder registers into the registry that exports data. A meter created on a separate `SimpleMeterRegistry` will not automatically appear in Spring Boot's Prometheus registry.

### Step 3: Inspect registry output

- For Prometheus: read the scrape endpoint and check for buckets, count, sum, and the `le` label.
- For OTLP: inspect whether the receiver or collector receives Histogram data points, explicit bounds, bucket counts, count, and sum.
- For StatsD: inspect protocol lines and metric types received by the agent; verify the flavor supports distribution/histogram.
- For Graphite: inspect actual exported scalar series and determine whether sufficient information exists to answer desired queries.

### Step 4: Verify backend queries

Generate data with a known distribution, such as values 100, 200, 300, and 400. Verify the backend receives all buckets and can compute expected results. With multiple instances, record data on at least two instances and test service-wide aggregation.

### Step 5: Measure cost

Monitor additional series created when enabling histograms. Test with tag-value counts and instance counts close to production. Confirm ingestion cost, storage usage, and query latency stay within budget.

## 7. Testing with known distribution data

Unit tests with `SimpleMeterRegistry` verify basic statistics:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class DistributionHistogramTest {

    @Test
    void recordsKnownDistributionSamples() {
        var registry = new SimpleMeterRegistry();

        DistributionSummary summary = DistributionSummary
                .builder("payload.size")
                .baseUnit("bytes")
                .register(registry);

        summary.record(100);
        summary.record(200);
        summary.record(300);
        summary.record(400);

        assertThat(summary.count()).isEqualTo(4L);
        assertThat(summary.totalAmount()).isEqualTo(1000.0);
        assertThat(summary.mean()).isEqualTo(250.0);
        assertThat(summary.max()).isEqualTo(400.0);
    }
}
```

This test does not prove the backend receives histogram buckets. It only verifies data was recorded and basic statistics were updated.

To test histograms end-to-end, write integration tests using the real production registry. For Prometheus, call the registry's `scrape` method or the Actuator endpoint and check buckets and count. For OTLP, use a test receiver to capture exported metrics and inspect `Histogram` data points. For StatsD, use a test sink or agent to capture protocol lines. For Graphite, inspect written series and assess whether the data satisfies required queries.

Integration tests should confirm:

- Metric name after `NamingConvention`.
- Units and value scaling.
- Expected bucket boundaries or SLO boundaries.
- Count and sum match recorded data.
- Tag values do not introduce unexpected cardinality.
- The backend can compute percentiles the way operations will query them.

## 8. Histograms and percentiles with multiple instances

Suppose two instances record different observations:

| Instance | Data |
| --- | --- |
| A | 100, 200, 300 |
| B | 200, 400, 800 |

If each instance computes its own p95, those two percentile values cannot be averaged to form a shared p95. Percentiles are nonlinear statistics; they require merged distribution data or an aggregable structure.

Histogram buckets with identical boundaries allow summing counts in each bucket across instances. The backend can compute percentiles from the merged distribution. This is valid only when:

- Bucket boundaries are compatible.
- The same unit is used.
- Series belong to the exact same metric family.
- Queries preserve the required bucket dimension.
- Data is not transformed by a collector in a way that drops buckets.

If instances use different histogram configurations, summing buckets can be wrong or the backend cannot aggregate them. Therefore, manage histogram configuration centrally and deploy uniformly.

## 9. Cardinality and cost of histograms

Histograms create more series than a scalar meter. Series counts grow with:

- Histogram bucket count.
- Tag combination count.
- Meter family count.
- Scraped instance count.
- Additional series such as count, sum, or other statistics produced by the exporter.

A simple estimate for classic histograms is:

`series ≈ (bucket count + auxiliary series) × tag combinations × instances`

Auxiliary series counts and representations depend on the backend. Do not use this formula in place of real exporter numbers.

Before enabling histograms:

1. Identify the operational question to answer.
2. Choose a sufficient set of buckets or SLO boundaries.
3. Restrict tag values with an allow-list.
4. Estimate series count based on instance count.
5. Measure actual series on the backend.
6. Monitor changes after every release.

Do not use tags with unbounded values such as user ID, request ID, raw URL, or payload. Histograms multiply series per tag combination, so high cardinality can have a much larger impact than expected.

## 10. Choosing a registry for your requirements

| Requirement | Selection guidance |
| --- | --- |
| Want service-wide percentiles from buckets | Choose a registry/backend supporting bucketed histograms and aggregated queries |
| Already using Prometheus classic histograms | Use compatible Prometheus registry and verify bucket series |
| Exporting via OTLP | Verify OTLP Histogram end-to-end through collector to backend |
| Using StatsD | Identify flavor, agent, and distribution type before enabling configuration |
| Only need scalar series in Graphite | Export suitable statistics; do not assume full distribution can be reconstructed |
| Only testing instrumentation in unit tests | Use `SimpleMeterRegistry`; add integration tests for exporters |

Do not choose a registry solely because a builder API has a histogram configuration method. Choose based on required query capabilities, deployed infrastructure, cross-instance aggregation ability, and operational budget.

## 11. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming every registry supports histograms identically | Configuration is accepted, but output lacks expected buckets | Check documentation and output for the exact registry version |
| Confusing client-side percentiles with histograms | Cannot aggregate percentiles across instances | Use bucket histograms when supported by the backend |
| Testing only `SimpleMeterRegistry` | Misses export bugs or lack of backend support | Write integration tests for the production registry |
| Assuming OTLP histograms become `_bucket` series | Looks for the wrong format on the backend | Inspect OTLP data points and how the backend translates them |
| Not identifying the StatsD flavor | Agent may interpret metrics differently than intended | Inspect protocol lines and agent behavior |
| Summing per-instance percentiles | Global percentile is wrong | Aggregate histogram buckets, then compute quantiles |
| Enabling histograms on every meter | Cardinality and cost surge | Enable only on meters that need it |
| Using different bucket boundaries across instances | Buckets cannot be aggregated properly | Manage configuration consistently |
| Upgrading clients without re-checking export | Format or semantics changes | Re-run export tests after upgrades |

## 12. Histogram support review checklist

Before deploying, confirm:

1. Have the registry artifact and Micrometer version been identified?
2. What versions are the underlying client library or SDK?
3. In what format does the export protocol represent histograms?
4. Do agents or collectors preserve buckets, count, sum, and temporality?
5. Does the backend support querying percentiles from that data?
6. Are client-side percentiles, percentile histograms, or SLO buckets being used?
7. Are bucket boundaries and units consistent across instances?
8. Is the additional series count within budget?
9. Has registry output been verified with data of a known distribution?
10. Are tests re-run when upgrading Micrometer, registries, clients, or backends?

## References

- [Micrometer: Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html) — list of registries supporting aggregable percentile histograms, client-side percentiles, SLO buckets, and bucket limits.
- [Micrometer: Supported Monitoring Systems](https://docs.micrometer.io/micrometer/reference/implementations.html) — registry implementations and monitoring system characteristics.

## Conclusion

Histogram support scope is a property of the entire pipeline—from Micrometer core through the registry adapter, client library or protocol, agent/collector, to the backend. Prometheus typically uses bucket histograms for server-side quantile computation; OTLP has its own Histogram model; StatsD depends on flavor and agent; Graphite generally works with scalar series; `SimpleMeterRegistry` fits unit testing rather than proving export capability.

Distinguish in-process computed percentiles from aggregable bucket histograms. Enable histograms only when the backend can use that data for required queries, buckets are configured uniformly, and cardinality costs stay within budget. Inspecting actual registry and backend output for exact dependency versions is the final verification step before relying on percentiles in dashboards or alerts.
