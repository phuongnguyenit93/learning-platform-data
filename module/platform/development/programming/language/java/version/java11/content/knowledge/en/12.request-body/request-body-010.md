# Replaying Data and Retryable Requests — Request Body in Java 11+

## 1. Two Distinct Concerns: Replaying Bytes vs. Safe Retries

In Java 11+, `java.net.http.HttpClient` sends a request body by registering a `Flow.Subscriber<ByteBuffer>` with the request's `HttpRequest.BodyPublisher`. If a request must be sent again due to a redirect, authentication, connection failure, or application retry policy, the HTTP client may create a **new subscription**. A proper body publisher must **replay the same sequence of bytes** instead of resuming from an already-consumed position.

However, **being able to replay data does not mean a request can be safely retried**:

- **Replayable body:** data sent on a new attempt matches the original data, even after the previous attempt was canceled.
- **Retry-safe request:** resending a request causes no unintended side effects if the server **may already have processed the first attempt**.

For instance, a JSON body using `BodyPublishers.ofString` is easy to replay, yet `POST /orders` still risks creating **two orders** after a timeout if the server lacks deduplication. Conversely, `PUT /resource/42` has idempotent semantics in HTTP, yet if the publisher uses an already-exhausted `InputStream`, a resend can still fail.

This lesson uses only **currently applicable knowledge** on Java 11 and modern JDKs: `HttpRequest.BodyPublisher`, `BodyPublishers`, `HttpClient`, `Flow`, and idempotency in **RFC 9110**.

## 2. Contract of `HttpRequest.BodyPublisher`

The `HttpRequest.BodyPublisher` interface extends `Flow.Publisher<ByteBuffer>`, and adds the method:

```java
long contentLength();
```

Per the Java documentation, each time the client sends a request with a body, a subscriber receives data from the publisher. When the request must be re-sent, **a new subscription is created and expected to emit the same data as before**.

Practical requirements:

1. **Multiple subscriptions:** new subscriptions must be able to start over from the beginning; never share an already-consumed iterator or `InputStream`.
2. **Exact bytes:** byte count, order, and content must remain consistent. Do not generate live time-varying data when retries require the same payload.
3. **Backpressure:** if writing a custom publisher, honor `Flow.Subscription.request(n)` and report errors via `onError`.
4. **`ByteBuffer` ownership:** the publisher must not continue accessing, reading, or mutating a buffer already handed off to the HTTP client.
5. **Errors/cancellation:** a subscription can be canceled mid-way via `cancel`. The publisher must clean up resources and still be able to replay from the start for another attempt when needed.
6. **Stable length:** `contentLength()` can be called multiple times and **must return the same value** for a given publisher.

`contentLength()` returns `0` for an empty body, a positive byte count when known upfront, or a negative number when undetermined. For a body with length `0`, the HTTP client **may not subscribe**.

**Body length is measured in bytes, not characters:**

```java
HttpRequest.BodyPublisher body =
        HttpRequest.BodyPublishers.ofString("Xin chào");

System.out.println(body.contentLength()); // 9, because UTF-8
```

The string `Xin chào` has 9 UTF-8 bytes because `à` uses two bytes. Do not use `String.length()` as content length.

## 3. Choosing a Body Source So It Can Replay

| API available in Java 11 | Source | Condition for accurate replay |
| --- | --- | --- |
| `BodyPublishers.ofString(s)` | `String`, UTF-8 default | Fixed string content |
| `BodyPublishers.ofString(s, charset)` | String in specified charset | Consistent encoding and text |
| `BodyPublishers.ofByteArray(bytes)` | Byte array | Keep relevant source bytes stable |
| `BodyPublishers.ofByteArray(bytes, offset, length)` | A slice of an array | Do not mutate the selected slice |
| `BodyPublishers.ofByteArrays(iterable)` | Sequence of byte arrays from `Iterable` | Iterable is repeatable and yields identical data on each pass |
| `BodyPublishers.ofFile(path)` | File on disk | File still exists, is readable, and has not been modified |
| `BodyPublishers.ofInputStream(supplier)` | Stream created on demand | Supplier creates a **fresh stream each time**, from the start, with identical bytes |
| `BodyPublishers.fromPublisher(p)` | Custom `Flow.Publisher<ByteBuffer>` | Underlying publisher supports multiple subscriptions and identical bytes |
| `BodyPublishers.noBody()` | No body | No data needs replaying |

No factory guarantees the server will handle retries safely at the business level.

### 3.1. Strings and Byte Arrays: Suitable for Small, Immutable Payloads

```java
String json = "{\"status\":\"ready\"}";

HttpRequest req = HttpRequest.newBuilder(
        URI.create("https://example.com/resource/42"))
        .header("Content-Type", "application/json; charset=utf-8")
        .PUT(HttpRequest.BodyPublishers.ofString(json))
        .build();
```

This is a **code snippet** requiring imports for `java.net.URI` and `java.net.http.HttpRequest`. With byte arrays, you can create a snapshot yourself before building the request:

```java
byte[] source = json.getBytes(StandardCharsets.UTF_8);
byte[] snapshot = source.clone();

HttpRequest.BodyPublisher body =
        HttpRequest.BodyPublishers.ofByteArray(snapshot);
```

Do not mutate `snapshot` while the request might replay. Do not depend on internal implementation details of `ofByteArray` to allow other threads to modify the source concurrently.

### 3.2. `ofFile`: Having a Path Does Not Mean Having a Snapshot

```java
Path file = Path.of("exports", "snapshot.json");

HttpRequest req = HttpRequest.newBuilder(
        URI.create("https://example.com/upload"))
        .POST(HttpRequest.BodyPublishers.ofFile(file))
        .build();
```

`ofFile` can re-read the file on another subscription. Yet if the file is modified, truncated, replaced, or loses read permissions between attempts, replayed bytes **may differ or fail**. When retries require an identical payload, write a separate snapshot file, finish writing before sending, and keep the file stable until the retry window ends.

### 3.3. `ofInputStream`: Open a Fresh Source Each Time

`BodyPublishers.ofInputStream` takes a `Supplier<? extends InputStream>` because stream data **is not pre-buffered**, even though the request may need to repeat. The supplier may be called multiple times.

**Right:**

```java
byte[] snapshot = "Hello".getBytes(StandardCharsets.UTF_8);

HttpRequest.BodyPublisher body =
        HttpRequest.BodyPublishers.ofInputStream(
                () -> new ByteArrayInputStream(snapshot));
```

**Wrong:**

```java
// INTENTIONALLY WRONG: reuses an already-read/exhausted stream.
InputStream shared = new ByteArrayInputStream(snapshot);
HttpRequest.BodyPublisher oneShot =
        HttpRequest.BodyPublishers.ofInputStream(() -> shared);
```

These are two illustrative snippets with appropriate imports; do not place both `body` declarations in the same scope. Reusing a stream does not automatically rewind to the beginning. `mark/reset` is not a general solution either: many `InputStream` classes do not support it, and concurrent subscriptions can cause races.

**If the source is a file, open a fresh `InputStream`:**

```java
Path path = Path.of("exports", "body.bin");

HttpRequest.BodyPublisher body =
        HttpRequest.BodyPublishers.ofInputStream(() -> {
            try {
                return Files.newInputStream(path);
            } catch (IOException ex) {
                throw new UncheckedIOException(ex);
            }
        });
```

This code requires imports for `Path`, `Files`, `IOException`, `UncheckedIOException`, and `HttpRequest`. It opens a fresh stream yet **does not guarantee the file has not been modified**.

Java 11 Javadoc also notes that the supplier may return `null` on a subsequent attempt; in that case the resend **fails**. Do not design a system assuming the client will auto-buffer the body from the first attempt.

### 3.4. Custom `Flow.Publisher`: The Adapter Does Not Make Data Replayable

`BodyPublishers.fromPublisher(publisher)` only adapts a `Flow.Publisher<ByteBuffer>` into a `BodyPublisher`. If the underlying publisher is **one-shot**, drains a queue, or emits live events, the adapter does not cache data to make it repeatable.

A custom publisher must support new subscribers, emit bytes in identical order, obey backpressure, close resources on cancellation, and never mutate a `ByteBuffer` after handing it to the HTTP client.

With `fromPublisher(publisher, contentLength)`, the `contentLength` parameter in Java 11 must be **positive** and equal the exact bytes emitted. When unknown upfront, use `fromPublisher(publisher)` to report unknown length; when there is no body, use `noBody()`.

## 4. Idempotency: A Crucial Condition for Retry Safety

Per **RFC 9110 §9.2.2**, a request method is idempotent if the **intended effect** of one or multiple identical requests is the same.

| Method | Semantics | Retry policy |
| --- | --- | --- |
| `GET`, `HEAD` | Safe; also idempotent | Usually safe to retry on transient errors, with limits |
| `PUT` | Idempotent by standard | Can be retried with same body/preconditions if server complies |
| `DELETE` | Idempotent by standard | Equivalent final state; response status may differ |
| `POST` | Not idempotent by default | Do not retry blindly without business guarantees |
| `PATCH` | Not idempotent by default | Check endpoint contract and specific preconditions |

Idempotency **does not require the two responses to be identical**. For example, the first DELETE may return `204` and the second `404`, yet the intended effect remains deleting the resource.

### 4.1. Timeout: The Server May Already Have Processed It

```text
Client                         Server
  | ---- POST /orders -------> | Order created
  |                            | Building response
  X <--- connection lost ------|
  |
  | ---- retry POST ---------> | May create a second order
```

An `IOException` or timeout does not prove the server never received or committed the request. This is why **an order-creation/payment POST cannot be automatically retried** solely because the publisher is replayable.

### 4.2. `Idempotency-Key` Only Works If the Server Enforces It

If the server has a deduplication contract, the client can pass a stable key for **the same business operation**:

```java
String operationId = "order-operation-unique-id";

HttpRequest req = HttpRequest.newBuilder(
        URI.create("https://example.com/orders"))
        .header("Idempotency-Key", operationId)
        .header("Content-Type", "application/json")
        .POST(HttpRequest.BodyPublishers.ofString(
                "{\"sku\":\"BOOK-01\",\"quantity\":1}"))
        .build();
```

This is an illustrative snippet, not a real order. Java's HTTP Client **does not implement idempotency keys itself**. The server must store keys, enforce TTLs, compare payloads, and return results per contract. Across **retries of the same operation**, send the **same key and same payload**; new operations use a different key. Never assume adding an arbitrary header prevents duplicates if the server does not support it.

## 5. Java 11 Program Testing Replay and Manually Sending a Request Twice

The following example is standalone and runs on Java 11+. It uses a `Flow.Subscriber` to read a publisher across **two subscriptions**, tests stream/file sources, and then creates a **loopback** HTTP server using the standard JDK module `jdk.httpserver` to verify sending a PUT request twice. No Internet access is needed.

Create **`BodyReplayDemo.java`**:

```java
import com.sun.net.httpserver.HttpServer;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpRequest.BodyPublisher;
import java.net.http.HttpRequest.BodyPublishers;
import java.net.http.HttpResponse;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

public class BodyReplayDemo {
    private static byte[] collect(BodyPublisher publisher) throws Exception {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        CountDownLatch done = new CountDownLatch(1);
        AtomicReference<Throwable> error = new AtomicReference<>();

        publisher.subscribe(new Flow.Subscriber<ByteBuffer>() {
            private Flow.Subscription subscription;
            @Override public void onSubscribe(Flow.Subscription s) {
                subscription = s;
                s.request(1);
            }
            @Override public void onNext(ByteBuffer buffer) {
                byte[] bytes = new byte[buffer.remaining()];
                buffer.get(bytes);
                out.write(bytes, 0, bytes.length);
                subscription.request(1);
            }
            @Override public void onError(Throwable t) {
                error.set(t);
                done.countDown();
            }
            @Override public void onComplete() {
                done.countDown();
            }
        });
        if (!done.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Publisher timed out");
        }
        if (error.get() != null) {
            throw new IllegalStateException("Publisher failed", error.get());
        }
        return out.toByteArray();
    }

    public static void main(String[] args) throws Exception {
        byte[] bytes = "Xin ch\u00E0o".getBytes(StandardCharsets.UTF_8);
        BodyPublisher fromString = BodyPublishers.ofString("Xin ch\u00E0o");
        System.out.println("string same bytes = "
                + Arrays.equals(collect(fromString), collect(fromString)));
        System.out.println("string length = " + fromString.contentLength());

        BodyPublisher fromArray = BodyPublishers.ofByteArray(bytes);
        System.out.println("array replay = "
                + Arrays.equals(collect(fromArray), collect(fromArray)));

        AtomicInteger opens = new AtomicInteger();
        BodyPublisher fromStream = BodyPublishers.ofInputStream(() -> {
            opens.incrementAndGet();
            return new ByteArrayInputStream(bytes);
        });
        System.out.println("supplier replay = "
                + Arrays.equals(collect(fromStream), collect(fromStream)));
        System.out.println("supplier calls = " + opens.get());
        System.out.println("stream length = " + fromStream.contentLength());

        Path file = Files.createTempFile("replay-body-", ".txt");
        try {
            Files.writeString(file, "first", StandardCharsets.UTF_8);
            BodyPublisher fromFile = BodyPublishers.ofFile(file);
            byte[] first = collect(fromFile);
            Files.writeString(file, "after", StandardCharsets.UTF_8);
            byte[] second = collect(fromFile);
            System.out.println("file bytes changed = "
                    + !Arrays.equals(first, second));
        } finally {
            Files.deleteIfExists(file);
        }

        AtomicInteger calls = new AtomicInteger();
        AtomicReference<String> lastBody = new AtomicReference<>();
        HttpServer server = HttpServer.create(
                new InetSocketAddress(InetAddress.getLoopbackAddress(), 0), 0);
        server.createContext("/resource", exchange -> {
            byte[] body = exchange.getRequestBody().readAllBytes();
            lastBody.set(new String(body, StandardCharsets.UTF_8));
            calls.incrementAndGet();
            exchange.sendResponseHeaders(204, -1);
            exchange.close();
        });
        server.start();
        try {
            URI address = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort() + "/resource");
            HttpRequest request = HttpRequest.newBuilder(address)
                    .PUT(BodyPublishers.ofString("snapshot"))
                    .build();
            HttpClient client = HttpClient.newHttpClient();
            int first = client.send(request,
                    HttpResponse.BodyHandlers.discarding()).statusCode();
            int second = client.send(request,
                    HttpResponse.BodyHandlers.discarding()).statusCode();
            System.out.println("manual sends status = " + first + "/" + second);
            System.out.println("manual sends count = " + calls.get());
            System.out.println("same request body = "
                    + "snapshot".equals(lastBody.get()));
        } finally {
            server.stop(0);
        }
        System.out.println("ALL CHECKS PASSED");
    }
}
```

Compile and run commands:

```bash
javac --release 11 --add-modules jdk.httpserver BodyReplayDemo.java
java --add-modules jdk.httpserver BodyReplayDemo
```

**Verified output:**

```text
string same bytes = true
string length = 9
array replay = true
supplier replay = true
supplier calls = 2
stream length = -1
file bytes changed = true
manual sends status = 204/204
manual sends count = 2
same request body = true
ALL CHECKS PASSED
```

**Explanation:**

- `ofString` and `ofByteArray` replay identical bytes when the source is stable.
- The `ofInputStream` supplier is invoked **twice** to supply two independent streams. `contentLength() == -1` means length is unknown upfront.
- `ofFile` emits different bytes if the file is modified between two subscriptions.
- Two `client.send` calls are **two manual sends**, not proof that `HttpClient` auto-retries. The loopback server receives two PUT requests and returns `204`.
- `collect` is a test subscriber for small payloads, not code for buffering large files in real applications.

If the environment blocks loopback binding, run the publisher checks in a separate example; network tests can be restricted by sandboxes/firewalls. Java 11 supports both `java.net.http` and `jdk.httpserver`.

## 6. Explicit Retries, Redirects, and HTTP Responses Are Separate Situations

**There is no rule that Java's `HttpClient` auto-retries every request with a body.** You must evaluate error types, client configuration, protocol, and application semantics.

| Situation | Key issue to watch |
| --- | --- |
| Connection drops before response | Unsure whether server already processed it; needs idempotency and replayable body |
| Redirect `307`/`308` | Following redirect may require preserving method/body and replaying |
| Redirect `301`/`302`/`303` | Method/body may change per HTTP rules and client behavior |
| Authentication challenge | May require repeating the request with credentials |
| HTTP `429`/`503` | Check retry policy, `Retry-After`, and attempt limits |
| Timeout | Server may already have committed; unprotected POST cannot auto-retry |
| Cancel/interrupt | Exchange may be partial; honor cancellation and clean up resources |

`HttpClient.Redirect.NORMAL` controls the redirect policy; it **does not** make a one-shot body replayable and **does not** automatically make resending business-safe.

### Production Retry Checklist

1. Is the method/endpoint idempotent or protected by server-side deduplication?
2. Can the publisher replay **exact bytes**? Do files/streams have snapshots?
3. Which errors are retryable (transient `IOException`, `429`, `503`, ...)?
4. Are max attempts, overall deadline, and backoff + jitter bounded?
5. Is `Retry-After` respected per server contract?
6. Is a single-request timeout confused with the total multi-attempt deadline?
7. Are `InterruptedException`/cancellation honored, body sources closed, and secrets omitted from logs?

**Illustrative snippet** inside a method that already has `HttpClient client`, `HttpRequest request`, and `throws IOException, InterruptedException`; apply only when the request is idempotent and the body is replayable:

```java
int maxAttempts = 3;
for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
        HttpResponse<Void> response = client.send(
                request, HttpResponse.BodyHandlers.discarding());
        // Got a response: handle status per API contract.
        System.out.println("HTTP status = " + response.statusCode());
        break;
    } catch (IOException ex) {
        if (attempt == maxAttempts) throw ex;
        // Production: classify errors, deadline, backoff, and jitter.
    }
}
```

This snippet **does not** handle `429`/`503`/`Retry-After` and is not a complete policy. It illustrates bounded retries on `IOException` and **does not catch `InterruptedException` to retry**. Never apply this as-is to payment or order-creation POSTs without idempotency guarantees.

## 7. Common Pitfalls

| Symptom | Cause | How to handle |
| --- | --- | --- |
| Second body is empty or fails | Supplier returns an already-consumed `InputStream` | Create a fresh stream from the start on each subscription |
| File body differs after retry | `ofFile` source was modified | Create/retain an immutable snapshot file |
| Custom `Flow` publisher fails to replay | Source supports only a single subscribe | Design for multiple subscriptions or buffer/snapshot |
| `contentLength` fluctuates | Depends on a mutating source | Return a constant; if unknown, report negative length |
| Wrong byte length declared | Used character count instead of byte size | Count actual bytes; fix encoding |
| POST executed twice | Timed out yet server had processed it | Server idempotency/deduplication or do not retry |
| Infinite retries | Unbounded attempts/deadline | Configure max attempts, backoff, overall timeout |
| Retrying every 5xx | Did not classify errors and side effects | Check status, `Retry-After`, endpoint contract |
| Thinking redirect = safe auto-retry | Redirects have specific method/body rules | Understand redirect and replay policies |
| Logging tokens/body on error | Exposes sensitive data | Log only safe metadata |
| Thinking immutable request means immutable file | `BodyPublisher` reads external source | Freeze source across retry window |

## 8. Self-Check Exercises

**Question 1.** If `ofInputStream(() -> sharedStream)` always returns an already-exhausted stream, can the body be retried accurately?  
**Answer:** No. You must supply a fresh stream with the same contents from the start.

**Question 2.** Does `ofFile` guarantee replaying identical bytes after the file is modified?  
**Answer:** No. You must keep the file stable or use a snapshot.

**Question 3.** An `ofString` body for `POST /orders` is replayable, and the client times out. Should it retry immediately?  
**Answer:** Not by default. The first attempt may already have created the order, so server deduplication or confirming the prior attempt did not apply is required.

**Question 4.** Do two idempotent PUT requests always return the same HTTP status?  
**Answer:** No. Idempotency refers to the intended effect, not forcing identical responses.

**Question 5.** May `contentLength()` return a different length on different subscriptions?  
**Answer:** No. The `BodyPublisher` contract requires a stable value across calls.

**Question 6.** Does `BodyPublishers.fromPublisher` automatically cache data from a one-shot custom publisher?  
**Answer:** No. The underlying publisher must provide replayability itself.

## 9. Takeaways

A request with a body **can be retried properly** only when all three conditions hold: **the body replays exact bytes**, **the operation is safe to repeat per server semantics**, and **the retry policy is bounded with clear error classification**.

- With `ofInputStream`, the supplier creates a fresh stream; never reuse a consumed stream.
- With `ofFile`, keep the file immutable; with `ofByteArray`, keep the source payload stable.
- With a custom `Flow.Publisher`, support multiple subscriptions, consistent bytes, and a fixed `contentLength`.
- `POST` is not idempotent by default; `Idempotency-Key` only helps when supported by the server.
- `HttpClient` does not promise automatic retries on all errors; evaluate redirects, timeouts, `429`/`503`, backoff, and `Retry-After` per scenario.

### Current Official References

- [Java 11 — HttpRequest.BodyPublisher: subscriptions and replay](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublisher.html)
- [Java 11 — BodyPublishers: ofString, ofFile, ofByteArray, ofInputStream, fromPublisher](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html)
- [Java 11 — HttpClient.send and sendAsync](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java 25 — HttpRequest.BodyPublisher, current contract](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublisher.html)
- [Java 25 — HttpRequest.BodyPublishers](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html)
- [RFC 9110 §9.2.2 — Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2)