# Filter Ordering Before Spring Security and Session-Consuming Components

In a Spring application running on Servlet, filter ordering determines which components see the request and response first, as well as which HTTP session is used. When integrating Spring Session, `SessionRepositoryFilter` must run before Spring Security and every filter or component that needs to read, create, or modify `HttpSession`. This filter wraps the request/response to route session operations to a shared repository such as Redis or JDBC. If a filter runs before it and calls `getSession()`, that filter may interact with the container's default Servlet session instead of the session managed by Spring Session.

To order filters correctly, you need to distinguish between filter ordering managed by the Servlet container and filter ordering inside Spring Security. `SessionRepositoryFilter` is a container-level filter; `springSecurityFilterChain` is a `DelegatingFilterProxy` connecting the container to Spring Security's `FilterChainProxy`. The security filters inside `FilterChainProxy` then have their own internal order. Understanding these two layers prevents duplicate filter registration or placing a filter in the wrong position.

## 1. Two Layers of Filter Ordering in a Servlet Application

A Servlet container such as Tomcat, Jetty, or Undertow invokes registered filters sequentially according to their mapping/registration order before forwarding the request to the target servlet, typically `DispatcherServlet`. Each filter can perform work before calling `chain.doFilter(request, response)`, and then continue processing the response when the downstream call returns. Therefore, an earlier filter can wrap the request/response so downstream filters observe the enhanced behavior.

In Spring Boot, filters registered with `FilterRegistrationBean` can specify their order via `setOrder(...)`. Lower order values are invoked earlier. In Servlet configuration declared directly in `web.xml`, the mapping order is enforced by the container according to the deployment descriptor. With Spring Security configuration, Boot registers a `DelegatingFilterProxy` for the security filter chain; this proxy sits in the container order alongside other filters.

Inside `DelegatingFilterProxy`, `FilterChainProxy` selects the `SecurityFilterChain` matching the request and executes the security filters in their configured internal order. Methods such as `HttpSecurity.addFilterBefore(...)` and `addFilterAfter(...)` adjust positions within this internal chain. They do not change the position of `SessionRepositoryFilter` or a separately registered container-level servlet filter.

Simplified diagram of a request using Spring Session and Spring Security:

```mermaid
flowchart TD
    A[HTTP request from browser] --> B[Servlet container]
    B --> C[Filters not needing session, if any]
    C --> D[SessionRepositoryFilter]
    D --> E[DelegatingFilterProxy]
    E --> F[FilterChainProxy]
    F --> G[Security filters in internal order]
    G --> H[Custom servlet filter after security, if any]
    H --> I[DispatcherServlet]
    I --> J[Controllers and services]
    J --> K[Response flows back through filters]
```

The position of filters that do not use sessions can vary by purpose, such as a request encoding filter or CORS handling. The mandatory requirement is that every component needing the `HttpSession` managed by Spring Session must run after `SessionRepositoryFilter` in the same processing chain. In many applications, the default configuration already places Spring Session before Spring Security; do not arbitrarily alter that default order.

## 2. Why Must SessionRepositoryFilter Run First?

`SessionRepositoryFilter` is the integration boundary between the Servlet API and Spring Session. It uses the repository to load the session by the session ID in the request, then wraps `HttpServletRequest` and `HttpServletResponse`. Calls such as `getSession()`, `getSession(false)`, session ID operations, and session data commits are routed through Spring Session's mechanism.

This means downstream filters can continue using the familiar Servlet API without needing to know whether the session is stored in Redis or JDBC. For example, Spring Security can store `SecurityContext` in `HttpSession` through `HttpSessionSecurityContextRepository`; the request wrapper provided by Spring Session guarantees that session belongs to the shared repository.

If a filter running before `SessionRepositoryFilter` calls `request.getSession()` or `request.getSession(true)`, it operates on a request not yet wrapped by Spring Session. Depending on the container and request flow, this can create or use a local Servlet session. Common consequences are that session data is not shared across instances, cookies/session IDs become inconsistent, or login state is not restored as expected.

Components that typically need to run after `SessionRepositoryFilter` include:

- The Spring Security filter chain when using `HttpSession`-based authentication, storing `SecurityContext`, request cache, or CSRF tokens in the session.
- Custom filters that read user information, set session attributes, record navigation breadcrumbs, or check session state.
- Servlets, controllers, interceptors, and application components that call `request.getSession()` or accept `HttpSession`.
- Audit or access-control filters that need to read a valid session ID or inspect session attributes.

A filter that only processes request content and does not access the session may sit before Spring Session if there is a valid reason. However, inspect the entire filter chain and libraries called inside that filter; a filter that appears not to use sessions can still trigger session creation through a helper or dependency.

## 3. Position of Spring Session and Spring Security in Spring Boot

Spring Boot together with Spring Session can auto-register `SessionRepositoryFilter` when dependencies and the repository are configured appropriately. `SessionRepositoryFilter` provides the constant `DEFAULT_ORDER` to represent the filter's default position in the Servlet chain. This value is set very early so the filter wraps the request before components that use the session.

Spring Security is introduced into the Servlet chain through a filter proxy with the default name `springSecurityFilterChain`. In a typical Boot configuration, the security filter proxy runs after `SessionRepositoryFilter`. Therefore, `HttpSessionSecurityContextRepository` and security components needing the session see Spring Session's request wrapper.

Do not manually register a second `SessionRepositoryFilter` if Spring Boot has already auto-configured it. Having two filters managing the same request can create two wrapper layers, causing confusion over session IDs and the session save lifecycle. When customization is needed, adjust the supported Spring Session configuration or inspect existing beans/registrations before adding a filter.

The following example illustrates how to register a custom servlet filter that needs to read the session. The filter is placed after Spring Session so `getSession(false)` accesses the repository-backed session, while remaining ahead of Spring Security in the default Boot setup:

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

class SessionPresenceFilter extends OncePerRequestFilter {

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain) throws ServletException, IOException {

        HttpSession session = request.getSession(false);
        request.setAttribute("sessionAlreadyExists", session != null);

        filterChain.doFilter(request, response);
    }
}

@Configuration
class ServletFilterConfiguration {

    @Bean
    FilterRegistrationBean<SessionPresenceFilter> sessionPresenceFilter() {
        FilterRegistrationBean<SessionPresenceFilter> registration =
                new FilterRegistrationBean<>(new SessionPresenceFilter());
        registration.setName("sessionPresenceFilter");
        registration.addUrlPatterns("/*");
        registration.setOrder(SessionRepositoryFilter.DEFAULT_ORDER + 10);
        return registration;
    }
}
```

`getSession(false)` only checks for an existing session and does not create a new one. The example places the filter right after Spring Session's default order so the request is already wrapped before the filter checks. The exact order value must be verified against the security configuration and other filters in the application; keep this filter before Spring Security if it only needs to read the session prior to authentication. If the filter needs an authenticated principal, the right place is usually inside the security chain after the authentication filter, as covered in the next section.

When an application uses multiple `SecurityFilterChain` beans with different matchers, the container order of `DelegatingFilterProxy` is still a single position. `FilterChainProxy` selects the appropriate security chain for the request. Spring Session must precede this proxy so all chains using `HttpSession` see the centrally managed session.

## 4. Choosing the Right Place for Custom Filters

Not every filter should be registered as a standalone servlet filter. Decide placement based on the data the filter needs and when that data becomes available.

| Filter requirement | Appropriate placement | Reason |
| --- | --- | --- |
| Read session or create session attributes | After `SessionRepositoryFilter` at the container level | Request has already been wrapped by Spring Session |
| Read restored or authenticated `Authentication` | Inside the Spring Security chain, after the filter that establishes authentication | Security context is available within the chain scope |
| Enforce authorization rules | Use Spring Security's authorization mechanism or a filter at the appropriate security position | Avoid re-implementing access policies manually |
| Inspect handler/controller metadata | Spring MVC `HandlerInterceptor` or argument resolver | Runs in the MVC context after handler mapping |
| General request/response handling without session | Servlet filter at a position suited to its purpose | Can apply before or after Spring Session depending on dependencies |

If a filter needs the logged-in user, add it to `HttpSecurity` using `addFilterBefore` or `addFilterAfter` relative to the security filter it depends on. General example:

```java
@Bean
SecurityFilterChain applicationSecurity(
        HttpSecurity http,
        AuthenticatedSessionAuditFilter auditFilter) throws Exception {

    http
        .authorizeHttpRequests(authorize -> authorize
            .anyRequest().authenticated()
        )
        .addFilterAfter(auditFilter, AnonymousAuthenticationFilter.class);

    return http.build();
}
```

The example assumes `AuthenticatedSessionAuditFilter` is meant to run after `AnonymousAuthenticationFilter`, when `SecurityContext` has already been populated for the request (either real authentication or anonymous authentication). If the filter only accepts logged-in users, it must still distinguish anonymous tokens and verify appropriate authorities. In Spring Security, filter placement must be chosen deliberately; do not copy a sample position without checking the actual order of the security chain.

A filter added to `HttpSecurity` belongs to the security chain. If that same filter is also auto-registered as a container servlet filter, it may execute twice: once at the container level and once inside `FilterChainProxy`. For a filter declared as a Spring bean, you can disable container registration with `FilterRegistrationBean`:

```java
@Bean
FilterRegistrationBean<AuthenticatedSessionAuditFilter>
disableContainerRegistration(AuthenticatedSessionAuditFilter filter) {
    FilterRegistrationBean<AuthenticatedSessionAuditFilter> registration =
            new FilterRegistrationBean<>(filter);
    registration.setEnabled(false);
    return registration;
}
```

Then the filter runs only at the position declared in `HttpSecurity`. Check your configuration to avoid unintentionally declaring a filter simultaneously via `@Component`, `FilterRegistrationBean`, `web.xml`, and the security chain.

## 5. Registering Filters via Different Mechanisms

In Spring Boot, `FilterRegistrationBean` is the explicit way to declare URL patterns, dispatcher types, filter name, and container order. If a filter is declared as a `Filter` bean, Boot may auto-register it with the Servlet container. When you need to control ordering, use `FilterRegistrationBean` to state the configuration explicitly and avoid duplicate registration.

Example configuring basic properties:

```java
@Bean
FilterRegistrationBean<RequestAuditFilter> requestAuditFilter() {
    FilterRegistrationBean<RequestAuditFilter> registration =
            new FilterRegistrationBean<>(new RequestAuditFilter());
    registration.setName("requestAuditFilter");
    registration.addUrlPatterns("/api/*");
    registration.setOrder(100);
    registration.setAsyncSupported(true);
    return registration;
}
```

The value `100` is just an example. Order must be chosen after reviewing all filter registrations, especially `SessionRepositoryFilter` and `springSecurityFilterChain`. Lower order values run first; therefore, do not pick numbers by guesswork or assume higher numbers mean higher priority.

In a Servlet application configured with `web.xml`, filters and filter mappings are declared in order. If both container configuration and Spring Boot configuration exist, check the combined order the container receives. Do not rely on the declaration order of `@Bean` methods to infer filter execution order; ordering must be expressed through the container registration mechanism.

`@Order` can affect some bean-sorting mechanisms, but for servlet filters, what matters is the actual container registration order. `FilterRegistrationBean#setOrder` expresses intent more clearly in Boot configuration. For filters inside Spring Security, use `HttpSecurity` APIs instead of trying to control internal position via servlet container order.

## 6. Dispatcher Types, Async Requests, and Filter Lifecycle

A servlet filter can be invoked for multiple dispatch types: `REQUEST`, `ASYNC`, `ERROR`, `FORWARD`, or `INCLUDE`. A request starting in `REQUEST` may be dispatched again during asynchronous processing or when forwarded to an error page. Filter registration determines which dispatcher types apply.

`OncePerRequestFilter` helps a custom filter avoid repeated execution within a request dispatch according to that class's rules. However, "once" does not mean the filter is guaranteed to run strictly once across every dispatch type. Methods like `shouldNotFilterAsyncDispatch()` and `shouldNotFilterErrorDispatch()` allow defining how async/error dispatches are handled; choose based on actual requirements.

With Spring Session, ensure that dispatches needing session access pass through the proper request-wrapping mechanism. Do not keep a reference to an `HttpSession` or mutable session attribute and use it arbitrarily after the request has finished. With async processing, determine when completion and session updates happen; do not assume the response is committed or the session is saved just because a controller returns a publisher.

If a filter unnecessarily creates a session on every dispatch or every request, the number of anonymous sessions can grow rapidly. Use `getSession(false)` when you only need to inspect, and call `getSession()` only when you genuinely need to store state. In particular, audit, metrics, or logging filters usually do not need to create new sessions.

## 7. Errors Caused by Incorrect Filter Ordering

**Sessions are not shared across instances.** Look for a filter or library running before `SessionRepositoryFilter` and calling `getSession()`. Check whether the security proxy is placed after Spring Session. If a component creates a container session before the request is wrapped, data may not be saved to the shared repository as intended.

**Login succeeds, but the next request has no `SecurityContext`.** Confirm that `SessionRepositoryFilter` runs before `springSecurityFilterChain`, the session cookie is sent back, and the security context repository uses the right `HttpSession`. If there is a custom authentication filter, verify it runs at the right position in the security chain and the context is saved per Spring Security configuration.

**A filter runs twice.** Check whether the filter is both registered by Boot as a servlet filter and added to `HttpSecurity`, or declared via multiple mechanisms. Choose one execution point and disable the redundant registration.

**Session ID changes unexpectedly.** Inspect which filter calls `getSession()`, `changeSessionId()`, or invalidates the session; verify whether that filter receives Spring Session's request wrapper. Do not manually modify session cookies in another filter unless synchronized with the `HttpSessionIdResolver` or `CookieSerializer` in use.

**Excessive anonymous sessions are created.** Search for `getSession()` calls in filters mapped to all URLs, including metrics, audit, locale, or CSRF filters. Use `getSession(false)` if only checking, and restrict URL mappings if the filter does not need to run application-wide.

**Filter works on normal requests but fails on async/error dispatches.** Check dispatcher types in the registration, async support, `OncePerRequestFilter` logic, and how the request wrapper is preserved across dispatches. Test async and error flows separately instead of assuming from synchronous request results.

## 8. Testing and Verifying Execution Order

Testing filter order must prove that downstream components see the session managed by Spring Session. You can attach a request attribute in a probe filter, inspect cookies/session IDs, and observe the repository in an integration test.

Scenarios worth testing:

| Scenario | What to verify |
| --- | --- |
| Request without a session cookie | Filter after Spring Session sees no session when using `getSession(false)` |
| Request creating a session | Session is saved in the repository and cookie is returned per configuration |
| Subsequent request with cookie | Custom filter and Spring Security read the same saved session |
| Form login | Security context persists on the next request and session fixation is handled per configuration |
| Request to another instance | Session is restored from shared Redis/JDBC |
| Filter added to the security chain | Filter runs only once at the expected internal position |
| Async or error dispatch | Filter and session wrapper behave properly according to dispatcher type |

An integration test with `@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)` or an embedded Servlet container environment verifies actual registration order better than a unit test of the filter. `MockMvc` is useful for testing MVC and security behavior, but a mock setup may not fully reproduce production container registration order. When verifying Redis/JDBC, use a real repository in the test environment and inspect the session from another request or another instance.

For runtime observability, enable appropriate startup logging for Spring Boot, Spring Security, and Spring Session; check the list of registered filters and their order in startup logs or container configuration. You can temporarily log the filter name and dispatcher type at the beginning of a filter, but never log raw session IDs, cookies, or authentication data. After investigation, remove overly verbose diagnostic logs or convert them into safe metrics.

## 9. Recommended Configuration Workflow

1. Identify that the application uses the Servlet stack and which Spring Session repository it uses; confirm `SessionRepositoryFilter` is actually registered.
2. Keep `SessionRepositoryFilter` before `springSecurityFilterChain` and every filter that may call `getSession()`.
3. List custom filters, security libraries, audit components, request caches, and anything that can create or read sessions.
4. For filters that only need the session, register them at the container level after Spring Session with appropriate URL patterns and dispatcher types.
5. For filters needing authentication, add them at the right position inside `HttpSecurity`; disable container registration for the same filter if Boot also detects it as a servlet filter.
6. Verify there are no duplicate filter registrations and no unintended session creation.
7. Test login, follow-up requests, logout, session IDs, async/error dispatches, and requests across different instances.

Proper filter ordering guarantees that every component in the Servlet application sees the same `HttpSession` managed by Spring Session. When `SessionRepositoryFilter` runs before Spring Security and session-using components, `SecurityContext`, business data in the session, and revocation operations can be stored in the shared repository, enabling instances to process requests consistently.
