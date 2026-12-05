# Active Sessions, Marked-Expired Sessions, and Sessions Deleted from the Store

In a Spring Session application, a session can be in three states that administrators and developers frequently confuse: **active**, **marked expired by Spring Security for revocation**, and **deleted from the session store**. These three states have distinct meanings and transition points.

An active session is one that the repository still returns and has not been marked for revocation by session management policies. A session marked expired due to exceeding concurrent login limits may still have data remaining in Redis or JDBC; this marker instructs Spring Security to reject the session when the next request passes through `ConcurrentSessionFilter`. A session deleted from the repository can no longer be loaded by its old session ID, even if the browser still retains that cookie.

In addition, there is **inactivity expiration** (`maxInactiveInterval`). This is a Spring Session repository lifecycle rule, distinct from the expiration marker used by Spring Security when limiting session counts. Distinguishing these mechanisms helps properly build logged-in device views, concurrent session limits, remote logout, and multi-instance state checks.

## 1. Three states and one timeout mechanism to distinguish

### 1.1. Active session

A session can be considered active when:

- The repository still finds the session by ID.
- The session has not exceeded `maxInactiveInterval`.
- The session has not been marked for revocation by Spring Security's concurrent-session policy.
- Requests carrying the session ID are authenticated and processed normally through the Security filter chain.

With Spring Session, sessions are stored in a shared store such as Redis or JDBC. A request to instance A can create or update a session; the next request to instance B can reload that same session from the repository. Thus, active status does not depend on a single server's memory.

### 1.2. Session marked expired due to concurrent login limits

When a user logs in on a new session and exceeds `maximumSessions`, Spring Security can mark one or more old sessions as expired. By default, the concurrent-session strategy picks the least recently active session to mark expired. If configured to prevent logins over the limit, the new authentication may be rejected instead of marking an old session.

With `SpringSessionBackedSessionRegistry`, this marker state is saved alongside the session in the Spring Session store so all instances can see it. Marking does not mean the repository has deleted the session. The session can still be read as data, yet `SessionInformation.isExpired()` reports that the session is no longer allowed to continue under the concurrency policy.

### 1.3. Session deleted from the store

A session is deleted when the application or Spring Security performs an invalidate/delete operation, for example:

- The user logs out normally.
- `ConcurrentSessionFilter` processes a session marked expired and invokes logout handlers.
- An administrator proactively revokes a session via `SessionRepository.deleteById(sessionId)`.
- The repository deletes a session upon detecting that its inactivity timeout has elapsed.
- A physical cleanup task deletes expired rows or keys.

After the repository deletes a session, `findById(sessionId)` returns `null`. `SessionRegistry.getSessionInformation(sessionId)` also no longer returns corresponding session information if the registry reads directly from the Spring Session store.

### 1.4. Inactivity expiration is a separate mechanism

`maxInactiveInterval` defines how long a session is permitted to have no active requests. Once exceeded, the repository does not return that session as valid. With Redis or JDBC, physical data may be cleaned up later via TTL or cleanup jobs.

This is not the marker that `SessionInformation.expireNow()` uses to enforce concurrent login limits. A session may not have reached its inactivity timeout yet still be marked for revocation by Spring Security; conversely, a session can exceed its inactivity timeout without ever being marked by the concurrent-session strategy.

## 2. State comparison table

| State | Still found by repository? | Can continue authenticated requests? | Data deleted yet? | Deciding mechanism |
|---|---|---|---|---|
| Active | Yes | Yes, if authentication and authorization are valid | Not yet | Repository and Security filter chain |
| Marked expired due to concurrency | Typically yes, until invalidated or timed out | No, when request passes through configured `ConcurrentSessionFilter` | Not necessarily | `SessionInformation.isExpired()` and concurrency control |
| Deleted from store | No | No; old session ID cannot be reloaded | Yes, per repository operation | `deleteById`, `invalidate`, logout, or cleanup |
| Inactivity timeout elapsed | Repository does not return as valid session | No | Physical data may remain awaiting cleanup | `lastAccessedTime` and `maxInactiveInterval` |

For example, an account is allowed at most two concurrent sessions. The user already has sessions A and B. When logging in on device C, Spring Security may mark A expired. Immediately after marking, A still exists in Redis/JDBC, yet the next request carrying cookie A is detected by `ConcurrentSessionFilter` and invalidated. After this step, the repository no longer returns A. B and C remain active.

## 3. Inactivity timeout differs from revocation marking

### 3.1. `lastAccessedTime` and `maxInactiveInterval`

Spring Session determines inactivity timeout using two values:

- `lastAccessedTime`: timestamp of the most recent request associated with the session.
- `maxInactiveInterval`: maximum duration of inactivity.

Logical expiration timestamp:

\[
T_{expire}=T_{lastAccessed}+I_{maxInactive}
\]

If a valid request continues using the session before the deadline, the last access timestamp is updated and the expiration deadline shifts forward. This is a sliding timeout.

### 3.2. The repository is the source of truth for timeout validity

The `SessionRepository.findById(id)` API does not return expired sessions. With indexed Redis, the hash data may be kept for an extra buffer period to process expiration events; with JDBC, rows may await the next cleanup cron run. However, a session past its inactivity timeout is never considered valid simply because the key or row still physically exists.

Therefore, when verifying timeouts, use the repository or send a request through the application. Do not simply run `TTL` on Redis or `SELECT` a JDBC row and conclude the session is still active.

### 3.3. Concurrency markers do not alter timeouts

When `SessionInformation.expireNow()` is called on session information created by `SpringSessionBackedSessionRegistry`, the registry writes an internal marker attribute onto the session and saves it. This value represents the revocation decision from the concurrency policy; it does not alter `maxInactiveInterval` and does not set TTL to 0.

Do not manually create or edit that internal attribute in controllers. Use the `SessionInformation.expireNow()` API and `ConcurrentSessionFilter` so Spring Security coordinates the state. The name and storage format of the marker are implementation details, not an application contract to depend on directly.

## 4. Configuring Spring Security to use a shared session store

### 4.1. Why is `SpringSessionBackedSessionRegistry` needed?

Spring Security's default `SessionRegistryImpl` stores registry information in a single instance's memory. When running multiple instances, each node can hold a different session list. One node does not necessarily know about sessions created on another node, making concurrent login limits inconsistent.

`SpringSessionBackedSessionRegistry` retrieves session details from `FindByIndexNameSessionRepository`. Because the repository uses shared Redis/JDBC, instances can look up sessions for the same principal and observe expired markers written to sessions.

The repository must support `FindByIndexNameSessionRepository` and lookups by principal. The principal name provided by Spring Security must match the string indexed by Spring Session. If the resolver does not record the principal or the two sides normalize names differently, the session list may be incomplete.

### 4.2. Example configuring a two-session limit

The example below uses the Servlet stack, Spring Security Java DSL, and a Spring Session repository supporting principal indexing:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.session.SessionRegistry;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;
import org.springframework.session.security.SpringSessionBackedSessionRegistry;

@Configuration
public class SecurityConfiguration {

    @Bean
    SessionRegistry sessionRegistry(
            FindByIndexNameSessionRepository<? extends Session> sessionRepository) {
        return new SpringSessionBackedSessionRegistry<>(sessionRepository);
    }

    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http,
            SessionRegistry sessionRegistry) throws Exception {
        return http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/login", "/assets/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(form -> form.permitAll())
            .sessionManagement(session -> session
                .maximumSessions(2)
                .sessionRegistry(sessionRegistry))
            .build();
    }
}
```

The example focuses solely on concurrent-session configuration. The application still needs appropriate configuration for the authentication provider, CSRF, cookies, HTTPS, and authorization rules. Exact API names may vary by Spring Security version; use a BOM compatible with the running Spring Session version.

### 4.3. Two policies when exceeding the maximum sessions

Spring Security supports two behaviors:

| Policy | Outcome when a new login exceeds the limit |
|---|---|
| Default: allow new login | Marks old sessions exceeding the limit as expired, typically selecting the least recently active; old session is invalidated when accessed again |
| Prevent logins exceeding the limit | Rejects the new authentication with `SessionAuthenticationException`; existing sessions continue working |

With the DSL API of supported Spring Security versions, you can select the prevent-login behavior using `maxSessionsPreventsLogin(true)` in the session management configuration. Verify the exact API for your project's version.

### 4.4. `ConcurrentSessionFilter` processes the marker

This filter performs two critical tasks:

1. Looks up `SessionInformation` by the request's session ID.
2. If `isExpired()` is `true`, invokes logout handlers—typically to invalidate the session—and then invokes `SessionInformationExpiredStrategy` to decide the response.

If the session is not marked expired, the filter updates the last request timestamp in the registry. With `SpringSessionBackedSessionRegistry`, session data is retrieved from the repository rather than an independent in-memory registry.

This means the revocation marker is enforced on the next request passing through the Security filter chain. If an application bypasses the filter or uses a session access path without concurrency checks, the marker does not automatically turn into a repository deletion command.

## 5. Lifecycle of a session marked expired

### 5.1. From new login to revoking the old session

```mermaid
sequenceDiagram
    participant C as Browser C
    participant Old as Old Browser
    participant A as Instance A
    participant B as Instance B
    participant R as Shared Redis/JDBC
    C->>A: Log in with same principal
    A->>R: Find sessions by principal
    R-->>A: Old sessions A and B
    A->>R: Write expired marker for session A
    A-->>C: New login succeeds
    Note over R: Session A data still present
    Old->>B: Request with session ID A
    B->>R: Read session A and marker
    R-->>B: SessionInformation.isExpired = true
    B->>R: Logout handler invalidates/deletes A
    B-->>Old: Session expired response
    Note over R: Session A deleted from repository
```

These steps can occur on different instances. The essential condition is that all instances use the same repository, the same principal index, and the same Spring Security configuration.

### 5.2. Marking does not mean immediate deletion

Once `expireNow()` completes, the marker has been saved onto the session. The repository can still return the session when looked up by ID because it has not been deleted and may not have exceeded its inactivity timeout. `SpringSessionBackedSessionRegistry` reconstructs `SessionInformation` from the session and restores the expired flag from the saved marker.

This allows the marker to survive instance restarts and be visible to other nodes. It also explains why checking keys in Redis immediately after a new login may still show the old session.

### 5.3. The next request performs the actual invalidation

When the old browser sends a request, `ConcurrentSessionFilter` recognizes the marked session. The filter invokes logout handlers and the expired-session handling strategy. The default logout handler typically invalidates `HttpSession`, causing Spring Session to delete the session in the repository and publish a session-destroyed event if supported by the repository.

If the old browser never sends another request, the session may remain in the store until inactivity timeout or cleanup. Thus, the marker is a pending revocation state executed on the next request; it is not an immediate physical data purge mechanism.

## 6. Session deleted from the repository

### 6.1. Deletion via `HttpSession.invalidate()`

Within a Servlet request, logout or business flows can invalidate the session:

```java
@PostMapping("/account/logout-all-current")
public void logoutCurrent(HttpServletRequest request) {
    HttpSession session = request.getSession(false);
    if (session != null) {
        session.invalidate();
    }
}
```

This example illustrates invalidating the current session; in real applications, use Spring Security logout so `LogoutHandler` instances jointly clear `SecurityContext`, cookies, and sessions as configured. Do not call `invalidate()` when `getSession(false)` returns `null`.

### 6.2. Remote deletion via the repository

To revoke a session on another device, an administrative service can use the repository:

```java
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;
import org.springframework.stereotype.Service;

@Service
public class RemoteSessionRevocationService {

    private final FindByIndexNameSessionRepository<? extends Session> repository;

    public RemoteSessionRevocationService(
            FindByIndexNameSessionRepository<? extends Session> repository) {
        this.repository = repository;
    }

    public void revoke(String sessionId) {
        this.repository.deleteById(sessionId);
    }
}
```

Once `deleteById` completes, the repository no longer returns the session for the old ID. Cookies on the remote device may persist until the browser receives a cookie-deletion directive or clears them itself, yet the old ID cannot restore a deleted session.

Endpoints invoking this service must verify session ownership, administrative privileges, and target principal. Never allow clients to submit an arbitrary session ID to delete another user's session.

### 6.3. `removeSessionInformation()` does not necessarily delete Spring Session data

With `SpringSessionBackedSessionRegistry`, the registry does not maintain a separate copy of sessions. It reads data from `FindByIndexNameSessionRepository`. Several `SessionRegistry` methods—including `registerNewSession`, `refreshLastRequest`, and `removeSessionInformation`—do not manage the session store the way in-memory `SessionRegistryImpl` does.

If the goal is to delete session data, use `SessionRepository.deleteById` or invalidate `HttpSession` through the appropriate flow. Do not call `SessionRegistry.removeSessionInformation` and assume Redis/JDBC has been deleted.

## 7. Querying and displaying a user's sessions

### 7.1. Using `FindByIndexNameSessionRepository`

A repository with principal indexing can find a user's sessions:

```java
Map<String, ? extends Session> sessions =
    sessionRepository.findByPrincipalName(username);
```

The result is a map keyed by session ID. From each session, you can read `creationTime`, `lastAccessedTime`, `maxInactiveInterval`, and attributes explicitly chosen for storage by the application. Do not expose all session attributes since they may contain `SecurityContext`, tokens, or sensitive data.

### 7.2. Using `SessionRegistry`

`SessionRegistry.getAllSessions(principal, includeExpiredSessions)` returns a list of `SessionInformation` for the principal. The `includeExpiredSessions` parameter determines whether sessions marked expired are also included.

```java
List<SessionInformation> all = sessionRegistry.getAllSessions(principal, true);

for (SessionInformation info : all) {
    String sessionId = info.getSessionId();
    Date lastRequest = info.getLastRequest();
    boolean markedExpired = info.isExpired();
}
```

`SessionInformation.isExpired()` reflects Spring Security's concurrency marker. It is not a general check substituting for `Session.isExpired()` caused by inactivity timeouts. If the repository has deleted the session, that entry typically no longer appears in the Spring Session-backed registry.

### 7.3. Limitation of `getAllPrincipals()`

`SpringSessionBackedSessionRegistry` does not support `getAllPrincipals()` because Spring Session can look up sessions for a known principal but does not provide a list of all principals currently holding sessions. Spring Security does not need to call this method for standard concurrent-session flows; this limitation affects administrative screens wanting to list every logged-in account.

If a system-wide dashboard is needed, build a dedicated index or session management table for administrative queries. Do not call `getAllPrincipals()` expecting it to work with the Spring Session-backed registry.

### 7.4. Principals must be indexed consistently

`SpringSessionBackedSessionRegistry` must derive the exact same principal string that Spring Session saved. If the application records the principal as an email while the registry queries by username, results may be empty. Ensure consistency:

- Use a stable identifier, such as normalized username or account ID.
- Configure an appropriate `IndexResolver` or principal attribute.
- Keep casing and tenant rules consistent.
- Test login through the real authentication filter to verify the principal index is written.

## 8. Managing concurrent session counts

### 8.1. Limiting session counts

Session limits can apply across all accounts or vary by role/account type. `maximumSessions(2)` allows up to two sessions per principal. The value `-1` in older APIs denotes unlimited; newer versions may provide `SessionLimit` to represent dynamic limits.

When exceeding the limit, the decision is to reject the new login or mark an old session. Choose the policy per product requirements:

- Banking apps or sensitive systems may reject new logins to avoid automatically interrupting an active session.
- Consumer apps may allow new logins and mark the oldest session expired.
- Multi-device platforms may allow a higher limit or enforce separate per-device limits.

### 8.2. Least recently active session

When the policy marks an old session, Spring Security typically sorts by `lastRequest` in `SessionInformation` and picks the least recently active session. This is the request timestamp updated by the registry; it is not necessarily identical to session creation time or user login time.

With a Spring Session-backed registry, details are reconstructed from session and repository data. Ensure the filter updates access times and the principal index is saved properly. Otherwise, selection order may fail to accurately reflect recent activity.

### 8.3. Race conditions during concurrent logins

Checking session count and registering a new session is a read-then-write sequence. Two login requests for the same principal can concurrently read a session count below the limit and both get accepted. `maximumSessions` does not automatically turn the entire process into a distributed atomic transaction.

If strict limits are required under high concurrent login load, add per-principal coordination mechanisms, such as:

- A distributed lock with an expiration and proper fencing.
- A login management table with a unique constraint/transaction.
- A centralized session-issuing service executing check and registration inside a critical section.
- Concurrency testing and retry/idempotency handling.

Do not use sticky sessions to solve race conditions in a cluster with multiple instances and a shared session store.

## 9. Redis, JDBC, and physical deletion timing

### 9.1. Redis

With the Redis indexed repository, session hash data may be kept for a buffer period after the session hits its inactivity timeout so Spring Session can process expiration events and clean up indexes. A separate expiration key tracks the logical deadline. Therefore, a hash still existing does not prove the session is still active.

When a session is explicitly deleted, the repository deletes the data and Redis may emit keyspace notifications if configured appropriately. `SessionDeletedEvent` and `SessionExpiredEvent` are distinct lifecycle events. Not every Redis repository type supports the same indexing/event behavior; check the exact repository in use.

### 9.2. JDBC

With `JdbcIndexedSessionRepository`, sessions are stored in the `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES` tables. `EXPIRY_TIME` determines the logical deadline; a periodic cleanup job deletes expired rows. An expired row may remain physically present until the next cleanup run.

The JDBC repository does not emit session lifecycle events in the same way as the Redis indexed repository. If the application requires auditing or resource cleanup upon logout/revocation, handle it explicitly in the business flow or build a dedicated notification mechanism.

### 9.3. Physical state is not the authentication source of truth

In both Redis and JDBC, never use seeing a key or row as the sole basis for allowing access. Always rely on the Spring Session repository and Spring Security filter chain. The store may retain data for cleanup purposes while requests must already be rejected.

## 10. Testing the three states

### 10.1. Testing an active session

1. Log in and obtain the session cookie.
2. Verify `findById(sessionId)` returns the session.
3. Verify principal lookup finds the session.
4. Send a request to a protected endpoint and verify the user remains authenticated.
5. Check that `SessionInformation.isExpired()` is `false`.

### 10.2. Testing a session marked expired

1. Configure `maximumSessions(1)`.
2. Log in with the same account on browser A.
3. Log in with the same account on browser B with the policy allowing new logins.
4. Query `SessionRegistry.getAllSessions(principal, true)` and confirm session A is marked expired.
5. Verify the repository can still return session A before the old request is processed, provided inactivity timeout has not elapsed.
6. Send a request from browser A; `ConcurrentSessionFilter` must invoke logout handlers and return the response per the expired strategy.
7. Verify session A has been invalidated/deleted while session B remains active.

Do not test only the redirect page. Verify the marker, the repository, and the authentication state after the request.

### 10.3. Testing a session deleted from the store

1. Create a session and record its ID in the test environment.
2. Invoke logout or `deleteById`.
3. Verify `findById(sessionId)` returns `null`.
4. Verify `getSessionInformation(sessionId)` no longer returns session information.
5. Send a request with the old cookie; the application must not restore the old login state.

### 10.4. Testing multiple instances

Run two instances A and B sharing Redis/JDBC:

- Create a session on A, look it up on B.
- Mark expired on A, verify B sees the marker.
- Send the old request through B, verify the filter invalidates the session.
- Verify the deleted session cannot be reloaded by A.
- Repeat when an instance restarts between steps.

This testing confirms that state does not depend on a single node's local registry.

### 10.5. Testing concurrent logins

Send multiple login requests for the same principal nearly simultaneously. Record final session counts, expired markers, and authentication results. If the limit is a hard constraint, test race conditions and verify additional lock/transaction mechanisms.

## 11. Common issues

| Symptom | Possible cause | How to check |
|---|---|---|
| Session is marked yet Redis key still visible | Concurrency marker does not delete the session immediately | Check `SessionInformation.isExpired()` and the next request through `ConcurrentSessionFilter` |
| Old session still works on one node | Missing `ConcurrentSessionFilter`, different registries, or nodes not sharing the same store | Check Security filter chain, registry bean, and repository namespace |
| `getAllSessions` finds no sessions | Principal index not written or principal string mismatch | Check index resolver and principal value in session |
| `getAllPrincipals()` throws exception | This is a limitation of `SpringSessionBackedSessionRegistry` | Use a dedicated admin source if listing all principals is needed |
| `removeSessionInformation` does not delete Redis/JDBC | Spring Session-backed registry is not a repository deletion API | Use `deleteById` or invalidate the session |
| Cookie still remains after logout | Old cookie not cleared in browser or response ignored | Check `Set-Cookie`; verify the repository deleted the session |
| Session gone from Redis yet cookie still sent | Cookie holds old ID; server-side session was deleted | Next request must be treated as unauthenticated |
| Two concurrent logins exceed limit | Non-atomic check-count/register | Add per-principal coordination and test race conditions |
| Session revoked yet secondary resources remain | Cleanup/event not handled or repository does not emit corresponding event | Clean up resources on logout path and have fallback timeouts/reconciliation |
| Some sessions considered older than reality | Last-request not updated or node clocks skewed | Check filter, `lastAccessedTime`, clocks, and cluster config |

## 12. Multi-session lifecycle management workflow

When designing features to view and revoke multiple sessions, follow this sequence:

1. Choose a shared repository supporting principal indexing and verify all instances use the same configuration.
2. Establish a stable principal and ensure the repository writes the index accurately.
3. Configure `SpringSessionBackedSessionRegistry` for Spring Security concurrent-session control.
4. Choose the limit-exceeded policy: mark old sessions or reject new logins.
5. Ensure `ConcurrentSessionFilter` processes marked sessions and invokes logout handlers.
6. Distinguish concurrency markers from inactivity timeouts and repository deletion operations.
7. For remote logout, use `deleteById` or an authorization-protected invalidation flow.
8. When displaying status, use `SessionRegistry` to detect expired markers and the repository to verify the session still exists.
9. Test the subsequent request after marking, logout, stale cookies, and cross-instance requests.
10. If session limits are a hard constraint, add coordination mechanisms for concurrent logins.

An active session is a session still served by the repository and not marked for revocation by Security. A session marked expired by concurrent-session control may still have data in the store; the marker is enforced by `ConcurrentSessionFilter` on the next request. A session deleted from the repository can no longer be loaded by its old ID. Inactivity timeout is a separate rule based on `lastAccessedTime` and `maxInactiveInterval`. Clearly separating these states enables systems to manage concurrent logins accurately across multiple instances and avoid confusing physically lingering data with a session still permitted access.

## References

- [Spring Session — Spring Security Integration and Concurrent Session Control](https://docs.spring.io/spring-session/reference/spring-security.html)
- [Spring Session API — SpringSessionBackedSessionRegistry](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/security/SpringSessionBackedSessionRegistry.html)
- [Spring Security API — SessionRegistry](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/core/session/SessionRegistry.html)
- [Spring Security API — SessionInformation](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/core/session/SessionInformation.html)
- [Spring Security API — ConcurrentSessionControlAuthenticationStrategy](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/authentication/session/ConcurrentSessionControlAuthenticationStrategy.html)
- [Spring Security API — ConcurrentSessionFilter](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/session/ConcurrentSessionFilter.html)
