# Customizing Conventions with `ModulithObservationConvention`

> **Chapter:** Hands-on Project
>
> **Scope:** Spring Modulith Documentation & Observability on Spring Boot. Build a custom convention for observations at application module boundaries, add bounded business labels, preserve default labels, and verify the results via unit tests, Actuator, and a tracing backend.

## 1. Problem Statement and Expected Outcomes

An e-commerce application consists of three application modules: `orders`, `inventory`, and `payments`. The development team already uses Spring Modulith to verify dependencies, generate the module graph, and enable cross-module call observation. In traces, spans carry technical tags such as `module.identifier`, `module.name`, and `module.invocation-type`. The operations team wants to group modules by business domain to answer: "Are errors and latency occurring more frequently in order fulfillment or billing?"

We will add a **`business.area`** tag with a controlled set of values:

| Module identifier | `business.area` | Meaning |
| --- | --- | --- |
| `orders` | `fulfillment` | Order processing |
| `inventory` | `fulfillment` | Inventory management |
| `payments` | `billing` | Payments |
| Other modules | `other` | Fallback bucket |

This value set is defined in code rather than read from order IDs, customer IDs, URLs, or payloads. Adding the tag aids cross-module telemetry analysis while **not altering architectural boundaries, business logic, or data models**.

After this lesson, you will be able to:

1. Identify the exact roles of `ModulithObservationConvention`, `ModulithContext`, and Micrometer `ObservationConvention`.
2. Implement a Java convention class that preserves default values and adds low-cardinality key-values.
3. Register the convention as **a Spring bean** so Spring Modulith uses it for module observations.
4. Write direct unit tests for the tagging logic and verify runtime behavior using traces.
5. Distinguish **module invocation observation** conventions from **domain-event metrics** customization.
6. Diagnose when tags fail to appear or overload the telemetry system.

**Applicable example versions:** Spring Modulith **2.2.0** with a compatible Spring Boot 4.x release. Other branches may differ in artifact names, packages, null-safety annotations, and exporter configuration; verify dependencies and Javadoc for your actual version before copying.

## 2. Where Does the Convention Fit in the Observability Architecture?

Spring Modulith detects application modules from package structure and module rules, then decorates Spring components belonging to **module APIs** to observe calls entering them. Micrometer uses `Observation` and `ObservationConvention` to determine the **name** and **key-values** for those observations. When a compatible tracing handler/exporter is present, observations become spans shipped to systems such as Zipkin or Grafana Tempo.

~~~mermaid
flowchart TD
    A["ApplicationModules: orders, inventory, payments"] --> B["Module API Spring beans"]
    B --> C["Spring Modulith module-entry instrumentation"]
    C --> D["ModulithContext"]
    D --> E["ModulithObservationConvention"]
    E --> F["Micrometer ObservationRegistry"]
    F --> G["Tracing bridge / ObservationHandler"]
    F --> H["MeterRegistry when matching handler/metric applies"]
    G --> I["Trace exporter / Collector"]
    I --> J["Tracing backend"]
    K["Application event publication"] --> L["Modulith event counters"]
    L --> H
~~~

These two flows serve different roles: `ModulithObservationConvention` governs names/tags for **module invocation observations**, whereas Spring Modulith has separate counters for **application events**. Changing the observation convention does not mean you changed tags on every `module.events.published` counter.

### 2.1. Four Commonly Used Methods

`ModulithObservationConvention` resides in the package:

~~~java
org.springframework.modulith.observability.ModulithObservationConvention
~~~

In the 2.2 line, this interface extends `ObservationConvention<ModulithContext>` and provides default methods:

| Method | Role | Recommendation |
| --- | --- | --- |
| `getName()` | Observation name used by Micrometer; defaults to `module.invocations`. | Keep default unless intentionally managing renames and dashboards. |
| `getContextualName(ModulithContext context)` | Context-specific display name, often used as the span name. | May add a stable prefix; never put request IDs in the name. |
| `getLowCardinalityKeyValues(context)` | Bounded tags suitable for metric aggregation. | Add `business.area` and preserve default `module.*` tags. |
| `getHighCardinalityKeyValues(context)` | Finer-grained details suitable for traces when allowed by exporters. | Keep default; only add data under explicit privacy policies. |
| `supportsContext(Observation.Context)` | Determines which context type this convention handles. | Keep default so it handles `ModulithContext` only. |

`ModulithContext` exposes `getModule()`, `getInvocation()`, `getApplicationName()`, `getLowCardinalityValues()`, `getHighCardinalityValues()`, and `getContextualName()`. `getModule().getIdentifier()` is the module identifier detected by Spring Modulith, not the service name in your tracing backend.

**Default tag breakdown:** `module.identifier`, `module.name`, and `module.invocation-type` are low-cardinality keys; `module.method` is documented as a high-cardinality key in the API reference. Keeping them ensures existing dashboards and queries still understand observations after customization.

## 3. Preparing the Practice Project

Assume the application uses Java 21, Gradle Groovy DSL, startup class `com.example.shop.ShopApplication`, and the Spring Boot web starter. We use Spring Modulith Insight for runtime observability and Actuator, and the observability API on the **compile classpath** to compile the convention class.

### 3.1. Distinguishing the Dependencies

~~~groovy
dependencies {
    // Example with Spring Modulith 2.2.0.
    implementation platform("org.springframework.modulith:spring-modulith-bom:2.2.0")

    implementation "org.springframework.boot:spring-boot-starter-web"
    implementation "org.springframework.modulith:spring-modulith-observability-api"

    // Runtime instrumentation and actuator.
    runtimeOnly "org.springframework.modulith:spring-modulith-starter-insight"

    // Module model verification and documentation generation in tests.
    testImplementation "org.springframework.modulith:spring-modulith-starter-test"
    testImplementation "org.springframework.modulith:spring-modulith-docs"
    testImplementation "org.springframework.boot:spring-boot-starter-test"
}
~~~

This is a **`dependencies` block**, not a full `build.gradle`. It assumes the Spring Boot Gradle plugin and dependency management are already set up. In a Maven project, the equivalent is `spring-modulith-observability-api` in compile scope and `spring-modulith-starter-insight` in runtime scope, with versions managed by a compatible BOM.

Insight + Actuator alone is not enough to push spans to a backend: you also need Micrometer Tracing, a tracer, and an exporter such as OpenTelemetry/Zipkin matching your Spring Boot version. Tracer/collector setup belongs to runtime testing, separate from convention logic so API compile errors are not confused with telemetry shipping errors.

**Why must the API be present at compile time?** Our Java class `implements ModulithObservationConvention`, references `ModulithContext`, and returns `KeyValues`. Adding only `spring-modulith-starter-insight` as `runtimeOnly` without the observability API on the compile classpath prevents the compiler from resolving the convention types.

### 3.2. Target Package Structure

~~~text
src/main/java/com/example/shop/
├── ShopApplication.java
├── ShopTelemetryConfiguration.java
├── ShopModulithObservationConvention.java
├── CheckoutController.java
├── orders/
│   ├── OrderManagement.java
│   └── OrderPlaced.java
├── inventory/
│   └── InventoryOperations.java
└── payments/
    └── PaymentListener.java

src/test/java/com/example/shop/
├── ShopModulithObservationConventionTests.java
└── ModuleArchitectureTests.java
~~~

**Configuration and HTTP adapter** classes sit in the root package `com.example.shop` in this example, while `orders`, `inventory`, and `payments` are application modules detected via direct sub-packages. In another project, placing `ShopTelemetryConfiguration` in a new sub-package may turn that package into a module; make an explicit decision rather than unintentionally altering the module graph.

## 4. Building a Business Flow to Generate Observations

To test the custom convention, we need real calls entering Spring bean APIs of two modules. The following example minimizes data logic to highlight the observation path.

### 4.1. Inventory API

~~~java
// File: com/example/shop/inventory/InventoryOperations.java
package com.example.shop.inventory;

import org.springframework.stereotype.Service;

@Service
public class InventoryOperations {

    public void reserve(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity < 1) {
            throw new IllegalArgumentException("Invalid reservation");
        }
        // Learning example: a real application would update inventory state.
    }
}
~~~

`InventoryOperations` is a Spring bean in the **base package of the `inventory` module** and is exposed as an API under Spring Modulith's default rules. The `reserve` method is a candidate for a module-entry span when called through a Spring proxy.

### 4.2. Orders API and Application Event

~~~java
// File: com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

public record OrderPlaced(String orderId) {
}
~~~

~~~java
// File: com/example/shop/orders/OrderManagement.java
package com.example.shop.orders;

import com.example.shop.inventory.InventoryOperations;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderManagement {

    private final InventoryOperations inventory;
    private final ApplicationEventPublisher events;

    public OrderManagement(InventoryOperations inventory,
                           ApplicationEventPublisher events) {
        this.inventory = inventory;
        this.events = events;
    }

    public void submit(String orderId, String sku, int quantity) {
        inventory.reserve(sku, quantity);
        events.publishEvent(new OrderPlaced(orderId));
    }
}
~~~

The example intentionally omits transactions and persistence. Consequently, the `OrderPlaced` event is published synchronously through `ApplicationEventPublisher`; in production systems, consider transaction boundaries, error handling, and the event publication registry if durability across restarts is required.

### 4.3. Listener and HTTP Adapter

~~~java
// File: com/example/shop/payments/PaymentListener.java
package com.example.shop.payments;

import com.example.shop.orders.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class PaymentListener {

    @EventListener
    public void on(OrderPlaced event) {
        // Learning example: records a payment request.
        // Avoid logging orderId or sensitive payloads.
    }
}
~~~

~~~java
// File: com/example/shop/CheckoutController.java
package com.example.shop;

import com.example.shop.orders.OrderManagement;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CheckoutController {

    private final OrderManagement orders;

    CheckoutController(OrderManagement orders) {
        this.orders = orders;
    }

    @PostMapping("/checkout")
    String checkout(@RequestParam String orderId,
                    @RequestParam String sku,
                    @RequestParam int quantity) {
        orders.submit(orderId, sku, quantity);
        return "accepted";
    }
}
~~~

Send `POST /checkout?orderId=TEST-1&sku=BOOK-1&quantity=1` in your test environment. The request enters from the HTTP adapter into `orders`, calls `inventory`, and publishes an event to the `payments` listener. Only use synthetic data; in production, parameters carrying business/customer identifiers should go in a suitable request body rather than URLs and access logs.

~~~mermaid
sequenceDiagram
    participant C as HTTP Client
    participant A as CheckoutController
    participant O as orders.OrderManagement
    participant I as inventory.InventoryOperations
    participant E as Spring Event Bus
    participant P as payments.PaymentListener
    C->>A: POST /checkout (test data)
    A->>O: submit(...)
    O->>I: reserve(...)
    I-->>O: Done
    O->>E: publish OrderPlaced
    E->>P: on(OrderPlaced)
    O-->>A: Done
    A-->>C: accepted
~~~

Interactions entering module API Spring beans are the points to inspect in tracing; the publication of `OrderPlaced` can also be measured by Spring Modulith event metrics. Check at runtime to verify which beans, aspects, and listeners actually fall under instrumentation in your pinned version.

## 5. Creating the Custom Convention While Preserving Defaults

This is the core step. We will:

1. Implement `ModulithObservationConvention` from the **Spring Modulith 2.2.0** API.
2. Call the interface's default implementation to retain **all original low-cardinality key-values**.
3. Map the **bounded module identifier** to `business.area`.
4. Append the key using `KeyValues.and(...)`, which returns a new immutable collection.
5. Keep the default implementations of `getName()`, `getHighCardinalityKeyValues(...)`, and `supportsContext(...)`.

~~~java
// File: com/example/shop/ShopModulithObservationConvention.java
package com.example.shop;

import io.micrometer.common.KeyValues;
import org.springframework.modulith.observability.ModulithContext;
import org.springframework.modulith.observability.ModulithObservationConvention;

final class ShopModulithObservationConvention
        implements ModulithObservationConvention {

    @Override
    public KeyValues getLowCardinalityKeyValues(ModulithContext context) {

        // Preserve default module.identifier, module.name, module.invocation-type.
        KeyValues defaults =
                ModulithObservationConvention.super.getLowCardinalityKeyValues(context);

        String identifier = context.getModule().getIdentifier().toString();
        String businessArea = areaFor(identifier);

        // Append only the new key; do not drop Modulith's default tags.
        return defaults.and("business.area", businessArea);
    }

    @Override
    public String getContextualName(ModulithContext context) {
        // Keep the module/method name, only adding a fixed prefix.
        return "shop " +
                ModulithObservationConvention.super.getContextualName(context);
    }

    static String areaFor(String moduleIdentifier) {
        return switch (moduleIdentifier) {
            case "orders", "inventory" -> "fulfillment";
            case "payments" -> "billing";
            default -> "other";
        };
    }
}
~~~

Overriding `getContextualName(...)` is **optional**: if you do not want to alter the displayed span name, omit this override completely. By keeping `getName()` at its default, the observation name remains stable (`module.invocations`); changing the default name can break existing meters/dashboards or create new metric series. Never include `orderId`, `sku`, exception messages, or method inputs in the observation name.

### Explaining Each Part

| Part | Effect | Risk if done wrong |
| --- | --- | --- |
| `ModulithObservationConvention.super.getLowCardinalityKeyValues(context)` | Preserves standard key-values provided by `ModulithContext` | Returning only `business.area` drops `module.identifier` and original keys. |
| `context.getModule().getIdentifier()` | Reads the module identifier detected by Spring Modulith | Never infer module names from request paths or runtime arguments. |
| `areaFor(...)` | Maps modules to a bounded set | Never read directly from order IDs, customer IDs, or arbitrary inputs. |
| `defaults.and("business.area", businessArea)` | Appends a low-cardinality key | Avoid reusing existing keys with different semantics; duplicate keys can overwrite default values. |
| `getContextualName(...)` | Adjusts the display name of the observation/span | Dynamic prefixes make traces hard to group and cause huge name cardinality. |

Nothing in the code above alters `ApplicationModules.verify()`, named interface definitions, AOP target selection, sampling, or the OTLP exporter. **A convention governs how an observation is described, not whether a call is intercepted**.

### Why Use Low Cardinality for `business.area`?

In this lesson, `business.area` has only three values: `fulfillment`, `billing`, and `other`. It is a stable business tag for grouping telemetry. Replacing it with `order.id` or `customer.email` would let each request generate a new tag set, driving up metric cardinality, memory usage, and storage costs while risking exposure of personal data.

Keys differ in meaning and cardinality:

| Category | Examples | Usage |
| --- | --- | --- |
| Low-cardinality | `module.identifier`, `module.name`, `module.invocation-type`, `business.area` | Grouping/filtering over a bounded value set. |
| Default high-cardinality | `module.method` | Method detail on traces; do not promote to metric labels without clear justification. |
| Data to avoid | Customer IDs, tokens, card numbers, full payloads, URLs with sensitive data | Keep out of conventions; follow separate data collection policies. |

## 6. Registering the Convention as a Spring Bean

The Spring Modulith reference explains providing a `ModulithObservationConvention` bean to override the default convention.

~~~java
// File: com/example/shop/ShopTelemetryConfiguration.java
package com.example.shop;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithObservationConvention;

@Configuration(proxyBeanMethods = false)
class ShopTelemetryConfiguration {

    @Bean
    ModulithObservationConvention modulithObservationConvention() {
        return new ShopModulithObservationConvention();
    }
}
~~~

**Only one target convention bean** exists in the example's application context. If configuration from another module already provides the same type, inspect auto-configuration rules and multi-bean conflicts before adding another; never slap `@Primary` or `@ConditionalOnMissingBean` on blindly to mask an unclear conflict.

Additionally:

- The `@Configuration` class must fall under Spring Boot's component scan. Placing it in the root package `com.example.shop` is straightforward for a sample project.
- If the application hosts multiple `ApplicationContext` instances, verify the bean is created in the context performing Modulith instrumentation.
- Merely instantiating `new ShopModulithObservationConvention()` inside a unit test without declaring a runtime bean will not make Spring Modulith aware of the customization.
- Keep the Modulith API and runtime implementation versions aligned; importing an interface from an old package path found in outdated blogs can cause `ClassNotFoundException`/`NoSuchMethodError` after upgrades.

## 7. Verifying Early with Unit Tests

To test the **convention logic** itself before running full telemetry, you can mock `ModulithContext` and `ObservedModule`. This is an isolated test using JUnit 5 and Mockito from `spring-boot-starter-test` for your Boot version.

~~~java
// File: com/example/shop/ShopModulithObservationConventionTests.java
package com.example.shop;

import io.micrometer.common.KeyValues;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModuleIdentifier;
import org.springframework.modulith.observability.ModulithContext;
import org.springframework.modulith.observability.ObservedModule;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class ShopModulithObservationConventionTests {

    private final ShopModulithObservationConvention convention =
            new ShopModulithObservationConvention();

    @Test
    void addsAreaWithoutLosingDefaultModuleKeys() {
        var context = mock(ModulithContext.class);
        var module = mock(ObservedModule.class);

        when(context.getModule()).thenReturn(module);
        when(module.getIdentifier())
                .thenReturn(ApplicationModuleIdentifier.of("orders"));
        when(context.getLowCardinalityValues()).thenReturn(KeyValues.of(
                "module.identifier", "orders",
                "module.name", "Orders",
                "module.invocation-type", "bean"));

        KeyValues result = convention.getLowCardinalityKeyValues(context);

        assertEquals("fulfillment", value(result, "business.area"));
        assertEquals("orders", value(result, "module.identifier"));
        assertEquals("Orders", value(result, "module.name"));
        assertEquals("bean", value(result, "module.invocation-type"));
    }

    @Test
    void sendsUnrecognizedModuleToBoundedFallback() {
        assertEquals("other",
                ShopModulithObservationConvention.areaFor("reporting"));
        assertEquals("billing",
                ShopModulithObservationConvention.areaFor("payments"));
    }

    @Test
    void keepsDefaultObservationName() {
        assertEquals("module.invocations", convention.getName());
    }

    private static String value(KeyValues values, String key) {
        return values.stream()
                .filter(it -> it.getKey().equals(key))
                .map(it -> it.getValue())
                .findFirst()
                .orElseThrow();
    }
}
~~~

`ModulithContext` and `ObservedModule` are mocked so the test runs without starting Spring Boot. The `module.*` values are intentionally stubbed to verify the code **does not drop default tags**. This test does not yet prove the runtime bean is loaded or that the exporter ships spans; that is handled by the checks in section 8.

To test `getContextualName`, stub `context.getContextualName()` to return a fixed string and assert the `shop ` prefix is prepended once. When contextual names feed dashboards or queries, keep regression tests to catch accidental renames.

### Adding a Module Model Verification Test

Create a dedicated test confirming the sample module graph/APIs are valid:

~~~java
// File: com/example/shop/ModuleArchitectureTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`verify()` checks inter-module dependencies and API boundaries in source code. It is **not a test for exporters or conventions**. If the architecture test fails, fix the module model before testing traces, because which Spring beans get instrumented depends on the detected module model.

## 8. Observing at Runtime and Verifying Names/Tags

Run the sample application with Actuator/tracing configuration appropriate for your version. A minimal test configuration:

~~~yaml
# application-staging.yaml; for use in a controlled test environment.
spring:
  application:
    name: shop

management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,modulith"
  tracing:
    sampling:
      probability: 1.0
~~~

`management.tracing.sampling.probability=1.0` is **temporary** to ensure test requests are sampled; do not apply it by default in high-traffic production. Spring Modulith Insight does not provision a trace backend itself. To observe spans in Zipkin/Tempo/Collector, add the appropriate tracing bridge/exporter and endpoint for your Spring Boot version. When using OpenTelemetry, configure both exporter and receiver for OTLP/HTTP or gRPC; never just point at a host and assume telemetry arrives.

### Verification Sequence

1. Start the right executable JAR/profile and confirm `ShopTelemetryConfiguration` is scanned by Spring.
2. Query `/actuator/modulith` to check the identifiers `orders`, `inventory`, `payments` and graph dependency edges.
3. Call the test HTTP API using synthetic data. Repeat a few times and inspect traces for `service.name=shop`.
4. Locate **module-entry spans** when execution enters `orders` and `inventory`; check listener spans if that version/path is instrumented.
5. Verify `business.area=fulfillment` appears on `orders` and `inventory` spans, and `business.area=billing` on `payments` spans if observations are created.
6. Cross-check prior keys: `module.identifier`, `module.name`, `module.invocation-type`, and `module.method` (high cardinality); verify the contextual name has the `shop ` prefix if keeping that override.
7. Compare before/after results along the same request path to catch dropped standard tags or unintended label growth.

Example requests:

~~~bash
curl -X POST "http://localhost:8080/checkout?orderId=TEST-1&sku=BOOK-1&quantity=1"

# Actuator may listen on a different port depending on management.server.port.
curl -fsS http://localhost:8080/actuator/modulith
curl -fsS http://localhost:8080/actuator/metrics/module.events.published
~~~

**Note:** `/actuator/metrics/module.events.published` shows the **event publication counter**; it is not an endpoint listing all low-cardinality values from `ModulithObservationConvention`. Depending on observation handlers, meter registrations, and backend, custom tags may show up in traces. Inspect final names and tags at the receiving backend rather than assuming success solely from request counts.

### Illustrative Output When Module-Entry Observations Occur

~~~text
service.name = shop
observation.name = module.invocations
span.name = shop <module / method name formatted by context>
module.identifier = inventory
module.name = Inventory
module.invocation-type = bean
module.method = reserve
business.area = fulfillment
~~~

This is a **target output sample**, not raw JSON from Zipkin/Tempo. The exact `module.method` string and span name formatting depend on context and version. Our custom convention adds `business.area` rather than inventing the `module.*` fields. If `payments` has no span yet, verify whether the listener is actually instrumented before blaming the `billing` mapping.

## 9. Customizing Observations vs. Customizing Event Metrics

Spring Modulith exposes domain event publication metrics such as:

- `module.events.published`: aggregate counter of event publications.
- `module.events.published.{moduleIdentifier}.{simpleEventTypeName}`: per-module and per-event-type counter.

`ModulithObservationConvention` handles **`ModulithContext` for module observations**. When you want to add tags derived from event payloads to dedicated event counters, Spring Modulith provides a different SPI: **`ModulithEventMetricsCustomizer`**. Do not try to force data from a specific event into `ModulithObservationConvention`, because a module-entry convention does not necessarily receive that domain event object.

Summary of differences:

| Need | Extension point | Available data |
| --- | --- | --- |
| Group module-entry spans by business domain | `ModulithObservationConvention` | Module identifier, invocation/context |
| Add a normalized order-type tag to a specific event metric | `ModulithEventMetricsCustomizer` | Event type and policy-compliant event fields |
| Record an internal step `pricing.calculate` | `ObservationRegistry` or `@Observed` when supported | Business context, controlled operation name |
| Change trace export sampling rate | Spring Boot tracing sampler/exporter | Environment/runtime configuration |
| Change the module graph | Package/module configuration, `ApplicationModules` | Application architecture |

In particular, avoid turning `orderId`, user IDs, tokens, or free-form input fields into **metric tags**. If you need `sales.channel` on event counts, map inputs to fixed buckets such as `web`, `store`, and `partner` and govern cardinality. Customizing an event metric does not turn `OrderPlaced` into an instrumented API bean.

## 10. API and Version Pitfalls

| Symptom | Common cause | Fix |
| --- | --- | --- |
| `cannot find symbol ModulithObservationConvention` | Missing `spring-modulith-observability-api` on compile classpath or wrong package from another version. | Align BOM and check Javadoc of target version. |
| Bean created but `business.area` missing | Config not scanned, multiple convention beans, or no module-entry observation. | Check context, bean type, Spring API call path, spans, and config logs. |
| `module.identifier` lost after customization | Returning `KeyValues.of(...)` instead of extending default keys. | Call `ModulithObservationConvention.super.getLowCardinalityKeyValues(context)` before `and(...)`. |
| Dashboards miss old metrics/spans | Changed `getName()` or contextual name without updating queries. | Keep default name unless required; manage dashboard migrations. |
| Metric cardinality spikes | Putting order ID, URL, exception, or payload into low-cardinality tags. | Restrict to bounded value sets; exclude sensitive data. |
| HTTP span exists but module span missing | Missing instrumentation, bean not in exposed module API, self-invocation, sampling. | Check runtime dependencies, module graph, Spring proxies, and trace pipeline. |
| Convention unit tests PASS but backend has no traces | Unit tests only verify mapping; missing tracer/exporter, collector, or live traffic. | Perform end-to-end runtime verification. |
| Event counter increments without `business.area` | Event counters use a different SPI, not the module-entry convention. | Use `ModulithEventMetricsCustomizer` when customizing event metrics. |

**Notable API difference:** `ModulithObservationConvention` was introduced in the 1.4 line; in some milestone/pre-release docs, package layouts differed. The code in this lesson intentionally uses **`org.springframework.modulith.observability.ModulithObservationConvention`** and **`ModulithContext`** from the Spring Modulith 2.2.0 Javadoc. Do not copy imports from a milestone/RC blog post onto a different stable release.

In 2.2, most convention methods have default implementations, so you only override what you customize. In other versions, read the exact Javadoc before omitting methods. Never copy framework source wholesale just to add a single tag.

## 11. Testing Failure Scenarios and Asynchronous Paths

### 11.1. Calls Bypassing Spring Proxies

Try changing `orders` to call an object created via `new InventoryOperations()` instead of an injected Spring bean (in a temporary test only). The call bypasses Spring Modulith's bean decoration, so no `inventory` module-entry observation can be expected. The convention itself is still fine; the observation source simply never fired.

Similarly, with `this.someInternalMethod()`, same-object calls may bypass the proxy. Do not turn every helper into a public module API just to "rescue" a trace; attach a custom observation to internal steps if genuinely needed.

### 11.2. Asynchronous Event Listeners

In this sample, `PaymentListener` uses synchronous `@EventListener` to keep the flow easy to observe. When replaced with `@ApplicationModuleListener`, the listener may run asynchronously post-commit in a separate transaction; that requires proper transaction and context propagation setup.

If `orders` and `payments` appear in **two disconnected traces**, check `@Async`, the task executor, `ContextPropagatingTaskDecorator`, Micrometer Context Propagation, and broker/Reactor propagation. A custom `ModulithObservationConvention` **does not propagate trace context across threads**.

### 11.3. Exceptions or Missing Exporters

When `InventoryOperations.reserve(...)` throws because `quantity < 1`, a module observation may record the error depending on handlers; inspect span status/tags and actual HTTP status codes. Do not modify the convention to log raw exception messages, as messages may carry personal data in real applications.

If observations are created yet the Collector receives no spans, diagnose the tracing bridge, sampling, exporter endpoint/protocol, TLS, auth, Collector pipeline, and backend. Do not treat `/actuator/modulith` working as proof that trace export works.

## 12. Controlled Convention Rollouts

When changing conventions in an operating system, you should:

1. Record current `getName()`, `getContextualName()`, and low/high keys from a baseline sample trace.
2. Pick meaningful new tag names that do not collide with standard `module.*` keys.
3. Estimate the **maximum cardinality** for each low-cardinality tag (`module × area × invocation-type`), including future modules.
4. Write unit tests covering the new tag, preserved default tags, and the `other` fallback.
5. Deploy the convention bean to staging with high sampling briefly and run synthetic transactions.
6. Compare traces before and after the change; check instrumentation overhead, cardinality, and backend cost where data is available.
7. Update dashboards if intentionally altering span/observation names; prefer keeping the original `getName()` to avoid breaking metric series.
8. Monitor post-rollout and keep the `areaFor` mapping updated whenever new application modules are added.

With multiple replicas, roll out the convention consistently with application versions. If one replica attaches `business.area` and another does not, label-filtered aggregate queries may miss part of the traffic. Track artifact/version and configuration rollout state when comparing data.

## 13. Extended Exercise

**Scenario:** A ticketing system has four modules: `booking`, `seat`, `payment`, and `notification`. The operations team wants dashboards grouped into `reservation`, `billing`, and `engagement`.

Extend the sample project step by step:

1. Use `ApplicationModules.of(ShopApplication.class).verify()` (substituting your real application class) to inspect the module graph, APIs, and dependencies. Confirm exact module identifiers before writing mappings.
2. Create `TicketingModulithObservationConvention` following this lesson's pattern: `booking`/`seat` → `reservation`, `payment` → `billing`, `notification` → `engagement`, other modules → `other`.
3. Preserve `getName()` and default `module.*` keys. Add unit tests verifying each group and the fallback; never add user IDs or ticket IDs to tags.
4. Register exactly one `ModulithObservationConvention` bean in the production context.
5. Send test requests triggering a `booking → seat` call and an event delivered to `payment`. Check per-module spans, contextual names, `business.area`, and event counters.
6. Simulate a failure in `seat.reserve`, inspect the error, and explain why a single trace can still contain multiple spans across different modules.
7. Switch the listener to async (with proper transaction config), observe trace linkage, and add context propagation where needed.
8. Write a short report including trace snapshots, test results, allowed tag value sets, and telemetry intentionally omitted for privacy.

**Passing criteria:** valid module graph, convention detected by Spring Boot, `business.area` present on module-entry observations of invoked modules, default tags preserved, domain-event metrics not assumed to be directly altered by the convention, and no unbounded per-request tag growth.

## 14. Project Acceptance Checklist

| Gate | How to verify | Required outcome |
| --- | --- | --- |
| **A — Module boundaries** | `ApplicationModules.verify()` and module graph | No unintended dependencies on internal types; module identifiers confirmed. |
| **B — Compile API** | Verify `spring-modulith-observability-api` on compile classpath | `ShopModulithObservationConvention` compiles against pinned version. |
| **C — Bean wiring** | Inspect application context | Exactly one convention bean used by Spring Modulith. |
| **D — Unit tests** | Test `areaFor` and `getLowCardinalityKeyValues` | Accurate mapping, fallback works, default module keys preserved. |
| **E — Module observations** | Send real HTTP requests, inspect traces | Spans appear from Spring bean API calls with expected names and tags. |
| **F — Runtime metrics** | Publish events, read Actuator metrics | Event publication counters appear; event customizer understood as a separate SPI. |
| **G — Export** | Verify exporter → Collector → backend | Traces received and queryable, not just `traceId` in logs. |
| **H — Data safety** | Audit labels and span attributes | No tokens, PII, or payloads; low-cardinality tags stay bounded. |
| **I — Regression** | Compare traces/dashboards before and after | No unintended loss of `module.identifier`, `module.name`, or metric names. |

Do not declare "convention rollout complete" just because unit tests pass or the bean initializes. Prove that **a real module call produces an observation and the custom attributes reach the target collection layer**.

## 15. Takeaways and References

**Key points to remember:**

- `ModulithObservationConvention` targets **module observations**; custom conventions are picked up by Spring Modulith via a Spring bean. It shapes observation names/tags rather than fixing module architecture, AOP targets, or exporters.
- In Spring Modulith 2.2.0, convention methods provide default implementations. When merely adding `business.area`, call `super.getLowCardinalityKeyValues(context)` and then `and(...)` to preserve standard tags.
- `getName()` defaults to `module.invocations`; only override `getContextualName(...)` when intentionally changing span display names and accounting for query impacts.
- `module.identifier`, `module.name`, and `module.invocation-type` are low-cardinality keys; `module.method` is a high-cardinality key. Never put high-cardinality request data into metric tags.
- Domain event metrics have their own `ModulithEventMetricsCustomizer` SPI. An incrementing event counter does not prove listener success, and the module graph does not prove traces are exported.
- Verify the full chain: **module model → Spring bean/proxy → observation convention → tracer/registry → exporter → backend**.

Official references:

1. [Spring Modulith 2.2.0 — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Modulith Insight starter, module spans, domain-event metrics, and registering `ModulithObservationConvention`.
2. [Spring Modulith 2.2.0 — ModulithObservationConvention Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservationConvention.html): `getName`, `getContextualName`, low/high key-values, and `supportsContext`.
3. [Spring Modulith 2.2.0 — ModulithContext Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithContext.html): module, invocation, application name, key-values, and contextual name.
4. [Spring Modulith 2.2.0 — ObservedModule Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ObservedModule.html): `getIdentifier()`, `getDisplayName()`, and invocation kinds.
5. [Spring Modulith 2.2.0 — ModulithObservations.LowKeys](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservations.LowKeys.html) and [HighKeys](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservations.HighKeys.html): classification of module attributes.
6. [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): application module structure and exposed APIs.
7. [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer Observation and context propagation.
8. [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): tracing bridges, sampling, and exporters.
9. [Micrometer Commons — KeyValues](https://javadoc.io/doc/io.micrometer/micrometer-commons): `KeyValues.and(...)` and merging key-values.

Links pointing to `current` may move to newer branches in the future. When applying in production, consult the **Javadoc for the exact version locked in Maven/Gradle** and maintain unit/integration tests verifying real behavior after upgrades.
