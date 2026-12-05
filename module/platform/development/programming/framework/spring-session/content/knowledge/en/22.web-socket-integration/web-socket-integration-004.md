# HandshakeInterceptor and Linking Sessions to Open Connections

When a browser opens a WebSocket connection, it begins with an HTTP handshake. If the user is already logged in with a Spring session, the handshake request typically carries the session cookie. The application can use `HandshakeInterceptor` to inspect the request before upgrading the connection, retrieve authentication information from the request already processed by Spring Security, and place certain required attributes into the new `WebSocketSession`.

Linking the HTTP session with the WebSocket connection helps the application know which connections belong to which login session. Consequently, when the user logs out, the session is revoked, or security policies change, the application can locate and close the corresponding connections. This linking must be designed explicitly because the lifecycles of an HTTP session and a WebSocket connection differ: a session can expire while the socket remains open, and a single session can open multiple tabs and create multiple connections.

In `SPRING_SESSION`, Spring Session stores session state via Redis/JDBC so multiple instances can share it. `HandshakeInterceptor` is a Spring WebSocket integration point in the Servlet stack; it does not automatically turn WebSocket into a long-lived HTTP session, nor does it automatically close sockets when a session is deleted. This lesson presents the handshake, how to pass minimal metadata, connection registries, handling logout/expiration, and limitations when running multiple instances.

## 1. Lifecycle of a WebSocket Handshake

A WebSocket begins with an HTTP request carrying headers requesting a protocol upgrade. The server inspects the request and, if accepted, returns a `101 Switching Protocols` response. Afterward, data is exchanged over the WebSocket connection rather than creating a new HTTP request for each message.

Overview flow when the application uses Spring Session:

1. The browser sends a handshake request to the WebSocket endpoint, including the session cookie if the cookie matches domain/path/SameSite rules.
2. The Servlet filter chain runs; `SessionRepositoryFilter` can restore `HttpSession` from Redis/JDBC.
3. Spring Security determines the principal and permissions for the handshake request.
4. `HandshakeInterceptor.beforeHandshake` inspects the request and can copy required metadata into the attributes map.
5. Spring WebSocket completes the handshake and creates the `WebSocketSession`.
6. The handler receives `afterConnectionEstablished` and registers the connection in the application's registry.
7. While the socket is open, the handler processes frames/messages and checks permissions per policy.
8. When the socket closes, the handler cleans up the registry; when the HTTP session logs out or expires, the application can proactively close linked sockets.

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as Servlet Filter Chain
    participant I as HandshakeInterceptor
    participant H as WebSocket Handler
    participant R as Spring Session Redis/JDBC
    B->>F: HTTP Upgrade + session cookie
    F->>R: Restore HttpSession
    R-->>F: Session and attributes
    F->>I: beforeHandshake(request, attributes)
    I-->>F: Accept and attach metadata
    F-->>B: 101 Switching Protocols
    B->>H: WebSocket connection established
    H->>H: Register connection <-> session link
    Note over B,H: Exchange WebSocket frames
    H->>H: Close and unregister when connection ends
```

The interceptor runs during the handshake. It does not run again for each WebSocket frame. Messages after the connection opens must be protected at the corresponding message handler or channel security layer.

## 2. What Does HandshakeInterceptor Provide?

Spring Framework defines `HandshakeInterceptor` with two main callbacks:

```java
public interface HandshakeInterceptor {
    boolean beforeHandshake(
            ServerHttpRequest request,
            ServerHttpResponse response,
            WebSocketHandler wsHandler,
            Map<String, Object> attributes) throws Exception;

    void afterHandshake(
            ServerHttpRequest request,
            ServerHttpResponse response,
            WebSocketHandler wsHandler,
            Exception exception);
}
```

- `beforeHandshake`: runs before the handshake completes. Return `true` to proceed; return `false` to reject the handshake. It can read the request, check conditions, and write data into `attributes`.
- `afterHandshake`: called after the handshake succeeds or fails to perform post-processing or record the outcome. This is not a callback when the WebSocket connection closes.

The `attributes` map is transferred to `WebSocketSession.getAttributes()` on the newly created connection. Data in the map is a snapshot/metadata of the connection at handshake time, not a live reference to `HttpSession`. Changing an attribute in the HTTP session afterward does not automatically update the WebSocket session's map.

`HandshakeInterceptor` should not be used to store the entire `HttpSession` object, `SecurityContext`, cookies, or request headers in WebSocket attributes. Only transfer the minimal values the handler needs, such as an internal user ID and a non-credential session-link identifier.

## 3. Obtaining the Current HttpSession Without Creating a New Session

In the Servlet stack, the handshake request can be wrapped by `ServletServerHttpRequest`. You can obtain `HttpServletRequest` and call `getSession(false)` to retrieve an existing session without creating a new one.

```java
public void inspectHandshakeRequest(ServerHttpRequest request) {
    if (request instanceof ServletServerHttpRequest servletRequest) {
        HttpServletRequest httpRequest = servletRequest.getServletRequest();
        HttpSession session = httpRequest.getSession(false);
        // session == null means the request does not have an HttpSession yet.
    }
}
```

If no session exists, you should not automatically call `getSession(true)` inside the interceptor just to allow the WebSocket. Doing so can create unintended anonymous sessions, bloat the session store, and leave connections without an authenticated identity. If the endpoint requires a logged-in user, reject the handshake when there is no valid session/principal.

Not every `ServerHttpRequest` is a `ServletServerHttpRequest`. If the application runs on WebFlux, this is not the corresponding integration model; WebFlux has its own handshake service and reactive `WebSocketHandler`. Do not cast the request or use Servlet `HttpSession` in WebFlux.

## 4. A Stable Link Between the HTTP Session and WebSocket Connection

A simple approach is storing the session ID in WebSocket attributes. However, the session ID is a sensitive credential and can change when Spring Security performs session fixation protection. Do not copy the raw session ID into message payloads, logs, or clients. A better design is to generate a random server-side **session-link ID**, store it in the HTTP session after successful authentication, and pass this ID into WebSocket attributes.

The session-link ID is only used internally to link a session to sockets; it does not replace the session ID, is never accepted as a credential, and is never sent to the browser. It can survive a session ID change if attributes are migrated with the session.

Example of initializing the link after a successful login:

```java
public void ensureSessionLink(HttpServletRequest request) {
    HttpSession session = request.getSession(true);
    if (session.getAttribute("app.ws.session-link") == null) {
        session.setAttribute(
                "app.ws.session-link",
                UUID.randomUUID().toString());
    }
}
```

Call this method from an authentication success handler or a trusted post-authentication session registration step. If the application supports session migration, verify that the link attribute is preserved per policy. Do not derive the link ID from the session ID, username, or timestamp, as those values are not suitable random identifiers.

If you do not want to store an extra attribute, you can use the session ID as an internal key in a server-side registry, but you must handle session ID rotation and ensure the value never leaves the server or appears in logs. Whichever approach you choose, the registry must have an update rule when session fixation protection changes the ID.

## 5. Writing a HandshakeInterceptor to Validate and Transfer Metadata

The following example only accepts handshakes from an authenticated user who has an existing session and an assigned session-link ID:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import org.springframework.http.server.ServerHttpRequest;
import org.springframework.http.server.ServerHttpResponse;
import org.springframework.http.server.ServletServerHttpRequest;
import org.springframework.web.socket.WebSocketHandler;
import org.springframework.web.socket.server.HandshakeInterceptor;

public final class SessionLinkHandshakeInterceptor
        implements HandshakeInterceptor {

    public static final String USER_ID = "app.ws.user-id";
    public static final String SESSION_LINK = "app.ws.session-link";

    @Override
    public boolean beforeHandshake(
            ServerHttpRequest request,
            ServerHttpResponse response,
            WebSocketHandler wsHandler,
            Map<String, Object> attributes) {

        if (!(request instanceof ServletServerHttpRequest servletRequest)) {
            return false;
        }

        HttpServletRequest httpRequest = servletRequest.getServletRequest();
        HttpSession httpSession = httpRequest.getSession(false);
        Principal principal = httpRequest.getUserPrincipal();

        if (httpSession == null || principal == null) {
            return false;
        }

        Object linkId = httpSession.getAttribute("app.ws.session-link");
        if (!(linkId instanceof String sessionLinkId)
                || sessionLinkId.isBlank()) {
            return false;
        }

        attributes.put(USER_ID, principal.getName());
        attributes.put(SESSION_LINK, sessionLinkId);
        return true;
    }

    @Override
    public void afterHandshake(
            ServerHttpRequest request,
            ServerHttpResponse response,
            WebSocketHandler wsHandler,
            Exception exception) {
        // Record handshake result metrics/logs; do not log cookies or session IDs.
    }
}
```

This is an example for the Servlet stack. Add imports for `java.security.Principal`, `java.util.Map`, and `HttpSession`/`HttpServletRequest` matching the Servlet namespace used by your application (`jakarta.servlet` in modern Spring; older projects may use `javax.servlet`). The interceptor reads the principal from the request already processed by Spring Security; do not trust a `userId` in a query string or arbitrary header.

`principal.getName()` should only be used as a user identifier if it is the system's canonical name. With multiple tenants/issuers or mutable usernames, map the principal to an immutable internal user ID. Do not store the `Authentication` object or credentials in the map.

### 5.1. Registering the Interceptor

```java
@Configuration
@EnableWebSocket
public class WebSocketConfiguration implements WebSocketConfigurer {

    private final SessionLinkHandshakeInterceptor interceptor;
    private final ChatWebSocketHandler handler;

    public WebSocketConfiguration(
            SessionLinkHandshakeInterceptor interceptor,
            ChatWebSocketHandler handler) {
        this.interceptor = interceptor;
        this.handler = handler;
    }

    @Override
    public void registerWebSocketHandlers(WebSocketHandlerRegistry registry) {
        registry.addHandler(handler, "/ws/chat")
                .addInterceptors(interceptor)
                .setAllowedOrigins("https://app.example.com");
    }
}
```

The allowed origins list must contain the actual permitted origins. Do not use `*` for endpoints authenticated with session cookies. Standard HTTP CORS configuration does not replace `Origin` checking for the WebSocket handshake.

## 6. Using Built-in HttpSessionHandshakeInterceptor When Appropriate

Spring provides `HttpSessionHandshakeInterceptor`, which can copy attributes from the HTTP session into WebSocket session attributes. It can be configured to copy all attributes or only selected attribute names, and has options related to copying the session ID depending on the version.

Example specifying allowed attributes to copy:

```java
HttpSessionHandshakeInterceptor interceptor =
        new HttpSessionHandshakeInterceptor(
                List.of("app.ws.session-link", "app.user.display-name"));
```

Check the exact constructors and API for your Spring Framework version. If using the built-in interceptor, include only the attributes genuinely needed. Do not enable copy-all in applications storing `SecurityContext`, CSRF tokens, saved requests, access tokens, or substantial sensitive session data.

The built-in interceptor helps transfer attributes; it does not replace authorization, origin validation, or a connection registry. Nor does it automatically close the WebSocket when the HTTP session is deleted.

## 7. Distinguishing HttpSession, WebSocketSession, and Principal

These three concepts have distinct lifecycles and purposes:

| Object | Represents | Lifecycle |
|---|---|---|
| Servlet/Spring Session `HttpSession` | The browser or client's HTTP session | Can span multiple HTTP requests, expire, or be invalidated |
| `WebSocketSession` | A specific WebSocket connection | Exists from handshake success until the socket closes |
| `Principal` | The caller's authenticated identity | Attached to the request/connection via security integration; not a session ID |

One HTTP session can open multiple WebSocket connections, such as across multiple tabs or windows. One principal can have multiple HTTP sessions from multiple devices. Thus, the relationship is typically:

```text
Principal
  ├── HTTP session A
  │     ├── WebSocket connection 1 (tab A)
  │     └── WebSocket connection 2 (tab B)
  └── HTTP session B
        └── WebSocket connection 3 (phone)
```

`WebSocketSession.getId()` is the ID of the WebSocket connection, not the ID of `HttpSession`. Do not use these two IDs interchangeably. The `Principal` identifies the user; the session-link ID helps close precisely the connections belonging to a specific HTTP session.

## 8. Registering and Unregistering WebSocket Connections in a Registry

After the handshake succeeds, the handler can read the session-link ID from `WebSocketSession.getAttributes()` and register the connection. The registry typically needs two directions:

- `sessionLinkId -> set of WebSocket connection IDs` to close every connection of an HTTP session.
- `connectionId -> WebSocketSession` to find the actual socket to close.

Example registry within a single JVM:

```java
@Component
public class LocalWebSocketRegistry {

    private final ConcurrentMap<String, WebSocketSession> connections =
            new ConcurrentHashMap<>();

    private final ConcurrentMap<String, Set<String>> bySessionLink =
            new ConcurrentHashMap<>();

    public void register(WebSocketSession socket) {
        Object value = socket.getAttributes().get(
                SessionLinkHandshakeInterceptor.SESSION_LINK);
        if (!(value instanceof String linkId) || linkId.isBlank()) {
            throw new IllegalStateException("Missing session link");
        }

        connections.put(socket.getId(), socket);
        bySessionLink.computeIfAbsent(
                linkId, key -> ConcurrentHashMap.newKeySet())
                .add(socket.getId());
    }

    public void unregister(WebSocketSession socket) {
        connections.remove(socket.getId());
        Object value = socket.getAttributes().get(
                SessionLinkHandshakeInterceptor.SESSION_LINK);
        if (value instanceof String linkId) {
            Set<String> ids = bySessionLink.get(linkId);
            if (ids != null) {
                ids.remove(socket.getId());
                if (ids.isEmpty()) {
                    bySessionLink.remove(linkId, ids);
                }
            }
        }
    }

    public void closeBySessionLink(String linkId) {
        Set<String> ids = bySessionLink.getOrDefault(linkId, Set.of());
        for (String id : List.copyOf(ids)) {
            WebSocketSession socket = connections.get(id);
            if (socket != null && socket.isOpen()) {
                try {
                    socket.close(CloseStatus.POLICY_VIOLATION);
                }
                catch (IOException ignored) {
                    // Record metrics and continue closing remaining connections.
                }
            }
        }
    }
}
```

This is an illustrative pattern; add the required imports and appropriate logging/metrics. For production applications, do not silently ignore socket-closing exceptions without recording them. The registry must handle races between close and unregister, and should enforce connection limits per session/principal to prevent resource abuse.

### 8.1. Wiring the Registry to WebSocketHandler

```java
public class ChatWebSocketHandler extends TextWebSocketHandler {

    private final LocalWebSocketRegistry registry;

    public ChatWebSocketHandler(LocalWebSocketRegistry registry) {
        this.registry = registry;
    }

    @Override
    public void afterConnectionEstablished(WebSocketSession session)
            throws Exception {
        registry.register(session);
    }

    @Override
    public void afterConnectionClosed(
            WebSocketSession session,
            CloseStatus status) {
        registry.unregister(session);
    }
}
```

If the handler has other initialization logic, ensure registration succeeds before processing messages that require the registry. If initialization throws an exception after registration, unregister or close the socket to avoid orphaned entries.

## 9. Closing WebSockets on Logout or Session Revocation

When a user logs out, Spring Security can invalidate the HTTP session and Spring Session removes the data from Redis/JDBC. However, an already open WebSocket does not turn into a new HTTP request to re-check cookies; the connection can remain open and continue sending/receiving messages.

The application must coordinate two actions:

1. End the HTTP session via the logout flow / Spring Session repository.
2. Look up the session-link ID before deleting the session and ask the registry to close sockets attached to that link.

Example logout service reading the link ID before invalidation:

```java
public void logoutCurrentSession(HttpServletRequest request) {
    HttpSession session = request.getSession(false);
    if (session == null) {
        return;
    }

    String linkId = (String) session.getAttribute("app.ws.session-link");
    if (linkId != null) {
        localWebSocketRegistry.closeBySessionLink(linkId);
    }

    session.invalidate();
}
```

This is a conceptual example; you should not replace the entire Spring Security logout handler with a custom method like the one above. In real applications, integrate socket closure into the logout orchestration / an appropriate `LogoutHandler` and still let Spring Security clear the `SecurityContext`, CSRF state, remember-me state, and cookies as configured.

Whether to close sockets before or after invalidation should be decided based on requirements. Closing before ensures the connection can be terminated even if a subsequent invalidation step fails; invalidating first requires keeping the already-read link ID to close sockets afterward. A safe implementation retrieves the link ID, performs server-side logout, and then issues the socket close command; if closing fails, provide a retry/reconciliation mechanism.

## 10. Reacting to SessionDeletedEvent and SessionExpiredEvent

Spring Session can publish events when a session is deleted or expires, depending on the repository and configuration:

- `SessionDeletedEvent`: the session was explicitly deleted.
- `SessionExpiredEvent`: the session expired.

A listener can use the session attributes in the event to obtain the session-link ID and close corresponding sockets:

```java
@Component
public class SessionLifecycleWebSocketListener {

    private final LocalWebSocketRegistry registry;

    public SessionLifecycleWebSocketListener(
            LocalWebSocketRegistry registry) {
        this.registry = registry;
    }

    @EventListener
    public void onDeleted(SessionDeletedEvent event) {
        closeLinkedConnections(event.getSession());
    }

    @EventListener
    public void onExpired(SessionExpiredEvent event) {
        closeLinkedConnections(event.getSession());
    }

    private void closeLinkedConnections(Session session) {
        String linkId = session.getAttribute("app.ws.session-link");
        if (linkId != null) {
            registry.closeBySessionLink(linkId);
        }
    }
}
```

Package names and event/session generic types must match your Spring Session version. Event support and emission timing depend on the repository. With Redis, expiration events typically require keyspace notifications to be enabled and the listener running. With JDBC, cleanup may run on a schedule; do not assume the event is emitted at the exact moment of timeout.

The event listener is a complementary layer to logout orchestration, not the sole guarantee. A notification can arrive late or be missed if a subscriber stops. If sockets hold access to sensitive data, check authorization on every message and maintain a periodic mechanism to verify session validity/revocation status.

## 11. Linking a Session Does Not Mean the Connection Is Authenticated Forever

The handshake is the initial authentication point. After upgrading, the browser sends WebSocket frames over the open connection; it does not resend the HTTP session cookie on every frame. If the session is revoked or the user is locked after the handshake, the connection does not automatically learn about that change.

Measures to consider:

- Close the connection immediately when logout/revocation is processed on the server.
- Check permissions for each STOMP destination/message or each WebSocket message type.
- For sensitive messages, verify that the principal and account/session-link status are still valid.
- Set a maximum connection lifetime or require reconnection after a period.
- Use heartbeats to detect dead sockets; heartbeats do not replace authentication.
- Provide a revocation mechanism by user/session when permissions or account status change.

Do not treat `WebSocketSession.getPrincipal()` as proof that the user retains privileges indefinitely. The principal indicates the identity bound at the handshake; authorization must reflect current policy.

## 12. Protecting the Handshake: Origin, Cookies, and CSRF

Browsers can automatically send session cookies when opening a WebSocket to a matching origin. Therefore, WebSocket endpoints using cookie authentication are exposed to Cross-Site WebSocket Hijacking if they accept handshakes from untrusted origins.

Basic requirements:

1. Use HTTPS/WSS in production.
2. Configure a specific list of allowed origins; never use a wildcard for endpoints with credentials.
3. Validate `Origin` per application policy; do not trust `Host` or query parameters alone.
4. Keep cookie `Secure`, `HttpOnly`, and `SameSite` flags aligned with the deployment flow.
5. Require authentication before accepting the handshake if the endpoint is not public.
6. If using STOMP, protect `CONNECT` and messages with Spring Security WebSocket message security; configure CSRF tokens per your version's supported mechanism.

Origin validation and CSRF address different parts of the risk. Allowed origins prevent browsers on foreign sites from initiating cookie-bearing connections; a CSRF token on STOMP `CONNECT` provides an additional verification layer. Do not disable CSRF simply because the connection uses WebSocket.

Do not pass session IDs, access tokens, or CSRF tokens in the WebSocket URL query string. URLs routinely appear in access logs, telemetry, proxy logs, and browser diagnostics. If a client needs a dedicated token, issue short-lived, audience/scope-restricted tokens and pass them via a header/subprotocol designed safely for the client/platform.

## 13. STOMP and Per-Message Authentication

If the application uses STOMP over WebSocket, Spring Messaging can attach the `Principal` to message headers. Spring Security can protect inbound channels/destinations and enforce send/subscribe permissions.

Conceptual message authorization configuration example:

```java
@Configuration
@EnableWebSocketMessageBroker
public class MessagingSecurityConfiguration {
    // Configure the broker and STOMP endpoints in the WebSocket layer.
}
```

Detailed authorization is configured via Spring Security message security for your version—for example, allowing only authenticated users to send to `/app/**` and subscribe solely to their own queues. Do not check permissions only at the handshake and then allow every destination.

For messages containing a resource ID, check resource ownership in the service layer. Having a valid WebSocket session does not mean the user may subscribe to any topic or issue commands on behalf of another user.

## 14. Session Fixation and Session ID Changes While a Socket Is Open

Spring Security may change the session ID after successful authentication to prevent session fixation. If the registry uses the raw HTTP session ID as the link key, changing the ID can leave the old registry entry mismatched from the new session.

A dedicated session-link ID stored in session attributes can remain stable across `changeSessionId()` if attributes are preserved. However, test migration behavior and ensure no code unintentionally generates a new link when the ID changes.

If you must use the session ID as the registry key:

- Listen to the appropriate Servlet session ID change event (`HttpSessionIdListener`) or hook into where the session fixation strategy performs the change.
- Atomically move the old mapping to the new mapping.
- Handle cases where the listener runs late or the socket closes concurrently.
- Never let the session ID appear in messages, APIs, or logs.

For new designs, an internal session-link ID is generally easier to manage because it decouples the socket-linking identifier from the cookie credential.

## 15. Multiple Instances: Local Registry and Distributed Close Commands

The `ConcurrentHashMap`-based registry in the example only knows about sockets opened on the same JVM. If a user performs the handshake on instance A while the logout request hits instance B, B cannot call `close()` on the `WebSocketSession` object residing in A's memory.

A multi-instance architecture typically requires two layers:

- **Local connection registry:** each instance holds the socket objects currently connected to that node.
- **Distributed routing/command channel:** when a session is revoked, the node handling logout publishes a command containing the session-link ID; other nodes receive the command and close their matching local sockets.

You can use Redis Pub/Sub, a message broker, or an internal event channel. The payload only needs the session-link ID, event type, timestamp, and correlation ID; it must not contain session IDs/cookies/tokens. Each node closes only connections matching that link ID in its local registry.

```mermaid
flowchart LR
    A[Logout request to Node B] --> B[Invalidate Spring Session]
    B --> C[Publish revoke command]
    C --> D[Redis Pub/Sub or broker]
    D --> E[Node A listener]
    D --> F[Node B listener]
    E --> G[Close A's local sockets]
    F --> H[Close B's local sockets]
```

Pub/Sub typically does not persist messages for offline subscribers. If a node pauses right when a command is sent, sockets may remain unclosed. For strong revocation requirements, combine:

- Distributed close commands for fast reaction.
- Revocation/session validity checks when receiving sensitive messages.
- Registry TTL/heartbeats to purge stale mappings.
- Periodic reconciliation to detect connections bound to sessions that are no longer valid.
- A durable channel/outbox if business logic requires processing commands after a node recovers.

## 16. Limits of Session Timeout While WebSockets Remain Active

HTTP session timeouts are generally based on HTTP / session repository activity. WebSocket frames are not independent HTTP requests. Continuous client messaging on a socket does not automatically update `HttpSession.lastAccessedTime` or extend the Redis TTL.

Therefore, the following situation can occur:

1. A user opens a WebSocket while the session is valid.
2. The socket exchanges frames over a long period.
3. No HTTP requests refresh the session.
4. The Redis TTL/session timeout expires and the session is deleted.
5. The WebSocket stays open if the application does not receive events or proactively close the socket.

If the session needs to be extended while the WebSocket is active, design an explicit policy. You can require the client to send a heartbeat via an authenticated HTTP endpoint or update last activity with bounded frequency; do not extend the session indefinitely solely due to ping/pong frames. For sensitive actions, verify session validity on the server and close the socket when the session expires.

Do not issue an HTTP request for every single frame just to refresh TTL. That increases datastore load and can keep sessions alive forever. Choose appropriate heartbeat intervals, idle timeouts, and maximum connection ages.

## 17. Closing Connections and Cleaning Up the Registry Properly

The registry must be cleaned up when:

- The client closes normally.
- Network disconnection or timeout occurs.
- The server actively revokes the session.
- The handler encounters an error.
- The node shuts down or deploys.
- The connection misses heartbeats beyond the allowed window.

In the Servlet WebSocket API, `WebSocketSession.close(CloseStatus)` closes the socket. You can use close statuses like `NORMAL` for normal closure, `POLICY_VIOLATION` when authorization is no longer valid, or a status appropriate to application policy. Do not put sensitive details into the close reason because clients and proxies can read it.

`afterConnectionClosed` is the cleanup point when a connection ends. However, if a node crashes abruptly, the callback may not run; distributed registries need TTL or heartbeats to evict stale entries. During a graceful server shutdown, proactively close sockets and unregister them before the process exits.

## 18. Testing HandshakeInterceptor and Session Linking

Tests should cover both the HTTP handshake and the socket lifecycle:

| Case | How to test | Expected result |
|---|---|---|
| Handshake with valid session | Log in, send cookie, then open WebSocket | Handshake is accepted and link metadata is in server-side attributes |
| No session | Open endpoint without sending cookie | Handshake is rejected if the endpoint requires authentication |
| Expired session | Use a cookie from an expired session | New connection is not accepted |
| Null/anonymous principal | Request has no authenticated principal | Rejected per policy |
| Missing Link ID | Session lacks the link attribute | Rejected or routed through the defined trusted initialization flow |
| Disallowed origin | Handshake from an unknown origin | Rejected |
| Minimal metadata | Inspect `WebSocketSession.getAttributes()` | Contains only needed user ID/link ID; no cookies, tokens, or entire session |
| Multiple tabs | One session opens multiple sockets | Registry tracks all connections and closes all upon session revocation |
| Logout | Log out via HTTP endpoint | Session is invalidated and linked sockets are closed |
| Session expiration | Let session TTL expire | Listener/reconciliation closes sockets per policy |
| Session ID rotation | Log in and change ID after handshake | Link registry still maps accurately per design |
| Multiple instances | Handshake on A, logout on B | Distributed command closes the socket on A |
| Node offline during revoke | Pause listener then issue command | Upon recovery, validity/reconciliation checks still revoke access |
| Message after revoke | Send message after session is revoked | Sensitive message is rejected or connection closes |
| Cleanup | Close sockets normally and abnormally | Registry does not retain stale mappings indefinitely |

Unit tests for the interceptor can mock `ServerHttpRequest`, but integration tests on an embedded Servlet container are needed to verify filter ordering, cookies, Spring Session, and the actual handshake. For multiple instances, use a test Redis/broker and two separate application nodes; a single in-memory registry does not prove distributed socket closure.

## 19. Common Issues and Fixes

| Symptom | Possible cause | Resolution |
|---|---|---|
| Handshake is always rejected | Request is not `ServletServerHttpRequest`, missing session/principal, or missing link ID | Check stack, filter order, cookies, and authentication flow |
| Socket stays open after logout | Only invalidated HTTP session without closing connections | Integrate logout with connection registry and revoke command |
| Logout on node B does not close socket on node A | Registry resides only in each JVM's memory | Use a distributed command channel and local listeners on each node |
| Session TTL expires yet socket remains open | WebSocket frames do not auto-extend HTTP session; event missed | Check session validity, expiration events, heartbeats, and reconciliation |
| Multiple tabs yet only one socket closes | Registry stores one connection per session link instead of a set | Use `sessionLinkId -> Set<connectionId>` |
| Socket bound to wrong user | Trusted user ID from client query/header | Obtain principal from the authenticated request and server-side session |
| Session fixation breaks mapping | Registry uses raw session ID and the ID rotated | Use a stable session-link ID or update mappings on ID rotation |
| WebSocket attributes contain secrets | Copied all `HttpSession` attributes | Copy only an allowlist of necessary metadata |
| Expiration events do not fire | Redis keyspace notifications/listener or JDBC cleanup unsupported | Verify implementation and add validity checks/reconciliation |
| Messages still processed after revoke | Authenticated only at handshake | Check authorization/session validity on sensitive messages |
| Registry grows unbounded | Did not unregister on close or node crash | Clean up in lifecycle callbacks, heartbeats, and TTL |

## 20. Safe Implementation Workflow

When linking Spring Session with WebSocket, proceed in order:

1. Identify whether the stack is Servlet or WebFlux; use the matching handshake API for that stack.
2. Ensure Spring Session filters and Spring Security run before the handshake handler in the Servlet chain.
3. Generate a random session-link ID on the server after authentication; never use it as a credential.
4. Write a `HandshakeInterceptor` that accepts only valid principals/sessions and transfers only minimal metadata.
5. Configure specific allowed origins, WSS, cookie flags, and appropriate CSRF/message security.
6. Register `WebSocketSession` in the local registry by session-link ID; support multiple sockets per session.
7. Unregister in `afterConnectionClosed` and whenever the handler fails.
8. Integrate logout/session revocation with socket close commands; use Spring Session lifecycle events as an additional layer.
9. When running multiple instances, broadcast revoke commands via a broker/Redis Pub/Sub and have each node close local sockets.
10. Verify session validity and authorization on sensitive messages; do not treat the handshake as permanent permission.
11. Design TTL/heartbeats/reconciliation to handle session expiration and offline nodes.
12. Test filter ordering, session ID rotation, multiple tabs, logout, expiration, origins, and multi-instance setups in an integration environment.

`HandshakeInterceptor` is the checkpoint for validating and transferring metadata when HTTP upgrades to WebSocket. Linking via an internal session-link ID lets the application group sockets belonging to the same login session without exposing the session ID. However, HTTP sessions and WebSocket connections have independent lifecycles; for logout or expiration to revoke open connections, the application must manage a registry, close sockets on the right node, and continue checking permissions while processing messages. Combining these steps with a Spring Session shared store, Spring Security, origin validation, and multi-instance testing keeps WebSockets from continuing to serve users after their login session has been revoked.
