# What is `ModulithEventMetricsCustomizer`?

## 1. Context: Why customize metrics for application events?

In a Spring Boot application designed with **Spring Modulith**, each *application module* handles a business domain and has clear boundaries. For instance, the `ordering` module publishes an `OrderPlaced` event when an order is created; the `notification` module listens for the event to send notifications; and the `reporting` module may aggregate order counts.

During operations, we want to answer several questions:

- How many `OrderPlaced` events has the `ordering` module published?
- Does the event publication rate from the `WEB` channel differ from `MOBILE`?
- When the event publication rate spikes, can dashboards group by **sales channel type**?
- Can we add business labels without rebuilding the entire set of counters provided by Spring Modulith?

Spring Modulith supports metrics for published domain events. **`ModulithEventMetricsCustomizer`** is an extension interface for customizing how **Micrometer Counters** are built for each event type. Specifically, it lets you read event data and **add business-meaningful tags** to the corresponding counter.

This lesson belongs to the **Event customizer** chapter of the **`SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY`** module. The broader goal of the module is to generate documentation for application module boundaries and observe interactions between parts of the application using the module graph, Actuator, event metrics, tracing, and context propagation. Customizers improve the metrics perspective within that picture.

**Do not confuse its role:** a customizer changes **how information is recorded on a metric**, not how the event payload is transformed, which listener receives the event, whether retries are enabled, or whether the event has been processed successfully.

### Learning Objectives

After this lesson, you will be able to explain the `ModulithEventMetricsCustomizer` API, identify which metrics are customized, declare the right dependencies and beans, write Java examples that add tags from a domain event, inspect the results via Actuator, control cardinality, and distinguish event metrics from traces, the module graph, and the Event Publication Registry.

## 2. The Two Event Metric Families in Spring Modulith

When observability support is enabled, Spring Modulith registers two counter families for published domain events:

| Micrometer Meter | Purpose | Base Tags per Documentation |
| --- | --- | --- |
| `module.events.published` | Aggregate counter for all domain event publications. | `module.event.type`, `module.identifier`, `module.name`. |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Individual counter for each event type belonging to a module. | `module.identifier`, `module.name`; business tags can be added. |

For example, an `OrderPlaced` event from the `ordering` module can have the following meters:

~~~text
module.events.published
module.events.published.ordering.OrderPlaced
~~~

These names are **meter names in Micrometer**. Systems such as Prometheus may transform names during export (replacing dots with underscores, adding suffixes for counters, etc.), so inspect the actual exported data rather than guessing every time-series name.

### 2.1. Aggregate Counter: Built-in Grouping Dimensions

The `module.events.published` counter shows which events were published by which module. The labels defined by Spring Modulith represent structural identity and event type:

- `module.identifier`: technical identifier, for example `ordering`.
- `module.name`: display name of the module.
- `module.event.type`: recorded event type.

If your goal is simply to count total `OrderPlaced` events by module/event type, these labels are usually sufficient. A customizer is unnecessary for a question that the default metrics already answer.

### 2.2. Individual Counter: Where a Customizer Is Needed

The individual counter `module.events.published.ordering.OrderPlaced` can be enriched with tags such as `channel=web`, `channel=mobile`, or `channel=pos`. Dashboards can then display three traffic groups instead of only the total event count.

`ModulithEventMetricsCustomizer` was introduced by Spring Modulith to customize **individual event metrics** by event type. This is a specialized extension point; do not assume this callback automatically adds tags to every meter created by your application or Spring Boot.

## 3. API Contract of `ModulithEventMetricsCustomizer`

According to the Spring Modulith 2.2 Java API, the interface resides in the package:

~~~java
org.springframework.modulith.observability.ModulithEventMetricsCustomizer
~~~

It is a *functional interface* with the following conceptual method:

~~~java
void customize(ModulithEventMetrics metrics);
~~~

The `ModulithEventMetrics` object lets you register rules by the **Java type of the domain event**. The API supports two forms:

~~~java
<T> ModulithEventMetrics customize(
    Class<T> type,
    BiConsumer<T, Counter.Builder> consumer
);

<T> ModulithEventMetrics customize(
    Class<T> type,
    Function<T, Counter.Builder> factory
);
~~~

The two signatures above are **abbreviated to illustrate the API's intent**; in actual usage, include the corresponding imports for `java.util.function.*` and `io.micrometer.core.instrument.Counter`.

| Component | Role |
| --- | --- |
| `Class<T> type` | Selects the exact event type to which the customization rule applies. |
| `T event` | Specific event object, allowing you to read properties such as `channel`. |
| `Counter.Builder` | Micrometer counter builder; allows adding `tags(...)`. |
| `BiConsumer<T, Counter.Builder>` | Adjusts the default metric builder for the corresponding event. |
| `Function<T, Counter.Builder>` | Supplies your own builder when deeper changes to counter creation are needed. |

For most needs involving **adding tags**, the `BiConsumer` form is sufficient and safer because it preserves the meter name and base settings created by Spring Modulith. The `Function` form is meant for replacing the builder and requires a solid understanding of naming, default tags, dashboard compatibility, and the library version's implementation details.

### Where Does the Callback Happen?

The following diagram illustrates the logical flow and does not claim that every internal method is named identically to these boxes:

~~~mermaid
flowchart LR
    P["ordering publishes OrderPlaced"]
    O["Spring Modulith observability"]
    M["Look up rule for OrderPlaced"]
    B["Build Counter.Builder"]
    C["Customizer adds channel tag"]
    R["Micrometer MeterRegistry"]
    E["/actuator/metrics or backend"]
    P --> O --> M --> B --> C --> R --> E
~~~

Importantly, rules are **registered when Spring configures the bean**, while reading event data to customize the counter happens while recording the event. You do not need to call `customize(...)` manually every time an event is published.

## 4. Setting Up Dependencies and Observability Infrastructure

### 4.1. Dependencies for Spring Modulith Observability

With Gradle Kotlin DSL and a project managing compatible Spring Boot/Spring Modulith versions via a BOM or dependency management:

~~~kotlin
dependencies {
    // Spring Modulith instrumentation and Actuator support.
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight")

    // Allows importing the customizer interface in Java source code.
    implementation("org.springframework.modulith:spring-modulith-observability-api")

    // Needed only if exporting metrics to Prometheus.
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
~~~

`spring-modulith-starter-insight` provides Actuator and observability capabilities at runtime. `spring-modulith-observability-api` is needed in **compile scope** because the application directly references `ModulithEventMetricsCustomizer` in Java source code. When not using the Insight Starter, you can declare `spring-modulith-observability-core` at runtime along with the appropriate infrastructure dependencies.

If using Maven, the idea is similar: the insight starter in `runtime` scope, and `spring-modulith-observability-api` in the default compile scope.

**Version note:** The customizer API was introduced in Spring Modulith **1.4**. Use a version compatible with your running Spring Boot version and keep artifact versions consistent; do not arbitrarily mix 1.x and 2.x artifacts. Consult the Javadoc for your exact version line in case package names or autoconfiguration have changed.

### 4.2. Enabling Actuator for Inspection

In a development environment:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus,modulith"
~~~

- `metrics` is used to inspect the list and details of meters over HTTP.
- `prometheus` is only meaningful when the Prometheus registry is added and the endpoint is accessible.
- `modulith` exposes the application module structure; it does not return metric values.

Exposing endpoints must be paired with proper access and security configuration. In production, do not publicly expose metrics or module structure information without access controls.

### 4.3. Is Tracing Required to Use a Customizer?

**Not necessarily.** Micrometer metrics can be recorded via `MeterRegistry` even without configuring a tracing backend. Traces/spans are a separate signal: they show which modules a single execution passed through, whereas counters show how many times events were published. When distributed tracing is needed, add a tracing bridge and exporter according to the Spring Boot documentation; that is not the job of `ModulithEventMetricsCustomizer`.

## 5. Complete Example: Adding a `channel` Tag to `OrderPlaced`

Suppose an application has two modules under the root package `com.example.shop`:

~~~text
com.example.shop
├── ShopApplication.java
├── ObservabilityConfiguration.java
├── ordering
│   ├── OrderPlaced.java
│   └── OrderService.java
└── notification
    └── OrderNotificationListener.java
~~~

In this example, `ordering` publishes the event and `notification` consumes it via a listener. We want to group event volume by sales channel **without** creating a separate time series for each order ID.

### 5.1. Creating a Domain Event Type with Bounded Grouping Values

~~~java
package com.example.shop.ordering;

import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(UUID orderId, SalesChannel channel) {

    public OrderPlaced {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(channel, "channel");
    }

    public enum SalesChannel {
        WEB,
        MOBILE,
        POS
    }
}
~~~

`orderId` is used for business correlation; `channel` has only three valid values. Therefore, **`channel` is much more suitable as a metric tag than `orderId`**.

### 5.2. Publishing an Event When an Order Is Placed

~~~java
package com.example.shop.ordering;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import com.example.shop.ordering.OrderPlaced.SalesChannel;

@Service
public class OrderService {

    private final ApplicationEventPublisher events;

    public OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public UUID placeOrder(SalesChannel channel) {
        UUID id = UUID.randomUUID();

        // Illustrates the event publication point. A real application needs to persist the order
        // and define appropriate transaction boundaries.
        events.publishEvent(new OrderPlaced(id, channel));
        return id;
    }
}
~~~

This example is intentionally brief to focus on the metrics mechanism. In real business logic, you must handle transactions, data consistency, and proper event processing. **Calling `publishEvent(...)` does not mean the listener has completed successfully.**

### 5.3. Registering the `ModulithEventMetricsCustomizer` Bean

~~~java
package com.example.shop;

import java.util.Locale;
import com.example.shop.ordering.OrderPlaced;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;

@Configuration(proxyBeanMethods = false)
public class ObservabilityConfiguration {

    @Bean
    ModulithEventMetricsCustomizer modulithEventMetricsCustomizer() {
        return metrics -> metrics.customize(
            OrderPlaced.class,
            (event, builder) -> builder.tags(
                "channel",
                event.channel().name().toLowerCase(Locale.ROOT)
            )
        );
    }
}
~~~

This pattern uses the `BiConsumer<T, Counter.Builder>` form from the official API:

1. `@Bean` registers the customizer into the Spring `ApplicationContext`.
2. `metrics.customize(OrderPlaced.class, ...)` specifies the event type to customize.
3. `event.channel()` provides business data from the **current event**.
4. `builder.tags("channel", ...)` adds the tag to the individual counter for this event.
5. `toLowerCase(Locale.ROOT)` normalizes the enum into consistent values: `web`, `mobile`, or `pos`.

Because a closed enum is used, the number of `channel` values is bounded. A counter split by tags **does not create a new time series record for every order ID**.

### 5.4. Illustrative Listener

~~~java
package com.example.shop.notification;

import com.example.shop.ordering.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderNotificationListener {

    @EventListener
    void on(OrderPlaced event) {
        // Example: schedule sending an email or dispatching to another gateway.
        // The specific processing logic does not affect how the channel tag is defined.
    }
}
~~~

The listener illustrates the relationship between the `notification` module and the event provided by `ordering`. The customizer attaches the tag **when metrics record that the event was published**, without needing access to the listener's implementation. If you switch the listener to `@ApplicationModuleListener` for post-commit asynchronous processing, you still need appropriate transaction/async/context propagation configuration; the customizer does not replace those settings.

## 6. Observing the Customized Counter

### 6.1. Triggering a Few Different Events

Suppose `OrderService.placeOrder(...)` has been called several times with different channels:

| Event | `channel` | Expectation |
| --- | --- | --- |
| `OrderPlaced(id1, WEB)` | `web` | Individual counter with tag `channel=web` increments. |
| `OrderPlaced(id2, MOBILE)` | `mobile` | Individual counter with tag `channel=mobile` increments. |
| `OrderPlaced(id3, WEB)` | `web` | The same `channel=web` group increments again. |
| `OrderPlaced(id4, POS)` | `pos` | Individual counter with tag `channel=pos` increments. |

In a freshly started process with no other events, the `web` group receives two increments, `mobile` receives one, and `pos` receives one. These are **illustrative values**, not pre-existing measurements from the system.

### 6.2. Inspecting Meters via Actuator

~~~bash
curl -s http://localhost:8080/actuator/metrics

# Aggregate counter for all recorded domain events:
curl -s http://localhost:8080/actuator/metrics/module.events.published

# Individual counter for the OrderPlaced event in the ordering module:
curl -s http://localhost:8080/actuator/metrics/module.events.published.ordering.OrderPlaced

# Read the individual counter filtered by the added channel tag:
curl -s "http://localhost:8080/actuator/metrics/module.events.published.ordering.OrderPlaced?tag=channel:web"
~~~

The URLs above assume the module is recognized with identifier `ordering` and the event has the simple class name `OrderPlaced`. Actual meter names should be verified against your running Spring Modulith instance. The `/actuator/metrics` endpoint only lists registered meters; if no event has been published yet, the meter may not appear.

The `/actuator/metrics/{name}` response typically includes `name`, `measurements`, and `availableTags`. Here is an *illustrative* structure:

~~~json
{
  "name": "module.events.published.ordering.OrderPlaced",
  "measurements": [
    {
      "statistic": "COUNT",
      "value": 4.0
    }
  ],
  "availableTags": [
    {
      "tag": "channel",
      "values": ["web", "mobile", "pos"]
    }
  ]
}
~~~

When adding the query parameter `tag=channel:web`, the response reflects the filtered value rather than the entire counter. Actual values depend on published events and any other tags present in the registry.

### 6.3. Exporting via Prometheus

If `micrometer-registry-prometheus` is added and the endpoint is exposed:

~~~bash
curl -s http://localhost:8080/actuator/prometheus
~~~

You can search for lines related to the `OrderPlaced` event and the `channel` tag. **Do not take a name from `/actuator/metrics` and assume the corresponding PromQL name**: the registry and naming convention may replace dots, change casing, or normalize suffixes and labels. After checking the actual time-series name, you can build rate charts in Prometheus/Grafana grouped by `channel`.

A good dashboard should show the **event publication rate by channel** over time intervals rather than treating the cumulative counter total as a processing rate. When a pod restarts, counters can reset; Prometheus uses functions such as `rate()` or `increase()` to analyze counters over a time window.

## 7. Tag Design: Cardinality Is the Deciding Factor

Micrometer attaches tags to meters for grouping. The larger the number of tag-value combinations, the more time series must be stored, increasing memory usage, scrape traffic, storage footprint, and query complexity.

### 7.1. Which Labels Should You Choose?

| Data in Event | Use as Metric Tag? | Reason |
| --- | --- | --- |
| `channel=web/mobile/pos` | **Yes** | Small, stable value set; useful for dashboards. |
| `paymentMethod=card/bank_transfer/cash` | **Maybe** | Bounded value set if normalized. |
| `priority=normal/urgent` | **Yes** | Easy to compare business groups. |
| `orderId=UUID` | **No** | Nearly every event has a unique value, causing high cardinality. |
| `customerId` | **No** | Too many values, and may be sensitive data. |
| `email` or `phone` | **No** | Personal data and high cardinality. |
| Free-form `errorMessage` | **No** | May contain private info and unbounded values. |
| `rawUrl` with ID in path | **No** | Each request can generate a different label. |

Example of **what not to do**:

~~~java
// Avoid: creates a nearly unique tag value for every order.
metrics.customize(OrderPlaced.class, (event, builder) ->
    builder.tags("orderId", event.orderId().toString())
);
~~~

Use the `channel` tag or a bounded classification group instead. If you need to trace a specific `orderId`, use **structured logs**, span attributes governed by your data policy, or business records; do not put unique IDs into metric labels.

### 7.2. Number of Tag Combinations

Suppose the individual counter adds two tags:

- `channel` with 3 values.
- `priority` with 2 values.

If every combination occurs, the same meter can create up to **3 × 2 = 6** separate series, not counting other dimensions applied by your metrics system such as instance, environment, or region. If you replace `priority` with an `orderId` that has 100,000 values, the number of series can explode dramatically.

Good practices are:

1. Define the operational question before adding a tag.
2. Only use small value sets normalized via enums or lookup tables.
3. Keep the same tag names and value domains across deployments.
4. Do not include personal data or raw payloads in metrics.
5. Check the actual number of series after adding tags and adjust dashboards/alerts accordingly.

### 7.3. Do Not Create Dynamic Metric Names per Event Instance

`module.events.published.$moduleIdentifier.$simpleEventTypeName` uses the module identifier and **event type**, not `orderId` as part of the metric name. A customizer should preserve that distinction: keep meter names stable and express reasonable business dimensions with bounded tags.

## 8. How Does This Customizer Differ from Other Extension Mechanisms?

| Mechanism | Primary Scope | When to Use? |
| --- | --- | --- |
| `ModulithEventMetricsCustomizer` | How the individual counter for a domain event type is built, especially business tags. | You want to group `OrderPlaced` publication counts by `channel`. |
| `ModulithObservationConvention` | Micrometer Observation conventions for module entry, such as observation/span names and tags. | You want to adjust module-entry observation/span conventions. |
| Micrometer `MeterFilter` | Broad policies applied across the registry, such as filtering or renaming meter IDs. | You want to limit, deny, or normalize metrics across many components. |
| `ApplicationModules.verify()` | Verifies dependency rules and module boundaries from source code. | You want to detect illegal module dependencies or cyclic dependencies. |
| `/actuator/modulith` | Exposes module structure at runtime. | You want to inspect the recognized module graph. |
| Event Publication Registry | Tracks publication and completion status of transactional listeners. | You want to manage event processing and republish incomplete publications. |
| Traces and context propagation | Observes execution steps and links traces across threads/processes. | You want to investigate a specific request or asynchronous listener. |

Example scenario: a dashboard shows an unusual spike in `OrderPlaced(channel=web)`. The customizer helps you **spot the change by channel**. To know how many emails were actually sent successfully, you need business metrics from the listener or event processing status. To understand why the listener is slow, use traces and logs; to check whether interactions violate module boundaries, use the module graph and static verification.

## 9. Common Issues and How to Resolve Them

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| Cannot import `ModulithEventMetricsCustomizer` | Missing `spring-modulith-observability-api` in compile scope, or version is too old. | Check artifacts/API and compatible Spring Modulith BOM. |
| App runs but no event metrics appear | Missing observability runtime, no matching domain event published, or module not properly recognized. | Check Insight Starter/core, event source, logs, and `/actuator/metrics`. |
| Default counter exists, but `channel` is missing | Customizer bean not scanned/registered, registered event type differs from actual type, or no new event published yet. | Check `@Configuration`, `@Bean`, `OrderPlaced.class`, and test publication. |
| Tag only appears on individual counter, not `module.events.published` | Customizer is designed to enrich the **individual event counter**. | Query the individual meter; do not confuse it with the aggregate counter. |
| Counter has only one `channel` value | Test traffic only came from one channel, or values were normalized into a single group. | Publish events from multiple channels and inspect `availableTags`. |
| Series count explodes | High-cardinality tags like `orderId`, `customerId`, or arbitrary payloads. | Remove unbounded tags; use enums/fixed groups; check metrics backend. |
| `/actuator/metrics` returns 404 | Endpoint not exposed, access restricted, or wrong URL/port. | Review management config and Spring Security. |
| Counter missing in `/actuator/prometheus` | Missing registry, endpoint not exposed, or no event published yet. | Check dependencies, endpoints, and converted meter names. |
| Counter increments while listener fails | Metric counts event **publications**, not successful listener completions. | Check logs/traces and Event Publication Registry status if used. |
| One deployment has different tags than another | Tag names/values changed or config differs between versions. | Standardize tags and enforce conventions in CI/reviews. |

### Short Diagnostic Workflow

When custom tags do not appear, check in order:

1. Confirm the domain event is actually published from a module recognized by Spring Modulith.
2. Confirm `spring-modulith-starter-insight` or `spring-modulith-observability-core` is on the runtime classpath.
3. Confirm `spring-modulith-observability-api` is on the compile classpath and the `ModulithEventMetricsCustomizer` bean has been scanned.
4. Confirm the class passed to `metrics.customize(OrderPlaced.class, ...)` matches the exact runtime event class.
5. Publish a new event, then query the **individual counter**, inspect `availableTags`, and filter with `tag=channel:web`.
6. If `/actuator/metrics` is correct but dashboards still lack data, inspect the registry, exporter, scrape job, and metric/label renaming rules.

Do not change metric names, tracing configuration, and events all at once before identifying which step is failing.

## 10. Verification with a Hands-on Scenario

Suppose the sample application runs at `localhost:8080` with the configuration and classes from Sections 4–5 added. Perform these steps:

1. Start the application and verify the customizer bean was created (via configuration logs or a debugger in development).
2. Call `placeOrder(WEB)` twice and `placeOrder(MOBILE)` once; ensure the events are published.
3. Query `/actuator/metrics/module.events.published.ordering.OrderPlaced` and confirm the `channel` tag is present.
4. Query with `tag=channel:web` and `tag=channel:mobile` to observe the two separate groups.
5. Temporarily try replacing the tag with `orderId` in an isolated test branch to evaluate why the number of meters/series grows with event count; then restore the `channel` tag.
6. Compare with the aggregate counter `module.events.published`. Explain why module/event type info is default there, whereas `channel` is added on the individual counter.

### Expected Results Table

| Check | Expected in Example |
| --- | --- |
| Customizer bean present | `ModulithEventMetricsCustomizer` is recognized by Spring. |
| `OrderPlaced` event published | The event's individual meter appears after recording. |
| `availableTags` includes `channel` | Values `web`, `mobile` appear once both event types have been published. |
| Filter `channel=web` | The web group counter reflects web publications in the current run. |
| Filter `channel=mobile` | The mobile group counter is tracked separately. |
| Listener throws an error | The event publication counter may still increment; inspect the listener using other signals. |

Actual results also depend on other published events, when the application started, how the registry records counters, and monitoring configuration. Do not require the counter total to equal an exact absolute number if the test environment is not isolated.

## 11. Self-Check Questions

**Question 1.** What is `ModulithEventMetricsCustomizer`?

**Answer:** An interface for registering how counters are customized for each application/domain event type recorded by Spring Modulith, commonly used to add business tags based on event content.

**Question 2.** Why does the example pass `OrderPlaced.class` to `metrics.customize(...)`?

**Answer:** The API maps customization rules by **specific event type**. Data from events of that type is passed into the callback to adjust the `Counter.Builder`.

**Question 3.** Why is `channel` suitable as a tag while `orderId` is not?

**Answer:** `channel` has a bounded set of values and is useful for dashboards; `orderId` is nearly unique per event, causing high cardinality and high storage cost.

**Question 4.** Does a customizer make `/actuator/modulith` display a new module?

**Answer:** No. The `modulith` endpoint reflects module structure; the customizer only adjusts event counters.

**Question 5.** Does an increment in the `OrderPlaced` counter prove that the listener sent the email successfully?

**Answer:** No. The counter measures recorded event publications. You need processing outcome metrics/logs/traces or the Event Publication Registry to evaluate the listener.

**Question 6.** Which API should you look up if you want to adjust conventions for module-entry spans rather than event counters?

**Answer:** `ModulithObservationConvention` and the corresponding observation/tracing infrastructure, not `ModulithEventMetricsCustomizer`.

## 12. References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/2.2/production-ready.html): describes the two event metric groups, default tags, and the `ModulithEventMetricsCustomizer` bean.
- [Spring Modulith — `ModulithEventMetricsCustomizer` Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetricsCustomizer.html): interface and `customize(ModulithEventMetrics)` method.
- [Spring Modulith — `ModulithEventMetrics` Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetrics.html): the two overloads of `customize(Class<T>, ...)`.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): application events and event handling in a modular architecture.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): `MeterRegistry`, Actuator metrics, and how to read meters.
- [Micrometer — Concepts: Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): counter semantics, rates, and tag usage.

**Takeaway:** `ModulithEventMetricsCustomizer` is an extension point for **enriching the counter of each domain event type** with business attributes that have a small, stable set of values. Use it to see which events are published from where and by which group, then combine it with the module graph, logs, traces, and event processing status to evaluate both architecture and runtime behavior.
