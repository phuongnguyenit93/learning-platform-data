# Auto-configuring ObservationRegistry and Adding Custom Components

Spring Boot integrates Micrometer Observation so a piece of code only needs to create one `Observation`, while registered components decide how to handle its lifecycle. Depending on application configuration, the same observation can produce timers and counters, create spans for distributed tracing, or trigger custom processing.

When Actuator auto-configuration is active and Micrometer Observation is on the classpath, Spring Boot automatically creates an `ObservationRegistry` bean if the application does not provide its own registry. Spring Boot also automatically registers `ObservationHandler`, `ObservationPredicate`, `GlobalObservationConvention`, and `ObservationFilter` beans into the registry. If direct configuration is needed, you can declare one or more `ObservationRegistryCustomizer` beans.

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, `ObservationRegistry` bridges instrumentation with metrics and tracing. It differs from `MeterRegistry`: the former coordinates observations and handlers; the latter manages meters and exports measurements to backends. This lesson explains how Spring Boot assembles those two layers and how to extend them without rebuilding the entire observability infrastructure.

## 1. Where Does ObservationRegistry Fit in the Architecture?

`ObservationRegistry` is the registration and coordination point for observations. Each observation has an `Observation.Context` holding data throughout its lifecycle. Handlers listen to events such as start, stop, error, or event to produce corresponding effects.

```mermaid
flowchart TD
    A[Business code] --> B[Observation API]
    B --> C[ObservationRegistry]
    C --> D[ObservationPredicate]
    D -->|Allowed| E[Observation.Context]
    E --> F[ObservationHandler]
    E --> G[ObservationFilter on stop]
    F --> H[Metrics handler]
    F --> I[Tracing handler]
    F --> J[Custom handler]
    H --> K[MeterRegistry]
    K --> L[Prometheus / Datadog / Influx]
    I --> M[Trace exporter]
```

Components have distinct responsibilities:

| Component | Responsibility |
| --- | --- |
| `ObservationRegistry` | Holds configuration and provides the entry point to create observations |
| `Observation.Context` | Carries data between instrumentation code and handlers |
| `ObservationPredicate` | Decides whether to create an observation or use a no-op observation |
| `ObservationConvention` | Defines default names and key-values for an observation |
| `ObservationFilter` | Adds to or transforms context before the observation stops |
| `ObservationHandler` | Reacts to the observation lifecycle to produce metrics, spans, logs, or other effects |
| `ObservationRegistryCustomizer` | Directly configures the registry in Spring Boot |

`ObservationRegistry` does not send metrics to a backend by itself. Only when `MeterRegistry` and an appropriate metrics handler are present is an observation converted into meters; registry adapters such as Prometheus, Datadog, or Influx handle the export step.

## 2. What Does Spring Boot Auto-configure?

Starting with Spring Boot 3.x, the Micrometer Observation API is integrated into Actuator. When matching dependencies are present, Spring Boot performs the following main tasks:

This auto-configuration was introduced in Spring Boot 3.0 alongside the Micrometer Observation API. Spring Boot 2.x projects do not have the same standard auto-configuration mechanism; check the Micrometer version in use and configure registries/handlers manually or upgrade the framework before applying the examples below.

1. Creates an `ObservationRegistry` bean if no matching bean exists.
2. Registers `ObservationHandler` beans to handle the lifecycle.
3. Registers `ObservationPredicate` beans to control which observations are created.
4. Registers `GlobalObservationConvention` beans to provide default conventions per context type.
5. Registers `ObservationFilter` beans to enrich or transform context.
6. Applies `ObservationRegistryCustomizer` beans to customize the registry.

When `MeterRegistry` is present, Spring Boot configures the metrics handler so observations can produce timers and counters. When Micrometer Tracing is configured with an appropriate tracer/exporter, the tracing handler can create and finish spans from the same observation. One observation can therefore serve multiple goals without business code having to call separate metrics and tracing APIs.

To use this integration, a Spring Boot application typically adds Actuator:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
}
```

Then add export registries or Micrometer Tracing depending on target systems. Let the Spring Boot BOM manage compatible Micrometer versions; avoid independently upgrading `micrometer-observation` or registry adapters beyond the version set supported by the framework.

### Injecting the Registry into Components

Applications do not need to manually instantiate a registry in every service. Inject the Spring-managed bean:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private final ObservationRegistry observationRegistry;

    public OrderService(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    public void processOrder(String channel, String orderId) {
        Observation.createNotStarted("orders.process", observationRegistry)
                .lowCardinalityKeyValue("channel", channel)
                .highCardinalityKeyValue("order.id", orderId)
                .observe(() -> {
                    // Execute order processing.
                });
    }
}
```

`observe(...)` manages start, scope, error, and stop for the passed-in unit of work. If manual lifecycle control is needed, call `start()`, open `Observation.Scope`, report errors with `error(exception)`, and finish with `stop()` inside `finally`.

Low-cardinality key-values are included in metrics and traces; high-cardinality key-values are included only in traces. Therefore, `order.id` fits traces better, while `channel` must come from a small, stable set of values if used as a metric tag.

## 3. Distinguishing ObservationRegistry from MeterRegistry

Both registries frequently appear together in a Micrometer application, yet they do not replace each other:

| Registry | Manages | API example |
| --- | --- | --- |
| `ObservationRegistry` | Observation lifecycle, context, handlers, predicates, filters, and conventions | `Observation.createNotStarted(..., observationRegistry)` |
| `MeterRegistry` | Counters, gauges, timers, summaries, and meter exporting | `Counter.builder(...).register(meterRegistry)` |

`DefaultMeterObservationHandler` bridges Observation to metrics. When an observation stops, the handler can create a timer carrying the observation name and low-cardinality key-values. When an observation emits an event, the handler can increment a corresponding counter. High-cardinality key-values do not become meter tags, preventing time-series explosion.

For example, an observation named `orders.process` with tag `channel=web` completing once can produce an `orders.process` timer with tag `channel=web` plus an error tag managed by the handler. When code emits a `created` event, the metrics handler can create an `orders.process.created` counter.

If only `ObservationRegistry` is present without a metrics handler or `MeterRegistry`, do not expect timers in the metrics backend. Likewise, adding the Prometheus registry only provides an export path for meters; code still needs to create meters directly or create observations handled by the metrics handler.

## 4. Adding Configuration with ObservationRegistryCustomizer

`ObservationRegistryCustomizer<T>` is a Spring Boot callback used to customize the auto-configured registry. This is the right place when you need to register a component directly on `observationConfig()` or apply registry-specific configuration.

The example below adds a filter to attach the `component=checkout` dimension to every observation:

```java
import io.micrometer.common.KeyValue;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.boot.actuate.autoconfigure.observation.ObservationRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ObservationConfiguration {
    @Bean
    ObservationRegistryCustomizer<ObservationRegistry> checkoutObservationCustomizer() {
        return registry -> registry.observationConfig()
                .observationFilter(context -> context.addLowCardinalityKeyValue(
                        KeyValue.of("component", "checkout")));
    }
}
```

The filter runs before the observation stops and before handlers receive `onStop`. In this example, every observation passing through the registry receives the low-cardinality key `component=checkout`. Use this approach only when every observation in the application genuinely belongs to the same component. If the application spans multiple business domains, use filters or conventions conditioned on context.

Multiple `ObservationRegistryCustomizer` beans can be declared. Spring Boot applies them in Spring-sorted order; when ordering matters, use `@Order` or implement `Ordered` and test the final outcome.

The import example above is for Spring Boot 3.x, where the interface lives in `org.springframework.boot.actuate.autoconfigure.observation`. From Spring Boot 4.0 onward, the package moves to `org.springframework.boot.micrometer.observation.autoconfigure`; use the package matching your running framework version.

Do not register the same handler twice—for example, both declaring an `ObservationHandler` bean for Spring auto-discovery and adding that same instance inside a customizer. Duplicate registration can invoke callbacks twice and produce duplicate logs, spans, or side effects.

## 5. Adding ObservationHandler as a Bean

`ObservationHandler` receives lifecycle events. A handler must declare the contexts it supports via `supportsContext(...)`; lifecycle methods are invoked only for matching contexts.

Example logging the start/end of a payment observation for technical auditing:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

@Component
public class PaymentObservationHandler
        implements ObservationHandler<PaymentObservationContext> {

    private static final Logger log =
            LoggerFactory.getLogger(PaymentObservationHandler.class);

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof PaymentObservationContext;
    }

    @Override
    public void onStart(PaymentObservationContext context) {
        log.debug("Payment observation started: method={}", context.paymentMethod());
    }

    @Override
    public void onError(PaymentObservationContext context) {
        log.warn("Payment observation failed: method={}, errorType={}",
                context.paymentMethod(),
                context.getError() == null ? "unknown" : context.getError().getClass().getSimpleName());
    }

    @Override
    public void onStop(PaymentObservationContext context) {
        log.debug("Payment observation stopped: method={}", context.paymentMethod());
    }
}
```

A custom context can carry business data needed by the handler:

```java
import io.micrometer.observation.Observation;

public class PaymentObservationContext extends Observation.Context {
    private final String paymentMethod;

    public PaymentObservationContext(String paymentMethod) {
        this.paymentMethod = paymentMethod;
    }

    public String paymentMethod() {
        return paymentMethod;
    }
}
```

Instrumentation can create an observation with this context using a supplier:

```java
Observation.createNotStarted(
        "payment.process",
        () -> new PaymentObservationContext("card"),
        observationRegistry)
    .observe(() -> paymentGateway.charge(command));
```

Spring Boot automatically registers handler beans with `ObservationRegistry`; there is no need to call `registry.observationConfig().observationHandler(...)` again. Handlers must be lightweight, non-blocking to business flows, and must not log sensitive information such as card numbers, tokens, or personally identifiable data.

## 6. Using ObservationPredicate to Skip Observations

`ObservationPredicate` decides whether an observation should be created. If a predicate returns `false`, Micrometer creates a no-op observation; handlers will not record lifecycle events as they do for normal observations.

Example skipping observations whose names start with `internal.cache.debug`:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationPredicate;
import org.springframework.stereotype.Component;

@Component
public class InternalObservationPredicate implements ObservationPredicate {
    @Override
    public boolean test(String name, Observation.Context context) {
        return name == null || !name.startsWith("internal.cache.debug");
    }
}
```

Spring Boot automatically registers predicate beans. If multiple predicates exist, all must return `true` for the observation to be created. A single predicate returning `false` suffices to discard the observation.

For simple cases by name prefix, properties configuration can be used:

```yaml
management:
  observations:
    enable:
      internal:
        cache:
          debug: false
```

The hierarchical property name corresponds to the observation prefix to disable. When context-based conditions are needed, use `ObservationPredicate`. Do not abuse predicates to hide broken instrumentation or strip out important metrics that dashboards/alerts depend on.

## 7. Using GlobalObservationConvention to Standardize Names and Key-Values

`ObservationConvention` separates observation description from lifecycle. A convention determines the name, contextual name, and key-values. In Spring Boot, `GlobalObservationConvention` beans are registered globally and apply only to contexts accepted by `supportsContext(...)`.

Example global convention for payments:

```java
import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;
import io.micrometer.observation.GlobalObservationConvention;
import io.micrometer.observation.Observation;
import org.springframework.stereotype.Component;

@Component
public class PaymentObservationConvention
        implements GlobalObservationConvention<PaymentObservationContext> {

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof PaymentObservationContext;
    }

    @Override
    public String getName() {
        return "payment.process";
    }

    @Override
    public KeyValues getLowCardinalityKeyValues(PaymentObservationContext context) {
        return KeyValues.of(KeyValue.of("payment.method", context.paymentMethod()));
    }
}
```

Instrumentation must use the `Observation.createNotStarted(customConvention, defaultConvention, contextSupplier, registry)` overload for the registry to select the convention by context. When `customConvention` is `null`, a matching global convention is chosen before the default convention. The precedence order is: the convention passed directly to instrumentation, then a global convention matching the context, and finally the default convention.

Keep `supportsContext` narrow enough so the convention applies only to the intended observation type. If multiple global conventions support the same context, the outcome depends on registration order; avoid overlapping designs or specify explicit ordering.

Conventions determine metadata per observation type. When adding a shared key-value regardless of which convention is selected, use `ObservationFilter` instead of duplicating that logic in every convention.

## 8. Using ObservationFilter to Enrich or Normalize Context

`ObservationFilter` receives a context and returns a transformed context. Filters run when the observation stops, before handlers receive the `onStop` callback. This is useful for adding environment metadata, normalizing outcomes, or stripping disallowed key-values.

Example adding `region` from application configuration:

```java
import io.micrometer.common.KeyValue;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationFilter;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class RegionObservationFilter implements ObservationFilter {
    private final String region;

    public RegionObservationFilter(@Value("${app.region:unknown}") String region) {
        this.region = region;
    }

    @Override
    public Observation.Context map(Observation.Context context) {
        return context.addLowCardinalityKeyValue(KeyValue.of("region", region));
    }
}
```

The filter is automatically registered because it is a bean. `region` is low-cardinality if the number of regions is bounded. Do not add dynamic hostnames, request IDs, or user IDs as low-cardinality key-values. If identifying data is needed for traces, consider high-cardinality key-values and data protection policies.

## 9. Configuring Common Key-Values via Properties

When adding the same environment dimensions to all observations, Spring Boot supports `management.observations.key-values`:

```yaml
management:
  observations:
    key-values:
      application: order-service
      environment: production
      region: ap-southeast
```

These values are added as low-cardinality key-values to every observation. Use only dimensions with small, stable value sets. Do not put request, user, or order IDs into common key-values.

This is configuration for Observation. It differs from `management.metrics.tags`, which configures common tags directly on the meter registry. When an application uses both directly created meters and metrics derived from Observation, understand both configuration layers to avoid adding the same tag twice or creating inconsistent key names.

## 10. Propagating Observations Across Threads and Reactive Pipelines

An observation can open a scope so other components can read the current observation. Scopes typically rely on thread-bound context. When switching threads or reactive operators, context must be propagated properly; otherwise, traces/spans or correlation context can be lost.

For Reactor, Spring Boot provides the property:

```yaml
spring:
  reactor:
    context-propagation: auto
```

Setting `auto` enables automatic restoration of ThreadLocals from Reactor Context when executing operators. For `@Async` or `AsyncTaskExecutor`, register a `ContextPropagatingTaskDecorator` for the executor:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;

@Configuration(proxyBeanMethods = false)
public class AsyncContextConfiguration {
    @Bean
    ContextPropagatingTaskDecorator contextPropagatingTaskDecorator() {
        return new ContextPropagatingTaskDecorator();
    }
}
```

If creating executors manually, ensure the decorator is attached to the actual executor. Simply declaring the bean does not mean every application-created executor automatically uses the decorator. When managing scopes manually, always close `Observation.Scope` with try-with-resources to avoid leaking context to the next task on the same thread.

## 11. Enabling `@Observed` Annotation Support

Micrometer supports creating observations from annotations such as `@Observed`. In Spring Boot, enable this feature with:

```yaml
management:
  observations:
    annotations:
      enabled: true
```

The application needs `org.aspectj:aspectjweaver`, typically provided by `spring-boot-starter-aop`. Example:

```java
import io.micrometer.observation.annotation.Observed;
import org.springframework.stereotype.Service;

@Service
public class InventoryService {
    @Observed(name = "inventory.reserve", contextualName = "inventory reserve")
    public void reserve(String sku) {
        // Execute inventory reservation.
    }
}
```

Do not place `@Observed` on methods already automatically observed by Spring MVC, Spring Data, or other instrumentation unless intentional. Doing so can create duplicate observations, duplicate timers, or unnecessary nested spans. Disable auto-instrumentation via properties or `ObservationPredicate`, or remove the annotation from already-instrumented methods.

## 12. Testing ObservationRegistry Configuration

Verify both that the registry is created and that custom components are actually applied. In a Spring Boot test, inject the registry and meter registry to confirm an observation creates a timer:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import io.micrometer.core.instrument.MeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class ObservationRegistryIntegrationTest {
    @Autowired
    ObservationRegistry observationRegistry;

    @Autowired
    MeterRegistry meterRegistry;

    @Test
    void recordsTimerFromObservation() {
        Observation.createNotStarted("orders.process", observationRegistry)
                .lowCardinalityKeyValue("channel", "web")
                .observe(() -> { });

        assertThat(meterRegistry.get("orders.process")
                .tag("channel", "web")
                .timer()
                .count()).isEqualTo(1L);
    }
}
```

This test requires the test application to have `MeterRegistry` and a configured metrics observation handler. If the project disables metrics or lacks a registry, configure an appropriate test registry instead of assuming the timer always exists.

To test each extension point:

- **Handler:** create an observation with a context supported by the handler and verify start/stop/error callbacks are invoked properly.
- **Predicate:** create matching and non-matching observations; verify denied cases become no-ops.
- **Global convention:** use the matching context type and verify the selected name/key-values; also test a directly passed custom convention to check precedence.
- **Filter:** stop an observation and verify the context has added or normalized key-values.
- **Customizer:** verify the registry in the Spring context received the added configuration.

Do not merely check that a bean exists. A handler bean will not be called if `supportsContext` returns false; a predicate may accidentally drop all observations; a filter may add duplicate tags. Testing behavior through the lifecycle catches these bugs.

## 13. Common Mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Confusing `ObservationRegistry` with `MeterRegistry` | Creates observations without exporting metrics | Check the metrics handler and `MeterRegistry` |
| Creating a new registry in every service | Observations bypass the Spring Boot-configured registry | Inject a shared `ObservationRegistry` |
| Registering a handler bean and re-registering it in a customizer | Handler callbacks run twice | Choose a single registration mechanism |
| Using `ObservationConvention` instead of a global filter | Shared metadata duplicated across multiple conventions | Use `ObservationFilter` for globally applied key-values |
| Global convention supporting too many contexts | Renames or retags unrelated observations | Restrict `supportsContext` to the target context type |
| Predicate unexpectedly returning false | Observation turns into a no-op with no timer/span | Test all branches and remember all predicates must allow |
| Putting IDs into low-cardinality key-values | Metrics cardinality surges | Move IDs to high-cardinality if appropriate for traces |
| Losing context during async execution | Current trace or observation is not propagated | Configure context propagation for Reactor/executors |
| Using `@Observed` alongside automatic instrumentation | Creates duplicate observations or timers | Disable one side or remove the duplicate annotation |

## 14. Application Customization Workflow

When adding components to `ObservationRegistry`, follow this sequence:

1. Add Spring Boot Actuator and required registry/tracing dependencies.
2. Inject the Spring Boot-managed `ObservationRegistry` into instrumentation components.
3. Determine whether the requirement is lifecycle handling, observation blocking, name/tag standardization, or global metadata enrichment.
4. Choose the right extension point: `ObservationHandler`, `ObservationPredicate`, `GlobalObservationConvention`, `ObservationFilter`, or `ObservationRegistryCustomizer`.
5. Register the component as a bean so Spring Boot automatically wires it into the registry.
6. Use low-cardinality key-values for metrics; use high-cardinality key-values only for traces when genuinely needed.
7. Configure context propagation if observations cross threads or reactive pipelines.
8. Test the lifecycle and verify timers/spans appear exactly once.
9. Check metrics endpoints or the trace backend to confirm data is actually exported.

Spring Boot provides `ObservationRegistry` out of the box along with automatic registration for Micrometer Observation components. Use `ObservationRegistryCustomizer` when direct configuration is needed, while handlers, predicates, global conventions, and filters can be declared as beans. Separating the responsibilities of each extension point keeps instrumentation consistent, avoids duplication, and keeps cardinality controlled across the entire application.

## References

- [Spring Boot 3.5: Observability](https://docs.spring.io/spring-boot/3.5/reference/actuator/observability.html)
- [Spring Boot 3.5: ObservationRegistryCustomizer Javadoc](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/actuate/autoconfigure/observation/ObservationRegistryCustomizer.html)
- [Micrometer 1.18: Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html)
- [Spring Boot 3.0 Release Notes: Auto-configuration for Micrometer Observation API](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-3.0-Release-Notes)
