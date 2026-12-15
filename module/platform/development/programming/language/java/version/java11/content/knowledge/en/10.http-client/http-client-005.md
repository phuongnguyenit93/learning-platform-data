# Sharing Connection Resources Across Multiple Requests with Java HTTP Client (Java 11+)

## Objectives

When an application repeatedly sends HTTP requests to an API, what matters is not only calling `send()` or `sendAsync()`, but also **managing the `HttpClient` lifecycle to give connection resources the chance to be reused**. Creating a new `HttpClient` for each request often increases connection setup, TLS, and memory costs, whereas a shared client can manage a connection pool, executor, and related settings.

Since Java 11, `java.net.http.HttpClient` is the standard API and remains supported today. This lesson focuses directly on how to **share `HttpClient` across multiple requests**, understand HTTP/1.1 and HTTP/2, use synchronous/asynchronous sending, release response bodies, and choose safe sharing boundaries.

After this lesson, you will know how to:

- Distinguish **an `HttpClient` object**, **an `HttpRequest`**, and **an actual TCP/TLS connection**.
- Reuse an immutable client for multiple synchronous and asynchronous requests.
- Understand **connection pooling** and **HTTP/2 multiplexing** as capabilities, not a promise that every request will use the exact same socket.
- Avoid leaving streaming response bodies open, creating a client per call, or sharing security state across wrong scopes.
- Distinguish lifecycle management in **Java 11** from the `close/shutdown` APIs added in **Java 21+**.

## 1. Three Layers Often Confused

### `HttpRequest` — describes **one** request

`HttpRequest` holds the URL/URI, method, headers, timeout, and request body publisher. You can create a separate request for each call:

```java
HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/items"))
        .timeout(Duration.ofSeconds(10))
        .GET()
        .build();
```

This is an **illustrative snippet**; it requires importing `java.net.URI`, `java.net.http.HttpRequest`, and `java.time.Duration`. The example URI is not called in the runnable program later on.

After `build()`, the request is an immutable object. **A new request does not mean you must create a new HTTP client**.

### `HttpClient` — shared configuration and resources

`HttpClient` is created via `HttpClient.newHttpClient()` or `HttpClient.newBuilder().build()`. Once built, the client object is **configuration-immutable** and can be used to send many requests:

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .build();
```

It can manage a connection pool, TLS settings, HTTP version preference, proxy, authenticator, cookie handler, and executor per its configuration. According to the JDK documentation, **a client typically has its own connection pool**, and pools across **different clients are generally not shared**. There is no standard API to force two independent `HttpClient` objects to share a single TCP connection.

### Connection — the actual underlying connection

An HTTP client may have **zero, one, or many** TCP/TLS connections at different points in time. The server, proxy, idle time, protocol, network errors, and concurrent request count can all cause it to open or close connections.

**There is no fixed 1-to-1 relationship** between a client and a connection:

```text
One shared HttpClient
  ├── HttpRequest A ──┐
  ├── HttpRequest B ──┼── Pool / connection management
  ├── HttpRequest C ──┤      ├── TCP/TLS connection 1
  └── HttpRequest D ──┘      └── TCP/TLS connection 2 (if needed)
```

The diagram only illustrates the architecture. Whether a given request reuses a connection is decided by the implementation and actual conditions, and should not be inferred merely from the diagram or from holding the same `client` variable.

## 2. Design Rule: Create the Client per Application / Configuration-Group Lifecycle

**It is a resource-design mistake** when every request triggers creating a new client:

```java
// Anti-pattern illustration, not a standalone program.
HttpResponse<String> fetch(URI uri) throws Exception {
    HttpClient client = HttpClient.newHttpClient();
    HttpRequest request = HttpRequest.newBuilder(uri).GET().build();
    return client.send(request, HttpResponse.BodyHandlers.ofString());
}
```

If the method is called thousands of times, the application may create thousands of clients with separate pools and resources. The JVM reclaiming the object does not mean connections are reused across clients.

**You should create a client once for each appropriate configuration/policy group**, and send many requests through that client:

```java
// Service structure illustration; requires corresponding imports.
final class ApiGateway {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

    HttpResponse<String> get(URI uri)
            throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();
        return client.send(
                request,
                HttpResponse.BodyHandlers.ofString());
    }
}
```

This snippet is **not a standalone file**; it uses `java.net.http.HttpClient`/`HttpRequest`/`HttpResponse`, `java.net.URI`, `java.time.Duration`, and `java.io.IOException`. One `ApiGateway` instance can live alongside a service. Built `HttpClient` and `HttpRequest` objects are immutable and suitable for use from multiple threads per the API contract; **do not share a single mutable `HttpRequest.Builder` across threads**.

### When Should You Use Multiple Clients?

Sharing does not always mean "strictly one client for the entire system." Different clients may be needed when:

- Groups of requests use different **proxies** or TLS/trust configurations.
- Tenants must be **isolated in cookies, authentication, or network policies**.
- One group needs a different executor, redirect policy, or client configuration from another.
- Component lifecycles differ, such as a connector that is stopped independently.

Choose boundaries based on **configuration and isolation**, not creating a new client simply because the URI or headers differ. Do not share a `CookieManager` or a credential-bearing `Authenticator` across tenants that must not see each other's state.

## 3. Complete Offline Try-It-Yourself: One Client, Three Requests

The program below starts a **loopback** HTTP server on `127.0.0.1` with a random port (0). It sends one synchronous request and two asynchronous requests **through the exact same `HttpClient client` variable**. The server is created by the program itself, so it does not depend on external APIs, public DNS, or secrets.

**File: `SharedHttpClientDemo.java`** — Java 11+ compatible

```java
import com.sun.net.httpserver.HttpServer;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

public class SharedHttpClientDemo {
    private static HttpRequest request(int port, String path) {
        URI uri = URI.create("http://127.0.0.1:" + port + "/" + path);
        return HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/", exchange -> {
            String path = exchange.getRequestURI().getPath().substring(1);
            byte[] body = ("reply:" + path)
                    .getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set(
                    "Content-Type", "text/plain; charset=utf-8");
            exchange.sendResponseHeaders(200, body.length);
            try (OutputStream out = exchange.getResponseBody()) {
                out.write(body);
            }
        });
        server.start();

        try {
            int port = server.getAddress().getPort();

            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(3))
                    .version(HttpClient.Version.HTTP_1_1)
                    .build();

            HttpResponse<String> one = client.send(
                    request(port, "one"),
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));

            CompletableFuture<HttpResponse<String>> two =
                    client.sendAsync(
                            request(port, "two"),
                            HttpResponse.BodyHandlers.ofString(
                                    StandardCharsets.UTF_8));
            CompletableFuture<HttpResponse<String>> three =
                    client.sendAsync(
                            request(port, "three"),
                            HttpResponse.BodyHandlers.ofString(
                                    StandardCharsets.UTF_8));

            CompletableFuture.allOf(two, three).join();

            System.out.println("sync=" + one.statusCode()
                    + " " + one.body());
            System.out.println("async2=" + two.join().statusCode()
                    + " " + two.join().body());
            System.out.println("async3=" + three.join().statusCode()
                    + " " + three.join().body());
        } finally {
            server.stop(0);
        }
    }
}
```

Save the file as `SharedHttpClientDemo.java`, then run with JDK 11 or later:

```bash
javac -encoding UTF-8 SharedHttpClientDemo.java
java SharedHttpClientDemo
```

To verify Java 11 API compatibility on a newer JDK that supports target 11:

```bash
javac --release 11 -encoding UTF-8 SharedHttpClientDemo.java
java SharedHttpClientDemo
```

**Exact stdout verified in practice:**

```text
sync=200 reply:one
async2=200 reply:two
async3=200 reply:three
```

Here `HttpServer` belongs to the JDK module `jdk.httpserver` (a small HTTP server API for demonstration), **not an external library**. In a restricted module environment, you may need to ensure `jdk.httpserver` is available at compile/run time. The commands above were tested on a JDK distribution that includes that module.

### What Does the Example Prove?

- **It proves one `HttpClient` instance** can send multiple requests, including `send` and `sendAsync`, each with its own request.
- **It proves the same client works for concurrent asynchronous requests**; both `CompletableFuture`s are created before calling `allOf(...).join()`.
- **It does not by itself prove the three requests used the exact same TCP socket.** Connection reuse is a capability of the client/pool, not a per-request contract. Either server or client may open another connection if conditions require.
- Choosing `HTTP_1_1` is only to keep the demo clear with the internal server. Against a capable server, the client can support HTTP/2 per configuration/negotiation.
- The two async requests may finish in any order; the program **prints results after both complete**, in the order `two` then `three`, so stdout is deterministic.

### Resource Lifecycle in the Demo

`server.stop(0)` is in `finally` to stop the server even if a request fails. As of Java 11, `HttpClient` does not yet have a public `close()` API like Java 21+, so the example does not call `client.close()`. The responses here use `BodyHandlers.ofString(...)`, receiving the complete body rather than leaving a stream half-read. In a long-running application, the client typically lives alongside the component/service to benefit from shared resources.

## 4. HTTP/1.1 Keep-Alive and HTTP/2 Multiplexing Differ

### HTTP/1.1

In HTTP/1.1, a connection can be **kept alive** to send subsequent requests if allowed by server/proxy and client. Keeping a connection alive can avoid some TCP/TLS setup overhead on the next call. However:

- The connection can reach its idle timeout, the server can send `Connection: close`, or a network error can occur.
- Multiple concurrent requests may require **multiple connections** to avoid serial waiting.
- There is no guarantee the second request will use the same socket as the first, even when both use the same client.

Therefore, the optimization to make is **reusing the client**, not trying to force one single socket for all requests.

### HTTP/2

HTTP/2 allows **multiple HTTP streams to be multiplexed over a single connection** (*multiplexing*). If client and server actually negotiate HTTP/2, multiple requests can execute concurrently over one connection, reducing the need to open a separate connection per request.

Preferred configuration:

```java
HttpClient client = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_2)
        .build();
```

This is an **illustrative snippet** and sends no requests. `HTTP_2` expresses the **preferred version**, without forcing every destination to support HTTP/2. The client may choose HTTP/1.1 when negotiation or network conditions dictate. Inspect the **actual version of the response** via `response.version()`; however, protocol information still does not prove exactly which socket a request reused.

### Comparison Table

| Factor | HTTP/1.1 | HTTP/2 |
| --- | --- | --- |
| Connection reuse | Can keep alive for subsequent requests | Can keep connection and multiplex multiple streams |
| Multiple concurrent requests | Client may open multiple connections | Can multiplex over a single connection |
| Misapplication risk | Confusing a client with a pinned socket | Confusing "prefer HTTP/2" with "every request is guaranteed to use HTTP/2" |
| Rule in Java | Share an appropriate `HttpClient` | Also share an appropriate `HttpClient` |

Connection pooling and HTTP/2 multiplexing **complement each other**, rather than being two coding alternatives to choosing the right client lifecycle.

## 5. Synchronous and Asynchronous Sending on the Same Client

### Synchronous: `send(...)`

```java
HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());
```

This is an illustrative statement using an already-created `client` and `request`. `send` blocks the calling thread until the response has been processed according to the `BodyHandler` or an exception occurs. Use it when blocking the current thread is acceptable; do not overuse it on UI/event-loop threads that must remain responsive.

### Asynchronous: `sendAsync(...)`

```java
CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString());

future.thenAccept(response ->
        System.out.println(response.statusCode()));
```

This is an illustrative snippet, not a standalone program. `sendAsync` returns a `CompletableFuture` immediately; request and network I/O are handled asynchronously. A shared client can coordinate many requests, yet **the number of concurrent outgoing requests is not automatically bounded merely because you use a connection pool**.

If you spawn tens of thousands of unbounded futures, the application can still overload memory, sockets, or the server. You must apply **concurrency limits** matching real capacity, backpressure, or a bounded work queue; handle timeouts, errors, and cancellation at appropriate boundaries.

**Note on errors:** `send` declares `IOException` and `InterruptedException`. With async, errors are placed into an exceptionally completed future; when calling `join()`, the error is typically wrapped in `CompletionException`. Do not handle only HTTP status 200/500 while ignoring connection errors, timeouts, DNS, TLS, and interruption.

## 6. Response Body Handling Can Determine Connection Release

A pooled client does not ensure efficient resource reuse if the application **fails to finish consuming the response**.

| BodyHandler | Characteristics | When Suitable |
| --- | --- | --- |
| `BodyHandlers.ofString(UTF_8)` | Reads and decodes response into a `String` | Small/medium responses needing text |
| `BodyHandlers.ofByteArray()` | Holds all bytes in memory | Small payloads needing a byte array |
| `BodyHandlers.discarding()` | Consumes and discards the body | Only care about status/headers |
| `BodyHandlers.ofFile(path)` | Writes the body to a file | Large payloads needing disk storage |
| `BodyHandlers.ofInputStream()` | Returns body as `InputStream` for incremental reading | Controlled streaming |

Example when only status is needed:

```java
HttpResponse<Void> result =
        client.send(request, HttpResponse.BodyHandlers.discarding());
System.out.println(result.statusCode());
```

This is an illustrative snippet using existing `client`/`request` variables. `discarding()` still **consumes the body**, rather than simply skipping network reading. This differs from using `ofInputStream()` and forgetting to close the stream.

### With `ofInputStream()`, You Must Close or Read to Completion

```java
HttpResponse<InputStream> response =
        client.send(request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    body.transferTo(OutputStream.nullOutputStream());
}
```

This is an illustrative snippet requiring imports for `java.io.InputStream`, `java.io.OutputStream`, `java.net.http.HttpResponse`, and handling `IOException`/`InterruptedException`. Both `transferTo` and `nullOutputStream` are Java 11-compatible.

Streaming body handlers can complete the header phase before the application has actually read all data. **Read completely, close, or cancel the stream/subscription as appropriate.** Otherwise, the exchange may remain incomplete, affecting connection release and client shutdown. Reading the full body can keep a connection eligible for reuse; **closing early does not guarantee the socket is retained**—it may force the transport to close the active connection.

For large downloads, prefer `ofFile` or streaming processing over `ofString`/`ofByteArray` to avoid holding the entire payload on the heap. With a custom `BodySubscriber`, ensure it consumes, completes, or cancels per the `Flow` protocol.

## 7. Timeouts: New Connection vs. Entire Request

Two settings are commonly confused:

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .build();

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(10))
        .GET()
        .build();
```

This is an illustrative snippet, with `URI uri` and appropriate imports.

- `connectTimeout`: limits the time to **establish a new connection**. If an existing connection is reused, no new TCP connection is established for that request, so do not interpret this as the maximum duration for the whole request.
- `HttpRequest.Builder.timeout`: time to wait for a **response** on that specific request per the API contract. It does not mean every subsequent streaming step performed by the caller is guaranteed to finish before that deadline.
- Both must be valid positive values; do not use `Duration.ZERO` or negative durations as an ad-hoc way to "disable timeout."
- Timeouts do not replace concurrency limits, retry policies, or end-to-end deadlines for multi-step workflows.

### Retries and HTTP Method Safety

A failed request does not necessarily mean the server did not process it. When retrying, especially for `POST`/data-mutating operations, you must consider **idempotency**, duplicate side effects, whether the request body can be replayed, backoff, and maximum retry count. Reusing a client does not by itself make retries safe or turn a failed request into a successful one.

## 8. What Shared Client Resources Are Included?

When creating an `HttpClient` from a builder, many settings are **client-level**:

- `version(...)`: **preferred** HTTP version; actual may differ.
- `connectTimeout(...)`: timeout for new connect operations.
- `followRedirects(...)`: redirect-following policy.
- `proxy(...)`: proxy selection strategy.
- `authenticator(...)`: authenticator that can participate in challenge/credential handling.
- `cookieHandler(...)`: cookie store/policy if supplied.
- `sslContext(...)`, `sslParameters(...)`: TLS configuration when needed.
- `executor(...)`: executor used for related asynchronous work, when configured.

You do not need to set all of them; **safe, consistent defaults and configuring only what is needed** is usually better.

### A Shared Client Does Not Mean All Auth Data Must Be Shared

You can send requests with different headers on the same client because `HttpRequest` is a separate object. However, if you use a stateful `CookieHandler`/`Authenticator`, sharing the client **also shares the configuration scope and state attached to it**. For tenants or users that must not share sessions, separate clients/cookie stores along isolation boundaries, or design the authentication layer to guarantee no cookies/tokens leak.

For example, `CookieManager` is not attached automatically to every client: only when the application configures `cookieHandler(cookieManager)` does the client use that mechanism. Do not assume "a shared HTTP client always automatically shares cookies across all requests."

### Application-Provided Executor

If you supply your own `Executor`/`ExecutorService` to the builder, **the executor's lifecycle is the application's responsibility**. Do not shut down the executor while async requests are still running; nor should you create a dedicated executor per request only to leave it unclosed.

In Java 11, if no executor is passed, the implementation can use its default executor. Do not infer exact thread counts or scheduling strategies without verifying against the real JDK/provider.

## 9. Lifecycle Management Matching the JDK Version

This is an important point so documentation does not impose newer APIs on projects still running Java 11.

### Java 11 to Java 20: Keep the Client Reusable, Do Not Call `client.close()`

`HttpClient` was standardized in Java 11 and **did not yet have** Java 21's `close()`/`shutdown()` methods. Thus, the following **does not compile when targeting `--release 11`**:

```java
// Java 21+ only, does not run/compile with --release 11.
try (HttpClient client = HttpClient.newHttpClient()) {
    // Use client within this scope.
}
```

In Java 11, the usual rule is to keep an `HttpClient` alive with the component or service, properly complete/cancel exchanges and streaming responses, and let the implementation/JVM manage resources when the client is no longer used. **Do not create a new client per request** just for "convenient auto-closing," and do not assume losing a reference immediately closes every socket.

### Java 21 and Later: `HttpClient` Has Shutdown/Close APIs

Starting in **Java 21**, `HttpClient` implements `AutoCloseable` and provides `close()`, `shutdown()`, `shutdownNow()`, `awaitTermination(...)`, and `isTerminated()`. These APIs remain available in modern Java.

- `close()` initiates an orderly shutdown and **waits for running tasks to complete** per contract, which can block for a long time if a streaming response is abandoned.
- `shutdown()` requests stopping acceptance of new requests **without waiting**; it can be paired with `awaitTermination(...)` when needed.
- `shutdownNow()` attempts a fast stop and can interrupt in-flight requests; there is no guarantee every exchange disappears instantaneously.

**Important:** do not call `close()` after **every** request on a client designed for long-lived sharing—doing so breaks the shared lifecycle. Close it when the service/component ends, once you are sure no new requests need that client. This is not a reason to avoid reuse; it is an addition for better lifecycle management.

## 10. Limits of Connection Reuse and How to Evaluate Properly

Even with a shared client, the following factors can create new connections:

- The server closes the connection after each response, sets a short keep-alive timeout, or caps requests per connection.
- Different host/port/protocol target, different proxy, or ineligibility to share a connection.
- Existing connections are busy and the implementation opens another connection to serve concurrency.
- TLS, network errors, load balancers, DNS, redirects, proxies, and infrastructure changes.
- Unfinished response bodies, cancelled connections, or connections no longer eligible for reuse.

There is no guarantee that "every request uses the same TCP socket," "one client means never handshaking again," or "HTTP/2 is always faster than HTTP/1.1 in every environment."

### What Can You Measure?

- **Success rate**, status codes, network errors, and timeouts per target.
- **Latency** by percentiles and concurrent request counts.
- **Actual socket/connection counts** via OS, server/proxy, or implementation telemetry tools, rather than inferring from object counts.
- **Negotiated HTTP version** via `response.version()`; do not confuse it with socket count.
- **Memory and thread count** when using heavy async, large bodies, or custom executors.

Compare under representative load before and after switching from "new client per request" to a shared client. Measured differences depend on the server, network, TLS, concurrency, and response types; do not invent a fixed speedup ratio.

## 11. Common Mistakes and Fixes

| Mistake | Why Dangerous | How to Fix |
| --- | --- | --- |
| Creating `HttpClient.newHttpClient()` per request | Each client usually has its own pool, reducing reuse opportunities | Keep one client per component/configuration scope |
| Assuming one client = one TCP socket | One client can open multiple connections | Treat the pool as a management mechanism, not a strict 1:1 |
| Setting HTTP/2 on builder and trusting all responses are HTTP/2 | Server/proxy may negotiate HTTP/1.1 | Check `response.version()`, do not guarantee upfront |
| Closing a shared client after each request on Java 21+ | Subsequent requests cannot use a shut-down client | Close once at the end of the component's lifecycle |
| Calling `client.close()` in code targeting Java 11 | API does not exist in Java 11 | Separate guidance by JDK; reuse client and manage body/exchanges properly |
| Forgetting to read/close streams from `ofInputStream()` | Exchanges may stay incomplete and hold resources | Use `try-with-resources`, read fully/close/cancel properly |
| Collecting huge responses into `ofString()` | Memory grows with the full body | Use `ofFile()` or streaming |
| Firing unbounded `sendAsync()` calls | Futures, sockets, CPU, and server may overload | Apply concurrency limits, backpressure, and timeouts |
| Confusing `connectTimeout` with total request timeout | Requests can wait long after connect finishes | Set request timeouts and business deadlines too |
| Sharing cookies/credentials across isolated tenants | Risk of session/auth leakage | Separate cookie stores/clients along security boundaries |
| Unconditionally retrying `POST` on timeout | Can create duplicate transactions | Check idempotency, retry policy, and server contract |
| Treating demo stdout as proof of reusing the same socket | Demo only proves the same client object | Measure actual connections at transport/server level |
| Creating a custom executor without managing its lifecycle | Thread leaks or premature shutdown while requests are active | Manage the executor alongside the service lifecycle |

## 12. Practice Exercises

**Exercise 1 — Distinguish request/client.** Modify the main example to send 10 requests to different paths while calling `HttpClient.newBuilder().build()` **only once**. Predict which object changes per request: a new `HttpRequest`, while `HttpClient` is shared.

**Exercise 2 — Concurrency.** Add 5 `sendAsync()` calls and use `CompletableFuture.allOf(...)` to wait. Verify that combining results does not depend on completion order. Try using a small concurrency limit before increasing load.

**Exercise 3 — Check HTTP version.** Print `response.version()` when using the `HttpServer` in the example. Because the demo sets `HTTP_1_1`, the result reflects HTTP/1.1. Then try against an HTTPS endpoint you control that supports HTTP/2 and distinguish **version preference** from **actual version**. Do not infer socket reuse from version alone.

**Exercise 4 — Response streaming.** Write a request using `BodyHandlers.ofInputStream()`, read using `try-with-resources`, and compare with `BodyHandlers.discarding()` when only status is needed. Explain why the body must be driven to completion or cancellation.

**Exercise 5 — JDK version.** Explain why `try (HttpClient client = HttpClient.newHttpClient()) {...}` does not compile with `--release 11`, yet is valid when compiling with JDK 21+. Keep code runnable on the project's minimum JDK.

**Exercise 6 — Multi-tenant design.** A service calls an API for two customers with different cookies. Do you choose one client or two? One client can be shared if the design has no leaking auth state, but when a cookie manager/authenticator is shared mutable state, clear isolation boundaries are required; consider separate clients or an equivalent independent mechanism.

### Pre-Production Checklist

1. Is the client created per **service/configuration** lifecycle rather than per request?
2. Can connections be reused while code **does not depend** on all requests sharing one socket?
3. Are `connectTimeout` and per-request timeouts chosen according to requirements?
4. Are response bodies read to completion, written to file, consumed/discarded, or closed/cancelled properly?
5. Are there limits on concurrent requests, retry/backoff, and async error handling?
6. Do cookies, credentials, proxy, TLS, and executor have safe sharing scopes?
7. Is there a plan for closing the client matching the **actual JDK version** and shutting down any externally provided executor?
8. Is there telemetry for latency, failure rate, connections/HTTP version to evaluate instead of making vague reuse claims?

## Official Documentation

- [Oracle Java SE 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): immutable client, sharing resources across requests, and `send`/`sendAsync` APIs.
- [Oracle Java SE 25 — HttpClient](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.html): per-client connection pools, streaming bodies, callbacks, closing clients, and modern APIs.
- [Oracle Java SE 25 — HttpRequest](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpRequest.html): immutable requests, timeout and header configuration.
- [Oracle Java SE 25 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): consuming responses via `ofString`, `ofFile`, `ofInputStream`, and `discarding`.
- [Oracle Java SE 21 — HttpClient.close](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html#close()): client lifecycle via `AutoCloseable` starting in Java 21.
- [OpenJDK JEP 321 — HTTP Client (Standard)](https://openjdk.org/jeps/321): standardizing HTTP Client in Java 11.

**Key takeaway:** **reuse a single `HttpClient` across multiple HTTP requests sharing the same configuration/security scope** so the implementation has the opportunity to manage and reuse connections. However, whether individual requests use the same socket is a transport/runtime characteristic, not something an application is allowed to assume.