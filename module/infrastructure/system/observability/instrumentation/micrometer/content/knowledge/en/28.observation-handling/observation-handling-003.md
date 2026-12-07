# Retaining Data Across onStart, onError, onEvent, and onStop

## ObservationHandler Processes a Lifecycle Across Multiple Callbacks

Micrometer Observation models an activity with a lifecycle—such as processing an order, making a payment, receiving a message, or running a background job. `ObservationRegistry` delivers lifecycle events to registered `ObservationHandler` instances.

A handler can receive multiple callbacks within the same Observation:

- **onStart:** invoked when the Observation begins.
- **onEvent:** invoked when the Observation emits an event.
- **onError:** invoked when the Observation records an error.
- **onStop:** invoked when the Observation ends.

A handler may need to remember data created in an earlier callback for use in a later callback. For instance, `onStart` initializes an event counter; `onEvent` increments the counter; `onError` marks the operation as failed; `onStop` aggregates the state and records final metrics.

The critical question is where to store that data. Handlers are usually application-wide shared beans and can receive callbacks from multiple concurrent Observations. Storing an operation's state in a mutable handler field risks concurrent operations overwriting each other's data. The proper approach is to store per-operation state inside that Observation's own **Observation.Context**.

In the **OBSERVABILITY_INSTRUMENTATION_MICROMETER** module, this organization lets custom handlers coordinate metrics, traces, and events while preserving the boundary of each operation.

## Role of Observation.Context

### A Context Belongs to One Observation

Every Observation has an associated context. The context holds metadata and state for that specific execution, such as:

- Observation name and contextual name.
- Low-cardinality and high-cardinality key-values.
- Recorded error.
- Events attached to the Observation.
- Additional data stored by the application or handlers.

Handlers can use the context to exchange state across callbacks without needing a global map keyed by trace ID or a manually managed `ThreadLocal`.

For example, a message-processing job can store its start time, event count, and error flag in the context. When `onStop` is invoked, the handler reads back the exact state of that job to record the outcome.

### Using Private Keys for Handler Data

`Observation.Context` allows storing data by key. Use a private key—typically a non-public `static final Object`—to avoid colliding with keys from other handlers.

~~~java
private static final Object STATE_KEY = new Object();

context.put(STATE_KEY, new ProcessingState());
ProcessingState state = context.get(STATE_KEY);
context.remove(STATE_KEY);
~~~

A private key lets the handler manage only the data it owns. Avoid generic string keys such as `"state"` if multiple libraries or handlers write to the context.

State should be small and contain only the information needed for subsequent callbacks. Avoid holding entire requests, large entities, payloads, or business objects longer than their required lifecycle.

## Order and Meaning of Callbacks

A common lifecycle looks like:

~~~text
create Observation
       |
       v
    onStart
       |
       +------ onEvent (zero or more times)
       |
       +------ onError (zero or one or more error reports)
       |
       v
    onStop
~~~

`onEvent` and `onError` can appear while the operation is running. `onStop` is the terminal point to aggregate state and release data stored by the handler.

Do not assume the callbacks always appear once each in a fixed template. An Observation may have no events or errors. A successful operation normally does not invoke `onError`. Whether an Observation emits events or errors depends on business code and how instrumentation emits signals.

### onStart: initializing state

`onStart` is the right time to create initial state for the Observation. A handler can store a `Timer.Sample`, timestamp, event counter, or initial classification status.

Do not initialize state for every Observation if the handler only supports a specific group of contexts. Implement `supportsContext` so the handler receives only the context types it handles.

### onEvent: updating state on events

`onEvent` receives an `Observation.Event` and the corresponding context. A handler can increment an event count, mark that a milestone occurred, or update state by event type.

If event names are used to categorize metrics, the name set must be stable and bounded. Do not turn dynamic content like a message ID or full request path into a tag.

### onError: recording error status

`onError` is called when the Observation records a `Throwable`. A handler can set a failure flag or normalize the error type into a bounded set such as `timeout`, `validation`, `dependency`, or `internal`.

There is no need to retain the entire `Throwable` in handler state when the context already holds the error. In particular, never place exception messages or stack traces into metric tags; they can contain dynamic values and sensitive information.

### onStop: aggregating and finalizing

`onStop` is the proper place to record summary results based on accumulated state. A handler can record event counts, failed operation counts, duration, or a completion metric.

After processing completes, remove the private key from the context if the state is no longer needed. Explicit cleanup prevents retaining unnecessary references if the context is kept or passed elsewhere in the system.

## Example: Keeping Event Count and Error Status Until onStop

The following example builds a handler for a group of job-processing Observations. The handler stores state in the context, increments the event count in `onEvent`, flags errors in `onError`, and records two Counters in `onStop`.

### Dedicated context for the job group

~~~java
public final class JobObservationContext extends Observation.Context {
}
~~~

A dedicated context ensures the handler only processes Observations created with this context type. Other Observations in the application are untouched by this handler.

### Per-execution state

~~~java
final class ProcessingState {

    private final LongAdder eventCount = new LongAdder();
    private final AtomicBoolean failed = new AtomicBoolean();

    void recordEvent() {
        eventCount.increment();
    }

    long eventCount() {
        return eventCount.sum();
    }

    void markFailed() {
        failed.set(true);
    }

    boolean failed() {
        return failed.get();
    }
}
~~~

The state uses `LongAdder` to increment events and `AtomicBoolean` to flag failures. This is safer if multiple threads update both values on the same Observation. If the lifecycle guarantees all callbacks execute sequentially on one thread, a simpler structure works; when context propagation or multi-threaded callbacks are present, define clear synchronization rules.

### Handler reading and updating the context

~~~java
public final class JobLifecycleHandler
        implements ObservationHandler<Observation.Context> {

    private static final Object STATE_KEY = new Object();

    private final Counter events;
    private final Counter failures;

    public JobLifecycleHandler(MeterRegistry registry) {
        this.events = registry.counter("jobs.observation.events");
        this.failures = registry.counter("jobs.observation.failures");
    }

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof JobObservationContext;
    }

    @Override
    public void onStart(Observation.Context context) {
        context.put(STATE_KEY, new ProcessingState());
    }

    @Override
    public void onEvent(
            Observation.Event event,
            Observation.Context context
    ) {
        ProcessingState state = context.get(STATE_KEY);
        if (state != null) {
            state.recordEvent();
        }
    }

    @Override
    public void onError(Observation.Context context) {
        ProcessingState state = context.get(STATE_KEY);
        if (state != null) {
            state.markFailed();
        }
    }

    @Override
    public void onStop(Observation.Context context) {
        ProcessingState state = context.get(STATE_KEY);
        if (state == null) {
            return;
        }

        try {
            long eventCount = state.eventCount();
            if (eventCount > 0) {
                events.increment(eventCount);
            }
            if (state.failed()) {
                failures.increment();
            }
        } finally {
            context.remove(STATE_KEY);
        }
    }
}
~~~

The state is created in `onStart` and retrieved via the same key in subsequent callbacks. Each Observation has its own context, so events from job A do not get added to job B. `onStop` records the total events and failed operations, then removes the state.

The handler does not store `ProcessingState` in an instance field. Handler fields hold only shared `Counter` instances, which are designed for concurrent recording. Per-operation mutable data lives in the context.

This example intentionally records only two supplemental Counters. If the application already registers the default metrics handler to create a Timer from the Observation, do not create a duplicate Timer with the same meaning in a custom handler. Add custom metrics only when measuring another aspect not provided by the default handler.

## Creating an Observation with a Custom Context and Emitting Events

You can create an Observation with a context supplier so the handler receives the matching context type:

~~~java
Observation observation = Observation.createNotStarted(
    "jobs.process",
    JobObservationContext::new,
    observationRegistry
);

observation.lowCardinalityKeyValue("job.type", "reconciliation");

observation.observe(() -> {
    observation.event(Observation.Event.of("job.validated"));
    jobProcessor.validate();

    observation.event(Observation.Event.of("job.started"));
    jobProcessor.process();
});
~~~

When the Observation starts, handlers supporting `JobObservationContext` receive `onStart`. Each time an event is emitted, the handler receives `onEvent` and increments the counter. If `validate` or `process` throws an error and it is recorded on the Observation, `onError` flags the state. When `observe` finishes, `onStop` records the final outcome.

The event names in the example are constants. Do not include a job ID in event names or metric tags. To locate a specific job in a trace, use an appropriate trace attribute that has been vetted as safe and does not expose sensitive data.

## Registering ObservationHandler

### With Spring Boot

A custom handler can be registered as a bean:

~~~java
@Configuration(proxyBeanMethods = false)
public class JobObservationConfiguration {

    @Bean
    ObservationHandler<Observation.Context> jobLifecycleHandler(
            MeterRegistry registry
    ) {
        return new JobLifecycleHandler(registry);
    }
}
~~~

Spring Boot can discover `ObservationHandler` beans and add them to the auto-configured `ObservationRegistry`. Exact behavior should be verified against your Spring Boot version and application configuration.

If the application creates its own `ObservationRegistry` outside Spring Boot, register the handler explicitly:

~~~java
observationRegistry.observationConfig()
    .observationHandler(jobLifecycleHandler);
~~~

Pick one appropriate registration path. Do not add the same handler twice, or callbacks may be invoked repeatedly and metrics recorded twice.

### supportsContext restricts handler scope

An `ObservationRegistry` can contain many handlers. Each handler should implement `supportsContext` to declare the contexts it understands.

For example, `JobLifecycleHandler` supports only `JobObservationContext`. This handler should not process every Observation in the application, because it could misread state or record metrics for non-job operations.

If a handler must apply to all contexts, design its state and keys to be safe across all Observation types. However, specialized handlers are typically easier to understand and test.

## Never Store Per-Observation State in Handler Fields

`ObservationHandler` instances are typically singletons or shared across threads. The following example is wrong:

~~~java
public final class UnsafeHandler
        implements ObservationHandler<Observation.Context> {

    private ProcessingState currentState;

    @Override
    public void onStart(Observation.Context context) {
        currentState = new ProcessingState();
    }

    @Override
    public void onError(Observation.Context context) {
        currentState.markFailed();
    }
}
~~~

If two Observations run concurrently, B's `onStart` can overwrite `currentState` created by A. When A receives `onError` or `onStop`, the handler updates B's state instead. The result is corrupted metrics and hard-to-reproduce bugs.

Nor should you use a self-managed `ThreadLocal` as the primary state store. An Observation can span multiple scopes or threads if the application uses context propagation; `ThreadLocal` easily leaks between tasks on thread pools if not cleaned up properly.

Use `Observation.Context` to bind state to the exact lifecycle. Use scopes only to access the current observation within an execution boundary—not as durable storage across callbacks.

## Distinguishing Lifecycle Callbacks from Scope Callbacks

`ObservationHandler` also has scope-related callbacks such as `onScopeOpened`, `onScopeClosed`, and `onScopeReset`. They do not replace `onStart`, `onError`, `onEvent`, or `onStop`.

- `onStart` and `onStop` describe the Observation lifecycle.
- `onError` and `onEvent` update information on the Observation.
- `onScopeOpened` and `onScopeClosed` describe when the Observation enters or leaves the current scope on a thread.
- `onScopeReset` serves scope restoration in context mechanisms.

An Observation can be started, have a scope opened and closed, continue executing, and have another scope opened before stopping. Therefore, do not delete handler state in `onScopeClosed`. Deleting it there can leave `onStop` without the accumulated data.

Close `Scope` properly with `try-with-resources`. Context-owned state should be cleaned up only when the lifecycle ends or according to clear ownership rules.

## What Data Should Be Kept in Context?

The context fits small state tied to a single execution:

- Start timestamp or `Timer.Sample`.
- Number of emitted events.
- Error flag.
- Normalized outcome category.
- A safe reference needed by the handler.
- Intermediate results a later callback needs to read.

Avoid storing:

- Full request/response bodies.
- Entity graphs or large objects.
- Credentials, tokens, passwords, or payment data.
- An unbounded collection growing with event count.
- Threads, Executors, or closeable resources without lifecycle management.
- `Throwable` or stack traces when only an error flag or error type is needed.

If multiple events must be kept, set a bound or store only required statistics. An Observation can be long-lived; an unbounded collection turns the context into an uncontrolled memory retention area.

## Synchronization and Multithreaded Safety

`Observation.Context` belongs to one Observation, but that does not automatically guarantee all callbacks or state updates happen on the same thread. In simple synchronous code, callbacks normally run sequentially on the executing thread. With async, executors, or context propagation, you must understand where events and errors are emitted.

Some guidelines:

1. Shared handlers do not hold per-operation mutable state in fields.
2. State inside the context uses thread-safe structures if it can be updated from multiple threads.
3. Do not assume callbacks after `stop` are valid.
4. Do not allow new events to arrive after `onStop` has aggregated the state.
5. If multiple subtasks update the same Observation, wait for them to finish before stopping or synchronize explicitly.
6. Do not hold long locks inside callbacks since handlers can run on the request path.

`LongAdder` fits concurrently updated counters when a strict linearizable snapshot at every instant is not required. When a consistent snapshot across multiple fields is needed, use synchronization or a state structure with a clear update protocol.

## Performance and Handler Behavior

Observation callbacks run on the instrumentation execution path. Handlers should be fast, non-blocking, and free of network I/O or database queries.

Do not send HTTP requests, write large files, or call external services inside `onEvent` or `onStop`. If heavy work is necessary, submit only a small signal into a bounded asynchronous mechanism with backpressure. The handler itself should not slow down the observed operation.

`Counter.increment` calls are typically lightweight and thread-safe. However, creating new meters keyed by dynamic event or error values can cause unbounded cardinality growth. Register stable meters upfront and use tags with bounded value sets.

Do not let exceptions from auxiliary handler logic alter business outcomes. Handlers should safely tolerate null state or incomplete contexts and should not depend on unguaranteed registration ordering across independent handlers.

## Testing State Across Callbacks

### Testing a happy path with multiple events

Create an Observation with `JobObservationContext`, emit two events, and finish successfully. Expect the event counter to increment by two and the failure counter not to increment.

~~~java
Observation observation = Observation.createNotStarted(
    "jobs.process",
    JobObservationContext::new,
    observationRegistry
);

observation.observe(() -> {
    observation.event(Observation.Event.of("job.validated"));
    observation.event(Observation.Event.of("job.processed"));
});

assertThat(registry.counter("jobs.observation.events").count())
    .isEqualTo(2.0);
assertThat(registry.counter("jobs.observation.failures").count())
    .isZero();
~~~

The test must use a registry with the handler registered. If `ObservationRegistry` does not have `JobLifecycleHandler`, the Counters will not be updated.

### Testing onError before onStop

Create an Observation whose code block throws an exception. Verify the error propagates to the caller, the failure counter increments by exactly one, and the state is cleaned up.

~~~java
assertThrows(IllegalStateException.class, () ->
    Observation.createNotStarted(
            "jobs.process",
            JobObservationContext::new,
            observationRegistry
        )
        .observe(() -> {
            throw new IllegalStateException("processing failed");
        })
);

assertThat(registry.counter("jobs.observation.failures").count())
    .isEqualTo(1.0);
~~~

Do not assert exception messages as metric tags. The test only verifies the error status and handler outcome.

### Testing no state leakage between two Observations

Run two separate Observations with different event counts and one Observation failing. Verify:

- Each Observation's event count is aggregated independently.
- Observation A's error does not mark Observation B as failed.
- Each Observation's `onStop` reads only the state attached to its own context.
- The state key is removed after processing.
- The handler remains accurate when two Observations run concurrently.

You can use `ExecutorService` and `CountDownLatch` in concurrency tests to force two operations to overlap in time. Avoid arbitrary sleeps when ordering can be coordinated with latches.

### Testing callbacks and scopes

If the handler also handles scope callbacks, write a dedicated test verifying that closing/opening scopes does not erase state. An Observation can leave the current scope and be re-opened before stopping. State must survive across that interval.

## Common Pitfalls

**Storing state in handler fields.** Handlers are shared across Observations, so data can overwrite itself. Store state in the context.

**Using ThreadLocal instead of context.** Observations can cross scopes and threads. Use context propagation and `Observation.Context` for their intended purpose.

**Deleting state in onScopeClosed.** Scopes can close before the Observation finishes. Clean up state in `onStop`.

**Recording errors without aggregating in onStop.** If final metrics need counts by outcome, store an error flag or normalized error type and record at completion.

**Keeping full Throwable or payloads.** Contexts may live longer than expected and retain large objects. Store the needed error flag or error category.

**Creating meters with dynamic event names.** Dynamic values create many series. Use a total event count or event groups with bounded values.

**Registering a handler twice.** Duplicate callbacks can double metrics. Check beans and manual registrations before adding a handler.

**Skipping supportsContext checks.** Handlers may process contexts of the wrong type. Restrict handlers to contexts they understand.

**Doing I/O in callbacks.** Handlers slow requests and increase latency. Keep callbacks short and non-blocking.

**Allowing events to arrive after stop.** State has already been aggregated and cleaned up. Synchronize lifecycles so all subtasks finish before stopping.

## ObservationHandler Design Checklist

Before implementing a handler that retains state across callbacks, verify:

1. Which `Observation.Context` types does the handler support?
2. Is state stored in each Observation's own context?
3. Is the state storage key private and unique?
4. Does `onStart` initialize state exactly once?
5. Does `onEvent` update state without creating dynamic tags?
6. Does `onError` store a normalized error status?
7. Does `onStop` aggregate state and clean up in all cases?
8. Does the handler avoid shared mutable state and `ThreadLocal`?
9. Is state thread-safe if callbacks can run concurrently?
10. Are scope callbacks kept distinct from lifecycle callbacks?
11. Is the handler fast, non-blocking, and unable to alter business outcomes?
12. Do tests cover success, error, multiple events, concurrency, and cleanup?

## Conclusion

To preserve data across `onStart`, `onError`, `onEvent`, and `onStop`, attach state to the Observation's own `Observation.Context`. `onStart` creates the state; `onEvent` accumulates events; `onError` flags failures; `onStop` reads the state to record final metrics and then removes the handler-owned key.

`ObservationHandler` instances are typically shared across threads, so avoid storing per-operation state in mutable fields or `ThreadLocal`. Use `supportsContext` to limit scope, use thread-safe structures when needed, keep contexts small and free of sensitive data, distinguish lifecycle callbacks from scope callbacks, register handlers once, and test success, errors, multiple events, and concurrency to guarantee each Observation's data remains isolated.
