# Registering a Customizer as a Spring Bean

> **Chapter:** Event customizer  
> **Scope:** Registering `ModulithEventMetricsCustomizer` in Spring Boot to add controlled metadata to Spring Modulith domain event publication metrics.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what `ModulithEventMetricsCustomizer` is for and why it should be registered via `@Bean` in the Spring ApplicationContext.
2. Distinguish the aggregate `module.events.published` counter from the individual `module.events.published.$moduleIdentifier.$simpleEventTypeName` counter.
3. Create a Spring `@Configuration` registering a customizer for specific event types using `metrics.customize(EventType.class, (event, builder) -> ...)`.
4. Choose **low-cardinality** tag values, avoiding putting order IDs, customer details, or sensitive data into metrics.
5. Verify the Spring-managed bean, inspect meters and tags via Actuator, and identify actual metric names exported to Prometheus.
6. Distinguish event metric customization from module span customization, the module graph, and event processing or republishing mechanisms.

## 2. Real-World Problem: Adding an Analytical Dimension to an Event Type

Suppose a Spring Boot application is split into application modules `orders`, `payments`, and `notifications`. The `orders` module publishes two business events:

- `OrderPlaced`: a customer creates an order.
- `OrderCancelled`: an order is canceled.

Spring Modulith observability can record event publication counts by module and event type. However, operations also wants to answer:

> Among `OrderPlaced` events published by the `orders` module, how many belong to `STANDARD` delivery and how many belong to `EXPRESS`?

The `STANDARD/EXPRESS` detail is not in the default module tags. This is a strong use case for creating an **event metrics customizer** that adds a `delivery.priority` tag with a bounded value set.

~~~mermaid
flowchart LR
    Order["orders module"] -->|"publish OrderPlaced"| Spring["Spring event infrastructure"]
    Spring --> Modulith["Spring Modulith event metrics"]
    Bean["@Bean ModulithEventMetricsCustomizer"] -.->|"configures Counter.Builder"| Modulith
    Modulith --> Summary["module.events.published"]
    Modulith --> Specific["module.events.published.orders.OrderPlaced<br/>delivery.priority=STANDARD/EXPRESS"]
    Summary --> Registry["Micrometer MeterRegistry"]
    Specific --> Registry
    Registry --> Actuator["Actuator /metrics"]
    Registry --> Prom["Prometheus if registry present"]
~~~

The diagram illustrates the **conceptual** relationship: the customizer declares how to enrich the individual counter for a chosen event type; Micrometer manages the meters; and Actuator/Prometheus let you inspect them. It does not decide which listeners run or which transactions commit.

## 3. Distinguishing the Two Event Metric Groups Before Customizing

According to Spring Modulith's observability metrics documentation, there are two counter types:

| Group | Micrometer Name | Default Metadata |
| --- | --- | --- |
| Aggregate across events | `module.events.published` | `module.identifier`, `module.name`, `module.event.type` |
| Individual per event type | `module.events.published.$moduleIdentifier.$simpleEventTypeName` | `module.identifier`, `module.name`; allows adding domain event tags |

For instance, publishing `OrderPlaced` once from the `orders` module can increment both statistical views. **Do not add them together** to compute total events, as they may represent two meters observing the same single publication.

When a customizer enriches the `OrderPlaced` counter, read results from the individual counter, such as:

~~~text
module.events.published.orders.OrderPlaced
  module.identifier = orders
  module.name       = Orders
  delivery.priority = EXPRESS
~~~

This is an example of tag values for learning how to read them, **not fixed literal output**. Module names and display names depend on module detection configuration; Prometheus metric names follow the registry's naming convention. The aggregate counter does not automatically receive tags added by a customizer for an individual counter.

**What the count means:** the event publication counter tracks **event publish** operations recognized by Spring Modulith; it does not equal successful listener executions, sent notifications, or publication records in the Event Publication Registry.

## 4. API Contract of `ModulithEventMetricsCustomizer`

In current Spring Modulith, the required interface resides at:

~~~java
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;
~~~

It is a functional interface with one conceptual method:

~~~java
void customize(ModulithEventMetrics metrics);
~~~

The `ModulithEventMetrics` object allows registering customizations by **Java event class**:

~~~java
// API signature illustration, not a class you rewrite yourself.
<T> ModulithEventMetrics customize(
    Class<T> type,
    BiConsumer<T, Counter.Builder> consumer
);
~~~

Step-by-step breakdown:

1. `Class<T> type` is the event type you want to customize, e.g. `OrderPlaced.class`.
2. `T event` is the actual event instance when the corresponding meter is built; you can read bounded-value properties from it.
3. `Counter.Builder builder` is the builder supplied by Spring Modulith to configure the counter; add tags with `builder.tags(key, value)`.
4. The customizer method **registers the rule**, while the framework applies the rule when creating the corresponding counter.

Do not create a new `Counter` manually via `Counter.builder(...).register(registry)` just to do the same job: doing so can create a separate meter outside Spring Modulith's management, causing duplicate counts or hard-to-reconcile data.

The API also provides an overload:

~~~java
<T> ModulithEventMetrics customize(
    Class<T> type,
    Function<T, Counter.Builder> factory
);
~~~

The `Function` overload lets you customize how the **builder is initialized** at a deeper level. When you only need to **add tags**, prefer the `BiConsumer<T, Counter.Builder>` overload because it preserves default counter settings. Both overloads can be combined per the API; verify actual behavior and metric names if supplying a replacement factory.

## 5. Event Example with Tag-Friendly Properties

We define delivery priority as an enum rather than a free-form string:

~~~java
// src/main/java/com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

public record OrderPlaced(String orderId, DeliveryPriority priority) {

    public enum DeliveryPriority {
        STANDARD,
        EXPRESS
    }
}
~~~

Another event in the same module:

~~~java
// src/main/java/com/example/shop/orders/OrderCancelled.java
package com.example.shop.orders;

public record OrderCancelled(String orderId, CancelReason reason) {

    public enum CancelReason {
        CUSTOMER_REQUEST,
        OUT_OF_STOCK,
        PAYMENT_FAILED
    }
}
~~~

`orderId` can differ for every order; do not use it as a tag. By contrast, `priority` has only **two** values and `reason` has **three**, making them suitable for aggregating metrics across defined categories.

With illustrative business code, the `orders` module can publish events like this:

~~~java
package com.example.shop.orders;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderApplicationService {

    private final ApplicationEventPublisher events;

    public OrderApplicationService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void placeOrder(String orderId, OrderPlaced.DeliveryPriority priority) {
        // In a real app: validate and persist state within an appropriate transaction.
        events.publishEvent(new OrderPlaced(orderId, priority));
    }

    public void cancelOrder(String orderId, OrderCancelled.CancelReason reason) {
        // In a real app: verify cancellation permissions and update the order.
        events.publishEvent(new OrderCancelled(orderId, reason));
    }
}
~~~

This example focuses on publishing and measuring events; it does not fully illustrate persistence, transactions, payment confirmation, or external message brokers. An event published from the application does **not necessarily** mean the business transaction committed.

## 6. Registering the Customizer via a Spring `@Bean`

This is the core of the lesson. Create a configuration class inside a **package scanned by Spring Boot's component scan**, such as `com.example.shop.observability` under the root package `com.example.shop`.

~~~java
// src/main/java/com/example/shop/observability/EventMetricsConfiguration.java
package com.example.shop.observability;

import com.example.shop.orders.OrderCancelled;
import com.example.shop.orders.OrderPlaced;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;

@Configuration(proxyBeanMethods = false)
public class EventMetricsConfiguration {

    @Bean
    ModulithEventMetricsCustomizer modulithEventMetricsCustomizer() {
        return metrics -> {
            metrics.customize(OrderPlaced.class, (event, builder) -> {
                builder.tags("delivery.priority", event.priority().name());
            });

            metrics.customize(OrderCancelled.class, (event, builder) -> {
                builder.tags("cancel.reason", event.reason().name());
            });
        };
    }
}
~~~

Here:

- `@Configuration` lets Spring discover the configuration when the class lies within component scan scope.
- `@Bean` registers an object of type `ModulithEventMetricsCustomizer` into the ApplicationContext.
- `metrics.customize(OrderPlaced.class, ...)` applies the rule for `OrderPlaced`, reading the value from each event instance to add the tag.
- `metrics.customize(OrderCancelled.class, ...)` is a second rule inside **the same bean**; you do not have to create one bean per event type.
- `builder.tags(...)` updates counter configuration before the meter is registered; **never call** `increment()` or record counts manually inside the callback.
- `proxyBeanMethods = false` fits a configuration class whose factory methods do not call each other; it is not a Spring Modulith-specific requirement.

### 6.1. Why Only Declare the Interface Instead of Calling `customize(...)` Yourself?

Spring Boot builds the ApplicationContext and discovers beans. Spring Modulith's observability integration collects `ModulithEventMetricsCustomizer` beans and applies them to the event metric factory. Thus, you register **rules** during configuration; publishing events later triggers recording the metrics.

~~~mermaid
sequenceDiagram
    participant Boot as Spring Boot context
    participant Config as EventMetricsConfiguration
    participant Mod as Spring Modulith observability
    participant Publisher as ApplicationEventPublisher
    participant Registry as MeterRegistry
    Boot->>Config: Initialize @Configuration bean
    Config-->>Boot: @Bean ModulithEventMetricsCustomizer
    Boot->>Mod: Supply customizer bean
    Mod->>Mod: Register customize(OrderPlaced.class, ...)
    Publisher->>Mod: Publish OrderPlaced
    Mod->>Mod: Apply event tag to Counter.Builder
    Mod->>Registry: Create/fetch Counter and record publication
~~~

The internal sequence is shown **conceptually**; exact bean post-processors and meter creation timing can differ across versions.

### 6.2. Ensuring the Bean Lives in the Real ApplicationContext

Common reasons why valid code compiles yet the customizer is not applied:

| Situation | Consequence | Fix |
| --- | --- | --- |
| `EventMetricsConfiguration` sits outside component scan scope | Spring does not register the bean | Place under a subpackage of the root `@SpringBootApplication` or import configuration explicitly |
| Method missing `@Bean` | Just an ordinary Java method | Add `@Bean` or use a valid bean registration approach |
| Configuration code only sits in `src/test/java` | Production build lacks the bean | Place required configuration in `src/main/java` |
| Missing `observability-api` dependency at compile time | Compiler cannot find the interface | Declare the API with the right scope and BOM |
| Missing Spring Modulith runtime observability | Bean exists but no event metrics integration consumes it | Add compatible observability core or Insight starter |
| Bean only created under an inactive profile | No rule active at runtime | Check `@Profile`, `@Conditional...`, and active profiles |

Do not try to fix this by manually calling `new EventMetricsConfiguration().modulithEventMetricsCustomizer()`: that object does not become a Spring-managed bean.

## 7. Declaring Dependencies in the Right Scope

With **Spring Modulith 2.x** and a compatible Spring Boot version, you can choose the Insight starter to enable observability and Actuator:

~~~xml
<!-- pom.xml, versions managed by Spring Modulith and Spring Boot BOMs -->
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-insight</artifactId>
    <scope>runtime</scope>
</dependency>
~~~

To **compile Java code** that imports `ModulithEventMetricsCustomizer`, add the observability API to compile scope:

~~~xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-observability-api</artifactId>
</dependency>
~~~

If you only want observability without the full Insight starter, use `spring-modulith-observability-core` at runtime alongside appropriate Spring Boot Actuator/metrics dependencies:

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

Equivalent Gradle example:

~~~groovy
dependencies {
    implementation "org.springframework.modulith:spring-modulith-observability-api"
    runtimeOnly "org.springframework.modulith:spring-modulith-starter-insight"
}
~~~

**Pick one runtime observability path**, avoiding adding `core` separately when the Insight starter already provides it. Do not assign arbitrary versions to individual artifacts. Use a BOM compatible with your project's Spring Boot and Spring Modulith release line.

In **Spring Modulith 1.x**, artifact splits may differ; before copying dependency configuration, verify against docs/Java API for your exact version. `ModulithEventMetricsCustomizer` has been documented since the **1.4** release line.

## 8. Designing Tags So Metrics Remain Useful and Operable

In Micrometer, a **tag** is a grouping dimension of a time series. A meter is distinguished by its name and tag set; every new value combination can create another time series.

| Proposed Tag | Sample Values | Assessment |
| --- | --- | --- |
| `delivery.priority` | `STANDARD`, `EXPRESS` | Good: two-value enum |
| `cancel.reason` | Three fixed cancellation reasons | Good: small category count |
| `channel` | `WEB`, `MOBILE`, `API` | Usable when the list is governed |
| `order.id` | `ORD-001`, `ORD-002`, ... | Avoid: cardinality grows with every order |
| `customer.email` | Customer email address | Do not use: sensitive, high cardinality |
| `timestamp` | Different timestamp per publication | Avoid: nearly every event creates a series |
| `error.message` | Free-form error text | Avoid: uncontrolled variants |

Suppose you have 4 modules × 8 event types × 3 channels × 3 priority levels × 6 instances. Those dimensions alone yield up to **1,728 combinations** before accounting for extra tags or environments. In large systems, series count can grow faster than expected.

**Rule:** add a tag only when there is a concrete operational question, a bounded value set, and governance over value-set changes. Data needed to trace an individual event belongs in logs with correlation IDs, traces, or event publication records with proper access control.

### 8.1. Avoiding Nulls in Tag Values

Suppose some legacy events omit `priority`. Do not call `event.priority().name()` when the value could be null. In production code, normalize to a constant like `UNKNOWN`:

~~~java
metrics.customize(OrderPlaced.class, (event, builder) -> {
    String priority = event.priority() == null
        ? "UNKNOWN"
        : event.priority().name();

    builder.tags("delivery.priority", priority);
});
~~~

Do not throw exceptions from the callback to signal business errors: metric creation rules should never cause event publication to fail due to missing observability metadata. If an event field is strictly required non-null, enforce it at the business boundary and in the constructor/event contract.

### 8.2. Avoiding Misplacing Tags onto the Wrong Metric Scope

This customizer **targets only the counter of the selected event type**. If you want to attach environment metadata such as `environment=staging` to all meters, Spring Boot provides **common tags**:

~~~yaml
management:
  metrics:
    tags:
      environment: staging
      service: shop-modulith
~~~

Common tags apply broadly across managed meters. Do not use an event customizer to copy the same environment tag onto every event type when it can be configured once globally.

## 9. Verifying the Customizer with Actuator

In a learning environment, expose `metrics` (and `health`) through Actuator:

~~~yaml
# application-dev.yml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics"
~~~

Management endpoints may be protected by Spring Security or network policies; use the actual port and base path. In production, expose only to authorized users and tools.

Start the application, execute code that actually publishes `OrderPlaced` and `OrderCancelled`, and then query:

~~~bash
curl -i http://localhost:8080/actuator/metrics
curl -i http://localhost:8080/actuator/metrics/module.events.published
curl -i http://localhost:8080/actuator/metrics/module.events.published.orders.OrderPlaced
~~~

Meters may be registered **only after the event occurs for the first time**, so do not conclude the customizer is missing based solely on the metrics list right after startup.

### 9.1. Reading the Individual Meter

**Illustrative** response example for `module.events.published.orders.OrderPlaced` after publishing 6 events:

~~~json
{
  "name": "module.events.published.orders.OrderPlaced",
  "measurements": [
    { "statistic": "COUNT", "value": 6.0 }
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
      "tag": "delivery.priority",
      "values": ["STANDARD", "EXPRESS"]
    }
  ]
}
~~~

This is **not a response captured from a live application**. Actual `availableTags` and `COUNT` values depend on the code executed; inspect live data to confirm your version and customizer are active.

Filter publications specifically for `EXPRESS`:

~~~bash
curl -i "http://localhost:8080/actuator/metrics/module.events.published.orders.OrderPlaced?tag=delivery.priority:EXPRESS"
~~~

Filter simultaneously by module and priority:

~~~bash
curl -i "http://localhost:8080/actuator/metrics/module.events.published.orders.OrderPlaced?tag=module.identifier:orders&tag=delivery.priority:STANDARD"
~~~

Spring Boot Actuator allows repeating `tag=KEY:VALUE` query parameters to filter; the response aggregates meters with that name matching all filters. In multi-instance deployments, an HTTP request to one instance reflects meters on **that instance**.

### 9.2. Comparing with the Aggregate Counter

~~~bash
curl -i "http://localhost:8080/actuator/metrics/module.events.published?tag=module.identifier:orders"
~~~

The aggregate counter usually lets you filter by `module.event.type`, yet **does not necessarily** include `delivery.priority`. Check `availableTags` on each meter before filtering. If filtering `delivery.priority` on the aggregate meter fails or returns nothing, that may be **by design**: the tag was added only to the individual counter.

## 10. When Using Prometheus or Grafana

To use Prometheus, add `micrometer-registry-prometheus` and expose `/actuator/prometheus` on the management server:

~~~xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
    <scope>runtime</scope>
</dependency>
~~~

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus"
~~~

Inspect scrape output:

~~~bash
curl -s http://localhost:8080/actuator/prometheus
~~~

Micrometer names like `module.events.published.orders.OrderPlaced` may be **renamed and given a counter suffix** by the Prometheus registry, with dots in tags normalized as well. Obtain the real series and label names from scrape output or the Prometheus UI before writing PromQL; avoid guessing names.

**Suppose** scrape output contains a normalized series like:

~~~text
module_events_published_orders_OrderPlaced_total{
  module_identifier="orders",
  delivery_priority="EXPRESS"
} 4
~~~

then a five-minute `EXPRESS` publish rate query can be written using the **verified** names:

~~~promql
sum(
  rate(module_events_published_orders_OrderPlaced_total{
    module_identifier="orders",
    delivery_priority="EXPRESS"
  }[5m])
)
~~~

Do not treat this example string as a guarantee of how the Prometheus exporter renames meters. Depending on the naming convention, uppercase letters may be normalized differently. Always inspect real output.

**Why `rate()`?** Counters accumulate over an instance's lifetime and can reset on restart; `rate()`/`increase()` per time series compute rate or increase over a window, after which `sum` aggregates across multiple instances.

## 11. Distinguishing Event Metrics Customizers from Other Extension Points

| Mechanism | Purpose | Example |
| --- | --- | --- |
| `ModulithEventMetricsCustomizer` | Customize the individual counter for an event type | Add `delivery.priority=EXPRESS` when `OrderPlaced` is published |
| `ModulithObservationConvention` | Customize conventions for module observations/spans | Rename observations or add metadata to module entries |
| Spring Boot common tags / `MeterFilter` | Customize meter metadata/properties across the registry | Add `environment` to all metrics, rename tags |
| Event Publication Registry | Track publication state toward transactional listeners and manage publications | Detect incomplete publications |
| Module graph / `/actuator/modulith` | Represent modules and static dependencies in the application | `notifications → orders` because a listener depends on the event type |
| Distributed tracing | Observe instrumented operations and relationships between spans | Trace HTTP request, module entry span, listener |

Do not use `ModulithEventMetricsCustomizer` to manually add spans, control retries, modify transactions, reorder listeners, or block event publication. It is a **metric extension point**, not a business event interceptor.

## 12. Common Errors and Fixes

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| IDE cannot find `ModulithEventMetricsCustomizer` | Missing `spring-modulith-observability-api` in compile scope or wrong version | Check BOM, dependency tree, and exact package import |
| Bean exists, but counter lacks new tags | Bean not picked up by observability runtime; event type mismatch; rule not executed | Check runtime artifact, ApplicationContext, and actual event type |
| Aggregate metric lacks `delivery.priority` | Customizer enriches only the individual counter | Query the individual meter by module and event |
| `/actuator/metrics` returns 404 | Endpoint not exposed, Actuator missing, wrong management port/base path | Check Actuator config and URL |
| `/actuator/metrics` returns 401/403 | Security blocks management endpoints | Authenticate with an authorized identity; never disable security in production |
| Individual meter missing after startup | No instrumented publication recorded yet | Run the use case emitting the event, then query again |
| Huge number of time series created | Tag uses order ID, free-form text, timestamp, or too many dimensions | Switch to enums/bounded sets; remove high-cardinality tags |
| Tag value throws exception | Event field is null or mapping misses cases | Normalize to a stable fallback such as `UNKNOWN` |
| Switching to `Function<T, Counter.Builder>` yields odd metric name | Custom factory replaced original builder config | Prefer `BiConsumer` overload when only adding tags |
| Publish count differs from completed listeners | One event has multiple listeners, or async/after-commit/retry behavior | Cross-check Event Publication Registry, logs, traces |
| Prometheus series missing | Missing registry, scrape unreachable, wrong series name | Check `/actuator/prometheus` and Prometheus targets |
| Total `COUNT` drops after deploy | Counter reset on restart | Use windowed `rate()`/`increase()` instead of comparing raw totals |

When troubleshooting, trace step by step: **bean registration → observability runtime → actual event published → meter in Actuator → exporter → dashboard**. This isolates whether the bug sits in integration or data presentation.

## 13. Hands-On Exercise: From Spring Bean to Dashboard

**Scenario:** the `orders` module publishes `OrderPlaced` with `DeliveryPriority.STANDARD/EXPRESS` and `OrderCancelled` with `CancelReason`. You want to report order priority distribution and cancellation reasons.

Steps:

1. Create the two event records from Section 5 in the `orders` module and write a Spring service publishing them via `ApplicationEventPublisher`.
2. Configure runtime observability and compile-time observability API dependencies for your project version.
3. Create `EventMetricsConfiguration` inside component scan scope, registering **one bean** of `ModulithEventMetricsCustomizer` with two rules by event class.
4. In dev, expose `/actuator/metrics` while maintaining appropriate access controls.
5. Publish a total of **8 `OrderPlaced`** events (5 STANDARD, 3 EXPRESS) and **4 `OrderCancelled`** events (e.g., 2 CUSTOMER_REQUEST, 1 OUT_OF_STOCK, 1 PAYMENT_FAILED). Ensure no extra publications occur outside the scenario.
6. Query the individual counter for `OrderPlaced`, check `availableTags` to confirm `delivery.priority`, and filter both values.
7. Query the individual counter for `OrderCancelled`, using `cancel.reason` to see the three cancellation groups.
8. Compare with `module.events.published` by `module.identifier` and `module.event.type`, and explain why individual counters are not added onto the aggregate counter.
9. If Prometheus is available, inspect scrape output and write a five-minute publish rate query for `EXPRESS`.
10. Temporarily add an `order.id` tag in a test branch, observe why series counts spike, and restore the safe configuration before using any real environment.

Sample **expected results on a fresh instance with no other publications**:

| Meter | Filter | Expected Count |
| --- | --- | ---: |
| Individual counter for `OrderPlaced` | `delivery.priority=STANDARD` | 5 |
| Individual counter for `OrderPlaced` | `delivery.priority=EXPRESS` | 3 |
| Individual counter for `OrderCancelled` | `cancel.reason=CUSTOMER_REQUEST` | 2 |
| Individual counter for `OrderCancelled` | `cancel.reason=OUT_OF_STOCK` | 1 |
| Individual counter for `OrderCancelled` | `cancel.reason=PAYMENT_FAILED` | 1 |
| `module.events.published` | Module `orders`, if all events are recognized | 12 |

In this table, the individual counters for `OrderPlaced` sum to 8 and for `OrderCancelled` sum to 4. The aggregate counter of 12 is **another view** of the same 12 publications—do not sum them to 24.

**Pass criteria:** you can explain how Spring discovers the customizer bean; write a lambda accepting the event type and `Counter.Builder`; identify which meter receives the tag; read results through Actuator; and explain cardinality risks plus the distinction "publish ≠ listener success".

## 14. Self-Check Questions

1. Why must the method returning `ModulithEventMetricsCustomizer` be registered with `@Bean`?
2. In `metrics.customize(OrderPlaced.class, (event, builder) -> ...)`, what do `event` and `builder` represent?
3. Is putting `orderId` into a tag better than putting `DeliveryPriority` into a tag? Why or why not?
4. Does a customizer for an individual counter automatically add tags to the aggregate `module.events.published` counter?
5. Why is `spring-modulith-observability-api` required in compile scope when source code imports the customizer?
6. An event has two listeners and one fails: can the publish counter tell you how many listeners succeeded?
7. What do you check before writing PromQL based on Micrometer's dotted meter name?
8. When a new event type is created but never published yet, why is its absence in Actuator insufficient proof that the bean is broken?

**Answer key:** (1) so Spring places the customizer in the ApplicationContext where the framework integration finds it; (2) the domain event instance and the Micrometer `Counter.Builder` for the meter being configured; (3) `DeliveryPriority` has a bounded set of values while `orderId` has high cardinality; (4) no, per-event-type customization targets individual counters; (5) importing the type requires it on the compile classpath; (6) no, you need listener/event publication status; (7) inspect scrape output, naming conventions, and labels normalized by the exporter; (8) many meters are created lazily when the event is actually recorded.

## 15. Summary and Connection to Module Architecture

Registering `ModulithEventMetricsCustomizer` as a **Spring bean** is the mechanism Spring Modulith provides to enrich event publication metrics with tightly bounded business information. The core pattern:

~~~java
@Bean
ModulithEventMetricsCustomizer customizer() {
    return metrics -> metrics.customize(
        OrderPlaced.class,
        (event, builder) ->
            builder.tags("delivery.priority", event.priority().name())
    );
}
~~~

Always inspect results on the per-event-type individual counter, select **low-cardinality** tags, and keep sensitive data out of metric labels. To verify architecture in Spring Boot, combine the **module graph** and Actuator module metadata (static relationships), **event metrics** (publication frequency), **tracing/module entry spans** (instrumented runtime behavior), **context propagation** (maintaining correlation across thread boundaries), and the **Event Publication Registry** (publication/listener state).

### References

- [Spring Modulith — Production-ready Features: Observability Metrics](https://docs.spring.io/spring-modulith/reference/production-ready.html) — counter names, tags, and `@Bean` registration.
- [Spring Modulith — ModulithEventMetricsCustomizer API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetricsCustomizer.html) — `customize(ModulithEventMetrics)` method.
- [Spring Modulith — ModulithEventMetrics API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetrics.html) — two `customize(...)` overloads for an event class.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html) — event publication, listeners, and publication registry.
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — querying metrics and filtering by tags.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) — exposure, access, and security of management endpoints.

> **Version note:** examples are based on the current Spring Modulith API (2.x); artifacts and integration configuration may differ in older Spring Modulith/Spring Boot versions. Use a compatible BOM and verify APIs against your exact version. This lesson was authored in STEP 4; subject-matter QA takes place in a separate step.
