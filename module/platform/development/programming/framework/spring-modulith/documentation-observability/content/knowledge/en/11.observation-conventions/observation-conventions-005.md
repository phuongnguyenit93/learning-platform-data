# Customizing Observation Names

## 1. Context and Objectives

A Spring Boot application organized into **application modules** such as `orders`, `inventory`, and `payments` can use Spring Modulith to describe boundaries, build a module graph, and verify dependencies. When observability is enabled, Spring Modulith can also instrument **module API entry points** to create Micrometer Observations, emitting metrics and traces when the infrastructure is configured accordingly.

In a trace viewer, default names sometimes do not express the business step clearly enough. For example, the operations team may want to see spans formatted like:

```text
shop.module orders.placeOrder
shop.module inventory.reserve
shop.module payments.onOrderPlaced
```

To produce easily recognizable names, the application can register a **`ModulithObservationConvention`**. However, Micrometer has multiple "name" concepts, and customizing the wrong one can fragment meter names, break existing dashboards, or cause metric series counts to surge.

The lesson **"Customizing Observation Names"** belongs to the **Observation convention** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** learning module. The learning module uses Spring Modulith to generate application module boundary documentation and observe interactions through the module graph, Actuator, event metrics, tracing, and context propagation. This lesson focuses on **module-entry observation naming rules**, registering conventions, preserving metadata, and verifying results after renaming.

After this lesson, learners should be able to:

1. Distinguish `observation name`, `contextual name`, `span name`, `meter name`, and `tag`.
2. Understand the default behavior of `ModulithObservationConvention` and `ModulithContext`.
3. Write a bean that customizes **human-readable module-entry observation names** while keeping the technical name stable.
4. Know when overriding `getName()` is warranted and its consequences for metrics.
5. Preserve the low-cardinality keys needed to cross-reference the module graph and traces.
6. Verify the convention via unit tests, Spring application context, Actuator, and a trace backend.
7. Identify common pitfalls when renaming, with asynchronous listeners, or when instrumentation is missing.

> **Scope:** Examples illustrate the API in Spring Modulith releases supporting `ModulithObservationConvention` and `ModulithContext`. Dependencies, tracing bridges, and exporters must be compatible with your project's Spring Boot/Spring Modulith versions. Output examples are hypothetical for learning verification, not data from a live system.

## 2. Five Easily Confused "Name" Concepts

### 2.1. Observation Name

An `Observation` represents an operation with a start/stop lifecycle, context, and metadata. The **observation name** is a relatively stable technical name used to identify **the category of operation**. In the Micrometer model, this name is typically the basis for a metrics observation handler to name timers/meters.

Spring Modulith provides a default constant:

```java
ModulithContext.DEFAULT_CONVENTION_NAME
```

In the API documentation checked, this constant has the value:

```text
module.invocations
```

This is the technical name used by the default module-entry convention in that release line. When upgrading versions, check the documentation and actual measurements of the running release rather than treating a word-of-mouth name as an immutable contract.

### 2.2. Contextual Name

The **contextual name** describes the operation in a concrete context, such as `orders.placeOrder` or `inventory.reserve`. It is usually suitable as a **human-readable span name** when Micrometer Tracing is configured.

A single observation can have:

```text
observation name  = module.invocations
contextual name   = shop.module inventory.reserve
```

These two names coexist without conflict. You do not need to turn the technical name into a brand-new name **for every order** just to make spans easier to read.

### 2.3. Span Name

A **span** is a timed unit of work inside a trace. Tracing handlers generally use the observation's **contextual name** if present; otherwise, they fall back to the **observation name** as the span name. Backends may normalize, render, or group spans according to their own rules.

Consequently, changing `getContextualName(...)` can make **span names** easier to read, but **does not guarantee on its own** that a trace is created or exported. Having spans also depends on instrumentation, tracing bridge, sampling, exporter, and call sites.

### 2.4. Meter Name

A Micrometer **meter** is a measurement such as a Counter or Timer. When an observation is processed by a metrics handler, the observation's technical name can be used as the **meter name**.

For example, a timer might appear in Actuator as `module.invocations`, while the span has the contextual name `shop.module inventory.reserve`.

Always inspect meter names **at runtime** via `/actuator/metrics`; do not assume every span produces a corresponding timer or that every backend keeps the name unchanged. Spring Modulith's event publication counters belong to a separate group, not the module-entry observation meter itself.

### 2.5. Tags or Key-Values

**Tags** classify measurements or describe spans. Key-values such as `module.identifier=inventory` and `module.invocation-type=bean` allow filtering by module or interaction kind without embedding those values into the **observation name**.

| Concept | Example | Should it change per request? | What is it used for? |
| --- | --- | --- | --- |
| Observation name | `module.invocations` | **No** | Identifies operation category; can be used as meter name |
| Contextual name | `shop.module inventory.reserve` | Varies only across a bounded set of modules/operations | Readable name for spans |
| Span name | `shop.module inventory.reserve` | Should not contain per-order data | Reading execution flow in tracing |
| Meter name | `module.invocations` | **No** | Aggregating metrics for the same operation kind |
| Low-cardinality tag | `module.identifier=inventory` | Follows small set of modules | Grouping metrics and traces |
| High-cardinality attribute | `order.id=...` | Can be per-operation but requires security controls | Investigating specific traces; **do not** use as a metric tag |

**Design principle:** Keep **technical names low-variance**, use **low-cardinality tags** for grouping, use **contextual names** for bounded operation descriptions, and use logs/traces to investigate per-request data.

## 3. Where Are Spring Modulith Observations Created?

### 3.1. Module-Entry Instrumentation

When Spring Modulith observability is present, Spring components within **an application module's exposed API** can be wrapped by an aspect/interceptor. Calls passing through a supported entry point can create a **module-entry observation**, which Micrometer then turns into spans or timers.

Example architecture:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderManagement.java
│   └── internal
│       └── JpaOrderRepository.java
├── inventory
│   ├── InventoryManagement.java
│   └── internal
│       └── JpaStockRepository.java
└── payments
    ├── PaymentManagement.java
    └── internal
        └── PaymentGatewayAdapter.java
```

If `orders.OrderManagement` calls the API bean `inventory.InventoryManagement`, instrumentation can create a module-entry observation when the call passes through the `inventory` bean. Under a trace with HTTP instrumentation, you might see:

```text
HTTP POST /orders
└── module/orders: OrderManagement.placeOrder
    └── module/inventory: InventoryManagement.reserve
```

This illustration shows **instrumentation capability**, not a guarantee of spans for every method. A Java call on an object instantiated via `new`, a self-invocation within the same bean, or a method inside an `internal` package may not pass through that interceptor.

### 3.2. Built-In Metadata on Module-Entry Spans

According to the Spring Modulith documentation, module-entry observations/spans carry key metadata:

| Key | Meaning |
| --- | --- |
| `module.identifier` | Technical identifier of the module |
| `module.name` | Display name of the module |
| `module.invocation-type` | Invocation type, such as `bean` or `event listener` |
| `module.method` | Method invoked |

Prefer using these metadata fields when correlating the module graph with runtime telemetry. You do not need to pack all metadata into the span name; even if the span name changes, tags still support filtering and comparing by module.

### 3.3. Observation Name Flow Diagram

```mermaid
flowchart TD
    SRC["Call through application module API"] --> INT["Spring Modulith module-entry interceptor"]
    INT --> CON["ModulithContext"]
    CON --> CV["ModulithObservationConvention"]
    CV --> O["Micrometer Observation"]
    O --> R["ObservationRegistry + handlers"]
    R --> M["Metrics handler / MeterRegistry"]
    R --> T["Tracing handler / span"]
    M --> A["Actuator metrics or metrics exporter"]
    T --> B["Trace exporter / Zipkin, Tempo, ..."]
```

The convention sits at **the step that determines the observation's name and metadata**. It does not replace module boundary verification infrastructure, create new HTTP endpoints, or guarantee delivery to a backend on its own.

## 4. `ModulithObservationConvention` and `ModulithContext`

### 4.1. Customization Interface

Spring Modulith provides:

```java
org.springframework.modulith.observability.ModulithObservationConvention
```

This interface extends Micrometer's `ObservationConvention<ModulithContext>`. Its core methods are:

| API | Effect | When to override? |
| --- | --- | --- |
| `getName()` | Determines the technical **observation name** | When you want a uniform change to the observation category name and have a dashboard migration plan |
| `getContextualName(ModulithContext)` | Determines the **contextual name** from module/method | When you want more readable span names |
| `getLowCardinalityKeyValues(ModulithContext)` | Metadata suitable for metrics and traces | Only when you have an explicit tagging policy |
| `getHighCardinalityKeyValues(ModulithContext)` | Detailed metadata, mainly for traces | When there is a controlled diagnostic need |
| `supportsContext(Observation.Context)` | Determines contexts supported by the convention | Usually keep the interface default |

In the modern Spring Modulith versions referenced, these methods have default implementations, and the default convention pulls information from `ModulithContext`. **If you only want a more readable name, override `getContextualName(...)` first**, keeping the rest of the rules unchanged.

### 4.2. What Information Does Context Provide?

`ModulithContext` holds:

- `getModule()`: information about the observed module via `ObservedModule`.
- `getInvocation()`: the invocation of the instrumented method.
- `getApplicationName()`: the application name, if available.
- `getLowCardinalityValues()` and `getHighCardinalityValues()`: key-values prepared by Spring Modulith.
- `getContextualName()`: the default contextual name built from available information.

`ObservedModule` provides `getIdentifier()` and `getDisplayName()`. The identifier is stable for technical queries; the display name helps human readers distinguish modules.

Prefer reading `context.getModule().getIdentifier()` when you need a consistent module identifier, rather than inferring from package names or bean classes. For the method, you can read `context.getInvocation().getMethod().getName()` or use the formatting APIs on `ObservedModule` matching your version.

### 4.3. Distinguishing Module Identifier and Span Name

Suppose `inventory` has the technical identifier `inventory` and display name `Inventory`. A contextual name like `shop.module inventory.reserve` can be easier to read in a trace. Yet the module identifier must remain `inventory` to correlate with `/actuator/modulith`.

Renaming spans **does not alter module boundaries**, does not change the `orders → inventory` dependency, does not alter business event types, and does not change event-publishing behavior.

## 5. Configuring Dependencies for a Custom Convention

### 5.1. Put the Right API on the Compile Classpath

Gradle Groovy DSL example:

```groovy
dependencies {
    // Compile-time API needed to write a class implementing ModulithObservationConvention.
    implementation 'org.springframework.modulith:spring-modulith-observability-api'

    // Enable Actuator + Modulith Observability at runtime.
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
```

The project must manage compatible Spring Boot/Spring Modulith versions using its existing BOM or dependency management. The example above does not yet include Spring Web, persistence, tracing bridge, exporter, or monitoring backend; add those as required by the actual application.

If you only use observability core without the Insight starter, you can configure `spring-modulith-observability-core` along with the required Boot/Micrometer components. You do not need to include both the starter and all sub-dependencies in the same project.

### 5.2. Viewing Spans Requires Tracing Infrastructure

To observe span names in Tempo, Zipkin, or an OpenTelemetry backend, you also need:

- A tracing bridge appropriate for your Spring Boot line.
- An exporter/collector configured with the proper endpoint and credentials.
- Sampling suitable for your test environment.
- Instrumented Spring components actually being invoked.
- Context propagation if execution crosses threads or asynchronous pipelines.

Simply registering `ModulithObservationConvention` **does not create a trace backend**. If you only have `MeterRegistry` and a metrics handler, you can verify changes on observations/meters but will not see any external spans.

## 6. Standard Example: Change Contextual Name, Keep Observation Name

### 6.1. Requirements

The shop system wants to:

- Keep the **observation name** `module.invocations` so existing metric queries do not break.
- Format the **contextual name** as `shop.module <moduleIdentifier>.<methodName>`.
- Preserve default low/high-cardinality key-values supplied by Spring Modulith.
- Exclude `orderId`, email addresses, dynamic request URLs, or user-generated class names from the name.

### 6.2. Implement the Convention

```java
package com.example.shop.observability;

import org.springframework.modulith.observability.ModulithContext;
import org.springframework.modulith.observability.ModulithObservationConvention;

public final class ShopModuleObservationConvention
        implements ModulithObservationConvention {

    @Override
    public String getContextualName(ModulithContext context) {

        String moduleId = context.getModule()
                .getIdentifier()
                .toString();

        String methodName = context.getInvocation()
                .getMethod()
                .getName();

        return "shop.module " + moduleId + "." + methodName;
    }
}
```

This mechanism uses the **technical identifier from the Spring Modulith model** and the method name from the invocation. These values come from **a bounded set of modules/methods in code**, independent of per-request IDs.

Do not override `getName()`, `getLowCardinalityKeyValues(...)`, or `getHighCardinalityKeyValues(...)`: default methods continue reading `ModulithContext`. As a result, the change has a clear scope: **making span names easier to read** while minimizing the risk of altering meters and tags used by dashboards.

### 6.3. Register as a Spring Bean

```java
package com.example.shop.observability;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithObservationConvention;

@Configuration(proxyBeanMethods = false)
public class ObservabilityNamingConfiguration {

    @Bean
    ModulithObservationConvention moduleObservationConvention() {
        return new ShopModuleObservationConvention();
    }
}
```

Ensure `ObservabilityNamingConfiguration` falls within the Spring Boot application's component scan scope or is explicitly `@Import`-ed. If the application already has another `ModulithObservationConvention` bean, establish a single policy; multiple beans of the same type can cause auto-configuration conflicts or ambiguity over which bean is selected.

### 6.4. Expected Outcome

Suppose a `reserve()` method on the `inventory` API is instrumented:

| Data | Before customization | After customization |
| --- | --- | --- |
| Observation name | Per default convention, e.g., `module.invocations` | **Still** `module.invocations` |
| Contextual name | Per `ModulithContext` default format | `shop.module inventory.reserve` |
| `module.identifier` | `inventory` | `inventory` |
| `module.method` | Executed method | Executed method |
| Module graph | Dependencies from source code | Unchanged |
| Event publication counter | Per dedicated mechanism | Unchanged by module-entry naming convention |

The "before" contextual name depends on how Spring Modulith builds `ModulithContext` in the version you run; avoid hardcoding a string before observing live data.

### 6.5. Module-Entry Pattern Across Multiple Calls

```mermaid
sequenceDiagram
    participant HTTP as HTTP Controller
    participant O as orders
    participant I as inventory
    participant P as payments

    HTTP->>O: placeOrder()
    Note over O: contextual name: shop.module orders.placeOrder
    O->>I: reserve()
    Note over I: contextual name: shop.module inventory.reserve
    I-->>O: result
    O-->>HTTP: order accepted
    HTTP->>P: Example of a separate call (if any)
    Note over P: Span exists only if call site is instrumented
```

This diagram shows naming capability, not a claim that an HTTP controller always calls `payments` or that all methods above produce spans. With event listeners, runtime relationships and trace parent–child structure also depend on publish, listener, and propagation configuration.

## 7. When Should You Override `getName()`?

### 7.1. Changing the Technical Name Is a Contract Change

A team aiming to standardize metric names with a `shop.` prefix might ask to change `module.invocations` to `shop.module.invocations`. In that case, `getName()` can be overridden:

```java
@Override
public String getName() {
    return "shop.module.invocations";
}
```

Place this method **inside the same `ShopModuleObservationConvention`**, and keep `getContextualName(...)` if custom span names are desired.

**Consequences to review beforehand:**

1. Metrics handlers may begin recording meters under the new name. Dashboards querying the old name will need updates.
2. During rolling deployments where old and new app versions run concurrently, the backend may receive both names for a while.
3. Alerts targeting `module.invocations` may stop tracking new data.
4. Some exporters apply their own naming conventions; names in Actuator and Prometheus may differ.
5. Renaming **does not create new modules** or change event payloads; it is an observability contract change.

This is why **when you only want to improve display names in traces, prefer `getContextualName(...)`**, avoiding changes to queried technical names.

### 7.2. Strictly Avoid Dynamically Generated Technical Names per Module or Request

Do not generate observation names like:

```text
module.invocations.orders
module.invocations.inventory
module.invocations.orders.1a2b3c-order-id
module.invocations.user.email@example.com
```

The first two may form a bounded set yet still scatter per-module measurements across multiple **metric names**; the `module.identifier` tag already exists for classification. The latter two embed per-request/per-user data and carry extreme cardinality risk.

In Micrometer, `ObservationConvention.getName()` **does not accept `ModulithContext` as a parameter**. The API is intentionally designed so the technical name stays stable at the convention level. If an implementation tries to pull request data from `ThreadLocal`, global state, or external mutable state to return a name, behavior becomes unpredictable, correlation breaks easily, and metric name explosion ensues.

### 7.3. Even Contextual Names Need a Bounded Value Set

Although span names can be more contextual, they should still be grounded in **stable operations**:

| Contextual name | Assessment |
| --- | --- |
| `shop.module orders.placeOrder` | Good: bounded module + method |
| `shop.module inventory.reserve` | Good: easy to distinguish processing step |
| `shop.module orders.placeOrder-<orderId>` | Avoid: creates a different name per order |
| `shop.module /orders/123456` | Avoid: URL contains specific ID |
| `shop.module orders.handle-<userEmail>` | Avoid: PII in traces |
| `shop.module orders.<dynamicErrorText>` | Avoid: hard to group and may leak sensitive error details |

When you need to know **which order** produced a span, use trace metadata compliant with security policy or search logs via correlation IDs. Do not solve that problem by embedding unique per-instance values into **span names**.

## 8. Preserving Low-Cardinality and High-Cardinality Keys

### 8.1. Why Not Replace the Entire Convention If You Only Need Names?

`ModulithObservationConvention` has methods that return key-values. When overriding only the contextual name, default methods continue pulling metadata from `ModulithContext`.

If you override `getLowCardinalityKeyValues(...)` and return only a new tag, you can accidentally **lose** default tags like `module.identifier` or `module.invocation-type`. That makes dashboards unable to filter by module, even if the new span names look clear.

Valid target example:

```text
contextual name = shop.module inventory.reserve

low-cardinality:
  module.identifier     = inventory
  module.name           = Inventory
  module.invocation-type = bean
  [other keys depending on instrumentation]

high-cardinality:
  module.method = ... (if emitted by the corresponding convention)
```

This listing is a **role description**; exact keys emitted as low/high-cardinality must be checked from `ModulithObservations` docs and runtime data for your version. `module.method` is listed in Spring Modulith docs for module-entry spans, but do not equate all span attributes with meter tags.

### 8.2. When You Must Add a Low-Cardinality Key

Suppose you want to append a fixed value `application.area=commerce`:

```java
import io.micrometer.common.KeyValues;
import org.springframework.modulith.observability.ModulithContext;

@Override
public KeyValues getLowCardinalityKeyValues(ModulithContext context) {

    // Preserve metadata supplied by Spring Modulith.
    KeyValues defaults = context.getLowCardinalityValues();

    return defaults.and("application.area", "commerce");
}
```

Add this method to your convention implementation only if genuinely needed. `application.area` does not vary by order ID or user ID, so it will not explode values like dynamic identifiers. However, **every new tag still multiplies time-series combinations** and should have a clear operational purpose.

If the library changes how `ModulithContext` is constructed across versions, verify preserved key-values with tests. Avoid overriding tags just to rename observations; those are separate requirements.

### 8.3. High Cardinality and Sensitive Data

Micrometer distinguishes:

- `lowCardinalityKeyValue`: small value set, suitable as a metric tag.
- `highCardinalityKeyValue`: metadata with many values, typically used in tracing; excluded from default metrics handlers.

Even when a value is marked "high cardinality," **that does not mean arbitrary PII can be exported**. Emails, tokens, payment details, and customer identifiers must still comply with organizational logging/tracing policies.

Customizing observation names **is not** the place for enriching user data; keep names anchored to module and operation.

## 9. Distinguishing Module-Entry Conventions from Event Metrics Customizers

Spring Modulith has two mechanisms often mentioned together that address different needs:

| Purpose | Extension point | Example |
| --- | --- | --- |
| Rename observations/spans when entering a module API | `ModulithObservationConvention` | `shop.module orders.placeOrder` |
| Rename the technical name of module-entry observations | Override `getName()` in `ModulithObservationConvention` | `shop.module.invocations` |
| Add business tags to **a dedicated counter** for a domain event | `ModulithEventMetricsCustomizer` | `sales.channel=web` for `OrderPlaced` |
| Inspect module structure | Spring Modulith `ApplicationModules` / `/actuator/modulith` | `orders → inventory` |
| Query current metrics | Spring Boot Actuator `/actuator/metrics` | Inspect timers/counters and tags |

Spring Modulith publishes two families of **event publication counters**:

- `module.events.published`: aggregate counter with tags such as `module.event.type`, `module.identifier`, `module.name`.
- `module.events.published.<moduleIdentifier>.<simpleEventTypeName>`: per-event-type counter extensible via a customizer.

Those counters track **event publications**. Changing `getContextualName(...)` on module-entry observations **does not rename those two counter families**. To add tags to per-event counters, use the event metrics customizer; to inspect a module invocation in tracing, use the observation convention.

This is an important conceptual boundary: **the module graph describes structure**, **module-entry observations describe instrumented interactions**, and **event metrics describe recorded publications**.

## 10. Testing Naming Logic and Bean Wiring

### 10.1. Unit Test Without Starting the Full Application

Because `getContextualName(...)` is a pure method based on `ModulithContext`, it can be tested with JUnit 5 and Mockito. Example:

```java
package com.example.shop.observability;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.lang.reflect.Method;

import org.aopalliance.intercept.MethodInvocation;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModuleIdentifier;
import org.springframework.modulith.observability.ModulithContext;
import org.springframework.modulith.observability.ObservedModule;

class ShopModuleObservationConventionTests {

    interface ExampleOperations {
        void reserve();
    }

    @Test
    void createsReadableNameFromModuleAndMethod() throws Exception {
        ModulithContext context = mock(ModulithContext.class);
        ObservedModule module = mock(ObservedModule.class);
        MethodInvocation invocation = mock(MethodInvocation.class);
        Method method = ExampleOperations.class.getMethod("reserve");

        when(context.getModule()).thenReturn(module);
        when(context.getInvocation()).thenReturn(invocation);
        when(module.getIdentifier())
                .thenReturn(ApplicationModuleIdentifier.of("inventory"));
        when(invocation.getMethod()).thenReturn(method);

        var convention = new ShopModuleObservationConvention();

        assertThat(convention.getContextualName(context))
                .isEqualTo("shop.module inventory.reserve");

        assertThat(convention.getName())
                .isEqualTo(ModulithContext.DEFAULT_CONVENTION_NAME);
    }
}
```

This test verifies two things:

1. The contextual name is built properly from the identifier and method.
2. The technical name `getName()` remains the default.

This is a **unit test** of naming logic; it does not prove components are instrumented by Spring Modulith when the app runs. If another library version lacks the illustrated APIs, adapt the source and dependencies to that version's Javadoc.

### 10.2. Verify Spring Actually Sees the Convention Bean

Example in an integration test:

```java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.modulith.observability.ModulithObservationConvention;

@SpringBootTest
class ModuleObservationWiringTests {

    @Autowired
    ApplicationContext applicationContext;

    @Test
    void customConventionBeanIsRegistered() {

        var beans = applicationContext
                .getBeansOfType(ModulithObservationConvention.class);

        assertThat(beans).containsKey("moduleObservationConvention");
        assertThat(beans.get("moduleObservationConvention"))
                .isInstanceOf(
                    com.example.shop.observability
                        .ShopModuleObservationConvention.class
                );
    }
}
```

This test only confirms **the bean is present** in the context; it does not prove auto-configuration selected that bean for module-entry instrumentation. The next step is invoking a Spring bean on a module API and **verifying a live observation/span** with the new contextual name.

### 10.3. Verifying via a Diagnostic Handler

To verify the exact names Micrometer receives, in staging/test you can add a diagnostic `ObservationHandler`:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("obs-name-debug")
class ObservationNameProbe
        implements ObservationHandler<Observation.Context> {

    private static final Logger log =
            LoggerFactory.getLogger(ObservationNameProbe.class);

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context.getName() != null
            && context.getName().equals("module.invocations");
    }

    @Override
    public void onStart(Observation.Context context) {
        log.info("module observation started: name={} contextual={}",
                context.getName(),
                context.getContextualName());
    }

    @Override
    public void onStop(Observation.Context context) {
        log.info("module observation stopped: name={} contextual={}",
                context.getName(),
                context.getContextualName());
    }
}
```

Attach the `obs-name-debug` profile to limit logging scope; do not deploy a handler logging all requests/metadata to production just to check names.

**Note on the handler:** It only sees observations passing through **the same `ObservationRegistry`** and accepted by `supportsContext()`. If you changed `getName()` to `shop.module.invocations`, update the `context.getName().equals("module.invocations")` filter in the example accordingly. If an observation is filtered out by a predicate or instrumentation does not apply, the handler will see nothing.

An illustrative log output:

```text
module observation started:
  name=module.invocations
  contextual=shop.module inventory.reserve

module observation stopped:
  name=module.invocations
  contextual=shop.module inventory.reserve
```

If the tracing backend shows no span while the probe logs observations, the issue likely lies in the **tracing bridge, sampling, exporter, or backend query**; do not immediately assume the convention is broken.

## 11. Verifying Results in Actuator, Metrics, and Traces

### 11.1. Actuator Metrics

Example configuration for a local environment:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,modulith"
```

When the application is running, first query:

```bash
curl -i http://localhost:8080/actuator/metrics
```

If a metrics handler creates a timer for module-entry observations and the meter has received activity, you can look up `module.invocations`:

```bash
curl -i http://localhost:8080/actuator/metrics/module.invocations
```

Here, whether a meter appears depends on the actual registry, handler, and instrumentation. **Do not treat an HTTP 404 for the meter name as definitive proof that module-entry observations are not created**: the bean may not have been invoked yet, no metrics handler may be registered, the meter may not exist yet, or the metric may be filtered out.

If you overrode `getName()` to `shop.module.invocations`, check `/actuator/metrics` to confirm the **new meter name** before querying it.

### 11.2. Actuator Modulith Graph

```bash
curl -i http://localhost:8080/actuator/modulith
```

This endpoint exposes **application module metadata** and detected dependencies. It does not list observation contextual names. Use it to confirm `inventory` is indeed a module and where exposed APIs reside, then compare with `module.identifier` on spans.

Do not use span renaming as a way to "rename modules" in the module graph. The two metadata systems serve different purposes.

### 11.3. Trace Backend

Once a tracing backend is configured, send a request that triggers `OrderManagement.placeOrder()` and `InventoryManagement.reserve()`. In the trace, check:

- Which spans come from HTTP instrumentation vs. module-entry instrumentation.
- Whether the module-entry span's `name` matches `shop.module inventory.reserve`.
- Whether attributes `module.identifier`, `module.name`, `module.invocation-type`, and `module.method` are still present.
- Whether parent–child relationships reflect the actual execution order.
- Whether an asynchronous event listener preserves trace context or appears in a separate trace.

If your trace backend supports searching by span name, check whether filters/search queries still use the **old** name. Changing contextual names can cause legacy tracing queries to stop matching spans even though instrumentation still works.

### 11.4. Prometheus Exporter May Transform Meter Names

If `micrometer-registry-prometheus` is present and `/actuator/prometheus` is exposed:

```bash
curl -s http://localhost:8080/actuator/prometheus
```

Prometheus normalizes metric names and label keys. `module.invocations` in Micrometer may be exported in a different form per naming conventions; do not pass the Prometheus-normalized name to `/actuator/metrics/{name}`.

Changing a span's **contextual name** is usually not how metrics are broken down by module: use a tag such as `module.identifier`. That lets dashboards measure **rate/latency** without needing a separate metric name per method.

## 12. Context Propagation and Limits of Renaming

### 12.1. Renaming Does Not Create Parent–Child Links on Its Own

An event listener may run on a dedicated executor. If context propagation is not configured, the listener may produce a span whose name **matches the custom convention** yet lands in a **separate trace**.

Example:

```text
Trace A:
  HTTP POST /orders
  └── shop.module orders.placeOrder

Trace B:
  shop.module payments.onOrderPlaced
```

A clean name does not fix trace linkage. Check the listener execution model, executor, Micrometer Context Propagation, and tracing bridge. In compatible Spring Framework/Boot versions, `ContextPropagatingTaskDecorator` is one mechanism usable on executors, provided it is configured on the exact executor running the listener.

### 12.2. When Expected Spans Are Missing from Traces

Not seeing `shop.module inventory.reserve` may be caused by:

1. The bean/method does not belong to an instrumented **application module API**.
2. Code instantiates objects with `new` or performs self-invocation bypassing Spring proxies.
3. The bean is an internal implementation, or does not pass through a supported pointcut.
4. The custom convention bean was not picked up by auto-configuration.
5. Tracing bridge, exporter, or sampling is misconfigured.
6. The trace backend is filtering by an old service/span name.
7. Context propagation is missing when execution switches threads.

Investigation should start with **code flow and instrumentation points**. Changing `getName()` or adding tags will not make an uninstrumented method emit spans.

### 12.3. Observation Context and Metric Tags May Propagate Differently

Spring Modulith has mechanisms for attaching/propagating module metadata across related observations. When a child observation inherits module tags from a parent, the tag may reflect **the module currently observed in context**, not necessarily the module owning every nested method.

If `module.identifier` looks unexpected, inspect **the current span, parent span, and module graph**, then check module instrumentation and context propagation. Changing the span's contextual name will not fix why a tag was inherited unexpectedly.

## 13. Safe Rollout Process

### Step 1 — Lock Down the Naming Contract Before Coding

Write down the expectations explicitly:

```text
Observation name:  module.invocations
Contextual format: shop.module {moduleIdentifier}.{methodName}
Module tags:       preserve Spring Modulith defaults
Scope:             module-entry observations
No PII/IDs:        do not include order ID, user ID, email, or payload
```

If changing the technical name as well, explicitly record **old name → new name** and affected dashboards/alerts.

### Step 2 — Add Correct Compile/Runtime Dependencies

Use `spring-modulith-observability-api` at compile scope and the Insight starter/observability-core at runtime according to your project's dependency management. Confirm the app uses compatible Spring Boot and Spring Modulith versions.

### Step 3 — Implement the Convention and Register the Bean

Create `ShopModuleObservationConvention` overriding only `getContextualName(...)` and register the bean via `@Configuration`. Keep the class in a package scanned by Spring Boot.

### Step 4 — Unit Test Naming Logic in Isolation

Mock `ModulithContext` to verify that a given module/method yields the expected contextual name, and `getName()` remains the default. Add a second case with a different method to prevent accidentally hardcoding a single name.

### Step 5 — Integration Test Module Instrumentation

Start an appropriate Spring Boot test context and invoke a **bean in a module API** from outside the boundary (e.g., an `orders` module bean calling an `inventory` API bean). Use a tracing test handler or probe to confirm **an observation is actually created** with the new name.

### Step 6 — Verify Tags Are Not Lost

Inspect `module.identifier`, `module.name`, `module.invocation-type`, and `module.method` in traces or observation data to ensure they still reflect the module/method accurately. Do not assert only the span name.

### Step 7 — Compare Before and After in Staging

Test the same business operation before and after renaming:

| Criterion | Expectation when changing only contextual name |
| --- | --- |
| Module graph | Unchanged |
| Business execution count | Unchanged |
| Technical observation name | Unchanged |
| Module-entry span name | Updated to the new pattern |
| Module tags | Unchanged |
| Event publication counters | Unchanged |
| Tracing topology | Unchanged, apart from sampling/async differences |
| Metrics dashboards | No meter rename required |

### Step 8 — Update Operational Documentation

Document the technical name, contextual name pattern, module tags, trace query procedures, library versions, sampling config, and related alerts. If `getName()` was changed, update Actuator/Prometheus queries and design a dashboard transition strategy while two versions run side by side.

## 14. Diagnosing Common Errors

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| New contextual name not visible | Convention bean not scanned/selected; method not instrumented | Bean lookup, instrumentation, probe |
| Naming unit test PASSES but trace unchanged | Tested only pure function, not Spring wiring | Integration test with real Spring beans |
| Span has new name but metric missing | No metrics handler/registry, or wrong query name | `/actuator/metrics`, registry, filters |
| Metric name changed unexpectedly | Overrode `getName()` | Inspect implementation and config diff |
| Dashboard loses data after deploy | Query still uses old meter name | Check new name, dual-version transition |
| Trace search cannot find spans | Filter still uses old span name | Check raw traces/new name |
| Span name contains UUID or email | Contextual name pulls dynamic input | Switch to bounded module/method |
| `module.identifier` tag missing | Overrode low-cardinality keys without keeping defaults | Inspect `getLowCardinalityKeyValues` |
| Span detached from HTTP trace | Missing context propagation or intentionally separate trace | Executor, async listener, sampling |
| No module-entry span at all | Not going through module proxy/API or tracing not configured | Pointcut, bean type, bridge/exporter |
| Too many meter names | Dynamically generated observation name | Keep `getName()` constant; classify via tags |
| Confused event counter with module timer | Queried wrong metric family | Compare `module.events.published` and `module.invocations` |
| Context returns multiple conventions | Conflicting configs or different auto-config selection | Inspect bean count and selection policy |
| Actuator HTTP 404 | Endpoint not exposed/missing dependency/wrong port | Exposure, base path, management port |
| Actuator HTTP 403 | Caller lacks permission | Spring Security and proxy authorization |

**How to triage:** When the span name is wrong but observations appear, check the convention first. When **no observation exists at all**, check instrumentation points and the registry first. When observations exist but the backend receives nothing, check handlers/exporters/sampling first. When metrics are right but dashboards fail, check naming conventions and queries first.

## 15. Practice Exercise: Naming Convention for an Order Flow

Suppose a modular monolith has:

```text
orders:
  OrderManagement.placeOrder()
inventory:
  InventoryManagement.reserve()
payments:
  PaymentManagement.authorize()
```

Requirements from the operations team:

- Module-entry span names follow `shop.module {module}.{method}`.
- Existing metrics using the `module.invocations` observation name remain unchanged.
- Every module-entry span retains its invocation identifier and type.
- Do not include `orderId` or email addresses in names.
- If the `payments` module processes an async listener, trace context must be verified separately.

### 15.1. Expected Results

| Instrumented call site | Expected contextual name | Module tag |
| --- | --- | --- |
| `OrderManagement.placeOrder()` | `shop.module orders.placeOrder` | `orders` |
| `InventoryManagement.reserve()` | `shop.module inventory.reserve` | `inventory` |
| `PaymentManagement.authorize()` | `shop.module payments.authorize` | `payments` |

Note that this is a **naming template**, not a promise that all three methods always appear in one trace. A real business flow must actually invoke the corresponding instrumentation points.

### 15.2. Checks to Perform

| Test ID | Action | PASS criteria |
| --- | --- | --- |
| T1 | Mock context `inventory.reserve` | Contextual name matches template |
| T2 | Call `getName()` | Returns default technical name |
| T3 | Inspect Spring beans | One expected convention bean exists |
| T4 | Trigger module-entry invocation | Observation created with new contextual name |
| T5 | Read trace/span tags | `module.identifier` and `module.method` match accurately |
| T6 | Read Actuator Metrics | No unintended meter rename |
| T7 | Publish `OrderPlaced` if present | Event counter not renamed by this convention |
| T8 | Run async listener | Distinguish name changes from context propagation |
| T9 | Test multiple orders with different UUIDs | Span name remains the same operation template |
| T10 | Compare dashboards before/after | Queries/timers do not break from technical renames |

### 15.3. Anti-Pattern Scenarios

A developer proposes:

```java
return "shop.module.orders.placeOrder."
        + orderId.toString();
```

Although this name helps locate an order when looking at a single trace, it creates **one span name per order**, making aggregation difficult, exploding unique names, and potentially leaking business data. The fix is to keep the contextual name at `orders.placeOrder`, then use trace IDs/log correlation (under appropriate data policies) to locate a specific transaction.

Another proposal is changing `getName()` to `"module.invocations." + moduleId`. However, `getName()` does not receive context, and its return value should be a technical constant. To gather latency statistics per module, **keep one meter name** and group by the `module.identifier` tag when provided by the registry and metrics handler.

## 16. Self-Check Questions

1. How do `getName()` and `getContextualName(ModulithContext)` differ?
2. Why should `module.invocations` remain stable when you only want to improve span readability?
3. In Spring Modulith, which data on `ModulithContext` lets you build a name from the module identifier and method?
4. If you rename a module-entry span, does `/actuator/modulith` automatically change the module graph?
5. Why should you avoid putting `orderId` or `customerEmail` in the contextual name?
6. What information can be lost if you override `getLowCardinalityKeyValues(...)` without preserving defaults?
7. How does `ModulithObservationConvention` differ from `ModulithEventMetricsCustomizer`?
8. Why is a unit test of `getContextualName(...)` insufficient to prove runtime module spans have been renamed?
9. If the application context has the convention bean but no traces appear, which layers should you inspect?
10. When an `@Async` listener has the right span name but lands in a separate trace, is the observation name the cause?
11. If you change `getName()` to `shop.module.invocations`, what must be checked on dashboards, alerts, and exporters?
12. In a trace containing both HTTP spans and module-entry spans, how do you tell which span was instrumented by Spring Modulith?
13. Why might a public method in an `internal` package not necessarily create a module-entry observation?
14. When is the `module.identifier` tag more useful than embedding the identifier into the meter name?
15. How do you compare before/after results to prove naming improved without breaking metrics?

## 17. Official References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module-entry observability, `ModulithObservationConvention`, spans, and event metrics.
- [Spring Modulith — ModulithObservationConvention API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservationConvention.html): `getName()`, `getContextualName(...)`, and key-value methods.
- [Spring Modulith — ModulithContext API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithContext.html): module metadata, invocation, and contextual name.
- [Spring Modulith — ObservedModule API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ObservedModule.html): identifier, display name, method, and event listener invocation.
- [Spring Modulith — DefaultModulithObservationConvention API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/support/DefaultModulithObservationConvention.html): default convention.
- [Micrometer — Observation Convention](https://javadoc.io/doc/io.micrometer/micrometer-observation/latest/io/micrometer/observation/ObservationConvention.html): name, contextual name, and key-values.
- [Micrometer Tracing — Configuring with Micrometer Observation](https://docs.micrometer.io/tracing/reference/configuring.html): span names, scopes, and trace handling.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): `ObservationRegistry`, conventions, filters, and context propagation.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): meter names, tags, and Actuator metrics endpoint.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): tracing bridge, sampling, and exporters.

> **Remember:** Customizing module-entry observation names has two levels: **`getName()`** is the technical name that can affect meters/queries; **`getContextualName(ModulithContext)`** is the contextual name that usually makes spans more readable. When the goal is simply clearer traces, change the contextual name based on **bounded module identifier + method**, keep the technical name and default metadata intact, and verify with unit tests, Spring context checks, Actuator, and a trace backend. This connects runtime traces to the module graph without distorting modular architecture metrics.
