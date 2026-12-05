# Spring Modulith's Default Convention

## 1. Why Do Application Modules Need an Observation Convention?

A **Spring Boot** application structured with **Spring Modulith** may consist of application modules such as `ordering`, `inventory`, `payment`, and `notification`. The module graph describes the boundaries and dependency relationships detected in code. However, when the application is running, the development team wants to know which module's API an execution passed through, how long it took, whether an error occurred, and whether the interaction was a bean call or an event listener.

Spring Modulith provides **module observability**: Spring components in an application module's API can be intercepted to create a **Micrometer Observation**. Observations can be turned into metrics and spans/traces through the corresponding handlers, registries, and exporters.

An **observation convention** is a shared convention for **observation name**, **contextual name**, and **key-values (tags)** describing an operation. Spring Modulith already provides a default convention, so most projects **do not need to write a custom convention** just to observe interactions between modules.

> **Lesson objective:** understand `DefaultModulithObservationConvention` and `ModulithContext` accurately, know the default observation name and tags, distinguish low/high cardinality, read an illustrative trace, and know when overriding the convention is truly necessary.

## 2. Participating Classes and Interfaces

In the Spring Modulith API, this area includes the following core components:

| Component | Role |
| --- | --- |
| `ModulithObservationConvention` | Interface dedicated to observations with context type `ModulithContext`; extends Micrometer's `ObservationConvention<ModulithContext>` |
| `DefaultModulithObservationConvention` | Default implementation, an **enum singleton** with constant `INSTANCE` |
| `ModulithContext` | Context holding module info, method invocation, and environment; supplies default name and key-values |
| `ModulithObservations.LowKeys` | List of low-cardinality keys for module observations |
| `ModulithObservations.HighKeys` | List of high-cardinality keys for module observations |
| `ModuleObservabilityBeanPostProcessor` | Component that adds interceptors to Spring beans exposed in module APIs |
| Micrometer `ObservationRegistry` and handlers | Manages observations and converts signals into meters/tracing depending on configuration |

Conceptual relationships:

```mermaid
flowchart TD
    A["Call to module API"] --> B["Spring Modulith interceptor"]
    B --> C["ModulithContext<br/>module + method invocation"]
    C --> D["Default<br/>ModulithObservationConvention"]
    D --> E["Name + contextual name<br/>low/high key-values"]
    E --> F["Micrometer Observation"]
    F --> G["Meter handler<br/>if configured"]
    F --> H["Tracing handler<br/>if configured"]
    G --> I["Metrics registry/backend"]
    H --> J["Span / trace exporter/backend"]
```

This is a **role** diagram, not a guarantee of internal method call ordering across all Spring Modulith versions. Without a bridge/exporter, observations may still be instrumented but **will not automatically appear** in Zipkin, Jaeger, or Grafana Tempo.

## 3. What Does the Default Convention Do?

### 3.1. `DefaultModulithObservationConvention.INSTANCE`

According to the current Spring Modulith Javadoc, `DefaultModulithObservationConvention` is an **enum**, not a regular class:

```java
// API illustration, not code to redeclare in your project
public enum DefaultModulithObservationConvention
        implements ModulithObservationConvention {
    INSTANCE
}
```

Methods such as `getName()`, `getContextualName(context)`, `getLowCardinalityKeyValues(context)`, `getHighCardinalityKeyValues(context)`, and `supportsContext(context)` are provided via the `ModulithObservationConvention` interface.

**The official documentation states that the default convention delegates its calls to `ModulithContext`.** Specifically, to obtain the display name or tags of a module invocation, data is pulled from that call's context rather than inferred from package names in business code.

Key point to remember: **there is no need to instantiate `new DefaultModulithObservationConvention()`**; as an enum singleton it uses `INSTANCE`. When an application has no custom convention bean, Spring Modulith has a mechanism to pick the framework default.

### 3.2. Default Observation Name: `module.invocations`

`ModulithContext.DEFAULT_CONVENTION_NAME` has the value:

```text
module.invocations
```

This is a **Micrometer-level observation name**, not an event class name or a Spring Boot Actuator URL. That name represents a category of instrumented operations when entering a module.

For example, a call to `InventoryManagement.reserve(...)` can create an observation named `module.invocations`, while the **contextual name** and tags indicate which module/method that observation belongs to.

Do not confuse these:

| Name | Source | Meaning |
| --- | --- | --- |
| `module.invocations` | Modulith module observation convention | Name of the observation for a module invocation |
| `module.events.published` | Spring Modulith event publication metrics | Aggregate counter of event publications |
| `module.events.published.ordering.OrderPlaced` | Per-event publication metric | Counter for a specific event type in a module |
| `/actuator/modulith` | Application Module Actuator | Endpoint returning JSON of the module model and dependencies |

These signals complement one another but are **not interchangeable**. For instance, an event counter value does not show which method inside a module was slow; conversely, a single request trace does not prove all events published over an hour.

### 3.3. Contextual Name Derived from `ModulithContext`

In `ModulithObservationConvention`, the default method:

```java
String getContextualName(ModulithContext context);
```

is used to set **the contextual name of an invocation**. Rather than assigning a fixed string to every observation, the value comes from `context.getContextualName()`.

This name helps trace viewers display module entry points with human-readable details. However, **do not hardcode a specific contextual name format** like `ModuleName#method` across all versions. How method signatures and module names are rendered can vary by version, invocation type, or custom conventions; inspect actual traces.

`getName()` and `getContextualName(...)` serve two different purposes: a stable name is used to classify observations; the contextual name helps identify **a specific operation**.

## 4. Default Tags: Low Cardinality and High Cardinality

An important part of a convention is classifying **key-values**. Micrometer distinguishes low-cardinality (bounded set of values) from high-cardinality (potentially many distinct values).

### 4.1. Low-Cardinality Keys

According to `ModulithObservations.LowKeys`, Spring Modulith defines these three keys:

| Key | Illustrative value | Interpretation |
| --- | --- | --- |
| `module.identifier` | `inventory` | Technical identifier of the application module |
| `module.name` | `Inventory` | Display name of the module |
| `module.invocation-type` | `bean` or `event listener` | Distinguishes bean calls from event listener invocations |

The **module identifier** does not necessarily match the display name or full package name. In systems with customized module detection/named interfaces, check `ApplicationModules` or `/actuator/modulith` for the actual identifier.

`module.invocation-type` describes **the kind of instrumentation point**, not whether a listener succeeded or how many times a bean was called. Actual values should be read from your environment/version; the docs describe the two categories `bean` and `event listener`.

### 4.2. High-Cardinality Key

`ModulithObservations.HighKeys` defines:

| Key | Illustrative value | Interpretation |
| --- | --- | --- |
| `module.method` | `reserve` or a method representation with class/signature info | Method executed at the module API |

This separation is intentional:

- The three low keys have value sets tied to the number of modules and invocation types—typically small and suitable as labels for aggregating metrics.
- `module.method` can take more values and is classified as **high cardinality**; to use method details when investigating **a single trace**, inspect span attributes rather than arbitrarily promoting it into low-cardinality metric tags.
- The exact value of `module.method` may depend on how Spring Modulith formats methods and proxy invocations. Do not assume it is always just a simple name like `reserve`.

**Warning:** high cardinality does not mean you should put method arguments, `orderId`, email addresses, tokens, or sensitive data into observations. Method identity is technical metadata; request/user data risks data exposure and series explosion if used as metric tags.

### 4.3. Default Data Summary Diagram

```mermaid
flowchart LR
    A["ModulithContext"] --> B["Name: module.invocations"]
    A --> C["Contextual name<br/>from context"]
    A --> D["Low keys"]
    A --> E["High keys"]
    D --> D1["module.identifier"]
    D --> D2["module.name"]
    D --> D3["module.invocation-type"]
    E --> E1["module.method"]
    B --> F["Observation"]
    C --> F
    D --> F
    E --> F
```

You do not need to write any extra code for the key-values table above if your goal is simply the default convention. That is one of the designed benefits of using Spring Modulith observability.

## 5. What Data Does `ModulithContext` Hold?

The Javadoc describes `ModulithContext`'s constructor as taking three objects:

```java
// Signature shown to explain the API
ModulithContext(
        ObservedModule module,
        MethodInvocation invocation,
        Environment environment);
```

Methods providing related information:

| API | Meaning |
| --- | --- |
| `getModule()` | Observed module |
| `getInvocation()` | Method invocation that triggered the observation |
| `getApplicationName()` | Application name from the environment, may be `null` |
| `getContextualName()` | Contextual name built for the invocation |
| `getLowCardinalityValues()` | Low-cardinality key-values |
| `getHighCardinalityValues()` | High-cardinality key-values |

Example showing how `ModulithObservationConvention` can delegate directly:

```java
// Illustrating delegation; not something you configure yourself:
String name = ModulithContext.DEFAULT_CONVENTION_NAME;
String contextualName = context.getContextualName();
var lowValues = context.getLowCardinalityValues();
var highValues = context.getHighCardinalityValues();
```

`context` in the example is a `ModulithContext` instance created by the framework for that execution, **not an application-wide static variable**. Different module calls can receive different contextual names and method metadata, while the observation name `module.invocations` remains stable.

**Runtime note:** if the application customizes how application modules are detected, that configuration must be present on the source/runtime classpath of the running app. Declaring customization only in tests can cause runtime metadata to differ from the module graph in test environments.

## 6. Example: Observing a Bean API Call Between Two Modules

Suppose we have a minimal package structure:

```text
com.example.shop
├── ShopApplication.java
├── ordering/
│   ├── OrderService.java
│   └── internal/OrderRepository.java
└── inventory/
    ├── InventoryManagement.java
    └── internal/StockRepository.java
```

### 6.1. Bean in the `inventory` Module API

```java
package com.example.shop.inventory;

import org.springframework.stereotype.Service;

@Service
public class InventoryManagement {

    public void reserve(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        // Learning example: a real system would check and update stock levels.
    }
}
```

### 6.2. `ordering` Calling the `inventory` API

```java
package com.example.shop.ordering;

import com.example.shop.inventory.InventoryManagement;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final InventoryManagement inventory;

    public OrderService(InventoryManagement inventory) {
        this.inventory = inventory;
    }

    public void placeOrder(String sku, int quantity) {
        inventory.reserve(sku, quantity);
        // Continue order placement business logic...
    }
}
```

If `ordering` and `inventory` are recognized by Spring Modulith as two modules, the `InventoryManagement` bean belongs to the exposed API, and the call passes through the interceptor, observability can record an observation for that invocation.

An **illustrative** dataset in a trace viewer:

```text
observation name:  module.invocations
contextual name:  <derived from ModulithContext>
traceId:          <trace-id from tracing backend>
spanId:           <span-id from tracing backend>
low keys:
  module.identifier:      inventory
  module.name:            Inventory
  module.invocation-type: bean
high keys:
  module.method:          <representation of reserve(...)>
```

Values in `<...>` are placeholders. Spring Modulith supplies the module/method info, while trace ID, span ID, operation name formatting, and how low/high attributes are displayed depend on your tracing stack.

### 6.3. What Do the Observation and Trace Show?

```mermaid
sequenceDiagram
    participant Client as HTTP client
    participant O as OrderService (ordering)
    participant P as Module API interceptor
    participant I as InventoryManagement
    participant T as Micrometer/Tracer

    Client->>O: placeOrder(...)
    O->>P: reserve(...)
    P->>T: Observation module.invocations starts
    Note over P,T: Convention reads ModulithContext<br/>to supply name + tags
    P->>I: reserve(...)
    I-->>P: Success or exception
    P->>T: Record outcome and stop observation
    P-->>O: Return / rethrow exception
```

This is a **conceptual** diagram for learning naming and metadata conventions; it does not depict every proxy/bean detail or guarantee full nested spans in all versions. Self-invocations, objects created via `new`, or beans outside the module API may bypass instrumentation points.

## 7. Do Bean Invocations and Event-Listener Invocations Use the Same Convention?

Spring Modulith observability serves multiple interaction styles at module boundaries. The same convention based on `ModulithContext` can distinguish invocation types via `module.invocation-type`.

Example:

| Scenario | `module.identifier` | `module.invocation-type` | Method metadata |
| --- | --- | --- | --- |
| `OrderService` calls `InventoryManagement.reserve(...)` | `inventory` | `bean` | Method receiving the stock reservation request |
| Listener in `notification` receives `OrderPlaced` | `notification` | `event listener` | Method handling `OrderPlaced` |

The distinguishing factor is **not** the `module.invocations` observation name, since that name can be used for both. What clarifies the communication style is the contextual name, the low-cardinality key `module.invocation-type`, and the high-cardinality metadata `module.method`.

With asynchronously executed event listeners, a listener may actually run yet its span may not connect directly to the original request's trace. **Observation conventions do not handle context propagation across `@Async`, executors, or message brokers on their own.** Carrying tracing context across depends on the libraries/instrumentation and how async execution is configured.

## 8. Adding Dependencies and Observing the Default Convention

### 8.1. Enabling Observability

If the project already manages compatible Spring Boot and Spring Modulith versions, use the Insight starter:

```kotlin
// build.gradle.kts
dependencies {
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight")
}
```

Or use only the module observability component:

```kotlin
dependencies {
    runtimeOnly("org.springframework.modulith:spring-modulith-observability-core")
}
```

The examples **omit versions** assuming the project uses a compatible BOM/dependency management. `spring-modulith-starter-insight` includes observability along with Module Actuator/Boot Actuator; you do not need to add observability core redundantly just to enable defaults again.

**Important:** the starter provides instrumentation infrastructure, **it does not install a tracing backend**. To view spans, you need a Micrometer Tracing bridge, exporter, and backend (such as OpenTelemetry/OTLP, Zipkin, or another system compatible with your Spring Boot version).

### 8.2. Exposing Appropriate Actuator Endpoints

For a test environment:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health, metrics, modulith
```

After startup:

```bash
curl -sS http://localhost:8080/actuator/modulith
curl -sS http://localhost:8080/actuator/metrics
```

- `/actuator/modulith` returns the module model, helping verify identifiers and the `ordering → inventory` relationship.
- `/actuator/metrics` lists registered meters; if observations have a matching meter handler, you can find the meter group related to `module.invocations`.
- **There is no default `/actuator/traces` endpoint** for viewing raw spans merely from adding Spring Modulith; use a tracing backend to browse traces.

If `module.invocations` does not appear in `/actuator/metrics` yet, do not assume the convention is broken: there may have been no instrumented calls yet, or a meter handler, registry, or observation config may be missing. Likewise, seeing a meter does not mean spans have been exported.

### 8.3. Tracing Sampling and Context

In some Spring Boot versions, you can use a configuration **intended for learning environments**:

```yaml
management:
  tracing:
    sampling:
      probability: 1.0
```

This setting simply helps retain traces when tracing infrastructure is properly configured. Do not use 100% sampling by default in high-traffic production; balance cost, data sensitivity, and observability needs.

When `inventory` is invoked inside another thread, `CompletableFuture`, or message handler, whether the span gets the right trace parent also depends on **context propagation**, not the convention alone.

## 9. When Should You Change the Default Convention?

The default works well when you want standard names and tags to filter by module. Customize only when you have a **clear reason**, such as aligning contextual names with an operations team's display standard or needing to adjust key-values to match a unified contract.

Spring Modulith allows registering a **`ModulithObservationConvention` Spring bean**:

```java
package com.example.shop.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithContext;
import org.springframework.modulith.observability.ModulithObservationConvention;

@Configuration(proxyBeanMethods = false)
class ModuleObservationConfiguration {

    @Bean
    ModulithObservationConvention observationConvention() {
        return new ModulithObservationConvention() {

            @Override
            public String getContextualName(ModulithContext context) {
                // Keep default content and add a prefix for display.
                return "shop/" + context.getContextualName();
            }
        };
    }
}
```

This is **an example illustrating an intentional change**, not configuration required for the default convention to work. Because the interface has default methods, other methods such as `getName()`, `getLowCardinalityKeyValues(...)`, and `getHighCardinalityKeyValues(...)` continue using default behavior if not overridden.

Because the code references the Spring Modulith API at compile time, you must include the **`spring-modulith-observability-api`** artifact on the compile classpath:

```kotlin
dependencies {
    implementation("org.springframework.modulith:spring-modulith-observability-api")
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight")
}
```

You do not need a custom bean just to "enable" tracing. A convention bean changes metadata; exporting spans requires a matching tracer/exporter/backend.

### 9.1. Do Not Accidentally Break the Metric Contract

If you override `getName()`, you may alter the logical observation/metric name that dashboards rely on. If you override low-cardinality keys, you may drop `module.identifier` or important classification labels. Some precautions:

1. **Keep the name `module.invocations` unless there is an explicit requirement to change it.**
2. **Keep useful low keys**: `module.identifier`, `module.name`, `module.invocation-type`, unless a dashboard migration plan is already in place.
3. Do not add `orderId`, `userId`, email addresses, account numbers, or tokens to low-cardinality tags.
4. If adding high-cardinality attributes is necessary, review retention/security boundaries before sending them to a tracing backend.
5. Check system filters/handlers: a new convention does not guarantee every tag is exported to every backend.

### 9.2. Do Not Confuse with `ModulithEventMetricsCustomizer`

These are two distinct extension points:

| Need | Appropriate extension point |
| --- | --- |
| Adjust observation name, contextual name, or tags of a module invocation | `ModulithObservationConvention` |
| Add business tags to **the publication counter of a specific event type** | `ModulithEventMetricsCustomizer` |
| Adjust how modules are detected and exposed | Module detection configuration / module API |
| Ensure durable event processing, track completion/retries | Event Publication Registry |
| Propagate trace context across threads/messages | Context propagation and instrumentation of the respective stack |

If you want to count `OrderPlaced` events by `channel=web`, you **do not necessarily** need to change the observation convention for all module calls. Consider the event counter customizer instead. Only look at `ModulithObservationConvention` if you want to change how a module entry span is represented.

## 10. Process for Verifying the Default Convention

Suppose the `shop` application has an order-creation request calling from `ordering` to `inventory`:

1. **Verify module detection.** Call `/actuator/modulith` to confirm Spring Modulith detects `ordering` and `inventory` as expected.
2. **Enable instrumentation.** Ensure `spring-modulith-observability-core` or Insight is on the runtime classpath.
3. **Enable an exporter if viewing spans.** Configure a Micrometer Tracing bridge, sampling, exporter, and backend compatible with your Boot version.
4. **Trigger a real request.** Call a business endpoint that causes `OrderService` to use an API bean of `inventory`.
5. **Locate the module observation/span.** In the trace viewer, find the operation belonging to `inventory` and inspect `module.identifier`, `module.invocation-type`, and `module.method`.
6. **Verify naming.** Confirm the observation name matches the default `module.invocations` if the backend exposes that field; contextual name comes from the corresponding context.
7. **Check metrics if a meter handler is present.** Look for meters created from module observations in `/actuator/metrics`; do not assume every observation always produces a timer with the same name in every environment.
8. **Test a listener call.** If there is an instrumented event listener, verify how `module.invocation-type` changes and whether trace context stays connected when the listener runs asynchronously.

### 10.1. Diagnostic Table

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Graph exists but no module spans | The graph describes structure; calls may not be instrumented/traced | Verify request, API bean, tracing dependencies, and sampling |
| `module.identifier` does not match expected name | Module detection or identifier differs from package assumption | Read `/actuator/modulith`, check module source/config |
| `module.method` missing from metric tags | It is a **high-cardinality key**, not a metric label by default | Check span attributes; do not force it into low keys just to emit metrics |
| `module.invocations` found but no traces | Meter handler may work while exporter/tracing is not ready | Check bridge, exporter endpoint, backend, and sampling |
| Trace has spans but contextual name differs from example | Format depends on implementation or a custom convention exists | Inspect span metadata and `ModulithObservationConvention` beans |
| Listener trace detaches from original trace | Context lost across `@Async`, executor, broker, or insufficient instrumentation | Check capture/restore or inject/extract of tracing context |
| Adding a custom convention makes dashboards lose data | Name/tags changed | Compare old/new contract; roll back or migrate dashboards |
| Unusual spike in time series count | A dynamic tag/ID was placed into low-cardinality keys | Bound cardinality, filter sensitive data, review overrides |
| Cannot access `/actuator/modulith` | Endpoint not exposed, different port/base path, blocked by security | Check Actuator config and admin permissions |

## 11. Self-Check Exercises

**Exercise 1.** An illustrative span has:

```text
module.identifier      = inventory
module.name            = Inventory
module.invocation-type = bean
module.method          = reserve
```

Question: Which three fields are low cardinality as defined by Spring Modulith, and which one is high cardinality?

**Hint:** `module.identifier`, `module.name`, and `module.invocation-type` are low keys; `module.method` is a high key.

**Exercise 2.** A development team wants to change the observation name of all module invocations from `module.invocations` to `shop.module.invocations`. What should they keep in mind?

**Hint:** This is a convention change that can impact metrics, dashboards, queries, and any instrumentation relying on the old name. Consider keeping the default name and changing only the contextual name if the goal is readable display.

**Exercise 3.** The `module.events.published.ordering.OrderPlaced` counter increases, yet `module.invocations` cannot be found in the tracing backend. Can we conclude Spring Modulith is broken?

**Hint:** No. Event publication counters and module observations/spans are different signals. Check whether the request passes through an instrumentation point, tracing bridge/exporter, sampling, and context propagation.

**Exercise 4.** Should you put `orderId` into a low-cardinality key so you can query "all observations for order A"?

**Hint:** Not appropriate: ID values have very high cardinality and can be sensitive data. Use trace correlation or controlled logging/tracing mechanisms; avoid putting business IDs into metric labels.

## 12. Conclusion

**Spring Modulith's default convention** is the rule set supplied by `DefaultModulithObservationConvention.INSTANCE`, which **delegates metadata to `ModulithContext`**. In current API releases:

- The default observation name is **`module.invocations`**.
- **Low-cardinality keys:** `module.identifier`, `module.name`, `module.invocation-type`.
- **High-cardinality key:** `module.method`.
- The contextual name is derived from `ModulithContext` and can vary per instrumented module/method.
- It can be customized via a `ModulithObservationConvention` bean, though not required; keep the naming/tagging contract stable and verify with live telemetry.

With this convention, development teams can relate the **module graph and Actuator** to **spans/traces** of module calls, while avoiding confusion with **event publication metrics** or **context propagation** issues in asynchronous threads.

### References

- [Spring Modulith — Production-ready Features: Observing Application Modules and Conventions](https://docs.spring.io/spring-modulith/reference/production-ready.html): module instrumentation, tag keys, and default convention delegation.
- [Spring Modulith — `ModulithObservationConvention` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservationConvention.html): default methods and `ModulithContext` scope.
- [Spring Modulith — `DefaultModulithObservationConvention` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/support/DefaultModulithObservationConvention.html): enum singleton `INSTANCE`.
- [Spring Modulith — `ModulithContext` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithContext.html): default name, method invocation, contextual name, low/high key-values.
- [Spring Modulith — `ModulithObservations.LowKeys`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservations.LowKeys.html) and [HighKeys](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservations.HighKeys.html): key listings.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer Observation, metrics/tracing handlers, and backend integration.
