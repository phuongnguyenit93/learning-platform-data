# HTTP Response: BodyHandlers.ofByteArray() and discarding() in Java 11+

> **Scope:** Two ways to handle an HTTP response body using the standard `java.net.http.HttpResponse.BodyHandlers` API: **`ofByteArray()`** when you need to retain response bytes, and **`discarding()`** when you only need metadata such as status code or headers. Both were introduced in **Java 11**, continue to be supported on modern JDKs, and do not depend on third-party HTTP libraries.

## 1. Objectives and big picture

After this lesson, you will be able to:

1. Choose `HttpResponse.BodyHandlers.ofByteArray()` or `HttpResponse.BodyHandlers.discarding()` accurately based on how the response will be read.
2. Understand the meaning of `HttpResponse<byte[]>` versus `HttpResponse<Void>` and the value of `response.body()`.
3. Know when `HttpClient.send` returns: with these two handlers, the response data has already been processed before a normal result is returned.
4. Distinguish an **empty response body**, a **discarded response body**, and **error HTTP statuses** such as `404`.
5. Test GET requests against a local HTTP server checking codes `200`, `404`, and `204` without needing the Internet.
6. Analyze differences in **RAM, bandwidth, and byte processing**; avoid using `ofByteArray()` for very large or untrusted content.
7. Handle timeouts, I/O, interrupts, charsets, content length, and resource lifecycles sensibly.
8. Write tests with explicit assertions rather than only checking that `send` does not throw an exception.

A typical synchronous call looks like:

~~~java
HttpResponse<byte[]> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofByteArray());
~~~

And when you do not want to retain the body:

~~~java
HttpResponse<Void> response = client.send(
        request,
        HttpResponse.BodyHandlers.discarding());
~~~

These are **two illustrative snippets** inside a method that already has `client`, `request`, and handling for `IOException` and `InterruptedException`; they are not standalone programs.

**Common ground:** Regardless of which handler you use, you still have `statusCode()`, `headers()`, `uri()`, `version()`, and `request()` on the response. The biggest difference is **whether `body()` is retained**.

## 2. Reading the API contract: BodyHandler, BodySubscriber, and HttpResponse<T>

In Java 11, `HttpClient` provides:

~~~java
<T> HttpResponse<T> send(
        HttpRequest request,
        HttpResponse.BodyHandler<T> responseBodyHandler)
        throws IOException, InterruptedException;
~~~

This is a **simplified signature to explain the API**, not a method to declare in your own program.

Once the client receives the response status and headers, `BodyHandler<T>` decides which `BodySubscriber<T>` will consume the response body content. Afterward, `HttpResponse<T>` holds the response metadata along with the corresponding `T`.

Two factory methods:

~~~java
// Returns BodyHandler<byte[]>: stores content into a byte array.
HttpResponse.BodyHandlers.ofByteArray();

// Returns BodyHandler<Void>: consumes and discards the content.
HttpResponse.BodyHandlers.discarding();
~~~

- **`ofByteArray()`** creates a subscriber that collects the body into a `byte[]`. When `send` returns normally with this handler, the byte array already holds the entire body received by the handler.
- **`discarding()`** creates a subscriber that does not retain body content and completes with a result of type `Void`. In normal usage, `response.body()` returns **`null`**.
- **`HttpResponse<T>`** still exposes the HTTP status code and headers **regardless** of whether the handler retains the body.
- These built-in handlers **do not classify statuses** as 2xx, 4xx, or 5xx to alter handling. They accept the body per the specified handler; the application checks `statusCode()` separately.
- Unlike a handler returning `InputStream`, these two handlers **do not return a body stream that the caller must still read**. A `send` call using them finishes consuming/discarding the response body before returning a successful result.

### How important is the generic type?

| Handler | Return type of `send` | `response.body()` | Primary purpose |
| --- | --- | --- | --- |
| `BodyHandlers.ofByteArray()` | `HttpResponse<byte[]>` | `byte[]` array containing the body | Reading byte content for processing |
| `BodyHandlers.discarding()` | `HttpResponse<Void>` | `null` per body-discarding subscriber behavior | Only need status/headers, do not keep data |
| `BodyHandlers.ofString(charset)` | `HttpResponse<String>` | Decoded string | Small text with known charset |
| `BodyHandlers.ofInputStream()` | `HttpResponse<InputStream>` | Stream for caller to read/close | Streaming and byte limits |
| `BodyHandlers.ofFile(path)` | `HttpResponse<Path>` | Destination file path | Saving body to disk |

You cannot write:

~~~java
// Wrong generic type:
HttpResponse<String> r = client.send(
        request, HttpResponse.BodyHandlers.ofByteArray());
~~~

Because `ofByteArray` creates a `BodyHandler<byte[]>`, not a `BodyHandler<String>`. Type safety catches type mismatches at compile time.

## 3. When should you use ofByteArray()?

Use `ofByteArray()` when you **must process response data** and can safely hold the entire content in memory, for example:

- **Small** binary files: thumbnails, digital signatures, documents with strict size thresholds.
- Data whose checksum/hash must be computed after receiving everything.
- **Small** text content where you want to explicitly choose the charset to convert bytes to `String`.
- Calling an API with a small response where you want to retain all bytes for custom protocol inspection.
- Tests that need to compare the exact bytes returned by the server.

Example inside a method that already has `client` and `request`:

~~~java
HttpResponse<byte[]> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofByteArray());

int status = response.statusCode();
byte[] content = response.body();

if (status >= 200 && status < 300) {
    // Only parse when matching the API contract.
    System.out.println("Received bytes: " + content.length);
} else {
    System.err.println("HTTP status: " + status);
}
~~~

Points to remember:

- `content.length` is the **byte count**, not the Unicode character count.
- With valid data, `byte[]` contains the body **after the Java HTTP Client has handled the necessary HTTP layer**. Do not treat this array as proof you have the exact raw wire bytes on the socket, such as HTTP framing/chunk metadata.
- `ofByteArray` does not inspect MIME type or `Content-Type` to convert to a JSON object automatically. To parse JSON, you need an appropriate parser and schema.
- `ofByteArray` **does not enforce a configurable size limit via parameter**. If the server sends a large body, the client can accumulate lots of data on the heap.
- The received `byte[]` belongs to the caller to process; there is no `close()` needed on the byte array itself. However, holding a reference too long keeps the data occupying memory.

**Do not read an unbounded body from an untrusted source and only check `body.length` afterward.** By the time `send` returns, the large array has already been allocated. Checking size **after reading finishes** is useful for validation, not for preventing RAM growth in time.

## 4. When should you use discarding()?

Use `discarding()` when the **response body is unnecessary for the next decision**, for example:

- Checking whether an endpoint responds and reading its status code.
- Reading a header returned by the server without needing the body content.
- Calling an API where you only need success/failure via status and do not need the body.
- Responses containing data that should not be kept in RAM or logged.
- Requests like `HEAD`, where the response has no body by protocol.

Example:

~~~java
HttpResponse<Void> response = client.send(
        request,
        HttpResponse.BodyHandlers.discarding());

int status = response.statusCode();
String traceId = response.headers()
        .firstValue("X-Request-Id")
        .orElse("(missing)");

System.out.println("status=" + status);
System.out.println("requestId=" + traceId);
System.out.println("bodyIsNull=" + (response.body() == null));
~~~

**Illustrative snippet:** requires `client`, `request`, imports, and exception handling; the `X-Request-Id` value depends on the server.

### Does discarding() make the server stop sending the body?

**No.** `discarding()` states that **the client does not keep the body as a result object**. It does **not** turn GET into HEAD, does not tell the server you do not want the data, and **does not guarantee bandwidth savings**.

Specifically:

- The server may still send the full body over HTTP; the client receives the bytes and throws them away.
- `discarding()` saves **body-accumulation memory** compared to `ofByteArray()`, yet **does not mean** zero network, time, or CPU cost.
- With a GET request to a very large file, discarding may still receive substantial network data before `send` completes. If you do not need the body, consider **HEAD** when the endpoint supports it and the semantics fit.
- If you actually want to halt downloading a specific payload, you need a cancellation mechanism or a different request strategy; do not treat `discarding` as a cancel operation.

### Void and null differ from byte[0]

- `HttpResponse<Void>` is the right type for discarding; `body() == null` is the normal value.
- `HttpResponse<byte[]>` from `ofByteArray()` can contain a **zero-length** array when a response has no body, such as status 204.
- **`null` and `new byte[0]` do not mean the same thing** in Java. Therefore, do not call `response.body().length` on a discarding result.

## 5. Complete Java 11+ program: comparing both handlers

This example starts a **local HTTP server** on `127.0.0.1`, using an OS-assigned port, then sends GET requests via `HttpClient`. It needs no DNS, Internet, or external APIs, so it can run and be tested repeatably.

The server simulates three routes:

- `/data` → `200` with text response body `Hello Java`.
- `/missing` → `404` with body `Not found`.
- `/empty` → `204 No Content`, no body.

Create the file **`ResponseBodyHandlersDemo.java`**:

~~~java
import com.sun.net.httpserver.HttpServer;

import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class ResponseBodyHandlersDemo {
    static HttpRequest request(String base, String path) {
        return HttpRequest.newBuilder(URI.create(base + path))
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/", exchange -> {
            try {
                String path = exchange.getRequestURI().getPath();

                int code = "/data".equals(path)
                        ? 200
                        : "/empty".equals(path) ? 204 : 404;

                byte[] bytes = (
                        code == 200 ? "Hello Java" : "Not found"
                ).getBytes(StandardCharsets.UTF_8);

                exchange.getResponseHeaders().set(
                        "Content-Type", "text/plain; charset=UTF-8");

                if (code == 204) {
                    exchange.sendResponseHeaders(204, -1);
                } else {
                    exchange.sendResponseHeaders(code, bytes.length);
                    try (OutputStream out = exchange.getResponseBody()) {
                        out.write(bytes);
                    }
                }
            } finally {
                exchange.close();
            }
        });

        server.start();

        try {
            String base = "http://127.0.0.1:"
                    + server.getAddress().getPort();

            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(3))
                    .version(HttpClient.Version.HTTP_1_1)
                    .build();

            // A. Retain body as byte[].
            HttpResponse<byte[]> full = client.send(
                    request(base, "/data"),
                    HttpResponse.BodyHandlers.ofByteArray());

            System.out.println(
                    "data.status=" + full.statusCode());
            System.out.println(
                    "data.bytes=" + full.body().length);
            System.out.println(
                    "data.text=" + new String(
                            full.body(), StandardCharsets.UTF_8));

            // B. Discard body: keep only status/headers and metadata.
            HttpResponse<Void> ignored = client.send(
                    request(base, "/data"),
                    HttpResponse.BodyHandlers.discarding());

            System.out.println(
                    "discard.status=" + ignored.statusCode());
            System.out.println(
                    "discard.bodyIsNull="
                            + (ignored.body() == null));

            // C. HTTP 404 is still an HTTP response whose body can be read.
            HttpResponse<byte[]> missing = client.send(
                    request(base, "/missing"),
                    HttpResponse.BodyHandlers.ofByteArray());

            System.out.println(
                    "missing.status=" + missing.statusCode());
            System.out.println(
                    "missing.text=" + new String(
                            missing.body(), StandardCharsets.UTF_8));

            // D. HTTP 204 contains no body.
            HttpResponse<byte[]> empty = client.send(
                    request(base, "/empty"),
                    HttpResponse.BodyHandlers.ofByteArray());

            System.out.println(
                    "empty.status=" + empty.statusCode());
            System.out.println(
                    "empty.bytes=" + empty.body().length);
        } finally {
            server.stop(0);
        }
    }
}
~~~

### Compiling and running

A full JDK includes module `jdk.httpserver` specifically for **building a test server**. Client-side code uses only the standard `java.net.http` module. You can run it with:

~~~bash
javac --add-modules jdk.httpserver ResponseBodyHandlersDemo.java
java --add-modules jdk.httpserver ResponseBodyHandlersDemo
~~~

**Verified stdout from running the program on the JDK:**

~~~text
data.status=200
data.bytes=10
data.text=Hello Java
discard.status=200
discard.bodyIsNull=true
missing.status=404
missing.text=Not found
empty.status=204
empty.bytes=0
~~~

### Analyzing each output

1. `"Hello Java"` has **10 ASCII characters and 10 UTF-8 bytes**, so `full.body().length == 10`; `new String(..., UTF_8)` reconstructs the exact string.
2. The same `/data` endpoint is called a second time with `discarding()`. This time the status is still **200**, but `body()` is **null** because the subscriber does not store the response body.
3. `/missing` returns **404** and body `Not found`. `ofByteArray()` still collects the bytes of the error body; `send` does not throw an exception just for 404.
4. `/empty` returns **204 No Content**; with `ofByteArray()`, the body has **0 bytes**. This is a completed response containing no content, distinct from a `null` body due to discarding.
5. `HttpClient` is reused across requests; `server.stop(0)` runs in `finally`. The example uses `throws Exception` to keep the demonstration concise; in real applications, handle `IOException` and `InterruptedException` per layer.
6. `HttpClient.Version.HTTP_1_1` is only used to keep the minimal HTTP server fixture compatible/predictable. Real applications can use HTTP/2 when both client and server support it.

**Note:** `com.sun.net.httpserver.HttpServer` lives in JDK module `jdk.httpserver` for demos/tests, and is not part of `java.net.http.HttpClient`. If a runtime image strips this module, the demo will not run until the module is provided. In production, HTTP servers are typically managed by dedicated frameworks and deployment setups.

## 6. Status, headers, and body are three independent pieces of information

Neither handler determines business success for the request. The caller must check the HTTP status:

~~~java
HttpResponse<byte[]> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofByteArray());

if (response.statusCode() >= 200
        && response.statusCode() < 300) {
    processBytes(response.body());
} else {
    reportFailure(response.statusCode());
}
~~~

**This is illustrative code**, not standalone: `processBytes` and `reportFailure` are hypothetical helpers; you must declare `client`, `request`, and handle exceptions.

With `discarding()`:

~~~java
HttpResponse<Void> response = client.send(
        request, HttpResponse.BodyHandlers.discarding());

if (response.statusCode() == 204) {
    System.out.println("No Content");
} else if (response.statusCode() >= 400) {
    System.err.println("HTTP status=" + response.statusCode());
}
~~~

You still receive metadata even when not retaining the body:

| Information | Retained by both handlers? | Notes |
| --- | --- | --- |
| `statusCode()` | **Yes** | Classify 2xx, 3xx, 4xx, 5xx per target API |
| `headers()` | **Yes** | Read via `firstValue`/`allValues`; do not assume every header exists |
| `uri()` | **Yes** | May differ from request URI if the client allows redirects |
| `version()` | **Yes** | Actual HTTP version |
| `request()` | **Yes** | Corresponding request |
| Body as `byte[]` | **Only `ofByteArray()`** | Only use when payload is small enough |
| No body retained in response | **`discarding()`** | Body of type `Void`, normally `null` |

### 6.1. Error responses can still have bodies

The server may return:

~~~text
HTTP/1.1 404 Not Found
Content-Type: application/json

{"error":"item_not_found"}
~~~

The snippet above is an **illustrative HTTP response sample**, not a fixed output of the program in section 5.

- `ofByteArray()`: `body` holds the bytes representing the error JSON; the application can decode/parse it after checking status.
- `discarding()`: still sees `404` and headers, but **no longer has the error content** to display or parse.
- Both **do not automatically throw `IOException` just because `status == 404`**. An `IOException` indicates a real I/O error or an issue while processing the response.

**Choose the handler based on diagnostic needs:** if the system needs error bodies from the API, use a body-retaining handler **with an appropriate cap**, or select a subscriber based on status. Do not call `discarding` and then try to parse a body from `response.body()` afterward.

### 6.2. 204 and 304: no body by protocol semantics

A `204 No Content` response has no body. `304 Not Modified` is also a status without response content per HTTP semantics. With `ofByteArray` on a normal response containing no body, an empty byte array is the appropriate result. In the demo, `204` yields `empty.body().length == 0`.

**Do not equate** an empty response with failure: `204` can be a success result. Conversely, a `200` with an empty body may be valid or abnormal depending on the endpoint contract.

### 6.3. HEAD differs from GET + discarding

`HEAD` asks the server to return only metadata/headers like a corresponding GET **without** a response body. `GET` with `BodyHandlers.discarding()` is still a GET; the server can transmit the body normally and the client discards it.

If you only need `Content-Length`, `ETag`, `Last-Modified`, or to inspect metadata and the endpoint properly supports HEAD, you can use:

~~~java
HttpRequest head = HttpRequest.newBuilder(
        URI.create("https://example.com/resource"))
        .method("HEAD", HttpRequest.BodyPublishers.noBody())
        .build();

HttpResponse<Void> response = client.send(
        head, HttpResponse.BodyHandlers.discarding());
~~~

This is **illustrative code**, requiring imports and an initialized `client`. Some endpoints do not support HEAD, and headers like `Content-Length` may be missing or fail to reflect transformed payloads; do not rely on a header as the sole guarantee of received size.

## 7. Bytes, charsets, and distinguishing text from binary data

`ofByteArray()` returns the raw bytes of the **received HTTP response body** without automatically decoding text. If the server returns UTF-8:

~~~java
byte[] bytes = response.body();
String text = new String(bytes, StandardCharsets.UTF_8);
~~~

This is an illustrative snippet. Choose the charset per the server contract or a validated `Content-Type` header; `ofByteArray()` does not automatically apply `Content-Type: charset=...`.

### 7.1. One character is not always one byte

For `"Chào"`, Java's `String.length()` is **4 UTF-16 units**, whereas UTF-8 encoding uses **5 bytes**, because `à` encodes to two bytes. Therefore:

~~~java
byte[] data = "Chào".getBytes(StandardCharsets.UTF_8);
System.out.println(data.length); // 5
~~~

This is an illustrative snippet inside a method importing `StandardCharsets`. When measuring body size, use `byte[].length`, not `String.length()`. Emoji or non-BMP characters also differ across UTF-16 code units, Unicode code points, and byte count.

### 7.2. Image/file bytes should not be converted to String arbitrarily

When the body is PNG, PDF, ZIP, or another binary format:

~~~java
HttpResponse<byte[]> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofByteArray());
byte[] binary = response.body();

// Use binary to check magic bytes / checksum / write file;
// do not call new String(binary, UTF_8) arbitrarily.
~~~

The snippet above is not a standalone program and assumes the payload size has been bounded.

Converting binary data to a `String` using any charset and re-encoding it can **alter bytes**, breaking checksums or corrupting files. If you need to save large files, consider `BodyHandlers.ofFile(path)` instead of holding a `byte[]`.

### 7.3. Memory allocation when decoding

After `ofByteArray()` returns, `new String(bytes, charset)` usually creates an additional string representation. While both the byte array and the string coexist, memory usage exceeds the file size alone. This is why you should not default to `ofByteArray` followed by `new String` for every JSON/text response, especially when results can be large.

If you only need small text with a known charset, `BodyHandlers.ofString(StandardCharsets.UTF_8)` gives `HttpResponse<String>` directly.

## 8. Memory limits: the deciding factor when choosing a handler

**`ofByteArray` holds the entire body on the heap.** With a 50 MiB response, you may have a `byte[]` of roughly 50 MiB, not counting intermediate buffers, Java HTTP Client buffers, extra strings, parsers, other requests, and JVM overhead.

Cost comparison table:

| Factor | `ofByteArray()` | `discarding()` |
| --- | --- | --- |
| Stores full body in result | Yes | No |
| Retrieves content to parse/inspect | Yes | No |
| Memory proportional to body size | Yes, potentially huge | Does not accumulate body into result |
| May still receive many bytes over network | Yes | **Yes** |
| Retains status and headers | Yes | Yes |
| Suitable for large response not needing body | No | Often suitable if body transfer cost is acceptable |
| Suitable for large response *needing* processing | Not recommended | No because data is discarded; consider streaming/file |

### 8.1. Content-Length is not a strong enough limit mechanism

A header check:

~~~java
long claimed = response.headers()
        .firstValueAsLong("Content-Length")
        .orElse(-1L);
~~~

only reads **the number declared by the server**, if present. This value may be missing or differ from actual data due to encoding, transport, or source inconsistency. Checking `Content-Length` can be helpful for early rejection, yet **does not replace capping actual received bytes during processing**.

More importantly: with `ofByteArray()`, by the time you have `HttpResponse<byte[]> response`, the body **has already been accumulated in RAM**. Checking `response.body().length > maxBytes` at that point is **too late to prevent allocation**.

### 8.2. If the response is large and still needs processing

Instead of defaulting to `ofByteArray`:

- `BodyHandlers.ofInputStream()` lets you read in chunks, count bytes, and close the stream when a cap is exceeded. Streaming reads **can block** while data is in transit and must use `try-with-resources`.
- `BodyHandlers.ofFile(Path)` writes the body to a file instead of creating a huge array on the heap; the application still needs checks for free disk space, format, write permissions, size, and cleanup.
- A custom `BodyHandler/BodySubscriber` can enforce policies while processing the body, though it requires understanding `Flow.Subscription`, backpressure, and cancellation.
- Bound concurrent requests, timeouts, and post-decompression/parse sizes; capping raw file/byte counts alone does not protect parser CPU and memory.

Illustrating stream reading (inside a method with `client`, `request`, and exception handling):

~~~java
HttpResponse<java.io.InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (java.io.InputStream stream = response.body()) {
    byte[] buffer = new byte[8192];
    long total = 0;
    long maxBytes = 1024L * 1024L;

    while (true) {
        long remaining = maxBytes - total;
        int wanted = (int) Math.min(buffer.length,
                remaining > 0 ? remaining : 1L);
        int n = stream.read(buffer, 0, wanted);

        if (n == -1) {
            break;
        }
        if (n == 0) {
            throw new java.io.IOException("Stream made no progress");
        }
        if (n > remaining) {
            throw new java.io.IOException("Response body too large");
        }

        total += n;
        // Process buffer[0..n) without accumulating the entire body.
    }
}
~~~

**This is an illustrative snippet, not a standalone program.** It uses a fixed buffer and probes 1 extra byte once the cap is reached to detect responses exceeding the cap. In real applications, add time/cancellation policies, cleanup for written data, and parser-layer limits. `stream.read(...)` can block; timeout/deadline configuration must match the `BodyHandler` type and environment.

### 8.3. When many requests run concurrently

If 20 responses run concurrently and each accumulates 10 MiB, the result arrays alone total roughly **200 MiB**, excluding intermediate buffers, parsers, and application state. Therefore, per-request limits must be paired with:

- Reliable maximum body thresholds;
- Concurrency limits on in-flight requests;
- Timeouts and task cancellation;
- Streaming processing for large data;
- Metrics on peak heap, failed request counts, and body sizes.

`discarding()` removes the cost of storing the entire body in a result array, yet still incurs network, I/O buffer, and connection-resource costs. Do not treat it as protection against every form of overload.

## 9. Timeouts, exceptions, and proper handling

Both handlers work with `HttpClient.send(...)` or `sendAsync(...)`. Choosing a handler **does not replace** timeout and error policies.

One way to build a client and request:

~~~java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .build();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.com/resource"))
        .timeout(Duration.ofSeconds(10))
        .GET()
        .build();
~~~

This is **illustrative code** with no fixed output if connecting to a real service.

- `connectTimeout` relates to the time to establish a **new connection**, not the sole deadline for the entire request.
- `HttpRequest.timeout` bounds receiving the response per the request contract; applications must still account for streaming body handlers and network-layer timeouts.
- `send` declares `IOException` and `InterruptedException`. `HttpTimeoutException` is a subtype of `IOException`.
- When `send` receives `404` or `500` as a valid HTTP response, it **does not automatically throw IOException just for the status**.
- If you catch `InterruptedException` without rethrowing it, normally restore the interrupt flag via `Thread.currentThread().interrupt()` and stop the task.

Application-layer handling example:

~~~java
try {
    HttpResponse<Void> response = client.send(
            request, HttpResponse.BodyHandlers.discarding());

    if (response.statusCode() >= 200
            && response.statusCode() < 300) {
        System.out.println("HTTP success");
    } else {
        System.err.println("HTTP status=" + response.statusCode());
    }
} catch (java.net.http.HttpTimeoutException ex) {
    System.err.println("Request timed out");
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    System.err.println("Request interrupted");
} catch (java.io.IOException ex) {
    System.err.println("Network or I/O error");
}
~~~

**Illustrative code:** placed in a method with `client` and `request`. It does not need to read the body, yet still checks status. The catch order is correct because `HttpTimeoutException` is a subclass of `IOException`.

### Exceptions depend on request success, not on the handler

| Case | What can happen | How to interpret |
| --- | --- | --- |
| HTTP 200/204 | `send` returns response | Check business conditions; body may be empty |
| HTTP 404/500 | `send` returns response | Do not treat automatically as I/O error; read `statusCode()` |
| DNS/TCP/TLS failure | `IOException`/subclass | No complete HTTP response available to process |
| Request timeout | `HttpTimeoutException`/subclass | Deadline expired; does not guarantee server did not process |
| Thread interrupted | `InterruptedException` | Handle cancellation or propagate upward |
| Error while handler/stream processes body | May terminate abnormally | Preserve root cause, clean up related resources |

**Note:** A timeout after sending POST does not prove the server did not process the content. Do not blindly retry state-changing requests without an idempotency policy.

## 10. Comparison with other Java 11 handlers

Although this lesson focuses on two handlers, knowing the boundaries helps pick the right one:

| Handler | `HttpResponse<T>` | When to use |
| --- | --- | --- |
| `ofByteArray()` | `HttpResponse<byte[]>` | Need bytes, small and already bounded size |
| `discarding()` | `HttpResponse<Void>` | Only need status/headers, do not care about body |
| `ofString()` / `ofString(charset)` | `HttpResponse<String>` | Small text, defined charset; may inspect `Content-Type` |
| `ofFile(path)` | `HttpResponse<Path>` | Download body to file, avoid large arrays on heap |
| `ofInputStream()` | `HttpResponse<InputStream>` | Streaming, byte limit, caller reads and closes |
| `ofLines()` | `HttpResponse<Stream<String>>` | Process strings line by line; manage stream lifecycle |
| `replacing(U value)` | `HttpResponse<U>` | Discard body and substitute a caller-chosen value |

In particular, `discarding()` **takes no parameters** and returns a `Void` body. If you want to discard the body yet have the response carry a constant value, `replacing(value)` is another handler available since Java 11. Do not assume `replacing` turns the body into real data; it **only substitutes the result value after discarding the bytes**.

### Choosing a handler after receiving status?

`HttpResponse.BodyHandler<T>` is a functional interface: when invoked, it sees `HttpResponse.ResponseInfo` containing status and headers **before the body is received**. This allows an application to select a `BodySubscriber` based on HTTP status.

The following example keeps bytes for 2xx statuses, while for other statuses it **discards the body and returns an empty array**:

~~~java
HttpResponse.BodyHandler<byte[]> handler = info -> {
    int status = info.statusCode();

    if (status >= 200 && status < 300) {
        return HttpResponse.BodySubscribers.ofByteArray();
    }
    return HttpResponse.BodySubscribers.replacing(new byte[0]);
};

HttpResponse<byte[]> response = client.send(request, handler);
~~~

**Illustrative snippet** placed in a method with `client` and `request`, requiring exception handling. Important: this is not a RAM-limiting mechanism for **2xx** bodies, because the success branch still accumulates all data; and an empty array on the error branch **does not mean** the server sent no error content. The application must check status before interpreting the returned array.

If you only need status/headers in all cases, `discarding()` is much simpler and clearer than a custom handler.

## 11. Properly testing each handler's outcome

Even though the demo in section 5 runs, a real test suite should **assert** behavior rather than only visually inspecting console output.

### Core test matrix

| Scenario | Handler | Expectation |
| --- | --- | --- |
| HTTP 200, body `Hello Java` | `ofByteArray` | `statusCode()==200`, `body().length==10`, UTF-8 decodes correctly |
| HTTP 200, same body | `discarding` | `statusCode()==200`, `body()==null` |
| HTTP 404, body `Not found` | `ofByteArray` | `statusCode()==404`, error body bytes still retained |
| HTTP 404, body `Not found` | `discarding` | `statusCode()==404`, `body()==null` |
| HTTP 204, no body | `ofByteArray` | `statusCode()==204`, `body().length==0` |
| HTTP 204, no body | `discarding` | `statusCode()==204`, `body()==null` |
| Body is accented UTF-8 | `ofByteArray` | Compare bytes or decode with same charset; do not use char count as size |
| Binary body | `ofByteArray` | Compare exact bytes, do not decode arbitrarily |
| Any server-returned header | Both | `headers()` still readable |
| Server returns 500 | Both | HTTP response still has status; no default `IOException` |
| Server closes connection abnormally | Both | May produce I/O error |
| Very large body | `ofByteArray` | Do not use in unbounded stress tests; test streaming/cap alternatives |

### Writing assertions without Internet access

With a loopback server returning fixed data like the demo:

~~~java
// Illustrating assertions inside a test method.
if (full.statusCode() != 200 || full.body().length != 10) {
    throw new AssertionError("Wrong byte[] response");
}

if (ignored.statusCode() != 200 || ignored.body() != null) {
    throw new AssertionError("Wrong discarding response");
}

if (empty.statusCode() != 204 || empty.body().length != 0) {
    throw new AssertionError("Wrong empty response");
}
~~~

This is an **illustrative code snippet** using `full`, `ignored`, and `empty` variables created in the demo; it is not a separate program. In JUnit, you can use `assertEquals`, `assertArrayEquals`, `assertNull`, and `assertTrue`; remember to declare the dependency/test runner rather than assuming JUnit is part of Java SE.

Prefer tests using fixed in-process data instead of calling public endpoints: results are deterministic and independent of DNS, TLS, or rate limits. E2E tests against real servers should be a separate layer.

## 12. Common bugs and how to avoid them

| Misconception | Consequence | How to handle |
| --- | --- | --- |
| "`ofByteArray()` returns `String`." | Generic type error / wrong decoding | It returns `byte[]`; decode separately if text |
| "`discarding()` returns an empty byte array." | Can call `.length` on `null` | Use `HttpResponse<Void>`; `body() == null` |
| "`discarding()` also saves bandwidth." | Server may still send a large body | If body isn't needed, consider HEAD or changing API contract |
| "`ofByteArray()` reads at most `Content-Length`." | Risk of accepting huge payloads in RAM | Cap while streaming; do not blindly trust header |
| "`ofByteArray()` auto-parses JSON from `Content-Type`." | No JSON object as expected | Parse per schema after receiving bytes, with size bounds |
| "HTTP 404 makes `send` always throw `IOException`." | Fails to read error responses | Check `statusCode()` and body as needed |
| "HTTP 204 must yield a null body for all handlers." | Confusing empty byte array with null | `ofByteArray` gives `byte[0]`, `discarding` gives `null` |
| "Need to call `close()` on `byte[]`." | Misunderstanding resource lifecycle | Arrays have no `close`; manage references and memory |
| "Switching to discarding makes the request non-blocking." | `send` is still synchronous and consumes body | Use `sendAsync` if an async API is needed |
| "Using `new String(bytes)` is always fine." | Relies on default charset, easily corrupts content | Specify `StandardCharsets.UTF_8` or contract charset |
| "Client returned a response, so business logic succeeded." | May have received 4xx/5xx | Classify HTTP status before processing |
| "Just read big files into `byte[]` and then write to disk." | Wastes unnecessary RAM | Use `ofFile` or process via stream |
| "`HEAD` and `GET + discarding` are identical." | Confuses byte transfer and HTTP semantics | Use the right HTTP method per API |
| "`Content-Length` is always accurate." | Breaks when missing or untrusted | Count actual bytes and enforce limits |
| "404 bodies are always empty." | Misses helpful error messages | Follow server contract and choose a retaining handler if needed |

## 13. HTTP Response code-review checklist

- [ ] Handler chosen based on whether **the body is actually needed**, not out of habit.
- [ ] `HttpResponse<T>` has the matching generic type: `byte[]` or `Void`.
- [ ] `discarding()`'s `body()` is never used as if it were an array or string.
- [ ] HTTP status and headers are handled independently of body; especially for 204/404/500.
- [ ] When retaining bytes, body size is bounded **before/during receipt**, not just after `send`.
- [ ] For text, charset is explicitly defined; for binary, bytes are never decoded arbitrarily.
- [ ] No assumption that discarding saves bandwidth or turns GET into HEAD.
- [ ] For large responses that must be read, `ofInputStream` or `ofFile` is used with proper resource lifecycle.
- [ ] Timeouts, I/O checks, `InterruptedException` handling, and concurrency controls are present.
- [ ] `HttpClient` is reused per configuration; tests run offline with loopback when possible.
- [ ] Code conforms to the required Java 11 level; no newer-JDK APIs are used without noting so.

## 14. Knowledge check

**Question 1.** What return types do the following two calls produce?

~~~java
client.send(request, HttpResponse.BodyHandlers.ofByteArray());
client.send(request, HttpResponse.BodyHandlers.discarding());
~~~

**Answer:** The first returns `HttpResponse<byte[]>`, and the second returns `HttpResponse<Void>`. Both still allow accessing `statusCode()` and `headers()`.

**Question 2.** The server sends HTTP 200 with an 8 MiB body. Does using `discarding()` guarantee using 0 bytes of network traffic?

**No.** The server may still send the entire body. Discarding drops the data instead of storing a result byte array; it is not a bandwidth-reduction mechanism.

**Question 3.** The server returns HTTP 404 with an error JSON. Does `ofByteArray()` immediately throw an exception because the status is not 2xx?

**No.** If transmission/receipt succeeds, `send` returns `HttpResponse<byte[]>` with status 404. You can read the error bytes, and the application decides whether to parse them.

**Question 4.** Can the body of `HttpResponse<Void>` produced by `discarding()` be read with `new String(response.body())`?

**No.** The body type is `Void` and is normally `null`; the content has been discarded and cannot be recovered from the response.

**Question 5.** What array length does `ofByteArray()` return on a `204 No Content` response in the demo?

**0 bytes.** The response contains no body; this differs from a body discarded by `discarding`.

**Question 6.** To get metadata from the server without requesting a body, what can you consider besides `discarding`?

**Use HEAD** when supported by the server. It has different HTTP semantics from GET+discarding and can avoid transmitting the body, though endpoint support must be verified.

**Question 7.** Why is checking `response.body().length <= max` after `send(...ofByteArray())` insufficient to protect RAM?

**Because** the body has already been accumulated into an array before `send` returns. To prevent excessive allocation, you must enforce limits during receipt using streaming or a custom subscriber.

## Official documentation — still applicable

- [Java SE 11: `HttpResponse.BodyHandlers`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — `ofByteArray()`, `discarding()`, and behavior of built-in handlers.
- [Java SE 11: `HttpResponse`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.html) — `statusCode`, `headers`, `body`, `uri`, `version`.
- [Java SE 11: `HttpClient`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html) — `send`, `sendAsync`, exceptions, and client configuration.
- [Java SE 11: `HttpResponse.BodyHandler`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandler.html) — choosing a subscriber once status/headers arrive.
- [Java SE 11: `HttpResponse.BodySubscribers`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html) — `ofByteArray`, `discarding`, and `replacing`.
- [Java SE 26: `HttpResponse.BodyHandlers`](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — core handlers remain supported on modern JDKs.
- [JDK 11: `HttpServer`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html) — local HTTP server used in the example program.

**Key takeaway:** `ofByteArray()` = **retain all body bytes in `HttpResponse<byte[]>`**, suitable when the content is **small enough**. `discarding()` = **consume and discard the body with `HttpResponse<Void>`**, suitable when only status/headers are needed. Neither **automatically treats 4xx/5xx as I/O errors**, and `discarding` **does not automatically stop network data transfer**. These principles have held since Java 11 and still apply on modern JDKs.