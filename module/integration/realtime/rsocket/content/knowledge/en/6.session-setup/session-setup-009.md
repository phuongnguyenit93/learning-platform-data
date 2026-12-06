# Managing Session Information and Connection-Bound Resources

An RSocket connection can be long-lived and carry many concurrent requests or streams. During that time, the server often needs to retain shared information for the connected peer, such as authenticated identity, tenant, client version, supported capabilities, and resources serving bidirectional communication. These data and resources belong to the scope of a connection session, not to an individual request.

RSocket provides the SETUP frame for both sides to start a session and agree on communication parameters. An application can send initialization data in SETUP, authenticate that information, create a server-side session context, and attach resources sharing the connection's lifecycle. When the connection closes, these resources must be released. If the client reconnects, that is a new session and the server must re-establish context per system policy.

## 1. Distinguishing Session Information from Request Information

A realtime application typically has three data scopes:

| Scope | Examples | Lifecycle |
| --- | --- | --- |
| Connection/session | Authenticated principal, verified tenant, client ID, application version, capabilities, shared subscriptions. | From when SETUP is accepted until the connection closes. |
| Request/stream | Route, correlation ID, business data, deadline, pagination info. | Within a specific request or stream. |
| Application | Shared configuration, connection pools, singleton services, serializers. | Following the application or bean lifecycle. |

Information that changes per request should not be stored as connection state. For example, a client can send multiple order-lookup requests with different order IDs; each ID belongs in the request's data. Conversely, a tenant that has been authenticated and bound to the session can be used as shared context for requests on that connection.

Do not equate a connection with a user. One user may open multiple connections from different devices or browser tabs. Each connection has its own lifecycle and resources, even though they map to the same principal. Therefore, distinguish user ID, client ID, and connection/session ID.

## 2. SETUP Is the Starting Point of a Session

In RSocket, the client sends the SETUP frame first after the TCP or WebSocket transport is established. SETUP initializes the protocol session and carries parameters such as:

- RSocket protocol version.
- KEEPALIVE interval and maximum allowed duration without receiving frames.
- Default data MIME type for payloads.
- Default metadata MIME type for metadata.
- Feature flags such as Resume or Lease if used.
- Setup payload, which can contain initialization data and metadata.

Setup payload is suitable for passing information needed when starting a connection, such as client application name, business protocol version, capabilities, or credentials per the agreed authentication mechanism. The server can validate this data before accepting the session.

General sequence:

~~~text
Client                              Server
  |                                    |
  |---- open TCP / WebSocket --------->|
  |                                    |
  |---- SETUP ------------------------>|
  |     data MIME type                 |
  |     metadata MIME type             |
  |     keepalive parameters           |
  |     setup payload                  |
  |                                    |
  |                         validate SETUP
  |                         authenticate / create context
  |                                    |
  |<======= session READY ============>|
  |                                    |
  |---- request / stream ------------->|
  |<--- response / stream -------------|
  |                                    |
  |---- close or lose connection ----->|
  |                         release resources
~~~

SETUP is a connection-level initialization message, not a regular business request. Data or metadata in SETUP is not automatically injected into every subsequent request. If a value must vary per message, the client must send it in the corresponding message's payload or metadata.

RSocket does not use a separate SETUP_ACK frame to confirm success. On the client side, the connect API emits the RSocket object only after setup is accepted; if setup is rejected, the connect Publisher terminates with an error. On the server side, the application receives a setup event or acceptor callback to authenticate and create a responder.

## 3. Sending Initialization Information from the Client

With Spring, <code>RSocketRequester.Builder</code> allows configuring data MIME type, metadata MIME type, and data sent in SETUP. The example below sends client identification info and capabilities:

~~~java
MimeType compositeMimeType = MimeTypeUtils.parseMimeType(
    "message/x.rsocket.composite-metadata.v0"
);
MimeType clientContextMimeType = MimeTypeUtils.parseMimeType(
    "application/vnd.example.client-context"
);

Mono<RSocketRequester> requesterMono = RSocketRequester.builder()
    .dataMimeType(MimeTypeUtils.APPLICATION_JSON)
    .metadataMimeType(compositeMimeType)
    .setupRoute("client.connect")
    .setupData(new ClientHello(
        "web-dashboard",
        "2.4.0",
        List.of("orders.watch", "inventory.read")
    ))
    .setupMetadata(
        new ClientContext("tenant-42", "browser"),
        clientContextMimeType
    )
    .connect(TcpClientTransport.create("localhost", 7000));
~~~

In the example, route <code>client.connect</code> routes SETUP information to the connection-initialization handler on the server. <code>ClientHello</code> is SETUP data; <code>ClientContext</code> is a metadata entry with its own MIME type. The session's metadata MIME type is set to Composite Metadata so it can carry multiple entries. Client and server must agree on serializers, MIME types, and the structure of each data type.

For WebSocket, setup payload configuration is similar; just replace the transport with a WebSocket transport and the corresponding endpoint address. Other setup parameters still belong to the RSocket session after the transport opens.

Do not send an object containing full client configuration, personal data, and secrets in SETUP. Send only fields truly needed for session initialization. Credentials should use the appropriate RSocket/Spring Security authentication mechanism and must be protected by TLS when transmitted over the network.

## 4. Handling SETUP on the Server with Spring

Spring RSocket supports <code>@ConnectMapping</code> to handle connection setup events. The route of <code>@ConnectMapping</code> is matched against the setup route sent by the client. The handler can read setup data, verify initial info, and reject the connection if initialization conditions are invalid.

Example:

~~~java
@Controller
public class ClientConnectionController {

    private final ClientPolicy clientPolicy;

    public ClientConnectionController(ClientPolicy clientPolicy) {
        this.clientPolicy = clientPolicy;
    }

    @ConnectMapping("client.connect")
    public Mono<Void> onConnect(@Payload ClientHello hello) {
        return clientPolicy.validate(
                hello.clientName(),
                hello.clientVersion(),
                hello.capabilities()
            )
            .then();
    }
}
~~~

This method is invoked during the connection setup phase. If validation returns an error, setup can be rejected and the client does not receive a ready RSocket requester. Do not use <code>@ConnectMapping</code> to perform long business work or wait on an unbounded task; setup must finish quickly so the client can begin using the session.

<code>@ConnectMapping</code> fits checking initialization information and applying policy at the Spring layer. If the application needs direct control over responder lifecycle, connection-specific state, or low-level resources, RSocket Java's <code>SocketAcceptor</code> can be used. Choose one clear owner for creating and releasing session context to avoid two layers managing the same resource.

## 5. Creating a Connection-Bound Session Context

After successful authentication, the server can create a context object representing the connection. The context typically holds validated data and resources whose lifecycle does not exceed the connection:

~~~java
public final class ConnectionSession {
    private final String connectionId;
    private final Principal principal;
    private final String tenantId;
    private final String clientName;
    private final String clientVersion;
    private final Disposable.Composite resources =
        Disposables.composite();

    public ConnectionSession(
            String connectionId,
            Principal principal,
            String tenantId,
            String clientName,
            String clientVersion) {
        this.connectionId = connectionId;
        this.principal = principal;
        this.tenantId = tenantId;
        this.clientName = clientName;
        this.clientVersion = clientVersion;
    }

    public void addResource(Disposable resource) {
        resources.add(resource);
    }

    public void close() {
        resources.dispose();
    }

    public String connectionId() {
        return connectionId;
    }

    public Principal principal() {
        return principal;
    }

    public String tenantId() {
        return tenantId;
    }
}
~~~

This example illustrates grouping resources under a single owner. Identifying fields should be set once after authentication and not arbitrarily mutated during the session. Reactive resources are registered into <code>Disposable.Composite</code>; when the connection closes, calling <code>dispose()</code> cancels subscriptions belonging to the session.

Do not store raw tokens directly if only the authenticated identity is needed. Keep the principal or a minimal identity object according to security policy. If tenant info must be stored, obtain the verified tenant from the principal or authorization step rather than trusting a tenant string self-declared by the client.

## 6. Binding Context and Resources to the Responder

At the RSocket Java layer, <code>SocketAcceptor</code> receives the setup payload and the socket used to send data toward the client. This is where you can authenticate setup info, create the session context, and build a dedicated responder for that connection.

~~~java
SocketAcceptor acceptor = (setup, sendingSocket) ->
    authenticate(setup)
        .map(identity -> {
            ConnectionSession session =
                sessionRegistry.open(identity);

            RSocket responder =
                new SessionResponder(session, sendingSocket);

            responder.onClose()
                .doFinally(signal ->
                    sessionRegistry.close(session.connectionId()))
                .subscribe();

            return responder;
        });
~~~

<code>SessionResponder</code> is an application-implemented responder; it receives <code>ConnectionSession</code> via its constructor and uses that context when handling requests. <code>sendingSocket</code> allows the server to initiate interactions back toward the client if the application needs bidirectional communication. Each acceptor invocation creates a responder for one connection, preventing one connection's state from mixing with another's.

The snippet is an organizational skeleton; functions <code>authenticate</code>, <code>sessionRegistry.open</code>, <code>sessionRegistry.close</code>, and <code>SessionResponder</code> must be implemented according to the application's security and business model. When using Spring, you can let the framework handle routing and serialization while a session-management component owns context and resource cleanup.

A registry can use a <code>ConcurrentMap</code> to look up sessions by connection ID:

~~~java
public final class SessionRegistry {
    private final ConcurrentMap<String, ConnectionSession> sessions =
        new ConcurrentHashMap<>();

    public ConnectionSession open(AuthenticatedIdentity identity) {
        ConnectionSession session = createSession(identity);
        sessions.put(session.connectionId(), session);
        return session;
    }

    public void close(String connectionId) {
        ConnectionSession session = sessions.remove(connectionId);
        if (session != null) {
            session.close();
        }
    }

    private ConnectionSession createSession(
            AuthenticatedIdentity identity) {
        return new ConnectionSession(
            UUID.randomUUID().toString(),
            identity.principal(),
            identity.tenantId(),
            identity.clientName(),
            identity.clientVersion()
        );
    }
}
~~~

Performing <code>remove</code> before closing ensures repeated termination signals do not release the same session multiple times through the registry. <code>ConnectionSession.close()</code> itself should also be idempotent to guard against race conditions between shutdown, timeouts, and transport errors.

## 7. Choosing Which Resources Should Be Bound to a Connection

A resource should only be bound to a connection if it genuinely needs to exist for the duration of the session and is shared across requests belonging to that session.

| Resource | Bind to Connection? | Notes |
| --- | --- | --- |
| Authenticated identity and verified tenant | Yes | Use as security context; still check permissions on each business resource. |
| Shared event-monitoring subscription | Yes | Cancel when connection closes or when client unsubscribes. |
| Sink pushing notifications to a client | Yes | Bound buffers and handle slow subscribers. |
| Per-connection counters, metrics | Yes | Tag with controlled IDs, avoiding excessive cardinality. |
| Small session-only cache | Yes, if bounded | Give it a TTL or size cap and clear on close. |
| DTO of a single request | No | Exists only within request-processing scope. |
| Database connection pool | No | Application-level shared resource; do not create a pool per RSocket session. |
| Database transaction | Generally no | Do not hold transactions open across a long-lived connection. |
| File descriptor or temporary buffer of a message | No | Release once message processing finishes. |

Attaching too many resources to a connection can cause server memory usage to scale with client count. If each connection holds a subscription, large buffers, and unbounded caches, concurrent client count directly dictates resource consumption.

Set limits on session count, subscriptions per session, buffer sizes, and idle duration. When a client abruptly loses connectivity, cleanup may occur only after keepalive or timeout detects the failure; thus, session resources should have independent limits and timeouts if needed.

## 8. Managing Resources Across the Lifecycle

A session context's lifecycle should follow the connection lifecycle:

1. **Create:** transport opens and SETUP is accepted.
2. **Authenticate:** verify credentials, principal, tenant, and client policy.
3. **Initialize:** create session context and register needed resources.
4. **Use:** multiple requests or streams access the context within permission boundaries.
5. **Close:** connection completes, is disposed, errors, or times out.
6. **Clean up:** cancel subscriptions, close sinks, remove registry entry, and free session caches/buffers.

An example of managing a subscription:

~~~java
Disposable subscription = eventBus
    .eventsFor(session.tenantId())
    .subscribe(event -> sendToClient(session, event));

session.addResource(subscription);
~~~

When the connection closes, <code>session.close()</code> disposes the subscription and stops sending events to that client. If <code>sendToClient</code> issues requests over RSocket, handle send errors and check closed state; do not allow an error in a callback to break cleanup of remaining resources.

Do not hold one global subscription and push data from all tenants to every connection. Filter data by authenticated principal and tenant before feeding into each session's stream. If a stream is shared among multiple clients, manage reference counts and cleanly separate the shared stream's lifecycle from each subscriber's lifecycle.

## 9. Closing Connections and Handling Cleanup

A connection can end in several ways:

- Client explicitly calls dispose or closes transport.
- Server actively closes the session on shutdown or permission revocation.
- Peer sends a connection close signal.
- Transport drops due to network error, proxy, or process termination.
- KEEPALIVE detects the peer stopped responding within the allowed window.

Applications should use one unified cleanup path for these cases. For instance, when observing <code>RSocket.onClose()</code>, the final callback can call <code>SessionRegistry.close(connectionId)</code>. When the application shuts down proactively, the same registry method is also called. Cleanup must be safe when invoked multiple times.

Do not rely solely on disconnect events from the client. A client can power off or lose network without sending an intentional close message. KEEPALIVE and timeouts help the server detect abandoned sessions; meanwhile, resources with TTLs or size limits keep the system from depending on a perfect close signal.

If you need to wait for active streams to finish, set a concrete deadline. Once the deadline expires, cancel remaining resources and close the session. Do not wait indefinitely because a stream may never complete.

## 10. Reconnecting Creates a New Session

When a client reconnects after losing connectivity, a new transport and new RSocket session are created. The server must re-run SETUP, re-authenticate info, and create a new context. A new connection ID distinguishes the new session from the old session.

Do not assume resources from the old session carry over to the new session. Subscriptions, sinks, or buffers bound to the old connection must be closed; the client re-subscribes to the flows it still needs. If business logic requires state recovery, store critical state at the application layer or in a database under a stable key rather than keeping it solely inside the session object.

Resume is a separate RSocket extension that can restore some protocol state when both sides support and configure it properly. Resume does not turn every Java resource attached to an old connection object into a resource that automatically keeps living. The application still must define how to handle session context, subscriptions, and side effects when resume succeeds or fails.

If one user opens two devices, the two connections can both be authenticated under one principal yet have two independent connection contexts. When the user logs out, the system may need to revoke a specific connection or all connections belonging to that principal; this is the application's session-management policy.

## 11. Securing Session Information

Setup data and metadata coming from the client must be treated as untrusted input until verified. A client sending tenant-42, role=ADMIN, or a list of capabilities does not prove the client holds those permissions.

Key principles:

- Authenticate using a proper security mechanism, such as authentication metadata supported by Spring Security.
- Obtain the principal from the server's authentication result, rather than constructing a principal from a client-declared username.
- Bind the tenant to the authenticated identity and verify permissions on each resource.
- Store only necessary information in the session context; avoid keeping raw tokens or secrets longer than needed.
- Bound setup payload and metadata sizes to prevent abnormal resource consumption.
- Do not log tokens, credentials, or sensitive payloads.
- Have expiration and revocation policies when credentials are revoked or users are locked.

Setup payload is initialization data for a connection, not a complete authorization mechanism. Sensitive routes must still check permissions when invoked, because permissions can change while a connection remains open.

## 12. Testing Session and Resource Management

Test the session context lifecycle alongside communication behavior:

| Scenario | Outcome to Verify |
| --- | --- |
| Valid SETUP | Server authenticates and creates exactly one session context. |
| SETUP missing or invalid credentials | Connection is rejected; no session or subscription left behind. |
| Invalid tenant | No context is created with access to that tenant. |
| Multiple connections for same principal | Each connection has its own context and resources. |
| One connection closes normally | Only that connection's resources are disposed and registry entry removed. |
| Transport drops abruptly | Cleanup occurs after error or timeout is detected. |
| Cleanup invoked multiple times | No error and no accidental release of another session's resources. |
| Client reconnects | Creates new connection ID and context; needed subscriptions are restored per policy. |
| One stream canceled | Stream-specific resources are released without closing the whole session if unnecessary. |
| Server shutdown | Stops accepting new sessions and releases remaining sessions within the allowed deadline. |

Integration tests with a real RSocket server over a test transport can check the session count in the registry, active subscription counts, and that <code>Disposable</code> instances are disposed. For asynchronous flows, use <code>StepVerifier</code> or timed latches to prevent tests from hanging indefinitely.

## 13. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Storing tenant or principal globally | Requests from different connections can mix up contexts. | Create separate context per connection and check permissions per request. |
| Trusting setup data as verified identity | Client can forge tenant or role claims. | Authenticate credentials and obtain identity from server security context. |
| Putting per-request data into session | Stale or wrong data gets reused. | Keep request data scoped to message/stream. |
| Not disposing subscriptions on disconnect | Subscriptions and buffers keep holding resources. | Collect resources in session context and clean up on <code>onClose</code>. |
| Non-idempotent cleanup | Duplicate close signals cause errors or wrong releases. | Use atomic registry removal and a close method safe to call multiple times. |
| Holding per-session transactions or pools | Resource usage spikes with connection count. | Use application-level pools and short transactions per business operation. |
| Carrying session objects across reconnect | Old resources may already be closed or invalid. | Create a new context and recover business state in a controlled manner. |

## 14. Key Takeaways

- SETUP initializes an RSocket session and can carry setup data and metadata.
- Session info has connection lifecycle; per-call business data belongs to the request or stream.
- Authenticate setup before creating context and store only server-verified identity.
- Each connection should have its own session context and bounded set of resources.
- Observe <code>onClose()</code> and use a unified cleanup path to dispose session subscriptions, sinks, and caches.
- Reconnect creates a new session; the application must re-authenticate and re-initialize context.
- Session context does not replace per-request authorization, and per-client long-lived transactions or connection pools should not be held.
