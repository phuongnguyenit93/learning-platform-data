# Sudden Cardinality Spike

## 1. Context: System Runs Normally, but Observability Overloads

In a Spring Boot application using **Spring Modulith**, application modules communicate via synchronous calls or domain events. The development team uses the module graph, Actuator, event metrics, tracing, and context propagation to verify architectural boundaries match design while monitoring runtime failures.

A common incident is a sudden surge in **time series** inside the metrics system after a deployment, even though traffic rose only slightly. Prometheus starts consuming excessive RAM, dashboard queries time out, remote-write queues back up, and storage costs climb. Inside the Java application, growing numbers of dynamic meters can also bloat `MeterRegistry` and increase heap pressure.

A likely cause is a new instrumentation attaching `orderId`, `eventId`, `traceId`, email, or full URLs as **metric tags**. Every distinct value creates a new label combination, causing the system to track a separate metric series per order or per event instead of simply counting "event processing executions."

The **"Sudden cardinality spike"** topic in the **Troubleshooting** chapter focuses on distinguishing high cardinality from high event volume, isolating causes across Spring Modulith/Micrometer/Actuator, and remediating without losing needed operational visibility.

### Learning Outcomes

After this lesson, you will be able to:

1. Explain cardinality via a metric's label set definition, distinguishing active series from series churn.
2. Locate the label or metric driving series growth, from Prometheus symptoms back to application instrumentation.
3. Design safe labels for modules, operations, event types, outcomes, and normalized HTTP routes.
4. Apply Micrometer fixes, control data sensitivity, and assess tracing impact.
5. Verify post-fix that execution durations, event publications, the module graph, and operational alerts remain meaningful.

## 2. What Is Cardinality?

A metric series is uniquely identified by **metric name + the complete combination of label/tag values**. Example:

~~~text
shop_module_event_processed_total{
  module="notification",
  event_type="OrderPlaced",
  outcome="success"
} 5480

shop_module_event_processed_total{
  module="notification",
  event_type="OrderPlaced",
  outcome="failure"
} 17
~~~

These are **illustrative application-defined metric and label names**, not a claim that Spring Modulith always generates this exact metric.

The two lines above are two distinct time series because `outcome` differs. For a metric with independent value sets, the potential number of combinations is roughly:

\[
N_{\text{series}} \approx |L_1| \times |L_2| \times \cdots \times |L_n|
\]

This is a **Cartesian-product upper bound** assuming every combination can appear, not a guarantee the system actually produces all combinations. Series counts are also affected by metric names, histograms, instances/pods, collector-added labels, and recording timing.

Example within one application:

| Label | Distinct Values |
| --- | ---: |
| `module` | 8 |
| `event_type` | 12 |
| `outcome` | 3 |
| `instance` | 6 |
| Total possible combinations | 8 × 12 × 3 × 6 = **1,728** |

Adding `order_id` with **50,000 values** pushes the theoretical combination count up to **86,400,000**. In practice not every order hits every module, event, and instance, yet even a tiny fraction suffices to generate hundreds of thousands or millions of series.

### High Cardinality vs. High Event Volume

- **High traffic:** a single `event_type="OrderPlaced"` counter increments one million times, yet remains one series for that label combination.
- **High cardinality:** one million events produce one million distinct `event_id` values, potentially spawning one million series even though each increments only once.
- **High series churn:** new series are continually created and evicted, for instance by using UUIDs as labels. Churn stresses memory, indices, WAL, and remote-write even if active series at any instant seem moderate.

A "cardinality explosion" can also come from enabling many histogram/SLO buckets, adding histograms across many routes, or introducing a new dimension to a metric that already carries several labels. When histograms are enabled, one business label set fans out into multiple `_bucket`, `_sum`, and `_count` series; the multiplier depends on bucket config and the exporter.

## 3. Symptoms and Impact Levels

| Symptom | What Can Be Inferred | What Needs Verification |
| --- | --- | --- |
| Prometheus `head series` spikes | Series stored in TSDB increased | Which deploy triggered it, and which target/job grew? |
| Series creation rises rapidly despite steady QPS | Dynamic labels or target churn | Was a per-event/request/ID tag added? |
| Prometheus RAM climbs, queries time out | Large index and active series set | Query cost, retention, actual load |
| Remote-write queue or bytes spike | High sample/series volume shipped to backend | Which metric/label is responsible? |
| Ingest quota/billing spikes | Cardinality drives operational cost | Series from app, exporter, or another service? |
| App heap or `MeterRegistry` grows | Meters registered with dynamic tag values | Which code/instrumentation creates new meters? |
| Dashboard loses data after enabling filter | Filter blocks valid data too | Which metrics were denied, and are thresholds reasonable? |
| Trace volume rises | Likely sampling/span counts, not necessarily metric cardinality | Were trace attributes copied into metric labels? |

Do not immediately blame "Spring Modulith" solely because the issue started after enabling module observability. Other sources such as HTTP server metrics, JVM metrics, Kafka clients, database instrumentation, custom metrics, OpenTelemetry Collector, or service discovery can also drive series growth.

## 4. Illustrative Multi-Module Scenario

A store has four modules:

~~~text
shop
├── ordering      -> emits OrderPlaced
├── inventory     -> deducts inventory
├── payment       -> collects payment
└── notification  -> sends notifications
~~~

Older instrumentation tracked only `module`, `event_type`, and `outcome`. A new change added `event_id`:

~~~java
// Bad example: each event gets a unique tag
Counter.builder("shop.module.event.processed")
    .tag("module", "notification")
    .tag("event.type", "OrderPlaced")
    .tag("event.id", event.id().toString())
    .register(meterRegistry)
    .increment();
~~~

Every `event.id()` value registers a separate meter. Every 100,000 new events can create 100,000 new label combinations. Operations sees series counts climbing at event velocity and mistakenly assumes "listeners are looping infinitely," while actual business event rates are normal.

The fix is to let metrics describe behavioral groups while keeping per-event details only where truly needed and secured:

~~~java
// Better example: small, stable label set
Counter.builder("shop.module.event.processed")
    .tag("module", "notification")
    .tag("event.type", "OrderPlaced")
    .tag("outcome", "success")
    .register(meterRegistry)
    .increment();
~~~

To look up a specific event, use access-controlled logs or query the event publication registry by business key. Never place event IDs into metric labels to search individual records.

## 5. Distinguish Three Types of Telemetry Data

In a stack combining Spring Modulith and Micrometer, three data streams serve distinct purposes:

| Type | Purpose | Cardinality and Sensitive Data |
| --- | --- | --- |
| **Metric** | Aggregate frequencies, error rates, latencies by group | Labels must have low, stable value counts |
| **Trace** | Inspect steps of a request or event, latency, and causality | Attributes can be richer than metrics, yet still require PII/secret and cost controls |
| **Log / event registry** | Investigate an individual case, audit, or event publication status | Can hold detailed data if policy permits; requires access and retention controls |

In Micrometer Observation, **low-cardinality key values** typically become metric tags, whereas **high-cardinality key values** can go into trace context/attributes when handled by a tracing handler. Marking something high-cardinality does not make a secret safe; verify which backend receives it and whether collecting it is genuinely necessary.

Important: having many distinct values in trace attributes **does not automatically inflate Prometheus time series**. Trouble begins when they are converted into metric labels—for example via a custom convention, span-to-metrics processor, or trace-to-metric connector. Never fix Prometheus label explosions by disabling all tracing before verifying the conversion path.

## 6. Layer-by-Layer Diagnostic Workflow

A guiding flowchart:

~~~mermaid
flowchart TD
    A["Alert: series spike / TSDB overload"] --> B["Identify time window and job"]
    B --> C["Find metric growing in series"]
    C --> D["Find label with many values"]
    D --> E{"Source creating the label?"}
    E --> F["HTTP / custom meter"]
    E --> G["Event / module observation"]
    E --> H["Collector / relabel / spanmetrics"]
    F --> I["Fix tag schema and add guardrails"]
    G --> I
    H --> I
    I --> J["Verify traffic, latency, errors, and series post-rollout"]
    J --> K["Save regression tests and safe dashboards"]
~~~

Follow the order carefully to avoid wasting time searching listeners when the real culprit sits in an exporter or reverse proxy.

### Step 1 — Scope the Incident

Record start time, affected services/jobs/pods, application version, config changes, sampling/histogram changes, and scrape target counts. Compare QPS and processed event counts against series creation rate. If instance count doubled, series count can double proportionally, yet still verify whether growth matches scaling or far exceeds it.

Ask: was a tag recently added, did URL templates switch to raw URLs, was telemetry enabled for a module, did event types multiply, or did collector processors change?

### Step 2 — Check TSDB Health First

For self-managed Prometheus, inspect internal metrics such as:

~~~promql
prometheus_tsdb_head_series
~~~

And series creation rate:

~~~promql
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

Internal metric names and availability depend on backend version/type. These are **Prometheus server-level** signals, not broken down by application module. With managed metrics services, check the provider's series/head/ingestion dashboards.

Also check scrape target count, sample ingestion rate, remote-write backlog, CPU/RAM, and query latency. An incident can combine series growth with higher sample rates from scrape interval changes.

### Step 3 — Find the Job and Metric Driving Series Growth

Restrict the query to the suspected job, e.g., `job="shop-service"`:

~~~promql
count({job="shop-service"})
~~~

This counts series present for the selector at query time, not historical deleted series. To list metric names with the most series:

~~~promql
topk(
  20,
  count by (__name__) ({job="shop-service"})
)
~~~

The result lists metric names and series counts per name. On large Prometheus instances, scanning many series can be heavy; narrow by `namespace`, `instance`, or metric prefix, use backend cardinality analysis tools where available, and avoid running heavy scans during peak overload.

Once you spot a suspect metric (suppose the Prometheus metric name is `shop_module_event_processed_total`), narrow down its labels:

~~~promql
count by (module) (
  shop_module_event_processed_total{job="shop-service"}
)
~~~

~~~promql
count by (event_type) (
  shop_module_event_processed_total{job="shop-service"}
)
~~~

These queries count **the number of series per label value**, not event counts. If `module` has only 8 values while `event_type` has 40,000, investigate whether dynamic names or payloads are being stuffed directly into event type.

To estimate how many distinct `event_type` values appear in active series:

~~~promql
count(
  count by (event_type) (
    shop_module_event_processed_total{job="shop-service"}
  )
)
~~~

Not every metric has an `event_type` label; read the actual label names of the suspect series first. If a label is absent, results can be misleading. Query using the exact label names present in the exporter.

### Step 4 — Check HTTP Metrics and Routes

A very common cardinality culprit is unparameterized HTTP paths:

~~~text
Good:
  uri="/orders/{orderId}"

Bad:
  uri="/orders/ORD-000001"
  uri="/orders/ORD-000002"
  uri="/orders/ORD-000003"
~~~

In Micrometer, the Java meter name is typically `http.server.requests`, which exports to Prometheus as a family like `http_server_requests_seconds_count` depending on configuration and version. Reference query:

~~~promql
count by (uri) (
  http_server_requests_seconds_count{job="shop-service"}
)
~~~

If output shows many concrete ID paths, inspect how the `uri` tag is populated, route mappings, custom `ObservationConvention` implementations, or tag-adding filters. When the framework cannot match a route, a fallback path or `UNKNOWN` may appear; check actual config before writing custom fixes.

Use stable route patterns (such as `/orders/{orderId}`). Never copy URLs containing query strings, JWTs, or customer identifiers into the `uri` tag.

### Step 5 — Trace from Metric Back to Instrumentation Source Code

Once you know the metric name and label, find where meters are registered, tags added, or observations converted to metrics. Places to inspect in application code:

- `Counter.builder(...)`, `Timer.builder(...)`, `Gauge.builder(...)`, `DistributionSummary.builder(...)`.
- `meterRegistry.counter(name, tags...)` or `Timer.Sample.stop(...)` with dynamic tags.
- `Observation.createNotStarted(...)` and conventions attaching low-cardinality key values.
- Metric/observation annotations accepting parameters as metric tags.
- HTTP instrumentation, schedulers, messaging, database clients, or custom interceptors.
- Collector processors converting span attributes/event attributes into metric labels.

Do not grep only for `eventId`: a tag might be named `key`, `identifier`, `entity`, `name`, `uri`, `exception`, or `operation` while its value is dynamically built from inputs. Read **how the label value is constructed**, not just the label name.

## 7. Common Cardinality Sources in Spring Modulith

### 7.1. Putting Domain Event IDs into Metrics

Bad example:

~~~java
Timer.builder("shop.module.event.duration")
    .tag("module", "notification")
    .tag("event.type", "OrderPlaced")
    .tag("event.id", event.id().toString())
    .register(meterRegistry);
~~~

If every event has a unique ID, every `register` call with a new ID creates a new meter identity.

Fix by removing `event.id` from metric tags and keeping known bounded dimensions: module, event type, outcome. For time correlation, use trace IDs from the tracing system in appropriate logs/traces; never turn trace IDs into metric tags.

### 7.2. Using Dynamic Class Names or `toString()` as Event Type

Avoid:

~~~java
String eventType = event.toString(); // May contain orderId, email, dynamic data
counter.tag("event.type", eventType);
~~~

Instead, pick a stable event type name from a controlled catalog such as `OrderPlaced`, `PaymentAuthorized`, `StockLow`; never use raw payloads or dynamically generated class names from user inputs.

If a module processes many plugin-supplied event types, map them into a bounded taxonomy and bucket outliers under `other` after agreeing on observability scope.

### 7.3. Attaching Unstable Module or Operation Names

Module names in Spring Modulith are normally a small application-detected set. However, if custom instrumentation populates a `module` tag from inputs like `tenantId`, `documentName`, or `orderId`, that label no longer represents a real module name.

For operations, use stable logical names like `placeOrder`, `reserveStock`, `publishEvent`, never `operation=process-order-12345`.

### 7.4. Putting Emails or User IDs into Metrics

A label that is both high-cardinality and a data-exposure risk:

~~~java
Counter.builder("shop.module.error")
    .tag("customer.email", customerEmail)
    .tag("order.id", orderId)
    .register(meterRegistry)
    .increment();
~~~

Fix with `error.category=validation` or `integration=payment`, `outcome=failure`. If per-customer analysis is needed, query business data systems with proper access and data controls rather than turning time-series metrics into a customer search store.

### 7.5. Overly Broad Histograms

Once a `Timer`/`DistributionSummary` enables percentile histograms or numerous SLO buckets, series count can grow dramatically even with an unchanged label set. Review distribution settings, metric types, and bucket counts. Histograms are valuable for percentiles or aggregate SLOs; rather than disabling all histograms, select the exact operations needing them and tune bucket sets.

### 7.6. Collector Generating Metrics from Traces

A collector can synthesize latency/call-count metrics from spans. If a processor copies `span.name` or a span attribute holding full URLs, event IDs, or user IDs into a metric label, metric cardinality surges even though Spring code never calls `Counter.builder`. Inspect processor and metric exporter configs in your telemetry pipeline.

Neither the module graph nor Actuator turns dependencies into per-request metric series on its own. A finite set of modules rarely explodes; **dynamic tags** on new interactions are what to look for.

## 8. Designing a Standard Label Schema for Module Observability

A metric label schema for application module interactions should use finite value sets:

| Label | Example | Why It Is Useful |
| --- | --- | --- |
| `module` | `ordering`, `payment` | Tracks source/actor within module architecture |
| `target_module` | `inventory`, `notification` | Compares against designed interaction paths |
| `event.type` | `OrderPlaced`, `StockLow` | Classifies event streams |
| `operation` | `reserveStock`, `charge` | Tracks stable operations |
| `outcome` | `success`, `failure` | Computes error rates |
| `error.category` | `timeout`, `validation`, `other` | Diagnoses failure groups |
| `environment` | `prod`, `staging` | Compares environments when backend collects multiple |

Not every metric needs all seven labels. Start with the fewest labels that answer monitoring questions. Every extra label multiplies possible combinations; evaluate before adding a dimension.

Values that **must never** become tags: `eventId`, `orderId`, `requestId`, `traceId`, `customerEmail`, `jwt`, session tokens, user IPs, full URL paths containing IDs, parameterized exception messages, raw SQL, and payload contents.

### Cardinality Budgets

Teams can set qualitative budgets and validate them against real data. An *illustrative* budget table:

| Metric | Allowed Labels | Monitored Bound |
| --- | --- | --- |
| Event processed | `module`, `event.type`, `outcome` | Registered modules and event types |
| HTTP request duration | `method`, templated `uri`, `status` | Controlled route set |
| Module call duration | `source.module`, `target.module`, `operation`, `outcome` | Cannot exceed architectural modules/operations |
| Event publication backlog | `module`, `event.type`, `state` | Avoid labeling by publication ID |

Concrete numeric budgets must be derived from system size, replica count, bucket count, and backend cost. Adding a new module legitimately introduces a few new label values; adding a new event ID per request breaks any bounded catalog.

## 9. Micrometer Instrumentation Without Dynamic Tags

Example for event processing duration, assuming `meterRegistry` is injected and `handleBusinessEvent` executes the business work:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;

void onOrderPlaced(OrderPlaced event) {
    long started = System.nanoTime();
    String outcome = "success";

    try {
        handleBusinessEvent(event);
    } catch (RuntimeException ex) {
        outcome = "failure";
        throw ex;
    } finally {
        long elapsed = System.nanoTime() - started;

        Timer.builder("shop.module.event.duration")
            .description("Event handler duration")
            .tag("module", "notification")
            .tag("event.type", "OrderPlaced")
            .tag("outcome", outcome)
            .register(meterRegistry)
            .record(elapsed, TimeUnit.NANOSECONDS);
    }
}
~~~

`OrderPlaced`, `handleBusinessEvent`, and `meterRegistry` are illustrative project components; this is a method snippet rather than a standalone Java class. Tag values are fixed or drawn from a small enum, so each combination reuses and updates the same meter.

Never use exception messages or `ex.getMessage()` for `error.category`. When classifying failures, map exceptions to a stable code set like `timeout`, `validation`, `dependency_failure`, `other`.

### Observing via the Observation API

Use low-cardinality key values with an intentional key/value set:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

void observeOrderPlaced(ObservationRegistry registry,
                        Runnable work) {
    Observation.createNotStarted(
            "shop.module.event", registry)
        .lowCardinalityKeyValue("module", "notification")
        .lowCardinalityKeyValue("event.type", "OrderPlaced")
        .observe(work);
}
~~~

Whether a specific observation creates meters or spans depends on configured `ObservationHandler`s. If combining a manual `Timer` with an `Observation` that also produces a timer for the same work, verify you do not double-count. Never pass `event.id()` into low-cardinality key values.

## 10. Using `MeterFilter` as an Additional Guardrail

Fixing tag values at the source remains the top priority. During incident mitigation or regression protection, Micrometer provides `MeterFilter` to filter/cap registered meters.

### 10.1. Stripping Dangerous Tags from Metrics

Example registry-level protective filter:

~~~java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MetricsGuardConfiguration {

    @Bean
    MeterFilter removeUnsafeTags() {
        return MeterFilter.ignoreTags(
            "order.id",
            "event.id",
            "customer.email",
            "trace.id");
    }
}
~~~

`ignoreTags` applies registry-wide, so it affects multiple metrics. It is appropriate once the team agrees those tags must never appear on any metric managed by that registry. If actual tag names differ, the filter will not strip them; inspect exported metric samples.

### 10.2. Capping Tag Value Counts

Example adding a cap so event types cannot grow unbounded:

~~~java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;

@Bean
MeterFilter capEventTypeValues() {
    return MeterFilter.maximumAllowableTags(
        "shop.module.event",
        "event.type",
        50,
        MeterFilter.deny());
}
~~~

Once distinct `event.type` values exceed 50 for meters matching the given prefix, new over-limit meters are denied registration. This is a **safety fuse**, not a root-cause fix. A valid new event type arriving after the budget is exhausted will lose metrics; pair it with alerts, safe logs, or an investigation process for denials.

Key points to remember:

- Match the exact metric prefix and tag name, choosing thresholds based on agreed budgets.
- Filters do not retroactively remove meters already registered in the registry.
- Register filters early in the application lifecycle before instrumentation registers many meters.
- Verify filter ordering interactions and ensure auto-configured/custom registries pick up the filter beans.
- Never use a filter to justify temporarily emitting personal data into metrics; data can still export before the cap triggers.

### 10.3. Do Not Pass User Input into the `uri` Tag

A generic filter cannot always turn `/orders/123` into `/orders/{id}` accurately. It is far better to fix the HTTP observation source to use framework-recognized route templates, or write tested normalization rules. Ad-hoc regex truncation can collapse distinct critical endpoints or still leak new ID formats.

## 11. Role of Actuator and the Module Graph During Isolation

Actuator is a helpful surface for inspecting the meter registry and management state. For instance, if the app exposes the metrics endpoint to authenticated operators, inspect meter names:

~~~text
GET /actuator/metrics
GET /actuator/metrics/http.server.requests
~~~

Spring Boot's metrics endpoint displays `availableTags` and measurements for a meter depending on name/version. It reveals tag keys and partial tag values **inside that app's registry**, though it does not replace full TSDB analysis since Prometheus adds target labels, applies retention, and scrapes multiple replicas.

If the app configures the Prometheus endpoint:

~~~text
GET /actuator/prometheus
~~~

Restrict access to authorized operational networks/roles. Exposing metrics can leak endpoint names, module names, or accidentally recorded sensitive tags; never open it publicly just to debug cardinality.

### Using the Module Graph to Scope Interactions

Documentation from Spring Modulith `Documenter` and the `ApplicationModules` model shows which modules hold many dependencies, which event listeners belong to which modules, and potential call paths to inspect. For instance, if `notification` recently added listeners for multiple `ordering` events, start by checking that module's timers and counters.

However, **the module graph shows architectural dependencies**, not time-series counts. It will not highlight a dynamically generated `event.id` tag on its own. To isolate completely, cross-check the graph with metric names, label sets, traces, and recent instrumentation changes.

## 12. Simulated Incident: Post-Deploy, Prometheus Series Surge 20x

**Context.** The application has 6 application modules. The team just enabled observability for event listeners in `notification` and deployed a new collector. After 30 minutes:

- Head series count jumps sharply.
- HTTP request rate and order volume increased only slightly.
- Event duration dashboards load slowly, and the remote-write queue builds lag.

**Source isolation.** Querying series counts by metric name for `job="shop-service"` places `shop_module_event_duration_seconds_bucket` at the top. Inspecting metric tags reveals an `event_id` label—a brand-new label introduced in this deployment.

**Root cause.** Every `OrderPlaced` event has a unique UUID. A Timer was registered per UUID, and the exporter generated multiple histogram buckets per tag combination. Cardinality grew as **unique events × buckets × remaining dimensions**, instead of business categories.

**Fix.** Remove `event_id` from the metric, keeping `module`, `event_type`, and `outcome`. Enable histograms only on operations genuinely needing latency distributions; review bucket settings. Add a filter as a safety fuse on tag value counts.

**Verification.** After rollout, new series creation rate drops. Prometheus `head_series` not immediately returning to prior levels does not mean the fix failed: old series remain in TSDB until staleness/retention expires, and old meters live until old pods terminate. Monitor across multiple scrape intervals, staleness/retention rules, and new-series rates while confirming event processing rates, error rates, and latency remain intact.

If series still keep climbing post-fix, check collector span-to-metrics processors or un-updated replicas. Even after fixing application code, a collector still converting `traceId` into a metric label will sustain the symptom.

## 13. Response Plan When Production Is Overloaded

When metrics backend health is actively degraded, prioritize by impact:

1. **Block the dynamic label source** at the service or collector using a verified config or instrumentation fix.
2. **Throttle ingestion of the offending metric** per backend policy, considering targeted drops of the dangerous metric or series. Document which dashboards/alerts are temporarily affected.
3. **Control telemetry visibility**; never dump raw event payloads, credentials, or customer IDs into logs/traces as a substitute for metrics.
4. **Reduce expensive queries** and check remote-write/TSDB health. Do not repeatedly run full-series scans while Prometheus is unstable.
5. **Restore fixed-label instrumentation**, rolling out in small batches if needed while monitoring series creation rate, memory, scraped samples, and business metrics.
6. **Re-enable alerts and dashboards** after confirming key labels export cleanly.

Adding RAM or shortening retention can keep the backend alive temporarily, but does not fix the root cause if the app still emits thousands of new label combinations every minute.

Set alert thresholds against your system's real baseline; legitimate changes like adding modules or scaling replicas also add series. Monitor both **absolute counts** and **series creation rates** instead of relying on a single static threshold.

## 14. Post-Fix Verification: Do Not Look Only at Series Charts

A solid fix lowers cardinality while preserving system diagnosability:

| Check | Expectation |
| --- | --- |
| Prometheus head series | Stops growing abnormally and stabilizes over lifecycle |
| Series creation rate | Drops noticeably compared to the incident window |
| Per-module / event-type metrics | Still carry valid values, not blocked entirely by filters |
| Event processed counter | Total increases in line with actual event volume |
| Event latency timer | Records needed durations with sensible buckets |
| Actuator metrics | Meter names and tag keys match approved schema |
| Traces | Still link requests and listeners when propagation allows |
| Sensitive data | No personal IDs, payloads, or tokens in metric tags |
| Module graph / boundary checks | No module design changes outside fix scope |
| Java application | `MeterRegistry`/heap no longer grows with unique request/event counts |

If tracing or an event publication registry is active, test one retry-on-failure case and one async handling case separately. Removing `eventId` from metrics should never break event delivery, module correlation, or business error visibility, as those mechanisms are independent of metric label sets.

### Cardinality Regression Detection Test

An integration test can emit many events with distinct IDs and the same event type, then verify the metric's meter-identity count does not grow with event count. Concept:

~~~java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import static org.assertj.core.api.Assertions.assertThat;

@Test
void eventIdsDoNotCreateNewMetricSeries() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    EventMetrics metrics = new EventMetrics(registry);

    for (int i = 0; i < 1_000; i++) {
        metrics.recordProcessed(
            "notification",
            "OrderPlaced",
            "success",
            "event-" + i);
    }

    long distinctMeters = registry.getMeters().stream()
        .filter(m -> m.getId().getName()
                .equals("shop.module.event.processed"))
        .count();

    assertThat(distinctMeters).isEqualTo(1);
}
~~~

`EventMetrics` here is an **illustrative class to be implemented**; `recordProcessed` accepts the ID so the test proves instrumentation does not use it as a tag. This assumes the method increments a single counter without registering extra meters under the same name. The test validates metric identity structure in Micrometer; it does not run Prometheus or test collector processors.

You can supplement with contract tests for low-cardinality labels, tag allowlist linting, and smoke tests checking export after representative requests. Avoid tests that merely mirror how tags are currently built; assert **meaningful bounds**, such as 1,000 event IDs not creating 1,000 meter identities.

## 15. Considerations with Tracing and Context Propagation

When an HTTP request triggers async domain events, correlating `ordering` and `notification` may require context propagation. Unlinked traces and rising cardinality can surface together after instrumentation changes while having completely separate causes.

Example:

~~~text
trace A
  HTTP POST /checkout
    ordering.placeOrder
      publish OrderPlaced
        notification.onOrderPlaced
~~~

Keep `traceId` inside the tracing system to safely correlate spans with logs. **Never** attach `traceId` as a Timer/Counter tag, since every trace usually carries a different ID. Likewise, keep MDC request IDs scoped to logs/traces as appropriate, without copying them into metric dimensions.

Baggage can propagate across threads or services depending on configuration; if baggage contains user IDs, tenant IDs, or personal data and an `ObservationConvention` promotes baggage into low-cardinality tags, both cardinality and data-leak risks rise together. Audit conventions and processors that copy attributes from tracing into metrics.

Each telemetry system has its own sampling and retention rules. Lowering trace sampling will not shrink series created by a `Counter.builder` attaching dynamic IDs; fix the label creation path itself.

## 16. Long-Term Change Controls

After restoring service health, turn key rules into engineering standards:

- Every new metric must document name, purpose, unit, allowed labels, expected value counts, and data source.
- Every new label must undergo review: are values a stable enum/route set or generated per user/event/request?
- Ban personal data, tokens, secrets, payloads, and unique IDs from metric tags.
- Review custom `MeterFilter`s, histogram configs, and collector processors when upgrading Spring Boot, Spring Modulith, Micrometer, or exporters.
- For `@Observed` and custom `ObservationConvention`s, separate low/high cardinality and verify actual exported metrics.
- Periodically audit dashboards to retire metrics with large series counts that no longer provide value.
- Cross-check the module graph against catalogs of `module` and `event_type` labels; remove module labels derived from dynamic inputs.
- When adding event publication metrics, never use publication ID as a tag just to look up individual events easily.
- Alert on series creation rate, active series, ingestion quota, and remote-write lag.

A strong team can measure which module fails most often, which listener is slow, and which flows connect via traces **without creating a time series per order**.

## 17. Guided Practice Exercise

Suppose a Spring Boot app with Spring Modulith has `inventory` and `ordering`. A custom metric is registered:

~~~java
Counter.builder("shop.order.processed")
    .tag("module", "ordering")
    .tag("order.id", orderId)
    .tag("outcome", "success")
    .register(registry)
    .increment();
~~~

### Tasks

1. Explain why `order.id` increases cardinality whenever each request creates a new order.
2. Using `SimpleMeterRegistry`, simulate 100, 1,000, and 10,000 synthetic order IDs and measure the count of `Meter.Id`s for `shop.order.processed`. Use synthetic data and a test environment only.
3. Fix instrumentation to use only `module`, `operation`, and `outcome`; re-run and explain why the counter value increases while meter count does not grow with orders.
4. Create a latency metric with `Timer`. Enable histograms in a test environment and compare Prometheus exported series counts with histograms on vs. off.
5. Add a `MeterFilter` capping tag values on a custom metric; verify what data is lost when the limit is exceeded.
6. If a test Prometheus instance is available, use `count by (__name__)` and `count by (uri)` queries to identify high-value metrics/tags.
7. Emit an event from `ordering` to `inventory` and check the cross-module trace link. Confirm `traceId` is not used as a metric label.
8. Record findings: before/after series counts, series creation rate, app heap level, dashboard completeness, and telemetry fields that should not be collected.

### Self-Assessment Questions

- Why do 100,000 events not necessarily create 100,000 time series?
- Why can adding `orderId` to a histogram-enabled Timer have a much larger impact than adding it to a Counter?
- Why is rising `prometheus_tsdb_head_series` alone insufficient to pinpoint which module caused the bug?
- When should you inspect the collector instead of editing Spring code?
- What side effect can `MeterFilter.deny()` cause if too many legitimate event types appear?
- Why is a high-cardinality trace attribute different from a metric label yet still carries distinct security risks?

## 18. Troubleshooting Checklist and Completion Criteria

- [ ] Identified when cardinality spiked, the triggering deployment, and affected targets/jobs.
- [ ] Compared traffic, event rate, active series, and series creation rate to distinguish causes.
- [ ] Found the metric name and label with abnormally growing value counts.
- [ ] Traced the label source back to app code, HTTP instrumentation, module observation, or collector.
- [ ] Removed dynamic IDs, emails, tokens, payloads, and raw URLs from metric dimensions.
- [ ] `module`, `event_type`, `operation`, and `outcome` labels follow a stable catalog.
- [ ] Evaluated histograms/buckets, instance counts, and backend-added tags.
- [ ] Verified `MeterFilter` as a safeguard, with monitoring on denied meters.
- [ ] Retained sufficient counters, durations, and error rates for critical modules and listeners.
- [ ] Trace/context propagation still works without leaking sensitive data into metrics.
- [ ] Observed multiple scrape intervals and confirmed series creation rate dropped post-rollout.
- [ ] Added tests or review gates blocking per-user/order/event labels in the future.

**Acceptance criterion:** The incident is resolved once the dynamic label source is eliminated or bounded under control, new series no longer grow abnormally, and required Spring Modulith observability signals remain accurate. Merely scaling Prometheus capacity or reducing sampling without finding the offending label does not address the root cause.
