# `Observation.Context` to Hold State for Observation

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, Micrometer Observation describes an operation being monitored and emits events along that operation's lifecycle. `Observation.Context` is a mutable state container attached to an Observation. Instrumentation code can put data into the context; `ObservationHandler` instances read that data back at points such as start, error, event, or stop.

The context helps pass data between executing code and handlers without manually creating static variables or using `ThreadLocal` for individual values. It also holds standard Observation metadata such as name, contextual name, error, and key values. Internal data in the context must be distinguished from low-cardinality/high-cardinality key values: internal data does not automatically become a metric tag, whereas key values are used by handlers according to each signal type's policy.

## 1. Where Does Observation.Context Live?

An Observation is created from an `ObservationRegistry` together with an `Observation.Context`. When the Observation emits lifecycle events, the registry invokes handlers supporting that context type and passes the same context to the handlers. Therefore, data added before or during observation can be read at a later stage.

```mermaid
flowchart TD
    A[Instrumentation code] --> B[Create Observation]
    B --> C[Observation.Context]
    C --> D[Store domain state and metadata]
    B --> E[Observation lifecycle]
    E --> F[onStart]
    E --> G[onError / onEvent]
    E --> H[onStop]
    C --> F
    C --> G
    C --> H
    F --> I[ObservationHandler]
    G --> I
    H --> I
```

`Observation.Context` is a mutable object with a map-like structure. It is attached to a specific Observation and passed to handlers throughout the lifecycle. A handler can read data placed into the context by instrumentation without needing to know how business code obtained that data.

## 2. What Kinds of Information Does Context Store?

Information in the context can be divided into two broad groups:

1. **State for instrumentation/handlers:** business objects, normalized results, status flags, summarized request information, or temporary data needed in later callbacks.
2. **Observation metadata:** Observation name, contextual name, error, parent Observation, and low/high-cardinality key values.

For example, when measuring an order processing operation, code can store an `OrderSummary` in the context so a handler can write an audit entry or add metadata when the Observation ends. The handler does not need to access the repository again.

The context is not a durable data store. It exists only for the Observation lifecycle and serves coordination between instrumentation and handlers. Do not use the context to store data that needs to survive after the request finishes or as an authoritative business data source.

## 3. Using put/get to Pass Internal State

`Observation.Context` provides map-like operations such as `put(key, value)`, `get(key)`, `getRequired(key)`, and `remove(key)`. Keys can be objects; using a class as a key helps reduce name collisions and keeps data types clear.

```java
import io.micrometer.observation.Observation;

Observation.Context context = new Observation.Context()
    .put(OrderSummary.class, new OrderSummary("order-42", 3));

OrderSummary summary = context.get(OrderSummary.class);
```

`get()` returns `null` if the key does not exist yet. `getRequired()` is suitable when missing data is a programming error and should fail explicitly. `remove()` removes a value from the context when it is no longer needed.

Prefer strongly typed keys, such as `OrderSummary.class` or an internal enum. If using strings as keys, centralize constant definitions to avoid typos and collisions between components.

## 4. Distinguishing put/get Data from Key Values

This is the most important distinction when using `Observation.Context`:

| Storage method | Purpose | Automatically becomes a metric tag? | Readable by handler? |
| --- | --- | --- | --- |
| `context.put(key, value)` | Internal state or objects passed between callbacks | No | Yes, via `get()` |
| `addLowCardinalityKeyValue(...)` | Metadata with a finite set of values | Typically used as a metric tag | Yes |
| `addHighCardinalityKeyValue(...)` | Metadata that can have many unique values, suited for trace lookup | Not used as a metric tag by default | Yes |

Example:

```java
Observation.Context context = new Observation.Context()
    .put(OrderSummary.class, summary);

Observation observation = Observation.createNotStarted(
    "orders.process", () -> context, observationRegistry);

observation.lowCardinalityKeyValue("order.type", "standard");
observation.highCardinalityKeyValue("order.id", summary.id());
```

`OrderSummary` is internal data for handlers. `order.type` is low-cardinality metadata that can become a metric tag. `order.id` is high-cardinality metadata, which can be useful in traces but should not become a metric label. Merely calling `put()` does not make values appear on dashboards automatically.

## 5. Creating a Dedicated Context for Each Observation Type

When instrumentation needs multiple fields with business meaning, you can subclass `Observation.Context` instead of using an unstructured map:

```java
import io.micrometer.observation.Observation;

public final class OrderObservationContext extends Observation.Context {
    private final String orderType;
    private final String channel;
    private String result;

    public OrderObservationContext(String orderType, String channel) {
        this.orderType = orderType;
        this.channel = channel;
    }

    public String getOrderType() {
        return orderType;
    }

    public String getChannel() {
        return channel;
    }

    public String getResult() {
        return result;
    }

    public void setResult(String result) {
        this.result = result;
    }
}
```

Typed fields allow instrumentation and handlers to communicate through a clear API. `orderType` and `channel` can serve as data for a convention to create low-cardinality key values; `result` can be updated when the operation completes and then read in `onStop`.

A new context should be created for each Observation. Do not reuse the same instance across multiple concurrent requests or Observations, because mutable fields can be overwritten and cause handlers to read data from another operation by mistake.

## 6. Attaching Context When Creating an Observation

You can pass a context via a supplier to `Observation.createNotStarted(...)`. The supplier ensures the context is created right when the Observation is created and makes clear that the context object belongs to that observation instance:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class OrderProcessor {
    private final ObservationRegistry observationRegistry;
    private final OrderRepository repository;

    public OrderProcessor(
            ObservationRegistry observationRegistry,
            OrderRepository repository) {
        this.observationRegistry = observationRegistry;
        this.repository = repository;
    }

    public Order process(OrderCommand command) {
        OrderObservationContext context = new OrderObservationContext(
            command.type(), command.channel());

        Observation observation = Observation.createNotStarted(
            "orders.process", () -> context, observationRegistry);

        return observation
            .lowCardinalityKeyValue("order.type", context.getOrderType())
            .lowCardinalityKeyValue("channel", context.getChannel())
            .observe(() -> {
                Order order = repository.save(Order.from(command));
                context.setResult("success");
                return order;
            });
    }
}
```

Handlers receive the exact `OrderObservationContext` and can read `result` after logic completes. If the repository throws an exception before `result` is set, handlers will see `null`; you can set an error status in a catch branch or let handlers rely on `context.getError()`.

There is no need to open a scope manually if you only want to wrap a code block: `observe(...)` manages start, scope, error, and stop for that block. When fine-grained lifecycle control is needed, you can use `start()`, `openScope()`, and `stop()`.

## 7. Handlers Reading Data from a Custom Context

`ObservationHandler` receives the context in lifecycle callbacks. A handler can restrict the context type via `supportsContext(...)` to process only matching Observations:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;

public final class OrderAuditHandler
        implements ObservationHandler<OrderObservationContext> {

    @Override
    public void onStart(OrderObservationContext context) {
        // Can read orderType/channel when Observation starts.
    }

    @Override
    public void onError(OrderObservationContext context) {
        // context.getError() contains the exception reported to the Observation.
    }

    @Override
    public void onStop(OrderObservationContext context) {
        // Can read result and internal data updated during processing.
    }

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof OrderObservationContext;
    }
}
```

Registering the handler with the registry:

```java
observationRegistry.observationConfig()
    .observationHandler(new OrderAuditHandler());
```

`supportsContext` allows one registry to hold many handlers while each handler only processes the context types it understands. Never cast every context to a custom class in a handler; that can break Observations created by other libraries.

## 8. How Context Is Used Throughout the Lifecycle

Handlers receive the context at different points in time:

| Callback | When is it called? | Data typically needed |
| --- | --- | --- |
| `onStart` | Observation starts | Metadata already available before start, information needed to initialize timer/span |
| `onScopeOpened` | Observation's scope is opened | Setting up the current context for code running inside the scope |
| `onEvent` | Observation emits an event | Status or event name and additional data |
| `onError` | Observation has an error reported | Exception and business state prior to the error |
| `onScopeClosed` | Scope is closed | Cleaning up scope/thread-bound context |
| `onStop` | Observation ends | Final outcome, duration, and finalized data |

The usual sequence is start, open/close scope around execution, optionally emit events or errors, and then stop. `onError` does not replace `onStop`; code must still end the Observation. With `observe(...)`, the API manages this part. With a manual lifecycle, you must call `error(exception)` and `stop()` properly.

## 9. Context Is Not the Same as Observation Scope or ThreadLocal

`Observation.Context` is the data container attached to an Observation. `Observation.Scope` is the mechanism for placing the current Observation into the execution context for a period of time, typically so child instrumentations can find the current parent Observation.

```java
Observation observation = Observation.start(
    "orders.process", () -> context, observationRegistry);

try (Observation.Scope scope = observation.openScope()) {
    orderService.process(command);
}
catch (RuntimeException exception) {
    observation.error(exception);
    throw exception;
}
finally {
    observation.stop();
}
```

Scopes usually rely on thread-based current context mechanisms. The context object is not a `ThreadLocal` and can be passed directly to handlers. Opening a scope does not mean every field in the context will automatically propagate to another thread.

When tasks cross an executor, scheduler, or reactive boundary, an appropriate context propagation mechanism is needed if you want to preserve the current Observation or trace parent. Do not use `Observation.Context` as an unsynchronized way to pass data across threads; pass needed data via task arguments or intentional context propagation mechanisms.

## 10. ObservationConvention Reads Context to Produce Names and Key Values

`ObservationConvention` separates metadata from lifecycle logic. The convention receives a custom context and determines the Observation name, contextual name, and low/high-cardinality key values. Thus, instrumentation only creates the context with necessary data; naming and tagging rules can be customized separately.

```java
import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationConvention;

public final class OrderObservationConvention
        implements ObservationConvention<OrderObservationContext> {

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof OrderObservationContext;
    }

    @Override
    public String getName() {
        return "orders.process";
    }

    @Override
    public String getContextualName(OrderObservationContext context) {
        return "process-order";
    }

    @Override
    public KeyValues getLowCardinalityKeyValues(
            OrderObservationContext context) {
        return KeyValues.of(
            KeyValue.of("order.type", context.getOrderType()),
            KeyValue.of("channel", context.getChannel()));
    }

    @Override
    public KeyValues getHighCardinalityKeyValues(
            OrderObservationContext context) {
        return KeyValues.empty();
    }
}
```

Instrumentation can use the convention when creating the Observation:

```java
OrderObservationContext context =
    new OrderObservationContext(command.type(), command.channel());

Observation.createNotStarted(
        new OrderObservationConvention(),
        () -> context,
        observationRegistry)
    .observe(() -> repository.save(Order.from(command)));
```

This overload accepts a convention, a supplier creating the context, and the registry. If you want the registry to select a registered `GlobalObservationConvention` when no custom convention is passed, use the overload taking both a custom convention and a default convention. Use the exact API of the Micrometer version managed by Spring Boot. The principle remains that the context supplies data, and the convention turns that data into stable metadata for the Observation.

## 11. How ObservationFilter and ObservationPredicate Affect Context

`ObservationFilter` is invoked before the Observation stops and can transform the context. It is suited for adding common metadata or normalizing values based on the context:

```java
import io.micrometer.common.KeyValue;

observationRegistry.observationConfig()
    .observationFilter(context -> {
        if (context instanceof OrderObservationContext orderContext) {
            context.addLowCardinalityKeyValue(
                KeyValue.of("order.channel", orderContext.getChannel()));
        }
        return context;
    });
```

`ObservationPredicate` decides whether to create a real Observation or use a no-op Observation based on name and context. For example, it can skip a group of operations that do not need monitoring in a test environment. Predicates should not replace access control or business logic; they only decide whether to instrument.

Filters run near stop time, so metadata added there can be used by handlers on stop. However, if a handler creates a `LongTaskTimer` right in `onStart`, tags added after start will not appear in the already-initialized active meter. Metadata needed by `onStart` handlers must be ready before calling `start()`.

## 12. Low-Cardinality and High-Cardinality Must Still Be Classified Properly

A custom context can contain more data than what should be exported to metrics. Not every field in the context should become a tag.

| Data | Appropriate storage place | Reason |
| --- | --- | --- |
| `orderType=standard\|express` | Low-cardinality key value | Controlled set of values |
| `channel=web\|mobile\|partner` | Low-cardinality key value | Useful for dashboard grouping |
| `orderId` | High-cardinality key value or log/trace | Each order can have a unique value |
| `OrderSummary` object | `context.put(...)` | Handler needs to read internal object; not a metric label |
| Exception object | `context.setError(...)` via `observation.error(...)` | Handler can classify errors; do not attach message as tag |

`DefaultMeterObservationHandler` uses low-cardinality key values to create metric tags. High-cardinality key values are excluded from default metrics because they can cause an explosion in the number of time series. Tracing handlers can use high-cardinality metadata in their own way, while still avoiding sensitive data.

## 13. Common Mistakes When Using Context

| Symptom | Cause to check |
| --- | --- |
| Handler cannot read the data | Data was put after the callback that needed to read it, wrong key used, or different context instance |
| `getRequired()` throws an error | Key was not set on all execution branches |
| Context values overwritten across requests | Reusing a mutable context across multiple concurrent Observations |
| `put()` data does not appear in Prometheus | `put/get` is only internal state, does not automatically become a low-cardinality tag |
| Metric has too many series | Putting IDs or unique values into low-cardinality key values |
| Handler runs with wrong context type | `supportsContext()` is too broad or unsafe cast |
| Handler `onStop` is not called | Observation was never stopped or manual lifecycle lacked `finally` |
| Context missing on worker thread | Confusing the context object with cross-thread scope/context propagation |
| `LongTaskTimer` missing final tags | Tags were only added after `start`, while the active meter was already created in `onStart` |

When investigating, check where the context is created, when `put()` or key values are added, `supportsContext` conditions, lifecycle order, and which handlers are actually registered in `ObservationRegistry`.

## 14. Testing Context Data and Handlers

You can test context independently with an `ObservationRegistry` and a test handler. The example below verifies that data set before starting can be read in `onStop`:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderObservationContextTest {
    @Test
    void passesContextStateToHandler() {
        ObservationRegistry registry = ObservationRegistry.create();
        AtomicReference<String> resultSeenByHandler = new AtomicReference<>();

        registry.observationConfig().observationHandler(
            new ObservationHandler<OrderObservationContext>() {
                @Override
                public void onStop(OrderObservationContext context) {
                    resultSeenByHandler.set(context.getResult());
                }

                @Override
                public boolean supportsContext(Observation.Context context) {
                    return context instanceof OrderObservationContext;
                }
            });

        OrderObservationContext context =
            new OrderObservationContext("standard", "web");

        Observation.createNotStarted(
                "orders.process", () -> context, registry)
            .observe(() -> context.setResult("success"));

        assertEquals("success", resultSeenByHandler.get());
    }
}
```

This test verifies state flow from instrumentation to the handler. If metrics need verification, additionally register `DefaultMeterObservationHandler` with `SimpleMeterRegistry` and inspect the Timer created when the Observation stops. If spans need verification, use tracing test support suited to the configured bridge.

Include tests for both success and exception paths, missing data, predicates skipping the Observation, and filters adding key values. Do not share the same custom context across multiple tests or concurrent tasks.

## 15. Context Design Principles

`Observation.Context` should hold the exact state that instrumentation and handlers need to share during a single observation. Use a typed custom context when there are multiple business fields; use `put/get` for internal data passed between callbacks; use low/high-cardinality key values specifically for metadata serving metrics and tracing.

Create a new context for each Observation, set data before the callbacks that read it, limit the size and lifetime of stored objects, and do not put secrets or large payloads into the context. Distinguish context from scope: context holds state, while scope determines the current Observation in an execution block. When crossing thread boundaries, use context propagation or pass data explicitly.

Finally, let `ObservationConvention` manage customizable names and key values, `ObservationFilter` add common metadata before stopping, `ObservationPredicate` decide whether to instrument, and `ObservationHandler` handle the lifecycle. This separation makes `Observation.Context` a structured state-exchange point without coupling business code to individual metrics or tracing backends.

## References

- [Micrometer Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html)
- [Micrometer Observation Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html)
- [Micrometer Observation API: Observation.Context](https://javadoc.io/doc/io.micrometer/micrometer-observation/latest/io/micrometer/observation/Observation.Context.html)
