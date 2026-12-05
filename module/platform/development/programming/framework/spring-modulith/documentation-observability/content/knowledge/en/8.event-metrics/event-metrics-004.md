# Counting total event publications

## 1. Problem statement: how many domain events has the application published?

In a Spring Boot application using **Spring Modulith**, business logic is organized into *application modules* with clear responsibility boundaries. For example, the `orders` module accepts orders and publishes `OrderPlaced`; the `inventory` and `notifications` modules can register handlers for that event. When the system is running, engineers need to know **how many domain events have been published**, whether the event emission cadence has changed, and which module originated the events.

In the **Event metrics** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** learning module, this lesson focuses on the aggregated metric provided by Spring Modulith: **`module.events.published`**. This is a Micrometer *counter* used to aggregate domain event publications recorded by Spring Modulith.

Combining this metric with the **module graph**, **Spring Boot Actuator**, **module spans/tracing**, and **context propagation** lets you cross-check the designed modular architecture against real runtime interactions. However, you must understand precisely *what is being counted* before using the counter to draw dashboards or draw conclusions about event-processing reliability.

### Objectives

After this lesson, you will be able to:

- Explain the meaning of the `module.events.published` counter and its counting scope.
- Distinguish total **publication** counts from executed listeners, completed tasks, and Event Publication Registry records.
- Read total or filtered values by `module.identifier`, `module.name`, and `module.event.type` through Actuator.
- Understand why counters can increase, reset, and split into multiple series by tag; compute emission rates using `rate()` or `increase()` in Prometheus when an exporter is present.
- Combine metrics with logs, traces, and the module graph to investigate discrepancies in event flows.

## 2. The aggregated `module.events.published` counter

Per **Spring Modulith 2.2** documentation, observability registers **two counter groups** for domain events published in the application:

| Micrometer Meter | Meaning |
| --- | --- |
| `module.events.published` | **Aggregated counter of domain event publications**; includes tags to group by module and event type. |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Dedicated counter for a specific event type belonging to a module; can be enriched with business tags using a customization API. |

This lesson focuses on the **first meter**. The second counter suits cases where you want a distinct meter name per event type; do not add both groups together to compute “total events” because a single publication may be recorded in both, causing double counting.

### 2.1. The unit counted is one publication

From a business perspective, an *event publication* is the act of announcing that an event occurred, such as `ApplicationEventPublisher.publishEvent(new OrderPlaced(...))`. For domain events recognized by Spring Modulith instrumentation, the publication counter increments to reflect the **publishing** activity.

Consider this illustration:

```mermaid
sequenceDiagram
    participant API as Orders API
    participant O as orders
    participant P as ApplicationEventPublisher
    participant I as inventory listener
    participant N as notifications listener
    API->>O: Place order
    O->>P: publish OrderPlaced
    Note over O,P: Publication counter +1
    P--)I: Event dispatched
    P--)N: Event dispatched
    Note over I,N: Two listeners do not make publication counter +2
```

One `OrderPlaced` is published once, and can then be received by two listeners. **The number of listeners does not turn the publication count from 1 into 2**. If a publisher explicitly emits the same event type three times, that counts as three recorded publications, even if they represent the same business order.

Do not equate “1 publication” with “1 domain event processed exactly once”, because listeners may execute asynchronously, retry, fail, be disabled, or be invoked multiple times depending on design. If an event is published multiple times due to publisher-side retries, the counter can increment multiple times; it does not deduplicate by `orderId`.

### 2.2. Over what scope does a counter accumulate?

A **Micrometer Counter** is a non-decreasing count while the meter exists, except when an instance restarts or the meter/registry is recreated. Distinguish between:

- **Single instance:** the counter observed inside one application process, from when the meter is created/registered.
- **Multiple instances:** each instance has its own counter; to aggregate cluster-wide, query/aggregate in the monitoring backend.
- **Over time:** the cumulative total does not replace the event count in the last 5 minutes. To observe trends, use rate or increase functions over a time window.
- **Across restarts/deployments:** never treat the current value from a single instance as “total events since the system was launched”.

Hypothetical example: after running, `orders` publishes 12 `OrderPlaced` and 3 `OrderCancelled`, while `payments` publishes 4 `PaymentAuthorized`. If every publication is recorded, on a **single instance** you may observe:

| Group | Publications |
| --- | ---: |
| `orders` / `OrderPlaced` | 12 |
| `orders` / `OrderCancelled` | 3 |
| `payments` / `PaymentAuthorized` | 4 |
| **Sum of all groups** | **19** |

The number **19** is the sum of publications in this example and within the observed meter scope—**not** the number of successful orders, durably persisted events, or completed listeners.

## 3. Tags used to group metrics

The `module.events.published` metric carries three **low-cardinality keys** per Spring Modulith documentation:

| Tag | Meaning | Illustrative value |
| --- | --- | --- |
| `module.identifier` | Logical identifier of the application module publishing the domain event. | `orders` |
| `module.name` | Display name of the publishing module. | `Order Management` |
| `module.event.type` | Type of domain event published. | `OrderPlaced` |

When analyzing, remember that **tag names and values are module metadata**, not event payload content. For instance, `module.identifier=orders` tells you which module emitted the event. It does not say which order number the event belongs to.

### 3.1. “Total” means summing tagged groups

One meter name can correspond to **multiple time series**, each carrying a tag combination. Thus, `module.events.published` is called the *all events metric* because it provides **a single common meter name for all recorded domain events**. That does not mean only a single untagged number exists at any time.

Conceptual picture:

```text
module.events.published
  {module.identifier=orders, module.event.type=OrderPlaced}       = 12
  {module.identifier=orders, module.event.type=OrderCancelled}    =  3
  {module.identifier=payments, module.event.type=PaymentAuthorized} = 4

Sum of all matching series = 19
Sum for module.identifier=orders only = 15
Sum for module.event.type=OrderPlaced only = 12
```

The sketch above is intentionally simplified and omits `module.name`; actual data also includes that label. In Spring Boot Actuator, the metrics endpoint can **sum measurements across all meters matching the name and tag filter**; when tags are specified, only matching series remain.

### 3.2. Cardinality-limiting principle

The three default keys have relatively bounded value sets as long as application modules and event types remain finite. To prevent time-series counts from exploding out of control:

| Useful tag | Do not add to metrics |
| --- | --- |
| `module.identifier=orders` | `orderId=25e...` |
| `module.event.type=OrderPlaced` | `customerId=19844` |
| `channel=web|mobile` if only a few stable values exist | `traceId`, `requestId`, email, token |

Spring Modulith offers `ModulithEventMetricsCustomizer` for the **per-event metric** if extra business tags are needed. Never add `orderId` or arbitrary payload values: label combinations can explode while risking data leakage. Customizing the per-event metric does not necessarily alter the aggregated `module.events.published` metric.

## 4. Enabling Spring Modulith event counting

To obtain metrics, you need Modulith's observability support and an appropriate Micrometer `MeterRegistry`. Two common choices:

| Activation option | When does it fit? |
| --- | --- |
| `spring-modulith-observability-core` | Only need Modulith instrumentation; explicitly assembling other dependencies. |
| `spring-modulith-starter-insight` | Want both observability and Modulith Actuator to inspect the application module model. |

### 4.1. Gradle Groovy DSL

Example for an app already using compatible Spring Boot and Spring Modulith BOMs:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'org.springframework.modulith:spring-modulith-observability-core'

    // Needed only when you want Prometheus to scrape metrics.
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

If the project already declares `runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'`, observability core along with the Actuator foundation is already pulled in; do not add core again.

### 4.2. Maven

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-observability-core</artifactId>
    <scope>runtime</scope>
  </dependency>
  <dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
    <scope>runtime</scope>
  </dependency>
</dependencies>
```

The Maven example likewise assumes versions are managed via the Spring Boot BOM and Spring Modulith BOM (or equivalent dependency management). The `observability-core` artifact name aligns with the Spring Modulith **2.x** line; on older lines, check the matching documentation.

### 4.3. Configuring Actuator to inspect counts

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus"
```

This configuration is for **lab/practice environments**. `/actuator/metrics` requires Actuator and HTTP exposure; `/actuator/prometheus` requires both the Prometheus registry and endpoint exposure. In production, restrict HTTP exposure, secure access, use an internal management port/ingress, and enforce proper scraping policies.

**Note:** the publication metric appears only when the framework records a matching event and the meter is registered. Right after startup before any event is published, not seeing `module.events.published` is **not enough to conclude** instrumentation failed.

## 5. Example: publishing events and observing counters

Suppose application code resides in `com.example.shop.orders`. A simple domain event:

```java
// OrderPlaced.java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
```

Publisher:

```java
// PlaceOrderService.java
package com.example.shop.orders;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class PlaceOrderService {
    private final ApplicationEventPublisher events;

    public PlaceOrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void placeOrder(UUID orderId) {
        // Simplified example: assume order validation and persistence succeeded.
        events.publishEvent(new OrderPlaced(orderId));
    }
}
```

Each call to `placeOrder(...)` can emit an `OrderPlaced` through the event publication path instrumented by Spring Modulith. In a real application, you must also consider transaction boundaries, when the event is created, whether it is published inside or outside a transaction, and whether asynchronous/reliable handling is configured.

To verify the counter, run the application and trigger a business action that creates an event. For example, call the order endpoint of **the sample project itself** if it provides one; the `PlaceOrderService` snippet above does not create a REST controller or HTTP API on its own.

### 5.1. Check that the meter exists

```bash
curl -i http://localhost:8080/actuator/metrics
```

The list may include:

```json
{
  "names": [
    "jvm.memory.used",
    "http.server.requests",
    "module.events.published"
  ]
}
```

This is only an **abbreviated example response**, not output from a live run. The actual meter list depends on dependencies and published events.

### 5.2. Read the aggregated counter by meter name

```bash
curl -i http://localhost:8080/actuator/metrics/module.events.published
```

An illustrative response:

```json
{
  "name": "module.events.published",
  "description": null,
  "baseUnit": null,
  "measurements": [
    { "statistic": "COUNT", "value": 19.0 }
  ],
  "availableTags": [
    { "tag": "module.identifier", "values": ["orders", "payments"] },
    { "tag": "module.name", "values": ["Order Management", "Payment"] },
    { "tag": "module.event.type", "values": ["OrderPlaced", "OrderCancelled", "PaymentAuthorized"] }
  ]
}
```

The `measurements[].value` field with `statistic=COUNT` reflects the sum across meters matching the query at that moment. It is not a cluster-wide count if you only queried a single instance. `availableTags` shows which values can be filtered; ordering, exact tags, and actual values are not fixed as in the example.

### 5.3. Filter by module and event type

The Spring Boot Metrics endpoint supports the `tag=KEY:VALUE` parameter, which can be repeated multiple times:

```bash
# Total events published by the orders module:
curl -G 'http://localhost:8080/actuator/metrics/module.events.published' \
  --data-urlencode 'tag=module.identifier:orders'

# Only OrderPlaced events published by orders:
curl -G 'http://localhost:8080/actuator/metrics/module.events.published' \
  --data-urlencode 'tag=module.identifier:orders' \
  --data-urlencode 'tag=module.event.type:OrderPlaced'
```

In the numeric example above, the two queries expect **15** and **12** respectively if the filters match the exact tag values emitted by the app. The `module.event.type` key and its **actual value** must be read from `availableTags`; depending on how event types are represented across versions, do not assume the string `OrderPlaced` is always the exact label.

## 6. From cumulative totals to event publication rate

A counter of 100,000 may simply mean the system has been up for a long time, not necessarily that it is experiencing heavy traffic **right now**. More useful operational signals are typically:

- **Rate:** average publications per second over a time window.
- **Increase:** estimated additional publications during an interval.
- **Totals by module/event:** comparing emission sources and event types before/after deployment.

When scraped by Prometheus, the Micrometer meter name `module.events.published` is typically normalized to a Prometheus counter name like `module_events_published_total`, and dotted tag names may convert to underscores. **Always check `/actuator/prometheus` to confirm actual series and label names**; do not copy PromQL from a lesson and assume it works across every registry/version.

### 6.1. Reading exported data

```bash
curl -s http://localhost:8080/actuator/prometheus
```

**Illustrative** lines:

```text
# TYPE module_events_published_total counter
module_events_published_total{module_identifier="orders",module_name="Order Management",module_event_type="OrderPlaced"} 12
module_events_published_total{module_identifier="orders",module_name="Order Management",module_event_type="OrderCancelled"} 3
module_events_published_total{module_identifier="payments",module_name="Payment",module_event_type="PaymentAuthorized"} 4
```

Exporter labels and syntax can vary, so treat this as a visual aid showing multiple series under one shared counter.

### 6.2. PromQL examples

Assuming the backend actually has the `module_events_published_total` series and `module_identifier` label:

```promql
# Publication rate of all events across all instances, per second:
sum(rate(module_events_published_total[5m]))

# Event rate emitted by the orders module, per second:
sum(rate(module_events_published_total{module_identifier="orders"}[5m]))

# Event growth per module over 15 minutes:
sum by (module_identifier) (
  increase(module_events_published_total[15m])
)

# Publication cadence by module and event type:
sum by (module_identifier, module_event_type) (
  rate(module_events_published_total[5m])
)
```

In Prometheus, `rate()` and `increase()` handle counter resets when an instance restarts, provided the query receives enough samples and labels distinguish instances. Remember to **compute `rate()`/`increase()` on each time series before `sum()`**, so counter resets are not masked. `increase()` can return decimals due to extrapolation over the window and scrape timestamps; do not treat that result as an exact record count.

### 6.3. Why not use `sum(module_events_published_total)` as an “all-time total”?

`sum(...)` adds the current values of whichever instances are currently scraped. For instance, instance A has been up 2 days, instance B just restarted, and instance C just autoscaled in: the summed value depends on each instance's uptime. If you need **publications per day** or **current rate**, use a time-windowed query that accounts for scrape timing.

If the business needs **authoritative numbers for reconciliation**, such as “exactly how many events were durably recorded this month”, metrics do not replace business tables, event stores, or a publication registry designed for auditing. Observation counters are ideal for trend monitoring and alerting, not exact transactional accounting.

## 7. Relationship between publication counters and event processing

The question “how many events were published?” differs from “how many listeners processed successfully?”.

| Situation | Publication counter | What cannot yet be claimed |
| --- | --- | --- |
| `orders` publishes `OrderPlaced`, two listeners succeed | Typically increments for **one** recorded event emission | Not counted twice just because there are two listeners. |
| `notifications` receives event but SMTP times out | Publisher still emitted the event; counter may have incremented | Email is not guaranteed to have been sent. |
| Async listener waiting in a thread pool | Publisher may have already finished emitting the event | Has the listener started or finished? |
| Publisher emits duplicate event type due to repeated calls | Recorded publications may increase with each emission | Counter has no built-in deduplication by `orderId`. |
| Consumer retries a failed task without a new publication | Publication counter does not necessarily increment on handler retries | Needs separate consumer, retry, and data metrics. |
| Application restarts | Counter value on the new instance typically starts fresh | Must not be read as evidence old events were deleted. |

### 7.1. Distinguishing four types of measurements

1. **Published:** how many times were domain events emitted and recognized by instrumentation?
2. **Received/handled:** how many times were listeners invoked? This requires its own metric if instrumented.
3. **Succeeded/failed:** how many times did listener execution finish or fail? Requires business metrics/logs on the consumer side.
4. **Pending/retried:** how many publications remain unfinished or retried under a durable mechanism? Requires data from the Event Publication Registry or reliability mechanism in use.

Do not simply subtract `published - succeeded` and conclude the difference equals “lost” events: one event may have multiple listeners, each listener can retry; measurement timestamps are asynchronous, and systems may cover different time scopes.

### 7.2. Why event metrics do not replace tracing

`module.events.published` summarizes **publication cadence** by module and event type. To follow a specific `OrderPlaced` from publisher to `inventory` and `notifications`, you need logs/correlation IDs, **module entry spans**, and trace context propagated across appropriate threads/transports.

Spring Modulith can instrument entry points on Spring beans/module APIs and event listeners, creating spans with tags such as:

- `module.identifier` — the module the span is observing.
- `module.invocation-type` — such as bean or event listener.
- `module.method` — the method at the module boundary.
- `module.name` — module display name.

In a single flow, the publication metric may carry `module.identifier=orders` because `orders` **published** the event, while the listener span carries `module.identifier=inventory` because `inventory` **handled** the event. This is a natural distinction between **emitter** and **receiver**.

If a listener runs via `@Async`, verify **Micrometer context propagation** on the exact executor; if traversing a message broker, verify propagation via headers/transport. Missing context can leave the listener span disconnected from the publisher trace even though the event was processed.

## 8. Hands-on scenario: measuring before and after publishing events

Assume a sample app has an `orders` module, Actuator exposes `metrics`, and domain-event-publishing code is observed by Spring Modulith:

1. **Ensure dependencies:** verify the runtime classpath includes `spring-modulith-observability-core` or `spring-modulith-starter-insight`, Spring Boot Actuator, and a meter registry.
2. **Check baseline state:** read `/actuator/metrics/module.events.published`. If it returns 404/no meter because no event has been published yet, note it and move to the next step.
3. **Publish three test events:** invoke the business path to emit three independent `OrderPlaced` events; ensure the event-producing code actually executes.
4. **Re-read the counter:** filter by `module.identifier:orders` and the matching `module.event.type`. With no concurrent publishers and active meters, the expected before/after delta is three recorded publications.
5. **Add another event:** emit one `OrderCancelled`, and verify `orders`'s total increases while the `OrderPlaced`-only filter stays unchanged.
6. **Test two listeners:** add or enable a second listener for the same event type. Observe that one publish by the publisher does not turn into two publications just because another listener was added.
7. **Test async processing:** inspect listener logs/traces and observe the difference between publication metrics and processing status. Do not rely on the publication counter to certify business outcomes.
8. **Inspect dashboard:** if Prometheus is available, compare `rate()` during load generation versus idle time; observe counter resets if restarting the instance in a demo environment.

Sample recording table:

| Checkpoint | Before | After | Expected delta |
| --- | ---: | ---: | ---: |
| Publish 3 `OrderPlaced` | 0 | 3 | +3 |
| Publish 1 `OrderCancelled`, check `orders` total | 3 | 4 | +1 |
| Publish 1 `OrderCancelled`, filter `OrderPlaced` only | 3 | 3 | 0 |
| Two listeners receive one new publication | 4 | 5 | +1 |

These numbers are **assumptions for a test environment without concurrent publications**. In practice, compute the **delta on the same meter/tags on the same instance**, and avoid comparing absolute values from two different instances or environments.

## 9. Troubleshooting unexpected counts

| Symptom | Common cause | What to check |
| --- | --- | --- |
| `/actuator/metrics` returns 404 | Missing Actuator or unexposed endpoint; different management path/port | Check dependencies, `management.endpoints.web.exposure.include`, and target URL. |
| Actuator works, but `module.events.published` is missing | Missing observability-core/Insight, no domain events published yet, or registry/meter not registered | Check runtime dependency tree, `publishEvent(...)` call path, and startup logs. |
| Total counter exceeds order count | Multiple event types per order, republications, or multiple business actions | Filter by `module.event.type` and `module.identifier`; do not compare directly to order count. |
| Counter does not equal listener execution count | One publication has multiple listeners, or listeners retry/run asynchronously | Count publications on the publisher side and processing on the consumer side using separate metrics. |
| Querying Actuator on another pod gives a different number | Each instance has its own meter and uptime | Distinguish pods/instances and aggregate in the backend over a time window. |
| Counter drops after deploy/restart | Instance/registry restarted | Use `rate()`/`increase()` and account for counter resets; do not subtract two raw values arbitrarily. |
| `/actuator/prometheus` returns 404 | Missing Prometheus registry or unexposed endpoint | Check `micrometer-registry-prometheus` and endpoint configuration. |
| PromQL finds no series | Normalized meter/tag names differ; Prometheus failed to scrape | Inspect raw `/actuator/prometheus` output, job/target status, and actual label names. |
| Time-series count grows rapidly | Custom tag contains dynamic IDs or unbounded values | Audit `ModulithEventMetricsCustomizer` and Micrometer configuration. |
| Counter rises, but listener traces are missing | Missing tracing exporter, sampling, or broken context propagation | Check tracing pipeline, executor/transport, and module entry instrumentation. |

## 10. Limitations of “total publications”

**Metric accuracy depends on observation scope.** Numbers may omit events emitted before the meter was registered, on terminated instances, or outside scraped targets. Nor do they replace durable data designed specifically for auditing.

**The counter reflects publication activity, not transaction guarantees.** If an event is emitted and the business transaction later rolls back or a listener fails, the metric must still be interpreted in light of instrumentation points and application transaction boundaries. Do not use this counter alone to prove a business operation committed.

**Per-module counts do not replace the module graph.** Counters tell when and from which module events were published; Modulith Actuator or architecture docs show which modules depend on which. Combine with module spans/tracing to see which boundaries an execution crossed.

**Access control and cost must be managed.** Endpoints like `/actuator/metrics`, `/actuator/prometheus`, and `/actuator/modulith` expose operational and architectural details. Restrict exposure and enforce authentication; keep tag cardinality low, and never place customer/order IDs or tokens into metric labels.

## 11. Summary

`module.events.published` is the **aggregated counter of domain event publications** recorded by Spring Modulith. It is categorized by `module.event.type`, `module.identifier`, and `module.name`, allowing totals across the observed application, by module, or by event type. Use Spring Boot Actuator to verify meters; use Prometheus `rate()`/`increase()` when tracking changes over time and across multiple instances.

Key takeaway: **counting event publications does not mean counting successful handlings**. To verify modular architecture in runtime, combine publication counters with the module graph/Actuator, logs, listener metrics, module spans, and trace context propagation. For exact reconciliation needs, supplement with business data or the Event Publication Registry instead of treating raw counters as a ledger.

## References

- [Spring Modulith 2.2 — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): the two publication metrics and low-cardinality keys of the all-events counter.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer Registry, HTTP metrics endpoint, filtering with `tag=KEY:VALUE`, and meter name normalization.
- [Micrometer — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): counter semantics, increments, and recommendations for analyzing rates over time.
- [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate()`, `increase()`, and counter reset handling.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): endpoint exposure, access, and security configuration.

> **Version and example limitations:** Artifact names, exported series names, and meter registration details may vary with the Spring Modulith, Spring Boot, and Micrometer registry versions in use. Numbers, JSON payloads, and Prometheus series in this lesson are illustrative only and were not captured from a running application. Verify against your project's dependencies, endpoints, and live data before building production alerts.
