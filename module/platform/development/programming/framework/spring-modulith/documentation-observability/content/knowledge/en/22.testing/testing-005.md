# Testing Custom Event Metrics

## 1. Goal: Verifying That Event Metrics Reflect Business Data Accurately

In a Spring Boot application using **Spring Modulith**, the `order` module might publish an `OrderPlaced` event. Spring Modulith automatically records the number of published events with Micrometer counters. When deeper analysis is needed, the application can add tags such as `sales.channel` so dashboards can distinguish events originating from `WEB`, `MOBILE`, or `PARTNER`.

A custom event metric is only valuable when tests prove three things:

1. **The customizer is loaded into the ApplicationContext** and applied to the intended event type.
2. **The counter increments when the event is published**, while carrying the custom tag with the expected value.
3. **The tag does not cause cardinality explosion** or leak sensitive data into the metrics system.

This lesson belongs to the **Testing** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. This learning module uses Spring Modulith to document application module boundaries and observe interactions across parts of Spring Boot through the module graph, Actuator, event metrics, tracing, and context propagation. The direct topic here is **testing custom event metrics**: configuring `ModulithEventMetricsCustomizer`, publishing events in tests, reading counters from `MeterRegistry`, verifying tags and values, testing misconfiguration cases, and integrating into CI.

After this lesson, you will be able to:

- Distinguish default publication metrics from application-added tags.
- Configure `ModulithEventMetricsCustomizer` for an event type.
- Use `@SpringBootTest` and `MeterRegistry` to check real counters.
- Verify that different events create separate series according to bounded tags.
- Avoid mistakenly treating an event publish counter as a listener handling counter.
- Keep tests independent of Prometheus, OTLP, or external monitoring backends.

## 2. Which Event Metrics Does Spring Modulith Create?

When Spring Modulith observability is enabled, the framework registers two types of counters for domain events:

| Metric | Meaning |
| --- | --- |
| `module.events.published` | Aggregate counter of published events across the application. |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Dedicated counter for an event type, which can be enriched with tags from event data. |

The aggregate counter includes default low-cardinality tags:

| Tag | Meaning |
| --- | --- |
| `module.event.type` | Type of the published event. |
| `module.identifier` | Identifier of the source module. |
| `module.name` | Display name of the source module. |

The per-event-type counter has `module.identifier` and `module.name`. `ModulithEventMetricsCustomizer` allows adding tags to that dedicated counter. For example, the `OrderPlaced` event can add the `sales.channel=WEB` tag.

**Distinction:** this counter records that an event was published. It does not confirm that listeners finished running, transactional listeners committed, or business tasks completed. To test listener handling, test listener outcomes or the Event Publication Registry separately.

## 3. Preparing Dependencies for Observability and Testing

The examples below use **Spring Modulith 2.2.x** and **Spring Boot 4.2.x**. Manage versions via the Spring Boot plugin/dependency management and a compatible Spring Modulith BOM; do not pin Modulith modules to mismatched versions.

~~~groovy
dependencies {
    // Actuator + Spring Modulith observability support.
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'

    // Compile-time API to declare ModulithEventMetricsCustomizer.
    implementation 'org.springframework.modulith:spring-modulith-observability-api'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-micrometer-metrics-test'
    testImplementation 'org.springframework.boot:spring-boot-resttestclient'
}
~~~

`spring-modulith-starter-insight` brings Actuator and observability core into runtime. Because the application's configuration class references `ModulithEventMetricsCustomizer`, `spring-modulith-observability-api` is needed at compile scope. `spring-boot-micrometer-metrics-test` provides test auto-configuration for `MeterRegistry` in Spring Boot 4.x.

The `spring-boot-resttestclient` dependency is only needed if you run the HTTP Actuator testing section in section 10; counter tests using `MeterRegistry` do not need this client.

If the project does not use the Insight starter, you can declare `spring-modulith-observability-core` at runtime alongside `spring-modulith-observability-api` at compile scope; you still need to configure Actuator/Micrometer appropriately for the application.

## 4. Creating an Event Type with an Attribute Used as a Metric Tag

Suppose the application's package arrangement is as follows:

~~~text
com.example.shop
├── ShopApplication.java
├── order
│   ├── OrderPlaced.java
│   └── SalesChannel.java
└── observability
    └── EventMetricsConfiguration.java
~~~

The application class sits in the root package so Spring Modulith recognizes the `order` module:

~~~java
package com.example.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
}
~~~

Declare the event and the sales channel value set:

~~~java
package com.example.shop.order;

public enum SalesChannel {
    WEB,
    MOBILE,
    PARTNER
}
~~~

~~~java
package com.example.shop.order;

public record OrderPlaced(
        String orderId,
        SalesChannel salesChannel) {
}
~~~

`orderId` is per-order identifying data with a nearly unbounded number of values. `salesChannel` has only three defined values, making it far more suitable as a metric tag.

## 5. Registering ModulithEventMetricsCustomizer

`ModulithEventMetricsCustomizer` is a Spring bean. Inside its `customize` callback, call `metrics.customize(EventType.class, BiConsumer)` to modify the `Counter.Builder` for the target event type:

~~~java
package com.example.shop.observability;

import com.example.shop.order.OrderPlaced;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;

@Configuration(proxyBeanMethods = false)
class EventMetricsConfiguration {

    @Bean
    ModulithEventMetricsCustomizer orderEventMetricsCustomizer() {
        return metrics -> metrics.customize(
                OrderPlaced.class,
                (event, builder) -> {
                    builder.tag("sales.channel", salesChannelTag(event));
                });
    }

    static String salesChannelTag(OrderPlaced event) {
        return event.salesChannel().name();
    }
}
~~~

The customizer only adds the `sales.channel` tag to the `OrderPlaced` counter. Other event types still use their default individual counters if Spring Modulith recognizes them as domain events.

### 5.1. Choosing the Right Overload

`ModulithEventMetrics` provides two overloads:

| Overload | When to use |
| --- | --- |
| `customize(Class<T>, BiConsumer<T, Counter.Builder>)` | Keep the default builder and only add tags or a description. |
| `customize(Class<T>, Function<T, Counter.Builder>)` | Create your own `Counter.Builder`, e.g., changing the metric name or configuring the builder per event. |

When you just need to add tags, use `BiConsumer` to preserve the counter name and default tags created by Spring Modulith. Use `Function` only when you truly want to change how the builder is constructed; if building it yourself, check which default tags should be preserved so dashboards do not lose the ability to group by module.

### 5.2. The Customizer Must Be Component-Scanned

Place `EventMetricsConfiguration` inside the package tree scanned by `ShopApplication`, or import the configuration explicitly. If the class lies outside the scanned area, the application may still start, but custom tags will not appear in the registry.

Do not declare the customizer in test-only configuration if your goal is verifying production configuration. Tests should load the real configuration bean from `src/main`.

## 6. Writing an Integration Test with Spring Boot and MeterRegistry

The test needs to run an ApplicationContext with Modulith observability and MeterRegistry. With Spring Boot 4.2:

- `@SpringBootTest` loads the real application configuration.
- `@AutoConfigureMetrics(export = false)` enables metrics for tests without exporting data to external systems.
- `ApplicationEventPublisher` publishes events using Spring's mechanism.
- `MeterRegistry` lets you read counters and tags directly in memory.

~~~java
package com.example.shop;

import com.example.shop.order.OrderPlaced;
import com.example.shop.order.SalesChannel;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.micrometer.metrics.test.autoconfigure.AutoConfigureMetrics;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationEventPublisher;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@AutoConfigureMetrics(export = false)
class OrderEventMetricIntegrationTests {

    @Autowired
    ApplicationEventPublisher events;

    @Autowired
    MeterRegistry meterRegistry;

    @Test
    void addsSalesChannelTagToOrderPlacedCounter() {
        double before = countFor(SalesChannel.WEB);

        events.publishEvent(new OrderPlaced("order-1001", SalesChannel.WEB));

        Counter counter = counterFor(OrderPlaced.class, "order", SalesChannel.WEB);

        assertThat(counter).isNotNull();
        assertThat(counter.count()).isEqualTo(before + 1.0);
    }

    private Counter counterFor(
            Class<?> eventType, String moduleIdentifier, SalesChannel channel) {
        return meterRegistry.getMeters().stream()
                .filter(Counter.class::isInstance)
                .map(Counter.class::cast)
                .filter(counter -> counter.getId().getName()
                        .contains(eventType.getSimpleName()))
                .filter(counter -> moduleIdentifier.equals(
                        counter.getId().getTag("module.identifier")))
                .filter(counter -> channel.name().equals(
                        counter.getId().getTag("sales.channel")))
                .findFirst()
                .orElse(null);
    }

    private double countFor(SalesChannel channel) {
        Counter counter = counterFor(OrderPlaced.class, "order", channel);
        return counter == null ? 0.0 : counter.count();
    }
}
~~~

According to Spring Modulith documentation, the dedicated counter is named from the module identifier and simple event type name. The helper in the test finds the meter using the event type, `module.identifier` tag, and custom tag in `Meter.Id` to avoid rigid coupling to one specific version's naming convention. If the application module has a custom identifier, use the actual identifier.

### Why Read the Value Before Publishing?

Spring Test can reuse the ApplicationContext across test methods. Consequently, the registry may retain counters from a previous test. Reading `before`, publishing the event, and comparing `before + 1` keeps the test independent of whether the counter was previously created.

### Why Not Call Prometheus or OTLP?

This test verifies counter creation and tagging logic. `MeterRegistry` is the closest checkpoint to instrumentation. Exporters, networking, credentials, and backend ingestion belong to a different test layer; you do not need to spin them up to verify a customizer.

## 7. Verifying Multiple Tag Values Create Separate Series

A custom tag is useful when the same event type is grouped by bounded values. Add a test confirming that `WEB` and `MOBILE` create two separate series:

~~~java
@Test
void createsSeparateSeriesForSalesChannels() {
    double webBefore = countFor(SalesChannel.WEB);
    double mobileBefore = countFor(SalesChannel.MOBILE);

    events.publishEvent(new OrderPlaced("order-2001", SalesChannel.WEB));
    events.publishEvent(new OrderPlaced("order-2002", SalesChannel.MOBILE));

    assertThat(countFor(SalesChannel.WEB)).isEqualTo(webBefore + 1.0);
    assertThat(countFor(SalesChannel.MOBILE)).isEqualTo(mobileBefore + 1.0);
}
~~~

Expected results:

| Metric name | Tag `sales.channel` | Increment |
| --- | --- | ---: |
| `module.events.published.order.OrderPlaced` | `WEB` | +1 |
| `module.events.published.order.OrderPlaced` | `MOBILE` | +1 |

Counters with the same name can have multiple distinct series due to different tag sets. That is expected Micrometer behavior.

## 8. Verifying the Customizer Affects Only the Registered Event Type

`ModulithEventMetricsCustomizer` registers customization per class. If only `OrderPlaced.class` is registered, the `sales.channel` tag should not appear on counters for other event types.

Example adding another event:

~~~java
package com.example.shop.payment;

public record PaymentCaptured(String paymentMethod) {
}
~~~

You can verify that this event's default counter does not carry the `sales.channel` tag:

~~~java
import com.example.shop.payment.PaymentCaptured;

@Test
void doesNotAddOrderTagToOtherEventTypes() {
    events.publishEvent(new PaymentCaptured("CARD"));

    boolean hasSalesChannelTag = meterRegistry.getMeters().stream()
            .filter(Counter.class::isInstance)
            .map(Counter.class::cast)
            .filter(counter -> counter.getId().getName().contains("PaymentCaptured"))
            .filter(counter -> "payment".equals(
                    counter.getId().getTag("module.identifier")))
            .anyMatch(counter -> counter.getId().getTag("sales.channel") != null);

    assertThat(hasSalesChannelTag).isFalse();
}
~~~

The example assumes `PaymentCaptured` belongs to the `payment` module and no other customizer adds a `sales.channel` tag. In real projects, account for any other customizers registered for the same event type.

This test helps catch overly broad configuration, such as accidentally adding a tag to every counter or passing the wrong event class to `customize(...)`.

## 9. Checking Both Aggregate and Per-Event-Type Metrics

Spring Modulith creates the aggregate counter `module.events.published` alongside per-event counters. A per-event-type customizer adds tags to the dedicated counter; do not assume business tags also appear on the aggregate counter.

A test can verify both metric levels:

1. The aggregate counter increments when the event is published.
2. The dedicated per-event counter increments and carries the `sales.channel` tag.

For the aggregate counter, query by metric name and default tags:

~~~java
Counter allEvents = meterRegistry.find("module.events.published")
        .tag("module.identifier", "order")
        .tag("module.event.type", OrderPlaced.class.getName())
        .counter();
~~~

The name/value of `module.event.type` depends on conventions and versions; inspect the actual `Meter.Id` in tests before fixing assertions. Do not assume the label value is the simple class name without verifying.

## 10. Testing via the Actuator Metrics Endpoint

If you want to verify that the metric can be read through Actuator, expose `metrics` in the test profile:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics
~~~

With `@SpringBootTest(webEnvironment = RANDOM_PORT)` and `@AutoConfigureMetrics(export = false)`, you can call the metrics endpoint to inspect the meter name:

~~~java
import com.example.shop.order.OrderPlaced;
import com.example.shop.order.SalesChannel;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.micrometer.metrics.test.autoconfigure.AutoConfigureMetrics;
import org.springframework.boot.resttestclient.autoconfigure.AutoConfigureRestTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.test.web.servlet.client.RestTestClient;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureMetrics(export = false)
@AutoConfigureRestTestClient
class ActuatorEventMetricTests {

    @Autowired
    ApplicationEventPublisher events;

    @Autowired
    RestTestClient restTestClient;

    @Autowired
    MeterRegistry meterRegistry;

    @Test
    void exposesEventCounterThroughActuator() {
        events.publishEvent(new OrderPlaced("order-3001", SalesChannel.PARTNER));

        Counter counter = meterRegistry.getMeters().stream()
                .filter(Counter.class::isInstance)
                .map(Counter.class::cast)
                .filter(meter -> meter.getId().getName().contains("OrderPlaced"))
                .filter(meter -> "order".equals(
                        meter.getId().getTag("module.identifier")))
                .filter(meter -> "PARTNER".equals(
                        meter.getId().getTag("sales.channel")))
                .findFirst()
                .orElseThrow();

        restTestClient.get()
                .uri("/actuator/metrics/{name}", counter.getId().getName())
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.name")
                .isEqualTo(counter.getId().getName());
    }
}
~~~

This is an additional HTTP-layer test. If you only need to verify customizer logic, reading `MeterRegistry` directly is faster and less coupled to web configuration. If the project uses Spring Security, configure permissions for the metrics endpoint in tests or use an appropriate security test configuration.

## 11. Spring Boot 3.5 and Spring Boot 4.x

Test annotation names/packages differ across Spring Boot lines:

| Version | How to enable observability metrics in tests |
| --- | --- |
| Spring Boot 4.0–4.2 | `@AutoConfigureMetrics` from `org.springframework.boot.micrometer.metrics.test.autoconfigure`, dependency `spring-boot-micrometer-metrics-test`. |
| Spring Boot 3.5 | `@AutoConfigureObservability` from `org.springframework.boot.test.autoconfigure.actuate.observability`, corresponding Boot 3.x test auto-configuration dependency. |

Do not copy Boot 4.x's `@AutoConfigureMetrics` import into a Boot 3.5 project. Use the annotation belonging to your project's BOM/major version. The way you read `MeterRegistry`, publish events, and assert counters follows the same principles.

## 12. Dedicated Unit Test for Customization Logic

Integration tests verify the Spring context, event publication, and counters together. When you want a fast check on the logic converting an event attribute into a tag, you can write a unit test for a pure function:

~~~java
package com.example.shop.observability;

import com.example.shop.order.OrderPlaced;
import com.example.shop.order.SalesChannel;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class EventMetricsConfigurationTests {

    @Test
    void mapsSalesChannelToStableTagValue() {
        OrderPlaced event = new OrderPlaced("order-4001", SalesChannel.WEB);

        assertThat(EventMetricsConfiguration.salesChannelTag(event))
                .isEqualTo("WEB");
    }
}
~~~

This unit test only checks the mapping. It does **not** prove that `ModulithEventMetricsCustomizer` was loaded by Spring or that the counter incremented. Therefore, keep at least one integration test using `MeterRegistry` for each important custom metric.

## 13. When Event Listeners Are Asynchronous, What Should Be Tested Separately?

The event publication counter is incremented at publish time. If an event is handled by `@ApplicationModuleListener`, the listener may run asynchronously and finish later. Two checkpoints must be tested separately:

| Goal | How to test |
| --- | --- |
| Event published and metric incremented | Publish the event, then read `module.events.published...` from `MeterRegistry`. |
| Listener actually processed the event | Use `@ApplicationModuleTest` and `Scenario`, waiting for output state/events or inspecting persistence. |
| Publication completed or failed | Check the Event Publication Registry if the application has configured a registry/persistence. |

Spring Modulith's `Scenario` helps express stimuli, wait for outcomes, and verify results for asynchronous event flows. Do not use counter increments as proof that listeners succeeded.

## 14. Checking Cardinality and Sensitive Data

A metric tag creates a new time series for every tag combination. If a customizer puts `orderId`, `customerId`, email, or trace ID into a tag, series counts can grow rapidly, increasing RAM usage, storage cost, and query latency. That data can also be replicated across multiple metrics systems.

Use:

- Enums or small value sets like `sales.channel`.
- Bounded outcomes like `accepted`, `rejected`, `retryable`.
- Normalized module identifiers or event types.

Avoid using:

- `order.id`, `customer.id`, `payment.reference`.
- Email addresses, phone numbers, tokens, or personal data.
- `traceId`, `spanId`, request IDs, or exact timestamps.

A test can lock down the allowed set of values:

~~~java
@Test
void salesChannelHasOnlySupportedValues() {
    assertThat(SalesChannel.values())
            .containsExactly(
                    SalesChannel.WEB,
                    SalesChannel.MOBILE,
                    SalesChannel.PARTNER);
}
~~~

An enum test does not replace reviewing cardinality across all labels, but it prevents accidental changes from introducing unbounded values into a tag.

## 15. Common Errors When Testing Custom Event Metrics

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| Cannot find `ModulithEventMetricsCustomizer` | Missing `spring-modulith-observability-api` at compile scope. | Add the API artifact and align versions with the BOM. |
| Counter does not appear | Missing observability core/Insight starter or event type is outside detected modules. | Check runtime dependencies and package arrangement. |
| Counter exists but lacks custom tag | Customizer bean was not scanned or class in `customize(...)` does not match event type. | Check component scanning and exact event class. |
| Test cannot inject `MeterRegistry` | Test metrics auto-configuration not enabled or test dependency missing. | Use `@AutoConfigureMetrics` (Boot 4.x) or the equivalent annotation (Boot 3.5). |
| Counter increments more than expected | ApplicationContext is cached and counter retains values across tests; another test publishes the same event. | Compare deltas before/after publishing instead of always asserting 1. |
| Counter name does not match | Module identifier differs from expected package name or simple event name differs. | Inspect actual module identifier and meter names. |
| Prometheus does not show the same name as test | Prometheus registry normalizes dots to underscores and may add `_total` suffix. | Use Micrometer names in tests; inspect exposition format at the Prometheus endpoint. |
| Tag contains too many values | Using IDs or free-form data as labels. | Switch to enums/bounded categories; keep IDs in logs/traces. |
| Test passes only when run in isolation | Test uses global registry or shared static state. | Prefer injecting `MeterRegistry`; avoid relying on the global registry unnecessarily. |
| Event metric increments but listener has not finished | Testing publish counter instead of listener completion. | Test listener outcome/`Scenario` or Event Publication Registry separately. |
| Aggregate counter has tag but event-specific counter does not | Customizer applied to wrong metric or test queries wrong meter. | Read the dedicated counter matching module identifier and event type. |

## 16. Test Hygiene and CI

To keep tests stable in CI:

1. Use an in-memory registry; do not send metrics to real Prometheus/OTLP servers.
2. Inject `MeterRegistry` instead of accessing `Metrics.globalRegistry`.
3. Read the counter before publishing and assert the delta after publishing to avoid test-order dependency.
4. Use top-level event types and clear module packages so metric names are predictable.
5. Use bounded tag values; never put unique test data like order IDs into labels.
6. Keep customizers in production sources; tests only publish events and inspect results.
7. If testing asynchronous listeners, wait for outcomes using `Scenario`/Awaitility instead of fixed sleeps.
8. Run tests using the same dependency management/BOM as the application; avoid mixing different Spring Boot and Spring Modulith major lines.

You do not need to launch a monitoring backend to test a customizer. An integration test with an ApplicationContext and an in-memory `MeterRegistry` is usually enough to verify counter creation and tagging.

## 17. Testing Flow from Configuration to Metric

~~~mermaid
flowchart TD
    A["Load Spring Boot test context"] --> B["Register ModulithEventMetricsCustomizer"]
    B --> C["Publish OrderPlaced"]
    C --> D["Spring Modulith creates event counter"]
    D --> E["Customizer adds sales.channel tag"]
    E --> F["MeterRegistry stores counter"]
    F --> G["Assert counter delta and tag"]
    G --> H{"Expected series found?"}
    H -->|No| I["Inspect dependencies, module ID, event type, bean scan"]
    I --> A
    H -->|Yes| J["Run test in CI"]
~~~

Recommended check order when a test fails:

1. Did the ApplicationContext load `EventMetricsConfiguration`?
2. Is `spring-modulith-observability-core`/Insight present at runtime and `spring-modulith-observability-api` at compile time?
3. Is `OrderPlaced` located inside an application module detected by Spring Modulith?
4. Did the test publish the exact event class?
5. Did `MeterRegistry` receive the default counter?
6. Does the dedicated counter carry the `sales.channel` tag?
7. Did the counter value increase by exactly one compared to before publishing?

## 18. Completion Checklist

- [ ] Spring Modulith observability is enabled at runtime.
- [ ] `spring-modulith-observability-api` is added at compile scope.
- [ ] `ModulithEventMetricsCustomizer` is declared as a Spring bean.
- [ ] Customizer targets the exact event type and adds only required tags.
- [ ] Event type resides inside a detected application module.
- [ ] Tests use a real ApplicationContext and in-memory `MeterRegistry`.
- [ ] Tests verify that the counter appears and increments after publishing.
- [ ] Tests verify that the custom tag has the expected value.
- [ ] Tests do not assume counters start at 0.
- [ ] Tags use bounded values and contain no IDs or sensitive data.
- [ ] Tests distinguish publish counters from listener handling outcomes.
- [ ] CI runs tests without requiring an external monitoring backend.

## 19. Official References

- **Spring Modulith — Production-ready Features:** https://docs.spring.io/spring-modulith/reference/production-ready.html — observability starter, event publication counters, and `ModulithEventMetricsCustomizer` examples.
- **Spring Modulith — ModulithEventMetricsCustomizer API:** https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetricsCustomizer.html — callback to register customizations.
- **Spring Modulith — ModulithEventMetrics API:** https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetrics.html — `customize(Class, BiConsumer)` and `customize(Class, Function)` overloads.
- **Spring Boot 4.2 — Testing Spring Boot Applications:** https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html — `@AutoConfigureMetrics`, MeterRegistry in tests, and the global registry.
- **Spring Boot 4.2 — AutoConfigureMetrics API:** https://docs.spring.io/spring-boot/api/java/org/springframework/boot/micrometer/metrics/test/autoconfigure/AutoConfigureMetrics.html — configuring metrics for tests and disabling external export.
- **Spring Boot 3.5 — Testing Spring Boot Applications:** https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html — `@AutoConfigureObservability` for Boot 3.5 metrics tests.
- **Micrometer — Counters:** https://docs.micrometer.io/micrometer/reference/concepts/counters.html — counter semantics and reading measurements.
- **Spring Modulith — Integration Testing Application Modules:** https://docs.spring.io/spring-modulith/reference/testing.html — `@ApplicationModuleTest`, `Scenario`, and testing asynchronous events.

## 20. Summary

Testing custom event metrics requires verifying **the right event type, the right counter, the right tags, and the right increment**. Spring Modulith provides `module.events.published` and per-module/event-type dedicated counters; `ModulithEventMetricsCustomizer` adds tags to the dedicated counter's builder via `ModulithEventMetrics.customize(...)`.

An integration test with `@SpringBootTest`, metrics test auto-configuration, and an in-memory `MeterRegistry` can publish events and verify counter increments alongside the `sales.channel` tag without needing a monitoring backend. Check deltas instead of assuming a counter equals 1, use low-cardinality tags, and keep publication metric tests separate from listener completion tests. This ensures custom event metrics accurately reflect published events while remaining safe for operational dashboards.
