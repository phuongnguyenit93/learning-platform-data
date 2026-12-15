# Building a Multi-Dependency Service with Virtual Threads and `ExecutorService`

## Lab Objectives

In this lab, you build an HTTP service that aggregates data from three independent dependencies: user profile, orders, and product recommendations. The service receives a request, calls the three dependencies concurrently using an `ExecutorService` that creates virtual threads, waits for results within a shared deadline, and returns a JSON response.

The lab uses APIs built into Java 21 with no external frameworks or libraries. A small HTTP server acts as a stub dependency server so you can run and test success, dependency failure, timeout, and overload scenarios locally.

After completing this lab, you will know how to:

- Reuse `HttpClient` and `ExecutorService` over the service lifecycle.
- Execute blocking HTTP calls on virtual threads.
- Fan out to multiple dependencies using `submit()` and collect results via `Future`.
- Apply per-request timeouts and a shared overall deadline for the entire call group.
- Cancel remaining tasks on failure or timeout.
- Limit concurrent requests using admission control and `Semaphore`.
- Distinguish dependency failures, timeouts, and overload to return appropriate HTTP status codes.

## 1. Problem Statement and Architecture

A client calls `GET /dashboard`. The API needs data from three independent dependencies. If called sequentially, wait time is roughly the sum of all three calls. If called concurrently, wait time is close to the slowest dependency plus service overhead.

```mermaid
flowchart TD
    C[HTTP Client] --> API[Dashboard HTTP Server<br/>virtual thread per request]
    API --> S[DashboardService]
    S --> G{Admission control}
    G -->|Slot available| E[Shared virtual-thread ExecutorService]
    G -->|No slot| R[HTTP 503]
    E --> P[Profile dependency]
    E --> O[Orders dependency]
    E --> D[Recommendations dependency]
    P --> F[Future results]
    O --> F
    D --> F
    F --> S
    S --> C
```

Because the dependencies do not depend on one another, they can be called in parallel. The service uses `HttpClient.send()` in a blocking style inside virtual threads. This keeps code sequential and easy to read within each task while allowing I/O calls to progress concurrently.

In the example, both the API server and the dependency stub server use a virtual-thread-per-task executor. `DashboardService` owns one shared executor for dependency calls; it does not create a new executor per request.

## 2. Design Decisions Before Writing Code

| Component | Decision in Lab | Reason |
|---|---|---|
| HTTP client | One shared `HttpClient` | Reuse configuration and connection management |
| Request handler | Virtual thread per request | Suits HTTP handlers performing blocking operations |
| Fan-out | One shared virtual-thread-per-task `ExecutorService` | Execute dependency calls concurrently |
| Deadline | 900 ms for the entire dashboard | Avoid waiting for each dependency's timeout sequentially |
| HTTP request timeout | 750 ms per dependency | Bound the duration of each individual exchange |
| Admission control | Maximum 32 concurrent aggregate requests | Prevent unbounded task growth when the service is overloaded |
| Outbound limit | Maximum 96 dependency calls holding permits | Bound the number of active outbound HTTP calls |
| Dependency failure | HTTP 502 | Aggregator service failed to obtain upstream data |
| Timeout | HTTP 504 | Dependency or call group exceeded the deadline |
| Internal overload | HTTP 503 | Service temporarily refuses additional requests |

Virtual threads have lower cost than platform threads for blocking workloads, but they are not free and do not self-limit concurrency. `newVirtualThreadPerTaskExecutor()` is not a fixed-size thread pool. Therefore, a service still needs admission limits, timeouts, connection limits, and proper backpressure.

## 3. Creating the Lab Project

Create a new directory and save the entire program below as `DashboardApplication.java`. The program uses only JDK 21 and the `jdk.httpserver` module to run the demo HTTP servers.

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class DashboardApplication {
    public static void main(String[] args) throws Exception {
        try (ExecutorService dependencyServerExecutor =
                     Executors.newVirtualThreadPerTaskExecutor();
             ExecutorService apiServerExecutor =
                     Executors.newVirtualThreadPerTaskExecutor();
             ExecutorService dependencyCallExecutor =
                     Executors.newVirtualThreadPerTaskExecutor()) {

            HttpServer dependencyServer = HttpServer.create(
                    new InetSocketAddress("127.0.0.1", 8081), 0);
            dependencyServer.setExecutor(dependencyServerExecutor);
            registerDependency(dependencyServer, "/profile",
                    "{\"id\":101,\"name\":\"An\"}", 120,
                    "demo.failProfile", "demo.slowProfile");
            registerDependency(dependencyServer, "/orders",
                    "[{\"id\":\"o-1001\",\"total\":250000}]", 180,
                    "demo.failOrders", "demo.slowOrders");
            registerDependency(dependencyServer, "/recommendations",
                    "[{\"id\":\"p-501\",\"name\":\"Keyboard\"}]", 90,
                    "demo.failRecommendations", "demo.slowRecommendations");

            HttpClient httpClient = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofMillis(300))
                    .build();

            DashboardService dashboardService = new DashboardService(
                    httpClient,
                    dependencyCallExecutor,
                    URI.create("http://127.0.0.1:8081"));

            HttpServer apiServer = HttpServer.create(
                    new InetSocketAddress("127.0.0.1", 8080), 0);
            apiServer.setExecutor(apiServerExecutor);
            apiServer.createContext("/dashboard",
                    exchange -> handleDashboard(exchange, dashboardService));

            CountDownLatch stopped = new CountDownLatch(1);
            Runtime.getRuntime().addShutdownHook(new Thread(() -> {
                apiServer.stop(1);
                dependencyServer.stop(1);
                stopped.countDown();
            }, "dashboard-shutdown"));

            dependencyServer.start();
            apiServer.start();

            System.out.println("Dashboard API: http://127.0.0.1:8080/dashboard");
            System.out.println("Dependency stubs: http://127.0.0.1:8081");
            System.out.println("Press Ctrl+C to stop.");

            stopped.await();
        }
    }

    private static void registerDependency(
            HttpServer server,
            String path,
            String responseBody,
            long normalDelayMillis,
            String failProperty,
            String slowProperty) {

        server.createContext(path, exchange -> {
            try {
                if (!"GET".equals(exchange.getRequestMethod())) {
                    exchange.getResponseHeaders().set("Allow", "GET");
                    sendJson(exchange, 405, "{\"error\":\"method not allowed\"}");
                    return;
                }

                if (Boolean.getBoolean(failProperty)) {
                    sendJson(exchange, 503,
                            "{\"error\":\"simulated dependency failure\"}");
                    return;
                }

                long delay = Boolean.getBoolean(slowProperty)
                        ? 1_500
                        : normalDelayMillis;
                Thread.sleep(delay);
                sendJson(exchange, 200, responseBody);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                try {
                    sendJson(exchange, 503,
                            "{\"error\":\"dependency request interrupted\"}");
                } catch (IOException ignored) {
                    // Client may have already closed the connection after timeout/cancellation.
                }
            } finally {
                exchange.close();
            }
        });
    }

    private static void handleDashboard(
            HttpExchange exchange,
            DashboardService service) throws IOException {

        try {
            if (!"GET".equals(exchange.getRequestMethod())) {
                exchange.getResponseHeaders().set("Allow", "GET");
                sendJson(exchange, 405, "{\"error\":\"method not allowed\"}");
                return;
            }

            try {
                String body = service.loadDashboard();
                sendJson(exchange, 200, body);
            } catch (ServiceOverloadedException e) {
                sendJson(exchange, 503,
                        "{\"error\":\"service is temporarily overloaded\"}");
            } catch (TimeoutException e) {
                sendJson(exchange, 504,
                        "{\"error\":\"dependency deadline exceeded\"}");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                sendJson(exchange, 503,
                        "{\"error\":\"request interrupted\"}");
            } catch (IOException e) {
                sendJson(exchange, 502,
                        "{\"error\":\"dependency request failed\"}");
            }
        } finally {
            exchange.close();
        }
    }

    private static void sendJson(
            HttpExchange exchange,
            int status,
            String body) throws IOException {

        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        exchange.sendResponseHeaders(status, bytes.length);
        try (OutputStream output = exchange.getResponseBody()) {
            output.write(bytes);
        }
    }

    private static final class DashboardService {
        private static final int MAX_IN_FLIGHT_REQUESTS = 32;
        private static final int MAX_OUTBOUND_CALLS = 96;
        private static final long TOTAL_DEADLINE_MILLIS = 900;
        private static final Duration DEPENDENCY_TIMEOUT = Duration.ofMillis(750);

        private final HttpClient httpClient;
        private final ExecutorService dependencyExecutor;
        private final URI dependencyBaseUri;
        private final Semaphore requestSlots =
                new Semaphore(MAX_IN_FLIGHT_REQUESTS);
        private final Semaphore outboundSlots =
                new Semaphore(MAX_OUTBOUND_CALLS);

        private DashboardService(
                HttpClient httpClient,
                ExecutorService dependencyExecutor,
                URI dependencyBaseUri) {
            this.httpClient = httpClient;
            this.dependencyExecutor = dependencyExecutor;
            this.dependencyBaseUri = dependencyBaseUri;
        }

        String loadDashboard()
                throws IOException, InterruptedException, TimeoutException {

            if (!requestSlots.tryAcquire()) {
                throw new ServiceOverloadedException("No request slot available");
            }

            Future<String> profile = null;
            Future<String> orders = null;
            Future<String> recommendations = null;
            long deadline = System.nanoTime()
                    + TimeUnit.MILLISECONDS.toNanos(TOTAL_DEADLINE_MILLIS);

            try {
                // Submit all three tasks before awaiting any result.
                profile = dependencyExecutor.submit(() -> get("/profile"));
                orders = dependencyExecutor.submit(() -> get("/orders"));
                recommendations = dependencyExecutor.submit(
                        () -> get("/recommendations"));

                String profileJson = await(profile, deadline);
                String ordersJson = await(orders, deadline);
                String recommendationsJson = await(recommendations, deadline);

                // Bodies in this lab are fixed JSON from the stub dependencies.
                return "{\"profile\":" + profileJson
                        + ",\"orders\":" + ordersJson
                        + ",\"recommendations\":" + recommendationsJson + "}";
            } catch (IOException | InterruptedException | TimeoutException e) {
                cancel(profile);
                cancel(orders);
                cancel(recommendations);
                throw e;
            } catch (RejectedExecutionException e) {
                cancel(profile);
                cancel(orders);
                cancel(recommendations);
                throw new ServiceOverloadedException(
                        "Dependency executor is not accepting tasks", e);
            } finally {
                requestSlots.release();
            }
        }

        private String get(String path)
                throws IOException, InterruptedException {

            if (!outboundSlots.tryAcquire()) {
                throw new ServiceOverloadedException("Outbound capacity exhausted");
            }

            try {
                HttpRequest request = HttpRequest.newBuilder(
                                dependencyBaseUri.resolve(path))
                        .timeout(DEPENDENCY_TIMEOUT)
                        .header("Accept", "application/json")
                        .GET()
                        .build();

                HttpResponse<String> response = httpClient.send(
                        request,
                        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

                if (response.statusCode() < 200 || response.statusCode() >= 300) {
                    throw new IOException("Dependency " + path
                            + " returned HTTP " + response.statusCode());
                }
                return response.body();
            } finally {
                outboundSlots.release();
            }
        }

        private static String await(Future<String> future, long deadline)
                throws IOException, InterruptedException, TimeoutException {

            long remaining = deadline - System.nanoTime();
            if (remaining <= 0) {
                throw new TimeoutException("Dashboard deadline exceeded");
            }

            try {
                return future.get(remaining, TimeUnit.NANOSECONDS);
            } catch (ExecutionException e) {
                Throwable cause = e.getCause();
                if (cause instanceof ServiceOverloadedException overloaded) {
                    throw overloaded;
                }
                if (cause instanceof HttpTimeoutException) {
                    throw new TimeoutException("A dependency request timed out");
                }
                if (cause instanceof IOException ioException) {
                    throw ioException;
                }
                if (cause instanceof InterruptedException interrupted) {
                    throw interrupted;
                }
                throw new IOException("Unexpected dependency failure", cause);
            }
        }

        private static void cancel(Future<?> future) {
            if (future != null && !future.isDone()) {
                future.cancel(true);
            }
        }
    }

    private static final class ServiceOverloadedException extends IOException {
        private ServiceOverloadedException(String message) {
            super(message);
        }

        private ServiceOverloadedException(String message, Throwable cause) {
            super(message, cause);
        }
    }
}
```

## 4. Walking Through the Flow

### 4.1. Shared Executors

The application creates three executors and closes them on process shutdown:

- `dependencyServerExecutor` serves the stub dependencies.
- `apiServerExecutor` serves incoming requests to `/dashboard`.
- `dependencyCallExecutor` runs outbound calls from `DashboardService`.

The executors are created once at the application level. Do not place `Executors.newVirtualThreadPerTaskExecutor()` inside `handleDashboard()` or `loadDashboard()`, because creating an executor per request makes resource lifecycles hard to manage and introduces unnecessary overhead.

### 4.2. Submit First, Await After

The three calls are submitted consecutively:

```java
profile = dependencyExecutor.submit(() -> get("/profile"));
orders = dependencyExecutor.submit(() -> get("/orders"));
recommendations = dependencyExecutor.submit(() -> get("/recommendations"));
```

Only after all three tasks are submitted does the service call `Future.get()` to collect results. Waiting for `profile` before submitting `orders` and `recommendations` would serialize the dependency calls and lose the benefit of fan-out.

`Future.get()` is blocking, but the request handler runs on a virtual thread. While waiting, the virtual thread can yield its carrier during JVM-supported blocking operations. Each dependency call also executes in its own virtual thread.

### 4.3. Shared Deadline and Per-Request Timeout

`HttpRequest.timeout(750 ms)` bounds a single HTTP exchange. `TOTAL_DEADLINE_MILLIS` sets a 900 ms deadline for the entire dashboard. `await()` calculates remaining time from a single shared `System.nanoTime()` deadline, so it does not grant a fresh 900 ms to each dependency.

Waiting sequentially on three futures with independent 900 ms timeouts could push total wait time close to 2.7 seconds. Using a shared deadline keeps total wait time bounded by one budget.

### 4.4. Cancellation and Cleanup

When a dependency fails or the deadline expires, the service calls `cancel(true)` on the remaining futures. This is an interrupt-based cancellation request, not a guarantee that the dependency server immediately stops processing. The timeout on `HttpRequest` remains an important bound on each HTTP exchange.

`outboundSlots` is released in `finally` inside the task executing the HTTP call. This guarantees the permit is returned as soon as the call exits its execution block, even if the task throws an exception.

`requestSlots` limits the number of dashboard requests currently accepted for processing. `tryAcquire()` does not wait for a permit; if 32 requests are already in flight, the service fails fast with an overload error. This provides admission control and prevents an unbounded queue of waiting virtual threads.

## 5. Compiling and Running

JDK 21 is required. From the directory containing `DashboardApplication.java`, compile:

```bash
javac --release 21 --add-modules jdk.httpserver DashboardApplication.java
```

Run the application:

```bash
java --add-modules jdk.httpserver DashboardApplication
```

The application opens two local listeners:

| Address | Role |
|---|---|
| `http://127.0.0.1:8080/dashboard` | Aggregator API for clients |
| `http://127.0.0.1:8081` | Stub dependencies used in the lab |

In another terminal, call the API:

```bash
curl -i http://127.0.0.1:8080/dashboard
```

On Windows PowerShell, you can use `curl.exe` to invoke the actual curl binary and avoid PowerShell's `curl` alias.

A successful response looks like:

```json
{
  "profile": {"id": 101, "name": "An"},
  "orders": [{"id": "o-1001", "total": 250000}],
  "recommendations": [{"id": "p-501", "name": "Keyboard"}]
}
```

The stub dependencies sleep approximately 120 ms, 180 ms, and 90 ms respectively. Because they are called in parallel, total latency is typically close to the slowest dependency rather than the sum of all three delays. Actual measured time also depends on startup, scheduling, connections, and the host machine.

## 6. Testing Failure Scenarios

Stop the application with `Ctrl+C` before restarting with each system property.

### Dependency Returning HTTP 503

Start the service with the orders dependency failing:

```bash
java --add-modules jdk.httpserver -Ddemo.failOrders=true DashboardApplication
```

Call `/dashboard` again. The service returns HTTP 502 because an upstream dependency returned an unsuccessful status. The remaining futures are requested to cancel.

### Slow Dependency Response

Start the service with the recommendations dependency delayed by 1.5 seconds:

```bash
java --add-modules jdk.httpserver -Ddemo.slowRecommendations=true DashboardApplication
```

The per-dependency request timeout is 750 ms, while the total deadline is 900 ms. Call `/dashboard`; the service returns HTTP 504 when the dependency exceeds the timeout/deadline.

### Admission Control Rejecting Requests

In code, `MAX_IN_FLIGHT_REQUESTS` is 32. Lower this value to 1 to clearly observe rejection behavior while another request is being processed. You can increase one dependency's latency using a system property and send multiple near-simultaneous requests with an available load-testing tool.

Requests that fail to acquire a slot immediately receive HTTP 503 rather than queuing unboundedly. During load testing, record throughput, p95/p99 latency, 503 rate, CPU, heap, and active outbound calls. Do not draw conclusions based solely on virtual thread count.

## 7. Extension Exercises

After running the basic version, implement the following changes and record your results:

1. **Add a fourth dependency:** create `/inventory` and add another future to the fan-out. Update the outbound limit to reflect the maximum dependencies per request.
2. **Externalize URLs:** read the base URI from an environment variable or system property instead of hardcoding `127.0.0.1:8081`.
3. **Separate required and optional failures:** decide which dependencies fail the entire dashboard and which can return fallback data. Reflect partial-result status in the response.
4. **Add controlled retries:** retry only appropriate transient failures, cap retry attempts, use backoff, and account for retries within the overall deadline. Do not retry arbitrary 4xx errors or retry indefinitely.
5. **Add metrics:** track active requests, dependency duration, timeouts, failures, rejections, and permits in use. Name metrics consistently with their measurement scope.
6. **Verify shutdown:** send an in-flight request and stop the process; verify the server stops accepting new requests and executors shut down cleanly.
7. **Replace string-concatenated JSON with DTOs:** in a real service, use a project-managed JSON library to parse and serialize responses. Never concatenate untrusted dependency response bodies directly into JSON output.

## 8. Completion Criteria

| Criterion | Expected Outcome |
|---|---|
| Happy path | `/dashboard` returns data from all three dependencies with HTTP 200 |
| Fan-out | All three tasks are submitted before the service awaits results |
| Virtual threads | Request handlers and dependency tasks run on virtual-thread executors |
| Timeout | Slow dependencies are bounded by request timeout and total deadline |
| Dependency failure | Upstream 5xx is mapped to gateway error HTTP 502 |
| Deadline exceeded | Requests exceeding time budget return HTTP 504 |
| Admission control | When slots are exhausted, new requests immediately receive HTTP 503 |
| Cancellation | Remaining tasks receive `cancel(true)` after failure or timeout |
| Lifecycle | Executors are shared and closed on application shutdown |
| Observability | Latency, throughput, rejections, and per-dependency errors can be measured |

## 9. Self-Assessment Questions

1. Why must all three tasks be submitted before calling `Future.get()`?
2. Why does `newVirtualThreadPerTaskExecutor()` not replace admission control?
3. What is the difference between connect timeout, request timeout, and overall deadline?
4. Why must a single `System.nanoTime()` baseline be used to calculate remaining time?
5. What does `Future.cancel(true)` guarantee, and what does it not guarantee?
6. Why is the semaphore released in `finally` inside the dependency task itself?
7. When a dependency returns HTTP 503, why might the aggregator API return HTTP 502?
8. When should a partial response be returned instead of failing the whole dashboard?
9. Why should you not create a new virtual-thread executor for every HTTP request?
10. When increasing concurrency, what limits besides virtual thread count must be monitored?

## Conclusion

This lab built a Java 21 HTTP service that calls three dependencies concurrently using a virtual-thread `ExecutorService`. `HttpClient.send()` keeps each I/O call in a readable blocking style; `Future` coordinates results; and shared deadlines, request timeouts, cancellation, and semaphores bound both execution time and concurrency. Virtual threads help scale I/O-bound tasks, yet systems still require admission control, dependency limits, resource observability, and clear error handling. When moving this pattern to production, replace stub dependencies with real clients, use JSON DTOs, configure endpoints from the environment, and test under representative workloads.
