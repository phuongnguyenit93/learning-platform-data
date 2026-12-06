# Cleaning Up Resources on Completion, Error, or Cancellation

## Context: Each Stream Can Hold Resources Longer Than a Regular Request

RSocket supports asynchronous interactions over TCP or WebSocket, where request-stream and request-channel can remain open for long periods. A stream watching telemetry may hold a subscription to a message broker; a data-query route may hold a database cursor or connection; a device-control session may hold listeners, timers, or session state.

When the interaction ends, these resources must be released promptly. Cleanup must happen in all three cases:

- **Normal completion:** the publisher finishes emitting data and sends a complete signal.
- **Error termination:** the publisher emits an error and terminates.
- **Cancellation:** the subscriber no longer needs data and sends a cancel signal upstream.

If you only clean up on complete, the application can leak resources when a stream errors or a client leaves the screen. If you only clean up on error, cancelled streams can still retain subscriptions and connections. In RSocket applications, cancellation is a normal part of the realtime lifecycle, so it must be treated as a first-class termination branch.

This lesson focuses on identifying resource ownership, understanding Reactive Streams lifecycle signals, using Reactor operators to release resources synchronously and asynchronously, and testing to ensure cleanup occurs in every branch.

## 1. Distinguishing Connection, Stream, and Publisher Lifecycles

One RSocket connection can carry multiple concurrent interactions. Each interaction has its own publishers and resources. Identify which scope a resource belongs to before deciding where to close it.

| Scope | Resource examples | Release timing |
|---|---|---|
| Application/process | Connection pool, scheduler, shared client, thread pool | When the application shuts down |
| RSocket connection/session | Session auth state, connection tracker, peer-specific resources | When connection/session closes or expires |
| Stream/interaction | DB cursor, broker subscription, listener, timer, file stream | When stream completes, errors, or cancels |
| Single payload processing | Temporary buffer, decoder object, short-lived resources | When payload processing finishes |

For example, a server may share a ConnectionFactory or database connection pool across thousands of streams. The pool is application-scoped; each stream only borrows a connection from the pool and returns it when done. If each stream closed the entire pool, other streams would break.

Conversely, a topic subscription serving only one client usually belongs to stream scope. When the client cancels the stream, the server must cancel that subscription. Otherwise, the broker keeps pushing events even with no consumer receiving data.

### Ownership Rules

Every resource should have a clear owner:

- The component that creates or borrows a resource is responsible for ending its lifecycle.
- Shared resources are closed only by the shared lifecycle manager.
- Stream-specific resources are released when the stream ends.
- Cleanup must be safe when triggered on complete, error, or cancel.
- Never release a shared resource just because one individual subscriber leaves.

Distinguish **closing a resource** from **returning a resource to a pool**. For instance, Connection.close() in R2DBC typically returns the connection to the pool if obtained from a pool; it does not necessarily close the underlying physical socket of the pool.

## 2. Three Termination Signals in Reactive Streams

Reactive Streams passes data from Publisher to Subscriber using these signals:

- onNext(value): publisher emits an item.
- onComplete(): publisher finishes normally.
- onError(error): publisher terminates due to an error.

A Subscriber can also call Subscription.cancel() to indicate it no longer wants data. Cancel travels in the opposite direction, from downstream to upstream; it is not a terminal signal pushed downstream like onComplete or onError.

~~~mermaid
flowchart TD
    A["Active Publisher"] --> B{"What ends the stream?"}
    B -->|No more data| C["onComplete"]
    B -->|Error occurred| D["onError"]
    B -->|Subscriber no longer needs it| E["cancel"]
    C --> F["Release resources"]
    D --> F
    E --> F
~~~

All three branches must lead to cleanup. The difference is the cause of termination and the signal observed downstream.

### Complete: Data Has Finished Emitting

For example, the server emits a finite list of results. Once the last item is emitted and the publisher completes, stream resources must be released.

### Error: Processing Cannot Continue

Errors can happen when reading a database, decoding a payload, calling a dependent service, or accessing a broker. When the publisher emits an error, cleanup must run before resources are abandoned.

### Cancel: Consumer Proactively Stops

For example, the client closes a dashboard or the user switches to another device. The client disposes the subscription or a downstream operator cancels upstream. The server receives cancellation and must stop the source if the source supports it.

Cancel is not rollback. If a task has already written data or sent a device command, cancelling the stream does not automatically undo side effects that already occurred. If business logic needs compensation, a separate workflow is required.

## 3. doFinally, doOnCancel, and Lifecycle Observation Hooks

Reactor provides hooks to observe termination signals. They are useful for metrics, logging, and resource tracking.

| Operator | Invoked when | Common purpose |
|---|---|---|
| doOnComplete | Complete | Record normal stream completion |
| doOnError | Error | Log and record error metrics |
| doOnCancel | Cancel | Record client cancellation or upstream cancellation |
| doFinally | Complete, error, or cancel | Observe all termination branches |

Example:

~~~java
Flux<Reading> readings =
    sensorService.readings(sensorId)
        .doOnComplete(() ->
            metrics.streamCompleted(sensorId))
        .doOnError(error ->
            metrics.streamFailed(sensorId, error))
        .doOnCancel(() ->
            metrics.streamCancelled(sensorId))
        .doFinally(signal ->
            metrics.streamTerminated(sensorId, signal));
~~~

doFinally receives SignalType, typically ON_COMPLETE, ON_ERROR, or CANCEL. It is suited for recording a single shared termination event without duplicating logic across branches.

### doFinally Is Not an Asynchronous Cleanup Mechanism

The callback of doFinally is a synchronous function returning void. It does not accept a cleanup Mono for Reactor to await completion. Therefore, do not use doFinally to launch an asynchronous resource-closing operation and assume it finished before the stream ends.

The following example illustrates observation only; closeAsync() is invoked without wiring the cleanup publisher into the lifecycle:

~~~java
source.doFinally(signal -> resource.closeAsync());
~~~

If closing a resource returns a Mono or Publisher, use usingWhen so Reactor manages the cleanup ordering.

### Observation Hooks Do Not Replace Resource Ownership

doOnCancel is only called on cancel. If the stream completes or errors, this callback does not run. doOnComplete and doOnError likewise do not cover cancel. Using three separate hooks to release resources easily misses a branch or runs cleanup multiple times.

Use doFinally for metrics and observation. Use using or usingWhen for resources owned by the publisher.

## 4. using: Managing Resources with Synchronous Cleanup

Flux.using and Mono.using fit resources with synchronous release operations, such as an InputStream, reader, or an object with a close() method that does not return a publisher.

Reactor creates the resource upon subscription, uses it to create the source publisher, and calls cleanup when the source completes, errors, or is cancelled.

~~~java
Flux<String> lines = Flux.using(
    () -> Files.lines(path),
    Flux::fromStream,
    Stream::close
);
~~~

The example above opens a Java Stream reading a file, converts it to Flux<String>, and closes the stream when the subscription ends. Each subscriber gets its own resource because the supplier runs within the subscription lifecycle.

Key points:

- Do not open the file at pipeline assembly time if the resource only needs to exist when subscribed.
- The resource supplier is called per subscription.
- Cleanup executes when the publisher terminates or is cancelled.
- Do not use using for asynchronous close operations that Reactor needs to await.

### Example with a Synchronous Listener

A callback API may register a listener and require removing it when the subscriber leaves. You can wrap the registration resource in using:

~~~java
Flux<DeviceEvent> events = Flux.using(
    () -> eventSource.registerListener(),
    listener -> listener.events(),
    listener -> eventSource.removeListener(listener)
);
~~~

This is an API sketch: registerListener() creates a registration handle; listener.events() returns the event publisher; removeListener() unregisters it. If removing the listener returns a publisher or needs to await I/O, switch to usingWhen.

## 5. usingWhen: Asynchronous Cleanup by Outcome

Many modern resources have asynchronous release operations. For example, an R2DBC connection has close() returning Publisher<Void>, a lease from a remote service requires calling a release API, or a broker subscription requires sending an unsubscribe command.

usingWhen lets you supply dedicated cleanup for three branches:

1. Cleanup when the publisher completes normally.
2. Cleanup when the publisher terminates with an error.
3. Cleanup when the subscriber cancels.

On complete or error, the downstream terminal signal is delayed until the corresponding cleanup publisher completes. On cancel, Reactor triggers the cancel-specific cleanup publisher after receiving the cancel signal. This is the right choice when the release operation is itself part of an asynchronous pipeline.

### Example Borrowing an R2DBC Connection

~~~java
Flux<Row> rows = Flux.usingWhen(
    connectionFactory.create(),
    connection -> queryRows(connection),
    connection -> connection.close(),
    (connection, error) -> connection.close(),
    connection -> connection.close()
);
~~~

In the example:

- connectionFactory.create() provides a connection upon subscription.
- The second function uses the connection to create the read stream.
- The third cleanup runs when reading completes.
- The fourth cleanup runs when reading errors.
- The fifth cleanup runs when the subscriber cancels.

The example assumes queryRows(connection) returns Flux<Row> and connection.close() returns a publisher per the R2DBC API. When using transactions, integrate commit/rollback with a transaction manager or provide matching cleanup: complete may commit; error/cancel usually must roll back before returning the connection to the pool.

### Error Cleanup May Require Multiple Steps

With transactions, rollback and close are two separate steps. Ensure the connection still closes even if rollback fails. You can write a dedicated cleanup helper to define exact order and error logging:

~~~java
Mono<Void> rollbackAndClose(Connection connection) {
    return Mono.from(connection.rollbackTransaction())
        .onErrorResume(rollbackError -> {
            log.warn("Rollback failed", rollbackError);
            return Mono.empty();
        })
        .then(Mono.from(connection.close()));
}
~~~

This example illustrates a best-effort cleanup policy: rollback failure is logged, then closing/returning the connection is still attempted. For systems needing to preserve the original error, record both the initial processing error and the cleanup error in logs or telemetry. Never silently ignore cleanup errors in production.

### Cleanup Can Fail

Cleanup itself is an operation that can fail: socket close fails, broker rejects unsubscribe, or connection pool throws an error. The application needs to decide:

- Can cleanup be retried?
- Can the resource be forcibly closed?
- Should cleanup errors be returned to the caller or only logged?
- Should an alert fire when a resource fails to release?
- Is there a dedicated timeout for cleanup?

If cleanup fails, do not artificially mark the resource as released. Record the state, metrics, and apply recovery appropriate to the resource type.

With usingWhen, if the cleanup publisher emits an error, the cleanup error can become the downstream terminal error and mask the original source error. If you need both causes preserved, log the source error before cleanup and log the cleanup error separately; do not rely solely on the final exception received by the caller.

## 6. Client Stream Cancellation and Server Resource Release

With request-stream, the client can stop receiving data at any time. For example, the client subscribes to a route and cancels the subscription when the user leaves the screen.

~~~java
Flux<Reading> readings = requester
    .route("sensor.readings")
    .data(new SensorQuery("sensor-01"))
    .retrieveFlux(Reading.class);

Disposable subscription = readings.subscribe(
    this::renderReading,
    this::showStreamError
);

// When the component or screen closes:
subscription.dispose();
~~~

dispose() cancels the local subscription. For an active RSocket stream, the runtime translates cancellation into a protocol-level cancel signal so the peer stops the corresponding interaction. The server does not need to close the entire RSocket connection just because a client cancelled one stream.

The server can observe cancellation:

~~~java
@MessageMapping("sensor.readings")
Flux<Reading> readings(SensorQuery query) {
    return sensorService.openReadings(query.sensorId())
        .doOnCancel(() ->
            logger.info("Reading stream cancelled: {}", query.sensorId()))
        .doFinally(signal ->
            metrics.streamEnded(query.sensorId(), signal));
}
~~~

doOnCancel is useful for observation. If openReadings owns resources such as a broker subscription or cursor, the service should return a publisher wrapped with using or usingWhen so cleanup is tied to the right lifecycle.

### Do Not Arbitrarily Call subscribe() Inside Controllers

In Spring RSocket, an @MessageMapping method usually returns a Mono or Flux to the framework. The framework manages the subscription and binds the publisher lifecycle to the interaction.

Do not manually call subscribe() inside a controller and return a different publisher. A manually created subscription has its own lifecycle; when the client cancels the request, manually subscribed work may keep running and holding resources.

~~~java
// Recommended: return the publisher for the framework to manage.
@MessageMapping("sensor.readings")
Flux<Reading> readings(SensorQuery query) {
    return sensorService.readings(query.sensorId());
}
~~~

If the application genuinely needs a background task independent of the request, move it to a component with its own lifecycle ownership, store job status, and provide explicit cancel/lookup APIs. Do not let a request-stream accidentally turn into an unmanageable background task.

## 7. Cleanup in Request-Channel and Bidirectional Interactions

Request-channel allows the client to send multiple payloads and the server to also emit multiple payloads. Both directions can end at different times. Distinguish one side finishing sending data from the entire interaction being cancelled.

Example of a server receiving a command stream:

~~~java
@MessageMapping("device.control")
Flux<DeviceEvent> control(Flux<DeviceCommand> commands) {
    return commands
        .concatMap(deviceService::handle)
        .doFinally(signal ->
            metrics.channelEnded(signal));
}
~~~

concatMap processes commands sequentially. When the command stream completes, the server can finish processing inputs and continue emitting remaining events if the publisher still has data. If the client cancels the entire channel subscription, cancellation must propagate to both the command-processing pipeline and the corresponding event source.

A channel can own multiple resources:

- Subscription receiving commands from the client.
- Subscription listening for device state.
- Timer monitoring session timeout.
- Buffer holding pending events.

When the interaction is cancelled, each channel-specific resource must be stopped. If a source is shared across multiple channels, only remove the current subscriber; do not close the shared source.

### One-Way Completion vs. Cancelling the Entire Interaction

In request-channel, one side can send a complete signal to indicate it will send no more payloads. The other side can still continue sending data per the protocol. CANCEL indicates the requester does not want to keep the interaction and requests cancelling the stream.

Therefore, cleanup must attach to the right scope:

- Completing the input publisher releases only resources dedicated to the input direction if no longer needed.
- Completing the output publisher releases resources dedicated to the output direction.
- Cancelling the entire channel releases all resources owned by the interaction.
- Closing the connection releases all interactions belonging to that connection.

Do not use a completion callback of one direction to close resources still being used by the other direction.

## 8. RSocket Connection Closure and Application Lifecycle

Cancelling one stream and closing a connection are two different events. An RSocket connection can carry many streams; cancelling one stream must not stop the remaining streams.

When a connection closes due to peer disconnect, transport failure, or application shutdown, streams depending on that connection cannot continue transmitting data on the old connection. Associated publishers usually terminate or are cancelled depending on the implementation. The application must let these signals reach upstream sources and release each stream's own resources.

At the application level, connection pools, schedulers, shared clients, and server listeners outlive individual streams. On shutdown, a common sequence is:

1. Stop accepting new interactions or stop advertising the shutting-down instance.
2. Give in-flight requests a bounded drain window.
3. Complete or cancel remaining active streams according to policy.
4. Close connections, listeners, and pools owned by the application.
5. Shut down application-created schedulers and executors.

Do not close a connection pool simply when one stream finishes. Conversely, do not keep pools open indefinitely after application shutdown.

Reactive cleanup only runs while the runtime still has a chance to execute pipelines. If a process is forcibly killed, the server loses power, or a container terminates immediately, application cleanup callbacks may not run. For leased resources or subscriptions existing outside the process, combine graceful shutdown with lease timeouts, heartbeats, or expiration mechanisms on the resource-issuing system.

### Network Disconnect Does Not Always Resemble Intentional Cancellation

When a client intentionally disposes a subscription, the cancel signal can be sent over a live connection. When the transport drops abruptly, the peer may only detect it after a network error or keepalive timeout occurs. Server-side resources may persist until the runtime detects connection closure and terminates streams.

Therefore, timeouts and dead-connection detection are necessary. Do not rely solely on clients always sending CANCEL cleanly before leaving the network.

### Do Not Use Connection Close to Replace Stream Cleanup

Connection close can terminate multiple streams at once, but each stream must still own and release its resources. usingWhen or an equivalent resource scope ensures cleanup is bound to the publisher, regardless of whether the stream ends due to complete, error, or cancellation from connection closure.

## 9. Avoiding Blocking During Cleanup

Cleanup typically runs on the reactive execution path. If a cleanup callback performs long blocking operations on an event-loop thread, other streams can be delayed.

For example, calling Thread.sleep, waiting on Future.get(), or closing a blocking API directly in doFinally can stall a thread handling many connections.

If a resource has a blocking API:

- Prefer drivers/clients with non-blocking cleanup.
- If not yet replaceable, offload blocking operations to an appropriate scheduler such as boundedElastic.
- Never call block() on the event loop.
- Set timeouts and monitor cleanup duration.
- Bound concurrent cleanup tasks so shutdown does not cause load spikes.

Example wrapping a blocking close operation as a publisher:

~~~java
Mono<Void> closeBlockingResource(Resource resource) {
    return Mono.fromRunnable(() -> {
        try {
            resource.close();
        } catch (IOException error) {
            throw new UncheckedIOException(error);
        }
    }).subscribeOn(Schedulers.boundedElastic());
}
~~~

When using this helper in usingWhen, Reactor can await completion of the cleanup publisher. This is how to express blocking cleanup in a pipeline; long-term, prefer asynchronous release APIs if provided by the library.

## 10. Cleanup Must Be Safe Under Races and Repeated Calls

In realtime systems, complete, error, cancel, and connection close can occur close together. Frameworks and publishers must obey Reactive Streams terminal rules, yet application-managed resources still need protection.

Some principles:

- Cleanup should be idempotent: calling it multiple times must not corrupt state.
- Mark closed state in a thread-safe way if multiple callbacks can touch the resource.
- Do not emit new data after a terminal signal.
- Do not retain references to subscribers or resources after the stream has ended.
- Cleanup failures must be logged without losing the original business error.
- Never let one stream's cleanup release a resource shared with another stream.

Example of a handle using AtomicBoolean to ensure the physical close operation runs only once:

~~~java
final class ListenerHandle implements AutoCloseable {

    private final AtomicBoolean closed = new AtomicBoolean();
    private final EventSource source;
    private final Listener listener;

    ListenerHandle(EventSource source, Listener listener) {
        this.source = source;
        this.listener = listener;
    }

    @Override
    public void close() {
        if (closed.compareAndSet(false, true)) {
            source.removeListener(listener);
        }
    }
}
~~~

AtomicBoolean only guards this handle's close operation. It does not replace thread-safety management of EventSource or listener. If removeListener is asynchronous, use a handle with a method returning Mono<Void> and manage it with usingWhen.

## 11. Testing Cleanup on Complete, Error, and Cancel

A test that only verifies the emitted data is not enough. Verify that the resource disposer is invoked in every termination branch.

### Testing with using

~~~java
@Test
void closesResourceWhenFluxCompletes() {
    AtomicInteger closes = new AtomicInteger();

    Flux<Integer> source = Flux.using(
        () -> new Object(),
        resource -> Flux.just(1, 2, 3),
        resource -> closes.incrementAndGet()
    );

    StepVerifier.create(source)
        .expectNext(1, 2, 3)
        .verifyComplete();

    assertEquals(1, closes.get());
}
~~~

The test verifies cleanup runs when the publisher completes normally. You can create an erroring source to test the error branch.

~~~java
@Test
void closesResourceWhenFluxErrors() {
    AtomicInteger closes = new AtomicInteger();

    Flux<Integer> source = Flux.using(
        () -> new Object(),
        resource -> Flux.<Integer>error(new IllegalStateException("read failed")),
        resource -> closes.incrementAndGet()
    );

    StepVerifier.create(source)
        .expectErrorMessage("read failed")
        .verify();

    assertEquals(1, closes.get());
}
~~~

### Testing Cancel with usingWhen

~~~java
@Test
void runsAsyncCleanupWhenSubscriberCancels() {
    AtomicInteger cancelCleanups = new AtomicInteger();

    Mono<TestResource> acquire = Mono.fromSupplier(TestResource::new);

    Flux<Integer> source = Flux.usingWhen(
        acquire,
        resource -> Flux.range(1, 10),
        resource -> Mono.fromRunnable(resource::close),
        (resource, error) -> Mono.fromRunnable(resource::close),
        resource -> Mono.fromRunnable(() -> {
            resource.close();
            cancelCleanups.incrementAndGet();
        })
    );

    StepVerifier.create(source.take(1))
        .expectNext(1)
        .verifyComplete();

    assertEquals(1, cancelCleanups.get());
}
~~~

take(1) receives one item and then cancels upstream. usingWhen executes the cancellation cleanup. In real tests, TestResource.close() should count close calls to confirm the resource is released only once.

### Minimum Test Matrix

| Scenario | Signal | What to verify |
|---|---|---|
| Source emits all data | Complete | Cleanup completes once |
| Source emits error | Error | Error cleanup is invoked and original error is observed |
| Client disposes subscription | Cancel | Upstream subscription and dedicated resources are stopped |
| take(n) reaches limit | Cancel upstream, complete downstream | Resource is released even though consumer got enough data |
| Connection closes | Error or cancel depending on implementation | Dependent streams release resources |
| Cleanup itself throws an error | Cleanup error | Metrics/logs and clear error-reporting policy exist |
| Two callbacks race | Terminal/cancel race | Resource is not physically closed multiple times |
| Multiple streams share a pool | Multiple interactions | Cancelling one stream does not close the pool for other streams |

For RSocket integration tests, open a request-stream, receive a few payloads, then cancel from the client. Verify the server removed the broker listener, returned the connection to the pool, or stopped the timer. Then verify another stream on the same connection still works.

## 12. Common Mistakes

| Practice | Consequence | Fix |
|---|---|---|
| Cleaning up only in doOnComplete | Resources leak on error or cancel | Use using or usingWhen |
| Cleaning up only in doOnError | Normally completed or cancelled streams leak | Cover all three branches |
| Using doFinally to run async cleanup | Publisher does not wait for cleanup to finish | Use usingWhen |
| Calling subscribe() in controller | Work detaches from request lifecycle | Return Mono/Flux to the framework |
| Calling block() in cleanup on event loop | Stalls other streams | Use reactive cleanup or boundedElastic |
| Closing connection pool when one stream ends | Other streams lose connectivity | Return borrowed connections to pool; close pool at shutdown |
| Ignoring cancellation | Broker listeners, cursors, or timers keep running | Propagate cancel and test disposers |
| Treating cancel as rollback | Committed side effects still exist | Use transactions/compensation per business logic |
| Closing shared resource from each subscriber | One client breaks other clients | Define clear ownership and scope |
| Ignoring cleanup errors | Hard-to-detect resource leaks | Add logs, metrics, timeouts, and recovery mechanisms |
| Assuming network always sends CANCEL | Resources persist until timeout detects disconnect | Use keepalive, timeouts, and handle connection close |
| Not testing the cancel branch | Bugs appear only when users leave streams | Test complete, error, and cancel separately |

## Conclusion

In RSocket applications, resources can belong to application, connection, or individual stream scope. Clearly identify who owns each resource and when its lifecycle ends. For a publisher, cleanup must run on complete, error, and cancel; all three branches are valid outcomes of a realtime interaction.

Use using for resources with synchronous closing and usingWhen when cleanup returns an asynchronous publisher. Use doFinally to observe all termination branches, doOnCancel to track cancellations, and error/completion hooks for metrics. Avoid arbitrary subscribe or block calls in controllers, never close shared resources from an individual stream, and test resource release across all three cases.

A properly cleaned-up stream releases connections, listeners, cursors, timers, and buffers when no longer needed. This keeps realtime systems stable as clients frequently subscribe, cancel, reconnect, or encounter network failures.
