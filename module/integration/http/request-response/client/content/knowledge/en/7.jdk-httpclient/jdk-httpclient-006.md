# BodyHandlers for String, Byte Array, File, InputStream, and Publisher

## 1. Context and Goals

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, JDK `HttpClient` is one option for building reliable HTTP clients: constructing URIs, choosing HTTP methods, sending headers and credentials, setting timeouts, receiving responses, handling network errors, conditional retries, and managing connections. This lesson in the **JDK HttpClient** chapter focuses on **`HttpResponse.BodyHandlers`** — the component that determines *how the application consumes the response body*.

The same HTTP response can be received as `String`, `byte[]`, `Path`, `InputStream`, or `Flow.Publisher<List<ByteBuffer>>`. Choosing the wrong type does not just affect data-processing code: it can cause the JVM to hold an entire file on the heap, leave incomplete files behind, exhaust connections, or leave a data stream without a subscriber.

After this lesson, you will be able to:

- Explain the roles of `BodyHandler<T>`, `BodySubscriber<T>`, and the `HttpResponse<T>` type.
- Choose among `ofString`, `ofByteArray`, `ofFile`, `ofInputStream`, and `ofPublisher` for each payload type.
- Distinguish **buffering the entire body** from **returning early to read/subscribe incrementally**.
- Enforce size limits, close streams, handle HTTP errors/statuses, and design timeouts and cancellation for large responses.
- Test slow responses, mid-stream disconnections, unknown-size bodies, and 4xx/5xx errors.

Examples use APIs available since **Java 11**, except where specific versions are noted. The scope of code illustrations is JDK `java.net.http`; when using Spring RestClient/WebClient, principles regarding body lifecycles and resource limits still apply, though the consumption APIs differ.

## 2. From `send` to `BodyHandler<T>`

A basic synchronous call looks like:

```java
HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString()
);
```

The signature of `send` uses generics to bind the response **body type** to the `BodyHandler`:

```java
<T> HttpResponse<T> send(
        HttpRequest request,
        HttpResponse.BodyHandler<T> bodyHandler
) throws IOException, InterruptedException;
```

Simplified flow:

```mermaid
flowchart LR
    A[HttpRequest] --> B[HttpClient.send / sendAsync]
    B --> C[Receive status + headers]
    C --> D[BodyHandler<T>]
    D --> E[BodySubscriber<T>]
    E --> F[HttpResponse<T>]
    F --> G[Application reads T]
```

`BodyHandler<T>` is a **strategy that creates a `BodySubscriber<T>`** once response metadata (`statusCode`, headers, HTTP version) is available. The subscriber receives body chunks and produces a result of type `T`. Factories in `HttpResponse.BodyHandlers` let you use common strategies without implementing a subscriber manually.

**Do not confuse `BodyHandlers` and `BodyPublishers`:**

- `HttpResponse.BodyHandlers`: **reads the response body**.
- `HttpRequest.BodyPublishers`: **produces the body to send to the server** (such as `POST`/`PUT`).

Both types contain the word "Publisher" in related contexts, yet they operate on **opposite directions** of an HTTP exchange.

### Quick Matrix

| Factory | `HttpResponse<T>.body()` | Consumption Behavior | Suitable For |
|---|---|---|---|
| `BodyHandlers.ofString()` / `ofString(Charset)` | `String` | Reads entire body then returns result | Small, bounded JSON, text, errors |
| `BodyHandlers.ofByteArray()` | `byte[]` | Reads entire body onto heap | Small binaries, hashes/signatures, custom-parsed formats |
| `BodyHandlers.ofFile(path, ...)` | `Path` | Writes body to file, completes before returning response | Large downloads, saving reports/files |
| `BodyHandlers.ofInputStream()` | `InputStream` | `send()` may return after headers; caller reads further | Sequential/blocking streaming processing |
| `BodyHandlers.ofPublisher()` | `Flow.Publisher<List<ByteBuffer>>` | `send()` may return after headers; subscriber processes body later | Asynchronous pipelines and backpressure |

**Important point:** With `ofInputStream()` or `ofPublisher()`, returning from `send()` **does not mean the entire body has been read**. Conversely, `ofString`, `ofByteArray`, and `ofFile` usually complete body consumption before returning `HttpResponse`. This changes where errors, timeouts, and resource cleanup must be handled.

## 3. Preparing a Shared Client

In integration applications, create a shared `HttpClient` across multiple requests rather than constructing a new one each time:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/reports/quarterly"))
        .timeout(Duration.ofSeconds(15))
        .header("Accept", "application/octet-stream")
        .GET()
        .build();
```

In the snippets below, `client` and `request` denote two variables initialized as above; each example is **an independent call**, not a pipeline calling five times consecutively. For methods with side effects such as POST, never replay a request just to try different `BodyHandler`s.

`connectTimeout` applies to new connections; `request.timeout` follows request-lifecycle semantics. When reading `InputStream` or `Publisher` after `send()` returns, you must control both **body consumption time** and an overall application-level deadline. Do not rely solely on a timeout intended for connection establishment.

## 4. `BodyHandlers.ofString()` — Receiving Small Text and JSON

```java
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
);

int status = response.statusCode();
String text = response.body();

if (status == 200) {
    System.out.println("Text length = " + text.length());
} else {
    System.err.println("Upstream HTTP status = " + status);
}
```

Characteristics:

- `ofString()` (no arguments) determines the charset from the `Content-Type` header if suitable information exists; falls back to UTF-8 if no valid charset is determined.
- `ofString(StandardCharsets.UTF_8)` decodes explicitly using UTF-8 per the application's decision, without inferring charset from the server.
- The body is assembled into a single `String` in memory. The character string's memory footprint can differ from the byte count received; large payloads increase heap usage and garbage collector pressure.
- `send()` still returns a response when HTTP status is 400, 404, or 503; `BodyHandler` **does not automatically convert** error HTTP statuses into `IOException`.

**When to use:** Short JSON responses, configurations, text, or error messages with a bounded size at the integration layer.

**When not to use:** Large files, endpoints with unbounded bodies, or long-running event streams. The `Content-Length` header is not an absolute safety limit: the server may use chunked transfer or send unexpected amounts of data. If strict size limits are required, read incrementally and count **actual bytes received**.

### Charset and JSON

Modern JSON over HTTP is typically exchanged in UTF-8. Explicitly choosing UTF-8 avoids ambiguity when headers are unclear; however, do not force UTF-8 on endpoints specified to use another charset. When parsing JSON, handle invalid payloads, empty bodies (e.g., 204), and business errors separately.

## 5. `BodyHandlers.ofByteArray()` — Preserving Raw Bytes

```java
import java.net.http.HttpResponse;
import java.security.MessageDigest;
import java.util.HexFormat;

HttpResponse<byte[]> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofByteArray()
);

if (response.statusCode() != 200) {
    throw new IllegalStateException(
            "Unexpected HTTP status " + response.statusCode());
}

byte[] bytes = response.body();
byte[] sha256 = MessageDigest.getInstance("SHA-256").digest(bytes);
String checksum = HexFormat.of().formatHex(sha256);
System.out.println("Bytes: " + bytes.length + ", SHA-256: " + checksum);
```

`HexFormat` appeared in **Java 17**, so the checksum example uses Java 17+; `ofByteArray()` itself has existed since Java 11.

The advantage is **no charset decoding step**, allowing the application to verify signatures, hashes, or parse binary formats. Nevertheless, the entire `byte[]` still resides on the heap when `send()` returns. Reading files of hundreds of MB into byte arrays can cause severe memory pressure, especially across concurrent requests or when parsing libraries copy data.

**When to use:** Small binary payloads, small blobs from APIs, or formats requiring exact byte handling.

**Do not assume:** `ofByteArray()` is "streaming" just because the HTTP client receives chunks underneath. From the caller's perspective, `send()` still waits to assemble **a complete byte array**.

## 6. `BodyHandlers.ofFile()` — Writing to Disk

When a response is a report file or large dataset to persist, writing directly to a file avoids holding the entire payload in heap.

```java
import java.io.IOException;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

Path downloadDir = Path.of("downloads");
Files.createDirectories(downloadDir);

// Create a unique temporary name to avoid collisions across concurrent downloads.
Path temporary = Files.createTempFile(downloadDir, "report-", ".part");

try {
    HttpResponse<Path> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofFile(
                    temporary,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)
    );

    if (response.statusCode() != 200) {
        throw new IOException("Upstream returned " + response.statusCode());
    }

    Path target = downloadDir.resolve("report.bin");
    Files.move(temporary, target); // Do not silently overwrite an existing file.
    System.out.println("Saved: " + target);
} finally {
    Files.deleteIfExists(temporary); // Delete temp file if download/move fails.
}
```

Important caveats:

1. `HttpResponse<Path>.body()` is the file path where the body handler wrote the data, **not the file's byte contents**.
2. `ofFile()` can write the body **even when the status is 404 or 503**. That is why the example writes to a temporary file and only publishes the official name after checking the status.
3. If the request fails mid-transfer, the temporary file may contain **incomplete contents**. Delete the temporary file and never expose it as a successful result.
4. Use destination paths controlled by the application. Never take filenames directly from URLs, `Content-Disposition`, or user input to construct paths without checking for traversal/symlinks and permissions.
5. Writing to disk avoids heap retention, yet **does not automatically limit disk usage**. Enforce quotas, maximum sizes, and cleanup policies for temp files.
6. `Files.move` in the example does not mandate `ATOMIC_MOVE`; if atomic publishing is required, evaluate filesystem support and handle non-atomic moves. Also avoid overwriting according to business policy.

`ofFile(Path)` also has an overload without `OpenOption`. When security control and overwrite prevention matter, explicitly decide temp file creation, write options, and target file policies rather than assuming the API always creates a new file.

**When to use:** Downloading reports, exports, or large artifacts, especially when downstream only needs to read the file after the download completes.

**When not to use:** Responses that may be non-terminating streams (SSE or long streams), or when you need to process chunks immediately as data arrives instead of waiting for completion.

## 7. `BodyHandlers.ofInputStream()` — Sequential On-Demand Reading

`ofInputStream()` returns `HttpResponse<InputStream>`. Once response headers arrive, `send()` can return while the body is still downloading; the caller actively reads chunks via `InputStream.read()`.

```java
import java.io.IOException;
import java.io.InputStream;
import java.net.http.HttpResponse;
import java.security.MessageDigest;
import java.util.HexFormat;

HttpResponse<InputStream> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofInputStream()
);

// Close the stream on both success and error-status paths.
try (InputStream body = response.body()) {
    if (response.statusCode() != 200) {
        throw new IOException("Upstream returned " + response.statusCode());
    }

    final long maxBytes = 25L * 1024 * 1024; // Example: 25 MiB
    MessageDigest digest = MessageDigest.getInstance("SHA-256");
    byte[] buffer = new byte[8 * 1024];
    long total = 0;

    int count;
    while ((count = body.read(buffer)) != -1) {
        if (count > maxBytes - total) {
            throw new IOException("Response exceeds size limit");
        }
        digest.update(buffer, 0, count);
        total += count;
    }

    System.out.println("Received " + total + " bytes");
    System.out.println(HexFormat.of().formatHex(digest.digest()));
}
```

Here the hashing algorithm processes bytes incrementally, keeping an 8 KiB buffer instead of allocating a `byte[]` the size of the entire body. `InputStream` remains a **blocking** API: if the server sends part of the data and stalls, `read()` can wait, so appropriate deadlines/cancellation are needed for the consumption phase.

**Most important lifecycle rule:** Always close `response.body()` with `try`-with-resources. If the caller only checks status and exits the method without closing/consuming the stream, HTTP resources can remain held and put pressure on the connection pool. Closing the stream before reading to completion may prevent the connection from being reused, yet it is still necessary to release resources.

Errors can happen **after `send()` has already returned normally**:

- Server drops the socket mid-body → `body.read()` can throw `IOException`.
- Payload exceeds limit → code stops reading and closes the stream.
- Reading exceeds business deadline → the application layer must actively stop, close the stream, or cancel the entire operation per policy.

With `ofInputStream()`, `request.timeout(...)` **should not be treated as a deadline guarantee for all stream reading after `send()` returns**. When designing end-to-end timeouts, measure from request start until **data reading/writing finishes**, not just until headers arrive.

### 7.1. Special Case: HTTP Errors with Bodies

If the server returns `404` with a JSON error body, that body still belongs to the `InputStream`. You can read **at most a small bounded amount** for diagnostics, then close it. Never hold unbounded response data in heap just because of a 500 error.

## 8. `BodyHandlers.ofPublisher()` — Flow Processing and Backpressure

This is an advanced choice when the application needs to coordinate asynchronous pipelines, receiving body chunks via `java.util.concurrent.Flow`.

```java
import java.net.http.HttpResponse;
import java.nio.ByteBuffer;
import java.util.List;
import java.util.concurrent.Flow;

HttpResponse<Flow.Publisher<List<ByteBuffer>>> response =
        client.send(request, HttpResponse.BodyHandlers.ofPublisher());

Flow.Publisher<List<ByteBuffer>> publisher = response.body();
// Must subscribe to receive and process the entire body.
```

**Read the exact data type carefully:** Each `onNext` signal carries a **`List<ByteBuffer>`**, not a single `ByteBuffer` or `byte[]`. One `subscription.request(1)` requests **one emitted item** (i.e., one list of buffers), *not exactly one byte*. The size and count of buffers in each list depend on the implementation and network traffic.

A `Flow.Subscriber` has four callbacks:

| Callback | Purpose |
|---|---|
| `onSubscribe(Subscription)` | Receives handle to request data or cancel. |
| `onNext(List<ByteBuffer>)` | Processes the emitted chunk/batch. |
| `onError(Throwable)` | Asynchronous error while emitting/consuming body. |
| `onComplete()` | Entire body received normally. |

**Backpressure** mechanism: the subscriber calls `request(n)` when ready to receive more; the publisher must not push unbounded data beyond requested demand. This helps when downstream processing is slower than the network, though **it does not automatically make heavy blocking I/O inside `onNext` safe**. For time-consuming processing or disk writes, design bounded executors/queues.

### 8.1. Example Subscriber Computing SHA-256 with Size Limit

The code below receives each `List<ByteBuffer>`, updates the digest, requests **one batch at a time**, and cancels the subscription if the limit is exceeded. Uses Java 17+ for `HexFormat`.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Flow;

public final class ResponseDigestSubscriber {

    public static CompletableFuture<String> sha256(
            Flow.Publisher<List<ByteBuffer>> publisher, long maxBytes) {
        if (maxBytes < 0) {
            return CompletableFuture.failedFuture(
                    new IllegalArgumentException("maxBytes < 0"));
        }

        final MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException e) {
            return CompletableFuture.failedFuture(e);
        }

        CompletableFuture<String> result = new CompletableFuture<>();

        publisher.subscribe(new Flow.Subscriber<List<ByteBuffer>>() {
            private Flow.Subscription subscription;
            private long totalBytes;

            @Override
            public void onSubscribe(Flow.Subscription s) {
                this.subscription = s;
                s.request(1); // Receive one batch; decide next request after processing.
            }

            @Override
            public void onNext(List<ByteBuffer> buffers) {
                for (ByteBuffer buffer : buffers) {
                    int size = buffer.remaining();
                    if (size > maxBytes - totalBytes) {
                        subscription.cancel();
                        result.completeExceptionally(
                                new IOException("Response too large"));
                        return;
                    }

                    digest.update(buffer); // Consumes the remaining portion of the buffer.
                    totalBytes += size;
                }
                subscription.request(1);
            }

            @Override
            public void onError(Throwable error) {
                result.completeExceptionally(error);
            }

            @Override
            public void onComplete() {
                result.complete(HexFormat.of().formatHex(digest.digest()));
            }
        });

        return result;
    }
}
```

Usage example with `sendAsync`:

```java
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> digestFuture = client
        .sendAsync(request, HttpResponse.BodyHandlers.ofPublisher())
        .thenCompose(response ->
                ResponseDigestSubscriber.sha256(
                        response.body(),
                        25L * 1024 * 1024
                ).thenApply(hash -> {
                    // Body consumed even when HTTP status is unsuccessful.
                    if (response.statusCode() != 200) {
                        throw new IllegalStateException(
                                "HTTP status " + response.statusCode());
                    }
                    return hash;
                }));
```

When `sendAsync` completes, the application only has `HttpResponse<Publisher<...>>`; **`digestFuture` represents the result after the subscriber finishes consuming the body**. In the example, even HTTP error responses are subscribed to and consumed (with bounds) to avoid leaving an unhandled publisher behind.

**Limitations of the instructional example:** In production, connect cancellation/deadlines from `digestFuture` back to the subscription and HTTP exchange, handle synchronous exceptions that may happen during `subscribe`, and ensure no slow writes or heavy work execute on the callback thread. If you do not need Flow/backpressure programming, `ofInputStream()` is often easier to control.

### 8.2. Why Not Retain or Re-Read `ByteBuffer` Arbitrarily?

`ByteBuffer` has `position` and `limit` fields and may be direct/read-only. Never assume `buffer.array()` is always valid; it can throw `UnsupportedOperationException`. `MessageDigest.update(ByteBuffer)` in the example reads the remaining portion and advances `position`. If you need to hand off chunks to another thread, design clear ownership/copying/buffer pooling; do not hold buffer references indefinitely assuming the data can be reused like an isolated array.

### 8.3. When Should You Choose Publisher?

Choose it when downstream already uses a Flow pipeline, needs to coordinate receive and consumption rates, or when you want a custom subscriber moving data through multiple stages. When integrating with Reactor, use an appropriate adapter and understand cancellation/backpressure semantics; JDK's `Flow.Publisher` **is not automatically a Reactor `Flux`**.

A common mistake is creating `HttpResponse<Publisher<...>>` and neither subscribing, cancelling, nor closing its lifecycle. Then the body is not consumed properly and connections may stay open for a long time. Subscribe/cancel promptly, and only publish business results once the publisher signals `onComplete`.

## 9. Comparing Memory Cost, Completion, and Resource Release

```mermaid
flowchart TD
    A[Know response type and size?] --> B{Short and text data?}
    B -->|Yes| C[ofString]
    B -->|No| D{Small binary, needs random access?}
    D -->|Yes| E[ofByteArray]
    D -->|No| F{Just need to save a complete file?}
    F -->|Yes| G[ofFile + temp file]
    F -->|No| H{Program has a Flow pipeline?}
    H -->|Yes| I[ofPublisher + Subscriber]
    H -->|No| J[ofInputStream + try-with-resources]
```

| Criterion | String | byte[] | File | InputStream | Publisher |
|---|---|---|---|---|---|
| Holds entire body on heap | Yes | Yes | No (writes file) | No if processed incrementally | No if subscriber processes incrementally |
| `send()` completes before body is fully read | No, in typical usage | No | No | **Possibly** | **Possibly** |
| Who manages subsequent lifecycle? | Caller manages result on heap | Caller manages result on heap | Caller manages file and temp cleanup | Caller **must close stream** | Caller **must subscribe/cancel** |
| Can control piece-by-piece processing? | No | No | No from caller while downloading | Yes, via `read()` | Yes, via `request(n)` |
| Where body-read errors appear | Usually inside `send`/future | Usually inside `send`/future | Usually inside `send`/future; partial file may remain | Can occur during `read` after `send` | `onError` or future/downstream completion |
| Main risks | Heap/charset | Heap and data copying | Disk quota, partial/corrupt files | Forgetting close, unbounded blocking read | Forgetting subscribe/cancel, wrong backpressure |

**A body handler is not a retry mechanism.** Regardless of which type you pick, the HTTP client may have already sent the request and the server may have executed the operation before response download fails. For calls with side effects like POST, retry only if the business contract guarantees idempotency (such as server-supported idempotency keys), time budget remains, and a clear policy exists.

## 10. HTTP Statuses, Errors, and Timeouts by Body Type

### 10.1. Handlers Do Not Classify 4xx/5xx Automatically

All the factories above can receive bodies from error-status responses. If you use `ofFile` for a download URL and upstream returns a 500 error in JSON, the saved file may contain **error JSON**, not the report. If using `ofPublisher`, seeing 503 headers is no excuse to abandon the publisher.

A safe processing order:

1. Receive the response and **read status and headers**.
2. For full-body handlers, inspect status then classify errors and handle received data.
3. For streams/publishers, still **close, consume with bounds, or cancel** the body on error-status paths.
4. Record metrics for `upstream`, endpoint template, status, bytes, latency, and error type — avoid logging tokens, cookies, or sensitive bodies.
5. Retry only when the request is safe, the error qualifies, time remains, and cancellation has not been triggered.

When you need to choose a strategy based on headers/status **before deciding how to process the body**, you can write a custom `HttpResponse.BodyHandler<T>`. `BodyHandler.apply(ResponseInfo)` receives status/headers and returns an appropriate `BodySubscriber<T>`. This is a useful extension when an endpoint has a huge success body but small error bodies, avoiding forcing both through the same type.

### 10.2. Errors from Streams and Publishers Can Arrive Late

- `ofString` / `ofByteArray` / `ofFile`: body-receive errors usually surface while `send()` waits or fail the `sendAsync()` future.
- `ofInputStream`: `send()` may return normally; errors can occur inside `InputStream.read()`. Avoid catching `IOException` only around `send()` and ignoring stream reading.
- `ofPublisher`: errors can arrive via `onError` after `HttpResponse` is already returned. Do not mark success until the subscriber reaches `onComplete`.

`InterruptedException` when calling `send()` is a cancellation signal for the waiting thread. Propagate it if the API allows; if catching and translating into another exception, restore `Thread.currentThread().interrupt()`. Additional blocking/cancellation points may exist while reading streams or awaiting future completion.

### 10.3. A Per-Call Deadline Must Include Consuming the Body

Suppose the download SLA is **10 seconds**. If `send(ofInputStream())` returns after 200 ms, yet the code reads the stream for another 30 seconds, the SLA has been violated even though `send()` did not time out.

The design should bound at least: **connect time**, **response wait time**, **body read time**, **total task limit**, **retry attempt count**, and **total bytes**. When the deadline expires, stop consumption, close `InputStream`, or cancel `Subscription`/exchange per the chosen method; do not keep retrying while ignoring cancellation reasons.

## 11. Testing Abnormal Network Conditions

Use a controllable HTTP test server (such as JDK's `com.sun.net.httpserver.HttpServer`, WireMock, or MockWebServer) to return deterministic payloads and deliberately drop or slow down responses.

| Scenario | What to Verify |
|---|---|
| 200 UTF-8 text and non-UTF-8 charset | `ofString` decodes properly per chosen charset; does not corrupt characters. |
| 200 binary with 0x00 bytes and non-UTF-8 byte sequences | `ofByteArray` preserves raw bytes; does not convert arbitrarily to `String`. |
| 200 large file, response cut off mid-way | `ofFile` does not publish partial file; temp file is cleaned up. |
| Server returns 404 JSON for file download URL | Does not rename error JSON file as a successful report. |
| Server sends headers, pauses several seconds, then sends body | Distinguish when `send(ofInputStream/ofPublisher)` returns vs. when body completes. |
| `InputStream` reads a few chunks then server drops socket | Error during `read` is classified, stream always closes. |
| Publisher emits multiple small batches | `request(1)` means one batch, `onComplete` confirms completion; no unbounded buffering. |
| Publisher cancelled or errors mid-stream | `cancel`/`onError` are not ignored; business future does not hang. |
| Missing or wrong `Content-Length`, response exceeds limit | Limit is based on **actual bytes consumed**, not trusting the header. |
| 100 concurrent downloads | Measure heap, disk, connections, open responses, and p95/p99. |

Especially with `ofPublisher`, tests should verify the subscriber requests data batch by batch and terminates properly on errors/cancellation; avoid "tests" that only check `sendAsync` returned headers.

## 12. Practical Exercise

**Context:** An integration service needs to call three upstreams:

- `GET /orders/{id}` returns around 3 KiB of JSON.
- `GET /documents/{id}` returns PDFs ranging from a few KiB to hundreds of MiB.
- `GET /events` returns continuous data chunks with unknown end time.

**Requirements:** Do not hold large files in heap, do not expose partial files as valid results, do not exhaust connection pools, enforce data and deadline limits; clearly record HTTP 429/503, timeouts, and I/O errors.

**Tasks:**

1. Choose a `BodyHandler` for each upstream and explain why based on **size, processing model, and lifecycle**.
2. Implement safe PDF downloading using a temporary file; move to the official path only when status is valid and download completed.
3. Implement an `ofInputStream` version computing an incremental hash, capped at 20 MiB, closing the stream across all paths.
4. Implement a `Subscriber` requesting one batch at a time from `ofPublisher`, counting bytes, and reacting properly to `onError`/`onComplete`/`cancel`.
5. Use a local server sending slow responses, mid-stream drops, 503 JSON, large bodies, and empty bodies; observe heap, open requests, time to headers, and time **until the entire body completes**.

**Success Criteria:** Preserve exact data types; do not misparse error statuses; clean up temp files; close streams; never abandon publishers; tests prove handling of cancellation, size limits, deadlines, and network errors.

## 13. Summary

- `ofString`: convenient for **small** text/JSON, watch charsets and heap size.
- `ofByteArray`: preserves bytes for **small** binary payloads, still brings the entire body onto the heap.
- `ofFile`: writes data to disk, suited for large downloads; must handle statuses, temp files, and cleanup.
- `ofInputStream`: reads sequentially on demand; **close the stream** and bound time/size.
- `ofPublisher`: enables asynchronous pipelines and backpressure; **subscribe/cancel**, handle `onError`, and confirm completion only on `onComplete`.

**Self-Check Questions:** Why does `send(ofInputStream())` returning not guarantee the body finished downloading? If `ofFile()` is called on a URL returning HTTP 404, what might the file on disk contain? Why does `Flow.Subscription.request(1)` not mean "read one byte"? Answering these questions determines how safely an HTTP client operates when the network and upstreams are unstable.
