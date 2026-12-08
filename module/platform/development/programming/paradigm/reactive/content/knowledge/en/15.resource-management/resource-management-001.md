# Binding Resource Lifecycles to the Processing Chain Lifecycle

A reactive pipeline may use many external resources: files, data-reading streams, database connections, sessions, sockets, cursors, or a lease granted by another service. These resources must be closed or released at the right time, including when the pipeline completes normally, emits an error, or is cancelled by the subscriber.

In imperative programming, `try-with-resources` typically binds resource closing to the scope of a block. With `Mono` and `Flux`, work can continue asynchronously after the publisher-creating method has already returned. Therefore, method scope no longer aligns with the processing lifecycle. Resource creation and release must be bound directly to the subscription and the publisher's terminal signals.

This lesson belongs to the `REACTIVE_PROGRAMMING` module, where learners practice asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure, while using `Mono`, `Flux`, operator composition, schedulers, error handling, and pipeline testing in the Java ecosystem. The content focuses on how to own resources within a pipeline, choosing between `using` and `usingWhen`, handling cancellation, and testing resource release.

## 1. Why Must Resource Scope Follow the Subscription?

A publisher is typically built before any subscriber exists. If a resource is opened at assembly time, it may be created long before processing starts, unintentionally shared, or never closed if the publisher is never subscribed to.

Unsafe example:

```java
Stream<String> lines = Files.lines(path);

Flux<String> content = Flux.fromStream(lines);
```

`Files.lines(path)` opens the file as soon as the code executes. If there is no subscriber, the stream remains open. If multiple subscribers use this publisher, they may access the same `Stream`, whereas a Java `Stream` can only be consumed once and cannot be reused after it has been closed.

Instead, create the resource when the subscription starts and release it when the subscription ends:

```java
Flux<String> content = Flux.using(
    () -> Files.lines(path),
    Flux::fromStream,
    Stream::close
);
```

`Flux.using` manages the resource per subscription. Each subscriber gets its own file stream; Reactor invokes the cleanup function when the stream terminates or is cancelled. Creating the publisher does not open the file yet.

### Basic Lifecycle

```text
Assembly: create pipeline description
             |
             v
Subscription starts
             |
             v
Resource supplier creates resource
             |
             v
Resource closure creates processing Publisher
             |
             v
       onNext ...
             |
       +-----+------+----------------+
       |            |                |
   onComplete    onError           cancel
       |            |                |
       +------------+----------------+
                    |
                    v
             Cleanup resource
```

A subscription owns the resource it creates. The resource must be released regardless of which way the processing branch ends. This is a key principle when working with asynchronous publishers.

## 2. `using`: Managing Resources with Synchronous Cleanup

`Flux.using` and `Mono.using` are suitable for resources with synchronous release operations, such as a `Stream`, reader, cursor, or an object implementing `AutoCloseable`.

Conceptually, `using` accepts three functions:

1. **Resource supplier:** creates the resource upon subscription.
2. **Resource closure:** uses the resource to create the `Publisher` that emits results.
3. **Cleanup consumer:** releases the resource after processing ends.

Example of reading a file line by line:

```java
Flux<String> readLines(Path path) {
    return Flux.using(
        () -> Files.lines(path),
        Flux::fromStream,
        Stream::close
    ).subscribeOn(Schedulers.boundedElastic());
}
```

`Files.lines` and reading from the stream are potentially blocking I/O operations. `subscribeOn(Schedulers.boundedElastic())` shifts the subscription process and corresponding source work onto a scheduler suited for blocking tasks. Cleanup also belongs to the source lifecycle; avoid shifting reading to one thread and then closing the resource from a place that is not coordinated with the reading process.

### A Separate Resource Is Created for Each Subscriber

```java
AtomicInteger opened = new AtomicInteger();
AtomicInteger closed = new AtomicInteger();

Flux<Integer> values = Flux.using(
    () -> {
        opened.incrementAndGet();
        return new StringReader("10\n20\n30");
    },
    reader -> Flux.generate(sink -> {
        try {
            int value = reader.read();
            if (value == -1) {
                sink.complete();
            } else {
                sink.next(value);
            }
        } catch (IOException error) {
            sink.error(error);
        }
    }),
    reader -> {
        try {
            reader.close();
        } catch (IOException error) {
            throw new UncheckedIOException(error);
        } finally {
            closed.incrementAndGet();
        }
    }
);
```

Each `values.subscribe(...)` call creates a new `StringReader`, reads its content according to demand, and cleans up the corresponding reader. Two subscriptions create two independent resource lifecycles. `Flux.generate` reads only one more character when downstream requests the next element.

### Default Cleanup and Eager Mode

`using` has an overload that allows specifying `eager`. In eager mode, cleanup runs before the terminal signal is forwarded to the subscriber. This is the default behavior of the commonly used overload. When `eager` is set to `false`, the terminal signal is forwarded first and cleanup runs afterward.

Usually, eager cleanup should be kept so that the subscriber only observes completion after the resource has been released. If cleanup throws an exception, keep in mind that a cleanup error can affect the terminal signal; log and handle it according to the application's error policy.

### When to Use `using`?

- The resource is created by a synchronous call.
- Closing the resource is a synchronous operation such as `close()`.
- Each subscription owns its own resource instance.
- All work using the resource can be expressed as a `Mono` or `Flux`.

If the cleanup operation is asynchronous and returns a `Publisher`, consider `usingWhen`.

## 3. `usingWhen`: Managing Asynchronous Cleanup

Some resources must be released via a reactive operation: R2DBC connections, sessions from an asynchronous client, distributed leases, or resources that must send a network request to close. You should not invoke an asynchronous cleanup function and ignore the publisher it returns; doing so prevents Reactor from coordinating the cleanup lifecycle with terminal signals.

`usingWhen` accepts a resource-creating publisher, a resource-consuming function, and separate cleanup functions for three cases:

- Normal completion (`onComplete`).
- Error handling (`onError`).
- Subscriber cancellation (`cancel`).

Example with an asynchronous session:

```java
interface AsyncSession {
    Mono<String> fetch(String key);
    Mono<Void> release();
}

Mono<String> load(String key) {
    return Mono.usingWhen(
        sessionFactory.open(),
        session -> session.fetch(key),
        AsyncSession::release,
        (session, error) -> session.release(),
        AsyncSession::release
    );
}
```

`sessionFactory.open()` returns a publisher that creates the session. The resource closure uses the session to load data. `release()` returns a `Mono<Void>` so Reactor can coordinate the release operation across all three branches. For complete and error, the downstream terminal signal is emitted after cleanup finishes; for cancel, cleanup is subscribed to and executed even though the subscriber has requested cancellation.

In real systems, per-branch cleanup may differ. For example, with a transaction, the complete branch needs to commit and then close the connection; the error and cancel branches need to rollback and then close the connection. Express the entire chain of operations as a publisher and ensure resource closing is still performed if commit or rollback fails.

### Comparing Synchronous and Asynchronous Cleanup

| Criterion | `using` | `usingWhen` |
|---|---|---|
| Resource creation | Synchronous supplier on subscribe. | Resource-creating publisher on subscribe. |
| Resource usage | Returns a `Publisher` from the resource closure. | Returns a `Publisher` from the resource closure. |
| Cleanup | Synchronous `Consumer`. | Cleanup functions returning a `Publisher`. |
| Termination branches | One shared cleanup function. | Can define separate complete, error, and cancel branches. |
| Examples | `Stream`, reader, synchronous cursor. | Reactive session, async lease, R2DBC connection. |

If cleanup needs multiple asynchronous steps, `usingWhen` lets you compose them using `then`, `onErrorResume`, and other operators. Cleanup publishers can also emit errors; do not assume closing a resource always succeeds.

## 4. Cancelling a Subscription Must Also Release Resources

A common mistake is closing a resource only in the completion or error branch. However, a subscriber can leave before the source terminates by calling `cancel()` or disposing a `Disposable`.

For example, an HTTP endpoint may have its client disconnect while reading a file or querying data. If the resource is only closed in `onComplete`, the connection or file descriptor may remain held.

With `using`, cleanup is called when the subscription is cancelled. With `usingWhen`, the dedicated cancel cleanup branch runs and the cleanup publisher is coordinated by Reactor in the termination lifecycle.

```java
Flux<Long> ticks = Flux.using(
    () -> openSubscriptionLease(),
    lease -> Flux.interval(Duration.ofSeconds(1))
        .map(ignored -> lease.nextValue()),
    SubscriptionLease::close
);
```

If downstream cancels `ticks`, the lease is closed. This is essential for long-lived sources such as WebSockets, message listeners, or sensor streams: a subscription may live for a long time and never complete on its own.

### Cancel Is Not a Terminal Signal

`cancel()` is a control request from the subscriber. The publisher does not send `onComplete` just to acknowledge cancellation. Therefore, cleanup must not depend solely on callbacks observing `onComplete`.

`doOnTerminate` runs on complete or error but does not include cancel. `doFinally` observes complete, error, and cancel, making it useful for recording metrics or performing synchronous side effects after a subscription ends. However, `doFinally` does not accept a cleanup publisher and is not a replacement for `using`/`usingWhen` when managing asynchronous resources.

## 5. Do Not Open Resources Before the Pipeline Is Subscribed To

Avoid creating resources outside the resource supplier:

```java
// Avoid: opens the file immediately when building the publisher.
Stream<String> stream = Files.lines(path);
Flux<String> unsafe = Flux.fromStream(stream);
```

Create the resource inside the resource supplier. `using` both defers opening the file until subscription and ties cleanup to the publisher's lifecycle:

```java
Flux<String> safe = Flux.using(
    () -> Files.lines(path),
    Flux::fromStream,
    Stream::close
);
```

`defer` can also defer a resource creation operation, but by itself it does not define cleanup. If `defer` is used, it must still be combined with `using` or `usingWhen` to ensure the resource is released on complete, error, and cancel. `doFinally` can observe cancel and terminal signals, but its callback cannot return an asynchronous cleanup publisher; exceptions thrown inside the callback are also not a reliable mechanism for reporting cleanup errors to the subscriber.

Do not call `subscribe()` inside the resource closure to run an independent task and return immediately. If you do, the outer publisher may complete and close the resource before the inner task finishes. Return the inner publisher so it becomes part of the processing chain:

```java
Mono<Result> safe = Mono.usingWhen(
    sessionFactory.open(),
    session -> session.execute(command),
    AsyncSession::release,
    (session, error) -> session.release(),
    AsyncSession::release
);
```

Reactor can only manage the lifecycle of work included in the returned publisher. A fire-and-forget task subscribed separately sits outside that ownership chain.

## 6. Resources and Source-Sharing Operators

The resource supplier of `using` or `usingWhen` runs per upstream subscription. If a publisher is shared via `share`, `publish().refCount()`, or `cache`, multiple downstream subscribers may share a single upstream subscription and therefore share a single resource.

Example:

```java
Flux<Event> shared = Flux.using(
    this::openEventStream,
    EventStream::events,
    EventStream::close
).share();
```

When the first subscriber arrives, the upstream source is subscribed to and opens one event stream. Joining subscribers can receive data from that same stream. Cancelling one subscriber does not necessarily close the resource if other subscribers remain and the sharing policy keeps upstream active. Cleanup runs only when upstream is disconnected or terminates.

With `cache`, the resource is held while upstream loads data. Once upstream terminates, cleanup runs; later subscribers receive the cached signals and do not reopen the resource while the cache remains valid. This can suit finite results, but not cases where a live source must be opened fresh for each observer.

Define ownership scope clearly:

- Separate resource per subscriber: keep the source cold and do not share the upstream subscription.
- One shared resource for multiple concurrent subscribers: share upstream and define when the last subscriber leaving closes the source.
- Results stored for replay: cache/replay and define TTL, memory bounds, and data lifecycle.

Do not assume every `subscribe` call always opens a new resource. Sharing operators can change the number of upstream subscriptions.

## 7. Long-Lived Resources and Non-Completing Sources

A `Flux` may never emit `onComplete`, such as a WebSocket source or continuous event stream. In that case, the resource bound to the subscription is held until an error occurs or the subscriber cancels.

This is not a leak if the subscription is still active and the resource is still needed. However, if the subscriber disappears without cancelling, the resource may be held longer than intended.

For long-lived sources, design for:

- Cancelling the subscription when the client leaves or when the service stops.
- Timeouts or heartbeats if the source needs to detect lost connections.
- Releasing listeners, sockets, timers, and connections during cleanup.
- Not creating auxiliary subscriptions without keeping the `Disposable` or having a cancel mechanism.
- Bounding buffers and prefetch so a slow source does not retain unbounded data.
- Monitoring open resource counts, subscription lifetimes, and cleanup failure counts.

If the application owns a long-lived subscription at the service layer, keep the subscription handle and cancel it during service shutdown lifecycle. Avoid creating a resource inside a singleton bean and letting individual requests use it without clear sharing rules.

## 8. Handling Errors During Resource Usage and Release

There are at least three error sources to consider:

1. **Resource creation error:** the resource supplier or acquisition publisher fails. When resource creation fails, there is no instance to clean up.
2. **Error inside resource closure:** querying, reading a file, or processing data emits `onError`. Cleanup must still run for the created resource.
3. **Cleanup error:** the close or release operation fails. This error can affect the final terminal signal.

With `using`, cleanup is a `Consumer`, so cleanup errors are thrown synchronously. With `usingWhen`, cleanup returns a publisher and can fail asynchronously. Decide how to log, preserve the original error, add the cleanup error as a suppressed exception, or convert the cleanup error into an operational error per application policy.

Example of handling a rollback error while still attempting to close the session:

```java
Mono<Void> rollbackAndClose(AsyncSession session) {
    return session.rollback()
        .onErrorResume(rollbackError -> {
            log.warn("Rollback failed", rollbackError);
            return Mono.empty();
        })
        .then(session.release());
}
```

In the error branch of `usingWhen`, you can call a cleanup function like the one above. If rollback fails, the publisher still proceeds to the release step. Consider how to preserve the rollback error for investigation, especially when an initial processing error has already occurred.

Avoid broadly wrapping the entire pipeline in `onErrorResume(error -> Mono.empty())` just to guarantee cleanup. That can turn a business error into normal completion and hide the fact that data was not processed.

## 9. Testing Resource Release

Tests should verify not only output data; they must verify that cleanup runs properly on complete, error, and cancel.

Example verifying cleanup on cancel:

```java
AtomicBoolean closed = new AtomicBoolean();

Flux<Long> source = Flux.using(
    () -> new SubscriptionLease(closed),
    lease -> Flux.interval(Duration.ofSeconds(1)),
    SubscriptionLease::close
);

StepVerifier.withVirtualTime(() -> source)
    .thenCancel()
    .verify();

assertTrue(closed.get());
```

Assume `SubscriptionLease.close()` sets the `closed` flag to `true`. The test verifies that when the subscription is cancelled, synchronous cleanup was invoked.

For asynchronous cleanup, verify that the terminal signal only appears after the cleanup publisher completes:

```java
AtomicBoolean released = new AtomicBoolean();

Mono<String> source = Mono.usingWhen(
    Mono.just(new AsyncLease(released)),
    lease -> Mono.just("done"),
    AsyncLease::release,
    (lease, error) -> lease.release(),
    AsyncLease::release
);

StepVerifier.create(source)
    .expectNext("done")
    .verifyComplete();

assertTrue(released.get());
```

The example assumes `AsyncLease.release()` returns `Mono<Void>` and sets the flag only after the release operation completes. In a real project, also test acquisition failure, resource closure failure, cleanup failure, rollback failure, and cancellation occurring while async cleanup is in progress.

A lifecycle test suite should cover:

- Normal completion: resource is closed exactly once.
- Source error: resource is still closed.
- Subscriber cancel: resource is closed even without `onComplete`.
- Acquisition error or empty acquisition: cleanup is not called on a non-existent resource.
- Asynchronous cleanup: terminal outcome follows cleanup outcome.
- Multiple subscribers: number of opened resources matches cold/shared semantics.
- Retry: each new subscription creates and releases the proper resource instance.
- Long-lived source: resource stays open while the subscription is active and is closed on cancel.

## 10. Real-World Scenario: Managing a Session During Request Processing

A service needs to open a session to a search system, query data, and then release the session. The session is allocated asynchronously and the close operation also returns `Mono<Void>`.

```java
Mono<SearchResult> search(String query) {
    return Mono.usingWhen(
        searchSessionFactory.open(),
        session -> session.search(query),
        SearchSession::close,
        (session, error) -> session.abort()
            .onErrorResume(abortError -> {
                log.warn("Session abort failed", abortError);
                return Mono.empty();
            })
            .then(session.close()),
        session -> session.cancel()
            .onErrorResume(cancelError -> {
                log.warn("Session cancellation failed", cancelError);
                return Mono.empty();
            })
            .then(session.close())
    );
}
```

The complete branch closes the session normally. The error branch aborts the in-progress operation and then closes the session. The cancel branch sends a cancellation signal to the session and then closes it. The `abort`, `cancel`, and `close` methods in the example are illustrative APIs; in a real application, use the client's actual protocol and ensure `close` is still invoked if the abort/cancel step fails.

If a query can run for a long time, the HTTP client may disconnect before the query finishes. When the downstream subscription is cancelled, `usingWhen` executes the cancel cleanup branch, allowing the session to be reclaimed. There is no need to wait for the query to finish on its own before releasing the resource.

## 11. Resource Ownership Design Checklist

- Create resources inside a resource supplier or `defer`, never open them at assembly time.
- Identify which resources a subscription owns and who has authority to close them.
- Use `using` for synchronous cleanup; use `usingWhen` for asynchronous acquisition/cleanup.
- Define cleanup for complete, error, and cancel.
- Return a publisher from the resource closure; do not call fire-and-forget `subscribe()` inside it.
- Offload blocking I/O onto an appropriate scheduler such as `boundedElastic`.
- Understand how `share`, `refCount`, and `cache` alter upstream subscription counts and resource scope.
- For long-lived sources, keep the subscription handle and cancel it when the client leaves or the service shuts down.
- Specify how cleanup errors are handled and how the original error is preserved.
- Test cleanup across complete, error, cancel, retry, and multiple subscribers.
- Monitor open resource counts, lifetimes, and release failures.

When resources are created and released within the same subscription scope, a pipeline can process asynchronously while maintaining clear ownership. `using` fits resources with synchronous cleanup; `usingWhen` coordinates asynchronous cleanup operations per termination branch. Combining these two tools with cancellation, schedulers, and lifecycle testing helps prevent leaks of file descriptors, connections, sessions, and off-heap resources.
