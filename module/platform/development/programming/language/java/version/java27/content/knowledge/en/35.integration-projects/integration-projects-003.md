# Building an Aggregating HTTP Client with Virtual Threads and ScopedValue

## 1. Integration Project Goal

Build a Java 27 application that reads data from **multiple HTTP endpoints**, executes requests concurrently using **virtual threads**, preserves a **correlation ID** for each aggregation request using **ScopedValue**, enforces response timeouts/size limits, and merges valid results into a summary table.

Business example: an inventory management application needs to aggregate the quantity of each product across two warehouses. Each warehouse exposes an HTTP endpoint. The application must produce a final result even when a third source is failing.

Integrated concepts:

- **java.net.http.HttpClient**: sending HTTP requests, handling status codes and response bodies.
- **Executors.newVirtualThreadPerTaskExecutor()**: one virtual thread per I/O task.
- **ScopedValue**: supplying immutable execution-scoped context without passing parameters through every layer.
- **Future**: awaiting results, distinguishing success from failure, and handling timeouts.
- **Records and collections**: modeling immutable inputs/results and aggregating via **Map.merge**.
- **InputStream + CharsetDecoder**: bounding byte count before decoding and parsing data.
- **HttpServer** from **jdk.httpserver**: test server running on **127.0.0.1** so the exercise runs offline.

This lesson belongs to the **Integration Projects** chapter in the **Java 27 and Related Topics** module. Only current APIs are used. **Virtual threads** have been stable since Java 21; **ScopedValue** has been stable since Java 25. Legacy APIs or features requiring preview are not used in the main project.

## 2. Expected Results

The test application creates three local endpoints:

| Source | HTTP status | Response body | Outcome |
|---|---:|---|---|
| **north** | 200 | **book=12**, **pen=4** | Accepted |
| **south** | 200 | **book=5**, **pen=3** | Accepted |
| **unstable** | 503 | Maintenance message | Recorded as failed source, excluded from totals |

Aggregation of the two successful sources:

~~~text
book=17
pen=7
~~~

Each outbound request sends the **X-Request-Id: demo-253** header obtained from the task's own ScopedValue. If the header is missing, the lesson's mock server returns an error to help surface incorrect context propagation.

The demo's error-handling policy is **partial success with failed-source reporting**. This is an illustrative business choice; systems such as payments or settlement may require **fail-fast/fail-closed** behavior and must not silently omit a source.

## 3. Architecture Diagram

~~~mermaid
flowchart TD
    A["Main / request entry"] --> B["Bind ScopedValue<RequestContext>"]
    B --> C["Aggregator"]
    C --> D["ExecutorService: virtual thread / task"]
    D --> E["Task north: rebind RequestContext"]
    D --> F["Task south: rebind RequestContext"]
    D --> G["Task unstable: rebind RequestContext"]
    E --> H["HttpClient.send + bounded response"]
    F --> H
    G --> H
    H --> I["Validate HTTP status + parse text"]
    I --> J["SourceResult: success or error"]
    J --> K["Await all with deadline"]
    K --> L["Merge results + report failures"]
~~~

**Data ownership rule:** tasks only construct isolated results and never concurrently mutate a shared **HashMap**. After the Futures are collected, the **aggregating thread** merges results in a deterministic order.

**Lifecycle ownership rule:** the executor is closed at the end of its scope, the HttpClient is shared across requests in an aggregation batch, and every response InputStream must be closed.

## 4. Scope Boundaries and Assumptions

To allow learners to run completely offline, the HTTP endpoints are created with **com.sun.net.httpserver.HttpServer**, a **JDK-specific API documented in the jdk.httpserver module**. It is suited for demos, tests, and small tools; **it must not be treated as a production-ready API gateway**.

The demo data uses a minimal format:

~~~text
product=quantity
product=quantity
~~~

Example:

~~~text
book=12
pen=4
~~~

This is **not JSON**. Java SE does not provide a general-purpose JSON parser in its standard modules for direct use here. When integrating with real JSON APIs, choose a maintained JSON library, define DTOs/schemas, and configure size, depth, and element-count limits; never use **split** to parse JSON.

Demo limitations:

- Sources are **hardcoded** under **127.0.0.1**, accepting no arbitrary user-supplied URLs.
- At most 3 sources; simple, few-line input data.
- Each response has a byte limit, requests have timeouts, and the whole aggregation batch has a deadline.
- No database, auth, TLS, or external metrics system.
- All network operations occur over the local machine's loopback interface.

These boundaries are intentional to keep the focus on the HTTP client + virtual threads + ScopedValue model; production extensions are covered at the end of the lesson.

## 5. What Are Virtual Threads and When Should They Be Used?

A **virtual thread** is a lightweight Java Thread managed by the JVM so it can serve many I/O-waiting tasks at a lower cost than creating the same number of platform threads.

Example:

~~~java
Thread.startVirtualThread(() -> {
    System.out.println("Running in a virtual thread");
});
~~~

With multiple tasks returning results, using **ExecutorService** is more convenient:

~~~java
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<Integer> result = executor.submit(() -> 40 + 2);
    System.out.println(result.get()); // 42
}
~~~

**Do not use virtual threads expecting to magically speed up CPU-bound computation.** They are particularly effective when there are many I/O tasks waiting on responses. CPU work remains bounded by available cores and OS resources.

**Do not pool virtual threads in a fixed-size group for reuse.** The **newVirtualThreadPerTaskExecutor()** factory creates a new virtual thread per task, imposes no built-in task limit, and does not provide automatic backpressure. Place quotas/concurrency limits at appropriate boundaries, especially in front of downstream APIs with connection limits.

## 6. HttpClient: One Shared Instance for Multiple Requests

Java supports **java.net.http.HttpClient** with synchronous or asynchronous sending:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

try (HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build()) {

    HttpRequest request = HttpRequest.newBuilder(
            URI.create("https://example.com/"))
        .timeout(Duration.ofSeconds(3))
        .GET()
        .build();

    // Only run in environments permitted to access the Internet:
    // HttpResponse<String> response = client.send(
    //     request, HttpResponse.BodyHandlers.ofString()
    // );
}
~~~

**HttpClient** is immutable once built, can be reused across many requests, and manages connection pools. Creating a new client per item usually forfeits connection reuse benefits.

**send(...)** blocks the calling thread until a response arrives per the BodyHandler, which fits an I/O-waiting concurrency model well when executed on a virtual thread.

The two timeouts differ:

- **connectTimeout**: applies to establishing a connection in situations where HttpClient must open a new connection.
- **HttpRequest.Builder.timeout**: request duration per the HttpClient contract; it does not mean the remote server necessarily stopped work the moment the client timed out.

On a redirect, the redirect target may differ from the original host/port. The demo chooses **Redirect.NEVER** to keep endpoints under control.

## 7. Why Choose `send` Over `sendAsync` for This Project?

Both **send** and **sendAsync** remain supported APIs. There are two primary ways to build fan-out:

| Approach | Coordination | Suitable When |
|---|---|---|
| **send + virtual threads** | Each virtual thread awaits its own result, joined via Future | Sequential control flow, straightforward try/catch |
| **sendAsync + CompletableFuture** | Composes asynchronous stages | Non-blocking composition needed at the application layer |
| **StructuredTaskScope** | Structured concurrency, manages parent–child relationships | API is still **preview in Java 27** |

Because the goal is practicing virtual threads and ScopedValue **without enabling preview**, the main project uses **send + virtual-thread-per-task executor**.

Do not dump a huge number of concurrent I/O requests into an executor and assume the network and upstream services will withstand it. Virtual threads reduce the cost of waiting threads; they **do not increase database connection counts or remote API quotas**.

## 8. ScopedValue: Immutable Context Within an Execution Scope

**ScopedValue<T>** passes context from a caller down to deep callees without adding parameters at every layer.

~~~java
public class ScopedValueIntro {
    private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

    static void operation() {
        System.out.println(REQUEST_ID.get());
    }

    public static void main(String[] args) {
        ScopedValue.where(REQUEST_ID, "req-42")
            .run(ScopedValueIntro::operation);

        System.out.println(REQUEST_ID.isBound()); // false
    }
}
~~~

The binding exists only during the execution scope of **run(...)** or **call(...)**. When the method exits, even via an exception, the prior binding is restored.

**ScopedValue is a key**, and data bound to the key should be **immutable** or properly synchronized if shared. It is well suited for **request IDs, authenticated tenant contexts, non-sensitive trace info, or read-only per-request configuration**.

Do not use ScopedValue as a global mutable state store. Do not place passwords, access tokens, or sensitive data into context merely for convenient logging.

## 9. Rebinding and Per-Request Context

Bindings can be nested:

~~~java
private static final ScopedValue<String> REQUEST_ID =
    ScopedValue.newInstance();

ScopedValue.where(REQUEST_ID, "outer").run(() -> {
    System.out.println(REQUEST_ID.get()); // outer

    ScopedValue.where(REQUEST_ID, "inner").run(() -> {
        System.out.println(REQUEST_ID.get()); // inner
    });

    System.out.println(REQUEST_ID.get()); // outer
});

System.out.println(REQUEST_ID.isBound()); // false
~~~

It differs from **ThreadLocal.set(...)** in that the binding has a clear lexical/dynamic scope and automatically reverts after the call. However, **code must hold a reference to the ScopedValue key** to read its binding.

In this project, a **RequestContext(String requestId)** record is created at the entry point and actively propagated to child tasks.

## 10. Critical Pitfall: ExecutorService Does Not Automatically Inherit ScopedValue Bindings

**ScopedValue bindings are per-thread**. If a thread with a bound REQUEST_CONTEXT submits a task to an **ExecutorService**, the created task may run on another thread **without that binding**.

Do not write this:

~~~java
// Wrong if assuming the executor propagates ScopedValue automatically:
ScopedValue.where(CONTEXT, context).run(() -> {
    executor.submit(() -> {
        // CONTEXT.get() may throw NoSuchElementException.
        use(CONTEXT.get());
    });
});
~~~

The pattern for **virtual-thread-per-task executor**:

~~~java
RequestContext captured = CONTEXT.get();

Future<Result> future = executor.submit(() ->
    ScopedValue.where(CONTEXT, captured)
        .call(() -> performRemoteCall())
);
~~~

**Capture the context on the thread that holds the binding**, then **rebind it inside the task itself**. Never use a static mutable field like **currentContext = ...** to pass data across requests: concurrent requests will overwrite one another.

**StructuredTaskScope** supports inheriting ScopedValue bindings for subtasks created via **fork**, though that API is **preview in Java 27**. Do not assume that inheritance model applies to arbitrary executors or ThreadFactories.

## 11. Immutable Data Model for Aggregation

The application uses these records:

~~~java
record RequestContext(String requestId) {}

record Endpoint(String name, URI uri) {}

record SourceResult(
    String source,
    Map<String, Integer> counts,
    String errorCode
) {
    SourceResult {
        counts = Map.copyOf(counts);
    }

    boolean succeeded() {
        return errorCode == null;
    }
}
~~~

Purpose:

- **RequestContext** stores the correlation ID, not mutable business state.
- **Endpoint** identifies an application-configured source.
- **SourceResult** holds an unmodifiable copy of a source's data alongside a stable error code.
- **Tasks never update a shared total**; each task returns a single result.

In the exercise file, these records are declared **static nested** inside the demo class so it compiles as a single file.

## 12. Mock Protocol and Data Limits

Each successful upstream returns **Content-Type: text/plain; charset=utf-8** with a payload shaped like:

~~~text
book=12
pen=4
~~~

The validator requires:

- At most **4,096 bytes** per response.
- At most **16 non-empty data lines**.
- Keys matching **[a-z][a-z0-9-]{0,15}**.
- Non-negative decimal quantities, at most **100,000**.
- No duplicate keys within the same source.
- At least one valid data line.
- Body bytes must be **valid UTF-8**, never silently substituting malformed bytes with replacement characters.

This is a **demo-specific contract**, not a parser for arbitrary text formats or standard CSV protocols.

**If a real API returns JSON**, use a maintained JSON parser with DTO/schema validation. Do not try to adapt the demo's **split("=")** code to parse JSON or HTML.

## 13. Reading Streaming Responses and Bounding Bytes Before Decoding

**BodyHandlers.ofString()** is convenient for small, trusted responses; to enforce byte limits directly in the demo, use **BodyHandlers.ofInputStream()**:

~~~java
HttpResponse<InputStream> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofInputStream()
);

try (InputStream stream = response.body()) {
    byte[] bytes = stream.readNBytes(MAX_RESPONSE_BYTES + 1);

    if (bytes.length > MAX_RESPONSE_BYTES) {
        throw new IllegalArgumentException("Response too large");
    }

    // Decode and parse bytes after the byte-bounding check.
}
~~~

Reading **one extra byte** distinguishes a body at the exact limit from one with excess remaining data. For a payload capped at 4 KiB, holding 4,097 bytes in RAM is acceptable.

**Network timeouts and concurrency limits are still required**: a server trickling data slowly can hold a task waiting even when total bytes are small.

The response InputStream must be **fully read or closed** to release associated resources. Never leave the stream open when the response carries an error HTTP status or when the parser rejects the data.

## 14. Do Not Confuse the Three Kinds of Timeouts

The project has three time limits:

| Level | Example | Meaning |
|---|---|---|
| **connect timeout** | 2 seconds | Connection establishment limit per HttpClient |
| **request timeout** | 3 seconds | Limit per HTTP request |
| **aggregation deadline** | 4 seconds | Overall wait across all Futures |

**Important:** Calling **future.get(4, SECONDS)** sequentially over N futures can wait nearly **N × 4 seconds** in total. The demo computes **one shared deadline** from **System.nanoTime()**, then waits for the remaining duration on each step.

**Cancel does not mean the remote server rolled back.** **Future.cancel(true)** requests task cancellation/interruption via the executor; when interrupted, **HttpClient.send** attempts to cancel the HTTP exchange, yet server-side work may already have partially executed.

For operations with side effects like payments or order creation, separate idempotency keys, transactions, and retry contracts are mandatory. This demo only reads (GET) data for aggregation.

## 15. Partial Result and Error Policy

A request returning **HTTP 503** cannot be treated as valid empty data. It is represented as a **SourceResult with a non-null errorCode**.

Illustrative error codes:

| Code | When |
|---|---|
| **http_503** | HTTP upstream returned 503 |
| **transport_error** | IOException during HTTP request/body |
| **invalid_payload** | Data violates schema, invalid UTF-8, or exceeds limits |
| **deadline_exceeded** | Future did not complete within the shared deadline |
| **task_failed** | Task failed with an unhandled exception |
| **cancelled** | Task was cancelled |

The aggregation outcome records **both successful and failed sources**. Never silently turn an error into zero, because **missing data is different from zero quantity**.

Real applications must explicitly decide how partial results appear in reports: marking **incomplete**, rejecting if a critical source fails, or retaining a recent snapshot per an approved contract.

## 16. Complete Demo: Single Java 27 File, Running Offline

Create **AggregatingHttpClientDemo.java** with the following contents. The program starts three mock upstreams on loopback, calls them concurrently, propagates the request ID via ScopedValue, and closes all resources after printing the report.

~~~java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class AggregatingHttpClientDemo {
    private static final int MAX_BODY_BYTES = 4096;
    private static final int MAX_LINES = 16;
    private static final ScopedValue<RequestContext> CONTEXT =
        ScopedValue.newInstance();

    record RequestContext(String requestId) {}

    record Endpoint(String name, URI uri) {}

    record SourceResult(
            String source,
            Map<String, Integer> counts,
            String errorCode) {

        SourceResult {
            counts = Map.copyOf(counts);
        }

        boolean succeeded() {
            return errorCode == null;
        }

        static SourceResult failed(String source, String code) {
            return new SourceResult(source, Map.of(), code);
        }
    }

    static String decodeUtf8Strict(byte[] bytes)
            throws CharacterCodingException {

        return StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes))
            .toString();
    }

    static Map<String, Integer> parseCounts(String payload) {
        Map<String, Integer> values = new TreeMap<>();
        int rows = 0;

        for (String line : payload.split("\\R", -1)) {
            if (line.isEmpty()) {
                continue;
            }

            if (++rows > MAX_LINES || line.length() > 64) {
                throw new IllegalArgumentException("Too many/long rows");
            }

            String[] pair = line.split("=", -1);

            if (pair.length != 2
                    || !pair[0].matches("[a-z][a-z0-9-]{0,15}")
                    || !pair[1].matches("(?:0|[1-9][0-9]{0,5})")) {
                throw new IllegalArgumentException("Invalid row");
            }

            int quantity = Integer.parseInt(pair[1]);

            if (quantity > 100_000
                    || values.putIfAbsent(pair[0], quantity) != null) {
                throw new IllegalArgumentException("Invalid quantity/key");
            }
        }

        if (values.isEmpty()) {
            throw new IllegalArgumentException("Empty dataset");
        }

        return Map.copyOf(values);
    }

    static SourceResult fetch(HttpClient client, Endpoint endpoint)
            throws InterruptedException {

        String requestId = CONTEXT.get().requestId();

        HttpRequest request = HttpRequest.newBuilder(endpoint.uri())
            .timeout(Duration.ofSeconds(3))
            .header("X-Request-Id", requestId)
            .GET()
            .build();

        try {
            HttpResponse<InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream()
            );

            try (InputStream stream = response.body()) {
                if (response.statusCode() != 200) {
                    return SourceResult.failed(
                        endpoint.name(), "http_" + response.statusCode()
                    );
                }

                byte[] bytes = stream.readNBytes(MAX_BODY_BYTES + 1);

                if (bytes.length > MAX_BODY_BYTES) {
                    return SourceResult.failed(
                        endpoint.name(), "invalid_payload"
                    );
                }

                String payload = decodeUtf8Strict(bytes);
                Map<String, Integer> counts = parseCounts(payload);

                return new SourceResult(endpoint.name(), counts, null);
            }
        } catch (CharacterCodingException | IllegalArgumentException ex) {
            return SourceResult.failed(endpoint.name(), "invalid_payload");
        } catch (IOException ex) {
            return SourceResult.failed(endpoint.name(), "transport_error");
        }
    }

    static List<SourceResult> aggregate(
            HttpClient client, List<Endpoint> endpoints)
            throws InterruptedException {

        RequestContext captured = CONTEXT.get();
        List<Future<SourceResult>> futures = new ArrayList<>();

        try (ExecutorService executor =
                Executors.newVirtualThreadPerTaskExecutor()) {

            for (Endpoint endpoint : endpoints) {
                futures.add(executor.submit(() -> {
                    return ScopedValue.where(CONTEXT, captured).call(
                        () -> fetch(client, endpoint)
                    );
                }));
            }

            // One shared deadline, without summing individual Future timeouts.
            long deadline = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(4);

            List<SourceResult> results = new ArrayList<>();

            for (int index = 0; index < endpoints.size(); index++) {
                Endpoint endpoint = endpoints.get(index);
                Future<SourceResult> future = futures.get(index);
                long remaining = deadline - System.nanoTime();

                try {
                    if (remaining <= 0 && !future.isDone()) {
                        throw new TimeoutException("Aggregation deadline");
                    }

                    results.add(future.get(
                        Math.max(remaining, 0L), TimeUnit.NANOSECONDS
                    ));
                } catch (TimeoutException ex) {
                    future.cancel(true);
                    results.add(SourceResult.failed(
                        endpoint.name(), "deadline_exceeded"
                    ));
                } catch (ExecutionException ex) {
                    results.add(SourceResult.failed(
                        endpoint.name(), "task_failed"
                    ));
                } catch (CancellationException ex) {
                    results.add(SourceResult.failed(
                        endpoint.name(), "cancelled"
                    ));
                }
            }

            return List.copyOf(results);
        } catch (InterruptedException ex) {
            futures.forEach(future -> future.cancel(true));
            Thread.currentThread().interrupt();
            throw ex;
        }
    }

    static Map<String, Integer> mergeSuccessful(
            List<SourceResult> results) {

        Map<String, Integer> totals = new TreeMap<>();

        for (SourceResult result : results) {
            if (!result.succeeded()) {
                continue;
            }

            result.counts().forEach(
                (key, count) ->
                    totals.merge(key, count, Math::addExact)
            );
        }

        return Collections.unmodifiableMap(totals);
    }

    static void sendMock(
            HttpExchange exchange, int status, String body)
            throws IOException {

        try (exchange) {
            String requestId =
                exchange.getRequestHeaders().getFirst("X-Request-Id");

            if (!"demo-253".equals(requestId)) {
                status = 400;
                body = "missing request context";
            }

            byte[] bytes = body.getBytes(StandardCharsets.UTF_8);

            exchange.getResponseHeaders().set(
                "Content-Type", "text/plain; charset=utf-8"
            );
            exchange.sendResponseHeaders(status, bytes.length);

            try (OutputStream output = exchange.getResponseBody()) {
                output.write(bytes);
            }
        }
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 0), 0
        );

        server.createContext(
            "/north", exchange ->
                sendMock(exchange, 200, "book=12\npen=4\n")
        );

        server.createContext(
            "/south", exchange ->
                sendMock(exchange, 200, "book=5\npen=3\n")
        );

        server.createContext(
            "/unstable", exchange ->
                sendMock(exchange, 503, "maintenance")
        );

        try (ExecutorService serverExecutor =
                Executors.newVirtualThreadPerTaskExecutor()) {

            server.setExecutor(serverExecutor);
            server.start();

            int port = server.getAddress().getPort();
            String origin = "http://127.0.0.1:" + port;

            List<Endpoint> endpoints = List.of(
                new Endpoint("north", URI.create(origin + "/north")),
                new Endpoint("south", URI.create(origin + "/south")),
                new Endpoint("unstable", URI.create(origin + "/unstable"))
            );

            try (HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(2))
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build()) {

                RequestContext requestContext =
                    new RequestContext("demo-253");

                List<SourceResult> results = ScopedValue
                    .where(CONTEXT, requestContext)
                    .call(() -> aggregate(client, endpoints));

                int successCount = 0;

                for (SourceResult result : results) {
                    if (result.succeeded()) {
                        successCount++;
                        System.out.println(result.source() + ": OK");
                    } else {
                        System.out.println(
                            result.source() + ": " + result.errorCode()
                        );
                    }
                }

                Map<String, Integer> totals =
                    mergeSuccessful(results);

                totals.forEach((key, value) ->
                    System.out.println(key + "=" + value)
                );

                System.out.println(
                    "successful=" + successCount
                    + " failed=" + (results.size() - successCount)
                );
            } finally {
                server.stop(0);
            }
        }
    }
}
~~~

The program has no external library dependencies. It uses **HttpServer** to simulate upstreams; the HTTP client application **still** uses the Java SE **java.net.http.HttpClient** API.

**Important note on the source code:** **ScopedValue** is a finalized API in Java 27, so **--enable-preview** is not needed for this example. **StructuredTaskScope** is neither imported nor used.

## 17. Compiling and Running on JDK 27

From the directory containing **AggregatingHttpClientDemo.java**:

~~~bash
javac --add-modules jdk.httpserver AggregatingHttpClientDemo.java
java --add-modules jdk.httpserver AggregatingHttpClientDemo
~~~

If running inside a named JPMS module, the module descriptor will need:

~~~java
module demo.aggregation {
    requires java.net.http;
    requires jdk.httpserver;
}
~~~

The demo class code must then be placed in the appropriate package and module structure; the two short commands above are for a **single-file classpath demo**, not a named-module project.

Expected output:

~~~text
north: OK
south: OK
unstable: http_503
book=17
pen=7
successful=2 failed=1
~~~

**Display order is intentionally preserved in endpoint-list order**, not response completion order. The port is selected automatically by the OS from port 0 and need not be known in advance. Even without an Internet connection, the program performs real HTTP requests over loopback.

## 18. Dissecting the Demo's Execution Flow

1. **Main** creates an HttpServer on **127.0.0.1:0** and registers three routes.
2. The server opens a listener; the OS allocates an available port.
3. Main creates a shared HttpClient with a connect timeout and no redirect following.
4. Main binds **CONTEXT** to **RequestContext("demo-253")** via **ScopedValue.where(...).call(...)**.
5. **aggregate** reads the bound context and creates a virtual-thread-per-task executor.
6. Each task executes **ScopedValue.where(CONTEXT, captured).call(...)** to bind its own context.
7. **fetch** reads the request ID from ScopedValue, attaches it to the HTTP header, and sends the request.
8. The mock server checks the header; without context, it returns HTTP 400.
9. The client reads the bounded body, verifies the status, decodes UTF-8, and parses counts.
10. **aggregate** awaits the Futures within the shared deadline and returns a SourceResult per source.
11. **mergeSuccessful** sums quantities across successful sources by key.
12. **try-with-resources** and finally blocks close response bodies, HttpClient, executor, and HttpServer.

~~~mermaid
sequenceDiagram
    participant M as Main
    participant A as Aggregator
    participant V1 as Virtual thread north
    participant V2 as Virtual thread south
    participant V3 as Virtual thread unstable
    participant S as Mock HTTP server
    M->>A: ScopedValue bound; aggregate()
    A->>V1: submit + rebind
    A->>V2: submit + rebind
    A->>V3: submit + rebind
    par Concurrent requests
        V1->>S: GET /north + X-Request-Id
        V2->>S: GET /south + X-Request-Id
        V3->>S: GET /unstable + X-Request-Id
    end
    S-->>V1: 200 + counts
    S-->>V2: 200 + counts
    S-->>V3: 503
    V1-->>A: SourceResult OK
    V2-->>A: SourceResult OK
    V3-->>A: SourceResult failed
    A-->>M: Results in endpoint order
    M->>M: Merge only successful counts
~~~

## 19. Why Not Use a Shared Mutable Map?

An error-prone design:

~~~java
// Anti-pattern: plain Map is not thread-safe.
Map<String, Integer> totals = new HashMap<>();

// Multiple tasks executing concurrently:
totals.merge("book", quantity, Integer::sum);
~~~

**HashMap** does not support safe concurrent writes. Even if switched to **ConcurrentHashMap**, the problem also involves merge ordering, mid-flight failures, overflow checking, and snapshot consistency when returning a response.

The demo chooses a simpler approach:

- Tasks only read configuration and write **local** data.
- Each task returns an **immutable SourceResult**.
- The aggregating thread merges **after collecting results**, using **TreeMap** for deterministic output ordering.
- **Math.addExact** detects overflow instead of silently wrapping around.

If totals can exceed `int`, design with **long** or **BigInteger** per the data contract; do not omit overflow checks assuming real numbers will always stay small.

## 20. Is Context Data Always Inherited?

No. **ScopedValue has two distinct behaviors to remember**:

| Mechanism | ScopedValue binding to new task |
|---|---|
| Normal method call on same thread | Yes, within the binding scope |
| Nested binding on same thread | Yes, inner scope binding takes precedence |
| **ExecutorService.submit(...)** | **Not automatically** inherited |
| Ordinary **Thread.startVirtualThread(...)** | **Not automatically** inherited from caller |
| **StructuredTaskScope.fork(...)** | Yes, via structured inheritance of scoped bindings (**Java 27 preview API**) |
| Task rebinds with **ScopedValue.where(...).call(...)** | Yes, for the task's execution duration |

This is a critical distinction in systems with many tasks lacking a strict parent–child relationship. Using a virtual thread **does not** automatically make the submitting thread's context present inside the task.

**Do not use ThreadLocal as a hidden shadow copy of ScopedValue.** When carrying context across an executor, capture an immutable record and rebind it explicitly.

## 21. ScopedValue Is Neither Proof of Authentication Nor Access Control

The **X-Request-Id** header in the example is solely for **correlating logs/operations of the same request**, not representing an authenticated principal. External clients can spoof headers if a server trusts them unconditionally.

In a real gateway/API:

1. Authenticate requests at ingress using a proper mechanism.
2. Determine principal/tenant **from server-side authentication results**, not from the body or an arbitrary header.
3. Build an immutable context containing only information **truly needed downstream**.
4. Bind the context for the request handling scope and, when using ExecutorService, rebind in each task.
5. On outbound HTTP calls, forward only permitted metadata to dependencies; never broadcast full context or tokens to every source.
6. Enforce authorization at the data-access layer; **ScopedValue does not replace access checks**.

Example of a context built from a trusted source in a larger design:

~~~java
record RequestContext(
    String requestId,
    String tenantId
) {}

// authenticatedTenantId must come from server-side authentication,
// not directly from a request parameter.
~~~

**Do not store mutable objects holding sessions or sensitive data in ScopedValue and let multiple tasks mutate them concurrently.** Use immutable records or controlled synchronization when mutable state must genuinely be shared.

## 22. Concurrency Limits and Backpressure

**newVirtualThreadPerTaskExecutor** is neither a semaphore nor a thread pool with built-in I/O concurrency limits. Creating many virtual threads is cheaper than platform threads, but downstream services remain constrained by connections, CPU, memory, rate limits, and request capacity.

A system receiving **thousands of endpoints** that spawns tasks for all of them immediately can trigger:

- Excessive TCP/TLS connections.
- Partner API rate-limit breaches.
- Rising memory consumption and open response streams.
- Cascading queuing or retries.
- Bottlenecks at DNS, proxies, file descriptors, or downstream services.

Example using **Semaphore** to cap in-flight HTTP calls:

~~~java
import java.util.concurrent.Semaphore;

Semaphore outboundPermits = new Semaphore(8);

// Inside each virtual thread's callable:
outboundPermits.acquire();

try {
    // Call fetch(client, endpoint) here.
    // At most 8 tasks enter the HTTP call section concurrently.
} finally {
    outboundPermits.release();
}
~~~

This snippet illustrates placement of the control. In a real application, **the Semaphore must be shared at the proper scope** (e.g., per upstream/tenant or service-wide), rather than allocating a fresh semaphore per request and mistakenly thinking total connections are capped.

A Semaphore bounds **tasks currently inside the HTTP call section**, not the number of submitted tasks. Also cap **endpoints per batch, queued requests, and total ingress concurrency**.

## 23. The Shared Deadline in the Demo Is Best Effort, Not Hard Real-Time

The code:

~~~java
long deadline = System.nanoTime()
    + TimeUnit.SECONDS.toNanos(4);
~~~

and:

~~~java
long remaining = deadline - System.nanoTime();
future.get(Math.max(remaining, 0L), TimeUnit.NANOSECONDS);
~~~

prevents **multiplying individual timeouts by the number of sources** while awaiting Futures. **System.nanoTime()** is suited for measuring elapsed intervals, unlike **Instant.now()** which uses wall-clock time.

However, understand its limits:

- The deadline is computed **after tasks are submitted**, so it excludes time spent before deadline computation begins.
- **Future.cancel(true)** is an interruption/cancellation request, not a guarantee every task stops instantly.
- **ExecutorService.close()** waits for tasks to finish per the executor's contract; if a task does not cooperate with interruption, the overall method can still exceed four seconds.
- With **BodyHandlers.ofInputStream**, **HttpClient.send** can complete once headers arrive, while **InputStream.readNBytes** continues waiting for the body. Never treat **HttpRequest.timeout** as a hard deadline guaranteeing full stream processing completes under all circumstances.
- When reading bodies as streams, include stream closing/cancellation mechanisms and a watchdog if strict SLAs apply.

**Thus, the 4-second value in the lesson is a deadline for the Future-awaiting phase, not a hard real-time request-completion guarantee.** In production, design **end-to-end request budgets, cancellation, network read/idle timeouts, and resource cleanup** aligned with your HTTP client, proxy, and server framework.

## 24. Handling `InterruptedException` Properly

**InterruptedException** signals a request to interrupt a waiting thread; never swallow it and continue waiting indefinitely.

In a method allowed to rethrow:

~~~java
try {
    return future.get();
} catch (InterruptedException interrupted) {
    future.cancel(true);
    Thread.currentThread().interrupt();
    throw interrupted;
}
~~~

**Do not write**:

~~~java
try {
    return future.get();
} catch (InterruptedException ignored) {
    return fallback; // Swallows the interrupt signal, which can impede shutdown.
}
~~~

If the caller already declares **throws InterruptedException**, you can let it propagate and handle cleanup at the boundary. Calling **Thread.currentThread().interrupt()** when catching and rethrowing preserves the signal for callers, though you should understand the semantics of the libraries in use.

**Interrupting a thread is not equivalent to rolling back a transaction on another server.** For POST/PUT calls with side effects, cancellation can arrive after the server has already committed. Idempotency tokens and status-confirmation contracts are required.

## 25. HTTP 200 Is Not Enough to Prove Data Is Usable

In the demo, receiving HTTP status 200 still triggers checks for:

- Can the response body be read?
- Does the body exceed **4,096 bytes**?
- Is the UTF-8 valid?
- Does the content match the demo grammar?
- Do line counts, key lengths, quantities, or duplicate keys violate constraints?
- Does addition overflow during aggregation?

~~~text
HTTP 200
   ↓
Body bounded?
   ↓
UTF-8 valid?
   ↓
Schema/grammar valid?
   ↓
Business constraints valid?
   ↓
SourceResult.success
~~~

A source returning status 200 with corrupted data must be classified as **invalid_payload**, never silently treated as a zero sum. Conversely, an HTTP 503 source must be represented as an error for that source rather than an empty dataset.

If a product permits valid empty datasets, **update the parser contract** to distinguish "zero items" from a response missing data due to an error.

## 26. Bounding Responses by Bytes, Rows, and Numeric Values

Each limit guards against a distinct risk:

| Limit | Purpose |
|---|---|
| **MAX_BODY_BYTES = 4096** | Prevents large response bodies from pressuring RAM |
| **MAX_LINES = 16** | Bounds the number of records to parse |
| **line.length() <= 64** | Blocks an excessively long record |
| **key length <= 16** | Enforces product-code length per contract |
| **quantity <= 100000** | Protects the business value domain |
| **Math.addExact** | Detects overflow when summing across sources |
| **request timeout/deadline** | Reduces waiting time, does not replace hard I/O caps |
| **concurrency/rate limit** | Protects resources beyond payload size |

Byte limits **do not** automatically guard against decompression expansion. If using gzip, ZIP, or JSON parsers, add decompressed size caps, nesting depth limits, element counts, and CPU/time budgets.

For JSON APIs, object property counts, array depth, and self-referential structures in object mappers all require policies; never rely solely on the HTTP **Content-Length** header.

## 27. Moving to HTTPS and Real APIs

The demo uses **http://127.0.0.1** because it runs strictly on loopback. In production, upstreams must typically use **HTTPS** with valid certificate and hostname verification.

Example of a preconfigured endpoint:

~~~java
URI endpoint = URI.create(
    "https://inventory-api.example.com/v1/stock"
);

HttpRequest request = HttpRequest.newBuilder(endpoint)
    .timeout(Duration.ofSeconds(5))
    .header("Accept", "application/json")
    .GET()
    .build();
~~~

**inventory-api.example.com** here is purely illustrative, not a live service to contact. In real integrations:

- Never disable TLS certificate/hostname validation to work around configuration errors.
- Never place access tokens in query strings or log raw authentication headers.
- Only send tokens to authorized upstreams.
- Validate request/response schemas, body limits, rate limits, and retries.
- Reuse a single HttpClient aligned with the application lifecycle instead of creating one per request.
- Separate timeout/host/port configuration from business code per deployment policy.

**HTTP success does not guarantee final data is complete or consistent across systems.** If inventory counts change continuously, readings from two warehouses can reflect two different instants; add snapshot versions/timestamps or synchronization contracts if the domain requires them.

## 28. Preventing SSRF When Endpoints Can Be Controlled

If the application is extended to accept user-supplied URIs, it can become an **SSRF proxy** abused to reach internal networks, metadata services, or unauthorized destinations.

Defense requires combining:

1. **Host and scheme allowlists** (typically HTTPS only and administrator-configured upstreams).
2. Allowing only necessary **ports**.
3. Never automatically following redirects to other hosts without re-checking the full policy.
4. Inspecting all **IPv4/IPv6** addresses a hostname can resolve to.
5. Controlling **DNS rebinding/TOCTOU** between hostname checks and actual connection establishment.
6. Using an **egress gateway/proxy** or transport enforcing destination IP policies when high assurance is required.
7. Enforcing timeouts, concurrency caps, size limits, and quotas at multiple layers.
8. Preserving strict TLS trust/hostname verification.

**Simply parsing a URI or calling InetAddress.getAllByName once does not create a complete SSRF filter.** DNS can change before connecting, and proxies may perform their own resolution elsewhere.

In the demo, endpoints are constructed **solely from code-owned localhost addresses**, so no arbitrary user URI input exists.

## 29. Retries: Only with an Explicit Policy

An HTTP 503 source may recover if retried after a short delay, yet improper retries amplify load on an already struggling system.

Rules:

- Retry only when errors are **likely transient** and the operation is **idempotent** or carries an idempotency guarantee.
- Set a **maximum retry count**, total time budget, and **jittered backoff**.
- Never retry blindly on persistent DNS, TLS, authorization, or schema failures.
- Respect response headers like **Retry-After** when the API contract requires it.
- All retries must share the **end-to-end deadline**, never creating an unbounded new budget.
- Record retry metrics so real upstream errors remain visible.
- Beware of stacked retries across layers (client, service mesh, load balancer).

~~~text
Fan-out 3 sources
  ↓
1 source fails 503
  ↓
Conditional retry, up to pre-configured cap
  ↓
Must still stay within request budget
  ↓
Source succeeds or failure is explicitly recorded
~~~

**The demo intentionally does not retry**: output must stay deterministic and demonstrate partial results. When adding retries, test recovery, prolonged failure, and timeout occurring mid-backoff.

## 30. Partial Success, Data Consistency, and Product Policy

There are several ways to respond when an upstream fails:

| Strategy | Behavior | When Appropriate |
|---|---|---|
| **All-or-nothing** | One source failure fails the entire aggregation | Settlement, operations requiring complete data |
| **Partial results + status** | Returns data from successful sources alongside failure list | Dashboards, non-transactional lookups |
| **Cache fallback** | Uses latest snapshot and marks it stale | Only with explicit SLA/TTL |
| **Quorum** | Accepts when enough sources agree | Systems with a quorum contract |
| **Hedged requests** | Sends extra requests if slow | Only when benefit is measured and load is controlled |

The demo follows the second strategy. Therefore, **successful=2 failed=1** is an essential part of the result; **book=17** does not mean system-wide inventory is definitely 17.

If exposing results as a JSON API, define an explicit schema such as:

~~~json
{
  "complete": false,
  "totals": {
    "book": 17,
    "pen": 7
  },
  "sources": [
    {"source": "north", "status": "ok"},
    {"source": "south", "status": "ok"},
    {"source": "unstable", "status": "http_503"}
  ]
}
~~~

The JSON payload above only illustrates a suggested contract; the demo application currently prints to the console rather than serializing JSON.

## 31. Measuring Latency with `System.nanoTime`

Measure operation duration using a monotonic clock:

~~~java
long started = System.nanoTime();

try {
    // Call aggregator or fetch within the measured scope.
} finally {
    long elapsedNanos = System.nanoTime() - started;
    System.out.println(
        "elapsedMs=" + TimeUnit.NANOSECONDS.toMillis(elapsedNanos)
    );
}
~~~

**System.nanoTime** is appropriate for measuring durations, **not** representing absolute timestamps. When real wall-clock timestamps are needed for logs, use **Instant.now()** or a configured application clock.

Suggested metrics:

- Total sources/requests.
- Successful/failed sources.
- Aggregation latency p50/p95/p99.
- Per-upstream HTTP duration.
- Queued tasks, active outbound requests.
- Timeout/cancellation rates, retry counts.
- Response size by upstream.
- Invalid payload or schema mismatch rates.

Never use raw **request IDs** as high-cardinality metric labels. Request IDs belong in structured logs/traces with appropriate access controls and retention policies.

## 32. Difference Between Wall-Clock Latency and CPU Time

Virtual threads shine on I/O-waiting workloads. A task may live for 300 ms while consuming only a few milliseconds of CPU.

~~~text
Virtual thread lifetime:
[CPU]----[network waiting]----[CPU]
          ^ majority of wall-clock time

CPU time ≠ elapsed latency
~~~

When investigating:

- High CPU → inspect parsing, transformations, hot methods, or garbage collection.
- Low CPU yet slow requests → inspect I/O waiting, connection pools, DNS, TLS, upstream latency, or lock contention.
- Many virtual threads → not inherently a bug; check **memory, sockets, downstream limits, and backlogs**.
- Many blocked platform threads → may signal an architectural bottleneck, though not every blocking call is automatically bad.

Use **JDK Flight Recorder** and **Java Mission Control** to inspect HTTP, allocations, thread blocking, and JVM runtime events; combine with upstream tracing and metrics.

## 33. Do Not Rely on Outdated Advice About Pinning

Virtual thread scheduling and blocking behavior have improved across JDK releases. **Since JDK 24, JEP 491 changed how virtual threads interact with monitor synchronization**, reducing pinning cases that previously occurred with **synchronized**.

Therefore, do not teach that "**every time a virtual thread enters synchronized it pins its carrier thread**" as a blanket rule for Java 27.

Still verify:

- Whether blocking operations are virtual-thread compatible.
- Native/foreign calls or special runtime cases that still cause pinning/blocking.
- Whether CPU-bound workloads are saturating carrier threads.
- Whether thread-per-task fan-out exceeds downstream quotas.

Optimize based on **profiling/JFR and actual measurements** rather than blindly rewriting every synchronized block into a ReentrantLock without data.

## 34. Structured Concurrency: Upgrade Path, Still Preview in Java 27

Java 27 includes **StructuredTaskScope** in **java.util.concurrent**, but the API remains labeled **preview**, requiring **--enable-preview** and subject to change in future releases.

Concept:

~~~text
Parent task
  ├── child: north
  ├── child: south
  └── child: unstable

Parent completes only once subtasks are managed within the scope.
ScopedValue bindings can be inherited by scope.fork().
~~~

**Strengths of the structured model:**

- Subtasks are bound to the lifetime of the scope.
- Cancellation and deadlines follow clear joiner/configuration policies.
- ScopedValue bindings propagate to subtasks spawned by the scope.
- Reduces "orphaned" tasks continuing after the parent finishes.

**Why does the main demo omit StructuredTaskScope?** The lesson requires a Java 27 program **free of preview dependencies**, so it uses ExecutorService and explicit context propagation. When a project opts into preview per product policy, the fan-out can be rewritten with StructuredTaskScope following the **Javadoc of the exact JDK version in use**, rather than copying signatures from older previews since the API evolved across preview rounds.

Do not confuse **stable ScopedValue** with **preview StructuredTaskScope**: they are two APIs with different release statuses.

## 35. Unit Testing the Parser and Aggregator

The demo's parser code is a good starting point for network-free tests.

Guiding test cases:

| Input | Outcome |
|---|---|
| **book=12\\npen=4\\n** (actual newlines) | Two records |
| **book=0** | Zero is accepted |
| **book=100000** | Maximum valid value |
| **book=100001** | Rejected |
| **book=-1** | Rejected |
| **book=1\\nbook=2** | Rejected duplicate key |
| **book=999999999999** | Rejected format/length |
| **product with spaces=1** | Rejected key |
| **empty payload** | Rejected |
| **17 lines** | Rejected |
| **UTF-8 malformed bytes** | Decoder throws error |

JUnit Jupiter example testing the demo's parser class:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class AggregatingHttpClientDemoTest {
    @Test
    void parsesCounts() {
        var counts = AggregatingHttpClientDemo.parseCounts(
            "book=12\npen=4\n"
        );

        assertEquals(12, counts.get("book"));
        assertEquals(4, counts.get("pen"));
    }

    @Test
    void duplicateKeysAreRejected() {
        assertThrows(
            IllegalArgumentException.class,
            () -> AggregatingHttpClientDemo.parseCounts(
                "book=1\nbook=2\n"
            )
        );
    }

    @Test
    void emptyPayloadIsRejected() {
        assertThrows(
            IllegalArgumentException.class,
            () -> AggregatingHttpClientDemo.parseCounts("")
        );
    }
}
~~~

This test is an illustrative addition requiring a project configured with a compatible JUnit Jupiter dependency. **Do not run it during documentation authoring** and do not mix it into the main demo file.

For multi-source figures, also test **mergeSuccessful**, verifying failed upstreams are excluded and overflow is caught rather than wrapping around.

## 36. Integration Testing with a Controlled Mock Server

Scenarios for extending the mock HttpServer:

1. **200 + valid body**: aggregates accurately.
2. **503 or 429**: records errorCode, does not merge failed data.
3. **200 + empty body**: invalid_payload per contract.
4. **200 + malformed UTF-8**: invalid_payload.
5. **200 + over 4,096 bytes**: rejects oversized response.
6. **200 + more than 16 lines**: rejected.
7. **200 + duplicate keys**: rejected.
8. **Server delays headers**: request timeout.
9. **Server sends headers then trickles body slowly**: verifies body-read limits and cancellation behavior.
10. **Redirect to another host**: not followed under Redirect.NEVER.
11. **Multiple concurrent requests with different request IDs**: no context bleed.
12. **Upstream returns data causing total overflow**: system reports aggregation error per policy rather than emitting wrong totals.

**Note on timeout tests:** Do not write tests relying purely on **Thread.sleep(5)** and asserting strict timing boundaries across all CI environments. Use latches/barriers, safe timeout margins, and a mock server able to control header/body timing to reproduce states deterministically.

If CI permissions disallow binding loopback sockets, run integration tests in an appropriately authorized environment; parser unit tests can still run offline without opening sockets.

## 37. How to Verify ScopedValue Does Not Bleed Between Requests

Create two requests with two IDs and run them concurrently:

~~~text
Request A: req-A
  ├── source north  → X-Request-Id: req-A
  └── source south  → X-Request-Id: req-A

Request B: req-B
  ├── source north  → X-Request-Id: req-B
  └── source south  → X-Request-Id: req-B
~~~

The test mock server should accept/echo the per-request header rather than hardcoding **demo-253** as in the single-run demo, then verify:

- Every task belonging to A sends **req-A**.
- Every task belonging to B sends **req-B**.
- No task of A receives context B.
- After each **ScopedValue.where(...).call(...)** finishes, the binding on the outer thread is restored.
- If a task forgets to rebind, calling **CONTEXT.get()** fails explicitly instead of silently reusing a prior request's context.

This pattern is essential when an application server handles many concurrent clients. A shared static String **CURRENT_REQUEST_ID** is broken because it can be overwritten.

## 38. Resources and Shutdown When Requests Are Cancelled

Resources requiring explicit lifecycle management:

| Resource | Lifecycle |
|---|---|
| Mock **HttpServer** | start before requests, stop in finally |
| Server **ExecutorService** | closed after server stops |
| Fan-out **ExecutorService** | closed after Futures are collected/cancelled |
| **HttpClient** | created at application or demo layer, closed on shutdown |
| **Response InputStream** | closed after handling status/body on both success and failure |
| **RequestContext** | referenced only within the handling scope and active tasks |
| **Response bytes** | bounded in size, never unbounded |
| **Metrics/logs** | bounded in size and restricted in recorded fields |

**In a production application**, do not create and close an HttpClient and executor per request if service-wide lifecycles manage them more effectively. The demo uses try-with-resources to illustrate clean lifetimes and avoid leaving background threads/processes alive after exit.

Remember that a cancelled task may not release all resources instantly if code does not cooperate. Production requires **cancellation discipline, resource limits, and monitoring**.

## 39. Path from Demo to Production Service

One way to organize code by package:

~~~text
integration-service/
├── api/
│   ├── AggregationController.java
│   └── AggregationResponse.java
├── context/
│   └── RequestContext.java
├── upstream/
│   ├── UpstreamClient.java
│   ├── UpstreamEndpoint.java
│   └── UpstreamPolicy.java
├── aggregation/
│   ├── Aggregator.java
│   └── AggregateResult.java
├── observability/
│   └── MetricsAndTracing.java
└── test/
    ├── ParserContractTest.java
    ├── HttpClientIntegrationTest.java
    ├── ScopedValueIsolationTest.java
    └── TimeoutAndCancellationTest.java
~~~

This is a **suggested structure**, not files created in the workspace.

Steps:

1. Define upstream DTOs/schemas using a proper parser (e.g., JSON).
2. Configure endpoints in a server-owned, validated list.
3. Create a shared HttpClient configured with TLS/proxy/timeouts.
4. Separate request input validation from authorization.
5. Bind the ScopedValue context at request entry, rebind at task boundaries.
6. Enforce caps on upstream count, concurrency, response size, and rate limits.
7. Explicitly define retries, circuit breaking, partial results, and fallbacks.
8. Add metrics/traces/correlation IDs without exposing secrets.
9. Test load, timeouts, cancellation, malformed responses, and source outages.
10. Close resources on application shutdown and maintain a runbook for slow upstreams.

A maintainable pattern **keeps policy separate from HTTP mechanics**: the aggregator should not embed DNS validation or TLS trust logic inside a short lambda.

## 40. Common Errors Table

| Symptom | Cause | Resolution |
|---|---|---|
| **NoSuchElementException** calling ScopedValue.get | Task did not bind context | Capture/rebind explicitly at task boundary |
| Correlation ID headers mixed across requests | Static mutable field / improper ThreadLocal lifecycle | Immutable context + ScopedValue scope |
| Runs sequentially despite virtual threads | Submitting and immediately calling get in the same loop | Submit all first, then collect futures |
| Aggregation waits nearly N × timeout | Each Future.get uses a separate full timeout | Single shared deadline, compute remaining time |
| Deadline expires yet process hangs | Uncooperative cancellation; executor.close waits | Resource lifecycle, streaming-body timeouts |
| HTTP 200 but parse fails | Mismatched data contract | Validate UTF-8, schema, byte/count limits |
| 503 source summed as 0 | Missing vs. empty not distinguished | SourceResult with errorCode |
| Negative or huge quantities | Parser lacks range validation | Grammar and business constraints |
| Unexpected negative total | Integer overflow during merge | Math.addExact / wider numeric type |
| Connection count spikes | Executor spawns tasks without backpressure | Fan-out cap, per-upstream Semaphore/quota |
| Reading response body never ends | Streaming lacks a hard read deadline | Close/cancel, I/O timeout, watchdog |
| HTTP resource leak | Response stream not closed | try-with-resources |
| Redirect to forbidden endpoint | Auto-following redirects | Redirect.NEVER or revalidate every hop |
| New HttpClient per task | Connection pool not reused | Shared HttpClient lifecycle |
| High CPU despite virtual threads | CPU-bound/parsing work or rising load | Profiling and CPU limits |
| SSRF from user-supplied URLs | Missing destination policy | Allowlist and connection-time egress enforcement |
| Requires preview to compile | Used preview StructuredTaskScope | Demo uses stable APIs, no preview needed |
| Output varies between runs | Ordered by response completion | Preserve endpoint order or sort by key |

## 41. Practice Exercises

**Exercise 1 — Add a fourth warehouse.** Add endpoint **/central** returning **book=2**, **pen=1**, **pencil=9**. Verify the aggregation produces **book=19**, **pen=8**, **pencil=9** and check source statuses.

**Exercise 2 — Mid-flight interruption.** Create a mock endpoint that delays headers for several seconds; verify request timeout, Future cancellation, and actual shutdown time. Explain why Future timeouts do not guarantee a hard wall-clock deadline.

**Exercise 3 — Oversized response.** Return more than 4,096 bytes from the mock; verify **invalid_payload** and confirm the response stream is closed.

**Exercise 4 — Malformed data.** Return duplicate keys, negative quantities, quantities over 100,000, and malformed UTF-8; distinguish each error type in tests.

**Exercise 5 — Correlation ID.** Run two requests with different IDs concurrently and inspect headers in the mock server. Prove ScopedValue bindings do not bleed across requests.

**Exercise 6 — Capping concurrency.** Suppose 100 endpoints must be called while the upstream allows only 10 concurrent requests. Add a semaphore/bounded admission and measure peak concurrent calls.

**Exercise 7 — Partial results policy.** Modify the aggregator so that if a mandatory source fails, the entire request returns **incomplete** or fails closed per contract, instead of looking only at totals.

**Exercise 8 — JSON.** Use a maintained JSON parser in a separate project, defining a validated DTO, parser nesting limits, and max response bytes.

**Exercise 9 — Bounded retries.** Add retries for GET returning 503 up to 2 attempts with exponential backoff and jitter; ensure total duration stays within the designed request budget.

**Exercise 10 — Observability.** Record per-source and overall aggregation durations, emitting success/failure metrics by fixed source name without using request ID as a metric label.

**Exercise 11 — Security.** Design the policy when endpoints are configured via an admin UI. Cover HTTPS checks, host/port allowlists, redirects, SSRF, DNS rebinding, and TLS.

**Exercise 12 — Migrating to structured concurrency.** In an isolated experimental branch, explore **JDK 27's preview StructuredTaskScope** API and how it inherits ScopedValue bindings automatically. Compare lifecycle and error policies against ExecutorService; do not mix preview build flags into stable application builds without an explicit decision to support preview.

## 42. Java 27 Project Completion Checklist

- [ ] Can run an HTTP client aggregating multiple sources over loopback.
- [ ] Has explicit result/failed-source records.
- [ ] Understands **virtual threads are for I/O**, not infinite CPU scaling.
- [ ] Uses **newVirtualThreadPerTaskExecutor** and manages its lifecycle.
- [ ] Submits all tasks before collecting results.
- [ ] Uses **ScopedValue<RequestContext>** with a short-lived binding scope.
- [ ] With ExecutorService, captures context and **rebinds it inside each task**.
- [ ] Does not assume ScopedValue automatically propagates across all virtual threads.
- [ ] Does not use static mutable request context for correlation IDs.
- [ ] Shares HttpClient with connect/request timeouts and a redirect policy.
- [ ] Uses **BodyHandlers.ofInputStream** when bounded streaming is required.
- [ ] Closes response InputStream on all success and error branches.
- [ ] Bounds response bytes and parsed data size.
- [ ] Decodes UTF-8 with an explicit error policy.
- [ ] Validates schema/parser rules and rejects duplicate keys.
- [ ] Failed-source data is never mistakenly added as zero.
- [ ] Applies partial results or fail-closed policy per business rules.
- [ ] Aggregation checks for overflow and produces deterministically sorted output.
- [ ] Enforces a shared deadline and distinguishes timeouts from best-effort cancellation.
- [ ] Does not treat Future.cancel as a guarantee of upstream rollback.
- [ ] Bounds source count and outbound concurrency.
- [ ] Has tests for 200, 4xx/5xx, slow servers, and oversized/malformed responses.
- [ ] Has tests for ScopedValue isolation across concurrent requests.
- [ ] Uses HTTPS and egress/SSRF policies when calling real endpoints.
- [ ] Does not log secrets/tokens and does not use requestId as a metric label.
- [ ] Understands **StructuredTaskScope is still preview in Java 27**, while ScopedValue is stable.
- [ ] Verified the solution against real load/latency before production deployment.

**Conclusion:** an effective HTTP aggregator in Java 27 is about more than firing concurrent requests. It requires **trusted data sources per contract, accurate context propagation, resource limits, an explicit error model, and controllable task lifecycles**. Virtual threads let you write I/O-waiting code in a readable sequential style; ScopedValue scopes request context safely; and HttpClient, Future, timeouts, and validation tie them together into an integration project that can scale incrementally.

## References

- [Java SE 27 — ScopedValue](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html): binding, rebinding, per-thread semantics, and structured inheritance.
- [Java SE 27 — HttpClient](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.html): configuration, send, lifecycle, and connection reuse.
- [Java SE 27 — HttpRequest](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpRequest.html): URI, headers, and per-request timeouts.
- [Java SE 27 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): streaming responses, InputStream lifecycle.
- [Java SE 27 — Executors](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executors.html): newVirtualThreadPerTaskExecutor.
- [Java SE 27 — Future](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Future.html): get, cancellation, and timeouts.
- [Java SE 27 — ExecutorService](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html): task lifecycle, close, and shutdown.
- [Java SE 27 — StructuredTaskScope (preview)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): structured concurrency, fork/join, and ScopedValue inheritance.
- [Java SE 27 — HttpServer](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): mock loopback HTTP server.
- [Java SE 27 — CharsetDecoder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/CharsetDecoder.html): strict UTF-8 decoding.
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): virtual threads feature stabilized in JDK 21.
- [JEP 506 — Scoped Values](https://openjdk.org/jeps/506): ScopedValue finalized in JDK 25.
- [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491): monitor blocking improvements in modern JDKs.
- [OWASP — SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): outbound destinations, redirects, and DNS rebinding.
