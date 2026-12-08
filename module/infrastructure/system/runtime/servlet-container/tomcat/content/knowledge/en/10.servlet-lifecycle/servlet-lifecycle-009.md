# AsyncContext, dispatch, timeout, and AsyncListener

Servlet asynchronous processing allows an HTTP request to stay alive after the Servlet returns initial control back to Tomcat. While waiting for I/O or results from another service, the worker thread that received the request can be released to handle other work. Once results arrive, the application can write the response via `AsyncContext`, dispatch back to another Servlet or resource, or complete the request.

The core APIs are `request.startAsync()`, `AsyncContext.dispatch()`, `AsyncContext.complete()`, `AsyncContext.setTimeout()`, and `AsyncListener`. They manage the asynchronous lifecycle at the Servlet layer. They do not automatically turn synchronous database or HTTP client calls into non-blocking calls; applications still need asynchronous clients or a bounded Executor to avoid holding threads while waiting.

## 1. Why is Servlet asynchronous processing needed?

In synchronous Servlet processing, Tomcat assigns a worker thread to run Filters and the Servlet. If the Servlet queries a database, calls an HTTP service, or waits for slow I/O, that worker thread is usually held until response processing finishes. When many requests wait simultaneously, the thread pool can exhaust even while CPU utilization remains low.

Async processing decouples the HTTP request lifetime from how long the initial worker thread is occupied:

- Request and response objects remain alive across the async cycle.
- The initial worker thread returns to the container once the current dispatch finishes.
- Work can proceed on an Executor or asynchronous callback.
- Once results are ready, the application writes the response or asks Tomcat to dispatch again.

```mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat
    participant S as Servlet
    participant E as Async service
    C->>T: HTTP request
    T->>S: REQUEST dispatch (worker A)
    S->>S: request.startAsync()
    S-->>T: Initial dispatch ends
    Note over T: Worker A returns to pool
    T->>E: Start async task
    Note over C,E: Request stays open; app awaits result
    E-->>T: Result or error
    T->>S: Write response or ASYNC dispatch (worker B)
    S-->>T: AsyncContext.complete()
    T-->>C: Response completed
```

Async is valuable for long-waiting I/O, long polling, streaming, external service calls, and workflows that keep HTTP responses open. For CPU-bound tasks, async does not make computation faster; you still must bound worker counts and CPU capacity.

## 2. Lifecycle of an async request

An async cycle typically passes through these steps:

1. The client sends a request; Tomcat executes a `REQUEST` dispatch through mapped Filters and the Servlet.
2. The Servlet calls `request.startAsync()` or `request.startAsync(request, response)`.
3. The Servlet and Filters finish the initial dispatch. The container keeps the request/response in async state and returns the worker thread to the pool.
4. The application awaits results via callbacks, `CompletionStage`, I/O events, or an Executor.
5. Once ready, the application calls `AsyncContext.dispatch()` to re-run Filters/Servlet with `DispatcherType.ASYNC`, or writes the response directly and calls `complete()`.
6. If the Servlet inside an async dispatch calls `startAsync()` again, a new async cycle starts. Otherwise, the container completes the request when the async dispatch ends.
7. `AsyncListener` receives callbacks for timeouts, errors, completion, and new async cycle starts.

```mermaid
flowchart TD
    A[REQUEST dispatch] --> B{isAsyncSupported?}
    B -->|No| X[Cannot startAsync]
    B -->|Yes| C[startAsync]
    C --> D[Servlet/Filter returns worker to pool]
    D --> E[Wait for task or I/O]
    E --> F{Result / timeout / error?}
    F -->|Result, write directly| G[Write response]
    G --> H[complete]
    F -->|Result, needs Servlet handling| I[dispatch]
    I --> J[ASYNC Filters and Servlet]
    J --> K{startAsync again?}
    K -->|Yes| D
    K -->|No| L[Container completes request]
    F -->|Timeout or error| M[AsyncListener handles]
    M --> H
```

Keep in mind that `startAsync()` does not complete the request; it only enters async mode. The request ends when the application calls `complete()`, when an async dispatch finishes without starting another cycle, or when the container terminates the request via timeout/error handling.

## 3. Preconditions for starting async

Servlet asynchronous processing has been part of the Servlet API since version 3.0. To call `startAsync()` successfully, the entire request-handling chain must permit async:

- The target Servlet is declared with `asyncSupported=true`.
- Every Filter that participated in processing the request also declares async support.
- The request is currently in a valid dispatch and the response is not yet committed.
- The async cycle has not ended or transitioned into a state where starting async is disallowed.

If any Servlet or Filter in the chain lacks async support, `request.isAsyncSupported()` may return `false`, and calling `startAsync()` throws `IllegalStateException`.

Example Servlet declared via annotation:

```java
@WebServlet(value = "/reports", asyncSupported = true)
public class ReportServlet extends HttpServlet {
    // Handle request asynchronously.
}
```

Or in `web.xml`:

```xml
<servlet>
    <servlet-name>ReportServlet</servlet-name>
    <servlet-class>com.example.web.ReportServlet</servlet-class>
    <async-supported>true</async-supported>
</servlet>
```

Filters must also enable async support:

```java
@WebFilter(urlPatterns = "/*", asyncSupported = true)
public class CorrelationFilter implements Filter {
    @Override
    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {
        chain.doFilter(request, response);
    }
}
```

In `web.xml`, `<async-supported>true</async-supported>` is declared inside the corresponding Filter element. The default value of `asyncSupported` is `false` if omitted.

### 3.1. Two distinct Filter configurations

Do not confuse `asyncSupported` with dispatcher mapping:

| Configuration | Question answered |
|---|---|
| `asyncSupported=true` | Does the Filter/Servlet allow the request to enter async processing? |
| `dispatcherTypes = ASYNC` or `<dispatcher>ASYNC</dispatcher>` | Is the Filter re-invoked when `AsyncContext.dispatch()` triggers an ASYNC dispatch? |

A Filter can support async without being mapped to the ASYNC dispatcher; in that case, it runs on the initial request but not during the async dispatch. Conversely, adding ASYNC to dispatcher mappings does not make a Filter async-supported.

## 4. Starting async with AsyncContext

### 4.1. `startAsync()`

```java
AsyncContext asyncContext = request.startAsync();
```

The no-argument overload uses the container's original request and response objects. If the application uses `HttpServletRequestWrapper` or `HttpServletResponseWrapper`, those wrappers are not retained in an `AsyncContext` created by this overload.

### 4.2. `startAsync(request, response)`

```java
AsyncContext asyncContext = request.startAsync(
        wrappedRequest,
        wrappedResponse);
```

This overload passes the current request/response, preserving any wrappers needed during the async cycle. Passed objects must be valid request/response instances per the Servlet API contract.

`AsyncContext.hasOriginalRequestAndResponse()` indicates whether the `AsyncContext` uses the original request/response. This helps Filters or frameworks verify whether wrappers were preserved.

### 4.3. Common methods

| API | Effect |
|---|---|
| `getRequest()` | Retrieves the async cycle's request |
| `getResponse()` | Retrieves the async cycle's response |
| `setTimeout(long)` | Sets the async cycle timeout in milliseconds |
| `start(Runnable)` | Requests the container to run a task on a container-managed thread |
| `dispatch()` | Dispatches back to the original URI |
| `dispatch(String path)` | Dispatches to a path within the current Context |
| `dispatch(ServletContext, String path)` | Dispatches to a path in the specified Context if cross-context access is allowed |
| `complete()` | Completes the async cycle and response |
| `addListener(AsyncListener)` | Registers a listener tracking the async lifecycle |
| `createListener(Class<T>)` | Instantiates a listener via the web application's instantiation mechanism |

`AsyncContext.start(Runnable)` uses a container-managed thread, which does not mean the task avoids occupying a worker. If the `Runnable` performs long blocking calls, that thread remains blocked for the duration. For truly non-blocking I/O, rely on callbacks from an async HTTP client/driver or a bounded Executor, and dispatch or write the response only when results arrive.

## 5. Dispatching again with AsyncContext

### 5.1. No-argument `dispatch()`

```java
asyncContext.dispatch();
```

The container re-dispatches the request using the original request URI. Filters mapped for `DispatcherType.ASYNC` may execute before the target Servlet.

### 5.2. `dispatch(path)`

```java
asyncContext.dispatch("/reports/render");
```

The path is relative to the current web application's context root and typically starts with `/`. A query string may be appended to pass parameters to the dispatch. Target Servlets read computed data via request attributes:

```java
request.setAttribute("report.result", report);
asyncContext.dispatch("/reports/render");
```

Inside the `/reports/render` Servlet:

```java
Report report = (Report) request.getAttribute("report.result");
response.setContentType("application/json");
response.setCharacterEncoding("UTF-8");
response.getWriter().write(toJson(report));
```

No new HTTP request is made by the client. This is an internal dispatch within the same request lifecycle.

### 5.3. Dispatching to another Context

`dispatch(ServletContext, path)` can dispatch to a different Context when both the container and applications permit cross-context access. On Tomcat, cross-context access must be explicitly enabled on the calling Context. Because this couples separate web applications, use it only with strong justification after evaluating security boundaries, classloaders, and deployment lifecycles.

### 5.4. One dispatch per async cycle

Calling `dispatch()` schedules an ASYNC dispatch and returns. Do not call `dispatch()` or `complete()` again on the same cycle once it transitions into dispatching or completion. If the target Servlet wishes to continue asynchronously, it must invoke `startAsync()` to begin a new cycle within that dispatch.

If the target Servlet does not call `startAsync()` again, the container completes the request when the ASYNC dispatch finishes. This is often overlooked when code dispatches to a rendering Servlet and expects a separate `complete()` call elsewhere.

## 6. `complete()` and ending the request

If the application writes the response directly from a callback, call `complete()` after writing finishes:

```java
HttpServletResponse asyncResponse =
        (HttpServletResponse) asyncContext.getResponse();

asyncResponse.setContentType("text/plain");
asyncResponse.setCharacterEncoding("UTF-8");
asyncResponse.getWriter().write("Report is ready");

asyncContext.complete();
```

After `complete()`:

- The current async cycle ends.
- The container finalizes the response and releases request resources as appropriate.
- Do not read the request or write to the response via expired objects afterward.
- Listeners receive the `onComplete()` callback.

`complete()` can be invoked from an application thread. However, the application must guarantee that only one execution path controls the response and ends the cycle. When a callback finishes concurrently with a timeout or error handler, coordinate using atomic state or locks to avoid writing twice or calling `complete()` multiple times.

## 7. Async request timeouts

An async request could wait indefinitely if no timeout is configured and a dependency fails to respond. Timeouts bound how long requests, sockets, and related resources are held.

### 7.1. Setting per-request timeout

```java
AsyncContext asyncContext = request.startAsync();
asyncContext.setTimeout(20_000); // 20 seconds
```

Timeout is specified in milliseconds. Applications can tailor timeouts per operation type—for example, reports may wait longer than health checks. Avoid disabling timeouts globally, because lost callbacks or hung dependencies can keep requests open indefinitely.

### 7.2. Default timeout on Tomcat Connector

Tomcat provides the `asyncTimeout` attribute on the Connector to configure the default async request timeout. The default is typically 30,000 ms; check the documentation for your specific Tomcat branch. `AsyncContext.setTimeout()` overrides the timeout for a specific request after its async cycle begins.

Example:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    asyncTimeout="30000" />
```

Timeout values must align with reverse proxies, load balancers, clients, databases, and HTTP clients. If a proxy closes connections after 15 seconds while Tomcat waits 30 seconds, the callback may complete after the client has already disconnected.

### 7.3. What happens on timeout?

When an async timeout fires, the container invokes `AsyncListener.onTimeout()`. The application should clearly decide whether to return an error, dispatch to an error handler, or complete the cycle. Inside timeout callbacks, inspect response state and avoid writing if the response is already committed or the client disconnected.

Servlet timeouts do not automatically cancel running database queries, in-flight HTTP calls, or Executor tasks. Store task handles (`Future`, cancellation tokens, or request handles) and explicitly cancel/close downstream work on timeout where supported.

## 8. AsyncListener and lifecycle events

`AsyncListener` receives notifications when an async cycle times out, errors, completes, or starts a new cycle.

| Callback | Meaning | Typical application action |
|---|---|---|
| `onComplete(AsyncEvent)` | Async cycle completed | Record metrics, release application state |
| `onTimeout(AsyncEvent)` | Async timeout occurred | Cancel outstanding work if possible, send timeout response |
| `onError(AsyncEvent)` | Error during async processing | Log error, inspect `event.getThrowable()`, release dependencies |
| `onStartAsync(AsyncEvent)` | A new async cycle started during an async dispatch | Re-register listener on the new cycle if needed |

Listener example:

```java
public class RequestAsyncListener implements AsyncListener {
    @Override
    public void onComplete(AsyncEvent event) {
        metrics.asyncCompleted();
    }

    @Override
    public void onTimeout(AsyncEvent event) {
        metrics.asyncTimedOut();
        cancelOutstandingWork(event);
    }

    @Override
    public void onError(AsyncEvent event) {
        metrics.asyncFailed();
        Throwable cause = event.getThrowable();
        log.error("Async request failed", cause);
        cancelOutstandingWork(event);
    }

    @Override
    public void onStartAsync(AsyncEvent event) {
        // Listeners from the prior cycle are not automatically attached to the new cycle.
        event.getAsyncContext().addListener(this);
    }
}
```

`AsyncEvent` also exposes `getAsyncContext()`, `getSuppliedRequest()`, and `getSuppliedResponse()`. Never log full request/response bodies or sensitive headers inside listeners.

### 8.1. Why re-register the listener?

When an ASYNC dispatch starts a new async cycle with `startAsync()`, the container calls `onStartAsync()` on listeners registered in the previous cycle. Any listener wanting callbacks for the new cycle must re-register itself on the new `AsyncContext`:

```java
@Override
public void onStartAsync(AsyncEvent event) {
    event.getAsyncContext().addListener(this);
}
```

Omitting this step means the listener receives callbacks for the first cycle but misses `onComplete()` or `onTimeout()` for subsequent cycles.

## 9. Example: calling an async service and writing the response

The example below demonstrates combining `CompletionStage` with `AsyncContext`. Assume `reportService.fetchAsync()` genuinely returns asynchronously without blocking Servlet threads. The service's Executor must be bounded and managed with the application lifecycle.

```java
@WebServlet(value = "/reports", asyncSupported = true)
public class ReportServlet extends HttpServlet {
    private final ReportService reportService = ...;

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {

        AsyncContext async = request.startAsync();
        async.setTimeout(20_000);

        AtomicBoolean responseClaimed = new AtomicBoolean(false);

        async.addListener(new AsyncListener() {
            @Override
            public void onComplete(AsyncEvent event) {
                metrics.asyncCompleted();
            }

            @Override
            public void onTimeout(AsyncEvent event) {
                metrics.asyncTimedOut();
                if (responseClaimed.compareAndSet(false, true)) {
                    try {
                        HttpServletResponse asyncResponse =
                                (HttpServletResponse) event.getSuppliedResponse();
                        if (!asyncResponse.isCommitted()) {
                            asyncResponse.sendError(
                                    HttpServletResponse.SC_GATEWAY_TIMEOUT);
                        }
                    } catch (IOException e) {
                        log.warn("Cannot write timeout response", e);
                    } finally {
                        event.getAsyncContext().complete();
                    }
                }
            }

            @Override
            public void onError(AsyncEvent event) {
                metrics.asyncFailed();
            }

            @Override
            public void onStartAsync(AsyncEvent event) {
                event.getAsyncContext().addListener(this);
            }
        });

        reportService.fetchAsync().whenComplete((report, error) -> {
            if (!responseClaimed.compareAndSet(false, true)) {
                return; // Timeout/error path already claimed response handling.
            }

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
                        log.warn("Client disconnected while writing report", e);
                    } finally {
                        async.complete();
                    }
                });
            } catch (IllegalStateException alreadyEnded) {
                // Async cycle may have timed out or completed before callback ran.
                log.debug("Async cycle is no longer active", alreadyEnded);
            }
        });
    }
}
```

This is an illustrative skeleton that must be adapted to `ReportService`'s API and the application's error policy. Specifically:

- `responseClaimed` ensures only one branch takes ownership of writing the response; production code must coordinate timeout, error, cancellation, and completion callbacks.
- On timeout, cancel the underlying task if supported. The snippet above omits the cancellation handle on `CompletionStage`.
- If `async.start()` cannot schedule because the async cycle has ended, never fall back to writing the response from the callback.
- Never write to the response concurrently from two threads. One thread must own writing and completing the response.
- After calling `sendError()`, do not write any additional body content.

## 10. Async dispatch and the Filter chain

When `AsyncContext.dispatch()` is called, Tomcat executes a new dispatch with `DispatcherType.ASYNC`. A Filter is invoked only if its mapping includes `ASYNC`.

Example `web.xml`:

```xml
<filter>
    <filter-name>RequestMetricsFilter</filter-name>
    <filter-class>com.example.web.RequestMetricsFilter</filter-class>
    <async-supported>true</async-supported>
</filter>

<filter-mapping>
    <filter-name>RequestMetricsFilter</filter-name>
    <url-pattern>/*</url-pattern>
    <dispatcher>REQUEST</dispatcher>
    <dispatcher>ASYNC</dispatcher>
</filter-mapping>
```

`async-supported=true` permits the request to initiate async mode; `<dispatcher>ASYNC</dispatcher>` controls whether the Filter executes during the re-dispatch. These are independent settings.

A metrics Filter may be invoked on both `REQUEST` and `ASYNC`. Incrementing a counter on every `doFilter()` call would count the same HTTP request twice. Distinguish dispatch counts from logical request counts, or store tracking state in a request attribute so each logical request is counted once.

## 11. Async processing and non-blocking I/O

Servlet async and non-blocking I/O are related but not synonymous:

- **AsyncContext** decouples the HTTP request lifetime from the initial dispatch's worker thread.
- **Non-blocking I/O** reads/writes stream data only when the stream is ready, via `ReadListener` or `WriteListener`.

Since Servlet 3.1, `ServletInputStream` and `ServletOutputStream` support readiness APIs. For instance, `WriteListener.onWritePossible()` fires when the output stream can accept writes without blocking. Applications must start async processing before registering `ReadListener`/`WriteListener`, check `isReady()` before writing more data, and handle `onError()`.

`AsyncContext` helps while awaiting a backend result; non-blocking I/O helps when streaming large or slow payloads. Both can be combined to hold a request open and flush chunks incrementally without tying up a worker thread while the socket is not ready.

## 12. Thread safety and context propagation

Async processing crosses thread boundaries. Request/response objects, sessions, and business objects can be touched by multiple threads unless ownership is clearly structured.

- Never read/write the same `HttpServletResponse` concurrently from multiple threads.
- Never retain `PrintWriter`, `ServletOutputStream`, request, or response references after the async cycle ends.
- Pass only needed data into callbacks; prefer immutable objects.
- Never assume `ThreadLocal`, MDC, or security contexts automatically follow callbacks.
- When trace IDs, tenants, or user identities are needed, capture and propagate them explicitly via framework support, then clear the thread context afterward.
- Never use an unbounded Executor. Huge queues retain too many requests and objects on the heap.
- Bound pending async tasks and apply backpressure when dependencies overload.

Async does not eliminate database pool, HTTP client pool, or CPU limits. If all async requests queue behind the same small pool, congestion simply builds up at that dependency.

## 13. Timeouts and errors: coordinating across layers

A request passes through multiple timeout layers:

| Layer | Timeouts to consider |
|---|---|
| Tomcat Servlet async | `AsyncContext.setTimeout()` or Connector `asyncTimeout` |
| HTTP client | Connect timeout, response/read timeout, request deadline |
| Database | Pool acquisition timeout, query timeout, transaction timeout |
| Reverse proxy/load balancer | Backend response timeout, idle timeout |
| Client | Request deadline or UI wait limit |

Establish an end-to-end deadline and budget timeouts across dependencies. For example, if the client waits at most 25 seconds, avoid setting Tomcat's async timeout to 60 seconds while a proxy disconnects at 20 seconds without handling client disconnects.

When a timeout or error occurs:

1. Log the request ID, async state, and timeout/error cause.
2. Prevent other callbacks from writing the response once the timeout branch claims ownership.
3. Cancel in-flight queries or HTTP calls if APIs support cancellation.
4. Close or return connection/pool resources.
5. Complete or dispatch the request exactly once.
6. Record separate timeout/error metrics to spotlight slow dependencies.

## 14. Diagnostics in Tomcat

When async requests hang or time out, check:

- Whether the Servlet and every Filter in the request chain have `asyncSupported=true`.
- `request.isAsyncSupported()` and `request.isAsyncStarted()` at key checkpoints.
- Whether the async cycle called `dispatch()` or `complete()`.
- Whether `AsyncListener` was re-registered when a new cycle began.
- Whether callbacks are blocking on an Executor, database pool, or HTTP client pool.
- Whether async timeout is shorter or misaligned compared to proxy and dependency timeouts.
- Whether the client disconnected before the callback finished.
- Whether a race exists between timeout, error, and completion callbacks.

Log `async-start`, `async-dispatch`, `async-timeout`, `async-error`, and `async-complete` milestones alongside the request ID. Track gauges for active async requests, wait-time histograms, timeout/error counters, and post-dispatch processing latency. Access logs typically write only upon request completion, making them insufficient for tracking currently stalled requests.

| Symptom | Common cause | Resolution |
|---|---|---|
| `startAsync()` throws `IllegalStateException` | Servlet/Filter lacks async support or response is committed | Check `isAsyncSupported()`, annotations, and Filter chain |
| Requests never finish | Neither `complete`/`dispatch` called, callback skipped, or dependency hung | Add timeouts, `AsyncListener`, and lifecycle logging |
| `onTimeout()` fires frequently | Timeout too short or slow dependency | Measure per-dependency latency; tune deadlines and capacity |
| Callback runs after response completed | Race between timeout and background task | Use atomic state, cancel tasks, and enforce a single response owner |
| Filter skipped on async dispatch | Missing `ASYNC` dispatcher mapping | Add `ASYNC` mapping if the Filter should re-run |
| Filter runs twice and metrics double | Filter mapped to `REQUEST` and `ASYNC` counts each dispatch as a new request | Separate dispatch metrics from logical request metrics |
| Async still exhausts thread pool | Tasks in `AsyncContext.start()` or Executor block | Use non-blocking I/O clients, bounded pools, and backpressure |
| Lost user/trace context | `ThreadLocal` not propagated to callback threads | Capture and propagate context explicitly |

## 15. Jakarta Servlet and Tomcat versions

Servlet async has existed since Servlet 3.0. Applications on Tomcat 9 use the `javax.servlet` namespace; Tomcat 10 and later use `jakarta.servlet`. API names `AsyncContext`, `AsyncListener`, `AsyncEvent`, and `DispatcherType` serve identical roles, though package imports and dependencies must match the container version.

Examples in this lesson use the Jakarta namespace. Never mix `javax.servlet.*` and `jakarta.servlet.*` in the same application. When upgrading from Tomcat 9 to Tomcat 10+, migrate dependencies and source code before deploying.

## 16. Safe async implementation checklist

- [ ] The Servlet and all Filters in the chain have `asyncSupported=true`.
- [ ] `ASYNC` dispatcher mapping is configured for Filters needing to re-run.
- [ ] The right `startAsync()` overload is chosen to preserve or drop wrappers intentionally.
- [ ] Timeouts match business deadlines and align with proxy/client/dependency timeouts.
- [ ] An `AsyncListener` handles complete, timeout, error, and new cycle starts.
- [ ] Listeners re-register in `onStartAsync()` if tracking subsequent cycles.
- [ ] Each async cycle has exactly one completion or dispatch branch.
- [ ] Callbacks never write responses after `complete()` or concurrently across threads.
- [ ] Background tasks can be canceled on timeout or client disconnect.
- [ ] Executors are bounded with backpressure and queue metrics.
- [ ] `ThreadLocal`, MDC, and security contexts are propagated cleanly.
- [ ] Metrics track active async requests, durations, timeouts, and errors.
- [ ] Correct `javax.servlet` or `jakarta.servlet` namespace matches Tomcat.

## Conclusion

`AsyncContext` manages the asynchronous HTTP request lifecycle. `startAsync()` initiates an async cycle and returns the initial worker thread to Tomcat when the current dispatch exits; `dispatch()` asks the container to re-execute Filters/Servlets with `DispatcherType.ASYNC`; `complete()` finalizes the request; `setTimeout()` and `AsyncListener` control timeouts, errors, and subsequent cycles. Async delivers real benefits only when applications carefully manage callbacks, Executors, dependencies, responses, and thread contexts. Enforcing a single response owner, explicit timeouts, cancellation, and backpressure helps Tomcat handle long-waiting I/O reliably.
