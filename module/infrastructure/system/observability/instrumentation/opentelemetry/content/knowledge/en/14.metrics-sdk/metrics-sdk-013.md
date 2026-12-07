# Avoiding Double Counting When Multiple Instrumentations Observe the Same Quantity

A Java/Spring Boot application may simultaneously use the OpenTelemetry Java Agent, Spring Boot Actuator, Micrometer, custom manual instrumentation, and Prometheus scraping. Each component can observe the same request or business event. If two code paths record a single execution, or the same metric reaches the backend through two routes, dashboards can display double request counts, duplicated latencies, or skewed error rates.

Double counting does not happen only when two instruments share the same name. A single quantity can be represented by two different metric names, two different instrumentation scopes, or two export paths. Conversely, two instruments with the same name are not necessarily duplicates if they describe two independent sources. Always identify the exact quantity, recording source, and transport path before deciding to drop data.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, a core principle is that every logical measurement needs a clear owner and authoritative data source. Instrumentation layers may contribute complementary signals, but should not increment separate counters for the exact same single event.

## 1. Three Common Forms of Double Counting

| Form | What happens | Example |
|---|---|---|
| Duplicate measurement | Two code paths record the same event | Agent records HTTP request, and manual code also increments a counter for that same request |
| Duplicate export/ingestion path | The same metric stream reaches the same backend via multiple routes | Application sends OTLP to Collector while Prometheus scrapes an endpoint exposing the same data, both writing to the same backend |
| Semantic overlap across metrics | Two differently named or scoped metrics represent the same quantity | `http.server.request.duration` and a custom Micrometer histogram both measure duration of the same request |

These three forms require different fixes. Duplicate measurements must be fixed at the recording site. Duplicate export paths must be fixed in topology or ingestion configuration. Semantic overlap requires unifying the metric contract and updating dashboards/queries to use a single canonical source.

## 2. Defining What Counts as the Same Quantity

Before comparing metric names, write down the exact measurement definition:

- **Event or state:** request started, request completed, order created, active request count, or processing duration.
- **Scope:** a single HTTP call, a business operation, a dependency attempt, or an end-to-end request.
- **Unit:** seconds, bytes, requests, orders, or another appropriate unit.
- **Recording rule:** when is it recorded once, whether retries count, and whether canceled requests count.
- **Analysis dimensions:** route, method, outcome, provider, or other small-domain attributes.

For example, `http.server.request.duration` and `app.checkout.duration` may both use seconds without necessarily overlapping. The first measures HTTP request duration at the server boundary; the second may measure only checkout business logic, excluding authentication or serialization. Treat them as duplicates only if their scope and recording rules genuinely match.

## 3. Metric Streams Have More Metadata Than Just a Name

In OpenTelemetry, a metric stream is described by Resource, instrumentation scope, and the metric descriptor/metadata, plus data point attributes. Thus, looking at metric name alone is insufficient to identify the source.

| Component | What to compare | Question |
|---|---|---|
| Resource | `service.name`, version, environment, instance | Do both streams come from the same service or same instance? |
| Instrumentation scope | Scope name and version | Which library or instrumentation created the metric? |
| Metric descriptor | Name, type, unit, description, temporality | Do both metrics share the same semantics and aggregation? |
| Data point attributes | Route, method, outcome, provider | Do both streams share the same dimension set? |
| Export path | Reader, exporter, Collector, scrape target | Is the same data sent to the backend twice? |

Two instruments with the same name but different scopes produce separate streams. The backend may preserve scope as metadata, convert it into a label, or discard part of the metadata during storage. If a query sums across all series without distinguishing sources, two semantically identical streams will be double-counted.

Conversely, two instruments with the same scope and descriptor can be treated by the SDK as the same metric stream. If two code paths both call `add(1)` for the same event, the SDK aggregates both measurements; it cannot tell that one request was recorded twice.

## 4. Choosing One Canonical Source per Measurement

Every critical metric should have a designated owner. The owner decides the instrument, semantics, attributes, and export path. Other components can consume that data or contribute different metrics at different boundaries.

Example ownership assignment:

| Quantity | Authoritative source | Role of other components |
|---|---|---|
| HTTP server request count/duration | Selected HTTP server instrumentation | Business code does not re-record the same request count/duration |
| Successfully created orders | Business instrument in `OrderMetrics` | Agent records only HTTP/DB spans and technical metrics |
| In-flight requests | Single instrument at request lifecycle boundary | Do not also run another Gauge reading the same counter if dashboards sum both |
| Queue depth | One queue-reading callback or equivalent runtime metric | Do not add a second gauge for the same queue |
| Database client duration | Selected JDBC/R2DBC instrumentation | Repository code does not record duplicate call duration metrics |

For each quantity, document: canonical metric name, instrument type, unit, scope owner, attributes, aggregation, export destination, and consuming dashboards. When migrating authoritative sources, migrate dashboards and alerts in a controlled manner.

## 5. Overlap Between Java Agent, Micrometer, and Manual Code

In Spring Boot, multiple layers can observe the same activity:

- OpenTelemetry Java Agent can auto-instrument HTTP server/client, JDBC, and supported libraries.
- Spring Boot Actuator/Micrometer can generate metrics for HTTP, JVM, datasources, and application components.
- Manual code can create `Counter` or `Histogram` via the OpenTelemetry API.
- Micrometer registries or OpenTelemetry exporters can transmit metrics along different paths.

Not all of these components automatically produce duplicate data. Duplication occurs only when they measure the same quantity with matching scope and recording rules, or when the same stream enters the backend multiple times. Inspect actual emitted metrics and active instrumentation configs before disabling any component.

For example, if HTTP server instrumentation already emits request duration, adding a manual histogram wrapping the entire HTTP request creates a redundant measurement. If a manual histogram measures only business logic inside the handler, it can be a useful complementary metric because the scope differs.

## 6. Distinguishing Technical Metrics from Business Metrics

One way to reduce overlap is setting clear measurement boundaries:

- Technical metrics describe HTTP server, HTTP client, database, JVM, thread pools, or queues.
- Business metrics describe orders created, payments accepted, inventory reserved, or transactions declined.

Example:

| Metric | Scope | Can coexist? |
|---|---|---|
| `http.server.request.duration` | Time from HTTP request receipt to completion | Yes |
| `app.checkout.processing.duration` | Time spent in checkout business logic | Yes, if boundaries are clearly distinct |
| `app.orders.created` | Count of successfully created orders | Yes, a different business event |
| `app.http.requests.total.manual` | Re-counts all HTTP requests like the server metric | Usually unnecessary, risks duplication |

Metric names should reflect scope. Never rename a duplicate metric to hide overlap; decide first whether both measurements are needed at all.

## 7. A Business Event Must Be Recorded Only Once

Suppose both a service and an event listener increment `app.orders.created` when an order is saved. If a single order triggers both paths, the counter increments twice.

Anti-pattern example:

```java
public Order createOrder(CreateOrderCommand command) {
    Order order = repository.save(Order.from(command));
    orderMetrics.recordCreated(command.channel());
    eventPublisher.publishEvent(new OrderCreated(order.id()));
    return order;
}

@EventListener
public void onOrderCreated(OrderCreated event) {
    // Do not increment app.orders.created again if the service already recorded the same event.
    orderMetrics.recordCreated("event-listener");
}
```

In this example, the listener should increment a counter only if it represents a distinct quantity—such as events processed—with its own name and semantics. If the goal is created orders, choose one single recording point.

Single-recording pattern at business outcome confirmation:

```java
public Order createOrder(CreateOrderCommand command) {
    Order order = repository.save(Order.from(command));
    orderMetrics.recordCreated(command.channel());
    eventPublisher.publishEvent(new OrderCreated(order.id()));
    return order;
}
```

If the metric must reflect durably committed events after a transaction, record at the commit confirmation boundary or event handler matching the chosen semantics. Do not increment a counter before commit and leave it counted if the transaction rolls back. With outboxes or message redelivery, clarify whether you are counting events created, events published, or events handled successfully; these are three distinct quantities.

## 8. Do Not Confuse Retries with Double Counting

A request may make multiple attempts to a dependency. If a metric counts dependency call attempts, every attempt should be counted. If a metric counts completed business operations, record only once for the final outcome.

| Metric | Recording rule when retrying 3 times then succeeding |
|---|---|
| `app.inventory.attempts` | Increment 3 times |
| `app.inventory.failures` | Increment per failed attempt if counting dependency errors |
| `app.orders.created` | Increment once when the order is successfully created |
| `app.checkout.operations.completed` | Increment once when the end-to-end operation finishes |

If the same counter is incremented inside a retry loop and at the business layer, check whether the two sites represent different quantities. If they share the same name and meaning, it is double counting.

## 9. Duplicate Export Paths: OTLP and Prometheus Scrape

A metric can leave an application in more than one way. For instance, an application exposes a metrics endpoint for Prometheus scraping while simultaneously sending OTLP metrics to the Collector. If both paths write the same data into one backend or unified query engine, data can be duplicated.

```mermaid
flowchart TD
    A[Spring Boot metric source] --> B[OpenTelemetry SDK]
    B --> C[OTLP exporter]
    C --> D[Collector]
    D --> E[Metrics backend]
    A --> F[Prometheus endpoint]
    F --> G[Prometheus scrape]
    G --> E
```

Two export paths are not wrong if they serve two separate backends or purposes. The problem arises when both paths ingest the same quantity into the same storage or query scope without distinguishing rules.

Pick one primary path per backend. If both OTLP and Prometheus are required, document which backend receives which path and whether data is merged. Avoid scraping an endpoint while also pushing OTLP and feeding both into the same namespace without checking for duplicate series.

## 10. Multiple MeterProviders or Readers Do Not Auto-Deduplicate

`MeterProvider` manages meter creation and metric pipelines. If an application manually creates two independent providers, each provider can produce separate metric streams. If the same event is recorded to instruments on both providers and both export to the same backend, the backend receives two measurements.

Similarly, one SDK can have multiple MetricReaders/exporters to send the same metric to multiple destinations. This is valid when destinations are independent. If two readers or two Collector routes feed the same backend, prevent duplicate ingestion.

Within a Spring Boot process, manage the provider via one clear configuration and share `OpenTelemetry`/`Meter` through dependency injection. Never create a new provider inside each bean or per request. If multiple backends are needed, configure deliberate fan-out in the Collector or exporter topology while ensuring each backend receives only one copy of a stream.

## 11. Inspecting Metric Sources in OTLP/Backend

When spotting doubled numbers, compare metadata rather than staring only at charts:

1. Locate the metric name and unit in the backend.
2. Compare Resource attributes such as `service.name`, `service.instance.id`, `deployment.environment.name`.
3. Compare instrumentation scope name/version.
4. Compare metric type, temporality, aggregation, and data point attributes.
5. Check whether the two series share identical timestamps and values or merely similar semantics.
6. Trace each series back to its instrumentation source and export path.
7. Verify whether the query sums both technical metrics and overlapping business metrics.

For example, two streams with the same metric name but different scopes suggest two libraries emitting data. Two streams with different Resources may simply be two valid instances; never delete one solely because metric names match. Determine whether they are duplicates of the same process or two genuinely separate sources.

## 12. Using View to Drop Duplicate Instruments in the SDK

Once a legacy instrument is confirmed redundant, you can use a View with `drop()` aggregation to prevent that stream from being exported. This is an SDK-level guardrail; it does not fix source code still recording measurements or another metric representing the same quantity.

Example dropping a specifically named legacy metric:

```java
import io.opentelemetry.sdk.metrics.InstrumentSelector;
import io.opentelemetry.sdk.metrics.View;
import io.opentelemetry.sdk.metrics.Aggregation;

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
        .registerView(
                InstrumentSelector.builder()
                        .setName("app.http.requests.total.legacy")
                        .build(),
                View.builder()
                        .setAggregation(Aggregation.drop())
                        .build())
        .registerMetricReader(metricReader)
        .build();
```

Register the View before building the provider. The selector in this example uses the legacy metric name; in systems with multiple scopes, narrow the selector by meter name/version if supported by your SDK API. Drop only the stream confirmed redundant; do not drop a canonical metric simply because another valid source shares the name.

## 13. Using Collector Filters as an Extra Safeguard

The Collector can filter metrics by name or attributes before exporting. This is a pipeline-level safeguard when legacy applications cannot be modified immediately. Example Filter Processor configuration using OTTL to drop a legacy metric:

```yaml
processors:
  filter/drop_legacy_duplicate:
    error_mode: ignore
    metrics:
      metric:
        - 'name == "app.http.requests.total.legacy"'

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [filter/drop_legacy_duplicate, batch]
      exporters: [otlp]
```

Processor names, OTTL syntax, and filtering capabilities depend on Collector version and distribution. Validate configuration against the actual binary before deploying. If multiple sources emit the same metric name and only one should be dropped, filtering by metric name alone can accidentally drop the valid source; use routing or conditions on Resource/scope/attributes if supported by your processor and version.

Collector filtering should serve as a temporary safeguard or migration aid. Long-term, fix the emitting source and topology so each quantity has one canonical path.

## 14. Do Not Use Queries to Mask Source Bugs

You can edit a dashboard to select only one scope or one label, but that is merely a presentation-layer workaround. If data is still emitted twice, other alerts, dashboards, or downstream systems can still double-count.

Query-level filtering is useful during migrations when keeping both sources temporarily for comparison. Once migration completes, remove the legacy source and simplify queries. Never run `sum` across all series unless they are proven to be independent partitions of the same quantity.

## 15. Designing Dashboards and Queries Without Double Counting

Before aggregating, identify which metric is canonical. For example, if `http.server.request.duration` is the standard HTTP server metric, latency dashboards should not also add a custom histogram measuring the entire request. If a custom metric measures only business logic, display it separately or name/label it clearly to reflect scope.

For Prometheus-style queries, general principles:

- Pick one canonical metric name per measurement.
- If multiple sources must coexist, distinguish them via stable labels such as service, scope, or source.
- Never `sum` series with identical meaning if they are duplicates of the same event.
- If a metric is sharded by instance, you may aggregate across instances once you verify each instance measures its own portion of traffic.
- When comparing two sources during migration, plot them as two separate lines instead of summing them immediately.

Conceptual example: `sum(rate(app.orders.created[5m]))` is valid only when every selected series represents independent partitions/instances and no two instrumentations record the same order. If the same event is recorded twice per instance, the aggregation still doubles the result.

## 16. Testing to Catch Double Counting

Create a test with a known number of events and assert the measurement total:

1. Initialize a `MeterProvider` and an in-memory metric reader.
2. Invoke a business operation creating exactly one order.
3. Assert counter `app.orders.created` increases by exactly one.
4. Trigger event listeners, retries, or callbacks as in production and confirm they do not re-record the same metric.
5. If both Micrometer and OpenTelemetry are present, inspect output from each registry and identify metrics with matching semantics.
6. Inspect OTLP output at the Collector to verify only one canonical route reaches the backend.
7. Test dashboard queries across multiple Resources/scopes to ensure copies are not summed together.

For export paths, send a metric with a fixed value through OTLP and a scrape endpoint in a test environment, then check how many series the backend receives and which sources produced them. Tests should reflect actual deployment topology, because duplication may occur only where two routes converge at the backend.

## 17. Diagnostic Matrix

| Symptom | Possible cause | How to verify | Resolution |
|---|---|---|---|
| Counter doubles after enabling Agent | Agent and manual code record the same request/event | Compare scope, metric name, and call sites | Keep one recording source |
| Numbers jump after enabling Prometheus scrape | OTLP and scrape both ingest into the same backend | Check scrape targets and Collector exporters | Choose one route per backend or separate namespaces |
| Two metric names measure the same latency | Micrometer and custom OTel metric share the same scope | Compare units, boundaries, scope, and attributes | Choose canonical metric; keep the other only if scope differs |
| Same name, different scopes | Two libraries emit similar instruments | Inspect scope name/version and code source | Assign owner; drop legacy if truly redundant |
| Wrong count after retries | Operation counter incremented per attempt | Check `add()` placement inside retry loop | Separate attempt counter and operation counter |
| Count inflates after event redelivery | Listener re-records the same event multiple times | Check delivery semantics and idempotency keys | Define metric per event attempt or business commit |
| Total dashboard exceeds sum of individual services | Query sums technical and business metrics or copies | Check labels/scopes and aggregation | Aggregate only independent partitions |

## 18. Workflow for Removing Duplicate Measurement Sources

1. Pick one quantity and write down its semantics, scope, unit, and recording timing.
2. Inventory instrumentation sources emitting that metric: Agent, Micrometer, custom SDK, runtime exporter, or scrape.
3. Use Resource, scope, descriptor, and export topology to map corresponding streams.
4. Choose one canonical metric/stream and a single responsible owner.
5. Fix call sites or disable the redundant instrumentation; keep metrics with distinct scopes.
6. If immediate code changes are not possible, apply a narrowly scoped View drop or Collector filter as a temporary guardrail.
7. Update dashboards, alerts, and recording rules to use the canonical source.
8. Run tests for a single event, multiple requests, retries, rollbacks, and event redelivery.
9. Verify backend values after changes to confirm counts and latencies are accurate.
10. Remove temporary filters once the legacy source is retired.

In `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, avoiding double counting starts by defining clearly where and by which component each quantity is measured. Instruments record measurements once; the SDK builds streams; reader/exporter transmit along a single deliberate path; Collector and backend never ingest duplicate copies of the same stream. By properly distinguishing duplicate measurements, duplicate export paths, and semantically overlapping metrics, dashboards accurately reflect traffic and business outcomes of Java/Spring Boot applications.
