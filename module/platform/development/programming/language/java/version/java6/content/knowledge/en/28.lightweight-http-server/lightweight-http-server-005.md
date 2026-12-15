# Executor and Concurrent Request Handling

## 1. Why Does a Small HTTP Server Still Need a Concurrency Strategy?

`com.sun.net.httpserver.HttpServer` is the lightweight HTTP server bundled with the JDK, suitable for **embedded endpoints, internal tools, development, testing, health/metrics endpoints, or small HTTP applications** when you control security and operational requirements. Introduced in **Java 6**, this API lives in the **`jdk.httpserver`** module in modern Java and remains supported in **Java SE 26** documentation.

When a request arrives, `HttpServer` selects an `HttpHandler` by URL context and invokes `handle(HttpExchange)`. If a handler waits on a database, file, network, or heavy CPU work, other requests can be impacted **if thread dispatch and scheduling are misconfigured**.

The ability to handle multiple concurrent requests relies on coordinating:

1. **`HttpServer.setExecutor(Executor)`:** which executor runs the HTTP handler tasks.
2. **`Executor` / `ThreadPoolExecutor`:** how many tasks run concurrently and how many can wait in a queue.
3. **Business limits / backpressure:** e.g., a `Semaphore` allowing at most two operations to access a downstream resource simultaneously.
4. **Shared-state correctness:** handlers may run concurrently; use `AtomicInteger`, thread-safe collections, locking, or per-request state isolation.
5. **Timeouts, overload, and shutdown:** requests must terminate, resources must be released, and the system must not hang indefinitely if a client stops waiting.

~~~text
Client A ------\
Client B -------+--> TCP accept / HttpServer context dispatch
Client C ------/                      |
                                     v
                           Executor.execute(task)
                                     |
                     +---------------+---------------+
                     |               |               |
                  worker 1        worker 2       worker 3
                     |               |               |
                  HttpHandler     HttpHandler     HttpHandler
                     |               |               |
                     +---------- Semaphore ----------+
                                     |
                          Downstream/DB/API (bounded)
                                     |
                                HttpExchange
                                     |
                            HTTP response/close
~~~

**Key takeaway:** creating more threads increases **concurrency**, not automatically **safety, throughput, or latency**. Adding threads does not make CPU-bound computation faster than the available CPU cores; unbounded threads also overwhelm connection pools, filesystems, databases, and memory.

### Learning Outcomes

After this lesson, you will know how to:

- Configure `server.setExecutor(executor)` **before** `server.start()` and understand the default when unconfigured.
- Distinguish `Executor`, `ExecutorService`, and `ThreadPoolExecutor`; separate **pool size**, **executor queue**, **TCP backlog**, and **business concurrency limit**.
- Use a bounded `ArrayBlockingQueue` and `Semaphore.tryAcquire()`, returning **HTTP 503** deliberately when downstream is busy.
- Design handlers safely for concurrent requests without arbitrarily sharing `HttpExchange` across threads or introducing data races.
- Close exchanges properly, send HTTP bodies using **UTF-8 byte counts**, and enforce HTTP methods/paths.
- Test with two genuinely **overlapping** HTTP requests using `CountDownLatch`, instead of guessing with `Thread.sleep`.
- Stop the server, shut down the executor, and await worker termination with a deadline.
- Understand `Executors.newVirtualThreadPerTaskExecutor()` in **Java 21+** alongside a `Semaphore` for resource limits; do not pool virtual threads.
- Analyze 404/405/503, executor saturation rejections, metrics collection, and production limitations.
- Run two tested examples: **Java 17+ with a bounded platform pool**, and **Java 21+ with virtual threads**.

## 2. Current Applicable APIs and the jdk.httpserver Module

| API | Role |
| --- | --- |
| `com.sun.net.httpserver.HttpServer` | Bind port, register contexts, set executor, start/stop |
| `com.sun.net.httpserver.HttpContext` | Map URI path prefix to a handler |
| `com.sun.net.httpserver.HttpHandler` | Interface handling a request via `handle(HttpExchange)` |
| `com.sun.net.httpserver.HttpExchange` | Request method/path/headers/body, response headers/body, close |
| `com.sun.net.httpserver.Filter` | Pre-/post-processing requests, depending on requirements |
| `java.util.concurrent.Executor` | `execute(Runnable)` contract |
| `java.util.concurrent.ExecutorService` | Adds lifecycle: `shutdown()`, `awaitTermination()`, futures |
| `java.util.concurrent.ThreadPoolExecutor` | Pool with configurable thread count, queue, and rejection policy |
| `java.util.concurrent.ArrayBlockingQueue` | Fixed-capacity task queue |
| `java.util.concurrent.Semaphore` | Limits concurrent operations accessing a resource |
| `java.util.concurrent.atomic.AtomicInteger` | Thread-safe counters |
| `java.util.concurrent.CountDownLatch` | Coordinates testing two overlapping requests without random sleep |
| `java.net.http.HttpClient` | Modern HTTP client for writing integration tests |
| `Executors.newVirtualThreadPerTaskExecutor()` | Executor creating one virtual thread per task, **since Java 21** |

`jdk.httpserver` is not part of `java.base` or `java.net.http`. In classpath/demo programs, pass the explicit flag:

~~~bash
javac --release 17 --add-modules jdk.httpserver HttpServerExecutorDemo.java
java --add-modules jdk.httpserver HttpServerExecutorDemo
~~~

If creating a **named Java module**, declare:

~~~java
module demo.http {
    requires jdk.httpserver;
    requires java.net.http;
}
~~~

This is an **illustrative `module-info.java`**, not a standalone runnable file. `java.net.http` is needed for the HTTP client in the fixture; a server-only module not using `HttpClient` does not need `requires java.net.http`.

### 2.1. Not Legacy Just Because of `com.sun.*`

Do not equate every package starting with `com.sun` with deprecated or non-public APIs. `com.sun.net.httpserver` is **publicly exported by the `jdk.httpserver` module**, has Java SE 26 Javadoc, and supports building small embedded servers. Still, it is a **JDK-specific HTTP server API** rather than a full-featured application server/framework. It does not provide all the routing, auth, TLS, observability, resource governance, or deployment capabilities of major HTTP frameworks.

### 2.2. Distinguishing `jwebserver` / `SimpleFileServer`

`SimpleFileServer` / `jwebserver` are HTTP-only utilities intended primarily for **development, testing, and debugging**, not a substitute for a public Internet production server. This lesson uses a custom **`HttpServer` with `HttpHandler`**, not `jwebserver` serving arbitrary directories.

## 3. Request Lifecycle and Executor Role

~~~text
server = HttpServer.create(...)
server.createContext("/work", handler)
server.setExecutor(executor)    <-- BEFORE start()
server.start()
            |
            v
Client request
            |
            v
Longest matching context prefix
            |
            v
Executor receives an HTTP handling task
            |
            v
HttpHandler.handle(exchange)
            |
            +-- examine request path/method/headers/body
            +-- do bounded business work
            +-- choose status, response headers
            +-- sendResponseHeaders()
            +-- write response body
            +-- close HttpExchange
            |
            v
Worker ready for another task
~~~

### 3.1. Calling `setExecutor` Before `start` Is a Mandatory Contract

`HttpServer.setExecutor(Executor)` must be called **before `HttpServer.start()`**. Calling it after start is specified in the Javadoc to throw **`IllegalStateException`**.

~~~java
HttpServer server = HttpServer.create(
        new InetSocketAddress("127.0.0.1", 8080), 64);
server.createContext("/status", exchange -> {
    // handle request...
});
server.setExecutor(executor);
server.start();
~~~

This is an **excerpt**; `executor` must be initialized and the caller must manage shutdown. The order should be: **create/bind → createContext → setExecutor → start**.

### 3.2. What Is the Default Without a Custom Executor?

Per the `HttpServer.setExecutor` Javadoc, if no `Executor` is set or `null` is passed before start, the default implementation uses the **thread created by `start()`** to process request tasks. Thus, **never assume** the default server already has a large worker thread pool. A blocking handler can stall other requests.

Exact behavior always comes from the **provider contract in use**. That is why these examples **explicitly set an executor** when concurrent handling is needed.

### 3.3. Does `getExecutor` Report Worker Counts?

`server.getExecutor()` returns the configured custom executor or `null` if none was set. It is not an API to query "active requests" or "total TCP connections". For metrics, if using a `ThreadPoolExecutor`, you can inspect `getActiveCount()`, `getQueue().size()`, and `getCompletedTaskCount()`; these are approximate snapshots and do not replace request-level tracing.

## 4. Three Queues and Limits That Are Often Confused

Suppose:

~~~java
HttpServer server = HttpServer.create(
        new InetSocketAddress("127.0.0.1", 8080), 64);
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4, 4, 0, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(32));
Semaphore databasePermits = new Semaphore(2);
~~~

This is an **illustrative configuration excerpt**, without imports or resource closing. The numbers **64, 32, 4, 2** govern **four distinct layers**:

| Setting | What Does It Limit? | What Does It NOT Guarantee? |
| --- | --- | --- |
| `backlog=64` | Number of **unaccepted TCP connections** the OS may queue while waiting for `accept`, system-dependent | **Not** max 64 HTTP requests, tasks, threads, or connected clients |
| `pool core=max=4` | At most four **platform worker threads** in this executor | Does not ensure only four sockets or two database operations |
| `ArrayBlockingQueue<>(32)` | At most 32 **tasks waiting in the executor queue** | Not an automatic HTTP 503; does not cap total connections or external work |
| `new Semaphore(2)` | At most two **units of work inside the protected region** concurrently | Does not limit how many request tasks the HTTP server has dispatched |

TCP backlog is managed by the kernel/TCP stack. HTTP keep-alive can send **multiple sequential requests** over one connection. The executor queue holds submitted tasks. Only the `Semaphore` inside the handler bounds the **downstream operation**, not accepted connections.

### 4.1. Backlog Is Not Application-Layer Backpressure

If the backlog fills up, the TCP stack may reject or drop new connections. It **does not return HTTP 429 or 503** on demand. Use backlog to tune network accept pressure; to decide API responses under overload, implement admission control at the HTTP/application layer.

### 4.2. What Happens When the Executor Queue Is Full?

`ThreadPoolExecutor` takes a `RejectedExecutionHandler`. With `AbortPolicy`, the executor throws `RejectedExecutionException` when both the queue and workers are full. Because `HttpServer` owns the `Executor.execute(...)` call, **never assume the client automatically receives HTTP 503**. Exact behavior depends on the JDK/provider/error path; the connection may fail or close.

To return an **explicit 503**, the handler must **be dispatched successfully** and proactively respond with 503 when an admission check fails, such as `Semaphore.tryAcquire()` in section 8's program. At the same time, cap queues and connections upstream to avoid saturation before handlers even get a chance to reply.

### 4.3. FixedThreadPool Has a Trap

`Executors.newFixedThreadPool(n)` has a **fixed number of worker threads** but uses an **unbounded work queue** by default. If requests arrive faster than they complete, tasks accumulate, causing latency spikes and heap growth even with only `n` threads.

When queue control is required, use `ThreadPoolExecutor` with `ArrayBlockingQueue` or another explicitly bounded queue. Do not pick an overly large queue just to avoid rejections; p95/p99 latency can degrade long before alerts fire.

### 4.4. Do Not Use CallerRunsPolicy Blindly

`ThreadPoolExecutor.CallerRunsPolicy` makes the thread calling `execute` run the rejected task itself (while the executor is not shut down). When the caller is the thread accepting/dispatching HTTP requests, it can be blocked by a slow handler. While that can act as a form of backpressure, **never use it without analyzing the dispatch model and measuring latency**. For production servers, overload strategy must span from socket to application and downstream.

## 5. Designing a Bounded ThreadPoolExecutor

Configuration pattern:

~~~java
AtomicInteger names = new AtomicInteger();
ThreadFactory factory = task ->
        new Thread(task, "http-worker-" + names.incrementAndGet());

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4, 4,
        0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(32),
        factory,
        new ThreadPoolExecutor.AbortPolicy());
~~~

This is an **excerpt** with imports from `java.util.concurrent.*` and `java.util.concurrent.atomic.AtomicInteger`. A pool of **4 threads + queue 32** is an illustration, **not** an optimal configuration for every system. If handlers wait heavily on I/O, more concurrency may be needed, though DB connection limits, per-request memory, HTTP client pools, and CPU still govern capacity.

### 5.1. Size the Pool to the Workload

- **CPU-bound**: too many workers cause context switching; base effective parallelism on CPU quotas/cgroups and workload.
- **I/O-bound**: many tasks can wait concurrently, but downstream connections, request deadlines, and memory must be bounded.
- **Mixed workload**: separate long background/CPU pools from HTTP dispatch to prevent starvation.
- **Blocking DB calls**: if the DB connection pool has 10 connections, a 500-thread HTTP pool may simply leave 490 threads waiting.
- **Java 21+ virtual threads** help concurrency for blocking I/O, **do not make SQL/queries run faster**, and do not remove resource limits.

Never grab a "standard" thread count from the Internet and hardcode it; measure real load.

### 5.2. ThreadFactory and Thread Names

Naming threads like `http-worker-1` helps with traces and thread dumps. Production code can also attach an uncaught exception handler and monitor thread creation, while **avoiding making them daemon threads arbitrarily** to dodge shutdown; maintain an explicit lifecycle. Never log raw request bodies or tokens in thread names or MDC.

### 5.3. A Bounded Queue Does Not Bound Request Bodies

An executor queue of 32 tasks can still receive multi-GB request bodies if the handler blindly calls `readAllBytes()`. Enforce total body byte limits, stream in chunks, validate content type/length, and enforce timeouts. Never mistake a queue limit for a memory limit.

## 6. Concurrent HttpHandler Execution: Shared State Must Be Correct

`HttpHandler.handle(HttpExchange)` can be invoked concurrently by multiple threads on **the same handler instance**. Never assume that because an `HttpHandler` is registered once, requests execute sequentially.

### 6.1. Unsafe Counters

~~~java
// Anti-pattern: concurrent increments by multiple threads lose updates.
int requests;
void onRequest() {
    requests++; // non-atomic read-modify-write
}
~~~

This is an illustrative snippet, not a standalone file. Use:

~~~java
AtomicInteger requests = new AtomicInteger();
void onRequest() {
    requests.incrementAndGet();
}
~~~

Under very high counter contention, `LongAdder` can help for aggregate metrics, though it is **not** a drop-in replacement for every atomic state transition.

### 6.2. Per-Request State vs. Shared State

| Data | Where Should It Live? |
| --- | --- |
| URI, method, request body, response body | Inside the `HttpExchange` itself / request local variables |
| User identity / authorization result | Per-exchange context, never static mutable fields |
| Total request count | `AtomicLong`/`LongAdder` or a metrics service |
| Mutable shared cache | `ConcurrentHashMap` or a vetted cache |
| Downstream concurrency slots | `Semaphore` |
| Database connection | Acquire/close per request/transaction; never share a JDBC `Connection` arbitrarily |
| Request deadline/cancellation | Per-request state with explicit policy |
| Test signaling | `CountDownLatch` (for tests in the example only) |

Do not store `HttpExchange` in a static field or hand an exchange to a background task and respond before the task finishes, unless you fully control `HttpExchange` lifecycle and concurrency; the default API expects a handler to receive an exchange, process it, and finish the response.

### 6.3. Exceptions Do Not Automatically Become Useful Responses

If a handler throws an unchecked exception without sending headers/closing the exchange properly, the client may see a connection failure or timeout. Catch exceptions at the proper boundary, map to HTTP statuses when **headers have not been sent**, log redacted details, and close resources in `finally`/try-with-resources. Once streaming has begun, you cannot "change 200 to 500" after headers were sent; abort/close per policy and emit telemetry.

### 6.4. Do Not Synchronize the Entire Handler Unnecessarily

~~~java
// Anti-pattern that needlessly destroys concurrency.
synchronized void processEntireRequest(HttpExchange exchange) {
    // Waiting on database + sending network response under a shared lock...
}
~~~

If every request acquires the same monitor lock while waiting on I/O, even a 20-worker pool may **effectively process only one request at a time**. Minimize locked critical sections around shared mutations, use thread-safe data structures, and avoid holding locks while writing responses or waiting on external services.

## 7. Admission Control: Semaphore and Proactive HTTP 503

The goal is not just running many threads. Suppose a downstream API supports at most **2 concurrent operations**; the handler can call `Semaphore.tryAcquire()`:

~~~java
if (!capacity.tryAcquire()) {
    reply(exchange, 503, "busy");
    return;
}
try {
    // Run business operation within the 2-permit limit.
} finally {
    capacity.release();
}
~~~

This is a handler **excerpt**, not standalone. Note:

- `tryAcquire()` is non-blocking: when permits are exhausted, it returns 503 **immediately in the handler** rather than placing the request in a second queue.
- `release()` in `finally` guarantees the permit is returned on both success and failure after acquisition.
- Never call `release()` if acquisition failed.
- If waiting is preferred over immediate rejection, use `tryAcquire(timeout, unit)`, factoring in **request deadlines** and interruption.
- `Semaphore` bounds **business operations**, not TCP connections or HTTP tasks already admitted to the executor.
- With HTTP 503, consider `Retry-After` when an accurate retry time exists; avoid telling clients to retry immediately and trigger a retry storm.

### 7.1. 503 vs. 429

- **503 Service Unavailable**: the service temporarily lacks capacity due to overload or maintenance.
- **429 Too Many Requests**: a client/tenant exceeded a configured **rate limit/quota**.

In this program, `Semaphore` represents **server capacity**, so it returns 503. A per-tenant/per-key limiter can return 429 under its specific policy. Do not use them interchangeably without defining the contract.

### 7.2. Multi-Layer Backpressure

A safe strategy combines:

1. Limiting **active TCP connections**/timeouts at the server or reverse proxy.
2. Bounded executor queues with observable rejection policies.
3. Bounded in-flight work (`Semaphore`) around DBs, external services, and CPU-heavy routines.
4. Deadlines/timeouts for clients and downstream calls.
5. Request and response body size limits.
6. Explicit HTTP 503/429 responses, circuit breakers, and load shedding under overload.
7. Client retries with **bounded backoff + jitter**, especially ensuring idempotency for operations with side effects.
8. Comprehensive metrics: in-flight count, queue depth, 503s, 429s, timeouts, request duration, active threads, and saturation.

## 8. Complete Java 17+ Program: Concurrent Server and Real Test

`HttpServerExecutorDemo.java` uses the **JDK built-in `HttpServer`** on `127.0.0.1` and an ephemeral port (`0`), opening no public interface:

- Custom `ThreadPoolExecutor`: `core=4`, `max=4`, `ArrayBlockingQueue<>(32)`, `AbortPolicy`.
- `server.setExecutor(executor)` before `server.start()`.
- Accepts only `GET /work`; `POST /work` returns 405 with `Allow: GET`; unknown paths return 404.
- `Semaphore(2)` permits **two real requests** to process simultaneously.
- A `CountDownLatch` in the test holds two requests inside the handler until the main thread observes them overlapping.
- A third request sent while both permits are occupied receives an **explicit** 503 from the handler.
- `AtomicInteger` tracks active/peak and accepted/busy counts.
- `HttpClient.sendAsync` dispatches two requests concurrently without relying on `Thread.sleep`.
- After the test, `server.stop(1)`, `executor.shutdown()`, and `awaitTermination`.

**Note:** the fixture uses latches to simulate "in-flight processing" and verify concurrency, not as a production business handler. It does not run a long-lived service; the server stops right after `main`.

### 8.1. File HttpServerExecutorDemo.java (runnable)

~~~java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpHandler;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public final class HttpServerExecutorDemo {
    static void reply(HttpExchange exchange, int status, String body)
            throws IOException {
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set(
                "Content-Type", "text/plain; charset=utf-8");
        exchange.sendResponseHeaders(status, bytes.length);
        try (OutputStream output = exchange.getResponseBody()) {
            output.write(bytes);
        }
    }

    static final class WorkHandler implements HttpHandler {
        final Semaphore capacity = new Semaphore(2);
        final CountDownLatch ready = new CountDownLatch(2);
        final CountDownLatch release = new CountDownLatch(1);
        final AtomicInteger active = new AtomicInteger();
        final AtomicInteger peak = new AtomicInteger();
        final AtomicInteger admitted = new AtomicInteger();
        final AtomicInteger busy = new AtomicInteger();

        @Override
        public void handle(HttpExchange exchange) throws IOException {
            try (exchange) {
                if (!"/work".equals(exchange.getRequestURI().getPath())) {
                    reply(exchange, 404, "not-found");
                    return;
                }
                if (!"GET".equals(exchange.getRequestMethod())) {
                    exchange.getResponseHeaders().set("Allow", "GET");
                    reply(exchange, 405, "method-not-allowed");
                    return;
                }
                if (!capacity.tryAcquire()) {
                    busy.incrementAndGet();
                    reply(exchange, 503, "busy");
                    return;
                }
                int now = active.incrementAndGet();
                peak.accumulateAndGet(now, Math::max);
                admitted.incrementAndGet();
                ready.countDown();
                try {
                    if (!release.await(5, TimeUnit.SECONDS)) {
                        reply(exchange, 504, "deadline-exceeded");
                        return;
                    }
                    reply(exchange, 200, "ok");
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    reply(exchange, 503, "interrupted");
                } finally {
                    active.decrementAndGet();
                    capacity.release();
                }
            }
        }
    }

    static void check(boolean condition, String reason) {
        if (!condition) throw new AssertionError(reason);
    }

    public static void main(String[] args) throws Exception {
        AtomicInteger threadIds = new AtomicInteger();
        ThreadFactory namedThreads = task -> {
            Thread thread = new Thread(
                    task, "http-worker-" + threadIds.incrementAndGet());
            thread.setDaemon(false);
            return thread;
        };
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                4, 4, 0L, TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(32),
                namedThreads, new ThreadPoolExecutor.AbortPolicy());
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 64);
        WorkHandler handler = new WorkHandler();
        server.createContext("/work", handler);
        server.setExecutor(executor);
        server.start();
        try {
            URI uri = URI.create(
                    "http://127.0.0.1:" + server.getAddress().getPort() + "/work");
            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(2))
                    .build();
            HttpRequest get = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(5)).GET().build();

            CompletableFuture<HttpResponse<String>> first = client.sendAsync(
                    get, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            CompletableFuture<HttpResponse<String>> second = client.sendAsync(
                    get, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

            check(handler.ready.await(5, TimeUnit.SECONDS),
                    "two requests did not overlap");
            HttpResponse<String> third = client.send(
                    get, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            check(third.statusCode() == 503 && third.body().equals("busy"),
                    "expected explicit application overload response");

            handler.release.countDown();
            HttpResponse<String> a = first.get(5, TimeUnit.SECONDS);
            HttpResponse<String> b = second.get(5, TimeUnit.SECONDS);
            check(a.statusCode() == 200 && b.statusCode() == 200,
                    "both admitted requests must succeed");
            check(a.body().equals("ok") && b.body().equals("ok"),
                    "unexpected response content");
            check(handler.peak.get() == 2 && handler.active.get() == 0,
                    "wrong concurrency");
            check(handler.admitted.get() == 2 && handler.busy.get() == 1,
                    "wrong accepted/rejected counts");

            HttpRequest post = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(5))
                    .POST(HttpRequest.BodyPublishers.noBody()).build();
            int methodCode = client.send(post,
                    HttpResponse.BodyHandlers.discarding()).statusCode();
            check(methodCode == 405, "method check");

            HttpRequest missing = HttpRequest.newBuilder(
                    URI.create(uri.toString().replace("/work", "/missing")))
                    .timeout(Duration.ofSeconds(5)).GET().build();
            int notFoundCode = client.send(missing,
                    HttpResponse.BodyHandlers.discarding()).statusCode();
            check(notFoundCode == 404, "unknown context");

            System.out.println("overlapping-requests=2");
            System.out.println("peak-active=" + handler.peak.get());
            System.out.println("third-while-busy=" + third.statusCode());
            System.out.println("successful-requests=" + handler.admitted.get());
            System.out.println("method-not-allowed=" + methodCode);
            System.out.println("unknown-context=" + notFoundCode);
            System.out.println("pool-upper-bound=" + executor.getMaximumPoolSize());
            System.out.println("tests=PASS");
        } finally {
            handler.release.countDown();
            server.stop(1);
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
~~~

### 8.2. Compile and Run on JDK 17+

~~~bash
javac -encoding UTF-8 --release 17 --add-modules jdk.httpserver HttpServerExecutorDemo.java
java --add-modules jdk.httpserver HttpServerExecutorDemo
~~~

**Exact** stdout verified on **OpenJDK 24**, Java 17 target:

~~~text
overlapping-requests=2
peak-active=2
third-while-busy=503
successful-requests=2
method-not-allowed=405
unknown-context=404
pool-upper-bound=4
tests=PASS
~~~

### 8.3. Why Does This Test Prove Concurrency?

- `handler.ready.await(5, SECONDS)` in `main` completes only when **two handler invocations have both acquired a permit and are waiting on `handler.release`**.
- Because neither the first nor second request has returned a response yet, they **overlap in time**. This is a far stronger concurrency check than firing two requests quickly and guessing.
- The third request is sent while **both permits are held**, so `tryAcquire() == false` returns 503. This HTTP 503 comes from **application logic**, not `AbortPolicy`.
- `peak-active=2` confirms two tasks were concurrently inside the protected region; `pool-upper-bound=4` is the **configured limit** (not the count of threads actually created).
- `successful-requests=2` is the number of requests admitted and completed successfully in the fixture. Total requests arriving at the server **including** overload/method/path rejections exceed two.
- `method-not-allowed=405` confirms POST does not enter the business workflow.
- `unknown-context=404` is the 404 when no path context matches, without incrementing business admission counts.
- `tests=PASS` reflects the assertions passing, not that the server has been load-tested for millions of requests.

### 8.4. Why Use HttpExchange in Try-with-Resources?

`HttpExchange` implements `AutoCloseable`. `exchange.close()` ends the exchange and closes any still-open input/output streams. The code uses `try (exchange)` and, when sending a response, also `try (OutputStream output = ...)` to ensure the output stream closes after writing.

Javadoc requires calling **`sendResponseHeaders(status, length)` before `getResponseBody()`**; for fixed-length bodies, `length` must equal the number of **bytes** to write, so the example uses:

~~~java
byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
exchange.sendResponseHeaders(status, bytes.length);
try (OutputStream out = exchange.getResponseBody()) {
    out.write(bytes);
}
~~~

This is an **excerpt**. Never use `String.length()` in place of byte count for Vietnamese/emoji, because each Unicode character can encode to multiple bytes.

In Java 17, `sendResponseHeaders(code, 0)` means a **chunked response**, not "no body". Use `-1` to signal no response body; Java 26 Javadoc adds constants `HttpExchange.RSPBODY_CHUNKED` and `RSPBODY_EMPTY`, which are Java 26 additions—**do not** use them in code compiled with `--release 17`.

### 8.5. Method and Path Checks

`HttpServer.createContext("/work", handler)` uses **longest literal prefix**. Context `"/work"` can also match `"/work-extra"`; therefore the handler still checks:

~~~java
if (!"/work".equals(exchange.getRequestURI().getPath())) {
    reply(exchange, 404, "not-found");
    return;
}
~~~

This is an excerpt. Do not treat `createContext` as a router supporting advanced patterns or performing authentication/URL normalization. When paths have parameters, canonicalization and validation must follow an explicit API contract.

### 8.6. Adding Request Body Handling Safely

If extending to POST:

- Accept only expected content types and HTTP methods.
- Bound bodies at proxy, server, and app layers. Never call `getRequestBody().readAllBytes()` on unknown-length input.
- Read streams with a quota (e.g., max 1 MiB) and timeout/deadline; reject with 413 when exceeded.
- On error paths, ensure input/response streams close. Javadoc recommends consuming the request body before closing to reuse the TCP connection; if a body is oversized, reject promptly and **do not** read endlessly just for keep-alive.
- Never log credentials, cookies, tokens, or PII from raw URLs/bodies.
- A client that stalls while sending a body can tie up a worker if read timeouts are absent; address this in network/proxy policies and server configuration.

## 9. Java 21+ Runnable: Virtual Threads as HTTP Handlers

Since Java 21, `Executors.newVirtualThreadPerTaskExecutor()` creates a **new virtual thread for each task**, rather than a fixed-size pool of virtual threads. Because `HttpServer.setExecutor` accepts `Executor`, this executor can be attached directly to `HttpServer`.

Virtual threads fit well when request handlers primarily **wait on blocking I/O**; they can raise throughput/concurrency for suitable workloads, yet they **do not make CPU computation faster**, do not create extra DB connections, and do not eliminate memory/network/file limits.

**Even with virtual threads, you still must bound downstream concurrency.** The example uses `Semaphore(2)`. Note that `Semaphore` in the demo illustrates the policy with a single request and is not a high-load stress test of many virtual requests.

### 9.1. File HttpServerVirtualThreadDemo.java

~~~java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class HttpServerVirtualThreadDemo {
    static void reply(HttpExchange exchange, int status, String body)
            throws IOException {
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set(
                "Content-Type", "text/plain; charset=utf-8");
        exchange.sendResponseHeaders(status, bytes.length);
        try (OutputStream output = exchange.getResponseBody()) {
            output.write(bytes);
        }
    }

    public static void main(String[] args) throws Exception {
        // Java 21+: virtual threads do not create a bounded pool.
        ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor();
        Semaphore downstream = new Semaphore(2);
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 16);
        server.createContext("/check", exchange -> {
            try (exchange) {
                if (!"GET".equals(exchange.getRequestMethod())) {
                    reply(exchange, 405, "method-not-allowed");
                    return;
                }
                if (!downstream.tryAcquire()) {
                    reply(exchange, 503, "busy");
                    return;
                }
                try {
                    reply(exchange, 200,
                            "virtual=" + Thread.currentThread().isVirtual());
                } finally {
                    downstream.release();
                }
            }
        });
        server.setExecutor(executor);
        server.start();
        try {
            URI uri = URI.create(
                    "http://127.0.0.1:" + server.getAddress().getPort() + "/check");
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(5)).GET().build();
            HttpResponse<String> response = HttpClient.newHttpClient().send(
                    request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            if (response.statusCode() != 200
                    || !response.body().equals("virtual=true")) {
                throw new AssertionError("Unexpected response: " + response);
            }
            System.out.println("status=" + response.statusCode());
            System.out.println("handler-" + response.body());
            System.out.println("downstream-limit=2");
            System.out.println("tests=PASS");
        } finally {
            server.stop(1);
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
~~~

### 9.2. Compile and Run (Requires JDK 21+)

~~~bash
javac -encoding UTF-8 --release 21 --add-modules jdk.httpserver HttpServerVirtualThreadDemo.java
java --add-modules jdk.httpserver HttpServerVirtualThreadDemo
~~~

**Exact** stdout verified on OpenJDK 24 with `--release 21`:

~~~text
status=200
handler-virtual=true
downstream-limit=2
tests=PASS
~~~

### 9.3. Explanation and What Remains Unproven

`Thread.currentThread().isVirtual() == true` proves the handler executed on a virtual thread in the test environment. `downstream-limit=2` merely prints the `Semaphore` configuration and **is not** a load test verifying the cap under high load.

`Executors.newVirtualThreadPerTaskExecutor()` can create **very many virtual threads** under heavy request volume; it is not an automatic concurrency limiter. Oracle recommends **never pooling virtual threads**: tie threads to tasks, and use `Semaphore`/quotas to protect downstream resources.

For CPU-bound workloads or special synchronized/native I/O characteristics, measure performance and thread pinning/monitoring on your current JDK. Never believe "virtual threads = free", and never push 10,000 virtual tasks into a database with a 10-connection pool without admission control.

### 9.4. Platform Pool or Virtual Threads?

| Scenario | Choice Direction |
| --- | --- |
| Java 17 LTS, small HTTP server, bounded workload | `ThreadPoolExecutor` with a bounded queue |
| Java 21+ with many handlers waiting on blocking I/O | Consider virtual-thread-per-task executor + `Semaphore`/quotas |
| CPU-heavy tasks | Pool sized to CPU resources or offload to controlled background workers |
| External service with rate/concurrency limits | `Semaphore`/rate limiter/circuit breaker regardless of thread type |
| Many very short requests | Benchmark end-to-end; overhead may lie in network/serialization |
| Need full routing, auth, TLS, metrics, HTTP/2, resiliency | Evaluate a dedicated web server/framework rather than only swapping executors |

## 10. Lifecycle: start, stop, and shutdown Must Go Together

### 10.1. `HttpServer.stop` Does Not Manage Custom Pools

`server.stop(delaySeconds)` stops accepting new exchanges, waits up to roughly `delay` for current handlers to finish, and closes connections. **A stopped server cannot be restarted**. A custom `ExecutorService` you supplied is a resource **you own**, so you must shut it down explicitly.

~~~java
server.stop(1);
executor.shutdown();
if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
    executor.shutdownNow();
}
~~~

This is an **excerpt**; the caller must handle interruption and cleanup separately. In production, shutdown deadlines should match request latencies and deployment orchestration rather than hardcoded 1s/5s values. `shutdownNow()` attempts to interrupt workers; it does not guarantee automatic DB rollback or closing stuck remote connections.

### 10.2. Reasonable Graceful Shutdown

1. Mark the application **not ready** so the load balancer stops routing new traffic.
2. Stop accepting new requests or routes per orchestration.
3. Wait for active requests within a configured deadline.
4. `server.stop(graceSeconds)`.
5. `executor.shutdown()`, `awaitTermination()`.
6. If the deadline expires, `shutdownNow()` and cleanup/telemetry; manage transactions/cancellation.
7. Release downstream clients, DB pools, file descriptors, and logging resources.

In the demo, the server is a short-lived loopback fixture with no load balancer; the `finally` block still preserves proper resource lifetimes.

### 10.3. Do Not Use sleep to "Wait for Requests to Finish"

`Thread.sleep(2000)` in `main` does not prove a handler finished. Use `CompletableFuture.get(timeout)`, `CountDownLatch`, `Phaser`, or request-level completion signals. In production, use counters/in-flight tracking and deadlines. A worker can hang on I/O; enforce timeouts and cancellation policies.

### 10.4. Exceptions in main Must Still Stop the Server

The test's `try/finally` ensures that even if an assertion fails, `main` calls `release.countDown()` first so the two handlers are not blocked forever, then stops the server and shuts down the pool. Otherwise, non-daemon worker threads can prevent the JVM from exiting.

## 11. Observability and Operations

### 11.1. Metrics to Track

| Metric | Meaning |
| --- | --- |
| Requests/sec, 2xx/4xx/5xx responses | Traffic and error classes |
| Active handler tasks | Currently executing work |
| Executor pool size / active count | Proximity to max threads |
| Queue depth / remaining capacity | Whether request tasks are backing up |
| `RejectedExecutionException` count | Executor saturated or shutting down |
| `Semaphore` available permits / rejected admissions | Downstream concurrency pressure |
| Request p50/p95/p99 latency | Client experience |
| Body read/write timeouts | Slow clients / network issues |
| CPU, heap, GC, thread dumps | Contention, leaks, starvation |
| Downstream pool utilization | Whether DB/HTTP client is the true bottleneck |
| Shutdown duration / in-flight requests | Whether service drains safely |

`ThreadPoolExecutor.getActiveCount()` and `getQueue().size()` are racy snapshots—useful as relative telemetry, never as **business invariants**. If exact active business counts inside a critical section are needed, track them with a `Semaphore` or dedicated atomic state.

### 11.2. Logs Must Not Leak Sensitive Data

Log request ID/correlation ID, method, route template, status, duration, overload reason, thread name, and sanitized exception type. Never log raw `Authorization`, cookies, passwords, tokens, bank/PII payloads, or full query URLs that may contain secrets. Attach correlation IDs per exchange; never hold a shared static mutable "current user" across requests.

### 11.3. Security of a Small HTTP Server

- The demo binds `127.0.0.1`, **not open to the Internet**.
- For public endpoints, require TLS (via `HttpsServer`/`HttpsConfigurator` or a proper HTTPS reverse proxy), client auth/authorization, quotas/rate limits, and appropriate CORS/CSRF policies.
- Limit header/body sizes, read/write deadlines, connection counts, and slow clients; review version-specific `jdk.httpserver` system properties and reverse proxy protections.
- Validate paths and content types; do not trust raw headers or unverified forwarded IPs.
- Never expose management/metrics endpoints with secrets or dangerous actions.
- JDK `HttpServer` does not supply full web framework behavior by itself; evaluate fitness against real SLAs and compliance requirements.

### 11.4. JDK 26 Changes HttpExchange Attribute Behavior

JDK 26 changed default attribute storage in the HTTP server implementation: `HttpExchange` attributes are per-exchange by default instead of shared with `HttpContext` as in earlier implementations. Therefore, never write code assuming "`exchange.setAttribute` is always global context state" to act as a shared counter across requests. Even before that change, shared mutable state required explicit synchronization. Use explicit thread-safe shared objects such as `AtomicInteger` or dependency injection.

## 12. Common Design Mistakes

| Mistake | Consequence | Correct Practice |
| --- | --- | --- |
| No executor configured | Default handler may run on server thread; slow handler blocks others | Set an explicit executor before `start` |
| Calling `setExecutor` after `start` | `IllegalStateException` | Configure before starting |
| Treating `backlog=64` as 64 concurrent requests | Misunderstands TCP layer | Separate backlog, pool, queue, and admission |
| Using unbounded `newCachedThreadPool` | Threads explode under bursts | Bound based on workload/policy |
| Using `newFixedThreadPool` assuming a bounded queue | Work queue is unbounded by default | `ThreadPoolExecutor` + `ArrayBlockingQueue` |
| 4-thread pool with a 1-connection DB | Workers sit waiting on DB; poor throughput | Size `Semaphore`/pools to downstream capacity |
| Catching `RejectedExecutionException` in handler to return 503 | Rejection occurs **before the handler runs** | Overload control in handler/proxy and full policy |
| Unconsidered `CallerRunsPolicy` | Dispatch thread can get blocked | Benchmark/evaluate dispatch architecture |
| Using `counter++` in handler | Lost updates | `AtomicInteger`/`LongAdder` |
| `synchronized` on entire handler | Destroys concurrency | Minimize critical sections |
| Returning 503 without releasing permit | System deadlocks | `try/finally` matching acquire/release |
| Using `Thread.sleep` to test concurrency | Cannot guarantee overlap | Latches/Futures/barriers |
| Using `String.length()` for body length | Wrong UTF-8 `Content-Length` | `bytes.length` |
| Not closing `HttpExchange` | Connection/stream leaks | try-with-resources or `finally` |
| Writing response body before headers | Violates `HttpExchange` lifecycle | `sendResponseHeaders` first |
| Reading raw body with unbounded `readAllBytes` | OOM/DoS | Bounded input streams |
| Using context `"/api"` thinking it matches only `"/api"` | Prefix can match `"/api-other"` | Check exact path or safe routing |
| Returning 405 without `Allow` | Incomplete HTTP method contract | Add `Allow` |
| Retrying GET/POST infinitely after 503 | Retry storm / duplicate side effects | Exponential backoff/jitter, idempotency |
| Calling only `server.stop` | Custom executor retains live threads | `executor.shutdown/awaitTermination` |
| Assuming virtual threads are a bounded pool | Does not cap concurrent tasks | `Semaphore`/quotas |
| Treating `HttpServer` as a full production gateway | Lacks operational features | Reverse proxy/framework when needed |
| Logging raw `Authorization`/PII | Data exposure | Structured/redacted logging |

## 13. Integration and Load Testing Checklist

A program printing `tests=PASS` is not enough for production. Also test:

| Scenario | Expectation |
| --- | --- |
| Two concurrent GETs | Both handlers genuinely overlap |
| Third request when only two permits exist | Deliberate HTTP 503 without leaking a permit |
| POST to GET-only endpoint | HTTP 405 + `Allow` header |
| Unknown context | HTTP 404 |
| URL context prefix edge | Does not accidentally handle `"/workevil"` |
| UTF-8 body with Vietnamese/emoji | `Content-Length` matches byte count, decodes cleanly |
| Client disconnects mid-response | Exchange closes cleanly, no permit leak |
| Handler throws `IOException` | Metrics/logs and cleanup still execute |
| Full `ThreadPoolExecutor` queue | Rejection behavior known; do not assume automatic HTTP 503 |
| 1K/10K request burst | Latency, heap, queue, and connection limits within SLA |
| Slow client / slow body | Server/proxy deadlines trigger properly |
| Downstream DB pool exhausted | Bounded overload, no deadlock |
| Oversized request body | 413/close per policy, no OOM |
| CPU-bound tasks | Pool and CPU quotas avoid abnormal saturation |
| Per-request MDC / user data | No cross-thread data mixing |
| HTTP keep-alive reuse | Stable exchange lifecycle and body reading |
| Graceful shutdown under traffic | No new exchanges; active tasks finish within deadline |
| JDK version upgrade | `setExecutor`, attributes, properties, timeouts tested |
| Virtual thread mode | `isVirtual` true, downstream concurrency remains bounded |
| Security / public exposure | Appropriate TLS/auth/rate limits, headers, and secrets |

### 13.1. Measuring Concurrency Without Timing Assumptions

Never conclude "the server is concurrent because two requests both returned 200." Without synchronization, request A could finish **before** request B without anyone knowing. `CountDownLatch` in the demo forces both handlers into the protected region **before releasing them to proceed**, thereby proving real overlap.

### 13.2. Measuring Queueing Delay

End-to-end response latency normally includes TCP/TLS time, server/executor queueing, handler execution, downstream latency, and response I/O. Measuring only handler duration misses how long clients waited to be dispatched. Measure end-to-end p95/p99, queue depth, and admission rejections to locate root causes.

## 14. Self-Assessment Questions

**1.** Should `HttpServer.setExecutor` be called before or after `start()`?

**Answer:** Before `start()`; calling it afterward can throw `IllegalStateException` per Javadoc.

**2.** Without a custom `Executor`, does `HttpServer` guarantee multiple worker threads?

**Answer:** No. The default implementation uses the thread created by `start()`, per Javadoc; do not treat it as a thread pool.

**3.** Does `backlog=64` mean at most 64 concurrent HTTP requests?

**Answer:** No. Backlog is the pending TCP accept queue, not an HTTP task/worker/request limit.

**4.** Does `FixedThreadPool` have a fixed queue?

**Answer:** No. `Executors.newFixedThreadPool` uses an unbounded queue by factory contract; configure `ThreadPoolExecutor` for a bounded queue.

**5.** Does a bounded queue automatically give clients 503?

**Answer:** No. Task rejection occurs at executor dispatch. The handler may not run, and the JDK/provider does not promise an automatic HTTP 503.

**6.** Why use `Semaphore.tryAcquire()` inside the handler?

**Answer:** It bounds concurrent business operations and returns 503 immediately when busy without waiting indefinitely.

**7.** Why must `release()` be in `finally`?

**Answer:** To avoid leaking a permit if the handler throws, times out, or is interrupted after acquiring.

**8.** How does `AtomicInteger` differ from `int++`?

**Answer:** `AtomicInteger` provides atomic read-modify-write under multi-threaded increments; `int++` is non-atomic.

**9.** What does `CountDownLatch` test in the program?

**Answer:** Confirms **two handlers are concurrently running/waiting** before sending the third request, avoiding flaky sleeps.

**10.** Why must response length come from `bytes.length`?

**Answer:** `sendResponseHeaders` expects body length in bytes, whereas Java `String.length()` counts UTF-16 code units, not UTF-8 bytes.

**11.** Does `server.stop(1)` shut down a `ThreadPoolExecutor` you created?

**Answer:** It does not automatically manage custom executor lifecycles; the application must call `shutdown`/`awaitTermination` separately.

**12.** Do virtual threads have a fixed pool size?

**Answer:** `newVirtualThreadPerTaskExecutor` creates a virtual thread per task without a fixed-size pool; bound downstream work with `Semaphore`/rate limits.

**13.** Do virtual threads accelerate CPU-heavy work?

**Answer:** They do not speed up CPU execution by themselves; they suit tasks waiting on blocking I/O given adequate resources.

**14.** Can `HttpExchange` attributes be used as a global mutable map across requests?

**Answer:** Do not do so. JDK 26 even changes default attribute storage semantics; use explicit shared thread-safe state.

**15.** When should you use `HttpsServer` or a reverse proxy?

**Answer:** When serving untrusted networks or requiring TLS, auth, rate limiting, production load balancing, and security controls; choose based on requirements, not just because a demo runs on localhost.

### Practice Exercises

1. Run `HttpServerExecutorDemo` and explain why `overlapping-requests=2` proves concurrency.
2. Change `Semaphore(2)` to `Semaphore(1)` and adjust latches/assertions to test one request being rejected.
3. Change pool max from 4 to 2; explain why the third request may **wait in the executor queue** instead of getting 503 immediately.
4. Write a queue-saturation test with `AbortPolicy` **without assuming the client always receives HTTP 503**.
5. Add `executor.getActiveCount()` and `getQueue().size()` metrics and observe them under a burst.
6. Replace `AtomicInteger` with an unsynchronized `int` in a **separate test** and observe lost updates.
7. Return Vietnamese UTF-8 text in the response body and verify `Content-Length` matches bytes.
8. Add a JSON POST endpoint with a 64 KiB cap and HTTP 413 for oversized bodies.
9. Use `createContext("/api")` and request `/apiExtra`, explaining the prefix match.
10. Offload slow processing to a separate background executor and design its lifecycle/cancellation.
11. Run `HttpServerVirtualThreadDemo` on JDK 21+ and confirm `isVirtual() == true`.
12. Send many virtual requests to a simulated downstream with `Semaphore(2)` and assert peak in-flight <= 2.
13. Add a `/health` endpoint without exposing secrets in responses or logs.
14. Write a graceful shutdown test with a blocked request and a non-zero delay.
15. Benchmark 1K HTTP requests with a bounded platform pool vs. virtual threads, measuring throughput, latency, heap, and throttling on your test machine.
16. Add a per-client rate limiter to distinguish HTTP 429 from 503 overload.
17. Test HTTP client timeout and `stop()` mid-request, verifying no permit or resource leaks.

## 15. Current Official Documentation

- [Oracle Java SE 26 — HttpServer](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): `setExecutor` before `start`, default executor, context prefix, backlog, stop.
- [Oracle Java SE 26 — HttpExchange](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpExchange.html): request/response lifecycle, `sendResponseHeaders`, `close`.
- [Oracle Java SE 26 — HttpHandler](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpHandler.html): handling an HTTP exchange.
- [Oracle Java SE 26 — HttpContext](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpContext.html): context mapping.
- [Oracle Java SE 26 — package com.sun.net.httpserver](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/package-summary.html): embedded server overview.
- [Oracle Java SE 26 — jdk.httpserver module](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/module-summary.html): server API and module-level properties.
- [Oracle Java SE 26 — HttpsServer](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpsServer.html): HTTPS server.
- [Oracle Java SE 26 — Executor](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Executor.html): `execute(Runnable)` task runner.
- [Oracle Java SE 26 — ExecutorService](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html): lifecycle and shutdown.
- [Oracle Java SE 26 — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): pool sizing, queues, rejection handlers, metrics.
- [Oracle Java SE 26 — Executors](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Executors.html): fixed pools and virtual-thread-per-task executor.
- [Oracle Java SE 26 — Semaphore](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Semaphore.html): permit-based concurrency bounds.
- [Oracle Java SE 26 — CountDownLatch](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CountDownLatch.html): test synchronization.
- [Oracle Java SE 26 — ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): bounded queues.
- [Oracle Java SE 26 — AtomicInteger](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): atomic counters.
- [Oracle Java SE 26 — HttpClient](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html): HTTP test client.
- [Oracle Java SE 26 — Virtual Threads guide](https://docs.oracle.com/en/java/javase/26/core/virtual-threads.html): Java 21+ model, do not pool virtual threads, use `Semaphore` for resource limits.
- [Oracle Java SE 17 — HttpServer](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): API reference for `--release 17`.
- [Oracle Java SE 21 — Executors](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html): `newVirtualThreadPerTaskExecutor()` since Java 21.

**Takeaway:** With `HttpServer`, always call **`setExecutor` before `start`**, and design **three independent bounding layers**: TCP backlog, executor pool/queue, and downstream concurrency (e.g., `Semaphore`). Test using real overlapping HTTP requests, protect shared state with concurrency primitives, manage response/`HttpExchange` lifecycles properly, and shut down custom executors explicitly. Java 21+ virtual threads help scale handlers waiting on blocking I/O but **do not remove business resource limits**. Never treat a lightweight HTTP server as if it automatically provides production-grade security, routing, or overload control.
