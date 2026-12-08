# Verifying Zero Leaks of Files, Connections, and Listeners

A reactive pipeline can run for a long time, be subscribed to multiple times, or be cancelled mid-stream. Each subscription may open a file, borrow a connection from a connection pool, or register an event listener. If resources are not released when the pipeline completes, emits an error, or is cancelled, the application can gradually exhaust file descriptors, exhaust connections, or continue receiving events after no consumer remains.

Checking for resource leaks therefore requires examining the entire subscription lifecycle, including abnormal termination paths. Project Reactor provides `using` and `usingWhen` to bind resource allocation to Publisher consumption; testing tools and metrics help confirm that resources are closed the right number of times and at the right moment.

This lesson belongs to the **Resource Management** chapter of the `REACTIVE_PROGRAMMING` module. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; the content below connects the Publisher–Subscriber lifecycle with Mono, Flux, schedulers, error handling, and Java pipeline testing.

Code snippets use Project Reactor. Names such as eventBus, connectionFactory, Session, or logger represent application components; replace them with your project's actual APIs and add corresponding imports.

## Learning Objectives

After this lesson, you will be able to:

- Identify resources that must be closed or cancelled per subscription.
- Explain why standard `try-with-resources` is unsuitable when a Publisher is consumed only after the method returns.
- Use `Flux.using` or `Mono.using` for resources with synchronous release operations.
- Use `usingWhen` for resources needing asynchronous release on complete, error, or cancel.
- Design safe cleanup for files, connections, and listeners, even when processing steps fail.
- Write tests covering all termination paths and track metrics to detect leaks in production.

## 1. Resources Must Live Alongside the Subscription

In synchronous code, resource lifecycles are typically expressed using a `try/finally` or `try-with-resources` block:

~~~java
try (var input = Files.newInputStream(path)) {
    return input.readAllBytes();
}
~~~

The file is opened, read, and closed within a single method call. By the time the method returns, the resource has already been released.

Reactive Publishers operate lazily. Building a `Flux` or `Mono` usually only describes work; reading data and emitting signals begin when a subscriber attaches. Consequently, the following code has a lifecycle bug:

~~~java
Flux<String> lines;

try (Stream<String> fileLines = Files.lines(path)) {
    lines = Flux.fromStream(fileLines);
}

return lines;
~~~

The `try` block ends immediately after creating the Publisher. The file stream is already closed before any subscriber consumes `lines`. Trying to keep the Stream open externally forces the application to determine manually which subscriber owns it and when to close it, including across multiple subscriptions or cancellations.

The proper approach is allocating the resource when subscription starts and tying the release operation to the Publisher's lifecycle. Each subscription then has its own resource scope, and cleanup runs when the consumption path ends per contract.

Resources commonly requiring management:

| Resource | Allocation | Release |
|---|---|---|
| Files or file-reading streams | Open file descriptor, create input stream | Close stream or channel |
| Database connections | Borrow connection from pool or open connection | Return connection to pool or close |
| Listeners | Register callback with event bus, socket, or SDK | Unregister and stop receiving callbacks |
| Cursors or result sets | Open cursor during query | Close cursor and release statement |
| Sessions or transactions | Begin session/transaction | Commit or roll back, then close |
| OS resources | Open socket, channel, process handle | Close or stop the corresponding resource |

Before writing a pipeline, you must determine **who owns the resource**. If a resource is shared across multiple subscribers, one subscriber cancelling must not arbitrarily close a resource still needed by other subscribers. In such cases, you need a higher-level owner, reference counting, or an explicitly designed shared lifecycle.

## 2. `using`: Synchronous Resource Allocation and Closing

`Flux.using` and `Mono.using` take three components:

1. Resource supplier: creates the resource for the subscription.
2. Resource closure: creates the Publisher using that resource.
3. Cleanup: releases the resource when consumption ends.

Example with a file:

~~~java
Flux<String> readLines(Path path) {
    return Flux.using(
        () -> {
            try {
                return Files.lines(path);
            } catch (IOException error) {
                throw new UncheckedIOException(error);
            }
        },
        Flux::fromStream,
        Stream::close
    );
}
~~~

On each subscription, the supplier opens a new Stream. The resource closure turns the Stream into a Flux so lines are emitted on demand. When the source completes, emits an error, or is cancelled, cleanup invokes `Stream.close()`.

This approach fits resources with fast, synchronous close operations that do not need to await another Publisher. The same pattern works for input streams, cursors, or handles exposing a `close()` method.

### Verifying Resources Are Opened and Closed the Exact Number of Times

You can wrap a resource with a class that tracks close counts:

~~~java
final class TrackedHandle implements AutoCloseable {
    private final AtomicInteger closeCount;

    TrackedHandle(AtomicInteger closeCount) {
        this.closeCount = closeCount;
    }

    @Override
    public void close() {
        closeCount.incrementAndGet();
    }
}
~~~

A pipeline using that handle:

~~~java
AtomicInteger closeCount = new AtomicInteger();

Flux<String> source = Flux.using(
    () -> new TrackedHandle(closeCount),
    handle -> Flux.just("one", "two"),
    TrackedHandle::close
);
~~~

Completion test:

~~~java
StepVerifier.create(source)
    .expectNext("one", "two")
    .verifyComplete();

assertEquals(1, closeCount.get());
~~~

The test confirms cleanup is called once after the subscription completes. If the same Publisher is subscribed to twice, the supplier creates two distinct handles and each handle must be closed once. Therefore, never create a resource outside the supplier and share it implicitly across multiple subscriptions.

### Testing the Cancellation Path

A source may never complete naturally. For example, a listener or event stream may run until the user leaves a screen. Cleanup must still execute when the subscriber cancels:

~~~java
AtomicInteger closeCount = new AtomicInteger();

Flux<String> source = Flux.using(
    () -> new TrackedHandle(closeCount),
    handle -> Flux.concat(
        Flux.just("connected"),
        Flux.never()
    ),
    TrackedHandle::close
);

StepVerifier.create(source)
    .expectNext("connected")
    .thenCancel()
    .verify();

assertEquals(1, closeCount.get());
~~~

After receiving `connected`, StepVerifier cancels the subscription. `using` invokes cleanup to close the handle. This is a vital test style for listeners, sockets, and long-lived streams because these sources typically do not emit `onComplete` during normal operation.

## 3. `usingWhen`: Releasing Resources Asynchronously

Some cleanup operations are also asynchronous. For instance, closing a remote session, returning a connection through a reactive driver, or rolling back a transaction may return `Mono<Void>` or another Publisher. You cannot invoke synchronous cleanup and assume the resource is already released immediately.

`usingWhen` binds cleanup Publishers to three separate termination paths:

- Async complete: when the resource closure completes normally.
- Async error: when the resource closure emits an error.
- Async cancel: when the subscriber cancels the subscription.

Example illustrating a reactive transaction:

~~~java
Mono<Customer> customer =
    Mono.usingWhen(
        transactionFactory.begin(),
        transaction -> transaction.findCustomer(customerId),
        transaction -> transaction.commitAndClose(),
        (transaction, error) -> transaction.rollbackAndClose(),
        transaction -> transaction.rollbackAndClose()
    );
~~~

Assuming `begin()` returns `Mono<Transaction>` and the cleanup methods return `Mono<Void>`:

- If the query succeeds, `commitAndClose()` commits and closes the transaction.
- If the query emits an error, `rollbackAndClose()` rolls back and closes.
- If the subscriber cancels, the cancel callback also rolls back and closes.

In real applications, `commitAndClose` and `rollbackAndClose` must ensure they still attempt to close the resource if commit or rollback fails. Do not write cleanup like `rollback().then(close())` without considering rollback errors: if rollback emits an error, `then` will not run and the connection can remain held. Close inside the error branch or via a helper that guarantees final cleanup is always attempted; also record cleanup failures for investigation.

### Choosing `using` or `usingWhen`?

| Criterion | `using` | `usingWhen` |
|---|---|---|
| Cleanup | Synchronous Consumer | Asynchronous cleanup Publisher |
| Complete | Invokes cleanup when source finishes | Runs async complete callback |
| Error | Invokes cleanup when source errors | Runs async error callback |
| Cancel | Invokes cleanup when cancelled | Runs async cancel callback |
| Examples | `Stream.close()`, `InputStream.close()` | Closing reactive session, returning async connection, rolling back transaction |
| Awaits cleanup Publisher | No | Yes, per the operator's cleanup mechanics |

If closing can block significantly, do not run it on the event loop. For synchronous cleanup that can block, consider offloading closing to an appropriate scheduler or wrapping it in a `usingWhen` cleanup Publisher running on `Schedulers.boundedElastic()`.

Example:

~~~java
Mono<Void> closeOffEventLoop(AutoCloseable resource) {
    return Mono.fromRunnable(() -> {
        try {
            resource.close();
        } catch (Exception error) {
            throw new IllegalStateException("Unable to close resource", error);
        }
    }).subscribeOn(Schedulers.boundedElastic());
}
~~~

This function demonstrates turning a synchronous close operation into a Publisher that can be awaited in asynchronous cleanup. Preserve the root error cause and log appropriately; never ignore close failures just to make the pipeline appear to succeed.

## 4. Files: Checking File Descriptors and Streams

Files are a common source of leaks because each open call can hold a file descriptor, buffers, or OS locks. Common mistakes:

- Opening a file when building the Publisher instead of on subscribe.
- Failing to close the Stream when a subscriber cancels mid-read.
- Reusing an already-consumed or closed Java Stream for a subsequent subscription.
- Creating multiple subscriptions while unsafely attempting to close the resource only after the last subscription.
- Swallowing read or close errors, hiding stuck resources from tests.

The `Flux.using` pattern shown earlier handles per-subscription allocation. To verify in an application:

1. Count open and close calls in the wrapper or adapter owning the file.
2. Test reading the full file, empty files, read errors, and cancelling after a few lines.
3. Subscribe repeatedly to confirm each pass gets its own Stream.
4. Monitor process-level open file descriptor counts in integration tests or production environments.
5. Verify the file can be renamed, deleted, or reopened after the subscription ends, especially on operating systems that enforce file locks.

An integration test can create a temporary file, consume it partially and cancel, then attempt to reopen or delete the file. This verifies real file-handle behavior rather than only checking a mocked counter.

## 5. Database Connections: Returning Connections to the Pool on All Termination Paths

When using reactive drivers, connections are typically borrowed from a pool and must be returned. Failing to return connections after complete, error, or cancel causes active connection counts to climb until new requests wait or time out.

Example illustrating managing a reactive session:

~~~java
Mono<Customer> loadCustomer(String customerId) {
    return Mono.usingWhen(
        connectionFactory.openSession(),
        session -> session.findCustomer(customerId),
        session -> session.close(),
        (session, error) -> session.close(),
        session -> session.close()
    );
}
~~~

`openSession()` returns `Mono<Session>`; `findCustomer` returns `Mono<Customer>`; `close()` returns `Mono<Void>`. The resource is created upon subscription and cleanup runs across all three termination paths.

If the session represents a transaction, cleanup may need to commit on success and roll back on error or cancellation. Separate those policies like the `commitAndClose` / `rollbackAndClose` examples, while ensuring the session is still closed even if the transaction operation fails.

### Metrics That Help Detect Connection Leaks

Track connection pool metrics over time:

- **Active connections:** number of connections currently borrowed.
- **Idle connections:** number of connections available to borrow.
- **Pending acquire:** number of requests waiting for a connection.
- **Acquire latency:** wait time to obtain a connection.
- **Acquire timeouts and close failures:** counts of connection acquisition failures or cleanup failures.
- **Usage duration:** how long a connection remains held by a subscriber.

If active connections rise steadily without dropping after load subsides, check for unclosed subscriptions or cleanup branches not being invoked. If active connections are steady while pending acquires rise, load exceeding pool capacity may also be the cause; compare throughput and query latency before concluding there is a leak.

Do not increase pool size to mask unreturned connections. Verify that every complete, error, and cancel path cleans up properly first, and only then tune the pool for real workload demand.

## 6. Listeners: Unregistering When the Subscriber Departs

Listeners are commonly registered with an event bus or external SDK. Without unregistration, callbacks can continue retaining references to subscribers, services, or UIs no longer in use. This both causes memory leaks and forces the application to keep processing unnecessary events.

You can model listener registration as a resource:

~~~java
Flux<Event> events =
    Flux.using(
        () -> eventBus.register(listener),
        registration -> registration.events(),
        Registration::close
    );
~~~

Assume `register` returns a Registration with an `events()` method to forward events and a `close()` method to unregister. When the subscriber cancels or the source ends, the Registration is closed.

Some SDKs return handles such as `Disposable`, `Cancellable`, or `AutoCloseable`. Wrap that handle as the resource of `using`, and call the corresponding dispose/cancel/removeListener method in cleanup.

If a listener-registration API pushes callbacks directly without providing a Publisher, you can build an adapter with `Flux.create`. In that case, tie unregistration to the sink lifecycle:

~~~java
Flux<Event> events = Flux.create(sink -> {
    Registration registration =
        eventBus.register(sink::next);

    sink.onDispose(registration::close);
});
~~~

This adapter example needs additional handling if registration fails or if callbacks can fire after the sink is cancelled. `onDispose` is where you bind cleanup actions to the sink lifecycle; ensure the close operation is idempotent if multiple paths can trigger disposal. For resources with complex ownership logic, using `using` to express resource scope explicitly is often easier to test.

### Verifying Listeners Stop Receiving Events

In tests, use a fake event bus capable of counting registered and unregistered listeners:

1. Subscribe to the adapter Flux.
2. Emit an event and verify the subscriber receives it.
3. Cancel the subscription.
4. Emit another event and verify the subscriber receives no new data.
5. Verify the active registered listener count returns to its baseline.

Do not merely assert that the `close()` callback was invoked. Verify that the listener was actually removed from the event bus, because a flawed cleanup might increment a counter while leaving the callback registered.

## 7. Common Cleanup Mistakes

### Cleaning Up Only on Normal Completion

Some code calls close only in `doOnComplete`. This misses error and cancellation paths. Use `using` or `usingWhen` to bind cleanup to the full lifecycle.

### Using `doFinally` as the Resource Owner

`doFinally` is useful for counting complete/error/cancel outcomes or recording metrics. However, it does not express per-subscription resource allocation or asynchronous cleanup on its own. If a resource is created inside the pipeline, prefer `using` or `usingWhen`; use hooks for additional observation.

### Closing Resources Too Early

Creating a Stream or connection before the Publisher is subscribed to and closing it right after returning the Publisher leaves the resource closure operating on an already-closed resource. Allocate inside the resource supplier.

### Sharing One Resource Across Multiple Subscribers

A Java Stream can only be consumed once. A connection or listener may have its own sharing rules. Never pass a single resource into multiple subscriptions without clearly defining ownership and synchronization.

### Blocking the Event Loop in Cleanup

If close makes synchronous I/O calls and runs on the event loop, other requests can slow down. Move blocking work to an appropriate scheduler or use an asynchronous cleanup API.

### Ignoring Failed Cleanup

Failures when closing files, returning connections, or unregistering listeners must be logged. If cleanup fails, the resource may still be held. Do not unconditionally use `onErrorResume(error -> Mono.empty())` just to hide errors; if execution must continue, log, increment metrics, and apply an explicit handling policy.

### Assuming Cancellation Always Halts Physical Work Immediately

Cancellation is a control signal. A native call, driver, or external operation may not stop immediately. Check the API's cancellation capabilities, set timeouts, and ensure cleanup runs safely when work terminates concurrently.

## 8. Testing All Three Termination Paths

A resource lifecycle test suite should include at least:

| Case | What to verify |
|---|---|
| Complete | Resource is closed or returned exactly once |
| Error | Resource is still closed; original error is observed |
| Cancel | Cleanup runs even though the source has not completed |
| Empty completion | Resource is still released even with no onNext |
| Multiple subscriptions | Each subscription gets its own resource and matching cleanup |
| Cleanup error | Cleanup failure is recorded and not unintentionally masked |

Example testing cancellation with `usingWhen`:

~~~java
AtomicInteger closeCount = new AtomicInteger();

Flux<String> source = Flux.usingWhen(
    Mono.fromSupplier(() -> new AsyncHandle(closeCount)),
    handle -> Flux.concat(
        Flux.just("ready"),
        Flux.never()
    ),
    AsyncHandle::closeAsync,
    (handle, error) -> handle.closeAsync(),
    AsyncHandle::closeAsync
);

StepVerifier.create(source)
    .expectNext("ready")
    .thenCancel()
    .verify();

assertEquals(1, closeCount.get());
~~~

In this example, `AsyncHandle.closeAsync()` returns `Mono<Void>` and increments the counter after cleanup completes. The test finishes only after StepVerifier performs cancellation; checking the counter confirms the cleanup callback executed.

The example assumes `closeAsync()` completes immediately when subscribed to. With genuinely asynchronous cleanup, cancellation produces no terminal signal for the subscriber to await; emit a separate test signal when cleanup finishes (such as a `CountDownLatch` or `Sinks.Empty`) and await that signal with a timeout before checking the counter. This ensures the test confirms release actually finished, not just that the callback started.

To test the error path, replace the resource closure with `Flux.error(new IllegalStateException("read failed"))`, use `verifyErrorMessage("read failed")`, and verify the handle closed. For the complete path, use `Flux.just(...)` and `verifyComplete()`. Keep each case in an independent test so a failure on one path does not mask outcomes on another.

For asynchronous cleanup, also test cleanup duration and cleanup failures. If the close callback returns a Publisher that never completes, the pipeline may fail to emit terminal signals under `usingWhen`'s semantics. Therefore, cleanup operations need timeouts and a handling policy when the resource-closing service stops responding.

## 9. Leak Inspection Procedure in Applications

When a service exhibits rising file descriptors, exhausted connections, or growing listener counts, inspect in order:

1. **Identify the owner:** locate where files, connections, cursors, sessions, or listeners are created. Every resource needs a component responsible for closing it.
2. **Determine subscription scope:** is the resource created once per application, once per request, or once per subscriber? Sharing must have explicit rules.
3. **List termination paths:** complete, error, cancel, and empty source. Every path needs a cleanup policy.
4. **Choose the management mechanism:** use `using` for fast synchronous cleanup; use `usingWhen` when cleanup returns a Publisher or requires commit/rollback.
5. **Test each path:** use StepVerifier and fake resources counting open/close calls, plus integration tests for real handles.
6. **Measure in production:** correlate open/close resource counts, active/idle connections, pending acquires, file descriptors, and listener counts.
7. **Inspect cleanup errors:** record cleanup failures and durations; set timeouts for async closing operations.
8. **Stress with load and cancellation:** run concurrent subscriptions, cancel mid-stream, slow down downstream, and inject source errors to observe whether resource counts return to baseline.

Do not conclude there is a leak from a single snapshot of open resource counts. A pool may keep idle connections for reuse; a listener may legitimately live for the service's lifetime. Compare trends before and after load ends, cross-referencing active subscription counts and pool policies.

## 10. Practice Exercise

An endpoint returns Flux<Event> from an external SDK. Upon subscription, the application registers a listener with the SDK. Each event is transformed and sent to the client. The client can disconnect at any time; the SDK provides a Registration with a `dispose()` method. Another branch reads data from a file for enrichment, and a reactive branch queries a database.

Design the resource lifecycle for the endpoint:

1. Use `Flux.using` or an equivalent adapter to create Registration on subscribe and dispose it on complete, error, or cancel.
2. Manage the file Stream per subscription; verify the file closes if the client cancels after a few events.
3. Use `usingWhen` if the connection or session requires asynchronous cleanup.
4. Determine what happens if reading the file fails after the listener has registered: is the listener disposed?
5. Write three tests for complete, error, and cancel, verifying both the listener and file handle are released.
6. Propose metrics to distinguish legitimately active resources from leaked resources.

Once done, demonstrate that each resource has a single owner, each subscription has a clear lifecycle, and every termination path triggers cleanup. If a pipeline combines multiple resources, manage them via nested scopes or a composite object that cleans up in reverse allocation order.

## Conclusion

Resource leaks in reactive applications typically happen when allocation and release do not share the same subscription scope. `using` fits resources with synchronous cleanup; `usingWhen` manages asynchronous cleanup across complete, error, and cancel. For files, connections, and listeners, test success, error, and cancellation paths alike, while monitoring open resource counts in production. With clear ownership and verified cleanup paths, long-running pipelines can operate reliably without accumulating stray file handles, connections, or listeners.
