# Restoring and Saving SecurityContext Across Spring Security Versions and Configurations

Spring Security stores the current authentication state in a `SecurityContext` object. In a Servlet application using Spring Session, `SecurityContext` is typically stored as an attribute of `HttpSession`; Spring Session places that attribute into a shared store such as Redis or JDBC. As a result, a subsequent request can arrive at a different instance and still restore the user's `Authentication`.

The key point is that `SecurityContextHolder` and the session store serve two different roles. `SecurityContextHolder` provides the authentication context to code handling the current request. `SecurityContextRepository` is responsible for reading and writing the context so the next request can restore it. Specifically starting in Spring Security 6, setting `SecurityContext` on `SecurityContextHolder` does not mean it will automatically be saved to the session. Configurations and custom authentication code must follow the explicit save policy.

## 1. What Does SecurityContext Contain?

`SecurityContext` holds an `Authentication` object. `Authentication` typically represents:

- Principal: the identity of the authenticated user or client.
- Authorities: granted permissions or roles.
- Authenticated status: indicates whether authentication has completed.
- Details: auxiliary information from the authentication process, if any.

For example, after a user logs in, `Authentication` may contain `UserDetails` as the principal and a list of authorities such as `ROLE_USER`. Spring Security places the current `SecurityContext` into `SecurityContextHolder` so components such as authorization filters, method security, and controllers can access it.

~~~java
Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();

if (authentication != null && authentication.isAuthenticated()) {
    Object principal = authentication.getPrincipal();
}
~~~

`SecurityContextHolder` should not be treated as a long-term store. In the Servlet model, the context is typically bound to the request/thread and cleared when the request ends. For the next request to recognize the user, `SecurityContext` must be restored from `SecurityContextRepository`.

## 2. Role of SecurityContextRepository

`SecurityContextRepository` is Spring Security's abstraction for loading and saving `SecurityContext`. In traditional Servlet integration, the key implementation is `HttpSessionSecurityContextRepository`. It stores the context in `HttpSession`, typically under an attribute named `SPRING_SECURITY_CONTEXT`.

When the application uses Spring Session, `HttpSession` has already been replaced by Spring Session's shared session repository. Therefore, `SecurityContext` saved via `HttpSession` also goes into Redis or JDBC without controllers manually interacting with Redis keys or JDBC tables.

High-level flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant F as Spring Security filters
    participant H as SecurityContextHolder
    participant R as SecurityContextRepository
    participant S as Spring Session
    participant D as Redis or JDBC
    C->>F: Request with session ID
    F->>R: loadDeferredContext / loadContext
    R->>S: Read HttpSession
    S->>D: Find session and attributes
    D-->>S: Session data
    S-->>R: SPRING_SECURITY_CONTEXT
    R-->>H: SecurityContext
    F->>H: Set context for request
    F-->>C: Process request and response
    Note over R,D: Upon new authentication, context must be saved per policy
~~~

Context-loading APIs differ across Spring Security generations. Newer versions have deferred loading via `DeferredSecurityContext`; application code should rely on `SecurityContextRepository` and DSL configuration rather than calling internal filter APIs.

### 2.1. HttpSessionSecurityContextRepository

This repository associates `SecurityContext` with `HttpSession`. When loading the context, it looks up the stored attribute in the session. When saving, it can create a session if allowed and if needed. When the context is empty or no longer authenticated, removal/non-saving behavior depends on the implementation and version.

Do not manually read or write the `SPRING_SECURITY_CONTEXT` attribute with `session.setAttribute` in a controller. Use `SecurityContextRepository` so Spring Security handles lifecycle, session creation policy, and compatibility details.

### 2.2. DelegatingSecurityContextRepository

Modern Spring Security configurations commonly use `DelegatingSecurityContextRepository` to combine multiple repositories. A common setup combines:

- `RequestAttributeSecurityContextRepository`: keeps the context in request scope and supports dispatches such as `ERROR`.
- `HttpSessionSecurityContextRepository`: persists the context across requests via `HttpSession`.

Combining them both preserves the context across dispatches of the same request and saves login state via the session. The default repository may vary by version and configuration; replace it only when the application has a clear requirement.

## 3. How Does Spring Session Connect with Spring Security?

Spring Session integrates into the Servlet container using `SessionRepositoryFilter`. This filter wraps the request/response so the `HttpSession` used by the application maps to `SessionRepository`. Spring Security does not need to know whether the session is stored in container memory, Redis, or JDBC; it continues working via `HttpSession` and `SecurityContextRepository`.

When a request arrives:

1. `SessionRepositoryFilter` restores `HttpSession` from the session ID sent by the client.
2. Spring Security loads `SecurityContext` through `SecurityContextRepository`.
3. `SecurityContext` is placed into `SecurityContextHolder` for the scope of request processing.
4. Authentication and authorization filters use `Authentication` and authorities.
5. If there is a new login or a context change requiring persistence, Spring Security writes the context through the repository.
6. Spring Session saves session attributes into the shared store according to configuration.

Therefore, filter ordering and ensuring the Spring Session filter runs before security processing matter. In a standardly configured Spring Boot application, the starter and auto-configuration usually set up the required order. If you register filters manually or use multiple `FilterRegistrationBean`s, verify `SessionRepositoryFilter` is placed in the right position and registered only once.

## 4. Configuring SecurityFilterChain with Shared Sessions

A basic Servlet configuration can use form login, allow sessions when needed, and use a combined `SecurityContextRepository`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.context.DelegatingSecurityContextRepository;
import org.springframework.security.web.context.HttpSessionSecurityContextRepository;
import org.springframework.security.web.context.RequestAttributeSecurityContextRepository;
import org.springframework.security.web.context.SecurityContextRepository;

@Configuration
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
            SecurityContextRepository securityContextRepository)
            throws Exception {

        http
            .securityContext(context -> context
                .securityContextRepository(securityContextRepository)
                .requireExplicitSave(true)
            )
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.IF_REQUIRED)
                .sessionFixation(fixation -> fixation.changeSessionId())
            )
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/login", "/assets/**").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(form -> form.permitAll());

        return http.build();
    }
}
~~~

This is an example for a Servlet application using modern Spring Security. Imports and DSL calls must match your project's dependency versions. If the default configuration already provides an appropriate repository, there is no need to declare a bean just to repeat the default. What matters is that the entire filter chain and custom authentication code use the same `SecurityContextRepository`.

`SessionCreationPolicy.IF_REQUIRED` allows creating a session when needed to store `SecurityContext` or other features. If the application needs stateless authentication, choose a different appropriate policy and authentication mechanism; do not use `STATELESS` and still expect `SecurityContext` to be restored from `HttpSession`.

## 5. Key Changes Between Spring Security Versions

An important change to watch for when upgrading from older Spring Security configurations to 5.8/6.x is how `SecurityContext` is saved.

| Mechanism | Load Behavior | Save Behavior |
|---|---|---|
| Legacy SecurityContextPersistenceFilter | Loads context before processing the request | Tracks changes and auto-saves when request completes |
| Modern SecurityContextHolderFilter | Loads context, usually via deferred mechanism | Does not auto-save every change; authentication components must save explicitly |

In the legacy model, code could set `Authentication` on `SecurityContextHolder` and rely on the filter to auto-save the context when the response finished. In the modern model, `SecurityContextHolderFilter` is only responsible for loading the context and clearing the holder; it does not automatically save changes merely because the application called `setContext`.

Spring Security 6 requires explicit save by default. This clarifies which component is responsible for persisting authentication state and prevents temporary changes during a request from inadvertently creating or updating a session.

### 5.1. Signs of Errors After Upgrading

A common failure:

1. A custom login endpoint successfully authenticates username/password.
2. The code creates a `SecurityContext` and calls `SecurityContextHolder.setContext(context)`.
3. The response returns success.
4. The next request arrives, yet the user is treated as anonymous.

The cause may be that the context was only placed into the current request's holder without being saved via `SecurityContextRepository`. When the request ends, the holder is cleared; the next request has no context to load from the session.

### 5.2. requireExplicitSave

In modern configuration, `requireExplicitSave(true)` makes explicit that authentication code must save the context. Some versions allow setting `false` to preserve the legacy behavior based on `SecurityContextPersistenceFilter`. This can serve as a short-term migration bridge, but should not be used to hide unfixed custom filters.

When upgrading, inventory all points that perform custom authentication, such as custom authentication filters, REST login controllers, SSO callbacks, remember-me integration, or impersonation mechanisms. Every place creating a new `Authentication` must clearly identify where and when the context is saved.

## 6. Explicitly Saving SecurityContext in Custom Login Flows

If the application implements its own login endpoint instead of using `formLogin`, after `AuthenticationManager` successfully authenticates, you must create the context and save it using the repository.

Servlet controller example:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.context.SecurityContextRepository;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

@RestController
public class LoginController {

    private final AuthenticationManager authenticationManager;
    private final SecurityContextRepository securityContextRepository;

    public LoginController(
            AuthenticationManager authenticationManager,
            SecurityContextRepository securityContextRepository) {
        this.authenticationManager = authenticationManager;
        this.securityContextRepository = securityContextRepository;
    }

    @PostMapping("/api/login")
    public ResponseEntity<Void> login(
            @RequestBody LoginRequest body,
            HttpServletRequest request,
            HttpServletResponse response) {

        Authentication authentication =
            authenticationManager.authenticate(
                UsernamePasswordAuthenticationToken.unauthenticated(
                    body.username(), body.password()
                )
            );

        SecurityContext context =
            SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        SecurityContextHolder.setContext(context);

        securityContextRepository.saveContext(context, request, response);
        return ResponseEntity.noContent().build();
    }

    public record LoginRequest(String username, String password) {}
}
~~~

This example illustrates the principle; the application still needs to configure `AuthenticationManager`, handle `AuthenticationException`, CSRF, login rate limiting, and error responses. `saveContext` must be called before the response is committed so the repository can create the session and send the session cookie if needed.

Do not merely call `SecurityContextHolder.setContext`. Also do not manually call `session.setAttribute("SPRING_SECURITY_CONTEXT", context)`, because doing so bypasses the repository, request-scoped storage, and Spring Security policies.

### 6.1. Built-in Authentication Filters

Built-in authentication mechanisms such as form login already know how to save the context via `SecurityContextRepository`. Controllers do not need to save a second time when letting standard filters handle the whole flow. Explicit saving is especially important for authentication code written by the application itself.

## 7. SessionCreationPolicy Affects Context Saving

`SessionCreationPolicy` controls whether Spring Security creates or uses `HttpSession`:

| Policy | Behavior | Impact on SecurityContext |
|---|---|---|
| ALWAYS | Always create a session | A session exists to save context |
| IF_REQUIRED | Create when a feature requires it | Typically suitable for session-based login applications |
| NEVER | Do not proactively create a session, but may use an existing one | Can restore context if a session already exists; should not expect it to create a new session itself |
| STATELESS | Do not create and do not use HttpSession to store SecurityContext | Does not use session-backed authentication |

If using Spring Session Redis/JDBC for traditional web login, `IF_REQUIRED` is usually the appropriate choice. However, other components such as request cache, CSRF, or authentication flows can also affect session creation. Check the entire configuration rather than looking at a single `sessionCreationPolicy` line.

Do not choose `STATELESS` just to reduce session load while still expecting `SecurityContext` to persist across multiple requests. If choosing stateless, use a credential/token mechanism and `SecurityContextRepository` suited for that model.

## 8. Session Fixation Protection and Session ID Rotation

Before login, the client may already have an anonymous session. After successful authentication, Spring Security needs to prevent attackers from exploiting a previously known session ID. Session fixation protection policies usually change the session ID after authentication.

With Servlet containers supporting Servlet 3.1+, the `changeSessionId()` strategy changes the current session's ID while keeping valid attributes. Other strategies may create a new session and migrate attributes or behave differently depending on configuration.

When using Spring Session:

- Let Spring Security perform session fixation protection through the Servlet API.
- Ensure `SessionRepositoryFilter` is properly registered so session ID operations pass through Spring Session.
- Verify the new ID is sent to the client after login.
- Confirm subsequent requests on another instance still restore `SecurityContext`.
- Do not retain old session IDs in JavaScript or client caches.

Do not write custom ID-changing logic by generating a random string and assigning it to a cookie. Session IDs must be generated and managed by the framework via secure mechanisms.

## 9. Logout and Clearing SecurityContext from the Session Store

Logout needs to remove `SecurityContext` from the holder and end or clean up the session according to policy. Spring Security's built-in logout configuration typically coordinates handlers to:

- Clear `Authentication` from `SecurityContextHolder`.
- Invoke `SecurityContextLogoutHandler` to clear the context and invalidate `HttpSession` as configured.
- Delete the session cookie or instruct the resolver to expire the cookie.
- Redirect or return an appropriate response.

When using Spring Session, invalidating `HttpSession` is mapped to the shared repository. Session data is deleted or invalidated according to the implementation; subsequent requests carrying the old ID cannot restore authentication state.

Example configuration:

~~~java
http.logout(logout -> logout
    .logoutUrl("/logout")
    .invalidateHttpSession(true)
    .clearAuthentication(true)
    .deleteCookies("SESSION")
);
~~~

The cookie name `SESSION` is only an example; use the exact cookie name issued by the actual resolver. For REST APIs, you can return 204 instead of redirecting. The logout endpoint needs CSRF protection according to the application model; do not turn logout into an unprotected GET endpoint.

## 10. SecurityContext and Serialization in Redis/JDBC

`SecurityContext` is an object graph, not just a username string. It can contain `Authentication`, the principal, authorities, and details. When Spring Session stores this attribute in Redis or JDBC, the repository's serializer must be able to convert and restore the entire object graph.

Considerations:

- If using Java serialization, the principal class and nested objects must be compatible with the serializer.
- Custom `UserDetails` should be small, stable, and implement `Serializable` if required by the serializer.
- Do not put large ORM entities, lazy proxies, services, or open resources into the principal/details.
- If using a JSON serializer, configure safe type mappings for `SecurityContext` and the `Authentication` types used.
- Do not enable broad polymorphic typing to deserialize arbitrary classes from payloads.
- All nodes must run compatible versions of Spring Security, Spring Session, and serializers during rolling deployments.

Do not manually serialize `SecurityContext` to JSON in a controller. Let `SecurityContextRepository` and `SessionRepository` manage the data according to the chosen configuration.

### 10.1. Upgrading Versions While Old Sessions Remain

A new deployment can change the principal class, authorities, or serializer configuration. Sessions written by the old version may still reside in Redis/JDBC and be read by the new version.

Before upgrading:

1. Save a representative `SecurityContext` fixture from the current version in a safe test environment.
2. Verify the new version can deserialize the old fixture.
3. Check custom principals, authorities, and details.
4. If a rolling deployment runs two versions concurrently, determine whether old nodes can read data written by new nodes.
5. If formats are incompatible, deploy a compatible reader before the new writer or plan to expire/revoke old sessions.

Do not commit real `SecurityContext` objects or session IDs into public test repositories or logs. Fixtures must be sanitized of sensitive data.

## 11. Managing Multiple Login Sessions

A user can have multiple sessions across different browsers or devices. Spring Security supports concurrent session control, and when using Spring Session across multiple instances, the registry needs to look up sessions from the shared store.

In Servlet, `SpringSessionBackedSessionRegistry` can be used with a repository that supports finding sessions by principal. This enforces session limits cluster-wide rather than only seeing sessions observed by a single JVM.

Conditions to verify:

- The repository implements an appropriate principal-based index API.
- Principal names are determined consistently across all nodes.
- Maximum sessions and expired-session strategy configurations are identical.
- Logout or session expiration updates the registry/index.
- Tests verify two concurrent logins are handled according to policy.

Do not use an in-memory-only `SessionRegistry` if the goal is to limit sessions cluster-wide. Each instance may see a different subset of sessions and exceed the global limit.

## 12. Distinguishing Servlet SecurityContextRepository from WebFlux

This lesson focuses on Servlet applications using `HttpSession` and Spring Session. WebFlux has a different model:

| Servlet | WebFlux |
|---|---|
| HttpSession | WebSession |
| SecurityContextRepository in Servlet security chain | ServerSecurityContextRepository |
| HttpSessionSecurityContextRepository | WebSessionServerSecurityContextRepository or appropriate implementation |
| Request/thread-bound SecurityContextHolder | Reactive SecurityContext via Reactor Context |

Do not use `HttpSessionSecurityContextRepository` for pure WebFlux. In a reactive application, do not rely on `ThreadLocal` `SecurityContextHolder` in the Servlet way; the security context is propagated through Reactor Context and reactive security APIs.

If an application contains both Servlet and WebFlux stacks, clearly identify which chain and repository apply to each request path. Do not share incompatible repository beans just because both share `SecurityContextRepository` in their names.

## 13. Testing Saving and Restoring SecurityContext

Tests must prove that subsequent requests, even when reaching another node, receive the saved `Authentication`. Checking `SecurityContextHolder` within the same request alone is not enough.

| Scenario | How to Test | Expected Result |
|---|---|---|
| Form login | Log in via standard filter, keep cookie | Auth response succeeds and session is created when needed |
| Subsequent request | Send old cookie to protected endpoint | Authentication is restored |
| Custom login | Call AuthenticationManager then saveContext | Next request is authenticated |
| Holder-only set | Omit saveContext in a migration test | Next request is not treated as logged in under explicit save mode |
| Switch instance | Log in on A, send next request to B | B restores the same SecurityContext |
| Session fixation | Log in with an old session ID | Client receives a new ID and context remains saved |
| Logout | Call logout and resend old ID | Session is invalidated, request is rejected |
| Expiration | Wait for idle timeout | Context is no longer restored |
| Legacy deserialize | Read fixture from previous version | Data is restored or error is handled safely |
| Concurrent sessions | Log in from multiple clients | Session limit is enforced cluster-wide |

Integration test example with MockMvc:

~~~java
MvcResult login = mockMvc.perform(post("/login")
        .param("username", "alice")
        .param("password", "test-password"))
    .andExpect(status().is3xxRedirection())
    .andReturn();

MockHttpSession session =
    (MockHttpSession) login.getRequest().getSession(false);

mockMvc.perform(get("/profile").session(session))
    .andExpect(status().isOk());
~~~

This example only illustrates the flow; status codes and how the session is retrieved depend on form login configuration. With real Spring Session Redis/JDBC, use integration tests running a real repository and verify requests across two application instances or two application contexts.

### 13.1. Testing Explicit Save

Add a test for a custom authentication endpoint:

1. Authenticate credentials via `AuthenticationManager`.
2. Create `SecurityContext` and call `saveContext`.
3. Retain the cookie/ID from the response.
4. Send a new request to an endpoint requiring authentication.
5. Confirm principal and authorities match.

You can then add a negative test omitting `saveContext` to verify the system does not mistakenly rely on `ThreadLocal` state from the previous request.

## 14. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Login succeeds but next request is anonymous | Context only placed in SecurityContextHolder, not saved | Call SecurityContextRepository.saveContext in custom flows |
| Session loses login after upgrading to Spring Security 6 | Switched to explicit save while custom filter still relies on legacy auto-save | Inventory and update all points creating Authentication |
| Context does not appear in Redis/JDBC | Session not created, different repository, or save did not run | Check session policy, repository, and response lifecycle |
| One node reads it, another fails deserialization | Different serializer/classpath | Align dependencies and principal data |
| Old session still valid after logout | Only cookie deleted or repository not invalidated | Use logout handler and verify delete/invalidate |
| Login drops session attributes | Session fixation strategy or custom new-session code does not migrate attributes as expected | Check fixation strategy and test attribute migration |
| Concurrent session limit inaccurate | SessionRegistry only in local memory or principal index missing | Use SpringSessionBackedSessionRegistry and appropriate repository index |
| SecurityContext saved in stateless app | Inconsistent session policy and repository configuration | Clearly choose stateful or stateless architecture |
| Error occurs only during rolling deployment | Two versions have incompatible SecurityContext/principal serialization | Test legacy fixtures and reader-first strategy |

## 15. Implementation Principles

- Use `SecurityContextRepository` to manage loading and saving `SecurityContext`.
- In Servlet applications using Spring Session, `HttpSessionSecurityContextRepository` stores the context via `HttpSession`; Spring Session puts the session into Redis/JDBC.
- Distinguish in-request `SecurityContextHolder` from the repository storing context across requests.
- In modern Spring Security, understand explicit save; custom authentication flows must call `saveContext` before the response commits.
- Use the same `SecurityContextRepository` across the filter chain and custom authentication code.
- Choose an appropriate `SessionCreationPolicy`; do not use `STATELESS` if session-backed authentication is needed.
- Keep session fixation protection, logout invalidation, and cookie/header resolvers consistent.
- Ensure the principal and `Authentication` object are compatible with the repository serializer.
- When upgrading versions, test legacy `SecurityContext` data and the read/write matrix between nodes.
- Use a shared registry when limiting concurrent sessions across multiple instances.
- For WebFlux, use a reactive security context repository and `WebSession`; do not apply Servlet configurations.

Spring Session provides shared `HttpSession` storage, while Spring Security manages restoring and saving `SecurityContext`. When both layers are configured consistently, requests can traverse multiple instances while preserving user identity and permissions. When upgrading Spring Security—especially from legacy auto-save to explicit save—review every custom authentication flow to guarantee the context is written to the repository before the request completes.
