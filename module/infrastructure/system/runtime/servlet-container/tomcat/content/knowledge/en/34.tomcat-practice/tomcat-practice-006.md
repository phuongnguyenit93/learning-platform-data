# Experimenting with Timeouts and Async Servlets

Apache Tomcat supports asynchronous request processing through the Servlet API. This mechanism lets a servlet return control to the container while request work waits on I/O or a background task. When the task finishes, the application can write the response, call `complete()`, or `dispatch()` to resume processing on a container thread.

This lab builds a servlet with configurable processing duration, sets a per-request timeout, observes `AsyncListener` callbacks, and compares behavior when work completes before or after the deadline. Along the way, you will distinguish Servlet async timeouts from connection timeouts, reverse proxy timeouts, and downstream service timeouts.

Examples use the `jakarta.servlet` namespace, suitable for Tomcat 10 and later. Tomcat 9 uses the `javax.servlet` namespace; when running on Tomcat 9, update imports and Servlet API dependencies to match that version.

## Lab Objectives

After this lesson, you will be able to:

- Enable async processing for a servlet and every filter in the request chain.
- Use `AsyncContext`, `AsyncListener`, `setTimeout()`, `complete()`, and `dispatch()` with proper lifecycle management.
- Reproduce both the task completing before timeout and the timeout firing first.
- Distinguish async Servlet timeouts from `connectionTimeout`, `keepAliveTimeout`, client timeouts, and reverse proxy timeouts.
- Recognize that background work may continue running after an async response has timed out.
- Design thread pools, error handling, and task cancellation suitable for production load.

## 1. Understanding the Async Servlet Lifecycle

In synchronous handling, Tomcat invokes a servlet on a request-processing thread. That thread normally stays busy until the servlet returns and the response completes. If the servlet waits a long time on an external service, the thread sits idle while holding container capacity even though no response data is ready.

With an async Servlet, the servlet calls `request.startAsync()` and returns. The container can release the request-processing thread to serve other requests. Remaining work proceeds on another thread or is handed off to an executor. Once results arrive, the application completes the response or dispatches the request back to the container.

~~~mermaid
sequenceDiagram
    participant Client
    participant Tomcat
    participant Servlet
    participant Worker
    Client->>Tomcat: HTTP request
    Tomcat->>Servlet: call doGet()
    Servlet->>Tomcat: startAsync(), setTimeout()
    Servlet-->>Tomcat: doGet() returns
    Note over Tomcat: Request enters async state
    Tomcat->>Worker: run background task
    alt Task finishes before timeout
        Worker->>Tomcat: write response, complete()
        Tomcat-->>Client: HTTP response
    else Timeout fires first
        Tomcat->>Servlet: AsyncListener.onTimeout()
        Servlet->>Tomcat: write appropriate error, complete()
        Tomcat-->>Client: HTTP 503
        Note over Worker: Background task may still be running
    end
~~~

Async processing does not convert a blocking I/O call into non-blocking I/O. It simply lets the initial request thread return to the container while work continues elsewhere. If the worker still performs blocking JDBC calls, waits on a synchronous HTTP client, or sleeps for long intervals, that worker thread remains occupied.

For true non-blocking I/O, the Servlet API provides `ReadListener` and `WriteListener` along with `ServletInputStream.isReady()` and `ServletOutputStream.isReady()`. That is a separate mechanism typically used when streaming large payloads or holding long-lived connections.

## 2. Requirements for Asynchronous Processing

### 2.1 Enabling Async on the Servlet

With annotations, declare `asyncSupported = true`:

~~~java
@WebServlet(
    name = "AsyncLabServlet",
    urlPatterns = "/async-lab",
    asyncSupported = true
)
public class AsyncLabServlet extends HttpServlet {
    // doGet() implemented in the lab section
}
~~~

If declaring the servlet in `web.xml`, set `<async-supported>`:

~~~xml
<servlet>
    <servlet-name>AsyncLabServlet</servlet-name>
    <servlet-class>demo.AsyncLabServlet</servlet-class>
    <async-supported>true</async-supported>
</servlet>

<servlet-mapping>
    <servlet-name>AsyncLabServlet</servlet-name>
    <url-pattern>/async-lab</url-pattern>
</servlet-mapping>
~~~

### 2.2 Checking the Entire Filter Chain

Every filter participating in request handling must also support async. If any filter in the chain lacks async support, calling `startAsync()` fails and the container throws `IllegalStateException`.

With annotations:

~~~java
@WebFilter(urlPatterns = "/*", asyncSupported = true)
public class RequestLoggingFilter implements Filter {
    // Filter implementation
}
~~~

In `web.xml`, add `<async-supported>true</async-supported>` inside each relevant `<filter>` element. Do not enable async only on the servlet while overlooking authentication, logging, tracing, or response compression filters.

You can check support right before starting async:

~~~java
if (!request.isAsyncSupported()) {
    response.sendError(HttpServletResponse.SC_INTERNAL_SERVER_ERROR,
            "Async processing is not supported by this request chain");
    return;
}
~~~

### 2.3 Choosing the Right Servlet Namespace

| Environment | Namespace | Notes |
|---|---|---|
| Tomcat 9 | `javax.servlet.*` | Servlet 4.0 |
| Tomcat 10.0 / 10.1 | `jakarta.servlet.*` | Jakarta Servlet 5.0 / 6.0 respectively |
| Tomcat 11 | `jakarta.servlet.*` | Jakarta Servlet 6.1 |

The Servlet API dependency is compile-time only and should use `provided` scope in Maven because Tomcat supplies it at runtime. Never package another copy of the Servlet API inside `WEB-INF/lib`; mixing namespaces or API versions causes class-loading and linkage errors.

Example dependency targeting Tomcat 10.1:

~~~xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>provided</scope>
</dependency>
~~~

For Tomcat 11, pick Jakarta Servlet API 6.1 accordingly. Always match the API version to the actual Tomcat branch in use.

## 3. Distinguishing Timeout Types

A request traverses multiple layers. Each layer can maintain its own timeout clock, so a generic "request timeout" message is never enough to pinpoint the cause.

| Timeout | Scope | Meaning |
|---|---|---|
| `AsyncContext.setTimeout()` | Single async request | Limit on how long the container waits for the async request to complete or dispatch |
| Connector `asyncTimeout` | Async requests on a Connector | Default timeout for async requests if the application sets none |
| `connectionTimeout` | New HTTP connection | Limit waiting for initial request data per Connector config |
| `keepAliveTimeout` | Keep-alive connection | Limit waiting for the next request on a connection after the prior request finishes |
| Client timeout | Caller invoking Tomcat | Limit on how long the client waits to connect or receive a response |
| Reverse proxy / load balancer timeout | Proxy-to-upstream hop | Limit on how long the proxy waits for Tomcat or upstream data |
| JDBC / HTTP client timeout | Downstream service calls | Limit on connecting, reading data, or executing a query |
| Session timeout | User session | Inactivity period before session expiration; not a request timeout |

### 3.1 Per-Request Timeout

After calling `startAsync()`, the application can configure a deadline:

~~~java
AsyncContext async = request.startAsync();
async.setTimeout(2_000L);
~~~

Values are in milliseconds. Zero or negative values indicate no async timeout per the Servlet API. In production, disable timeouts only when explicit lifecycle controls and resource bounds are in place.

### 3.2 Tomcat Default Timeout

Tomcat's HTTP Connector provides the `asyncTimeout` attribute in milliseconds. On Tomcat 10.1, the default is 30,000 ms unless configured otherwise. Applications can override it per request via `AsyncContext.setTimeout()`.

Example:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    asyncTimeout="30000"
    connectionTimeout="20000"
    keepAliveTimeout="15000" />
~~~

These attributes govern different phases. Never use `connectionTimeout` as a substitute for business-processing timeouts; never expect `asyncTimeout` to enforce timeouts on SQL queries or outbound HTTP calls.

### 3.3 Coordinating Timeouts Across Layers

If Tomcat's async timeout is 10 seconds while a proxy cuts off upstream connections after 5 seconds, clients get proxy errors before Tomcat fires its timeout. If a JDBC query lacks a timeout, a worker can keep holding a connection and thread long after the client gave up.

A sound configuration establishes a time budget across the full flow:

~~~text
Client
  |-- client deadline ------------------------------|
  Reverse proxy
       |-- upstream/read timeout -------------------|
       Tomcat
            |-- async request timeout --------------|
            Worker
                 |-- HTTP/JDBC operation timeout ---|
~~~

Set downstream operation timeouts short enough that the application still has time to construct an error response and complete the request. Account for processing, queuing, retries, and response writing. Avoid retries inside a worker that extend past the original request deadline.

## 4. Lab: Building an Async Servlet with Timeout Handling

We will build `/async-lab`. The `delayMs` parameter simulates background work taking a specified duration. The Servlet sets a 2-second timeout:

- If `delayMs` is below 2,000, the worker returns HTTP 200.
- If `delayMs` is above 2,000, the timeout callback returns HTTP 503.
- The simulated worker may still finish sleeping after the client already received 503. This makes it obvious that response timeout does not automatically cancel background work.

Values right around 2,000 ms create a race between the worker and the timeout callback; outcomes then depend on scheduler timing. Use 500 ms and 5,000 ms so the two test cases stay clearly separated.

### 4.1 Complete Source Code

~~~java
package demo;

import jakarta.servlet.AsyncContext;
import jakarta.servlet.AsyncEvent;
import jakarta.servlet.AsyncListener;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.concurrent.atomic.AtomicBoolean;

@WebServlet(
    name = "AsyncLabServlet",
    urlPatterns = "/async-lab",
    asyncSupported = true
)
public class AsyncLabServlet extends HttpServlet {

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response)
            throws ServletException, IOException {

        long delayMs = 5_000L;
        String rawDelay = request.getParameter("delayMs");

        if (rawDelay != null) {
            try {
                delayMs = Long.parseLong(rawDelay);
            } catch (NumberFormatException ex) {
                response.sendError(
                    HttpServletResponse.SC_BAD_REQUEST,
                    "delayMs must be an integer"
                );
                return;
            }
        }

        if (delayMs < 0 || delayMs > 15_000L) {
            response.sendError(
                HttpServletResponse.SC_BAD_REQUEST,
                "delayMs must be between 0 and 15000"
            );
            return;
        }

        if (!request.isAsyncSupported()) {
            response.sendError(
                HttpServletResponse.SC_INTERNAL_SERVER_ERROR,
                "Async is not supported by this request chain"
            );
            return;
        }

        final long workDelayMs = delayMs;
        AsyncContext async = request.startAsync();
        async.setTimeout(2_000L);

        // Only one branch may finalize the response.
        AtomicBoolean terminal = new AtomicBoolean(false);

        async.addListener(new AsyncListener() {
            @Override
            public void onComplete(AsyncEvent event) {
                log("Async request completed");
            }

            @Override
            public void onTimeout(AsyncEvent event) throws IOException {
                if (terminal.compareAndSet(false, true)) {
                    AsyncContext eventContext = event.getAsyncContext();
                    try {
                        HttpServletResponse asyncResponse =
                            (HttpServletResponse) eventContext.getResponse();

                        if (!asyncResponse.isCommitted()) {
                            asyncResponse.setStatus(
                                HttpServletResponse.SC_SERVICE_UNAVAILABLE
                            );
                            asyncResponse.setContentType(
                                "text/plain;charset=UTF-8"
                            );
                            asyncResponse.getWriter().write(
                                "Async timeout after 2000 ms"
                            );
                        }
                    } finally {
                        eventContext.complete();
                    }
                }
            }

            @Override
            public void onError(AsyncEvent event) throws IOException {
                if (terminal.compareAndSet(false, true)) {
                    AsyncContext eventContext = event.getAsyncContext();
                    try {
                        HttpServletResponse asyncResponse =
                            (HttpServletResponse) eventContext.getResponse();

                        if (!asyncResponse.isCommitted()) {
                            asyncResponse.sendError(
                                HttpServletResponse.SC_INTERNAL_SERVER_ERROR
                            );
                        }
                    } finally {
                        eventContext.complete();
                    }
                }

                log("Async request error", event.getThrowable());
            }

            @Override
            public void onStartAsync(AsyncEvent event) {
                // Listeners are not automatically re-registered on a new async cycle.
                terminal.set(false);
                event.getAsyncContext().addListener(this);
            }
        });

        async.start(() -> {
            try {
                Thread.sleep(workDelayMs);

                if (terminal.compareAndSet(false, true)) {
                    try {
                        HttpServletResponse asyncResponse =
                            (HttpServletResponse) async.getResponse();

                        if (!asyncResponse.isCommitted()) {
                            asyncResponse.setContentType(
                                "text/plain;charset=UTF-8"
                            );
                            asyncResponse.getWriter().write(
                                "Work completed after " + workDelayMs + " ms"
                            );
                        }
                    } catch (IOException | RuntimeException ex) {
                        log("Cannot write async response", ex);
                    } finally {
                        async.complete();
                    }
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();

                if (terminal.compareAndSet(false, true)) {
                    try {
                        HttpServletResponse asyncResponse =
                            (HttpServletResponse) async.getResponse();

                        if (!asyncResponse.isCommitted()) {
                            asyncResponse.sendError(
                                HttpServletResponse.SC_SERVICE_UNAVAILABLE,
                                "Background work was interrupted"
                            );
                        }
                    } catch (IOException ioException) {
                        log("Cannot write interruption response", ioException);
                    } finally {
                        async.complete();
                    }
                }
            }
        });
    }
}
~~~

`terminal` uses `compareAndSet(false, true)` so only one branch is permitted to finalize the response. The worker and timeout callback can run nearly simultaneously; without arbitration, both could write to the response or both could call `complete()`.

In this example, `AsyncContext.start()` asks the container to run the task via container thread management. `Thread.sleep()` merely simulates processing duration. Production applications should replace it with bounded operations having explicit timeouts, such as HTTP client calls, JDBC queries, or resource-bounded background tasks.

The example also shows registering the listener before starting the worker. When a request enters a fresh async cycle after `dispatch()` and calls `startAsync()` again, `onStartAsync()` re-registers the listener for the new cycle.

### 4.2 Deploying to Tomcat

Package the application into a WAR, e.g. `async-lab.war`, and deploy it to Tomcat's `webapps` directory or via your environment's deployment mechanism.

When using Maven, set the Servlet API dependency to `provided` scope. Do not embed the Servlet API inside the WAR. After deployment, confirm in Tomcat logs that the application initialized cleanly and the servlet mapped to the expected URL.

Example endpoint when context path is `async-lab`:

~~~text
http://localhost:8080/async-lab/async-lab?delayMs=500
~~~

Adjust the URL if your context path or port differs.

### 4.3 Experiment A: Worker Completes Before Timeout

Call the endpoint with a 500 ms delay:

~~~bash
curl -i "http://localhost:8080/async-lab/async-lab?delayMs=500"
~~~

Expected result:

~~~http
HTTP/1.1 200
Content-Type: text/plain;charset=UTF-8

Work completed after 500 ms
~~~

The response typically returns in about half a second plus network and processing overhead. In application logs, `onComplete()` is recorded when the async request finishes.

### 4.4 Experiment B: Timeout Fires Before Worker Completes

Call the endpoint with a 5-second delay:

~~~bash
curl -i "http://localhost:8080/async-lab/async-lab?delayMs=5000"
~~~

Expected result is HTTP 503 after roughly 2 seconds:

~~~http
HTTP/1.1 503
Content-Type: text/plain;charset=UTF-8

Async timeout after 2000 ms
~~~

After the client receives 503, the simulated worker continues sleeping until 5 seconds elapse. Upon waking, the worker checks `terminal`; because the timeout callback already set it to `true`, the worker skips writing and does not call `complete()` a second time.

Remember this operational lesson: a request timeout does not automatically abort JDBC queries, HTTP calls, or executor tasks. Without explicit cancellation, timed-out tasks continue consuming threads, connections, and resources.

### 4.5 Experiment C: Varying the Per-Request Timeout

Try changing `async.setTimeout(2_000L)` to 8 seconds and calling with `delayMs=5000`. The worker now has enough time and returns HTTP 200.

Next, set the timeout to 1 second and call the same endpoint. The request finishes with HTTP 503 before the worker completes.

Never allow clients to supply arbitrarily large timeouts in production. When timeouts vary by operation type, look up values from server-side configuration with maximum bounds and access controls.

### 4.6 Experiment D: Client-Side Timeout

Keep the servlet's async timeout at 2 seconds, but cap the client's wait time to 1 second:

~~~bash
curl --max-time 1 -i "http://localhost:8080/async-lab/async-lab?delayMs=5000"
~~~

The client exits with curl's timeout error (exit code 28) before Tomcat fires `onTimeout()`. This is not an HTTP 503 from the servlet because the client stopped waiting before any response was sent. The worker may still keep running. Inspect Tomcat and application logs to confirm whether the request entered the async phase and whether the task was canceled.

## 5. Observing Timeouts and Request Lifecycle

### 5.1 Using AsyncListener to Capture Lifecycle Events

The four key callbacks:

| Callback | When Invoked | What to Do |
|---|---|---|
| `onComplete()` | Async cycle finishes | Record metrics, close trace spans, release per-request resources |
| `onTimeout()` | Async request exceeds deadline | Write timeout response or dispatch to timeout handler |
| `onError()` | Error occurs during async handling | Log cause, set error status if response is uncommitted |
| `onStartAsync()` | Request begins a new async cycle | Re-register listener if continued tracking is needed |

Never run long blocking operations inside callbacks. Callbacks should execute quickly to avoid slowing down the container. Do not write to the response if it is already committed or another branch already completed.

### 5.2 Logging Effectively

In real applications, logs should include a request or trace ID, sanitized URL, start timestamp, elapsed duration, completion vs. timeout outcome, and exception type. Never log access tokens, cookies, session IDs, or sensitive request payloads.

Useful metrics:

- Active async requests.
- Counts of completed, timed-out, errored, and rejected requests.
- End-to-end latency from request arrival to completion.
- Queue depth and active worker count.
- Tasks continuing to run after request timeout.
- Timeout counts broken down across JDBC, HTTP clients, and reverse proxies.

Tracking Tomcat timeouts separately from dependency timeouts pinpoints which layer caused the failure.

## 6. AsyncContext.complete() vs. dispatch()

The two operations serve different purposes:

- `complete()` notifies the container that async processing is finished and the response can be finalized.
- `dispatch()` hands the request back to another servlet or path so the container resumes processing on a container thread.

Example dispatching to a result-rendering servlet:

~~~java
AsyncContext async = request.startAsync();
async.setTimeout(5_000L);

async.start(() -> {
    try {
        // Perform background work and store result as a request attribute.
        async.getRequest().setAttribute("result", "done");

        // Hand control back to the container.
        async.dispatch("/async-result");
    } catch (RuntimeException ex) {
        log("Async dispatch failed", ex);
        async.complete();
    }
});
~~~

The target servlet reads the attribute and generates the response:

~~~java
@WebServlet("/async-result")
public class AsyncResultServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response)
            throws IOException {

        Object result = request.getAttribute("result");
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().write(String.valueOf(result));
    }
}
~~~

When using `dispatch()`, do not also call `complete()` for the same cycle. The container dispatches the request; if the target servlet calls `startAsync()`, a new async cycle starts. Otherwise, the container finishes the request after the dispatched servlet returns.

Calling `dispatch()` after the async context has already completed or dispatched throws `IllegalStateException`. Structure each request with a single unambiguous termination path.

## 7. Timeout Does Not Equal Task Cancellation

A common design flaw is assuming `onTimeout()` stops the worker. In reality, the servlet container manages the async response lifecycle; it does not know how to cancel an in-flight SQL statement, outbound HTTP request, or computation inside application code.

To cancel work, the application must retain a reference to the task or cancellation handle. For instance, with a `Future`, you can invoke `cancel(true)` on timeout; however, thread interruption is only a cooperative signal. Worker code and underlying libraries must respond to interruption or cancellation.

~~~java
Future<?> future = executor.submit(() -> {
    // Work must check interruption or a cancellation token.
});

// On request timeout:
future.cancel(true);
~~~

Never call `Future.cancel(true)` and assume a database query immediately stopped. JDBC drivers may require statement query timeouts or explicit cancel calls. HTTP clients need connect timeouts, response/read timeouts, and request-abort APIs. Every dependency needs its own timeout and cancellation strategy.

When a client disconnects, do not assume background tasks halt automatically either. Decide per business semantics whether work should abort immediately, finish committing a transaction, or move to a detached background job.

## 8. Managing Threads and Queues in Tomcat

### 8.1 Async Frees Request Threads Without Eliminating Work Cost

An async request still needs resources to finish its work. Spawning a thread per request or pushing tasks onto an unbounded queue can exhaust memory, exhaust threads, or cause widespread latency spikes.

For short tasks, `AsyncContext.start()` is convenient to demonstrate container-managed execution. For long-blocking tasks or heavy load, consider a dedicated executor with:

- Maximum workers sized to CPU and downstream dependency limits.
- A bounded queue size.
- An explicit overload rejection policy.
- Clean shutdown when the application undeploys or Tomcat stops.
- Metrics for active workers, queue depth, rejections, and wait time.

Never call `new Thread()` per request. Never use `Executors.newCachedThreadPool()` or unbounded queues without load analysis and resource bounds.

### 8.2 Handling Executor Rejections

When the queue fills, the executor throws `RejectedExecutionException`. The application must close out the async context and return a meaningful status such as 503 rather than letting the request hang until timeout.

Example handling structure:

~~~java
try {
    executor.execute(() -> {
        // Background work.
        // Write response only if request has not timed out or completed.
    });
} catch (RejectedExecutionException ex) {
    if (terminal.compareAndSet(false, true)) {
        try {
            HttpServletResponse asyncResponse =
                (HttpServletResponse) async.getResponse();

            if (!asyncResponse.isCommitted()) {
                asyncResponse.sendError(
                    HttpServletResponse.SC_SERVICE_UNAVAILABLE,
                    "Server is busy"
                );
            }
        } finally {
            async.complete();
        }
    }
}
~~~

Executors should be initialized and shut down in sync with the application lifecycle, such as via a `ServletContextListener`. Self-managed pools must shut down on undeploy to prevent retaining the old classloader and leaking memory.

## 9. Load Experiment: Comparing Sync and Async

You can compare a synchronous endpoint simulating a 2-second wait against an async endpoint with the same simulated work time. Run concurrent load with identical request counts, Connector settings, and dependency limits.

Observe:

| Metric | Meaning |
|---|---|
| Request throughput | Completed requests per second |
| p50 / p95 / p99 latency | Typical and tail latency |
| Busy threads | Active threads in Connector/executor |
| Queue depth | Tasks waiting to run |
| CPU | Processing and context-switch overhead |
| Memory | Heap, native memory, and retained references |
| Timeout/rejection rate | Share of requests failing to finish or rejected |

Async reduces request-processing threads tied up waiting, yet it does not guarantee higher throughput. If the executor, database connection pool, or backend API is already saturated, async simply shifts the bottleneck to another resource.

When benchmarking, keep payload, simulated duration, connection counts, timeouts, and environment fixed. Never compare a sync run against an async run with different pool settings and draw conclusions from a single number.

## 10. Troubleshooting Common Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `startAsync()` throws `IllegalStateException` | Servlet or a filter in the chain lacks async support; request already completed or in invalid state | Check `isAsyncSupported()`, annotations, and filter configurations |
| Client gets 503 after a fixed delay | Async timeout or proxy timeout | Compare `onTimeout()` log timestamps, access logs, and proxy logs |
| Client disconnects but worker keeps running | Timeout/disconnect does not cancel background work | Inspect cancellation, Futures, and dependency timeouts |
| Async request hangs indefinitely | Missing `complete()` or `dispatch()`; worker stalled | Check async state, thread dumps, and listener logs |
| Response written twice or committed error | Worker and timeout callback both write response | Use terminal-state arbitration such as `AtomicBoolean` |
| Queue grows continuously | Tasks arrive faster than processed or workers blocked | Check queue depth, active workers, and dependency times |
| Old threads remain after undeploy | Application-created executor was not shut down | Check `ServletContextListener` and executor lifecycle |
| Logging filter misses request end | Filter ignores async dispatches or listener not re-registered | Check async dispatches, `onStartAsync()`, and filter dispatcher types |

When investigating, collect timestamps across the client, reverse proxy, and Tomcat. If the client fails after exactly 5 seconds while Tomcat logs `onTimeout()` at 30 seconds, inspect proxy timeouts. If Tomcat times out at 2 seconds while the worker continues running, inspect task cancellation.

## 11. Production Deployment Checklist

- [ ] Servlet is marked `asyncSupported=true`.
- [ ] Every filter in the request chain supports async.
- [ ] Servlet API namespace and version match Tomcat.
- [ ] Every async request has a finite timeout aligned with business requirements.
- [ ] All success, timeout, error, and rejection paths cleanly complete or dispatch the request.
- [ ] Only one execution path can write the response and complete the async context.
- [ ] JDBC and HTTP clients have independent timeouts; tasks support cancellation.
- [ ] Executors have bounded workers and queues with overload rejection handling.
- [ ] Executors shut down cleanly when the application undeploys.
- [ ] Logs and metrics distinguish Tomcat, proxy, client, and dependency timeouts.
- [ ] Scenarios tested: worker completes before timeout, timeout before worker, and concurrent load.

## 12. Self-Check Exercises

1. What happens to the request thread after a servlet calls `startAsync()` and returns?
2. Why can `startAsync()` still fail even when `asyncSupported=true` is set on the servlet if one filter lacks async support?
3. What does `AsyncContext.setTimeout(2000)` govern? Does it automatically halt a running SQL query?
4. Distinguish `asyncTimeout`, `connectionTimeout`, and `keepAliveTimeout` in Tomcat.
5. When `onTimeout()` and the worker finish almost simultaneously, how do you prevent writing the response twice?
6. When should you use `dispatch()` instead of `complete()`?
7. Why can an executor with an unbounded queue destabilize a system even after freeing Tomcat request threads?
8. If a proxy returns 504 before Tomcat invokes `onTimeout()`, which layer should you inspect?
9. Why does `Future.cancel(true)` not guarantee every JDBC query or HTTP call stops?
10. Which metrics should you monitor to detect async worker saturation?

## References

- [Apache Tomcat 10.1 – HTTP Connector Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html)
- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/)
- [Jakarta Servlet API – AsyncContext](https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/AsyncContext.html)
- [Jakarta Servlet API – AsyncListener](https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/AsyncListener.html)

When deploying on another Tomcat release, verify against that branch's documentation and supported Servlet API. Examples in this guide illustrate the Servlet async lifecycle; actual timeouts also depend on Connector, proxy, client, and downstream service configurations.
