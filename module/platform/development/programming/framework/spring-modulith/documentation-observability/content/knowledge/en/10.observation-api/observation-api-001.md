# Micrometer Observation in Spring Modulith

## 1. How Does Observation Connect Modular Architecture with Runtime Telemetry?

Spring Modulith helps organize a Spring Boot application into **application modules** with clear APIs and dependency boundaries. For example, the `ordering` module creates orders, the `payment` module handles payments, and `notification` reacts to order completion events. When inspecting the source code, we can determine that `ordering` depends on the API of `payment`. However, when the system is running, operators also need to know whether a request actually went through `payment`, how long processing took at the module entry point, and which invocations failed.

**Micrometer Observation** is a unified mechanism for recording an execution region. `ObservationHandler` instances attached to an `ObservationRegistry` can turn an observation into metrics, traces/spans, or other observability signals. Spring Modulith uses this mechanism to instrument calls entering an application module's API. As a result, the static module graph can be correlated with interactions recorded at runtime.

This lesson belongs to the **Observation API** chapter of the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` module. The scope covers Spring Modulith, Spring Boot Actuator, event metrics, tracing, and context propagation in order to **document module boundaries and observe behavior across boundaries**. Observation is one part of that picture and does not replace architectural testing or a tracing backend on its own.

After this lesson, you will understand:

1. The differences between `Observation`, `ObservationRegistry`, `Observation.Context`, `ObservationHandler`, and `ObservationConvention`.
2. When Spring Modulith automatically creates a **module-entry observation** and what data is attached to it.
3. How to enable observability using the corresponding dependencies, metrics registry, and tracing exporter.
4. How to record an additional business observation in Java when measuring a processing step inside a module.
5. How to customize the convention of a module-entry observation and choose tags with appropriate cardinality.
6. How to handle broken traces when application events or `@Async` switch to another thread.
7. How to verify results and distinguish between observations, event counters, the Actuator graph, and the Event Publication Registry.

## 2. Five Core Components of Micrometer Observation

Micrometer defines an instrumentation API that can integrate with multiple observability systems. A single observation does not automatically guarantee metrics and spans on a dashboard: the outcome also depends on the **handlers and exporters** that are actually configured.

| Component | Purpose | Example in an Application |
| --- | --- | --- |
| `Observation` | Represents an operation with a lifecycle of start, stop, errors, and attached events. | An entry call into the `PaymentService.authorize()` API. |
| `ObservationRegistry` | Manages configuration, handlers, predicates, filters, and contexts to process observations. | The registry auto-configured by Spring Boot and injected into beans. |
| `Observation.Context` | Holds metadata for an observation, including key/values and information needed for instrumentation. | `ModulithContext` containing the observed module and method invocation. |
| `ObservationHandler` | Receives observation lifecycle notifications to emit results. | Metrics handler records a timer; tracing handler creates and finishes a span. |
| `ObservationConvention` | Defines the name, contextual name, and key/values attached to an observation type. | `ModulithObservationConvention` for module-entry observations. |

### 2.1. Lifecycle of an Observation

Typically, instrumentation performs the following steps:

~~~mermaid
flowchart LR
    A["Create Observation"]
    B["Start"]
    C["Open Scope"]
    D["Execute business logic"]
    E["Record error/event if any"]
    F["Close Scope"]
    G["Stop"]
    H["Handlers emit metrics/traces"]
    A --> B --> C --> D --> E --> F --> G --> H
~~~

- **Start/Stop** marks the lifecycle so handlers can measure duration and finalize the operation.
- **Scope** makes the current observation available in the thread context so a child observation can be linked to its parent when created within the scope.
- **Error** records failures within the observed operation. An error caught and handled internally may need to be reported explicitly if the instrumentation does not see the exception.
- **Event** on an observation is an internal signal within the measured region; it **does not mean** Spring's `ApplicationEventPublisher` published a domain event.

Micrometer provides the shorthand `observe(...)` method to automatically manage start, scope, error, and stop for the wrapped code block. When you manually manage `start()` and `openScope()`, you must close the scope and call `stop()` even if an exception occurs.

### 2.2. Observation Name and Contextual Name

Two properties must be distinguished:

- **Observation name** is typically a stable name such as `payment.authorize`. This name usually becomes the meter name or observation group used by handlers.
- **Contextual name** can be a more human-readable name for a span, such as "authorize payment"; it describes the operation taking place.

Do not generate dynamic observation names per order ID or request ID. If every request creates a new name, the metrics backend can suffer from series explosion and become difficult to compare.

### 2.3. Low Cardinality and High Cardinality

Micrometer classifies metadata by the number of possible values that may appear:

| Key/Value Type | Example | Consequence |
| --- | --- | --- |
| **Low cardinality** | `payment.method=card/bank_transfer`, `module.identifier=payment`. | Has a relatively small number of values; usually included in metric tags and may appear on spans. |
| **High cardinality** | `order.id`, `transaction.id`, `request.id`. | The number of values can be very large; not included in metric tags, may appear on traces if supported by the handler/exporter and permitted by data policy. |

Calling `highCardinalityKeyValue(...)` does not automatically protect the data. Spans may be sent to external observability systems, so you still must review privacy, retention periods, and internal policies before recording IDs or sensitive business data.

## 3. How Does Spring Modulith Instrument Module Entry?

Spring Modulith identifies application modules from source code structure and module configuration. When observability is enabled, **Spring components belonging to an application module's API** are decorated with an interceptor/aspect to create observations for calls entering the module. In the modern API line, related concepts include:

- `ModulithObservations.MODULE_ENTRY`: the observation type for entering an application module.
- `ModulithContext`: the dedicated context containing the observed module, method invocation, and application environment.
- `ModulithObservationConvention`: the interface for selecting the name and metadata of a module-entry observation.
- `ModuleEntryInterceptor` and internal supporting components: create observations when calls pass through the instrumentation point.

**Understanding instrumentation scope is essential.** Not every Java method, private helper, self-invocation within a bean, or non-Spring-managed object automatically produces a module-entry span. Only entry points actually within instrumentation scope and invoked through the appropriate Spring mechanism produce observations.

### 3.1. Example of Two Modules with a Cross-Boundary Call

Suppose the root package is `com.example.shop`:

~~~text
com.example.shop
├── ShopApplication.java
├── ordering
│   ├── OrderService.java
│   └── OrderPlaced.java
└── payment
    ├── PaymentService.java
    └── internal
        └── PaymentGatewayAdapter.java
~~~

`OrderService` calls the public API `PaymentService`. Spring Modulith can recognize the dependency relationship `ordering → payment`, while observability can create an observation when the call enters the `payment` API.

~~~mermaid
sequenceDiagram
    actor C as Client
    participant H as HTTP Controller
    participant O as ordering / OrderService
    participant P as payment / PaymentService
    C->>H: POST /orders
    H->>O: createOrder(...)
    O->>P: authorize(...)
    P-->>O: payment result
    O-->>H: order
    H-->>C: HTTP response
    Note over O,P: Module-entry observations may appear at the instrumented module API
~~~

Minimal Java example illustrating the API entry point:

~~~java
package com.example.shop.payment;

import java.math.BigDecimal;
import org.springframework.stereotype.Service;

@Service
public class PaymentService {

    public boolean authorize(String orderId, BigDecimal amount) {
        // Illustrative logic. Real applications require a gateway and proper error handling.
        return amount.signum() > 0;
    }
}
~~~

~~~java
package com.example.shop.ordering;

import java.math.BigDecimal;
import com.example.shop.payment.PaymentService;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final PaymentService paymentService;

    public OrderService(PaymentService paymentService) {
        this.paymentService = paymentService;
    }

    public boolean placeOrder(String orderId, BigDecimal amount) {
        return paymentService.authorize(orderId, amount);
    }
}
~~~

This is an educational example of how a public Spring bean is called by another module across a boundary. Placing code in the properly structured module API and enabling instrumentation are necessary conditions; **you cannot claim a span will appear simply by looking at the two classes above**.

### 3.2. Module-Entry Span Tags

Spring Modulith documentation publishes the following tags for a **module-entry span**:

| Tag | Meaning | Illustrative Example |
| --- | --- | --- |
| `module.identifier` | Technical identifier of the module. | `payment` |
| `module.name` | Display name of the module. | `Payment` |
| `module.method` | Method at the module entry point. | `authorize` |
| `module.invocation-type` | Type of invocation entering the module. | `bean` or `event listener` |

From a trace, operators can look for module-entry spans to determine which API points a request passed through and how long each took. The values in the table are examples; exact span names, specific method names, and how the backend represents attributes must be verified from actual telemetry.

### 3.3. Relationship with the Module Graph

Two data sources have different meanings:

| Source | Interpretation |
| --- | --- |
| `/actuator/modulith` | Module `ordering` **has a dependency relationship** with `payment` based on recognized source code. |
| Module-entry observation/span | A runtime execution **passed through an instrumented entry point** of `payment`. |
| `ApplicationModules.verify()` | Whether source code dependencies violate architectural rules checked by Spring Modulith. |

It is completely valid for the graph to have an edge while a trace has no span: the request may have taken another branch, the call may not have been instrumented, or the span may have been dropped by sampling. Do not treat traces as a check for all static dependencies.

## 4. Enabling Micrometer Observation in a Spring Boot Project

### 4.1. Declaring Spring Modulith Observability

For compatible **Spring Boot 4.x and Spring Modulith 2.x** projects, if you want both the Actuator module endpoint and instrumentation, use the Insight Starter:

~~~kotlin
dependencies {
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight")
}
~~~

The Gradle Kotlin DSL example assumes the Spring Modulith version is managed via an appropriate BOM/plugin. The Insight Starter pulls in Spring Modulith Actuator, observability, and Spring Boot Actuator support.

If you only need instrumentation rather than structural endpoints:

~~~kotlin
dependencies {
    runtimeOnly("org.springframework.modulith:spring-modulith-observability-core")
}
~~~

For Spring Modulith **1.x**, artifact names and dependency relationships may differ; for example, the 1.4 documentation line uses `spring-modulith-observability`. Always choose according to the exact Spring Modulith and Spring Boot generation you are running—do not mix configurations arbitrarily across two generations.

When writing code that references Spring Modulith API classes such as `ModulithObservationConvention`, add the API artifact at **compile scope**:

~~~kotlin
dependencies {
    implementation("org.springframework.modulith:spring-modulith-observability-api")
}
~~~

You do not need to add the API artifact to compile scope if you only want automatic instrumentation through the starter and do not import its classes in your source code.

### 4.2. Metrics Registry and Tracer/Exporter

Observation is an API; to view results you need appropriate export paths:

| Goal | Additional Component |
| --- | --- |
| View metrics via Actuator | `MeterRegistry`, metrics observation handler, and `/actuator/metrics` exposed/accessible. |
| Export metrics for Prometheus | `micrometer-registry-prometheus` and `/actuator/prometheus`. |
| Collect traces | Micrometer Tracing bridge, tracer, and exporter to a backend such as Zipkin/Tempo via OpenTelemetry or Brave. |
| Find a span in a UI | A running tracing backend receiving data from the exporter. |

Example for **Spring Boot 4.x** using OpenTelemetry/OTLP:

~~~kotlin
dependencies {
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight")
    implementation("org.springframework.boot:spring-boot-starter-opentelemetry")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
~~~

Collector addresses and exporter properties must be configured according to your actual OTLP environment and Spring Boot version. For Spring Boot 3.x, use the Micrometer Tracing bridge and exporter documented for Boot 3.x rather than copying the Boot 4.x starter set verbatim.

### 4.3. Test Configuration

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus,modulith"
  tracing:
    sampling:
      probability: 1.0
~~~

This configuration is intended to make **observation easier in a dev environment**. `sampling.probability: 1.0` requests sampling of all traces; in production, choose a rate based on traffic volume and cost. `prometheus` only works when the corresponding registry is present. The `modulith` endpoint returns the module structure and **does not return a list of traces**.

The Actuator port may differ from the application port, and `management.endpoints.web.base-path` can change `/actuator`. Administrative endpoints must be protected with access control, security, and network policies.

## 5. Creating a Custom Business Observation with `ObservationRegistry`

Spring Modulith creates observations at module boundaries, but sometimes you want to observe **a step inside a module**, such as the duration of a payment gateway call. In that case, use the Micrometer Observation API directly.

Suppose the `payment` module has an application interface `PaymentGateway` with a `capture(String orderId)` method; example bean:

~~~java
package com.example.shop.payment.internal;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class PaymentCaptureService {

    private final ObservationRegistry observationRegistry;
    private final PaymentGateway paymentGateway;

    public PaymentCaptureService(
            ObservationRegistry observationRegistry,
            PaymentGateway paymentGateway) {
        this.observationRegistry = observationRegistry;
        this.paymentGateway = paymentGateway;
    }

    public void capture(String orderId, String channel) {
        Observation.createNotStarted("payment.capture", observationRegistry)
            .contextualName("capture payment")
            .lowCardinalityKeyValue("payment.channel", channel)
            .observe(() -> paymentGateway.capture(orderId));
    }
}
~~~

`PaymentGateway` is an example interface that needs its own implementation. In a real application, `channel` should be normalized to a finite set of values (`web`, `mobile`, `pos`), rather than accepting arbitrary unvalidated user strings.

Meaning of each part:

- `ObservationRegistry` is provided by Spring Boot when observability is configured; you should **inject** the existing registry to use handlers consistently.
- `createNotStarted("payment.capture", ...)` declares a stable observation name.
- `contextualName("capture payment")` sets a readable name for the span.
- `lowCardinalityKeyValue(...)` groups by channel with a bounded set of values, usable in metrics.
- `observe(...)` wraps the processing block to start, open scope, record thrown exceptions, close scope, and stop.

When `capture(...)` runs inside an active module-entry observation, the new observation **can become a child span** in the same trace if a tracing handler is configured and context is preserved. This is a way to add detail about the gateway step **inside** the module; it is not a replacement for the boundary instrumentation provided by Spring Modulith.

### 5.1. Adding High-Cardinality Metadata Only When Truly Needed

If you need to investigate a specific order, you can attach an **approved correlation identifier** to the observation:

~~~java
Observation.createNotStarted("payment.capture", observationRegistry)
    .lowCardinalityKeyValue("payment.channel", channel)
    .highCardinalityKeyValue("order.id", orderId)
    .observe(() -> paymentGateway.capture(orderId));
~~~

`highCardinalityKeyValue(...)` does not turn `order.id` into a metric tag when using the standard metrics handler. However, traces can carry this value to the backend, so only record it when permitted by your data policy. Avoid emails, phone numbers, personal identifiers, or sensitive payment details.

### 5.2. When Should You Not Instrument Manually?

If a method is already instrumented by Spring Modulith at the module API, creating an additional observation wrapping **the exact same entire method** can result in two overlapping measurement regions. Only add a manual observation when it describes **a distinct business or I/O step** such as `payment.capture`, `invoice.render`, or `shipping.reserve`.

Maintain consistent naming across development teams so dashboards and traces do not turn into thousands of near-duplicate names.

## 6. `ModulithContext` and `ModulithObservationConvention`

### 6.1. What Information Does `ModulithContext` Contain?

Spring Modulith provides a dedicated context for module entry:

~~~java
org.springframework.modulith.observability.ModulithContext
~~~

According to the Java API, `ModulithContext` extends `Observation.Context` and is created from:

- `ObservedModule`: the module being observed.
- `MethodInvocation`: the Java call captured by the interceptor.
- `Environment`: the application configuration environment.

The context exposes methods such as `getModule()`, `getInvocation()`, `getApplicationName()`, `getLowCardinalityValues()`, `getHighCardinalityValues()`, and `getContextualName()`. These values allow a convention to decide observation labels and names based on the application module structure.

Do not instantiate `ModulithContext` yourself in business code to "simulate" a module entry. It is supported as an **instrumentation context**, created by Spring Modulith at the appropriate interceptor point.

### 6.2. What Is `ModulithObservationConvention` Used For?

`ModulithObservationConvention` is an interface extending `ObservationConvention<ModulithContext>`. It provides methods such as:

| Method | Purpose |
| --- | --- |
| `supportsContext(Observation.Context)` | Determines whether the convention applies to the current context. |
| `getName()` | Stable observation name. |
| `getContextualName(ModulithContext)` | Human-readable name for the span/operation. |
| `getLowCardinalityKeyValues(ModulithContext)` | Key/values with a finite set of values, suitable for metrics. |
| `getHighCardinalityKeyValues(ModulithContext)` | Metadata that may have many values, better suited for controlled tracing. |

Available since Spring Modulith 1.4, this interface is public; in the 2.2 line, its methods have default implementations based on `ModulithContext`. You can register a bean to customize the convention for module-entry observations.

### 6.3. Example of Adding a Low-Cardinality Tag

Suppose every instance of an application belongs to the `shop` deployment group. You can add the `product.area=shop` label while preserving default labels:

~~~java
package com.example.shop;

import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithContext;
import org.springframework.modulith.observability.ModulithObservationConvention;

@Configuration(proxyBeanMethods = false)
class ModuleObservationConfiguration {

    @Bean
    ModulithObservationConvention moduleObservationConvention() {
        return new ModulithObservationConvention() {

            @Override
            public KeyValues getLowCardinalityKeyValues(ModulithContext context) {
                return ModulithObservationConvention.super
                    .getLowCardinalityKeyValues(context)
                    .and(KeyValue.of("product.area", "shop"));
            }
        };
    }
}
~~~

In this example:

1. The `ModulithObservationConvention` bean is discovered by Spring in the application context.
2. The default method preserves the module tags provided by the framework.
3. `KeyValue.of("product.area", "shop")` adds a classification dimension with a small, stable set of values.
4. We **do not** change the meter name, contextual name, or add order IDs to low-cardinality tags.

If you want to change `getName()` or `getContextualName(...)`, review the impact on dashboards/tracing backends and telemetry conventions before applying it. Changing metric names can break existing queries or alerts.

**API Note:** The default methods and packages in the example follow the Spring Modulith 2.2 line. When using a different version, check the JavaDoc for your project's version. If you are on a branch where supporting packages changed, update the imports accordingly.

### 6.4. Difference from `ModulithEventMetricsCustomizer`

Do not confuse these two mechanisms:

| API | Customization Target | Usage Example |
| --- | --- | --- |
| `ModulithObservationConvention` | Naming and key/values of a **module-entry observation**. | Adding a fixed `product.area=shop` label to module invocation observations. |
| `ModulithEventMetricsCustomizer` | Dedicated counter for **a published domain event type**. | Adding a `channel=web/mobile` tag to the `OrderPlaced` counter. |

An observation convention does not automatically turn every event counter into a module-entry metric, nor does an event metrics customizer replace the span convention.

## 7. Observation Across Asynchronous Application Events

In a modular monolith, `ordering` may publish `OrderPlaced` and `notification` handles it with `@ApplicationModuleListener`. This annotation combines transactional listener behavior with asynchronous execution and its own processing transaction. Because work can run on an **executor thread**, the current HTTP request's context risks being lost when switching threads.

~~~mermaid
sequenceDiagram
    participant H as HTTP thread / ordering
    participant E as Async executor
    participant N as notification listener
    H->>H: publish OrderPlaced
    H->>E: schedule listener after commit
    Note over H,E: Capture current observation/trace context
    E-->>N: run task on worker thread
    Note over E,N: Restore context if executor is configured
    N->>N: create module-entry observation
~~~

An asynchronous event execution can appear in the **same trace** if:

- The appropriate context is captured when the work is scheduled.
- The executor/task decorator propagates and restores context onto the execution thread.
- The listener is within instrumentation scope, and the tracer/exporter are configured.
- Sampling and span delivery do not drop the signal you are looking for.

If any of these conditions is missing, the listener may still execute successfully, but the span may split into a different trace or fail to appear. Therefore, a missing span is **not sufficient evidence** to conclude that the event was not processed.

### 7.1. Configuring an Executor to Propagate Context

For an application-defined executor, you can attach `ContextPropagatingTaskDecorator`:

~~~java
package com.example.shop;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
@EnableAsync
class AsyncConfiguration {

    @Bean(name = "taskExecutor")
    ThreadPoolTaskExecutor taskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("module-event-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        return executor;
    }
}
~~~

`ContextPropagatingTaskDecorator` belongs to Spring Framework; it requires the Micrometer Context Propagation library on the runtime classpath. In applications with multiple executors, verify that the listener actually runs on the executor configured with the decorator. For auto-configured executors on Spring Boot 4.x, the `spring.task.execution.propagate-context=true` property is one way to enable context propagation according to Boot documentation. For other Boot branches, consult the corresponding guide; do not assume a property exists in every version.

The decorator propagates the **current context** across thread boundaries. It does not make events durable, add retries, or generate spans if tracing is disabled. If events are sent through a message broker or to another process, you need trace header inject/extract mechanisms from messaging instrumentation; a task decorator only handles threads within the same process.

### 7.2. Trace Continuity Is Not Event Reliability

Spring Modulith provides the **Event Publication Registry** to track processing of publications to transactional listeners, supporting replay of incomplete publications depending on configuration. A retry after an application restart may no longer have the original HTTP trace context. In that case, a business correlation ID is needed to link processing attempts and inspect publication status.

**Trace context propagation** serves to link observed execution regions. **Event Publication Registry** serves to track and recover event processing. These are two separate goals; observation does not guarantee exactly-once delivery or listener idempotency.

## 8. How Do Domain Event Metrics Relate?

In addition to module-entry observations, Spring Modulith records **published domain events** using Micrometer counters:

| Counter | Purpose |
| --- | --- |
| `module.events.published` | Counts total domain event publications, with labels such as `module.event.type`, `module.identifier`, and `module.name`. |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Dedicated counter per event type; business tags can be added using `ModulithEventMetricsCustomizer`. |

**Event counters are not the same kind of data as module-entry observations.** Counters measure how many times an event was published; module-entry spans/observations measure the execution region at an instrumented module entry point. Both can appear in the same business flow, but you cannot infer the result of one from the other.

Example over 10 minutes:

- `ordering` publishes 120 `OrderPlaced` events → the counter reflects publication activity.
- 100 `notification` module-entry spans are exported → reflects only what was recorded after instrumentation and sampling.
- 99 emails succeed → must be determined from business metrics, logs, or event processing state.

Do not perform simple subtraction among these three numbers to calculate "lost events" without knowing sampling, processing timing, retries, and counter semantics.

## 9. Verifying Observations, Metrics, and Traces at Runtime

### 9.1. Reading Information from Actuator

After running the application and creating an order placement transaction:

~~~bash
# View the application module structure.
curl -s http://localhost:8080/actuator/modulith

# List registered meters.
curl -s http://localhost:8080/actuator/metrics

# Event counter supported by Spring Modulith.
curl -s http://localhost:8080/actuator/metrics/module.events.published

# Export metrics if a Prometheus registry is present.
curl -s http://localhost:8080/actuator/prometheus
~~~

**There is no standard `/actuator/traces` endpoint simply from adding the Insight Starter.** To inspect spans for each request, query your tracing backend after configuring a tracer and exporter. Module-entry observation meter names should be checked in the actual registry because conventions, versions, and naming strategies can affect the name.

### 9.2. Interpreting a Trace

An **illustrative** timeline of a request that calls the `payment` module:

~~~text
Trace: POST /orders
└── HTTP server span
    └── module-entry: ordering / placeOrder
        └── module-entry: payment / authorize
            └── custom observation: payment.capture
~~~

Not every application automatically generates all of these segments. The `payment.capture` segment only exists if the code has corresponding manual instrumentation; the `ordering` and `payment` segments only exist when calls pass through module entry points instrumented by Spring Modulith; the remaining segments depend on the tracing stack.

When investigating a trace, check:

1. **Trace ID** and spans belonging to the same trace.
2. **Module identifier/method** to find the relevant boundaries.
3. **Duration of each span**, remembering that duration may include internal DB/gateway calls.
4. **Errors and execution status**; a span without errors does not automatically confirm the business operation completed successfully.
5. **Parent/child relationships and thread boundaries**, especially when events are processed asynchronously or via a broker.

### 9.3. Layer-by-Layer Troubleshooting

| Situation | What to Verify |
| --- | --- |
| `/actuator/modulith` lists modules, but no spans appear | Whether the API is actually called via an instrumented bean; whether tracing handler, sampling, and exporter are configured. |
| HTTP span exists, but `payment` span is missing | Whether the call took the payment branch, whether the component is a module API, and whether the appropriate Spring proxy/interceptor was used. |
| `payment.capture` does not appear | Whether code executed the `observe(...)` block, whether the registry has a suitable handler, and whether the span was filtered or not exported. |
| Event counter increases, but listener is missing | Check transaction phase, listener configuration, executor, propagation, sampling, and Event Publication Registry. |
| Listener span has a different trace ID than the request | Context was lost at a thread boundary, or it is a retry/separate execution. |
| No metrics visible via `/actuator/metrics` | Meter not yet registered, no traffic yet, missing registry/handler, or endpoint not exposed or secured. |
| Metrics dashboard shows excessive series | Check for dynamic observation names and low-cardinality tags containing free-form IDs. |
| Trace records sensitive data | Check high-cardinality attributes, masking, and data export policies. |

## 10. A Recommended Verification Workflow

To ensure observability is meaningful while staying aligned with the modular architecture:

1. **Verify structure:** use `ApplicationModules.verify()` and documentation generated by `Documenter` to check APIs, internal packages, and dependency relationships.
2. **Enable observability:** add the Spring Modulith Insight Starter or observability module matching your application version.
3. **Configure the pipeline:** specify the metrics handler/registry, tracing bridge, exporter, and backend.
4. **Generate a reproducible transaction:** send a request that calls across `ordering → payment`.
5. **Read the module graph:** confirm that runtime recognizes application modules as designed.
6. **Read traces:** locate module-entry spans and distinguish them from manually instrumented observations.
7. **Read metrics:** check event counters and timers/meters generated by the registry; do not confuse published event counts with successful listeners.
8. **Test asynchronously:** trigger an event handled on an executor and verify context propagation and trace correlation.
9. **Adjust conventions only when genuinely needed:** only add business labels with a finite set of values; do not mass-rename metrics or tags unless dashboards require it.
10. **Maintain verification:** include architectural checks in CI, monitor fluctuations after deployment, and reconcile when module boundaries change.

## 11. Misconceptions to Avoid

**"Having `ObservationRegistry` automatically gives you traces in Grafana."** Not enough. You must have an observation handler/tracing bridge, an exporter, and a backend receiving the data.

**"Enabling Insight Starter creates spans for every method in every package."** No. Spring Modulith instrumentation focuses on supported application module API entry points; self-invocations or internal helpers are not always instrumented.

**"Low cardinality is always good, high cardinality is always bad."** Wrong in that simplistic sense: low cardinality is suited for metric labels; high cardinality can be useful in traces if used carefully, without sensitive data, and with cost controls.

**"`module.events.published` increasing proves a listener succeeded."** No. The counter reflects publication; separate signals are needed for listener processing.

**"Having a module-entry span means the architecture obeys all rules."** No. Traces observe a runtime execution; `ApplicationModules.verify()` enforces static dependency rule verification.

**"A listener span must always be a direct child of the HTTP span."** No. Listeners may run asynchronously, after the HTTP request finishes, or in a separate retry; the relationship depends on context capture and propagation.

## 12. Hands-On Exercises and Self-Check Questions

### Exercise 1 — Observing Cross-Boundary Calls

Create two application modules `ordering` and `payment`. Call `OrderService.placeOrder(...)` via an HTTP endpoint, then compare `/actuator/modulith` with your tracing backend. Confirm the structural dependency direction and the module-entry span if instrumentation is active. Note which points in the trace correspond to module APIs.

### Exercise 2 — Creating a Custom Observation

Add a `PaymentCaptureService.capture(...)` operation using `Observation.createNotStarted(...).observe(...)`. Name it `payment.capture` with a `payment.channel` tag having three values: `web`, `mobile`, `pos`. Check what the tracing backend or metrics registry shows before and after instrumentation.

### Exercise 3 — Checking Tag Cardinality

Compare `lowCardinalityKeyValue("payment.channel", "web")` with `highCardinalityKeyValue("order.id", "...")`. Explain why `order.id` should not be assigned as a low-cardinality metric tag. Do not use real customer data during practice.

### Exercise 4 — Propagating Context Through an Executor

Have `notification` receive `OrderPlaced` asynchronously. In a dev environment, compare the listener's trace before and after applying `ContextPropagatingTaskDecorator` on the **executor actually being used**. Record whether the trace ID is linked and the limitations of the result when sampling is active.

### Exercise 5 — Adding a Convention

Register a `ModulithObservationConvention` as shown in Section 6 and add the `product.area=shop` tag. Verify that the tag appears on the relevant observation. Keep default module labels intact and do not alter production configuration without evaluating dashboards first.

### Self-Check Questions

**Question 1.** How do `Observation` and `ObservationHandler` differ?

**Answer:** `Observation` describes the execution region and lifecycle; `ObservationHandler` processes lifecycle signals to record metrics, create spans, or perform other observability actions.

**Question 2.** What event does `ModulithObservations.MODULE_ENTRY` represent?

**Answer:** An operation entering an application module recorded by instrumentation, not an `ApplicationEvent` published by business code.

**Question 3.** Why is the absence of a module-entry span insufficient to conclude there is no dependency between two modules?

**Answer:** The graph holds structural relationships, whereas traces only contain execution segments that were instrumented and collected according to sampling/exporter settings.

**Question 4.** When is `ModulithObservationConvention` needed?

**Answer:** When you need to customize naming or key/values of module-entry observations according to telemetry conventions, such as adding low-cardinality labels.

**Question 5.** If you want to add a `sales.channel` tag to the dedicated counter for `OrderPlaced`, which API should you use?

**Answer:** `ModulithEventMetricsCustomizer`, because it is designed for per-event counters; do not confuse it with `ModulithObservationConvention`.

**Question 6.** What problem does `ContextPropagatingTaskDecorator` solve?

**Answer:** Propagating observation/trace context across an executor's thread boundary; it does not guarantee retries, event durability, or span export when a tracing backend is missing.

## 13. References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Insight Starter, module-entry spans, event metrics, and conventions.
- [Spring Modulith — `ModulithObservations` Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservations.html): `MODULE_ENTRY`.
- [Spring Modulith — `ModulithContext` Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithContext.html): module context and invocation metadata.
- [Spring Modulith — `ModulithObservationConvention` Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservationConvention.html): convention and key/values.
- [Micrometer — Observation Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): lifecycle, registry, low/high cardinality, and contextual naming.
- [Micrometer — Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): handlers and using `observe(...)`.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): observation configuration and context propagation.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): tracing bridge, sampling, and exporters.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): verifying module boundaries from source code.

**Remember:** Micrometer Observation records **an execution region**, while Spring Modulith creates **module-entry observations** at instrumented module API entry points. Architectural relationships must be verified with the module graph and tests; event publications are reflected by dedicated counters; tracing requires appropriate handlers, exporters, and context propagation. Reading these sources together enables an accurate assessment of how a modular monolith behaves in production.
