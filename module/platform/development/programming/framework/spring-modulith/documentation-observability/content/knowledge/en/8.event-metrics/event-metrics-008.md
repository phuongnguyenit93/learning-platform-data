# module.identifier and module.name

> **Chapter:** Event metrics  
> **Scope:** Spring Modulith in Spring Boot applications, using Micrometer to observe published domain events. This lesson focuses on the two tags `module.identifier` and `module.name`, how they appear in **event metrics**, how to cross-check them with **module entry spans** and the **module graph**, and principles for using these labels in operational dashboards.

## Learning objectives

After this lesson, you can:

1. Explain `module.identifier` as the **logical identifier of an application module** and `module.name` as the **module's display name**.
2. Identify the presence of both tags on the aggregated counter `module.events.published` and per-event counters `module.events.published.<moduleIdentifier>.<simpleEventTypeName>`.
3. Understand that tags on a **published event** differ from tags on a **module executing an event listener**; avoid misinterpreting communication direction between modules.
4. Query `/actuator/metrics` or a monitoring backend to filter/group event metrics by module while keeping cardinality under control.
5. Handle situations where tags are missing, module names change, counters fail to increment, counts overlap across instances, or counts do not match successful handler executions.

## 1. Why identify modules in event metrics?

A Spring Boot modular monolith may contain application modules `orders`, `payments`, and `inventory`. When a module publishes a domain event, simply counting total events across the entire application is not enough to answer:

- Which module's business scope does that event belong to?
- Events originating from which module are spiking or dropping abnormally after a release?
- Can we roll up a module's metrics on a dashboard without relying on long Java package names?
- How do we match a module in a metric chart to a module in the architecture diagram and traces?

Spring Modulith adds module semantics to Micrometer metrics. In the official documentation, two **low-cardinality** tags on event metrics are:

- `module.identifier`: **logical identifier** of the application module.
- `module.name`: **display name**, convenient for humans reading dashboards and docs.

An event metric can carry both: the ID serves as a stable identification key, while the display name helps operators see which business area it represents.

Do not confuse these two tags with `spring.application.name`. A modular monolith has **one** service name, such as `shop-service`, yet **multiple** modules with their own IDs and names.

## 2. Exact definitions of the two tags

| Property | `module.identifier` | `module.name` |
| --- | --- | --- |
| Nature | Logical ID of the application module in Spring Modulith's model | Human-readable module name |
| Example | `orders` | `Orders` or `Order Management` |
| Purpose | Correlate metrics to a module, filter/group by module, match identifiers in the graph | Display in dashboards, reports, and documentation |
| Stability | Should be managed like an architectural identifier key; avoid arbitrary renames | Can change for naming clarity, though changes split series carrying this label |
| Source | Module model detected/configured by Spring Modulith | Display name determined/configured by the module model |
| Is it an event ID? | No | No |
| Is it a single publish ID? | No | No |
| Is it the full Java package name? | Not necessarily | Not necessarily |
| Is it a `traceId` or `spanId`? | No | No |

By default convention, application modules are typically detected from direct sub-packages under the application's root package. Thus `com.example.shop.orders` may be identified with ID `orders`. However, an application can configure custom IDs, nested modules, or a different module detection strategy. **Do not assume the rule “ID always equals the last package segment”** holds for every project.

### 2.1. Declaring display name in package-info.java

Example application package layout:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── package-info.java
│   ├── OrderPlaced.java
│   └── internal/Checkout.java
├── inventory
│   └── internal/OnOrderPlaced.java
└── payments
    └── PaymentService.java
```

In `src/main/java/com/example/shop/orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    displayName = "Order Management"
)
package com.example.shop.orders;
```

With default module detection and no custom ID set, this typically yields:

```text
module.identifier = orders
module.name       = Order Management
```

If you want a more explicit logical identifier, the annotation also supports the `id` attribute:

```java
@org.springframework.modulith.ApplicationModule(
    id = "sales-orders",
    displayName = "Order Management"
)
package com.example.shop.orders;
```

Then `module.identifier` can become `sales-orders` instead of `orders`. **The ID is not just a presentational label**: changing the ID may require updating metric series, per-module counter names, links in the module graph, and dashboard filters. Therefore, treat and manage IDs as part of the architectural contract.

In the remaining examples, we keep the default ID `orders` to keep counter names short and readable.

### 2.2. Three commonly confused names

| Name/ID | Example | Scope |
| --- | --- | --- |
| Spring application/service name | `shop-service` | Application or service displayed in observability systems |
| Module identifier | `orders` | Application module within the app |
| Module display name | `Order Management` | Human-readable name of the module |
| Event type | `OrderPlaced` or package-qualified type name | Business event type |
| Event instance/business ID | `orderId = ...` | One specific order or business execution |

Separating these levels prevents placing `orderId` or per-request fluctuating values where only low-cardinality module labels belong.

## 3. Two Spring Modulith event metric groups

Per the production-ready features docs, Spring Modulith registers **two counter types** to measure published events:

1. `module.events.published`: aggregated counter for all domain events recorded within the observation scope.
2. `module.events.published.<moduleIdentifier>.<simpleEventTypeName>`: dedicated counter by module and event type, extendable with business tags if a customizer is configured.

The two counter forms carry different default tags:

| Metric | `module.identifier` | `module.name` | `module.event.type` |
| --- | --- | --- | --- |
| `module.events.published` | Yes | Yes | Yes |
| `module.events.published.<moduleIdentifier>.<simpleEventTypeName>` | Yes | Yes | Not listed among the documented default tags |

In the dedicated counter, the event type already appears in the **metric name**, so default tags focus on module info. Individual releases or customizers/conventions may adjust tags; the table above reflects **the default keys documented by Spring Modulith**.

### 3.1. Aggregated counter

For an `OrderPlaced` event belonging to module `orders`, an illustrative reading can look like:

```text
Metric name:       module.events.published
module.identifier: orders
module.name:       Order Management
module.event.type: <OrderPlaced type value emitted by the running version>
Count:             42
```

The exact value of `module.event.type` may be formatted according to your library/version conventions. When filtering by event type, grab the **actual value** from the metrics endpoint or exporter rather than guessing short or full names.

### 3.2. Per-event counter

An illustrative dedicated meter:

```text
Metric name:       module.events.published.orders.OrderPlaced
module.identifier: orders
module.name:       Order Management
Count:             42
```

This is the **naming template** from the official formula; whether a concrete meter exists depends on the event actually being recorded and how runtime identifies the module/event type.

### 3.3. What does one publish produce?

When an event is published and recognized by Modulith's measurement mechanism, it contributes to the appropriate counters. **A counter increment is evidence of publication**, not automatic proof that listeners succeeded or the transaction committed.

Do not add the two counter forms together as if they represented two independent actions. One publish can be reflected simultaneously in both the aggregated counter and the dedicated counter; summing them **double-counts** the same activity.

## 4. Which module owns the tag: the event module or the listener module?

This is the easiest point to misinterpret when combining event metrics with tracing.

Suppose:

- Module `orders` defines `OrderPlaced` and publishes that event.
- Module `inventory` registers a listener for `OrderPlaced`.
- Module `notifications` also registers a listener for the same event type.

```mermaid
flowchart LR
    O["orders<br/>OrderPlaced"] -->|"publish event"| E{"Spring event dispatch"}
    E -->|"deliver"| I["inventory listener"]
    E -->|"deliver"| N["notifications listener"]
    O -.->|"event metric<br/>module.identifier=orders"| M["module.events.published"]
```

In this model:

| Signal | Module shown | How to interpret |
| --- | --- | --- |
| Event publish counter for `OrderPlaced` | `module.identifier=orders` | Module metadata attached to the **domain event type** determined by Modulith; typically the module owning the event type. |
| Span when listener executes in `inventory` | `module.identifier=inventory` | Instrumentation is observing the listener entry point in module `inventory`. |
| Span when listener executes in `notifications` | `module.identifier=notifications` | Instrumentation is observing the listener entry point in module `notifications`. |
| Dependency `inventory → orders` in module graph | Static `EVENT_LISTENER` edge | `inventory` depends on the event type provided by `orders`. |

Therefore, **do not conclude `inventory` is uninvolved in the flow** simply because `OrderPlaced`'s event counter carries `module.identifier=orders`. Conversely, a listener span carrying `module.identifier=inventory` does not mean `inventory` owns the `OrderPlaced` event.

Spring Modulith infers the event-associated module from the application module model; for event types in other packages, nested modules, or custom metadata, inspect how runtime resolves event types. Metric labels should not be interpreted as a call-stack trace pinpointing the exact Java method that called `publishEvent()`.

### 4.1. One event with multiple listeners does not mean multiple publishes

Suppose one `publisher.publishEvent(new OrderPlaced(...))` call is delivered to two listeners. In this situation:

- The event publish counter is measured per **event publication**, not multiplied by default by the number of listeners.
- Two listeners can produce two **listener spans** (if tracing is instrumented and exported).
- The Event Publication Registry, when configured, can create **a record per target transactional listener** to track individual outcomes.

Thus, 100 publishes, 200 designed listener executions, and 2 incomplete publications can all be completely valid data simultaneously. Never use a publish counter to directly infer successful handling counts.

## 5. Minimal Java example

### 5.1. Defining the event in the orders module

```java
// com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
```

### 5.2. Publishing the event

```java
// com/example/shop/orders/internal/Checkout.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlaced;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class Checkout {

    private final ApplicationEventPublisher publisher;

    public Checkout(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    @Transactional
    public UUID placeOrder() {
        UUID orderId = UUID.randomUUID();

        // Real app: persist order via repository within transaction.
        publisher.publishEvent(new OrderPlaced(orderId));
        return orderId;
    }
}
```

This snippet is abbreviated to focus on event metrics. In a real app, `@Transactional` takes effect only when called through a transactional proxy with a configured transaction manager.

### 5.3. Listener in the inventory module

```java
// com/example/shop/inventory/internal/OnOrderPlaced.java
package com.example.shop.inventory.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OnOrderPlaced {

    @ApplicationModuleListener
    void reserve(OrderPlaced event) {
        // Real app: reserve stock by event.orderId().
        // Needs idempotency for retry safety.
    }
}
```

With `@ApplicationModuleListener`, the listener executes transactionally, asynchronously, and in a new transaction; when the event is published inside a valid transaction, the listener typically runs after commit. In traces, the listener can carry module identifier `inventory`; in the **event publish metric** for `OrderPlaced`, the identifier is typically `orders`, matching the module owning the event type.

### 5.4. Why not use orderId as a metric tag?

Every `OrderPlaced` has a different `orderId`. Adding `orderId` as a tag lets the number of series grow roughly proportional to the number of orders:

```text
# Avoid creating millions of series like:
module.events.published{module.identifier="orders", orderId="order-001"}
module.events.published{module.identifier="orders", orderId="order-002"}
module.events.published{module.identifier="orders", orderId="order-003"}
...
```

That inflates cardinality, memory, storage costs, and query complexity. `orderId` belongs in access-controlled business logs/traces or persisted state; event metrics should stick to finite-value tags such as module, event type, and a few low-variance business groupings.

## 6. Enabling event metrics in Spring Boot

### 6.1. Dependencies

For projects managing versions with a Spring Modulith BOM compatible with your Spring Boot line:

```groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
```

The Insight starter bundles Actuator and Spring Modulith observability capabilities. If you only need observability, the project can declare individual artifacts for its version, such as `spring-modulith-observability-core`, while verifying dependency management and Actuator/Micrometer starters when HTTP endpoints are used.

**Event metric counters do not require an OpenTelemetry/Brave tracer bridge.** Metrics are managed by Micrometer's `MeterRegistry`. To ship metrics to Prometheus, an OTLP metrics backend, or another monitoring tool, you need the **metrics** registry/exporter; a trace-only exporter is not enough to export metrics.

### 6.2. Actuator configuration for learning environments

```yaml
spring:
  application:
    name: shop-service

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,modulith
```

In a lab environment on port `8080`, typical URLs are:

```http
GET http://localhost:8080/actuator/modulith
GET http://localhost:8080/actuator/metrics
GET http://localhost:8080/actuator/metrics/module.events.published
```

`/actuator/modulith` returns the **module model** to cross-check IDs and display names. `/actuator/metrics` lets you read registered meters and tags. Before any publish occurs or if metric instrumentation is not active, the meter may not yet appear.

Never expose internal endpoints broadly in production. Secure them with management networks, authentication, and appropriate read permissions.

### 6.3. Prometheus as a metric export option

If your operations team uses Prometheus, add the matching registry:

```groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

And expose the Prometheus endpoint:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,modulith,prometheus
```

Prometheus must be configured to scrape the right endpoint, port, network route, and credentials. With Docker/Kubernetes, `localhost` from an external machine does not point to an application pod.

## 7. Reading both tags via /actuator/metrics

### 7.1. Start with the actual tag list

First trigger a business flow that actually publishes `OrderPlaced`. Then inspect:

```bash
curl -fsS 'http://localhost:8080/actuator/metrics/module.events.published'
```

An **illustrative** response might look like:

```json
{
  "name": "module.events.published",
  "measurements": [
    { "statistic": "COUNT", "value": 12.0 }
  ],
  "availableTags": [
    { "tag": "module.identifier", "values": ["orders"] },
    { "tag": "module.name", "values": ["Order Management"] },
    { "tag": "module.event.type", "values": ["OrderPlaced"] }
  ]
}
```

This example shows how to read `measurements` and `availableTags`; your Spring Boot/Micrometer version may also return `description`, `baseUnit`, and different actual tag values. Grab the **exact live tag strings** before automating queries.

Specifically:

- `name` is the meter name.
- `COUNT` is the meter's count in the queried registry.
- `availableTags` lists dimensions usable for filtering.
- When unfiltered, `measurements` can aggregate multiple series sharing the meter name, so it is not necessarily `orders`-only.

### 7.2. Filtering by module.identifier

When the actual key is `module.identifier`:

```http
GET /actuator/metrics/module.events.published?tag=module.identifier:orders
```

Or using `curl` with URL-encoded query parameters:

```bash
curl -fsSG 'http://localhost:8080/actuator/metrics/module.events.published' \
  --data-urlencode 'tag=module.identifier:orders'
```

This filter returns the count from series belonging to module `orders` in the queried application's registry.

### 7.3. Filtering by module.name

```bash
curl -fsSG 'http://localhost:8080/actuator/metrics/module.events.published' \
  --data-urlencode 'tag=module.name:Order Management'
```

Both filters can return the same count in this example, yet **prefer identifier as the dashboard key** because display names may change for naming or presentation needs. Only use `name` for long-term filters when rename policies are tightly governed.

### 7.4. Combining multiple tags

Take actual values from `availableTags`, then pass multiple `tag` parameters:

```bash
curl -fsSG 'http://localhost:8080/actuator/metrics/module.events.published' \
  --data-urlencode 'tag=module.identifier:orders' \
  --data-urlencode 'tag=module.event.type:OrderPlaced'
```

This example assumes the meter emits `module.event.type=OrderPlaced`. If `availableTags` reports another value (such as a package-qualified name), **substitute the actual value**. Multi-tag queries isolate one event type from others published within the same module.

### 7.5. Dedicated meter per event type

```http
GET /actuator/metrics/module.events.published.orders.OrderPlaced
```

If this meter is created under the naming template and has data, you will see `module.identifier`, `module.name`, and any customizer tags. Do not assume `module.event.type` is a default tag on the dedicated meter because the event type is already in the meter name.

## 8. Interpreting in Prometheus

Micrometer passes meter names and tag names through the target system's **naming convention**. For example, dots in meter/tag names usually convert to underscores, and counters get a `_total` suffix.

A sample Prometheus series might resemble:

```text
module_events_published_total{
  module_identifier="orders",
  module_name="Order Management",
  module_event_type="OrderPlaced"
} 42
```

Metric and label names above are **illustrative only**: open `/actuator/prometheus` and use the exact names emitted by your live registry. Do not copy Micrometer's dotted key names verbatim as PromQL labels when the backend normalizes them to underscores.

The PromQL examples below assume series/label names match the illustration:

```promql
sum by (module_identifier) (
  rate(module_events_published_total[5m])
)
```

This query gives **event publish rate per second** by module over a 5-minute window, given sufficient samples. To count increases over an interval:

```promql
sum by (module_identifier) (
  increase(module_events_published_total[1h])
)
```

These are **counter** query examples. Never treat raw counter values as “events in one minute”: counters typically accumulate from process/registry start and can reset on restart.

With multiple instances, Prometheus must attach target identifiers (`instance`, `pod`, `job`, or equivalent tags). Grouping by `module_identifier` after `rate()/increase()` aggregates across instances, though scrape config must be checked to prevent scraping the same instance twice.

## 9. Choosing identifier or name for dashboards

A well-designed dashboard uses both tags with clear roles:

| Need | Recommended key | Why |
| --- | --- | --- |
| Filtering or grouping metrics by module | `module.identifier` | Logical ID, ideal as a cross-reference key across telemetry sources. |
| Displaying friendly titles/legends | `module.name` | Easier for operators to read business names. |
| Joining with `/actuator/modulith` JSON | Actual module identifier | Display name can differ from ID. |
| Detecting ID changes after a release | `module.identifier` and module graph snapshot | Helps spot metric series fragmented under a new ID. |
| Detecting friendly name changes | `module.identifier` combined with `module.name` | Same ID with different names suggests metadata changes or mixed versions running together. |

### 9.1. What happens when module.name changes?

Suppose after a release, the same `orders` module changes its display name from `Orders` to `Order Management`:

```text
Before: module.identifier=orders, module.name=Orders
After:  module.identifier=orders, module.name=Order Management
```

From the perspective of a label-indexed metrics backend, these can become **two distinct series sets**. A dashboard grouped by `module.name` may render two lines during transition or split history. A dashboard grouped by `module.identifier` remains continuous as long as the ID stays unchanged.

During a rolling deployment, both name values may coexist as old and new instances run side by side. Do not conclude the module structure was duplicated purely from display-label differences.

### 9.2. What happens when module.identifier changes?

For example, changing `orders` to `sales-orders`:

- Old `module.identifier=orders` filters will no longer match new data.
- Dedicated meters may change from `module.events.published.orders.OrderPlaced` to `module.events.published.sales-orders.OrderPlaced`.
- Module diagrams, dependency rules, and related dashboards must be reviewed.
- Monitoring systems may treat the new ID as an entirely new series group.

If an ID must change, document it in release notes, update dashboards, track versions during rollout, and avoid concluding event counts “dropped to 0” when filters are merely querying the old ID.

## 10. Are tags in module entry spans and event metrics identical?

The key names `module.identifier` and `module.name` can appear in **two telemetry types**:

| Signal | What `module.identifier` denotes | What `module.name` denotes | Additional tags |
| --- | --- | --- | --- |
| Event publish counter | Module associated with the published event | Display name of that module | Aggregated counter includes `module.event.type`. |
| Bean module entry span | Module whose boundary execution enters | Display name of the invoked module | `module.method`, `module.invocation-type=bean`. |
| Listener module entry span | Module containing the listener handling the event | Display name of the listener module | `module.method`, `module.invocation-type=event listener`. |

Example:

```text
Event metric:
  module.events.published
  module.identifier=orders
  module.name=Order Management

Listener trace span receiving OrderPlaced:
  module.identifier=inventory
  module.name=Inventory
  module.invocation-type=event listener
```

The two signals do not contradict each other. The metric reflects the **published event** by the event's module; the span reflects the **module entered during handling**. To know how an event traveled from sender to receiver and how it ended, combine both with trace context, logs, registry, and business state.

### 10.1. The module graph provides different evidence

```mermaid
flowchart LR
    I["inventory"] -->|"EVENT_LISTENER<br/>depends on event type"| O["orders"]
    O -.->|"OrderPlaced published"| I
```

`/actuator/modulith` reflects static dependencies, such as `inventory → orders` because the listener imports the event type from `orders`. It is not a log of publications or execution history. `module.events.published` metrics and module entry spans show **runtime** behavior.

## 11. Low cardinality and safe tag usage

Per Micrometer, **low-cardinality** labels should have a finite, predictable number of values. In a modular monolith, the number of modules is typically small and controlled; hence `module.identifier` and `module.name` are reasonable filter dimensions.

| Proposed tag | Suitable for metrics? | Reason |
| --- | --- | --- |
| `module.identifier=orders` | Yes | Finite module set defined by architecture. |
| `module.name=Order Management` | Yes | Finite module name set; govern renames carefully. |
| `module.event.type=OrderPlaced` | Yes, within managed event types | Finite event type set defined in source code. |
| `channel=WEB/MOBILE` | Usually suitable if enum is small and stable | Bounded number of values. |
| `orderId=<UUID>` | No | Every event can generate a new value, exploding series count. |
| `customerId`, `sessionId`, email | No | Very high cardinality, potentially sensitive data. |
| Dynamic `exception.message` | No | Can vary wildly and leak sensitive details. |

In Spring Modulith docs, dedicated meters can receive domain tags via `ModulithEventMetricsCustomizer`. When using this API, select tags like finite business enums and never let per-event variable values masquerade as **low-cardinality keys**.

Dependency scope note: when referencing `ModulithEventMetricsCustomizer` directly in source code, your project may need `spring-modulith-observability-api` on the compile classpath according to your Spring Modulith version's artifact layout. Having the Insight starter at runtime merely enables the feature; do not assume every API class is on the compile classpath.

## 12. Reading counters accurately during incident investigation

### 12.1. Publish does not equal consumer completion

Suppose over 10 minutes there are 250 `OrderPlaced` publishes, yet only 247 successful stock reservations are recorded.

`module.events.published` can report how many times the event was emitted, **without distinguishing** whether consumers ran, are queued, or failed. The discrepancy of 3 requires checking:

1. Were events published inside transactions that committed?
2. Do listeners use `@ApplicationModuleListener`, `@EventListener`, or another dispatch mechanism?
3. Were there errors in the async executor or listener transaction?
4. Are there incomplete publication records in the Event Publication Registry (if configured)?
5. Were there retries, duplicate processing, or failed side effects after the listener returned?

If an event is published before a transaction rolls back, the publish counter may have already incremented even though an after-commit listener never executed. That does not make the counter “wrong”: it measures **publishes**, not **successful commits**.

### 12.2. Counters can reset

Micrometer counters generally accumulate over a registry/process lifetime. When an instance restarts:

- Raw counter values can restart from 0.
- `rate()` or `increase()` handles counter resets under Prometheus semantics.
- A dashboard showing only raw `COUNT` from a single instance will not equal the day's total if restarts occurred.

To report daily or system-wide event counts, store data in a time-series backend, use appropriate queries, and account for multi-instance aggregation.

### 12.3. Two meter types measuring the same publish

This is a common mistake:

```text
module.events.published = 250
module.events.published.orders.OrderPlaced = 250
Wrong conclusion: there are 500 events
```

Both counts can reflect the **same 250 publications** at two levels of detail. When building dashboards, pick one source and group/tag appropriately; never add the aggregated counter to per-event counters.

### 12.4. Events outside module scope

If an event class sits outside packages Spring Modulith recognizes as application modules, or the app uses custom module discovery, `module.identifier` resolution may differ from default examples. Check:

- Package of the event type.
- Module model via `/actuator/modulith`.
- Module detection config and Spring Modulith version.
- Presence of actual meters and tags after an event is published.

Do not force a `module.identifier` tag onto events whose owning module runtime has not clearly determined.

## 13. Troubleshooting table

| Symptom | Interpretation or cause to check | Action |
| --- | --- | --- |
| `/actuator/modulith` lists modules, yet `module.events.published` is missing | Module graph exists, but no matching event published yet or missing observability/MeterRegistry | Trigger a business flow publishing an event; check dependencies and registry. |
| Aggregated meter exists, yet expected module is missing | Event type may belong to another module, module ID changed, or event unmeasured | Inspect `availableTags`, event package, and module graph. |
| `module.name` differs from expected name | Display name customized or an instance runs a different version | Check `@ApplicationModule`, metadata, and build/version. |
| Same `module.identifier` shows two `module.name` values | Display name changed or rolling deployment mixes versions | Compare instance/build SHA; group dashboards by ID. |
| Counter stays flat even though listener runs | Listener may receive externally emitted events or instrumentation missed the publish call | Inspect event source, registry, and instrumentation pipeline. |
| Counter rises, yet listener is missing from traces | Event publish differs from listener execution; or tracing/sampling/exporter dropped it | Check transactions, async listeners, trace backend, and sampling. |
| Aggregated and dedicated counters for the same event are equal | Both likely reflect the same publish activity | Do not sum both counters for totals. |
| Event count drops sharply after restart | Counter reset or dashboard views a single instance | Check instance lifecycle, `rate()/increase()`, and scraping. |
| Dotted PromQL queries fail | Exporter normalized metric/label names | Inspect `/actuator/prometheus` and use actual names. |
| Prometheus reports too many series | Custom tag carries per-event IDs or unbounded labels | Remove high-cardinality tags and cap dimensions. |
| After renaming ID, dashboard shows 0 events | Filter still uses the old identifier | Verify new release, update queries, and document migration mappings. |
| Metrics query returns 401/403/404 | Insufficient permissions, unexposed endpoint, wrong port/base path, or missing dependency | Check Actuator security, exposure settings, and network path. |

## 14. Workflow to verify both tags in a real application

A lab or post-deployment verification can follow these steps:

1. **Identify the module model:** call `/actuator/modulith`, record the identifier, display name, and base package of `orders` and `inventory`.
2. **Verify setup:** confirm Insight starter/observability and Micrometer registry are active; expose `metrics` only within permitted scope.
3. **Publish test events:** invoke the business flow to emit `OrderPlaced` a controlled number of times.
4. **Read aggregated counter:** query `/actuator/metrics/module.events.published`, inspect `module.identifier` and `module.name`.
5. **Filter per module:** query by the identifier tag, compare counts against published event types; note the display name too.
6. **Read dedicated meter:** try `module.events.published.orders.OrderPlaced` if available; remember this is not a separate event.
7. **Cross-check listener:** if tracing is enabled, look up `inventory`'s span and compare with `orders`'s published counter. Verify stock changes in business data.
8. **Check rollout behavior:** if changing display name, confirm dashboards do not lose series continuity by grouping on the old name.

### 14.1. Expected verification log template

| Evidence | Lab expectation | Meaning |
| --- | --- | --- |
| Module graph | Contains IDs `orders` and `inventory` | Both modules are recognized. |
| Publish counter | Has `module.identifier=orders` | Event within `orders` module scope recorded. |
| Publish counter | Has `module.name=Order Management` | Display name paired with `orders` ID as configured. |
| Dedicated meter | Counter exists for `orders.OrderPlaced` after publish | Per-event-type count available. |
| Listener span | If instrumented, has `module.identifier=inventory` | Listener in `inventory` ran on the observed path. |
| Business outcome | Stock changed as designed | Real evidence outside metrics. |

If any piece of evidence is missing, isolate the cause by **data type** first: static graph, metrics, tracing, or business outcome. They do not substitute for one another.

## 15. Self-check exercises

### Question 1 — Choosing a dashboard key

Module `orders` has `module.name=Order Management`. After a release, an administrator changes the display name to `Order Processing`, while the ID remains `orders`. Which tag should the dashboard group by to avoid splitting metric series?

### Question 2 — One event and two listeners

A single `publishEvent(OrderPlaced)` call is handled by two listeners in `inventory` and `notifications`. Can we conclude the event publish counter automatically incremented twice? Which module identifiers do listener spans typically carry?

### Question 3 — Filtering counters

Meter `module.events.published` has `availableTags` `module.identifier = orders, payments` and `module.event.type = OrderPlaced, PaymentCaptured`. You want to read published event counts belonging to `orders`. Which Actuator query fits?

### Question 4 — Two coexisting meters

An application reports `module.events.published = 60` when filtered by `module.identifier=orders`, and `module.events.published.orders.OrderPlaced = 60`. Can you conclude 120 events occurred?

### Question 5 — Changing ID

A new release changes `@ApplicationModule(id = "orders")` to `id = "sales-orders"`. Old queries with `tag=module.identifier:orders` stop growing. Which data should you inspect before concluding the business stopped emitting events?

### Question 6 — Metrics and transactions

After invoking an order placement transaction, the publish counter increments, yet the transaction rolls back and the after-commit listener does not run. Is this proof the counter is buggy?

### Question 7 — Cardinality

The team wants to add `orderId` to `ModulithEventMetricsCustomizer` to look up individual orders in Prometheus. Explain why this should not be done and point out an alternative data source.

### Answer hints

1. Prefer `module.identifier` as the grouping key; use `module.name` for legends and maintain a rename process.
2. **No.** The publish counter measures emissions, not multiplied by listeners by default. Listener spans can carry IDs `inventory` and `notifications`.
3. `GET /actuator/metrics/module.events.published?tag=module.identifier:orders`; to isolate an event type, add the corresponding tag from `availableTags`.
4. **No.** Both meters may be measuring the same 60 publications at two levels of granularity.
5. Inspect the module graph, actual post-deploy ID, tags in `availableTags`, and whether a dedicated meter contains `sales-orders`; only then inspect the publish path.
6. **Not necessarily.** The counter measures publish activity; it is not an indicator of commit or listener success.
7. `orderId` creates very high cardinality and can affect privacy; use controlled logs/traces or business data rather than metric labels.

## 16. Takeaways

- `module.identifier` is the **logical ID** of an application module, ideal for grouping, filtering, and linking multiple telemetry sources.
- `module.name` is the **display name**; helpful for humans, though changing it can split label-based metric series.
- The aggregated counter `module.events.published` carries tags `module.event.type`, `module.identifier`, and `module.name`; per-event dedicated counters carry the two module tags by default.
- For the same business action, the event counter may be tagged `orders` while the listener span is tagged `inventory`. These are **two distinct observation perspectives**.
- Publish counters do not prove transactions committed or listeners completed. Combine metrics, traces, the Event Publication Registry, and business state when investigating.
- Use only low-cardinality tags; treat module IDs and rename/ID-change procedures as part of the system's observability contract.

### References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): sections **Observability Metrics**, **The All Events Metric**, **The Individual Events Metric**, and **Module Entry Span**.
- [Spring Modulith — Application Module Annotation API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html): `id` and `displayName`.
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): module definitions, module APIs, and detection strategies.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): MeterRegistry, tags, exporters, and Actuator metrics.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): event delivery, listeners, and the Event Publication Registry.
- [Micrometer — Concepts: Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): counter characteristics and reading rates of change.
