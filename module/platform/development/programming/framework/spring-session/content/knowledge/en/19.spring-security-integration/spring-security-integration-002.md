# Integration Order Between Spring Session and the Security Filter Chain

In a Spring application running on Servlet, Spring Session replaces the default `HttpSession` storage with a repository such as Redis or JDBC. Spring Security also needs access to the session to restore `SecurityContext`, save requests for post-login redirection, manage CSRF tokens, and invalidate the session on logout. For these components to share the same session, `SessionRepositoryFilter` must run before `springSecurityFilterChain` and before any other Servlet filter that might call `request.getSession()`.

A common point of confusion is that there are two filter order layers. The Servlet container orders filters outside the application; inside Spring Security's filter proxy, `FilterChainProxy` orders its own security filters. `SessionRepositoryFilter` sits at the container layer. APIs such as `HttpSecurity.addFilterBefore(...)` only change the order within the security chain and cannot fix the position of `SessionRepositoryFilter` at the container layer.

## 1. Why Does Filter Order Affect the Session?

The Servlet container invokes filters in their registration order before passing the request to the target servlet, usually `DispatcherServlet`. A filter can read or wrap the request/response and then call `chain.doFilter(...)` to forward it.

Spring Session integrates with the Servlet API via `SessionRepositoryFilter`. This filter reads the session ID from the request via `HttpSessionIdResolver`, loads the session from `SessionRepository`, and then wraps the request/response so downstream components continue using `HttpSession` normally. When the request finishes, session changes are saved via the repository according to the configured policy.

If a filter running before `SessionRepositoryFilter` calls `request.getSession()` or `getSession(true)`, the request has not yet been wrapped by Spring Session. That filter may create or access the Servlet container's session instead of the session stored in Redis/JDBC. As a result, data may exist only in the memory of a single instance, session IDs may become inconsistent, or login state may fail to be restored on another node.

Therefore, the integration rules are:

- `SessionRepositoryFilter` runs before `springSecurityFilterChain`.
- Any Servlet filter that needs to read, create, or update `HttpSession` runs after `SessionRepositoryFilter`.
- Spring Security uses `HttpSession` through Spring Session's request wrapper.
- A filter that only needs `Authentication` already established should be placed inside the security chain at an appropriate position, rather than trying to arbitrarily adjust container order.

## 2. Two Layers of Filter Order

A request typically passes through two layers:

```mermaid
flowchart TD
    A[HTTP request] --> B[Servlet container]
    B --> C[Early Servlet filter, not using session]
    C --> D[SessionRepositoryFilter]
    D --> E[DelegatingFilterProxy: springSecurityFilterChain]
    E --> F[FilterChainProxy]
    F --> G[Security filters in internal order]
    G --> H[Custom security filter if any]
    H --> I[DispatcherServlet]
    I --> J[Controller and service]
    J --> K[Response travels back through filters]
```

**Container layer:** contains `SessionRepositoryFilter`, `DelegatingFilterProxy`, and other Servlet filters. Order here is controlled by Servlet registration, `FilterRegistrationBean`, or deployment configuration such as `web.xml`.

**Spring Security layer:** `DelegatingFilterProxy` delegates the request to the `springSecurityFilterChain` bean, typically `FilterChainProxy`. `FilterChainProxy` selects the matching `SecurityFilterChain` and runs security filters in their internal order. `HttpSecurity.addFilterBefore`, `addFilterAfter`, and `addFilterAt` operate within this layer.

Both layers can contain custom filters, but the meaning of order differs. A filter added to `HttpSecurity` does not automatically run after `SessionRepositoryFilter` if it is simultaneously registered as a separate Servlet filter in the container. You must choose the right execution layer.

## 3. Role of SessionRepositoryFilter

`SessionRepositoryFilter` is the boundary between the Servlet API and Spring Session. Downstream components do not need to know whether the session resides in Redis or JDBC. They simply use `HttpServletRequest.getSession()`, `HttpSession.getAttribute()`, and familiar Servlet APIs.

High-level process:

1. The filter reads the session ID from the cookie or configured resolver.
2. If an ID is present, the filter queries the repository to find the session.
3. The filter wraps the request so downstream `getSession()` calls return the session managed by Spring Session.
4. Spring Security restores `SecurityContext` from the session if the application uses session-based authentication.
5. Controllers and services use session attributes via the Servlet API.
6. When the response finishes, Spring Session persists changes according to the repository and flush/save mode.

Spring Boot and Spring Session can auto-register the filter when dependencies and the repository are properly configured. `SessionRepositoryFilter` defines the `DEFAULT_ORDER` constant to represent a very early default order in the Servlet chain. In a standard configuration, it is placed before Spring Security.

Do not create an extra `SessionRepositoryFilter` if auto-configuration already creates one. Two filters managing the same request can create multiple wrapper layers, causing confusion around session IDs, cookies, and save timing. When customization is needed, first verify the existing filter registration and the actual repository bean.

## 4. Spring Security Needs to See the Wrapped Session

In form login or session-based authentication applications, Spring Security may use `HttpSessionSecurityContextRepository` to save and restore `SecurityContext`. This repository calls the Servlet session API. Hence, it must run after `SessionRepositoryFilter` to operate on the Spring Session-managed session.

Authenticated request flow:

```mermaid
sequenceDiagram
    participant Client as Browser
    participant SRF as SessionRepositoryFilter
    participant Sec as Spring Security
    participant Store as Redis/JDBC
    Client->>SRF: Request with session cookie
    SRF->>Store: Load session by ID
    Store-->>SRF: Session and attributes
    SRF->>Sec: Forward wrapped request
    Sec->>Sec: Restore SecurityContext from HttpSession
    Sec->>Sec: Check authentication and authorization
    Sec-->>Client: Response
```

If `springSecurityFilterChain` runs before `SessionRepositoryFilter`, the security context repository may create or read an `HttpSession` not managed by Spring Session. A request might appear authenticated on node A, while the next request to node B becomes anonymous because the session was not stored in the shared store.

Security components that commonly need the session include:

- `HttpSessionSecurityContextRepository` to store `SecurityContext`.
- Request cache to retain the original request and redirect after login.
- CSRF token repository if tokens are stored in the session.
- Remember-me mechanisms or other security features configured to store state in the session.
- Logout handlers that need to invalidate the session and delete the session cookie.

`permitAll()` only allows a request to access an endpoint. It does not guarantee the request will not create a session: CSRF, request cache, or application code may still require a session.

## 5. Configuring the Session and Security Chain

With Spring Boot, Spring Session can auto-configure the repository and filter. Example configuration for a Servlet application using Redis:

```yaml
spring:
  data:
    redis:
      host: redis.internal
      port: 6379
  session:
    timeout: 30m
    redis:
      namespace: portal:sessions
```

Redis and Spring Session connection properties may vary across Spring Boot versions. Use the exact prefix for your project version and confirm the repository actually created. What matters for filter ordering is that the application has exactly one `SessionRepositoryFilter` bound to the desired repository.

Spring Security example for a session-based application:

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

The example assumes the Spring Session cookie is named `SESSION`. If the application uses a different name or a custom resolver, adjust the cookie deletion configuration accordingly. `IF_REQUIRED` allows Spring Security to create a session when needed; `changeSessionId()` changes the identifier after authentication to prevent session fixation. These behaviors all require the request to have passed through `SessionRepositoryFilter`.

## 6. Container Ordering in Spring Boot

In Spring Boot, `FilterRegistrationBean` lets you register a Servlet filter, URL patterns, and container order. Lower order values run earlier. `SessionRepositoryFilter.DEFAULT_ORDER` can serve as a reference point for placing custom filters that need session access after it.

Example of a custom filter that only needs to check whether the request already has a session:

```java
import java.io.IOException;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.SessionRepositoryFilter;
import org.springframework.web.filter.OncePerRequestFilter;

class SessionInspectionFilter extends OncePerRequestFilter {

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        HttpSession session = request.getSession(false);
        request.setAttribute("hasManagedSession", session != null);
        chain.doFilter(request, response);
    }
}

@Configuration
class ServletFilterConfiguration {

    @Bean
    FilterRegistrationBean<SessionInspectionFilter> sessionInspectionFilter() {
        FilterRegistrationBean<SessionInspectionFilter> registration =
                new FilterRegistrationBean<>(new SessionInspectionFilter());
        registration.setName("sessionInspectionFilter");
        registration.addUrlPatterns("/*");
        registration.setOrder(SessionRepositoryFilter.DEFAULT_ORDER + 10);
        return registration;
    }
}
```

`getSession(false)` only reads an existing session and does not create a new one. The filter is placed after Spring Session's default order so it can observe the wrapped session. Order `DEFAULT_ORDER + 10` is only an example; inspect all filter registrations in the application to ensure the actual position is appropriate. In a standard Boot setup, the Spring Security proxy sits after Spring Session, but custom filters and other container configurations can alter this relationship.

If a filter does not need a session, you can place it before `SessionRepositoryFilter` for early processing. However, you must also verify that any helpers the filter invokes do not silently call `getSession()`.

## 7. Placing Filters Requiring Authentication Inside Spring Security

A filter that needs the authenticated principal or authorities should usually reside inside `SecurityFilterChain`. For example, an audit filter that needs to run after username/password authentication can be added with `addFilterAfter`:

```java
@Bean
SecurityFilterChain securityFilterChain(
        HttpSecurity http,
        AuthenticatedRequestAuditFilter auditFilter) throws Exception {

    http
        .authorizeHttpRequests(authorize -> authorize
            .anyRequest().authenticated()
        )
        .addFilterAfter(auditFilter, UsernamePasswordAuthenticationFilter.class);

    return http.build();
}
```

The `UsernamePasswordAuthenticationFilter` position is only suitable for traditional form login flows. If the application uses bearer tokens, a custom authentication filter, or another mechanism, place the filter after the filter that actually establishes `Authentication`. Do not copy this position if that filter is not present in the security chain.

If the filter only needs to know whether the request has an `Authentication`, distinguish anonymous authentication from a logged-in user. Do not just check `authentication.isAuthenticated()` because `AnonymousAuthenticationToken` can also return `true`. You can use `AuthenticationTrustResolver` or appropriate authorization rules.

`addFilterBefore` and `addFilterAfter` do not change container order. They only order filters inside Spring Security. `SessionRepositoryFilter` must still be registered before `DelegatingFilterProxy` at the container layer.

## 8. Avoiding Double Registration of Custom Filters

Spring Boot can automatically register a bean of type `Filter` into the Servlet container. If the same filter is also added to `HttpSecurity`, the filter can run twice: once at the container level and once inside `FilterChainProxy`.

This commonly happens when a filter is declared with `@Component` or `@Bean`, and also passed into `http.addFilterBefore(...)`/`addFilterAfter(...)`. If the filter should only run inside the security chain, disable container registration:

```java
@Bean
FilterRegistrationBean<AuthenticatedRequestAuditFilter>
disableContainerRegistration(AuthenticatedRequestAuditFilter filter) {
    FilterRegistrationBean<AuthenticatedRequestAuditFilter> registration =
            new FilterRegistrationBean<>(filter);
    registration.setEnabled(false);
    return registration;
}
```

The filter will then run only at the specified position in `HttpSecurity`. Verify there are no additional registrations via `web.xml`, another `FilterRegistrationBean`, or component scanning.

For `SessionRepositoryFilter`, also avoid duplicate registration between auto-configuration and manual configuration. If you need to configure Spring Session manually, follow one consistent configuration path and verify the actual beans/filters after context startup.

## 9. Session Fixation, Saving SecurityContext, and Logout

Proper ordering ensures that security operations affect the session managed by Spring Session.

**After login:** Spring Security verifies credentials, applies session fixation protection, and saves `SecurityContext` according to `SecurityContextRepository`. On Servlet 3.1 and later, the default strategy typically uses `changeSessionId()`. The new ID is sent via the resolver/cookie; session data is stored in the shared repository.

**Subsequent request:** `SessionRepositoryFilter` loads the session using the new ID before Spring Security restores `SecurityContext`. If the request reaches another instance, that node also reads the same session from Redis/JDBC.

**Logout:** Spring Security clears `SecurityContext`, invalidates `HttpSession` according to the logout configuration, and handles the cookie. Because `SessionRepositoryFilter` wraps the request/response, the invalidation is forwarded to the repository and other instances can no longer restore the old session.

If a custom authentication filter performs authentication itself without using built-in mechanisms, check how `SecurityContext` is saved in your Spring Security version. In modern configurations, setting the context on `SecurityContextHolder` during a request does not necessarily save it automatically for the next request; custom flows need to save via `SecurityContextRepository` in a supported manner.

## 10. Session Creation Policy Affects Filters

Spring Security provides `SessionCreationPolicy` to control how the security chain uses sessions:

| Policy | Meaning |
| --- | --- |
| `ALWAYS` | Always create an `HttpSession` |
| `IF_REQUIRED` | Create a session when needed; commonly used with form login |
| `NEVER` | Do not proactively create a session, but still use an existing session |
| `STATELESS` | Spring Security does not use `HttpSession` to store `SecurityContext` for authentication |

`STATELESS` does not forbid all application code from calling `request.getSession()` for its own purposes. If an API endpoint is designed to be stateless, check that CSRF, request cache, custom filters, and controllers do not inadvertently create a session. `SessionRepositoryFilter` may still be installed because the application uses `HttpSession` for other features.

Do not choose `STATELESS` just to reduce session counts without evaluating the authentication flow. Conversely, if using session-based authentication while configuring `STATELESS`, Spring Security will not restore `SecurityContext` from the session as expected.

## 11. Async Dispatch and Filter Order

A Servlet request can go through `REQUEST`, `ASYNC`, `ERROR`, `FORWARD`, or `INCLUDE` dispatches. Filter registration and `OncePerRequestFilter` have specific rules for each dispatch type. If a custom filter needs the session during an async/error dispatch, you must check whether the filter is mapped for that dispatcher type and whether the request wrapper is properly preserved.

Do not hold references to `HttpServletRequest`, mutable `HttpSession`, or request resources in a background task beyond the request lifecycle. If you need to pass information to an async worker, extract the required data into a small DTO. Do not use filter order to replace security context propagation or context propagation mechanisms designed for async processing.

For async requests, check response commit timing and when Spring Session saves the session. Do not assume that the controller returning or the initial thread finishing means all save operations have completed if the async lifecycle is still running.

## 12. Common Errors and Diagnosis

**Spring Security does not restore login on the next request.** Check whether `SessionRepositoryFilter` runs before `springSecurityFilterChain`, whether the cookie is sent back, whether the repository saves the session, and whether `SecurityContextRepository` saves the context. For custom login flows, verify the context is explicitly saved.

**Session exists only on one instance.** Look for a filter running before Spring Session that calls `getSession()`. Compare the repository, Redis/JDBC endpoint, namespace, and serializer across nodes. Verify that requests to another node carry the same cookie ID.

**Custom filter does not see the session.** Check whether the filter is in the container layer or security chain, its actual order, and whether it runs before `SessionRepositoryFilter`. If it only needs the session, register it after Spring Session. If it needs authentication, place it inside the security chain after the appropriate authentication filter.

**Custom filter runs twice.** Check whether the filter is both registered in the container by Boot and added to `HttpSecurity`, or registered via multiple mechanisms. Disable container registration if the filter belongs only to the security chain.

**After logout, old cookie still grants access on another node.** Check whether logout invalidates the session on the server or only deletes the cookie. Send the old cookie directly to another instance and verify the repository no longer returns a valid session.

**Session created unexpectedly on public endpoints.** Check filters calling `getSession()`, the CSRF token repository, the request cache, and controllers. Use `getSession(false)` when only checking for an existing session.

**Changing `addFilterBefore` does not fix `SessionRepositoryFilter` order.** These are two different order layers. Use Servlet registration/`FilterRegistrationBean` for container order; use `HttpSecurity` for security chain order.

## 13. Testing Integration Order

Tests should demonstrate that filters after Spring Session see the repository-managed session, Spring Security restores the context, and another node can read the same session.

| Scenario | What to Verify |
| --- | --- |
| Request without cookie | `getSession(false)` does not create a new session |
| Request creating a session | Cookie and session data are persisted via the repository |
| Custom filter needing session | Filter runs after `SessionRepositoryFilter` and reads attributes properly |
| Successful login | Session fixation protection rotates the ID as configured |
| Subsequent request | Spring Security restores `SecurityContext` from the session |
| Logout | Session is invalidated in the repository and cookie is deleted |
| Filter inside `HttpSecurity` | Runs once at the expected internal position |
| Request to another node | Second node restores the same session from the shared store |
| Async/error dispatch | Filter is invoked according to dispatcher mapping and desired lifecycle |

`MockMvc` is useful for testing security behavior and controllers. However, when you need to verify the actual Servlet container registration order, include integration tests with an embedded container or equivalent deployment environment. Use real Redis/JDBC or Testcontainers to verify session persistence, logout, and sharing across two application contexts.

You can temporarily add logging at the start of filters to record the filter name and dispatcher type to inspect order. Do not log session IDs, cookies, tokens, or `SecurityContext` contents. After verification, remove detailed diagnostic logs or replace them with safe metrics.

## 14. Implementation Checklist

- Confirm the application runs on the Servlet stack and has exactly one `SessionRepositoryFilter`.
- Place `SessionRepositoryFilter` before `springSecurityFilterChain` and any filter using `HttpSession`.
- Use `FilterRegistrationBean` or an appropriate container mechanism to position custom Servlet filters.
- Use `HttpSecurity.addFilterBefore/After` only for ordering inside the Spring Security chain.
- If a filter needs `Authentication`, place it after the actual authentication filter and distinguish anonymous from authenticated.
- Avoid duplicate filter registration between the container and the security chain.
- Configure `SecurityContextRepository`, session fixation, creation policy, and logout appropriately.
- Verify public requests do not create sessions unintentionally.
- Test login, subsequent requests, logout, old IDs, multiple instances, and async dispatches.

When `SessionRepositoryFilter` runs before the Spring Security chain, security filters and controllers together see a single `HttpSession` managed by Spring Session. Placing custom filters in the right layer—container or security chain—ensures authentication state is restored, session fixation and logout are handled properly, and session data is shared consistently across instances using Redis or JDBC.
