# Testing Event Publication Metrics

## 1. Why Test Event Publication Metrics?

In the **Testing** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module, we learn how to verify the metrics that Spring Modulith records when application modules publish domain events. When an application has modules such as `order`, `payment`, and `inventory`, event publication is a key way for modules to communicate without depending directly on each other's implementations.

Spring Modulith provides observability metrics to count published domain events. These counters help answer operational questions:

- Which module is publishing events?
- Which event types occur most frequently?
- Did event publishing frequency spike unexpectedly after a deployment?
- Does a business flow publish events as expected?
- Are custom tags added to an event's individual counter?

Metric testing needs to verify that **publishing an event increments the counters accurately** and that tags identifying the module and event carry the expected values. Such tests complement business-level event publication testing while catching observability configuration errors before deploying dashboards.

### Learning Objectives

1. Understand the two event publication counters registered by Spring Modulith.
2. Distinguish event publication count metrics from the Event Publication Registry that tracks listener lifecycles.
3. Configure observability support and MeterRegistry in the application.
4. Write integration tests verifying both the aggregate counter and per-event-type counters.
5. Test custom tags using `ModulithEventMetricsCustomizer`.
6. Verify metrics through Actuator and Prometheus exposition.
7. Handle cumulative counters, async listeners, test contexts, and cardinality.
8. Diagnose cases where an event is published but metrics do not appear.

## 2. What Do Event Publication Metrics Measure?

Spring Modulith observability registers two counter forms for domain events published in an application.

| Metric | Meaning | Low-cardinality tags |
| --- | --- | --- |
| `module.events.published` | Aggregate counter of event publications | `module.event.type`, `module.identifier`, `module.name` |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Dedicated counter for an event type within a module | `module.identifier`, `module.name` |

For example, suppose the `order` module publishes the `OrderCompleted` event. The two corresponding counters can be represented as follows:

```text
module.events.published
  module.identifier = order
  module.name = Order
  module.event.type = OrderCompleted
  count = 1

module.events.published.order.OrderCompleted
  module.identifier = order
  module.name = Order
  count = 1
```

The aggregate counter helps analyze event publications across the whole application or filter by module/event type. The per-event counter makes it easy to inspect a specific domain event type without relying on the event type tag of the aggregate metric.

The dedicated metric name is composed of the technical module identifier and the simple event type name. When writing tests, use the exact identifier detected by Spring Modulith from your package/module arrangement.

### 2.1. The Metric Is a Counter, Not a Timer

Event publication metrics are counters. Their value increases when an event is published; the counter itself does not measure:
- How long listeners take to process the event.
- How many listeners succeeded.
- How many events are pending.
- Retry counts or abandoned publication counts.
- Latency from publication to listener completion.

You can use `rate()` or `increase()` on the counter in Prometheus to compute rates or total event volume over a time window. A counter does not replace tracing/timers when you need to measure listener latency. To track processing status, use the Event Publication Registry or dedicated business metrics.

### 2.2. Publication Metrics and the Event Publication Registry Are Different

These two mechanisms serve different purposes:

| Mechanism | What does it track? | When to use |
| --- | --- | --- |
| Event publication metric | Number of published domain events | Dashboards, trends, throughput, and alerts |
| Event Publication Registry | Publication status per transactional listener | Tracking pending, processing, completed, failed, and resubmissions |

In Spring Modulith 2.x, a publication has a lifecycle such as `PUBLISHED`, `PROCESSING`, `COMPLETED`, `FAILED`, `RESUBMITTED`, and `ABANDONED` (the ABANDONED state was added in 2.2). Aggregate metrics do not replace these states.

For example: the `module.events.published` counter increments when order publishes `OrderCompleted`. That does not prove the inventory listener succeeded. To verify listener completion, check the publication registry or the corresponding business outcome.

## 3. Preparing Dependencies and MeterRegistry

### 3.1. Enabling Spring Modulith Observability

You can use the Spring Modulith Insight starter to bring actuator and observability support into the application:

```groovy
dependencies {
    implementation platform(
        "org.springframework.modulith:spring-modulith-bom:$springModulithVersion"
    )

    // Core APIs and module detection used by the application.
    implementation "org.springframework.modulith:spring-modulith-starter-core"

    runtimeOnly "org.springframework.modulith:spring-modulith-starter-insight"

    // If exporting metrics to Prometheus is needed.
    runtimeOnly "io.micrometer:micrometer-registry-prometheus"

    testImplementation "org.springframework.boot:spring-boot-starter-test"
    testImplementation "org.springframework.modulith:spring-modulith-starter-test"
}
```

Use a Spring Modulith BOM version compatible with your project's Spring Boot line. The Insight starter includes observability support; the application still needs an appropriate MeterRegistry and can add exporters/registries depending on the monitoring platform.

If you only need event metrics without the module actuator, you can use `spring-modulith-observability-core` at runtime instead of the Insight starter. You do not need to declare both if the Insight starter already pulls observability core into the dependency graph.

### 3.2. Adding the API When a Customizer Is Needed

If the application needs to customize counters per event type, add `spring-modulith-observability-api` at compile scope:

```groovy
dependencies {
    implementation "org.springframework.modulith:spring-modulith-observability-api"
}
```

This artifact provides the `ModulithEventMetricsCustomizer` API to configure custom tags or counter creation for an event type. Adding the customizer API does not replace observability core runtime.

### 3.3. MeterRegistry in Tests

Spring Boot auto-configures a MeterRegistry when a Micrometer registry is on the classpath. In integration tests, you can inject `MeterRegistry` to inspect counters directly. If a test profile has no registry, add a test registry such as `SimpleMeterRegistry` or configure a dedicated registry in the test context.

Example when a test only needs to read counter values:

```java
@Autowired
MeterRegistry meterRegistry;
```

Do not create a separate registry in the test and assert against it if the application actually records metrics into a different registry. Always inject the exact bean used by instrumentation.

## 4. Preparing a Sample Module and Domain Event

Suppose the application has root package `com.acme.shop` and an `order` module in `com.acme.shop.order`. This module publishes `OrderCompleted` when an order completes.

You can annotate the application's main class with `@Modulithic` to explicitly declare the root package Spring Modulith uses to detect application modules:

```java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.modulith.Modulithic;

@Modulithic
@SpringBootApplication
public class ShopApplication {}
```

### 4.1. Declaring the Event

```java
package com.acme.shop.order;

import java.util.UUID;

public record OrderCompleted(
        UUID orderId,
        SalesChannel channel
) {}
```

Place the enum in a separate file `SalesChannel.java` in the same package:

```java
package com.acme.shop.order;

public enum SalesChannel {
    WEB, STORE
}
```

`SalesChannel` is an enum with a finite set of values. This example will use it later as a custom metric tag.

### 4.2. Publishing the Event from a Module Service

```java
package com.acme.shop.order;

import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderManagement {

    private final ApplicationEventPublisher events;

    public OrderManagement(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void complete(UUID orderId, SalesChannel channel) {
        // Order state transition steps are executed here.
        events.publishEvent(new OrderCompleted(orderId, channel));
    }
}
```

In tests, call `OrderManagement.complete(…)` so the event is published from a component belonging to the `order` module. This gives Spring Modulith the appropriate module context to attach identifier and name tags to the metric.

If an event is published from a test helper outside the module package or from a non-Spring-managed component, the resulting module metadata may differ from the real execution path. Always test through the module's business entry point.

To illustrate interaction between two modules, the inventory module can register a listener for this event:

```java
package com.acme.shop.inventory;

import com.acme.shop.order.OrderCompleted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryManagement {

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        // Inventory business processing.
    }
}
```

In real applications, `@ApplicationModuleListener` typically processes events after transaction commit. Integration tests checking only publication counters do not need to wait for the listener to finish; if testing inventory side effects, configure transactions and wait for listener outcomes separately.

## 5. Testing Aggregate and Per-Event Counters

Integration tests should start a real application context so observability auto-configuration, module detection, event publisher, and MeterRegistry work together.

### 5.1. Writing the Integration Test

```java
package com.acme.shop.order;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class OrderEventMetricsIntegrationTests {

    @Autowired
    OrderManagement orderManagement;

    @Autowired
    MeterRegistry meterRegistry;

    @Test
    void incrementsAggregateAndIndividualEventCounters() {

        var aggregateTags = new String[] {
            "module.identifier", "order",
            "module.event.type", "OrderCompleted"
        };

        var individualTags = new String[] {
            "module.identifier", "order"
        };

        double aggregateBefore =
                count("module.events.published", aggregateTags);

        double individualBefore =
                count("module.events.published.order.OrderCompleted",
                        individualTags);

        orderManagement.complete(UUID.randomUUID(), SalesChannel.WEB);

        double aggregateAfter =
                count("module.events.published", aggregateTags);

        double individualAfter =
                count("module.events.published.order.OrderCompleted",
                        individualTags);

        assertThat(aggregateAfter).isEqualTo(aggregateBefore + 1);
        assertThat(individualAfter).isEqualTo(individualBefore + 1);
    }

    private double count(String name, String... tags) {
        Counter counter = meterRegistry.find(name)
                .tags(tags)
                .counter();

        return counter == null ? 0.0 : counter.count();
    }
}
```

This test verifies two things:
- The aggregate counter increases by one for the `OrderCompleted` event belonging to the `order` module.
- The dedicated counter for `OrderCompleted` in the `order` module also increases by one.

Tag names and values must match actual module metadata. If the module has a display name other than `Order`, that does not affect the query in this example because the test filters by `module.identifier`.

### 5.2. Why Compare Deltas Instead of Absolute Values?

MeterRegistry usually lives as long as the application context. If multiple tests share the same context, a counter may already have been incremented by an earlier test. Therefore, do not always assert that the counter equals exactly `1`.

A safe approach is:
1. Read the value before performing the action.
2. Call the business action that publishes the event once.
3. Read the counter again.
4. Assert that the difference increased by exactly one.

If a test requires a completely clean initial state, use a separate context or refresh the context for that test class. Do not reset a shared registry across parallel tests because it can interfere with other tests.

### 5.3. Testing Multiple Publications

You can extend the test to publish two events and verify a delta of two:

```java
double before = count(
        "module.events.published",
        "module.identifier", "order",
        "module.event.type", "OrderCompleted"
);

orderManagement.complete(UUID.randomUUID(), SalesChannel.WEB);
orderManagement.complete(UUID.randomUUID(), SalesChannel.STORE);

double after = count(
        "module.events.published",
        "module.identifier", "order",
        "module.event.type", "OrderCompleted"
);

assertThat(after - before).isEqualTo(2.0);
```

Do not put `orderId` into a tag just to distinguish two events. Each new ID creates a new time series and increases cardinality.

## 6. Testing Custom Tags with ModulithEventMetricsCustomizer

Spring Modulith allows adding tags to an event type's individual counter via `ModulithEventMetricsCustomizer`. This is appropriate when dashboards need to group by a business attribute with a bounded set of values, such as channel, region tier, or event category.

### 6.1. Declaring the Customizer

```java
package com.acme.shop.observability;

import com.acme.shop.order.OrderCompleted;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;

@Configuration
class EventMetricsConfiguration {

    @Bean
    ModulithEventMetricsCustomizer eventMetricsCustomizer() {
        return metrics -> metrics.customize(
                OrderCompleted.class,
                (event, builder) ->
                        builder.tags("sales_channel", event.channel().name())
        );
    }
}
```

The customizer in this example adds `sales_channel` to the dedicated counter of `OrderCompleted`. Since the values are only `WEB` or `STORE`, cardinality is bounded.

According to the API, `customize(Class, BiConsumer)` receives the event instance and a `Counter.Builder` initialized for the event type. Another overload accepts a `Function` to customize how the builder is created. If you are only adding tags, the `BiConsumer` overload is sufficient.

### 6.2. Testing the Custom Tag

Add an assertion for the individual counter:

```java
double before = count(
        "module.events.published.order.OrderCompleted",
        "module.identifier", "order",
        "sales_channel", "WEB"
);

orderManagement.complete(UUID.randomUUID(), SalesChannel.WEB);

double after = count(
        "module.events.published.order.OrderCompleted",
        "module.identifier", "order",
        "sales_channel", "WEB"
);

assertThat(after - before).isEqualTo(1.0);
```

The aggregate counter `module.events.published` keeps its standard tag set. The customizer is documented by Spring Modulith to enrich **individual event metrics**. Therefore, check custom tags on the dedicated meter for the event type.

### 6.3. Choosing Low-Cardinality Custom Tags

Use attributes that:
- Have a small, controlled set of values.
- Provide analytical meaning on dashboards.
- Do not change continuously per event.
- Contain no identifying or sensitive data.

Do not use `orderId`, email, customer ID, UUID, request ID, or payload as metric tags. Those values can differ on nearly every event and cause the number of time series to grow rapidly.
## 7. Testing Event Publication with PublishedEvents

`PublishedEvents` and event publication metrics test two different aspects. `PublishedEvents` verifies whether a business event was published; MeterRegistry verifies whether observability counters incremented.

Example using `@ApplicationModuleTest`:

```java
package com.acme.shop.order;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderModuleEventTests {

    @Autowired
    OrderManagement orderManagement;

    @Test
    void publishesOrderCompleted(PublishedEvents events) {

        orderManagement.complete(UUID.randomUUID(), SalesChannel.WEB);

        assertThat(events.ofType(OrderCompleted.class))
                .hasSize(1);
    }
}
```

This is a module test focused on event publication. It does not automatically verify metric counters. If you want to test both in the same test, you need to configure observability and inject MeterRegistry; for metric tests, a full application context is usually more convenient to ensure instrumentation is auto-configured.

## 8. Verifying Through Actuator and Prometheus

### 8.1. Exposing Metrics Endpoints

To inspect directly in a running environment, expose the metrics and Prometheus endpoints:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus"
```

In production, expose endpoints only according to the system's security policy. Do not open management endpoints publicly just to check metrics.

### 8.2. Reading the Aggregate Counter via Actuator

Call the endpoint:

```bash
curl "http://localhost:8080/actuator/metrics/module.events.published"
```

You can filter by module and event type:

```bash
curl "http://localhost:8080/actuator/metrics/module.events.published?tag=module.identifier:order&tag=module.event.type:OrderCompleted"
```

The metrics endpoint response typically includes:
- Metric name.
- Measurement with statistic `COUNT`.
- Counter value.
- List of available tags and filterable values.

To inspect the per-event counter, use its corresponding metric name:

```bash
curl "http://localhost:8080/actuator/metrics/module.events.published.order.OrderCompleted"
```

If the endpoint returns 404, check observability support, the actual metric name, and whether the registry has registered the meter.

### 8.3. Checking Prometheus Exposition

When using the Prometheus registry, the `/actuator/prometheus` endpoint outputs metrics with normalized names and tags. For example, the aggregate counter looks roughly like:

```text
module_events_published_total{
  module_identifier="order",
  module_name="Order",
  module_event_type="OrderCompleted"
} 1.0
```

Micrometer converts dots in metric/tag names into Prometheus-compatible formatting. Check the actual output of the registry version in use before writing PromQL queries or alert rules.

## 9. Testing When Listeners Are Asynchronous

One module may publish an event and another module may handle it via `@ApplicationModuleListener`. Listeners are typically processed using Spring Modulith's transactional/asynchronous mechanism.

Remember:
- The event publication metric counts published events.
- A listener may start or finish after the counter has already incremented.
- Do not wait for listener completion solely to assert the publication counter.
- If testing listener side effects, wait for actual processing conditions using an appropriate synchronization mechanism such as Awaitility or the Scenario API.
- If a listener fails, the publication counter does not automatically turn into a failure counter.

For example: order publishes `OrderCompleted` and inventory updates stock. Order's counter increments when the event is published. To verify that stock was updated, assert inventory state or publication status; do not infer it from the counter.

### 9.1. Testing the Event Publication Registry Separately

For transactional listeners, the Event Publication Registry stores publications per listener and tracks their lifecycle. In Spring Modulith 2.x, statuses can include:

| Status | Meaning |
| --- | --- |
| `PUBLISHED` | Publication recorded and awaiting processing |
| `PROCESSING` | Listener picked up the publication and is running |
| `COMPLETED` | Listener finished successfully |
| `FAILED` | Listener failed or publication was marked stale |
| `RESUBMITTED` | Failed publication was resubmitted |
| `ABANDONED` | Policy decided to stop retrying (since 2.2) |

If the goal is verifying listener completion, use the appropriate Event Publication Registry API and configure required persistence. Metric counters cannot replace this status check. For JDBC or JPA, Spring Modulith offers corresponding persistence starters such as `spring-modulith-starter-jdbc` and `spring-modulith-starter-jpa`. This publication storage infrastructure is only needed when inspecting/recovering lifecycles; counter metric tests do not require setting up a publication store.

## 10. Recommended Test Scenarios

| Case | Action | Expectation |
| --- | --- | --- |
| Single event published | Call service to publish one event | Aggregate and per-event counters increment by 1 |
| Two events of same type | Publish two instances of same event type | Corresponding counters increment by 2 |
| Two different event types | Publish two event types | Aggregate counter increments for each; per-event counters are separate |
| Two modules publish events | Call services in two modules | `module.identifier` tag distinguishes publishers |
| Valid custom tag | Publish event with channel WEB | Per-event counter has tag `sales_channel=WEB` |
| Listener runs async | Publish event with async listener | Publication counter increments; listener completion verified separately |
| Listener fails | Deliberately make listener throw exception | Publication counter still reflects published event; registry status reflects failure |
| Observability disabled | Run context without observability support | No Modulith event counters present; configuration test catches it |
| Counter carried over from prior test | Shared context/registry | Compare deltas, isolate tests, and check call paths |

Not every application needs all of the cases above. Pick the cases that reflect critical event flows and the system's tag conventions.

## 11. Troubleshooting When Metrics Do Not Appear

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Missing `module.events.published` | Missing observability core/Insight or MeterRegistry | Check runtime dependencies and registry bean |
| Metric exists without expected module tags | Event published outside module context or module detection missed package | Publish via a module-owned Spring bean and check package/module arrangement |
| Aggregate metric exists but per-event metric is missing | Querying wrong event name or wrong technical module identifier | Check simple event type name and registered meter names |
| Counter does not increment in test | Test did not call event-publishing service or used a different registry | Inject the real service and the application context's MeterRegistry |
| Counter increments more than expected | Shared test context, another test publishes the same event, or business flow publishes multiple times | Compare deltas, isolate tests, and inspect call paths |
| Custom tag missing | Missing observability API compile dependency or customizer bean not registered | Check beans and `spring-modulith-observability-api` |
| Custom tag appears on wrong meter | Inspecting aggregate metric instead of individual event metric | Check the per-module/event-type dedicated counter |
| Prometheus endpoint lacks metric | Endpoint not exposed or registry is not Prometheus | Check `management.endpoints.web.exposure.include` and registry |
| Prometheus metric name differs | Micrometer normalizes meter/tag names | Check raw `/actuator/prometheus` output |
| Metric increments but listener has not finished | Metric counts publication, not listener completion | Check listener and Event Publication Registry |
| Metric cardinality too high | Customizer adds order ID/customer ID or dynamic data | Remove high-cardinality tags; use bounded enums/categories |

### Recommended Debug Order

1. Confirm that the application has Spring Modulith observability enabled.
2. Confirm that MeterRegistry is managed by Spring Boot.
3. Call the actual service to publish an event within the module.
4. Check both the aggregate metric name and the per-event metric name.
5. Check default tags: module identifier, module name, and event type.
6. Check the customizer bean if using custom tags.
7. Check Actuator endpoints and Prometheus exposition.
8. If you need to know whether a listener succeeded, check the publication registry separately.

## 12. Rules for Stable Metric Tests

- Use integration tests with a real application context when verifying auto-configuration.
- Invoke a module business service to generate events.
- Use counter deltas to avoid depending on registry state from other tests.
- Do not use fixed sleep times to test publication counters if event publishing is synchronous.
- If a listener is asynchronous, wait for listener side effects using an explicit condition; do not use publication metrics as a completion signal.
- Use stable module identifiers and event types in queries.
- Add only custom tags with a bounded set of values.
- Avoid resetting a global MeterRegistry in tests running in parallel.
- Separate publication metric tests from Event Publication Registry lifecycle tests.
- Inspect real Prometheus output before writing queries/dashboards that depend on normalized names.

## 13. Hands-On Exercise

An e-commerce application has `order` and `inventory` modules. The order module publishes `OrderCompleted` after an order completes. The inventory module receives the event via `@ApplicationModuleListener` to update stock. Dashboards need to show total events and events by sales channel.

**Requirements**

1. Declare dependencies to enable Spring Modulith event metrics.
2. Write an integration test verifying that the aggregate counter `module.events.published` increments after calling `OrderManagement.complete`.
3. Verify that the dedicated counter `module.events.published.order.OrderCompleted` increments by exactly one.
4. Create a `ModulithEventMetricsCustomizer` adding the `sales_channel` tag from the enum.
5. Write an assertion for the individual counter with tag `sales_channel=WEB`.
6. Explain why `orderId` should not be added as a metric tag.
7. Explain why the publication metric incrementing does not prove the inventory listener has completed.
8. State how to check listener status using the Event Publication Registry.

**Suggested Answers**

- Use the Spring Modulith Insight starter or observability core runtime; use a BOM compatible with Spring Boot.
- Inject MeterRegistry in `@SpringBootTest` and compare counter values before/after publishing.
- Use the dedicated counter name composed of module identifier and simple event type name.
- The customizer adds a tag from an enum with a finite set of values; the customizer API requires `spring-modulith-observability-api` at compile scope.
- `orderId` has high cardinality and is unsuitable as a metric label.
- Counters measure event publication; listener completion requires checking publication status or side effects.
- Use the Event Publication Registry to inspect `PUBLISHED`, `PROCESSING`, `COMPLETED`, `FAILED`, and related statuses.

## 14. Takeaway

**Testing event publication metrics verifies that counters increment properly when modules publish domain events.** Spring Modulith provides the aggregate counter `module.events.published` and per-module/event-type counters. The aggregate counter carries event type, module identifier, and module name tags; dedicated counters carry module identifier and module name. `ModulithEventMetricsCustomizer` allows enriching individual event metrics with additional tags.

Use integration tests with the application context's real MeterRegistry, invoke a module service to publish events, and compare counters before and after. Verify custom tags with low-cardinality values. Clearly distinguish publication metrics from the Event Publication Registry: metrics count published events, whereas the registry tracks processing status for each transactional listener. This ensures tests verify the right signal and dashboards do not misinterpret publication as successful processing.

## References

1. [Spring Modulith – Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): event publication counters, default tags, and ModulithEventMetricsCustomizer.
2. [Spring Modulith – ModulithEventMetrics API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetrics.html): customizing Counter.Builder per event type.
3. [Spring Modulith – ModulithEventMetricsCustomizer API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetricsCustomizer.html): contract for the customizer bean.
4. [Spring Modulith – ModulithMetrics API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithMetrics.html): definition of aggregate event metric and low-cardinality keys.
5. [Spring Modulith – Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): event publication, ApplicationModuleListener, Event Publication Registry, and lifecycle.
6. [Spring Boot – Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): MeterRegistry, Actuator metrics endpoint, and registry integrations.
7. [Spring Modulith – Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `PublishedEvents`, and application-module-scoped testing.
