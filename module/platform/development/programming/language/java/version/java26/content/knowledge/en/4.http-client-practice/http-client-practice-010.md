# Comparing Latency, Throughput, and Disconnection Behavior

## 1. Objectives and Scope

This hands-on guide builds a repeatable benchmark for `java.net.http.HttpClient` on JDK 26 or later, focusing on three questions:

1. How long does a single request take from sending until the response is completely read?
2. As concurrency increases, how many requests per second does the client complete and how does tail latency change?
3. How does the client behave when the server is slow, a connection is dropped, a timeout occurs, or the server returns HTTP error codes?

HTTP/3 was added to the JDK's built-in HttpClient in Java 26 via JEP 517. In JDK 27, the HTTP/3 API remains an official API. This guide uses stable APIs: `HttpClient`, `HttpRequest`, `HttpResponse`, `CompletableFuture`, and `HttpOption.H3_DISCOVERY`. No preview flags or incubator modules are needed.

Run all measurements against a test endpoint that you control. Never use benchmarks to generate heavy load against external or production services without approved load limits.

## 2. Factors to Distinguish Before Measuring

### 2.1. Latency, Throughput, and Tail Latency

| Metric | Meaning | How to Read |
|---|---|---|
| Latency | Duration of one request from start until the response body is received and processed per the `BodyHandler` used. | Measured in ms. |
| p50 | 50% of requests finish at or below this value. | Represents typical performance. |
| p95 | 95% of requests finish at or below this value. | Highlights the slower request group. |
| p99 | 99% of requests finish at or below this value. | Critical for tail latency experience. |
| Throughput | Number of requests completed per unit time. | Requests/second (req/s). |
| Goodput | Useful payload data transferred per unit time. | Bytes/s or MiB/s; requires knowing the body size. |
| Error rate | Fraction of requests failing to produce a successful business outcome. | Separate HTTP errors from transport failures. |

An average duration alone is insufficient. For example, two configurations may both reach 500 req/s, yet configuration A has a p99 of 120 ms while configuration B has a p99 of 2,000 ms. Configuration B can cause user-facing timeouts even though aggregate throughput looks good.

Distinguish outcome categories:

- **HTTP response:** the server returned a response. Codes 404, 429, or 503 are still valid responses at the HTTP layer; they do not automatically become `HttpClient` exceptions.
- **Transport failure:** no response was received due to DNS, connection, TLS, reset, timeout, protocol error, or network fault.
- **Application failure:** the response succeeded at the HTTP layer, but the payload or business result failed validation.

### 2.2. HTTP/1.1, HTTP/2, and HTTP/3 Have Different Characteristics

| Protocol | Characteristics Affecting Measurements | What to Verify |
|---|---|---|
| HTTP/1.1 | Keep-alive connections can be reused; parallelism typically requires multiple TCP connections. | Connection count, handshake time, and reuse effectiveness. |
| HTTP/2 | Multiple streams can share one TCP connection; reduces connection setups under many requests. TCP packet loss can affect transfer across the entire connection. | Whether ALPN/upgrade succeeded, stream limits, and TCP health. |
| HTTP/3 | Multiple streams run over QUIC/UDP; packet loss is handled per stream at the QUIC layer. TLS 1.3 is integrated into the QUIC handshake. | Server QUIC support, network UDP allowance, actual protocol, and connection setup time. |

There is no universal rule that HTTP/3 is always faster than HTTP/2 or HTTP/1.1. LAN vs. WAN, RTT, packet loss, response size, concurrency level, server capacity, and whether connections are warmed up can all alter the outcome.

### 2.3. Reusing HttpClient Is a Crucial Prerequisite

An `HttpClient` generally manages its own connection pool and reuses connections when appropriate. Pools are generally not shared across instances. If you create a new client for every request, you usually forfeit connection reuse and your measurement reflects connection setup overhead rather than steady-state behavior.

Therefore:

- Create one client per protocol configuration.
- Reuse that client across many requests and threads.
- Never create a new client inside the request-sending loop.
- Measure the first request separately from steady-state after warm-up.

## 3. Designing a Fair Benchmark

Pick an HTTPS test endpoint capable of serving the same content over the protocols being compared. For HTTP/3, the server must accept QUIC on the URI's exact host and port when using strict test mode.

Keep these factors identical across measurement runs:

- Same client machine, server, DNS, network route, and proxy policy.
- Same URI, method, headers, authentication, and request/response sizes.
- Same timeout, redirect, and body-handling policies.
- Same request count, concurrency, and warm-up duration.
- Do not run other benchmarks concurrently on the same machine or server.
- Run multiple rounds and alternate protocol order to reduce background load bias.

Separate two types of measurements:

**Cold/first-request:** create a new client and measure the first request. The result includes DNS lookup if uncached, connection setup, TLS/QUIC handshake, protocol negotiation, and server processing time.

**Warm/steady-state:** keep the same client, run a warm-up pass, then measure a batch of requests at fixed concurrency. This better reflects per-request cost when connections can be reused.

Do not mix both measurement types into the same percentile distribution. The first request can be substantially slower because no reusable connection exists yet.

### 3.1. Choosing the Protocol Version and Verifying the Actual Version

`HttpClient.Builder.version(...)` and `HttpRequest.Builder.version(...)` set the preferred version. They are not proof that the response actually used that version. Always check `HttpResponse.version()`.

For HTTP/3, the JDK does not choose HTTP/3 by default. When measuring pure HTTP/3, use `HTTP_3_URI_ONLY` to attempt QUIC only at the URI's authority. This avoids Alternative Services and fails if the server is not listening for HTTP/3 at that exact host and port. With `ANY`, the JDK may race both QUIC and TLS/TCP and use whichever connects first; the response could be HTTP/1.1, HTTP/2, or HTTP/3.

The JDK's built-in HttpClient implementation does not use HTTP/3 when a proxy is selected for the URI. If you need a direct HTTP/3 comparison, test over an authorized direct network path and document that route. Do not compare an HTTP/1.1 run through a proxy against a direct HTTP/3 run and attribute the difference solely to the protocol.

## 4. Minimal Benchmark Code

The following example runs on JDK 26/27. The program:

- Accepts an HTTPS URI, request count, and concurrency from the command line.
- Creates one HttpClient per protocol and reuses it.
- Measures the first request separately, then warms up.
- Bounds in-flight requests using a Semaphore.
- Collects response latencies, HTTP status codes, transport errors, and actual protocol versions.
- Computes p50/p95/p99 and throughput.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpOption;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.Semaphore;
import java.util.concurrent.atomic.LongAdder;

public class HttpClientBenchmark {
    private static HttpRequest request(
            URI uri, HttpClient.Version preferredVersion) {

        var builder = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(10))
                .GET();

        if (preferredVersion == HttpClient.Version.HTTP_3) {
            builder.setOption(
                    HttpOption.H3_DISCOVERY,
                    HttpOption.Http3DiscoveryMode.HTTP_3_URI_ONLY
            );
        }

        return builder.build();
    }

    private static Throwable unwrap(Throwable error) {
        Throwable cause = error;
        while (cause instanceof java.util.concurrent.CompletionException
                && cause.getCause() != null) {
            cause = cause.getCause();
        }
        return cause;
    }

    private static double percentileMs(long[] sorted, double percentile) {
        if (sorted.length == 0) {
            return Double.NaN;
        }

        int index = (int) Math.ceil(percentile * sorted.length) - 1;
        index = Math.max(0, Math.min(index, sorted.length - 1));
        return sorted[index] / 1_000_000.0;
    }

    private static void measure(
            HttpClient client,
            URI uri,
            int requestCount,
            int concurrency) throws InterruptedException {

        if (requestCount <= 0 || concurrency <= 0) {
            throw new IllegalArgumentException(
                    "requestCount and concurrency must be positive"
            );
        }

        var slots = new Semaphore(concurrency);
        var responseLatencies = new ConcurrentLinkedQueue<Long>();
        var actualVersions =
                new ConcurrentHashMap<HttpClient.Version, LongAdder>();
        var failureTypes = new ConcurrentHashMap<String, LongAdder>();

        var successful = new LongAdder();
        var non2xx = new LongAdder();
        var transportFailures = new LongAdder();

        List<CompletableFuture<Void>> tasks =
                new ArrayList<>(requestCount);

        long wallStart = System.nanoTime();

        for (int i = 0; i < requestCount; i++) {
            slots.acquire();

            long requestStart = System.nanoTime();
            HttpRequest request = request(uri, client.version());

            CompletableFuture<Void> task = client
                    .sendAsync(request, HttpResponse.BodyHandlers.discarding())
                    .handle((response, error) -> {
                        try {
                            if (error != null) {
                                transportFailures.increment();
                                Throwable cause = unwrap(error);
                                String type = cause.getClass().getSimpleName();
                                failureTypes.computeIfAbsent(
                                        type, ignored -> new LongAdder()
                                ).increment();
                            } else {
                                responseLatencies.add(
                                        System.nanoTime() - requestStart
                                );

                                actualVersions.computeIfAbsent(
                                        response.version(),
                                        ignored -> new LongAdder()
                                ).increment();

                                int status = response.statusCode();
                                if (status >= 200 && status < 300) {
                                    successful.increment();
                                } else {
                                    non2xx.increment();
                                }
                            }
                        } finally {
                            slots.release();
                        }
                        return null;
                    });

            tasks.add(task);
        }

        CompletableFuture.allOf(
                tasks.toArray(CompletableFuture[]::new)
        ).join();

        double elapsedSeconds =
                (System.nanoTime() - wallStart) / 1_000_000_000.0;

        long[] sorted = responseLatencies.stream()
                .mapToLong(Long::longValue)
                .sorted()
                .toArray();

        Map<HttpClient.Version, Long> protocolCounts =
                new EnumMap<>(HttpClient.Version.class);
        actualVersions.forEach(
                (version, count) -> protocolCounts.put(version, count.sum())
        );

        long responseCount = successful.sum() + non2xx.sum();

        System.out.printf(
                Locale.ROOT,
                "%npreferred=%s attempts=%d responses=%d 2xx=%d "
                + "non2xx=%d transportFailures=%d%n"
                + "attempts/s=%.1f successful/s=%.1f "
                + "p50=%.2fms p95=%.2fms p99=%.2fms%n"
                + "actualProtocols=%s failureTypes=%s%n",
                client.version(),
                requestCount,
                responseCount,
                successful.sum(),
                non2xx.sum(),
                transportFailures.sum(),
                requestCount / elapsedSeconds,
                successful.sum() / elapsedSeconds,
                percentileMs(sorted, 0.50),
                percentileMs(sorted, 0.95),
                percentileMs(sorted, 0.99),
                protocolCounts,
                failureTypes.entrySet().stream().collect(
                        java.util.stream.Collectors.toMap(
                                Map.Entry::getKey,
                                entry -> entry.getValue().sum()
                        )
                )
        );
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            throw new IllegalArgumentException(
                    "Usage: java HttpClientBenchmark "
                    + "<https-uri> [requests] [concurrency]"
            );
        }

        URI uri = URI.create(args[0]);
        int requestCount = args.length > 1
                ? Integer.parseInt(args[1]) : 1000;
        int concurrency = args.length > 2
                ? Integer.parseInt(args[2]) : 32;

        for (HttpClient.Version version : List.of(
                HttpClient.Version.HTTP_1_1,
                HttpClient.Version.HTTP_2,
                HttpClient.Version.HTTP_3)) {

            try (HttpClient client = HttpClient.newBuilder()
                    .version(version)
                    .connectTimeout(Duration.ofSeconds(3))
                    // Direct route for a controlled HTTP/3 test.
                    // Remove this only when testing the configured proxy path.
                    .proxy(HttpClient.Builder.NO_PROXY)
                    .build()) {

                long firstStart = System.nanoTime();
                HttpResponse<Void> first = client.send(
                        request(uri, version),
                        HttpResponse.BodyHandlers.discarding()
                );
                double firstMs =
                        (System.nanoTime() - firstStart) / 1_000_000.0;

                System.out.printf(
                        Locale.ROOT,
                        "%nfirst preferred=%s actual=%s status=%d time=%.2fms%n",
                        version, first.version(), first.statusCode(), firstMs
                );

                // Warm-up: the same client and connection pool are reused.
                for (int i = 0; i < 30; i++) {
                    client.send(
                            request(uri, version),
                            HttpResponse.BodyHandlers.discarding()
                    );
                }

                measure(client, uri, requestCount, concurrency);
            } catch (InterruptedException error) {
                Thread.currentThread().interrupt();
                throw error;
            } catch (Exception error) {
                System.err.printf(
                        "%npreferred=%s unavailable: %s: %s%n",
                        version,
                        error.getClass().getSimpleName(),
                        error.getMessage()
                );
            }
        }
    }
}
```

Compile and run:

```text
javac HttpClientBenchmark.java
java HttpClientBenchmark https://your-controlled-origin.example/benchmark 1000 32
```

The program uses `NO_PROXY` to establish a controllable direct measurement. Run it this way only when network policy allows direct access. If you need to measure through a proxy, remove this setting and note that HTTP/3 runs in the JDK HttpClient cannot be used over a proxy.

### 4.1. Reading Benchmark Output

Suppose the output looks like:

```text
preferred=HTTP_2 attempts=1000 responses=998 2xx=990 non2xx=8 transportFailures=2
attempts/s=420.0 successful/s=415.8 p50=42.10ms p95=95.40ms p99=180.20ms
actualProtocols={HTTP_2=998} failureTypes={HttpTimeoutException=2}
```

This is only an illustrative example of how to read the output, not a reference benchmark result.

- `preferred` is the requested protocol.
- `actualProtocols` shows which protocol actually carried the responses.
- `attempts/s` includes requests that encountered transport failures.
- `successful/s` counts only 2xx responses.
- p50/p95/p99 are computed across received responses, including non-2xx HTTP codes; failures without a response are counted separately.
- `non2xx` represents HTTP responses outside 200–299. Inspect exact status codes in server observability if you need to distinguish 3xx, 4xx, and 5xx.

If `preferred=HTTP_3` yet `actualProtocols` contains HTTP/2 or HTTP/1.1, re-check request construction and discovery mode. The sample code uses `HTTP_3_URI_ONLY`, so it normally fails rather than falling back when HTTP/3 cannot be established. If you switch to `ANY`, responses may use another protocol and must be reported accurately per `response.version()`.

## 5. Interpreting Latency and Throughput Properly

### 5.1. Measuring the First Request Separately

The first request may include:

- DNS resolution.
- TCP or QUIC setup.
- TLS handshake or QUIC/TLS handshake.
- ALPN and HTTP version negotiation.
- Server-side request processing.
- Full response body transfer according to the BodyHandler.

The code uses `System.nanoTime()` to measure elapsed intervals. It is the appropriate monotonic clock for elapsed time; do not use `System.currentTimeMillis()` to benchmark short latencies.

### 5.2. Measuring Steady State

After warm-up, connections can be reused. This removes most connection setup overhead from subsequent requests. With HTTP/2 and HTTP/3, multiple requests can run concurrently across streams on one connection. With HTTP/1.1, the client generally needs more connections to achieve the same concurrency.

Do not simply raise concurrency until throughput peaks. Once concurrency exceeds server or client capacity, queues grow and p95/p99 usually degrade. Run a sweep of concurrencies—such as 1, 4, 8, 16, 32, 64—and find the balance between throughput, tail latency, and error rate.

### 5.3. Measuring Large Payloads

The benchmark code uses `BodyHandlers.discarding()` to avoid retaining response bodies in memory. That fits when measuring request completion time for a fixed response. To measure data goodput, you must know the exact bytes transferred and use a payload of known size.

For large bodies:

- `BodyHandlers.ofByteArray()` holds the entire body in a byte array; unsuitable for very large payloads under bounded memory.
- `BodyHandlers.ofFile(path)` writes the body to a file.
- `BodyHandlers.ofInputStream()` allows streaming reads; close the stream with try-with-resources.
- Custom BodyPublisher/BodySubscriber implementations allow data flow control and backpressure.

Do not abandon response streams. When using a streaming handler, drain to completion, close, or cancel the stream/subscription. Otherwise, the request may remain unfinished and connection/client resources may not be released promptly.

## 6. Practicing Disconnection and Fault Testing

Set up a staging endpoint or mock server controlled by the test team. Prepare the following behaviors and run each scenario under HTTP/1.1, HTTP/2, and HTTP/3 if supported by the endpoint:

| Scenario | Server/Network Behavior | Client-Side Observation |
|---|---|---|
| Normal response | Returns 200 with a fixed payload. | Latency, throughput, actual protocol. |
| Slow before headers | Delays longer than request timeout before sending headers. | `HttpTimeoutException` or corresponding timeout error. |
| Slow during body | Sends headers early, then streams the body in chunks with pauses. | Body completion time and JDK request timeout behavior. |
| Returns 503 | Server sends HTTP 503 normally. | Receives HttpResponse; 503 is not treated as an IOException. |
| TCP drop after receiving request | Server closes/resets the connection before sending a response. | IOException or implementation-level connection retry; business outcome may be ambiguous. |
| UDP blocked | Staging firewall blocks UDP to the QUIC endpoint. | Strict HTTP/3 may time out or fail to connect; HTTP/1.1 and HTTP/2 over TCP can still work. |
| Unresolvable DNS | Use a nonexistent staging hostname or controlled test DNS. | UnknownHostException or name resolution error in the cause chain. |
| Connect timeout | Use an unresponsive test address or firewall dropping SYN packets. | HttpConnectTimeoutException if connection setup timeout expires. |

Do not assume every network failure produces the exact same exception. The outcome depends on failure timing, protocol, internal retries, proxies, timeouts, and whether the server already received or processed the request.

### 6.1. Distinguishing Connect Timeout and Request Timeout

The two timeouts address different phases:

| Setting | Scope | On Expiration |
|---|---|---|
| `HttpClient.Builder.connectTimeout(Duration)` | Time to establish a new connection; JDK implementation includes TLS handshake. | `HttpConnectTimeoutException`. Has no effect when reusing an existing connection. |
| `HttpRequest.Builder.timeout(Duration)` | Request execution time. In the JDK implementation, the timer stops when the response body subscriber completes. | `HttpTimeoutException`. |

Example configuring both:

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://staging.example.com/slow"))
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();
```

`connectTimeout` does not replace request timeout. A reused connection may require no new setup, yet the request can still hang while the server processes or transmits the response. If no request timeout is set, the default limit acts effectively as an infinite wait.

### 6.2. Handling Errors with send and sendAsync

With `send`, the synchronous call can throw `IOException` or `InterruptedException`. `HttpTimeoutException` and `HttpConnectTimeoutException` belong to the `IOException` hierarchy.

```java
try {
    HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
    );

    if (response.statusCode() >= 200
            && response.statusCode() < 300) {
        System.out.println(response.body());
    } else {
        System.err.println("HTTP status: " + response.statusCode());
    }
} catch (java.net.http.HttpConnectTimeoutException e) {
    System.err.println("Connection setup timed out: " + e.getMessage());
} catch (java.net.http.HttpTimeoutException e) {
    System.err.println("Request timed out: " + e.getMessage());
} catch (java.io.IOException e) {
    System.err.println("Transport error: " + e.getMessage());
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw e;
}
```

With `sendAsync`, errors typically surface as exceptional completions of `CompletableFuture`. Unwrap the cause chain to classify the root cause:

```java
client.sendAsync(request, HttpResponse.BodyHandlers.ofString())
        .whenComplete((response, error) -> {
            if (error != null) {
                Throwable cause = error;
                while (cause.getCause() != null
                        && (cause instanceof java.util.concurrent.CompletionException
                            || cause instanceof java.util.concurrent.ExecutionException)) {
                    cause = cause.getCause();
                }

                if (cause instanceof java.net.http.HttpConnectTimeoutException) {
                    System.err.println("Connect timeout");
                } else if (cause instanceof java.net.http.HttpTimeoutException) {
                    System.err.println("Request timeout");
                } else if (cause instanceof java.io.IOException) {
                    System.err.println("I/O failure: " + cause);
                } else {
                    System.err.println("Unexpected failure: " + cause);
                }
                return;
            }

            if (response.statusCode() >= 200
                    && response.statusCode() < 300) {
                System.out.println("OK via " + response.version());
            } else {
                System.err.println("HTTP error: " + response.statusCode());
            }
        });
```

Do not log only `error.getMessage()`. Log the exception type, cause, host, method, actual protocol if a response exists, configured timeouts, and correlation ID. Never log access tokens, cookies, or sensitive payloads.

## 7. Retries, Interruption, and Cancellation

### 7.1. Do Not Retry Every Error Identically

Retrying is a business decision. A connection dropped after the client sent a POST can leave the client unsure whether the server processed the data. Resending the POST could execute the transaction twice.

| Case | Handling Strategy |
|---|---|
| DNS or connect failure before the request is sent | May retry with bounds after checking the cause and deadline. |
| Timeout after sending the request | Outcome may be unknown; retry only if the operation is safe or uses an idempotency key. |
| HTTP 429 | Honor `Retry-After` if present, cap attempt count and total wait time. |
| HTTP 500, 502, 503, 504 | May be transient; base retry decisions on method, business logic, and server policy. |
| HTTP 400, 401, 403, 404, or validation errors | Usually require fixing the request or permissions; do not retry blindly. |
| TLS certificate/hostname failure | Fix trust store or certificate configuration; do not retry continuously. |

When implementing application-level retries:

- Retry only idempotent operations or operations protected on the server by an idempotency key.
- Use exponential backoff with jitter; enforce maximum attempts and an overall deadline.
- Do not hold requests in an unbounded queue.
- Honor the server's `Retry-After` header.
- Record the attempt number, retry reason, and final outcome.

### 7.2. JDK Internal Retries Do Not Replace Application Policy

The JDK's `java.net.http` module lists several system properties for its built-in implementation, including `jdk.httpclient.disableRetryConnect` (controlling connection retries, defaulting to `false`) and `jdk.httpclient.enableAllMethodRetry` (defaulting to `false`, controlling automatic retries of non-idempotent methods).

These are JDK implementation properties, not a portable retry API that all HttpClient implementations must support. Do not rely on internal retries to ensure a business command executes only once. Likewise, do not toggle these properties as a blanket workaround without testing the specific JDK version, HTTP method, and server behavior.

### 7.3. Cancellation Does Not Guarantee the Server Stops Processing

With `send`, when the thread is interrupted, the default implementation attempts to cancel the HTTP exchange and throws `InterruptedException`. With `sendAsync`, the application can cancel the future. However, cancellation is best-effort: the request may already have been sent and the server may already have begun processing it. Do not treat cancellation as proof that the transaction was rolled back.

When canceling a request, record the business state as indeterminate if no confirmation was received from the server. For write operations, use idempotency keys or status lookup APIs to verify state before resending.

## 8. Observing and Diagnosing HttpClient

### 8.1. Recording Protocol and Timing at the Application Layer

Each call should log at minimum:

- Normalized endpoint or route name, omitting queries containing secrets.
- HTTP method and status code.
- `response.version()` when a response is received.
- Request duration, timeout, retry count, and concurrency.
- Request/response byte counts if the application can measure them accurately.
- Exception type and cause on failure.

Use `System.nanoTime()` for in-process duration measurements. Use tracing/metrics to correlate client timing with server processing time; discrepancies may lie in DNS, connection setup, proxies, network transit, queuing, or body reading.

### 8.2. Enabling Targeted Diagnostic Logging

The JDK implementation exposes the `jdk.httpclient.HttpClient` logger through the Platform Logging API. You can enable logging in test environments via a system property:

```text
-Djdk.httpclient.HttpClient.log=errors,requests,ssl,trace,channel
```

When diagnosing HTTP/3/QUIC, JDK 27 additionally lists the `http3` and `quic` log categories. For example:

```text
-Djdk.httpclient.HttpClient.log=errors,requests,http3,quic:control:retransmit
```

Low-level logging can be very verbose and may include request details or headers depending on options chosen. Enable it temporarily in test environments only; review for sensitive data before saving or sharing logs.

### 8.3. Checking Keep-Alive

JDK 27 provides system properties for how long idle connections remain in the pool:

- `jdk.httpclient.keepalive.timeout`: defaults to 30 seconds, applying to HTTP/1.1, HTTP/2, and HTTP/3.
- `jdk.httpclient.keepalive.timeout.h2`: dedicated duration for HTTP/2; if unset or negative, falls back to the general value.
- `jdk.httpclient.keepalive.timeout.h3`: dedicated duration for HTTP/3; if unset or negative, falls back to the HTTP/2 value.

These are JDK implementation settings. Changing keep-alive affects handshake frequency, idle connection counts, and server load. Measure against realistic traffic patterns before tuning. Do not set timeout to 0 assuming it means infinite retention; in the JDK, a value of 0 causes connections to close as soon as they become idle.

## 9. Hands-On Exercise

Using the same staging endpoint, perform the following steps in order:

1. Run HTTP/1.1, HTTP/2, and strict HTTP/3 with 1,000 requests at concurrency 1.
2. Repeat with concurrencies 8, 32, and 64.
3. Run each configuration at least five times, recording p50, p95, p99, successful req/s, non-2xx, transport failures, and actual protocol.
4. Compare the first request against steady-state after warm-up.
5. Re-run with small and large response bodies. For large bodies, compare streaming to file against reading entirely into memory.
6. Create an endpoint slow before headers and an endpoint streaming the body slowly; verify request timeout behavior.
7. Drop the connection while a request is in flight; record the exception and verify whether the server received the request.
8. Return HTTP 503 and HTTP 429; verify the client receives the response and applies the proper retry policy.
9. Block UDP in staging and run strict HTTP/3; record the error and confirm HTTP/1.1 and HTTP/2 over TCP continue working.
10. Test cancellation while a request is processing; inspect server-side data state to demonstrate cancellation does not automatically roll back business operations.

Create a results table:

| Requested Protocol | Actual Protocol | Concurrency | p50 (ms) | p95 (ms) | p99 (ms) | 2xx/s | Non-2xx | Transport Failures |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| HTTP/1.1 | | 1 | | | | | | |
| HTTP/2 | | 1 | | | | | | |
| HTTP/3 | | 1 | | | | | | |
| HTTP/1.1 | | 32 | | | | | | |
| HTTP/2 | | 32 | | | | | | |
| HTTP/3 | | 32 | | | | | | |

After measuring, answer:

- Which protocol had the lowest p50 latency? Which had the most stable p99?
- As concurrency increased, up to what point did throughput scale before tail latency or error rate spiked?
- How did the first request differ from steady-state? Did the difference come from handshakes or server/JIT warm-up?
- When UDP was blocked, how did strict HTTP/3 fail? Did HTTP/2 and HTTP/1.1 continue working?
- When the server returned 503, did the client receive a response or an exception? Why is it important to distinguish the two?
- When a request timed out after sending a POST, is there enough information to safely resend it? Does the server support idempotency keys?
- How did response body size and body-handling strategy affect latency, memory, and goodput?

## 10. Conclusions When Choosing a Configuration

Select the protocol based on metrics from your deployment environment. HTTP/2 is often beneficial when many requests can share a TCP connection; HTTP/3 may improve behavior on lossy or high-RTT networks thanks to QUIC, provided UDP and server support are verified. HTTP/1.1 can still be the right choice for endpoints, proxies, or infrastructure that do not support newer protocols.

With the JDK HttpClient, reuse clients, set connect and request timeouts according to your time budget, consume or close response bodies, log the actual negotiated protocol, and design retries around business idempotency. Do not choose a protocol based on a single benchmark number or a single run.

## Official References

- [JEP 517: HTTP/3 for the HTTP Client API](https://openjdk.org/jeps/517)
- [HttpClient — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.html)
- [HttpClient.Builder — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.Builder.html)
- [HttpRequest.Builder — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html)
- [HttpResponse.BodyHandlers — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html)
- [HttpOption.Http3DiscoveryMode — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpOption.Http3DiscoveryMode.html)
- [java.net.http module summary and system properties — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/module-summary.html)
- [HttpTimeoutException — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpTimeoutException.html)
- [HttpConnectTimeoutException — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpConnectTimeoutException.html)
