# DelegatingFilterProxy and Applications Without Spring Boot

In a Spring MVC application running on a Servlet container without Spring Boot, Spring Session can still replace the container's default session and store sessions in Redis or JDBC. The part that requires manual configuration is connecting Spring Session's filter to the filter lifecycle managed by the Servlet container. `DelegatingFilterProxy` acts as that bridge: the container invokes the proxy, and the proxy forwards requests to the Spring-managed filter bean in `WebApplicationContext`.

Understanding this mechanism properly helps the application share the same session across multiple instances, preserve the `HttpSession` API in controllers, and ensure Spring Security sees the loaded session. The core steps are declaring the repository in the Spring context, registering `DelegatingFilterProxy` with the Servlet container, placing the filter at the right position in the filter chain, and verifying the configuration in an actual deployment environment.

## 1. Why Is `DelegatingFilterProxy` Needed?

A Servlet container only knows about objects implementing `jakarta.servlet.Filter` registered in the web application. Meanwhile, Spring Session creates its filter as a Spring bean with the standard name `springSessionRepositoryFilter`. This bean requires Spring components such as `SessionRepository`, Redis/JDBC configuration, and other dependencies. Instantiating the filter directly in `web.xml` does not provide Spring's dependency injection and lifecycle management.

`DelegatingFilterProxy` is a real Servlet filter instantiated by the container. When receiving a request, it looks up a Spring bean compatible with `Filter` and delegates the `doFilter` call to that bean. In this way, the Servlet container manages the proxy while Spring manages the target filter.

```mermaid
flowchart TD
    C[Servlet container] -->|Calls doFilter| P[DelegatingFilterProxy]
    P -->|Looks up bean by targetBeanName| W[Root WebApplicationContext]
    W -->|springSessionRepositoryFilter| F[SessionRepositoryFilter]
    F --> R[SessionRepository]
    R --> D[(Redis or JDBC)]
    F --> H[Wrapped HttpServletRequest / HttpSession]
    H --> S[Spring Security and application]
```

Each component has a distinct role:

- **Servlet container** registers and invokes `DelegatingFilterProxy` according to URL patterns and dispatcher types.
- **`DelegatingFilterProxy`** finds the filter bean in the Spring context and delegates the request to that filter.
- **`SessionRepositoryFilter`** reads the session ID, loads the session, wraps the Servlet request/response, and saves changes back to the repository.
- **`SessionRepository`** creates, finds, saves, and deletes sessions in Redis, JDBC, or another supported store.

`DelegatingFilterProxy` is neither a repository nor does it store sessions itself. It solely connects the Servlet filter lifecycle to the filter bean in Spring.

## 2. Filter Name and Target Bean Name Must Match

When Spring Session is enabled via Servlet configuration such as `@EnableRedisHttpSession` or `@EnableJdbcHttpSession`, Spring Session infrastructure registers a filter bean with the default name `springSessionRepositoryFilter`. This is the bean that `DelegatingFilterProxy` must locate.

`DelegatingFilterProxy` can obtain the target bean name from the `targetBeanName` init parameter. If this parameter is not configured, the proxy typically uses the filter name registered in the Servlet container as the target bean name. Therefore, the most readable configuration uses the same name `springSessionRepositoryFilter` in both places.

| Component | Required value |
|---|---|
| Filter name in the Servlet container | `springSessionRepositoryFilter` |
| Proxy's `targetBeanName` | `springSessionRepositoryFilter` |
| Spring Session bean name | `springSessionRepositoryFilter` |
| Common URL pattern | `/*` |

If the application deliberately uses a different name, `targetBeanName` must be set to point accurately to the filter bean. A proxy that registers successfully but cannot find its target bean will fail at initialization or on the first request, depending on when the proxy resolves its delegate.

## 3. Placing Session Configuration in the Root `WebApplicationContext`

Traditional Spring MVC applications typically have two context tiers:

- **Root `WebApplicationContext`** created by `ContextLoaderListener`, containing shared beans such as services, repositories, security configuration, and session infrastructure.
- **`DispatcherServlet` context** is a child context, typically containing controllers, handler mappings, view resolvers, and web MVC configuration.

By default, `DelegatingFilterProxy` searches the root web application context via the standard Servlet context attribute. Therefore, the configuration creating the `springSessionRepositoryFilter` bean should be placed in the root context. If Spring Session configuration is declared only in the `DispatcherServlet` child context, a proxy searching the root context may fail to find the bean.

Example of Redis configuration independent of Spring Boot:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration
@EnableRedisHttpSession(maxInactiveIntervalInSeconds = 1800)
public class SessionConfiguration {
    // RedisConnectionFactory must be declared in the root context.
    // You can configure Lettuce/Jedis and connection details here
    // or import a separate Redis infrastructure configuration class.
}
```

If choosing JDBC, use the corresponding configuration and provide a `DataSource` in the root context:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.jdbc.config.annotation.web.http.EnableJdbcHttpSession;

@Configuration
@EnableJdbcHttpSession(maxInactiveIntervalInSeconds = 1800)
public class JdbcSessionConfiguration {
    // DataSource and the Spring Session schema must be available in the root context.
}
```

The two examples above are alternatives; an application typically chooses one primary session repository. `@EnableRedisHttpSession` requires a `RedisConnectionFactory`, while `@EnableJdbcHttpSession` requires a `DataSource` and a schema compatible with your Spring Session version. The corresponding Spring Session, Spring Data dependencies, and datastore driver/client must be on the classpath.

Keeping `SessionConfiguration` in the root context also ensures the filter and Spring Security use the same repository. There is no need to place session configuration inside individual controllers or call Redis/JDBC directly from request-handling code.

## 4. Registering the Proxy via `web.xml`

For a WAR application using `web.xml`, you need to declare the root context, `ContextLoaderListener`, the filter proxy, and the filter mapping. The example below uses Java config for the root context:

```xml
<web-app>
    <context-param>
        <param-name>contextClass</param-name>
        <param-value>
            org.springframework.web.context.support.AnnotationConfigWebApplicationContext
        </param-value>
    </context-param>

    <context-param>
        <param-name>contextConfigLocation</param-name>
        <param-value>
            com.example.config.RootConfiguration,
            com.example.config.SessionConfiguration,
            com.example.config.SecurityConfiguration
        </param-value>
    </context-param>

    <listener>
        <listener-class>
            org.springframework.web.context.ContextLoaderListener
        </listener-class>
    </listener>

    <filter>
        <filter-name>springSessionRepositoryFilter</filter-name>
        <filter-class>
            org.springframework.web.filter.DelegatingFilterProxy
        </filter-class>
        <init-param>
            <param-name>targetBeanName</param-name>
            <param-value>springSessionRepositoryFilter</param-value>
        </init-param>
    </filter>

    <filter-mapping>
        <filter-name>springSessionRepositoryFilter</filter-name>
        <url-pattern>/*</url-pattern>
    </filter-mapping>

    <!-- Other filters, e.g. springSecurityFilterChain, are mapped after the session filter. -->
</web-app>
```

In the example, `targetBeanName` is declared explicitly so readers clearly see which bean the proxy points to. When the filter name and bean name are identical, this init-param can be omitted. `contextConfigLocation` must point to valid configuration classes in the application; if using an XML context instead of Java config, declare `XmlWebApplicationContext` and the corresponding XML configuration files.

The order of `<filter-mapping>` elements is critical. The mapping for `springSessionRepositoryFilter` needs to appear before the mapping for `springSecurityFilterChain` and before other filters that read or create sessions. Bean declaration order in Spring does not determine the filter order invoked by the Servlet container; mapping order is what must be checked.

If you want to configure `contextAttribute` on `DelegatingFilterProxy`, that parameter must point to the attribute holding the intended `WebApplicationContext`. By default, the proxy looks up the root context. Prefer keeping session infrastructure in the root context instead of pointing the filter to a child context merely to work around a misconfigured context tier.

## 5. Registering the Proxy via Java Servlet Initializer

Applications without `web.xml` can use `WebApplicationInitializer` or a subclass of `AbstractAnnotationConfigDispatcherServletInitializer`. This registers the Servlet application with Java config, still without requiring Spring Boot.

Example using `AbstractAnnotationConfigDispatcherServletInitializer`:

```java
import jakarta.servlet.Filter;
import org.springframework.web.filter.DelegatingFilterProxy;
import org.springframework.web.servlet.support.AbstractAnnotationConfigDispatcherServletInitializer;

public class ApplicationInitializer
        extends AbstractAnnotationConfigDispatcherServletInitializer {

    @Override
    protected Class<?>[] getRootConfigClasses() {
        return new Class<?>[] {
            RootConfiguration.class,
            SessionConfiguration.class,
            SecurityConfiguration.class
        };
    }

    @Override
    protected Class<?>[] getServletConfigClasses() {
        return new Class<?>[] { WebMvcConfiguration.class };
    }

    @Override
    protected String[] getServletMappings() {
        return new String[] { "/" };
    }

    @Override
    protected Filter[] getServletFilters() {
        return new Filter[] {
            new DelegatingFilterProxy("springSessionRepositoryFilter")
        };
    }
}
```

The initializer creates the root context from `getRootConfigClasses()` and the child MVC context from `getServletConfigClasses()`. Session configuration lives in the root context, while `getServletFilters()` provides the proxy for Spring to register with the Servlet container. This replaces `web.xml` declarations; do not register the same proxy via both mechanisms.

If Spring Security is registered through a separate initializer, check the actual registration order between the session proxy and `springSecurityFilterChain`. When managing both filters in the same registration mechanism, place the session proxy before the security proxy. When using a separate security initializer, use the application's appropriate extension point/registration order and verify via integration tests or filter startup logs. Do not assume bean order in the context automatically dictates filter order.

## 6. Controlling Delegate Lifecycle and Context Lookup

`DelegatingFilterProxy` exposes several important properties:

- **`targetBeanName`** specifies the Spring bean name to invoke. Should be configured explicitly when the container filter name differs from the bean name.
- **`contextAttribute`** specifies the Servlet context attribute containing the `WebApplicationContext` to look up. By default, the proxy uses the root web application context.
- **`targetFilterLifecycle`** determines whether to forward the Servlet container's `init` and `destroy` lifecycle calls to the target filter.

By default, `targetFilterLifecycle` is `false`: Spring manages the target bean's lifecycle, while the Servlet container manages the proxy. This is usually the right choice because the target filter is a Spring bean and can use dependency injection, `InitializingBean`, `DisposableBean`, or Spring lifecycle callbacks. Only enable container management of the delegate lifecycle when there is a specific reason and you understand the impact; avoid letting both Spring and the container manage the same object's lifecycle inconsistently.

In `web.xml`, properties can be passed via init-params. For example, when pointing to a bean with a custom name:

```xml
<filter>
    <filter-name>sessionProxy</filter-name>
    <filter-class>org.springframework.web.filter.DelegatingFilterProxy</filter-class>
    <init-param>
        <param-name>targetBeanName</param-name>
        <param-value>springSessionRepositoryFilter</param-value>
    </init-param>
</filter>
```

Here the container filter name is `sessionProxy`, while the target bean remains `springSessionRepositoryFilter`. This is valid, though configuration and operational logs should stay consistent; if there is no need to rename, using the same name on both sides reduces confusion.

## 7. Filter Order and Spring Security Integration

Spring Session needs to run before any filter that reads or creates an `HttpSession`. The most important case is Spring Security: the security filter loads `SecurityContext` and may store authentication state in the session. If `springSecurityFilterChain` runs before `springSessionRepositoryFilter`, Security may see the container's default session instead of the session managed by Spring Session.

With `web.xml`, place mappings in this order:

1. `springSessionRepositoryFilter`.
2. `springSecurityFilterChain`.
3. Other application filters as needed.

Not every filter needs access to the session. Only add necessary filters and order them according to their actual responsibilities. When there are filters handling encoding, CORS, logging, or tracing, consider whether they read the request body, response, or session to choose the right position.

Besides ordering, URL patterns must cover endpoints requiring sessions. A `/*` mapping is commonly used so the session filter processes the application's web requests. If the application has multiple servlets or resources served under separate mappings, verify every path leading to a servlet that uses sessions.

For async requests or dispatcher types such as `ASYNC`, `ERROR`, and `FORWARD`, the mapping configuration and async support across the entire filter chain must match how the application actually dispatches requests. Do not enable async on a single filter in isolation if other filters in the chain do not support it. Verify exact behavior for your deployed Spring Session version and Servlet container.

## 8. Cookie and Repository Configuration in Traditional Applications

Using `DelegatingFilterProxy` does not change how Spring Session manages cookies or repositories. For browser clients, you can configure `HttpSessionIdResolver` and `CookieSerializer` in the root context to choose cookie name, path, domain, `HttpOnly`, `Secure`, and `SameSite`. For API clients managing headers directly, you can replace the resolver with `HeaderHttpSessionIdResolver`.

Cookies must be configured for the deployment environment. Production typically uses HTTPS and `Secure` cookies; `HttpOnly` prevents standard JavaScript APIs from reading the cookie; `SameSite` must suit how the frontend and backend interact. If the application runs behind a reverse proxy, forwarded headers must be trusted so Spring and the Servlet container recognize the HTTPS scheme properly.

The repository must also be configured for sharing across multiple instances. With Redis, instances must connect to the same cluster/namespace and use compatible serialization configuration. With JDBC, they must use the same schema and session database. `DelegatingFilterProxy` does not synchronize data across instances; that is the responsibility of the shared repository.

Server-side session TTL is a repository policy. Cookie lifetime is a browser-side policy. Both values should be designed consistently with the login experience and security requirements. When a user logs out, the application must invalidate the session via the API and ensure the resolver expires the cookie or the client removes the header ID. Deleting only the cookie without deleting the server-side session can leave data behind until TTL cleanup runs.

## 9. Common Configuration Errors

| Symptom | Common cause | How to check |
|---|---|---|
| Bean `springSessionRepositoryFilter` not found | Session configuration not loaded, placed in child context, or wrong bean name | Check root context, `@EnableRedisHttpSession`/`@EnableJdbcHttpSession`, and `targetBeanName` |
| Proxy reports `WebApplicationContext` not found | `ContextLoaderListener` not configured, context failed to start, or wrong `contextAttribute` | Check listener, startup logs, and context attributes |
| App runs, but every request gets a new session | Filter not mapped to URL, client not sending cookie/header, or resolver mismatch | Check `/*` mapping, response cookie/header, and subsequent requests |
| Spring Security does not preserve login | Security filter runs before session filter | Check `<filter-mapping>` order or Java filter registration order |
| Session exists on instance A but is missing on instance B | Instances use local repositories or different Redis/JDBC configurations | Check connections, database/schema, namespace, and serialization |
| Filter runs twice | Duplicate proxy registration via `web.xml` and initializer, or multiple config mechanisms creating the filter | Inspect all Servlet filter registration points |
| Serialization error after deployment | Incompatible attributes across application versions | Keep attributes simple and have a migration/cleanup strategy for old sessions |

When investigating, do not log full session ID values. You can log the request ID, filter name, session-found status, and a partially masked identifier for safe correlation.

## 10. Testing Applications Without Spring Boot

Unit testing `SessionRepository` alone does not verify that the proxy is properly registered in the Servlet container. You need at least one integration test running a configuration close to the deployment environment:

1. Start the application and confirm the root context creates the `springSessionRepositoryFilter` bean.
2. Send a request to an endpoint that creates a session; confirm the filter runs and the response issues a cookie or header per the resolver.
3. Send a follow-up request with the same identifier; confirm the controller reads the saved attribute.
4. Verify Spring Security reads `SecurityContext` through the session after login.
5. Log out or invalidate the session; confirm subsequent requests no longer restore the old session and the client receives the cookie/header expiration directive.
6. Send requests across two instances sharing Redis/JDBC; confirm a session created on the first instance can be read on the second instance.

During testing, distinguish proxy configuration errors from repository errors. If the filter does not run, check Servlet mapping and ordering. If the filter runs but fails to load a session, check the resolver and session ID. If the ID is read properly but the repository cannot find the session, check TTL, the data store, and the namespace. Separating these steps speeds up root-cause analysis.

## 11. Pre-Deployment Checklist

- Exactly one session repository configuration is enabled and the corresponding dependencies are on the classpath.
- `SessionRepositoryFilter` is created as a Spring bean named `springSessionRepositoryFilter`.
- `DelegatingFilterProxy` is registered exactly once in the Servlet container and points to the correct filter bean.
- Session configuration lives in the root `WebApplicationContext`, or `contextAttribute` is explicitly set if there is a reason to use another context.
- The filter is mapped to URLs requiring sessions and runs before Spring Security and other filters needing `HttpSession`.
- Cookie/header resolver, TLS, `Secure`, `HttpOnly`, `SameSite`, domain, and path match the environment.
- Application instances use the same repository and compatible serialization configuration.
- Creation, reading, updating, expiration, logout, and cross-instance requests have been tested.

Not using Spring Boot does not change Spring Session's session model; the application simply handles registering the filter with the Servlet container itself. When the root context holds the right repository and `SessionRepositoryFilter`, and `DelegatingFilterProxy` is mapped in the right order, controllers continue using familiar `HttpSession` APIs while Redis or JDBC provides shared session state across multiple instances.
