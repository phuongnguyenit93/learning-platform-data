# Setting Timeouts, Unsubscribing, and Handling Errors in the Call Chain

When calling RSocket with Spring `RSocketRequester`, each interaction returns a Reactor publisher such as `Mono<T>`, `Flux<T>`, or `Mono<Void>`. As a result, the client can apply time limits, handle errors, and cancel work using reactive operators. However, timeouts, cancellations, and connection errors are distinct signals; mishandling them can cause the application to retry already-executed commands, keep unnecessary streams alive, or obscure the root cause of failures.

In the `INTEGRATION_REALTIME_RSOCKET` module, a requester can initiate Request-Response, Fire-and-Forget, Request-Stream, and Request-Channel over TCP or WebSocket. This lesson focuses on managing the lifecycle of those publishers from connecting, sending requests, and receiving data through completion, timeout, or cancellation.

## 1. Three Timeout Types to Distinguish

No single timeout controls all of RSocket. Applications typically need to distinguish at least three layers:

| Timeout Type | Applies To | Question Answered |
|---|---|---|
| Connection timeout | Transport opening and RSocket session setup | How long has the client been unable to connect / complete SETUP? |
| Request timeout | A specific Request-Response or send operation | How long has this interaction gone without completing? |
| Stream idle timeout | Request-Stream or Request-Channel | How long has the stream gone without emitting another element? |

In addition, there are connection-level KEEPALIVE interval/Max Lifetime, proxy/NAT idle timeouts, and database or downstream service timeouts. These limits solve different problems and must be configured deliberately.

## 2. Timeout When Creating a Connection

`connectTcp(...)` and `connectWebSocket(...)` return `Mono<RSocketRequester>`. Reactor `timeout` can be applied to limit how long connection establishment and SETUP may take:

```java
Mono<RSocketRequester> requesterMono = RSocketRequester.builder()
    .connectTcp("rsocket-service", 7000)
    .timeout(Duration.ofSeconds(5));
```

With WebSocket:

```java
Mono<RSocketRequester> requesterMono = RSocketRequester.builder()
    .connectWebSocket(URI.create("wss://api.example.com/rsocket"))
    .timeout(Duration.ofSeconds(5));
```

If the connection publisher does not emit a requester before the deadline, Reactor emits `TimeoutException` and cancels the upstream subscription. The transport/connector is asked to abort the setup process if still running. This is an application-layer limit; separate Netty/transport connect timeout settings may still be needed to control socket opening.

Connection timeout is not the same as the timeout of a request sent afterward. Once a requester exists, each interaction needs a timing policy tailored to its own business logic.

## 3. Request-Response: Limiting Time for a Single Result

Request-Response typically returns `Mono<T>`. Use `.timeout(Duration)` to cap the wait time for the result:

```java
Mono<DeviceStatus> status = requester
    .route("devices.{deviceId}.status.get", deviceId)
    .data(new StatusQuery())
    .retrieveMono(DeviceStatus.class)
    .timeout(Duration.ofSeconds(3));
```

If the server does not return a result within three seconds, the publisher terminates with `TimeoutException`. Reactor cancels the subscription to the active request; once an RSocket stream has been created, the implementation can send a `CANCEL` frame so the server stops work tied to that stream.

### 3.1. Translating Technical Errors into Business Domain Errors

Use `onErrorMap` to convert a timeout into an exception understood by upper layers:

```java
Mono<DeviceStatus> status = requester
    .route("devices.{deviceId}.status.get", deviceId)
    .data(new StatusQuery())
    .retrieveMono(DeviceStatus.class)
    .timeout(Duration.ofSeconds(3))
    .onErrorMap(TimeoutException.class,
        error -> new DeviceQueryTimeoutException(deviceId, error));
```

`onErrorMap` preserves termination with an error while changing the error type. Controllers or API boundaries can map `DeviceQueryTimeoutException` to an appropriate response. Do not turn every error into a timeout; authentication errors, nonexistent routes, and business errors must retain their original meaning.

### 3.2. Using Intentional Fallbacks

`onErrorResume` replaces an errored publisher with another publisher. For instance, if realtime status fails to respond in time, the product might permit reading the latest cached value:

```java
Mono<DeviceStatus> status = requester
    .route("devices.{deviceId}.status.get", deviceId)
    .data(new StatusQuery())
    .retrieveMono(DeviceStatus.class)
    .timeout(Duration.ofSeconds(3))
    .onErrorResume(TimeoutException.class,
        error -> statusCache.findLatest(deviceId));
```

Fallbacks must fit the semantics of the data. If the cache has no value or the data is too stale, return a clear error or attach a timestamp/staleness indicator so callers do not mistake stale data for the latest realtime result.

## 4. Request-Stream: Timeout Between Elements

Request-Stream returns `Flux<T>`. Unlike `Mono`, a stream can run for a long time and emit many elements. When calling:

```java
Flux<TelemetryReading> readings = requester
    .route("devices.{deviceId}.telemetry.watch", deviceId)
    .data(new WatchRequest())
    .retrieveFlux(TelemetryReading.class)
    .timeout(Duration.ofSeconds(20));
```

`timeout(Duration)` on a `Flux` is an inactivity timeout: it applies while waiting for the first element and resets after every subsequent element. If no `onNext` arrives within 20 seconds, the stream emits `TimeoutException` and the upstream subscription is cancelled.

This is an **idle timeout**, appropriate when the server is expected to send data or heartbeats regularly. If a device may legitimately emit no telemetry for long periods by design, a 20-second timeout can cause false errors. In that case, choose the deadline based on actual data cadence or use application-level heartbeat signals.

### 4.1. Idle Timeout Differs from Total Stream Duration Limit

`Flux.timeout(Duration)` does not cap the total lifetime of the subscription. As long as each element arrives within 20 seconds, the stream can run for hours.

If a monitoring session should exist for at most 10 minutes, use:

```java
Flux<TelemetryReading> readings = requester
    .route("devices.{deviceId}.telemetry.watch", deviceId)
    .data(new WatchRequest())
    .retrieveFlux(TelemetryReading.class)
    .take(Duration.ofMinutes(10));
```

`take(Duration)` completes the stream normally when the duration elapses and cancels upstream. If business logic needs to distinguish "session duration expired" from "server completed normally", emit a dedicated completion status or use an appropriate timer/timeout signal; do not assume `take` produces `TimeoutException`.

## 5. Fire-and-Forget: Timeout Is Not Processing Confirmation

Fire-and-Forget uses `send()` and returns `Mono<Void>`:

```java
Mono<Void> send = requester
    .route("telemetry.publish")
    .data(event)
    .send()
    .timeout(Duration.ofSeconds(2));
```

Timeout limits how long the client waits for the send operation to finish per the API. `send()` completing is not confirmation that the server processed the event, persisted data, or completed side effects. Conversely, a timeout or transport error does not prove the server never received the payload: the server may have received or processed it before the connection dropped.

If events can be resent, use a stable `eventId` and an idempotent handler. For data that must not be lost, persist events to an outbox or durable queue before sending, then track state via a separate confirmation interaction. Do not retry Fire-and-Forget unconditionally.

## 6. Request-Channel: Managing Two Streams and Cancellation

Request-Channel takes a publisher from the client and returns a response stream. Example:

```java
Flux<DeviceUpdate> updates = requester
    .route("devices.{deviceId}.control.channel", deviceId)
    .data(commands, DeviceCommand.class)
    .retrieveFlux(DeviceUpdate.class)
    .timeout(Duration.ofSeconds(30))
    .doOnCancel(() -> log.info("Control channel cancelled: {}", deviceId))
    .doFinally(signal -> metrics.recordChannelTermination(deviceId, signal));
```

Here, 30 seconds is the maximum wait for the next output element. If the server might send no updates during that period while still receiving commands, this timeout is unsuitable; define heartbeats or timeouts per the application protocol.

When the subscriber cancels `updates`, cancellation propagates to the channel interaction. RSocket can send `CANCEL` to terminate the entire channel; the `commands` publisher must be cancelled alongside the interaction lifecycle. If the requester merely wants to stop sending commands while still receiving final updates, complete the input publisher as an appropriate half-close instead of cancelling the whole subscription.

## 7. Cancellation Is Not an Error Signal

In Reactive Streams, cancellation is a control signal from the subscriber to the subscription. It invokes neither `onError` nor `onComplete` on the subscriber.

| Operator | When It Runs | What It Is For |
|---|---|---|
| `doOnError(...)` | Publisher emits error | Log/metric errors or inspect root cause. |
| `onErrorMap(...)` | Publisher emits error | Convert technical error into business domain error. |
| `onErrorResume(...)` | Publisher emits error | Choose a fallback or replacement publisher. |
| `doOnCancel(...)` | Subscriber cancels | Record or trigger brief action upon cancellation. |
| `doFinally(...)` | Complete, error, or cancel | Collect termination status and general cleanup. |

Example of recording both errors and termination reasons:

```java
Flux<TelemetryReading> readings = requester
    .route("devices.{deviceId}.telemetry.watch", deviceId)
    .data(new WatchRequest())
    .retrieveFlux(TelemetryReading.class)
    .doOnError(error -> log.warn("Telemetry stream failed", error))
    .doOnCancel(() -> log.debug("Telemetry stream cancelled"))
    .doFinally(signal -> log.info("Telemetry stream ended: {}", signal));
```

`doFinally` receives `SignalType` such as `ON_COMPLETE`, `ON_ERROR`, or `CANCEL`. The callback should be short and non-blocking. If asynchronous resource release is needed, bind cleanup to the publisher via a mechanism like `usingWhen`; do not merely log and leave queries/listeners running.

`onErrorResume` does not handle cancellation. When the client cancels, the fallback does not run to open a new stream automatically. This is crucial for avoiding accidentally spawning new subscriptions after a user leaves a screen.

## 8. Handling Errors by Interaction Model

Each interaction model has a different error shape:

| Model | Normal Outcome | Common Errors | How to Handle |
|---|---|---|---|
| Request-Response | Single value or empty completion | Application ERROR, timeout, closed transport | `onErrorMap`/`onErrorResume`; retry only when safe. |
| Fire-and-Forget | `Mono<Void>` completes send | Encode, send, or transport error | Log/metric, outbox, or idempotent retry; never treat send completion as business ack. |
| Request-Stream | Multiple elements then complete | Mid-stream error, idle timeout, disconnect | Decide whether to terminate, fall back, or resubscribe from checkpoint. |
| Request-Channel | Concurrent bidirectional exchange | Error on one side, cancellation, disconnect | Cancel related resources; restore session using sequence/event ID if needed. |

Application errors from peers, protocol errors, transport errors, and client-side timeouts may be represented by different exceptions depending on the Spring/RSocket Java version. Classify by error type and root cause rather than catching `Exception` and returning a generic message.

## 9. Retry: Re-Subscribing Can Resend the Request

`retryWhen` re-subscribes to the publisher on matching errors. With publishers built from `RSocketRequester`, this can create a new RSocket interaction. If the server already executed a side effect while the response was lost, retrying can cause the same command to execute a second time.

Example of bounded retry for an idempotent query:

```java
Mono<DeviceStatus> status = requester
    .route("devices.{deviceId}.status.get", deviceId)
    .data(new StatusQuery())
    .retrieveMono(DeviceStatus.class)
    .timeout(Duration.ofSeconds(3))
    .retryWhen(Retry.backoff(2, Duration.ofMillis(300))
        .maxBackoff(Duration.ofSeconds(2))
        .jitter(0.5)
        .filter(this::isTransientFailure));
```

Retry in this example should only be used when the query is safely repeatable and the error is classified as transient. `isTransientFailure` is an application-defined policy; do not retry validation errors, authorization errors, or business errors that cannot resolve on their own.

### 9.1. Retrying State-Changing Operations

For control commands, payments, or data writes, a timeout does not reveal whether the server executed the operation or not. When retrying, send the same idempotency key or command ID so the server recognizes duplicates:

```java
public record DeviceCommand(
    String commandId,
    String deviceId,
    String action
) {}
```

The server persists outcomes by `commandId` or ensures the handler is idempotent. When the client resends the same command ID, the server returns/forwards the known state instead of executing the side effect again.

With Request-Stream, retrying can create a new subscription and replay data from the beginning. If resuming from a prior position is needed, the subscription payload must include a cursor/sequence number or the application must use configured Resume support. With Request-Channel, retrying can resend emitted commands; sequence numbers, event IDs, and deduplication rules are required.

### 9.2. Request Retry Is Not a Reconnect Policy

Retrying a request and reconnecting an RSocket session are two different behaviors. `retryWhen` on a single call does not define how to create a new requester, restore Resume, re-register streams, or recover application state.

A reconnect policy must decide:

- New connection vs attempting to Resume the old session.
- Backoff, jitter, and maximum attempt count.
- How to recreate subscriptions and cursors.
- How to prevent duplicate commands with side effects.
- Behavior when reconnect time is exceeded or the session has expired.

Do not configure infinite retries with fixed intervals; many clients retrying simultaneously can trigger a retry storm as soon as the server recovers.

## 10. Coordinating Timeouts with KEEPALIVE and Infrastructure Timeouts

KEEPALIVE is used to check whether the peer is still responsive on the logical connection. `RSocketConnector.keepAlive(interval, maxLifetime)` configures the send interval and the time the client waits for KEEPALIVE responses per protocol semantics. It does not replace per-request timeouts.

Example:

```java
RSocketRequester.Builder builder = RSocketRequester.builder()
    .rsocketConnector(connector -> connector.keepAlive(
        Duration.ofSeconds(20),
        Duration.ofSeconds(90)
    ));
```

A request can time out after 3 seconds even when the connection is healthy. Conversely, a stream can stay alive for a long time while still receiving data, whereas the transport might be closed by a proxy if the proxy's idle timeout is shorter than a frame-free gap. Coordinate:

- Request timeout per the operation's SLA.
- Stream idle timeout per the expected data cadence.
- KEEPALIVE interval/Max Lifetime per dead-peer detection goals.
- TCP/NAT/proxy idle timeouts per infrastructure.
- Database/HTTP timeouts per downstream services.

Do not necessarily set all values equal. Define which timeout has authority to terminate a request, which timeout marks a connection dead, and which timeout only closes idle transports.

## 11. A Complete Call Chain with Timeout and Error Handling

The following example encapsulates the policy for a status lookup:

```java
Mono<DeviceStatus> getStatus(String deviceId) {
    return requester
        .route("devices.{deviceId}.status.get", deviceId)
        .data(new StatusQuery())
        .retrieveMono(DeviceStatus.class)
        .timeout(Duration.ofSeconds(3))
        .doOnError(error -> log.warn(
            "Cannot load status for device {}", deviceId, error
        ))
        .onErrorMap(TimeoutException.class,
            error -> new DeviceQueryTimeoutException(deviceId, error));
}
```

This chain routes the request, converts the DTO to a payload, receives one response, applies a three-second deadline, logs errors, and maps timeouts to a domain exception. It does not retry automatically; the caller decides on retries based on operation type and business policy.

For a monitoring stream:

```java
Flux<TelemetryReading> watch(String deviceId) {
    return requester
        .route("devices.{deviceId}.telemetry.watch", deviceId)
        .data(new WatchRequest())
        .retrieveFlux(TelemetryReading.class)
        .timeout(Duration.ofSeconds(30))
        .doOnCancel(() -> log.info("Watcher left: {}", deviceId))
        .doFinally(signal -> metrics.recordWatcherEnd(deviceId, signal));
}
```

This is a 30-second idle timeout. When the caller cancels the subscription, `doOnCancel` records leaving the stream; `doFinally` records every kind of termination. Stopping the server-side publisher depends on the handler and data source propagating cancellation properly.

## 12. Common Mistakes

- **Using one timeout for every interaction:** short queries and realtime streams have different data cadences.
- **Confusing `Flux.timeout(Duration)` with total stream duration:** this operator measures the wait for the next element, not the total lifetime of the stream.
- **Assuming timeout only reports an error:** timeout also cancels the upstream subscription and can trigger RSocket `CANCEL`.
- **Using `onErrorResume` to catch cancellation:** cancellation is not an error signal, so the fallback will not run.
- **Using only `doOnComplete` for cleanup:** cancellation does not emit `onComplete`; use `doOnCancel`, `doFinally`, or appropriate resource operators.
- **Retrying non-idempotent commands:** the server may have already executed the command before the response was lost.
- **Treating `send()` as business confirmation:** Fire-and-Forget returns no response payload confirming server processing.
- **Confusing request retry with reconnect:** retrying a publisher does not automatically restore a session or stream cursor.
- **Setting stream idle timeout shorter than valid data intervals:** the stream gets cancelled even when the system is operating properly.

## 13. Testing Timeouts, Cancellation, and Errors

Test cases should verify both client-side outcomes and server-side impact:

1. Connect to an inactive server; confirm connection timeout fires on schedule.
2. Slow Request-Response; confirm `TimeoutException` and that the server-side stream receives cancellation if the request is still active.
3. Request-Stream emits no first element or stalls mid-stream; confirm idle timeout triggers.
4. Request-Stream emits steadily; confirm `timeout(Duration)` does not cap total stream lifetime.
5. Use `take(Duration)`; confirm stream completes normally and upstream is cancelled.
6. Manually cancel subscriber; confirm `doOnCancel`/`doFinally(CANCEL)` run and `onErrorResume` is not invoked.
7. Trigger application error and transport error; confirm the two error types are classified differently.
8. Retry an idempotent request; confirm bounded attempts and backoff are applied.
9. Retry a command with the same idempotency key; confirm the server does not duplicate side effects.
10. For Fire-and-Forget, confirm send completion is not interpreted as server processing acknowledgement.
11. For Request-Channel, cancel the output subscription and confirm the input command publisher and server-side resources are cleaned up.

Use `StepVerifier` to test publishers at unit level and integration tests over an RSocket transport to verify `CANCEL` frames, actual timeouts, protocol errors, and data source cleanup.

## 14. Conclusion

`timeout(Duration)` limits waiting time for a `Mono` result and idle gaps between `Flux` elements; `take(Duration)` limits total stream duration while completing normally. Timeouts cancel upstream subscriptions and can lead to RSocket `CANCEL`. Cancellation is not an error and therefore bypasses `onErrorResume`; use `doOnCancel`/`doFinally` to observe and bind cleanup to the publisher. Retries can open new interactions and resend commands, so only retry transient errors on idempotent operations or operations with event/command IDs. Finally, keep connection, request, stream, KEEPALIVE, and infrastructure timeouts distinct so realtime applications exhibit predictable failure behavior.