# Roles of `HttpClient`, `HttpRequest`, and `HttpResponse` (Java 11+)

## 1. The Big Picture

Java 11 brings the HTTP Client API into Java SE under the **`java.net.http`** package. The three main types of the API address three distinct responsibilities:

- **`HttpClient`** — *sender / coordinator*: manages HTTP communication configuration, sends requests, receives responses, reuses connection resources when possible, and supports synchronous/asynchronous calls.
- **`HttpRequest`** — *the request to send*: describes the target URI, HTTP method, headers, per-request timeout, and how to publish the request body (if any).
- **`HttpResponse<T>`** — *the result of one send*: provides the status code, headers, actual URI, protocol version, the associated request, and the body of type `T` selected by `BodyHandler<T>`.

Visualize the processing flow:

~~~text
Create HttpClient (shared configuration)
             |
             v
Create HttpRequest (URI + method + headers + BodyPublisher)
             |
             v
HttpClient.send(request, BodyHandler)
or HttpClient.sendAsync(request, BodyHandler)
             |
             v
HTTP server processes the request
             |
             v
Receive status + headers + response body
             |
             v
HttpResponse<T> (read statusCode(), headers(), body(), ...)
             |
             v
Application checks status and processes result
~~~

**Key takeaway:** `HttpClient` **executes the send**, `HttpRequest` **specifies what to send**, and `HttpResponse` **describes what was received**. `BodyPublisher` decides **how to send the body**, while `BodyHandler` decides **how to receive/represent the body**.

This API is still available in modern JDK versions. There is no need to use the pre-Java 11 incubator HTTP API or rely on external libraries for basic HTTP requests.

## 2. `HttpClient`: Configuring and Executing HTTP Connections

`HttpClient` is the primary entry point for HTTP communication. There are two ways to create one:

~~~java
HttpClient simple = HttpClient.newHttpClient();

HttpClient configured = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .version(HttpClient.Version.HTTP_2)
        .build();
~~~

This is an **illustrative code snippet**; it requires importing `java.net.http.HttpClient` and `java.time.Duration` and placing it inside a Java method/class.

`HttpClient.newHttpClient()` creates a client with platform defaults. `HttpClient.newBuilder()` allows intentional configuration. Once built, a client's configuration cannot be changed by modifying the builder afterward.

### Common Options

| On `HttpClient.Builder` | Role | Notes |
| --- | --- | --- |
| `connectTimeout(Duration)` | Limits the time to establish a **new connection** | Not synonymous with the timeout for the entire request |
| `followRedirects(Redirect)` | Policy for following HTTP redirects | Must consider security when switching host/protocol |
| `version(HTTP_1_1 / HTTP_2)` | Preferred protocol version | Server and connection conditions may cause the actual version to differ |
| `proxy(ProxySelector)` | Proxy configuration | Important in corporate networks |
| `authenticator(Authenticator)` | Provides client-supported authentication policy | Does not replace every token/API authentication mechanism |
| `cookieHandler(CookieHandler)` | Manages cookies according to a custom policy | Does not arbitrarily send/receive session cookies by default |
| `sslContext(SSLContext)` / `sslParameters(...)` | TLS configuration when justified | Never disable certificate verification in production |
| `executor(Executor)` | Specifies the executor used for asynchronous processing | Must design thread/executor lifecycle when providing your own |

**Reusing the client:** you should build one `HttpClient` suited to a group of services/configuration policies and use it for many requests, rather than creating a new client unconditionally on every call. A client can manage connections and resources serving many HTTP exchanges; reusing it avoids repeated configuration and lets the implementation optimize connections.

**HTTP/2 is not guaranteed solely by `version(HTTP_2)`**: it is a preferred choice. Check `response.version()` if the program needs to know which protocol was actually used. The complete example in this lesson intentionally uses HTTP/1.1 because the local test server provides HTTP/1.1.

### Two Key Send Methods

~~~java
// Synchronous: waits for response according to the supplied BodyHandler.
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());

// Asynchronous: returns CompletableFuture<HttpResponse<String>>.
CompletableFuture<HttpResponse<String>> pending =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString());
~~~

The lines above are **illustrative code**: they assume `client` and `request` have been validly created, with `HttpResponse` and `CompletableFuture` imported.

- `send(...)` can block the calling thread; declares `throws IOException, InterruptedException`.
- `sendAsync(...)` returns `CompletableFuture<HttpResponse<T>>`. Errors are typically represented by a future completing *exceptionally*, and `join()` may throw `CompletionException` wrapping the cause.
- **Asynchronous does not mean body processing automatically costs zero resources.** If a callback performs long CPU work or calls `join()` on an important thread, the application can still stall.

### `HttpClient` Lifecycle Across Java Versions

**An easily overlooked compatibility point:** In **Java 11**, `HttpClient` **does not implement `AutoCloseable`**, so Java 11 examples cannot write `try (HttpClient client = ...) { ... }`. Starting in **Java 21**, the API adds lifecycle management methods such as `close()` and supports `AutoCloseable`; on those JDKs you must also properly handle streaming response bodies before closing the client.

This is not a reason to use an obsolete API: Java 11's `java.net.http.HttpClient` is still supported—you simply need to distinguish the core present since Java 11 from capabilities added in newer versions.

## 3. `HttpRequest`: Specifying a Request Without Sending It

`HttpRequest` represents **the information needed for an HTTP request**. Use the builder to create one:

~~~java
HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://example.com/api/items"))
        .timeout(Duration.ofSeconds(10))
        .header("Accept", "application/json")
        .GET()
        .build();
~~~

This snippet illustrates the structure; to run it against a real target you need to import `HttpRequest`, `URI`, `Duration` and provide a real endpoint. Merely creating an `HttpRequest` **does not open a connection and does not send any bytes**. Sending begins when calling `client.send(...)` or `client.sendAsync(...)`.

### Components Inside `HttpRequest`

| Component | Typical API | Meaning |
| --- | --- | --- |
| Target URI | `.uri(URI)` / `request.uri()` | HTTP/HTTPS address to call |
| HTTP method | `.GET()`, `.POST(...)`, `.PUT(...)`, `.DELETE()`, `.method(...)` | Type of HTTP operation |
| Headers | `.header(name, value)` / `request.headers()` | Metadata such as `Accept`, `Content-Type`, `Authorization` |
| Request timeout | `.timeout(Duration)` / `request.timeout()` | Time limit according to the request's contract |
| Request body | `BodyPublisher` | Converts data into bytes to send |
| Preferred HTTP version | `.version(Version)` | Per-request preference (if set) |

The builder is a mutable configuration object; **`HttpRequest` created by `build()` has an immutable configuration**. You can create multiple requests from the same builder configuration after modifying it, but do not share a mutable builder across multiple threads without synchronization.

**Right role:** `HttpRequest` does not hold an HTTP response, does not check statuses on its own, is not a socket connection, and does not perform the same work as `HttpClient.send`.

### GET Without a Request Body and POST With a Body

GET is commonly used as:

~~~java
HttpRequest get = HttpRequest.newBuilder(
        URI.create("https://example.com/items"))
        .GET()
        .build();
~~~

POST sending text:

~~~java
HttpRequest post = HttpRequest.newBuilder(
        URI.create("https://example.com/items"))
        .header("Content-Type", "text/plain; charset=UTF-8")
        .POST(HttpRequest.BodyPublishers.ofString(
                "name=Lan", StandardCharsets.UTF_8))
        .build();
~~~

Both snippets are **illustrative code**, requiring imports for `HttpRequest`, `URI`, `StandardCharsets`. `BodyPublishers.ofString(...)` creates a byte-publishing source according to the encoding. It **does not automatically choose or add a `Content-Type` header** accurately representing the business data; you must declare headers as required by the API server.

Common publishers:

- `BodyPublishers.noBody()`: no request body.
- `BodyPublishers.ofString(text, charset)`: encodes a string into bytes.
- `BodyPublishers.ofByteArray(bytes)`: sends content from a byte array.
- `BodyPublishers.ofFile(path)`: reads the body from a file; may report `IOException`.
- `BodyPublishers.ofInputStream(supplier)`: provides a stream source at send time; must understand its lifecycle and whether the stream can be recreated.

**There is no automatic JSON serializer in `java.net.http`.** If an endpoint requires JSON, you must construct valid JSON using dedicated logic/libraries, then use a publisher to send the string/bytes and set `Content-Type: application/json`. Do not treat `BodyPublishers.ofString("...")` as a function that turns a Java object into JSON.

### Can the Same `HttpRequest` Be Resent?

`HttpRequest` keeps an immutable configuration and can be used for appropriate repeat sends; however, **replayability depends on the `BodyPublisher`**. With a stream that can only be read once, if there is a redirect, authentication challenge, or retry, the body data may no longer be available to publish again.

Do not automatically retry non-idempotent requests such as POST without knowing the outcome of the previous attempt, because the server may have already processed the first request even if the client observed a timeout or dropped connection. Design retries around the HTTP method, idempotency keys, or the specific API contract.

## 4. `HttpResponse<T>`: The Result, Not the Request

A successful send at the HTTP communication layer produces an `HttpResponse<T>` (or a future containing the response):

~~~java
HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

int code = response.statusCode();
String text = response.body();
~~~

The illustrative snippet assumes `client`, `request`, and the appropriate imports are already in place. **`T` is the type of the body chosen by `BodyHandler<T>`**, not the type of the entire HTTP response. For example:

- `HttpResponse<String>` with `BodyHandlers.ofString(...)`.
- `HttpResponse<byte[]>` with `BodyHandlers.ofByteArray()`.
- `HttpResponse<Path>` with `BodyHandlers.ofFile(path)`.
- `HttpResponse<InputStream>` with `BodyHandlers.ofInputStream()`.

Important information:

| `HttpResponse<T>` API | Meaning |
| --- | --- |
| `statusCode()` | HTTP status code, such as 200, 201, 204, 400, 404, 500 |
| `headers()` | Read-only `HttpHeaders` of the response; look up headers via `firstValue(...)` |
| `body()` | Body of the selected type `T` |
| `request()` | `HttpRequest` associated with the response |
| `uri()` | Actual URI that produced the response; may differ from the original URI if redirected |
| `version()` | HTTP version actually used |
| `previousResponse()` | May contain the preceding response in a redirect chain |
| `sslSession()` | `Optional<SSLSession>` when a corresponding TLS connection is present |

**Two important conclusions:**

1. `HttpResponse` is not an object to attach more headers to and "send back." It is the **read result** of a `send`/`sendAsync` call.
2. `HttpResponse<T>` **does not mean the entire body is already in memory** in every case. With `BodyHandlers.ofString` or `ofByteArray`, the body has been accumulated for the corresponding type; with `ofInputStream`, the response may appear as soon as the headers are received while the body is still being read incrementally from the stream.

### HTTP Status Is Not a Java Exception

`client.send(...)` **does not automatically throw `IOException` just because the server returns HTTP 404 or 500**. That is still an HTTP response with a status, headers, and possibly a body. You must check:

~~~java
int status = response.statusCode();
if (status >= 200 && status < 300) {
    // Success according to 2xx convention.
} else {
    // Handle status, error message, and retry policy per API.
}
~~~

The snippet above is illustrative code; it needs to be placed in a context where `response` already exists. A **204 No Content** response may have no body, so you must not assume JSON/string data always has content.

**Distinguish error classes:**

- **HTTP 4xx/5xx:** the server generated an HTTP response; `HttpResponse.statusCode()` is available.
- **`IOException` / timeout / TLS error / connection error:** a useful response may not have been received.
- **`InterruptedException`:** the thread was interrupted during a synchronous `send` call; respect the application's interrupt policy.
- **Content-processing errors:** status may be 200 yet the body is still invalid against the schema or fails to decode properly. Independent validation is required.

## 5. `BodyPublisher` and `BodyHandler`: Two Opposite Directions

~~~text
Application wants to send data
    |
    v
BodyPublisher <--- belongs to HttpRequest (POST/PUT/...)
    |
    v
HTTP bytes travel to server
    |
    v
Server returns status, headers, response bytes
    |
    v
BodyHandler<T>  <--- passed when calling HttpClient.send/sendAsync
    |
    v
BodySubscriber<T> receives/transforms bytes
    |
    v
HttpResponse<T>.body()
~~~

`HttpRequest.BodyPublisher` is the interface that emits a sequence of `ByteBuffer`s for the **outgoing** body. `HttpResponse.BodyHandler<T>` chooses how to receive the **incoming** body, creating an appropriate `BodySubscriber<T>`. A handler can inspect the status and headers before selecting a subscriber.

Example:

~~~java
// Send a UTF-8 string.
HttpRequest.BodyPublisher outgoing =
        HttpRequest.BodyPublishers.ofString(
                "ping", StandardCharsets.UTF_8);

// When receiving the response, read it as a UTF-8 string.
HttpResponse.BodyHandler<String> incoming =
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8);
~~~

This is an **illustrative snippet** and does not send a request by itself; it must be placed in a class with appropriate imports.

| Choose `BodyHandlers...` | Corresponding `HttpResponse<T>` | Use when |
| --- | --- | --- |
| `ofString(StandardCharsets.UTF_8)` | `HttpResponse<String>` | Small/medium text response in UTF-8 |
| `ofByteArray()` | `HttpResponse<byte[]>` | Need raw bytes and size is controlled |
| `ofFile(path)` | `HttpResponse<Path>` | Write data to a file according to options and permission/overwrite policies |
| `discarding()` | `HttpResponse<Void>` | Do not need to keep the body but still need status/headers |
| `ofInputStream()` | `HttpResponse<InputStream>` | Need to read the body incrementally without loading it all into RAM |
| `ofLines()` | `HttpResponse<Stream<String>>` | Need line-by-line processing; must close/consume the stream properly |

**Managing streaming bodies:** if using `ofInputStream()` or `ofLines()`, you must read to EOF and/or close the returned stream according to its contract. Do not leave streams open, as they can hold onto HTTP connections/resources. For requests downloading untrusted data, you need size limits, timeouts, and format validation; `ofByteArray()`/`ofString()` are not suitable choices for every large payload.

**Default HTTP body handlers do not automatically check for 2xx:** `BodyHandlers.ofString()` still receives the body of 4xx/5xx responses. If you need to choose how to consume based on status or headers, you can build a custom `BodyHandler`; in most small applications, reading and then checking `response.statusCode()` is enough if body size is bounded.

## 6. Complete Java 11 Example — Running a Local HTTP Server, Sending GET and POST

To run the example **without needing Internet access or an API key**, the program uses `com.sun.net.httpserver.HttpServer` (the JDK's `jdk.httpserver` module) to create an HTTP/1.1 server on loopback `127.0.0.1` and an OS-chosen port. **The goal of the lesson is the three HTTP client classes**; the server only acts as a test counterpart.

Create the file **HttpRolesDemo.java**:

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
import java.util.concurrent.CompletableFuture;

public class HttpRolesDemo {
    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/hello", exchange ->
                respond(exchange, 200, "Hello, Java 11!"));
        server.createContext("/echo", exchange -> {
            try {
                if (!exchange.getRequestMethod().equals("POST")) {
                    respond(exchange, 405, "Method Not Allowed");
                    return;
                }
                String requestBody = new String(
                        exchange.getRequestBody().readAllBytes(),
                        StandardCharsets.UTF_8);
                respond(exchange, 200, "echo:" + requestBody);
            } catch (IOException e) {
                exchange.close();
            }
        });
        server.start();

        try {
            URI base = URI.create("http://127.0.0.1:" +
                    server.getAddress().getPort() + "/");
            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(3))
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .version(HttpClient.Version.HTTP_1_1)
                    .build();

            HttpRequest getRequest = HttpRequest.newBuilder(
                            base.resolve("hello"))
                    .timeout(Duration.ofSeconds(5))
                    .header("Accept", "text/plain")
                    .GET()
                    .build();
            HttpResponse<String> getResponse = client.send(
                    getRequest,
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

            System.out.println("method=" + getResponse.request().method());
            System.out.println("status=" + getResponse.statusCode());
            System.out.println("header=" +
                    getResponse.headers().firstValue("X-Demo").orElse("missing"));
            System.out.println("body=" + getResponse.body());
            System.out.println("version=" + getResponse.version());

            HttpRequest postRequest = HttpRequest.newBuilder(
                            base.resolve("echo"))
                    .timeout(Duration.ofSeconds(5))
                    .header("Content-Type", "text/plain; charset=UTF-8")
                    .POST(HttpRequest.BodyPublishers.ofString(
                            "name=Lan", StandardCharsets.UTF_8))
                    .build();

            CompletableFuture<HttpResponse<String>> pending =
                    client.sendAsync(
                            postRequest,
                            HttpResponse.BodyHandlers.ofString(
                                    StandardCharsets.UTF_8));
            HttpResponse<String> postResponse = pending.join();
            System.out.println("postMethod=" + postResponse.request().method());
            System.out.println("postStatus=" + postResponse.statusCode());
            System.out.println("postBody=" + postResponse.body());
        } finally {
            server.stop(0);
        }
    }

    private static void respond(HttpExchange exchange,
                                int status, String message) throws IOException {
        try {
            byte[] bytes = message.getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set(
                    "Content-Type", "text/plain; charset=UTF-8");
            exchange.getResponseHeaders().set("X-Demo", "local");
            exchange.sendResponseHeaders(status, bytes.length);
            try (OutputStream out = exchange.getResponseBody()) {
                out.write(bytes);
            }
        } finally {
            exchange.close();
        }
    }
}
~~~

**Compile and run on a full JDK that includes the `jdk.httpserver` module:**

~~~bash
javac --release 11 --add-modules jdk.httpserver HttpRolesDemo.java
java --add-modules jdk.httpserver HttpRolesDemo
~~~

Output verified with JDK 24 when compiled with `--release 11`:

~~~text
method=GET
status=200
header=local
body=Hello, Java 11!
version=HTTP_1_1
postMethod=POST
postStatus=200
postBody=echo:name=Lan
~~~

### Analyzing Each Role Precisely in the Example

1. **`HttpClient`** is created **only once**, configured with `connectTimeout(3s)`, `Redirect.NEVER`, and HTTP/1.1. The same client is used to send a synchronous GET and then an asynchronous POST.
2. **`HttpRequest getRequest`** describes the path `/hello`, method GET, `Accept: text/plain`, and a per-request 5-second timeout. `build()` does not yet communicate with the server.
3. **`HttpResponse<String> getResponse`** comes from `client.send(...)`. `statusCode()` yields 200, `headers().firstValue("X-Demo")` yields `local`, `body()` yields `Hello, Java 11!`; `request().method()` confirms the corresponding request was GET.
4. **`getResponse.version()`** returns `HTTP_1_1` because the example uses an HTTP/1.1 server and the client is configured to prefer the same version.
5. **`HttpRequest postRequest`** describes another POST, with a body encoded from `name=Lan` using `BodyPublishers.ofString`. The `Content-Type` header specifies UTF-8 text.
6. **`client.sendAsync(...)`** creates a `CompletableFuture<HttpResponse<String>>`. `pending.join()` explicitly waits so the example prints deterministic output; **it does not turn the send operation into a synchronous API**—the future is still what `sendAsync` returns.
7. **`postResponse.body()`** is `echo:name=Lan` because the demo server reads the request body and returns the corresponding string. No JSON library or external API is involved.
8. **`server.stop(0)`** shuts down the local HTTP server. `HttpClient` in the Java 11 example is not placed in try-with-resources because the API in Java 11 does not yet support `AutoCloseable`.

The pattern above **does perform real HTTP**, but only to the running machine's loopback interface and an ephemeral port assigned by the OS. If the machine forbids binding loopback sockets or uses a custom JRE lacking `jdk.httpserver`, a suitable JDK environment must be provided. The `jdk.httpserver` module is a test/demo utility supplied by the JDK, not a production server design for complex requirements.

## 7. When to Choose `send` vs. `sendAsync`?

| Need | Method | Return Value | Things to Note |
| --- | --- | --- | --- |
| Linear logic, small CLI, sequential batch | `send(request, handler)` | `HttpResponse<T>` | Current thread waits; `IOException`/`InterruptedException` |
| Multiple concurrent requests, pipelines that must not block caller | `sendAsync(request, handler)` | `CompletableFuture<HttpResponse<T>>` | Manage futures, errors, timeouts, cancellation, and concurrency |
| Processing result after completion | `sendAsync(...).thenApply(HttpResponse::body)` | Future of the body | Must check status before trusting the body |
| Sequential operations requiring ordered synchronization | `send` or coordinated future chain | Depends on design | Do not call `join()` indiscriminately on event-loop/UI threads |

An async pattern that separates status checking:

~~~java
CompletableFuture<String> bodyFuture = client
        .sendAsync(request, HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8))
        .thenApply(response -> {
            int status = response.statusCode();
            if (status < 200 || status >= 300) {
                throw new IllegalStateException(
                        "Unexpected HTTP status: " + status);
            }
            return response.body();
        });
~~~

This is **illustrative code**, with `client` and `request` declared elsewhere. You should use `exceptionally`/`handle`/`whenComplete` to observe errors according to policy, not ignore failed futures. Do not share unsynchronized mutable data between callbacks.

**Two-tier timeouts:**

- `client.connectTimeout(Duration)` limits establishing a **new connection** and does not necessarily apply when the client already has a reusable connection.
- `request.timeout(Duration)` bounds the response wait time according to the request's contract; understand the practical limits when a `BodyHandler` returns a streaming type.
- With `sendAsync`, timeouts/errors may complete the future with an exception; this does not guarantee the server did not receive the request.
- If the system has an end-to-end latency budget, you need a separate business-level timeout budget and management of response body consumption.

## 8. Common Misconceptions

| Misconception | Reality | How to Handle |
| --- | --- | --- |
| "Creating an `HttpRequest` sends the request." | The builder only creates an immutable description | Call `HttpClient.send` or `sendAsync` |
| "`HttpClient` itself is one request." | The client configures/coordinates **many** requests | Reuse the client, create requests per operation |
| "`HttpResponse<String>` only contains the body." | It has status, headers, URI, HTTP version, request | Check `statusCode()` before processing the body |
| "HTTP 404 makes `send` throw `IOException`." | 404 is a valid HTTP response | Distinguish HTTP status from transport errors |
| "`BodyPublisher` helps read the response." | Publisher emits the **request** body | Responses use `BodyHandler<T>` |
| "`BodyHandlers.ofString` automatically decodes JSON into an object." | Only decodes the body to a String using a charset | Parse JSON with a dedicated tool/schema |
| "`response.version()` is always the requested version." | Actual version may be negotiated/changed | Rely on `response.version()` |
| "`sendAsync` never blocks." | Sending returns a future, but `join()` or blocking callbacks still block | Design appropriate future handling |
| "Any status means success." | 4xx/5xx are application/protocol errors at the HTTP layer | Apply per-API status policies |
| "`ofString` suits every large response." | Loads the body into memory | Use stream or file handlers when needed |
| "Once you get `ofInputStream`, you don't need to close it." | The stream may hold connections/resources | Consume/close the body per contract |
| "Every Java 11 `HttpClient` is `AutoCloseable`." | Lifecycle management API was added in Java 21 | Write code matching the Java version |
| "Setting `connectTimeout` is enough to prevent waiting forever on any request." | Connect timeout is not the same as request timeout | Configure both client and request properly |
| "If a POST fails, just retry automatically." | Can cause duplicate processing | Use retry policies/idempotency per API |

## 9. Safe Practices When Working with HTTP Client

### Security and Protocol

- Use **HTTPS** for real data when security is required; the example uses plain HTTP only because the server runs on loopback for learning the API.
- Do not disable TLS verification, hostname verification, or certificate validation just to "fix connection errors."
- Do not log `Authorization`, cookies, tokens, or sensitive bodies directly.
- Do not assume every redirect is safe; if following redirects automatically, evaluate target host, protocol, and sensitive headers.
- For user-supplied URIs, control the network destination to avoid turning the HTTP client into a tool that calls unintended internal endpoints (SSRF).
- Define body size limits and accepted content; HTTP status 200 does not mean the body is valid.

### Data Correctness

- Set `Accept` to the desired response type and `Content-Type` to the request body actually sent.
- Choose `StandardCharsets.UTF_8` explicitly when the API contract is UTF-8. With the no-arg `BodyHandlers.ofString()`, the charset is inferred from the response header or falls back to UTF-8; use the charset overload to avoid mistakes when the encoding is known beforehand.
- Do not use `BodyHandlers.ofFile` without validating the destination path and write permissions; handle existing files, incomplete content, and I/O errors.
- `response.headers()` comes from the remote side; headers may be absent, so use `firstValue(...).orElse(...)` or handle the `Optional`.
- When processing JSON/XML, validate schemas and parse errors independently of the HTTP status.
- When an API calls for retries, distinguish **connection not sent**, **sent without receiving a response**, and **received HTTP error**; do not over-infer from `IOException`.

### Lifecycle and Testing

- Keep one `HttpClient` for exchanges sharing the same configuration; avoid creating them repeatedly in a loop.
- With Java 21+ and an application-owned client, consider `close()`/`try-with-resources` according to a sensible lifecycle; **do not apply that syntax directly to Java 11**.
- With `HttpResponse<InputStream>`, read and close the stream properly; future completion does not mean streaming content has been consumed.
- Use a local HTTP server or test double when tests should not depend on external networks. Test 2xx, 4xx, 5xx, timeouts, redirects, charsets, and large bodies.
- Separate the logic for building `HttpRequest`, calling `HttpClient`, and decoding/validating `HttpResponse` for easier mocking, policy-compliant logging, and upgrades.

## 10. Checklist Before Writing Java 11 Code

1. **Client:** Have you chosen appropriate connect timeout, redirects, preferred HTTP version, and TLS/proxy policies?
2. **Request:** Is the URI valid? Is the HTTP method right? Are `Content-Type`/`Accept` headers right? Is there a per-request timeout?
3. **Outgoing body:** Does `BodyPublisher` emit the right bytes/charset? Can it be replayed on retry/redirect?
4. **Sending:** Do you need synchronous `send` or `sendAsync` with futures, callbacks, and error control?
5. **Response:** Have you checked `statusCode()` and handled 4xx/5xx separately from I/O errors?
6. **Incoming body:** Does `BodyHandler<T>` choose the right type `T`? If it is a stream, is it closed/read completely?
7. **Resources:** Is the client reused over the right lifecycle? Who owns the server/body stream/executor?
8. **Security:** Have you avoided logging tokens, used HTTPS appropriately, and checked redirects and network targets?
9. **Java version:** Does code targeting Java 11 avoid APIs added only in Java 21+ like `HttpClient.close()`?
10. **Testing:** Do tests cover status, headers, body, timeouts, async exceptions, and network failure cases?

**In summary:** `HttpClient` handles **sending and managing communication**, `HttpRequest` describes **the request**, and `HttpResponse<T>` provides **the received result**. Data flows through `BodyPublisher` when sending and `BodyHandler<T>` when receiving. These three concepts are the foundation of modern HTTP clients in Java 11+ and remain in use today.

## Official References

- [Java SE 11 — `HttpClient`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): how to create a client and `send`/`sendAsync` in the baseline version.
- [Java SE 11 — `HttpRequest`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.html): request builder, headers, URI, method, and body publisher.
- [Java SE 11 — `HttpResponse<T>`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.html): response status, headers, body, request, and version.
- [Java SE 26 — `HttpClient`](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html): current contract and lifecycle management additions since Java 21.
- [Java SE 25 — `HttpResponse.BodyHandlers`](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): receiving bodies by data type and the obligation to close streaming bodies.
- [Java SE 25 — `HttpRequest.BodyPublishers`](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html): creating request body publishers.
- [Java SE 25 — `HttpResponse.BodyHandler`](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandler.html): choosing a body subscriber based on response information.
- [Java SE 11 — `jdk.httpserver` module](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.httpserver/module-summary.html): server used specifically for the test example.

This lesson uses standard, still-supported APIs and clearly distinguishes features available since Java 11 from APIs added later; it does not rely on deprecated techniques.