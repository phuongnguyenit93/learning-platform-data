# Event Metrics Overhead

> **Chapter:** Performance  
> **Context:** Spring Modulith can automatically record the number of published application events using Micrometer counters. Counters help track activity across modules, but every metric update and every time series incurs CPU, memory, scrape, network, and storage costs. This lesson analyzes the event metrics path, how to estimate cardinality and cost, how to measure overhead in a Spring Boot application, and safe optimization options.

## Learning Objectives

After this lesson, you will be able to:

1. Explain Spring Modulith's two default event publication metrics.
2. Distinguish the cost of incrementing a counter from the cost of creating time series and scraping metrics.
3. Estimate counter updates, time series, and sample volume based on event rate.
4. Identify high-cardinality custom tags and the risk of overloading Prometheus/the backend.
5. Distinguish event metrics from module spans and the Event Publication Registry.
6. Measure overhead with a realistic workload, comparing CPU, latency, allocation, series, and scrape payload.
7. Choose instrumentation and dashboards suited to each module's traffic.

## 1. How Does Spring Modulith Record Event Metrics?

Since Spring Modulith 1.4, observability support can automatically register counters for published application events. Current Spring Modulith documentation describes two metrics:

| Metric | Meaning |
| --- | --- |
| **module.events.published** | Aggregate counter for all event publications |
| **module.events.published.$moduleIdentifier.$simpleEventTypeName** | Dedicated counter per event type belonging to a module, which can be enriched with domain-specific tags |

The aggregate metric has low-cardinality keys:

| Tag key | Meaning |
| --- | --- |
| **module.event.type** | Type of published event |
| **module.identifier** | Technical identifier of the module |
| **module.name** | Display name of the module |

The per-event metric has low-cardinality keys:

| Tag key | Meaning |
| --- | --- |
| **module.identifier** | Technical identifier of the module |
| **module.name** | Display name of the module |

The aggregate metric helps compare event activity across modules/types. The per-event metric helps track a specific event type and allows adding custom tags when needed.

### 1.1. Enabling Observability Support

If the project needs both the module Actuator endpoint and observability, a convenient option is the Insight starter:

~~~groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
~~~

If you only need module observability:

~~~groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-observability-core'
}
~~~

When you want to implement a customizer for event metrics, add the API artifact at compile scope:

~~~groovy
dependencies {
    implementation 'org.springframework.modulith:spring-modulith-observability-api'
}
~~~

These examples assume the project already manages the Spring Modulith version via a BOM or dependency management compatible with Spring Boot. The Insight starter does not automatically configure every monitoring backend; the registry/exporter and scraping infrastructure depend on your chosen tooling.

## 2. Path of an Event Metric

A single event publication can go through these steps:

~~~mermaid
flowchart TD
    A["ApplicationEventPublisher.publishEvent()"] --> B["Spring Modulith observability"]
    B --> C["Increment total counter"]
    B --> D["Increment per-event-type counter"]
    C --> E["Micrometer MeterRegistry"]
    D --> E
    E --> F["Actuator /actuator/metrics"]
    E --> G["Prometheus registry"]
    G --> H["Prometheus scrape"]
    H --> I["TSDB, query, dashboard, alert"]
~~~

There are three distinct cost categories:

1. **Publish-time cost:** executing observation logic, looking up the counter, and incrementing the value.
2. **Time-series management cost:** registering the meter, retaining the meter/label set, and maintaining state per tag combination.
3. **Export and storage cost:** rendering the endpoint, scraping, transmitting samples, ingesting, indexing, and retaining data over the retention period.

Do not lump all three into a single "metrics cost" number. Optimizing counter increments does not mean reducing time series count or scraping cost.

## 3. Runtime Cost per Publication

### 3.1. Counter Updates Are Frequent Operations

For each event publication, Spring Modulith records an aggregate counter and a per-event-type counter. You can use a rough model:

~~~text
counter updates / second
  ≈ event publications / second × 2
~~~

For example, 2,000 event publications/second corresponds to roughly 4,000 counter increments/second for the two default counters, excluding custom metrics or other instrumentation.

This is a load-estimation model, not a guarantee on internal call counts across every version. Implementation details may change across releases and registries.

### 3.2. Steady-State and First-Seen Costs Differ

Once an event type and tag set are registered, subsequent publications typically update an existing meter. The first time a meter or new tag combination appears, extra cost can be incurred to create/register the meter.

Therefore, distinguish between:

- **Steady state:** the counter is already registered, and the event only updates the value.
- **First-seen event/tag set:** the registry may need to create a new meter/time series.
- **High-cardinality stream:** every new tag value continues creating additional meters/time series.

If an event customizer attaches an order ID as a tag, each new order can create a new series. The cost is then no longer just a counter increment.

### 3.3. CPU and Allocation

CPU overhead can come from:

- Retrieving event type/module metadata.
- Creating or looking up a meter by name and tag set.
- Performing the counter increment.
- Creating KeyValues, tag arrays, or helper objects along the metric recording path.
- Registry synchronization and meter management when new tag sets appear.

You cannot deduce microseconds per event from documentation alone. Cost depends on the JDK, Micrometer version, registry, concurrency, meter count, tag sets, CPU, and workload. Measure on the actual application.

### 3.4. Metrics Do Not Automatically Write Events to the Database

The two event metrics counters are observation measurements in the Micrometer registry. Incrementing a counter itself does not equate to persisting an event record in a database.

If the application enables Spring Modulith's Event Publication Registry, that is a separate mechanism: the registry can write a publication entry for each transactional listener within the business transaction. The registry's database cost includes inserts/updates/deletes, indexing, transactions, and cleanup; do not attribute all of that cost to event metrics.

## 4. Cardinality Cost: The Fastest-Growing Factor

In Prometheus, a time series is identified by the metric name and the complete set of label values. Each distinct combination of labels can create a separate series.

Spring Modulith designs its default tags to be low cardinality: module identifier, module name, and event type are bounded values determined by the application structure. Risk typically arises when a customizer adds values sourced from runtime data.

### 4.1. Estimation Formula

Let:

- **P** be the number of module/event type combinations appearing in the aggregate metric.
- **C_e** be the number of distinct custom tag combinations for event type **e**.

The approximate number of series is:

~~~text
series_total ≈ P + Σ C_e
~~~

This is a simplified model for the two default metrics. Actual series count depends on the number of modules/event types, the registry, observed tag sets, filters, and how the backend normalizes metrics.

Do not confuse event publications/second with cardinality. An event type can be published millions of times while maintaining a fixed number of series if the tag set does not change.

### 4.2. Low-Cardinality Tag Example

Suppose the `OrderPlaced` event has a `channel` attribute that is an enum with three values:

~~~java
enum OrderChannel {
    WEB, MOBILE, STORE
}
~~~

If you add a `channel` tag, the event metric has at most three tag combinations for that event type. This is bounded and predictable cardinality.

### 4.3. High-Cardinality Tag Example

Do not add values such as the following to metrics:

~~~text
order.id = "ORD-2026-000001"
customer.id = "customer-..."
request.id = "..."
email = "..."
full.url = "/orders/ORD-..."
~~~

If each order has a new ID, series count can grow with the number of orders. With millions of IDs, Prometheus has to manage millions of label sets; RAM, index, WAL, scrape, and query costs all increase.

**Rule:** tags describe bounded groups; traces/logs hold single-execution identifiers when data policy permits.

## 5. Safe Custom Event Metrics

Spring Modulith provides `ModulithEventMetricsCustomizer` to add tags to per-event-type metrics.

Example event with an enum channel:

~~~java
public record OrderPlaced(
        java.util.UUID orderId,
        OrderChannel channel
) {}
~~~

Customizer:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;

@Configuration(proxyBeanMethods = false)
class ObservabilityConfiguration {

    @Bean
    ModulithEventMetricsCustomizer eventMetricsCustomizer() {
        return metrics -> metrics.customize(OrderPlaced.class, (event, builder) -> {
            builder.tags("channel", event.channel().name());
        });
    }
}
~~~

The `channel` tag has three fixed values. `orderId` is not added to the metric, even though it is present on the event object.

### 5.1. Rules When a Customizer Reads Event Data

- Use only enums or bounded sets of values.
- Normalize unknown values to `OTHER` instead of creating a new tag per value.
- Do not use business IDs, tokens, emails, or dynamic URLs.
- Do not put exception messages or payloads into tags.
- Consider whether a tag could expose sensitive business data.
- Measure active series count before and after adding a tag.

### 5.2. Limitations of the Customizer

The customizer only changes how counters and tags are created. It does not turn event metrics into an event store, provide per-event history, or prove that listeners completed.

If you need to query individual events or inspect listener publication state, use the Event Publication Registry or an appropriate business persistence mechanism.

## 6. Scrape, Export, and Storage Costs

Counters are incremented when events are published, while Prometheus reads values on each scrape interval. These two frequencies are independent.

For example:

- 2,000 event publications/second continuously increment the counter.
- Prometheus scraping every 15 seconds only reads a counter snapshot on each scrape.
- Increasing scrape frequency does not cause the application to publish more events, but it sends more samples per series to the backend.

### 6.1. Sample Volume

Estimate samples per day:

~~~text
samples/day ≈ active time series × (86,400 / scrape interval seconds)
~~~

For example, with 500 active series scraped every 15 seconds:

~~~text
500 × (86,400 / 15) = 2,880,000 samples/day
~~~

This number excludes series from other meters and does not directly equal stored bytes. The backend also depends on encoding, compression, labels, indexing, and retention.

### 6.2. Scrape Payload

As the number of series grows:

- The `/actuator/prometheus` endpoint must render more samples.
- The response body becomes larger.
- The scraper spends more network bandwidth and parsing time.
- Prometheus ingests more samples.
- Dashboard queries must scan more series.

Even with a single counter, thousands of tag combinations still make the payload large despite few event metric names.

### 6.3. Retention

Retention extends the number of days samples are kept per series. If cardinality increases 10x, storage cost can grow substantially even when the event rate is unchanged.

Operational documentation should record:

- Active series per service.
- Scrape interval.
- Samples ingested/second.
- Retention and replication.
- Backend storage/index cost.
- Cardinality thresholds and runbook when exceeded.

## 7. Measuring Real Overhead

No single fixed number applies to every Spring Boot application. Measuring on a production-like workload is much more reliable.

### 7.1. Design Three Scenarios

| Scenario | Instrumentation | Purpose |
| --- | --- | --- |
| A — Baseline | Modulith event metrics disabled | Reference baseline |
| B — Default metrics | Two default counters enabled, no custom tags | Measure base overhead |
| C — Custom metrics | Counters enabled with a bounded tag like channel | Measure customization impact |

If you add a scenario D to test high-cardinality tags, run it only in local/staging with synthetic data. Never inject dynamic IDs into production just to benchmark.

### 7.2. Keep Workloads Equivalent

Across each scenario:

1. Use the same event types and the same event/module proportions.
2. Keep the number of listeners and business logic unchanged.
3. Use the same JDK, heap, CPU quota, and database.
4. Warm up before measuring.
5. Run long enough for the registry and JIT to stabilize.
6. Repeat multiple runs and compare medians/percentiles.

Do not compare a cold-start run against a warmed-up run and attribute the entire difference to metrics.

### 7.3. Metrics to Collect

| Group | Metrics |
| --- | --- |
| Throughput | Event publications/second, business requests/second |
| Latency | p50, p95, p99 of the publish path and surrounding request |
| CPU | Process CPU, CPU time for the workload |
| Memory | Heap used, allocation rate, GC count/pauses |
| Registry | Meter count and active time series |
| Export | `/actuator/prometheus` response size and latency |
| Backend | Scrape duration, samples ingested/second, active series |
| Storage | Bytes/day, index size, and retention footprint |

### 7.4. Do Not Benchmark with an Empty Loop

Measuring `Counter.increment()` in isolation inside a loop can be useful for comparing registry implementations, but it does not reflect total application overhead. The real publish path also includes event dispatch, transactions, listeners, module instrumentation, and other meters.

Use an integration/load test running through `ApplicationEventPublisher` with real listener logic intact. If you need a separate microbenchmark, treat it as a supplementary measurement rather than a substitute for an application workload.

### 7.5. Isolate Scrape Impact

To measure scrape cost separately:

- Hold the event rate constant.
- Compare different scrape intervals.
- Measure `/actuator/prometheus` response time and response bytes.
- Observe CPU on both the application and Prometheus.
- Keep active series count constant across comparisons.

Overly frequent scraping can add overhead to both the application and the backend, even when event counter update cost is unchanged.

## 8. Load Estimation Example

Suppose:

- 2,000 event publications/second.
- Each event updates two default counters.
- There are 40 module/event type combinations.
- Each event type adds a `channel` tag with three bounded values.

Estimated counter update rate:

~~~text
2,000 × 2 = 4,000 counter increments/second
~~~

Illustrative series count:

~~~text
all-events metric:       40 series
individual event metric: 40 × 3 = 120 series
total:                   about 160 series
~~~

This assumes each event type belongs to one module and every channel has been observed. Actual series count depends on the registered tag combinations and the registry/backend.

If you add `orderId` with 100,000 unique values in an observation window, the per-event metric could create nearly 100,000 series for that dimension alone, instead of three series for `channel`. This is why custom tags must be reviewed before deployment.

## 9. Metrics, Tracing, and Event Publication Registry Differ

These three mechanisms have distinct purposes and costs:

| Mechanism | Recorded Data | Primary Cost | Subject to Trace Sampling? |
| --- | --- | --- | --- |
| Event metrics | Publication counts by module/event type | Counter updates, meters, series, scrape, and storage | No |
| Module spans/traces | Cross-module execution path and invocation duration | Span creation, context, export, sampling, and backend | Yes |
| Event Publication Registry | Publication entries tied to transactional listeners and processing status | Transactions, database writes/updates/deletes, indexes, and cleanup | No |

### 9.1. Event Metrics Do Not Count Listener Completions

The `module.events.published` counter measures event publication. One event can be received by multiple listeners, and the publication counter is not a counter of completed listeners.

To track listener state, use the Event Publication Registry or dedicated listener success/failure metrics. Do not interpret an increasing publish counter as proof that all consumers processed events successfully.

### 9.2. Event Metrics Are Not Dropped by Trace Sampling

If trace sampling only keeps 10% of traces, event metrics counters are still updated for all event publications. Therefore:

- Use metrics to observe trends and aggregate counts.
- Use traces to investigate a sampled subset of executions.
- Use the publication registry to track transactional listener state when configured.

Do not infer event volume from trace count or trace count from metric count.

### 9.3. Registry Persistence Can Be a Larger Cost Source

Spring Modulith's Event Publication Registry can write one entry per transactional listener receiving an event. If an event has many listeners, persisted records can outnumber published events.

If the completion mode retains completed publications, you need a purge process for old rows. An uncleaned publication table can grow unboundedly, slowing writes and completion updates. This is registry persistence cost, not Micrometer counter cost.

## 10. Observing Event Metrics with Actuator

With Spring Boot Actuator, inspect the meter list:

~~~http
GET /actuator/metrics
~~~

Read the aggregate counter:

~~~http
GET /actuator/metrics/module.events.published
~~~

The metrics endpoint response can provide:

- `name`: meter name.
- `measurements`: current value and statistic.
- `availableTags`: available tag keys and values.

To filter by a module, use the exact tag returned by the endpoint:

~~~http
GET /actuator/metrics/module.events.published?tag=module.identifier:orders
~~~

The exact tag name is `module.identifier` in the Micrometer meter; Prometheus may convert names into valid label syntax such as `module_identifier`. Check `/actuator/prometheus` rather than guessing normalized names.

### 10.1. Exposing the Prometheus Endpoint

If using the Prometheus registry:

~~~groovy
dependencies {
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
~~~

Exposure configuration:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
~~~

Endpoint:

~~~http
GET /actuator/prometheus
~~~

Expose metrics endpoints only to the monitoring network or authorized principals. You do not need to expose all Actuator endpoints to scrape counters.

### 10.2. Illustrative PromQL

The Prometheus counter name is typically normalized from the meter name:

~~~promql
sum(rate(module_events_published_total[5m]))
~~~

Breakdown by module/event type:

~~~promql
sum by (module_identifier, module_event_type) (
  rate(module_events_published_total[5m])
)
~~~

These are illustrative PromQL queries. Actual metric and label names depend on the registry/version and scraped output; verify `/actuator/prometheus` before putting queries into dashboards.

Because counters are cumulative, use `rate()` or `increase()` to inspect rate or volume over a window. Process restarts reset in-memory counters; Prometheus handles counter resets when computing `rate`/`increase`.

## 11. Optimizing Event Metrics Cost

### 11.1. Keep the Tag Set Small and Stable

- Use fixed module identifiers and event types.
- Add only enums or bounded value sets.
- Normalize unknown values to `OTHER`.
- Do not add business IDs or personal data.
- Review every customizer as a metrics schema change.

### 11.2. Do Not Build Dynamic Metric Names from Runtime Data

Spring Modulith's per-event metric name already includes the module identifier and simple event type name. Do not construct additional metric names containing order IDs, customer IDs, or timestamps.

Metric names should describe the measurement kind; tags should represent dimensions with bounded value sets.

### 11.3. Choose a Scrape Interval Based on Need

A short scrape interval updates dashboards faster but increases sample ingestion, network traffic, and scrape load. Event counters are commonly used for minute-level trends; scraping every second is rarely necessary.

Choose the interval based on:

- Desired incident detection latency.
- Total active series across the application.
- Scrape duration and timeout.
- Prometheus ingestion capacity.
- Storage/retention cost.

### 11.4. Constrain Custom Tags at the Source

Do not rely entirely on the backend to fix cardinality after series have already been created. Design bounded tags directly in `ModulithEventMetricsCustomizer`.

If you need per-order or per-event detail, use structured logs, appropriate trace attributes, or an event store. Do not use Prometheus counters as a per-entity lookup table.

### 11.5. Enable Only the Instrumentation You Need

The Insight starter provides multiple production-ready capabilities, including Actuator and observability. If a project only needs event metrics or only needs module spans, pick dependencies suited to your goals and version. Do not include unused exporters or backend registries.

Do not assume a generic property exists to disable event metrics individually if your version's documentation does not publish one. If you want to exclude meters from a registry, check Micrometer's `MeterFilter` support and verify that the meter is actually denied/no-oped in the target registry.

## 12. Alerts and Dashboards for Event Metrics

### 12.1. What Dashboards Should Display

- Total event publications/second.
- Event publications/second per module.
- Top event types by publication rate.
- Unusual spikes compared to baseline.
- Active time series and cardinality per service.
- Scrape duration, scrape errors, and samples ingested.

### 12.2. Do Not Alert on Raw Counter Values

Counters are cumulative. Alerting on a fixed threshold like `module_events_published_total > 1000000` will eventually stay firing continuously and does not describe the current rate.

Use `rate` or `increase`:

~~~promql
sum(rate(module_events_published_total[5m]))
~~~

To detect spikes, compare against a baseline or business thresholds. High event volume can be normal load during a campaign; do not alert from a single universal number for all times.

### 12.3. Monitor Cardinality Separately

Normal event rates accompanied by rapidly growing active series can indicate a custom tag expanding unexpectedly. Monitor active series count, scrape payload, and ingestion rate independently of event rate.

## 13. Pre-Production Measurement and Review Checklist

- [ ] Confirmed whether both default event counters are needed.
- [ ] Recorded exact Spring Modulith and Micrometer versions.
- [ ] Verified meter/tag names via Actuator.
- [ ] Calculated expected event publications/second and counter update rate.
- [ ] Estimated the number of module/event type combinations.
- [ ] Reviewed custom tags and confirmed bounded cardinality.
- [ ] Confirmed no order ID, customer ID, request ID, email, or token is in metric tags.
- [ ] Measured CPU, latency, allocation, and GC under an equivalent workload.
- [ ] Measured `/actuator/prometheus` response size and scrape duration.
- [ ] Confirmed active series and samples ingested stay within budget.
- [ ] Distinguished event metrics from module spans and the Event Publication Registry.
- [ ] Built dashboards/queries using `rate()` or `increase()`.
- [ ] Confirmed metrics are not mistaken for listener success/completion.
- [ ] Reviewed access control for metrics endpoints.

## 14. Self-Check Exercises

**Question 1.** Spring Modulith has two default event publication counters. At 1,500 event publications/second, estimate the counter increments/second under the two-counter model.

**Question 2.** An event type is published 10 million times/day, but only has fixed module identifier and event type tags. Does cardinality necessarily grow with those 10 million events?

**Question 3.** A customizer adds `orderId` as a tag. Why is this dangerous for Prometheus?

**Question 4.** Prometheus scrapes every 15 seconds. If scraping is increased to every 5 seconds, does the application's event counter update rate increase? Which costs increase?

**Question 5.** Why does an increasing event metric not prove that an `ApplicationModuleListener` processed events successfully?

**Question 6.** Distinguish the cost of Micrometer counters from the cost of Spring Modulith's Event Publication Registry.

**Question 7.** Why can't you use 10% trace sampling to reduce event metrics to 10%?

**Question 8.** A dashboard shows a steady event rate while active series grow sharply. State possible causes and investigation steps.

### Answer Key

1. Roughly `1,500 × 2 = 3,000` counter increments/second under the model with an aggregate counter and a per-event counter.
2. No. Event count increases the counter value, while series count stays stable if the metric name and tag set do not change.
3. Each order ID can create a new label set/time series; cardinality, RAM, index, WAL, scrape, and query costs grow with the number of IDs.
4. No. Counters are still incremented per event publication. More frequent scraping increases samples/second, network traffic, rendering/parsing, and backend ingestion.
5. The metric measures publication, not individual listener completion status. Use the Event Publication Registry or dedicated listener metrics.
6. Counters update measurements in the Micrometer registry; the Event Publication Registry persists durable publication entries in the database per transactional listener, incurring transaction/index/cleanup costs.
7. Event metrics are counters independent of trace sampling; sampling only determines which traces/spans are recorded.
8. A custom tag may be using dynamic IDs, dynamic URLs, or exception messages. Inspect meter tags, registry series count, and recently changed customizers.

## 15. Key Takeaways

Spring Modulith records two counters for event publication: an aggregate counter and a counter per module/event type. Runtime overhead includes observation logic and counter increments; system-wide cost grows much faster when there are many tag combinations, series, scrape samples, and stored data.

Keep default tags or add bounded dimensions such as enums. Never use order IDs, customer IDs, request IDs, emails, or payloads as metric tags. Measure overhead with equivalent workloads and monitor CPU, latency, allocation, active series, scrape payload, and ingestion rate. Event metrics are independent of trace sampling and do not prove listener completion; the Event Publication Registry is a separate persistence mechanism with its own database cost.

### References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): the two event counters, low-cardinality keys, and `ModulithEventMetricsCustomizer`.
- [Spring Modulith — ModulithEventMetrics API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetrics.html): SPI for customizing counters for cross-module events.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): Event Publication Registry, lifecycle, completion, and cleanup.
- [Spring Framework — Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html): Micrometer Observation, low/high cardinality key values, and metrics/traces.
- [Micrometer — Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html): filtering and limiting meters/tags.
- [Prometheus — Data Model](https://prometheus.io/docs/concepts/data_model/): time series, metric names, and label sets.
- [Prometheus — Metric Types](https://prometheus.io/docs/concepts/metric_types/): counter semantics and how to interpret counters.
