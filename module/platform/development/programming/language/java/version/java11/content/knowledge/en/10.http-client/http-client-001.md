# java.net.http and the Standard HTTP Client of Java 11+

## 1. Why Does Java 11 Have a Standard HTTP Client?

In a Java application, an **HTTP client** is the component that actively sends requests to an HTTP server and receives responses: reading REST APIs, sending JSON, downloading documents, calling internal services, or exchanging data with a remote endpoint.

Starting in **Java 11**, the **`java.net.http`** module provides a standard, stable HTTP Client API that is still used in modern Java. This API supports:

- **HTTP/1.1 and HTTP/2**, with protocol negotiation; not every server uses HTTP/2.
- **Synchronous sending** with `send(...)` and **asynchronous sending** with `sendAsync(...)` based on `CompletableFuture`.
- Building requests via a builder: URL/URI, GET/POST/PUT/DELETE methods, headers, timeout, and request body.
- Choosing how to receive the response body: `String`, `byte[]`, file, stream, or discarding the content.
- Configuring connections, redirects, proxy, cookies, TLS, authentication, and executors when needed by the problem.

A Java 11 example **without needing a third-party HTTP library**:

```java
HttpClient client = HttpClient.newHttpClient();
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.com/")).GET().build();
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
```

The snippet above is a **code fragment inside a method** that declares or handles `IOException` and `InterruptedException`; it requires importing `java.net.URI` and the `java.net.http` types. It requires Internet access to send a real request. The standalone example in Section 7 uses a local HTTP server, allowing you to compile/run and verify the output **without depending on an external network**.

**Scope:** this lesson focuses on the public HTTP Client API in Java 11 and later. It does not use guides for an older incubating HTTP Client version, does not replace `HttpClient` with `HttpURLConnection` merely out of habit, and does not assume lifecycle management methods added in newer JDKs exist in Java 11.

## 2. Five Key Components to Remember

| Component | Role | Example |
| --- | --- | --- |
| `HttpClient` | Configures and executes requests; should be **reused**. | `HttpClient.newBuilder().build()` |
| `HttpRequest` | Describes **one request**: URI, method, headers, timeout, and body. | `HttpRequest.newBuilder(uri).GET().build()` |
| `HttpResponse<T>` | Result containing status, headers, URI, protocol version, and body of type `T`. | `response.statusCode()`, `response.body()` |
| `HttpRequest.BodyPublishers` | Specifies **how to publish the request body** over the network. | `ofString(json, UTF_8)` |
| `HttpResponse.BodyHandlers` | Specifies **how to consume the response body**. | `ofString(UTF_8)`, `ofFile(path)` |

A typical cycle:

```text
URI and business data
        |
        v
HttpRequest.Builder -> HttpRequest
        |                  |
        v                  v
Configured HttpClient ---> send(...) / sendAsync(...)
                                |
                                v
                       HttpResponse<T>
                      /       |        \
                 status     headers   body<T>
```

Two common points of confusion:

1. **`HttpRequest` only describes a request**; calling `build()` does not trigger a network connection.
2. **`HttpResponse<T>` does not decide the body type on its own.** The type `T` comes from the `BodyHandler` used when sending the request, such as `ofString` for `String`, `ofByteArray` for `byte[]`, or `ofInputStream` for `InputStream`.

## 3. Creating and Reusing HttpClient

### 3.1. Configuring a Client

```java
HttpClient client = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_2)
        .connectTimeout(Duration.ofSeconds(5))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
```

This is an illustrative snippet inside a method; it requires importing `java.net.http.HttpClient` and `java.time.Duration`.

- `version(HTTP_2)` sets the **preferred protocol**, not a guarantee that the actual connection will always be HTTP/2. The server, TLS/proxy, and negotiation capabilities may cause the request to run over HTTP/1.1. Check `response.version()` if the application needs to know which version was used.
- `connectTimeout(...)` limits **the time to establish a new connection**. When reusing an already-established connection, this setting may not take effect. It is **not** a limit on the entire process of receiving the response body.
- `followRedirects(NEVER)` does not automatically follow redirects. With a builder that does not specify a redirect policy, Java 11's default policy is also `NEVER`. You can choose `NORMAL` if business requirements allow, but you need to understand where the request will be forwarded and the risk of redirecting to an unintended target.
- `build()` creates the client; to actually send a request, you must call `send` or `sendAsync`.

The concise way:

```java
HttpClient client = HttpClient.newHttpClient();
```

The default client uses the defaults provided by the JDK. When clear timeout/redirect policies are needed, the builder gives better control.

### 3.2. Why Not Create a New Client for Every Request?

`HttpClient` manages network connections and related resources. **Reusing a single client** can help reuse connections instead of establishing a new connection for every call. One client can send many requests and is designed to be shared across tasks.

Application architecture example:

```java
final class ProductApi {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

    // Methods in this class reuse the same client.
}
```

This is an **illustrative snippet** and requires the corresponding imports. Do not create an `HttpClient` inside a large loop if it can be reused; also do not treat a client as a place to store business state for individual requests.

In Java 11, write code based on the API actually available in Java 11. **Do not put `HttpClient` directly into `try-with-resources` in Java 11 examples**: lifecycle management methods added in later JDKs are not something you can assume when compiling for `--release 11`. Conversely, response streams owned by the application must still be closed properly.

## 4. Creating HttpRequest: URI, Method, Headers, and Body

### 4.1. GET Requests

```java
URI uri = URI.create("https://api.example.com/items");
HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(10))
        .header("Accept", "application/json")
        .GET()
        .build();
```

The illustrative code assumes the endpoint exists; it is not a promise that the placeholder URL `api.example.com` has a working API.

- `URI` specifies the scheme, host, port, path, query, etc.
- `timeout(...)` belongs to **one request**; it differs from `connectTimeout` set on the client.
- The `Accept` header indicates the content type the client wants to receive; it does not automatically decode JSON into a Java object.
- `GET()` describes the GET method (with no request body).
- `build()` still does not send the request.

When a URI contains user-provided data, **encode the URI structure properly**. Do not concatenate a username containing spaces, `&`, `?`, or `#` directly into a query string and expect the API to understand it accurately; use a solution that builds/encodes each component according to the endpoint's conventions. `URI.create(...)` only parses URI syntax and does not automatically encode arbitrary data.

### 4.2. POST Requests Sending Text or JSON

```java
String json = "{\"name\":\"Lan\",\"active\":true}";
HttpRequest post = HttpRequest.newBuilder(
        URI.create("https://api.example.com/items"))
        .timeout(Duration.ofSeconds(10))
        .header("Content-Type", "application/json; charset=utf-8")
        .header("Accept", "application/json")
        .POST(HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8))
        .build();
```

This is an illustrative snippet inside a method; it requires importing `StandardCharsets` and the HTTP types. `BodyPublishers.ofString(...)` converts a `String` to bytes using the specified charset; it does **not** automatically validate that the string is valid JSON. `Content-Type` must match the actual body being sent. For JSON with complex structure, you should use a reliable JSON serialization library instead of concatenating and escaping strings manually.

Other methods:
- `PUT(BodyPublisher)` and `DELETE()` are available on the builder.
- `method(String, BodyPublisher)` is for custom methods when an API genuinely requires them.
- `BodyPublishers.noBody()` is used when you need to explicitly specify sending no content.
- `BodyPublishers.ofByteArray(bytes)`, `ofFile(path)`, and `ofInputStream(supplier)` suit their respective data sources, but you must manage size, replayability, and I/O errors.

**Do not assume POST is safe to automatically retry** after a timeout: an operation that creates an order or payment may have already been executed by the server even though the client did not receive a response. Retries must be based on *idempotency*, endpoint policy, and possibly an idempotency key.

## 5. Synchronous Sending with send and Handling Status

Basic usage:

```java
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8));

int status = response.statusCode();
String text = response.body();
HttpClient.Version protocol = response.version();
```

The illustrative code assumes `client` and `request` already exist. `send` **blocks the calling thread** until response handling by the `BodyHandler` completes according to its contract. It can throw `IOException` (connection errors, data transfer errors, timeouts, etc.), `InterruptedException` (thread interrupted), or errors due to invalid arguments.

**HTTP 404, 401, 403, 429, or 500 does not automatically become an `IOException`.** These are **real HTTP responses**, so you must read `statusCode()`:

```java
if (status >= 200 && status < 300) {
    // Handle successful result according to the API contract.
} else if (status == 404) {
    // Resource not found.
} else if (status == 429) {
    // Need to handle rate limiting according to server-side policy.
} else {
    // Handle other unsuccessful responses.
}
```

Without checking the status, code might treat a body containing an error message as valid data. On the other hand, **do not rely solely on 200**: an API may use other 2xx codes (201, 202, 204, etc.), and some codes have no body.

Headers are read via `response.headers()`, for example:

```java
response.headers().firstValue("Content-Type")
        .ifPresent(System.out::println);
```

This snippet needs to be inside an appropriate method. `HttpHeaders` provides the accessors; HTTP header names are case-insensitive. Do not assume a header is always present, and do not print/log sensitive data such as bearer tokens, cookies, or authorization values.

## 6. Asynchronous Sending with sendAsync

`sendAsync` returns a `CompletableFuture<HttpResponse<T>>`, allowing you to organize subsequent work without blocking the calling thread at the moment of sending:

```java
CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

future.thenAccept(response -> {
    System.out.println("HTTP " + response.statusCode());
    System.out.println(response.body());
});
```

This is an **illustrative snippet** and requires importing `java.util.concurrent.CompletableFuture`. Calling `sendAsync` initiates asynchronous processing; the callback runs only when the future completes. In a short-lived application where `main` finishes quickly, a waiting/coordination mechanism is needed so the program does not exit before the result is processed.

For example, `future.join()` waits for and retrieves the result; if the exchange fails, it throws a runtime exception wrapping the cause (usually `CompletionException`). With `future.get()`, asynchronous errors are reported via `ExecutionException`. You can use `handle` or `whenComplete` to handle success/failure instead of ignoring exceptions.

**Do not treat `sendAsync` as "automatic error handling"**: timeouts, DNS, TLS, or I/O can still cause the future to complete exceptionally. Calling `join()` on a UI thread or latency-sensitive context can still cause blocking; choose a model that fits the application.

### When to Choose send vs. sendAsync?

| Need | `send` | `sendAsync` |
| --- | --- | --- |
| A CLI command or sequential task | Easy to understand and handle errors with `try/catch`. | Still usable, but requires coordinating futures. |
| Calling multiple independent APIs and combining results | Can be done sequentially or with a separate executor. | Well suited to `CompletableFuture` chains and task composition. |
| Application needs to avoid holding a thread waiting on the network | Inherently blocks the calling thread. | Returns a future without needing to wait immediately. |
| Error handling | Direct `IOException`, `InterruptedException`. | Errors flow through asynchronous completion. |
| HTTP 4xx/5xx | Must check `statusCode()`. | Still must check `statusCode()` when the future succeeds. |

## 7. Complete Java 11+ Example Without External Internet Access

To make the results reproducible on a learning machine, the program starts a **local HTTP server** on `127.0.0.1` with an OS-chosen port, and then uses **`java.net.http.HttpClient`** to execute a GET, a POST, and an asynchronous request that receives a 404 error.

The server part is only a **test fixture** using `com.sun.net.httpserver.HttpServer` (JDK module `jdk.httpserver`); it does not replace the HTTP client of this lesson. For projects using `module-info.java`, you must declare `requires java.net.http;` and, only if using a server fixture like below, `requires jdk.httpserver;`. The example is placed on the **classpath** to keep running it simple.

Create the file **`StandardHttpClientDemo.java`**:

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
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

public class StandardHttpClientDemo {
    private static void reply(HttpExchange exchange, int status, String text)
            throws IOException {
        try {
            byte[] payload = text.getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders()
                    .set("Content-Type", "text/plain; charset=utf-8");
            exchange.sendResponseHeaders(status, payload.length);
            try (OutputStream out = exchange.getResponseBody()) {
                out.write(payload);
            }
        } finally {
            exchange.close();
        }
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/hello",
                exchange -> reply(exchange, 200, "Xin chào Java 11"));
        server.createContext("/echo", exchange -> {
            if (!"POST".equals(exchange.getRequestMethod())) {
                reply(exchange, 405, "method not allowed");
                return;
            }
            String text = new String(
                    exchange.getRequestBody().readAllBytes(),
                    StandardCharsets.UTF_8);
            reply(exchange, 200, "received:" + text);
        });
        server.createContext("/missing",
                exchange -> reply(exchange, 404, "not found"));
        server.start();

        try {
            URI base = URI.create(
                    "http://127.0.0.1:" + server.getAddress().getPort());
            HttpClient client = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .connectTimeout(Duration.ofSeconds(3))
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();

            HttpRequest get = HttpRequest.newBuilder(base.resolve("/hello"))
                    .timeout(Duration.ofSeconds(5))
                    .header("Accept", "text/plain")
                    .GET()
                    .build();
            HttpResponse<String> received =
                    client.send(get, HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));
            System.out.println("get.status=" + received.statusCode());
            System.out.println("get.body=" + received.body());
            System.out.println("get.version=" + received.version());

            HttpRequest post = HttpRequest.newBuilder(base.resolve("/echo"))
                    .timeout(Duration.ofSeconds(5))
                    .header("Content-Type", "text/plain; charset=utf-8")
                    .POST(HttpRequest.BodyPublishers.ofString(
                            "dữ liệu", StandardCharsets.UTF_8))
                    .build();
            HttpResponse<String> echoed =
                    client.send(post, HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));
            System.out.println("post.status=" + echoed.statusCode());
            System.out.println("post.body=" + echoed.body());

            HttpRequest missing = HttpRequest.newBuilder(
                    base.resolve("/missing")).GET().build();
            CompletableFuture<HttpResponse<String>> future =
                    client.sendAsync(missing, HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));
            HttpResponse<String> absent = future.join();
            System.out.println("missing.status=" + absent.statusCode());
            System.out.println("missing.body=" + absent.body());
        } finally {
            server.stop(0);
        }
    }
}
```

Compile and run on a JDK that supports the Java 11 level:

```bash
javac -encoding UTF-8 --release 11 StandardHttpClientDemo.java
java StandardHttpClientDemo
```

**Actual output verified on JDK 24 targeting Java 11 compilation:**

```text
get.status=200
get.body=Xin chào Java 11
get.version=HTTP_1_1
post.status=200
post.body=received:dữ liệu
missing.status=404
missing.body=not found
```

Explanation:
- The server uses the loopback address `127.0.0.1` and an ephemeral port `0` at creation time; after `start()`, the client gets the actual port via `server.getAddress().getPort()`. The program does not need to call an external Internet API.
- `GET /hello` returns UTF-8 text; `BodyHandlers.ofString(UTF_8)` converts the response bytes to a `String`. `version(HTTP_1_1)` is chosen to keep the example output deterministic.
- `POST /echo` sends a Vietnamese string via `BodyPublishers.ofString(..., UTF_8)` and the server returns `received:dữ liệu`.
- `sendAsync` with `GET /missing` returns an `HttpResponse` with status **404**. The future completes normally because the server returned a valid HTTP response; **404 is not a transport error**.
- `finally` ensures the fixture server is stopped even if a request fails. The example uses `throws Exception` to keep the demo code concise; a real application should categorize errors deliberately.

**Important:** `jdk.httpserver` is used here only to **create a testable local endpoint**. In a real project that is purely an HTTP client, there is no need to import `com.sun.net.httpserver` or run a server.

## 8. BodyPublisher and BodyHandler: Choosing by Data Size

### 8.1. Sending the Request Body

| `HttpRequest.BodyPublishers` | When to use | Notes |
| --- | --- | --- |
| `noBody()` | Request has no body. | Carries no payload. |
| `ofString(text, charset)` | Sending small text or JSON. | Encode with the right charset and an appropriate `Content-Type` header. |
| `ofByteArray(bytes)` | Content is already available as bytes in memory. | Consumes RAM proportional to array size. |
| `ofFile(path)` | Sending content from a file. | File must be readable; must handle file/I/O errors. |
| `ofInputStream(supplier)` | Creating a stream source on demand. | The supplier may be called multiple times if the request needs to be resent; the source must be managed properly. |

### 8.2. Receiving the Response Body

| `HttpResponse.BodyHandlers` | Body type `T` | When to use |
| --- | --- | --- |
| `ofString(StandardCharsets.UTF_8)` | `String` | Small text/JSON content with a known charset. |
| `ofByteArray()` | `byte[]` | Small/medium binary data that can fit entirely in memory. |
| `ofFile(path)` | `Path` | Download the body directly to a writable destination file. |
| `ofInputStream()` | `InputStream` | Read the response as a stream to control memory/limits. |
| `discarding()` | `Void` | Actively read and discard the body when its data is not needed. |
| `ofLines()` | `Stream<String>` | Process text lines in a streaming fashion. |

**`BodyHandlers.ofString()` does not automatically turn JSON into a Java object.** If you want to parse JSON, you need to add a JSON parser suited to your requirements.

With `ofString` or `ofByteArray`, the body can occupy significant memory; **do not use them unconditionally for data from untrusted endpoints**. With `ofInputStream` and `ofLines`, the application must consume and **close** the corresponding stream. If not fully read/closed, connections and resources may continue to be held. With `ofFile`, you must choose a safe directory/path and define a policy for handling partially written files when an error occurs.

Illustrative stream-reading snippet (inside a method that declares/handles `IOException` and `InterruptedException`):

```java
HttpResponse<java.io.InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());
try (java.io.InputStream input = response.body()) {
    byte[] buffer = new byte[8192];
    long total = 0;
    int n;
    while ((n = input.read(buffer)) != -1) {
        total += n;
        if (total > 1_000_000) {
            throw new IOException("Response too large");
        }
        // Only process or store n bytes after checking the limit.
    }
}
```

The **1,000,000-byte** limit is just an example; set a limit appropriate to your business needs. This pattern does not write data before checking, but total size control must be combined with timeouts, server/proxy resource limits, and a request cancellation policy. Because `InputStream` is returned before the entire body has necessarily been received, do not treat the presence of response headers as proof that all content has finished downloading.

## 9. Timeouts, Exceptions, Interrupts, and Retries

### 9.1. Two Timeouts That Are Not the Same

- **`client.connectTimeout(duration)`**: the time allowed to establish a **new connection**; it has no effect if an existing connection is reused.
- **`request.timeout(duration)`**: the time to wait for a response according to the request's contract; if exceeded, an `HttpTimeoutException` may occur. With streaming bodies, the API has different completion points, so it must not be treated as a hard cap on an entire large payload after the stream has been returned.

Passed durations must be positive. In production environments, in addition to timeouts, you need limits on large responses, operational-layer timeouts, and the ability to cancel requests when appropriate.

### 9.2. Synchronous Exception Handling

```java
try {
    HttpResponse<String> res = client.send(request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
    if (res.statusCode() >= 200 && res.statusCode() < 300) {
        // Success according to HTTP conventions.
    } else {
        // HTTP error: 4xx/5xx is still a response.
    }
} catch (java.net.http.HttpConnectTimeoutException ex) {
    // Could not establish connection within the allowed time.
} catch (java.net.http.HttpTimeoutException ex) {
    // Exceeded the request's response wait limit.
} catch (IOException ex) {
    // Other I/O errors: DNS, socket, reading response, TLS, etc.
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    // Stop/propagate error to the coordinator layer; do not ignore interrupt.
}
```

This is an **illustrative snippet**; it requires `client` and `request` already created in scope, along with importing `IOException` or using its fully qualified name. `HttpConnectTimeoutException` is a specialized subtype of `HttpTimeoutException`, so the subtype must be caught first. Do not lump all errors into a single "server returned 500" message: **network/I/O errors and HTTP statuses are two different kinds of results**.

### 9.3. Retries Must Be Conditional

Before automatically retrying, consider:
- Is the method **idempotent** according to the server contract? GET is usually safer to retry than a POST with side effects.
- Does status `429` or `503` provide guidance such as `Retry-After`?
- Are the maximum retry count, backoff, jitter, and overall operation timeout appropriate?
- When using a `BodyPublisher` from a stream, can the source be replayed?
- Does the request carry sensitive information or require an idempotency/deduplication key?

Do not automatically retry indefinitely or assume every exception means the server did not process the request. A timeout can occur after the server has already performed the action.

## 10. HTTP/2, Redirects, TLS, and Security

### 10.1. Preferring HTTP/2 Is Not a Guarantee

`HttpClient.Version.HTTP_2` and `HTTP_1_1` choose the desired version. The actual version used depends on negotiation and the network environment; check `response.version()` rather than inferring from the builder. Mechanisms like HTTP/2 multiplexing can be useful, but they do not make every request instantaneously parallel or replace resource limits.

### 10.2. Redirects Need a Clear Policy

The Java 11 builder default is `HttpClient.Redirect.NEVER`. If you choose `NORMAL` to follow allowed redirects, pay attention to the final destination, method/body, and authorization credentials. **Do not unconditionally send tokens or cookies to a new host** across a redirect. If an endpoint has strict security compliance requirements, consider refusing redirects or only allowing approved hosts/schemes.

### 10.3. Using HTTPS Properly

In real communication over the Internet, prefer **`https://`** and keep default certificate/TLS verification enabled. Do not disable hostname verification or create a trust manager that accepts all certificates just to "make it work." Any `SSLContext`/`SSLParameters` adjustments must serve a concrete security requirement and be tested.

HTTP in the Section 7 program is **localhost used only as a fixture**, not a recommendation to transmit unencrypted sensitive data over the network.

### 10.4. Controlling URIs and Untrusted Input

A server-side service that accepts a user-supplied URL and uses `HttpClient` to fetch content can suffer from **SSRF (Server-Side Request Forgery)**. When users control the destination, you must validate the scheme, domain/port, DNS resolution, internal addresses, and redirect path according to policy. Do not just check `startsWith("https://")` and consider it safe.

Do not log tokens, API keys, the `Authorization` header, or bodies containing private data. Do not embed secrets in source code or URI query strings when safer alternatives exist. If authentication is needed, use a mechanism appropriate for the API and store secrets via a trustworthy configuration solution.

## 11. Common Mistakes

| Symptom / Misconception | Common Cause | How to Fix |
| --- | --- | --- |
| Thinking `HttpRequest.build()` already makes the HTTP call | `build` only creates the request description. | Call `client.send` or `sendAsync`. |
| HTTP 404/500 does not enter `catch(IOException)` | HTTP error statuses are valid protocol responses. | Check `response.statusCode()`. |
| `sendAsync` returns immediately and the program prints nothing | The callback/future has not completed before the coordinating thread exits. | Wait on / compose `CompletableFuture` according to application lifecycle. |
| `future.join()` reports a hard-to-read runtime error | Asynchronous exceptions are wrapped. | Handle completion and inspect the root cause; do not swallow errors. |
| Setting `connectTimeout` but the request still takes a long time | Connection timeout does not bound every transfer phase. | Add `request.timeout` and other resource limits. |
| Thinking `version(HTTP_2)` forces the server to run HTTP/2 | Actual protocol depends on negotiation. | Check `response.version()`. |
| Using `BodyHandlers.ofString()` to download multi-GB files | Entire content may be held in memory. | Stream or use `ofFile` with limits and safe file handling. |
| Using `ofInputStream` and failing to read/close the stream | Unconsumed body can hold onto resources. | Use `try-with-resources` and handle cancellation/completion properly. |
| Sending JSON without declaring charset/Content-Type | Server may interpret it differently than expected. | Specify UTF-8 explicitly, use an appropriate header, and serialize JSON properly. |
| Resending POST immediately after a timeout | Server may have already processed the request before the client lost the response. | Retry based on the API contract / idempotency key. |
| Believing HTTP 2xx guarantees well-structured data | Status does not validate body schema/semantics. | Parse/validate data according to business rules. |
| Accidentally allowing redirects to untrusted hosts | Uncontrolled redirect policy. | Validate host, protocol, and authentication at each step. |

## 12. Practice Exercises with Answers

**Question 1.** An API returns 404, yet `HttpClient.send` finishes normally. Is this a bug in `HttpClient`?

**Answer:** No. HTTP 404 is a valid response carrying an application-level failure status; you must use `response.statusCode()` to handle it.

**Question 2.** What is the difference between `connectTimeout` and `request.timeout`?

**Answer:** The first limits establishing a **new connection**; the second binds the response wait time for **one request**. Do not use one as a substitute for all other limits.

**Question 3.** Does calling `client.sendAsync(request, BodyHandlers.ofString())` make the current thread wait to receive the response?

**Answer:** Not at the time of sending. It returns a `CompletableFuture`; if you later call `join()`, then the thread calling `join` still waits for the result.

**Question 4.** Why is `HttpResponse<String>` different from `HttpResponse<byte[]>`?

**Answer:** The `BodyHandler` determines the type and how the body is consumed. `ofString` decodes bytes into text, while `ofByteArray` keeps the bytes in an array.

**Question 5.** How can you tell whether the actual connection ran over HTTP/1.1 or HTTP/2?

**Answer:** Check `response.version()`. `client.version()` only indicates the preferred version on the client.

**Question 6.** While sending a POST to create a record, the request times out. Can you just retry indefinitely?

**Answer:** No. You cannot know for sure whether the server already created the record; you must follow a retry contract, cap the retry count, and use a deduplication mechanism if needed.

**Question 7.** Why does the Section 7 example use `com.sun.net.httpserver.HttpServer` when the lesson is about the standard client?

**Answer:** Only to have a **local testable endpoint without needing the Internet**. The API sending requests is still `java.net.http.HttpClient`. A client-only project does not need to integrate this HTTP server.

**Question 8.** If a URL comes from untrusted input, is checking `url.startsWith("https://")` enough to prevent SSRF?

**Answer:** No. You need a validation policy covering destination, host, DNS/IP, port, redirects, and other limits appropriate to the environment.

## 13. Key Takeaways and Official Documentation

- **`java.net.http` is the standard HTTP Client starting in Java 11**, supporting HTTP/1.1 and HTTP/2 along with synchronous/asynchronous models.
- `HttpClient` should be clearly configured and **reused**; `HttpRequest` describes a request; `HttpResponse<T>` holds status/headers/body.
- `BodyPublishers` determines how the request body is sent; `BodyHandlers` determines how the response body is received.
- **HTTP status 4xx/5xx differs from I/O errors**: always check the status code and validate the content.
- **`send` blocks** the calling thread; **`sendAsync` returns a future**. Both require proper handling of timeouts, network errors, and lifecycle.
- `connectTimeout` does not limit all phases; `response.version()` is what reflects the actual HTTP version.
- For large payloads and untrusted sources, control **memory, streams, size, time, and target URLs**; maintain safe TLS and redirect policies.
- Code compiled for Java 11 must not assume lifecycle management APIs that only appeared in newer JDKs.

Official API references, applicable to Java 11 and later:

- [Java SE 11 — Module java.net.http](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/module-summary.html).
- [Java SE 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html).
- [Java SE 11 — HttpClient.Builder](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.Builder.html).
- [Java SE 11 — HttpRequest and BodyPublishers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.html).
- [Java SE 11 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html).
- [Java SE 11 — HttpTimeoutException](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpTimeoutException.html).