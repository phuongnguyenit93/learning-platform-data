# AbstractHttpSessionApplicationInitializer and Servlet Application Initialization

Spring Session replaces Servlet's default HttpSession storage with sessions managed by a repository such as Redis or JDBC. For this replacement to take effect, the application must initialize the Spring context properly and register Spring Session's filter in the Servlet container before any filters or components that may access the session.

AbstractHttpSessionApplicationInitializer is a utility class for Servlet applications using Java configuration. It helps register springSessionRepositoryFilter with the Servlet container and, depending on the constructor used, can also create ContextLoaderListener to load Spring configuration. Understanding the initializer's role helps avoid common mistakes such as the filter not running, Spring Security creating the container's native session before Spring Session, or two root contexts being initialized simultaneously.

## 1. Position of the Initializer During Startup

A traditional Servlet application is started by a Servlet container such as Tomcat, Jetty, or a Jakarta Servlet-compatible container. In Servlet 3.0 and later, Spring provides SpringServletContainerInitializer to discover classes implementing WebApplicationInitializer on the classpath and invoke their onStartup(ServletContext) method. Because AbstractHttpSessionApplicationInitializer implements WebApplicationInitializer, the container can automatically detect its subclasses when the application is deployed properly.

During startup, the main components have distinct responsibilities:

| Component | Responsibility |
|---|---|
| Servlet container | Creates ServletContext, invokes initializers, and manages servlets/filters/listeners |
| WebApplicationInitializer | Registers Servlet components in Java inside onStartup |
| ContextLoaderListener | Creates the root WebApplicationContext and loads application-level Spring configuration |
| @EnableRedisHttpSession or @EnableJdbcHttpSession | Configures the repository and creates the filter bean named springSessionRepositoryFilter |
| AbstractHttpSessionApplicationInitializer | Registers Spring Session's filter proxy with the Servlet container |
| DispatcherServlet | Receives MVC requests and dispatches them to controllers |

Importantly, the initializer does not turn Redis or JDBC into a session store by itself. The @Enable...HttpSession configuration creates the required Spring beans; the initializer connects the created filter to the Servlet container's request lifecycle.

## 2. Which Filter Actually Replaces HttpSession?

Spring Session creates a filter named springSessionRepositoryFilter. The actual filter is SessionRepositoryFilter. When processing a request, the filter wraps HttpServletRequest with a wrapper so calls such as request.getSession() or request.getSession(false) work with the session loaded from SessionRepository.

Simplified flow:

1. The browser sends a cookie containing the session ID.
2. springSessionRepositoryFilter receives the request before other application filters.
3. The filter reads the session ID and looks up the session in Redis, JDBC, or the configured repository.
4. The filter passes the request wrapper into FilterChain. The wrapper provides the HttpSession managed by Spring Session.
5. Spring Security, application filters, DispatcherServlet, and downstream controllers use the same HttpSession abstraction.
6. When the request finishes, session changes are saved according to the repository and configured flush/save policy; the response may carry the corresponding session cookie.

Diagram:

~~~mermaid
flowchart TD
    A[Servlet container receives request] --> B[DelegatingFilterProxy]
    B --> C[springSessionRepositoryFilter]
    C --> D[SessionRepositoryFilter wraps HttpServletRequest]
    D --> E[Spring Security and application filters]
    E --> F[DispatcherServlet]
    F --> G[Controller uses HttpSession]
    G --> H[Filter finishes and saves session]
    H --> I[Response sent to browser]
~~~

DelegatingFilterProxy is the bridge between the Servlet container and the Spring ApplicationContext. The container manages the proxy as a Servlet Filter; the proxy looks up the Spring bean with the matching name and delegates request processing to that bean. For Spring Session, the default name is springSessionRepositoryFilter.

Because the filter replaces HttpSession at the request wrapper, its position in the filter chain is decisive. If a filter running before Spring Session calls getSession(), the container may create or access the native session. This leads to downstream components observing inconsistent session state. The Spring Session filter needs to precede filters that may use sessions, especially the security filter chain.

## 3. Configuring the Repository in the Spring Context

The example below uses Redis. Required dependencies include Spring Session Data Redis and Spring Data Redis; versions should be managed by the compatible BOM for the Spring Boot or Spring Framework/Spring Session version in use.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.connection.lettuce.LettuceConnectionFactory;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration
@EnableRedisHttpSession(maxInactiveIntervalInSeconds = 1800)
public class SessionConfig {

    @Bean
    public RedisConnectionFactory redisConnectionFactory() {
        return new LettuceConnectionFactory("localhost", 6379);
    }
}
~~~

@EnableRedisHttpSession activates Redis-based Spring Session configuration. This configuration creates the repository and the springSessionRepositoryFilter bean. RedisConnectionFactory provides the connection to Redis. In production, host, port, TLS, authentication, and pooling should be configured according to actual infrastructure rather than using localhost.

If using JDBC, replace the configuration with @EnableJdbcHttpSession and provide a DataSource along with the necessary transaction components. Servlet initialization still registers the same filter bean named springSessionRepositoryFilter; only the repository behind the filter changes.

## 4. Using the Config-Taking Constructor of AbstractHttpSessionApplicationInitializer

The shortest approach for a standalone Java-configured application is extending the initializer class and passing configuration classes to the constructor:

~~~java
import org.springframework.session.web.context.AbstractHttpSessionApplicationInitializer;

public class SessionInitializer
        extends AbstractHttpSessionApplicationInitializer {

    public SessionInitializer() {
        super(SessionConfig.class);
    }
}
~~~

The super(SessionConfig.class) constructor instructs the initializer to create ContextLoaderListener to load SessionConfig into the root WebApplicationContext. At the same time, the initializer registers a DelegatingFilterProxy pointing to that context's springSessionRepositoryFilter bean.

The subclass name can be chosen freely; what matters is that the class is discovered by the container and actually extends AbstractHttpSessionApplicationInitializer. You do not need to manually register another DelegatingFilterProxy for the same bean when using this initializer.

This pattern fits when the initializer is responsible for creating the root context. If the application already has another initializer creating the root context, use the no-arg constructor shown in the next section to avoid creating an extra ContextLoaderListener and a duplicate root context.

## 5. Combining with an Existing Spring MVC Initializer

An MVC application typically has a class extending AbstractAnnotationConfigDispatcherServletInitializer to create the root context, servlet context, and register DispatcherServlet. In this case, Spring Session configuration should be added to the existing root context; the Spring Session initializer uses the no-arg constructor:

~~~java
import org.springframework.session.web.context.AbstractHttpSessionApplicationInitializer;

public class SpringSessionFilterInitializer
        extends AbstractHttpSessionApplicationInitializer {
    // Root context is created by the MVC initializer.
}
~~~

Include SessionConfig in the MVC initializer's list of root configuration classes:

~~~java
import org.springframework.web.servlet.support
        .AbstractAnnotationConfigDispatcherServletInitializer;

public class MvcInitializer
        extends AbstractAnnotationConfigDispatcherServletInitializer {

    @Override
    protected Class<?>[] getRootConfigClasses() {
        return new Class<?>[] {
            RootConfig.class,
            SecurityConfig.class,
            SessionConfig.class
        };
    }

    @Override
    protected Class<?>[] getServletConfigClasses() {
        return new Class<?>[] { WebConfig.class };
    }

    @Override
    protected String[] getServletMappings() {
        return new String[] { "/" };
    }
}
~~~

In this model:

- MvcInitializer creates the root context and DispatcherServlet.
- SessionConfig resides in the root context, alongside shared services, repositories, and security configuration.
- SpringSessionFilterInitializer registers the filter proxy without creating another root context.
- WebConfig resides in the servlet context, typically holding controllers, view resolvers, and MVC configuration.

Do not place the same SessionConfig in both the root context and the servlet context. Creating multiple copies of the session configuration can lead to multiple repository beans or bean name conflicts.

### Why Should Session Configuration Be Placed in the Root Context?

By default, DelegatingFilterProxy looks for the filter bean in the root WebApplicationContext attached to the ServletContext. Therefore, placing SessionConfig in the root context lets the proxy find springSessionRepositoryFilter in the standard way. MVC configuration existing only in DispatcherServlet's child context may not be found by the proxy by default.

AbstractHttpSessionApplicationInitializer provides the getDispatcherWebApplicationContextSuffix() method to specify a DispatcherServlet's servlet context when the bean needs to be looked up in a child context. This is an advanced customization; use it only when the application architecture intentionally places the filter bean in that context and the servlet name is clearly established. For most applications, the root context is easier to manage.

## 6. Filter Order and Spring Security Integration

Spring Session must run before any filter that may call HttpServletRequest.getSession(). The most common case is springSecurityFilterChain, because Spring Security may create a session to store SecurityContext, request cache, CSRF state, or other authentication data depending on configuration.

Desired order:

~~~text
Request
  -> springSessionRepositoryFilter
  -> springSecurityFilterChain
  -> other application filters needing HttpSession
  -> DispatcherServlet
  -> Controller
Response
~~~

AbstractHttpSessionApplicationInitializer registers DelegatingFilterProxy for springSessionRepositoryFilter before filters already registered through mechanisms it manages. However, final ordering still depends on other initializers and how they register filters. The Javadoc notes that subclasses of AbstractDispatcherServletInitializer may register their filters before other filters. When an application has multiple initializers, order their execution and inspect the actual filter chain so Spring Session precedes filters that access sessions.

Do not infer filter order merely from bean declaration order in the Spring context. Filter order is determined at the Servlet container level, via filter mappings and registration order. You can inspect this at startup via container/Spring logs and verify with integration tests.

If the application uses Spring Security, verify the following points:

- SecurityConfig and SessionConfig are loaded into the appropriate contexts.
- springSessionRepositoryFilter runs before springSecurityFilterChain.
- There is only one primary session management mechanism for the application; avoid manually registering an extra filter duplicating the initializer.
- Logout deletes the session via Spring Security/Spring Session per configuration; cookies are cleared or expired on the response.
- If using concurrent session control, verify the repository supports the required events and configure the corresponding listener.

## 7. Extension Hooks of the Initializer

In most applications, extending the initializer without overriding any methods is sufficient. When special filter or dispatcher integration is needed, the base class provides several hooks:

| Method | Role |
|---|---|
| beforeSessionRepositoryFilter(ServletContext) | Invoked before registering the Spring Session filter |
| afterSessionRepositoryFilter(ServletContext) | Invoked after the Spring Session filter has been added |
| insertFilters(ServletContext, Filter...) | Registers the supplied filters before existing filters |
| appendFilters(ServletContext, Filter...) | Registers the supplied filters after existing filters |
| getSessionDispatcherTypes() | Customizes the dispatch types in which the Spring Session filter participates |
| isAsyncSessionSupported() | Determines whether the filter declares support for asynchronous processing |
| getDispatcherWebApplicationContextSuffix() | Selects a servlet context for the proxy to look up the filter bean instead of the default root context |

Per current APIs, async support for the filter is enabled by default. Override isAsyncSessionSupported() or getSessionDispatcherTypes() only when the application has explicit requirements for async, forward, include, or error dispatches. If the filter does not participate in the required dispatcher types, async or re-dispatched requests may observe different session behavior from regular requests.

The example below illustrates a subclass that can configure Servlet settings before the filter is registered. Do not insert an arbitrary filter in this position if it needs Spring Session; ordering must clearly reflect which filters are allowed to access the session:

~~~java
import jakarta.servlet.ServletContext;
import org.springframework.session.web.context.AbstractHttpSessionApplicationInitializer;

public class SessionInitializer
        extends AbstractHttpSessionApplicationInitializer {

    public SessionInitializer() {
        super(SessionConfig.class);
    }

    @Override
    protected void beforeSessionRepositoryFilter(ServletContext servletContext) {
        // Use only for Servlet configuration needed before registering the filter.
    }
}
~~~

These hooks are extension points during ServletContext initialization; they are not callbacks executed per request. Business logic or per-request session handling belongs in an appropriate filter, listener, or service.

## 8. When to Use the Initializer, web.xml, or Spring Boot?

There are three common deployment models:

| Application type | How to register Spring Session |
|---|---|
| WAR using Servlet 3+ and Java config, not relying on Boot auto-configuration | Extend AbstractHttpSessionApplicationInitializer |
| WAR using XML config or container/setup requiring explicit declaration | Register ContextLoaderListener and DelegatingFilterProxy in web.xml |
| Spring Boot application | Typically uses Spring Boot auto-configuration via starter and spring.session.* properties; no need to create this initializer for normal flows |

### Declaring the Filter in web.xml

If not using a Java initializer, you can register the proxy via web.xml:

~~~xml
<filter>
    <filter-name>springSessionRepositoryFilter</filter-name>
    <filter-class>
        org.springframework.web.filter.DelegatingFilterProxy
    </filter-class>
</filter>

<filter-mapping>
    <filter-name>springSessionRepositoryFilter</filter-name>
    <url-pattern>/*</url-pattern>
</filter-mapping>
~~~

The root Spring context must still load the configuration containing the bean named springSessionRepositoryFilter. The XML snippet only registers the proxy and mapping; it does not create the repository or configure Redis/JDBC. If an application both declares the proxy in web.xml and uses AbstractHttpSessionApplicationInitializer to register the same filter, there is a risk of registering the filter twice.

### Spring Boot

In a Spring Boot application, the appropriate starter typically activates auto-configuration for the repository and filter. For example, adding Spring Session Data Redis allows Boot to configure Redis-based sessions when auto-configuration conditions are satisfied. If multiple implementations exist on the classpath, select the store type according to the Boot configuration for your version.

Boot manages the Servlet context and filter registration through auto-configuration. Therefore, do not add AbstractHttpSessionApplicationInitializer out of habit from classic Java-configured WAR applications. Use it only when you are deliberately controlling a specialized Servlet deployment and understand Boot's filter registration mechanism.

## 9. Common Initialization Errors and How to Resolve Them

| Symptom | Possible cause | How to check |
|---|---|---|
| Application still creates local sessions despite adding dependencies | Filter was not registered, is not invoked, or does not apply to the request URL | Check whether the initializer was detected, filter mapping, and startup logs |
| Error: bean springSessionRepositoryFilter not found | @EnableRedisHttpSession/@EnableJdbcHttpSession was not loaded or resides in a context the proxy does not search | Check root context and bean name |
| Spring Security sees a different session from controllers | Spring Session filter runs after the security filter or a filter creates a session before it | Check registration order and any getSession() calls in filters |
| Two sessions or two cookies behave inconsistently | Duplicate proxy registration, duplicate repository configuration, or mixing auto-configuration with manual registration | Check filter list, initializers, and configuration |
| Redis/JDBC connection error as soon as a request needs a session | Missing RedisConnectionFactory, DataSource, wrong endpoint, or wrong credentials | Check connection beans and repository logs |
| MVC runs, but the filter cannot find configuration | Session config only exists in the servlet child context while the proxy searches the root context | Move configuration to the root context or intentionally configure the suffix properly |
| Async or error dispatch requests show unexpected session behavior | Filter dispatcher types or async support do not match | Check getSessionDispatcherTypes() and isAsyncSessionSupported() |

A structured diagnostic process saves time:

1. Confirm the container detects the initializer.
2. Confirm the Spring root context starts successfully.
3. Confirm the springSessionRepositoryFilter bean exists exactly once.
4. Confirm the proxy is mapped to /* and is invoked before the security filter.
5. Confirm the repository can connect to Redis/JDBC.
6. Send two consecutive requests with the same client cookie and confirm the session is reused.
7. Inspect response cookies, session IDs, and data in the store with appropriate operational tools; do not log real session IDs.

## 10. Integration Testing the Initialization Process

Unit tests for controllers can use MockHttpSession, but they do not verify that the Servlet container registered the filter properly. For WAR applications using an initializer, an integration test running against a compatible embedded or test Servlet container is required.

Valuable checks:

- When the application starts, the root context contains the springSessionRepositoryFilter bean and the corresponding repository.
- A request that creates a session receives a session cookie from Spring Session.
- A follow-up request sends back the cookie and reads the same session attribute.
- Attribute changes are persisted to Redis/JDBC per configuration.
- Spring Security uses the same session wrapped by Spring Session.
- Async, forward, or error dispatch requests still pass through the filter according to configured dispatcher types.
- On logout, the session is deleted from the repository and the client receives a response removing/adjusting the cookie per policy.
- Two instances of the application can continue the same session when connected to a shared repository.

You can create a simple test endpoint:

~~~java
import jakarta.servlet.http.HttpSession;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

@RestController
public class SessionProbeController {

    @GetMapping("/session/probe")
    public Map<String, Object> probe(HttpSession session) {
        Integer count = (Integer) session.getAttribute("probe.count");
        count = (count == null) ? 1 : count + 1;

        session.setAttribute("probe.count", count);

        return Map.of(
            "sessionId", session.getId(),
            "count", count
        );
    }
}
~~~

Calling the endpoint twice with the same cookie increments count from 1 to 2. Calling the second request through another instance connected to the same shared repository continues incrementing the count. This endpoint is strictly for test environments: do not expose session IDs in production endpoint responses or public logs.

## 11. Pre-Deployment Checklist

Before shipping a Servlet application using Spring Session to production, confirm:

- The Servlet API version is compatible with the Spring Session and Spring Framework versions. Modern Spring Session lines use Jakarta Servlet (jakarta.servlet); older projects using javax.servlet must follow the corresponding version line.
- The container can auto-detect WebApplicationInitializer if using a Java initializer.
- Exactly one root context is responsible for loading SessionConfig.
- A filter bean named springSessionRepositoryFilter is created.
- The filter is registered with the right URL patterns, dispatcher types, and async support.
- The Spring Session filter runs before every filter needing HttpSession, especially Spring Security.
- There is only one filter registration path, avoiding duplicates between Java initializer, web.xml, and Boot auto-configuration.
- Repository connectivity, TTL, cookies, serializer, and logout policy have been tested.
- Integration tests confirm the same session persists across multiple requests and multiple instances.

AbstractHttpSessionApplicationInitializer is the startup-phase bridge: it registers the Spring Session filter with the Servlet container and can help load the root context. When repository configuration is loaded into the right context and the filter runs in the right order, Servlet applications can continue using familiar HttpSession APIs in controllers and Spring Security while session data is centrally managed by Redis, JDBC, or the chosen repository.

## References

- [Spring Session — HttpSession Integration](https://docs.spring.io/spring-session/reference/http-session.html)
- [AbstractHttpSessionApplicationInitializer Javadoc](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/web/context/AbstractHttpSessionApplicationInitializer.html)
- [Spring Framework — Servlet Config](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-servlet/container-config.html)
- [SpringServletContainerInitializer Javadoc](https://docs.spring.io/spring-framework/docs/5.3.12/javadoc-api/org/springframework/web/SpringServletContainerInitializer.html)
