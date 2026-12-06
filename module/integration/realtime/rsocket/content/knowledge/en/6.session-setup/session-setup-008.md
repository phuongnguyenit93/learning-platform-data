# When Requests Are Allowed to Be Sent After Connection Setup

When a client opens a TCP or WebSocket connection to an RSocket server, having the transport connected does not mean the application has finished establishing the RSocket session. On a new connection, the initiator must send a `SETUP` frame to agree on protocol parameters. After that, when requests are allowed to be sent depends on whether the connection enables `LEASE`-based permissioning and whether the application has a separate session-initialization step.

Understanding these milestones helps avoid sending requests too early, avoid waiting for a nonexistent signal, and properly handle cases where the server rejects session setup.

## 1. Distinguishing Transport Connection from RSocket Session

An RSocket session over TCP or WebSocket can be viewed through the following milestones:

1. **Transport connected:** the TCP socket or WebSocket is open. Both sides have a channel for transmitting frames, but the RSocket protocol is not necessarily established yet.
2. **SETUP sent/received:** the initiator sends the first `SETUP` frame; the receiver reads this frame to learn the session parameters.
3. **SETUP accepted or rejected:** the receiver validates parameters and connection policy. If accepted, both sides can proceed to exchange requests per protocol rules. If rejected, the receiver sends a connection-level `ERROR` and closes the connection.
4. **Lease granted (if leasing is enabled):** the requester may only send requests upon receiving a valid `LEASE` with remaining quota.
5. **Application ready:** business initialization steps such as authentication, session registration, loading tenant context, or preparing resources have completed.

```text
Client / requester                         Server / responder
       |                                           |
       |----------- TCP / WebSocket -------------->|
       |                                           |
       |--------------- SETUP -------------------->|
       |       (MIME types, keepalive, metadata)   |
       |                                           |
       |                         validate SETUP    |
       |                                           |
       |<----------- ERROR (if rejected) ----------|  -> close connection
       |                                           |
       |        If LEASE is not used:              |
       |---- REQUEST_* can be sent after SETUP --->|
       |                                           |
       |        If LEASE is used:                  |
       |<--------------- LEASE --------------------|
       |---- REQUEST_* within quota -------------->|
       |                                           |
       |<---------- PAYLOAD / COMPLETE ------------|
```

Transport connected only confirms the transport layer is open. The application still must handle RSocket setup errors, lease policies, and business readiness state.

## 2. SETUP Is the First Frame of a New Connection

In a new RSocket connection, the initiating client must send `SETUP` with stream ID equal to `0`. This frame carries parameters so both sides agree on how to operate, typically including:

- Protocol version or required protocol parameters.
- Data MIME type and metadata MIME type.
- Keepalive interval and connection lifetime limit.
- Flag indicating whether the requester uses the leasing mechanism.
- Optional setup payload, which may carry connection-level data or metadata.

`SETUP` is the first frame on a new connection. The server must process this frame before handling subsequent requests. If the contents are invalid or contain unsupported parameters, the server can reject setup.

A common point of confusion: the RSocket protocol does not define a separate `SETUP_ACK` frame. Therefore, the client should not wait for a message named `SETUP_ACK` before sending requests. When leasing is not used, the protocol permits the client to send requests right after sending `SETUP`; frames stay ordered on the transport so the server receives `SETUP` before the requests. If the server rejects it, it returns a connection-level error.

## 3. LEASE Disabled: Requests Can Be Sent After SETUP

If the `L` flag in the `SETUP` frame is not set, the requester does not require the peer to grant leases to throttle new requests. In that case:

- The client-side requester can send requests immediately after sending `SETUP`; there is no need to wait for a separate setup-acknowledgment frame.
- The server-side requester can start sending requests after the server has received and accepted `SETUP`.
- If the server does not accept setup, the server sends `ERROR` with stream ID `0` and closes the connection. Requests currently being sent or awaiting responses must be handled as connection errors.

Sequence without lease:

```mermaid
sequenceDiagram
    participant C as Client requester
    participant S as Server responder
    C->>S: Open TCP/WebSocket transport
    C->>S: SETUP (L = 0)
    Note over C,S: Client can send requests after SETUP
    C->>S: REQUEST_RESPONSE
    Note over S: Server validates and accepts SETUP before processing request
    S-->>C: PAYLOAD response
```

If the server rejects setup:

```mermaid
sequenceDiagram
    participant C as Client requester
    participant S as Server responder
    C->>S: SETUP (L = 0)
    C->>S: REQUEST_STREAM
    S-->>C: ERROR (stream ID = 0)
    S-xC: Close connection
```

The client can recognize setup was accepted when it receives a response to a request, receives `LEASE`, or receives a request initiated by the other side. Conversely, `ERROR` on stream ID `0` indicates a connection-level error, which may be a session setup error. Since there is no separate setup acknowledgment, the application must observe communication outcomes and connection errors rather than waiting for an imaginary ACK.

## 4. LEASE Enabled: Must Wait for Permission to Send Requests

Leasing is a mechanism for one side to limit the number of new requests the other side is allowed to initiate within a time window. When a requester sets the `L` flag in `SETUP`, the requester commits to honoring leases granted by the peer.

A `LEASE` frame provides two key pieces of information:

- **TTL:** duration the lease remains valid.
- **Request count:** maximum number of requests allowed to be initiated under that lease.

When the `L` flag is set:

- The client requester must wait for the server responder to send `LEASE` before the client sends requests.
- If the server requester wants to send requests back to the client, the server must also wait for the client responder to grant `LEASE`.
- The client responder must send `LEASE` after receiving `SETUP` with the `L` flag enabled.
- When a lease expires or its granted request count is exhausted, the requester must wait for the next lease before initiating new requests.

Basic sequence with lease:

```mermaid
sequenceDiagram
    participant C as Client requester
    participant S as Server responder
    C->>S: Open transport
    C->>S: SETUP (L = 1)
    Note over C: Not yet allowed to send requests
    S->>S: Accept SETUP
    S-->>C: LEASE (TTL, request count)
    Note over C: Allowed to send within TTL and quota
    C->>S: REQUEST_RESPONSE
    S-->>C: PAYLOAD response
```

For example, the server grants a lease with a 10-second TTL and a quota of 20 requests. The client can initiate up to 20 requests while the lease remains valid. If all 20 requests are used before 10 seconds elapse, the client still has to wait for a new lease. If 10 seconds pass when only 5 requests have been used, the remaining allowance also expires.

Lease throttles new request initiations; it does not replace Reactive Streams backpressure. For `REQUEST_STREAM` or `REQUEST_CHANNEL`, demand still controls how many data items the responder may emit within a stream. One request stream can emit many items while consuming only one request allowance under the lease when initiated.

## 5. Both Directions Can Initiate Requests

Once established, RSocket is a bidirectional protocol. Client and server roles only describe which side initiated the underlying connection; both sides can act as requester or responder for individual streams.

Therefore, request-sending permission must be considered separately for each direction:

| Request Direction | Leasing Disabled | Leasing Enabled |
| --- | --- | --- |
| Client sends request to server | Client can send after sending `SETUP`; server processes after accepting setup | Client waits for `LEASE` sent by server |
| Server sends request to client | Server can send after receiving and accepting `SETUP` | Server waits for `LEASE` sent by client |

Do not treat a `LEASE` sent by the server to the client as bidirectional permission. Each responder grants leases to the requester on the opposite side; each direction has its own quota and validity window.

## 6. Spring RSocket: Creating a Requester Does Not Mean Connected

In Spring, `RSocketRequester` provides a high-level API for sending objects and receiving responses. Distinguish creating a requester from actually opening a connection.

Example:

```java
RSocketRequester requester = RSocketRequester.builder()
        .tcp("localhost", 7000);

Mono<OrderView> response = requester
        .route("orders.find")
        .data(new FindOrderCommand("ORD-2026-0018"))
        .retrieveMono(OrderView.class);
```

In this builder usage, the requester can be constructed upfront; the connection is established lazily when a request is subscribed to. Therefore, initializing the `requester` variable does not prove the transport is connected or the session is ready. When `response` is subscribed, Spring performs the connection and sends the request according to the RSocket lifecycle.

For applications requiring explicit connection lifecycle management, observe the connection, error, and close signals provided by the Spring/RSocket version API in use. Avoid using `Thread.sleep` or a fixed delay to guess that setup has completed; network latency and server processing times are not constant.

## 7. @ConnectMapping and Server-Side Readiness

Spring supports `@ConnectMapping` to handle connection setup events and the contents of the `SETUP` frame. This is the appropriate place to validate setup data, register the session, build connection context, or prepare required resources.

Example of a handler that completes only once session preparation finishes:

```java
@Controller
public class SessionController {

    private final SessionService sessionService;

    public SessionController(SessionService sessionService) {
        this.sessionService = sessionService;
    }

    @ConnectMapping
    Mono<Void> onConnect() {
        return sessionService.initializeSession();
    }
}
```

`@ConnectMapping` handles setup at the application level. Spring must complete this connection handling before beginning to process regular requests on the connection. Thus, if the session needs asynchronous authentication or initialization, return a `Mono<Void>` representing all the work that must finish. If this process errors, the error must be treated as a connection setup failure.

Do not wait for another request to complete inside `@ConnectMapping` itself if that request needs to be processed on the same connection. The request would depend on the setup handler finishing, creating a mutual wait condition. If a request needs to be launched right when the connection is created, decouple that launch from the setup handler's completion flow and handle it asynchronously using an appropriate pattern.

## 8. When Is an Application-Level READY Signal Needed?

RSocket protocol readiness and business readiness are two distinct concepts.

- Protocol readiness indicates the connection has satisfied the `SETUP` and `LEASE` rules required to initiate requests.
- Business readiness indicates the application has authenticated identity, loaded permissions, subscribed to topics, loaded tenant configuration, or prepared business resources.

If the client needs to be certain the server has completed business steps before sending critical commands, design an application-level signal. For example, the server can expose a `session.ready` route returning session info once initialization finishes; the client begins sending business commands only after receiving a successful result.

```text
Transport connected
        |
        v
SETUP sent / accepted
        |
        v
LEASE received (if enabled)
        |
        v
Request session.ready
        |
        v
Server authenticates and prepares business state
        |
        v
Response READY
        |
        v
Allowed to send business commands
```

Do not add a READY route if completing `@ConnectMapping` already satisfies requirements and the client does not need a separate confirmation signal. Add a business handshake step only when the client truly needs to know that state to decide its actions.

## 9. Handling Setup Rejection, Timeouts, and Connection Close

The server can reject `SETUP` for several reasons:

- Invalid setup version or content.
- Unsupported data MIME type or metadata MIME type.
- Invalid authentication metadata or insufficient permissions to create a session.
- Server policy disallows new connections.
- Session preparation in the setup handler fails.

Setup errors are connection-level errors, typically represented by an `ERROR` frame with stream ID `0`, followed by closing the connection. Applications should classify the error to decide whether to retry. For instance, an expired-token error requires obtaining fresh credentials; an unsupported MIME type requires fixing configuration; transient errors can be retried with backoff.

Do not retry infinitely or aggressively. Set timeouts for connecting and business initialization, use backoff with jitter for transient errors, cap retry attempts, and release resources of the old connection before creating a new one.

When a connection is closed or loses network connectivity, old lease state must not be treated as perpetual permission. When creating a new connection, the client must run a new `SETUP` flow; if using session resumption, it must follow the `RESUME` flow and the session state supported by the protocol. Restoring transport does not mean all business permissions or application subscriptions automatically remain valid.

## 10. Testing When Requests Are Allowed to Be Sent

Tests must verify both frame ordering and application behavior, not merely check that a request eventually receives a response.

| Case | What to Verify |
| --- | --- |
| Valid setup, `L` disabled | Client can send requests after `SETUP`; server processes setup before requests |
| Invalid setup | Server sends connection-level error and closes connection; request fails clearly |
| `L` enabled, `LEASE` not yet received | Requester has not initiated new requests |
| `L` enabled, `LEASE` received | Requester sends only within granted TTL and quota |
| Lease expired or count exhausted | New requests wait for the next lease |
| Bidirectional requester | Each direction honors leases granted by the opposing responder |
| `@ConnectMapping` running | Regular business handlers are not processed before setup handler completes |
| Business initialization failure | Connection or business handshake errors according to policy |
| TCP and WebSocket | Both transports exhibit the same observable protocol behavior |

In integration tests, you can record timestamps and event types on both sides: transport connected, `SETUP` received, setup handler completed, `LEASE` received, request accepted, and session ready. Logs should use correlation IDs and avoid recording tokens or sensitive metadata.

## 11. Practical Rules

- Do not treat a TCP/WebSocket connected event as proof that the RSocket session is ready.
- Send `SETUP` as the first frame of a new RSocket connection.
- Do not wait for `SETUP_ACK`, because the protocol has no separate acknowledgment frame by that name.
- Leasing disabled: the client can send requests after sending `SETUP`; the server processes them only after accepting setup.
- Leasing enabled: send requests only after receiving a valid `LEASE` with remaining quota from the corresponding peer.
- Let `@ConnectMapping` finish authentication and session preparation before handling regular requests.
- If business logic requires confirming ready status, define a separate READY signal and use it only when needed.
- Handle `ERROR` stream ID `0`, timeouts, connection close, and reconnect as session lifecycle events.

The moment requests may be sent is therefore not decided by an arbitrary wait duration. Rely on protocol state (`SETUP`, `LEASE`), Spring's initialization state, and the readiness conditions the business logic genuinely requires.
