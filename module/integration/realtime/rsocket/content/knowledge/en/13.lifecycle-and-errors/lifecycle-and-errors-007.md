# Propagating Cancellation to Data Sources and Background Tasks

In realtime applications, a client may leave a screen, close a collaborative session, or no longer need an ongoing data stream. When that happens, stopping data transmission to the client is only half the work. The server also needs to stop queries, close cursors, cancel timers, and prevent background tasks from continuing to consume CPU or connections.

RSocket provides the `CANCEL` frame for a requester to cancel an active stream. In a reactive Java application, this signal must be propagated as `cancel()` through publishers, services, repositories, and data sources. This lesson focuses on keeping work lifecycles bound to the request lifecycle, releasing resources properly, and recognizing which kinds of work cannot stop instantaneously.

## 1. Stream Cancellation at the RSocket Layer

When a requester is no longer interested in an active interaction, it can cancel the subscription. At the protocol level, RSocket represents this operation with the **`CANCEL`** frame, Frame Type `0x09`, carrying the Stream ID of the interaction to cancel.

For example, a client is receiving a stream of sensor data from the server:

```text
Client                                      Server
  |                                            |
  |---------- REQUEST_STREAM ----------------->|
  |                                            |
  |<------------- PAYLOAD ---------------------|
  |<------------- PAYLOAD ---------------------|
  |<------------- PAYLOAD ---------------------|
  |                                            |
  |------------- CANCEL --------------------->|
  |                                            | stop publisher
  |                                            | release resources
```

`CANCEL` cancels the corresponding stream. With Request-Stream, the requester typically sends this frame when the subscriber cancels. With Request-Channel, the requester cancels the entire open channel interaction; completing one sending direction using the `C` flag in `PAYLOAD` is a half-close, not the same as cancelling the entire stream.

In reactive applications, `cancel()` is a subscription lifecycle control signal. It is neither `onComplete` nor `onError`, and the subscriber does not receive a new terminal signal notifying that cancellation occurred. Therefore, do not rely solely on `doOnComplete` to clean up resources when a stream can be cancelled.

## 2. Cancellation Must Flow Across All Layers

A reactive pipeline can propagate cancellation upstream from the subscriber to the upstream publisher if every layer preserves and composes publishers properly:

```text
Client UI / Subscriber
        |
        | cancel()
        v
RSocket requester
        |
        | CANCEL (Stream ID)
        v
RSocket responder
        |
        v
@MessageMapping handler
        |
        v
Service publisher
        |
        v
Repository / driver
        |
        v
Database cursor / query
```

For example, a handler emitting a telemetry stream:

```java
@Controller
public class TelemetrySocketController {
    private final TelemetryService telemetryService;

    public TelemetrySocketController(TelemetryService telemetryService) {
        this.telemetryService = telemetryService;
    }

    @MessageMapping("telemetry.live")
    public Flux<Reading> live(LiveQuery query) {
        return telemetryService.stream(query.deviceId())
            .doOnCancel(() -> log.debug(
                "Telemetry stream cancelled: device={}", query.deviceId()
            ));
    }
}
```

The service preserves the publisher from the repository:

```java
public Flux<Reading> stream(String deviceId) {
    return repository.findLiveReadings(deviceId)
        .map(this::toReading);
}
```

When the client cancels the subscription, the responder receives `CANCEL`; cancellation travels through the handler and service to the repository publisher. The driver can use this signal to stop reading or close the cursor if supported. `doOnCancel` only observes the event; it does not automatically cancel an independent task that the service started outside the publisher.

For propagation to work, layers should return `Mono`/`Flux` to callers and compose using reactive operators. If a service calls `.subscribe()` separately and returns another publisher, that independent subscription will not be cancelled automatically when the client cancels the stream.

## 3. Distinguishing Demand Reduction from Subscription Cancellation

These two states have different meanings:

| State | Meaning | Expected behavior |
|---|---|---|
| Demand temporarily `0` | Subscriber is not currently requesting more items. | Publisher holds state and waits for new demand; stream remains alive. |
| `cancel()` | Subscriber is no longer interested in the subscription. | Publisher stops emitting, releases work, and emits no more items to that subscriber. |
| `onComplete` | Publisher finished emitting data normally. | Clean up resources along the completion path. |
| `onError` | Publisher terminated due to an error. | Clean up resources along the error path and propagate error to subscriber. |

For example, a UI that temporarily needs no more data while rendering a previous frame can reduce demand; it should not cancel the stream if it still needs data afterward. Conversely, when the user closes the screen, cancelling the subscription helps the server stop work tied to that screen.

## 4. Cleaning Up Resources Across All Termination Paths

A publisher can terminate via completion, error, or cancellation. Reactor hooks serve different purposes:

- `doOnCancel(...)` runs when the subscription is cancelled.
- `doFinally(...)` runs after termination by complete, error, or cancel; you can inspect `SignalType` to distinguish them.
- `doOnError(...)` observes errors but does not replace resource release.
- `using(...)` fits resources with synchronous close operations.
- `usingWhen(...)` fits when acquiring/releasing resources is asynchronous and complete, error, and cancel need separate handling.

Example of recording the termination reason:

```java
Flux<Reading> stream(String deviceId) {
    return repository.findLiveReadings(deviceId)
        .doFinally(signal -> log.info(
            "Stream ended: device={}, signal={}", deviceId, signal
        ));
}
```

`doFinally` observes all three termination paths. If you only need an action on cancel, use `doOnCancel`. Callbacks of these hooks should be short and non-blocking; do not perform synchronous I/O or wait for another task to finish inside a cancellation callback.

### 4.1. Resources Requiring Asynchronous Closing

Suppose a publisher opens a cursor itself and the cursor has a `close()` method returning `Mono<Void>`. You can bind the cursor lifecycle to the publisher using `usingWhen`:

```java
Flux<Row> rows = Flux.usingWhen(
    cursorFactory.open(),
    Cursor::readRows,
    Cursor::close,
    (cursor, error) -> cursor.close(),
    Cursor::close
);
```

In the example, `usingWhen` uses the corresponding cleanup branch when the source completes, errors, or is cancelled. `Cursor` and `cursorFactory` are illustrative application types; actual APIs depend on the data access library. Log cleanup errors and verify whether the driver actually cancels the query/closes the cursor when the subscription is cancelled.

Not every resource is released merely by `doFinally`. That hook observes signals; `usingWhen` or an equivalent resource-management mechanism binds acquire/release operations to the publisher lifecycle.

## 5. Cancelling Queries and Work at the Data Layer

### 5.1. Reactive Databases

With R2DBC, repositories can return `Flux` so the driver reads data on demand. When downstream cancels, the driver has an opportunity to cancel reading results, stop the query, or release the cursor/connection. The level of support depends on the driver and database; do not assume all queries stop instantaneously.

Items to verify:

- Does the running query receive cancellation from the driver?
- Is the cursor or result publisher closed when the subscription is cancelled?
- Is the connection returned to the pool after cleanup finishes?
- Is the query performing writes or commits? Cancellation does not automatically undo committed effects.
- Are database timeouts and RSocket timeouts configured consistently?

With JDBC, blocking operations do not natively support Reactive Streams cancellation. If legacy JDBC must be used, isolate it on an appropriate scheduler, read in bounded pages, and use the driver's cancel mechanism if supported. Cancelling a `Future` does not guarantee the SQL statement stopped; verify actual behavior of the JDBC driver and database.

### 5.2. HTTP Requests and Connections to Other Services

If a service calls a reactive HTTP client and returns that publisher to the handler, cancellation can propagate to the HTTP client to abort the request or stop reading the response body. This depends on the connector and request state; if the downstream server already executed a business effect, the client cancelling the response does not mean that effect was rolled back.

### 5.3. Timers and Event Sources

Sources such as `Flux.interval`, `Flux.create`, or SDK callbacks must have their lifecycles managed. When the publisher is cancelled, timers should be disposed and callback listeners should be unregistered. For example, an SDK adapter can use `Flux.create` and register cleanup:

```java
Flux<DeviceEvent> events = Flux.create(sink -> {
    Listener listener = event -> sink.next(event);
    deviceSdk.addListener(listener);

    sink.onDispose(() -> deviceSdk.removeListener(listener));
});
```

`onDispose` runs when the sink is cancelled or terminated; as a result, the listener is removed from the SDK when the subscription is no longer active. The actual callback API must ensure `removeListener` is safe when called concurrently with callbacks emitting events. If the source can emit concurrently, choose appropriate serialization or synchronization.

## 6. Cancelling Background Tasks and the Limits of Interrupts

A task running on an `ExecutorService`, `Future`, or blocking API does not automatically stop just because the RSocket stream was cancelled. The application must retain a handle to the task and wire cancellation to the corresponding cancel operation.

Illustrative example with `Future`:

```java
Mono<Report> generateReport(String deviceId) {
    return Mono.create(sink -> {
        Future<?> task = executor.submit(() -> {
            try {
                Report report = reportGenerator.generate(deviceId);
                sink.success(report);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                sink.error(ex);
            } catch (Exception error) {
                sink.error(error);
            }
        });

        sink.onCancel(() -> task.cancel(true));
    });
}
```

When the subscriber cancels, `task.cancel(true)` requests cancelling the task and may send an interrupt to the running thread. The task stops promptly only if the code inside regularly checks for interrupts or calls interrupt-aware APIs. If execution is inside a native library, non-interruptible blocking I/O, or code ignoring interrupts, the work may continue running.

For long tasks, split work into steps that check cancellation, set timeouts, limit worker counts, and release resources in `finally`. Never swallow `InterruptedException` and keep running; usually restore the interrupt flag as shown in the example.

If using `CompletableFuture`, cancelling the future also does not guarantee the background computation stopped. Behavior depends on the executor and how the computation is implemented. If real stopping is needed, retain the executor's `Future` or a cancellation token that the task actively checks.

## 7. Request-Bound Work vs. Work That Must Continue After Client Departure

Not every task started from a request should be cancelled when the client disconnects. Distinguish two kinds:

| Kind of work | Lifecycle | Handling when client cancels |
|---|---|---|
| Querying data for an open screen | Tied to the screen's subscription | Cancel query, close cursor, and stop unnecessary transformations. |
| Watching live telemetry | Tied to the monitoring session | Unsubscribe from source and remove listener. |
| Computing temporary previews or suggestions | Usually tied to the request | Cancel if no receiver remains and it can stop safely. |
| Generating a user-ordered report | May need to complete independently | Persist durable job, return job ID/status, and process via separate worker. |
| Payment or accepted business update | Follows business transaction lifecycle | Do not use disconnect as a rollback signal; manage transactions and state explicitly. |

For work that must continue after the client leaves, decouple it from the request subscription. A common workflow:

1. Authenticate and validate the request.
2. Persist the job or event to a database/outbox or durable queue.
3. Only after saving succeeds, return acknowledgment or job ID to the client via Request-Response.
4. An independent worker reads the job, processes it, updates status, and retries per policy.
5. The client can query status or subscribe to updates via Request-Stream.

Thus, the job's lifecycle is managed by the queue and job state, independent of whether the user's socket remains open. Even if the business flow does not require an acknowledgment response, document durability guarantees and how users check results.

## 8. Race Conditions and Cleanup Safety

Cancellation can arrive around the same time the publisher completes or emits an error. Therefore, cleanup must be safe when triggered under racing conditions:

- **Idempotent cleanup:** closing a cursor, unregistering a listener, or releasing a permit multiple times must not throw errors or release the wrong resource.
- **No emission after cancel:** publishers and callbacks should check cancellation state before continuing to emit or scheduling new work.
- **Do not block the event loop:** synchronous cleanup must be brief; I/O cleanup should use asynchronous mechanisms like `usingWhen` or an appropriate scheduler.
- **Do not assume rollback:** cancelling a subscription only stops transmitting/consuming data; committed transactions or external side effects need separate compensation mechanisms.
- **Bound cleanup duration:** prevent closing a resource from hanging indefinitely; monitor cleanup errors and timeouts.

Once a task has executed side effects, cancelling the remainder does not erase effects that already occurred. For non-repeatable or irreversible operations, use idempotency keys, transaction states, and compensation workflows.

## 9. Testing Cancellation End-to-End

It is not enough to test only that the client stops receiving data. Verify that the server-side source and work also stop or are released:

1. Create a test publisher that records when `cancel()` is invoked.
2. Open a Request-Stream from the client, receive a few payloads, then cancel the subscription.
3. Verify the responder receives `CANCEL` and the upstream publisher receives cancellation.
4. For R2DBC, check that the query/cursor ends and the connection returns to the pool.
5. For SDK callbacks, verify the listener is unregistered exactly once.
6. For `Future`, verify interrupt/cancel is sent and cooperative tasks stop within a bounded time.
7. Simulate cancel concurrently with complete/error; verify cleanup does not run twice causing errors or resource leaks.
8. For durable jobs, disconnect after the job is saved; verify the worker still processes it and job status can be queried.

In Reactor, `StepVerifier` can verify cancellation at the publisher level:

```java
AtomicBoolean cancelled = new AtomicBoolean();

Flux<Long> source = Flux.interval(Duration.ofMillis(50))
    .doOnCancel(() -> cancelled.set(true));

StepVerifier.create(source)
    .expectNext(0L)
    .thenCancel()
    .verify();

assertThat(cancelled).isTrue();
```

This is a unit test for the publisher. Integration tests are still needed to verify CANCEL frames, driver behavior, listeners, and real resources being released on the deployed transport.

## 10. Common Mistakes

- **Stopping data transmission without cancelling the source:** queries, timers, or listeners keep running.
- **Using only `doOnComplete` for cleanup:** cancellation does not emit `onComplete`, so cleanup is skipped.
- **Calling `.subscribe()` manually inside a service:** creates independent work decoupled from the request lifecycle.
- **Assuming `Future.cancel(true)` always stops code:** interruption is cooperative; blocking code or code ignoring interrupts can keep running.
- **Using disconnect to roll back business work:** committed effects or external side effects are not automatically undone.
- **Using cancellation for jobs that must finish:** client closing the screen interrupts critical work mid-way; use durable jobs/queues.
- **Non-idempotent cleanup:** a race between cancel and complete can close resources multiple times or cause secondary errors.

## 11. Conclusion

`CANCEL` in RSocket must be wired to Reactive Streams `cancel()` and propagated through handlers, services, and repositories to queries, cursors, timers, listeners, or background tasks. Keep publishers in the same reactive chain, use `doOnCancel`/`doFinally` to observe, and `usingWhen` to manage asynchronous resources. For blocking work, interrupts only work when tasks cooperate; for work that must continue after the client leaves, persist it as a durable job and manage its lifecycle independently. Test both the cancel signal and actual resource release to prevent leaks and wasted work.
