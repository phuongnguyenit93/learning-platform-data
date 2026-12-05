# Domain Event Publication Count Dashboard

In a Spring Modulith application, domain events let application modules communicate without directly depending on the implementation of the publishing or receiving module. When the system runs, operations teams need to know **which events are being published, which modules emit the most events, and how traffic changes over time**. The domain event publication count dashboard answers those questions using Spring Modulith metrics and Prometheus/Grafana charts.

Spring Modulith provides the aggregated counter `module.events.published` for event publications tracked by instrumentation, along with per-event counters. The aggregated counter can be grouped by low-cardinality metadata such as module identifier, module name, and event type. This provides a foundation for building dashboards without manually counting every event in business code.

This lesson belongs to the **Dashboard** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. The module teaches how to use Spring Modulith to generate application module boundary documentation and observe interactions across parts of a Spring Boot application via the module graph, Actuator, event metrics, tracing, and context propagation. This lesson focuses on the publication count dashboard; listener processing status is a separate operational question.

> Examples are based on Spring Modulith 2.2, Micrometer, Spring Boot Actuator, Prometheus, and Grafana. Metric and label names after scraping may be normalized according to the registry's naming convention. Always inspect the application's `/actuator/prometheus` endpoint before copying PromQL verbatim.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the publication counter metrics provided by Spring Modulith.
2. Distinguish the aggregated counter from individual per-event-type counters.
3. Configure Spring Modulith Insight, Actuator, and the Prometheus registry.
4. Verify metrics and tags via `/actuator/metrics` and `/actuator/prometheus`.
5. Configure Prometheus to scrape the Spring Boot endpoint.
6. Build a Grafana dashboard showing total publications, publications by module, and publications by event type.
7. Use `rate()` and `increase()` properly with cumulative counters.
8. Aggregate data across multiple instances without double-counting metrics.
9. Avoid high cardinality when adding tags.
10. Distinguish publication counts from completed, failed, or retried listener executions.

## 2. What Questions Should the Dashboard Answer?

A good operational dashboard should help viewers answer concrete questions:

- Within the selected time range, how many events did the application publish?
- What is the current publication rate in events/second?
- At what pace are the `orders`, `payments`, and `inventory` modules emitting events?
- Which event type is published most frequently?
- Is any event type spiking anomalously compared to the baseline?
- Did a module stop emitting events while business operations are still taking place?
- When running multiple replicas, what is the total publication count across the entire service?

The dashboard **does not on its own answer** these questions:

- How many publications have listeners successfully processed?
- Which publications are `FAILED`, `PROCESSING`, or `ABANDONED`?
- What payload does a specific event contain?
- Which request published that event?
- Does the module have valid architectural dependencies?

Those questions require the Event Publication Registry, logs, tracing, or the module graph depending on the case.

## 3. Spring Modulith Publication Metrics

Spring Modulith registers metrics for domain event publications tracked by observability support. The Spring Modulith documentation describes two counter forms:

| Meter Name in Micrometer | Type | Meaning |
| --- | --- | --- |
| `module.events.published` | Aggregated counter | Total number of tracked event publications |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Individual counter | Number of publications of a specific event type within a module |

### 3.1. Aggregated Counter

`module.events.published` is the aggregated counter. The low-cardinality keys documented by Spring Modulith are:

| Key in Micrometer | Meaning | Example |
| --- | --- | --- |
| `module.event.type` | Type of event published | `OrderPlaced` |
| `module.identifier` | Technical identifier of the module | `orders` |
| `module.name` | Display name of the module | `Orders` |

With the aggregated counter, you can build a dashboard showing:

- Total event publications across the entire application.
- Publications by module.
- Publications by event type.
- Publications by module and event type pair.

### 3.2. Individual Per-Event-Type Counters

Spring Modulith also creates counters named according to the structure:

~~~text
module.events.published.<moduleIdentifier>.<simpleEventTypeName>
~~~

Illustrative examples:

~~~text
module.events.published.orders.OrderPlaced
module.events.published.orders.OrderCancelled
module.events.published.inventory.StockReserved
~~~

These individual counters carry the low-cardinality keys `module.identifier` and `module.name`. Domain-specific tags can be added to individual event counters using `ModulithEventMetricsCustomizer`.

### 3.3. Which Counter Should You Choose for the Dashboard?

**Prefer the aggregated counter** when you want a dashboard that filters flexibly by module/event type using Grafana variables. One metric name with multiple tag series makes dynamic querying straightforward.

Individual counters are useful when:

- You only need to monitor one critical event type.
- You want to add bounded business tags via a customizer.
- You want to query a known meter directly.

Do not sum both the aggregated counter and the individual counters in the same total panel. They are two representations of the same publication activity at different aggregation levels; summing both will **double-count**.

## 4. Preparing Spring Boot Actuator and Prometheus

### 4.1. Dependencies

With Spring Boot and Spring Modulith versions managed through a compatible BOM:

~~~gradle
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'

    // Actuator support and Spring Modulith observability.
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'

    // Prometheus MeterRegistry.
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
~~~

`spring-modulith-starter-insight` provides Spring Modulith's Actuator and observability support. The Prometheus registry is a separate dependency to export metrics in Prometheus format. If the project already includes Actuator or the insight starter via another dependency, avoid redundant declarations.

### 4.2. Exposing Required Endpoints

Example `application.yml` for a lab:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include:
          - health
          - metrics
          - prometheus
          - modulith
~~~

In production, only expose the endpoints monitoring actually needs. The `metrics` endpoint helps discover meters; the `prometheus` endpoint serves scraping; the `modulith` endpoint exposes module structure. Protect these endpoints with an appropriate management network and authorization.

### 4.3. Configuring the Service Name

~~~yaml
spring:
  application:
    name: shop-modulith
~~~

The service name helps Prometheus/Grafana distinguish targets when multiple applications exist. If scraping multiple environments, add an `environment` label from Prometheus configuration or service discovery; do not embed the environment into the metric name.

## 5. Verify Metrics Before Writing PromQL

Do not build a dashboard based on guessed metric names. Inspect the data the application actually exports.

### 5.1. Exploring with the Actuator Metrics Endpoint

Call:

~~~bash
curl -s http://localhost:8080/actuator/metrics
~~~

Look up the metric:

~~~bash
curl -s http://localhost:8080/actuator/metrics/module.events.published
~~~

An illustrative response:

~~~json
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
      "tag": "module.identifier",
      "values": ["orders", "payments", "inventory"]
    },
    {
      "tag": "module.name",
      "values": ["Orders", "Payments", "Inventory"]
    },
    {
      "tag": "module.event.type",
      "values": ["OrderPlaced", "OrderCancelled", "StockReserved"]
    }
  ]
}
~~~

These values are illustrative data only. The real response depends on events emitted in the process, the Spring Modulith version, and customizations.

You can filter a single module to inspect:

~~~bash
curl -s "http://localhost:8080/actuator/metrics/module.events.published?tag=module.identifier:orders"
~~~

The Actuator metrics endpoint uses Micrometer meter names and tag keys; these are not necessarily the exact label names after conversion to Prometheus.

### 5.2. Inspecting Prometheus Scrape Output

Call:

~~~bash
curl -s http://localhost:8080/actuator/prometheus
~~~

Find the line whose metric name corresponds to `module.events.published`. Under common Prometheus naming conventions, the counter may be exported as:

~~~text
module_events_published_total{
  module_identifier="orders",
  module_name="Orders",
  module_event_type="OrderPlaced"
} 1250.0
~~~

This is a **format example**, not a guarantee that every version or registry always exports these exact label names. Micrometer translates meter/tag names to Prometheus conventions; inspect actual output to determine the final name, `_total` suffix, and labels.

### 5.3. Cross-Checking Both Endpoints

| Where to Check | Used to Verify |
| --- | --- |
| `/actuator/metrics/module.events.published` | Micrometer meter, COUNT, and availableTags |
| `/actuator/prometheus` | Metric name, suffix, and label names actually scraped |
| Prometheus expression browser | Series ingested and queryable |
| Grafana Explore | Queries, label values, and displayed time range |

If Actuator metrics show the counter but Prometheus does not, check the registry, endpoint exposure, scrape target, and scrape timing. If it is missing in both, check dependencies, instrumentation, and whether an event has actually been published.

## 6. Configuring Prometheus Scraping

A minimal configuration for a local environment:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: shop-modulith
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - shop-modulith:8080
        labels:
          environment: local
~~~

If Prometheus runs directly on the host, the target can be `localhost:8080`. If running in Docker Compose, use the service/container name that Prometheus can resolve over the Docker network.

If Actuator runs on a separate port or custom base path, adjust the target/path to match. For example, management port 8081 and base path `/manage`:

~~~yaml
scrape_configs:
  - job_name: shop-modulith
    metrics_path: /manage/prometheus
    static_configs:
      - targets: ["shop-modulith:8081"]
~~~

**Do not expose the Prometheus endpoint publicly** just so Prometheus can scrape it. Place Prometheus and management endpoints on an appropriate management network, restrict via firewall/NetworkPolicy, and authenticate according to your deployment architecture.

### 6.1. Verifying the Prometheus Target

Open Prometheus's Targets page and verify:

- Job `shop-modulith` has been discovered.
- Target has status `UP`.
- Last scrape and scrape duration are reasonable.
- There are no HTTP errors, timeouts, or exposition format parse errors.

Then run the query:

~~~promql
module_events_published_total
~~~

If the query returns no series, recheck the metric name at `/actuator/prometheus`. Do not rename meters in code just to match an assumed PromQL query.

## 7. Designing the Dashboard Layout

A dashboard can be organized into three rows:

| Position | Panel | Visualization | Question |
| --- | --- | --- | --- |
| Row 1 | Total publications | Stat | How many events occurred in the selected range? |
| Row 1 | Publication rate | Stat or Time series | How many events/second are happening right now? |
| Row 2 | Rate by module | Time series or stacked area | Which modules are emitting events? |
| Row 2 | Event type distribution | Bar or pie | Which event types are most common? |
| Row 3 | Top event types | Bar chart | Top 10 event types by volume? |
| Row 3 | Publication trend | Time series | Are there unusual increases or drops over time? |

Illustrative mock data for the rate-by-module chart:

| Module | Events/s |
| --- | ---: |
| `orders` | 2.8 |
| `payments` | 1.4 |
| `inventory` | 2.1 |

The data above only illustrates how to read the chart; a real dashboard must query Prometheus. For event types, use a bar chart when there are many types; a pie chart is only suitable when there are few groups and you want to see share/proportion.

## 8. PromQL for the Panels

The following examples assume Prometheus scrapes the aggregated counter under the name `module_events_published_total` with labels `module_identifier`, `module_name`, and `module_event_type`. If actual exposition differs, substitute the verified names and labels.

### 8.1. Stat: Total Events in the Time Range

~~~promql
sum(increase(module_events_published_total[$__range]))
~~~

- `increase()` estimates how many times the counter increased over the selected range.
- `sum()` aggregates across modules, event types, and instances.
- Grafana `$__range` substitutes the currently selected dashboard time range.

The panel unit should be set to `events` or `short`, not events/second, since this is the total increase over the range.

### 8.2. Time Series: Application-Wide Publication Rate

~~~promql
sum(rate(module_events_published_total[$__rate_interval]))
~~~

`rate()` calculates the per-second average rate from the counter over the window. Use `$__rate_interval` so Grafana chooses a rate window appropriate for the scrape interval and display range.

Panel unit: `events/sec`.

### 8.3. Time Series: Publication Rate by Module

~~~promql
sum by (module_identifier) (
  rate(module_events_published_total[$__rate_interval])
)
~~~

This query computes the rate for each series first, then sums by module. Do not sum raw counters before calling `rate` when you need to handle counter resets on individual instances.

If you want to display friendly names, you can use the `module_name` label if actual Prometheus output includes it:

~~~promql
sum by (module_name) (
  rate(module_events_published_total[$__rate_interval])
)
~~~

### 8.4. Time Series: By Module and Event Type

~~~promql
sum by (module_identifier, module_event_type) (
  rate(module_events_published_total[$__rate_interval])
)
~~~

Use a multi-series or stacked area panel. If there are too many event types, use a dashboard variable or display only the Top N to keep the chart readable.

### 8.5. Top 10 Most Published Event Types

~~~promql
topk(
  10,
  sum by (module_event_type) (
    increase(module_events_published_total[$__range])
  )
)
~~~

A bar chart panel works well to compare event volumes over the time range. This is Top 10 by publication count, not by latency or listener failure rate.

### 8.6. Publication Share by Module

~~~promql
100 *
sum by (module_identifier) (
  increase(module_events_published_total[$__range])
)
/
scalar(sum(increase(module_events_published_total[$__range])))
~~~

The result is each module's percentage share of total publications in the range, provided the total is non-zero. The panel unit is percent (0–100). When there are no publications in the range, the expression may return no value; configure Grafana to show `No data` instead of displaying a misleading 0%.

## 9. Creating the Dashboard and Variables in Grafana

### 9.1. Creating the Dashboard

1. Open Grafana and add Prometheus as a data source.
2. Select **New dashboard**.
3. Create panels using the queries from the previous section.
4. Set a sensible default dashboard time range, such as `Last 6 hours`.
5. Set a moderate refresh interval, such as `30s` or `1m`.
6. Specify the unit, legend, and description for every panel.
7. Save the dashboard as `Spring Modulith — Domain Event Publications`.

### 9.2. Creating a Module Selection Variable

Create a dashboard variable:

| Field | Value |
| --- | --- |
| Name | `module` |
| Type | Query |
| Data source | Prometheus |
| Query | `label_values(module_events_published_total, module_identifier)` |
| Multi-value | Enable if you want to select multiple modules |
| Include All | Enable if the dashboard needs an application-wide view |

Use the variable in queries:

~~~promql
sum by (module_identifier) (
  rate(module_events_published_total{module_identifier=~"$module"}[$__rate_interval])
)
~~~

### 9.3. Creating an Event Type Selection Variable

| Field | Value |
| --- | --- |
| Name | `event_type` |
| Type | Query |
| Query | `label_values(module_events_published_total, module_event_type)` |

Filter in PromQL:

~~~promql
sum by (module_event_type) (
  increase(module_events_published_total{module_identifier=~"$module", module_event_type=~"$event_type"}[$__range])
)
~~~

The label names `module_identifier` and `module_event_type` follow common normalization. If the `/actuator/prometheus` output of your current version differs, adjust the variables/queries to match the actual labels.

### 9.4. Choosing Legends

To keep legends concise, use:

- `{{module_identifier}}` for panels grouped by module.
- `{{module_identifier}} / {{module_event_type}}` for panels grouped by module and event.
- `{{module_name}}` if you want display names and the label is available.

Do not put payloads, order IDs, or publication IDs into legends; dashboards should aggregate over bounded groups.

## 10. Counters, Rate, and Increase

A Micrometer counter is a cumulative value that normally increments on each event publication and resets when the process hosting the meter restarts.

| PromQL Function | Meaning | Dashboard Usage |
| --- | --- | --- |
| Raw counter | Cumulative value since initialization/reset | Rarely useful for comparing rates across instances |
| `rate(counter[5m])` | Per-second average rate of increase over a 5-minute window | Events/s time series |
| `increase(counter[1h])` | Estimated increase over one hour | Total events in an interval |
| `irate(counter[5m])` | Instant rate based on the last two samples | Debugging short bursts; prone to noise |

### 10.1. Why Use Rate Before Sum?

With multiple replicas, each replica has its own counter. When one replica restarts, its counter resets to its initial value. Prometheus `rate()` accounts for counter resets on each individual series.

Write:

~~~promql
sum by (module_identifier) (
  rate(module_events_published_total[5m])
)
~~~

The rule of thumb is to **apply `rate` to each counter series first, then aggregate** so counter resets on individual instances are handled properly.

### 10.2. How Scrape Interval Affects Charts

If Prometheus scrapes every 15 seconds, a rate window that is too short may lack enough samples, especially when the dashboard refreshes continuously or a scrape is delayed. Using `$__rate_interval` in Grafana is usually safer than hard-coding `[15s]`.

If events are very infrequent, `rate` may stay at 0 most of the time even when the system works properly. For rare events, an `increase()` panel over 1 hour or 24 hours can be easier to read.

### 10.3. Counter Resets and Restarts

Counter resets after restarts are normal behavior. Use `rate()`/`increase()` so Prometheus adjusts for resets. If a dashboard shows a sudden drop, do not assume negative event publications; check instance restarts and raw series.

## 11. Multiple Instances and Aggregation

When a service runs multiple replicas, Prometheus creates a series for each combination of labels, typically including `instance`, `job`, `pod`, or labels added by service discovery.

Example:

~~~text
module_events_published_total{
  job="shop-modulith",
  instance="10.0.0.11:8080",
  module_identifier="orders",
  module_event_type="OrderPlaced"
} 120

module_events_published_total{
  job="shop-modulith",
  instance="10.0.0.12:8080",
  module_identifier="orders",
  module_event_type="OrderPlaced"
} 85
~~~

A service-wide dashboard should aggregate across instances:

~~~promql
sum by (module_identifier, module_event_type) (
  rate(module_events_published_total[$__rate_interval])
)
~~~

A per-replica dashboard can retain `instance` in the grouping:

~~~promql
sum by (instance, module_identifier) (
  rate(module_events_published_total[$__rate_interval])
)
~~~

A per-instance panel is useful for spotting a replica that stops emitting events while other replicas remain active. However, an instance with no publications is not necessarily broken; traffic might not be routed to it or events might only be emitted on certain nodes.

If using HA Prometheus or Thanos/Mimir with replica labels, apply the corresponding deduplication configuration to avoid counting the same scrape stream twice. Do not strip `instance` via relabeling if you still need to distinguish scrape sources.

## 12. Dashboards and Operational Alerting

Dashboards let operators observe trends; alerts need **clear conditions and business expectations**.

### 12.1. Alerting on Publication Spikes

Example alert when a module's publication rate exceeds a threshold:

~~~promql
sum by (module_identifier) (
  rate(module_events_published_total[5m])
) > 100
~~~

The `100 events/s` threshold is only an example. Choose thresholds based on baselines, expected load, and the specific module. Increased publications can reflect normal traffic growth, batch jobs, or an event loop; cross-reference with business metrics and logs.

### 12.2. Alerting When a Module Stops Emitting Events

Do not alert merely because a counter is flat: a module may simply have no events during that window. If the business requires a module to emit events continuously, you can use:

~~~promql
sum by (module_identifier) (
  increase(module_events_published_total{module_identifier="orders"}[15m])
) == 0
~~~

Apply this only when there is an operational expectation that `orders` must publish events in every 15-minute window. Otherwise, the alert will fire false positives when the system is idle. You can combine it with a traffic/request counter so it only alerts when orders are processed without events being published.

### 12.3. Do Not Create Listener Failure Alerts from the Publication Counter

`module.events.published` counts **publications**, not listener successes/failures. Do not write a "listener failure rate" alert from this counter. To monitor listener completion you need:

- The Event Publication Registry to inspect publication status and retries.
- Dedicated processing metrics with bounded `module`, `listener`, and `outcome` tags.
- Logs/traces to investigate a specific execution.

## 13. Adding Controlled Business Tags

Spring Modulith lets you customize individual event counters with `ModulithEventMetricsCustomizer`. For example, an event whose channel is a bounded enum:

~~~java
package com.example.shop.orders;

public enum OrderChannel {
    WEB, MOBILE, PARTNER
}
~~~

Event:

~~~java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId, OrderChannel channel) {}
~~~

Customizer:

~~~java
package com.example.shop.config;

import com.example.shop.orders.OrderPlaced;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;

@Configuration
class EventMetricsConfiguration {

    @Bean
    ModulithEventMetricsCustomizer eventMetricsCustomizer() {
        return metrics -> metrics.customize(OrderPlaced.class, (event, builder) -> {
            builder.tags("order.channel", event.channel().name());
        });
    }
}
~~~

The customizer adds `order.channel` to the **individual counter for `OrderPlaced`**. It does not mean that tag automatically appears on every metric or on the aggregated counter. When writing customizers in source code, include `spring-modulith-observability-api` at compile scope per the Spring Modulith documentation.

### 13.1. Choosing Low-Cardinality Tags

Suitable tags:

- `order.channel=WEB|MOBILE|PARTNER`
- `payment.method=CARD|BANK_TRANSFER`
- `outcome=SUCCESS|FAILED` if the metric actually measures outcome
- `region=NORTH|CENTRAL|SOUTH` if the list is controlled

Avoid:

- `order.id` (a distinct UUID per order).
- `customer.email`.
- `trace.id`.
- Event payloads or exception messages.
- Unbounded values from HTTP requests.

Every tag combination creates a time series. An event dashboard with 10 modules × 20 event types × 4 channel values can already produce up to 800 combinations before factoring in instances and metric families.

### 13.2. Do Not Replace Event Type with Payload

Event type is the class/event type name, a finite set in code. Payload is the data of each event emission, which may contain IDs or personal data. Dashboards should group by **type**, not by payload contents.

## 14. Publication Count Is Not Listener Completion

This is the most important distinction when reading the dashboard:

~~~mermaid
flowchart LR
    A["Module publishes domain event"] --> B["module.events.published<br/>Counter increments"]
    A --> C["Event Publication Registry<br/>records publication for listener"]
    C --> D["Listener executes"]
    D --> E["COMPLETED"]
    D --> F["FAILED / retry"]
~~~

The publication counter increments when the event is published according to instrumentation. The Event Publication Registry tracks the processing state of publications to transactional listeners via its own mechanism.

| Signal | Answers the Question |
| --- | --- |
| `module.events.published` | How many event publications were recorded? |
| Module entry span | Which modules did a sampled execution enter? |
| Event Publication Registry | Is the publication/listener pending, processing, completed, or failed? |
| Custom listener metrics | How many attempts, successes/failures, and what duration did the listener have? |
| Logs | Why did a specific execution fail? |

An event can be published and increment the counter, yet its listener can still fail. Conversely, one event can be handled by multiple listeners; publication count does not equal listener invocation count.

Do not derive `COMPLETED` by subtracting errors from publications without complete metrics sharing the exact same definition and denominator.

## 15. Troubleshooting When Dashboard Data Looks Wrong

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `module.events.published` missing in Actuator | Missing Modulith observability support or no tracked event yet | Check Insight starter and publish a cross-module event |
| Metric present in Actuator but missing in Prometheus | Missing registry, endpoint not exposed, or scrape failure | Check dependencies, `/actuator/prometheus`, and Prometheus Targets |
| Metric name differs from query | Naming convention changed dots/suffixes | Use exposition output as the source of truth |
| Query missing event type label | Using individual counter instead of aggregated counter, or different label name | Inspect actual meter and labels |
| Counter stays flat | No new event publications, instrumentation inactive, or stale scrape | Trigger a business flow that emits events, check last scrape |
| Rate is 0 over short ranges | Low event volume or insufficient samples in rate window | Increase range, use `increase()` over a longer interval |
| Dashboard totals are doubled | Summing both aggregate and per-event counters, or duplicate scrapes | Use only one counter type; check HA/dedup |
| Totals by module don't match expectations | Wrong label filter, missing replica scrape, or event emitted by another module | Check `availableTags`, instances, and event ownership |
| Publications increase but listeners fail | Counter only measures publication | Check Event Publication Registry and listener logs |
| Grafana variable is empty | Label has no series yet or wrong label key used | Run unfiltered metric, check `label_values` and scrape output |

### 15.1. Diagnostic Checklist

1. Was the event actually published?
2. Is Spring Modulith observability instrumentation on the runtime classpath?
3. Does `/actuator/metrics/module.events.published` list the meter?
4. Does `availableTags` contain the expected modules/event types?
5. Which metric name and label names does `/actuator/prometheus` export?
6. Is the Prometheus target in `UP` state?
7. Does the query use the exact metric name and label keys?
8. Are the Grafana time range and refresh interval appropriate?
9. Are aggregate and individual counters being double-counted together?
10. If listener outcomes are needed, have you checked the Event Publication Registry?

## 16. Hands-On Exercises

### Exercise 1 — Initialize Publication Metrics

Add `spring-modulith-starter-insight` and the Prometheus registry. Expose `metrics` and `prometheus`. Publish `OrderPlaced`, `OrderCancelled`, and `StockReserved` events. Verify the aggregated counter appears in Actuator.

### Exercise 2 — Distinguish the Two Counters

Read the `module.events.published` meter and an individual per-event-type meter. Explain why you should not sum both into the same Stat panel.

### Exercise 3 — Build a Per-Module Panel

Use PromQL:

~~~promql
sum by (module_identifier) (
  rate(module_events_published_total[5m])
)
~~~

Create a time-series panel with unit `events/sec`. If actual labels differ, adjust the query based on scrape output.

### Exercise 4 — Build a Top Event Types Panel

Use `topk(10, sum by (module_event_type) (increase(...)))`. Select a 1-hour range and explain which event type accounts for the most publications.

### Exercise 5 — Add Dashboard Variables

Create `$module` and `$event_type` variables. Allow selecting one or multiple modules; verify panels update accurately when the selection changes.

### Exercise 6 — Test Multiple Replicas

Run two instances of the application or use test data with different `instance` labels. Verify `sum by (module_identifier)` aggregates both, while a panel grouping by `instance` separates each replica.

### Exercise 7 — Distinguish Publication from Completion

Make a listener fail intentionally in a test environment. Observe that the publication counter still records the emitted event; inspect the registry to see the processing status. Explain why a publication dashboard cannot replace a listener outcome dashboard.

## 17. Review Questions

1. What two forms of publication counters does Spring Modulith provide?
2. What are the three low-cardinality keys of `module.events.published`?
3. Which API can customize individual event counters?
4. Why do flexible dashboards usually prefer the aggregated counter?
5. Why should you not sum the aggregated counter together with individual counters?
6. How does `/actuator/metrics` differ from `/actuator/prometheus`?
7. Why must you confirm label names after Prometheus naming convention conversion?
8. How do `rate()` and `increase()` differ?
9. Why must you compute `rate()` before `sum()` across multiple instances?
10. Does `module.events.published` measure listener success?
11. How can you detect that a module stopped publishing without false alerts when traffic is zero?
12. Why should `order.id` or `trace.id` not be included in metric tags?
13. When a dashboard shows no data, in what order should you troubleshoot?
14. Does trace sampling reduce the publication counter?

## 18. Takeaway

**A domain event publication count dashboard should use the aggregated `module.events.published` counter as its primary source.** This counter can be grouped by `module.identifier`, `module.name`, and `module.event.type` to build panels for totals, rate by module, event type distribution, and Top N.

Micrometer counters are cumulative numbers; use `rate()` for events/second and `increase()` for totals over a time range. With multiple replicas, compute `rate` on each series first before aggregating. Verify metric names and labels via `/actuator/prometheus` before writing PromQL, because naming conventions can normalize dots and suffixes.

Finally, **publication is not synonymous with listener completion**. Use the Event Publication Registry to inspect processing state, tracing to follow sampled interactions, and the Modulith Actuator endpoint to inspect module structure. Keep tags bounded so dashboards remain stable as traffic grows.

### Official References

- [Spring Modulith 2.2 — Production-ready Features: Observability Metrics and Low Cardinality Keys](https://docs.spring.io/spring-modulith/reference/2.2/production-ready.html).
- [Spring Modulith — ModulithEventMetricsCustomizer JavaDoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetricsCustomizer.html).
- [Spring Modulith — Working with Application Events and Event Publication Registry](https://docs.spring.io/spring-modulith/reference/events.html).
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html).
- [Micrometer — Prometheus registry](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html).
- [Prometheus — Querying basics and rate/increase functions](https://prometheus.io/docs/prometheus/latest/querying/basics/).
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/).
