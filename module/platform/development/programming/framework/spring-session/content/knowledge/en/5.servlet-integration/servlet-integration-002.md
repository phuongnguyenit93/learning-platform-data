# The `springSessionRepositoryFilter` Bean and Registering It in the Filter Chain

In a Spring application running on a Servlet container, Spring Session replaces how `HttpSession` is created and stored by placing a Servlet filter in front of the request-processing components. This filter has the important default bean name **`springSessionRepositoryFilter`** and has the type `SessionRepositoryFilter`. It uses a `SessionRepository` to find, create, update, and delete sessions in a data store such as Redis or JDBC.

When the filter is properly registered in the Servlet filter chain, controllers and Servlet components continue using familiar APIs such as `HttpServletRequest.getSession()`. Spring Session provides a request wrapper so those calls work with the session in the shared repository. As a result, multiple application instances can read the same session when they share a data store and compatible configuration.

This topic belongs to Servlet integration in `SPRING_SESSION`: managing Spring application sessions independently of a single server using a shared data store. You need to understand clearly where the filter bean is created, how the Servlet container finds it, and how filter ordering affects behavior, especially when the application uses Spring Security.

## 1. Role of `SessionRepositoryFilter`

The Servlet container receives a request and invokes the registered filters sequentially before forwarding the request to a Servlet, typically Spring MVC's `DispatcherServlet`. Each filter can inspect or wrap the request/response and then pass control along via `chain.doFilter`.

`SessionRepositoryFilter` is the integration point between the Servlet API and Spring Session. Fundamentally, the filter performs the following tasks:

1. Reads the session identifier from the request through `HttpSessionIdResolver`.
2. Looks up the corresponding session using `SessionRepository`.
3. Wraps the request so calls to `getSession()`, `getSession(boolean)`, and related session operations work with the session managed by Spring Session.
4. Passes the wrapped request and response to subsequent filters and the Servlet.
5. When the request finishes, saves session changes according to the repository's mechanism and handles issuing the session ID via the response if needed.

Simplified processing diagram:

```mermaid
flowchart TD
    A[Browser sends request and session cookie] --> B[Servlet container]
    B --> C[SessionRepositoryFilter]
    C --> D[Read session ID via HttpSessionIdResolver]
    D --> E[SessionRepository: find or create session]
    E --> F[Request wrapper provides HttpSession]
    F --> G[Downstream filters, e.g., Spring Security]
    G --> H[DispatcherServlet and controllers]
    H --> I[Response flows back through filter chain]
    I --> J[Save session changes and write cookie if needed]
    J --> K[Browser]
```

This filter is not a controller, a `HandlerInterceptor`, or a service bean that the application manually calls in each endpoint. The Servlet container invokes the filter according to its registered mapping. Thanks to the request wrapper, business code continues to use `HttpSession` without needing to know whether the session is stored in container memory or in Redis/JDBC.

## 2. The Bean Must Be Named `springSessionRepositoryFilter`

Spring Session creates a `SessionRepositoryFilter` bean to connect `SessionRepository` with the Servlet API. The default bean name is `springSessionRepositoryFilter`. This name matters when the Servlet container uses `DelegatingFilterProxy`: the proxy needs to look up the exact bean in the Spring `WebApplicationContext`.

When using built-in support configurations such as `@EnableRedisHttpSession` or `@EnableJdbcHttpSession`, Spring Session registers the necessary repository and filter components. Example with Redis:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration
@EnableRedisHttpSession
public class HttpSessionConfiguration {
    // The application provides a RedisConnectionFactory according to deployment configuration.
}
```

With JDBC, the application can use `@EnableJdbcHttpSession` when a `DataSource` and the appropriate Spring Session JDBC dependency are present. Both configurations above are for Servlet sessions. Choose a repository configuration suited to your application architecture and library version.

`@EnableRedisHttpSession` is not a directive for controllers to create sessions manually. This annotation enables Spring Session configuration; the filter is registered in the Servlet chain so requests pass through the repository-backed session mechanism.

### 2.1. Declaring the Filter Manually When a Custom Repository Is Needed

If an application builds its own `SessionRepository`, it can declare `SessionRepositoryFilter` with the exact bean name. The example below uses `MapSession` to illustrate the generic type:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.MapSession;
import org.springframework.session.SessionRepository;
import org.springframework.session.web.http.SessionRepositoryFilter;

@Configuration
public class CustomSessionConfiguration {

    @Bean(name = "springSessionRepositoryFilter")
    public SessionRepositoryFilter<MapSession> springSessionRepositoryFilter(
            SessionRepository<MapSession> sessionRepository) {
        return new SessionRepositoryFilter<>(sessionRepository);
    }
}
```

This is only an example of creating a filter from a repository. `MapSession` with an in-memory repository does not share state across multiple instances and is not suitable as a distributed session store in production. When using Redis/JDBC, prefer the corresponding Spring Session configuration rather than creating an additional manual filter alongside the one provided by the annotation.

If you assign a different bean name, you must configure `DelegatingFilterProxy` to point to that exact name. However, using the default name `springSessionRepositoryFilter` preserves compatibility with standard integration patterns and makes operations simpler.

## 3. Registering the Filter in Spring Boot

In a Spring Boot application using the Servlet stack and Spring Session, the filter bean is detected by Boot and registered with the Servlet container. When configuring the repository with `@EnableRedisHttpSession` or the appropriate auto-configuration mechanism, you normally do not need to manually add `DelegatingFilterProxy` in `web.xml`.

Minimal Redis configuration example:

```java
@Configuration
@EnableRedisHttpSession
public class SessionConfiguration {
}
```

The application still needs to provide a `RedisConnectionFactory`, which is typically auto-configured by Spring Boot when the appropriate starter and Redis connection properties are present. At startup, Spring Session creates the filter bean; Spring Boot registers the filter bean with the Servlet container.

For a Boot application, verify the following points:

- The Spring Session dependency matching the chosen store is present, such as Spring Session Data Redis or Spring Session JDBC.
- The application is running on the Servlet stack if you intend to use `SessionRepositoryFilter`.
- The `springSessionRepositoryFilter` bean is created exactly once.
- No duplicate `DelegatingFilterProxy` is registered via `web.xml`, `WebApplicationInitializer`, or `FilterRegistrationBean` if Boot already handles registration.
- If you customize the filter order, verify the actual order in the Servlet container, especially its position relative to Spring Security.

Do not confuse this Servlet configuration with WebFlux. WebFlux applications use `WebSession` and `WebSessionManager`; they do not register `SessionRepositoryFilter` in a Servlet filter chain.

## 4. Registering via `web.xml` in Traditional Servlet Applications

For applications not using Spring Boot or not relying on Boot's automatic filter registration, you can use `DelegatingFilterProxy` in `web.xml`. The proxy uses the filter name as the target bean name in the Spring context.

```xml
<filter>
    <filter-name>springSessionRepositoryFilter</filter-name>
    <filter-class>org.springframework.web.filter.DelegatingFilterProxy</filter-class>
</filter>

<filter-mapping>
    <filter-name>springSessionRepositoryFilter</filter-name>
    <url-pattern>/*</url-pattern>
</filter-mapping>
```

In this example:

- `filter-name` is `springSessionRepositoryFilter`, matching the Spring Session bean name.
- `DelegatingFilterProxy` is the filter instantiated and managed by the Servlet container at the Servlet layer.
- The proxy looks up the target bean in `WebApplicationContext` and delegates request handling to that filter.
- The `/*` mapping ensures the filter applies to requests in the application. You can narrow the mapping if your architecture requires it, but you must ensure every endpoint that needs sessions passes through the filter.

If Spring Security is used, the mapping of `springSessionRepositoryFilter` must precede the mapping of `springSecurityFilterChain` in the filter chain. The Servlet container constructs the chain based on registration/mapping order, so its position in `web.xml` must be verified.

`DelegatingFilterProxy` must be able to see the bean in the Spring context. By default, the proxy looks up the root `WebApplicationContext` attached to the Servlet context. Therefore, the configuration creating `SessionRepositoryFilter` should be loaded into the root context, or the proxy must be explicitly configured to look up the appropriate context. Placing the bean only in the `DispatcherServlet` child context can prevent the proxy from finding the bean.

Traditional applications also need to initialize the root context, for example using `ContextLoaderListener`, and load the configuration class annotated with `@EnableRedisHttpSession` or `@EnableJdbcHttpSession` into that context. The root context configuration and listener/filter declaration order must match the application's deployment setup.

## 5. Registering via Java Servlet Initializer

When an application uses Java-based Servlet initialization, Spring Session provides `AbstractHttpSessionApplicationInitializer` to register a `DelegatingFilterProxy` pointing to the `springSessionRepositoryFilter` bean.

```java
import org.springframework.session.web.context.AbstractHttpSessionApplicationInitializer;

public class SessionInitializer extends AbstractHttpSessionApplicationInitializer {
}
```

This initializer is the integration approach for Servlet applications that do not rely on Spring Boot auto-registration. The Spring configuration that creates the repository and filter bean must still be loaded into the root `WebApplicationContext` by the application's context initialization mechanism. For example, if the application uses `AbstractAnnotationConfigDispatcherServletInitializer`, declare the session configuration in the existing initializer's root config classes.

Do not create multiple initializers that register the filter at the same time. If you already extend or configure `AbstractHttpSessionApplicationInitializer`, do not add another manual `DelegatingFilterProxy` for the same bean via `web.xml` or a second initializer.

## 6. Filter Order and Spring Security Integration

Ordering is one of the easiest parts to misconfigure. Spring Security often reads or creates an `HttpSession` to store `SecurityContext`, save the original request before login, or maintain security attributes. If Spring Security runs before `SessionRepositoryFilter`, it may receive the Servlet container's native `HttpSession`. In that case, part of the state is stored in the container's internal session while the application expects a repository-backed shared session.

Therefore, `springSessionRepositoryFilter` must run before every filter that needs to use `HttpSession`, especially `springSecurityFilterChain`.

```mermaid
flowchart LR
    A[Request] --> B[Spring Session filter]
    B --> C[Spring Security filter chain]
    C --> D[Other application filters]
    D --> E[DispatcherServlet]
    E --> F[Response]
```

With `web.xml`, place the Spring Session filter mapping before the Spring Security filter mapping. With Spring Boot, Spring Session has a default registration order designed to run the filter early. If the application customizes `FilterRegistrationBean` or filter ordering, follow the mechanism and order recommended by the documentation for the Spring Session and Boot versions in use, and then verify the actual filter chain.

Do not arbitrarily assign random order numbers or register the filter twice to "guarantee it runs first." Running a filter twice can cause unpredictable behavior, especially when the request/response are already wrapped and the session is saved within a single pass.

## 7. What Happens When the Filter Processes a Request?

### 7.1. Reading the Session ID

Spring Session uses `HttpSessionIdResolver` to determine how to extract the session ID from the request. The common approach is a cookie; applications can also configure a header strategy for certain API integrations.

`HttpSessionIdResolver` is responsible for parsing the session ID from the request and writing/removing the session ID in the response. It is not a repository and does not hold session attributes. The repository stores session data on the server side; the resolver decides how the browser sends the identifier back.

### 7.2. Wrapping the Request and Providing `HttpSession`

The filter wraps the request so calls to `request.getSession()` are routed through Spring Session. When a request carries a valid session ID, the filter asks the repository to find the session. If an endpoint requires creating a session and no valid session exists, a new session can be created.

Controllers and services use `HttpSession` as usual:

```java
@RestController
public class ProfilePreferenceController {

    @PostMapping("/profile/time-zone")
    public void saveTimeZone(
            @RequestParam String timeZone,
            HttpServletRequest request) {
        HttpSession session = request.getSession(true);
        session.setAttribute("app.profile.time-zone", timeZone);
    }
}
```

This code does not call the repository directly. `SessionRepositoryFilter` has replaced how `HttpSession` is provided to the request. Consequently, the attribute is stored through the session managed by Spring Session.

### 7.3. Saving the Session and Writing the Session ID to the Response

When request processing completes, the filter coordinates saving session state through the repository. If a session ID needs to be created or changed, the resolver writes the corresponding information to the response, typically as `Set-Cookie` when using the cookie resolver.

Saving the session and issuing the cookie must happen within the response lifecycle. Therefore, other filters should not write their own session cookies by a custom convention or modify the response in a way that strips the `Set-Cookie` header generated by Spring Session. If the application has compression, caching, or other response-wrapping filters, verify that they preserve cookie headers.

## 8. Customizing the Resolver and Session Cookie

In a Servlet deployment, the session ID is sensitive information. Cookie configuration must fit the deployment environment and security policy. Spring Session supports configuring `HttpSessionIdResolver`; for cookies, `CookieHttpSessionIdResolver` lets you customize cookie attributes.

Example cookie resolver configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieHttpSessionIdResolver;
import org.springframework.session.web.http.DefaultCookieSerializer;
import org.springframework.session.web.http.HttpSessionIdResolver;

@Configuration
public class SessionCookieConfiguration {

    @Bean
    public HttpSessionIdResolver httpSessionIdResolver() {
        CookieHttpSessionIdResolver resolver =
                new CookieHttpSessionIdResolver();
        DefaultCookieSerializer serializer = new DefaultCookieSerializer();
        serializer.setCookieName("APPSESSION");
        serializer.setCookiePath("/");
        serializer.setUseHttpOnlyCookie(true);
        serializer.setUseSecureCookie(true);
        serializer.setSameSite("Lax");
        resolver.setCookieSerializer(serializer);
        return resolver;
    }
}
```

The example sets `Secure` to `true`, which is appropriate when the application is accessed only over HTTPS. If you have a local HTTP development environment, configure it per environment so browsers do not reject the cookie. Check the API of the Spring Session version you use because serializer options may vary across versions. Choose `SameSite` based on your login flows, SSO, and cross-site navigation. Do not put session data inside the cookie when using a server-side repository; the cookie only needs to carry the identifier.

If using a header resolver, evaluate the risk of exposing session IDs through logs, proxy history, tracing, and caches. Cookies are generally convenient for browsers; headers may suit certain API clients, but must be managed like credentials.

## 9. Mapping Scope and Dispatcher Types

The filter can only intercept requests mapped to it by the Servlet container. A `/*` mapping is a common choice because sessions may be needed across many paths: login pages, APIs, content pages, and logout endpoints.

When changing mappings, verify that:

- All URLs requiring sessions pass through the filter.
- Forwarded or included requests behave properly with the registered dispatcher types.
- The application's async and error dispatches do not lose state or skip necessary logic.
- The filter is not registered multiple times across container descriptors, initializers, and Boot.

The Servlet API allows filters to be mapped by URL pattern and dispatcher types such as `REQUEST`, `ASYNC`, `ERROR`, `FORWARD`, or `INCLUDE`. Choose dispatcher types based on how your application handles requests and the guidance for your Spring Session version; do not blindly enable every type. For async flows, verify how the filter and request wrapper are maintained across subsequent dispatches.

## 10. Common Configuration Mistakes

| Symptom | Possible cause | How to check |
|---|---|---|
| `DelegatingFilterProxy` cannot find the bean | Wrong bean name or bean resides in a context not searched by the proxy | Check the `springSessionRepositoryFilter` name and root `WebApplicationContext` |
| Controller still sees the container's local session | Spring Session filter did not run or ran after a filter that already created a session | Check filter mapping and chain order |
| Spring Security does not use the shared session | `springSecurityFilterChain` runs before Spring Session | Place the Spring Session filter before Spring Security |
| Session is not saved after the response | Repository error, filter not invoked, abnormal response commit, or misconfiguration | Check logs, repository, filter mapping, and response wrappers |
| Browser does not retain the session | Cookie dropped, unsuitable path/domain/SameSite/Secure, or response header overwritten | Inspect `Set-Cookie`, request cookies, and resolver configuration |
| Filter runs twice | Duplicate registration via Boot and manual Servlet configuration | Keep only one registration mechanism |
| Some endpoints have sessions while others do not | URL pattern or dispatcher mapping does not cover all requests | Check mappings and actual request paths |
| Filter bean is created but never invoked | Spring bean declared without registering it in the Servlet container in a non-Boot app | Register `DelegatingFilterProxy` or use an appropriate initializer |

## 11. Testing Filter Registration

Unit tests for controllers can verify that the application calls `HttpSession.setAttribute`, but they do not prove that the Servlet container has registered `SessionRepositoryFilter`. Application-level integration tests are needed to verify the filter chain and repository.

Useful checks:

1. Start the application in a Servlet test environment with the Spring Session configuration and corresponding repository.
2. Send a request that creates a session; verify the response contains the cookie or session ID per the configured resolver.
3. Send a follow-up request with that cookie; verify the controller reads the saved attribute.
4. Verify the attribute was written to the repository rather than the container's unshared internal session.
5. If using Spring Security, test login, authenticated requests, and logout to confirm `SecurityContext` flows through the Spring Session-managed session.
6. In a multi-instance setup, create a session through instance A and send the same cookie to instance B; verify B reads the state.
7. Check the cookie on logout or invalidation to ensure the resolver clears the client-side session ID per the configured policy.

`MockHttpSession` is helpful for testing Servlet logic, but by itself it does not verify filter registration or repository integration. Use `MockMvc` with full filter configuration or run the application in an embedded Servlet container to test the real request path. For Redis/JDBC, integration tests using the corresponding datastore are needed.

## 12. Deployment Checklist

Before releasing a Spring Session configuration for a Servlet application, verify:

- The appropriate `SessionRepository` is configured and can connect to the data store.
- There is exactly one `springSessionRepositoryFilter` bean.
- The filter is registered with the Servlet container using the proper mechanism: Boot auto-registration, `DelegatingFilterProxy` in `web.xml`, or a Java initializer.
- The filter bean can be found by the proxy in the right `WebApplicationContext`.
- The filter runs before Spring Security and every other filter that needs `HttpSession`.
- URL patterns and dispatcher types cover the requests that require sessions.
- The cookie/resolver has appropriate name, path, domain, `Secure`, `HttpOnly`, and `SameSite` settings.
- There are no duplicate registration mechanisms.
- Tests have verified cookies, session read/write, logout, and access across multiple instances.

`springSessionRepositoryFilter` is the bridge enabling the Servlet container to use sessions managed by Spring Session. When the bean is created properly, the proxy points to the right context, and the filter is placed in the right position in the chain, Servlet components such as Spring MVC and Spring Security can continue using `HttpSession` while session state is stored in a shared repository such as Redis or JDBC. This forms the foundation for running Spring applications reliably across multiple instances without depending on a single server's local session.
