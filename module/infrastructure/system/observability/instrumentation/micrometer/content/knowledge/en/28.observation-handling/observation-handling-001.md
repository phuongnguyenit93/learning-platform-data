# ObservationHandler Reacts to Lifecycle Events

Micrometer Observation separates measuring an operation from the specific actions to take when the operation starts, stops, raises an error, or emits an event. Observation describes the operation's lifecycle; ObservationRegistry holds the configuration; ObservationHandler receives callbacks to create metrics, spans, logs, or perform additional processing.

Because of this separation, the same instrumentation snippet can create a Timer when a meter handler is present, create a span when a tracing handler is present, and emit audit logs when a dedicated handler is present. Business code only needs to emit lifecycle signals once. The registry decides which handlers receive those signals.

## Objectives

After this lesson, you will be able to:

- Explain the roles of ObservationHandler and ObservationRegistry.
- Describe the onStart, onError, onEvent, onStop, onScopeOpened, and onScopeClosed callbacks.
- Distinguish the Observation lifecycle from the Scope lifecycle.
- Use Observation.Context to pass state between callbacks.
- Write a handler that supports only a single context type.
- Register multiple handlers and choose the appropriate composite.
- Understand how DefaultMeterObservationHandler creates Timers, Counters, and LongTaskTimers.
- Report errors, emit events, and close scopes properly.
- Test callbacks and troubleshoot scenarios where a handler is not invoked.

## Participants in Observation Handling

An Observation flow typically has four components:

| Component | Responsibility |
|---|---|
| Observation | Wraps an operation and emits lifecycle signals |
| ObservationRegistry | Stores handlers, predicates, filters, and conventions |
| Observation.Context | Holds shared data between instrumentation and handlers |
| ObservationHandler | Reacts to callbacks to produce telemetry or perform additional actions |

A handler does not need to know the entire business logic. It receives the context, reads the necessary data, and performs its part of the work. For example, a meter handler measures duration; a tracing handler creates a span; a custom handler can write audit events or update an in-flight counter.

~~~mermaid
flowchart TD
    A[Business code] --> B[Observation]
    B --> C[ObservationRegistry]
    C --> D{supportsContext?}
    D -->|Yes| E[ObservationHandler]
    D -->|No| F[Skip this handler]
    E --> G[Metrics]
    E --> H[Tracing]
    E --> I[Logging / audit]
~~~

An Observation can be handled by multiple handlers if they support the current context. A handler is only invoked when registered on the registry and `supportsContext` returns true.

## Observation Lifecycle and Corresponding Callbacks

The main callbacks reflect the signals sent by instrumentation:

| Signal from Observation | Handler callback | Timing |
|---|---|---|
| start() | onStart(context) | When the operation starts |
| error(exception) | onError(context) | When instrumentation reports an error |
| event(event) | onEvent(event, context) | When the operation emits an event |
| stop() | onStop(context) | When the operation completes |
| openScope() | onScopeOpened(context) | When the Observation is placed into the current scope |
| Scope.close() | onScopeClosed(context) | When the scope is closed |

The error and event signals are optional. A normal Observation may only go through start and stop. A Scope can be opened and closed multiple times while the Observation is still running.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Obs as Observation
    participant Handler as ObservationHandler
    App->>Obs: start()
    Obs->>Handler: onStart(context)
    App->>Obs: openScope()
    Obs->>Handler: onScopeOpened(context)
    App->>Obs: event(retry)
    Obs->>Handler: onEvent(event, context)
    App->>Obs: Scope.close()
    Obs->>Handler: onScopeClosed(context)
    opt On error
        App->>Obs: error(exception)
        Obs->>Handler: onError(context)
    end
    App->>Obs: stop()
    Obs->>Handler: onStop(context)
~~~

The diagram illustrates a flow with an event, a scope, and an error. In practice, events may occur multiple times; scopes may also be nested or opened/closed repeatedly. `onStop` reflects only the completion of the Observation, not the completion of an individual scope.

### onStart: initializing state for an observation

`onStart` is called when the Observation starts. Handlers typically use this callback to:

- Store the start timestamp or state needed later.
- Create a span object or start a measurement.
- Initialize information that needs to be cleaned up in `onStop`.
- Read low-cardinality key-values already present in the context.

If a handler needs to store data specific to a single Observation, place that data in `Observation.Context`. Handlers are typically singletons shared across many requests; storing the start timestamp in a handler field causes concurrent requests to overwrite each other's state.

### onError: receiving the error signal

`onError` is called when instrumentation invokes `observation.error(exception)`. The handler can read the error via `context.getError()` and:

- Record the categorized error type.
- Mark the span as errored.
- Log or attach diagnostic information.
- Set error state in the context for `onStop` to use.

`onError` does not replace `onStop`. When an operation ends due to an exception, the handler still needs to finish cleanup or record the outcome in `onStop`.

Do not put raw exception messages, payloads, or sensitive data into metric tags. If details are needed for investigation, use logs/traces with an appropriate redaction policy.

### onEvent: handling events occurring during the operation

`onEvent` receives an `Observation.Event` along with the context. An event can represent a milestone during processing, such as:

- `retry` when a retry attempt is scheduled.
- `cache.refresh` when a cache refresh begins.
- `message.acknowledged` when a message is acknowledged.
- `fallback.used` when the system uses a fallback option.

An event does not end the Observation. An operation may emit multiple events before stopping. A handler can turn events into span events, increment a Counter, or write logs as needed.

Event names should be stable and low-cardinality. Do not use event names containing request IDs, order IDs, or dynamic messages.

### onStop: completing processing

`onStop` is called when the Observation ends. This is the appropriate place to:

- Record duration or aggregate the final state.
- Close resources created by the handler in `onStart`.
- Finish the span or write the result record.
- Read the context after filters have been applied.
- Remove observation-specific state if still necessary.

With `DefaultMeterObservationHandler`, the Timer is recorded when the Observation stops. If the Observation has an error, the Timer has an `error` tag; otherwise, the value is typically `none`. Custom handlers should also treat `onStop` as the completion point for processing an Observation.

### onScopeOpened and onScopeClosed: managing the current context

A Scope represents the execution interval during which the Observation is considered current. Handlers can use scope callbacks to set and restore context such as:

- Current span for distributed tracing.
- Current Observation in a `ThreadLocal`.
- MDC or context for log correlation.
- Context needed for child instrumentation to locate the parent Observation.

`onScopeOpened` usually sets the current value; `onScopeClosed` must restore or clear that value. Closing the scope is mandatory to avoid leaking context to the next request on the same thread.

Scope is not synonymous with Observation. An Observation can have a scope opened during one execution segment, closed, and then opened again in another segment. Closing a scope does not automatically call `onStop`.

The API also retains the `onScopeReset` callback for compatibility with legacy scope reset operations. `Scope.reset()` and `makeCurrent()` are deprecated and are no longer invoked by Micrometer in normal flows; new handlers should focus on `onScopeOpened` and `onScopeClosed`.

## Observation.Context Passes State Between Callbacks

`Observation.Context` is a map-like container shared between instrumentation and handlers throughout the Observation lifecycle. A handler can write a value in `onStart` and read it back in `onStop`.

For example, a handler needs the start timestamp to detect slow operations. Create a small data type to hold the timestamp:

~~~java
static final class StartedAt {
    final long nanoTime;

    StartedAt(long nanoTime) {
        this.nanoTime = nanoTime;
    }
}
~~~

In `onStart`, store the timestamp in the context:

~~~java
context.put(StartedAt.class, new StartedAt(System.nanoTime()));
~~~

In `onStop`, read it back:

~~~java
StartedAt startedAt = context.get(StartedAt.class);

if (startedAt != null) {
    long elapsedNanos = System.nanoTime() - startedAt.nanoTime;
    // Use elapsedNanos to record or classify duration.
}
~~~

Use a dedicated class key for each type of state. Avoid sharing a generic key across multiple handlers because they may overwrite each other's values. Do not store per-request context in shared mutable fields on the handler.

## Handling Only Supported Contexts

`ObservationHandler<T>` allows declaring the context type the handler cares about. The `supportsContext` method determines whether the handler participates in the current Observation.

Example of a handler that only processes `PaymentContext`:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;

public final class PaymentAuditHandler
        implements ObservationHandler<PaymentContext> {

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof PaymentContext;
    }

    @Override
    public void onStart(PaymentContext context) {
        // Handle when the payment operation starts.
    }

    @Override
    public void onStop(PaymentContext context) {
        // Complete audit when the payment operation ends.
    }
}
~~~

If a handler supports all contexts, you can use `ObservationHandler<Observation.Context>`. However, specialized handlers should check the exact context type to avoid accidentally handling HTTP, database, messaging, or unrelated Observations.

Do not use `supportsContext` to evaluate complex business conditions. Predicates or logic at the instrumentation site are more suitable for deciding whether to create an Observation.

## Complete Example: Handler Measuring Duration and Recording Errors

The example below creates a context for a payment operation. The handler stores a timestamp in `onStart`, records the error category in `onError`, receives events, and finalizes duration in `onStop`.

~~~java
import io.micrometer.observation.Observation;

public final class PaymentContext extends Observation.Context {

    private final String operation;

    public PaymentContext(String operation) {
        this.operation = operation;
    }

    public String getOperation() {
        return operation;
    }
}
~~~

Handler:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;

public final class PaymentLifecycleHandler
        implements ObservationHandler<PaymentContext> {

    private static final class StartedAt {
        private final long nanos;

        private StartedAt(long nanos) {
            this.nanos = nanos;
        }
    }

    private static final class FailureType {
        private final String value;

        private FailureType(String value) {
            this.value = value;
        }
    }

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof PaymentContext;
    }

    @Override
    public void onStart(PaymentContext context) {
        context.put(StartedAt.class, new StartedAt(System.nanoTime()));
        System.out.println("START " + context.getOperation());
    }

    @Override
    public void onError(PaymentContext context) {
        Throwable error = context.getError();
        if (error != null) {
            context.put(
                FailureType.class,
                new FailureType(error.getClass().getSimpleName())
            );
        }
    }

    @Override
    public void onEvent(
        Observation.Event event,
        PaymentContext context
    ) {
        System.out.println(
            "EVENT operation=" + context.getOperation()
                + " event=" + event
        );
    }

    @Override
    public void onScopeOpened(PaymentContext context) {
        // Context for logging or tracing can be set here.
    }

    @Override
    public void onScopeClosed(PaymentContext context) {
        // Restore the context set in onScopeOpened.
    }

    @Override
    public void onStop(PaymentContext context) {
        StartedAt startedAt = context.get(StartedAt.class);
        if (startedAt == null) {
            return;
        }

        long elapsedNanos = System.nanoTime() - startedAt.nanos;
        FailureType failure = context.get(FailureType.class);

        System.out.println(
            "STOP operation=" + context.getOperation()
                + " durationNanos=" + elapsedNanos
                + " error=" + (failure == null ? "none" : failure.value)
        );
    }
}
~~~

Registering the handler and running the Observation:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

ObservationRegistry registry = ObservationRegistry.create();

registry.observationConfig()
    .observationHandler(new PaymentLifecycleHandler());

PaymentContext context = new PaymentContext("authorize");

Observation.createNotStarted(
    "business.payment.authorization",
    () -> context,
    registry
).observe(() -> paymentGateway.authorize(command));
~~~

`observe(...)` automatically manages start, opening the scope, running the code, closing the scope, reporting errors if any, and stopping the Observation. If `paymentGateway.authorize` throws an exception, `onError` receives the signal before `onStop` finishes the operation; the exception is still propagated to the caller.

This example illustrates callbacks and context. In production applications, use a structured logger instead of `System.out`, map errors to a stable set of values, and consider using `DefaultMeterObservationHandler` for Timers instead of building a custom timing system.

## Managing the Lifecycle Manually When Fine-Grained Control Is Needed

`observe(...)` fits most cases. If a framework requires starting an Observation in one place and ending it in another, you can control the lifecycle manually:

~~~java
Observation observation = Observation.start(
    "business.payment.authorization",
    () -> new PaymentContext("authorize"),
    registry
);

try (Observation.Scope scope = observation.openScope()) {
    observation.event(Observation.Event.of("gateway.request.sent"));
    paymentGateway.authorize(command);
}
catch (RuntimeException exception) {
    observation.error(exception);
    throw exception;
}
finally {
    observation.stop();
}
~~~

In the example:

1. `start` triggers `onStart`.
2. `openScope` triggers `onScopeOpened`.
3. `event` triggers `onEvent`.
4. Upon exiting `try`, the scope closes and triggers `onScopeClosed`.
5. If an exception occurs, `error` triggers `onError`.
6. `stop` triggers `onStop`.

When managing manually, always call `stop()` in `finally` and always close the `Scope`. Do not call `error()` and skip `stop()`, because Timers or resources created by handlers in `onStart` may not be finalized.

For checked exceptions, use `observeChecked(...)` or the corresponding `observeChecked` API if you want the API to automatically manage error reporting and exception propagation. Do not wrap exceptions just to avoid calling `observation.error(...)`; preserve the application's error semantics.

## Registering Multiple Handlers on ObservationRegistry

A registry can have multiple handlers registered. For example, the same Observation can be processed by a meter handler and a custom handler:

~~~java
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.observation.ObservationRegistry;

ObservationRegistry registry = ObservationRegistry.create();

registry.observationConfig()
    .observationHandler(
        DefaultMeterObservationHandler.builder(meterRegistry).build()
    )
    .observationHandler(new PaymentLifecycleHandler());
~~~

`DefaultMeterObservationHandler` automatically creates Timers, event Counters, and optionally LongTaskTimers. A custom handler can record audits or run custom logic. Each handler receives only the contexts accepted by its `supportsContext`.

When Spring Boot has already auto-configured `ObservationRegistry` and its handlers, add custom handlers to the application-managed registry. When creating a standalone registry, you must register all required handlers yourself. Having an Observation in code without the corresponding handler will produce no metrics, spans, or logs from that handler.

## AllMatchingCompositeObservationHandler and FirstMatchingCompositeObservationHandler

Composite handlers group multiple handlers together and decide how callbacks are dispatched:

| Composite | How it works | Suitable use case |
|---|---|---|
| AllMatchingCompositeObservationHandler | Calls all child handlers whose supportsContext returns true | Grouping multiple handlers that should process the same context together |
| FirstMatchingCompositeObservationHandler | Calls only the first matching handler | Selecting one handler from a group of mutually exclusive alternatives |

`FirstMatchingCompositeObservationHandler` is commonly used in Micrometer Tracing to pick the appropriate handler for a sender context, receiver context, or default handler. Do not place mutually exclusive tracing handlers in an all-matching group if they could create multiple spans for the same Observation.

~~~java
registry.observationConfig()
    .observationHandler(
        new ObservationHandler.AllMatchingCompositeObservationHandler(
            new PaymentAuditHandler(),
            new AnotherPaymentHandler()
        )
    );
~~~

The example above invokes both handlers if both support `PaymentContext`.

When only one handler should be selected:

~~~java
registry.observationConfig()
    .observationHandler(
        new ObservationHandler.FirstMatchingCompositeObservationHandler(
            senderTracingHandler,
            receiverTracingHandler,
            defaultTracingHandler
        )
    );
~~~

Handler order in the composite matters for first-matching: the first matching handler is selected. Place specialized cases before the default case.

## How Does DefaultMeterObservationHandler Handle the Lifecycle?

Micrometer provides `DefaultMeterObservationHandler` to turn Observations into metrics:

| Event | Meter created or updated | Meaning |
|---|---|---|
| onStart | LongTaskTimer if enabled | Tracks in-flight Observations |
| onEvent | Counter `<observation-name>.<event-name>` | Counts how many times the event was emitted |
| onStop | Timer `<observation-name>` | Counts completions and records duration |

The Timer includes low-cardinality key-values and an `error` tag. When the Observation reports an error, the `error` tag carries the exception's class name; when there is no error, the value is typically `none`. High-cardinality key-values are not included in meter tags.

`LongTaskTimer` is not enabled by default. It can be enabled through the builder:

~~~java
registry.observationConfig()
    .observationHandler(
        DefaultMeterObservationHandler.builder(meterRegistry)
            .includeActiveObservationLongTaskTimer(true)
            .build()
    );
~~~

`LongTaskTimer` is created during `onStart`, so it receives only low-cardinality key-values already present at start time. If tags are added after the Observation has started, those tags do not appear on the active `LongTaskTimer`.

If you only need completion counts and durations, a `Timer` is usually sufficient. `LongTaskTimer` is useful when you need visibility into how many operations are currently running and the elapsed time of unfinished operations, such as long jobs or requests waiting on dependencies.

## Distinguishing Handler, Filter, and Predicate

These three extension points serve different roles:

| Component | Question it answers | Example |
|---|---|---|
| ObservationHandler | When lifecycle events occur, what should be done? | Create a Timer, span, or log |
| ObservationFilter | What needs to be added/modified in context before stop? | Add common metadata before onStop |
| ObservationPredicate | Should this Observation be created? | Skip a group of operations that do not need measurement |

`ObservationFilter` runs after the Observation executes but before handlers receive `onStop`. Therefore, low/high-cardinality key-values added by a filter can be used by handlers upon completion. Filters do not replace the `onError` callback and should not be used to perform lifecycle recording work.

`ObservationPredicate` is evaluated when creating an Observation. If the predicate rejects it, Micrometer returns a no-op Observation and handlers do not receive lifecycle callbacks for that measurement. When investigating why a handler is not running, check `supportsContext`, predicates, and the registry being used.

## Notes for Writing Production Handlers

Handlers are usually called synchronously on the execution thread emitting lifecycle events. Therefore:

- Keep callbacks short and avoid synchronous network I/O or database queries.
- Do not store per-request state in shared mutable fields.
- Use `Observation.Context` to pass state between `onStart`, `onError`, `onEvent`, and `onStop`.
- Restrict `supportsContext` to the context types that actually need handling.
- Ensure any context set in `onScopeOpened` is restored in `onScopeClosed`.
- Do not assume an Observation opens a scope only once.
- Do not create metric tags from request IDs, user IDs, or exception messages.
- Do not throw exceptions from handlers to alter business outcomes; callbacks should handle internal errors safely.
- Avoid logging full contexts or payloads if they contain sensitive data.
- Use `onStop` to finalize resources and state created in `onStart`.

If asynchronous processing is required, pass a small, safe, immutable data snapshot to a bounded queue. Do not retain the entire mutable context to process after the Observation has ended.

## Testing Handlers

You can use `SimpleMeterRegistry` to verify metrics handlers and a list to verify callback ordering of custom handlers.

Basic lifecycle test example:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ObservationHandlerTest {

    @Test
    void receivesLifecycleCallbacksInExpectedOrder() {
        ObservationRegistry registry = ObservationRegistry.create();
        List<String> calls = new ArrayList<>();

        registry.observationConfig().observationHandler(
            new ObservationHandler<Observation.Context>() {
                @Override
                public boolean supportsContext(Observation.Context context) {
                    return true;
                }

                @Override
                public void onStart(Observation.Context context) {
                    calls.add("start");
                }

                @Override
                public void onScopeOpened(Observation.Context context) {
                    calls.add("scope-open");
                }

                @Override
                public void onEvent(
                    Observation.Event event,
                    Observation.Context context
                ) {
                    calls.add("event");
                }

                @Override
                public void onScopeClosed(Observation.Context context) {
                    calls.add("scope-close");
                }

                @Override
                public void onError(Observation.Context context) {
                    calls.add("error");
                }

                @Override
                public void onStop(Observation.Context context) {
                    calls.add("stop");
                }
            }
        );

        RuntimeException failure = new IllegalStateException("expected");
        Observation observation =
            Observation.createNotStarted("test.operation", registry);

        assertThrows(IllegalStateException.class, () ->
            observation.observe(() -> {
                observation.event(Observation.Event.of("retry"));
                throw failure;
            })
        );

        assertEquals(
            List.of("start", "scope-open", "event", "scope-close", "error", "stop"),
            calls
        );
    }
}
~~~

This test confirms that `observe(...)` automatically manages scope, error reporting, and stopping. If using multiple handlers or composites, add tests verifying which handler receives which context.

Testing `DefaultMeterObservationHandler` separately:

~~~java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

import static org.junit.jupiter.api.Assertions.assertEquals;

SimpleMeterRegistry meterRegistry = new SimpleMeterRegistry();
ObservationRegistry registry = ObservationRegistry.create();

registry.observationConfig().observationHandler(
    DefaultMeterObservationHandler.builder(meterRegistry).build()
);

Observation.createNotStarted("test.operation", registry)
    .lowCardinalityKeyValue("region", "ap-southeast-1")
    .observe(() -> {
        // Work to measure.
    });

assertEquals(
    1.0,
    meterRegistry.get("test.operation").timer().count(),
    0.0
);

meterRegistry.close();
~~~

This test verifies that the Timer is recorded when the Observation stops. To test an event Counter, emit an `Observation.Event` inside `observe` and check the meter named `<observation-name>.<event-name>`. To test `LongTaskTimer`, enable the option before starting and inspect `activeTasks()` while the Observation is still running.

## Common Mistakes

| Mistake | Consequence | How to handle |
|---|---|---|
| Not registering a handler | Observation runs but produces no metrics/spans/logs | Verify handler on the right ObservationRegistry |
| supportsContext always returns false | Handler receives no callbacks | Check the actual context type |
| Forgetting to call stop() | Timer never completes and state may be retained | Use observe or finally |
| Calling error() without stop() | Handler knows of error but lifecycle never completes | Report error and still call stop |
| Cleaning up only in onError | Resources are not released on success | Put final cleanup in onStop |
| Forgetting to close Scope | ThreadLocal or current span leaks to next operation | Use try-with-resources |
| Using a handler field to hold start time | Concurrent requests overwrite state | Store state in Observation.Context |
| Putting high-cardinality keys into meter tags | Cardinality spikes sharply | Use only low-cardinality values for metrics |
| Using AllMatching for mutually exclusive tracing handlers | May create multiple spans for one Observation | Use FirstMatching when only one handler should be chosen |
| Using FirstMatching for handlers that all need to run | Some handlers never receive callbacks | Use separate registrations or AllMatching |
| Performing heavy I/O in callbacks | Increases business flow latency | Keep handlers short and offload heavy work to controlled async processing |
| Assuming an event ends the Observation | Timer or span ends at the wrong time | Events are just mid-lifecycle signals |

## Key Takeaways

- `ObservationHandler` adds behavior to instrumentation via lifecycle callbacks.
- `supportsContext` determines whether a handler processes the current context type.
- `onStart` initializes state; `onError` receives errors; `onEvent` receives events; `onStop` completes processing.
- `onScopeOpened` and `onScopeClosed` manage the current context; Scope is not synonymous with Observation.
- Use `Observation.Context` to pass state between callbacks, avoiding shared mutable fields.
- `observe(...)` manages start, scope, error, and stop automatically; manual code must close the scope and call stop in every branch.
- `AllMatchingCompositeObservationHandler` runs all matching handlers; `FirstMatchingCompositeObservationHandler` selects the first matching handler.
- `DefaultMeterObservationHandler` creates a Timer on stop, event Counters when events are emitted, and a LongTaskTimer when the option is enabled.
- Filters run before `onStop`; predicates can turn an Observation into a no-op.
- Handlers should be short, thread-safe under concurrency, and never alter business outcomes.

`ObservationHandler` is the extension point that lets a single instrumentation produce multiple telemetry types without coupling business code to individual backends. When callbacks have clear responsibilities, contexts are managed safely, and scopes are always closed, metrics, tracing, and logs can describe the same operation together with predictable operational cost.

## References

- [Micrometer: Observation Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html) — lifecycle, ObservationRegistry, context, and handler callbacks.
- [Micrometer: Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html) — ObservationHandler examples, DefaultMeterObservationHandler, errors, events, filters, and composites.
- [Micrometer Tracing: Configuring with Micrometer Observation](https://docs.micrometer.io/tracing/reference/configuring.html) — registering tracing handlers and using FirstMatchingCompositeObservationHandler.
- [ObservationHandler API](https://javadoc.io/doc/io.micrometer/micrometer-observation/latest/io/micrometer/observation/ObservationHandler.html) — callback signatures, supportsContext, and composite handlers.
- [Observation API](https://javadoc.io/doc/io.micrometer/micrometer-observation/latest/io/micrometer/observation/Observation.html) — start, stop, error, event, observe, and Scope.
