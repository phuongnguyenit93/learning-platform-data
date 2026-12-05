# SecurityContext and Storing Authenticated Identity in HttpSession

Spring Security identifies the current user through `SecurityContext` and `Authentication`. In a Servlet application, this context is typically stored in `HttpSession` so that subsequent requests can continue using the authenticated identity. When the application uses Spring Session, `HttpSession` is managed by a repository such as Redis or JDBC, allowing `SecurityContext` to be shared across multiple application instances.

For this mechanism to work properly, three parts must be understood: Spring Security loads and saves `SecurityContext` via `SecurityContextRepository`; Spring Session provides an `HttpSession` implementation stored in a shared store; and the authentication configuration must persist the context to the repository at the right time. Simply placing `Authentication` into `SecurityContextHolder` during one request does not automatically ensure the identity survives to the next request.

## 1. SecurityContext, Authentication, and SecurityContextHolder

Spring Security separates authentication information into objects with distinct responsibilities:

| Component | Role |
|---|---|
| `Authentication` | Represents authentication info, principal, credentials, and authorities |
| `SecurityContext` | Holds the current `Authentication` |
| `SecurityContextHolder` | Provides the context to code processing the request |
| `SecurityContextRepository` | Loads and saves context across request boundaries |
| `HttpSessionSecurityContextRepository` | Stores the context in `HttpSession` |

After a successful login, `Authentication` typically contains:
- `principal`: the authenticated identity, such as `UserDetails` or a custom principal.
- `authorities`: verified permissions or roles.
- `details`: additional request information, such as IP address or session ID, depending on the authentication mechanism.
- `credentials`: secret information used during authentication; typically erased after successful authentication if supported by the implementation.

`SecurityContextHolder` is the access point during current processing. In Servlet applications, the default strategy typically binds the context to the thread via `ThreadLocal`. It allows controllers and services to read the principal without passing the `Authentication` object through every parameter.

Example of retrieving the current user:

```java
Authentication authentication =
        SecurityContextHolder.getContext().getAuthentication();

if (authentication != null && authentication.isAuthenticated()) {
    Object principal = authentication.getPrincipal();
}
```

You should not treat an `Authentication` with `isAuthenticated()` as sufficient to grant permissions for every operation. Let Spring Security and authorization rules determine specific permissions; some unauthenticated or anonymous authentications may also exist during processing.

## 2. Why Store SecurityContext in HttpSession?

HTTP does not retain state between requests. After the login request finishes, the thread handling the request also finishes and the thread-bound context is cleared. Without saving the context to a store readable on the next request, the application will not know the user has logged in.

`HttpSessionSecurityContextRepository` solves this by storing `SecurityContext` in an `HttpSession` attribute. When a new request arrives, the repository reads the context from the session and supplies it to Spring Security.

In Spring Session, `HttpSession` is replaced by the session implementation managed by Spring Session through `SessionRepositoryFilter`. Consequently, the same `HttpSessionSecurityContextRepository` mechanism can store the context in Redis, JDBC, or the corresponding Spring Session store without controllers manually calling Redis or SQL.

High-level flow:

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as Spring Security filters
    participant CR as SecurityContextRepository
    participant H as HttpSession
    participant SS as Spring Session repository
    B->>F: Request + session cookie
    F->>CR: Load SecurityContext
    CR->>H: Read SPRING_SECURITY_CONTEXT
    H->>SS: Find session by ID
    SS-->>H: Session and attributes
    H-->>CR: SecurityContext
    CR-->>F: Loaded context
    F->>F: Authenticate and check permissions
    F-->>B: Response
```

If the session does not exist or has expired, the repository cannot restore the authenticated context. The request will be handled according to security rules as an unauthenticated request.

## 3. SecurityContextRepository and HttpSessionSecurityContextRepository

`SecurityContextRepository` is the abstraction Spring Security uses to load and save `SecurityContext`. A repository can store the context in the current request, the HTTP session, or another store.

`HttpSessionSecurityContextRepository` stores the context in `HttpSession`. The default attribute name used is:

```text
SPRING_SECURITY_CONTEXT
```

This is the attribute name inside the session, not the cookie name or session ID. The browser only sends the session identifier; the server uses that identifier to retrieve the session and look up the context attribute.

Modern Spring Security commonly uses `DelegatingSecurityContextRepository` to combine:
- `RequestAttributeSecurityContextRepository`: holds the context within request scope, useful when a request is dispatched across multiple dispatcher types.
- `HttpSessionSecurityContextRepository`: persists the context across requests via the session.

The framework's default configuration may already provide this combination. Declare a repository manually only when the application needs to change behavior or explicitly control configuration; do not add a second repository just to repeat the default.

Explicit configuration example:

```java
@Bean
SecurityContextRepository securityContextRepository() {
    return new DelegatingSecurityContextRepository(
            new RequestAttributeSecurityContextRepository(),
            new HttpSessionSecurityContextRepository()
    );
}
```

When configuring a repository manually, use the same repository for the filter chain involved in authentication and context saving. If the authentication filter saves to one repository while the context-loading filter reads from a different repository, login may succeed in the current request but fail to be restored on the next request.

## 4. Spring Session Changes Where HttpSession Is Stored

Spring Session integrates into Servlet via `SessionRepositoryFilter`. This filter wraps the request and provides an `HttpSession` compatible with the Servlet API. Upstream components, including Spring Security, continue calling `request.getSession()` and `session.setAttribute()` as usual.

When the session is stored in Redis or JDBC:
1. The browser sends a cookie containing the session ID.
2. The Spring Session filter looks up the session in the repository.
3. Spring Security reads the `SPRING_SECURITY_CONTEXT` attribute from the session.
4. Controllers and services use the principal and authorities in the context.
5. When the context changes and is saved, the attribute is written to the session repository.
6. Another instance can restore the same context if it uses the shared session store and compatible configuration.

Spring Session does not log users in on its own. It provides the session storage; Spring Security remains responsible for authenticating, constructing `Authentication`, and checking permissions.

With Spring Boot Servlet, when the appropriate Spring Session dependency is configured, Boot normally registers the integration filter automatically. If you register filters manually or use manual Servlet configuration, ensure `SessionRepositoryFilter` runs before Spring Security filters that need to read `HttpSession`. Do not register two session replacement mechanisms at the same time.

## 5. Configuring Spring Security to Use HttpSession

In a Servlet application, `SecurityFilterChain` can configure `SecurityContextRepository` and the session creation policy.

Example:

```java
@Configuration
@EnableWebSecurity
public class SecurityConfiguration {

    @Bean
    SecurityContextRepository securityContextRepository() {
        return new DelegatingSecurityContextRepository(
                new RequestAttributeSecurityContextRepository(),
                new HttpSessionSecurityContextRepository()
        );
    }

    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http,
            SecurityContextRepository repository) throws Exception {

        http
            .securityContext(context -> context
                    .securityContextRepository(repository))
            .sessionManagement(session -> session
                    .sessionCreationPolicy(SessionCreationPolicy.IF_REQUIRED))
            .authorizeHttpRequests(authorize -> authorize
                    .requestMatchers("/login", "/assets/**").permitAll()
                    .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults());

        return http.build();
    }
}
```

This is an illustrative configuration for a Servlet application using sessions. Actual imports and authentication components depend on project configuration. If using Spring Boot auto-configuration, check the default repository before declaring a bean manually.

`SessionCreationPolicy.IF_REQUIRED` allows creating a session when needed. This is usually the right choice for web applications with form login that store context in `HttpSession`. The session policy should align with the application's authentication architecture and endpoints.

## 6. SessionCreationPolicy Affects Context Saving

Spring Security provides session creation policies:

| Policy | High-Level Behavior | Impact on SecurityContext in Session |
|---|---|---|
| `ALWAYS` | Always create an HTTP session | A session exists to save context, even if the request does not yet need one |
| `IF_REQUIRED` | Create a session when needed | Suitable for form login and session-based authentication |
| `NEVER` | Do not proactively create a new session, but may use an existing one | Can save/read context if a session already exists |
| `STATELESS` | Do not use a session to store SecurityContext for the request | Does not rely on HttpSession to maintain login |

`STATELESS` is typically suitable for APIs authenticating with bearer tokens that do not store login state in a session. If you configure `STATELESS` yet expect `HttpSessionSecurityContextRepository` to maintain login, subsequent requests will not behave as expected.

`NEVER` does not mean forbidding every other component from creating a session. It only controls Spring Security's policy; the application or another component can still create an `HttpSession`.

Choose the policy based on how clients authenticate. Browser applications with session cookies typically use `IF_REQUIRED`; stateless APIs typically use `STATELESS` and a different authentication mechanism. Do not mix the two models without clearly defining which endpoints use sessions.

## 7. Saving SecurityContext After Successful Authentication

In Spring Security 6, `SecurityContextHolderFilter` defaults to requiring explicit context saving. The filter loads the context from the repository and sets it on `SecurityContextHolder`, then clears the context when the request ends. It does not automatically save every change back to the repository merely because the application called `SecurityContextHolder.setContext()`.

Standard authentication filters such as form login handle context saving according to `SecurityContextRepository` configuration. However, if the application writes a custom login filter or authenticates manually inside a controller, it must save the context explicitly.

Example context creation workflow:

```java
SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(authentication);
SecurityContextHolder.setContext(context);

securityContextRepository.saveContext(context, request, response);
```

Calling `saveContext` is the key step to persist the context across to the next request when using explicit save. Merely setting the context on the holder may cause the user to be seen as authenticated during the current request while becoming anonymous on the next request.

Do not share the same mutable `SecurityContext` instance across multiple threads or multiple users. Creating a fresh context with `createEmptyContext()` avoids inadvertently mutating a shared context.

## 8. Custom Authentication Filter Example

A custom authentication filter needs to perform all steps: verify credentials, create the context, set the context on the holder, and save it to the repository. In real applications, extend or configure Spring Security's standard filters if possible; the following example only illustrates the context persistence point.

```java
public class ApiLoginFilter extends OncePerRequestFilter {

    private final AuthenticationManager authenticationManager;
    private final SecurityContextRepository securityContextRepository;

    public ApiLoginFilter(
            AuthenticationManager authenticationManager,
            SecurityContextRepository securityContextRepository) {
        this.authenticationManager = authenticationManager;
        this.securityContextRepository = securityContextRepository;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain)
            throws ServletException, IOException {

        if (!"/api/login".equals(request.getRequestURI())) {
            filterChain.doFilter(request, response);
            return;
        }

        Authentication requestToken =
                createAuthenticationRequest(request);

        Authentication authenticated =
                authenticationManager.authenticate(requestToken);

        SecurityContext context =
                SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authenticated);
        SecurityContextHolder.setContext(context);

        securityContextRepository.saveContext(
                context, request, response);

        filterChain.doFilter(request, response);
    }
}
```

Token creation and error-handling methods are omitted to focus on persistence. A real filter must handle invalid credentials, endpoint restrictions, appropriate CSRF, session fixation, and error responses. Do not place raw credentials into the session or logs.

If the filter is manually added to `SecurityFilterChain`, ensure proper ordering relative to the context-loading filter. An authentication filter running before the context is loaded may be overwritten or fail to coordinate properly with the repository. Prefer standard authentication extension points and test both the login request and subsequent requests.

## 9. Session Fixation and Changing the Session ID After Login

Before authentication, the browser may already have a session ID. If the application keeps that same ID after the user logs in, an attacker could fix a known ID and wait for the victim to log in. This is session fixation.

Spring Security provides session fixation protection. On Servlet APIs supporting `changeSessionId()`, the default strategy typically rotates the ID after successful authentication. On older containers, a migrate-session or new-session strategy may be used depending on configuration.

Spring Session implements `HttpSession` on top of a repository; the session ID change operation is forwarded to the repository. When properly integrated, necessary session data can be retained according to the protection strategy while the old ID is no longer the new session identifier.

Do not preserve the same session ID across the login boundary. If writing a custom authentication flow, invoke the appropriate session authentication strategy or use a standard filter so session fixation protection is applied. After the ID changes, the response must issue the new identifier for the client to use.

## 10. How Long Does SecurityContext Exist?

`SecurityContext` is stored in the session and lives for the session's lifecycle. If the session times out after 30 minutes of inactivity, requests after that period cannot restore the context from the expired session.

Several events can end or alter the context:
- The user logs out and the session is invalidated.
- An administrator revokes the session.
- The session expires due to timeout.
- The session is deleted from Redis/JDBC.
- The session ID changes during fixation protection.
- The application changes its authentication policy or principal.

Cookie expiration and session timeout are two separate concepts. A cookie remaining in the browser does not prove the server-side context still exists. If the repository has deleted the session or marked it expired, the context can no longer be restored.

When immediate permission revocation is required, do not simply wait for timeout. You can delete the principal's sessions or force re-authentication according to security policy. The repository and principal indexing strategy must support the corresponding revocation workflow.

## 11. SecurityContext and Spring Session Serialization Data

When Spring Session stores sessions in Redis or JDBC, session attributes are serialized according to repository configuration. `SecurityContext` may contain `Authentication`, the principal, authorities, and related objects.

With Java Serialization, objects in the object graph must satisfy the serializer's serialization requirements. A non-serializable custom principal can cause session saving to fail. With JSON, sufficient type mapping and metadata are needed to reconstruct the authentication types used.

Points to check:
- Whether the custom principal is supported by the serializer.
- Whether the `Authentication` implementation can be restored after reading.
- Whether authorities and principal fields have stable types across versions.
- Whether the serializer/allowlist permits the required classes.
- Whether all instances in the cluster use the same serializer, type mapping, and compatible versions.

Do not store entire user entities or large profile data in the principal unnecessarily. Use a compact principal containing a stable identifier and the authentication details needed for authorization. Do not keep raw passwords, long-lived access tokens, or unnecessary secrets in the session.

During a rolling deployment, the new version must be able to read contexts written by the old version while sessions remain valid. Changing the principal package, authentication token, or serializer without a compatibility plan can cause deserialization errors or force users to log in again.

## 12. Access Permissions Are Checked After Context Restoration

Restoring `SecurityContext` only determines which principal the request represents and the authorities attached to the session. Spring Security still has to enforce authorization rules on the request or method.

Example:

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(authorize -> authorize
            .requestMatchers("/admin/**").hasRole("ADMIN")
            .requestMatchers("/orders/**").hasAuthority("orders:read")
            .anyRequest().authenticated());

    return http.build();
}
```

In this example, a valid session can restore the logged-in user, yet the `/admin/**` endpoint still requires role `ADMIN` and `/orders/**` requires authority `orders:read`. Do not use a session ID or a client-supplied attribute to make authorization decisions yourself.

If a user's permissions change in the database, authorities stored in the context may not update until the context is recreated or the session is revoked. Systems requiring immediate permission revocation need a strategy to refresh principal/authorities, invalidate sessions, or check permissions against an authoritative source for sensitive operations.

## 13. Logout Must Clear Context and Invalidate Session

Logout must perform both actions:
1. Clear `SecurityContext` from `SecurityContextHolder` and the repository.
2. Invalidate the HTTP session per logout policy and remove the corresponding identifier cookie.

Spring Security provides the logout filter and handlers such as `SecurityContextLogoutHandler` to clear the context, invalidate the session, and handle authentication. Spring Session receives the invalidation through its `HttpSession` implementation and deletes the data from the repository.

Example configuration:

```java
http.logout(logout -> logout
        .logoutUrl("/logout")
        .invalidateHttpSession(true)
        .clearAuthentication(true)
        .deleteCookies("SESSION")
);
```

The cookie name must match the `CookieSerializer` in use. With some Spring Session configurations, the logout handler can delete the cookie through `HttpSessionIdResolver`; verify the resolver configuration and avoid creating conflicting cookie deletion mechanisms.

If you only delete the cookie in the browser without invalidating the session on the server, a leaked session ID can still be used. Conversely, if the session is invalidated while the client retains the old ID, the next request must be treated as having no valid session.

A logout endpoint using cookie authentication must be CSRF-protected according to the application's policy. Do not turn logout into a GET request that can be triggered unintentionally if that violates your security design.

## 14. SecurityContext Across Multiple Instances

When Spring Session uses a shared Redis or JDBC store, multiple instances can read the same `HttpSession` and the `SPRING_SECURITY_CONTEXT` attribute. This allows users to send requests to another instance while maintaining an authenticated session.

All instances must align on:
- Cookie name, domain, path, and session ID resolution method.
- Session repository, namespace, or database/schema.
- Serializer and type mapping for session attributes.
- Compatible Spring Security/Spring Session versions.
- `SecurityContextRepository` configuration and session policy.
- Handling of logout, session fixation, and timeouts.

If one instance cannot read the principal due to a different serializer or a different session repository namespace, the user may be treated as anonymous when requests are routed to that node.

Sharing context does not mean concurrent requests across multiple instances are serialized. Two requests can read the same `SecurityContext` simultaneously and write to the session concurrently. Do not store shared mutable business state in the context; keep the principal/authorities compact and use a transactional business store for concurrently modified data.

## 15. Async Processing and SecurityContextHolder

In Servlet, the default `SecurityContextHolder` usually relies on `ThreadLocal`. When work is handed off to another thread, the context is not automatically present on the new thread.

If a controller or service dispatches work to an executor, use Spring Security-supported mechanisms such as `DelegatingSecurityContextExecutor` or corresponding wrappers to propagate the context intentionally. For Servlet async or other dispatch mechanisms, check how the filter chain and `RequestAttributeSecurityContextRepository` preserve context within the same request.

Do not change `SecurityContextHolder.setStrategyName` to `MODE_INHERITABLETHREADLOCAL` as a general way to propagate context across thread pools. Thread pools reuse threads; context can leak across tasks if lifecycles are not properly managed. Always verify the context is cleared after a task completes.

The session repository maintains context across HTTP requests. It does not automatically propagate context to background jobs, schedulers, or message consumers.

## 16. Testing That SecurityContext Is Saved and Restored

A test that merely verifies login returns HTTP 200 is insufficient. You need to prove the context is stored in the session and a subsequent request restores the principal.

With MockMvc and Spring Security Test, you can test:
1. Send a login request using the actual mechanism.
2. Extract the session/cookie from the response.
3. Send a protected request with that same session.
4. Confirm the endpoint sees the expected principal and authorities.
5. Log out.
6. Resend the old session ID and confirm the request is no longer authenticated.

Illustrative example of reading the principal:

```java
mockMvc.perform(get("/me").session(session))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.username").value("user-42"));
```

This only illustrates a request using the same `MockHttpSession`. You must create the session through the authentication flow or set up the context using appropriate test support; do not hardcode an arbitrary session ID and conclude persistence works.

With Spring Session Redis/JDBC, include integration tests using a real store:
- Log in via instance A and verify the context is saved.
- Send a request carrying the same cookie to instance B.
- Verify B restores the principal and authorities.
- Log out on A and verify B no longer accepts the old session.
- Expire the session and verify the context is not restored.
- Verify the serializer can read the context after a rolling upgrade or principal DTO change.

You should also test the `STATELESS` session policy to ensure a stateless application does not accidentally rely on a session, and test custom authentication filters to verify they call `saveContext`.

## 17. Common Errors and Diagnosis

| Symptom | Possible Cause | Investigation Direction |
|---|---|---|
| Login succeeds but next request becomes anonymous | Context not saved to repository or using explicit save without calling `saveContext` | Check authentication filter and `SecurityContextRepository` |
| Session exists without `SPRING_SECURITY_CONTEXT` | Session policy does not create session or repository does not save context | Check `SessionCreationPolicy` and save behavior |
| One node recognizes user, another sees anonymous | Inconsistent repository/namespace/cookie/serializer | Compare configurations across all instances |
| Serialization error during login | Principal or Authentication object graph incompatible with serializer | Check serializable classes, type mapping, and allowlist |
| Session still works after logout | Only cookie was deleted, server-side session not invalidated, or logout handler did not run | Check session repository and logout chain |
| Async request does not see principal | Context not propagated to executor thread | Use DelegatingSecurityContext executor |
| User retains old permissions after role change | Old authorities remain in saved SecurityContext | Refresh or revoke session according to policy |

When diagnosing, do not log the entire `SecurityContext`, credentials, or session IDs. Only log masked reference codes, safe principal identifiers, repository names, and error types sufficient for tracing.

## 18. Safe Configuration Process

When integrating Spring Security with Spring Session:

1. Confirm the application uses Servlet `HttpSession`; do not apply this configuration to WebFlux `WebSession`.
2. Choose an appropriate Spring Session repository and configure all instances to share the store.
3. Verify `SessionRepositoryFilter` runs before Spring Security filters.
4. Use an appropriate `SecurityContextRepository`, usually combining request attributes and HTTP session.
5. Choose `SessionCreationPolicy` according to the authentication model.
6. With custom authentication, save the context explicitly when using explicit save.
7. Protect against session fixation by rotating the ID after authentication.
8. Ensure the principal and `Authentication` are compatible with the Redis/JDBC serializer.
9. Logout must clear context, invalidate the session, and delete the client identifier.
10. Test the same session across multiple instances, expiration, logout, async processing, and rolling deployments.

`SecurityContext` is where Spring Security holds the authenticated identity and authorities; `HttpSessionSecurityContextRepository` persists that context across requests. When Spring Session replaces `HttpSession` with a session stored in Redis or JDBC, the context can be shared across multiple instances while business code continues using familiar Servlet APIs. Correctness depends on saving the context at the right time, choosing the appropriate session policy, protecting session IDs, safely serializing principals, and thoroughly revoking sessions on logout or expiration.
