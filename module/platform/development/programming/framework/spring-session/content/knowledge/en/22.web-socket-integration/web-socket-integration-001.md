# Divergent Lifecycles of HttpSession and WebSocket Connections

In a Spring application, `HttpSession` and a WebSocket connection have two different lifecycles. `HttpSession` is managed based on inactivity time and can expire when the user does not send HTTP requests. Once the handshake succeeds, a WebSocket is a long-lived bidirectional connection; the client does not resend the session cookie on each frame. As a result, a user may be actively chatting or receiving updates over WebSocket while `HttpSession` is not being refreshed and is about to expire.

Spring Session integrates with Spring WebSocket to bridge these two lifecycles. When using a Spring WebSocket STOMP message broker, `AbstractSessionWebSocketMessageBrokerConfigurer` automatically configures the required components: recording the relationship between the Spring Session and the WebSocket connection, updating the last-accessed time when messages are received from the client, and closing WebSocket connections when the Spring Session is terminated. Consequently, the session stays alive based on actual user interaction, and the socket does not continue to exist as an authenticated connection after the session is deleted or expires.

## 1. Two Lifecycles That Do Not Sync Automatically

`HttpSession` has a lifecycle managed by the Servlet container or Spring Session. A session has a creation time, a last-accessed time, a maximum inactive interval, and an existence state in the repository. When no activity is recorded for long enough, the session expires or is invalidated.

A WebSocket begins with an HTTP handshake. After the server returns the protocol upgrade status, the connection switches to WebSocket and both sides exchange frames over that connection. These frames are not new HTTP requests, so they do not automatically pass through `SessionRepositoryFilter` like a regular Servlet request.

| Characteristic | HttpSession | WebSocket connection |
|---|---|---|
| Initialization | When the application creates or accesses the session | After a successful HTTP handshake |
| Identifier | Session ID in cookie/header | WebSocket session ID managed by the endpoint/container |
| Activity | HTTP requests recorded as accessing the session | Frames/messages on the open connection |
| Expiration | By inactivity timeout or invalidation | By close frame, transport error, timeout, or server-initiated close |
| Cookie | Sent by the client per cookie policy on HTTP requests | Typically sent only during the handshake, not resent on each frame |
| State storage | Repository such as Redis/JDBC | Connection and attributes are usually tied to the instance holding the socket |

Without integration, a WebSocket may remain open while the server-side session has already expired. Conversely, if each incoming message is treated as user activity and refreshes the session, the session can stay alive while the user is genuinely using the application.

## 2. The Handshake Is the Initial Link Point

For browser clients using cookies, the handshake request to the WebSocket endpoint can carry the current session cookie. Spring Session restores `HttpSession` before Spring WebSocket processes the handshake. Spring Security can also determine the request's `Principal` from the `SecurityContext` in the session.

In Spring Framework, `HttpSessionHandshakeInterceptor` can copy some or all HTTP session attributes into the handshake attributes so the handler can read them via `WebSocketSession.getAttributes()`. The interceptor can also copy the HTTP session ID under the `HTTP_SESSION_ID_ATTR_NAME` key.

Example of registering the interceptor for a raw Spring Framework WebSocket handler:

```java
@Configuration
@EnableWebSocket
public class RawWebSocketConfiguration implements WebSocketConfigurer {

    @Override
    public void registerWebSocketHandlers(WebSocketHandlerRegistry registry) {
        registry.addHandler(new ChatWebSocketHandler(), "/chat")
                .addInterceptors(new HttpSessionHandshakeInterceptor());
    }
}
```

The attributes are copied at handshake time. This is a snapshot copy into the WebSocket session attributes, not a two-way synchronized map with `HttpSession`. If the application modifies an HTTP session attribute after the handshake, the copy in the WebSocket session does not change automatically.

Do not mechanically copy all session attributes. Only copy the values genuinely needed by the handler; avoid putting credentials, tokens, personal data, or large objects into the connection's attributes area. With Spring Session STOMP integration, `SessionRepositoryMessageInterceptor` serves the specific purpose of attaching the Spring Session ID to WebSocket properties to update and check the session lifecycle.

## 3. Spring Session Needs to Know Which Messages Represent Activity

An open WebSocket connection does not necessarily mean the user is active. The server may send notifications or heartbeats to the client without the user performing any action. If all outbound data refreshed the inactivity timeout, an abandoned tab that still receives heartbeats could keep the session alive indefinitely.

With STOMP, `SessionRepositoryMessageInterceptor` is registered as a `ChannelInterceptor` on the inbound channel. By default, the interceptor tracks the following message types:

- `CONNECT`: the client starts a STOMP session.
- `MESSAGE`: the client sends a message to the application.
- `SUBSCRIBE`: the client subscribes to receive data from a destination.
- `UNSUBSCRIBE`: the client unsubscribes from a destination.

When a matching message is received, the interceptor reads the Spring Session ID attached during the handshake, looks up the session in the repository, and updates `lastAccessedTime`. If the session has expired, the message is not allowed to proceed further into the processing flow.

Messages sent from the server to the client do not refresh the session under this mechanism. This accurately reflects the meaning of an inactivity timeout: only activity from the user counts as session activity.

## 4. Automatic Integration for a STOMP Message Broker

In a Spring WebSocket application using STOMP, Spring Session provides `AbstractSessionWebSocketMessageBrokerConfigurer`. Instead of only implementing `WebSocketMessageBrokerConfigurer`, the configuration extends this class and overrides `configureStompEndpoints`.

```java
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
```

`Session` in the generic type is the `org.springframework.session.Session` interface. The configuration above illustrates the `/messages` STOMP endpoint, a simple broker for `/queue/` and `/topic/`, and the `/app` prefix for messages sent to application handlers.

`AbstractSessionWebSocketMessageBrokerConfigurer` performs the following tasks:

1. Registers `WebSocketConnectHandlerDecoratorFactory` to publish a `SessionConnectEvent` containing the `WebSocketSession`. This information allows associating the Spring Session ID with the actual WebSocket connection.
2. Adds `SessionRepositoryMessageInterceptor` as a `HandshakeInterceptor` for the STOMP endpoint. The interceptor stores the Spring Session ID in the WebSocket session attributes.
3. Adds the same interceptor as a `ChannelInterceptor` for the inbound channel to update the last-accessed time and block messages if the session has expired.
4. Creates a `WebSocketRegistryListener` bean to maintain the mapping between the Spring Session ID and the WebSocket connections.

When a Spring Session ends, `WebSocketRegistryListener` uses this mapping to close any open WebSocket connections associated with that session.

## 5. Flow from Handshake to Message

```mermaid
sequenceDiagram
    participant C as Browser client
    participant F as SessionRepositoryFilter
    participant H as WebSocket handshake
    participant I as SessionRepositoryMessageInterceptor
    participant M as STOMP inbound channel
    participant R as Spring Session repository
    participant W as WebSocket handler
    C->>F: HTTP handshake with session cookie
    F->>R: Restore HttpSession
    R-->>F: Session is valid
    F->>H: Forward request to endpoint
    H->>I: beforeHandshake
    I->>I: Attach Spring Session ID to WebSocket attributes
    H-->>C: Upgrade succeeded
    C->>M: STOMP CONNECT/MESSAGE/SUBSCRIBE
    M->>I: preSend inbound message
    I->>R: Look up session and update lastAccessTime
    R-->>I: Session is valid
    I->>W: Allow message to proceed
    W-->>C: Process and respond
```

After the handshake, the cookie is not sent again on each STOMP frame. The interceptor relies on the Spring Session ID attached in the WebSocket attributes to look up the session. This is why the interceptor must be registered on both the handshake and the inbound channel.

## 6. Session Expiration or Invalidation Closes the WebSocket

When a user logs out, the application calls `HttpSession.invalidate()` or the Spring Session repository deletes the session. When a session expires, the repository can publish a `SessionExpiredEvent`. Both `SessionDeletedEvent` and `SessionExpiredEvent` are forms of `SessionDestroyedEvent`.

`WebSocketRegistryListener` listens for `SessionDestroyedEvent`. It looks up the WebSocket connections mapped to the Spring Session ID and closes those connections. This handles the case where a session is terminated while the socket is still open.

Overview flow:

```mermaid
flowchart TD
    A[HttpSession invalidated or expired] --> B[SessionDestroyedEvent]
    B --> C[WebSocketRegistryListener]
    C --> D[Find WebSocket connections by Spring Session ID]
    D --> E[Close each WebSocket connection]
    E --> F[Client receives disconnect]
    F --> G[Client re-authenticates before reconnecting]
```

Do not only delete the cookie in the browser. If the server-side session has not been invalidated, a client still holding the old session ID can continue using the session. Logout must terminate the session in the repository; closing the socket is the step that cleans up resources attached to that session.

## 7. Redis Expiration Events Do Not Necessarily Arrive to the Exact Millisecond

With a Redis repository, Spring Session uses keyspace notifications to detect when session-related keys are deleted or expire. `SessionDeletedEvent` and `SessionExpiredEvent` help clean up related resources, including WebSocket connections.

Redis does not guarantee that a keyspace expiration notification is emitted at the exact moment the TTL reaches 0. Spring Session has an additional cleanup mechanism to detect expired sessions and process remaining associated resources. Therefore, a socket may only be closed after some delay compared to the theoretical timeout moment.

If using a secured Redis where the application account lacks `CONFIG` privileges, Spring Session may not be able to automatically enable keyspace notifications. In that case, an administrator must configure Redis appropriately, and the application can use `ConfigureRedisAction.NO_OP` to disable automatic configuration attempts. Do not set `NO_OP` unless you have verified that Redis already has the required notifications configured.

Even if the event arrives late, `SessionRepositoryMessageInterceptor` still checks the session when a matching inbound message is received. If the session has expired, the message is not allowed to proceed. Thus, there are two layers of handling: checking the session on incoming messages and closing the transport when a session destruction event is received.

## 8. Only Client Messages Refresh the Inactivity Timeout

An easily overlooked detail is message direction. Spring Session updates `lastAccessedTime` when receiving inbound STOMP messages matching the configured types. Outbound messages from the server do not indicate user interaction, so they do not refresh the session.

Examples:

| Scenario | Refreshes HttpSession? | Explanation |
|---|---|---|
| Client sends STOMP `MESSAGE` | Yes | The user sends an action/data to the server |
| Client sends `SUBSCRIBE` | Yes | The client starts monitoring a destination |
| Client sends `UNSUBSCRIBE` | Yes | The client changes a subscription |
| Client sends `CONNECT` | Yes | The client starts a STOMP session |
| Server sends a notification to the client | No | This is server-side activity |
| Server sends an outbound heartbeat | No | Does not prove the user is active |
| Socket is merely open with no inbound messages | No | An existing connection does not mean the session is being accessed |

If the application has clients sending STOMP heartbeats, determine the message types and matching policy. Do not continuously generate dummy messages just to keep the session alive unless business requirements demand it; doing so defeats the purpose of the inactivity timeout and increases repository load.

## 9. Sessions and WebSockets Have Separate Identifiers

A handshake request may carry `JSESSIONID` or another session cookie configured by Spring Session. The WebSocket container creates a separate WebSocket session ID for the connection. These two IDs are not interchangeable:

- The Spring Session ID is used to restore `HttpSession` from Redis/JDBC.
- The WebSocket session ID is used to manage an open transport connection.
- The STOMP session ID is the STOMP protocol session identifier in message headers.

`WebSocketRegistryListener` needs to associate the Spring Session ID with the corresponding WebSocket session. Do not use the STOMP session ID or the WebSocket session ID as the key to read `HttpSession` from the repository.

A single user may open multiple tabs or multiple WebSocket connections sharing one `HttpSession`. When the session is terminated, every connection linked to that session in the registry should be closed. Conversely, a user may log in across two browser profiles with two different Spring Session IDs; terminating one session does not by default close connections tied to the remaining session.

## 10. Handshake Attributes Are Not a Live Copy of the Session

`HttpSessionHandshakeInterceptor` can copy HTTP session attributes into WebSocket session attributes, but the data is copied at handshake time. If the application modifies `HttpSession` afterward, the WebSocket attributes do not update automatically.

Therefore:

- Do not use a role copied at handshake time as a permanent authorization source if that role can be revoked while the socket is open.
- Do not store a large mutable object in handshake attributes expecting it to always reflect the session repository.
- For sensitive operations, check the current state/authority or terminate the socket when the session is revoked.
- Only copy the attributes needed by the handler and avoid copying secret data.

Spring Security can resolve the `Principal` at the handshake and apply authorization to messages. However, when a user's permissions change, the application needs a policy to update or revoke open connections. Keeping a socket open does not automatically refresh the `Authentication` created at handshake time.

## 11. Protecting STOMP Messages After the Handshake

A successful handshake only proves that the initial request was accepted. The application still needs to protect destinations and message types according to user permissions. Do not assume every message after the handshake is valid simply because the socket was opened by an authenticated principal.

With Spring Security message authorization, configure permissions for destinations such as `/app/**`, `/topic/**`, and `/queue/**` according to the application's policy. For example, a user should only be allowed to send messages to permitted application handlers and only subscribe to their own queues/topics. Do not accept a username or recipient ID from a payload and send private data without checking permissions.

When a session is invalidated, `WebSocketRegistryListener` closes the connection upon receiving the event. However, a message already placed into a channel or an in-flight request may have started before invalidation. For particularly sensitive operations, check permissions and account status at the service boundary rather than relying solely on the socket still being open.

## 12. Spring WebSocket Integration Differs from Direct JSR-356

Spring Session WebSocket integration relies on Spring WebSocket's ability to intercept handshakes and incoming messages. This integration does not work when the application uses JSR-356 directly and bypasses Spring WebSocket, because JSR-356 does not provide a mechanism to intercept incoming WebSocket messages in the way Spring Session requires.

If the application uses `@EnableWebSocketMessageBroker` and STOMP, `AbstractSessionWebSocketMessageBrokerConfigurer` provides the automatic integration described above. If using Spring's raw `WebSocketHandler`, `HttpSessionHandshakeInterceptor` can copy session attributes and the ID, but the application must design its own mechanism to update the session on messages and close the socket when the session ends. Do not assume that merely adding a handshake interceptor provides the full Spring Session WebSocket integration.

## 13. Multiple Instances and the Location of WebSocket Connections

Redis/JDBC can share `HttpSession` across multiple instances, but a WebSocket connection is a network connection held by a specific instance. If a client performs the handshake with node A, the socket stays on A until disconnect or until node A fails. Another HTTP request may be routed by the load balancer to node B, and B can still read the same session from Redis.

For session destruction to close the socket on node A, node A must receive the session termination event. `WebSocketRegistryListener` holds a map of local sockets; it cannot close a socket living in another process on its own if the event does not reach that node.

With Redis, verify that keyspace notifications and message listeners are configured on every instance so each node holding relevant sockets receives session destruction events. With other repositories, verify whether the implementation publishes and distributes `SessionDestroyedEvent` across nodes. If events are only published locally, an additional pub/sub mechanism or message bus is needed to notify the node holding the socket.

When a node crashes unexpectedly, that node's sockets are also lost; the session may remain in Redis until its TTL expires or it is revoked. The client must reconnect via a new handshake, and the server must re-verify the current session. Sticky sessions do not replace session sharing and event distribution; they only affect which node receives the handshake or request.

## 14. Testing the HttpSession and WebSocket Lifecycle

You should test the following cases with real Spring WebSocket/STOMP and a real Spring Session repository:

| Scenario | How to execute | Expected result |
|---|---|---|
| Handshake with session | Log in via HTTP then open the STOMP endpoint using the session cookie | Principal and Spring Session ID are associated with the WebSocket |
| Copy attributes | Use `HttpSessionHandshakeInterceptor` with a specific list of attributes | WebSocket session receives a snapshot copy at handshake time |
| Inbound message refresh | Send `CONNECT`, `MESSAGE`, or `SUBSCRIBE` before timeout | `lastAccessedTime` is updated and the session remains valid |
| Outbound messages only | Server continuously sends messages while client sends no inbound messages | Does not refresh the inactivity timeout |
| Session expiration | Send no inbound messages past the timeout | Session expires and the socket is closed after the event/cleanup is processed |
| Session invalidation | Trigger logout or invalidate from another HTTP request | `SessionDestroyedEvent` leads to closing the associated socket |
| Message after expiry | Send an inbound STOMP message after the session has expired but before the socket has closed | The interceptor rejects the message and prevents it from proceeding |
| Redis notifications disabled | Disable keyspace notifications in a test environment | Detect incorrect event/cleanup behavior and confirm operational alerts |
| Multiple sockets per session | Open two WebSocket connections with the same cookie | Terminating the session closes both registered connections |
| Multiple instances | Handshake via A, invalidate session via B | The node holding the socket receives the event and closes the connection |
| Node restart | Stop the node holding the socket | Client disconnects and reconnects via a new handshake |
| Direct JSR-356 | Use an endpoint without Spring WebSocket | Do not expect Spring Session interceptors to automatically process messages |

To test inactivity timeout, use a short timeout in a test profile. Record the timestamp of sending the inbound message, `lastAccessedTime`, the session expiration time, and the socket close time. Do not assume Redis expiration events happen at the exact second the TTL reaches 0; allow for configured cleanup delay and verify the designed upper bound on close time.

For multi-instance testing, run two application contexts or two processes pointing to the same test Redis. Handshake on node A, then log out or delete the session via node B. This test verifies that the event is actually delivered to the node owning the socket; mocking `WebSocketRegistryListener` does not prove event distribution.

## 15. Common Pitfalls

| Symptom | Possible cause | What to check |
|---|---|---|
| Chat stays open while HTTP session expires | `SessionRepositoryMessageInterceptor` not registered on the inbound channel | Use the Spring Session STOMP configurer or register the interceptor properly |
| Session lives forever on an abandoned tab | Client continuously sends dummy inbound heartbeats/messages | Check message types and the activity policy |
| Server sends notifications yet session still expires | Outbound messages do not refresh last access | This is expected behavior; only inbound activity refreshes it |
| HTTP logout occurs but socket does not close immediately | Event has not arrived, cleanup/Redis notification is delayed, or listener lacks mapping | Check `SessionDestroyedEvent`, keyspace notifications, and `WebSocketRegistryListener` |
| Socket on node A does not close on logout at B | Event is not distributed to instance A | Check listeners on each node or add pub/sub |
| Messages still processed after session expires | Inbound interceptor not registered or message type not in matching set | Check handshake/channel interceptors and matching configuration |
| WebSocket handler does not see session attributes | Handshake interceptor not registered or reading wrong key | Check `HttpSessionHandshakeInterceptor` and `WebSocketSession.getAttributes()` |
| WebSocket attributes do not change after HTTP update | Handshake attributes are only a snapshot copy | Re-read required data from an authoritative source or send an explicit update |
| Integration does not work with JSR-356 | Bypassing Spring WebSocket interception | Use Spring WebSocket or implement a custom lifecycle bridge |
| Some sockets for a user stay alive | Registry only linked some connections or events are missing | Test multiple connections for the same Spring Session ID |

When investigating, record the Spring Session version, WebSocket/STOMP configuration, repository type, Redis keyspace notification setting, instance holding the socket, timestamp of the last inbound message, and event status. Do not log cookies or plaintext session IDs.

## 16. Implementation Guidelines

- Treat `HttpSession` and WebSocket connections as two resources with distinct lifecycles; design an explicit linking mechanism.
- Ensure Spring Session HTTP session integration works before integrating WebSocket.
- With STOMP, prefer `AbstractSessionWebSocketMessageBrokerConfigurer` to register the handshake interceptor, inbound channel interceptor, connection decorator, and registry listener.
- Understand that only matching inbound messages update `lastAccessedTime`; outbound messages do not keep the session alive.
- Use `WebSocketRegistryListener` to close sockets when `SessionDestroyedEvent` is received.
- Configure and monitor Redis keyspace notifications or the corresponding event mechanism of your repository.
- In a multi-instance cluster, ensure session termination events reach the node holding the WebSocket connection.
- Do not treat handshake attributes as a live copy of `HttpSession`.
- Secure STOMP destinations and check permissions at the service boundary for sensitive operations.
- Do not rely on this integration if using JSR-356 directly while bypassing Spring WebSocket.
- Test timeouts, logout, inbound activity, multiple sockets on one session, multiple instances, and node restarts.
- Do not log session IDs, cookies, tokens, or sensitive attributes.

Spring Session synchronizes behavior between the `HttpSession` inactivity timeout and WebSocket activity. Inbound STOMP messages refresh the last-accessed time; when a session is deleted or expires, events together with `WebSocketRegistryListener` close the associated sockets. In a multi-instance cluster, a shared repository is not enough: session termination events must reach the instance holding the connection. When handshakes, message interceptors, event listeners, and security policies are configured consistently, the application avoids both disconnecting chat while the user is active and keeping sockets open after authentication has been invalidated.

## References

- [Spring Session – WebSocket Integration](https://docs.spring.io/spring-session/reference/web-socket.html)
- [Spring Session – WebSocket Guide](https://docs.spring.io/spring-session/reference/guides/boot-websocket.html)
- [SessionRepositoryMessageInterceptor API](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/web/socket/server/SessionRepositoryMessageInterceptor.html)
- [WebSocketRegistryListener API](https://docs.spring.io/spring-session/docs/current/api/org/springframework/session/web/socket/handler/WebSocketRegistryListener.html)
- [Spring Framework – HttpSessionHandshakeInterceptor API](https://docs.spring.io/spring-framework/docs/5.3.10/javadoc-api/org/springframework/web/socket/server/support/HttpSessionHandshakeInterceptor.html)
