# Distinguishing reconnect, retry, resubscribe, and resume

In a realtime application, a network connection can drop while the client is waiting for a response or receiving an event stream. When connectivity returns, the application needs to decide whether to create a new session, resend the request, re-register the data stream, or restore the existing RSocket session itself.

These four operations are related, yet they solve different problems:

- **Reconnect** reopens the transport connection. If the client creates a new RSocket session via `SETUP`, the previous session's state is not automatically restored.
- **Retry** re-executes an operation or request after a failure.
- **Resubscribe** re-subscribes to a data stream at the application layer, typically creating a new RSocket stream.
- **Resume** uses the RSocket protocol's mechanism to reattach an interrupted session and continue exchanging frames based on retained frame state.

Distinguishing these concepts accurately helps avoid sending duplicate write operations, missing events, or assuming that a new connection automatically restores every running subscription.

## 1. Four concepts solving four different tasks

Suppose a client is tracking the delivery status of order `ORD-1002`. The client has established an RSocket session, sent a request to fetch the initial status, and opened a request-stream to receive subsequent events. If Wi-Fi disconnects, multiple actions may be required at different layers.

| Concept | Primary action | Creates a new stream? | Keeps the old RSocket session? | Example |
|---|---|---:|---:|---|
| Reconnect | Reopens the transport and establishes a connection | Depends on how it connects | No if using a new `SETUP`; yes if reconnecting to `RESUME` | Reconnecting to the server after the socket is closed |
| Retry | Resends a failed operation | Usually has a new request stream | Can use the current session or a new session | Resending a status query after a timeout |
| Resubscribe | Re-subscribes to a stream at the application layer | Yes | Does not require keeping the old session | Reopening `orders.events` from the last processed sequence |
| Resume | Continues a session per the RSocket protocol | Does not recreate interactions as a new session | Yes, if the server can restore the session | Continuing active streams after a transport interruption |

Reconnect is an operation at the connection layer. Retry and resubscribe are decisions made by the application or reactive pipeline. Resume is a capability of the RSocket protocol and implementation. An application can combine them: attempt resume first; if the server rejects resume, create a new session, then resubscribe to the required streams and retry any requests that are safe to repeat.

## 2. Reconnect: reopening the transport connection

Reconnect means the client re-establishes a network connection to the server after the previous connection closed or became unusable. With RSocket, it is important to distinguish two possible outcomes after the transport is reopened.

**Creating a new RSocket session:** the client connects over TCP or WebSocket and sends `SETUP`. The server creates a new session. Streams, demand, pending requests, and internal state from the previous session do not automatically appear in the new session. The application must actively re-initialize any necessary operations.

**Opening a transport to resume the old session:** the client creates a new transport connection but sends a `RESUME` frame to ask the server to attach that connection to an existing session. This is still a reconnect at the transport layer, but the result is continuing the old session instead of creating a new one with `SETUP`.

```mermaid
flowchart TD
    A[Transport interrupted] --> B[Client opens new transport]
    B --> C{Use RSocket resume?}
    C -->|No| D[Send SETUP]
    D --> E[New session]
    E --> F[Application re-initializes requests and subscriptions]
    C -->|Yes| G[Send RESUME]
    G --> H{Server still holds session state?}
    H -->|Yes| I[RESUME_OK and continue old session]
    H -->|No| J[Resume rejected]
    J --> E
```

Reconnect by itself does not indicate whether the previous request was already processed by the server. If the connection drops right after the client sends a payment command, the server may have processed the command while the response never reached the client. Creating a new connection does not resolve this uncertainty; the application needs to query the status or use an idempotency key before resending an operation with side effects.

## 3. Retry: re-executing a request

Retry means resending an operation when the previous attempt ended in an error or timeout. In RSocket, each request retry typically creates a new interaction with a new stream ID. Retry can happen on the active session or after the client has reconnected.

Retry is suitable for operations that can be safely repeated, such as querying order status. For write operations, you must clearly establish idempotency or use a client-generated and server-stored idempotency key to detect duplicate submissions.

Example using Reactor to retry a request-response on transient errors:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<OrderStatus> status = Mono.defer(() ->
        requester.route("orders.status")
            .data(new OrderStatusRequest("ORD-1002"))
            .retrieveMono(OrderStatus.class)
    )
    .retryWhen(
        Retry.backoff(3, Duration.ofMillis(500))
            .filter(this::isTransientFailure)
    );
```

`isTransientFailure` is an application-defined error classifier function. For example, it may allow retrying certain transient transport errors, while not retrying validation errors, authorization errors, or business errors that cannot resolve on their own. `Mono.defer` creates the request publisher upon subscription; each retry re-subscribes to the publisher and issues a new request.

Backoff progressively increases the wait interval between attempts. Jitter can be added so multiple clients do not resend requests simultaneously. Always cap the retry count and set an overall timeout for the operation. Unbounded retries can increase load precisely when the server is experiencing an outage.

### A timeout does not prove the request was not processed

When a client times out, there are two possibilities: either the server never received or has not yet processed the request; or the server finished processing it, but the response was delayed or lost due to a dropped connection. If the client resends a non-idempotent operation, the business action may happen twice.

For write operations, an idempotency contract typically involves these steps:

1. The client generates a unique `idempotencyKey` for the business intent.
2. The client sends the key along with the request.
3. The server persists the key and processing result consistently with the business operation.
4. If the same key is received again, the server returns the stored result or current status instead of performing the side effect a second time.

Retry is an application-layer policy. RSocket does not automatically guarantee a request is executed exactly once simply because the client uses resume or reconnect.

## 4. Resubscribe: re-registering a data stream

Resubscribe occurs when the client re-subscribes to a publisher or stream route after the previous subscription has terminated. With RSocket, the client typically sends a new request-stream, so the server creates a new stream. Resubscribe does not automatically restore the stream ID, demand, or data position of the old subscription.

If the server only emits new data from the moment of subscription, the client may miss events that occurred during the disconnection. If the server replays the entire history, the client may receive duplicate events it has already processed. To avoid losing or double-processing events, the stream contract should include a sequence number, offset, or cursor.

Example request to resubscribe from the last processed sequence:

```java
public record EventsRequest(String orderId, long afterSequence) {
}

public record OrderEvent(long sequence, String status) {
}
```

The client can open a new stream with the saved cursor:

```java
Flux<OrderEvent> subscribeFrom(long lastProcessedSequence) {
    return requester.route("orders.events")
        .data(new EventsRequest("ORD-1002", lastProcessedSequence))
        .retrieveFlux(OrderEvent.class);
}
```

The server must honor the `afterSequence` contract: emit only events with a sequence greater than the cursor, in a deterministic order, and retain history long enough to satisfy requests. If the cursor is too old, the server needs to return an error or instruct the client to perform a full state synchronization before continuing to subscribe.

In a real system, the last processed cursor should be persisted durably. Only update the cursor after business processing succeeds. Updating the cursor before recording the processing result can cause a failure to skip an unapplied event. Conversely, if processing completes before saving the cursor, the event may be redelivered; the handler should be idempotent or have deduplication in place.

Resubscribe is useful when the application can recover the stream from a business data source such as an event log, database, or message broker. It is a viable option even when the RSocket implementation does not support resume, or when the application wants to recover over a completely new RSocket session.

## 5. Resume: restoring a session via the RSocket protocol

RSocket resume allows a client to continue a previously established session after a transport interruption. Instead of sending `SETUP` to create a new session, the client opens a new transport and sends a `RESUME` frame containing session identification information along with the frame positions exchanged by both sides. The server checks whether the session and required data are still retained.

If the server accepts, it sends `RESUME_OK`. Both sides continue on the old session and can re-exchange unacknowledged frames according to the protocol's resume mechanism. Active streams can continue without the application having to recreate each request-stream as it would when starting a new session.

```mermaid
sequenceDiagram
    participant C as RSocket Client
    participant S as RSocket Server
    C->>S: SETUP (resume enabled, token)
    Note over C,S: Session and frame state are stored
    C->>S: REQUEST_STREAM (Stream 1)
    S-->>C: PAYLOAD (Stream 1)
    Note over C,S: Transport interrupted
    C->>S: Open new transport
    C->>S: RESUME (token and frame positions)
    alt Session still retained
        S-->>C: RESUME_OK
        Note over C,S: Continue old session and replay missing frames
        S-->>C: Next PAYLOAD (Stream 1)
    else Session no longer valid
        S-->>C: ERROR REJECTED_RESUME
        Note over C,S: Application must create a new session and recover at the application layer
    end
```

Resume requires support from both the client and the server. During initial setup, the client enables resume capability and provides a resume token. The implementation must retain session state and the necessary frames so they can be replayed after connectivity is restored. When the transport drops, the client keeps the token and frame position state; it then sends `RESUME` over the new transport.

Resume is a protocol-layer mechanism, not a way to replay full business history. It can recover the transmission of frames still present in the session's storage area, but it does not replace an event store, database, or the application's deduplication policy. If the server has already evicted the session state or the buffer no longer holds enough data to continue, resume may be rejected.

## 6. Conditions and limitations of resume

For resume to work, the system must satisfy the following conditions:

- Both client and server support RSocket resume and have the corresponding configuration enabled.
- The resume token accurately identifies the old session and is protected against exposure or misuse.
- The server retains session state, frame positions, and replay data for the required duration.
- The new connection reaches the right server or a server cluster that can access that session state.
- The interruption duration does not exceed the implementation's session retention window and buffer capacity.

In a multi-instance environment, you must ensure that the resume request is routed to the node holding the session state, or that the state is shared using a mechanism supported by the implementation. If a load balancer routes the client to a different node that lacks the old session, resume may be rejected even though the new transport opens normally.

Resume also incurs memory and storage overhead. Larger buffers or longer session retention windows can improve tolerance to interruptions, but they also increase the resources required per connection. You should set limits on session count, buffer size, and state retention time, and test under realistic load.

Resume does not guarantee exactly-once execution for business side effects. Frames can be retransmitted when the two sides have not yet agreed on the received position. The application must still design idempotent handlers, correlation IDs, or sequence numbers for operations with side effects.

If the server rejects resume—for example by returning `REJECTED_RESUME`—the client must fall back to application-layer recovery: create a new session via `SETUP`, resubscribe to streams from a durable cursor, and retry only safe requests.

## 7. Combining resume, reconnect, retry, and resubscribe

A recovery strategy often involves multiple steps. For example, suppose a client is tracking an order and has a pending query whose response has not arrived when the network drops:

1. Detect that the transport has closed or become unresponsive.
2. Attempt to open a new transport and resume the old session if this feature is configured.
3. If `RESUME_OK`, continue the session and the protocol-restored streams. Check the outcome of the pending request before resending it on your own.
4. If resume is rejected or unsupported, establish a new session via `SETUP`.
5. Resubscribe to the event stream from the last successfully processed sequence.
6. Retry any requests that are still needed, after verifying that the operation is safe and has proper idempotency.

Not every application needs all four mechanisms. A client performing only short-lived data queries may just need reconnect and bounded retry. A dashboard receiving continuous events can use reconnect plus cursor-based resubscribe. A long-lived interactive session maintaining multiple running streams can benefit from resume if the infrastructure and implementation support it.

## 8. Cursor-based resubscribe example with Reactor

The following example illustrates how an application resubscribes to an event stream from the last processed sequence. `lastProcessedSequence` in this example is an in-memory variable for illustration; a real application should persist the cursor durably alongside the processing result.

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

AtomicLong lastProcessedSequence = new AtomicLong(0);

Mono<Void> consumeEvents = Flux.defer(() ->
        requester.route("orders.events")
            .data(new EventsRequest("ORD-1002", lastProcessedSequence.get()))
            .retrieveFlux(OrderEvent.class)
    )
    .concatMap(event -> process(event)
        .then(Mono.fromRunnable(() ->
            lastProcessedSequence.set(event.sequence())
        ))
    )
    .then()
    .retryWhen(
        Retry.backoff(5, Duration.ofSeconds(1))
            .filter(this::isTransientFailure)
    );
```

`process(event)` is an application reactive function that completes only when the event has been processed successfully. `concatMap` processes sequentially so the cursor never advances ahead of an incomplete event. When a transient error terminates the publisher, `retryWhen` re-subscribes to the pipeline; `Flux.defer` reads the latest cursor and creates a new request-stream from that position.

For production use, persist the cursor after event processing within a transaction or an equivalent consistency mechanism. If side effects and the cursor cannot be committed atomically, the handler must tolerate redelivered events and process them idempotently. You also need to handle the case where the server no longer retains history at the requested cursor.

## 9. Comparison by real-world scenario

| Scenario | Suitable mechanism | Reason |
|---|---|---|
| A read-status request-response fails due to a transient network error | Retry, possibly after reconnecting first | Repeat the query if the operation is safe |
| A payment-creation request times out | Look up status and use idempotency before retrying | Unknown whether the server processed the first attempt |
| A subscription is closed when a new session is created | Resubscribe | Create a new stream and recover from the business cursor |
| Intermittent network while multiple streams are active | Resume if supported by both sides | Continue the old session and frame state |
| Resume is rejected because the session expired | Reconnect with `SETUP` then resubscribe | The old session can no longer be restored |
| Client restarts after several hours | Reconnect and resubscribe from durable cursor | The resume session retention period has likely expired |

## 10. Testing and observing recovery capabilities

Do not test only the case where the server is shut down and restarted. You need to test different interruption points because they produce different states of uncertainty.

Scenarios to include:

- **Transport lost before the request is sent:** client reconnects; unsent requests can be dispatched once the session is ready.
- **Transport lost after the server receives the request but before the response reaches the client:** verify handling of an already-completed request whose response was lost; retry must be safe.
- **Transport lost mid-request-stream:** if resume succeeds, verify the stream continues; if a new session is created, verify cursor-based resubscribe neither drops nor duplicates data outside the contract.
- **Invalid resume token or expired session:** confirm the server rejects resume and the client transitions to a new setup.
- **Server node changes after reconnect:** verify whether the load balancer routes to the node holding the session or whether resume is rejected in a controlled manner.
- **Multiple clients reconnecting simultaneously:** confirm backoff and jitter prevent traffic spikes.

Record metrics such as reconnect count, retry count per route, resubscribe count, resume success/failure counts, recovery duration, replayed frame count, and duplicate or missed events per cursor. These figures help distinguish transport failures from data-contract bugs and business-processing errors.

## 11. Rules for choosing a mechanism

When designing recovery, answer these questions in order:

1. Is the transport connection still usable? If not, you need to reconnect.
2. Can you continue the exact old session? If resume is supported and state is still retained, try resume.
3. Which requests need to be re-executed? Retry only when the operation is safe or idempotent.
4. Which streams need to be re-registered? Resubscribe from a durably processed cursor.
5. If resume is impossible, does the business data have a replay source? If not, synchronize a fresh snapshot before continuing to receive events.

Reconnect restores the communication link. Retry repeats an operation. Resubscribe recreates a stream subscription at the application layer. Resume continues the old RSocket session using retained protocol state. Combining these mechanisms properly helps the application recover in a controlled manner when the network is unstable.
