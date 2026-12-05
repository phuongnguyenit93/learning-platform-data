# AbstractSessionWebSocketMessageBrokerConfigurer and Integration Configuration

WebSocket creates a long-lived bidirectional connection between the browser and the server. In a Spring application, users typically log in over HTTP first and then open a WebSocket to chat, receive notifications, or stream live data updates. If the application uses Spring Session, the HTTP session may be stored in Redis or JDBC with an inactivity timeout. When the WebSocket continues transmitting data without new HTTP requests, the session risks expiring even while the user is actively interacting.

Spring Session provides `AbstractSessionWebSocketMessageBrokerConfigurer` to bridge the `HttpSession` lifecycle with Spring's STOMP WebSocket. This configuration class automatically registers the required interceptors and listeners so that client WebSocket messages update the session's last-accessed time, while open WebSockets are closed when the Spring Session ends. As a result, the session and WebSocket connections stay synchronized in applications using a Spring WebSocket message broker.

## 1. Why Does WebSocket Need Integration with Spring Session?

Standard HTTP has separate requests and responses. When a request completes, Spring Session can update the last-accessed time. WebSocket differs in that client and server hold an open connection to exchange many messages without creating a new HTTP request for each message.

Consider a chat application:

1. The user logs in over HTTP and receives a cookie containing the session ID.
2. The browser opens a WebSocket connection and sends the session cookie during the handshake.
3. The user sends and receives messages over STOMP.
4. If only WebSocket traffic occurs, there are no new HTTP requests to refresh the `HttpSession` last-accessed time.
5. The session can expire due to the idle timeout while the WebSocket remains open.

If the session expires yet the socket stays open, the connection may persist with an authentication state that is no longer valid. Conversely, if the socket is closed at the wrong time, the user could lose their conversation while actively participating.

Spring Session integration solves two problems:

- **Extending the session based on client activity:** matching inbound STOMP messages update the Spring Session's last-accessed time.
- **Closing connections according to the session lifecycle:** when the Spring Session ends, WebSockets associated with that session are closed.

Spring Session WebSocket support works with Spring WebSocket. This integration does not apply directly to raw JSR-356 because JSR-356 does not provide the mechanism Spring needs to intercept inbound WebSocket messages.

## 2. Prerequisites Before Configuration

Before adding WebSocket integration, the following components are required:

| Component | Role |
|---|---|
| Spring WebSocket | Provides Spring's WebSocket and message broker abstractions |
| STOMP message broker support | Maps endpoints, destinations, and processes messages |
| Spring Session HttpSession integration | Replaces the default HttpSession with a session repository |
| SessionRepository | Stores sessions in Redis, JDBC, or an equivalent store |
| Scheduling | Runs background tasks to help clean up connections tied to expired sessions |

Spring Session must be integrated with `HttpSession` first. For example, if using Redis, the application must configure Spring Session Redis and have a working Redis connection. If using JDBC, the JDBC schema and repository must be ready. WebSocket integration adds behavior to already-managed sessions; it does not create a session store on its own in place of Redis/JDBC configuration.

The integration in this lesson targets Servlet applications using a Spring WebSocket message broker and STOMP. It is not a configuration for WebFlux WebSocket handlers or standalone JSR-356 endpoints.

## 3. What Is AbstractSessionWebSocketMessageBrokerConfigurer?

`AbstractSessionWebSocketMessageBrokerConfigurer<S extends Session>` is an abstract configuration class in Spring Session that implements `WebSocketMessageBrokerConfigurer`. The generic parameter `S` is the session type of the Spring Session repository.

Instead of implementing `WebSocketMessageBrokerConfigurer` directly and wiring every interceptor manually, the application extends this class. The superclass sets up the session integration components; the application focuses on STOMP endpoints and the message broker.

Two main changes compared to standard STOMP WebSocket configuration:

1. Extend `AbstractSessionWebSocketMessageBrokerConfigurer<Session>` instead of only implementing `WebSocketMessageBrokerConfigurer`.
2. Register endpoints in `configureStompEndpoints` instead of `registerStompEndpoints`. The superclass provides the final registration method and automatically attaches the Spring Session interceptor to STOMP endpoints.

The `configureStompEndpoints` method is an abstract method that the application must override. Methods like `configureMessageBroker` can still be overridden just like in a standard Spring WebSocket configuration.

## 4. Configuring STOMP WebSocket with Spring Session

The configuration example below registers the `/messages` endpoint, enables SockJS fallback, uses a simple broker for topics/queues, and routes application messages through the `/app` prefix:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.session.Session;
import org.springframework.session.web.socket.config.annotation.AbstractSessionWebSocketMessageBrokerConfigurer;
import org.springframework.web.socket.config.annotation.EnableWebSocketMessageBroker;
import org.springframework.web.socket.config.annotation.MessageBrokerRegistry;
import org.springframework.web.socket.config.annotation.StompEndpointRegistry;

@Configuration
@EnableScheduling
@EnableWebSocketMessageBroker
public class WebSocketConfig
        extends AbstractSessionWebSocketMessageBrokerConfigurer<Session> {

    @Override
    protected void configureStompEndpoints(StompEndpointRegistry registry) {
        registry.addEndpoint("/messages").withSockJS();
    }

    @Override
    public void configureMessageBroker(MessageBrokerRegistry registry) {
        registry.enableSimpleBroker("/queue/", "/topic/");
        registry.setApplicationDestinationPrefixes("/app");
    }
}
~~~

Meaning of the annotations:

- `@Configuration` registers the class as a Spring configuration.
- `@EnableWebSocketMessageBroker` enables Spring WebSocket's message broker support.
- `@EnableScheduling` enables the scheduler for the background task used by WebSocket session integration to clean up connections tied to expired sessions.

`withSockJS()` enables SockJS fallback for environments where native WebSocket is unavailable. If clients and infrastructure only support native WebSocket, SockJS can be omitted and the endpoint registered directly.

## 5. Configuring the Message Broker

`configureMessageBroker` continues to use the standard Spring API:

- `enableSimpleBroker("/queue/", "/topic/")` enables an in-memory simple broker for destinations with the corresponding prefixes.
- `setApplicationDestinationPrefixes("/app")` routes messages sent to `/app` into application-side handlers, typically methods annotated with `@MessageMapping`.

Example handler:

~~~java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.handler.annotation.SendTo;
import org.springframework.stereotype.Controller;

@Controller
public class ChatController {

    @MessageMapping("/chat")
    @SendTo("/topic/messages")
    public ChatMessage send(ChatMessage message) {
        return message;
    }
}

public record ChatMessage(String sender, String content) {
}
~~~

The client sends a STOMP message to `/app/chat`; the handler processes it and the result is sent to `/topic/messages`. Spring Session integration happens around the handshake and inbound channel, so the controller does not need to manually update the last-accessed time.

## 6. Automatically Registered Components

`AbstractSessionWebSocketMessageBrokerConfigurer` combines three core components:

| Component | Attachment point | Role |
|---|---|---|
| `SessionRepositoryMessageInterceptor` | STOMP handshake and inbound channel | Attaches the session ID to WebSocket attributes and updates last-accessed time on matching inbound messages |
| `WebSocketConnectHandlerDecoratorFactory` | WebSocket transport | Emits connection events containing the `WebSocketSession` to map the socket to the Spring Session |
| `WebSocketRegistryListener` | Spring application context | Tracks the relationship between session IDs and WebSocket connections; closes sockets when the session ends |

The configuration class registers these components automatically. In standard setups, there is no need to create additional interceptors or listeners with the same functionality. Adding them again manually can cause duplicate session updates, duplicate listener execution, or hard-to-diagnose behavior.

## 7. How Does SessionRepositoryMessageInterceptor Work?

`SessionRepositoryMessageInterceptor` has two roles: `HandshakeInterceptor` and `ChannelInterceptor`.

### 7.1. During the Handshake

When a client opens a STOMP connection through a WebSocket endpoint, the interceptor is invoked during the handshake. It links the Spring Session ID to the WebSocket session attributes. This information allows subsequent STOMP messages to locate the right session repository record.

An important prerequisite is that the handshake must carry a valid HTTP session. The browser typically sends the session cookie in the handshake request. If the cookie is missing due to mismatched domain, path, `Secure`, `SameSite`, proxy, or origin configuration, the WebSocket may be established without being associated with the intended session.

### 7.2. In the Inbound Channel

The interceptor is added to the inbound channel to process messages from the client. When receiving a STOMP message type configured to match, the interceptor:

1. Reads the session ID attached to the WebSocket attributes.
2. Looks up the corresponding session via `SessionRepository`.
3. Checks whether the session is still valid or has expired.
4. Updates the last-accessed time if the session is still valid.
5. If the session has expired, blocks the message from continuing into the message flow.

In the current API, the default tracked message types include `CONNECT`, `MESSAGE`, `SUBSCRIBE`, and `UNSUBSCRIBE`. You can configure the matching message type set when managing the interceptor manually, but when using the built-in configurer, keep the defaults unless you have specific requirements and have tested them.

### 7.3. Only Client Messages Extend the Session

A common point of confusion: messages sent from the server to the client do not prove the user is active. Therefore, outbound messages such as new notifications, broadcasts, or server pushes do not refresh the idle timeout under this interceptor mechanism.

For example:

- The user sends a chat message: the inbound `MESSAGE` is processed and can update the last-accessed time.
- The user subscribes to a topic: the inbound `SUBSCRIBE` is processed and can update the access time.
- The server pushes a notification to the client: the outbound message is not counted as user activity.
- The client sends nothing for a long period: the session can still expire even though the socket keeps receiving server-pushed data.

This rule prevents an open connection with no client activity from keeping the session alive indefinitely merely because the server keeps pushing data.

## 8. WebSocketConnectHandlerDecoratorFactory and Connection Events

`WebSocketConnectHandlerDecoratorFactory` is added to `WebSocketTransportRegistration`. It wraps the WebSocket handler to publish a special Spring Session event, `SessionConnectEvent`, containing the `WebSocketSession`.

This event provides both the WebSocket connection information and the associated session. Spring Session uses it to register the relationship between the session ID and the WebSocket connection. When the session ends, the system can locate the associated sockets and close them.

If you only have a session repository without a WebSocket mapping, deleting a session in Redis/JDBC does not automatically close an open TCP socket. The decorator and registry integration add the link between these two lifecycles.

The application does not need to emit `SessionConnectEvent` manually in a standard configuration. If you write a custom WebSocket transport decorator or replace how transport is registered, ensure the Spring Session decorator is still applied.

## 9. WebSocketRegistryListener and Closing Connections on Session Termination

`WebSocketRegistryListener` is a Spring bean that listens to connection and session termination events. It maintains a mapping between Spring Session IDs and their corresponding WebSocket connections.

When a session is invalidated, expires, or ends via an event published by the repository, the listener looks up sockets attached to that session and closes them. This is especially important for chat or dashboard applications: a user who has logged out should not continue holding a connection authenticated by an old session.

The lifecycle can be visualized as:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant W as Spring WebSocket/STOMP
    participant I as SessionRepositoryMessageInterceptor
    participant R as Spring Session Repository
    participant L as WebSocketRegistryListener

    B->>W: HTTP handshake with session cookie
    W->>I: HandshakeInterceptor
    I->>R: Resolve session
    I-->>W: Attach session ID to WebSocket attributes
    W-->>L: SessionConnectEvent containing WebSocketSession
    L->>L: Store mapping session ID -> socket
    B->>W: STOMP MESSAGE / SUBSCRIBE
    W->>I: Inbound ChannelInterceptor
    I->>R: Check session and update last access
    R-->>I: Session valid
    I-->>W: Allow message to continue
    Note over R,L: Session invalidated or expired
    R-->>L: Session termination event
    L->>W: Close related WebSocket
    W-->>B: Connection closed
~~~

Closing the socket does not replace permission checks on individual messages. The application must still protect STOMP destinations and check the principal and access rights. Session integration ensures lifecycle alignment; authorization remains the responsibility of Spring Security and application logic.

## 10. Why Is @EnableScheduling Needed?

Expiration notifications from the repository do not always arrive at the exact TTL moment. With Redis, keyspace expiration notifications depend on configuration and event-emission mechanics; notifications can be delayed or missed in some situations.

Spring Session WebSocket support uses a periodic background task to clean up WebSockets attached to expired sessions. The sample configuration enables `@EnableScheduling`. According to the Spring Session guide, this task runs every minute at second 00 to close open connections of expired sessions even if notifications were not delivered promptly.

This means:

- Session TTL still determines when the session expires at the repository level.
- Notifications can help close the socket sooner.
- Scheduled cleanup is a fallback layer to detect and close leftover connections.
- You should not expect the socket to always close at the exact millisecond the session expires.

The guide example uses a one-minute session timeout and shows that a socket may take up to roughly two minutes to close: up to one minute waiting for notification/cleanup plus the background task interval. Actual timing depends on the scheduler, backend, and deployment configuration.

If the application already has its own scheduler, still ensure Spring Session's task is enabled through a supported mechanism. Do not write a second job scanning all sessions without understanding the overhead and how it interacts with the built-in listener.

## 11. Configure Spring Session Before WebSocket

Example with Redis in a Servlet application:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration
@EnableRedisHttpSession
public class SessionConfig {
}
~~~

Only afterward add the WebSocket config extending `AbstractSessionWebSocketMessageBrokerConfigurer`. If using JDBC, configure the JDBC session repository instead of Redis and ensure the schema has been created.

Do not enable two independent session repository configurations simultaneously for the same `HttpSession` without an explicit design. The application needs one consistent session source so the WebSocket handshake, HTTP requests, and logout all reference the same session ID.

In Spring Boot, auto-configuration can be used instead of declaring annotations manually. Check how the application currently enables Spring Session to avoid creating duplicate repositories or filters.

## 12. Configuring STOMP Endpoints, SockJS, and Origins

STOMP endpoints are registered in `configureStompEndpoints`:

~~~java
@Override
protected void configureStompEndpoints(StompEndpointRegistry registry) {
    registry.addEndpoint("/messages").withSockJS();
}
~~~

`withSockJS()` enables SockJS fallback for environments where native WebSocket is unavailable. If clients and infrastructure only support native WebSocket, SockJS can be omitted and the endpoint registered directly.

Items to verify:

- Frontend origins must be explicitly permitted.
- The session cookie must be sent during the handshake per domain/path and appropriate `SameSite` policy.
- Reverse proxies must support HTTP Upgrade and forward WebSocket connections.
- If using HTTPS, proxies and backends must handle scheme/forwarded headers consistently.
- The handshake endpoint must be protected by Spring Security per the authentication policy.

Do not use a wildcard origin as a quick fix for cookie or CORS errors. Specify the real origins and restrict them clearly.

## 13. Combining with Spring Security

Typically, users authenticate over HTTP before opening a WebSocket. The handshake uses the session cookie to bind the connection to the same `HttpSession`. Spring Security can provide the `Principal` to WebSocket message handlers and enforce authorization on the inbound STOMP channel.

Some principles:

- Protect the handshake endpoint according to application requirements.
- Authorize access on destinations such as `/app/chat`, `/topic/room`, and `/user/queue`.
- Do not trust `sender`/`userId` data sent by the client in the message body; obtain the principal from the security context.
- On logout, invalidate `HttpSession` so Spring Session emits the termination event and the listener closes the associated WebSockets.
- With CSRF protection for STOMP `CONNECT`, configure the token according to the Spring Security WebSocket guidance for your project's version.

Closing the socket when the session ends is a lifecycle safeguard. It does not replace authorization for each message send/receive operation, nor does it replace room-level or business-resource permission checks.

## 14. Integration Across Multiple Instances

In a multi-instance system, an HTTP request might hit node A while the WebSocket connection is held on node B. A shared session repository lets both nodes see the same session state, yet each WebSocket connection is still managed on the node holding that socket.

To close connections properly:

- Every node uses the same Spring Session store, namespace, and serializer.
- WebSocket integration configuration is identical across nodes.
- Session destruction events must be published and delivered to the node holding the socket via a backend-supported mechanism.
- Redis keyspace notifications or the corresponding event mechanism must be properly configured if the repository relies on them.
- Scheduled cleanup must be enabled to handle expired sessions when notifications arrive late or not at all.

Do not assume an in-memory Java map on node A automatically sees sockets on node B. `WebSocketRegistryListener` tracks the sockets managed by that node; session termination must be reflected to relevant nodes through Spring Session's event/cleanup mechanisms.

With Redis, check the keyspace notification settings Spring Session needs and the Redis user's Pub/Sub permissions. With JDBC, check event publication and cleanup behavior in your repository version; do not assume a relational database automatically emits events like Redis.

## 15. When Should You Use This Integration Configuration?

| Case | Approach |
|---|---|
| Spring STOMP message broker where HTTP session must be extended by inbound messages | Use `AbstractSessionWebSocketMessageBrokerConfigurer` |
| Spring STOMP needing socket closure when `HttpSession` ends | Use the built-in configurer and scheduling |
| Native WebSocket without a STOMP broker | Evaluate the Spring WebSocket handler API and register corresponding components manually; this STOMP configurer is not a direct extension point |
| Raw JSR-356 endpoints | Not automatically integrated via this mechanism |
| WebFlux WebSocket | Use the appropriate reactive web stack; do not mechanically apply this Servlet/STOMP configurer |
| HTTP polling only | WebSocket session integration is not needed |

Choosing the right stack from the start prevents trying to attach `HttpSession` to a WebSocket API that does not provide the required hooks.

## 16. Testing WebSocket and Session Integration

Do not only test a successful handshake. You need to prove both session extension and socket closure when the session ends.

| Scenario | How to test | Expected result |
|---|---|---|
| Handshake with session | Log in over HTTP, open STOMP with the same cookie | Connection is bound to the authenticated session |
| Inbound message extends session | Send `MESSAGE`/`SUBSCRIBE` before idle timeout | Last-accessed time is updated |
| Receiving server push only | Send no inbound messages, only receive outbound | Do not assume session is extended |
| Session expiration | Let session exceed idle timeout | Subsequent messages are blocked and socket is closed by event/cleanup |
| Logout | Invalidate `HttpSession` while socket is open | Associated WebSocket is closed |
| Multiple sockets per session | Open multiple connections from the same session | When the session ends, all associated connections are closed |
| Missing or wrong cookie | Omit cookie in handshake | Not mistakenly bound to an authenticated session |
| Invalid origin | Send handshake from a disallowed origin | Handshake is rejected |
| Delayed Redis notification | Simulate delayed event delivery | Scheduled cleanup still closes the expired connection |
| Multi-instance | HTTP/login on A, WebSocket on B | Session is shared and termination events reach the socket |

### 16.1. Testing with Short Timeouts

In tests, you can set a short session timeout, such as one minute, to observe expiration behavior. Do not use a short timeout in production merely for testing convenience.

A testing procedure:

1. Log in and obtain the session cookie.
2. Open the WebSocket/STOMP endpoint with that cookie.
3. Send messages from the client at intervals shorter than the idle timeout and confirm the connection stays active.
4. Stop sending inbound messages, letting the server send outbound messages if any.
5. Wait for the session to expire and for the cleanup cycle to run.
6. Verify the WebSocket closes and the next HTTP request requires re-authentication.

Tests must account for scheduler and backend notification delays; do not assert that the socket is guaranteed to close at the exact moment TTL reaches 0.

## 17. Common Errors and How to Diagnose Them

| Symptom | Possible cause | Resolution |
|---|---|---|
| WebSocket works yet session still expires during chat | Interceptor is not attached or client only receives outbound messages | Extend the built-in configurer and inspect inbound STOMP traffic |
| Socket is not closed after logout | Session event does not reach listener, listener was not created, or socket was not mapped | Check `WebSocketRegistryListener`, the decorator, and repository events |
| STOMP endpoint is not registered | Overrode `registerStompEndpoints` by mistake instead of `configureStompEndpoints` | Override `configureStompEndpoints` |
| No background cleanup task runs | Missing `@EnableScheduling` or scheduler is inactive | Enable scheduling and check scheduler logs |
| Handshake does not carry session | Cookie is not sent or domain/path/SameSite is wrong | Inspect the handshake request and cookie policy |
| Socket stays alive after session expires | Redis notifications disabled or cleanup has not run | Check keyspace events, scheduling, and TTL |
| Only one node closes sockets | Session event does not propagate to the node holding the connection | Check event propagation and multi-instance architecture |
| Listener/interceptor runs twice | Manually registered duplicate interceptors/listeners alongside the configurer | Remove duplicate registrations and use one integration path |
| JSR-356 does not extend session | API does not let Spring intercept inbound messages this way | Use Spring WebSocket support or build a custom integration |
| Server push keeps session alive forever | Outbound messages mistaken for client activity | Count only inbound activity per idle timeout policy |

## 18. Implementation Guidelines

- Integrate Spring Session with `HttpSession` before configuring WebSocket.
- Use a Spring WebSocket STOMP message broker if you intend to use `AbstractSessionWebSocketMessageBrokerConfigurer`.
- Extend `AbstractSessionWebSocketMessageBrokerConfigurer` and override `configureStompEndpoints`.
- Keep `configureMessageBroker` aligned with your application's broker configuration.
- Enable `@EnableScheduling` so the background task cleaning up WebSockets for expired sessions runs.
- Let `SessionRepositoryMessageInterceptor` handle the handshake and inbound channel; avoid duplicate registration.
- Understand that only matching inbound messages update last-accessed time; outbound messages do not prove the client is still active.
- Let `WebSocketRegistryListener` track the session/socket mapping and close connections when the session ends.
- Keep session stores, event configurations, and WebSocket setups consistent across nodes.
- Protect origins, handshakes, cookies, and STOMP destinations with appropriate security rules.
- Test logout, expiration, event delays, multiple sockets, and multiple instances.

`AbstractSessionWebSocketMessageBrokerConfigurer` connects the Spring Session lifecycle with STOMP WebSocket by automatically attaching the interceptor, transport decorator, and registry listener. Inbound messages from the client can extend the idle timeout; when the session ends, associated sockets are closed via events and the fallback cleanup task. When the `HttpSession` repository, scheduler, cookies, and WebSocket message broker are configured consistently, the application can maintain real-time connections while still honoring session timeouts and authentication state.
