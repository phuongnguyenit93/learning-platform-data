# SessionDestroyedEvent and Closing Connections Bound to Terminated Sessions

WebSocket is a bidirectional connection that can persist long after the HTTP handshake completes. In applications using Spring Security and Spring Session, WebSocket connections are typically opened by a user authenticated through `HttpSession`. If the session expires, is deleted on logout, or is revoked by an administrator, the WebSocket can remain open unless the application closes the corresponding connection.

Spring Session emits session lifecycle events, among which `SessionDestroyedEvent` is the base event for when a session is deleted or expires. When integrating WebSocket, the application can use this event to locate connections opened under the terminated session and close them. Spring Session includes WebSocket integration support to track the association between HTTP sessions and WebSocket connections; for custom versions or architectures, the application may need a dedicated registry.

This lesson explains the origins and limitations of `SessionDestroyedEvent`, how to map HTTP sessions to WebSocket connections, how to close connections safely and idempotently, and key considerations when events are emitted in multi-instance Redis/JDBC environments.

## 1. Why Can a WebSocket Stay Open When a Session Ends?

HTTP sessions and WebSocket connections have different lifecycles:

- An HTTP session is managed by the Servlet container or a Spring Session repository.
- A WebSocket connection is maintained by the server and client after the handshake.
- `SecurityContext` may be read at handshake time to identify the principal.
- Deleting a session in Redis/JDBC does not automatically send a TCP/WebSocket close command to the client.

For example, a user logs in and opens a WebSocket to receive notifications. Later they click logout in another tab. Spring Security invalidates `HttpSession` and Spring Session deletes the session from the repository. Without a mechanism linking the session to the WebSocket, the open socket may keep receiving messages even though the original session no longer exists.

This is both a resource issue and a security issue. An open connection retains buffers, subscriptions, and state in memory; if the application keeps sending private data over the socket, the user could still receive data after their login session has been revoked.

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Spring app
    participant S as Spring Session
    participant W as WebSocket connection
    B->>A: HTTP login
    A->>S: Save session and SecurityContext
    B->>A: WebSocket handshake with session cookie
    A->>W: Open connection bound to session
    Note over B,W: Socket persists independently of HTTP requests
    B->>A: POST /logout
    A->>S: Invalidate and delete session
    S-->>A: SessionDestroyedEvent
    A->>W: Close socket linked to session
    W-->>B: Close frame
```

The goal is that when a session ends, every WebSocket connection opened under that identity/session is closed or disabled according to application policy.

## 2. What Is SessionDestroyedEvent?

Spring Session defines session lifecycle events in the `org.springframework.session.events` package. `SessionDestroyedEvent` represents a session that has been destroyed. Specific events such as `SessionDeletedEvent` and `SessionExpiredEvent` are common subtypes:

| Event | Meaning |
| --- | --- |
| `SessionDestroyedEvent` | General event for a session that has ended |
| `SessionDeletedEvent` | Session explicitly deleted, e.g., by logout or a delete operation |
| `SessionExpiredEvent` | Session expired due to idle timeout or repository expiration mechanism |

A listener can listen for the parent `SessionDestroyedEvent` type to handle both explicit deletion and expiration uniformly:

```java
import org.springframework.context.event.EventListener;
import org.springframework.session.events.SessionDestroyedEvent;
import org.springframework.stereotype.Component;

@Component
public class SessionLifecycleListener {

    @EventListener
    public void onSessionDestroyed(SessionDestroyedEvent event) {
        String sessionId = event.getSessionId();
        // Find and close WebSocket connections bound to sessionId.
    }
}
```

Exact event APIs may vary slightly across Spring Session versions; use the methods to obtain the session ID or `Session` provided by your project's version. Never guess session IDs from cookies or logs.

Crucial point: the event is a notification of a session lifecycle change. It does not close sockets on its own, does not resolve principals on its own, and does not guarantee all application cleanup tasks have completed. The application must have a mechanism to track the relationship between sessions and connections.

## 3. When Is the Event Published?

Common sources of events include:

- The user logs out and Spring Security invalidates `HttpSession`.
- An administrator revokes a session via the Spring Session repository.
- The session expires per idle timeout and the repository detects expiration.
- A cleanup task detects and processes expired sessions.

Event emission timing depends on the repository and infrastructure:

- With Redis, expiration events may depend on Redis keyspace notifications and Spring Session listeners. Expiration notifications do not necessarily appear at the exact instant TTL hits 0; Redis can emit the event when the key is processed as expired.
- With JDBC, session expiration is typically detected when the repository or cleanup task inspects the data. If cleanup runs on a schedule, the event time may lag behind when the idle timeout threshold was reached.
- With custom repositories, the implementation must actively publish events if listeners are expected to observe session destruction.

Do not assume all repositories emit events identically or that every event is broadcast to every instance. Check the implementation, event publisher configuration, and event delivery capabilities in your actual topology.

### 3.1. Redis Keyspace Notifications

A Redis repository can rely on keyspace notifications to detect when session keys expire or are deleted. Redis must be configured for the event groups Spring Session needs. In many setups, expiration and generic delete keyevent groups are enabled with a value like `Egx`; verify the exact setting against your Spring Session version, Redis version, and repository configuration.

Some managed Redis environments do not allow applications to modify `notify-keyspace-events` themselves. In those cases, an administrator must configure it at the service level or choose another supported deployment approach. Do not alter production settings without assessing the impact on other applications sharing Redis.

If expiration notifications are disabled or fail to reach the listener, a session may be removed from Redis without the listener receiving `SessionExpiredEvent`; event-driven WebSocket cleanup will not run. Check Redis config, pub/sub connectivity, and logs of the message listener container.

### 3.2. JDBC Cleanup

With JDBC, a session may have passed its idle timeout while the record still exists until the repository or cleanup task processes it. When cleanup detects and deletes the session, the event may be published only on the node performing that operation. Do not assume every application node automatically receives the event simply because they access the same database.

If WebSocket connections are distributed across multiple nodes, ensure cleanup events are propagated to the node holding the socket. You can use a shared event bus/message broker, a supported notification mechanism, or a distributed registry paired with a mechanism to send close commands to the owning node.

## 4. Linking WebSockets with the HTTP Session

To close the right connection, the application must know which WebSocket connection was opened from which HTTP session. Do not use the WebSocket session ID in place of the HTTP session ID; these are two distinct identifiers.

During the handshake, the browser sends the session cookie. The server can read the current `HttpSession` and store the session ID in handshake attributes. With STOMP, these attributes can be placed into message session attributes for handling in interceptors or registries.

An illustrative `HandshakeInterceptor`:

```java
import jakarta.servlet.http.HttpSession;
import org.springframework.http.server.ServerHttpRequest;
import org.springframework.http.server.ServerHttpResponse;
import org.springframework.http.server.ServletServerHttpRequest;
import org.springframework.web.socket.WebSocketHandler;
import org.springframework.web.socket.server.HandshakeInterceptor;

import java.util.Map;

public class HttpSessionIdHandshakeInterceptor
        implements HandshakeInterceptor {

    public static final String HTTP_SESSION_ID = "HTTP_SESSION_ID";

    @Override
    public boolean beforeHandshake(
            ServerHttpRequest request,
            ServerHttpResponse response,
            WebSocketHandler wsHandler,
            Map<String, Object> attributes) {

        if (!(request instanceof ServletServerHttpRequest servletRequest)) {
            return false;
        }

        HttpSession httpSession =
                servletRequest.getServletRequest().getSession(false);
        if (httpSession == null) {
            return false;
        }

        attributes.put(HTTP_SESSION_ID, httpSession.getId());
        return true;
    }

    @Override
    public void afterHandshake(
            ServerHttpRequest request,
            ServerHttpResponse response,
            WebSocketHandler wsHandler,
            Exception exception) {
        // No additional handling needed in this minimal example.
    }
}
```

The example uses `jakarta.servlet`, matching modern Spring Framework/Spring Boot releases; projects on older Servlet APIs may require the `javax.servlet` package. This is an example for a custom handshake, not a requirement to write your own interceptor if Spring Session WebSocket integration already manages it.

The session ID is sensitive data. Keep it only in memory/registries or required internal metadata; never place it in URLs, message bodies sent to clients, logs, or metric labels.

## 5. Using Spring Session's Built-in WebSocket Support

Spring Session includes WebSocket integration for STOMP/WebSocket applications. This integration can:

- Bind HTTP session information to the WebSocket/STOMP session during handshake and connect.
- Track the relationship between the HTTP session and WebSocket connections.
- Update session access time when messages arrive, depending on interceptors and configuration.
- Listen for session destroyed events to close associated WebSocket connections.
- Clean up the registry when WebSockets disconnect.

In versions providing `AbstractSessionWebSocketMessageBrokerConfigurer`, this configuration class registers the required Spring Session components for the WebSocket message broker. In newer versions, configuration APIs may change or be replaced by other components; follow the guidance for your exact version rather than copying deprecated or removed classes.

Configuration pattern following the classic API style:

```java
@Configuration
@EnableWebSocketMessageBroker
public class WebSocketConfig
        extends AbstractSessionWebSocketMessageBrokerConfigurer<WebSocketMessageBrokerConfigurer> {

    @Override
    protected void configureStompEndpoints(StompEndpointRegistry registry) {
        registry.addEndpoint("/ws");
    }

    @Override
    public void configureMessageBroker(MessageBrokerRegistry registry) {
        registry.enableSimpleBroker("/topic", "/queue");
        registry.setApplicationDestinationPrefixes("/app");
    }
}
```

The snippet merely illustrates where session-aware WebSocket integration fits in versions having this API; generic signatures and hooks may differ by version. If Spring Session already provides `WebSocketRegistryListener` and the corresponding interceptor, do not create a second registry doing the same job without clearly defining ownership and cleanup ordering.

With raw WebSocket handlers or architectures not using STOMP, a custom registry may be needed. Whether using built-in integration or managing it yourself, the core requirement remains mapping an HTTP session ID to a set of WebSocket connections and closing that set when receiving the event.

## 6. Registry Mapping Session IDs to WebSocket Connections

If managing it yourself, the data structures might be:

```java
Map<String, Set<WebSocketSession>> connectionsByHttpSessionId;
Map<String, String> httpSessionIdByWebSocketId;
```

The first map helps locate all sockets when an HTTP session is destroyed. The second map helps quickly remove the link when a WebSocket disconnects. Connection sets must be thread-safe for concurrent additions/removals, such as using `ConcurrentHashMap` and concurrent sets.

Illustrative interface:

```java
public interface WebSocketConnectionRegistry {

    void register(String httpSessionId, WebSocketSession webSocketSession);

    void unregister(String webSocketSessionId);

    void closeByHttpSessionId(String httpSessionId, CloseStatus status);
}
```

Register the connection after the handshake succeeds and unregister it when the connection closes. When the session is destroyed:

```java
@Component
public class CloseSocketsOnSessionDestroyed {

    private final WebSocketConnectionRegistry registry;

    public CloseSocketsOnSessionDestroyed(WebSocketConnectionRegistry registry) {
        this.registry = registry;
    }

    @EventListener
    public void onSessionDestroyed(SessionDestroyedEvent event) {
        registry.closeByHttpSessionId(
                event.getSessionId(),
                new CloseStatus(1000, "HTTP session ended"));
    }
}
```

`WebSocketConnectionRegistry` is an application-implemented abstraction; Spring Session does not provide a bean with this name. When using built-in WebSocket integration, the corresponding listener/registry is already integrated and you do not need to rewrite this example.

## 7. Closing WebSocket Connections Properly

Closing connections should:

1. Take a snapshot of the connections currently bound to the session ID.
2. Remove mappings from the registry or mark them as closing to prevent duplicate handling.
3. Check that the connection is still open.
4. Send a close frame with an appropriate status/reason.
5. Record close errors if the transport has already dropped.
6. Remove any remaining mappings in a `finally` block.

Core loop example:

```java
for (WebSocketSession socket : sockets) {
    if (socket.isOpen()) {
        try {
            socket.close(new CloseStatus(1000, "HTTP session ended"));
        }
        catch (IOException ex) {
            // Log technical error with correlation ID; do not log session ID.
        }
    }
}
```

Close code `1000` indicates normal closure. The application may use application-specific codes within the range permitted by the WebSocket protocol if clients need to distinguish reasons, but never send sensitive information in the close reason.

Closing a connection can race with a thread currently sending a message. With STOMP or WebSocket handlers having multiple senders, use Spring's appropriate synchronization/concurrent decorator mechanisms to avoid unsafe concurrent frame writes. Do not hold a registry lock while waiting on I/O or performing potentially slow closes; take a snapshot first and close outside the lock.

Do not block the event loop in reactive applications. With Servlet/STOMP WebSockets, avoid letting bulk socket closures hold a global lock or stall the event listener handling other sessions.

## 8. Idempotent Cleanup and Preventing Registry Leaks

Session destruction events and WebSocket disconnects can arrive almost simultaneously. For instance, the browser closed the tab right before the session expired. The listener may receive the event after the connection has already been removed from the registry.

Therefore:

- `unregister` must be safe if the connection was already removed.
- `closeByHttpSessionId` must tolerate a session ID no longer in the registry.
- Only close sockets that are still open.
- Clean up mappings in both directions.
- Do not retain references to `WebSocketSession` after disconnect.
- Have timeouts or reconciliation to catch orphaned mappings if events are lost.

An implementation should handle repeated operations without throwing critical errors. Duplicate events or repeated disconnects must not halt the listener thread or block cleanup of remaining connections.

Do not clear only the session-to-socket map while forgetting the socket-to-session map; that causes a memory leak. Conversely, do not retain session IDs in an unbounded map once sockets have closed.

## 9. Multi-Instance: Events Must Reach the Node Holding the Socket

In multi-instance systems, a WebSocket connection is usually held in memory on the node that received the handshake. Sessions may be stored in shared Redis/JDBC, yet the local socket registry is not automatically shared across JVMs.

For example:

- Alice's handshake hits node A; the socket lives in A's memory.
- Her logout request hits node B.
- B deletes the session from Redis.
- B receives `SessionDeletedEvent`, yet Alice's socket lives on A.

If the event is only published within B's `ApplicationContext`, a listener on B cannot close a socket residing on A. You need a mechanism to deliver notifications to node A or a distributed registry/command channel.

Implementation approaches:

1. **Event broadcast via Redis Pub/Sub or message broker:** every node holding WebSockets subscribes to the same topic and filters by session ID.
2. **Distributed registry with owner node:** store a `session ID -> node ID` mapping; when the session is destroyed, send a close command to the node owning the socket.
3. **Dedicated WebSocket gateway:** the gateway manages connections and receives revocation commands from the session/authentication service.

If using Spring Session Redis, keyspace notifications can be subscribed to by multiple instances depending on the listener container configuration and Redis deployment. However, do not assume every event type or every topology broadcasts reliably to every node. Verify with integration tests across at least two JVMs.

With JDBC, events emitted from a cleanup task on one node may stay solely within that node's context. If sockets reside on other nodes, a separate event bus/notification or another mechanism is required to relay the command. Do not rely on sticky sessions: logout requests and WebSocket connections can still be processed on different nodes.

## 10. Session Expiration Does Not Mean the Socket Times Out Automatically

A WebSocket connection does not automatically close merely because the session cookie expired. After the handshake, the browser does not resend cookies on every frame like standard HTTP requests. Without a lifecycle mechanism, a connection can outlive the HTTP session's idle timeout.

Some Spring Session integrations update `lastAccessTime` when WebSocket messages arrive. In that case, socket activity can keep the session alive longer; define the desired policy clearly:

- If WebSocket messages count as user activity, updating `lastAccessTime` may be appropriate.
- If only technical heartbeats are sent periodically, do not let heartbeats keep login alive indefinitely by default.
- If policy requires sessions to expire based on HTTP activity, separate heartbeats from business operations.
- If a session is actively revoked, the socket must close via event/command regardless of the most recent heartbeat.

Do not use WebSocket ping/pong as proof that the user is still authenticated or authorized. Ping/pong only checks connectivity at the transport layer.

## 11. SecurityContext and Message Permissions After Handshake

Spring Security typically resolves the principal at the handshake. With STOMP, the principal can be bound to the WebSocket session and used when processing messages. When `HttpSession` is destroyed, do not assume the principal bound to the socket vanishes on its own.

Closing the socket on `SessionDestroyedEvent` is part of revocation. Additionally, for sensitive operations:

- Enforce permissions at the message authorization layer.
- Do not trust a user ID or role sent by the client in the payload.
- Do not treat a principal captured at handshake as permanent authority if policy allows mid-session privilege revocation.
- If needed, check account status/security version before processing sensitive messages.
- After receiving close, the client must stop sending messages and clear related UI state.

A WebSocket message request that started processing right before the destroy event may still execute. If side effects must be prevented after revocation, check session/permission state at the business boundary before committing.

## 12. Event Timing, Errors, and Consistency

`SessionDestroyedEvent` is a cleanup signal, not a distributed transaction mechanism. There can be lag between when the session is deleted in the repository and when the listener closes the socket:

- Redis expiration notifications can arrive late.
- JDBC cleanup may run on a schedule.
- Message brokers can retry or temporarily lose connectivity.
- Listeners can encounter errors if the socket already closed or the node is shutting down.

Designs should tolerate events arriving duplicated, delayed, or missed under some failure modes:

- Idempotent listeners.
- Bounded retries for transient errors.
- Metrics for events received, sockets closed, close errors, and processing latency.
- Periodic reconciliation for orphaned socket mappings.
- Heartbeats/idle timeouts at the WebSocket layer to release abandoned connections.
- Permission checks in message handlers for sensitive operations.

Do not use an event listener as the sole place to perform critical, non-droppable business side effects. If connection closure must be durably tracked, write the revocation command to an outbox or durable queue and have workers/nodes process and acknowledge it.

## 13. Observability and Diagnostics

Useful metrics:

| Metric | Meaning |
| --- | --- |
| Open WebSocket connections | Track resources and detect orphaned sockets |
| Connections per node | Identify which nodes hold sockets |
| Session destroyed events received | Verify the repository event pipeline |
| Sockets closed after event | Measure cleanup effectiveness |
| Latency from event to close | Evaluate revocation responsiveness |
| Errors during close | Detect transport or concurrency problems |
| Mappings without matching sockets | Detect registry leaks |
| Event backlog/retries | Detect stalled brokers or listeners |

Logs should include correlation ID, node ID, event type, and count of affected connections. Never log session IDs, cookies, access tokens, principal secrets, or private message contents. If an event must be tied to a user, use an audit identifier compliant with data policy—never use the session ID as a metric label.

When investigating a socket that did not close:

1. Verify the session was actually deleted/expired in the repository.
2. Verify the repository emits the corresponding event under the current configuration.
3. Check whether the listener received the event.
4. Verify the registry holds the correct mapping between HTTP session and socket.
5. With multiple nodes, verify the event/close command reaches the node holding the socket.
6. Check close errors, executor saturation, and mapping cleanup.

## 14. Testing SessionDestroyedEvent and WebSocket Cleanup

Write integration tests using a real repository and real WebSocket server. Mocking events only tests listener logic; it does not prove Redis/JDBC emits events properly or that events reach the node owning the socket.

Important scenarios:

1. **Logout:** open a WebSocket with an authenticated session, log out over HTTP, and verify the server closes the linked socket.
2. **Expiration:** remain inactive past the idle timeout, wait for the repository to emit the event, and verify the socket closes.
3. **Admin revoke:** delete a session by principal from node B while the WebSocket resides on node A; verify A receives the close command.
4. **Multiple sockets per session:** open multiple connections from the same HTTP session and verify all close when the session is destroyed.
5. **Multiple sessions per principal:** delete one session and verify only that session's sockets close; other devices/sessions continue working.
6. **Disconnect before event:** client closes the socket first, then the event arrives; listener does not error and the registry does not leak.
7. **Duplicate events:** publish/deliver the same destroy event multiple times; cleanup remains idempotent.
8. **Delayed or lost events:** simulate broker/Redis notification disruption and verify reconciliation/timeout handles orphaned sockets.
9. **Concurrent messages:** send a message concurrently with session destruction; verify sensitive operations check state before side effects.
10. **Node shutdown:** close sockets belonging to the node before the application exits and clear the local registry.

With Redis, test keyspace notifications and the listener container in the test environment. With JDBC, test the cleanup job and event emission mechanism; if sockets on another node must close, test the distributed event path as well. Avoid long fixed `Thread.sleep` calls waiting for events; use latches, polling with timeouts, or `StepVerifier`/Awaitility as suited to the test type.

## 15. Common Pitfalls

- **Only deleting `HttpSession`:** open WebSockets can persist if there is no linked listener/registry.
- **Using the WebSocket session ID to look up the HTTP session:** the two IDs have different purposes and lifecycles.
- **Not registering disconnect cleanup:** the registry retains references to closed sockets.
- **Local-only registry in multi-instance setups:** events on node B cannot close sockets in node A's memory.
- **Assuming events fire at the exact TTL instant:** Redis/JDBC expiration detection can lag.
- **Disabling Redis keyspace notifications:** sessions can expire without listeners receiving events.
- **Closing sockets while holding a global lock:** one slow connection can block cleanup of others.
- **Assuming a close frame cancels an in-flight request:** an already-started message handler may keep running; enforce permissions at the business boundary.
- **Letting heartbeats keep sessions alive unintentionally:** separate technical traffic from user activity.
- **Writing session IDs to logs:** exposes identifiers usable to hijack sessions.
- **Treating event listeners as durable queues:** events can be delayed, duplicated, or lost depending on repository/broker failure modes.

## 16. Implementation Checklist

Before releasing, confirm:

- [ ] Spring Session WebSocket integration appropriate for your version is enabled, or a clear custom registry is in place.
- [ ] Every WebSocket connection is linked to the proper HTTP session ID.
- [ ] `SessionDestroyedEvent` is handled for both deleted and expired sessions.
- [ ] Redis keyspace notifications or the JDBC cleanup/event pipeline is configured and tested.
- [ ] Disconnects always remove mappings from the registry.
- [ ] The destroy listener closes all sockets bound to the session and operates idempotently.
- [ ] Multi-instance events/commands reach the node holding the socket.
- [ ] Closing does not hold a global lock and does not block a reactive event loop.
- [ ] Heartbeats do not inadvertently extend sessions against policy.
- [ ] Message handlers check permissions for sensitive operations.
- [ ] Metrics exist for events, close latency, connection counts, and registry leaks.
- [ ] Logout, expiration, admin revocation, delayed/duplicate events, and multi-node setups have been tested.
- [ ] Logs contain no session IDs, cookies, or tokens.

## 17. Self-Check Knowledge

You have mastered this lesson if you can answer:

- Why does deleting a session not automatically close an open WebSocket?
- How does `SessionDestroyedEvent` differ from `SessionDeletedEvent` and `SessionExpiredEvent`?
- Why is it necessary to map HTTP session IDs to WebSocket connection IDs?
- How does Spring Session WebSocket integration help track and close sockets?
- How do Redis keyspace notifications and JDBC cleanup affect when events are emitted?
- Why can a local listener on node B not directly close a socket residing on node A?
- Why must cleanup be idempotent and remove mappings on disconnect?
- Why does closing a socket not halt an already-running message handler?
- What must be tested to confirm logout or expiration closes the right sockets across multiple instances?

`SessionDestroyedEvent` provides the signal for an application to clean up resources tied to a terminated session. To close WebSockets properly, link connections to the HTTP session, receive repository events, route close actions to the node holding the socket, and clean up the registry safely when events arrive late or duplicated. Spring Session's WebSocket integration handles many parts of this workflow; use the API matching your project's version and test event propagation across your actual topology instead of assuming deleting a session automatically closes every socket.
