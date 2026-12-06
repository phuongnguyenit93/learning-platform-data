# ERROR and Connection vs. Stream Error Scope

RSocket lets multiple interactions run concurrently over a single connection. Therefore, when an interaction encounters an error, the system must distinguish an error that only terminates that interaction from an error that requires stopping the entire RSocket session. The `ERROR` frame represents a protocol-level error, and its scope is determined primarily by the `Stream ID` in the header.

If `Stream ID` is `0`, the error belongs to the connection scope. If `Stream ID` is non-zero, the error belongs to the interaction stream with that ID. An error on one stream does not automatically break other streams sharing the same connection. Conversely, a connection-level error prevents all interactions on that connection from continuing.

This is a critical point when building realtime applications with RSocket Java or Spring: not every business error needs to close the connection, and not every network error can be represented by an `ERROR` frame received from the peer.

## 1. What Is the Structure of the ERROR Frame?

`ERROR` is an RSocket protocol frame with frame type code `0x0B`. The frame carries error information so the peer knows why an interaction or connection terminated. The header contains `Stream ID`; the body contains a 32-bit error code and error data.

| Component | Meaning |
|---|---|
| Stream ID | `0` indicates a connection-level error; a non-zero value identifies the failed stream |
| Frame type | `ERROR` (`0x0B`) |
| Error Code | Numeric code classifying the error per protocol |
| Error Data | UTF-8 string describing the error; detailed content agreed upon by both applications if needed |

The frame body can be visualized as follows:

```text
+----------------------+----------------------+----------------------+
| Frame Header         | Error Code (32 bit)  | Error Data (UTF-8)   |
| Stream ID + Type     |                      |                      |
+----------------------+----------------------+----------------------+
```

`ERROR` is an abnormal termination signal. Upon receiving this frame with a non-zero `Stream ID`, the receiver terminates the corresponding stream with an error. Upon receiving `ERROR` with `Stream ID = 0`, the receiver handles the error at connection scope and closes the RSocket session per protocol rules.

`Error Data` is useful for logging or diagnostics, but should not be treated as a stable data contract unless the application explicitly defines a format. Never send stack traces, credentials, tokens, or sensitive data in this field.

## 2. Distinguishing Connection-Level and Stream-Level Errors

An RSocket connection can multiplex many interaction streams. For example, a client can simultaneously look up an order, receive a price update stream, and send a fire-and-forget event. Each interaction has its own `Stream ID`.

```mermaid
flowchart TB
    C[RSocket connection] --> S1[Stream 1: Order lookup]
    C --> S3[Stream 3: Price updates]
    C --> S5[Stream 5: Send event]
    S3 --> E1[ERROR Stream ID = 3]
    E1 --> T1[Only Stream 3 ends]
    S1 --> OK1[Stream 1 continues]
    S5 --> OK2[Stream 5 continues]
```

### Stream-Level Error: Non-Zero Stream ID

A stream-level error affects only one specific interaction. For instance, an order lookup request may fail due to an invalid order ID, denied permission, or a business service unable to process the request. RSocket terminates that request's stream with `ERROR`; other streams on the same connection can keep running.

This fits realtime architectures well because one failing request should not disrupt independent subscriptions or requests. If a client is receiving a price stream while looking up a profile, a failure in the lookup operation should not close the price stream.

### Connection-Level Error: Stream ID Equal to 0

A connection-level error affects the entire RSocket session. Examples include an invalid `SETUP` frame, unsupported setup configuration, or the server rejecting connection establishment. When a connection-level error occurs after a session is established, no active stream on that connection can continue.

Connection-level errors usually require the client to open a new connection to continue communicating. Whether to resend previous requests is an application decision; you cannot assume every request is safe to retry.

### Comparison Table

| Criterion | Stream-level error | Connection-level error |
|---|---|---|
| Stream ID in ERROR | Non-zero | `0` |
| Scope of impact | One interaction | Entire RSocket session |
| Other streams | Can continue | Affected because the connection terminates |
| Examples | Invalid request, business error | Setup rejected, connection protocol error |
| Handling approach | Handle error in the corresponding request/stream | Close session, create a new connection if needed |

## 3. Common Standard Error Codes

RSocket defines error codes so implementations can understand error categories at the protocol level. Actual scope must still align with the `Stream ID` of the `ERROR` frame.

### Connection-Level Error Codes

| Code | Hex value | Meaning |
|---|---:|---|
| `INVALID_SETUP` | `0x00000001` | `SETUP` frame is invalid |
| `UNSUPPORTED_SETUP` | `0x00000002` | Server does not support the requested setup configuration or version |
| `REJECTED_SETUP` | `0x00000003` | Server rejected RSocket session setup |
| `REJECTED_RESUME` | `0x00000004` | Server rejected resuming a suspended session |
| `CONNECTION_ERROR` | `0x00000101` | Error requiring the RSocket connection to terminate |
| `CONNECTION_CLOSE` | `0x00000102` | Peer announces connection closure |

Setup errors occur before the application can use the RSocket session normally. For example, the client sends invalid setup information or the server rejects the proposed configuration. With these error codes, review configuration on both ends, protocol versions, setup authentication mechanisms, and server requirements.

`CONNECTION_ERROR` and `CONNECTION_CLOSE` both have connection scope. They are not codes for reporting that an individual business request failed. Upon receiving a connection-level error, the client must inspect the state of the whole session and active streams.

### Stream-Level Error Codes

| Code | Hex value | Meaning |
|---|---:|---|
| `APPLICATION_ERROR` | `0x00000201` | Error raised during application processing |
| `REJECTED` | `0x00000202` | Request rejected |
| `CANCELED` | `0x00000203` | Interaction canceled |
| `INVALID` | `0x00000204` | Request or interaction data is invalid |

These codes help distinguish business-processing errors, rejected requests, canceled interactions, and invalid requests. They do not imply the TCP/WebSocket connection must be closed. Other streams can continue using the same RSocket session. The `CANCELED` code in an `ERROR` frame describes stream termination due to cancellation; it differs from the `CANCEL` frame sent by a subscriber to ask the peer to stop an active stream.

Do not use protocol error codes as a substitute for a detailed business error model. For example, `APPLICATION_ERROR` indicates an application error occurred, but does not itself define `ORDER_NOT_FOUND`, `PAYMENT_DECLINED`, or `QUOTA_EXCEEDED`. If the client needs to distinguish those cases, both sides must agree on a contract for `Error Data` or design structured business responses.

## 4. How Does ERROR Differ from COMPLETE and CANCEL?

RSocket provides multiple mechanisms to control interaction lifecycles. `ERROR` and `CANCEL` are distinct frames; `COMPLETE` is a flag on the `PAYLOAD` frame, not an independent frame type:

| Frame | Meaning | Effect on stream |
|---|---|---|
| `ERROR` frame | Interaction ended due to an error | Abnormal termination; peer receives an error |
| `PAYLOAD` with `COMPLETE` flag | Sender finished emitting data | Normal completion in the corresponding sending direction |
| `CANCEL` frame | Receiver requests stopping an active interaction | Sender cancels work for that stream if possible |

With request-stream, the server can send multiple `PAYLOAD`s and then a final `PAYLOAD` with the `COMPLETE` flag when data finishes. If processing fails, the server sends `ERROR` for the stream instead of signaling normal completion. If the client is no longer interested in the stream, the client sends `CANCEL` to tell the server to stop emitting data.

In request-channel, both sides can emit data in two directions. An error ends the channel interaction and causes the other side to receive an error signal. Canceling an interaction must also be handled at the stream lifecycle level; it does not mean closing the entire connection.

Some errors occur locally before a frame is sent, such as a payload serialization failure or the application canceling a publisher. In those cases, the peer may not receive any `ERROR` frame. Therefore, an `onError` log on the client side does not by itself prove the server sent an `ERROR` frame.

## 5. Which Stream Should a Business Error Affect?

Suppose an RSocket server exposes two routes:

- `orders.lookup`: looks up an order and returns one result.
- `prices.watch`: emits a continuous price stream.

The client opens both interactions on the same connection. If `orders.lookup` receives a nonexistent order ID, the server should terminate the lookup stream with a stream-level error. The `prices.watch` subscription continues receiving data. Closing the entire connection just because an order ID does not exist would disrupt independent interactions and add reconnect overhead.

Conversely, if the RSocket session suffers an unrecoverable protocol error, such as a peer sending an invalid connection-scoped frame, terminating the session is appropriate. Streams running on that session cannot be treated as still operating normally.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SETUP
    Note over C,S: One RSocket connection established
    C->>S: REQUEST_STREAM prices.watch (Stream 1)
    C->>S: REQUEST_RESPONSE orders.lookup (Stream 3)
    S-->>C: PAYLOAD (Stream 1)
    S-->>C: ERROR APPLICATION_ERROR (Stream 3)
    Note over C,S: Stream 3 ends; Stream 1 continues
    S-->>C: PAYLOAD (Stream 1)
    S-->>C: PAYLOAD (Stream 1)
```

The design rule is to scope an error as narrowly as matches its cause. Bad input data, single-request authorization failures, or specific business state errors are typically stream errors. Errors that render the communication session invalid or unable to continue require connection scope.

## 6. Handling Stream Errors in RSocket Java and Reactor

At the Java API layer, interactions are typically represented as `Mono` or `Flux`. When a peer sends `ERROR` for a stream, the corresponding publisher terminates with an `onError` signal. Publishers for other streams do not automatically receive that same error.

Example of a client making a request-response call:

```java
Mono<Order> order = requester.route("orders.lookup")
    .data(new OrderQuery("order-42"))
    .retrieveMono(Order.class)
    .doOnError(error -> log.warn(
        "Unable to look up order-42", error
    ));
```

If the server returns an error for this stream, `Mono<Order>` emits `onError`. The application can handle a known business case using `onErrorResume` after explicitly identifying that error. Do not convert all errors into empty or default values, as that can mask network errors, authentication failures, or programming bugs.

Example of selective handling:

```java
Mono<Order> order = requester.route("orders.lookup")
    .data(new OrderQuery("order-42"))
    .retrieveMono(Order.class)
    .onErrorResume(error -> {
        if (isKnownOrderNotFound(error)) {
            return Mono.empty();
        }
        return Mono.error(error);
    });
```

`isKnownOrderNotFound` is an application method based on the error contract agreed between client and server. Do not assume every implementation maps the same `Error Data` to a specific Java exception class. Protocol error codes and error content must be inspected according to the API of your library version.

On the responder side, a terminal error during request processing is translated into an interaction error. For ordinary application errors, RSocket uses `APPLICATION_ERROR` for the `ERROR` frame on that stream. If the application wants the client to distinguish business errors, define structured error content or a consistent error conversion mechanism.

## 7. Handling Connection-Level Errors and Reconnect

Connection-level errors can appear during setup or after the session is active. When a connection cannot continue, requests and subscriptions tied to that connection must be considered unusable. The application can create a new session, but must re-manage subscriptions and decide which requests are safe to resend.

Example of catching errors when establishing a client with Spring `RSocketRequester`:

```java
Mono<RSocketRequester> requesterMono = RSocketRequester.builder()
    .connectTcp("localhost", 7000)
    .doOnError(error -> log.error(
        "Unable to establish RSocket connection", error
    ));
```

The snippet above handles errors during connection establishment. Once a connection is established, each request publisher still needs its own error-handling policy. When the transport drops or keepalive expires, the application can receive local errors without an `ERROR` frame from the server.

Reconnect does not mean automatic retry. If the client does not know whether the server processed a request before the connection dropped, resending a write operation can cause duplicate side effects. For non-idempotent operations, use an idempotency key, unique transaction ID, or business confirmation mechanism. For realtime streams, decide from which position to resubscribe and what data may have been missed during the outage.

If implementing RSocket resume, configure and test the resume mechanism on both sides. Resume involves storing frame state and recovering the session; it does not replace application error handling, does not guarantee every business operation executes exactly once, and can be rejected with `REJECTED_RESUME`.

## 8. Transport Errors Are Not Necessarily ERROR Frames

A common misconception is that every connection failure arrives as an `ERROR` frame. In reality, `ERROR` exists only when a peer can still send protocol frames. On a TCP reset, proxy-closed WebSocket, sudden server crash, or network partition, the peer may no longer have a channel to send an `ERROR` frame.

| Scenario | Can an ERROR frame be received? | Scope of impact |
|---|---|---|
| Handler returns an error for one request | Yes, usually a stream error | One stream |
| Server rejects setup | Yes, connection-level error | Session not established |
| Peer sends connection-level protocol error | Possibly, if frames can still be sent | Entire session |
| TCP reset or abrupt socket closure | Usually not | All streams on that connection |
| WebSocket timed out and closed by proxy | Usually no RSocket ERROR | All streams on that connection |
| Client cancels subscription locally | Not necessarily an ERROR; usually sends CANCEL if stream is active | Canceled stream |
| Payload encoding error before sending | Not necessarily | May stay purely local before stream creation |

Therefore, when inspecting logs, separate three groups: RSocket protocol errors with error codes, transport errors like timeout/reset/close, and local application errors like serialization, validation, or cancellation. Each has a different recovery approach.

## 9. Logging and Error Contract Design

When logging errors, record enough information to identify scope and interaction: route, Stream ID if exposed by the library, RSocket error code, timestamp, correlation ID, and transport type. Avoid logging full payloads or authentication data unnecessarily.

At the application layer, classify errors into clear categories the client can handle. For example:

| Error category | Examples | Client handling direction |
|---|---|---|
| Invalid data | Missing order ID, bad format | Fix request; do not retry verbatim |
| Not found | Order does not exist | Display appropriate outcome or handle as empty per contract |
| Unauthorized | User lacks access permission | Prompt for proper authentication/authorization; do not retry continuously |
| Temporarily unavailable | Dependent service overloaded | Bounded retry if operation is safe |
| Connection dead | Timeout, reset, connection error | Create new session and restore subscriptions per policy |

These categories are the system's business contract, not new RSocket error codes. You can transmit business codes inside `Error Data` following an agreed schema, or use a structured response when an error is a normal business outcome the client should process as data.

Do not use `APPLICATION_ERROR` for every situation out of convenience. Protocol error codes should reflect the true failure class; detailed business codes should be defined separately at the application layer. Also avoid leaking internal details like table names, SQL queries, stack traces, or internal dependency addresses to clients.

## 10. Diagnostic Procedure When Receiving ERROR

When a client receives an error from an RSocket interaction, analyze it in this order:

1. Identify which publisher raised the error: request-response, stream, or channel.
2. If frame details are available, check `Stream ID`: `0` is connection scope, non-zero is stream scope.
3. Read `Error Code` to determine the protocol error category.
4. Inspect `Error Data` against the agreed schema, while stripping sensitive info from logs.
5. If the error belongs to a single stream, handle that publisher and verify whether other streams remain active.
6. If the error is connection-level or the transport closed, treat the entire session as dead and apply the reconnect policy.
7. Before retrying, determine whether the operation is idempotent and whether the server might have processed the request before the drop.

An important test is opening at least two streams on the same connection, intentionally causing an application error on one stream, and verifying the other stream keeps running. Then test a connection-level error or transport close and verify all streams receive an appropriate terminal state. This test confirms the application truly distinguishes error scopes rather than observing only a single isolated request.

## 11. Conclusion

The `ERROR` frame enables RSocket to communicate structured errors at the protocol layer. `Stream ID = 0` denotes a connection-level error; non-zero `Stream ID` denotes an interaction-level error. Stream errors terminate the affected interaction while letting independent streams continue. Connection-level errors terminate the session and affect every interaction on that session.

When implementing Java or Spring clients and servers, keep business errors at stream scope if only one request is affected. Escalate to connection scope only when the RSocket session genuinely cannot continue. Also distinguish `ERROR` frames from the `COMPLETE` flag on `PAYLOAD`, `CANCEL` frames, and transport failures to choose the right logging, recovery, and retry strategies.
