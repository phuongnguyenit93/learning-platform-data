# Creation, Start, Stop Lifecycle, and the No-Op Observation State

Micrometer Observation describes a unit of work that needs to be observed, such as processing an order, calling a remote service, or reading data from a cache. An observation has a lifecycle from creation, start, running within the current scope, emitting events or errors, up to stopping. Handlers registered on `ObservationRegistry` react to these milestones to produce metrics, traces, or custom behavior.

The API allows two usage styles. For straightforward work, `observe(...)` automatically manages start, scope, error, and stop. When you need control over individual milestones, you can create an unstarted observation, call `start()`, open a `Scope`, report errors with `error(...)`, and always call `stop()` in `finally`.

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, understanding the lifecycle properly ensures timers are recorded once, trace context is attached accurately during execution, exceptions are reflected on the observation, and scope resources are not leaked. An observation disabled by a predicate still allows business code to run normally; only the observation part turns into a no-op.

## 1. States and Milestones in the Lifecycle

The observation lifecycle and the scope lifecycle are related but are two separate concepts:

```mermaid
stateDiagram-v2
    state "Observation" as O {
        [*] --> Created
        Created --> Started: start()
        Started --> Stopped: stop()
    }
    state "Scope" as S {
        [*] --> ScopeClosed
        ScopeClosed --> ScopeOpen: openScope()
        ScopeOpen --> ScopeClosed: close()
    }
```

| Milestone | API | Meaning |
| --- | --- | --- |
| Create | `Observation.createNotStarted(...)` | Creates the observation and context without emitting the start lifecycle |
| Start | `start()` | Starts measurement and invokes handler `onStart` |
| Open scope | `openScope()` | Sets the observation as the current observation in the execution context, usually ThreadLocal-based |
| Emit event | `event(...)` | Signals an event occurring during observation |
| Report error | `error(Throwable)` | Attaches the exception to the context and notifies handler `onError` |
| Close scope | `Scope.close()` | Restores the previous observation and cleans up the scope-bound context |
| Stop | `stop()` | Completes the observation; filters run before handler `onStop` |

`Scope.close()` does not stop the observation. Likewise, `Observation.stop()` does not replace closing the scope. When controlling the lifecycle manually, close the scope first and then stop the observation.

## 2. Creating an Unstarted Observation

The commonly used factory is `Observation.createNotStarted(name, registry)`. The observation name should be stable and describe the operation, without containing request IDs or business object IDs:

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

    public void process(OrderCommand command) {
        Observation.createNotStarted("orders.process", observationRegistry)
                .lowCardinalityKeyValue("channel", command.channel())
                .observe(() -> processOrder(command));
    }

    private void processOrder(OrderCommand command) {
        // Business processing.
    }
}
```

`createNotStarted` allows adding metadata before calling `start()`. This is essential for handlers that create meters reflecting active state, because tags required on that meter must be ready before the handler receives `onStart`.

If a custom context is needed, you can pass a supplier:

```java
Observation.createNotStarted(
        "payment.authorize",
        () -> new PaymentObservationContext(paymentMethod),
        observationRegistry);
```

The supplier creates an `Observation.Context` tailored to the operation type. The context is where data shared between instrumentation and handlers is stored, such as request/response, exception, state, or internal data used to build spans. Avoid using the context as a store for long-lived business state.

## 3. Starting with start()

`start()` transitions the observation from the created state to the running state. Handlers supporting the corresponding context receive the `onStart` callback. For a metrics handler, this is when tracking in-flight work can begin; for a tracing handler, a span may be created and placed in scope depending on configuration.

```java
Observation observation = Observation.createNotStarted(
        "inventory.reserve", observationRegistry)
        .lowCardinalityKeyValue("warehouse", "primary");

observation.start();
try {
    reserveStock();
} catch (RuntimeException ex) {
    observation.error(ex);
    throw ex;
} finally {
    observation.stop();
}
```

The minimal example above starts and stops the observation, without opening a scope. If APIs called inside need to read the current observation or need trace context in ThreadLocal, open a scope as shown in the next section.

You can use `Observation.start(name, registry)` as a shorthand factory when you do not need to add metadata before starting. If you need to attach key-values or context before `onStart`, create with `createNotStarted`, add metadata, and then call `start()`.

## 4. Scope and Current Observation

`openScope()` sets the observation as the current observation in the execution context. Nested components can read the current observation or the trace context attached by handlers. When leaving the processing block, `close()` must be called to restore the previous observation.

```java
Observation observation = Observation.createNotStarted(
        "orders.process", observationRegistry)
        .lowCardinalityKeyValue("channel", "web");

observation.start();
try (Observation.Scope scope = observation.openScope()) {
    validateOrder();
    reserveInventory();
    saveOrder();
} finally {
    observation.stop();
}
```

`Observation.Scope` implements `AutoCloseable`, so try-with-resources ensures the scope is closed even when code throws an exception. When scopes are nested, closing the inner scope restores the outer observation rather than clearing the entire context.

A scope is typically bound to the current thread. Do not keep a scope open while switching to another thread or crossing a reactive boundary without a context propagation mechanism. With `Executor`, Reactor, or async APIs, use your application's appropriate context propagation mechanism; do not assume ThreadLocal automatically follows a task to a new thread.

## 5. Closing Scope Does Not Mean Stopping Observation

A scope only determines which observation is currently active within an execution block. An observation can open and close multiple scopes during a single lifecycle, for example temporarily leaving the context and reopening it in a subsequent processing segment on the same thread.

| Action | Impact on observation | Impact on scope |
| --- | --- | --- |
| `start()` | Starts the lifecycle | Does not automatically open a scope in all cases |
| `openScope()` | Does not end or recreate the observation | Sets the observation as current |
| `Scope.close()` | Observation may still be running | Restores previous context |
| `stop()` | Completes the lifecycle and invokes `onStop` | Does not replace closing an open scope |

A common mistake is calling `stop()` while a scope is still open. Handlers may end the span/timer, yet the ThreadLocal context remains attached until the scope closes, causing the next operation on that thread to pick up the wrong context. Always structure code so the scope closes before `stop()` runs.

## 6. Reporting Errors with error() and Preserving Exceptions

`error(Throwable)` records the exception in `Observation.Context` and notifies handler `onError`. This method does not rethrow the exception itself, nor does it replace application error handling. If you need to preserve exception-throwing behavior, call `error(ex)` and then rethrow the exception.

```java
Observation observation = Observation.createNotStarted(
        "payment.authorize", observationRegistry);

observation.start();
try (Observation.Scope scope = observation.openScope()) {
    paymentGateway.authorize(command);
} catch (RuntimeException ex) {
    observation.error(ex);
    throw ex;
} finally {
    observation.stop();
}
```

`error(...)` is a signal to the observability system. The application still decides whether the exception propagates upward, is converted into a business result, or is handled locally. If code catches an exception internally without calling `observation.error(ex)`, handlers cannot automatically know an error occurred solely from the method returning normally.

Do not record full exception messages or sensitive data as tags. Metrics should use low-cardinality error groupings; traces or logs can retain technical details according to system security and storage policies.

## 7. Emitting Events During Observation

`event(...)` records a meaningful event during an observation's lifecycle, such as a cache hit, a fallback being triggered, or a workflow step completing. Handlers can turn events into counters, span events, or logs depending on configuration.

```java
Observation observation = Observation.createNotStarted("catalog.lookup", observationRegistry);
observation.observe(() -> {
    if (cache.contains(key)) {
        observation.event(Observation.Event.of("cache.hit"));
        useCatalog(cache.get(key));
    } else {
        observation.event(Observation.Event.of("cache.miss"));
        useCatalog(repository.find(key));
    }
});
```

An event describes something happening within an observation; it does not create a new observation and does not stop the current observation. Event names should be stable with a finite number of event types. Do not put IDs or dynamic content into event names, because the name often becomes part of a metric name or span event.

With `DefaultMeterObservationHandler`, an event can create a counter formatted as `<observation-name>.<event-name>`. The timer for the whole observation is recorded when `stop()` runs. Thus, the event counter and the timer answer two different questions: how many times a specific event occurred and how long the entire operation took.

## 8. Using observe() to Manage Lifecycle Automatically

For most synchronous code, `observe(...)` is the shorter and less error-prone option. Micrometer performs these steps automatically:

1. Start the observation.
2. Open a scope and set the observation as current.
3. Run the lambda.
4. If the lambda throws an error, attach the error to the observation and propagate the error out.
5. Close the scope.
6. Stop the observation.

Example:

```java
Observation.createNotStarted("orders.process", observationRegistry)
        .lowCardinalityKeyValue("channel", "web")
        .observe(() -> processOrder(command));
```

When using `observe`, do not manually call `start()` or `stop()` on the same observation. Using both the automatic wrapper and manual stopping can terminate the lifecycle twice or cause handlers to receive callbacks out of order.

For operations that throw checked exceptions, you can use `observeChecked(...)`:

```java
Observation.createNotStarted("remote.call", observationRegistry)
        .observeChecked(() -> {
            String response = httpClient.execute(request);
            processResponse(response);
        });
```

`observeChecked` allows the lambda to throw checked exceptions via the API's generic type parameter while still managing start, scope, error, and stop. Use it when you want to preserve the exception signature of an I/O library instead of wrapping exceptions solely to fit `Runnable` or `Supplier`.

## 9. Using Manual Lifecycle When Per-Milestone Control Is Needed

Some operations need to attach data after starting, emit multiple events, or manage scopes separately. In those cases, you can control the lifecycle directly:

```java
public void importFile() throws Exception {
    Observation observation = Observation.createNotStarted(
            "file.import", observationRegistry)
            .lowCardinalityKeyValue("format", "csv");

    observation.start();
    try (Observation.Scope scope = observation.openScope()) {
        observation.event(Observation.Event.of("file.read.started"));
        readFile();

        observation.event(Observation.Event.of("file.parse.started"));
        parseFile();

        observation.event(Observation.Event.of("file.persist.started"));
        persistRecords();
    } catch (Exception ex) {
        observation.error(ex);
        throw ex;
    } finally {
        observation.stop();
    }
}
```

This pattern ensures the scope closes before `stop()` is called. If multiple exception types exist, still report one final or meaningful representative exception for the observation. Avoid calling `error()` multiple times for the same exception propagating through multiple layers if that causes handlers to record duplicates.

## 10. What Is a No-Op Observation?

A no-op observation is an object that preserves the same API without emitting lifecycle callbacks to produce metrics, traces, or handler side effects. It can be used when:

- The application uses `ObservationRegistry.NOOP`.
- An `ObservationPredicate` rejects the observation by name or context.
- The registry is configured to ignore an unnecessary observation group.

Example of a predicate rejecting debug observations:

```java
ObservationRegistry registry = ObservationRegistry.create();
registry.observationConfig().observationPredicate(
        (name, context) -> name == null || !name.startsWith("internal.debug."));

Observation observation = Observation.start("internal.debug.cache", registry);
if (observation.isNoop()) {
    // Observation has been excluded from handler lifecycle.
}
```

When a predicate returns `false`, Micrometer supplies a no-op observation. Operations such as `start`, `openScope`, `event`, `error`, and `stop` do not create actual observation activity. However, when using `observe(() -> businessWork())`, the business lambda still runs; a predicate only turns off observation, and must not be used as a mechanism to skip business work.

No-op reduces overhead when an observation is disabled by policy. Instrumentation code can still maintain a single uniform execution path without scattering `if (enabled)` around every business call.

## 11. When Predicates Apply and How They Filter by Context

`ObservationPredicate` receives a name and context and returns `true` if the observation is allowed to operate. Returning `false` creates a no-op observation. Predicates are suitable for skipping groups of observations with high cost or low operational value.

Example filtering by name:

```java
registry.observationConfig().observationPredicate(
        (name, context) -> !"cache.internal.refresh".equals(name));
```

If filtering by a custom context is needed, create the context first and inspect its properties:

```java
registry.observationConfig().observationPredicate((name, context) -> {
    if (name == null) {
        return true;
    }
    if (context instanceof BatchObservationContext batch) {
        return !batch.isDryRun();
    }
    return true;
});
```

If multiple predicates exist, an observation is permitted only when all conditions accept it. Avoid predicates that depend on high-cardinality dynamic data or state that mutates mid-lifecycle. A predicate is an observation on/off policy, not a business outcome filter.

## 12. Which Callbacks Do Handlers Receive?

`ObservationHandler` can react to lifecycle milestones. A handler is invoked only when `supportsContext(...)` accepts the observation's context type:

| Callback | Invocation point | Example work |
| --- | --- | --- |
| `onStart` | On `start()` | Start timer or span |
| `onScopeOpened` | When opening scope | Attach trace/span to ThreadLocal or MDC |
| `onScopeClosed` | When closing scope | Restore or clear thread-local context |
| `onEvent` | On `event(...)` | Add span event or increment counter |
| `onError` | On `error(...)` | Attach exception to span or log |
| `onStop` | On `stop()` | Finish timer or span |

Example handler recording lifecycle events for inspection:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;

public class LifecycleLoggingHandler
        implements ObservationHandler<Observation.Context> {

    @Override
    public void onStart(Observation.Context context) {
        System.out.println("START " + context.getClass().getSimpleName());
    }

    @Override
    public void onError(Observation.Context context) {
        System.out.println("ERROR " + context.getError());
    }

    @Override
    public void onEvent(Observation.Event event, Observation.Context context) {
        System.out.println("EVENT " + event.getName());
    }

    @Override
    public void onStop(Observation.Context context) {
        System.out.println("STOP " + context.getClass().getSimpleName());
    }

    @Override
    public boolean supportsContext(Observation.Context context) {
        return true;
    }
}
```

Registering the handler on the registry:

```java
registry.observationConfig().observationHandler(
        new LifecycleLoggingHandler());
```

In production applications, use a logger instead of `System.out`, and avoid logging sensitive content. Handlers should execute quickly and not perform prolonged synchronous I/O on the business thread.

## 13. ObservationFilter Runs Before Stop

When `stop()` is called, `ObservationFilter` instances are applied to the context before handlers receive `onStop`. This allows enriching or normalizing metadata at a time when processing results are available.

Example adding outcome if business code stored the result in the context:

```java
registry.observationConfig().observationFilter(context -> {
    if (context.getError() != null) {
        context.addLowCardinalityKeyValue(
                io.micrometer.common.KeyValue.of("outcome", "error"));
    }
    return context;
});
```

Filters should keep the set of key-values stable and not overwrite existing metadata unintentionally. If a handler creates a `LongTaskTimer` right at `onStart`, tags added after start time cannot appear on that active meter; they can still appear on the regular timer recorded at `onStop`.

## 14. How Observations Become Metrics

When `DefaultMeterObservationHandler` is registered, the observation lifecycle is translated into meters:

| Event | Meter created or updated |
| --- | --- |
| `start()` and `stop()` | Timer named after the observation, recording duration on stop |
| `event(Event.of("cache.hit"))` | Counter named `<observation-name>.cache.hit` |
| `start()` with LongTaskTimer enabled | LongTaskTimer tracking the number of active observations |

The Timer typically receives low-cardinality key-values and an `error` tag describing the exception class or `none`. High-cardinality key-values do not become meter tags. `LongTaskTimer` is not enabled by default in the standard handler; if enabled, it receives only the low-cardinality key-values already present at start time.

Example verifying timer and event counter:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

MeterRegistry meterRegistry = createMeterRegistry();
ObservationRegistry observationRegistry = ObservationRegistry.create();
observationRegistry.observationConfig().observationHandler(
        DefaultMeterObservationHandler.builder(meterRegistry).build());

Observation observation = Observation.createNotStarted("catalog.lookup", observationRegistry)
        .lowCardinalityKeyValue("region", "ap-southeast");
observation.observe(() -> {
    observation.event(Observation.Event.of("cache.hit"));
    loadCatalog();
});
```

In the example, the `catalog.lookup` timer is recorded when the observation stops; the event creates the `catalog.lookup.cache.hit` counter. Without registering a metrics handler or having an appropriate `MeterRegistry`, Observations can still run but will not create these meters automatically.

## 15. Testing Lifecycle with SimpleMeterRegistry

You can verify the lifecycle without connecting to a backend. Register `DefaultMeterObservationHandler` with `SimpleMeterRegistry`, run an observation, and assert the timer and event counter:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;

class ObservationLifecycleTest {
    @Test
    void recordsTimerAndEventCounterWhenObservationStops() {
        try (SimpleMeterRegistry meters = new SimpleMeterRegistry()) {
            ObservationRegistry observations = ObservationRegistry.create();
            observations.observationConfig().observationHandler(
                    DefaultMeterObservationHandler.builder(meters).build());

            Observation.createNotStarted("orders.process", observations)
                    .lowCardinalityKeyValue("channel", "web")
                    .observe(() -> Observation.currentObservation().event(
                            Observation.Event.of("validated")));

            assertThat(meters.get("orders.process")
                    .tag("channel", "web")
                    .tag("error", "none")
                    .timer()
                    .count()).isEqualTo(1L);

            assertThat(meters.get("orders.process.validated")
                    .tag("channel", "web")
                    .counter()
                    .count()).isEqualTo(1.0);
        }
    }
}
```

Testing the no-op state with a predicate:

```java
@Test
void rejectedObservationDoesNotCreateMetersButStillRunsBusinessCode() {
    try (SimpleMeterRegistry meters = new SimpleMeterRegistry()) {
        ObservationRegistry observations = ObservationRegistry.create();
        observations.observationConfig()
                .observationHandler(DefaultMeterObservationHandler.builder(meters).build())
                .observationPredicate((name, context) ->
                        name == null || !name.startsWith("internal."));

        AtomicInteger executions = new AtomicInteger();
        Observation.createNotStarted("internal.debug", observations)
                .observe(() -> executions.incrementAndGet());

        assertThat(executions.get()).isEqualTo(1);
        assertThat(meters.find("internal.debug").timer()).isNull();
    }
}
```

The second test confirms the predicate only excludes observation; the business lambda still executes. You can add an exception test to verify the `error` tag appears and the exception still propagates out.

## 16. Common Mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Creating an observation without calling `start()` or `observe()` | Handlers do not receive start/stop lifecycle | Use `observe()` or manage the full manual lifecycle |
| Calling `stop()` while forgetting to close scope | Context may remain bound to the thread | Use try-with-resources and close scope before stop |
| Thinking `Scope.close()` stops the observation | Timer/span is not completed | Call `stop()` separately in `finally` |
| Not calling `error(ex)` when manually managing lifecycle | Handlers do not know the observation had an error | Report error before rethrowing the exception |
| Calling `error(ex)` and accidentally swallowing the exception | Business behavior changes | Explicitly decide whether the exception propagates or is handled locally |
| Using `observe()` and manually calling `stop()` | Lifecycle is terminated twice | Choose either the automatic wrapper or manual lifecycle |
| Predicate returns false yet expecting a timer to appear | Observation becomes no-op | Check predicate conditions and enable/disable policy |
| Using no-op as a condition to skip business work | Business logic does not execute if wrapper is miswritten | Skip only observation; still run the work lambda |
| Keeping scope across a thread switch | Current observation or trace context is lost/corrupted | Use context propagation for async/reactive |
| Adding tags after start while expecting LongTaskTimer to have them | Active meter was already created before the tag appeared | Add low-cardinality key-values before start |
| Using high-cardinality key-values as metric tags | Cardinality grows uncontrollably | Use low-cardinality for metrics; high-cardinality for traces |

## 17. Implementation Workflow

When instrumenting an operation with Observation, follow this sequence:

1. Identify the start and end boundaries of the operation.
2. Choose a stable observation name and appropriate context.
3. Add low-cardinality key-values before `start()` if they need to be on active meters.
4. Use `observe()` or `observeChecked()` for straightforward processing blocks.
5. Use manual lifecycle only when separate control over start, scope, events, or stop is needed.
6. Close `Scope` with try-with-resources and call `stop()` in `finally`.
7. Call `error(ex)` when managing lifecycle manually and wanting handlers to record exceptions.
8. Emit events with stable names for business/technical milestones needing observation.
9. Check predicates to understand when an observation becomes no-op.
10. Verify handlers are registered to turn observations into timers, counters, or spans.
11. Test success, error, event, scope cleanup, and no-op behavior.

An Observation has its own lifecycle and a Scope has its own lifecycle. `start()` begins measurement, `openScope()` sets the current context, `close()` restores context, and `stop()` completes the observation. `observe()` encapsulates this sequence for common cases. When a predicate rejects an observation, business code still runs, while handlers do not create metrics or traces for that observation. Mastering these boundaries keeps instrumentation safe with exceptions, nested calls, and asynchronous processing.

## References

- [Micrometer 1.18: Observation Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html)
- [Micrometer 1.18: Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html)
- [Micrometer 1.18: Instrumenting code with Observation](https://docs.micrometer.io/micrometer/reference/observation/instrumenting.html)
