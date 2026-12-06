# Classifying Setup Errors, Connection Errors, and Stream Errors

RSocket allows multiple independent interactions to operate simultaneously over a single connection. Therefore, when an error occurs, the first important step is to determine which scope the error belongs to: the session setup process failed, the entire connection is affected, or only one specific stream encountered an issue.

These three scopes are handled differently. A setup error prevents the peer from starting the RSocket session. A connection error affects the session and all streams running on that connection. A stream-level error only terminates the interaction carrying the corresponding Stream ID; other streams can continue. Proper classification helps Java/Spring Boot applications return appropriate errors, avoid retrying at the wrong layer, and release resources in time.

## 1. Three Error Scopes in the RSocket Lifecycle

An RSocket session typically goes through these stages:

1. **Transport:** the two peers open a TCP or WebSocket channel; if TLS is used, the TLS handshake happens at this layer.
2. **Setup:** the initiating peer sends a SETUP frame to negotiate session parameters, MIME types, and optional setup data.
3. **Interaction:** once the session is established, peers open request-response, fire-and-forget, request-stream, or request-channel interactions.
4. **Termination:** individual streams can complete, be cancelled, or error; finally, the connection can be closed.

~~~mermaid
flowchart TD
    A[Transport opened] --> B[SETUP]
    B -->|Setup succeeded| C[RSocket session ready]
    B -->|Setup rejected or invalid| D[Setup error]
    C --> E[Request / Stream]
    E -->|One interaction fails| F[Stream-level error]
    E -->|Connection fails or closes| G[Connection-level error]
    F --> C
    G --> H[Close interactions on the connection]
~~~

| Scope | Timing | Impact | Examples |
|---|---|---|---|
| Setup error | Before the session is ready | RSocket session cannot be created | Unsupported MIME type, invalid setup payload, rejected by auth policy |
| Connection error | During the connection lifecycle | Affects the entire session and active streams on the connection | Peer closes connection, connection-level protocol error, keepalive timeout |
| Stream error | After an interaction is opened | Only the interaction with that Stream ID ends | Invalid request, business error, downstream serving that specific request fails |

Transport errors are a lower-layer group of failures. For example, a TCP reset or TLS handshake failure can occur before RSocket exchanges any frames. In that case, the application receives an error from the transport rather than an ERROR frame with an RSocket code.

## 2. Setup Error: Failure Before the Session Is Established

Setup begins when the initiator sends a SETUP frame. This frame carries the information required for both sides to agree on the session, such as protocol version, MIME types for data and metadata, and an optional setup payload.

If the responder cannot accept the setup, it can send an ERROR with Stream ID equal to 0 and close the connection. No business streams are successfully opened on that session.

Common causes:

- Unsupported protocol version or SETUP parameters.
- Invalid or unsupported data or metadata MIME type.
- Setup payload does not match the format expected by the server.
- Authentication credentials in setup are missing, expired, or invalid.
- Server rejects the peer due to access policy, tenant policy, or resource limits.
- Incompatible client and server configurations.

### Selected Setup and Resume Error Codes

| Code | Name | General meaning |
|---:|---|---|
| 0x00000001 | INVALID_SETUP | Setup frame or setup parameters are invalid |
| 0x00000002 | UNSUPPORTED_SETUP | Setup contains an unsupported version or capability |
| 0x00000003 | REJECTED_SETUP | Responder explicitly rejects session establishment |
| 0x00000004 | REJECTED_RESUME | Request to resume an old session was rejected |

REJECTED_RESUME belongs to the session recovery branch: the client wants to continue an interrupted session, but the responder cannot or refuses to restore that state. When resume is rejected, the application needs to decide whether to create a new session and re-subscribe streams from a cursor.

### Handling Setup Errors on the Client

In Spring, the connect operation returns a publisher. Connection errors can be handled where the requester is created:

~~~java
Mono<RSocketRequester> requesterMono =
    RSocketRequester.builder()
        .connectTcp("localhost", 7000)
        .doOnError(error ->
            log.error("Cannot establish RSocket session", error));
~~~

This is the right place to distinguish failure to open a session from failure of a request already running on the session. The application can classify configuration errors, authentication errors, and transient transport errors to decide whether to fix configuration, refresh credentials, or attempt reconnecting.

Do not continuously retry a setup rejected due to wrong MIME type or invalid credentials. Configuration and authentication errors usually require fixing the root cause before reconnecting.

## 3. Connection Error: Failure Affecting the Entire Session

Once SETUP succeeds, a single RSocket connection can serve multiple concurrent streams. A connection-scoped error can disrupt every active stream on that connection.

Causes can include:

- Peer sends a CONNECTION_ERROR or CONNECTION_CLOSE frame.
- TCP/WebSocket transport is closed or reset.
- TLS session or network layer encounters an error.
- Keepalive receives no response within the allowed time.
- Protocol error prevents a peer from continuing to maintain the session.
- Server closes the connection during shutdown or maintenance.

### Connection Error Codes

| Code | Name | General meaning |
|---:|---|---|
| 0x00000101 | CONNECTION_ERROR | Connection is terminating; peer may close immediately without waiting for active streams |
| 0x00000102 | CONNECTION_CLOSE | Connection is closing gracefully; peer must wait for active streams to finish before closing |

Connection errors are expressed via ERROR frames with Stream ID equal to 0. If the transport drops abruptly, no ERROR frame may be received at all; the client only observes socket closure or a transport error.

When the connection closes, active streams on that connection can no longer exchange frames over the lost connection. The application must handle each pending interaction and decide whether to recover the session or issue new requests.

### Keepalive Detects Unresponsive Connections

RSocket uses KEEPALIVE frames for peers to verify session status. If no valid keepalive is received within the configured time window, the peer may consider the connection lost and close the session.

Keepalive only reflects connection health. It does not prove a specific route is processing well; the server can still reply to keepalives while a database query or a business stream is stalled.

### Observing Connection Lifecycle

At the RSocket core layer, the connection object exposes a session close signal via onClose() and can be actively closed using dispose(). With the Spring abstraction, monitor errors from the connection publisher and manage the requester lifecycle at the application scope.

Example of managing connection lifecycle at the core layer:

~~~java
RSocket socket = connector.connect(transport).block();

socket.onClose()
    .doFinally(signal ->
        log.info("RSocket connection closed: {}", signal))
    .subscribe();
~~~

The example above illustrates observing the lifecycle of a connected RSocket; do not call block() on an event-loop thread or in a reactive request path. Reactive Spring applications should keep the connection chain as a Mono or manage it in an appropriate lifecycle component.

## 4. Stream Error: Failure Affecting Only One Interaction

Each RSocket interaction has a non-zero Stream ID. When a stream fails, the peer can send an ERROR frame with that interaction's Stream ID. The stream's subscriber receives a terminal error; other streams on the same connection can continue.

Common causes:

- Invalid request payload.
- User lacks permission to perform the operation.
- Requested resource does not exist.
- Business rule rejects the request.
- A downstream service serving that specific request fails.
- Publisher emits onError.

### Selected Stream-Level Error Codes

| Code | Name | General meaning |
|---:|---|---|
| 0x00000201 | APPLICATION_ERROR | Application error while processing the interaction |
| 0x00000202 | REJECTED | Responder rejects a valid request and guarantees it has not processed it |
| 0x00000203 | CANCELED | Responder cancelled the request; processing may have started and caused side effects |
| 0x00000204 | INVALID | Invalid request or operation |

These codes are stream-scoped; the ERROR frame carries the corresponding Stream ID. Distinguish the CANCELED error code from the CANCEL frame: CANCEL is the frame the requester sends to cancel an interaction; CANCELED is the code in ERROR indicating the responder cancelled the request and may have already begun processing it. Detailed meanings and error messages should be standardized by the application rather than relying on internal exception strings.

### Handler Errors in Spring Boot

A message handler returns a Mono or Flux. If the publisher emits an error, that error is converted into an error for that RSocket interaction:

~~~java
@Controller
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @MessageMapping("orders.find")
    public Mono<Order> find(String orderId) {
        return orderService.find(orderId)
            .switchIfEmpty(Mono.error(
                new OrderNotFoundException(orderId)));
    }
}
~~~

If OrderNotFoundException is emitted, the current request terminates with an error. Other requests on the same requester connection are not automatically closed because of it.

Applications should map exceptions to safe errors with stable codes and without stack traces, SQL statements, or sensitive data. How the framework translates exceptions into specific RSocket codes depends on the integration and library version; verify actual behavior when a specific protocol code is required.

## 5. Looking at Stream ID to Determine Error Scope

Stream ID is an important indicator when reading traces or frame logs:

- **Stream ID = 0:** the frame belongs to connection or session setup scope, such as SETUP error, CONNECTION_ERROR, and CONNECTION_CLOSE.
- **Non-zero Stream ID:** the frame belongs to a specific interaction, such as ERROR or CANCEL for that stream.

~~~mermaid
flowchart TD
    A[Receive ERROR frame] --> B{Stream ID?}
    B -->|0| C[Setup or connection error]
    C --> D[Check SETUP, transport, keepalive, shutdown]
    B -->|Non-zero| E[Single stream error]
    E --> F[Check route, payload, permissions, and downstream]
    F --> G[Terminate only the corresponding interaction]
~~~

Do not draw conclusions solely from exception text. For example, "Connection reset by peer" is usually a transport error; APPLICATION_ERROR is a stream-level error. Combine Stream ID, ERROR code, Frame Type, transport logs, and timing.

## 6. Classification by Real-World Scenario

| Symptom | Likely scope | What to check |
|---|---|---|
| Client cannot connect due to wrong port | Transport/setup | Host, port, listener, firewall, and transport |
| Server rejects MIME type | Setup | Data/metadata MIME types on both sides |
| Setup token expired | Setup | Credentials, token expiration, and auth policy |
| TCP reset causes many requests to fail together | Connection/transport | Socket, proxy, network, server restart |
| Keepalive timeout | Connection | Keepalive interval, network jitter, hung peer |
| One route returns APPLICATION_ERROR | Stream | Handler, exception, request dependencies |
| One request receives REJECTED | Stream | Route policy, permissions, or business state |
| One stream receives CANCEL | Stream | Subscriber cancelled, timeout, or client no longer needs data |
| Resume receives REJECTED_RESUME | Resume/setup | Resume state, token, retention window, and support |

A useful indicator is the number of affected streams. If many streams on the same connection fail almost simultaneously, check the connection or transport first. If only one route or one Stream ID fails, start with the corresponding request and handler.

## 7. Different Handling Strategies by Scope

### For Setup Errors

- Check protocol version, MIME types, and setup metadata.
- Validate tokens and connection permissions before retrying.
- Distinguish permanent configuration errors from transient errors.
- Avoid creating a reconnect loop when the server actively rejects setup.
- Log the rejection reason safely for diagnostics.

### For Connection Errors

- Mark the current session as no longer available.
- Stop or cancel requests depending on the closed session.
- Close associated resources and avoid leaving subscribers hanging.
- Reconnect with jittered backoff if the cause is recoverable.
- If using RSocket Resumption, attempt resume when client and server support it and the state is still valid.
- If resume fails, create a new session and re-subscribe streams from a cursor if business logic requires.

### For Stream Errors

- Handle only the error of the corresponding request/stream.
- Return stable business error codes without leaking internal details.
- Only retry transient errors, and bound the attempts.
- Do not retry validation, authorization, or invalid request errors.
- For long-lived streams, decide clearly whether an error terminates the entire stream or can be represented as a single-item failure result.

## 8. Retries Must Depend on Error Type and Idempotency

Retrying setup, retrying a connection, and retrying a stream are three different actions:

- **Reconnect:** open a new RSocket session after the connection drops.
- **Resume:** continue the old session if resumption is supported and state is still valid.
- **Retry request:** create a new interaction after the previous request failed.
- **Replay from cursor:** open a new stream from an application-managed event position.

Not every error should be retried. Setup configuration or authorization errors require fixing the root cause. Transient transport errors can trigger reconnect. Application errors should only be retried if classified as transient.

For write operations, a timeout or connection error does not prove the server did not execute the business logic. The server may have committed the data while the response never reached the client. Use an idempotency key or request ID so repeated requests do not create duplicate side effects.

A retry policy should include:

- Allowlist of retryable errors.
- Maximum attempt count.
- Exponential backoff and jitter.
- Overall deadline across all attempts.
- Idempotency or deduplication mechanism for operations with side effects.
- Metrics for retry, reconnect, resume counts, and final outcomes.

## 9. Client Error Classification Example with Reactor

Classification logic can be placed at the service call boundary. The following example illustrates the idea: only fall back for errors identified as transient; business errors are preserved for the caller to handle.

~~~java
Mono<Order> findOrder(RSocketRequester requester, String id) {
    return requester
        .route("orders.find")
        .data(id)
        .retrieveMono(Order.class)
        .onErrorResume(error -> {
            if (isTransientTransportFailure(error)) {
                return loadOrderFromCache(id);
            }
            return Mono.error(error);
        });
}
~~~

In real code, isTransientTransportFailure must inspect the transport/driver exception types and root causes, not merely message text. Cache fallback is only appropriate if business logic permits stale data.

If an error occurs during connectTcp or connectWebSocket, it is a session-opening error and should be handled on the connection publisher. If an error occurs in retrieveMono or retrieveFlux, it is an interaction error or a connection error interrupting the interaction; inspect the root cause and session state.

## 10. Error Observability and Logging

To classify quickly, each log or trace should contain:

- Connection ID or session correlation ID.
- Stream ID if the failure belongs to an interaction.
- Route and interaction model.
- Frame type and ERROR code if present.
- Transport type TCP/WebSocket and TLS state if applicable.
- Timestamps for SETUP, disconnect, reconnect, resume, and close.
- Exception class, root cause, and application error code.
- Number of active streams and number of affected streams.

Do not log access tokens, passwords, sensitive payloads, or authentication metadata. If payload debugging is needed, use anonymized data or log only size and schema.

Useful metrics:

| Metric | Purpose |
|---|---|
| Setup success/failure count | Detect configuration or authentication failures |
| Connection open/close count | Track session lifecycle |
| Transport disconnect count | Detect network issues or server restarts |
| Stream error count by route/code | Identify failing handlers or dependencies |
| Active stream count | Monitor load and interaction leaks |
| Reconnect/resume success rate | Evaluate resilience and recovery |
| Error rate and p95/p99 latency | Distinguish errors rising due to load or latency |

## 11. Testing Each Error Scope

You should have separate tests for setup, connection, and stream errors because their consequences differ.

### Testing Setup Errors

- Initialize a client with a MIME type unsupported by the server.
- Send invalid setup metadata or omit required information.
- Use invalid credentials.
- Verify no session is created and the error is classified at the connect step.

### Testing Connection Errors

- Shut down the server or transport while multiple streams are running.
- Simulate a TCP reset or WebSocket close.
- Make a peer stop responding to keepalives.
- Verify all streams on the connection are notified of termination and resources are cleaned up.
- Verify reconnect or resume behavior as configured.

### Testing Stream Errors

- One route emits a business error while another route keeps working on the same connection.
- Send a malformed or unauthorized request.
- Cancel one stream and verify other streams are unaffected.
- Verify the error is delivered to the right subscriber without closing the connection.

Example of testing a publisher emitting an error with Reactor Test:

~~~java
StepVerifier.create(
        service.findOrder("missing-id"))
    .expectError(OrderNotFoundException.class)
    .verify();
~~~

This is a unit test for publisher-level errors. Add integration tests through an RSocket client/server to verify the ERROR code, Stream ID, and impact scope behave as expected.

## 12. Diagnostic Checklist

When encountering an RSocket error, follow this sequence:

1. **Did the session complete SETUP successfully?** If not, check transport, SETUP parameters, MIME types, and authentication.
2. **What is the error's Stream ID?** ID 0 points to setup/connection; non-zero ID points to a specific interaction.
3. **How many streams are affected?** Many streams failing together suggests a connection issue; one stream failing suggests a route or request issue.
4. **What is the ERROR code or root cause?** Distinguish protocol errors, application errors, and transport errors.
5. **Should it be retried?** Check transience, deadline, and idempotency.
6. **How should it recover?** Reconnect, resume, or open a new stream from a cursor.
7. **Were resources cleaned up?** Check subscriptions, buffers, connection pools, and background tasks.

## 13. Conclusion

Setup errors occur before an RSocket session is ready; connection errors affect the entire session and all active streams; stream errors terminate only the interaction with the corresponding Stream ID. A Stream ID of 0 typically indicates a setup or connection-scoped error, whereas a non-zero Stream ID binds the error to a specific interaction. Transport failures may carry no ERROR frame because the underlying connection dropped before the protocol could send a notification.

In Java/Spring Boot applications, handle errors at the right boundaries: connect/setup errors on the requester-creation publisher, handler errors on the corresponding stream, and transport errors in the session lifecycle. Combine stable error codes, logs with correlation IDs, bounded retries, idempotency, and scope-specific tests so realtime systems can diagnose and recover without disrupting unrelated interactions.

References: [RSocket Protocol – Error Handling](https://rsocket.io/about/protocol/) and [RSocket Implementations](https://rsocket.io/about/implementations/).
