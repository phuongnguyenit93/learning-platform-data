# Errors and Recovery

## Undeliverable Error Signals and Global Observation Mechanisms

In the **REACTIVE_PROGRAMMING** module, we learn to build applications around asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure. We practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. A pipeline normally delivers errors to its Subscriber, yet sometimes an error occurs after the Subscriber has cancelled or the stream has already terminated. When that happens, no Subscriber remains to receive the error. Reactor calls this a **dropped error** and provides global hooks to observe undeliverable signals.

Distinguish dropped errors from normal errors. Normal errors travel through `onError` and can be handled with `onErrorResume`, `onErrorMap`, or observed with `doOnError`. Dropped errors no longer have a path downstream; a global hook can record them, but it cannot go back to the cancelled Subscriber to resume the workflow. Understanding this boundary helps uncover race conditions, late callback failures, and lifecycle violations in asynchronous adapters.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish errors delivered via `onError`, dropped errors, and errors caused by a missing `subscribe` error callback.
- Identify the causes that make an error signal undeliverable to a Subscriber.
- Configure `Hooks.onErrorDropped` and understand its global scope.
- Distinguish `onErrorDropped`, `onNextDropped`, `onOperatorError`, and operator assembly hooks.
- Choose the right observation point among `doOnError`, `doFinally`, Reactor Context, and global hooks.
- Design safe logging, metrics, and cleanup for late-arriving errors.
- Test dropped errors without leaking hook state across tests.

## 1. Normal Errors vs. Undeliverable Errors

In Reactive Streams, `onError(Throwable)` is a Subscription's terminal signal. When a Publisher emits `onError`, the Subscriber receives the failure and that stream terminates. If the pipeline has recovery operators, the error can be replaced with another Publisher before reaching the final Subscriber.

~~~java
Mono<Customer> customer =
    customerRepository.findById(customerId)
        .doOnError(error -> metrics.recordFailure())
        .onErrorResume(DependencyUnavailableException.class,
            error -> customerCache.findById(customerId));
~~~

Here, the error is emitted in the normal flow. `doOnError` observes the failure, and `onErrorResume` can switch to cache. The final Subscriber still receives either the cached value or an error from the fallback.

A different situation arises once the Subscriber has cancelled or already received a terminal signal. If an asynchronous callback later attempts to emit an error into the same sink, no valid Subscriber remains to receive it. Reactor cannot forward this signal through the old Subscriber's `onError`. The error becomes a dropped error.

~~~mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Publisher / adapter
    participant L as External library callback
    participant H as onErrorDropped hook
    S->>P: subscribe
    P-->>S: onSubscribe
    S->>P: cancel
    Note over P,S: Subscription has terminated
    L-->>P: late error callback
    P-->>H: undeliverable error
~~~

Common causes leading to dropped errors:

- The Subscriber called `cancel()`, yet an external library callback still fired.
- The Publisher already emitted `onComplete` or `onError`, and another callback later called `sink.error(...)`.
- Two threads race to emit terminal signals; only one signal wins, and the remaining error signal has nowhere to go.
- A callback adapter failed to unregister its listener on dispose, allowing callbacks to continue sending signals after the pipeline ended.
- A source or operator emitted signals violating protocol after reaching terminal state.

Not every error occurring near cancellation is guaranteed to be a dropped error. The outcome depends on signal ordering and whether the Publisher had already delivered an error to the Subscriber. When investigating, examine both subscription lifecycle and source state.

## 2. Signs of a Dropped Error

A dropped error does not traverse the downstream normal error-handling chain. Therefore, operators such as `doOnError` or `onErrorResume` near the final Subscriber will not see it.

For example, an adapter building a Publisher from a listener:

~~~java
Flux<String> events = Flux.create(sink -> {
    Listener listener = new Listener() {
        @Override
        public void onEvent(String value) {
            sink.next(value);
        }

        @Override
        public void onFailure(Throwable error) {
            sink.error(error);
        }
    };

    sink.onDispose(() -> eventSource.removeListener(listener));
    eventSource.addListener(listener);
});
~~~

If the library invokes `onFailure` after the subscription was cancelled or already terminated, `sink.error(error)` cannot deliver the error to that Subscriber. The dropped-error hook can record the situation. However, the hook firing does not replace the responsibility to unregister the listener; the adapter must still stop the source and handle late callbacks cleanly.

A dropped error usually points to one of these issues:

- Callback lifecycle is not tied properly to subscription lifecycle.
- Source emits signals late after cancellation.
- Multiple places attempt to terminate the same Publisher.
- A secondary error occurs during cleanup or callbacks.
- An integrated library violates expectations around callback ordering or multiplicity.

Hooks show the symptom. Finding the root cause requires combining source-level logs, cancellation metrics, active listener counts, and pipeline termination states.

## 3. `Hooks.onErrorDropped`: Observing Dropped Errors

Reactor exposes the global API `Hooks.onErrorDropped` to register a callback for dropped errors:

~~~java
Hooks.onErrorDropped(error ->
    log.error("Reactive error could not be delivered downstream", error)
);
~~~

This callback is the last-resort place to observe an error that can no longer be delivered to a Subscriber. You can use it to:

- Emit structured logs and stack traces.
- Increment counters for dropped errors.
- Categorize exception types frequently appearing after cancellation.
- Send signals to monitoring systems for investigation.
- Detect late callback bugs in adapters.

A practical setup can record error types and metrics:

~~~java
Hooks.onErrorDropped(error -> {
    Throwable cause = Exceptions.unwrap(error);

    droppedErrorCounter.increment(
        Tags.of("exception", cause.getClass().getSimpleName())
    );

    log.error("Undeliverable reactive error: {}",
        cause.getClass().getName(), cause);
});
~~~

`Exceptions.unwrap` unwraps certain wrapper exceptions used by Reactor. Avoid putting arbitrary error messages into metric tags because messages can contain IDs, URLs, or high-variance strings, causing high cardinality.

This hook receives no Subscriber to resume the stream. Once an error is dropped, you cannot invoke `onErrorResume` on the old pipeline to recover. If the business requires handling such failures, design an independent processing channel with clear ownership, such as an error queue or monitoring worker.

### Configuring Hooks at Startup

Hooks in `Hooks` have process-wide global scope. Install them at application startup before the observed pipelines start running:

~~~java
@Configuration
class ReactorObservabilityConfiguration {
    @PostConstruct
    void installReactorHooks() {
        Hooks.onErrorDropped(error -> {
            Throwable cause = Exceptions.unwrap(error);
            log.error("Dropped Reactor error", cause);
        });
    }
}
~~~

This is an illustrative startup configuration. In real applications, ensure a single component owns hook registration so multiple modules do not overwrite or stack callbacks unintentionally.

## 4. How `onErrorDropped` Differs from `doOnError`

These two mechanisms serve different purposes:

| Mechanism | Signals Observed | Scope | Can Recover Current Pipeline? |
|---|---|---|---|
| `doOnError` | Errors passing through the operator position | Single pipeline | No; observation only |
| `onErrorResume` | Errors delivered to the operator | Single pipeline | Yes, switches to another Publisher |
| `onErrorMap` | Errors delivered to the operator | Single pipeline | Transforms into another exception |
| `Hooks.onErrorDropped` | Errors with no downstream recipient | Global | No |
| `Hooks.onOperatorError` | Errors raised when operators execute callbacks or internal logic along Reactor's error path | Global | Can transform emitted exceptions, not a fallback mechanism |

Normal error example:

~~~java
Mono<String> result =
    Mono.<String>error(new IllegalStateException("database unavailable"))
        .doOnError(error -> log.warn("Request failed", error))
        .onErrorResume(error -> Mono.just("cached"));
~~~

`doOnError` runs and `onErrorResume` replaces the error with the cached value.

Conversely, if the Subscriber already cancelled and the source attempts to emit an error, that error never reaches downstream `doOnError` or `onErrorResume`. In that case, `Hooks.onErrorDropped` is the right observation point.

Do not move regular error handling into global hooks. Normal business and infrastructure errors should be handled inside the pipeline or at application boundaries where enough context exists to decide retries, fallbacks, or caller responses.

## 5. Distinguishing Key Global Hooks

Reactor provides several hooks targeting different points in signal and operator lifecycles:

| Hook | Role | When to Care |
|---|---|---|
| `Hooks.onErrorDropped` | Observes errors that cannot be delivered to a Subscriber | Late error callbacks, errors after cancel/terminal |
| `Hooks.onNextDropped` | Observes elements that cannot be delivered to a Subscriber | Source emits values after cancel/terminal |
| `Hooks.onOperatorError` | Transforms or augments handling of errors raised on operator execution paths | Callbacks in `map`, `filter`, or operators throwing exceptions |
| `Hooks.onEachOperator` | Applies a hook at assembly time for every operator | Instrumentation, tracing, or pipeline observation |
| `Hooks.onLastOperator` | Applies a hook to the last operator during assembly | Subscriber-boundary integration or specialized instrumentation |

Hooks do not substitute for one another. In particular, `onOperatorError` is not a collector for every upstream error, and `onEachOperator` is not an error handler.

### `onNextDropped`

If a source emits a value after the Subscriber has cancelled or the stream has terminated, that value can be dropped. Observe it via:

~~~java
Hooks.onNextDropped(value ->
    log.warn("Reactive value could not be delivered: type={}",
        value == null ? "null" : value.getClass().getName())
);
~~~

Do not log the entire value if it contains personal data or large payloads. Some resource-backed types like buffers may need to be released when dropped. For elements discarded by specific pipeline operators such as `filter` or `take`, consider `doOnDiscard` on the pipeline for typed cleanup:

~~~java
Flux<ByteBuf> payloads =
    incomingPayloads
        .filter(this::isRelevant)
        .doOnDiscard(ByteBuf.class, ByteBuf::release);
~~~

`doOnDiscard` is a per-pipeline cleanup mechanism for operators supporting discard; it is distinct from the global `onNextDropped` hook. Using the right mechanism avoids double-releasing or leaking resources.

### `onOperatorError`

`Hooks.onOperatorError` lets you observe or transform exceptions thrown when Reactor handles errors inside an operator, such as a user callback throwing in `map`:

~~~java
Hooks.onOperatorError((error, data) -> {
    log.error("Operator failed while processing data type={}",
        data == null ? "unknown" : data.getClass().getName(),
        error);
    return error;
});
~~~

The hook receives the exception and the associated data item if available, returning the exception that continues through the pipeline. If you only want to observe, return the same exception. If transforming, keep the original cause and semantics:

~~~java
Hooks.onOperatorError((error, data) ->
    new PipelineMappingException("A mapping operation failed", error)
);
~~~

Avoid turning every error into one generic exception if doing so strips original error types needed by recovery logic. This hook also does not intercept every error emitted from upstream: a Publisher can emit `onError` directly without raising an exception in the current operator's callback.

## 6. Operator Assembly Hooks and Instrumentation

`Hooks.onEachOperator` and `Hooks.onLastOperator` take effect during Publisher assembly. They enable application-wide instrumentation or wrapping of Subscribers/Publishers. This is an advanced mechanism typically used by tracing, metrics, or debugging libraries.

Unlike `doOnError`, assembly hooks do not merely attach a callback observing one signal. They can alter how operators are wrapped and affect all pipelines created after the hook is installed. Therefore:

- Install them only when cross-cutting application instrumentation is genuinely required.
- Register hooks early, before creating the Publishers that need instrumentation.
- Use a dedicated key if the chosen overload supports keys, so per-component hooks can be managed cleanly.
- Never wrap Publishers or Subscribers in ways that alter demand, cancellation, or signal ordering.
- Measure overhead and verify compatibility with other libraries that also install hooks.

Do not use `onEachOperator` merely to log every error. For a specific pipeline, `doOnError`, `doOnEach`, or application-level tracing is usually clearer and lower-impact.

## 7. Errors Caused by Missing an Error Callback at `subscribe`

Another source of confusion is calling a `subscribe` overload without supplying an error consumer:

~~~java
somePublisher.subscribe(value -> process(value));
~~~

This overload supplies a value callback without an application-provided error callback. When the Publisher emits a normal error, Reactor falls back to default behavior indicating no error callback was supplied; the application may see `Exceptions.ErrorCallbackNotImplemented` wrapping the original failure.

This differs from a dropped error:

- **Missing error callback:** the error is delivered to the default Subscriber mechanism, yet the application supplied no handler for it.
- **Dropped error:** no valid Subscriber remains to receive the error because the stream was cancelled or already terminated, or the signal could not be delivered.

At application-managed subscribe points, provide both success and error callbacks:

~~~java
Disposable task = somePublisher.subscribe(
    value -> process(value),
    error -> log.error("Background task failed", error),
    () -> log.info("Background task completed")
);
~~~

If you do not need to manage the subscription manually, prefer returning the Publisher to the caller or framework so errors stay inside the pipeline and are handled at the proper boundary.

Never use `Hooks.onErrorDropped` as a substitute for a missing error consumer. The two scenarios carry different semantics and should be tracked separately.

## 8. Observing Global Errors Without Making the System Worse

Global hooks may run on signal-emitting threads or integration library threads. Callbacks should be short, non-blocking, and thread-safe.

Operational guidelines:

1. **Never perform blocking I/O in a hook.** Log via an asynchronous logger or push a small record into a bounded queue.
2. **Never throw exceptions from a hook.** If the error-observing callback itself throws, investigation becomes harder and original details can be lost.
3. **Never silently ignore errors.** Empty hooks or counters without context can make critical failures invisible to investigation.
4. **Bound metric cardinality.** Use exception class, dependency, or stable error codes; avoid tagging with messages, request IDs, or payloads.
5. **Never log sensitive data.** Log stack traces and sanitized metadata, never tokens, passwords, or raw message contents.
6. **Separate operational errors from business errors.** Dropped errors are usually lifecycle or race signals; do not lump them with request validation errors.
7. **Alert on thresholds.** Occasional late callbacks may be expected races; sudden spikes can indicate listener leaks or non-stopping sources.

Example of a lightweight hook:

~~~java
Hooks.onErrorDropped(error -> {
    Throwable cause = Exceptions.unwrap(error);

    droppedErrors.increment(
        Tags.of("type", cause.getClass().getSimpleName())
    );

    logger.error("Undeliverable reactive error", cause);
});
~~~

In high-throughput systems, consider rate-limiting or sampling logs so a repeating error does not flood logs. Do not rate-limit in a way that drops total metrics; metrics can count every occurrence while detailed logs are sampled.

## 9. Using Reactor Context for Per-Subscription Context

Global hooks are process-wide and typically lack full per-request business context. When you need correlation IDs, tenants, or trace context, prefer carrying them via Reactor Context and observing errors inside the pipeline where context is still available.

Example:

~~~java
Mono<Response> response =
    remoteClient.fetch()
        .doOnEach(signal -> {
            if (signal.isOnError()) {
                String requestId = signal.getContextView()
                    .getOrDefault("requestId", "unknown");

                log.error("Request {} failed", requestId, signal.getThrowable());
            }
        })
        .contextWrite(context -> context.put("requestId", requestId));
~~~

`doOnEach` receives the signal and can read the `ContextView` attached to that signal. This is the right place to log normal errors alongside subscription context.

Do not assume the global `onErrorDropped` hook automatically shares the same Context as a pipeline's `doOnEach` callback. If dropped errors must be correlated with requests, design the adapter or source to capture safe metadata when creating the callback, or track lifecycle state via a separate mechanism. Avoid storing mutable request context in shared static variables across subscriptions.

## 10. Testing Dropped Errors and Managing Hook State

Hooks in `Hooks` are global state. Any test installing a hook must restore state afterward so it does not affect other tests.

For example, you can use `Flux.create` to retain the sink, cancel the subscription, and simulate a late error callback:

~~~java
AtomicReference<FluxSink<String>> sinkRef = new AtomicReference<>();
AtomicReference<Throwable> dropped = new AtomicReference<>();

Hooks.onErrorDropped(dropped::set);

try {
    Flux<String> source = Flux.create(sink -> sinkRef.set(sink));

    Disposable subscription = source.subscribe(value -> {});

    subscription.dispose();

    sinkRef.get().error(new IllegalStateException("late callback"));

    assertThat(dropped.get())
        .isInstanceOf(IllegalStateException.class);
} finally {
    Hooks.resetOnErrorDropped();
}
~~~

This example illustrates checking an error emitted after cancellation. In real tests, ensure the error callback genuinely happens after dispose and also check source emission state if the adapter exposes it. The reset must live in `finally` so global hooks are restored even when assertions fail.

Additional cases to test:

- An error callback arriving after `onComplete`.
- Two competing callbacks calling `sink.error`.
- Listener removal when the Subscriber cancels, ensuring late callbacks produce no further side effects.
- Normal errors still reaching `doOnError` or the error consumer.
- Dropped errors being recorded without raising a new exception from the hook.
- Hooks not leaking into subsequent tests.

Do not run tests that mutate global hooks in parallel if they install/reset the same hook. Serialize such tests or isolate hook setup in fixtures with explicit lifecycles.

## 11. Resetting and Managing Hooks

Reactor provides reset methods to restore default hook behavior, for example:

~~~java
Hooks.resetOnErrorDropped();
Hooks.resetOnNextDropped();
Hooks.resetOnOperatorError();
~~~

Some assembly hooks have their own reset mechanisms. Call the exact reset method matching the installed hook and check the API for your Reactor version before managing keyed hooks or multiple registering components.

Never call `Hooks.reset()` indiscriminately in a running application because it can wipe out hooks installed by frameworks or other libraries. Global resets belong in tests or controlled initialization environments where the hook owner manages setup and teardown.

If an application has multiple modules needing error observation, centralize hook configuration at the application level and let modules report metrics/logs through that component. Multiple modules independently setting and resetting hooks can drop callbacks or alter observation order unpredictably.

## 12. Common Misconceptions

- **Dropped errors are just normal errors:** normal errors flow through `onError`; dropped errors have no valid Subscriber left to receive them.
- **`doOnError` sees every exception:** it only sees errors passing through its operator position; errors arriving after cancellation may bypass the pipeline.
- **`onErrorDropped` can recover the workflow:** the hook only observes undeliverable errors; recovery requires designing an independent processing channel.
- **A missing error callback is a dropped error:** `ErrorCallbackNotImplemented` happens when subscribing without an error consumer; that is a different case.
- **`onOperatorError` receives all errors:** this hook relates to errors raised along operator execution paths, not replacing handlers for every upstream failure.
- **`onNextDropped` is the same as `doOnDiscard`:** one globally observes undeliverable values, while `doOnDiscard` handles cleanup of elements discarded by supporting operators in one pipeline.
- **A global hook affects only one request:** `Hooks` are process-wide and can affect all pipelines.
- **You can log full payloads in hooks:** payloads may hold sensitive data and create oversized logs/metrics.
- **Resetting hooks is always harmless:** resetting can wipe out another module's configuration; enforce clear ownership.
- **Late callbacks can ignore cleanup:** dropped errors signal a need to inspect listener, request, and cancellation lifecycles.

## 13. Practice Exercise

An adapter integrates a sensor library. Each subscription registers a listener; when the Subscriber cancels, the adapter calls `removeListener`. However, the library occasionally still invokes the error callback after the listener was removed.

Design observation and handling:

1. Why can an error callback after cancellation become a dropped error?
2. Why might a `doOnError` at the end of the pipeline miss this error?
3. How do you configure `Hooks.onErrorDropped` to record metrics and logs safely?
4. What metadata can help investigation without logging sensitive payloads?
5. How do you distinguish this issue from code calling `subscribe` without an error consumer?
6. Beyond the hook, what should the adapter verify or improve to reduce late callbacks?
7. Write a test that installs the hook, cancels the subscription, emits a late error, and resets the hook in `finally`.

**Hint:** global hooks are the final observation point, not a substitute for cleanup. The adapter must still remove listeners, track disposed state, and avoid triggering further side effects from late callbacks. Tests must reset hooks so other tests stay unaffected.

## Conclusion

Use `onError` for failures within a Subscription's lifecycle; use `onErrorDropped` to observe errors that cannot be delivered because the Subscriber cancelled, the stream already ended, or the signal arrived late. `Hooks.onErrorDropped`, `onNextDropped`, and `onOperatorError` target distinct lifecycle points, while operator assembly hooks serve advanced instrumentation. Global hooks require clear ownership, lightweight thread-safe callbacks, and protection of sensitive data. Combine hooks with `doOnError`, Reactor Context, lifecycle metrics, and listener cleanup both to observe failures and to fix the root causes producing undeliverable signals.
