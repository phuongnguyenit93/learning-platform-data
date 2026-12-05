# `invalidate`, `deleteById`, and Their Impact on Subsequent Requests

When a Spring Session session needs to be terminated, two operations are commonly mentioned: `HttpSession.invalidate()` and `SessionRepository.deleteById(sessionId)`. Both can prevent the session from being loaded from the repository anymore, but they operate at different layers and have different impacts on the current request, client cookies, and subsequent requests.

In normal web request handling, use `HttpSession.invalidate()` to end the current request's session. The Servlet API and `SessionRepositoryFilter` coordinate to mark the session as invalidated, delete repository data, and instruct the resolver to expire the client-side identifier. `deleteById()` is an administrative operation at the repository layer: it deletes the record by ID without automatically controlling cookies/headers in the response being sent to the browser. Understanding this difference helps avoid stale sessions being re-sent, sessions being re-saved by in-flight requests, or inconsistent login states.

## 1. Two APIs at Two Different Layers

### `HttpSession.invalidate()`

`invalidate()` is a Servlet API method. It terminates the session that the application is using in the current request. With Spring Session's Servlet integration, `SessionRepositoryFilter` provides wrappers for `HttpServletRequest` and `HttpSession`; calling `invalidate()` translates into deleting the corresponding session in the repository and recording that the current identifier needs to be expired on the client.

Typical effects:

- The current session becomes invalid; its attributes are removed.
- The session is deleted from the repository via Spring Session's mechanism.
- The resolver is instructed to expire the cookie or clear the session identifier according to the configured ID exchange strategy.
- References to the old `HttpSession` can no longer be used as a valid session.
- Subsequent requests cannot restore the old session with that ID. If a request needs a new session, the application creates a fresh session with a new ID.

This is the appropriate choice for logout, ending a workflow whose session state must be cleared, or handling a session termination request initiated by the user sending the request.

### `SessionRepository.deleteById(sessionId)`

`deleteById()` belongs to the `SessionRepository` API. It instructs the repository to delete the session with the provided ID. This operation is useful for administrative tasks or services that need to revoke a session by identifier, such as revoking a specific user session when an administrator forces a device logout.

The repository only receives the session ID and deletes server-side data. This API does not receive `HttpServletResponse`, has no knowledge of the client's cookies/headers, and does not automatically call `HttpSession.invalidate()` on active requests. Therefore:

- Old cookies or headers on the client may remain and continue being sent.
- When a subsequent request sends the old ID, the repository finds no matching session; Spring Session treats it as an ID that no longer maps to a valid session.
- If the subsequent request calls `getSession()` and needs a new session, a new session is created and the resolver may issue a new ID.
- If the subsequent request does not create a new session, the client may keep sending the old ID until the cookie expires or the application actively sends an appropriate expiration directive.

`deleteById()` does not fully replace a web application's logout flow. It is a storage-layer deletion operation, not a Servlet API session termination operation.

## 2. Behavior Comparison

| Aspect | `HttpSession.invalidate()` | `SessionRepository.deleteById(id)` |
|---|---|---|
| API layer | Servlet `HttpSession` via Spring Session | `SessionRepository` |
| Target | Session bound to current request | Session matching passed ID |
| Delete repository data | Yes, via filter/repository | Yes, directly via repository |
| Expire cookie/header in current response | Coordinated by Spring Session via resolver | Not performed automatically |
| Mark current session wrapper as invalidated | Yes | Not marked automatically |
| Typical purpose | Logout or ending current session | Administration, revoking session by ID |
| Callable from background task | No request `HttpSession` available to call directly | Yes, given repository and valid session ID |

Both operations can result in the repository no longer holding a session for that ID, but the HTTP context differs. When handling a user request, let the Servlet API drive session termination so cookies/headers are handled at the same time.

## 3. Using `invalidate()` in a Controller

A logout endpoint can accept `HttpSession` and call `invalidate()`:

```java
import jakarta.servlet.http.HttpSession;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class LogoutController {

    @PostMapping("/logout")
    ResponseEntity<Void> logout(HttpSession session) {
        session.invalidate();
        return ResponseEntity.noContent().build();
    }
}
```

This example illustrates only the Servlet operation. In applications using Spring Security, use Spring Security's logout mechanism so `SecurityContext`, logout handlers, the session, and cookies are handled together per security configuration. Avoid writing a custom logout endpoint that skips cleanup steps already configured in the security filter chain.

After calling `invalidate()`, do not keep reading or writing attributes through the old `session` reference. Per the Servlet contract, operating on an invalidated session may throw `IllegalStateException`. If the same request needs a new session for another purpose, explicitly request a new session via the request wrapper and use only the newly returned object; never reuse the old reference.

The following example illustrates the difference between terminating a session and creating a new session in the same request:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;

void restartFlow(HttpServletRequest request) {
    HttpSession oldSession = request.getSession(false);
    if (oldSession != null) {
        oldSession.invalidate();
    }

    // Only create a new session if the subsequent flow truly needs it.
    HttpSession newSession = request.getSession(true);
    newSession.setAttribute("flow.step", "START");
}
```

Not every logout endpoint needs to create a new session. Creating a new session immediately after logout can cause the client to receive a new cookie and give the impression that the old session was not ended. Without a clear business requirement, ending the logout request without creating a new session is simpler.

## 4. Using `deleteById()` for Administrative Tasks

An administrative service can delete a session by ID when needing to revoke a specific session:

```java
import org.springframework.session.SessionRepository;
import org.springframework.stereotype.Service;

@Service
class SessionRevocationService {
    private final SessionRepository<?> sessionRepository;

    SessionRevocationService(SessionRepository<?> sessionRepository) {
        this.sessionRepository = sessionRepository;
    }

    void revokeSession(String sessionId) {
        sessionRepository.deleteById(sessionId);
    }
}
```

This is a service-layer example; the admin endpoint calls this service only after authenticating the administrator and verifying session revocation authorization. Never accept an arbitrary ID from a client and delete it directly without checking ownership or administrative scope. Session IDs are sensitive data, and session revocation is a security operation.

If an administrator needs to force a device logout, the admin UI typically needs a session record containing an identifier, owning user, creation time, and permissible device metadata. When the administrator selects a session, the backend authorizes the action and calls the repository to delete the exact ID. The application should inform the client on the next request that the session is no longer valid and require re-authentication.

Do not use `deleteById()` to replace logging out the current request's session. If the current request has already loaded the session into its wrapper and a service calls `deleteById()` directly, the wrapper may still hold the session copy in request memory. When the request finishes, the filter's session-saving mechanism may write that held state back to the repository, depending on the code path and repository flush/save configuration. This creates the risk of recreating the session or resurrecting old state. When terminating the current session, call `invalidate()` on `HttpSession` so the wrapper knows the session has been invalidated and does not save the old session as still active.

## 5. How Does the Next Request Handle the Old ID?

Suppose the browser holds the cookie `SESSION=abc123`. The repository holds session `abc123` with several attributes. A revocation operation deletes that session from Redis/JDBC. On the next request, the browser may still send the old cookie:

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as SessionRepositoryFilter
    participant R as SessionRepository
    participant A as Application
    B->>F: Request with cookie SESSION=abc123
    F->>R: findById(abc123)
    R-->>F: Session not found
    F->>A: Request without valid session
    A->>F: getSession() if new session is needed
    F->>R: createSession()
    R-->>F: New session id=xyz789
    F-->>B: Response with new identifier
```

Key points to understand:

1. The cookie only carries the ID; it does not prove the session still exists. The repository determines whether the ID still points to a valid session.
2. The old ID does not resurrect deleted data. The request is processed as having no corresponding session.
3. If the application calls `request.getSession(false)`, the result is `null` when no valid session exists.
4. If the application calls `request.getSession()` or `getSession(true)`, the Servlet container wrapper can create a new session and Spring Session issues a new ID via the resolver.
5. If the request does not create a session, the response may not issue a new ID; the old cookie may stay on the client and keep being sent on subsequent requests.

Therefore, when using `deleteById()` to revoke from another process, do not expect the browser's cookie to be deleted at the exact moment of the operation. The application can rely on the ID no longer being valid to force re-authentication, or build a client notification/sync mechanism if the user experience requires clearing the ID early.

## 6. Impact on `getSession(false)` and `getSession(true)`

The two `getSession` variants determine whether a request creates a new session when no valid session exists:

| Call | When repository finds session | When ID is absent or session was deleted |
|---|---|---|
| `request.getSession(false)` | Returns existing session | Returns `null`, does not create a new one |
| `request.getSession(true)` | Returns existing session | Creates a new session and returns it |
| `request.getSession()` | Returns existing session | Equivalent to `getSession(true)` |

After logout, endpoints that do not require a session should avoid calling `getSession()` inadvertently. A logging filter, view renderer, or UI utility might accidentally create a new session simply by calling `getSession()` instead of `getSession(false)`. That can cause the response to issue a new cookie right after logout and increase unnecessary session creation.

When checking whether a user is logged in, use Spring Security's authentication context or check an existing session with `getSession(false)` where appropriate. Never create a session just to check if a session exists.

## 7. Attributes, Listeners, and Events When a Session Is Deleted

`invalidate()` ends the Servlet session, so attributes are removed from the session and objects implementing `HttpSessionBindingListener` can receive the `valueUnbound` callback. The application may also register `HttpSessionAttributeListener` to observe adding, replacing, or removing attributes per Servlet mechanics.

Spring Session has its own session lifecycle event system, such as session created, deleted, or expired events depending on repository and version. Do not assume that calling `deleteById()` directly from any process will fire all Servlet callbacks inside a client request, because that operation does not go through the request's `HttpSession` object. Servlet listeners attached to the web context also do not automatically receive an `invalidate()` invocation if only a repository delete occurs elsewhere.

With Redis, detecting session expiration may depend on keyspace notifications and Spring Session listener configuration. With JDBC, cleaning up expired sessions runs via the repository cleanup mechanism. How the store detects events, when detection occurs, and whether the application receives the event can vary. If session revocation is needed to enforce a security policy, rely on repository state and authentication checks on the next request; do not rely on an asynchronous event as the sole mechanism to block access.

If secondary work is needed on logout—such as writing audit logs, revoking refresh tokens, or updating device status—place that logic in an appropriate logout handler/service and design the operation to be idempotent. Do not depend completely on every repository emitting the same event type at the exact same moment.

## 8. Logging Out with Spring Security

In an application using Spring Security, the logout endpoint should go through the logout filter and configured handlers. Typical configuration specifies the logout URL, HTTP session invalidation, cookie deletion, and clearing `SecurityContext`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.util.matcher.AntPathRequestMatcher;

@Configuration
class SecurityConfiguration {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**").permitAll()
                .anyRequest().authenticated())
            .logout(logout -> logout
                .logoutRequestMatcher(new AntPathRequestMatcher("/logout", "POST"))
                .invalidateHttpSession(true)
                .clearAuthentication(true)
                .deleteCookies("SESSION")
                .logoutSuccessUrl("/login?logout"));

        return http.build();
    }
}
```

The cookie name `SESSION` in the example must match the actual cookie name issued by the resolver; if using a different default name or a header resolver, adjust the handler accordingly. Spring Session can instruct the resolver to expire the cookie when the session is invalidated; `deleteCookies` is additional Spring Security configuration for the explicitly named cookie. Avoid configuring two cookie-deletion mechanisms with conflicting paths/domains that leave the old cookie intact in the browser.

Upon successful logout, subsequent requests are no longer authenticated by the old `SecurityContext`. If the user continues accessing an authenticated endpoint, they must log in again or use another configured authentication mechanism. For a header resolver, the frontend must remove the session ID from storage and stop sending the old header.

## 9. Revoking One or Multiple Sessions

A user can log in on multiple browsers or devices, creating multiple distinct sessions. `deleteById(id)` only deletes one session with a known ID. If business logic requires logging out all devices, find the list of sessions by principal/index supported by the repository and delete each ID, or use Spring Security's concurrent session management mechanism.

Not every repository supports querying sessions by user. With a repository supporting `FindByIndexNameSessionRepository`, the application can query by principal name if the index is properly maintained. With repositories that do not support indexing, design a dedicated user-session association store and ensure it is updated consistently.

When deleting multiple sessions:

- Authenticate the actor and verify they have permission to revoke all sessions for that account.
- Clearly decide whether to keep the current session or also delete the session used to issue the command.
- Handle IDs that may have already expired or been deleted by another request; revocation should be idempotent.
- Never return full session IDs to the admin UI or logs.
- Accept that clients may hold old cookies/headers until their next request; the server must refuse to restore deleted sessions.

## 10. Requests Running Concurrently with Deletion

An important scenario is when a user sends two requests nearly simultaneously. Request A loads the session into request memory. While A is still processing, request B or an admin task calls `deleteById()` to revoke the same ID. If A continues updating the session and the filter saves the session copy at the end of the request, stale data may be written back depending on the repository, flush/save mode, and timing. Repository deletion does not automatically destroy the session copy already loaded by A.

This means `deleteById()` is not an instant synchronization lock across all in-flight requests. To reduce risk:

- Use `invalidate()` when the current request actively terminates its own session.
- For revocation triggered elsewhere, consider marking the session or account as revoked in a place that can be checked on every sensitive request.
- Do not rely on the session as the authoritative source for business transactions; critical operations must verify authorization and state in the business layer.
- Test requests running concurrently with logout/revocation and observe whether the repository receives a re-saved old session.
- If security requirements demand immediate revocation, check revocation status or authentication version on every protected request rather than deleting a single session record and assuming all running requests stop immediately.

A request that passed authentication before the revocation moment may continue executing its running logic. Deleting a session does not automatically abort executing threads, transactions, or requests. Sensitive operations must verify authorization close to commit time and use appropriate transactions/locking to guarantee correctness.

## 11. Testing Impact on Subsequent Requests

An integration test should reuse cookies across requests to prove the real behavior of the filter, resolver, and repository. The example below illustrates test steps using MockMvc; application configuration must enable Spring Session and the corresponding filter:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import jakarta.servlet.http.Cookie;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

@SpringBootTest
@AutoConfigureMockMvc
class SessionInvalidationIntegrationTest {
    @Autowired
    MockMvc mockMvc;

    @Test
    void invalidatedSessionCannotBeLoadedByNextRequest() throws Exception {
        MvcResult created = mockMvc.perform(post("/test/session"))
                .andExpect(status().isOk())
                .andReturn();

        Cookie sessionCookie = created.getResponse().getCookie("SESSION");

        mockMvc.perform(post("/test/logout").cookie(sessionCookie))
                .andExpect(status().isNoContent());

        mockMvc.perform(get("/test/session").cookie(sessionCookie))
                .andExpect(status().isUnauthorized());
    }
}
```

This is a test outline: the `/test/session`, `/test/logout` endpoints and the `401` response policy must be provided by the test application. The cookie name must match the resolver. Even if logout deletes the cookie in the response, intentionally resend the old cookie in the final request to prove the server cannot restore the invalidated session. When using a header resolver, replace cookie extraction by capturing the response header ID and resending it in the next request.

Additional cases should also be tested:

1. `getSession(false)` returns `null` after the ID is deleted.
2. `getSession(true)` creates a new ID different from the revoked ID.
3. `deleteById()` from an admin task deletes the repository session without altering the client's response cookie on its own.
4. A request running concurrently with `deleteById()` does not unexpectedly resurrect stale state.
5. Logout via Spring Security clears `SecurityContext`, invalidates the session, and handles cookies according to configuration.
6. Calling revocation repeatedly on an already-deleted ID does not break the admin flow.

## 12. Selection Guidelines

| Requirement | Appropriate Approach |
|---|---|
| User logs out of current session | Spring Security logout or `HttpSession.invalidate()` |
| End a session within a Servlet request | `HttpSession.invalidate()` |
| Administrator revokes a specific session ID | Authorize then call `SessionRepository.deleteById(id)` |
| Background job deletes a known session | `SessionRepository.deleteById(id)` |
| Log out all devices | Manage sessions by principal/index or Spring Security concurrent-session mechanism |
| Enforce revocation against in-flight sensitive requests | Check revocation status at authentication/business layer and guard commit operations |

When ending a session from a web request, use `invalidate()` so Spring Session synchronizes repository state with the resolver and response. Use `deleteById()` for storage-layer administrative tasks while accounting for old cookies and in-flight requests. On subsequent requests, the session ID is just a client-submitted value; if the repository finds no matching session, the application must treat it as having no valid session and only create a new ID when truly needed.
