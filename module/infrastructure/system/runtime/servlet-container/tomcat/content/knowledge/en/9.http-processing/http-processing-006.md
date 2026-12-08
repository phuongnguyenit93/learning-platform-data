# RequestDispatcher: Forward, Include, and Asynchronous Processing

In a web application running on Apache Tomcat, a request can be dispatched from one Servlet to another resource in the same application without opening a new HTTP connection. `RequestDispatcher` provides two synchronous dispatch mechanisms: `forward()` and `include()`. Servlet asynchronous processing allows a request to stay alive after the initial pass returns its worker thread to the pool, completing the response or dispatching again once a result is ready.

These three mechanisms address different needs:

- **`forward()`** transfers responsibility for producing the response to the target resource. Any uncommitted content written to the response buffer is cleared before the dispatch.
- **`include()`** embeds the target resource's output into the current response. The included resource cannot modify the response's status or headers.
- **Async processing** keeps the HTTP request open while work proceeds asynchronously; the initial worker thread can be released to serve other requests.

Understanding dispatch types and request/response lifecycles prevents committed-response errors, missed or duplicated Filters, timed-out async requests, and accidental exposure of internal resources via unprotected paths.

## 1. Where Does RequestDispatcher Fit in the Processing Flow?

Tomcat's Connector accepts the HTTP request and Catalina routes it to the matching Context and Servlet. Once a Servlet is invoked, the application can instruct the container to perform an internal dispatch to another Servlet or resource. An internal dispatch does not open a new TCP connection and does not re-enter at the HTTP Connector like a fresh client request.

```mermaid
flowchart TD
    C[Client] --> CN[Tomcat Connector]
    CN --> M[Mapper selects Host, Context, Wrapper]
    M --> R[Servlet processes REQUEST]
    R --> F{Choose dispatch mode}
    F -->|forward| FW[RequestDispatcher.forward]
    F -->|include| IN[RequestDispatcher.include]
    F -->|async| AS[request.startAsync]
    FW --> FT[Target Servlet / JSP - FORWARD]
    IN --> IT[Target Servlet / JSP - INCLUDE]
    AS --> WAIT[Wait for I/O or async task]
    WAIT --> AD[AsyncContext.dispatch - ASYNC]
    WAIT --> AC[AsyncContext.complete]
    FT --> OUT[Response]
    IT --> OUT
    AD --> AT[Target Servlet / Filter - ASYNC]
    AT --> OUT
    AC --> OUT
    OUT --> C
```

During a dispatch, Tomcat starts a new execution pass within the same request lifecycle and assigns the matching `DispatcherType`. Filters can be mapped separately for each dispatch type. Consequently, the initial request and a subsequent forward/include/async dispatch do not necessarily invoke the exact same set of Filters.

## 2. Obtaining a RequestDispatcher

There are two common ways to obtain a path-based dispatcher:

```java
// Paths starting with / are resolved relative to the context root.
RequestDispatcher dispatcher = getServletContext()
        .getRequestDispatcher("/WEB-INF/views/order.jsp");

// RequestDispatcher obtained from the request also supports relative paths.
RequestDispatcher relativeDispatcher = request
        .getRequestDispatcher("../views/order.jsp");
```

Path resolution rules:

- `ServletContext.getRequestDispatcher(path)` requires a path starting with `/` and resolves it relative to the application's context root.
- `ServletRequest.getRequestDispatcher(path)` accepts either a context-relative path (starting with `/`) or a path relative to the current request path.
- Paths may include a query string; target query parameters are handled per Servlet API rules.
- If no matching target resource exists, the returned dispatcher may be `null`; always check before calling `forward()` or `include()`.

Example check:

```java
RequestDispatcher dispatcher = request.getRequestDispatcher(
        "/WEB-INF/views/order.jsp");

if (dispatcher == null) {
    response.sendError(HttpServletResponse.SC_NOT_FOUND);
    return;
}
```

### 2.1. Named Dispatchers

In addition to URL-pattern dispatches, an application can obtain a dispatcher by Servlet name:

```java
RequestDispatcher dispatcher = getServletContext()
        .getNamedDispatcher("AuditServlet");
```

A named dispatcher is useful when invoking a Servlet registered in the same Context without relying on a URL pattern. The name must match the `servlet-name` in `web.xml` or the registered Servlet name. If no Servlet exists with that name, the result can be `null`.

### 2.2. Context Scope

Normally, dispatchers obtained from the request or `ServletContext` operate within the same web application. The Servlet API allows retrieving another Context via `ServletContext.getContext()` when cross-context access is enabled; on Tomcat, the calling application's Context must be configured with `crossContext="true"` to obtain another Context's reference. Do not enable cross-context access merely for convenience: it couples applications together and requires careful review of permissions, classloaders, sessions, and security boundaries.

When two applications need to collaborate, internal APIs, message brokers, or shared services usually provide cleaner boundaries than direct cross-context dispatching.

## 3. `forward()`: Transferring Response Ownership

`forward()` hands off the current request to a server-side resource, typically a Servlet or JSP. The target resource continues processing the same request and produces the response sent to the client.

Example of a Controller Servlet loading data and forwarding to a JSP under `WEB-INF`:

```java
@WebServlet("/orders/detail")
public class OrderDetailServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws ServletException, IOException {

        Order order = orderService.findById(
                request.getParameter("id"));

        if (order == null) {
            response.sendError(HttpServletResponse.SC_NOT_FOUND);
            return;
        }

        request.setAttribute("order", order);
        RequestDispatcher dispatcher = request.getRequestDispatcher(
                "/WEB-INF/views/order-detail.jsp");
        dispatcher.forward(request, response);
    }
}
```

The client calls only `/orders/detail`; Tomcat invokes the Servlet, and the Servlet forwards to the JSP. The `WEB-INF` directory cannot be accessed directly by clients via URL, yet internal dispatches can target resources inside it. This is the standard pattern for keeping JSP views unreachable directly.

### 3.1. Preconditions and Effects of forward

- The response must not be committed. If the response is already committed, `forward()` throws `IllegalStateException`.
- If uncommitted, the container clears any body content currently in the response buffer before invoking the target resource. Uncommitted headers already set generally remain; buffered body output is discarded.
- The target resource is responsible for generating the final response content. Once `forward()` finishes, the container finalizes the response per the request lifecycle.
- Request and response objects passed to `forward()` can be wrappers; pass your wrappers along if you want the target resource to observe wrapped behavior.
- The `DispatcherType` for the target invocation is `FORWARD`.

Do not write body content and then call `forward()` expecting the earlier body to stay intact. If you need to combine output from multiple resources, use `include()`.

### 3.2. Forward Attributes

The container stores original request details in request attributes on the first forward. Keys use the `jakarta.servlet.forward.*` prefix in Jakarta Servlet and `javax.servlet.forward.*` in legacy Servlet APIs.

| Jakarta Attribute | Content |
|---|---|
| `jakarta.servlet.forward.request_uri` | Original request URI |
| `jakarta.servlet.forward.context_path` | Original context path |
| `jakarta.servlet.forward.servlet_path` | Original servlet path |
| `jakarta.servlet.forward.path_info` | Original path info, if any |
| `jakarta.servlet.forward.query_string` | Original query string |

Use the constants `RequestDispatcher.FORWARD_REQUEST_URI`, `FORWARD_CONTEXT_PATH`, `FORWARD_SERVLET_PATH`, `FORWARD_PATH_INFO`, and `FORWARD_QUERY_STRING` to avoid typos:

```java
String originalUri = (String) request.getAttribute(
        RequestDispatcher.FORWARD_REQUEST_URI);
```

These attributes help logging or view rendering determine where the original request came from. Never use them as a substitute for access control checks; they only describe request routing history.

## 4. `include()`: Embedding Output from Another Resource

`include()` invokes the target resource and inserts whatever output it writes into the current response. Once the included resource finishes, control returns to the calling resource to continue building the response.

Example JSP assembling navigation and page content:

```jsp
<%@ page contentType="text/html; charset=UTF-8" %>
<html>
<body>
    <header>
        <jsp:include page="/WEB-INF/fragments/navigation.jsp" />
    </header>

    <main>
        <jsp:include page="/WEB-INF/fragments/order-summary.jsp" />
    </main>
</body>
</html>
```

`<jsp:include>` is a JSP action backed by the Servlet container's include mechanism. From a plain Servlet, you can call it directly:

```java
response.setContentType("text/html");
response.setCharacterEncoding("UTF-8");
PrintWriter out = response.getWriter();

out.println("<header>");
request.getRequestDispatcher("/WEB-INF/fragments/navigation.jsp")
        .include(request, response);
out.println("</header>");
```

### 4.1. Response Behavior in an Included Resource

An included resource only contributes body content. The container supplies a response wrapper that prevents the included resource from altering the outer response's metadata. Operations such as `setStatus`, `sendError`, `sendRedirect`, `setHeader`, `addHeader`, and changing content type inside an include have no effect on the main response.

Therefore:

- The calling Servlet controls the response status code and headers.
- The included resource can write body output at the current stream/writer position.
- Once the include finishes, the calling Servlet continues writing output.
- Do not use `include()` to issue redirects or change the overall request status.

### 4.2. Include Attributes

The container provides metadata about the included resource via `jakarta.servlet.include.*` attributes (or `javax.servlet.include.*` in legacy APIs):

| Jakarta Attribute | Content |
|---|---|
| `jakarta.servlet.include.request_uri` | Request URI of the included resource |
| `jakarta.servlet.include.context_path` | Context path of the included resource |
| `jakarta.servlet.include.servlet_path` | Servlet path of the included resource |
| `jakarta.servlet.include.path_info` | Path info of the included resource, if any |
| `jakarta.servlet.include.query_string` | Query string of the included resource |

These attributes are particularly useful when a shared JSP or Servlet serves multiple URLs and needs to know the target URL of the current include. They do not alter the original request seen by the caller.

## 5. Comparing `forward()` and `include()`

| Criterion | `forward()` | `include()` |
|---|---|---|
| Purpose | Transfer response creation to the target resource | Insert target resource output into the current response |
| Body buffer | Clears uncommitted buffer before dispatch | Preserves existing content and appends included output at current position |
| Status/headers | Target resource can set response metadata if uncommitted | Included resource cannot change main response status/headers |
| Control flow | Returns to caller when target finishes, though response belongs to forward result | Returns to caller to continue writing the response |
| Dispatcher type | `FORWARD` | `INCLUDE` |
| Target metadata attributes | `jakarta.servlet.forward.*` | `jakarta.servlet.include.*` |
| Typical use cases | Controller → JSP, Servlet → downstream Servlet | Layouts, fragments, shared headers/footers, or shared partials |

You cannot call `forward()` after the response has committed. `include()` can be called while the response is being written, even after the caller has written partial body output, provided response state and buffering rules are respected.

## 6. DispatcherType and the Filter Chain

The Servlet API defines five dispatcher types:

| DispatcherType | When does it occur? | Example |
|---|---|---|
| `REQUEST` | Initial client request or normal dispatch into the application | Browser calls `/orders/detail` |
| `FORWARD` | Request forwarded via `RequestDispatcher.forward()` | Servlet forwards to JSP |
| `INCLUDE` | Resource invoked via `RequestDispatcher.include()` | JSP includes navigation fragment |
| `ASYNC` | Request re-dispatched via `AsyncContext.dispatch()` | Callback completes and dispatches to rendering Servlet |
| `ERROR` | Container performs error-page dispatch | Servlet calls `sendError(404)` and an error page is mapped |

Filter mappings can specify dispatcher types. If no `<dispatcher>` is declared in `web.xml`, the mapping defaults to `REQUEST`. `asyncSupported` also defaults to `false` if omitted; a Filter without async support causes `request.isAsyncSupported()` to return `false` downstream.

Example `web.xml`:

```xml
<filter>
    <filter-name>RequestAuditFilter</filter-name>
    <filter-class>com.example.web.RequestAuditFilter</filter-class>
    <async-supported>true</async-supported>
</filter>

<filter-mapping>
    <filter-name>RequestAuditFilter</filter-name>
    <url-pattern>/*</url-pattern>
    <dispatcher>REQUEST</dispatcher>
    <dispatcher>FORWARD</dispatcher>
    <dispatcher>INCLUDE</dispatcher>
    <dispatcher>ASYNC</dispatcher>
    <dispatcher>ERROR</dispatcher>
</filter-mapping>
```

With annotation:

```java
@WebFilter(
    urlPatterns = "/*",
    dispatcherTypes = {
        DispatcherType.REQUEST,
        DispatcherType.FORWARD,
        DispatcherType.INCLUDE,
        DispatcherType.ASYNC,
        DispatcherType.ERROR
    },
    asyncSupported = true
)
public class RequestAuditFilter implements Filter {
    // Record request and continue chain.
}
```

A Filter can execute multiple times within the same request lifecycle if the request goes through forward, include, or async dispatches and the mapping includes those dispatcher types. Design logging and metrics so requests are not double-counted. Conversely, if an authentication Filter maps only `REQUEST`, subsequent `FORWARD` or `ASYNC` dispatches may bypass it. Enforce authorization at the proper layer and ensure every path to sensitive resources is protected.

## 7. Request/Response Wrappers Across Dispatches

`HttpServletRequestWrapper` and `HttpServletResponseWrapper` let a Filter or Servlet customize how the request or response is observed, such as adding headers, normalizing parameters, or capturing response data.

When calling `forward()` or `include()`, pass the current request/response (including any active wrappers) so the target resource continues seeing the wrapped behavior:

```java
chain.doFilter(wrappedRequest, wrappedResponse);

RequestDispatcher dispatcher = wrappedRequest.getRequestDispatcher(
        "/WEB-INF/views/result.jsp");
dispatcher.forward(wrappedRequest, wrappedResponse);
```

Calling `request.startAsync()` with no arguments initializes `AsyncContext` with the original unwrapped request/response. To preserve wrappers during async processing, use `startAsync(request, response)` and pass the desired wrappers. Wrappers must obey the Servlet API contract, especially regarding response commitment, writer/output stream rules, and operations valid only before commit.

Never retain wrappers or request/response objects for use after the request lifecycle ends. Once `complete()` is called or the container ends the dispatch, the application must stop writing to the response.

## 8. Asynchronous Processing with AsyncContext

### 8.1. Why Async Processing?

In synchronous handling, Tomcat's worker thread stays blocked while the Servlet waits on a database, HTTP service, message broker, or external event. Under heavy slow I/O concurrency, the thread pool can exhaust even when CPUs are largely idle.

Servlet asynchronous processing lets a Servlet start an async cycle, return control to the container, and release the initial worker thread. The request and response stay active until the application calls `complete()`, dispatches again, or the container handles a timeout or error.

```mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat
    participant S as Servlet
    participant D as Async service
    C->>T: HTTP request
    T->>S: REQUEST dispatch (worker A)
    S->>S: request.startAsync()
    S-->>T: Return worker A to pool
    T->>D: Async task
    Note over C,D: Request remains in-flight; worker A can serve other requests
    D-->>T: Result completes
    T->>S: Write response or ASYNC dispatch (worker B)
    S-->>T: AsyncContext.complete()
    T-->>C: HTTP response finishes
```

### 8.2. Requirements for Calling `startAsync()`

- The Servlet must support async via `asyncSupported=true` on the annotation or `<async-supported>true</async-supported>` in `web.xml`; this defaults to `false` if omitted.
- All Filters that processed the request must also support async. If any Filter does not, `request.isAsyncSupported()` may be `false` and `startAsync()` is invalid.
- The response must not be committed and the request must still be within a valid processing scope.
- The application must manage timeouts, errors, client disconnects, and completing the async cycle.

Example declaration:

```java
@WebServlet(value = "/reports", asyncSupported = true)
public class ReportServlet extends HttpServlet {
    // Handle async request.
}
```

Filters matching that route also need `asyncSupported=true` if the request enters async mode.

### 8.3. AsyncContext Operations

| API | Role |
|---|---|
| `request.startAsync()` | Start an async cycle with the original request/response |
| `request.startAsync(request, response)` | Start an async cycle while keeping the passed wrappers |
| `asyncContext.getRequest()` | Retrieve the request associated with the async cycle |
| `asyncContext.getResponse()` | Retrieve the response associated with the async cycle |
| `asyncContext.setTimeout(ms)` | Set the timeout for the async cycle |
| `asyncContext.start(Runnable)` | Ask the container to run a task on a managed thread |
| `asyncContext.dispatch()` | Re-dispatch to the original URI |
| `asyncContext.dispatch(path)` | Dispatch to a path within the current Context |
| `asyncContext.dispatch(context, path)` | Dispatch to a path in the specified Context, if permitted |
| `asyncContext.complete()` | Tell the container to complete the async cycle and response |
| `asyncContext.addListener(listener)` | Register callbacks to observe the async lifecycle |

`dispatch()` moves the request into a new `DispatcherType.ASYNC` dispatch; Filters mapped for `ASYNC` may execute again. `complete()` ends the async cycle and tells the container to finalize the response. These are distinct termination paths; never call `dispatch()` after calling `complete()`, and never use an invalidated `AsyncContext`.

### 8.4. Async Example with CompletionStage

The following assumes `reportService.fetchAsync()` genuinely returns a non-blocking `CompletionStage`. Once the result arrives, the application uses `AsyncContext.start()` to write the response on a container-managed thread:

```java
@WebServlet(value = "/reports", asyncSupported = true)
public class ReportServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {

        AsyncContext async = request.startAsync();
        async.setTimeout(30_000);

        reportService.fetchAsync().whenComplete((report, error) -> {
            try {
                async.start(() -> {
                    try {
                        HttpServletResponse asyncResponse =
                                (HttpServletResponse) async.getResponse();

                        if (error != null) {
                            if (!asyncResponse.isCommitted()) {
                                asyncResponse.sendError(
                                        HttpServletResponse.SC_INTERNAL_SERVER_ERROR);
                            }
                            return;
                        }

                        asyncResponse.setContentType("application/json");
                        asyncResponse.setCharacterEncoding("UTF-8");
                        asyncResponse.getWriter().write(toJson(report));
                    } catch (IOException e) {
                        // Log error; client may have disconnected.
                    } finally {
                        async.complete();
                    }
                });
            } catch (IllegalStateException alreadyCompleted) {
                // Async cycle may have timed out or completed before callback.
            }
        });
    }
}
```

This is an illustrative skeleton; production code must synchronize completion paths when callbacks, timeouts, and errors race closely. Only one branch may complete or dispatch the request. Use an `AtomicBoolean` to guarantee single completion, register an `AsyncListener` to handle `onTimeout`, `onError`, and `onComplete`, and log appropriately. On timeout, enforce a clear policy: return an error, dispatch to an error handler, or complete the response.

Do not spawn unmanaged threads inside a Servlet to hold requests. Use `AsyncContext.start()`, bounded Executors, or platform-managed concurrency primitives. If an async task simply blocks on an unbounded thread pool, the bottleneck merely shifts to another pool.

### 8.5. AsyncListener and Lifecycle

`AsyncListener` observes async lifecycle events:

| Callback | When is it called? |
|---|---|
| `onComplete` | The async cycle has completed |
| `onTimeout` | The async request exceeded its timeout |
| `onError` | An error occurred during async processing |
| `onStartAsync` | A new async cycle began from a previous async dispatch |

Example registering a listener to track lifecycle events:

```java
async.addListener(new AsyncListener() {
    @Override
    public void onComplete(AsyncEvent event) {
        metrics.asyncCompleted();
    }

    @Override
    public void onTimeout(AsyncEvent event) {
        metrics.asyncTimedOut();
    }

    @Override
    public void onError(AsyncEvent event) {
        metrics.asyncFailed();
    }

    @Override
    public void onStartAsync(AsyncEvent event) {
        // Re-register listener if the application starts a new async cycle.
        event.getAsyncContext().addListener(this);
    }
});
```

When a request is re-dispatched and enters a new async cycle, the listener must be re-registered if it should continue receiving events for the new cycle. Never assume a listener automatically persists across multiple async cycles.

## 9. Async Dispatch and Filters

There are two common ways to conclude an async request:

- Write the response directly via `AsyncContext.getResponse()` and call `complete()`.
- Call `dispatch()` so the container runs Filters/Servlets again under an `ASYNC` dispatch; the target Servlet writes the response and completes the async cycle.

Example dispatching to a rendering Servlet:

```java
AsyncContext async = request.startAsync();
async.setTimeout(20_000);

reportService.fetchAsync().whenComplete((report, error) -> {
    if (error != null) {
        async.getRequest().setAttribute("report.error", error);
    } else {
        async.getRequest().setAttribute("report.data", report);
    }
    async.dispatch("/reports/render");
});
```

The `/reports/render` Servlet runs under an `ASYNC` dispatch. Filters run during this pass only if their mapping includes `DispatcherType.ASYNC`. The target resource reads attributes, generates the response, and ends the async cycle per async rules.

When choosing `dispatch()` over direct response writing, clearly define where `complete()` is called and how exceptions are handled. If dispatching to a missing resource or if a target Filter/Servlet throws an error, the container may trigger error handling; monitor `AsyncListener` and error pages so requests do not hang until timeout.

## 10. Timeouts, Client Disconnects, and Resources

Async does not mean requests live indefinitely or cost zero resources. While waiting, the server still holds request/response state, `AsyncContext`, callbacks, timers, and potentially the socket. Set appropriate timeouts for each task type.

Timeouts to coordinate:

- Async timeout in the Servlet container.
- Connect/read/response timeouts of HTTP clients or database operations.
- Reverse proxy/load balancer timeouts.
- Client-side timeouts.

If a proxy timeout is shorter than Tomcat's async timeout, the proxy may close the connection before the application finishes. Callbacks can still fire afterward; the application must handle client disconnects and avoid writing to a closed connection.

Do not retain `HttpServletRequest`, `HttpServletResponse`, `PrintWriter`, or `ServletOutputStream` for use after the async cycle has completed. Never store request/response objects in sessions or static fields. When callbacks need request data, extract required values into immutable objects before releasing the worker thread.

`ThreadLocal`, MDC logging context, and security context are not guaranteed to propagate automatically across threads. If a callback needs user identity, tenant, trace ID, or correlation ID, capture and propagate it explicitly per your framework's conventions, and always clear thread context afterward to prevent cross-request data leaks.

## 11. Security Considerations for Forward, Include, and Async

- Never forward to a client-supplied path without allowlist validation. Avoid turning internal dispatches into internal open redirects or unauthorized resource access paths.
- Never include a JSP or fragment containing sensitive data solely on the assumption that the outer URL was protected. Enforce permissions on target controllers/resources and configure Filter mappings properly.
- Audit dispatcher types on authentication and authorization Filters. A Filter mapped only to `REQUEST` may not run during `FORWARD` or `ASYNC`; target resources must still be protected.
- Do not assume `include()` escapes included content. HTML output must still be contextually encoded to prevent XSS.
- Never let async callbacks access session data or security context without clear synchronization and explicit context propagation rules.
- Bound concurrent async requests and Executor queue sizes; otherwise, clients can accumulate pending tasks and exhaust memory.
- On async timeout or client disconnect, cancel downstream work when possible and release connection/pool resources.

## 12. Tomcat, Jakarta Servlet, and API Namespaces

Examples in this lesson use the `jakarta.servlet` namespace for Tomcat 10 and later. Tomcat 9 and older Servlet versions use `javax.servlet`. When upgrading from Tomcat 9 to Tomcat 10+, migrate dependencies, imports, Filters, Servlets, and third-party libraries to the Jakarta namespace per a migration plan. Never mix `javax.servlet.*` and `jakarta.servlet.*` in the same application.

Dispatcher attribute names also follow the namespace change: `javax.servlet.forward.*`/`javax.servlet.include.*` in legacy APIs and `jakarta.servlet.forward.*`/`jakarta.servlet.include.*` in Jakarta APIs. Using `RequestDispatcher` constants keeps source code free of hardcoded literal strings.

## 13. Common Errors and Diagnostics

| Symptom | Possible cause | What to check |
|---|---|---|
| `IllegalStateException` on `forward()` | Response already committed or request/async lifecycle invalid | Check `response.isCommitted()`, body write order, and dispatches |
| Previously written content vanishes after forward | Container clears uncommitted response buffer before forward | Do not write body before forward; pass data via request attributes |
| Headers/status unchanged after include | Include response wrapper ignores metadata modifications | Set headers/status in the calling Servlet before include |
| Filter runs twice | Filter mapped to both `REQUEST` and `FORWARD`/`INCLUDE`/`ASYNC` | Inspect `DispatcherType` and make logging/logic idempotent |
| Auth filter skips forward/async | Mapping includes `REQUEST` only | Add required dispatcher types and protect target resources |
| `startAsync()` throws `IllegalStateException` | Servlet or a Filter in chain lacks async support; response already committed | Check `isAsyncSupported()`, annotations/XML, and response state |
| Async request hangs until timeout | Missing `complete()`/`dispatch()`, lost callback, or stalled dependency | Register `AsyncListener`, verify timeout and callback lifecycle |
| Async callback writes after completion | Race between timeout, error, and callback | Synchronize completion branch; use atomic flag and handle disconnects |
| Async request loses wrappers | Used `startAsync()` instead of `startAsync(request, response)` | Pass wrappers to the two-argument overload |
| Security context or MDC lost in callback | `ThreadLocal` not propagated automatically | Capture/propagate context per framework and clean up after callback |

When investigating, log `DispatcherType`, request URI, context path, servlet path, path info, async state, request ID, and elapsed time from start to completion. Never log `Cookie`, `Authorization` headers, tokens, or personal data.

## 14. Dispatch and Async Design Checklist

- [ ] Use `forward()` when the target resource is responsible for producing the final response.
- [ ] Use `include()` to assemble output; set status/headers in the calling resource.
- [ ] Verify the response is uncommitted before calling `forward()`.
- [ ] Pass data between Servlets and JSPs via request attributes, never static variables.
- [ ] Understand path rules for `ServletContext.getRequestDispatcher()` vs `ServletRequest.getRequestDispatcher()`.
- [ ] Configure Filters for the appropriate dispatcher types: `REQUEST`, `FORWARD`, `INCLUDE`, `ASYNC`, and `ERROR`.
- [ ] Set `asyncSupported=true` on Servlets and every Filter participating in async routes.
- [ ] Configure async timeouts and handle `onTimeout`/`onError`/`onComplete`.
- [ ] Ensure only one branch calls `complete()` or `dispatch()` per async cycle.
- [ ] Use bounded Executors and release dependency resources on timeout/disconnect.
- [ ] Propagate trace/security context explicitly across thread boundaries.
- [ ] Use `jakarta.servlet` or `javax.servlet` consistently per your Tomcat version.

## Conclusion

`RequestDispatcher.forward()` hands response ownership to a target resource; `include()` inserts a target resource's output into the current response while keeping status/header control in the caller. Servlet asynchronous processing keeps a request open after releasing the initial worker thread, allowing the application to complete the response or re-dispatch via `AsyncContext`. When configured with proper Filter dispatcher types, commit awareness, timeouts, wrappers, and thread-context propagation, these mechanisms keep Tomcat applications cleanly structured and prevent slow I/O from tying up worker threads unnecessarily.
