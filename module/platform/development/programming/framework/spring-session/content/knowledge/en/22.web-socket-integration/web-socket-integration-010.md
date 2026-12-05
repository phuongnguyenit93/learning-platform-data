# Testing Expiration, Logout, and Store Disconnection in WebSocket Applications

WebSocket applications typically authenticate users during the HTTP handshake and then maintain long-lived connections. Meanwhile, Spring Session manages the HTTP session lifecycle via timeouts, logout, and a shared store such as Redis or JDBC. Consequently, a WebSocket can remain open when the session has expired, the user has logged out, or the session store is temporarily unreachable.

An open WebSocket connection cannot be treated as proof that the login session is still valid. You must test both the session lifecycle and the connection lifecycle: whether the session is resolved at the handshake, whether WebSocket activity refreshes the idle timeout, whether logout closes sockets bound to that session on other nodes, and how the system responds when Redis/database connectivity is lost.

This lesson guides you through designing and testing three critical scenarios: session expiration, logout, and session store disconnection. It covers integrating Spring Session with WebSocket/STOMP, multi-node synchronization, closing connections, releasing auxiliary resources, testing with real servers and datastores, and operational boundaries to account for.

## 1. Two Lifecycles Running in Parallel

An HTTP session and a WebSocket connection are related, yet they are not the same object.

An HTTP session can be created during login or the handshake. The session is stored in the Spring Session repository and identified by a cookie or header. A WebSocket connection is established via an HTTP handshake, then transitions to the WebSocket protocol. Once the handshake completes, subsequent frames are not independent HTTP requests.

Conceptual diagram:

~~~mermaid
sequenceDiagram
    participant C as Browser
    participant LB as Load balancer
    participant A as App node A
    participant B as App node B
    participant S as Shared session store
    participant W as WebSocket broker

    C->>LB: HTTP handshake + session cookie
    LB->>A: Upgrade request
    A->>S: Look up session and authenticate
    S-->>A: Session + principal
    A->>W: Register WebSocket/STOMP session
    W-->>C: WebSocket connected
    Note over C,W: Connection persists after handshake
    C->>W: STOMP message
    W->>A: Inbound message
    A->>S: Update/check session per configuration
    S-->>A: Repository result
~~~

Two lifecycles must be managed:

| Component | Starts | Ends |
|---|---|---|
| HTTP session | Login or session-creating request | Idle timeout, logout, revocation, or deletion by repository |
| WebSocket connection | Successful HTTP Upgrade handshake | Client disconnect, network failure, server close, or session revoked and listener closes socket |
| STOMP session | Client sends `CONNECT` and broker acknowledges | `DISCONNECT`, transport error, or WebSocket closure |
| Subscription | Client sends `SUBSCRIBE` to a destination | `UNSUBSCRIBE`, disconnect, or server-side cleanup |
| Per-connection resources | Creating subscriptions, consumers, or room memberships | Released when the connection closes |

One HTTP session can bind to multiple WebSocket connections, such as multiple browser tabs. Logout must handle all sockets belonging to that session if policy requires complete revocation.

## 2. Linking WebSockets with Spring Session

Spring Session provides WebSocket integration to link a WebSocket connection to the `HttpSession` used during the handshake. With STOMP messaging, the integrated configuration can add an interceptor to update `lastAccessedTime` on incoming messages and a listener to close WebSocket connections when the session is destroyed.

In Spring Session versions supporting configuration via `AbstractSessionWebSocketMessageBrokerConfigurer`, the structure may look like this:

~~~java
@Configuration
@EnableWebSocketMessageBroker
@EnableRedisHttpSession
public class WebSocketConfiguration
        extends AbstractSessionWebSocketMessageBrokerConfigurer<Session> {

    @Override
    protected void configureStompEndpoints(StompEndpointRegistry registry) {
        registry.addEndpoint("/ws")
                .setAllowedOriginPatterns("https://app.example.com");
    }

    @Override
    protected void configureMessageBroker(MessageBrokerRegistry registry) {
        registry.enableSimpleBroker("/topic", "/queue");
        registry.setApplicationDestinationPrefixes("/app");
    }
}
~~~

This example illustrates STOMP configuration with a Redis store. Check annotation names, repository types, and extension points against your Spring Session/Spring Framework version. If the application uses a broker relay or a raw `WebSocketHandler`, interceptor and registry registration may differ.

Spring Session WebSocket integration typically handles two key tasks:

- Linking the WebSocket session to the HTTP session authenticated during the handshake.
- Updating the session access time when WebSocket messages arrive, if the corresponding interceptor is enabled.

Depending on configuration, the WebSocket registry component can also receive session deletion/expiration events and close registered connections. Do not assume this works automatically on every repository or every topology; verify that events are emitted, delivered across nodes, and that listeners are registered.

### The Handshake Authenticates at a Single Point in Time

Spring Security typically authenticates the HTTP handshake. The request's principal is bound to the WebSocket/STOMP session. After the handshake, deleting the session in Redis does not automatically cause every in-flight frame to be re-verified like a new HTTP request.

Therefore, the application must have a policy for handling open connections when a session is revoked. You can use Spring Session WebSocket integration to close sockets on session destruction events, combined with permission checks on inbound messages and session verification for sensitive operations.

## 3. Idle Timeout While a WebSocket Connection Is Open

A WebSocket can maintain a TCP connection for a long time without sending application messages. Keeping the socket open does not necessarily refresh the HTTP session's `lastAccessedTime`.

In Spring Session STOMP integration, `SessionRepositoryMessageInterceptor` can update the access time when inbound messages arrive. Accordingly:

- A valid message from the client can count as activity and refresh the idle timeout.
- Merely holding a TCP/WebSocket connection open without sending messages may not refresh the session.
- Transport-layer ping/pong frames do not necessarily pass through the STOMP message interceptor.
- STOMP heartbeats must be tested with your specific version and configuration; do not assume all heartbeats refresh the session like application messages.

Define the desired policy:

| Policy | Behavior to test |
|---|---|
| Open socket does not keep session alive | Session expires if no activity counted as active occurs |
| STOMP messages refresh idle timeout | Incoming messages update `lastAccessedTime` |
| Heartbeats do not refresh session | Connection may remain active at transport layer yet session expires |
| Any authenticated activity refreshes timeout | Must specify exact frame/message types counted |
| Absolute timeout | Session expires after max lifetime even if WebSocket still sends messages |

Do not use heartbeats to extend a login session indefinitely if security policy requires an absolute timeout. You can store the authentication timestamp or session creation time and check it separately.

## 4. How Should Session Expiration Affect WebSockets?

When a session expires, the repository no longer considers it valid. However, an already open socket may still reside on the connection-handling node.

A desirable flow:

1. The session hits idle timeout or is deleted.
2. The repository emits a session expired/deleted event per implementation capabilities.
3. The listener receives the event on the node holding the WebSocket connection.
4. The registry locates WebSocket connections bound to the session ID.
5. Associated sockets are closed using an appropriate close status.
6. The broker releases subscriptions and per-connection resources.
7. The client receives the close event, clears connection state, and prompts to log in again when needed.

Spring Session WebSocket integration can use `WebSocketRegistryListener` to close sockets bound to destroyed sessions. This depends on the event source and event delivery. If using a repository that does not emit distributed events or if the listener misses the event, sockets on other nodes may remain open.

Do not rely solely on physical Redis/JDBC cleanup timing. A session may already be logically expired before its key or row is deleted. The repository must reject expired sessions on lookup; the socket-closing mechanism must detect session expiration in a manner suited to the repository.

### Closing Sockets with a Close Status

Applications should use meaningful close statuses:

| Scenario | Usable close code | Meaning |
|---|---:|---|
| Session expired or logged out | 1008 | Policy violation; client must re-authenticate |
| Internal error when unable to proceed safely | 1011 | Internal error |
| Server maintenance or restart | 1012 | Service restart |
| Temporarily unavailable, retry requested | 1013 | Try again later |

Choose codes and messages appropriate for clients. Never include session IDs, tokens, or internal details in close reasons. Clients should not loop reconnects endlessly with a revoked cookie.

## 5. HTTP Logout Must Close Related WebSockets

Logout is usually performed through an HTTP endpoint. Spring Security can invalidate `HttpSession`, clear `SecurityContext`, and delete the session cookie. When the session is destroyed, WebSocket integration can close sockets linked to that session.

Example logout configuration:

~~~java
http.logout(logout -> logout
    .logoutUrl("/logout")
    .invalidateHttpSession(true)
    .clearAuthentication(true)
    .deleteCookies("SESSION")
);
~~~

The example assumes the session cookie is named `SESSION`. If using a different cookie name or custom `Domain`/`Path` settings, cookie deletion must match the issued cookie. With Spring Session, inspect `CookieSerializer` to confirm the actual name, `Domain`, `Path`, `Secure`, `HttpOnly`, and `SameSite`.

If CSRF is enabled, the `POST` logout request must supply a valid CSRF token. Do not disable CSRF just to simplify logout tests.

Deleting the cookie only affects the browser receiving the logout response. Invalidating the session in the repository is the actual server-side revocation step. If only the cookie is deleted without deleting the session, copies of the old cookie can still be replayed.

### Logout from One Node, WebSocket on Another Node

Example:

~~~text
Browser A
  |
  +-- HTTP logout --> App node 1 --> Shared session store: delete session
  |
  +-- WebSocket ----> App node 2 --> WebSocket registry
                                  ^
                                  |
                         Session destroyed event
~~~

Node 1 might not hold the socket. Node 2 needs to receive the session destruction event to close the connection. If the event is not delivered to node 2, the session is deleted in the store yet the socket may stay open.

Therefore, testing logout on a single node is insufficient. Create the WebSocket on node B, perform logout through node A, and verify the socket on B is closed or subsequent messages are rejected per policy.

## 6. Event Propagation Between Nodes

Events such as `SessionDeletedEvent` and `SessionExpiredEvent` can be emitted when a session is deleted or expires. Redis repositories support event propagation through Redis notification/Pub/Sub mechanisms depending on repository type and configuration. JDBC repositories may have different event behavior; do not assume every node receives events simply because they access the same database.

Distinguish three layers:

- **Repository state:** session data has been deleted or expired.
- **Application event:** one node in the application receives the event from the repository.
- **Cross-node delivery:** other nodes also receive the event and execute socket cleanup.

A local event listener only proves that node received the event. It does not prove a node holding WebSockets on another machine received the notification.

If the backend does not provide suitable distributed events, you can add a broadcast mechanism via a message broker, Redis Pub/Sub, a database outbox, or a dedicated coordination channel. If using Pub/Sub, account for subscribers losing connectivity and missing messages. For strict security revocation requirements, events should act as a socket-close signal; sensitive operations still need to check session/token state or a revocation version backed by an authoritative datastore.

Do not treat events as a durable data source or assume an exactly-once guarantee. Listeners must be idempotent because a disconnect or cleanup event can be processed multiple times.

## 7. Handling Multiple WebSockets on the Same HTTP Session

A user may open multiple tabs or multiple devices. These connections may share a single session cookie:

~~~text
HTTP session S-100
   |
   +-- WebSocket connection W-A (tab 1)
   +-- WebSocket connection W-B (tab 2)
   +-- WebSocket connection W-C (another laptop)
~~~

When session S-100 logs out, policy typically requires closing all of W-A, W-B, and W-C—not only the socket associated with the tab that sent the logout request.

Tests should establish at least two connections using the same session cookie, ideally on two different nodes. After logout:

- All connections bound to the session must receive close events.
- STOMP subscriptions must be released.
- No connection continues receiving private messages.
- Another session belonging to the same principal keeps working if logout targeted only one session.
- Logout-all-devices must revoke all sessions of the principal and close all corresponding sockets.

To log out all devices, the application must locate and delete all sessions of the principal using an indexed repository or suitable session management mechanism. Afterward, ensure revocation events reach every node holding sockets for those sessions.

## 8. Remember-Me and Automatic Re-Login Mechanisms

If remember-me is enabled, logging out a session while keeping the remember-me cookie can cause the next HTTP request to auto-authenticate and create a new session. This may be correct if logout only ends the current session, yet it is usually wrong for a "complete logout" requirement.

Define clearly:

- Single-session logout: delete the current session, keeping other sessions/remember-me credentials per policy.
- All-devices logout: revoke all sessions and revocable remember-me tokens.
- Full account logout: may require rotating credential versions, revoking refresh tokens, or invalidating remember-me tokens.

With persistent remember-me tokens, the shared token repository must delete the corresponding token on logout. With stateless signed remember-me cookies, clearing the browser cookie does not revoke stolen copies; a revocation policy such as rotating the signing key, changing the password, or checking a version/denylist is required.

When testing WebSockets, isolate the session cookie from the remember-me cookie. If the client auto-reconnects using remember-me, a test might mistakenly conclude the old socket stayed active when in reality a new session was created.

## 9. When the Session Store Disconnects

Redis or the database can become temporarily unreachable while WebSockets are open. This situation differs from session expiration.

When the datastore disconnects:

- New handshakes may fail to load or create sessions.
- Logout may fail to delete the session at that moment.
- The WebSocket message interceptor may fail to update `lastAccessTime`.
- Expiration/deletion events may fail to reach nodes.
- Established sockets may continue passing frames if the broker and transport stay up.
- A node cannot assert the session is still valid merely because the socket remains open.

Do not turn repository errors into "session not found" by swallowing exceptions. Nor should you automatically allow sensitive messages simply because the connection was previously authenticated.

### Fail-Closed Policy for Sensitive Operations

When session state cannot be verified, the system should reject or pause sensitive operations until verification succeeds. For example:

| Message type | Handling when session store is unavailable |
|---|---|
| Balance updates, order placement, permission changes | Reject if current session/permissions cannot be verified |
| Accessing sensitive personal data | Fail closed or close socket |
| Technical ping/heartbeat | May proceed if it triggers no protected action |
| Public unauthenticated messages | May continue per endpoint policy |
| New private subscriptions | Disallow subscribing if permissions cannot be verified |
| Re-sending commands after connection recovery | Do not auto-replay without idempotency keys and result confirmation |

Not every application needs to drop all WebSockets the instant Redis blips. You can keep the transport connection open briefly while waiting for recovery, yet block authenticated actions that cannot be verified. For applications with strict security requirements, closing the socket is simpler and easier to prove.

### Distinguishing Outage from Session Miss

A repository lookup has three outcomes:

- Valid session found.
- Session not found or expired.
- Connection/timeout/serialization error.

A datastore error is not proof that the user logged out. Record the unavailable state separately, emit metrics, and return an appropriate error. When the store recovers, re-query the authoritative source; never trust a stale cached session indefinitely.

## 10. Can an Open WebSocket Connection Continue After Logout?

Yes, if the application only invalidates the HTTP session without closing the socket and without checking the session on inbound messages. The handshake authenticated once; the principal can remain attached to the WebSocket connection.

Therefore, test both mechanisms:

1. Session destruction events close the socket on the connection-holding node.
2. Inbound message authorization checks required state or permissions before executing actions.

For sensitive messages, you can look up the session ID attached to the WebSocket session via the repository or check a revocation/version value. Checks must be non-blocking if using WebFlux; with Servlet STOMP, avoid stalling message channels with slow queries.

Avoid querying the repository on every single message under heavy load without proper design. You can use short leases or TTL-bounded revocation caches, provided the cache has strict time bounds and clear invalidation. A cache that misses logout events extends access after session revocation.

## 11. Closing Sockets and Releasing Associated Resources

Closing the WebSocket transport is one part of cleanup. The application may also need to release:

- STOMP subscriptions.
- Broker subscriptions and queue consumers.
- Room/channel memberships.
- Event streams or reactive subscriptions.
- Per-user/per-session listeners.
- Background tasks tied to the connection.
- Presence records and time-bounded distributed locks.
- Temporary resources such as uploads or workflow drafts.

Do not close application-wide shared resources when one user logs out. For instance, do not shut down the entire `RedisConnectionFactory`, `DataSource`, or message broker connection pool just because one WebSocket session was destroyed. Cancel only subscriptions or resources specific to that connection.

Cleanup should be idempotent: calling it twice must not throw errors or delete another session's resources. `SessionDisconnectEvent` can fire multiple times in some close paths; listeners must tolerate duplicate disconnects.

Example STOMP listener recording disconnect:

~~~java
@Component
public class WebSocketLifecycleListener {

    private final ConnectionCleanupService cleanupService;

    public WebSocketLifecycleListener(ConnectionCleanupService cleanupService) {
        this.cleanupService = cleanupService;
    }

    @EventListener
    public void onDisconnect(SessionDisconnectEvent event) {
        cleanupService.releaseForWebSocket(event.getSessionId());
    }
}
~~~

This code snippet illustrates a listener. `ConnectionCleanupService` must handle repeated calls safely, never write raw session IDs to logs, and avoid blocking I/O on message event threads. If cleanup requires I/O, dispatch it to an appropriate pipeline/scheduler and log failures so retries can run.

## 12. Testing with Two Nodes and a Shared Session Store

Testing on one node does not prove logout or expiration propagates to other nodes. Spin up at least two application instances sharing:

- The Redis/JDBC endpoint or test database.
- Namespace and schema.
- Serializer and session timeout.
- Cookie/resolver configuration.
- Event listener and WebSocket registry mechanisms.

A test scenario:

~~~text
1. Start node A and node B sharing a single session store.
2. Log in via node A and obtain the session cookie.
3. Open a WebSocket via node B using that cookie.
4. Confirm STOMP CONNECT is authenticated and subscription succeeds.
5. Log out via node A.
6. Confirm the session is deleted in the repository.
7. Confirm the WebSocket on node B receives a close event.
8. Resend the old cookie to an HTTP endpoint and confirm it is no longer authenticated.
9. Confirm socket subscriptions and resources are released.
~~~

When using a load balancer, steer requests explicitly so you know which node receives the handshake and which handles logout. In tests you can call each node directly or use a test-only routing header.

If tests run in a single process with two application contexts, verify that registries and event buses are genuinely separated per node. Sharing a singleton WebSocket registry across contexts can accidentally mask cross-network event delivery bugs.

## 13. Testing Session Expiration

Use a short timeout in tests, such as 3–5 seconds, with a real repository. Do not use long fixed sleeps assuming events arrive at exact milliseconds.

Steps:

1. Log in and create a session with a short idle timeout.
2. Open a WebSocket using the session cookie.
3. Send no STOMP application messages for longer than the timeout.
4. Confirm the repository considers the session expired.
5. Wait for events/cleanup within a reasonable bound.
6. Confirm the socket closes via the integration mechanism.
7. Send an HTTP request with the old cookie and verify it is no longer authenticated.
8. Open a new connection and confirm re-login is required.

Add a case sending regular messages before the timeout to verify messages update `lastAccessedTime` per configuration. Test heartbeats separately; do not infer that heartbeats refresh the session merely because the TCP connection remains up.

With Redis, expiration events and cleanup can lag behind the TTL instant. With JDBC, cleanup jobs may run on a schedule. Tests should verify the session is invalid via the repository first, then confirm the socket closes within the defined SLA.

## 14. Testing Logout and Multiple Connections

A logout test suite should cover:

| Test case | Action | Result to confirm |
|---|---|---|
| Single socket, single session | Log out over HTTP | Socket closes |
| Multiple sockets, same session | Open two tabs then log out | Both sockets close |
| Socket on another node | Handshake on B, log out on A | B receives event and closes socket |
| One of several user sessions | Log out one session ID | That session's socket closes; other sessions remain active |
| Logout all devices | Delete all sessions by principal | All corresponding sockets close |
| Remember-me enabled | Full logout | Remember-me cookie/token handled per policy |
| Replay old cookie | Resend cookie after logout | Repository finds no valid session |
| Duplicate disconnect events | Invoke cleanup multiple times | No errors and no removal of other resources |
| Logout during in-flight message | Send command concurrently | Race behavior is defined and controlled |

If logout and a sensitive message occur concurrently, the message may have already passed authentication before the session was deleted. Invalidation does not automatically abort running work. For high-impact operations, check revocation right before committing business state or use appropriate versioning/locking.

## 15. Testing Redis/JDBC Disconnection

Do not merely mock a repository returning `Mono.empty` or `null`. Make the datastore genuinely unreachable in integration tests to verify network errors, timeouts, and recovery.

A scenario:

1. Start a test Redis container or database.
2. Log in, open a WebSocket, and confirm messages work.
3. Pause or block connectivity to the session store.
4. Attempt a new handshake: confirm the request is not silently treated as a successful anonymous connection.
5. Send a sensitive message over the existing socket: confirm the system fails closed or closes the socket per policy.
6. Check logs/metrics record store unavailable rather than session miss.
7. Restore the store.
8. Verify still-valid sessions can be read again while revoked sessions remain rejected.
9. Reconnect using the old cookie and verify appropriate behavior.
10. Verify no commands are unintentionally replayed.

Distinguish two states after recovery:

- Session still valid in store: client can perform a new handshake after re-validating.
- Session expired or logged out during the outage: must not be resurrected from an old cache entry.

If a logout event was lost while the subscriber was disconnected, the socket may not have closed immediately. Periodic revalidation or a revocation version can narrow the risk window. Under strict revocation requirements, when the event channel drops, close authenticated sockets or restrict messages until state can be verified.

## 16. WebSocket Events and Disconnect Handling

Spring Messaging publishes events such as:

- `SessionConnectEvent` when STOMP `CONNECT` is received.
- `SessionConnectedEvent` when the broker acknowledges connection.
- `SessionSubscribeEvent` when a client subscribes to a destination.
- `SessionUnsubscribeEvent` when a client cancels a subscription.
- `SessionDisconnectEvent` when a STOMP connection is terminated.

`SessionDisconnectEvent` can be emitted multiple times along some close paths. Listeners must not assume the event arrives exactly once. Use an internal connection identifier key and idempotent cleanup operations.

These events describe the STOMP connection lifecycle. They differ from Spring Session events such as session deleted/expired. A disconnect event can happen due to a network drop while the HTTP session remains valid; conversely, a session can log out while the WebSocket transport remains open.

Do not conflate these two event kinds. You need a mapping between HTTP session ID and WebSocket session ID to know which connections to close when a session is revoked. Never write these IDs to public logs.

## 17. Securing Handshakes and Messages

The handshake must check:

- The user is authenticated.
- The origin is explicitly allowlisted.
- Cookies/session IDs are sent over HTTPS.
- The session repository can verify the session.
- Session IDs are not accepted via query parameters.
- Wildcard origins are disallowed when using cookie authentication.

After the handshake, protect each STOMP destination:

- Allow `SUBSCRIBE` only to topics authorized for the principal.
- Check permissions on `SEND` destinations.
- Do not trust a user ID or tenant ID sent by the client in the payload.
- Bind the principal from the handshake/security context.
- On logout/expiry, close sockets and cancel subscriptions.
- For sensitive operations, check revocation status per policy.

An authenticated WebSocket must never become a backdoor bypassing HTTP API authorization. If a user loses privileges or switches tenants, an existing socket may still hold the old principal; close the socket or revalidate permissions before processing messages.

## 18. Operational Observability

Metrics to monitor:

- Open WebSocket connections per node.
- STOMP connect/disconnect counts and grouped close reasons.
- Session expiry/delete events received.
- Latency from logout to socket close.
- Sockets remaining open after session revocation.
- Redis/JDBC error counts, timeouts, and reconnects.
- Messages rejected because the session could not be verified.
- Subscriptions/resources cleaned up.
- Client reconnect attempts using old sessions.
- Rates of session lookup misses versus repository unavailable classified separately.

Never use session IDs, tokens, cookies, or principal names as metric labels. Logs need correlation IDs and node IDs; record only event types, outcomes, and close statuses. If investigating a specific session is necessary, use a protected, non-reversible reference instead of the raw ID.

Useful alerts include: rising logout-to-close latency, prolonged session store unavailability, disconnected event listeners, growing counts of sockets lacking session mappings, and cleanup backlogs exceeding thresholds.

## 19. Common Pitfalls and How to Diagnose Them

| Symptom | Possible cause | What to check |
|---|---|---|
| Logout succeeds yet socket still sends messages | Socket not linked to HTTP session or event does not reach socket-holding node | Check handshake mapping, event propagation, and registry |
| Socket closes on logout node but not on other nodes | Event published locally only or other node's subscriber disconnected | Check repository event support and pub/sub listeners |
| Session expires even though socket is active | Message interceptor not running or messages do not count as activity | Check inbound interceptor and `lastAccessTime` |
| Socket stays open forever after session expires | Missing close listener/revalidation | Check session destroyed events and timeout policy |
| Redis outage yet private messages still processed | Authorization relies only on handshake principal snapshot | Apply fail-closed for sensitive operations |
| Client reconnects repeatedly with old cookie | Close status not handled or re-login not enforced | Design reconnect backoff and auth state handling |
| Resources released twice | Listener not idempotent or duplicate disconnect events | Use idempotent cleanup |
| Logging out one tab drops all devices unintentionally | Revoking by principal instead of session ID | Distinguish single-session logout from logout-all |
| Session deleted in store yet socket persists | Invalidation does not automatically tear down open sockets | Configure registry and test cross-node closure |
| Tests pass yet production fails | Tests used one node or mocked repositories/events | Test with a two-node topology and a real datastore |

## 20. Pre-Release Testing Checklist

- Handshake uses the session cookie and authenticates the proper principal.
- WebSocket connections are bound to the HTTP session.
- Which messages update `lastAccessTime` is defined.
- Whether heartbeats refresh the idle timeout is defined.
- Logical session expiration closes sockets within the defined SLA.
- HTTP logout invalidates the session in the repository.
- Logout on node A closes sockets on node B.
- All sockets belonging to the same session close.
- Logging out one session does not accidentally delete other sessions of the same principal.
- Logout-all-devices revokes all corresponding sessions and sockets.
- Remember-me cookies/tokens are handled consistently with logout semantics.
- Redis/JDBC outages are not misclassified as session misses.
- New handshakes fail clearly when the session store cannot be verified.
- Sensitive messages fail closed when permissions cannot be verified.
- Store recovery does not resurrect expired or logged-out sessions.
- Disconnect cleanup is idempotent and releases subscriptions/resources.
- Clients do not reconnect infinitely with old cookies.
- Metrics/logs contain no session IDs, cookies, or tokens.
- Tests run with at least two nodes and a real repository.

Ending an HTTP session does not automatically mean every WebSocket connection has closed. The application must bind sockets to sessions, observe expiration/deletion events, deliver events to the connection-holding node, and release subscriptions and auxiliary resources. When the session store loses connectivity, sockets may remain open at the transport layer; therefore, sensitive operations must fail closed if session state cannot be verified. Test these scenarios with two nodes and a real datastore to prove logout, expiration, and outages behave consistently.

## References

- [Spring Session — WebSocket Integration](https://docs.spring.io/spring-session/reference/web-socket.html)
- [Spring Session — Redis Configuration](https://docs.spring.io/spring-session/reference/configuration/redis.html)
- [Spring Session — JDBC Configuration](https://docs.spring.io/spring-session/reference/configuration/jdbc.html)
- [Spring Framework — WebSocket/STOMP](https://docs.spring.io/spring-framework/reference/web/websocket/stomp.html)
- [Spring Security — WebSocket Security](https://docs.spring.io/spring-security/reference/servlet/integrations/websocket.html)
- [Spring Framework — WebSocket API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/socket/package-summary.html)

