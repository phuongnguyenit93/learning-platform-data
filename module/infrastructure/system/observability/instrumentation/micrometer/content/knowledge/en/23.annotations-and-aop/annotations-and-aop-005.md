# `@Observed` and `ObservedAspect` for the Observation Lifecycle

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, Micrometer Observation provides a unified model to wrap an operation and emit observability signals. Depending on configuration, an `Observation` can be translated by handlers into metrics, traces, or other signals. With Spring, combining the `@Observed` annotation with `ObservedAspect` creates an `Observation` around a method call without manually writing `start()` and `stop()` everywhere.

To use it properly, you need to understand the role of `ObservationRegistry`, how the aspect wraps the method, when an `Observation` starts and ends, how exceptions are recorded, and the limitations of Spring AOP proxies. The annotation only creates an `Observation` when the call actually passes through a configured proxy; it does not automatically instrument every method in the JVM.

## 1. Observation Is the Abstraction of a Single Execution

Micrometer has several meter types such as `Counter`, `Timer`, `Gauge`, and `DistributionSummary`. Observation sits at a higher layer: it describes an ongoing operation with a clear context and lifecycle. Handlers registered with `ObservationRegistry` decide which signals the `Observation` produces.

An `Observation` typically goes through these phases:

1. **Create:** defines the operation's name and context.
2. **Start:** records the start time and notifies handlers.
3. **Open scope:** places the current `Observation` into context so child operations can link to it.
4. **Execute:** runs the business logic.
5. **Record error if any:** passes the exception into the `Observation` context.
6. **Stop:** closes the scope, records duration, and notifies handlers of completion.

```mermaid
flowchart TD
    A[Method called via Spring proxy] --> B[Create Observation]
    B --> C[Start]
    C --> D[Open Observation Scope]
    D --> E[Execute method body]
    E -->|Success| F[Close Scope]
    E -->|Exception| G[Record error on Observation]
    G --> F
    F --> H[Stop Observation]
    H --> I[Handlers emit metrics / trace]
```

Observation provides a consistent lifecycle. `MeterRegistry` manages meters and exports metrics; `ObservationRegistry` manages `Observation` instances and the handlers processing that lifecycle. The two registries are related, not interchangeable.

## 2. What Do `@Observed` and `ObservedAspect` Do?

`@Observed` is the annotation marking a method or class to be observed. `ObservedAspect` is Micrometer's aspect integrated with Spring AOP: it recognizes the annotation, creates an `Observation`, opens a scope around the method call, records exceptions, and stops the `Observation` when the call finishes.

Example of an order creation method:

```java
import io.micrometer.observation.annotation.Observed;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    @Observed(
        name = "orders.create",
        contextualName = "create-order",
        lowCardinalityKeyValues = {"operation", "create"}
    )
    public Order create(CreateOrderCommand command) {
        // Validate, persist, and return the order.
        return repository.save(Order.from(command));
    }
}
```

`name` is the stable name of the `Observation` and typically becomes the meter name when a meter observation handler is registered. `contextualName` provides a more readable contextual name for tracing or handlers that support it. `lowCardinalityKeyValues` declares bounded key/value pairs usable in both metrics and traces.

The annotation does not send data directly to Prometheus or a tracing backend. It asks the aspect to create an `Observation`; configured handlers determine which signals are emitted. If only a meter handler is present, the application can produce metrics without distributed traces. If a tracing handler and corresponding bridge exist, the `Observation` can produce spans.

## 3. Configuring `ObservedAspect` in Spring Boot

With Spring Boot, you need the Observation infrastructure and Spring AOP support. Actuator provides the standard Micrometer integration; the AOP starter provides the proxy/aspect infrastructure.

Gradle dependencies example:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    implementation("org.springframework.boot:spring-boot-starter-aop")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

Register `ObservedAspect` as a bean:

```java
import io.micrometer.observation.ObservationRegistry;
import io.micrometer.observation.aop.ObservedAspect;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ObservationAopConfiguration {

    @Bean
    ObservedAspect observedAspect(ObservationRegistry observationRegistry) {
        return new ObservedAspect(observationRegistry);
    }
}
```

In Spring Boot configurations with Actuator, `ObservationRegistry` is typically auto-configured and injected into the aspect's constructor. In plain Spring applications without auto-configuration, you must create `ObservationRegistry`, register the required handlers, and enable Spring AOP proxying with appropriate configuration.

Do not create a new `ObservationRegistry` inside every service. Observations must go through the registry configured with handlers so metrics and traces appear in the expected backends.

## 4. Lifecycle When the Method Succeeds

When another bean calls `OrderService.create()` through the Spring proxy, `ObservedAspect` intercepts the call and starts an `Observation` before executing the method body. After the method returns normally, the aspect closes the scope and stops the `Observation`.

If `DefaultMeterObservationHandler` is registered, the `Observation` can be recorded as a `Timer` with count and duration. The Prometheus registry may then export corresponding series such as `_count` and `_sum` per the registry's naming conventions. If a tracing handler is registered, it manages spans according to the tracing configuration.

Because start and end are managed by the aspect, they cover the execution time of the intercepted method. If the method makes synchronous database or HTTP client calls, those calls fall within the method's measured span. To separate individual dependency timings, use dedicated client instrumentation or child `Observation` instances.

## 5. Lifecycle When the Method Throws an Exception

When a method throws an exception, the aspect must record the error on the `Observation` and finish the lifecycle before the exception propagates to the caller. This lets handlers record the failure outcome and the execution duration.

```java
import io.micrometer.observation.annotation.Observed;
import org.springframework.stereotype.Service;

@Observed(name = "payments.authorize", contextualName = "authorize-payment")
public Authorization authorize(PaymentCommand command) {
    return paymentGateway.authorize(command); // May throw an exception.
}
```

You do not need to catch exceptions manually just to stop the `Observation` when using `ObservedAspect`. The aspect wraps the method and handles cleanup. The application still needs to handle exceptions according to business rules at the appropriate layer; instrumentation does not alter retry, rollback, or error translation policies.

If the method catches an exception and returns a fallback result, the aspect sees a normal completion. When you want to record business states such as `fallback`, `rejected`, or `retry`, supply appropriate key values via an `ObservationConvention` or manual instrumentation. Do not infer every business failure solely from whether a method throws an exception outward.

## 6. Attaching Low-Cardinality and High-Cardinality Key Values

Observation distinguishes two groups of key values:

- **Low cardinality:** values from a finite, stable set; safe to use in both metrics and tracing.
- **High cardinality:** values that may vary per request or entity; should only go into tracing context, not exported as metric labels.

For example, `operation=create` or `payment.provider=bank-a` can be low-cardinality if the value set is controlled. `order.id`, `user.id`, or `request.id` are high-cardinality because each request can generate a distinct value.

```java
@Observed(
    name = "orders.lookup",
    contextualName = "lookup-order",
    lowCardinalityKeyValues = {"operation", "lookup"},
    highCardinalityKeyValues = {"data.classification", "internal-reference"}
)
public Order findOrder(String orderId) {
    return repository.findById(orderId).orElseThrow();
}
```

The example above only illustrates how to declare static key/value pairs. `@Observed` accepts compile-time constants; you cannot inject the `orderId` variable directly into the annotation. If you need dynamic values, use an `ObservationConvention` or create the `Observation` via the API. Do not put dynamic IDs into low-cardinality key values because they can cause unbounded time-series growth.

High-cardinality key values can be helpful when searching traces, yet they must still comply with sensitive data policies. Do not place tokens, emails, payment details, or personal data into the `Observation` context just because they do not become metric labels.

## 7. Using Class-Level and Method-Level Annotations

You can place `@Observed` on a class to apply it to eligible methods in that class:

```java
import io.micrometer.observation.annotation.Observed;
import org.springframework.stereotype.Service;

@Service
@Observed(name = "catalog.service", contextualName = "catalog-service")
public class CatalogService {

    public Product find(String productId) {
        return repository.find(productId);
    }

    public Product update(UpdateProductCommand command) {
        return repository.update(command);
    }
}
```

Class-level annotations are useful when public methods in a component share the same observation meaning. If individual methods need distinct names or key values, place the annotation directly on the method for clearer control.

Avoid unintentionally placing annotations on both the class and a method. Depending on the pointcut and how the aspect processes annotations, this can create nested Observations or two measurement layers for the same operation. Nested Observations can be useful when measuring both overall service duration and a sub-step's duration, but name them clearly so dashboards do not double-count the same meaning.

## 8. Spring AOP Proxy Limitations

`ObservedAspect` uses Spring AOP, so calls must pass through a Spring proxy. This is a common source of confusion when an annotation exists in code yet no metrics appear.

Cases to watch out for:

- **Self-invocation:** a method in the same object calls `this.otherMethod()`. This internal call bypasses the proxy, so the annotation on `otherMethod()` is usually not applied by the aspect.
- **Creating objects with `new`:** objects not managed by Spring do not have AOP proxies.
- **`private` methods:** not standard interception points for Spring proxy AOP.
- **`final` methods/classes:** can prevent CGLIB from creating an override proxy; JDK proxies only intercept calls through the proxy interface.
- **Calling the implementation directly:** if a caller holds a reference to the target object instead of the Spring proxy, the aspect does not run.

Self-invocation example:

```java
@Service
public class InvoiceService {

    public void processInvoice(String invoiceId) {
        validateInvoice(invoiceId); // Internal call, bypasses the proxy.
    }

    @Observed(name = "invoice.validate")
    public void validateInvoice(String invoiceId) {
        // Validation logic.
    }
}
```

If you need to observe `validateInvoice`, move that logic into another Spring bean and inject it into `InvoiceService`, or place the annotation on the outer method called through the proxy. Avoid self-injecting a bean into itself just to bypass self-invocation, as it complicates dependency structure.

## 9. Nested Observations and Current Scope

When the aspect opens an `Observation` scope around a method, that `Observation` becomes the current context while the method executes. Child Observations created on the same thread can link to the parent `Observation`, depending on how the registry and handlers are configured.

For example, an order-creation service calls a notification sender also annotated with `@Observed`. The outer `Observation` wraps the order-creation workflow; the child `Observation` measures notification sending time. In tracing, the child span can sit under the parent span. In metrics, two separate meters reflect the two distinct scopes.

Do not open scopes solely to build parent-child relationships for simple metrics if context propagation is unnecessary. Scopes must be closed properly to avoid leaking context into subsequent operations. `ObservedAspect` manages the scope of intercepted methods; for manual Observations, use `try`/`finally` or try-with-resources to close scopes.

## 10. Dynamic Values Require `ObservationConvention` or Manual API

Annotations work well for static names and key values. When you need tags depending on processing outcomes, tenant tiers, or business types, you can create an `Observation` via the API and attach low-cardinality values at runtime.

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class DynamicOrderObservation {
    private final ObservationRegistry observationRegistry;
    private final OrderRepository repository;

    public DynamicOrderObservation(
            ObservationRegistry observationRegistry,
            OrderRepository repository) {
        this.observationRegistry = observationRegistry;
        this.repository = repository;
    }

    public Order create(CreateOrderCommand command) {
        Observation observation = Observation
            .createNotStarted("orders.create", observationRegistry)
            .lowCardinalityKeyValue("channel", normalizeChannel(command.channel()));

        return observation.observe(() -> repository.save(Order.from(command)));
    }

    private String normalizeChannel(String channel) {
        return switch (channel) {
            case "web", "mobile", "partner" -> channel;
            default -> "other";
        };
    }
}
```

`Observation.observe(...)` manages start, scope, error, and stop for the supplied block of code. `normalizeChannel` maps input to a finite set of values before attaching it to metrics. When convention logic is reused across many places, implement `ObservationConvention` instead of repeating naming and key-value rules.

When combining `@Observed` with `ObservationConvention`, the convention can customize names and key values based on context. Check the convention API of your Micrometer version and ensure the convention is registered with `ObservationRegistry`.

## 11. Metrics and Tracing Depend on `ObservationHandler`

`ObservedAspect` only creates the `Observation`. Data export depends on handlers attached to `ObservationRegistry`:

| Handler/Bridge | Effect |
| --- | --- |
| `DefaultMeterObservationHandler` | Converts Observations into Micrometer duration/count meters |
| Micrometer Tracing observation handler | Creates and finishes spans according to the configured tracing bridge |
| Custom handler | Sends events to custom systems or processors |

In Spring Boot Actuator, the Observation infrastructure and meter handler are typically auto-configured. To get distributed tracing, add the appropriate tracing bridge and exporter; simply adding `@Observed` does not automatically create a trace backend.

Do not unintentionally register multiple handlers recording the same metric, as that can produce duplicate meters or inflate data. Also check tracing sampling: some spans may not be exported even though the `Observation` is still created and metrics are still recorded.

## 12. Observing Synchronous and Asynchronous Methods

For synchronous methods, the method lifecycle and work lifecycle align: the aspect starts before invoking the method body and stops when the method returns or throws an exception.

For asynchronous methods, the method may return a `Future`, `CompletableFuture`, or `Publisher` before the actual work completes. In those cases, understand the semantics of the aspect and reactive instrumentation in your version. An `Observation` wrapping only `Future` creation time can be much shorter than the actual background execution time.

To measure the entire background work, place the `Observation` inside the executed task or use instrumentation that supports reactive/context propagation. If the work runs for a very long time and needs active progress visibility, consider `LongTaskTimer` alongside completion Observation/Timer metrics.

Context does not automatically propagate across every thread boundary. When using executors or schedulers, configure appropriate context propagation if you need to preserve trace relationships or the current `Observation`. Do not assume the calling thread's scope automatically exists on worker threads.

## 13. Testing `ObservedAspect`

Tests must verify that the method is invoked through a Spring proxy and that the `Observation` is recorded. Instantiating an object with `new` and calling the method does not test AOP interception.

An integration test can use a Spring context with `ObservedAspect`, `ObservationRegistry`, and a meter registry:

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class ObservedAspectIntegrationTest {
    @Autowired
    OrderService orderService;

    @Autowired
    MeterRegistry meterRegistry;

    @Test
    void recordsObservationForObservedMethod() {
        orderService.create(new CreateOrderCommand("web"));

        assertThat(meterRegistry.get("orders.create").timer().count())
            .isEqualTo(1);
    }
}
```

The example assumes the application has configured a meter observation handler and `ObservedAspect` as shown earlier. In real tests, use a test repository or mock bean so the method completes deterministically. If the assertion cannot find the timer, verify whether the aspect is a Spring bean, the method is called through a proxy, and `ObservationRegistry` has a meter handler.

Add a test for exception branches as well to verify the `Observation` still completes and errors are recorded. For self-invocation, write a dedicated test demonstrating that internal calls are not intercepted; then verify the bean structure cleanly separates boundaries.

## 14. Common Mistakes

| Symptom | Causes to Check |
| --- | --- |
| `@Observed` present but no meter | `ObservedAspect` not registered, missing AOP dependency, or no meter observation handler |
| Aspect does not run | Method not called via Spring proxy, object created with `new`, or self-invocation |
| No traces despite having metrics | Missing Micrometer Tracing bridge/exporter or spans are sampled out |
| Metric labels grow unboundedly | IDs or request values placed into low-cardinality key values |
| Async method has overly short duration | Observation ends when method returns `Future` instead of when background task finishes |
| Multiple Observations for one operation | Annotation on both class and method, or redundant nested Observations |
| Exceptions not reflected as business failures | Method caught exception and returned fallback before aspect saw the outcome |
| Traces lose parent-child link on worker threads | Context propagation not configured across executors/schedulers |

When diagnosing, check the AOP dependency, `ObservedAspect` bean, `ObservationRegistry`, handlers, and actual proxying, then verify meter names and key values at the export endpoint. For asynchronous code, compare when the method returns against when the background task finishes.

## 15. Application Principles

Use `@Observed` to mark boundaries of methods or components needing observation and `ObservedAspect` to manage the `Observation` lifecycle via Spring AOP. Register the aspect as a bean, use an `ObservationRegistry` configured with handlers, and invoke methods through Spring proxies. The aspect handles start, scope, error, and stop for intercepted calls.

Keep Observation names and low-cardinality key values stable; use high-cardinality values only in tracing when needed and free of sensitive data. Use the API or `ObservationConvention` for dynamic values, extract methods to another bean when encountering self-invocation, and handle context propagation for asynchronous work. Finally, verify both metrics and tracing handlers, because the annotation creates the `Observation` while handlers determine which signals are exported.
