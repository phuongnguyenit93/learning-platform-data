# Backpressure and Processing Rate Limiting in HTTP Body Streaming — Java 11

## Objectives

When downloading a large HTTP response or sending a request body as a stream, the network can supply data faster than the application can process it. If you read and push every chunk into an unbounded queue, memory grows with unprocessed data; if you run blocking processing directly inside the I/O callback, many other connections can slow down. **Backpressure** is a mechanism allowing the consuming side to control *how many more items may be emitted* before further consumption, creating a bounded data pipeline.

Java 11 provides supported APIs for this: `java.util.concurrent.Flow`, `Flow.Subscription.request(long)`, `HttpResponse.BodyHandlers.ofPublisher()`, `BodyHandlers.fromSubscriber(...)`, and `HttpRequest.BodyPublishers.fromPublisher(...)`. HTTP Client's `BodySubscriber` uses `Flow.Subscriber<List<ByteBuffer>>`; the request `BodyPublisher` uses `Flow.Publisher<ByteBuffer>`. Use the correct type for each data direction.

After this lesson, you will know how to:

1. Accurately explain the `Publisher → Subscription → Subscriber` lifecycle; distinguish `request(1)` from "reading one byte".
2. Use **bounded demand** to receive one HTTP body batch, offload processing to a separate executor, and call `request(1)` again only after the previous batch has been processed.
3. Distinguish **backpressure**, **rate limiting (bytes/sec or requests/sec)**, **concurrency limits**, **total body size caps**, and **buffering**.
4. Throttle processing speed without calling `Thread.sleep` inside `onNext` on a network callback thread; understand the limitations of time-based pacing.
5. Properly handle `onComplete`, `onError`, `cancel`, 4xx/5xx responses, and cancellation when exceeding size thresholds.
6. Run an end-to-end test using a local HTTP server, verifying full byte reception, one-batch-at-a-time demand, pacing, and cancellation on size overflow.
7. Know when to choose `ofInputStream()`, `ofLines()`, `ofPublisher()`, or a custom subscriber instead of `ofString()`/`ofByteArray()`.

The methods used in the program are all available on Java 11; the introduction avoids APIs appearing only in JDK releases newer than the Java 11 baseline.

## 1. Why does streaming need backpressure?

Suppose a server returns a 2 GiB body while the application can process on average 4 MiB/sec. If the network callback pushes everything received into an unbounded `ArrayList<byte[]>` or `BlockingQueue`, unprocessed data can grow huge in a short time, causing heavy GC pressure or `OutOfMemoryError`.

Desired data path:

~~~text
Network / HTTP Client
      |
      v
Flow.Publisher<List<ByteBuffer>>
      |
      | onSubscribe(subscription)
      | request(1)  <----------------------------+
      v                                         |
Flow.Subscriber.onNext(batch)                  |
      |                                         |
      v                                         |
bounded single-worker processing               |
      |                                         |
      +---- after processing -> request(1) -----+
      |
      v
onComplete / onError / cancel
~~~

The core point is not "reading fewer bytes at once", but **not granting more demand until processing capacity is available**. Data may still reside in buffers of HTTP Client, TLS, the OS, TCP, or the server: `Flow` backpressure **does not mean** the whole network holds only one batch or the server stops producing data immediately.

### 1.1. Limiting units to distinguish

| Concept | Unit | How it is controlled | What it does **not** guarantee |
| --- | --- | --- | --- |
| **Flow demand** | Number of `onNext` calls | `subscription.request(n)` | Does not mean "n bytes". |
| **Body limit** | Total bytes | Count `ByteBuffer.remaining()`, reject/cancel when exceeded | Does not prevent lower layers below the app from allocating buffers. |
| **Processing rate** | Bytes/sec, records/sec | Pacing, token bucket, scheduled processing | Does not necessarily throttle server emission/wire rate at every layer. |
| **Concurrency limit** | Number of active connection tasks | `Semaphore`, bounded executor, bounded queue | Does not directly limit bytes per request. |
| **Queue capacity** | Item count and/or total queued bytes | Bounded queue + overload policy | Does not by itself cap the size of a single individual item. |
| **Timeout** | Time | `HttpRequest.Builder.timeout`, `CompletableFuture.orTimeout` | Does not make the server roll back an already-received request. |

Production systems often must **combine all five** of the first rules with timeouts. Using `request(1)` alone is not enough to cap total size, and a `Semaphore` for 10 requests does not stop a single response with a multi-GiB body.

## 2. Java Flow contract in Java 11

### 2.1. Publisher, Subscriber, and Subscription

The `java.util.concurrent.Flow` interfaces were introduced in Java 9 and remain supported:

- `Flow.Publisher<T>`: emitter of items of type `T`.
- `Flow.Subscriber<T>`: receiver, defining `onSubscribe`, `onNext`, `onError`, and `onComplete`.
- `Flow.Subscription`: control link between one publisher and one subscriber; supports `request(long n)` and `cancel()`.

Typical lifecycle:

~~~text
publisher.subscribe(subscriber)
  -> subscriber.onSubscribe(subscription)
  -> subscriber calls subscription.request(n)
  -> publisher calls onNext(item) at most as demanded
  -> more request(n) / more onNext(item)
  -> onComplete() OR onError(cause)
~~~

**`request(n)` adds `n` to unfulfilled demand**, rather than setting demand equal to `n`. Per Javadoc, `n <= 0` is an illegal request and causes `onError` with `IllegalArgumentException`. `request(Long.MAX_VALUE)` is treated as effectively unbounded demand; do not use it in a subscriber that needs to cap pending work.

`cancel()` is **best effort**, so signals may still be emitted after calling it; a cancelled subscription is not required to receive `onComplete` or `onError`. Do not rely on terminal callbacks to release resources **after actively cancelling**: complete your result future and clean up yourself per application policy.

Per the `Flow` contract, callbacks for a subscription are invoked in order, yet you should not assume they always run on a specifically named thread. If handing off data to another executor, your own code must ensure ordering, error handling, and shutting down the executor.

### 2.2. For HTTP responses, one item is not one byte

Java 11 defines:

~~~java
HttpResponse.BodySubscriber<T>
        extends Flow.Subscriber<List<ByteBuffer>>
~~~

When using `BodyHandlers.ofPublisher()`, the body type is:

~~~java
Flow.Publisher<List<ByteBuffer>>
~~~

Thus `request(1)` grants permission to receive **one `onNext(List<ByteBuffer>)`**, where the list may contain multiple buffers and each buffer has a variable byte count. Do not infer "one demand request = one `ByteBuffer` = one TCP packet = one KB". List/buffer sizes depend on segmentation and implementation.

Lists passed to `BodySubscriber` are structurally unmodifiable, and the `ByteBuffer`s are read-only. After passing them to the subscriber, HTTP Client does not reuse them per the Javadoc contract. When processing, you can use `buffer.asReadOnlyBuffer()` or `duplicate()` for an independent cursor without altering the source buffer's position/limit. If transferring data to another system for long-term retention, establish clear ownership or make a proper copy.

### 2.3. For HTTP requests, the publisher direction differs

`HttpRequest.BodyPublisher` extends `Flow.Publisher<ByteBuffer>`: each item is **one `ByteBuffer`**, not `List<ByteBuffer>`. To use a custom publisher source:

~~~java
// Illustrative: source is a valid Flow.Publisher<ByteBuffer>.
HttpRequest.BodyPublisher body =
        HttpRequest.BodyPublishers.fromPublisher(source);
~~~

Overload with `contentLength`:

~~~java
// Illustrative: exactLength must equal total bytes actually emitted.
HttpRequest.BodyPublisher body =
        HttpRequest.BodyPublishers.fromPublisher(source, exactLength);
~~~

Do not mistakenly pass a response `Flow.Publisher<List<ByteBuffer>>` as a request `BodyPublisher` without a proper type conversion step. With the fixed-length overload, `exactLength` must match total bytes. If length is unknown ahead of time, use the overload without length so the client selects appropriate framing.

If HTTP Client must resend a request (retry/redirect/auth challenge depending on configuration and situation), the body publisher may be subscribed to again; a custom publisher needs a strategy to replay data accurately or reject appropriately. Do not build a publisher on a single-use `InputStream` assuming resends are always safe.

## 3. Choosing the right response streaming approach

### 3.1. Comparing BodyHandlers

| Java 11 API | `HttpResponse.body()` | Characteristics |
| --- | --- | --- |
| `BodyHandlers.ofString()` | `String` | Reads and decodes full body; simple, holds entire text in memory. |
| `BodyHandlers.ofByteArray()` | `byte[]` | Holds all bytes in memory; unsuitable for unbounded payloads. |
| `BodyHandlers.ofFile(path)` | `Path` | Streams body to file; good for file downloads; must control destination/permissions/disk space. |
| `BodyHandlers.ofInputStream()` | `InputStream` | Response returns after reading headers, body may not be fully read; caller reads/closes stream. |
| `BodyHandlers.ofLines()` | `Stream<String>` | Streams text lines; close stream and uses charset per contract. |
| `BodyHandlers.ofPublisher()` | `Flow.Publisher<List<ByteBuffer>>` | Streams bytes via `Flow`; **can only be subscribed once**. |
| `BodyHandlers.fromSubscriber(subscriber)` | `Void` | Adapter for a subscriber managing its own target data; response future completes after subscriber's terminal event. |
| `BodyHandlers.fromLineSubscriber(...)` | Depends on overload | Converts text data into individual lines for `Flow.Subscriber<String>`. |
| `BodyHandlers.buffering(handler, bufferSize)` | Per inner handler | Aggregates buffers before passing downstream; **not** a rate limiter or total body cap. |

The `BodySubscriber` Javadoc notes a crucial point: to release HTTP exchange resources, the subscriber must **keep requesting until `onComplete`/`onError` or cancel** if unwilling or unable to read further. Cancelling before consuming the full body may cause the underlying HTTP connection to close, reducing reuse.

`BodyHandlers.ofPublisher()` returns the response after headers are read while the body may still be arriving. Obtaining `HttpResponse` and **neither subscribing** nor cancelling can retain resources. With `ofInputStream()`, you must likewise consume/close the stream; do not use `readAllBytes()` for large bodies when bounded memory is the goal.

### 3.2. Example InputStream reading loop

**Illustrative** snippet, assuming `client` and `request` exist:

~~~java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream input = response.body()) {
    byte[] chunk = new byte[8192];
    long total = 0;
    int count;
    while ((count = input.read(chunk)) != -1) {
        total += count;
        if (total > 50L * 1024 * 1024) {
            throw new IOException("Body exceeds 50 MiB");
        }
        processBytes(chunk, count);
    }
}
~~~

`processBytes` is an **illustrative** application method, not part of the JDK. This approach keeps an application buffer of ~8 KiB and enforces a total byte cap itself. `input.read(...)` can **block**, so run it on an appropriate I/O/worker thread; avoid calling it directly on a UI/event-loop thread. Closing `InputStream` before reading completely may cancel the HTTP exchange and hinder connection reuse.

If you want a non-blocking/event-driven model, `ofPublisher` combined with `Flow.Subscription` enables item-by-item throttling.

## 4. Designing a subscriber with a small demand window

### 4.1. Why use a 1-batch window?

A simple subscriber that easily causes overload:

~~~java
@Override
public void onSubscribe(Flow.Subscription subscription) {
    this.subscription = subscription;
    subscription.request(Long.MAX_VALUE);  // effectively unbounded
}
~~~

It lets the publisher push many `onNext` calls before the consumer finishes processing, especially if `onNext` enqueues data into another queue. If that queue is unbounded, queued bytes can grow without limit.

Single-batch window:

~~~java
@Override
public void onSubscribe(Flow.Subscription subscription) {
    this.subscription = subscription;
    subscription.request(1);
}

// onNext: receive batch, hand off processing to separate worker.
// After the worker finishes that batch:
// subscription.request(1);
~~~

Benefit: no new demand is granted until the consumer finishes the prior work. **Do not call `request(1)` immediately after merely enqueueing a task** if your goal is to bound **unfinished work**; otherwise data can still pile up in the executor queue.

For higher throughput, you can use a window `W > 1` with an executor having a bounded queue; however, keep demand bounded by active/queued tasks while also capping **bytes per batch**. A single batch can still be very large even when `W == 1`, so a size cap is still needed.

### 4.2. Decoupling callbacks from heavy processing

**Do not** run database writes, heavy JSON parsing, encryption, or `Thread.sleep` inside `onNext` on an uncontrolled HTTP callback thread. When processing takes time:

1. `onNext` validates the batch and hands it off to a **separate executor** with clear data ownership.
2. The worker measures size, checks limits, and processes bytes in order.
3. The worker calls `subscription.request(1)` only after processing succeeds and it wishes to continue.
4. On error, fail the result future explicitly and call `subscription.cancel()` to stop receiving more.
5. `onComplete`/`onError` completes the result future and shuts down the executor after queued tasks finish in proper order.

A single-threaded executor preserves batch ordering for **one** response. In a server handling many concurrent responses, do not spawn unbounded executors/threads per response; use a managed pool with reasonable request concurrency and queue limits. The example below favors clarity by using a single-thread worker for **one** test response.

## 5. Processing rate limiting differs from backpressure

Suppose you want **not to process too fast** (e.g., to reduce pressure on a downstream database or I/O). After processing a batch of `B` bytes, you can pause proportionally to target rate `R` bytes/sec before requesting the next batch:

~~~text
pauseNanos = B * 1_000_000_000 / R
~~~

In the runnable example, the pause uses `LockSupport.parkNanos` on a **separate worker**, not on the HTTP callback thread. It demonstrates byte-based **consumption pacing** and introduces delay between demand grants.

However, this is **not a precise rate limiter with a hard SLA**:

- The first batch can arrive immediately; the system allows bursts.
- `parkNanos` is best-effort sleeping; scheduling, interrupts, and clock resolution can make actual timing vary.
- Bytes may already sit in TCP/HTTP Client buffers before the app reads them; pacing does not equal "server only emits R bytes/sec".
- The formula `B * 1e9` must guard against `long` overflow for large inputs; the demo uses small batches only.
- If you need **true rate limiting over time windows with burst control**, use a **token bucket** or **leaky bucket** algorithm with a monotonic clock, finite capacity, and token checks before processing. If limiting requests/sec is also required, place the limiter **before sending requests**, not only in the response subscriber.

### 5.1. Token bucket: design formula

With refill rate `r` tokens/sec, maximum `capacity`, and current `tokens`:

~~~text
elapsedSeconds = (nowNanos - lastNanos) / 1e9
tokens = min(capacity, tokens + elapsedSeconds * r)

if tokens >= cost:
    tokens -= cost
    allow action
else:
    schedule a later retry / wait asynchronously
~~~

If **one token equals one byte**, `cost` should be actual byte count; if **one token equals one request**, `cost = 1`. A streaming request of unknown size may have to charge per batch. State updates on a shared token bucket must be thread-safe; avoid holding locks while waiting on I/O.

At the `Flow` integration point, **grant new demand only when processing resources are available**. Still, since `request(1)` grants an `onNext(List<ByteBuffer>)` of unknown size upfront, request demand cannot serve as an exact byte-level token allocator: the app can track/throttle received bytes alongside a total byte limit, or insert a separate segmenting buffer layer with explicit capacity rules.

### 5.2. Limiting concurrent connections or requests

If the system performs many large requests, cap the number of concurrently streaming responses:

~~~java
// Illustrative: shared Semaphore managed by the application.
Semaphore slots = new Semaphore(8);
slots.acquire();
try {
    // Send request, stream body, handle terminal state.
} finally {
    slots.release();
}
~~~

This snippet is **illustrative**, not a standalone program. In an asynchronous pipeline, **do not** call `slots.release()` right after `sendAsync` (before the body finishes); hold the permit until body terminal state or cancellation policy. Do not call blocking `slots.acquire()` on an event-loop/UI thread; use a bounded queue or asynchronous dispatcher instead.

## 6. Standalone Java 11 program: streaming + demand + pacing + byte cap

Create file **HttpBackpressureDemo.java**. The program uses:

- A `jdk.httpserver` test HTTP server on `127.0.0.1`, auto-assigned port, streaming **128 KiB** of binary data across multiple writes.
- Java 11 HTTP Client with `BodyHandlers.ofPublisher()` receiving `Flow.Publisher<List<ByteBuffer>>`.
- A subscriber calling only `request(1)`, handing batches to a **separate executor**, processing all bytes in order, and only then requesting the next batch.
- An **unsigned byte sum** to verify data integrity without holding the entire body in RAM.
- Simple worker pacing targeting **1 MiB/sec** for demo purposes, without claiming exact absolute network speed.
- `maxBytes` checking; testing a body exceeding a **4 KiB** cap to cancel and fail the future with a clear cause.

**Note:** because `List<ByteBuffer>` sizing is chosen by HTTP Client, the test does not assert an exact callback/batch count; it checks only that at least one batch arrived and no more than one batch was in-flight at a time. A batch may hold multiple `ByteBuffer`s. `BodyHandlers.ofPublisher()` permits subscribing only once per response publisher; the example issues a fresh request for the second test.

~~~java
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.ByteBuffer;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.locks.LockSupport;

public class HttpBackpressureDemo {
    private static void check(boolean pass, String message) {
        if (!pass) throw new AssertionError(message);
    }

    static final class Stats {
        final long bytes;
        final long sum;
        final int batches;
        final int peakPending;
        final long pacedNanos;

        Stats(long bytes, long sum, int batches, int peakPending,
              long pacedNanos) {
            this.bytes = bytes;
            this.sum = sum;
            this.batches = batches;
            this.peakPending = peakPending;
            this.pacedNanos = pacedNanos;
        }
    }

    static final class BoundedSubscriber
            implements Flow.Subscriber<List<ByteBuffer>>, AutoCloseable {
        final CompletableFuture<Stats> done = new CompletableFuture<>();
        private final ExecutorService processor =
                Executors.newSingleThreadExecutor();
        private final AtomicInteger pending = new AtomicInteger();
        private final AtomicInteger peak = new AtomicInteger();
        private final AtomicInteger batches = new AtomicInteger();
        private final long maxBytes;
        private final long bytesPerSecond;
        private volatile Flow.Subscription subscription;

        private long bytes;
        private long sum;
        private long pacedNanos;

        BoundedSubscriber(long maxBytes, long bytesPerSecond) {
            this.maxBytes = maxBytes;
            this.bytesPerSecond = bytesPerSecond;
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
        public void onNext(List<ByteBuffer> buffers) {
            int current = pending.incrementAndGet();
            peak.updateAndGet(old -> Math.max(old, current));
            if (current != 1) {
                done.completeExceptionally(
                        new IllegalStateException("More than one outstanding batch"));
                subscription.cancel();
                return;
            }
            batches.incrementAndGet();
            processor.execute(() -> {
                try {
                    long batchBytes = 0;
                    for (ByteBuffer buffer : buffers) {
                        ByteBuffer read = buffer.asReadOnlyBuffer();
                        int size = read.remaining();
                        if (size > maxBytes - bytes) {
                            throw new IllegalStateException("Body size limit exceeded");
                        }
                        batchBytes += size;
                        while (read.hasRemaining()) {
                            sum += read.get() & 0xFF;
                            bytes++;
                        }
                    }
                    if (bytesPerSecond > 0 && batchBytes > 0) {
                        long pause = batchBytes * 1_000_000_000L / bytesPerSecond;
                        pacedNanos += pause;
                        LockSupport.parkNanos(pause);
                    }
                    pending.decrementAndGet();
                    if (!done.isDone()) {
                        subscription.request(1);
                    }
                } catch (Throwable failure) {
                    pending.decrementAndGet();
                    done.completeExceptionally(failure);
                    subscription.cancel();
                }
            });
        }

        @Override
        public void onError(Throwable failure) {
            done.completeExceptionally(failure);
        }

        @Override
        public void onComplete() {
            processor.execute(() -> done.complete(new Stats(
                    bytes, sum, batches.get(), peak.get(), pacedNanos)));
        }

        @Override
        public void close() {
            if (!done.isDone() && subscription != null) {
                subscription.cancel();
            }
            processor.shutdownNow();
        }
    }

    private static HttpRequest get(URI base) {
        return HttpRequest.newBuilder(base.resolve("/stream"))
                .timeout(Duration.ofSeconds(10)).GET().build();
    }

    public static void main(String[] args) throws Exception {
        final byte[] payload = new byte[128 * 1024];
        long expectedSum = 0;
        for (int i = 0; i < payload.length; i++) {
            payload[i] = (byte) (i % 251);
            expectedSum += payload[i] & 0xFF;
        }

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        ExecutorService serverExecutor = Executors.newFixedThreadPool(2);
        server.setExecutor(serverExecutor);
        server.createContext("/stream", exchange -> {
            exchange.getResponseHeaders().set(
                    "Content-Type", "application/octet-stream");
            exchange.sendResponseHeaders(200, payload.length);
            try (OutputStream output = exchange.getResponseBody()) {
                for (int offset = 0; offset < payload.length; offset += 2048) {
                    output.write(payload, offset,
                            Math.min(2048, payload.length - offset));
                    output.flush();
                }
            } catch (IOException mayBeCancellation) {
                // The size-limit test intentionally cancels a response.
            }
        });
        server.start();
        try {
            URI base = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort() + "/");
            HttpClient client = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .connectTimeout(Duration.ofSeconds(3)).build();

            HttpResponse<Flow.Publisher<List<ByteBuffer>>> response =
                    client.send(get(base),
                            HttpResponse.BodyHandlers.ofPublisher());
            check(response.statusCode() == 200, "HTTP 200 required");

            try (BoundedSubscriber reader =
                    new BoundedSubscriber(256 * 1024, 1024 * 1024)) {
                response.body().subscribe(reader);
                Stats stats = reader.done.orTimeout(10, TimeUnit.SECONDS).join();
                check(stats.peakPending == 1 && stats.batches >= 1,
                        "one demanded batch at a time");
                System.out.println("PASS one-batch backpressure");

                check(stats.bytes == payload.length && stats.sum == expectedSum,
                        "all bytes must be processed");
                System.out.println("PASS full streaming body");

                check(stats.pacedNanos > 0, "worker configured with pacing");
                System.out.println("PASS worker pacing configured");
            }

            HttpResponse<Flow.Publisher<List<ByteBuffer>>> limited =
                    client.send(get(base),
                            HttpResponse.BodyHandlers.ofPublisher());
            try (BoundedSubscriber reader = new BoundedSubscriber(4096, 0)) {
                limited.body().subscribe(reader);
                boolean rejected = false;
                try {
                    reader.done.orTimeout(10, TimeUnit.SECONDS).join();
                } catch (java.util.concurrent.CompletionException expected) {
                    rejected = expected.getCause() instanceof IllegalStateException
                            && expected.getCause().getMessage()
                                    .contains("Body size limit");
                }
                check(rejected, "oversized body must cancel subscription");
                System.out.println("PASS size cap and cancellation");
            }
            System.out.println("ALL BACKPRESSURE TESTS PASSED");
        } finally {
            server.stop(0);
            serverExecutor.shutdownNow();
        }
    }
}
~~~

### Compile and run

Can use **JDK 11** or a newer JDK supporting target 11. Module `jdk.httpserver` provides only the local test server, while HTTP Client belongs to `java.net.http`.

~~~bash
javac --release 11 --add-modules jdk.httpserver -encoding UTF-8 HttpBackpressureDemo.java
java --add-modules jdk.httpserver -cp . HttpBackpressureDemo
~~~

**Expected output when all conditions pass:**

~~~text
PASS one-batch backpressure
PASS full streaming body
PASS worker pacing configured
PASS size cap and cancellation
ALL BACKPRESSURE TESTS PASSED
~~~

Explanation of each check:

1. **One-batch demand:** the subscriber calls `request(1)` initially and requests again from the worker only after processing finishes; `peakPending` records at most one batch in progress. This tests the **single-item demand** mechanism, not batch byte size.
2. **Integrity:** the server emits 128 KiB; the subscriber counts total bytes and sums unsigned byte values. This is a compact data check without retaining the body; in real systems, SHA-256 can verify integrity when a trusted expected digest exists.
3. **Worker pacing:** the formula converting processed bytes to pause duration is exercised, yet the test intentionally **does not assert wall-clock network speed** because scheduling and buffering make timing measurements unstable.
4. **Size cap:** the subscriber has `maxBytes=4096`. When a buffer exceeds the remaining budget, it completes `CompletableFuture` with `IllegalStateException` and calls `cancel`; the test asserts the exact reason. HTTP signals may still arrive briefly after cancel because cancellation is best-effort.

`HttpClient.send(..., ofPublisher())` is used to illustrate that even in the `send` API, the response can return once headers are ready while the body **is not yet consumed**. After receiving the publisher, the app subscribes and awaits `reader.done` at the test boundary. You can use `sendAsync(..., ofPublisher())` to avoid blocking even while receiving headers; **never** call `join()` directly on a real event loop just to make a program "nominally asynchronous".

**Sample limitations:** the demo creates a dedicated executor per subscriber, uses a simple byte sum, small data, and best-effort pacing. This is not a production-ready HTTP gateway with SLAs, retries, circuit breakers, or multi-connection queues. Large systems need shared pools/queues, global concurrency and per-response byte caps, cancellation policies, maximum item length checks, and metrics.

## 7. Error handling, cancellation, and connection lifecycle

### 7.1. `onError` and `onComplete`

- `onComplete()` means the publisher emitted the full body normally; per `Flow`, no more `onNext` arrives after a terminal signal.
- `onError(Throwable)` reports an unrecoverable error on the subscription; the consumer must fail the future and release resources.
- If the application **decides to stop early** due to oversized body, parse error, downstream failure, or user cancellation, proactively complete the application's future/state first and then call `subscription.cancel()`.
- `cancel()` may close the HTTP connection and prevent reuse; it also may not emit a new `onComplete` or `onError`, so never leave the result future hanging waiting for a terminal callback you are no longer guaranteed to receive.

In the demo code, `done.completeExceptionally(failure)` is called **before** `subscription.cancel()` on the self-detected error branch to preserve the size-limit cause, even if cancelling concurrently triggers another error signal. `CompletableFuture` accepts only the first completion, so this ordering keeps diagnostics clear.

### 7.2. HTTP status is not a Flow error

`BodyHandlers.ofPublisher()` can deliver a body for **404 or 500** responses just like 200. `Flow` controls data flow; it does **not** define business success by status code.

Typically you should check:

~~~java
HttpResponse<Flow.Publisher<List<ByteBuffer>>> response =
        client.send(request, HttpResponse.BodyHandlers.ofPublisher());

if (response.statusCode() != 200) {
    // Decide to drain, discard, or cancel body per policy.
}
// If accepted: subscribe exactly once to response.body().
~~~

The snippet above is **illustrative**, not a standalone program. Never abandon a 4xx body without subscribing/cancelling because it can hold resources. You can pick a different `BodyHandler` based on `ResponseInfo.statusCode()` when status is known before processing the body.

### 7.3. Timeouts and unprocessed data

`HttpRequest.Builder.timeout(Duration)` and `CompletableFuture.orTimeout` are **time** limits, not size limits. `orTimeout` only affects the future state; if the application wants to stop the HTTP body, it must handle **cancelling the subscription/closing the stream** along the real I/O path. In particular, `BodyHandlers.ofPublisher()` returns its future/response once headers are ready, so a timeout placed solely on the **header-receiving** future does not automatically bound later body consumption time.

Use a dedicated deadline or watchdog covering the entire body-processing phase when bounded completion time is required; also set byte caps and pending-task limits. If the server sends bytes slowly, body consumption can drag on long after headers arrived.

### 7.4. Memory is not automatically strictly bounded at every layer

The demo subscriber does not store the whole body and processes only one item in its executor. Yet **a single `List<ByteBuffer>` item can be large**; HTTP Client, the OS, TLS, and the server also have their own buffers. The 4 KiB cap is checked **when an item reaches the callback**, so you cannot claim the machine never received more than 4 KiB from the network.

To enforce stricter resource boundaries: check `Content-Length` when present while **not trusting the header alone**, measure actual bytes, cap individual queues/buffers, and enforce timeouts and cancellation rights. If data is too large, fail clearly and handle the resource lifecycle instead of waiting/buffering indefinitely.

## 8. Practical backpressure checklist

| Question | What to check |
| --- | --- |
| What does each `onNext` carry? | Response: `List<ByteBuffer>`, request: `ByteBuffer`. |
| In what unit is demand granted? | `request(n)` grants **n items**, not n bytes. |
| When should more demand be granted? | After the consumer **finishes processing**, not merely after enqueueing. |
| Where does heavy work run? | Dedicated bounded worker/executor; avoid blocking HTTP callbacks. |
| Is the queue bounded? | Bound by item count and, if needed, total bytes. |
| Is there a maximum body size? | Track actually received bytes, not just `Content-Length`. |
| Is there pacing/rate limiting? | Measure bytes/sec or requests/sec separately; do not confuse demand with tokens. |
| Are concurrent requests limited? | Semaphore/dispatcher or pool spanning the body lifecycle. |
| If cancelled, what happens to the result future? | Complete the future explicitly before/alongside cancel; do not wait for unguaranteed terminal callbacks. |
| What if the body is abandoned early? | Drain/cancel/close to release the HTTP exchange and consider connection reuse impact. |
| Does it rely on Java newer than 11? | Check Javadoc `Since`; avoid post-11 APIs if targeting baseline 11. |

### Common mistakes

1. **Treating `request(1)` as one byte or one TCP packet.** In fact, one response item is a `List<ByteBuffer>` of variable size.
2. **Calling `request(Long.MAX_VALUE)` and enqueueing into an unbounded queue.** This can negate backpressure benefits.
3. **Calling `request(1)` right after enqueueing without waiting for processing.** The queue can continue growing unboundedly.
4. **Blocking inside `onNext` callbacks.** Hurts HTTP Client responsiveness and can affect other requests.
5. **Relying solely on `Content-Length` to cap the body.** The header may be absent/wrong or transferred differently; count actual bytes.
6. **Treating `BodyHandlers.buffering(..., bufferSize)` as a rate limiter.** It tunes buffering between subscribers, not a bytes/sec SLA or max total bytes.
7. **Failing to subscribe/read/close/cancel the response body.** Retains HTTP exchange resources and can affect connection reuse.
8. **Waiting for `onComplete` after `cancel`.** `cancel` does not guarantee terminal callbacks.
9. **Using a single `ofPublisher` `Flow.Publisher` to subscribe multiple times.** Javadoc specifies the response publisher supports only one subscription.
10. **Confusing streaming response with request body.** `BodySubscriber` receives `List<ByteBuffer>`, while request `BodyPublisher` emits `ByteBuffer`.
11. **Treating `parkNanos` pacing as an exact bandwidth guarantee.** SLAs require burst policies, monotonic clocks, token buckets, and real measurement.
12. **Calling `readAllBytes()` when processing huge files.** Can pull all data onto the heap, defeating streaming.
13. **Cancelling mid-stream without updating business state.** Futures may hang and partially processed data goes unmarked.
14. **Spinning up an unbounded worker/thread per request.** Pools/task queues exhaust under load; enforce global concurrency limits.

## 9. Self-assessment questions

**1.** With `BodyHandlers.ofPublisher()`, how many bytes does `subscription.request(1)` receive?

**Answer:** Not fixed. It permits at most one `onNext` with one `List<ByteBuffer>`; the byte count inside the list depends on implementation and data segmentation.

**2.** Why should `request(1)` be called **after** the worker finishes a batch?

**Answer:** So the number of in-flight/queued batches stays within a finite demand window, rather than continually pushing data into a potentially unbounded queue.

**3.** Does a request `BodyPublisher` have the same item type as a response `BodySubscriber`?

**Answer:** No. A request publisher is `Flow.Publisher<ByteBuffer>`; a response subscriber implements `Flow.Subscriber<List<ByteBuffer>>`.

**4.** Does `BodyHandlers.ofPublisher()` returning a response mean the body finished downloading?

**Answer:** Not necessarily. The response may return once headers are ready while the body streams via the publisher; the client must subscribe and consume/cancel.

**5.** Does limiting a service to 4 concurrent requests automatically cap total downloads at 100 MiB?

**Answer:** No. Concurrency and byte capacity are independent limits; enforce per-response and global byte caps if required.

**6.** Does issuing `request(1)` and calling `LockSupport.parkNanos` after each batch guarantee the server cannot send faster than that rate?

**Answer:** No. It paces demand/processing in the application, while the server and lower-layer buffers can still send/buffer data ahead of time. It is not a hard network rate limit.

**7.** After the subscriber calls `cancel()`, is `onComplete` guaranteed to arrive?

**Answer:** No. Cancel is best-effort and may produce no terminal callback. The application must proactively complete its future/cleanup per policy.

**8.** Why record the error cause on the future before calling `cancel()` in the branch where the app rejects the body itself?

**Answer:** Cancelling can trigger an asynchronous cancellation/error signal from the source; completing the future first preserves the real business error (e.g., byte limit exceeded) instead of letting another cancellation error overwrite it.

**9.** Is `BodyHandlers.buffering(handler, 8192)` an 8192-byte body cap?

**Answer:** No. The `bufferSize` parameter adjusts how much data is buffered before passing downstream, not total response size. Total byte limits must be enforced separately.

**10.** If the server returns status 404, does `BodyHandlers.ofPublisher()` automatically fail as a business error?

**Answer:** No. It continues handling the body per contract; the application must inspect `statusCode()`, decide whether to consume/discard/cancel the body, and report the corresponding error.

## 10. Official documentation

- [Java SE 11 — `java.util.concurrent.Flow`: Publisher, Subscriber, Subscription, and backpressure](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/Flow.html)
- [Java SE 11 — `Flow.Subscription.request/cancel`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/Flow.Subscription.html)
- [Java SE 11 — `HttpResponse.BodySubscriber`: receiving `List<ByteBuffer>`, request/cancel rules](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscriber.html)
- [Java SE 11 — `HttpResponse.BodyHandlers`: ofPublisher, ofInputStream, ofLines, fromSubscriber, buffering](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html)
- [Java SE 11 — `HttpResponse.BodySubscribers`: buffering and adapters](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html)
- [Java SE 11 — `HttpRequest.BodyPublisher`: publishing bytes for requests](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublisher.html)
- [Java SE 11 — `HttpRequest.BodyPublishers`: fromPublisher and contentLength](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html)
- [JDK 26 — `Flow.Subscription`: cross-reference for API continuity](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Flow.Subscription.html)
