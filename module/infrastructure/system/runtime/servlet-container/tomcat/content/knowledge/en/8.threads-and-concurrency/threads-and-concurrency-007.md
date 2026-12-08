# Async Servlets and When the Thread Returns to the Container

Servlet asynchronous processing allows an HTTP request to continue existing after the initial Servlet invocation finishes. Tomcat can return the request-processing thread to the pool to serve other requests while the work for the old request is still waiting on a database, an external service, or an I/O event. When the result is ready, the application can ask the container to dispatch the request back or complete the response.

The most important point is when the thread returns: calling `request.startAsync()` only switches the request into a mode capable of asynchronous processing. The current thread still runs the remaining code in the Filter and Servlet. The container can only reuse that thread after the initial dispatch leaves the processing chain. The request remains active until it is dispatched and completed, or completed directly.

## 1. How Do Synchronous Requests Hold Threads?

In synchronous Servlet processing, Tomcat takes a worker thread to handle the request. The thread walks through the Filter Chain, invokes the Servlet, executes business logic, waits on dependencies, and writes the response. When processing finishes, the container completes the request and returns the thread to the pool.

```mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat
    participant W as Request thread
    participant DB as Database
    C->>T: HTTP request
    T->>W: Assign request to worker
    W->>DB: Synchronous query
    DB-->>W: Result
    W-->>T: Finish Servlet and response
    T-->>C: HTTP response
    Note over W,T: Thread returns to pool only after dispatch finishes
```

If the database query takes 2 seconds, the worker thread is typically held throughout that wait, even though the CPU may be nearly idle. When many requests wait on I/O concurrently, available workers drop and new requests must wait.

This model is easy to understand and fits many applications. However, concurrent serving capacity depends on worker count, processing time, and dependency wait time.

## 2. How Does Async Servlet Change the Request Lifecycle?

The Servlet API has supported asynchronous processing since Servlet 3.0. A Servlet or Filter configured to support async can call `request.startAsync()` to begin an async cycle.

High-level flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat
    participant R as Request thread
    participant A as Async task
    participant D as Dependency
    C->>T: HTTP request
    T->>R: Worker handles initial dispatch
    R->>R: Filter chain and Servlet
    R->>T: startAsync()
    Note over R: Thread still executes remaining code
    R-->>T: Initial dispatch ends
    Note over T: Request stays open; worker returns to pool
    T->>A: Async work continues
    A->>D: Call dependency
    D-->>A: Result
    A->>T: dispatch() or complete()
    T-->>C: Complete response
```

Stages:

1. **Initial dispatch:** Tomcat invokes the Filter Chain and Servlet on the request thread.
2. **Start async:** The application calls `startAsync()`; the container creates an `AsyncContext` and retains the request/response for the async cycle.
3. **Initial dispatch ends:** The Servlet method and Filters in the chain return. The container finishes this dispatch and can return the worker thread to the pool.
4. **Asynchronous processing:** Work continues on a container-managed thread or an application executor.
5. **Cycle ends:** The application calls `dispatch()` to continue processing inside the container, or calls `complete()` to finish the request.

`startAsync()` does not automatically spawn a new thread and does not make the request thread vanish at the line where it is called. It changes the request's lifecycle so the container can end the current dispatch while keeping the request active.

A task registered via `AsyncContext.start()` or a separate executor may begin running before the initial dispatch returns. That does not make the initial request thread return any sooner: this thread only leaves request processing once all Filters/Servlets of the initial dispatch finish. If the async task runs concurrently with remaining code in the initial dispatch, the application must avoid concurrent access to the request, response, or shared data.

## 3. Requirements to Use Async

The Servlet must be marked as supporting asynchronous processing. Filters in the request processing chain must also allow async.

With annotations:

```java
@WebServlet(
    urlPatterns = "/reports",
    asyncSupported = true
)
public class ReportServlet extends HttpServlet {
    // ...
}
```

With Filters:

```java
@WebFilter(
    urlPatterns = "/*",
    asyncSupported = true
)
public class RequestLoggingFilter implements Filter {
    // ...
}
```

Or in `web.xml`:

```xml
<servlet>
    <servlet-name>reportServlet</servlet-name>
    <servlet-class>com.example.ReportServlet</servlet-class>
    <async-supported>true</async-supported>
</servlet>

<filter>
    <filter-name>requestLoggingFilter</filter-name>
    <filter-class>com.example.RequestLoggingFilter</filter-class>
    <async-supported>true</async-supported>
</filter>
```

If any Servlet or Filter in the chain does not support async, calling `startAsync()` may throw `IllegalStateException`. When diagnosing, inspect the entire Filter Chain and deployment configuration, not only annotations on the target Servlet.

Async also cannot be started after the request has passed the stage where the container allows switching to async, such as when the response is already committed or the current dispatch has finished. Call `startAsync()` during initial request processing while the request/response are still valid.

## 4. AsyncContext Manages Waiting Requests

`AsyncContext` is the object representing an asynchronous processing cycle. The application retrieves this object from the request and uses it to obtain the request/response, set timeouts, run tasks, dispatch, or complete.

Commonly used methods:

| API | Role |
|---|---|
| `request.startAsync()` | Start async and create `AsyncContext` |
| `async.getRequest()` | Get request bound to the async cycle |
| `async.getResponse()` | Get response bound to the async cycle |
| `async.setTimeout(ms)` | Set wait timeout for the async cycle |
| `async.start(task)` | Request the container to run a task on a container-managed thread |
| `async.dispatch()` | Dispatch the request back to the container |
| `async.complete()` | Complete asynchronous processing |
| `async.addListener(listener)` | Register to monitor async lifecycle events |

Request and response still belong to the original request's lifecycle. Do not cache them or use them after async has completed. When multiple threads are involved, the application must coordinate access and prevent two threads from writing the response concurrently.

## 5. Example: Returning the Request Thread to the Pool While Waiting for a Task

The example below uses `AsyncContext.start()` to run a task on a container-managed thread. The task loads a report, sets the result as a request attribute, and dispatches to the rendering path.

```java
@WebServlet(urlPatterns = "/reports", asyncSupported = true)
public class ReportServlet extends HttpServlet {

    private final ReportService reportService = new ReportService();

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        AsyncContext async = request.startAsync();
        async.setTimeout(30_000);

        async.start(() -> {
            try {
                Report report = reportService.load();

                async.getRequest().setAttribute("report", report);
                async.dispatch("/WEB-INF/views/report.jsp");
            } catch (Exception error) {
                async.getRequest().setAttribute("failure", error);
                async.dispatch("/WEB-INF/views/report-error.jsp");
            }
        });
    }
}
```

This is a lifecycle illustration example. `ReportService` must be configured suitably for the application; the target JSP or servlet is responsible for generating the response. If an error status must be returned, the error handler page can read the `failure` attribute and set the status before the response is committed.

What happens to the request thread:

- `doGet()` calls `startAsync()` and registers the task.
- When `doGet()` returns and the Filter Chain ends, the initial dispatch finishes.
- Tomcat can return the initial dispatch's worker thread to the pool.
- The report-loading task continues on a container-provided thread.
- `dispatch()` asks Tomcat to perform a new dispatch; rendering runs on a container thread.
- When the new dispatch finishes without starting another async cycle, the container completes the request.

If the task runs too long, the thread executing the task remains occupied during that time. Async frees the initial request thread; it does not automatically turn a blocking call into a non-blocking one.

## 6. How Do dispatch() and complete() Differ?

These two common completion approaches solve two different needs.

### dispatch(): Returning to Container Processing

`dispatch()` asks the container to dispatch the request to a web resource. The container picks an appropriate thread to run the Filters/Servlet of the new dispatch. This is a good choice when you want final processing to continue in the normal Servlet flow, such as rendering a JSP or invoking a dedicated response-building Servlet.

Example:

```java
async.dispatch("/reports/render");
```

Dispatch can specify a path within the same web application. Filters mapped for dispatcher type `ASYNC` may be invoked during the asynchronous dispatch. Check Filter mappings to know which Filters execute again.

Dispatch does not mean creating a new HTTP request from the client. It is an internal dispatch of the same request.

### complete(): Ending the Async Request

`complete()` informs the container that the application has finished asynchronous processing. The container finishes the response and ends the request lifecycle.

Conceptual example:

```java
// Call after async work finishes and the response has been validly produced.
async.complete();
```

Use `complete()` when the application has already produced the response and does not need to dispatch to another Servlet/JSP. Do not call both `dispatch()` and `complete()` as two finishing steps of the same cycle. Choose one clear completion path; if a new dispatch starts another async cycle, the new cycle has its own lifecycle.

## 7. AsyncListener: Tracking Complete, Timeout, and Error Events

`AsyncListener` lets the application observe events in the asynchronous lifecycle:

| Callback | When invoked |
|---|---|
| `onComplete()` | Async cycle completes |
| `onTimeout()` | Async cycle exceeds timeout |
| `onError()` | An error occurs during async processing |
| `onStartAsync()` | A new async cycle begins from an asynchronous dispatch |

Example registering a listener:

```java
async.addListener(new AsyncListener() {
    @Override
    public void onComplete(AsyncEvent event) {
        metrics.recordAsyncCompleted();
    }

    @Override
    public void onTimeout(AsyncEvent event) {
        metrics.recordAsyncTimeout();
    }

    @Override
    public void onError(AsyncEvent event) {
        metrics.recordAsyncError();
    }

    @Override
    public void onStartAsync(AsyncEvent event) {
        // Re-register listener if needed to track the new async cycle.
        event.getAsyncContext().addListener(this);
    }
});
```

The code snippet assumes `metrics` is a thread-safe application component. Listeners should not perform heavy work or invoke prolonged blocking dependencies, as callbacks also require threads to execute.

When a request is dispatched and the application calls `startAsync()` again, a new async cycle is created. To keep tracking the new cycle, handle `onStartAsync()` and register listeners for the new cycle per the API contract.

## 8. Timeouts Do Not Automatically Cancel All Background Work

The application can set a timeout on `AsyncContext`:

```java
async.setTimeout(30_000); // 30 seconds
```

The timeout bounds how long the request is permitted to remain in async state per container configuration. When expired, the container notifies registered listeners via `onTimeout()`. The application must decide how to handle it: dispatch to an error page, complete the response, or trigger task cancellation if dependencies support it.

Note that an `AsyncContext` timeout does not automatically stop all work running in an application executor. For example, if a thread is waiting on JDBC or an HTTP client, an async request timeout does not guarantee that the blocking call is immediately canceled. The work may continue holding the thread, connection, or resources after the client has received a timeout.

Design timeouts per layer:

| Layer | Timeout to manage |
|---|---|
| Client | Time client waits for response |
| Reverse proxy / load balancer | Upstream wait timeout |
| Tomcat Connector | Connection or read wait timeout per configuration |
| AsyncContext | Servlet async cycle timeout |
| HTTP client / JDBC | Service call or query timeout |
| Executor | Queue wait time and rejection policy |

When a timeout occurs, propagate cancellation signals to background work if APIs support it, cancel the appropriate Future, and release resources. Do not assume `Future.cancel(true)` always stops I/O or JDBC; dependent libraries must support interruption/cancellation.

## 9. Async Does Not Mean Non-Blocking I/O

This is a common confusion in Tomcat operations:

| Mechanism | What changes |
|---|---|
| NIO Connector | How Tomcat manages sockets and I/O events at the network layer |
| Servlet Async | Request lifecycle; initial request thread can return to pool after initial dispatch |
| Servlet non-blocking I/O | How request and response bodies are read/written via `ReadListener`/`WriteListener` |
| Reactive processing | How data/task flows are expressed and orchestrated per a framework's reactive model |

A Servlet using `AsyncContext` can still invoke blocking JDBC. The initial request thread is released, yet the thread running the task still waits for the database. Similarly, the NIO Connector does not automatically make `request.getInputStream().read()` in a Servlet non-blocking.

To read/write bodies by readiness, the Servlet API provides `ReadListener` and `WriteListener` since Servlet 3.1. This is a separate mechanism, typically combined with async mode. Choose mechanisms based on actual bottlenecks rather than merely renaming methods or rewriting code into callbacks.

## 10. Thread Safety and Data Ownership

Async processing can pass the same request across multiple threads at different times. The application must ensure shared state is accessed safely.

Principles:

- Do not assume the initial request thread and async worker run sequentially if the application introduces concurrency.
- Do not let two threads write to `HttpServletResponse` or commit the response concurrently.
- Only access request/response while the async lifecycle remains valid.
- Synchronize or use thread-safe structures when sharing data between callbacks and workers.
- Do not retain requests, responses, sessions, or Context-bound objects longer than necessary.
- Do not store request data in mutable Servlet fields shared across all requests.
- Release streams, buffers, connections, and resources on complete, timeout, error, or client disconnect.

A Servlet instance typically serves multiple concurrent requests. Servlet fields are not per-request storage. If you need to hold state for one request, use local variables, request attributes, or a dedicated task object with a clear lifecycle.

## 11. Executor Bounds and Load Control

If the application uses a dedicated executor to run async tasks, the executor must be bounded. An unbounded executor can spawn too many threads or pile up queues when dependencies slow down.

Example creating a bounded `ThreadPoolExecutor`:

```java
ExecutorService reportExecutor = new ThreadPoolExecutor(
    8,
    16,
    60L,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(200),
    new ThreadPoolExecutor.AbortPolicy()
);
```

These are illustrative values. Manage executor shutdown alongside the application lifecycle, monitor queues, and handle `RejectedExecutionException` when load exceeds capacity.

Execution options:

- `AsyncContext.start(Runnable)` asks the container to run the task using container-managed threads.
- An application executor allows separate control over workers, queues, and rejection policies.
- Do not manually spawn a new thread per request.
- Do not use an unbounded queue to hide a dependency failing to keep up with load.
- If work is long-running or does not need to keep an HTTP request open, consider putting work into a persistent job queue/background worker and returning an accepted status code to the client.

Async only changes how requests and threads are managed. Total capacity remains bounded by CPU, memory, database connections, external services, and runnable workers.

## 12. Measuring and Troubleshooting Async Servlets

Monitor async requests in flight, async duration, timeouts, errors, dispatches, and executor status separately. Looking only at active request counts or Connector thread counts is insufficient to evaluate behavior.

| Symptom | What to check |
|---|---|
| `startAsync()` throws `IllegalStateException` | Do the Servlet and every Filter in the chain have `asyncSupported=true`; is response already committed? |
| Request thread stays busy long after `startAsync` | Initial dispatch has not returned yet; Servlet/Filter still running or blocked |
| Async request never ends | Missing `complete()` or `dispatch()`; dropped callback |
| Many requests time out | Slow dependency, executor queue, misaligned timeouts, or uncanceled background work |
| Executor queue grows continuously | Task creation rate exceeds processing rate; dependency is the bottleneck |
| Duplicate response writes or committed errors | Multiple threads writing response or multiple branches completing request |
| Low CPU yet async workers are busy | Tasks waiting on database, HTTP client, locks, or I/O |
| Listener misses events on new cycle | Forgot to re-register listener in `onStartAsync()` when request starts new async cycle |

Metrics to track:

- Number of active async requests.
- Duration from `startAsync()` to `complete()` or final dispatch.
- Timeout and error callback rates.
- Dispatch count and async cycles per request.
- Active workers, queue size, and rejected tasks on executors.
- Database/HTTP client wait times and connection pool counts.
- Thread dumps to find blocked threads, deadlocks, or lock holders.
- Endpoint p50/p95/p99 latency, throughput, and error rate.

When investigating, capture thread dumps under high load and correlate with async metrics. If initial request threads have returned to the pool while executor workers are blocked on JDBC, the issue lies in background tasks or dependencies. If request threads remain inside the initial Filter/Servlet, the dispatch has not ended so the container cannot reuse those threads yet.

## 13. When Should You Use Async Servlets?

Async Servlets are useful when a request needs to stay alive while waiting on work without holding the initial request thread. Common cases:

| Scenario | Approach |
|---|---|
| Waiting for external service response | `AsyncContext` with an HTTP client supporting timeouts and cancellation |
| Long-running report generation | `AsyncContext` dispatching to a Servlet/JSP to render results |
| Streaming or uploads/downloads | Consider Servlet non-blocking I/O and backpressure |
| Background job not needing immediate response | Job queue/background worker and polling/callback API |
| Short CRUD, fast dependency responses | Synchronous Servlets are usually simpler and sufficiently effective |
| Heavy CPU work | Bounded executor, load throttling, and CPU control; async does not reduce computation cost |

Do not convert all endpoints to async by default. Async complicates the request lifecycle, requiring timeout, thread safety, error handling, and resource management. Apply it only when wait times and concurrency show a clear benefit.

## 14. Production Async Deployment Checklist

- [ ] Servlet and the entire Filter Chain support async.
- [ ] `startAsync()` is called while request/response are still valid.
- [ ] Exactly where the initial dispatch ends is identified; do not expect the thread to return at the `startAsync` line itself.
- [ ] Completion mechanism is clearly chosen: dispatch back to container or complete.
- [ ] Both `AsyncContext` timeout and per-dependency timeouts are set.
- [ ] `onComplete`, `onTimeout`, `onError`, and new async cycles are handled where needed.
- [ ] Executor has bounded workers and bounded queue; task rejections are handled.
- [ ] Multiple threads never write to the response concurrently.
- [ ] Background work is canceled and resources released on timeout/error/client disconnect.
- [ ] Async request count, latency, timeouts, queues, and dependencies are monitored.
- [ ] Load tested with slow dependencies, client disconnects, and request timeouts.
- [ ] Verified that application shutdown cleanly stops executors and background tasks.

Async Servlets let Tomcat decouple request lifetime from initial request-thread occupancy. The thread only returns to the pool after the initial dispatch finishes; the request stays alive until the application dispatches and completes it or calls `complete()`. Understanding this exact milestone is the foundation for designing executors, timeouts, and error handling without exhausting threads or leaving requests open indefinitely.
