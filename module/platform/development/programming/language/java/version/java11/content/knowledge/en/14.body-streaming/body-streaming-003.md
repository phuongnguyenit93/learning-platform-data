# `BodyHandlers.ofPublisher()` and Demand-Driven Data Consumption (Backpressure) in Java 11+

## 1. The problem: receiving HTTP responses at a rate the application can process

An HTTP response may contain a few bytes, several MB, or a very large data stream. If the entire body is loaded into a `String` or `byte[]` before processing, the application can consume excessive memory and struggle to coordinate with a slow downstream sink (writing to a database, writing to a file, decoding, or forwarding to another worker).

Java 11 provides `java.net.http.HttpResponse.BodyHandlers.ofPublisher()` to deliver the response body as a **`Flow.Publisher<List<ByteBuffer>>`**. The application subscribes a `Flow.Subscriber<List<ByteBuffer>>`, explicitly signals **how many data batches it demands** via `Flow.Subscription.request(long n)`, and processes each batch in `onNext`.

This is the **Reactive Streams/Flow backpressure** mechanism: the receiver can request batches incrementally instead of implicitly buffering all content in memory. However, there is an important limitation to understand accurately: demand is measured in **number of emitted items (`List<ByteBuffer>`)**, **not in bytes**, and it does not replace overall memory limits, payload size caps, or protection against slow servers.

API signature:

~~~java
HttpResponse.BodyHandler<Flow.Publisher<List<ByteBuffer>>> handler =
        HttpResponse.BodyHandlers.ofPublisher();
~~~

`ofPublisher()` is a standard **Java 11** API and remains present in current Java API documentation. It is **not** `SubmissionPublisher`, does not automatically create a subscriber to process data for the application, and does not turn all HTTP calls into operations running on a separate thread.

### Three distinct points in time

~~~text
client.send(request, BodyHandlers.ofPublisher())
       |
       v
Receive status + response headers
       |
       v
HttpResponse<Flow.Publisher<List<ByteBuffer>>> is returned
       |
       |    Body may not be fully received yet
       v
response.body().subscribe(subscriber)
       |
       v
subscriber.onSubscribe(subscription)
       |
       v
subscription.request(n)  <-- receiver signals demand
       |
       v
subscriber.onNext(List<ByteBuffer>) ... may repeat multiple times
       |
       +------> request(more demand) if processing capacity remains
       |
       v
subscriber.onComplete() or onError(Throwable)
       |
       v
Body exchange ends per contract
~~~

**`send(...)` is still a synchronous method**: it may block the calling thread to receive the response headers. With `ofPublisher`, receiving the **entire** body **does not necessarily complete** when `send` returns. Similarly, the future from `sendAsync(..., ofPublisher())` may complete once the response/publisher is ready, not when the subscriber finishes processing the body.

## 2. Roles of `HttpClient`, `HttpRequest`, `BodyHandler`, `Publisher`, and `Subscriber`

| Component | Responsibility | Who initiates? |
| --- | --- | --- |
| `HttpClient` | Sends HTTP request, receives status/headers, and coordinates receiving the body | Client implementation runs HTTP flow |
| `HttpRequest` | Describes URI, method, headers, timeout, and optional request body | Created by application |
| `BodyHandlers.ofPublisher()` | Chooses to represent the **response body** as a publisher | Chosen by application when calling `send` |
| `HttpResponse<Flow.Publisher<List<ByteBuffer>>>` | Holds response metadata and the body publisher | Returned by HTTP client |
| `Flow.Publisher<List<ByteBuffer>>` | Source emitting groups of `ByteBuffer` containing HTTP response bytes | Publisher emits when demand exists |
| `Flow.Subscriber<List<ByteBuffer>>` | Receives data, processes it, decides whether to request more or cancel | Implemented by application |
| `Flow.Subscription` | Control link for `request(n)` and `cancel()` between subscriber and publisher | Held and used by subscriber |
| `BodySubscriber<Flow.Publisher<...>>` | Internal HTTP client adapter creating a publisher from the body stream | Created/coordinated by `ofPublisher()` |

Do not confuse `HttpRequest.BodyPublishers` with `HttpResponse.BodyHandlers`:

- `HttpRequest.BodyPublishers.ofString(...)` is **output** from client to server.
- `HttpResponse.BodyHandlers.ofPublisher()` is **input** from server to client, consumed via a subscriber.

You cannot arbitrarily pass `Flow.Subscriber<ByteBuffer>` in place of `Flow.Subscriber<List<ByteBuffer>>`. One **item** from the publisher is a **`List<ByteBuffer>`**, meaning it can contain multiple buffers and multiple bytes. Generic types matter greatly here.

## 3. Contract of `BodyHandlers.ofPublisher()`

Signature in Java 11+:

~~~java
public static HttpResponse.BodyHandler<
        Flow.Publisher<List<ByteBuffer>>> ofPublisher();
~~~

Call pattern:

~~~java
HttpResponse<Flow.Publisher<List<ByteBuffer>>> response =
        client.send(request, HttpResponse.BodyHandlers.ofPublisher());

int status = response.statusCode();
Flow.Publisher<List<ByteBuffer>> bodyPublisher = response.body();
~~~

These lines are **illustrative**, requiring imports `java.net.http.*`, `java.nio.ByteBuffer`, `java.util.List`, `java.util.concurrent.Flow`, along with properly constructed `client`/`request`.

Especially important rules:

1. **Status and headers may be ready before the body.** When `HttpResponse` is returned, reading headers has completed; the body may still be downloading. `response.body()` is neither a byte array nor fully downloaded content.
2. **Must subscribe exactly once.** The publisher returned by `ofPublisher()` supports only **one successful subscriber**. If `subscribe` is called again, the additional subscriber receives `onSubscribe` with a dummy/empty subscription followed by `onError(new IllegalStateException(...))`. Do not reuse the same publisher to emit multiple times or serve multiple independent consumers.
3. **Must manage the data consumption lifecycle.** After obtaining the body publisher, the application must subscribe and do one of two things: (a) demand enough data until `onComplete`/`onError`, or (b) `cancel()` if it will not continue receiving. **Do not simply obtain `HttpResponse` and abandon the publisher.**
4. **No automatic decoding:** elements are `ByteBuffer` instances containing bytes. Interpreting text/JSON requires a separate charset and parser. Buffer boundaries are **not** line boundaries, UTF-8 character boundaries, or business message boundaries.
5. **No automatic memory cap guarantee:** even with demand control, a single item can contain multiple buffers and each buffer can hold many bytes; the OS and HTTP client may also buffer data. The subscriber must cap total bytes received/stored and consumption capacity.
6. **HTTP 4xx/5xx still carry a publisher.** `BodyHandlers.ofPublisher()` receives the body by default regardless of status. Deciding whether to process or discard the body must be based on `statusCode()` and application contract.

`ofPublisher()` is typically used when connecting an HTTP body to a streaming pipeline with a specialized subscriber. If the application merely wants to download a regular file or receive a small string, other handlers can be significantly simpler.

## 4. `Flow.Subscriber` protocol and the meaning of demand

A subscriber implements four callbacks:

~~~java
public interface Subscriber<T> {
    void onSubscribe(Flow.Subscription subscription);
    void onNext(T item);
    void onError(Throwable throwable);
    void onComplete();
}
~~~

This is an **illustrative abbreviated signature** of `Flow.Subscriber<T>` (in the JDK, the interface is a nested type of `Flow`). With `ofPublisher`, `T` is `List<ByteBuffer>`. Meaning:

| Callback | When | What to do |
| --- | --- | --- |
| `onSubscribe(subscription)` | Subscription succeeds; receives demand control | Store subscription, call positive `request(n)` when ready |
| `onNext(list)` | Publisher has an item permitted by demand | Process `ByteBuffer`s **in order**, do not assume item = 1 byte |
| `onError(error)` | Stream failed; error termination signal | Record cause, fail the result, and release application resources |
| `onComplete()` | Publisher has no more data; normal completion signal | Complete the result successfully and clean up |

A standard subscriber may receive **multiple `onNext` calls**, and signals delivered to the subscriber must follow `Flow` ordering/contracts. Do not directly invoke `onNext` yourself to simulate demand when real code already has a publisher.

### `request(n)`: what exactly does it count?

~~~java
subscription.request(1);
~~~

This call permits **at most one new `onNext` invocation** (or fewer if already terminated). With `Flow.Publisher<List<ByteBuffer>>`, **one `onNext` delivers one `List<ByteBuffer>`**, not just one buffer or one byte.

*Illustrative* example, not fixed sizes:

~~~text
request(1)
    --> onNext([ByteBuffer(100 bytes), ByteBuffer(40 bytes)])
        (1 item, containing 2 buffers and 140 bytes total)

request(1) again
    --> onNext([ByteBuffer(18 bytes)])
        (1 item, containing 1 buffer and 18 bytes)
~~~

The number of bytes/buffers per item depends on the network, provider, OS, and how the HTTP client distributes data; the numbers 100/40/18 are merely illustrative and **must not be used to predict actual runtime results**.

Per `Flow.Subscription`:

- `request(n > 0)` adds to unfulfilled demand; may be called multiple times per contract.
- `request(0)` or `request(n < 0)` is **invalid**: the subscriber will receive `onError` with `IllegalArgumentException`.
- `request(Long.MAX_VALUE)` may be treated as effectively unbounded demand; convenient for sufficiently fast sinks, but forfeits per-batch control.
- Calling `request(1)` after finishing each item keeps in-flight work bounded, which does **not** mean "at most one byte may reside in RAM".
- When the subscriber **stops requesting more**, the publisher must not emit `onNext` beyond demand, yet resources/connections may remain open and bytes may still be buffered at other layers.
- `request(n)` controls **item count**, not max response size or timeouts.

### What does backpressure actually help with?

If the producer (HTTP response) emits rapidly while the consumer (e.g., writing to disk or another service) is slow, the subscriber can request new data **only after** processing or making room for the previous item. This signals the pipeline to avoid pushing data faster than processing capacity.

This is **demand coordination**, not a protocol forcing the HTTP server to produce exactly `n` bytes at a time, not a defense against all DoS attacks, and not a substitute for bounded queues or application deadlines.

## 5. Complete Java 11 example: `request(1)` and verifying single-subscriber enforcement

This example uses `com.sun.net.httpserver.HttpServer` from the **`jdk.httpserver`** module to open a loopback endpoint, requiring no Internet access. An `HttpClient` sends a GET to the server, `ofPublisher()` returns a publisher, and a `CollectingSubscriber`:

- Initially calls `request(1)`.
- In each `onNext`, iterates over **the entire** `List<ByteBuffer>`, copies remaining bytes into a `ByteArrayOutputStream`, then calls `request(1)` again.
- On `onComplete`, completes a `CompletableFuture<byte[]>`.
- On `onError`, completes the future exceptionally.
- Then attempts to subscribe a second subscriber to observe `IllegalStateException` per the `ofPublisher` contract.

**Note:** accumulating bytes in memory in this example is only for easy verification. For large payloads, replace the accumulating buffer with a capacity-bounded sink and enforce rate control/cleanup per business rules.

Create file **PublisherDemandDemo.java**:

~~~java
import com.sun.net.httpserver.HttpExchange;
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
import java.time.Duration;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Flow;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class PublisherDemandDemo {
    static class CollectingSubscriber implements Flow.Subscriber<List<ByteBuffer>> {
        private Flow.Subscription subscription;
        private final ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        private final AtomicInteger batches = new AtomicInteger();
        final CompletableFuture<byte[]> finished = new CompletableFuture<>();

        @Override public void onSubscribe(Flow.Subscription s) {
            subscription = s;
            s.request(1);
        }
        @Override public void onNext(List<ByteBuffer> items) {
            try {
                for (ByteBuffer item : items) {
                    byte[] part = new byte[item.remaining()];
                    item.get(part);
                    buffer.write(part, 0, part.length);
                }
                batches.incrementAndGet();
                subscription.request(1);
            } catch (RuntimeException e) {
                subscription.cancel();
                finished.completeExceptionally(e);
            }
        }
        @Override public void onError(Throwable error) {
            finished.completeExceptionally(error);
        }
        @Override public void onComplete() {
            finished.complete(buffer.toByteArray());
        }
        int batchCount() {
            return batches.get();
        }
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/download", PublisherDemandDemo::serve);
        server.start();
        try {
            URI uri = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort() + "/download");
            HttpClient client = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .connectTimeout(Duration.ofSeconds(3))
                    .build();
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(5))
                    .GET().build();

            HttpResponse<Flow.Publisher<List<ByteBuffer>>> response =
                    client.send(request, HttpResponse.BodyHandlers.ofPublisher());
            System.out.println("status=" + response.statusCode());
            System.out.println("publisherAvailable=" + (response.body() != null));

            CollectingSubscriber subscriber = new CollectingSubscriber();
            response.body().subscribe(subscriber);
            byte[] received = subscriber.finished.get(5, TimeUnit.SECONDS);
            System.out.println("text=" +
                    new String(received, StandardCharsets.UTF_8));
            System.out.println("batchesPositive=" +
                    (subscriber.batchCount() > 0));

            CompletableFuture<Boolean> rejected = new CompletableFuture<>();
            response.body().subscribe(new Flow.Subscriber<List<ByteBuffer>>() {
                @Override public void onSubscribe(Flow.Subscription s) {
                    s.request(1);
                }
                @Override public void onNext(List<ByteBuffer> value) {
                    rejected.complete(false);
                }
                @Override public void onError(Throwable error) {
                    rejected.complete(error instanceof IllegalStateException);
                }
                @Override public void onComplete() {
                    rejected.complete(false);
                }
            });
            System.out.println("secondRejected=" +
                    rejected.get(5, TimeUnit.SECONDS));
        } finally {
            server.stop(0);
        }
    }

    private static void serve(HttpExchange exchange) throws IOException {
        byte[] data = "STREAM-HELLO".getBytes(StandardCharsets.UTF_8);
        try {
            exchange.getResponseHeaders().set(
                    "Content-Type", "text/plain; charset=UTF-8");
            exchange.sendResponseHeaders(200, data.length);
            try (OutputStream out = exchange.getResponseBody()) {
                out.write(data);
            }
        } finally {
            exchange.close();
        }
    }
}
~~~

Compile with **JDK 11 or later** having the `jdk.httpserver` module; the example does not rely on Java 21-only APIs:

~~~bash
javac --release 11 --add-modules jdk.httpserver PublisherDemandDemo.java
java --add-modules jdk.httpserver PublisherDemandDemo
~~~

**Exact stdout** verified on JDK 24 when compiled with `--release 11`:

~~~text
status=200
publisherAvailable=true
text=STREAM-HELLO
batchesPositive=true
secondRejected=true
~~~

### Why is this output correct?

1. `status=200`: the internal server returned HTTP 200 with a body. The status was read from `HttpResponse` as soon as response headers arrived.
2. `publisherAvailable=true`: `response.body()` is a publisher, not a byte array. The publisher must be subscribed to consume its content.
3. `text=STREAM-HELLO`: `onNext` iterates over every `ByteBuffer` in order, copies bytes until data ends, and `onComplete` completes the future. The payload was encoded in UTF-8 and decoded only after all bytes were collected.
4. `batchesPositive=true`: at least one `onNext` contained bytes; the demo intentionally **does not print the exact number of `onNext` calls**, because buffer fragmentation and batch counts depend on the runtime/network.
5. `secondRejected=true`: the publisher does not allow subscribing successfully twice. The second subscriber receives `IllegalStateException` via `onError` per contract, rather than receiving a second copy of the body.

Resource lifecycle of the example: `try/finally` stops the server. The HTTP request runs to `onComplete`, never leaving the publisher unsubscribed. A real application also needs a policy to cancel the subscription when **waiting on the future exceeds a deadline**, handle sink errors, manage retries, and close/release owned resources.

## 6. What happens when consuming only part of the body?

Suppose the subscriber has received a few KB, then the user cancels the download or the target system runs out of storage space. You should not merely **stop calling `request` and abandon the `Subscription`**. When you no longer want data, call `subscription.cancel()`.

Conceptual pattern:

~~~java
class CancellingSubscriber implements Flow.Subscriber<List<ByteBuffer>> {
    private Flow.Subscription subscription;
    @Override public void onSubscribe(Flow.Subscription s) {
        subscription = s;
        s.request(1);
    }
    @Override public void onNext(List<ByteBuffer> item) {
        // Check cancellation condition; track actual byte count.
        if (shouldStop()) {
            subscription.cancel();
            return;
        }
        consume(item);
        subscription.request(1);
    }
    @Override public void onError(Throwable error) { handleError(error); }
    @Override public void onComplete() { finish(); }
}
~~~

This is **sketch code, not standalone**: `shouldStop`, `consume`, `handleError`, and `finish` must be implemented by the application; imports, cleanup, and thread-safety are needed. The key point is the explicit **`cancel()`** action when unable or unwilling to continue.

**Contract of `cancel()` in `Flow`:**

- `cancel()` requests stopping further item emissions on a *best-effort* basis.
- Some signals may still arrive after `cancel()` due to races/in-flight data; handlers must tolerate this.
- Subscribers **must not expect** `onComplete()` or `onError()` to always be called after cancelling.
- The HTTP client may have to cancel the stream or close the underlying connection, depending on HTTP version/implementation. Thus early cancellation may reduce connection reuse compared to reading the entire body.
- Once cancelled, the application must complete its own promise/business state appropriately and reclaim sink resources; do not simply wait for an `onComplete` that will never arrive.

**Important:** If `response.statusCode()` is 404 and the application does not need the error body, it must still release the publisher: choose to subscribe and consume/discard bytes until the end, or subscribe and cancel immediately per policy. Never simply `return` after reading the status without managing the publisher.

## 7. How does demand relate to the HTTP server?

The Flow mechanism has two sides:

~~~text
Server sends response bytes
           |
           v
HTTP Client / network buffers / protocol
           |
           v
Flow.Publisher<List<ByteBuffer>>
           |
        demand
           |
           v
Subscriber processes onNext
           |
           v
Sink (file / database / parser / bounded queue)
           |
       request next
           |
           +------ subscription.request(1)
~~~

Backpressure can cause the HTTP client to throttle forwarding data down to the subscriber when demand is 0. However, **there is no byte-for-byte guarantee that the server stops sending immediately**, because of buffers, TCP flow control, and runtime pipelines.

### Bounded processing vs. unbounded queue

**Good pattern:** the subscriber calls `request(1)` only after finishing the previous item or when the sink has capacity. If the sink is asynchronous, use a **bounded** queue, confirm the item was processed, and then issue new demand. Coordination requires proper thread-safety and cancellation state handling.

**Error-prone pattern:** as soon as `onNext` receives an item, copy it into an unbounded queue and call `request(Long.MAX_VALUE)`. When the sink is slower than the source, the queue grows without bound, rendering backpressure purely nominal. Likewise, do not hold references to large numbers of `ByteBuffer` instances in memory without a byte budget.

### Do not decode UTF-8 individually per chunk

A single Unicode character can be split across two `ByteBuffer`s or two `onNext` calls. For example, accented Vietnamese characters do not necessarily fit entirely inside a single buffer. Doing the following is error-prone:

~~~java
// Illustrating a BUG that can occur when a chunk splits a UTF-8 character:
// String part = StandardCharsets.UTF_8.decode(buffer).toString();
// processText(part);
~~~

Instead, if text data is small and bounded, collect all bytes and decode **once**. For large text streams, use a `CharsetDecoder` that preserves state across invocations, handles incomplete trailing bytes for a code point, and finishes with `flush` per contract. If data is binary, do not decode as text. Also handle charset spoofing, size caps, and business protocol message framing.

## 8. Integration example with `sendAsync`

`sendAsync(request, BodyHandlers.ofPublisher())` returns:

~~~java
CompletableFuture<HttpResponse<Flow.Publisher<List<ByteBuffer>>>> pending =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofPublisher());
~~~

**This is illustrative code**, requiring `client` and `request` plus imports for `CompletableFuture`/`Flow`/`List`/`ByteBuffer`. The `pending` future completes when the `HttpResponse` with its publisher is available (after headers). To wait for body processing to finish, **a second completion signal from the subscriber** is needed:

~~~java
CompletableFuture<byte[]> allBytes = pending.thenCompose(response -> {
    if (response.statusCode() != 200) {
        // Must not abandon the publisher; still need to subscribe then drain/cancel.
    }
    CollectingSubscriber subscriber = new CollectingSubscriber();
    response.body().subscribe(subscriber);
    return subscriber.finished;
});
~~~

This snippet is a **wiring sketch**, assuming the `CollectingSubscriber` class from Section 5 and custom status rules; the comments do not form a complete error branch. `thenCompose` composes the response future with the future of the **body reception/consumption process**, avoiding the common mistake of thinking "the future returned `HttpResponse`, so the body is done".

In production, handle `onError`, timeouts, cancellation, unexpected HTTP statuses, and byte limits before treating `allBytes` as successful. Calling `CompletableFuture.cancel(...)` or `orTimeout(...)` does not by itself prove the server stopped transmitting and does not replace a `Flow.Subscription.cancel()` policy.

### Who invokes the callbacks? Does `onNext` run on the caller's thread?

Do not assume so. `Flow` signal invocations are dispatched by the publisher/implementation per contract, **not guaranteed to run on the UI thread or the thread that called `subscribe`**. Every subscriber needs safely published state across threads. With `CompletableFuture` results, callbacks may complete on threads used by the HTTP client.

Avoid holding business locks inside `onNext` when they might block for long periods; avoid using `Thread.sleep` to simulate heavy processing. Backpressure should follow actual capacity, while heavy work can be offloaded to a bounded executor/queue with clear completion signals.

## 9. Comparing current HTTP body reception options

| Need | `BodyHandler` | `HttpResponse<T>` type | Characteristics |
| --- | --- | --- | --- |
| Small, size-bounded text/JSON | `ofString(UTF_8)` | `HttpResponse<String>` | Accumulates/decodes full body, easy to use |
| Small bytes needing raw form | `ofByteArray()` | `HttpResponse<byte[]>` | Obtains byte array after full reception |
| Standard file download | `ofFile(path, options)` | `HttpResponse<Path>` | HTTP client writes to file; manage permissions/overwrite |
| Pull-style data stream | `ofInputStream()` | `HttpResponse<InputStream>` | Incremental `read`; must read/close stream |
| Line-by-line text | `ofLines()` | `HttpResponse<Stream<String>>` | Single-use consumption; close Java stream |
| Reactive subscriber controlling demand | `ofPublisher()` | `HttpResponse<Flow.Publisher<List<ByteBuffer>>>` | `request(n)`/`cancel()` and single subscription |
| Only status/headers needed | `discarding()` | `HttpResponse<Void>` | Discards body via handler |
| Existing subscriber wired directly | `fromSubscriber(subscriber)` | `HttpResponse<Void>` or custom type with finisher | Avoids intermediate publisher, but subscriber management must be exact |

### When should you choose `ofPublisher()`?

Choose it when the problem genuinely requires **demand-driven data ingestion**: feeding the body into a backpressured pipeline, processing response chunks with custom logic, routing data through a cancellable reactive subscriber, and tracking stream completion separately from header reception.

Not every download needs reactive APIs. For saving a file without a custom subscriber, `ofFile` is simpler; for a sequential pull/read stream, `ofInputStream` is easier to work with; for small JSON, `ofString` plus a parser is usually easier to maintain.

## 10. Error handling and edge cases

### 10.1 Unexpected HTTP status

`ofPublisher()` does not automatically reject responses on 404/500. You can check `response.statusCode()` before calling `subscribe`, but you still must release the body. If you need to choose how to receive the body based on status **before the body starts arriving**, use a custom `HttpResponse.BodyHandler<T>` inspecting `ResponseInfo`, keeping the return type `T` consistent across branches.

### 10.2 Subscriber processing errors

`onNext` does not declare checked `IOException`. If writing to a file/database fails in the sink, catch the exception in the callback, **cancel the subscription**, mark the future/state as failed, and clean up the sink per policy. Do not arbitrarily throw unchecked exceptions expecting the HTTP client to clean up all application resources. Failures may occur after part of the body has already been processed; do not assume operations are transactional.

### 10.3 `request(0)`, negative demand, and unbounded demand

`request(0)` or negative values violate the Flow contract and trigger `onError(IllegalArgumentException)`. `request(Long.MAX_VALUE)` effectively disables item-count throttling; use it only when the subscriber can genuinely process continuously at full capacity. Do not treat a desired byte count as the value for `request(n)`.

### 10.4 Timeouts while streaming

`HttpRequest.Builder.timeout(Duration)` does not promise that every `onNext` callback or subsequent long-running downstream processing is automatically bounded by the same deadline. When using a publishing body, the response may have already been returned after headers while the body is incomplete. Design an overall deadline, cancellation signals, and a policy to detect an HTTP peer that is too slow or stops sending data if business requirements demand it.

### 10.5 `onComplete` and resources

When the subscriber has requested enough data and receives `onComplete`, the body finished normally per contract; if an error occurs, `onError` is used. After `cancel`, there may be **no** terminal signal. Regardless of path, destination resources owned by the application (files, DB connections, parsers, executors) still must be released.

### 10.6 Memory caps and malicious data

`Flow` provides item-level backpressure, **not** a total response byte cap. You can reject a response when `Content-Length` exceeds a limit, but that header may be missing or inaccurate. Count actual bytes received in `onNext`; if the limit is exceeded, cancel the subscription and fail. For archives, images, or JSON, also enforce post-decompression/post-parse limits and CPU controls.

### 10.7 Concurrency and ordering

`Flow` specifies that signals to a single subscriber are ordered; however, do not assume `onNext` runs on the request-sending thread. If another executor processes the body, byte processing/commit ordering must be preserved. Buffer-copy bugs and races between cancel/demand/close can cause truncated or failed data.

## 11. Practice checklist for `ofPublisher()`

1. **Do you actually need reactive demand?** If just reading text/files, consider a simpler handler.
2. **Are generic types declared accurately?** `Flow.Publisher<List<ByteBuffer>>`; the subscriber receives `List<ByteBuffer>`, not bare `ByteBuffer`.
3. **Did you check HTTP status and headers?** Do not treat 4xx/5xx as automatic exceptions.
4. **Did you subscribe exactly once?** The publisher from `ofPublisher()` cannot register multiple consumers.
5. **Does `onSubscribe` store the subscription and issue a positive `request(n)`?** Avoid `n <= 0`.
6. **Did you consume every buffer in each list in order?** Do not treat each list as one byte or one message.
7. **Is each subsequent request based on real processing capacity?** Avoid unbounded queues or accidental unbounded requests.
8. **Did you handle both `onError` and `onComplete`?** Do not monitor only the future holding `HttpResponse`.
9. **If not consuming the whole body, did you call `cancel` explicitly?** Avoid holding resources/HTTP connections indefinitely.
10. **Is there a policy when cancel produces no terminal event?** Proactively complete promises and clean up.
11. **Did you enforce total byte caps, timeouts, idle limits, and system load limits?** Demand does not replace safety policies.
12. **If handling text, did you handle charsets and characters split across buffers properly?**
13. **Did you manage thread-safety and ownership of destination resources?** Callbacks do not necessarily run on the main thread.
14. **Did you test slow responses, network errors, 404/500, mid-stream cancellation, a second subscriber, and missing demand?**

## 12. Common misconceptions

| Misconception | What is true per API |
| --- | --- |
| "`send(..., ofPublisher())` means the full response body has finished downloading." | Returns response after headers; the body may still be incomplete |
| "`response.body()` is a `byte[]`." | It is a `Flow.Publisher<List<ByteBuffer>>` |
| "`request(1)` receives exactly one byte." | One item is **a list of multiple ByteBuffers**, potentially containing many bytes |
| "Creating a subscriber without `request` still delivers data." | Positive demand is required to receive `onNext` |
| "`request(0)` is a valid way to pause." | Wrong; `request(n <= 0)` triggers `onError(IllegalArgumentException)` |
| "The publisher lets multiple subscribers re-read the body." | `ofPublisher` supports only one subscriber |
| "Calling `subscribe` a second time receives more data." | The second subscription is rejected with `onError(IllegalStateException)` |
| "No need to subscribe if only inspecting status." | Must consume/cancel the publisher to clean up the exchange |
| "Stopping further requests already cancels the resource." | Must call `cancel()` if not continuing |
| "`cancel` always leads to `onComplete`." | No; cancel is best-effort and terminal events are not guaranteed |
| "Using `Long.MAX_VALUE` still provides tight backpressure." | Effectively disables throttling the number of emitted items |
| "One `onNext` is one complete JSON/text message." | Boundaries are not application/UTF-8 boundaries |
| "`ofPublisher` automatically parses JSON." | The publisher only emits bytes; the application provides the parser |
| "Checking `Content-Length` guarantees a safe byte budget." | The header may be missing or wrong; must count actual bytes |
| "The `sendAsync` future completing means the body was consumed." | The future may only indicate the response/publisher is ready |
| "Backpressure guarantees the server stops sending immediately." | Network/OS/HTTP client buffering and protocol mechanics still apply |

**Final takeaway:** With `BodyHandlers.ofPublisher()`, `HttpResponse.body()` is a **single-subscriber publisher**. The consumer must `subscribe`, call `request(n)` to signal demand in **counts of `List<ByteBuffer>`**, process bytes sequentially, and finish via `onComplete`/`onError` or explicitly `cancel()` when stopping. That is how you leverage backpressured streaming without confusing it with byte limits or automatic download completion.

## Official references that still apply

- [Oracle Java SE 11 — `HttpResponse.BodyHandlers`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): `ofPublisher()` and response return timing.
- [Oracle Java SE 11 — `HttpResponse.BodySubscribers`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html): single-subscriber publisher, subscribe/consume/cancel rules.
- [Oracle Java SE 11 — `HttpResponse.BodySubscriber<T>`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscriber.html): `List<ByteBuffer>` ordering, completion stage, and Flow integration.
- [Oracle Java SE 11 — `Flow.Subscriber<T>`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/Flow.Subscriber.html): `onSubscribe`, `onNext`, `onError`, `onComplete`.
- [Oracle Java SE 11 — `Flow.Subscription`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/Flow.Subscription.html): `request(n)`, demand, `n <= 0`, and `cancel()`.
- [Oracle Java SE 25 — `HttpResponse.BodyHandlers`](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): continued API support description.
- [Oracle Java SE 25 — `HttpResponse.BodySubscribers`](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html): HTTP exchange cleanup and connection reuse rules.
- [Oracle Java SE 25 — `HttpClient`](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.html): streaming/publishing body lifecycle and resource shutdown.
- [Oracle Java SE 11 — module `jdk.httpserver`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.httpserver/module-summary.html): local test HTTP server used in the example.

This lesson uses only `Flow` and HTTP Client APIs introduced in Java 11 and still supported on modern JDKs; no incubator APIs or legacy techniques are used in the example program.
