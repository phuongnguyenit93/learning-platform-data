# Customizing High-Cardinality Key Values

> **Chapter:** Observation convention  
> **Context:** Spring Modulith in a Spring Boot application. This lesson focuses on customizing **high-cardinality key values** of observations at application module entry points, reading them in tracing, and preserving bounded-value metric dimensions.

## Learning Objectives

After studying this lesson, you will be able to:

1. Explain low-cardinality and high-cardinality key values in Micrometer Observation, along with their consequences for metrics and tracing.
2. Identify Spring Modulith's default keys in a **module entry observation**, especially `module.method`.
3. Write a `ModulithObservationConvention` Spring bean to append a high-cardinality key, **preserve default keys**, and avoid unintended observation name changes.
4. Choose appropriate diagnostic data while avoiding putting request IDs or sensitive data into metric tags.
5. Verify results in a trace backend and diagnose why a custom key does not appear.

## 1. Practical Need

Suppose the `shop-service` application has these application modules:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── CheckoutService.java
│   └── OrderPlaced.java
├── pricing
│   └── PriceCalculator.java
└── inventory
    └── internal
        └── OnOrderPlaced.java
```

The `orders` module calls a public bean in `pricing.PriceCalculator`. Spring Modulith can create a **module entry observation** when the call enters the `pricing` module. When Micrometer Tracing and an exporter are configured, that observation can become a span containing metadata about the module, method, and invocation type.

Operators need to distinguish two overloads:

```java
BigDecimal calculate(String sku);
BigDecimal calculate(String sku, int quantity);
```

One approach is adding `module.java.signature` to see the **full Java signature** on the span. However, putting the signature or a per-request `orderId` into a metric label can cause the monitoring system to create far too many time series.

The problem to solve is: **how do you add detailed information to traces without distorting metric counts or losing Modulith's default keys?**

## 2. Low Cardinality and High Cardinality

**Cardinality** is the number of distinct values a key takes across the observed dataset.

| Criterion | Low-cardinality key values | High-cardinality key values |
| --- | --- | --- |
| Number of values | Small, bounded, predictable | Can be large or highly variable |
| Example | `module.identifier=orders`, `module.invocation-type=bean` | `business.correlation_id=<individual ID>` |
| Typical destination | Metric labels and trace attributes | Trace attributes; excluded from metric labels under normal conventions |
| Storage impact | Series count remains manageable | Does not bloat metric series if kept as a high key, but increases trace volume |
| Constraints | Frequent value changes can split metric history | Must control secrets, PII, payload size, and retention |

In Micrometer, an `ObservationConvention<T>` can return two `KeyValues` sets:

```java
KeyValues getLowCardinalityKeyValues(T context);
KeyValues getHighCardinalityKeyValues(T context);
```

Metrics observation handlers generally consume only **low-cardinality keys** to prevent time-series explosion. Tracing handlers can use both high and low keys to populate span attributes. Whether data actually reaches the backend also depends on sampling, exporters, filtering, and attribute limits.

### 2.1. Consequences of Attaching Individual IDs to Metrics

Suppose 100,000 orders produce 100,000 different `orderId` values. Using `orderId` as a timer or counter label:

```text
module.invocations{module="orders",orderId="A0001"}
module.invocations{module="orders",orderId="A0002"}
module.invocations{module="orders",orderId="A0003"}
...
```

The number of time series can grow nearly proportionally to the order count. Adding extra dimensions such as status, instance, and environment multiplies combinations even further.

Putting an ID in a **high-cardinality span attribute** can help trace a specific execution, yet it is **not safe by default**: traces still have retention limits, access controls, and storage costs. Never put emails, tokens, payment details, or raw personal data into tracing.

## 3. Default Keys of a Module Entry Observation

Spring Modulith defines `ModulithObservations.LowKeys` and `ModulithObservations.HighKeys` for observations at module entry.

| Key | Group | Description |
| --- | --- | --- |
| `module.identifier` | **Low** | Logical identifier of the entered application module |
| `module.name` | **Low** | Display name of the application module |
| `module.invocation-type` | **Low** | Invocation type, such as `bean` or `event listener` |
| `module.method` | **High** | Method executed at the module entry point |

The constant names in the API:

```java
ModulithObservations.LowKeys.MODULE_IDENTIFIER;
ModulithObservations.LowKeys.MODULE_NAME;
ModulithObservations.LowKeys.INVOCATION_TYPE;
ModulithObservations.HighKeys.MODULE_METHOD;
```

These are constants describing keys, not calls you must invoke at startup.

**Easy pitfall:** trace documentation may list all four attributes together in a single "module entry span tags" table, yet at the Micrometer convention level, `module.method` belongs to the **high-cardinality** group. Knowing the exact group helps avoid mistakenly putting methods into metric labels.

### 3.1. Why Is `module.method` a High Key?

Details of a specific method are useful when inspecting a span, for instance:

```text
module.identifier = pricing
module.method     = PriceCalculator.calculate(String,int)
```

The set of methods is bounded for a given software release, yet the count can grow with the system and this level of detail is typically only needed for tracing. Spring Modulith deliberately classifies the method in the high group, while keeping aggregate dimensions like module and invocation type in the low group.

### 3.2. Module Graph and Event Metrics Are Separate Sources

| Source | Primary data | Contains module entry span high-cardinality values? |
| --- | --- | --- |
| `/actuator/modulith` | Application module structure and dependencies | No |
| `/actuator/metrics` | Meter names, measurements, available tags | High keys are not expected as metric dimensions |
| Tracing backend | Spans, parent–child links, attributes, status | Possibly, if the span is collected and the exporter preserves attributes |
| `module.events.published` | Count of event publications | Not governed by the module entry convention |

Event metrics and module entry observations serve distinct goals. A custom convention for module entry **does not automatically alter** the `module.events.published` counter.

## 4. Spring Modulith's Extension API

Spring Modulith provides:

```java
org.springframework.modulith.observability.ModulithObservationConvention
org.springframework.modulith.observability.ModulithContext
```

`ModulithObservationConvention` specializes `ObservationConvention<ModulithContext>` and defines these methods:

| Method | Function |
| --- | --- |
| `getName()` | Sets the technical name for the observation |
| `getContextualName(ModulithContext)` | Contextual name, helpful when viewing spans |
| `getLowCardinalityKeyValues(ModulithContext)` | Keys for aggregated metrics dimensions |
| `getHighCardinalityKeyValues(ModulithContext)` | Keys for detailed diagnostic tracing info |
| `supportsContext(Observation.Context)` | Indicates which context types the convention supports |

`ModulithContext` extends `Observation.Context` and provides:

```java
context.getModule();                  // Observed module
context.getInvocation();              // MethodInvocation of the call
context.getApplicationName();         // Application name, may be null
context.getLowCardinalityValues();    // Default low keys
context.getHighCardinalityValues();   // Default high keys
context.getContextualName();          // Contextual name
```

Modulith's default convention draws data from `ModulithContext`. When customizing high keys, **start from the default set and then append**, keeping keys like `module.method` intact.

## 5. Preparing Dependencies and Tracing

If application code directly imports `ModulithObservationConvention`/`ModulithContext`, place the API artifact on the **compile classpath**:

```groovy
dependencies {
    implementation 'org.springframework.modulith:spring-modulith-observability-api'
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
```

The example assumes Spring Boot and the Spring Modulith BOM/dependency management already select **compatible versions**. Never mix Modulith jars from different release lines arbitrarily. To view spans in a backend, add a tracing bridge and exporter, such as **Spring Boot 3.5 + OpenTelemetry/OTLP HTTP**:

```groovy
dependencies {
    implementation 'org.springframework.modulith:spring-modulith-observability-api'
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
    runtimeOnly 'io.micrometer:micrometer-tracing-bridge-otel'
    runtimeOnly 'io.opentelemetry:opentelemetry-exporter-otlp'
}
```

```yaml
spring:
  application:
    name: shop-service

management:
  tracing:
    sampling:
      probability: 1.0          # For lab use only.
  otlp:
    tracing:
      endpoint: http://localhost:4318/v1/traces
  endpoints:
    web:
      exposure:
        include: health,info,modulith,metrics
```

In Spring Boot 4.x, tracing starter groups and OTLP configuration paths changed. Follow the docs matching the Boot version you run instead of copying Boot 3.5 properties verbatim. Inside Docker/Kubernetes, `localhost` from the app does not automatically point to a collector in another container/pod.

## 6. Main Example: Appending the Java Method Signature

Goal: add high key `module.java.signature` with the full signature, e.g., `public java.math.BigDecimal ...PriceCalculator.calculate(java.lang.String,int)`. We do not read **argument values** of the method.

### 6.1. Registering the Custom Convention

```java
package com.example.shop.observability;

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
            public KeyValues getHighCardinalityKeyValues(ModulithContext context) {
                // Keep module.method and default high keys intact.
                KeyValues defaults =
                        ModulithObservationConvention.super
                                .getHighCardinalityKeyValues(context);

                // Read declared method signature; do not access runtime arguments.
                String signature =
                        context.getInvocation().getMethod().toGenericString();

                return defaults.and("module.java.signature", signature);
            }
        };
    }
}
```

APIs used:

- `getHighCardinalityKeyValues(ModulithContext)` is a default method on `ModulithObservationConvention`.
- `getInvocation()` supplies the `MethodInvocation` of the instrumented call.
- `getMethod().toGenericString()` returns the **Java method signature** without re-executing business logic.
- `KeyValues.and(String, String)` creates a new `KeyValues` set with the extra key and value.

Overriding only the high-cardinality method preserves default behavior for `getName()`, `getContextualName(...)`, `getLowCardinalityKeyValues(...)`, and `supportsContext(...)`.

### 6.2. Mistake That Drops Default Keys

If you write:

```java
@Override
public KeyValues getHighCardinalityKeyValues(ModulithContext context) {
    return KeyValues.of(
            "module.java.signature",
            context.getInvocation().getMethod().toGenericString()
    );
}
```

you **replace the entire** default high-keys set. Then `module.method` can vanish from spans and break queries/dashboards that rely on it.

Instead:

```java
KeyValues defaults =
        ModulithObservationConvention.super.getHighCardinalityKeyValues(context);
return defaults.and("module.java.signature", signature);
```

Avoid naming a new key `module.method`. If you intentionally replace a default key, understand `KeyValues` merge/deduplication rules and update the relevant tracing query contracts.

### 6.3. Sample Business Bean

```java
// com/example/shop/pricing/PriceCalculator.java
package com.example.shop.pricing;

import java.math.BigDecimal;
import org.springframework.stereotype.Service;

@Service
public class PriceCalculator {

    public BigDecimal calculate(String sku, int quantity) {
        return BigDecimal.valueOf(100000L * quantity);
    }
}
```

The `orders` module calls `PriceCalculator` through a Spring bean in the module API. When Modulith instruments the entry point, an illustrative span may contain:

```text
Span: pricing.PriceCalculator.calculate
  module.identifier      = pricing
  module.name            = Pricing
  module.invocation-type = bean
  module.method          = <default value recorded by Modulith>
  module.java.signature  = public java.math.BigDecimal
                           com.example.shop.pricing.PriceCalculator
                           .calculate(java.lang.String,int)
```

Actual output depends on proxy type, intercepted method, Modulith version, tracer bridge, and how the backend displays attributes. This example does not promise the span name will always match that exact string.

### 6.4. Should a Java Signature Be Called High Cardinality?

The number of Java signatures in a single release is finite. Even so, a signature is a **method-level technical detail**, better suited for tracing, and there is no need to create per-method metric dimensions when observing module boundaries. Using the high-key channel is a **design decision about where data is consumed**, not a statement that every method signature is unbounded or sensitive.

## 7. If You Want to Use a Business Correlation ID

A reliable `orderId` or correlation ID can assist in investigating multiple operations. Keep these rules clear:

1. The ID is generated/validated by the system, not taken from arbitrary user input.
2. It contains no emails, phone numbers, tokens, payment details, or PII.
3. Its length, character set, and storage scope are bounded.
4. It is attached only to **the exact observation/span** needing traceability.
5. It is never automatically turned into a metric label.

### 7.1. Application-Created Business Observations

If you only need to attach a correlation ID to a specific business step, create a dedicated observation:

```java
package com.example.shop.orders.internal;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.util.function.Supplier;
import org.springframework.stereotype.Component;

@Component
class CheckoutTracing {

    private final ObservationRegistry registry;

    CheckoutTracing(ObservationRegistry registry) {
        this.registry = registry;
    }

    <T> T observe(String correlationId, Supplier<T> action) {
        // correlationId is already generated and validated by the caller layer.
        return Observation.createNotStarted("orders.checkout", registry)
                .highCardinalityKeyValue("business.correlation_id", correlationId)
                .observe(action);
    }
}
```

Usage:

```java
var result = checkoutTracing.observe(correlationId,
        () -> orderService.placeOrder(command));
```

When tracing is enabled, this observation can produce a span carrying `business.correlation_id`. It **does not automatically add** that attribute to every module entry span. Child spans can be correlated via **the same trace**, though they do not automatically copy all high-key attributes from the parent span.

### 7.2. Having the Convention Read Data from Context?

`ModulithContext` inherits `Observation.Context`'s metadata storage API, such as `put(...)` and `get(...)`. Conceptually, if a component **already stored** a valid value into the context before the convention runs, a custom convention can read it:

```java
// Illustrating value lookup only; Modulith does not create this key automatically.
Object raw = context.get("business.correlation_id");
if (raw instanceof String correlationId && !correlationId.isBlank()) {
    return defaults.and("business.correlation_id", correlationId);
}
return defaults;
```

This snippet is **incomplete on its own**, because another mechanism must insert the ID into **the exact `ModulithContext`** at the right lifecycle moment. Do not silently assume `orderId` is available just because the module processes orders. Check Micrometer's lifecycle and Modulith's actual integration before adopting this pattern.

### 7.3. Never Capture All Arguments Automatically

Avoid doing this:

```java
// DO NOT use in real systems.
String rawArgs =
        java.util.Arrays.toString(context.getInvocation().getArguments());
return defaults.and("module.arguments", rawArgs);
```

Method arguments can contain passwords, API tokens, emails, payment data, and huge DTOs. Calling `toString()` can also trigger overhead or unintended lazy loading. Define an **allowlist of fields**, sanitize, and truncate values if per-execution metadata is truly needed.

## 8. Choosing the Right Extension Mechanism

| Mechanism | Scope | When to use |
| --- | --- | --- |
| `ModulithObservationConvention` | Module entry observations instrumented by Spring Modulith | Want to add high keys safely derivable from `ModulithContext` |
| `Observation.highCardinalityKeyValue(...)` | An observation created/managed by the application itself | Want to add metadata to a specific business step |
| `ModulithEventMetricsCustomizer` | Spring Modulith event publication counters | Want to add **low-cardinality** tags per domain event type |
| `ObservationFilter` | Observation contexts across Micrometer's lifecycle | Want conditional metadata adjustments; must verify execution timing and blast radius |

`ModulithEventMetricsCustomizer` **is not** the API for adding high-cardinality span attributes to module entry points. Conversely, `ModulithObservationConvention` does not directly alter the `module.events.published` counter.

## 9. Visualizing Data Flow After Customization

```mermaid
flowchart LR
    A["Call to module API<br/>or instrumented listener"] --> B["ModulithContext"]
    B --> C["ModulithObservationConvention"]
    C --> L["Low keys<br/>identifier / name / invocation type"]
    C --> H["High keys<br/>method / java.signature"]
    L --> M["Micrometer metrics"]
    L --> T["Tracing spans"]
    H --> T
    T --> E["OTel or Brave"]
    E --> D["Trace backend"]
```

This diagram is logical: different observation handlers can consume different sets of values. Defining high keys in a convention **does not guarantee** they appear in the UI if spans are not sampled or if an exporter strips attributes.

### 9.1. Why Does `/actuator/metrics` Not Show High Keys?

The endpoint:

```http
GET /actuator/metrics
```

returns meters/metrics in the Micrometer registry. The high key `module.java.signature` is not expected to be a metric label. Therefore, **not seeing it at this endpoint is normal**.

To verify high keys, open a **module entry span** in the trace UI and inspect its attributes. If the application only installs Micrometer metrics without a tracing bridge/exporter, high keys cannot be verified through a tracing UI.

### 9.2. Event Metrics and Module Spans Have Independent Purposes

Spring Modulith provides the `module.events.published` counter and `module.events.published.<moduleIdentifier>.<simpleEventTypeName>` counters. They answer **how many times an event was published**, whereas module entry spans answer **which module entry point was called at runtime**.

`module.method` or `module.java.signature` are not default dimensions on event counters. If you need to customize event counters, use the event metrics SPI and avoid creating series per `orderId`.

## 10. Verification Procedure in Practice

### Step 1 — Confirm the Module Graph

If Actuator is exposed appropriately:

```http
GET http://localhost:8080/actuator/modulith
```

Verify `orders`, `pricing`, and the exposed APIs. This endpoint presents **architectural structure**, not high-cardinality values.

### Step 2 — Confirm the Convention Bean

Ensure the application starts without classpath errors. Verify there is only one convention bean matching Modulith or that bean selection rules are unambiguous. If your IDE cannot resolve the interface, check that `spring-modulith-observability-api` is in compile scope.

### Step 3 — Invoke a Business Flow Crossing a Module Boundary

Trigger a request causing `orders` to call the API bean at `pricing.PriceCalculator`. In a lab setting, you can set sampling to 100% and ensure the collector/backend is listening.

### Step 4 — Locate the Module Entry Span

In Zipkin/Tempo/Jaeger or an equivalent trace backend, look for:

```text
module.identifier      = pricing
module.invocation-type = bean
module.method          = ...
module.java.signature  = ...
```

Expected result: both the default keys and the new key appear together on the span. If `module.method` disappears after the change, check whether your convention method **preserved defaults**.

### Step 5 — Check Metrics

Inspect `/actuator/metrics` or your metrics backend. `module.java.signature` **should not appear** as a metric label merely from a custom high-key convention. If it does, look for code adding that key to `getLowCardinalityKeyValues(...)`, custom metric tags, or another observation.

### Step 6 — Compare Overloads/Proxies

If there are two overloads of `calculate`, invoke both and compare `module.java.signature` on the spans. If the signature shows the interface method instead of the implementation, inspect the proxy and `MethodInvocation` object rather than assuming the method did not run.

### Step 7 — Test an Asynchronous Listener

When `inventory` has an `@ApplicationModuleListener`, the custom high key can appear on the listener span if it is instrumented. However, the listener may land in a separate trace if tracing context is not propagated across the executor. A custom convention **does not fix context propagation bugs**.

## 11. Important Limitations

### 11.1. High Cardinality Does Not Mean Secure

A high key may carry per-request values, yet tracers/exporters can still transmit it over the network to a backend and retain it for days. Do not put PII, secrets, bearer tokens, or full request payloads into traces.

### 11.2. Span Attributes Also Carry Cost

Even without bloating metric time series, excessive attributes increase span size, storage cost, export latency, and troubleshooting effort. Keep a small set of purposeful keys.

### 11.3. Sampling and Attribute Filtering Apply

An observation can be created while the trace is not sampled. Collectors or backends may drop attributes, truncate values, or enforce attribute count limits. When a key is missing, check the entire export pipeline.

### 11.4. The Call Must Be Instrumented

Not every Java method gets a module entry observation. Internal calls `this.method()`, objects created with `new`, private methods, or calls bypassing Spring beans/proxies may not emit a span. Custom conventions act only on **observations already created by Modulith**.

### 11.5. API Version Notes

Packages and API signatures in this lesson are based on `ModulithObservationConvention`/`ModulithContext` available since Spring Modulith 1.4 and in the 2.x branch. Always verify dependency management and Javadoc matching the library in your app. Do not mix a Spring Boot 3.x tracing snippet with Boot 4.x properties.

## 12. Troubleshooting Table

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| No module entry span visible | Call did not go through an instrumented entry point or missing tracing bridge/exporter | Check module boundaries, Spring beans, starter, and backend |
| Span exists without `module.java.signature` | Custom convention bean not active, wrong method overridden, or exporter strips attributes | Check bean, API signature, and trace attributes |
| `module.method` lost after customization | Returned `KeyValues.of(...)` and bypassed defaults | Call `ModulithObservationConvention.super.getHighCardinalityKeyValues(context)` before `.and(...)` |
| `module.java.signature` missing in `/actuator/metrics` | It is a **high** key meant for traces | Check the tracing backend; this behavior is expected |
| Metric series count grows too quickly | A request ID/argument was placed into a **low** key | Audit `getLowCardinalityKeyValues`, meter customizers, and custom tags |
| Signature shows interface method | AOP proxy exposes intercepted method | Inspect `context.getInvocation().getMethod()` and proxy design |
| Signature is too long or hard to read | Using `toGenericString()` with complex generics | Consider storing a controlled minimal signature instead |
| Key visible locally, missing in production | Sampling, exporter, collector attribute filtering, or different build | Compare config/versions and trace pipeline |
| Listener has a span in a different trace than request | Trace context lost across async executor | Check task decorator, propagation, and listener lifecycle |
| Trace contains sensitive data | Capturing all method arguments or uncontrolled baggage | Remove fields and update logging/export policies |
| App fails to compile custom convention | Missing `spring-modulith-observability-api` in compile scope or version mismatch | Check BOM and dependency scopes |

## 13. Self-Check Exercises

**Scenario A.** You observe `module.identifier=pricing`, `module.name=Pricing`, `module.invocation-type=bean`, `module.method=PriceCalculator.calculate(..)`. Which field is high cardinality by default in Modulith?

**Scenario B.** A custom convention returns only `KeyValues.of("module.java.signature", signature)`. Why must this be fixed, and how?

**Scenario C.** The operations team wants to see `orderId` in traces without increasing Prometheus series counts. Is using a high-cardinality attribute sufficient? Name at least two additional conditions.

**Scenario D.** The business team wants to add `sales-channel=web/mobile` (two bounded values) to the `module.events.published.orders.OrderPlaced` counter. Which SPI should be used?

**Scenario E.** The span of `inventory.OnOrderPlaced` has `module.java.signature`, but its `traceId` differs from the HTTP request that published the event. Can this be fixed by changing high keys?

**Scenario F.** A high key does not appear in `/actuator/metrics`, yet appears on the span in Tempo. Is this a bug or intended design?

### Answer Hints

1. **`module.method`** is high; the other three keys are low.
2. Because it drops default high keys; retrieve defaults via `ModulithObservationConvention.super.getHighCardinalityKeyValues(context)` and then call `.and("module.java.signature", signature)`.
3. Not sufficient. You need a validated system ID, no PII, bounded length, retention/access controls, and attachment to the right span. Never put IDs into low tags.
4. Use **`ModulithEventMetricsCustomizer`**, not the module entry convention.
5. **No.** Inspect the async executor and context propagation; high-key metadata does not govern trace parent–child linkage.
6. **Intended design.** High values are meant for tracing, not default metric tags.

## 14. Practice Checklist

- [ ] Confirmed the observation type being customized is **module entry observation**.
- [ ] API artifact is on the compile classpath and Insight/instrumentation is present at runtime.
- [ ] Preserved defaults from `ModulithObservationConvention.super`.
- [ ] New key does not collide with default keys or cause semantic confusion.
- [ ] Does not capture full method arguments, secrets, or PII.
- [ ] Does not attach high-variance values to low-cardinality metric tags.
- [ ] Verified both the new key and `module.method` appear together on module spans.
- [ ] Checked sampling, exporter, and attribute limits if keys are missing.
- [ ] Verified async listeners with context propagation if applicable.
- [ ] Documented key conventions, names, and trace access permissions in operational docs.

## 15. Key Takeaways

`ModulithObservationConvention` is the extension point for metadata on **module entry observations** in Spring Modulith. When overriding `getHighCardinalityKeyValues(ModulithContext)`, start from the **default high keys** and append purposeful details. `module.method` is high cardinality by design; `module.identifier`, `module.name`, and `module.invocation-type` are low cardinality.

High-cardinality key values serve detailed trace diagnostics; they do not replace metric labels, do not automatically extract business values from method arguments, and do not guarantee propagation across async boundaries. Combine the module graph, traces, event metrics, and business data to verify module boundaries while a Spring Boot application is running.

### References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module entry spans, conventions, and event metrics.
- [Spring Modulith — ModulithObservationConvention API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservationConvention.html): custom convention methods.
- [Spring Modulith — ModulithContext API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithContext.html): context data and high/low default values.
- [Spring Modulith — ModulithObservations.HighKeys](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservations.HighKeys.html): `MODULE_METHOD`.
- [Spring Modulith — ModulithObservations.LowKeys](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservations.LowKeys.html): `MODULE_IDENTIFIER`, `MODULE_NAME`, `INVOCATION_TYPE`.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html): Observation API, conventions, and handlers.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Observation configuration, metrics, and tracing.
