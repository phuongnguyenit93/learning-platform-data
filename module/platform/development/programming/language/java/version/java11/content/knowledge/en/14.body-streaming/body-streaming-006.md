# `List<ByteBuffer>` and Received Data Lifecycle in HTTP Body Streaming (Java 11)

When an HTTP response is large or sent incrementally over time, receiving the entire body into a single `String` or `byte[]` before processing can waste memory and forfeit the benefits of streaming. **Java 11** provides `java.net.http.HttpClient` and `HttpResponse.BodyHandlers.ofPublisher()`, allowing applications to receive response content as:

```java
Flow.Publisher<List<ByteBuffer>>
```

Each time the subscriber's `onNext` is called, it receives **a list of `ByteBuffer`s** containing a portion of the response body's bytes. What matters is not only reading bytes, but also managing the **received data lifecycle**: registering a subscriber, requesting more data (backpressure), processing buffers in exact order, managing memory, handling completion/error notifications, and cancelling the subscription when stopping early.

This lesson belongs to the **Body streaming** topic of Java 11. The APIs used remain supported on modern JDKs. In practice, use a vendor-supported JDK; examples can be compiled with `javac --release 11` when the toolchain still supports the Java 11 target.

## 1. Learning objectives

After this lesson, you will be able to:

1. Understand why the publisher emits `List<ByteBuffer>` rather than a single `byte[]` or a single `ByteBuffer`.
2. Distinguish the lifecycle of **HTTP response headers** from an **actively streaming response body**.
3. Implement `Flow.Subscriber<List<ByteBuffer>>` with proper `onSubscribe`, `onNext`, `onError`, and `onComplete` callbacks.
4. Know that `subscription.request(1)` requests **one item/batch**, **not** one byte.
5. Read `ByteBuffer.remaining()`, `position`, and `limit` accurately, and preserve cursors with `duplicate()` when needed.
6. Understand that lists/byte buffers provided by HTTP Client are **read-only**, and the implications of retaining or copying data.
7. Cap body size, cancel the subscription when exceeding limits, and distinguish cancellation from normal completion.
8. Handle binary data or UTF-8 characters split across buffers without corrupting content.
9. Choose appropriately among `ofPublisher()`, `ofInputStream()`, `ofFile()`, or a custom `BodySubscriber`.

## 2. Viewing the full lifecycle of a streaming response

`HttpResponse.BodyHandlers.ofPublisher()` creates a body handler that receives the response body as a publisher. Signature and return type:

```java
HttpResponse.BodyHandler<Flow.Publisher<List<ByteBuffer>>> handler =
        HttpResponse.BodyHandlers.ofPublisher();
```

This is a **snippet inside a method**, importing `java.net.http.HttpResponse`, `java.util.concurrent.Flow`, `java.nio.ByteBuffer`, and `java.util.List`; it is not yet a standalone program.

Execution flow:

```text
Send HttpRequest via HttpClient
                  |
                  v
       Receive HTTP response headers
                  |
                  v
 HttpResponse<Flow.Publisher<List<ByteBuffer>>>
                  |
                  | response.body()
                  v
      Publisher<List<ByteBuffer>>
                  |
                  | subscribe(subscriber) -- only once
                  v
         subscriber.onSubscribe(subscription)
                  |
                  | subscription.request(n)
                  v
         subscriber.onNext(List<ByteBuffer>)
                  |
                  | Process each buffer and request more batches
                  v
            ... onNext ...
                  |
            +-----+------+
            |            |
            v            v
       onComplete()   onError(error)
       All received   Error in flow

If unwilling to continue: subscription.cancel()
```

**Difference from `BodyHandlers.ofString()`:** when `HttpClient.send(..., ofPublisher())` returns `HttpResponse`, **headers have been read**, while **the body may still be transferring**. At that point `response.body()` is a publisher, **not** fully received content.

Therefore, there are two independent milestones to track:

- **HTTP response available:** you can check `response.statusCode()` and `response.headers()`.
- **Body processing complete:** you must wait for the subscriber to receive `onComplete` or `onError` (or know the subscription was actively cancelled).

Seeing `send` return successfully does **not** allow concluding the payload has been completely processed.

## 3. What does `List<ByteBuffer>` actually contain?

`HttpResponse.BodySubscriber<T>` extends:

```java
Flow.Subscriber<List<ByteBuffer>>
```

One `onNext(List<ByteBuffer> batch)` can carry multiple buffers. Those buffers together with successive batches represent the response body **in exact byte order**.

```text
Response bytes: A B C D E F G H ...

onNext batch 1:
    [ByteBuffer: A B]
    [ByteBuffer: C]

onNext batch 2:
    [ByteBuffer: D E F]
    [ByteBuffer: G H]

Reassembled in order: A B C D E F G H ...
```

The diagram above **only illustrates fragmentation**. In real HTTP transfers, the number of batches, buffers per batch, and buffer sizes are **not fixed**, depending on data, system, and implementation. **Do not assume** each batch corresponds to one TCP packet, one HTTP chunk, one line of text, or one JSON object.

### Generic types at three levels

| Type | Meaning |
| --- | --- |
| `ByteBuffer` | A byte region with `position`/`limit`, either a heap or direct buffer |
| `List<ByteBuffer>` | **One item** delivered to `onNext`; may contain multiple buffers |
| `Flow.Publisher<List<ByteBuffer>>` | Source emitting multiple items per `Flow.Subscription` |

Key takeaway: `subscription.request(1)` requests at most **one next `onNext`**, meaning **one `List<ByteBuffer>`**, not strictly one buffer and certainly not strictly one byte.

## 4. Reading `ByteBuffer` accurately: `position`, `limit`, and `remaining()`

For a `ByteBuffer`, unread bytes lie within the index range:

```text
[position, limit)

remaining() = limit - position
```

Methods to remember:

| API | Meaning |
| --- | --- |
| `buffer.position()` | Current cursor of the buffer |
| `buffer.limit()` | Limit of the readable/writable region |
| `buffer.remaining()` | Number of remaining readable bytes, **not** `capacity()` |
| `buffer.get()` | Reads one byte and advances position |
| `buffer.get(byte[])` | Reads multiple bytes into an array and advances position |
| `buffer.duplicate()` | Creates a view with **independent cursors**, yet **shared content** |
| `buffer.asReadOnlyBuffer()` | Creates a read-only view with its own cursors, sharing content |
| `buffer.hasArray()` | Indicates whether a backing array is accessible |

**Do not call `buffer.array()` by default.** Buffers coming from HTTP Client may be direct or read-only; `array()` may be unsupported. Likewise, `capacity()` is not the count of valid content bytes in a callback.

### Who owns buffer contents?

The Java 11 `HttpResponse.BodySubscriber` contract states:

- HTTP Client supplies a flow of **unmodifiable lists** and **read-only `ByteBuffer`s**.
- **After handing off** a list and its buffers to the subscriber, HTTP Client **does not continue using** those data objects.
- Both list ordering and buffer ordering within each list are significant and must be preserved.

This means bytes do not immediately become **invalid** or get overwritten by HTTP Client the moment `onNext` returns. **Keeping references is possible if intentionally designed.** However, retaining thousands of buffers long-term can pin underlying heap/direct memory regions, defeating streaming RAM savings.

**Practical policy:**

1. If only computing checksums, statistics, or forwarding data, **process and release references** to the batch.
2. If you need to read independently without mutating the original buffer's position, use `duplicate()` (without copying bytes).
3. If you need to **own an independent copy** long-term, copy bytes into an application-controlled array/sink and enforce a limit.
4. Never use `put(...)` to mutate received data; buffers from HTTP Client are specified as read-only.
5. When memory matters, do not retain entire `List<ByteBuffer>` instances thinking `duplicate()` copied the bytes. `duplicate()` **still shares backing content**.

## 5. Example 1 — multiple batches, multiple buffers, and split UTF-8

To observe the `List<ByteBuffer>` structure without network dependencies, create **`BufferBatchDemo.java`**. The example creates two batches in which the UTF-8 encoding of `é` splits across two buffers. It reads data using `duplicate()` and decodes only **after assembling all bytes**.

```java
import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.List;

public class BufferBatchDemo {
    public static void main(String[] args) {
        byte[] utf8 = "AéB".getBytes(StandardCharsets.UTF_8);
        ByteBuffer one = ByteBuffer.wrap(Arrays.copyOfRange(utf8, 0, 1))
                .asReadOnlyBuffer();
        ByteBuffer two = ByteBuffer.wrap(Arrays.copyOfRange(utf8, 1, 2))
                .asReadOnlyBuffer();
        ByteBuffer three = ByteBuffer.wrap(Arrays.copyOfRange(utf8, 2, 4))
                .asReadOnlyBuffer();

        List<List<ByteBuffer>> batches =
                List.of(List.of(one, two), List.of(three));
        ByteArrayOutputStream output = new ByteArrayOutputStream();
        int batchCount = 0;
        int bufferCount = 0;

        for (List<ByteBuffer> batch : batches) {
            batchCount++;
            for (ByteBuffer original : batch) {
                bufferCount++;
                ByteBuffer copyOfCursor = original.duplicate();
                byte[] part = new byte[copyOfCursor.remaining()];
                copyOfCursor.get(part);
                output.write(part, 0, part.length);
            }
        }

        System.out.println("Batches: " + batchCount);
        System.out.println("Buffers: " + bufferCount);
        System.out.println("Bytes: " + output.size());
        System.out.println("Text: " +
                new String(output.toByteArray(), StandardCharsets.UTF_8));
        System.out.println("Cursor positions preserved: " +
                (one.position() == 0 && two.position() == 0
                        && three.position() == 0));
    }
}
```

Compile and run:

```sh
javac --release 11 -encoding UTF-8 BufferBatchDemo.java
java BufferBatchDemo
```

**Exact stdout:**

```text
Batches: 2
Buffers: 3
Bytes: 4
Text: AéB
Cursor positions preserved: true
```

Explanation:

- `"AéB"` consists of **three Unicode code points** but **four UTF-8 bytes**: `A` is 1 byte, `é` is 2 bytes, `B` is 1 byte.
- The first batch has **two buffers**; the second batch has **one buffer**. Total is 2 batches yet 3 buffers, showing why they must not be conflated.
- The two bytes of `é` reside in separate buffers. Calling `new String(part, UTF_8)` on **each buffer** and concatenating strings would yield replacement characters from splitting an encoded sequence.
- `duplicate()` creates a new read cursor; backing data is still shared, while `one.position()`, `two.position()`, and `three.position()` remain unchanged.
- `List.of` and `asReadOnlyBuffer` simulate the immutable/read-only nature of data provided by HTTP Client. This is an **artificial test model**, not evidence about real HTTP batch sizes.

**Memory note:** this example collects all bytes to decode only because the data is 4 bytes long. For large bodies, use an **incremental `CharsetDecoder`**, streaming parser, or continuous output sink instead of accumulating everything into `ByteArrayOutputStream`.

## 6. Lifecycle of `Flow.Subscriber<List<ByteBuffer>>`

A subscriber has four main callbacks:

| Callback | When invoked? | What to do |
| --- | --- | --- |
| `onSubscribe(subscription)` | Before subscription data events | Store subscription, decide how many items to request or cancel |
| `onNext(List<ByteBuffer> batch)` | A requested item is available | Process **all buffers** in the batch in order; check limits; request more when ready |
| `onError(Throwable error)` | Publisher/subscription failed | Record error, fail future, release application state |
| `onComplete()` | Publisher has no more data; normal completion | Complete result, close/commit sink after validation |

Normally, `onError` and `onComplete` are two **mutually exclusive terminal signals**. After a terminal event, no more `onNext` calls occur for that subscription.

### `request(n)` is item-based backpressure, not byte-based

`Flow.Subscription.request(n)` increases the requested item count:

```java
subscription.request(1); // At most one next onNext call.
```

This is a **snippet inside a subscriber**, not a standalone program. With `Flow.Publisher<List<ByteBuffer>>`, one item can hold **multiple buffers** and vary in total size. Do not call `request(1024)` thinking it asks for 1024 bytes.

- `request(n)` with `n <= 0` violates the contract; the subscriber receives `onError` with `IllegalArgumentException`.
- `request(Long.MAX_VALUE)` may be treated as effectively unbounded demand; unsuitable when you need to cap in-flight batches.
- Calling `request(1)` and only requesting the next batch **after processing the current batch** is a simple throttling pattern.
- Backpressure does not replace an **absolute byte cap**, because each batch can be large, HTTP Client may buffer internally, and socket/proxy layers have their own behavior.

### What NOT to do inside callbacks

Avoid heavy operations or uncontrolled blocking directly inside `onNext`. Callbacks may execute on HTTP Client's executor; long blocking can hurt throughput and other requests. If transferring data to another thread/queue, design a **bounded queue** and `request` more only when downstream can actually accept it.

Do not call `onComplete` or `onError` directly to terminate upstream. To stop early, call `subscription.cancel()` and complete your application state yourself; **cancellation does not guarantee a subsequent terminal callback**.

## 7. Example 2 — real HTTP loopback, body streaming, and byte cap

The following example spins up a minimal HTTP/1.1 server on **`127.0.0.1`**, sends the body `"AéB\n"`, and receives the response via `BodyHandlers.ofPublisher()`. The subscriber reads each `List<ByteBuffer>`, requests one batch at a time, enforces a **128-byte** limit, and completes via `CompletableFuture`.

Create file **`PublisherResponseDemo.java`**:

```java
import java.io.BufferedReader;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.io.UncheckedIOException;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class PublisherResponseDemo {
    static final class BoundedCollector
            implements Flow.Subscriber<List<ByteBuffer>> {
        private final long limit;
        private final ByteArrayOutputStream data =
                new ByteArrayOutputStream();
        private Flow.Subscription subscription;
        private long received;
        final CompletableFuture<String> finished =
                new CompletableFuture<>();

        BoundedCollector(long limit) {
            this.limit = limit;
        }

        @Override
        public void onSubscribe(Flow.Subscription s) {
            if (subscription != null) {
                s.cancel();
                return;
            }
            subscription = s;
            s.request(1);
        }

        @Override
        public void onNext(List<ByteBuffer> batch) {
            if (finished.isDone()) {
                return;
            }
            try {
                for (ByteBuffer buffer : batch) {
                    ByteBuffer view = buffer.duplicate();
                    int size = view.remaining();
                    if (size > limit - received) {
                        subscription.cancel();
                        finished.completeExceptionally(
                                new IOException("Body limit exceeded"));
                        return;
                    }
                    byte[] bytes = new byte[size];
                    view.get(bytes);
                    data.write(bytes, 0, bytes.length);
                    received += size;
                }
                subscription.request(1);
            } catch (RuntimeException failure) {
                subscription.cancel();
                finished.completeExceptionally(failure);
            }
        }

        @Override
        public void onError(Throwable failure) {
            finished.completeExceptionally(failure);
        }

        @Override
        public void onComplete() {
            finished.complete(new String(
                    data.toByteArray(), StandardCharsets.UTF_8));
        }

        long byteCount() {
            return received;
        }
    }

    public static void main(String[] args) throws Exception {
        InetAddress loopback =
                InetAddress.getByName("127.0.0.1");

        try (ServerSocket server = new ServerSocket(0, 1, loopback)) {
            ExecutorService worker = Executors.newSingleThreadExecutor();
            try {
                Future<?> serverTask = worker.submit(() -> {
                    try (Socket socket = server.accept()) {
                        socket.setSoTimeout(5000);
                        BufferedReader reader = new BufferedReader(
                                new InputStreamReader(
                                        socket.getInputStream(),
                                        StandardCharsets.US_ASCII));

                        String line = reader.readLine();
                        if (line == null || !line.startsWith("GET ")) {
                            throw new IOException("Unexpected request");
                        }
                        while ((line = reader.readLine()) != null
                                && !line.isEmpty()) {
                            // Read HTTP/1.1 request headers.
                        }

                        byte[] body = "AéB\n".getBytes(
                                StandardCharsets.UTF_8);
                        String headers =
                                "HTTP/1.1 200 OK\r\n"
                                + "Content-Type: text/plain; charset=utf-8\r\n"
                                + "Content-Length: " + body.length + "\r\n"
                                + "Connection: close\r\n\r\n";
                        OutputStream out = socket.getOutputStream();
                        out.write(headers.getBytes(
                                StandardCharsets.US_ASCII));
                        out.write(body);
                        out.flush();
                    } catch (IOException failure) {
                        throw new UncheckedIOException(failure);
                    }
                });

                URI uri = URI.create("http://127.0.0.1:"
                        + server.getLocalPort() + "/demo");
                HttpClient client = HttpClient.newBuilder()
                        .version(HttpClient.Version.HTTP_1_1)
                        .connectTimeout(Duration.ofSeconds(2))
                        .build();
                HttpRequest request = HttpRequest.newBuilder(uri)
                        .timeout(Duration.ofSeconds(5))
                        .GET().build();

                HttpResponse<Flow.Publisher<List<ByteBuffer>>> response =
                        client.send(request,
                                HttpResponse.BodyHandlers.ofPublisher());
                BoundedCollector collector = new BoundedCollector(128);
                response.body().subscribe(collector);
                String body = collector.finished.get(5, TimeUnit.SECONDS);
                serverTask.get(5, TimeUnit.SECONDS);

                System.out.println("HTTP status: " +
                        response.statusCode());
                System.out.println("Received bytes: " +
                        collector.byteCount());
                System.out.println("Body text: " + body.strip());
            } finally {
                worker.shutdownNow();
            }
        }
    }
}
```

### Compile and run

Use a maintained JDK whose compiler supports `--release 11`:

```sh
javac --release 11 -encoding UTF-8 PublisherResponseDemo.java
java PublisherResponseDemo
```

**Stdout when the system allows opening HTTP loopback:**

```text
HTTP status: 200
Received bytes: 5
Body text: AéB
```

**Detailed lifecycle explanation:**

1. The test server receives a GET request and sends a **5-byte UTF-8** response body: `A` = 1, `é` = 2, `B` = 1, newline `\n` = 1.
2. `client.send(..., BodyHandlers.ofPublisher())` returns `HttpResponse` containing a publisher. The body may not be completely received when the call returns.
3. `response.body().subscribe(collector)` registers a subscriber **exactly once**.
4. `onSubscribe` stores `Flow.Subscription` and calls `request(1)` to ask for the first batch.
5. Each `onNext` iterates over every `ByteBuffer` in the batch, using `duplicate()` to read without mutating the position of buffers handed over by HTTP Client.
6. Before copying, `size > limit - received` checks whether the ceiling would be exceeded. Subtracting avoids addition overflow on `received + size`. If exceeded, the subscriber **cancels** and completes `finished` exceptionally.
7. After successfully processing a batch, `request(1)` requests the next batch.
8. `onComplete` converts all received bytes within the 128-byte limit into UTF-8 text and completes `CompletableFuture`.
9. `collector.finished.get(5, TimeUnit.SECONDS)` waits for **body** completion, avoiding confusing it with when `send` got headers. `serverTask.get` confirms the test server finished.
10. `worker.shutdownNow()` and `try-with-resources` manage the test executor and sockets.

**Intentional nature of the demo:** `BoundedCollector` buffers up to **128 bytes** in `ByteArrayOutputStream` only because the test body is tiny. In large-scale production streaming, write each batch to a backpressured sink, compute hashes, or decode incrementally rather than keeping the whole response. The program does not depend on Internet access or external APIs; however, environments blocking loopback may prevent running the example.

### Why not print the number of `onNext` calls?

The number of batches, buffers per batch, and size of each buffer are **not guaranteed fixed by the API**, even when the server sends the exact same 5 bytes. If a test expects exactly 1 or 2 `onNext` calls, it is brittle across JDKs, OSes, or network conditions. The example checks only the end-to-end data of **5 bytes** and exact text `AéB`.

## 8. Normal completion, error, and mid-stream cancellation

### `onComplete()`

When upstream invokes `onComplete()`, the entire body delivered to the subscriber has finished normally. The subscriber can finalize checksums, close/commit the write destination, and report success to the caller. However, receiving all bytes does not mean **JSON/XML/schema is valid**: business validation must happen at the proper layer.

### `onError(Throwable)`

`onError` signals an unrecoverable stream failure. This could be a network error, reception failure, or an error from a publisher rejecting invalid requests. You must:

- Complete the future/result with **failure** instead of returning partially read data as if complete.
- Clean up application resources (temp files, buffers, queues, contexts).
- Preserve the cause for diagnostics; avoid logging sensitive data.
- Stop calling `request` after a terminal error.

### `subscription.cancel()`

When deciding not to read further (e.g., oversized body, user cancelled task, remainder unneeded), call:

```java
subscription.cancel();
```

This is an **illustrative snippet inside a subscriber** that stored a valid `subscription`.

- `cancel` is **best-effort**; some in-flight events may still occur.
- After `cancel`, there is **no guarantee** `onComplete` or `onError` will be called. Therefore complete **your own future** or clean up state via an application-managed mechanism.
- Cancelling before consuming the full body may cause the HTTP connection to close and **become ineligible for reuse**, depending on protocol and implementation. This is a trade-off to avoid reading unwanted data.
- Never "abandon" a publisher without subscribing or cancelling. Java documentation requires subscribing once and either **reading to a terminal event** or **cancelling the subscription** to free HTTP exchange resources.

### What if a timeout happens while waiting for the body?

`CompletableFuture.get(timeout, unit)` timing out on the **caller** does not automatically guarantee the subscription was cancelled. In real systems, coordinate **timeout/deadline with cancel** and handle races among cancel, `onNext`, `onError`, and `onComplete`. The learning example uses finite timeouts and a fast local server; when scaling to production, design a clear cancellation path and test it.

## 9. Retaining buffers vs. copying? Choose by ownership and memory budget

Three common strategies:

| Strategy | Action | When suitable | Risk |
| --- | --- | --- | --- |
| Process immediately | Traverse buffers in `onNext`, compute hash/stats/write to sink, drop references | Continuous streaming, low RAM | If downstream is slow, must throttle requests |
| Retain references | Store `List<ByteBuffer>` or `duplicate()` in a bounded queue | Downstream needs asynchronous processing | Pins heap/direct memory regions; can cause memory pressure |
| Copy data | Copy `remaining()` slice into app-owned `byte[]`/file | Needs independent lifecycle, bounded storage | Allocation/copy overhead; requires max size |

**Important:** HTTP Client no longer uses the lists/buffers after handing them to the subscriber, yet that **does not exempt the application from managing memory retention**. If a direct buffer slices a large native memory region, keeping even a small view long-term can retain the large backing storage. To hold data truly independently without pinning the backing buffer, copy the **bytes** within a limit.

### Do not use `duplicate()` as a data-copy mechanism

`ByteBuffer.duplicate()` creates a new buffer object with independent `position`, `limit`, and `mark`, while **underlying content is shared**. It works well for reading without altering the original's cursor. If your goal is storing bytes independent of backing memory, do:

```java
ByteBuffer view = original.duplicate();
byte[] owned = new byte[view.remaining()];
view.get(owned);
```

This is a **snippet inside a method** where `original` is a `ByteBuffer` and size has already been checked. `owned` is a newly allocated array holding just the remaining bytes. If received data is very large, do not copy unboundedly into arrays; use a streaming write destination.

## 10. Bytes and text: never decode UTF-8 buffer by buffer

A Unicode character can span multiple UTF-8 bytes, and those bytes can land in **two different batches**. For example, `é` has two UTF-8 bytes. If a decoder receives only the first byte and is told to produce complete text immediately, it can emit a replacement character or report incomplete input.

**Not recommended:**

```java
for (ByteBuffer buffer : batch) {
    byte[] bytes = new byte[buffer.remaining()];
    buffer.get(bytes);
    String text = new String(bytes, StandardCharsets.UTF_8);
    // Can decode incorrectly if a code point splits across two buffers.
}
```

This is an **illustrative bad example** inside `onNext`. Apart from position concerns, it **decodes each fragment independently**.

Two right approaches depending on scale:

- **Small payload with a hard cap:** collect all bytes (as in the two examples), then decode once with the proper charset; validate schema/format.
- **Large payload/unbounded stream:** use a single **stateful `CharsetDecoder`** across batches; carry over incomplete trailing bytes in a remainder buffer, invoke the decoder with the proper `endOfInput` flag, and handle `CoderResult` (`UNDERFLOW`/`OVERFLOW`/`ERROR`). Do not create a new decoder per buffer.

If the application simply downloads a binary file, **do not convert bytes into `String`**. Write raw bytes to the sink and verify checksums, media type, and size limits appropriately.

**Measure size in bytes:** `String.length()` counts UTF-16 code units, not network bytes. For a 10 MiB body limit, track the sum of received `ByteBuffer.remaining()`, rather than inferring from character counts.

## 11. Practical backpressure: batches, queues, and system load

The `request(1)` pattern ensures the subscriber does not proactively ask for many items at once. However, this is **batch-level throttling**, not an absolute memory cap.

A real system can use a pipeline:

```text
HTTP Client (publisher)
        |
        v
Subscriber<List<ByteBuffer>>
        |
        v
Bounded queue / per-batch processing
        |
        +--> File write
        +--> Incremental hash
        +--> Streaming parser
        +--> Limit/state checks
```

If downstream is fast, finish the batch and call `request(1)`. If downstream is slow, hold few items in a bounded queue and **request more only** when downstream has capacity. If the queue is full and cannot process or wait safely, cancel/error per policy.

Never call `request(Long.MAX_VALUE)` and push every `List<ByteBuffer>` into an unbounded collection. Doing so throws away backpressure benefits and can trigger out-of-memory errors even though HTTP Client delivers data as a stream.

### Every layer buffers

- TCP and HTTP Client may already receive or buffer data before the subscriber consumes it.
- `Flow.Subscription.request(n)` controls **item demand** at the Publisher/Subscriber boundary; it does not directly dictate TCP packet sizes or guarantee that strictly N bytes sit in RAM.
- `ByteBuffer.remaining()` is the size of the **current buffer's readable slice**; a single `onNext` may carry multiple buffers.
- To enforce a **hard body cap**, count **actual received bytes** and cancel when exceeded.
- If HTTP compression is used, distinguish **wire body size** from **decompressed data size** according to your protection goals; apply limits at the right layers.

## 12. HTTP status codes and body consumption

`BodyHandlers.ofPublisher()`, like standard Java 11 body handlers, **does not automatically reject responses based on `statusCode()`**. You can receive an `HttpResponse` with `404` or `503` and a publisher for an error body.

This leads to an important decision:

1. Read `response.statusCode()` and headers when available.
2. If the response body is needed (e.g., error JSON), subscribe and process it with a **dedicated limit**.
3. If the body is not needed, still **subscribe to consume** or **subscribe then cancel**; never abandon the publisher.
4. Return a classified outcome per API contract rather than relying solely on `IOException` to infer success.

For instance, `onError` can signal an I/O error after response headers arrive; conversely, HTTP `500` can finish delivering its body normally with `onComplete`. **Stream completion does not imply HTTP/partner business success.**

For applications with complex status policies, use a **custom `HttpResponse.BodyHandler`** to pick a `BodySubscriber` from `ResponseInfo.statusCode()` and headers before receiving the body. Keep the handler's return type consistent and cleanly handle error data and resources. This is an extension option, not a requirement to rewrite the HTTP protocol.

## 13. Choosing the right body handler for your data

| Need | Java 11 API | Lifecycle characteristics |
| --- | --- | --- |
| Small response with known safe cap | `BodyHandlers.ofString(UTF_8)` / `ofByteArray()` | Body result is assembled before `HttpResponse` completes |
| File download | `BodyHandlers.ofFile(path)` | Writes body to file; convenient for downloads, still needs size policy and failed-file cleanup |
| Sequential `InputStream` processing | `BodyHandlers.ofInputStream()` | Response may return before body; must **read to EOF or close stream** |
| Batch-buffer processing and backpressure | **`BodyHandlers.ofPublisher()`** | Must **subscribe exactly once**, run to terminal or cancel |
| Route bytes directly to an app `Flow.Subscriber` | `BodyHandlers.fromSubscriber(subscriber)` | Adapter feeding batches to subscriber; result timing depends on completion callback |
| Line-oriented text | `BodyHandlers.ofLines()` | Returns `Stream<String>`; must consume completely or close stream |
| Response content unneeded | `BodyHandlers.discarding()` | Body is discarded without retaining data |
| Adjust batch sizing for downstream | `BodyHandlers.buffering(handler, size)` | `size` adjusts buffering; **not** a **total body byte cap** |

The APIs in this table exist in Java 11. Some newer JDK releases add helper utilities for limiting bodies; **do not use APIs added after Java 11** if your exercise or library must compile with `--release 11`. On Java 11, enforce quotas explicitly in a subscriber or with appropriate stream control.

### How do `ofPublisher()` and `fromSubscriber()` differ?

- `ofPublisher()`: the response returns a **`Publisher<List<ByteBuffer>>`**; calling code **subscribes later** when ready to process the body.
- `fromSubscriber(subscriber)`: supplies an **application-created subscriber** immediately when choosing the handler; HTTP Client feeds batches to that subscriber. With the `Void`-returning overload, the response completes when the subscriber receives its appropriate terminal event.
- Use `ofPublisher()` when you want to control subscription timing and publisher routing; use `fromSubscriber` when a subscriber is already designed to consume the body directly.

## 14. Testing techniques: do not depend on batch sizes

Tests you should have:

| Scenario | Check |
| --- | --- |
| Body split into 1, 2, or more buffers | Concatenation preserves exact byte order |
| A UTF-8 character split across two batches | Decoder/assembler still produces exact text |
| One batch containing multiple `ByteBuffer`s | Subscriber processes every buffer completely |
| Initial `ByteBuffer.position()` nonzero | Reads only `remaining()`, not mistakenly `capacity()` |
| Direct/read-only buffers | Does not call `array()` or `put()` |
| Batch exceeds limit | Subscriber cancels and completes result exceptionally |
| Upstream signals `onError` mid-body | Does not report success with partial data |
| Upstream signals `onComplete` | Finishes successfully, closes/commits sink when valid |
| User or deadline cancellation | Does not hang waiting for unguaranteed terminal callbacks |
| HTTP 200/404/503 with distinct bodies | Status is classified **separately** from stream lifecycle |
| Subscriber calls `request(0)` | Stream fails per `Flow.Subscription` |
| Subscribing to publisher a second time | Receives `IllegalStateException` per single-use publisher contract |
| HTTP/1.1 and HTTP/2 | Does not assume fixed chunk/batch counts across protocols |

**Do not assert "`onNext` must be called exactly 3 times".** Tests should check **byte content, ordering, limits, completion/error callbacks**, and resource release. HTTP Client is free to choose different buffer splits.

## 15. Common mistakes

**Mistake 1 — Treating `List<ByteBuffer>` as `byte[]`.** `onNext` receives a **list** containing multiple buffers, not a single buffer. Iterate at both levels.

**Mistake 2 — Calling `request(1)` and assuming exactly one byte arrives.** Each `onNext` carries a `List<ByteBuffer>` of variable size. Byte limits must be checked separately.

**Mistake 3 — Believing `send(...ofPublisher())` waits for the body to finish.** It returns the response once headers are ready; the body may still be transferring. Track `onComplete`/`onError`.

**Mistake 4 — Never subscribing.** The returned publisher must be subscribed once and either consumed or cancelled; otherwise HTTP resources can remain held.

**Mistake 5 — Subscribing multiple times.** `ofPublisher()` supports only one subscriber; subsequent attempts receive `IllegalStateException`.

**Mistake 6 — Calling `buffer.array()` on read-only/direct buffers.** There is no guarantee an accessible backing array exists. Read from `duplicate()` via `get`/`remaining`.

**Mistake 7 — Using `capacity()` to count bytes.** Use `remaining()` and the `[position, limit)` range.

**Mistake 8 — Trying to modify the list or call `put` on HTTP Client buffers.** Data is delivered to subscribers as **unmodifiable lists** and **read-only `ByteBuffer`s**.

**Mistake 9 — Retaining all buffers indefinitely.** Buffers can pin significant heap/direct memory. If long-term retention is needed, enforce a budget and copy/stream to storage.

**Mistake 10 — Using `duplicate()` as an independent byte copy.** It only creates an independent cursor while sharing backing content.

**Mistake 11 — Running `new String(bytes, UTF_8)` per chunk.** Can split multi-byte characters and corrupt text. Decode incrementally or assemble bytes within a cap.

**Mistake 12 — Cancelling the subscription and still waiting for `onComplete`.** Cancellation does not guarantee a terminal event; callers need an independent completion/cancellation mechanism.

**Mistake 13 — Receiving `onError` yet committing files/totals as successful.** Fail fast, delete temporary data, or keep failure states explicit.

**Mistake 14 — Thinking Flow control solves every RAM problem.** `request(1)` only limits requested item counts, not byte sizes or internal buffering.

**Mistake 15 — Thinking a successful stream completion means HTTP status 2xx.** `404`/`503` can still carry a body and finish normally.

**Mistake 16 — Performing unbounded heavy processing or blocking I/O inside callbacks.** Can stall throughput and other requests. Use bounded queues, controlled executors, and backpressure.

## 16. Practice exercises

### Exercise 1 — Counting batches, buffers, and bytes

Run `BufferBatchDemo.java` and explain why:
- `Batches: 2`;
- `Buffers: 3`;
- `Bytes: 4` for the text `AéB`.

Change the grouping to one batch containing three buffers and verify that **total bytes and text remain unchanged** even though the batch count changes.

### Exercise 2 — Checking cursors

Replace one buffer in `BufferBatchDemo` with a `ByteBuffer` having `position = 1` and `limit = 3`. Verify that only the two bytes from the current position are read. Explain why `remaining()` is the right read size while `capacity()` is insufficient.

### Exercise 3 — Body limit and cancel

In `PublisherResponseDemo.java`, change:

```java
BoundedCollector collector = new BoundedCollector(128);
```

to:

```java
BoundedCollector collector = new BoundedCollector(3);
```

This is a **single-line edit in the program**, not a standalone program. The server body is still **5 bytes** long, so the collector must call `cancel()` and complete `finished` **exceptionally** with `"Body limit exceeded"`. When run, since `main` awaits `finished.get` and declares `throws Exception`, the result will be an exception instead of the three success stdout lines. In production, catch `ExecutionException`, inspect `getCause()` for classified error reporting, and clean up/record cancellation state explicitly.

### Exercise 4 — Avoiding batch-count assumptions

Add a counter for `onNext` calls in the loopback example, run it multiple times, and observe. Avoid asserting a fixed callback count; instead assert **5 total bytes** and exact content `AéB`. Explain why TCP/HTTP fragmentation and buffering do not represent business record boundaries.

### Exercise 5 — Saving large files

Design a subscriber that writes each `ByteBuffer` to a **temporary** file with a 20 MiB total cap and processing deadline. Rename the temporary file to the final file only when `onComplete` arrives and checksum/metadata are valid. On `onError` or cancellation, delete the temporary file per policy. Describe how to handle partial writes and backpressure against a slow write sink.

### Exercise 6 — Stateful UTF-8 decoder

Pass the bytes of a non-BMP code point across two separate `onNext` calls. Use a single `CharsetDecoder` to decode incrementally, preserve incomplete bytes upon `CoderResult.UNDERFLOW`, and flush the decoder only on `onComplete`. Explain why you must not call `new String` per buffer.

### Completion checklist

- [ ] Understand the `Flow.Publisher<List<ByteBuffer>>` type from `BodyHandlers.ofPublisher()` in Java 11.
- [ ] Distinguish available response headers from an incomplete body.
- [ ] Know that an `onNext` receives a **List**, which may contain multiple buffers.
- [ ] Know that `request(n)` counts items, not bytes.
- [ ] Read buffers using `remaining()`, `duplicate()`, without relying on `array()`.
- [ ] Understand unmodifiable lists, read-only buffers, and that the client stops using them after handoff.
- [ ] Know that holding views can retain backing storage; `duplicate()` does not copy bytes.
- [ ] Monitor `onComplete`/`onError` and proactively cancel when stopping early.
- [ ] Enforce byte limits, deadlines, and large-body handling rules.
- [ ] Do not decode UTF-8 separately per buffer.
- [ ] Ran both examples with a compiler supporting `--release 11` and verified stdout.

## 17. Official references that still apply

1. [Java SE 11 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): `ofPublisher()`, `ofInputStream()`, `ofFile()`, `fromSubscriber()`, `ofLines()`, and `buffering()`.
2. [Java SE 11 — HttpResponse.BodySubscribers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html): **single-subscription** publisher rules, read-to-terminal or cancel, potential loss of connection reuse.
3. [Java SE 11 — HttpResponse.BodySubscriber](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscriber.html): ordered flow, unmodifiable lists, read-only buffers, and handoff lifecycle.
4. [Java SE 11 — Flow.Subscriber](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/Flow.Subscriber.html): the four callbacks and notification ordering.
5. [Java SE 11 — Flow.Subscription](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/Flow.Subscription.html): `request(n)`, `cancel()`, error signals on `n <= 0`, and best-effort cancel.
6. [Java SE 11 — ByteBuffer](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/ByteBuffer.html): `position`, `limit`, `remaining`, `duplicate`, direct/read-only buffers.
7. [Java SE 25 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): confirms streaming APIs remain maintained on modern LTS JDKs.

**Practical conclusion:** with `BodyHandlers.ofPublisher()`, the HTTP data lifecycle **does not end when `HttpResponse` is returned**. The caller must subscribe **once**, throttle received `List<ByteBuffer>` items via `request`, process each buffer according to `remaining()` in exact order, and **consume until `onComplete`/`onError` or cancel the subscription**. Do not confuse batches with bytes, buffer cursors with data copies, or I/O completion with business payload validity.
