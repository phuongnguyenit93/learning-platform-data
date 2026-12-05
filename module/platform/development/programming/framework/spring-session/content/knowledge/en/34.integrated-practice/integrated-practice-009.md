# Integrating WebSocket and Testing Expiration and Logout

A Spring application may use HTTP for login, profiles, and regular actions while using WebSocket/STOMP for chat, notifications, or live updates. In that setup, the same user can keep sending and receiving WebSocket messages without making any new HTTP requests. If the session is only refreshed by HTTP traffic, `HttpSession` may hit its inactivity timeout even while the WebSocket connection remains open.

Spring Session integrates with Spring WebSocket to associate the HTTP session during the handshake, update last-access time when clients send STOMP messages, and close WebSocket connections bound to a session when that session is destroyed. This keeps sessions alive while users are actively interacting over WebSocket and disconnects them upon logout or session expiration.

This practice focuses on Spring Session on the Servlet stack combined with Spring WebSocket/STOMP. The critical parts are understanding the handshake flow, inbound messages, `SessionDestroyedEvent`, Redis event configuration, and how to test logout/expiration. Spring Session's automatic integration does not apply directly to raw JSR-356 or arbitrary custom WebSocket implementations.

## 1. Why Must WebSocket Coordinate with Spring Session?

### 1.1. HTTP Sessions and WebSockets Have Different Lifecycles

Browsers typically log in over HTTP, receive a session ID cookie, and then open a WebSocket connection to the server. The cookie is sent during the HTTP upgrade handshake. Once the handshake succeeds, the WebSocket connection stays open long-term, and subsequent frames/messages are not new HTTP requests.

If the application updates `lastAccessedTime` only when processing HTTP requests, a user actively chatting can lose their session despite ongoing activity. Conversely, if the WebSocket is not closed when a session is revoked, a logged-out user can keep an authenticated connection open.

Spring Session solves both problems by:

- Attaching the current Spring Session to the WebSocket session during the handshake.
- Updating last-access time when receiving configured inbound STOMP message types from the client.
- Tracking WebSocket connections by Spring Session ID.
- Closing associated WebSocket connections when Spring Session emits a session destruction event.

### 1.2. Overall Flow

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as Spring Security / Session Filter
    participant W as WebSocket + STOMP
    participant R as Spring Session Repository
    B->>S: HTTP login
    S->>R: Save HttpSession / SecurityContext
    S-->>B: Set-Cookie: SESSION=...
    B->>W: HTTP Upgrade /ws + Cookie
    W->>R: Associate session ID with WebSocket
    W-->>B: WebSocket established
    B->>W: STOMP MESSAGE /app/activity
    W->>R: Update lastAccessedTime
    B->>S: POST /logout + Cookie
    S->>R: Invalidate / delete session
    R-->>W: SessionDestroyedEvent
    W-->>B: Close WebSocket connection
```

A session destruction event can come from logout or expiration. How quickly the connection closes after expiration depends on the repository, event notifications, and cleanup tasks; do not test by demanding the socket close at the exact millisecond of TTL.

## 2. Scope of Supported Spring Session Integration

Spring Session WebSocket integration works with Spring WebSocket support, specifically STOMP message broker integration. It does not integrate the same way with raw JSR-356 because JSR-356 provides no hook for Spring Session to intercept inbound messages and refresh sessions per message.

Core components include:

| Component | Role |
|---|---|
| `AbstractSessionWebSocketMessageBrokerConfigurer` | Configures the STOMP broker and registers Spring Session WebSocket infrastructure automatically |
| `SessionRepositoryMessageInterceptor` | Acts as `HandshakeInterceptor` and `ChannelInterceptor`; binds session to WebSocket and updates last-access time on eligible inbound messages |
| `WebSocketConnectHandlerDecoratorFactory` | Enriches connection events with WebSocket connection info for lifecycle management |
| `WebSocketRegistryListener` | Tracks the Spring Session ID to WebSocket connection mapping and closes connections upon receiving `SessionDestroyedEvent` |
| `SessionDestroyedEvent` | Base event for cleaning up session-bound resources; can be `SessionDeletedEvent` or `SessionExpiredEvent` |

Do not manually register duplicate interceptors when already extending `AbstractSessionWebSocketMessageBrokerConfigurer`, unless there is an explicit customization requirement. Duplicate registration can update sessions multiple times or complicate diagnostics.

## 3. Configuring Spring Session and WebSocket/STOMP

### 3.1. Choosing a Repository That Emits Session Events

To close WebSockets when a session is deleted or expires, the repository must emit `SessionDestroyedEvent`. With Redis, use the indexed repository that supports events. The basic `RedisSessionRepository` does not emit session events; `RedisIndexedSessionRepository` supports `SessionDeletedEvent` and `SessionExpiredEvent`.

Servlet Redis configuration example:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisIndexedHttpSession;

@Configuration
@EnableRedisIndexedHttpSession(
    maxInactiveIntervalInSeconds = 60,
    redisNamespace = "chat:session"
)
public class SessionConfiguration {
}
```

In this example, the session idle timeout is 60 seconds for testing convenience. Production should select timeouts matching security and UX requirements. If using Spring Boot auto-configuration, select the `indexed` Redis repository type via the matching property for your Boot line; never let the application accidentally fall back to a default repository that does not emit events.

With `@EnableRedisHttpSession`, the option `enableIndexingAndEvents = true` also selects the indexed repository. Do not declare multiple Redis session configuration annotations on the same application.

### 3.2. Configuring STOMP Endpoints with Spring Session

Instead of merely implementing `WebSocketMessageBrokerConfigurer`, extend `AbstractSessionWebSocketMessageBrokerConfigurer<Session>`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.Session;
import org.springframework.session.web.socket.config.annotation.AbstractSessionWebSocketMessageBrokerConfigurer;
import org.springframework.web.socket.config.annotation.EnableWebSocketMessageBroker;
import org.springframework.web.socket.config.annotation.MessageBrokerRegistry;
import org.springframework.web.socket.config.annotation.StompEndpointRegistry;

@Configuration
@EnableWebSocketMessageBroker
public class WebSocketConfiguration
        extends AbstractSessionWebSocketMessageBrokerConfigurer<Session> {

    @Override
    protected void configureStompEndpoints(StompEndpointRegistry registry) {
        registry.addEndpoint("/ws")
            .setAllowedOriginPatterns("https://app.example.com");
    }

    @Override
    public void configureMessageBroker(MessageBrokerRegistry registry) {
        registry.enableSimpleBroker("/topic", "/queue");
        registry.setApplicationDestinationPrefixes("/app");
    }
}
```

The notable difference is the endpoint method named `configureStompEndpoints`. The superclass configuration automatically adds:

1. `SessionRepositoryMessageInterceptor` as a handshake interceptor to store the associated session in WebSocket attributes.
2. `SessionRepositoryMessageInterceptor` as an inbound channel interceptor to update last-access time and block messages if the session has expired.
3. `WebSocketConnectHandlerDecoratorFactory` so connection events carry the WebSocket session.
4. `WebSocketRegistryListener` to track connections and close them when the session is destroyed.

`setAllowedOriginPatterns` must be restricted to real frontend origins. Never use broad wildcards for cookie-authenticated applications.

### 3.3. Required Dependencies

For a Spring Boot Servlet application, typical dependencies include:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-websocket</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.session</groupId>
    <artifactId>spring-session-data-redis</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-redis</artifactId>
</dependency>
```

Dependency versions should be managed by the Spring Boot BOM. If the application uses JDBC for sessions, replace the Redis module with `spring-session-jdbc` and configure a `DataSource`. However, carefully review the JDBC repository's session event limitations in a later section.

## 4. How Inbound STOMP Messages Refresh the Session

### 4.1. Handshake Associates the Session ID

When the browser sends an HTTP upgrade request with the session cookie, the Spring Session filter reads the cookie and restores `HttpSession`. `SessionRepositoryMessageInterceptor` at handshake time captures the Spring Session ID and attaches the necessary info to the WebSocket session's attributes.

After the handshake succeeds, STOMP messages do not carry new HTTP cookies. The interceptor uses the attached info to look up the session in the repository and update its last-access time.

### 4.2. Which Messages Count as Activity

By default, `SessionRepositoryMessageInterceptor` updates last-access time for these inbound STOMP message types:

- `CONNECT`
- `MESSAGE`
- `SUBSCRIBE`
- `UNSUBSCRIBE`

When the session has expired, the interceptor prevents matching messages from continuing into the message channel. This avoids processing a new operation under an invalid session.

### 4.3. Outbound Messages Do Not Refresh the Session

Messages from the server to the browser do not prove the user is active. If a dashboard continuously receives market data or background notifications while the user sends no messages, the session can still hit its idle timeout.

This is intentional: only client-initiated activity demonstrates the user is still using the application. Never extend sessions solely because the server is broadcasting data.

### 4.4. Heartbeats Are Not Equivalent to User Activity

STOMP/WebSocket heartbeats detect dead connections or proxy disconnects. Transport-level heartbeats are not necessarily STOMP `MESSAGE` frames processed by `SessionRepositoryMessageInterceptor`. Do not rely on heartbeats to refresh sessions without verifying your exact version and client behavior.

If the product wants an actively interacting user to keep the session alive, send an application-level activity message to a protected destination such as `/app/activity` at a reasonable interval. The server must rate-limit and authenticate the message; do not allow clients to ping endlessly to keep sessions alive forever.

### 4.5. Activity Message Example

```java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;

@Controller
public class ActivityController {

    @MessageMapping("/activity")
    public void activity() {
        // Inbound STOMP MESSAGE has already been handled by the Spring Session interceptor.
        // You can record activity metrics; no need to manually update lastAccessedTime.
    }
}
```

The client sends a STOMP `SEND` to `/app/activity`. The interceptor runs before the handler, so the session's last-access time is updated by Spring Session integration. Do not call the repository manually to refresh the session when integration already handles it.

## 5. Redis Expiration Events and Closing WebSockets

### 5.1. Session Destruction Events

Both `SessionDeletedEvent` and `SessionExpiredEvent` are subtypes of `SessionDestroyedEvent`:

- `SessionDeletedEvent`: the session was explicitly deleted, e.g., logout or administrative revocation.
- `SessionExpiredEvent`: the session exceeded its inactivity timeout.

`WebSocketRegistryListener` receives `SessionDestroyedEvent` and closes WebSocket connections mapped to that session ID. This ensures connections do not remain open after the authenticated session is destroyed.

### 5.2. You Must Use the Redis Indexed Repository

With Redis, configure a repository supporting events, such as `@EnableRedisIndexedHttpSession` or `@EnableRedisHttpSession(enableIndexingAndEvents = true)`. The default `RedisSessionRepository` does not emit session lifecycle events, so it will not automatically close WebSockets on events.

The Boot property is typically `spring.session.redis.repository-type=indexed` in some Boot 3 lines and `spring.session.data.redis.repository-type=indexed` in Boot 4. Check the exact property prefix for your version.

### 5.3. Redis Keyspace Notifications

Spring Session Redis listens to keyspace notifications to detect deleted or expired session keys. With self-managed Redis, required event flags typically include keyevent, generic, and expired, for example:

```bash
redis-cli CONFIG SET notify-keyspace-events Egx
```

In standard Spring Session setups, registering listeners and instructing Redis to enable notifications happen automatically with the indexed repository. On managed Redis or hardened environments blocking `CONFIG` commands, configure notifications in the service's control plane and declare:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.session.data.redis.config.ConfigureRedisAction;

@Bean
ConfigureRedisAction configureRedisAction() {
    return ConfigureRedisAction.NO_OP;
}
```

The `ConfigureRedisAction.NO_OP` bean only disables Spring Session from sending Redis config commands itself. It does not enable keyspace notifications on its own. Administrators must ensure Redis has the proper event configuration enabled.

### 5.4. Expiration Events Do Not Arrive at the Exact Millisecond of TTL

Redis does not guarantee key expiration events fire at the exact moment TTL reaches 0. Spring Session also runs background cleanup mechanisms to process expired sessions and related data. Therefore, a 60-second session timeout does not mean the WebSocket will close at exactly second 60.

Tests should wait within a deadline that leaves headroom for Redis events and cleanup tasks. Meanwhile, subsequent STOMP requests must still be rejected by the interceptor once the repository deems the session expired.

## 6. HTTP Logout While WebSocket Remains Open

### 6.1. Logout Must Destroy the Server-Side Session

When a user logs out over HTTP, Spring Security should perform all of:

- Clearing `SecurityContext`.
- Invalidating `HttpSession`.
- Deleting or expiring the browser cookie.
- Executing related logout handlers such as remember-me if used.

With session-backed authentication, server-side invalidation is the signal that causes Spring Session to emit a session destruction event. Merely deleting the browser cookie without invalidating the session does not guarantee the WebSocket connection closes.

### 6.2. Logout Flow

```mermaid
sequenceDiagram
    participant B as Browser
    participant Sec as Spring Security LogoutFilter
    participant Repo as Spring Session Redis
    participant Reg as WebSocketRegistryListener
    participant WS as WebSocket connection
    B->>Sec: POST /logout + Cookie + CSRF
    Sec->>Repo: Invalidate / delete session
    Repo-->>Reg: SessionDeletedEvent
    Reg->>WS: Close connection bound to session ID
    Sec-->>B: Logout response + expired cookie
    WS-->>B: WebSocket closed
```

### 6.3. WebSocket Disconnect Is Not Automatically a Logout

If a user closes a tab, loses network connectivity, or a proxy closes the WebSocket, the HTTP session can remain valid. That is not a logout by default. When the client reconnects, the browser can open a new WebSocket using the still-valid session cookie.

Do not delete the session on every `SessionDisconnectEvent` unless the product specifically requires logout on disconnect. A user may have multiple tabs or devices using separate sessions.

### 6.4. Disconnect Events Can Repeat

Spring WebSocket may emit `SessionDisconnectEvent` more than once for a single STOMP session in certain scenarios. Resource cleanup, presence updates, or online user counting must be idempotent. Do not decrement online user counts multiple times simply because a single connection emitted multiple disconnect events.

## 7. Security Configuration for Handshake and STOMP

### 7.1. Protecting the HTTP Handshake

The handshake is a protocol-upgrading HTTP request. When using session cookies, the request must pass through Spring Security and authenticate the principal via the active session. Allow only valid frontend origins; enable HTTPS and appropriate `Secure`, `HttpOnly`, and `SameSite` cookie flags.

Never place session IDs in query strings such as `ws://host/ws?sessionId=...`; URLs regularly appear in access logs, tracing, and monitoring tools. Use cookies or an explicitly designed credential mechanism.

### 7.2. Authorizing Message Destinations

Successful authentication during the handshake does not mean every destination is permitted. Enforce authorization for:

- STOMP `CONNECT`.
- `SEND` to application destinations `/app/**`.
- `SUBSCRIBE` to `/topic/**` or `/queue/**`.
- Destinations carrying personal, tenant, or administrative data.

Never trust `userId`, `role`, or tenant headers supplied by clients in STOMP native headers. Use the Spring Security-authenticated `Principal` and enforce resource permissions on the server.

### 7.3. CSRF and Origin

With cookie-based authentication, both the WebSocket handshake and STOMP `CONNECT` must be protected per the Spring Security WebSocket model in use. Never disable CSRF globally to fix STOMP `CONNECT` errors; configure appropriate CSRF tokens for handshakes/messages and validate specific origins.

## 8. What Limitations Does the JDBC Repository Have with WebSocket Lifecycle?

### 8.1. `JdbcIndexedSessionRepository` Does Not Emit Session Events by Default

Unlike the Redis indexed repository, `JdbcIndexedSessionRepository` currently does not support publishing session events. Consequently, `WebSocketRegistryListener` does not automatically receive `SessionDeletedEvent`/`SessionExpiredEvent` from the JDBC repository to close connections the way Redis indexed does.

JDBC can still detect expired sessions when queried and has a cleanup job deleting expired rows. However, physical row deletion via cleanup does not automatically emit a `SessionDestroyedEvent` to the WebSocket registry.

### 8.2. Options When Using JDBC

If the application must close WebSockets immediately on logout or expiration, add a custom mechanism:

1. **Explicit logout:** before or during the logout flow, retrieve the verified session ID and send a close command for WebSockets bound to that session via the application's connection registry.
2. **Cross-node notification:** if WebSockets may reside on other nodes, publish an invalidation command via a broker/distributed topic so the node holding the connection closes the local socket.
3. **Expiration:** build a mechanism to detect expired sessions and broadcast close commands; do not assume JDBC cleanup emits events automatically.
4. **Message-path validation:** every sensitive inbound message must still verify the session/principal remains valid rather than relying solely on handshake-time authentication.

If closing WebSockets on session destruction is mandatory and you want built-in support, the Redis indexed repository is the better fit. If choosing JDBC for transactional or operational reasons, design and test a dedicated notification mechanism.

## 9. Multiple Instances and the WebSocket Connection Registry

### 9.1. Shared HTTP Sessions Do Not Automatically Migrate WebSocket Sockets

Shared Redis/JDBC allows an HTTP request on node B to restore a session created on node A. However, a WebSocket TCP connection is bound to a specific process; it cannot automatically migrate to another node.

`WebSocketRegistryListener` maintains a mapping to WebSocket connections managed by the current instance. When a session destruction event is delivered to nodes, each node must close its local connections bound to that session.

### 9.2. Redis Events Must Reach the Right Nodes

With the Redis indexed repository, verify all nodes register the appropriate listener and receive delete/expiration events. Pub/Sub provides immediate notification rather than a durable event log; a node disconnected when an event fires can miss the notification.

For high-security requirements, supplement with session validation during inbound message processing or distributed invalidation that recovers after reconnects. Never rely solely on an ephemeral event to grant long-lived authority to a connection.

### 9.3. Sticky Sessions Do Not Replace Shared Sessions and Invalidation

Sticky routing may keep the handshake and WebSocket on one node, yet an HTTP logout might hit another node. A shared repository lets that node delete the session; the event or distributed command must still reach the node holding the socket. Sticky sessions do not solve cross-node connection closure by themselves.

### 9.4. Node Crashes

If a node holding WebSocket connections crashes, TCP connections drop; clients must reconnect with backoff. The HTTP session may still exist in Redis. That does not mean the user logged out. Upon reconnect, the server must validate the active session and re-verify permissions.

## 10. WebSocket Integration Testing Examples

### 10.1. Test Objectives

An integration test suite should prove four behaviors:

1. HTTP login creates a session and returns a cookie.
2. WebSocket handshake sends back the cookie and authenticates.
3. Inbound STOMP messages refresh the session; mere outbound messages/heartbeats are not assumed to be user activity.
4. Logout or expiration destroys the session and closes the WebSocket connection when the repository supports session events.

### 10.2. Creating an HTTP Session and Extracting the Cookie

In tests, you can use a dedicated test endpoint to create a session or invoke real form login. Skeleton example with `TestRestTemplate`:

```java
ResponseEntity<Void> created = restTemplate.postForEntity(
    "/test/session", null, Void.class);

String setCookie = created.getHeaders().getFirst(HttpHeaders.SET_COOKIE);
assertNotNull(setCookie);

// Extract only the name=value pair; do not send Path/HttpOnly/SameSite back in the Cookie header.
String cookiePair = setCookie.split(";", 2)[0];
```

The test endpoint should create a session with `request.getSession(true)` and store a marker attribute. In full security tests, prefer real login so `SecurityContext` is stored just like in production.

### 10.3. Connecting STOMP Using the Received Cookie

```java
import java.util.concurrent.TimeUnit;
import org.springframework.http.HttpHeaders;
import org.springframework.messaging.simp.stomp.StompHeaders;
import org.springframework.messaging.simp.stomp.StompSession;
import org.springframework.messaging.simp.stomp.StompSessionHandlerAdapter;
import org.springframework.web.socket.WebSocketHttpHeaders;
import org.springframework.web.socket.client.standard.StandardWebSocketClient;
import org.springframework.web.socket.messaging.WebSocketStompClient;

WebSocketStompClient stompClient = new WebSocketStompClient(
    new StandardWebSocketClient());
stompClient.start();

WebSocketHttpHeaders handshakeHeaders = new WebSocketHttpHeaders();
handshakeHeaders.add(HttpHeaders.COOKIE, cookiePair);

StompSession stompSession = stompClient.connectAsync(
    "ws://localhost:" + port + "/ws",
    handshakeHeaders,
    new StompHeaders(),
    new StompSessionHandlerAdapter() {
    }
).get(5, TimeUnit.SECONDS);

assertTrue(stompSession.isConnected());

// After completing the test:
stompSession.disconnect();
stompClient.stop();
```

This snippet uses the modern `connectAsync` API of Spring's WebSocket client. In real tests, configure `TaskScheduler` and heartbeats if needed; shut down `WebSocketStompClient`/connections after tests to prevent thread and socket leaks.

### 10.4. Testing Session Keep-Alive via Inbound Messages

With a short test timeout, send STOMP `SEND` frames to `/app/activity` periodically before the idle timeout expires:

```java
stompSession.send("/app/activity", "activity");
```

After sending the message, wait longer than one initial timeout period and then call an HTTP endpoint checking the session with the old cookie. The session must remain valid if the inbound message updated last-access time.

The test must send messages from client to server. Merely subscribing and receiving server broadcasts does not prove the session was refreshed.

### 10.5. Testing Idle Expiration and Socket Closure

1. Create a session with a short idle timeout.
2. Connect WebSocket using the session cookie.
3. Send no inbound STOMP application messages for longer than the timeout.
4. Wait for the Redis expiration event/cleanup task within a generous deadline.
5. Verify the WebSocket client disconnects.
6. Send an HTTP request with the old cookie and verify no valid `Authentication`/session remains.

Do not assert the socket closes at the exact TTL second. Redis expiration notifications can lag; cleanup tasks have their own schedule. Use Awaitility or a latch with a sufficiently wide total timeout.

### 10.6. Testing Logout While the Socket Is Open

1. Create a session and connect STOMP.
2. Verify the WebSocket is connected.
3. Send an HTTP POST `/logout` with the session cookie and CSRF token if enabled.
4. Verify the logout response succeeds and the cookie is cleared/expired.
5. Wait until `stompSession.isConnected()` becomes `false`.
6. Send a subsequent HTTP request with the old cookie and verify the user is no longer logged in.

This test verifies that logout truly invalidates the server-side session and triggers the socket-closing event, rather than merely deleting the browser cookie.

### 10.7. Example Waiting for Socket Closure

```java
await()
    .atMost(Duration.ofSeconds(30))
    .until(() -> !stompSession.isConnected());
```

A 30-second deadline is only an example for explicit logout in a fast test environment. For expiration relying on Redis keyspace notifications/cleanup schedulers, choose a deadline matching the cleanup cycle and environment timing. If tests use the default JDBC repository, do not expect `WebSocketRegistryListener` to close sockets automatically upon session expiration.

## 11. Testing Redis Events and Real Configuration

### 11.1. Verifying the Indexed Repository

In integration tests, verify the application uses `RedisIndexedSessionRepository` or `repository-type=indexed`, not the basic `RedisSessionRepository`. If the repository does not emit events, logout tests may fail to close WebSockets even though the session was deleted from the store.

### 11.2. Verifying Keyspace Notifications

On a Redis test container, verify `notify-keyspace-events` includes the required flags. When using managed Redis, configure them through the service instead of granting the application `CONFIG` privileges. Never disable notifications and check only key TTL; doing so fails to verify the socket-closing event path.

### 11.3. Observing Events

You can add a listener solely to count/record events in tests:

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.context.event.EventListener;
import org.springframework.session.events.SessionDestroyedEvent;
import org.springframework.stereotype.Component;

@Component
public class SessionLifecycleProbe {

    private final AtomicInteger destroyedCount = new AtomicInteger();

    @EventListener
    public void onSessionDestroyed(SessionDestroyedEvent event) {
        this.destroyedCount.incrementAndGet();
    }

    public int destroyedCount() {
        return this.destroyedCount.get();
    }
}
```

This listener is strictly for observation. In production, never log raw session IDs or full session attributes. Events may fire multiple times in some scenarios; assertions should match semantics and handlers must be idempotent.

## 12. Common Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| WebSocket active yet HTTP session expires | No inbound STOMP messages refreshing last-access time | Inspect interceptor and send reasonable application activity messages |
| Client receives broadcasts yet session still expires | Outbound messages do not count as user activity | Do not rely on server broadcasts to keep sessions alive |
| WebSocket stays open on logout | Repository does not emit events, logout fails to invalidate, or listener misses event | Use indexed Redis repository, verify `SessionDestroyedEvent` and logout handler |
| WebSocket stays open after Redis session expires | Missing keyspace notifications or delayed event | Check `notify-keyspace-events`, cleanup task, and test deadlines |
| `SessionExpiredEvent` never appears | Using default non-indexed Redis repository | Select `RedisIndexedSessionRepository` |
| JDBC session expires yet socket stays open | `JdbcIndexedSessionRepository` does not publish session events | Add distributed close/expiration mechanism or choose Redis indexed |
| Heartbeats run yet session still expires | Heartbeats are not inbound application STOMP messages counted by interceptor | Send controlled activity messages or adjust idle timeout policy |
| Logout only deletes cookie | Server-side session still exists | Invalidate session and clear `SecurityContext` on server |
| WebSocket closes yet HTTP session stays valid | Client/network disconnect is not logout | Keep session until timeout or explicit logout |
| Node A logs out yet socket on B stays open | Event did not reach node holding socket or registry is local-only | Broadcast invalidation to all nodes and test cross-node |
| Disconnect handler runs twice | `SessionDisconnectEvent` can be emitted multiple times | Make cleanup/presence updates idempotent |
| Tests flake on timeouts | Events/cleanup do not occur at exact TTL | Use eventual assertions and deadlines with headroom |
| STOMP user can be spoofed | Trusting client-supplied `userId`/role headers | Use authenticated `Principal` and message authorization |

## 13. Production Deployment Checklist

- [ ] HTTP login creates a Spring Session and secure cookie.
- [ ] WebSocket handshake passes through Spring Security and uses the same session cookie.
- [ ] Only known frontend origins are allowed.
- [ ] Spring WebSocket/STOMP support is used where automatic Spring Session integration is needed.
- [ ] `AbstractSessionWebSocketMessageBrokerConfigurer<Session>` is configured properly.
- [ ] Redis uses the indexed repository if session lifecycle events are needed.
- [ ] Redis Keyspace Notifications are enabled properly and monitored.
- [ ] Inbound STOMP messages are checked and update session last-access time.
- [ ] Outbound messages or heartbeats are not assumed to be user activity by default.
- [ ] Logout invalidates the server-side session and clears `SecurityContext`.
- [ ] `SessionDestroyedEvent` triggers closing WebSocket connections.
- [ ] JDBC has a dedicated socket-closing mechanism if expiration events are needed, since the default repository does not emit session events.
- [ ] Every node can receive invalidation signals for sockets it holds.
- [ ] Disconnect handling is idempotent.
- [ ] Message destinations are authorized by `Principal` and resource.
- [ ] Integration tests cover activity refresh, idle expiry, logout, multi-node, and Redis events.
- [ ] Cookies, session IDs, and raw tokens are never logged.

## 14. Complete Practice Workflow

1. Configure Spring Session Redis indexed with a short idle timeout in the test profile.
2. Configure WebSocket/STOMP using `AbstractSessionWebSocketMessageBrokerConfigurer<Session>`.
3. Create an HTTP test endpoint to establish a session and store a marker.
4. Capture the cookie from the first HTTP response.
5. Use `WebSocketStompClient` to open a handshake with that cookie.
6. Send inbound STOMP messages and verify the session stays refreshed.
7. Stop inbound messages, wait for the session to expire, and verify the WebSocket closes.
8. Create a new session, open a WebSocket, and call HTTP logout.
9. Verify the session is invalidated, the cookie expires, and the WebSocket closes.
10. Repeat with two nodes sharing Redis to verify the close event reaches the node holding the connection.
11. If using JDBC, implement and test a dedicated socket-closing command mechanism for logout/expiration.
12. Measure latency from session destruction to WebSocket closure and alert when events/cleanup lag.

Spring Session and WebSocket must coordinate at handshake time, upon receiving messages, and upon session destruction. Inbound STOMP messages can extend idle timeouts; outbound messages and heartbeats should not be assumed to represent user activity without verification. Upon logout or expiration, the repository must emit a session destruction event so `WebSocketRegistryListener` closes the socket. The Redis indexed repository supports this event when keyspace notifications are configured; the default JDBC repository does not publish session events, requiring a custom socket-closing mechanism. Testing must cover the HTTP session, STOMP connection, and socket closure on the node actually holding the connection.

## References

- [Spring Session — WebSocket Integration](https://docs.spring.io/spring-session/reference/web-socket.html)
- [Spring Session — Detailed WebSocket Guide](https://docs.spring.io/spring-session/reference/guides/boot-websocket.html)
- [Spring Session — Redis Configuration and Session Events](https://docs.spring.io/spring-session/reference/configuration/redis.html)
- [Spring Session — API Documentation and Session Events](https://docs.spring.io/spring-session/reference/api.html)
- [Spring Session — JDBC Repository](https://docs.spring.io/spring-session/reference/configuration/jdbc.html)
- [Spring Framework — STOMP Events](https://docs.spring.io/spring-framework/reference/web/websocket/stomp/application-context-events.html)
- [Spring Framework — WebSocket/STOMP Monitoring](https://docs.spring.io/spring-framework/reference/web/websocket/stomp/stats.html)
- [Spring Framework — STOMP Client](https://docs.spring.io/spring-framework/reference/web/websocket/stomp/client.html)
