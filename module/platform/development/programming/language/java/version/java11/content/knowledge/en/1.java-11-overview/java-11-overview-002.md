# Java 11 — HTTP, Data Processing, and Application Observability

**Context:** Java 11 topic, Orientation group. This lesson builds the mindset and implementation approach for a realistic pipeline: call an HTTP service → inspect the response → decode, validate, and transform data → emit signals to detect, investigate errors, and optimize. Sample APIs are **JDK 11** compatible; security and observability practices are chosen because they remain standard in modern systems. Java SE does not bundle a JSON object mapper or distributed tracing SDK; those parts require maintained dependencies compatible with your runtime.

## 1. From Business Requirement to an Operable HTTP Flow

A service call must go through these steps:

1. Define the **endpoint, HTTP method, headers, body, authentication mechanism, and deadline**.
2. Send the request via a reusable `HttpClient`; prefer HTTPS and configure connect/request timeouts.
3. Inspect the **status code** and headers before trusting the body. A `2xx` status does not guarantee valid data; `4xx`/`5xx` are HTTP responses, not Java exceptions by default.
4. **Decode → parse → validate → transform** according to schema, size limits, and missing-field rules; keep data errors distinct from transport errors.
5. Attach request/trace context and emit logs, metrics, and traces; measure durations thoroughly enough to locate bottlenecks or failures.

A timeout does not prove the server never processed the request. An HTTP 200 can still carry an invalid body. A log missing a correlation ID cannot be linked to operations in downstream services. Therefore, all three parts of this lesson must be designed together.

## 2. Essential HTTP Foundations

A **Request** consists of a method, URI (scheme, host, path, query), headers, and an optional body. A **Response** consists of a status, headers, and body. The `Accept` header indicates the desired format; `Content-Type` indicates how to interpret the actual payload. For text, specify the encoding explicitly, typically UTF-8. Never assume a response is always JSON or always has a body (e.g., 204 has no content).

| Group / Code | Practical Meaning |
| --- | --- |
| 2xx | Success at the HTTP layer; still must validate format and data. |
| 3xx | Redirection; apply an explicit redirect policy. |
| 400, 422 | Input failed requirements/validation; usually requires fixing the request. |
| 401, 403 | Authentication or authorization requirements not met. |
| 404, 409 | Resource not found or state conflict. |
| 429 | Rate limited; respect `Retry-After` and retry budgets. |
| 5xx | Server or intermediary error; retry only when appropriate. |

**Method semantics and idempotency:** `GET` is for reading; `PUT` and `DELETE` are designed to be idempotent; `POST` is typically not idempotent by default. Idempotency refers to **the effect on server state when repeating a request**, not requiring every response to be identical. For resource-creating `POST` requests, use an API-supported mechanism such as an idempotency key if safe retries are required.

**HTTPS/TLS:** authenticates the endpoint and protects data in transit; keep certificate verification enabled by default. Never disable TLS verification to bypass environment errors. `java.net.http.HttpClient` supports HTTP/1.1 and HTTP/2; the actual protocol is negotiated with the server and connection. Do not assume JDK 11's `HttpClient` includes capabilities from newer Java releases.

**Safe URIs:** do not let untrusted input arbitrarily determine the host or scheme, as this introduces SSRF risk. When building form-style query values, use `URLEncoder.encode(value, StandardCharsets.UTF_8)` **for each query value individually**; do not encode the entire URL with it. Never put tokens, passwords, or sensitive data into query strings or logs.

## 3. Java 11 HTTP Client

JDK 11 provides the core classes in the `java.net.http` package:

- `HttpClient`: configures connect timeout, HTTP version, and redirect policy; **reuse** it rather than creating a new client per record.
- `HttpRequest`: URI, method, headers, request timeout, and `BodyPublisher`.
- `HttpResponse<T>`: status, headers, and body processed by a `BodyHandler` into type `T`.

Example GET construction (illustrative snippet; `uri` is a valid `URI` object):

~~~java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(3))
    .followRedirects(HttpClient.Redirect.NORMAL)
    .version(HttpClient.Version.HTTP_2)
    .build();

HttpRequest request = HttpRequest.newBuilder(uri)
    .timeout(Duration.ofSeconds(8))
    .header("Accept", "application/json")
    .GET()
    .build();

HttpResponse<String> response =
    client.send(request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
~~~

Requires importing `java.net.http.*`, `java.time.Duration`, and `java.nio.charset.StandardCharsets`. `send` is a **synchronous** call; it can throw `IOException` (I/O, network, or timeout errors) or `InterruptedException`. You must **explicitly** check `response.statusCode()`: a 404 or 503 response does not automatically throw an exception just for being an HTTP error. When catching `InterruptedException`, restore the interrupt flag via `Thread.currentThread().interrupt()` and propagate the error to the caller.

Sending JSON (illustrative snippet; `endpoint` is a `URI`, `json` is valid output from a serializer):

~~~java
HttpRequest post = HttpRequest.newBuilder(endpoint)
    .timeout(Duration.ofSeconds(8))
    .header("Accept", "application/json")
    .header("Content-Type", "application/json; charset=utf-8")
    .POST(HttpRequest.BodyPublishers.ofString(json, StandardCharsets.UTF_8))
    .build();
~~~

Key body options: `BodyPublishers.ofString` sends text, `ofFile` sends a file; `BodyHandlers.ofString` fits **size-bounded** text bodies, `ofFile` writes directly to a file, and `ofInputStream` reads as a stream. For large responses, do not buffer the entire payload into a `String`; enforce size limits, process line-by-line or as a stream, and **close** resources. Inspect `Content-Type`, payload validity, and status before parsing. When receiving bytes/binary data, use byte or stream handlers rather than arbitrarily interpreting them as text.

### 3.1. Timeouts, Redirects, Retries, and Cancellation

- `HttpClient.Builder.connectTimeout(Duration)` limits new connection establishment; `HttpRequest.Builder.timeout(Duration)` limits a single request's duration. Also enforce an **overall deadline** for workflows spanning multiple requests and retries.
- `followRedirects(HttpClient.Redirect.NORMAL)` uses the standard redirect policy, which does not downgrade HTTPS to HTTP; when sending auth headers, restrict which domains redirects are allowed to target.
- Conditional retries: handle transient network errors or 429/503 per API policy, with maximum attempt limits, exponential backoff + jitter, `Retry-After`, idempotency, and time budgets. Do not retry creating `POST` requests without duplicate-processing safeguards.
- On timeout or connection loss, never assume the server did not receive the request. Avoid aggressive retry loops that cause retry storms; use rate limiting and circuit breakers where needed.
- Cancelling a `CompletableFuture` does not replace managing transactions, timeouts, or business state. Always handle exceptions properly and release associated streams/connections.

### 3.2. Async with CompletableFuture

`sendAsync` returns `CompletableFuture<HttpResponse<T>>`, enabling transformations via `thenApply`, chaining via `thenCompose`, consuming results via `thenAccept`, and handling errors via `exceptionally`/`whenComplete`. The snippet below uses the existing `client` and `request`, and requires importing `java.util.concurrent.CompletableFuture`:

~~~java
CompletableFuture<HttpResponse<String>> future =
    client.sendAsync(request,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

future.thenAccept(r -> {
    if (r.statusCode() / 100 == 2) {
        System.out.println("HTTP success: " + r.statusCode());
    } else {
        System.err.println("HTTP error: " + r.statusCode());
    }
}).exceptionally(error -> {
    System.err.println("Call failed: " + error.getMessage());
    return null;
});
~~~

Network errors may be wrapped in `CompletionException`. `get()`/`join()` **still block** the calling thread; calling them immediately after `sendAsync` inside a loop defeats the benefits of async execution. Enforce concurrency limits and backpressure; async does not automatically make code faster if the bottleneck is CPU or an external service. This snippet demonstrates callback composition, not a standalone program (to keep the application alive until completion, manage the future lifecycle according to your runtime context).

## 4. Data Processing in Java 11

### 4.1. Text Data and Streams

Java 11 provides useful String APIs:

- `strip()` removes leading/trailing whitespace per Unicode rules; `isBlank()` detects empty or whitespace-only strings.
- `lines()` produces a stream of lines without line-ending characters.
- `repeat(n)` repeats a string when needed; avoid misusing it to allocate huge strings.
- `Optional.isEmpty()` expresses the absence of a value; `orElseGet(...)` avoids evaluating fallback values unnecessarily.

Pipeline example (assuming `response` contains text and has passed HTTP status checks):

~~~java
List<String> items = response.body().lines()
    .map(String::strip)
    .filter(line -> !line.isBlank())
    .distinct()
    .collect(Collectors.toList());
~~~

Import `java.util.List` and `java.util.stream.Collectors`. In sequential streams, `distinct()` preserves first-seen order; text comparison remains case-sensitive and does not automatically perform Unicode normalization. `Collectors.toList()` does not guarantee the resulting list is mutable; if you need an unmodifiable list, use `Collectors.toUnmodifiableList()`, available in Java 11. **Do not use `Stream.toList()` when targeting JDK 11**, as that API only exists in newer JDKs.

### 4.2. File I/O, Encoding, and Memory Limits

`Files.readString(path, StandardCharsets.UTF_8)` and `Files.writeString(path, content, StandardCharsets.UTF_8)` are available in Java 11 and convenient for small/medium files. For large files, use `Files.lines` and close the stream with `try-with-resources`:

~~~java
try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
    long nonBlank = lines.filter(line -> !line.isBlank()).count();
    System.out.println(nonBlank);
}
~~~

This is an illustrative snippet with `path` of type `Path`; it requires importing `java.nio.file.Files`, `java.nio.charset.StandardCharsets`, and `java.util.stream.Stream`. A file-backed stream holds an open resource, so make sure to close it. Streams can only be traversed once; a terminal operation like `count()` ends the pipeline. Do not use `parallelStream` for I/O or transformations with side effects without measuring and ensuring thread safety.

For business data, build an explicit pipeline: **decode using charset → parse per Content-Type/schema → validate required fields, types, ranges, nulls, lengths → map to DTO/domain → process or persist**. Use `java.time` for dates/times and `BigDecimal` for currency and decimal precision. For identifiers requiring locale-independent lowercasing, consider `toLowerCase(Locale.ROOT)`; do not arbitrarily alter people's names or display content. Distinguish between “empty”, “missing field”, and “invalid value” when business logic requires it.

### 4.3. JSON: The Job of a Dedicated Parser

`HttpClient` does not convert JSON into Java objects automatically, and Java SE 11 has no built-in standard JSON object-mapping API. For JSON APIs, use a maintained parser/serializer library at a **JDK 11-compatible version** (such as Jackson), manage dependencies via Gradle/Maven, and validate schemas/DTOs. Never use regex or `substring` to parse JSON. If payloads can be very large or deeply nested, use a streaming parser and enforce size/depth limits to prevent memory exhaustion.

Three error categories should be tracked separately: **transport** (DNS, TLS, timeout, reset), **HTTP status** (4xx, 5xx), and **data/contract** (malformed JSON, null data, schema mismatch). Each category has different reporting, metrics, and retry rules.

## 5. Application Observability

**Observability** reveals which request failed, where it failed, how long it took, and how users were affected. The three core signals are:

| Signal | Question Answered | How to Implement |
| --- | --- | --- |
| **Logs** | Which specific events occurred? | Logs with timestamp, level, service, operation, request/trace ID, status, error type, duration. |
| **Metrics** | How are error rates, latency, throughput, and utilization changing? | Counters for counts/errors; histograms for latency, sizes, p95/p99 percentiles. |
| **Traces** | Which services/spans did a request traverse? | Propagate context, create spans for HTTP/DB/queues, analyze duration and dependencies. |

**Logging:** `java.util.logging` is built into JDK 11 for demonstration. In production, choose a logging framework or structured logging setup maintained by your organization; include `event`, `service`, `request_id`, `trace_id`, HTTP status, templated route, duration, and exception type. Use INFO for key events, WARN for recoverable anomalies, and ERROR/SEVERE for processing failures. Avoid logging bodies or headers containing secrets, cookies, tokens, PII, or queries with sensitive data; enforce log retention and access controls. Prevent arbitrary input from causing log injection or unbounded log lines.

**Metrics:** track at minimum request counts, success/failure counts by status group, timeouts, throughput, p50/p95/p99 from histograms, and resource saturation. Use labels with **bounded cardinality**, such as method, service, templated route, and status class. Putting request IDs, user IDs, or dynamic URLs into labels creates high cardinality and high cost. Micrometer/OpenTelemetry Metrics are typically integrated via frameworks or dependencies; `HttpClient` does not emit them automatically.

**Distributed tracing:** a runtime-compatible OpenTelemetry SDK/instrumentation creates spans, propagates context, and exports to a backend; W3C Trace Context (specifically the `traceparent` header) connects traces across services. A Request ID helps correlate logs, but does not replace traces/spans. Configure appropriate sampling, avoid collecting attributes containing sensitive data, and comply with data policies.

**Measuring latency:** use `System.nanoTime()` for monotonic elapsed time within the same JVM; never use wall-clock time to measure duration. Analyze latency by operation/status and quantiles rather than relying solely on averages; combine with throughput and error rates to understand real impact.

### 5.1. Built-in JVM Tools in Java 11

**Java Flight Recorder (JFR)** captures runtime events to investigate CPU, allocations, GC, threads, locks, and JVM behavior. Use `jcmd` from the same JDK when you have permission to inspect the target JVM:

~~~bash
jcmd <pid> JFR.start name=app_diag settings=profile duration=60s filename=app.jfr
jcmd <pid> Thread.print
jcmd <pid> GC.heap_info
~~~

Replace `<pid>` with the actual process ID. Open `app.jfr` with a compatible JFR analysis tool; weigh recording duration, profiling overhead, and captured data. Monitor GC using unified JVM logging:

~~~bash
java -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

JFR, thread dumps, and GC logs provide insight into the **JVM**; they do not replace HTTP-level business metrics and traces. For services running in an orchestrator, expose liveness/readiness checks per your framework, and design readiness to reflect traffic-handling capability. Do not let an unstable non-critical dependency repeatedly fail liveness checks and trigger restart loops.

## 6. Complete Runnable Example on Java 11

The program below sets up a **loopback HTTP server solely as a test fixture**, then calls it using Java 11 `HttpClient`, attaches a correlation ID, checks the status, processes text lines, and logs the duration. The example **requires no internet access and no third-party dependencies**. The demo HTTP server from the `jdk.httpserver` module is not a recommendation for production server infrastructure.

Save as **`HttpPipelineDemo.java`**:

~~~java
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
import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.logging.Logger;
import java.util.stream.Collectors;

public class HttpPipelineDemo {
    private static final Logger LOG =
        Logger.getLogger(HttpPipelineDemo.class.getName());

    public static void main(String[] args) throws IOException {
        HttpServer server =
            HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/items", exchange -> {
            byte[] data = "  apple \n\npear\napple\n"
                .getBytes(StandardCharsets.UTF_8);
            String requestId =
                exchange.getRequestHeaders().getFirst("X-Request-ID");
            if (requestId != null) {
                exchange.getResponseHeaders()
                    .set("X-Request-ID", requestId);
            }
            exchange.getResponseHeaders()
                .set("Content-Type", "text/plain; charset=utf-8");
            exchange.sendResponseHeaders(200, data.length);
            try (OutputStream out = exchange.getResponseBody()) {
                out.write(data);
            }
        });
        server.start();

        try {
            URI uri = URI.create("http://127.0.0.1:" +
                server.getAddress().getPort() + "/items");
            HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build();
            HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "text/plain")
                .header("X-Request-ID", "demo-22")
                .GET()
                .build();

            long started = System.nanoTime();
            HttpResponse<String> response = send(client, request);
            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - started);

            if (response.statusCode() / 100 != 2) {
                throw new IOException(
                    "HTTP status " + response.statusCode());
            }
            List<String> items = response.body().lines()
                .map(String::strip)
                .filter(line -> !line.isBlank())
                .distinct()
                .collect(Collectors.toList());

            String requestId = response.headers()
                .firstValue("X-Request-ID").orElse("missing");
            LOG.info(() -> "event=http_client_request request_id=" +
                requestId + " status=" + response.statusCode() +
                " duration_ms=" + elapsedMs);

            System.out.println("status=" + response.statusCode());
            System.out.println("request_id=" + requestId);
            System.out.println("items=" + items);
            System.out.println("count=" + items.size());
        } finally {
            server.stop(0);
        }
    }

    private static HttpResponse<String> send(
            HttpClient client, HttpRequest request) throws IOException {
        try {
            return client.send(request,
                HttpResponse.BodyHandlers.ofString(
                    StandardCharsets.UTF_8));
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IOException("HTTP request interrupted", e);
        }
    }
}
~~~

Run with JDK 11 (explicitly enabling the `jdk.httpserver` module):

~~~bash
javac --add-modules jdk.httpserver -encoding UTF-8 HttpPipelineDemo.java
java --add-modules jdk.httpserver HttpPipelineDemo
~~~

**Exact stdout**; logs from `java.util.logging` go separately to stderr with run-dependent timestamps and durations:

~~~text
status=200
request_id=demo-22
items=[apple, pear]
count=2
~~~

Explanation: the server listens on `127.0.0.1` on an ephemeral port and returns a UTF-8 body; the client sends `X-Request-ID` and the server echoes it; `send` restores the interrupt flag upon interruption; status is checked before processing data; `lines()`, `strip()`, `isBlank()`, and `distinct()` remove blank and duplicate lines; `System.nanoTime()` provides duration; `finally` stops the server even when errors occur. In production, use a real HTTPS endpoint, parser/DTOs, body size limits, authentication, conditional retries, metrics/tracing, and error-branch tests.

## 7. Error Handling and Operational Safety

| Situation | Appropriate Action |
| --- | --- |
| 2xx and valid body | Parse, transform, record success + duration. |
| 2xx but invalid schema or oversized body | Report data/contract error, enforce memory limits; do not report business success. |
| 400/401/403/404 | Return appropriate error details, fix input/permissions; typically do not auto-retry. |
| 409 | Analyze state conflict and apply defined business resolution. |
| 429/503 | Consider backoff, `Retry-After`, retry limits, and idempotency. |
| IOException, timeout, interruption | Log error type and context, respect deadlines and interrupt flag, do not guess server state. |
| JSON/schema error | Stop processing or route failed records safely while protecting sensitive data. |

**Common mistakes to avoid:**

- Assuming 404/500 will throw an exception automatically; skipping status checks or body validation.
- Creating a new client per request; omitting timeouts; forgetting an overall deadline.
- Retrying all errors and repeating `POST` calls, causing duplicate writes, or ignoring `Retry-After`.
- Calling `sendAsync` and immediately calling `join()` in a loop.
- Using `BodyHandlers.ofString` to read unbounded payloads or forgetting to close streams.
- Logging tokens, cookies, personal data, or full URLs containing sensitive query parameters.
- Using request IDs/user IDs as metric labels; monitoring only average latency while ignoring p95/p99.
- Assuming JFR/GC logs can replace HTTP-level metrics and traces.

## 8. Checklist and Self-Practice

When completing an API-calling feature, verify: **HTTPS and safe URIs; appropriate HTTP method; timeouts and overall deadline; conditional redirects/retries; status and Content-Type checks; UTF-8; parser + schema validation; body size limits; resource cleanup; correlated logs; error and latency counters/histograms; trace context; secret protection; tests for 4xx, 5xx, timeouts, and invalid data**.

Self-practice: (1) change the fixture from 200 to 503 and trace the error-handling path; (2) add blank/duplicate lines to the body and predict `items`; (3) replace `send` with `sendAsync` and design a waiting boundary without blocking worker threads; (4) sketch counters and a latency histogram using only low-cardinality labels; (5) describe how you would use logs, metrics, traces, and JFR when HTTP p99 spikes suddenly.

**Learning outcome:** accurately understand Java 11 `java.net.http`, know how to process data with validation and resource limits, and design observability that helps diagnose errors, latency, and application behavior in modern environments.