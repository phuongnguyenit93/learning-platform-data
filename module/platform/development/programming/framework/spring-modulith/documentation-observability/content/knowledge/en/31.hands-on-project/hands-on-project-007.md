# Customizing Tags with `ModulithEventMetricsCustomizer`

## 1. Problem Statement and Expected Outcomes

This is a **Hands-on Project** lesson in the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. The broader goal of the module is using Spring Modulith to document *application module* boundaries and verify interactions across parts of a Spring Boot application at runtime: from the **module graph** and **Actuator** to **event metrics**, **tracing**, and **context propagation**.

Suppose a retail application has two modules:

- `orders` receives order requests and publishes an `OrderSubmitted` event.
- `notifications` listens for the event to record order notifications.

The operations team already sees the `module.events.published` counter, yet wants to answer more specific questions: *How many order submission events came from the WEB channel versus MOBILE? How are events distributed across the VN and TH markets?* We will use **`ModulithEventMetricsCustomizer`** to add two tags, `sales.channel` and `sales.market`, to the dedicated counter for `OrderSubmitted`.

After this lesson, you will be able to:

1. Understand the two event publication counter groups provided by Spring Modulith and their customization scope.
2. Declare a proper `ModulithEventMetricsCustomizer` bean and use `ModulithEventMetrics.customize(Class<T>, BiConsumer<T, Counter.Builder>)`.
3. Choose bounded (*low cardinality*) tag values so you do not explode time-series counts in your metrics system.
4. Create one application module that publishes events and one that listens, then observe tags via Actuator/Micrometer.
5. Verify results using scenarios with multiple tag combinations and explain why publish metrics do not prove a consumer processed an event successfully.
6. Distinguish adding tags to a **counter** from customizing **tracing/Observation**.

**Completed deliverables:** a Spring Boot demo with an event crossing module boundaries, a customizer bean following the Spring Modulith API, metrics split along two business dimensions, verification results, and a list of production rollout limitations.

## 2. Understanding Default Counters Before Customizing

Since Spring Modulith **1.4**, observability supports counters for published domain events. The documentation describes two main groups:

| Metric | Meaning | Built-in tags |
| --- | --- | --- |
| `module.events.published` | Aggregate counter of event publications | `module.event.type`, `module.identifier`, `module.name` |
| `module.events.published.<moduleIdentifier>.<simpleEventTypeName>` | Dedicated counter per event type, e.g., `module.events.published.orders.OrderSubmitted` | `module.identifier`, `module.name`; additional tags can be added from event contents |

The dedicated counter is the target that `ModulithEventMetricsCustomizer` is designed to extend. For example, once configured, metric samples can be distinguished by tags:

~~~text
metric: module.events.published.orders.OrderSubmitted
tags: module.identifier=orders, sales.channel=WEB,    sales.market=VN

metric: module.events.published.orders.OrderSubmitted
tags: module.identifier=orders, sales.channel=MOBILE, sales.market=TH
~~~

This is an illustrative representation of **names and tags**. In Micrometer, two different tag sets form two distinct *meter series*, even when the metric name is the same. Metric names exported to Prometheus are usually normalized by the exporter's naming convention; inspect real output rather than guessing how dots, casing, or counter suffixes are transformed.

**Three key facts to keep clear:**

- **Event published** is the moment the application publishes the event via Spring's event mechanism. This count does not confirm the source transaction committed in every scenario.
- **Event handled by listener** is a separate milestone. A listener may run asynchronously, fail, or retry. The Publication Registry and business outcomes must be tracked separately.
- **Tags on a dedicated event counter** are not automatically added to the aggregate `module.events.published` counter or to every trace span. Tracing has its own `ModulithObservationConvention` mechanism.

Official API references: [ModulithEventMetricsCustomizer](https://docs.spring.io/spring-modulith/docs/2.2.0/api/org/springframework/modulith/observability/ModulithEventMetricsCustomizer.html), [ModulithEventMetrics](https://docs.spring.io/spring-modulith/docs/2.2.0/api/org/springframework/modulith/observability/ModulithEventMetrics.html).

## 3. Designing Tags: Bounded, Stable, and Purposeful

In this lab, the event carries business values:

~~~text
OrderSubmitted(
  eventId,
  orderId,
  channel = WEB | MOBILE | PARTNER,
  market  = VN | TH | OTHER
)
~~~

We want two tags:

| Tag | Allowed value set | Purpose |
| --- | --- | --- |
| `sales.channel` | `WEB`, `MOBILE`, `PARTNER` | Compare order submission sources |
| `sales.market` | `VN`, `TH`, `OTHER` | Compare markets across defined groups |

With three channels and three markets, the maximum number of business tag combinations for one event type is:

\[
3 \times 3 = 9
\]

With two application instances, up to 18 distinct series per instance label can be observed for that metric (excluding other system labels). As you add more modules, event types, and infrastructure labels, total series grow multiplicatively.

**Never use the following fields as Micrometer tags:** `orderId`, `eventId`, email, phone number, user ID, arbitrary IP, raw URLs with query parameters, or exception messages. Such values have high cardinality, causing the metrics system to consume excessive memory, scrape time, and storage cost. They can also leak sensitive data.

A solid choice is using an **enum** or mapping table to bucket values into a bounded set. If accepting external strings from an API, normalize/whitelist them before building tags; any unknown value should map to `OTHER` or `UNKNOWN` under your monitoring contract. Keep **tag names** fixed; only vary **values** within the allowed set.

## 4. Preparing the Spring Boot + Spring Modulith Project

### 4.1. Choosing Compatible Versions

The examples target **Spring Boot 4.2 + Spring Modulith 2.2.0**, using Java 21 and Gradle. For other versions, check the [Spring Modulith compatibility matrix](https://docs.spring.io/spring-modulith/reference/appendix.html).

Declare dependencies by role:

~~~groovy
// build.gradle - relevant portion of the Gradle project
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webmvc'
    implementation 'org.springframework.modulith:spring-modulith-starter-core'

    // Required on the compile classpath so source can import the customizer SPI.
    implementation 'org.springframework.modulith:spring-modulith-observability-api'

    // Enables Actuator and Spring Modulith instrumentation at runtime.
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'

    // Optional when exporting /actuator/prometheus:
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'

    testImplementation 'org.springframework.boot:spring-boot-starter-webmvc-test'
}
~~~

Example BOM configuration in Gradle with the `io.spring.dependency-management` plugin:

~~~groovy
dependencyManagement {
    imports {
        mavenBom 'org.springframework.modulith:spring-modulith-bom:2.2.0'
    }
}
~~~

In addition to the Modulith BOM, the project must use the Spring Boot plugin/BOM from the **same generation**. These declarations are excerpts to merge into an existing build; they are not a standalone runnable `build.gradle` without plugins, repositories, or Java toolchain settings.

**Why split the two dependencies?** `spring-modulith-starter-insight` is recommended at runtime to activate Actuator and observability. However, Java source needs to see `ModulithEventMetricsCustomizer` at compile time, so `spring-modulith-observability-api` must be on the **compile scope**. Using `runtimeOnly` for both can cause IDE/Gradle errors such as `cannot find symbol ModulithEventMetricsCustomizer`. You do not need to add `spring-modulith-actuator` separately when using the Insight starter.

In Spring Modulith 1.4, the customizer API also exists, though the artifact layout differs from 2.x; adjust dependencies according to the **documentation/Javadoc for your exact application version** instead of copying 2.2 dependencies directly to 1.4.

### 4.2. Configuring Actuator Observability

In `src/main/resources/application.yml`:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,modulith,prometheus

  # In real environments, authentication and management network restrictions must be configured separately.
~~~

- `/actuator/metrics` lists and queries meters in the JVM.
- `/actuator/modulith` displays module structure.
- `/actuator/prometheus` is only available when a compatible Micrometer Prometheus registry is configured.
- If using a Spring Boot version with the endpoint access model, also check `management.endpoint.*.access` and global access limits.

In production, metrics endpoints and especially the module graph must be protected by management networks/permissions; never open all Actuator endpoints or disable Spring Security just to practice. If Actuator runs on a separate `management.server.port`, query that port during checks.

### 4.3. Illustrative Package Structure

~~~text
src/main/java/com/example/shop/
├── ShopApplication.java
├── orders/
│   ├── OrderSubmitted.java
│   ├── OrderService.java
│   └── OrderController.java
├── notifications/
│   └── OrderAuditListener.java
└── observability/
    └── ModulithMetricsConfiguration.java
~~~

Under Spring Modulith's default rules, direct sub-packages of the application package are candidate application modules. Here we have `orders`, `notifications`, and `observability`. If you do not want purely technical configuration to appear as a separate module in the module graph, place `ModulithMetricsConfiguration` directly in the root application package `com.example.shop`. **In the following example, we place it in the root package** to keep focus on the two business modules.

## 5. Creating a Domain Event with Low-Cardinality Attributes

Place the event in the **root package of the `orders` module**, which is the public API under default Modulith rules. If placed in `orders.internal`, other modules should not access it directly; if placed in `orders.api`, configure a matching named interface/API scope.

~~~java
// src/main/java/com/example/shop/orders/OrderSubmitted.java
package com.example.shop.orders;

import java.util.UUID;

public record OrderSubmitted(
        UUID eventId,
        UUID orderId,
        SalesChannel channel,
        Market market
) {
    public enum SalesChannel {
        WEB, MOBILE, PARTNER
    }

    public enum Market {
        VN, TH, OTHER
    }
}
~~~

Each event carries `eventId` and `orderId` for log correlation and idempotent handling. We **do not place those IDs into tags**. `SalesChannel` and `Market` are enums, so the value set is bounded in code and does not vary per request.

### 5.1. Event-Publishing Service

~~~java
// src/main/java/com/example/shop/orders/OrderService.java
package com.example.shop.orders;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ApplicationEventPublisher events;

    public OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    // Demo does not persist to DB; only publishes one event to measure metrics.
    public UUID submitOrder(OrderSubmitted.SalesChannel channel,
                            OrderSubmitted.Market market) {

        UUID orderId = UUID.randomUUID();

        events.publishEvent(new OrderSubmitted(
            UUID.randomUUID(), orderId, channel, market
        ));

        return orderId;
    }
}
~~~

This is a simulated application without order persistence. In real business workflows, persisting the order and calling `publishEvent(...)` usually occur inside an appropriate transaction; if post-crash event recovery is required, use the Event Publication Registry with corresponding persistence. **Counting publishes does not mean the transaction committed**, and this counter cannot be used as the count of successfully fulfilled orders.

### 5.2. API to Trigger the Event

~~~java
// src/main/java/com/example/shop/orders/OrderController.java
package com.example.shop.orders;

import java.util.Map;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderService service;

    public OrderController(OrderService service) {
        this.service = service;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.ACCEPTED)
    public Map<String, String> submit(@RequestBody PlaceOrderRequest request) {
        UUID id = service.submitOrder(request.channel(), request.market());
        return Map.of("orderId", id.toString());
    }

    public record PlaceOrderRequest(
        OrderSubmitted.SalesChannel channel,
        OrderSubmitted.Market market
    ) {}
}
~~~

In a production system, add Bean Validation and handle null inputs to return clear 4xx responses. The example uses fixed enums to demonstrate metrics rather than a complete commercial API contract.

### 5.3. Listener in Another Module

~~~java
// src/main/java/com/example/shop/notifications/OrderAuditListener.java
package com.example.shop.notifications;

import com.example.shop.orders.OrderSubmitted;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class OrderAuditListener {

    private static final Logger log =
        LoggerFactory.getLogger(OrderAuditListener.class);

    @EventListener
    public void on(OrderSubmitted event) {
        log.info("OrderSubmitted observed: eventId={}, orderId={}",
            event.eventId(), event.orderId());
    }
}
~~~

The listener in `notifications` depends on the **event API** of `orders`. This is a synchronous example to keep measurements repeatable without a database. When switching to `@ApplicationModuleListener` for transactional async processing, you must add a root transaction, retry flow, idempotency, and the registry as required by the application. A published metric does not turn into a processed metric just by switching the annotation.

### 5.4. Entry Point

~~~java
// src/main/java/com/example/shop/ShopApplication.java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

## 6. Core Step: Declaring `ModulithEventMetricsCustomizer`

Place the configuration in `com.example.shop` so component scanning picks it up without creating an extra purely technical application module.

~~~java
// src/main/java/com/example/shop/ModulithMetricsConfiguration.java
package com.example.shop;

import com.example.shop.orders.OrderSubmitted;
import java.util.Locale;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;

@Configuration
class ModulithMetricsConfiguration {

    @Bean
    ModulithEventMetricsCustomizer orderSubmittedMetricTags() {

        return metrics -> {
            metrics.customize(OrderSubmitted.class, (event, builder) -> {
                builder.tags(
                    "sales.channel",
                    event.channel().name().toLowerCase(Locale.ROOT),
                    "sales.market",
                    event.market().name().toLowerCase(Locale.ROOT)
                );
            });
        };
    }
}
~~~

**Exact breakdown of each part:**

1. `ModulithEventMetricsCustomizer` is a **functional interface** with method `void customize(ModulithEventMetrics metrics)`. Spring Modulith collects beans of this type to configure how event metrics are created.
2. `metrics.customize(OrderSubmitted.class, ...)` registers the customization for **specifically the `OrderSubmitted` event type**. Other events do not automatically receive these two tags.
3. The lambda receives `event` and `builder`. `builder` is the `io.micrometer.core.instrument.Counter.Builder` already prepared by the framework for the metric; call `builder.tags(...)` to attach dimensions without building a brand-new metric from scratch.
4. `event.channel()` and `event.market()` are converted into simple, stable tag values. `Locale.ROOT` prevents host locale quirks when converting uppercase to lowercase.
5. These tags apply to the **dedicated per-event-type counter** created by Spring Modulith. They do not increment event counts, trigger listeners, fix transactions, or attach tags to traces.

The official documentation uses the same pattern:

~~~java
@Bean
ModulithEventMetricsCustomizer customizer() {
    return metrics -> {
        metrics.customize(MyCustomDomainEvent.class, (event, builder) -> {
            builder.tags("someTag", event.getValue());
        });
    };
}
~~~

This lesson's example replaces `event.getValue()` with two bounded enums to keep the metric sustainable over time.

### 6.1. Variant for Multiple Event Types

A single customizer bean can register multiple rules:

~~~java
@Bean
ModulithEventMetricsCustomizer multipleEventsCustomizer() {
    return metrics -> {
        metrics.customize(OrderSubmitted.class, (event, builder) ->
            builder.tags("sales.channel",
                event.channel().name().toLowerCase(Locale.ROOT)));

        // Example if the application has another event type:
        // metrics.customize(PaymentReceived.class, (event, builder) ->
        //     builder.tags("payment.method",
        //         event.method().name().toLowerCase(Locale.ROOT)));
    };
}
~~~

**Note:** this is an **alternative variant** to the configuration above; do not register it as a second bean just by copying the snippet, as it could duplicate the `sales.channel` key or make tag policy hard to govern. Keep one clear owner per event type.

### 6.2. When Is the `Function<T, Counter.Builder>` Overload Needed?

`ModulithEventMetrics` also has an overload:

~~~java
<T> ModulithEventMetrics customize(
    Class<T> type,
    java.util.function.Function<T,
        io.micrometer.core.instrument.Counter.Builder> factory
);
~~~

This overload lets you customize **how the counter builder itself is constructed** per event. It is more powerful, yet also makes it easy to diverge from default metric names or framework tags if you construct a builder without preserving the contract. For adding two tags in this exercise, use the **`BiConsumer<T, Counter.Builder>`** overload because Spring Modulith already prepares the metric skeleton. Only use the factory overload when truly necessary and paired with tests checking names/tags.

## 7. Sending Requests and Observing Metrics

Start the application with the dependencies and configuration above. On the default `localhost:8080` server, send several requests (PowerShell example using `curl.exe` to avoid the `curl` alias):

~~~powershell
curl.exe -i -X POST "http://localhost:8080/orders" -H "Content-Type: application/json" -d '{"channel":"WEB","market":"VN"}'

curl.exe -i -X POST "http://localhost:8080/orders" -H "Content-Type: application/json" -d '{"channel":"MOBILE","market":"TH"}'

curl.exe -i -X POST "http://localhost:8080/orders" -H "Content-Type: application/json" -d '{"channel":"WEB","market":"VN"}'

curl.exe -i -X POST "http://localhost:8080/orders" -H "Content-Type: application/json" -d '{"channel":"PARTNER","market":"OTHER"}'
~~~

In Windows PowerShell 5.1, if JSON body quoting fails with `curl.exe`, you can use the native PowerShell cmdlet:

~~~powershell
Invoke-RestMethod -Method Post -Uri "http://localhost:8080/orders" -ContentType "application/json" -Body '{"channel":"WEB","market":"VN"}'
~~~

These requests cause `OrderService` to publish **four** `OrderSubmitted` events across three tag combinations. Before any request is processed, the metric may not appear yet because the counter is created/registered when an event is published.

### 7.1. Listing Available Meters

~~~powershell
curl.exe -i "http://localhost:8080/actuator/metrics"
~~~

Find the matching metric name. By the documented convention, the example dedicated event metric can be:

~~~text
module.events.published.orders.OrderSubmitted
~~~

When querying it:

~~~powershell
curl.exe -i "http://localhost:8080/actuator/metrics/module.events.published.orders.OrderSubmitted"
~~~

Inside `availableTags`, look for `sales.channel` / `sales.market`. If your system's configuration or naming strategy alters the name, read the **actual name** from `GET /actuator/metrics` instead of hard-coding this one.

JSON example **illustrating the data shape**, not a live snapshot from a running app:

~~~json
{
  "name": "module.events.published.orders.OrderSubmitted",
  "measurements": [{"statistic": "COUNT", "value": 4.0}],
  "availableTags": [
    {"tag": "sales.channel", "values": ["web", "mobile", "partner"]},
    {"tag": "sales.market", "values": ["vn", "th", "other"]},
    {"tag": "module.identifier", "values": ["orders"]}
  ]
}
~~~

On a freshly started JVM where only the four sample requests ran, the total count **can** be 4. On a system that already handled other traffic or runs multiple instances, that number will differ. `availableTags` lists observed tag values; it **does not tell you how many events occurred per tag combination**.

### 7.2. Filtering by Tags to Verify Exact Results

The Actuator metrics API supports the `tag` query parameter to filter meters:

~~~powershell
curl.exe -i "http://localhost:8080/actuator/metrics/module.events.published.orders.OrderSubmitted?tag=sales.channel:web&tag=sales.market:vn"

curl.exe -i "http://localhost:8080/actuator/metrics/module.events.published.orders.OrderSubmitted?tag=sales.channel:mobile&tag=sales.market:th"
~~~

If you only published the four sample events in a fresh JVM with no extra traffic, the expected counts look like:

| sales.channel | sales.market | Published events in demo |
| --- | --- | ---: |
| `web` | `vn` | 2 |
| `mobile` | `th` | 1 |
| `partner` | `other` | 1 |
| Total | | 4 |

To test in a long-running environment, read the values **before** and **after** a batch of requests and compare the **delta** rather than expecting the total counter to equal 4. Counters are created by Micrometer and held in each JVM's registry; on restart, in-memory values reset.

### 7.3. Inspecting Prometheus When a Registry Is Present

Once `micrometer-registry-prometheus` is added and the `prometheus` endpoint is exposed:

~~~powershell
curl.exe -i "http://localhost:8080/actuator/prometheus"
~~~

Look for metric lines originating from `module.events.published.orders.OrderSubmitted` and the corresponding labels. **Prometheus names** can be transformed by naming conventions (underscores, `_total` suffix, case normalization); never write production PromQL queries before checking the real output of `/actuator/prometheus`. Dot-separated Micrometer tag keys can also be normalized to underscores by the exporter.

Once you know the real names, you can build dashboards grouped by `sales_channel` and `sales_market`, such as 5-minute event publication rate per channel. A good dashboard separates published event rate/count from processed event count, and avoids directly comparing raw counters across recently restarted instances.

## 8. Verifying Module Boundaries and Publishing Behavior

Spring Modulith helps correlate each layer of the design:

~~~mermaid
flowchart LR
    U[REST client] --> O[orders: OrderService]
    O -->|publish OrderSubmitted| E[Spring event mechanism]
    E -->|@EventListener| N[notifications: OrderAuditListener]
    E --> M[Modulith event instrumentation]
    M --> C[Dedicated OrderSubmitted counter]
    C --> T[sales.channel, sales.market]
    M --> A[Aggregate module.events.published counter]
    C --> R[Actuator /metrics and Prometheus exporter]
~~~

*Conceptual illustration of the data flow. Internal event instrumentation mechanics depend on configuration and Spring Modulith version.*

If `modulith` is exposed, try:

~~~powershell
curl.exe -i "http://localhost:8080/actuator/modulith"
~~~

Expect to see `orders` and `notifications` in the module graph along with the corresponding event listener relationship. This endpoint confirms **module structure**; it does not contain `sales.channel` or `sales.market` values and does not prove listeners finished.

For tracing, an application can instrument cross-module calls with tags like `module.name`, `module.method`, and `module.invocation-type`. When using an async executor, ensure tracing context/MDC propagation if you want a connected trace; counter tags do not fix broken trace context. `ModulithEventMetricsCustomizer` addresses **metric tags**, while `ModulithObservationConvention` is the mechanism for customizing module Observation conventions.

## 9. Testing Tag Correctness

Do not assume metrics are accurate just because the bean code compiles and initializes. Verify observable evidence:

| Check | Action | Expected result |
| --- | --- | --- |
| Customizer active at runtime | Start app and inspect dependencies/bean config | No `ClassNotFoundException`; Spring creates the bean |
| Single WEB/VN event | Send one `WEB` + `VN` POST | Dedicated counter has `sales.channel=web`, `sales.market=vn` |
| Multiple tag combinations | Send WEB/VN, MOBILE/TH, PARTNER/OTHER | Series are cleanly separated |
| Default tags preserved | Inspect `module.identifier` and `module.name` | Default tags still present |
| Only one event type customized | Publish another event type if available | `OrderSubmitted` tags are not automatically applied to other events |
| Summary counter | Inspect `module.events.published` | Do not expect the two custom business tags on the summary counter |
| Value outside allowed set | Send `channel=RANDOM_CHANNEL` to the enum API | Request rejected or handled per validation policy without generating arbitrary tags |
| No IDs in tags | Inspect `availableTags`, scrape output | No `orderId` / `eventId` present |
| App restart | Compare counts before/after | Resets, because an in-memory counter is not a business database |

### 9.1. Checking via `MeterRegistry` in Tests

In an integration test with observability enabled and a Spring Context, you can inject Micrometer's `MeterRegistry`. The snippet below shows the core assertions after calling `OrderService`; your project must configure the test starter and observability properly so instrumentation is not disabled in tests:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.orders.OrderService;
import com.example.shop.orders.OrderSubmitted.Market;
import com.example.shop.orders.OrderSubmitted.SalesChannel;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class OrderSubmittedMetricsTest {

    @Autowired OrderService orders;
    @Autowired MeterRegistry registry;

    @Test
    void customTagsArePresentOnIndividualEventCounter() {
        String metricName = "module.events.published.orders.OrderSubmitted";

        Counter before = registry.find(metricName)
            .tags("sales.channel", "web", "sales.market", "vn")
            .counter();
        double oldCount = before == null ? 0.0 : before.count();

        orders.submitOrder(SalesChannel.WEB, Market.VN);

        Counter after = registry.find(metricName)
            .tags("sales.channel", "web", "sales.market", "vn")
            .counter();

        assertThat(after).isNotNull();
        assertThat(after.count()).isGreaterThan(oldCount);

        assertThat(after.getId().getTag("module.identifier"))
            .isEqualTo("orders");
    }
}
~~~

**Testing note:** some default Spring Boot setups reduce/disable instrumentation in test contexts; if the metric bean does not appear, enable observability for tests using the starter and configuration matching your **exact Boot version**, and also verify with a real HTTP test. This snippet is not a standalone runnable test file: it requires the classes from section 5, Gradle test starters, and Spring Modulith beans.

Using `oldCount` allows the test to run repeatedly in a reused context. Depending on test type and event execution mode, you may need a bounded wait condition instead of reading immediately. The test should only assert that the **publish counter** incremented; to assert that a listener finished, add separate assertions for the business side effect after the listener.

### 9.2. Negative Testing for Quality

Try removing the `ModulithEventMetricsCustomizer` bean from the application. With runtime observability still active, the dedicated counter still appears with default tags, yet **no longer** carries `sales.channel` and `sales.market`. That proves the custom tags truly originate from the bean.

Next, consider accidentally writing:

~~~java
builder.tags("order.id", event.orderId().toString());
~~~

You do not need a heavy load test to prove the harm: reading the code shows every order has a distinct ID, so tag combinations grow with order volume. Remove that line; replace it with bounded enums and keep IDs in controlled logs/traces rather than meter tags.

## 10. Common Errors and Diagnostics

### 10.1. `ModulithEventMetricsCustomizer` Cannot Be Imported

**Cause:** missing `spring-modulith-observability-api` on the compile classpath, or using a Spring Modulith version that lacks this interface.

**Check:** inspect resolved dependencies of the application module; confirm Modulith is 1.4+ and check the matching artifact names. On Modulith 2.x, add `spring-modulith-observability-api` as a compile dependency while keeping the runtime implementation (`insight`/`observability-core`). Do not mix 1.x and 2.x artifacts.

### 10.2. `module.events.published...` Missing in Actuator

Common causes:

1. Added only the compile API without **enabling runtime observability** via the Insight starter or matching dependencies.
2. No event has been published by the application yet; counters may register lazily when the first event passes through instrumentation.
3. The event sits outside the application module model or is not recognized by instrumentation; check the root package and cross-module listeners.
4. App is running under a different profile, using stale artifacts, or a dependency was excluded at runtime.
5. `/actuator/metrics` is not exposed or is blocked by endpoint access/Spring Security.
6. Querying the wrong metric name; check the list at `GET /actuator/metrics`.
7. Hitting a different JVM (management port/proxy/load balancer pointing to an instance that did not receive the request).

Do not work around this by manually creating a counter with the same name as Modulith's counter. Verify instrumentation is actually active first.

### 10.3. Aggregate Counter Exists but Custom Tags Are Missing

- Inspect the **dedicated counter** `module.events.published.orders.OrderSubmitted`, since the customizer targets the per-event-type metric.
- Check that the event class used as the key in `metrics.customize(...)` matches the **exact class of the published event**.
- Verify the `@Configuration` bean is within component scan and the `@Bean` is not excluded by profile/conditional annotations.
- Inspect `availableTags` or `MeterRegistry` contents to see which values appeared.
- Verify the sample event uses valid enum values and does not throw an exception before publishing.
- If multiple customizers overlap on the same event type/tag, consolidate into one clear configuration to avoid conflicts.

### 10.4. Only One Tag Value Appears Despite Sending Multiple Events

You may be inspecting a separate JVM, tests restarted the app, the query includes a `tag` filter, or the second request never published. Verify each request returns the expected HTTP status, check listener logs, and query **without filters** first; then filter specific combinations to compare deltas.

### 10.5. Prometheus Dashboard Cannot Find the Exact Micrometer Name

Exporters apply their own naming conventions: dots, hyphens, uppercase letters, and counter suffixes are commonly normalized. Inspect `/actuator/prometheus` output, grab exact metric/label names, and only then write PromQL. Never assume a dot-separated Micrometer name appears verbatim in Prometheus.

### 10.6. Metrics Show Too Many Series and Rising Cost

Audit the new tags: did you accidentally use `customerId`, `sessionId`, `orderId`, or dynamic URL paths? If so, replace them with bounded enums/buckets, limit combinations, and consider `MeterFilter.maximumAllowableTags` as an **extra safety guard**, not a substitute for sound cardinality design upfront.

## 11. Taking It to Enterprise Systems

### 11.1. Scope of Responsibility of the Customizer

`ModulithEventMetricsCustomizer` configures how **event publication counters** are constructed. It does not on its own:

- confirm an order was successfully saved in the DB;
- confirm a listener succeeded or how many times it retried;
- add tags to every Observation/span;
- propagate MDC/tracing context to an async executor;
- provide permanent historical storage across JVM restarts.

To know when listeners finish, use the Event Publication Registry (when configured) and measure business side effects. To observe cross-module interactions, use Modulith observability/Micrometer Observation plus a tracing bridge/exporter. To preserve correlation across threads, check `TaskDecorator`/context propagation. A well-designed dashboard presents **published**, **completed**, **failed**, and **backlog** as distinct signals with distinct meanings.

### 11.2. Module Boundaries and Dashboards

Keep the public event type inside `orders` so `notifications` depends in a valid module direction. `ApplicationModules.verify()` enforces boundaries, while `GET /actuator/modulith` exposes the runtime module graph. Remember that the module graph is evidence of **structure**, not event counts or listener health.

### 11.3. Organizational Conventions

Before introducing new tags into your metrics system, agree on:

- A single definition of tag names and semantics, e.g., `sales.channel`, `sales.market`.
- Allowed value tables and normalization rules for unexpected inputs.
- Metric owner, event type, and dashboard/alert purpose.
- Cardinality thresholds and registry/exporter resource budgets.
- Rules forbidding personal identifiers or high-volume business IDs in tags.
- Regression tests when changing event schemas or enum names, since those are dashboard inputs.

If new regions arrive, map them to `other` first and update the tag schema intentionally. Never create a unique tag value per store or micro-market without evaluating system-wide cardinality.

## 12. Advanced Exercises

1. Extend the example to count two event types: `OrderSubmitted` and `OrderCancelled`. Give each its own tag set using **one** customizer bean registering two `metrics.customize(...)` rules.
2. Add a new channel enum value `CALL_CENTER`. Recalculate the maximum number of tag combinations and analyze how it impacts metric cost.
3. Configure an **async listener** in `notifications` with proper transactions, and observe the publish counter incrementing before processing completes. Add a separate outcome metric to measure listener success.
4. Enable the Prometheus registry, determine the normalized metric name, and write a query for publication rate by channel.
5. Disable runtime observability while keeping the compile API; document the difference between **compiling the customizer** and **emitting no metrics at runtime**.
6. Use the module graph and tracing to observe `orders -> notifications` interactions. Intentionally test an async setup lacking context propagation and explain why counter tags still appear while traces lose linkage.
7. Add a check forbidding high-cardinality tags to your code review/observability test checklist.

## 13. Self-Assessment Questions

1. How do `module.events.published` and `module.events.published.orders.OrderSubmitted` differ in purpose and default tags?
2. Why must `ModulithEventMetricsCustomizer` be registered as a Spring bean?
3. Why is `spring-modulith-observability-api` required on the compile classpath when source code imports the customizer?
4. In what tag-addition scenario is the `customize(Class<T>, BiConsumer<T, Counter.Builder>)` overload more suitable than the factory overload?
5. Why is `orderId` a poor metric tag even though it is very helpful when investigating a specific order?
6. How many new tag combinations can three channels and three markets generate at most for a single event type?
7. Why are two metrics with the same name but different tags still treated as separate series?
8. Why does the `/actuator/modulith` endpoint not help verify whether the `sales.channel` tag exists on a counter?
9. If the publish counter increments yet the listener produces no notifications, which data source should you inspect next?
10. When Prometheus does not show the exact same metric name as Micrometer, where should you check?
11. How does `ModulithObservationConvention` relate to this lab, and how does it differ from `ModulithEventMetricsCustomizer`?
12. When using async listeners, why must context propagation be verified independently from metric tag customization?

## References

- [Spring Modulith — Production-ready Features: Observability Metrics](https://docs.spring.io/spring-modulith/reference/production-ready.html): two event counter types, default tag tables, and `ModulithEventMetricsCustomizer` example.
- [Spring Modulith 2.2 — ModulithEventMetricsCustomizer API](https://docs.spring.io/spring-modulith/docs/2.2.0/api/org/springframework/modulith/observability/ModulithEventMetricsCustomizer.html): functional interface and `customize(ModulithEventMetrics)` method.
- [Spring Modulith 2.2 — ModulithEventMetrics API](https://docs.spring.io/spring-modulith/docs/2.2.0/api/org/springframework/modulith/observability/ModulithEventMetrics.html): both `customize(...)` overloads for counter builders.
- [Spring Modulith — Modules and Compatibility](https://docs.spring.io/spring-modulith/reference/appendix.html): BOM, modules, and compatibility.
- [Spring Modulith 1.4 Release](https://spring.io/blog/2025/05/28/spring-modulith-1-4-1-3-6-and-1-2-13-released/): when the event metrics/customizer API was introduced.
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): querying metrics, registries, and exporters.
- [Micrometer — Naming Meters and Tags](https://docs.micrometer.io/micrometer/reference/concepts/naming.html): naming and tag conventions, cardinality principles.

When applying this in your project, verify the **version pairing** of Spring Boot and Spring Modulith alongside real Actuator responses. JSON snippets and series names in this article illustrate the diagnostic workflow; conclusions must rest on the meters actually emitted by your application.
