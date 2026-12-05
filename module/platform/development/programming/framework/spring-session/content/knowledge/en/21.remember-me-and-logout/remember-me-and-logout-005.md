# Logging out the current session and revoking all sessions for a user

Spring Session manages the session lifecycle and stores sessions in a shared store such as Redis or JDBC. Spring Security uses that session to store `SecurityContext` in session-based authenticated applications. Therefore, logout must handle both authentication state and server-side session data.

Logging out the current session and revoking all sessions for a user are two distinct operations. Logging out the current session typically invalidates a single `HttpSession` and clears the `SecurityContext` of that request. Revoking all sessions requires finding sessions by principal and deleting them from the shared repository so other instances cannot restore old sessions either. If the application enables remember-me, remembered login tokens must be addressed separately because they can create new sessions after existing sessions are deleted.

This lesson covers Spring Security's standard logout flow, integration with Spring Session, finding and deleting sessions by principal, handling the current session during logout-all, revoking remember-me tokens, race conditions, and testing across multiple instances.

## 1. Distinguishing current logout from all-device logout

Suppose Alice logs in on her laptop, phone, and tablet. Each login can create a separate session, even though all belong to the principal `alice`.

| Operation | Scope | Result |
| --- | --- | --- |
| Log out current session | Single session of the current request | Active session is invalidated; Alice's other sessions remain active |
| Log out one device | Session ID securely identified on the server | Only the corresponding session is deleted |
| Log out all devices | All sessions belonging to Alice's principal | Existing sessions are deleted from the shared store |
| Lock account | Account status in the primary data store | Blocks new authentications; requires additional policy to revoke existing sessions |
| Revoke remember-me | Remembered login token | Prevents that token from creating a new login session per the configured token mechanism |

Do not treat deleting a cookie in the browser as equivalent to deleting the server-side session. The cookie only carries the session ID; if the session still exists in the repository and the cookie was copied, another request can still use that ID. Conversely, once the session is deleted in the repository, the old cookie may remain in the browser but no longer points to a valid session.

## 2. Logout flow in Spring Security and Spring Session

In a Servlet application, Spring Security typically handles logout via `LogoutFilter`. The filter intercepts requests to the logout URL, invokes the `LogoutHandler` chain, and then invokes `LogoutSuccessHandler`.

```mermaid
flowchart TD
    A[POST /logout] --> B[LogoutFilter]
    B --> C[LogoutHandler chain]
    C --> D[SecurityContextLogoutHandler]
    D --> E[Invalidate HttpSession]
    E --> F[SessionRepositoryFilter]
    F --> G[Delete session from Redis/JDBC]
    C --> H[RememberMeServices logout if configured]
    H --> I[Clear remember-me cookie/token per implementation]
    C --> J[Clear CSRF/authentication state per configuration]
    B --> K[LogoutSuccessHandler]
    K --> L[Redirect or success response]
```

`SecurityContextLogoutHandler` typically performs the main steps:

- Invalidates `HttpSession` if configured.
- Clears `Authentication` from `SecurityContext`.
- Clears `SecurityContext` from `SecurityContextHolder`.
- Saves an empty context via `SecurityContextRepository` when needed.

When Spring Session wraps the request with `SessionRepositoryFilter`, invalidating `HttpSession` translates into deleting the session through the repository. As a result, session data is removed from the shared store rather than only removed from an in-memory object inside one JVM.

Spring Session does not decide the logout endpoint or who is authorized to log out others. Spring Security provides the logout chain; the application must configure the filter, repository, and endpoint access rules properly.

## 3. Configuring current-session logout

With modern Spring Security, logout can be configured in `SecurityFilterChain`:

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(authorize -> authorize
            .requestMatchers("/login", "/assets/**").permitAll()
            .anyRequest().authenticated()
        )
        .logout(logout -> logout
            .logoutUrl("/logout")
            .invalidateHttpSession(true)
            .clearAuthentication(true)
            .logoutSuccessUrl("/login?logout")
        );

    return http.build();
}
```

This is an illustrative configuration for a Servlet application. With CSRF enabled by default, logout should be performed via `POST` and the request requires a valid CSRF token. Do not expose a `GET` endpoint that logs out or deletes sessions without a compelling reason, because `GET` can be triggered unintentionally by links, crawlers, or embedded content.

In a Spring Session application, `SessionRepositoryFilter` must be registered in the proper order so Spring Security operates on Spring Session's session wrapper. Spring Boot typically configures this filter via auto-configuration when dependencies and the repository are present. Avoid manually registering a second duplicate filter.

### 3.1. Session cookie after logout

When a session is invalidated through Spring Session, `HttpSessionIdResolver` is used to expire the session identifier on the client. With a cookie-based resolver, the response can emit an expired cookie per the cookie serializer configuration. If the application customizes the cookie name, domain, path, or resolver, verify that the expired cookie matches the issued cookie exactly.

Do not assume the cookie is always named `JSESSIONID`. Spring Session may use its own cookie name, such as `SESSION`, depending on configuration and version. `deleteCookies("JSESSIONID")` only works for the matching cookie name and path/domain; if adding `deleteCookies` manually, use the actual cookie name.

Current logout typically invalidates only the active session. Other sessions of the same principal remain active until a revoke-all operation runs.

## 4. LogoutHandler and LogoutSuccessHandler

`LogoutHandler` cleans up state on logout; `LogoutSuccessHandler` decides the response after the handlers complete.

Example adding an audit handler:

```java
public class LogoutAuditHandler implements LogoutHandler {

    @Override
    public void logout(
            HttpServletRequest request,
            HttpServletResponse response,
            Authentication authentication) {

        if (authentication != null) {
            // Log principal, timestamp, and correlation ID.
            // Do not log session ID, cookie, or token.
        }
    }
}
```

Registering the handler:

```java
http.logout(logout -> logout
    .addLogoutHandler(logoutAuditHandler)
    .logoutSuccessHandler((request, response, authentication) ->
        response.setStatus(HttpServletResponse.SC_NO_CONTENT))
);
```

Do not place logic that deletes all sessions inside a shared handler if the regular logout endpoint only means logging out the current device. Separate the URL and permissions for logout-all, or create a handler explicitly conditioned on that policy.

A logout handler should be idempotent: calling it again must not corrupt state or trigger unintended repeated business effects. If audit records must be persisted durably, do not rely solely on a log message that could be lost if the process stops.

## 5. Finding sessions for a principal

To revoke all sessions, the repository must support principal lookup. Spring Session provides `FindByIndexNameSessionRepository` with the `findByPrincipalName` method.

```java
Map<String, ? extends Session> sessions =
        sessionRepository.findByPrincipalName(principalName);
```

The standard index name is:

```java
FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME
```

An indexed repository can index sessions based on `SecurityContext` or a principal attribute supported by the resolver. For example, indexed repositories for Redis or JDBC can support this query depending on version and configuration.

Conditions for finding the right sessions:

- The runtime repository must implement `FindByIndexNameSessionRepository`.
- The session must store the principal in a way recognized by the principal index resolver.
- The queried `principalName` must match the indexed value.
- The principal name must be stable; in multi-tenant systems, avoid principal name collisions across tenants or include the tenant in the indexed identifier by design.

Not every `SessionRepository` supports principal lookup. Do not scan the entire Redis keyspace or full session table in production as a substitute for an index. If a repository does not support indexing, design a dedicated registry/index with controlled lifecycle and consistency.

In security code, obtain the principal from `Authentication#getName()` on the authenticated request or from a trusted server-side identity source. Never accept an arbitrary username from a query parameter and use it to delete sessions.

## 6. Service for revoking sessions by principal

A simple service can retrieve the session list and delete by ID:

```java
import java.util.Map;

import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;
import org.springframework.stereotype.Service;

@Service
public class SessionRevocationService {

    private final FindByIndexNameSessionRepository<? extends Session> repository;

    public SessionRevocationService(
            FindByIndexNameSessionRepository<? extends Session> repository) {
        this.repository = repository;
    }

    public int revokeAll(String principalName) {
        Map<String, ? extends Session> found =
                repository.findByPrincipalName(principalName);

        for (String sessionId : found.keySet()) {
            repository.deleteById(sessionId);
        }

        return found.size();
    }
}
```

This illustrative service suits administrative operations or cases where the caller has already verified a valid principal. Endpoints calling the service must enforce explicit authorization checks. The count of revoked sessions can be returned as a number, but never return session IDs or session contents to the client.

Finding the list and deleting sessions one by one is not an atomic transaction spanning all sessions. A new session could be created after the query; an in-flight request could hold a session copy in memory and save it back at the end of the request. These cases must be handled in the logout-all policy.

## 7. Logging out all of the current user's devices

A common flow is the user choosing "log out from all devices." It can be implemented in the following sequence:

1. Obtain the principal from the current request's `Authentication`.
2. Obtain the current session ID from the server-side request.
3. Look up sessions by principal.
4. Delete other sessions, skipping the current session in the loop.
5. Use the standard logout handler to invalidate the current session and clear `SecurityContext`.
6. Return a success response after the required operations complete.

Excluding the current session from the direct repository deletion loop is intentional. `SessionRepositoryFilter` holds a wrapper/session object for the current request; if you delete that session directly via the repository while the wrapper is still active, the save step at the end of the request may write the session state back. Invalidating the current session via `HttpSession`/logout handler informs the filter that the session is destroyed and allows the resolver to expire the cookie.

Example service method deleting other sessions:

```java
public int revokeOtherSessions(
        String principalName,
        String currentSessionId) {

    Map<String, ? extends Session> found =
            repository.findByPrincipalName(principalName);

    int revoked = 0;
    for (String sessionId : found.keySet()) {
        if (!sessionId.equals(currentSessionId)) {
            repository.deleteById(sessionId);
            revoked++;
        }
    }
    return revoked;
}
```

A controller or handler can read the current session, call the service, and then invoke the standard logout handler:

```java
@PostMapping("/account/sessions/logout-others")
public ResponseEntity<Void> logoutOtherDevices(
        HttpServletRequest request,
        HttpServletResponse response,
        Authentication authentication) {

    String principalName = authentication.getName();
    HttpSession current = request.getSession(false);
    String currentSessionId = current != null ? current.getId() : null;

    sessionRevocationService.revokeOtherSessions(
            principalName, currentSessionId);

    securityContextLogoutHandler.logout(
            request, response, authentication);

    return ResponseEntity.noContent().build();
}
```

This example assumes `securityContextLogoutHandler` is an application-configured bean and the endpoint is protected by appropriate CSRF/authorization rules. Confirm the controller runs within the same request context wrapped by `SessionRepositoryFilter`. If the goal is to keep the current session and only log out other devices, do not invoke the handler that invalidates the current session; if the goal is logout-all including the current device, invoke the handler as shown.

Another option is implementing logout-all via a dedicated `LogoutHandler`. Whichever option you choose, explicitly decide whether the current session stays alive and avoid deleting it directly while the filter may still save the wrapper at request completion.

## 8. Administrator revoking a user's sessions

An administrator may need to lock an account or revoke all sessions for another principal. The endpoint must check administrative authority and tenant scope before invoking the service:

```java
@PostMapping("/admin/users/{userId}/sessions/revoke")
@PreAuthorize("hasAuthority('account:sessions:revoke')")
public ResponseEntity<Void> revokeUserSessions(@PathVariable String userId) {
    String principalName = accountService.requirePrincipalName(userId);
    sessionRevocationService.revokeAll(principalName);
    return ResponseEntity.noContent().build();
}
```

This example requires method security enabled and `accountService` verifying tenant/identity constraints. Never use a raw user ID or principal string from the client as an index key without verifying the caller is permitted to act on that account.

If an administrator revokes sessions for their own admin account, the current request's session may also be deleted. Define response and cookie behavior for that case. When revoking another account, the current request belongs to the admin principal so there is no target-user wrapper issue; however, an in-flight request for the target user running on another node may still finish.

## 9. Handling in-flight requests and concurrent logins

Deleting a session from Redis/JDBC prevents new requests from restoring that session once the deletion is visible. It does not automatically abort a request that already loaded `SecurityContext` earlier. An in-flight request may have already passed the authorization filter and be executing business services.

In addition, a revoke-all operation can race with a login request:

1. Revoke-all reads the list of existing sessions.
2. Another login request had already begun authenticating before the account was locked.
3. The login completes and creates a new session after the list query ran.
4. The new session is not in the set of deleted IDs.

To handle this:

- When locking an account, update the locked/disabled status in the primary data store before revoking sessions.
- `AuthenticationProvider` must verify account status from the trusted data source.
- For strict requirements, increment a `securityVersion` or `credentialVersion` whenever an account is locked, password is changed, or sensitive permissions change.
- Store the version at authentication time in the session; on sensitive requests, compare it against the current version.
- When versions mismatch, reject the operation, clear context/session, and require re-authentication.
- Use a durable outbox/message or bounded retry to handle revocation work if the session store is temporarily unavailable.

Do not rely solely on a single scan of the principal index to guarantee no new session is created after revocation. If immediate blocking is required, every authentication path and every sensitive request must check current account status/version under a consistent policy.

## 10. Revoking remember-me tokens alongside sessions

Remember-me and `HttpSession` are two different mechanisms. A remember-me cookie can re-authenticate the user or create a new session after the current session is deleted. Therefore, "delete all sessions" does not automatically mean "the user cannot log back in via remember-me."

With persistent-token remember-me, applications typically use `PersistentTokenBasedRememberMeServices` with a `PersistentTokenRepository`. This repository provides token deletion by username:

```java
persistentTokenRepository.removeUserTokens(principalName);
```

When the policy is logout-all or account lock, revoke the principal's persistent remember-me tokens after verifying identity and authorization. This prevents token series stored in the repository from continuing to work through the persistent remember-me mechanism.

Normal logout can also invoke `RememberMeServices.logout` via the logout handler chain if remember-me is configured. Token deletion behavior depends on the implementation. Check your current configuration carefully: deleting the browser cookie may only clear the token on the current device, while tokens issued to other devices may still remain valid.

With hash-based remember-me tokens that do not use a persistent token repository, per-token revocation depends on key design, user state, password, and token validity. Some systems use password change or a security version to invalidate old tokens. Do not assume `removeUserTokens` exists or has any effect if the application does not use a `PersistentTokenRepository`.

If the application issues JWTs, refresh tokens, or API keys alongside remember-me, revoke them via their own mechanisms. Deleting a Spring Session does not automatically invalidate an issued stateless bearer token.

## 11. Logout handlers and remember-me cookies

When remember-me is enabled in Spring Security, configuration may look like:

```java
http.rememberMe(remember -> remember
    .key(rememberMeKey)
    .tokenRepository(persistentTokenRepository)
);
```

`rememberMeKey` must be managed as a secret, never hard-coded in source code. `PersistentTokenRepository` must be configured with the appropriate schema and database.

In the logout flow, Spring Security can invoke the remember-me service to delete the remember-me cookie and token per implementation. If the application adds a `CookieClearingLogoutHandler` manually, use the exact cookie name, path, and domain that were issued. Clearing with the wrong cookie path/domain can cause the browser to keep sending the old cookie.

Session cookies and remember-me cookies must be handled separately:

| Cookie/token | Role | Action on logout |
| --- | --- | --- |
| Session cookie | Carries session ID to locate `HttpSession` | Invalidate session and expire cookie via `HttpSessionIdResolver` |
| Remember-me cookie | Carries remembered login token | Call `RememberMeServices` logout and expire cookie |
| Persistent remember-me token | Server-side record for device/series | Revoke in `PersistentTokenRepository` per policy |
| JWT/refresh token | Token independent of `HttpSession` | Revoke via token store/introspection/denylist or security version |

Never log the value of any cookie or token.

## 12. SessionRegistry and SpringSessionBackedSessionRegistry

Spring Security has `SessionRegistry` to track login sessions, especially when limiting concurrent sessions. With Spring Session, `SpringSessionBackedSessionRegistry` connects the registry to a repository supporting a principal index:

```java
@Bean
SessionRegistry sessionRegistry(
        FindByIndexNameSessionRepository<? extends Session> repository) {
    return new SpringSessionBackedSessionRegistry<>(repository);
}
```

This registry is useful for session concurrency control across multiple instances. However, distinguish clearly:

- `SessionRegistry` serves session lookup and policy enforcement within Spring Security.
- `SessionInformation.expireNow()` marks a session as expired; the corresponding filter handles it when the next request arrives.
- `SessionRepository.deleteById(sessionId)` deletes the session directly from the shared store.
- `HttpSession.invalidate()` invalidates the current session through the web/session filter lifecycle.

If the goal is deleting all sessions from the shared store, the repository's principal index is a direct option. If the goal is limiting concurrent sessions or marking older sessions expired under Spring Security, use the registry and the corresponding filter configuration. Do not treat the two mechanisms as complete substitutes for each other.

## 13. Error handling and idempotency

Current logout is typically an idempotent operation: if the session has already expired or been deleted, calling logout again should still end in an unauthenticated state. For logout-all, the service should tolerate a session from the index disappearing before `deleteById` is called.

Errors to handle:

| Error | How to handle |
| --- | --- |
| Principal index unavailable | Report operational failure; do not claim revoke-all completed |
| Redis/JDBC timeout during delete | Bounded retry or record revocation task for reconciliation |
| A session already deleted earlier | Treat as safe idempotent operation if repository returns expected result |
| Persistent token repository failure | Record incomplete remember-me revocation and retry |
| An older in-flight request | Check account status/security version at sensitive business points |
| Browser retains old cookie | Cookie expires on standard logout; server must still reject deleted session IDs |

Never swallow repository errors and return "logged out of all devices" unless all required operations are confirmed complete. You may return an accepted asynchronous status if backed by a durable outbox/job, provided the API and UI communicate that status accurately.

Audit events should record principal, actor, reason, timestamp, count of revoked sessions, and correlation ID. Never log session IDs, cookies, remember-me tokens, refresh tokens, or full `SecurityContext` objects.

## 14. Protecting the logout-all endpoint

The logout-all endpoint can wipe all of a user's sessions, so it must be protected:

- Allow authenticated users to revoke only their own sessions, or allow administrators with a specific authority to revoke another account.
- Read the principal from the current `Authentication` for self-service.
- Verify tenant and administrative relationship before revoking another principal.
- Maintain CSRF protection for cookie/session-based endpoints; use `POST`.
- Require re-authentication or MFA if the operation is high risk.
- Rate-limit and audit bulk operations.
- Never return session IDs or tokens in the response.
- Handle idempotency when clients retry requests due to timeouts.

Never expose a `GET` endpoint like `/logout-all?username=...`. `GET` is inappropriate for state-changing actions and a `username` parameter can be abused to affect other accounts.

## 15. Testing logout and multi-session revocation

Tests should use real Redis/JDBC repositories and multiple instances if the application runs distributed.

Key scenarios:

1. **Current logout:** log in, store cookie, `POST /logout`, verify the session is invalidated and subsequent requests with the old cookie are no longer authenticated.
2. **Other sessions remain active:** log in with the same principal on two browsers, log out browser A, verify browser B can still use its session.
3. **Logout-all:** create multiple sessions for the same principal, call revoke-all, verify none of the sessions can be found in the repository.
4. **Logout other devices:** create multiple sessions, keep current session, delete others, then verify the current session is invalidated or stays active according to your requirement.
5. **Two instances:** log in on instance A, run revoke-all on B, send old cookie to A, and verify the session cannot be restored.
6. **In-flight request:** start a request before revocation, revoke the session mid-flight, and verify sensitive operations check account/security version.
7. **Concurrent login:** log in concurrently with revoke-all/account lock and verify the new session does not bypass policy.
8. **Remember-me:** log in with remember-me, log out, and verify cookie/token handling; with persistent tokens, verify the principal's token series are revoked per policy.
9. **JWT/refresh token:** verify independent tokens are revoked via token store or version rather than relying solely on session deletion.
10. **Repository outage:** simulate Redis/JDBC unavailable, verify the API does not report false success and retry/reconciliation work is recorded.
11. **Cookies:** verify session and remember-me cookies are expired with the exact name/path/domain.
12. **CSRF/authorization:** `GET` requests or requests missing a CSRF token cannot trigger logout-all; regular users cannot revoke another principal's sessions.

Test the principal index with a real repository. Mocking `FindByIndexNameSessionRepository` only checks that your code calls the method; it does not prove that the index is created, updated, and deleted properly in Redis/JDBC.

## 16. Common mistakes

- **Deleting only the cookie:** server-side session data remains and a copied cookie can still be used.
- **Invalidating only the current session and calling it logout-all:** other sessions stay active.
- **Deleting the current session directly while the filter holds a wrapper:** the end of the request may re-save session state if not invalidated through the lifecycle.
- **Using a local `SessionRegistry` across multiple instances:** other nodes cannot see all sessions.
- **Missing principal index:** revoke-all cannot efficiently locate sessions by user.
- **Trusting a client-supplied principal:** users could request deletion of another account's sessions.
- **Ignoring remember-me tokens:** users can be re-authenticated after sessions are deleted.
- **Assuming session deletion revokes JWTs:** independent bearer tokens may remain valid.
- **Ignoring in-flight requests:** requests that already restored `Authentication` can keep processing.
- **Ignoring races with new logins:** new sessions may appear right after the index query.
- **Swallowing deletion errors:** UI reports logout-all succeeded even though sessions remain in the repository.
- **Logging tokens:** exposes credentials in observability systems.

## 17. Implementation checklist

Before release, verify:

- [ ] Current logout uses Spring Security `LogoutFilter`/`LogoutHandler` and invalidates the session.
- [ ] `SessionRepositoryFilter` is registered properly and uses the shared repository.
- [ ] Session cookie is expired via the resolver with the matching name/path/domain.
- [ ] Logout-all uses the principal index from a repository supporting `FindByIndexNameSessionRepository`.
- [ ] Self-service principal is taken from `Authentication`, never from an arbitrary client parameter.
- [ ] Current session is invalidated via the lifecycle instead of direct deletion while a wrapper is active.
- [ ] `SessionRegistry` uses `SpringSessionBackedSessionRegistry` if multi-instance concurrency control is needed.
- [ ] Remember-me cookies and persistent tokens are handled according to the active implementation.
- [ ] JWTs, refresh tokens, and API keys are revoked via their own mechanisms.
- [ ] Account lock/security version handles in-flight requests and races with new logins.
- [ ] Endpoints use `POST`, CSRF protection, and proper authorization.
- [ ] Retry/reconciliation exists for repository failures; no false success is reported.
- [ ] Integration tests cover multiple sessions, multiple instances, remember-me, and repository outages.
- [ ] Audit logs and application logs contain no session IDs, cookies, or tokens.

## 18. Self-check questions

You have mastered this lesson if you can answer:

- How does logging out the current session differ from logging out all devices?
- What roles do `LogoutFilter`, `LogoutHandler`, and `LogoutSuccessHandler` perform?
- Why does invalidating `HttpSession` through Spring Session delete the session in the shared store?
- How does `FindByIndexNameSessionRepository` help locate sessions for a principal?
- Why should self logout-all handle the current session through the filter lifecycle?
- How does `SpringSessionBackedSessionRegistry` differ from calling `deleteById`?
- Why must remember-me tokens be revoked separately during all-device logout?
- Why does deleting a session not stop an already-running request or automatically revoke a JWT?
- What should you test to confirm logout-all takes effect across multiple instances?

Logging out the current session must invalidate the session and clear `SecurityContext` through Spring Security's standard logout chain. Logout-all must find sessions by principal in the shared repository, handle the current session cleanly within the response lifecycle, and revoke remember-me tokens or independent tokens via their respective mechanisms. When deploying across multiple instances, test existing sessions, in-flight requests, and concurrent logins to ensure revocation truly takes effect system-wide.
