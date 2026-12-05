# Error Dispatch, Asynchronous Processing, and Configuration Support Scope

In a Servlet application, an HTTP request is not always processed in a single dispatch. The Servlet container may resume the request via an `ASYNC` dispatch, transfer to an error page via an `ERROR` dispatch, or forward internally via `FORWARD`. Each dispatch may pass through a different set of filters depending on configuration. This directly affects Spring Session because `SessionRepositoryFilter` wraps the request and response to replace the container's `HttpSession` with a repository-backed session.

When an application uses Spring Session with Redis or JDBC, you must ensure that filters and servlets accessing the session see the same session throughout the request lifecycle. If configuration only fits the initial dispatch while omitting error or async dispatches, an error page or continuation step may read the wrong session, create an unintended new session, or lose updates. The actual support scope depends on dispatch types, filter registration, async support on servlets/filters, filter order, the container, and the Spring Session version.

## 1. A Servlet Request Can Have Multiple Dispatches

The Servlet API defines `DispatcherType` to indicate how a request is currently being processed. Common types include:

| Dispatcher type | Meaning | Example |
|---|---|---|
| `REQUEST` | Initial HTTP request from the client | User opens `/account` |
| `ASYNC` | Request re-dispatched after asynchronous processing | `Callable`, `DeferredResult`, or `AsyncContext.dispatch()` finishes and returns to the container |
| `ERROR` | Container routes the request to an error page or error handler | Servlet throws an unhandled exception or calls `sendError()` |
| `FORWARD` | Server internally forwards to another resource | `RequestDispatcher.forward()` |
| `INCLUDE` | Server includes content from another resource into the current response | `RequestDispatcher.include()` |

A filter is only invoked for the dispatcher types declared in its filter mapping. Beyond mapping, the filter itself may choose to skip certain dispatches. Therefore, registering a filter for URL `/*` alone does not guarantee it runs on every dispatch.

```mermaid
flowchart TD
    A[HTTP request] --> B[REQUEST dispatch]
    B --> C{Processing outcome}
    C -->|Completed| D[Response]
    C -->|Asynchronous processing| E[AsyncContext]
    E --> F[ASYNC dispatch]
    F --> D
    C -->|Unhandled error| G[ERROR dispatch]
    G --> H[Error page or error handler]
    H --> D
    C -->|Internal forward| I[FORWARD dispatch]
    I --> D
```

The diagram illustrates possible branches. A single request does not necessarily pass through all branches; some frameworks may handle errors within the initial dispatch without creating a separate `ERROR` dispatch.

## 2. How Does Spring Session Participate in the Filter Chain?

In a Servlet application, `SessionRepositoryFilter` is the integration point that replaces the container's `HttpSession` storage with Spring Session's repository. The filter reads the session ID from the request via `HttpSessionIdResolver`, queries `SessionRepository`, and provides a request wrapper so application code uses the familiar `HttpSession` API.

Simplified flow in a `REQUEST` dispatch:

1. The browser sends a cookie containing the session ID.
2. `SessionRepositoryFilter` reads the ID and looks up the session in Redis, JDBC, or the configured repository.
3. The request wrapper supplies the session to controllers, security filters, and components using `HttpSession`.
4. When the request ends within the lifecycle managed by the filter, session changes are saved to the repository and the response can update the cookie when needed.

The filter must precede filters that access `HttpSession`, especially Spring Security. If a filter runs before Spring Session and calls session APIs on the unwrapped request, it may receive a container-managed session instead of the repository session. As a result, one part of the application might see an authenticated user while another sees an empty session.

For requests with multiple dispatches, consider both layers below:

- **Filter mapping:** is the filter configured to be invoked by the container for `ASYNC` or `ERROR`?
- **Filter policy:** does the filter skip that dispatch type? Base classes such as `OncePerRequestFilter` decide whether to re-run on async/error dispatches; actual behavior depends on overrides in the specific filter.

Do not manually register a second `SessionRepositoryFilter` if Spring Boot or Spring Session configuration already registers it. Two filters managing sessions can create overlapping wrappers and make session state unpredictable. Inspect the actual filter registration configuration before making changes.

## 3. Error Dispatch and Sessions on Error Pages

### 3.1. When Does an ERROR Dispatch Occur?

An `ERROR` dispatch typically happens when the Servlet container needs to route the request to a configured error page. Common causes include:

- A servlet or filter throws an exception unhandled within the current chain.
- The application calls `HttpServletResponse.sendError(...)`.
- The container selects an error page based on status code or exception type.

In Spring MVC, `@ExceptionHandler`, `@ControllerAdvice`, or `HandlerExceptionResolver` can handle exceptions directly during `DispatcherServlet` processing. In that case, the application can return an error response without the container initiating a separate `ERROR` dispatch. Thus, not every HTTP 4xx or 5xx corresponds to `DispatcherType.ERROR`.

### 3.2. Why Might an Error Page Need a Session?

Error pages sometimes need to read the user's locale, correlation ID, display preferences, or login status to render an appropriate message. If the error page calls `request.getSession(false)`, the request must be properly wrapped by Spring Session so it looks up the session in the repository.

If the `ERROR` dispatch does not pass through the proper session management mechanism, the error page may see a different session from the original request. If it calls `getSession()` instead of `getSession(false)`, the container may create a brand-new local session. A new cookie could overwrite the old cookie or cause the client to send an ID that does not point to the Spring Session repository.

Error pages should prefer data already available in request attributes and read the session only when genuinely necessary. If you only need to check for a session, use `getSession(false)` to avoid creating new sessions inside error-handling flows.

### 3.3. Filter Mapping for ERROR Dispatch

For applications declaring filters in `web.xml`, the mapping can explicitly list the dispatcher types to handle:

```xml
<filter>
    <filter-name>springSessionRepositoryFilter</filter-name>
    <filter-class>org.springframework.web.filter.DelegatingFilterProxy</filter-class>
    <async-supported>true</async-supported>
</filter>

<filter-mapping>
    <filter-name>springSessionRepositoryFilter</filter-name>
    <url-pattern>/*</url-pattern>
    <dispatcher>REQUEST</dispatcher>
    <dispatcher>ASYNC</dispatcher>
    <dispatcher>ERROR</dispatcher>
</filter-mapping>
```

This is an example of manual registration in a Servlet container. The target bean looked up by `DelegatingFilterProxy` must be named `springSessionRepositoryFilter`. If Spring Boot already auto-registers the filter, do not add a second mapping merely to copy this example; adjust the existing registration via the mechanism your application uses.

In Java or Spring Boot configuration, `FilterRegistrationBean` has dispatcher type properties. Conceptual example for a custom filter that needs to run on request, async, and error:

```java
registration.setDispatcherTypes(
    DispatcherType.REQUEST,
    DispatcherType.ASYNC,
    DispatcherType.ERROR
);
registration.setAsyncSupported(true);
```

This snippet only illustrates setting dispatcher types and async support on a registration. Do not use it to create a second registration for `SessionRepositoryFilter` if Spring Session has already registered that filter. Modify the existing registration or container configuration instead.

### 3.4. Nested Error Dispatch

Some containers may execute an error dispatch nested within the same thread and filter chain rather than starting an entirely new dispatch. `OncePerRequestFilter` has special handling for nested error dispatches; subclasses may need to ensure request/response wrappers remain applied in this branch.

Do not assume that merely adding `ERROR` to the mapping handles every nested error scenario. Behavior depends on the container, framework version, and how the filter implements `doFilterNestedErrorDispatch` or its corresponding dispatch policy. If your application has error pages accessing `HttpSession`, test on the exact Servlet container used in deployment.

## 4. Asynchronous Processing in Servlet

### 4.1. What Is an Async Request?

Servlet asynchronous processing allows a request to start work and release the initial request thread back to the container before the response completes. When results are ready, the application can complete the async context or re-dispatch to continue processing in the container.

Spring MVC supports several async styles such as `Callable`, `DeferredResult`, and `WebAsyncTask`. At the lower Servlet layer, applications can use `request.startAsync()` and `AsyncContext`.

Illustrative example with the Servlet API:

```java
@GetMapping("/report/async")
public void reportAsync(HttpServletRequest request,
                       HttpServletResponse response) {
    AsyncContext asyncContext = request.startAsync();
    asyncContext.start(() -> {
        try {
            HttpServletRequest asyncRequest =
                (HttpServletRequest) asyncContext.getRequest();
            HttpSession session = asyncRequest.getSession(false);
            String userId = session == null
                ? "anonymous"
                : String.valueOf(session.getAttribute("userId"));

            HttpServletResponse asyncResponse =
                (HttpServletResponse) asyncContext.getResponse();
            asyncResponse.getWriter().write("Report for " + userId);
            asyncContext.complete();
        }
        catch (IOException ex) {
            asyncContext.complete();
        }
    });
}
```

The example focuses on accessing the request/session inside an async context; real applications must handle exceptions, timeouts, cancellation, and the full response lifecycle. Do not hold onto `HttpServletResponse` or its writer to write after the async context has completed.

### 4.2. asyncSupported Must Be Enabled Across the Entire Relevant Chain

To call `startAsync()`, the Servlet and all filters in the processing chain must allow asynchronous processing. If one filter does not support async, the container may reject starting async and throw `IllegalStateException`.

For filters registered in `web.xml`, the attribute is:

```xml
<filter>
    <filter-name>exampleFilter</filter-name>
    <filter-class>com.example.ExampleFilter</filter-class>
    <async-supported>true</async-supported>
</filter>
```

For Java filter registrations, use `setAsyncSupported(true)` on the registration. Only enable async for a filter when the filter's implementation is safe for async lifecycles and does not hold resources assuming requests always end as soon as `doFilter` returns.

### 4.3. Async Dispatch and Dispatcher Type

When an async context re-dispatches a request, the container creates a dispatch with `DispatcherType.ASYNC`. The filter mapping must include `ASYNC` if the filter needs to run during this dispatch. A filter may still skip async dispatches according to its internal policy, even when the mapping allows the container to call it.

Filters based on `OncePerRequestFilter` can control execution during async dispatches through `shouldNotFilterAsyncDispatch()`. This base class defaults to skipping async dispatches; subclasses can override it to change behavior. Do not arbitrarily override this on framework filters. Check the behavior of the specific filter and Spring Session version in use.

`SessionRepositoryFilter` must ensure `HttpSession` operations throughout the async lifecycle remain mapped to the Spring Session repository. Request wrappers can be carried across `AsyncContext`; how the container preserves wrappers and how the filter handles subsequent dispatches must be verified with integration tests. In particular, if async code accesses the session after the initial filter has finished, determine when changes are saved and ensure the session is not accessed after the request lifecycle completes.

### 4.4. AsyncListener and Completion Lifecycle

The Servlet API provides `AsyncListener` with the following callbacks:

| Callback | Timing |
|---|---|
| `onComplete` | Asynchronous processing has completed |
| `onTimeout` | Async context exceeded its timeout |
| `onError` | An error occurred during async execution |
| `onStartAsync` | A new async cycle was started from the current dispatch |

Example registering a listener to record outcomes:

```java
asyncContext.addListener(new AsyncListener() {
    @Override
    public void onComplete(AsyncEvent event) {
        // Record that the async request completed.
    }

    @Override
    public void onTimeout(AsyncEvent event) {
        // Record timeout and apply application policy.
    }

    @Override
    public void onError(AsyncEvent event) {
        // Record async error.
    }

    @Override
    public void onStartAsync(AsyncEvent event) {
        // If a new async cycle needs a listener, re-register here.
    }
});
```

A listener is an appropriate place to observe lifecycle events and release application-managed resources. Do not use these callbacks to manually save the session via a separate mechanism alongside Spring Session, unless synchronization and race conditions are explicitly designed for. Spring Session manages the repository through its own mechanism; applications should operate through the wrapped `HttpSession` and test commit timing.

## 5. Accessing Sessions During Asynchronous Processing

### 5.1. Do Not Make Thread Assumptions

Async processing can run on a different thread from the initial request thread. Do not assume `ThreadLocal` values from the initial request automatically exist in the async thread. If you need information like user ID, correlation ID, or security context, use the context-propagation mechanism appropriate for Spring MVC/Spring Security or pass the needed data explicitly.

Do not retain request/session objects for use after the async context has completed. After the response completes, the container may reuse or release the associated objects. All accesses must occur within the valid window of the request/async lifecycle.

### 5.2. Do Not Treat Session Attributes as Thread-Safe Data

A session can be accessed concurrently by the main request, an async task, or another request from the same browser. The container is responsible for protecting the internal structure of the session attribute map per the Servlet contract, but the application must still protect mutable objects stored inside attributes.

For example, if a session holds an `ArrayList` and two requests add elements simultaneously, concurrent access can cause lost updates or data corruption. Replace them with immutable data, appropriate concurrent structures, or move business state requiring consistent updates into a transactional database/service.

With a shared repository, multiple instances can also read the same session and write snapshots in different orders. Do not assume every operation on `HttpSession` is an atomic transaction. Keep session data small, explicitly call `setAttribute` after creating new values, and use business-level synchronization where consistency is required.

### 5.3. Do Not Create Unnecessary Sessions

In authorization filters or error handlers, use `request.getSession(false)` if you only need to check whether a session exists. `getSession()` can create a new session if no valid session is found. In async flows, accidentally creating a new session can emit new cookies and cause confusion during error or timeout handling.

## 6. Dispatcher Types and Filter Configuration in Spring Boot

With Spring Boot, Spring Session typically registers `SessionRepositoryFilter` via `DelegatingFilterProxy` and auto-configuration. Do not blindly copy an entire `web.xml` configuration into a Boot project. Instead, identify the filter registration Boot creates and configure dispatcher types/async support on that registration if your application truly needs adjustments.

Points to verify:

1. The `springSessionRepositoryFilter` bean is created exactly once.
2. The filter registration maps the right URLs and is ordered before Spring Security and other filters accessing `HttpSession`.
3. Dispatcher types include `REQUEST`, `ASYNC`, or `ERROR` according to the flows the application needs to support.
4. `asyncSupported` is enabled for the servlet and all filters in the chain participating in async.
5. The `OncePerRequestFilter` policy of a given filter does not skip a dispatch the application expects it to process.
6. Custom filters accessing the session are also registered for the appropriate dispatcher types.

Not every filter needs to run on every dispatcher type. A filter logging initial requests may only need `REQUEST`; authentication or session-accessing filters may also need `ASYNC` and `ERROR` depending on how the application operates. Pick the minimal sufficient scope and avoid re-running non-idempotent logic across multiple dispatches.

## 7. FORWARD and INCLUDE

`FORWARD` and `INCLUDE` typically occur within the same server-side request processing. If the target resource or a filter during forward/include accesses the session, ensure the request wrapper is preserved. Filter mapping can remain limited to `REQUEST` if re-execution on forward/include is unnecessary and the original wrapper propagates properly. If the application needs a filter to execute again on these dispatches, declare the corresponding dispatcher types.

Do not add `FORWARD` and `INCLUDE` by default to every filter. Re-running authentication, auditing, or session-writing logic can create duplicate side effects. Distinguish between the need to preserve the wrapper (so session APIs keep working) and the need to re-run filter logic (to apply processing on the new dispatch).

## 8. Support Scope and Limitations to Understand

Spring Session provides Servlet session integration, but final behavior is determined by a combination of settings:

| Component | What must be right | Risk if missing |
|---|---|---|
| Servlet container | Supports the Servlet version and async API used by the application | Async or dispatcher behavior differs from expectations |
| Filter mapping | Includes dispatcher types the filter must handle | Filter is not invoked on error/async dispatches |
| Filter implementation | Skip/once-per-request policy matches the dispatch | Filter is skipped even though mapping allows it |
| Async support | Servlet and filters in the chain allow async | `startAsync()` may fail |
| Filter ordering | Spring Session runs before components accessing `HttpSession` | Part of the application uses the container's session |
| Request/response wrapper | Wrapper is preserved across async/error lifecycles per container | Secondary request may not see the session repository |
| Repository | Redis/JDBC is reachable and configured consistently | Cannot restore or save session state |
| Session concurrency | Code safely handles multiple concurrent requests | Lost updates or inconsistent session state |

Do not assume that simply adding `@EnableRedisHttpSession` or `@EnableJdbcHttpSession` automatically configures every error page, async callback, and custom filter correctly. The annotation enables repository integration; it does not replace configuring dispatcher types, async support, and the lifecycles of other Servlet components.

## 9. Testing Error Dispatches

Error testing must distinguish exceptions handled within Spring MVC from container error dispatches.

### 9.1. Exceptions Handled Inside DispatcherServlet

Create an endpoint that throws an exception and handles it with `@ControllerAdvice`. Confirm the handler can read session attributes if the request is authenticated. This is usually handled within the initial dispatch; do not treat this result as proof that `ERROR` mapping works.

### 9.2. Container ERROR Dispatch

Create an endpoint that calls `sendError` or lets an exception escape the filter/servlet chain in your test setup. Register an error page or error handler that can inspect `request.getDispatcherType()` and call `getSession(false)`. Confirm:

- The dispatcher type in the error handler is `ERROR`.
- The error handler sees the expected Spring Session session.
- No unintended new container session is created.
- Cookies and response status remain correct after the error page finishes.

Run tests on the exact production container (e.g., Tomcat, Jetty, or Undertow) if nested error dispatch behavior affects your application.

## 10. Testing Async Dispatches and Sessions

An async test suite should verify the request wrapper, repository, and response completion timing:

1. Send a request that creates a session and saves an attribute, such as `userId`.
2. Trigger an async endpoint using `Callable`, `DeferredResult`, or `AsyncContext`.
3. Inside async processing, read the session via the request passed through the async context.
4. Update a simple attribute while the async lifecycle is still valid.
5. Complete or re-dispatch the async request and confirm the change is saved to the repository.
6. Send a new request with the same cookie, optionally to another instance, and confirm the saved attribute is read.
7. Test timeout, cancellation, and error on the async context; confirm resources are released and the response is not written after completion.

Additionally, test two concurrent requests updating the session simultaneously to uncover race conditions. Check `asyncSupported` on the servlet and every filter; otherwise, failures may occur before session logic even runs.

## 11. Common Errors

| Symptom | Possible cause | How to investigate |
|---|---|---|
| Error page cannot read the session | `ERROR` dispatch skips the filter or wrapper is not retained | Check dispatcher mapping, filter policy, and container |
| Error page issues a new session cookie | Handler calls `getSession()` when no session was restored | Use `getSession(false)` if only looking up |
| Async request throws `IllegalStateException` on start | Servlet or a filter in the chain has not enabled async support | Check `asyncSupported` across the whole chain |
| Async callback does not see session attributes | Request wrapper was not propagated or callback runs outside request lifecycle | Check `AsyncContext`, wrappers, and context propagation |
| Session changes are not saved | Response/async lifecycle ended before changes were committed | Check timing of updates and async completion |
| A filter runs twice unexpectedly | Mapped to multiple dispatcher types without checking dispatch type | Check `DispatcherType` and idempotency |
| Inconsistent security context | Incorrect filter order or async security context propagation | Check filter order and Spring Security async configuration |
| Error only occurs in production | Container or registration differs from test environment | Reproduce on the exact Servlet container and deployment setup |

## 12. Implementation Principles

- Clearly understand the differences among `REQUEST`, `ASYNC`, `ERROR`, `FORWARD`, and `INCLUDE`.
- Place the Spring Session filter before filters that access `HttpSession`, especially Spring Security.
- Add only the dispatcher types the application needs, while checking each filter's skip policy.
- Enable `asyncSupported` on the servlet and all filters in the async chain.
- Keep request/response wrappers valid across the async lifecycle and do not use objects after completion.
- Use `getSession(false)` in error handlers and session-checking logic.
- Ensure thread safety for mutable objects in the session; do not treat the session as an atomic transaction.
- Test container error dispatches separately from Spring MVC exception handlers; test async flows against a real repository.
- Verify behavior on the exact Servlet container and Spring Session version being deployed.

Spring Session enables Servlet applications to store `HttpSession` in a shared repository, yet async and error dispatches still follow the Servlet lifecycle. To keep sessions consistent across every processing branch, configure filter mappings, async support, filter ordering, and request wrappers appropriately; then test on the exact container and repository the system will run in production.
