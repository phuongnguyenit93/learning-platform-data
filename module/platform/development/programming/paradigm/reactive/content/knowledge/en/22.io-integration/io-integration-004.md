# Bridging Callback APIs to Cancellable Reactive Sources

## Why bridge callback APIs to reactive sources?

Many legacy Java libraries expose asynchronous APIs through callbacks. The application registers a callback, the library performs I/O underneath, and then invokes the callback when a result or error arrives. Common examples include HTTP clients, vendor SDKs, device libraries, event listeners, message consumers, and event-driven data readers.

A callback API can be asynchronous, yet by itself it does not provide the full Reactive Streams contract. Callers often have to manage callbacks, cancellation handles, errors, completion timing, and resource cleanup manually. Bridging such an API into a `Mono` or `Flux` lets you compose it with Reactor operators, schedule execution on schedulers, control demand, and propagate cancellation across the pipeline.

A well-built adapter must preserve the lifecycle of the underlying API:

- Register the callback upon subscription, not perform I/O while assembling the publisher.
- Translate callbacks into `onNext`, `onComplete`, or `onError` appropriately.
- Link subscriber cancellation to cancellation or unregistration in the underlying library.
- Release listeners and handles upon completion, error, or cancellation.
- Have a policy when callbacks emit faster than downstream can consume.

If the external API already implements `org.reactivestreams.Publisher` or provides an official adapter, use that adapter directly. Only write a custom bridge when the API genuinely provides only callbacks or another asynchronous mechanism incompatible with Reactive Streams.

## Choosing Mono or Flux based on the callback contract

Before writing an adapter, determine how many results the original API can emit and how its lifecycle ends.

| Original API contract | Appropriate Reactor type | Signal translation |
|---|---|---|
| One success result or one error | `Mono<T>` | Success callback calls `sink.success(value)`; error calls `sink.error(error)` |
| May succeed with no value | `Mono<T>` | Call `sink.success()` to complete empty |
| Multiple events then completion | `Flux<T>` | Each callback calls `sink.next(value)`; completion callback calls `sink.complete()` |
| Multiple events and possible error | `Flux<T>` | Forward each event with `next`, errors with `error` |
| Long-lived event stream with no natural completion signal | `Flux<T>` | Subscription cancellation must unregister the listener or stop the consumer |

Do not use `Mono` for an API that can invoke the success callback multiple times. `Mono` emits at most one item; if the original API produces multiple events, use `Flux` and clearly define the completion condition.

## Bridging a single callback with Mono.create

Suppose a profile library has a callback API and returns a `Disposable` to cancel the request or unregister the callback:

```java
import reactor.core.Disposable;

interface ResultCallback<T> {
    void onSuccess(T value);
    void onFailure(Throwable error);
}

interface LegacyProfileClient {
    Disposable fetchProfile(String userId, ResultCallback<Profile> callback);
}
```

`Mono.create` provides a `MonoSink<T>` to turn callbacks into reactive signals. The example below defers calling the client until subscription and binds the client handle to the sink lifecycle:

The examples assume `legacyClient` and `eventClient` are dependencies injected into the adapter, and `Profile` and `DomainEvent` are application data types.

```java
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;
import reactor.core.Disposable;
import reactor.core.publisher.Mono;

Mono<Profile> findProfile(String userId) {
    return Mono.create(sink -> {
        AtomicReference<Disposable> callRef = new AtomicReference<>();
        AtomicBoolean cleanupRequested = new AtomicBoolean();

        Runnable cleanup = () -> {
            cleanupRequested.set(true);
            Disposable current = callRef.getAndSet(null);
            if (current != null) {
                current.dispose();
            }
        };

        // Cleanup runs on success, error, or downstream cancellation.
        sink.onDispose(cleanup::run);

        Disposable call;
        try {
            call = legacyClient.fetchProfile(userId, new ResultCallback<Profile>() {
                @Override
                public void onSuccess(Profile profile) {
                    if (profile == null) {
                        sink.success(); // Complete empty.
                    } else {
                        sink.success(profile);
                    }
                }

                @Override
                public void onFailure(Throwable error) {
                    sink.error(error);
                }
            });
        } catch (RuntimeException error) {
            sink.error(error);
            return;
        }

        // The callback may complete synchronously before fetchProfile returns its handle.
        if (!callRef.compareAndSet(null, call)) {
            call.dispose();
        }
        if (cleanupRequested.get()) {
            Disposable current = callRef.getAndSet(null);
            if (current != null) {
                current.dispose();
            }
        }
    });
}
```

A key detail is that the callback may be invoked while `fetchProfile` is still registering, before the method returns the handle. When the callback calls `sink.success` or `sink.error`, `onDispose` may run while `callRef` is still null. The `cleanupRequested` flag records the cleanup request; once the handle is returned, the adapter checks the flag and disposes the handle immediately if the subscription has already ended. `getAndSet(null)` ensures only one cleanup path claims the handle to release it.

The example assumes the `Disposable` returned by the client has an idempotent `dispose()` operation that is safe after callback completion: it cancels the request if still running and unregisters the callback/associated resources. If the original API separates `cancel request` from `unregister callback`, the adapter should keep the two operations distinct: only cancel on downstream cancellation, yet always unregister the callback on success, error, or cancellation. If the API provides no cancel handle, the adapter can stop forwarding callbacks after cancellation but cannot guarantee physical I/O stops immediately.

### success, empty, and error must preserve proper semantics

`MonoSink` has three common ways to terminate:

- `sink.success(value)` emits one value and completes.
- `sink.success()` completes without emitting a value.
- `sink.error(error)` terminates with an error.

Do not turn every “not found” case into an error if the original API contract treats it as an empty result. Conversely, do not convert connection or authentication errors into `success()`, because downstream will mistakenly treat the operation as succeeding with no data.

A well-behaved one-shot callback should invoke only one of `onSuccess` or `onFailure` once. If the library can fire duplicate callbacks or race between success and failure, the adapter should add a terminal guard using `AtomicBoolean` to accept only the first terminal signal; subsequent signals must be ignored or logged according to the application's error policy.

## Bridging an event listener with Flux.create

For APIs that emit multiple events, use `Flux.create`. For example, an event client registers a listener and returns a handle to remove it:

```java
import java.util.function.Consumer;
import reactor.core.Disposable;

interface EventListenerClient {
    Disposable listen(
        Consumer<DomainEvent> onEvent,
        Consumer<Throwable> onError,
        Runnable onComplete
    );
}
```

The adapter below uses `Flux.create` to accept callbacks that may arrive from multiple threads. It binds cleanup to `onDispose`, handles synchronous completion during registration, and chooses `LATEST` for a status stream where the most recent value matters more than intermediate states:

```java
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;
import reactor.core.Disposable;
import reactor.core.publisher.Flux;
import reactor.core.publisher.FluxSink;

Flux<DomainEvent> watchStatus() {
    return Flux.create(sink -> {
        AtomicReference<Disposable> registrationRef = new AtomicReference<>();
        AtomicBoolean cleanupRequested = new AtomicBoolean();

        Runnable cleanup = () -> {
            cleanupRequested.set(true);
            Disposable current = registrationRef.getAndSet(null);
            if (current != null) {
                current.dispose();
            }
        };

        sink.onDispose(cleanup::run);

        Disposable registration;
        try {
            registration = eventClient.listen(
                event -> {
                    if (!sink.isCancelled()) {
                        sink.next(event);
                    }
                },
                sink::error,
                sink::complete
            );
        } catch (RuntimeException error) {
            sink.error(error);
            return;
        }

        if (!registrationRef.compareAndSet(null, registration)) {
            registration.dispose();
        }
        if (cleanupRequested.get()) {
            Disposable current = registrationRef.getAndSet(null);
            if (current != null) {
                current.dispose();
            }
        }
    }, FluxSink.OverflowStrategy.LATEST);
}
```

`onDispose` runs when the sink completes, errors, or is canceled, so the listener is removed in all three cases. The flag and `AtomicReference` handle the race between downstream cancellation and `listen` returning the handle. If cancellation arrives before the handle is stored, cleanup records the request; as soon as the handle appears, the adapter disposes of it.

`LATEST` is only appropriate when callbacks are state snapshots that supersede earlier ones, such as progress percentages or current sensor readings. If every event is a transaction, message, or audit record that must be preserved intact, do not use `LATEST` or `DROP`. Choose the overflow strategy based on the data contract, not performance alone.

## Choosing Flux.create, Flux.push, and overflow strategies

`Flux.create` is suited for callbacks that can be invoked from multiple threads. It supports multi-threaded emissions and provides `FluxSink` to bridge data, errors, completion, demand, and cancellation. `Flux.push` targets sources emitting from a single thread only; do not use it if the library can invoke listeners concurrently from multiple threads.

| Strategy | Behavior when downstream cannot keep up | When appropriate |
|---|---|---|
| `BUFFER` | Buffers items awaiting consumption | Only when data volume is bounded or an external queue limit/monitor exists; the default buffer can grow unboundedly |
| `DROP` | Drops new items when they cannot be forwarded yet | Events can be skipped without affecting correctness |
| `LATEST` | Keeps the newest value replacing older pending values | State snapshots, progress updates, or latest measurements |
| `ERROR` | Emits an error when unable to forward according to demand | Data loss is unacceptable and overload must be surfaced explicitly |
| `IGNORE` | Does not throttle signals by demand at the sink | Only when downstream and source have other control mechanisms; if downstream falls behind, backpressure errors may occur |

With callback APIs that do not support pause/resume, `request(n)` from downstream cannot automatically stop the library from invoking callbacks. In that case, the overflow strategy determines how the adapter behaves. If the original API supports batch requesting, acknowledgements, or pause/resume, wire demand into that mechanism instead of merely buffering inside the adapter.

`FluxSink.onRequest(LongConsumer)` lets you react when downstream requests more data. You can use it to invoke `request(n)` or resume an external source if the API supports it. `onCancel` is suited for stopping the source when the subscriber cancels; `onDispose` is suited for cleanup that must run on every termination path. Register hooks before starting the source so early demand or cancellation is not missed.

## Wiring demand to pull-capable callback APIs

Some callback APIs actually provide a handle capable of accepting count-based requests. In that case, the adapter can forward demand from `FluxSink` to the source. General pattern:

```java
import java.util.function.Consumer;
import reactor.core.Disposable;

interface DemandHandle extends Disposable {
    void request(long count);
}

interface PullCallbackClient {
    DemandHandle listen(Consumer<DomainEvent> onEvent,
                        Consumer<Throwable> onError,
                        Runnable onComplete);
}
```

In the adapter, register `sink.onRequest(n -> handle.request(n))` to forward demand to the source and bind `handle.dispose()` to cancellation/cleanup. Because the handle is only available after `listen` returns, a real implementation needs to accumulate early demand in a concurrency-safe counter and forward any remaining demand once the handle is created. If the API can fire callbacks synchronously inside `listen`, you still must handle the race among emission, initial demand, and storing the handle.

Do not call `request(n)` on an original API if its contract does not define such an operation. For push sources that cannot be throttled, choose an appropriate overflow strategy, bound data volume at the source layer if possible, and monitor overload.

## Bridging blocking callbacks differs from asynchronous callbacks

Not every API with callbacks performs asynchronous I/O. Some libraries invoke the callback on the registration thread or do blocking work before returning a handle. In that case, placing code inside `Mono.create` does not automatically make registration non-blocking.

If the callback registration call is blocking, defer it and schedule it on an appropriate scheduler—for instance, `Mono.fromCallable` with `subscribeOn(Schedulers.boundedElastic())` for a blocking operation returning a single result. For a `create` adapter, ensure source registration does not hold the event loop; you can wrap the publisher with `subscribeOn` or perform registration on a dedicated scheduler while preserving cleanup if the subscriber cancels during registration.

If the callback API is inherently asynchronous and registering the listener is fast, there is no need to move it to `boundedElastic` merely because it uses callbacks. Let the client manage its own event loop; the callback will signal the sink when data is ready. Use `publishOn` if downstream processing needs to shift to another scheduler, and reserve CPU schedulers for CPU-bound computations.

## Cancellation must reach the original API

When downstream calls `dispose()` or an operator like `take`, `timeout`, or `switchMap` cancels upstream, the adapter must receive that request. Merely checking `sink.isCancelled()` and ignoring callbacks after cancellation prevents emitting unnecessary signals, but it does not stop an active network request, listener, or consumer.

An adapter should tie each resource to its corresponding subscription:

- One-shot request: call the request's cancel operation if still running.
- Event listener: call remove/unregister using the exact registered listener instance.
- Timer: cancel the scheduled task.
- Message consumer: stop polling or unregister the consumer, handling acknowledgements per the broker contract.
- Cursor or file stream: close the resource on completion, error, or cancellation.

If the callback API lacks a cancel operation, explicitly document the adapter's limitation: the subscriber stops receiving results, yet underlying I/O may keep running until it completes or hits the library's own timeout. Never claim cancellation stops physical work if the original API does not support it.

## Errors at registration and errors inside callbacks

There are two error points to handle:

1. **Synchronous error during registration:** the `listen` or `fetch` method throws an exception directly inside the source creation callback. Catch the appropriate exception and forward it via `sink.error(error)`.
2. **Asynchronous error:** the library invokes the error callback after successful registration. Forward that error via `sink.error(error)` so downstream can use `onErrorResume`, `retryWhen`, or handle it at the application boundary.

After `sink.error` or `sink.complete`, the source must stop callbacks and release the handle. If the library can emit multiple terminal callbacks, the adapter must guard so only the first terminal signal takes effect. Callbacks arriving after cancellation or termination must be safely ignored; do not keep calling `sink.next` as if the subscription were still active.

Do not turn cancellation into `onError`. Cancellation is a control command; an error is a terminal signal. Retries should only run when the publisher emits errors matching the retry policy, not when the caller deliberately stops the subscription.

## Testing callback adapters

An adapter should be tested with a fake client that lets you control callback timing and cancel handles. Minimum test cases include:

- Client is not called before subscription.
- Success produces exactly one value; empty result completes with no items.
- Synchronous registration errors and asynchronous callback errors both flow to `onError`.
- When downstream cancels, the client handle is disposed or canceled.
- When the source completes or errors, the listener/handle is cleaned up.
- Callbacks completing synchronously before the registration function returns the handle still do not leak the handle.
- Concurrent callback emissions do not violate sink contracts or cause unsafe state updates.
- Overflow strategy behaves properly for the data type and source rate.

Example testing cancellation with `StepVerifier` and a fake handle:

```java
import java.util.concurrent.atomic.AtomicBoolean;
import reactor.core.Disposable;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

AtomicBoolean cancelled = new AtomicBoolean();

Mono<String> source = Mono.create(sink -> {
    Disposable handle = () -> cancelled.set(true);
    sink.onDispose(handle::dispose);
});

StepVerifier.create(source)
    .thenCancel()
    .verify();

assert cancelled.get();
```

This test confirms that cancellation reaches the handle registered on the sink. For a real adapter, the fake client should also track registration count, cancel count, and listener removal count; additionally test the race where cancellation occurs right during registration. Use virtual time if the source involves timeouts or timers to avoid wall-clock-dependent tests.

## Common implementation mistakes

- **Calling the original API during publisher assembly:** the request runs even without a subscriber. Put registration inside `Mono.create`, `Flux.create`, or `defer`.
- **Forwarding callbacks while forgetting the cancel handle:** downstream disposes yet the request or listener stays alive. Bind the handle with `onCancel`/`onDispose`.
- **Cleaning up only on cancel:** listeners remain registered after `onComplete` or `onError`. Use `onDispose` for shared cleanup.
- **Ignoring registration races:** the subscriber cancels before registration returns the handle, causing the handle created after cleanup to leak. Record the cleanup request and dispose of the handle as soon as it appears.
- **Using `Mono` for multi-shot callbacks:** items after the first terminal cannot be forwarded properly. Use `Flux` for multi-event streams.
- **Using `Flux.push` for multi-threaded callbacks:** the source may emit concurrently from multiple threads. Use `Flux.create` or serialize callbacks before emitting.
- **Choosing unbounded `BUFFER` for push sources:** slow downstream causes queues to grow continuously. Choose overflow semantics per business needs and limit at the source layer if possible.
- **Treating `sink.isCancelled()` as I/O cancellation:** checking the flag only stops forwarding callbacks; you must invoke the actual cancel/unregister API.
- **Swallowing registration errors:** synchronous exceptions are lost and the subscriber never receives a terminal signal. Forward them via `sink.error`.
- **Calling nested `subscribe()` inside a callback adapter:** creates detached subscriptions, making it hard to coordinate demand, errors, and cancellation. Return a publisher so the caller composes it into the pipeline.

## Workflow for building a cancellable bridge

When bridging a callback API to Reactor, first determine the cardinality and terminal contract to pick `Mono` or `Flux`. Defer registration until subscription time, translate callbacks into signals with the right semantics, and route any registration-time exception to `onError`.

Next, locate the original API's cancel handle or unregister operation. Register cleanup before starting the source, handle the race between cancellation and obtaining the handle, and ensure cleanup runs on complete, error, and cancel. For multi-event sources, choose `create` or `push` according to producer threading and define the overflow strategy based on data-loss tolerance.

Finally, test success, empty, error, early cancellation, synchronous callback, and concurrent callback paths. A bridge integrates cleanly with Reactive Streams only when it translates signals faithfully, respects subscription lifecycle, and forwards work termination down to the underlying I/O API to the extent that API supports it.
