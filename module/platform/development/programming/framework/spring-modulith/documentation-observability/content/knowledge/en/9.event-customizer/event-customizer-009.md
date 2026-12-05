# Testing Metrics After Customization

## 1. Context and Learning Objectives

In a Spring Boot application organized into **application modules**, Spring Modulith can record how many times domain events are published. Teams often use `ModulithEventMetricsCustomizer` to add a business classification dimension—such as `sales.channel=web/mobile/pos`—to the individual counter for an `OrderPlaced` event.

Having a customizer compile cleanly does not prove the metric actually receives the expected tags. After startup, several issues can occur:

- The customizer bean was not registered by Spring.
- The event did not travel through a publication path instrumented by Spring Modulith.
- The tag was attached to the individual counter, yet the tester queried the aggregate counter.
- The metric name or tag value differed from expectations, so filter queries returned empty.
- The counter incremented multiple times due to duplicate publishing, retries, or duplicate measurements.
- A tag taken from a UUID, email, or free-form string caused cardinality to spike.
- A test created its own `SimpleMeterRegistry`, missing metrics actually recorded by the application context.
- Actuator did not expose `metrics`, or the Prometheus exporter changed naming conventions.

Therefore, to confirm a customizer works properly, you must verify **counter recording behavior, attached tags, and how metrics are exposed**.

The lesson **"Testing Metrics After Customization"** belongs to the **Event customizer** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. The scope of the module is using Spring Modulith to generate application module boundary documentation and read the module graph, Actuator, event metrics, traces, and context propagation to verify architecture while Spring Boot runs.

After this lesson, learners will be able to:

1. Distinguish the aggregate counter from the individual counter for each domain event type.
2. Define a **test contract** after applying `ModulithEventMetricsCustomizer`.
3. Write integration tests using Spring Boot's actual `MeterRegistry`, publishing real events and comparing **before/after values**.
4. Verify default tags, custom tags, cardinality limits, and forbidden data.
5. Re-verify results via `/actuator/metrics` and Prometheus when needed.
6. Distinguish bean-wiring bugs, event instrumentation gaps, counter registration issues, tag filtering mistakes, and exporter behavior.
7. Avoid treating an event publication counter as proof that listeners processed the event successfully.

> **Assumptions:** Examples use Spring Boot, Micrometer, JUnit 5, and a Spring Modulith version supporting the `ModulithEventMetricsCustomizer` API (modern Spring Modulith releases). Code is presented as a template to adapt into projects using compatible BOM/dependency versions. This lesson guides how to write and read tests; it does not assume these tests have already run against the learner's application.

## 2. Identifying Exactly What to Test

### 2.1. Spring Modulith Has Two Event Counter Families

Spring Modulith provides two metric forms for recorded domain events:

| Metric | Meaning | Default Low-Cardinality Tags |
| --- | --- | --- |
| `module.events.published` | Aggregate counter of event publications | `module.event.type`, `module.identifier`, `module.name` |
| `module.events.published.<moduleIdentifier>.<simpleEventTypeName>` | Individual counter for an event type in a module | `module.identifier`, `module.name` |

For instance, if the `orders` module publishes `OrderPlaced`, the individual counter name may be:

```text
module.events.published.orders.OrderPlaced
```

The `ModulithEventMetricsCustomizer` API lets you add tags from domain event data to the **individual counter**. A single publish may be reflected in both the aggregate counter and the individual counter; they are two views of **the same activity**, not two independent events.

`module.identifier` and `module.name` come from application module metadata. The `module.event.type` value on the aggregate counter should be read from the live metric when writing filters; never guess whether its format is a simple class name or a fully qualified class name.

### 2.2. "Customization Succeeded" Needs a Concrete Definition

Suppose we have the rule:

> Every published `OrderPlaced` increments the individual counter of the `orders` module exactly once, with a `sales.channel` tag derived from the enum `WEB`, `MOBILE`, or `POS` and normalized to lowercase.

The **test contract** should be broken down into clear criteria:

| Criterion | Question | Evidence |
| --- | --- | --- |
| Bean wiring | Is the customizer in the application context? | Context load and bean lookup |
| Event instrumentation | Does a real event create the metric? | Counter appears after publish |
| Metric name | Does it match the `OrderPlaced` individual counter family? | `MeterRegistry.find(name)` |
| Default tags | Is expected module metadata present? | `Counter.getId().getTag(...)` |
| Customized tag | Does `sales.channel` hold the right value? | Look up counter by name + tag |
| Count | How much does one publish increment? | **Delta** between before/after counts |
| Isolation | Does `web` also increment `pos`? | Compare two series by channel |
| Scope | Did the tag accidentally leak onto the aggregate counter? | Inspect `module.events.published` separately |
| Safety | Are `order.id` or user ID tags present? | Inspect all relevant `Meter.Id` tags |
| Export | Can management/backend endpoints read it? | Actuator and Prometheus smoke tests |

Do not assert only `counter != null`: a meter's existence proves neither that counts increment on publish nor that tags are right.

### 2.3. Measurement Flow Diagram

```mermaid
flowchart LR
    APP["orders: publish OrderPlaced"] --> PUB["ApplicationEventPublisher"]
    PUB --> INST["Spring Modulith event instrumentation"]
    INST --> A["Aggregate counter"]
    INST --> C["Individual counter for OrderPlaced"]
    CUSTOM["ModulithEventMetricsCustomizer"] -. "adds tag per event" .-> C
    A --> REG["Spring-managed MeterRegistry"]
    C --> REG
    REG --> TEST["JUnit: find, tags, count"]
    REG --> ACT["Actuator /metrics"]
    REG --> PROM["Prometheus exporter if configured"]
```

The key point of integration testing is observing **after an event is published inside the Spring application context**, through the exact registry instrumentation writes to. That differs from calling `Counter.builder(...)` manually in a unit test.

## 3. Creating an Example Domain Event and Customizer

### 3.1. Illustrative Module Structure

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── SalesChannel.java
│   ├── OrderPlaced.java
│   ├── OrderService.java
│   └── OrderMetricsConfiguration.java
└── payments
    └── OrderPaymentListener.java

src/test/java/com/example/shop
└── OrderEventMetricsIntegrationTests.java
```

In this layout, `orders` publishes `OrderPlaced` and `payments` listens to it. Placing the two business capabilities in separate modules lets learners observe structural boundaries alongside cross-module event behavior.

### 3.2. Dependencies

Example `build.gradle` (Gradle Groovy DSL):

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter'

    // API required when declaring a ModulithEventMetricsCustomizer bean.
    implementation 'org.springframework.modulith:spring-modulith-observability-api'

    // Enables Actuator and Spring Modulith instrumentation at runtime.
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

This example assumes the project configures `repositories` and compatible version management via the Spring Boot plugin/BOM and Spring Modulith BOM. Business classes and `MeterRegistry` must be on the test classpath. If testing live HTTP endpoints, the app also needs the web starter; the registry-level test below does not require starting an HTTP server.

### 3.3. Event Data with a Bounded Enum

```java
// com/example/shop/orders/SalesChannel.java
package com.example.shop.orders;

public enum SalesChannel {
    WEB, MOBILE, POS
}
```

```java
// com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId, SalesChannel channel) {
}
```

`orderId` is business data for order processing, yet **must not be attached as a metric tag**. `channel` comes from a three-value enum, making it suitable for counter grouping.

### 3.4. Service That Actually Publishes the Event

```java
// com/example/shop/orders/OrderService.java
package com.example.shop.orders;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ApplicationEventPublisher publisher;

    public OrderService(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    public void place(UUID orderId, SalesChannel channel) {
        // In a real app, persist the order and control transactions here.
        publisher.publishEvent(new OrderPlaced(orderId, channel));
    }
}
```

Because the test invokes `OrderService` as a Spring bean, the event is published through the real `ApplicationEventPublisher` inside the context rather than mocked by manually incrementing a counter.

A simple listener in the `payments` module:

```java
// com/example/shop/payments/OrderPaymentListener.java
package com.example.shop.payments;

import com.example.shop.orders.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class OrderPaymentListener {

    @EventListener
    public void on(OrderPlaced event) {
        // Minimal synchronous listener to establish a cross-module event scenario.
        // Do not call external APIs or depend on a database in this test.
    }
}
```

This listener exists to illustrate architecture and give the fixture interaction between two modules; the counter result is **instrumented publications**, not completed listener runs. In a count verification test, avoid adding `@Async` or transactional listeners if your goal is only synchronous count verification, as that introduces timing and context propagation variables.

### 3.5. Registering the Customizer as a Spring Bean

```java
// com/example/shop/orders/OrderMetricsConfiguration.java
package com.example.shop.orders;

import java.util.Locale;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;

@Configuration(proxyBeanMethods = false)
public class OrderMetricsConfiguration {

    @Bean
    ModulithEventMetricsCustomizer orderEventMetricsCustomizer() {
        return metrics -> {
            metrics.customize(OrderPlaced.class, (event, builder) -> {
                builder.tag(
                    "sales.channel",
                    event.channel().name().toLowerCase(Locale.ROOT)
                );
            });
        };
    }
}
```

Meaning:

- `metrics.customize(OrderPlaced.class, ...)` selects the individual counter for **this exact event type**.
- `builder` is the `Counter.Builder` prepared by Spring Modulith for that metric.
- `sales.channel` is the added key, accepting `web`, `mobile`, or `pos`.
- Using `Locale.ROOT` normalizes lowercase consistently under technical locale rules.
- The customizer **does not alter event content**, generate payments, or use `orderId` as a metric tag.
- Do not assume this customizer also modifies the aggregate `module.events.published` counter.

Per the Spring Modulith API, `ModulithEventMetricsCustomizer` accepts `ModulithEventMetrics`, which offers `customize(Class<T>, BiConsumer<T, Counter.Builder>)`. Receiving the **live event** in the callback lets you build tags from event fields, provided you control cardinality.

### 3.6. Defining Expected State

Before running tests, write down an expectation table:

| Published Event | Individual Counter | `sales.channel` Tag | Delta for That Series |
| --- | --- | --- | --- |
| `OrderPlaced(id1, WEB)` | `...orders.OrderPlaced` | `web` | +1 |
| `OrderPlaced(id2, POS)` | `...orders.OrderPlaced` | `pos` | +1 |
| `OrderPlaced(id3, WEB)` | `...orders.OrderPlaced` | `web` | +1 |
| No event published | No new increments | Unchanged | 0 |

Note: multiple `WEB` events of the same type increment **one `WEB` series**, rather than creating a new series per UUID.

## 4. Writing Integration Tests Against `MeterRegistry`

### 4.1. Why Use `@SpringBootTest`?

A unit test directly testing the logic that turns `SalesChannel.WEB` into `"web"` only proves **the string conversion rule**. It does not prove Spring created the customizer bean, intercepted the event, built the metric, or registered the meter.

An integration test must:

1. Boot a **real Spring application context** with `@SpringBootTest`.
2. Let Spring Boot / Spring Modulith auto-configuration register instrumentation.
3. Inject `OrderService` to publish real events.
4. Inject **the same `MeterRegistry`** used by the application.
5. Locate existing meters with `registry.find(...)`, then assert counts and tags.

Do not instantiate `new SimpleMeterRegistry()` separately in an integration test, because that detached registry will not receive measurements from production beans. `SimpleMeterRegistry` remains useful for unit-testing a `Counter.Builder` or isolated helper, which is a **different test scope**.

### 4.2. Testing Counts and Tags Using Deltas

```java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import com.example.shop.orders.OrderService;
import com.example.shop.orders.SalesChannel;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest(
    classes = ShopApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.NONE
)
class OrderEventMetricsIntegrationTests {

    private static final String EVENT_COUNTER =
        "module.events.published.orders.OrderPlaced";

    @Autowired
    OrderService orders;

    @Autowired
    MeterRegistry registry;

    private Counter findChannel(String channel) {
        // find(...) only searches existing meters; it does not create a new counter.
        return registry.find(EVENT_COUNTER)
            .tags("module.identifier", "orders",
                  "sales.channel", channel)
            .counter();
    }

    private double countChannel(String channel) {
        Counter counter = findChannel(channel);
        return counter == null ? 0.0 : counter.count();
    }

    @Test
    void customTagIsRegisteredAndCounterIncrements() {
        double before = countChannel("web");

        orders.place(UUID.randomUUID(), SalesChannel.WEB);

        Counter actual = findChannel("web");
        assertThat(actual).isNotNull();

        assertThat(actual.count()).isEqualTo(before + 1.0);

        assertThat(actual.getId().getTag("module.identifier"))
            .isEqualTo("orders");
        assertThat(actual.getId().getTag("module.name"))
            .isNotBlank();
        assertThat(actual.getId().getTag("sales.channel"))
            .isEqualTo("web");

        // Every OrderPlaced carries a UUID, yet UUIDs must not
        // become part of the meter identity.
        assertThat(actual.getId().getTag("order.id")).isNull();
        assertThat(actual.getId().getTag("customer.id")).isNull();
    }

    @Test
    void differentChannelsAreDifferentMeterSeries() {
        double webBefore = countChannel("web");
        double posBefore = countChannel("pos");

        orders.place(UUID.randomUUID(), SalesChannel.WEB);
        orders.place(UUID.randomUUID(), SalesChannel.POS);

        Counter web = findChannel("web");
        Counter pos = findChannel("pos");

        assertThat(web).isNotNull();
        assertThat(pos).isNotNull();
        assertThat(web.count()).isEqualTo(webBefore + 1.0);
        assertThat(pos.count()).isEqualTo(posBefore + 1.0);
        assertThat(web.getId()).isNotEqualTo(pos.getId());
    }
}
```

**Key points in this example:**

- Tests check **delta count**: `count_after − count_before`. `MeterRegistry` may be reused across tests or record startup activity; asserting count always equals `1` is brittle.
- `registry.find(name).tags(...).counter()` may return `null` if the meter does not exist yet. `null` before publishing maps to `0`; `null` after publishing causes the assertion to fail.
- `registry.find(...)` only **looks up** instrumented meters; never call `registry.counter(...)` in assertions, as that API can **create a new counter**, causing false positives.
- Comparing two channels shows that the customizer creates distinct **meter identities** based on low-cardinality tags.
- Asserting `module.name` is non-blank confirms module metadata without coupling tightly to display names that configuration might alter.
- Do not annotate this test with `@Transactional` unless you explicitly account for whether events publish before or after commit; in this simple fixture, publishing runs directly inside the service.

**Verification scope:** The test checks a counter in an application context assuming `orders` is the technical identifier. If a project customizes module identifiers or event names, adjust `EVENT_COUNTER` to match live Modulith data and document that change in the test contract.

### 4.3. Checking That the Aggregate Counter Does Not Receive Custom Tags

The customizer targets the **individual counter**. To verify the effect does not leak onto the aggregate counter:

```java
@Test
void customizedTagDoesNotLeakToAggregateCounter() {
    String aggregate = "module.events.published";

    double before = registry.find(aggregate)
        .tags("module.identifier", "orders")
        .counters()
        .stream()
        .mapToDouble(Counter::count)
        .sum();

    orders.place(UUID.randomUUID(), SalesChannel.MOBILE);

    var aggregateCounters = registry.find(aggregate)
        .tags("module.identifier", "orders")
        .counters();

    double after = aggregateCounters.stream()
        .mapToDouble(Counter::count)
        .sum();

    assertThat(after).isEqualTo(before + 1.0);
    assertThat(aggregateCounters).isNotEmpty();
    assertThat(aggregateCounters).allSatisfy(counter -> {
        assertThat(counter.getId().getTag("sales.channel")).isNull();
    });

    assertThat(findChannel("mobile")).isNotNull();
}
```

You can place this method inside `OrderEventMetricsIntegrationTests` above. The snippet assumes the fixture **does not register another customizer or `MeterFilter` intentionally adding `sales.channel` to the aggregate counter**.

Important observations:

- The aggregate counter can have **multiple series** by `module.event.type`, so we sum `count()` across counters matching `module.identifier=orders`.
- One `OrderPlaced` in this fixture is expected to increment the aggregate counter family by **one** in total.
- Never add the aggregate counter and individual counter together when computing total business events: the same event can be recorded in **both families**.
- If an event is retried or the publisher is invoked multiple times, counts reflect instrumented publications, not completed orders.

### 4.4. Checking Default Tags and Absence of Dangerous Tags

You can add a direct check on `Meter.Id` for the individual counter:

```java
@Test
void eventCounterKeepsOnlyBoundedBusinessTags() {
    orders.place(UUID.randomUUID(), SalesChannel.WEB);

    Counter counter = findChannel("web");
    assertThat(counter).isNotNull();

    var tagNames = counter.getId().getTags().stream()
        .map(tag -> tag.getKey())
        .toList();

    assertThat(tagNames)
        .contains("module.identifier", "module.name", "sales.channel")
        .doesNotContain("order.id", "customer.id", "trace.id", "email");
}
```

A real application may attach common tags such as `application`, `region`, or `instance`. Hence, using `contains(...)` for required tags and `doesNotContain(...)` for forbidden tags is more resilient than asserting the full tag set **matches an exact fixed list**.

### 4.5. Testing "No Event Means Unchanged Count"

If business logic avoids publishing an event when validation rejects an order, invoke a business method that returns or throws **before `publishEvent(...)`**, then assert the delta is 0.

Pseudocode focused on expectations:

```text
before = countChannel("web")
when: call OrderService with invalid input
then: no ApplicationEventPublisher.publishEvent(OrderPlaced) occurs
after = countChannel("web")
assert after == before
```

Do not write a test that merely calls `countChannel("web")` twice and asserts equality: that exercises nothing in the business branch under test. Supply real input, invoke the method, and verify **nothing was actually published**.

## 5. Fast, Narrowly Scoped Tests for Customizer Logic

### 5.1. Extracting Tag Normalization into a Pure Function

If you want to test mapping logic without booting Spring, extract a helper:

```java
package com.example.shop.orders;

import java.util.Locale;

public final class EventMetricTags {

    private EventMetricTags() {}

    public static String channel(SalesChannel value) {
        return value.name().toLowerCase(Locale.ROOT);
    }
}
```

Then the customizer uses:

```java
@Bean
ModulithEventMetricsCustomizer orderEventMetricsCustomizer() {
    return metrics -> metrics.customize(
        OrderPlaced.class,
        (event, builder) ->
            builder.tag("sales.channel", EventMetricTags.channel(event.channel()))
    );
}
```

And a small unit test:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class EventMetricTagsTests {

    @Test
    void mapsAllChannelsToStableLabels() {
        assertThat(EventMetricTags.channel(SalesChannel.WEB))
            .isEqualTo("web");
        assertThat(EventMetricTags.channel(SalesChannel.MOBILE))
            .isEqualTo("mobile");
        assertThat(EventMetricTags.channel(SalesChannel.POS))
            .isEqualTo("pos");
    }
}
```

This test is valuable when you have many mapping/normalization rules. However, **PASS only proves the mapping function**; it does not prove the `ModulithEventMetricsCustomizer` bean is invoked, the counter carries the tag, or Actuator exposes the numbers. Thus, **integration tests** remain essential.

### 5.2. Avoid Mocking Away the Mechanism Under Test

Tests like the following can pass even when integration is completely broken:

```java
// This is NOT proof that Spring Modulith's customizer works.
Counter counter = Counter.builder(
    "module.events.published.orders.OrderPlaced")
    .tag("sales.channel", "web")
    .register(new SimpleMeterRegistry());

counter.increment();
assertThat(counter.count()).isEqualTo(1.0);
```

You **created and incremented the counter yourself**, completely bypassing:

- `ApplicationEventPublisher`;
- Spring Modulith's instrumentation;
- the `ModulithEventMetricsCustomizer` bean;
- the Spring-managed `MeterRegistry`.

A unit test like that only checks Micrometer syntax or an internal helper; it is insufficient to conclude that customized metrics work.

## 6. Smoke Testing via Spring Boot Actuator

### 6.1. Enabling Required Endpoints

For HTTP inspection, run a web application with `spring-boot-starter-actuator` or the Insight starter and expose endpoints:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,modulith"
```

If Spring Security or a custom management port/base-path is configured, use the proper credentials and URL. Exposure configuration **does not replace** authentication/authorization. In production, allow access to management endpoints only over protected networks.

### 6.2. Manual Verification Workflow

After starting the application, confirm endpoints:

```bash
curl -i http://localhost:8080/actuator/health
curl -i http://localhost:8080/actuator/metrics
```

Record the value **before publishing an event**:

```bash
curl -s "http://localhost:8080/actuator/metrics/module.events.published.orders.OrderPlaced?tag=sales.channel:web"
```

Trigger a business action that **actually invokes `OrderService.place(..., WEB)`**. Spring Modulith does not create a `POST /orders` URL by default; if the project has no HTTP controller yet, invoke the service via an appropriate test or integration runner.

Then query again:

```bash
curl -s "http://localhost:8080/actuator/metrics/module.events.published.orders.OrderPlaced?tag=sales.channel:web"
```

If the counter exists, Actuator returns a structure similar to:

```json
{
  "name": "module.events.published.orders.OrderPlaced",
  "measurements": [
    { "statistic": "COUNT", "value": 3.0 }
  ],
  "availableTags": [
    { "tag": "module.identifier", "values": ["orders"] },
    { "tag": "module.name", "values": ["Orders"] }
  ]
}
```

This is an **illustrative response after filtering by `sales.channel:web`**. On an unfiltered query, `availableTags` can display `sales.channel` with values `web`, `mobile`, `pos`. Actual values, display names, and counts must be taken from the live runtime.

### 6.3. What Parts of the JSON Should You Read?

| Field | Verification Meaning |
| --- | --- |
| `name` | Is this the customized individual counter? |
| `measurements[?statistic=COUNT].value` | Did the count increase by the expected delta? |
| `availableTags[].tag` | Which grouping dimensions exist on matching meters |
| `availableTags[].values` | Actual tag values usable in queries |
| HTTP status | Is the endpoint registered, exposed, and authorized? |

**Common trap:** Once you send `tag=sales.channel:web`, `availableTags` may **no longer list the tag used as a filter condition**, because Actuator presents the remaining dimensions of the selected meter subset. Do not treat a tag's absence in a filtered response as proof the tag was not attached.

To list all `sales.channel` values, query the metric name **without a tag filter** and inspect `availableTags`.

### 6.4. Filtering by Multiple Tags to Target the Exact Series

```bash
curl -s "http://localhost:8080/actuator/metrics/module.events.published.orders.OrderPlaced?tag=module.identifier:orders&tag=sales.channel:web"
```

`tag=KEY:VALUE` parameters can be repeated to filter simultaneously. To inspect `POS` separately, replace `web` with `pos` and confirm the count does not change when only `WEB` events are published.

Actuator queries use **Micrometer meter names**, not Prometheus names where dots are replaced with underscores.

### 6.5. Why Might the Endpoint Return 404 on the First Try?

Common causes:

- The metric has not been registered yet because no matching event has been published.
- The customizer bean is not in context, or an observability dependency is missing.
- The actual module identifier or simple event type name differs from your guess.
- `/actuator/metrics` is not exposed, the endpoint is disabled, or port/base path is wrong.
- Access was denied by Spring Security or a proxy, and the client tool hid error details.
- A `MeterFilter` denied the meter, or the registry is not the one used by the application.

Check **`GET /actuator/metrics`** first to read actual meter names before querying a specific name. If the individual endpoint exists without your expected tag, inspect `availableTags` and `Meter.Id` in an integration test.

## 7. Prometheus Smoke Test After Customization

### 7.1. Registry and Endpoint Must Be Enabled Separately

To test the exporter, add the registry:

```groovy
dependencies {
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

Expose the endpoint:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus"
```

After publishing sample events:

```bash
curl -s http://localhost:8080/actuator/prometheus
```

In actual output, locate the metric originating from `module.events.published.orders.OrderPlaced`. Prometheus follows normalization rules for metric names, counter suffixes, and label keys—for instance, dots may become underscores. Never assume the output matches the name shown in `/actuator/metrics`.

### 7.2. Discover Exported Metric Names Instead of Guessing

An **illustrative** line might look like:

```text
module_events_published_orders_OrderPlaced_total{
  module_identifier="orders",
  module_name="Orders",
  sales_channel="web"
} 3
```

This is only a conditional example. Letter casing, name normalization, and final suffixes can differ; always inspect the exact exporter response of your running system.

Once the real name is known, use PromQL to compare event rates by channel:

```promql
sum by (sales_channel) (
  rate(module_events_published_orders_OrderPlaced_total[5m])
)
```

This PromQL sample assumes the exporter emitted the exact name and labels from the previous example. If they differ, substitute the names exposed by `/actuator/prometheus`.

**Do not run PromQL over a window too short to contain enough samples and conclude the metric isn't incrementing.** For an immediate single-event smoke test, checking `MeterRegistry` or Actuator count deltas is much easier to verify.

### 7.3. Multiple Instances and Counter Resets

Counters accumulate while a registry runs and can reset when an application restarts. When comparing before/after:

1. Test against a single stable instance or filter by instance.
2. Record the baseline immediately before publishing.
3. Do not restart the application between the two measurements.
4. Use time-windowed increment functions (`rate` or `increase`) when analyzing in Prometheus.
5. Never sum the two counter families representing the same event.
6. Check which instances a dashboard aggregates.

This is why integration tests against `MeterRegistry` serve as the primary verification layer, while Prometheus smoke tests verify the **export path**.

## 8. Testing Cardinality of Customized Tags

### 8.1. Questions to Verify

After adding `sales.channel`, the series count for `OrderPlaced` must remain bounded by its valid value set. With three channels (`web`, `mobile`, `pos`) and one source module, each series corresponds to a bounded tag combination.

Verify:

- No UUIDs or IDs from the event payload are used as tags.
- No unexpected values outside the enum appear.
- No empty strings, `null`, locale-dependent values, or free-form text appear.
- No dynamic metric names per order are created accidentally.
- Metrics can be aggregated by module, channel, and instance without series explosion.

**Cardinality of a key** is its number of distinct values; **series count** is the number of distinct combinations of tag values, metric name, and other labels. The cardinality product is an upper bound, not necessarily the exact series count observed.

### 8.2. Example Test Checking Actual Channel Values

In `OrderEventMetricsIntegrationTests`, you can add:

```java
@Test
void channelTagValuesStayWithinApprovedSet() {
    orders.place(UUID.randomUUID(), SalesChannel.WEB);
    orders.place(UUID.randomUUID(), SalesChannel.POS);

    var channels = registry.find(EVENT_COUNTER)
        .counters()
        .stream()
        .map(counter -> counter.getId().getTag("sales.channel"))
        .filter(java.util.Objects::nonNull)
        .collect(java.util.stream.Collectors.toSet());

    assertThat(channels).contains("web", "pos");
    assertThat(channels).isSubsetOf("web", "mobile", "pos");
}
```

This test confirms that series recorded after running the fixture only use approved tag values. Even if the application has additional common tags, the test stays focused on `sales.channel`.

For free-form user input, **normalize into an enum or allowlisted value set** in business logic/the customizer before creating the meter, rather than relying solely on a `MeterFilter` to drop meters after an explosion.

### 8.3. Adding a Limit as a Secondary Guardrail

Micrometer provides `MeterFilter.maximumAllowableTags(...)` to reject new meters when a tag's distinct value count exceeds a limit:

```java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class CardinalityLimits {

    @Bean
    MeterFilter limitChannels() {
        return MeterFilter.maximumAllowableTags(
            "module.events.published.orders.OrderPlaced",
            "sales.channel",
            3,
            MeterFilter.deny()
        );
    }
}
```

This cap can **drop new series** once values exceed the threshold; it is a safety net, not a fix for broken mapping logic. If used in production, monitor denied meters and assess dashboard impact. Business logic tests should still assert every emitted tag value is valid.

### 8.4. Avoid Equating a Unit Test with Production Cardinality

A test with three events creates at most three series in one JVM, yet **does not prove** production will only have three series:

- Instances carry their own labels.
- Common tags like `region` and `environment` multiply combinations.
- Multiple distinct metric names still produce separate series.
- New builds may add channels or rename modules.
- Backends also see series churn across deployments.

Application testing should be paired with monitoring active series or unique label sets in the backend in staging after modifying a customizer.

## 9. Negative Testing and Edge Cases

### 9.1. Other Events Do Not Receive the Wrong Tag

Suppose the application also has `OrderCancelled`, while the customizer is registered only for `OrderPlaced`. Expectations:

- `OrderPlaced` carries `sales.channel`.
- The individual counter for `OrderCancelled` **does not automatically inherit** `sales.channel` from `OrderPlaced`'s customizer.
- The aggregate counter keeps its default tags.

The test must publish a real `OrderCancelled`, locate its matching individual counter, and inspect `Meter.Id`—never construct a dummy counter and assert empty tags.

### 9.2. Inputs Outside the Fixture's Assumptions

Test missing `channel` values according to business policy:

| Scenario | Clear Resolution |
| --- | --- |
| `channel == null` | Reject the event before publishing or map to a bounded value `unknown` |
| Invalid channel from request parsing | Return a validation error; do not publish `OrderPlaced` |
| Adding a new channel enum value | Update allowlists, dashboards, and cardinality tests |
| Channel arrives inside a free-form string | Convert to an enum before recording metrics |
| Same event is retried/republished | Clarify whether you are measuring **publications** or **unique business events** |

Do not assume an exception thrown inside a customizer "will just make event recording skip the tag": depending on wiring, an exception can disrupt the publication flow itself. Decide and test invalid-data policy right at the entry boundary.

### 9.3. Checking Against Double Counting

A single request can publish multiple domain events, invoke `publishEvent` multiple times, or perform retries. If business logic expects a single publish yet the metric increments by two, check:

1. Was the publisher actually called twice?
2. Did a listener or another component republish an event of the same type?
3. Did parallel tests run with the same tag values?
4. Is custom instrumentation also incrementing a counter with the same name?
5. Is the query summing **both counter families** or multiple instances?
6. Does the meter have different common tags causing a broader query aggregation than expected?

A counter equal to `2` does not automatically prove the customizer was invoked twice. **Customizers primarily shape how counters are built**; investigate the event path and counting logic before blaming the customizer.

### 9.4. Keeping Tests Isolated from External Systems

To keep event metric tests deterministic:

- Use a small Spring Boot fixture with synchronous listeners.
- Avoid calling payment gateways, Kafka, queues, or real databases.
- Avoid long sleeps or polling to wait for counters when publication instrumentation is synchronous.
- Avoid configuring tracing/sampling when testing only event counters.
- Use the actual `MeterRegistry` bean from the context.
- If parallel test execution is enabled, isolate contexts or design test data/tags so concurrent tests do not increment the same series.
- Do not delete meters from a shared registry after each test if doing so interferes with auto-configuration.

If a measurement depends on async listeners or post-commit transaction state, that is a **separate test** requiring synchronization on business completion—never embed fixed sleep assumptions into event publication tests.

## 10. When to Add Bean-Wiring Checks

### 10.1. Bean Existence Alone Is Insufficient, Yet Useful for Diagnostics

If the individual counter lacks `sales.channel`, first verify the customizer bean was created:

```java
@Autowired
org.springframework.context.ApplicationContext context;

@Test
void customizerBeanIsRegistered() {
    var customizers = context.getBeansOfType(
        org.springframework.modulith.observability.ModulithEventMetricsCustomizer.class
    );

    assertThat(customizers).containsKey("orderEventMetricsCustomizer");
}
```

This test confirms configuration component scanning/importing worked. However, it **does not prove** Modulith auto-configuration consumed the bean; decisive proof remains **the counter after publication having the right tag and incremented count**.

### 10.2. When Multiple Customizers Exist

An application may register multiple `ModulithEventMetricsCustomizer` beans. Check:

- Which event types each bean handles.
- Whether multiple customizers mutate the same tag key.
- Whether customizer ordering affects the final value.
- Whether any customizer replaces `Counter.Builder` creation instead of only adding tags.
- Whether any `MeterFilter` or common tags alter the meter after customization.

If multiple beans conflict, define **explicit precedence rules** and verify the final outcome via `Meter.Id`. Never rely on "whichever bean loads first wins" without an explicit ordering contract.

### 10.3. Advanced Customization APIs

`ModulithEventMetrics` supports two key overloads:

```java
customize(Class<T> eventType, BiConsumer<T, Counter.Builder> consumer)
customize(Class<T> eventType, Function<T, Counter.Builder> factory)
```

- `BiConsumer` modifies the prepared `Counter.Builder`, typically ideal when simply adding tags.
- `Function` customizes how `Counter.Builder` is **created** when needed; changes can affect meter names and metadata.
- `BiConsumer` customizations still apply per the API contract when combined with a factory.

If using the `Function` overload, expand tests to verify **metric name**, meter type, whether default tags remain or were replaced, and registry registration. For adding a simple enum tag, `BiConsumer` keeps the scope of change minimal.

## 11. Symptom-Based Troubleshooting Workflow

| Symptom | First Hypothesis | How to Isolate |
| --- | --- | --- |
| Missing `module.events.published` | Nothing published or observability inactive | Verify publisher ran, dependencies, registry, and auto-config |
| Aggregate counter exists, individual counter missing | Event-specific counter not registered or name differs from expectation | List all meters in registry/Actuator |
| Individual counter exists, `sales.channel` missing | Customizer bean not loaded, wrong event type registered, or tag filtered | Find bean, check `OrderPlaced.class`, inspect `Meter.Id` |
| `sales.channel` present with count = 0 | Meter registered without recorded publications | Compare counts before/after a real event |
| Count increments by 2 on one request | Duplicate publish, retry, or duplicate instrumentation/query | Count publisher calls; trace event path and series |
| `web` increments when publishing `POS` | Mapping bug or query forgot tag filter | Check event payload, tag mapping, and `find(...).tags(...)` |
| Unit tests PASS, integration tests FAIL | Mapping logic works, wiring/instrumentation broken | Run `@SpringBootTest` against the real registry |
| Actuator returns 404 while registry has meter | Endpoint not exposed, unauthorized, or wrong URL | Check exposure, security, port/base path |
| Actuator shows metric, Prometheus lacks it | Registry/exporter/scrape/naming mismatch | Read `/actuator/prometheus`, inspect scrape targets |
| `order.id` appears on counter | High-cardinality tag attached directly | Remove ID from builder; audit customizer/`MeterFilter` |
| Metrics disappear after adding tag cap | `MeterFilter` denied new series | Inspect actual tag values and configured limit |
| Event count rises while payments stay incomplete | Counter tracks publish, not listener outcome | Check listener logs, publication state, business state |

For fast diagnosis, follow the **data pipeline order**:

```mermaid
flowchart TD
    A["Publish real event from Spring bean"] --> B{"Does counter appear?"}
    B -->|"No"| C["Check event path, dependencies, Modulith auto-config"]
    B -->|"Yes"| D{"Does individual counter have custom tag?"}
    D -->|"No"| E["Check customizer bean, event type, MeterFilter"]
    D -->|"Yes"| F{"Is delta count right?"}
    F -->|"No"| G["Check duplicate publishes, retries, measurement scope, parallel tests"]
    F -->|"Yes"| H{"Does Actuator show the metric?"}
    H -->|"No"| I["Check exposure, access, port, base path"]
    H -->|"Yes"| J["Check backend/exporter if needed"]
```

Never start by tweaking Prometheus queries when **`MeterRegistry` does not even have the counter yet**. Likewise, if the registry has the right counter while the HTTP endpoint returns `403`, the issue is almost certainly access control, not tag mapping.

## 12. Hands-On Evaluation Exercise

### 12.1. Problem Statement

The system has three modules: `orders`, `payments`, and `inventory`. `orders` publishes `OrderPlaced` with `channel` in `{WEB, MOBILE, POS}`. A customizer adds `sales.channel` to the **individual counter** for `OrderPlaced`.

Run the following test cases in a stable Spring Boot test environment:

| Test ID | Action | Expected Result |
| --- | --- | --- |
| T1 | Publish one `WEB` | Individual counter has tag `web`, delta +1 |
| T2 | Publish one `POS` | `pos` series increments; `web` does not increment from the POS event |
| T3 | Publish another `WEB` with a different UUID | `web` series increments again; no UUID tag is created |
| T4 | Read aggregate `module.events.published` | Delta reflects publish; lacks `sales.channel` from individual customizer |
| T5 | Inspect `Meter.Id` | Contains `module.identifier`, `module.name`; lacks `order.id` |
| T6 | Query tag values after publications | Strictly within `{web, mobile, pos}` |
| T7 | Call Actuator unfiltered | Metric appears in `/actuator/metrics` with registered tag values |
| T8 | Call Actuator filtered by `sales.channel:web` | Count matches the `WEB` series |
| T9 | Call Prometheus exporter if enabled | Normalized metric/labels appear |
| T10 | Test a new enum or invalid input in a sandbox | Validation/cardinality rules are verified |

### 12.2. How to Record Results

For each test case, record:

- **Initial state:** running service, code version, meter name, and baseline count.
- **Action:** which event was published, with which channel, and whether listeners are sync/async.
- **Evidence:** `MeterRegistry`, Actuator response, exporter output, or required traces/logs.
- **Comparison:** delta count, tag key–value pairs, unique series count.
- **Conclusion:** PASS/FAIL and observed root cause without guessing.

Example table:

| Test | Before | After | Delta | Tag | Result |
| --- | ---: | ---: | ---: | --- | --- |
| Publish WEB #1 | 0 | 1 | +1 | `sales.channel=web` | PASS |
| Publish POS | 0 | 1 | +1 | `sales.channel=pos` | PASS |
| Publish WEB #2 | 1 | 2 | +1 | `sales.channel=web` | PASS |
| Check UUID tag | — | — | — | No `order.id` | PASS |

These are **hypothetical expected figures**, not actual executed test results. In a context with prior activity, `Before` may be nonzero; what matters is asserting the **delta** and tag contents.

### 12.3. Connecting to the Module Graph and Observability

When the counter carries `module.identifier=orders`, cross-check that metadata with `/actuator/modulith`. If `payments` listens to `OrderPlaced` published by `orders`, the module graph may show dependency **`payments → orders`** because the listener references an event type from `orders`. That is the **source-code dependency direction**; at runtime, the event flows from `orders` to `payments`.

Combine all three signals:

- **Module graph/Actuator:** which modules exist, boundaries, and dependencies.
- **Event metrics:** publication counts by module/event type/channel.
- **Tracing and context propagation:** where an instrumented execution went, how long it took, and whether context continued when listeners ran async.

These three signals answer different questions. Event counters **do not prove** listeners finished or transactions committed. To confirm outcomes, check business state, logs, and event publication tracking mechanisms.

## 13. Common Mistakes When Writing Tests

1. **Testing only enum-to-lowercase conversion.** That fails to test the customizer bean, event instrumentation, and meter registration.
2. **Calling `registry.counter(...)` in assertions.** That can accidentally register a missing meter and produce a false positive; use `find(...)`.
3. **Asserting absolute count equals 1 everywhere.** The registry may retain data from earlier tests; compare before/after instead.
4. **Reading the aggregate counter while expecting custom tags.** `ModulithEventMetricsCustomizer` primarily customizes individual per-event-type counters.
5. **Using `@Transactional` without distinguishing publish vs. commit.** Event/transactional listener timing can invalidate expectations.
6. **Equating publish count with completed listener count.** An event may not yet be processed, may be retrying, or may have failed.
7. **Attaching UUIDs to look up individual events in metrics.** That creates high cardinality, growing series on every request.
8. **Passing Prometheus names to `/actuator/metrics`.** Actuator expects Micrometer meter names; exporters apply their own naming conventions.
9. **Using a manually created registry outside Spring management.** The test cannot see data Spring Modulith actually records.
10. **Ignoring default tags.** Customizers should preserve module metadata needed for dashboards and architecture verification.
11. **Failing to isolate parallel tests.** Concurrent tests can increment the same series, skewing delta checks.
12. **Setting tag caps too tightly without monitoring denied meters.** Dropped data can make dashboards look as if events stopped publishing.
13. **Assuming all event publications are measured identically across versions.** Verify event types, instrumentation config, and your active Spring Modulith BOM.

## 14. Self-Check Questions

1. Why must `ModulithEventMetricsCustomizer` be tested with real event publication and the application context's `MeterRegistry`?
2. How do `module.events.published` and `module.events.published.<module>.<event>` differ in purpose and default tags?
3. Why should tests compare `count_after − count_before` rather than asserting `count_after == 1`?
4. What technical reason makes `registry.find(...)` better than `registry.counter(...)` in assertions?
5. What assertion confirms the customizer attached `sales.channel` only to the individual `OrderPlaced` counter?
6. When both `sales.channel=web` and `sales.channel=pos` exist, how does `MeterRegistry` distinguish them?
7. Why can a single publish appear in both counter families yet never be summed across both counts?
8. If Actuator returns `404` for a metric name after publishing, which layers of causes must be checked?
9. Why might `availableTags` in a filtered Actuator response omit the tag you just filtered on?
10. When reading `/actuator/prometheus`, what can change in metric names and label keys?
11. What is the limitation of a unit test that only tests `EventMetricTags.channel(...)`?
12. Why is `MeterFilter.maximumAllowableTags(...)` a guardrail rather than a root fix for a high-cardinality tag?
13. When a payment listener runs asynchronously, what can an incrementing publication metric prove and what can it not prove?
14. In what order should you coordinate registry tests, Actuator checks, and observability backend checks to verify customization after deployment?

## 15. Official References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): the two event metric families, default tags, and `ModulithEventMetricsCustomizer` examples.
- [Spring Modulith — ModulithEventMetricsCustomizer API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetricsCustomizer.html): bean SPI for customizing metrics.
- [Spring Modulith — ModulithEventMetrics API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetrics.html): the two `customize(Class<T>, ...)` overloads.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): publication, listeners, and event publication states.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Spring-managed `MeterRegistry`, `MeterFilter`, Actuator Metrics endpoint, common tags.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): exposure, access, security, and management base path.
- [Micrometer — Registry](https://docs.micrometer.io/micrometer/reference/concepts/registry.html): `SimpleMeterRegistry` and registry lifecycle.
- [Micrometer — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): `Counter`, `Counter.Builder`, and counting semantics.
- [Micrometer — Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html): configuring meter denial and tag cardinality caps.
- [Spring Boot — Actuator Metrics REST API](https://docs.spring.io/spring-boot/api/rest/actuator/metrics.html): `measurements`, `availableTags`, and `tag=KEY:VALUE` filtering.

> **Takeaway:** A customizer is verified when a **real event** passes through Spring Modulith, the **expected counter name** appears in the **Spring-managed `MeterRegistry`**, **new tags stay within approved values**, **counts increase by expected deltas**, and **no high-cardinality tags are emitted**. Then confirm the exposure path via Actuator/Prometheus. Always separate measuring **event publication** from **listener processing outcomes**, and cross-check module metadata against the module graph when validating boundaries.
