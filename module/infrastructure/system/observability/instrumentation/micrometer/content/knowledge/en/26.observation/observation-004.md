# Using observe to Manage the Lifecycle of a Synchronous Code Block

## Observation Wraps a Single Execution

Micrometer Observation provides a common abstraction to describe a single execution with a clear lifecycle. An Observation can be processed by multiple handlers: a metrics handler can record a Timer, a tracing handler can create a Span, and other handlers can add logging or context.

For a synchronous code block, the **observe(...)** method is a concise way to manage the lifecycle. The application creates an Observation, adds the necessary attributes, and passes the code block to be measured into `observe`. The API manages starting, opening a scope during execution, recording errors when exceptions occur, and ending the Observation when the code block returns or throws.

Example:

~~~java
public InventoryResult reconcile(
        InventoryService service,
        ObservationRegistry observationRegistry
) {
    return Observation.createNotStarted(
            "inventory.reconcile",
            observationRegistry
        )
        .lowCardinalityKeyValue("operation", "reconcile")
        .observe(service::reconcile);
}
~~~

Here, the `service.reconcile()` call runs inside the Observation. When the method finishes, the Observation is stopped. If the method throws a `RuntimeException`, the lifecycle still ends and the error is passed to handlers as configured; the exception continues to propagate to the caller.

An Observation does not automatically equate to a Timer or a Span. The generated data depends on the `ObservationHandler` instances registered on `ObservationRegistry`. If the registry has no matching metrics or tracing handler, the code block can still run through the Observation lifecycle without any metric or trace being exported.

## How Does Observation Differ from a Direct Timer?

A Timer is a meter specialized in measuring the duration and count of recorded operations. An Observation is an abstraction for an activity's lifecycle; it can be converted by multiple handlers into different signals.

| Aspect | Direct Timer | Observation |
|---|---|---|
| Purpose | Measure count and duration | Describe the lifecycle of an activity |
| Primary API | record, Sample | createNotStarted, observe, start, stop |
| Metrics | Records directly into Timer | Metrics handler turns Observation into a meter |
| Tracing | Does not automatically create spans | Tracing handler can create spans |
| Context | Primarily meter tags | Has `Observation.Context` and current scope |
| Errors | Application decides tags/recording | Can record error into lifecycle for handlers to process |
| Best suited for | A simple duration measurement | An activity needing coordinated metrics, traces, and context |

If you only need to measure the duration of a code block and do not need shared context, `Timer.record` is a simple choice. If the same operation needs to produce both metrics and traces under a unified lifecycle, Observation is more suitable.

You should not create both a manual Timer and an Observation with a metrics handler for the same code block if both represent the exact same measurement, unless the intent is to have two distinct metrics. Otherwise, count and duration may be recorded twice.

## Creating an Unstarted Observation

### createNotStarted

`Observation.createNotStarted(name, registry)` creates an unstarted Observation. At this point you can add key-values, conventions, or context needed before the lifecycle begins.

Example:

~~~java
Observation observation = Observation.createNotStarted(
    "catalog.product.lookup",
    observationRegistry
);

observation.lowCardinalityKeyValue("source", "primary-cache");
observation.lowCardinalityKeyValue("operation", "lookup");

Product product = observation.observe(
    () -> catalogService.findProduct(productId)
);
~~~

The Observation name should describe a stable activity with business or technical meaning. Do not put product IDs, request IDs, emails, or free-form values into the Observation name, because the name can become a meter name or span name depending on handlers.

Key-values should be set before starting the Observation so handlers receive complete metadata during the lifecycle. Attributes that arise after processing begins can be added to the context or via the corresponding API, but you must understand when handlers read them.

### observe with a Block Returning a Result

When the code block returns a value, `observe` can return that exact value:

~~~java
PaymentResult result = Observation.createNotStarted(
        "payment.authorize",
        observationRegistry
    )
    .lowCardinalityKeyValue("payment.type", "card")
    .observe(() -> paymentService.authorize(command));
~~~

The caller receives `PaymentResult` just as when calling the service directly. The Observation wraps the call and ends before the result is returned out.

This is the appropriate approach for synchronous methods that return a value. There is no need to manually call `start` and `stop` if all the work fits inside a synchronous `Supplier`.

### observe with a Block Returning No Result

For `void` operations, you can use the `Runnable` form:

~~~java
Observation.createNotStarted(
        "cache.refresh",
        observationRegistry
    )
    .lowCardinalityKeyValue("cache", "product")
    .observe(() -> cacheService.refresh());
~~~

The code block executes within the Observation and the lifecycle ends when the `Runnable` completes. If an exception escapes the code block, the Observation can record the error before ending, and the exception still propagates to the caller.

If the lambda can throw a checked exception, check the appropriate API overload for the Micrometer version in use; do not arbitrarily wrap exceptions in a way that loses error semantics.

## Lifecycle: start, scope, error, and stop

The `observe` method manages the lifecycle automatically. In some situations, the application needs to separate when the Observation is created, started, scoped, and ended. In those cases, the manual lifecycle API can be used.

Basic flow:

~~~text
createNotStarted
      |
      v
    start
      |
      v
  openScope
      |
      v
  run business code
      |
      +---- success ------------------+
      |                               |
      +---- exception -> error ------+
                                      |
                                   close scope
                                      |
                                     stop
~~~

Example:

~~~java
Observation observation = Observation.createNotStarted(
    "inventory.reconcile",
    observationRegistry
);

observation.lowCardinalityKeyValue("operation", "reconcile");
observation.start();

try (Observation.Scope scope = observation.openScope()) {
    inventoryService.reconcile();
} catch (RuntimeException | Error ex) {
    observation.error(ex);
    throw ex;
} finally {
    observation.stop();
}
~~~

Each step has a distinct meaning:

- **createNotStarted:** creates the context and defines the Observation name without starting the lifecycle.
- **start:** notifies handlers that the Observation has begun.
- **openScope:** sets the current Observation in scope so inner code can access the current context.
- **error:** records the exception into the context for handlers to process.
- **close scope:** restores the previous Observation on the current thread.
- **stop:** ends the Observation and lets handlers finish recording.

Use try-with-resources for `Scope` so the scope is always closed, even when code throws an exception. Call `stop` in `finally` to ensure the lifecycle ends on both success and failure branches.

When using `observe(...)`, do not manually call `start`/`stop` again inside the code block. Doing so can create a nested lifecycle or stop the Observation at the wrong time.

## Scope and Current Observation

### Scope Helps Propagate Context Across Synchronous Calls

When `Observation.Scope` is opened, the Observation becomes the current observation on the current thread. Downstream instrumentation can retrieve the current observation to add information or create child Observations.

Example:

~~~java
Observation.createNotStarted(
        "order.submit",
        observationRegistry
    )
    .observe(() -> {
        paymentService.authorize(command);
        inventoryService.reserve(command);
    });
~~~

Observations created while the parent scope is open can be linked with the current context depending on the API and handlers. This is useful for preserving the relationship between processing steps of the same activity.

Scopes are thread-bound. If a synchronous code block calls other methods on the same thread, the current observation can be seen within that range. When switching to an executor or another thread, context does not automatically propagate in all cases; an appropriate context propagation mechanism is required.

### Nested Scopes

A child Observation can be opened while a parent Observation is active:

~~~java
Observation.createNotStarted(
        "order.submit",
        observationRegistry
    )
    .observe(() -> {
        Observation.createNotStarted(
                "payment.authorize",
                observationRegistry
            )
            .observe(() -> paymentService.authorize(command));

        Observation.createNotStarted(
                "inventory.reserve",
                observationRegistry
            )
            .observe(() -> inventoryService.reserve(command));
    });
~~~

With a tracing handler, child Observations can become child spans of the parent span if context propagation and the tracing handler are configured. With a metrics handler, each Observation can create meters according to the corresponding convention; names and tags must be designed so they do not increase cardinality uncontrollably.

Do not create a new Observation for every tiny helper method. Choose operationally meaningful boundaries such as processing an order, authorizing a payment, or reserving inventory.

## Handling Exceptions Properly in the Lifecycle

### observe Automatically Manages Errors in Synchronous Blocks

With `observe`, there is no need to write `catch`/`finally` yourself just to stop the Observation:

~~~java
Result result = Observation.createNotStarted(
        "report.generate",
        observationRegistry
    )
    .observe(() -> reportService.generate());
~~~

If `generate` throws a `RuntimeException`, the Observation API can record the error for handlers and terminate the lifecycle, then rethrow the exception for the caller to handle. Do not swallow exceptions just to make metrics record success.

If outcomes need to be classified into `success`, `failure`, or `timeout`, add an appropriate low-cardinality key-value. You must determine how to attach the outcome once the result is known. Do not put exception messages or stack traces into low-cardinality key-values.

### Using Manual Lifecycle When Control Is Needed

When extra processing is needed in `catch` or `finally`, you can manage it manually:

~~~java
Observation observation = Observation.createNotStarted(
    "report.generate",
    observationRegistry
).start();

try (Observation.Scope scope = observation.openScope()) {
    reportService.generate();
} catch (RuntimeException | Error ex) {
    observation.error(ex);
    throw ex;
} finally {
    observation.stop();
}
~~~

Do not call `observation.error(null)` on the success branch. Do not call `stop` before the code block actually completes. If an exception has been handled and is no longer considered an operation failure, deciding whether to record an error must follow business semantics.

If you use `observe` and also catch exceptions outside to call `error` again, duplicate error recording can occur. Use only one lifecycle management mechanism per Observation.

## Low-Cardinality and High-Cardinality Key-Values

`Observation.Context` can carry attributes used by handlers in different ways. For metrics, key-values need a finite set of values to avoid creating too many meters or time series.

### Low-Cardinality Key-Value

Use `lowCardinalityKeyValue` for classification dimensions with a small, stable number of values:

~~~java
Observation.createNotStarted(
        "payment.authorize",
        observationRegistry
    )
    .lowCardinalityKeyValue("payment.type", "card")
    .lowCardinalityKeyValue("outcome", "success")
    .observe(() -> paymentService.authorize(command));
~~~

Examples of valid values:

- `payment.type`: `card`, `bank_transfer`, `wallet`.
- `outcome`: `success`, `failure`, `timeout`.
- `operation`: `create`, `update`, `cancel`.
- `region`: predefined deployment regions.

These values can be used as metric tags according to conventions/handlers. The number of possible values must be bounded.

### High-Cardinality Key-Value

Use `highCardinalityKeyValue` for attributes with diverse or unique values when tracing handlers need to retain them:

~~~java
Observation.createNotStarted(
        "payment.authorize",
        observationRegistry
    )
    .lowCardinalityKeyValue("payment.type", "card")
    .highCardinalityKeyValue("payment.reference", paymentReference)
    .observe(() -> paymentService.authorize(command));
~~~

`payment.reference` can be useful when looking up a specific trace, but it is unsuitable as a metric tag. Default metrics handlers are designed to avoid turning high-cardinality values into metric dimensions; tracing handlers can keep them as span attributes.

Do not put passwords, tokens, card data, emails, or sensitive personal data into an Observation context simply because it is high-cardinality. High-cardinality does not mean sensitive data is permitted. Record only necessary, safe attributes with appropriate protection policies.

## ObservationRegistry and ObservationHandler

### Registry Is the Coordination Point

`ObservationRegistry` manages the current observation and the list of handlers. When an Observation starts, opens a scope, records an error, or stops, the registry coordinates the lifecycle across registered handlers.

In Spring Boot, `ObservationRegistry` is normally auto-configured when Actuator and appropriate integrations are present. Metrics handlers and tracing handlers are registered based on dependencies and configuration. Therefore, when an application uses Spring Boot, inject the `ObservationRegistry` provided by the context instead of creating a new registry in every service.

Example:

~~~java
@Service
public class InventoryService {

    private final ObservationRegistry observationRegistry;

    public InventoryService(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    public InventoryResult reconcile() {
        return Observation.createNotStarted(
                "inventory.reconcile",
                observationRegistry
            )
            .observe(this::doReconcile);
    }

    private InventoryResult doReconcile() {
        // Synchronous processing.
        return InventoryResult.success();
    }
}
~~~

In the example, the registry is injected and shared. Do not create a new `ObservationRegistry` on each invocation because a new registry may lack metrics/tracing handlers and will not share context with the rest of the application.

### Handler Decides Which Signals Are Produced

An Observation can be consumed by multiple handlers. A metrics handler can convert the lifecycle into a Timer or corresponding meter; a tracing handler can create a span; other handlers can process logging or context.

If no matching handler is present, an Observation does not automatically turn into a metric. When investigating why a metric does not appear, check:

1. Is the injected `ObservationRegistry` the Spring context's registry?
2. Is `MeterObservationHandler` or the corresponding metrics handler registered?
3. Does a handler, filter, or convention drop the Observation?
4. Was the Observation started and stopped?
5. Are names and key-values mapped correctly by the convention?
6. Does a `MeterFilter` reject the meter created by the handler?
7. Is the registry exporter sending data to the backend?

Do not add duplicate metrics handlers if Spring Boot already auto-registers one. Two handlers recording the same Observation can create duplicate meters or record twice.

## Naming and Conventions for Observation

Observation names should be short, stable, and descriptive of the activity. For example:

- `inventory.reconcile`
- `payment.authorize`
- `order.submit`
- `catalog.product.lookup`

Do not include dynamic data in the name. One Observation per product ID or request ID increases the number of meter/span names and makes aggregation difficult.

`ObservationConvention` can customize the names and key-values used for metrics/traces under unified rules. When an application has multiple services or multiple Observation groups, conventions prevent each component from naming and tagging differently.

If using `ObservationDocumentation` or conventions provided by the framework, keep names and low-cardinality dimensions consistent. Do not arbitrarily change conventions across versions if dashboards and alerts depend on the generated metric names.

## When to Use observe and When to Use Timer?

| Situation | Appropriate choice |
|---|---|
| Measure duration of a synchronous lambda, only Timer needed | `Timer.record` |
| Measure activity needing both metrics and tracing | `Observation.observe` |
| Need current observation for nested calls | Observation with scope |
| Need to attach low/high-cardinality context | Observation |
| Need to separate manual start and stop timing | `Timer.Sample` or Observation lifecycle as needed |
| Only need to count an event | `Counter` |
| Need to measure current state | `Gauge` |

Observation does not replace all meters. `Counter` and `Gauge` remain direct choices for simple quantities. Observation is valuable when a shared lifecycle and context are needed across multiple handlers.

For synchronous blocks, `observe(...)` wraps the exact code passed in. If a method returns before an async task finishes, `observe` ends according to the lifecycle of the executed block; it does not by default track all work submitted to another thread.

## Testing Observation.observe

### Testing Lifecycle and Return Value

A test should verify that the code block executes once, the result is returned, and exceptions propagate to the caller on error.

Example:

~~~java
String result = Observation.createNotStarted(
        "test.operation",
        observationRegistry
    )
    .observe(() -> {
        invocationCounter.incrementAndGet();
        return "done";
    });

assertThat(result).isEqualTo("done");
assertThat(invocationCounter).hasValue(1);
~~~

An exception test can be added:

~~~java
assertThrows(IllegalStateException.class, () ->
    Observation.createNotStarted(
            "test.operation",
            observationRegistry
        )
        .observe(() -> {
            throw new IllegalStateException("failed");
        })
);
~~~

In addition to verifying the exception, use a test handler or metrics handler to verify the error/stop lifecycle was emitted as expected.

### Testing the Metric Handler

In Spring Boot integration tests, inject `ObservationRegistry` and `MeterRegistry` from the application context. Execute the Observation via `observe`, then inspect the meter by the name and convention configured by the project version.

If constructing a registry manually in a test, you must register the corresponding metrics handler. An empty `ObservationRegistry` does not automatically create a Timer just because the test called `observe`.

Check that count, total time, and tags have the right semantics. For actual durations, verify count and that duration is positive or within a reasonable range rather than asserting an exact duration.

### Testing Scope and Context

You can register a test `ObservationHandler` to verify:

- The handler receives the start event.
- Current observation exists inside the scope.
- Scope is closed after the code block finishes.
- Error is recorded when the code block throws an exception.
- Stop is always called.
- Nested Observations have the right context relationship.

For applications with executors or async boundaries, test context propagation separately. A synchronous test on a single thread does not prove context automatically propagates across all executors.

## Common Mistakes

**Assuming calling observe automatically creates a Timer.** Observation needs an appropriate metrics handler. A registry without a handler creates no meters.

**Creating a new ObservationRegistry in every method.** A new registry may lack handlers and will not share context with Spring Boot. Inject the registry from the application context.

**Calling start/stop manually inside observe.** `observe` already manages the lifecycle. Choose either `observe` or manual lifecycle per Observation.

**Forgetting to close Scope or call stop on exception.** Use try-with-resources for `Scope` and `finally` for `stop` in manual lifecycles.

**Confusing scope with async context propagation.** A scope is usually tied to the current thread. Crossing executors or reactive boundaries requires proper context propagation.

**Putting unique IDs into low-cardinality key-values.** This can inflate metric cardinality. Use high-cardinality attributes for traces when appropriate and safe.

**Writing sensitive data into high-cardinality key-values.** Trace attributes are still sent to backends and must comply with data protection policies.

**Measuring async submission time instead of completion time.** Synchronous `observe` finishes when the block returns. Measuring the full async lifecycle requires tracking completion.

**Creating Observations for every small helper.** Too many Observations complicate traces and produce redundant metrics. Choose operationally meaningful boundaries.

**Registering a metrics handler duplicating auto-configuration.** Can record duplicate meters. Check existing handlers before adding.

## Checklist for Using observe on Synchronous Code Blocks

Before adding an Observation to a piece of code, verify:

1. Is the Observation name stable and clearly descriptive of the activity?
2. Does the code block passed to `observe` match the exact boundary to measure?
3. Is `ObservationRegistry` injected from the Spring context?
4. Are appropriate metrics/tracing handlers registered?
5. Is the code block returning a result observed and returned properly?
6. Are exceptions recorded and then propagated?
7. If using manual lifecycle, is `Scope` closed and is `stop` inside `finally`?
8. Do nested calls need the current observation and scope?
9. Does context need to propagate across executors or other threads?
10. Do low-cardinality key-values have a finite set of values?
11. Are high-cardinality attributes safe and used only when needed?
12. Do tests verify handlers, meters, and lifecycle rather than just verifying the method ran?

## Conclusion

`Observation.observe(...)` is a convenient way to manage the lifecycle of a synchronous code block. It wraps the operation, opens a scope during execution, records errors when needed, and stops the Observation when the code block completes. When fine-grained control is needed, you can manage it manually with `start`, `openScope`, `error`, and `stop`; `Scope` must be closed and `stop` must always run.

Observations only produce metrics or traces when `ObservationRegistry` has corresponding handlers. Inject the registry managed by Spring Boot, choose stable names and low-cardinality key-values, avoid sensitive data, and test both the lifecycle and the generated meters. Use `Timer` directly for simple duration measurements; use `Observation` when a shared lifecycle and context across multiple handlers are needed.
