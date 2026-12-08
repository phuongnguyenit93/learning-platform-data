# Removing Listeners and Releasing Resources When a Source Is Cancelled

## When a Subscription Ends, the Source Must Clean Up

When building a reactive source from an external API—such as an event listener, socket, message consumer, timer, or database cursor—registration typically creates a resource that must be managed. If a subscriber cancels its subscription while the source keeps the listener attached or continues reading from a socket, resources can leak and unnecessary work keeps running.

In Reactive Streams, a subscriber can cancel via `Subscription.cancel()`. In Reactor, `subscribe` overloads typically return a `Disposable`; calling `dispose()` requests cancellation of the subscription. When building sources with `Flux.create` or `Flux.push`, `FluxSink` provides hooks to bind resource release to the source's lifecycle:

- `onCancel(...)` registers an action that runs when downstream cancels the subscription.
- `onDispose(...)` registers an action that runs when the sink is cancelled or terminates via `complete`/`error`.

If you remove a listener only upon cancellation, the listener may still remain after the source completes naturally or emits an error. Therefore, for resources that must be released on every termination path, `onDispose` is usually the key hook. You can combine both hooks when you need to distinguish cancel-specific actions from general cleanup; shared cleanup logic must be safe when invoked multiple times.

## Lifecycle of a Listener-Based Source

Suppose the application receives events from an external Java library with listener registration and removal APIs:

```java
interface EventSource {
    void addListener(java.util.function.Consumer<DomainEvent> listener);
    void removeListener(java.util.function.Consumer<DomainEvent> listener);
}

record DomainEvent(String type, String payload) {}
```

When adapting this API into `Flux<DomainEvent>`, each subscription may need to register its own listener. The listener forwards events into `FluxSink`; when the subscription ends, the source must remove the exact listener that was registered. Do not create a new listener instance when calling `removeListener`, because many event sources identify listeners by the exact object reference passed during registration.

A typical lifecycle looks like this:

```mermaid
sequenceDiagram
    participant D as Downstream
    participant R as Reactor source
    participant E as Event source
    D->>R: subscribe
    R->>E: addListener(listener)
    E-->>R: event
    R-->>D: onNext(event)
    D->>R: cancel / dispose
    R->>E: removeListener(listener)
```

If the source emits `onComplete` or `onError` before downstream cancels, the listener must also be removed. This ties the resource to the subscription lifecycle and avoids relying on callers remembering to clean up manually.

## Using `onCancel` and `onDispose` in `Flux.create`

`Flux.create` is suitable when an adapter receives callbacks from an API that can emit events asynchronously, including from multiple threads. The following example registers a listener and removes it when the sink is cancelled or terminates:

```java
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.Consumer;
import reactor.core.publisher.Flux;
import reactor.core.publisher.FluxSink;

Flux<DomainEvent> eventsFrom(EventSource source) {
    return Flux.create(sink -> {
        AtomicBoolean registered = new AtomicBoolean();
        AtomicBoolean cleanupRequested = new AtomicBoolean();

        Consumer<DomainEvent> listener = event -> {
            if (!sink.isCancelled()) {
                sink.next(event);
            }
        };

        Runnable removeListener = () -> {
            cleanupRequested.set(true);
            if (registered.compareAndSet(true, false)) {
                source.removeListener(listener);
            }
        };

        sink.onCancel(removeListener::run);
        sink.onDispose(removeListener::run);

        if (!sink.isCancelled() && !cleanupRequested.get()) {
            source.addListener(listener);
            registered.set(true);

            // Compensate if cancellation happened while addListener was running.
            if (sink.isCancelled() || cleanupRequested.get()) {
                removeListener.run();
            }
        }
    }, FluxSink.OverflowStrategy.ERROR);
}
```

The two flags serve two purposes. `cleanupRequested` records the cleanup request even if it arrives before listener registration completes. `registered` tracks whether the listener was successfully added and uses `compareAndSet` so the listener is removed only once. After `addListener` returns, the code rechecks cancellation state; thus, if cancellation occurred during registration, the listener is removed immediately once registration finishes.

The example assumes `addListener` registers atomically: when it returns normally, the listener is registered; if it fails, no partial registration remains. If an external library does not guarantee this, the adapter must handle partial registration failures and invoke the corresponding removal logic. `removeListener` should also be safe if called repeatedly or when the listener is no longer registered.

`onCancel` and `onDispose` both call the same cleanup action. When downstream cancels, both hooks can participate in the termination lifecycle; `compareAndSet` ensures listener removal runs only once. When the source calls `sink.complete()` or `sink.error(...)`, `onDispose` still runs and removes the listener even without cancellation.

`FluxSink.OverflowStrategy.ERROR` in the example clarifies the policy when the source emits faster than demand: instead of maintaining an unbounded queue, the pipeline fails with an error when delivery cannot satisfy demand under this policy. Choose the strategy according to data semantics. If every event must be processed, use a bounded queue and an explicit overflow-handling mechanism; if only the latest state matters, consider `LATEST`; if dropping events is acceptable, consider `DROP`. Overflow policy is a separate concern from listener removal, though both must be designed for long-lived event sources.

## Cancelling from Downstream and Stopping Sources Automatically

A subscriber can cancel explicitly via `Disposable.dispose()`:

```java
import reactor.core.Disposable;

Disposable subscription = eventsFrom(eventSource)
    .subscribe(event -> System.out.println("Nhận: " + event));

// When the screen or component owning the stream is closed:
subscription.dispose();
```

When `dispose()` is called, cancellation travels upstream through the pipeline to the source. The `onCancel` hook runs and the listener is removed. Subscribers can also cancel indirectly via operators. For instance, `take(10)` cancels upstream after receiving ten events:

```java
eventsFrom(eventSource)
    .take(10)
    .subscribe(
        event -> System.out.println("Nhận: " + event),
        error -> System.err.println("Lỗi nguồn: " + error.getMessage()),
        () -> System.out.println("Đã nhận đủ mười sự kiện")
    );
```

In the second example, the downstream subscriber receives `onComplete` because `take(10)` reaches its limit. Upstream receives cancellation; the sink's `onCancel` and `onDispose` hooks remove the listener. This distinction is worth noting: downstream can complete normally while upstream is cancelled to stop reading further data.

Cancellation is a request to stop, not an undo command. If a callback is currently running or the external library has an I/O operation that cannot be interrupted instantaneously, that work may take time to stop. The adapter should check cancellation status before forwarding events, stop initiating new work, and wire cancellation to the source's cancel API if supported.

## Removing Listeners When a Source Completes or Errors as Well

A source can end in several ways: running out of data, emitting an error, or being cancelled by downstream. Resource cleanup must cover all of these paths.

In a real adapter, the end-of-data callback should call `sink.complete()`, and the failure callback should call `sink.error(error)`. Both signals terminate the sink and trigger `onDispose`, so the listener is removed even if downstream never calls `dispose()`. If the adapter ignores termination signals from the source library, the subscription may stay open indefinitely even though the source has no more data.

Do not rely on `onCancel` as the sole hook for resources that must be released after normal source completion. `onCancel` represents active downstream cancellation; `onDispose` represents the sink terminating or being cancelled. If you have cancel-specific actions, put them in `onCancel`, and put shared resource release in `onDispose`.

## Managing Resources with `using`

When a reactive source owns a resource with an explicit close method, `Flux.using` or `Mono.using` is often more readable and less error-prone than writing multiple hooks manually. `using` creates the resource, uses it to build a publisher, and invokes the cleanup function when the publisher completes, errors, or is cancelled.

Example reading a file line by line:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;
import reactor.core.publisher.Flux;

Flux<String> lines = Flux.using(
    () -> Files.lines(Path.of("data.txt")),
    stream -> Flux.fromStream(stream),
    Stream::close
);
```

`Files.lines` opens a stream backed by a file resource. `Flux.using` ensures `Stream.close()` is called when consumption finishes or is cancelled. This suits resources with synchronous cleanup such as closing streams, cursors, or file handles. If the source is infinite, the subscriber must have a termination or cancellation mechanism so the resource is released.

By default, `using` performs eager cleanup: cleanup runs before the terminal signal is forwarded downstream. You can select the overload with the `eager` parameter if you need to change cleanup timing, though keeping the default is recommended unless you have a specific reason.

## Asynchronous Cleanup with `usingWhen`

Some resources must be released asynchronously, such as reactive connections, transactions, or in-flight client requests. In those cases, `usingWhen` lets you define separate cleanup handlers for three outcomes: completion, error, and cancellation.

```java
Mono<Result> loadResult(ConnectionFactory connectionFactory, String sql) {
    return Mono.usingWhen(
        connectionFactory.create(),
        connection -> connection.query(sql),
        Connection::close,
        (connection, error) -> connection.close(),
        connection -> connection.cancelQuery().then(connection.close())
    );
}
```

In the example, `connectionFactory.create()` returns `Mono<Connection>`, `query` returns `Mono<Result>`, and `close` and `cancelQuery` return `Mono<Void>`. When the query completes, `usingWhen` invokes completion cleanup; when the query errors, it invokes error cleanup; when downstream cancels, it invokes cancellation cleanup. The cancellation branch can request query cancellation first and then close the connection.

Separating the three callbacks enables accurate transaction handling. For example, on completion you can commit and close the connection; on error or cancellation you can roll back and close. Asynchronous cleanup operations must complete and handle errors according to application policy; if cleanup never finishes, resource finalization is delayed as well.

## Sharing Sources and Listener Ownership

A source created with `Flux.create` normally runs its creation callback for each subscription. With three independent subscribers, the adapter may register three separate listeners; when each subscriber cancels, its corresponding listener is removed. This fits when each subscriber requires an independent lifecycle, though it can create multiple registrations against the same event source.

If multiple subscribers should share a single listener registration, you can share the upstream publisher:

```java
Flux<DomainEvent> sharedEvents = eventsFrom(eventSource).share();
```

Active subscribers receive data from a single shared upstream subscription. When the last subscriber leaves, `share()`/ref-count cancels the upstream subscription; the cleanup hook in `eventsFrom` removes the listener. Later subscribers can trigger a new upstream subscription and register a new listener. `share()` does not retain history to replay past events.

Sharing changes resource ownership: the listener is tied to the shared upstream subscription, not individually to each downstream subscriber. Therefore, make clear what happens when one subscriber leaves, when the last subscriber leaves, or when a new subscriber joins afterward.

## Common Cleanup Mistakes

- **Removing the listener only when `dispose()` is called manually:** the source can still complete or error before the caller cancels. Bind cleanup to `onDispose` or `using`/`usingWhen`.
- **Removing a different listener object than the one registered:** keep the exact listener instance and pass that same instance to `removeListener`.
- **Cleanup invoked multiple times:** `onCancel` and `onDispose` can both run on cancellation paths. Make cleanup idempotent using state flags or idempotent resource handles.
- **Cancellation occurring during registration:** install cleanup hooks before adding the listener, recheck status after registration, and ensure no listener is left behind under race conditions.
- **Assuming cancellation immediately interrupts all external work:** wire cancellation to the actual stop API; if the library does not support cancellation, in-flight work may still complete.
- **Using synchronous cleanup for resources requiring async close:** use `usingWhen` so cleanup can be expressed as a publisher distinguishing complete, error, and cancel.
- **Forgetting overflow policies:** timely listener removal does not prevent queues from growing while the subscription is active. Choose an appropriate overflow strategy and buffer bounds.
- **Sharing a source while assuming each subscriber owns its own listener:** with `share` or `refCount`, the resource belongs to the shared upstream subscription and is removed only when that subscription is cancelled or terminates.

## Designing Sources with Safe Cleanup

When adapting a callback API or external resource into `Mono`/`Flux`, determine when the resource is created and which subscription owns it. Register cleanup as soon as the source is created; ensure cleanup runs on completion, error, and cancellation; retain the exact registered handle or listener; and make cleanup idempotent to handle races.

Next, verify how cancellation propagates through the pipeline. Operators such as `take`, `timeout`, `switchMap`, or subscribers calling `dispose()` can cancel upstream. Confirm that your source adapter receives cancellation and actually detaches listeners, stops timers, closes cursors, or cancels requests. If the resource requires asynchronous cleanup, use `usingWhen` and provide appropriate handlers for completion, error, and cancellation.

In the reactive Java ecosystem, a source has a sound lifecycle only when data, demand, and resources are managed together. Tying cleanup to the subscription ensures sources stop on time, avoids orphaned listeners, and reduces external work continuing after no subscriber needs the result.
