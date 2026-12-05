# Impact of Cardinality on Backend Metrics

## 1. Why Does Cardinality Matter?

In a Spring Boot application using **Spring Modulith**, observability helps development teams track calls across application modules, event publications, metrics, and traces. Adding a classification dimension to a metric—such as module identifier—lets us compare latency across orders, inventory, and payments.

However, every combination of a metric name and label key/value pairs creates a separate **time series** in the metrics backend. If a label receives too many distinct values, series count grows rapidly, driving up memory, CPU, storage, network, indexing, and query costs. This is the **cardinality** problem.

A metric with a few bounded labels is generally easy to operate. A metric that adds customerId, orderId, requestId, or URLs containing IDs can create thousands to millions of series with traffic. When series count grows unexpectedly, Prometheus and metrics backends must maintain many more series even if each series only receives a few samples.

In the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module, cardinality must be managed right where observations and event metrics are created. This lesson explains how cardinality arises, its impact on the backend, how Spring Modulith classifies default keys, how to control custom tags, and how to detect abnormal growth early.

## 2. What Is Cardinality?

In metrics, cardinality typically refers to the number of distinct values of a dimension or the number of distinct label combinations created for a metric.

Example metric:

~~~text
module_invocations_seconds_count{
  module_identifier="orders",
  module_invocation_type="bean",
  environment="production"
}
~~~

This metric has three dimensions:

- module_identifier: which module was invoked.
- module_invocation_type: bean invocation or event listener.
- environment: deployment environment.

If the application has 6 modules, 2 invocation types, and 3 environments, the maximum number of combinations across these three dimensions is:

\[
6 \times 2 \times 3 = 36
\]

In practice, only combinations actually observed produce series. Thus, 36 is an upper bound for the assumed value domains.

If you add customer_id with 100,000 customers, the combination bound rises to:

\[
6 \times 2 \times 3 \times 100{,}000 = 3{,}600{,}000
\]

A single unbounded dimension can overwhelm all other useful dimensions.

### 2.1. Label Cardinality vs. Metric Cardinality

Distinguish between:

| Concept | Meaning | Example |
| --- | --- | --- |
| Label cardinality | Number of distinct values for a single label key | module_identifier has 6 values |
| Series cardinality | Number of distinct label combinations for a metric | 36 combinations from 3 labels |
| Active series | Number of series currently maintained by the backend in the active window | Combinations that recently received samples |
| Series churn | Rate at which new series appear over time | Every request creates a new request_id |

A label with small cardinality can still contribute to many series when multiplied with several other dimensions. Conversely, a metric with a single very high-cardinality label can cause trouble even with only a few label keys.

### 2.2. Cardinality Multiplies Across Dimensions

If a metric has labels with value domains of size C1, C2, ..., Cn, the theoretical combination limit is:

\[
C_{\text{series}} \leq \prod_{i=1}^{n} C_i
\]

This is an upper bound, not an exact prediction of series count. Some combinations never occur in real traffic; however, dynamic IDs can push actual counts toward that bound very quickly.

Example:

| Label | Assumed Value Count |
| --- | ---: |
| module_identifier | 8 |
| module_invocation_type | 2 |
| environment | 3 |
| instance | 6 |
| module_method | 120 |
| **Maximum total combinations** | **34,560** |

If module_method is included in metrics, the combinations jump from 8 × 2 × 3 × 6 = 288 to 34,560. A request ID with 50,000 values can multiply that into billions of theoretical combinations.

## 3. How Does Growing Time Series Affect the Backend?

Every series requires metadata and resources to ingest, index, store, and query. Exact impact depends on the backend, retention, scrape interval, compression, histogram configuration, and deployment architecture.

| Component | Impact as Cardinality Increases |
| --- | --- |
| Application memory | Registry must manage more Meter objects and tag sets; object count grows |
| CPU | Recording, scraping, encoding, ingesting, indexing, and querying handle more series |
| Network | Metrics payload sent to the backend grows larger |
| Storage | More series and samples increase storage consumption |
| Index | Backend must index more label sets |
| Query | Aggregation, filtering, and grouping must scan more series |
| Service cost | Some backends bill by active series, ingest volume, or storage |

In Prometheus, each unique label set is a time series. Prometheus instrumentation guidelines emphasize that every label set carries RAM, CPU, disk, and network costs; label cardinality grows combinatorially across dimensions. See the Prometheus — Instrumentation best practices reference below.

High cardinality also makes dashboards harder to read. If a metric has tens of thousands of customer_id values, aggregating charts by customer is no longer effective operational monitoring. Metrics should answer questions about system health and trends; per-entity analysis generally belongs in logs, traces, or analytics systems.

## 4. Why Do Dynamic IDs Cause Cardinality Explosion?

The following values are generally unsuitable as metric labels:

- User ID, customer ID, account ID.
- Order ID, payment ID, invoice ID.
- Request ID, correlation ID, trace ID, span ID.
- Session ID, token, email, or phone number.
- Full URLs containing resource IDs.
- Query strings or arbitrary user input.
- Timestamps or random values.

Inappropriate instrumentation example:

~~~java
Counter.builder("orders.processed")
    .tag("customer_id", order.customerId())
    .tag("order_id", order.id())
    .register(meterRegistry)
    .increment();
~~~

If each order gets a new ID, each processing call can create a new series. This metric is no longer a useful aggregate counter.

It can be replaced with bounded-domain dimensions:

~~~java
Counter.builder("orders.processed")
    .tag("channel", order.channel().name())
    .tag("outcome", order.isAccepted() ? "accepted" : "rejected")
    .register(meterRegistry)
    .increment();
~~~

channel and outcome must have controlled value sets. When you need to locate a specific order, record the order ID in controlled logs or trace attributes; do not use metric labels to replace log/trace searchability.

### 4.1. Normalize URLs Instead of Recording Raw URLs

Do not record URLs containing IDs in labels:

~~~text
uri="/orders/100001"
uri="/orders/100002"
uri="/orders/100003"
~~~

Use route templates:

~~~text
uri="/orders/{orderId}"
~~~

Requests to the same endpoint aggregate into a single series. For unrecognized routes, normalize to a bounded value like OTHER or NOT_FOUND rather than keeping raw client-supplied paths.

## 5. How Does Spring Modulith Classify Keys?

Spring Modulith 2.2 creates module entry spans for calls entering Spring components belonging to an application module's API. Span tags include:

| Key | Role | Cardinality in Convention |
| --- | --- | --- |
| module.identifier | Technical module ID | Low |
| module.name | Module display name | Low |
| module.invocation-type | Invocation kind, e.g., bean or event listener | Low |
| module.method | Executed method | High |

Spring Modulith defines the first three keys in ModulithObservations.LowKeys; module.method resides in ModulithObservations.HighKeys. This is an important design choice: module ID and invocation type can be used to group metrics, while method is kept in high-cardinality data for trace-level investigation. See the LowKeys and HighKeys API links in References.

The default observation convention name for module invocation is module.invocations. Spring Modulith lets you provide a ModulithObservationConvention bean to customize generated metrics. See Production-ready Features in References.

### 5.1. Why Is Module Method High Cardinality?

An application may have dozens or hundreds of methods across module APIs. Method count is finite within a given build, yet typically much larger than the number of modules or invocation types. Methods also change during refactoring or API additions.

If module.method were added to every Timer metric, each module could spawn many per-method series, multiplied further by environment, instance, and histogram buckets.

To compare duration by module, module.identifier is usually sufficient. When you need to pinpoint a slow method, traces can retain module.method to inspect individual invocations. That matches detail level to each backend appropriately.

## 6. Cardinality in Spring Modulith Event Metrics

Spring Modulith produces metrics for domain event publication. Two primary metric forms:

- module.events.published: aggregate counter for event publications.
- module.events.published.$moduleIdentifier.$simpleEventTypeName: counter per event type.

For the aggregate metric, low-cardinality keys include:

| Key | Meaning |
| --- | --- |
| module.event.type | Type of published event |
| module.identifier | Publishing module |
| module.name | Module name |

For the per-event metric, default low-cardinality keys include module.identifier and module.name. Spring Modulith allows adding tags via ModulithEventMetricsCustomizer. See Production-ready Features in References.

The per-event metric also embeds the module identifier and simple event type name into the metric name. Thus, the number of event types affects how many meters are created; this is normally bounded by the codebase, yet still merits review as an application adds many event types or new modules.

This is a critical check: the customizer receives the event object, so developers can accidentally pull a dynamic field from the event into a metric tag.

Example of what not to do:

~~~java
@Configuration
class EventMetricsConfiguration {

    @Bean
    ModulithEventMetricsCustomizer eventMetricsCustomizer() {
        return metrics -> metrics.customize(
            OrderPlaced.class,
            (event, meter) -> meter.tags(
                "customerId", event.customerId(),
                "orderId", event.orderId()
            )
        );
    }
}
~~~

Each new customer or order can create a new tag combination. Instead, choose an attribute with a small, controlled value domain, such as sales channel:

~~~java
enum SalesChannel {
    WEB, STORE, PARTNER
}

record OrderPlaced(
    String orderId,
    String customerId,
    SalesChannel channel
) {}

@Configuration
class EventMetricsConfiguration {

    @Bean
    ModulithEventMetricsCustomizer eventMetricsCustomizer() {
        return metrics -> metrics.customize(
            OrderPlaced.class,
            (event, meter) -> meter.tags(
                "channel", event.channel().name()
            )
        );
    }
}
~~~

channel has only three values from the enum. orderId and customerId can still be logged or attached to traces per application data policy, without becoming metric dimensions.

## 7. Estimating Series Count Before Adding a Label

Before adding a new dimension, list the maximum distinct values that can appear in production.

Suppose a module invocation metric has:

| Dimension | Value Count |
| --- | ---: |
| Module | 8 |
| Invocation type | 2 |
| Environment | 3 |
| Instance | 6 |
| Current combinations | 288 |

If you add a result label with 4 values, maximum combinations become:

\[
288 \times 4 = 1{,}152
\]

If you add module.method with 120 values:

\[
288 \times 120 = 34{,}560
\]

If you add customerId with 50,000 values:

\[
288 \times 50{,}000 = 14{,}400{,}000
\]

This is an upper-bound calculation. Actual series depend on observed combinations, though with dynamic IDs, combinations can scale nearly one-to-one with requests or processed entities.

### 7.1. Histograms Further Multiply Series Counts

Timer histograms typically emit multiple buckets plus _sum and _count. If B bucket series are emitted per label set (including the +Inf bucket), approximate series count is:

\[
N_{\text{series}} \approx
N_{\text{label combinations}} \times (B + 2)
\]

For example, a metric with 1,152 label combinations and 21 bucket series, plus _sum and _count:

\[
1{,}152 \times (21 + 2) = 26{,}496
\]

If customerId is added, this calculation can explode into hundreds of millions of series. Therefore, cardinality must be evaluated together with histogram configuration; do not look at label key count alone.

## 8. Choosing Appropriate Dimensions for Module Metrics

A good dimension usually has a small, stable value domain and answers a concrete operational question.

| Dimension | Assessment | Usage |
| --- | --- | --- |
| module.identifier | Suitable | Per-module analysis |
| module.name | Suitable if name is stable | Dashboard display |
| module.invocation-type | Suitable | Compare beans vs. event listeners |
| environment | Suitable if environment count is bounded | Separate dev/staging/prod |
| region | Suitable if regions are controlled | Compare regions |
| outcome | Suitable if bounded enum | Group success/failure |
| module.method | Should not be in metrics by default | Use in spans/traces |
| customerId | Unsuitable | Use logs/traces/analytics |
| orderId | Unsuitable | Use logs/traces |
| traceId | Unsuitable | Use trace correlation |
| URL with ID | Unsuitable | Use route template |

Do not add a label merely because the backend supports filtering. Start from the question: which dimension do operators need to group by to detect or diagnose issues?

## 9. Using Micrometer Observation to Separate Low/High-Cardinality Data

Micrometer Observation clearly separates two key-value types:

- **Low-cardinality values** are used when creating metrics and can also appear in traces.
- **High-cardinality values** are intended for systems able to handle detailed data, typically distributed tracing and logs; they should not be used as metric tags.

Custom observation example:

~~~java
Observation.createNotStarted(
        "orders.process",
        observationRegistry
    )
    .lowCardinalityKeyValue("module.identifier", "orders")
    .lowCardinalityKeyValue("outcome", "accepted")
    .highCardinalityKeyValue("orderId", order.id())
    .highCardinalityKeyValue("customerId", order.customerId())
    .observe(() -> orderService.process(order));
~~~

This example illustrates the API principle. With Spring Modulith, module entry observations already have a default convention; there is no need to create duplicate manual observations just to add a module ID. When customizing a convention, keep the default low/high-cardinality values and add only metadata with suitable value domains.

Micrometer explains that high-cardinality values are not used for metrics; they are better suited for traces or logs. See the High Cardinality Tags Detector reference below.

### 9.1. Do Not Demote High-Cardinality Keys to Low Just for Dashboard Filtering

Suppose a dashboard wants to filter by module.method. Moving method into low-cardinality values makes series count grow with method count and every other dimension.

Consider instead:

- Keep per-module metrics to observe overall trends.
- Open a trace to find the method of a slow invocation.
- Search logs by moduleId, traceId, and logger name when investigating.
- Use a profiler or application performance monitoring for method-level breakdown.

If a requirement genuinely needs statistics by method group, introduce a normalized dimension like operation_group=read|write|publish instead of arbitrary method names.

## 10. Controlling Cardinality with MeterFilter

Micrometer provides MeterFilter to control meter registration, transform Meter IDs, strip tags, or cap tag value counts.

Useful APIs:

| API | Effect |
| --- | --- |
| ignoreTags(...) | Strips tag keys from meters |
| replaceTagValues(...) | Normalizes tag values |
| maximumAllowableTags(...) | Caps distinct values of a tag for a meter prefix |
| maximumAllowableMetrics(...) | Caps total registered meters |
| denyNameStartsWith(...) | Denies a group of meters by prefix |

MeterFilters apply in configured order. maximumAllowableTags and maximumAllowableMetrics should act as a last-resort guardrail after fixing the instrumentation causing high cardinality. See Meter Filters in References.

### 10.1. Capping a Custom Tag

For instance, if legacy custom instrumentation still attaches customerId to the module.invocations meter, you can cap accepted values:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import io.micrometer.core.instrument.config.MeterFilter;

@Configuration(proxyBeanMethods = false)
class MetricsCardinalityConfiguration {

    @Bean
    MeterFilter moduleInvocationCardinalityGuard() {
        return MeterFilter.maximumAllowableTags(
            "module.invocations",
            "customerId",
            100,
            MeterFilter.deny()
        );
    }
}
~~~

This filter allows at most 100 distinct customerId values on meters matching the module.invocations prefix; new meters beyond the cap are denied. It is a risk-mitigation measure, not a good design for keeping customer IDs in metrics.

Verify the Micrometer meter name before configuring a filter. Filters match meter names in the registry, which do not necessarily match backend-normalized names such as Prometheus exposition names.

### 10.2. Capping Total Meter Count

You can set a global cap:

~~~java
@Bean
MeterFilter totalMeterLimit() {
    return MeterFilter.maximumAllowableMetrics(5000);
}
~~~

The threshold 5000 is an example. Once the limit is reached, subsequent meter registrations may be rejected and their measurements dropped. Too low a threshold can drop critical metrics; pick a threshold from baseline measurements, check logs, and monitor filter rejections.

Do not use a global cap to mask broken instrumentation. If orders meters get rejected because customer IDs keep growing, fix the tag source and keep essential metrics registered.

### 10.3. Normalizing Tag Values

Micrometer provides replaceTagValues to map values into a smaller set. Conceptual example:

~~~java
registry.config().meterFilter(
    MeterFilter.replaceTagValues(
        "status",
        value -> value.startsWith("5") ? "5xx" :
                 value.startsWith("4") ? "4xx" : "other"
    )
);
~~~

Normalization is appropriate only when losing granularity is acceptable for metric goals. If you need exact HTTP statuses or entity IDs, keep that detail in logs/traces. For tags driven by request input, normalize directly in instrumentation rather than relying on post-hoc filtering.

## 11. Detecting High Cardinality with Micrometer

Micrometer provides HighCardinalityTagsDetector, which monitors the count of meters sharing the same name. When meter count exceeds a threshold, the detector can notify developers to investigate.

Example configuration on a registry:

~~~java
import java.time.Duration;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import io.micrometer.core.instrument.HighCardinalityTagsDetector;
import io.micrometer.core.instrument.MeterRegistry;

final class CardinalityMonitoring {

    private static final Logger log =
        LoggerFactory.getLogger(CardinalityMonitoring.class);

    static void configure(MeterRegistry registry) {
        registry.config().withHighCardinalityTagsDetector(r ->
            new HighCardinalityTagsDetector.Builder(r)
                .threshold(1000)
                .delay(Duration.ofMinutes(5))
                .highCardinalityMeterInfoConsumer(info ->
                    log.warn(
                        "Potential high cardinality meter: {} has {} variants",
                        info.getName(),
                        info.getCount()
                    )
                )
                .build()
        );
    }
}
~~~

threshold(1000) and the 5-minute delay are illustrative values that must be tuned for your application. This example uses the Micrometer 1.18 API; use the version managed by your project's Spring Boot BOM and check the corresponding API if on an older BOM. The detector can run in tests or continuous monitoring. It counts meters with the same name to spot signs of high cardinality; it does not pinpoint the exact offending label key and does not catch every case such as random values concatenated into metric names. When alerted, inspect Meter.Id entries sharing that name to identify the growing dimension. See High Cardinality Tags Detector in References.

### 11.1. Using the Detector in Tests

In instrumentation tests, you can create many meters with the same name and differing ID values to verify the detector catches the issue. This is a good regression guard when new code introduces tags.

Do not stop at verifying the detector fired a warning. Investigate the root cause: which tag creates the variants, which instrumentation adds it, and whether it can be replaced with a bounded dimension.

## 12. Monitoring Cardinality in the Metrics Backend

Micrometer detects meters on the application side. Backend metrics help assess the impact after scraping/ingestion.

With Prometheus, monitor:

- Total active series managed.
- New series appearing over time (churn).
- Head block and WAL size.
- Prometheus CPU/memory.
- Scrape duration and scraped samples.
- Query latency and returned series count.
- Remote write queue if applicable.

You can check series statistics via the Prometheus UI/TSDB status or internal metrics depending on version. Internal metric names vary by version and configuration; verify against your own Prometheus `/metrics` endpoint rather than copying queries from another environment.

A high-cardinality metric does more than increase active series. When values change continuously such as request IDs, old series can still occupy storage until retention expires while new series keep arriving. That is why you should monitor both current series count and churn/growth rate.

## 13. Runbook When Cardinality Spikes Unexpectedly

When the backend reports a spike in series count, follow this sequence:

1. **Isolate the metric:** find the metric name whose series count spiked.
2. **Inspect label dimensions:** identify the label key with an abnormal number of values.
3. **Trace the tag source:** track it back to a custom Meter, ObservationConvention, EventMetricsCustomizer, or library instrumentation.
4. **Inspect values:** check for IDs, full URLs, timestamps, or user input.
5. **Assess necessity:** decide whether dashboards/alerts truly need that dimension.
6. **Normalize or remove:** replace with an enum, route template, value bucket, or move to traces/logs.
7. **Apply a temporary guard:** use MeterFilter if needed to halt growth while fixing the source.
8. **Verify backend:** confirm new series creation drops and dashboards/queries still have required data.
9. **Add a regression test:** assert instrumentation does not reintroduce high cardinality.
10. **Document the change:** update dashboards, alerts, and runbooks if metric dimensions changed.

Do not delete entire metrics or raise backend limits immediately upon spotting cardinality growth. First identify the offending label and which data actually needs to be kept.

## 14. Common Pitfalls

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| Series grow with request count | requestId or trace ID in a metric tag | Move to log/trace correlation |
| Per-module metric has tens of thousands of series | module.method or method arguments added to low-cardinality | Keep module.identifier for metrics; use traces for methods |
| Event metrics grow with order count | Event customizer attaches order/customer ID | Add only enums or bounded categories |
| Prometheus memory rises after release | New label or histogram buckets added | Compare series count before/after, drop unneeded dimensions |
| Slow dashboard queries | Queries select too many series | Reduce label dimensions, aggregate, and use recording rules |
| Meters disappear after adding MeterFilter | Filter rejects meters past cap | Check logs, prefix, and limit; fix tag source |
| One label has few values yet series count is huge | Many other labels multiply together | Multiply cardinalities across all dimensions |
| High trace volume but low metric count | High-cardinality values kept in traces | Expected behavior; manage trace retention and sampling |
| Filter has no effect | Used Prometheus name instead of Micrometer name or wrong prefix | Check Meter.Id.getName() in registry |
| Cardinality rises after adding event types | Many event types create extra meters/series | Review event type inventory and monitoring needs |
| Detector does not warn | Threshold too high, detector not attached to registry, or meter name changed | Check detector configuration and meter counts per name |

## 15. Lab: Controlling Cardinality for the orders Module

**Scenario:** an application has orders, inventory, payments, and notifications. Dashboards need to compare invocation duration by module, invocation type, and environment. The team also wants to track the OrderPlaced event.

| Step | Task | Completion Criteria |
| --- | --- | --- |
| 1 | Inspect module entry span tags | Confirm module identifier, name, invocation type, and method |
| 2 | Inspect Micrometer meter IDs and backend labels | Actual names and labels documented |
| 3 | Compute maximum cardinality | Table of value counts per dimension created |
| 4 | Review custom convention | No request/order/customer IDs added to low-cardinality |
| 5 | Review event metrics customizer | Only bounded dimensions like sales channel added |
| 6 | Enable high-cardinality detector in test/staging | Detector identifies meters with many variants |
| 7 | Add an appropriate MeterFilter guard | Protective cap and logging on rejected meters in place |
| 8 | Compare series before/after | Series count does not grow unexpectedly |
| 9 | Verify dashboards and alerts | Queries still return required per-module data |
| 10 | Write regression test | New tags must belong to controlled value domains |

### 15.1. Self-Check Questions

1. **What is metric cardinality?** The number of distinct label combinations generated for a metric.
2. **Why does cardinality grow multiplicatively?** Each dimension combines with other dimensions to form separate label sets.
3. **Why is customer ID unsuitable as a metric label?** Values change per entity and can create a huge number of series.
4. **Which keys does Spring Modulith mark as low-cardinality for module entry?** module.identifier, module.name, and module.invocation-type.
5. **Which key is high-cardinality in module entry observations?** module.method.
6. **Can an event metrics customizer cause high cardinality?** Yes, if it adds tags from IDs or dynamic event payload data.
7. **Does MeterFilter replace fixing instrumentation?** No; it is an additional safeguard when tags must be capped or stripped.
8. **How do histograms affect series count?** Each label set adds bucket series plus _sum and _count.
9. **Where should detailed data be placed?** Traces/logs when investigating a specific execution, with appropriate sampling, retention, and data controls.
10. **When the detector flags high cardinality, what is the first step?** Identify the meter name and label key generating many variants.

## 16. Key Takeaways

Cardinality is the number of label-set combinations a metric creates. Each combination can become a time series, so series count grows as the product of dimensions. Dynamic IDs such as customer ID, order ID, request ID, or full URLs can rapidly inflate cardinality, driving memory, CPU, storage, network, indexing, and query costs in both the application and the metrics backend.

Spring Modulith classifies module entry keys intentionally: module.identifier, module.name, and module.invocation-type are low-cardinality; module.method is high-cardinality. Event metrics also default to low-cardinality dimensions, though customizers can introduce issues if they attach dynamic values from event payloads.

Keep metrics aggregated by module and bounded categories. Route per-request/per-entity details to logs or traces; use MeterFilter and HighCardinalityTagsDetector as guardrails, and verify backend series counts after every instrumentation change. When cardinality is designed deliberately, metrics remain valuable for dashboards and SLOs while operational costs stay predictable and controlled.

### References

- [Spring Modulith 2.2 — Production-ready Features](https://docs.spring.io/spring-modulith/reference/2.2/production-ready.html): module entry span tags, event metrics, and convention customization.
- [Spring Modulith 2.2 API — ModulithObservations.LowKeys](https://docs.spring.io/spring-modulith/docs/2.2.0/api/org/springframework/modulith/observability/ModulithObservations.LowKeys.html): low-cardinality module keys.
- [Spring Modulith 2.2 API — ModulithObservations.HighKeys](https://docs.spring.io/spring-modulith/docs/2.2.0/api/org/springframework/modulith/observability/ModulithObservations.HighKeys.html): high-cardinality module keys.
- [Micrometer — High Cardinality Tags Detector](https://docs.micrometer.io/micrometer/reference/concepts/high-cardinality-tags-detector.html): detecting, capping, and normalizing tag cardinality.
- [Micrometer — Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html): ignore, replace, maximum allowable tags/metrics, and filter ordering.
- [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/): label set costs and guidelines to avoid label overuse.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): label dimensions and risks of unbounded label combinations.
