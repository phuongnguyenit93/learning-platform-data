# Anonymous Sessions, Authenticated Sessions, and Login State Transitions

In a Servlet application, the HTTP session (`HttpSession`) is where data that needs to persist across multiple requests from the same browser is stored. Login state is a piece of security data that can be stored in the session, though the two concepts are not identical: a browser can have a session without being logged in, and an application can authenticate requests using tokens without needing an HTTP session.

Spring Session replaces the Servlet container's default `HttpSession` storage mechanism with a shareable session store, such as Redis or JDBC. Consequently, when the next request is handled by another instance, the application can still read the same session data via the session ID in the cookie. Spring Security manages the `SecurityContext` and the authentication process; Spring Session provides the shared session storage layer. Understanding this boundary helps you properly design the transition from anonymous guest to logged-in user, handle logout, and operate multiple instances.

## 1. Distinguishing HTTP sessions from authentication state

`HttpSession` is a server-side storage area. The browser usually holds a cookie containing the session ID; the cookie should not contain credentials or the full session payload. When a request arrives, Spring Session uses that ID to look up the session in Redis or JDBC and exposes a Servlet API-compatible `HttpSession` object to the rest of the application.

`SecurityContext` is the security context of a request. It holds the `Authentication`, which includes the principal, authorities, and authentication details. With session-based login, Spring Security can store the `SecurityContext` in `HttpSession` via `SecurityContextRepository` so subsequent requests restore the logged-in state. When using stateless authentication, the context may exist only for the scope of the request and is not stored in a session.

| State | Meaning | Is an `HttpSession` required? |
| --- | --- | --- |
| No session | Request has not created or sent a valid session ID | No |
| Anonymous session | May hold session data, but the user is not authenticated | Optional |
| Authenticated session | Session may store the `SecurityContext` of the logged-in user | Typically yes in session-based login apps |
| Expired or invalidated session | Session ID no longer maps to a valid session | No valid session remains |

Spring Security commonly represents an unauthenticated user with an `AnonymousAuthenticationToken`. This token lets authorization rules handle requests consistently, but it does not mean the user has logged in. In particular, do not check `authentication.isAuthenticated()` alone to conclude a user is logged in: an anonymous token can also return `true` for that property.

When you need to distinguish an authenticated user from an anonymous user in application code, you can use `AuthenticationTrustResolver`:

```java
Authentication authentication =
        SecurityContextHolder.getContext().getAuthentication();

AuthenticationTrustResolver trustResolver =
        new AuthenticationTrustResolverImpl();

boolean isLoggedIn = trustResolver.isAuthenticated(authentication);
boolean isFullyAuthenticated =
        trustResolver.isFullyAuthenticated(authentication);
```

`isAuthenticated` excludes anonymous state. `isFullyAuthenticated` also excludes remember-me authentication. If business policy distinguishes password-authenticated users from remember-me users, choose the appropriate check instead of inferring it from the principal name.

## 2. When is an anonymous session created?

A request accessing a public page does not necessarily create an `HttpSession`. If the application does not need to retain state across requests, Spring Session may not have to create a session record. However, a public request can still create a session when a component calls `request.getSession()`, stores flash attributes, saves the original request for post-login redirection, or stores a CSRF token using a session-based repository.

Therefore, `permitAll()` only permits access to a resource; it does not guarantee that the request will not create a session. Conversely, the existence of a session does not prove that the user is logged in. When investigating why Redis or JDBC accumulates many anonymous sessions, check filters, controllers, and CSRF/request-cache storage mechanisms before concluding there is an authentication bug.

If you only want to inspect an existing session without creating a new one, use `getSession(false)`:

```java
HttpSession session = request.getSession(false);
if (session == null) {
    // Request is not yet associated with an existing HTTP session.
} else {
    // Previously stored session attributes can be read.
}
```

Spring Security controls session creation and usage policy via `SessionCreationPolicy`:

| Policy | Primary behavior |
| --- | --- |
| `ALWAYS` | Always creates an HTTP session |
| `IF_REQUIRED` | Creates a session only when needed; typically suits web apps using form login |
| `NEVER` | Does not proactively create a session, but still uses an existing one |
| `STATELESS` | Does not use `HttpSession` to store `SecurityContext` for Spring Security authentication |

`STATELESS` is a common choice for APIs using bearer tokens. It does not forbid business code from using `HttpSession` for another purpose, though if the goal is a stateless API, avoid inadvertently storing login state in a session. Choose the policy based on the actual authentication mechanism of each security filter chain.

## 3. Transitioning from anonymous to authenticated

A typical form login flow consists of the following steps:

1. The browser sends a request without login credentials. Spring Security sets up anonymous state for the request. Depending on the application, this request may have no session yet or may already have a session storing a CSRF token, shopping cart, or saved return request.
2. The user submits login credentials. `AuthenticationManager` delegates the authentication request to an appropriate `AuthenticationProvider` to validate the credentials and produce an authenticated `Authentication` upon success.
3. Spring Security applies a session fixation protection strategy. On Servlet 3.1+, the default strategy typically rotates the session ID via `changeSessionId()`. The old ID can no longer be used to continue the authenticated session.
4. The `SecurityContext` containing the new `Authentication` is saved via `SecurityContextRepository` according to the security filter chain configuration. In session-based apps, this data is stored in `HttpSession`, which Spring Session writes to the shared store.
5. The response returns a cookie carrying the new session ID. On the next request, the browser sends that cookie; any instance with matching Spring Session configuration connected to the same data store can restore the session and login state.

The diagram below illustrates the common path when a user logs in on instance A and sends the next request to instance B:

```mermaid
sequenceDiagram
    participant Browser as Browser
    participant A as Instance A
    participant Store as Redis or JDBC
    participant B as Instance B
    Browser->>A: GET public page
    A->>Store: Read session if request carries session ID
    Store-->>A: Session data or none
    A-->>Browser: Login page / form
    Browser->>A: POST login credentials
    A->>A: AuthenticationManager authenticates
    A->>A: Rotate session ID and save SecurityContext
    A->>Store: Save authenticated session
    Store-->>A: Save succeeded
    A-->>Browser: Set-Cookie with new session ID
    Browser->>B: Request with new cookie
    B->>Store: Load session by session ID
    Store-->>B: Session containing SecurityContext
    B-->>Browser: Handle as logged-in user
```

Rotating the session ID after login is an essential defense against session fixation: an attacker cannot pre-seed an ID and rely on the victim logging in to continue using that same ID. The `changeSessionId` strategy preserves the session object and its attributes while changing the ID. Other strategies such as `migrateSession` or `newSession` have different attribute-retention rules; if changing the strategy, explicitly verify which anonymous data is allowed to carry over into the authenticated session. Do not assume all session attributes are automatically kept or cleared.

In custom authentication flows, ensure your login code saves `SecurityContext` into the proper `SecurityContextRepository`. Merely placing `Authentication` in `SecurityContextHolder` during one request is not sufficient to ensure the next request remains logged in, especially with Spring Security configurations that require explicit context saving. Built-in login mechanisms such as form login already integrate context saving.

## 4. Configuring Spring Session and Spring Security

The example below uses Spring Boot with Spring Session Data Redis. The Spring Session Redis dependency and Redis connection configuration must be present. Once the dependency and matching configuration are in place, Spring Boot can auto-configure the repository and `SessionRepositoryFilter`.

```properties
# Maximum session inactivity duration
spring.session.timeout=30m

# Namespace distinguishes this application's sessions in shared Redis
spring.session.redis.namespace=portal:sessions

# Cookie carries only the session ID
server.servlet.session.cookie.name=SESSION
server.servlet.session.cookie.http-only=true
server.servlet.session.cookie.secure=true
server.servlet.session.cookie.same-site=lax
```

In production, cookies should be transmitted over HTTPS (`secure=true`), inaccessible to JavaScript (`http-only=true`), and configured with an appropriate `SameSite` policy. `Lax` usually fits standard web navigation. If cross-domain login flows require `SameSite=None`, the cookie must also use `Secure`; additionally, review CSRF and CORS configuration against your actual architecture. Do not disable `Secure` in production simply because the app runs behind a TLS-terminating proxy; configure the proxy and application to properly recognize HTTPS.

Example Spring Security configuration for a session-based web application:

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(authorize -> authorize
            .requestMatchers("/login", "/public/**", "/assets/**").permitAll()
            .anyRequest().authenticated()
        )
        .formLogin(Customizer.withDefaults())
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.IF_REQUIRED)
            .sessionFixation(fixation -> fixation.changeSessionId())
        )
        .logout(logout -> logout
            .invalidateHttpSession(true)
            .clearAuthentication(true)
            .deleteCookies("SESSION")
        );

    return http.build();
}
```

The cookie name in `deleteCookies` must match the actual cookie name. If using another name, adjust it according to your `CookieSerializer` or Servlet configuration. The example above assumes the cookie is named `SESSION` as shown in the properties snippet. Keep CSRF protection enabled for form login and state-changing requests; do not disable CSRF just to make login or logout requests easier to test.

With JDBC, add the Spring Session JDBC dependency and configure the corresponding datasource/schema. Spring Session ships session table schemas for supported databases; deployments must apply the appropriate schema, grant permissions, and verify expired-session cleanup jobs. Avoid inadvertently configuring multiple repository mechanisms at the same time. If configuring manually via `@EnableRedisHttpSession` or `@EnableJdbcHttpSession`, follow one consistent configuration path and verify the actual repository bean used by the application.

## 5. Lifetime, cookies, and lifecycle events

Session lifetime is typically governed by `maxInactiveInterval`. Each time a session is accessed through the repository mechanism, its inactivity expiration may be extended per configuration. Redis usually represents lifetime via key TTL; JDBC stores the expiration timestamp and requires a cleanup mechanism for stale records. Distinguish three lifetimes:

- **Idle timeout**: maximum time a session goes unused. This is the primary meaning of `maxInactiveInterval`.
- **Cookie lifetime**: how long the browser retains the cookie. A session cookie may be discarded when closing the browser; a cookie with `Max-Age` can persist longer. A cookie still existing does not mean the server-side session is still valid.
- **Absolute lifetime**: maximum lifespan measured from login, even if the user remains continuously active. Idle timeout does not automatically replace this policy; if business rules require it, record a creation/login timestamp and enforce an absolute age check.

Do not rely on cookie `Max-Age` as the sole mechanism for expiring logins. The server must reject expired or deleted sessions even if the browser still sends an old cookie. When all sessions of an account need to be revoked, the application must have a way to locate and invalidate the associated sessions; clearing the cookie in one browser only affects that client.

Spring Session emits lifecycle events such as `SessionCreatedEvent`, `SessionDeletedEvent`, and `SessionExpiredEvent` when the repository supports and receives the corresponding signals. You can listen to them to update metrics, audit logs, or reclaim auxiliary resources:

```java
@Component
class SessionLifecycleListener {

    @EventListener
    void onCreated(SessionCreatedEvent event) {
        // Record new session count; do not log raw session IDs.
    }

    @EventListener
    void onExpired(SessionExpiredEvent event) {
        // Update metrics or clean up related resources.
    }

    @EventListener
    void onDeleted(SessionDeletedEvent event) {
        // Record explicitly deleted session.
    }
}
```

With Redis, expiration events depend on keyspace notifications and Spring Session listener configuration. Confirm Redis enables the necessary notifications in the deployment environment; if missing, sessions still expire by TTL, but the application will not receive expiration events to update auxiliary systems. Events should also never be the sole mechanism protecting resources: every sensitive operation must still verify authentication state and permissions at execution time.

## 6. Logout and session revocation

Session-based logout needs to perform the following actions consistently:

1. Clear the current `SecurityContext` so subsequent processing does not reuse old authentication details.
2. Invalidate `HttpSession` or delete the session from the repository so the old session ID can no longer restore login state.
3. Send a response deleting the session cookie in the browser.
4. If the application maintains dependent sessions such as WebSockets, permission caches, or secondary tokens, revoke those resources per design.

The `logout` configuration in the previous example instructs Spring Security to invalidate the session, clear authentication, and delete the `SESSION` cookie. You can verify the outcome by resending the old cookie after logout: the request must be treated as unauthenticated. If the application only deletes the cookie without invalidating the server-side session, anyone holding a copy of the old cookie can keep using the session until it expires.

In a multi-instance system, the deletion must reach the shared session store. When instance A logs out, instance B must observe the session as invalid on the next request. Do not rely on one instance's local memory to decide whether a session has been revoked.

## 7. Testing anonymous, login, and multi-instance flows

Tests should verify both security state and session data. A useful test suite typically includes:

| Scenario | What to verify |
| --- | --- |
| Initial public request | Accessible; clearly verify whether the app creates a session or not |
| Request to protected resource | Anonymous user is redirected to login or receives the appropriate denial code |
| Successful login | Authentication is saved; session ID is rotated per the fixation strategy |
| Post-login request | User is recognized and has the expected authorities |
| Logout | Old session is no longer authenticated; cookie is deleted |
| Idle timeout expiration | Old session no longer restores login state |
| Request via another instance | Second instance reads the same session from Redis/JDBC |
| Two concurrent requests | Important data is not lost due to competing session attribute updates |

MockMvc and `MockHttpSession` are well suited for testing authorization rules, controllers, and parts of the session flow. However, they do not prove that Redis or JDBC behaves correctly across multiple processes. For integration testing, run at least two application contexts or two instances sharing a real Redis/JDBC store (which can be provisioned via Testcontainers), log in on the first instance, and send the received cookie to the second instance. Also test logging out on the first instance and sending a request with the old cookie to the second instance.

Mocked requests via `SecurityMockMvcRequestPostProcessors.user(...)` are helpful for checking controller authorization, though they typically bypass the full form login process, session ID rotation, and saving `SecurityContext` to the repository. Therefore, include at least one real login test through the `/login` endpoint when verifying session transition behavior.

To test session fixation, first establish an anonymous session, record its ID, perform a successful login, and verify that the post-login ID changed when using the `changeSessionId` strategy. Also verify which anonymous attributes intended to be retained, such as a shopping cart, were carried over according to policy. For timeouts, configure a short duration in the test environment or inspect repository TTL metadata; avoid making tests depend on long, flaky waits.

## 8. Operations and common issues

**User logs in successfully, but the next request becomes anonymous.** Check whether the login response includes `Set-Cookie`, whether the browser stores and sends the cookie, whether the cookie has the right `Path`, `Domain`, `SameSite`, and `Secure` attributes, and whether requests reach the same repository namespace. If using a custom authentication flow, check whether `SecurityContextRepository` saved the context.

**Session exists on instance A but not on instance B.** Check that both instances use the same Redis/JDBC store, the same namespace, the same serializer configuration, and the same decoding setup for session data. Verify that `SessionRepositoryFilter` is registered ahead of filters or components accessing `HttpSession`. Load balancer sticky sessions are not a substitute for a shared session store; if the system relies on sticky sessions, failures may appear only when requests fail over to another node.

**Abnormal growth in session count.** Locate places calling `getSession()` or writing session attributes on public requests. Inspect the request cache, CSRF token repository, inactivity timeout, and session cleanup tasks. Do not bulk-delete Redis/JDBC data to treat the symptom, as doing so can log out all active users.

**Access still works after logout.** Verify that the server invalidated the session in the repository, that the cookie was deleted with the exact name and path, and that the verification request is not inadvertently re-authenticating via remember-me or another token mechanism. Try sending the old cookie directly to a different instance to confirm server-side revocation.

**Deserialization errors or incompatible session data after deployment.** Instances must be compatible with the data types stored in the session. Avoid storing large objects, ORM entities bound to a persistence context, streams, connections, or class-version-sensitive objects. Prefer storing IDs and small, stable data; when changing object structures, plan for backward compatibility or controlled cleanup of legacy sessions.

**Session updates overwritten during concurrent requests.** A single browser can send multiple requests carrying the same session ID. Do not use the session as a transactional store for critical updates. Design atomic business operations in the database or dedicated service; keep only navigation state and short-lived data in the session.

A session ID is a bearer credential: anyone holding a valid ID can be recognized as the session owner. Do not log full cookie values or session IDs, do not place IDs in URLs, transmit them only over TLS, and set cookies with proper security flags. Keep sessions concise, bound their lifetime, rotate IDs after authentication, and invalidate sessions on logout or when security policy requires revocation.

## 9. Pre-production checklist

- Clearly define whether the application uses session-based login or stateless tokens for each security filter chain.
- Confirm Redis/JDBC is the actual `HttpSession` repository, and all instances share the same namespace and compatible serializer.
- Confirm session creation policy, session fixation, idle timeout, and absolute lifetime match security requirements.
- Verify cookies have `HttpOnly`, `Secure`, `SameSite`, `Path`, and `Domain` matching the deployment topology.
- Test login, cross-node requests, timeout, logout, and reuse of an old cookie.
- Monitor session count, repository errors, TTL, data store connections, and expiration events; never log raw session IDs.

When these pieces are designed together, anonymous sessions can hold the state needed for pre-login experiences, authentication transitions to a protected session ID, and independent Spring instances can continue serving the user using the same shared session data.
