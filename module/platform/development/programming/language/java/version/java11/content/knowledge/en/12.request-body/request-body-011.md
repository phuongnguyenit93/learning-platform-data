# Bounding Size, Resources, and Emission Rate for Request Bodies (Java 11+)

## Objective

When sending an HTTP request with a large body (uploading images, documents, backups, or continuously generated data), an application needs to control **three distinct budgets**:

1. **Size:** a single request must not send more bytes than permitted.
2. **Resources:** do not hold the whole body on the heap, do not open unbounded files/streams/connections, and do not launch too many concurrent uploads.
3. **Emission rate:** limit how much source data is supplied over time, avoiding overloading the network or receiver.

In **Java 11**, `java.net.http.HttpRequest.BodyPublisher` lets applications emit request content via the `Flow.Publisher<ByteBuffer>` mechanism. Standard publishers like `ofFile(...)`, `ofInputStream(...)`, and `fromPublisher(...)` continue to be supported in modern JDKs. However, **there is no built-in `HttpRequest.Builder.maxBodyBytes(...)` call that automatically enforces all three budgets**: you must select the right publisher, check limits, and throttle at the appropriate layer.

After this lesson, you will be able to choose APIs by data size, distinguish backpressure from bandwidth throttling, write a runnable Java 11 program to upload from a file with byte limits and pacing, and design protections for both client and server.

## 1. Where Does `BodyPublisher` Operate in the HTTP Client?

Typical data flow:

```text
File / InputStream / generated data
       |
       | read incrementally, check quota, pace source
       v
HttpRequest.BodyPublisher
       |  Flow.Publisher<ByteBuffer>
       |  onSubscribe / request(n) / onNext / onComplete
       v
HttpClient (HTTP/1.1 or HTTP/2, TLS, socket)
       |
       v
Server: authenticate, bound body, store/consume content
       |
       v
HttpResponse: status + headers + response body
```

These layers **are not the same**:

- **`BodyPublisher`** supplies outbound bytes; it does not guarantee those bytes were successfully saved by the server.
- **`HttpClient`** manages sending data, protocols, connections, and errors. One client can send many requests; there is no need to create a new client just to upload another file.
- **The server** must validate the actual received request body itself. Client-side limits are a safeguard, **not sufficient security for the server**.
- **`HttpResponse.BodyHandler`** handles the **response** direction; do not confuse `BodyPublishers.ofFile(...)` for **uploads** with `BodyHandlers.ofFile(...)` for **downloads**.

Per Javadoc, `HttpRequest.BodyPublisher` is a `Flow.Publisher<ByteBuffer>`. When sending a request, `HttpClient` subscribes to receive data. If a request needs to be re-sent for a valid reason, the publisher may be **subscribed to again**; the data source must have a clear replay or failure strategy.

## 2. Choosing a Publisher by Data Size and Form

| Java 11+ Publisher | Source | Costs and limits to note | When suitable |
| --- | --- | --- | --- |
| `BodyPublishers.ofString(text)` | Existing `String` | String is already in RAM; encoding creates bytes | Small JSON/text |
| `BodyPublishers.ofByteArray(bytes)` | `byte[]` array | Whole array is already on the heap | Small, precomputed payloads |
| `BodyPublishers.ofFile(path)` | File on disk | Can read file while sending without building a full `byte[]` | File uploads with a known path |
| `BodyPublishers.ofInputStream(supplier)` | `InputStream` opened on demand | Streaming; length usually unknown upfront | Dynamic sources or when wrapping stream for control |
| `BodyPublishers.fromPublisher(flowPublisher)` | Custom `ByteBuffer` publisher | Must strictly maintain `Flow` contract | Specialized async/reactive pipelines |
| `BodyPublishers.fromPublisher(flowPublisher, length)` | Custom publisher + known length | `length` is the **exact byte count** to emit, not a "maximum byte count" | Protocols requiring exact length |

Sample snippet for an existing file whose size is checked beforehand:

```java
long bytes = Files.size(file);
if (bytes > maxBytes) {
    throw new IOException("Upload too large");
}
HttpRequest.BodyPublisher publisher =
        HttpRequest.BodyPublishers.ofFile(file);
```

**This is an illustrative snippet**, not a standalone program: it requires `Path file`, `long maxBytes`, and imports for `Files`, `IOException`, and `HttpRequest`. Reading the whole file via `Files.readAllBytes(file)` before sending is **unnecessary** if the goal is simply uploading the file's contents.

**Do not assume `ofFile` guarantees strictly constant memory**: the client, TLS, body publisher, response, and concurrent requests still allocate buffers. The benefit is avoiding **the application itself holding the entire file** as a single array or string.

### Publisher Content Length

`publisher.contentLength()` returns:

- `0`: empty body.
- Positive number: **exact byte count** declared.
- Negative number, typically `-1`: length **unknown** before emission.

Do not read `contentLength() == -1` as "unlimited body". It merely means the publisher **does not announce the size beforehand**. For example, `ofInputStream(...)` can report `-1` even when the source is only 8 KiB. That is separate from a business rule like "do not send more than 16 KiB".

With `fromPublisher(publisher, length)`, the positive `length` must **equal the exact number of bytes to emit**; never pass `MAX_UPLOAD_BYTES` expecting the client to truncate at the quota. If the publisher emits fewer or more bytes than the declared length, transmission may fail or corrupt HTTP framing per contract.

## 3. Bounding Size: Pre-Checks and Read-Time Enforcement

If you have a file path, a sensible first step is checking:

```java
long size = Files.size(file); // bytes on disk
if (size > MAX_BYTES) {
    throw new IOException("File exceeds upload budget");
}
```

This is an **illustrative snippet** inside a method handling `IOException` with variable `Path file`; `MAX_BYTES` is an application-defined policy.

The advantage is **early rejection**, avoiding opening connections and sending data if the file is too big. Yet this check **is not enough in every situation**:

- The file may change between `Files.size(file)` and when the publisher reads it (**time-of-check/time-of-use**, TOCTOU).
- The source may have no upfront size: sensor streams, on-the-fly generated data, or decompressed data.
- Transformed content (encoding, compression, multipart framing) may have a **wire length different from the source file length**.
- If the limit applies to the **outbound request body**, measure bytes **after body-forming transformations**, not Java character length or line count.

Therefore, for data that is not completely trusted, place a **byte counter on the actual emission stream**. When about to exceed the quota, **fail with an error rather than returning a fake EOF**. A fake EOF could cause the server to receive a truncated file and treat the request as complete.

A byte-limiting stream can wrap an `InputStream` inside `BodyPublishers.ofInputStream(...)`. The complete example in Section 6 performs both preflight and read-time checks.

### Be Careful with Units

- `Files.size(path)`, `BodyPublisher.contentLength()`, and HTTP `Content-Length` are measured in **bytes**.
- `String.length()` is measured in **UTF-16 units**, not UTF-8 bytes.
- For JSON or Unicode payloads, measure **encoded bytes**, not character counts as the upload limit.
- One MiB = **1,048,576 bytes**; one decimal MB = **1,000,000 bytes**. Document units explicitly in configs and APIs.

## 4. Bounding Resources: Memory, File Handles, and Concurrent Uploads

### Avoid Loading Large Bodies into RAM

**Avoid for arbitrarily large files:**

```java
byte[] entireFile = Files.readAllBytes(file);
HttpRequest.BodyPublisher body =
        HttpRequest.BodyPublishers.ofByteArray(entireFile);
```

This is an illustrative snippet. It allocates an array matching the entire file size, increasing heap and GC pressure. If the file is already on disk, `BodyPublishers.ofFile(file)` is usually the simpler choice. If you need counting/rate-limiting while reading, wrap an `InputStream` and use `ofInputStream(Supplier)`.

### Limiting Concurrent Uploads

Even when **each** upload uses a small buffer, **thousands of concurrent uploads** can still tie up too many sockets, TLS states, futures, file descriptors, and bandwidth. Bound **concurrency**, independently of body size.

**Synchronous illustrative snippet** can use a `Semaphore`:

```java
Semaphore slots = new Semaphore(3);

slots.acquire(); // Can throw InterruptedException
try {
    HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString());
    // Handle status/response.
} finally {
    slots.release();
}
```

This snippet requires pre-built `client`/`request` variables and imports for `java.util.concurrent.Semaphore` and `java.net.http.HttpResponse`; `send` can throw `IOException` and `InterruptedException`. To take effect across **multiple requests**, those requests must **share the same `Semaphore`**, not create a fresh semaphore per send. `3` is only an illustrative number, not a fixed recommendation.

With `sendAsync()`, hold the permit **until the request finishes** (for example, releasing inside `whenComplete`), not right after `sendAsync` returns the future. Also release the permit if building or initiating the request fails.

### Closing and Canceling Resources Properly

- `ofInputStream(supplier)` opens a stream on demand; each subscription should receive a **fresh stream readable from the start**, and it must be closed on completion or abort.
- If building a custom `BodyPublisher`, handle `cancel()`, `onError`, and `onComplete`, closing files/channels/queues at the right time; never leave the publisher holding resources indefinitely.
- Do not create a new `HttpClient` for every upload just because requests target different files. Reusing a client across compatible config and security boundaries enables connection reuse.
- In Java 11, `HttpClient` **has no** public `close()`; lifecycle APIs such as `close()/shutdown()` were introduced in Java 21. Do not copy Java 21 `try (HttpClient client = ...)` blocks into programs required to compile with `--release 11`.
- Consuming the body and closing the response does not mean the server successfully saved the file. Check the final status and business contract.

## 5. "Backpressure" Is Different from "Bytes-Per-Second Rate Limiting"

`BodyPublisher` follows Java's `Flow` Reactive Streams API. The HTTP client subscriber may call:

```java
subscription.request(n);
```

Here `n` is the number of **`ByteBuffer` items** requested, **not bytes**, not "n HTTP requests", and not bytes/second.

If the publisher receives demand for 2 buffers:

- It may emit at most 2 `onNext(buffer)` signals within that demand.
- One buffer might hold 512 B; another might hold 64 KiB. Demand of 2 **does not** mean only 2 bytes may be sent.
- The publisher must not emit past demand; it must support cancellation and deliver signals in proper order.
- If writing a custom publisher, **never mutate or reuse a `ByteBuffer` after emitting it to the client**; the Javadoc forbids touching buffer contents after publishing.

**Backpressure regulates relative consumption pace between producer and subscriber**, yet it does not guarantee a physical bandwidth cap such as 100 KiB/s. HTTP/2 flow control is also a different mechanism from application quotas.

To bound **data emission rate**, you need a dedicated mechanism:

- **Time-based pacing** while reading the source (as in the example): delays supplying new bytes to the publisher.
- **Token bucket / leaky bucket** by byte count to permit bounded bursts and a configurable average rate.
- **Scheduler + demand-compliant `Flow.Publisher<ByteBuffer>`** for large-scale reactive systems, avoiding blocking multiple reader threads.
- **Bounding aggregate throughput across uploads** using a shared rate limiter, rather than only per-request limits.

**A rate limiter at the source only throttles how fast the application feeds bytes**; the transport still has buffers and may send bytes onto the socket in varying bursts. Thus it is not an exact guarantee that Wi-Fi/TCP will never transmit more than X bytes in every tiny time window.

## 6. Runnable Program: Body with Byte Budget and Pacing

The following example creates an **8 KiB** file and a loopback HTTP server; enforces a **maximum of 16 KiB**; and uses a wrapper `InputStream` that tracks bytes read and paces feeding data at a nominal rate of **128 KiB/s**. The server also bounds actual received bytes and returns `413 Content Too Large` if exceeded.

This is a pedagogical demonstration of the mechanism, **not a production rate limiter**: calling `sleep(...)` inside `InputStream.read(...)` can block HTTP client threads. In systems with hundreds of concurrent uploads, use a controlled rate limiter, async scheduling, bounded queues, monitoring, and concurrency limits.

**File: `UploadBudgetDemo.java`** (Java 11+).

```java
import com.sun.net.httpserver.HttpServer;
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.InterruptedIOException;
import java.io.OutputStream;
import java.io.UncheckedIOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.Arrays;
import java.util.concurrent.TimeUnit;

public class UploadBudgetDemo {
    private static final long MAX_BYTES = 16 * 1024;
    private static final long BYTES_PER_SECOND = 128 * 1024;

    private static final class BudgetedPacedInputStream
            extends FilterInputStream {
        private final long maxBytes;
        private final long bytesPerSecond;
        private final long started = System.nanoTime();
        private long sent;

        BudgetedPacedInputStream(
                InputStream in, long maxBytes, long bytesPerSecond) {
            super(in);
            if (maxBytes < 0 || bytesPerSecond <= 0) {
                throw new IllegalArgumentException(
                        "Invalid budget or rate");
            }
            this.maxBytes = maxBytes;
            this.bytesPerSecond = bytesPerSecond;
        }

        @Override
        public int read() throws IOException {
            byte[] one = new byte[1];
            int count = read(one, 0, 1);
            return count == -1 ? -1 : one[0] & 0xff;
        }

        @Override
        public int read(byte[] bytes, int offset, int length)
                throws IOException {
            java.util.Objects.checkFromIndexSize(
                    offset, length, bytes.length);
            if (length == 0) {
                return 0;
            }

            long remaining = maxBytes - sent;
            if (remaining == 0) {
                if (in.read() == -1) {
                    return -1;
                }
                throw new IOException(
                        "Request body exceeds byte budget");
            }

            int allowed = (int) Math.min(
                    1024L, Math.min(remaining, (long) length));
            int count = in.read(bytes, offset, allowed);
            if (count <= 0) {
                return count;
            }

            sent += count;
            long targetNanos =
                    sent * 1_000_000_000L / bytesPerSecond;
            long elapsedNanos = System.nanoTime() - started;
            long delayNanos = targetNanos - elapsedNanos;
            if (delayNanos > 0) {
                try {
                    TimeUnit.NANOSECONDS.sleep(delayNanos);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    throw new InterruptedIOException(
                            "Paced upload interrupted");
                }
            }
            return count;
        }
    }

    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile(
                "upload-budget-", ".bin");
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/upload", exchange -> {
            long count = 0;
            byte[] block = new byte[2048];
            boolean exceeded = false;
            try (InputStream input =
                    exchange.getRequestBody()) {
                int size;
                while ((size = input.read(block)) != -1) {
                    count += size;
                    if (count > MAX_BYTES) {
                        exceeded = true;
                        break;
                    }
                }
            }

            int status = exceeded ? 413 : 200;
            byte[] reply = (exceeded
                    ? "too-large"
                    : "received=" + count)
                    .getBytes(StandardCharsets.UTF_8);
            exchange.sendResponseHeaders(
                    status, reply.length);
            try (OutputStream output =
                    exchange.getResponseBody()) {
                output.write(reply);
            }
        });

        try {
            byte[] block = new byte[1024];
            Arrays.fill(block, (byte) 'A');
            try (OutputStream out =
                    Files.newOutputStream(file)) {
                for (int i = 0; i < 8; i++) {
                    out.write(block);
                }
            }

            long fileBytes = Files.size(file);
            if (fileBytes > MAX_BYTES) {
                throw new IOException(
                        "File exceeds upload budget");
            }

            server.start();
            HttpRequest.BodyPublisher publisher =
                    HttpRequest.BodyPublishers.ofInputStream(
                            () -> {
                try {
                    return new BudgetedPacedInputStream(
                            Files.newInputStream(file),
                            MAX_BYTES,
                            BYTES_PER_SECOND);
                } catch (IOException ex) {
                    throw new UncheckedIOException(ex);
                }
            });

            URI uri = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort()
                    + "/upload");
            HttpRequest request =
                    HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(15))
                    .header("Content-Type",
                            "application/octet-stream")
                    .POST(publisher)
                    .build();

            HttpClient client =
                    HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .connectTimeout(Duration.ofSeconds(3))
                    .build();
            HttpResponse<String> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));

            System.out.println("fileBytes=" + fileBytes);
            System.out.println(
                    "publisherLength=" + publisher.contentLength());
            System.out.println("status=" + response.statusCode());
            System.out.println("body=" + response.body());
        } finally {
            server.stop(0);
            Files.deleteIfExists(file);
        }
    }
}
```

### Run Commands

Save with the exact name `UploadBudgetDemo.java`, from the directory containing the file:

```bash
javac -encoding UTF-8 UploadBudgetDemo.java
java UploadBudgetDemo
```

Or check Java 11 compatibility on a newer JDK:

```bash
javac --release 11 -encoding UTF-8 UploadBudgetDemo.java
java UploadBudgetDemo
```

**Exact stdout from a verified run:**

```text
fileBytes=8192
publisherLength=-1
status=200
body=received=8192
```

The example was **compiled with `javac --release 11`** and actually executed. There is no upload timing printed in stdout because measured duration depends on the OS, CPU load, and scheduling, rather than being a fixed value.

`HttpServer` belongs to the JDK `jdk.httpserver` module. This is a local server used to reproduce results without Internet access, not a production upload server. In restricted module configurations, the `jdk.httpserver` module must be included to run the example.

### Detailed Explanation

**One: memory.** The 8 KiB file is built from a `byte[1024]` written 8 times. When uploading, `ofInputStream` opens `Files.newInputStream(file)` on demand, never calling `Files.readAllBytes(file)`.

**Two: pre-send check.** `Files.size(file)` is compared against `MAX_BYTES = 16 * 1024`. Files larger than 16 KiB are rejected before building and executing the HTTP request in the example.

**Three: read-time limit.** `BudgetedPacedInputStream` reads at most 1,024 bytes per call and accumulates `sent`. Upon reaching the budget while the source **still has bytes**, it throws `IOException` instead of silently truncating the body. This guards against the source growing after the size check or sources with unknown initial size. This budget applies **per `InputStream`/subscription instance**, and does not automatically cap total bytes transmitted across all retries.

**Four: approximate pacing.** After each chunk, the stream calculates how many nanoseconds should have elapsed for `sent` bytes at `BYTES_PER_SECOND`, and sleeps for the remaining deficit. It regulates **data feeding pace from the source**, not exact packet departure timing from the socket; if scheduling falls behind, subsequent reads may proceed faster to "catch up" to the average rate from start.

**Five: source replay.** The supplier creates a **fresh stream per invocation**. That is a sound design when the HTTP client needs to replay the body due to redirects/authentication/retries under allowed conditions. The file must stay intact and readable until the request truly finishes.

**Six: independent server check.** The server counts **actual received bytes** and has a branch returning `413` when exceeding quota. Even with client-side quotas, the server must protect itself. On oversized requests, the server closing the request stream and responding early can cause the client to observe `413` or a transmission/connection-closed error depending on timing; do not write tests expecting only one single outcome in that race condition.

**Seven: results.** `publisherLength=-1` means the publisher **does not pre-announce content length**. It is not evidence that the payload is infinite. `received=8192` is the byte count measured by the server, while `200` is the HTTP status returned by the demo server logic.

**Eight: resource management.** `try-with-resources` is used for read/write streams, and `finally` stops the server and deletes the temp file. In Java 11, there is no `HttpClient.close()` as in Java 21+; the short example's client exits with the process.

## 7. Rate Limiting Across Multiple Requests: Avoiding Per-Request Limits Multiplying

Suppose each request is configured at **128 KiB/s**, yet the application launches 50 concurrent requests. Total byte feeding throughput can approach **50 × 128 KiB/s** under favorable conditions. **A per-request cap is not a service-wide cap.**

If the organization has only one global upload budget:

1. Create **a single shared rate limiter** across uploads, metered in bytes (not just request count).
2. Combine with a **concurrency limiter** so active files/sockets/futures cannot grow without bound.
3. Distinguish **burst allowance** from **sustained rate**. A token bucket can allow a brief burst and then throttle to the average rate.
4. Set per-tenant/capacity limits, queue fairness, and timeouts when an upload waits too long for tokens.
5. Measure bytes emitted, token wait time, active uploads, server rejections, and completion states.

Do not use unbounded `Thread.sleep()` across hundreds of worker threads to build a global rate limit. For large async/reactive applications, use a publisher with non-blocking scheduling, token counters, and bounded buffers, **while still obeying `Flow.Subscription.request(n)` and `cancel()`**.

### Notes on Custom `Flow.Publisher<ByteBuffer>` Implementations

A custom publisher must ensure:

- `onSubscribe(subscription)` obeys the contract.
- Emits `onNext(buffer)` only while demand remains; `request(n)` with `n <= 0` is an invalid request.
- Emits `onComplete()` or `onError(...)` at the right time and emits nothing after a terminal signal.
- `cancel()` stops work as soon as possible, closes files, stops reading, and frees queues.
- Does not keep unbounded `ByteBuffer`s in memory queues; buffers are emitted only when demand and memory budgets permit.
- Never modifies a `ByteBuffer` after handing it to the HTTP client.
- Supplies identical data if re-subscribed for valid retries; never auto-replays operations with side effects without an idempotency policy.

Use `BodyPublishers.fromPublisher(custom)` for unknown length or the overload with exact `contentLength` when appropriate. For normal business use cases, **prefer the built-in publishers**; writing a reactive publisher from scratch introduces concurrency, cancellation, and memory bugs far more easily than its benefits justify.

## 8. Client and Server Must Have Two Independent Layers of Defense

Not only the client, but the **server** receiving uploads also needs rules for size, time, and resource counts:

| Risk | What the client should do | What the server should do |
| --- | --- | --- |
| Oversized body | Check source size + byte counter while emitting | Check headers **and** actual received bytes; return `413` when appropriate |
| Unknown-length source | Stream with quota; do not treat `-1` as unlimited | Enforce byte-count budgets even when HTTP uses chunked |
| Slow / stalled upload | Timeouts, deadlines, cancel, wait & concurrency bounds | Read/idle timeouts, minimum throughput limits if appropriate, slow-upload protection |
| Too many uploads | Semaphore, bounded queues, global rate limiter | Per-user/IP/tenant quotas, admission control, `429` when appropriate |
| Heap/file/disk exhaustion | Avoid loading whole files, close streams, bound sources | Limit storage usage, stream to quota-bounded temp areas, clean failed files |
| Retry after timeout | Idempotency keys/upload sessions and status checks | Implement deduplication contracts and upload resume if needed |
| Malicious content | Do not trust filenames; protect tokens | Authenticate, validate actual formats, MIME, paths/names, permissions, and storage isolation |

**HTTP `413 Content Too Large`** is the server response rejecting a request because **the request content exceeds the limit**, per RFC 9110. Do not use it to represent every quota/concurrency error; for instance, too many requests normally calls for another policy and status such as `429 Too Many Requests` when appropriate.

### HTTP Transfer Framing Does Not Enforce Quotas Automatically

- If content length is known, the HTTP client can send the exact length per protocol version.
- When length is unknown on HTTP/1.1, transport may use `Transfer-Encoding: chunked`; HTTP/2 uses protocol DATA frames/flow control.
- **Chunked transfer encoding is not a resumable multi-part upload** and imposes no content limits.
- `Content-Length`, even if present, **must never be blindly trusted by the server**. The server must count actual bytes read, enforce quotas, and validate protocol conformance.

## 9. Timeouts, Cancellation, and Retries Do Not Mean "The Upload Never Happened"

You can set a timeout when building the request:

```java
HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofMinutes(2))
        .POST(publisher)
        .build();
```

This is an illustrative snippet with existing `URI uri`, `BodyPublisher publisher`, and imports for `HttpRequest`, `Duration`.

However:

- **Timeouts** do not enforce byte or byte/second limits. `connectTimeout` covers new connections; request timeout does not replace quotas.
- When `send()` throws `IOException`, the server **may already have received part or all of the body**. Do not retry unconditionally, especially POSTs with side effects.
- When `sendAsync()` finishes abnormally or is canceled via `cancel()`, cancellation is normally **best effort**; do not assume the server never processed it.
- A publisher may receive a **new subscription** if the request needs to replay. Wrap fresh streams properly, yet per-subscription quotas **do not** replace a total cap across all retries.
- If large-file retry/resume is required, use upload sessions, IDs, offsets/checksums, and an explicit API contract; HTTP body chunking does not automatically provide resumability.

A safe practice is maintaining an **idempotency key** when supported by the API, checking upload ID/server status before retrying, and bounding retry attempts and backoff. The source file must remain stable across attempts if the server expects identical contents.

## 10. When to Use `expectContinue(true)`?

`HttpRequest.Builder.expectContinue(true)` (Java 11+) asks the server for an initial response—usually **`100 Continue`** or an early rejection—before the client starts emitting the body. For very large files, it can help avoid sending the body if the server rejects immediately based on headers.

```java
HttpRequest request = HttpRequest.newBuilder(uri)
        .expectContinue(true)
        .POST(publisher)
        .build();
```

This is only an illustrative snippet; not every server handles it quickly or uniformly, and the wait step can add latency. Do not use `expectContinue` in place of quotas/streaming, size checks, or authentication. In particular, `100 Continue` is an **interim** response; the application still needs to check the **final** response.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Reading multi-GB files with `readAllBytes` then `ofByteArray` | Heap memory grows with file size | Use `ofFile` or `ofInputStream` |
| Relying solely on `Files.size` to decide | File can change, or source size unknown | Add a byte counter while reading |
| Returning `-1` as EOF upon hitting byte quota while source still has data | Server may treat a truncated file as complete | Throw an explicit error; never silently truncate |
| Calling `fromPublisher(pub, MAX_BYTES)` thinking `MAX_BYTES` is a quota | `length` is the **exact** byte count, not a max | Enforce quotas separately; only declare exact length |
| Setting a wrong `Content-Length` manually | Framing/protocol error or rejected by client | Rely on the publisher and body contract |
| Treating `Flow.request(5)` as asking for 5 bytes | Demand counts **buffers/`onNext` calls**, not bytes | Separate backpressure from byte-based limiters |
| Publisher emitting past demand or failing to close on cancel | Flow errors, hangs, memory/file-descriptor leaks | Obey subscription and manage resources |
| Limiting only 100 KiB/s **per request** while running 100 requests | Total throughput can get too high | Global limiter + concurrency limit |
| Calling `Thread.sleep` on too many I/O threads to throttle | Thread starvation and higher latency | Production-grade async scheduler/rate limiter |
| Checking only `Content-Length` on the server | Sources/chunked may omit length | Count actual received bytes and reject overages |
| Confusing `Content-Length` with `String` character size | Wrong on Unicode and transformed bodies | Count bytes at the sending layer |
| Reusing an already-read `InputStream` on subsequent subscribes | Retries/redirects send empty body or fail | Supplier returns a fresh stream with stable content |
| Treating timeout as proof the server did not save data | Creates duplicate uploads on retry | Idempotency keys and status checks |
| Concluding demo pacing guarantees exact network bandwidth | Socket/TLS/OS buffering and scheduling vary | Measure wire-level throughput and enforce global policies |
| Forgetting server-side request size limits | External clients can bypass all client quotas | Server always checks independently and returns `413` |

## 12. Exercises and Review Questions

**Exercise 1 — Computing the budget.** A file is 20 KiB and the maximum budget is 16 KiB. What should the program send? **Answer:** nothing; reject upfront and report an error. If the file grows after preflight, the stream wrapper throws an error upon reaching the quota while seeing remaining source bytes.

**Exercise 2 — Content length.** `BodyPublishers.ofInputStream(supplier).contentLength()` can be `-1`. Does that mean the body is allowed to be infinitely large? **No**; it only means length is unknown when constructing the publisher. Both application and server must still enforce quotas.

**Exercise 3 — Flow demand.** The subscriber calls `request(2)`, and the publisher sends two buffers containing 1 KiB and 8 KiB respectively. How many `Flow` items were delivered? **2**, totaling **9 KiB** of payload; this is neither a 2 B/s rate nor a 2-byte limit.

**Exercise 4 — Changing policy.** In the example, change `MAX_BYTES` to 4 KiB while the file remains 8 KiB. Predict the outcome. **Answer:** the `Files.size(file)` step will throw `IOException` before uploading; because the demo does not catch that exception separately, the four success stdout lines will not print.

**Exercise 5 — Pacing.** Change `BYTES_PER_SECOND` to 32 KiB/s, rerun, and measure elapsed time. Why does stdout still show `received=8192` while elapsed time may vary? Because pacing slows **reading the source**, whereas actual wall-clock duration also depends on the scheduler, network stack, host, and OS.

**Exercise 6 — Total resources.** With 20 uploads at 128 KiB/s each, what is the potential aggregate throughput? **2,560 KiB/s** if all run continuously at full rate. To cap the whole system at 512 KiB/s, you need a **shared rate limiter**, not just per-request limits.

**Exercise 7 — Independent server protection.** Write a test where the server receives an unknown-length request exceeding 16 KiB. Explain why the server must still count actual received bytes and can return HTTP 413, even when a well-behaved client enforces quotas.

**Exercise 8 — Retries.** A large POST upload times out near completion. Can it automatically resend right away? **No**, unless you know whether the server saved the earlier attempt. Design idempotency or upload session/resume.

### Pre-Production Checklist

1. Is maximum size **measured in transmitted bytes**, checked both upfront and during emission if the source can change?
2. Are file/stream sources opened, read incrementally, closed/canceled, and replayable when needed?
3. Do we avoid holding large bodies as `String`/`byte[]` in RAM?
4. Are **concurrency**, queues, threads, file descriptors, timeouts, and per-request/global bandwidth bounded?
5. Do custom publishers obey `Flow`, demand, cancellation, terminal signals, and `ByteBuffer` ownership?
6. Is **backpressure** kept distinct from **bytes-per-second rate limiting**?
7. Does the server enforce its own quotas/timeouts and count actual received bytes regardless of client `Content-Length`?
8. Are final statuses, HTTP 413, retries/idempotency, and upload resume handled as needed?
9. Are memory, actual bytes sent, latency, actual throughput, concurrency, and cancellation measured rather than guessed from config?
10. Is the code verified against the minimum supported JDK to avoid accidentally using newer APIs missing from Java 11?

## Official References

- [Oracle Java SE 11 — HttpRequest.BodyPublishers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html): `ofFile`, `ofInputStream`, `ofByteArray`, `fromPublisher`, and known/unknown length.
- [Oracle Java SE 25 — HttpRequest.BodyPublisher](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublisher.html): `Flow.Publisher<ByteBuffer>`, re-subscription, lifecycle, and `contentLength()`.
- [Oracle Java SE 11 — Flow.Subscription](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/Flow.Subscription.html): `request(n)` counting items, `cancel()`, and valid demand.
- [Oracle Java SE 25 — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): request timeout, POST, and `expectContinue`.
- [Oracle Java SE 25 — HttpClient](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.html): sync/async send APIs and resource management.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): `413 Content Too Large` status, `Content-Length`, and HTTP semantics.
- [OpenJDK JEP 321 — HTTP Client (Standard)](https://openjdk.org/jeps/321): standard Java HTTP Client introduced in Java 11.

**Conclusion:** large bodies must be controlled via **three separate budgets — bytes, resources, and rate**. Streaming publishers reduce the need to hold the entire payload in RAM; byte counters enforce size budgets; time-based limiters and concurrency caps control rate and load. `Flow` and HTTP mechanisms coordinate transmission yet **do not automatically replace application or server quota policies**.