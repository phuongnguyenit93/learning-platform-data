# Adding Filters, Listeners, and Valves by Lifecycle

**Embedded Tomcat** lets a Java application package, initialize, and control the Servlet container directly inside its own process. With Spring Boot, this is commonly expressed as an executable JAR using `TomcatServletWebServerFactory`; with plain Java, you can instantiate `org.apache.catalina.startup.Tomcat` and configure components through Tomcat's API. Both models can attach behavior around HTTP requests or around the application lifecycle: **Servlet Filters**, **Servlet Listeners**, and **Tomcat Valves**.

These three mechanisms are **not interchangeable**. A Filter belongs to the Jakarta Servlet API and sits in a web application's filter chain; a Listener receives lifecycle events for `ServletContext`, requests, sessions, and attributes; a Valve is a **Tomcat-specific** component attachable to the pipeline of an Engine, Host, Context, or Wrapper to participate in container-level processing. When embedding Tomcat, developers gain more control over configuration, yet must also manage registration order, resource scope, asynchronicity, shutdown, and differences between an embedded JAR and a WAR running on standalone Tomcat.

This lesson focuses on **proper lifecycle integration**: configuring before the web server starts, tracing pipeline execution order, avoiding interference with the security chain, preventing thread/classloader leaks on shutdown, and testing real components in a real Tomcat instance. Examples target **Spring Boot 3.x, Tomcat 10.1, and Jakarta Servlet**; API names, properties, auto-registration, and defaults may vary in other Spring Boot/Tomcat versions. On Tomcat 9, the primary Servlet namespace is `javax.servlet`; from Tomcat 10 onward, examples use `jakarta.servlet`.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain the distinct roles of Filter, Listener, and Valve in Tomcat.
2. Describe the Engine → Host → Context → Wrapper → `ApplicationFilterChain` → Servlet pipeline.
3. Understand when a component is initialized, processes requests, and is destroyed.
4. Register Filters and Listeners using Jakarta Servlet APIs, Spring Boot registration beans, or annotation scanning.
5. Use `WebServerFactoryCustomizer<TomcatServletWebServerFactory>` to add Context Valves.
6. Choose between Engine/Host/Context scopes and avoid unintended security rule exposure.
7. Control order, URL mappings, dispatcher types, and `asyncSupported` on Filters.
8. Distinguish the lifecycles of Spring `ApplicationContext`, `ServletContext`, and the Tomcat container.
9. Handle resource cleanup, async/error dispatches, redeploys, and shutdown without resource leaks.
10. Write end-to-end tests against a real embedded Tomcat instance, including logging, metrics, and failure cases.

## 2. Why Distinguish All Three Mechanisms?

A single request might need a correlation ID, access logging, and a startup task. Those three needs correspond to three distinct mechanisms:

| Need | Typically appropriate mechanism | Reason |
|---|---|---|
| Add request/response headers, validate input, or webapp authorization | Servlet Filter | Participates in `FilterChain` with Servlet request/response |
| Observe `ServletContext` init/destroy or session creation/expiry | Servlet Listener | Reacts to container events rather than wrapping every request |
| Inject logic into Tomcat's Context/Host/Engine pipeline | Tomcat Valve | Sees container-level processing specific to Tomcat |
| Record standard container HTTP access logs | Built-in `AccessLogValve` | Tomcat already provides request logging machinery |
| Manage Spring bean/service lifecycle | `@PostConstruct`, `@PreDestroy`, `SmartLifecycle` | Owned by Spring, not necessarily `ServletContext` |
| Execute business logic | Controller/Servlet/Service | Never stuff business logic inside a Valve |

**Do not put everything into a Valve merely because the app embeds Tomcat.** If a requirement can be solved with standard Servlet APIs, Filters/Listeners are more portable, easier to test, and less coupled to Tomcat internals.

## 3. Pipeline Placement Diagram

```mermaid
flowchart TB
    CLIENT["HTTP client"]
    CONNECTOR["Tomcat HTTP Connector / Coyote"]
    ENGINE["Engine Pipeline / Valves"]
    HOST["Host Pipeline / Valves"]
    CONTEXT["Context Pipeline / Valves"]
    WRAPPER["Wrapper Pipeline / Valves"]
    FILTERS["ApplicationFilterChain<br/>Filter A → Filter B"]
    SERVLET["Servlet / Spring DispatcherServlet"]
    CLIENT --> CONNECTOR --> ENGINE --> HOST --> CONTEXT --> WRAPPER --> FILTERS --> SERVLET
    SERVLET -. "Response returns back up pipeline" .-> CLIENT
```

This is a conceptual diagram; Tomcat also includes the Mapper, basic valves, protocol processors, and version-specific error handling. Key points:

- **Valve:** participates in a Tomcat pipeline; Engine, Host, Context, and Wrapper each have their own pipeline and basic Valve.
- **Filter:** belongs to a `ServletContext` and is inserted into the chain based on mappings/dispatcher types.
- **Servlet/DispatcherServlet:** handles HTTP at the application level.
- **Listener:** does not sit sequentially on "every request passes through" like Filters/Valves; listeners are invoked on lifecycle or attribute **events**.
- **Connector:** handles protocol and I/O; Filters and Valves do not replace `connectionTimeout`, TLS config, or NIO connector tuning.

Do not assume Valve ordering inside pipelines is uniform across all levels. Pick the **level and attachment point** intentionally and verify behavior on your exact Tomcat version.

## 4. Embedded Tomcat vs. WAR on External Tomcat

| Item | Embedded Tomcat in JAR | WAR on standalone Tomcat |
|---|---|---|
| Who creates Tomcat/Connector objects? | Application or Spring Boot | Administrator/service container |
| How Servlet Filters are added | Registration bean, `ServletContextInitializer`, annotations | Descriptor, annotations, framework, Servlet API |
| How Servlet Listeners are added | Registration bean, initializer, annotations | Descriptor/annotations or container-supported registration |
| How Tomcat Valves are added | Embedded factory/programmatic Context pipeline | Container `server.xml`/Context XML or Tomcat API per ownership |
| Configuration scope | Inside web server process created by the app | Container may host multiple WARs |
| Classpath/lifecycle | Server libraries travel with executable artifact | Container and webapp have separate classloaders/lifecycles |
| Spring Boot `server.tomcat.*` | Applies via Boot embedded server support | Does not automatically alter an external Tomcat's Connectors |

In a WAR, `@WebFilter` may be a valid solution even without a Spring Boot embedded factory. Conversely, a `TomcatServletWebServerFactory` customizer bean **only takes effect when Boot actually creates the embedded server**—it does not automatically modify an external Tomcat service hosting a WAR.

## 5. Distinguishing Container, Context, and Request Lifecycles

An embedded Tomcat instance passes through multiple lifecycle layers:

```mermaid
flowchart TD
    CONFIG["1. Create and configure Tomcat/Factory"]
    CONTEXT["2. Create Context, register Filter/Listener/Valve"]
    START["3. Start Tomcat lifecycle and ServletContext"]
    INIT["4. Listener contextInitialized,<br/>Filter.init, Servlet.init per lifecycle"]
    REQ["5. HTTP requests and dispatcher lifecycle"]
    STOP["6. Stop accepting requests / stop"]
    DESTROY["7. Filter.destroy, Servlet.destroy,<br/>contextDestroyed, Valve stop"]
    RELEASE["8. Release executors, pools, sockets, references"]
    CONFIG --> CONTEXT --> START --> INIT --> REQ --> STOP --> DESTROY --> RELEASE
```

The diagram shows a **general order**, not an absolute sequential callback list for every plugin. Distinguish carefully:

- `ServletContextListener` receives `contextInitialized()` when the Context initializes and `contextDestroyed()` when the Context stops.
- `Filter` receives `init(FilterConfig)` before use and `destroy()` when taken out of service.
- `Servlet` has `init()` and `destroy()`, initialized eagerly or lazily depending on configuration.
- `Valve` follows Tomcat component/pipeline lifecycle; Tomcat may invoke Valve lifecycle callbacks at different points from Servlets.
- Request/Session listeners receive only their respective events, not solely startup/shutdown.
- When the embedded server and Spring context shut down, cleanup of beans, executors, and Servlet components also depends on lifecycle integration ownership.

Do not use `ServletContextListener` as a substitute for full shutdown management of Spring beans holding connection pools or background tasks.

## 6. What Is a Servlet Filter?

`jakarta.servlet.Filter` is a standard Servlet API component. Three primary methods:

```java
public interface Filter {
    default void init(FilterConfig filterConfig)
            throws ServletException {}

    void doFilter(ServletRequest request,
                  ServletResponse response,
                  FilterChain chain)
            throws IOException, ServletException;

    default void destroy() {}
}
```

When a request matches the mapping and dispatcher type, the container calls `doFilter()`. Inside that method, the filter can:

1. Inspect the request, set attributes, or wrap request/response.
2. Return an error early without calling `chain.doFilter()`.
3. Call `chain.doFilter()` to pass control to the next filter or Servlet.
4. Perform appropriate cleanup/logging after the chain returns.

The critical requirement is **invoking the chain properly**. Forgetting `chain.doFilter()` prevents the request from reaching the Servlet; calling it twice can cause side effects, already-committed response errors, or unintended behavior.

## 7. Filter Code: Safe-Scoped Request Correlation ID

Example Filter generating a server-side request ID rather than blindly echoing user-supplied headers:

```java
package com.example.web;

import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.UUID;

public final class RequestIdFilter implements Filter {

    public static final String ATTRIBUTE =
        RequestIdFilter.class.getName() + ".requestId";

    @Override
    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {

        if (!(request instanceof HttpServletRequest)
                || !(response instanceof HttpServletResponse)) {
            chain.doFilter(request, response);
            return;
        }

        String requestId = (String) request.getAttribute(ATTRIBUTE);
        if (requestId == null) {
            requestId = UUID.randomUUID().toString();
            request.setAttribute(ATTRIBUTE, requestId);
        }

        ((HttpServletResponse) response)
            .setHeader("X-Request-ID", requestId);

        try {
            chain.doFilter(request, response);
        } finally {
            // Clear ThreadLocal/MDC here if the Filter sets them.
            // Do not delete the attribute if an async dispatch still needs it.
        }
    }
}
```

Because this Filter holds no per-request mutable instance state, it can be safely reused across threads. In production, a correlation ID from a reverse proxy may be accepted **only if a trusted proxy validates its format, length, and replacement policy**. Never use a request ID as an auth token, filename, or high-cardinality metric tag.

If integrating MDC, set/clear it in `try/finally` and explicitly propagate context to async executors/callbacks; a Filter running on a request thread does not automatically populate MDC on other threads.

## 8. Registering a Filter in Spring Boot Embedded Tomcat

The explicit approach in Spring Boot 3.x is registering via `FilterRegistrationBean`:

```java
package com.example.config;

import com.example.web.RequestIdFilter;
import jakarta.servlet.DispatcherType;
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;

import java.util.EnumSet;

@Configuration
public class ServletFilterConfig {

    @Bean
    public FilterRegistrationBean<RequestIdFilter> requestIdFilter() {
        FilterRegistrationBean<RequestIdFilter> registration =
            new FilterRegistrationBean<>();

        registration.setFilter(new RequestIdFilter());
        registration.setName("requestIdFilter");
        registration.addUrlPatterns("/api/*");
        registration.setDispatcherTypes(
            EnumSet.of(DispatcherType.REQUEST)
        );
        registration.setAsyncSupported(true);
        registration.setOrder(Ordered.LOWEST_PRECEDENCE - 10);

        return registration;
    }
}
```

In this pattern:

- `setFilter()` specifies the registered instance.
- `addUrlPatterns("/api/*")` limits the matched paths.
- `DispatcherType.REQUEST` means the filter runs on initial request dispatches; `ASYNC`/`ERROR` redispatches have their own mappings.
- `setAsyncSupported(true)` allows the filter to sit in a path requiring async Servlet support, yet **does not make the Filter asynchronous itself**.
- `setOrder()` adjusts registration order within Spring Boot; relative ordering against other registrations, mappings, and container filters must still be tested.

**Do not also annotate `RequestIdFilter` itself with `@Component` when this registration already provides an instance**, avoiding accidental auto-registration/double execution from two registration paths.

## 9. @WebFilter and @ServletComponentScan

Another option is the Servlet annotation:

```java
package com.example.web;

import jakarta.servlet.annotation.WebFilter;
import jakarta.servlet.DispatcherType;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import java.io.IOException;

@WebFilter(
    filterName = "requestIdFilter",
    urlPatterns = "/api/*",
    dispatcherTypes = {DispatcherType.REQUEST},
    asyncSupported = true
)
public final class AnnotatedRequestIdFilter
        implements jakarta.servlet.Filter {

    private final RequestIdFilter delegate = new RequestIdFilter();

    @Override
    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {
        delegate.doFilter(request, response, chain);
    }
}
```

This is an alternative that reuses the `RequestIdFilter` logic above via delegation. Do not register both this class and the `RegistrationBean` for the same purpose, or you risk creating two Filters executing the same logic.

With embedded Spring Boot, `@ServletComponentScan` may be needed to scan `@WebFilter`, `@WebServlet`, and `@WebListener` components in configured packages:

```java
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.web.servlet.ServletComponentScan;

@SpringBootApplication
@ServletComponentScan(basePackages = "com.example.web")
public class ShopApplication {
    public static void main(String[] args) {
        org.springframework.boot.SpringApplication.run(
            ShopApplication.class, args);
    }
}
```

When a WAR runs on external Tomcat, the Servlet container uses its own annotation scanning mechanism and embedded Boot's `@ServletComponentScan` does not replace container deployment rules.

**Choose only one primary registration mechanism per Filter.** Annotation scanning, Spring bean auto-registration, `RegistrationBean`, and `web.xml` can overlap and cause a filter to run twice or in an unexpected order.

## 10. Registering a Filter with ServletContextInitializer

Spring Boot provides the `ServletContextInitializer` hook to register directly via the Servlet API during container startup:

```java
import jakarta.servlet.DispatcherType;
import jakarta.servlet.FilterRegistration;
import org.springframework.boot.web.servlet.ServletContextInitializer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.util.EnumSet;

@Configuration
class DynamicServletConfig {

    @Bean
    ServletContextInitializer addCorrelationFilter() {
        return servletContext -> {
            FilterRegistration.Dynamic registration =
                servletContext.addFilter(
                    "correlationFilter", new RequestIdFilter());

            if (registration == null) {
                throw new IllegalStateException(
                    "Filter name is already registered");
            }

            registration.setAsyncSupported(true);
            registration.addMappingForUrlPatterns(
                EnumSet.of(DispatcherType.REQUEST),
                false,
                "/api/*");
        };
    }
}
```

The `false` argument passes `isMatchAfter=false` to the Servlet API, affecting relative placement compared to existing mappings. Do not treat it as a global **order number** across all Filters. Verify the actual chain ordering.

This is **an alternative** to `FilterRegistrationBean`, not a configuration to enable simultaneously for the same `RequestIdFilter`. Dynamic registration must occur while `ServletContext` permits it; after the Context is initialized, dynamic registration calls can throw `IllegalStateException`.

## 11. What Determines Filter Order?

Multiple layers govern Filter execution:

- Registration order when using Spring Boot `FilterRegistrationBean.setOrder()`.
- URL patterns and servlet-name mappings.
- Dispatcher types for which the Filter is registered.
- The Servlet specification and filter mapping order in deployment descriptors.
- Spring Security maintaining its own internal filter chain inside a single Servlet Filter registered with the container.
- Other frameworks automatically adding Filters for tracing, encoding, metrics, or error handling.

When a request passes through A then B, calling `chain.doFilter()` nests execution:

```text
Filter A: before
  Filter B: before
    Servlet / DispatcherServlet
  Filter B: after
Filter A: after
```

Consequently, if recording elapsed time in `finally`, an outer Filter measures the work of inner Filters as well; an inner Filter cannot see time spent in outer filters.

Never rely blindly on a single `setOrder()` number when security filters or `web.xml` mappings exist; use integration tests to verify exact invocation order and scope.

## 12. DispatcherType: REQUEST, FORWARD, INCLUDE, ERROR, ASYNC

Jakarta Servlet defines five primary dispatcher types:

| Type | When it occurs | Key note |
|---|---|---|
| `REQUEST` | Client-initiated incoming request | Most common mapping |
| `FORWARD` | `RequestDispatcher` forwards request to another resource | Filter runs only if mapped to `FORWARD` |
| `INCLUDE` | Another resource is included into the response | Not handled as a new client request |
| `ERROR` | Container dispatches to an error page/resource | May run after an exception/response failure |
| `ASYNC` | `AsyncContext` dispatches back into Servlet pipeline | May re-invoke Filters mapped to `ASYNC` |

Example explicitly registering two dispatch types:

```java
registration.setDispatcherTypes(
    java.util.EnumSet.of(
        jakarta.servlet.DispatcherType.REQUEST,
        jakarta.servlet.DispatcherType.ASYNC)
);
```

Do not enable all dispatcher types just to "get more logs" without understanding the consequences. If a Filter is not idempotent, re-running on `ERROR` or `ASYNC` can create duplicate audit events, assign two correlation IDs, write headers onto an already-committed response, or skew metrics.

If an action must happen **exactly once per logical request**, guard it with a request attribute and distinguish dispatch lifecycles; mapping only `REQUEST` does not guarantee a Filter observes the full asynchronous outcome.

## 13. AsyncSupported and Servlet Async Lifecycle

For Servlets calling `request.startAsync()`, all Servlets and Filters along the request path must support async per Servlet container rules. If any Filter along the path lacks async support, `startAsync()` can fail with `IllegalStateException` or prevent switching to async as expected.

Compare these two settings:

```java
registration.setAsyncSupported(true);
registration.setDispatcherTypes(
    jakarta.servlet.DispatcherType.REQUEST);
```

The two settings have **different roles**:

- `setAsyncSupported(true)`: allows the Filter to sit on a path capable of async requests.
- `DispatcherType.ASYNC`: controls whether the Filter executes again on async redispatches.

Returning from `chain.doFilter()` after a Servlet calls `startAsync()` **does not mean the response is finished**. A Filter measuring latency with `System.nanoTime()` around the chain measures only the current dispatch, not necessarily the full end-to-end async request.

To measure true completion, observe `AsyncListener.onComplete/onTimeout/onError` or use async-aware instrumentation, handling races and duplicate callbacks carefully.

## 14. AsyncListener Example for Measuring Logical Request Completion

Conceptual example attaching a listener once the dispatch turns async:

```java
import jakarta.servlet.AsyncEvent;
import jakarta.servlet.AsyncListener;
import jakarta.servlet.http.HttpServletRequest;

import java.io.IOException;
import java.util.concurrent.TimeUnit;

public final class CompletionListener implements AsyncListener {

    private final long startedAtNanos;

    public CompletionListener(long startedAtNanos) {
        this.startedAtNanos = startedAtNanos;
    }

    @Override
    public void onComplete(AsyncEvent event) {
        long ms = TimeUnit.NANOSECONDS.toMillis(
            System.nanoTime() - startedAtNanos);
        // Emit Timer metric with low-cardinality tags.
    }

    @Override
    public void onTimeout(AsyncEvent event) {
        // Increment timeout counter; avoid writing to an already committed response.
    }

    @Override
    public void onError(AsyncEvent event) {
        // Record error; avoid logging raw request data.
    }

    @Override
    public void onStartAsync(AsyncEvent event) {
        // When a new async cycle starts, listener may need to be
        // re-registered per lifecycle contract.
        event.getAsyncContext().addListener(this);
    }
}
```

Example attaching after the Servlet chain returns while the request is async:

```java
long startedAt = System.nanoTime();

try {
    chain.doFilter(request, response);
} finally {
    if (request.isAsyncStarted()) {
        request.getAsyncContext()
            .addListener(new CompletionListener(startedAt));
    } else {
        // Synchronous: measure elapsed time from startedAt to here.
    }
}
```

**Warning:** this is a technical illustration, not complete production instrumentation. An async request can complete right between `isAsyncStarted()` and `addListener()`, or start a new dispatch cycle. Reliable latency measurement requires a tested listener registration and state synchronization strategy, or a metrics/tracing framework supporting Servlet async.

Never use Listener callbacks to retain `HttpServletRequest` or large byte buffers past request lifetime; instrumentation itself can cause memory leaks.

## 15. Filters and Spring Security: Avoid Disrupting the Order

In the Spring Security Servlet stack, `DelegatingFilterProxy` routes requests into `FilterChainProxy` and internal security filters. Container Filter names and orders do not directly equate to ordering inside Spring Security's `SecurityFilterChain`.

Risks:

- A custom Filter intercepts requests **before** the security chain and trusts an unauthenticated principal.
- Using `FilterRegistrationBean` for a `OncePerRequestFilter` already registered inside `SecurityFilterChain`, causing it to execute twice.
- Reading the request body without safe wrapping, leaving subsequent authentication filters unable to read it.
- Logging or transforming the `Authorization` header and leaking tokens.
- Changing order so CORS/CSRF/security filters lose expected semantics.

For authentication/authorization logic, usually integrate directly into **`SecurityFilterChain`** at the proper framework extension point. For correlation, logging, or general content policies, explicitly verify whether the Filter runs before or after the security chain, and whether it needs the authenticated principal.

Never "fix" 401/403 errors by removing a security Filter from the chain.

## 16. When a Filter Should Not Read the Request Body Itself

A Filter might attempt to log JSON bodies:

```java
String body = request.getReader()
    .lines()
    .collect(java.util.stream.Collectors.joining());
```

This is an **anti-pattern** without strict wrappers and limits:

- Servlet/request body streams are typically single-read; the Controller may receive an empty body.
- Large bodies held in Strings/byte[] cause heap pressure.
- Multipart file uploads can contain huge or sensitive data.
- Blocking reads inside a Filter tie up worker threads.
- Logging bodies leaks credentials, PII, and payment details.
- With async/error dispatches, logging may repeat or touch an already-consumed stream.

If request-body logging is required, use a wrapper/library with size caps, redaction, lifecycle awareness, and exclusion policies for multipart/auth payloads. Most production cases only need method, route template, status, duration, and correlation ID.

## 17. Servlet Listeners: Observing Events, Not Wrapping Requests

Jakarta Servlet defines several Listener types:

| Listener | Events received | Typical use |
|---|---|---|
| `ServletContextListener` | Context initialized/destroyed | Initialize/clean state tied to one webapp |
| `ServletContextAttributeListener` | Context attributes added/removed/replaced | Track context attribute changes |
| `ServletRequestListener` | Request initialized/destroyed | Record request lifecycle |
| `ServletRequestAttributeListener` | Request attributes added/removed/replaced | Bounded audit/debug |
| `HttpSessionListener` | Session created/destroyed | Session lifecycle metrics |
| `HttpSessionAttributeListener` | Session attribute changes | Diagnostics/lifecycle |
| `HttpSessionIdListener` | Session ID changed | Track ID rotation (do not log raw IDs) |
| `HttpSessionActivationListener` | Passivation/activation of session state | Restore derived state when container supports it |

Do not assume a Listener is invoked once across an **entire cluster**. A `ServletContextListener` runs per instance/Context; `HttpSessionListener` receives events depending on the Session Manager/replication setup.

Listeners provide no `FilterChain` and must not be used to return HTTP 403 per request.

## 18. ServletContextListener: Initializing and Destroying a Context

Example Listener simply recording a webapp's startup timestamp:

```java
package com.example.web;

import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;

import java.time.Instant;

public final class StartupInfoListener
        implements ServletContextListener {

    public static final String KEY = "app.startedAt";

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ServletContext context = event.getServletContext();
        context.setAttribute(KEY, Instant.now().toString());
        context.log("Shop ServletContext initialized");
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        ServletContext context = event.getServletContext();
        context.removeAttribute(KEY);
        context.log("Shop ServletContext destroyed");
    }
}
```

The Listener follows **one `ServletContext`'s lifecycle**; if the app redeploys, the new Context receives fresh callbacks. It does **not** represent JVM-wide or Tomcat-wide startup across all webapps.

Never perform unbounded network/DB initialization inside `contextInitialized()`, as Context startup can hang indefinitely and destabilize readiness. If work must run once cluster-wide, use a distributed lock/leader election/job scheduler rather than running it in every node's Listener.

## 19. Registering ServletContextListener via Spring Boot

Spring Boot provides `ServletListenerRegistrationBean`:

```java
package com.example.config;

import com.example.web.StartupInfoListener;
import org.springframework.boot.web.servlet.ServletListenerRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ServletListenerConfig {

    @Bean
    public ServletListenerRegistrationBean<StartupInfoListener>
            startupInfoListener() {

        return new ServletListenerRegistrationBean<>(
            new StartupInfoListener());
    }
}
```

When provided this way, Boot registers the Listener with `ServletContext` during embedded web server startup.

Alternatives include `@WebListener` + scanning or `ServletContextInitializer` calling `servletContext.addListener(...)` when permitted. **Do not use multiple registration paths for the same logic**: the same event may be handled twice.

If the Listener needs Spring-managed dependencies, use a registration/instantiation pattern compatible with Spring bean lifecycles. Do not `new` an instance and assume `@Autowired` will inject into it like a Spring-managed bean.

## 20. @WebListener and Servlet Component Scanning

Servlet-annotated Listener:

```java
package com.example.web;

import jakarta.servlet.annotation.WebListener;
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;

@WebListener
public class AppServletListener
        implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        event.getServletContext()
            .log("WebListener initialized");
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        event.getServletContext()
            .log("WebListener destroyed");
    }
}
```

When using `@ServletComponentScan` in embedded Spring Boot, annotated Servlet components must reside within scanned packages. On external Tomcat, annotation detection follows container deployment/metadata rules.

Pick **one Listener implementation and one registration path** for a given responsibility. `StartupInfoListener` above and `AppServletListener` here are two independent examples—do not feel forced to include both in one project.

## 21. Limitations of RequestListener and SessionListener

`ServletRequestListener` tracks when a request enters/leaves the web application processing scope; it does not guarantee every callback maps 1:1 to a Connector HTTP exchange. `HttpSessionListener` receives events when sessions are created/destroyed per the Session Manager.

Example counting sessions in **one Context**, without using session IDs as labels:

```java
import jakarta.servlet.annotation.WebListener;
import jakarta.servlet.http.HttpSessionEvent;
import jakarta.servlet.http.HttpSessionListener;

import java.util.concurrent.atomic.AtomicInteger;

@WebListener
public class SessionCounterListener
        implements HttpSessionListener {

    private static final AtomicInteger COUNT =
        new AtomicInteger();

    @Override
    public void sessionCreated(HttpSessionEvent event) {
        COUNT.incrementAndGet();
    }

    @Override
    public void sessionDestroyed(HttpSessionEvent event) {
        COUNT.decrementAndGet();
    }

    public static int localCount() {
        return COUNT.get();
    }
}
```

This example is illustrative only within a single JVM/webapp: restarts, redeploys, session replication, and listener registration can make this counter diverge from true active sessions. For production monitoring, prefer **Session Manager metrics/JMX** or explicitly scoped metrics.

Never use `SessionListener` to perform very slow I/O, trigger billing calls, or delete another tenant's data simply upon receiving `sessionDestroyed`.

## 22. Order and Lifecycle of Multiple Listeners

With multiple `ServletContextListener`s, `contextInitialized` and `contextDestroyed` callback order depends on declaration/registration order per the Servlet container specification and registration mechanism. For descriptor-defined listeners, destruction generally proceeds in reverse order of initialization.

Never build hidden initialization logic relying on ordering across:

- Scanned `@WebListener`s.
- `ServletListenerRegistrationBean`s.
- Listeners in `web.xml`.
- Framework/library-added Listeners.
- Spring `@PostConstruct`, `ApplicationReadyEvent`, or `SmartLifecycle`.

If component B requires A to be ready, express **explicit dependencies** in the Spring bean graph, initialize with status checks, and clean up symmetrically. Never force undocumented callback orders across versions using `sleep` or `Thread.yield`.

## 23. Spring ApplicationContext Is Not Identical to ServletContext

In embedded Spring Boot:

- **Spring `ApplicationContext`** manages beans, dependency injection, lifecycle events, and application configuration.
- **`ServletContext`** belongs to the Servlet container, managing Servlets, Filters, Listeners, and Context attributes.
- **Tomcat Server/Context/Connector** has Tomcat's internal lifecycle.
- **`WebServerFactoryCustomizer`** modifies server configuration **before creation/startup** per Boot's mechanism.

Example:

```text
SpringApplication.run()
  └─ Create / refresh Spring ApplicationContext
       ├─ Apply auto-config and WebServerFactoryCustomizer
       ├─ Initialize embedded Tomcat/ServletContext per Boot lifecycle
       ├─ Register Servlets/Filters/Listeners
       └─ Start accepting requests once web server is ready
```

This is a logical diagram, not the exact event sequence of every Spring Boot version. `ApplicationReadyEvent` occurs at a different time than `ServletContextListener.contextInitialized`; modifying Tomcat after the server has bound/started may not take effect.

If your goal is "run after Spring is ready", consider `ApplicationReadyEvent`. If your goal is "clean up beans", consider `@PreDestroy`/`DisposableBean`/`SmartLifecycle`. If your goal is "Context created/destroyed by the container", `ServletContextListener` is more appropriate.

## 24. What Is a Tomcat Valve?

A Tomcat `Valve` belongs to Tomcat's internal/container API (`org.apache.catalina.Valve`), commonly implemented via `org.apache.catalina.valves.ValveBase`. It participates in the pipeline of an Engine, Host, Context, or Wrapper.

A Valve can perform work before/after the next Valve:

```java
@Override
public void invoke(Request request, Response response)
        throws IOException, ServletException {
    try {
        getNext().invoke(request, response);
    } finally {
        // Measure or log within the pipeline dispatch scope.
    }
}
```

Unlike a Filter:

- A Valve receives **Tomcat-specific Request/Response** objects, not purely Servlet API interfaces.
- A Valve can be installed at container levels broader than a single webapp.
- A Valve has Tomcat lifecycle (`start`/`stop`), container references, and optional JMX depending on implementation.
- Depending directly on Tomcat APIs makes code less portable to Jetty/Undertow.
- Valves sit at a different layer than Spring Security/Servlet Filters; never use a Valve to bypass them.

Tomcat includes built-in Valves such as `AccessLogValve`, `RemoteIpValve`, and `ErrorReportValve`. For common needs, prefer properly configured built-in Valves over writing custom ones.

## 25. Custom Valve Example: Tracking Slow Dispatches

A minimal Context Valve using Tomcat logging while avoiding raw URL/query/cookie logging:

```java
package com.example.tomcat;

import jakarta.servlet.ServletException;

import org.apache.catalina.connector.Request;
import org.apache.catalina.connector.Response;
import org.apache.catalina.valves.ValveBase;
import org.apache.juli.logging.Log;
import org.apache.juli.logging.LogFactory;

import java.io.IOException;
import java.util.concurrent.TimeUnit;

public final class SlowDispatchValve extends ValveBase {

    private static final Log LOG =
        LogFactory.getLog(SlowDispatchValve.class);

    private final long thresholdNanos;

    public SlowDispatchValve(long thresholdMillis) {
        super(true);
        if (thresholdMillis < 1) {
            throw new IllegalArgumentException(
                "thresholdMillis must be positive");
        }
        this.thresholdNanos = TimeUnit.MILLISECONDS.toNanos(
            thresholdMillis);
    }

    @Override
    public void invoke(Request request, Response response)
            throws IOException, ServletException {

        long startedAt = System.nanoTime();
        try {
            getNext().invoke(request, response);
        } finally {
            long elapsed = System.nanoTime() - startedAt;
            if (elapsed >= thresholdNanos) {
                LOG.warn("Slow Tomcat Context dispatch: "
                    + TimeUnit.NANOSECONDS.toMillis(elapsed)
                    + " ms, status=" + response.getStatus());
            }
        }
    }
}
```

**Measurement scope is the single dispatch through the Valve**, not necessarily the total duration of an async request or WebSocket connection. The example avoids high-cardinality tags or full request paths, lowering PII logging risks. In production, use standard metrics/`AccessLogValve` instead of custom Valves where appropriate.

`ValveBase` and its constructors/callbacks are Tomcat APIs subject to change across versions. Compile against the exact dependencies managed by your Spring Boot/Tomcat version and test on the real runtime.

## 26. Adding a Context Valve via WebServerFactoryCustomizer

With Spring Boot embedded Tomcat, use a customizer:

```java
package com.example.config;

import com.example.tomcat.SlowDispatchValve;

import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.stereotype.Component;

@Component
public final class EmbeddedTomcatCustomizer
        implements WebServerFactoryCustomizer<TomcatServletWebServerFactory> {

    @Override
    public void customize(TomcatServletWebServerFactory factory) {
        factory.addContextValves(new SlowDispatchValve(1_000));
    }
}
```

When Boot creates the embedded Tomcat Context, the Valve is added to the pipeline of the Context managed by the factory.

Important points:

1. The customizer must be scanned/registered by Spring **before** the web server is created.
2. Applies only to **embedded Tomcat** created by `TomcatServletWebServerFactory`.
3. `addContextValves` attaches at the **Context level**; it does not automatically apply to all Engines/Hosts.
4. Switching away from `TomcatServletWebServerFactory` makes this customizer type inapplicable.
5. Each web server instance needs its own lifecycle and Valve instance; avoid unsafe static shared Valves.
6. Do not declare a new `@Bean TomcatServletWebServerFactory` solely to add a Valve when a customizer suffices, because replacing the factory can accidentally drop other Boot configurations.

Tomcat-specific customizers represent **intentional coupling**: evaluate them when upgrading Spring Boot/Tomcat or switching servlet engines.

## 27. What If You Need a Valve at Engine or Host Level?

Tomcat supports pipelines at multiple levels:

| Level | Logical scope | Risk of choosing wrong |
|---|---|---|
| Engine | Multiple Hosts/Contexts inside Engine | One Valve affects broadly, including unrelated webapps |
| Host | Contexts on a virtual host | May log or impact multiple WARs |
| Context | One web application | Suitable for app-specific custom instrumentation |
| Wrapper | One Servlet | Narrower, but requires matching API/config |

In typical embedded Spring Boot, `addContextValves` is the most controllable extension point for a single application. For Engine/Host needs, use **extension points supported by that exact Spring Boot/Tomcat version**, such as custom context/server factory lifecycle hooks or direct Tomcat APIs during manual bootstrapping. Do not assume every factory has `addEngineValves` or `addHostValves` with identical names/scopes.

In external Tomcat, container administrators usually own placing Engine/Host/Context Valves in XML and managing permissions. Never let a WAR install a server-wide Valve if that breaks tenant/application isolation.

## 28. Valve Lifecycle Differs from Filter Lifecycle

A Filter attaches to a webapp and receives:

```text
Filter.init()
  → doFilter(...) many times, across threads
  → Filter.destroy()
```

A Valve follows **Tomcat component lifecycle**:

```text
Tomcat pipeline/Container configured
  → Valve attached to pipeline
  → Lifecycle start per implementation
  → invoke(...) many times, across threads
  → Lifecycle stop and release resources
```

If a custom Valve opens a thread pool, TCP connection, or log appender, it must clean them up during the **appropriate Tomcat lifecycle**, rather than expecting `ServletContextListener` to see or close it. Even so, avoid overriding lifecycle callbacks unnecessarily; customizing `startInternal()`/`stopInternal()` and calling `super` must conform strictly to `ValveBase`'s contract in your version.

Never store mutable per-request state in fields on shared Valves/Filters, such as:

```java
// UNSAFE: Valve instance is shared across concurrent requests.
private String currentUser;
private long requestStartedAt;
```

Such fields get overwritten by concurrent requests. Use local variables inside `invoke()`, request attributes, or thread-safe metric structures.

## 29. Custom Valve vs. AccessLogValve: When Not to Write a New One

Tomcat ships `AccessLogValve` to write HTTP access logs with status, bytes, and duration per pattern. In embedded Spring Boot, you can use Boot's access logging support for embedded Tomcat when supported by your version:

```properties
server.tomcat.accesslog.enabled=true
server.tomcat.accesslog.directory=logs
server.tomcat.accesslog.prefix=access.
server.tomcat.accesslog.suffix=.log
server.tomcat.accesslog.pattern=%h %t "%r" %s %b %D
```

Behind a reverse proxy, `%h` may record the proxy IP instead of the real client IP unless `RemoteIpValve`/trusted proxies are configured properly. `%r` can include sensitive query strings; check data classification before enabling that pattern.

If the goal is simply "log request latency and HTTP status", built-in access logs are often sufficient and easier to operate than a custom Valve. If RED/p95 metrics are needed, consider Micrometer/Actuator instrumentation. A custom Valve makes sense only when you genuinely need a **container pipeline** hook with no standard solution.

Do not enable the same access log via built-in config, a custom Valve, and a Filter simultaneously and ingest all three as distinct requests without deduplication.

## 30. RemoteIpValve, Proxy Trust, and Pipeline Order

Behind a load balancer/proxy, Tomcat may observe the peer address as the proxy's address. `RemoteIpValve` can process forwarded headers against a trusted proxy list to determine client IP/scheme.

Key distinctions:

- Client-supplied `X-Forwarded-For` is not trusted evidence.
- The reverse proxy must sanitize/replace forwarded headers per policy.
- Tomcat must know **internal/trusted proxies** before honoring forwarded values.
- URL generation, access logging, and security checks depend on processing order.
- App-layer Filters see request metadata after Valve/Connector processing per actual config.

Never build a custom Valve to "extract real IP" by blindly taking the first element of any `X-Forwarded-For`. If Internet clients can spoof headers, audit and security controls will trust forged sources.

Specific `RemoteIpValve` configuration and Boot properties such as `server.forward-headers-strategy` must be verified against version/topology. Never enable both forwarded-header mechanisms without checking for double rewriting.

## 31. Plain Embedded Tomcat Example Without Spring Boot

For a small application bootstrapping `org.apache.catalina.startup.Tomcat` directly, you can configure the Context directly:

```java
import org.apache.catalina.Context;
import org.apache.catalina.startup.Tomcat;
import org.apache.tomcat.util.descriptor.web.FilterDef;
import org.apache.tomcat.util.descriptor.web.FilterMap;

import java.io.File;

public final class PlainEmbeddedTomcat {

    public static void main(String[] args) throws Exception {
        Tomcat tomcat = new Tomcat();
        tomcat.setBaseDir("./tomcat-work");
        tomcat.setPort(8080);

        // Ensure default Connector exists before start.
        tomcat.getConnector();

        Context context = tomcat.addContext(
            "", new File(".").getAbsolutePath());

        Tomcat.addServlet(
            context, "hello", new HelloServlet());
        context.addServletMappingDecoded("/hello", "hello");

        FilterDef filter = new FilterDef();
        filter.setFilterName("requestId");
        filter.setFilterClass(RequestIdFilter.class.getName());
        filter.setFilter(new RequestIdFilter());
        context.addFilterDef(filter);

        FilterMap mapping = new FilterMap();
        mapping.setFilterName("requestId");
        mapping.addURLPattern("/*");
        mapping.setDispatcher("REQUEST");
        context.addFilterMap(mapping);

        // Listener must be loadable by the Context ClassLoader.
        context.addApplicationListener(
            StartupInfoListener.class.getName());

        context.getPipeline().addValve(
            new SlowDispatchValve(1_000));

        try {
            tomcat.start();
            tomcat.getServer().await();
        } finally {
            tomcat.stop();
            tomcat.destroy();
        }
    }
}
```

This is an **illustrative skeleton**, not a complete buildable project: `HelloServlet` must be a real Servlet; `RequestIdFilter`, `StartupInfoListener`, and `SlowDispatchValve` were defined in earlier sections; matching-version dependencies and runtime classpath must be added. Filesystem permissions, Context `docBase`, classloaders, and lifecycle listeners must be verified in a real environment.

The upside of plain embedding is direct configuration control. The downside is having to build many features Spring Boot normally provides: configuration, dependency injection, graceful shutdown, server lifecycle integration, observability, health checks, and packaging.

## 32. Classloaders: Where Do Filters, Listeners, and Valves Live?

With a Spring Boot embedded executable JAR, Tomcat libraries and application code usually coexist within the Boot launcher's classpath structure per implementation. When a WAR runs on external Tomcat, container/server libraries and webapp `WEB-INF/lib`/`WEB-INF/classes` belong to distinct loader scopes.

Rules:

- A WAR's own Servlet Filters/Listeners normally belong in **web application code**.
- A custom Valve added via a Boot customizer in embedded Tomcat can be packaged with the application artifact against Boot-managed Tomcat dependencies.
- A Valve attached to **container-wide Engine/Host on external Tomcat** must be loaded by a classloader visible to the container; a WAR cannot provide classes directly to the Common loader.
- Never copy `spring-boot-starter-web` or the whole application JAR into `CATALINA_HOME/lib` just so the container sees a Valve.
- Across WAR redeploys, references from container/common threads to old WAR classes can cause classloader leaks.

This is a key reason to **avoid putting application-specific bean dependencies inside a container-wide Valve**. Keep container-level logic small, stable, and decoupled from per-WAR state.

## 33. Multi-Thread Safety and Request-Scoped State

Both Filters and Valves are invoked concurrently across many request threads by a single container instance. Listeners can also receive concurrent callbacks for corresponding events.

Dangerous setup:

```java
public class BrokenFilter implements jakarta.servlet.Filter {
    private String currentRequestId;

    @Override
    public void doFilter(jakarta.servlet.ServletRequest req,
                         jakarta.servlet.ServletResponse res,
                         jakarta.servlet.FilterChain chain)
            throws java.io.IOException, jakarta.servlet.ServletException {
        currentRequestId = java.util.UUID.randomUUID().toString();
        chain.doFilter(req, res);
    }
}
```

Two concurrent requests can overwrite the same `currentRequestId`. Remedies:

- Use **local variables** inside `doFilter()`/`invoke()`.
- Use `request.setAttribute()` for request-bound data, accounting for async dispatches.
- When using MDC/`ThreadLocal`, remove them in `finally` and propagate properly across async boundaries.
- Use `AtomicLong`/Micrometer counters for shared metrics; never use unsynchronized plain fields.
- Never hold `Connection`, `HttpSession`, file uploads, or request bodies long-term on a Filter/Valve instance.

Do not assume `@Component` singleton scope means Servlet requests run one at a time.

## 34. Resource Management in init/destroy: Right Owner, Right Scope

A Filter or Listener may need auxiliary resources such as an in-memory cache, background scheduler, or metrics registry. Know clearly **who creates and who closes** them.

| Resource | Clear owner | Where to clean up? |
|---|---|---|
| Spring-managed JDBC `DataSource` | Spring bean/factory | Spring bean destroy lifecycle |
| Tomcat-managed JNDI `DataSource` | Tomcat Context/container | Container shutdown/resource lifecycle |
| Executor created by a `Filter` | Filter | `destroy()` with bounded timeout/shutdown |
| Listener storing only `Instant` in `ServletContext` | `ServletContext` | `contextDestroyed()` |
| Resource opened by a Valve | Valve/container owner | Tomcat lifecycle stop/cleanup |
| Boot's Micrometer `MeterRegistry` | Spring | Spring-managed lifecycle |
| `ThreadLocal` request ID | Request processing scope | `finally { remove(); }` |

If `Filter.destroy()` closes a `DataSource` shared by Controllers, in-flight requests can fail and the pool closes prematurely. Conversely, if a Filter spawns its own thread and never stops it, the classloader/application may fail to unload after redeploy.

In an embedded JAR, the entire process usually exits with the app, yet **cleanup must still never be skipped**: graceful shutdown, integration tests, devtools reloads, and multiple `ApplicationContext`s in one JVM will still expose leaks.

## 35. Graceful Shutdown and In-Flight Requests

When Tomcat receives a stop signal:

1. The platform/gateway should stop routing new requests to the node (readiness/draining).
2. Tomcat begins its shutdown procedure per embedded server implementation and version.
3. In-flight requests are given time to complete under the graceful shutdown policy.
4. Servlets/Filters/Listeners/Valves and Spring beans are destroyed per lifecycle ownership.
5. Connections, background tasks, and buffers are released.

However, **there is no absolute callback order guaranteed across every Spring, Servlet, and Tomcat object**. For long-running tasks, design timeouts, cancellation, idempotency, durable queues, or resume mechanisms. A `contextDestroyed()` method cannot rescue uncommitted transactions when the JVM is killed.

With Spring Boot embedded on supported versions, properties like these can be used:

```properties
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=30s
```

These properties must be verified on your exact Spring Boot/Tomcat version. They do not replace load balancer readiness, downstream deadlines, task timeouts, or signal handling in Docker/Kubernetes/systemd.

## 36. Filters, Listeners, and Valves with WebSockets

WebSockets start with an HTTP handshake/Upgrade, yet after upgrading succeeds, **WebSocket message frames do not pass through the Servlet `FilterChain` like new HTTP requests**.

Consequences:

- A Filter can participate in the handshake request per mapping, but is not invoked per message.
- A Valve can observe the HTTP upgrade pipeline, not instrument every WebSocket message automatically.
- WebSocket session lifecycles under `jakarta.websocket` need their own instrumentation and timeouts.
- A Filter logging response duration at the end of `doFilter()` does not reflect total WebSocket connection duration.
- Message-level authorization cannot be inferred from a one-time handshake Filter check if permissions can change while the connection stays open.

For connection counts, message rates, backpressure, and close codes, use WebSocket endpoint/server container instrumentation rather than expecting Filters per frame.

## 37. Error Handling: Avoid Writing Responses Twice

A Filter can block a request:

```java
if (!allowed) {
    ((jakarta.servlet.http.HttpServletResponse) response)
        .sendError(403);
    return;
}
chain.doFilter(request, response);
```

However:

- If the response is already committed, `sendError()` may no longer be valid.
- An `ERROR` dispatch can run another Filter or this same Filter if mapped to `ERROR`.
- A Listener/Valve should not attempt to "patch" the response body at an unsafe stage.
- Controllers with `@ControllerAdvice` or container error pages may run their own error flow.
- If a Filter wraps the response without flushing, async/error paths need extra care.

Log where final status is known, or use access logs/metrics built for Servlet async. Never log passwords, raw auth headers, session IDs, request bodies, or stack traces containing PII into general logs.

## 38. Testing: MockMvc Is Not Enough to Verify a Real Valve

You can unit-test a Filter with mocked `ServletRequest`, `ServletResponse`, and `FilterChain`. Yet behaviors like:

- `TomcatServletWebServerFactory.addContextValves()`.
- Tomcat MBeans and Connector-specific processing.
- Actual `AsyncContext` redispatches.
- Container-driven `ERROR` dispatches.
- `ServletContext` Listener startup/shutdown.
- Servlet annotation scanning and actual Filter mapping order.

require running a **real embedded Tomcat** in integration tests. In Spring Boot, one option is:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.web.client.RestClient;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class RequestIdIntegrationTest {

    @LocalServerPort
    int port;

    @Test
    void responseHasServerGeneratedRequestId() {
        var client = RestClient.create(
            "http://127.0.0.1:" + port);

        var response = client.get()
            .uri("/api/status")
            .retrieve()
            .toBodilessEntity();

        assertThat(response.getHeaders()
            .getFirst("X-Request-ID"))
            .isNotBlank();
    }
}
```

This test assumes `/api/status` exists and the project has matching test dependencies. It verifies the Filter on a real request path; testing order/lifecycle/async and Valves requires additional assertions, log capture, or observable metrics.

**Do not use `@SpringBootTest(webEnvironment=MOCK)` or `@WebMvcTest` alone to claim a Tomcat Valve is installed in the real pipeline**.

## 39. Test Matrix for Order and Dispatchers

| Scenario | What to verify |
|---|---|
| Normal HTTP GET | Filter runs exactly once per `REQUEST` mapping |
| Filter blocks request | Servlet is not invoked; expected response status |
| Two Filters | `before`/`after` ordering matches actual chain |
| Servlet throws exception | `ERROR` dispatch and handling do not write twice |
| Async Servlet | No `IllegalStateException` from `asyncSupported` |
| `AsyncContext.dispatch` | `ASYNC`-mapped Filter re-runs; no unintended duplicate metrics |
| Client disconnect | No log storm, no retained request buffers |
| Context startup | `ServletContextListener` initializes and state is ready |
| Context shutdown/redeploy | Listener/Filter cleanup; no leaked executor threads |
| Custom Context Valve | `invoke()` runs on real requests |
| WebSocket Upgrade | Do not expect Filter execution per WebSocket frame |
| 2 Tomcat instances | No cross-JVM static singletons; per-node callbacks |
| Proxy forwarded headers | Client IP/scheme trusted only from trusted proxies |
| Security integration | Correlation Filter does not bypass Spring Security |
| WAR on external Tomcat | Boot embedded customizer not mistaken for container config |

Prefer a test endpoint exposing non-sensitive state or incrementing counters over logging full request payloads to verify execution.

## 40. Troubleshooting When a Filter Does Not Run or Runs Twice

| Symptom | Common cause | Check |
|---|---|---|
| Filter does not run | Wrong URL pattern, not scanned, bean unregistered | `RegistrationBean`, Context path, routes |
| Filter runs twice | Simultaneous `@Component`, `@WebFilter`, or `RegistrationBean` | Check all registration paths |
| Filter runs unexpectedly on `ERROR` dispatch | Dispatcher mapping includes `ERROR` | `DispatcherType` and error pages |
| Async request throws `IllegalStateException` | Filter/Servlet lacks `asyncSupported` | Mappings and flags on all components |
| MDC missing in async callback | `ThreadLocal` does not cross threads automatically | Context propagation, cleanup |
| Controller cannot read body | Filter already consumed request stream | Wrapper/`ContentCaching` policy |
| Order wrong relative to security | Servlet filter order vs. `SecurityFilterChain` order | Inspect live filter chain |
| Header missing | Unmatched route, committed response, proxy stripped it | Test direct Tomcat vs. through proxy |
| Filter init fails on startup | Unready dependency, `init()` throws exception | Startup logs/lifecycle |
| Heap grows after redeploy | Executor/`ThreadLocal`/Appender leak | Thread dump, classloader, cleanup |
| Filter runs on health/metrics unexpectedly | Mapped to `/*` | Restrict URL patterns/dispatchers |
| Multiple request IDs present | Both proxy and Filter generate inconsistently | Trust/sanitization strategy |

First verify the request reached **the right Context**, then inspect active filter mappings and dispatcher types. Never edit every `RegistrationBean` and `web.xml` simultaneously without evidence.

## 41. Troubleshooting When a Listener or Valve Does Not Run

| Symptom | Hypothesis | Verification |
|---|---|---|
| `contextInitialized()` does not run | Listener unregistered/wrong scan scope | Boot registration, annotation scope, startup logs |
| Listener runs twice | Annotation + registration bean | Use only one path |
| Listener initializes too early | Spring beans not ready at callback time | Fix lifecycle/DI ownership |
| Listener runs on every deploy | Expected `ServletContext` lifecycle behavior | Do not mistake for one-time cluster setup |
| `contextDestroyed()` missing on `kill -9` | Non-graceful JVM kill | OS events, shutdown policy |
| Custom Valve does not run | App does not use embedded Tomcat or factory customizer not called | Web server type, context pipeline |
| Valve runs on wrong app | Attached to Engine/Host instead of Context | Container pipeline location |
| Valve logs wrong async duration | Measures dispatch rather than logical completion | `AsyncListener`/access log |
| `ClassNotFoundException` for custom Valve | JAR/classloader mismatch | WAR vs. embedded, Common loader |
| Tomcat version upgrade fails compile | Internal Tomcat API changed | Dependency BOM, release notes |
| Wrong proxy IP | Misconfigured `RemoteIpValve`/trusted-proxy policy | Header sanitation and valve config |

Never try forcing a WAR's Valve into the Common loader by copying all WAR JARs into Tomcat `lib`. Establish proper ownership and deployment models instead.

## 42. Lifecycle Monitoring and Performance Impact

Useful metrics:

- HTTP request counts by status/method/route template.
- p95/p99 latency and active in-flight requests.
- Filter rejections and errors by low-cardinality error types.
- Async timeouts, completions/errors, and task queue backlogs.
- Tomcat current/busy threads, connections, and request errors.
- `ServletContext` start/stop counts and startup failure counts.
- Session creations/expirations and active sessions when using Listeners/Managers.
- Valve slow dispatch counts and duration distributions (if genuinely needed).
- JVM heap, classloader counts, and threads after redeploys.

Use `Micrometer/Actuator` or an appropriate metrics framework when Spring Boot supports it. Never create a Counter per request ID, user ID, raw URI, or session ID.

If a custom Valve/Filter logs every request at INFO level, at 1,000 req/s it can generate massive log volume, consume CPU/IO, and defeat monitoring goals. Prefer sampling/aggregated metrics or `AccessLogValve` with retention policies.

## 43. Security When Adding Extensions to Embedded Tomcat

Controls to enforce:

1. **Least privilege:** custom Valve code can execute at the container layer; trust only verified artifacts.
2. **Input trust:** request headers, paths, and query strings are untrusted data.
3. **Proxy trust:** never accept forwarded client IP/scheme from arbitrary sources.
4. **Secrets:** never log `Authorization`, `Cookie`, `JSESSIONID`, passwords, or JDBC credentials.
5. **Error handling:** never return stack traces or container internals in public responses.
6. **Security order:** never disable/bypass Spring Security `FilterChain` via custom Filters.
7. **Authentication/authorization:** rely on standard security mechanisms, not just a Valve injecting a header.
8. **Thread safety:** avoid shared mutable fields in Valves/Filters.
9. **Classloader isolation:** never retain old webapp objects in container/common static singletons after redeploy.
10. **Resource budgets:** bound I/O times and queues in extension code to avoid stalling Tomcat workers.
11. **Dependency hygiene:** pin versions via Spring Boot BOM and patch CVEs.
12. **Deployment consistency:** never apply configs to one node while omitting others.
13. **WebSocket/async:** protect all protocols and dispatches at the proper extension points.
14. **Audit:** record who modified registration/order and why, and re-test in staging.

Extension code on the hot path of every request must be carefully reviewed and benchmarked; a blocking logging Filter calling an external HTTP endpoint can trigger a cascading failure by itself.

## 44. Hands-On Exercise: Filter + Listener + Valve on Embedded Spring Boot

**Goal:** build an executable Spring Boot web service with all three extension points, verifying the request path and shutdown without duplicate registrations.

### Phase A: Initialization

1. Create a Spring Boot 3.x application using `spring-boot-starter-web` and embedded Tomcat.
2. Define route `GET /api/status` returning HTTP 200 and a short status payload.
3. Add `RequestIdFilter` and register it **only via** `FilterRegistrationBean` at `/api/*`.
4. Add `StartupInfoListener` and register it **only via** `ServletListenerRegistrationBean`.
5. Add `SlowDispatchValve` via `WebServerFactoryCustomizer<TomcatServletWebServerFactory>`.
6. Ensure no duplicate annotations or auto-registered filter beans perform the same function.

### Phase B: Observation

7. Start from the executable JAR, verifying the Context initialized log and Connector listening on the right port.
8. Call `GET /api/status` and verify `X-Request-ID` is server-generated.
9. Call a URL not matching `/api/*` to observe distinct Filter mapping.
10. Simulate slow processing in **staging** so the Valve logs a slow dispatch.
11. Create a controlled 500 error endpoint and observe `ERROR` dispatch; ensure the Filter does not write the response twice.
12. If an async Servlet is present, test `DispatcherType.ASYNC` and `asyncSupported`.
13. Inspect Tomcat access logs or Micrometer metrics to distinguish dispatch timing from full HTTP response duration.

### Phase C: Lifecycle and Cleanup

14. Stop the application normally; verify Context destroyed and no leftover background threads created by extensions.
15. Restart the app and verify Filter/Listener/Valve register only the expected number of times per Context lifecycle.
16. Run an integration test with `RANDOM_PORT` instead of MockMvc alone.
17. When changing Spring Boot versions, re-verify compilation/runtime of the Tomcat-specific Valve API.
18. Compare against a test WAR on external Tomcat to verify the embedded factory customizer does not affect external servers.

### Outcomes to Record

- Filter executes for matching routes without duplication.
- Listener follows Context lifecycle and is not mistaken for a cluster-wide one-time job.
- Valve executes in the Context pipeline and measures dispatch timing accurately.
- Async/error dispatches do not produce duplicate responses/metrics.
- No leaked executors, threads, pools, or classloader references remain after stop.
- Security chain, proxy trust, and endpoint exposure policies remain intact.

All load tests, fault injections, and restarts should happen in an authorized staging environment without impacting production.

## 45. Production Checklist: Filters, Listeners, and Valves by Lifecycle

- [ ] Clearly distinguished whether the requirement belongs to a Filter, Listener, Valve, or Spring bean lifecycle.
- [ ] Preferred standard Jakarta Servlet Filters/Listeners over custom Tomcat Valves where possible.
- [ ] Identified whether the app runs as an embedded JAR or a WAR inside external Tomcat.
- [ ] `TomcatServletWebServerFactory` customizer applied only to embedded servers.
- [ ] Valves attached at the proper Context/Host/Engine scope without affecting unrelated webapps.
- [ ] **Single registration path** per Filter/Listener to prevent double execution.
- [ ] URL mappings, dispatcher types, and Filter ordering tested end-to-end.
- [ ] `asyncSupported` matches async Servlet paths, not confused with `ASYNC` dispatcher mapping.
- [ ] `ERROR`/`FORWARD`/`INCLUDE`/`ASYNC` redispatches handled idempotently when applicable.
- [ ] Filters call `chain.doFilter()` exactly once or intentionally short-circuit with an error.
- [ ] No unbounded request body reading or logging of tokens/PII inside Filters.
- [ ] Auth/authorization integrated properly with Spring Security chain/order.
- [ ] Listeners do not block Context startup with unbounded I/O or cluster-wide tasks.
- [ ] `ContextListener` and Spring bean lifecycles have clear ownership and cleanup.
- [ ] Filters/Valves hold no mutable per-request state in instance fields.
- [ ] `ThreadLocal`/MDC cleanup and async propagation verified.
- [ ] Servlet async completion/timeout measured by full lifecycle rather than single dispatch.
- [ ] WebSocket message-level metrics/security handled at the WebSocket layer.
- [ ] Built-in `AccessLogValve`/`RemoteIpValve` preferred when they meet needs.
- [ ] Forwarded headers trusted only from authenticated/sanitized proxies.
- [ ] Custom Valves do not broaden untrusted code execution privileges inside the container.
- [ ] Tomcat/Jakarta dependencies pinned to runtime version without mixing `javax.servlet`/`jakarta.servlet`.
- [ ] Monitoring covers p95/5xx, filter errors, Tomcat threads, listeners, and lifecycle shutdown.
- [ ] Log volume bounded; no high-cardinality metric labels.
- [ ] `ContextListener` not used for non-idempotent business side effects across every node.
- [ ] Shutdown/drain enforces timeouts and cleans executors/connections per owner.
- [ ] Redeploys/restarts do not duplicate listeners, leak threads, or leak memory.
- [ ] Integration tests run real Tomcat, not MockMvc alone.
- [ ] Startup failures, error dispatches, async dispatches, and proxy topologies tested.
- [ ] Canary/rollback plans exist for Filter order and Valve pipeline changes.
- [ ] All cluster nodes run compatible extension configurations.
- [ ] Tomcat version upgrades re-verify internal Valve APIs.

**Filters follow a web application's HTTP processing chain, Listeners react to `ServletContext`/request/session lifecycle events, and Valves follow Tomcat's internal pipeline.** With embedded Tomcat, Spring Boot provides registration points such as `FilterRegistrationBean`, `ServletListenerRegistrationBean`, and `WebServerFactoryCustomizer<TomcatServletWebServerFactory>`; pure Java embedding uses `Context`/`FilterDef`/`FilterMap`/`Valve` APIs. Choosing the right extension point, registering before Context startup, controlling order/async/security, cleaning up resources per owner, and testing on real embedded Tomcat are the foundations for safely extending the servlet container in production.
