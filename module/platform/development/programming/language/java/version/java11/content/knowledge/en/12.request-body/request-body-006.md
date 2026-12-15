# `HttpRequest.BodyPublishers.ofInputStream` and Supplying Fresh Sources on Resend in Java 11

## 1. Lesson Objectives

When a Java application sends large data over HTTP—such as log files, documents, or system exports—converting the entire content into a `byte[]` beforehand can consume excessive memory. Java 11 supports **streaming the request body** via:

```java
HttpRequest.BodyPublishers.ofInputStream(
        Supplier<? extends InputStream> streamSupplier)
```

Key distinction: this API takes a **`Supplier<InputStream>`**, not a single `InputStream`. When the body must be replayed—for example, when a request is re-sent—the `BodyPublisher` can be subscribed to again and must produce **the exact same data** from the beginning. An already-consumed stream will not satisfy that requirement.

After this lesson, you will be able to:

1. Explain how `ofInputStream` works with `BodyPublisher` and `Flow.Subscriber`.
2. Write a supplier that creates a **fresh stream**, reading from the start on each invocation.
3. Distinguish a **repeatable** source from a single-use source.
4. Choose properly among `ofInputStream`, `ofFile`, `ofByteArray`, or `ofString` based on data volume.
5. Handle resend issues: mutating sources, I/O failures, unknown content length, authentication/redirects, timeouts, retries, and HTTP idempotency.
6. Verify correctness with a self-contained Java 11 program requiring no Internet access.

The APIs presented exist in **Java 11** and remain supported on modern JDKs. Do not rely on methods available only in newer JDKs or behaviors not guaranteed by the API documentation.

## 2. Distinguishing Request Body and Response Body

In `java.net.http`, two similarly named APIs operate in **opposite directions**:

| API | Data direction | Role |
| --- | --- | --- |
| `HttpRequest.BodyPublishers.ofInputStream(supplier)` | **Outbound** | The HTTP client reads bytes from an `InputStream` supplied by `supplier` to build the request body |
| `HttpResponse.BodyHandlers.ofInputStream()` | **Inbound** | The HTTP client provides an `InputStream` for the caller to read the response body; the caller must consume or close the stream |
| `HttpResponse.BodySubscribers.ofInputStream()` | **Inbound** | The subscriber-level API corresponding to the handler above |

This lesson focuses on the **request body**, specifically `HttpRequest.BodyPublishers.ofInputStream`.

`HttpRequest.BodyPublisher` is a `Flow.Publisher<ByteBuffer>`; when sending a request, the HTTP client registers a subscriber to pull emitted bytes. The Java 11 `BodyPublisher` documentation states: **if the request body needs to be re-sent for any reason, a new subscription is created and expected to supply the same data as before**.

`ofInputStream` does not buffer the entire request body; therefore it takes a **supplier of open input streams** so it can prepare the data again when necessary.

## 3. Why Not Pass a Single `InputStream`?

An `InputStream` maintains a **read cursor state**. After reading to EOF, it does not rewind automatically; some stream types support `mark/reset`, yet not all streams do, and resetting does not cover every close/cancel/retry scenario.

**Flawed replayable source design:**

```java
InputStream once = Files.newInputStream(path);

HttpRequest.BodyPublisher body =
        HttpRequest.BodyPublishers.ofInputStream(() -> once);
```

This is an **illustrative anti-pattern snippet**, requiring imports for `java.io.InputStream`, `java.nio.file.Files`, `java.nio.file.Path`, and `java.net.http.HttpRequest`; `path` is a previously prepared path.

Problem: every invocation of the supplier returns **the same stream object**. The first transmission may have consumed or closed it; the second attempt will start at the wrong position, have no data, or fail. There is no guarantee that a request will only ever have one subscription. Caching a stream in a field and returning it has the exact same flaw.

**Better approach for a reopenable file:**

```java
Supplier<InputStream> source = () -> {
    try {
        return Files.newInputStream(path);
    } catch (IOException ex) {
        throw new UncheckedIOException(ex);
    }
};

HttpRequest.BodyPublisher body =
        HttpRequest.BodyPublishers.ofInputStream(source);
```

This is a **Java 11 snippet** requiring imports for `java.io.IOException`, `java.io.InputStream`, `java.io.UncheckedIOException`, `java.nio.file.Files`, `java.net.http.HttpRequest`, and `java.util.function.Supplier`.

Each time the supplier runs, it opens a **separate `InputStream`** at the start of the file. If opening fails, the error is wrapped in `UncheckedIOException` because `Supplier.get()` does not declare `throws IOException`. Failures may be reported when the HTTP client actually reads the body, **not necessarily when building the request**.

**Warning:** reopening the same `Path` does not guarantee identical bytes if the file was modified or replaced between opens. **Source immutability** is explained in the next section.

## 4. API Contract and Behavior on Resend

The Java 11 `HttpRequest.BodyPublishers.ofInputStream` documentation states:

- The publisher reads data from the `InputStream` supplied by the supplier.
- Content **is not buffered** entirely solely to support resending.
- The supplier exists to **obtain a fresh source if the request body must be sent again**.
- The supplier **may return `null` on a subsequent attempt**, in which case **the request fails**; do not return `null` in workflows expecting retries to succeed.
- `BodyPublisher` may receive a **new subscription** when resending is required, and the new subscription is expected to emit **the same sequence of bytes**.

Translating this into implementation requirements:

1. **Every call to `get()` must return a stream readable from the beginning**, not an already-consumed one.
2. **Content across emissions must be byte-for-byte equivalent** when replaying the *same request body*.
3. The supplier must not depend on an exhausted single-use iterator, socket, or request stream; if the source cannot be recreated, redesign the flow.
4. The supplier should be simple and free of business side effects such as recording a payment or incrementing a processed record counter.
5. The filename/source must continue to exist until all needed attempts finish; do not delete the file right after `build()` or immediately after starting `sendAsync()`.
6. Do not assume the supplier is called **exactly once**, **always twice**, or **automatically retried on every error**; invocation count depends on transmission progress, HTTP conditions, and the implementation.

**Crucial point:** a publisher's ability to regenerate a body **is not** a guarantee that the HTTP client will automatically resend every request, nor that the application should retry every POST. Body replayability and **business-level retry policy** are two separate responsibilities.

## 5. When Is a Replayable Source Needed?

A request body may need to be emitted again in several scenarios:

- **Authentication challenges**: an authentication handshake may require resending the request, depending on the mechanism and client configuration.
- **Redirects preserving method/body**: some HTTP redirects (such as 307/308 when handled by the client per policy) require preserving the body content. Do not assume every 3xx status replays POST intact; redirects depend on `HttpClient.Redirect` policy and HTTP specifications.
- **Connection errors and recovery**: network or connection-reuse situations can cause the client to retry per implementation policy, though there is no guarantee every failure is retried.
- **Application-driven retries**: code implementing retry/backoff may resend the same `HttpRequest` or build an equivalent one; the `BodyPublisher` must have an intact source for each attempt.
- **Testing repeatability**: even if the current environment always sends once, libraries and pipelines change; a well-written supplier never relies on a single-subscription assumption.

**Do not abuse automatic retries:** a POST with side effects may already have been processed by the server even if the client missed the response due to a dropped connection. Resending may cause the server to process it **twice**. Design server-side idempotency keys, duplicate-request detection, or corresponding protocol agreements; `ofInputStream` does not solve idempotency.

## 6. Complete Java 11 Program: Creating Two Independent Streams from the Same Source

This program uses `ByteArrayInputStream` for immutable test data and simulates requesting the source multiple times. It builds an `HttpRequest` with `BodyPublishers.ofInputStream`, yet **sends no actual request** so output is network-independent. Calling the supplier twice directly proves the repeatable source design, **not that the program created two HTTP subscriptions**.

Create the file **`RepeatableInputStreamDemo.java`**:

```java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

public class RepeatableInputStreamDemo {
    public static void main(String[] args) throws IOException {
        final byte[] snapshot =
                "data-123".getBytes(StandardCharsets.UTF_8);
        AtomicInteger opened = new AtomicInteger();

        Supplier<InputStream> freshSource = () -> {
            opened.incrementAndGet();
            return new ByteArrayInputStream(snapshot);
        };

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://example.com/upload"))
                .header("Content-Type", "text/plain; charset=utf-8")
                .POST(HttpRequest.BodyPublishers.ofInputStream(
                        freshSource))
                .build();

        System.out.println("Method: " + request.method());
        System.out.println("Supplier calls before get: " + opened.get());

        try (InputStream first = freshSource.get();
             InputStream second = freshSource.get()) {
            System.out.println("Different streams: " + (first != second));
            System.out.println("First bytes: "
                    + first.read() + "/" + second.read());
            System.out.println("Remaining first: "
                    + new String(first.readAllBytes(),
                            StandardCharsets.UTF_8));
            System.out.println("Remaining second: "
                    + new String(second.readAllBytes(),
                            StandardCharsets.UTF_8));
        }
        System.out.println("Supplier calls after get: " + opened.get());
    }
}
```

Compile and run with **JDK 11**:

```bash
javac --release 11 -encoding UTF-8 RepeatableInputStreamDemo.java
java RepeatableInputStreamDemo
```

**Expected output:**

```text
Method: POST
Supplier calls before get: 0
Different streams: true
First bytes: 100/100
Remaining first: ata-123
Remaining second: ata-123
Supplier calls after get: 2
```

Explanation:

1. `newBuilder(...).POST(...).build()` only constructs the request; without sending, the supplier has not been called yet. Creating `BodyPublisher` does not require supplying data immediately in this example.
2. Two calls to `freshSource.get()` create **two distinct `ByteArrayInputStream` instances** over the same byte snapshot. `first != second` is `true`.
3. The first byte is the letter `d`, UTF-8/ASCII code **100** in both streams.
4. Reading one byte from each stream advances its cursor independently; the remaining bytes in both are `ata-123`.
5. After two source requests, the `AtomicInteger` counter is **2**.
6. `try-with-resources` closes the two streams opened **directly by the test program**. In a real request, the HTTP client is the consumer of the source supplied to `BodyPublisher`; test the send path, errors, cancellation, and resource cleanup according to the runtime used.

**Why use `AtomicInteger`?** This example needs no concurrency, yet a supplier can be triggered from asynchronous tasks; counters should generally be thread-safe when observing source open counts. **Do not put a counter into business logic** to return "this content the first time, different content the next time".

## 7. Practical Java 11 Pattern: Streaming a Large File and Reopening When Needed

For a re-readable file, the following pattern avoids holding the entire file on the heap:

```java
static HttpRequest buildUpload(Path sourceFile, URI target) {
    Supplier<InputStream> fresh = () -> {
        try {
            return Files.newInputStream(sourceFile);
        } catch (IOException ex) {
            throw new UncheckedIOException(ex);
        }
    };

    return HttpRequest.newBuilder(target)
            .timeout(Duration.ofSeconds(30))
            .header("Content-Type", "application/octet-stream")
            .POST(HttpRequest.BodyPublishers.ofInputStream(fresh))
            .build();
}
```

This is an **illustrative method** inside a class; it requires imports for `java.io.InputStream`, `java.io.IOException`, `java.io.UncheckedIOException`, `java.net.URI`, `java.net.http.HttpRequest`, `java.nio.file.Files`, `java.nio.file.Path`, `java.time.Duration`, and `java.util.function.Supplier`.

How to call the snippet:

```java
HttpRequest upload = buildUpload(
        Path.of("report.bin"),
        URI.create("https://example.com/upload"));

HttpResponse<String> response = client.send(
        upload, HttpResponse.BodyHandlers.ofString());
```

This snippet requires a declared `client` of type `HttpClient`, import for `HttpResponse`, and handling of `IOException`/`InterruptedException`; it **cannot run without a real endpoint**. `ofInputStream` allows incremental byte streaming instead of gathering the entire file into a `byte[]`.

**Additional guarantee required:** `sourceFile` must represent **stable** data across all attempts. If another process modifies its contents after the first send, the second open may emit different data. To preserve integrity:

- Create an immutable snapshot in application-managed storage, preventing modifications until the upload finishes.
- Or use contents frozen in a `byte[]` for small payloads.
- For critical data, record a checksum/version in metadata and verify before/after processing; checksums alone do not lock data against concurrent edits while reading.
- If the file is temporary, delete it only after **the entire** send/cancel/retry workflow ends. With `sendAsync`, do not delete as soon as the method returns a `CompletableFuture`.

Do not conclude from `Files.newInputStream(path)` opening successfully that the bytes across two opens are guaranteed identical. If data requires an absolute snapshot, choose an appropriate storage and ownership mechanism, accounting for the possibility of the file being replaced or deleted between attempts.

## 8. How Do `ofInputStream` and `ofFile` Differ?

Both are valid APIs in **Java 11** and remain usable today:

| API | Source | Advantages | Caveats |
| --- | --- | --- | --- |
| `BodyPublishers.ofInputStream(supplier)` | `InputStream` from supplier | Flexible with files, object storage, app-constructed streams, reopenable sources | Caller is responsible for **fresh stream** and **same bytes** on replay; body size may be unknown |
| `BodyPublishers.ofFile(path)` | File `Path` | Concise for existing files; avoids writing a file-opening supplier | File can still be modified/deleted during send; must ensure source stability |
| `BodyPublishers.ofByteArray(bytes)` | `byte[]` | Small fixed source, easy to replay if app does not mutate array | Keeps all bytes on heap |
| `BodyPublishers.ofString(text, UTF_8)` | `String` | Convenient for small JSON/text | Involves encoding and in-memory data; charset must be right |
| `BodyPublishers.fromPublisher(pub)` | User-supplied publisher | Integrates async/Reactive Streams sources | Not replayable by default; publisher must obey subscription and body contracts |

If the source is simply a stable file, `ofFile(path)` is usually more readable. `ofInputStream` fits when **how the source is opened** needs customization (snapshots in custom storage, decoding streams, on-demand generated documents, etc.) and can provide an equivalent source for each attempt.

Do not confuse `BodyPublishers.ofInputStream` with `Files.readAllBytes` followed by `ofByteArray`. The latter forces all bytes into memory. For multi-GB files, consider streaming, size limits, reopenable sources, and backpressure instead of merely optimizing body construction.

## 9. Body Length: Do Not Compute It with `InputStream.available()`

`HttpRequest.BodyPublisher.contentLength()` returns:

- A positive number if length is known.
- `0` if the body is empty.
- A negative number if length is unknown before emission.

A publisher from `ofInputStream` normally does not know the byte count beforehand; the API does not read all data upfront to compute length. **`InputStream.available()` is not the size of the whole stream**: it only estimates how many bytes can be read immediately without blocking per the `InputStream` contract.

Operational consequences:

- The HTTP protocol has mechanisms to send request bodies of unknown length; actual transmission details depend on the HTTP version and JDK.
- Some servers, proxies, or upload endpoints require a known `Content-Length`; test against that system.
- **Do not attach an arbitrary `Content-Length`** if it might not match emitted data. `HttpClient` manages several restricted headers; passing an incorrect length can fail the request, hang, or cause protocol errors.
- If the endpoint mandates a known length upfront, consider `ofFile` for a stable file source, `ofByteArray` for small payloads, or implement a custom `BodyPublisher` with an exact length contract and proper replayability.

When a source changes length between sends, a replayed request may no longer be equivalent. Therefore freeze the payload and avoid mutating the source throughout the send cycle.

## 10. Retry Policy, Redirects, and Idempotency

**Being able to reopen a stream does not mean a POST can be safely retried.**

Suppose the server received and created an order, yet the connection dropped before the client read the response. The client cannot tell for sure whether the server processed the request or not. Resending the same body without server deduplication could create the order twice.

When designing:

1. **Distinguish transport retries from business retries.** Transport may resend under certain HTTP/network conditions; business retries are decided by the application.
2. **Design idempotency on the receiving side** if the endpoint has side effects. Use a stable idempotency key for the same operation and server-side deduplication rules.
3. **Keep byte content identical** across every attempt of the same operation. A supplier creating fresh streams must not generate different data across invocations.
4. **Do not retry indefinitely**; have deadlines, max attempts, and appropriate backoff. Avoid blindly retrying authentication errors, input validation errors, or unrecoverable failures.
5. **Evaluate redirects by method/status.** HTTP 307/308 normally preserve method/body, yet actual handling depends on client policy; do not assume all redirects forward bodies.
6. **Track actual emission counts.** Counting stream opens only indicates supplier activity, not necessarily how many requests the server received.
7. **Respect cancellation state.** When a request is canceled, bytes may already have been sent; canceling a future cannot undo a server-side side effect.

### Idempotency Policy Example

```java
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.com/orders"))
        .header("Idempotency-Key", stableBusinessOperationId)
        .header("Content-Type", "application/json")
        .POST(HttpRequest.BodyPublishers.ofInputStream(
                streamSupplier))
        .build();
```

This is an **excerpt**, where `stableBusinessOperationId` is a stable key generated for **one business operation** and `streamSupplier` is a supplier replaying identical contents. `Idempotency-Key` is not something `HttpClient` enforces automatically; **the server must actively support and enforce deduplication**. Do not generate a new key on every retry of the same business operation.

## 11. Error Management, Resource Closing, and Async Lifecycle

### 11.1. When Opening a Stream Fails

`Supplier.get()` does not declare checked exceptions; when `Files.newInputStream` throws `IOException`, you can wrap it in `UncheckedIOException` inside the supplier so the HTTP exchange fails meaningfully. Do not catch the error and return an empty stream: the server might receive an empty payload and mistake it for valid data.

If you want to **refuse a resend** because the source can no longer provide data, the Javadoc allows the supplier to return `null` on subsequent calls; doing so makes the request **fail**, rather than "succeeding with an empty payload". In workflows expecting retries to succeed, return a valid stream or fail in a controlled manner.

### 11.2. Who Closes the `InputStream`s Created by the Supplier?

A stream given by the supplier to the HTTP client to emit the request body is used over the subscription lifecycle. Resources must be handled properly on success, error, cancellation, or retry. Do not "open a stream upfront, keep a reference, and close it manually right after `sendAsync`", because you might close it before the client reads it.

Best practices:

- Supply a fresh stream whenever a subscription needs a source.
- Check documentation and test lifecycle behavior for your specific stream type, especially if custom-implemented or tied to external connections/resources.
- Manage source lifecycle across the *entire* request and all attempts, not at `HttpRequest` build time.
- If implementing a custom `BodyPublisher` instead of using `ofInputStream`, take responsibility for closing/canceling resources per the `Flow.Subscription` contract.
- Do not assume a `ByteArrayInputStream` needs the same handling as a socket or file stream; resource type dictates what cleanup must be verified.

### 11.3. Do Not Confuse Future Creation with Preparing a New Source

With `sendAsync`, the call returns a `CompletableFuture` immediately, while the supplier may execute later when the body is consumed. If the application deletes the file or mutates the payload right after receiving the future, the request may fail or send unexpected data.

Organization pattern:

```java
CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString());

future.whenComplete((response, error) -> {
    if (error != null) {
        System.err.println("Upload failed: " + error);
    } else {
        System.out.println("HTTP status: " + response.statusCode());
    }
    // Only clean up snapshot once sure all business attempts/retries
    // and dependent consumers have finished.
});
```

This is an **excerpt** requiring imports for `CompletableFuture`, `HttpResponse`, `HttpClient` and declared `client`/`request`, not a standalone program. If the workflow continues retrying after the first future completes with an error, that callback is **not yet** the time to delete a snapshot shared across attempts.

In real applications, monitor timeouts, limit concurrent uploads, bound source size, track bandwidth, and handle server errors. Keeping snapshots on disk also requires cleanup at the end of successful, failed, or canceled workflows.

## 12. One-Shot Sources Cannot Be Made "Repeatable" Just with a Lambda

Examples of single-use sources:

- `System.in` or a stream from a socket receiving live data.
- A one-time-read upload transaction stream.
- An iterator/queue consuming data that cannot be rewound.
- Data generated with timestamps, random numbers, or changing query results.
- An already-opened stream wrapped via `() -> existingStream`.

Design options:

- **Small payload:** freeze data into a `byte[]` and use `ofByteArray`.
- **Large payload:** spool to a bounded, immutable file/snapshot on disk, opening a fresh `InputStream` per attempt.
- **Reproducible source:** rebuild the stream from the same immutable input data, validating content and timing.
- **Non-reproducible:** design protocol/policy to fail if replay is needed, rather than promising automatic retries. You may disallow redirects/retries where functionality forbids them.

Some cases require preserving exact event records, transaction IDs, or metadata. **Byte-level** immutability is stricter than "looking alike": regenerated JSON can change field order, timestamps, or whitespace; with signatures/HMACs, exact bytes must be fixed per protocol contract.

## 13. Common Mistakes and Fixes

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| Using `() -> sameInputStream` | Second attempt gets an exhausted/closed stream | Create a fresh stream from the start on every `get()` |
| Assuming there is only one subscription | Fails when HTTP client needs to resend | Supplier must work repeatedly regardless of call count |
| Reopening the same file while it is being modified | Replayed content differs from first send | Freeze an immutable snapshot for the whole workflow |
| Returning `null` thinking an empty body succeeded | Request fails | Return a real stream if retry should succeed; fail cleanly when unavailable |
| Swallowing `IOException` and returning an empty stream | Risks sending wrong data | Wrap errors properly, fail explicitly |
| Treating `available()` as total body size | Attaches wrong length | Rely on known length from source/contract |
| Adding arbitrary `Content-Length` | Conflicts with actual emitted bytes | Use a `BodyPublisher` with exact length or HTTP-managed framing |
| Thinking a repeatable stream makes POST idempotent | Server can process duplicate business operations | Use server-side idempotency/deduplication |
| Using `readAllBytes` on huge files just to retry | OOME risk | Use disk snapshots and stream in chunks |
| Deleting file right after `sendAsync` | Supplier fails to open source before body is read | Clean up file after all attempts finish |
| Confusing `BodyHandlers.ofInputStream` as a request-sending API | Wrong data direction | `BodyPublishers.ofInputStream` to send |
| Not testing errors/cancel/redirects | Resource leaks or broken retries | Test response, error, and lifecycle branches |
| Assuming HTTP client always retries all errors | Unpredictable real-world results | Design conditional retry policies and observe actual behavior |

## 14. Testing Repeatability and Production Conditions

A good test suite for `ofInputStream` covers:

1. **Two source requests** return two independent stream objects and identical byte sequences when read from the start.
2. **Empty source** emits cleanly as a 0-byte body, not confused with returning `null`.
3. **Large source** streams without retaining the entire payload on the heap.
4. **File open error** makes the request fail clearly, not silently turning into empty data.
5. **File modified/deleted** after first attempt: verify application maintains snapshot or handles error appropriately.
6. **Redirect/authentication** against a test server: verify whether body is re-requested under protocol conditions.
7. **Cancel/timeout** mid-read: resources and snapshots are handled per workflow.
8. **Application retry**: bounded attempts, stable payload, unchanged idempotency key for the same operation.
9. **Slow connection/backpressure**: does not spin endlessly or buffer data/streams unboundedly.
10. **Real endpoint integration**: verify whether server accepts unknown-length bodies or requires `Content-Length` and specific formats.

Do not test solely by calling `get()` twice and concluding every redirect and error path works. Unit tests like the standalone example verify source properties; integration tests against an HTTP server verify protocol behavior. For sensitive data, never log full request bodies or tokens for debugging.

## 15. Practice Exercises

**Exercise 1.** Why does `ofInputStream(() -> Files.newInputStream(path))` with checked `IOException` not compile directly in Java 11?

**Answer:** `Supplier.get()` does not declare `throws IOException`, while `Files.newInputStream` can throw checked `IOException`. You need a `try/catch` inside the lambda wrapping in `UncheckedIOException`, or another source mechanism.

**Exercise 2.** A supplier returns the same `ByteArrayInputStream` that was consumed during the first send. What can go wrong on the second attempt?

**Answer:** The stream may be at EOF or closed; the replay is not guaranteed to supply the same data. Create **`new ByteArrayInputStream(snapshot)`** on every `get()`.

**Exercise 3.** A file is reopened on each attempt, yet another process appends to the end of the file after the first attempt. Is an equivalent body guaranteed?

**Answer:** No. Reopening the same path creates a new stream, **not** byte immutability. You need a stable snapshot or proper locking/versioning.

**Exercise 4.** If the supplier returns `null` when the HTTP client wants to resend, is that a successful empty body?

**Answer:** No. Per the Javadoc, the request **fails** when the supplier fails to provide a stream on a subsequent attempt.

**Exercise 5.** A POST is retried by the client with identical bytes and the same idempotency key, yet the server ignores idempotency checking. Is creating only one record guaranteed?

**Answer:** No. Idempotency support must exist and be enforced on the server side; sending a header alone offers no protection.

**Exercise 6.** Should you use `ofInputStream` or `ofByteArray` when a few KB of data are already in an immutable byte array?

**Answer:** `ofByteArray` is usually simpler and easy to replay. `ofInputStream` is needed when the source is streaming or requires custom source creation.

## 16. Takeaways and Official Documentation

- **`BodyPublishers.ofInputStream` takes a `Supplier<? extends InputStream>`** to request fresh sources; it **does not buffer the entire body** for resending.
- When a request body needs to be sent again, the `BodyPublisher` may receive a **new subscription** and must emit the **same bytes**.
- A good supplier provides a **fresh stream reading from the beginning**; never return the same consumed or closed stream.
- **Reopening a stream does not mean preserving data:** for files or mutable sources, use an immutable snapshot.
- **Replayable does not mean idempotent.** Retrying requests with side effects requires business policies and server-side deduplication.
- Do not treat `InputStream.available()` as total body length; do not attach a wrong `Content-Length`.
- This is a Java 11 API that remains appropriate on modern JDKs. Choose `ofFile`, `ofByteArray`, or `ofString` if the data source makes those APIs simpler and safer.

Official documentation:

- [`HttpRequest.BodyPublishers` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html) — `ofInputStream`, `ofFile`, `ofByteArray`, `ofString`.
- [`HttpRequest.BodyPublisher` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublisher.html) — subscriptions on resend, expectation of identical body.
- [`HttpRequest` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.html) — building requests and body publishers.
- [`InputStream` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/io/InputStream.html) — reading, EOF, available, readAllBytes.
- [`HttpRequest.BodyPublishers` — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html) — verifying the API remains supported on modern JDKs.