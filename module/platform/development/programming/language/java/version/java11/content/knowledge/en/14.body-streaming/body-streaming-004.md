# `BodySubscriber` with `Flow.Subscription` in Body Streaming — Java 11+

## Objectives

When downloading a large HTTP response, applications usually **do not want to keep the entire response body in a single `String` or `byte[]`**. The standard Java HTTP Client introduced in Java 11 supports incremental body processing through `HttpResponse.BodySubscriber<T>` and the data-throttling mechanism of `java.util.concurrent.Flow.Subscription`.

This lesson focuses on the **incoming response data stream (download/response body)**, not to be confused with `HttpRequest.BodyPublisher` used to **emit an outgoing request body (upload)**. After this lesson, you will be able to:

- Explain the relationship `BodyHandler` → `BodySubscriber<T>` → `Flow.Subscription` → `CompletionStage<T>`.
- Write the exact signature `onNext(List<ByteBuffer>)` and understand why **`request(1)` does not request one byte**.
- Build a custom `BodySubscriber<Long>` that counts received bytes, handles `onSubscribe/onNext/onError/onComplete`, and completes `getBody()`.
- Use `request(n)` to coordinate demand; cancel via `cancel()` when exceeding a limit while avoiding a hung future.
- Understand the impact of failing to consume the entire response on resources and connection reuse.
- Know when **not** to write a custom subscriber and instead use `BodyHandlers.ofFile/ofInputStream/ofPublisher/fromSubscriber`.

**Version:** `HttpResponse.BodySubscriber`, `Flow.Subscription`, and related `BodyHandlers` APIs have been available since **Java 11** and remain current on newer JDKs. The complete example compiles with `javac --release 11`; no experimental APIs or deprecated constructs are used.

## 1. The big picture: who emits, who receives, who controls the pace?

An HTTP response consists of headers and a body. `HttpClient` receives network data and supplies the body to the subscriber using the `Flow` protocol:

```text
HTTP response server
    |
    | bytes + network/TLS/HTTP framing
    v
Java HttpClient (internal publisher)
    |
    | onSubscribe(Flow.Subscription s)
    | onNext(List<ByteBuffer> buffers) — only per demand
    | onComplete() or onError(Throwable)
    v
HttpResponse.BodySubscriber<T>
    |  request(n) / cancel() on subscription
    |  getBody(): CompletionStage<T>
    v
HttpResponse<T>.body()
```

Separating the three components:

- **`HttpResponse.BodyHandler<T>`** is a *factory* that selects how to handle the body based on `HttpResponse.ResponseInfo` (status, headers, version). It returns a `BodySubscriber<T>` for that response.
- **`HttpResponse.BodySubscriber<T>`** is the **receiver of response bytes**, transforming the data into a result of type `T`: `String`, file, stream, byte count, hash, or a custom business type.
- **`Flow.Subscription`** is the control link between producer and consumer: the subscriber calls `request(n)` to allow `n` more `onNext(...)` calls or `cancel()` to request stopping.

Common point of confusion: an outgoing HTTP **request** has a `BodyPublisher`, while an incoming HTTP **response** has a `BodySubscriber`. Both use `Flow`, but their item types differ.

## 2. Exact signature of `BodySubscriber<T>`

In Java 11:

```java
public static interface HttpResponse.BodySubscriber<T>
        extends Flow.Subscriber<List<ByteBuffer>> {
    CompletionStage<T> getBody();
}
```

This is an **API signature for reading comprehension**, not a standalone declaration to add to your project.

Callbacks that a subscriber must implement:

| Method | When is it called? | What to do |
| --- | --- | --- |
| `onSubscribe(Flow.Subscription s)` | Before any other signals for the subscription | Store subscription; decide initial demand, e.g., `s.request(1)` |
| `onNext(List<ByteBuffer> item)` | Data is available per granted demand | Iterate over the **entire list** of buffers, consume/write/count bytes, then request more if capacity remains |
| `onError(Throwable error)` | The stream encountered an unrecoverable error | Stop processing, report error to future/resources |
| `onComplete()` | The stream ended successfully | Complete the result and clean up resources |
| `getBody()` | Can be called at any time relative to callbacks | Immediately return a `CompletionStage<T>` representing the result; **do not block waiting for the body inside this call** |

### Why does `onNext` receive `List<ByteBuffer>`?

This is a **distinctive characteristic of HTTP responses**:

```java
void onNext(List<ByteBuffer> buffers)
```

A single `onNext` call delivers **a list** of `ByteBuffer`s, not necessarily just one buffer; the number and size of buffers are implementation-defined. Data across sequential lists and sequential buffers within each list represents the response body in exact byte order.

Do not miswrite it as:

```java
// WRONG for HttpResponse.BodySubscriber:
// void onNext(ByteBuffer buffer)
```

The `Flow.Subscriber<ByteBuffer>` signature is used in other contexts, such as a **request `BodyPublisher`**; `HttpResponse.BodySubscriber<T>`, however, is specifically `Flow.Subscriber<List<ByteBuffer>>`.

Per the Java HTTP Client specification, the lists delivered to the subscriber are **unmodifiable**, and the `ByteBuffer`s inside them are **read-only**. Do not call `put(...)` on them or add/remove elements from the list. If you need to process bytes and retain data long-term, copy them into a bounded buffer/storage with clear ownership; do not assume all callbacks execute on the same thread.

## 3. `Flow.Subscription.request(n)`: demand is counted in `onNext` calls

In `onSubscribe`, the subscriber typically grants initial demand:

```java
@Override
public void onSubscribe(Flow.Subscription subscription) {
    this.subscription = subscription;
    subscription.request(1);
}
```

This is an **illustrative snippet inside a subscriber class**, requiring a `Flow.Subscription subscription` field. `request(1)` permits at most **one `onNext(List<ByteBuffer>)` call** within the current demand, **not one byte** and **not one `ByteBuffer`**.

Example:

```text
subscription.request(1)
          |
          v
onNext([ByteBuffer 512 B, ByteBuffer 1024 B])
          |
          | process 1536 B total
          v
subscription.request(1)  // allow the next list
```

Limiting with `request(1)` is **throttling list delivery events**, not a byte quota. The next list may carry a different byte count, so to cap response size you must **count each `buffer.remaining()`**.

Basic rules from `Flow.Subscription`:

- `request(n)` with `n > 0` increases demand. The publisher may emit up to the unfulfilled number of `onNext` signals; a terminal signal may arrive before all demand is consumed.
- `request(0)` or `request(negative n)` is an invalid request: the subscriber will receive `onError(IllegalArgumentException)` per contract.
- `request(Long.MAX_VALUE)` may be treated as effectively **unbounded** demand, unsuitable if you lack an independent resource-limiting mechanism.
- `cancel()` requests stopping on a **best-effort** basis; a few signals may still arrive after calling cancel, and a subsequent `onComplete` or `onError` is **not required**.
- Signals for a single subscription are invoked sequentially, but are **not guaranteed to run on the same thread**; if coordinating with another thread, synchronize appropriately.

**Backpressure differs from rate limiting:** `request(1)` only permits one `List<ByteBuffer>` delivery before asking for more; it does not guarantee the network transmits at most X bytes/sec. To limit bandwidth or CPU usage, you need a rate limiter, bounded queue, scheduling, and appropriate concurrency limits.

## 4. Distinguishing `getBody()` from byte lifecycle

`BodySubscriber<T>.getBody()` returns a `CompletionStage<T>` accessible at any time. **When the future completes depends on the body type**:

- For `T = String`, `byte[]`, total byte count, or a value computed after reading everything: the stage typically completes **after the body has finished being consumed**.
- For `T = InputStream` or another streaming type: the stage **may complete early**, once the stream is ready while bytes continue to be consumed by the caller.

This explains why `HttpResponse<InputStream> response = client.send(request, BodyHandlers.ofInputStream())` can return before the full body is read. In that case, **the caller must read to EOF or close the stream** to manage resources.

In the custom example below, the return type is `Long` (number of bytes received), so `getBody()` returns a `CompletableFuture<Long>` that completes only after `onComplete`, or completes exceptionally on `onError`/quota overflow.

### Do not block inside `getBody()`

Avoid code like:

```java
// DO NOT DO THIS: illustrative anti-pattern.
// getBody() must not block waiting for results from callbacks.
return result.join();
```

Besides having the wrong return type when the method requires `CompletionStage<T>`, blocking synchronously inside `getBody()` can cause a deadlock or prevent the event loop from receiving data to complete the stage.

The right way:

```java
@Override
public CompletionStage<Long> getBody() {
    return result;
}
```

This is a method inside a custom subscriber with an initialized `CompletableFuture<Long> result`. It returns the handle immediately, while callbacks complete the future later.

## 5. Runnable example: counting response bytes and cancelling when exceeding a limit

The program starts a loopback HTTP server on `127.0.0.1` with a random port, returning **3 blocks of 1,024 bytes each** (**3,072 bytes** total). The client uses a custom `BodySubscriber<Long>`:

- Run 1: quota 4,096 bytes; receives the full body and returns `Long = 3072`.
- Run 2: quota 2,048 bytes; the callback detects the limit is exceeded, calls `subscription.cancel()`, and completes the future exceptionally.
- The subscriber explicitly calls `request(1)` **after finishing** each buffer list, avoiding letting the publisher push unbounded signals into its code.

This is a **standalone Java 11+ example**; no Internet access or Maven libraries needed.

**File `BodySubscriberDemo.java`:**

```java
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
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Flow;

public class BodySubscriberDemo {
    private static final class BoundedCounter
            implements HttpResponse.BodySubscriber<Long> {
        private final long maxBytes;
        private final CompletableFuture<Long> result =
                new CompletableFuture<>();
        private Flow.Subscription subscription;
        private long count;

        BoundedCounter(long maxBytes) {
            if (maxBytes < 0) {
                throw new IllegalArgumentException(
                        "maxBytes must be nonnegative");
            }
            this.maxBytes = maxBytes;
        }

        @Override
        public CompletionStage<Long> getBody() {
            return result;
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            subscription.request(1);
        }

        @Override
        public void onNext(List<ByteBuffer> buffers) {
            for (ByteBuffer buffer : buffers) {
                int length = buffer.remaining();
                if (length > maxBytes - count) {
                    subscription.cancel();
                    result.completeExceptionally(
                            new IOException(
                                    "Response exceeds byte limit"));
                    return;
                }
                count += length;
            }
            subscription.request(1);
        }

        @Override
        public void onError(Throwable error) {
            result.completeExceptionally(error);
        }

        @Override
        public void onComplete() {
            result.complete(count);
        }
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/data", exchange -> {
            byte[] block = new byte[1024];
            exchange.getResponseHeaders().set(
                    "Content-Type", "application/octet-stream");
            exchange.sendResponseHeaders(
                    200, 3L * block.length);
            try (OutputStream out =
                    exchange.getResponseBody()) {
                for (int i = 0; i < 3; i++) {
                    out.write(block);
                }
            }
        });
        server.start();

        try {
            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(3))
                    .build();
            URI uri = URI.create(
                    "http://127.0.0.1:"
                            + server.getAddress().getPort()
                            + "/data");
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(10))
                    .GET()
                    .build();

            HttpResponse<Long> accepted = client.send(
                    request, info -> new BoundedCounter(4096));
            System.out.println(
                    "status=" + accepted.statusCode());
            System.out.println("bytes=" + accepted.body());

            boolean rejected = false;
            try {
                client.send(
                        request,
                        info -> new BoundedCounter(2048));
            } catch (IOException ex) {
                rejected = true;
            }
            System.out.println(
                    "overLimitRejected=" + rejected);
        } finally {
            server.stop(0);
        }
    }
}
```

### Compile and run commands

Save the code as `BodySubscriberDemo.java`:

```bash
javac -encoding UTF-8 BodySubscriberDemo.java
java BodySubscriberDemo
```

When using a newer JDK and verifying Java 11 source/API compatibility:

```bash
javac --release 11 -encoding UTF-8 BodySubscriberDemo.java
java BodySubscriberDemo
```

**Stdout verified by actually compiling with `--release 11` and running:**

```text
status=200
bytes=3072
overLimitRejected=true
```

`HttpServer` is an HTTP server utility bundled with the JDK in the `jdk.httpserver` module, used to build a local fixture; in a restricted module environment, ensure the module is available. The two invocations may use different connections; **stdout is not proof of connection reuse**.

### Why is this code noteworthy?

**(1) Each response gets its own subscriber.** The handler `info -> new BoundedCounter(...)` creates a fresh subscriber per request. Do not share an already-completed `BoundedCounter` across multiple responses: counter, future, and subscription must belong to a single response lifecycle.

**(2) `onNext` counts bytes without copying.** `buffer.remaining()` returns the remaining byte count in the buffer. When you only need to count received data, no `byte[]` holding the whole body is needed; no buffer position updates or writes are necessary.

**(3) Quota is checked before adding.** The condition `length > maxBytes - count` prevents exceeding the budget and also avoids unnecessary integer overflow. With `count <= maxBytes` as a class invariant, the subtraction is safe.

**(4) Every buffer in a list is counted.** Do not use `buffers.size()` as the byte count; that is the **number of `ByteBuffer`s**, while `request(1)` grants a single `onNext` containing the whole list.

**(5) `onComplete` marks success.** `result.complete(count)` reports that the entire body was received and checked; do not mistake receiving HTTP status `200` as sufficient to conclude the body is valid.

**(6) Exceeding the quota is a body-reception failure.** The HTTP server may still return **status 200**, yet the client rejects the payload because it exceeds its own limit. In the test, `client.send(...)` throws `IOException`; `rejected` becomes `true`. This is the difference between **HTTP status** and **body-processing outcome**.

**(7) `cancel()` does not automatically complete the future.** The code both calls `cancel()` and `result.completeExceptionally(...)`. Flow is not required to emit `onError` or `onComplete` after cancellation, so if you only cancel and wait for a terminal callback, `getBody()`'s future can hang.

**(8) The connection may be affected.** When cancelling before reading the full response, the underlying HTTP/1.1 connection may have to be closed; with HTTP/2, the stream may be reset depending on implementation/protocol. **Do not assume the connection remains reusable after cancellation.**

**(9) Minimal pattern with a single responsibility.** The example subscriber focuses on quota/counting. In a system with a complex lifecycle, you need terminal state tracking, idempotent cancellation, protection against late callbacks, and consistent error/resource-closing policies. Do not use this minimal prototype directly as a foundation for a reactive framework without testing race conditions.

## 6. Signal ordering and lifecycle of a subscription

A successful reception typically follows this sequence:

```text
onSubscribe(s)
    s.request(1)
onNext([buffer(s)])
    process data
    s.request(1)
onNext([buffer(s)])
    process data
    s.request(1)
...
onComplete()
    result.complete(value)
```

Errors can arrive as:

```text
onSubscribe(s)
    s.request(1)
onNext([buffer(s)])
    ...
onError(ex)
    result.completeExceptionally(ex)
```

Or the subscriber **actively rejects**:

```text
onSubscribe(s)
    s.request(1)
onNext([buffer(s) exceeding limit])
    s.cancel()
    result.completeExceptionally(quotaError)
    // Do not wait for a subsequent onComplete/onError!
```

Per the `Flow.Subscriber` contract, callbacks for a **single subscription** are invoked sequentially, `onSubscribe` comes first, and `onComplete` or `onError` marks the terminal state of an uncancelled stream. However, application code must not assume:

- Callbacks run on the UI thread, main thread, or the same worker thread across all invocations.
- Every `onNext` has exactly one `ByteBuffer`.
- `request(1)` bounds byte size or guarantees timing of the next reception.
- Calling `cancel()` will cause a subsequent `onComplete` or `onError`.
- No more callbacks will occur after `cancel()`; cancellation is best-effort.
- `getBody().join()` can be safely called directly inside a callback without risk of blocking the processing thread.

**Note:** the subscriber uses a completed `CompletableFuture` to represent error/success state. In production designs, you can also maintain a terminal/cancelled flag to ignore late-arriving signals and avoid issuing `request` after cancellation.

## 7. Comparing three options: custom `BodySubscriber`, adapter, or built-in handler

Not every case requires implementing `BodySubscriber<T>` directly.

| Purpose | Preferred approach | Notes |
| --- | --- | --- |
| Small body, want a String | `BodyHandlers.ofString(UTF_8)` | Reads whole body into String; simple, uses RAM proportional to data |
| Large body, save to file | `BodyHandlers.ofFile(path)` | Avoids accumulating all bytes on heap |
| Read body incrementally as a stream | `BodyHandlers.ofInputStream()` | Response may be ready before EOF; must read/close stream |
| Receive `Flow.Publisher<List<ByteBuffer>>` | `BodyHandlers.ofPublisher()` | Application subscriber subscribes **once**; must drain/cancel |
| Already have `Flow.Subscriber<List<ByteBuffer>>` | `BodyHandlers.fromSubscriber(...)` | Adapter for existing subscriber; avoids implementing `getBody` manually |
| Need custom result `T` and exact demand control | Implement `BodySubscriber<T>` directly | Must handle stage, Flow, cancel, errors, and resources |

### The `fromSubscriber` adapter reduces boilerplate

Java 11 provides:

```java
HttpResponse.BodyHandler<Void> handler =
        HttpResponse.BodyHandlers.fromSubscriber(mySubscriber);
```

This is an **illustrative** snippet where `mySubscriber` is an existing `Flow.Subscriber<? super List<ByteBuffer>>`. The subscriber receives all body signals; `HttpResponse.body()` has type `Void`. If you need a result of type `T`, there is an overload accepting a `finisher` to compute the result after `onComplete`:

```java
HttpResponse.BodyHandler<Long> handler =
        HttpResponse.BodyHandlers.fromSubscriber(
                myCounterSubscriber, CounterSubscriber::getCount);
```

This is a **structural illustration**, where `CounterSubscriber` and `getCount` are a class/method you **must define yourself**; they are not built-in JDK APIs. Do not copy these two snippets as standalone programs. When a subscriber already uses `Flow` properly, the adapter makes wiring it to the HTTP client convenient.

### `ofPublisher()` for external reactive handling

`BodyHandlers.ofPublisher()` returns:

```java
HttpResponse<Flow.Publisher<List<ByteBuffer>>> response =
        client.send(
                request,
                HttpResponse.BodyHandlers.ofPublisher());
```

This is an illustrative snippet requiring `client`/`request` and checked-exception handling. Characteristics:

- Once headers arrive, `HttpResponse` may be returned **before the body is completely consumed**.
- You must subscribe **exactly once** to `response.body()`; a subsequent subscription is not a second download of the body.
- The subscribing side must **request sufficient demand** until `onComplete/onError`, or `cancel` when truly stopping.
- If you neither subscribe nor request data, HTTP exchange resources may remain retained.
- Do not cast the result directly to `String` thinking the publisher automatically collected/decoded the full content.

**Key distinction:** `HttpRequest.BodyPublisher` (upload) has items of type `ByteBuffer`; whereas the publisher returned by `HttpResponse.BodyHandlers.ofPublisher()` has items of type `List<ByteBuffer>` (download).

## 8. Buffers, data processing, and resource limits

### `ByteBuffer` immutability per response-receiving contract

`ByteBuffer`s received via `BodySubscriber` are read-only; you can still read with `remaining()`, `get()`, and `asReadOnlyBuffer()`. If you want to hash, decode, or write to a file:

- Iterate through all buffers in the `onNext` list in exact order.
- If you need to read a buffer without mutating its `position`, use a view copy via `asReadOnlyBuffer()` (a view sharing bytes with independent position/limit).
- Do not call `buffer.array()` unless you are certain the buffer has an accessible backing array; direct/read-only buffers may not expose an array.
- When retaining bytes beyond the callback, manage ownership/copying explicitly alongside quotas and bounded queues.
- When decoding UTF-8 across chunks, **do not run standalone `new String(chunk)` per chunk** if a code point could split across two chunks. Use `CharsetDecoder` or an appropriate streaming API.

### Avoid long blocking work inside `onNext`

A custom subscriber may be responsible for fast per-chunk processing, but callbacks may run on an executor/thread managed by `HttpClient`. If every `onNext` performs long blocking I/O, waits on external locks, or runs heavy CPU computation, processing threads can stall and impact other requests.

An advanced strategy:

1. Create a **bounded** queue for file-writing/processing tasks.
2. On `onNext`, safely transfer data into the queue without letting the queue grow unbounded.
3. Call `request(1)` only after capacity is available to process more, or from the worker after draining the queue, synchronized properly.
4. On error, fail the future, cancel the subscription, and close resources.
5. On EOF, ensure written data is flushed completely **before** completing the business result.

Calling `request(1)` helps **throttle the number of pending signal requests**, yet if you accumulate all bytes into an `ArrayList<byte[]>`, memory still grows with the entire body. Backpressure is not a substitute for byte quotas or finite memory policies.

### Oversized or untrusted data

Even if a `Content-Length` header declares 1 MiB, the receiver still needs to count **actually received** bytes. The header may be missing, untrusted for external inputs, or the stream may fail. In the example, the subscriber **does not just read the header** but enforces the limit per buffer.

When exceeding the quota:

- Report a clear error: what the byte limit was, what data type, and which API must handle it.
- Call `cancel()` to request stopping further reception; **do not** merely stop calling `request` and leave the future pending forever.
- Complete the result exceptionally; do not announce a download as "completed" when only a partial body arrived.
- Close temporary files, delete corrupted partials, and log appropriately while avoiding logging sensitive payloads.
- If the response body is an `InputStream`, choosing between draining to attempt connection reuse or closing early must be based on size, security, and budget; **do not drain unboundedly** just to keep keep-alive.

## 9. Failure modes and practical handling

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Writing `onNext(ByteBuffer)` | Does not match `BodySubscriber<T>` signature | Use `onNext(List<ByteBuffer>)` |
| Thinking `request(1)` is 1 byte | Wrong budget and pacing | It permits 1 `onNext` call, which may hold many buffers/bytes |
| Thinking `request(0)` means "pause" | Raises `IllegalArgumentException` | Do not request more when unready; when ready, call `request(n > 0)` |
| Counting `buffers.size()` for bytes | Counts number of `ByteBuffer`s, not bytes | Sum `buffer.remaining()` across each buffer |
| Completing the future only in `onComplete`, then calling `cancel` on error | May hang `getBody()` forever | Call `completeExceptionally` even when cancelling |
| Not handling `onError` | Future never propagates failure properly | Complete the stage exceptionally and clean up resources |
| Calling `getBody().join()` inside `getBody()` | Deadlock/callback blocking/wrong return type | Return `CompletionStage<T>` immediately |
| Not calling `request` in `onSubscribe` | May never receive `onNext` data | Request appropriate demand or intentionally stop/cancel |
| Calling `request(Long.MAX_VALUE)` while accumulating all bytes | OOM on large responses | Use bounded buffers/queues/quotas |
| Not checking status/headers when needed | May needlessly download large error bodies | Use `BodyHandler(ResponseInfo)` to decide how to receive |
| Mutating `ByteBuffer`s supplied by HttpClient | Violates read-only contract | Read only; copy/view when needed |
| Calling `buffer.array()` on direct/read-only buffers | May throw `UnsupportedOperationException`/`ReadOnlyBufferException` | Read bytes via buffer APIs |
| Not subscribing to `BodyHandlers.ofPublisher()` | Response may hold unreleased resources | Subscribe once and drain/cancel |
| Treating `cancel` as guaranteeing immediate stream termination | Incorrect: cancel is best-effort | Manage terminal state/future/resources independently |
| Thinking connections are always reused after cancel | May be closed or stream-reset | Weigh discarding body vs. keeping connection; measure in practice |
| Reusing one subscriber across multiple responses | Futures and subscriptions collide | Create a new instance per response |
| Confusing upload and download bodies | Wrong API configuration | Upload uses `BodyPublisher`; download uses `BodySubscriber/BodyHandler` |

## 10. Practice questions and exercises

**Exercise 1 — Flow demand.** A subscriber calls `request(1)`; the arriving `onNext` contains 3 `ByteBuffer`s with `remaining()` values of 100, 300, and 500 bytes respectively. Total bytes? **900 bytes**. Number of `onNext` calls consumed? **1**. Obtaining the next batch requires requesting new demand.

**Exercise 2 — Detecting quota overflow.** Quota is 2,048 bytes; before the callback `count = 2,000`, and the next buffer is 60 bytes long. What happens? **Do not add to 2,060 and let it pass**; since `60 > 2048 - 2000`, cancel and complete exceptionally.

**Exercise 3 — Generic types.** Why does `BodySubscriber<Long>` have `getBody(): CompletionStage<Long>` while `onNext` still takes `List<ByteBuffer>`? Because `Long` describes the **final result type**, whereas the incoming event stream of an HTTP response is always lists of byte buffers.

**Exercise 4 — File downloads.** If you only need to download a large response to a file, what should you prefer over writing a custom subscriber? **`BodyHandlers.ofFile(path)`**, combined with client/server quota enforcement if the source is untrusted.

**Exercise 5 — Cancellation.** Why should you not wait solely for `onError` to complete `CompletableFuture` after `subscription.cancel()`? Because cancel is best-effort and a terminal callback is not guaranteed. Complete the future yourself in an error/cancelled state.

**Exercise 6 — Streaming responses.** If `BodyHandlers.ofInputStream()` returns a response with headers ready, but the caller has not read to EOF yet, is the body finished? **Not necessarily**. The caller must process the stream and close/read it to completion.

**Exercise 7 — Code upgrade.** Update `BoundedCounter` to include an explicit terminal flag and ignore late `onNext` calls after cancellation; write tests for an empty response, 1 byte, exact quota, and over-quota. Verify that `getBody()` always completes either normally or exceptionally.

**Exercise 8 — Receiving Unicode data.** Design a subscriber that computes SHA-256 or decodes UTF-8 with `CharsetDecoder` across multiple `List<ByteBuffer>` batches. Why not decode each buffer independently into a string? Because a UTF-8 character can span a chunk boundary.

### Checklist when writing a new `BodySubscriber`

1. Did you use `Flow.Subscriber<List<ByteBuffer>>` properly without confusing it with a request publisher?
2. Does `getBody()` return `CompletionStage<T>` immediately even before the body finishes arriving?
3. Does `onSubscribe` store the subscription and grant appropriate positive demand?
4. Does `onNext` process **every ByteBuffer** in order and only request more when ready?
5. Are there byte quotas and queue/concurrency limits, avoiding retaining the whole body unnecessarily?
6. Do `onError`, `onComplete`, and the cancel branch complete the future properly without hanging?
7. Are resources cleaned up, late callbacks guarded against, and race conditions handled when hardening for production?
8. Are HTTP statuses, errors, timeouts, and connection reuse handled appropriately for the use case?
9. Did you prefer built-in handlers/subscribers when customization is unnecessary?
10. Do examples and code use **current** APIs compatible with the product's minimum JDK?

## Official documentation

- [Oracle Java SE 11 — HttpResponse.BodySubscriber](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscriber.html): `Flow.Subscriber<List<ByteBuffer>>`, `getBody()`, read-only buffers, resources, and cancellation.
- [Oracle Java SE 25 — HttpResponse.BodySubscriber](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscriber.html): API contract continuing to apply in modern JDKs.
- [Oracle Java SE 11 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): `ofFile`, `ofInputStream`, `ofPublisher`, `fromSubscriber`.
- [Oracle Java SE 25 — HttpResponse.BodySubscribers](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html): standard subscribers and adapters.
- [Oracle Java SE 11 — Flow.Subscription](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/Flow.Subscription.html): `request(n)`, item-based demand, `cancel()` best-effort.
- [Oracle Java SE 25 — Flow.Subscriber](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Flow.Subscriber.html): signal ordering of `onSubscribe/onNext/onError/onComplete`.
- [OpenJDK JEP 321 — HTTP Client (Standard)](https://openjdk.org/jeps/321): Standard Java HTTP Client since Java 11.

**Conclusion:** `BodySubscriber<T>` defines how to **receive** a response body into a value of type `T`, while `Flow.Subscription` controls **demand and cancellation**. Issuing `request(1)` throttles **one `List<ByteBuffer>` delivery**, not one byte or a bandwidth rate limit; safely handling large bodies requires byte quotas, resource bounds, future completion on every path, and proper connection management.
