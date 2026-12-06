# Connection Opening Sequence and Sending the SETUP Frame

Before a client and server exchange request-response, stream, or channel interactions, both sides must establish an RSocket session over the chosen transport. For a new connection, the client sends a `SETUP` frame to announce the protocol version, keepalive parameters, data format, and necessary initialization information. The server inspects this frame and then accepts or rejects the session.

`SETUP` is a connection-scoped frame with `Stream ID = 0`. It is not a business request and does not create a regular stream. By understanding this sequence properly, developers can distinguish socket opening errors, WebSocket handshake errors, RSocket setup errors, and errors occurring after interactions have already begun.

## 1. Two Steps Before the Application Sends a Request

A new RSocket connection typically goes through two phases. The first phase creates the transport channel at the network layer. The second phase uses that channel to establish the RSocket session.

```mermaid
flowchart TD
    A[Client initiates connection] --> B{Transport}
    B --> C[TCP connect]
    B --> D[HTTP Upgrade WebSocket]
    C --> E[Transport channel opened]
    D --> E
    E --> F[Client sends SETUP frame]
    F --> G{Server validates SETUP}
    G -->|Accept| H[RSocket session ready]
    G -->|Reject| I[Connection-level ERROR or close transport]
    H --> J[Client and server exchange interactions]
```

With TCP, the client opens a connection to the server's IP address and port. TCP completes the connection handshake before RSocket sends data. With WebSocket, the client performs an HTTP Upgrade and receives a `101 Switching Protocols` response; only after that do both sides exchange RSocket frames over the WebSocket channel.

A successfully opened transport does not mean the RSocket session is ready. TCP may connect, yet the server may still reject `SETUP`. Similarly, WebSocket may return `101`, yet the subsequent `SETUP` frame may still be invalid or rejected by the server.

## 2. What Is the SETUP Frame?

`SETUP` is the first frame the client sends when creating a new RSocket session. The frame has type `SETUP` (`0x01`) and `Stream ID = 0`, because the information in the frame applies to the entire connection. It informs the server which protocol version the client wants to use, what the keepalive parameters are, how data and metadata should be interpreted, and can optionally carry an initialization payload.

The main groups of information in `SETUP` include:

| Component | Purpose |
|---|---|
| Protocol version | Major/minor version of the protocol used by the client |
| Keepalive interval | Interval proposed by the client between keepalive frames |
| Max lifetime | Maximum duration a peer can wait before considering the connection inactive according to setup parameters |
| Flags | Session options, such as lease or resume |
| Metadata MIME type | Format of metadata that both sides will interpret |
| Data MIME type | Format of the payload's data section |
| Setup payload | Initialization data and metadata sent by the application, if any |

The frame header contains the Stream ID, frame type, and frame flags. The body of `SETUP` contains the session parameters, MIME types, and payload. When resume is enabled, the setup section can also contain information for identifying the session to be restored.

The logical structure can be pictured as follows:

```text
+------------------------------------------------------+
| Frame Header: Stream ID = 0, Type = SETUP             |
+------------------------------------------------------+
| Protocol Version: Major, Minor                       |
+------------------------------------------------------+
| Keepalive Interval | Max Lifetime                    |
+------------------------------------------------------+
| Setup Flags                                          |
+------------------------------------------------------+
| Metadata MIME Type | Data MIME Type                  |
+------------------------------------------------------+
| Resume information (if enabled)                      |
+------------------------------------------------------+
| Setup Payload: Metadata and Data (if present)        |
+------------------------------------------------------+
```

This is a conceptual diagram for identifying field groups, not an exact byte-size layout. When parsing raw frames, consult the corresponding RSocket specification to read each field's length, flag bits, and payload.

## 3. Information the Client Sends in SETUP

### Protocol Version

The client places the major and minor version into the `SETUP` frame. The server checks whether that version is compatible with its own implementation. If the version or configuration is not supported, the server can reject session establishment with a connection-level error.

Using an RSocket library on both sides does not automatically guarantee compatibility. You need to verify the implementation version, protocol version, and extensions enabled by the application. When upgrading libraries, test connections between client and server at the exact versions that will run in the deployment environment.

### Keepalive Interval and Max Lifetime

These two parameters help both sides detect when a connection is no longer active. The keepalive interval defines the period for sending `KEEPALIVE` frames; max lifetime sets the keepalive wait limit before considering the peer or connection unresponsive.

The values must align with the idle timeouts of firewalls, reverse proxies, and load balancers along the network path. If infrastructure closes connections after 60 seconds of idleness, while the client only sends keepalive every few minutes, the connection may be closed before the next heartbeat. If the interval is set too short, the application generates more background traffic and processing work than necessary.

RSocket keepalive is a protocol-layer mechanism. It differs from OS-level TCP keepalive and WebSocket Ping/Pong. A system can use multiple mechanisms simultaneously; configure them so they do not conflict with infrastructure timeouts.

### MIME Types for Data and Metadata

MIME types tell the server how to interpret the data and metadata parts of a payload. For example, data can be JSON (`application/json`), while metadata can use RSocket composite metadata to carry routes and authentication credentials.

MIME types must be consistent between client and server. If the client sends JSON while the server decodes using a different format, connection setup can still succeed, but subsequent requests will fail when decoding payloads. This is why setup errors should be distinguished from interaction-processing errors.

### Setup Payload

The setup payload is application data attached at session establishment time. It can carry information such as client identifier, tenant, application version, capabilities, or metadata for initial authentication. The server can use this data to check access policies or initialize connection-scoped state.

The setup payload is not a `REQUEST_RESPONSE` or `REQUEST_STREAM` payload. It is sent once when opening a new session and does not represent a business stream. If multiple requests need to be sent after connecting, the client must initiate standard RSocket interactions.

Do not place secrets in the setup payload if the transport is unprotected. For tokens or sensitive data, use TLS and an appropriate authentication policy, and avoid logging the raw payload.

### Flags and Extension Capabilities

`SETUP` has flags indicating whether the client requests certain session capabilities. Two commonly referenced capabilities are lease and resume.

- Lease allows the server to control the number of requests a client is permitted to initiate within a time window using `LEASE` frames.
- Resume supports restoring a disconnected session if both sides implement and configure this mechanism. When resume is used, the client and server must manage tokens and frame positions to continue the session.

Do not enable a flag just because the library exposes an API for it. The server must support that capability, and the application must have appropriate operational, state-persistence, and testing strategies.

## 4. Sequence for Sending SETUP and When the Session Is Ready

For a new connection, the high-level processing flow is as follows:

1. The client chooses a transport and opens a TCP or WebSocket connection to the server.
2. Once the transport is ready, the client builds a `SETUP` frame with version, keepalive, lifetime, flags, MIME types, and setup payload.
3. The client sends `SETUP` with `Stream ID = 0` on the new connection.
4. The server reads the frame and validates the structure, version, requested capabilities, and setup data.
5. If accepted, the server completes session establishment. Both sides can begin regular RSocket interactions.
6. If rejected, the server can send a connection-level `ERROR` frame with `Stream ID = 0` and an appropriate error code; in some scenarios, the transport may also be closed.

```mermaid
sequenceDiagram
    participant C as Client
    participant T as TCP or WebSocket
    participant S as RSocket Server
    C->>T: Open transport
    T-->>C: Transport connected / WebSocket 101
    C->>S: SETUP (Stream ID = 0)
    Note over S: Validate version, flags, MIME types, and payload
    alt Server accepts
        Note over C,S: RSocket session ready
        C->>S: REQUEST_RESPONSE or REQUEST_STREAM
        S-->>C: PAYLOAD / COMPLETE
    else Server rejects
        S-->>C: ERROR (Stream ID = 0)
        Note over C,S: Client handles session setup error
    end
```

An important detail: the protocol does not require the server to send a separate `SETUP_ACK` frame when accepting setup. `SETUP` is the session-opening frame sent by the client; if the server rejects it, it reports a connection-level error. Library connector APIs typically emit the connection object only after the setup process has been accepted. Therefore, when using high-level APIs, applications usually observe the result of the connect operation rather than reading an acknowledgment frame directly.

The client should send business requests only after the connect operation reports success. If building the protocol or transport layer yourself, ensure `SETUP` has been processed before emitting interaction frames that depend on the session.

## 5. Handling Server Rejection of SETUP

Setup errors are connection-scoped because the RSocket session is not yet ready for normal interactions. Some common standard error codes:

| Error Code | Value | Typical Case |
|---|---:|---|
| `INVALID_SETUP` | `0x00000001` | Setup frame is malformed or contains invalid values |
| `UNSUPPORTED_SETUP` | `0x00000002` | Server does not support the requested protocol version or setup configuration |
| `REJECTED_SETUP` | `0x00000003` | Server actively rejects session establishment |

When receiving `ERROR` with `Stream ID = 0`, the client must treat that connection as not established or terminated. Do not continue sending requests on the same session. Read the error code and diagnostic information, verify configuration on both ends, and create a new connection once the root cause has been resolved.

Do not retry setup indefinitely with the same invalid configuration. For example, if the server does not support the MIME type sent by the client, repeated retries will not make the configuration compatible. If the error is transient, retries should use a limit, backoff, and jitter to avoid creating a burst of connection attempts.

## 6. Setup Payload and Connection Handling in Spring

Spring RSocket provides `@ConnectMapping` to handle information sent in the `SETUP` frame. This annotation serves connection-bound logic, such as checking the client context or initializing session state. It differs from `@MessageMapping`, which handles RSocket interactions after the session has been established.

Example of a server handling a route in setup metadata:

```java
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.messaging.rsocket.annotation.ConnectMapping;
import org.springframework.stereotype.Controller;

@Controller
public class SessionController {

    private final ClientSessionService sessionService;

    public SessionController(ClientSessionService sessionService) {
        this.sessionService = sessionService;
    }

    @ConnectMapping("client.connect")
    public void onConnect(@Payload ClientContext context) {
        sessionService.initialize(context);
    }
}
```

`ClientContext` and `ClientSessionService` are application-defined types and services; the example assumes `initialize` performs synchronous validation. Spring maps the setup route to the `@ConnectMapping` method and converts the data portion into the corresponding object via message conversion. If initialization logic fails, the application must handle the error according to the setup policy of the Spring version in use; do not swallow errors and treat an unauthenticated client as ready.

On the client side, you can send a setup route and data using `RSocketRequester.Builder`:

```java
import org.springframework.messaging.rsocket.RSocketRequester;
import reactor.core.publisher.Mono;

Mono<RSocketRequester> requesterMono = RSocketRequester.builder()
    .setupRoute("client.connect")
    .setupData(new ClientContext("web-dashboard", "tenant-42"))
    .connectTcp("localhost", 7000);
```

`setupRoute` and `setupData` affect the session-opening frame. After `requesterMono` emits an `RSocketRequester`, the client can use that requester to send requests to business routes. For example:

```java
Mono<AccountSummary> summary = requesterMono.flatMap(requester ->
    requester.route("account.summary")
        .data(new AccountQuery("account-42"))
        .retrieveMono(AccountSummary.class)
);
```

Do not call `block()` inside the application's reactive processing flow just to obtain the requester. Chain the connection publisher with the pipeline that uses it, or manage the requester lifecycle at an appropriate layer. Builder APIs and error-handling behavior in `@ConnectMapping` can vary by Spring version; consult the documentation corresponding to the project's dependencies.

## 7. Sending SETUP Directly with RSocket Java

When not using Spring, you can configure the setup payload and session parameters directly via `RSocketConnector`. The example below illustrates a TCP client sending JSON setup data:

```java
import java.time.Duration;
import io.rsocket.RSocket;
import io.rsocket.RSocketConnector;
import io.rsocket.util.DefaultPayload;
import io.rsocket.transport.netty.client.TcpClientTransport;

RSocket socket = RSocketConnector.create()
    .setupPayload(DefaultPayload.create(
        "{\"clientId\":\"web-dashboard\",\"tenant\":\"tenant-42\"}"
    ))
    .dataMimeType("application/json")
    .keepAlive(Duration.ofSeconds(20), Duration.ofMinutes(2))
    .connect(TcpClientTransport.create("localhost", 7000))
    .block();
```

The example uses setup data to illustrate content sent once when opening a session. In real applications, choose a MIME type and codec suitable for payloads on both sides, and configure the metadata MIME type if sending metadata. `block()` is only appropriate in an example running on a synchronous startup thread; in a reactive pipeline, keep the connection result as a `Mono<RSocket>`.

When the connection succeeds, `socket` represents the established RSocket session. The application can call `requestResponse`, `requestStream`, `fireAndForget`, or `requestChannel` depending on the contract. If the connection publisher emits an error, handle the setup or transport error before using the socket.

## 8. How SETUP Differs from Business Requests and RESUME

These three message types serve different roles:

| Message | Scope | Purpose | Timing |
|---|---|---|---|
| `SETUP` | Connection | Initialize a new RSocket session | First frame on a new transport |
| `REQUEST_RESPONSE`, `REQUEST_STREAM`, `FNF`, `REQUEST_CHANNEL` | Stream | Execute business interactions | After the session has been established |
| `RESUME` | Connection | Request continuation of an interrupted session if resume is supported | When restoring an existing session |

`SETUP` is not sent per request. A single RSocket connection can serve many independent streams after one setup. If the connection is lost and the client creates a brand-new session, the client performs setup again. If the application uses the resume mechanism, recovery uses a `RESUME` frame with stored session information instead of treating it as a new setup.

Nor is the setup payload a way to send per-request information. Data that varies by business operation, such as an order ID or account query, belongs in the payload of the corresponding interaction. The setup payload is meant for context bound to the entire session, such as client identity or tenant context, and the server must still enforce access control on individual requests according to application policy.

## 9. Common Errors During Setup

| Symptom | Possible Error Layer | What to Check |
|---|---|---|
| TCP connection refused or timeout | TCP Transport | Host, port, server bind, firewall, and network routing |
| WebSocket does not return `101` | HTTP/WebSocket | URL, mapping path, Upgrade headers, proxy, and TLS certificate |
| Transport opens but setup is rejected | RSocket SETUP | Protocol version, flags, MIME types, setup payload, and server policy |
| Setup succeeds but `@ConnectMapping` does not run | Spring Messaging | Route metadata, annotations, component scan, and message conversion |
| Setup succeeds but subsequent requests fail to decode | Payload codec | Data/metadata MIME types and encoder/decoder on both sides |
| Connection closes after an idle period | Keepalive and infrastructure | Keepalive interval, max lifetime, and proxy/load balancer idle timeout |

Diagnose in order from lower layers to higher layers:

1. Confirm the server is listening on the correct transport, host, port, and path.
2. Check whether the client can open the TCP connection or complete the WebSocket handshake.
3. Inspect the `SETUP` frame, protocol version, flags, and MIME types.
4. Confirm the server accepts setup and the connect API completes.
5. If using Spring, verify `@ConnectMapping` along with the setup route and setup data.
6. Send a simple business request to verify the route, payload codec, and handler.
7. Test keepalive, timeouts, and reconnect behavior under realistic network conditions.

Do not infer that setup succeeded merely because the TCP port opened or WebSocket returned `101`. Nor infer that business requests work merely because setup succeeded; the two phases have separate configurations and failure modes.

## 10. Security Notes When Establishing a Session

Setup payload and metadata can contain client-identifying information or credentials. When transmitting over untrusted networks, enable TLS on the transport: TLS for TCP or `wss://` for WebSocket. Certificates must be verified against the correct hostname, and proxy configurations must protect any network hop after TLS termination if data continues across untrusted networks.

The server should not trust a `tenantId` or `clientId` value merely because it appears in the setup payload. Those values can be self-asserted by the client. Authenticate identity and check access permissions before binding context to the session. In multi-tenant systems, ensure connection-scoped state cannot be cross-used between clients.

Do not log tokens, passwords, or entire setup payloads. When diagnostics are needed, log only non-sensitive fields such as client type, application version, setup outcome, error code, and correlation ID. If setup is rejected, logs should help distinguish configuration errors from authentication errors without leaking secret details to the client.

## 11. Conclusion

The sequence for opening a new RSocket session consists of opening the transport, sending a `SETUP` frame at `Stream ID = 0`, letting the server validate session parameters, and starting business interactions only after setup is accepted. `SETUP` carries the protocol version, keepalive, lifetime, flags, MIME types, and setup payload; this information shapes how both sides communicate across the entire connection.

When implementing with RSocket Java or Spring, treat setup as a distinct session-initialization phase. Verifying transport, setup, `@ConnectMapping`, and request handlers in order helps pinpoint issues faster while avoiding sending requests before the session is ready or misplacing per-request data into the setup payload.
