# `HttpClient`, `HttpRequest`, and `HttpResponse` in Java 27

In the **Networking and HTTP** chapter, Java applications frequently call REST APIs, send JSON payloads, download files, check service status, or integrate with external systems. Since Java 11, the **`java.net.http`** module provides the modern HTTP Client API with three central types: **`HttpClient`**, **`HttpRequest`**, and **`HttpResponse<T>`**. These APIs remain supported in **Java 27** and are the standard choice when specialized features of a third-party HTTP library are not required.

Mental model:

```text
                  Shared configuration
                 +--------------------+
                 |     HttpClient     |
                 | timeout/connect    |
                 | HTTP version       |
                 | proxy/redirect/TLS |
                 +----------+---------+
                            |
         HttpRequest        | send / sendAsync         HttpResponse<T>
   +------------------+     |                    +-----------------------+
   | URI, method       +-----+---- HTTP --------> | statusCode(), version()|
   | headers, body     |                          | headers(), body()     |
   | request timeout   |                          | request(), uri()      |
   +------------------+                          +-----------------------+
         BodyPublisher                                    BodyHandler<T>
         (outbound data)                                  (how body is received)
```

`HttpClient` manages configuration and reusable connections; `HttpRequest` describes **a single HTTP request**; and `HttpResponse<T>` holds status, headers, and received data typed as `T` determined by the **response body handler**.

> Scope: this lesson focuses on the Java 27 **HTTP client**, not writing an HTTP server. All examples avoid deprecated APIs, do not use `HttpURLConnection` as the default approach, and do not assume public endpoints are always reachable. The integration example at the end runs against a local HTTP server so it can be tested without Internet access.

## 1. Module Setup and Imports

If a project uses the Java Platform Module System (JPMS), the module using HTTP Client declares:

```java
module com.example.app {
    requires java.net.http;
}
```

In a regular classpath application, import the classes directly:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
```

Commonly used APIs:

| API | Responsibility |
| --- | --- |
| `HttpClient` | Sends requests, manages configuration, connection sessions, and client lifecycle |
| `HttpClient.Builder` | Sets connect timeout, redirects, proxy, authenticator, version, executor |
| `HttpRequest` | Immutable request object after `build()` |
| `HttpRequest.Builder` | Sets URI, method, headers, request timeout, body |
| `HttpRequest.BodyPublishers` | Converts data into request body content |
| `HttpResponse<T>` | Result containing status, headers, version, URI, request, body |
| `HttpResponse.BodyHandlers` | Chooses how to read the body: `String`, `byte[]`, file, stream, `Void`, etc. |
| `HttpHeaders` | Accesses HTTP response headers |
| `HttpTimeoutException` | Request timeout error |
| `HttpConnectTimeoutException` | Connection establishment timeout error |

`java.net.http` is a built-in module in modern Java JDKs. It is an **HTTP client API**, not a library for mapping JSON into records; if general JSON parsing/generation is needed, pick a JSON library suited to the project.

## 2. Simplest Example: Sending a GET Request and Reading the Body

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class GetExample {
    public static void main(String[] args) throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://example.com/"))
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

        try (HttpClient client = HttpClient.newHttpClient()) {
            HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
            );

            System.out.println("Status: " + response.statusCode());
            System.out.println("Version: " + response.version());
            System.out.println(response.body());
        }
    }
}
```

This example illustrates API usage and **does not depend** on the content structure of `example.com`. Actual access requires DNS, networking, a valid TLS certificate, and an available endpoint.

**Execution flow:**

1. `HttpRequest.newBuilder()` creates a mutable builder.
2. `.uri(...)`, `.timeout(...)`, `.GET()` configure the request.
3. `.build()` creates an immutable `HttpRequest`.
4. `client.send(request, BodyHandlers.ofString(...))` executes synchronously.
5. `HttpResponse<String>` provides status, headers, and a `String` body.
6. `HttpClient.close()` is invoked when exiting `try-with-resources`.

**Important:** `send()` *does not* automatically throw an exception simply because the server returns `404`, `429`, or `500`. Those are valid HTTP responses; to treat them as business failures, inspect `response.statusCode()`.

## 3. `HttpClient`: Configuration and Reuse

An explicitly configured client:

```java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(3))
    .followRedirects(HttpClient.Redirect.NORMAL)
    .version(HttpClient.Version.HTTP_2)
    .build();
```

Once built, a client is **immutable** in configuration and can be used to send multiple requests, including from multiple threads. It can maintain a connection pool to reuse connections.

### 3.1. Avoid Creating a New Client per Request Unnecessarily

**Poor design for a service making repeated API calls:**

```java
// Do not create a new client and abandon it on every call:
HttpClient client = HttpClient.newHttpClient();
client.send(request, HttpResponse.BodyHandlers.ofString());
```

Repeatedly creating clients reduces connection reuse opportunities and can increase retained runtime resources. Manage a client according to the **component or service lifecycle**—for example, an object owning a client across many requests and closing it at shutdown.

Conversely, a small program making a few requests before exiting can place the client in `try-with-resources`. There is no rule requiring a single client for the entire JVM: services needing different proxies, credentials, cookie policies, or trust configurations can use separate clients.

### 3.2. Common Configuration Options

| Configuration | Effect | Notes |
| --- | --- | --- |
| `connectTimeout(Duration)` | Time limit to establish a new connection | Not a limit on total request duration |
| `followRedirects(policy)` | Whether to follow HTTP redirects automatically | Does not follow redirects by default |
| `version(version)` | Preferred protocol version | Does not guarantee the actual version negotiated |
| `proxy(ProxySelector)` | How proxies are selected for requests | Depends on network and configuration |
| `authenticator(Authenticator)` | Supports HTTP/proxy authentication per implementation | Not a mechanism for all OAuth flows |
| `cookieHandler(CookieHandler)` | Policy for storing/sending cookies | Consider state sharing across users |
| `sslContext(SSLContext)` | TLS context | Keep certificate/hostname verification secure |
| `executor(Executor)` | Executor for internal asynchronous tasks | Lifecycle of supplied executor must be managed |

Running in multi-user/multi-tenant environments requires special attention to cookies, proxies, and credentials of a shared client: a stateful client must be scoped to its proper trust boundary.

## 4. `HttpRequest`: URI, Method, and Immutability

`HttpRequest` is created via a builder:

```java
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.com/items")
    )
    .header("Accept", "application/json")
    .timeout(Duration.ofSeconds(10))
    .GET()
    .build();
```

Once built via `build()`, **the request object is immutable** and can be sent multiple times if its components—especially the request-body publisher—support reuse. The builder is **mutable** and should not be shared across threads without synchronization.

### 4.1. HTTP Methods

| Method | How to Build |
| --- | --- |
| GET | `.GET()` or default if no other method is set |
| HEAD | `.HEAD()` |
| POST | `.POST(BodyPublisher)` |
| PUT | `.PUT(BodyPublisher)` |
| DELETE | `.DELETE()` |
| Other method per protocol/implementation | `.method("PATCH", BodyPublishers.ofString(...))` |

PATCH example:

```java
HttpRequest patch = HttpRequest.newBuilder(
        URI.create("https://api.example.com/items/42")
    )
    .header("Content-Type", "application/json; charset=UTF-8")
    .method(
        "PATCH",
        HttpRequest.BodyPublishers.ofString(
            "{\"enabled\":true}",
            StandardCharsets.UTF_8
        )
    )
    .build();
```

This is a fixed JSON payload for illustration only. **Never concatenate untrusted data directly into JSON**: use a serializer with proper escaping, validation, and size limits.

### 4.2. `header` and `setHeader`

```java
var builder = HttpRequest.newBuilder(
    URI.create("https://api.example.com/items")
);

builder.header("Accept", "application/json");
builder.header("Accept", "text/plain"); // Appends another value
builder.setHeader("Accept", "application/json"); // Replaces previous values
```

`header(name, value)` **adds** a value; `setHeader(name, value)` **replaces** any previously set values for that header name.

Not every HTTP header can be set arbitrarily; the implementation may restrict `Content-Length`, connection-control headers, or other special headers. `BodyPublisher` supplies information so the client can manage body-transfer headers.

### 4.3. Encoding Query Parameters

Do not build URIs by concatenating unencoded user input directly:

```java
// Risk: q contains characters like &, #, spaces...
// URI.create("https://api.example.com/search?q=" + userQuery)
```

For a **query parameter**:

```java
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

String userQuery = "Java HTTP & virtual threads";
String encoded = URLEncoder.encode(
    userQuery, StandardCharsets.UTF_8
);

URI uri = URI.create(
    "https://api.example.com/search?q=" + encoded
);
```

`URLEncoder` applies `application/x-www-form-urlencoded` encoding, appropriate for many query/form values but **not a general-purpose encoder for path segments**. When constructing URLs from multiple components, use appropriate URI/URL APIs or a URI builder library with clear semantics.

For endpoints derived from untrusted input, encoding **does not replace** scheme, hostname/IP, and network access checks to prevent SSRF.

## 5. `BodyPublisher`: How Request Data Is Sent

`HttpRequest.BodyPublisher` describes the byte source of a request body. Common factories live in `HttpRequest.BodyPublishers`.

| Factory | Suitable For |
| --- | --- |
| `noBody()` | Requests with no body |
| `ofString(text, charset)` | Text, already-serialized JSON |
| `ofByteArray(bytes)` | In-memory binary data |
| `ofFile(path)` | Streaming outbound data from a file |
| `ofInputStream(supplier)` | Supplying an input stream per send attempt |
| `fromPublisher(...)` | Integrating data via Flow Publisher |
| `concat(...)` | Concatenating body publishers in order |

Example sending JSON:

```java
String json = "{\"name\":\"Java 27\",\"active\":true}";

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://api.example.com/courses"))
    .header("Content-Type", "application/json; charset=UTF-8")
    .header("Accept", "application/json")
    .POST(HttpRequest.BodyPublishers.ofString(
        json, StandardCharsets.UTF_8
    ))
    .timeout(Duration.ofSeconds(15))
    .build();
```

`Content-Type` informs the server of the request body format. `Accept` describes the response format the client prefers. The two headers serve distinct roles.

### 5.1. Sending a File Without Loading It All into the Heap

```java
import java.nio.file.Path;
import java.io.FileNotFoundException;

HttpRequest upload = HttpRequest.newBuilder()
    .uri(URI.create("https://api.example.com/upload"))
    .header("Content-Type", "application/octet-stream")
    .POST(HttpRequest.BodyPublishers.ofFile(
        Path.of("report.bin")
    ))
    .build();
```

`ofFile` provides a publisher backed by a file; errors creating or reading the file must be handled per contract (such as `FileNotFoundException` when the factory cannot open the file). Never assume an input file always exists or that the application is permitted to read it.

### 5.2. Watch Out for One-Shot Body Publishers

An `HttpRequest` can be sent multiple times, but repeatability of the **request body** depends on the publisher. With `ofInputStream(supplier)`, the supplier may be invoked to supply a stream per transmission; if the supplier keeps returning the **same** exhausted stream, resending will be unreliable.

This is especially important when designing **retries** or **redirects**: verify whether the publisher can replay the body accurately and whether the endpoint permits repeating the operation.

### 5.3. No Built-In JSON Object Mapper in This API

`BodyPublishers.ofString()` only knows how to send a **string**; it does not serialize a Java record to JSON automatically. Likewise, `BodyHandlers.ofString()` only returns a **string**; it does not parse it into a POJO/record.

```java
record User(int id, String name) { }

// Requires a JSON library to:
// User user = mapper.readValue(response.body(), User.class);
```

Select a JSON library fitting the project for serialization/deserialization; check sizes, validation, charsets, and schema versioning, and avoid logging sensitive data.

## 6. `HttpResponse<T>`: More Than Just `body()`

An HTTP response exposes:

```java
HttpResponse<String> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
);

int status = response.statusCode();
String body = response.body();
HttpHeaders headers = response.headers();
URI finalUri = response.uri();
HttpClient.Version actualVersion = response.version();
HttpRequest sentRequest = response.request();
```

Key methods:

| API | Meaning |
| --- | --- |
| `statusCode()` | HTTP status code such as 200, 404, 503 |
| `headers()` | Response headers, read-only |
| `body()` | Body result typed as `T` by the handler |
| `version()` | Actual HTTP version used |
| `uri()` | URI corresponding to the received response |
| `request()` | Request associated with the response |
| `previousResponse()` | Preceding response in a redirect chain, if any |
| `sslSession()` | TLS session details when available and provided |

### 6.1. Reading a Potentially Absent Header

```java
import java.util.Optional;

Optional<String> contentType =
    response.headers().firstValue("Content-Type");

String type = contentType.orElse("unknown");
```

Headers can appear multiple times; the `HttpHeaders` API supports reading a list of values when needed. Header names are case-insensitive during lookup per the API contract.

Do not assume the server always returns `Content-Type`, `Content-Length`, or `Retry-After`.

### 6.2. Checking HTTP Status Before Trusting Data

```java
int code = response.statusCode();

if (code >= 200 && code < 300) {
    System.out.println("Success");
} else if (code == 404) {
    System.out.println("Resource not found");
} else if (code == 429) {
    System.out.println("Rate limited");
} else {
    System.out.println("HTTP error: " + code);
}
```

`2xx` codes generally signify HTTP-level success, though business results may still need schema validation. Some APIs return `202 Accepted` when work is still pending; `204 No Content` carries no response body to parse.

**Do not assume `send()` throws an exception for `4xx`/`5xx`.** In most client APIs, receiving a complete HTTP response succeeds at the transport layer; the application must classify business failures itself.

## 7. `BodyHandler<T>` Determines the Type and Lifecycle of the Response Body

Every `send()` or `sendAsync()` call requires a `BodyHandler<T>`:

```java
HttpResponse<String> text = client.send(
    request, HttpResponse.BodyHandlers.ofString()
);

HttpResponse<byte[]> binary = client.send(
    request, HttpResponse.BodyHandlers.ofByteArray()
);

HttpResponse<Void> ignored = client.send(
    request, HttpResponse.BodyHandlers.discarding()
);
```

Selection table:

| Handler | Return Type `T` | Suitable For |
| --- | --- | --- |
| `ofString()` / `ofString(charset)` | `String` | Moderately sized text responses |
| `ofByteArray()` | `byte[]` | Small/medium binary payloads |
| `ofFile(path)` | `Path` | Writing body directly to a file |
| `ofInputStream()` | `InputStream` | Incremental reading, avoiding full materialization |
| `ofLines()` | `Stream<String>` | Line-by-line response processing |
| `discarding()` | `Void` | When body content is not needed |
| `ofPublisher()` | `Flow.Publisher<List<ByteBuffer>>` | Complex reactive/backpressure pipelines |
| `limiting(handler, maxBytes)` | Same as inner handler | Limiting body bytes delivered to subscriber |

### 7.1. `ofString()` and `ofByteArray()` Have Memory Costs

Both generally materialize the full response body before returning the final result to the caller. For large payloads or untrusted servers, use streaming, size limits, or file downloads rather than buffering everything in heap.

**Java 27 includes `BodyHandlers.limiting`** (introduced in Java 25), which bounds the number of bytes forwarded to an inner handler:

```java
var safeHandler = HttpResponse.BodyHandlers.limiting(
    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8),
    1_048_576L
);

HttpResponse<String> response = client.send(request, safeHandler);
```

If received bytes exceed the limit, the downstream subscriber receives an `IOException` and the upstream subscription is cancelled. For compressed/chunked responses, understand the byte count seen by the handler and actual decoding layers; do not treat this as a silver bullet against decompression bombs or deeply nested JSON.

### 7.2. `ofFile(path)` and Writing HTTP Errors to Disk

```java
HttpResponse<Path> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofFile(Path.of("download.bin"))
);
```

The `ofFile` handler writes the **response body** to disk without rejecting `404` or `500` statuses. If the server sends an HTML error page, that error page can end up saved as `download.bin`.

In real applications:
- Validate `statusCode`, `Content-Type`, and length where appropriate.
- Use an application-controlled target path.
- Consider writing to a temporary file and renaming after successful validation.
- Never use a filename from an untrusted response header without path-traversal and overwrite checks.

### 7.3. `ofInputStream()`: Must Be Closed or Drained

```java
import java.io.InputStream;

HttpResponse<InputStream> response = client.send(
    request, HttpResponse.BodyHandlers.ofInputStream()
);

try (InputStream body = response.body()) {
    byte[] prefix = body.readNBytes(256);
    System.out.println("Read " + prefix.length + " bytes");
}
```

With this handler, `HttpResponse` may become available **before the entire body arrives**. The caller must close the stream, read it to completion, or cancel explicitly per contract to release resources and allow the HTTP exchange to finish.

Do not let `InputStream` escape its scope without an assigned owner. A closing client can stall waiting on unconsumed/unclosed streaming bodies.

### 7.4. `ofLines()` Also Has a Lifecycle

```java
HttpResponse<java.util.stream.Stream<String>> response =
    client.send(request, HttpResponse.BodyHandlers.ofLines());

try (var lines = response.body()) {
    lines.limit(10).forEach(System.out::println);
}
```

`limit(10)` may not consume the entire HTTP response. `try-with-resources` closes the stream on scope exit, preventing leaked connections or response bodies. Do not call `ofLines()` with a short-circuiting terminal operation while forgetting to close the stream source.

## 8. Asynchronous Requests with `sendAsync()`

`sendAsync()` returns a `CompletableFuture<HttpResponse<T>>` instead of blocking the calling thread until the response arrives.

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<HttpResponse<String>> pending =
    client.sendAsync(
        request,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
    );

CompletableFuture<String> result = pending.thenApply(response -> {
    if (response.statusCode() != 200) {
        throw new IllegalStateException(
            "Unexpected HTTP status: " + response.statusCode()
        );
    }
    return response.body();
});

String value = result.join();
```

`join()` **blocks until the future completes** and may throw `CompletionException` if the pipeline fails. In an async service, you can return the `CompletableFuture` upward instead of calling `join()` immediately.

### 8.1. Handling Asynchronous Errors

```java
var future = client.sendAsync(
    request,
    HttpResponse.BodyHandlers.ofString()
).handle((response, error) -> {
    if (error != null) {
        return "Transport error: " + error.getClass().getSimpleName();
    }
    return "HTTP " + response.statusCode();
});
```

`handle` runs for both success and failure. In production, do not return only a generic string: distinguish network/timeout errors, HTTP statuses, and parse or business-logic errors while retaining causes for controlled logging.

### 8.2. Firing Multiple Requests Concurrently

```java
HttpRequest a = HttpRequest.newBuilder(
    URI.create("https://api.example.com/a")
).GET().build();

HttpRequest b = HttpRequest.newBuilder(
    URI.create("https://api.example.com/b")
).GET().build();

var fa = client.sendAsync(a, HttpResponse.BodyHandlers.ofString());
var fb = client.sendAsync(b, HttpResponse.BodyHandlers.ofString());

CompletableFuture<Void> both = CompletableFuture.allOf(fa, fb);

// Retrieve results only after both futures complete.
both.join();
System.out.println(fa.join().statusCode());
System.out.println(fb.join().statusCode());
```

Advantage: requests can overlap I/O wait times. However, too many concurrent requests can overload the server, proxy, or client itself. Enforce a **concurrency limit** and appropriate timeout/retry policies in real systems.

### 8.3. Async Does Not Mean “No Resource Concerns”

When using streaming bodies or publishers, the response exchange still has its own lifecycle. Cancelling a future **attempts** cancellation, but does not guarantee the server has not processed the request or that all resources close instantaneously. `CompletableFuture.orTimeout(...)` only sets a deadline on the **future**, not a full replacement for HTTP request timeouts and resource cleanup.

## 9. Synchronous `send()`: Fits Virtual Threads Well

`HttpClient.send()` is a **blocking** call by contract. On virtual threads, readable sequential code can suit workloads with many I/O tasks:

```java
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<Integer> task = executor.submit(() -> {
        HttpResponse<Void> response = client.send(
            request,
            HttpResponse.BodyHandlers.discarding()
        );
        return response.statusCode();
    });

    System.out.println(task.get());
}
```

Here, `client` should be managed in a broader scope if shared across many tasks. **Virtual threads do not make network latency disappear**, do not increase bandwidth, and do not replace timeouts or concurrency limits. Choosing `send()` on virtual threads vs. `sendAsync()` depends on application architecture, error handling, and task structure.

## 10. Connect Timeout and Request Timeout Differ

Two APIs cap different phases:

```java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(3))
    .build();

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://api.example.com/items"))
    .timeout(Duration.ofSeconds(12))
    .GET()
    .build();
```

| Type | Where Configured? | Interpretation |
| --- | --- | --- |
| Connection timeout | `HttpClient.Builder.connectTimeout` | Bounds establishing a **new connection** |
| Request timeout | `HttpRequest.Builder.timeout` | Bounds request duration per API contract |
| End-to-end business deadline | Application-defined | Covers retries, queue wait, parsing, downstream stages... |

In Java 27, request timeout applies from execution start at least until `HttpResponse` is constructed; **the default JDK implementation extends the timer until the body subscriber completes** if applicable. Still, with `ofInputStream()` or streaming handlers, caller-driven body consumption has its own lifecycle and must manage reading/closing/cancelling explicitly.

If no request timeout is configured, do not assume the request will stop promptly on its own. Durations must be positive; `Duration.ZERO` or negative values are invalid on the builder.

### 10.1. Catching Synchronous Timeout Errors

```java
import java.io.IOException;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpTimeoutException;

try {
    HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString()
    );
    System.out.println(response.statusCode());
} catch (HttpConnectTimeoutException ex) {
    System.err.println("Connection timed out");
} catch (HttpTimeoutException ex) {
    System.err.println("HTTP request timed out");
} catch (IOException ex) {
    System.err.println("Network/IO error");
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    System.err.println("Request interrupted");
}
```

`HttpConnectTimeoutException` is a specialized subtype of `HttpTimeoutException`; therefore catch the specific class **before** the parent class. If a method must respect interruption, restore the interrupt flag or propagate the exception at the right boundary.

## 11. Redirects: `NEVER`, `NORMAL`, `ALWAYS`

Configure when building the client:

```java
HttpClient client = HttpClient.newBuilder()
    .followRedirects(HttpClient.Redirect.NORMAL)
    .build();
```

Main policies:

| Value | Meaning |
| --- | --- |
| `NEVER` | Do not follow redirects automatically; the default choice |
| `NORMAL` | Allows redirects with restrictions, notably no automatic HTTPS-to-HTTP downgrade |
| `ALWAYS` | Follows redirects more broadly, even across transitions unsuitable for some security requirements |

Do not pick `ALWAYS` just so “every URL works.” In services handling untrusted URLs, redirects can steer requests to unexpected hosts/IPs (SSRF) or alter where sensitive information is sent. Redirect policies must pair with destination, scheme, credential propagation, and trust boundary checks.

### 11.1. Redirects Can Change URI and Method

```java
System.out.println(response.uri());
System.out.println(response.request().uri());
```

Redirect paths and method/body changes depend on the HTTP code (301/302/303/307/308), client, and protocol. **Never assume POST is always replayed with its body intact** across all redirects. For sensitive operations, auto-follow redirects only when you understand the server contract; you can set `NEVER` and handle 3xx responses explicitly under controlled logic.

## 12. HTTP/1.1, HTTP/2, and HTTP/3 in Java 27

The modern `HttpClient` API supports these versions:

```java
HttpClient.Version.HTTP_1_1
HttpClient.Version.HTTP_2
HttpClient.Version.HTTP_3
```

**HTTP/3 appeared in Java SE 26 and remains supported in Java 27.** Do not rely on older guides mentioning only HTTP/1.1 and HTTP/2 when studying Java 27.

Select a **preferred version** for the client:

```java
HttpClient client = HttpClient.newBuilder()
    .version(HttpClient.Version.HTTP_2)
    .build();
```

Or for an individual request:

```java
HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://example.com/"))
    .version(HttpClient.Version.HTTP_3)
    .GET()
    .build();
```

**Preferred version does not guarantee actual version.** Inspect:

```java
HttpClient.Version used = response.version();
System.out.println("Negotiated: " + used);
```

HTTP/2 may require TLS ALPN or an upgrade mechanism depending on HTTPS/HTTP and proxies. HTTP/3 is not selected by default; to use it, you must configure HTTP/3 as preferred. With the default JDK implementation, HTTP/3 is used only over **HTTPS** and is not used when a request traverses a selected proxy; actual version negotiated depends on server/discovery/TLS and network conditions.

If an HTTP/3 configuration is unsupported by the implementation, `UnsupportedProtocolVersionException` may occur under conditions described in the API. Never build logic assuming every server supports HTTP/3.

### 12.1. HTTP/3 Configuration Hints Are Advanced Knowledge

Java 27 includes `HttpOption.H3_DISCOVERY` and `HttpRequest.Builder.setOption(...)` to supply **hints** on how to discover HTTP/3. Hints are not commands guaranteeing the server uses a specific transport.

In most applications, start with HTTP/2 or the default, inspect `response.version()`, and tune HTTP/3 only when performance/protocol requirements call for it and proper test infrastructure exists.

## 13. TLS, Certificates, and Authentication

`https://` uses TLS, and `HttpClient` can use SSL/TLS configuration supplied via `sslContext`/`sslParameters`.

**Never implement “trust all certificates,” disable hostname verification, or trust arbitrary certificates just to make requests succeed.** Such workarounds expose the application to man-in-the-middle attacks and are not valid operational guidance for Java 27.

If a system uses a private CA, configure a truststore or `SSLContext` according to organizational policy. Always test certificate validity, hostnames, and expiration.

### 13.1. Bearer Tokens

```java
String token = obtainTokenSecurely();

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://api.example.com/private"))
    .header("Authorization", "Bearer " + token)
    .header("Accept", "application/json")
    .GET()
    .build();
```

`obtainTokenSecurely()` represents a secrets and token management system; never hardcode tokens in source code or logs.

If using `Authenticator` for HTTP authentication, understand which schemes the implementation supports and the boundary between HTTP/proxy authentication and OAuth/OIDC token workflows. Never assume `Authenticator` refreshes OAuth access tokens automatically.

### 13.2. CookieHandler and Shared State

You can configure a `CookieManager`:

```java
import java.net.CookieManager;
import java.net.CookiePolicy;

CookieManager cookies = new CookieManager(
    null, CookiePolicy.ACCEPT_ORIGINAL_SERVER
);

HttpClient client = HttpClient.newBuilder()
    .cookieHandler(cookies)
    .build();
```

Cookies are stored according to policy and can create **shared session state**. A shared `HttpClient` serving multiple users on a server must define clear cookie-isolation policies; do not mix user A's and user B's sessions in one unpartitioned cookie store.

## 14. Distinguishing Network Errors, HTTP Errors, and Data Errors

Three error categories require distinct handling:

| Group | Examples | Handling |
| --- | --- | --- |
| Transport | DNS failure, connection reset, TLS handshake failure, timeout | Catch `IOException` and subtypes; inspect cause |
| HTTP status | 400, 401, 404, 429, 500, 503 | `HttpResponse` exists; inspect `statusCode()` |
| Data/application | Invalid JSON schema, missing fields, invalid payload | Validate/parse at the application layer |

A concise adapter:

```java
import java.io.IOException;
import java.net.http.HttpResponse;

static String requireSuccess(HttpResponse<String> response)
        throws IOException {
    int status = response.statusCode();

    if (status < 200 || status >= 300) {
        throw new IOException("Unexpected HTTP status: " + status);
    }

    return response.body();
}
```

This example intentionally **omits the response body from the error**, because the body may contain sensitive or huge data. In applications needing finer 4xx/5xx classification, use exceptions carrying status code and correlation ID, limit logging, and avoid leaking secrets.

### 14.1. `InterruptedException` Is Not an HTTP Status Error

If a thread is interrupted while `send()` is waiting, the default JDK implementation attempts to cancel the exchange, but **does not guarantee the server has not already processed the request**. A POST may have executed on the server before the local client detects the interruption.

Do not automatically retry side-effecting requests solely because `InterruptedException` or a timeout occurred. Use an idempotency key or a business-state verification mechanism.

## 15. Retries, Timeouts, and Idempotency: Application-Layer Design

A sound retry mechanism must consider simultaneously:

1. Request method and **true idempotency** of the endpoint.
2. Error category: timeout, `IOException`, status `429`/`503`, etc.
3. **Maximum retry attempts** and overall deadline.
4. Exponential backoff and jitter so clients do not retry simultaneously.
5. `Retry-After` if provided by the API and permitted by the application.
6. Body publisher replayability and payload consistency.
7. Concurrency quotas and circuit breakers during prolonged backend failures.

Never place every `IOException` into an infinite loop. With a resource-creating `POST`, resending can create **duplicate records** if the earlier request was processed on the server but the response was lost.

The HTTP Client API does not turn failed requests into a correct business retry system on its own. How transport-level redirects, authentication challenges, or connections are handled **differs** from business retry policy; understand actual behavior and API documentation.

### 15.1. `Retry-After` Is Only a Server Signal

```java
var retryAfter = response.headers()
    .firstValue("Retry-After");
```

The value may be a number of seconds or an HTTP date; do not coerce every value with `Long.parseLong(...)` without checking. Cap delays, enforce an overall deadline, and never wait indefinitely. Retry policies should also avoid logging sensitive data.

## 16. Defending When Calling URLs from Untrusted Sources

An HTTP client can become a vector for **Server-Side Request Forgery (SSRF)** if it accepts user URLs and calls arbitrary destinations directly.

```java
URI target = URI.create(userSuppliedUrl);
// DO NOT send immediately if target has not been validated:
```

Control layers commonly needed:

- Accept only permitted schemes (typically `https`).
- Restrict hosts and ports via an allowlist or explicit policy.
- Disallow internal hosts, loopback, link-local, metadata endpoints, and prohibited IP ranges per environment.
- Control DNS rebinding, redirects, proxies, IPv4/IPv6, and actual connections per security policy.
- Do not forward `Authorization` or cookies to out-of-scope hosts.
- Set request timeouts, response size limits, concurrency limits, and quotas.
- Do not download files directly into paths controlled by untrusted users.

Checking only the `target.getHost()` string at URI creation time **does not fully solve SSRF**; network-layer egress filtering and strict redirect policies may be required.

## 17. Resource Control and `HttpClient` Lifecycle

`HttpClient` implements `AutoCloseable` (lifecycle methods were added in Java 21):

```java
try (HttpClient client = HttpClient.newHttpClient()) {
    HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString()
    );
    System.out.println(response.statusCode());
}
```

`close()` attempts an orderly shutdown, waiting for already-submitted requests to finish while rejecting new ones. Alongside `close()`, implementations provide `shutdown()`, `shutdownNow()`, `awaitTermination(Duration)`, and `isTerminated()` to support lifecycle management as needed.

**Do not close a shared client after every request**: close it when the owning component truly shuts down. Conversely, do not rely on the garbage collector to close connections promptly.

### 17.1. Unclosed Streaming Bodies Can Block Shutdown

```java
HttpResponse<java.io.InputStream> response = client.send(
    request, HttpResponse.BodyHandlers.ofInputStream()
);

// Without closing/draining the stream, the exchange may remain incomplete.
try (var input = response.body()) {
    input.transferTo(java.io.OutputStream.nullOutputStream());
}
```

In this example, `transferTo` reads through the end of the response and closes the stream on leaving `try`. For large payloads, do not download everything when only a portion is needed; you can close the stream early and accept cancelling the remainder per contract.

`HttpClient.close()` **can wait a long time** if a streaming exchange does not finish. Build an application-level shutdown policy with timeouts and cancellation rather than treating `close()` as “instant, non-blocking release.”

### 17.2. Caller-Supplied Executors Also Have Owners

If configured:

```java
var executor = java.util.concurrent.Executors.newFixedThreadPool(4);

HttpClient client = HttpClient.newBuilder()
    .executor(executor)
    .build();
```

The client uses the supplied executor, yet the application must have a policy to **close both the client and the executor** when related tasks finish. Do not shut down the executor while requests still need it. `HttpClient.close()` should not be assumed to manage the entire lifecycle of an externally created executor.

### 17.3. Do Not Over-Share Clients or Executors

Reuse works well when requests share the same proxy, cookie/auth, TLS, and timeout policies. If different tenants require credential or cookie isolation, select separate instances/structures along trust boundaries rather than forcing unsafe sharing of a single client.

## 18. Complete Integration Example: Local HTTP Server and HttpClient

The following example uses `HttpServer` from the JDK **`jdk.httpserver`** module to create a local endpoint, then sends a request to that endpoint with `HttpClient`. This is a **testing server bundled with the JDK**, not a production HTTP server framework; `jdk.httpserver` is a JDK module and may not be present in every custom runtime image.

Temporarily save the program as `LocalHttpClientDemo.java` (run separately outside this documentation):

```java
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class LocalHttpClientDemo {
    public static void main(String[] args) throws Exception {
        InetAddress loopback = InetAddress.getLoopbackAddress();
        InetSocketAddress bind = new InetSocketAddress(loopback, 0);

        HttpServer server = HttpServer.create(bind, 0);
        server.createContext("/ping", exchange -> {
            byte[] body = "pong from Java 27"
                .getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set(
                "Content-Type", "text/plain; charset=UTF-8"
            );
            exchange.sendResponseHeaders(200, body.length);
            try (var output = exchange.getResponseBody()) {
                output.write(body);
            }
        });

        server.start();
        try (HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build()) {

            int port = server.getAddress().getPort();
            URI url = new URI(
                "http", null,
                loopback.getHostAddress(), port,
                "/ping", null, null
            );

            HttpRequest request = HttpRequest.newBuilder(url)
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "text/plain")
                .GET()
                .build();

            HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(
                    StandardCharsets.UTF_8
                )
            );

            if (response.statusCode() != 200) {
                throw new IOException(
                    "Unexpected status: " + response.statusCode()
                );
            }

            System.out.println(response.statusCode()); // 200
            System.out.println(response.body()); // pong from Java 27
        } finally {
            server.stop(0);
        }
    }
}
```

Compile and run with a JDK containing `jdk.httpserver`:

```text
javac --add-modules jdk.httpserver LocalHttpClientDemo.java
java --add-modules jdk.httpserver LocalHttpClientDemo
```

**Loopback note:** the server's bound address may be IPv4 `127.0.0.1` or IPv6 `::1` depending on the machine. The example uses the exact bound address to build the URI (the `URI` constructor formats the host per URI rules), avoiding dependence on whether `localhost` resolves to IPv4 or IPv6.

This example exercises:
- Creating a local HTTP endpoint with no external service dependency.
- Sending a GET via a lifecycle-managed client.
- Using a request timeout.
- Receiving `HttpResponse<String>` via a body handler.
- Checking status and reading the body.
- Stopping the server and closing the client even on errors.

In projects using JPMS, declare both `requires java.net.http;` and `requires jdk.httpserver;` on the module running the example. For production servers, pick an appropriate framework and configuration instead of treating test `HttpServer` as a production architecture.

## 19. Common Mistakes

| Mistake | Why Is It Wrong? | Fix |
| --- | --- | --- |
| Creating a new client for every request repeatedly | Fails to reuse connections effectively | Own and reuse the client along the service lifecycle |
| Not checking `statusCode()` | 404/500 still produce normal responses | Handle response status according to business rules |
| Thinking `BodyPublishers.ofString` serializes JSON objects | It only accepts text | Use a proper JSON serializer |
| Thinking `BodyHandlers.ofString` parses JSON into records | It only returns a `String` | Deserialize and validate separately |
| Setting only `connectTimeout` and assuming the whole request has a deadline | It only bounds establishing a new connection | Set `request.timeout` and a business deadline |
| Resending `POST` after timeout without idempotency | The server may have processed the earlier request | Design safe retries and idempotency keys |
| Using `ofByteArray` for huge payloads | Can spike heap usage | Stream/file + byte limits |
| Forgetting to close `ofInputStream`/`ofLines` | Keeps exchange/connection open and blocks shutdown | Read to completion, close, or cancel explicitly |
| Using `ofFile` without checking status | Saves error pages as output files | Validate HTTP status and file policies |
| Choosing `HTTP_3` and claiming requests use HTTP/3 | It is only a preferred protocol | Inspect `response.version()` |
| Enabling `ALWAYS` redirects unconditionally | Risks downgrades/SSRF/credential forwarding | Choose policy and validate destinations |
| Using `URLEncoder` on an entire URL/path | Designed for form/query, not all URI components | Encode each component properly |
| Passing user-supplied URLs straight into the client | Can cause SSRF | Allowlist, DNS/redirect checks, egress policy |
| Disabling TLS verification to “fix” certificate errors | Breaks MITM protection | Configure truststore/certificates properly |
| Assuming `cancel(true)` guarantees server didn't execute | Cancellation is best effort; request may be sent | Design retries/acks/idempotency |
| Closing a shared client after one request | Other requests may be rejected | Close at application/component shutdown |
| Forgetting to shut down a client-supplied executor | Resources/threads outlive needed scope | Manage external executor in the right scope |

## 20. Checklist for Taking an HTTP Client to Production

Before integrating an external API:

1. Do the URI and HTTP method match the contract? Are query/path properly encoded and SSRF mitigated?
2. Is `HttpClient` owned and reused with a sensible lifecycle?
3. Are connect timeout, request timeout, and overall business deadline all set?
4. Has the redirect policy been evaluated for security and service contracts?
5. Is JSON serialization/deserialization safe, schema-validated, and properly encoded?
6. Are response size limits and streaming chosen for large payloads?
7. Are `2xx`, `3xx`, `4xx`, and `5xx` status codes handled distinctly?
8. Are retries bounded with jitter, idempotency, and `Retry-After` handling?
9. Are auth/TLS/cookie isolation per tenant and secrets policies enforced?
10. If using `sendAsync`, are cancellation, exceptions, and callback executors managed properly?
11. Are streaming bodies drained, closed, or cancelled to release exchanges?
12. If choosing HTTP/3, have HTTPS, server support, and actual `response.version()` been verified?
13. Are request correlation IDs, latency/status metrics, and logs masking sensitive tokens/bodies in place?
14. Are there integration tests against a mock/local HTTP server covering timeouts, redirects, error statuses, and large bodies?
15. Is there a shutdown policy for the client/executor that does not abandon critical work?

**Core principle:** `HttpClient` manages connections and shared configuration; `HttpRequest` describes what to send; `HttpResponse<T>` holds returned data per `BodyHandler<T>`. Correct usage is not just reaching an endpoint, but **distinguishing HTTP status from transport errors**, setting deadlines, bounding data, protecting secrets, and closing resources on time.

## Official References

- [Java SE 27 API — `HttpClient`](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.html): building clients, sync/async sending, connections, lifecycle, and HTTP versions.
- [Java SE 27 API — `HttpClient.Builder`](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): connect timeout, redirects, proxy, auth, cookies, and executor.
- [Java SE 27 API — `HttpRequest`](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpRequest.html): immutable request.
- [Java SE 27 API — `HttpRequest.Builder`](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): URI, method, headers, request timeout, and options.
- [Java SE 27 API — `HttpRequest.BodyPublishers`](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html): ways to supply a request body.
- [Java SE 27 API — `HttpResponse<T>`](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpResponse.html): status, headers, body, version, and URI.
- [Java SE 27 API — `HttpResponse.BodyHandlers`](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): handling `String`, files, streams, and `limiting`.
- [Java SE 27 API — `HttpClient.Version`](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.Version.html): HTTP/1.1, HTTP/2, and HTTP/3.
- [Java SE 27 API — `HttpOption`](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpOption.html): configuration hints related to HTTP/3.
- [Java SE 27 API — `HttpHeaders`](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpHeaders.html): accessing response headers.
- [Java SE 27 API — `HttpTimeoutException`](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpTimeoutException.html): HTTP execution timeout.
- [Java SE 27 API — `HttpConnectTimeoutException`](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpConnectTimeoutException.html): connection timeout.
- [Java SE 27 API — `HttpServer` (JDK module)](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): local HTTP server for test examples.
