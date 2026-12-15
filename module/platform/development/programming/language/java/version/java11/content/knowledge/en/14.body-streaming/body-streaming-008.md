# Draining, Cancelling, or Closing the Body to Release Resources — Body Streaming in Java 11+

## 1. The problem: receiving HttpResponse does not mean the body has finished reading

Java 11 provides `java.net.http.HttpClient` and `HttpResponse.BodyHandlers` for handling response bodies. With full-buffering handlers such as `ofString()` or `ofByteArray()`, by the time `client.send(...)` returns, the body has already been read and converted into the result object.

However, with **streaming** handlers such as `ofInputStream()`, `ofLines()`, and `ofPublisher()`, `client.send(...)` can return `HttpResponse<T>` **as soon as the response headers have been received, while body bytes are still arriving over the network**. In that situation, holding onto a body without reading further, closing, or cancelling can retain resources tied to the HTTP exchange, affect the connection pool, and leave the request incomplete.

Core principle:

> **Once you obtain a streaming response body, the application must actively drive it to a terminal state:** either **read it to completion** (EOF/`onComplete`) or **close/cancel** it if you do not want to read further.

This knowledge **still applies today** on Java 11 and modern JDK releases. Nor is it limited to `2xx` success responses: `4xx`/`5xx` responses also have bodies that may need closing or consumption in the same way.

This lesson focuses on **streaming response body** resources, not to be confused with `HttpRequest.BodyPublisher`, which supplies data in the **outgoing upload** direction.

## 2. Choosing a BodyHandler and the corresponding termination duty

`HttpResponse.BodyHandlers` offers multiple data-handling strategies:

| BodyHandler | Type of `response.body()` | When is body handling considered done? | What the caller must do |
| --- | --- | --- | --- |
| `ofString()` | `String` | Body has been collected and decoded before returning response | No need to close `String` |
| `ofByteArray()` | `byte[]` | All bytes have been collected | No need to close the array; watch memory usage |
| `ofFile(path)` | `Path` | Body has been written to file before returning response | Manage output file and file errors per business rules |
| `discarding()` | `Void` (usually `null`) | Body data was received and discarded | Suitable when content is not needed |
| `ofInputStream()` | `InputStream` | **Body may not be fully received yet** | Read to EOF or call `close()` |
| `ofLines()` | `Stream<String>` | **Body may not be fully received yet** | Read all lines or call `close()` |
| `ofPublisher()` | `Flow.Publisher<List<ByteBuffer>>` | **Body may not be fully received yet** | **Subscribe once**, demand data until completion/error, or call `Subscription.cancel()` |

**Do not infer** that `response.statusCode() == 200`, or the existence of the `HttpResponse` object, means body bytes have already been consumed. With streaming handlers, the **body object itself** is where the caller must finish the lifecycle.

Example handler choices:

- API returning a small JSON payload: `ofString()` is convenient to read it all.
- Downloading a large file: `ofFile(path)` or `ofInputStream()` with a bounded copy loop.
- Reading line-delimited data: `ofLines()`; close the stream even if reading only a few lines.
- Asynchronous pipeline with backpressure: `ofPublisher()`; ensure requesting until terminal signal or cancelling.
- Content unneeded: `discarding()` instead of opening a stream and abandoning it.

## 3. `ofInputStream()`: read to EOF or close the stream

### 3.1. Reading completely with try-with-resources

`BodyHandlers.ofInputStream()` returns `HttpResponse<InputStream>`. In Java 11, the response can return immediately after headers are read; `InputStream` is where remaining bytes arrive.

For small, trusted bodies:

```java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream in = response.body()) {
    byte[] data = in.readAllBytes(); // Only suitable when size is bounded.
    System.out.println("Received bytes: " + data.length);
}
```

This is a **code snippet** requiring `client` and `request` variables, plus imports and handling for `IOException`/`InterruptedException`. `readAllBytes()` is available in Java 11. Reading until `-1`/EOF means the entire content was received; `try`-with-resources also ensures `close()` is called if reading fails.

**Memory note:** for large or untrusted bodies, never call `readAllBytes()` unconditionally because it can exhaust RAM. Read in chunks, enforce a total byte limit, and close in `finally`/try-with-resources.

### 3.2. Chunked streaming with size control

The following snippet demonstrates bounded reading without accumulating everything into a large array:

```java
long maxBytes = 10L * 1024 * 1024; // Example 10 MiB limit.
long received = 0;

HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream in = response.body()) {
    byte[] buf = new byte[8192];
    int n;
    while ((n = in.read(buf)) != -1) {
        if (n > maxBytes - received) {
            throw new IOException("Response body exceeds size limit");
        }
        received += n;
        // Process exactly buf[0..n); e.g., write to an OutputStream.
    }
}
```

If the limit is exceeded, throwing the exception inside `try` still triggers `close()` to release resources. Checking `n > maxBytes - received` avoids overflowing the limit; real applications also need timeouts, reception rate controls, and safe output destination handling.

### 3.3. Need only a portion? Close early, do not leave the body dangling

For example, reading only the first 5 bytes:

```java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream in = response.body()) {
    byte[] prefix = in.readNBytes(5);
    System.out.println(new String(prefix, StandardCharsets.UTF_8));
} // Closes even though the entire body was not read.
```

`InputStream.readNBytes(int)` was introduced in Java 9 and works in Java 11. When you do not want to read further, **`close()` is the proper way to terminate**.

**Consequence:** closing `InputStream` before EOF **may cause the underlying HTTP connection to close and become unavailable for reuse**. This is a trade-off: releasing the exchange early while potentially losing keep-alive benefits. Do not promise that closing early **always** closes only one HTTP/2 stream or **always** closes the entire TCP connection; behavior depends on protocol and implementation.

**Never drain a huge response from an untrusted source just to keep a connection alive.** When content is unneeded or exceeds resource limits, closing early is an intentional choice.

## 4. `ofLines()`: `Stream<String>` must also be closed

`BodyHandlers.ofLines()` returns `HttpResponse<Stream<String>>` and decodes text using the response charset. This `Stream<String>` is **I/O-backed**, unlike pure in-memory streams such as `List.stream()`.

Reading all lines:

```java
HttpResponse<Stream<String>> response = client.send(
        request, HttpResponse.BodyHandlers.ofLines());

try (Stream<String> lines = response.body()) {
    lines.forEach(System.out::println);
}
```

If only the first line is needed:

```java
HttpResponse<Stream<String>> response = client.send(
        request, HttpResponse.BodyHandlers.ofLines());

try (Stream<String> lines = response.body()) {
    String first = lines.findFirst().orElse("<empty>");
    System.out.println(first);
} // findFirst() stops early; close() cleans up resources.
```

These are **illustrative snippets** inside a method handling `IOException`/`InterruptedException`. With I/O streams, **terminal operations do not automatically guarantee resource closure when reading only partially**. `findFirst()`, `limit(n)`, and `anyMatch(...)` can stop before the whole response is consumed. Therefore **use try-with-resources** even when you intend to process all lines.

When reading to the end of the stream, the exchange can complete normally; `close()` still serves as a safety net for errors or early exit. If closing the stream before full consumption, the connection may not be reused for later requests.

**Avoid passing the stream outside the try scope to close elsewhere without clear ownership.** If a method returns `Stream<String>` to its caller, your API contract must state clearly that the caller is responsible for calling `close()`.

## 5. `ofPublisher()`: subscribe once, consume to terminal or cancel

`BodyHandlers.ofPublisher()` returns:

```java
HttpResponse<Flow.Publisher<List<ByteBuffer>>> response;
```

Once response headers are available, the body may still be transferring. `response.body()` is a `Flow.Publisher` emitting groups of `List<ByteBuffer>`.

**Unlike a request-body publisher:**

- The publisher from `BodyHandlers.ofPublisher()` **can only be subscribed to once**.
- Any subsequent subscriber receives `onError(IllegalStateException)` per contract.
- If you **never subscribe**, the body stream may not be consumed; the request and associated resources may remain retained.
- After subscribing, the caller must **request data** until `onComplete()` or `onError(Throwable)`, **or** call `Flow.Subscription.cancel()` when stopping.

### 5.1. Consuming all data

Conceptual pattern:

```java
response.body().subscribe(new Flow.Subscriber<List<ByteBuffer>>() {
    private Flow.Subscription subscription;

    @Override public void onSubscribe(Flow.Subscription s) {
        subscription = s;
        s.request(1);
    }

    @Override public void onNext(List<ByteBuffer> buffers) {
        for (ByteBuffer part : buffers) {
            // Process part within callback scope.
        }
        subscription.request(1);
    }

    @Override public void onError(Throwable error) {
        // Terminated with error; report status to caller.
    }

    @Override public void onComplete() {
        // Entire body has been consumed.
    }
});
```

This is a **snippet**; synchronization primitives are needed so the caller knows when callbacks finish and can handle errors. The standalone program in Section 7 uses `CountDownLatch` and `AtomicReference<Throwable>` for this purpose.

**Backpressure:** `request(1)` demands one **`List<ByteBuffer>` group**, not one byte. Do not store buffer references in `onNext` and mutate them after the callback returns; process or copy contents per contract.

### 5.2. Do not need everything: cancel the subscription

```java
@Override public void onNext(List<ByteBuffer> chunk) {
    // Obtained enough data to decide not to receive further.
    subscription.cancel();
}
```

This is a **snippet inside a Subscriber implementation** that stored `subscription` from `onSubscribe`. After `cancel()`, **do not assume `onComplete()` or `onError()` will definitely arrive**: cancellation is the subscriber's own proactive termination path.

There is no direct `close()` method on the `Flow.Publisher` returned by `ofPublisher()`. To release the exchange, you must **subscribe once and either consume or cancel**, never abandoning the publisher after `response.body()`.

Cancelling before receiving the full body can cause the HTTP connection to close or reduce reuse; with HTTP/2, cancellation can often act at the stream level, yet you should not rely on a specific transport behavior as a guarantee across all JDK versions.

### 5.3. Custom `BodySubscriber`s must also terminate

If implementing `HttpResponse.BodySubscriber<T>` yourself or using `BodySubscribers.fromSubscriber(...)`, follow these rules:

- In `onSubscribe`, store the `Flow.Subscription`.
- Call `request(n)` to receive data until `onComplete`/`onError`, **or call `cancel()`**.
- If processing encounters an error, stop/`cancel` and report the error properly; do not leave a subscription open without continuing to request.
- Do not retain handed-off `List<ByteBuffer>` or `ByteBuffer` instances to access/mutate them asynchronously in violation of the contract.
- For slow or blocking callbacks, schedule work appropriately so body reception does not stall.

## 6. `ofString`, `ofByteArray`, `ofFile`, `discarding`: when you do not manually close streaming bodies

### Fully buffered: `ofString` and `ofByteArray`

```java
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
String body = response.body();
```

`ofString()` and `ofByteArray()` receive the entire body before `send` returns `HttpResponse`. No `InputStream`/`Stream` is handed to the caller to close, though they can consume substantial memory: do not use them indiscriminately for huge downloads.

### File output: `ofFile`

```java
Path file = Path.of("downloads", "artifact.bin");
HttpResponse<Path> response = client.send(
        request, HttpResponse.BodyHandlers.ofFile(file));
```

Here `response.body()` is the file path already written when the response returns. The caller manages the file per product requirements (checking `statusCode`, size, verifying contents, cleaning up failed/unneeded files). No streaming response `InputStream` is returned by `ofFile` to close manually.

For large payloads, `ofFile` is usually preferable to `ofByteArray`; still protect target paths and enforce download limits per system requirements.

### Content unneeded: `discarding`

```java
HttpResponse<Void> response = client.send(
        request, HttpResponse.BodyHandlers.discarding());

System.out.println(response.statusCode());
```

`discarding()` **consumes and discards the body**. This is clean and explicit when data is not needed, better than using `ofInputStream` and never reading or closing it. Do not assume that `HEAD` or status `204` is the only case without body concerns; pick the handler based on the exchange type and concrete requirements.

## 7. Java 11 verification program: EOF, close, cancel, discarding

The following complete example runs on **Java 11 or newer** without an external Internet server or third-party libraries. It starts a **loopback** HTTP server using module `jdk.httpserver`, serving a 3-line text response and a large response for the cancellation case.

**Test cases:** reading `InputStream` to EOF, closing `InputStream` early, reading all lines, closing `Stream` after reading only the first line, consuming a `Flow` publisher completely, cancelling a `Flow` publisher after the first batch, and discarding a body.

Create file **`StreamingBodyCleanupDemo.java`**:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class StreamingBodyCleanupDemo {
    private static final byte[] TEXT = "alpha\nbeta\ngamma\n"
            .getBytes(StandardCharsets.UTF_8);

    private static void serve(HttpExchange exchange) throws IOException {
        byte[] content;
        if (exchange.getRequestURI().getPath().equals("/large")) {
            content = new byte[65536];
            java.util.Arrays.fill(content, (byte)'x');
        } else {
            content = TEXT;
        }
        exchange.getResponseHeaders().set(
                "Content-Type", "text/plain; charset=UTF-8");
        exchange.sendResponseHeaders(200, content.length);
        try (OutputStream out = exchange.getResponseBody()) {
            out.write(content);
        } catch (IOException expectedIfClientCancelled) {
            // Early close/cancellation can interrupt server-side writing.
        } finally {
            exchange.close();
        }
    }

    private static HttpRequest req(int port, String path) {
        return HttpRequest.newBuilder(
                URI.create("http://127.0.0.1:" + port + path))
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();
    }

    private static String gather(
            Flow.Publisher<List<ByteBuffer>> publisher) throws Exception {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        CountDownLatch done = new CountDownLatch(1);
        AtomicReference<Throwable> failure = new AtomicReference<>();

        publisher.subscribe(new Flow.Subscriber<List<ByteBuffer>>() {
            private Flow.Subscription subscription;

            @Override public void onSubscribe(Flow.Subscription s) {
                subscription = s;
                s.request(1);
            }

            @Override public void onNext(List<ByteBuffer> parts) {
                for (ByteBuffer part : parts) {
                    byte[] chunk = new byte[part.remaining()];
                    part.get(chunk);
                    out.write(chunk, 0, chunk.length);
                }
                subscription.request(1);
            }

            @Override public void onError(Throwable error) {
                failure.set(error);
                done.countDown();
            }

            @Override public void onComplete() {
                done.countDown();
            }
        });

        if (!done.await(5, TimeUnit.SECONDS)) {
            throw new AssertionError("publisher did not terminate");
        }
        if (failure.get() != null) {
            throw new AssertionError("publisher failed", failure.get());
        }
        return new String(out.toByteArray(), StandardCharsets.UTF_8);
    }

    private static boolean cancelOnFirstBatch(
            Flow.Publisher<List<ByteBuffer>> publisher) throws Exception {
        CountDownLatch done = new CountDownLatch(1);
        AtomicBoolean cancelled = new AtomicBoolean();

        publisher.subscribe(new Flow.Subscriber<List<ByteBuffer>>() {
            private Flow.Subscription subscription;

            @Override public void onSubscribe(Flow.Subscription s) {
                subscription = s;
                s.request(1);
            }

            @Override public void onNext(List<ByteBuffer> bytes) {
                cancelled.set(true);
                subscription.cancel();
                done.countDown();
            }

            @Override public void onError(Throwable error) {
                done.countDown();
            }

            @Override public void onComplete() {
                done.countDown();
            }
        });

        if (!done.await(5, TimeUnit.SECONDS)) {
            throw new AssertionError("cancel was not observed");
        }
        return cancelled.get();
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/", StreamingBodyCleanupDemo::serve);
        server.start();

        HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(Duration.ofSeconds(3))
                .build();

        try {
            int port = server.getAddress().getPort();

            HttpResponse<InputStream> streamResponse = client.send(
                    req(port, "/text"),
                    HttpResponse.BodyHandlers.ofInputStream());
            String body;
            try (InputStream input = streamResponse.body()) {
                body = new String(
                        input.readAllBytes(), StandardCharsets.UTF_8);
            }
            System.out.println("input EOF: " + body.replace("\n", "|"));

            HttpResponse<InputStream> early = client.send(
                    req(port, "/text"),
                    HttpResponse.BodyHandlers.ofInputStream());
            byte[] prefix;
            try (InputStream input = early.body()) {
                prefix = input.readNBytes(5);
            }
            System.out.println("input early close: "
                    + new String(prefix, StandardCharsets.UTF_8));

            HttpResponse<Stream<String>> lineResponse = client.send(
                    req(port, "/text"),
                    HttpResponse.BodyHandlers.ofLines());
            List<String> lines;
            try (Stream<String> stream = lineResponse.body()) {
                lines = stream.collect(Collectors.toList());
            }
            System.out.println("lines EOF: " + lines);

            HttpResponse<Stream<String>> shortLines = client.send(
                    req(port, "/text"),
                    HttpResponse.BodyHandlers.ofLines());
            String first;
            try (Stream<String> stream = shortLines.body()) {
                first = stream.findFirst().orElse("<none>");
            }
            System.out.println("lines early close: " + first);

            HttpResponse<Flow.Publisher<List<ByteBuffer>>> pubResponse =
                    client.send(req(port, "/text"),
                            HttpResponse.BodyHandlers.ofPublisher());
            String fromPublisher = gather(pubResponse.body());
            System.out.println("publisher complete: "
                    + fromPublisher.replace("\n", "|"));

            HttpResponse<Flow.Publisher<List<ByteBuffer>>> cancelled =
                    client.send(req(port, "/large"),
                            HttpResponse.BodyHandlers.ofPublisher());
            System.out.println("publisher cancelled: "
                    + cancelOnFirstBatch(cancelled.body()));

            HttpResponse<Void> discarded = client.send(
                    req(port, "/text"),
                    HttpResponse.BodyHandlers.discarding());
            System.out.println("discarded: "
                    + (discarded.statusCode() == 200
                        && discarded.body() == null));

            System.out.println("ALL CHECKS PASSED");
        } finally {
            server.stop(0);
        }
    }
}
```

Compile and run in the directory containing the file; `--release 11` verifies Java 11 APIs and syntax even on machines with newer JDKs:

```bash
javac --release 11 --add-modules jdk.httpserver StreamingBodyCleanupDemo.java
java --add-modules jdk.httpserver StreamingBodyCleanupDemo
```

**Verified compiled/run output:**

```text
input EOF: alpha|beta|gamma|
input early close: alpha
lines EOF: [alpha, beta, gamma]
lines early close: alpha
publisher complete: alpha|beta|gamma|
publisher cancelled: true
discarded: true
ALL CHECKS PASSED
```

Explanation:

1. **`input EOF`:** `readAllBytes()` reads all 3 lines; `|` merely replaces `\n` for easier observation. `try` closes the stream after reading.
2. **`input early close`:** `readNBytes(5)` reads only `alpha`; exiting `try` closes the stream even though the body was not completely read.
3. **`lines EOF`:** `collect` consumes lines `alpha`, `beta`, `gamma`; the stream is still closed by `try`.
4. **`lines early close`:** `findFirst()` only needs one line; closing the stream is mandatory when not reading further.
5. **`publisher complete`:** the subscriber calls `request(1)` per batch, reads each `ByteBuffer`, waits for `onComplete`, and checks there was no `onError`.
6. **`publisher cancelled`:** the callback cancels `Flow.Subscription` after the first batch; the method returns `true` because `cancel()` was called. This case does **not** measure whether the TCP connection closed.
7. **`discarded`:** the handler receives and discards the body itself, returning `Void`; once finished, no streaming body is held by the caller.

This code keeps tests scoped to localhost. `jdk.httpserver` is a standard JDK module, though sandboxed environments restricting loopback may refuse port binding. `gather` accumulates into RAM **only because test data is tiny**; for large responses, process batch by batch instead of buffering everything.

## 8. `sendAsync`, cancellation, and when the exchange actually completes

`HttpClient.sendAsync(request, handler)` returns `CompletableFuture<HttpResponse<T>>`. With streaming handlers, the future may complete when **the response headers and streaming body object are available**, while the body is still arriving.

```java
CompletableFuture<HttpResponse<InputStream>> future =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofInputStream());

HttpResponse<InputStream> response = future.join();

try (InputStream input = response.body()) {
    // Read completely or close early when no more data is needed.
}
```

This is a **code snippet** with declared `client` and `request`. `future.join()` returning **does not guarantee** the stream reached EOF. After receiving the body, you remain responsible for managing its lifecycle.

**`future.cancel(true)` differs from closing an existing body:** when the future has not yet completed, the default Java HTTP Client may attempt to cancel the exchange, yet when cancellation takes effect is not strictly guaranteed. Once the future has returned a response holding an `InputStream`/`Stream`/publisher, do not just cancel the future and abandon the body; **close or cancel the streaming body itself** via its API.

If the thread is interrupted while `send()` waits, `InterruptedException` is a cancellation/failure signal that must be handled. Never catch and swallow the interrupt flag, and never assume the server definitely did not receive the request, as an exchange may have already started.

## 9. Closing the response body vs. closing `HttpClient`

This is a **Java-version difference** that easily causes compile failures if newer APIs are confused with Java 11:

- In **Java 11**, `HttpClient` **does not implement `AutoCloseable`** and lacks `close()`/`shutdown()` lifecycle APIs from newer JDKs. Therefore **do not** write `try (HttpClient client = HttpClient.newHttpClient())` in code targeting `javac --release 11`.
- Starting in **Java 21**, `HttpClient` implements `AutoCloseable` with `close()`, `shutdown()`, `shutdownNow()`, `awaitTermination(...)`, and `isTerminated()`. On JDK 21+, you can actively manage the client's lifecycle too.
- **Even on Java 21+ where `HttpClient` can be closed**, leaving streaming bodies unread/unclosed/uncancelled can keep requests incomplete and **delay or block an orderly shutdown**. Clean up bodies **before** asking the client to close.

Pattern **for JDK 21+ only**, **does not compile with `--release 11`**:

```java
try (HttpClient client = HttpClient.newHttpClient()) {
    HttpResponse<InputStream> response = client.send(
            request, HttpResponse.BodyHandlers.ofInputStream());

    try (InputStream input = response.body()) {
        // Read completely or stop early intentionally.
    }
}
```

This snippet also needs exception handling and a `request` declaration. In Java 11, the right practice is to **reuse a single `HttpClient`** at an appropriate application scope, and **close/fully consume streaming response bodies** after each request. Do not create a new client per call just to avoid managing response bodies, as doing so loses connection pooling benefits.

**Closing `HttpResponse` is not a standard operation:** `HttpResponse` is not an `AutoCloseable` resource. The object to close is `InputStream`, `Stream<String>`, or the subscription depending on the handler used.

## 10. Resources, connection reuse, and untrusted data limits

### Reading completely can enable connection reuse, though not as an absolute guarantee

Once all response bytes are received, the client has the opportunity to finish the exchange and reuse the keep-alive connection if protocol and connection state allow. However, never assert that the exact same socket is definitely reused solely because EOF was reached.

### Closing/cancelling early may sacrifice connection reuse

Closing an `InputStream`, `Stream`, or cancelling `Flow.Subscription` before EOF/`onComplete` may cause the client to close the underlying connection. This behavior is warned about in the Javadoc and is not a "bug" in `close` or `cancel`.

When a response is oversized, untrusted, or no longer relevant, **releasing resources promptly matters more than preserving connection reuse**. Never drain gigabytes just to save one handshake.

### Defining policies for every exit branch

Commonly forgotten cleanup branches:

- Receiving `statusCode >= 400` and throwing an exception before obtaining and closing the body.
- Reading the first 10 lines with `limit(10)`, returning the result, and forgetting to close the stream.
- `Flow.Subscriber` encountering a parse error, stopping `request(n)`, yet failing to cancel the subscription.
- `sendAsync` completing with an `InputStream` while a callback fails to consume/close due to an exception.
- Streaming a file beyond its allowed size without calling `close()` in `finally`.
- Receiving a publisher from `ofPublisher` and never subscribing.

With `ofInputStream` and `ofLines`, put `try`-with-resources immediately after obtaining the body, even when inner code has multiple `return` or `throw` paths. With `ofPublisher`, manage the single subscription with explicit terminal/cancel paths across both success and error branches.

## 11. Common mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Connection pool grows or requests linger | Streaming body was neither consumed nor closed | Drain to EOF or close/cancel |
| `send(...)` returned response, yet resources remain held | Streaming handler needs only headers to return response | Manage `response.body()` lifecycle |
| `findFirst()` grabbed the line, yet the app holds the exchange | Stream stopped early without `close` | Wrap `Stream<String>` in try-with-resources |
| `readNBytes(n)` finished and InputStream was dropped | Read only prefix without closing | Always `close` when stopping early |
| `ofPublisher` processes no data | Forgot to subscribe or forgot `request(n)` | Subscribe **once**, request to terminal or cancel |
| Publisher subscribed twice | `ofPublisher` is a one-shot response publisher | Single subscriber only; second gets `IllegalStateException` |
| Subscriber awaits `onComplete` after cancel | Cancel does not guarantee terminal callbacks | Track cancellation state independently |
| HTTP connection not reused after early close | Client may close transport when body is incomplete | Accept trade-off; drain only when safe/reasonable |
| Closing `HttpClient` hangs during shutdown | Streaming body still open or subscriber stopped requesting/cancelling | Complete/close/cancel all bodies before shutdown |
| Using `try (HttpClient ...)` with `--release 11` | `AutoCloseable` on HttpClient arrived in Java 21 | On Java 11 use try-with-resources only for body streams |
| Calling `readAllBytes` on unbounded data | No cap on body size | Read in chunks with byte limits and deadlines |
| Thinking `HttpResponse` needs `close` | HttpResponse is not AutoCloseable | Close the body or cancel subscription per handler |
| Not handling read errors and cancellation | `IOException` or `onError` occurs mid-stream | Use try-with-resources, log error, and terminate lifecycle cleanly |

## 12. Self-check exercises

**Question 1.** You call `send(request, BodyHandlers.ofInputStream())`, check `statusCode()`, and discard the response. Is that enough to release resources?  
**Answer:** No. You must read the body to EOF or call `close()` if not reading.

**Question 2.** `Stream<String> lines` from `BodyHandlers.ofLines()` calls `findFirst()`. Does it still need `close()`?  
**Answer:** Yes. `findFirst` typically terminates early; the stream holds I/O resources and must be closed.

**Question 3.** Does `BodyHandlers.ofPublisher()` allow subscribing twice like some custom request body publishers?  
**Answer:** No. This response publisher allows **one** subscriber; any subsequent subscription causes `onError(IllegalStateException)`.

**Question 4.** When stopping consumption from a publisher, should you leave the subscription open and stop calling `request(n)`?  
**Answer:** No. Call `cancel()` to terminate intentionally.

**Question 5.** Does closing `InputStream` before EOF guarantee the same TCP connection is reused?  
**Answer:** No. Javadoc warns it may close the connection and prevent reuse.

**Question 6.** Why shouldn't you drain an enormous body just to keep a connection alive?  
**Answer:** Because memory, bandwidth, time, and risks from untrusted sources can outweigh keep-alive savings. Early close/cancel is the right choice.

**Question 7.** In Java 11, can you use `try (HttpClient client = ...)`?  
**Answer:** No, the `HttpClient` API only implemented `AutoCloseable` starting in Java 21. In Java 11, manage resources per streaming body.

## 13. Key takeaways

In **Body streaming** on Java 11+, `HttpResponse` may be returned **before the body is finished reading**. The caller is responsible for completing reception:

- **`ofInputStream()`:** read to EOF or `InputStream.close()`.
- **`ofLines()`:** read all lines or `Stream.close()`.
- **`ofPublisher()`:** subscribe once, request until `onComplete`/`onError` or `Subscription.cancel()`.
- **Data unneeded:** consider `BodyHandlers.discarding()` instead of opening a streaming body and abandoning it.
- **Closing early:** may forfeit connection reuse, yet is essential for resource control.
- **Java 11 vs. Java 21+:** `HttpClient` has an `AutoCloseable` lifecycle starting in Java 21; even then, clean up streaming bodies properly before closing the client.

Do not confuse **receiving status/headers**, **finishing body reads**, **closing the stream**, and **releasing the HTTP exchange** as the same single event.

### Official references that still apply

- [Java 11 — HttpResponse.BodySubscribers: ofInputStream, ofLines, ofPublisher, and close/cancel requirements](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html)
- [Java 11 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html)
- [Java 11 — HttpClient: send and sendAsync](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java 21 — HttpClient: AutoCloseable and close (Since: 21)](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java 25 — HttpClient: streaming/publishing body resources and shutdown](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java 25 — BodySubscribers: current contract](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html)
