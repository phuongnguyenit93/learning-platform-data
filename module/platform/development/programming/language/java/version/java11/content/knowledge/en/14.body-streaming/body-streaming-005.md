# `request(n)`, `cancel()`, `onNext()`, `onError()`, and `onComplete()` in Java 11 Body Streaming

## 1. Lesson objectives

When an HTTP client receives a large response, you do not always want to buffer the entire content into a `String` or `byte[]`. In **Java 11**, the `java.net.http` module supports streaming response bodies based on the **Reactive Streams** model standardized in `java.util.concurrent.Flow`. That model consists of a publisher (emitter), a subscriber (receiver), and a subscription (the link between them).

Five core operations/signals in this lesson:

- **`request(long n)`**: the subscriber asks to receive at most `n` additional *items* (`onNext` calls), forming the **demand/backpressure** mechanism.
- **`cancel()`**: the subscriber declares it no longer wants to continue receiving data; the publisher attempts to stop emitting and release resources.
- **`onNext(T item)`**: the publisher delivers a data item to the subscriber when demand exists.
- **`onError(Throwable error)`**: the publisher reports an unrecoverable error; this is a **terminal signal**.
- **`onComplete()`**: the publisher signals it has finished emitting all data normally; also a **terminal signal**.

One more foundational callback cannot be skipped: **`onSubscribe(Flow.Subscription)`** — the subscriber receives the subscription **before** any data, error, or completion callbacks and typically calls `request(n)` here.

**Specific to HTTP responses:** `HttpResponse.BodySubscriber<T>` extends `Flow.Subscriber<List<ByteBuffer>>`, meaning **each `onNext` carries a `List<ByteBuffer>`**, not a single byte or a single `ByteBuffer`. Therefore, `request(1)` permits receiving *one buffer list*, **not** one byte.

This knowledge still applies on modern JDKs; standalone examples use Java 11. Do not rely on APIs introduced only in newer JDKs, and do not equate Flow backpressure with exact memory limits or HTTP timeouts.

## 2. Three components of `Flow`

| Component | Java 11 API | Responsibility |
| --- | --- | --- |
| Publisher | `Flow.Publisher<T>` | Allows subscribers to register via `subscribe(...)`; emits items and terminal signals |
| Subscriber | `Flow.Subscriber<T>` | Receives `onSubscribe`, `onNext`, `onError`, `onComplete`; decides how fast to demand more |
| Subscription | `Flow.Subscription` | Links each subscriber to the publisher; provides `request(long)` and `cancel()` |

A subscription is an individual contract between one subscriber and a publisher. The subscriber must retain the subscription reference provided by `onSubscribe` to call `request` or `cancel`; never fabricate a fake subscription to control a real HTTP client.

For **`HttpClient` response bodies**, the HTTP client acts as the publisher of response bytes; a custom `HttpResponse.BodySubscriber<T>` is the receiver. In each `onNext`, you receive an **unmodifiable list of read-only `ByteBuffer`s** per the Java 11 implementation note. Lists and buffers are delivered in exact response byte order.

For **outgoing request bodies**, `HttpRequest.BodyPublisher` is a **publisher of `ByteBuffer`**, and the HTTP client is the subscriber receiving bytes to transmit over the network. Both directions follow Flow, yet **their item types differ**:

| Data flow | Involved Publisher/Subscriber | Type per `onNext` |
| --- | --- | --- |
| Sending HTTP request body | `HttpRequest.BodyPublisher` → HTTP client | `ByteBuffer` |
| Receiving HTTP response body | HTTP client → `HttpResponse.BodySubscriber<T>` | `List<ByteBuffer>` |
| `SubmissionPublisher<T>` in Flow learning examples | `SubmissionPublisher<T>` → custom subscriber | `T` of your choice |

**Do not use `BodyPublisher` and `BodySubscriber` interchangeably**: the former emits a request body, while the latter receives a response body.

## 3. Standard event cycle

Event flow of a normal subscription:

```text
Publisher                         Subscriber
    |                                 |
    |------ onSubscribe(sub) -------->|
    |                                 |---- sub.request(n) ---->|
    |------ onNext(item 1) ---------->|
    |------ onNext(item 2) ---------->|
    |            ...                  |---- sub.request(m) ---->|
    |------ onNext(item ...) -------->|
    |------ onComplete() ------------>|
    |                                 |
    |  Finished: no further signals
```

If an unrecoverable error occurs, `onError(Throwable)` replaces `onComplete()`:

```text
onSubscribe → onNext* → onError(error)
```

When the subscriber actively cancels:

```text
onSubscribe → onNext* → cancel()
           → [publisher attempts to stop]
           → onComplete or onError is not guaranteed
```

**Important invariants per `Flow.Subscriber`:**

1. `onSubscribe` is invoked before any other callback methods on that subscription.
2. Callback invocations to a subscriber within **one subscription** occur sequentially; do not assume they always run on the same thread.
3. `onComplete` and `onError` are **two distinct terminal forms**. After either signal, that subscription must not invoke further callbacks.
4. `onError` is not a signal for "HTTP status 4xx/5xx". HTTP 404 can still deliver a body normally and terminate with `onComplete`. Check the status code separately.
5. `cancel()` does not necessarily emit a terminal signal; waiting forever for `onComplete` after `cancel()` can hang your workflow.

Do not write `onNext` callbacks with long-blocking logic, synchronous network calls, or unbounded memory accumulation while ignoring backpressure and resources.

## 4. `request(long n)`: controlling demand

`Flow.Subscription.request(n)` **adds** `n` to the subscription's unfulfilled demand. Each successful `onNext` consumes one unit of demand; the publisher may emit `onNext` items up to the remaining demand (though fewer may arrive if the subscription terminates).

Example subscriber call:

```java
subscription.request(1);
```

It says: "I am ready to receive **one more item**." Upon receiving `onNext`, the subscriber can process the item and then call:

```java
@Override
public void onNext(List<ByteBuffer> buffers) {
    for (ByteBuffer buffer : buffers) {
        process(buffer);
    }
    subscription.request(1);
}
```

This is an **illustrative excerpt**, requiring a class with a `Flow.Subscription subscription` field and a `process(ByteBuffer)` method. Meaning: request a new **batch** after finishing the current batch.

### 4.1. `n` is an item count, not a byte count

With `HttpResponse.BodySubscriber`, one item is a `List<ByteBuffer>` that may contain multiple buffers, each holding many bytes. Therefore:

- `request(1)` means requesting **one more `onNext(List<ByteBuffer>)`**.
- `request(3)` permits at most **three more `onNext`** calls.
- `request(Long.MAX_VALUE)` may be treated as **effectively unbounded** demand.
- `request(n)` does not request exactly `n` bytes, does not guarantee the list contains `n` buffers, and does not dictate the byte size of a batch.

For instance, a 1 MiB response may be delivered in different numbers of batches depending on the HTTP client, network, protocol, and backpressure behavior. Never build business logic depending on the count of `onNext` calls or buffers per list unless your application contract defines them.

### 4.2. `request(0)` and `request(-1)` are invalid

Per the Java 11 `Flow.Subscription` contract, calling `request(n)` with **`n <= 0`** triggers an `onError` signal with `IllegalArgumentException`; this is a **demand protocol violation**, not a way to poll "am I idle?".

**Do not use:**

```java
subscription.request(0);   // Invalid.
subscription.request(-10); // Invalid.
```

If the subscriber cannot process more right now, **simply do not request more**. If you no longer need data, call `cancel()`. When designing a demand window, compute values so the argument passed to `request` is always positive; demand accumulates and reaching `Long.MAX_VALUE` is treated as effectively unbounded.

### 4.3. Demand is not an absolute memory cap

`request(1)` helps regulate emission pacing, yet **does not guarantee only one byte sits on the heap**. A single `List<ByteBuffer>` item can be large, the publisher/HTTP client itself has buffers, and your callback might accumulate other data.

Controlling memory also requires:

- Not collecting the entire response into a `ByteArrayOutputStream` or `List` when bodies can be large.
- Capping total bytes processed, record sizes, concurrent requests, and pending work.
- Stopping/cancelling if limits are exceeded according to a defined policy.
- Measuring actual heap usage and backpressure under representative load.

## 5. `onNext(T item)`: receiving and processing data

For HTTP responses, the callback takes the form:

```java
@Override
public void onNext(List<ByteBuffer> buffers) {
    for (ByteBuffer buffer : buffers) {
        while (buffer.hasRemaining()) {
            byte value = buffer.get();
            // Process each byte; if forwarding elsewhere,
            // store data safely before the callback returns.
        }
    }
    subscription.request(1);
}
```

This is an **excerpt**, not a standalone runnable class. Reading with `get()` advances that buffer's `position`; because Java 11 `BodySubscriber` receives **read-only** buffers (non-writable), you can still read and advance the read position per the `ByteBuffer` contract. If you need to preserve the original position state, call `buffer.duplicate()` to create a view with independent `position/limit`.

**Notes for binary and text data:**

- Data arrives in **multiple chunks**; a UTF-8 sequence can split across bytes of the same Unicode code point. Do not decode each `ByteBuffer` independently as a standalone string and concatenate; use a stateful `CharsetDecoder`, or `BodyHandlers.ofString`/`fromLineSubscriber` when appropriate.
- If queueing buffers for asynchronous processing, enforce queue bounds/backpressure and explicit data ownership policies. Do not arbitrarily hold references across mutable sources or mutate positions/lifetimes.
- `ByteBuffer.remaining()` is the count of **unread bytes** in the current buffer. Summing `remaining()` before reading is a fast way to count bytes, though not an automatic cap check; check for overflow on untrusted inputs.
- When writing to files, databases, or slow sinks, issue demand based on when **the sink has safely consumed** data, rather than blindly calling `request(Long.MAX_VALUE)` in `onSubscribe`.

### 5.1. What if item processing fails?

Do not assume that `throw`ing out of `onNext` safely turns into `onError`. The `Flow.Subscriber` Javadoc notes that behavior may be unspecified if callbacks throw exceptions, and it may cause the subscription to be cancelled. Explicitly handle:

1. Catch processing logic errors inside the callback.
2. Record the failure in the application's result state.
3. **`cancel()`** the subscription if unable to continue.
4. Stop issuing further requests after failure or cancellation.
5. Close application-owned sources/sinks and report the error to the caller.

`onError` is a signal from the **publisher/subscription**; failures in the subscriber's own processing should be managed cleanly instead of calling `onError` directly as if the publisher emitted the error.

## 6. `onError(Throwable)`: failure path

`onError` reports that the stream cannot complete normally. Practical causes include body-read I/O errors, protocol errors, or invalid demand (`request(0)`). This callback is **terminal** for that subscription.

Handling pattern:

```java
@Override
public void onError(Throwable error) {
    result.completeExceptionally(error);
    closeOwnedSink();
}
```

This is an **excerpt**; `result` is assumed to be an application `CompletableFuture` and `closeOwnedSink()` is an application-implemented cleanup method. Never let `onError` itself throw an exception: the `Flow.Subscriber` contract leaves behavior **undefined** if `onError` throws.

Distinguish:

- **Network/transport error**: can lead to `onError`.
- **HTTP 404/500**: still an HTTP response with a status code, potentially with a full body and normal `onComplete`; non-2xx status does **not automatically** equal `onError`.
- **Sink logic error**: may require cancelling the subscription and failing the application's future; do not wait indefinitely for a publisher signal after cancelling.

Application-level retry policies must account for idempotency, deadlines, whether the server already processed the request, and the error cause. `onError` does not automatically guarantee safe retries.

## 7. `onComplete()`: normal end of body reception

`onComplete()` indicates the publisher has **finished emitting all data for the subscription** normally. For response bodies, this is the right point to finalize checksums, verify received byte counts, flush/close sinks, and complete the subscriber's result if the application needed the whole body.

```java
@Override
public void onComplete() {
    result.complete(totalBytes);
}
```

This is an **excerpt** requiring `CompletableFuture<Long> result` and `long totalBytes`. Do not expect further `onNext` calls after receiving `onComplete`.

However, distinguish carefully:

1. `onComplete()` on the **body stream** does not mean the server returned a 2xx status. HTTP status must be checked separately.
2. `onComplete()` does not guarantee your sink is durable on disk if buffers still need flushing or transactions remain uncommitted.
3. With `BodySubscriber<T>`, `getBody()` provides a `CompletionStage<T>`; when that stage completes depends on `T`. If `T` is a fully collected value, it typically completes after receiving everything; if `T` is a streaming type like `InputStream`, the stage can complete **before all body bytes have been read**.
4. With `BodyHandlers.ofPublisher()`, the response may be returned after headers while the body continues streaming; the caller must subscribe to the returned publisher and consume/cancel properly.

Therefore, do not infer from a single signal that "all HTTP resources, business logic, and files are complete" without checking the API contract and the actual sink.

## 8. `cancel()`: cancelling and releasing resources

`Flow.Subscription.cancel()` asks the publisher to **eventually stop sending signals** to the subscriber. This is a **best-effort** mechanism; the Java 11 Javadoc explicitly states:

- Additional signals may still reach the subscriber after calling `cancel()`.
- A cancelled subscription is **not required** to emit `onComplete` or `onError`.
- `cancel()` must not be interpreted as "once called, all I/O has definitely stopped immediately".
- For HTTP response bodies, cancelling before reading everything can **close the underlying HTTP connection** and reduce connection reuse, depending on protocol version and implementation.

When to cancel:

- The user aborts the download.
- The application exceeds a byte/record limit and wants no more data.
- The sink failed and cannot continue processing.
- A business deadline expires and the body is no longer needed.

When to **keep requesting until EOF**: if the response body should be read in full and the application can process it safely, continue granting demand until `onComplete` or `onError`. This generally lets the HTTP client release resources cleanly and have the opportunity to reuse the connection.

**Do not write:**

```java
subscription.cancel();
completionFuture.join(); // Can hang if completed only in onComplete/onError.
```

This is an **illustrative anti-pattern**, assuming `completionFuture` completes only in terminal callbacks. If the subscriber actively cancels, **complete the application's cancelled state yourself** via your own mechanism (e.g., consumer future, cancellation token, cleanup callback) per business contract; do not rely on a terminal signal arriving after cancellation.

`cancel()` is not equivalent to `HttpClient.close()`, does not necessarily cancel other requests using the client, and does not replace closing files/sockets/sinks **created by the application**.

## 9. Standalone Java 11 program: batch-by-batch backpressure

This program uses `SubmissionPublisher<List<ByteBuffer>>` to simulate the **shape of HTTP response body data** without **making network calls**. The subscriber requests only **one batch at a time**, receives two batches, counts total bytes, and waits for `onComplete()`. This demonstrates real Flow callbacks with no HTTP server dependency.

Create file **`FlowBodyStreamingDemo.java`**:

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;

public class FlowBodyStreamingDemo {

    static final class CountingSubscriber
            implements Flow.Subscriber<List<ByteBuffer>> {
        private Flow.Subscription subscription;
        private long bytes;
        private int batches;
        private final CompletableFuture<Long> done =
                new CompletableFuture<>();

        @Override
        public void onSubscribe(Flow.Subscription sub) {
            subscription = sub;
            System.out.println("onSubscribe: request(1)");
            sub.request(1);
        }

        @Override
        public void onNext(List<ByteBuffer> buffers) {
            long batchBytes = 0;
            for (ByteBuffer buffer : buffers) {
                batchBytes += buffer.remaining();
            }
            batches++;
            bytes += batchBytes;
            System.out.println("onNext: batch " + batches
                    + ", bytes=" + batchBytes);

            // Request the next batch only after processing this one.
            subscription.request(1);
        }

        @Override
        public void onError(Throwable error) {
            done.completeExceptionally(error);
        }

        @Override
        public void onComplete() {
            System.out.println("onComplete");
            done.complete(bytes);
        }

        long awaitBytes() {
            return done.join();
        }

        int batchCount() {
            return batches;
        }

        long totalBytes() {
            return bytes;
        }
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        try (SubmissionPublisher<List<ByteBuffer>> publisher =
                new SubmissionPublisher<>(executor, 8)) {
            CountingSubscriber subscriber = new CountingSubscriber();
            publisher.subscribe(subscriber);

            publisher.submit(List.of(
                    ByteBuffer.wrap(
                            "Hi".getBytes(StandardCharsets.UTF_8)),
                    ByteBuffer.wrap(
                            "!".getBytes(StandardCharsets.UTF_8))));
            publisher.submit(List.of(
                    ByteBuffer.wrap(
                            "Java".getBytes(StandardCharsets.UTF_8))));
            publisher.close();

            long received = subscriber.awaitBytes();
            System.out.println("Summary: batches="
                    + subscriber.batchCount()
                    + ", bytes=" + received);
        } finally {
            executor.shutdown();
        }
    }
}
```

Compile and run with **JDK 11**:

```bash
javac --release 11 -encoding UTF-8 FlowBodyStreamingDemo.java
java FlowBodyStreamingDemo
```

**Deterministic output matching the emitted batches:**

```text
onSubscribe: request(1)
onNext: batch 1, bytes=3
onNext: batch 2, bytes=4
onComplete
Summary: batches=2, bytes=7
```

**Output explanation:**

- `onSubscribe` receives the subscription and requests **1 item**.
- Batch 1 contains **two `ByteBuffer`s**, `"Hi"` (2 ASCII bytes) and `"!"` (1 byte): **one** `onNext` call, yet 3 bytes total.
- The subscriber processes batch 1 and issues `request(1)` again; batch 2 contains `"Java"` (4 bytes).
- Once the publisher calls `close()`, all submitted data is processed and the publisher delivers `onComplete`.
- `awaitBytes()` waits for the application's `CompletableFuture` completed upon `onComplete`; result is 7 bytes across 2 batches.
- A single-threaded executor is used to make ordering easy to follow. `Flow` callbacks in general are not guaranteed to run on a fixed thread; do not design around such an assumption.
- `SubmissionPublisher` is only a simulated data source for the lesson, **not `HttpClient`**. It lets you exercise Flow logic without networking. `publisher.close()` is a method specific to `SubmissionPublisher`; do not confuse it with `Flow.Subscription.cancel()` or HTTP client lifecycles.

Here `List.of` is Java 9+, `SubmissionPublisher` is Java 9+, and `ByteBuffer`, `Flow`, and `CompletableFuture` are all available in Java 11. In real HTTP handling, the `List<ByteBuffer>` shape comes from `HttpClient` instead of a self-created `SubmissionPublisher`.

## 10. Attaching a Flow subscriber to a real HTTP response

The simplest path when standard handlers suffice is `HttpResponse.BodyHandlers.ofString()`, `ofByteArray()`, `ofFile(...)`, `ofInputStream()`, or `ofLines()`. When you need **custom backpressure and batch processing**, Java 11 provides adapters:

```java
HttpResponse.BodyHandlers.fromSubscriber(subscriber)
HttpResponse.BodyHandlers.fromSubscriber(subscriber, finisher)
```

- The **one-argument** version creates `BodyHandler<Void>`: body bytes are delivered to the subscriber without returning assembled body content via `HttpResponse.body()`; the subscriber must expose results/side effects via its own mechanism.
- The **two-argument** version creates `BodyHandler<T>`: `finisher` is applied **after the subscriber receives `onComplete`** and returns the value attached to `response.body()`.
- The adapter accepts `Flow.Subscriber<? super List<ByteBuffer>>`, not `Flow.Subscriber<ByteBuffer>` or `Flow.Subscriber<byte[]>`.

**Java 11 snippet** example, placed inside a method, using `CountingSubscriber` defined in the standalone program, `client` of type `HttpClient`, and `request` of type `HttpRequest`:

```java
CountingSubscriber counter = new CountingSubscriber();

HttpResponse.BodyHandler<Long> handler =
        HttpResponse.BodyHandlers.fromSubscriber(
                counter, CountingSubscriber::totalBytes);

HttpResponse<Long> response = client.send(request, handler);
int statusCode = response.statusCode();
long responseBytes = response.body();
```

This snippet requires importing `java.net.http.HttpResponse`, handling `IOException`/`InterruptedException`, and a real HTTP endpoint; it is **not a standalone runnable program**. It illustrates that body data flows through `counter.onNext(List<ByteBuffer>)`, while `response.body()` is produced by the finisher after receiving the entire body successfully. Do not reuse the **same subscriber instance** concurrently across multiple responses unless that subscriber was specifically designed for multi-subscription; usually create a new instance per response.

**Distinguishing direct `HttpResponse.BodySubscriber<T>`:** besides `Flow.Subscriber<List<ByteBuffer>>` callbacks, this interface has `getBody()` returning `CompletionStage<T>`; if implementing it directly, you must define when the stage completes normally or exceptionally. Using `BodyHandlers.fromSubscriber` lets you reuse an ordinary `Flow.Subscriber` without writing a full `BodySubscriber` from scratch.

## 11. A critical rule on closing or cancelling the body

The Java 11 `HttpResponse.BodySubscriber` documentation recommends:

> If able to continue processing, the subscriber should keep calling `request` for data until `onComplete` or `onError`; if unable to continue, `cancel` the subscription.

Reason: an HTTP exchange with an unread body can hold onto a connection/resources. Cancelling before receiving the whole body may cause the underlying connection to close and become ineligible for reuse on later requests.

Pay attention when the body returns a **publisher** via `BodyHandlers.ofPublisher()`:

- `HttpResponse.body()` is a `Flow.Publisher<List<ByteBuffer>>` for the caller to subscribe to.
- This body publisher allows **one subscriber**; it is not an infinitely replayable source.
- The caller must subscribe, request data to completion, or cancel when no longer needed.
- Simply obtaining `HttpResponse` and headers does not mean body bytes have been consumed.
- Do not wait for body processing to finish if you have not subscribed/requested data yet while awaiting a signal that depends on that consumption.

Manage deadlines, cancellation, file/network cleanup, and active request counts separately, since Flow signals are only one part of the HTTP lifecycle.

## 12. Implementing `BodySubscriber` directly: checklist

When you need a class implementing `HttpResponse.BodySubscriber<T>` instead of a built-in handler, ensure your design covers:

1. **`getBody()` may be called at any time** relative to Flow callbacks; return the same valid `CompletionStage<T>` mechanism without waiting for `onComplete` before the stage can be retrieved.
2. `onSubscribe` stores the subscription, prepares state, and calls `request(n > 0)`.
3. `onNext(List<ByteBuffer>)` reads bytes **in exact list order**, avoiding buffering all bytes on the heap for large bodies.
4. `onError` fails the stage and cleans up application-owned resources.
5. `onComplete` completes the stage normally after processing data, unless the body type has streaming semantics.
6. If no longer wanting bytes, `cancel` the subscription; **do not require a terminal callback after cancellation**.
7. Never call `request` once the subscriber is already terminal or cancelled.
8. Never self-invoke `onNext` or `onComplete` to "speed up the HTTP client"; callbacks belong to the publisher.
9. Control errors inside callbacks so business/sink failures never let callbacks throw uncontrolled exceptions.
10. For text data, use a streaming decoder to avoid corrupting Unicode code points split across batches.

**Do not always force a custom `BodySubscriber`.** Built-in APIs like `BodyHandlers.ofFile`, `ofInputStream`, `ofLines`, and `fromLineSubscriber` are usually easier to maintain when they fit the need; a custom subscriber is appropriate when you genuinely need batch-by-batch byte consumption, custom pipeline integration, or explicit demand control.

## 13. Cancel vs. failure, terminal signals vs. HTTP status

Common misunderstandings lead to bugs:

| Scenario | Corresponding Flow event | Meaning |
| --- | --- | --- |
| Full body received normally | `onComplete()` | Stream ended successfully at the publisher layer |
| Publisher/subscription hit unrecoverable error | `onError(Throwable)` | Stream ended in failure |
| Subscriber no longer wants body | `subscription.cancel()` | Best-effort stop request; no terminal callback required |
| HTTP 404 with full body received | May see `onNext*` then `onComplete` | Status code 404 is an HTTP outcome, not automatically `onError` |
| HTTP 200 but connection drops mid-body | May see `onError` | Having headers/status 200 does not guarantee full body delivery |
| `request(0)` | `onError(IllegalArgumentException)` per Flow contract | Invalid demand |
| `request(1)` with `List<ByteBuffer>` holding 1 MiB | One `onNext` may deliver 1 MiB | Demand counts items, not bytes |

In business design, never conclude "download succeeded" solely from HTTP status 200, and never conclude "HTTP request failed" solely because the user intentionally cancelled the body when cancellation was the intended business action.

## 14. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Forgetting `request(n)` in `onSubscribe` | With zero demand, the publisher may never emit `onNext`, stalling the pipeline | Request a positive amount or decide to cancel |
| Calling `request(0)` to "pause" | Contract violation; `onError(IllegalArgumentException)` | To pause, simply **hold off calling `request` again** |
| Using `request(Long.MAX_VALUE)` despite slow processing | Easily overwhelms sinks/buffers if unchecked | Grant demand in chunks and cap resources |
| Assuming `request(1)` means 1 byte | Miscalculates sizes and memory | 1 `List<ByteBuffer>` item can contain many bytes |
| Finishing `onNext` without requesting again | Stops receiving data before the response ends | Call `request` again after finishing consumption |
| Calling `cancel` and waiting mandatorily for `onComplete` | Can hang because cancel does not guarantee terminal signals | Track cancellation state independently |
| Calling `onError` manually on business validation failure | Confuses publisher callbacks with subscriber error handling | Cancel and report failure through application future/state |
| Letting exceptions escape `onNext` or `onError` | Subsequent behavior is unspecified | Catch errors, cancel, fail result/clean up safely |
| Failing to check HTTP status | Receives full HTTP 500 body and assumes business success | Check `response.statusCode()` separately |
| Collecting all buffers into an unbounded `List` | Heap usage grows with body size | Process/forward incrementally and enforce limits |
| Decoding UTF-8 independently per batch | Breaks characters split across batches | Use a stateful `CharsetDecoder` or suitable handler |
| Thinking `onComplete` means the file is durable | Sink may still be unbuffered/uncommitted | Flush/commit the sink per I/O contract |
| Calling `cancel` indiscriminately to "optimize" | May reduce connection reuse | Consume completely when feasible; cancel when genuinely unneeded |
| Treating `close()` on the demo publisher as `cancel()` | Confuses source lifecycle with per-subscription lifecycle | Manage owner and Flow subscription at their proper levels |

## 15. Self-check exercises

**Exercise 1.** An HTTP subscriber calls `subscription.request(2)`. Each `onNext` contains a `List<ByteBuffer>` with 5 buffers. Did the subscriber request 2 bytes or 2 buffers?

**Answer:** Neither. It requested at most **2 `onNext` invocations**, each of which can hold multiple `ByteBuffer`s and many bytes; total byte size cannot be determined from `request(2)` alone.

**Exercise 2.** Is calling `subscription.request(0)` a valid way to pause for 2 seconds?

**Answer:** No. `n <= 0` violates the contract and triggers `onError(IllegalArgumentException)`. To pause receiving batches, simply wait to issue a new `request` until ready; to stop permanently, call `cancel`.

**Exercise 3.** If `onComplete()` never arrives after `cancel()`, did the publisher violate Java 11 `Flow.Subscription`?

**Answer:** No. Once cancelled, the publisher is **not required** to send `onComplete`/`onError`. That is why you should not wait on a future completed only in terminal callbacks after cancelling.

**Exercise 4.** The HTTP server returns status 404 and sends a full error page. Must the custom subscriber receive `onError`?

**Answer:** No. The response still has a valid body delivered via `onNext` and can end with `onComplete`. Status 404 must be handled separately.

**Exercise 5.** The body drops due to a network issue after 3 batches arrive. Which signal can be received?

**Answer:** Typically `onError` due to the transport error; once terminal, expect no further `onNext` or `onComplete` for that subscription.

**Exercise 6.** In the example code, two batches contain `3` and `4` bytes, and the subscriber calls `request(1)` after each `onNext`. What is the total result?

**Answer:** **2 batches, 7 bytes**. Two Flow items do not mean two bytes.

**Exercise 7.** A file-writing sink fails inside `onNext`. Should you throw an unchecked exception or wait for `onComplete`?

**Answer:** Neither. Record the error, `cancel` the subscription when unable to continue, release resources, and fail the application's state; avoid relying on terminal signals after cancellation.

## 16. Implementation checklist and references

Checklist before shipping a subscriber to an application:

1. Did you distinguish request body (`Publisher<ByteBuffer>`) from response body (`Subscriber<List<ByteBuffer>>`)?
2. Does `onSubscribe` handle a valid subscription and request a positive amount of data?
3. Is demand adjusted to downstream processing speed rather than miscounted as bytes?
4. Does `onNext` process buffers in order, decode incrementally, and enforce size limits?
5. Do `onError`/`onComplete` ensure application results/futures and cleanup?
6. After `cancel`, do you avoid mandating terminal signals and stop issuing requests?
7. Do you inspect the HTTP status code independently of Flow completion?
8. Do you close/cancel/consume response bodies so HTTP resources are not held longer than necessary?
9. Did you test empty bodies, large bodies, network errors, cancel, `request(0)`, multi-byte splits across boundaries, and slow sinks?
10. Did you avoid APIs missing from JDK 11 if the compilation target is `--release 11`?

**Key takeaway:** `request(n)` controls **the number of `onNext` items**, `cancel()` requests a **best-effort** stop, `onNext` delivers data, and `onError` and `onComplete` are two **mutually exclusive terminal signals**. In Java 11 HTTP responses, **one item = one `List<ByteBuffer>`**. Backpressure coordinates pacing, while byte limits, concurrency caps, and cleanup are still needed.

Oracle Java SE 11 documentation (still applicable on modern JDKs):

- [`Flow.Subscription` (Java SE 11)](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/Flow.Subscription.html) — `request(n)`, `cancel`, and demand rules.
- [`Flow.Subscriber` (Java SE 11)](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/Flow.Subscriber.html) — `onSubscribe`, `onNext`, `onError`, `onComplete`.
- [`HttpResponse.BodySubscriber` (Java SE 11)](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscriber.html) — `Flow.Subscriber<List<ByteBuffer>>` and drain/cancel responsibilities.
- [`HttpResponse.BodyHandlers` (Java SE 11)](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — `fromSubscriber`, `ofPublisher`, `fromLineSubscriber`.
- [`HttpRequest.BodyPublisher` (Java SE 11)](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublisher.html) — sending request bodies via Flow.
- [`Flow.Subscription` (Java SE 25)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Flow.Subscription.html) — cross-reference for API continuity on modern JDKs.
