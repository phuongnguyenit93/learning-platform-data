# Java 11+ — Testing and Optimization: Streaming Bodies with Slow Consumers and Mid-Stream Cancellation

## 1. The Problem: A Slow Consumer Does Not Have to Buffer the Entire Body in RAM

An HTTP response can be very large, arrive in many chunks, and be processed slower than the sender produces data. For example: a client downloads a multi-GB file from a server while writing to disk at only a few MB/s, or processes each chunk before forwarding it downstream. If the receiver buffers the entire response into a `byte[]` or `String` before processing, memory usage can spike sharply and the application loses the ability to cancel early once it has enough data.

Since **Java 11**, the **`java.net.http`** module provides a modern HTTP client with **`HttpClient`**, **`HttpResponse.BodyHandlers.ofPublisher()`**, **`HttpResponse.BodyHandlers.ofInputStream()`**, and adapters built on **`java.util.concurrent.Flow`**. These are public APIs still maintained in modern JDKs. There is no need to fall back to `HttpURLConnection` or pull in an external reactive library just to demonstrate backpressure and mid-stream cancellation.

A well-designed client must address all of these at once:

1. **Streaming:** receive body parts incrementally without buffering everything in memory.
2. **Backpressure:** when the consumer is slow, it must regulate how many units of data it wants next, rather than building an unbounded queue.
3. **Cancellation:** when the user cancels, times out, or has received enough data, stop requesting more items and release associated resources.
4. **Correctness:** distinguish response headers being available from the body being fully consumed; verify HTTP status, byte counts, read errors, and terminal signals.
5. **Reproducible testing:** run a local server returning a long chunked response, have a subscriber consume slowly, and cancel before reading to completion.
6. **Compatibility:** use only methods available in Java 11; do not rely on APIs added in newer JDKs.

**Scope of this lesson:** the focus is **receiving a streaming HTTP response body** on the Java HTTP client side. For **request body uploads**, `HttpRequest.BodyPublisher` also uses Flow, but its lifecycle differs; do not copy response cancellation logic directly into uploads without checking its specification.

## 2. Why Does `sendAsync()` Complete While the Body Is Still Arriving?

With `BodyHandlers.ofString()` or `ofByteArray()`, the response normally becomes ready only after the entire body has been accumulated into the result value. With a **streaming handler**, however, `HttpResponse` can return as soon as **headers have been read**, while many body bytes have not yet arrived.

Example:

```java
HttpResponse<Flow.Publisher<List<ByteBuffer>>> response =
    client.sendAsync(request, HttpResponse.BodyHandlers.ofPublisher())
          .get(5, TimeUnit.SECONDS);
```

This is a **snippet** requiring `client`, `request`, and imports as shown in the full program in Section 9. When `get()` returns `HttpResponse`:

- You can inspect `response.statusCode()` and `response.headers()`.
- `response.body()` returns a **`Flow.Publisher<List<ByteBuffer>>`**, the source to **subscribe to and read the body**.
- The body **has not necessarily finished arriving**; in publisher mode, body data is delivered to the consumer only when there is a subscription and valid demand.
- Completion of `CompletableFuture<HttpResponse<...>>` is **not** proof that the consumer finished writing the file, finished parsing, or received `onComplete()`.
- If you decide not to read further, never abandon the body publisher; you must **subscribe and cancel** or use a handler with explicit resource termination.

**Two distinct phases:**

```text
HttpClient.sendAsync(request, BodyHandlers.ofPublisher())
                 |
                 | receive response headers
                 v
       CompletableFuture<HttpResponse<Publisher>>
                 |
           status / headers
                 |
           response.body()
                 |
             subscribe()
                 |
            onSubscribe(s)
                 |
             request(n)
                 |
           onNext(batch) ...
                 |
         +-------+---------+
         |                 |
      onComplete         cancel()
    or onError        best-effort stop
         |                 |
    body terminal     app records cancellation;
                       terminal callback not guaranteed
```

Do not write `sendAsync(...ofPublisher()).thenRun(() -> markDownloadCompleted())` and treat the download as complete: that step may indicate only that **headers are ready**. Track body-processing signals in the **subscriber**, sum batch sizes, validate content if needed, and distinguish **completed, cancelled, and failed**.

## 3. Which Java 11 APIs Suit a Slow Consumer?

| API | Return Type | Meaning | Things to Remember |
| --- | --- | --- | --- |
| `BodyHandlers.ofPublisher()` | `Publisher<List<ByteBuffer>>` | Lets subscriber control demand and cancellation. | Publisher **may be subscribed to only once**. |
| `BodyHandlers.ofInputStream()` | `InputStream` | Reads body in blocks via `read(...)`. | **Read to EOF or call `close()`** if stopping early. |
| `BodyHandlers.ofLines()` | `Stream<String>` | Reads body as text lines. | Exhaust or call **`BaseStream.close()`**. |
| `BodyHandlers.fromSubscriber(...)` | `Void` or result via finisher | Uses an application-provided `Flow.Subscriber<List<ByteBuffer>>`. | Response-future/finisher lifecycle differs from `ofPublisher()`; handle terminals properly. |
| `BodyHandlers.fromLineSubscriber(...)` | Subscriber receiving `String` per line. | Suitable for line protocols/NDJSON per line-splitting rules. | Text lines do not map 1:1 to byte chunks; charset/boundaries must be sound. |
| `BodyHandlers.ofFile(path)` | `Path` | Writes the full body to a file. | Does not return response until body is written per handler. |
| `BodyHandlers.ofByteArray()` | `byte[]` | Collects full body in memory. | Unsuitable for unbounded files. |
| `BodyHandlers.ofString()` | `String` | Collects/decodes full body in memory. | Not a streaming consumer with app-controlled demand. |
| `BodyHandlers.ofByteArrayConsumer(...)` | `Void` | Callback receiving byte arrays as they arrive. | Java 11 Javadoc notes it is **not flow-controlled**; consumer must keep up. |

This lesson picks **`ofPublisher()`** because it clearly illustrates both **`request(n)`** and **`cancel()`**. For simple file writes, `ofFile(path)` can require less code and be safer; for blocking block-by-block reads, `ofInputStream()` is easier to read. **Pick the API for the requirement** rather than forcing every HTTP request into a reactive subscriber.

### Exact Type of a Body Item

It is neither `Flow.Publisher<ByteBuffer>` nor `Publisher<byte[]>`:

```java
Flow.Publisher<List<ByteBuffer>>
```

On each `onNext(...)` call, the consumer receives **a `List<ByteBuffer>`**. One list may contain one or multiple buffers, and each buffer may contain multiple bytes. Consequently:

- `request(1)` requests at most **one next `onNext` invocation**, not **one byte**.
- The data size inside an `onNext` call is **not fixed**, not always 8 KiB, and does not map 1:1 with HTTP chunks, TCP packets, or server writes.
- To count bytes, iterate over **every `ByteBuffer` in the list**, summing `buffer.remaining()` or consuming bytes properly.
- Do not retain `ByteBuffer` references for later processing without understanding ownership/lifetime. If processing asynchronously, copy data into a **managed** bounded buffer or process immediately before requesting the next item.
- `ByteBuffer.remaining()` is the byte count from `position` to `limit`, not `capacity()`. Using `capacity()` yields incorrect byte counts.

## 4. `Flow.Subscription` and Backpressure Mechanics

Java 11 includes the standard **`java.util.concurrent.Flow`** API with:

- `Flow.Publisher<T>`: item source.
- `Flow.Subscriber<T>`: consumer.
- `Flow.Subscription`: link between the two, exposing **`request(n)`** and **`cancel()`**.
- `Flow.Processor<T,R>`: both consumes and publishes, used when chaining demand-managed stages.

**Typical lifecycle:**

```text
subscribe(subscriber)
       |
       v
onSubscribe(subscription)
       |
       +-- request(1)  ------> allows 1 onNext
                                |
                                v
                          onNext(batch)
                                |
                       batch processed
                                |
                                v
                          request(1)
                                |
                               ...
                                |
                         onComplete()  /  onError(error)
```

`request(n)` **adds to unsatisfied demand**. If `n <= 0`, the Flow spec signals `onError(IllegalArgumentException)`. `request(Long.MAX_VALUE)` effectively acts as unbounded demand; that is the wrong choice when the application must throttle backpressure according to available capacity.

With a slow consumer, a basic strategy is **requesting the next item only after finishing the previous one**. The test simulates a slow processing stage using **`ScheduledExecutorService`**: it **waits 20 ms before issuing the next demand**, without calling `Thread.sleep()` inside the HTTP client callback.

### Backpressure Does Not Mean "The Server Immediately Stops Sending"

`Flow.Subscription.request(1)` controls delivery from the publisher to **this subscriber**. Other layers may still buffer:

- The HTTP client has internal buffers.
- OS TCP receive/send buffers.
- Proxies, HTTP/2 flow-control windows, and the HTTP server may buffer.
- The server may have already written bytes to the socket before the subscriber slowed down.
- Intermediate systems or adapters may translate demand into a different flow-control mechanism.

Therefore **do not conclude that `request(1)` forces the server to send at most 8 KiB or limits RAM to one batch across every layer**. Backpressure throttles intake at the API boundary, yet you still need **limits on queues, concurrency, bytes, and resources** to protect the whole pipeline.

## 5. Why Not Call `Thread.sleep(...)` Inside `onNext()`?

`onNext` may run on a thread managed by the HTTP client/provider. If the callback **blocks for long**—such as heavy JSON parsing, slow DB writes, another network call, or `Thread.sleep(1000)`—you risk:

- Holding critical HTTP client/provider threads too long.
- Starving other subscriptions.
- Increasing memory/queue pressure in other layers.
- Risking deadlocks if the callback waits on a future that depends on the same thread.
- Degrading latency and connection reuse.

**Better approach:** keep the callback lightweight (schema checks, byte counting, handing off into a bounded pipeline), and issue new demand only when downstream has capacity. In the demo, a **separate scheduler** calls `subscription.request(1)` after 20 ms to simulate a slow consumer **without blocking the callback for 20 ms**.

**This does not mean** real data processing only needs a timer: when writing a file, wait until the write completes before requesting more; when writing to a DB, use downstream completion signals and bound concurrent tasks. The timer is purely a fixture for testing backpressure semantics.

### Avoid Unbounded Queues When Offloading to an Executor

Dangerous pattern:

```java
@Override
public void onNext(List<ByteBuffer> batch) {
    unboundedExecutor.submit(() -> process(batch));
    subscription.request(Long.MAX_VALUE);
}
```

This is **broken illustrative code, not standalone**: `unboundedExecutor` and `process` are undefined. It demonstrates a design flaw: downstream creates unbounded tasks, the publisher is granted unbounded demand, and the `ByteBuffer` instances may not be safe to hold later without copying/lifecycle control.

A sounder design:

1. Use a **bounded queue** or semaphore permits.
2. Ensure data ownership (copy when needed or process inside the callback).
3. Call `request(1)` only when a processing slot is ready.
4. Set a deadline and total byte limit so a stalled downstream does not hold the connection open forever.
5. On downstream error, **cancel the subscription** and report failure via a dedicated application state/future.

## 6. Mid-Stream Cancellation with `Flow.Subscription.cancel()`

With `BodyHandlers.ofPublisher()`, once the subscriber receives `Flow.Subscription` in `onSubscribe`, it can call:

```java
subscription.cancel();
```

Per Java 11 `Flow.Subscription`, **`cancel()` is best-effort**:

- It asks the publisher to eventually stop delivering items.
- Additional signals/messages may still arrive due to races or in-flight data.
- **There is no guarantee** that the subscriber will receive `onComplete()` or `onError()` after cancelling.
- There is no guarantee that the server stops writing immediately or that zero extra bytes cross the network.
- Depending on HTTP/1.1, HTTP/2, and the implementation, cancellation may **close the connection, reset the stream, or prevent connection reuse**. Never assume cancelling a stream always closes the entire underlying connection or always keeps it reusable.

**Crucial point:** after `cancel()`, the application must have **its own completion/state-transition mechanism** (such as `CompletableFuture<Result>` or atomic lifecycle state), because waiting for `onComplete()` after cancellation can hang forever.

### Cancellation Is Not the Same as Receiving the Full Body

| Termination | What Happened? | How to Record It |
| --- | --- | --- |
| **`onComplete()`** | Publisher reports all data for this subscription was delivered normally. | May mark **body fully consumed** if app processed all bytes and validated everything. |
| **`onError(error)`** | Publisher reports an unrecoverable error. | Mark **failed**, propagate cause, clean up. |
| **`cancel()`** | Subscriber no longer wants more data. | Immediately mark **cancelled/partial** in application state per your logic. |
| **Response headers available** | HTTP status/headers have been read. | **Do not** mark body completed. |
| **`sendAsync future.cancel(true)`** | Requests cancelling the `CompletableFuture`/request per runtime contract. | Not a sole substitute for `Flow.Subscription.cancel()` once the publisher has been delivered. |

**When cancelling a download** that writes to a temp file, decide explicitly: delete the incomplete file, mark it partial/resumable if the protocol supports it, or save a verified checksum/offset. Never rename a partial file to the final target merely because the `sendAsync` future succeeded or `cancel()` did not throw.

### Cancellation in HTTP/1.1 vs. HTTP/2

- **HTTP/1.1:** one response streams over one connection; cancelling before EOF can prevent the connection from being reused.
- **HTTP/2:** the protocol multiplexes multiple streams over one connection; an implementation may cancel a stream without closing the connection, yet **the Java API gives no guarantee that every connection will remain reusable**.
- **Flow cancellation:** is an API-level signal, whereas TCP/HTTP execute asynchronously. Never write tests asserting "the server sent exactly N bytes before cancellation".

If your application builds an HTTP client for many requests, do not build cache/connection-health logic assuming `cancel()` means "the connection is clean". Track actual metrics and close/release resources appropriately.

## 7. Essential Semantics of `ofPublisher()`

### 7.1. A Response's Publisher Accepts Only One Subscription

The `HttpResponse.BodySubscribers.ofPublisher()` Javadoc states that **the publisher supports only one real subscriber**:

- The first valid subscription receives the response bytes.
- A second subscription is rejected; the second subscriber receives an empty subscription in `onSubscribe` and then `onError(IllegalStateException)`.
- Never write `response.body().subscribe(a)` followed by `subscribe(b)` to simultaneously save a file and parse JSON. **It is not a multicast publisher**.

To fan out data to multiple consumers, build a **tee/fan-out processor** with bounded buffering, backpressure across all downstream consumers, and `ByteBuffer` ownership management—or write to a file once and let consumers read it. Any slow consumer can stall the pipeline; drop/buffer/wait policies must be explicit.

### 7.2. Each Subscription Needs Only One Terminal Path

`Flow.Subscriber` methods are invoked sequentially for a subscription. Once `onComplete` or `onError` has occurred, never design logic expecting a second terminal callback. With `cancel`, **never wait** for any terminal callback before starting cleanup.

Distinguish:

- **Normal success:** body fully processed and `onComplete()`.
- **Error:** `onError()` or request failure before a publisher is produced.
- **Cancellation:** application cancels and completes state as `cancelled`.
- **Timeout:** downstream takes too long; application must **cancel**, not just fail a timeout future.
- **Shutdown:** app/server stopping; clean up active work and report incomplete tasks if needed.

### 7.3. `Flow.Subscription.request(n)` Counts Items, Not Bytes

In this API, **each item is a `List<ByteBuffer>`**. Requesting one item may deliver an `onNext` containing multiple buffers. Thus each batch can overshoot a byte threshold. If the rule is "cancel when >= 64 KiB", the final bytes received may **exceed 64 KiB**; do not assert equality to 64 KiB.

In the demo, the right test assertions are:

```text
cancel-bytes-positive=true
cancel-bytes-less-than-total=true
```

Do not assert `cancel-bytes==65536` or `cancel-batches==8`: those numbers depend on HTTP client buffering, server scheduling, and the OS.

## 8. Designing a Network-Independent Test

To genuinely verify **streaming bodies, slow consumers, and mid-stream cancellation**, we build:

- **Local HTTP server** via `com.sun.net.httpserver.HttpServer` (from JDK 11's `jdk.httpserver` module). This is a **test server**, not a production server recommendation.
- **`/full` endpoint** sending **512 KiB**, written in `8192`-byte blocks with `flush` to simulate streaming.
- **`/cancel` endpoint** targeting **8 MiB**, large enough for the consumer to cancel early.
- Server bound to **`127.0.0.1`** on an OS-assigned port, avoiding Internet dependencies or hardcoded occupied ports.
- Client intentionally configured for **HTTP/1.1** to keep network test behavior straightforward; this is not a limitation of `ofPublisher`.
- `SlowSubscriber` calls `request(1)` initially; after each `onNext`, a scheduler waits **20 ms** before requesting the next item.
- Full mode runs until `onComplete`; cancel mode cancels once at least **64 KiB** have been observed.
- The program avoids printing timestamps, ports, exact network chunk counts, or exact byte counts at cancellation, because those values are non-deterministic.

Verification expectations:

| Scenario | When Is It Right? | Why |
| --- | --- | --- |
| Full response | HTTP `200`, `524288` bytes, `onComplete` called, not cancelled beforehand. | Entire body read. |
| Slow consumer | `onNext` receives at least one batch and demand is issued one batch at a time via timer. | Exercises backpressure control flow. |
| Mid-stream cancel | HTTP `200`, bytes received > 0 and less than **8 MiB**, `cancelled=true` set. | Partial read followed by active cancel without waiting for terminal callback. |
| Cleanup | Server, thread pool, and scheduler shut down in `finally`. | Test leaves no background services or threads behind. |
| Chunk-count agnostic | Does not assert exact `onNext` call count. | Chunk boundaries are an implementation detail. |

**This experiment does not prove absolute end-to-end backpressure down to the socket/server:** it verifies the `Flow` protocol and consumer resources, while TCP windows and HTTP client buffering behave according to implementation.

## 9. Complete, Compiled, and Verified Java 11 Program: `HttpSlowCancelDemo.java`

### 9.1. Source Code

Save exact file **`HttpSlowCancelDemo.java`**:

```java
import com.sun.net.httpserver.HttpExchange;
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
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

public final class HttpSlowCancelDemo {
    private static final int BLOCK = 8192;
    private static final int FULL_BYTES = 512 * 1024;
    private static final int CANCEL_BYTES = 8 * 1024 * 1024;

    private static void serve(HttpExchange exchange, int total) throws IOException {
        exchange.getResponseHeaders().set(
                "Content-Type", "application/octet-stream");
        exchange.sendResponseHeaders(200, 0);
        byte[] block = new byte[BLOCK];
        Arrays.fill(block, (byte) 7);
        try (OutputStream stream = exchange.getResponseBody()) {
            for (int sent = 0; sent < total; sent += BLOCK) {
                int n = Math.min(BLOCK, total - sent);
                stream.write(block, 0, n);
                stream.flush();
                try {
                    Thread.sleep(2);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    break;
                }
            }
        } catch (IOException connectionClosedByClient) {
            // HTTP/1.1 cancellation may close the TCP connection.
        } finally {
            exchange.close();
        }
    }

    static final class Result {
        final long bytes;
        final int batches;
        final boolean cancelled;
        final boolean completed;

        Result(long bytes, int batches, boolean cancelled, boolean completed) {
            this.bytes = bytes;
            this.batches = batches;
            this.cancelled = cancelled;
            this.completed = completed;
        }
    }

    static final class SlowSubscriber implements Flow.Subscriber<List<ByteBuffer>> {
        private final ScheduledExecutorService scheduler;
        private final long cancelAt;
        private final CompletableFuture<Result> done = new CompletableFuture<>();
        private final AtomicLong bytes = new AtomicLong();
        private final AtomicInteger batches = new AtomicInteger();
        private volatile Flow.Subscription subscription;
        private volatile boolean cancelled;

        SlowSubscriber(ScheduledExecutorService scheduler, long cancelAt) {
            this.scheduler = scheduler;
            this.cancelAt = cancelAt;
        }

        @Override
        public void onSubscribe(Flow.Subscription s) {
            subscription = s;
            s.request(1);
        }

        @Override
        public void onNext(List<ByteBuffer> buffers) {
            long amount = 0;
            for (ByteBuffer buffer : buffers) {
                amount += buffer.remaining();
            }
            long total = bytes.addAndGet(amount);
            int count = batches.incrementAndGet();

            if (cancelAt > 0 && total >= cancelAt) {
                cancelled = true;
                subscription.cancel();
                done.complete(new Result(total, count, true, false));
            } else {
                scheduler.schedule(() -> {
                    if (!cancelled) {
                        subscription.request(1);
                    }
                }, 20, TimeUnit.MILLISECONDS);
            }
        }

        @Override
        public void onError(Throwable error) {
            done.completeExceptionally(error);
        }

        @Override
        public void onComplete() {
            done.complete(new Result(
                    bytes.get(), batches.get(), false, true));
        }

        void cancel() {
            Flow.Subscription s = subscription;
            if (s != null) {
                cancelled = true;
                s.cancel();
            }
        }

        Result await() throws Exception {
            return done.get(15, TimeUnit.SECONDS);
        }
    }

    static HttpResponse<Flow.Publisher<List<ByteBuffer>>> open(
            HttpClient client, URI uri) throws Exception {
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(20)).GET().build();
        return client.sendAsync(
                request, HttpResponse.BodyHandlers.ofPublisher())
                .get(5, TimeUnit.SECONDS);
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/full", x -> serve(x, FULL_BYTES));
        server.createContext("/cancel", x -> serve(x, CANCEL_BYTES));
        var serverPool = Executors.newCachedThreadPool();
        ScheduledExecutorService scheduler =
                Executors.newSingleThreadScheduledExecutor();
        server.setExecutor(serverPool);
        server.start();

        SlowSubscriber full = null;
        SlowSubscriber partial = null;
        try {
            HttpClient client = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .connectTimeout(Duration.ofSeconds(3))
                    .build();
            URI base = URI.create("http://127.0.0.1:" +
                    server.getAddress().getPort());

            HttpResponse<Flow.Publisher<List<ByteBuffer>>> r1 =
                    open(client, base.resolve("/full"));
            full = new SlowSubscriber(scheduler, 0);
            r1.body().subscribe(full);
            Result first = full.await();
            System.out.println("full-status=" + r1.statusCode());
            System.out.println("full-completed=" + first.completed);
            System.out.println("full-bytes=" + first.bytes);
            System.out.println("full-batches-positive=" + (first.batches > 0));
            System.out.println("full-cancelled=" + first.cancelled);

            HttpResponse<Flow.Publisher<List<ByteBuffer>>> r2 =
                    open(client, base.resolve("/cancel"));
            partial = new SlowSubscriber(scheduler, 64 * 1024);
            r2.body().subscribe(partial);
            Result second = partial.await();
            System.out.println("cancel-status=" + r2.statusCode());
            System.out.println("cancelled-midstream=" + second.cancelled);
            System.out.println("cancel-bytes-positive=" + (second.bytes > 0));
            System.out.println("cancel-bytes-less-than-total=" +
                    (second.bytes < CANCEL_BYTES));
            System.out.println("cancel-had-batches=" + (second.batches > 0));
        } finally {
            if (full != null) full.cancel();
            if (partial != null) partial.cancel();
            server.stop(0);
            serverPool.shutdownNow();
            scheduler.shutdownNow();
        }
    }
}
```

**Intentional details in the test:**

- `Thread.sleep(2)` is used **only in the server fixture**, never in the subscriber callback. It keeps the response open long enough for the cancellation test.
- `scheduler.schedule(...)` issues new demand after 20 ms without sleeping on the callback thread.
- `full` uses `cancelAt=0` to read to completion; `partial` uses `cancelAt=64*1024` to cancel proactively once the threshold is reached.
- `done.complete(...)` on cancel completes the **application's future**, not a signal promised by the HTTP publisher after cancellation.
- `Result` records the final state **at the moment the test condition is met**, preventing `finally` cleanup from altering historical status.
- `AtomicLong/AtomicInteger` serve as concurrency/snapshot safeguards; Flow guarantees sequential callbacks per subscriber, yet the callback thread may differ from the application thread.
- The server catches `IOException` to tolerate the client closing the connection upon cancellation. In production, ignore only errors clearly classified as expected client disconnects, while logging and handling other server/disk errors.

### 9.2. Compiling and Running on Java 11

```bash
javac -encoding UTF-8 --release 11 --add-modules jdk.httpserver HttpSlowCancelDemo.java
java --add-modules jdk.httpserver HttpSlowCancelDemo
```

`HttpServer` is a **JDK-specific test utility** in module `jdk.httpserver`, so the command declares the module explicitly. The client API `java.net.http` lives in module `java.net.http`, present in Java 11. `var` is local-variable type inference available before Java 11, so the source compiles cleanly with `--release 11`.

**Verified exact stdout from running the complete program:**

```text
full-status=200
full-completed=true
full-bytes=524288
full-batches-positive=true
full-cancelled=false
cancel-status=200
cancelled-midstream=true
cancel-bytes-positive=true
cancel-bytes-less-than-total=true
cancel-had-batches=true
```

These lines intentionally **omit** exact bytes received before cancellation or exact `onNext` counts, because those values depend on runtime, chunking, and network scheduling; only logical invariants are checked.

### 9.3. Step-by-Step Result Breakdown

**Full response (`/full`):**

1. Client sends GET to the loopback HTTP server. `statusCode() == 200` verifies a valid fixture response.
2. `BodyHandlers.ofPublisher()` returns the body publisher once headers arrive.
3. Client subscribes **once**, and the subscriber calls `request(1)`.
4. After each `onNext(List<ByteBuffer>)`, the subscriber sums `remaining()` across buffers and the scheduler grants one more item of demand after 20 ms.
5. When the publisher finishes, `onComplete()` calls `done.complete(Result)`.
6. `full-bytes=524288` equals the exact `512*1024` bytes sent by the server; `full-completed=true` and `full-cancelled=false` confirm the normal completion path.
7. `full-batches-positive=true` confirms at least one `onNext`, without **assuming 64 batches just because the server wrote 64 blocks of 8192 bytes**.

**Partial response (`/cancel`):**

1. Server starts sending a body targeting `8*1024*1024` bytes.
2. Subscriber again calls `request(1)` at a time, with a 20 ms pause between demands.
3. Once observed bytes reach **at least 64 KiB**, the subscriber calls `subscription.cancel()`.
4. The application immediately completes the `done` future as `cancelled`; **it does not wait for `onComplete`/`onError`**, since those callbacks may never arrive after cancel.
5. `cancel-bytes-positive=true` proves part of the body arrived.
6. `cancel-bytes-less-than-total=true` confirms the app did not consume all 8 MiB.
7. `cancel-had-batches=true` confirms data callbacks occurred prior to cancellation.
8. The test **does not claim the server stopped sending at exactly 64 KiB**; `Flow.cancel` provides no such guarantee.

### 9.4. Compatibility and Test Limitations

The program uses **Java 11 APIs** and compiles with `javac --release 11`. When run on a newer JDK, understand that this tests **Java-11-compatible bytecode on the current runtime**, not proof of running on a specific JDK 11 runtime unless that exact runtime is selected.

The test fixture uses HTTP/1.1 and loopback. When moving to HTTP/2, production servers, TLS, proxies, or Internet latency, Flow rules still hold, yet **chunk sizes, buffering, cancellation timing, connection reuse, and TCP errors** may differ. Never use a local loopback result to guarantee network behavior across all environments.

## 10. A Simpler Alternative: `ofInputStream()` and `close()`

If the task only needs sequential buffered reads and does not require a custom `Flow.Subscriber`, Java 11 offers:

```java
HttpResponse<InputStream> response =
        client.send(request, HttpResponse.BodyHandlers.ofInputStream());

if (response.statusCode() != 200) {
    try (InputStream errorStream = response.body()) {
        // Read/extract bounded error details or close immediately.
    }
    throw new IOException("HTTP " + response.statusCode());
}

try (InputStream body = response.body()) {
    byte[] buffer = new byte[8192];
    long total = 0;
    int n;
    while ((n = body.read(buffer)) != -1) {
        total += n;
        // Process/forward buffer[0..n) before reading more.
        if (total >= 64 * 1024) {
            break; // Example: proactively stop reading.
        }
    }
} // close() before EOF signals stop/resource release.
```

This **snippet** must be placed inside a method with `HttpClient client`, `HttpRequest request`, and `java.io.InputStream`/`IOException` imports. `try-with-resources` matters even more than `break`:

- `BodyHandlers.ofInputStream()` returns a stream whose headers may be ready before the body finishes arriving.
- Reading until **EOF** allows the implementation an opportunity to reuse the connection.
- When **not reading to completion**, call `InputStream.close()` to release resources. The Java 11 Javadoc notes that early closing **may cause the underlying HTTP connection to be closed**.
- **Never** leave the stream unread and unclosed; it can hold resources/connections and exhaust the connection pool.
- For large bodies, never call `readAllBytes()` and claim you are doing bounded streaming; that method allocates an array holding the entire body.
- When a full reactive pipeline is unnecessary, the stream approach requires less code, but **`read()` is a blocking operation**; run it on a suitable worker thread, not on a UI/event-loop thread.

**Distinction from `Flow.cancel()`:** `InputStream.close()` is the resource-termination path for streaming `InputStream`, whereas `Flow.Subscription.cancel()` is the subscriber path. Do not substitute `CompletableFuture.cancel()` once the body has already been handed over.

## 11. Handling HTTP Error Statuses and Discarding Unwanted Bodies

Standard `BodyHandlers` like `ofPublisher()` **do not automatically reject HTTP 404/500**. An HTTP 503 response still has a body (potentially huge). Therefore:

- Check `statusCode()` before assuming the payload is business data.
- If the error body is not needed, **subscribe and cancel** (for `ofPublisher`) or **close the stream** (for `ofInputStream`); do not leave the response body dangling.
- If the error payload is needed, read it **with byte/time limits** so a multi-GB error response cannot OOM the app.
- For advanced cases, write a custom `BodyHandler` inspecting `ResponseInfo` to pick an appropriate subscriber based on status/headers, such as `discarding()` when the body is unwanted.
- Do not lump every HTTP 4xx/5xx into transport errors: status codes are HTTP application-level outcomes; transport `IOException` or `onError` are a separate failure path.

Example **snippet** of a custom `BodyHandler`:

```java
HttpResponse.BodyHandler<Void> handler = info ->
        HttpResponse.BodySubscribers.discarding();
```

This handler **always discards the body**, without checking status; in real code, `info.statusCode()` can select both the subscriber and downstream type. Keep generic types and streaming/cancellation trade-offs in mind: discarding to EOF differs from early cancellation; draining to EOF may allow connection reuse, at the cost of network time and bandwidth.

## 12. Timeouts and Cancellation at Every Layer

Distinguish four kinds of deadlines:

| Limit | Applies To | When Exceeded |
| --- | --- | --- |
| **`connectTimeout`** on `HttpClient.Builder` | Establishing the connection. | Does not replace an end-to-end deadline for body processing. |
| **`HttpRequest.Builder.timeout(Duration)`** | HTTP request timeout per client contract. | Cannot serve as the sole guard for a **downstream consumer** once the body is handed off as a streaming publisher. |
| **`CompletableFuture.get(timeout, unit)`** | How long the caller waits on a future. | Throws `TimeoutException`, yet **does not automatically cancel underlying HTTP/body work**. |
| **Application body processing deadline** | Time from headers to fully consumed or cancelled. | Must explicitly **cancel `Flow.Subscription`** or close `InputStream` on expiry. |

In the example, `open(...)` uses `get(5,SECONDS)` to bound waiting for response headers, while `SlowSubscriber.await()` uses `get(15,SECONDS)` for the body. **These are test limits**, not recommendations to hardcode 5/15 seconds everywhere.

**Standard handling path if a slow body exceeds the deadline:**

```text
Deadline exceeded
       |
       +-- mark request outcome TIMEOUT
       |
       +-- cancel Flow.Subscription
       |   (or close InputStream)
       |
       +-- stop downstream jobs / release permits / temp files
       |
       +-- publish result once with timeout cause
       |
       +-- observe metrics; do not await onComplete after cancel
```

If `done.get(...)` throws `TimeoutException`, **ensure cleanup in `catch/finally`**. In the demo program, `finally` calls `cancel()` on any created subscribers, then stops the server and scheduler. Production code must also handle **timeout before `onSubscribe` arrives**: track cancellation state and cancel the subscription immediately upon arrival, or cancel the HTTP request future while still awaiting headers.

**Do not equate `CompletableFuture.orTimeout(...)` with transport cancellation.** It fails the future on timeout, yet does not guarantee the body publisher stops and releases every resource. Maintain an explicit cancel/close path for open resources.

## 13. Exceptions, Races, and Exactly-Once Completion

Races worth testing:

1. Cancelling right after `onSubscribe` but before the first `onNext`.
2. Cancelling **while `onNext` is being delivered**.
3. Cancelling right around `onComplete`.
4. Downstream error occurring while a `request(1)` is already scheduled.
5. Server closing the socket mid-stream.
6. Consumer exceeding the deadline while a delayed callback from an earlier request arrives.
7. Application shutting down while the subscriber awaits the next chunk.
8. Two callers requesting cancellation simultaneously (user + timeout).

A clean state machine:

```text
NEW -> HEADERS_RECEIVED -> SUBSCRIBED -> RECEIVING
                                          |
                        +-----------------+----------------+
                        |                 |                |
                    COMPLETED          FAILED           CANCELLED
                  (onComplete)        (onError)     (app action / timeout)
```

**Never overwrite `CANCELLED` with `COMPLETED` just because a late signal arrived**. In serious systems, use a state machine with atomic compare-and-set or `CompletableFuture.complete` so only one outcome wins. `CompletableFuture.complete` succeeds only on the first call; this is very useful, though it does not replace releasing network resources.

### An Anti-Pattern Case

```java
subscription.cancel();
done.get(); // Can block forever if completed only in onComplete/onError.
```

This is a **broken snippet**, not a recommendation. `Flow.Subscription` does not guarantee emitting a terminal callback after cancellation. Either complete `done` yourself upon cancelling or track a dedicated cancellation future.

### Do Not Let Exceptions Escape Directly from `onNext`

`Flow.Subscriber.onNext` declares no checked exceptions. If parsing/decoding/writing fails, catch errors internally, report failure via the future, and cancel the subscription:

```java
try {
    processBatch(buffers);
} catch (Exception error) {
    subscription.cancel();
    done.completeExceptionally(error);
}
```

This is an **illustrative snippet** requiring `processBatch`/`buffers`/`subscription`/`done`; not a standalone program. Avoid partially processing a batch and requesting more before updating state. If writing to I/O or a DB, decide rollback/partial cleanup according to business goals.

## 14. Resource Control: Bytes, Queues, Concurrency, Memory

Backpressure helps, yet does not replace resource limits.

| Risk | Control |
| --- | --- |
| **Unknown body size** | Set a max total bytes budget accepted by the app; cancel if exceeded. |
| **Overly slow consumer** | Enforce separate deadlines and idle timeouts; do not hold connections forever. |
| **Too many concurrent downloads** | Use semaphores or bounded concurrency; avoid opening thousands of unconsumed streams. |
| **Unbounded downstream queue** | Use a bounded queue and request only when capacity exists. |
| **Huge single `onNext`** | Check total `remaining()` before allocating/copying; never assume batches are always 8 KiB. |
| **Multiple `ByteBuffer`s in one list** | Iterate the entire list; never drop buffers after the first element. |
| **Byte count overflow** | Use `long` and check for overflow on untrusted inputs. |
| **Temp file on cancel** | Mark partial, close/delete, or resume per verified protocol. |
| **HTTP connection not reused** | Monitor metrics and protocol behavior; cancellation may close the connection. |
| **HTTP 503 with large body** | Bound error body bytes and terminate the subscription cleanly. |
| **Compressed/decompressed files** | Bound both compressed bytes and expanded content; prevent decompression bombs. |
| **Checksum or `Content-Length` mismatch** | Verify byte count, checksum, and protocol **at EOF**; a cancelled body is not a valid complete payload. |

### Byte Budgets Must Count What the Application Actually Receives

If application policy limits payloads to 100 MiB **after decompression**, checking `Content-Length <= 100MiB` is insufficient. The server may use chunked transfer encoding (no `Content-Length`) or compress the response. Check size **while processing**, stop when the cap is exceeded, and keep track of bytes/records processed for actionable logging.

When accumulating `total += amount` on potentially huge inputs, check for arithmetic overflow or compare against remaining budget. The demo uses small fixed constants to focus on streaming/cancellation; production code needs explicit byte caps.

## 15. Prefer Simpler Response Handlers When Appropriate

Practical implementation choices:

**Writing a full file:** use `BodyHandlers.ofFile(path)` if per-chunk transforms are unneeded; prepare a safe path and write to a temp file before renaming upon completion. If you need early abort based on content or unexpected bytes, use `ofPublisher`/`ofInputStream` with a byte budget.

**Reading text line by line:** use `BodyHandlers.ofLines()` or `fromLineSubscriber(...)`. With NDJSON, account for charset, a final line lacking a newline, newline boundaries across bytes, and overly long lines. A single line can hold abnormally huge data, so enforce a line limit.

**Binary processing or custom pipelines:** use `ofPublisher()` with `Flow.Subscriber<List<ByteBuffer>>`; remember each batch is a list and only one subscription is allowed. When writing to a DB, consider a bounded queue and request-on-completion.

**Blocking parser required:** use `ofInputStream()` on a suitable worker thread. `try-with-resources` ensures closure if the parser throws or finishes early.

**Small, strictly bounded data:** `ofByteArray` or `ofString` can be simpler and better, yet **never use them for unbounded bodies**.

No single API fits every scenario. Measure bytes/second, peak resident memory, open connections, queue depth, tail latency, and cancellation effectiveness on your actual runtime and HTTP protocol.

## 16. Common False Assumptions

| False Assumption | Accurate Understanding |
| --- | --- |
| “Once `sendAsync` returns the response, the whole body is done.” | With `ofPublisher`/`ofInputStream`, **headers can arrive before the body**. |
| “`ofPublisher` is a `Publisher<byte[]>`.” | The exact type is `Publisher<List<ByteBuffer>>`. |
| “`request(1)` delivers one byte or one HTTP chunk.” | It grants demand for **one `onNext` item**, which is a list of buffers. |
| “If the server writes 8192 bytes at a time, the subscriber gets 8192 bytes each time.” | HTTP/TCP/client buffering does not guarantee 1:1 framing. |
| “Backpressure prevents all buffering in the network stack.” | It controls demand at the Flow boundary; lower layers still buffer. |
| “If the consumer is slow, calling `Thread.sleep` right in the callback is fine.” | It can block client/provider threads; schedule demand when capacity returns instead. |
| “`request(Long.MAX_VALUE)` protects RAM.” | That is effectively unbounded demand; bounded processing is required. |
| “`cancel()` stops the network immediately.” | **Best-effort**; in-flight messages may still arrive. |
| “After `cancel()`, `onComplete` is guaranteed.” | **Not guaranteed**; the app must complete its own cancelled state. |
| “`CompletableFuture.cancel(true)` always cancels a delivered body publisher.” | Never substitute it for cancelling the **Flow subscription** once the body is handed off. |
| “Cancelling a response always preserves connection reuse.” | It may close the connection/stream depending on HTTP version. |
| “Skipping `subscribe` and dropping `response.body()` cleans up automatically.” | Javadoc requires subscribing and consuming/cancelling to release resources. |
| “One publisher can have multiple subscribers.” | Each response's `ofPublisher` supports **only one subscriber**. |
| “Storing `ByteBuffer` in an unbounded queue for later is safe.” | Requires ownership/copying and a bounded queue. |
| “`buffer.capacity()` is the number of bytes received.” | Read `buffer.remaining()` or consumed bytes. |
| “HTTP 404/503 throws `IOException`.” | Application-level HTTP statuses are still valid responses with bodies. |
| “Request timeout automatically protects a downstream parser.” | Streaming bodies have a separate lifecycle; enforce application deadlines/cancellation. |
| “`InputStream.close()` always requires reading to EOF first.” | Closing early cancels, though it can affect connection reuse. |
| “Calling `readAllBytes()` on the stream is bounded streaming.” | It buffers the entire body in RAM. |
| “A cancelled download still yields a valid file to use.” | It is **partial data** and must be verified/resumed or deleted. |
| “The localhost test proves the production server stops sending immediately.” | It only verifies client/subscriber behavior in that fixture. |
| “Callbacks cannot fire after cancel.” | `Flow.cancel` permits extra signals under races. |
| “Java 11 `HttpClient` supports `try (HttpClient client = ...)`.” | Java 11 `HttpClient` **does not implement `AutoCloseable`**; close/shutdown methods belong to newer JDKs and must not be copied into Java 11 code. |

## 17. Valuable Testing Strategies

| Test | Design | What to Assert |
| --- | --- | --- |
| **Slow consumer reads all** | Local server streaming 512 KiB; `request(1)` after delay. | `onComplete`, exact **524288** bytes, no cancel. |
| **Mid-stream cancel** | Local server 8 MiB body; cancel after >=64 KiB. | Read >0 and <8 MiB, state `cancelled`. |
| **No fixed chunk assumptions** | Server writes 8 KiB, client may coalesce/split. | Sum via `remaining()`, do not assert batch count. |
| **No eager demand** | Request only when timer/downstream has capacity. | No `request(Long.MAX_VALUE)` or unbounded queue. |
| **Double subscribe** | Call `subscribe` twice on the same publisher in a separate test. | Second subscription gets `IllegalStateException` per Javadoc. |
| **Cancel before data** | Cancel immediately in `onSubscribe`. | App state `cancelled`, do not wait for `onComplete`. |
| **Server drops connection** | Close socket mid-body. | Reports failed/`onError` or appropriate error; never treats partial as success. |
| **Downstream processing failure** | Processor/worker throws controlled exception. | Cancel upstream, fail future, clean up. |
| **HTTP 503** | Server returns status 503 with body. | Inspect status, apply policy to consume/cancel error body. |
| **Deadline** | Server hangs/consumer stops requesting. | App timeout triggers cancel/cleanup, not just a future exception. |
| **Body exceeds limit** | Send >`maxBytes` or omit `Content-Length`. | Cancel and report byte limit exceeded. |
| **Early `InputStream` close** | `try-with-resources` and `break` mid-body. | Connections/resources are not leaked. |
| **Concurrent stress** | Many concurrent subscriptions, slow consumers. | Bounded concurrency/queue/heap, no thread/connection leaks. |
| **HTTP/2 and TLS** | Server supporting HTTP/2, proxy, or HTTPS in test env. | Verify cancellation/reuse empirically, do not hardcode HTTP/1.1 assumptions. |
| **Memory** | Body larger than test heap. | Streaming avoids holding entire body; peak memory within budget. |

### Which Metrics Should Be Measured?

- **Response headers latency:** time to first headers.
- **Body processing latency:** time from subscription to `onComplete`/`onError`/cancel outcome.
- **Bytes received/processed** and **expected bytes** when reliable protocol metadata exists.
- **Requested vs. delivered Flow items**, average/max bytes per item.
- **Downstream queue depth**, worker utilization, blocked time.
- **Active subscriptions**, cancelled/failed/completed outcomes.
- **Connection reuse/close/reset**, socket error rate.
- **Application heap/RSS** and GC pauses under heavy load.
- **Deadline breaches** and count of partial records/files cleaned up.

Never collapse all metrics into a single "HTTP latency". With a slow consumer, total body transfer time can be long simply due to the client's processing rate, not because the server or network is slow.

## 18. Safe Implementation Checklist for Java 11+

1. Use **`java.net.http.HttpClient`** and pick a body handler matching payload size/type.
2. For large bodies, avoid `ofString`/`ofByteArray` without a byte limit.
3. With `ofPublisher()`, use the exact `Flow.Publisher<List<ByteBuffer>>` type and **subscribe strictly once**.
4. In `onSubscribe`, store the valid `Flow.Subscription` and grant demand based on capacity.
5. Remember `request(n)` counts **items/`onNext` calls**, not bytes; `n <= 0` is an error.
6. Request another item only once downstream has safely processed or buffered the current batch.
7. Never block heavily inside callbacks; offload work from HTTP client threads with bounded queues.
8. Count bytes using **every `ByteBuffer.remaining()`**, never server write counts.
9. Check `statusCode`, headers, byte limits, checksums, and untrusted inputs.
10. When cancelling, call **`subscription.cancel()`** or **`InputStream.close()`** depending on the handler.
11. After cancelling, **do not wait for `onComplete`**; record cancelled state and clean up yourself.
12. On application timeout, cancel the resource; `Future.get(timeout)` alone is not enough.
13. Never mark a partial file/response completed before validating data.
14. Treat cancellation as **best-effort**; connection reuse and server stop depend on protocol.
15. Enforce deadlines, size limits, concurrency limits, buffer limits, and downstream timeouts.
16. Test slow servers, slow receivers, early cancellation, mid-body errors, chunked responses without `Content-Length`, and concurrent load.
17. Use Java 11 APIs present in the target runtime; avoid `HttpClient.close()` if builds must run on Java 11.
18. Compare memory/network/connection metrics across HTTP/1.1, HTTP/2, and production environments before drawing performance conclusions.

## 19. Summary

Proper streaming HTTP responses require **regulating intake demand** and **explicitly handling early termination**. In Java 11:

- `BodyHandlers.ofPublisher()` returns `Publisher<List<ByteBuffer>>` once headers arrive; the app subscribes and calls `request(n)` to pace delivery.
- `request(1)` grants demand for **one item**, not one byte or one HTTP chunk.
- With a slow consumer, issue new demand **after downstream finishes**, rather than piling data into unbounded queues or blocking HTTP callbacks.
- `Subscription.cancel()` is **best-effort**, may still allow in-flight signals, does not force `onComplete`/`onError` to run, and can impact HTTP connection reuse.
- When choosing `BodyHandlers.ofInputStream()`, read to completion or **`close()`** when stopping mid-stream.
- Declare success only once the **body is processed and validated**, not merely when `sendAsync` returns headers.
- Local test code verified receiving all **524,288 bytes** with a slow consumer, and reading partially then cancelling well before the **8 MiB** target body.

### Official Documentation Suitable for Java 11 and Modern JDKs

- [Oracle Java SE 11 — `HttpResponse.BodyHandlers`: `ofPublisher`, `ofInputStream`, `fromSubscriber`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html)
- [Oracle Java SE 11 — `HttpResponse.BodySubscribers`: `ofPublisher`, single subscription, resource cleanup/cancel](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html)
- [Oracle Java SE 11 — `HttpClient`: `send`/`sendAsync` and response lifecycle](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Oracle Java SE 11 — `HttpRequest.Builder.timeout`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html)
- [Oracle Java SE 11 — `Flow.Subscription`: `request(n)`, `cancel()`, best-effort cancellation](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/Flow.Subscription.html)
- [Oracle Java SE 11 — `Flow.Subscriber`: `onSubscribe/onNext/onError/onComplete` lifecycle](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/Flow.Subscriber.html)
- [Oracle Java SE 11 — `com.sun.net.httpserver.HttpServer` for local test servers](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html)
- [OpenJDK JEP 321 — HTTP Client (Standard), JDK 11](https://openjdk.org/jeps/321)
- [Oracle Java SE 25 — `BodySubscribers.ofPublisher` remains a supported API](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html)