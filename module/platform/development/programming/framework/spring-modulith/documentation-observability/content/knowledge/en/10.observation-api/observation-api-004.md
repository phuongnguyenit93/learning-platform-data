# ObservationConvention and Naming Conventions

## 1. Why Do Observation Names Need a Convention?

In a Spring Boot application organized with **Spring Modulith**, an order placement request may pass through the `order`, `payment`, and `inventory` application modules. We want to track module API call durations, published event counts, and internal business steps such as inventory checks. If every developer picks a different naming style — `reserveOrder`, `inventory-reserve`, `stock.check.12345` — telemetry becomes hard to filter, hard to compare across deployments, and can generate excessive time series.

The **Micrometer Observation API** provides a way to define observable operations (*observations*) without coupling business logic to Prometheus or a specific tracing backend. **`ObservationConvention`** centralizes the **naming** and **tags** of such operations. Spring Modulith provides **`ModulithObservationConvention`** to customize conventions specifically for observing calls entering application modules.

This lesson belongs to the **Observation API** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**, part of the track on using Spring Modulith to document application module boundaries, inspect the module graph/Actuator, and verify interactions via event metrics, tracing, and context propagation at runtime.

After this lesson, you will be able to:

1. Distinguish between the technical `name` and the `contextualName` of an observation.
2. Choose **low-cardinality** and **high-cardinality** key/values for the right purposes.
3. Write an `ObservationConvention<T>` and `Observation.Context` for an observed business operation.
4. Understand the precedence order among custom conventions, global conventions, and default conventions.
5. Register a `ModulithObservationConvention` as a Spring bean to adjust module observation names/tags.
6. Verify names and tags in Actuator, Prometheus, or traces without confusing them with the static dependency graph.

## 2. Observation, Context, Registry, and Convention

An observation goes through the cycle create → start → open scope (if needed) → execute work → stop. Key responsibilities:

| Component | Responsibility |
| --- | --- |
| `Observation` | Represents a single measurement; has a `start/stop` lifecycle and can record errors and events |
| `Observation.Context` | Holds data for the current execution for conventions/handlers to consume |
| `ObservationRegistry` | Manages observation configuration, handlers, filters, and conventions |
| `ObservationConvention<T>` | Defines the technical name, contextual name, and key-value sets from a context |
| `ObservationHandler` | Reacts to the observation lifecycle, e.g., recording a Micrometer timer or creating a tracing span |
| `ObservationFilter` | Enriches/modifies context by global policy; typically applied before the stop phase |
| `ObservationPredicate` | Allows or denies creation of matching observations |

```mermaid
flowchart LR
    A["Business code invokes Observation"] --> B["Observation.Context"]
    C["ObservationConvention"] --> D["Name + key-values"]
    B --> C
    B --> E["ObservationRegistry"]
    D --> E
    E --> F["Meter ObservationHandler"]
    E --> G["Tracing ObservationHandler"]
    F --> H["Timer / Metrics"]
    G --> I["Span / Traces"]
```

**A single instrumentation point can serve multiple signal types** if the registry has the corresponding handlers. Having code that creates an `Observation` does not automatically mean traces are exported to Zipkin, Tempo, or OTLP; exporters and backends are configured separately. Likewise, an observation without a meter handler will not appear in `/actuator/metrics`.

Example creating an observation directly without a dedicated convention:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public void reserve(ObservationRegistry registry) {
    Observation.createNotStarted("shop.inventory.reserve", registry)
        .contextualName("inventory reserve")
        .lowCardinalityKeyValue("sales.channel", "web")
        .observe(() -> {
            // Stock reservation operation.
        });
}
```

`observe(...)` opens/starts the observation, puts it in scope, runs the lambda, records any runtime error thrown, and closes/stops the observation. In larger systems, placing names/tags inside a convention ensures observations of the same kind always follow **one consistent contract**, instead of repeating hard-coded strings across services.

## 3. Four Parts to Name Correctly

| Element | Good Example | Purpose and Rules |
| --- | --- | --- |
| **`getName()`** | `shop.inventory.reserve` | Stable technical name for the **operation type**; used as the meter/timer name when a meter handler is present |
| **`getContextualName(context)`** | `inventory reserve` | Readable label for spans/traces; should have a small number of variants |
| **Low-cardinality keys** | `sales.channel=web`, `outcome=success` | Used to group and filter metrics; value set must be finite |
| **High-cardinality keys** | `correlation.id=...` | Helps diagnose a single execution in traces; not emitted as default metric tags |

### 3.1. `name` Is the Operation Type Name, Not a Single Run's ID

Choose technical names so **every reservation uses the same name**:

```text
DO:     shop.inventory.reserve
DO:     shop.payment.authorize
DO:     shop.order.validate

AVOID:  shop.inventory.reserve.437a1c9e
AVOID:  /orders/2d7e.../reserve
AVOID:  reserve.for.user@example.com
```

Names containing IDs or user addresses create unbounded distinct meters; this is even worse than high-cardinality **tags** because even with empty tags, every new name creates a new time series. Use lowercase, dot-separated hierarchical names describing a **meaningful action**; never embed dynamic module instances, timestamps, or request IDs into the technical name.

Note: `shop.*` names are **conventions of the example application**, not default meter names automatically generated by Spring Modulith.

### 3.2. `contextualName` Aids Span Readability

The contextual name can be more human-readable than the technical name, such as `inventory reserve` or `payment authorize`. Tracing handlers typically use this as the **span name**, whereas metrics handlers typically take `getName()`. Which field each backend displays depends on the instrumentation and exporter.

Do not set the contextual name to an `orderId` or `email`. If you need to locate a specific transaction, place the ID in controlled trace/log attributes, accounting for data protection, retention, and sampling.

### 3.3. Cardinality Is a Property of **Values**

`sales.channel` with values `web`, `partner`, `other` is low cardinality. `order.id` can have millions of UUIDs and is therefore high cardinality. Any key can become risky if developers accidentally pass unbounded values.

| Data | Appropriate Classification | Explanation |
| --- | --- | --- |
| `module.identifier=inventory` | Low | Finite number of modules |
| `sales.channel=web/partner/other` | Low | Defined set of values |
| `result=success/failure` | Low | Small number of values |
| `retry.kind=none/manual/automatic` | Low | Small value set |
| `order.id=<UUID>` | High | Each order typically has a different ID |
| `request.id=<UUID>` | High | Each request may differ |
| `user.email` | Avoid collecting unless necessary | Personal data risk, very high cardinality |

**Micrometer metrics handlers use low-cardinality key-values as tags; high-cardinality key-values are not added to default meters.** In tracing, high-cardinality attributes may appear if supported and configured by the tracing handler/exporter. Sensitive-data rules still apply to both.

## 4. Practical Example: Creating an ObservationConvention for Inventory

Assume the `inventory` application module has a stock reservation service. We want to observe a specific **reservation step** inside the business logic with a stable metric name, a readable contextual span name, and a tag distinguishing the sales channel.

Illustrative file layout:

```text
com.example.shop
└── inventory
    ├── InventoryReservationService.java
    └── observability
        ├── ReservationContext.java
        └── ReserveObservationConvention.java
```

### 4.1. Context Holding Data for a Single Execution

```java
// ReservationContext.java
package com.example.shop.inventory.observability;

import io.micrometer.observation.Observation;

public class ReservationContext extends Observation.Context {

    private final String channel;
    private final String correlationId;

    public ReservationContext(String channel, String correlationId) {
        this.channel = channel;
        this.correlationId = correlationId;
    }

    public String channel() {
        return channel;
    }

    public String correlationId() {
        return correlationId;
    }
}
```

The context does not decide how each field turns into a metric tag or span attribute; that is the convention's job. Separating these two classes lets you adjust naming and tag classification without modifying reservation logic.

### 4.2. Convention Providing Name and Key-Values

```java
// ReserveObservationConvention.java
package com.example.shop.inventory.observability;

import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationConvention;
import org.springframework.stereotype.Component;

@Component
public class ReserveObservationConvention
        implements ObservationConvention<ReservationContext> {

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof ReservationContext;
    }

    @Override
    public String getName() {
        return "shop.inventory.reserve";
    }

    @Override
    public String getContextualName(ReservationContext context) {
        return "inventory reserve";
    }

    @Override
    public KeyValues getLowCardinalityKeyValues(ReservationContext context) {
        return KeyValues.of(
            KeyValue.of("sales.channel", context.channel())
        );
    }

    @Override
    public KeyValues getHighCardinalityKeyValues(ReservationContext context) {
        return KeyValues.of(
            KeyValue.of("correlation.id", context.correlationId())
        );
    }
}
```

Meaning of each method:

- `supportsContext(...)` identifies the context type supported by the convention.
- `getName()` returns a **stable** name, independent of individual order data.
- `getContextualName(context)` describes the operation for quick reading in traces, also kept stable.
- `getLowCardinalityKeyValues(context)` puts the sales channel into a metric tag when a meter handler is present.
- `getHighCardinalityKeyValues(context)` puts the correlation ID in the category eligible for spans, **not Prometheus labels**.

In real applications, `correlationId` should only be recorded when there is a clear diagnostic purpose, must not contain secrets or sensitive identifiers, and must follow retention policies. Never pass event payloads or payment details arbitrarily into contexts/traces.

### 4.3. Using the Convention in a Spring Service

```java
// InventoryReservationService.java
package com.example.shop.inventory;

import com.example.shop.inventory.observability.ReservationContext;
import com.example.shop.inventory.observability.ReserveObservationConvention;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.util.Locale;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class InventoryReservationService {

    private final ObservationRegistry registry;
    private final ReserveObservationConvention convention;

    public InventoryReservationService(
            ObservationRegistry registry,
            ReserveObservationConvention convention) {
        this.registry = registry;
        this.convention = convention;
    }

    public void reserve(UUID orderId, String channel, String correlationId) {
        String normalized = switch (channel.toLowerCase(Locale.ROOT)) {
            case "web", "partner" -> channel.toLowerCase(Locale.ROOT);
            default -> "other";
        };

        Observation.createNotStarted(
                convention,
                () -> new ReservationContext(normalized, correlationId),
                registry
            )
            .observe(() -> performReservation(orderId));
    }

    private void performReservation(UUID orderId) {
        // Example: validate and persist reservation state within a transaction.
        // Actual business logic omitted.
    }
}
```

Explanation:

1. Spring Boot provides `ObservationRegistry` when observation components are properly configured; we inject it instead of creating a separate registry in each service.
2. The convention is a Spring bean, so it can be replaced or tested independently.
3. The supplier creates a `ReservationContext` for the current execution.
4. `observe(...)` manages lifecycle, scope, and error reporting; `performReservation(...)` does not need to know about metric/trace backends.
5. The `channel` value is **normalized** to `web/partner/other` before becoming a low-cardinality tag.

In this example, the high-cardinality ID is solely for diagnostics; use the same correlation ID across spans that need linking if data policy permits. Avoid putting IDs into observation names or `sales.channel`.

**Do not duplicate instrumentation:** if `InventoryReservationService.reserve()` is already a module entry point instrumented by Spring Modulith, the program may emit both a **module span** and a child **custom observation span** for the same method. Keep the extra observation only if it measures a distinct sub-step worth analyzing; if both spans cover the exact same scope, choose one clear boundary or wrap a narrower block with the custom observation.

## 5. Convention, Filter, or Handler: Which One to Use?

| Need | Appropriate Mechanism | Notes |
| --- | --- | --- |
| Set technical name and default tags for an **observation type** | `ObservationConvention<T>` | Should target a specific context type |
| Override default conventions broadly for matching contexts | `GlobalObservationConvention<T>` | Registered in the registry; `supportsContext` must be exact |
| Add a common label across all observations regardless of convention | `ObservationFilter` | Use for cross-cutting policy; avoid overwriting important tags |
| Suppress unwanted observations from collection | `ObservationPredicate` | Can turn observations into no-ops |
| Record timers, spans, or other signals | `ObservationHandler` | Handler must be registered on the registry |
| Customize naming/tags of **Spring Modulith module observations** | `ModulithObservationConvention` | Modulith-specific SPI, configured as a Spring bean |

### 5.1. Precedence Order When Selecting a Convention

When instrumentation uses `Observation.createNotStarted(customConvention, defaultConvention, contextSupplier, registry)`, Micrometer selects:

1. **Custom convention** passed directly, if non-`null`.
2. **Global convention** in `ObservationRegistry` whose `supportsContext(...)` matches.
3. **Default convention** supplied by the instrumentation.

Common pitfall: simply implementing `ObservationConvention<T>` and annotating it with `@Component` **does not mean every observation in the application automatically uses it**. In the inventory example above, the service **passes the convention instance directly** to Micrometer so it gets applied. If you want global registration, use `GlobalObservationConvention<T>` and register it with the registry in the way Spring Boot/Micrometer supports.

Minimal pure-code example registering a global convention (illustrative; avoid duplicating registries in Spring Boot):

```java
ObservationRegistry registry = ObservationRegistry.create();
registry.observationConfig()
    .observationConvention(new MyGlobalReservationConvention());
```

`MyGlobalReservationConvention` in the snippet above must implement `GlobalObservationConvention<ReservationContext>` and filter the right context. In Spring Boot applications, prefer configuring conventions/handlers on the **Boot-managed registry**; do not create a separate registry and expect default instrumentation to share it.

### 5.2. Creating an Observation Without a Custom Convention

For a short one-off block, the direct API still works well:

```java
Observation.createNotStarted("shop.payment.gateway.call", registry)
    .contextualName("payment gateway call")
    .lowCardinalityKeyValue("provider", "primary")
    .observe(() -> gateway.call());
```

As the number of measurement points grows or when operations teams want to change naming/tag rules, moving these values into an `ObservationConvention` improves maintainability.

## 6. Spring Modulith: ModulithObservationConvention

Spring Modulith includes built-in instrumentation for **Spring components belonging to an application module API**. Calls crossing module boundaries are observed with a `ModulithContext` carrying module and invocation metadata. Instead of manually writing observations for every module entry, you can provide a `ModulithObservationConvention` bean to customize the convention Spring Modulith uses.

Related types in Spring Modulith 2.2:

| Type | Role |
| --- | --- |
| `org.springframework.modulith.observability.ModulithContext` | Specialized `Observation.Context` for module invocations |
| `org.springframework.modulith.observability.ModulithObservationConvention` | `ObservationConvention<ModulithContext>`; naming and tagging API |
| `org.springframework.modulith.observability.support.DefaultModulithObservationConvention` | Default convention of Spring Modulith |
| `ModulithContext.DEFAULT_CONVENTION_NAME` | Default technical name, `module.invocations` in the 2.2 line |

According to Spring Modulith documentation, the default convention **delegates values to `ModulithContext`**, including contextual name and key-values. The easiest way to preserve built-in tags is to continue building on the data `ModulithContext` provides.

### 6.1. Adding a Low-Cardinality Tag to Every Module Invocation

Illustrative example adding a fixed, finite-set value across the whole application:

```java
// ShopModulithObservationConvention.java
package com.example.shop.config;

import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;
import org.springframework.modulith.observability.ModulithContext;
import org.springframework.modulith.observability.ModulithObservationConvention;

public class ShopModulithObservationConvention
        implements ModulithObservationConvention {

    @Override
    public KeyValues getLowCardinalityKeyValues(ModulithContext context) {
        return context.getLowCardinalityValues()
            .and(KeyValue.of("application.family", "shop"));
    }
}
```

Register it so auto-configuration picks it up:

```java
// ObservabilityConfiguration.java
package com.example.shop.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithObservationConvention;

@Configuration
class ObservabilityConfiguration {

    @Bean
    ModulithObservationConvention modulithObservationConvention() {
        return new ShopModulithObservationConvention();
    }
}
```

In this example, we **only append** `application.family=shop` to low-cardinality values, while `getName()`, `getContextualName(...)`, and `getHighCardinalityKeyValues(...)` retain the interface's default implementations. That preserves the module names/tags computed by Spring Modulith from `ModulithContext`. This is safer than rewriting all low-cardinality keys and accidentally dropping `module.identifier`, `module.name`, or other key tags.

If you intentionally want to rename **all module invocations**:

```java
@Override
public String getName() {
    return "shop.module.invocations";
}
```

This method is strictly an **intentional migration option**; do not add it casually if you want to keep existing dashboards intact. Changing `getName()` can create a new metric series (when a meter handler is active), breaking continuity or matching on Prometheus queries, dashboards, and alerts relying on `module.invocations`. Prepare dashboard migrations and test the trace backend before rolling out.

### 6.2. Built-In Module Tags Available

Spring Modulith describes these tags on a **module entry span**:

| Tag | Meaning Example |
| --- | --- |
| `module.identifier` | Module identifier, e.g., `payment` |
| `module.name` | Module name |
| `module.invocation-type` | Invocation type: `bean` or `event listener` |
| `module.method` | Instrumented method |

They help locate a call from `order` to `payment` or a listener receiving `OrderPlaced` in a trace. A tag appearing on a span **does not guarantee** it automatically appears in the exact same form on every metric series; low/high classification and specific handlers govern the output. Never put `orderId` into a module observation's low-cardinality tags just to "filter a single order."

### 6.3. Distinguishing from ModulithEventMetricsCustomizer

Spring Modulith also offers `ModulithEventMetricsCustomizer` to customize **domain event publication counters**. This addresses a different need from changing module invocation conventions:

| Goal | Tool |
| --- | --- |
| Customize observation name/tags for module API calls | `ModulithObservationConvention` |
| Add custom tags to individual event counters | `ModulithEventMetricsCustomizer` |
| Add a timer/span for the reservation business step | `ObservationConvention<ReservationContext>` and `Observation` at the business step |

The `module.events.published` counter records **event publication occurrences**, not how many listeners succeeded. Customizing the module observation convention does not change this counter's business semantics.

## 7. Dependencies and Basic Configuration

Gradle Groovy DSL example for a **Spring Boot 4.x and Spring Modulith 2.2.x** project with a compatibly managed BOM:

```groovy
dependencies {
    // Spring Modulith (version managed by the project's BOM).
    implementation "org.springframework.modulith:spring-modulith-starter-core"
    runtimeOnly "org.springframework.modulith:spring-modulith-starter-insight"

    // API used when implementing ModulithObservationConvention in source code.
    implementation "org.springframework.modulith:spring-modulith-observability-api"

    // Using the Observation API in source code.
    implementation "io.micrometer:micrometer-observation"

    // Optional when Prometheus scraping is needed.
    runtimeOnly "io.micrometer:micrometer-registry-prometheus"
}
```

Note: choose a Spring Modulith version compatible with your Spring Boot version and declare the BOM or dependency management according to your project's setup. `spring-modulith-starter-insight` at runtime activates Modulith Actuator/observability support; whether full metric/tracing backends work still depends on additional dependencies and configuration. When using Boot 3.x, check artifact/tracer setup against the corresponding version's documentation.

Sample Actuator configuration for a dev environment:

```yaml
spring:
  application:
    name: shop-modulith

management:
  endpoints:
    web:
      exposure:
        include: "health,info,modulith,metrics,prometheus"
```

If a Prometheus registry has not been added, `/actuator/prometheus` will not appear merely by listing it in exposure. If a tracer/bridge, exporter, and backend are not configured, observations may still produce metrics without generating traces in Zipkin/Grafana. Endpoints such as `metrics`, `modulith`, and `prometheus` must be secured in non-public environments.

## 8. Verifying Names and Tags in Practice

### 8.1. Reading Actuator Metrics After Running Business Logic

After running reservation code with `channel=web`:

```powershell
curl.exe http://localhost:8080/actuator/metrics
curl.exe http://localhost:8080/actuator/metrics/shop.inventory.reserve
curl.exe http://localhost:8080/actuator/prometheus
```

If the registry has a meter handler, you can find a timer named `shop.inventory.reserve`, tag `sales.channel=web`, and the call count/total duration of reservations. Prometheus series names are typically converted to snake case with units, for example:

```promql
sum by (sales_channel) (
  rate(shop_inventory_reserve_seconds_count[5m])
)
```

This is **illustrative PromQL**. Verify the exact timer name, `_seconds_count` suffix, and label keys in `/actuator/prometheus`, because exported naming depends on the registry and Micrometer version. If no meter appears, first verify that the observation actually ran and a meter handler is configured before suspecting a convention issue.

### 8.2. Reading Traces/Spans

With tracing/exporter/backend configured and the request kept by sampling, you may observe a flow like:

```text
HTTP POST /orders
└── module: order.place(...)
    └── module: inventory.reserve(...)
        └── inventory reserve                [custom observation]
```

On the custom span, look for `sales.channel=web`; `correlation.id` should appear only if the tracer/exporter actually records high-cardinality attributes and data policy permits it. `inventory reserve` is the contextual name, which can be easier to read than `shop.inventory.reserve`. On built-in module spans, look for `module.identifier`, `module.name`, and the span name produced by `ModulithObservationConvention`.

Do not treat a missing trace as proof that `ObservationConvention` did not run: trace sampling, context propagation, or the exporter can prevent an observation from appearing in the UI while meters are still recorded.

### 8.3. A Small Unit Test for Name and Low-Cardinality Tag

To verify a convention without needing a tracing backend, you can create an `ObservationRegistry` and meter handler in a test:

```java
import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.inventory.observability.ReservationContext;
import com.example.shop.inventory.observability.ReserveObservationConvention;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import org.junit.jupiter.api.Test;

class ReservationObservationTests {

    @Test
    void recordsStableNameAndBoundedTag() {
        try (var meters = new SimpleMeterRegistry()) {
            var observations = ObservationRegistry.create();
            observations.observationConfig().observationHandler(
                DefaultMeterObservationHandler.builder(meters).build()
            );

            var convention = new ReserveObservationConvention();

            Observation.createNotStarted(
                    convention,
                    () -> new ReservationContext("web", "test-correlation"),
                    observations
                )
                .observe(() -> { /* simulate successful stock reservation */ });

            var timer = meters.get("shop.inventory.reserve")
                .tag("sales.channel", "web")
                .timer();

            assertThat(timer.count()).isEqualTo(1);
            assertThat(timer.getId().getTag("correlation.id")).isNull();
        }
    }
}
```

The test only proves that the **metric name and low-cardinality label** are created according to the convention when a meter handler is attached. It does not verify that spans are exported or that parent/child context propagates across `@Async`; those must be verified with tracing configuration.

## 9. Naming Rules for Long-Term Operations

Names and tags are a **data contract** between code and dashboards. A team can standardize on:

| Item | Recommended Rule | Example |
| --- | --- | --- |
| Business observation name | `<system>.<module>.<operation>` | `shop.payment.authorize` |
| Built-in Modulith name | Keep default unless migration is required | `module.invocations` |
| Contextual span name | Readable, action-stable | `payment authorize` |
| Module identifier tag | Use framework-provided key | `module.identifier=payment` |
| Outcome tag | Finite result set | `result=success/failure` |
| Channel tag | Enum/normalized set | `sales.channel=web` |
| Request/order ID | Controlled high-cardinality trace/log | `correlation.id=...` |

When renaming is unavoidable:

1. Document the old name, new name, and dashboard/alert owners.
2. Audit active time series and query rules.
3. Migrate dashboards/alerts according to plan, optionally supporting both old and new names during a transition period if the system allows.
4. Monitor series count, tag value counts, and cost after the change.
5. Never embed dynamic versions or instance IDs into observation names.

For any new tag, estimate the **number of combinations** before rollout. With 20 modules, 10 operations, 3 channels, and 4 outcomes, those dimensions alone can produce up to roughly **2,400** meter series combinations before counting other dimensions. Adding an `orderId` with millions of values causes massive cardinality growth unsuitable for Prometheus.

## 10. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "`getName()` should include an ID to easily find requests." | `getName()` is the **operation type** name; IDs belong in high-cardinality trace/log data if needed. |
| "`getContextualName()` and `getName()` are always used identically." | The technical name usually becomes the meter name; the contextual name usually serves as a readable span name. |
| "High-cardinality key-values always appear in Prometheus." | Default meter handlers only turn low-cardinality key-values into tags. |
| "Annotating any `ObservationConvention` with `@Component` makes Boot pick it up for all operations." | It must be passed/registered properly by instrumentation; global conventions follow a separate mechanism. |
| "Using `ObservationFilter` to rename all metrics is good practice." | Filters are suited for cross-cutting context enrichment; conventions design names/tags per observation type. |
| "Adding `ModulithObservationConvention` changes the module graph." | Conventions only affect telemetry; boundaries and static dependencies are analyzed by Spring Modulith from code. |
| "Having a module span means every method in the module gets a span." | Modulith instrumentation mainly targets entry points on Spring components in the module API. |
| "Creating an Observation guarantees a trace." | You also need a tracer, handler, exporter, backend, sampling, and context propagation. |
| "Renaming a convention does not affect dashboards." | Changing meter or span names can break queries and charts relying on the old names. |
| "Putting `orderId` in a low-cardinality tag is safe because it makes debugging easy." | That is a very high-cardinality dimension; use controlled traces/logs instead. |

## 11. Practice Checklist

- [ ] Can explain `ObservationRegistry`, `Observation.Context`, `ObservationConvention`, and `ObservationHandler`.
- [ ] Can write an `ObservationConvention<ReservationContext>` with a stable `getName()`.
- [ ] Can distinguish `getName()` from `getContextualName(context)`.
- [ ] Normalized `sales.channel` into a finite low-cardinality set.
- [ ] Kept UUIDs/emails/order IDs out of metric names and low-cardinality tags.
- [ ] Used `Observation.createNotStarted(convention, contextSupplier, registry).observe(...)` to instrument a block of work.
- [ ] Understood the custom → global → default convention precedence order.
- [ ] Know how to register `ModulithObservationConvention` in the Spring context and inherit default tags from `ModulithContext`.
- [ ] Verified metrics on Actuator/Prometheus and spans in a tracing backend when fully configured.
- [ ] Reconciled module spans with the module graph without using traces to validate static architecture.
- [ ] Have a change-management process for names/tags once dashboards and alerts depend on them.

## 12. References

- [Micrometer — Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): `ObservationConvention`, `ObservationFilter`, handlers, and convention precedence.
- [Micrometer — Observation Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): observation name, contextual name, and low/high cardinality.
- [Micrometer — Observation API (Javadoc)](https://javadoc.io/doc/io/micrometer/micrometer-observation/latest/io/micrometer/observation/Observation.html): `createNotStarted(...)` overloads and observation lifecycle.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): `spring-modulith-starter-insight`, span tags, and `ModulithObservationConvention`.
- [Spring Modulith — ModulithObservationConvention API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservationConvention.html): module observation naming/context/key-value sets.
- [Spring Modulith — ModulithContext API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithContext.html): module/MethodInvocation data and default convention values.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Actuator, Micrometer, Prometheus, and metric distribution.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): tracing backends, sampling, spans, and context propagation.
