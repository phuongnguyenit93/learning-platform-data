# Java 11 — Testing Large Payloads, Slow Readers, and Mid-Stream Interruptions

**Topic:** Java 11 → Body streaming. This lesson focuses on testing **streamed HTTP response bodies** using the standard `java.net.http.HttpClient` API: processing large payloads without buffering everything in RAM, simulating a **slow consumer**, verifying **early close/cancel**, and detecting **server disconnects before delivering the full body**. The content uses only principles that remain applicable today and APIs present in Java 11; it does not rely on the old incubator HTTP Client, virtual threads, records, or APIs available only in newer Java versions.

**Learning goals:** Understand the lifecycle of `BodyHandlers.ofInputStream()` and `ofPublisher()`; build local fixtures reproducing all three scenarios; measure bytes, integrity, timing, and resources; distinguish valid EOF from truncated bodies; test backpressure, timeouts, and cleanup; avoid unit tests dependent on network timing and random buffering behavior.

## 1. Why does body streaming require a different testing strategy?

For small responses:

~~~java
HttpResponse<byte[]> response = client.send(
    request, HttpResponse.BodyHandlers.ofByteArray());
~~~

This is an **illustrative snippet**: `client`/`request` are already declared. `ofByteArray()` must buffer body data into a byte array before the response completes. This is convenient for small, size-bounded JSON/images, but risky when receiving multi-hundred-MB files or untrusted data.

For large bodies:

~~~java
HttpResponse<InputStream> response = client.send(
    request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    byte[] buffer = new byte[8192];
    int n;
    while ((n = body.read(buffer)) != -1) {
        consume(buffer, 0, n);
    }
}
~~~

This is an **illustrative snippet**, where `consume` is an application method and code must handle `IOException`/`InterruptedException`. `ofInputStream()` is available in Java 11. When `send` returns `HttpResponse<InputStream>`, **headers have arrived, yet the body may not be completely received**. Further reading happens inside the subsequent loop.

Key point: **receiving status 200 and an `InputStream` does not mean the content finished downloading**. Tests must read to a valid EOF, verify byte counts/checksums/schemas, and close the stream on both success and failure paths.

### 1.1. Streaming APIs of Java 11

| BodyHandler | Response return type | Characteristics | Resource rules |
| --- | --- | --- | --- |
| `BodyHandlers.ofByteArray()` | `byte[]` | Buffers entire body in RAM. | Use only when size is bounded. |
| `BodyHandlers.ofString(charset)` | `String` | Buffers and decodes full body. | Not for massive bodies. |
| `BodyHandlers.ofInputStream()` | `InputStream` | Streams incrementally as bytes arrive. | Read to EOF **or close** when stopping. |
| `BodyHandlers.ofLines()` | `Stream<String>` | Decodes line by line. | Consume completely **or close** the Stream. |
| `BodyHandlers.ofPublisher()` | `Flow.Publisher<List<ByteBuffer>>` | Reactive stream; subscriber controls demand. | Subscribe **exactly once**, run to terminal event or cancel. |
| `BodyHandlers.ofFile(path)` | `Path` | Writes body to file. | Control path, disk space, and partial-file cleanup. |
| `BodyHandlers.discarding()` | `Void` | Consumes and discards bytes. | Unsuitable when verifying received body contents. |

`BodyHandlers.ofByteArrayConsumer(...)` exists in Java 11, yet **the subscriber of this factory is not flow-controlled** per the JDK documentation. Do not choose it as proof that "a slow consumer creates safe backpressure" if the callback processes data slowly or blocks.

**Distinguish both directions:** `HttpRequest.BodyPublisher` emits an **outgoing request body to the server**. This lesson primarily covers `HttpResponse.BodyHandler` and `BodySubscriber` receiving an **incoming response body from the server**. When designing bidirectional (upload/download) integration tests, verify producer and consumer separately.

## 2. Three test groups and questions they must answer

### 2.1. Large payloads (large body)

Must prove:

- The client processes **all N bytes** without allocating an N-sized array just to receive data.
- Every `read(buffer)` iteration processes **exactly the `n` bytes just read**, never using `buffer.length` when unfilled.
- Content is not out of order, missing chunks, duplicating chunks, or mis-encoded.
- No abnormal RAM/GC growth proportional to body size caused by **application** retention.
- The body actually terminates normally and HTTP status/schema are valid.
- No resource leaks: close `InputStream`, temp files, and sockets/streams on error branches.

### 2.2. Slow reader (slow consumer)

Must prove:

- The client stays correct when reading few bytes per iteration or pausing between processing steps.
- No unbounded queue is created between the network and downstream.
- Timeout/deadline policies and resource bounds exist when a consumer stays slow for long periods.
- If using `Flow.Publisher`, demand is managed properly; never send `request(n)` signals exceeding processing capacity.
- Slowing down does not inflate final byte counts or alter data ordering.

**Important note:** A `Thread.sleep(2)` after each read **only simulates a slow-consuming application**. OS socket buffers and JDK internal buffers can absorb an entire small response before you observe network backpressure. To prove the producer itself is throttled, use payloads large enough and measure server send rates, queue depth, heap/RSS, and demand state under controlled conditions.

### 2.3. Mid-stream interruption (interrupted transfer)

There are **at least two** distinct scenarios:

1. **Client actively stops reading**: user cancels download, reaches a data limit, or closes `InputStream` early. This is an application-decided behavior, not evidence of faulty server transmission.
2. **Server/network stops early**: the body declared a length yet sent fewer bytes, or the TCP connection reset. This is an **incomplete** download and must not be published as successful.
3. A related scenario is **thread interruption/timeout/future cancellation**. Cancellation timing does not guarantee the server neither sent nor received anything; cleanup and business state must stay separate.

Tests should not expect a single exception class across every OS/JDK/proxy. When the expected byte count is known, detect **missing bytes** whether the library throws `IOException` or hits EOF early. For bodies of unknown length, use checksums, trailers/manifests, or strong framing/schemas to verify completeness per contract.

## 3. Measurable test plan

| Case | Fixture | Primary assertion | Avoid claiming |
| --- | --- | --- | --- |
| Large fixed length | Server generates 2 MiB of byte `'Z'` in 4 KiB blocks | Receives exactly 2,097,152 bytes; all are `Z`. | "Whole JVM heap never exceeds 8 KiB". |
| Slow reader | Server generates 64 KiB; client sleeps briefly after each read | Receives exactly 65,536 bytes, no drops or duplicates. | "Server definitely experienced TCP backpressure". |
| Early close | Server starts sending 2 MiB; client reads 4 KiB then closes | Client read exactly 4,096 bytes and closed resources. | "Server definitely stopped right at byte 4,096". |
| Abrupt truncation | Raw server declares `Content-Length: 32768` but sends 1024 bytes | Detects incomplete body via exception **or** byte count. | Identical exception messages across JDKs. |
| Empty response | Content-Length 0 or status 204 per contract | Valid EOF, not treated automatically as error. | "Every EOF is an error". |
| Unknown length | Chunked HTTP/1.1 or H2 without Content-Length | Monitor framing EOF and separate checksum/schema. | "Missing Content-Length = error". |
| Large concurrency | N concurrent responses, each with a budget | No OOM, no leaks, no cross-request body mixing. | "One passing request proves N requests pass". |

**Core measurements:** expected vs. received byte count; checksum/hash when needed; status and `Content-Type`; latency/throughput (p50/p95/p99); read wait time; failed/timed-out request counts; RSS/heap/GC, CPU, sockets/FDs, open stream counts, and queued unprocessed data. Distinguish **application input/output** metrics from OS/network metrics.

## 4. Complete Java 11 program: all three scenarios in a single run

The following program uses a local `HttpServer` for large payload, slow reader, and early close, and a minimal TCP `ServerSocket` to **intentionally send a truncated HTTP/1.1 response**. It requires only Java 11, needs no Internet access, and has no external dependencies. All endpoints bind to loopback `127.0.0.1` on ephemeral ports.

- `/large` returns 2 MiB of `'Z'` bytes generated **in 4096-byte blocks**, without allocating a 2 MiB array on the server.
- `/slow` returns 64 KiB similarly, while the client sleeps 2 ms after each `read` to simulate a slow consumer.
- `/early` returns 2 MiB; the client reads exactly 4096 bytes and closes the stream before consuming the rest.
- The raw HTTP test sends header `Content-Length: 32768`, then **writes only 1024 bytes** and closes the socket to trigger truncated-body detection.

**Save verbatim as `StreamingLoadDemo.java`:**

~~~java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.EOFException;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Arrays;
import java.util.concurrent.atomic.AtomicBoolean;

public final class StreamingLoadDemo {
    static final int LARGE = 2 * 1024 * 1024;
    static final int SLOW = 64 * 1024;

    private StreamingLoadDemo() {
    }

    static final class Result {
        final long bytes;
        final boolean valid;

        Result(long bytes, boolean valid) {
            this.bytes = bytes;
            this.valid = valid;
        }
    }

    private static void serve(HttpExchange exchange, int size)
            throws IOException {
        byte[] block = new byte[4096];
        Arrays.fill(block, (byte) 'Z');
        try {
            exchange.getResponseHeaders().set(
                "Content-Type", "application/octet-stream");
            exchange.sendResponseHeaders(200, size);
            try (OutputStream out = exchange.getResponseBody()) {
                for (int left = size; left > 0; ) {
                    int n = Math.min(left, block.length);
                    out.write(block, 0, n);
                    left -= n;
                }
            }
        } finally {
            exchange.close();
        }
    }

    static Result consume(InputStream in, boolean slow)
            throws IOException, InterruptedException {
        byte[] buf = new byte[2048];
        long total = 0;
        boolean valid = true;
        int n;
        while ((n = in.read(buf)) != -1) {
            for (int i = 0; i < n; i++) {
                if (buf[i] != (byte) 'Z') {
                    valid = false;
                }
            }
            total += n;
            if (slow) {
                Thread.sleep(2);
            }
        }
        return new Result(total, valid);
    }

    static long readBounded(InputStream in, long maxBytes)
            throws IOException {
        byte[] buf = new byte[2048];
        long total = 0;
        int n;
        while ((n = in.read(buf)) != -1) {
            if (n > maxBytes - total) {
                throw new IOException("Response exceeds byte limit");
            }
            total += n;
        }
        return total;
    }

    private static HttpRequest request(URI uri) {
        return HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(15))
            .GET()
            .build();
    }

    private static Result fetch(HttpClient client, URI uri,
            boolean slow) throws Exception {
        HttpResponse<InputStream> response = client.send(
            request(uri), HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream in = response.body()) {
            if (response.statusCode() != 200) {
                throw new IOException("Unexpected HTTP status");
            }
            return consume(in, slow);
        }
    }

    private static int stopEarly(HttpClient client, URI uri)
            throws Exception {
        HttpResponse<InputStream> response = client.send(
            request(uri), HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream in = response.body()) {
            if (response.statusCode() != 200) {
                throw new IOException("Unexpected HTTP status");
            }
            byte[] buf = new byte[512];
            int total = 0;
            while (total < 4096) {
                int n = in.read(
                    buf, 0, Math.min(buf.length, 4096 - total));
                if (n == -1) {
                    throw new EOFException("Body ended early");
                }
                total += n;
            }
            return total;
        } // Early close: intentionally does not read all 2 MiB.
    }

    private static boolean truncatedResponse(HttpClient client)
            throws Exception {
        InetAddress loopback = InetAddress.getByName("127.0.0.1");
        try (ServerSocket listener =
                 new ServerSocket(0, 1, loopback)) {
            listener.setSoTimeout(5000);
            AtomicBoolean sent = new AtomicBoolean(false);

            Thread sender = new Thread(() -> {
                try (Socket socket = listener.accept()) {
                    socket.setSoTimeout(5000);

                    InputStream in = socket.getInputStream();
                    int[] end = {13, 10, 13, 10};
                    int state = 0;
                    int inspected = 0;
                    while (state < 4 && inspected < 16384) {
                        int c = in.read();
                        if (c < 0) {
                            throw new EOFException("Request incomplete");
                        }
                        inspected++;
                        state = (c == end[state])
                            ? state + 1 : (c == 13 ? 1 : 0);
                    }
                    if (state != 4) {
                        throw new IOException("Request header too large");
                    }

                    OutputStream out = socket.getOutputStream();
                    String headers =
                        "HTTP/1.1 200 OK\r\n" +
                        "Content-Type: application/octet-stream\r\n" +
                        "Content-Length: 32768\r\n" +
                        "Connection: close\r\n\r\n";
                    out.write(headers.getBytes(
                        StandardCharsets.US_ASCII));
                    out.write(new byte[1024]);
                    out.flush();
                    sent.set(true);
                    // Close socket early without sending all 32768 bytes.
                } catch (IOException ignored) {
                    // Fixture checked via sent flag at the end.
                }
            }, "truncated-response-fixture");

            sender.setDaemon(true);
            sender.start();

            URI uri = URI.create(
                "http://127.0.0.1:" + listener.getLocalPort() + "/cut");

            boolean failed = false;
            long received = 0;
            try {
                HttpResponse<InputStream> response = client.send(
                    request(uri),
                    HttpResponse.BodyHandlers.ofInputStream());
                try (InputStream in = response.body()) {
                    byte[] buf = new byte[1024];
                    int n;
                    while ((n = in.read(buf)) != -1) {
                        received += n;
                    }
                }
            } catch (IOException e) {
                failed = true;
            }

            sender.join(2000);
            if (!sent.get()) {
                throw new IllegalStateException(
                    "Truncation fixture did not send response");
            }
            return failed || received != 32768L;
        }
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress(
                InetAddress.getByName("127.0.0.1"), 0), 0);

        server.createContext("/large", e -> serve(e, LARGE));
        server.createContext("/slow", e -> serve(e, SLOW));
        server.createContext("/early", e -> {
            try {
                serve(e, LARGE);
            } catch (IOException ignored) {
                // Client may have closed stream while server was writing.
            }
        });
        server.start();

        try {
            HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .followRedirects(HttpClient.Redirect.NEVER)
                .connectTimeout(Duration.ofSeconds(3))
                .build();

            String base = "http://127.0.0.1:" +
                server.getAddress().getPort();

            Result large = fetch(
                client, URI.create(base + "/large"), false);
            if (large.bytes != LARGE || !large.valid) {
                throw new AssertionError("Large body mismatch");
            }
            System.out.println("large.bytes=" + large.bytes);
            System.out.println("large.valid=" + large.valid);

            Result slow = fetch(
                client, URI.create(base + "/slow"), true);
            if (slow.bytes != SLOW || !slow.valid) {
                throw new AssertionError("Slow body mismatch");
            }
            System.out.println("slow.bytes=" + slow.bytes);
            System.out.println("slow.valid=" + slow.valid);

            int early = stopEarly(
                client, URI.create(base + "/early"));
            System.out.println("early.read=" + early);

            System.out.println("truncated.detected=" +
                truncatedResponse(client));
        } finally {
            server.stop(0);
        }
    }
}
~~~

Compile and run using JDK 11 with a UTF-8 source file; `jdk.httpserver` is a JDK module serving the fixture, not a production server:

~~~bash
javac -encoding UTF-8 --add-modules jdk.httpserver StreamingLoadDemo.java
java --add-modules jdk.httpserver StreamingLoadDemo
~~~

**Expected stdout when loopback works normally and all assertions pass:**

~~~text
large.bytes=2097152
large.valid=true
slow.bytes=65536
slow.valid=true
early.read=4096
truncated.detected=true
~~~

**Explanation and limitations of results:**

1. The server allocates a 4096-byte buffer and reuses it to write; the client uses a 2048-byte buffer to read. The program **does not intentionally hold the 2 MiB response in a single array**. However, this **does not prove total JVM heap/RSS equals 2048/4096 bytes**: the JDK, OS, and HTTP implementation maintain their own buffers.
2. `consume` checks whether every byte equals `'Z'` and adds the exact `n` returned by `read`. The response is 2 MiB, so the exact byte count is `2 × 1024 × 1024 = 2,097,152`.
3. The `slow` case sleeps 2 ms after each read. Total bytes remain 65,536; **do not assert read counts or total elapsed time**, since chunk splitting depends on multiple layers.
4. `stopEarly` intentionally reads 4 KiB and closes `InputStream`. This is a **controlled early close**, not a test proving the server stopped sending at that exact instant: data may still sit in socket buffers.
5. The raw fixture sends a response header declaring `Content-Length: 32768`, writes only 1024 bytes, and closes the socket. The client must detect incompleteness; the code treats **either `IOException` or a byte count below 32768** as failure evidence.
6. The raw fixture **serves HTTP/1.1 only** and is strictly for loopback testing; it is not a full-featured HTTP server. It waits for the end of request headers before responding, avoiding mistaking "client hasn't sent anything yet" for truncation.
7. If the fixture thread fails to send its response, the program throws `IllegalStateException` instead of printing a false "pass". If loopback bind/connect is blocked, the demo will likewise fail to produce the stdout above.
8. `server.stop(0)` cleans up the local server; client streams are closed with `try-with-resources`. The client-stops-reading case can cause the server's write to hit `IOException`, which is expected for this fixture.
9. The same `HttpClient` uses `HTTP_1_1` to keep local endpoints simple, not to benchmark HTTP/2 performance. In real systems, stream/cancel behavior can differ between the two protocol versions.

## 5. Never assume `read()` fills the array

Suppose:

~~~java
byte[] buf = new byte[8192];
int n = in.read(buf);
~~~

`n` may be **less than 8192**, even when megabytes of data remain on the server. Only `[0, n)` holds valid data from this read. Calling `new String(buf, UTF_8)` or `digest.update(buf)` without passing `n` can feed stale bytes from the tail of the array, corrupting checksums or formatting.

Correct hash computation:

~~~java
MessageDigest sha256 = MessageDigest.getInstance("SHA-256");
byte[] buf = new byte[8192];
int n;
long total = 0;
while ((n = in.read(buf)) != -1) {
    sha256.update(buf, 0, n);
    total += n;
}
byte[] digest = sha256.digest();
~~~

This is an **illustrative snippet** with a managed `InputStream in` and `java.security.MessageDigest` imports; handle `NoSuchAlgorithmException` and `IOException`. SHA-256 verifies content against a trusted hash, **not merely** byte counts. If a file comes from an untrusted source, a hash supplied by that same source over an unauthenticated channel is not tamper-proof evidence.

### 5.1. Repeated short reads are not errors

When a consumer is slow or the network fragments data, `read` may return 1 byte, 7 bytes, 4096 bytes, etc., as long as the `InputStream` contract holds. **Do not** assert:

~~~java
int n = in.read(buf);
if (n < buf.length) {
    throw new IOException("Wrong response size");
}
~~~

This snippet is **intentionally wrong**. Short reads are completely normal. EOF `-1` merely marks the end of the stream; whether EOF is valid depends on framing/protocol and expected data.

## 6. Reading all bytes: `Content-Length` and EOF

If the server declares a protocol-trusted `Content-Length`, a complete download must match that exact byte count (for the wire representation returned, prior to any transformations outside HTTP client if applicable). When reading a stream, do not stop at "no exception thrown":

~~~java
long expected = response.headers()
    .firstValueAsLong("Content-Length")
    .orElse(-1L);

long actual = 0;
try (InputStream in = response.body()) {
    byte[] buf = new byte[8192];
    int n;
    while ((n = in.read(buf)) != -1) {
        actual += n;
        if (actual > MAX_BYTES) {
            throw new IOException("Response exceeds limit");
        }
        process(buf, 0, n);
    }
}
if (expected >= 0 && actual != expected) {
    throw new EOFException("Incomplete response body");
}
~~~

This is an **illustrative snippet**: `response` has type `HttpResponse<InputStream>`, `MAX_BYTES` and `process` are application-defined, and `IOException` is handled. If the stream throws `IOException` while reading, the post-stream check may not run; the calling layer must still treat it as a failure.

**Scope of `Content-Length`:** In HTTP/1.1 chunked responses or HTTP/2, this header may be absent. Never turn "header absent" into `0`. If data must match a specific file/record, use sizes from trusted metadata, hashes, checksums, or application framing to detect missing data when header byte length is unknown.

**Note on compression:** `Content-Length` may describe the **byte count of the compressed representation**, while post-decompression size is much larger. If applying `GZIPInputStream` or a custom decoder, measure and limit **both compressed bytes and decompressed bytes** per each layer's contract. Do not compare decoded UTF-8 byte counts against a compressed response's `Content-Length`.

### 6.1. Never blindly trust externally supplied headers

Headers can be missing, invalid, or mismatched with application semantics. Java HTTP client may catch protocol errors before manual checks run. You still must verify **actual byte counts**, checksums/schemas, and resource limits. `firstValueAsLong` can encounter invalid values; production code needs a clear policy for conflicting headers and must never take a suspicious value and allocate an array of that length.

## 7. Slow readers: where does backpressure live?

### 7.1. Blocking `InputStream`

With `ofInputStream()`, user code invokes `read` at its own processing pace. If the consumer pauses for long periods, data may be buffered in the JDK, kernel, and server; over time buffer/flow-control limits affect producer speed, depending on implementation and protocol. Still, **there is no promise that `Thread.sleep(100)` immediately slows the server by 100 ms**.

Test two kinds of slow readers:

- **Slow due to CPU/validation:** consumer reads chunks and runs heavy computation.
- **Slow due to sink:** writing to disk, DB, object store, or calling another low-throughput API.

With a slow sink, never introduce an unbounded queue. Typical solutions process synchronously on the consuming thread or use a **bounded queue** with explicit blocking/cancellation/backpressure policies. Any wait time in a queue counts toward the application's **end-to-end deadline**.

### 7.2. `Flow.Publisher` in Java 11

~~~java
HttpResponse<Flow.Publisher<List<ByteBuffer>>> response =
    client.send(request, HttpResponse.BodyHandlers.ofPublisher());

Flow.Publisher<List<ByteBuffer>> publisher = response.body();
publisher.subscribe(subscriber);
~~~

This is an **illustrative snippet**, where `subscriber` is an application-defined `Flow.Subscriber<List<ByteBuffer>>`, importing `java.nio.ByteBuffer`, `java.util.List`, `java.util.concurrent.Flow`, and `HttpResponse`. The publisher from `ofPublisher()` **can only be subscribed to once**; consume until `onComplete/onError` or `cancel` the subscription if stopping.

Inside `onSubscribe(Flow.Subscription s)`, calling `s.request(1)` requests **one Publisher item** (here `List<ByteBuffer>`), **not one byte**. One list can hold multiple `ByteBuffer`s, each with its own `remaining()`. Never infer TCP packet counts, HTTP/2 frame counts, or byte counts from the number of `onNext` calls.

A simple subscriber counting bytes per batch:

~~~java
Flow.Subscriber<List<ByteBuffer>> counter =
    new Flow.Subscriber<List<ByteBuffer>>() {
        private Flow.Subscription subscription;
        private long total;

        @Override
        public void onSubscribe(Flow.Subscription s) {
            subscription = s;
            s.request(1);
        }

        @Override
        public void onNext(List<ByteBuffer> buffers) {
            for (ByteBuffer b : buffers) {
                total += b.remaining();
            }
            subscription.request(1);
        }

        @Override
        public void onError(Throwable e) {
            System.err.println("Stream error: " + e.getClass());
        }

        @Override
        public void onComplete() {
            System.out.println("Total bytes: " + total);
        }
    };
~~~

This is an **illustrative snippet** (importing `Flow`, `List`, `ByteBuffer`). It sums `remaining()` without copying/parsing data; it is not a production consumer with full deadlines and cancellation. To test backpressure with a real consumer, send `request(1)` **only after finishing** the previous batch. If processing involves slow I/O, use a bounded executor/queue instead of blocking inside callbacks to the point of stalling threads serving HTTP.

### 7.3. Cancel differs from stopping the server

`Flow.Subscription.cancel()` signals that the consumer no longer wants more items. `InputStream.close()` ends client-side reading. Underlying network connection behavior depends on HTTP version and implementation; cancelling a stream may prevent connection reuse. **Never promise that `cancel()` or `close()` rolls back requests already processed on the server.**

## 8. Testing mid-stream interruptions without "false passes"

### 8.1. Intentional early close

Sequence:

1. Start GET for a large file with `BodyHandlers.ofInputStream()`.
2. Verify status/headers.
3. Read exactly 4096 bytes and verify byte count.
4. Close the stream **before the application consumes the rest of the body**.
5. Observe that server/exchange/connection resources are cleaned up or cancelled depending on implementation.

**Valid assertion:** the client intentionally stops reading after exactly 4096 bytes and leaks no handles in the test.

**Invalid assertion:** the server definitely transmitted only 4096 bytes onto the wire. Lower layers may have already buffered additional bytes before the consumer closed.

### 8.2. Server actively truncates body

When the server advertises `Content-Length: 32768` and closes TCP after 1024 bytes, the response is **incomplete**. Possible outcomes:

- `InputStream.read` throws `IOException` upon detecting missing payload.
- Client/API detects a framing error at another step and throws an exception.
- In an implementation/test harness lacking sufficient framing checks, the consumer sees an early EOF; **byte-count checks** still reject the result.

Therefore the test condition should be **"does not publish success"**, rather than a single `assertThrows(SpecificIOException.class)`. If the receiver is writing a file, delete the temp file or roll back—never rename it to the final path merely because status 200 arrived.

### 8.3. Distinguishing timeouts, interruptions, and EOF

| Phenomenon | Mechanism | How to report |
| --- | --- | --- |
| User cancels | Application calls `InputStream.close()` / subscription cancel | `CANCELLED`; do not report server corruption without evidence. |
| Server sends too few bytes | EOF/`IOException` while `Content-Length` unfulfilled | `INCOMPLETE_BODY` with byte count; preserve cause. |
| Waiting too long with no bytes | Read stall / application deadline | `STREAM_STALLED` or clear timeout. |
| DNS/connect/TLS fails before response | `IOException`/TLS exception from `send` | `NO_RESPONSE`; do not fabricate a status code. |
| Thread interrupted | `InterruptedException` or task-owner cancellation | Restore interrupted flag when catching and clean up. |
| Full download finished | Valid EOF, size/hash/schema verified | `COMPLETED`. |

Do not set a boolean `success = response.statusCode()==200` before consuming the stream. With body streaming, HTTP status 200 is only a **necessary condition**, not a sufficient condition for download success.

## 9. Timing and stability of slow-reader tests

Tests often make the mistake of calling `Thread.sleep(100)` and asserting "the request must take at least 100 ms" or "the server must block". Such assertions turn flaky due to OS schedulers, GC, socket buffers, HTTP connection reuse, and CI load.

### 9.1. Test classification

- **Unit test:** mock `InputStream` returning very short chunks, slow reads, or throwing `IOException` after N bytes. Primarily tests reader logic, boundaries, and cleanup; no network needed.
- **Local integration test:** `HttpServer` emits responses in blocks while Java HTTP client reads; verifies byte counts, status, close, and invalid lengths.
- **Fault injection test:** raw `ServerSocket`, Toxiproxy, or controlled network infrastructure to cut sockets, reset, add latency, or throttle bandwidth. Run in dedicated environments.
- **Load/stress test:** measures concurrency, heap, CPU, GC, FDs, and latency within budgeted workloads; avoid forcing heavy runs into every commit unit test.
- **Soak test:** sustained load to uncover file-descriptor leaks, thread/connection leaks, or queue growth over time.

### 9.2. When you truly want to observe backpressure

Pick a payload substantially larger than layer buffers, apply reader delays, and measure **bytes written by the producer to the socket over time**. If producer writes block or slow down after excluding other causes, that is a signal to analyze. With HTTP/2, inspect flow-control windows/stream-level metrics when infrastructure exposes them; with HTTP/1.1, watch TCP send buffers and throughput.

Never evaluate backpressure solely by checking "the client eventually got all the data". A system can silently buffer data in RAM to pass once and then crash when N slow clients run together.

## 10. Testing with JUnit Jupiter 5.x compatible with Java 11

The following tests focus on **reader logic** without opening sockets, complementing the local HTTP program in Section 4. They verify that code neither assumes every read fills the buffer nor lacks byte caps.

Save **`StreamingLoadDemoTest.java`** in the same package as `StreamingLoadDemo.java`. A JDK 11-compatible JUnit Jupiter dependency and configured test runner are required; JUnit is **not included** in Java SE.

~~~java
import java.io.ByteArrayInputStream;
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Arrays;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class StreamingLoadDemoTest {
    @Test
    void smallReadsMustNotLoseBytes() throws Exception {
        byte[] data = new byte[10007];
        Arrays.fill(data, (byte) 'Z');

        try (InputStream fragmented = new FilterInputStream(
                new ByteArrayInputStream(data)) {
            @Override
            public int read(byte[] b, int off, int len)
                    throws IOException {
                return super.read(b, off, Math.min(len, 7));
            }
        }) {
            StreamingLoadDemo.Result result =
                StreamingLoadDemo.consume(fragmented, false);

            assertEquals(10007L, result.bytes);
            assertTrue(result.valid);
        }
    }

    @Test
    void oversizedInputIsRejectedWithoutFullBuffering() {
        byte[] data = new byte[4096];

        assertThrows(IOException.class, () -> {
            try (InputStream in = new ByteArrayInputStream(data)) {
                StreamingLoadDemo.readBounded(in, 1024L);
            }
        });
    }

    @Test
    void exactLimitIsAccepted() throws Exception {
        byte[] data = new byte[1024];

        try (InputStream in = new ByteArrayInputStream(data)) {
            assertEquals(1024L,
                StreamingLoadDemo.readBounded(in, 1024L));
        }
    }
}
~~~

**Meaning:** the first test feeds reads of at most 7 bytes into the reader, verifying all 10,007 bytes arrive with no duplicates or drops; the second test proves the 1024-byte actual read cap; the last proves exact-limit inputs are accepted. This is not a network speed benchmark; network behavior is verified separately via fixtures.

**Note:** `readBounded` checks the limit **after a read returns `n` bytes**. It may have pulled a few extra bytes into its buffer before throwing; this limit prevents data from being **accepted/accumulated excessively in the application**, without guaranteeing the network transmitted at most `maxBytes` bytes. Strictly capping wire bytes requires proxy/server and network-layer policies, not just post-read code.

### 10.1. Testing a fake `InputStream` that throws mid-stream

You can build an `InputStream` simulating a disconnect after N bytes; the goal is ensuring the caller **does not publish output as successful** when only partial data arrived:

~~~java
InputStream broken = new InputStream() {
    private int emitted;

    @Override
    public int read() throws IOException {
        if (emitted == 1024) {
            throw new IOException("Injected disconnect");
        }
        emitted++;
        return 'Z';
    }
};
~~~

This is an **illustrative snippet**, not a complete test class. Use `assertThrows(IOException.class, () -> ...)` to test the reader, then assert staging/cleanup at the file-saving layer. This works well at the unit level, though it does not prove how real HTTP/1.1 chunked/TLS/proxies report disconnects via a fixed exception message.

## 11. A safe streaming download needs explicit completion states

For important files, use a state model like:

~~~text
REQUESTED
   |
   v
HEADERS_RECEIVED --status/header invalid--> REJECTED
   |
   v
RECEIVING_TO_TEMP
   |             \
   |              \-- I/O / cancel / timeout --> FAILED / CANCELLED
   |
   v
EOF + BYTE_COUNT + HASH + SCHEMA CHECK
   |                              |
   |                              \-- invalid --> FAILED, delete temp file
   v
VERIFY_OK
   |
   v
PUBLISH_AT_DESTINATION
   |
   v
COMPLETED
~~~

States must be designed per service contract rather than treated as a mandatory Java API. Target files must sit within allowed directories with least-privilege permissions, avoiding path traversal/symlink races; write to a temp file and verify before moving/renaming. When atomicity/durability matters, account for filesystem limits, `ATOMIC_MOVE`, and concurrent-writer control.

**If the client aborts mid-stream:** delete or mark the temp file invalid, return `CANCELLED`/`FAILED`, and keep the existing file at the destination intact. Never return `COMPLETED` just because a file holding the first few KB was created.

**When parsing streaming data:** if individual records are already committed to a database before an error occurs at the end of the stream, you need transactions/staging or compensating actions. Do not report "download failed" while half the business records remain committed without a policy.

## 12. Managing timeouts, deadlines, and cancellation

`HttpClient.newBuilder().connectTimeout(...)` sets the deadline for establishing a new connection. `HttpRequest.Builder.timeout(...)` sets the request timeout per API. However, with `ofInputStream()`, **`HttpResponse` may return before the body finishes reading**. Do not assume a single request timeout protects the entire business operation of reading the body against every subsequent **stall**.

Add an application-managed **end-to-end deadline** covering the whole process: connection setup → header reception → body reception/decoding → sink writes → verify/publish. Deadlines should be enforced through task ownership, cancellation, socket/network policies, or proper supervision; do not rely solely on `Thread.sleep`/`Future.get` without stopping the stream.

In the demo code, `Thread.sleep(2)` is an **intentional test slowdown**, not retry or backoff. When genuinely catching `InterruptedException`:

~~~java
try {
    Thread.sleep(delayMillis);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    closeOrCancelActiveStream();
    return;
}
~~~

This is an **illustrative snippet**; `delayMillis` and `closeOrCancelActiveStream()` belong to the application, not JDK APIs. When propagating interruption, preserve the interrupt signal and clean up the body. A cancelled future also does not prove the server never processed the request; never retry side-effecting POSTs without knowing the idempotency contract.

### 12.1. Running multiple concurrent downloads

When downloading N files simultaneously, cap **concurrency and aggregate resources**, not only `maxBytes` per file:

- `maxConcurrentDownloads`; counts of sockets/streams/file descriptors; writer/worker counts.
- `maxBytesPerDownload` and `maxBytesInFlight`.
- Fixed-capacity queues; rejection policies or bounded waits with deadlines.
- Controlled destination file paths, permissions, disk quotas, and cleanup.
- Memory budget covering JDK/OS buffers, hashing/decompression, and application queues.

Avoid spawning unbounded `CompletableFuture` instances and `join`ing each one, as issued requests can exceed your budget before you await them. Use semaphores/bounded executors and handle failure/cancellation at the orchestration layer.

## 13. HTTP/1.1, HTTP/2, and flow control

`BodyHandlers.ofInputStream()` and `ofPublisher()` work for HTTP responses over both HTTP/1.1 and HTTP/2; `response.version()` reports the actual protocol version of the received response. Note:

- HTTP/1.1 transfers using its own framing; it may use `Content-Length` or chunked transfer encoding, with no guarantee each `read` corresponds to one HTTP chunk.
- HTTP/2 uses streams and frames with HTTP/2-layer flow control; `ByteBuffer`/`List<ByteBuffer>` boundaries in the Flow API are not application frames.
- If the client cancels or closes early, an HTTP/2 stream may be reset via its own mechanism while the connection to the same origin continues serving other streams; exact implementation behavior can still affect connection reuse.
- The local `HttpServer` benchmark in this lesson tests **HTTP/1.1 only**; do not treat it as proof of H2 flow-control correctness. When H2 is a product requirement, use a server fixture supporting TLS/ALPN or explicit H2 and test separately.
- `Content-Encoding: gzip` is representation compression, distinct from HTTP/2. Count **compressed bytes** and **decompressed bytes** at their respective layers.

**Important:** do not confuse `BodyHandlers.buffering(handler, 8192)` with an 8192-byte total body limit. It is a tool for adjusting chunk grouping passed to a downstream subscriber, **not a cap on total response size**. If downstream is still `ofByteArray()`, an entire large body will still accumulate.

## 14. Operational stress-test scenarios

When moving from demos to performance/integration tests, use bounded, reproducible workloads separated from fast unit tests.

| Scenario | Load generation | Observations | Key concerns |
| --- | --- | --- | --- |
| Single large file | 100 MiB emitted in small blocks | Heap/RSS, byte count, hash, throughput | No full-RAM buffering; file matches checksum. |
| N concurrent files | 10–50 requests in a properly resourced test env | Peak RSS, FDs, GC, pending tasks | No leaks after completion; no unbounded queues. |
| 10% slow consumers | Controlled delays in sink | Queue depth, server write latency | Producer stays within budget; progresses with demand. |
| Consumer aborts mid-body | Close/cancel after a byte threshold | Temp files, streams/FDs, error categories | No partial file published; proper cleanup. |
| Network cut | Close socket while Content-Length remains | Byte mismatch, cause, retry policy | Never recorded as completed. |
| Frequent short `read`s | Shrink chunk/fragment size | Parser state, hash, counts | No duplicated/dropped bytes or broken UTF-8. |
| High compression ratio | Small compressed payload, huge output | Compressed/decompressed sizes, CPU | Stops at limit, no OOM. |
| Long soak run | Repeat bounded downloads/cancellations thousands of times | FD/thread counts, RSS over time | No upward leak trend. |

**Threshold design rule:** set budgets according to your specific infrastructure (RAM, CPU, network, disk, connection count). Do not publish a universal peak-heap number; GCs/JDKs, platforms, and configurations vary. Focus on trends, regressions, and workload completion.

### 14.1. Reproducibility and avoiding flaky CI

- Use local loopback/fixtures for correctness; use network shaping only in controlled integration environments.
- Choose fixed seeds for random data, or patterns with precomputed checksums.
- Avoid asserting timing down to individual milliseconds; use generous deadlines to catch hangs and record latency for analysis rather than making scheduler jitter fail tests.
- To verify producer blocking, record timestamps on the **producer itself** and ensure payloads are sufficiently large, rather than counting consumer sleeps.
- Use fault injection with confirmation flags verifying the fixture actually injected the fault; if it failed to send the expected response, fail the test as a fixture error rather than letting it pass.
- Record protocol type, JDK distribution/update, heap settings, retry/timeout counts, OS, and load level for fair comparisons.
- When testing errors without pinning exception class names, still assert **business invariants**: incomplete ≠ success; temp files never become final files.

## 15. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Asserting only HTTP status 200 | Body may still be truncated. | Read to EOF; verify byte count/hash/schema. |
| Using `ofByteArray()` to "test 10 GB streaming" | Buffers entire body in RAM. | `ofInputStream`, `ofPublisher`, or `ofFile` with limits. |
| Using `buffer.length` instead of `n` | Mixes stale/garbage bytes into results. | Process only `[0, n)`. |
| Tests expecting 8192 bytes on every `read` | False failures on fragmented networks. | Accept short reads; loop until EOF. |
| Trusting only `Content-Length` header | Missing/applies to one encoding layer, may be untrusted. | Count actual bytes, hashes/manifests, resource caps. |
| Assuming calling `response.body()` finishes everything | Stream may not be consumed yet. | Read and close/cancel per lifecycle. |
| Forgetting to close stream on user cancel | Leaks resources and connections. | `try-with-resources`/close on all branches. |
| Calling `Thread.sleep` and claiming server backpressure | OS/JDK buffers absorb small payloads; unproven. | Measure producer latency, queues, and memory under sufficient load. |
| Cancelling consumer yet reporting network error | Intentional action conflated with server failure. | Classify `CANCELLED` separately. |
| Server sends incomplete data, client still renames temp file | Publishes corrupt file. | Verify completeness before publishing. |
| Retrying POST after timeout without idempotency | Can trigger duplicate side effects. | Retry policy/idempotency keys per contract. |
| Using `ofByteArrayConsumer` for backpressure tests | This subscriber is not flow-controlled. | Use `ofPublisher` and manage `Flow.Subscription`. |
| Reading `ByteBuffer.capacity()` as byte count | Can read outside valid data window. | Use `remaining()`. |
| Subscribing multiple times to `ofPublisher()` | Subsequent subscriber fails per contract. | Subscribe once; issue a new request if needed. |
| Believing `cancel` makes the server stop sending immediately | Buffering/transport timing varies. | Assert cleanup/semantics, not exact network wire volume. |
| Comparing compressed `Content-Length` with decoded bytes | Falsely concludes data loss. | Measure compressed vs. decompressed at proper layers. |
| Testing one file and claiming memory is bounded for N connections | Aggregate buffers and queues can exceed budget. | Load test with concurrency limits; monitor heap/RSS/FDs. |
| Logging raw response bodies on error | Sensitive data leaks, log bloat. | Log status, bytes, timings, and error categories safely. |

## 16. Checklist to verify a streaming pipeline works properly

1. **Right API:** `ofInputStream`/`ofPublisher`/`ofFile` matched to body type, instead of unbounded buffering into `String`/`byte[]`.
2. **Completion states:** HTTP headers/status separated from full body reception; distinguish streaming-in-progress, completed, failed, and cancelled.
3. **Budgets:** bytes, time, concurrent requests, memory, disk, and post-decompression data all budgeted.
4. **Byte accuracy:** each iteration processes only `n` actually received bytes; checksums/framing for critical data.
5. **Slow readers:** downstream uses bounded queues/demand; no accidental unbounded accumulation.
6. **Early stop:** caller closes/cancels properly, never publishing partial data; records cancellation separately.
7. **Server disconnects:** incomplete content length/EOF/IO all fail, never reporting download completion.
8. **Test fixtures:** faults are genuinely injected; never depend on public websites or scheduler timing.
9. **Cleanup:** `InputStream`, `Flow.Subscription`, temp files, threads, and fixture servers are all managed.
10. **Compatibility:** source and dependencies target Java 11; no legacy APIs or post-Java 11 APIs.
11. **Observability:** bytes-in, bytes-out, latency, checksum result, cancel/error, and memory/FDs are observable without logging raw sensitive content.
12. **Separated contracts:** for POST/PUT uploads, replay/timeouts also involve idempotency and server-side commit confirmation, not just response streaming.

## 17. Practice exercises

**Exercise 1 — changing size:** Increase `LARGE` from 2 MiB to 8 MiB while keeping the 2048-byte client buffer. Explain why the final byte count changes yet the streaming API never forces the application to allocate an 8 MiB array.

**Exercise 2 — short reads:** Use the `FilterInputStream` test returning at most 7 bytes. Intentionally introduce the bug of adding `buf.length` instead of `n`; observe how hash/count tests catch the bug.

**Exercise 3 — slow reader:** Increase delay from 2 ms to 10 ms. Measure wall-clock time, server write duration, heap, and bytes. Why does increasing delay not necessarily lengthen server write duration proportionally when the response is smaller than socket buffers?

**Exercise 4 — early close:** Change the read-before-close threshold from 4096 to 8192 bytes. Assert the exact byte count read by the application. Do not assert the server sent exactly 8192 bytes; explain buffer/network races.

**Exercise 5 — truncated body:** Raw fixture advertises 32768 bytes but sends 1024. Change 1024 to 4096 and verify incomplete detection still triggers; then update the fixture to send all 32768 bytes so a new test confirms success. Do not drop the `sent` flag checking fixture failures.

**Exercise 6 — missing `Content-Length`:** Build an endpoint using chunked HTTP/1.1; verify that the header's absence does not itself cause the reader to fail. Propose a checksum/trailer/schema mechanism to detect business-level truncation.

**Exercise 7 — memory and concurrency:** Run 10 concurrent 8 MiB downloads with bounded queues. Track peak heap/RSS and FDs; compare against buffering everything with `ofByteArray()`. Explain why internal buffers still exist even though your code allocates only a 2048-byte buffer.

**Exercise 8 — file downloads:** Switch from `ofInputStream` to temp-file writing with `ofFile`/streaming. Rename only when hash and byte count match; test server disconnect without creating a "complete" file.

**Exercise 9 — Flow:** Use `ofPublisher()` with a subscriber calling `request(1)` only after finishing each batch. Deliberately slow the consumer and measure the queue; explain why a single `request(1)` does not mean receiving only one byte.

**Exercise 10 — gzip bomb:** Build a test fixture with small compressed size and large uncompressed size in a bounded environment; enforce budgets on both, abort on overflow, and verify cleanup.

**Exercise 11 — status 200 with bad data:** Server sends all 4096 bytes, yet one byte flips from `Z` to `Y`. Why does byte count still pass while content validation/hash must fail?

**Exercise 12 — interruption testing:** Mid-download, have the task owner cancel. Ensure cleanup of `InputStream`/Flow subscription and report `CANCELLED`, without automatically retrying POST or assuming the server produced no side effects.

## 18. Official references and key takeaways

- [Java SE 11 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): `ofInputStream`, `ofPublisher`, `ofFile`, `ofLines`, `discarding`, and differences in response readiness timing.
- [Java SE 11 — HttpResponse.BodySubscribers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html): stream-closing contract, single-subscription rule, cancellation, and non-flow-controlled `ofByteArrayConsumer`.
- [Java SE 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): `send/sendAsync` lifecycle, client configuration, and responses.
- [Java SE 11 — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): request timeout and options.
- [Java SE 11 — HttpExchange](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpExchange.html): test server, fixed `Content-Length`, closing the stream before writing all bytes terminates the exchange with failure.
- [Java SE 11 — Flow](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/Flow.html): publisher/subscriber, subscription request/cancel.

**Key takeaway:** With **body streaming**, an HTTP 200 outcome does not mean the download finished. Verify byte counts and integrity to EOF, use bounded buffers, test slow readers under realistic load, close/cancel promptly, and **distinguish intentional early close from network truncation**. These principles help Java 11 applications process large responses safely and remain applicable for modern Java systems.
