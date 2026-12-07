# Relationship Between Observation, ObservationRegistry, and ObservationHandler

Micrometer Observation provides a common model to describe a unit of work that needs to be observed, such as handling an HTTP request, calling a database, sending a message, or executing a business operation. The three components `Observation`, `ObservationRegistry`, and `ObservationHandler` have distinct roles but collaborate within the same lifecycle: `Observation` represents a single execution; `ObservationRegistry` manages configuration and handlers; `ObservationHandler` receives callbacks to turn the execution's information into metrics, tracing, or other observability actions.

Understanding this relationship properly helps an application instrument once yet produce multiple types of signals. Business code only describes the work boundary and context; handlers decide how to record or export the data.

## 1. Observation Is a Single Execution to Be Observed

`Observation` represents a specific operation in the application. Each execution of a request or task can create a separate Observation. An Observation has a name, a context, and a lifecycle.

Examples of observable operations:

- Receiving and handling an HTTP request.
- Looking up a product in the catalog.
- Processing a payment.
- Sending a message to a broker.
- Reading or writing data in a database.
- Running a background task.

An Observation typically carries the following information:

| Component | Meaning |
|---|---|
| Name | Stable name describing the operation type |
| Context | State and data attached to the execution |
| Low-cardinality key-values | Classification dimensions with a small set of values, suitable for metrics |
| High-cardinality key-values | More detailed data, usually intended for tracing |
| Error | Exception occurring during the operation, if any |
| Scope | Period during which the Observation is set as the current observation on the thread |

An Observation is not a specific Counter or Timer. It describes the operation and its lifecycle. Handlers can use the same Observation to create a Timer, a span, or record other information.

## 2. ObservationRegistry Manages Configuration and Handlers

`ObservationRegistry` is the central coordination point for Observations. The registry stores configuration such as the list of handlers and rules deciding which Observations are created or processed. When code creates an Observation with a registry, the Observation's lifecycle is dispatched to matching handlers registered in that registry.

Creating a standalone registry:

~~~java
import io.micrometer.observation.ObservationRegistry;

ObservationRegistry registry = ObservationRegistry.create();
~~~

Registering a handler:

~~~java
registry.observationConfig()
    .observationHandler(new LoggingObservationHandler());
~~~

Then creating an Observation attached to the registry:

~~~java
Observation.createNotStarted("catalog.lookup", registry)
    .observe(() -> catalogService.findProduct(productId));
~~~

The registry is not a metrics storage backend. Nor is it a `MeterRegistry`. The registry manages the observation mechanism and dispatches the lifecycle to handlers; handlers or integration components decide how to create meters, spans, or other signals.

In a Spring Boot application, an application-level configured `ObservationRegistry` is normally used and injected into components that need to create Observations. Do not create a new registry on every request, because a new registry will lack the full set of handlers, conventions, and configuration set up by the application.

## 3. ObservationHandler Receives Lifecycle Callbacks

`ObservationHandler` is the component that reacts to events in an Observation's lifecycle. A handler can write logs, create metrics, create spans, or connect Observations to another observability system.

Common lifecycle callbacks:

| Callback | Timing | Common purpose |
|---|---|---|
| onStart | Observation starts | Initialize a measurement or span |
| onScopeOpened | Scope is opened | Put context into the current scope |
| onEvent | An event is emitted during the operation | Record a secondary event |
| onError | Operation encounters an error | Attach exception or error status |
| onScopeClosed | Scope is closed | Restore previous context |
| onStop | Observation ends | Complete Timer, span, or export |

A handler declares the type of context it can handle through `supportsContext`. The registry uses that information to select matching handlers for each Observation.

Simple handler example:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;

public class LoggingObservationHandler
        implements ObservationHandler<Observation.Context> {

    @Override
    public boolean supportsContext(Observation.Context context) {
        return true;
    }

    @Override
    public void onStart(Observation.Context context) {
        System.out.println("Observation started: " + context.getName());
    }

    @Override
    public void onError(Observation.Context context) {
        System.out.println("Observation failed: " + context.getName());
    }

    @Override
    public void onStop(Observation.Context context) {
        System.out.println("Observation stopped: " + context.getName());
    }
}
~~~

This example only illustrates the lifecycle. In production, use a structured logger and avoid writing high-cardinality values or sensitive data into logs.

A handler can support only a specialized context type. For example, a handler for HTTP server observations can check whether the context is an HTTP server context. This allows the handler to process only the operations it understands.

## 4. Relationship Between the Three Components in One Execution

The three components collaborate in sequence:

1. The application creates an Observation and provides an `ObservationRegistry`.
2. The Observation receives the operation's name and context.
3. When the Observation starts, the Registry dispatches callbacks to matching handlers.
4. When a scope opens, the Observation becomes the current observation in the current execution scope.
5. If an event or error occurs, handlers receive the corresponding callback.
6. When the scope closes and the Observation stops, handlers finish recording.

Diagram:

~~~text
Application code
      |
      | createNotStarted(name, registry)
      v
 Observation
      |
      | start / observe
      v
ObservationRegistry
      |
      +-------------------------------+
      |               |               |
      v               v               v
 Handler A        Handler B        Handler C
 (metrics)        (tracing)         (logging)
      |               |               |
      v               v               v
 MeterRegistry    Tracer/backend    Log system
~~~

The application only needs to describe the operation once. Each handler can turn the same lifecycle into its own signal. For instance, one handler creates a Timer, another creates a span, and another writes a log when the operation fails.

Do not confuse Registry with Handler: the Registry coordinates; the Handler performs the reaction. Likewise, do not confuse Observation with Registry: an Observation is a single execution; the Registry lives longer and serves many Observations.

## 5. Creating and Running an Observation with observe()

For synchronous operations, `observe()` is a concise way to wrap the work. The API automatically manages the basic lifecycle, including starting, opening a scope, handling errors, and stopping the Observation.

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class CatalogService {
    private final ObservationRegistry observationRegistry;
    private final ProductRepository repository;

    public CatalogService(
            ObservationRegistry observationRegistry,
            ProductRepository repository) {
        this.observationRegistry = observationRegistry;
        this.repository = repository;
    }

    public Product findProduct(String productId) {
        return Observation.createNotStarted(
                "catalog.product.lookup",
                observationRegistry
            )
            .lowCardinalityKeyValue("operation", "lookup")
            .observe(() -> repository.findById(productId)
                .orElseThrow(ProductNotFoundException::new));
    }
}
~~~

Each call to `findProduct` creates a new Observation while sharing the same registry. The metric/operation name is stable, while the context belongs to the specific invocation.

`observe()` is appropriate when the entire operation can be represented as a lambda or `Runnable`/`Supplier`. When manual lifecycle control is needed, you can use `start()`, `openScope()`, `error()`, and `stop()`.

## 6. Context Holds the Observation's Data

`Observation.Context` is where data attached to a single execution is stored. The context can hold errors, key-values, and attributes used by handlers. Each Observation has its own context, so that context should not be used as a shared state object across multiple requests.

Key-values can be added:

~~~java
Observation observation = Observation.createNotStarted(
        "payment.authorize",
        observationRegistry
    )
    .lowCardinalityKeyValue("provider", "primary")
    .lowCardinalityKeyValue("payment_method", "card")
    .highCardinalityKeyValue("payment_reference", paymentReference);
~~~

Key-values have different meanings:

- Low-cardinality key-values are for small, stable value sets, usable as metric labels and tracing attributes.
- High-cardinality key-values are for more detailed information, typically suitable only for tracing or systems capable of storing them.

Do not put order IDs, customer IDs, request IDs, or free-form values into low-cardinality key-values. Doing so can create millions of time series. High-cardinality also does not mean sensitive data is allowed in telemetry; consider privacy and access control.

Operation names should be stable, such as `payment.authorize`. Do not construct Observation names from input values like `payment.authorize.12345`.

## 7. How Low-Cardinality and High-Cardinality Are Used by Handlers

Observation provides two key-value groups so handlers can choose an appropriate representation.

| Type | Example | Metrics | Tracing |
|---|---|---|---|
| Low cardinality | provider=primary | Suitable as a tag | Can be attached to a span |
| High cardinality | payment_reference=abc123 | Typically omitted from metric tags | Can be attached to a span if policy allows |

Handlers that create metrics usually only use low-cardinality values to avoid increasing the number of series. Tracing handlers can additionally support high-cardinality values to help investigate a specific request.

Actual usage depends on the handler and backend. Not every handler has to include every key-value in its output. Review the conventions of the handler in use and verify the data actually exported.

## 8. Observation.Scope and Current Observation

When an Observation opens a scope, it becomes the current observation in the current execution scope. Downstream components can retrieve the current observation to enrich its context or create a child Observation linked to the parent operation.

Manual scope opening example:

~~~java
Observation observation = Observation.start(
    "order.submit",
    observationRegistry
);

try (Observation.Scope scope = observation.openScope()) {
    orderService.submit(command);
} catch (RuntimeException error) {
    observation.error(error);
    throw error;
} finally {
    observation.stop();
}
~~~

The scope is closed upon exiting the `try` block. Then `stop()` finishes the Observation. If an exception occurs, `error()` records the failure before the Observation stops.

When Observations are nested, scopes restore the previous current observation after the child scope closes. As a result, handlers or downstream instrumentation can determine the parent-child relationship in a synchronous execution flow.

Do not store a `Scope` in a singleton field or close a scope on a different thread from the one that opened it. A scope is tied to the current execution context and must be closed according to its lifecycle.

## 9. ObservationRegistry Can Filter and Customize Observations

`ObservationRegistry` provides `observationConfig()` to register handlers and configuration rules. Depending on the Micrometer version, configuration can include:

- `ObservationHandler`: processes lifecycle events.
- `ObservationPredicate`: decides which Observations are allowed to be created or processed.
- `ObservationConvention`: standardizes names and key-values by operation type.

Predicates are useful when you need to drop a group of Observations that do not need to be collected. Conventions are useful when you want to apply consistent naming, contextual names, and key-value rules for an operation type.

Do not use predicates to hide an instrumentation bug or drop important data without reason. If you filter Observations, verify that expected metrics/tracing are still produced.

Conventions help avoid each service inventing different names and tags. For example, all order processing operations can use the same naming rules and `channel`, `outcome` tags. Keep the list of tag values finite.

## 10. Registering Multiple ObservationHandlers

A single registry can serve multiple handlers. Each handler inspects the context via `supportsContext` and receives the callbacks it supports.

Example of registering two handlers:

~~~java
ObservationRegistry registry = ObservationRegistry.create();

registry.observationConfig()
    .observationHandler(new LoggingObservationHandler())
    .observationHandler(new AuditObservationHandler());
~~~

One handler can produce metrics while another writes logs or creates traces. Avoid having multiple handlers record a metric with the same identity if that causes double counting.

Handlers should be safe when invoked concurrently from multiple threads. Do not store per-request state in mutable fields of a singleton handler. Data belonging to an operation should be placed in `Observation.Context`; the handler only reads the context and performs the corresponding action.

If a handler needs to keep temporary data during a lifecycle, store that data in the context or a structure bound to the context instead of a shared instance variable. This prevents two concurrent Observations from overwriting each other's state.

## 11. Integrating ObservationRegistry with Spring Boot

In Spring Boot with Actuator, `ObservationRegistry` is normally auto-configured and shared in the application context. Components can inject the registry instead of creating a new one.

Example of a custom handler as a bean:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ObservationConfiguration {

    @Bean
    ObservationHandler<Observation.Context> loggingObservationHandler() {
        return new LoggingObservationHandler();
    }
}
~~~

Spring Boot can automatically register `ObservationHandler` beans into the auto-configured registry according to the mechanism of the version in use. Check the application context and actual configuration to avoid registering the same handler twice.

A common dependency setup:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
~~~

Actuator/Micrometer provides the Observation infrastructure and the corresponding backend registry. If the application needs tracing, add a bridge/exporter matching your tracing stack and Spring Boot version; having only the Prometheus registry does not automatically generate distributed traces.

Do not declare a new `ObservationRegistry` in every service. Inject the shared configured registry so all Observations pass through the same set of handlers, conventions, and predicates.

## 12. Observation Can Produce Both Metrics and Tracing from One Operation

Observation is the common abstraction layer. Handlers decide which signals are created.

Example with the `payment.authorize` operation:

~~~text
Observation: payment.authorize
    |
    +--> Metrics handler
    |       |
    |       +--> Timer / count / histogram
    |
    +--> Tracing handler
    |       |
    |       +--> Span / attributes / error
    |
    +--> Logging handler
            |
            +--> Lifecycle event / error log
~~~

Metrics help answer aggregate questions such as payment failure rate or p95 latency. Tracing helps follow a single request across multiple services. Logs provide detailed events and diagnostic context.

One Observation can feed multiple signals, yet the signals do not replace one another. A Counter does not contain the full call tree; a trace is not a ledger of transaction counts; logs should not be used as the source for computing rates with uncontrolled cardinality.

## 13. Handling Errors and Stopping Observations Properly

When an operation fails, notify the Observation of the exception before stopping it so handlers can attach the error status to the metric or span.

With `observe()`, the error lifecycle is managed automatically. With a manual lifecycle:

~~~java
Observation observation = Observation.start(
    "inventory.reserve",
    observationRegistry
);

try (Observation.Scope scope = observation.openScope()) {
    inventoryService.reserve(command);
} catch (RuntimeException error) {
    observation.error(error);
    throw error;
} finally {
    observation.stop();
}
~~~

Some guidelines:

- Call `error()` when the operation actually fails.
- Call `stop()` exactly once for each Observation that was started.
- Close the `Scope` before stopping the Observation.
- Do not swallow exceptions just to make metrics show success.
- Do not call `stop()` if the Observation was never started.
- Use `observe()` if manual lifecycle management is unnecessary.

An `onError` handler callback does not necessarily terminate the Observation on its own. The `onStop` callback still must be invoked to finish the Timer or span.

## 14. Context Propagation When Switching Threads or Using Reactive

`Observation.Scope` normally binds the current observation to the current execution thread. If code opens a scope and then offloads work to another `Executor`, the new thread does not automatically inherit the current observation merely because it was submitted from the original thread.

Example prone to losing context:

~~~java
try (Observation.Scope scope = observation.openScope()) {
    executor.submit(() -> {
        // Does not inherently have the submitting thread's current observation.
        worker.process();
    });
}
~~~

When working asynchronously, choose an appropriate context propagation mechanism:

- Start an Observation inside the worker if you want to measure processing time specifically on the worker.
- Use Micrometer Context Propagation to capture and restore context across executor boundaries.
- With Reactor, use the integrated context propagation mechanism appropriate for your version.
- Close scopes on the proper thread and within the scope where they were opened.

Distinguish queue wait time from worker execution time. If an Observation starts before submission and ends when the future completes, it includes queue delay. If it starts inside the worker, it measures only execution time. Choose the boundary based on the operational question.

Do not share the same `Scope` object across multiple threads. A Scope is not an arbitrary token to store and close anywhere.

## 15. Testing the Registry and Handler Relationship

You can create a standalone `ObservationRegistry` and register a handler that records callbacks to verify the lifecycle.

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ObservationLifecycleTest {

    @Test
    void registryDispatchesLifecycleToMatchingHandler() {
        List<String> callbacks = new ArrayList<>();

        ObservationHandler<Observation.Context> handler =
            new ObservationHandler<>() {
                @Override
                public boolean supportsContext(Observation.Context context) {
                    return true;
                }

                @Override
                public void onStart(Observation.Context context) {
                    callbacks.add("start");
                }

                @Override
                public void onScopeOpened(Observation.Context context) {
                    callbacks.add("scope-open");
                }

                @Override
                public void onScopeClosed(Observation.Context context) {
                    callbacks.add("scope-close");
                }

                @Override
                public void onStop(Observation.Context context) {
                    callbacks.add("stop");
                }
            };

        ObservationRegistry registry = ObservationRegistry.create();
        registry.observationConfig().observationHandler(handler);

        Observation.createNotStarted("catalog.lookup", registry)
            .observe(() -> callbacks.add("work"));

        assertEquals(
            List.of("start", "scope-open", "work", "scope-close", "stop"),
            callbacks
        );
    }
}
~~~

This test illustrates how the Registry dispatches lifecycle callbacks to a matching handler. If the Micrometer version in use has additional handlers or altered callback details, verify the actual ordering against that version's API.

You should add tests for:

- A handler that does not support a context will not handle that Observation.
- Multiple matching handlers all receive callbacks as configured.
- `onError` is invoked when the operation throws an exception.
- Scope is closed when the operation finishes or fails.
- Nested Observations restore the previous current observation.
- Context propagation works when crossing executors or Reactor.
- Low-cardinality values are placed into metrics according to conventions; high-cardinality values do not become unintended metric tags.

## 16. Common Mistakes

- **Confusing ObservationRegistry with MeterRegistry:** The registry manages Observations and handlers, not backend meter storage.
- **Thinking ObservationHandler is an Observation:** The handler receives callbacks; the Observation is the execution.
- **Creating a new registry per request:** shared handlers and configuration are not reused.
- **Creating an Observation without calling start or observe:** handlers do not receive the full lifecycle.
- **Forgetting to stop a manual Observation:** Timers or spans may never be completed.
- **Not calling error() on exception:** handlers may not know the operation failed.
- **Putting IDs into low-cardinality key-values:** metrics cardinality grows uncontrollably.
- **Assuming high-cardinality is always safe:** detailed data can still be sensitive and incur tracing costs.
- **Storing request state in a singleton handler's fields:** concurrent Observations can overwrite data.
- **Assuming current observation propagates across threads automatically:** context can be lost when switching executors.
- **Registering duplicate handlers:** the same operation can be recorded multiple times.
- **Using Observation as a business ledger:** metrics and tracing do not replace authoritative transaction records.

## 17. Implementation Checklist

- [ ] Identify the operation and choose a stable Observation name.
- [ ] Use a single application-wide configured `ObservationRegistry`.
- [ ] Register the necessary `ObservationHandler` instances.
- [ ] Check each handler's `supportsContext`.
- [ ] Use `Observation.Context` to store data belonging to a single execution.
- [ ] Put only low-cardinality values into metrics.
- [ ] Use high-cardinality values selectively for tracing and follow data policies.
- [ ] Use `observe()` or fully manage start/scope/error/stop.
- [ ] Close `Scope` on the proper thread and within its lifecycle.
- [ ] Configure context propagation when switching executors or reactive pipelines.
- [ ] Avoid duplicate handler registration and per-request registry creation.
- [ ] Test lifecycle, errors, nested scopes, and async propagation.
- [ ] Verify metrics and traces are created accurately in their respective backends.

Observation describes a single execution; `ObservationRegistry` manages how executions are configured and coordinated; `ObservationHandler` turns the lifecycle and context into concrete observability signals. When sharing a registry, appropriate handlers, and cardinality-controlled contexts, an application can instrument an operation once and still produce consistent metrics, tracing, and logs.
