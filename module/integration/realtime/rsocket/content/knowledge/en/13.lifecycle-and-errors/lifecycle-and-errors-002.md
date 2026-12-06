# Distinguishing Completion, Cancellation, Application Errors, and Connection Loss

An RSocket interaction can end normally, be cancelled by the consumer, terminate due to an error, or be interrupted because the network connection drops. These cases may look similar in that the application stops receiving data, but their meanings and scopes of impact are very different. If handled incorrectly, a client may retry a command that was already executed, a server may retain resources after a user leaves a session, or an error on one stream may cause the application to close a connection serving many other interactions.

In the `INTEGRATION_REALTIME_RSOCKET` module, Java clients and servers typically use Spring Boot, Reactor, and RSocket over TCP or WebSocket. This lesson distinguishes four main situations: completion (`complete`), cancellation (`cancel`), application error (`application error`), and connection loss (`connection loss`). From there, we can determine which signal terminates the publisher, which signal is transmitted over the protocol, which resources need to be released, and when retrying is safe.

## 1. Four Ways an Interaction Can Stop

Let's start with the meaning at the application level:

| Case | Who or what triggers it? | Meaning | Typical handling approach |
| --- | --- | --- | --- |
| Complete | Publisher has finished emitting data. | The stream ended normally. | Close stream resources and finish on the consumer side. |
| Cancel | Subscriber no longer wants to receive data. | The consumer requests stopping the work. | Cancel upstream, stop cancellable tasks, and release resources. |
| Application error | Business logic or pipeline detects an error. | The request cannot continue under the current contract. | Return an appropriate error result or terminate the stream with an error. |
| Connection loss | Transport or peer disconnects. | Interactions depending on the connection cannot continue on that connection. | Close resources, classify the error, and reconnect if appropriate. |

`Complete`, `Cancel`, and `Error` are concepts in the Reactive Streams lifecycle. Connection loss is an event at the transport/connection layer, usually causing related publishers to terminate with an error or be cancelled depending on the adapter. Therefore, connection loss should not be treated as a kind of `onComplete`.

## 2. Complete: Data Source Ends Normally

In Reactive Streams, a publisher sends `onComplete()` to signal that no more items will be emitted. This is the normal termination signal. After `onComplete`, the publisher must not emit further `onNext` or `onError` signals for that subscription.

In RSocket, completion is represented by the `COMPLETE` flag on a `PAYLOAD` frame or by the corresponding termination rules of the interaction. With request-stream, the responder emits payloads and then marks the final payload as complete. With request-response, the single response completes the interaction. With request-channel, the two data directions can complete independently.

```mermaid
sequenceDiagram
    participant C as Requester
    participant S as Responder
    C->>S: REQUEST_STREAM
    S-->>C: PAYLOAD 1
    S-->>C: PAYLOAD 2
    S-->>C: PAYLOAD 3 + COMPLETE
    Note over C,S: Stream ends normally
```

Complete does not mean all work in the system has finished. It only confirms that the specific publisher or data direction has finished according to the contract. For example, a publisher may emit a result after writing data to a database; however, if the publisher only emits a signal from an intermediate queue, `onComplete` does not prove that all other downstream consumers have finished processing.

In Reactor, you can handle complete using `doOnComplete` or `doFinally`. `doOnComplete` only runs on normal completion; `doFinally` runs on complete, error, or cancel and receives the termination signal type.

## 3. Cancel: Subscriber Requests Stop

In Reactive Streams, a subscriber calls `Subscription.cancel()` to signal that it no longer needs data. This is a control operation, not an `onNext`, `onComplete`, or `onError` signal sent down to the subscriber. The publisher needs to stop emitting data for that subscription and release associated work as far as possible.

In RSocket, cancellation of an active interaction is transmitted via a `CANCEL` frame with the corresponding stream ID. Cancelling one stream targets only that stream; other independent streams on the same connection are not automatically cancelled.

```mermaid
sequenceDiagram
    participant UI as UI
    participant C as Requester
    participant S as Responder
    UI->>C: User leaves screen
    C->>C: Subscription.cancel()
    C->>S: CANCEL (stream 5)
    Note over S: Stop publisher and tasks attached to stream 5
    Note over C,S: Other streams on the connection remain active
```

Cancellation commonly occurs when a user leaves a screen, when a client-side timeout expires, when another result makes the current data unnecessary, or when the application proactively replaces an old subscription.

Cancel is not proof that the business operation failed. If the server has already started a write command and the transaction committed before receiving cancellation, cancelling does not automatically undo that side effect. Operations requiring atomicity must rely on transactions, idempotency, or separate compensation mechanisms.

Cancellation is also not an instantaneous kill switch. The `CANCEL` frame takes time to travel to the peer; a running callback or I/O operation may have already started before cancellation is observed. Handlers should check for cancellation at appropriate boundaries, cancel upstream tasks when possible, and ensure in-flight side effects have consistent semantics.

## 4. Application Error: Business Logic or Pipeline Cannot Continue

An application error occurs when data or an operation does not satisfy the business contract, for example:

- Order ID does not exist.
- User lacks permission to perform the operation.
- Payload is missing a required field or has the wrong schema version.
- A dependent system fails to respond within the allowed deadline.
- The current state does not allow transitioning to the next step.

There are two common ways to represent this, and they must be distinguished.

### Business Error as a Normal Result

If the error applies to only one item and the stream can still continue, represent it in the business result type. For example, `CommandResult` can contain `accepted=false`, `code`, and `message`. The publisher then still emits `onNext` for the failed result and can continue processing subsequent items.

```java
public record CommandResult(
    String commandId,
    boolean accepted,
    String code,
    String message
) {}
```

This approach fits request-channel or request-stream when each item can succeed or fail independently and the contract allows continuing.

### Terminal Error of the Publisher

If the interaction cannot continue safely, the publisher emits `onError(Throwable)`. In RSocket, a stream error is transmitted via an `ERROR` frame with the interaction's stream ID. That stream terminates; other streams on the connection can continue.

For example, a malformed payload prevents the server from decoding the rest of a channel. Terminating the stream with an error is more appropriate than pretending processing succeeded.

Do not use `onError` for every minor business error. A validation error on a single command can be returned as a failure result; protocol errors or unsafe stream states are what should terminate the entire interaction.

## 5. Connection Loss: Transport or Peer Disconnected

Connection loss is when TCP/WebSocket is closed, the peer becomes unreachable, or the transport encounters an error. This is a connection-scoped event. All streams depending on that connection are affected, even if individual streams have no business errors.

Some common causes:

- Network drops, device switches from Wi-Fi to cellular, or VPN changes routes.
- Client or server is stopped, restarted, or crashes.
- Proxy, load balancer, or firewall closes an idle connection.
- TLS handshake or transport handshake fails before RSocket setup completes.
- Keepalive/lifetime detects that the peer is no longer active.
- Socket error or I/O error during data transmission.

When the connection is lost, the client may see a transport-layer exception or an error converted by the adapter into a terminal signal. The application should not infer that the request was not received by the server. A request may have reached the server and committed, with the response lost before reaching the client.

```mermaid
sequenceDiagram
    participant C as RSocket client
    participant S as RSocket server
    C->>S: REQUEST_RESPONSE (transfer-42)
    S->>S: Commit transaction
    S--xC: Response lost due to TCP disconnect
    Note over C: Client does not know whether server committed
    C->>S: Reconnect and query status of transfer-42
```

This is an ambiguous outcome state. Blindly retrying can create duplicate transactions. For operations with side effects, use a stable request ID, idempotency key, or query the status before resending.

## 6. Termination Scopes: Publisher, Stream, and Connection

An RSocket application has multiple lifecycle layers. You must bind termination signals to the right layer:

| Scope | Complete | Cancel | Error | Connection loss |
| --- | --- | --- | --- | --- |
| An application publisher | `onComplete` ends the source. | Subscription is cancelled. | `onError` ends the source. | Socket-dependent source may error or be cancelled. |
| An RSocket stream | Payload/interaction ends normally. | `CANCEL` stops the stream. | `ERROR` terminates the stream. | Stream cannot continue on the old connection. |
| Entire connection | Not closed just because one stream completes. | Not closed just because one stream cancels. | A stream-only error does not automatically close the connection. | Connection closes and all streams are affected. |
| Business logic | May complete a task. | Requests stopping if still possible. | Task fails or returns an error result. | Outcome may be unclear if contact is lost between steps. |

RSocket multiplexes multiple streams over one connection. Therefore, a stream error does not mean a connection error. An `ERROR` frame with stream ID `0` represents a connection-level error; an `ERROR` frame with a non-zero stream ID represents an error for the corresponding stream. Similarly, `CANCEL` cancels only the specified stream.

## 7. Handling Signals in Reactor

Reactor provides operators to observe and handle publisher lifecycles:

| Operator | When it runs | Used for |
| --- | --- | --- |
| `doOnComplete` | When the publisher completes normally. | Recording successful completion of the source. |
| `doOnError` | When the publisher emits an error. | Logging, incrementing metrics, or attaching error context. |
| `doOnCancel` | When the subscription is cancelled. | Stopping tasks or recording cancellation reason. |
| `doFinally` | After complete, error, or cancel. | General cleanup and recording the terminal signal. |
| `onErrorResume` | When an error occurs. | Switching to a fallback publisher if recoverable. |
| `onErrorMap` | When an error occurs. | Mapping technical errors to meaningful application errors. |
| `timeout` | When no signal arrives within the deadline. | Terminating the publisher with a timeout error. |

Example of recording lifecycle events:

```java
Flux<DeviceStatus> statusStream(String deviceId) {
    return deviceService.statuses(deviceId)
        .doOnComplete(() -> metrics.completed(deviceId))
        .doOnError(error -> metrics.failed(deviceId, error))
        .doOnCancel(() -> metrics.cancelled(deviceId))
        .doFinally(signal -> releaseStreamResources(deviceId));
}
```

In the example, `releaseStreamResources` must be safe when called after any termination signal. If a publisher can be subscribed to multiple times, do not store shared resources in mutable variables without managing them separately per subscription.

`timeout` produces a timeout error in the pipeline; it does not by itself prove the connection has been lost. A timeout on one request can happen while the socket is still active and other streams continue running normally.

## 8. Application Errors, Protocol Errors, and Transport Errors

Error classification helps the client decide whether to show a message, retry, refresh credentials, or close the connection.

| Error group | Examples | Typical scope | Action |
| --- | --- | --- | --- |
| Validation/business | ID does not exist, invalid state. | A single request or item. | Return business result; do not automatically retry if data is unchanged. |
| Authentication/authorization | Expired token, missing permissions. | One request or entire session depending on policy. | Refresh credentials or terminate session; avoid continuous retries. |
| Serialization/protocol | Malformed JSON, unsupported MIME type. | Payload or stream; setup errors can be at connection level. | Fix contract/configuration; do not retry the same invalid bytes. |
| Dependency | Database or external service temporarily failing. | An operation or stream. | Bounded retry if the operation is safe; use timeouts/circuit breakers. |
| Transport | Socket reset, TLS alert, DNS or connect timeout. | Connection or pre-setup stage. | Check network/configuration and reconnect with backoff. |
| Application timeout | An operation exceeds its deadline. | A request/stream. | Cancel remaining work if possible, classify outcome, and retry if safe. |

Do not let clients depend on arbitrary exception messages. Standardize application error codes and distinguish them from transport errors. With RSocket, server exceptions can be mapped to appropriate protocol error codes; the client needs to read the code and context to produce consistent behavior.

## 9. Cleanup by Resource Ownership Lifecycle

A connection or stream can create subscriptions, timers, listeners, buffers, database sessions, or background tasks. Cleanup must match the ownership scope:

- **Per request:** transactions, locks, or resources used only for a single processing step.
- **Per stream:** subscriptions to event sources, buffers, timers, and listeners specific to the interaction.
- **Per connection:** session context, authenticated principal, stream registry, and resources shared across interactions on the connection.
- **Per application:** connection pools, server listeners, and executors managed by the application.

When a stream is cancelled, release only the stream's resources and shared resources if no other streams are using them. When a connection closes, clean up all resources attached to that connection. When the application shuts down, close listeners and active connections in the proper order.

In Reactor, `using` or `usingWhen` can manage resources whose lifecycle is tied to a publisher. For connection-scoped resources, attach cleanup to the socket/session lifecycle, such as the `RSocket.onClose()` signal in the corresponding API. Do not use `doFinally` on the handler-creation `Mono` as if it were a connection-close signal: the handler-creation publisher can complete immediately after accepting, while the connection stays active.

Cleanup should be idempotent so multiple close signals or error paths requesting release do not cause errors. If the close operation is asynchronous, coordinate it so cleanup is not cut short during application shutdown.

## 10. Timeout and Keepalive Are Not the Same

Application-level timeouts limit how long a request or business step is allowed to run. RSocket keepalive/lifetime monitors the health of the connection. The two mechanisms serve different goals.

- **Request timeout:** limits the wait time for the result of an interaction. A request can time out even while the connection is healthy.
- **Idle timeout:** an application or proxy policy that closes an inactive connection after a period of time.
- **Keepalive interval:** the interval at which a peer expects to send keepalive frames to maintain liveness detection.
- **Max lifetime:** the maximum time a peer can wait without receiving a keepalive before considering the connection dead.

If a request times out, only that request needs to be handled according to the timeout policy. Do not close the connection if other streams are still active and the socket has no error. Conversely, when keepalive detects that a peer is lost, all interactions on the connection must be terminated or recovered according to configuration.

## 11. Retry, Reconnect, and RSocket Resume

Retry means resending an operation; reconnect means creating a new connection; resume is an RSocket protocol mechanism to continue a session when both sides and the transport support it. Do not use these three concepts interchangeably.

### Retrying a Request

Only retry when the error is likely transient and the operation can be repeated safely. For operations that create orders, process payments, or control devices, use an idempotency key or request ID so the server recognizes resends.

### Reconnecting

When a connection is lost, the client creates a new connection and performs setup again. Streams from the old connection do not automatically exist on the new connection. The application must decide which interactions to reopen, which data to re-query, and which state to restore from a checkpoint.

### Resume

RSocket resume can restore a session when the protocol, transport, and configuration support it. Resume relies on session identification and buffered data to continue exchanging frames after an interruption. It does not guarantee exactly-once business side effects; the application still needs stable IDs, idempotency, and business-level confirmation.

A retry policy should include exponential backoff, jitter, and a maximum attempt limit. Validation errors, permission errors, or incompatible MIME types usually do not resolve on retry. The client needs to classify errors before retrying.

## 12. Spring Boot Client Example Handling Lifecycle

A requester can open a status stream and observe complete, error, and cancel:

```java
import java.time.Duration;
import reactor.core.Disposable;

Disposable subscription = requester
    .route("device.status")
    .data(new DeviceQuery("device-17"))
    .retrieveFlux(DeviceStatus.class)
    .timeout(Duration.ofSeconds(30))
    .doOnComplete(() -> log.info("Status stream completed"))
    .doOnError(error -> log.warn("Status stream failed", error))
    .doOnCancel(() -> log.info("Status stream cancelled"))
    .subscribe(
        this::updateDashboard,
        this::handleStreamError
    );
```

When the dashboard closes, the application calls `subscription.dispose()` to request cancellation. If the stream times out, `timeout` emits a timeout error and the subscriber handles it in `handleStreamError`. If the server finishes emitting data, `doOnComplete` runs. These three situations require different metrics and behaviors.

In full production code, import `java.time.Duration`, manage `Disposable` according to the UI/session lifecycle, and distinguish stream timeouts from connection errors at the requester layer. Do not keep subscriptions indefinitely after the screen or user session has ended.

## 13. Testing Complete, Cancel, Error, and Connection Loss

Tests should verify both reactive signals and resource behavior. Reactor's `StepVerifier` helps test complete, error, and cancellation at the publisher level.

```java
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;
import static org.junit.jupiter.api.Assertions.assertTrue;

class LifecycleTest {
    @Test
    void completesNormally() {
        StepVerifier.create(Flux.just("a", "b"))
            .expectNext("a", "b")
            .verifyComplete();
    }

    @Test
    void propagatesApplicationError() {
        StepVerifier.create(Flux.error(new IllegalStateException("invalid state")))
            .expectError(IllegalStateException.class)
            .verify();
    }

    @Test
    void cancellationReleasesStreamResources() {
        AtomicBoolean released = new AtomicBoolean();
        Flux<Integer> source = Flux.<Integer>never()
            .doFinally(signal -> released.set(true));

        StepVerifier.create(source)
            .thenCancel()
            .verify();

        assertTrue(released.get());
    }
}
```

RSocket integration tests should cover:

- Completing one stream does not close other streams on the same connection.
- Cancelling one stream sends `CANCEL` with the right stream ID and does not close the connection.
- A stream error is delivered to the corresponding subscriber; independent streams continue operating.
- A connection error or socket close terminates all streams on the connection.
- A request timeout does not mistakenly close a healthy connection.
- Stream-scoped and connection-scoped resources are released the exact expected number of times.
- Reconnecting creates a new setup/session; business state is restored from checkpoints.
- Retrying after an ambiguous outcome does not create duplicate side effects thanks to the idempotency key.

For connection loss, use a test transport that can close the socket in a controlled way or a test double for the connection layer. Do not rely on `StepVerifier` alone to assert TCP/WebSocket behavior; it only tests publishers in-process.

## 14. Common Mistakes

**Treating cancel as complete.** Cancel is a stop request from the subscriber; it does not prove the source finished emitting data normally.

**Treating timeout as connection loss.** A request can time out while the socket remains active and other streams are unaffected.

**Treating every application error as a connection error.** A stream error only terminates the relevant interaction. Only connection-level or transport errors affect the entire connection.

**Retrying every error.** Validation, authentication, and configuration errors generally cannot be fixed by retrying. Retrying operations with side effects can create duplicate results.

**Assuming cancel rolls back transactions.** Cancellation does not automatically undo committed side effects; transactions or compensation mechanisms are required.

**Releasing connection resources when a single stream ends.** A connection can serve multiple streams. Cleanup must match the proper ownership scope.

**Using `doOnComplete` for all-case cleanup.** This operator does not run on error or cancel. Use `doFinally` for general cleanup and still design close operations to be idempotent.

**Assuming resume guarantees exactly-once.** Resume recovers the communication session under supported conditions; business-level exactly-once semantics still require separate idempotency and confirmation.

## 15. Key Takeaways

- Complete is the normal termination of a publisher or data direction; it does not automatically close the entire connection.
- Cancel is a stop request from the subscriber; in RSocket, `CANCEL` targets a specific stream.
- An application error can be a business result in the payload or a terminal stream error via `ERROR`.
- Connection loss is a transport/connection-layer event and affects all streams depending on that connection.
- `onComplete`, `onError`, and cancellation have different meanings in Reactor; `doFinally` observes all three.
- A timeout on one request does not mean the socket is lost; keepalive/lifetime monitors connection health.
- Cleanup must distinguish request, stream, connection, and application resources.
- Retry, reconnect, and resume are three different mechanisms; side effects require request IDs/idempotency to handle ambiguous outcomes.
- Tests should cover complete, cancel, application error, connection loss, cleanup, and safe retries.
