# ObservationRegistryCustomizer

## 1. Context: Why Customize ObservationRegistry?

In a Spring Boot application organized with **Spring Modulith**, application modules such as **order**, **payment**, and **notification** interact through public APIs or domain events. The module graph helps verify architectural dependencies, while **Micrometer Observation** records real interactions at runtime: durations, errors, grouping attributes, and relationships across spans.

**ObservationRegistryCustomizer** is a Spring Boot extension point that lets you intervene in the configuration of the **ObservationRegistry** auto-configured by Spring Boot. Through it, an application can apply a uniform observation policy—such as attaching a stable set of tags, dropping unhelpful observations, or registering lifecycle processors.

This lesson belongs to the **Observation API** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. This learning module focuses on documenting application module boundaries and observing interactions in Spring Boot using the module graph, Actuator, event metrics, tracing, and context propagation. The specific goal here is understanding **ObservationRegistryCustomizer** and applying it in a controlled manner so module-boundary observations are easy to find, easy to compare, and do not generate excessive telemetry.

After this lesson, you should be able to explain:

1. What **ObservationRegistryCustomizer** is and when Spring Boot applies it.
2. Differences among **ObservationRegistry**, **Observation**, **ObservationHandler**, **ObservationFilter**, **ObservationPredicate**, and **ObservationConvention**.
3. How to declare a customizer bean with the right package import on Spring Boot **3.x** and **4.x**.
4. When to use **management.observations.\*** properties, when to use standalone component beans, and when to use a customizer.
5. How to verify the impact of a customizer on metrics, traces, module spans, and asynchronous processing.

## 2. Observation API: Components to Distinguish

Micrometer Observation provides an abstraction describing an **ongoing operation**, independent of whether that operation is later recorded as a meter or a tracing span. Application code can create an Observation, while the handlers attached to the registry decide what telemetry is emitted.

| Component | Primary Role | Example |
| --- | --- | --- |
| **ObservationRegistry** | Holds shared configuration for Observations: handlers, predicates, filters, conventions. | The registry auto-configured by Spring Boot. |
| **Observation** | Represents an operation that starts, records errors, and stops. | A single order-creation business execution. |
| **Observation.Context** | Mutable context data used by handlers/filters across the Observation lifecycle. | Operation name, KeyValues, error details. |
| **ObservationHandler** | Receives lifecycle callbacks and produces metrics/spans/logs or other actions. | Timer handler, tracing handler. |
| **ObservationPredicate** | Decides whether an observation is recorded or becomes a no-op. | Dropping excessively noisy polling observations. |
| **ObservationFilter** | Modifies Context as the observation is about to finish. | Adding a fixed tag to exported telemetry. |
| **ObservationConvention** | Standardizes name and KeyValues for one instrumentation type. | Naming convention for HTTP server observations. |
| **GlobalObservationConvention** | Convention applied globally to compatible Context types. | Shared metadata standard reused across multiple instrumentations. |
| **ObservationRegistryCustomizer** | **Spring Boot** callback to customize the auto-configured registry. | Registering filters/predicates or adjusting registry settings at startup. |

Note that **ObservationRegistryCustomizer does not replace ObservationHandler**. A customizer only registers or tunes configuration components; if no code or instrumentation creates Observations, the customizer emits no metrics or spans on its own.

### Simplified Lifecycle Diagram

~~~mermaid
flowchart TD
    Boot["Spring Boot auto-configures ObservationRegistry"] --> Custom["Apply ObservationRegistryCustomizers"]
    Custom --> Config["Registry holds predicates, filters, conventions, handlers"]
    App["Instrumentation / application code"] --> Create["Create Observation and Context"]
    Config --> Create
    Create --> Pred{"Does ObservationPredicate allow?"}
    Pred -->|"No"| Noop["No-op: no telemetry produced for that observation"]
    Pred -->|"Yes"| Start["start / openScope"]
    Start --> Work["Business code executes"]
    Work --> Err["error if an error occurs"]
    Err --> Filter["Filter adjusts Context on stop"]
    Filter --> Handlers["Handler onStop"]
    Handlers --> Out["Metrics / spans / other processing"]
~~~

This diagram summarizes the main steps and does not show every callback such as scope, events, or internal ordering within each handler. **`ObservationFilter` runs before handler `onStop`**, so tags added here are not guaranteed to exist at `onStart`. If handlers need data early, consider initializing it right in the instrumentation's context or convention.

## 3. How Does ObservationRegistryCustomizer Work?

The interface has the general form:

~~~java
@FunctionalInterface
public interface ObservationRegistryCustomizer<T extends ObservationRegistry> {
    void customize(T registry);
}
~~~

This is a **customization callback for the registry auto-configured by Spring Boot**. Spring Boot detects beans implementing this interface and applies them while preparing the registry, before the application uses it to collect Observations.

Key characteristics:

- You can declare **multiple customizer beans** in the same Spring `ApplicationContext`.
- Lambdas work because the interface has a single abstract method **customize(...)**.
- The generic type **T** lets you target a specific registry subtype when needed. For ordinary use, **`ObservationRegistryCustomizer<ObservationRegistry>`** suffices.
- The callback configures the registry **once during initialization**; it is not invoked per Observation.
- Beans of type **ObservationPredicate**, **GlobalObservationConvention**, **ObservationFilter**, and **ObservationHandler** are also auto-registered by Spring Boot. If you only need to add one component bean, wrapping it in a customizer is unnecessary.

Avoid creating a brand-new **ObservationRegistry** bean solely to attach a filter. A manual registry can diverge from auto-configuration and miss built-in tracing/metrics handlers. Always prefer customizing the framework-managed registry.

### Comparison with MeterRegistryCustomizer

| Criterion | ObservationRegistryCustomizer | MeterRegistryCustomizer |
| --- | --- | --- |
| Target object | **ObservationRegistry** | **MeterRegistry** |
| What it modifies | Predicates, filters, conventions, handlers for the observation lifecycle. | Meter filters, common tags, naming conventions, meter backend settings. |
| Relation to traces | Yes, indirectly via observation/tracing handlers. | Not a configuration point for tracing spans. |
| When to use | Cross-cutting policy for Observations before they become telemetry. | Policy solely for metrics/`MeterRegistry`. |

**Observation metrics and event publication counters are not the same kind:** metrics created by Spring Modulith directly via Micrometer `MeterRegistry` may bypass `ObservationFilter` instances. To alter tags on a directly created meter, check the meter's or Spring Modulith's dedicated customizer API rather than expecting `ObservationRegistryCustomizer` to affect all meters.

## 4. Two Import Packages: Spring Boot 3.x and 4.x

One detail that easily causes compile errors during upgrades is the **package** containing the interface:

| Spring Boot | Import for ObservationRegistryCustomizer |
| --- | --- |
| **3.x**, e.g., 3.5 | **org.springframework.boot.actuate.autoconfigure.observation.ObservationRegistryCustomizer** |
| **4.x** | **org.springframework.boot.micrometer.observation.autoconfigure.ObservationRegistryCustomizer** |

Both perform the same role of customizing Spring Boot's `ObservationRegistry`, but **never mix imports across the two major versions**. The new path reflects how Spring Boot 4 reorganized Micrometer/Observation auto-configuration modules. When writing code, verify the API docs for the exact release train chosen by your project.

For Spring Modulith applications, make sure the **Spring Boot, Spring Modulith, and Micrometer BOMs** are compatible; avoid picking individual artifact versions manually while bypassing project dependency management.

### Example Dependencies for Spring Boot 3.x

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    // Enable Spring Modulith module spans and Actuator support.
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
~~~

This snippet introduces **ObservationRegistry and Modulith instrumentation**. To export spans to Zipkin or a Collector via OTLP, you must add the **version-matched tracing bridge/exporter**, configure the endpoint, and set sampling; the Insight starter alone does not provide a tracing backend.

With Spring Boot 4.x, use the 4.x-compatible starters and auto-configuration modules—such as **spring-boot-starter-opentelemetry** if choosing OTLP. Do not reuse Boot 3.x exporter properties without checking new property names.

## 5. Basic Example: Adding a Low-Cardinality Tag

Suppose we want every Observation in the **`shop.`** business group to carry **`business.area=commerce`** for grouping metrics/traces on dashboards and queries.

~~~java
package com.example.shop.observability;

import io.micrometer.common.KeyValue;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.boot.actuate.autoconfigure.observation.ObservationRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class ShopObservationConfiguration {

    @Bean
    ObservationRegistryCustomizer<ObservationRegistry> addBusinessArea() {
        return registry -> registry.observationConfig()
            .observationFilter(context -> {
                if (context.getName() != null
                        && context.getName().startsWith("shop.")) {
                    context.addLowCardinalityKeyValue(
                        KeyValue.of("business.area", "commerce"));
                }
                return context;
            });
    }
}
~~~

The Java snippet above uses the **Spring Boot 3.x import**. If your project runs Spring Boot 4.x, replace only the `ObservationRegistryCustomizer` import with:

~~~java
import org.springframework.boot.micrometer.observation.autoconfigure.ObservationRegistryCustomizer;
~~~

The remaining Micrometer and Spring Context imports stay identical within the scope of this example.

**Step-by-step explanation:**

1. Spring Boot creates/prepares an **ObservationRegistry**.
2. The **addBusinessArea** bean runs to register an **ObservationFilter** in the registry config.
3. When an Observation whose name starts with **`shop.`** stops, the filter appends the low-cardinality `KeyValue` to the Context.
4. Matching handlers can emit that `KeyValue` when recording metrics/spans.

This example uses a constant **`commerce`** value, so the number of tag values is bounded. If you want to classify multiple business areas, use a fixed list of values (e.g., **order**, **payment**, **notification**) and attach the tag in instrumentation that knows exactly which module is executing.

**Do not assume Spring Modulith observation names start with `shop.`.** The filter above only targets Observations explicitly named by the application with that prefix. To attach a common label to Spring Modulith-instrumented module spans, inspect the real name/context or apply a global policy with a stable label.

## 6. Example Creating a Business Observation to Verify Behavior

A service can inject the shared registry and create an Observation:

~~~java
package com.example.shop.order;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
class OrderConfirmationService {

    private final ObservationRegistry observations;

    OrderConfirmationService(ObservationRegistry observations) {
        this.observations = observations;
    }

    void confirmOrder() {
        Observation.createNotStarted("shop.order.confirm", observations)
            .lowCardinalityKeyValue("operation", "confirm")
            .observe(() -> {
                // Call the business logic to observe here.
                performConfirmation();
            });
    }

    private void performConfirmation() {
        // Self-contained example illustrating the instrumentation point.
    }
}
~~~

After calling **`confirmOrder()`** in an environment with a metrics handler enabled, an Observation named **`shop.order.confirm`** can produce a timer carrying tags **`operation=confirm`** and **`business.area=commerce`**. If a tracing handler and properly configured sampler/exporter are present, the same Observation can also emit a span.

When the application already has similar instrumentation on a public module API, check for **duplicate observations** before wrapping with an extra manual Observation. Two nested observation layers are valid if they measure **two distinct tasks**, but pointless if they measure the exact same interval without adding information.

### Low Cardinality and High Cardinality

~~~java
Observation.createNotStarted("shop.order.confirm", observations)
    .lowCardinalityKeyValue("module", "order")
    .highCardinalityKeyValue("correlation.id", "sample-123")
    .observe(this::performConfirmation);
~~~

- **Low-cardinality KeyValues** feed both metrics and traces; they should use small, stable value sets.
- **High-cardinality KeyValues** target tracing and are excluded from metric tags by standard handlers.
- High cardinality **does not authorize recording sensitive data**. Never add emails, tokens, card numbers, or full payloads. Only record a correlation ID if permitted by data policies and diagnostic needs.

## 7. ObservationPredicate: Filtering Out Unneeded Work

If an application has a very frequent internal polling loop, you may want to avoid creating Observations for it. **ObservationPredicate** decides whether creating an Observation is useful; when rejected, the Observation becomes a **no-op**.

~~~java
@Bean
ObservationRegistryCustomizer<ObservationRegistry> skipNoisyPolling() {
    return registry -> registry.observationConfig()
        .observationPredicate((name, context) ->
            !"shop.internal.polling".equals(name));
}
~~~

This snippet can be placed in the configuration class from Section 5 using the import matching your Spring Boot version. In real applications, prefer narrow policies targeting known observation names. An overly broad predicate such as **`name.startsWith("http.")`** can erase critical HTTP telemetry, making incidents hard to diagnose and creating blind spots on dashboards.

Spring Boot also offers a way to enable/disable by name or prefix via properties:

~~~yaml
management:
  observations:
    enable:
      shop:
        internal:
          polling: false
~~~

For simple rules based on observation names, properties are usually easier to read and adjust across environments than Java code. Only use a predicate when you need richer conditions, such as inspecting Context details or application-specific configuration.

**Logical order:** Predicates are evaluated when the Observation is created, whereas Filters modify Context near the end. Therefore, never use a filter as a mechanism to suppress collecting an Observation; use a predicate or `enable` property when you want to skip recording it.

## 8. ObservationFilter: Adding or Normalizing Metadata

Filters fit well when you need to add common tags or adjust Context right before handlers finish exporting telemetry.

~~~java
@Bean
ObservationRegistryCustomizer<ObservationRegistry> addDeploymentLabel() {
    return registry -> registry.observationConfig()
        .observationFilter(context -> {
            context.addLowCardinalityKeyValue(
                KeyValue.of("deployment.environment", "training"));
            return context;
        });
}
~~~

The example above applies **to all Observations using this registry**. That is a fairly broad policy, so only use stable tags that do not inflate cardinality or expose sensitive internal details. Across multiple environments, the environment value should come from controlled configuration rather than a hard-coded demo literal.

Spring Boot has a simpler option for common static tags:

~~~yaml
management:
  observations:
    key-values:
      deployment.environment: training
      service.group: shop
~~~

For static common tags, prefer the properties above. **You do not need a customizer just to attach two fixed tags.** Use a customizer/filter when you need conditional logic, selective context targeting, or normalization that properties cannot express.

Note: filters apply before the Observation stops; handlers that already read Context during **`onStart`** may not see values added later. If an attribute must be present at start time, put it into Context from the instrumentation source or convention.

## 9. Customizer, Component Beans, and ObservationConvention

Spring Boot automatically registers **ObservationPredicate**, **GlobalObservationConvention**, **ObservationFilter**, and **ObservationHandler** beans onto the registry. Thus, the same goal can be configured in several ways:

| Goal | Preferred Approach | Reason |
| --- | --- | --- |
| Static common tags | **management.observations.key-values** | Less code, easy to vary per environment. |
| Disable observations by name/prefix | **management.observations.enable** | Clear and avoids unnecessary Java predicates. |
| Add a standalone filter | **@Bean ObservationFilter** | Auto-attached to the registry by Spring Boot. |
| Add a standalone predicate | **@Bean ObservationPredicate** | Easy to read and unit test. |
| Standardize names/tags for an instrumentation | Appropriate **ObservationConvention** | Proper place to define metadata contract for an observation type. |
| Multiple related registry configurations | **ObservationRegistryCustomizer** | Centralizes registry policy and conditional setup. |
| Add behavior to Observation lifecycle | **@Bean ObservationHandler** or customizer registering handler | Receives start/stop/error/event callbacks if Context is supported. |

Example needing only a filter bean, no customizer:

~~~java
import io.micrometer.common.KeyValue;
import io.micrometer.observation.ObservationFilter;
import org.springframework.context.annotation.Bean;

@Bean
ObservationFilter addShopTag() {
    return context -> {
        context.addLowCardinalityKeyValue(KeyValue.of("service.group", "shop"));
        return context;
    };
}
~~~

This method can live inside a **`@Configuration`** class. If this filter bean is already auto-registered, **do not register the same instance again via a customizer**, as that can apply the policy twice or obscure configuration ordering.

### What Is ObservationHandler in This Model?

A handler receives callbacks such as **onStart**, **onError**, **onEvent**, and **onStop**, depending on which Context types **`supportsContext`** accepts. A handler can record timers, spans, or diagnostic events.

With Spring Boot + Actuator + tracing, the framework already configures appropriate handlers based on dependencies. **Do not manually add a second metrics or tracing handler just to see data**, as that risks duplicating meters or spans. When adding a custom handler, define a clear purpose (e.g., auditing one Observation type) and verify telemetry is not duplicated.

### How Do Convention and Filter Differ?

**ObservationConvention** typically provides the naming and KeyValues contract when instrumentation creates an Observation, whereas **ObservationFilter** runs during the lifecycle after Context exists and may carry runtime state. To change the entire name or schema of HTTP observations, a dedicated convention is more reliable than a global filter matching name strings.

## 10. Impact of Customizers on Spring Modulith Module Spans

Spring Modulith instruments interactions at application module APIs, which can emit **Module Entry Spans** when tracing support is active. Documented attributes include:

| Module Span Attribute | Purpose |
| --- | --- |
| **module.identifier** | Technical module ID, e.g., **order**. |
| **module.name** | Module name. |
| **module.method** | Invoked method. |
| **module.invocation-type** | Invocation style, such as **bean** or **event listener**. |

When module instrumentation uses the **Spring Boot-managed ObservationRegistry**, global policies registered by a customizer can affect those Observations. For example, a global filter adding **`deployment.environment=training`** to Observations can appear on the corresponding span if the tracing handler records that `KeyValue`.

However, keep these distinctions clear:

- **A customizer does not enable module spans by itself.** You still need Spring Modulith observability/Insight starter, Micrometer Tracing, tracer bridge/exporter, and compatible config.
- **A customizer does not change the module graph.** Module boundaries and dependencies come from source code structure and Modulith configuration.
- **A customizer does not alter the Event Publication Registry.** Event processing state is a separate persistence/lifecycle concern.
- **A customizer is not guaranteed to change all event metrics.** Some counters are recorded directly on `MeterRegistry` rather than originating from an Observation.
- **A customizer does not fix context propagation.** If an async listener runs on another thread, dedicated context propagation is required.

### Architecture and Telemetry Flow Diagram

~~~mermaid
flowchart LR
    Modules["Application modules: order / payment / notification"] --> Insight["Spring Modulith observability"]
    Insight --> Registry["Spring Boot ObservationRegistry"]
    Customizer["ObservationRegistryCustomizer"] --> Registry
    Registry --> Meter["Metrics handler / MeterRegistry"]
    Registry --> Trace["Tracing handler"]
    Meter --> Dashboard["Actuator / Metrics backend"]
    Trace --> Export["OTLP / Zipkin exporter"]
    Export --> Backend["Trace backend"]
    Modules --> Graph["Module graph + /actuator/modulith"]
~~~

The arrow from **Customizer to Registry** is **configuration-time wiring**, not a real-time event stream. The module graph path sits separately because architectural metadata and runtime telemetry differ in nature.

## 11. A Practical Usage Scenario

Suppose the operations team wants a consistent **`deployment.environment`** label and wants to drop overly frequent polling observations before exporting to Prometheus or a tracing backend. At the same time, they want to keep module spans for **order**, **payment**, and **notification** to spot abnormal interactions.

A sensible configuration:

~~~yaml
spring:
  application:
    name: shop-modulith

management:
  observations:
    key-values:
      deployment.environment: staging
    enable:
      shop:
        internal:
          polling: false
  endpoints:
    web:
      exposure:
        include: health,info,metrics,modulith
~~~

If only these two policies are needed, **there is no need to write an ObservationRegistryCustomizer**. If complex conditional policies are needed later, a customizer can be added:

~~~java
@Bean
ObservationRegistryCustomizer<ObservationRegistry> shopRegistryPolicy() {
    return registry -> registry.observationConfig()
        .observationPredicate((name, context) -> {
            // Only exclude the exact group of operations confirmed unnecessary to track.
            return !"shop.legacy.polling".equals(name);
        })
        .observationFilter(context -> {
            // Attach metadata to a group of business observations.
            if (context.getName() != null
                    && context.getName().startsWith("shop.order.")) {
                context.addLowCardinalityKeyValue(
                    KeyValue.of("business.module", "order"));
            }
            return context;
        });
}
~~~

With global policies, watch new time-series counts, processing latency, and before/after behavior. If tag names might collide, establish which source owns setting or replacing them before deploying to production.

## 12. Verifying Results at Runtime

### Step 1 — Confirm Which Registry Is Used

In the Spring Boot context, inject **ObservationRegistry** into the service creating Observations and verify the app runs with the required starters. **Do not call `ObservationRegistry.create()` in business code** and use a private registry if you expect Spring Boot customizers to apply automatically.

### Step 2 — Trigger a Predictable Observation

Invoke **`OrderConfirmationService.confirmOrder()`** from Section 6. If a metrics handler is active, inspect the timer named **`shop.order.confirm`** and low-cardinality tags **`operation=confirm`**, **`business.area=commerce`**.

Example Actuator HTTP checks once exposed and authorized:

~~~bash
curl -fsS http://localhost:8080/actuator/metrics

curl -fsS http://localhost:8080/actuator/metrics/shop.order.confirm
~~~

If the meter is missing, check whether the method was actually called, whether the registry has a metrics handler, and whether Actuator/`MeterRegistry` are set up. An **Observation** does not automatically produce a metric if the corresponding handler is absent.

### Step 3 — Inspect Traces If Configured

When the application has Micrometer Tracing and an exporter to Zipkin/OTLP, send a request and search for the **`shop-modulith`** service in the trace backend. Inspect the business Observation span or module entry span along with its attributes/tags. When sampling is active, **the absence of a trace after a single request is not proof of an error**.

In a lab environment, you can set a high sampling rate for verification; production must balance cost and retention.

### Step 4 — Verify the Predicate Negative Case

Create an Observation named **`shop.internal.polling`**; if the blocking setting in Section 7 is active, it will not emit normal telemetry. Then trigger **`shop.order.confirm`** to confirm the policy did not suppress important Observations.

### Step 5 — Verify Alongside Module Spans

With Spring Modulith Insight and tracing enabled, execute a cross-module flow. In the trace backend, locate module spans via **`module.identifier`** and **`module.invocation-type`**. Confirm the global label appears as expected while core module attributes remain intact.

**Do not verify solely via `/actuator/modulith`:** that endpoint describes module architecture and does not prove individual Observations were created or spans reached the exporter.

## 13. Integration Testing and Key Limitations

A compact test suite should cover both **recorded cases** and **excluded cases**:

| Case | Action | Expected Evidence |
| --- | --- | --- |
| Customizer applied by Spring Boot | Boot a real application context and inject the Boot-managed registry. | Filter/predicate affects Observations created in the context. |
| Filter adds low-cardinality tag | Create **`shop.order.confirm`** and stop the Observation. | Metric/span carries the valid tag when handlers are present. |
| Predicate blocks observation | Create **`shop.internal.polling`**. | No corresponding telemetry emitted. |
| Other observations unblocked | Create **`shop.payment.authorize`**. | Observation still recorded when matching handlers exist. |
| Module spans preserved | Execute an instrumented module interaction. | Span retains essential module metadata. |
| Async listener | Hand off work to an executor. | Trace/log correlation matches propagation configuration. |
| No duplicated telemetry | Compare meter counts and span counts before/after config. | No duplicate handler registrations inflating counts. |

To unit test **only the lambda logic**, you can manually construct a registry in a unit test and **call `customizer.customize(registry)` explicitly**. A manually created registry does not go through Spring Boot auto-configuration, so such a unit test **does not prove** production wiring. To verify wiring, use an application context with the corresponding auto-configuration.

If a test checks metrics, a `MeterRegistry`/metrics handler is required. If a test checks traces, a tracing handler, sampler, and exporter or tracing test harness are required. Never treat calling **`Observation.observe(...)`** without exceptions as proof that telemetry reached the backend.

## 14. Context Propagation When Listeners Process Asynchronously

In Spring Modulith, event listeners can execute after commit and on another executor, such as via **`@ApplicationModuleListener`**. **ObservationRegistryCustomizer does not automatically carry trace context from the publisher thread to the listener thread**. Without propagation, the listener span may start a new trace or logs may lack `traceId`.

In Spring Boot 3.x, observability docs describe **`ContextPropagatingTaskDecorator`** for executors used with **`@Async`** or `AsyncTaskExecutor`. In Spring Boot 4.x, when using the auto-configured `AsyncTaskExecutor`, you can opt in via **`spring.task.execution.propagate-context`**; if configuring a custom executor, you still must configure an appropriate decorator.

Example of a `TaskDecorator` bean:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;

@Configuration(proxyBeanMethods = false)
class AsyncObservationConfiguration {

    @Bean
    ContextPropagatingTaskDecorator contextPropagatingTaskDecorator() {
        return new ContextPropagatingTaskDecorator();
    }
}
~~~

This snippet only shows how to provide the decorator in the context. **You must verify that the executor actually uses that decorator**. When the application manages its own executor or has multiple executors, ensure the right bean is wired to the async tasks being executed. Do not conclude context propagation works merely because the bean exists.

Trace context and transaction context are distinct: propagating observation context does not carry the publisher's JDBC transaction to the listener. For tasks retried after a restart or sent via a message broker, use **`eventId`** in payloads/logs as a durable business correlation key while designing propagation to match real boundaries.

## 15. Common Pitfalls with ObservationRegistryCustomizer

| Symptom | Common Cause | How to Fix |
| --- | --- | --- |
| Import does not resolve | Using the Boot 3.x package on Boot 4.x or vice versa. | Check Boot version and switch imports per the Section 4 table. |
| Customizer has no effect | Business code created a private registry or bean is outside Spring context. | Inject Boot's managed `ObservationRegistry`; check component scan/auto-config. |
| No metrics even though Observation runs | Missing metrics handler/`MeterRegistry` or wrong Observation type created. | Check dependencies, handlers, metric name, and business call path. |
| No tracing spans | Missing tracing bridge/exporter, low sampling, collector/backend error. | Inspect the tracing pipeline independently. |
| Tag added to metric, missing at `onStart` | `ObservationFilter` applies near stop. | Set the tag earlier via instrumentation/convention if needed. |
| Unusual spike in time series | Placing `orderId`/`email`/`requestId` into low-cardinality tags. | Bound label values; move identifiers to logs/traces where appropriate. |
| Double-counted metrics or duplicate spans | Duplicate handler registration or extra instrumentation on an already observed method. | Remove redundant handlers/instrumentation and test counts. |
| Module spans disappear after adding predicate | Overly broad predicate blocking module Observations. | Narrow name/context matching and test with real traces. |
| Async listener has a different `traceId` | Context not propagated across executor or execution happened later. | Configure propagation, keep `eventId`, and verify runtime behavior. |
| Tags visible, no module graph | Observation metadata is distinct from architectural metadata. | Check Modulith Actuator and application module structure separately. |
| Event metric unchanged by `ObservationFilter` | Metric recorded directly via `MeterRegistry`. | Choose the right customizer API for that specific metric source. |

One crucial principle: **never hide design flaws with a filter**. If a module relationship violates boundaries, fix the architecture and run **`ApplicationModules.verify()`** tests; a customizer only affects telemetry and does not make an invalid dependency valid.

## 16. Operational and Telemetry Governance Principles

**Choose low-value-count tags.** Module groups, environments, outcomes, or operations usually fit much better than individual order IDs. Design the label schema for both metrics and traces before going to production.

**Keep configuration easy to reason about.** For static common tags or simple enable/disable rules, prefer properties. Only use `ObservationRegistryCustomizer` when Java logic brings clear benefits. Avoid creating multiple customizers with overlapping rules that make outcomes hard to predict.

**Do not drop critical data.** A predicate can block both metrics and traces produced from an Observation. Before suppressing a noisy observation, confirm it is not needed for SLOs, alerts, or security investigations.

**Cross-check multiple sources.** The module graph verifies architecture; Actuator exposes health/metrics endpoints; tracing shows sampled/exported calls; the Event Publication Registry tracks event publication status when configured. A customizer does not replace any of those capabilities.

**Keep data safe.** Tag/span attribute configurations must never leak secrets, personal information, or sensitive payloads. Protect Actuator endpoints via network policies and authentication/authorization, and govern backend retention.

## 17. Official References

- **Spring Boot 3.5 — Observability:** https://docs.spring.io/spring-boot/3.5/reference/actuator/observability.html — `ObservationRegistry`, bean auto-registration, common tags, predicates, context propagation.
- **Spring Boot 4.x — Observability:** https://docs.spring.io/spring-boot/reference/actuator/observability.html — registry customization, observation configuration options, and context propagation.
- **Spring Boot 3.5 — ObservationRegistryCustomizer API:** https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/actuate/autoconfigure/observation/ObservationRegistryCustomizer.html — interface/package on Boot 3.x.
- **Spring Boot 4.0 — ObservationRegistryCustomizer API:** https://docs.spring.io/spring-boot/4.0/api/java/org/springframework/boot/micrometer/observation/autoconfigure/ObservationRegistryCustomizer.html — interface/package on Boot 4.x.
- **Micrometer — Observation Components:** https://docs.micrometer.io/micrometer/reference/observation/components.html — handlers, filters, predicates, conventions, and lifecycle ordering.
- **Spring Modulith — Production-ready Features:** https://docs.spring.io/spring-modulith/reference/production-ready.html — Insight starter, module spans, Actuator, and event metrics.

## 18. Summary

**ObservationRegistryCustomizer** is a Spring Boot callback for centrally adjusting the configuration of the **auto-configured ObservationRegistry**. It is useful when combining filters, predicates, handlers, or registry policies; however, many simple needs can already be satisfied with **`management.observations.*`** properties or **`ObservationFilter`/`ObservationPredicate`** beans that Spring Boot auto-registers.

When applying it to a Spring Modulith application, distinguish **telemetry customization** from **module architecture** and **event processing reliability**. Results are only meaningful when instrumentation actually uses that registry, appropriate handlers/exporters are configured, and context propagates cleanly across asynchronous boundaries. Combining the module graph, Actuator, event metrics, tracing, and structured logs validates cross-module interactions with real runtime data while keeping telemetry consistent, controlled, and operable.
