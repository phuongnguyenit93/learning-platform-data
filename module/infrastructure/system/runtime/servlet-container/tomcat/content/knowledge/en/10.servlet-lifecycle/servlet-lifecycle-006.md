# Filters, FilterConfig, and Ordering

A Filter is a Servlet API component in the request/response processing chain. Filters can inspect or modify requests before a Servlet is called, continue processing responses after the Servlet returns, or terminate a request early without invoking subsequent components. Common uses include setting encoding, authentication, authorization, CORS, logging, correlation IDs, compression, and request validation.

`FilterConfig` is the configuration object passed by the Servlet container to a Filter during initialization. It provides the Filter name, its init parameters, and `ServletContext`. The order in which Filters apply depends on the mappings matching the request; in `web.xml`, the order of `filter-mapping` elements dictates the order Filters enter the chain. Therefore, distinguish between Filter declaration order and Filter mapping order.

## 1. Where do Filters sit in the processing flow?

When a request matches one or more Filter mappings, Tomcat constructs a processing chain containing those Filters leading to the target Servlet. Each Filter receives `ServletRequest`, `ServletResponse`, and `FilterChain`. A Filter can perform work before calling `chain.doFilter()`, pass control to the next Filter or Servlet, and resume work after that call returns.

```mermaid
flowchart TD
    A[Client sends request] --> B[Tomcat selects Context and Servlet mapping]
    B --> C[Filter 1: request preprocessing]
    C --> D[Filter 2: authentication]
    D --> E[Filter 3: authorization]
    E --> F[Filter 4: audit / metrics]
    F --> G[Servlet handles request]
    G --> H[Filter 4 processes response]
    H --> I[Filter 3 processes response]
    I --> J[Filter 2 processes response]
    J --> K[Filter 1 processes response]
    K --> L[Tomcat returns response to client]
```

For example, Filter A calls `chain.doFilter()`, Filter B calls next, and then the Servlet processes the request. When the Servlet returns, execution unwinds in reverse: Filter B's code after `chain.doFilter()` runs first, followed by Filter A's code after its chain call. This mechanism is commonly called nested invocation or the Filter chain call stack.

A Filter is not a Servlet and does not require its own URL mapping like a Servlet. It is registered in the web application and applied by the container based on URL patterns, servlet names, and dispatcher types.

## 2. Core interfaces

### 2.1. `Filter`

`jakarta.servlet.Filter` defines the lifecycle and processing hook of a Filter. In applications using legacy Servlet APIs, the corresponding package is `javax.servlet.Filter`.

Main methods:

| Method | Role |
|---|---|
| `init(FilterConfig filterConfig)` | Called once by the container when initializing the Filter to receive config and prepare resources |
| `doFilter(ServletRequest request, ServletResponse response, FilterChain chain)` | Invoked for each request/dispatch matching the Filter's mapping |
| `destroy()` | Called when the container removes the Filter from service so it can release resources |

Filters can be declared directly by implementing `Filter`, or by extending `HttpFilter` in supported Servlet versions to receive HTTP-typed parameters out of the box. When writing a generic `Filter`, cast request/response safely with type checks if logic depends on HTTP.

### 2.2. `FilterConfig`

`FilterConfig` represents the initialization configuration of a specific Filter. Common methods:

| Method | Meaning |
|---|---|
| `getFilterName()` | Retrieves the registered Filter name |
| `getServletContext()` | Retrieves the web application's `ServletContext` |
| `getInitParameter(name)` | Retrieves an init parameter value by name |
| `getInitParameterNames()` | Retrieves the enumeration of init parameter names |

`FilterConfig` is not per-request configuration. It is provided during Filter initialization; init parameters are typically read in `init()` and stored in immutable fields for use across subsequent requests.

### 2.3. `FilterChain`

`FilterChain` enables a Filter to pass the request and response to the next Filter or the target resource. `doFilter()` is typically called exactly once along each normal processing path.

- Calling `chain.doFilter(request, response)`: continues the processing chain.
- Omitting `chain.doFilter(...)`: the Filter short-circuits the current chain, for example returning 401/403 or 413.
- Calling it after the response is committed or calling it multiple times unintentionally can cause errors, invalid responses, or unpredictable behavior.

A Filter can wrap requests/responses using wrappers to alter how the Servlet sees data—for instance, adding headers, caching request bodies, or wrapping output streams. Wrappers must adhere to the Servlet API contract and avoid consuming the body before downstream components need to read it.

## 3. Filter lifecycle

Within a web application, the container instantiates Filters according to registration configuration and invokes `init()` before the Filter is used. Afterward, many requests can traverse the same Filter instance concurrently. When the Context stops or the Filter is taken out of service, the container calls `destroy()` to release resources.

```mermaid
stateDiagram-v2
    [*] --> Registered
    Registered --> Initializing
    Initializing --> Active: init() succeeds
    Active --> Active: doFilter() for requests/dispatches
    Active --> Destroying: Context stops / Filter removed
    Destroying --> Destroyed: destroy()
    Destroyed --> [*]
```

General sequence:

1. Tomcat reads the deployment descriptor, annotations, and applicable programmatic registrations.
2. The container creates Filter instances per their registrations.
3. The container creates `FilterConfig` and calls `init()`.
4. The Filter processes requests/dispatches matching its mappings.
5. When the application stops or the Filter is removed, the container calls `destroy()`.

`init()` does not run per request. `destroy()` does not run after each request either. Do not place request-specific logic inside `init()` or `destroy()`.

Example Filter reading configuration in `init()`:

```java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.FilterConfig;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import java.io.IOException;

public class HeaderFilter implements Filter {
    private String headerName;
    private String headerValue;

    @Override
    public void init(FilterConfig config) throws ServletException {
        headerName = config.getInitParameter("headerName");
        headerValue = config.getInitParameter("headerValue");

        if (headerName == null || headerName.isBlank()) {
            throw new ServletException("headerName is required");
        }
        if (headerValue == null) {
            headerValue = "enabled";
        }
    }

    @Override
    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {
        // HTTP-specific implementation may cast to HttpServletResponse.
        chain.doFilter(request, response);
    }

    @Override
    public void destroy() {
        // Close resources created by this Filter, if any.
    }
}
```

This example illustrates reading configuration; if the Filter needs to add an HTTP header, cast to `HttpServletResponse` and call `setHeader()` before the response is committed. Configuration fields set in `init()` should remain read-only afterward so concurrent requests can safely use them.

## 4. Configuring init parameters via `web.xml`

In the deployment descriptor, `<filter>` declares the Filter and its init parameters. `<filter-mapping>` specifies which requests pass through the Filter.

```xml
<filter>
    <filter-name>headerFilter</filter-name>
    <filter-class>com.example.web.HeaderFilter</filter-class>
    <init-param>
        <param-name>headerName</param-name>
        <param-value>X-App-Mode</param-value>
    </init-param>
    <init-param>
        <param-name>headerValue</param-name>
        <param-value>production</param-value>
    </init-param>
</filter>

<filter-mapping>
    <filter-name>headerFilter</filter-name>
    <url-pattern>/*</url-pattern>
</filter-mapping>
```

In `init()`, the Filter reads `headerName` and `headerValue` via `FilterConfig`. Init parameter values are configuration at the Filter registration level, shared across all requests handled by that Filter instance within the web application.

The `filter-name` in the mapping must match a declared Filter name. If a mapping points to a non-existent name, the deployment descriptor may be invalid and fail to deploy.

## 5. Configuring Filters with the `@WebFilter` annotation

The Servlet API supports the `@WebFilter` annotation to register Filters without declaring classes in `web.xml`:

```java
import jakarta.servlet.DispatcherType;
import jakarta.servlet.annotation.WebFilter;
import jakarta.servlet.annotation.WebInitParam;
import jakarta.servlet.Filter;

@WebFilter(
    filterName = "auditFilter",
    urlPatterns = {"/api/*"},
    dispatcherTypes = {DispatcherType.REQUEST},
    asyncSupported = true,
    initParams = {
        @WebInitParam(name = "includePath", value = "true")
    }
)
public class AuditFilter implements Filter {
    // init(), doFilter(), destroy()
}
```

Key attributes:

| Attribute | Meaning |
|---|---|
| `filterName` | Registration name of the Filter |
| `urlPatterns` | URL patterns to which the Filter applies |
| `servletNames` | Servlet names to which the Filter applies |
| `dispatcherTypes` | Dispatch types handled by the Filter |
| `asyncSupported` | Declares whether the Filter supports async processing |
| `initParams` | Initialization values as `WebInitParam` entries |

If both `urlPatterns` and `servletNames` are declared, the Filter applies according to the corresponding mappings. Choose explicit mappings to avoid running a Filter across unintended request paths.

Annotations do not provide an `order` attribute to sort Filters by an arbitrary sequence number. Do not rely on class scanning order or JAR entry order to infer Filter ordering. Whenever order is a business or security requirement, declare mappings explicitly in `web.xml` or use intentional programmatic registration.

Annotation scanning also depends on application metadata configuration. If `web.xml` sets `metadata-complete="true"`, the container ignores certain annotation metadata per Servlet rules; inspect the descriptor before assuming `@WebFilter` was registered.

## 6. Filter ordering in `web.xml`

This is the most critical rule when multiple Filters match a single request: the order of `<filter-mapping>` elements in the deployment descriptor determines the order Filters execute in the chain. The order of `<filter>` declaration elements—which only define classes and init parameters—does not control chain ordering.

Example:

```xml
<filter>
    <filter-name>requestIdFilter</filter-name>
    <filter-class>com.example.RequestIdFilter</filter-class>
</filter>
<filter>
    <filter-name>encodingFilter</filter-name>
    <filter-class>com.example.EncodingFilter</filter-class>
</filter>
<filter>
    <filter-name>authenticationFilter</filter-name>
    <filter-class>com.example.AuthenticationFilter</filter-class>
</filter>
<filter>
    <filter-name>authorizationFilter</filter-name>
    <filter-class>com.example.AuthorizationFilter</filter-class>
</filter>

<filter-mapping>
    <filter-name>requestIdFilter</filter-name>
    <url-pattern>/*</url-pattern>
</filter-mapping>
<filter-mapping>
    <filter-name>encodingFilter</filter-name>
    <url-pattern>/*</url-pattern>
</filter-mapping>
<filter-mapping>
    <filter-name>authenticationFilter</filter-name>
    <url-pattern>/api/*</url-pattern>
</filter-mapping>
<filter-mapping>
    <filter-name>authorizationFilter</filter-name>
    <url-pattern>/api/*</url-pattern>
</filter-mapping>
```

For a `/api/orders` request, assuming all mappings match with the same dispatcher type, the entry order into the chain is:

1. `requestIdFilter`
2. `encodingFilter`
3. `authenticationFilter`
4. `authorizationFilter`
5. Target Servlet

During response handling, code after `chain.doFilter()` runs in reverse order. If the request is `/health`, the two Filters mapped to `/api/*` do not participate in the chain.

If one Filter has multiple mappings, design it carefully so it does not accidentally execute the same logic twice across different dispatches or mappings. Avoid duplicating broad `/*` mappings in multiple places unless you clearly understand the final composed order.

## 7. Ordering URL pattern and servlet name mappings

Filters can be mapped by URL pattern or by Servlet name. Example:

```xml
<filter-mapping>
    <filter-name>allRequestFilter</filter-name>
    <url-pattern>/*</url-pattern>
</filter-mapping>

<filter-mapping>
    <filter-name>reportOnlyFilter</filter-name>
    <servlet-name>ReportServlet</servlet-name>
</filter-mapping>
```

URL pattern mappings fit path-based rules like `/api/*`, `/admin/*`, or `/*`. Servlet name mappings fit targeting a specific Servlet regardless of which URL patterns map to that Servlet.

Within a `<filter-mapping>` element, URL patterns or servlet names can be declared as supported by the Servlet schema. When a request matches multiple mappings, those mappings are evaluated in descriptor declaration order. Therefore, when exact order matters, place mapping elements in the intended order and inspect mappings originating from fragments or programmatic registrations.

Do not confuse a Filter's URL pattern with a Servlet's URL pattern. Filter mapping only decides whether a Filter joins the chain; Servlet mapping still determines the target Servlet resource.

## 8. Dispatcher types: REQUEST, FORWARD, INCLUDE, ERROR, and ASYNC

A request may traverse the container multiple times under different dispatch types. Filter mappings can restrict which dispatch types a Filter handles.

| Dispatcher type | When does it occur? | Example Filter usage |
|---|---|---|
| `REQUEST` | Initial request from client entering the application | Authentication, request ID, CORS, ingress logging |
| `FORWARD` | Request forwarded via `RequestDispatcher.forward()` | Permission checks or instrumentation for forwarded resources |
| `INCLUDE` | Resource inserted into response via `include()` | Logging or logic control during includes |
| `ERROR` | Container dispatches to an error page after an error | Error logging, correlation, and error page handling |
| `ASYNC` | Async processing dispatches back through the container | Context propagation, logging, or checks on async dispatches |

If no dispatcher type is declared in `web.xml`, the mapping defaults to `REQUEST`. The `@WebFilter` annotation also defaults to `REQUEST` when unspecified.

Example Filter configured for initial requests and error dispatches:

```xml
<filter-mapping>
    <filter-name>auditFilter</filter-name>
    <url-pattern>/*</url-pattern>
    <dispatcher>REQUEST</dispatcher>
    <dispatcher>ERROR</dispatcher>
</filter-mapping>
```

If a Filter is mapped only to `REQUEST`, it will not automatically re-run when a request is forwarded, included, error-dispatched, or async-dispatched. Select dispatcher types intentionally to avoid missed checks or duplicate logging.

## 9. Registering Filters programmatically via the Servlet API

Applications can register Filters during `ServletContext` initialization via `ServletContext.addFilter()`. This is commonly done inside `ServletContextListener.contextInitialized()` or `ServletContainerInitializer.onStartup()`.

Example:

```java
import jakarta.servlet.DispatcherType;
import jakarta.servlet.FilterRegistration;
import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import java.util.EnumSet;

public class AppInitializer implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ServletContext context = event.getServletContext();

        FilterRegistration.Dynamic registration = context.addFilter(
                "requestIdFilter", RequestIdFilter.class);

        if (registration == null) {
            throw new IllegalStateException("Filter registration already exists");
        }

        registration.setAsyncSupported(true);
        registration.addMappingForUrlPatterns(
                EnumSet.of(DispatcherType.REQUEST),
                false,
                "/*");
    }
}
```

The boolean parameter `isMatchAfter` in `addMappingForUrlPatterns()` controls the programmatic mapping's position relative to mappings declared in the descriptor:

- `false`: adds the mapping before descriptor-declared mappings.
- `true`: adds the mapping after descriptor-declared mappings.

This provides relative ordering against descriptor mappings, not a global priority number modifiable after startup. Registration must occur during the startup phase permitted by the Servlet API; Filters cannot be arbitrarily added once the Context finishes initialization.

`addFilter()` may return `null` if the Filter name is already registered under specification rules. Check the return value rather than assuming registration always succeeds. Mappings can conflict or be invalid; verify state and startup logs.

## 10. Web fragments and ordering from libraries

An application can include `web-fragment.xml` inside libraries under `WEB-INF/lib`. Fragments allow libraries to declare Servlets, Filters, listeners, and mappings. When multiple fragments exist, metadata merging order can influence Filter mapping order.

Applications can control fragment order using `<absolute-ordering>` in `web.xml`, or use `<ordering>` inside a fragment to declare relative relationships per Servlet rules. Without explicit ordering configuration, never rely on JAR filenames or the order libraries were copied into `WEB-INF/lib`.

Example `absolute-ordering` structure:

```xml
<absolute-ordering>
    <name>security-fragment</name>
    <name>observability-fragment</name>
    <others />
</absolute-ordering>
```

Names inside `<name>` must match declared fragment names. `<others />` represents the placement of remaining fragments under absolute ordering rules. Actual configuration must comply with the schema and ordering rules of the Servlet version in use.

When a Filter comes from a library, inspect `web.xml`, all fragments, and programmatic registrations to determine the final chain. Reading only the main `web.xml` is often insufficient to explain runtime ordering.

## 11. Designing Filter order by responsibility

Proper ordering depends on each Filter's goal. A common chain:

| Suggested order | Filter | Rationale |
|---:|---|---|
| 1 | Request ID / correlation | Attach correlation ID early so both error logs and responses can reference it |
| 2 | CORS / preflight | Handle cross-origin policy and OPTIONS before certain authentication checks |
| 3 | Character encoding | Set encoding before reading parameters/bodies in ways that lock encoding |
| 4 | Authentication | Verify identity from trusted credentials |
| 5 | Authorization / tenant context | Enforce permissions and establish authenticated context |
| 6 | Audit / metrics | Record processing outcome, duration, and response status |

This is only a reference pattern. CORS often needs to run before authentication to handle preflight requests, though exact policies depend on architecture and security requirements. Encoding must run before components read request parameters or bodies. Auditing may need to start before authentication to record rejected requests, then log outcomes after the chain completes.

Do not place a Filter solely because its name sounds "first" or "last." Identify what data it consumes, what data it produces, its dependencies, and whether it needs to observe downstream exceptions or final responses.

## 12. Example logging Filter with `try/finally`

A Filter measuring processing time can log before and after invoking the chain:

```java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;

public class TimingFilter implements Filter {

    @Override
    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {

        long started = System.nanoTime();
        HttpServletRequest httpRequest = (HttpServletRequest) request;

        try {
            chain.doFilter(request, response);
        } finally {
            long elapsedNanos = System.nanoTime() - started;
            // Log method, path, duration and safe correlation metadata.
            // Do not log passwords, authorization headers or request bodies.
        }
    }
}
```

`finally` ensures timing runs even if a downstream Filter or Servlet throws an exception. If you need to log the HTTP status, you can read it from `HttpServletResponse` after the chain, keeping in mind that the response might already be committed and exceptions might trigger an error dispatch afterward.

Do not log full query strings, headers, or bodies by default. They may contain tokens, personal data, or sensitive business payloads. Use an attribute allowlist and mask sensitive data.

## 13. Filters can short-circuit requests without calling the chain

Filters often enforce authentication or rate limits. If conditions fail, a Filter can send a response directly and omit calling `chain.doFilter()`.

Simple condition check example:

```java
public void doFilter(ServletRequest request,
                     ServletResponse response,
                     FilterChain chain)
        throws IOException, ServletException {

    HttpServletRequest httpRequest = (HttpServletRequest) request;
    HttpServletResponse httpResponse = (HttpServletResponse) response;

    if (!isRequestAllowed(httpRequest)) {
        httpResponse.sendError(HttpServletResponse.SC_FORBIDDEN);
        return;
    }

    chain.doFilter(request, response);
}
```

When a Filter blocks a request, downstream Filters and the target Servlet are not invoked in that chain. Upstream Filters still execute their post-`chain.doFilter()` logic once control returns to them.

Do not implement custom authentication simply by checking an arbitrary header without verifying signatures, sessions, or trusted credentials. In production applications, prefer container-managed security or properly configured security frameworks.

## 14. Async processing and `asyncSupported`

Servlet asynchronous processing allows a request to continue after the initial thread returns. If a Servlet calls `request.startAsync()`, all Filters participating in that request chain and the Servlet must declare async support per Servlet rules; if any component does not support async, `startAsync()` can fail with `IllegalStateException`.

In `web.xml`:

```xml
<filter>
    <filter-name>asyncAwareFilter</filter-name>
    <filter-class>com.example.AsyncAwareFilter</filter-class>
    <async-supported>true</async-supported>
</filter>
```

With annotations, set `asyncSupported = true` on `@WebFilter`. With programmatic registration, call `registration.setAsyncSupported(true)`.

For a Filter to execute during an async dispatch, add `DispatcherType.ASYNC` to its mapping. `asyncSupported=true` and `ASYNC` mapping are two distinct concepts:

- `asyncSupported` determines whether the Filter permits the request to enter async processing.
- Dispatcher mapping `ASYNC` determines whether the Filter is re-invoked when the container performs an async dispatch.

A Filter does not automatically re-run merely because a background task continues processing. Only dispatches passing through the container with matching dispatcher types apply the corresponding Filter mappings. `ThreadLocal`, MDC, and security contexts also do not automatically propagate to async threads.

## 15. Filter thread safety and request data

A single Filter instance can handle many concurrent requests. Therefore, Filters must be safe when multiple threads call `doFilter()` simultaneously.

Principles:

- Use instance fields only for immutable configuration read during `init()`.
- Never store `HttpServletRequest`, `HttpServletResponse`, current user, or request data in shared fields.
- Per-request temporary variables must be local variables inside `doFilter()`.
- If using shared caches or counters, pick thread-safe structures and enforce memory bounds.
- If using `ThreadLocal` for context, call `remove()` in `finally` before returning the worker thread to the pool.
- Shut down executors, timers, and resources created by the Filter in `destroy()`.

Wrong example:

```java
public class UnsafeFilter implements Filter {
    private String currentUser; // Shared across all requests

    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {
        currentUser = ((HttpServletRequest) request)
                .getUserPrincipal().getName();
        chain.doFilter(request, response);
    }
}
```

Two concurrent requests can overwrite each other's `currentUser`. Use local variables or a request-context mechanism with proper lifecycle cleanup.

## 16. Common issues and investigation

| Symptom | Possible cause | What to check |
|---|---|---|
| Filter is never called | Wrong URL pattern, servlet name, or dispatcher type; annotation not scanned | Check registration, `metadata-complete`, mappings, and deploy logs |
| Filter runs in wrong order | Relied on `<filter>` declaration order or annotation order | Check `filter-mapping` order, web fragments, and programmatic registrations |
| Filter runs twice | Request undergoes multiple dispatches or matches multiple mappings | Log dispatcher type, URI, and correlation ID to identify each invocation |
| Filter misses forward/error/async | Mapped only for `REQUEST` | Add needed dispatcher types and verify business intent |
| `startAsync()` throws `IllegalStateException` | Servlet or a Filter in chain lacks async support | Check `async-supported` on every participating component |
| Init parameter returns null | Wrong parameter name or declared on another registration | Verify `filter-name`, `param-name`, and the exact Filter's `FilterConfig` |
| Response committed too early | Filter writes response or flushes before chain completes | Inspect wrapper order, output streams, and `flushBuffer()` |
| User context leaks across requests | `ThreadLocal` or instance field not cleaned up properly | Clean up in `finally`; never store request data in shared fields |
| App fails to deploy after adding Filter | Missing class, mismatched mapping name, or invalid descriptor | Read deployment logs and verify compatible Servlet schema/package |

When debugging Filter order, log the Filter name, dispatcher type, URI, entry time, and exit time. Send a test request matching multiple mappings and compare logs against declared ordering. Do not infer chain execution order from `init()` call order, as initialization order does not replace chain mapping rules.

## 17. Production Filter design checklist

- Each Filter has a clear single responsibility and well-scoped mapping.
- Order `filter-mapping` elements according to dependencies between Filters.
- Never rely on annotation scanning order or JAR order.
- Read init parameters in `init()` and validate required values at startup.
- Use `FilterConfig` for Filter-specific configuration; use `ServletContext` for application-wide data.
- Explicitly select dispatcher types for `REQUEST`, `FORWARD`, `INCLUDE`, `ERROR`, and `ASYNC`.
- Declare `async-supported` consistently if the application uses async processing.
- Ensure Filters are thread-safe since one instance serves many concurrent requests.
- Use `try/finally` for cleanup, timing, and `ThreadLocal`/MDC.
- Never log credentials, tokens, or sensitive payloads.
- Do not invoke the chain multiple times unintentionally; when blocking a request, return a valid response and exit cleanly.
- Check `web.xml`, web fragments, and programmatic registrations to determine final ordering.
- Close Filter-owned resources in `destroy()` and test undeploy/redeploy.

## 18. Self-check questions

1. Distinguish the roles of `Filter`, `FilterConfig`, and `FilterChain`.
2. Why does the declaration order of `<filter>` elements not determine request processing order?
3. A `/api/orders` request matches three Filter mappings. How is the Filter execution order determined?
4. What is the difference between mapping by URL pattern and mapping by servlet name?
5. When should `FORWARD`, `ERROR`, or `ASYNC` be added to a dispatcher mapping?
6. Distinguish `async-supported=true` from the `ASYNC` dispatcher type.
7. Why should the current user never be stored in a Filter instance field?
8. If a Filter omits calling `chain.doFilter()`, what happens to downstream Filters and the Servlet?
9. When libraries contribute Filters via `web-fragment.xml`, which configuration sources must be inspected to determine final ordering?

## 19. Conclusion

Filters enable extensible chain processing of requests and responses, while `FilterConfig` supplies initialization configuration per Filter registration. Processing order is driven primarily by matching Filter mappings, not class declaration order. When deploying, verify URL patterns, servlet names, dispatcher types, web fragments, and programmatic registrations; simultaneously design Filters to be thread-safe, clean up properly across lifecycle boundaries, and support async when required. A well-structured Filter chain keeps security, logging, and HTTP handling consistent throughout a Tomcat application.
