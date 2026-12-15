# Timeouts, Redirects, Proxies, and HTTP Connection Management

In Java 27, `java.net.http.HttpClient` is the standard HTTP API for sending synchronous or asynchronous requests. A program calling external APIs must not only send `GET` or `POST`, but also control **timeouts**, **redirects**, **proxies**, **connection reuse**, and **resource lifecycles**.

Consider a service calling a payment API: the connection may fail to establish, the server may respond slowly, the endpoint may return `302` to another URL, the deployment environment may require going through a proxy, or an unclosed streaming response body may keep a request from completing. Without explicit design, the program can hang for a long time, leak resources, forward credentials to the wrong place, or open too many connections.

This lesson belongs to the **Networking and HTTP** chapter, targeting Java 27 and current APIs. `HttpClient` has been a standard API since Java 11; in Java 27, it supports lifecycle management via `AutoCloseable` and newer protocol capabilities. Legacy HTTP APIs are not needed for the core scenarios in this lesson, nor are preview features.

## 1. Distinguishing Client, Request, and Response Configuration

Three components have distinct responsibilities:

| Component | Configuration / Responsibility | Example |
|---|---|---|
| `HttpClient` | Shared policies: connection-establishment timeout, redirects, proxy, TLS, preferred HTTP version, executor, lifecycle/connection pool | `HttpClient.newBuilder().connectTimeout(...).build()` |
| `HttpRequest` | A specific request: URI, method, headers, request body, request timeout | `HttpRequest.newBuilder(uri).timeout(...).GET().build()` |
| `HttpResponse<T>` | Result: status code, headers, final URI, protocol version, response body per `BodyHandler<T>` | `response.statusCode()`, `response.body()` |

Once built, `HttpClient` and `HttpRequest` are reusable objects per contract; their builders are for **configuring before build**, and are not designed for concurrent modification by multiple threads without synchronization.

Configuration example:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.com/v1/items"))
        .timeout(Duration.ofSeconds(8))
        .GET()
        .build();
```

This snippet only constructs the client and request; it **does not send anything over the network**. `api.example.com` is an illustrative hostname and need not exist or be reachable. In real deployments, control the configuration sources for host, scheme, proxy, and credentials.

## 2. Two Important Timeouts: Connection and Request Execution

A common mistake is configuring only `connectTimeout` and assuming the entire request is time-bounded.

| Property | Where Configured | What Scope Does It Measure? | When Expired |
|---|---|---|---|
| `HttpClient.Builder.connectTimeout(Duration)` | Client | Only the **new connection establishment phase**; has no effect if reusing an existing connection | `HttpConnectTimeoutException` |
| `HttpRequest.Builder.timeout(Duration)` | Request | From the start of request execution until **at least** `HttpResponse` is created; includes acquiring a connection and receiving response headers. In the JDK HTTP client, the timer stops when the body subscriber completes | `HttpTimeoutException` |
| Business deadline | Application | Entire chain of multiple requests, retries, data processing, and writing results | Managed by application |

`HttpConnectTimeoutException` is a **subtype** of `HttpTimeoutException`, and `HttpTimeoutException` is a subtype of `IOException`.

As long as an open connection already exists, `connectTimeout` may **not even be used** on the next request. It is not a limit on how long the server takes to return data.

### Request Timeout Is Not a Workflow-Wide Deadline

By specification, `HttpRequest.timeout` guarantees measuring at least until `HttpResponse` is constructed. The **JDK implementation** in Java 27 keeps the timer active until the `BodySubscriber` completes. However, with streaming `BodyHandler`s like `ofInputStream()`, the response can return once headers arrive while the body is still unread; subsequent **application** stream reading, decoding, and processing still require a separate deadline policy. You cannot infer that a single `timeout` number automatically covers all business activity after `send()` returns.

Leaving a timeout unconfigured generally means **waiting indefinitely** for that scope under the contract, so production services should set limits aligned with SLAs.

### Timeouts Must Be a Positive `Duration`

`connectTimeout(Duration.ZERO)` or `request.timeout(Duration.ofMillis(-1))` is invalid: the builder throws `IllegalArgumentException` for non-positive values. Do not pass `Duration.ZERO` to mean “no timeout”; simply **omit setting the timeout** if the contract genuinely calls for no limit, and document the operational reason.

## 3. Complete Localhost Example: Timeouts and Redirects

To practice **without depending on the Internet**, the program below starts an HTTP server on loopback and uses `HttpClient` to connect to that server.

The example uses `com.sun.net.httpserver.HttpServer` from the JDK's `jdk.httpserver` module to run the test server; client code uses the standard `java.net.http` HTTP API. Save the whole program to `HttpPolicyDemo.java`:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class HttpPolicyDemo {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/ok",
                exchange -> reply(exchange, 200, "OK"));

        server.createContext("/redirect", exchange -> {
            exchange.getResponseHeaders().set("Location", "/ok");
            exchange.sendResponseHeaders(302, -1);
            exchange.close();
        });

        server.createContext("/slow", exchange -> {
            try {
                Thread.sleep(800);
                reply(exchange, 200, "SLOW");
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                exchange.close();
            }
        });

        server.start();

        URI base = URI.create(
                "http://127.0.0.1:" + server.getAddress().getPort());

        try (HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .proxy(HttpClient.Builder.NO_PROXY)
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NORMAL)
                .build()) {

            HttpRequest normal = HttpRequest.newBuilder(
                    base.resolve("/ok"))
                    .timeout(Duration.ofSeconds(3))
                    .GET()
                    .build();

            HttpResponse<String> ok = client.send(
                    normal, HttpResponse.BodyHandlers.ofString());

            System.out.println("GET /ok: "
                    + ok.statusCode() + ", body=" + ok.body());

            HttpRequest redirect = HttpRequest.newBuilder(
                    base.resolve("/redirect"))
                    .timeout(Duration.ofSeconds(3))
                    .GET()
                    .build();

            HttpResponse<String> redirected = client.send(
                    redirect, HttpResponse.BodyHandlers.ofString());

            System.out.println("GET /redirect: "
                    + redirected.statusCode()
                    + ", final path=" + redirected.uri().getPath());

            HttpRequest slow = HttpRequest.newBuilder(
                    base.resolve("/slow"))
                    .timeout(Duration.ofMillis(150))
                    .GET()
                    .build();

            try {
                client.send(slow, HttpResponse.BodyHandlers.ofString());
                System.out.println("Unexpected: no timeout");
            } catch (HttpTimeoutException expected) {
                System.out.println("GET /slow: timeout as expected");
            }
        } finally {
            server.stop(0);
        }
    }

    private static void reply(HttpExchange exchange,
                              int status, String text)
            throws IOException {
        byte[] body = text.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set(
                "Content-Type", "text/plain; charset=utf-8");
        exchange.sendResponseHeaders(status, body.length);
        try (var output = exchange.getResponseBody()) {
            output.write(body);
        } finally {
            exchange.close();
        }
    }
}
```

Compile and run with JDK 27; `--add-modules jdk.httpserver` ensures the module used to build the server is resolved explicitly:

```bash
javac --release 27 --add-modules jdk.httpserver HttpPolicyDemo.java
java --add-modules jdk.httpserver HttpPolicyDemo
```

Expected output (order of the three main lines):

```text
GET /ok: 200, body=OK
GET /redirect: 200, final path=/ok
GET /slow: timeout as expected
```

The server binds an ephemeral port (`0` on bind) on loopback, avoiding hardcoding a common port. `NO_PROXY` prevents the test from being affected by the machine's default proxy settings. `HTTP_1_1` is chosen for compatibility with the simple HTTP server in the example; real applications may prefer another protocol version.

**Note:** This demonstrates normal flow and timeouts. Once a client times out, the server may already have started processing `/slow`; there is no guarantee that timing out “rolls back” the server's work. Business cancellation, retry, and idempotency behavior must be designed separately.

## 4. Catching the Right Timeout Type and Preserving Interrupted Status

With `send()`, distinguish connection establishment errors, request timeouts, and interruption of the calling thread.

Example helper processing a request; this snippet belongs inside an appropriate class:

```java
import java.io.IOException;
import java.net.http.HttpClient;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;

static String fetchText(HttpClient client, HttpRequest request)
        throws IOException, InterruptedException {
    try {
        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());
        if (response.statusCode() < 200 || response.statusCode() >= 300) {
            throw new IOException(
                    "Unsuccessful HTTP status: "
                            + response.statusCode());
        }
        return response.body();
    } catch (HttpConnectTimeoutException connectTimedOut) {
        // New connection could not be established within the configured limit.
        throw new IOException("Failed to establish connection in time",
                connectTimedOut);
    } catch (HttpTimeoutException requestTimedOut) {
        // Request exceeded its timeout.
        throw new IOException("HTTP request timed out",
                requestTimedOut);
    }
}
```

`InterruptedException` **is propagated** so the caller can decide to cancel or exit, rather than being caught and ignored. If a method cannot declare `throws InterruptedException`, it typically needs `Thread.currentThread().interrupt()` to restore the flag before exiting cleanly.

In `sendAsync`, timeouts usually appear as an **exceptionally completed CompletableFuture**, not as an exception thrown directly at the `sendAsync` call site.

## 5. Redirects: `NEVER`, `NORMAL`, and `ALWAYS`

A redirect is a `3xx`-group HTTP response, typically carrying a `Location` header pointing to where the resource moved. With `HttpClient`, automatic redirect policy is configured **at the client level**:

```java
HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NORMAL)
        .build();
```

Three values of `HttpClient.Redirect`:

| Policy | Behavior | When to Consider |
|---|---|---|
| `NEVER` | Never follow redirects automatically; returns `3xx` response for the app to handle | Need strict URL/host control or sensitive transactions |
| `NORMAL` | Follows redirects automatically, **except HTTPS to HTTP redirects** | Calling trusted endpoints that may relocate, preventing downgrades |
| `ALWAYS` | Allows following redirects automatically, including HTTPS to HTTP | Only when the security model explicitly accepts this |

**HttpClient's default is `NEVER`** if the builder does not configure `followRedirects`. Do not assume Java follows every `301` or `302` response like a web browser.

With `NEVER`, code can inspect `Location` directly:

```java
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());

if (response.statusCode() >= 300 && response.statusCode() < 400) {
    response.headers().firstValue("Location")
            .ifPresent(location ->
                    System.out.println("Suggested redirect: " + location));
}
```

With `NORMAL` in the localhost example in section 3, the client receives `302` at `/redirect`, follows `Location: /ok`, and returns the final `200` response from `/ok`. For auditing, use `response.uri()` to get the **actual URI that produced the response** and `response.previousResponse()` to inspect intermediate responses retained by the client.

### Redirect Details That Easily Cause Business Bugs

- **Redirects can change the HTTP method.** In the JDK HTTP client, `301` and `302` convert a `POST` request into `GET` when auto-redirecting. Statuses `307`/`308` are meant to preserve method/body; verify request body replayability and the server contract.
- **Side-effecting requests must not be retried/redirected blindly.** For example, a POST creating an order may already have been processed by the server even if the client did not receive a success response. Use idempotency keys or proper status verification.
- `NORMAL` only blocks **HTTPS → HTTP**; it is not a same-host-only policy. Redirects to another HTTPS origin can still occur, so enforce a separate trust policy when requests carry sensitive data.
- Do not rely on “unlimited” redirect hops. The HTTP client limits/detects redirect chains per implementation; the application should still bound workflows and total timeouts.
- For an endpoint that must never change origin, `NEVER` with manual `Location` validation is often simpler than trusting a generic redirect policy to cover all security concerns.

## 6. Manual Redirects When Domain and Scheme Control Is Needed

If the application is permitted to follow redirects **only within a specific domain**, disable auto-redirects and validate the new URI:

```java
import java.net.URI;

static URI validateRedirect(URI current, String location) {
    URI next = current.resolve(location);

    if (!"https".equalsIgnoreCase(next.getScheme())
            || !"api.partner.example".equalsIgnoreCase(next.getHost())
            || next.getUserInfo() != null) {
        throw new SecurityException(
                "Redirect outside allowed scope: " + next);
    }
    return next;
}
```

This is **an illustrative validation step**, not a complete redirect handler. Real applications must cap redirect hops, control credential forwarding, validate the allowed origin list (including ports if needed), enforce DNS/IP policies, and block unintended access to internal services. For user-supplied endpoints, pay special attention to **Server-Side Request Forgery (SSRF)**: checking only the hostname string does not cover all DNS rebinding or custom proxy cases.

A typical control flow is:

```mermaid
flowchart TD
    A["Send request with Redirect.NEVER"] --> B{"Received 3xx + Location?"}
    B -- "No" --> C["Handle normal HTTP response"]
    B -- "Yes" --> D["Resolve relative URI against current URI"]
    D --> E{"Scheme, origin, path, hop count valid?"}
    E -- "No" --> F["Reject and record error"]
    E -- "Yes" --> G["Decide allowed method/body/headers to replay"]
    G --> H["Send next request, deducting from overall deadline"]
```

**Never automatically forward tokens/cookies/`Authorization` headers to a different origin** simply because `Location` was returned. That must be an explicit security decision; when writing manual redirect logic, do not blindly copy all headers from the prior request.

## 7. Proxies: System Default, Explicit Proxy, or Direct Connection

An **HTTP proxy** is an intermediary server configured to handle connections to targets. In corporate networks, a proxy may be required to reach the Internet, enforce access control, monitor traffic, or apply network policy.

`HttpClient.Builder.proxy(ProxySelector)` sets the proxy selector for a client:

```java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.http.HttpClient;

HttpClient client = HttpClient.newBuilder()
        .proxy(ProxySelector.of(
                new InetSocketAddress("proxy.internal.example", 8080)))
        .build();
```

This snippet **only illustrates configuration** and does not contact an actual proxy. `ProxySelector.of` creates a selector using the given proxy for HTTP/HTTPS requests. Port and hostname should come from trusted deployment configuration; never hardcode credentials in source code.

### Three Common Options

| Intent | How to Configure | Notes |
|---|---|---|
| Use system proxy policy | Omit `builder.proxy(...)` | JDK HTTP client uses the default proxy selector; does not guarantee direct connection |
| Use an explicit HTTP proxy | `proxy(ProxySelector.of(address))` | Applies this selector to matching requests; test against real network/proxy |
| Always connect directly, bypassing default proxy | `proxy(HttpClient.Builder.NO_PROXY)` | Current utility constant in Java 27, suited for localhost tests and intentional bypasses |
| Per-URI rules | `proxy(customProxySelector)` | Must implement proxy selection, URI handling, and `connectFailed` |

A subtle detail: `client.proxy()` returns `Optional<ProxySelector>` reflecting only the selector **explicitly configured** on the builder. An empty Optional **does not** prove the client uses no proxy; the JDK implementation may still use **a default selector not exposed through that Optional**.

### System Properties and Client Construction Time

The JDK's default selector can read proxy system properties, such as:

```text
-Dhttp.proxyHost=proxy.internal.example
-Dhttp.proxyPort=8080
-Dhttps.proxyHost=proxy.internal.example
-Dhttps.proxyPort=8080
```

Properties like `http.nonProxyHosts` can affect bypass behavior under Java rules. Proxy policy also depends on the `ProxySelector` implementation and environment configuration; **do not assume environment variables like `HTTP_PROXY`/`HTTPS_PROXY` are automatically understood by Java's HttpClient the same way as command-line tools**.

System-wide defaults are captured when the client is built. Changing the default proxy selector after a client has already been created **does not automatically update** that client's configuration per contract.

## 8. Proxy Authentication, HTTPS, and Security Considerations

An `Authenticator` can be configured on the HTTP client:

```java
HttpClient client = HttpClient.newBuilder()
        .proxy(ProxySelector.of(
                new java.net.InetSocketAddress(
                        "proxy.internal.example", 8080)))
        .authenticator(authenticator)
        .build();
```

The snippet above assumes `authenticator` is a securely configured `java.net.Authenticator`; it is not a self-contained runnable program.

Principles to follow:

- **Never write passwords/tokens into URLs, logs, or source code.** Use a secrets store and organization-approved authentication mechanisms; minimize credential lifetimes.
- Proxy authentication and authentication to the **origin server** are two distinct roles. In a custom `Authenticator`, check `getRequestorType()` if choosing credentials per role.
- For HTTPS over an HTTP proxy, connections typically use tunneling (`CONNECT`) to establish TLS to the origin; that is no reason to disable certificate or hostname checks.
- The `HttpClient` API does not guarantee built-in support for every enterprise proxy authentication scheme. The current JDK implementation supports a bounded set of HTTP authentication schemes; test in the target environment.
- If the application sets `Authorization` or `Proxy-Authorization` manually, how `Authenticator` is invoked may change. Never accidentally send origin tokens to a proxy or vice versa.
- In test examples, `HttpClient.Builder.NO_PROXY` simply opts **out of using a proxy**, not a way to bypass production egress controls.

### Custom Proxy Selectors Must Handle Connection Failures

A custom `ProxySelector` implementation must implement `select(URI)` and `connectFailed(URI, SocketAddress, IOException)`. `select` can return proxies by scheme/host or `Proxy.NO_PROXY` for internal addresses, while remaining responsible for preventing policy bypasses. Do not assume all clients/protocols use a selector identically, and test behavior when the proxy is unreachable.

## 9. Connection Management: Reuse `HttpClient` Instead of Recreating It

Once built, an `HttpClient` can send **many requests**, even across multiple parts of the codebase. The JDK implementation typically maintains a **per-client connection pool** to reuse eligible connections.

```mermaid
flowchart TD
    A["Application shares HttpClient"] --> R1["GET /items"]
    A --> R2["GET /orders"]
    A --> R3["POST /events"]
    R1 --> P["Client-managed connection pool"]
    R2 --> P
    R3 --> P
    P --> S["HTTP/HTTPS Origin"]
```

**Good usage pattern:** create the client scoped to the application/service lifecycle and reuse it when multiple requests share **the same redirect, proxy, TLS, and connection policies**.

```java
import java.net.http.HttpClient;
import java.time.Duration;

public final class ApiTransport implements AutoCloseable {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public HttpClient client() {
        return client;
    }

    @Override
    public void close() {
        client.close();
    }
}
```

This is a *resource-management* example; an `ApiTransport` wrapper also needs access-scope limits and error policies in a production app. You can share `HttpClient`, but **never share a mutable `HttpRequest.Builder`** across concurrent threads. Each request should use its own builder.

### Why Not Create a New Client on Every API Call?

```java
// Should not be the default on a hot path:
try (HttpClient client = HttpClient.newHttpClient()) {
    return client.send(request, HttpResponse.BodyHandlers.ofString());
}
```

This snippet is fine in a tiny script, but doing it per request in a long-running service forfeits connection pool reuse, repeats TCP/TLS handshakes, raises system overhead, and opens more connections than necessary. Connection pools are **generally not shared across separate `HttpClient` instances**.

Reuse still depends on the server, proxy, HTTP version, connection policies, and network errors. There is no guarantee a second request will definitely reuse the exact socket from the previous request.

### A Connection Pool Is Not a Response Cache

Keeping `HttpClient` around shares **connections/transport resources**; it does not mean the client caches HTTP responses like a full HTTP cache. A subsequent `GET` is still a fresh request unless an application-level cache is added per contract.

## 10. Protocol Versions: HTTP/1.1, HTTP/2, and HTTP/3 in Java 27

Java 27 supports `HttpClient.Version.HTTP_1_1`, `HTTP_2`, and `HTTP_3`. The JDK HTTP client defaults to **preferring HTTP/2**, though the version actually used depends on the server, TLS/ALPN negotiation, proxies, and configuration constraints.

```java
HttpClient client = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_2)
        .build();

HttpRequest request = HttpRequest.newBuilder(
        java.net.URI.create("https://api.example.com/data"))
        .timeout(java.time.Duration.ofSeconds(5))
        .GET()
        .build();
```

Once a response arrives, inspect the **actual protocol**:

```java
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());

System.out.println("Used HTTP version: " + response.version());
```

| Version | Connection Management Implications |
|---|---|
| HTTP/1.1 | Can reuse eligible connections; concurrent requests may require multiple connections |
| HTTP/2 | Can multiplex multiple streams over a single connection when supported by protocol and system |
| HTTP/3 | Newer protocol over QUIC, supported by Java 27's JDK HTTP client; usability depends on negotiation, network environment, TLS, and relevant options |

Setting `version(HTTP_2)` or `version(HTTP_3)` expresses a **protocol preference/configuration request**, not a guarantee that every response uses that version. When the chosen version cannot be satisfied, the API may fall back per negotiation or fail under configurations that do not support a given case. Rely on `response.version()` and implementation documentation rather than assumptions.

**Do not manually tweak transport-control headers** such as `Connection` or `Content-Length` to “force” pooling; some headers are restricted by the HTTP client and connection-management decisions belong to the implementation.

## 11. The Response Body Determines Whether a Request Is Complete

A request is not necessarily finished just because you received `HttpResponse`. That depends on `BodyHandler<T>`:

| BodyHandler | Result `T` | Lifecycle / Cost to Remember |
|---|---|---|
| `BodyHandlers.ofString()` | `String` | Accumulates entire body into a string; avoid on huge or untrusted content without bounds |
| `BodyHandlers.ofByteArray()` | `byte[]` | Stores entire body in memory |
| `BodyHandlers.ofFile(path)` | `Path` | Writes body to disk; requires destination, size, error, and cleanup policies |
| `BodyHandlers.discarding()` | `Void` | Consumes and discards body, useful when content isn't needed |
| `BodyHandlers.ofInputStream()` | `InputStream` | Streaming; **caller must read to end or close** stream |
| `BodyHandlers.ofLines()` | `Stream<String>` | Streaming; **caller must close** stream |
| `BodyHandlers.ofPublisher()` | `Flow.Publisher<List<ByteBuffer>>` | Caller must subscribe/consume or cancel per contract for the request to complete |

Built-in body handlers **do not throw errors merely because HTTP status is `404` or `500`**. You must check `response.statusCode()` and decide how to handle error bodies.

### Reading Streaming Bodies Properly

```java
import java.io.IOException;
import java.io.InputStream;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

static byte[] readSmallResponse(
        HttpClient client, HttpRequest request)
        throws IOException, InterruptedException {

    HttpResponse<InputStream> response = client.send(
            request, HttpResponse.BodyHandlers.ofInputStream());

    try (InputStream body = response.body()) {
        if (response.statusCode() != 200) {
            throw new IOException(
                    "Unexpected HTTP status: "
                            + response.statusCode());
        }
        return body.readNBytes(1_024);
    }
}
```

This snippet **illustrates reading at most 1 KiB**, not a file-download function. Because only a prefix is read, closing the stream early may prevent the connection from being reused; what matters is **releasing the request/resources properly**. To read the full response, use a bounded consumption loop or an appropriate body handler.

Especially with very large responses, cap accepted total bytes to avoid exhausting memory/disk. `Content-Length` may be absent or unreliable for untrusted sources; relying on this header alone is insufficient.

### Why Can a Body Stream Make `close()` Wait Long?

With `ofInputStream` or `ofLines`, `send` may return once **headers are received**, before the body is fully read. If the caller abandons the stream without reading, closing, or cancelling, the request can remain unfinished and block resource release or client shutdown. For `ofPublisher`, the subscription must be consumed or cancelled properly.

Adopt a clear convention: **whoever receives the stream owns closing it**, unless another layer explicitly takes ownership. Never hide an `InputStream` inside an object lacking a `close()` method.

## 12. `HttpClient` Lifecycle: `close`, `shutdown`, and `shutdownNow`

In Java 27, `HttpClient` implements `AutoCloseable`, allowing `try`-with-resources in short-lived programs:

```java
try (HttpClient client = HttpClient.newBuilder().build()) {
    HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());
    System.out.println(response.statusCode());
}
```

For long-running server applications, **manage one client per service lifecycle** and close it when the application stops, rather than calling `close()` after every request.

| Lifecycle API | Effect |
|---|---|
| `client.shutdown()` | Initiates orderly shutdown: stops accepting new requests, lets already-submitted requests finish; does not wait |
| `client.awaitTermination(duration)` | Waits for the client to terminate within the given duration; may return `false` on timeout |
| `client.isTerminated()` | Reports whether termination finished after shutdown, per implementation contract |
| `client.close()` | Starts orderly shutdown and **waits** for operations to complete; can block for a long time |
| `client.shutdownNow()` | Attempts immediate shutdown, potentially cancelling running requests; **best effort**, no instant-stop guarantee |

These lifecycle methods were added to `HttpClient` in Java 21 and remain supported in Java 27.

### Bounded Shutdown

If a service must shut down without waiting forever:

```java
client.shutdown();

if (!client.awaitTermination(java.time.Duration.ofSeconds(5))) {
    client.shutdownNow(); // best-effort forced shutdown request
}
```

Place this in a method declaring `throws InterruptedException` or handle interruption properly. `shutdownNow()` **has no contractual guarantee** that every activity terminates the instant it returns. If full resource tracking is required, add lifecycle monitoring/coordination and avoid abandoning streaming bodies.

**Never let an unconsumed body stream stall shutdown indefinitely.** `close()` is not “close sockets regardless of active requests”; it attempts to finish prior operations in an orderly fashion.

## 13. `sendAsync`, Timeouts, and Cancelling an HTTP Exchange

`HttpClient.sendAsync(...)` returns a `CompletableFuture<HttpResponse<T>>`. This lets applications compose asynchronous requests, while still requiring you to distinguish **future completion** from **certainty that the server stopped processing the request**.

Asynchronous request example:

```java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

CompletableFuture<HttpResponse<String>> pending =
        client.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());

pending.thenAccept(response -> {
    System.out.println("HTTP " + response.statusCode());
    System.out.println("Body: " + response.body());
});
```

This snippet assumes `client` and `request` are already created, and **requires a lifecycle strategy** for futures/clients in a real app. Writing `thenAccept` alone does not guarantee the main thread waits for the callback to finish before the program exits.

### Cancelling a Future Returned by the JDK HTTP Client

With the JDK HTTP client, the `CompletableFuture` returned by `sendAsync` **supports best-effort cancellation of the HTTP exchange**:

```java
CompletableFuture<HttpResponse<String>> pending =
        client.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());

// When the caller genuinely wants to cancel:
pending.cancel(true);
```

Note carefully:

- The JDK implementation **attempts to cancel the HTTP exchange** to release resources when an incomplete future is cancelled. Cancellation **is not guaranteed to happen immediately**; the request may already have been received and processed by the server.
- With HTTP/1.1, cancellation may abruptly close the connection; with HTTP/2, it may reset the stream. Subsequent connection reuse should not be assumed.
- `CompletableFuture.cancel(true)` on a **plain CompletableFuture** has no built-in mechanism to interrupt background work. The JDK HTTP client's `sendAsync` implements **special** cancellation behavior on the futures it returns; do not conflate the two cases.
- `future.orTimeout(...)` only configures how the future completes on timeout, and **does not substitute** for an HTTP exchange cancellation policy when the caller wants to stop work. Prefer `HttpRequest.timeout(...)` for HTTP request timeouts and call `cancel(...)` intentionally when cancellation is desired.

### A Caller Timeout Does Not Automatically Cancel the Future

When bounding **how long the caller waits**:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

static HttpResponse<String> awaitOrCancel(
        CompletableFuture<HttpResponse<String>> pending)
        throws InterruptedException, ExecutionException, TimeoutException {

    try {
        return pending.get(2, TimeUnit.SECONDS);
    } catch (TimeoutException | InterruptedException timedOut) {
        pending.cancel(true);
        throw timedOut;
    }
}
```

This helper demonstrates explicitly requesting cancellation when the caller times out or is interrupted. When also using `HttpRequest.timeout`, avoid a conflicting “forest of timeouts” across request, future, and business deadline: assign clear responsibilities to each layer.

### Request Interruption During Synchronous `send`

If a thread waiting in `client.send(...)` is interrupted, the JDK HTTP client **attempts to cancel the exchange** and throws `InterruptedException`. Even so, the server may already have processed the request, and resource cleanup may finish asynchronously. When propagating the exception upward, never assume the request was never sent.

## 14. Retries, Overall Timeouts, and Business Idempotency

A timeout or network error does not tell you for sure **whether the server already processed the request**. This is especially dangerous when retrying a `POST` that transfers money or creates a transaction.

Example timeline:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: POST create transaction
    S->>S: Transaction committed
    S--xC: Response lost / delayed
    Note over C: Client times out
    C->>S: Retry same POST
    Note over S: Risk of creating duplicate transaction
```

Choose retry policy by **business semantics and HTTP method**:

| Situation | Handling Guidance |
|---|---|
| `GET` reading data, retryable per contract | May retry a bounded number of times on transient errors |
| `POST` creating a transaction | Requires idempotency key/dedup contract and status verification; never retry blindly |
| HTTP `429` | Respect rate-limit policy, consider `Retry-After` |
| HTTP `503` | Consider retry with backoff if endpoint/idempotency permits |
| HTTP `401`/`403` | Check credentials/permissions; do not retry repeatedly by default |
| TLS certificate errors | Investigate trust/hostname; **never disable TLS checks** or retry infinitely |
| Connect timeout | New connection may not have formed in time; still bound retries and review effects if prior sends occurred |

Instead of immediate, infinite `retry`, prefer **bounded retries + backoff + jitter + overall deadline**, distinguishing **per-request** timeout from the entire workflow's time budget.

Suppose a workflow has 8 seconds to complete all steps:

1. Capture start time via `System.nanoTime()` to build a monotonic deadline.
2. Before each attempt, recompute **remaining** time.
3. Set `HttpRequest.timeout` no longer than the remaining budget.
4. On a retryable error, wait a bounded backoff without exceeding the deadline.
5. Once the deadline expires, stop retrying and return a clear error to the caller.

Do not rely solely on `System.currentTimeMillis()` to measure wait intervals when the system clock may be adjusted; `System.nanoTime()` is suited for measuring elapsed time within a process.

## 15. Concurrency Limits: A Connection Pool Is Not Backpressure

Reusing a connection pool lowers connection setup overhead, but **does not** automatically limit how many requests your application pushes onto an external service within its business capacity.

Example protecting an HTTP endpoint with a `Semaphore`:

```java
import java.io.IOException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.Semaphore;

final class LimitedApiClient {
    private final HttpClient client;
    private final Semaphore permits = new Semaphore(20);

    LimitedApiClient(HttpClient client) {
        this.client = client;
    }

    HttpResponse<String> send(HttpRequest request)
            throws IOException, InterruptedException {
        permits.acquire();
        try {
            return client.send(
                    request, HttpResponse.BodyHandlers.ofString());
        } finally {
            permits.release();
        }
    }
}
```

This limits concurrency to at most **20 simultaneous `send` calls on the same `LimitedApiClient` instance**. With `ofString`, `send` normally returns after the body has been consumed per handler, so holding the permit spans the corresponding body download.

If switched to `BodyHandlers.ofInputStream()`, `send` may return before the body is fully read; **do not release the permit early** and assume only 20 requests actually occupy network resources. With streaming, the permit must span the **entire body lifecycle** and be released only after reading/closing properly.

Concurrency limits should also consider resources like server connection pools, API quotas, memory buffers, sockets, and threads/executors. `Semaphore.acquire()` has no built-in timeout: if you cannot wait forever, use `tryAcquire(timeout, unit)` and return an error/backpressure signal per contract.

## 16. HTTP Status, Transport Errors, and Response Handling Order

An HTTP response with status `404`, `429`, or `503` **is still a response received successfully at the transport layer**. `HttpClient.send` does not turn `4xx`/`5xx` codes into `IOException`. Thus:

```java
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());

int status = response.statusCode();
if (status >= 200 && status < 300) {
    handleSuccess(response.body());
} else if (status == 429 || status == 503) {
    handleTemporaryFailure(status, response.headers());
} else {
    handleHttpError(status, response.body());
}
```

`handleSuccess`, `handleTemporaryFailure`, and `handleHttpError` in the snippet represent application behavior, not built-in Java APIs. For large or sensitive response bodies, avoid logging the entire error content.

### Reading Status and Headers Without Leaking Resources

If the body is not needed, `BodyHandlers.discarding()` is suitable for many requests:

```java
HttpResponse<Void> response = client.send(
        request, HttpResponse.BodyHandlers.discarding());

System.out.println(response.statusCode());
```

However, if you need to inspect error payloads, `discarding` will not retain that data. Choose a `BodyHandler` up front based on size and purpose; a custom `BodyHandler` can handle bodies differently depending on status code.

**Recommended response handling order:** verify status → apply retry/error policy → parse body in expected format → validate schema/fields → only then update business state.

## 17. TLS, Redirects, and Proxies Form a Trust Chain

With HTTPS, the Java HTTP client uses TLS configuration (`SSLContext`, `SSLParameters`) to verify connections per JDK and application policy. A proxy can intermediate connections, yet **does not replace** verifying origin identity and certificate chains.

Current safety rules:

- Use `https://` for sensitive data; `http://` in section 3's example is only for loopback to avoid needing test certificates.
- Never disable certificate or hostname verification to “quick-fix” proxy/TLS errors. Install the proper truststore, certificate chain, or mTLS configuration per policy.
- With automatic redirects, `NORMAL` blocks HTTPS → HTTP downgrades but does not restrict all cross-origin redirects.
- Never forward `Authorization`, sensitive cookies, or secret headers to an unapproved new URL.
- Never write credentials, access tokens, query strings containing secrets, or confidential bodies into logs/metrics.
- If a URL comes from a user, prevent SSRF on both the initial URL **and redirects**, including DNS/IPs and internal networks.
- Separate proxy, truststore, and credential configurations by environment; an already-built HTTP client does not always pick up system-wide runtime changes automatically.

HTTPS protects data in transit when configured properly, yet **does not** replace HTTP authentication/authorization or input validation.

## 18. Diagnosing Errors: Separating Network, HTTP Status, and Timeouts

When a request fails, a message like “API call failed” is not enough to decide on retries or config changes. Classify errors:

| Symptom / Exception | Typical Meaning | Investigation Direction |
|---|---|---|
| `UnknownHostException` | Hostname failed to resolve | Check DNS, hostname, network environment |
| `ConnectException` | Cannot connect to target/proxy | Check port, firewall, server/listener, proxy |
| `HttpConnectTimeoutException` | Timed out establishing a **new connection** | Check network/TLS/proxy/connect timeout |
| `HttpTimeoutException` | Configured request timeout expired | Check server latency, response body, request timeout |
| `SSLHandshakeException` | TLS negotiation or validation failure | Check truststore, certificates, hostname, protocol/ciphers per policy |
| `InterruptedException` from `send` | Calling thread interrupted while waiting | Propagate/restore per contract; review cancellation flow |
| `CompletionException` / `ExecutionException` from future | Wraps asynchronous operation exception | Inspect `getCause()` and classify root cause |
| HTTP `3xx` | Server requests redirection | Check `Location` and redirect policy |
| HTTP `401`/`403` | Authentication/authorization failed | Check token, permissions, and policy |
| HTTP `429` | Server enforces rate limiting | Evaluate `Retry-After` and backoff |
| HTTP `502`/`503`/`504` | Temporary gateway/service failure per HTTP semantics | Evaluate conditional retry, proxy/gateway, and idempotency |

`HttpTimeoutException` is a kind of `IOException`; placing `catch (IOException)` before `catch (HttpTimeoutException)` prevents the specialized timeout branch from ever running. Similarly, catch `HttpConnectTimeoutException` **before** `HttpTimeoutException` if you want a distinct message for connection timeouts.

### Do Not Infer Root Cause from One Exception Alone

For example, HTTP `504` is a **server/gateway response code**, not an `HttpTimeoutException` generated by Java's HTTP client. The two cases require different handling even though both involve “timeout” in name/meaning.

An `IOException` while reading a streaming body can also arise **after `HttpResponse` has already returned**. If a system only counts errors on `send`, body-reading failures will be missed.

## 19. Observing Performance and Connection Lifecycle

For each request, telemetry should answer:

1. Which **service/route** was called (without logging queries containing sensitive data)?
2. What status code was returned, and did a redirect go to another origin?
3. How much time was spent across the full request/body/parsing from the application's perspective?
4. Were there connect timeouts, request timeouts, cancellations, TLS, or proxy errors?
5. Were there retries, how many, and did retries exceed the deadline?
6. How many requests are currently in flight and how many streaming bodies remain unclosed?

Measure elapsed time with a monotonic clock:

```java
long started = System.nanoTime();

try {
    HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());
    System.out.println("HTTP status: " + response.statusCode());
} finally {
    long elapsedNanos = System.nanoTime() - started;
    System.out.println("Elapsed ms: "
            + elapsedNanos / 1_000_000.0);
}
```

This snippet measures time around `send`, **excluding** downstream business processing. With `ofInputStream` or `ofLines`, also measure time spent reading/closing the stream to capture end-to-end latency.

You can inspect `response.version()`, `response.uri()`, and `response.previousResponse()` to diagnose protocol/redirects. However, internal connection-pool details are not all exposed as standard metrics via public APIs. Never deduce solely from sharing an `HttpClient` that every request reused the exact same socket.

### Termination Limits Must Belong to Both Telemetry and Shutdown

If `close()` is called on a client while a streaming body request was forgotten unclosed by the caller, shutdown can hang. Detect open requests, body-reading duration, and cleanup errors. A sound operational strategy ties ownership of requests, clients, and response streams to explicit scopes (application, request, or job).

## 20. Configuration Template for an Application HTTP Integration

When calling an external API under a specific contract, start from these decisions:

| Config Area | Suggested Responsibility |
|---|---|
| Client instance | Shared across requests with the same proxy/TLS/redirect policy |
| Connect timeout | Bounds new connection establishment only; pick based on network and SLA |
| Request timeout | Bounds execution of each request; does not replace retry workflow deadline |
| Redirects | Prefer `NEVER` for sensitive APIs; use `NORMAL` intentionally for trusted endpoints |
| Proxy | Explicitly choose default selector, explicit proxy, or `NO_PROXY` |
| TLS | Keep certificate/hostname verification enabled; manage truststore and credentials |
| BodyHandler | Choose `ofString` for small payloads, streaming/file for large payloads |
| Concurrency | Cap according to downstream capacity, not just thread count |
| Retries | Cap attempts; consider idempotency, backoff/jitter, and overall deadline |
| Shutdown | Close client on service stop; close all streaming bodies before shutdown |
| Observability | Measure status, duration, exceptions, redirects, retries, and unreleased resources |

A client bound to a specific service can have explicit configuration:

```java
HttpClient apiClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .version(HttpClient.Version.HTTP_2)
        .build();
```

Each request carries its own limit:

```java
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.com/v1/resources"))
        .timeout(Duration.ofSeconds(8))
        .header("Accept", "application/json")
        .GET()
        .build();
```

In real deployments using these settings, do not copy example values and treat them as universally optimal. `3s`/`8s` are **illustrative only**, and should be chosen based on latency distributions, SLAs, proxies, and overall business deadlines.

## 21. Common Mistakes

### 21.1. Setting Only `connectTimeout` and Calling It “Request Timeout”

If the server opens the connection but responds slowly, `connectTimeout` does not bound the full request. Set `HttpRequest.timeout` and an appropriate business deadline.

### 21.2. Assuming Redirects Are Enabled Automatically

The default is `Redirect.NEVER`. A `302` is not automatically a transport error; inspect status/`Location` or configure `followRedirects` as needed.

### 21.3. Choosing `Redirect.ALWAYS` Without Security Checks

`ALWAYS` can allow HTTPS to downgrade to HTTP. `NORMAL` prevents downgrades but is not a trusted-host allowlist. For confidential APIs or untrusted URLs, enforce an appropriate redirect policy.

### 21.4. Resending POST on Timeout Without Verifying State

The server may have processed the request even though the client received no response. Use an idempotency key or proper deduplication/status-lookup protocol.

### 21.5. Assuming No Proxy Configuration Means Direct Connection

The JDK HTTP client may use the default `ProxySelector`. When a direct connection is mandatory, configure `HttpClient.Builder.NO_PROXY` explicitly.

### 21.6. Creating a New `HttpClient` per Request

Loses connection pool reuse and adds overhead. Manage the client at service/application scope.

### 21.7. Not Reading/Closing Streaming Bodies

`ofInputStream`, `ofLines`, and `ofPublisher` require the consumer to manage the body; forgetting can hold requests open and block `close()`/pool reuse.

### 21.8. Thinking `close()` Immediately Aborts Every Request

`close()` performs orderly shutdown and may **wait**. If a time-bounded shutdown policy is needed, use `shutdown`, `awaitTermination`, and `shutdownNow` per contract.

### 21.9. Treating `orTimeout` as Guaranteed Server-Side Cancellation

A future expiring does not prove the server did not process the request. `HttpRequest.timeout` and `sendAsync` cancellation are distinct mechanisms; cancellation remains best effort.

### 21.10. Failing to Bound Body Size or Concurrency

`ofString`/`ofByteArray` can buffer huge bodies in memory; HTTP/2 multiplexing or virtual threads do not automatically cap load on downstream services.

### 21.11. Ignoring `4xx`/`5xx` Statuses

`send` can still return a normal `HttpResponse` when the server replies with an error. Check `statusCode()` before treating the payload as a successful result.

### 21.12. Disabling TLS to Work Around Proxy Errors

That is an unsafe fix. Configure certificates, truststores, proxy tunneling, and hostnames properly under approved configuration.

## 22. Pre-Deployment Testing Matrix

| Scenario | How to Generate Test Data | What Must Be Verified |
|---|---|---|
| Normal GET | `HttpServer` returns `200` | Accurate status/body, request completes |
| `302` redirect with `NEVER` | Server returns `Location` | Client returns `302`, does not auto-follow |
| `302` redirect with `NORMAL` | `Location: /ok` | Client follows to `/ok` and returns `200` |
| HTTPS → HTTP redirect | Controlled HTTPS test environment | `NORMAL` does not downgrade automatically |
| Server returns headers/body slowly | `/slow` route | `HttpRequest.timeout` triggers `HttpTimeoutException` |
| Connect timeout | Controlled network environment with hanging connection | May produce `HttpConnectTimeoutException`; do not use a “closed port” to reliably simulate timeout |
| Broken or disconnected proxy | Test proxy | Proxy config error recorded, no credentials leaked |
| Default proxy enabled | Test machine configured with proxy | Compare against `HttpClient.Builder.NO_PROXY` |
| `BodyHandlers.ofInputStream` | Server sends chunked/multi-part body | Caller reads/closes stream, resources released |
| Client closed after request | `try`-with-resources | No abandoned streaming bodies or hung shutdown |
| `POST` request times out after server processes it | Stateful test endpoint | Does not auto-retry causing duplicate side effects |
| Burst of concurrent requests | Many requests to test server | Concurrency limits, timeouts, and resources behave properly |
| HTTP/2/HTTP/3 where supported | Protocol-capable endpoint | Record actual `response.version()`, do not infer from preferred version |

For **connect timeout**, real networks may refuse immediately, fail DNS, or throw another exception before the timeout expires. Reliable testing requires controlled network simulation; do not write unit tests hitting arbitrary Internet addresses expecting `HttpConnectTimeoutException` deterministically.

You can extend `HttpPolicyDemo` from section 3 by adding a `Redirect.NEVER` client to inspect `302`, or adding an `/error` route returning `503` to confirm the code does not throw `IOException` solely due to an error status.

## 23. Practice Exercises

**Exercise 1 — Two timeouts.** Write an `HttpClient` with a 2-second connect timeout and two sequential requests with 1-second and 5-second timeouts. Explain when connect timeout has no effect because the pool reuses a connection.

**Exercise 2 — Redirect policy.** Using a localhost server, create `/a` and `/b` routes with `302 Location`. Run with both `NEVER` and `NORMAL` clients; compare `statusCode()`, `uri()`, and `previousResponse()`.

**Exercise 3 — Safe redirects.** Write a helper accepting `Location` that allows only `https` scheme and hosts on an allowlist. Enforce a 3-hop redirect limit and do not forward `Authorization` when the origin changes.

**Exercise 4 — Proxies.** Create two `HttpClient` instances: one using `ProxySelector.of(...)` and one using `HttpClient.Builder.NO_PROXY`. Explain why `client.proxy().isEmpty()` does not mean no default proxy exists.

**Exercise 5 — Body streams.** Use `BodyHandlers.ofInputStream()` to read a large response incrementally and close the stream in `try`-with-resources. Bound total bytes; do not load the whole file into a `String`.

**Exercise 6 — Timeout + cancellation.** Issue an async request to `/slow`, call `future.get(timeout, unit)`, then `cancel(true)` on timeout. Explain why the server might still finish processing.

**Exercise 7 — Safe retries.** Design up to 3 retries for an idempotent `GET` endpoint returning `503`, with backoff and an overall deadline. Do not apply this same policy unconditionally to a transaction-creating `POST`.

**Exercise 8 — Connection management.** Write a service sharing one `HttpClient`, issuing many small requests, then performing a bounded shutdown. Verify why creating a new client per call is inferior.

**Exercise 9 — Load control.** Wrap `HttpClient` with a `Semaphore` capping 10 concurrent requests. Switch `BodyHandler` to streaming and ensure the permit is released only after the body has been closed/consumed.

## 24. Code Review Checklist

- [ ] Are `connectTimeout` and `HttpRequest.timeout` properly distinguished?
- [ ] Is there an overall deadline for retry/workflow rather than only per-request timeouts?
- [ ] Are `HttpConnectTimeoutException` and `HttpTimeoutException` caught in the right order?
- [ ] Is the redirect policy explicit, including HTTPS → HTTP and cross-origin cases?
- [ ] Are POST/credentials/idempotency handled across redirects and retries?
- [ ] Is default proxy, explicit proxy, or `NO_PROXY` chosen intentionally?
- [ ] Are proxy and origin credentials separated and omitted from logs?
- [ ] Is the HTTP client reused to benefit from connection pooling?
- [ ] Is the actual protocol observed via `response.version()` when it matters?
- [ ] Does `BodyHandler` fit the payload size and are all streaming bodies closed?
- [ ] Is it understood that `close()` can wait and `shutdownNow()` is best effort?
- [ ] Are concurrent requests, retries, and response sizes bounded?
- [ ] Are HTTP statuses checked without confusing `5xx` with Java exceptions?
- [ ] Are metrics/traces collected for duration, timeouts, redirects, proxy, and cancellation?
- [ ] Has the code been tested with localhost, real proxy/TLS environments, and controlled network failures?

## 25. Official References

- [Java SE 27 — `HttpClient`](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.html): client design, connection pooling, protocol versions, sync/async, `close`/`shutdown`.
- [Java SE 27 — `HttpClient.Builder`](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): `connectTimeout`, `followRedirects`, `proxy`, `NO_PROXY`, TLS, and client configuration.
- [Java SE 27 — `HttpRequest.Builder`](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): `timeout`, method, URI, and request headers.
- [Java SE 27 — `HttpClient.Redirect`](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.Redirect.html): `NEVER`, `NORMAL`, `ALWAYS`, and method changes during auto-redirect.
- [Java SE 27 — `HttpClient.Version`](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.Version.html): `HTTP_1_1`, `HTTP_2`, `HTTP_3` values.
- [Java SE 27 — `HttpResponse`](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpResponse.html): status, headers, `uri`, `previousResponse`, `version`.
- [Java SE 27 — `HttpResponse.BodyHandlers`](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): streaming, file downloads, discarding bodies, and lifecycles.
- [Java SE 27 — `ProxySelector`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/ProxySelector.html): default proxy, `of`, `select`, `connectFailed`.
- [Java SE 27 — `HttpTimeoutException`](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpTimeoutException.html) and [`HttpConnectTimeoutException`](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpConnectTimeoutException.html): distinguishing timeout types.
- [JDK 27 — `HttpServer`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): HTTP server for localhost examples and integration tests.
- [JEP 321 — HTTP Client (Standard)](https://openjdk.org/jeps/321): rationale and architecture of the modern HTTP Client API, stable since Java 11.

**Conclusion:** A reliable HTTP integration in Java 27 requires **accurate timeouts per phase**, **security-validated redirects**, **transparent proxy configuration**, **reused `HttpClient` instances**, and **properly closed response bodies and clients**. `connectTimeout` does not replace request timeout; timeout or cancellation does not guarantee the server has not processed the request; the HTTP client manages its connection pool without automatically limiting business load. Adding an overall deadline, idempotency, concurrency bounds, proper TLS configuration, and failure testing enables stable HTTP operation beyond simple happy paths.
