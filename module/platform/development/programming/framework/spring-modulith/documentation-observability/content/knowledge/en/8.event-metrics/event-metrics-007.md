# `module.event.type` and analytical meaning

## 1. Problem statement: knowing which events are being published

A Spring Boot application using **Spring Modulith** typically consists of multiple *application modules* within a single process. For instance, an e-commerce system has an `orders` module publishing `OrderPlaced`, an `inventory` module receiving it to reserve stock, and `notifications` receiving it to send alerts. As transaction volume rises, operations teams need to distinguish:

- Is the number of **published** events rising or falling?
- **Which type** of event accounts for most of the traffic?
- Which **application module** is the event associated with?
- After an event is published, are listeners actually processing it successfully?

Spring Modulith provides Micrometer-based **event metrics**. Among these, **`module.event.type` is a tag (low-cardinality key) representing the type of event published** on the aggregated `module.events.published` metric. This label lets you slice event traffic by *event type* instead of looking only at one application-wide counter.

Within the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** learning module, the broader goal is combining the module graph, architecture documentation, Actuator, event metrics, tracing, and context propagation to verify that the running system honors design boundaries. This lesson dives into the analytical meaning of `module.event.type`, how to read counters, how to query by module, and which conclusions **cannot** be drawn solely from published event counts.

> Key point: `module.event.type` tells you **which event was recorded as published**. It does not describe a specific event's payload, does not reflect listener processing status, and does not provide consumer success rates on its own.

## 2. Where does `module.event.type` appear in telemetry data?

Per Spring Modulith's **Observability Metrics** documentation, the framework provides two counter forms for tracked domain event publications:

| Micrometer Meter | Function | Documented low-cardinality keys |
| --- | --- | --- |
| **`module.events.published`** | Aggregated counter of domain event publications | `module.event.type`, `module.identifier`, `module.name` |
| **`module.events.published.$moduleIdentifier.$simpleEventTypeName`** | Dedicated counter for a specific event type in a module; supports custom tags | `module.identifier`, `module.name` |

Hypothetical example where `orders` publishes `OrderPlaced` and `OrderCancelled`:

```text
Micrometer meter: module.events.published
  module.identifier = orders
  module.name       = Orders
  module.event.type = OrderPlaced
  COUNT             = 420

Micrometer meter: module.events.published
  module.identifier = orders
  module.name       = Orders
  module.event.type = OrderCancelled
  COUNT             = 20
```

And a per-event-type dedicated counter:

```text
Micrometer meter (illustrative): module.events.published.orders.OrderPlaced
  module.identifier = orders
  module.name       = Orders
  COUNT             = 420
```

These are **simulated numbers and display formatting**. Exact tag names/values must be verified in your running registry; `$simpleEventTypeName` refers to the event type's short name, whereas the event type string on the aggregated metric comes from `availableTags` or live system output. Specifically, **the aggregated metric and the per-event metric are two perspectives on the same publish activity**: do not sum both and conclude there were 840 events.

### 2.1. The three labels of the aggregated counter

| Label | Interpretation | Analytical meaning |
| --- | --- | --- |
| **`module.event.type`** | Type of event published | Classifies `OrderPlaced`, `OrderCancelled`, `PaymentCaptured`… |
| **`module.identifier`** | Technical ID of the application module | Groups metrics by module; cross-checks module model / Actuator |
| **`module.name`** | Module name | Aids dashboard display and readability |

`module.event.type` is **a value describing the event's class/type**, distinct from `eventId`, `orderId`, or a business field inside the payload. It also differs from `module.identifier`: one `orders` module can emit many event types. Conversely, when analyzing large systems, multiple modules might use event types with identical short names; filter by module ID as well to avoid misattributing the data source.

## 3. Why must event type stay low-cardinality?

An event type typically maps to a **Java data type** with a relatively stable set of names, such as `OrderPlaced`, `OrderCancelled`, `StockReserved`. Because the number of event types in an application is usually bounded, `module.event.type` serves as a useful **low-cardinality key** for metrics.

Compare:

| Tag value | Potential value count | Suitable as a metric label? |
| --- | --- | --- |
| `module.event.type=OrderPlaced` | Number of defined event types, relatively small | Usually yes |
| `module.identifier=orders` | Number of application modules | Yes |
| `sales.channel=WEB/MOBILE/PARTNER` | Small-value enum | Possibly, after evaluation |
| `orderId=9f3…` | One value per order | No |
| `customerEmail=…` | Nearly one per customer; also privacy risk | No |
| `exceptionMessage=…` | Diverse, unbounded messages | No |

Putting a dynamic value into a tag causes Micrometer/Prometheus to create **a new time series per label combination**. For instance, 3 modules × 12 event types × 3 sales channels already creates many series; attaching hundreds of thousands of `orderId`s makes series counts explode. Instead of placing transaction IDs in metrics, use logs/traces and correlation IDs under proper data governance.

Even when `module.event.type` starts small, its count can bloat if a system generates event classes dynamically, embeds business data into type names, or adds event types unchecked. Monitor **the list of newly appearing values**, not just total publish counts.

## 4. Illustrating a domain event flowing across modules

Suppose `orders` owns the `OrderPlaced` event contract and publishes it after placing an order; `inventory` and `notifications` have matching listeners.

```mermaid
flowchart LR
    Client[HTTP POST /orders] --> Orders[orders: create order]
    Orders -->|publish OrderPlaced| Event[Spring application event]
    Event --> Inventory[inventory: reserve stock]
    Event --> Notifications[notifications: send alert]
    Orders -.-> Counter[Counter: module.events.published]
    Counter --> Label[module.event.type = OrderPlaced]
```

**The counter observes publication**, not how many times each listener is invoked. One publish of `OrderPlaced` by `orders` can trigger *two* distinct listeners. Thus:

```text
1 OrderPlaced publish
    -> module.events.published increments per instrumented publication activity
    -> inventory listener may run 1 time
    -> notifications listener may run 1 time
    -> each listener may retry or fail independently
```

You cannot deduce that two events were published just because two listeners received the same event. Similarly, an **HTTP 200** returned for the order creation request does not prove asynchronous listeners have finished.

### 4.1. Example public event contract

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId, SalesChannel channel) { }
```

```java
package com.example.shop.orders;

public enum SalesChannel {
    WEB, MOBILE, PARTNER
}
```

`OrderPlaced` belongs to the `orders` module's public API. `SalesChannel` is an enum used later to demonstrate customizing a metric with a low-value-set label.

Example publishing service:

```java
package com.example.shop.orders;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final ApplicationEventPublisher publisher;

    public OrderService(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    @Transactional
    public void placeOrder(UUID orderId, SalesChannel channel) {
        // Persist order inside the current transaction.
        publisher.publishEvent(new OrderPlaced(orderId, channel));
    }
}
```

And the `inventory` module registers a listener:

```java
package com.example.shop.inventory;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ReserveStockOnOrderPlaced {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Reserve stock; implementation must be idempotent by orderId.
    }
}
```

This example illustrates the processing flow without full business persistence/transaction logic. `@ApplicationModuleListener` demonstrates event integration via a module listener. When analyzing metrics, keep **the publishing module** and **the handling listener module** separate: publication metrics tell you what the system recorded at publish time, whereas listener outcomes require other observability sources.

## 5. Enabling Spring Modulith event metrics

To obtain these metrics, the application needs observability components compatible with your Spring Modulith version. Spring Modulith 2.2 documentation illustrates the starter providing Actuator and observability support:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-insight</artifactId>
    <scope>runtime</scope>
</dependency>
```

The starter enables the relevant integrations. Without the starter, Spring Modulith 2.2 uses `spring-modulith-observability-core` at runtime; when writing Java code to **customize** event metrics, you need `spring-modulith-observability-api` on the compile classpath. In older versions, artifact names and configuration may differ, so use a compatible BOM/version set and read documentation for your exact release branch.

To inspect metrics via Spring Boot Actuator, ensure Actuator infrastructure is present and endpoints are configured in development. For Prometheus, add the appropriate registry:

```xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
    <scope>runtime</scope>
</dependency>
```

Example `application.yml` for a **dev environment**:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus,modulith
```

`/actuator/metrics` lets you inspect Micrometer meters; `/actuator/prometheus` provides the exposition format for Prometheus when the registry is present. In production, restrict management port/network access and authorization rather than leaving architectural metadata and metrics public unnecessarily.

**Verification note:** metrics tied to event publication may appear only after the application **actually publishes a supported/instrumented event**. Right after startup before running the order flow, not seeing the metric name yet is not enough to conclude configuration failed.

## 6. Reading `module.event.type` via Actuator

After invoking the order placement flow a few times in dev, list available meters:

```bash
curl -sS http://localhost:8080/actuator/metrics | jq .
```

Inspect the aggregated meter:

```bash
curl -sS http://localhost:8080/actuator/metrics/module.events.published | jq .
```

The response below is **illustrative JSON showing the Actuator metrics response format**, not a snapshot from a real system:

```json
{
  "name": "module.events.published",
  "description": null,
  "baseUnit": null,
  "measurements": [
    { "statistic": "COUNT", "value": 440.0 }
  ],
  "availableTags": [
    {
      "tag": "module.event.type",
      "values": ["OrderPlaced", "OrderCancelled"]
    },
    {
      "tag": "module.identifier",
      "values": ["orders"]
    },
    {
      "tag": "module.name",
      "values": ["Orders"]
    }
  ]
}
```

Actuator lists `availableTags` so operators know **which labels and values are currently recorded**. In another runtime build, `module.event.type` values might differ from short illustrative names—such as full type names depending on how the framework formats them; always use **actual values** when filtering. `COUNT=440` in the example is the sum of matching measurements, not the number of successful listener executions.

### 6.1. Filtering by event type

```bash
curl -sS \
  'http://localhost:8080/actuator/metrics/module.events.published?tag=module.event.type:OrderPlaced' \
  | jq .
```

Combine module and event type filters by repeating the `tag` parameter:

```bash
curl -sS \
  'http://localhost:8080/actuator/metrics/module.events.published?tag=module.identifier:orders&tag=module.event.type:OrderPlaced' \
  | jq .
```

Replace `OrderPlaced` with the exact value found in your application's `availableTags`. Over HTTP, query parameters, special characters, or proxies may require URL encoding; management paths may also change with `management.endpoints.web.base-path` and `management.server.port`.

### 6.2. Reading the dedicated counter for a single event

Spring Modulith also provides a counter named after the module identifier and event type name. Illustrative example:

```bash
curl -sS \
  'http://localhost:8080/actuator/metrics/module.events.published.orders.OrderPlaced' \
  | jq .
```

This is an **example counter name** following documented conventions. Do not assume every event in every version is recorded under that exact name without checking the live meter list. Dedicated counters are particularly useful when attaching business tags via `ModulithEventMetricsCustomizer`.

## 7. Analyzing with Prometheus and Grafana

When using the Micrometer Prometheus registry, metric and label names are converted to Prometheus conventions, usually turning dots into underscores and adding a counter suffix. For example, **suppose** the system actually exposes:

```text
module_events_published_total{
  module_identifier="orders",
  module_name="Orders",
  module_event_type="OrderPlaced"
} 420
```

This is **illustrative only**. Check `/actuator/prometheus` to confirm the exact series and label names produced by Micrometer's naming convention before building dashboards or alerts. The PromQL queries below assume `module_events_published_total` and labels `module_event_type` and `module_identifier` exist as illustrated.

### 7.1. Event publication rate by type

```promql
sum by (module_event_type) (
  rate(module_events_published_total[5m])
)
```

`rate(...[5m])` turns a monotonically increasing counter into **average publications per second** over a five-minute window while handling counter resets. For per-minute rates, multiply by `60`:

```promql
60 * sum by (module_event_type) (
  rate(module_events_published_total[5m])
)
```

This makes it easy to spot which event type spiked or shifted after a deployment. The unit after multiplying by `60` is **publications/minute**.

### 7.2. Analyzing one event type by module

```promql
sum by (module_identifier) (
  rate(module_events_published_total{module_event_type="OrderPlaced"}[5m])
)
```

This query groups `OrderPlaced` publications by module ID. It does not mean each module in the result is a listener receiving `OrderPlaced`; `module.identifier` reflects the module associated with the publication activity per actual instrumentation. If investigating consuming modules, add metrics/logs for listeners or the Event Publication Registry.

### 7.3. Publications over one hour

```promql
sum by (module_event_type) (
  increase(module_events_published_total[1h])
)
```

`increase` estimates events recorded over a time interval. Results may be fractional due to Prometheus interpolation and sampling; never treat it automatically as an exact audit count. For business or financial reconciliation, rely on trusted business records/transactions.

### 7.4. Share of a single event type

Suppose you need to estimate `OrderCancelled`'s share among observed event publications:

```promql
100 *
sum(rate(module_events_published_total{module_event_type="OrderCancelled"}[10m]))
/
sum(rate(module_events_published_total[10m]))
```

This is the **share of event publications**, not by default an “order cancellation rate”. One order might emit multiple events of the same type in different situations—for instance, re-emitted events, producer retries, or multiple related event streams. To measure order cancellation rate over total orders, define the **business unit**, denominator, and domain-level deduplication policy.

When the denominator is 0, the query may return unusable values or empty series. Dashboards and alerts must handle zero-traffic periods to avoid false alarms.

## 8. Business and operational questions `module.event.type` helps answer

| Question | How to use `module.event.type` | Interpretation limit |
| --- | --- | --- |
| Which event type accounts for most traffic? | `sum by (module_event_type)` of `rate` | More events does not mean more successful orders |
| Did a new event type appear after deploy? | Compare label/type lists across versions | A new event may simply be an approved new feature |
| Did `OrderCancelled` spike suddenly? | Track `rate`/`increase` for that event type | Divide by order count, cohort, or channel to judge business impact |
| Is `orders` still publishing expected events? | Filter `module_identifier=orders` and expected event type | Missing events may reflect zero traffic or uninstrumented metrics |
| Why is consumer backlog growing? | Compare published rate against actual completion/backlog | Publish counters do not identify which listener is slow |
| Did refactoring break an event contract? | Compare event type names before/after, cross-check module graph and tests | Metrics do not replace contract, schema, and backward-compatibility checks |
| Are rising events causing higher latency? | Combine event rate with tracing, DB metrics, and listener duration | Time correlation alone does not prove causation |

For reliable analysis, keep **the same deployment version, same module scope, and same time window**. If a new release renames an event Java class, `module.event.type` may change and historical dashboards will need updated mappings. A label change does not necessarily mean the system is publishing fewer events.

## 9. Publication metrics differ from listener completion, retry, and failure

This is the most critical distinction when using `module.event.type` in operations:

```mermaid
flowchart TD
    P[Producer publishes OrderPlaced] --> M[Publication counter + module.event.type]
    P --> D[Event publication/delivery]
    D --> L1[inventory listener]
    D --> L2[notifications listener]
    L1 --> O1{Outcome}
    L2 --> O2{Outcome}
    O1 -->|success| C1[Completed]
    O1 -->|failure| F1[Failed / retry policy]
    O2 -->|success| C2[Completed]
    O2 -->|failure| F2[Failed / retry policy]
```

In Spring Modulith, the **Event Publication Registry** is a complementary mechanism that records publications to transactional listeners and tracks processing progress when matching persistence is configured. Depending on version, the registry supports multiple states, resubmission operations, and storage backends. The default event metrics described here are **not** a registry status table or a listener error counter.

| Data source | What it answers | What it cannot answer alone |
| --- | --- | --- |
| `module.events.published` + `module.event.type` | How many publications were instrumented, and of which event types? | How many consumers succeeded? |
| Dedicated metric `module.events.published.<module>.<event>` | Publications of one event type, optionally with business tags | Processing duration of each listener |
| Event Publication Registry | Publications persisted for processing state tracking | Average throughput/rate unless aggregated into metrics |
| Custom listener duration/error metrics | Which listener is slow or failing? | Application-wide published events if producer is unmeasured |
| Correlated traces/logs | Where a single execution traveled, and which step threw an error? | Exact full totals when traces are sampled |

Because one event can have multiple listeners, you cannot simply compute **`published_count - completed_count`** to infer backlog when both counts have different units. To measure backlog, **define publications per listener**, persistence timestamps, terminal states, retries, and retention policies. For events subject to redelivery or replay, listeners must also be **idempotent** using an appropriate business identifier.

A listener completing successfully does not by itself prove external side effects like sending an email or writing to a third-party system happened *exactly once*. Verifying that requires external idempotency/acknowledgment mechanisms beyond publish metrics.

## 10. Safely customizing per-event metrics

Spring Modulith provides `ModulithEventMetricsCustomizer` to customize counters for **a specific event type**. Example adding a sales channel with a bounded set of values:

```java
package com.example.shop.config;

import com.example.shop.orders.OrderPlaced;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;

@Configuration
class EventMetricsConfiguration {

    @Bean
    ModulithEventMetricsCustomizer eventMetricsCustomizer() {
        return metrics -> metrics.customize(OrderPlaced.class,
            (event, counter) -> counter.tag(
                "sales.channel", event.channel().name()
            )
        );
    }
}
```

In this example, `event.channel()` only takes one of three enum values (`WEB`, `MOBILE`, `PARTNER`), making it far safer as a metric tag than `event.orderId()`. Customization applies to **the event's dedicated counter** per the framework API; do not assume custom tags automatically appear on the aggregated `module.events.published` counter.

In Spring Modulith 2.2, when compiling code using the interface above without pulling the API transitively via project setup, declare:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-observability-api</artifactId>
</dependency>
```

**Cardinality risk:** never put `orderId`, `customerId`, email, phone number, or error messages into counter tags. Even with enum values, calculate the total product across tag dimensions to keep time-series counts within your monitoring budget.

When global naming/conventions for observability telemetry need adjustment, Spring Modulith provides `ModulithObservationConvention` per version API; do not arbitrarily rename default tags if team dashboards and queries depend on them. Convention changes should always be paired with verifying actual exported metrics post-deployment.

## 11. Returning from event metrics to verify module architecture

`module.event.type` aids operational analysis, yet cannot by itself prove dependency boundaries are sound. A combined verification workflow:

1. **Static model:** use `ApplicationModules.of(ShopApplication.class)`, `modules.verify()`, and `Documenter` to establish modules, API boundaries, and dependencies.
2. **Runtime build metadata:** `GET /actuator/modulith` cross-checks module names, base packages, and outgoing dependencies for the running build.
3. **Event metrics:** inspect which event types were published, which modules emitted them, and their rates over time via `module.event.type`.
4. **Tracing:** inspect module entry spans carrying `module.identifier`, `module.name`, `module.invocation-type`, and `module.method` to observe instrumented execution points.
5. **Event Publication Registry and logs:** confirm whether specific publications/listeners completed, failed, or require retries under the configured mechanism.
6. **Context propagation:** verify trace/correlation across executors or asynchronous event handlers. The consuming site must carry the target module's identity when observed, even though the producer lives in another module.

Example where `notifications` listens to `OrderPlaced` declared in `orders`:

```mermaid
flowchart LR
    N[notifications] -->|dependency EVENT_LISTENER| O[orders]
```

In the **module graph**, the static dependency direction can be `notifications -> orders` because the listener references the event class. In the **runtime flow**, `orders` is the producer and `notifications` is the consumer. The `module.event.type=OrderPlaced` metric on the publish side and a listener span in `notifications` describe **two different phases**; they do not contradict each other.

A change in event types or a spike in publish counts can signal the need for an architecture review, yet **is not automatically a module violation**. To establish a violation, inspect contracts, dependencies, and source-code verification results.

## 12. Common interpretation and configuration mistakes

| Symptom or claim | Possible cause | How to resolve |
| --- | --- | --- |
| `GET /actuator/metrics/module.events.published` returns `404` | No event published yet, meter not created, missing instrumentation, or unexposed endpoint | Trigger a use case with events; verify dependencies, `metrics` exposure, and registry |
| Publish counts exist, but no listener success count | This metric measures publication only | Add a registry and measure listener completion/error/duration separately |
| `module.event.type` does not match guessed string `OrderPlaced` | Version/type formatting differs | Inspect `availableTags` and actual labels before writing queries |
| PromQL returns no data | Metric/label names altered by Prometheus naming, not scraped yet, or wrong time range | Check `/actuator/prometheus` and Prometheus targets |
| Dashboard counts double | Summing aggregated counter with per-event dedicated counters | Pick a single source for the same count |
| Event-derived cancellation rate looks abnormally high | One order may emit multiple events or be republished | Define denominator by domain and deduplicate by business ID |
| Label count explodes | Customizer attaches dynamic IDs or payload data as metric tags | Use enums / finite value sets; move IDs to logs/traces |
| Counter drops to 0 after restart | Per-process/instance cumulative counter resets | Use `rate`/`increase` instead of subtracting raw counters across timestamps |
| Module ID in metrics differs from Actuator | Different build, mapping, or instrumentation version | Cross-check module model, version, and custom conventions |
| Event consumption missing from traces | Async listener did not propagate context, sampling, or missing instrumentation | Check executor, propagation, span links, and correlation |
| New event type appears after deploy | Class renamed, contract updated, or new feature | Review compatibility and update dashboards intentionally |

Another common mistake is treating **total publishes as business transaction volume**. If a single order triggers both `OrderPlaced` and `OrderPaymentRequested`, two counters increment for only one order. To report created orders, use a dedicated business metric or transaction data.

## 13. Lab: analyzing `OrderPlaced` and `OrderCancelled`

**Context:** the `shop-app` application contains `orders`, `inventory`, and `notifications`. The `orders` module publishes two event types, and listeners in other modules handle them independently. You need to confirm event types, explain publish rates, and inspect processing delays/failures using complementary sources.

| Step | Action | Pass criteria |
| --- | --- | --- |
| 1 | Enable Spring Modulith Insight/Observability matching your version | Runtime has event publication instrumentation active |
| 2 | Expose Actuator metrics in dev | `/actuator/metrics` is queryable |
| 3 | Publish many `OrderPlaced`, fewer `OrderCancelled` | Aggregated counter appears after activity occurs |
| 4 | Inspect `availableTags` | Determine actual values of `module.event.type` and `module.identifier` |
| 5 | Filter metric via `tag=module.event.type:…` | Read `COUNT` for each event type |
| 6 | Check `/actuator/prometheus` | Confirm normalized metric/label names before writing PromQL |
| 7 | Plot `rate` by event type in Grafana | Observe `OrderPlaced`/`OrderCancelled` changes over time |
| 8 | Trigger a controlled failure in one listener | Confirm publish counter still cannot prove listener success/failure |
| 9 | Cross-check Event Publication Registry/logs/traces | Identify failing listener, status, or retries per configuration |
| 10 | Verify custom label `sales.channel` | Bounded values only, no order IDs attached |

### 13.1. Self-check questions

1. **What is `module.event.type`?** It is the label representing the **published event type** on the aggregated `module.events.published` counter, not a payload field or an event instance identifier.
2. **What does `module.identifier` show?** It shows the application module associated with the publication activity, useful for analysis along module boundaries; verify on the running system.
3. **If an event has two listeners, how much does the published counter increment?** According to instrumented publish activity—it **does not double for multiple listeners**. Listener completion counts are tracked separately.
4. **Why use `rate` instead of subtracting raw COUNTs at two timestamps?** Counters can reset on process restart; `rate`/`increase` handle resets using Prometheus time-series data.
5. **Should `orderId` be added as a metric tag?** No; nearly unique per-order values cause high cardinality. Use correlation/logs/traces and business data when tracing individual orders.
6. **Why does having a publish metric not prove listener success?** Because publication, delivery, execution, retries, and out-of-process side effects are separate stages.
7. **Why do event-type metrics not replace the module graph?** Metrics describe observed runtime activity, whereas the graph/verification checks structure and dependency validity in code.

## 14. Takeaways

**`module.event.type` is an official low-cardinality key on Spring Modulith's aggregated `module.events.published` counter**, enabling analysis of event publications by event type and combining with `module.identifier` and `module.name` to slice by application module. The dedicated counter `module.events.published.$moduleIdentifier.$simpleEventTypeName` supports detailed tracking and customization for an individual event type.

When building dashboards, verify actual metric/label names, apply `rate` or `increase` to counters, keep cardinality low, and never sum two representations of the same publication. **Published event count does not equal successful listener execution count**: for diagnostics, combine the Event Publication Registry, logs, tracing, and context propagation.

Ultimately, treat `module.event.type` data as **an activity indicator for inter-module event contracts**, then cross-check against the module graph, Actuator, and Spring Modulith boundary verification to understand both design and runtime behavior.

### References

- [Spring Modulith — Production-ready Features / Observability Metrics](https://docs.spring.io/spring-modulith/reference/production-ready.html): the two publication counters, three aggregated counter tags, and metric customization API.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener` and the Event Publication Registry.
- [Spring Modulith — ModulithEventMetrics API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetrics.html): contract for customizing `Counter.Builder` per event type.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer, metrics endpoint, and Prometheus.
- [Prometheus — Querying Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase` for counters, and calculation notes.
