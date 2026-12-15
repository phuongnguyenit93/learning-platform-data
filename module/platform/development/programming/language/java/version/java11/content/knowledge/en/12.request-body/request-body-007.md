# `BodyPublishers.fromPublisher` with `Flow.Publisher<ByteBuffer>` in Java 11+

## 1. Purpose: Using a Streaming Data Source as an HTTP Request Body

Starting in **Java 11**, the standard HTTP Client in `java.net.http` can send an HTTP request's content from an `HttpRequest.BodyPublisher`. When application data is already produced using the **Reactive Streams** model of `java.util.concurrent.Flow` (for example, a pipeline producing byte chunks on demand), you can use **`HttpRequest.BodyPublishers.fromPublisher(...)`** to turn that source into a request body.

Unlike gathering all data into a single `byte[]` or `String` before sending, a `Flow.Publisher<ByteBuffer>` can **emit `ByteBuffer` chunks sequentially**. The HTTP client acts as the subscriber and pulls data through **demand/backpressure**: the subscriber specifies how many *buffer items* it is ready to accept, and the publisher must not send more than requested. This helps design pipelines suited to chunked producers, though it **does not automatically guarantee** low memory usage, non-blocking execution, or bug-free behavior—those properties still depend on how the publisher is written.

This topic belongs to the **request body** group: we are talking about *data the client sends to the server* via `POST`, `PUT`, or another method allowing a body, **not** a publisher receiving a response body from the server.

## 2. Two Current Overloads and the Meaning of `contentLength`

Java 11 signatures (still present on modern JDKs):

```java
HttpRequest.BodyPublisher fromPublisher(
        Flow.Publisher<? extends ByteBuffer> publisher)

HttpRequest.BodyPublisher fromPublisher(
        Flow.Publisher<? extends ByteBuffer> publisher,
        long contentLength)
```

| Call | `BodyPublisher.contentLength()` | When to use |
| --- | --- | --- |
| `BodyPublishers.fromPublisher(source)` | `-1` — byte count **unknown** | Data is produced incrementally and total bytes are not known upfront. |
| `BodyPublishers.fromPublisher(source, length)` | `length` — **exact, positive byte count** | The source guarantees total emitted bytes equal `length`. |

**Important:**

- In the two-parameter overload, `contentLength` must be **greater than 0**. `0` or negative values throw `IllegalArgumentException` immediately when calling the method. If you need an empty body, use `BodyPublishers.noBody()`.
- `length` is the **actual total number of bytes** across all emitted `ByteBuffer`s, **not** the number of `ByteBuffer`s, characters, `onNext` calls, or `String.length()`.
- When length is unknown, `contentLength() == -1` indicates the length is unspecified. Do not supply an estimated length or manually set a mismatched `Content-Length`.
- If a fixed length is declared yet the publisher emits fewer or more bytes, transmission violates the contract and may fail. Do not rely on one fixed exception type or HTTP status to treat a byte-count mismatch as harmless.
- `BodyPublisher.contentLength()` is **pre-/at-send** information, not a statistic updated after each buffer; the value must remain constant.

This method is an **adapter**: it **does not automatically encode** input data, know whether it is JSON, or call the server. If the data is text, convert it into bytes with an explicit charset before emitting `ByteBuffer`s. `Content-Type` must be set independently per the API contract.

## 3. Data Flow and the Role of `Flow`

Basic model:

```text
Data source
     |
     v
Flow.Publisher<ByteBuffer>  -- onSubscribe -->
     |                            |
     |                    HTTP Client subscriber
     |                    request(n) = demand for n buffers
     +------ onNext(ByteBuffer) <---+
     +------ onNext(ByteBuffer) <---+
     +------ onComplete() or onError()
     |
BodyPublishers.fromPublisher(...)
     |
HttpRequest.Builder.POST(bodyPublisher)
     |
HttpClient.send(...) / sendAsync(...)
```

The diagram illustrates **roles and logical signals**, not an assertion that `fromPublisher(...)` immediately subscribes to or reads the source. In practice, the publisher is **subscribed to by the HTTP client when the request body needs to be transmitted**; calling `fromPublisher(...)` or `build()` only prepares the request.

Components:

1. **`Flow.Publisher<ByteBuffer>`** produces byte chunks. It can be a custom source or a `Flow`-compatible Reactive Streams library.
2. **`Flow.Subscriber<? super ByteBuffer>`** receives chunks: `onSubscribe`, `onNext`, `onError`, `onComplete`.
3. **`Flow.Subscription`** is the control channel: `request(n)` to ask for more items and `cancel()` to cancel.
4. **`HttpRequest.BodyPublisher`** extends `Flow.Publisher<ByteBuffer>`, adding `contentLength()` so the HTTP client knows the length if available.
5. **HTTP client** consumes the body when sending the request, can cancel the subscription on error, and can re-subscribe if the body must be resent for auth/redirects/retries.

`request(n)` counts **the number of `onNext(ByteBuffer)` calls**, not bytes. For example, two buffers of 4 and 5 bytes respectively are **two items**, while total content length is **9 bytes**. When a subscriber calls `request(1)`, the publisher may emit at most **one** more item before receiving further demand.

The publisher must emit `Flow` signals in valid sequence, never exceed demand, emit at most one terminal signal (`onComplete` or `onError`), and honor subscriber cancellation. If `request(n)` is called with `n <= 0`, the subscriber must receive `onError` with `IllegalArgumentException`. Never use an unbounded loop pushing data while ignoring `Subscription.request(...)`.

## 4. Complete Java Example: Publisher Emitting Two `ByteBuffer`s, With/Without Known Length

The following example runs **without a network**: it builds a simple publisher, wraps it with `fromPublisher`, constructs an `HttpRequest`, and uses an illustrative subscriber to inspect the chunks. There is no `HttpClient.send(...)`, so output is deterministic and server-independent.

The source emits two parts of the string `Xin chào` in UTF-8:

- `"Xin "`: 4 bytes.
- `"chào"`: 5 bytes (`à` takes 2 UTF-8 bytes).
- Total: **9 bytes**, across only **2 buffer items**.

Create the file **`FromPublisherDemo.java`**:

```java
import java.io.ByteArrayOutputStream;
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpRequest.BodyPublisher;
import java.net.http.HttpRequest.BodyPublishers;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.Objects;
import java.util.concurrent.Flow;

public class FromPublisherDemo {
    public static void main(String[] args) {
        byte[] first = "Xin ".getBytes(StandardCharsets.UTF_8);
        byte[] second = "chào".getBytes(StandardCharsets.UTF_8);

        Flow.Publisher<ByteBuffer> source =
                new TwoChunkPublisher(first, second);

        BodyPublisher unknown = BodyPublishers.fromPublisher(source);
        BodyPublisher exact = BodyPublishers.fromPublisher(
                source, (long) first.length + second.length);

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://example.com/upload"))
                .header("Content-Type", "text/plain; charset=UTF-8")
                .POST(exact)
                .build();

        System.out.println("unknownLength=" + unknown.contentLength());
        System.out.println("fixedLength=" + exact.contentLength());
        System.out.println("requestMethod=" + request.method());
        System.out.println("hasBody=" + request.bodyPublisher().isPresent());
        System.out.println("contentType=" +
                request.headers().firstValue("Content-Type")
                        .orElse("missing"));

        // Inspect publisher directly, WITHOUT sending HTTP.
        source.subscribe(new RecordingSubscriber());
    }

    // Sequential, synchronous demo: source can replay on each subscribe.
    // Production publishers must safely handle concurrency, errors, and cancellation.
    private static final class TwoChunkPublisher
            implements Flow.Publisher<ByteBuffer> {
        private final byte[][] parts;

        TwoChunkPublisher(byte[]... chunks) {
            parts = new byte[chunks.length][];
            for (int i = 0; i < chunks.length; i++) {
                parts[i] = chunks[i].clone();
            }
        }

        @Override
        public void subscribe(
                Flow.Subscriber<? super ByteBuffer> subscriber) {
            Objects.requireNonNull(subscriber);
            subscriber.onSubscribe(new Flow.Subscription() {
                private int next;
                private long demand;
                private boolean terminated;
                private boolean draining;

                @Override
                public void request(long n) {
                    if (terminated) {
                        return;
                    }
                    if (n <= 0) {
                        terminated = true;
                        subscriber.onError(new IllegalArgumentException(
                                "request(n) requires n > 0"));
                        return;
                    }

                    // Avoid long overflow when accumulating demand.
                    demand = Long.MAX_VALUE - demand < n
                            ? Long.MAX_VALUE : demand + n;

                    // Subscriber may request again from inside onNext.
                    if (draining) {
                        return;
                    }
                    draining = true;
                    try {
                        while (!terminated && demand > 0
                                && next < parts.length) {
                            demand--;
                            // Each subscription gets fresh ByteBuffers.
                            byte[] bytes = parts[next++].clone();
                            subscriber.onNext(ByteBuffer.wrap(bytes));
                        }
                        if (!terminated && next == parts.length) {
                            terminated = true;
                            subscriber.onComplete();
                        }
                    } finally {
                        draining = false;
                    }
                }

                @Override
                public void cancel() {
                    terminated = true;
                }
            });
        }
    }

    private static final class RecordingSubscriber
            implements Flow.Subscriber<ByteBuffer> {
        private Flow.Subscription subscription;
        private final ByteArrayOutputStream collected =
                new ByteArrayOutputStream();
        private int chunkCount;

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            subscription.request(1);
        }

        @Override
        public void onNext(ByteBuffer item) {
            byte[] bytes = new byte[item.remaining()];
            item.get(bytes);
            collected.writeBytes(bytes);
            chunkCount++;
            subscription.request(1);
        }

        @Override
        public void onError(Throwable error) {
            System.out.println("error=" +
                    error.getClass().getSimpleName());
        }

        @Override
        public void onComplete() {
            System.out.println("chunks=" + chunkCount);
            System.out.println("text=" +
                    collected.toString(StandardCharsets.UTF_8));
        }
    }
}
```

Compile and run with **JDK 17+** (APIs used are also Java 11-compatible):

```bash
javac FromPublisherDemo.java
java FromPublisherDemo
```

**Exact stdout:**

```text
unknownLength=-1
fixedLength=9
requestMethod=POST
hasBody=true
contentType=text/plain; charset=UTF-8
chunks=2
text=Xin chào
```

**Step by step:**

1. `source` holds **two** internal byte arrays; each `subscribe(...)` creates a fresh `Flow.Subscription`, avoiding reuse of an already-consumed subscription.
2. `unknown.contentLength() == -1` because the one-parameter overload does not know the byte count upfront.
3. `exact.contentLength() == 9` because the exact UTF-8 byte total was provided. This is **not** two items or `"Xin chào".length()`.
4. `request.bodyPublisher().isPresent()` returns `true` because the builder called `POST(exact)`. The request has not been sent; there is no response yet.
5. `RecordingSubscriber` calls `request(1)` in `onSubscribe` and after each `onNext`. The publisher emits one buffer at a time per demand. The collector joins the bytes into `Xin chào` and then receives `onComplete`.
6. Each buffer's bytes are cloned so no reference to an emitted buffer is retained. This also supports generating fresh data on re-subscription.

**Intentional limitation of the example:** `TwoChunkPublisher` runs synchronously and sequentially to demonstrate the protocol and backpressure. It is **not** a complete publisher template for concurrent threads or async I/O sources. In real systems, demand accumulation, signal serialization, source error handling, cancellation, schedulers, and buffer lifecycles must follow Reactive Streams/`Flow`.

## 5. Sending Real Requests

In an application, use a `BodyPublisher` from `fromPublisher` like any other publisher:

```java
HttpClient client = HttpClient.newHttpClient();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.com/upload"))
        .header("Content-Type", "application/octet-stream")
        .POST(BodyPublishers.fromPublisher(source))
        .build();

HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

System.out.println(response.statusCode());
```

This is an **illustrative code snippet placed inside a method that handles/declares `IOException` and `InterruptedException`**, with `source` already defined; it requires imports for `java.net.http.HttpClient`, `HttpResponse`, `HttpRequest`, `URI`, and `StandardCharsets`. It is not a standalone program. When run, this snippet **makes a real network connection**; the result is not fixed because it depends on the API, TLS, authentication, network errors, server state, and publisher contents.

`HttpClient.sendAsync(request, handler)` accepts the same request and returns `CompletableFuture<HttpResponse<T>>`. The **asynchronous nature of the HTTP client** does not automatically make a custom publisher non-blocking or thread-safe. If `publisher.subscribe(...)` or buffer emission performs long blocking work, that can hurt throughput and execution threads; design the architecture accordingly.

## 6. Backpressure: Understanding `request(n)` in the Right Units

In `Flow`, one `onNext(ByteBuffer)` call is **one item**; the item's byte count equals `buffer.remaining()` at handoff time. For example:

```text
Subscriber calls request(1)
Publisher emits buffer A: 4 bytes
Subscriber calls request(1)
Publisher emits buffer B: 5 bytes
Publisher calls onComplete()
Total: 2 items, 9 bytes
```

Do not deduce that `request(9)` asks for 9 bytes. It authorizes up to 9 **items**, which can correspond to vastly different byte volumes depending on individual buffer sizes. Bound both item counts and total bytes held in RAM when designing large pipelines.

**`Flow.Subscription` rules to uphold:**

- Only send `onNext` when positive demand remains unfulfilled.
- `request(n > 0)` **adds** `n` items to demand; it does not reset the remaining allowed count.
- `request(n <= 0)` must terminate the subscription via `onError` with `IllegalArgumentException`.
- When the subscriber calls `cancel()`, the publisher must stop emitting data as soon as feasible and release resources; cancellation does not necessarily lead to `onComplete`.
- `onError` and `onComplete` are **terminal signals**—never mix them, repeat them, or send `onNext` afterward.
- When emitting asynchronously, callbacks to the same subscriber must satisfy `Flow` ordering/serialization constraints; do not let multiple workers invoke `onNext` concurrently without synchronization.

When a publisher emits bytes from a file/network itself, in addition to demand it must handle **partial reads**, EOF, I/O errors, mid-stream cancellation, and closing resources. Do not retain all data in a buffer list if the original goal is low-memory streaming.

## 7. `ByteBuffer` Ownership After `onNext`

A `ByteBuffer` has `position`, `limit`, and `capacity`. When an item is emitted, the HTTP client reads bytes from `position` to `limit` (i.e., `remaining()` bytes), not implicitly from index 0 to `capacity`.

**Illustrative** snippet of a source filling a buffer:

```java
ByteBuffer buffer = ByteBuffer.allocate(64); // Write mode.
buffer.put("hello".getBytes(StandardCharsets.UTF_8));
buffer.flip();                               // Switch to read mode.
subscriber.onNext(buffer);                   // Hand off buffer.
```

This snippet is not standalone; `subscriber` must be a `Flow.Subscriber<? super ByteBuffer>` that has received `onSubscribe` and has valid demand. After calling `onNext(buffer)` to hand it to the HTTP client, **the publisher must not continue accessing or mutating that buffer**. Do not call `clear()` and overwrite the storage while the consumer might still be reading it.

In particular, `ByteBuffer.wrap(byteArray)` **shares the backing byte array** with the buffer. Do not modify the backing array after publishing. To isolate data, allocate a new buffer, copy the array, or use clear lifecycle management to avoid corruption from premature memory reuse.

`ByteBuffer.allocateDirect(...)` can be helpful in certain pipelines, yet it is **not a requirement** of `fromPublisher`. Heap buffers are also valid. Choose heap/direct based on measurement and data source needs, rather than assuming direct is always faster.

A common bug: reading a file into a `ByteBuffer`, calling `flip()` then `onNext`, and then immediately calling `clear()` and reading more into **the same buffer**. That can corrupt the request body because the HTTP client has not finished consuming the earlier data. Use buffers with independent lifecycles or safe coordination.

## 8. Re-Subscribing When the Request Body Must Be Re-Sent

The HTTP client may have to **re-subscribe** to the `BodyPublisher` if a request needs to be re-sent due to authentication, redirects, or appropriate resend mechanisms. Under the `BodyPublisher` contract, **each new subscription must be able to supply the same byte content again** so the request can be resent accurately.

This leads to an important distinction:

| Source | Body resend capability |
| --- | --- |
| Publisher creating fresh `ByteBuffer`s from immutable data on each `subscribe` | Can replay identical content if demand/cancel/errors are implemented properly. |
| Publisher emitting from an already-exhausted, un-reopenable `InputStream` | Cannot replay content without reopening a new source or caching. |
| "Hot" publisher emitting only current events | Subsequent subscribers miss earlier data; unsuitable without a replay mechanism. |
| Publisher reopening a file on each subscribe | Can resend if the file still exists and **content has not changed**; must handle errors. |

With `fromPublisher(...)`, the adapter **does not auto-cache and does not turn a single-read source into a replayable one**. If the source cannot recreate the body, configure the HTTP client/API to restrict resending, store the source where it can be re-read, or pick a more suitable publisher.

Do not assume `java.util.concurrent.SubmissionPublisher` is automatically a publisher capable of replaying past content. It supports asynchronous publishing, but does not guarantee replay for later subscribers. If using it for a request body, carefully evaluate subscribe timing, submit timing, executor lifecycle, backpressure, and retries.

## 9. When Is the Fixed-Length Overload Needed?

For a source whose exact total bytes can be computed **before sending**:

```java
byte[] data = "hello".getBytes(StandardCharsets.UTF_8);
long exactBytes = data.length;

HttpRequest.BodyPublisher body =
        HttpRequest.BodyPublishers.fromPublisher(source, exactBytes);
```

This is an **illustrative snippet**; `source` is only appropriate if it truly emits exact 5 bytes. The `data` variable merely demonstrates how to compute bytes. For UTF-8 data containing Vietnamese text, use the byte length of the encoded data rather than `String` length.

For data whose total byte count is unknown beforehand, use the overload without a length argument:

```java
HttpRequest.BodyPublisher body =
        HttpRequest.BodyPublishers.fromPublisher(source);
// body.contentLength() == -1
```

When the body has an unknown length, transport/framing is chosen by the client according to the active HTTP version. For instance, HTTP/1.1 may use chunked transfer coding, while HTTP/2 uses its own framing mechanism; **do not equate** `unknown length` with always sending a `Transfer-Encoding: chunked` header across all protocols.

### Why Not Pass `0`?

```java
BodyPublishers.fromPublisher(source, 0); // IllegalArgumentException
```

The `long contentLength` overload requires a **positive number**; it must not be used to describe an empty body. If the request has no body, use:

```java
HttpRequest.BodyPublisher body = BodyPublishers.noBody();
```

At the general API level, a `BodyPublisher` can report `contentLength() == 0` for an empty body (e.g., `noBody()`). However, **specifically the `fromPublisher(source, contentLength)` overload** requires a strictly positive length. Do not confuse the two rules.

## 10. Common Mistakes and How to Avoid Them

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Passing `Flow.Publisher<String>` to `fromPublisher` | Type error: the API requires a `ByteBuffer` publisher. | Encode text to UTF-8 bytes and publish `ByteBuffer`s. |
| Counting `String.length()` as `contentLength` | Length mismatch if multi-byte UTF-8 characters exist. | Sum total bytes after encoding. |
| Passing `contentLength=0` to the two-arg overload | `IllegalArgumentException`. | Use `BodyPublishers.noBody()` when sending no payload. |
| Publisher ignoring `request(n)` | Violates backpressure; subscriber may overflow or protocol fails. | Emit only per requested **item** count; manage queues/buffers. |
| Thinking `request(1)` asks for one byte | Wrong unit; one item can hold many bytes. | Distinguish item demand from byte content length. |
| Failing to call `onComplete()` after input ends | HTTP client may wait for request body completion. | Emit exactly one terminal signal when stream finishes. |
| Modifying `ByteBuffer` after `onNext` | Can corrupt bytes currently being transmitted. | Hand off ownership, allocate fresh buffers, or ensure safe lifecycles. |
| Attaching a one-shot source to a retried request | Body on resend lacks or alters data. | Use a replayable publisher with stable data per subscription. |
| Passing publisher without calling `send`/`sendAsync` | Request exists only in memory; nothing sent. | Build `HttpRequest`, then send via `HttpClient`. |
| Thinking `fromPublisher` auto-adds `Content-Type: application/json` | Header is not inferred from publisher type. | Explicitly set `Content-Type` matching payload. |
| Using response body `Flow.Publisher<List<ByteBuffer>>` directly as input | Wrong type for request publisher; opposite directions have different APIs. | Properly adapt/flatten individual `ByteBuffer`s before using as request body. |

## 11. Self-Check

**Question 1:** A `Flow.Publisher<ByteBuffer>` emits 3 buffers of 100, 200, and 50 bytes respectively. If the subscriber calls `request(2)`, at most how many buffers may be emitted? What is the total content length if all are sent?

**Answer:** At most **2 buffer items** before subsequent demand; total body bytes are **350** if all 3 buffers are emitted. `request(2)` does not mean 2 bytes.

**Question 2:** What does `BodyPublishers.fromPublisher(source).contentLength()` return?

**Answer:** `-1`, indicating the length is not known upfront.

**Question 3:** With 9 total bytes across 2 buffers emitted by the source, should you call `fromPublisher(source, 9)` or `fromPublisher(source, 2)`?

**Answer:** `fromPublisher(source, 9)`, because the argument is the **byte count**, not the buffer count.

**Question 4:** Why might a source reading from an already-consumed stream be unsuitable for the HTTP client?

**Answer:** When the HTTP client re-subscribes to resend the request, the source cannot reproduce the same data. A replayable source or appropriate buffering/replay strategy is needed.

**Question 5:** After a publisher calls `onNext(buffer)`, can it immediately call `clear()` and overwrite the same buffer for the next item?

**Answer:** No. The HTTP client may still be reading that data; the publisher must not access/modify a handed-off buffer. Buffers with safe lifecycles are needed.

**Question 6:** Is `BodyPublishers.fromPublisher(source, 0)` valid for sending an empty body?

**Answer:** No. The fixed-length overload requires a **positive** value and throws `IllegalArgumentException` for `0`. Use `BodyPublishers.noBody()`.

**Takeaway:** `BodyPublishers.fromPublisher` bridges `Flow.Publisher<ByteBuffer>` and request bodies in Java 11+. Use the single-parameter overload when total bytes are unknown (`contentLength() == -1`); use the two-parameter overload when you know the **exact positive byte count**. Publishers must respect **demand/backpressure**, **terminal signals**, **`ByteBuffer` lifecycle**, and **replaying identical content on re-subscription**. Building the publisher/request does not mean the request has been sent.

**Official references:** [Oracle Java SE 11 — HttpRequest.BodyPublishers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html); [HttpRequest.BodyPublisher](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublisher.html); [Flow.Subscription](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/Flow.Subscription.html); [Oracle Java SE 25 — HttpRequest.BodyPublisher](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublisher.html).