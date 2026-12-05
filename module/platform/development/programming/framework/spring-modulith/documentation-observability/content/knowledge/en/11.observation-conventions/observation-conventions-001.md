# What Is ModulithObservationConvention

## 1. Why Do We Need an Observation Convention for Application Modules?

A Spring Boot application using **Spring Modulith** may consist of application modules such as `orders`, `payments`, `inventory`, and `notifications`. When a user places an order, the request enters the `orders` module, calls the API of `payments`, and then publishes an event for `inventory` to consume. To verify the modular architecture while the application is running, the development team needs to know **which module boundaries the call crosses**, how long execution takes, and what information is attached to metrics/traces.

Spring Modulith integrates **Micrometer Observation** to record entry points into application modules. Each observation can carry a name, a display name in tracing, and key-value pairs describing the module. When you want to standardize naming or add controlled attributes, you use **`ModulithObservationConvention`**.

This is the opening topic of the **Observation convention** chapter in the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** learning module: using Spring Modulith to generate module boundary documentation, inspect the module graph via Actuator, and track event metrics, tracing, and context propagation to compare architecture with runtime interactions.

After this lesson, you will be able to:

- Explain what `ModulithObservationConvention` is and how it relates to `ModulithContext` and Micrometer `ObservationConvention`.
- Distinguish observation **name**, **contextual name**, low-cardinality key-values, and high-cardinality key-values.
- Understand how Spring Modulith generates metadata for **module entry observations** by default.
- Register a custom convention as a Spring bean, preserve default tags, and add tags with a bounded set of values.
- Identify the difference between a custom convention for module entry and `ModulithEventMetricsCustomizer` for domain events.
- Verify the effect using traces, Actuator metrics, and comparison against the module graph, including when asynchronous processing is involved.

## 2. Concept and Position in Micrometer

In Spring Modulith 2.x, **`ModulithObservationConvention` is an interface** in the package:

```text
org.springframework.modulith.observability.ModulithObservationConvention
```

This interface extends:

```java
ObservationConvention<ModulithContext>
```

in Micrometer. In other words, it is **a contract for defining observation conventions at module boundaries**, specialized with a `ModulithContext` containing the context of the module call.

Instead of writing instrumentation code manually in every service, Spring Modulith can intercept **Spring components belonging to an application module's API**. From there, the framework creates an observation. The convention determines how the observation is **named** and **tagged with metadata**, while Micrometer observation handlers and tracers/exporters decide how that data is measured or exported.

```mermaid
flowchart LR
    A["Call to a module's Spring bean API"] --> B["Spring Modulith interceptor"]
    B --> C["ModulithContext"]
    C --> D["ModulithObservationConvention"]
    D --> E["Micrometer Observation"]
    E --> F["Meter observation handler"]
    E --> G["Tracing handler"]
    F --> H["Metrics registry / Actuator"]
    G --> I["Tracer / exporter / trace backend"]
```

The diagram illustrates **roles**, not the internal ordering of every callback. `ModulithObservationConvention` does not generate the module graph, does not create HTTP endpoints, and does not configure exporters itself. It is the customization point for **observation metadata** produced by Modulith's instrumentation.

### 2.1. Distinguishing Commonly Confused Concepts

| Concept | Primary responsibility | Example |
| --- | --- | --- |
| `Observation` | Represents an observed unit of work, with a start/stop lifecycle and error recording capability. | A call to `inventory.reserve(...)` |
| `ModulithContext` | Carries the call context: the observed module, method invocation, and related attributes. | Module `inventory`, bean invocation |
| `ModulithObservationConvention` | Defines the observation's name and key-values from that context. | Contextual name, `module.identifier`, grouping tag |
| `ObservationHandler` | Converts the observation lifecycle into signals, such as a timer or span. | Meter handler, tracing handler |
| `MeterRegistry` | Registers and stores meters within the application scope before export. | Counter, timer, tags |
| Tracer/exporter | Creates and exports spans/traces to a monitoring system. | OpenTelemetry/OTLP |

By separating responsibilities, you can change how spans are named or group modules by function without duplicating tracing logic across application services.

## 3. Methods of ModulithObservationConvention

The Spring Modulith 2.2 Javadoc shows that the interface has the following **default** methods:

| Method | Controlled value | Practical meaning |
| --- | --- | --- |
| `getName()` | Technical observation name, usually stable. | Used as the meter/observation name, e.g., default `module.invocations`. |
| `getContextualName(ModulithContext)` | Descriptive operation name in context. | Helps trace viewers identify which segment is running. |
| `getLowCardinalityKeyValues(ModulithContext)` | Tag pairs with a bounded number of values. | Can participate in metrics and traces. |
| `getHighCardinalityKeyValues(ModulithContext)` | Attribute pairs with higher value diversity. | Useful for traces; avoid putting into metric labels. |
| `supportsContext(Observation.Context)` | Determines compatible context. | Applies the convention only to matching `ModulithContext` instances. |

**Observation name** and **contextual name** are different:

- **`getName()`** is a stable name used to classify observations of the same kind. The default value `ModulithContext.DEFAULT_CONVENTION_NAME` is `module.invocations` in the referenced API line. If you change it, dashboards or monitoring rules matching the meter name may need to be updated accordingly.
- **`getContextualName(context)`** is a human-readable label for a specific action in a trace. It can be expressed in terms of module/operation; you should not embed secrets or per-request IDs in the name.
- **Key-values** are structured metadata queryable by field, rather than just a display name string. When you need to filter spans of the `inventory` module, use `module.identifier`; there is no need to parse the contextual name string.

### 3.1. Low-Cardinality and High-Cardinality

Micrometer Observation distinguishes two groups of key-values:

| Group | Suitable data | Where is it used? | What to avoid |
| --- | --- | --- | --- |
| **Low cardinality** | `module.identifier=orders`, `module.invocation-type=bean`, `module.group=commerce` | Metrics and tracing depending on handlers | Do not use arbitrary user/request IDs as tags. |
| **High cardinality** | Method/operation with more values, permissible diagnostic metadata. | Usually in trace attributes | Not safe by default for PII; access control is still required. |

**Cardinality** is the number of value combinations a metric can have. For example, with 5 modules, 2 invocation types, and 3 business groups, the theoretical upper bound is `5 × 2 × 3 = 30` combinations before other tags. However, if you add a `requestId` with 100,000 values, that number can grow enormously.

Micrometer meter handlers use **low-cardinality key-values** as metric tags. High-cardinality key-values are typically suitable for enriching tracing context, yet they still incur storage costs and exposure risks if left uncontrolled. **Do not use `userId`, `requestId`, `traceId`, or `orderId` as a low-cardinality metric tag.**

## 4. Default Data from ModulithContext

Spring Modulith provides the default implementation `DefaultModulithObservationConvention`. According to the official documentation, this implementation **delegates its methods to `ModulithContext`**. As a result, built-in conventions derive metadata directly from the module model and the actual invocation.

`ModulithContext` provides the following notable methods:

| API | Description |
| --- | --- |
| `getModule()` | The module whose call is being observed; an `ObservedModule` instance. |
| `getInvocation()` | Method invocation at the module entry point. |
| `getApplicationName()` | Application name if configuration can supply it. |
| `getContextualName()` | Default contextual display name. |
| `getLowCardinalityValues()` | Key-value pairs with a bounded set of values. |
| `getHighCardinalityValues()` | Attributes with higher diversity. |

In a **module entry span**, the Spring Modulith documentation lists:

| Tag | Purpose | Grouping in API docs |
| --- | --- | --- |
| `module.identifier` | Logical identifier of the module being invoked. | Low |
| `module.name` | Display name of the module. | Low |
| `module.invocation-type` | Invocation type, such as bean or event listener. | Low |
| `module.method` | Method executed at the module entry point. | High |

Illustrative example:

```text
Observation:
  name = "module.invocations"
  contextualName = "inventory"       # Illustrative; actual name depends on the convention
  low:
    module.identifier = inventory
    module.name = Inventory
    module.invocation-type = bean
  high:
    module.method = reserve(...)
```

This is **not a dump from a real application**. Contextual names, method formatting, and span display structure may differ across versions and tracing backends. The key takeaway is that the tags identify **the module being observed**, while `traceId`/`spanId` correlate operations within a journey.

### 4.1. Why Preserve Defaults?

The keys `module.identifier`, `module.name`, and `module.invocation-type` are standardized by Modulith, making dashboards and traces easy to correlate with the module graph. If a custom convention returns a completely new set of key-values and forgets to retain the default keys, operators may lose the module information needed for filtering.

When you only want to add a module group, you should **take the default key-values and append a new key-value**. When you only want to change the contextual name, override only `getContextualName(...)` and let the remaining default methods operate as usual.

## 5. Adding Dependencies to Use a Custom Convention

With **Spring Modulith 2.x**, application code references the `ModulithObservationConvention` interface at compile time, while the instrumentation infrastructure can be pulled in at runtime. Example in Gradle Groovy DSL:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'

    // API used in the Java code of the custom convention.
    implementation 'org.springframework.modulith:spring-modulith-observability-api'

    // Runtime implementation that instruments application modules.
    runtimeOnly 'org.springframework.modulith:spring-modulith-observability-core'

    // Add a tracer/exporter depending on the Spring Boot version and desired backend.
}
```

The example assumes the project already configures Spring Boot and a **compatible Spring Modulith BOM**. If you already use `spring-modulith-starter-insight`, that starter pulls in core and Actuator; when source code references the API, you still need to ensure the API artifact is on the compile classpath. Do not mix artifacts from 1.x/2.x lines that have different naming schemes.

To view traces in Zipkin, Tempo, or Jaeger, you must add a tracer/exporter and configure the corresponding connection, such as OpenTelemetry/OTLP according to the Spring Boot version in use. Adding only Modulith dependencies does not automatically turn observations into searchable traces in a backend.

## 6. Java Example: Defining a Safe Convention

Suppose a dashboard needs to group the `orders` and `payments` modules as `commerce`, and other modules as `other`. These two group values are **fixed** and do not come from user input.

### 6.1. Create the Implementation Class

```java
// com/example/shop/observability/ShopModulithObservationConvention.java
package com.example.shop.observability;

import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;
import org.springframework.modulith.observability.ModulithContext;
import org.springframework.modulith.observability.ModulithObservationConvention;

public final class ShopModulithObservationConvention
        implements ModulithObservationConvention {

    @Override
    public String getContextualName(ModulithContext context) {
        // Human-readable name, stable per module; do not insert orderId/requestId.
        return "module " + context.getModule().getIdentifier() + " entry";
    }

    @Override
    public KeyValues getLowCardinalityKeyValues(ModulithContext context) {
        String moduleId = context.getModule().getIdentifier().toString();

        String group = switch (moduleId) {
            case "orders", "payments" -> "commerce";
            default -> "other";
        };

        // Keep module.identifier, module.name, module.invocation-type...
        return ModulithObservationConvention.super
                .getLowCardinalityKeyValues(context)
                .and(KeyValue.of("module.group", group));
    }
}
```

Key parts:

1. **`implements ModulithObservationConvention`**: the class acts as the convention for `ModulithContext`.
2. **`getContextualName(...)`**: changes the display label of the observation without changing the module name in metadata.
3. **`getLowCardinalityKeyValues(...)`**: reads the logical identifier from `ObservedModule` and maps it to a group with a bounded set of values.
4. **`ModulithObservationConvention.super.getLowCardinalityKeyValues(context)`**: preserves Spring Modulith's built-in key-values and appends `module.group`.
5. Do not override `getName()` or `getHighCardinalityKeyValues(...)` unless required, thereby keeping the technical naming and default metadata intact.

The example uses modern Java `switch` syntax; adjust it to the Java version supported by your project if needed. `module.group` is an **application-defined** key, not a default tag published by Spring Modulith.

### 6.2. Register as a Spring Bean

```java
// com/example/shop/observability/ObservabilityConfiguration.java
package com.example.shop.observability;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithObservationConvention;

@Configuration(proxyBeanMethods = false)
class ObservabilityConfiguration {

    @Bean
    ModulithObservationConvention modulithObservationConvention() {
        return new ShopModulithObservationConvention();
    }
}
```

Ensure the configuration package is covered by Spring component scanning or explicitly imported, that the application has observability core on the runtime classpath, and that only the intended convention is provided under the selection mechanism. According to the Spring Modulith reference, **registering a bean of type `ModulithObservationConvention`** is how the framework picks up a custom convention.

**Expected result** for the `inventory` module entry observation: retains `module.identifier=inventory`, `module.name`, and `module.invocation-type`, and adds `module.group=other`. For `orders` and `payments`, the value is `commerce`. The contextual name takes the form `module inventory entry`. The final output depends on the actual instrumentation and configured handlers/exporters.

### 6.3. When Should You Change getName()?

The `getName()` method can change the observation name, for example from `module.invocations` to a custom name. This can affect **meter names, dashboard queries, recording rules, and alerts**. To avoid breaking existing tooling, we **do not change** `getName()` in the example.

If you must change it, manage the change as an operational contract: document old/new names, deploy dashboard updates in sync, and verify metrics/traces in the backend. Changing the `getContextualName(...)` display format is usually less disruptive to technical queries, though it still needs to be verified with your actual tracer.

## 7. Distinguishing ModulithObservationConvention and ModulithEventMetricsCustomizer

Both APIs live in Spring Modulith's observability support, but they **target different signals**:

| API | Customization target | Suitable example |
| --- | --- | --- |
| `ModulithObservationConvention` | **Observations of calls at application module boundaries** (`ModulithContext`). | Setting contextual name; adding `module.group` to module entry observations. |
| `ModulithEventMetricsCustomizer` | **Counters specific to each published domain event type**. | Adding `channel=web|mobile` to the `OrderPlaced` counter. |

In Spring Modulith, domain event counters include `module.events.published` (aggregate) and the per-event form `module.events.published.$moduleIdentifier.$simpleEventTypeName`. Event metrics have their own structure and customizer. **Changing `ModulithObservationConvention` does not mean custom tags will be added to every event counter**, and vice versa.

Example where `orders` publishes `OrderPlaced` and `inventory` handles it:

```mermaid
sequenceDiagram
    participant O as orders
    participant P as EventPublisher
    participant I as inventory listener
    O->>P: publish OrderPlaced
    Note over O,P: Publication metric measures events published by orders
    P--)I: dispatch OrderPlaced
    Note over I: Module entry observation identifies inventory
```

The publication metric can record `module.identifier=orders` (the module **publishing** the event), whereas the module entry span on the listener carries `module.identifier=inventory` (the module **being called/handling** it). Both values are accurate in the context of their respective signals.

## 8. Impact on Metrics and Tracing

### 8.1. Observing via Spring Boot Actuator

With Spring Boot Actuator and a suitable `MeterRegistry` configured, you can inspect meters:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics"
```

```bash
curl http://localhost:8080/actuator/metrics
curl http://localhost:8080/actuator/metrics/module.invocations
```

The second command relies on the default observation name `module.invocations`; it **only returns results when a meter with that name has actually been recorded**. If no interaction has crossed a module API yet, no meter handler is active, or the name was changed by a convention, the meter may not exist. Read the actual list of names from `/actuator/metrics` before drawing conclusions.

With the example configuration, when a timer meter is produced from a module entry observation, the low-cardinality tags are expected to include `module.group` alongside the default keys. However, if you want to query the `module.events.published` counter, you must check the independent event metrics; having a module entry timer does not tell you how many domain events were published.

### 8.2. Observing in a Tracing Backend

Illustrative trace example:

```text
Trace: POST /orders
  HTTP server span
    module orders entry
      attributes:
        module.identifier = orders
        module.group = commerce
    module payments entry
      attributes:
        module.identifier = payments
        module.group = commerce
    module inventory entry
      attributes:
        module.identifier = inventory
        module.group = other
```

In the tracing UI, you can filter by `module.identifier` or `module.group` when the backend stores and indexes those attributes. **Traces may be sampled**; not seeing a span does not prove that the module was never called. Parent/child relationships also depend on instrumentation and propagation along each thread.

### 8.3. Combining with the Module Graph for Architecture Verification

- **The module graph** generated by Spring Modulith Documenter or exposed at `/actuator/modulith` shows modules and dependencies that **can exist according to source code/runtime model**.
- **Module entry observations/spans** show a call that was **actually recorded** through a module entry point, along with metadata from the convention.
- **Event metrics** show the number of domain event publications, not confirmation that listeners completed.
- **Logging** adds concrete execution details or exceptions, and `traceId`/`spanId` can link logs to traces when tracing is configured.

Therefore, a convention helps **standardize how runtime signals are read per module**, making architectural comparison easier; it **does not verify valid dependencies on its own**. Structural verification still requires module tests, architecture checks via `ApplicationModules.verify()`, or equivalent tools.

## 9. Context Propagation in Asynchronous Processing

Domain event listeners are often executed using `@Async`, a dedicated executor, or a message broker. The observation/tracing context of the current thread can be lost when switching threads or crossing process boundaries:

1. The initial request creates a trace and module entry spans.
2. The publisher emits an event; the listener switches to another executor.
3. If the trace context is not propagated, the listener may start a new trace or lose its correlation ID with the original request.
4. The convention still describes **the module of the instrumented entry point**, but it does not automatically stitch `traceId` across threads or brokers.

On a compatible Spring Framework version, you can use `ContextPropagatingTaskDecorator` when configuring **the exact executor** running the listener:

```java
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
executor.setCorePoolSize(2);
executor.setMaxPoolSize(4);
executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
executor.initialize();
```

The snippet above is an example of configuring the executor; it does not yet register it with `@Async` or an event multicaster. For propagation to work, you must **ensure the listener actually uses this executor**. Across brokers or HTTP between processes, appropriate trace header injection/extraction integration is needed.

Propagating context does not mean per-request IDs should be put into low-cardinality tags. Tracing and correlation logs are the right places to follow a specific journey, with clear data policies and access controls.

## 10. Verifying a Custom Convention in an Application

Follow these steps on a sample application with `orders` and `inventory` modules:

| Step | Action | Expected outcome |
| --- | --- | --- |
| 1. Confirm runtime | Check core/Insight dependencies, Micrometer, and tracer/exporter if tracing is desired. | Instrumentation is enabled for the version in use. |
| 2. Register bean | Add `ShopModulithObservationConvention` and the `ModulithObservationConvention` bean. | Spring scans the configuration with no bean conflicts. |
| 3. Call module API | Issue a request passing through Spring bean APIs in `orders`/`inventory`. | Observations are recorded at the appropriate entry points. |
| 4. Check tags | Open Actuator metrics or traces. | Retains `module.identifier` and includes `module.group=commerce|other`. |
| 5. Check names | Compare contextual names before/after configuration. | Names like `module inventory entry` appear when the backend displays contextual names. |
| 6. Check scope | Publish a domain event and inspect the dedicated event counter. | The event publication counter does not automatically gain `module.group` just because the convention changed. |
| 7. Check async | Run an async listener and query trace/log correlation. | Context propagation can be correlated when the executor is configured properly. |
| 8. Check cardinality | Inspect the value set of `module.group`. | Only `commerce` or `other` appears, with no user/request IDs. |

### 10.1. Testing in Code

You can write a **unit test** for the convention by constructing a suitable `ModulithContext` in a test/module model environment, then asserting:

- `getContextualName(context)` produces a stable string per module.
- `getLowCardinalityKeyValues(context)` preserves default keys and appends `module.group` matching the identifier.
- New values belong only to the set `commerce|other`.
- No `requestId`, `userId`, or sensitive payload appears in low-cardinality tags.

Integration tests or live traces are still necessary if you want to confirm that the framework **selected the convention bean** and that instrumentation created observations as expected. You should not test only the mapper class and claim the metrics/tracing pipeline works.

## 11. Common Pitfalls

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Cannot import `ModulithObservationConvention` | Only `observability-core` on runtime, missing API on compile classpath; version mismatch. | Add `spring-modulith-observability-api` to `implementation` and check the BOM. |
| Custom bean has no effect | Configuration not scanned, core missing at runtime, bean conflict, or call does not go through an instrumented module API. | Verify bean/auto-configuration, module model, and actual call path. |
| Trace has HTTP span but no module entry span | No instrumentation on module API, missing tracer/exporter, or dropped by sampling. | Check core/Insight, pointcut, tracing handler/exporter, and sampling. |
| `module.identifier` disappears after customization | Overrode all low-cardinality key-values and forgot to keep defaults. | Delegate to the default method, then append additional tags. |
| `module.group` missing in `module.events.published` | Convention affects module entry observations, not event counters. | If you want to tag events separately, use `ModulithEventMetricsCustomizer` within its scope. |
| Series count grows rapidly | Putting `requestId`, `orderId`, `userId`, or free-form strings in low-cardinality tags/names. | Remove dynamic tags, use an allowlist, and check cardinality and backend retention. |
| Dashboard cannot find `module.invocations` | Overrode `getName()`, meter not yet created, or backend normalizes names. | Read actual meter names and update queries in a controlled manner. |
| Listener is not in the same trace as publisher | Async executor/broker does not propagate trace context. | Configure propagation on the right executor or transport. |
| Wrong module group after refactor | Identifier changed or group mapping rule was not updated. | Cross-check the module graph and add mapping tests. |

## 12. Checklist for Designing a Good Observation Convention

| Question | Criterion |
| --- | --- |
| Is a custom convention really needed? | Customize only when default naming/tags do not meet a clear observability need. |
| Is the observation name stable? | Prefer keeping the default `getName()`; if changed, manage impact on dashboards. |
| Are default key-values preserved? | Keep `module.identifier`/`module.name`/`module.invocation-type` when adding metadata. |
| Are low-cardinality tags bounded? | No user ID, order ID, request ID, token, or arbitrary strings. |
| Is the contextual name clear? | Reflects the action/module and contains no payload or sensitive data. |
| Are module observations distinguished from event metrics? | Do not expect a custom convention to affect publication counters automatically. |
| Verified through real handlers? | Verify in Actuator/tracing backend, not just by seeing the bean in the context. |
| Considered asynchronous execution? | Verify context propagation when listeners/workers switch threads. |
| Are access permissions appropriate? | Metrics, traces, and Actuator/module graph should only be viewable by authorized users. |

## 13. Key Takeaways

**`ModulithObservationConvention` is the interface for standardizing observation metadata at application module boundaries**, operating on `ModulithContext` and inheriting Micrometer conventions. It lets you customize the observation name, contextual name, and low/high-cardinality key-values. By default, Spring Modulith already provides `DefaultModulithObservationConvention` and useful module attributes.

When extending it, register a Spring bean of type `ModulithObservationConvention`, **preserve the default tags**, and add only stable values. Use the module graph/Actuator to understand structure, event metrics to measure event publications, module entry spans and tracing to see runtime interactions, and context propagation to link asynchronous steps. That is how conventions support verifying modular architecture while a Spring Boot application runs.

## References

- [Spring Modulith 2.2 — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module entry observability, tags, and registering a `ModulithObservationConvention` bean.
- [Spring Modulith — ModulithObservationConvention API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservationConvention.html): interface, methods, and generic context.
- [Spring Modulith — ModulithContext API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithContext.html): module, invocation, default name, and key-values.
- [Spring Modulith — DefaultModulithObservationConvention API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/support/DefaultModulithObservationConvention.html): default implementation.
- [Spring Modulith — ModulithObservations.LowKeys API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservations.LowKeys.html): list of low-cardinality keys.
- [Micrometer — Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): ObservationContext, ObservationConvention, handlers, and low/high cardinality.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): configuring tracers/exporters, sampling, and context propagation.

> **Version scope:** The examples use Spring Modulith 2.x and compatible Micrometer APIs, with dependencies managed via the project's BOM. Tag names, meter names, export behavior, and backend display must be verified against a live run. This lesson belongs to STEP 4; technical content review will be performed in the next QA step.
