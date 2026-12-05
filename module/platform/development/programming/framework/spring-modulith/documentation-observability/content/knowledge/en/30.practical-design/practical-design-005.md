# Setting Low-Cardinality Tags by Module

## 1. Design Problem

A Spring Boot application using Spring Modulith can be split into **application modules** such as `orders`, `inventory`, `payments`, and `shipping`. The **module graph** documentation shows dependency boundaries between modules, but when the application runs, the operations team also needs to know:

- Which module publishes the most events?
- Which module has high error rates or processing times?
- Which module's listener is running slowly after receiving an event?
- Which modules did a request traverse, and was tracing context lost during asynchronous execution?
- During an incident, can a module's metrics be compared consistently between staging and production?

To answer these questions, we attach **tags** (also called *labels* or *key-values*) with consistent names and values to metrics and Observations. A common mistake is putting `orderId`, `userId`, `eventId`, or full URLs into metric labels: every request can create a new time series, making Prometheus/Grafana difficult to operate.

The lesson **Setting Low-Cardinality Tags by Module** belongs to the **Practical Design** chapter in module **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. The goal is to combine the module graph, Spring Boot Actuator, Micrometer Observation, event metrics, tracing, and context propagation into a labeling convention that has **a bounded value set, is easy to query, and is testable**.

After this lesson, learners will be able to:

1. Distinguish **low-cardinality** from **high-cardinality** tags, and understand why metric backends are sensitive to label combinations.
2. Select `module.identifier`, event types, operation types, and outcomes from a controlled vocabulary.
3. Apply Observation and MeterRegistry to measure business operations, event publications, and event listeners.
4. Leverage tags provided out of the box by Spring Modulith when supported by your version, avoiding duplicate metrics.
5. Keep `eventId`/`traceId` out of metric tags while still using them to locate traces and logs.
6. Inspect tags via Actuator/Prometheus, build per-module dashboards, and write tests guarding cardinality.

> Examples use Java 17+, Spring Boot, and compatible Spring Modulith/Micrometer versions managed via BOM. The Micrometer Observation API is used at its stable level; **artifact names and automatic Spring Modulith metric names vary across release trains**, so verify against the documentation and actual meters of your application.

## 2. What Is Cardinality?

For metrics, a **time series** is typically identified by the metric name plus the **set of label values**. If the metric name stays the same while a label takes on a new value, the backend must usually store another time series.

Suppose we have a metric `app.module.operation` with the following tags:

| Tag | Expected Value Count | Examples |
| --- | ---: | --- |
| `module.identifier` | 8 | `orders`, `inventory`, `shipping` |
| `operation` | 5 | `submit`, `reserve`, `dispatch` |
| `outcome` | 3 | `success`, `failure`, `rejected` |
| `environment` | 2 | `staging`, `production` |

The maximum number of combinations from the table above is:

\[
8 \times 5 \times 3 \times 2 = 240
\]

That is only the label combination count for **one metric name**, assuming every combination can occur. In practice, total series are also multiplied by instance/pod counts, histogram buckets, percentiles, recording rules, and backend implementation details. Do not treat 240 as the total series count for the entire service.

If you add `eventId` with tens of thousands of values per day, combinations can surge into the millions. Even at low load, short-lived time series created continuously raise storage, CPU, and memory costs across the monitoring stack.

### Low-Cardinality vs. High-Cardinality

| Data | Typical Classification | How to Use |
| --- | --- | --- |
| `module.identifier=orders` | Low, when modules belong to a finite set | Metric tag; span attribute |
| `event.type=OrderPlaced` | Low, if event types come from a managed catalog | Metric tag; span attribute |
| `operation=submit` | Low, if a fixed operation code | Metric tag; span attribute |
| `outcome=success` | Low | Metric tag; span attribute |
| `environment=staging` | Low | Resource tag / metric tag per policy |
| `orderId=...` | High | Log or span attribute when needed and permitted |
| `eventId=...` | High | Correlation in logs/traces, **never as a metric label** |
| `traceId=...` | High | Trace lookup, never as a metric label |
| `http.url=/orders/12345` | High | Use route template `/orders/{id}` when metricized |
| Exception message / SQL / email | High and potentially sensitive | Avoid putting on metrics; restrict in logs/traces |

**Low-cardinality is not determined by tag name alone.** A tag named `module` can become high-cardinality if its value is taken directly from a user-supplied HTTP parameter or concatenated with a timestamp.

## 3. Select a Label Catalog Along Module Boundaries

Spring Modulith detects **application modules** based on package/configuration structure. In a simple application:

~~~text
com.example.shop
├── ShopApplication.java
├── orders/
│   ├── OrderPlaced.java
│   └── internal/
├── inventory/
│   └── internal/
└── shipping/
    └── internal/
~~~

The three assumed module identifiers are `orders`, `inventory`, and `shipping`. If an application customizes module detection, named interfaces, or package models, obtain the **actual module catalog** from `ApplicationModules` and generated documentation; avoid guessing from class names.

### 3.1. Recommended Tag Conventions

| Key | Meaning | Example Valid Values | Rule |
| --- | --- | --- | --- |
| `module.identifier` | Module the measurement belongs to | `orders`, `inventory`, `shipping` | Stable ID, bounded value set |
| `module.name` | Display name of the module when provided by instrumentation | `Orders`, `Shipping` | Avoid treating as a permanent primary identifier |
| `operation` | Operation category | `submit_order`, `reserve_stock` | Enum or fixed catalog |
| `module.event.type` | Event type | `OrderPlaced`, `StockReserved` | Controlled event type name |
| `outcome` | Overall result | `success`, `failure`, `rejected` | Must not contain error messages |
| `module.invocation-type` | Invocation type observed by Spring Modulith | `bean`, `event listener` | Verify catalog per version |
| `environment` | Runtime environment | `staging`, `production` | Deployment configuration source |

You can adopt the keys provided by Spring Modulith (`module.identifier`, `module.name`, `module.event.type`) to align with automatic metrics. For **custom** measurements, you could also use `application.module` or `module`; **choose one convention** and document it. Avoid attaching `module`, `module_name`, and `module.identifier` simultaneously to the same metric just to express the same fact.

### 3.2. Should a Module Identifier Include a Version?

Generally **no**: avoid `module.identifier=orders-v20261127-build217` because every deploy creates a new value. A module ID reflects an **architectural boundary**, whereas build version/commit belongs in resource metadata or a release dashboard if cardinality policy allows.

Renaming a module from `shipping` to `fulfillment` is a label catalog change. Dashboards and alerts must be updated deliberately, potentially tracking both names during a transition period. Changing a label mid-flight splits historical metrics into two separate series.

## 4. Verify Module Identifiers with Spring Modulith

Check architecture before shipping metrics to production:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleArchitectureTests {

    @Test
    void verifyBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }

    @Test
    void writeModuleGraph() {
        var modules = ApplicationModules.of(ShopApplication.class);
        new Documenter(modules).writeDocumentation();
    }
}
~~~

`ShopApplication` is the Spring Boot entrypoint class of the hypothetical application; replace it with your real class. `Documenter` requires the documentation artifact on the test classpath.

The **module graph** answers "which modules is `orders` allowed to call, and through which interfaces?". **Metrics tagged with `module.identifier`** answer "how many requests, events, or errors did each module experience?". **Traces** answer "in this specific execution, which modules participated, in what order, and for how long?".

They reinforce each other: if a module is renamed in the module graph while instrumentation still emits the old label, the monitoring pipeline has **configuration drift**.

## 5. Use Spring Modulith's Built-In Tags First

In Spring Modulith release trains supporting observability, the integration can automatically create Observations for calls entering module APIs and metrics for application events.

The Spring Modulith Production-ready Features documentation describes module observability tags, including:

- **Module interaction spans:** `module.identifier`, `module.name`, `module.invocation-type`, `module.method`.
- **Aggregate publication metric** `module.events.published`: low-cardinality keys `module.event.type`, `module.identifier`, `module.name`.
- **Per-event-type and per-module metric** in the form `module.events.published.<moduleIdentifier>.<simpleEventTypeName>`: module tags depend on version/configuration.

This enables querying by module **without manually instrumenting every call**. However, span/metric names and tag keys may vary across versions: inspect `/actuator/metrics` and your backend directly before writing dashboard queries.

### 5.1. Required Dependencies

Gradle configuration example on a Spring Modulith release train providing `spring-modulith-starter-insight`:

~~~groovy
dependencies {
    implementation("org.springframework.modulith:spring-modulith-starter-core")
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight")

    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")

    // Only when exporting traces via OpenTelemetry/OTLP:
    implementation("io.micrometer:micrometer-tracing-bridge-otel")
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")

    // Generate application module boundary documentation:
    testImplementation("org.springframework.modulith:spring-modulith-docs")
    testImplementation("org.springframework.modulith:spring-modulith-starter-test")
}
~~~

**The Spring Boot and Spring Modulith BOMs must be compatible**; manage versions at the build level instead of pinning loose individual versions in the snippet above. In Modulith 1.x, observability artifact names may differ from 2.x. If you only want Spring Boot Actuator with custom Observations without the Insight starter, omit Insight and declare the exact Modulith support required for your version.

Example `application.yml` for a test environment:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  tracing:
    sampling:
      probability: 1.0

spring:
  application:
    name: shop-modulith
~~~

A 100% sampling probability is only for small labs; high-load environments need an appropriate policy. Exposing metrics/Prometheus endpoints must use private networks and/or authentication; never leave internal monitoring endpoints open to the public arbitrarily.

### 5.2. Should You Manually Add `module.identifier` to Built-In Metrics?

If Spring Modulith's metric already carries `module.identifier`, **use it directly**. Adding another custom metric just to re-count the same publication can cause duplicate figures and dashboard confusion.

Add tags only when answering a new question—such as listener failures per module or business rejections—and when those tags have a bounded catalog. When using an event metrics customizer in supported Spring Modulith versions, do not pass high-cardinality raw event fields into `tags(...)`: the framework will still treat them as metric labels and cause cardinality explosion.

## 6. Standardize the Module Catalog with Enums

To prevent request data from dictating module names, an application can define a **fixed** module catalog:

~~~java
package com.example.shop.observability;

public enum ModuleTag {
    ORDERS("orders"),
    INVENTORY("inventory"),
    SHIPPING("shipping");

    private final String identifier;

    ModuleTag(String identifier) {
        this.identifier = identifier;
    }

    public String identifier() {
        return identifier;
    }
}
~~~

The operation catalog should also be fixed:

~~~java
package com.example.shop.observability;

public enum OperationTag {
    SUBMIT_ORDER("submit_order"),
    RESERVE_STOCK("reserve_stock"),
    CREATE_SHIPMENT("create_shipment");

    private final String value;

    OperationTag(String value) {
        this.value = value;
    }

    public String value() {
        return value;
    }
}
~~~

These enums are purely an **internal labeling convention** and do not replace how Spring Modulith discovers modules. Reconcile `ModuleTag` against the actual `ApplicationModules` list in an architecture test; whenever a new module is added, update the catalog before release.

Note: enums enforce a bounded value set, but do not stop a developer from passing `ModuleTag.ORDERS` in code that actually belongs to `shipping`. Correct tagging still requires code review and functional tests.

## 7. Measure Operations with Micrometer Observation

`ObservationRegistry` is created and configured by Spring Boot when compatible Actuator/observability infrastructure is present. Observations can generate both **metrics** and **traces** via installed handlers.

Create a component to observe an operation:

~~~java
package com.example.shop.observability;

import java.util.function.Supplier;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Component;

@Component
public class ModuleOperationObserver {

    private final ObservationRegistry registry;

    public ModuleOperationObserver(ObservationRegistry registry) {
        this.registry = registry;
    }

    public <T> T observe(
            ModuleTag module,
            OperationTag operation,
            Supplier<T> action) {

        return Observation.createNotStarted(
                "app.module.operation", registry)
            .contextualName(module.identifier() + " " + operation.value())
            .lowCardinalityKeyValue(
                "module.identifier", module.identifier())
            .lowCardinalityKeyValue(
                "operation", operation.value())
            .observe(action);
    }
}
~~~

Apply in a service:

~~~java
@Service
public class OrderApplicationService {

    private final ModuleOperationObserver observer;
    private final OrderRepository repository;

    public OrderApplicationService(
            ModuleOperationObserver observer,
            OrderRepository repository) {
        this.observer = observer;
        this.repository = repository;
    }

    public OrderReceipt submit(OrderDraft draft) {
        return observer.observe(
            ModuleTag.ORDERS,
            OperationTag.SUBMIT_ORDER,
            () -> repository.saveOrder(draft));
    }
}
~~~

In the example above, `OrderRepository`, `OrderDraft`, and `OrderReceipt` are domain types to be defined by the application. The service class also needs imports for `org.springframework.stereotype.Service` and the created domain/module types.

**Observation result:** the metric named `app.module.operation` receives `module.identifier=orders`, `operation=submit_order`; if tracing is enabled, the corresponding span also carries these attributes. Calling `observe(...)` manages the start/scope/stop lifecycle and records errors if `action` throws an exception per Micrometer Observation behavior.

**Limitation:** the measurement wraps only the `repository.saveOrder` lambda passed to `action`. If the transaction commits after `submit` returns via a `@Transactional` interceptor, an Observation inside the method finishes **before the commit completes**. Do not name this metric `order_commit_duration` unless you are actually measuring the transaction boundary.

### Why Choose Observation Instead of Creating Timers in Every Service?

Observation lets you reuse the same metadata across metrics and tracing. When trace-only detail is needed, you attach separate **high-cardinality values** without increasing metric series. Meanwhile, `MeterRegistry`/`Counter` remains appropriate for simple counts such as listener retry attempts.

If Spring Modulith already creates a module-entry span automatically, this custom Observation may appear **nested inside the automatic span**. Inspect traces before creating redundant spans with identical meaning.

## 8. Tag Event Publications and Listeners

Consider an event in the `orders` module's public API:

~~~java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID eventId, UUID orderId) {
}
~~~

A listener in `shipping` handles the event and may be run asynchronously post-commit by Spring Modulith:

~~~java
package com.example.shop.shipping;

import com.example.shop.orders.OrderPlaced;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class OrderPlacedListener {

    private final ShipmentService shipmentService;
    private final ObservationRegistry observations;

    public OrderPlacedListener(
            ShipmentService shipmentService,
            ObservationRegistry observations) {
        this.shipmentService = shipmentService;
        this.observations = observations;
    }

    @ApplicationModuleListener
    public void on(OrderPlaced event) {
        Observation.createNotStarted(
                "app.event.listener", observations)
            .lowCardinalityKeyValue(
                "module.identifier", "shipping")
            .lowCardinalityKeyValue(
                "module.event.type", "OrderPlaced")
            .highCardinalityKeyValue(
                "event.id", event.eventId().toString())
            .observe(() ->
                shipmentService.createShipment(
                    event.orderId(), event.eventId()));
    }
}
~~~

`ShipmentService` is a hypothetical business service. Depending on your Spring Modulith version, `@ApplicationModuleListener` is an annotation supporting post-commit, asynchronous, separate-transaction execution; verify exact semantics against your chosen release train.

**Three points to note:**

1. `module.identifier` and `module.event.type` have fixed value sets, making them suitable as **metric labels**.
2. `event.id` varies per event and is declared **high-cardinality**. With default Micrometer Observation handlers, high-cardinality key-values go into traces and **not into meter tags**. Store `eventId` in spans/logs only when data policy permits.
3. The listener span measures **code inside the callback**; it does not guarantee the registry marked the event publication completed or that the callback's transaction committed.

If the listener fails, do not catch and swallow the exception: completion management could treat the execution as successful. Let the exception propagate per listener contract, and design for idempotency since retries may invoke processing again.

### 8.1. Distinguish `published`, `consumed`, and `completed`

| Milestone | Who Records It? | Which Metric Makes Sense? |
| --- | --- | --- |
| Publisher calls `publishEvent` | `orders` module / event infrastructure | Publication counter |
| Publishing transaction commits | Transaction manager | Commit success/failure as needed; do not equate with publication |
| Listener starts | `shipping` module | Listener attempts |
| Listener throws exception | `shipping` module | Failure attempts |
| Listener finishes processing | `shipping` module | Processing duration, success attempts |
| Registry marks completed | Event publication registry | Outstanding/completed publications per implementation semantics |

You cannot conclude "all events completed" simply because the publication metric increased. For failure queues, inspect the registry, storage post-conditions, or committed business state. Never emit `outcome=success` for a publication before the listener has run.

## 9. Use Counters with a Fixed Outcome Tag

If you want to count listener successes and failures explicitly, you can inject `MeterRegistry`:

~~~java
package com.example.shop.observability;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class ListenerAttemptMetrics {

    private final Counter shippingSucceeded;
    private final Counter shippingFailed;

    public ListenerAttemptMetrics(MeterRegistry registry) {
        shippingSucceeded =
            Counter.builder("app.event.listener.attempts")
                .tag("module.identifier", "shipping")
                .tag("module.event.type", "OrderPlaced")
                .tag("outcome", "success")
                .register(registry);

        shippingFailed =
            Counter.builder("app.event.listener.attempts")
                .tag("module.identifier", "shipping")
                .tag("module.event.type", "OrderPlaced")
                .tag("outcome", "failure")
                .register(registry);
    }

    public void success() {
        shippingSucceeded.increment();
    }

    public void failure() {
        shippingFailed.increment();
    }
}
~~~

When a listener succeeds, call `success()`; in the exception-handling branch, call `failure()` and **rethrow**. If you want to count started executions rather than finished ones, use a separate counter or `outcome=started` and define the counting rule clearly.

Why pre-register the Counters in the constructor? Each Counter has a **stable tag set** and never registers new meters per `eventId`. If every request called `Counter.builder(...).tag("eventId", event.eventId())`, series counts would grow linearly with traffic.

If Observation on `app.event.listener` is already configured to emit timer/error metrics, you may not need an extra `attempts` counter when dashboards can query the timer's count. Create a separate Counter only when it adds clear semantics (e.g., distinguishing rejected vs. failed, or counting listener attempts), and avoid mixing two overlapping sources.

## 10. Outcome or Error on Metrics?

Micrometer's `DefaultMeterObservationHandler` typically adds an `error` tag to timers based on recorded exceptions, with `none` indicating no error.

In business design, operations may also be **rejected by business rules without throwing an exception**, such as rejecting due to insufficient stock. In that case, `error=none` and `outcome=rejected` are both accurate from two different perspectives.

Suggested convention:

| State | `outcome` | `error` / exception | Meaning |
| --- | --- | --- | --- |
| Normal completion | `success` | `none` | Business success |
| Rejected by rule, no exception | `rejected` | `none` | Valid input, business rule declined |
| Exception during processing | `failure` | By exception class | Execution error |

Never put raw exception messages into `outcome`. If finer error categorization is needed, use only a **bounded error code** like `reason=insufficient_stock`, while accounting for the new label combinations introduced.

Different handlers/metrics treat tags differently over the Observation lifecycle: Timers aggregated at `stop` typically see final low-cardinality values, whereas **long-task timers initialized at `start` only receive tags already set at start time**. Therefore, set fixed module/operation tags as soon as you create the Observation; do not rely on tags added after `start` appearing on every meter type.

## 11. Propagate Context Across Asynchronous Listeners

With `@ApplicationModuleListener`, the request thread and listener thread can differ. Active tracing context lives in a thread-local or equivalent holder; without propagation, the listener may appear in a separate trace from the publisher.

On Spring Framework versions supporting `ContextPropagatingTaskDecorator` (typically 6.1+), configure the executor:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
class ModuleEventExecutorConfiguration {

    @Bean(name = "taskExecutor")
    ThreadPoolTaskExecutor taskExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("module-event-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
~~~

Verify the **exact executor** Spring uses to dispatch listeners; applications with `AsyncConfigurer` or multiple executors may need different wiring. The task decorator captures context **at task submission time**: it does not resurrect a span that already ended before post-commit submission.

Therefore:
- **Per-module metrics** remain accurate even if a listener starts a new trace.
- **`eventId`** should be carried in events/logs to correlate traces across restarts or retries.
- **`SecurityContext` and transactions** are not propagated across worker threads by default; listeners must enforce their own security and transaction boundaries.
- **Never turn `traceId` into a low-cardinality tag** to stitch spans together: doing so breaks the metric backend.

## 12. Lock Down Tag Bounds by Design

Several safeguards help prevent cardinality drift:

### 12.1. Enforce an Allowlist Before Tagging

Every `module.identifier` in custom metrics should come from an approved enum/catalog or identifiers discovered by Spring Modulith. If a value must be mapped from an external string, return only a known code or `other`:

~~~java
public final class ModuleLabelNormalizer {
    private ModuleLabelNormalizer() {}

    public static String normalize(String externalValue) {
        return switch (externalValue) {
            case "orders" -> "orders";
            case "inventory" -> "inventory";
            case "shipping" -> "shipping";
            default -> "other";
        };
    }
}
~~~

The purpose of `other` is to stop unexpected values from spawning new series. Do not abuse `other` as a dumping ground for real modules; if an internal code hits the default branch, log/alert and add the module through your normal process. If the input can be null, handle null explicitly before the `switch` to avoid a `NullPointerException`.

### 12.2. Use `MeterFilter` as a Guardrail

Micrometer supports `MeterFilter.maximumAllowableTags` to cap the number of tag values created for a metric:

~~~java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MetricsCardinalityGuard {

    @Bean
    MeterFilter moduleTagLimit() {
        return MeterFilter.maximumAllowableTags(
            "app.module.operation",
            "module.identifier",
            16,
            MeterFilter.deny());
    }
}
~~~

This limit protects metrics whose names start with `app.module.operation`, permitting at most 16 distinct values for the chosen tag before denying new meters. This is a **last-resort guardrail**, not a replacement for an allowlist. When meters are denied, data may go missing; detect denials in diagnostics/tests rather than silently treating them as zero traffic.

Beyond values on **a single tag**, total series depend on the product across all label dimensions and meters. Bounding `module.identifier` alone will not help if `operation` or `error.reason` still has thousands of values.

### 12.3. Put Deployment Metadata in the Right Place

`service.name`, `environment`, `cluster`, and `version` are usually managed as **resource metadata** or common tags when needed for querying. These values are bounded over time, whereas `pod.uid`, `container.id`, or `build.sha` grow on every rollout. Put them on metric labels only after evaluating series counts and retention.

For dashboards comparing modules across environments, a finite `environment` tag (`dev`, `staging`, `prod`) is helpful. For instance-level metrics, remember that Prometheus can attach `job` and `instance` from scrape metadata even when application code adds neither label.

## 13. Inspect Tags via Actuator and Prometheus

Before building dashboards, inspect the running application's real endpoints:

~~~bash
curl -s http://localhost:8080/actuator/metrics
curl -s http://localhost:8080/actuator/metrics/app.module.operation
curl -s http://localhost:8080/actuator/prometheus
~~~

These endpoints only work if the app has Actuator, the matching registry, exposure enabled, and traffic. Custom metrics may appear only after the first instrumented execution.

A payload from `/actuator/metrics/app.module.operation` conceptually looks like:

~~~json
{
  "name": "app.module.operation",
  "measurements": [
    {"statistic": "COUNT", "value": 17.0},
    {"statistic": "TOTAL_TIME", "value": 0.42}
  ],
  "availableTags": [
    {"tag": "module.identifier", "values": ["orders", "inventory"]},
    {"tag": "operation", "values": ["submit_order", "reserve_stock"]}
  ]
}
~~~

This example only illustrates the format: exact values and measurement lists depend on active meters/handlers. `availableTags` lists **observed values**, not a guarantee that every tag combination has received traffic.

### 13.1. PromQL Starter Queries

When Micrometer exports the timer `app.module.operation` to Prometheus, the metric name is **typically** normalized to `app_module_operation_seconds_count` and label `module.identifier` to `module_identifier`. Before using queries, verify exact names on the Prometheus endpoint.

Operations per second by module:

~~~promql
sum by (module_identifier) (
  rate(app_module_operation_seconds_count[5m])
)
~~~

Average latency by module over the same window:

~~~promql
sum by (module_identifier) (
  rate(app_module_operation_seconds_sum[5m])
)
/
sum by (module_identifier) (
  rate(app_module_operation_seconds_count[5m])
)
~~~

Failed listener attempts by module, based on the Counter added earlier:

~~~promql
sum by (module_identifier) (
  rate(app_event_listener_attempts_total{outcome="failure"}[5m])
)
~~~

If charts span multiple applications, filter by `job`, `service_name`, `application`, or the appropriate resource label to avoid mixing unrelated services. With histograms/quantiles, bucket counts multiply cardinality; do not enable histograms on every metric without an explicit SLO need.

### 13.2. What a Per-Module Dashboard Should Display

| Panel | Group By | Question |
| --- | --- | --- |
| Operation throughput | `module.identifier`, `operation` | Which module is handling load? |
| Duration / latency | `module.identifier` | Which module is slow? |
| Listener failure rate | `module.identifier`, `module.event.type` | Which event is failing most? |
| Published events | `module.identifier`, `module.event.type` | Which module is emitting events? |
| Outstanding publications | Module/listener per registry | Which module has unfinished work? |
| Module dependency graph | Application module structure | Which module depends on which? |

**Never display an Order ID as a time series.** To investigate a specific order, operators pivot from the overview dashboard to logs/traces using `eventId`, `orderId`, or `traceId` stored under access controls.

## 14. Test Cardinality and Label Consistency

A good observability convention needs automated tests. Beyond `ApplicationModules.verify()`, assert that custom metrics never receive high-cardinality tags.

Integration test example using Spring Boot's real `MeterRegistry`:

~~~java
import java.util.Set;
import java.util.stream.Collectors;

import io.micrometer.core.instrument.MeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class ModuleTagMetricsTests {

    @Autowired ModuleOperationObserver observer;
    @Autowired MeterRegistry meterRegistry;

    @Test
    void operationMetricsUseOnlyKnownModuleLabels() {
        observer.observe(
            ModuleTag.ORDERS,
            OperationTag.SUBMIT_ORDER,
            () -> "ok");

        observer.observe(
            ModuleTag.INVENTORY,
            OperationTag.RESERVE_STOCK,
            () -> "ok");

        var meters = meterRegistry.getMeters().stream()
            .filter(m -> m.getId().getName()
                .equals("app.module.operation"))
            .toList();

        assertThat(meters).isNotEmpty();

        Set<String> modules = meters.stream()
            .map(m -> m.getId().getTag("module.identifier"))
            .collect(Collectors.toSet());

        assertThat(modules)
            .containsOnly("orders", "inventory");

        assertThat(meters)
            .allSatisfy(m ->
                assertThat(m.getId().getTag("event.id")).isNull());
    }
}
~~~

**Test precondition:** the test environment must include an Observation handler that emits metrics to `MeterRegistry`; Spring Boot with Actuator typically auto-configures this. In a plain Java unit test that merely calls `ObservationRegistry.create()` **without registering a handler**, no meters will exist to assert.

The test above proves only the allowed module tags appear on the measurement and `event.id` is not used as a meter tag. In larger apps, isolate `MeterRegistry` so meters from earlier tests do not pollute assertions; a simple approach is unit-testing the component with a dedicated `SimpleMeterRegistry` and registered `DefaultMeterObservationHandler`.

### 14.1. Cardinality Bound Tests Should Check More Than One Value

A thorough test suite should also:

1. Execute multiple requests with distinct `orderId`s and confirm **the count of metric tag combinations does not grow with order count**.
2. Verify `module.identifier` always belongs to the allowlist.
3. Verify operation names come from a fixed enum/catalog, never raw URLs.
4. Simulate listener errors and confirm outcome/error labels stay bounded while failure metrics increment.
5. Compare module labels against the module list discovered by Spring Modulith in `ApplicationModules`.
6. Verify dashboards/queries after a controlled module rename in a release.

## 15. When Are High-Cardinality Tags Needed?

High-cardinality data is not useless. `eventId`, `orderId`, and `traceId` are vital when investigating a specific request; the distinction lies in **storage destination** and **query patterns**.

Micrometer Observation separates them:

~~~java
Observation.createNotStarted("app.event.listener", registry)
    .lowCardinalityKeyValue("module.identifier", "shipping")
    .lowCardinalityKeyValue("module.event.type", "OrderPlaced")
    .highCardinalityKeyValue("event.id", eventId.toString())
    .observe(this::handleEvent);
~~~

With standard handlers, low-cardinality values go into metrics and traces; high-cardinality values can go into **traces** without entering metric tags. In production, verify security policies, sampling, exporters, and attribute limits; avoid putting personal data or secrets into spans.

Logs should also be structured:

~~~text
traceId=8f12... module=orders eventType=OrderPlaced eventId=E-173 stage=published
traceId=2a51... module=shipping eventType=OrderPlaced eventId=E-173 stage=listener-start
traceId=2a51... module=shipping eventType=OrderPlaced eventId=E-173 stage=listener-completed
~~~

This is illustrative: two different `traceId`s **do not mean the event was lost**. When a listener runs post-commit, on another thread, or retries after restart, trace context may split. `eventId` connects the execution stages.

## 16. Common Mistakes

### 16.1. Putting Business IDs into Low-Cardinality Tags

**Wrong:**

~~~java
Counter.builder("orders.created")
    .tag("module.identifier", "orders")
    .tag("order.id", orderId.toString())
    .register(registry)
    .increment();
~~~

Every distinct `order.id` creates a new meter/time series.

**Right:** use `module.identifier=orders`, `operation=submit_order`, and record `orderId` in structured logs/span attributes where appropriate. If you need breakdowns by order type, use a small set of predefined categories, never individual order IDs.

### 16.2. Using Full Class/Method Names Carelessly as Labels

`com.example.shop.orders.internal.OrderRepositoryImpl.saveOrder` can change during refactors and generate many combinations. When you need method visibility in **traces**, rely on span/`module.method` tags provided by instrumentation. Do not dump every stack frame or dynamic proxy class name into metric tags.

### 16.3. Tagging from Unvalidated Request Headers

An `X-Module` or `X-Tenant` sent by a client is not an authoritative source for real module identity. Such values can be unbounded and spoofed. Module labels must be determined by **code/module boundaries**, not client requests.

### 16.4. Tagging with Timestamps or Deployment IDs

A tag like `build.sha` changes on every deploy; while some platforms use it in resource metadata, do not attach it indiscriminately to all business metrics. Historical labels and growing series across rollouts can overwhelm backend capacity.

### 16.5. Counting Publications Instead of Completions

`module.events.published` only observes **publication**. With asynchronous `@ApplicationModuleListener`s, actual completion must be verified via post-conditions, the event publication registry, and listener logs/traces.

### 16.6. Adding Custom Metrics That Duplicate Built-In Metrics

If Spring Modulith already provides a publication metric by module/event type, reuse it. When measuring listener failures or processing duration, give the metric a **distinct definition** and explicitly state what it counts (attempts vs. unique events vs. completed publications).

### 16.7. Capping Only One Tag

Capping module names at 16 values while allowing thousands of `operation` or `error.reason` values still causes cardinality explosion. Series budgets must be evaluated across **all label dimensions combined**.

## 17. Integrated Hands-On Scenario

An application is divided into `orders`, `inventory`, and `shipping`. When a customer places an order:

1. `orders` records the order and publishes `OrderPlaced`.
2. `inventory` consumes the event or is called via a published API to reserve stock.
3. `shipping` runs once business conditions are satisfied.
4. Actuator/metrics and the trace backend record activity; `eventId` links execution stages.

### Exercise A — Tag Design

Design a catalog table for `module.identifier`, `operation`, `module.event.type`, and `outcome`. Estimate series count from the product of value counts and explain the impact of histogram buckets and instance counts. Source module values from code/module graph.

### Exercise B — Operation Instrumentation

Use `ModuleOperationObserver` to measure one operation in each module. Send requests with 100 different `orderId`s, then inspect `/actuator/metrics/app.module.operation`. Prove that module tags do not create a new series per `orderId`.

### Exercise C — Event Listener Measurement

Create a listener using `@ApplicationModuleListener`. Record `module.identifier=shipping`, `module.event.type=OrderPlaced`, and bounded success/failure metrics. Put `eventId` in controlled structured logs/high-cardinality span attributes. Trigger one failure, retry, and check event completion via the registry or business post-conditions.

### Exercise D — Module Graph and Dashboards

Generate the module graph, run `ApplicationModules.verify()`, and build dashboards for throughput and failure rate grouped by module. Compare modules appearing on the dashboard against the graph catalog. Rename one module in a test branch and propose migration steps for historical labels.

### Exercise E — Context Propagation

Make the listener run asynchronously; inspect the publisher and listener `traceId`s before and after configuring propagation on the right executor. Explain why module metrics still group accurately by module even when the two spans belong to different traces.

### Completion Criteria

- [ ] A bounded catalog of module identifiers and operations exists, aligned with the module graph.
- [ ] Per-module metrics use approved low-cardinality keys.
- [ ] `eventId`/`orderId`/`traceId` do not appear in metric labels.
- [ ] Event publication and listener observations have clear, non-overlapping counting definitions.
- [ ] Actuator/Prometheus output confirms stable tag sets and series counts across multiple requests.
- [ ] Dashboards query throughput, duration, and failures by module.
- [ ] When async traces split, logs/spans retain appropriate correlation IDs for investigation.
- [ ] Errors/retries and event completion post-conditions have been tested.
- [ ] Label names and version/module changes are documented in operational runbooks.

## 18. References

- [Spring Modulith – Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Modulith Actuator, module interaction spans, and event publication metrics.
- [Micrometer Observation – Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): low/high-cardinality key-values and the Observation API.
- [Micrometer Observation – Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): how `ObservationHandler` creates metrics and which tags are used.
- [Micrometer – High Cardinality Tags Detector](https://docs.micrometer.io/micrometer/reference/concepts/high-cardinality-tags-detector.html): detecting and limiting cardinality explosion.
- [Micrometer Tracing – Configuring with Observation](https://docs.micrometer.io/tracing/reference/configuring.html): relationship between Observations and traces/spans.

**Expected outcome:** Learners know which **module and work type** every metric represents, keep label counts bounded as load grows, and use traces/logs to investigate individual events. This design turns Spring Modulith's module graph into a stable reference frame for Actuator, event metrics, tracing, and operating Spring Boot applications.
