# Verifying session termination across nodes and related connections

In a Spring Session application running across multiple instances, logout is only complete when session state is revoked in the shared store and subsequent requests on all instances can no longer use the old session ID to restore authentication state. For applications with remember-me, long-lived credentials must also be handled. For applications with WebSockets or long-lived connections, connections opened under that session must be closed as well.

A logout response returning `200` or deleting a browser cookie is not enough to prove the session ended everywhere. You must check repository state, verify the old session ID on another instance, check remember-me tokens, and check connections tied to the session. At the same time, understand the boundary: requests that already loaded the session before logout may still be running; invalidation does not retroactively undo already-authorized work.

## 1. What states make up "session termination"?

A login session can involve multiple components:

| Component | State to terminate | How to verify |
|---|---|---|
| Session repository | Session ID can no longer restore a valid session | Look up by ID via repository or send a request with the old cookie |
| Session cookie | Browser is instructed to delete the cookie | Inspect `Set-Cookie` for `Max-Age=0` or past `Expires` with exact name/domain/path |
| SecurityContext | `Authentication` is no longer restored from the revoked session | Subsequent requests must be anonymous or rejected |
| Remember-me | Long-lived credential cleared or revoked per chosen mechanism | Check cookie, persistent token store, or verify token rejection |
| WebSocket | Connections opened under that session are closed or blocked from sending/receiving | Check registry and socket state on the node owning the connection |
| SSE/stream/long polling | Open streams are closed or stop emitting protected data | Verify client receives stream termination and server releases resources |
| In-flight requests | Sensitive work does not pass post-logout authorization checks | Test race conditions at critical write steps |

These states are related but not identical. For example, a cleared cookie does not prove the session record was deleted. Nor does a deleted session record automatically close a previously authenticated WebSocket.

## 2. Logout flow in Spring Session and Spring Security

In a Servlet application, `SessionRepositoryFilter` wraps requests/responses so `HttpSession` is managed by Spring Session. When Spring Security processes logout, logout handlers clear `SecurityContext`, invalidate the session, and clear cookies. Calling `HttpSession.invalidate()` translates into deleting the session via the repository.

High-level flow:

```mermaid
sequenceDiagram
    participant B as Browser
    participant N1 as Instance A
    participant S as Spring Session repository
    participant T as Remember-me store
    participant N2 as Instance B
    B->>N1: POST /logout with SESSION and remember-me
    N1->>N1: Clear SecurityContext
    N1->>S: Invalidate/delete session ID
    N1->>T: Revoke persistent remember-me token (if used)
    N1-->>B: Clear session cookie and remember-me cookie
    B->>N2: New request with old session cookie
    N2->>S: Look up old session ID
    S-->>N2: No valid session
    N2-->>B: Anonymous / 401 / login redirect
```

The diagram illustrates the desired outcome. Handler details depend on Spring Security configuration, remember-me type, and repository. With multiple instances, the decisive factor is that every instance reads the same revoked state.

Example default logout configuration:

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    return http
            .authorizeHttpRequests(authorize -> authorize
                    .requestMatchers("/login", "/public/**").permitAll()
                    .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .logout(logout -> logout
                    .logoutUrl("/logout")
                    .invalidateHttpSession(true)
                    .clearAuthentication(true)
                    .deleteCookies("SESSION", "remember-me"))
            .build();
}
```

This example is for a Servlet application using cookie name `SESSION` and remember-me cookie name `remember-me`. If you changed cookie names, domain, or path, adjust cookie deletion configuration accordingly. `deleteCookies` emits the deletion directive on the response; session invalidation and remember-me token revocation must be handled on the server. When remember-me is enabled via Spring Security, built-in logout can invoke `RememberMeServices` to clear the cookie/token. If replacing logout handlers, ensure this step is not omitted.

Logout should use `POST` and keep CSRF protection enabled for cookie-authenticated applications. Never use `GET` for state-changing operations.

## 3. A shared session store is required for cluster-wide logout

Suppose a load balancer distributes requests between instances A and B. A user logs in on A, and subsequent requests are served by B. If A and B use separate session stores, B cannot see sessions created by A; if each node keeps local session copies, B may continue trusting stale data after logout.

With distributed Spring Session, instances must align on:

- The same Redis database/cluster or the same JDBC database.
- The same session namespace and table/schema names.
- The same way of reading session IDs from cookies/headers.
- Compatible serializers and data versions.
- The same timeout, principal mapping, and security policies.
- No local cache holding revoked sessions without an invalidation mechanism.

Sticky sessions can reduce cross-node hops, but they do not prove cluster-wide logout. A node can restart, fail over, or the load balancer may route a request to another node. Tests must deliberately send post-logout requests to a different instance.

## 4. Verifying the old session ID on another node

This is the most important test for distributed logout:

1. Log in and retain the session cookie.
2. Send a protected request to instance A and verify the user is authenticated.
3. Send logout to instance A or B and verify the response completes.
4. Keep a copy of the old cookie in the test client; do not let the client automatically delete the cookie and lose the ability to test the old ID.
5. Send a request to a protected endpoint on another instance using the old cookie.
6. Verify the request no longer has a logged-in principal and cannot access the resource.
7. If using the repository API directly in tests, verify `findById(oldSessionId)` returns no valid session.

Do not inspect only the browser cookie jar. When a test client automatically processes `Set-Cookie` to delete the cookie, the next request stops sending the old ID and the test fails to prove the repository revoked the session.

Illustrative `MockMvc` test example when requests can be routed to two separate base URLs/nodes:

```java
MockHttpSession loginSession = loginOnNodeA();

mockMvcNodeA.perform(post("/logout").session(loginSession)
        .with(csrf()))
    .andExpect(status().is3xxRedirection());

mockMvcNodeB.perform(get("/api/me").session(loginSession))
    .andExpect(status().isUnauthorized());
```

This snippet is an illustrative skeleton; container-native `MockHttpSession` does not always fully simulate Spring Session cookies/session IDs. For true distributed testing, use an HTTP client holding raw cookies, two test application instances sharing the repository, and explicit node routing. Expected results may be `401`, a login redirect, or an anonymous response depending on security configuration.

## 5. SessionDestroyedEvent and lifecycle events

Spring Session provides application events related to session lifecycle, typically including:

- `SessionCreatedEvent`: session created.
- `SessionDeletedEvent`: session explicitly deleted.
- `SessionExpiredEvent`: session expired.
- `SessionDestroyedEvent`: parent event type for session destruction events.

Applications can listen for these events to clean up resources or record metrics:

```java
@Component
class SessionLifecycleListener {

    private final LocalConnectionRegistry connections;

    SessionLifecycleListener(LocalConnectionRegistry connections) {
        this.connections = connections;
    }

    @EventListener
    public void onSessionDestroyed(SessionDestroyedEvent event) {
        this.connections.closeForSession(event.getSessionId());
    }
}
```

`LocalConnectionRegistry` in this example is an application-built component tracking connections on the current node. Exact APIs and event support depend on the repository type and Spring Session version. Not every implementation or every direct database deletion emits every event. If an administrator runs SQL `DELETE` outside the repository, application events may not fire.

Events help trigger cleanup, but subsequent requests must still be protected by session repository state and authentication checks. Never use an event listener as the sole authorization layer.

## 6. Event scope: local, distributed, and potential loss

An application event in a Spring `ApplicationContext` is normally published inside the process that performed the operation. For all nodes to receive the event, the repository needs a distributed notification mechanism or the application needs its own broadcast channel.

With Redis repositories supporting keyspace notifications, instances can subscribe to expiration/deletion notifications per configuration. However, exact behavior depends on implementation, Redis topology, `notify-keyspace-events` configuration, subscriptions, and version. JDBC repositories may publish events inside the process executing the operation; do not assume a local event is automatically broadcast to every JVM.

Redis Pub/Sub and keyspace notifications are notification mechanisms, not durable event logs. Offline subscribers can miss events. In Redis Cluster or managed services, verify subscriptions receive notifications from the relevant nodes/primaries. Therefore:

- Use repository state to decide whether a session ID is still valid.
- Use events to close connections and clean up auxiliary resources.
- When broadcasting to all nodes is required, use a pub/sub mechanism or message broker suited to your topology.
- Make handlers idempotent so duplicate events cause no errors.
- Schedule periodic reconciliation to find orphaned connections or indexes if operational requirements demand it.

Do not assume events are delivered exactly once, at the exact moment of timeout, or guaranteed to reach every node.

## 7. Closing WebSockets when an HTTP session is destroyed

WebSockets are long-lived connections. After the handshake, a connection can remain open even after the session cookie is deleted in the browser. Deleting the cookie does not automatically close an already-open socket. If an application uses WebSockets authenticated via HTTP sessions, bind WebSocket connections to the session ID and close corresponding connections when the session is destroyed.

Spring Session supports integrating the HTTP session lifecycle with WebSockets in the corresponding messaging configurations. Depending on version, you can use Spring Session's WebSocket integration components to track session connect/disconnect and react to session destruction. If managing it yourself, maintain a registry mapping session IDs to WebSocket connections on each node.

Simple registry model:

```java
interface LocalConnectionRegistry {
    void register(String sessionId, WebSocketSession connection);
    void unregister(String sessionId, String connectionId);
    void closeForSession(String sessionId);
}
```

Upon receiving `SessionDestroyedEvent`, a node closes all local WebSocket connections bound to that session ID. Across multiple nodes, the event or close command must reach the node owning the connection. Connection objects typically exist only in the memory of the node holding the socket, so another node cannot directly invoke `close()` on that object.

Closing sockets requires timeouts and error handling. If a socket is already closed or the client disconnected, cleanup must still remain safe. Never log plaintext tokens or session IDs; use masked identifiers or correlation IDs.

## 8. SSE, streaming, and long polling

Server-Sent Events (SSE), HTTP streaming, and long polling can also continue sending data after the initial request was authenticated. Deleting a session does not automatically abort every response body currently streaming.

Approaches to handle this:

- Bind streams to a principal/session ID and retain handles so the server can close streams on logout.
- Check session status or permissions before emitting subsequent sensitive events.
- Use short timeouts and require clients to reopen connections with still-valid credentials.
- When receiving a logout/revocation event, cancel publishers or close response streams on the node owning the connection.
- Ensure cleanup releases subscriptions, buffers, and related resources.

Do not rely on clients closing tabs or deleting cookies to protect streaming data. The server must have a mechanism to stop emitting data when access is no longer valid.

## 9. In-flight requests at logout time

An important race condition occurs when request A has already loaded the session and authenticated successfully while request B executes logout on the same session:

1. Request A reads the session and `SecurityContext` at the start of the request.
2. Request B invalidates the session in the repository.
3. Request A still holds the loaded context in request memory.
4. Request A continues processing and may finish the operation after logout.

Session invalidation stops new requests from restoring the old session ID. It cannot automatically revoke an `Authentication` already loaded earlier by an in-flight request. Thus, if the security requirement is "no sensitive operation may commit after logout," the application must add checks at critical business boundaries.

Design options can include:

- Checking session state/revocation version right before sensitive writes.
- Using a session/user version or generation and rejecting if the version changed.
- Using transactions/locking in the business store to synchronize logout with in-progress actions.
- Keeping requests short and avoiding long background tasks carrying copied `SecurityContext` instances.
- When launching background work, pass identity and authorization under an explicit contract; re-check permissions when the task executes instead of assuming the old context remains valid.

Not every application needs to abort every started request. Explicitly define whether logout applies to new requests, long-lived connections, or in-flight transactions as well. For fund transfers, permission changes, or sensitive data, apply stricter consistency policies than for ordinary read pages.

## 10. Remember-me and long-lived credentials

A remember-me cookie is a separate credential from the session cookie. After a session is invalidated, a still-valid remember-me token can re-authenticate the user and create a new session. Therefore, if a user chooses "log out of this device," the application must decide whether to delete the remember-me cookie/token. If the user chooses "log out of all devices," you typically must revoke the user's persistent remember-me tokens alongside the corresponding sessions.

With `PersistentTokenRepository`, Spring Security provides per-user token deletion, such as `removeUserTokens(username)`. With token-based remember-me, evaluate signing keys, lifetimes, and additional revocation mechanisms. Deleting sessions in Redis/JDBC alone does not make remember-me tokens vanish.

JWT access tokens are also separate credentials. Invalidating Spring Session does not automatically invalidate already-issued JWTs if resource servers verify signatures offline. If the system uses JWTs, use short expiries, denylists/introspection, or an appropriate revocation mechanism when immediate logout enforcement is required.

## 11. Single-device logout and all-device logout

The two behaviors require different policies:

| Behavior | Server-side action | Client-side credential |
|---|---|---|
| Log out current device | Invalidate current session; revoke device remember-me token/series if using persistent tokens | Clear that device's session cookie and remember-me cookie |
| Log out all devices | Look up sessions by principal index and revoke all; delete persistent remember-me tokens; issue connection close commands | Each client clears cookies upon notification or on next request; server must still reject old credentials |
| Lock account / change password | Revoke sessions and remember-me tokens per policy; optionally increment revocation version | Any retained cookies are rejected |

Cookies on other devices cannot be deleted directly by the server if those devices do not receive a response. What must be guaranteed is that old cookies can no longer restore sessions or auto-login. Clients can delete cookies upon receiving a push notification or when their next request is rejected.

When using the principal index, verify the principal from the current `SecurityContext` or an authorized administrative action. Never let clients pass an arbitrary username to delete another user's sessions.

## 12. Testing multiple nodes and related connections

An integration test suite should run at least two application instances sharing the same repository and security configuration. Recommended steps:

1. Log in through instance A and obtain the session cookie.
2. Send an authenticated request through instance B with that cookie; verify the principal is restored.
3. Open a WebSocket or SSE connection through instance B and verify the connection/session mapping.
4. Send logout through instance A.
5. Verify the old session ID cannot be restored through either A or B.
6. Resend the old cookie directly to protected endpoints on both instances; verify the request is no longer authenticated.
7. Verify remember-me tokens were revoked according to the logout option.
8. Verify WebSocket/SSE connections on the owning node are closed or stop emitting protected data.
9. Verify duplicate events or subscriber reconnects do not cause cleanup errors.
10. Run a race test: pause request A after loading context; log out via request B; resume A and verify behavior matches the defined business policy.
11. Shut down one node during logout and verify requests after recovery still read revoked state from the shared store.
12. Test repository connection failures and event transport failures; never report logout complete if core revocation failed.

For testing, you can use Testcontainers for Redis/JDBC and start two application contexts on separate ports. Use an HTTP client holding raw cookies to test the old ID after logout. For WebSockets, verify both server-side state and that the client receives a close frame or stops receiving messages. For SSE, verify the stream terminates and the publisher is disposed.

## 13. Diagnosing inconsistent logout issues

| Symptom | Possible cause | What to check |
|---|---|---|
| Logged out on A but B still accepts session | Two nodes use different repositories/namespaces or B has stale cache | Compare connections, namespaces, serializers, and cache invalidation |
| Cookie deleted yet session still exists | Only deleted cookie without invalidating server-side session | Check `HttpSession.invalidate()` and repository deletion |
| Session deleted yet auto-logs back in | Remember-me token remains valid | Check `RememberMeServices`, cookies, and persistent token store |
| WebSocket keeps sending data after logout | Connection not bound to session or event did not reach socket-owning node | Check registry, event transport, and close handling |
| SSE keeps emitting private content | Stream does not check revocation or lacks a cancellation hook | Check publisher lifecycle and permissions before each message |
| Some in-flight requests finish after logout | Request loaded context before session invalidation | Define race semantics and add checks at business commit points |
| Log out all devices revokes only some sessions | Missing principal index or partial cleanup failed | Check index, individual delete outcomes, and retries |
| Logout event lost during node restart | Using non-durable application events/Pub/Sub | Add a broker/outbox or reconciliation job |
| Browser keeps sending old cookie | Wrong cookie domain/path on delete or duplicate cookie names | Inspect all `Set-Cookie` headers and cookie scopes |

Logs and metrics should help answer: was the session ID revoked in the repository, which node handled logout, which events were published/received, which connections were closed, and which remember-me credentials were revoked. Never log raw session IDs, remember-me tokens, access tokens, or cookies. Use masked hashes/identifiers and correlation IDs.

## 14. Behavior when the data store or event transport fails

If the repository is unreachable during logout, the application should not return a definitive "logged out" confirmation while the server-side session may still remain valid. Return an appropriate error, record the incomplete state, and allow retries. Design retries to be idempotent: deleting a session that no longer exists should still count as having reached the target state.

If the session was deleted but the event transport failed, new requests must still be rejected because the repository is the primary source of truth. However, WebSockets/SSE on other nodes may remain open. Add supplementary mechanisms such as heartbeats checking session/revocation version, message broker broadcasts, or periodic reconciliation to close lingering connections.

With log out all devices, partial outcomes can happen: some sessions were deleted while other deletes failed. Record the IDs/series needing retry using masked identifiers, report the outcome accurately, and never restore already-revoked sessions. If all-or-nothing semantics are required, design data-layer transactions or revocation epochs rather than assuming multiple separate Redis/JDBC commands form a cluster-wide atomic transaction.

## 15. Checklist for verifying complete logout

| Check | Passing condition |
|---|---|
| Repository | Old session ID cannot restore a valid session |
| Other instance | Requests with the old cookie are treated as anonymous or rejected |
| SecurityContext | No longer restored from the revoked session |
| Session cookie | Response clears the exact cookie name/domain/path |
| Remember-me | Cookie and token cleared/revoked per policy |
| WebSocket | Connections bound to the session are closed on their owning node |
| SSE/stream | Stops emitting authenticated data once revocation takes effect |
| Concurrent requests | Behavior is defined and tested at business commit points |
| Events | Listeners are idempotent; dropped events do not allow new requests to accept old sessions |
| Observability | Credential-free logs/metrics exist to investigate revocation state |

## 16. Practical implementation workflow

1. Identify all credentials attached to the user: session cookies, remember-me tokens, and access tokens if any.
2. Use a shared session repository and verify all nodes read the same state.
3. Configure Spring Security logout to clear `SecurityContext`, invalidate the session, and invoke remember-me logout.
4. Clear cookies with the exact name, domain, and path that were issued.
5. Register listeners for session destroyed/expired events if resource cleanup is needed.
6. Track WebSockets/SSE by session ID and propagate close commands to connection-owning nodes.
7. Define how to handle requests started before logout and re-check permissions at sensitive write points if needed.
8. Test logout through node A and verify the old cookie against node B, along with remember-me and long-lived connections.
9. Design retries, idempotency, and reconciliation for repository or event transport failures.
10. Monitor logout failure rates, lingering sessions, unclosed connections, and token revocation errors.

Terminating a session in a multi-node system is a process spanning server-side state revocation, client-side credential cleanup, remember-me handling, and closing long-lived connections. A shared repository ensures new requests on other nodes cannot restore deleted sessions; events and registries help clean up WebSockets/SSE; commit-point checks handle races from in-flight requests. By testing each layer individually and together, an application can prove logout takes effect within its defined policy boundaries.
