# Filter Chain and Invoking Servlet.service()

After Tomcat parses an HTTP request and resolves the target web application and servlet, the request passes through a chain of **Filters** before reaching the servlet. Each filter can inspect the request, authenticate the user, log metadata, modify headers, wrap the request/response, or terminate the request early. When a filter calls `FilterChain.doFilter()`, control passes to the next filter in the chain; after the last filter, the container invokes `Servlet.service()`.

In Apache Tomcat, this takes place inside Catalina's pipeline. Tomcat selects the Context and Wrapper first, then builds a filter chain matching the current request, servlet mapping, and dispatcher type. Understanding this sequence explains why a filter might not run, why a servlet is not invoked, how filter ordering changes outcomes, and how requests are re-dispatched during forward, include, error, or async dispatches.

## Learning Objectives

After this lesson, you will be able to:

- Describe the request path from Connector through Context, Wrapper, filter chain, and Servlet.
- Explain the roles of `Filter`, `FilterChain`, and `Servlet.service()`.
- Configure filters via annotations or `web.xml`, including URL patterns and servlet-name mappings.
- Determine filter ordering and applicable dispatcher types for a request.
- Use request/response wrappers to extend behavior without modifying servlets.
- Distinguish `Servlet.service()` from `HttpServlet`'s `doGet()`, `doPost()`, and related methods.
- Handle forward, include, error, and asynchronous dispatches properly.
- Avoid common pitfalls with thread safety, response commitment, exceptions, and async support.

## 1. Position of the Filter Chain in HTTP Processing

A Filter is neither a Connector nor a replacement for a servlet. Filters belong to a web application and are applied by the container after the request has been routed to the application and its matching servlet mapping.

High-level processing flow:

```text
Client
  |
  v
Connector / Coyote
  |
  v
CoyoteAdapter
  |
  v
Engine -> Host -> Context
  |
  v
Select Wrapper (Servlet mapping)
  |
  v
Build matching FilterChain
  |
  v
Filter A -> Filter B -> Filter C
  |
  v
Servlet.service(request, response)
  |
  v
Response unwinds back through Filters
  |
  v
Connector sends response to Client
```

In Tomcat, internal classes commonly seen in stack traces or source code include `StandardWrapperValve`, `ApplicationFilterFactory`, and `ApplicationFilterChain`. The wrapper valve prepares the servlet and filter chain; the filter factory determines which filters apply; the filter chain invokes each filter in sequence and finally the servlet. These are Tomcat implementation details that can vary across versions, while the contract your application relies on is the Servlet API.

### 1.1. Servlet Mapping Is Resolved Before the Filter Chain

Tomcat uses the Context's mappings to select the Wrapper matching the request URI. For example, `/orders/42` may map to `OrderServlet` via `/orders/*`. Once the target servlet is known, the container determines which filters apply based on URL patterns, servlet names, and the dispatcher type.

Filters do not choose the initial target servlet. A filter can block a request, forward via `RequestDispatcher`, or modify request data, but initial Wrapper selection belongs to container mapping.

## 2. What Is a Filter and When Should You Use One?

`jakarta.servlet.Filter` is a component that observes or transforms requests and responses before and after servlet execution. Filters are suited for cross-cutting concerns across multiple endpoints:

- Application-level access logging, correlation IDs, and request timing.
- Authentication or authorization checks before entering servlets.
- Setting CORS headers, security headers, and character encoding.
- Reading or normalizing headers, locale, and request metadata.
- Wrapping request/response objects for caching, compression, or payload measurement.
- Managing per-request context such as tracing spans or MDC.
- Rejecting invalid requests with status codes or error responses.

Filters belong at the application's request boundary. Endpoint-specific business logic should live in servlets/controllers or the service layer rather than overloading filters with domain logic.

### 2.1. The Three Filter Lifecycle Methods

| Method | Timing | Responsibility |
|---|---|---|
| `init(FilterConfig)` | When the container places the filter instance into service | Read initialization parameters and prepare shared resources |
| `doFilter(request, response, chain)` | Each time the filter is invoked for a dispatch | Pre/post-process around downstream or short-circuit the request |
| `destroy()` | When the filter is taken out of service on Context stop/reload | Release resources owned by the filter |

A single filter instance can serve many concurrent requests. Never assume `doFilter()` runs on a single thread or that each request gets its own filter instance.

## 3. How Does FilterChain Work?

`FilterChain` exposes `doFilter(ServletRequest, ServletResponse)`. When a filter calls this method, the container passes control to the next element in the chain. When no filters remain, the container calls the target servlet.

Suppose a request matches three filters in order A, B, C:

```text
Incoming request
     |
     v
Filter A: before chain.doFilter()
     |
     v
Filter B: before chain.doFilter()
     |
     v
Filter C: before chain.doFilter()
     |
     v
Servlet.service()
     |
     v
Filter C: after chain.doFilter()
     |
     v
Filter B: after chain.doFilter()
     |
     v
Filter A: after chain.doFilter()
     |
     v
Response complete
```

This is a nested call model. Code before `chain.doFilter()` executes in order A → B → C; code after downstream returns executes in reverse order C → B → A.

### 3.1. Example: A Timing Filter

The example below uses the `jakarta.servlet` namespace for Tomcat 10 and later. For Tomcat 9, the corresponding API uses `javax.servlet`; you cannot mix both namespaces in the same application.

```java
package com.example.web;

import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.FilterConfig;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import java.io.IOException;

public final class TimingFilter implements Filter {

    @Override
    public void init(FilterConfig filterConfig) {
        // Read init parameters or prepare shared resources.
    }

    @Override
    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {
        long started = System.nanoTime();
        try {
            chain.doFilter(request, response);
        } finally {
            long elapsedNanos = System.nanoTime() - started;
            // Record processing duration using the application's logger.
        }
    }

    @Override
    public void destroy() {
        // Close resources owned by the filter, if any.
    }
}
```

The `finally` block ensures timing is still recorded if downstream throws an exception. In real applications, use proper loggers and metrics; avoid logging tokens, cookies, or sensitive data.

### 3.2. A Filter Can Short-Circuit the Request

A filter is not required to call `chain.doFilter()`. If a condition fails, the filter can write a response and return:

```java
if (!isAllowed(request)) {
    ((jakarta.servlet.http.HttpServletResponse) response)
            .sendError(403, "Forbidden");
    return;
}

chain.doFilter(request, response);
```

When a filter terminates early, downstream filters and the servlet do not run for that dispatch. This pattern is standard for authentication, authorization, rate limiting, or boundary validation.

In normal flow, call `chain.doFilter()` exactly once. Omitting it is an intentional short-circuit; calling it multiple times causes duplicate business execution, double-written responses, or invalid request/response state.

## 4. Configuring Filters

There are two common ways to register a filter: the `@WebFilter` annotation or the `web.xml` deployment descriptor. Filters can also be registered programmatically via `ServletContext` during application startup.

### 4.1. Using `@WebFilter`

```java
import jakarta.servlet.DispatcherType;
import jakarta.servlet.annotation.WebFilter;

@WebFilter(
    filterName = "TimingFilter",
    urlPatterns = "/api/*",
    dispatcherTypes = {
        DispatcherType.REQUEST,
        DispatcherType.ASYNC
    },
    asyncSupported = true
)
```

Place this annotation directly on the `TimingFilter` class from Section 3.1. When using the annotation, do not declare the filter again with a `<filter>` element in `web.xml`; verify metadata scanning settings so Tomcat discovers the annotation.

Annotations work well for concise configuration of application-owned filters. If metadata scanning is disabled or `metadata-complete` is set in the descriptor, annotated filters may not be registered as expected.

### 4.2. Using `web.xml`

```xml
<filter>
    <filter-name>TimingFilter</filter-name>
    <filter-class>com.example.web.TimingFilter</filter-class>
    <async-supported>true</async-supported>
    <init-param>
        <param-name>logLevel</param-name>
        <param-value>BASIC</param-value>
    </init-param>
</filter>

<filter-mapping>
    <filter-name>TimingFilter</filter-name>
    <url-pattern>/api/*</url-pattern>
    <dispatcher>REQUEST</dispatcher>
    <dispatcher>ASYNC</dispatcher>
</filter-mapping>
```

`<filter>` declares the class and init parameters. `<filter-mapping>` defines which requests pass through the filter. You can map by URL pattern, servlet name, or both according to deployment descriptor syntax.

### 4.3. URL Pattern and servlet-name Mapping

| Mapping type | Example | Scope |
|---|---|---|
| Exact URL | `/login` | Only the exact URL |
| Path mapping | `/api/*` | URLs under `/api/` |
| Extension mapping | `*.jsp` | URLs ending with the matching extension |
| Default mapping | `/` | Mapped per the application's default servlet rule |
| Servlet-name | `OrderServlet` | Requests routed to the servlet with that name |

Servlet-name mapping is useful when a filter must apply to a specific servlet regardless of how many URL patterns point to it. URL mapping is useful when logic applies to a URI prefix such as `/api/*`.

## 5. Filter Ordering in the Chain

Filter order directly determines behavior. For example, authentication must run before authorization; tracing should establish correlation context before business filters log; response compression filters must be ordered so they do not conflict with body-writing or streaming filters.

For mappings declared in `web.xml`, the order of `<filter-mapping>` elements in the deployment descriptor determines execution order when mappings match. A single filter can have multiple mappings. With annotations or programmatic registration, do not rely on incidental class-scanning order; when ordering is a functional requirement, declare it explicitly in `web.xml` or via a supported ordered registration mechanism.

Example:

```xml
<filter-mapping>
    <filter-name>CorrelationFilter</filter-name>
    <url-pattern>/*</url-pattern>
</filter-mapping>

<filter-mapping>
    <filter-name>AuthenticationFilter</filter-name>
    <url-pattern>/api/*</url-pattern>
</filter-mapping>

<filter-mapping>
    <filter-name>AuthorizationFilter</filter-name>
    <url-pattern>/api/*</url-pattern>
</filter-mapping>
```

For `/api/orders`, the chain runs `CorrelationFilter`, `AuthenticationFilter`, `AuthorizationFilter`, and finally the target servlet. If `AuthenticationFilter` rejects an unauthenticated request, `AuthorizationFilter` and the servlet do not run.

### 5.1. Filters Are Selected for the Current Dispatch

Not every URL-matching filter mapping runs in every situation. Alongside URL/servlet matching, the container checks the dispatcher type. A filter runs only if its mapping includes the current dispatcher type.

## 6. Dispatcher Types: REQUEST, FORWARD, INCLUDE, ERROR, and ASYNC

A request can pass through the container multiple times under different dispatch types. The Servlet API represents these via `DispatcherType`.

| Dispatcher type | When does it occur? | Example |
|---|---|---|
| `REQUEST` | Initial request from a client | Client calls `/api/orders` |
| `FORWARD` | Application forwards internally via `RequestDispatcher.forward()` | Servlet forwards `/login` to `/WEB-INF/views/login.jsp` |
| `INCLUDE` | Application embeds another resource via `include()` | JSP includes a header or fragment |
| `ERROR` | Container dispatches to an error page after an error or `sendError()` | Application dispatches to `/errors/500.jsp` |
| `ASYNC` | `AsyncContext` dispatches the request for further processing | Async task calls `AsyncContext.dispatch()` |

If no dispatcher type is declared on a filter mapping, the filter defaults to `REQUEST` only. To run a filter on forward, include, error, or async dispatches, explicitly declare those dispatcher types.

### 6.1. Example: Filter for Error Dispatches

```xml
<filter-mapping>
    <filter-name>AuditFilter</filter-name>
    <url-pattern>/*</url-pattern>
    <dispatcher>REQUEST</dispatcher>
    <dispatcher>ERROR</dispatcher>
</filter-mapping>
```

This filter applies to initial requests and error dispatches. If mapped only to `REQUEST`, it will not run automatically when the container dispatches to an error page under `ERROR`.

### 6.2. Forward and Include Create New Dispatches

When a servlet calls `forward()` or `include()`, the container performs an internal dispatch via `RequestDispatcher`. Filters configured for `FORWARD` or `INCLUDE` can execute during that new dispatch. Consequently, logs may record the same filter running multiple times for a single incoming client request if the application forwards or includes internally.

With `forward()`, the response must not yet be committed; if committed, `forward()` fails with `IllegalStateException`. After a successful forward, control does not return to the caller to keep writing body content as an independent response. With `include()`, the included resource writes into the current response; attempts to change response status or headers from within the included resource are generally restricted by Servlet API rules.

## 7. Request and Response Wrappers

A filter can pass a wrapper into `chain.doFilter()` instead of the original request or response object. Wrappers let you alter or extend the API behavior seen by downstream filters and the servlet.

- `HttpServletRequestWrapper` customizes how headers, parameters, principal, or body are read.
- `HttpServletResponseWrapper` intercepts or observes output, adds headers, or buffers response content before sending.

Example wrapping the response and adding security headers before calling the servlet:

```java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpServletResponseWrapper;
import java.io.IOException;

public final class SecurityHeaderFilter implements Filter {
    @Override
    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {
        HttpServletResponse httpResponse = (HttpServletResponse) response;
        HttpServletResponseWrapper wrapped =
                new HttpServletResponseWrapper(httpResponse);

        wrapped.setHeader("X-Content-Type-Options", "nosniff");
        wrapped.setHeader("X-Frame-Options", "SAMEORIGIN");

        chain.doFilter(request, wrapped);
    }
}
```

Here the wrapper mainly illustrates the API boundary; if you only need to set headers, you can call methods directly on `HttpServletResponse`. Wrappers are most valuable when overriding methods or wrapping streams/readers.

### 7.1. Wrapping the Response to Process the Body

A response wrapper can override `getOutputStream()` or `getWriter()` to capture output into a buffer, transform the body, and copy it to the underlying response. While useful for compression or response transformation, it must be implemented carefully:

- Never mix writer and output stream usage in violation of the Servlet API contract.
- Preserve encoding, content type, content length, and related headers accurately.
- Handle flush, close, reset, and response commit semantics properly.
- Avoid unbounded buffering for large or streaming responses.
- Do not modify body bytes in ways that invalidate previously computed signatures, checksums, or ETags.

For HTTP compression, prefer Connector/proxy configuration or proven libraries rather than writing a custom response wrapper unless there is a specific need.

## 8. How Is Servlet.service() Invoked?

Once `ApplicationFilterChain` finishes invoking all matching filters, Tomcat calls `service()` on the target servlet. For classes implementing `Servlet` directly, the container invokes:

```java
public void service(ServletRequest request,
                    ServletResponse response)
        throws ServletException, IOException
```

The servlet decides how to handle the request. For `HttpServlet`, the base class implements `service(ServletRequest, ServletResponse)`, checks and casts to `HttpServletRequest`/`HttpServletResponse`, and delegates to the HTTP overload:

```java
protected void service(HttpServletRequest request,
                       HttpServletResponse response)
        throws ServletException, IOException
```

This overload dispatches by HTTP method:

| HTTP method | Target method |
|---|---|
| GET | `doGet()` |
| HEAD | `doHead()`; by default delegates to `doGet()` without sending a response body |
| POST | `doPost()` |
| PUT | `doPut()` |
| DELETE | `doDelete()` |
| OPTIONS | `doOptions()` |
| TRACE | `doTrace()` |

In MVC frameworks, the target servlet may be a `DispatcherServlet` or similar front controller. The filter chain still runs before that servlet; the framework servlet then resolves routes/controllers and invokes business handlers.

### 8.1. HttpServlet Example

```java
package com.example.web;

import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

public final class OrderServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws ServletException, IOException {
        String orderId = request.getParameter("id");

        response.setContentType("application/json");
        response.setCharacterEncoding("UTF-8");
        response.getWriter().write(
                "{\"orderId\":\"" + escapeJson(orderId) + "\"}");
    }

    private String escapeJson(String value) {
        if (value == null) {
            return "";
        }
        return value.replace("\\", "\\\\")
                    .replace("\"", "\\\"");
    }
}
```

This is a minimal example illustrating method dispatch. In real applications, use a tested JSON serializer instead of manual escaping, and perform input validation, authorization, and error handling at the appropriate layers.

### 8.2. Servlet Instances Are Accessed Concurrently

Tomcat normally creates one servlet instance per Wrapper lifecycle and reuses it across requests. Multiple worker threads can call `service()` concurrently on the same instance. Never store request-specific data in shared mutable instance fields.

Unsafe example:

```java
public class UnsafeServlet extends HttpServlet {
    private String currentUser;

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) {
        currentUser = request.getUserPrincipal().getName();
        // Another request can overwrite currentUser before it is finished being used.
    }
}
```

Use local variables for per-request data:

```java
String currentUser = request.getUserPrincipal().getName();
```

Shared resources such as caches, clients, or pools must be thread-safe and have clear lifecycle management.

## 9. Async Processing and the Filter Chain

The Servlet Async API lets an application complete its initial synchronous pass without holding a worker thread while waiting for results. Filters can participate in async processing when configured with async support.

For a request to support async:

- The target servlet must declare async support.
- Every filter in the chain must support async.
- Filters declare `asyncSupported="true"` in `web.xml` or `asyncSupported = true` in annotations.
- Any filter that needs to run again on `AsyncContext.dispatch()` must map dispatcher type `ASYNC`.

If even one filter in the chain lacks async support, `request.isAsyncSupported()` will be `false` and calling `startAsync()` will fail.

Example configuration:

```xml
<filter>
    <filter-name>AsyncAwareFilter</filter-name>
    <filter-class>com.example.web.AsyncAwareFilter</filter-class>
    <async-supported>true</async-supported>
</filter>
<filter-mapping>
    <filter-name>AsyncAwareFilter</filter-name>
    <url-pattern>/reports/*</url-pattern>
    <dispatcher>REQUEST</dispatcher>
    <dispatcher>ASYNC</dispatcher>
</filter-mapping>

<servlet>
    <servlet-name>ReportServlet</servlet-name>
    <servlet-class>com.example.web.ReportServlet</servlet-class>
    <async-supported>true</async-supported>
</servlet>
```

When an async dispatch occurs, the container starts a new dispatch and builds a filter chain matching `ASYNC`. Do not assume code after `chain.doFilter()` in the initial pass runs after the async task completes; async lifecycles use callbacks such as `AsyncListener`, and request processing may continue after the original thread returns.

## 10. Exceptions, sendError, and Error Pages

A filter or servlet can throw `IOException`, `ServletException`, or a runtime exception. If an error escapes the filter chain, the container handles it via the application's error-page mechanism and error configuration. A filter may catch exceptions to log or translate errors, but it must not swallow exceptions and return a success status when the operation actually failed.

Example catching to log and rethrow:

```java
try {
    chain.doFilter(request, response);
} catch (IOException | ServletException | RuntimeException ex) {
    logger.error("Request processing failed", ex);
    throw ex;
}
```

If a servlet calls `response.sendError(500)`, the container may perform an `ERROR` dispatch to a configured error page. A filter mapped only to `REQUEST` will not automatically run during the `ERROR` dispatch; if you need auditing or correlation on error pages, declare the corresponding dispatcher type.

Once a response is committed, you cannot arbitrarily change its status/headers or forward to an error page. Avoid writing or flushing response content too early if downstream error handling may still be needed.

## 11. End-to-End Example: Authentication Before Authorization and Servlet

An `/api/orders/*` endpoint might organize filters in order:

1. `CorrelationFilter` generates or reads a request ID and puts it in the logging context.
2. `AuthenticationFilter` validates the session/token and establishes the principal.
3. `AuthorizationFilter` checks resource permissions.
4. `AuditFilter` records the access outcome.
5. `OrderServlet.service()` receives the request and dispatches to `doGet()` or `doPost()`.

If authentication fails, the filter returns 401 and stops the chain. If authentication succeeds but permissions are lacking, the authorization filter returns 403. The servlet runs only after passing all preceding checks.

In real systems, clearly define which filter audits rejected requests, how tokens/cookies are protected, and how client-supplied request IDs are sanitized. Never blindly trust a correlation ID or identity header from a client unless a proxy has validated and normalized it.

## 12. Common Pitfalls and Diagnostics

**Filter does not run:** check that the filter is registered, annotation scanning is enabled, the class name is correct, the URL pattern matches, and the dispatcher type includes the current dispatch.

**Servlet is not invoked:** an upstream filter may have short-circuited the chain; a filter may have thrown an exception or called `sendError`; the request may have been forwarded/included elsewhere; or the servlet mapping did not match as expected.

**Wrong filter order:** inspect `<filter-mapping>` order in `web.xml`, overlapping mappings, and annotation/programmatic registration behavior. Declare ordering explicitly whenever dependencies exist between filters.

**Filter runs twice:** the request may have gone through a forward, error, or async dispatch, or the filter may have multiple mappings. Log `DispatcherType`, URI, request ID, and servlet path to distinguish new dispatches from duplicate registrations.

**Request body is missing:** a filter read the input stream or reader before the servlet. If the body must be read multiple times, build a bounded request wrapper; never buffer large uploads entirely on the heap.

**Response double-written or status cannot change:** downstream already committed the response, a filter invoked the chain multiple times, or a wrapper mishandled flush/close. Inspect `isCommitted()`, writer/output stream usage, and resource close order.

**Async fails:** check `asyncSupported` on the servlet and every filter in the chain, and verify `ASYNC` dispatcher mapping if filters must participate in subsequent dispatches.

**Hard-to-reproduce concurrency bugs:** a filter or servlet holds shared mutable fields, a `ThreadLocal` is not cleared in `finally`, or a shared resource is not thread-safe. Use request IDs, thread dumps, and tracing to isolate.

## 13. Checklist for Tracing a Request Through the Filter Chain

When investigating why an endpoint produces unexpected results, trace in order:

1. Confirm the request reaches the expected Connector and Context.
2. Identify which servlet mapping selects the target Wrapper.
3. List registered filters and every `<filter-mapping>` matching that URL/servlet.
4. Determine the current dispatcher type: `REQUEST`, `FORWARD`, `INCLUDE`, `ERROR`, or `ASYNC`.
5. Log filter entry order, before/after `chain.doFilter()`, and downstream duration.
6. Verify whether the final filter delegates to the servlet or blocks the request.
7. Check `Servlet.service()` and HTTP method dispatch to `doGet`, `doPost`, etc.
8. Inspect response status/headers/body, committed state, and any error dispatches.

Example diagnostic log:

```text
requestId=8f12 dispatch=REQUEST filter=CorrelationFilter phase=before
requestId=8f12 dispatch=REQUEST filter=AuthenticationFilter phase=before
requestId=8f12 dispatch=REQUEST filter=AuthorizationFilter phase=before
requestId=8f12 servlet=OrderServlet method=doGet phase=enter
requestId=8f12 servlet=OrderServlet method=doGet phase=exit status=200
requestId=8f12 dispatch=REQUEST filter=AuthorizationFilter phase=after
requestId=8f12 dispatch=REQUEST filter=AuthenticationFilter phase=after
requestId=8f12 dispatch=REQUEST filter=CorrelationFilter phase=after
```

This log is illustrative. In production, avoid logging credentials or personal data; use a request ID to correlate logs across proxies, filters, servlets, and downstream services.

## 14. Safe Filter Implementation Checklist

- [ ] Filters handle appropriate cross-cutting concerns; business logic lives in its proper layer.
- [ ] Filters are registered properly via annotations, `web.xml`, or programmatic API.
- [ ] URL pattern / servlet-name mappings match the intended scope.
- [ ] Filter order is declared explicitly when dependencies exist.
- [ ] Dispatcher types are declared for `REQUEST`/`FORWARD`/`INCLUDE`/`ERROR`/`ASYNC` as needed.
- [ ] Filters and servlets are thread-safe under concurrent execution.
- [ ] `chain.doFilter()` is called properly; short-circuit paths emit clear responses.
- [ ] Cleanup runs inside `finally` or appropriate lifecycle callbacks.
- [ ] Request/response wrappers respect encoding, stream, flush, close, and commit semantics.
- [ ] Async support is enabled consistently across the servlet and all relevant filters.
- [ ] Logs include request ID and dispatcher type without leaking secrets or sensitive data.
- [ ] Normal requests, blocked requests, errors, forward/include, and async dispatches have been tested.

## 15. Key Takeaways

- Tomcat selects the Context and Wrapper, then constructs a filter chain matching the request, mappings, and dispatcher type.
- Filters run ahead of the servlet; each filter can execute pre/post logic around downstream or short-circuit the chain intentionally.
- At the end of the chain, the container invokes `Servlet.service()`; in `HttpServlet`, this dispatches by HTTP method to `doGet()`, `doPost()`, and sibling methods.
- Mapping order determines filter execution order; code after `chain.doFilter()` runs in reverse invocation order.
- Forward, include, error, and async are distinct dispatcher types; filters must explicitly map any dispatch types they need to intercept.
- Filter and servlet instances are shared across concurrent calls; ensure thread safety, cleanup, and proper response commit management.

Understanding the filter chain and `Servlet.service()` lets you trace a request from servlet selection back to client response while building consistent security, logging, tracing, and request-handling layers in Java web applications.
