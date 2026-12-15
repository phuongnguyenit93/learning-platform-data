# Synchronous Sending with HttpClient.send in Java 11+

> **Topic:** HTTP Client — sending synchronous HTTP requests with the `send` method. The `java.net.http.HttpClient` API became a standard Java API in Java 11 and remains supported on modern JDKs. This lesson uses stable, Java 11-compatible calls; the examples run on JDK 17+ without any external HTTP libraries.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Create an `HttpClient` and `HttpRequest`, send GET/POST via `HttpClient.send(...)`, and receive an `HttpResponse<T>`.
2. Explain accurately what "**synchronous**" means: the thread calling `send` waits until a result or error occurs, while when the body finishes being consumed **depends on the `BodyHandler`**.
3. Read the status code, headers, body, URI, and HTTP version of the response; distinguish HTTP `4xx/5xx` from network/timeout errors.
4. Choose `BodyHandlers.ofString`, `ofByteArray`, `ofFile`, `ofInputStream`, or `discarding` based on needs, especially for large payloads.
5. Configure `connectTimeout` and per-`HttpRequest` timeout; handle `IOException`, `HttpTimeoutException`, and `InterruptedException` properly.
6. Write and run a local test program covering both `200` and `404` results.
7. Recognize common design mistakes: redirects not followed by default, not assuming every status means success, not buffering unbounded bodies into RAM, and not automatically retrying POST.

## 2. What Does Synchronous Sending Mean?

`HttpClient` resides in the standard `java.net.http` module. Main method:

~~~java
<T> HttpResponse<T> send(
    HttpRequest request,
    HttpResponse.BodyHandler<T> responseBodyHandler
) throws IOException, InterruptedException;
~~~

This is an **abbreviated API signature**, not a standalone runnable Java file. `T` is the **response body data type** decided by `BodyHandler<T>`.

Typical processing flow:

~~~text
Calling thread
   |
   v
Create HttpClient (reusable)
   |
   v
Create HttpRequest (URI, method, headers, timeout, body...)
   |
   v
client.send(request, BodyHandler<T>)   <-- calling thread waits here
   |
   +--> connect / send request / receive status + headers / handle body
   |
   +--> I/O success: returns HttpResponse<T>
   |                 statusCode() can be 200, 301, 404, 500...
   |
   +--> I/O or timeout error: IOException and subclasses
   |
   +--> Interrupted: InterruptedException
   v
Program inspects status, body, executes business logic
~~~

**Key points:**

- **Synchronous** means **the thread calling `send` blocks** until the response result is provided or an exception occurs. It does not mean the entire application or JVM "freezes."
- The HTTP client may use asynchronous I/O and internal tasks under the hood, yet **the `send` API still blocks the caller**.
- With `BodyHandlers.ofString()` or `ofByteArray()`, by the time `send` returns, the body has been consumed and converted into `String`/`byte[]`.
- With `BodyHandlers.ofInputStream()`, `send` may return as soon as status and headers are received; the body is still arriving, and the caller must **read/close the `InputStream`**. Therefore, do not state generally that "`send` always finishes downloading the entire body before returning."
- `send` differs from `sendAsync`: `sendAsync` returns a `CompletableFuture<HttpResponse<T>>` immediately to handle the result later, whereas `send` directly returns `HttpResponse<T>` or throws an exception.
- Set timeouts deliberately. If waiting on I/O on a server's request-handling thread, that thread remains occupied while waiting for the external response.

## 3. Three Objects to Understand: Client, Request, and Response

### 3.1. HttpClient — Shared Configuration and Reuse

~~~java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

This is an **illustrative snippet** inside a method; it requires importing `java.net.http.HttpClient` and `java.time.Duration`.

- `HttpClient.newBuilder()` lets you configure the client before creating it; `HttpClient.newHttpClient()` creates a client with default settings.
- `connectTimeout` controls the time to **establish a new connection**. When a reusable connection is available, this setting may not affect that request.
- `followRedirects` determines whether to follow HTTP redirect codes. **The default is `NEVER`**; it is written explicitly here so readers see the policy.
- After `build()`, `HttpClient` has an immutable configuration. A single client is normally **reused across many requests** to benefit connections and resources, instead of creating a new client on every send.
- HTTP/2 may be preferred depending on client/configuration, but the actual protocol version is affected by the server and connection. Read `response.version()` if the application needs to know whether the connection used HTTP/1.1 or HTTP/2.

**Version lifecycle:** Java 11 lacks the close/shutdown methods on `HttpClient` found in newer JDKs; starting in Java 21, the API adds client close/shutdown mechanisms. Java 11-compatible code in this lesson does not call `client.close()`. For streaming bodies, closing/consuming the stream remains mandatory even when the client is reused.

### 3.2. HttpRequest — One Specific Request

~~~java
HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://example.com/"))
        .timeout(Duration.ofSeconds(10))
        .header("Accept", "text/plain")
        .GET()
        .build();
~~~

This is an **illustrative snippet**; it does not promise `example.com` always returns a specific payload, and you do not need to send a real request to learn the structure.

- `uri(...)` specifies the request address, typically using `http` or `https`.
- `timeout(...)` is the timeout for the **request**; it differs from the client's `connectTimeout`.
- `header(...)` adds headers as needed; `setHeader(...)` replaces existing values of the same header name on the builder.
- `GET()` selects the GET method with no request body. If no specific method is called, a fresh builder typically defaults to GET.
- `build()` creates a sendable `HttpRequest`. For ordinary GETs, the same request can be reused; for streaming request bodies, replayability depends on the `BodyPublisher`.

### 3.3. HttpResponse<T> — The HTTP Result

~~~java
HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
);

int code = response.statusCode();
String body = response.body();
String contentType = response.headers()
        .firstValue("Content-Type")
        .orElse("(missing)");
URI actualUri = response.uri();
HttpClient.Version protocol = response.version();
~~~

This is an **illustrative snippet inside a method declaring `throws IOException, InterruptedException`**, with `client` and `request` already created.

Properties to use:

| Method | Result |
| --- | --- |
| `response.statusCode()` | HTTP status as an `int` (e.g., 200, 201, 301, 404, 500). |
| `response.headers()` | `HttpHeaders` containing received response headers; `firstValue(name)` returns `Optional<String>`. |
| `response.body()` | `T` determined by `BodyHandler<T>`: `String`, `byte[]`, `Path`, `InputStream`, `Void`, etc. |
| `response.uri()` | Actual URI of the response; may differ from the original URI if the client followed a redirect. |
| `response.version()` | HTTP version actually used. |
| `response.request()` | `HttpRequest` corresponding to the response. |
| `response.previousResponse()` | Preceding intermediate response if any (e.g., due to redirect/authentication), as an `Optional`. |

**Do not equate "send did not throw an exception" with "business success."** A server returning `404` or `500` is still a valid HTTP response, so `send` normally returns `HttpResponse<T>`. The application itself must check `statusCode()` and decode the API's error messages.

## 4. Complete Self-Checking Java 11+ Program Without Internet

The example runs an HTTP server **on loopback only** with an OS-chosen port, then uses `HttpClient.send` to send two synchronous GETs. It runs even without an Internet connection and does not depend on the status or content of external services.

> The server portion uses `com.sun.net.httpserver.HttpServer` in the JDK's `jdk.httpserver` module as a **test fixture**. That is a JDK API, not part of the `java.net.http` module. The **client** portion uses the standard Java SE 11 API. On a full JDK, it runs as shown below; if a JDK distribution has stripped this module, you must supply the `jdk.httpserver` module.

Create the file **`SynchronousSendDemo.java`**:

~~~java
import com.sun.net.httpserver.HttpServer;

import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class SynchronousSendDemo {
    public static void main(String[] args) throws Exception {
        // Start local server: /ok -> 200, any other path -> 404.
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/", exchange -> {
            boolean ok = "/ok".equals(exchange.getRequestURI().getPath());
            String message = ok ? "Xin chao Java 11" : "Not found";
            int code = ok ? 200 : 404;

            byte[] bytes = message.getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders()
                    .set("Content-Type", "text/plain; charset=UTF-8");
            exchange.sendResponseHeaders(code, bytes.length);

            try (var body = exchange.getResponseBody()) {
                body.write(bytes);
            }
        });

        server.start();

        try {
            String base = "http://127.0.0.1:"
                    + server.getAddress().getPort();

            HttpClient client = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .connectTimeout(Duration.ofSeconds(3))
                    .build();

            HttpRequest okRequest = HttpRequest.newBuilder(
                    URI.create(base + "/ok"))
                    .timeout(Duration.ofSeconds(5))
                    .GET()
                    .build();

            HttpResponse<String> ok = client.send(
                    okRequest,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8)
            );
            System.out.println("ok.status=" + ok.statusCode());
            System.out.println("ok.body=" + ok.body());

            HttpRequest missing = HttpRequest.newBuilder(
                    URI.create(base + "/missing"))
                    .timeout(Duration.ofSeconds(5))
                    .GET()
                    .build();

            HttpResponse<String> notFound = client.send(
                    missing,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8)
            );
            System.out.println(
                    "missing.status=" + notFound.statusCode());
            System.out.println(
                    "missing.body=" + notFound.body());
        } finally {
            server.stop(0);
        }
    }
}
~~~

Compile and run with JDK 11 or later:

~~~bash
javac SynchronousSendDemo.java
java SynchronousSendDemo
~~~

**Stdout of the two responses (verified on JDK):**

~~~text
ok.status=200
ok.body=Xin chao Java 11
missing.status=404
missing.body=Not found
~~~

To force the server module in a stripped-down module-path configuration, you can pass `--add-modules jdk.httpserver` at launch, provided the module is installed in the runtime.

### Explaining the Output

1. The server listens on `127.0.0.1` (loopback), and port `0` asks the OS to assign an available port. The program does not print the random port, so stdout is deterministic.
2. The client builds the `/ok` request, waits via `send`, and receives `200` and body `Xin chao Java 11`.
3. The client reuses the **same `HttpClient`** for the `/missing` request; the server returns `404`, yet `send` still **returns a response normally**. No `IOException` is thrown just because the status is 404.
4. `BodyHandlers.ofString(StandardCharsets.UTF_8)` converts the body bytes into a `String` using UTF-8; the server side sends the exact same encoding. `ofString` accumulates content in memory, which is appropriate because the test body is tiny.
5. `server.stop(0)` performs server cleanup in `finally` even if a client call fails. The program uses `throws Exception` to keep the main example concise; production applications should catch error categories according to clear policies (Section 8).
6. `HttpClient.Version.HTTP_1_1` was chosen only for simple compatibility with the small fixture server. Real applications can let the client select HTTP/2 per server capabilities.

**Parts directly relevant to this lesson:** the `client.send(request, BodyHandlers.ofString(...))` pattern, `response.statusCode()`, `response.body()`, timeout policies, and status code handling. The local server only provides predictable data for practice.

## 5. Sending GET in a Real Application: Step-by-Step Workflow

With a URL determined by trusted program logic, basic GET code looks like:

~~~java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .build();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.com/health"))
        .timeout(Duration.ofSeconds(10))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

if (response.statusCode() >= 200 && response.statusCode() < 300) {
    System.out.println(response.body());
} else {
    System.err.println("HTTP error: " + response.statusCode());
}
~~~

**Illustrative code:** `https://api.example.com/health` is a sample address, not an assertion that this endpoint is live. Place the snippet inside a method declaring `throws IOException, InterruptedException` or an exception-handling block; import the corresponding types. There is no fixed stdout for a real endpoint.

Meaning in order:

1. Obtain the **client** (typically stored and reused within a service).
2. Create the **request** with URI and timeout.
3. Choose a **BodyHandler** matching the data type and expected size.
4. Call **send**; the current thread waits.
5. Check the **HTTP status** before treating the response as valid business data.
6. If the response is JSON, pass the body into a parser with appropriate size/depth limits; `send` **does not automatically convert JSON into Java objects**.

If the API defines `204 No Content` as success, do not require the body to have content. If the API returns `301/302/307/308` while the client has not enabled following redirects, handle the redirect policy at the application layer.

## 6. Sending Synchronous POST with BodyPublishers

`HttpClient.send` is not only for GET. Requests can use POST/PUT/PATCH (via `method`) and the body is supplied via `HttpRequest.BodyPublisher`.

Simple JSON POST example:

~~~java
String json = "{\"name\":\"An\",\"active\":true}";

HttpRequest post = HttpRequest.newBuilder(
        URI.create("https://api.example.com/users"))
        .timeout(Duration.ofSeconds(10))
        .header("Content-Type", "application/json; charset=UTF-8")
        .header("Accept", "application/json")
        .POST(HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8))
        .build();

HttpResponse<String> response = client.send(
        post,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
int status = response.statusCode();
~~~

This is an **illustrative snippet**, not a standalone program: it needs an `HttpClient client`, imports, exception handling, and a real endpoint. There is no fixed stdout.

- `BodyPublishers.ofString(String, Charset)` encodes a string into bytes. When using the overload without a charset, **UTF-8** is the default starting in Java 11.
- `Content-Type` describes the request data format. Do not assume `BodyPublishers.ofString` automatically adds `Content-Type: application/json`; headers are created by the application when needed.
- `Accept` expresses the desired response type; it does not strictly dictate the body the server returns.
- POST can modify data on the server. **Do not automatically retry** a request when `send` times out: the server may have received/processed the request even though the client received no response. When retries are needed, use idempotency rules, idempotency keys, or server-side status checks per the API specification.
- `Authorization`/token authentication must be managed securely by the application; never log tokens or full requests containing secrets.
- If the request body is large, use `BodyPublishers.ofFile`/`ofInputStream` as appropriate instead of building the entire body inside a single `String`.

## 7. Choosing the Right BodyHandler and Understanding What Completed

The second argument to `send` is **`HttpResponse.BodyHandler<T>`**. It defines how response bytes are handled and the type `T`.

| Handler | Type `T` in `HttpResponse<T>` | When Suitable? | Resource Notes |
| --- | --- | --- | --- |
| `BodyHandlers.ofString()` or `ofString(charset)` | `String` | Small text bodies, small JSON, plain text | Can hold the entire body in RAM; when `send` returns, the `String` is complete |
| `BodyHandlers.ofByteArray()` | `byte[]` | Small binary bodies needing in-RAM processing | Do not use for untrusted content of unbounded size |
| `BodyHandlers.ofFile(path)` | `Path` | Save response to a file | Clean up file on error/when no longer needed; check path and write permissions |
| `BodyHandlers.ofInputStream()` | `InputStream` | Streaming large bodies or needing byte limits while reading | **Must read to end or close** stream; `send` may return before the body finishes arriving |
| `BodyHandlers.discarding()` | `Void` | Need only status/headers, not body | Body is consumed and discarded, avoiding retaining content |
| `BodyHandlers.ofLines()` | `Stream<String>` | Line-by-line text processing | Must close/consume the stream to release resources |

**Be careful:** `ofString()` with no charset chooses the charset from `Content-Type` if valid; if missing or unsupported, it uses UTF-8. `ofString(StandardCharsets.UTF_8)` **forces UTF-8** for the body. Choose according to the peer API contract rather than guessing charset from a filename.

Built-in BodyHandlers **do not automatically distinguish success/failure statuses** to drop bodies. Even for a `404` response, `BodyHandlers.ofString` still receives the error body as a string. You can build a custom `BodyHandler` to pick how to handle the body based on status and headers if the system requires it.

### BodyHandlers.ofInputStream and Memory Limits

~~~java
HttpResponse<InputStream> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    byte[] prefix = body.readNBytes(1024);
    // Process prefix; if not fully read, closing the stream ends body consumption.
}
~~~

This is an **illustrative snippet inside a method**, requiring importing `InputStream` and having `client` and `request`.

- A streaming body **does not mean** `send` has received the whole body. Reading `body` can continue blocking as data arrives.
- `readNBytes(1024)` reads **at most** 1,024 bytes, not guaranteeing the entire response was received. If you need to reject payloads exceeding 1,024 bytes, check the next byte (`limit + 1`) or count data while streaming; avoid silently treating a prefix as the full body.
- `try-with-resources` closes the stream even if an exception occurs. Closing early can affect connection reuse; it is still the right thing to do when you do not want the remaining bytes.
- For very large data, use streaming with a byte counter, a total size cap, appropriate timeouts, and bounded storage. Reading everything with `ofString()`/`ofByteArray()` can spike heap usage.

### Saving the Body to a File

~~~java
Path destination = Path.of("download.bin");
HttpResponse<Path> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofFile(destination));
~~~

This is an **illustrative snippet**. The body is written to the file by the handler before `send` returns the completed response, yet that does **not** mean the file is necessarily valid in business terms: you must check status, length, format, hash/signature if applicable, and a file-deletion policy on error. An error response like `404` could be written to the destination file if not checked or controlled by the handler.

## 8. Timeouts and Exceptions: Distinguishing Causes Clearly

Synchronous code needs clear error paths because calls can wait on the network.

### 8.1. Two Main Timeouts

| Setting | Location | Meaning |
| --- | --- | --- |
| `connectTimeout(Duration)` | `HttpClient.newBuilder()` | Limits establishing a **new connection**; may throw `HttpConnectTimeoutException` when expired |
| `timeout(Duration)` | `HttpRequest.newBuilder()` | Limits time to receive a response per request contract; when expired, may throw `HttpTimeoutException` |

Both require a **positive** `Duration`. `connectTimeout` has no effect on a reused connection; it does not replace the request timeout. If no request timeout is configured, the application should not assume the request has a finite deadline.

With a streaming `BodyHandler`, subsequent body reading time also depends on streaming mode and the socket/operational layer; do not use these two timeouts to claim a hard guarantee on total processing time up to the last byte across every JDK/provider.

### 8.2. Handling IOException and InterruptedException

A method can express exceptions clearly:

~~~java
static String fetchText(
        HttpClient client, URI url)
        throws IOException, InterruptedException {

    HttpRequest request = HttpRequest.newBuilder(url)
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

    HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

    if (response.statusCode() < 200
            || response.statusCode() >= 300) {
        throw new IOException(
                "Unexpected HTTP status: " + response.statusCode());
    }
    return response.body();
}
~~~

**The code snippet is a method** that must be placed in a class with imports for `HttpClient`, `URI`, `HttpRequest`, `HttpResponse`, `IOException`, `Duration`, and `StandardCharsets`. The HTTP status exception is **explicitly created by the application** after checking `statusCode()`; `send` itself does not treat every `4xx/5xx` as an I/O error.

When the caller needs to catch and handle:

~~~java
try {
    String body = fetchText(client, url);
    System.out.println(body);
} catch (java.net.http.HttpTimeoutException ex) {
    System.err.println("HTTP request timed out");
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    System.err.println("HTTP request was interrupted");
} catch (IOException ex) {
    System.err.println("HTTP I/O or status error: " + ex.getMessage());
}
~~~

This is a **snippet inside a method**, with `client` and `url` available. The catch order is valid because `HttpTimeoutException` is a subclass of `IOException`.

- `IOException`: can be DNS/connection/TLS/read-write or another I/O error; it covers `HttpTimeoutException` and `HttpConnectTimeoutException`. Preserve the original cause/stack trace at the appropriate logging layer while avoiding exposing sensitive data.
- `InterruptedException`: the thread was interrupted while waiting. If you **catch** the exception and do not rethrow it, usually call `Thread.currentThread().interrupt()` to restore the interrupt flag for the task-management layer. Then stop work or follow the cancellation policy.
- If `send` is interrupted, the client may **attempt to cancel** the HTTP exchange, but cancellation is not guaranteed to happen instantaneously. The server may have already started processing the request. Therefore, do not treat a timeout/interrupt as a signal that "the server certainly never received it."
- `IllegalArgumentException` due to invalid URI/headers/request is a parameter/logic bug; it should not be blindly lumped into network retries.
- `send` does not simply return `null` to report network errors. Errors are surfaced via exceptions, while normal HTTP results come through `HttpResponse`.

### 8.3. Status and I/O Errors Are Two Different Layers

| Outcome | What `send` Normally Does | What the Application Must Handle |
| --- | --- | --- |
| `200 OK` / `201 Created` | Returns `HttpResponse<T>` | Parse body and handle business success |
| `204 No Content` | Returns `HttpResponse<T>` | Do not assume a body is present |
| `301/302/307/308` | May return redirect; if follow redirects is enabled, may follow | Check redirect policy and final URI |
| `400/401/403/404/409/429` | Returns `HttpResponse<T>` when HTTP exchange succeeds | Classify client/auth/rate-limit error and error body |
| `500/502/503/504` | Returns `HttpResponse<T>` when server sends response | Controlled retry policy, avoiding duplicate side effects |
| DNS/TCP/TLS failure | Throws `IOException` or subclass | Handle connection error, retry when appropriate |
| Exceeded timeout | Throws `HttpTimeoutException`/subclass | Deadline/retry per business rules |
| Thread interrupted | Throws `InterruptedException` | Propagate or restore interrupt and stop task |

**Do not automatically treat a `429`/`503` code as permission to retry immediately.** If the API includes a `Retry-After` header, respect the policy/backoff and retry budget; be especially careful when the request mutates data.

## 9. Synchronous send or sendAsync: Choosing Based on Need

Same request and handler:

~~~java
// Synchronous: current thread waits for the result.
HttpResponse<String> sync = client.send(
        request, HttpResponse.BodyHandlers.ofString());

// Asynchronous: receives CompletableFuture, result arrives later.
CompletableFuture<HttpResponse<String>> async = client.sendAsync(
        request, HttpResponse.BodyHandlers.ofString());
~~~

This is an **illustrative snippet**, requiring importing `CompletableFuture` and handling exceptions on the synchronous branch.

| Criterion | `send` | `sendAsync` |
| --- | --- | --- |
| Immediate result of call | `HttpResponse<T>` or exception after waiting | `CompletableFuture<HttpResponse<T>>` |
| Calling thread | May block until response is ready | Returns promptly to attach callbacks/chaining |
| Error management | `try/catch` for `IOException` and `InterruptedException` | Future completes exceptionally; handle via `exceptionally`/`handle`/... |
| Code for a sequential operation | Often easier to read | More steps |
| Multiple concurrent requests | Requires managing separate threads/concurrency | Easy to coordinate futures in an async pipeline |

**Synchronous does not mean faster or slower on the network.** The main difference is how the caller waits and organizes work. For CLI/sequential worker tasks with clear deadlines, `send` is often appropriate. For many concurrent HTTP requests or applications that want to avoid tying up threads waiting on I/O, `sendAsync` is worth considering.

## 10. Design Notes That Remain True on Modern JDKs

### 10.1. Do Not Create a New Client for Every Request Unnecessarily

~~~java
// Do not create a new HttpClient in every business loop iteration
// if requests share configuration and need connection reuse.
for (URI uri : trustedUris) {
    HttpClient oneOff = HttpClient.newHttpClient();
    // oneOff.send(...);
}
~~~

The snippet above illustrates structure only and is not standalone. It is better to create **a client with an appropriate lifecycle** and reuse it for requests sharing the same configuration. If requests have different TLS/proxy/auth policies, separate clients per policy.

### 10.2. Guard Against Risks from Input URLs

If an application lets users enter a URI, do not send straight to arbitrary unvalidated hosts. In server-side services, a URI pointing to an internal network, metadata endpoint, or unwanted redirect destination can cause **SSRF**. You must validate scheme/host/port, enforce outbound network policies, and inspect redirects if the app allows following them.

Default `followRedirects` is `NEVER`; if enabling redirects, evaluate host changes, scheme downgrades, credentials, and trust in the final destination. Use HTTPS with proper certificate verification for sensitive data; never disable TLS validation just to "make the code run."

### 10.3. Bound Response Data

`BodyHandlers.ofString` and `ofByteArray` are convenient but can buffer untrusted bodies into RAM. If responses can be very large, use streaming or files, cap bytes, time, concurrent requests, and avoid memory-hungry parsers. `Content-Length` is a useful header hint for early rejection, **not a substitute** for counting actual bytes received.

### 10.4. Do Not Treat Handler Callbacks as Arbitrary Blocking I/O Hooks

`BodyHandler` is invoked once status/headers arrive, before the subscriber processes the body. If building a custom handler/subscriber, you must understand `Flow`'s demand, completion, and cancellation mechanics; do not mix long blocking business logic into client I/O callbacks without understanding the scheduler and deadlock risks.

For most ordinary GET/POST tasks, the built-in `BodyHandlers` are sufficient; there is no need to write a custom reactive subscriber.

### 10.5. Request Bodies May Not Be Replayable

A `BodyPublisher` reading from an `InputStream` supplied by a `Supplier` may not be replayable. When designing retries, make sure the request body can be safely **recreated** and the server has appropriate idempotency semantics. Do not assume every publisher or POST request can be sent multiple times.

## 11. Common Mistakes and Fixes

| Misconception | Consequence | How to Fix |
| --- | --- | --- |
| "`send` returning means status is 2xx." | Treats 404/500 as success | Check `response.statusCode()` per target API contract |
| "`send` always finishes downloading the entire body." | With `ofInputStream`, stream left unread/unclosed | Distinguish accumulating vs. streaming handlers; close/consume stream |
| "Without a timeout, the request will still finish quickly on its own." | Threads hang / no active deadline | Set request timeout, connect timeout, and cancellation policy |
| "`connectTimeout` is the total request timeout." | Ignores server processing/transfer time | Set `HttpRequest.timeout` separately |
| "`404` makes `send` throw `IOException`." | Mishandles HTTP error branch | Read `HttpResponse` and check status |
| "`ofString` always uses the machine's default charset." | Decodes text wrongly | `ofString()` inspects `Content-Type` then falls back to UTF-8; or pass charset explicitly |
| "Sending JSON with `ofString` auto-generates Content-Type." | Server fails to parse format | Explicitly set `Content-Type: application/json` |
| "By default the client follows all redirects." | 3xx responses handled wrongly | Default is `Redirect.NEVER`; configure explicitly if needed |
| "Timeout/interrupt means the server never processed it." | Retries can duplicate transactions | Use idempotency and confirmation policies |
| "Every client must call `close()` on Java 11." | Code does not compile on Java 11 | Track lifecycle per version; do not call APIs only in newer JDKs |
| "Creating a new client per call is free." | Loses connection reuse, increases resources | Reuse client per configuration |
| "`ofString` fits any file download." | Can consume huge amounts of RAM | Use `ofInputStream` or `ofFile`, enforce limits |
| "`send` is synchronous so the app needs no concurrency control." | Multiple requests can still occupy many threads | Manage threads, deadlines, and concurrent work count |
| "No need to inspect error body." | Loses debugging/UX details | Parse error body per status and endpoint contract, avoiding secret logging |

## 12. Checklist When Writing Synchronous HTTP Call Functions

- [ ] `HttpClient` is created with appropriate TLS/proxy/redirect/timeout settings and can be reused.
- [ ] URIs are validated according to data source and host/scheme limits if input is untrusted.
- [ ] `HttpRequest` has the right method (GET/POST/...), valid headers, and `timeout(Duration)`.
- [ ] `BodyHandler<T>` matches content type, charset, and memory limits.
- [ ] After `send`, code **classifies the HTTP status** before treating the body as valid success data.
- [ ] Distinguishes `IOException`, timeouts, and `InterruptedException`; preserves/restores interrupt if caught without rethrowing.
- [ ] For streaming bodies, reads to end or closes; never leaves connections/resources dangling.
- [ ] Enforces timeouts, response size limits, and concurrency caps for untrusted endpoints.
- [ ] Retries POST/PUT only per API contract and proper idempotency.
- [ ] Tests cover HTTP 2xx, 4xx/5xx, timeouts, empty bodies, charsets, and large responses.
- [ ] Code targeting Java 11 does not accidentally use APIs added only in newer JDKs.

## 13. Self-Check Questions

**Question 1.** `send(request, BodyHandlers.ofString())` receives a `404` response. Must it throw an exception merely because of `404`?

**No.** 404 is an HTTP status; when sending/receiving completes without I/O error, `send` returns `HttpResponse<String>`. The application checks `statusCode()` itself.

**Question 2.** When using `BodyHandlers.ofInputStream()`, why can calling `response.body().read(...)` still block after `send` returns?

**Because** `send` may return once status and headers are received while the streaming body is still arriving. Calling `read` must wait for body bytes; read/close the stream properly.

**Question 3.** Are `connectTimeout(3s)` and `request.timeout(10s)` one and the same mechanism?

**No.** Connect timeout applies to establishing a new connection, while request timeout applies to the request per the request contract. The two have different purposes.

**Question 4.** Why should you consider `Thread.currentThread().interrupt()` after catching `InterruptedException` if not rethrowing it?

**Because** catching `InterruptedException` clears the thread's interrupt status. Restoring the flag lets higher management layers know the task must stop.

**Question 5.** `send` times out while sending a POST to create an order. Should you immediately resend it?

**Not automatically.** The server may have already created the order. You need an idempotency key, status check, or retry rules provided by the API.

**Question 6.** If you want to process a 100 MiB response without holding all of it in a `String`, which handler do you pick?

**You can choose** `ofInputStream` to read incrementally or `ofFile` to write to a file. You still need size limits, time limits, and cleanup.

**Question 7.** Why is `BodyHandlers.ofString(StandardCharsets.UTF_8)` often more predictable than `ofString()` for a fixed-UTF-8 endpoint?

**Because** it specifies the charset explicitly; `ofString()` can otherwise choose a charset from the server's `Content-Type` header.

## Official References — Java 11 and Modern JDKs

- [`HttpClient` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): `send`, `sendAsync`, client configuration, and exceptions.
- [`HttpRequest.Builder` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): `GET`, `POST`, headers, URI, timeout.
- [`HttpRequest.BodyPublishers` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html): `ofString`, `ofFile`, `ofInputStream`, and charsets.
- [`HttpResponse` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.html): status, headers, body, URI, and HTTP version.
- [`HttpResponse.BodyHandlers` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): `ofString`, `ofByteArray`, `ofInputStream`, `ofFile`, and `discarding`.
- [`HttpTimeoutException` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpTimeoutException.html): timeout exception under the `IOException` hierarchy.
- [`HttpClient` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html): verifying the `send` contract remains and lifecycle APIs in modern JDKs.
- [`HttpServer` — JDK 11](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): loopback server used specifically in the test fixture.

**Key takeaway:** `HttpClient.send` blocks the calling thread and returns `HttpResponse<T>` when a response is received per `BodyHandler<T>`. HTTP status is data that must be inspected; timeouts and I/O errors have separate handling branches; streaming bodies still require consumption or closing. Setting timeouts, reusing clients, and picking appropriate handlers keep Java 11+ applications correct and durable on modern JDKs.