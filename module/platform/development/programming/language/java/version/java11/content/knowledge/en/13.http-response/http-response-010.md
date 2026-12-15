# Distinguishing Receiving Headers from Finishing Body Reading in Java 11 HTTP Responses

**Parent topic:** HTTP Response  
**Focus:** Understanding precisely when HTTP status/headers can be read, when `HttpResponse<T>` becomes available, and when the response body has genuinely finished arriving or processing. This lesson uses the `java.net.http` API from Java 11, with mechanisms that remain useful on modern Java versions.

An HTTP response consists of a **status line**, **headers**, and (if present) a **body**. The server may send the status/headers very quickly and then continue transmitting the body slowly, in chunks, or over a long-lived connection. Consequently, the events **"headers received"** and **"body finished reading/writing/processing"** are two **different** milestones. This distinction matters even more in Java's `HttpClient` because **when `send` or `CompletableFuture` completes depends on the chosen `BodyHandler`**.

For example, `BodyHandlers.ofString()` accumulates the body into a string before returning `HttpResponse<String>`. However, `BodyHandlers.ofInputStream()` can return `HttpResponse<InputStream>` right after headers are read, **even while the body is still streaming**. If an application logs "download completed" as soon as `sendAsync(...ofInputStream())` succeeds, it easily produces wrong metrics, reports premature success, or forgets to close the stream.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **headers received**, **body handler invoked**, **HttpResponse available**, **body consumed/EOF**, and **business completion**.
2. Explain `HttpResponse.BodyHandler<T>`, `HttpResponse.ResponseInfo`, `BodySubscriber<T>`, and why type `T` determines how the body is retrieved.
3. Identify completion milestones for `ofString`, `ofByteArray`, `ofFile`, and `discarding` versus `ofInputStream`, `ofLines`, and `ofPublisher`.
4. Use `send` or `sendAsync` appropriately without equating future completion with full body consumption on streaming handlers.
5. Consume and close `InputStream`/`Stream<String>` with proper lifecycles; register `Flow.Subscriber`, manage demand, and track `onComplete`/`onError` when using `ofPublisher`.
6. Write deterministic tests: server sends headers and the first part of the body, **pauses under controlled synchronization**, and then sends the remainder; verify milestones without relying on `Thread.sleep()`.
7. Handle HTTP status errors, body errors occurring after headers, memory limits, long/chunked bodies, and resource cleanup.

## 2. Three technical milestones and one business milestone

A response can progress in the following order:

```text
Client sends HTTP request
         |
         v
[1] Status + response headers are received
         |
         +--> BodyHandler.apply(ResponseInfo)
         |    decides BodySubscriber
         |
         v
[2] HttpResponse<T> is delivered to the caller
         |    (timing depends on BodySubscriber kind)
         |
         v
[3] Body actually finishes arriving / stream ends / subscriber onComplete
         |
         v
[4] Application verifies bytes, parses data, commits business work
```

**Key point to grasp:** with a buffering handler like `String`, the order is **[2] comes after [3]**. With a streaming handler, **[2] can come before [3]**. On a request with no body (`HEAD`, `204 No Content`, or a valid 0-byte body per contract), the milestones can sit close together; do not generalize a rule from that simple case.

`BodyHandler<T>` is invoked once `ResponseInfo` (containing status, headers, and HTTP version) is ready, **before body bytes are passed to the subscriber**. It returns a `BodySubscriber<T>` to receive the body. Then `HttpResponse<T>` represents the result at the level promised by the subscriber/handler. `HttpResponse.body()` may be **completed data** (a string, array, or path) or **a handle to keep receiving data** (a stream or publisher).

**Two separate questions:**

- **Have headers arrived?** Inspect `statusCode()`, `headers()`, or `ResponseInfo` inside `BodyHandler`.
- **Is the body finished?** Examine the specific `BodyHandler`/subscriber and body-reading state, not just `statusCode()` or whether the future has completed.

## 3. Behavior table of Java 11 BodyHandlers

| Handler | Type `T` in `HttpResponse<T>` | When `HttpResponse` may be returned | Who finishes reading the body? |
|---|---|---|---|
| `BodyHandlers.ofString(charset)` | `String` | **After body is received and decoded into String** | Client's `BodySubscriber` |
| `BodyHandlers.ofByteArray()` | `byte[]` | **After body is completely accumulated** | Client's `BodySubscriber` |
| `BodyHandlers.ofFile(path)` | `Path` | **After body is completely written to file** | File-writing `BodySubscriber` |
| `BodyHandlers.discarding()` | `Void` | After subscriber consumes and discards the body | Client's `BodySubscriber` |
| `BodyHandlers.replacing(value)` | Type of `value` | After body is discarded, returning replacement value | Client's `BodySubscriber` |
| `BodyHandlers.ofInputStream()` | `InputStream` | **After headers are read; body may not be finished** | Application code reading/closing stream |
| `BodyHandlers.ofLines()` | `Stream<String>` | **Possibly before the entire body arrives** | Application code consuming/closing `Stream` |
| `BodyHandlers.ofPublisher()` | `Flow.Publisher<List<ByteBuffer>>` | **After headers are read; body may not be finished** | Registered `Flow.Subscriber` requesting data |

This is the behavior of **standard handlers**. When writing a custom `BodyHandler`/`BodySubscriber`, when the `getBody()` future completes depends on your implementation. Do not infer timing from type `T` without reading the subscriber's contract.

**Do not confuse** `ofFile`'s `HttpResponse<Path>` with a **partially** written file existing on disk during download. With standard `ofFile`, once the response returns successfully, the body has been completely written to the file. If the connection fails midway, an incomplete file may remain on disk; the application needs a policy to delete or mark it failed. Seeing a `Path` indicates completion of the **handler's download task**, not proof that the content passes checksum or business validation.

### 3.1 Why `send` does not mean "everything has been read"

Both ways of calling use `BodyHandler`:

```java
HttpResponse<InputStream> sync = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());
```

```java
CompletableFuture<HttpResponse<InputStream>> async = client.sendAsync(
        request, HttpResponse.BodyHandlers.ofInputStream());
```

These are two **snippets**, requiring imports and `client`, `request` variables. With `ofInputStream`, even synchronous `send` can return **after headers are available but before the body completes**. `sendAsync` can complete its future at a similar point. The **synchronous vs. asynchronous** distinction concerns how the caller waits for the response object; the **body finished vs. body unfinished** distinction concerns the `BodySubscriber`.

With `ofString`, both `send` and `sendAsync` return `HttpResponse<String>` after the complete body string is built (barring errors). With `ofPublisher`, `sendAsync` can complete after headers, while the subscriber still needs to be registered and receive `onComplete` later.

## 4. Headers arriving first do not prove the body is valid

HTTP statuses like `200`, `201`, or `206` reside in the **headers**. A server can send `200 OK` and then drop the connection while sending the body. When using a streaming handler, the application already sees `response.statusCode() == 200`, yet `InputStream.read()` can still throw `IOException` or `Flow.Subscriber.onError` can still be invoked.

Anti-pattern example:

```java
client.sendAsync(request, HttpResponse.BodyHandlers.ofInputStream())
        .thenAccept(response ->
                markDownloadCompleted(response.statusCode()));
```

This is a **semantically broken snippet**, because it checks only status when the body stream may not have been consumed yet. It also omits closing `response.body()`. Marking completion must rely on **reading the stream to completion, verifying, and saving successfully** per contract.

A basic sound approach:

```java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    if (response.statusCode() != 200) {
        // Optionally read a bounded error body if needed,
        // then throw an error or return a business status.
        throw new IOException("HTTP " + response.statusCode());
    }
    byte[] bytes = body.readAllBytes();
    // Validate bytes and complete business work before reporting success.
}
```

This is a **snippet inside a method**; import `InputStream`, `HttpResponse`, `IOException`, and have `client`/`request` ready. `readAllBytes()` is only appropriate when responses are known to be small: for large bodies, stream into a file or buffer chunk by chunk and enforce a byte limit. `try-with-resources` ensures closing even when status is not 200 or reading fails.

Distinguish **HTTP protocol-layer errors** (e.g., 404 or 500 received as an `HttpResponse`) from **body transport errors** (`IOException` during stream reads, future or subscriber failure). Standard handlers normally still read bodies for 4xx/5xx HTTP statuses; they do not automatically throw exceptions just because the status is not 2xx.

## 5. Java 11 program: headers arrive first, body arrives in two waves

The first program demonstrates three behaviors using a local HTTP server on `127.0.0.1`. Each endpoint declares a **two-byte** body (`A` and `B`), sends headers and the first byte `A`, and then **waits on a latch**. The main thread releases byte `B` only after checking state. No `Thread.sleep()` is used, so the test does not depend on machine timing.

The program compares:

- `ofString`: future is **not done** while the body still lacks `B`; after sending `B`, the response body is `"AB"`.
- `ofInputStream`: future is **already done** even though the server **has not yet sent `B`**. Application code reads `A`, lets the server send the rest, and reads `B` until EOF.
- Custom `BodyHandler`: the handler function runs once HTTP status is known before the body finishes; its `ofString` subscriber still waits for the full body.

Uses module `jdk.httpserver` for the test server; normal HTTP client applications use module `java.net.http`.

Save as file **`ResponsePhasesDemo.java`**:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpHandler;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class ResponsePhasesDemo {
    static final class StagedHandler implements HttpHandler {
        final CountDownLatch firstSent = new CountDownLatch(1);
        final CountDownLatch allowLast = new CountDownLatch(1);
        final CountDownLatch lastSent = new CountDownLatch(1);

        @Override
        public void handle(HttpExchange exchange) throws IOException {
            exchange.getResponseHeaders().set(
                    "Content-Type", "text/plain; charset=UTF-8");
            exchange.sendResponseHeaders(200, 2);
            try (OutputStream output = exchange.getResponseBody()) {
                output.write('A');
                output.flush();
                firstSent.countDown();
                try {
                    if (!allowLast.await(5, TimeUnit.SECONDS)) {
                        throw new IOException("Server release timeout");
                    }
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    throw new IOException(ex);
                }
                output.write('B');
                output.flush();
                lastSent.countDown();
            }
        }
    }

    static void await(CountDownLatch latch) throws Exception {
        if (!latch.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Timeout awaiting latch");
        }
    }

    static HttpRequest request(HttpServer server, String path) {
        return HttpRequest.newBuilder(URI.create(
                "http://127.0.0.1:" + server.getAddress().getPort() + path))
                .GET().build();
    }

    public static void main(String[] args) throws Exception {
        StagedHandler asString = new StagedHandler();
        StagedHandler asStream = new StagedHandler();
        StagedHandler withHandler = new StagedHandler();

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/string", asString);
        server.createContext("/stream", asStream);
        server.createContext("/handler", withHandler);

        server.start();

        try {
            HttpClient client = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1).build();

            CompletableFuture<HttpResponse<String>> stringFuture =
                    client.sendAsync(request(server, "/string"),
                            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            await(asString.firstSent);
            System.out.println("string-future-done-before-last="
                    + stringFuture.isDone());
            asString.allowLast.countDown();
            HttpResponse<String> full = stringFuture.get(5, TimeUnit.SECONDS);
            System.out.println("string-status=" + full.statusCode());
            System.out.println("string-body=" + full.body());

            CompletableFuture<HttpResponse<InputStream>> streamFuture =
                    client.sendAsync(request(server, "/stream"),
                            HttpResponse.BodyHandlers.ofInputStream());
            HttpResponse<InputStream> streaming =
                    streamFuture.get(5, TimeUnit.SECONDS);
            await(asStream.firstSent);
            System.out.println("stream-future-done-before-last="
                    + streamFuture.isDone());
            System.out.println("stream-last-already-sent="
                    + (asStream.lastSent.getCount() == 0));
            System.out.println("stream-status=" + streaming.statusCode());
            try (InputStream input = streaming.body()) {
                System.out.println("stream-first-byte=" + input.read());
                asStream.allowLast.countDown();
                System.out.println("stream-rest="
                        + new String(input.readAllBytes(), StandardCharsets.UTF_8));
            }

            CountDownLatch handlerCalled = new CountDownLatch(1);
            HttpResponse.BodyHandler<String> bodyHandler = info -> {
                System.out.println("body-handler-status=" + info.statusCode());
                handlerCalled.countDown();
                return HttpResponse.BodySubscribers.ofString(StandardCharsets.UTF_8);
            };
            CompletableFuture<HttpResponse<String>> customFuture =
                    client.sendAsync(request(server, "/handler"), bodyHandler);
            await(handlerCalled);
            await(withHandler.firstSent);
            System.out.println("custom-future-done-before-last="
                    + customFuture.isDone());
            withHandler.allowLast.countDown();
            HttpResponse<String> custom = customFuture.get(5, TimeUnit.SECONDS);
            System.out.println("custom-body=" + custom.body());
        } finally {
            asString.allowLast.countDown();
            asStream.allowLast.countDown();
            withHandler.allowLast.countDown();
            server.stop(0);
        }
    }
}
```

Compile and run using Java 11 or a newer JDK supporting target Java 11:

```bash
javac --release 11 --add-modules jdk.httpserver -encoding UTF-8 ResponsePhasesDemo.java
java --add-modules jdk.httpserver ResponsePhasesDemo
```

**Exact verified stdout:**

```text
string-future-done-before-last=false
string-status=200
string-body=AB
stream-future-done-before-last=true
stream-last-already-sent=false
stream-status=200
stream-first-byte=65
stream-rest=B
body-handler-status=200
custom-future-done-before-last=false
custom-body=AB
```

**Reading the output in order:**

1. `string-future-done-before-last=false`: because the server has sent only one of the two declared bytes, `ofString`'s subscriber has not finished building the string yet.
2. After the latch allows sending `B`, `ofString` completes with status `200` and body `"AB"`. That is the point when the string has been completely read and decoded.
3. `stream-future-done-before-last=true` while `stream-last-already-sent=false`: `HttpResponse<InputStream>` already exists, even though at least one byte **has never been sent by the server yet**. This is evidence independent of client buffering.
4. `stream-first-byte=65` because ASCII `'A'` has byte code 65; after signaling to send the rest, `readAllBytes()` receives `B`.
5. `body-handler-status=200` prints before `custom-future-done-before-last=false`: the `BodyHandler.apply(ResponseInfo)` callback already knows the status while `BodySubscribers.ofString` has not finished the body yet.
6. `finally` ensures latches are released and the server stops. `InputStream` is closed via `try-with-resources`, so the demo does not leave response body streams open after use.

The test uses HTTP/1.1 loopback for controllable execution. In real systems, packet counts and TCP split timing are **not guaranteed** to match two `write` calls; what is verified here is the **milestone ordering** via latches and API correctness. If the test times out, that is an execution/test error to investigate, not an alternative expected outcome.

## 6. Is BodyHandler called as soon as headers arrive?

Yes. `HttpResponse.BodyHandler<T>` is a functional interface:

```java
HttpResponse.BodyHandler<String> handler = responseInfo -> {
    int code = responseInfo.statusCode();
    String server = responseInfo.headers()
            .firstValue("Server")
            .orElse("unknown");

    // Choose how to receive the body based on status / headers:
    return HttpResponse.BodySubscribers.ofString(StandardCharsets.UTF_8);
};
```

This is an **illustrative snippet**, requiring imports `HttpResponse` and `StandardCharsets`. The `server` variable only illustrates reading a header; the server might not send that header. `BodyHandler` must return a `BodySubscriber<String>` immediately without waiting for body data inside the callback itself.

An application can choose different subscribers by status/headers (e.g., saving to a file for `200` while collecting a bounded error body for `4xx`). That requires keeping `T` consistent for `BodyHandler<T>` and the API contract. When creating a custom handler, avoid blocking logic or nested HTTP calls inside the callback, as it sits on the response-processing path and can affect I/O progress.

**Limitation of status inside the handler:** knowing status `200` does not prove the full body will arrive intact or that JSON will parse properly. Never log a "file downloaded completely" record inside `apply(ResponseInfo)`. Record "headers received" at that milestone, and record "download completed" only after the subscriber and validation finish.

## 7. BodyHandlers.ofFile: returns Path only after writing the full body

With `BodyHandlers.ofFile(path)`, `HttpResponse<Path>` is delivered successfully only after the body has been completely written to the file. It fits large responses that you want to save to disk without loading everything into a `String` or `byte[]`. However, **the file existing on disk during download** may be incomplete; an external watcher may observe the file earlier than when the future completes. When the body fails, handle partial files according to policy.

### Example 2 — file-download future finishes only after the last byte

The local server sends body `"READY"` with `Content-Length: 5`; initially it sends only the two bytes `"RE"` and waits on a latch. The client uses `BodyHandlers.ofFile` writing to an empty temp file. The future is not marked complete until the server is allowed to send the remaining `"ADY"`.

Save as **`FileBodyCompletionDemo.java`**:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpHandler;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class FileBodyCompletionDemo {
    static final class DelayedBody implements HttpHandler {
        final CountDownLatch firstSent = new CountDownLatch(1);
        final CountDownLatch releaseLast = new CountDownLatch(1);

        @Override
        public void handle(HttpExchange exchange) throws IOException {
            exchange.sendResponseHeaders(200, 5);
            try (OutputStream out = exchange.getResponseBody()) {
                out.write("RE".getBytes(StandardCharsets.UTF_8));
                out.flush();
                firstSent.countDown();
                try {
                    if (!releaseLast.await(5, TimeUnit.SECONDS)) {
                        throw new IOException("Timeout awaiting body release");
                    }
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    throw new IOException(ex);
                }
                out.write("ADY".getBytes(StandardCharsets.UTF_8));
            }
        }
    }

    public static void main(String[] args) throws Exception {
        DelayedBody body = new DelayedBody();
        Path path = Files.createTempFile("http-body-", ".txt");
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/file", body);
        server.start();
        try {
            URI uri = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort() + "/file");
            HttpRequest request = HttpRequest.newBuilder(uri).GET().build();
            CompletableFuture<HttpResponse<Path>> future =
                    HttpClient.newHttpClient().sendAsync(request,
                            HttpResponse.BodyHandlers.ofFile(path));
            if (!body.firstSent.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Header/first bytes timeout");
            }
            System.out.println("file-future-done-before-tail="
                    + future.isDone());
            body.releaseLast.countDown();
            HttpResponse<Path> response = future.get(5, TimeUnit.SECONDS);
            System.out.println("file-status=" + response.statusCode());
            System.out.println("file-body="
                    + Files.readString(response.body(), StandardCharsets.UTF_8));
        } finally {
            body.releaseLast.countDown();
            server.stop(0);
            Files.deleteIfExists(path);
        }
    }
}
```

```bash
javac --release 11 --add-modules jdk.httpserver -encoding UTF-8 FileBodyCompletionDemo.java
java --add-modules jdk.httpserver FileBodyCompletionDemo
```

```text
file-future-done-before-tail=false
file-status=200
file-body=READY
```

**Meaning:** when `firstSent` opens, headers have been sent and the server has sent only 2 of 5 bytes. The future is not finished. Only after the server writes `ADY` and the body subscriber finishes writing the file does the future yield `HttpResponse<Path>`. Application code then reads the file and verifies the contents. The temp file is deleted in `finally`.

In production services, do not always write directly to the final filename. When integrity matters, download into a temp file in a properly permissioned directory, verify size/hash/format, and then atomically rename/move **when supported by the filesystem**. Define a policy to delete files on error status or aborted requests; `ofFile` does not roll back files by default when body transfer fails.

## 8. BodyHandlers.ofPublisher: response ready before `onComplete`

`BodyHandlers.ofPublisher()` returns `HttpResponse<Flow.Publisher<List<ByteBuffer>>>`. At the moment `HttpResponse` is provided, headers have been read, but the body may not be finished. The publisher needs **one** subscriber registered, and the subscription must request data via `request(n)`. `onNext(...)` delivers batches of `ByteBuffer`s, `onComplete()` marks successful end-of-stream, and `onError(Throwable)` reports body-receipt failures.

If code only checks:

```java
HttpResponse<Flow.Publisher<List<ByteBuffer>>> response =
        client.send(request, HttpResponse.BodyHandlers.ofPublisher());
System.out.println(response.statusCode()); // may print before body finishes
```

This is a **snippet inside a method**: import `HttpResponse`, `Flow`, `ByteBuffer`, `List`, and declare `client`/`request`. It has not registered a subscriber yet, so it **has not processed the body**. Never leave a publisher unsubscribed indefinitely, because the request can hold resources and stall body progress.

### Example 3 — subscriber verifies completion itself

The demo uses a server sending `A` and pausing before `B`. `HttpResponse` is returned first; the subscriber receives the first byte and has **not yet** received `onComplete`. Only after letting the server send `B` does the subscriber complete and verify the body is `AB`.

Save as **`PublisherCompletionDemo.java`**:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpHandler;
import com.sun.net.httpserver.HttpServer;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public class PublisherCompletionDemo {
    static final class DelayedBody implements HttpHandler {
        final CountDownLatch firstSent = new CountDownLatch(1);
        final CountDownLatch releaseLast = new CountDownLatch(1);
        final CountDownLatch lastSent = new CountDownLatch(1);

        @Override
        public void handle(HttpExchange exchange) throws IOException {
            exchange.sendResponseHeaders(200, 2);
            try (OutputStream out = exchange.getResponseBody()) {
                out.write('A');
                out.flush();
                firstSent.countDown();
                try {
                    if (!releaseLast.await(5, TimeUnit.SECONDS)) {
                        throw new IOException("Timeout awaiting release");
                    }
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    throw new IOException(ex);
                }
                out.write('B');
                out.flush();
                lastSent.countDown();
            }
        }
    }

    static final class CollectingSubscriber
            implements Flow.Subscriber<List<ByteBuffer>> {
        final ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        final CountDownLatch firstData = new CountDownLatch(1);
        final CountDownLatch completed = new CountDownLatch(1);
        final AtomicReference<Throwable> failure = new AtomicReference<>();

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            subscription.request(Long.MAX_VALUE);
        }

        @Override
        public void onNext(List<ByteBuffer> batch) {
            for (ByteBuffer buffer : batch) {
                while (buffer.hasRemaining()) {
                    bytes.write(buffer.get());
                }
            }
            firstData.countDown();
        }

        @Override
        public void onError(Throwable error) {
            failure.set(error);
            completed.countDown();
        }

        @Override
        public void onComplete() {
            completed.countDown();
        }
    }

    static void await(CountDownLatch latch) throws Exception {
        if (!latch.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Timed out");
        }
    }

    public static void main(String[] args) throws Exception {
        DelayedBody body = new DelayedBody();
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/publisher", body);
        server.start();
        try {
            URI uri = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort() + "/publisher");
            HttpRequest request = HttpRequest.newBuilder(uri).GET().build();
            HttpResponse<Flow.Publisher<List<ByteBuffer>>> response =
                    HttpClient.newHttpClient().sendAsync(
                            request, HttpResponse.BodyHandlers.ofPublisher())
                            .get(5, TimeUnit.SECONDS);
            await(body.firstSent);
            System.out.println("publisher-status=" + response.statusCode());
            System.out.println("publisher-last-sent="
                    + (body.lastSent.getCount() == 0));
            CollectingSubscriber sink = new CollectingSubscriber();
            response.body().subscribe(sink);
            await(sink.firstData);
            System.out.println("publisher-first-byte=" + sink.bytes.toByteArray()[0]);
            System.out.println("publisher-completed-before-tail="
                    + (sink.completed.getCount() == 0));
            body.releaseLast.countDown();
            await(sink.completed);
            if (sink.failure.get() != null) {
                throw new IOException("Subscriber failed", sink.failure.get());
            }
            System.out.println("publisher-complete=true");
            System.out.println("publisher-body="
                    + new String(sink.bytes.toByteArray(), StandardCharsets.UTF_8));
        } finally {
            body.releaseLast.countDown();
            server.stop(0);
        }
    }
}
```

```bash
javac --release 11 --add-modules jdk.httpserver -encoding UTF-8 PublisherCompletionDemo.java
java --add-modules jdk.httpserver PublisherCompletionDemo
```

```text
publisher-status=200
publisher-last-sent=false
publisher-first-byte=65
publisher-completed-before-tail=false
publisher-complete=true
publisher-body=AB
```

**Explanation:** `publisher-status=200` appears while `publisher-last-sent=false`: having status and the publisher object does not mean all data arrived. The `firstData` latch proves the subscriber received the first byte, while `completed` has not counted down yet. Once `releaseLast` is opened, the server sends `B` and the subscriber receives `onComplete`; only then does the demo print `publisher-complete=true`.

The example requests `Long.MAX_VALUE` from the subscription to keep the code short and read a **tiny** payload. In real applications, design demand/backpressure, byte limits, and error handling, and avoid holding huge bodies in a `ByteArrayOutputStream`. Process or copy `ByteBuffer`s received in `onNext` immediately per contract inside the callback; do not retain mutable references for later use without understanding data lifecycle guarantees.

**Important rule:** a publisher from `ofPublisher` can be subscribed to **only once**. Do not attach two subscribers to "re-read the body"; if two consumers are needed, build a controlled fan-out pipeline or persist the body and share it after completion.

## 9. ofInputStream, ofLines: deciding yourself when reading ends

### 9.1 With `ofInputStream()`

`HttpResponse<InputStream>` supplies a stream ready **after headers**, while the body may keep arriving over time. Application code must:

- Read per protocol to EOF (`read() == -1`) or until the needed portion is read and then **close the stream**.
- Use `try-with-resources`. Do not treat `response.body()` as a completed `String`.
- Enforce an allowed size/length limit on the response, especially for external servers. `readAllBytes()` buffers everything in RAM and fits only bodies known to be small.
- Handle `IOException` and blocking while reading. A `sendAsync` completing successfully does not guarantee no read errors occur later.
- If only headers are needed and you want to stop reading the body, **explicitly close the stream**; this may affect connection reuse. Never abandon a returned stream unclosed.

Pattern for bounding bytes read in a loop when `response` is `HttpResponse<InputStream>`:

```java
long limitBytes = 10_000_000L;
long total = 0;
byte[] buffer = new byte[8192];

try (InputStream body = response.body()) {
    int count;
    while ((count = body.read(buffer)) != -1) {
        total = Math.addExact(total, count);
        if (total > limitBytes) {
            throw new IOException("Response body exceeds configured limit");
        }
        // Process ONLY buffer[0..count-1] here.
    }
}
```

This is a **snippet**; real code requires `InputStream`, `IOException`, and a sink/byte-processing logic. To reduce allocations/memory for large downloads, use `Files.newOutputStream` or `BodyHandlers.ofFile` with file policies. To guard against unexpectedly huge bodies, you can also check `Content-Length` if present, yet **must still cap actual received bytes**.

### 9.2 With `ofLines()`

`BodyHandlers.ofLines()` returns `HttpResponse<Stream<String>>`; the response may be provided before the full body arrives. Lines are decoded and emitted as the stream is traversed. Terminal operations like `forEach` or `count` may keep waiting for data until the body ends. The stream must be closed per its lifecycle:

```java
HttpResponse<Stream<String>> response = client.send(
        request, HttpResponse.BodyHandlers.ofLines());

try (Stream<String> lines = response.body()) {
    lines.forEach(System.out::println);
}
```

This is a **snippet** requiring imports `HttpResponse` and `java.util.stream.Stream`, with `client`/`request` already available; errors while consuming the stream must be handled in context. Do not use `response.statusCode()` or the mere existence of `Stream<String>` to conclude all lines have been read.

If an endpoint is a long-lived event stream (e.g., continuous text streaming), "reading the full body" might not happen until the server closes the stream. The application contract may define "received event X" as a local success milestone while the connection stays open; that business condition is **separate** from the entire body reaching EOF.

## 10. HTTP status, Content-Length, and EOF tell different things

| Signal | What it indicates | What it does NOT indicate |
|---|---|---|
| Status `200` | Server reported request success at the HTTP layer | Full body bytes arrived, schema is valid, file download finished |
| `Content-Length: 5000` | Server declared payload byte count per framing | All 5000 bytes were actually received |
| No `Content-Length` | Length may be unknown upfront; uses another framing | No body exists or body is already finished |
| HTTP/1.1 chunked | Body transmitted in framed chunks | One chunk read means the entire body is done |
| `InputStream.read() == -1` | Stream reached EOF | Content is valid for business rules |
| `Flow.Subscriber.onComplete()` | Publisher finished successfully | Data has been parsed/persisted to DB successfully |
| `Flow.Subscriber.onError(e)` | Error receiving/delivering body | Body can be processed as success |
| Successful `HttpResponse<String>` with `ofString` | Body string was completely constructed | Business JSON/schema/checksum is valid |
| Successful `HttpResponse<Path>` with `ofFile` | Body was completely written to file | File passed content/virus/hash checks or final commit |

**HTTP status is header information**, not confirmation of body integrity. `Content-Length` is also just a declared value; if the server sends fewer bytes, the client may error or fail to complete framing. For critical downloads, compare byte counts, hashes, ETags, or API-provided metadata **per the protocol's exact semantics**, and verify integrity at the application layer.

A body can validly be empty (such as status `204` with no payload), so there is no rule that "every successful request must have a body longer than 0". Check the HTTP method/status and specific contract before assuming a body carries content.

## 11. Errors and cancellation at different milestones

### 11.1 Errors before headers

DNS, connection, TLS handshake, request timeouts, or request-sending failures can make `send` throw `IOException`/`InterruptedException` or `sendAsync` complete exceptionally **before any `HttpResponse` exists**. At that point, no status/headers are available to read.

### 11.2 Errors after headers, while reading the body

With streaming handlers, the client may already have surfaced a `200` `HttpResponse`, yet `InputStream.read` can still throw `IOException` or `Flow.Publisher` can emit `onError`. Proper monitoring should track distinct states such as `HEADERS_RECEIVED`, `BODY_IN_PROGRESS`, `BODY_COMPLETE`, and `BODY_FAILED`.

When using `ofString`/`ofFile`, body errors during buffering or writing usually cause `send` or `sendAsync` to fail instead of returning a finished `String`/`Path`. However, when writing to a file, partial data **may remain on disk**; clean up according to policy.

### 11.3 Canceling a future does not mean both sides stop immediately

With `CompletableFuture` and HTTP I/O, client-side cancellation/interruption must be understood according to the running JDK version's documentation. Never promise that `future.cancel(true)` guarantees the server stops processing the request or rolls back already-sent bytes. Manage timeouts, close open resources, and apply compensating/idempotency logic per business needs.

When the body is an `InputStream` or `Stream<String>`, closing the body once no longer needed remains critical, even in error paths or when only headers were inspected. Do not leak resources assuming that future completion means the connection was released.

## 12. Naming log/metric milestones and business states

Milestone names should describe the actual event:

| Illustrative state name | Trigger | Measures |
|---|---|---|
| `HEADERS_RECEIVED` | `BodyHandler.apply(ResponseInfo)` or streaming response gets status/headers | Time when status + headers are ready |
| `BODY_STREAM_OPEN` | `HttpResponse<InputStream>` has been delivered | Body can begin being consumed |
| `BODY_BYTES_RECEIVED` | `onNext` or `read` call collects bytes | Byte progress |
| `BODY_COMPLETE` | Valid EOF, subscriber `onComplete`, or buffering handler future succeeds | Body finished per handler type |
| `BODY_FAILED` | Read error, subscriber `onError`, or future failure | Body failure |
| `VALIDATED` | Schema, hash, size checks, and parsing succeed | Content validity |
| `COMMITTED` | File moved to official destination or DB transaction finishes | Actual business success |

When measuring "time to first byte" or "time to headers", pick the right measurement signal. **The completion time of an `ofString` future is not the time the first byte or first header arrived**; it is normally when the body was fully received and converted. With streaming `ofInputStream`, future completion is close to when headers became ready, yet does not measure full response consumption time.

If a product shows download progress, `read` byte counts or `onNext` batches reflect progress far better than "HttpResponse arrived". For HTTP 4xx/5xx statuses, mark **business success** only if the API contract defines it so; in most cases, classify as an error even after the body finishes reading.

## 13. Essential test matrix

| Case | Setup | Assertion needed |
|---|---|---|
| `ofString`, two-wave body | Server sends A then holds B with latch | Future not done before B; final body is AB |
| `ofInputStream`, two-wave body | Server sends headers and A, holds B | Future gets response early; stream reads A then B |
| Custom `BodyHandler` | Handler reads `ResponseInfo.statusCode()` | Handler invoked before body is complete |
| `ofFile`, two-wave body | Server sends RE, holds ADY | Future not done yet; final file holds READY |
| `ofPublisher`, two-wave body | Subscriber receives A, server hasn't sent B | Response exists; `onComplete` not yet; completes after B |
| `ofLines` | Server sends one line then continues | Stream traversal can wait for next line / EOF |
| Status 404 with body | Server returns 404 and error message | Standard handler still receives body; app classifies 404 |
| 0-byte body | Server sends 204 or valid empty 200 | Does not assume missing body is an error |
| Body fails after headers | Server truncates below declared length | Never logs "download success" just for status 200 |
| No Content-Length | Server uses chunked/streaming | Logic relies on EOF/subscriber completion rather than length header |
| Client stops early | Reads partial body then closes `InputStream` | Leaves no open resources; handles incomplete result |
| Body exceeds limit | Server sends over max bytes | Stops per policy and closes/cleans up |
| File download fails | Server disconnects mid-transfer | Deletes or marks partial temp file incomplete |
| Flow subscriber never requests | Publisher already returned | Does not assume body will self-consume |
| Flow subscriber reports error | `onError` arrives after headers | Transitions to `BODY_FAILED`, does not report success |

In tests, use `CountDownLatch` or server coordination signals to know accurately when the server sent the first segment while intentionally holding the final segment. **Do not** use `Thread.sleep(100)` and conclude the future "must have received headers": that makes tests dependent on the scheduler and network, leading to flakiness.

The three programs in this lesson use local HTTP and a 5-second wait timeout to fail clearly on errors; they do not measure external network throughput or SLAs.

## 14. Error-prone misconceptions

| Misconception | Why it is wrong | Correct approach |
|---|---|---|
| `sendAsync(...ofInputStream())` future succeeds = download finished | Body may still be streaming | Read to EOF/close stream, verify content |
| Synchronous `send(...ofInputStream())` = full body present | `send` can return as soon as headers arrive | Check the `BodyHandler`, not just `send`/`sendAsync` |
| `statusCode() == 200` = intact body | Headers precede body; errors can still occur | Read completely and verify results |
| `Content-Length` present = client received everything | Only framing info declared by server | Rely on body completion, byte counting/hashing as needed |
| `BodyHandlers.ofPublisher()` returned publisher = data processed | Must subscribe, request, and await `onComplete` | Manage `Flow.Subscriber` per contract |
| Not subscribing to publisher yet ending request | Can hold resources/stall progress | Subscribe exactly once or choose another handler |
| Skipping `InputStream.close()` | Can leak resources/connections | Use `try-with-resources` |
| Using `readAllBytes` on huge files | Loads everything into RAM | Use bounded streaming or `ofFile` |
| Thinking `BodyHandler.apply` can inspect full body | Callback runs during header phase | Handler picks `BodySubscriber`; subscriber reads body |
| Marking "done" when `ofLines` future arrives | `Stream<String>` may not be consumed yet | Run terminal operation and close |
| Treating HTTP 404 as an automatically thrown error | Standard handlers still return a response | Check status and error body |
| Setting committed state in `onComplete` before parsing/writing | Byte completion is not business completion | Validate schema, hash, and commit independently |
| Retrying after body failure without checking idempotency | Server may already have processed request | Classify retries and deduplicate per API |
| Leaving partial files when `ofFile` fails | Incomplete files may linger on disk | Use temp files and cleanup/atomic move |

## 15. Self-practice exercises with answers

**1.** A `sendAsync(request, BodyHandlers.ofString())` call completed successfully. What can be concluded?  
**Answer:** The `BodySubscriber` finished constructing the response `String`, so the body for this handler has been completely received and decoded. Do not automatically assume the JSON is valid or the status is 2xx.

**2.** `sendAsync(request, BodyHandlers.ofInputStream())` returns an `HttpResponse<InputStream>` with status 200. Can you report that the file download succeeded?  
**Answer:** No. The body may still be in transit; you must read/write and verify until completion, handle `IOException`, and close the stream.

**3.** Does a custom `BodyHandler` reading status before the body arrives violate the Java 11 protocol?  
**Answer:** No. `apply(ResponseInfo)` is invoked once status/headers arrive, before body bytes are fed to the subscriber.

**4.** Why can `ofPublisher` return `HttpResponse` and still not have received `onComplete`?  
**Answer:** The response can be delivered after headers; the publisher needs a subscriber and demand, and only signals end-of-body at `onComplete` or failure at `onError`.

**5.** The server declares `Content-Length: 10000`. The client received headers and read 100 bytes. Is the download complete?  
**Answer:** No. Declared length does not guarantee data arrived; read completely per framing and verify if required by the system.

**6.** Why can `BodyHandlers.ofFile(path)` be a better choice than `ofByteArray()` for large responses?  
**Answer:** The handler writes the body to a file instead of holding the full byte array in RAM. The future only completes after writing finishes; still manage temp files and integrity checks.

**7.** After calling `response.body()` with `ofLines`, do you already have all lines?  
**Answer:** Not necessarily. You must traverse the `Stream<String>` to the end per contract and close the stream.

**8.** The client received `200` headers, then the connection dropped halfway through reading the stream. At which milestone did the failure occur?  
**Answer:** Body failed **after headers**. `HttpResponse` may already exist, yet business logic must report failure/partial transfer and clean up resources.

**9.** Do you need to wait for `onComplete` before writing each publisher data chunk to a file?  
**Answer:** No. Process each chunk per demand to avoid buffering the entire body in RAM; **confirm the file is complete** only after `onComplete` and appropriate checks/closing/commit.

## 16. Official documentation

- [Java SE 11 — HttpResponse.BodyHandler](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandler.html): `apply(ResponseInfo)` invoked at the status/header milestone, before the body.
- [Java SE 11 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): response return timing for `ofString`, `ofFile`, `ofInputStream`, `ofLines`, and `ofPublisher`.
- [Java SE 11 — HttpResponse.BodySubscribers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html): subscriber contracts and `getBody()` semantics.
- [Java SE 11 — HttpResponse](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.html): `body()` can be already-received data or an object used to continue reading.
- [Java SE 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): `send`, `sendAsync`, errors, and request lifecycle.
- [Java SE 11 — Flow](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/Flow.html): `Publisher`, `Subscriber`, `Subscription.request`, `onComplete`/`onError`.
- [Java SE 11 — HttpServer](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): loopback server used in the test programs.

**Guiding rule:** When evaluating an HTTP response, first ask **which `BodyHandler` is being used?** With buffering handlers, a completed response usually means the body has been fully constructed. With streaming handlers, the response can appear right after headers; you must track **reading the full body, errors, cleanup, and validation** before marking the work complete.