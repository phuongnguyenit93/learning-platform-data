# Canceling Subscription on the Receiver Side and Stopping the Emitter on the Sender Side

RSocket request-stream allows a requester to open a stream and receive multiple payloads from a responder over time. A stream may last for a few seconds, several minutes, or the entire lifetime of a real-time session. When a user leaves a screen, a device is no longer monitored, or the client has enough data, the requester needs to cancel the subscription. The cancellation must be propagated to the responder so the emitter stops work dedicated to that stream and releases resources.

In RSocket, the `CANCEL` frame represents canceling an active stream. At the application layer, Reactive Streams expresses this operation with `Subscription.cancel()`. The RSocket adapter connects both mechanisms: the subscriber cancels the subscription, RSocket sends `CANCEL` on the corresponding stream, and the responder receives the frame and cancels the source Publisher's subscription. When designed properly, cancellation travels all the way from the client to the data source, rather than merely hiding updates in the UI.

## 1. Why Must a Request-Stream Be Canceled?

A stream does not end on its own just because the client no longer cares about the data. If the subscription remains active, the emitter may continue querying the database, holding a message broker subscription, polling a sensor, or generating periodic data. This increases active stream counts, buffers, downstream connections, and CPU/memory usage.

Common scenarios requiring cancellation:

- The user navigates away from a dashboard screen or closes a real-time monitoring page.
- The client only needs a specific number of items, such as the latest 20 events.
- A business condition has been satisfied and no more data is needed.
- The request exceeds an application deadline or timeout.
- The client loses connectivity or its process terminates.
- Another action replaces the current stream, such as the user selecting a different device.

Cancellation saves resources and reduces system load. It is also part of the stream's operational contract: the receiver can terminate demand at any time, so the sender must design emitters capable of reacting to cancellation.

## 2. Cancellation Lifecycle in RSocket

When a requester opens a request-stream, the `REQUEST_STREAM` frame creates a new stream and carries the input payload together with initial request-N. The responder returns `PAYLOAD` frames according to demand. If the requester cancels, it sends a `CANCEL` frame with the same stream ID. This frame affects only that stream; it does not close the entire RSocket connection and does not cancel other streams running on the connection.

```mermaid
sequenceDiagram
    participant C as Requester / Client
    participant R as RSocket transport
    participant S as Responder / Server
    participant P as Source Publisher
    C->>R: REQUEST_STREAM (stream 5, initial N)
    R->>S: REQUEST_STREAM (stream 5)
    S->>P: subscribe()
    P-->>S: PAYLOAD 1, 2, 3...
    S-->>R: PAYLOAD (stream 5)
    R-->>C: Deliver data to subscriber
    C->>R: Subscription.cancel()
    R->>S: CANCEL (stream 5)
    S->>P: cancel()
    Note over P: Stop stream-specific source and clean up
    Note over C,S: Stream 5 ends; other streams keep running
```

The sequence can be summarized as follows:

1. The client subscribes to the `Flux` returned by the request-stream.
2. RSocket creates a stream and sends `REQUEST_STREAM`.
3. The server handles the request and subscribes to the source Publisher.
4. The server emits `PAYLOAD` frames according to granted demand.
5. The client no longer needs data and calls `cancel()` or an operator terminates upstream.
6. RSocket sends `CANCEL` with the corresponding stream ID.
7. The server cancels the source subscription, stops stoppable work, and releases resources.

`CANCEL` is a stream-level frame with a positive stream ID. It is not `KEEPALIVE`, not closing the transport, and not an `onComplete` signal. When a stream is canceled, the receiver does not need to send a completion payload to acknowledge cancellation.

## 3. Distinguishing Demand from Cancellation

`REQUEST_N` and `CANCEL` are both stream-control frames, but they serve different purposes:

| Mechanism | Meaning | Does the Stream Stay Active? |
|---|---|---|
| `REQUEST_N(N)` | Grants additional demand to receive up to N payloads | Yes; the stream continues if more data exists |
| Granting no more demand | Temporarily not requesting additional payloads | Yes; the stream can wait for new demand |
| `CANCEL` | Ends the stream's demand for data | No; the stream is canceled |

Having zero demand does not mean cancellation. A subscriber may temporarily refrain from requesting more items because downstream is busy; the Publisher must honor backpressure and wait for demand. When the subscriber calls `cancel()`, it declares that it needs no further items on that subscription. You cannot use `REQUEST_N(0)` as a substitute for cancellation; request-N must be positive.

For example, the client opens a stream with initial demand 10. After receiving 10 payloads, the client has not sent a new `REQUEST_N`. The server must not emit payloads beyond demand, yet the stream remains alive. If the client calls `cancel()`, RSocket sends `CANCEL`; the stream ends and no further demand will be granted.

## 4. Canceling from the Client with Reactor and Spring RSocket

Spring `RSocketRequester` returns a `Flux<T>` when calling `retrieveFlux`. Subscribing creates demand for data; canceling the Flux subscription is translated by Reactor RSocket into stream cancellation.

### Manual Cancellation with Disposable

Calling `subscribe(...)` in Reactor returns a `Disposable`. Call `dispose()` when the stream is no longer needed:

```java
import reactor.core.Disposable;
import reactor.core.publisher.Flux;

Flux<Telemetry> telemetry = requester
    .route("device.telemetry")
    .data(new DeviceQuery("device-42"))
    .retrieveFlux(Telemetry.class);

Disposable subscription = telemetry.subscribe(
    item -> display(item),
    error -> showError(error),
    () -> showCompleted()
);

// When the user leaves the screen or switches devices:
subscription.dispose();
```

`dispose()` cancels the current subscription. In UI applications, tie disposal to the lifecycle of the screen or component. If you forget a subscription, the stream can keep running after the user has left the screen.

### Automatic Cancellation via Operators

Many Reactor operators automatically cancel upstream once a condition is met:

```java
Flux<Telemetry> firstHundred = requester
    .route("device.telemetry")
    .data(new DeviceQuery("device-42"))
    .retrieveFlux(Telemetry.class)
    .take(100);
```

`take(100)` completes downstream after receiving 100 items and cancels upstream so no more data is received. Similarly, `timeout(...)` cancels upstream when the wait time expires; operators like `takeUntil(...)` can also end the stream when a stop condition is satisfied.

Example using timeout:

```java
Flux<Telemetry> idleTimeoutStream = requester
    .route("device.telemetry")
    .data(new DeviceQuery("device-42"))
    .retrieveFlux(Telemetry.class)
    .timeout(Duration.ofSeconds(30));
```

With `Flux.timeout(Duration)`, the deadline applies to the first signal and the wait interval between subsequent signals. If the stream emits no items for 30 seconds, downstream receives a timeout error and upstream is canceled. If the requirement is to limit the total lifetime of the stream, use `take(Duration)`:

```java
Flux<Telemetry> maxFiveMinutes = requester
    .route("device.telemetry")
    .data(new DeviceQuery("device-42"))
    .retrieveFlux(Telemetry.class)
    .take(Duration.ofMinutes(5));
```

A telemetry stream can live a long time while emitting data irregularly, so choose between an idle timeout and a total duration limit. Select the operator that matches the actual business intent.

## 5. Stopping the Emitter on the Responder

The server side usually returns `Flux<T>` from an `@MessageMapping` method. When RSocket receives `CANCEL`, the adapter cancels the subscription to the Publisher returned by the handler. That Publisher and the underlying source APIs must react properly to `cancel()`.

```java
@Controller
public class TelemetryController {
    private final TelemetryService telemetryService;

    public TelemetryController(TelemetryService telemetryService) {
        this.telemetryService = telemetryService;
    }

    @MessageMapping("device.telemetry")
    public Flux<Telemetry> telemetry(@Payload DeviceQuery query) {
        return telemetryService.stream(query.deviceId())
            .doOnCancel(() -> log.info(
                "Telemetry stream cancelled for device {}", query.deviceId()))
            .doFinally(signal -> metrics.recordStreamTermination(signal));
    }
}
```

`doOnCancel` is suitable for logging cancellation events. `doFinally` runs when the stream ends via complete, error, or cancel, making it suitable for general lifecycle metrics. Observation hooks do not replace closing resources; cleanup must be bound directly to the resource's lifecycle.

If the source is a cancellable reactive Publisher, such as `Flux.interval`, a reactive database driver, or a reactive message broker client, subscription cancellation typically propagates to the source to stop scheduled emissions or cancel pending operations. However, not every API supports immediate cancellation. Check the source library's contract and avoid wrapping a blocking API in a Publisher assuming `cancel()` will interrupt that blocking call.

## 6. Releasing Resources When a Stream Is Canceled

A stream may hold a broker subscription, database cursor, device listener, file handle, or background task. Stopping payload emission without closing resources still causes resource leaks.

For resources that need synchronous closing, `Flux.using` binds a disposer to the Publisher's lifecycle:

```java
Flux<Telemetry> stream(String deviceId) {
    return Flux.using(
        () -> telemetrySource.openSubscription(deviceId),
        subscription -> subscription.events(),
        TelemetrySubscription::close
    );
}
```

The resource is created upon subscription. When the stream completes, emits an error, or is canceled, the disposer is invoked to close the source subscription.

If cleanup is asynchronous, use `usingWhen` to specify separate handlers for completion, error, and cancellation:

```java
Flux<Telemetry> stream(String deviceId) {
    return Flux.usingWhen(
        telemetrySource.openSubscription(deviceId),
        subscription -> subscription.events(),
        TelemetrySubscription::closeAsync,
        (subscription, error) -> subscription.closeAsync(),
        TelemetrySubscription::closeAsync
    );
}
```

In this example, `openSubscription` returns a Publisher containing the resource; `closeAsync()` returns a Publisher that completes when cleanup finishes. Ensure the close operation is idempotent or safe if invoked across termination paths. If cleanup fails, log it and apply an appropriate retry/timeout policy so resources are not held indefinitely.

For sources created manually with `Flux.create`, you can register a cleanup callback when the sink is disposed:

```java
Flux<Telemetry> streamFromListener(String deviceId) {
    return Flux.create(sink -> {
        DeviceListener listener = deviceBus.listen(deviceId, sink::next);
        sink.onDispose(listener::close);
    });
}
```

`onDispose` is called when the sink terminates, including complete, error, or cancel. Therefore, the callback closing the listener must be safe if termination arrives from multiple paths. For sources shared by multiple clients, close only the current subscriber's listener; never shut down the global source when a single client cancels its stream.

## 7. Dedicated Sources vs. Sources Shared Among Multiple Subscribers

Cancellation always applies to a specific subscription. Its effect varies depending on the data source:

- **Per-request dedicated source:** canceling the subscription can stop the query, timer, listener, or task created specifically for that request.
- **Shared source:** canceling one subscriber should only remove that subscriber from the multicast source. The shared source continues running for the remaining subscribers.
- **Hot publisher:** data may be emitted independently of subscribers. Canceling a subscription stops forwarding data to that subscriber, but does not necessarily stop the device, broker, or global publisher.

For example, a `Sinks.Many<Telemetry>` is shared across 100 clients. When one client sends `CANCEL`, the server only needs to remove that stream's subscriber. If the cleanup callback closes the shared sink or shuts down the device, the remaining 99 clients also lose data. Therefore, clearly define resource ownership: who creates, who shares, and who is allowed to close.

For shared sources, lifecycle can be managed via reference counting or a centralized subscription-management service. Only stop the global source when the sharing policy determines no subscribers remain or when the service intentionally shuts down.

## 8. Cancellation Is Not Complete, Error, or Rollback

Reactive Streams termination signals have distinct meanings:

| Signal | Meaning | Does the Receiver Receive a Signal? |
|---|---|---|
| `onComplete` | Publisher finished normally | Yes; subscriber receives complete |
| `onError` | Publisher terminated due to error | Yes; subscriber receives error |
| `cancel()` | Subscriber no longer requests data | No `onComplete` or `onError` is sent back to the canceled subscriber |

Cancellation is an action initiated by the subscriber, not a terminal signal sent by the Publisher to the subscriber. Therefore, do not wait for an `onComplete` callback to clean up after a user cancels. Use `doOnCancel`, `doFinally`, or appropriate resource operators.

Cancellation also does not guarantee rolling back side effects that have already happened. For example, the server already wrote a database record before receiving the `CANCEL` frame; canceling the subscription does not automatically roll back a committed transaction. For write operations, define commit boundaries, idempotency, and how the client queries the result if no response arrives.

## 9. Race Conditions and In-Flight Data

In distributed systems, cancellation does not occur instantaneously on both sides. A client may call `cancel()` at the exact moment the server emits a payload. `PAYLOAD` frames already sent or in flight may arrive around the time `CANCEL` is processed. When the server receives cancellation, it stops further emissions to the extent supported by the source and transport; the client should not assume no bytes had already left the server prior to that instant.

Situations to account for:

- **In-flight payloads:** a payload sent before the server received `CANCEL` may already sit in buffers or on the network.
- **Simultaneous complete and cancel:** the stream may complete naturally before cancellation is processed; only one terminal state takes effect for the subscriber.
- **Non-immediately cancellable sources:** a query or blocking API may keep running even after the subscription is canceled.
- **Slow cleanup:** resource-closing callbacks may take time or fail; monitor and bound cleanup duration.
- **Canceling one stream on a multi-stream connection:** must not close the entire connection or cancel unrelated streams.

For telemetry or latest-state data, the client can ignore payloads arriving after the UI has closed. For write commands or events with side effects, use idempotency and reference IDs so cancellation is not mistakenly interpreted as a guaranteed failure.

## 10. Cancellation and Errors in Request-Stream

Cancellation is an intentional termination requested by the subscriber. An error is termination because the Publisher cannot continue. The server should distinguish these two cases in logs and metrics:

- `CANCEL`: the client no longer needs data; usually not a system error.
- `onError`: the source or processing logic failed; must be classified and tracked for root cause.
- `onComplete`: the source finished normally; this can be the expected end of a finite stream.

Do not log every cancellation at ERROR level. A high cancellation rate can be normal if the UI frequently changes filters or users navigate away. Compare cancellations with stream duration, emitted item count, and released resources to spot real issues.

If the server encounters an error after the stream has already been canceled, that error cannot be sent as a new error signal on the terminated stream. Log cleanup or background task errors through internal monitoring instead.

## 11. Testing Cancellation

Tests should verify both conditions: the subscriber stops receiving data and the upstream source actually receives cancellation.

### Unit Testing with StepVerifier

```java
AtomicBoolean cancelled = new AtomicBoolean();

Flux<Long> source = Flux.interval(Duration.ofMillis(20))
    .doOnCancel(() -> cancelled.set(true));

StepVerifier.create(source)
    .expectNext(0L)
    .thenCancel()
    .verify();

assertTrue(cancelled.get());
```

This test verifies that Reactor invokes cancellation on the source when StepVerifier cancels the subscription. Add tests for disposers/resources to ensure listeners, cursors, or external subscriptions are closed.

### RSocket Integration Testing

With a real running requester and responder, you can open a stream and take only a few items:

```java
Flux<Telemetry> firstItems = requester
    .route("device.telemetry")
    .data(new DeviceQuery("device-42"))
    .retrieveFlux(Telemetry.class)
    .take(3);
```

After `take(3)` completes, the adapter must cancel the upstream stream. The server side should expose a dedicated test signal to verify that the cancellation callback ran and resources were closed. Do not only assert that the client received three items; that test alone does not prove the server source stopped.

Test cases should include:

1. Client cancels manually via `Disposable.dispose()`.
2. Client uses `take(n)` and upstream receives cancellation after the nth item.
3. Client times out and server cleans up resources.
4. Client disconnects while the stream is actively emitting.
5. Server source completes or errors before the client cancels.
6. Two clients subscribe to the same shared source; one cancels while the other continues receiving data.
7. Blocking or non-cancellable source; verify isolation and resource limits.
8. One connection carries multiple streams; canceling one stream does not affect others.

## 12. Production Observability

Monitor stream lifecycles across the client, RSocket transport, and data source:

- Number of active streams per route and per client/session.
- Separate counts for cancellations, completions, and errors.
- Latency from client cancellation to server receiving `CANCEL` and completing cleanup, where measurable.
- Number of open listeners, cursors, broker subscriptions, and background tasks.
- Number of payloads emitted before cancellation and payloads queued in buffers.
- Cleanup errors, cleanup timeouts, and sources unresponsive to cancellation.
- Client disconnect rate and average stream lifetime.

Logs should include a correlation ID or stream ID to tie together stream open, emission, cancel, and cleanup events. Do not log sensitive payloads. Cancellation is typically a normal lifecycle event; alert only when cleanup fails, abandoned stream counts climb, or emitters keep running after streams end.

## 13. Design Rules

1. Always treat cancellation as part of the request-stream contract.
2. When a subscriber cancels, let RSocket send `CANCEL` for the right stream ID.
3. On the server, return a Publisher capable of propagating cancellation to the real source.
4. Bind resource cleanup to complete, error, and cancel; do not clean up only on complete.
5. Distinguish dedicated sources from shared sources so canceling one subscriber does not stop others.
6. Do not treat cancellation as a rollback for committed operations.
7. Account for in-flight payloads and races between cancel and complete/error.
8. Avoid blocking or non-cancellable APIs in emitters; if unavoidable, bound concurrency and wait times.
9. Test both frame/adapter behavior and source cleanup; checking client-received payload count alone is insufficient.
10. Track open stream counts and resource release times to detect leaks.

When a requester cancels a request-stream, the `CANCEL` frame ends the stream at the protocol layer and `Subscription.cancel()` propagates that intent to the Publisher at the application layer. The responder must stop stream-dedicated emitters, release resources, and safely handle potential races. If the source is shared, cancel only the corresponding subscriber. End-to-end cancellation design allows RSocket services to sustain long-lived real-time streams without leaving work and resources alive after receivers depart.
