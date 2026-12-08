# Opening, Using, and Closing Resources on Every Termination Path

A reactive pipeline often reads files, holds database cursors, borrows connections, opens response bodies, or acquires a lease from a pool. These resources must be released when the stream completes, emits an error, or is cancelled. If a resource is opened at pipeline assembly time and subscription lifecycle management is forgotten, the application can leak connections, file descriptors, or pool slots. Reactor provides `using` and `usingWhen` to bind a resource's lifecycle to a Publisher's lifecycle.

This lesson belongs to the **Resource Management** chapter of the `REACTIVE_PROGRAMMING` module. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; learners practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. The focus here is opening resources at the right time, keeping them open while consuming data, and closing them on every termination path, including cancellation.

After this lesson, you will be able to:

- Explain why a resource's lifetime must be tied to a subscription.
- Use `Flux.using` or `Mono.using` for resources with synchronous cleanup operations.
- Use `usingWhen` when releasing a resource returns an asynchronous Publisher.
- Distinguish cleanup on completion, on error, and on cancellation.
- Place fallbacks, timeouts, and schedulers so that resources are not held longer than necessary.
- Test resource opening and closing on success, error, and cancellation paths.

## 1. Resource Lifecycle in a Reactive Pipeline

In imperative code, we typically use `try-with-resources` to bound the scope of resource usage:

```java
try (InputStream input = Files.newInputStream(path)) {
    return readAll(input);
}
```

The `try` block wraps the entire read operation. Upon leaving the block, the stream is closed whether the operation succeeds or throws an exception.

In reactive code, a pipeline-building method usually returns a `Mono` or `Flux` before data is actually consumed. The following snippet is wrong:

```java
Flux<Row> rows;
try (Cursor cursor = database.openCursor()) {
    rows = cursor.rows();
}

return rows;
```

The cursor is closed as soon as the method returns, while `rows` may not have been subscribed to or finished reading yet. A Publisher only describes work to be performed; it does not necessarily consume data at assembly time.

Let Reactor manage the resource scope:

```text
subscribe
   |
   v
acquire resource
   |
   v
consume Publisher
   |
   +---- onComplete ----+
   |                    |
   +---- onError -------+----> cleanup resource
   |                    |
   +---- cancel --------+
                        |
                        v
                   release resource
```

Each subscription has its own lifecycle. A resource should be opened when the subscription starts and released when the subscription terminates or is cancelled. That is why resource-management operators take a resource-creation function, a function creating a Publisher that uses the resource, and a cleanup function.

## 2. `using`: Managing Resources with Synchronous Cleanup

`Flux.using` and `Mono.using` are appropriate when releasing the resource is synchronous. You can picture the basic signature as follows:

```java
using(
    resourceSupplier,
    sourceFactory,
    resourceCleanup
)
```

- `resourceSupplier` creates the resource when subscribed to.
- `sourceFactory` receives the resource and returns a Publisher using that resource.
- `resourceCleanup` releases the resource when the Publisher terminates or is cancelled.

Example using a synchronous cursor:

```java
interface Cursor extends AutoCloseable {
    Flux<Row> rows();

    @Override
    void close(); // This API does not declare checked exceptions.
}

Flux<Row> readRows(CursorFactory cursorFactory) {
    return Flux.using(
        cursorFactory::open,
        Cursor::rows,
        Cursor::close
    );
}
```

`cursorFactory.open()` is invoked only upon subscription. Reactor passes the cursor to `Cursor::rows`, emits rows from the returned Publisher, and calls `close()` when the stream completes, errors, or is cancelled. Each subscription creates a new cursor instead of sharing a previously opened cursor across multiple subscribers.

With `Mono`, usage is similar:

```java
Mono<Report> readReport(ReportReaderFactory factory) {
    return Mono.using(
        factory::open,
        ReportReader::read,
        ReportReader::close
    );
}
```

Here, `ReportReader::read` returns `Mono<Report>`, while `close()` releases the reader synchronously. Choose `using` when cleanup can genuinely complete immediately in a synchronous call without waiting for another Publisher.

### Cleanup Scope and Eager Mode

The basic overload of `using` performs cleanup when the source ends. Reactor also has an overload accepting an `eager` parameter to control cleanup timing relative to forwarding the terminal signal downstream:

```java
Flux<Row> rows = Flux.using(
    cursorFactory::open,
    Cursor::rows,
    Cursor::close,
    true // eager cleanup
);
```

With eager cleanup, Reactor performs cleanup before forwarding the terminal signal downstream. With non-eager cleanup, the terminal signal is forwarded first and cleanup runs afterward. If cleanup can throw an exception, eager mode can make a cleanup failure an observable pipeline error; non-eager mode may mean cleanup errors can no longer alter the already-forwarded terminal signal. Choose based on whether the caller needs to know if cleanup failed.

Cleanup should be short, safe to invoke on the cancellation path, and independent of downstream continuing to process data. If closing can block, do not execute it on an event-loop thread; consider an asynchronous cleanup API or offload the blocking part to an appropriate scheduler.

## 3. `usingWhen`: Managing Asynchronous Cleanup

Some resources cannot be released with a simple synchronous call. For example, closing a reactive connection, rolling back a transaction, returning a lease via a remote service, or releasing a resource requiring I/O. When cleanup returns a `Publisher`, use `usingWhen`.

`usingWhen` lets you specify separate cleanup for three termination paths:

```java
usingWhen(
    resourcePublisher,
    resourceToPublisher,
    asyncComplete,
    asyncError,
    asyncCancel
)
```

- `resourcePublisher` emits the acquired resource.
- `resourceToPublisher` uses the resource and produces the main data stream.
- `asyncComplete` returns the cleanup Publisher when the source completes normally.
- `asyncError` receives the resource and error to clean up when the source errors.
- `asyncCancel` returns the cleanup Publisher when the subscription is cancelled.

Example with a cursor that has an asynchronous close operation:

```java
interface AsyncCursor {
    Flux<Row> rows();
    Mono<Void> closeAsync();
}

Mono<AsyncCursor> acquireCursor();

Flux<Row> readRows() {
    return Flux.usingWhen(
        acquireCursor(),
        AsyncCursor::rows,
        AsyncCursor::closeAsync,
        (cursor, error) -> cursor.closeAsync(),
        AsyncCursor::closeAsync
    );
}
```

When `rows()` completes, Reactor subscribes to the Publisher returned by `closeAsync()` and coordinates termination with cleanup. When the source errors, the `asyncError` callback receives both the cursor and the exception. When downstream cancels, the `asyncCancel` callback is used to release the cursor.

The example above uses the same close operation for all three paths. In applications with transactions, cleanup typically differs:

```java
Flux<Row> queryInTransaction() {
    return Flux.usingWhen(
        connectionFactory.create(),
        connection -> connection.beginTransaction()
            .thenMany(executeQuery(connection)),
        connection -> connection.commitTransaction()
            .then(connection.close()),
        (connection, error) -> rollbackAndClose(connection, error),
        connection -> rollbackAndClose(connection, null)
    );
}
```

`rollbackAndClose` in the example is an application function you must implement to ensure the connection is closed even if rollback encounters an error. When the transaction ends normally, commit and then close the connection. On error or cancellation, roll back according to policy and then close the connection. Exact connection API names depend on the driver, such as R2DBC.

The crucial point is that asynchronous cleanup must be expressed as a Publisher so Reactor can subscribe to it and coordinate its lifecycle. Never call an async function and discard the Publisher it returns; without a subscription, the cleanup operation may never execute.

## 4. Why Must Cancellation Also Release Resources?

A subscription does not end only via `onComplete` or `onError`. A subscriber may call `cancel()` when a user leaves a page, an HTTP request aborts, a timeout occurs, or downstream no longer needs data.

If cleanup is placed only in `doOnComplete` or `doOnError`, resources can remain held when cancellation happens. `using` and `usingWhen` bind cleanup to the cancellation path as well.

```java
Flux<Row> rows = Flux.usingWhen(
    acquireCursor(),
    AsyncCursor::rows,
    AsyncCursor::closeAsync,
    (cursor, error) -> cursor.closeAsync(),
    cursor -> cursor.closeAsync()
);
```

In the example, the final callback is cleanup for cancellation. If the source is a long-running or potentially non-completing stream, this path is especially important.

### `doFinally` for Observing the Lifecycle

`doFinally` receives a `SignalType` after a subscription terminates via complete, error, or cancel:

```java
Flux<Event> events = eventSource
    .doFinally(signalType ->
        log.debug("Subscription ended with {}", signalType)
    );
```

`doFinally` is well suited for recording metrics, logging, or updating counters. Its callback is synchronous and does not accept a cleanup Publisher to await. Therefore, do not use `doFinally` as the primary mechanism to close resources needing asynchronous cleanup. For actual resources, use `using` or `usingWhen`.

`doOnTerminate` observes complete and error but does not cover cancellation. `doOnCancel` observes cancellation. When you need to observe all three termination signals with a single hook, `doFinally` is usually clearer.

## 5. Placing Fallbacks Outside the Resource Scope

The placement of error-recovery operators affects when a resource is closed. If the primary source uses a cursor and may fail, it is usually better to let `using`/`usingWhen` finish and release the cursor before running a fallback that does not need the cursor.

```java
Flux<Row> rows = readRowsFromPrimaryStore()
    .onErrorResume(StoreUnavailableException.class,
        error -> readRowsFromBackupStore());
```

If `readRowsFromPrimaryStore()` is built with `usingWhen`, the primary source's error crosses the resource-management boundary; cursor cleanup runs first and then the error reaches the outer `onErrorResume`. Afterward, the backup Publisher is subscribed to.

Conversely, if the fallback is placed inside `resourceToPublisher`, the primary resource scope may stay open while the fallback runs:

```java
Flux<Row> rows = Flux.usingWhen(
    acquireCursor(),
    cursor -> cursor.rows()
        .onErrorResume(error -> readRowsFromBackupStore()),
    AsyncCursor::closeAsync,
    (cursor, error) -> cursor.closeAsync(),
    AsyncCursor::closeAsync
);
```

In this structure, the fallback branch is part of the Publisher using the cursor. If the fallback does not need the cursor, holding the resource for the entire duration of the fallback can exhaust the pool faster. Place fallbacks outside the resource scope when that resource is no longer needed.

## 6. Blocking Resources and Schedulers

`using` does not automatically switch work to another scheduler. If `resourceSupplier`, the source, or cleanup performs blocking I/O, they may execute on the subscribing thread or the signal-emitting thread. In a Reactor application using an event loop, this can slow down many other requests.

If open/read/close APIs are blocking, offload that work onto an appropriate scheduler. A simple example for a blocking operation producing a single result:

```java
Mono<Report> report = Mono.fromCallable(() -> {
        try (ReportReader reader = reportReaderFactory.open()) {
            return reader.read();
        }
    })
    .subscribeOn(Schedulers.boundedElastic());
```

Here, the entire imperative lifecycle resides inside the `Callable`, so `try-with-resources` encompasses both reading and closing. `boundedElastic` fits bounded blocking work; avoid shifting every operator onto this scheduler if the source is already non-blocking.

If you need to emit a long stream from a blocking resource, use `using` to hold the resource per subscription and ensure both reading and cleanup run on the proper scheduler. Avoid spawning a thread per element or making blocking calls inside `map`/`doOnNext` on the event loop.

## 7. Testing Resource Release

A good test should confirm that the resource is opened the exact expected number of times and that cleanup executes on every termination path. You can use `AtomicInteger` to observe acquire and release counts.

### Cleanup on Completion

```java
AtomicInteger opened = new AtomicInteger();
AtomicInteger closed = new AtomicInteger();

Flux<Integer> source = Flux.using(
    () -> {
        opened.incrementAndGet();
        return new Object();
    },
    resource -> Flux.just(1, 2, 3),
    resource -> closed.incrementAndGet()
);

StepVerifier.create(source)
    .expectNext(1, 2, 3)
    .verifyComplete();

assertThat(opened.get()).isEqualTo(1);
assertThat(closed.get()).isEqualTo(1);
```

### Cleanup on Error

```java
AtomicInteger closed = new AtomicInteger();

Flux<Integer> source = Flux.using(
    Object::new,
    resource -> Flux.concat(
        Flux.just(1),
        Flux.error(new IllegalStateException("broken"))
    ),
    resource -> closed.incrementAndGet()
);

StepVerifier.create(source)
    .expectNext(1)
    .expectErrorMessage("broken")
    .verify();

assertThat(closed.get()).isEqualTo(1);
```

### Cleanup on Cancellation

```java
AtomicInteger closed = new AtomicInteger();

Flux<Integer> source = Flux.using(
    Object::new,
    resource -> Flux.<Integer>never(),
    resource -> closed.incrementAndGet()
);

StepVerifier.create(source)
    .expectSubscription()
    .thenCancel()
    .verify();

assertThat(closed.get()).isEqualTo(1);
```

### Asynchronous Cleanup with `usingWhen`

```java
AtomicInteger closed = new AtomicInteger();

Flux<Integer> source = Flux.usingWhen(
    Mono.fromSupplier(Object::new),
    resource -> Flux.just(1, 2),
    resource -> Mono.fromRunnable(closed::incrementAndGet),
    (resource, error) -> Mono.fromRunnable(closed::incrementAndGet),
    resource -> Mono.fromRunnable(closed::incrementAndGet)
);

StepVerifier.create(source)
    .expectNext(1, 2)
    .verifyComplete();

assertThat(closed.get()).isEqualTo(1);
```

In the test examples, cleanup is simulated using `AtomicInteger`. With real cleanup, also test cleanup Publisher completion, cleanup failure, and slow cleanup. If cleanup can fail, define whether that error is propagated downstream, logged, or handled according to policy.

In addition, test multiple subscriptions to verify each subscriber gets its own resource and each resource is released only once. Use `StepVerifier` to actively cancel rather than waiting for an infinite source to terminate on its own.

## 8. Common Mistakes

| Anti-pattern | Consequence | Resolution |
|---|---|---|
| Opening resources during pipeline assembly | Resources may be shared across subscribers or opened too early. | Create resources inside `using`/`usingWhen` on subscribe. |
| Closing resources before the Publisher is consumed | Downstream reads from an already-closed resource. | Let the management scope cover subscription and consumption. |
| Cleaning up only in `doOnComplete` | Cancellation or errors may skip cleanup. | Use `using` or `usingWhen`. |
| Using `using` for asynchronous cleanup | Does not wait for the cleanup Publisher to complete. | Use `usingWhen` with cleanup callbacks returning a Publisher. |
| Ignoring the Publisher returned by an async close method | Cleanup may never be subscribed to, leaving the resource unreleased. | Return the cleanup Publisher to `usingWhen` so Reactor coordinates it. |
| Placing a resource-free fallback inside the resource scope | Holds the cursor/connection for the entire fallback duration. | Place the fallback outside `usingWhen` if the resource is no longer needed. |
| Performing blocking cleanup on the event loop | Slows down other subscriptions. | Use an async API or offload blocking work to an appropriate scheduler. |
| Failing to test the cancellation path | Leaks appear only when clients disconnect or time out. | Add cancellation tests and verify cleanup. |

## 9. Resource Management Checklist

Before deploying a pipeline to production, verify that:

- Resources are created upon subscription, never opened prematurely at pipeline assembly.
- Each subscription has clear resource ownership.
- Cleanup runs on complete, error, and cancel.
- `using` is used for synchronous cleanup and `usingWhen` for asynchronous cleanup.
- Async cleanup is returned as a Publisher and subscribed to.
- Fallbacks do not hold unnecessary resources while running.
- Blocking open/read/close operations do not run on event-loop threads.
- Errors during cleanup have a clear observation and handling policy.
- Tests cover success, error, cancellation, multiple subscriptions, and cleanup failure paths.

Proper resource management helps `Mono`/`Flux` pipelines maintain clean lifecycles even when the source fails or downstream cancels. `using` and `usingWhen` bind acquisition and release to the subscription, while proper placement of fallbacks and schedulers ensures resources are held only as long as needed without blocking other processing streams.
