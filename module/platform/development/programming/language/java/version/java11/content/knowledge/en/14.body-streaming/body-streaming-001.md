# `BodyHandlers.ofInputStream()` and Responsibility for Closing the HTTP Response Stream in Java 11+

## 1. The problem: streaming the response without buffering it all in RAM

Starting with **Java 11**, the HTTP Client API in `java.net.http` allows receiving the **response body** as an `InputStream`:

```java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());
```

Unlike `BodyHandlers.ofString()` or `BodyHandlers.ofByteArray()`, this approach **does not need to wait for the entire response body to download** before passing the body value to the caller. When `HttpClient.send(...)` returns an `HttpResponse<InputStream>`, the HTTP response headers have already been received, while the content bytes **may still be arriving**. The `response.body()` method returns a stream that the application reads incrementally.

For example, an API returns a 2 GB file: if you use `ofByteArray()`, the data must be accumulated into a large byte array (or it may run out of memory); if you use `ofInputStream()`, the application can process 8 KB chunks and immediately forward them to the destination. That only limits **client-side intermediate memory** if the processing code actually reads chunk by chunk; if it calls `readAllBytes()` and keeps the whole array, the streaming benefit is lost.

**The most important takeaway:** an application that receives an `InputStream` also takes on the responsibility to **read until EOF or close the stream** when it stops reading. Leaving an unconsumed stream open can retain resources associated with the HTTP exchange and connection for an undesirable duration. This rule still applies on modern JDKs.

## 2. API and response lifecycle

| Component | Type/meaning | What to remember |
| --- | --- | --- |
| `HttpResponse.BodyHandlers.ofInputStream()` | `BodyHandler<InputStream>` | Selects the streaming mechanism for receiving the response body. |
| `HttpClient.send(request, handler)` | `HttpResponse<InputStream>` | With this handler, typically returns after headers are received without needing to read the full body. |
| `response.statusCode()` | `int` | HTTP status code, e.g. 200, 404, 500; does **not** replace handling/closing the body. |
| `response.headers()` | `HttpHeaders` | Metadata already available when the response returns; does not mean the body has been fully received. |
| `response.body()` | `InputStream` | The stream that the application must manage, read, and close properly. |
| `input.read(buffer)` | Number of bytes read or `-1` | `-1` indicates EOF; a single read does not necessarily fill the buffer. |
| `input.close()` | Closes the body stream | Releases/cancels an incomplete exchange; may prevent connection reuse if closed early. |

The resource-release condition stated in the `BodySubscribers.ofInputStream()` documentation: **read the entire body to EOF** *or* **call `InputStream.close()` if unable or unwilling to read it completely**. In practice, you should **always use `try-with-resources`** for the received stream, even when you plan to read to EOF, to guarantee that exception paths also close the resource.

A proper sequence of steps:

1. Build `HttpClient` and `HttpRequest`.
2. Send the request using `BodyHandlers.ofInputStream()`.
3. Obtain `HttpResponse<InputStream>`; at this point you can inspect the HTTP status and headers.
4. **As soon as you obtain the body**, wrap `response.body()` in `try-with-resources`.
5. Read/forward chunk by chunk or intentionally stop early; upon leaving the `try` block, the stream is closed even if reading/parsing fails.

`HttpResponse` is not an object to wrap in `try-with-resources` to close the body. The owned resource that needs closing here is the **`InputStream` from `response.body()`**.

## 3. Standard pattern for processing the full response body

With a real endpoint and potentially large data, use a bounded buffer:

```java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream input = response.body()) {
    byte[] buffer = new byte[8192];
    int n;
    while ((n = input.read(buffer)) != -1) {
        process(buffer, 0, n); // Application-implemented method.
    }
}
```

This snippet is **illustrative code placed inside a method** that already has `client`/`request`, handles or declares `IOException` and `InterruptedException`, and imports `InputStream` and `HttpResponse`. `process(buffer, 0, n)` is only a placeholder name for an application processing operation, **not a JDK API and not a standalone runnable Java program**; the complete program in the next section will use `ByteArrayOutputStream.write`.

Points requiring precision:

- When `read(buffer)` returns `n > 0`, only the slice `buffer[0..n)` was just read. Do not automatically process all 8192 bytes because the last chunk is often shorter.
- `read(...) == -1` is the EOF indicator; do not use `available() == 0` to decide whether the body has ended. `available()` only estimates the number of bytes that can be read without blocking, **not** the total remaining length.
- `InputStream.read` may **block** while waiting for more data from the network; `ofInputStream()` does not make `read` calls non-blocking.
- `Content-Length` (if present) is HTTP metadata about the body size and may be absent; do not rely on a missing or untrusted header value instead of reading to EOF or closing the stream.
- If reading fails with `IOException`, `try-with-resources` still calls `close()`. If `close()` itself also fails, Java preserves/tracks suppressed exceptions according to `try-with-resources` rules.

## 4. Complete, self-contained Java example using a loopback HTTP server

This example creates an **in-process local HTTP server** using the JDK `jdk.httpserver` module so test results do not require Internet access, accounts, or external APIs. The server responds with the same ASCII content each time: `Hello streaming HTTP`.

The client performs two GET requests:

- **Run 1:** reads the entire body with a 6-byte buffer until `-1` (EOF), then closes the stream via `try-with-resources`.
- **Run 2:** reads only the first 5 bytes (`Hello`), then exits the `try` block to **close the body early**. This demonstrates the responsibility to close when not reading completely, without asserting whether the connection is definitely closed or reused.

Create file **`HttpInputStreamCloseDemo.java`**:

```java
import com.sun.net.httpserver.HttpServer;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class HttpInputStreamCloseDemo {
    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/payload", exchange -> {
            byte[] payload = "Hello streaming HTTP"
                    .getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set(
                    "Content-Type", "text/plain; charset=UTF-8");
            exchange.sendResponseHeaders(200, payload.length);

            try (OutputStream output = exchange.getResponseBody()) {
                output.write(payload);
            }
        });
        server.start();

        try {
            int port = server.getAddress().getPort();
            URI endpoint = URI.create(
                    "http://127.0.0.1:" + port + "/payload");

            HttpClient client = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .build();
            HttpRequest request = HttpRequest.newBuilder(endpoint)
                    .GET()
                    .build();

            HttpResponse<InputStream> full = client.send(
                    request, HttpResponse.BodyHandlers.ofInputStream());

            try (InputStream input = full.body()) {
                ByteArrayOutputStream collected =
                        new ByteArrayOutputStream();
                byte[] buffer = new byte[6];
                int count;

                while ((count = input.read(buffer)) != -1) {
                    collected.write(buffer, 0, count);
                }
                System.out.println("fullStatus=" + full.statusCode());
                System.out.println("fullBody=" +
                        collected.toString(StandardCharsets.UTF_8));
            }

            HttpResponse<InputStream> partial = client.send(
                    request, HttpResponse.BodyHandlers.ofInputStream());

            try (InputStream input = partial.body()) {
                byte[] firstFive = input.readNBytes(5);
                System.out.println("partialStatus=" +
                        partial.statusCode());
                System.out.println("firstFive=" +
                        new String(firstFive, StandardCharsets.UTF_8));
                // Do not read the remaining bytes.
            } // Closes the stream even when the body was not fully read.

            System.out.println("streamScopeClosed=true");
        } finally {
            server.stop(0);
        }
    }
}
```

`com.sun.net.httpserver.HttpServer` is an API of the **JDK-bundled `jdk.httpserver` module**, used here to demonstrate loopback HTTP. It is not part of `java.net.http` and is not required for typical HTTP client applications. Using a **full JDK 17+** (source code/HTTP API compatible with Java 11), run:

```bash
javac --add-modules jdk.httpserver HttpInputStreamCloseDemo.java
java --add-modules jdk.httpserver HttpInputStreamCloseDemo
```

**Exact stdout when run in an environment allowing loopback connections:**

```text
fullStatus=200
fullBody=Hello streaming HTTP
partialStatus=200
firstFive=Hello
streamScopeClosed=true
```

Analysis:

1. The server listens on `127.0.0.1` with port `0` so the OS allocates a free port, then the client connects to that allocated port. The program does not print the port number so output does not depend on the chosen port.
2. Run 1 uses `while ((count = input.read(buffer)) != -1)` to accumulate exactly `count` bytes per iteration. The final content is `Hello streaming HTTP`.
3. Run 2 intentionally stops after 5 bytes. `InputStream.readNBytes(5)` (Java 9+) reads up to 5 bytes; with the example's fixed payload, the result is `Hello`. The `try-with-resources` block guarantees `close`, even without further reading.
4. `streamScopeClosed=true` is a line printed by the program **after exiting the try block**, not a confirmation that the TCP socket closed or whether the connection is reused. Reuse behavior depends on the HTTP client/server and the timing of the early close.
5. `finally { server.stop(0); }` stops the demo HTTP server. The server only runs during program execution and leaves no external service running.

In environments where opening loopback ports is blocked, the example may encounter a socket error and fail to produce the stdout above; that does not change the Java API contract. In production systems, replace the demo server with an application-managed endpoint and handle networking, TLS, timeouts, and authentication appropriately.

## 5. Reading to EOF vs. closing early: two valid choices with different impacts

### 5.1. Reading to EOF

Reading until `read(...) == -1` gives the HTTP client the opportunity to receive and process the entire body, complete the exchange, and potentially **reuse the connection** for subsequent requests when protocol/implementation conditions permit.

This is the natural choice if the application needs all the data: file downloads, streaming parsers, processing large CSVs, or copying to an `OutputStream`. After reaching EOF, you should still end the `try-with-resources` scope to keep the stream lifecycle consistent.

### 5.2. Closing before EOF

If the application knows it does not need the rest of the body (for example, only inspecting the first few bytes or encountering an unexpected status), **it is not required to download the whole body** just to reach EOF. Close the stream immediately once you decide to stop reading:

```java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream input = response.body()) {
    byte[] preview = input.readNBytes(128);
    // Process preview then stop; remaining bytes are not needed.
}
```

This is an illustrative snippet inside a method handling checked exceptions. Calling `close()` before EOF may cause the underlying HTTP connection to **be closed or become ineligible for reuse**. This is a **conditional possibility**, not a rule that every early close definitely closes the TCP socket. The application should weigh the benefit of skipping unwanted data against the cost of re-establishing a connection.

### 5.3. Leaving the stream open is the wrong choice

The following snippet is **intentionally wrong regarding resource management**:

```java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

if (response.statusCode() != 200) {
    return; // Wrong: body InputStream was allocated but not closed.
}
```

Even when the server returns `404` or `500`, `BodyHandlers.ofInputStream()` still creates a body stream. Closing the stream only in a "success" branch does not protect error branches. Fix this by **wrapping all status-check and body-handling branches in `try-with-resources`**:

```java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream input = response.body()) {
    if (response.statusCode() != 200) {
        // Decide not to process the error body.
        return; // Before returning, try-with-resources will close input.
    }

    // Read/parse the response body for the success case.
}
```

This is also an illustrative snippet, not a standalone program; the `client`/`request` variables and enclosing method need appropriate context. Do not ignore status codes: HTTP 4xx/5xx statuses **do not automatically throw `IOException`** simply for being application-level errors.

## 6. Comparison with other BodyHandlers

| Handler | `HttpResponse<T>.body()` | When the body is ready / how to use |
| --- | --- | --- |
| `BodyHandlers.ofInputStream()` | `InputStream` | Returns response after headers; **caller must read or close the stream**. Suitable for chunked processing. |
| `BodyHandlers.ofString(StandardCharsets.UTF_8)` | `String` | Waits to read and decode the entire body before completing the response; suitable for small content. |
| `BodyHandlers.ofByteArray()` | `byte[]` | Accumulates the full body into an array; avoid for untrusted data that could be very large. |
| `BodyHandlers.ofFile(path)` | `Path` | Writes body to a file; suitable for direct file downloads after checking path/write permissions/space. |
| `BodyHandlers.discarding()` | `Void` | Receives and discards body content; suitable when data does not need to be read. |
| `BodyHandlers.ofLines()` | `Stream<String>` | Processes line by line and **requires closing `Stream`** if not fully consumed. |
| `BodyHandlers.ofPublisher()` | `Flow.Publisher<List<ByteBuffer>>` | Reactive model; must subscribe and complete/cancel properly; does not replace resource management requirements. |

`ofInputStream()` is an API **for response bodies**. Do not confuse it with `HttpRequest.BodyPublishers.ofInputStream(...)` on the **request body** side: the request API uses a supplier to obtain a stream of **outgoing** data, whereas this article's API provides a stream of **incoming** data.

`BodyHandlers.discarding()` is a clean choice if the application knows upfront that it does not need the body. It **consumes and discards data**, unlike deciding to read a few bytes and then closing early. Which one to choose depends on the response size and connection usage goals.

## 7. Practical considerations in streaming

### 7.1. `read()` itself can block

`send(...)` with `ofInputStream()` may return after headers, while `input.read(...)` still waits for data arriving later. Do not perform long-running reads on a UI thread or an event loop handling many connections. With `sendAsync(...)`, the response future can complete after headers; **owning and closing the `InputStream` remains the application's responsibility**:

```java
client.sendAsync(request, HttpResponse.BodyHandlers.ofInputStream())
        .thenAcceptAsync(response -> {
            try (InputStream input = response.body()) {
                // Read, process, or cancel early as needed.
                input.transferTo(OutputStream.nullOutputStream());
            } catch (IOException ex) {
                throw new java.io.UncheckedIOException(ex);
            }
        }, workerExecutor);
```

This is a **non-standalone illustrative snippet**: `client`, `request`, and `workerExecutor` are application-created objects; `InputStream`, `OutputStream`, `HttpResponse`, and `IOException` must be imported. `workerExecutor` should be an executor dedicated to potentially blocking work. Calling `transferTo(OutputStream.nullOutputStream())` in this example intentionally **consumes and discards the entire body**; if the goal from the start is simply to discard the body, `BodyHandlers.discarding()` is usually simpler.

Note: asynchronous tasks also need error tracking and lifecycle completion mechanisms. Do not simply create a future and abandon it without ensuring the input-handling branch runs.

### 7.2. Do not misunderstand `Content-Length` and `available()`

- `response.headers().firstValueAsLong("Content-Length")` may have no value; HTTP/2 framing or HTTP/1.1 chunked transfer also makes predicting size from a single header unreliable.
- `input.available() == 0` **does not mean EOF**. The stream may simply not have bytes immediately available to read.
- `input.read(buffer)` may return fewer than `buffer.length` bytes without reaching EOF; continue looping as needed.
- `readAllBytes()` and `readNBytes(Integer.MAX_VALUE)` can accumulate excessively large amounts of data. For untrusted responses, use a fixed buffer and cap the number of bytes allowed for processing.

### 7.3. Size limits and safe file downloads

If data from the server is untrusted, control the **actual number of bytes read**, rather than relying solely on `Content-Length`. Illustrative pattern:

```java
long maxBytes = 10L * 1024 * 1024; // 10 MiB.
long total = 0;
byte[] chunk = new byte[8192];
int n;

while ((n = input.read(chunk)) != -1) {
    total += n;
    if (total > maxBytes) {
        throw new IOException("Response body too large");
    }
    // Process only n bytes of chunk.
}
```

This snippet sits inside a `try (InputStream input = response.body())` and requires importing `IOException`. If the limit is exceeded, the exception leaving `try` closes `input`, preventing unwanted continuation of the body download. In real services, consider timeouts, data arrival rates, task cancellation, TLS errors, and concurrent connections.

### 7.4. Byte streams do not automatically decode into text

`InputStream` provides **bytes**, without knowing whether the data is JSON/UTF-8/ZIP. If you need text, use an explicit charset and a decoder capable of handling data spanning multiple chunks; **do not assume each `read` returns a complete sequence of intact characters**. For a small response already read in full, you can construct `new String(bytes, StandardCharsets.UTF_8)`. For large text streams, consider `InputStreamReader` with an appropriate charset or a streaming parser.

If you wrap `response.body()` with `BufferedReader` or `InputStreamReader`, putting the wrapper in `try-with-resources` closes the underlying stream when the wrapper closes; do not create a wrapper and neglect its lifecycle.

### 7.5. Distinguishing closing the body, closing the client, and cancelling a future

- **Closing the response body**: `InputStream.close()` ensures the lifecycle of the response processing handed to the caller is terminated.
- **Closing/configuring the client**: is a separate concern; it does not replace managing each response body. On Java 11, `HttpClient` is **not** an `AutoCloseable` object to wrap in `try-with-resources`; software design typically reuses the client.
- **Cancelling asynchronous processing**: cancelling the future should not be treated as the sole substitute for `close()` on a body stream already obtained. If the application already holds the stream, close it when stopping processing.

## 8. Common mistakes and fixes

| Mistake | Consequence / how to fix |
| --- | --- |
| Obtaining `response.body()` and neither reading nor closing it | HTTP exchange may retain resources; use `try-with-resources`. |
| Seeing `send()` return and assuming the body finished downloading | With `ofInputStream()`, the response may be ready **right after headers**; reading the body continues when the caller invokes `read`. |
| Returning early on status 404 without closing | Place `try (InputStream input = response.body())` before the status check branch. |
| Assuming early `close()` always preserves keep-alive | Closing before EOF **may** close the underlying connection, preventing reuse. |
| Processing `buffer.length` bytes each iteration regardless of `read`'s return value | Leads to writing stale bytes/corrupt data; process only the `n` bytes just received. |
| Using `available()==0` as EOF | Wrong; only `read()==-1` indicates EOF. |
| Using `readAllBytes()` for multi-GB data | Can run out of RAM; process chunk by chunk and enforce a data limit. |
| Using `ofInputStream()` but forgetting to consume the stream in `sendAsync` | Future may complete while the body goes unconsumed; ensure a clear consumer and lifecycle. |
| Decoding UTF-8 text per chunk with `new String(chunk, UTF_8)` | Can split multi-byte characters across chunks; use a streaming decoder/reader. |
| Thinking `InputStream.close()` also closes `HttpClient` | It closes only this exchange's body stream; it does not "close the client". |
| Seeing HTTP 500 and assuming `send` throws an exception | The server can return a normal `HttpResponse`; check `statusCode()` and still close the body. |

## 9. Self-check

**Question 1:** With `BodyHandlers.ofInputStream()`, when `client.send(...)` returns, has the response body been completely received?

**Answer:** Not necessarily. Headers have been read, while the body may still be transferring and the application reads it via `InputStream`.

**Question 2:** If you only want to read the first 1 KB of a 100 MB response, what should you do after reading that 1 KB?

**Answer:** Close `InputStream` using `try-with-resources` immediately upon stopping reading. You may lose connection reuse; do not leave the stream open and abandoned.

**Question 3:** Can you use `input.available() == 0` to determine whether EOF has been reached?

**Answer:** No. EOF is when `read(...)` returns `-1`; `available()==0` can merely indicate no bytes are currently ready without blocking.

**Question 4:** Why is `try-with-resources` necessary if the loop already reads to EOF?

**Answer:** To ensure the stream is closed on paths with exceptions, early returns, or future logic changes.

**Question 5:** If the server returns `404`, is the client still responsible for closing the stream?

**Answer:** Yes. The HTTP status does not remove the responsibility to read to EOF or close the body; create the `try` scope and decide how to handle the status inside it.

**Question 6:** How do `BodyHandlers.ofInputStream()` and `BodyPublishers.ofInputStream(...)` differ?

**Answer:** `BodyHandlers` processes the **incoming response body**; `BodyPublishers` supplies the **outgoing request body**. The data direction and stream ownership responsibilities differ.

**Key takeaway:** `BodyHandlers.ofInputStream()` lets you **receive a response and stream-process its body** right after headers, making it well suited for large data. However, the application **must read to EOF or close `InputStream`**, and should use `try-with-resources` for safety on all paths. **Closing early can forfeit connection reuse**; neither reading nor closing is a resource management bug.

**Official documentation:** [Oracle Java SE 11 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html); [Oracle Java SE 11 — HttpResponse.BodySubscribers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html); [Oracle Java SE 25 — HttpResponse.BodySubscribers](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html); [JDK 11 — module jdk.httpserver](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.httpserver/module-summary.html).
