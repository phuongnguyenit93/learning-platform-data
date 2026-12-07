# What Observation Is and Why Describe an Observable Operation

In a Java application, a business or technical operation may require multiple observability signals at the same time. When handling a checkout request, the operations team may want to know the checkout count, processing duration, error rate, and which trace corresponds to that execution. If each signal is instrumented separately, names and contexts easily diverge, and business code has to know too many backend details.

**Micrometer Observation** provides an abstraction to describe the lifecycle of an observable operation. The application describes the operation once; handlers attached to `ObservationRegistry` can turn that information into metrics, tracing, or other signals.

Observation is not a storage backend, nor does it automatically guarantee that every operation creates a metric or span. The result depends on the registry, handlers, conventions, and integration libraries configured.

## 1. From One Operation to Multiple Observability Signals

Consider an order processing operation. A single execution can answer many questions:

- How many orders were processed?
- What are the average and p95 processing times?
- Which executions failed?
- At which step did the error occur?
- Which services or databases did this request call?
- Which trace contains that order processing operation?

Metrics and tracing look at the same activity from two angles:

| Signal | Purpose | Data scope |
|---|---|---|
| Metrics | Track trends, rates, distributions, and aggregated state | Multiple executions aggregated by name and tags |
| Tracing | Investigate the path and timing of a single execution | A trace consisting of related spans |
| Logging | Record event details and diagnostic information | Point-in-time records |
| Observation | Describe the operation and lifecycle so handlers produce appropriate signals | A common abstraction before turning into signals |

If a piece of code manually creates a Timer in one place, a span in another, and writes logs in a third, the signals can end up using different names, tags, or contexts. Observation helps place the boundary of the operation in one place, then lets handlers react to the same lifecycle.

```mermaid
flowchart TD
    A["Operation in application<br/>process order"]
    B["Micrometer Observation"]
    C["ObservationRegistry"]
    D["Meter handler"]
    E["Tracing handler"]
    F["Other handler"]
    G["Metrics backend"]
    H["Tracing backend"]
    I["Other observability target"]

    A --> B --> C
    C --> D --> G
    C --> E --> H
    C --> F --> I
```

Observation helps unify instrumentation. It does not replace designing metric names, tags, span attributes, or retention policies for each backend.

## 2. Observation Is a Unit of Work with a Lifecycle

An Observation describes a single execution of an operation. It typically has these stages:

1. Create the observation with a name and registry.
2. Add context, low-cardinality key-values, or high-cardinality key-values.
3. Start the observation.
4. Open a scope if nested operations need access to the current observation.
5. Record an error if the operation fails.
6. Stop the observation so handlers complete recording.

For example, an order processing execution can be described with the name `business.order.process`. Each invocation creates a separate Observation, yet multiple executions can be aggregated into the same metric at the backend.

Observation is typically used around a meaningful boundary: handling an HTTP request, calling an HTTP client, querying a database, sending a message, or executing a business step. You should not create an Observation for every variable assignment or every small line of code, because that creates many signals without helping investigation.

## 3. Core Components

| Component | Role |
|---|---|
| `Observation` | Represents a single execution of an observable operation |
| `ObservationRegistry` | Registration and coordination point for handlers, conventions, filters, and predicates |
| `Observation.Context` | Holds contextual data for an Observation |
| `ObservationConvention` | Standardizes the name, contextual name, and key-values by operation type |
| `ObservationHandler` | Receives lifecycle callbacks to produce metrics, spans, or other signals |
| `Observation.Scope` | Places the current Observation into the execution context so nested operations can find it |
| `ObservationPredicate` | Decides whether to create an Observation for a given context |
| `ObservationFilter` | Enriches or transforms the context before handlers process it per the registry flow |

These components separate responsibilities clearly. Business code describes the operation; the context holds information; conventions unify naming and classification; handlers turn the lifecycle into signals.

## 4. ObservationRegistry Is the Connection Point

`ObservationRegistry` holds the configuration needed for an Observation to find its corresponding handlers and conventions. In a Spring Boot application, the registry is usually configured by the framework and provided as a bean.

In a standalone application, you can create a registry:

```java
import io.micrometer.observation.ObservationRegistry;

ObservationRegistry observationRegistry =
    ObservationRegistry.create();
```

A newly created registry does not mean metrics exporters or tracing exporters are already present. Without appropriate handlers, Observation can still be used as an application abstraction, but it will not automatically send data to a backend.

In Spring Boot, you should inject `ObservationRegistry` into components instead of creating a new registry in each service. A framework-managed registry may already have handlers and configuration suited to the present dependencies attached.

## 5. Creating an Observation for an Operation

The concise way is to use `Observation.createNotStarted(...)` and then call `observe(...)`. This method manages the lifecycle for the unit of work:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

import org.springframework.stereotype.Service;

@Service
public class OrderProcessor {

    private final ObservationRegistry observationRegistry;
    private final OrderService orderService;

    public OrderProcessor(
            ObservationRegistry observationRegistry,
            OrderService orderService
    ) {
        this.observationRegistry = observationRegistry;
        this.orderService = orderService;
    }

    public OrderResult process(Order order) {
        return Observation.createNotStarted(
                "business.order.process",
                observationRegistry
            )
            .contextualName("process-order")
            .lowCardinalityKeyValue("channel", order.channel())
            .observe(() -> orderService.process(order));
    }
}
```

In the example:

- `business.order.process` is the stable name of the observation.
- `process-order` is the human-readable contextual name in tracing tools.
- `channel` is a classification dimension with a bounded set of values.
- `observe(...)` starts, opens a scope during execution, records errors, and stops the observation according to the API lifecycle.

If the processing method returns a value, `observe(Supplier<T>)` returns that result. If it only performs an operation with no return value, you can use the overload accepting a `Runnable`.

## 6. Manually Managing the Lifecycle When Fine-Grained Control Is Needed

In some cases, you need to keep an Observation across multiple steps or manually manage when it starts and ends. In that case, you can control the lifecycle explicitly:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public class ManualOrderInstrumentation {

    private final ObservationRegistry registry;

    public ManualOrderInstrumentation(ObservationRegistry registry) {
        this.registry = registry;
    }

    public void process() {
        Observation observation =
            Observation.createNotStarted("business.order.process", registry);

        observation.lowCardinalityKeyValue("channel", "web");
        observation.start();

        try (Observation.Scope scope = observation.openScope()) {
            // Perform business work.
            processOrder();
        } catch (RuntimeException | Error error) {
            observation.error(error);
            throw error;
        } finally {
            observation.stop();
        }
    }

    private void processOrder() {
        // Business operation
    }
}
```

It is important to distinguish three operations:

- `start()` starts the Observation lifecycle.
- `openScope()` sets the Observation as the current observation in the execution scope.
- `stop()` ends the lifecycle and notifies handlers.

Closing the scope does not replace `stop()`. Conversely, stopping the Observation is not a reason to skip closing the scope either. Use try-with-resources so the scope is always closed, even when an exception occurs.

For simple synchronous flows, `observe(...)` is usually less error-prone because the API manages the lifecycle for the application.

## 7. Context Stores Operation Information

`Observation.Context` holds information attached to a single execution. Handlers and conventions can read the context to know what type the operation is, what the outcome was, or what attributes need to be added.

For example, the context of an HTTP server observation can contain request/response information; the context of a custom business operation can contain the order type or processing result.

The context should not become a place to hold entire large business objects. Keep only the information needed for conventions and handlers. Avoid storing sensitive payloads, tokens, payment information, or personal data if signals may be exported externally.

When a strongly typed context is needed, you can create a subclass of `Observation.Context` to represent operation-specific data. Corresponding conventions and handlers can check the context type to handle it appropriately.

## 8. Low-Cardinality and High-Cardinality Key-Values

Observation distinguishes two groups of key-values because metrics and tracing have different requirements.

| Type | Meaning | Examples |
|---|---|---|
| Low-cardinality | Values with a finite, stable set, suitable as metric tags | `channel=web`, `operation=refund`, `result=success` |
| High-cardinality | Values that can change on nearly every execution, typically suitable only for traces | `order.id=ORD-...`, `customer.id=...`, `request.id=...` |

Example:

```java
Observation.createNotStarted("business.order.process", registry)
    .lowCardinalityKeyValue("channel", "web")
    .lowCardinalityKeyValue("result", "success")
    .highCardinalityKeyValue("order.id", order.id())
    .observe(() -> processOrder(order));
```

Low-cardinality key-values can be used as dimensions for metrics. High-cardinality key-values are designed for signals like tracing, where investigating a specific execution is meaningful. Default metrics handlers do not turn high-cardinality values into metric tags.

Do not turn order IDs or customer IDs into low-cardinality tags. If there are millions of IDs, the number of time series can grow with the number of IDs and cause heavy cost for the backend. Use traces or logs to look up a specific order.

## 9. Observation Name and Contextual Name

An observation name needs to be stable, semantic, and usable as an identifier for instrumentation. A contextual name is usually short, readable, and suitable for display in traces.

Example:

| Property | Value | Purpose |
|---|---|---|
| Observation name | `business.order.process` | Stable name for instrumentation and metrics |
| Contextual name | `process-order` | Display name in traces |
| Low-cardinality key | `channel=web` | Grouping metrics and spans |
| High-cardinality key | `order.id=ORD-123` | Investigating a specific execution in a trace if supported by the handler |

Do not put IDs or data that changes on every run into the observation name. Dynamic names create many distinct meter names and cause cardinality to spike sharply.

Name operations according to a shared convention, such as grouping by domain and operation: `business.order.process`, `business.payment.authorize`, `inventory.reservation.create`.

## 10. ObservationConvention Standardizes How Operations Are Described

One type of operation may be instrumented in multiple places or across multiple modules. If each place chooses its own names and tags, data will be inconsistent. `ObservationConvention` helps standardize:

- Observation name.
- Contextual name.
- Low-cardinality key-values.
- High-cardinality key-values.

A convention can apply to a specific context type. For example, all order processing executions use the same metric name and tags `channel`, `order.type`, `result`. Business code only provides the necessary context, while the convention decides how to translate that context into observability attributes.

When writing a convention, keep names and tags stable across application versions. Changing keys or semantics can break existing dashboards and alerts. Only add a low-cardinality key if its values form a finite set and have analytical meaning.

## 11. ObservationHandler Turns the Lifecycle into Signals

`ObservationHandler` receives callbacks when an Observation starts, encounters an error, opens/closes a scope, or stops. Different handlers can react to the same Observation.

For example:

- A meter handler records a Timer or related meters.
- A tracing handler creates and finishes a span.
- A custom handler can send information to another system or be used for testing.

A handler checks which contexts it supports. A handler only processes contexts that match its instrumentation type.

The Observation API does not decide the backend itself. If you want metrics, you need a meter handler and the corresponding registry/exporter. If you want distributed traces, you need a tracing handler and the appropriate tracing bridge/exporter configuration.

## 12. Relationship Between Observation and Metrics

An Observation can be turned into a Timer or other meters through a metrics handler. Across multiple executions of the same observation type, the backend can aggregate count, total duration, max, and histograms if configured appropriately.

For example, the observation name `business.order.process` can produce a meter measuring processing time. Low-cardinality keys such as `channel` or `result` can be used for grouping.

Keep in mind:

- An Observation describes a single execution.
- A Timer aggregates durations across multiple executions.
- A Counter counts events.
- A Histogram describes value distribution.
- A Gauge reads the current state.

Observation does not change meter semantics. If you need the count of paid orders, you must clearly define the event and record a Counter at the right business moment. Do not assume every Observation is equivalent to a successful business event.

## 13. Relationship Between Observation and Tracing

Tracing observes a single execution across one or more services. An Observation can become a span when a tracing handler is configured.

The contextual name makes the span readable. Low-cardinality values provide attributes usable for filtering or grouping traces; high-cardinality values can help locate a specific execution.

When an Observation has an open scope, nested instrumentation can recognize the current observation and establish an appropriate parent-child relationship. For example, an order processing observation can wrap a payment provider call observation and a database query observation.

Observation does not automatically turn every Java call into a span. Libraries need corresponding instrumentation, or the application must manually instrument at important boundaries.

## 14. Nested Observations and the Current Scope

A large operation may invoke multiple smaller operations. For example:

```text
business.order.process
  ├── business.inventory.reserve
  ├── business.payment.authorize
  └── business.notification.send
```

When the parent observation opens a scope during processing, child observations created within the same context can establish a relationship with the current observation, depending on handlers and context propagation mechanisms.

A scope is typically bound to the current execution thread. When the scope closes, the previous observation is restored. Always close the scope properly, especially when exceptions occur or when using multiple nested scopes.

Do not keep a scope open longer than the actual operation. A scope is a mechanism for attaching context to an execution block, not a mechanism for managing background task lifecycles.

## 15. Spring Boot Observation Integration

Spring Boot 3 uses Micrometer Observation across many supported instrumentations. When Actuator and suitable integration libraries are present, the framework can auto-configure `ObservationRegistry` along with handlers for metrics or tracing.

For example, an application can inject the registry:

```java
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Component;

@Component
public class PaymentInstrumentation {

    private final ObservationRegistry observationRegistry;

    public PaymentInstrumentation(
            ObservationRegistry observationRegistry
    ) {
        this.observationRegistry = observationRegistry;
    }

    public PaymentResult authorize(PaymentRequest request) {
        return Observation.createNotStarted(
                "business.payment.authorize",
                observationRegistry
            )
            .lowCardinalityKeyValue("provider", request.provider())
            .observe(() -> callPaymentProvider(request));
    }

    private PaymentResult callPaymentProvider(PaymentRequest request) {
        // Invoke payment provider
        return PaymentResult.approved();
    }
}
```

Names and tags of built-in observations are determined by the framework or integration library. Custom observations should supplement missing business context rather than creating another observation that duplicates automatic instrumentation already wrapping the same operation without a clear purpose.

Automatic instrumentation capabilities for HTTP servers, HTTP clients, datasources, or messaging depend on the Spring Boot version, client/server type, and dependencies in use. Check the runtime and documentation for the exact version before assuming a component is already instrumented.

## 16. ObservationRegistry and Handlers in Standalone Applications

In an application not using Spring Boot, you need to create the registry yourself and attach the desired handlers. The example below illustrates registering a handler that receives lifecycle callbacks:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import io.micrometer.observation.ObservationRegistry;

import java.util.concurrent.atomic.AtomicInteger;

public class ObservationLifecycleExample {

    public static void main(String[] args) {
        AtomicInteger started = new AtomicInteger();
        AtomicInteger stopped = new AtomicInteger();

        ObservationRegistry registry = ObservationRegistry.create();

        registry.observationConfig().observationHandler(
            new ObservationHandler<Observation.Context>() {
                @Override
                public boolean supportsContext(Observation.Context context) {
                    return true;
                }

                @Override
                public void onStart(Observation.Context context) {
                    started.incrementAndGet();
                }

                @Override
                public void onStop(Observation.Context context) {
                    stopped.incrementAndGet();
                }
            }
        );

        Observation.createNotStarted("demo.operation", registry)
            .observe(() -> doWork());

        System.out.println("started=" + started.get());
        System.out.println("stopped=" + stopped.get());
    }

    private static void doWork() {
        // Work to observe
    }
}
```

The example handler only counts callbacks to illustrate the lifecycle. It does not export metrics or traces. To produce real signals, you need to register dedicated handlers and configure the corresponding registry/exporters.

In standalone applications, you need to manage the lifecycle of the registry and exporters created by the application. In Spring Boot, prefer using the framework-managed registry and handlers.

## 17. Predicates and Filters Help Control Observations

Not every operation needs to create an Observation. `ObservationPredicate` can decide whether to allow creating an observation based on name or context. This is useful when you want to skip overly granular or unnecessary instrumentation.

`ObservationFilter` can transform the context before handlers process it. For example, it can normalize a key-value or add predetermined common information.

Whether using predicates or filters, ensure rules are consistent. If one service drops an observation while another service still creates it, traces or metrics may miss part of the information. Do not use filters to turn high-cardinality values into metric tags.

## 18. Context Propagation Across Thread and Reactive Boundaries

An Observation scope is bound to the current execution context. In synchronous code, scopes opened and closed on the same thread are usually easy to control. However, with executors, asynchronous callbacks, or reactive pipelines, work can continue on a different thread.

Do not assume the scope automatically follows every thread switch. If context is not propagated properly, child observations may lose their relationship with the parent observation, or logs/tracing may lose relevant information.

Systems using Micrometer Context Propagation and Reactor integration can support propagating context across appropriate boundaries. Configuration and how propagation is enabled depend on the application stack and version. Use framework-supported context propagation mechanisms, or propagate context explicitly when managing executors yourself.

Practical guidelines:

- Open the scope around the code that actually runs in that context.
- Close the scope on the right thread and at the right time.
- Do not keep a scope open across waiting periods or across callbacks without a propagation mechanism.
- Test parent-child traces when operations switch threads.
- Distinguish Observation context from business payloads that need to be passed between services.

## 19. Testing Observations

You can test a custom handler with a standalone registry and assert lifecycle callbacks. The earlier example checked how many times `onStart` and `onStop` were called. You should add cases for:

- Successful operation: Observation is started and stopped.
- Operation throws an exception: the handler receives the error and the Observation is still stopped.
- Scope is closed after the operation finishes.
- Low-cardinality key-values have the expected values.
- High-cardinality key-values do not appear as metric tags.
- Predicate drops the specified observation.
- Child observation gets the proper context when propagation is used.

In Spring Boot integration tests, you can inject `ObservationRegistry` and verify actual handlers or exporters. For metrics, assert meter names, tags, and counts/durations in the registry. For tracing, verify span names, attributes, error status, and parent-child relationships.

Tests should not only assert that an Observation object was created. Verify that the expected signals are actually emitted by the handlers.

## 20. Common Mistakes

| Mistake | Consequence | How to handle |
|---|---|---|
| Thinking Observation automatically exports metrics | Without a handler or exporter, the backend receives no data | Check the registry, handlers, and exporters |
| Creating Observations that are too small or too numerous | Many spans/metrics with no investigative value | Choose meaningful operation boundaries |
| Using IDs as low-cardinality keys | Metrics cardinality spikes sharply | Put IDs into high-cardinality trace attributes or logs |
| Using dynamic observation names | Creates many distinct meter names | Use stable names and bounded tags |
| Forgetting to record errors in manual lifecycle | Handlers do not receive the right error status | Call `error(...)` and still call `stop()` |
| Closing only the scope and forgetting stop | Observation does not complete | Manage scope and lifecycle separately |
| Assuming scope crosses threads automatically | Loses current observation or parent-child link | Use appropriate Context Propagation |
| Creating an Observation duplicating auto-instrumentation | Double counting or unnecessary nested traces | Identify existing instrumentation before adding |
| Putting sensitive data into context | May be exported via traces/logs | Keep only safe and necessary attributes |
| Creating a new registry in every bean | Handlers and configuration become fragmented | Inject the Spring-managed ObservationRegistry |

## 21. Observation Design Checklist

- [ ] The observed operation has clear start and end boundaries.
- [ ] The observation name is stable and meaningful.
- [ ] The context only holds data needed by handlers and conventions.
- [ ] Low-cardinality values have a finite set of values.
- [ ] High-cardinality values do not become metric tags.
- [ ] Required handlers are attached to `ObservationRegistry`.
- [ ] Metrics and tracing backends are configured separately.
- [ ] Scope is opened and closed according to the proper lifecycle.
- [ ] Exceptions are recorded and the Observation is always stopped.
- [ ] Context propagation is handled when switching threads or crossing reactive boundaries.
- [ ] No duplication with built-in instrumentation.
- [ ] Tests verify both the lifecycle and the exported signals.

Observation provides a unified way to describe operations in an application. `ObservationRegistry` coordinates conventions and handlers; context holds information; scope makes the current observation visible within the execution block; handlers turn the lifecycle into metrics, tracing, or other signals. When you choose proper boundaries, stable names, and key-values with suitable cardinality, a single instrumentation can support multiple observability perspectives without coupling business code directly to individual backends.

## References

- [Micrometer Observation Concepts](https://docs.micrometer.io/micrometer/reference/observation.html) — Observation abstraction, registry, context, convention, and handler.
- [Micrometer Observation API](https://docs.micrometer.io/micrometer/reference/observation/instrumenting.html) — how to instrument operations and manage lifecycle.
- [Micrometer Context Propagation](https://docs.micrometer.io/context-propagation/reference/) — propagating context across thread and reactive boundaries.
- [Spring Boot Actuator Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html) — integrating Observation, metrics, and tracing in Spring Boot.
