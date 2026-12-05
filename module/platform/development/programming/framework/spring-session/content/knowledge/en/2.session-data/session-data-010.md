# Expired Sessions, Deleted Sessions, and Non-Existent Sessions

In a Servlet application, a session cookie carries only an identifier for the server to look up `HttpSession` data. The browser can still send the cookie after server-side session data has expired or been deleted. Therefore, distinguish three states: an active session, a terminated session, and a submitted session ID with no corresponding record remaining.

Spring Session manages the session lifecycle through a repository such as Redis or JDBC. When multiple instances share that repository, every instance can observe the same session state. However, expiration, deletion, and not finding a session are distinct situations; handling them properly lets the application log out safely, avoid unintended session creation, and respond appropriately when the data store fails.

## 1. Distinguishing the three states

| State | Meaning | Example |
|---|---|---|
| Active session | Repository still returns the session and it has not exceeded its lifetime | User recently logged in and continues interacting |
| Expired session | Inactivity timeout or expiration policy has ended the session | User sent no requests within the timeout window |
| Deleted session | Application or administrative action explicitly terminated the session | User logged out or an administrator revoked the session |
| Non-existent session | No session data corresponds to the received ID | Stale cookie, invalid ID, or session already purged from store |

"Non-existent" describes the lookup outcome at the current moment. It does not indicate the exact cause. The session may never have been created, may have expired, may have been deleted, or the ID in the cookie may not point to any session in the current repository.

## 2. Sessions expired due to inactivity

### 2.1. HttpSession inactivity duration

The Servlet API provides `HttpSession.setMaxInactiveInterval(int seconds)` to set the maximum duration a session is permitted to go without access activity. The container or session management layer uses the last access timestamp and this interval to determine whether the session has expired. Defaults are usually set in application or container configuration; do not rely on a default value if security requirements specify a particular timeout.

For example, if the maximum inactivity duration is 30 minutes:

1. User sends a request at 09:00 and the session is accessed.
2. User sends another request at 09:20; this activity refreshes the inactivity timestamp.
3. With no further activity, the session can expire roughly 30 minutes after the last access, around 09:50.

This is an inactivity timeout, not an absolute lifetime since login. An active user can keep a session alive well past 30 minutes. If requirements impose a maximum login limit, such as requiring re-authentication after 8 hours even with ongoing activity, the application must add an absolute lifetime policy or corresponding authentication check.

You can set a timeout for a session using the Servlet API:

```java
@PostMapping("/session/timeout")
public ResponseEntity<Void> updateTimeout(HttpSession session) {
    // 30 minutes of inactivity
    session.setMaxInactiveInterval(30 * 60);
    return ResponseEntity.noContent().build();
}
```

With Spring Session, the inactivity duration is stored with the session data and used by the repository to manage expiration. You can configure the default when enabling the Redis repository:

```java
@Configuration
@EnableRedisHttpSession(maxInactiveIntervalInSeconds = 30 * 60)
public class SessionConfiguration {
}
```

Annotation names and specific configurations must match the Spring Session version in use. If the application configures timeouts via Spring Boot properties or auto-configuration, pick one consistent configuration source and verify the actual value the repository receives.

### 2.2. Timeout does not mean the cookie expires by itself

Server-side lifetime and cookie lifetime are two separate mechanisms:

- Session timeout governs whether the repository still accepts the session data.
- Cookie `Max-Age` or `Expires` governs how long the browser keeps and sends the cookie.

A browser session cookie can continue being sent while the browser stays open even after session data in Redis or JDBC has expired. Conversely, a cookie may expire in the browser while the session record still sits on the server until TTL or a cleanup job handles it.

Hence, deleting a cookie does not replace deleting the server-side session. Similarly, setting a server-side TTL does not guarantee the browser immediately deletes the cookie when the user stops sending requests.

### 2.3. Inactivity timeout vs. absolute timeout

Applications must clearly define which type of limit applies:

| Policy | Termination condition | Purpose |
|---|---|---|
| Inactivity (idle timeout) | No request accesses the session for a period | Reduces lifetime of abandoned sessions |
| Absolute lifetime | Elapsed time since login or session creation | Caps continuous usage lifetime of credentials |
| Explicit revocation | User logs out, changes password, or admin revokes | Ends session on a business or security event |

Configuring `maxInactiveInterval` alone does not create an absolute lifetime limit. When such a limit is needed, the application can store the initial authentication timestamp in a session attribute or authentication store, then check it on every protected request. Never reset the initial timestamp on every request, or the absolute policy turns into a sliding timeout.

## 3. Explicitly deleted or invalidated sessions

### 3.1. Calling invalidate on logout

`HttpSession.invalidate()` terminates the current session. Once invalidated, the application must not continue using the session object as a valid session. Operations accessing the state of an invalidated session can throw `IllegalStateException`.

Servlet example:

```java
@PostMapping("/logout")
public ResponseEntity<Void> logout(HttpServletRequest request) {
    HttpSession session = request.getSession(false);
    if (session != null) {
        session.invalidate();
    }
    return ResponseEntity.noContent().build();
}
```

`getSession(false)` is critical in logout flows: it retrieves only an existing session and does not create a new one. Using `getSession()` after the user has already logged out could create a brand-new session just to terminate it.

When using Spring Security, default logout configuration typically invalidates the HTTP session. If customizing logout handlers, verify that invalidation and session cookie deletion still occur. Never delete only the browser cookie while leaving authenticated session data intact in the repository.

### 3.2. Revoking sessions from elsewhere

An application may need to terminate sessions outside the current logout request, for example:

- User changes their password and organization policy requires revoking old sessions.
- Administrator locks an account or forces re-login.
- System detects suspicious activity and must invalidate a session.
- User chooses to log out of all devices.

With Spring Session, session data resides in a shared repository so a deletion is observable by other instances. At the repository layer, deletion is commonly expressed with `deleteById(sessionId)`; in Servlet code, prefer `HttpSession.invalidate()` for the current request's session. When managing other sessions, use the session management API appropriate for your repository and Spring Session version.

To log out all devices, the application needs to know which session IDs belong to the account. You can maintain an index linking accounts to sessions, or use Spring Security's session management mechanisms where appropriate. You cannot infer all session IDs of a user from a single session cookie alone.

### 3.3. Deleting session data and deleting cookies

Both operations must be treated as two halves of the same flow:

1. Invalidate or delete server-side session data.
2. Send a response instructing the browser to delete the cookie carrying the session ID.

Spring Session integrates with cookie session ID resolution. When the application invalidates a session through the filter and repository, the resolver can send an expired cookie to the browser. If the application manages cookies manually or uses a custom cookie name, ensure the deletion response uses the exact name, `Path`, and domain used when creating the cookie. A cookie is deleted only if its identifying attributes match the original cookie.

Deleting a cookie does not revoke a copy of the session ID already captured by an attacker. Thus, deleting the data in the repository is the decisive step so the old session ID can no longer grant access.

## 4. When a session ID is sent but not found in the repository

### 4.1. Common causes

A request may carry the cookie `SESSION=abc123`, yet the repository no longer holds a session with ID `abc123`. Causes include:

- The session exceeded its inactivity duration and was considered expired by the repository.
- The user logged out and the session was deleted.
- An administrator or security flow revoked the session.
- The browser sent an old cookie after session data expired or was cleaned up.
- The client sent a random, truncated, malformed, or cross-application ID.
- The request arrived at a different environment, namespace, or data store than where the session was created.

For requests carrying an invalid ID, the application must never treat the cookie as proof that the user is logged in. Authentication state must be derived from valid session data and other valid authentication credentials.

### 4.2. getSession(false) and getSession()

The Servlet API offers two ways to retrieve a session with different behaviors:

```java
HttpSession existing = request.getSession(false);
if (existing == null) {
    // No valid session is attached to this request.
    return ResponseEntity.status(HttpStatus.UNAUTHORIZED).build();
}

HttpSession session = request.getSession();
// If no valid session exists yet, this call may create a new session.
```

`getSession(false)` returns `null` if the request has no valid session. This is usually the right choice when checking login status or serving endpoints restricted to authenticated users.

`getSession()` requests retrieving or creating a session. If a request sends an old cookie whose data the repository cannot find, the session management layer may create a new session. That new session does not restore the old login state; it is merely a fresh, unauthenticated session until the application runs a login flow.

Avoid calling `getSession()` blindly in filters, interceptors, or authentication-check endpoints. Doing so can create sessions for anonymous requests, inflate session counts, and blur the distinction between unauthenticated users and users whose sessions were revoked.

### 4.3. Invalid session IDs vs. authentication-invalid sessions

A session may still exist while the authentication inside it is no longer acceptable. For example, the session remains in the repository, yet the account was locked or access permissions changed. This differs from not finding the session at all.

Applications should validate both layers:

1. Does the session ID map to an active session?
2. Are the user and permissions stored or referenced in that session still permitted access?

When rapid revocation is required, the application can delete sessions or check a security version on the account. Storing roles in the session long-term without an update or revocation mechanism allows stale permissions to persist until the session expires.

## 5. Session lifecycle in Spring Session

### 5.1. Role of SessionRepositoryFilter

In a Servlet application, `SessionRepositoryFilter` wraps the request and response to map the `HttpSession` API to a Spring Session-managed session. When a request arrives, the filter reads the session ID via `HttpSessionIdResolver`, queries the repository, and provides the corresponding session to application code. When the request finishes, changes are saved according to the repository's persistence mechanism.

General flow:

```mermaid
flowchart TD
    A[Request with session ID cookie] --> B[SessionRepositoryFilter]
    B --> C{Repository finds valid session?}
    C -- Yes --> D[Restore HttpSession]
    C -- No --> E[getSession(false) returns null]
    D --> F[Application handles request]
    E --> F
    F --> G{Application requests session creation?}
    G -- Yes --> H[Create new session and save to repository]
    G -- No --> I[Do not create session]
    H --> J[Commit response and update cookie if needed]
    I --> K[Response]
    J --> K
```

This diagram illustrates the conceptual flow. Writing data, setting TTLs, and updating cookies depend on the repository, resolver, and when the response is committed.

### 5.2. Redis: TTL and expiration events

With the Redis repository, Spring Session stores session data in Redis and sets a corresponding expiration. Redis can expire keys automatically when TTL elapses. When Redis performs physical deletion and when the application observes the expiration event do not necessarily match the configured timeout second-for-second.

Spring Session Redis can use Redis keyspace notifications to detect expired keys and publish session events. This capability depends on keyspace notification configuration and how Redis is deployed. If notifications are disabled, restricted, or not forwarded in a cluster environment, the application must not assume every expiration event is delivered exactly once.

Some storage mechanisms retain metadata or auxiliary keys briefly after a session expires to support event processing. Therefore, a key still being visible in a Redis admin tool does not necessarily mean the session is still considered valid. Use the repository API and expiration checks rather than inferring validity solely from the presence of an internal key.

### 5.3. JDBC: expiration timestamps and record cleanup

With the JDBC repository, session data is typically stored in Spring Session tables alongside an expiration timestamp. On query, the repository can treat an expired session as invalid even before its row is physically deleted from the table.

A periodic cleanup job deletes expired rows to prevent unbounded table growth. The cleanup interval affects when records vanish from the database, but should not alter the rule that expired sessions cannot continue authenticating requests. Table names, schemas, and cleanup schedules must match your Spring Session version and deployment configuration.

| Aspect | Redis | JDBC |
|---|---|---|
| Lifetime | TTL on stored data and repository logic | Expiration timestamp stored with the record |
| Cleanup | Redis handles TTL; repository may use auxiliary keys for events | Cleanup task removes expired records |
| Events | Receiving expiration events depends on keyspace notifications and Redis config | Event emission and timing depend on implementation and cleanup path |
| Validity check | Use repository, not merely key existence | Use repository, not merely row existence in the table |

## 6. Session lifecycle events

Spring Session provides lifecycle events such as `SessionCreatedEvent`, `SessionDeletedEvent`, and `SessionExpiredEvent`. They let the application observe when sessions are created, explicitly deleted, or expire. Which events fire and when depends on the specific repository and its required configuration.

Event listener example:

```java
@Component
public class SessionLifecycleListener {

    @EventListener
    public void onSessionExpired(SessionExpiredEvent event) {
        String sessionId = event.getSessionId();
        // Record metrics or log expiration event.
    }

    @EventListener
    public void onSessionDeleted(SessionDeletedEvent event) {
        String sessionId = event.getSessionId();
        // Record session deletion operation.
    }
}
```

The event imports belong to the `org.springframework.session.events` package. Check the API of your Spring Session version if you need additional details from the event object.

### 6.1. What are events good for?

Events suit observability and auxiliary synchronization tasks, such as:

- Logging when a session expired or was revoked.
- Updating active session count metrics.
- Sending security notifications per application policy.
- Cleaning up reproducible auxiliary data linked to a session ID.
- Signaling other components to refresh display state.

Never place business logic that cannot tolerate loss inside an expiration event listener. Notifications can arrive late, be lost during infrastructure incidents, or be re-delivered depending on deployment mechanics. If a critical action must run—such as revoking permissions, closing a transaction, or recording mandatory audit logs—ensure that action has a durable, idempotent, retryable mechanism independent of session events.

### 6.2. Distinguishing deletion and expiration in event handling

`SessionDeletedEvent` represents a deleted session, usually from an explicit action. `SessionExpiredEvent` represents a session that expired by timeout. Both events may trigger similar auxiliary cleanup, yet carry different operational meanings. For example, explicit logout metrics should be separated from timeout metrics so product teams understand user behavior.

Do not assume every vanishing session emits an event received by every instance. If accurate statistics are required, design a dedicated audit data source and clearly understand the repository's event delivery guarantees.

## 7. Handling an unreachable repository

Not finding a session and being unable to reach the repository are two completely different situations:

- Repository responds successfully without the session ID: the session does not exist or is no longer valid.
- Redis/JDBC connection times out, is refused, or errors: the application cannot determine session state.

Never interpret a connection failure as "user is not logged in" and silently create an anonymous session when the request requires authentication. For protected endpoints, fail closed: never grant access when the session cannot be verified. Return an appropriate temporary service error, log with a correlation ID, and trigger operational alerts.

Items to configure and monitor:

- Connection and query timeouts so requests do not hang indefinitely.
- Connection pools sized adequately without overwhelming Redis or the database.
- Session read/write error counts, latency, active connections, and repository health.
- Bounded retry policies; avoid aggressive retries that overload the store.
- Distinct responses for public requests vs. authentication-required requests.

Do not automatically delete cookies on transient network errors. A temporary error does not prove the session expired; deleting the cookie can cost users their sessions even though data remains intact in the repository. Run cookie-deletion flows only when the application confirms the session is invalid or the user is actively logging out.

## 8. Request contention and session lifecycle changes

A single browser can send multiple concurrent requests. For example, request A is loading account data while request B submits a logout. Both may start while the session is still valid. If B deletes the session before A finishes, the final outcome depends on read/write timing and how the repository handles those operations.

Situations to watch for:

1. **Read request starts before expiration:** a request may have restored the session right before timeout, while a subsequent request can no longer find it.
2. **Logout runs concurrently with an update:** an update request may have read data before logout deleted the session. Do not assume the in-flight update is automatically aborted.
3. **Request creates a new session after the old one disappears:** if code calls `getSession()` when a lookup misses, a new session may be created. It does not inherit the authentication state of the old session.
4. **Multiple instances updating concurrently:** requests on different instances may write data in different orders. Do not use the session to hold business state requiring complex transactions.

To lower risk, use `getSession(false)` in session-checking steps, perform authorization checks close to sensitive operations, keep sessions small, and keep business data requiring consistency in the business data store. If the application must guarantee logout takes effect immediately even for in-flight requests, add a revocation check or authentication version check when processing critical operations.

## 9. Testing expiration, deletion, and missing sessions

Tests should use a real repository or equivalent integration environment when verifying TTLs, cleanup, and events. `MockHttpSession` alone cannot prove Redis/JDBC persisted and expired data properly.

| Scenario | How to execute | Expected result |
|---|---|---|
| Valid session | Log in, send next request with received cookie | Request accesses session information |
| Idle timeout | Set short timeout, wait past deadline, then send request | Old session is no longer authenticated |
| Explicit logout | Log in, then call logout endpoint | Repository no longer accepts old session; response deletes cookie per config |
| Stale cookie | Keep cookie after timeout or logout and resend | Request is treated as having no valid session |
| Avoid unintended creation | Send non-existent cookie to endpoint using `getSession(false)` | No new session is created solely from checking |
| Intentional session creation | Send request to flow allowed to create sessions | New session has a new ID and is unauthenticated |
| Cross-instance revocation | Create session via A, delete via B, send old cookie to A | A also rejects the deleted session |
| Transient repository failure | Disconnect or time out Redis/JDBC in test environment | Request follows service-error policy without granting unauthorized access |
| Lifecycle events | Observe events on create, delete, and expire | Appropriate events fire per repository capabilities and config |

Simple test example verifying no session is created when none exists:

```java
@Test
void shouldNotCreateSessionWhenLookupUsesFalse() {
    MockHttpServletRequest request = new MockHttpServletRequest();

    HttpSession session = request.getSession(false);

    assertNull(session);
}
```

This tests only basic Servlet behavior. Spring Session integration tests must send requests through the filter chain and real repository, then verify the same cookie against another instance or application context.

### 9.1. Multi-instance testing

A useful integration scenario:

1. Start two instances A and B sharing a Redis or JDBC repository.
2. Log in via A and capture the session cookie.
3. Send a request via B to confirm the session is restored.
4. Log out via B.
5. Resend the old cookie via A; A must treat the session as invalid.
6. Create a new session, let timeout elapse, and send the old cookie via the other instance.
7. Temporarily stop the repository and confirm protected requests are denied access when session state cannot be verified.

This scenario catches bugs often missed when testing a single instance: mismatched namespace settings, inconsistent cookie resolvers, unshared repositories, or an instance unexpectedly retaining local session state.

## 10. Common deployment errors

| Symptom | Possible cause | Investigation approach |
|---|---|---|
| Users logged out early | Idle timeout too short, mismatched TTL, or requests not refreshing session as expected | Check effective timeout, access timestamps, and cross-instance config |
| Access remains valid after logout | Only cookie deleted without deleting repository session; or endpoint skips invalidation | Inspect repository and logout handler |
| Browser keeps sending old cookie | Cookie not deleted or deletion response has wrong Path/Domain | Inspect `Set-Cookie` header, cookie name, Path, and Domain |
| Records remain in JDBC after timeout | Cleanup runs periodically; record is logically expired but not yet physically deleted | Check expiration time and cleanup schedule rather than merely counting rows |
| No expiration events received from Redis | Keyspace notifications or deployment config unsuitable | Check Redis config, permissions, and event delivery path |
| Repository errors treated as logout | Application conflates connection errors with missing-session lookup results | Separate infrastructure exceptions from empty lookup results |
| Anonymous requests create too many sessions | Filter or interceptor calls `getSession()` when only checking | Switch to `getSession(false)` on checking paths |

## 11. Application principles

- Set an idle timeout matched to application sensitivity and add an absolute lifetime if policy requires.
- Distinguish expiration, explicit deletion, missing session, and repository errors.
- Use `getSession(false)` when only inspecting a session; create new sessions only in flows that genuinely require them.
- On logout, invalidate server-side session data and delete the session cookie in the response.
- Use lifecycle events for observability and retryable auxiliary work; never place critical business logic exclusively inside an event listener.
- Verify event emission capabilities, TTL, and cleanup per specific repository.
- Test timeout, logout, stale cookies, cross-instance revocation, concurrent requests, and data store failures.
- When a session cannot be verified due to repository errors, never grant access based on unverified state.

A cookie only tells you the client is sending a session ID. Actual login state depends on whether Spring Session can restore a valid session from the repository and whether the application accepts the authentication details inside that session. Understanding the boundary between expired, deleted, and non-existent sessions enables proper handling in both standard Servlet flows and multi-instance Spring Session deployments.
