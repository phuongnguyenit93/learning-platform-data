# Role Changes, Account Locking, and the Need to Revoke Existing Sessions

Spring Security authenticates users and places authentication details into `SecurityContext`. In Servlet applications using sessions, this context is typically stored in `HttpSession`; Spring Session can store that session in Redis, JDBC, or another shared store. Therefore, when an administrator changes roles, revokes permissions, locks an account, or resets a password, previously authenticated sessions must be considered.

An account-locking action usually blocks the next login attempt, but does not automatically invalidate existing sessions. Likewise, updating a role in the users table does not automatically modify `Authentication` already stored inside sessions. If policy requires changes to take effect immediately, the application must proactively find and revoke old sessions, or check current status/permissions on every request. This lesson covers how to distinguish these two needs, how to use the principal index and Spring Security's session registry, along with race conditions and tests required when running multiple instances.

## 1. SecurityContext and Sessions Persist Across Multiple Requests

After successful authentication, Spring Security creates an `Authentication` object containing the principal and `GrantedAuthority` entries. `SecurityContext` holds that `Authentication`. In Servlet applications using session-based authentication, `SecurityContext` is stored in the HTTP session so subsequent requests can restore the user's identity without re-entering credentials.

Spring Session replaces the Servlet container's session storage with a shared repository. If Spring Security saves `SecurityContext` in `HttpSession`, that context is also persisted alongside the session in the Spring Session repository.

```mermaid
flowchart TD
    A[User logs in] --> B[AuthenticationProvider authenticates]
    B --> C[Authentication contains principal and authorities]
    C --> D[SecurityContext]
    D --> E[SecurityContextRepository saves to HttpSession]
    E --> F[Spring Session repository]
    F --> G[(Shared Redis / JDBC)]
    H[Subsequent request] --> I[Restore HttpSession]
    I --> J[Restore SecurityContext]
    J --> K[Authorization checks authorities]
```

A session can outlive the initial `Authentication` instance in process memory. When a new request reaches another instance, Spring Security restores the context from the session store. The authorities in the context typically reflect permissions as of authentication time or when the context was last saved.

This leads to two consequences:

- Changing user data in the database does not automatically update `Authentication` objects sitting inside existing sessions.
- Deleting or invalidating a session in the shared repository prevents subsequent requests from restoring context from that session.

Spring Session provides session storage and lifecycle mechanisms. It does not automatically enforce business policies deciding when a role change or account lock must revoke all sessions.

## 2. Locking an Account and Revoking Sessions Are Two Different Actions

Spring Security can check account status during authentication. With `UserDetails`, common statuses include:

| Status | Meaning |
| --- | --- |
| isAccountNonLocked() | Account is not locked |
| isEnabled() | Account is currently enabled |
| isAccountNonExpired() | Account has not expired |
| isCredentialsNonExpired() | Credentials have not expired |

`AuthenticationProvider` implementations such as `DaoAuthenticationProvider` check account status during authentication according to configuration and implementation. If an account is locked, the next login attempt can be rejected with an account status error.

However, when a user is already logged in and has a `SecurityContext` saved in a session, setting `locked = true` in the database does not automatically locate and delete those sessions. Subsequent requests can continue restoring the old `Authentication` if the application has no additional checks.

| Admin Action | Default Effect to Understand | When to Revoke Sessions? |
| --- | --- | --- |
| Lock account | Blocks new authentication if AuthenticationProvider checks lock status | When the account is locked due to risk or policy requires active sessions to stop |
| Disable account | Blocks new authentication if provider checks isEnabled() | Typically should revoke all existing sessions |
| Change role or authority | Stored Authentication objects may still contain old roles | When reduced or changed permissions must take effect immediately |
| Reset password | Does not necessarily terminate the current session automatically | When policy requires logging out all devices after password change |
| Revoke access to one resource | Session may remain valid for other resources | May only need to check current permissions at the resource access point |
| Log out one device | Deletes or invalidates the selected session | Revoke the specific corresponding session |

Do not equate "cannot perform a new login" with "all already-logged-in sessions are blocked." The two goals require separate operations and tests.

## 3. Why Do Role Changes Not Automatically Update Stored Authentication?

Suppose user `alice` logs in at 09:00 with the authorities:

```text
ROLE_USER
ROLE_REPORT_VIEWER
```

Spring Security saves `Authentication` containing these authorities into `SecurityContext` in the session. At 10:00, an administrator removes `ROLE_REPORT_VIEWER` from the authorization table. Alice's next request can restore the old `Authentication` from the session and still carry the old authority if the application relies solely on the stored context.

Similarly, if Alice is promoted to `ROLE_ADMIN`, existing sessions may lack the new authority until re-authentication or context update.

Common approaches:

1. **Session revocation:** delete the principal's sessions so the user must re-authenticate and obtain new authorities.
2. **Dynamic permission checks:** fetch current permissions from a trusted data source when making access decisions, or use an authorization component that checks current version/permissions.
3. **Controlled SecurityContext refresh:** update the context inside the session through an explicit mechanism while handling caches and multiple instances.

For sensitive permission changes, session revocation is a straightforward way to force re-authentication. For systems with huge session counts or near-instant permission change requirements, checking current version/permissions on sensitive requests may fit better. Neither option should be chosen without accounting for latency, caching, and availability of the permission data source.

## 4. Finding Sessions by Principal

To revoke all sessions of a user, the application needs to look up sessions by principal identity. Spring Session provides `FindByIndexNameSessionRepository` with `findByPrincipalName`.

```java
Map<String, ? extends Session> sessions =
        sessionRepository.findByPrincipalName(principalName);
```

The standard index name is `FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME`. With repositories supporting principal indexing, Spring Session can index sessions by the principal name from the `SecurityContext` stored in the session. For instance, Redis indexed repositories and JDBC indexed repositories can provide this capability depending on version and configuration.

Key requirements:

- The runtime repository must implement `FindByIndexNameSessionRepository`.
- `SecurityContext` or the principal attribute must be saved in a way the index resolver understands.
- The query value must match the stored/indexed principal name.
- The application must use a stable, unique principal name within the system or tenant scope.

Not every `SessionRepository` supports querying by principal. If the implementation lacks indexing, `findByPrincipalName` cannot discover sessions by scanning all data on its own. Check the actual repository before building per-user revocation features.

In Spring Security applications, retrieve the principal name from `Authentication#getName()` or a server-verified identity. Never accept an arbitrary username from a query parameter and use it directly to delete sessions.

## 5. Revoking All Sessions by Principal

With a repository supporting principal indexing, a service can fetch the session map and delete each session by ID:

```java
import java.util.Map;

import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;
import org.springframework.stereotype.Service;

@Service
public class UserSessionRevocationService {

    private final FindByIndexNameSessionRepository<? extends Session> sessions;

    public UserSessionRevocationService(
            FindByIndexNameSessionRepository<? extends Session> sessions) {
        this.sessions = sessions;
    }

    public int revokeAll(String principalName) {
        Map<String, ? extends Session> found =
                sessions.findByPrincipalName(principalName);

        for (String sessionId : found.keySet()) {
            sessions.deleteById(sessionId);
        }

        return found.size();
    }
}
```

This service illustrates the repository operation. Endpoints calling this service must be protected by administrative permissions or allow users to revoke only their own sessions. Never return session IDs in the API response, never log the result map, and never let callers delete someone else's sessions simply by changing the principal name in the request.

When `deleteById` is called, the repository removes the session from the shared store. The next request carrying the old cookie will fail to restore `SecurityContext` from that session and will typically go through re-authentication. The browser cookie may remain until it expires or is deleted; an old cookie does not mean the server-side session still exists.

### 5.1. Revoking All Sessions Except the Current One

Some security UIs let users choose "log out of other devices" while keeping the active session. In that case:

1. Obtain the current session ID from the server-side request/session.
2. Find sessions by the authenticated principal.
3. Skip the current session ID.
4. Delete the remaining sessions.
5. Never include any session IDs in the response or logs.

Only use the current session ID provided by the server in the request context. Never trust an ID sent by the client in the request body to decide which session to keep.

## 6. Using SpringSessionBackedSessionRegistry with Concurrent Session Management

Spring Security has `SessionRegistry` to track login sessions, enforce concurrent session limits, and inspect session info. For sessions stored by Spring Session, `SpringSessionBackedSessionRegistry` connects `SessionRegistry` with `FindByIndexNameSessionRepository`, allowing the registry to query the shared repository instead of relying solely on one JVM's memory.

Conceptual configuration example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.core.session.SessionRegistry;
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;
import org.springframework.session.security.SpringSessionBackedSessionRegistry;

@Configuration
public class SessionRegistryConfiguration {

    @Bean
    SessionRegistry sessionRegistry(
            FindByIndexNameSessionRepository<? extends Session> repository) {
        return new SpringSessionBackedSessionRegistry<>(repository);
    }
}
```

The registry can then be used in Spring Security's session management configuration:

```java
@Bean
SecurityFilterChain securityFilterChain(
        HttpSecurity http,
        SessionRegistry sessionRegistry) throws Exception {

    http.sessionManagement(session -> session
            .maximumSessions(2)
            .sessionRegistry(sessionRegistry));

    return http.build();
}
```

The example above illustrates modern Servlet security configuration; exact APIs may vary by Spring Security version. `SpringSessionBackedSessionRegistry` requires a repository supporting principal indexing. Without indexing, the registry cannot provide complete session information per principal.

`maximumSessions(2)` limits concurrent sessions per Spring Security policy. It is a login-time and session-management control, not a replacement for session revocation workflows when administrators lock accounts or change permissions.

## 7. expireNow() Differs from Deleting Sessions from the Repository

In a traditional `SessionRegistry`, `SessionInformation` can be marked expired via `expireNow()`. Spring Security's `ConcurrentSessionFilter` checks session status on the next request and can log out a session marked as expired.

Distinguish the operations:

| Operation | Meaning |
| --- | --- |
| SessionInformation.expireNow() | Marks the session as expired; filter handles it when the session sends another request |
| SessionRepository.deleteById(sessionId) | Deletes the session from the shared repository |
| HttpSession.invalidate() / WebSession.invalidate() | Invalidates the current session through the web session abstraction |
| Delete client-side cookie | Instructs the browser to drop the cookie; does not delete server-side session data |

If the requirement is immediate revocation at the data store level, deleting the session via the repository is more direct. If using `SessionRegistry` and `expireNow()`, ensure `ConcurrentSessionFilter` is configured in the security chain and understand the session may only be blocked when the next request arrives.

In a multi-instance system, do not rely on a `SessionRegistry` that only stores state in each JVM's memory. Use `SpringSessionBackedSessionRegistry` with the shared repository when tracking sessions across nodes.

## 8. Account Locking and Session Revocation Workflow

A safe account-locking workflow should separate updating account state and revoking existing sessions into clear steps:

1. Authenticate the actor and check administrative permissions.
2. Update account state in the primary data source, e.g., `locked = true` or `enabled = false`.
3. Commit the account change.
4. Revoke sessions by principal in the shared repository.
5. Record an audit event without session IDs or cookies.
6. Monitor revocation errors and provide retry/reconciliation if the repository operation temporarily fails.

Pseudocode example:

```java
public void lockAccount(String principalName) {
    accountService.lockAndCommit(principalName);
    sessionRevocationService.revokeAll(principalName);
    auditService.recordAccountLocked(principalName);
}
```

This pseudocode illustrates business ordering; transaction management, events, and retries must be implemented according to your actual architecture. If the account database and session repository use two different data systems, no simple JDBC transaction atomically commits both.

Prefer committing the lock state before revoking sessions so new logins are blocked immediately when the provider checks the account. If session deletion fails after the lock commits, record the pending revocation work and retry. For sensitive systems, checking account status or a security version on critical requests blocks old sessions while awaiting revocation.

## 9. Race Condition When Logins Occur Concurrently with Revocation

A single `findByPrincipalName` followed by deleting all results is not atomic across the full account lifecycle. A race can happen:

1. The administrator locks the account and queries existing sessions.
2. A login request had already started before the lock status was committed.
3. That request finishes authenticating and creates a session after the list was queried.
4. The new session was not in the set of IDs just deleted.

Therefore, a one-time revocation may be insufficient if a login request is in flight or multiple nodes are processing concurrently. Additional safeguards are needed:

- `AuthenticationProvider` must check account locked/disabled status from a reliable state source.
- The login flow must check account status close enough to session creation.
- For strict revocation requirements, use a `securityVersion` or `credentialVersion` incremented when locking accounts, changing passwords, or modifying sensitive permissions.
- Sensitive requests compare the version in the session/context against the account's current version; on mismatch, clear context/session and require re-authentication.
- Revocation events can be published via an outbox or durable messaging so nodes and related services reprocess after transient disconnects.

Version example:

```text
Account:
  principal = alice
  enabled = false
  securityVersion = 18

Previously authenticated session:
  principal = alice
  securityVersion = 17
```

When a request carries session version 17 while the account is currently at 18, the application refuses to use the stale context. This check must sit in an appropriately ordered security filter or authorization layer, and any version cache must have an explicit invalidation policy. If a cache holds an old version for too long, immediate revocation is defeated.

Never store versions only in a static variable or single-instance local cache if the requirement applies cluster-wide. All instances must observe the same version source or receive reliable invalidation events.

## 10. Permission Changes: Full Revocation or Dynamic Checks?

Not every role change requires logging out every device. Classify impact levels:

| Change | Possible Strategy |
| --- | --- |
| Adding permission to view a low-sensitivity report | Can let the new permission take effect at next login or via controlled context refresh |
| Removing admin rights or access to sensitive data | Revoke old sessions or verify current authority/version before sensitive operations |
| Locking account due to suspected compromise | Block new logins, revoke all sessions, and check in-flight requests |
| Password change requested by user | Per policy, revoke other sessions while keeping or removing the current session |
| Employee offboarding | Disable account, revoke related sessions and tokens, synchronize to other services |

Dynamic permission checks can be implemented with `AuthorizationManager`, method security, or a service checking permissions at the business boundary. This applies updated permissions without always forcing a new session, though it increases reliance on the database/cache and can add latency.

If caching authorities, define TTL and invalidation rules. A role removed from the database yet remaining in cache or an old `Authentication` may still be accepted. For high-risk operations, check permissions in the business service before executing irreversible side effects.

## 11. Session Cookies, Tokens, and Other Authentication Types

Revoking Spring Session only affects sessions managed by Spring Session. If the system simultaneously uses other mechanisms, handle each separately:

- **Session cookie:** delete the session from the shared repository so subsequent requests cannot restore the session.
- **Stateless JWT bearer token:** deleting Spring Session does not invalidate already-issued JWTs. Use short token lifetimes, introspection, `jti`-based denylists, or server-checked token/security versions.
- **Refresh token:** revoke refresh tokens or token families in the authorization server/token store.
- **API keys or service-to-service credentials:** revoke keys in the credential management system.
- **Remember-me tokens:** handle the persistent token repository or corresponding remember-me mechanism.

If an access token is stored inside the session, deleting the session prevents the application from accessing it via the session. However, if the token was copied to the client or issued independently, it remains usable until expiration or token-level revocation.

Never claim "logged out of all devices" is complete if you only delete session cookies without handling refresh tokens, JWTs, or other credentials issued by the application.

## 12. Events and Auditing During Session Revocation

When a session is deleted or expires, Spring Session can publish lifecycle events such as `SessionDeletedEvent` or `SessionExpiredEvent` depending on repository and configuration. Applications can use listeners to clean up auxiliary data, such as WebSocket state or subscriptions tied to the session.

Listener example:

```java
@Component
public class SessionRevocationListener {

    @EventListener
    public void onSessionDeleted(SessionDeletedEvent event) {
        // Clean up auxiliary resources associated with the session.
        // Do not log the session ID or full attributes.
    }
}
```

Listeners should be idempotent because events may be reprocessed or delayed depending on infrastructure. Do not place unique, non-recoverable business actions inside a non-durable event notification if execution guarantees are required. For mandatory auditing, write audit records within the administrative workflow or via a durable outbox.

Audits should record the principal, actor, timestamp, reason, number of revoked sessions, and correlation ID. Never record cookies, session IDs, bearer tokens, or `SecurityContext` contents.

## 13. Protecting Administrative Endpoints and Revocation Operations

Endpoints that change permissions, lock accounts, and revoke sessions have high impact. You must:

- Allow only administrative roles or specific permissions to invoke account locking.
- Require re-authentication or MFA for sensitive operations if policy dictates.
- Verify permissions for the exact tenant and exact principal.
- Never trust a client-supplied principal name when the operation is "revoke my own sessions."
- Protect cookie/session-based state-changing endpoints with CSRF.
- Rate-limit or audit bulk revocation actions to prevent abuse.
- Never return session IDs or tokens in responses.
- Use idempotency or safe retry handling when clients retry lock/revoke requests.

For users managing their own devices, the server must take the principal from the current request's `Authentication`. If a user is allowed to revoke sessions of another principal (administrator), verify that permission server-side before querying the index.

## 14. Multi-Instance Operation

For revocation to take effect across the entire system:

1. All instances must use the same Spring Session repository or shared session store.
2. Cookie names, namespaces, serializers, and session configurations must be compatible across instances.
3. The principal index must be updated and queried on the shared repository.
4. Do not use a local-memory-only `SessionRegistry` when managing sessions across multiple nodes.
5. Instances must share the same account status/security version source or cache invalidation mechanism with bounded latency.
6. If multiple services issue tokens, coordinate token revocation across each system.

Deleting a session from shared Redis/JDBC prevents subsequent requests on other nodes from loading the old session. However, a request that already loaded `SecurityContext` before deletion may still be executing. Session revocation does not automatically abort an in-progress method. For sensitive operations, check account status/version right at business execution or use appropriate locking/authorization mechanisms.

Do not enable sticky sessions as a replacement for a shared repository. Sticky sessions can mask sharing bugs during testing without solving node switching, node restarts, or revocation triggered from another instance.

## 15. Testing Permission Changes and Session Revocation

Include integration tests using a real repository (such as Redis or JDBC) and at least two application instances for distributed deployments.

Key scenarios:

1. **Account locking:** log in successfully, lock the account, attempt a new login, and confirm the provider rejects it.
2. **Old session after lock:** retain a previously logged-in cookie, lock the account, revoke sessions, and confirm the old cookie cannot restore `Authentication`.
3. **Role change:** log in with an initial role, remove the role in the data source, and verify the chosen policy: sessions are revoked or dynamic authorization denies the old permission.
4. **Revoking multiple sessions:** log in as the same principal on multiple browsers/clients, invoke revoke-all, and confirm all sessions become invalid.
5. **Keeping the current session:** revoke other sessions while the current session continues working as required.
6. **Two instances:** log in on A, revoke on B, send the old cookie to A, and verify the session is no longer valid.
7. **Concurrent login:** trigger login concurrently with lock/revocation, and verify security version or account status checks block the new session per policy.
8. **SessionRegistry:** verify the registry sees sessions created on another instance and concurrent session limits work as configured.
9. **Out-of-session tokens:** verify JWTs/refresh tokens/API keys are revoked via their own mechanisms rather than assuming session deletion handles them.
10. **Audit and logs:** verify required audit records exist while no session IDs, cookies, or tokens appear in logs.

Do not only mock `FindByIndexNameSessionRepository` if the goal is to prove principal indexing is created and updated properly. Test a real repository to verify sessions are indexed by principal, deletion removes query results, and multiple instances observe the same state.

## 16. Common Mistakes

- **Only setting `locked = true`:** new logins are blocked, yet old sessions can still be restored.
- **Only changing roles in the database:** stored `Authentication` may retain old authorities.
- **Only deleting the browser cookie:** server-side sessions remain alive and copied cookies still work.
- **Using only a local `SessionRegistry`:** other instances are unaware of sessions created on other nodes.
- **Using a client-supplied principal:** can delete another account's sessions if permission checks are missing.
- **Assuming session deletion stops in-flight requests:** requests that already loaded the context can continue executing.
- **Ignoring races with new logins:** a session can be created after the revocation list query.
- **Using session deletion to revoke JWTs:** independent bearer tokens can remain valid.
- **Ignoring permission caches:** new sessions may still receive stale authorities from cache.
- **Logging session IDs in audits:** turns administrative logs into storage for sensitive credentials.

## 17. Implementation Checklist

Before releasing, confirm:

- [ ] Distinguished blocking new logins from revoking existing sessions.
- [ ] `AuthenticationProvider` checks account locked/disabled status at authentication time.
- [ ] Identified which role changes require immediate revocation and which use dynamic authorization.
- [ ] Repository supports principal indexing if per-principal revoke-all is required.
- [ ] Principal name comes from `Authentication` or a trusted, stable source.
- [ ] Session revocation service has proper authorization and does not expose session IDs.
- [ ] `SpringSessionBackedSessionRegistry` is used if a `SessionRegistry` over the shared repository is needed.
- [ ] Understood how `expireNow()` differs from deleting sessions from the repository.
- [ ] Account lock/role change workflows include error handling, retries, and auditing.
- [ ] Safeguards exist against races between new logins and revocation.
- [ ] JWTs, refresh tokens, remember-me tokens, and API keys are revoked via dedicated mechanisms.
- [ ] Instances share the session repository, principal index, and account status.
- [ ] Tested multiple sessions, multiple instances, concurrent logins, and old cookies after revocation.
- [ ] Logs/audits contain no cookies, session IDs, bearer tokens, or `SecurityContext`.

## 18. Knowledge Self-Check

You have mastered this lesson if you can answer:

- Why does locking an account not automatically remove already-logged-in sessions?
- Why does changing a role in the database not automatically update `GrantedAuthority` inside stored `Authentication`?
- How does `FindByIndexNameSessionRepository` support session revocation?
- When is `SpringSessionBackedSessionRegistry` used and what repository capability does it require?
- How does `SessionInformation.expireNow()` differ from `deleteById()`?
- Why must races between in-flight logins and revoke-all queries be handled?
- How does a security version help detect stale sessions?
- Why does deleting a Spring Session not automatically revoke independent JWTs or refresh tokens?
- What must be tested to prove revocation takes effect across every application instance?

Permission changes and account status updates only affect old sessions when the application has a mechanism to apply those changes. With session-based authentication, clearly decide when full session revocation is needed, use the principal index or shared registry to locate them, and add status/version checks on sensitive requests when immediate effect is required. Blocking new logins, revoking old sessions, and revoking independent tokens are distinct tasks that must be coordinated within a tested and audited workflow.
