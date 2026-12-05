# Metrics by module identifier and event type

> **Chapter:** Event metrics  
> **Scope:** Spring Modulith Documentation & Observability in Spring Boot applications: analyzing domain event publication counts by application module and event type using Micrometer, Actuator, and metrics backends.

## 1. Learning objectives

After this lesson, you can:

1. Distinguish **event publication counters** from successful event handling counts, Event Publication Registry state, and trace span counts.
2. Explain the two meter types provided by Spring Modulith: `module.events.published` and `module.events.published.$moduleIdentifier.$simpleEventTypeName`.
3. Correctly use the three tags of the aggregated counter: `module.identifier`, `module.name`, and `module.event.type`.
4. Read counters by module, by event type, or both via `/actuator/metrics` and Prometheus.
5. Understand how Spring Modulith determines which module owns an event, why order IDs should not be used as metric tags, and how to customize metrics with `ModulithEventMetricsCustomizer`.
6. Build a modular architecture verification workflow by combining event metrics with the module graph, Actuator, tracing, and context propagation.

## 2. Why do we need metrics by module and event type?

In a modulith, application modules communicate via public APIs or domain events. For example, the `orders` module publishes `OrderPlaced` so the `notifications` and `analytics` modules know about new orders:

~~~mermaid
flowchart LR
    Orders["orders"] -->|"publish OrderPlaced"| Bus["Spring ApplicationEventPublisher"]
    Bus --> Notifications["notifications listener"]
    Bus --> Analytics["analytics listener"]
    Orders -->|"publish OrderCancelled"| Bus
~~~

If you only know the total number of events across the entire application, you still cannot answer:

- **Which module** is generating the most events?
- **Which event type** is spiking unexpectedly?
- How is the ratio of `OrderCancelled` to `OrderPlaced` within the same module changing?
- Did a new deployment abnormally change the **volume of published events**?

Therefore, Spring Modulith attaches **application module** and **event type** information to metrics. Filtering on these dimensions lets you observe interactions between application parts without stuffing full event payloads into dashboards.

**Signal scope:** this tracks **event publication** recorded by Spring Modulith's observability infrastructure. By default, it is not the number of completed listeners, records in the Event Publication Registry, messages delivered to an external broker outside the JVM, or committed transactions.

## 3. Two types of Spring Modulith event publication counters

Per Spring Modulith documentation, an application can record two metric streams:

| Group | Micrometer name | Meaning |
| --- | --- | --- |
| Aggregated counter | `module.events.published` | Counts event publications observed by Spring Modulith, sliceable by module and event type tags |
| Per-event dedicated counter | `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Counts a specific event type tied to a specific module; can be customized with extra tags from domain event properties |

Suppose you have module identifier `orders` and event class `OrderPlaced`. The dedicated counter name under this convention is:

~~~text
module.events.published.orders.OrderPlaced
~~~

Here:

- `orders` is the **module identifier** Spring Modulith assigns to the event.
- `OrderPlaced` is the **simple class name** of the event.
- Dots in the metric name follow Micrometer convention; when exported to Prometheus, names may be converted into another form per the registry's naming convention.

### 3.1. Do not add the two counters together

Both metrics can increment together from **a single publish**. The aggregated counter and the dedicated counter are **two views of the same data**, not two processing stages to sum up.

Hypothetical example after a run:

| Meter | Classification | Counter value |
| --- | --- | ---: |
| `module.events.published` | `orders` / `OrderPlaced` | 12 |
| `module.events.published` | `orders` / `OrderCancelled` | 3 |
| `module.events.published.orders.OrderPlaced` | `orders` | 12 |
| `module.events.published.orders.OrderCancelled` | `orders` | 3 |

In this example, **15 publications** across two types were observed, not `12 + 3 + 12 + 3 = 30`. These numbers are only for practicing how to read the metrics, not data from a live application.

### 3.2. What is a Counter?

A Micrometer `Counter` represents a quantity that **increases with each counted event**. Over an instance's lifetime, the counter value accumulates; after a process restart, an in-memory counter normally starts over from zero.

Therefore:

- A value of `100` at one instant means the instance/registry has recorded a certain number of events since the meter was created, **not the current rate**.
- To know “how many events per minute”, compute the rate of change across samples over time.
- In a multi-instance system, a dashboard showing system totals must aggregate the appropriate time series while handling restarts and disconnected instances.
- If observation is not enabled or an event bypasses the relevant instrumentation path, the counter may not appear.

## 4. Understanding the `module.identifier` and `module.event.type` tags

The aggregated counter `module.events.published` exposes the following **low-cardinality keys**:

| Official tag | Interpretation | Illustrative example |
| --- | --- | --- |
| `module.identifier` | Technical identifier of the application module associated with the event | `orders` |
| `module.name` | Display name of the application module | `Orders` |
| `module.event.type` | Type of event published | `OrderPlaced` |

These are the **key** names in Micrometer data. The actual value of `module.event.type` should be read from your application's response; do not assume it is always a simple class name or fully-qualified class name across all versions and exporters.

### 4.1. Module identifier is an architectural identifier

The module identifier typically corresponds to the application module name detected or configured by Spring Modulith, such as `orders`, `payments`, `notifications`. It is **not** the ID of a request or a business object.

~~~text
module.identifier = orders       ✅ finite set of values per module structure
module.identifier = ORD-102485  ❌ order ID, not a module name
~~~

In the example below, class `OrderPlaced` belongs to module `orders` and is published from code inside that same module. Seeing observed data tagged with `orders` is therefore expected. However, in systems with custom module detection or events published across intermediate layers, inspect actual metadata and tags rather than inferring the module identifier solely from the bean calling `publishEvent()`.

### 4.2. Event type represents the message type, not each instance

Suppose 1,000 different orders each construct `new OrderPlaced(orderId)`. All still belong to **one event type**. This lets metrics aggregate cleanly by event type:

~~~text
OrderPlaced("ORD-001") ──┐
OrderPlaced("ORD-002") ──┼─► module.event.type = OrderPlaced
OrderPlaced("ORD-003") ──┘
~~~

Putting `orderId` or `customerId` into tags creates huge numbers of time series and risks data leakage. When you need to locate a specific event, use logs with a correlation ID, traces, or the Event Publication Registry with proper access controls.

### 4.3. Dedicated counters have a different tag set than the aggregated counter

Per documentation, the dedicated counter `module.events.published.$moduleIdentifier.$simpleEventTypeName` includes by default:

| Tag | Meaning |
| --- | --- |
| `module.identifier` | Module associated with the event |
| `module.name` | Module display name |

Do not assume the dedicated counter also carries the `module.event.type` tag; **the event type is already embedded in the metric name**. If you want finer breakdown along a finite enum such as `priority=STANDARD/EXPRESS`, use the extension point dedicated to per-event-type counters shown later.

## 5. An observable business example

Suppose a Spring Boot application uses these modules:

~~~text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderPlaced.java
│   ├── OrderCancelled.java
│   └── OrderService.java
├── notifications
│   └── NotificationListener.java
└── analytics
    └── OrderAnalyticsListener.java
~~~

In the `orders` module, define the events and a priority classification with a **small set of values**:

~~~java
// com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

public record OrderPlaced(String orderId, Priority priority) {

    public enum Priority {
        STANDARD, EXPRESS
    }
}
~~~

~~~java
// com/example/shop/orders/OrderCancelled.java
package com.example.shop.orders;

public record OrderCancelled(String orderId) {}
~~~

The `orders` module publishes events using `ApplicationEventPublisher`:

~~~java
package com.example.shop.orders;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ApplicationEventPublisher events;

    public OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void placeOrder(String orderId, OrderPlaced.Priority priority) {
        // In a real system: validate and persist the order within a transaction.
        events.publishEvent(new OrderPlaced(orderId, priority));
    }

    public void cancelOrder(String orderId) {
        // In a real system: validate business rules and persist the status change.
        events.publishEvent(new OrderCancelled(orderId));
    }
}
~~~

This example only shows the **path for creating and publishing domain events**. It does not implement full persistence, transactions, or HTTP APIs; when building a real application, choose the publication timing to match data consistency requirements.

Once module observability is configured and events are recorded, we can analyze:

- Total events published by `orders`.
- Counts of `OrderPlaced` and `OrderCancelled` by the `module.event.type` tag or dedicated counters.
- Frequency of `OrderPlaced` over a time window.
- After customization, distribution of `OrderPlaced` by `priority`, if operationally valuable.

### 5.1. One event with multiple listeners: how is it counted?

Suppose `OrderPlaced` is published **once** but has two listeners:

~~~mermaid
sequenceDiagram
    participant O as orders
    participant B as ApplicationEventPublisher
    participant N as notifications
    participant A as analytics
    O->>B: publishEvent(OrderPlaced)
    Note over B: One publish tracked by event metrics
    B->>N: deliver OrderPlaced
    B->>A: deliver OrderPlaced
~~~

The publication counter must not be interpreted by default as **two successful handlings** just because there are two listeners. With the Event Publication Registry, a single publish can produce **multiple publication records per listener**; their lifecycles must be checked separately. The Spring Modulith metrics described above measure the **publish** side and do not replace full subscriber tracking.

## 6. Enabling Spring Modulith event metrics in Spring Boot

Module observation requires Spring Modulith observability and Micrometer metrics infrastructure. For a project using compatible Spring Boot/Spring Modulith BOMs, the convenient option is adding the Insight starter:

~~~xml
<!-- pom.xml: use appropriate dependency management to manage versions -->
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-insight</artifactId>
    <scope>runtime</scope>
</dependency>
~~~

This starter combines Actuator and Spring Modulith observability support. If the project only needs observability support without the full Insight starter, in Spring Modulith 2.x you can use:

~~~xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-observability-core</artifactId>
    <scope>runtime</scope>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
~~~

With Gradle, assuming appropriate version management is configured:

~~~groovy
dependencies {
    runtimeOnly "org.springframework.modulith:spring-modulith-starter-insight"
}
~~~

To write Java code using `ModulithEventMetricsCustomizer` in Spring Modulith 2.x, you may need to add the API artifact in **compile scope** (not just runtime):

~~~xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-observability-api</artifactId>
</dependency>
~~~

In Spring Modulith 1.x, artifact names may differ. Always inspect the dependency tree and documentation for your **actual version**, and do not arbitrarily mix artifacts from two major versions.

### 6.1. Allowing metrics reads in test environments

Spring Boot Actuator does not expose all endpoints over HTTP by default. Example configuration for a development environment:

~~~yaml
# application-dev.yml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,modulith"
~~~

Here:

- `/actuator/metrics` is used to **view Micrometer meters**.
- `/actuator/modulith` is used to view **module metadata and dependency graphs**.
- The two endpoints answer **two different questions**; the `modulith` endpoint is not where you inspect publication counters.

If Prometheus is needed, add the appropriate registry:

~~~xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
    <scope>runtime</scope>
</dependency>
~~~

And expose `prometheus` where the Prometheus server is allowed to scrape:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,modulith,prometheus"
~~~

With the registry and proper exposure in place, the scrape endpoint is `GET /actuator/prometheus`. In production, expose management endpoints only to monitoring systems or authorized users; security can be enforced via Spring Security, network policies, gateways, or a dedicated management port.

**Note:** Prometheus **does not require a tracing exporter** to collect counters. Tracing for span/trace observation is a separate pipeline, even though both can share Micrometer infrastructure.

## 7. Reading `module.events.published` via Actuator Metrics

After starting the application and publishing a few test events, begin with:

~~~bash
curl -i http://localhost:8080/actuator/metrics
~~~

The response lists currently registered metric names; meters registered lazily when events occur may **not appear in the list right after startup**. Publish real events first before concluding the configuration is broken.

Read the aggregated counter:

~~~bash
curl -i "http://localhost:8080/actuator/metrics/module.events.published"
~~~

A **simulated JSON response for learning how to read it**, after two event types have occurred:

~~~json
{
  "name": "module.events.published",
  "description": "Application module event publications",
  "measurements": [
    {
      "statistic": "COUNT",
      "value": 15.0
    }
  ],
  "availableTags": [
    {
      "tag": "module.identifier",
      "values": ["orders"]
    },
    {
      "tag": "module.name",
      "values": ["Orders"]
    },
    {
      "tag": "module.event.type",
      "values": ["OrderPlaced", "OrderCancelled"]
    }
  ]
}
~~~

Do not treat this response as a live snapshot from a real app. Description text, tag ordering, and `module.event.type` values depend on your actual version and configuration.

### 7.1. Filtering by module identifier

~~~bash
curl -i "http://localhost:8080/actuator/metrics/module.events.published?tag=module.identifier:orders"
~~~

The result is the publication counter matching the meter name and tag filter; if multiple event types belong to `orders`, the endpoint can **sum the measurements** of matching time series into one COUNT value.

### 7.2. Filtering by event type

Suppose the actual value in the response is `OrderPlaced`:

~~~bash
curl -i "http://localhost:8080/actuator/metrics/module.events.published?tag=module.event.type:OrderPlaced"
~~~

Use only the exact tag value observed in `availableTags`. If runtime returns a fully-qualified type name or another representation, substitute that value accordingly.

### 7.3. Filtering simultaneously by module and event type

~~~bash
curl -i "http://localhost:8080/actuator/metrics/module.events.published?tag=module.identifier:orders&tag=module.event.type:OrderPlaced"
~~~

Spring Boot Actuator applies both `tag=...` parameters **simultaneously** to narrow down matching meters. This is the direct way to answer “how many recorded `OrderPlaced` events has the `orders` module published?” at the current moment.

With multiple instances, the answer reflects only **the instance you queried**; for a system-wide view, use a metrics backend that scrapes all instances.

### 7.4. Reading per-type dedicated counters

~~~bash
curl -i "http://localhost:8080/actuator/metrics/module.events.published.orders.OrderPlaced"
~~~

The metric name in the URL here still uses **Micrometer's dotted format**, not a converted Prometheus name. The dedicated counter may have only `module.identifier` and `module.name`, plus any custom tags added by the application.

## 8. Analyzing metrics in Prometheus/Grafana

Spring Boot Actuator with `micrometer-registry-prometheus` exposes scrape data at:

~~~bash
curl -s http://localhost:8080/actuator/prometheus
~~~

Example scrape config on the Prometheus side:

~~~yaml
scrape_configs:
  - job_name: "shop-modulith"
    metrics_path: "/actuator/prometheus"
    scrape_interval: 15s
    static_configs:
      - targets: ["shop-app:8080"]
~~~

This is a single-instance example in a test network; `shop-app:8080` must be updated for your deployment environment.

Micrometer/Prometheus converts dotted metric names into Prometheus-friendly names, usually using underscores and a `_total` suffix for counters. Label names may also be converted from dots to underscores. **Before writing PromQL, check the actual series and label names in `/actuator/prometheus`**.

For example, **if** the exporter emits the series:

~~~text
module_events_published_total{
  module_identifier="orders",
  module_event_type="OrderPlaced",
  module_name="Orders"
} 12
~~~

then **illustrative PromQL queries matching the verified names** would be:

~~~promql
# Publications per second by module and event type (last 5 minutes)
sum by (module_identifier, module_event_type) (
  rate(module_events_published_total[5m])
)
~~~

~~~promql
# Increase in publications over 15 minutes per module
sum by (module_identifier) (
  increase(module_events_published_total[15m])
)
~~~

~~~promql
# Ratio of OrderCancelled/OrderPlaced for orders over 1 hour;
# clamp_min prevents division by 0.
sum(increase(module_events_published_total{
  module_identifier="orders",module_event_type="OrderCancelled"
}[1h]))
/
clamp_min(
  sum(increase(module_events_published_total{
    module_identifier="orders",module_event_type="OrderPlaced"
  }[1h])), 1
)
~~~

These queries apply only if the metric and label names match the illustration. In systems where the exporter normalizes Prometheus names differently, adjust them accordingly. Ratio formulas must be interpreted carefully: using `clamp_min(...,1)` avoids division by zero, though at low event volumes it can make ratios less meaningful; for production dashboards, consider showing “insufficient data” when the denominator is 0.

### 8.1. Why use `rate()` or `increase()`?

A counter never decreases within a process lifecycle, so plotting cumulative values does not directly show recent fluctuations. `rate()` and `increase()` evaluate changes over a time window and handle counter resets the way Prometheus supports.

When multiple instances publish events concurrently, calculate `rate()`/`increase()` on each series **before summing**; this standard rule avoids breaking counter-reset detection.

### 8.2. Suggested dashboard panels

| Chart | Grouping | Operational question |
| --- | --- | --- |
| Event publications/s | `module.identifier` | Which module is publishing the most events? |
| Event publications/s by type | `module.identifier` + `module.event.type` | Which event is surging unusually? |
| Business event type ratio | Same module, pick two event types | Is a business state transition behaving abnormally? |
| Pre/post-deployment comparison | Same event type, same environment | Did the new release increase or drop publications? |

If a new event type appears, simultaneously check the contract, publishing code, and corresponding listeners. A metric increase does not prove downstream processing is healthy; a drop does not automatically prove the app is broken.

## 9. Customizing dedicated counters with `ModulithEventMetricsCustomizer`

Spring Modulith provides an extension point to add tags to the counter of **a specific event type**. This is the right place to classify by bounded domain values, such as priority levels STANDARD/EXPRESS.

In the current API, `ModulithEventMetricsCustomizer` lives in `org.springframework.modulith.observability`. Using the `OrderPlaced` record from section 5, you can write:

~~~java
package com.example.shop;

import com.example.shop.orders.OrderPlaced;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;

@Configuration(proxyBeanMethods = false)
class EventMetricsConfiguration {

    @Bean
    ModulithEventMetricsCustomizer orderEventMetricsCustomizer() {
        return metrics -> metrics.customize(
            OrderPlaced.class,
            (event, counter) -> counter.tags(
                "priority",
                event.priority().name()
            )
        );
    }
}
~~~

This snippet demonstrates using `customize(Class<T>, BiConsumer<T, Counter.Builder>)`. Make sure to import `spring-modulith-observability-api` in compile scope for your Spring Modulith line and align event package/class names with your project.

Assuming `priority` is an enum with **two** values, the number of time series grows in a controlled way:

~~~text
module.events.published.orders.OrderPlaced
  module.identifier=orders, priority=STANDARD

module.events.published.orders.OrderPlaced
  module.identifier=orders, priority=EXPRESS
~~~

Do not do:

~~~java
// Avoid: each new orderId can create a new time series.
counter.tags("orderId", event.orderId());
~~~

**Cardinality** is the number of possible tag-value combinations. With 20 modules × 30 event types × 3 priority levels × 5 environments, combinations multiply quickly; adding per-event order IDs, customer IDs, or timestamps can overload the registry and metrics backend.

### 9.1. Two tag-addition mechanisms are not the same

| Approach | Scope | When to use? |
| --- | --- | --- |
| `ModulithEventMetricsCustomizer` | Customizes the counter for a **specific event type**, with access to event fields | When categorizing priority, channel, or low-cardinality domain enums |
| `management.metrics.tags.*` / common tags | Applies environment tags across managed meters | When distinguishing environment, region, or service |

Adding event-specific tags to the **dedicated counter** does not guarantee the aggregated counter `module.events.published` receives those tags. Verify both meters after configuring.

## 10. What do metrics tell you about modular architecture?

Spring Modulith uses the module graph to represent static relationships, Actuator to expose module metadata, event metrics to count publications, tracing to follow executions, and context propagation to connect calls across thread/process boundaries.

~~~mermaid
flowchart TB
    Architecture["Module graph<br/>orders → payments, notifications → orders"]
    Actuator["GET /actuator/modulith<br/>architectural metadata"]
    Publisher["orders.publish(OrderPlaced)"]
    Counter["module.events.published<br/>identifier + event type"]
    Listener["notifications listener"]
    Trace["Trace / module entry spans<br/>execution over time"]
    Registry["Event Publication Registry<br/>per-listener state"]
    Architecture -.-> Actuator
    Publisher --> Counter
    Publisher --> Listener
    Listener -.-> Trace
    Listener -.-> Registry
~~~

Signal sources:

| Source | What it proves | What it does not prove |
| --- | --- | --- |
| Module graph / `/actuator/modulith` | Modules and outgoing dependencies recognized in the build | Whether any specific event was published |
| `module.events.published` | Publish counter incremented by module and type | Whether listeners received or committed successfully |
| Per-event-type dedicated counter | Publications of a specific event type, optionally split by bounded domain tags | Payload, order ID, or outcomes across all listeners |
| Module entry spans / distributed tracing | Instrumented execution segments recorded in traces | Full static dependency set or unsampled events |
| Event Publication Registry | Publications to transactional listeners and processing status depending on backend/lifecycle | Identical counting semantics to the aggregate counter |

An event type in module `orders` can be received by a listener in `notifications`. When reading metrics, the tag `module.identifier=orders` describes **the module associated with the event source**; do not assume it means the listener module finished processing. To analyze listeners, inspect the event registry, logs, and listener trace spans with correlation IDs.

## 11. Interpreting numbers in special situations

### 11.1. Multiple listeners for the same event

One publish can trigger multiple listeners. The publish counter does not turn into a listener success counter. If you need a processing success rate, the numerator and denominator must share **the same unit and semantics**—for example, completed publication records over total publication records dispatched to listeners, rather than dividing “successful listener runs” by “published events” when one event has multiple listeners.

### 11.2. Asynchronous listeners

The event publication metric may already increment at publish time while the listener is still waiting in an executor queue or for transaction commit. If a listener runs seconds or minutes later, the metric itself cannot provide **end-to-end latency**. You need processing duration metrics, trace spans, or timestamps from the publication registry; context propagation preserves correlation where applicable.

### 11.3. Failing listeners and event retries

One initial publish can lead to multiple listener attempts. Retrying a listener from the Event Publication Registry does not mean a new domain event publication with the same semantics occurred. Do not treat `module.events.published` as a “retry count” without verifying the current version's instrumentation code. Track publication lifecycles separately.

### 11.4. Rollback or publishing before aborting a transaction

Calling `publishEvent(...)` and successfully committing a transaction are two different concepts. The counter describes publication activity recorded by instrumentation; it does not guarantee the business transaction committed, the database persisted changes, or downstream systems processed it. Whether dispatch/listeners actually run before or after commit depends on annotations and transaction policy.

### 11.5. Duplicate class names across modules

Two events sharing the simple class name `Completed` in different modules can produce dedicated counters with the same trailing name segment but different module prefixes. For the aggregated counter, always check both `module.identifier` and the actual `module.event.type` value. To avoid confusion in event contracts, choose clear event names and check the package/type format emitted by your version.

### 11.6. Counter drops after deployment

Counters are cumulative values tied to the registry/process lifecycle. Restarting an instance can reset counts to 0; dashboards should compute `rate()` or `increase()` and handle resets. Comparing raw absolute COUNT values across two different runs over time is usually meaningless.

## 12. Diagnosing missing metrics

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `/actuator/metrics` returns 404 | Endpoint not exposed, missing Actuator, or wrong port/base path | Check dependencies, `management.endpoints.web.exposure.include`, management port |
| `/actuator/metrics` returns 401/403 | Management endpoint is secured | Use authorized credentials; keep security enabled in real environments |
| Other metrics exist, but `module.events.published` is missing | No instrumented domain event published yet, missing Modulith observability, or different runtime module detection | Trigger a test publish flow; inspect dependencies, module metadata, and logs |
| Aggregated counter exists, but type query returns nothing | `module.event.type` value differs from guessed string | Inspect `availableTags` and filter by the actual value |
| Querying dedicated counter returns 404 | Wrong module name or simple event type, or event has not occurred yet | Fetch the list of meter names first, then build the exact name |
| Prometheus does not see the metric | Missing Prometheus registry, scrape endpoint not exposed, scrape failure, or renamed metric | Check `/actuator/prometheus` and target health in Prometheus |
| Count is higher than expected | Event published multiple times, listeners/other code also publishing, multiple instances, or both metric types summed together | Inspect publish sources, tags, instances, and aggregation queries |
| Count is lower than expected | Not all events hit instrumentation, filtered/disabled registry, unscraped instance, or counter reset | Inspect each instance separately along with publish flow and config |
| One type has huge numbers of series | Customizer added IDs/timestamps or too many custom tags | Remove high-cardinality tags; use enums or put details in logs/traces |
| Event metric increases, but listener spans are missing | Tracing unconfigured, sampling, async listener lost context, or not instrumented | Check tracing/propagation independently and event registry if configured |

When troubleshooting, check in order: **dependencies → actual event publication → meter in Actuator → exporter/registry → dashboard query**. This separates metric-recording issues from retrieval or display issues.

## 13. Lab: filtering metrics by module identifier and event type

**Context:** a Spring Boot application has an `orders` module publishing `OrderPlaced` and `OrderCancelled`, and a `notifications` module listening to `OrderPlaced`. The goal is to prove that counters reflect **publish**, allow slicing by module/type, and preserve reasonable cardinality.

Steps:

1. Add the Spring Modulith Insight starter or observability-core and Spring Boot Actuator matching your version.
2. Expose `health,metrics,modulith` in a test profile with appropriate security settings.
3. Trigger `OrderPlaced` 10 times (6 `STANDARD` and 4 `EXPRESS`), then trigger `OrderCancelled` 2 times. Keep actual publish counts verifiable.
4. Call `/actuator/metrics` and confirm `module.events.published` is registered.
5. Fetch `/actuator/metrics/module.events.published`, record values in `availableTags`, then filter by `module.identifier=orders` and the actual `module.event.type` tag.
6. Read each dedicated counter. Compare published event counts per type **without adding** the aggregated counter on top.
7. Add `ModulithEventMetricsCustomizer` to split `OrderPlaced` by `priority`, and verify STANDARD/EXPRESS values on the dedicated counter.
8. If Prometheus is available, inspect actual series names and plot growth rate over a time window.
9. Force the `notifications` listener to fail in a test environment, then explain why the publish counter can still increase even though the listener failed; inspect registry/tracing to understand the difference.

**Expected** results table template **assuming no extra publishes and no restarts**:

| Readout | Expected count | What to prove |
| --- | ---: | --- |
| `module.events.published`, filtered by `orders` | 12 | Counts events published by the observed module |
| Same meter, filtered by `OrderPlaced` | 10 | Can split by event type |
| Same meter, filtered by `OrderCancelled` | 2 | Other types have separate counts |
| Dedicated counter for `OrderPlaced`, `priority=STANDARD` | 6 | Custom tag has a finite set of values |
| Dedicated counter for `OrderPlaced`, `priority=EXPRESS` | 4 | Both priority branches sum to 10 |

**Note:** this is an *expected self-check* table, valid only if the flow runs the exact publish counts, instrumentation is active, and no stray test events of the same type occur. For `/actuator/metrics`, values reflect only the queried instance.

**Pass criteria:** accurately explain the relationship between aggregated and dedicated metrics, filter cleanly across both module and event dimensions, write a time-window query, and explain why publish count does not equal successful processing count.

## 14. Review questions

1. Are `module.events.published` and `module.events.published.orders.OrderPlaced` two separate publishes?
2. When filtering by `module.identifier=orders`, what does `orders` represent?
3. Which tag identifies the event type in the aggregated counter? Must the dedicated counter also have that tag?
4. If an event has two listeners, must the publish counter increment twice?
5. Why is `orderId` a poor choice as a metric tag?
6. Why should operational dashboards compute `rate()` or `increase()` instead of comparing raw COUNT values across non-equivalent intervals?
7. How do you distinguish missing metrics caused by no events from Prometheus failing to scrape?
8. If a listener fails while the publication metric increases, which tools tell you whether publications are still in progress or failed?

**Answer hints:** (1) No, they are two statistical views; (2) the module Spring Modulith associates with the event source, not an order ID; (3) `module.event.type`, while the dedicated counter distinguishes type via its metric name; (4) no, publishing and per-listener handling are two separate things; (5) high cardinality and sensitive data; (6) counter resets and time-window variations; (7) compare meters directly in Actuator against scrape/targets in Prometheus; (8) Event Publication Registry, logs, and tracing.

## 15. Takeaways

With Spring Modulith, **metrics by module identifier and event type** answer *which module is publishing which event types, and at what frequency*. The aggregated counter `module.events.published` uses tags `module.identifier`, `module.name`, and `module.event.type`; the dedicated counter `module.events.published.$moduleIdentifier.$simpleEventTypeName` is convenient for adding a small set of low-cardinality business tags.

Inspect counters via `/actuator/metrics` before writing PromQL; use the exporter's actual series and tag names when querying Prometheus. Combine with the **module graph** and `/actuator/modulith` to verify architectural boundaries, with **traces/context propagation** to follow execution, and with the **Event Publication Registry** to check event handling outcomes. These signals complement one another yet measure **different stages**.

### References

- [Spring Modulith – Production-ready Features: Observability Metrics](https://docs.spring.io/spring-modulith/reference/production-ready.html) — the two counters, tags, and `ModulithEventMetricsCustomizer` examples.
- [Spring Modulith – ModulithEventMetricsCustomizer API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetricsCustomizer.html).
- [Spring Modulith – ModulithEventMetrics API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetrics.html).
- [Spring Boot – Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — meter names, `tag=KEY:VALUE` queries, Prometheus, and naming conventions.
- [Spring Boot – Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) — HTTP exposure, access, and security.
- [Spring Modulith – Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html) — event listeners and the Event Publication Registry.

> **Version note:** this lesson uses metric/tag names from current Spring Modulith; dependency artifacts, export formats, and some tag values may differ depending on the Spring Boot, Micrometer, and Spring Modulith versions in use. In operations, always match documentation against your project's BOM and live application responses. Content prepared for STEP 4; technical QA will be handled in the next step.
