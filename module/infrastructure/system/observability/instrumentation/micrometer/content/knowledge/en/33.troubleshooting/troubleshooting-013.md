# Increasing memory or slow publishing due to too many tags, buckets, or sampling work

When an application uses Micrometer, heap memory can grow and scraping or pushing metrics can slow down if the number of meters, tag combinations, or histogram buckets becomes too large. Another cause is each Timer or DistributionSummary retaining extra state to compute percentiles, max, and histograms. Recording a single observation is rarely a major issue; costs rise when each operation creates a new meter identity or when each meter must maintain too many distribution statistics.

Investigate across three layers: the number of meters and tags in the application, the number of buckets and statistical state per meter, and the time required to serialize and transmit data to the backend. All three layers can appear together yet require different remedies.

## Recognizing symptoms before changing configuration

Common symptoms:

- Heap grows with request volume or with the number of tenants, URIs, users, or exception values encountered.
- Meter count in the registry grows continuously and does not drop after requests complete.
- Garbage collection runs more often, allocations rise, and pause times lengthen.
- The `/actuator/prometheus` endpoint responds slowly or the response contains too many lines.
- Prometheus scrape timeouts occur or `scrape_duration_seconds` rises.
- Push registries take a long time to serialize or send batches, causing timeouts and retries.
- A Timer with histograms generates many times more series than a Counter with the same tags.
- Disabling percentile histograms noticeably reduces heap or export duration.

Do not immediately conclude that Micrometer has a memory leak. A registry normally retains registered meters for reuse; if tags change on every request, meter growth is the result of unbounded cardinality. That is data structure growth under the current design, not necessarily orphaned objects losing references unexpectedly.

## Distinguishing meter count from time series count

A meter is identified by its name and tag set. Two meters sharing a name but differing by one tag value are two distinct meter identities in the registry.

Example:

~~~java
registry.counter("orders.created", "region", "north").increment();
registry.counter("orders.created", "region", "south").increment();
~~~

The code above creates two meter identities because the `region` tag differs. If a `customerId` tag has hundreds of thousands of values, the same Counter can generate hundreds of thousands of meters.

The maximum number of tag combinations can be estimated as the product of each tag's value count:

~~~text
Maximum combinations
  = distinct uri values
  × distinct method values
  × distinct status values
  × distinct region values
~~~

Suppose a metric has 1,000 URIs, 5 HTTP methods, 6 status groups, and 3 regions:

~~~text
1,000 × 5 × 6 × 3 = 90,000 combinations
~~~

This is an upper bound when all dimensions combine fully; actual combinations may be lower. Even so, a single unbounded tag such as raw URI or request ID is enough to make meter count grow with request traffic.

Distinguish:

| Concept | Meaning |
|---|---|
| Meter identity | A meter name together with a specific tag set in Micrometer |
| Time series | A series stored by the backend per metric name and labels |
| Histogram bucket series | One series per bucket boundary and tag set |
| Observation | One measured operation; many Observations can record into the same meter |

The goal is for many operations to record into a stable set of meter identities. Do not create new Counters, Timers, or DistributionSummaries per request with tags containing per-request data.

## Why do dynamic tags increase heap?

`MeterRegistry` tracks registered meters so subsequent recordings can look up the matching meter. When code puts unique IDs into tags, the registry must retain a meter for each new value. These meters can also hold histogram state, timer statistics, or other internal structures.

Dangerous example:

~~~java
Timer.builder("http.server.requests")
        .tag("uri", request.getRequestURI())
        .tag("userId", userId)
        .register(registry)
        .record(() -> handler.handle(request));
~~~

If the URI contains resource IDs or `userId` changes per request, every call can register a new meter. Calling `register(registry)` repeatedly with the same name and same tags typically retrieves the existing meter; the problem is tags continuously producing new identities.

Use route templates and finite value groups:

~~~java
Timer.builder("http.server.requests")
        .tag("uri", "/orders/{orderId}")
        .tag("method", "GET")
        .tag("status", "2xx")
        .register(registry)
        .record(() -> handler.handle(request));
~~~

In Spring MVC or WebFlux, prefer URI templates provided by framework instrumentation. Do not grab the raw path and attach it as a tag yourself. For errors, use categories such as `timeout`, `validation`, `dependency`, or `unexpected`; do not use exception messages.

## Tags to examine carefully

| Tag | Risk | How to normalize |
|---|---|---|
| uri or path | Paths with IDs, slugs, or dynamic queries | Use route templates like `/orders/{id}` |
| userId, customerId | Nearly every request can differ | Do not use as a metric tag |
| requestId, traceId, spanId | Virtually unique per request | Put in traces/logs when permitted |
| tenantId | Tenant count can grow continuously | Use tenant tiers or approved dimensions |
| exception | Can spawn many custom classes | Map to a finite error group |
| status | Detailed status codes are bounded, yet multiply combinations | Pick status code or status family as needed |
| region, provider, method | Usually have a finite value set | Use enums or allowlists |

A tag with few values can still produce high cardinality when combined across many dimensions. Evaluate total combinations for a metric, not just each tag in isolation.

## How do histograms and percentiles multiply cost?

Timer and DistributionSummary can export distribution statistics. When histograms are enabled, a meter no longer produces just count and sum; it also produces bucket series. With Prometheus classic histograms, each tag combination can create roughly:

~~~text
Series count ≈ bucket count + _count + _sum
~~~

The `+Inf` bucket is also a bucket. Actual bucket counts depend on configured percentile histogram boundaries and SLO boundaries. Thus, if a metric has 90,000 tag combinations and roughly 27 bucket series including `+Inf`, count, and sum, it produces approximately:

~~~text
90,000 × (27 + 2) = 2,610,000 series
~~~

This is an illustrative calculation for classic histograms, not a universal default bucket count across all registries. Backend native histograms have a different storage model; check the actual histogram type and exposition.

Client-side percentiles and percentile histograms also differ:

| Configuration | Where computed | Aggregable across instances? | Main cost |
|---|---|---|---|
| `publishPercentiles(0.5, 0.95, 0.99)` | Inside the application | Cannot sum/aggregate pre-computed quantiles into system-wide quantiles | Percentile computation state per meter plus percentile series |
| `publishPercentileHistogram()` | Exports histogram buckets for backend calculation | Yes, if backend supports histogram aggregation | Many bucket series and histogram state |
| `serviceLevelObjectives(...)` | Records SLO boundaries | SLO buckets can be aggregated on supporting backends | Adds a bucket per configured boundary |

Do not enable both client-side percentiles and percentile histograms out of habit. Choose a representation based on the questions you need to answer and your backend's capabilities. With Prometheus, histogram buckets are usually more suitable when computing p95/p99 across multiple instances.

## Bounding value ranges and bucket counts

For Timers, bounding expected values avoids building histograms across a wider range than needed:

~~~java
import java.time.Duration;

import io.micrometer.core.instrument.Timer;

Timer requestTimer = Timer.builder("http.server.request.duration")
        .publishPercentileHistogram()
        .minimumExpectedValue(Duration.ofMillis(1))
        .maximumExpectedValue(Duration.ofSeconds(5))
        .serviceLevelObjectives(
                Duration.ofMillis(100),
                Duration.ofMillis(250),
                Duration.ofMillis(500),
                Duration.ofSeconds(1))
        .register(registry);
~~~

For DistributionSummary, value ranges use the application's measurement unit:

~~~java
DistributionSummary payloadSize = DistributionSummary
        .builder("message.payload.bytes")
        .publishPercentileHistogram()
        .minimumExpectedValue(1.0)
        .maximumExpectedValue(1_000_000.0)
        .serviceLevelObjectives(1_024.0, 16_384.0, 65_536.0)
        .register(registry);
~~~

Choose min/max based on business domain and measurement units. If real values fall outside the expected range, histogram statistics may lack granularity outside the chosen bounds. Do not set maximum too low just to cut buckets if the system still needs visibility into tail latency or large payloads.

SLO boundaries should reflect operationally meaningful thresholds. Each added boundary can generate another bucket series per tag combination. Do not add dozens of boundaries just for smoother charts if dashboards do not use them.

## Reducing windowed percentile state

Timer and DistributionSummary can maintain windowed distribution state to calculate max or percentiles. Two relevant parameters are expiry and buffer length:

- `distributionStatisticExpiry`: duration of each statistics window.
- `distributionStatisticBufferLength`: number of windows retained in the buffer.

Increasing buffer length or keeping windows longer increases retained state. Lowering them can reduce memory, yet changes how long data continues affecting max/percentiles. Do not change these values without verifying the statistical semantics dashboards require.

Builder configuration example:

~~~java
Timer timer = Timer.builder("worker.execution.duration")
        .publishPercentileHistogram()
        .distributionStatisticExpiry(Duration.ofSeconds(30))
        .distributionStatisticBufferLength(2)
        .register(registry);
~~~

The example above keeps two windows of 30 seconds each per configuration. Appropriate values depend on Micrometer version, registry type, and observability needs; check your project version's API and defaults.

## Configuring distributions in Spring Boot

Spring Boot can configure distribution statistics by meter name:

~~~yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
      slo:
        http.server.requests:
          - 100ms
          - 250ms
          - 500ms
          - 1s
      minimum-expected-value:
        http.server.requests: 1ms
      maximum-expected-value:
        http.server.requests: 5s
      expiry:
        http.server.requests: 30s
      buffer-length:
        http.server.requests: 2
~~~

Enable histograms only for metrics needing percentile aggregation. SLO, min/max, and buffer configurations can apply per meter name; verify property binding on your exact Spring Boot version. Do not enable histograms globally for every Timer or DistributionSummary if only a few operations require latency distribution analysis.

If only request count and total time are needed, Timer count and total time may already suffice. If SLO-based alerting is needed, configure appropriate boundaries. If percentile analysis across replicas is needed, use backend-aggregable histograms.

## Setting MeterFilter as a cardinality guardrail

Designing tags where meters are created is the primary measure. You can add a `MeterFilter` to stop a tag from exceeding expected limits:

~~~java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsConfiguration {
    @Bean
    MeterFilter limitHttpUriValues() {
        return MeterFilter.maximumAllowableTags(
                "http.server.requests",
                "uri",
                100,
                MeterFilter.deny());
    }
}
~~~

This filter caps the number of `uri` tag values for meter names starting with `http.server.requests`. Once exceeded, new meters with tag values over the limit are handled by the supplied filter (`deny`). This is a protective guardrail, not a URI normalization mechanism.

When a filter denies meters, data for the denied series will not be recorded as expected. Monitor logs/warnings and investigate the tag source; do not set the limit too low and ignore dropped metrics. Meter name and tag key must match actual instrumentation.

Do not use filters to mask tag design bugs. If URIs have thousands of values, fix instrumentation to use route templates. Filters are an extra line of defense when an unexpected change spikes cardinality.

## Registering meters once and reusing them

Register meters in constructors or configuration at service initialization when names and tags are fixed:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public class OrderMetrics {
    private final Counter created;
    private final Timer processing;

    public OrderMetrics(MeterRegistry registry) {
        this.created = Counter.builder("orders.created")
                .tag("channel", "web")
                .register(registry);

        this.processing = Timer.builder("orders.processing.duration")
                .register(registry);
    }

    public void recordCreated() {
        created.increment();
    }

    public void recordProcessing(Runnable operation) {
        processing.record(operation);
    }
}
~~~

Do not maintain a meter map keyed by request ID, user ID, or object ID. If categorization by group is needed, maps should use enums or finite allowlists with explicit bounds.

For outcome-dependent tags, you can pick among a small set of pre-registered Timers such as `success`/`failure`. Do not build tags from exception messages, full URLs, or payloads.

## Separating metric recording time from publication time

Slow publishing is not necessarily caused by slow `record()` calls. There are at least three phases:

1. **Recording:** updating Counters, Timers, or histograms while the application handles requests.
2. **Collection/serialization:** the registry iterates meters, reads snapshots, and formats for export.
3. **Transport:** sending data over HTTP/gRPC or serving the endpoint for scrapers to read.

If recording is slow, profile CPU and allocations around instrumentation; inspect meter count, tags, and histogram state. If serialization is slow, inspect exposition size, bucket counts, and meter counts. If transport is slow, inspect DNS, TLS, network, Collector/backend, and timeouts.

Do not raise timeouts before knowing which layer is slow. Large timeouts can keep export requests hanging longer and retain extra buffers or connections without fixing the cause.

## Step registries and Prometheus scrapes have different meanings

With push registries such as OTLP, `step` controls the publish cycle. A short step makes the application send more frequently; a long step can reduce export request frequency but delays data arriving at the backend and can affect interval aggregations.

With Prometheus pull, scrape frequency is configured in Prometheus. Changing a push registry `step` property does not reduce how often Prometheus calls `/actuator/prometheus`.

If scrapes are slow:

- Check the number of meters and exposition line count.
- Check the number of histogram buckets per tag combination.
- Check `scrape_duration_seconds` and `scrape_samples_scraped`.
- Check scrape timeout, response size, and network.

If pushes are slow:

- Check export interval, batch size, and timeout.
- Check exporter queue/retries if supported by the implementation.
- Check HTTP status, Collector receiver, and backend ingest.
- Check how many meters and distribution statistics must be serialized.

Do not increase `step` just to mask high cardinality. `step` alters send cadence; it does not eliminate meter identities retained by the registry.

## Tracing sampling does not reduce metrics histogram cost

A tracing sampler decides which spans are recorded or exported. It does not automatically reduce the number of Counters, Timers, tag combinations, or histogram buckets created by metrics handlers.

For instance, setting tracing sampling probability to 10% lowers exported trace volume, yet metrics still record requests while the meter handler is active. If heap grows due to thousands of URI tags or dozens of buckets per Timer, lowering trace sampling does not address that cause.

Similarly, `Timer.Sample` only records a start timestamp and stops the measurement onto a chosen Timer. Creating a local sample per operation generally does not create new meters. New meters appear when names or tag identities change, or when code dynamically registers metrics.

## Step-by-step investigation workflow

### 1. Identify where heap is growing

Compare heap before and after load increases. Use a heap dump or profiler to inspect counts of `Meter`, `Timer`, histogram state, tag values, and registry-related objects. If meter count grows alongside request or tenant count, prioritize investigating dynamic tags.

Do not look only at total heap. Inspect object counts, retained sizes, and reference paths from `MeterRegistry` to identify which meters the registry is holding.

### 2. Count meter identities

In a development environment or controlled diagnostics, observe meter counts:

~~~java
int meterCount = registry.getMeters().size();
~~~

Count meters by name and tag key/value, without logging full values that may contain IDs or sensitive data. You can tally distinct value counts per tag key to find rapidly growing dimensions.

Actuator `/actuator/metrics` helps inspect meter names and available tags in the registry. Protect this endpoint and use it only in authorized environments; do not expose it broadly to debug cardinality.

### 3. Estimate histogram expansion

For each Timer or DistributionSummary:

- Record the actual number of tag combinations.
- Count exported bucket boundaries.
- Add count and sum series.
- Check whether client-side percentiles are also enabled.
- Check expiry and buffer length.

Estimating series counts reveals how a single histogram metric can be many times larger than a Counter. Compare with actual series counts at the endpoint or backend.

### 4. Test disabling histograms on one metric in canary

In a canary instance or test environment, turn off `publishPercentileHistogram` for one suspected metric while keeping load and tags unchanged. Compare heap, GC, scrape response size, export duration, and SLO data. Do not disable histograms system-wide before confirming dashboards and alerts do not depend on those buckets.

### 5. Normalize tags before reducing buckets

If meter identities grow due to raw URIs, user IDs, or request IDs, fix tags first. Reducing buckets while tens of thousands of tag combinations still exist only slows growth; it does not remove the cause.

### 6. Reduce statistics only on non-critical meters

Keep histograms and SLO boundaries for critical latencies. For rarely queried metrics, keeping only count/total or using fewer boundaries may suffice. Tune min/max, expiry, and buffers to real requirements and re-verify percentiles.

### 7. Identify whether slowness is in recording, serialization, or network

Profile code while recording meters; measure scrape endpoint timing; track export duration and Collector responses. Fix the exact layer causing slowness. Do not rely on one blanket timeout to handle every type of latency.

## Example Prometheus query for histograms

When a Timer is exported as a classic histogram, compute p95 by aggregating buckets before calculating quantiles:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
~~~

Actual metric names depend on the registry's naming convention and version. Check `/actuator/prometheus` before deploying queries. Do not aggregate client-side percentile series by averaging per-pod p95 values; the result is not the system-wide p95.

If only SLO compliance is needed, alert directly on the chosen bucket boundary instead of exporting unused percentiles or buckets.

## Common mistakes

| Symptom | Common cause | Resolution |
|---|---|---|
| Heap grows with request volume | Tags contain request ID, user ID, or raw URI | Use route templates and finite tag sets |
| Meter count never drops | Registry retains registered meter identities | Remove dynamic tags; do not create meters per request |
| One Timer spawns many series | Percentile histograms and many buckets | Reduce boundaries, bound value range, or drop histograms if unneeded |
| Cross-pod p95 is meaningless when combined | Using client-side percentiles | Use aggregable histogram buckets |
| Scrape endpoint responds very slowly | Too many meters or histogram series | Reduce cardinality and bucket counts; measure response size |
| Push export timeouts | Large batches, slow network/backend, or overly frequent exports | Separate serialization from transport; tune step/timeout with evidence |
| Lowering trace sampling does not shrink heap | Metrics cardinality/histograms remain unchanged | Inspect `MeterRegistry` and distribution config |
| Cardinality filter drops metrics | Threshold exceeded and new meters denied | Fix tag source; monitor rejections |
| Max/percentiles fluctuate after changing buffers | Statistics window changed | Check expiry/buffer and verify semantics |
| Only one instance shows heap growth | Different tag profile or traffic across replicas | Compare routes, tenant distribution, and effective config |

## Remediation checklist

- [ ] Distinguished application heap, meter count, and backend time series count.
- [ ] Found tags whose value counts grow with requests.
- [ ] URIs use route templates; IDs and trace IDs are excluded from metric tags.
- [ ] Meters have stable names and tag identities, registered once and reused.
- [ ] Calculated tag combination counts for multi-dimensional metrics.
- [ ] Counted exported buckets and percentiles for Timers/DistributionSummaries.
- [ ] Enabled histograms only on metrics needing percentile aggregation or SLOs.
- [ ] Min/max expected values reflect real domain ranges.
- [ ] SLO boundaries are few and tied to concrete alerts/dashboards.
- [ ] Expiry and buffer length match statistical requirements.
- [ ] `MeterFilter` acts only as a guardrail, not a substitute for tag normalization.
- [ ] Distinguished recording, serialization, and transport latency.
- [ ] Distinguished push registry step from Prometheus scrape interval.
- [ ] Did not confuse tracing sampling with metrics histograms or cardinality.
- [ ] Verified changes in canary before broad rollout.

## References

- [Micrometer Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html)
- [Micrometer Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html)
- [Micrometer Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Spring Boot Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Prometheus Histograms](https://prometheus.io/docs/practices/histograms/)

When heap grows or exports slow down, measure meter identities, tag combinations, and bucket counts before adjusting sampling or timeouts. Normalizing dynamic tags addresses cardinality; bounding histograms, expected ranges, and statistics windows reduces distribution overhead. Finally, pinpoint whether latency lies in recording, serialization, or transport so you adjust the right component while preserving the measurements needed for SLOs.
