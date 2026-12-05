# Observation Context and Module Metadata

In a **Spring Boot** application organized with **Spring Modulith**, an order placement request may enter the `orders` module, call the `payments` module, and trigger a listener in `inventory`. When inspecting a trace, we want to know **which module a span belongs to, which method it entered through, and whether it was a bean call or an event listener**. When aggregating metrics, we want to group data by module and event type without creating millions of new metric series. Those descriptive pieces of information are called **observation metadata**.

The **Micrometer Observation API** uses `Observation.Context` to hold an operation's data throughout the observation lifecycle. Spring Modulith builds on this mechanism with **`ModulithContext`** and **`ModulithObservationConvention`** to attach application module metadata to instrumented interactions.

This lesson belongs to the **Observation API** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module, aligned with documenting module boundaries and using the module graph/Actuator, event metrics, tracing, and context propagation to verify modular architecture in production.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain how `Observation`, `ObservationRegistry`, `Observation.Context`, `ObservationHandler`, and `ObservationConvention` work together.
2. Distinguish between **internal context data**, **low-cardinality key-values**, **high-cardinality key-values**, and **trace context**.
3. Identify module metadata via `ModulithContext` and the attributes `module.identifier`, `module.name`, `module.invocation-type`, and `module.method`.
4. Read the `ModulithContext` JavaDoc and explain the role of `ModulithObservationConvention`.
5. Create a business observation with metadata in Java, recording errors and events following the proper lifecycle.
6. Add stable metadata to Spring Modulith observations while preserving default attributes.
7. Inspect metadata in traces/metrics and recognize limitations caused by sampling, context propagation, instrumentation, and backends.

## 2. What Is Observation Context?

An **`Observation`** is an instrumented unit of work with lifecycle operations such as **create**, **start**, **openScope**, **event**, **error**, and **stop**. When creating an observation, Micrometer pairs it with a **mutable `Observation.Context`**.

An `Observation.Context` is a map-like data container used to exchange state between instrumentation code and `ObservationHandler` instances. Handlers receive the same context across callbacks such as `onStart(...)`, `onError(...)`, `onEvent(...)`, and `onStop(...)`.

~~~mermaid
flowchart TB
    A["Business code / Spring Modulith<br/>creates Observation"] --> B["Observation + mutable Context"]
    R["ObservationRegistry<br/>configures handlers/filters/conventions"] --> B
    B -->|"start / event / error / stop"| H["ObservationHandler"]
    H --> M["Micrometer Metrics<br/>MeterRegistry"]
    H --> T["Micrometer Tracing<br/>tracer / spans"]
    C["ObservationConvention<br/>name and key-values"] --> B
    F["ObservationFilter<br/>adjusts Context on stop"] --> B
~~~

The diagram shows how the components collaborate; it does not mean every observation automatically produces both metrics and spans by default. That also depends on **registered handlers**, the tracer, meter registry, exporter, and application configuration.

### 2.1. Role of Each Component

| Component | Primary Function | Is It Specific to a Single Request? |
| --- | --- | --- |
| `Observation` | Represents an instrumented operation; coordinates start/scope/event/error/stop | Yes |
| `Observation.Context` | Holds key-values, names, errors, and information for handlers | Yes |
| `ObservationRegistry` | Registers configuration, predicates, filters, conventions, and handlers | No, shared infrastructure |
| `ObservationHandler` | Reacts to lifecycle callbacks to record metrics, spans, or other actions | Handlers are usually shared, receiving each observation's context |
| `ObservationConvention` | Defines the name and key-values for an observation type | Shared rule, evaluated per context |
| `ObservationFilter` | Allows modifying the context before `onStop` handlers are invoked | Shared rule, applied to a specific context |

**Important point:** `Observation.Context` is **not** `org.springframework.context.ApplicationContext`. `ApplicationContext` manages Spring beans; `Observation.Context` holds data specific to the observed operation.

### 2.2. What Can a Context Contain?

According to the Micrometer API, a context supports:

- `put(Object key, T value)` and `get(Object key)`: store/read internal state; not everything stored automatically becomes a metric tag or span attribute.
- `addLowCardinalityKeyValue(KeyValue)`: add a key-value with a finite value set so metrics handlers can use it as a label.
- `addHighCardinalityKeyValue(KeyValue)`: add a key-value with a very large value set, generally better suited for span data when tracing permits.
- `getError()`: the error recorded during the observation, if any.
- `getName()` and `getContextualName()`: the technical name and contextual name used for display.
- `getParentObservation()`: parent observation relationship, if present.

Illustrative example of **three distinct layers of information**:

~~~text
Observation.Context
├── Internal data: stockReservationStartedAt = <timestamp>
├── Low-cardinality key-values: app.module = "inventory"
│                               operation = "reserve-stock"
└── High-cardinality key-values: operation.run.id = "<simulated ID>"
~~~

A value stored via `context.put("operation.run.id", value)` does not automatically become a span tag. For a handler to emit it as a tag, you must use the appropriate key-value API or provide it via a convention/filter.

## 3. Metadata: Low Cardinality and High Cardinality

**Cardinality** is the number of distinct values that can appear for a key. This is the deciding factor for cost and queryability.

| Example | Recommended Classification | Reason |
| --- | --- | --- |
| `module.identifier = orders` or `payments` | Low cardinality | Module list is typically finite |
| `module.invocation-type = bean` or `event listener` | Low cardinality | Bounded number of values |
| `operation = reserve-stock` | Low cardinality | Predefined catalog of operations |
| `outcome = success` / `error` | Low cardinality | Small set of states |
| `order.id = 9e...` | High cardinality | Can have a new value for every order |
| `user.email` | High cardinality and sensitive | Unsuitable as a metric tag; avoid collecting unless necessary |
| `http.route = /orders/{id}` | Low cardinality if route template is stable | Avoids raw URLs containing IDs |
| `http.url = /orders/123456` | Potentially high cardinality | Each request may carry a different value |

In Micrometer, **metrics handlers use low-cardinality key-values as tags**. High-cardinality key-values are **excluded from metric tags** by the default metrics handler to prevent time-series explosion. Tracing handlers may use both groups as span attributes depending on the bridge and conventions.

**High cardinality does not mean a safe zone for sensitive data.** Traces also carry storage costs, access control concerns, and security policies. Avoid putting passwords, tokens, emails, card numbers, customer IDs, or private payloads into the observation context merely for dashboards.

### 3.1. A Costly Mistake

If you attach `orderId` as a **low-cardinality key-value**, an application with 100,000 orders can generate hundreds of thousands of distinct metric tag sets for a single operation. Each label combination can become a separate time series in Prometheus.

The fix is to **measure aggregates** using fixed labels:

~~~text
Good for metrics:
  module=orders
  operation=create-order
  outcome=success|failure

Unsuitable for metrics:
  module=orders
  orderId=<one UUID per order>
~~~

If you need to look up a specific order, use **trace ID combined with log correlation**, or an access-controlled business lookup mechanism. Do not turn transaction identifiers into metric tags.

## 4. How Does Spring Modulith Bring Module Info into Observations?

Spring Modulith identifies **application modules** from the application code. When observability is enabled, it instruments Spring components belonging to supported module APIs/entry points. Entering an entry point can generate a **module entry observation**, which a tracing handler can represent as a **module entry span**.

At the core of this metadata is **`org.springframework.modulith.observability.ModulithContext`**, a class **extending `io.micrometer.observation.Observation.Context`**. The official Spring Modulith 2.2 JavaDoc describes the constructor:

~~~java
ModulithContext(
    ObservedModule module,
    org.aopalliance.intercept.MethodInvocation invocation,
    org.springframework.core.env.Environment environment
)
~~~

This API **describes how the framework constructs the context for a module observation**. In normal applications, Spring Modulith creates the context when intercepting calls across boundaries; you **do not need to call this constructor yourself** to enable module instrumentation.

### 4.1. Metadata Provided by `ModulithContext`

| Method / Data | Meaning | Usage |
| --- | --- | --- |
| `getModule()` | The `ObservedModule` being observed | Retrieve technical ID and display name |
| `getInvocation()` | The `MethodInvocation` intercepted at the entry point | Inspect the invoked method |
| `getApplicationName()` | Application name if configured | Add operational context |
| `getContextualName()` | Contextual name of the operation | Make traces meaningful to read |
| `getLowCardinalityValues()` | Low-variance key-values computed by Modulith | Appropriate tag conventions for metrics |
| `getHighCardinalityValues()` | High-variance key-values computed by Modulith | Detailed metadata for tracing depending on handler |

`ObservedModule` provides operations such as `getIdentifier()`, `getDisplayName()`, `getInvokedMethod(invocation)`, and `isEventListenerInvocation(invocation)`. This explains **how the framework extracts module/method data and distinguishes bean calls from event listeners**.

Note the distinction between method names in the Modulith API:

- `ModulithContext.getLowCardinalityValues()` is data produced by the Modulith class.
- `Observation.Context.getLowCardinalityKeyValues()` is the Micrometer API reading key-values attached directly to the observation context.
- `ModulithObservationConvention.getLowCardinalityKeyValues(context)` determines the **convention-based** key-value set for that observation.

These three sources can relate, but they are **not three synonyms**. Never assume `context.put(...)` or a key-value on the context will automatically appear in every backend.

### 4.2. Four Key Attributes of a Module Entry Span

The **Spring Modulith Production-ready Features** documentation lists the following attributes for a **Module Entry Span**:

| Attribute | Meaning | Illustrative Example |
| --- | --- | --- |
| `module.identifier` | Technical ID of the module | `orders` |
| `module.name` | Module name | `Orders` |
| `module.invocation-type` | Way the module was accessed | `bean` or `event listener` |
| `module.method` | Method executed at the entry point | `placeOrder` or `on` |

When you see a span with:

~~~text
module.identifier = "inventory"
module.name = "Inventory"
module.invocation-type = "event listener"
module.method = "on"
~~~

you can infer that the span describes an **entry point of the inventory module invoked as an event listener**, though you cannot yet conclude that the publication was processed successfully, that the transaction committed, or that the caller received the result.

**Cardinality note:** The documentation lists four **span tags**, but you should not infer in reverse that all four attributes are always included in **low-cardinality metric tags**. Check `ModulithObservationConvention` and actual exported data for your version.

## 5. Distinguishing Module Metadata Across Three Channels

The same word "module" can appear across multiple outputs with different measurement meanings.

| Channel | Module Data Received | Question Answered |
| --- | --- | --- |
| `GET /actuator/modulith` | Technical name, display name, base package, dependencies | "Which modules does the application have and how do they depend on each other?" |
| **Module entry span** | `module.identifier`, `module.name`, `module.invocation-type`, `module.method` | "Which module did an execution enter, how, and when?" |
| **Event publication metric** | `module.events.published` with tags such as `module.event.type` and `module.identifier` | "Which events did the application publish, and how many times?" |
| **Observation.Context** | Intermediate metadata and internal operation state | "What data do handlers/conventions need to produce signals?" |

Example where `OrderPlaced` is published by `orders` and received by `inventory`:

~~~mermaid
sequenceDiagram
    participant W as Web
    participant O as Orders
    participant E as Event publisher
    participant I as Inventory listener
    W->>O: placeOrder()
    Note over O: module.identifier=orders<br/>invocation-type=bean
    O->>E: publish OrderPlaced
    Note over E: module.events.published<br/>publication counter
    E-->>I: on(OrderPlaced) (may be async)
    Note over I: module.identifier=inventory<br/>invocation-type=event listener
~~~

`/actuator/modulith` shows module relationships from code, but **does not return span histories or event counters**. Module entry spans show instrumented executions, whereas publication metrics do not prove a listener processed successfully.

### 5.1. Metadata Does Not Automatically Mean Context Propagation

These are three separate concepts:

1. **`Observation.Context`**: container for metadata and state of **a single observation**.
2. **`Observation.Scope`**: mechanism marking which observation is **currently active** in the running code block for context relationships and handlers.
3. **Distributed trace context**: trace ID/span ID and parent/sampling linkage propagated across threads, HTTP, or messaging when instrumented.

A `ModulithContext` containing `module.identifier=inventory` does not by itself prove the listener received the **publisher's trace context**. When a listener runs asynchronously, an appropriate context propagation or restoration mechanism is required, and parent/span IDs must be verified in the backend.

## 6. Observation Lifecycle and When Metadata Is Used

An operation typically flows through this sequence:

~~~mermaid
flowchart LR
    C["createNotStarted()"] --> S["start()"]
    S --> O["openScope()"]
    O --> X["execute work"]
    X --> V["event() / error()<br/>when occurring"]
    V --> Q["Scope.close()"]
    Q --> E["stop()"]
    E --> F["ObservationFilter"]
    F --> H["Handler.onStop()"]
~~~

Note: `event()` and `error()` are called only when events or errors occur; they are not mandatory for every observation. `Observation#observe(...)` can wrap start, scope, error capture, and stop for you.

- **`onStart`**: handlers receive the context at start time; attributes added later may not be present at this stage.
- **`onEvent`**: handlers receive the event and context when the event occurs.
- **`onError`**: handlers receive the error recorded via `observation.error(...)`.
- **`onStop`**: handlers read the context after `ObservationFilter` instances are applied.

According to Micrometer documentation, `DefaultMeterObservationHandler` can create a **timer** when the observation stops; low-cardinality key-values and error status affect that metric. If a **long-task timer** is enabled, it may be initialized at `onStart`, so **labels added by a filter at `onStop` are not necessarily present on the long-task timer**.

**Do not treat `ObservationFilter` as a guarantee that every handler will see new key-values from the very start.** Where in the lifecycle metadata is added can affect the emitted signals.

## 7. Java Example: Creating a Business Observation with Context

Goal: measure an **`inventory.reserve-stock`** operation in the `inventory` module, add stable module/operation labels, an internal key for a handler, and record errors properly.

This example **creates a business observation manually**. It does not replace the module entry observation automatically instrumented by Spring Modulith; if executed within the scope of a module entry span with tracing enabled, the observation may appear as a detailed child span inside it.

~~~java
// com/example/shop/inventory/StockReservationService.java
package com.example.shop.inventory;

import io.micrometer.common.KeyValue;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class StockReservationService {

    private final ObservationRegistry registry;

    public StockReservationService(ObservationRegistry registry) {
        this.registry = registry;
    }

    public void reserve(UUID orderId) {
        // Context is the dedicated data container for a single observation.
        Observation.Context context = new Observation.Context()
                .put("stock.operation.stage", "reservation");

        context.addLowCardinalityKeyValue(
                KeyValue.of("app.module", "inventory"));
        context.addLowCardinalityKeyValue(
                KeyValue.of("business.operation", "reserve-stock"));

        Observation observation = Observation.createNotStarted(
                "shop.inventory.reserve-stock", () -> context, registry);

        // observe(...) manages start/scope/stop and records errors if the lambda throws.
        observation.observe(() -> {
            reserveInDatabase(orderId);
            observation.event(Observation.Event.of("stock.reserved"));
        });
    }

    private void reserveInDatabase(UUID orderId) {
        // Simulated inventory reservation logic.
        // A real application would use a repository and idempotency rules.
    }
}
~~~

**Example breakdown:**

- `shop.inventory.reserve-stock` is a **stable observation name**.
- `app.module=inventory` and `business.operation=reserve-stock` have small value sets, suitable as metric labels when a metrics handler is active.
- `stock.operation.stage` is stored via `Context.put` for a custom handler to read; it does not automatically become a metric label.
- `observation.event(...)` emits an event in the observation lifecycle. It is **different** from Spring's `ApplicationEventPublisher.publishEvent(...)` and **not a Spring Modulith domain event**.
- `observe(...)` avoids forgetting to stop or close scope when code throws an exception.

### 7.1. Creating a High-Cardinality Key-Value in a Lab

If you need to illustrate a value unique to each run, you can add:

~~~java
observation.highCardinalityKeyValue(
        "operation.run.id", UUID.randomUUID().toString());
~~~

This is a **simulated ID for learning purposes**. It does not become a metric tag under Micrometer's default handling, though it may be recorded on traces if the tracing handler and exporter accept it. In production, prefer **trace ID** for correlation rather than inventing redundant IDs; avoid user identifiers or customer IDs.

### 7.2. Writing a Handler That Reads Internal Context

If you genuinely need a technical action when an observation finishes, you can write a handler:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;

final class ReservationObservationHandler
        implements ObservationHandler<Observation.Context> {

    @Override
    public boolean supportsContext(Observation.Context context) {
        return "shop.inventory.reserve-stock".equals(context.getName());
    }

    @Override
    public void onStop(Observation.Context context) {
        String stage = context.get("stock.operation.stage");
        // You can use stage for controlled technical recording logic.
        // Avoid outputting secrets or doing heavy I/O in this callback.
    }
}
~~~

A handler must be **registered with `ObservationRegistry`** to receive callbacks; merely declaring the class will not run it. In a Spring Boot application, you can integrate the handler through the application's observation configuration; if building a manual registry, use:

~~~java
ObservationRegistry registry = ObservationRegistry.create();
registry.observationConfig()
        .observationHandler(new ReservationObservationHandler());
~~~

This is a standalone registry example. In a real Spring Boot application, use the **auto-configured registry** so Boot's handlers/tracer/metrics continue to work, rather than creating a second unconfigured registry.

## 8. Customizing Spring Modulith Metadata with a Convention

This is the direct bridge between the **Observation API** and **Spring Modulith**.

Spring Modulith allows an application to register a **`ModulithObservationConvention`** bean to customize conventions for module observations. This interface extends `ObservationConvention<ModulithContext>` and provides default methods:

- `supportsContext(Observation.Context)`: recognizes observations carrying a `ModulithContext`.
- `getName()`: observation name used by instrumentation.
- `getContextualName(ModulithContext)`: contextual name for display.
- `getLowCardinalityKeyValues(ModulithContext)`: low-variance key-values.
- `getHighCardinalityKeyValues(ModulithContext)`: high-variance key-values.

The **default convention** delegates reading the name and value sets from `ModulithContext`. When customizing, the goal is usually to **add** metadata without losing `module.identifier` or default attributes useful for querying.

### 8.1. Example of Adding a Stable Label

Suppose every module in the system belongs to the `commerce` product domain and you want to add `app.domain=commerce` to **module observations**.

~~~java
// com/example/shop/config/ModulithObservationConfiguration.java
package com.example.shop.config;

import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithContext;
import org.springframework.modulith.observability.ModulithObservationConvention;

@Configuration
class ModulithObservationConfiguration {

    @Bean
    ModulithObservationConvention modulithObservationConvention() {
        return new CommerceModulithConvention();
    }

    static final class CommerceModulithConvention
            implements ModulithObservationConvention {

        @Override
        public KeyValues getLowCardinalityKeyValues(ModulithContext context) {
            // Preserve Spring Modulith's default key-values.
            return ModulithObservationConvention.super
                    .getLowCardinalityKeyValues(context)
                    .and(KeyValue.of("app.domain", "commerce"));
        }
    }
}
~~~

If your Java version or IDE does not format a multi-line default interface super call like the example, write `ModulithObservationConvention.super.getLowCardinalityKeyValues(context)` on one line. That is valid Java syntax, not a static method on the interface.

Things to check after configuring:

1. The application has **one Modulith convention bean** picked up by instrumentation.
2. `module.identifier`/`module.name` metadata still appears as expected on spans.
3. `app.domain` has only a finite set of values (here, a single value).
4. You did not accidentally change the default observation name, breaking existing dashboards or queries.

Do not arbitrarily override `getName()` without a design requirement. The observation name affects metric/timer names or how the backend groups data; changing it can break active dashboards and alerts.

### 8.2. Dependency to Compile a Custom Convention

The **Spring Modulith 2.2** documentation explicitly states: if you write customizers/conventions using Modulith's observability API in **source code**, declare **`spring-modulith-observability-api` at compile scope**.

Gradle example:

~~~gradle
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'

    // Runtime module actuator + observability instrumentation.
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'

    // Java code imports ModulithContext/ModulithObservationConvention.
    implementation 'org.springframework.modulith:spring-modulith-observability-api'
}
~~~

This assumes dependency versions are managed by compatible Spring Boot + Spring Modulith BOMs. Without version management, specify an explicit version. Adding only `runtimeOnly starter-insight` without placing the API on the **compile classpath** will prevent source files importing `ModulithContext` from compiling.

**Watch out for versions:** the packages/APIs shown here are verified for Spring Modulith **2.2.0**. Avoid copying examples verbatim from other branches without checking the JavaDoc for your project's version.

## 9. When Should You Use `ObservationFilter`?

If you want to attach a label **across multiple observation types**, `ObservationFilter` can be used. Example adding a label only to Spring Modulith contexts:

~~~java
package com.example.shop.config;

import io.micrometer.common.KeyValue;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithContext;

@Configuration
class ModuleObservationFilters {

    @Bean
    ObservationFilter moduleEnvironmentFilter() {
        return context -> {
            if (context instanceof ModulithContext) {
                context.addLowCardinalityKeyValue(
                        KeyValue.of("app.environment.class", "training"));
            }
            return context;
        };
    }
}
~~~

This example is scoped to a lab and uses a label with a small value set. Do not hard-code `training` in production if the deployment is not a training environment.

**Choosing the right tool:**

| Purpose | Suitable API |
| --- | --- |
| Customize naming and key-values by convention specifically for module observations | `ModulithObservationConvention` |
| Attach labels broadly or with varied conditions across the entire registry | `ObservationFilter` |
| Decide whether to create a real observation or a no-op | `ObservationPredicate` |
| Perform work on start/stop/error/event | `ObservationHandler` |
| Hold operation-specific data for handlers to consume | `Observation.Context.put/get` |
| Add a nested business operation with its own duration | `Observation.createNotStarted(...).observe(...)` |

**Filter limitation:** Micrometer documentation states that `ObservationFilter` runs before `onStop` handlers. It is not a reliable way to attach labels for operations processed right at `onStart`. If metadata must be present when the observation starts, supply it in the context/convention at observation creation time or through an instrumentation-supported path.

## 10. Enabling Observability and Verifying Metadata

There are two relatively independent parts:

- **Spring Modulith instrumentation** to create observations at module entry points and event publication metrics.
- **Micrometer Tracing / MeterRegistry / exporter** to turn metadata into observable traces or metrics.

Lab example for compatible Spring Boot **4.x** and Spring Modulith **2.2**, with BOM:

~~~gradle
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.modulith:spring-modulith-observability-api'

    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
    runtimeOnly 'org.springframework.boot:spring-boot-starter-opentelemetry'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
~~~

Illustrative `application.yml`:

~~~yaml
spring:
  application:
    name: shop-modulith

management:
  endpoints:
    web:
      exposure:
        include: health,info,modulith,metrics,prometheus
  tracing:
    sampling:
      probability: 1.0
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: http://localhost:4318/v1/traces
~~~

This assumes an **OTLP/HTTP Collector** is listening on `localhost:4318` and forwarding traces to a backend. `sampling.probability: 1.0` should only be used during practice to reduce the chance of requests being dropped by sampling; production must be tuned for traffic and cost.

### 10.1. Proper Metadata Inspection Workflow

1. Call an endpoint that passes through the `orders` and `payments` modules.
2. In the trace backend, search for module entry spans using `module.identifier` or service name.
3. Verify `module.name`, `module.method`, `module.invocation-type`, and the new `app.domain` key-value if a convention was added.
4. Use `GET /actuator/modulith` to reconcile module names and dependencies at the **structural level**.
5. Trigger a domain event and check `GET /actuator/metrics/module.events.published` if you want to inspect the **publication counter**.
6. Read `/actuator/prometheus` output to check the actual exported metric names and tags; do not expect every span attribute to automatically become a metric tag.
7. For async listeners, check trace context and parent span before concluding which trace the event branch belongs to.

Example Actuator calls:

~~~bash
curl -fsS http://localhost:8080/actuator/modulith
curl -fsS http://localhost:8080/actuator/metrics
curl -fsS http://localhost:8080/actuator/metrics/module.events.published
curl -fsS http://localhost:8080/actuator/prometheus
~~~

**Verification checkpoint:** `/actuator/modulith` returns **module graph JSON**, not a list of spans; `/actuator/metrics` returns **metrics**, not full traces; finding module entry spans and their metadata requires a **tracing backend**.

### 10.2. Example of Reading an Illustrative Trace

~~~text
Trace abc... (illustrative)
└── HTTP POST /orders
    └── module entry span:
        module.identifier = orders
        module.invocation-type = bean
        module.method = placeOrder
        app.domain = commerce                  (custom)
        └── module entry span:
            module.identifier = payments
            module.invocation-type = bean
            module.method = charge
            app.domain = commerce              (custom)
~~~

If `app.domain` is missing, verify whether the convention bean was actually picked up by Spring Modulith, whether the bridge exports that key-value, whether the trace was sampled, and whether the backend displays all attributes.

Do not conclude that because module metadata is absent from a trace, the module was definitely never called: it also depends on how Spring beans are invoked, instrumentation, sampling, the exporter, and the execution path.

## 11. Context Propagation in Asynchronous Interactions

Suppose `orders` publishes `OrderPlaced` for `inventory` to handle with an `@ApplicationModuleListener` running on a different executor. `orders` and `inventory` remain two separate modules, each entry span carrying its **own module metadata**. However, whether the two spans share the **same trace ID and parent relationship** is a matter of **context propagation**.

### 11.1. Do Not Confuse Contexts That Share the Word "Context"

| Context | Purpose | Consequence When Not Propagated Properly |
| --- | --- | --- |
| `Observation.Context` of an operation | Holds metadata/state for that observation | Handlers may miss operation data if the wrong context is used |
| Active `Observation.Scope` / tracing context | Identifies the active operation and trace/span relationship | Async spans may split into a different trace or lose their parent |
| `SecurityContext`, transaction context, MDC | Runtime security, transaction, and logging information | May lose principal/log correlation or alter semantics; never assume automatic propagation alongside tracing |

With Spring Boot supporting Micrometer Context Propagation, executors and clients may require configuration to capture/restore context. Example for Boot 4.x when using the auto-configured `AsyncTaskExecutor`:

~~~yaml
spring:
  task:
    execution:
      propagate-context: true
~~~

For **custom executors**, apply `ContextPropagatingTaskDecorator` or an equivalent mechanism according to Spring Boot documentation. Additionally, events handled after transaction commit may reattach context via their own mechanism. **Do not treat a single property as a guarantee that every listener and transport preserves trace relationships**: verify on real traces.

A listener in a different trace can still report `module.identifier=inventory` because **module metadata is identified at the listener's entry point**, even when the publisher's trace context was not propagated.

## 12. Common Mistakes and Explanations

| Symptom or Misconception | Correct Explanation / Check |
| --- | --- |
| "`Observation.Context` is like `ApplicationContext`." | One holds operation data; the other manages Spring beans. |
| "`context.put(...)` automatically creates a Prometheus tag." | Requires low-cardinality key-values/conventions and a metrics handler; `put` is internal data. |
| "High-cardinality key-values must also appear on every metric." | Micrometer's default metrics handler uses low-cardinality key-values; high-cardinality is for tracing depending on config. |
| "Having `module.identifier` means the listener succeeded." | Metadata only describes the module; check the registry/logs/outcome to conclude completion. |
| "Having `ModulithContext` guarantees a distributed trace." | Requires tracer, exporter, sampling, and an actually instrumented operation. |
| "One module has a single span." | A module can have multiple entry invocations and multiple spans in a single trace. |
| "`ObservationFilter` adds a tag at onStop, so onStart sees it too." | Late-added metadata is not guaranteed to be available to start/long-task timer handlers. |
| "Renaming an observation does not affect dashboards." | Names and key-values can affect metric series, queries, and alerts. |
| "Enabling Actuator enables the trace exporter." | Actuator only exposes configured endpoints; tracing separately needs a tracer/exporter/backend. |
| "Two spans with the same module ID are in the same trace." | You must inspect trace ID/span ID and parent relationships. |
| "The module graph shows how many times a module was called." | The graph reflects code dependencies; spans reflect instrumented executions. |
| "Every error sets the span to `ERROR`." | Depends on instrumentation, whether the exception escapes the operation, and whether `error(...)` was recorded. |

### 12.1. Choosing Metadata by Purpose

A practical rule of thumb:

- To **filter metrics by module group**: use `module.identifier` or a stable key-value with a small value set.
- To **analyze a single request**: use tracing with `module.method`, `module.invocation-type`, duration/status/exception, and trace ID.
- To **reconcile architectural boundaries**: use `ApplicationModules`, `Documenter`, and `/actuator/modulith`.
- To **count domain event publications**: use `module.events.published` and per-event-type counters.
- To **measure listener completion**: consult the Event Publication Registry and outcome-based instrumentation.
- To **propagate traces across async**: use proper context propagation; do not add a trace ID string tag to low-cardinality metrics.

### 12.2. Safety When Adding Metadata

Never put secrets into `ModulithContext`, exception messages, or observation contexts just because "this is internal data." Data can flow to tracing/logging exporters and external systems.

Avoid sweeping changes to conventions in production without checking existing metric names, span attributes, and dashboards. When migrating, evaluate **backward compatibility** of tags and alert queries.

## 13. Hands-On Exercises

### Exercise 1 — Classifying Three Types of Context

Given the values:

~~~text
A. Context.put("reservation.started", timestamp)
B. Observation.lowCardinalityKeyValue("app.module", "inventory")
C. Active Trace ID inside an async listener
D. ApplicationContext.getBean(OrderService.class)
~~~

Identify which value is internal observation data, a usable metric tag, tracing context, and a Spring container API. Explain why they cannot substitute for one another.

**Guided answer:** A is `Observation.Context` data; B is a low-cardinality key-value; C is trace context; D belongs to the Spring `ApplicationContext`.

### Exercise 2 — Building a Business Observation

Write a `StockReservationService` injecting `ObservationRegistry`; create the observation `shop.inventory.reserve-stock`, add `app.module=inventory` and `outcome` with a small value set. Invoke via `observe(...)`, emit an `Observation.Event` upon completion, and test throwing an exception.

**Hint:** Use `Observation.createNotStarted(...).observe(...)`; observe how handlers receive context and record errors. Avoid using `ApplicationEventPublisher.publishEvent(...)` when you only intend to create an **Observation Event**.

### Exercise 3 — Identifying Key-Values That Increase Cardinality

List: `module.identifier`, `module.invocation-type`, `operation`, `orderId`, `email`, `http.route`, `http.url`. Classify which labels should be low, high, or omitted due to sensitivity. Propose how to replace `orderId` with a correlation mechanism.

### Exercise 4 — Customizing Modulith Metadata

Create a `ModulithObservationConvention` bean whose `getLowCardinalityKeyValues(...)` appends `app.domain=commerce` using `.and(KeyValue.of(...))` while keeping the default convention's values.

Then invoke the `orders → payments` flow, inspect module entry spans, and confirm the `app.domain` label is present. If the label is missing, troubleshoot across: compile API dependency, bean registration, instrumentation, sampler, exporter, or backend.

### Exercise 5 — Distinguishing Observation Name and Characteristics

A team proposes changing `getName()` from a stable name `modulith.module.entry` (illustrative) to `orders.placeOrder.1234` per request. Explain the harm of high-cardinality names on metrics/dashboards and propose a better design using a stable name + separate metadata.

**Hint:** Do not treat the illustrative name here as the actual name guaranteed by Spring Modulith. Read the actual observation name from your version's instrumentation/backend.

### Exercise 6 — Context Propagation

Invoke an asynchronous `@ApplicationModuleListener`, and record the `traceId`/`parentSpanId` of spans on both the publisher and listener sides, along with `module.identifier` on each side. Compare runs with an executor having/lacking context propagation. Base conclusions on actual telemetry rather than assuming module metadata propagates automatically across threads.

## 14. Self-Check

1. Is `Observation.Context` scoped to an operation's lifecycle or the Spring container?
2. Which callbacks does an `ObservationHandler` read context in?
3. Is `ObservationRegistry` a trace backend?
4. How do `context.put(...)` and `addLowCardinalityKeyValue(...)` differ?
5. Why shouldn't `orderId` be a low-cardinality metric tag?
6. Which class does `ModulithContext` extend?
7. What kinds of information do `getModule()` and `getInvocation()` provide?
8. What are the four attributes listed by Spring Modulith documentation for a module entry span?
9. Which name and key-value types can `ModulithObservationConvention` customize?
10. Why doesn't `ObservationFilter` guarantee changes are visible at `onStart`?
11. When do you need to add `spring-modulith-observability-api` at compile scope?
12. Why can a module entry span have accurate module metadata yet appear in a different trace from the publisher?
13. Does the `module.events.published` metric measure publication or listener completion?
14. Why should you inspect all three—the module graph, event metrics, and tracing—when verifying runtime behavior?

## 15. Key Takeaways

**`Observation.Context` holds the metadata and state of an observed operation.** Spring Modulith uses `ModulithContext` to attach module/invocation context, and `ModulithObservationConvention` to select names and key-values. Attributes such as `module.identifier`, `module.invocation-type`, and `module.method` help analyze **module boundary entries** in traces.

**Low-cardinality metadata** fits metrics; **high-cardinality metadata** can be useful in tracing but requires sensitivity and cost controls. **Observation context** does not replace **trace context propagation** during asynchronous processing.

To verify architecture and operations, combine the right sources: **module graph/Actuator** for structural boundaries, **event metrics** for publication counts, **module entry spans** for specific execution paths, and **Event Publication Registry/logs** for listener processing status when needed.

### References

- [Spring Modulith 2.2 — Production-ready Features: observability, module entry spans, and conventions](https://docs.spring.io/spring-modulith/reference/production-ready.html).
- [Spring Modulith JavaDoc — `ModulithContext`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithContext.html).
- [Spring Modulith JavaDoc — `ModulithObservationConvention`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservationConvention.html).
- [Spring Modulith JavaDoc — `ObservedModule`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ObservedModule.html).
- [Micrometer — Observation Components: Context, handlers, conventions, filters](https://docs.micrometer.io/micrometer/reference/observation/components.html).
- [Micrometer — Observation Introduction: lifecycle and cardinality](https://docs.micrometer.io/micrometer/reference/observation/introduction.html).
- [Spring Boot — Observability and context propagation](https://docs.spring.io/spring-boot/reference/actuator/observability.html).
- [Spring Boot — Tracing and exporters](https://docs.spring.io/spring-boot/reference/actuator/tracing.html).
