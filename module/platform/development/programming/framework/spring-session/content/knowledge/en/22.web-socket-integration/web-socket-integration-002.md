# Scope of Spring WebSocket, STOMP Integration and Limitations with Other WebSocket APIs

Spring Session can coordinate with WebSocket connections to maintain the HTTP session lifecycle and close open connections when the session ends. Built-in integration focuses on Spring WebSocket with Spring Messaging/STOMP. In this model, inbound STOMP messages from the client can update the Spring Session's last-accessed time; when the session is destroyed or expires, the WebSocket connections associated with that session can be closed.

This scope should be distinguished from raw WebSocket protocol, JSR-356, RSocket, or custom socket APIs managed directly by the application. A WebSocket connection upgraded from HTTP does not automatically create a new HTTP request for each message. Without a mechanism to update the session based on inbound messages, an open connection can end up paired with an expired `HttpSession`. This lesson explains the Spring WebSocket/STOMP model, how to enable the integration, the automatically registered components, and the limitations when using other APIs.

## 1. WebSocket, STOMP, and Spring Session Address Different Layers

The components have distinct roles:

| Component | Role |
|---|---|
| WebSocket | Provides a long-lived bidirectional communication channel between client and server after the HTTP handshake |
| STOMP | Defines frames and messaging semantics such as `CONNECT`, `SUBSCRIBE`, `SEND`, and `DISCONNECT` |
| Spring WebSocket/Spring Messaging | Integrates WebSocket with handlers, message channels, message brokers, and Spring abstractions |
| Spring Session | Stores and manages the `HttpSession` lifecycle in a repository such as Redis or JDBC |

WebSocket does not require STOMP. An application can send text or binary frames using a custom protocol. STOMP is an application protocol that can run over WebSocket; Spring provides message broker support to route frames to `@MessageMapping` handlers or a broker.

Spring Session does not replace the WebSocket transport and is not a message broker. It bridges the HTTP session lifecycle with the Spring WebSocket infrastructure so that session timeouts, user activity, and connection closing are better coordinated.

## 2. Why Do WebSocket Connections Need Separate Session Integration?

In standard HTTP, each request can carry a session cookie. Spring Session reads the session from the repository, processes the request, and updates `lastAccessedTime` when the request uses the session.

After the WebSocket handshake, the connection is upgraded. Subsequent messages are transmitted over the same socket; they are not new HTTP requests carrying the session cookie as before. Therefore, relying solely on WebSocket activity does not automatically refresh the `HttpSession` last-accessed time.

If the application does not update the session on inbound activity:
- The user keeps sending messages over the socket, yet the session can expire due to idle timeout.
- The session expires while the socket remains open for some time waiting for cleanup events.
- An old connection might continue receiving data if the application does not check state and close the socket.
- Login state between HTTP endpoints and WebSocket endpoints can become inconsistent.

Spring Session WebSocket integration handles two main tasks: updating the session when inbound messages arrive from the client and closing the WebSocket connection when the corresponding Spring Session terminates.

## 3. Official Support Scope: Spring WebSocket and STOMP

Spring Session's WebSocket integration works with Spring WebSocket support. Automatic configuration is provided through `AbstractSessionWebSocketMessageBrokerConfigurer`, a base class implementing `WebSocketMessageBrokerConfigurer` for message broker/STOMP setups.

This configuration adds hooks into:
- The STOMP endpoint handshake.
- The inbound message channel.
- The WebSocket transport handler.
- A listener tracking the relationship between the Spring Session ID and WebSocket connections.

Therefore, the built-in integration path fits applications using `@EnableWebSocketMessageBroker`, `StompEndpointRegistry`, and `MessageBrokerRegistry`.

Spring Session does not provide the same automatic mechanism for every API named WebSocket. In particular, the Spring Session documentation explicitly states that this integration does not apply directly to JSR-356 because that API lacks the corresponding hook to intercept inbound WebSocket messages in the way the integration requires.

## 4. Configuring Spring WebSocket with STOMP

A typical Spring WebSocket/STOMP configuration implements `WebSocketMessageBrokerConfigurer`:

```java
@Configuration
@EnableWebSocketMessageBroker
public class WebSocketConfig implements WebSocketMessageBrokerConfigurer {

    @Override
    public void registerStompEndpoints(StompEndpointRegistry registry) {
        registry.addEndpoint("/messages");
    }

    @Override
    public void configureMessageBroker(MessageBrokerRegistry registry) {
        registry.enableSimpleBroker("/queue/", "/topic/");
        registry.setApplicationDestinationPrefixes("/app");
    }
}
```

To add Spring Session WebSocket support, replace directly implementing the interface with extending the specialized base class:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.session.Session;
import org.springframework.session.web.socket.config.annotation.AbstractSessionWebSocketMessageBrokerConfigurer;
import org.springframework.web.socket.config.annotation.EnableWebSocketMessageBroker;
import org.springframework.web.socket.config.annotation.StompEndpointRegistry;
import org.springframework.messaging.simp.config.MessageBrokerRegistry;

@Configuration
@EnableScheduling
@EnableWebSocketMessageBroker
public class WebSocketConfig
        extends AbstractSessionWebSocketMessageBrokerConfigurer<Session> {

    @Override
    protected void configureStompEndpoints(StompEndpointRegistry registry) {
        registry.addEndpoint("/messages");
    }

    @Override
    public void configureMessageBroker(MessageBrokerRegistry registry) {
        registry.enableSimpleBroker("/queue/", "/topic/");
        registry.setApplicationDestinationPrefixes("/app");
    }
}
```

Two important changes:
1. Extend `AbstractSessionWebSocketMessageBrokerConfigurer<Session>` instead of implementing `WebSocketMessageBrokerConfigurer` directly.
2. Change the endpoint registration method from `registerStompEndpoints` to `configureStompEndpoints`.

The base class invokes and adds the necessary hooks for Spring Session. Session storage configuration with Redis/JDBC still must be configured separately; this class does not create a session repository on its own.

## 5. Components Automatically Registered by Spring Session

`AbstractSessionWebSocketMessageBrokerConfigurer` performs several configurations behind the scenes:

| Component | Where it is integrated | Purpose |
|---|---|---|
| `SessionRepositoryMessageInterceptor` | STOMP endpoint handshake interceptor | Places the Spring Session into the WebSocket session attributes so last access can be updated |
| `SessionRepositoryMessageInterceptor` | Inbound `ChannelInterceptor` | Updates the last-accessed time when the client sends messages |
| `WebSocketConnectHandlerDecoratorFactory` | WebSocket transport handler | Generates connection events containing the WebSocket session |
| `WebSocketRegistryListener` | Spring application context | Tracks the relationship between Spring Session IDs and WebSocket connections to close sockets when a session ends |

Thanks to these components, the application does not need to write custom interceptors just to store the session in handshake properties or manually maintain a session-ID-to-socket map when STOMP is configured via the base class.

Do not manually register a second set of interceptors or listeners doing the same job without checking the automatic configuration first. Duplicate registration can cause multiple session updates, repeated listener execution, or hard-to-diagnose connection lifecycle issues.

## 6. Inbound Messages Update the Last-Accessed Time

`SessionRepositoryMessageInterceptor` is attached to the inbound channel. When a message from the client enters the system, the interceptor can update the `lastAccessedTime` of the associated Spring Session.

Overview flow:

```mermaid
sequenceDiagram
    participant C as WebSocket client
    participant H as HTTP handshake
    participant W as Spring WebSocket/STOMP
    participant I as SessionRepositoryMessageInterceptor
    participant R as Spring Session repository
    C->>H: Upgrade request + session cookie
    H->>R: Resolve HttpSession
    R-->>H: Session
    H->>W: WebSocket/STOMP connected
    C->>W: Inbound STOMP message
    W->>I: ChannelInterceptor
    I->>R: Save updated lastAccessedTime
    R-->>I: Save completed
    W-->>C: Message processing/response
```

Only inbound activity from the client is treated as an activity signal to extend an idle session. Messages pushed by the server to the client or data received by the client do not prove the user is active, so they do not refresh the session under the same mechanism.

This point matters for chat, dashboards, and notifications. A user may keep a page open receiving continuous notifications without sending any messages. Without inbound activity, the session can still expire according to the idle timeout even though the socket remains open.

## 7. STOMP Heartbeats Do Not Equal Business Activity

STOMP can support heartbeats between client and server to detect dead connections or maintain transport state. Heartbeats and business messages serve different goals:

- Heartbeats check connection liveness.
- Inbound messages from the user represent application activity.
- HTTP session timeout determines the period of inactivity recorded by the repository.

Do not assume every heartbeat counts as user activity and automatically extends `HttpSession`. Check which frame types pass through the inbound channel in your specific version and configuration. If the product needs to keep the session alive while the user is not interacting, define an explicit policy, such as the client sending an authenticated, rate-limited application-level activity message.

Do not use heartbeats to extend a session indefinitely. That can keep a login session alive forever just because a browser tab stays open, violating idle timeout requirements. If an absolute lifetime is needed, implement a separate absolute limit alongside the idle timeout.

## 8. When a Spring Session Ends, WebSocket Connections Are Closed

Spring Session WebSocket integration tracks sockets opened within an HTTP session. `WebSocketRegistryListener` maintains the relationship between the session ID and the corresponding WebSocket connections.

When a Spring Session terminates, for example:
- The user logs out and the session is invalidated.
- The session expires.
- An administrator deletes the session.
- The session is revoked by a security policy.

the listener can look up the associated WebSocket connections and close them. This prevents sockets from lingering indefinitely after the HTTP session identity is no longer valid.

Closing the socket does not replace authorization at the message layer. Handlers must still check permissions on destinations and data whenever processing sensitive operations. A message already queued or in progress at the exact moment the session is revoked needs a clear handling policy.

## 9. Socket Close Timing Depends on Detecting Session Expiration

Logical session expiration and physical data cleanup from Redis/JDBC do not necessarily occur at the exact same instant. Repositories may use TTL, keyspace notifications, or cleanup tasks to detect expiration.

Therefore, a WebSocket connection may be closed after the session destruction event is emitted and processed by the listener, rather than at the exact millisecond the session timeout threshold is reached. The Spring Session documentation notes that Redis notifications may arrive with a delay and periodic cleanup tasks help close sockets within a reasonable window.

Do not treat event delay as proof that the session is still valid. All sensitive operations must still verify state and permissions; closing the socket is a transport lifecycle synchronization measure after the session ends.

Across different repositories and environments, check:
- The mechanism for publishing session expiration/deletion events.
- Datastore notification configuration.
- Cleanup schedule and whether the scheduler is running.
- Whether the listener receives events on the node holding the WebSocket connection.
- Whether the application logs errors when closing sockets.

## 10. SockJS Is a Fallback for Spring WebSocket/STOMP

SockJS provides fallback transports when the client environment or proxy does not support WebSocket directly. In Spring, a STOMP endpoint can be registered as follows:

```java
@Override
protected void configureStompEndpoints(StompEndpointRegistry registry) {
    registry.addEndpoint("/messages")
            .setAllowedOriginPatterns("https://app.example.com")
            .withSockJS();
}
```

When using the Spring Session base class, `SessionRepositoryMessageInterceptor` is automatically added to the registered STOMP endpoints, including the corresponding SockJS configuration.

SockJS is neither a different session repository nor a replacement for STOMP at the message layer. It provides transport/fallback options for connecting to the same messaging endpoint. The limitations regarding session activity and lifecycle still need to be understood in terms of Spring Messaging's inbound/outbound flow.

Configure allowed origins according to actual domains. Do not use a broad wildcard for endpoints with cookie authentication without a valid reason and appropriate protection policies.

## 11. HTTP Handshake and User Identity

A WebSocket handshake begins with an HTTP request. For applications using session cookies, the browser sends the session cookie in the handshake request according to the appropriate cookie and SameSite policies.

If the HTTP request has been authenticated by Spring Security, Spring WebSocket can attach the request's `Principal` to the `WebSocketSession`. When using STOMP, this identity is used as the user of the message session. This lets `@MessageMapping` handlers know who the sender is without trusting a client-declared username in the payload.

Guidelines:
- Authenticate the HTTP handshake just like other protected endpoints.
- Only allow origins appropriate for the application.
- Do not trust `userId` or `role` fields sent by the client in messages.
- Use the server-authenticated `Principal` to identify the subject.
- Check permissions for each destination and each data operation.
- Do not treat a successful WebSocket handshake as permission to access every topic/queue.

If using tokens instead of cookies, design how the token is passed and verified at the handshake or STOMP `CONNECT` according to supported APIs; do not assume the browser `WebSocket` constructor allows arbitrarily adding an HTTP `Authorization` header like a standard HTTP client.

## 12. Spring Security and Protecting STOMP Messages

Spring Security can protect inbound STOMP messages through message security configuration. Rules should restrict:
- Who is allowed to send to application destinations such as `/app/**`.
- Who is allowed to subscribe to public topics.
- Who may only receive their own private queues.
- Which messages require specific roles or authorities.
- Which operations require data ownership checks.

Conceptual example with message security:

```java
@Configuration
@EnableWebSocketSecurity
public class WebSocketSecurityConfiguration {

    // Declare AuthorizationManager<Message<?>> according to
    // the application's destinations and message types.
}
```

This is a skeleton example; matchers and authorization rules must be defined according to your Spring Security version and the application's destination structure. For STOMP over WebSocket using session cookies, Spring Security typically requires a CSRF token in the `CONNECT` frame under the default security configuration. The client needs to obtain the token and send the proper native header according to the configured rules.

Do not disable CSRF for all of WebSocket just to make the connection work. If the policy needs adjustment, strictly scope the exempted endpoints, origins, and message types, and test against cross-site WebSocket hijacking attacks.

## 13. Distinguishing WebSocket Transport Timeout and HttpSession Timeout

These two timeouts are independent:

| Timeout | Controlled by | Expiration leads to |
|---|---|---|
| HTTP session idle timeout | `maxInactiveInterval` and activity recorded by the repository | Session is no longer valid; Spring Session publishes an event when termination is detected |
| WebSocket transport idle/connection timeout | Transport, proxy, or server configuration | Socket connection is closed |
| STOMP heartbeat | Client/server heartbeat configuration | Detecting an unresponsive peer or keeping the transport connection alive |
| Absolute login lifetime | Security policy implemented by the application | Forcing re-authentication even if the session still has activity |

A live WebSocket connection does not mean the session is still valid. Conversely, a valid session does not guarantee the socket has not been closed by a proxy or the network.

Choose appropriate values and test the interaction between them. For example, if the WebSocket transport timeout is shorter than the HTTP session timeout, the user may need to reconnect while still authenticated via the session cookie. If the session timeout is shorter than the duration the user keeps a tab open without sending inbound messages, the socket will be closed when the session ends.

## 14. Spring Session WebSocket Does Not Automatically Distribute Sockets Across Nodes

Spring Session can share `HttpSession` via Redis or JDBC, but a WebSocket connection is a TCP connection terminating on the instance that received the handshake. Sharing sessions does not automatically move sockets to another node and does not turn a message broker into a cluster.

In a multi-instance system:
- The load balancer routes the handshake to one node.
- The socket stays attached to that node until closed or disconnected.
- The node must manage local WebSocket connections and their corresponding session IDs.
- The Spring Session repository provides shared session state.
- The broker may be a local simple broker or an external broker relay; message distribution must be designed separately.

When a session is destroyed, the node holding the socket needs to receive the appropriate event to close the connection. If the repository emits events via Redis pub/sub or another mechanism, verify that events are delivered to every instance that needs to handle them. Merely configuring the same Redis session namespace does not prove that sockets on all nodes will close on time.

Sticky sessions can reduce reconnects or help operate some local brokers, but they do not replace a shared session store and do not guarantee socket failover. When a node dies, clients usually must reconnect and perform the handshake again.

## 15. Limitations with Raw Spring WebSocketHandler

Spring Framework provides lower-level APIs such as `WebSocketHandler` to handle frames directly without using a STOMP message broker. The handshake can still use the HTTP session and `Principal` via standard Spring WebSocket mechanisms.

However, `AbstractSessionWebSocketMessageBrokerConfigurer` is the integration class for message broker/STOMP setups. If you only register a raw `WebSocketHandler`, do not assume inbound interceptors and the registry listener are configured automatically as with the STOMP configurer.

If a raw handler is required, the application must design the corresponding hooks:
- Retrieve the HTTP session during the handshake using an appropriate interceptor.
- Store the link between the session ID and the WebSocket connection.
- Update `lastAccessedTime` when receiving inbound frames per policy.
- Listen for session destruction events and close associated sockets.
- Clean up the connection map when the socket closes or the session is destroyed.
- Test reconnects, timeouts, logout, and races when the session expires.

Do not directly copy Spring Session's internal implementations without understanding version contracts. You can use the public extension points of Spring WebSocket and Spring Session to build a suitable adapter.

## 16. JSR-356 and Other WebSocket APIs Are Not Automatically Integrated

JSR-356 is the standard Java WebSocket API, commonly used via `@ServerEndpoint` or container endpoints. Spring Session WebSocket integration does not support this API directly because it lacks a mechanism to intercept inbound messages in the way Spring WebSocket integration requires.

Cases that should be considered outside the scope of automatic integration:
- Direct JSR-356 endpoints.
- Raw socket handlers not using the STOMP broker configurer.
- RSocket.
- SSE (Server-Sent Events).
- Standalone WebSocket client/server libraries such as Netty or container-specific APIs.
- Custom message transports that do not pass through the Spring Messaging inbound channel.

That does not mean these technologies cannot be used alongside Spring Session at the application level. They can share the same login system or read the session during the HTTP handshake with a proper adapter. However, updating idle time, closing connections on session destruction, and mapping session IDs to connections must be implemented separately.

For SSE, each connection is a streaming HTTP response rather than a WebSocket. Updating the session depends on the request lifecycle and how the server holds the response; do not mechanically apply `SessionRepositoryMessageInterceptor` to SSE.

## 17. When to Use STOMP vs. Other APIs?

| Need | Suitable approach |
|---|---|
| Chat, topics, queues, destination-based subscribe and publish | Spring WebSocket + STOMP |
| Need SockJS fallback with messaging abstraction | Spring WebSocket + STOMP + SockJS |
| Custom frame protocol, little need for broker semantics | Raw Spring `WebSocketHandler` with custom session lifecycle integration |
| Existing JSR-356 standard endpoints | Keep JSR-356 and build a separate session/connection adapter if needed |
| Reactive communication following a message stream model | Evaluate RSocket; session integration must be designed separately |
| One-way server push over HTTP | SSE, with session policy following the HTTP lifecycle |

Choose STOMP when you need destination routing, subscriptions, user destinations, a broker, and Spring Security message authorization. Choose a raw handler when the application protocol is highly specialized or requires direct frame control. Transport choice does not change your responsibility for session protection and authorization.

## 18. Managing Reconnects and Session Expiration

When a socket closes due to session termination or a network error, the client may reconnect automatically. Reconnecting must go through a new handshake and be re-authenticated.

A safe flow:
1. The client receives a close frame or connection error.
2. The client attempts to refresh login state via HTTP if policy permits.
3. If the session is still valid, the client opens a new connection.
4. If the session has expired or logged out, the server requires re-login.
5. The client must not resend a principal or role on its own to restore identity.
6. After reconnecting, the client re-subscribes to permitted destinations.

Do not treat reconnects as a session-extension mechanism. If the session has been invalidated, opening a new socket must fail at the handshake or be rejected during authentication. If using retries, apply exponential backoff and jitter to avoid thousands of clients reconnecting simultaneously when a node or broker restarts.

## 19. Testing the Spring Session and WebSocket Lifecycle

An integration test should cover both the HTTP session and the socket:

**Session extended by inbound messages scenario**
1. Log in via HTTP and obtain the session cookie.
2. Open the STOMP WebSocket endpoint using that cookie.
3. Send a message from the client to an application destination.
4. Verify the message is processed.
5. Wait longer than the initial idle period while sending an inbound message before the timeout.
6. Call an authenticated HTTP endpoint and verify the session is still valid.

**Session expiration scenario**
1. Configure a short timeout in a test profile.
2. Open a WebSocket/STOMP connection with an authenticated session.
3. Send no inbound application messages during the timeout window.
4. Wait for the repository to detect expiration and the listener to process it.
5. Verify the WebSocket connection is closed.
6. Send an HTTP request with the old cookie and verify the session can no longer be restored.

**Distinguishing inbound and outbound scenario**
- Send messages only from the server to the client and verify this does not count as session-extending activity.
- Send a message from the client to the server and verify last access is updated.
- Test heartbeats separately from application messages.

**Logout and multi-node scenario**
- Log in and open a socket on node A.
- Invalidate the session via HTTP logout or an administrative action.
- Verify the node holding the socket receives the session destruction event and closes the connection.
- Repeat with node B to test event propagation.
- Verify other sessions belonging to other users are not closed.

Use a STOMP test client or Spring WebSocket test support and a real repository in integration tests. Mocking `SessionRepository` is not sufficient to verify TTL, event publication, and socket closing via listeners.

## 20. Troubleshooting Common Issues

| Symptom | Possible cause | How to check |
|---|---|---|
| Socket stays open while HTTP session expires | Inbound messages do not update last access or endpoint does not use session configurer | Confirm extending `AbstractSessionWebSocketMessageBrokerConfigurer` |
| Messages arrive yet session is not extended | Interceptor does not run on inbound channel or messages bypass Spring Messaging | Check endpoints, channels, and interceptor registration |
| Server sends continuous notifications yet session expires | Outbound messages do not count as user activity | Test inbound and outbound separately |
| HTTP logout occurs yet socket remains open | Session destruction event has not reached node holding socket or listener is not registered | Check `WebSocketRegistryListener` and event propagation |
| One node closes socket, another node does not | Event/session repository or registry is inconsistent across instances | Check event delivery, namespace, and node ownership |
| Reconnect creates duplicate subscriptions | Client does not clean up old subscriptions or handle disconnect | Check lifecycle and reconnect logic |
| Session lives too long despite no user interaction | Client sends application keepalives too frequently | Review idle and absolute lifetime policies |

When investigating, record a masked session identifier, WebSocket session ID, node ID, STOMP destination, and event timestamps. Do not log full cookies or session IDs, credentials, or sensitive message payloads.

## 21. Safe Implementation Workflow

Before deploying Spring Session with WebSocket:

1. Confirm the application uses Servlet `HttpSession` and a Spring WebSocket message broker.
2. Configure the Spring Session repository first, then enable `@EnableWebSocketMessageBroker`.
3. Extend `AbstractSessionWebSocketMessageBrokerConfigurer<Session>` and implement `configureStompEndpoints`.
4. Configure the message broker, endpoints, allowed origins, and SockJS fallback if needed.
5. Ensure inbound messages are authenticated, authorized, and update the session.
6. Verify that session destruction events can close sockets on the node holding the connection.
7. Distinguish idle timeout, absolute lifetime, transport timeout, and heartbeats.
8. Do not assume raw JSR-356 or other socket APIs are automatically integrated.
9. Test logout, expiration, reconnects, multiple instances, and event propagation.
10. Monitor open socket counts, session timeouts, event delays, and connection-closing errors.

Spring Session WebSocket support is designed for Spring WebSocket with a STOMP message broker. `AbstractSessionWebSocketMessageBrokerConfigurer` connects the session with the handshake, inbound channel, and WebSocket lifecycle: messages from the client update last access, while session destruction can close associated sockets. This integration does not apply directly to JSR-356 or all other WebSocket APIs. With raw handlers, RSocket, SSE, or custom transports, the application must design its own mechanisms for updating sessions, authorization, and closing connections according to the session lifecycle.


