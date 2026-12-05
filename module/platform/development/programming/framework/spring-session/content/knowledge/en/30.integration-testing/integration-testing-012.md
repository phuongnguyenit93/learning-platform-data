# WebSockets, Logout, and When Related Connections Close

## Lesson Objectives

WebSockets establish a bidirectional connection that outlives a single HTTP request. After a successful handshake, the client can send and receive many messages over the same connection without creating a new HTTP request per message. If the application uses Spring Security and Spring Session, WebSocket connections are typically established within the context of an authenticated `HttpSession`.

This creates a critical lifecycle requirement: while the `HttpSession` remains active, the WebSocket can keep serving the user; once the session is logged out, deleted, or expires, the WebSockets bound to that session must close so an invalidated identity cannot keep using an open connection.

Spring Session integrates with Spring WebSocket and Spring Messaging to bind sessions to WebSocket connections, update last-access timestamps upon receiving client messages, and close connections when the session is destroyed. Closing connections depends on whether the repository emits the appropriate session events. With the Redis indexed repository, delete and expiration events are translated from Redis keyspace notifications into Spring Session events. The standard JDBC repository does not currently support publishing these events, so a custom connection-closing mechanism is required if using JDBC.

After this lesson, you will be able to:

- Explain the relationship between the HTTP handshake, `HttpSession`, and `WebSocketSession`.
- Configure Spring Session WebSocket integration for STOMP endpoints.
- Understand the role of `AbstractSessionWebSocketMessageBrokerConfigurer`.
- Distinguish `SessionRepositoryMessageInterceptor`, `WebSocketConnectHandlerDecoratorFactory`, and `WebSocketRegistryListener`.
- Explain which inbound messages refresh session access time.
- Test logout while one or more WebSockets are open.
- Test session expiration and eventual connection close timing.
- Configure the Redis indexed repository and keyspace notifications to emit events.
- Recognize the event limitations of `JdbcIndexedSessionRepository`.
- Design a custom broadcast/close mechanism when the repository does not emit `SessionDestroyedEvent`.
- Test across multiple instances, multiple tabs, and multiple WebSocket connections.
- Handle reconnects, cookies, CSRF, origins, and post-logout access control.

## 1. Why Must WebSockets Be Bound to Spring Session?

In a standard web application, the browser sends an HTTP request, the server validates the session cookie, and then processes the request. When the user logs out, Spring Security can invalidate `HttpSession` and clear `SecurityContext`.

WebSockets work differently: after the handshake, the connection stays open. A WebSocket can keep exchanging messages even with no new HTTP requests. If you only invalidate `HttpSession` without closing existing sockets, the client may retain a previously authenticated channel.

Chat application example:

1. Alice logs in over HTTP.
2. The server creates `HttpSession` and stores `SecurityContext`.
3. The browser uses the session cookie to open a WebSocket.
4. Alice sends and receives messages over the WebSocket for several minutes.
5. Alice clicks logout in another tab.
6. The server invalidates the session.
7. WebSockets tied to that session must close.
8. If the client wants to reconnect, it must re-authenticate with a valid session.

If step 7 does not happen, the application can keep connections and subscriptions alive after the login session has ended. Closing sockets is therefore part of revoking authentication state.

### Two Different Identifiers

This flow involves two distinct IDs:

| Identifier | Represents | Lifecycle |
|---|---|---|
| Spring Session ID | The user's HTTP session | Governed by session timeout, logout, invalidation, and repository |
| `WebSocketSession` ID | One specific WebSocket connection | From successful handshake until the socket closes |

One `HttpSession` can be tied to multiple WebSocket connections—for instance, when a user opens two tabs or multiple windows. When the session is destroyed, all connections registered under that Spring Session ID must be closed.

Never substitute `WebSocketSession` ID for Session ID, and never trust a Session ID sent by the client inside a STOMP payload. Spring Session integration extracts the identifier from the server-handled handshake.

## 2. Handshake Flow and Session Binding

A WebSocket begins with an HTTP handshake. The browser sends the session cookie with the protocol upgrade request. Spring Session reads the cookie, loads `HttpSession` from the repository, and provides the session to Servlet/WebSocket components.

Diagram:

~~~mermaid
sequenceDiagram
    participant C as Browser
    participant A as Application
    participant R as Redis Session Repository
    participant W as WebSocket Registry

    C->>A: HTTP handshake + SESSION cookie
    A->>R: Load HttpSession by ID
    R-->>A: Session + SecurityContext
    A->>A: Authenticate handshake
    A->>W: Register WebSocketSession under Session ID
    A-->>C: 101 Switching Protocols
    C->>A: STOMP CONNECT / MESSAGE
    A->>R: Refresh lastAccessedTime
    R-->>A: Session updated
~~~

Spring Session stores a mapping from Spring Session ID to `WebSocketSession`. When the session ends, a listener looks up the associated `WebSocketSession` instances and closes them.

### What Does Spring Session WebSocket Support?

This integration works with Spring WebSocket and Spring Messaging, specifically STOMP message brokers. It does not directly support plain JSR-356 because JSR-356 does not provide an equivalent hook for Spring Session to intercept inbound messages and update sessions.

If an application uses JSR-356 endpoints directly, you must build session binding, connection tracking, and logout/expiration closing yourself. Do not assume enabling Spring Session automatically manages raw JSR-356 sockets.

## 3. Configuring Spring Session WebSocket Integration

In a typical STOMP application, configuration might implement `WebSocketMessageBrokerConfigurer`. To integrate Spring Session, extend `AbstractSessionWebSocketMessageBrokerConfigurer` and change the endpoint registration method from `registerStompEndpoints` to `configureStompEndpoints`.

Example:

~~~java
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
        registry.addEndpoint("/messages")
                .setAllowedOriginPatterns("https://app.example.com")
                .withSockJS();
    }

    @Override
    public void configureMessageBroker(MessageBrokerRegistry registry) {
        registry.enableSimpleBroker("/queue/", "/topic/");
        registry.setApplicationDestinationPrefixes("/app");
    }
}
~~~

This example uses Spring WebSocket STOMP and SockJS. If the application does not use SockJS, register the WebSocket endpoint directly. Origins must be restricted to real frontend domains; never open wildcards in production just to bypass handshake errors.

### What the Abstract Configurer Sets Up

`AbstractSessionWebSocketMessageBrokerConfigurer` automatically wires several components:

1. **`WebSocketConnectHandlerDecoratorFactory`** is added to the WebSocket transport. It publishes a special `SessionConnectEvent` containing the `WebSocketSession` so the listener can associate the socket with the Spring Session.
2. **`SessionRepositoryMessageInterceptor`** is added as a `HandshakeInterceptor` on STOMP endpoints. It stores the Session ID in WebSocket attributes so subsequent messages can look up the session.
3. **`SessionRepositoryMessageInterceptor`** is added as a `ChannelInterceptor` on the inbound channel. It refreshes `lastAccessedTime` on matching messages and blocks messages from proceeding if the session has expired.
4. **`WebSocketRegistryListener`** is registered as a Spring bean. It maintains the Session ID-to-WebSocket connection mapping and closes connections when it receives `SessionDestroyedEvent`.

Thus, with Spring WebSocket STOMP configuration, you do not need to register each component manually when extending the abstract configurer. If you implement `WebSocketMessageBrokerConfigurer` directly, you must ensure the necessary interceptors, decorators, and registry listener are registered properly yourself.

## 4. How `SessionRepositoryMessageInterceptor` Refreshes Access Time

A session has a max inactive interval. If the user stays inactive long enough, the session expires. However, in a chat app, a user may be active over a WebSocket without sending HTTP requests.

`SessionRepositoryMessageInterceptor` solves this by storing the Session ID in WebSocket properties and updating `lastAccessedTime` when inbound messages arrive from the client.

Default STOMP messages tracked by the interceptor include:

- `CONNECT`
- `MESSAGE`
- `SUBSCRIBE`
- `UNSUBSCRIBE`

When a matching inbound message arrives, the interceptor loads the session, verifies it has not expired, and updates its last-access timestamp. If the session has already expired, the message is not forwarded as valid.

### Inbound and Outbound Are Not the Same

Only client-sent messages represent user activity and refresh the session by default. Messages sent from the server to the client do not refresh the session.

Example:

| Activity | Refreshes session by default? |
|---|---|
| Client sends STOMP `MESSAGE` | Yes |
| Client sends `SUBSCRIBE` | Yes |
| Client sends `UNSUBSCRIBE` | Yes |
| Client sends `CONNECT` | Yes |
| Server pushes notifications to client | No |
| Client only receives notifications without sending anything | No |
| Valid HTTP request using the session | May update via `HttpSession` flow |

This matters for one-way push applications. If the server streams stock prices or notifications continuously while the client sends zero inbound messages, the session can still expire via idle timeout. When it does, the socket will close once Spring Session processes the session-expired event.

If heartbeats or application activity should keep the session alive, explicitly decide which message types genuinely represent user activity and configure matching message types intentionally. Never treat protocol heartbeats or server pushes as user activity unless the interceptor tracks them.

### Configuring Matching Message Types

`SessionRepositoryMessageInterceptor` allows changing the set of tracked `SimpMessageType` values. If customization is needed, provide a bean or custom config matching your Spring Session version:

~~~java
@Bean
SessionRepositoryMessageInterceptor<Session> sessionRepositoryMessageInterceptor(
        SessionRepository<Session> sessionRepository
) {
    SessionRepositoryMessageInterceptor<Session> interceptor =
            new SessionRepositoryMessageInterceptor<>(sessionRepository);

    interceptor.setMatchingMessageTypes(Set.of(
            SimpMessageType.CONNECT,
            SimpMessageType.MESSAGE,
            SimpMessageType.SUBSCRIBE,
            SimpMessageType.UNSUBSCRIBE
    ));

    return interceptor;
}
~~~

This illustrates custom interceptor configuration. When declaring your own bean, check whether the abstract configurer reuses it so you do not accidentally register duplicates or two interceptors with conflicting policies. Usually, keeping the default matching types suffices.

## 5. Logout Must Invalidate `HttpSession`

With Servlet and Spring Security, default logout performs several steps:

- Invalidates `HttpSession` via `SecurityContextLogoutHandler`.
- Clears `SecurityContext` from `SecurityContextHolderStrategy`.
- Clears `SecurityContextRepository`.
- Clears Remember-Me authentication if present.
- Clears stored CSRF tokens.
- Publishes `LogoutSuccessEvent`.

When CSRF protection is enabled, clients normally send `POST /logout` with a CSRF token. `GET /logout` may render a confirmation page with a token; never use `GET` as a state-changing logout action if application policy requires `POST`.

Example configuration:

~~~java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    return http
            .authorizeHttpRequests(authorize -> authorize
                    .requestMatchers("/login", "/assets/**").permitAll()
                    .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults())
            .logout(logout -> logout
                    .invalidateHttpSession(true)
                    .clearAuthentication(true)
                    .deleteCookies("SESSION")
            )
            .build();
}
~~~

This example uses Spring Session's `SESSION` cookie name. If the application customizes the cookie name, use the actual name. Configuring `deleteCookies` only deletes the browser's cookie; server-side session invalidation is what revokes authentication state.

### Logout Does Not Close Sockets Without an Event Bridge

Invalidating `HttpSession` is a server-side step. A WebSocket connection is a separate connection established earlier. Spring Session WebSocket integration uses `SessionDestroyedEvent` and `WebSocketRegistryListener` to bridge these two lifecycles.

If the repository does not emit events, or the event listener is inactive, deleting the cookie still does not guarantee open sockets are closed. Therefore, verify all of:

1. Logout invalidated the session.
2. The repository emitted a session-destroyed event.
3. The node holding the WebSocket received the event.
4. `WebSocketRegistryListener` closed the connection.
5. The client received close and cannot continue using the old socket.
6. New requests or handshakes require re-authentication.

## 6. `SessionDestroyedEvent`, `SessionDeletedEvent`, and `SessionExpiredEvent`

Spring Session provides lifecycle events:

| Event | Meaning |
|---|---|
| `SessionCreatedEvent` | Session was created |
| `SessionDeletedEvent` | Session was destroyed by deletion |
| `SessionExpiredEvent` | Session expired |
| `SessionDestroyedEvent` | Base event for session termination cases |

`SessionDeletedEvent` and `SessionExpiredEvent` are subclasses of `SessionDestroyedEvent`. `WebSocketRegistryListener` listens for session-destroyed events to close WebSockets tied to that session.

In logout flows, the session is deleted/invalidated, so a deletion event is needed. In idle timeout flows, the session expires, so an expiration event is needed.

Do not confuse Spring Security's `LogoutSuccessEvent` with Spring Session's `SessionDestroyedEvent`. `LogoutSuccessEvent` indicates the logout flow succeeded in Spring Security. `SessionDestroyedEvent` is the session-lifecycle signal used by `WebSocketRegistryListener`. An application can observe both, as they serve different purposes.

### Custom Event Listeners

You can use `ApplicationListener` or `@EventListener` to record lifecycle events:

~~~java
@Component
public class SessionLifecycleAudit {

    @EventListener
    public void onSessionDeleted(SessionDeletedEvent event) {
        // Record that the session was explicitly deleted.
    }

    @EventListener
    public void onSessionExpired(SessionExpiredEvent event) {
        // Record that the session expired.
    }
}
~~~

Never log full Session IDs or sensitive session attributes. If correlation is needed, use a masked value or policy-compliant hash. Listeners should do brief work and never block event threads with slow network calls.

## 7. Redis Indexed Repository and Keyspace Notifications

For Spring Session Redis to emit deletion and expiration events, you need an indexed repository and appropriate Redis keyspace notifications.

For Servlet `HttpSession`:

~~~java
@Configuration
@EnableRedisIndexedHttpSession
public class SessionConfig {
}
~~~

Or with Spring Boot, select the indexed repository type via the property supported by your Boot version.

The Redis indexed repository uses Redis keyspace events to detect key expirations and deletions. Required event groups include:

- Generic command events, including deletions.
- Expired events, including keys reaching TTL `0`.

In Redis examples, the corresponding configuration is commonly expressed as:

~~~text
notify-keyspace-events Egx
~~~

Here `E` enables keyevent notifications, `g` includes generic command events, and `x` includes expired events.

Spring Session can configure Redis keyspace notifications automatically if Redis permits `CONFIG`. In managed or tightly locked-down Redis environments, the application account may lack `CONFIG SET` privileges. In that case, supply `ConfigureRedisAction.NO_OP` so Spring Session does not attempt to modify server config:

~~~java
@Bean
ConfigureRedisAction configureRedisAction() {
    return ConfigureRedisAction.NO_OP;
}
~~~

When using `NO_OP`, Redis administrators must configure keyspace notifications outside the application. Never grant `CONFIG SET` permissions to runtime accounts solely so Spring Session can mutate production config automatically.

### Why Use the Indexed Repository?

The basic Redis repository primarily loads sessions by Session ID. The indexed repository adds secondary indexes and supports the session events needed for lifecycle management. Spring Session WebSocket integration depends on session-destroyed events to close connections.

Do not assume every Redis repository emits both `SessionDeletedEvent` and `SessionExpiredEvent`. Verify the exact repository type, version, and listener setup in your application.

### Redis Cluster and Event Propagation

In Redis Cluster, verify how the repository registers keyspace listeners and which nodes emit events. Spring Session documentation warns that indexed repositories may subscribe to events on only a single arbitrary node in a cluster, leaving some indexes uncleaned if expirations occur on other nodes.

If deploying on Redis Cluster, test event delivery on the actual cluster topology. Never assume a test running against standalone Redis proves Redis Cluster event propagation.

## 8. When Sockets Close on Session Expiration

Session TTL and socket close time do not necessarily coincide down to the exact moment.

Redis expiration events are not guaranteed to fire at the exact millisecond TTL hits zero. Spring Session uses expiration tracking and background cleanup to touch due sessions, helping Redis emit expiration events within a reasonable window.

Therefore:

- A session may already be invalid before the listener receives the event.
- A WebSocket may close later than `maxInactiveInterval`.
- Tests should not require the socket to close at the exact second TTL expires.
- Use eventual assertions with a timeout large enough for the cleanup schedule and test environment.
- When receiving a message after the session has expired, `SessionRepositoryMessageInterceptor` also checks state and can block the message.

In Spring Session samples, a one-minute session timeout may take up to roughly two minutes to observe socket closure due to Redis expiration events and cleanup scheduling. That is an example of cleanup lag, not a fixed SLA for every setup.

### Logout and Expiration Have Different Latencies

Explicit logout deletes the session immediately and can emit a delete event faster than waiting for TTL. Still, the event travels through the repository, Redis listener, and Spring application event pipeline. Thus, socket close remains asynchronous relative to the HTTP logout response.

Applications should guarantee that once a session is invalidated, new requests are rejected immediately even before the WebSocket close event finishes processing. Closing the socket is connection cleanup; server-side authorization must still enforce session and access validity.

## 9. `WebSocketRegistryListener` Manages Multiple Connections

`WebSocketRegistryListener` maintains a mapping between Spring Session ID and `WebSocketSession`. Upon receiving `SessionDestroyedEvent`, it finds all WebSocket connections belonging to that session and closes them.

One session might hold:

- One socket for a chat tab.
- One socket for notifications.
- One socket for a dashboard.
- Multiple sockets across multiple tabs or windows.
- Multiple SockJS sessions or transport connections depending on the transport implementation.

When a session is destroyed, all sockets registered under that session must terminate. Closing one user's sockets must never affect another user's or another session's sockets.

### `WebSocketRegistryListener` Is a Connection Registry

It does not replace the Spring Session repository. The repository persists session state; the registry listener tracks open connections inside an application instance.

Never serialize `WebSocketSession` Java objects into Redis to share them directly across nodes. A `WebSocketSession` is bound to local transport and node runtime state. To close sockets on another node, that node must receive the event/broadcast and close its own local connections.

### Clients Must Handle Close Cleanly

After the server closes the socket:

- The client receives a close event.
- The UI transitions to disconnected state.
- Subscriptions are treated as terminated.
- The client stops sending messages on the old socket.
- The client does not automatically reconnect using an invalidated session cookie.
- If reconnection is permitted, the client must re-authenticate and establish a new connection.

Do not rely on browsers automatically closing WebSockets when cookies expire. Cookies are only sent during the handshake; an already-open connection does not re-run its handshake when cookies change.

## 10. Multi-Instance: Events Must Reach the Node Holding the Socket

In multi-instance deployments, a user may open a WebSocket on node A yet send an HTTP logout to node B.

Model:

~~~text
Browser
  |
  +-- WebSocket handshake --> Node A
  |                              |
  |                         Local WebSocketRegistry
  |
  +-- POST /logout ----------> Node B
                                 |
                           Shared Redis Session
                                 |
                       Keyspace delete notification
                           /             \
                          v               v
                   Listener A        Listener B
                       |                 |
                 Registry A         Registry B
                       |                 |
                 Close socket       Close local sockets
~~~

Each node has a local `WebSocketRegistryListener` and subscribes to session events from the shared store. When Redis emits the delete event and every node receives it, each node closes whatever sockets it holds locally for that Session ID.

Requirements for this to work:

- Nodes share the same Redis endpoint and namespace.
- Every node uses an indexed repository and proper event listener.
- Redis keyspace notifications are enabled properly.
- Nodes share compatible Spring Session/WebSocket configuration.
- No node falls back to a separate local repository.
- Networking and Redis Pub/Sub allow listeners to receive events.
- Redis Cluster topology is tested explicitly.

If only node B receives the event, node A may keep its socket open. Therefore, multi-node tests must prove events reach the node owning the socket, not merely check that the Redis key was deleted.

## 11. Critical Limitation of the JDBC Repository

Not every Spring Session repository emits session events. Current API documentation for `JdbcIndexedSessionRepository` explicitly notes that this implementation does not support publishing session events.

What this means:

- JDBC can store and invalidate `HttpSession`.
- Spring Security can delete sessions on logout.
- The session table may no longer hold valid rows.
- Yet `WebSocketRegistryListener` cannot automatically close sockets via `SessionDestroyedEvent` if the repository does not emit that event.

Never conclude that using JDBC automatically closes WebSockets on logout. Verify event support for your actual repository and version.

### Designing Around JDBC

If you need WebSockets to close promptly upon logout or expiration with JDBC, design a custom mechanism:

1. The logout handler or service invalidates the session.
2. Once the session operation commits, publish an application event or command containing a protected session identifier.
3. Dispatch the command across a broker or shared broadcast channel to all instances.
4. Each instance locates local WebSocket connections bound to that session identifier.
5. Each instance closes its local connections.
6. Record outcomes and handle retries if a node temporarily missed the command.

For expiration, add a job or mechanism that emits events when sessions are cleaned up. Do not treat a database trigger alone as a complete event broadcast unless an application component consumes and distributes events to all nodes.

Another option is switching to a session repository that supports the required events after evaluating data, operations, and migration impact. Never swap repositories solely for events if transaction, persistence, or architectural requirements do not fit.

### Never Use Local Events Across Multiple Nodes

A Spring `ApplicationEvent` is dispatched only inside the local application context. If logout hits node B and publishes only a local event, node A will never receive it automatically.

You need a shared distribution channel such as Redis Pub/Sub, a message broker, or an event stream. Every node must subscribe and close its own sockets.

## 12. Closing All Sessions of a User

A user may log in across multiple devices or browsers. Standard logout usually terminates only the session used by the current request. When security policy requires logging out all devices, find and invalidate every session belonging to that principal.

With an indexed repository, look up sessions by principal:

~~~java
Collection<? extends Session> sessions =
        sessionRepository.findByPrincipalName(principal.getName()).values();

for (Session session : sessions) {
    sessionRepository.deleteById(session.getId());
}
~~~

This illustrates the concept for an indexed `SessionRepository`. Check exact repository types and APIs for your version. Each deletion should emit the appropriate event so `WebSocketRegistryListener` closes connections tied to the corresponding session.

Never expose an endpoint allowing users to pass arbitrary Session IDs to delete. Administrative endpoints must enforce permissions, ownership, tenant boundaries, and auditing.

### Revoking by Device

If the UI lets users view active devices:

- Display safe metadata such as login time, device label, and last activity timestamp.
- Never display full Session IDs.
- When a user revokes a device, verify the session belongs to the current principal.
- Delete the session via the repository API.
- Await or track the WebSocket close event.
- Prevent the old session from opening new connections.

## 13. Securing the Handshake and STOMP Messages

WebSocket handshakes typically use session cookies. Thus, HTTP and WebSocket security policies must stay consistent.

Checks:

- Allow only legitimate frontend origins.
- Require authentication on the handshake if the endpoint requires login.
- Enforce authorization on STOMP `CONNECT` and destinations by principal.
- Never trust client-supplied usernames or roles in headers/messages.
- Verify subscription, send, and queue/topic access permissions.
- Apply CSRF protection to STOMP flows matching Spring Security configuration.
- Never embed Session IDs in STOMP payloads.
- Never log cookies or credentials.
- Once a session is invalidated, new messages must no longer be accepted.

An open WebSocket must never be treated as indefinite authorization. If policy requires per-message authorization checks, enforce inbound channel security and session expiration. Closing sockets on session destruction is the connection revocation layer; per-destination authorization remains necessary.

## 14. Integration Testing: Session Stays Alive with Inbound Messages

A test should boot a full Spring Boot context, the Spring Session Redis indexed repository, and a WebSocket STOMP endpoint.

Scenario:

1. Log in over HTTP as a valid user.
2. Capture the `SESSION` cookie from the response.
3. Connect WebSocket/STOMP using that cookie.
4. Send `CONNECT`, `SUBSCRIBE`, or `MESSAGE` from the client.
5. Verify the session's `lastAccessedTime` updates.
6. Wait past a short idle interval while continuing to send periodic inbound messages.
7. Verify the session can still be restored via an HTTP request.
8. Stop sending inbound messages.
9. Wait for the session to expire per test timeout.
10. Verify the WebSocket closes after the repository emits the event.

Do not rely solely on server pushes to keep the session alive in tests. Inbound messages are the activity tracked by the default interceptor.

### Measuring `lastAccessedTime`

Tests can read the session through the repository and compare `lastAccessedTime` before and after an inbound message. Do not rely on a sub-millisecond request if timestamp precision or flush timing yields identical values; wait long enough to distinguish timestamps and use an appropriate clock/test configuration.

Tests should not use raw Redis keys as the sole assertion. Prefer the `SessionRepository` API; when inspecting keys/TTLs, tie assertions strictly to that specific repository version.

## 15. Testing Logout While WebSockets Are Open

This is the centerpiece test for this topic.

Baseline scenario:

1. Log in Alice over HTTP.
2. Keep the session cookie.
3. Open two WebSocket connections using the same cookie, simulating two tabs.
4. Verify both sockets receive messages.
5. Send `POST /logout` with the cookie and a valid CSRF token.
6. Verify the HTTP session is invalidated.
7. Verify the repository emits `SessionDeletedEvent`/`SessionDestroyedEvent` if supported.
8. Wait for both WebSockets to receive close.
9. Send a new HTTP request with the old cookie and verify it is rejected or redirects to login.
10. Attempt a new WebSocket handshake with the old cookie and verify it fails authentication.

Use eventual assertions for socket closing because event listeners and transport cleanup are asynchronous. Do not require the close frame to arrive before the HTTP logout response unless the application explicitly guarantees that ordering.

### Testing Multiple Nodes

Open a WebSocket on node A, then send logout to node B. The test must verify the socket on A closes too. This catches cases where events are handled only locally or Redis listeners miss keyspace events.

You can also open a second socket on B to verify both local registries clean up their connections.

## 16. Testing Expiration and Connection Close Timing

Use a short timeout in the test profile, such as one minute or shorter if supported by the repository. With no inbound activity:

1. Wait out `maxInactiveInterval`.
2. Verify the session is no longer valid via repository/API access.
3. Wait for expiration events and the cleanup task.
4. Verify the WebSocket closes within the observed timeout.
5. Verify a new request with the old cookie does not restore `Authentication`.

Redis does not guarantee expiration notifications fire right at TTL expiration. Spring Session uses expiration tracking/background cleanup to emit events more reliably, yet you must still test with eventual timing.

Do not use fixed sleeps assuming every environment closes sockets at the exact same instant. Use Awaitility or polling with a timeout:

~~~java
await()
    .atMost(Duration.ofMinutes(2))
    .untilAsserted(() -> assertThat(webSocketSession.isOpen()).isFalse());
~~~

Two minutes is an illustrative example from one cleanup configuration; choose timeouts based on repository, cleanup schedule, Redis topology, and CI environment.

## 17. Testing with JDBC or Non-Event-Emitting Repositories

When using `JdbcIndexedSessionRepository`, tests must verify two distinct behaviors:

- Logout invalidates the session in the repository.
- Whether WebSockets close according to the application's supplementary mechanism.

Without a custom broadcast/close mechanism, tests may observe the session deleted while the WebSocket stays open. That is not necessarily a `WebSocketRegistryListener` bug; the repository simply does not emit the event required for the listener to act.

After adding a custom mechanism, test:

1. Open a socket on node A.
2. Log out on node B.
3. Verify the logout transaction commits.
4. Verify the close command is broadcast.
5. Verify A receives the command.
6. Verify A closes the socket.
7. Verify B also closes any local sockets if present.
8. Verify duplicate close commands cause no processing errors.

Design commands to be idempotent: closing an already-closed socket or an already-deleted session must never cause dangerous side effects.

## 18. Race Conditions Between Logout, Messages, and Reconnects

Logout can happen at the exact moment a client sends a message. One message may have been accepted right before session invalidation; another arriving after expiration must be blocked by the interceptor/security policy.

Define clear ordering and invariants:

- Once logout completes, no new request may authenticate with the old session.
- Once the session is destroyed, WebSocket connections must close as the event/close command is processed.
- Messages processed prior to logout may have already produced side effects; use transactions/idempotency if required by business rules.
- Messages arriving after session expiration must not continue as an authenticated user.
- Clients must not automatically reconnect using a revoked cookie.
- Reconnecting after a fresh login must establish a new connection under the new principal.

Even if a client auto-reconnects, the server must still authenticate the handshake and enforce STOMP authorization. Never rely on JavaScript alone for security guarantees.

## 19. Observability and Operational Troubleshooting

Useful metrics:

- Open WebSocket connections per node.
- Connections per masked session or principal.
- `SessionConnectEvent` and `SessionDisconnectEvent` counts.
- `SessionDeletedEvent` and `SessionExpiredEvent` counts.
- Latency from session destruction to WebSocket close.
- Sockets closed by logout, expiration, or transport error.
- Inbound messages blocked due to expired sessions.
- Redis keyspace notification listener health.
- Reconnect attempts after logout.
- Sessions missing registry mappings or lingering socket mappings.

Logs should contain node ID, correlation ID, event type, timestamp, and close reason. Never log cookies, full Session IDs, STOMP `Authorization` headers, or sensitive payloads.

### Common Symptoms and Investigation Paths

| Symptom | Where to check |
|---|---|
| Logout succeeds but socket stays open | Whether repository emits `SessionDestroyedEvent`; whether listener is registered |
| Redis session deleted but no close event | Indexed repository, keyspace notifications, Redis listener, and `CONFIG` policy |
| Socket closes while user is actively chatting | Whether inbound message interceptor is installed; whether client sends matching message types |
| Server pushes continuously yet session expires | Outbound messages do not refresh `lastAccessedTime`; require inbound activity if policy allows |
| Node A keeps socket open on logout at B | Whether Redis events reach A; whether registry mapping holds the session ID |
| Only one of several tabs closes | Check registry mapping and each `WebSocketSession` |
| JDBC logout does not close sockets | `JdbcIndexedSessionRepository` does not emit session events; add custom broadcast/close |
| Socket closes very late after TTL | Redis expiration events and cleanup schedule have lag; verify eventual timeout |
| JSR-356 socket does not auto-close | Spring Session WebSocket integration does not support raw JSR-356 directly |

## 20. Pre-Release Checklist

### Integration Configuration

- `HttpSession` is managed by Spring Session before enabling WebSocket support.
- Application uses Spring WebSocket/STOMP if relying on automatic integration.
- `WebSocketConfig` extends `AbstractSessionWebSocketMessageBrokerConfigurer`.
- `SessionRepositoryMessageInterceptor` is registered on both handshake and inbound channel.
- `WebSocketConnectHandlerDecoratorFactory` publishes `SessionConnectEvent`.
- `WebSocketRegistryListener` exists in the application context.
- Allowed origins are restricted to frontend domains.
- Security authorization applies to both handshake and STOMP destinations.

### Logout and Expiration

- `POST` logout includes a CSRF token when CSRF is enabled.
- Logout invalidates `HttpSession` and clears `SecurityContext`.
- Session cookie is cleared matching configured name and path.
- Repository supports `SessionDestroyedEvent`.
- Redis indexed repository and keyspace notifications are enabled when using the Redis event bridge.
- Managed Redis uses `ConfigureRedisAction.NO_OP` when runtime lacks `CONFIG`, and admins enable notifications out-of-band.
- Tests verify sockets close on logout.
- Tests verify sockets close after expiration with an eventual timeout.
- Tests confirm old cookies cannot open authenticated connections.

### Multi-Node and Repositories

- All nodes use the same repository and namespace.
- Events reach every node holding WebSockets.
- Test confirms logout on B closes open sockets on A.
- Redis Cluster event propagation is tested explicitly.
- If using JDBC, a custom broadcast/close mechanism exists or the limitation is explicitly documented and accepted.
- Never rely on local Spring `ApplicationEvent` to broadcast across JVMs.
- Clients do not reconnect with old sessions.
- Metrics and logs never expose Session IDs or credentials.

## 21. Self-Check

1. Why can a WebSocket remain open after `HttpSession` is invalidated?
2. Which Spring WebSocket model does Spring Session WebSocket integration support, and which does it not support directly?
3. Which components does `AbstractSessionWebSocketMessageBrokerConfigurer` register automatically?
4. What does `SessionRepositoryMessageInterceptor` do during the handshake?
5. Which inbound STOMP message types are tracked by default?
6. Why do server-to-client messages not refresh the session by default?
7. What actions does default Spring Security logout perform?
8. How does `SessionDeletedEvent` differ from `LogoutSuccessEvent`?
9. What mapping does `WebSocketRegistryListener` use to close connections?
10. Why are the Redis indexed repository and keyspace notifications needed?
11. What does `notify-keyspace-events Egx` mean?
12. Why do session expiration and socket closure not occur at the exact same millisecond?
13. Why does `JdbcIndexedSessionRepository` require a custom socket-closing mechanism?
14. Why are local application events insufficient across multiple nodes?
15. How do you test that logging out on node B closes a socket on node A?
16. Why should tests maintain multiple WebSocket connections for the same session?
17. What should a client do upon receiving close after logout?
18. Which metrics help detect leaked WebSocket connections?

### Answer Hints

1. A WebSocket is a separate transport connection after the handshake; cookies/sessions are not re-checked per frame unless the app wires connection tracking and closing.
2. Automatic integration works with Spring WebSocket/Spring Messaging; it does not directly support raw JSR-356.
3. `WebSocketConnectHandlerDecoratorFactory`, `SessionRepositoryMessageInterceptor` on handshake/inbound channel, and `WebSocketRegistryListener`.
4. Stores the Spring Session ID in WebSocket properties so the interceptor can locate the session when messages arrive.
5. `CONNECT`, `MESSAGE`, `SUBSCRIBE`, and `UNSUBSCRIBE`.
6. Because only inbound client messages count as user activity in the default interceptor.
7. Invalidates `HttpSession`, clears `SecurityContext` and repository, cleans up Remember-Me/CSRF, emits `LogoutSuccessEvent`, and runs the success handler.
8. `LogoutSuccessEvent` reflects the logout flow; `SessionDeletedEvent`/`SessionDestroyedEvent` reflect the session lifecycle and are consumed by `WebSocketRegistryListener`.
9. Mapping from Spring Session ID to one or more `WebSocketSession` instances.
10. The indexed repository supports session events; Redis keyspace notifications allow listeners to receive delete/expired events.
11. `E` enables keyevent notifications, `g` includes generic command events, and `x` includes expired events.
12. Redis expiration notifications and cleanup tasks can run asynchronously; events arrive after TTL expiration.
13. Current `JdbcIndexedSessionRepository` API does not support publishing session events, so listeners receive no destroy signal from that repository.
14. `ApplicationEvent` stays within a single application context; other nodes do not receive it automatically.
15. Open a socket on A, log out via B using a shared Redis repository and event listeners on both nodes, and wait for A's socket to close.
16. One `HttpSession` can have multiple tabs/sockets; you must ensure all connections close.
17. Stop sending messages, update UI to disconnected, and reconnect only after re-authenticating.
18. Active connection count, `SessionDestroyedEvent`, close latency, listener health, stale mappings, and post-logout reconnect attempts.

## Conclusion

WebSockets outlive individual HTTP requests, so invalidating `HttpSession` must be wired into the lifecycle of open WebSocket connections. Spring Session provides Spring WebSocket/STOMP integration via `AbstractSessionWebSocketMessageBrokerConfigurer`: the interceptor stores the Session ID in handshake properties and updates `lastAccessedTime` on inbound messages; the registry listener tracks the session-to-socket mapping and closes sockets upon receiving `SessionDestroyedEvent`.

With Redis, use the indexed repository and configure keyspace notifications to emit `SessionDeletedEvent` or `SessionExpiredEvent`. Events and cleanup are asynchronous, so sockets may close after the TTL threshold passes; test with eventual assertions. Standard `JdbcIndexedSessionRepository` does not support publishing session events, so a custom broadcast/close mechanism is required if sockets must close on logout or expiration. In multi-node systems, events must reach every node holding connections. Always verify HTTP logout, the session repository, event propagation, socket closure, and client reconnect behavior together; clearing a cookie alone never revokes an already-open WebSocket.
