# Delegation to `ModulithContext`

## 1. The Problem: Who Decides the Name and Tags of a Module Observation?

In a Spring Boot application using **Spring Modulith**, each *application module* owns its own business logic and public API. For example, `ordering` calls `payment` to process payment, then publishes `OrderPlaced` for `notification` to handle. Spring Modulith can detect these boundaries, expose the architecture at the `/actuator/modulith` endpoint, and create a Micrometer Observation when a call enters an instrumented module API.

When observing a call, the system needs to decide:

- Which stable name should the observation use for metric aggregation?
- Which contextual name should the span display so the module and method are easy to recognize?
- Which tags are **low cardinality** and can be used in metrics?
- Which attributes are **high cardinality** and better suited for traces?
- How can you customize part of the information **without losing the standard module tags**?

This is why understanding **delegation to `ModulithContext`** matters. According to the Spring Modulith documentation, the default implementation of `ModulithObservationConvention` **delegates its calls to methods on `ModulithContext`**. Rather than duplicating logic to extract the module name, invocation type, and method, the convention uses the data the context already knows.

This lesson belongs to the **Observation convention** chapter of `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY`. Its goal is to understand the mechanism that turns module boundary information into observable metadata, while keeping the exact relationships between the module graph, Actuator, event metrics, tracing, and context propagation clear. The content focuses on **Observation Convention and ModulithContext**, rather than re-explaining the entire Micrometer Observation API.

### Learning Objectives

After studying this lesson, you will be able to explain:

1. The roles of `ModulithObservationConvention` and `ModulithContext` in module-entry observations.
2. Where the convention's five key methods forward to.
3. What metadata the context provides and how low/high cardinality is divided.
4. How to register a custom convention as a Spring bean to append a tag while preserving defaults.
5. How to distinguish **metadata delegation** from **context propagation across threads**.
6. How to verify the result in metrics/tracing backends and avoid mistakes that alter telemetry semantics.

## 2. Runtime Context: Module-Entry Observations

Spring Modulith supports **application module observability**. When enabled, Spring components belonging to a module's API can be wrapped by an aspect/interceptor to record module entry points. The published observation type is:

~~~java
org.springframework.modulith.observability.ModulithObservations.MODULE_ENTRY
~~~

A module API call can produce:

~~~mermaid
sequenceDiagram
    participant O as ordering / OrderService
    participant I as Spring Modulith interceptor
    participant C as ModulithContext
    participant V as ModulithObservationConvention
    participant R as ObservationRegistry
    O->>I: payment.authorize(...)
    I->>C: module, invocation, environment info
    I->>V: retrieve name and KeyValues
    V->>C: delegation
    C-->>V: metadata
    V-->>I: name / tags
    I->>R: record observation
    Note over I,R: Corresponding handlers may create metrics or spans
    I-->>O: API call result
~~~

The diagram illustrates **component responsibilities**, not a claim about the exact internal method-call order across every version.

Three classes must be distinguished:

- **`ModulithContext`** holds information about the module and invocation being measured.
- **`ModulithObservationConvention`** determines which information becomes the observation's name and key/value metadata.
- **`ObservationRegistry` and handlers** manage the observation lifecycle; metrics/tracing handlers generate corresponding signals if configured.

A convention **does not open spans on its own**, does not export to Zipkin/Tempo, and is not a substitute for enabling instrumentation. It is the configuration point for **how observations created by the framework are named and tagged**.

## 3. What Is `ModulithContext`?

In Spring Modulith 2.2, the class:

~~~java
org.springframework.modulith.observability.ModulithContext
~~~

extends `io.micrometer.observation.Observation.Context`. It is a **specialized context for module-entry observations**. Its public constructor has the form:

~~~java
ModulithContext(
    ObservedModule module,
    MethodInvocation invocation,
    Environment environment
)
~~~

These three parameters show that **the context pulls data from the module entry point itself**, not from an arbitrary JSON payload or request header.

| Input parameter | Meaning |
| --- | --- |
| `ObservedModule module` | Object describing the application module being observed. |
| `MethodInvocation invocation` | Invocation at the instrumentation point, carrying the called method info. |
| `Environment environment` | Relevant Spring environment configuration, such as application name if declared. |

### 3.1. Public Methods

| Method | Role |
| --- | --- |
| `getModule()` | Returns `ObservedModule` to retrieve the module identifier and name. |
| `getInvocation()` | Returns the `MethodInvocation` attached to the observation. |
| `getApplicationName()` | Application name if configured; the API allows `null`. |
| `getContextualName()` | Contextual name of the observed module operation. |
| `getLowCardinalityValues()` | `KeyValues` set with a small value set suitable for grouping metrics. |
| `getHighCardinalityValues()` | `KeyValues` set with more distinct values, typically for trace context. |
| `DEFAULT_CONVENTION_NAME` | Default name constant for module-entry observations, e.g., `module.invocations` in Spring Modulith 2.2. |

`ObservedModule` also exposes APIs such as `getIdentifier()`, `getDisplayName()`, `getInvokedMethod(invocation)`, and `isEventListenerInvocation(invocation)`. The context combines this information to provide architecturally meaningful metadata.

Do not construct `ModulithContext` manually inside a service just to record an arbitrary operation. It is the context for **module-entry instrumentation**. For business steps inside a module, use a dedicated Micrometer `Observation` instead of faking a module entry.

### 3.2. Context Is Not the Full Module Map

`ModulithContext` is tied to **one specific observation**, not the entire dependency graph of the application. When you need to view all application modules and static relationships, use `ApplicationModules`, `Documenter`, or `/actuator/modulith`. The context identifies which module the currently instrumented invocation belongs to, so the observation carries the right identifying metadata.

## 4. How Does `ModulithObservationConvention` Delegate?

The interface:

~~~java
org.springframework.modulith.observability.ModulithObservationConvention
~~~

extends Micrometer's `ObservationConvention<ModulithContext>`. Starting in the Spring Modulith 2.2 API line, this interface provides **default implementations** for its main methods. The production-ready documentation explicitly states that the default implementation forwards calls to `ModulithContext`.

### 4.1. Delegation Mapping Table

| Convention method | Default value source / meaning |
| --- | --- |
| `supportsContext(Observation.Context)` | Applies only to contexts of type `ModulithContext`. |
| `getName()` | Stable name per `ModulithContext.DEFAULT_CONVENTION_NAME`. |
| `getContextualName(ModulithContext)` | Delegates to `context.getContextualName()`. |
| `getLowCardinalityKeyValues(ModulithContext)` | Delegates to `context.getLowCardinalityValues()`. |
| `getHighCardinalityKeyValues(ModulithContext)` | Delegates to `context.getHighCardinalityValues()`. |

This is a **conceptual table** of the default behavior in the version under study. It does not mean the convention must compute all that information using application code. The context itself holds the responsibility of interpreting metadata from the module and invocation.

Diagram:

~~~mermaid
flowchart TB
    I["ModulithObservationConvention"]
    S["supportsContext(context)"]
    N["getName()"]
    C["getContextualName(context)"]
    L["getLowCardinalityKeyValues(context)"]
    H["getHighCardinalityKeyValues(context)"]
    X["ModulithContext"]
    X1["DEFAULT_CONVENTION_NAME"]
    X2["getContextualName()"]
    X3["getLowCardinalityValues()"]
    X4["getHighCardinalityValues()"]
    I --> S
    I --> N --> X1
    I --> C --> X2
    I --> L --> X3
    I --> H --> X4
    S -->|"type check"| X
    X --> X2
    X --> X3
    X --> X4
~~~

### 4.2. Why Design Delegation This Way?

If the default convention repeated the logic of inspecting the module object and parsing `MethodInvocation` in multiple places, inconsistencies could easily creep in: span names, module tags, or methods might be interpreted differently. When **the context is the single source of truth**, custom conventions can reuse the values already prepared by the framework.

This design also lets application authors override only what they need:

- Want to add a fixed tag with few values? Override `getLowCardinalityKeyValues(...)` and **append to the default set**.
- Want to display span names following an internal convention? Override `getContextualName(...)`, while considering keeping the name generated by the context.
- Want to add attributes for traces? Inspect `getHighCardinalityKeyValues(...)` alongside your data policy.
- Have no new requirements? Use the default convention and avoid writing extra configuration code.

## 5. Which Keys Does the Context Provide?

A crucial part of customization is not confusing **Micrometer Observation key groups**. The Spring Modulith Java API publishes enums describing module-entry keys.

### 5.1. Low-Cardinality Keys

`ModulithObservations.LowKeys` contains:

| Enum key | Observation tag name | Meaning |
| --- | --- | --- |
| `MODULE_IDENTIFIER` | `module.identifier` | Module identifier, such as `ordering` or `payment`. |
| `MODULE_NAME` | `module.name` | Display name of the application module. |
| `INVOCATION_TYPE` | `module.invocation-type` | Module entry type, such as `bean` or `event listener`. |

These are relatively stable dimensions, sensible for grouping observations by the same module or invocation type. They are not order IDs, user IDs, or payload values unique to each execution.

### 5.2. High-Cardinality Keys

`ModulithObservations.HighKeys` publishes:

| Enum key | Observation tag name | Meaning |
| --- | --- | --- |
| `MODULE_METHOD` | `module.method` | Method executed at the module entry point. |

Accordingly, per the **Spring Modulith 2.2 API classification**, `module.method` belongs to **high-cardinality keys**, even though some tracing backends may display it next to other attributes. Do not assume every tag appearing on a span becomes a metric label. Metrics handlers and tracing handlers treat metadata differently.

Summary:

~~~text
ModulithContext
  low cardinality:
    module.identifier
    module.name
    module.invocation-type
  high cardinality:
    module.method
~~~

### 5.3. `getApplicationName()` Does Not Imply a Default Tag

`ModulithContext` can read the application name via `getApplicationName()`. This value may be `null` and may participate in constructing the contextual name, depending on implementation. However, **you should not assume `spring.application.name` is a standard Spring Modulith low-cardinality tag just because the context has this getter**.

When you need to group by application name, check the conventions and resource attributes of your current tracing/metrics stack first before deciding whether a custom tag is needed.

## 6. Practical Example: Keeping Default Metadata and Adding a Tag

Suppose the `ordering` module calls `payment` to process payment:

~~~mermaid
flowchart LR
    O["ordering"]
    P["payment"]
    N["notification"]
    O -->|"calls payment API"| P
    N -->|"references OrderPlaced listener"| O
~~~

This is a **structural dependency** graph. Whenever runtime execution hits an instrumented API, the corresponding context generates metadata so spans/metrics identify the module and invocation. We want to add a business tag **`product.area=commerce`** to **module-entry observations** so dashboards gain an extra stable classification dimension.

### 6.1. Minimal Dependencies

Gradle Kotlin DSL example in a project using compatible Spring Boot and Spring Modulith versions managed by a BOM/plugin:

~~~kotlin
dependencies {
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight")

    // Compile scope needed because application Java code imports the convention API.
    implementation("org.springframework.modulith:spring-modulith-observability-api")

    // Needed only when exporting metrics to Prometheus.
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
~~~

`spring-modulith-starter-insight` brings in Actuator support and Spring Modulith observability. To view traces in Zipkin, Grafana Tempo, or another backend, configure the corresponding **Micrometer Tracing bridge, exporter, and tracing backend**. A convention does not build the trace export pipeline on its own.

### 6.2. A Custom Convention Bean Adding a Low-Cardinality Tag

~~~java
package com.example.shop;

import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithContext;
import org.springframework.modulith.observability.ModulithObservationConvention;

@Configuration(proxyBeanMethods = false)
public class ObservationConventionConfiguration {

    @Bean
    ModulithObservationConvention moduleObservationConvention() {
        return new ModulithObservationConvention() {

            @Override
            public KeyValues getLowCardinalityKeyValues(ModulithContext context) {
                return ModulithObservationConvention.super
                    .getLowCardinalityKeyValues(context)
                    .and(KeyValue.of("product.area", "commerce"));
            }
        };
    }
}
~~~

The crux lies in the expression:

~~~java
ModulithObservationConvention.super.getLowCardinalityKeyValues(context)
    .and(KeyValue.of("product.area", "commerce"))
~~~

Calling `super` invokes the interface's **default delegation behavior**, so `module.identifier`, `module.name`, and `module.invocation-type` supplied by the context are retained. Then `and(...)` appends the new tag.

In Spring Modulith **2.2**, this works because the corresponding interface methods have `default` implementations. In other versions, consult the API/Javadoc for that release line before using `super` call syntax.

**Why choose `product.area=commerce`?** Fixed/bounded values provide clean grouping. If you used `orderId` or `customerId` as a low-cardinality tag, series count could grow per transaction and incur heavy costs.

### 6.3. Using `ModulithContext` Getters Directly

Another variant directly expresses the delegation semantics:

~~~java
@Override
public KeyValues getLowCardinalityKeyValues(ModulithContext context) {
    return context.getLowCardinalityValues()
        .and(KeyValue.of("product.area", "commerce"));
}
~~~

Both examples preserve the **default low-cardinality metadata set**, then append a tag. In this case, calling `ModulithObservationConvention.super...` has the advantage of clarity: the code relies on the convention's own default implementation rather than directly replicating its mapping to the context.

### 6.4. Customize Contextual Name Only with a Clear Reason

If you want spans to show an application prefix, you can override:

~~~java
@Override
public String getContextualName(ModulithContext context) {
    return "shop " +
        ModulithObservationConvention.super.getContextualName(context);
}
~~~

This snippet illustrates code **inside the anonymous convention in section 6.2**, not a standalone class. Contextual names can contain readable module/method names, but avoid adding per-instance values like order IDs to **span names**; per-request tracing details belong in span attributes where appropriate and permitted.

Avoid overriding `getName()` to return different names per module or per request without a clear requirement and review. A stable module-entry observation name affects generated metric sets and existing dashboards/alerts.

## 7. A Complete Illustration of Default Delegation

To visualize what data the convention's methods actually rely on, the following listing rewrites the **equivalent meaning** of the operations:

~~~java
// Illustrating delegation relationships, not source code copied from the library.
boolean supportsContext(Observation.Context context) {
    return context instanceof ModulithContext;
}

String getName() {
    return ModulithContext.DEFAULT_CONVENTION_NAME;
}

String getContextualName(ModulithContext context) {
    return context.getContextualName();
}

KeyValues getLowCardinalityKeyValues(ModulithContext context) {
    return context.getLowCardinalityValues();
}

KeyValues getHighCardinalityKeyValues(ModulithContext context) {
    return context.getHighCardinalityValues();
}
~~~

The code block above depicts **the methods conceptually**, not a Java class you can copy verbatim to compile. In real code, you must define the methods inside an appropriate class/interface with the corresponding imports. In practice, use the bean pattern from section 6.2 to avoid duplicating all default methods.

### 7.1. Why Not Recreate Metadata Manually?

An easy mistake is ignoring the context and attaching arbitrary labels:

~~~java
// Anti-pattern: replaces all default tags with a single new tag.
@Override
public KeyValues getLowCardinalityKeyValues(ModulithContext context) {
    return KeyValues.of("product.area", "commerce");
}
~~~

If implemented like this, the `module.identifier`, `module.name`, and `module.invocation-type` tags normally provided by the system will no longer appear in **the key values returned by the convention**. Dashboards filtering by module lose critical metadata.

The right fix is starting from the default convention/context set and calling `.and(...)`. Preserving default metadata is valuable because those labels act as **the bridge between module structure and observed runtime behavior**.

### 7.2. Avoid Key Name Collisions

A custom tag should not reuse `module.identifier` or `module.name` with a different meaning. If you attach conflicting values for the same key, the outcome depends on how Micrometer and the backend handle duplicates, potentially breaking dashboards. Choose a clear namespace such as `product.area`, `business.channel`, or `operation.kind` with a bounded list of values.

## 8. Distinguishing Convention, Context, and Propagation

Two terms that are easily confused:

- **Delegation to `ModulithContext`**: a Java call during observation metadata creation, such as `getLowCardinalityKeyValues(ctx)` → `ctx.getLowCardinalityValues()`.
- **Context propagation**: transporting the current Micrometer/tracing context **across thread or process boundaries**, so spans and logs stay linked to the root trace.

These are two distinct mechanisms:

| Property | Delegation | Context propagation |
| --- | --- | --- |
| Goal | Determine the name and metadata of a module observation. | Maintain linkage across execution boundaries. |
| Primary participants | `ModulithObservationConvention` and `ModulithContext`. | Micrometer context propagation, executors, tracers, message headers. |
| When it happens | When instrumentation gathers info for an observation. | When scheduling a task or passing a request/message to another thread/process. |
| If missing/wrong | Module tags or contextual name may be missing/wrong. | Listener spans may get a different trace ID or detach from the root trace. |
| Guarantees listener success? | No. | No. |

### 8.1. Asynchronous Listener Example

`ordering` publishes `OrderPlaced`, and `notification` handles it via `@ApplicationModuleListener`. If the listener runs on an executor using another thread, a module-entry span can still be created yet **fail to attach to the original HTTP trace** if trace context is not forwarded.

~~~mermaid
flowchart LR
    P["HTTP thread: publish OrderPlaced"]
    Q["Async executor"]
    L["notification event listener"]
    O["Modulith Observation"]
    D["Convention delegates to ModulithContext"]
    P -->|"context propagation"| Q --> L --> O --> D
~~~

Customizing the convention in section 6 **does not replace** configuring context propagation across executors. In applications using Spring Framework, you can configure `ContextPropagatingTaskDecorator` on the right `ThreadPoolTaskExecutor` (and enable `@EnableAsync` if using `@Async`). Across a message broker to another process, trace context injection/extraction via message headers is required.

A detached trace **does not prove** delegation failed; conversely, seeing the right module tags does not prove trace context propagated across every thread.

## 9. Verifying with Metrics, Spans, and Actuator

### 9.1. Run the Application and Trigger a Module API Call

In a learning environment, test the `ordering → payment` flow with `spring-modulith-starter-insight` and the custom bean from section 6.2. You can expose these endpoints:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,modulith,prometheus"
  tracing:
    sampling:
      probability: 1.0
~~~

Sampling `1.0` works well when testing a few requests, whereas production should choose a rate based on traffic and cost. `prometheus` only exists when the application adds the corresponding registry. Endpoint names/ports may change via management settings, and admin endpoints must be secured.

After startup, run:

~~~bash
curl -s http://localhost:8080/actuator/modulith
curl -s http://localhost:8080/actuator/metrics
curl -s http://localhost:8080/actuator/prometheus
~~~

`/actuator/modulith` exposes only **module structure**, not observations or spans; `/actuator/metrics` returns meters recorded by the registry; traces must be viewed in a tracing backend once a tracer/exporter is added.

### 9.2. Signs That Verify Proper Delegation

Suppose the `ordering → payment` call passes through the instrumentation point successfully. On the corresponding metric or span, check:

1. `module.identifier`, `module.name`, and `module.invocation-type` tags still exist.
2. The new `product.area=commerce` tag appears wherever handlers/backends export low-cardinality metadata.
3. If tracing is active, the span has a matching contextual name and the `module.method` attribute when exported.
4. Generated meters do not multiply series by request ID due to the custom convention.
5. If you changed the contextual name, module/method names needed for debugging were not lost.

An **illustrative** set of values:

~~~text
module.identifier       = payment
module.name             = Payment
module.invocation-type  = bean
product.area            = commerce
module.method           = authorize   # high-cardinality metadata
~~~

This is an example of values that may appear, not a promise that every backend renders this exact format. In Micrometer, low/high cardinality determines how handlers map keys to metric tags or trace attributes.

### 9.3. Distinguishing Changes in Metrics vs. Traces

Metrics are for observing trends such as module invocation duration by `module.identifier` and `module.invocation-type`. Traces are for investigating an individual execution and inspecting spans by execution order, errors, or method attributes. If a custom convention changes low-cardinality tags, metric series counts can change; if it changes the contextual name, displayed span names can change. Verify impacts on queries and alerts before rolling out to production.

## 10. Common Pitfalls

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Cannot import `ModulithObservationConvention` | Missing `spring-modulith-observability-api` in compile scope or version mismatch. | Check dependencies/BOM and Javadoc for the same version. |
| No module-entry spans visible | Instrumentation not enabled, API not called through a Spring-supported point, or tracer/exporter inactive. | Check starter, beans, tracing bridge, sampling, and backend. |
| `module.identifier` disappears after adding a new tag | Custom method returns fresh `KeyValues` without chaining onto defaults. | Use `ModulithObservationConvention.super...` or `context.getLowCardinalityValues().and(...)`. |
| `module.method` missing from metric labels | It is a high-cardinality key per Spring Modulith classification. | Inspect span attributes when supported by handlers; do not force it to low-cardinality unnecessarily. |
| Custom tag does not appear | Bean not scanned, observation being inspected is not module entry, or missing handler/traffic. | Check `@Configuration`, `@Bean`, instrumentation scope, and registry. |
| Metrics explode with thousands of new series | Dynamic observation names or tagging with orderId/userId. | Use stable names and bounded tags. |
| Listener span is not in the same trace as request | Async executor lacks context propagation or listener re-ran in another session. | Check TaskDecorator, tracer, sampling, and retry mechanism. |
| Module-filtering dashboards break after update | Unintended rename of metric, module tags, or contextual naming. | Keep default names/tags when only adding a tag; verify query migration. |
| `/actuator/modulith` lists modules but traces lack module tags | Static graph has dependency, but runtime calls did not cross an instrumentation point. | Trigger a deterministic execution path; inspect aspect/proxy and tracer. |
| Event counter exists but listener span is missing | Publication counter differs from listener observation; sampling, tx phase, or async may affect it. | Check listener execution, logging, trace propagation, and exporter. |

## 11. Guided Practice Exercises

### Exercise A — Default Observation

Run an application with two modules `ordering` and `payment`, enabling observability **without registering a custom convention**. Call a `PaymentService` API from `OrderService`. Record the span/metric names (if a backend is configured) and existing module tags. Compare against the `ModulithObservations.LowKeys` and `HighKeys` APIs.

### Exercise B — Prove Delegation Is Preserved

Add the `ModulithObservationConvention` bean from section 6.2. Call the same API again. Verify that **`module.identifier`/`module.name`/`module.invocation-type` are still present**, while `product.area=commerce` also appears. This is live evidence that the custom code did not overwrite the original metadata set.

### Exercise C — Reproduce a Common Mistake

On a reversible practice branch, change the implementation to `return KeyValues.of("product.area","commerce")`, call the API once, and compare tags against configuration B. Then restore `.super...and(...)`. The goal is to see the consequence of skipping delegation.

### Exercise D — Add a Contextual Name

Override `getContextualName(...)` as in section 6.4 and check the tracing backend to see how the span name changes. Keep `getName()` unchanged so you have a baseline confirming metric/observation names did not change. If no exporter is running, only draw conclusions about the code configuration, not how a backend would display it.

### Exercise E — Asynchronous Listener

Have `notification` receive `OrderPlaced` via an asynchronous listener. Record trace IDs on publisher and listener, enable context propagation for the exact executor, and observe again. Explain why changing the convention **is not enough** to link both traces if propagation is missing.

### Self-Check Questions

**Question 1.** What does delegation to `ModulithContext` mean?

**Answer:** Default convention methods retrieve names and metadata from `ModulithContext`, rather than recomputing every value with separate logic.

**Question 2.** Which context method provides low-cardinality metadata?

**Answer:** `getLowCardinalityValues()`; the corresponding convention method is `getLowCardinalityKeyValues(ModulithContext)`.

**Question 3.** Which group does Spring Modulith 2.2 classify `module.method` into?

**Answer:** High cardinality, published by `ModulithObservations.HighKeys.MODULE_METHOD`.

**Question 4.** Why should you use `.and(...)` on the default set when adding a tag?

**Answer:** To keep the module tags generated by the framework and only append what is needed, avoiding breaking dashboards/trace queries that rely on standard metadata.

**Question 5.** Can `ModulithObservationConvention` stitch traces across `@Async` on its own?

**Answer:** No. The convention governs observation metadata; context propagation across executors and tracers/exporters is a separate responsibility.

**Question 6.** Is `ModulithObservationConvention` the way to add tags to the per-event counter `OrderPlaced`?

**Answer:** It is not the specialized extension point for that; Spring Modulith provides `ModulithEventMetricsCustomizer` to enrich counters for individual event types.

## 12. References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): states that the default convention delegates to `ModulithContext`, Insight Starter setup, and module-entry spans.
- [Spring Modulith — `ModulithObservationConvention` Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservationConvention.html): the five default methods of the interface.
- [Spring Modulith — `ModulithContext` Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithContext.html): constructor and context getters.
- [Spring Modulith — `ModulithObservations.LowKeys`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservations.LowKeys.html): low-cardinality key set.
- [Spring Modulith — `ModulithObservations.HighKeys`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservations.HighKeys.html): `MODULE_METHOD` as a high-cardinality key.
- [Spring Modulith — `ObservedModule` Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ObservedModule.html): metadata and methods of the observed module.
- [Micrometer — Observation Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): conventions, handlers, low/high cardinality, and scopes.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): registry, metrics/tracing integration, and context propagation.

**Key takeaway:** in Spring Modulith, `ModulithContext` holds module-entry observation info; the default `ModulithObservationConvention` **delegates to the context** for names and key/value pairs. When customizing, **preserve the defaults and append only the needed tags**, distinguish low/high cardinality, and never confuse delegation with propagating trace context across threads.
