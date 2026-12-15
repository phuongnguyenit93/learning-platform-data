# Streaming Body Handlers and the Requirement to Consume or Close the Response Body

In Java 21, `HttpResponse.BodyHandlers.ofInputStream()` lets you receive the response body as an `InputStream` for incremental reading, suited to large payloads or when the application wants direct control over data processing. `BodyHandlers.ofLines()` likewise returns a `Stream<String>` read line by line. Streaming bodies have their own lifecycle: the application must consume them completely or close the stream when it stops reading.

Crucially, the response can be returned as soon as the stream is ready, while the body data is still in transit. Therefore, receiving an `HttpResponse` or having a `CompletableFuture` complete does not mean the entire body has been read. If a stream is neglected, the application can retain resources and reduce HTTP connection reuse.

## 1. BodyHandler and When the Response Is Received

`HttpClient.send()` and `sendAsync()` take a `BodyHandler<T>` to determine how to convert the response body into type `T`. The body handler is applied after the client receives the response headers. From the headers and handler, `HttpClient` creates a `BodySubscriber<T>` to receive the body.

Common body handlers in Java 21:

| Body handler | `HttpResponse.body()` type | How it handles the body |
| --- | --- | --- |
| `BodyHandlers.ofString()` | `String` | Reads and converts the entire body into a string before the response completes. |
| `BodyHandlers.ofByteArray()` | `byte[]` | Reads the entire body into memory. |
| `BodyHandlers.ofInputStream()` | `InputStream` | Returns a stream for the application to read the body incrementally and close itself. |
| `BodyHandlers.ofLines()` | `Stream<String>` | Returns a stream of UTF-8 text lines; must be consumed or closed. |
| `BodyHandlers.ofFile(path)` | `Path` | Writes the body to a file and returns the path once the body has been written. |
| `BodyHandlers.ofPublisher()` | `Flow.Publisher<List<ByteBuffer>>` | Lets the application process data using the reactive streams model and backpressure. |

With `ofInputStream()`, the body subscriber can complete as soon as it supplies the `InputStream`, without waiting for the entire content to be downloaded. As a result, `send()` can return `HttpResponse<InputStream>` while subsequent reads on the stream still wait on the network.

## 2. Reading an `InputStream` with try-with-resources

Always place the response body in try-with-resources so the stream is closed both when reading succeeds and when an exception occurs:

```java
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class StreamBodyExample {
    public static void main(String[] args) throws IOException, InterruptedException {
        HttpClient client = HttpClient.newHttpClient();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://example.com/data"))
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        HttpResponse<InputStream> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofInputStream()
        );

        try (InputStream body = response.body()) {
            System.out.println("HTTP status: " + response.statusCode());

            byte[] buffer = new byte[8_192];
            int count;
            while ((count = body.read(buffer)) != -1) {
                processChunk(buffer, count);
            }
        }
    }

    private static void processChunk(byte[] buffer, int length) {
        // Process the first length bytes of buffer.
    }
}
```

`InputStream.read()` returns `-1` when the end of the body is reached. The loop processes one chunk at a time so the entire response does not need to reside in memory. The `try` block closes the body upon reaching EOF, when `processChunk()` throws an exception, or when the method returns early.

Do not return `response.body()` out of a method that has already closed the stream in `finally` or try-with-resources. If the caller needs to read the body itself, stream ownership must be explicitly transferred to the caller and the caller must be responsible for closing it.

## 3. Reading Line-Oriented Text with `BodyHandlers.ofLines()`

If the response is line-structured UTF-8 text, `BodyHandlers.ofLines()` returns a `Stream<String>`. The stream is read lazily; data is pulled as the pipeline executes. Because `Stream` implements `AutoCloseable`, use try-with-resources:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.stream.Stream;

public class LinesBodyExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://example.com/logs"))
                .GET()
                .build();

        HttpResponse<Stream<String>> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofLines()
        );

        try (Stream<String> lines = response.body()) {
            lines.limit(100).forEach(System.out::println);
        }
    }
}
```

This example processes at most 100 lines. When `limit(100)` terminates early, try-with-resources still closes the stream and releases consumption of the remaining body. If you need to read the entire content, remove `limit()` and process through the end of the stream.

Do not call `parallel()` just to speed up `ofLines()` processing when the pipeline relies on a sequential I/O stream source. If you need to process individual records in parallel, split the data into bounded units of work and dispatch them to an appropriate executor after reading, while controlling backpressure and buffering.

## 4. Close the Body Even When the Status Code Indicates an Error

The body handler is still applied to responses with status codes such as `404`, `429`, or `500`. `HttpClient` does not automatically close the `InputStream` merely because the status is outside the `2xx` range. Even if the application only cares about the status and does not read the error body, it must still close the stream:

```java
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;

public class DownloadWithStatusCheck {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://example.com/file"))
                .GET()
                .build();

        HttpResponse<InputStream> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofInputStream()
        );

        try (InputStream body = response.body()) {
            if (response.statusCode() / 100 != 2) {
                throw new IOException("HTTP request failed: " + response.statusCode());
            }

            try (var output = Files.newOutputStream(Path.of("download.bin"))) {
                body.transferTo(output);
            }
        }
    }
}
```

If error details from the server are needed, read a bounded amount of data before closing the stream. Do not read an unbounded error body into memory, because error payloads can also be very large.

```java
static byte[] readAtMost(InputStream input, int maxBytes) throws IOException {
    if (maxBytes < 0) {
        throw new IllegalArgumentException("maxBytes must not be negative");
    }

    return input.readNBytes(maxBytes);
}
```

After taking the beginning of the error body, close the stream in try-with-resources. Closing the stream before it has been read completely notifies the body subscriber that the application is no longer consuming the content. Subsequent connection reuse depends on the protocol, response state, and implementation; do not assume every early-closed body can reuse the same connection.

## 5. Closing the Stream When Only Part of the Response Is Needed

In some cases only the beginning of the response is needed, such as grabbing a few preview lines or inspecting a header within the content. In that case, you can stop early, but you must still close the stream:

```java
try (InputStream body = response.body()) {
    byte[] preview = body.readNBytes(1_024);
    inspectPreview(preview);
}
```

Do not read a few bytes and then drop the reference to the stream. If the body has not been consumed to the end, failing to close it can keep the subscriber and network resources active. Closing early may cancel the remaining body; if maximum connection reuse is desired and the response body is small, consuming to EOF is often the better choice.

## 6. `sendAsync()` Does Not Mean the Body Stream Has Been Completely Read

With `BodyHandlers.ofInputStream()`, the future from `sendAsync()` can complete as soon as the response and `InputStream` are ready, while body reading still takes place afterward:

```java
var responseFuture = client.sendAsync(
        request,
        HttpResponse.BodyHandlers.ofInputStream()
);

var bodyReadFuture = responseFuture.thenAccept(response -> {
    try (InputStream body = response.body()) {
        body.transferTo(destination);
    } catch (IOException e) {
        throw new java.io.UncheckedIOException(e);
    }
});
```

This snippet assumes `client`, `request`, and `destination` are already declared. `responseFuture` represents the stage of receiving the response and stream; `bodyReadFuture` represents the callback that reads the body and completes exceptionally if reading fails. You can call `bodyReadFuture.join()` when you need to wait for the reading phase. However, `transferTo()` is a blocking operation; do not run long stream reading by default on the thread completing the future or a shared executor meant for short callbacks. You can offload the blocking read to a dedicated executor; in Java 21, a virtual-thread-per-task executor is an option when the workload fits.

The complete example below waits for both receiving the response and reading/writing the body. It also closes the response body if the status is unsuccessful:

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.UncheckedIOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.Executors;

public class AsyncStreamDownload {
    public static void main(String[] args) {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://example.com/file"))
                .GET()
                .build();
        Path target = Path.of("download.bin");

        try (var bodyExecutor = Executors.newVirtualThreadPerTaskExecutor()) {
            var responseFuture = client.sendAsync(
                    request,
                    HttpResponse.BodyHandlers.ofInputStream()
            );

            var downloadFuture = responseFuture.thenAcceptAsync(response -> {
                try (InputStream body = response.body()) {
                    if (response.statusCode() / 100 != 2) {
                        throw new IOException("HTTP status: " + response.statusCode());
                    }

                    try (OutputStream output = Files.newOutputStream(target)) {
                        body.transferTo(output);
                    }
                } catch (IOException e) {
                    throw new UncheckedIOException(e);
                }
            }, bodyExecutor);

            // Wait for the body read/write callback to finish, not just the headers.
            downloadFuture.join();
        }
    }
}
```

`downloadFuture` completes only after the callback has read/closed the body. If the callback fails, `join()` throws `CompletionException` with the underlying cause. `ExecutorService.close()` in Java 21 shuts down and waits for submitted tasks to complete; here `downloadFuture.join()` also ensures download errors are observed before exiting the block. In a real application, decide how to handle errors and cancellation during both the header-receiving stage and the body-reading stage.

## 7. Request Timeout Does Not Replace a Stream Read Timeout

`HttpRequest.Builder.timeout(Duration)` sets a wait limit for the response according to `HttpClient`'s contract. With body handlers that collect the entire body such as `ofString()` or `ofByteArray()`, the body is processed while completing the response. However, with `ofInputStream()` and `ofLines()`, the body handler can complete once the stream has been handed over, before the application finishes reading the content.

Therefore, do not treat request timeout as a timeout for every subsequent `read()` call on the `InputStream`. After receiving the stream, a read call can continue waiting for data. `HttpClient` does not provide a direct `setSoTimeout()` API on the response `InputStream` like `Socket` does.

If an overall deadline is needed for the body-reading phase, the application must manage timing and cancellation separately. One approach is to perform the read in a trackable task and, when the deadline expires, close the stream to terminate consumption and handle task failure. Design carefully so the close operation can be invoked safely from the coordinating thread and the reading task does not continue holding resources.

For truly asynchronous streaming, consider `BodyHandlers.ofPublisher()` and implementing a `Flow.Subscriber` that manages demand, cancellation, and deadlines. This avoids exposing a blocking `InputStream` to the application; the subscriber is responsible for consuming or canceling the subscription per the Flow API.

## 8. Choosing a Body Handler According to Size and Usage

Not every response needs streaming. Choose the handler based on data size and how the application uses the body:

| Need | Choice | Notes |
| --- | --- | --- |
| Small JSON or text with a clear size limit | `BodyHandlers.ofString()` | Body is held in memory as a `String`; select charset/decoding matching the protocol. |
| Small binary content | `BodyHandlers.ofByteArray()` | Entire body is held in a `byte[]`; avoid for large files. |
| Large file to write to disk | `BodyHandlers.ofFile(path)` | `HttpClient` writes the body to the file; response completes only once body writing finishes. |
| Data that must be read/processed in chunks | `BodyHandlers.ofInputStream()` | Application must read or close the `InputStream`. |
| Text processed line by line | `BodyHandlers.ofLines()` | Stream is lazy and must be closed. |
| Reactive pipeline needing backpressure/cancellation | `BodyHandlers.ofPublisher()` | Must subscribe and manage the Flow subscription according to contract. |

If the body can be very large, avoid `ofString()` and `ofByteArray()` because they require memory proportional to content size. If you simply want to download a file, `ofFile()` is usually simpler than reading an `InputStream` and writing chunks manually.

## 9. Connection Reuse and the Impact of Not Closing the Body

`HttpClient` manages and can reuse connections. When an application receives a body stream, consuming or closing the body is part of the response lifecycle. If the stream is neglected:

- The body subscriber may continue holding resources needed to receive data.
- The HTTP connection or stream may not yet be in a reusable state.
- A growing number of open responses can exhaust resources and stall other requests.
- The application may retain buffers and references to responses longer than necessary.

Reading to EOF usually signals to the client that the body has been fully consumed. Closing before EOF allows canceling the remaining consumption; connection handling depends on HTTP/1.1 vs. HTTP/2 and the implementation. Do not rely on garbage collection to close response bodies, because collection timing is non-deterministic.

## 10. Common Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| `send()` returns but the body has not finished downloading | `ofInputStream()` can return the stream as soon as it is ready. | Read the stream to EOF or close the stream. |
| `sendAsync()` future completes but the file is not fully written yet | The future only represents the response handler completing; the stream-reading callback may still be running. | Wait on the future representing the body read/write callback. |
| Expected connection reuse does not occur | The body stream has not been consumed or closed. | Use try-with-resources for the body and read to EOF when appropriate. |
| Response status is 500 so the body is ignored | Error responses still have a body stream that must be managed. | Read a bounded error body or close it immediately. |
| Reading a few bytes and discarding the stream | The stream is not closed and the remaining body is not explicitly canceled. | Close the stream immediately when no further reading is needed. |
| Using `ofString()` for large files | The entire body must be held in memory. | Use `ofFile()` or `ofInputStream()` for streaming processing. |
| Using `request.timeout()` as a read timeout for the stream | The body stream can be returned before the application reads it all; request timeout is not a timeout for each `InputStream.read()`. | Manage a separate read deadline or use a publisher/subscriber with cancellation. |
| Blocking stream reads inside a shared callback executor | One callback can occupy a thread for a long time on a slow network. | Offload reading to a dedicated executor or suitable virtual threads. |
| Forgetting to close `Stream<String>` from `ofLines()` | A Java Stream holds body resources and must be closed. | Use try-with-resources around the stream. |

## 11. Best-Practice Workflow

1. Choose a body handler based on response size and consumption pattern.
2. When using `ofInputStream()` or `ofLines()`, clearly establish where the body is owned and closed.
3. Read to EOF if the response should complete normally; if stopping early, close the stream immediately.
4. Manage the body even when the status code indicates an error or when response processing throws an exception.
5. With `sendAsync()`, distinguish between when the future delivers the stream and when body reading completes.
6. Do not use the request timeout as a timeout for individual reads after the stream has been returned.
7. If a read deadline is needed, design task cancellation or a reactive subscriber with explicit backpressure and cancellation.
8. Do not rely on garbage collection to release response bodies or connections.

## 12. Official References

- [Java SE 21 API — `HttpResponse.BodyHandlers`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): `ofInputStream`, `ofLines`, `ofFile`, `ofPublisher`, and standard body handlers.
- [Java SE 21 API — `HttpResponse.BodySubscribers`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html): subscribers that build bodies from publishers, including input stream and publisher.
- [Java SE 21 API — `HttpResponse`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.html): response headers, status code, and body.
- [Java SE 21 API — `HttpRequest.Builder`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): request timeout and request configuration.
- [Java SE 21 API — `HttpClient`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): `send`, `sendAsync`, response management, and HTTP client.
- [Java SE 21 API — `InputStream`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/InputStream.html): reading, transferring, and closing streams.
- [Java SE 21 API — `Flow`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Flow.html): publisher/subscriber, demand, and cancellation in reactive streams.
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): virtual threads standardized in Java 21, usable for appropriate blocking tasks.
