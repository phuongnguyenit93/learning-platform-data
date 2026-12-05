# SessionRepositoryMessageInterceptor and Updating Activity on Incoming Messages

WebSocket creates a long-lived bidirectional connection after the HTTP handshake. Meanwhile, Spring Session manages the `HttpSession` lifetime based on session activity. If a user is chatting over WebSocket without sending new HTTP requests, the session can expire even though the WebSocket connection is still active.

Spring Session bridges this gap using `SessionRepositoryMessageInterceptor`. The interceptor attaches the HTTP session's ID to the WebSocket session attributes when the handshake occurs. Later, when matching STOMP messages arrive on the inbound message channel, the interceptor loads the session from `SessionRepository`, checks that it has not expired, and updates `lastAccessedTime`. If the session has already expired, the message is not allowed to proceed.

This is a mechanism for synchronizing WebSocket activity with the session lifecycle. It does not replace authentication, message authorization, CSRF validation, or WebSocket connection management. The application still needs appropriate Spring Security configuration and lifecycle policies.

## 1. Why Does WebSocket Need to Update HttpSession Activity?

In a standard web application, each HTTP request passes through Spring Session and can update the `HttpSession`'s last-accessed time. The repository uses this timestamp together with `maxInactiveInterval` to determine whether the session is still valid or has expired.

WebSocket has a different lifecycle:

1. The browser sends an HTTP request to perform the handshake.
2. The server validates the handshake and upgrades the connection to WebSocket.
3. After the handshake, client and server exchange frames over the long-lived connection.
4. STOMP messages are routed through Spring's message channels.
5. No new HTTP request needs to be sent for each application message.

If relying solely on HTTP requests, the session access time may not be updated while the user sends and receives many WebSocket messages. The session repository may consider the session inactive and expire it, even though the user is actively chatting or interacting in real time.

Consider an application with an email page and a chat window. The user opens the page over HTTP and then chats continuously over WebSocket. If only the handshake counts as activity, after a period with no HTTP requests, `HttpSession` can expire. At that point, authentication state and session attributes are no longer maintained as intended.

`SessionRepositoryMessageInterceptor` allows matching inbound messages to count as session activity. This keeps timeouts reflective of the user's WebSocket activity as well.

## 2. What Does SessionRepositoryMessageInterceptor Do?

`SessionRepositoryMessageInterceptor` resides in the `org.springframework.session.web.socket.server` package. It implements two interfaces:

- `HandshakeInterceptor`: runs around the HTTP handshake to associate the Spring Session ID with WebSocket session attributes.
- `ChannelInterceptor`: intercepts messages passing through the inbound message channel to check and update the session.

These two roles complement each other:

| Phase | Role of interceptor | Result |
|---|---|---|
| HTTP handshake | Reads the session ID and attaches it to WebSocket session attributes | Makes it possible to look up the Spring Session when messages arrive |
| Inbound STOMP message | Reads the session ID from attributes, loads session from repository | Verifies the session exists and has not expired |
| Activity update | Updates `lastAccessedTime` and saves the session | WebSocket activity counts toward access time |
| Expired session | Prevents the message from continuing through the channel | Handlers do not process messages using an expired session |

The interceptor does not store message payloads in `HttpSession`. Nor does it automatically re-authenticate the user or decide which destinations a user may send to. Its primary responsibility is keeping Spring Session's `lastAccessedTime` aligned with incoming message activity.

## 3. Linking the HTTP Session to the WebSocket Session at Handshake

A WebSocket handshake starts with an HTTP request. If the user is already logged in with Spring Security and the browser sends the session ID cookie, Spring Session can restore `HttpSession` while processing the handshake.

`SessionRepositoryMessageInterceptor` is registered as a `HandshakeInterceptor`. When the handshake succeeds, it associates the Spring Session ID with the WebSocket session attributes. This attribute is retained for the lifetime of the WebSocket connection and used later when inbound messages arrive.

Overview flow:

    Browser
       |
       | HTTP handshake + SESSION cookie
       v
    Spring Session filter
       |
       v
    Spring Security / WebSocket handshake
       |
       v
    SessionRepositoryMessageInterceptor
       |
       | Attach Spring Session ID to WebSocket attributes
       v
    WebSocket connection established
       |
       v
    Inbound STOMP message
       |
       | Read session ID from WebSocket attributes
       v
    SessionRepository

The key point is that the interceptor stores the session ID as a link. It does not need to copy the entire `HttpSession` into WebSocket attributes. When a message arrives, the repository is used to load the latest state by that ID.

If the handshake has no corresponding `HttpSession`—for instance, the client did not send a cookie or the endpoint does not require a session—the interceptor has no linked session to update. If the endpoint requires login, ensure authentication is performed before or during the handshake per Spring Security configuration.

## 4. Updating lastAccessedTime When Messages Arrive

After the handshake, a WebSocket connection can stay open for hours. When the client sends a STOMP message, Spring routes the message through the inbound channel. `SessionRepositoryMessageInterceptor` acts as a `ChannelInterceptor` and checks whether the message type belongs to the tracked set.

By default, the tracked `SimpMessageType` values include:

- `CONNECT`
- `MESSAGE`
- `SUBSCRIBE`
- `UNSUBSCRIBE`

For a matching message, the interceptor retrieves the session ID stored in the WebSocket session attributes, looks up the session in `SessionRepository`, checks expiration, and updates `lastAccessedTime`. If the session is valid, the interceptor saves the change and lets the message continue. If the session has expired or no longer exists, the message is blocked.

Processing flow:

    Client sends STOMP message
             |
             v
    Inbound message channel
             |
             v
    SessionRepositoryMessageInterceptor
             |
             | Is message type tracked?
             v
       Find Spring Session
             |
       +-----+------+
       |            |
     Valid      Expired / missing
       |            |
       v            v
     Update       Block message
     lastAccessedTime
       |
       v
     Save session
       |
       v
     Message continues to handler

As a result, incoming message activity can extend the `HttpSession` inactivity period according to the configured `maxInactiveInterval`. The interceptor does not alter `maxInactiveInterval` to a new value; it updates the last-accessed timestamp so the repository computes expiration based on the current policy.

## 5. Configuring WebSocket the Spring Session Supported Way

For a Spring WebSocket application using STOMP, the simplest approach is extending `AbstractSessionWebSocketMessageBrokerConfigurer`. This configuration integrates the required Spring Session components into the WebSocket message broker.

Example:

~~~java
@Configuration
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
~~~

In this configuration:

- `@EnableWebSocketMessageBroker` enables the STOMP-capable message broker.
- `configureStompEndpoints` registers the WebSocket endpoint for clients to connect to.
- `enableSimpleBroker` configures the destinations handled by the broker.
- `setApplicationDestinationPrefixes` defines the prefix for messages routed to application handlers.
- `AbstractSessionWebSocketMessageBrokerConfigurer` connects the WebSocket lifecycle to Spring Session.

The configuration above assumes the application already has Spring Session's `HttpSession` integration working. For example, it may use a Redis or JDBC repository in a Servlet application. Do not enable WebSocket support instead of a session repository; the two parts must be configured together.

Some versions or applications may use SockJS fallback:

~~~java
@Override
protected void configureStompEndpoints(StompEndpointRegistry registry) {
    registry.addEndpoint("/messages").withSockJS();
}
~~~

Whether using raw WebSocket or SockJS, test the actual path of messages and session cookies in your deployment environment.

## 6. Components Registered Behind the Integrated Configuration

`AbstractSessionWebSocketMessageBrokerConfigurer` performs several steps beyond adding a single interceptor.

| Component | Effect |
|---|---|
| `SessionRepositoryMessageInterceptor` as `HandshakeInterceptor` | Associates the Spring Session ID with WebSocket session attributes |
| `SessionRepositoryMessageInterceptor` as `ChannelInterceptor` | Updates `lastAccessedTime` when matching inbound messages are received |
| `WebSocketConnectHandlerDecoratorFactory` | Emits `SessionConnectEvent` containing the `WebSocketSession` |
| `WebSocketRegistryListener` | Tracks the relationship between Spring Session IDs and WebSocket connections |
| Connection-closing mechanism | Closes WebSocket connections when the Spring Session terminates via handled events |

`WebSocketRegistryListener` and the decorator factory are complementary components for the connection lifecycle. They solve the problem of a session ending while its WebSocket connection remains open.

`SessionRepositoryMessageInterceptor` focuses on updating activity and blocking messages if the session expires. The listener and registry handle tracking and closing connections. Do not conflate the two responsibilities: updating `lastAccessedTime` does not imply immediate socket closure.

## 7. Manual Interceptor Registration When Customization Is Needed

If you do not use `AbstractSessionWebSocketMessageBrokerConfigurer`, the application can instantiate `SessionRepositoryMessageInterceptor` with a specific repository and register the same instance in two places:

1. As a `HandshakeInterceptor` on the STOMP endpoint.
2. As a `ChannelInterceptor` on the inbound channel.

Conceptual configuration pattern:

~~~java
SessionRepositoryMessageInterceptor<MySession> interceptor =
        new SessionRepositoryMessageInterceptor<>(sessionRepository);

registry.addEndpoint("/messages")
        .addInterceptors(interceptor);

@Override
public void configureClientInboundChannel(ChannelRegistration registration) {
    registration.interceptors(interceptor);
}
~~~

In the example, `MySession` represents the concrete `Session` type used by your application's repository; `sessionRepository` must have the corresponding type `SessionRepository<MySession>`. When using Redis or JDBC, use the actual `Session` type provided by that implementation.

Registering the interceptor only on the inbound channel without registering it at the handshake leaves it without the linked session ID. Conversely, registering it only at the handshake may store the session ID in WebSocket attributes without an interceptor processing messages to update `lastAccessedTime`.

If using Spring Session's integrated configurer, do not manually register the interceptor again. Registering it twice can cause the same message to be processed multiple times, generating unnecessary queries and updates.

## 8. Customizing Which Message Types Count as Activity

`SessionRepositoryMessageInterceptor` provides `setMatchingMessageTypes(Set<SimpMessageType>)` to change which STOMP message types are tracked. The defaults are `CONNECT`, `MESSAGE`, `SUBSCRIBE`, and `UNSUBSCRIBE`.

Customization may be needed when an application has special activity requirements:

- Counting only messages that represent user interaction.
- Adding a message type if the application flow needs to track it.
- Excluding a message type that should not refresh the session under product policy.

Example configuring the set of message types on a manually registered interceptor:

~~~java
interceptor.setMatchingMessageTypes(EnumSet.of(
        SimpMessageType.CONNECT,
        SimpMessageType.MESSAGE,
        SimpMessageType.SUBSCRIBE,
        SimpMessageType.UNSUBSCRIBE
));
~~~

Do not trim the default set merely to reduce write operations without evaluating the user experience. If only `CONNECT` is tracked, a user continuously sending `MESSAGE` frames can still time out because those messages do not refresh `lastAccessedTime`.

Conversely, if every technical message counts as activity, a client can keep a session alive by sending automated messages even when the user is not genuinely interacting. Define "activity" according to security and product requirements, then select the appropriate message types.

## 9. Inbound Messages vs. Outbound Messages and Heartbeats

`SessionRepositoryMessageInterceptor` is registered on the inbound channel. Therefore, it processes messages arriving from the client to the server matching the configured `SimpMessageType` set.

Distinguish between:

| Activity | Tracked by default interceptor? |
|---|---|
| Client sends STOMP `CONNECT` | Yes |
| Client sends STOMP `MESSAGE` | Yes |
| Client sends `SUBSCRIBE` | Yes |
| Client sends `UNSUBSCRIBE` | Yes |
| Server sends message to client | No, because this is outbound |
| Server sends broadcast on broker | No, not an inbound client message |
| WebSocket transport ping/pong | Should not be assumed to be a STOMP message tracked by the interceptor |
| STOMP heartbeat | Should not be assumed to update the session unless it passes through the inbound message channel under a tracked type |

This distinction is important for real-time applications that primarily push data from server to client. If the server sends continuous notifications while the client sends no matching inbound messages, the session may not be extended by this interceptor.

If the session must reflect user presence, design an application heartbeat or activity message that is authenticated and rate-limited. Do not treat every transport frame as user activity if the implementation does not pass it through the interceptor.

## 10. What Happens When the Session Has Expired?

When an inbound message matches a tracked type, the interceptor looks up the session in the repository. If the session does not exist or has expired, the message is prevented from further processing.

This prevents an old WebSocket connection from continuing to send application commands after its corresponding `HttpSession` has expired. However, blocking the message does not mean every WebSocket connection on every node is guaranteed to close at that exact instant.

Spring Session WebSocket integration also includes `WebSocketRegistryListener` to track connections and close those attached to terminated sessions. When events arrive and whether connections close still depend on the repository, event mechanism, and deployment topology.

Several aspects must be handled in the application:

- The client must detect close/error events and transition to the login screen.
- The server must require re-authentication if the user reconnects.
- Message handlers must not perform side effects before security/interceptors validate the session.
- Sensitive operations must still verify permissions and account status.
- Never allow clients to treat an old STOMP connection as a long-lived credential after the session has been revoked.

If a session expires between two closely spaced messages, the repository and interceptor decide which message remains valid based on the state observed at processing time. For critical business operations, enforce permissions in the service layer and use proper transactions/locking; do not rely on session-update timing as a business synchronization mechanism.

## 11. Relationship with Spring Security and WebSocket Authentication

`SessionRepositoryMessageInterceptor` is not an authentication interceptor. It does not verify username/password, does not create an `Authentication`, and does not decide which destinations a user may `SUBSCRIBE` to.

During the handshake, Spring Security can authenticate the HTTP request based on the session cookie and restore `SecurityContext` from `HttpSession`. The `Principal` is attached to the WebSocket session via Spring WebSocket/Spring Security mechanisms. Afterward, Spring Security messaging support can check permissions for inbound STOMP messages.

Responsibilities should be separated:

| Component | Role |
|---|---|
| Spring Session | Restores and persists `HttpSession` |
| `SessionRepositoryMessageInterceptor` | Attaches session ID to WebSocket attributes, updates activity, blocks messages on expired sessions |
| Spring Security HTTP | Authenticates and protects the HTTP handshake |
| Spring Security messaging | Authorizes inbound STOMP messages by destination/principal |
| `WebSocketRegistryListener` | Tracks and closes connections when the Spring Session ends |

For example, authorization rules for the message channel must be configured separately per your Spring Security version and cannot be replaced by `SessionRepositoryMessageInterceptor`. Restrict destinations, check send permissions, and check subscribe permissions. Never trust a client-supplied destination without authorization.

If session IDs are rotated after login, test the timing of the WebSocket handshake and the session ID stored in WebSocket attributes. An easily controllable approach is allowing WebSocket connections only after authentication completes; when identity or session ID changes, require the client to reconnect per policy.

## 12. Impact on Timeouts and Repository Load

Each tracked inbound message can trigger a session lookup, an update to `lastAccessedTime`, and a session save. For high-message-rate chat, collaboration, or dashboard applications, this adds load to the Redis/JDBC repository.

You should measure:

- Inbound messages per connection per second.
- Session load/save operations generated by the interceptor.
- Repository latency and error rate.
- Rate of sessions expiring while WebSockets are still connected.
- Number of connections closed when sessions end.
- Total WebSocket connections and their distribution across instances.

Do not narrow tracked message types without evaluating session timeouts. If an application receives 100 messages/second, many `lastAccessedTime` updates may occur; yet if updates are too infrequent, sessions can expire while clients are still actively interacting.

You can design an application heartbeat with a sensible cadence, coalesce events, or customize tracking if load reduction is needed. However, any custom interceptor must guarantee that session expiration is still checked before sensitive messages are processed. Never skip expiry checks solely for performance optimization.

## 13. Operating Multiple Instances

In a multi-instance deployment, the HTTP handshake may be handled on node A and the WebSocket connection subsequently held on node A. Inbound STOMP messages on that connection normally continue going through node A. A shared Spring Session repository lets node A update the session stored in Redis/JDBC; other HTTP requests hitting node B can also restore the same session.

Key requirements:

- All nodes use the same Spring Session repository, namespace, and compatible serializer.
- WebSocket endpoint and interceptor configurations are consistent across nodes.
- Cookie/session resolvers and domain/path settings do not differ unintentionally.
- Session events and WebSocket closure are tested when a session is invalidated from another node.
- The load balancer keeps a WebSocket connection pinned to one backend for the connection's lifetime.
- If using an external broker such as RabbitMQ, test both message routing and session lifecycle.

`WebSocketRegistryListener` maintains connection mappings within the application runtime's scope. In a multi-node system, do not assume one node can close a socket living on another node merely because it deleted the session in the repository. Verify that expiration/deletion events are distributed to all nodes or that an appropriate connection-close coordination mechanism exists.

Redis keyspace notifications, JDBC cleanup, and repository event mechanisms have different semantics. If a session is deleted but the event does not reach the node holding the WebSocket connection, the interceptor can still block inbound messages when it inspects the session and sees it has expired or no longer exists. However, the socket may stay open until a message arrives or another closing mechanism triggers. Test this scenario explicitly.

## 14. Logout and Terminating WebSocket Connections

HTTP logout typically invalidates `HttpSession`. Spring Session emits lifecycle events depending on repository capabilities. WebSocket integration uses `WebSocketRegistryListener` and the decorator factory to track WebSocket connections linked to that session, then closes open connections when the session terminates.

Overview flow:

    User logs out
          |
          v
    Spring Security logout handler
          |
          v
    HttpSession invalidate
          |
          v
    Spring Session repository deletes session
          |
          v
    Session destroyed/expired event
          |
          v
    WebSocketRegistryListener
          |
          v
    Close WebSocket connections linked to session

Closing the WebSocket connection is part of the logout lifecycle, but does not replace clearing `SecurityContext` or revoking the session in the repository. Conversely, only deleting the session ID cookie in the browser without invalidating the server-side session can leave an open WebSocket connection behind.

For multi-node applications, verify whether events are emitted and received by the node holding the socket. Without guaranteed event delivery, consider an application-level revoke/disconnect mechanism via a shared message broker. Do not rely on sticky sessions as a substitute for cluster-wide session revocation.

## 15. Testing Activity Updates on Incoming Messages

A test that only verifies a successful WebSocket handshake does not prove `lastAccessedTime` is updated. You must test the inbound channel as well.

Scenarios to include:

1. Create an `HttpSession` via HTTP and write an attribute.
2. Establish a WebSocket handshake using the same session cookie.
3. Verify the interceptor binds the correct session ID to WebSocket attributes.
4. Send STOMP `CONNECT` and verify the session is still found.
5. Send `MESSAGE`, `SUBSCRIBE`, and `UNSUBSCRIBE`, verifying `lastAccessedTime` is updated.
6. Change the matching message types set and verify untracked types do not refresh the session.
7. Let the session expire, then send a message and verify the message does not reach the handler.
8. Invalidate the session via HTTP logout and verify the WebSocket connection is closed by event integration.
9. Send only server-to-client messages for an extended period and verify they are not automatically counted as inbound activity.
10. Test heartbeats separately; do not assume heartbeats refresh the session.
11. Send a message with an unauthorized principal and verify Spring Security messaging rejects it.
12. Test session ID rotation before and after the handshake.
13. Run two instances and verify the shared repository updates activity correctly.
14. Invalidate the session from another node and verify event handling / connection closure.
15. Measure repository load under high message rates.

Use Spring WebSocket/STOMP test utilities or a real WebSocket client to verify the message channel. Use a real repository or compatible Redis/JDBC environment to check `lastAccessedTime` and expiration. Mocking `ChannelInterceptor` alone does not prove the repository persisted updates.

## 16. Troubleshooting Common Errors

| Symptom | Possible cause | What to check |
|---|---|---|
| Chatting over WebSocket yet session still expires | Interceptor not registered on inbound channel or client is not sending tracked messages | Check channel interceptors and `SimpMessageType` |
| Handshake succeeds yet messages do not update session | Interceptor not registered as `HandshakeInterceptor` or missing session ID | Check handshake attributes and cookies |
| Messages blocked despite recent user activity | Stale session ID in WebSocket attributes, expired session, or revoked session | Check session ID rotation and repository |
| Server pushes continuously yet session expires | Outbound messages do not count as inbound activity | Verify client sends appropriate activity messages |
| Logout does not close WebSocket | Event not published/received or registry lacks mapping | Check `WebSocketRegistryListener` and event mechanism |
| Session updated too frequently | High inbound message rate and overly broad matching set | Measure repository writes; review activity policy |
| One node updates session yet another node does not see it | Nodes use different repositories/namespaces or inconsistent data | Check store and serializer configuration |
| WebSocket messages still reach handler after user loses permissions | Messaging authorization not configured or relying solely on interceptor | Check Spring Security message security |
| Session expired yet socket remains open | Close event delayed or not delivered to the node holding the socket | Check event delivery and supplementary connection closure |

When investigating, verify in sequence: does the handshake have a session; is the session ID stored in WebSocket attributes; do messages pass through the inbound channel; is the message type tracked; does the repository find the session; and does security authorization allow the message.

## 17. Recommended Implementation Workflow

When integrating WebSocket with Spring Session, proceed in order:

1. Complete `HttpSession` integration with Redis or JDBC first.
2. Enable the Spring WebSocket message broker and register STOMP endpoints.
3. Use `AbstractSessionWebSocketMessageBrokerConfigurer` or register `SessionRepositoryMessageInterceptor` on both the handshake and inbound channel.
4. Confirm the interceptor uses your application's actual `SessionRepository`.
5. Keep the default matching message types before optimizing.
6. Configure Spring Security HTTP and messaging authorization separately.
7. Set appropriate session timeouts and inbound message frequencies.
8. Test expiration, logout, session ID rotation, and long-lived connections.
9. Test event delivery and WebSocket closure across multiple instances.
10. Measure repository read/write counts and latency under increased load.
11. Verify logs never record session IDs or credentials.
12. Document repository event limitations and how to handle cases where a socket-holding node misses an event.

If the application does not use Spring WebSocket message channels—for example, direct JSR-356 integration—do not assume `SessionRepositoryMessageInterceptor` can be plugged in. Spring Session WebSocket integration relies on Spring WebSocket extension points to intercept handshakes and incoming messages; direct JSR-356 does not offer the same message-channel interceptor mechanism.

## Conclusion

`SessionRepositoryMessageInterceptor` links the Spring Session ID to WebSocket session attributes during the HTTP handshake, then monitors inbound STOMP messages to validate the session and update `lastAccessedTime`. By default, `CONNECT`, `MESSAGE`, `SUBSCRIBE`, and `UNSUBSCRIBE` count as activity; if the session has expired, messages are blocked. The interceptor must be registered on both the handshake and inbound channel, typically configured automatically via `AbstractSessionWebSocketMessageBrokerConfigurer`. It coordinates with `WebSocketRegistryListener` to manage connections when sessions end, but does not replace message authentication or authorization. Test inbound/outbound flows, heartbeats, logout, expiration, and multi-instance event delivery before deploying to production.

## References

- Spring Session WebSocket Integration: https://docs.spring.io/spring-session/reference/web-socket.html
- SessionRepositoryMessageInterceptor API: https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/web/socket/server/SessionRepositoryMessageInterceptor.html
- Spring Session WebSocket Guide: https://docs.spring.io/spring-session/reference/guides/boot-websocket.html
- Spring Framework WebSocket/STOMP documentation: https://docs.spring.io/spring-framework/reference/web/websocket/stomp.html
