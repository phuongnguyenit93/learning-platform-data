# Documenting metric names and primary tags
## 1. Goal

A Spring Boot modular monolith application can have application modules such as `orders`, `inventory`, and `payments`. Each module publishes events, handles requests, or runs background tasks. Micrometer and Spring Modulith record these activities as metrics. As the number of meters grows, operations teams need to know what each metric measures, where it originates, and which dimensions can be used to slice it.

**Documenting metric names and primary tags** means recording the metric contract: name, meaning, data type, unit, source, key classification dimensions, cardinality bounds, and usage. This contract ensures developers, platform engineers, and on-call operators share the same understanding of monitoring data.

This lesson belongs to the **Operations Documentation** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** course. The course uses Spring Modulith to generate application module boundary documentation and observe interactions across parts of a Spring Boot application via module graphs, Actuator, event metrics, tracing, and context propagation.

After this lesson, you will be able to:

1. Write meaningful and stable metric names.
2. Distinguish metric name, meter type, unit, tag key, tag value, and scrape label.
3. Identify primary tags for module and event metrics.
4. Read Spring Modulith's two families of event publication counters.
5. Create a metric catalog and manage schema changes.
6. Distinguish Micrometer names from normalized Prometheus names.
7. Evaluate cardinality before adding a new tag.
8. Use Actuator to verify actual meter names and tag values.

> **Scope:** Examples use Spring Modulith 2.2, Spring Boot 4.2, Micrometer, and Prometheus. Metric names in the backend can vary depending on registry/naming conventions; always verify your application's scrape output.

## 2. What does a metric contract include?

### 2.1. Metric name and meaning

The metric name is the identifier of a meter. A good name lets readers understand the measurement even before looking at tags.

| Metric name | What can be understood? | Notes |
| --- | --- | --- |
| `orders.created` | Number of orders created | Needs exact documentation of when it increments |
| `http.server.requests` | Server-side HTTP requests | Common name in Spring Boot |
| `payment.failure.count` | Number of failures | The `.count` suffix may be redundant if the meter is already a Counter |
| `value` | Unclear quantity | Name is too generic |
| `orders.processing.duration` | Order processing duration | Must record unit and meter type |

A metric name does not replace a description. For example, `orders.created` might increment when an entity is saved, when a transaction commits, or when a domain event is published. These three moments have different business meanings. The catalog must document the exact measurement point.

### 2.2. Meter type and unit

| Type | Used to measure | How to read |
| --- | --- | --- |
| Counter | How many times something happened | Cumulative value, typically monotonically increasing |
| Gauge | Current value at a point in time | Can go up or down |
| Timer | Execution count and duration distribution | Count, total time, histogram/percentiles depending on registry |
| DistributionSummary | Distribution of non-duration values | Count, total amount, and distribution |
| LongTaskTimer | Duration of currently in-progress tasks | Tracks long-running unfinished tasks |

A Counter is not a Gauge. Do not create a Counter to represent the number of pending orders because that value decreases when processing finishes. That case requires a Gauge or a current-state measurement.

The unit specifies what unit the value is measured in: seconds, bytes, ratio, publications, or connections. For Prometheus, use base units such as seconds and bytes. Do not mix milliseconds and seconds in the same metric.
### 2.3. Tag key and tag value

Tags are key-value pairs that add context to the same metric:

```text
orders.created{
  module.identifier="orders",
  channel="web",
  environment="staging"
}
```

- Metric name `orders.created` states that it measures the number of orders created.
- `module.identifier=orders` identifies the relevant module.
- `channel=web` indicates the sales channel.
- `environment=staging` indicates the environment.

The metric name is the quantity; tags are the dimensions for analyzing that quantity. When comparing sales channels, group by `channel`. When filtering by environment, select `environment`.

### 2.4. Primary tags and common tags

**Primary tags** are the tag keys that dashboards, alerts, and queries commonly use to group or filter a metric. For example, for event publication:

- `module.event.type`: type of the published event.
- `module.identifier`: technical identifier of the module publishing the event.
- `module.name`: display name of the module.

**Common tags** are attached to all meters to describe the runtime environment. Example:

```yaml
management:
  metrics:
    tags:
      application: shop-service
      environment: staging
      region: ap-southeast-1
```

Only choose common tags that truly apply across the board. Do not add `module.identifier` as a common tag if a meter in the same registry can represent multiple modules and already carries its own module tag.

### 2.5. Meter tags vs. scrape target labels

Prometheus can add labels such as `job` and `instance` when scraping a target. These are not necessarily tags created in Micrometer.

```text
module_events_published_total{
  module_event_type="OrderPlaced",
  module_identifier="orders",
  module_name="Orders",
  job="shop-service",
  instance="10.0.2.14:8080"
}
```

In the catalog, clearly record the source:

- `module_event_type`, `module_identifier`, `module_name`: tags from the meter.
- `job`, `instance`: labels added by scrape/service discovery configuration.

If `environment` is already present in scrape target labels, avoid adding a common tag with the same name from a different source and with different values.

### 2.6. Fields of a metric catalog

| Field | Content to record |
| --- | --- |
| Metric name | Original meter name in Micrometer |
| Backend name | Name after registry normalization, if any |
| Description | What the metric measures and when it increments/changes |
| Type / Unit | Counter, Gauge, Timer... and unit |
| Source | Spring Boot, Spring Modulith, or application code |
| Owner | Responsible team/module |
| Primary tags | Key tag names, meanings, and value sets |
| Other labels | Common tags and labels added by scrape targets |
| Cardinality | Expected values and growth risk |
| Dashboard / Alert | Panels, queries, and alert conditions |
| Lifecycle | Recording point and restart behavior |
| Change policy | Rules when changing names, tags, or semantics |
## 3. Rules for naming metrics and tags

### 3.1. Use consistent conventions

Micrometer recommends lowercase dot notation for meter names:

```java
registry.counter("orders.created");
registry.timer("orders.processing");
registry.gauge("inventory.items.available", inventory, Inventory::availableItems);
```

Words are separated by dots. The registry's naming convention converts this name into a format suitable for the backend.

| Backend | Illustrative name |
| --- | --- |
| Micrometer | `http.server.requests` |
| Prometheus | `http_server_requests_duration_seconds` |
| Graphite | `http.server.requests` |

Do not record only the Prometheus name in the catalog if code creates the meter with a different Micrometer name. Store both the original name and the backend name when supporting multiple registries.

### 3.2. One metric measures one quantity

Do not mix unrelated quantities into a single meter:

```java
// Not recommended: metric is unclear about which activity it counts.
registry.counter("shop.activity");

// Recommended: each meter has a single clear meaning.
registry.counter("orders.created");
registry.counter("payments.authorized");
registry.counter("database.calls");
```

When measurements of the same quantity only differ by a classification dimension, use a single metric with tags. For example, a `http.responses` counter with a `status` tag instead of manually creating multiple names like `http.responses.200` and `http.responses.500`.

### 3.3. Do not embed dynamic tag values in the name

Do not create a new name for each order or event instance:

```java
// Not recommended: meter name changes with every order.
registry.counter("orders." + orderId + ".created");

// Recommended: stable meter, tag has a bounded set of values.
registry.counter("orders.created", "channel", channel.name());
```

Spring Modulith has one framework-defined special case: per-event counters whose names include the module identifier and simple event type name. That is a library convention; do not use it as a reason to construct custom metric names from arbitrary runtime values.

### 3.4. Units and suffixes by backend convention

Prometheus recommends metric names reflect base units and counter type where appropriate:

- Duration: `_seconds` suffix.
- Size/capacity: `_bytes` suffix.
- Cumulative counter: `_total` suffix.

Micrometer keeps the meter name in dot notation and the registry translates it to the backend's naming convention. For example, Counter `module.events.published` may be rendered by the Prometheus exporter as `module_events_published_total`. Inspect the actual scrape output before documenting the backend name.

### 3.5. Cardinality must be bounded

Each unique combination of metric name and tag key-values creates a separate time series. If a metric has 8 modules, 12 event types, 3 environments, 4 regions, and 6 instances, the maximum number of combinations is:

```text
8 × 12 × 3 × 4 × 6 = 6,912 time series
```

Do not put values that are nearly unique per request/event into metric tags:

- `user.id`, `customer.id`, `order.id`.
- `request.id`, `trace.id`, `span.id`.
- Email addresses, phone numbers, session IDs.
- Exact timestamps.
- Raw URLs containing path variables like `/orders/12345`.
- Exception messages, event UUIDs, or idempotency keys.

For HTTP URIs, use the route template `/orders/{id}` instead of the actual URL `/orders/12345`. For exceptions, use the class or a stable error category instead of a message containing dynamic data.

Cardinality depends on the combination of tags, not each tag individually. Estimate the series count before adding a new dimension. Use logs/traces to look up individual transactions; use metrics to analyze counts, rates, and trends.
## 4. Spring Modulith's metric catalog

### 4.1. Two families of event publication metrics

Spring Modulith 2.2 provides two metric counters for published domain events:

| Metric name in Micrometer | Meaning | Primary tags |
| --- | --- | --- |
| `module.events.published` | Aggregate counter for all event publications | `module.event.type`, `module.identifier`, `module.name` |
| `module.events.published.<moduleIdentifier>.<simpleEventTypeName>` | Individual counter for a specific event type in a module | `module.identifier`, `module.name` |

The aggregate metric is suited for dashboards that group by event type. The event type is represented by the `module.event.type` tag.

The per-event-type metric embeds the module identifier and simple event type name into the **metric name**. It can be enriched with domain-specific tags using `ModulithEventMetricsCustomizer`.

### 4.2. Meaning of primary tags

| Tag key | Meaning | Example | Usage |
| --- | --- | --- | --- |
| `module.event.type` | Type of the published event | `OrderPlaced` | Group/filter by event type on the aggregate metric |
| `module.identifier` | Technical identifier of the module | `orders` | Filter or group by module |
| `module.name` | Display name of the module | `Orders` | Show human-readable name in dashboards |

`module.identifier` is generally the stable choice for technical queries. `module.name` is helpful for dashboard readers. If the display name changes, check whether dashboards use it as a label selector.

### 4.3. Aggregate and individual metrics do not share the same tag set

The aggregate metric has the `module.event.type` tag. Individual metrics place the event type in the meter name and have default tags consisting only of `module.identifier` and `module.name`.

Do not document in the catalog that individual metrics have a built-in `module.event.type` tag unless the application explicitly adds that tag. This is a critical distinction when creating Grafana variables or PromQL groupings.

### 4.4. Do not sum both metric families for a total

A single event publication can be reflected in both the aggregate counter and its corresponding individual counter. Summing both families will double-count on dashboards.

Choose one metric family as the source for each measurement:

- Overall event dashboard by type: use `module.events.published`.
- Per-event/module drill-down counter: use the individual meter.
- Do not sum both sources into a single “total publications” figure.

### 4.5. Publication is not listener completion

The `module.events.published` metric counts event publications. It does not prove that listeners ran successfully or that the transaction committed.

If you need to record listener completion/failure, use the Event Publication Registry or a separate business metric with its own semantics. Metric documentation must state clearly whether the metric measures at publication time or upon processing completion.

### 4.6. Example metric catalog entry

| Field | Aggregate metric |
| --- | --- |
| Metric name | `module.events.published` |
| Backend name | e.g., `module_events_published_total`, verify per registry |
| Type | Counter |
| Unit | Publications (count) |
| Description | Total number of domain event publications in the application |
| Source | Spring Modulith observability |
| Primary tags | `module.event.type`, `module.identifier`, `module.name` |
| Cardinality | Bounded by the defined set of modules and event types |
| Aggregation | Sum; rate/increase over time |
| Owner | Team owning application modules and observability |
| Semantic boundary | Publication count; not listener success |
## 5. Customizing tags for individual event metrics

### 5.1. When is a custom tag needed?

An event may carry a domain attribute useful for analysis, such as channel `web`, `store`, or `partner`. If the value set is small and operationally meaningful, you can add a tag to the per-event-type counter.

Example:

```java
public enum SalesChannel {
    WEB,
    STORE,
    PARTNER
}

@Configuration(proxyBeanMethods = false)
class ModulithMetricsConfiguration {

    @Bean
    ModulithEventMetricsCustomizer eventMetricsCustomizer() {
        return metrics -> metrics.customize(
            OrderPlaced.class,
            (event, meter) -> meter.tags(
                "sales.channel",
                event.channel().name().toLowerCase()
            )
        );
    }
}
```

This example uses a Spring Modulith extension point. The project needs to declare the observability API dependency at compile scope when writing a customizer, per the documentation for the version in use.

### 5.2. Choose tags with a bounded value set

`sales.channel` has three defined values: `web`, `store`, and `partner`. Dashboards can group by channel while keeping the series count under control.

Do not substitute `orderNumber` or `customerId`. These values are nearly unique per event and can cause cardinality to grow with transaction volume.

### 5.3. Customizer applies to individual metrics

Spring Modulith allows adding domain-specific tags to **individual event metrics**. Do not assume custom tags are automatically added to the aggregate `module.events.published` metric.

If a dashboard needs that dimension on the aggregate metric, verify API/convention support in your version and design specifically for it; do not document that all metric families automatically carry the tag.

## 6. Exploring metrics in Spring Boot

### 6.1. Observability dependencies

The Spring Modulith Insight starter provides actuator and observability support:

```groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

Use compatible Spring Boot BOM and Spring Modulith BOM versions. The Prometheus registry is a separate component for exporting metrics to Prometheus. The Insight starter does not replace all dependencies for connecting to a monitoring backend.

### 6.2. Exposing the metrics endpoint

Local/staging example:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus,modulith"
```

- `/actuator/metrics`: discover meter names and drill down by tags.
- `/actuator/prometheus`: scrape format for Prometheus.
- `/actuator/modulith`: module structural information if actuator support is enabled.

Metrics endpoints are not exposed by default in all configurations. Only expose required endpoints and protect them with network policies/Spring Security.

### 6.3. Listing meter names

Call:

```bash
curl -s http://localhost:8080/actuator/metrics
curl -s http://localhost:8080/actuator/metrics/module.events.published
```

Illustrative response:

```json
{
  "name": "module.events.published",
  "measurements": [
    {
      "statistic": "COUNT",
      "value": 1250.0
    }
  ],
  "availableTags": [
    {
      "tag": "module.event.type",
      "values": ["OrderPlaced", "StockReserved"]
    },
    {
      "tag": "module.identifier",
      "values": ["orders", "inventory"]
    },
    {
      "tag": "module.name",
      "values": ["Orders", "Inventory"]
    }
  ]
}
```

This is an illustrative output. Tag values only appear once the corresponding meter has been registered at runtime.

### 6.4. Drilling down by primary tags

Filter by event type:

```bash
curl -s "http://localhost:8080/actuator/metrics/module.events.published?tag=module.event.type:OrderPlaced"
```

Filter by event type and module:

```bash
curl -s "http://localhost:8080/actuator/metrics/module.events.published?tag=module.event.type:OrderPlaced&tag=module.identifier:orders"
```

The Actuator selector uses the **original meter name from code**. Do not substitute the normalized Prometheus name.

### 6.5. Inspecting Prometheus scrape output

Call:

```bash
curl -s http://localhost:8080/actuator/prometheus
```

Example output:

```text
# TYPE module_events_published_total counter
module_events_published_total{
  module_event_type="OrderPlaced",
  module_identifier="orders",
  module_name="Orders"
} 1250.0
```

The example above assumes common Prometheus naming conventions:

| Micrometer | Common Prometheus name |
| --- | --- |
| `module.events.published` | `module_events_published_total` |
| `module.event.type` | `module_event_type` |
| `module.identifier` | `module_identifier` |
| `module.name` | `module_name` |

Actual names depend on the registry/version. Use the scrape output as the source of truth before recording backend names in the catalog or writing PromQL.

### 6.6. Do not confuse meter names with Prometheus names

The Spring Boot metrics endpoint expects the meter name as defined in code, such as `module.events.published`. Prometheus may see the name converted to snake_case with a counter suffix such as `module_events_published_total`.

The catalog should include both fields if the operations team routinely uses both Actuator and Prometheus:

- `micrometerName`: original name for calling `/actuator/metrics`.
- `prometheusName`: actual name in scrape output.
## 7. Creating an application metric catalog

### 7.1. Catalog table template

| Metric name | Type / Unit | Description | Primary tags | Owner |
| --- | --- | --- | --- | --- |
| `module.events.published` | Counter / publications | Number of published events | event type, module identifier, module name | Modulith/platform |
| `orders.created` | Counter / orders | Number of orders created at the defined measurement point | channel, outcome | Orders |
| `payments.authorization.duration` | Timer / seconds | Payment authorization duration | provider, outcome | Payments |
| `inventory.items.available` | Gauge / items | Available item count at read time | warehouse, category | Inventory |

Application-defined example metrics must have their semantics and implementation verified before adding them to the real catalog.

### 7.2. YAML template for a documentation record

Example contents of a record in an internal catalog document:

```yaml
metric:
  micrometerName: orders.created
  prometheusName: orders_created_total
  type: counter
  unit: orders
  description: >
    Number of orders recorded after the order creation use case
    completes successfully.
  source:
    kind: application
    module: orders
    owner: orders-team
  primaryTags:
    - key: sales.channel
      description: Sales channel
      values: [web, store, partner]
    - key: outcome
      description: Use case outcome
      values: [success]
  commonTags: [application, environment, region]
  cardinality:
    expectedSeriesPerInstance: bounded
    forbiddenValues: [orderId, customerId, requestId]
  usage:
    dashboard: Orders overview
    alert: Orders creation rate anomaly
  lifecycle:
    incrementWhen: Order creation use case completes successfully
    reset: Process restart resets in-memory counter
  compatibility:
    changePolicy: Review dashboards and alerts before renaming
```

This is an illustrative documentation schema, not a configuration automatically read by Spring Boot. Teams can store the catalog in Markdown, YAML, a wiki, or existing docs systems; what matters is capturing all necessary fields.

### 7.3. Describing semantics accurately

Do not write generic descriptions like “Number of orders.” Specify clearly:

- When is an order counted?
- Are failed orders counted?
- Can retries increment the counter multiple times?
- Is the counter per-process or persisted?
- On restart, does the value reset?
- Across multiple instances, how is it aggregated?

For event publication metrics, the description must state clearly that it counts **event publications**, not successful listener executions.

### 7.4. Specifying owner and consumers

A metric has an owner responsible for defining semantics and schema changes. Consumers are dashboards, alerts, autoscalers, or runbooks using the metric.

If a metric is framework-generated, record the source as Spring Modulith/Spring Boot and designate the team responsible for operating the integration. If a metric is module-authored, the module owner holds primary responsibility.

## 8. Dashboards, alerts, and schema changes

### 8.1. Dashboards using the right primary tags

For the Spring Modulith aggregate metric, a dashboard can group by event type:

```promql
sum by (module_event_type) (
  rate(module_events_published_total[5m])
)
```

Group by module and event type:

```promql
sum by (module_identifier, module_event_type) (
  rate(module_events_published_total[5m])
)
```

Queries assume the scrape output uses the names/labels shown in the example. If the backend uses different names, adjust according to the actual scrape output.

### 8.2. Counters must be read via delta/rate

A counter is a cumulative value. To view the number of events over an interval:

```promql
sum by (module_event_type) (
  increase(module_events_published_total[1h])
)
```

To view the rate of increase:

```promql
sum by (module_event_type) (
  rate(module_events_published_total[5m])
)
```

Do not treat a raw counter value as a rate. When multiple instances run in parallel, apply `rate`/`increase` per series first before summing so counter resets are handled properly.

### 8.3. Alerts require clear semantics and expectations

A metric-based alert must specify the condition, time window, event type/module, severity, `No data` handling, recipients, and recommended action.

For example, alerting when `OrderPlaced` is not published for 15 minutes only makes sense if business traffic expects that event to occur in every such window. For scheduled events, use schedule-aware conditions or separate alerts.

### 8.4. Managing metric schema changes

Renaming a metric can cause dashboards/alerts to report `No data`. Before renaming:

1. Find all dashboards, alerts, recording rules, and runbooks using the old name.
2. Determine the cutover window.
3. Consider publishing the new metric in parallel during a compatibility period.
4. Update consumers and verify in staging.
5. Record the deprecation/retirement date of the old metric in the catalog.
6. Remove the old metric only after all consumers have migrated.

Changing a tag key is also a schema change. For example, changing `module` to `module.identifier` breaks old query selectors. Update the catalog, dashboard variables, alert labels, and docs together.

Changing semantics while keeping the same name is also a breaking change. Dashboards still receive data, but its meaning has shifted. Update the description, catalog, dashboards/alerts, and consider a new metric name to avoid merging two periods with incompatible meanings.
## 9. Metric catalog quality checks

### 9.1. Per-metric checklist

- [ ] Metric name is stable and meaningful.
- [ ] Description states exact measurement point and semantics.
- [ ] Meter type matches the measured quantity.
- [ ] Unit is clearly documented and consistent.
- [ ] Primary tags follow consistent key/value conventions.
- [ ] Tag values are bounded and normalized.
- [ ] No unique IDs or sensitive data in tags.
- [ ] Common tags do not duplicate or conflict with primary tags.
- [ ] Owner and consumers are clearly recorded.
- [ ] Dashboard/alert queries are listed.
- [ ] Backend name has been verified against scrape output.
- [ ] Change policy exists for name/tag/semantics updates.

### 9.2. Direct verification in Actuator

1. Open `/actuator/metrics`.
2. Confirm the original meter name appears.
3. Open the specific meter.
4. Cross-check `availableTags` against the catalog.
5. Filter by each primary tag.
6. Verify the measurement and type match the semantics.
7. Cross-check Prometheus scrape output if the backend is Prometheus.

The Actuator metrics endpoint is a diagnostic tool. It does not replace a monitoring backend with historical retention and dashboards.

### 9.3. Pre-merge cardinality check

For every new tag, list the valid value set, estimate total tag combinations, check whether values grow per request/event/user, verify the tag contains no PII/secrets, and evaluate whether logs/traces should be used instead of a metric dimension.

Micrometer includes a High Cardinality Tags Detector in supported versions, which can help detect meter names whose meter count grows abnormally. The detector is a diagnostic signal, not a substitute for bounded tag design.

## 10. Practical scenario: documenting event metrics

### 10.1. Context

A store application has three modules:

```text
orders
  - OrderPlaced
  - OrderCancelled
inventory
  - StockReserved
  - StockRejected
payments
  - PaymentAuthorized
  - PaymentDeclined
```

The operations team needs to document event metrics to build dashboards and investigate when an event type stops being published.

### 10.2. Documenting the aggregate metric in the catalog

```yaml
metric:
  micrometerName: module.events.published
  type: counter
  unit: publications
  description: >
    Number of times domain events are published by application modules.
  source:
    kind: spring-modulith
    owner: platform-observability
  primaryTags:
    - key: module.event.type
      values: [OrderPlaced, OrderCancelled, StockReserved, StockRejected, PaymentAuthorized, PaymentDeclined]
    - key: module.identifier
      values: [orders, inventory, payments]
    - key: module.name
      values: [Orders, Inventory, Payments]
  semantics:
    measures: event publication
    doesNotMeasure: [listener completion, transaction outcome]
  usage:
    dashboard: Event publications by type
    queries:
      - rate grouped by module.event.type
      - increase grouped by module.identifier
```

The event type values are a hypothetical set for the sample application. In a real application, obtain values from Actuator `availableTags` or Prometheus scrape output.

### 10.3. Documenting an individual counter in the catalog

The individual metric for the `OrderPlaced` event of the `orders` module has a meter name of the form:

```text
module.events.published.orders.OrderPlaced
```

Default primary tags:

```text
module.identifier="orders"
module.name="Orders"
```

If a customizer adds `sales.channel`, document that tag along with its list of valid values. Do not document `module.event.type` as a default tag on individual metrics.

### 10.4. Diagnosing a drop in event volume

When `OrderPlaced` drops to 0, the on-call engineer needs to check:

- Is the business flow still creating orders?
- Is the Prometheus target being scraped?
- Was the event type tag renamed after a deployment?
- Did the orders module change its event contract?
- Is the dashboard filtering on the wrong module/environment?
- Is a listener failing? If the question is about listener execution, inspect the publication registry/traces separately.

The metric catalog tells the on-call engineer which step the measurement reflects and where to investigate next.

## 11. Common errors and troubleshooting

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Dashboard cannot find metric after deploy | Metric name changed | Compare catalog and scrape output |
| Actuator query returns 404 | Used Prometheus name instead of Micrometer name | Use original dot-separated meter name |
| Aggregate metric lacks event type label | Looking at an individual counter | Check the right meter family |
| Tag values have inconsistent casing/formats | Enum/status not normalized | Normalize values before recording |
| Series count spikes suddenly | Tag contains ID, timestamp, or raw input | Remove dynamic tag; move data to logs/traces |
| Metric name has many variants | Embedded tag value into metric name | Use a stable meter name and tags |
| Two dashboards show different totals | Summed both aggregate and individual counters | Pick one metric family for the measurement |
| Dashboard still has data but meaning is wrong | Semantics changed while name stayed the same | Version schema, rename, or migrate |
| Module tag does not match module graph | Used display name as technical key or mapping bug | Check `module.identifier` and `module.name` |
| Alert does not fire after refactor | Alert selector still uses old tag value | Update dashboards/alerts alongside metric contract |
| Metric missing in Prometheus | Missing registry or endpoint not scraped | Check dependencies, exposure, and scrape target |
| Duplicate common tag | Added environment tag already present in scrape labels | Identify label source and keep one convention |

### 11.1. Diagnostic order

1. Confirm the original meter name via `/actuator/metrics`.
2. Inspect `availableTags` for tag keys and values.
3. Inspect scrape output for backend names and label mappings.
4. Compare with the metric catalog and deployed version.
5. Check query selectors in dashboards/alerts.
6. Evaluate cardinality if series counts grew.
7. Cross-check logs/traces/event publication registry when outcome details are needed.

Do not patch a dashboard by adding a fake tag if the meter source emits the wrong schema. Fix it at the meter definition or through intentional mapping.
## 12. Process for maintaining metric documentation

### When adding a new metric

- Identify the operational question to answer.
- Choose meter type and unit.
- Choose a stable metric name.
- Choose primary tags with a bounded value set.
- Identify owner and consumers.
- Estimate cardinality.
- Write the catalog entry before or alongside the code change.
- Add dashboards/alerts with clear semantics.
- Verify Actuator and scrape output.

### When adding a new tag

- Document why the dimension is needed and list allowed values.
- Estimate the resulting increase in time series.
- Verify the tag contains no IDs/PII/secrets.
- Verify the label key does not collide with common/scrape labels.
- Update the catalog, dashboard variables, and alert rules.
- Test in staging.

### When upgrading Spring Boot or Spring Modulith

- Check dependency management and registry versions.
- Review actual meter names and tags.
- Compare against the previous version's catalog.
- Verify Actuator selectors and Prometheus naming conventions.
- Run dashboard/alert smoke checks.
- Document breaking changes if any.

### When retiring a metric

- Find all consumers.
- Notify owners/dashboard maintainers.
- Migrate to the replacement metric.
- Set a sunset deadline and monitor usage of the old name.
- Remove the old catalog entry once migration is complete.

## 13. Misconceptions to avoid

1. **Metric name and tag are the same thing.** The name identifies the quantity; tags classify that quantity.
2. **Every tag is a primary tag.** Primary tags are chosen key dimensions; common tags and scrape labels come from other sources.
3. **Prometheus name is the name used in Actuator.** Actuator uses the original Micrometer name.
4. **Aggregate metric and individual metrics are independent measurements.** They can reflect the same publication in two ways; do not sum them blindly.
5. **Publication counter measures listener success.** It measures event publication.
6. **A tag with few values means the whole metric has low cardinality.** Cardinality is the number of combinations across all labels.
7. **Putting IDs in tags makes transactions easier to find.** Logs/traces are better suited for individual transactions.
8. **Changing display name does not affect dashboards.** If display name is used as a tag selector, queries can be affected.
9. **Keeping the metric name while changing semantics is safe.** Dashboards still have data, but the meaning has changed.
10. **The catalog only needs name and description.** It also needs type, unit, tags, source, owner, cardinality, and consumers.
11. **Common tags can be added freely.** Common tags apply to every meter and can cause duplicate dimensions.
12. **If a metric is in code, the backend definitely has it.** Registry, exporter, endpoint exposure, and scraping must all work.

## 14. Self-assessment questions

1. Which fields must a metric contract document?
2. How do metric name, meter type, unit, and tags differ?
3. Why should lowercase dot notation be used for Micrometer names?
4. When should you use one metric with tags instead of multiple metric names?
5. What are the three default primary tags of `module.events.published`?
6. Why do per-event individual metrics not have the `module.event.type` tag by default?
7. Why should you not sum the aggregate counter and individual counters?
8. Why does the event publication counter not confirm listener completion?
9. What different purposes do `module.identifier` and `module.name` serve?
10. Why should order IDs or trace IDs not be put into metric tags?
11. How do common tags differ from scrape target labels?
12. Why does Actuator use the original meter name while Prometheus may normalize the name?
13. When should `ModulithEventMetricsCustomizer` be used?
14. How do you determine whether a new tag increases cardinality excessively?
15. When renaming a tag key, which dashboards/alerts need to be updated?
16. Why should changing semantics be treated as a breaking change even if the metric name does not change?
17. How do you use Actuator `availableTags` to verify a metric catalog?
18. When event volume drops to 0, in what order should you check metric source, scraping, and business logic?

## 15. Official references

- [Spring Modulith 2.2 — Production-ready Features](https://docs.spring.io/spring-modulith/reference/2.2/production-ready.html): event publication counters, primary tags, individual event metrics, and `ModulithEventMetricsCustomizer`.
- [Spring Boot 4.2 — Metrics](https://docs.spring.io/spring-boot/4.2/reference/actuator/metrics.html): MeterRegistry, common tags, Actuator metrics endpoint, Prometheus registry, and naming.
- [Micrometer — Naming Meters](https://docs.micrometer.io/micrometer/reference/concepts/naming.html): lowercase dot notation, registry naming conventions, tag naming, and tag values.
- [Micrometer — High Cardinality Tags Detector](https://docs.micrometer.io/micrometer/reference/concepts/high-cardinality-tags-detector.html): detecting unbounded tag values and abnormal meter growth.
- [Prometheus — Metric and Label Naming](https://prometheus.io/docs/practices/naming/): metric prefixes, base units, suffixes, label dimensions, and cardinality.
- [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/): choosing metrics and using labels appropriately.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/4.2/reference/actuator/endpoints.html): exposing and securing Actuator endpoints.

> **Key takeaway:** A metric catalog is a contract between code and operators. Clearly document **metric name, type, unit, semantics, primary tags, source, owner, and cardinality**. With Spring Modulith, use `module.events.published` when slicing by `module.event.type`; understand that per-event counters embed the event type in the metric name and can receive custom tags. Verify names/tags via Actuator and scrape output, and update dashboards, alerts, and runbooks whenever the schema changes.
