# BodySubscriber and Chunked Body Processing in JDK HttpClient

When integrating services over HTTP, many examples use **HttpResponse.BodyHandlers.ofString()** to receive the entire response as a string. That is easy to follow for small JSON payloads, but unsuitable when the response is a multi-gigabyte file, a long-lived event stream, slow-arriving data, or when reading must stop once a size limit is exceeded. **JDK HttpClient** supports incremental body processing through **BodyHandler**, **BodySubscriber**, **Flow.Publisher**, **InputStream**, and file-writing handlers.

This lesson belongs to the **JDK HttpClient** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. In the context of building reliable HTTP clients for integration applications, understanding how response bodies are read helps handle URIs, headers, statuses, timeouts, network errors, retries, and connection management properly. In particular, an **HTTP response with status and headers received does not mean the body has finished downloading**. If the code skips reading or forgets to close the stream, the request can hold connections and resources longer than expected.

After this lesson, you will be able to:

- Distinguish **BodyHandler&lt;T&gt;**, **BodySubscriber&lt;T&gt;**, **BodyPublisher**, and **Flow.Subscriber**.
- Explain the **onSubscribe → onNext → onComplete/onError** lifecycle, and the meaning of **request(n)** and **cancel()**.
- Choose among **ofString**, **ofByteArray**, **ofInputStream**, **ofFile**, **ofLines**, and **ofPublisher** based on payload size and consumption pattern.
- Implement a custom **BodySubscriber** to process bytes in chunks, compute checksums, or enforce data limits without holding the entire body in RAM.
- Distinguish completion of **headers**, the **body object**, and the **entire data stream**; handle read errors, cancellation, and cleanup.
- Test truncated bodies, oversized bodies, backpressure, UTF-8 split across buffers, and slow connections.

## 1. Big Picture: Headers Arrive First, Body Arrives Later

An HTTP response has at least two parts to process:

~~~http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 104857600

<100 MiB of binary data that may arrive in multiple batches>
~~~

**HttpClient** reads the status and headers, then uses a **BodyHandler** to create a **BodySubscriber** for the body. HTTP transport then delivers received bytes to the subscriber. Depending on the subscriber type, the final body value can be a full string, a file path, an InputStream, a Publisher, or an application-computed value.

~~~mermaid
flowchart TD
    A["HttpClient sends request"] --> B["Receive status + headers"]
    B --> C["BodyHandler<T>.apply(ResponseInfo)"]
    C --> D["Create BodySubscriber<T>"]
    D --> E["onSubscribe(subscription)"]
    E --> F["request(n): request n data batches"]
    F --> G["onNext(List<ByteBuffer>)"]
    G --> H{"More data?"}
    H -->|Yes| F
    H -->|Done| I["onComplete()"]
    G -->|Network/read error| J["onError(Throwable)"]
    I --> K["CompletionStage<T> from getBody()"]
    J --> K
~~~

The diagram shows the typical path when the body is consumed completely. Some subscribers like **ofInputStream** or **ofPublisher** provide an **object for continued reading** as soon as possible, before all body bytes have finished downloading; in that case **getBody() can complete early**, while reading/receiving data continues afterward.

### 1.1. Key Types

| Component | Role | What to Remember |
| --- | --- | --- |
| **HttpResponse.BodyHandler&lt;T&gt;** | Chooses how to process the response body based on **ResponseInfo** containing status, headers, and HTTP version. | Invoked after receiving headers, before consuming the full body. |
| **HttpResponse.BodySubscriber&lt;T&gt;** | Receives body data via **Flow.Subscriber&lt;List&lt;ByteBuffer&gt;&gt;** signals and exposes **CompletionStage&lt;T&gt;** through **getBody()**. | Where data processing, errors, and completion happen. |
| **HttpResponse.BodyHandlers** | Factories creating common BodyHandlers. | E.g., **ofString**, **ofByteArray**, **ofInputStream**, **ofPublisher**. |
| **HttpResponse.BodySubscribers** | Factories creating BodySubscribers and adapters. | E.g., **ofString**, **ofByteArray**, **discarding**, **mapping**, **buffering**. |
| **HttpRequest.BodyPublisher** | Supplies **outgoing** bytes in the request. | **Outbound** direction, not for receiving responses. |
| **Flow.Subscription** | Link between producer and consumer; supports **request(n)** and **cancel()**. | A demand-signaling mechanism, not a fixed TCP byte count. |
| **ByteBuffer** | A byte region presented to the subscriber for reading. | Use **remaining()**, **position**, and **limit** properly; do not assume a backing array exists. |

Clearly distinguish **BodyPublisher on the request side** and **BodySubscriber on the response side**: one emits bytes to send, the other receives bytes to process. Both use the publisher/subscriber concept from **java.util.concurrent.Flow**, but operate in opposite directions.

## 2. Lifecycle of a BodySubscriber

At the API level, **BodySubscriber&lt;T&gt;** extends **Flow.Subscriber&lt;List&lt;ByteBuffer&gt;&gt;** and defines:

~~~java
CompletionStage<T> getBody();
~~~

Callbacks per the Flow protocol include:

1. **onSubscribe(Flow.Subscription s)**: receives the subscription; the subscriber must request data via **s.request(n)** or cancel via **s.cancel()**.
2. **onNext(List&lt;ByteBuffer&gt; buffers)**: one emission containing **a list of ByteBuffers**; may contain multiple buffers.
3. **onComplete()**: the producer finished normally.
4. **onError(Throwable error)**: the producer failed; this is the error termination signal instead of onComplete.

Only one of **onComplete** or **onError** terminates the signal stream per the Flow contract. The subscriber must propagate this outcome into the **CompletionStage&lt;T&gt;** returned by **getBody()**. In a custom subscriber, **failing to complete the future** after all bytes are processed causes callers to wait forever or time out even though transport finished.

### 2.1. request(n) Requests Number of *Emissions*, Not Number of Bytes

Suppose the publisher emits:

~~~text
onNext([ByteBuffer 4 KiB, ByteBuffer 8 KiB])
onNext([ByteBuffer 1 KiB])
onNext([ByteBuffer 16 KiB, ByteBuffer 16 KiB])
onComplete()
~~~

**request(1)** permits receiving **one onNext containing List&lt;ByteBuffer&gt;**, not a single byte, an HTTP/1.1 chunk, or a JSON record. The number of ByteBuffers and the size of each buffer are transport/implementation details that vary with network, protocol, and intermediate layers.

Therefore, when summing size, add **buffer.remaining()** across all buffers in the list. When processing business items, **implement framing at the application layer**, such as splitting NDJSON lines, streaming JSON parsing, or identifying record sizes.

### 2.2. What Is the Scope of Backpressure?

~~~mermaid
sequenceDiagram
    participant T as HTTP transport
    participant S as BodySubscriber
    participant A as Processing logic
    T->>S: onSubscribe(subscription)
    S->>T: request(1)
    T->>S: onNext(List<ByteBuffer>)
    S->>A: Process current byte batch
    A-->>S: Done
    S->>T: request(1)
    T->>S: onNext(List<ByteBuffer>)
    S->>A: Process next batch
    T->>S: onComplete()
~~~

Pacing **request(1) after finishing each onNext** limits the number of signals the subscriber actively demands. However, this is **not** a cap on total response bytes, HTTP connection count, internal buffer sizes, or a guarantee the server stops sending immediately. Transport, TCP/HTTP/2 flow control, and intermediate buffers still affect how much data has already been received.

Do not hold the **onNext** callback too long by calling blocking APIs, sleeping threads, or running heavy CPU work directly if it could stall the HTTP client's I/O thread. If expensive work is needed, offload to a bounded executor, maintain proper ownership/copying of buffers, and only request the next batch when capacity is available.

## 3. Choosing a BodyHandler Based on Needs

**HttpResponse.BodyHandlers** offers different ways to receive data. Handler choice directly affects RAM, completion timing, and resource cleanup responsibility.

| Handler | Returned Body Value | Consumption Model | Best Fit |
| --- | --- | --- | --- |
| **ofString() / ofString(charset)** | **String** | Accumulates and decodes entire body before returning final string. | Small text/JSON with bounded size. |
| **ofByteArray()** | **byte[]** | Accumulates entire body in memory. | Small binary payloads needing all bytes. |
| **ofFile(path)** | **Path** | Writes received bytes to a file. | Downloading files larger than RAM; requires temp file and disk space management. |
| **ofInputStream()** | **InputStream** | Caller actively reads incrementally via blocking API. | Imperative apps copying/downloading/decoding sequentially. |
| **ofLines()** | **Stream&lt;String&gt;** | Caller reads line by line; must close stream. | Plain text/NDJSON where newlines truly delimit records. |
| **ofPublisher()** | **Flow.Publisher&lt;List&lt;ByteBuffer&gt;&gt;** | Custom subscriber demands data and handles signals. | Demand-controlled streaming, Flow pipeline integration. |
| **discarding()** | **Void** | Reads and discards body without keeping final data. | When contents are not needed; still beware huge error bodies. |

**ofString** and **ofByteArray** are simple, yet if upstream returns an abnormally large body, all data can consume substantial RAM. **ofFile** or **ofInputStream** avoids keeping the whole body in RAM, yet **does not automatically enforce byte, time, or disk-space limits**. **ofPublisher** enables demand-based coordination, but requires a subscriber with proper lifecycle handling.

### 3.1. Same Request, Multiple Body Strategies

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Path;
import java.time.Duration;
import java.util.concurrent.Flow;
import java.nio.ByteBuffer;
import java.util.List;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://api.example.com/v1/exports/42"))
        .timeout(Duration.ofSeconds(30))
        .GET()
        .build();

HttpResponse<String> text = client.send(
        request, HttpResponse.BodyHandlers.ofString());

HttpResponse<Path> file = client.send(
        request, HttpResponse.BodyHandlers.ofFile(
                Path.of("download.tmp")));

HttpResponse<Flow.Publisher<List<ByteBuffer>>> streamed =
        client.send(request, HttpResponse.BodyHandlers.ofPublisher());
~~~

These are **three independent requests** if executed sequentially; you cannot reuse an already received response to switch handlers afterward. The path **download.tmp** is illustrative; in real applications prepare an appropriate temp file, verify status/checksum, enforce size limits, and move the file into its official location upon success.

## 4. BodyHandlers.ofInputStream(): Imperative Incremental Reading

**ofInputStream()** returns an **HttpResponse&lt;InputStream&gt;**. The caller receives the stream object as soon as reading can begin, while the body may still be downloading. **Reading the stream can block**: calling **read()** can wait on the network for more bytes.

Example copying a large response with a **byte limit**:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public final class StreamCopier {
    public static long copyWithLimit(
            InputStream in, OutputStream out, long maxBytes)
            throws IOException {

        if (maxBytes < 0) {
            throw new IllegalArgumentException("maxBytes must be >= 0");
        }

        byte[] buffer = new byte[16 * 1024];
        long total = 0;
        int count;
        while ((count = in.read(buffer)) != -1) {
            if (count > maxBytes - total) {
                throw new IOException("Response exceeds byte limit");
            }
            out.write(buffer, 0, count);
            total += count;
        }
        return total;
    }

    public static long download(HttpClient client,
                                HttpRequest request,
                                OutputStream output)
            throws IOException, InterruptedException {

        HttpResponse<InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        // Ensure the stream is closed even when status is not 2xx.
        try (InputStream input = response.body()) {
            if (response.statusCode() != 200) {
                throw new IOException(
                        "Unexpected HTTP status: " + response.statusCode());
            }
            return copyWithLimit(input, output, 50L * 1024 * 1024);
        }
    }
}
~~~

**OutputStream** in the example is owned by the caller; `download` does not close it. The caller should use try-with-resources where the destination file or connection is managed. If writing to a file fails midway, **do not keep the partial file as a successful download**; usually write to a temp file and rename/commit only after full reading and verification.

Key points:

- **response.statusCode()** may be available before **read()** finishes the body. Network errors mid-download can appear during a **read()** call, even when initial status was **200 OK**.
- **Content-Length** can help fail early if larger than allowed, but does not replace counting actual bytes received. A response might omit Content-Length or pass through decompression.
- **Closing the InputStream** is the caller's responsibility. If neither read to completion nor closed, the HTTP client may retain exchange resources.
- Cancelling mid-read reduces client resource consumption; **it does not prove the server cancelled business processing**.
- The example checks status after receiving the stream and closes the stream on error; for APIs returning error bodies with important details, choose a strategy that reads a **bounded error body** instead of discarding everything.

### 4.1. Using ofLines() for Line-Delimited Content

For NDJSON or text where newlines act as record delimiters:

~~~java
import java.net.http.HttpResponse;
import java.util.stream.Stream;

HttpResponse<Stream<String>> response = client.send(
        request, HttpResponse.BodyHandlers.ofLines());

try (Stream<String> lines = response.body()) {
    if (response.statusCode() != 200) {
        throw new IllegalStateException(
                "HTTP " + response.statusCode());
    }
    lines.forEach(line -> {
        // One decoded text line; process per NDJSON contract.
        processLine(line);
    });
}
~~~

In the example, **client**, **request**, and **processLine** are supplied by the application. **Stream&lt;String&gt;** must be closed; with very long streams, terminal operations like **collect(toList())** accumulate all data, while **forEach** can run for a long time or never end on infinite streams.

**A text line differs from an HTTP chunk and from a ByteBuffer**: multiple byte buffers may combine into one line, or one buffer may contain multiple lines. **ofLines** handles line splitting according to the library's decoding rules, yet the application still needs limits on **single-line length**, line count, and record size if the source is untrusted.

## 5. BodyHandlers.ofPublisher(): Receiving ByteBuffer Batches via Flow

With **ofPublisher()**, the body is a **Flow.Publisher&lt;List&lt;ByteBuffer&gt;&gt;**. The caller must register a **Flow.Subscriber** so data starts being demanded and consumed.

~~~java
import java.net.http.HttpResponse;
import java.nio.ByteBuffer;
import java.util.List;
import java.util.concurrent.Flow;

HttpResponse<Flow.Publisher<List<ByteBuffer>>> response =
        client.send(request, HttpResponse.BodyHandlers.ofPublisher());

Flow.Publisher<List<ByteBuffer>> publisher = response.body();
// publisher must be subscribed to in order to receive/consume the body.
~~~

**HttpResponse** and **publisher** may arrive before the entire body reaches the client. Without subscribing or properly cancelling the source, the exchange can continue holding related resources. Treat the response publisher as a **single-use consumption source**, not an infinitely re-readable byte list.

### 5.1. Example Counting Bytes with Demand

~~~java
import java.nio.ByteBuffer;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Flow;

CompletableFuture<Long> byteCount = new CompletableFuture<>();

publisher.subscribe(new Flow.Subscriber<List<ByteBuffer>>() {
    private Flow.Subscription subscription;
    private long total;

    @Override
    public void onSubscribe(Flow.Subscription s) {
        subscription = s;
        s.request(1); // Request one List<ByteBuffer>.
    }

    @Override
    public void onNext(List<ByteBuffer> buffers) {
        try {
            for (ByteBuffer buffer : buffers) {
                total = Math.addExact(total, buffer.remaining());
            }
            subscription.request(1);
        } catch (RuntimeException ex) {
            subscription.cancel();
            byteCount.completeExceptionally(ex);
        }
    }

    @Override
    public void onError(Throwable error) {
        byteCount.completeExceptionally(error);
    }

    @Override
    public void onComplete() {
        byteCount.complete(total);
    }
});

// Wait only on an application thread allowed to block; never on an event loop.
long bytesReceived = byteCount.join();
~~~

This snippet does not hold all data in memory: it only tallies total bytes per batch. However, it does not yet enforce a maximum allowed byte limit. You can combine threshold checks with **subscription.cancel()** when exceeded, as shown in the BodySubscriber example next.

**Do not assume an onNext always contains only one ByteBuffer.** Use **remaining()**, never **capacity()** or **limit()** alone, to count unread bytes. A ByteBuffer can have a non-zero **position** and can be a direct buffer without a byte array accessible via **array()**.

### 5.2. Publisher Alone Does Not Solve All Performance Issues

Body Publisher supports demand signaling, yet:

- A large response request still needs **total byte limits**, **deadlines**, **in-flight request caps**, and downstream resource limits.
- **onNext** executes on an implementation-dispatched thread; do not perform long blocking operations or call **Thread.sleep** inside the callback.
- If asynchronous processing of each byte batch is needed, organize bounded queues/executors, **copy data when retaining beyond the callback**, and request more only when downstream has capacity.
- **request(Long.MAX_VALUE)** is simple yet lets the producer emit faster than the subscriber can process; you must still evaluate total system buffering capacity.
- If pipelines span multiple libraries, ensure **cancel** and **onError** propagate to the right places rather than swallowing exceptions and hanging futures.

## 6. Writing a Custom BodySubscriber for SHA-256 and Size Limiting

**BodySubscriber** is useful when the application wants to **process bytes as they arrive** without returning a full `byte[]`. Examples: verifying download checksums, counting bytes, validating streaming formats, or forwarding data to a separate processor.

A minimal implementation must:

1. Provide **CompletionStage&lt;T&gt;** from **getBody()**.
2. Receive the subscription and issue valid demand.
3. Read data in each **onNext(List&lt;ByteBuffer&gt;)**.
4. Complete the future upon receiving **onComplete** or **onError**.
5. When the application detects an error itself, **cancel the subscription** and fail the future.

### 6.1. BodySubscriber Code Without Buffering the Entire Response

The example below computes the **SHA-256 of received body bytes** while rejecting responses exceeding **maxBytes**. Each request uses a **new instance**, avoiding shared mutable state across concurrent HTTP exchanges.

~~~java
import java.io.IOException;
import java.net.http.HttpResponse;
import java.nio.ByteBuffer;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Flow;

public final class Sha256BodySubscriber
        implements HttpResponse.BodySubscriber<byte[]> {

    private final CompletableFuture<byte[]> body = new CompletableFuture<>();
    private final MessageDigest digest;
    private final long maxBytes;

    private Flow.Subscription subscription;
    private long received;

    public Sha256BodySubscriber(long maxBytes) {
        if (maxBytes < 0) {
            throw new IllegalArgumentException("maxBytes must be >= 0");
        }
        this.maxBytes = maxBytes;
        try {
            this.digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
    }

    @Override
    public CompletionStage<byte[]> getBody() {
        return body;
    }

    @Override
    public void onSubscribe(Flow.Subscription s) {
        this.subscription = s;
        s.request(1);
    }

    @Override
    public void onNext(List<ByteBuffer> buffers) {
        try {
            for (ByteBuffer buffer : buffers) {
                int nextBytes = buffer.remaining();

                // Prevent both exceeding the limit and addition overflow.
                if (nextBytes > maxBytes - received) {
                    throw new IOException("Response body too large");
                }

                received += nextBytes;
                digest.update(buffer);
                // update(ByteBuffer) consumes from position to limit.
            }

            subscription.request(1);
        } catch (Exception ex) {
            subscription.cancel();
            body.completeExceptionally(ex);
        }
    }

    @Override
    public void onError(Throwable error) {
        body.completeExceptionally(error);
    }

    @Override
    public void onComplete() {
        body.complete(digest.digest());
    }
}
~~~

**Points to read carefully:**

- **MessageDigest.update(ByteBuffer)** consumes remaining bytes in the buffer and advances **position** to **limit**. Do not reuse the buffer after processing without explicit reason.
- In the sample code, processing each byte batch is synchronous, short, and retains only a digest object. If computation is long or writes to a slow device, use a bounded executor/queue architecture instead of locking the callback long-term.
- Checking **nextBytes > maxBytes - received** blocks oversized responses while avoiding integer overflow on large numbers.
- On error detection, call **cancel()** AND **completeExceptionally()** so the caller observes failure. Never just cancel and abandon the future.
- **onError** can fire on connection reset, truncated body, or transport errors; **onComplete** solely represents normal completion at the subscriber layer.
- SHA-256 here is computed over **body bytes delivered to the subscriber by the HTTP client** after protocol framing. If the server uses **Content-Encoding** such as gzip, clarify whether the expected checksum is over content-encoded bytes or decompressed data; do not assume the two values match.

### 6.2. Using BodyHandler to Create One Subscriber per Response

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.HexFormat;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://api.example.com/v1/files/42"))
        .timeout(Duration.ofSeconds(30))
        .GET()
        .build();

long maxBytes = 50L * 1024 * 1024; // 50 MiB.

HttpResponse.BodyHandler<byte[]> sha256Handler =
        info -> new Sha256BodySubscriber(maxBytes);

HttpResponse<byte[]> response = client.send(request, sha256Handler);

if (response.statusCode() != 200) {
    throw new IllegalStateException(
            "Upstream HTTP " + response.statusCode());
}

String digestHex = HexFormat.of().formatHex(response.body());
System.out.println(digestHex);
~~~

**HexFormat** exists in modern JDKs such as Java 17+; the snippet suits Java 21. **sha256Handler** receives **ResponseInfo** without inspecting status/headers yet; each invocation creates an independent subscriber instance. In the example, **client.send** with the custom subscriber returns once the `byte[]` result from the future completes, i.e., after the entire body is consumed or fails.

If you need to reject large error bodies as soon as headers arrive, **BodyHandler** can inspect **ResponseInfo.statusCode()** and **headers()** and return a different subscriber. This enables **early rejection/bounding of responses** without waiting to parse the entire body. Still, **Content-Length may be missing, wrong, or describe compressed bytes differently from decompressed data**; keep counting actual received bytes.

### 6.3. Distinguishing mapping from True Streaming

The JDK can transform the result of a BodySubscriber into another value:

~~~java
HttpResponse.BodyHandler<Integer> lengthHandler = info ->
        HttpResponse.BodySubscribers.mapping(
                HttpResponse.BodySubscribers.ofByteArray(),
                bytes -> bytes.length);
~~~

This snippet returns the **byte[] length**, yet **does not stream memory-efficiently**, because **ofByteArray()** still buffers the entire response body before running the mapping function. If your goal is bounding memory or processing incrementally, choose a **BodySubscriber** with appropriate consumption upfront, such as **Sha256BodySubscriber** above.

## 7. Selecting a Handler by Status and Headers with ResponseInfo

**HttpResponse.BodyHandler&lt;T&gt;** is a function accepting **HttpResponse.ResponseInfo**. Before consuming the body, it can inspect:

- **statusCode()**: 200, 206, 404, 429, 500, etc.
- **headers()**: Content-Type, Content-Length, Content-Encoding, Retry-After, ETag, Content-Range...
- **version()**: HTTP version of the response.

Example: avoid loading unnecessary error bodies into RAM, retaining content only on success:

~~~java
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

HttpResponse.BodyHandler<String> handler = info -> {
    if (info.statusCode() >= 400) {
        // Read and discard body, returning a fixed value instead of content.
        return HttpResponse.BodySubscribers.replacing("");
    }
    return HttpResponse.BodySubscribers.ofString(StandardCharsets.UTF_8);
};

HttpResponse<String> response = client.send(request, handler);

if (response.statusCode() >= 400) {
    throw new IllegalStateException(
            "HTTP " + response.statusCode());
}
~~~

**replacing("")** returns a subscriber that does not accumulate the entire body as a String; the HTTP body still must be handled/consumed appropriately by transport. For an enormous error body or a peer sending endlessly, **discarding data does not replace deadlines and resource limits**. If you need to read an error body for diagnostics, design a subscriber retaining at most an allowed number of bytes before cancelling or streaming.

**Error classification note:** JDK HttpClient does not automatically convert HTTP 4xx/5xx into exceptions. Status **200** also does not prove content is valid JSON or complete; the body phase can still fail during consumption. When receiving **206 Partial Content**, the caller must check **Content-Range**, ETag, and its Range request, rather than treating it as a complete download if business logic requires the whole resource.

### 7.1. Content-Type and Charsets

If the response is text, UTF-8 bytes of a single character can be split across **multiple ByteBuffers**. For instance, the character **ế** uses multiple UTF-8 bytes; the first byte might sit at the end of the previous buffer and remaining bytes in the next buffer. Therefore, the following is **not safe for arbitrary Unicode text**:

~~~java
// NOT safe enough: UTF-8 bytes may be split across buffers.
String chunk = StandardCharsets.UTF_8.decode(buffer).toString();
~~~

A decoder that does not preserve state across calls can emit replacement characters when hitting an incomplete byte sequence. When parsing text incrementally, use a stateful **CharsetDecoder** across buffers handling **underflow/overflow** and flushing at completion, or use **ofLines()**, **ofInputStream() + InputStreamReader**, or a streaming JSON/text parser that supports chunk boundaries.

Similarly, never use **List&lt;ByteBuffer&gt;** boundaries to infer JSON object, XML element, or NDJSON line boundaries.

## 8. Integrity and Response Size

Chunked body reading permits incremental size and checksum verification, but you must understand the limits of HTTP signals:

| Signal | Purpose | Does Not Guarantee |
| --- | --- | --- |
| **Content-Length** | Indicates declared HTTP message content length. | Does not prove all bytes arrived or data is valid for business logic; may be absent. |
| **Content-Encoding** | Indicates content coding such as gzip/br. | Does not indicate whether client auto-decompresses; check implementation. |
| **ETag** | Server's representation validator. | Not inherently the SHA-256 of the body; do not assume arbitrary checksum semantics. |
| **Contractual Digest/Content-Digest** | Can support integrity verification when properly authenticated. | Does not inherently authenticate origin without a trust binding. |
| **206 + Content-Range** | Represents a slice of a resource. | Not the whole file if other slices are missing. |
| **onComplete termination** | HTTP client considers the body stream finished normally. | Does not confirm valid JSON schema or business validity. |

When downloading files safely:

1. Validate endpoint, scheme/host, and redirect policy before connecting.
2. Check status, **Content-Type**, and declared length when present.
3. Enforce **actual received byte limits**; for files, control disk quota/space.
4. Compute checksums when data integrity contracts exist; ensure checksum runs on the exact byte representation agreed upon by both sides.
5. Commit the file only after stream completion, checksum match, and business checks succeed.
6. Clean up temp files/streams on timeout, cancellation, HTTP error, or validation failure.

Some libraries or transports perform **transparent decompression** depending on configuration. If data is compressed on the wire and decompressed before reaching application code, the size consumed by the application **can be far larger than the response's Content-Length**. Guard against high-expansion compressed payloads ("zip bombs") by enforcing limits on **post-decompression** data at that layer.

## 9. BodySubscriber, Timeouts, and Connection Management

Streaming bodies extend the lifespan of requests and HTTP resources:

~~~text
Headers received  ──>  Byte 1 received  ──>  Byte N received  ──>  onComplete
       |                     |                      |
  status ready        Application processes    Connection stays busy
~~~

If the caller reads status and abandons the stream, the network exchange may still have unconsumed data. Consequently, the connection may not return to reuse promptly, pending requests grow, pool/socket wait times climb, and the system appears starved of connections despite responses having status 200.

### 9.1. Completion Milestones That Must Be Distinguished

| Milestone | What Has Happened | What Can Still Happen |
| --- | --- | --- |
| **Status/headers received** | HTTP code and metadata are known. | Body may still be huge or zero bytes arrived yet. |
| **getBody() completes for InputStream/Publisher** | Caller holds a handle to read. | Data may still be transferring; errors can occur during consumption. |
| **onComplete() on streaming subscriber** | HTTP source finished normally. | Application still needs to parse/checksum/commit business logic. |
| **onError() or cancel()** | Body consumption ended abnormally or was cancelled. | Server may still be processing; connection may not be reusable. |

**HttpRequest.Builder.timeout(...)** scope depends on JDK HttpClient and the body handler type; do not assume it always bounds **all the time the caller spends reading InputStream after response returns**. For long-running streams, add an **application-level deadline**, monitor throughput/progress, and provide cancellation when data is no longer needed.

### 9.2. Cancelling Asynchronous Requests

~~~java
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

CompletableFuture<HttpResponse<String>> call =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString());

// When caller no longer needs the request:
boolean cancelled = call.cancel(true);
~~~

**cancel(true)** requests cancellation of the corresponding future/exchange in the JDK HttpClient implementation. Cancellation may be asynchronous; do not treat it as proof the server stopped processing or rolled back a POST. With **ofInputStream**, manage **closing the stream**; with **ofPublisher**, manage **Subscription.cancel()**; cancelling an already-completed future holding a streaming handle may no longer stop active reading.

For requests with side effects where the client sees a mid-stream failure, evaluate **idempotency keys** or status lookups before retrying. BodySubscriber only solves **how the body is received**, not permission to replay write operations.

### 9.3. When Downstream Is Slow

If the application reads body bytes from the network and writes them to a slow store:

- **ofInputStream** can block on read/write; run on a suitable executor or virtual threads when using an imperative model.
- **ofPublisher** can request data per demand, yet callbacks should never run unbounded blocking I/O. Use bounded queues, concurrency caps, proper buffer copying, and error signal handling.
- Ensure **every byte-consumption step** respects limits; avoid intermediate pipeline operators like **collectList()** or buffering all chunks before processing.
- Set a maximum duration for the operation and a cancellation policy if storage stops responding, so connections are not held indefinitely.

## 10. Common Implementation Mistakes

| Practice | Problem | Fix |
| --- | --- | --- |
| Using **ofString()** for unknown-sized files | Can hold entire body on heap; prone to OOM. | Use **ofFile**, **ofInputStream**, **ofPublisher**, or custom subscriber with byte limit. |
| Using **ByteBuffer.capacity()** as received byte count | Capacity is not unread byte count. | Use **remaining()** before consuming. |
| Calling **buffer.array()** everywhere | Direct/read-only buffers may deny backing array access. | Use ByteBuffer APIs; copy only when truly needed. |
| Treating one **onNext** as one HTTP chunk/JSON record | Transport splits/merges bytes arbitrarily. | Build framing/decoding at the data layer. |
| Calling **request(0)** or negative numbers | Violates Flow contract, typically causes errors. | Request only positive amounts or cancel. |
| Failing to call **request(n)** after onSubscribe | Publisher receives no demand; response may hang. | Demand data in controlled batches. |
| Never completing **getBody()** future | Caller waits forever despite subscriber receiving terminal signal. | Call complete/completeExceptionally across all branches. |
| Holding **ByteBuffer** for async processing after callback | Buffer may become invalid or be reused. | Copy data into owned memory before handing to another task. |
| Calling **read()** once and assuming full body | Stream may return fewer bytes than requested. | Loop reading until EOF or confirmed length; handle errors. |
| Forgetting **close()** on InputStream/Stream | Exchange/connection can retain resources. | Try-with-resources, cleanup on error/cancel. |
| Trusting **Content-Length** as an absolute body limit | Header may be absent or fail to reflect decompressed data. | Count actual bytes and enforce limits at each layer. |
| Calling **join()** on an event loop | Stalls asynchronous execution. | Chain CompletionStage/Publisher or execute on an appropriate thread. |
| Retrying a POST after reading a partial response | May duplicate an already-committed operation. | Classify errors, enforce idempotency, investigate server state. |

## 11. Testing BodySubscriber and Network Streaming

Use a simulated HTTP server for integration tests and a manually controlled **Flow.Publisher** to unit test subscribers. For this lesson, verify not only received content, but also **byte counts**, **future states**, **signal counts**, **cancellation**, and **resource release**.

### 11.1. Test Matrix

| Scenario | What to Verify |
| --- | --- |
| Empty body | **onComplete**, valid body value; empty-string checksum if using SHA-256. |
| Small body split across multiple ByteBuffers | Total bytes and checksum match regardless of arbitrary splits. |
| One onNext containing multiple ByteBuffers | Every buffer in the list is consumed. |
| Buffer with **position != 0** | Only **remaining()** is read, excluding already-consumed prefix. |
| Direct/read-only ByteBuffer | Does not depend on **array()**; processes normally. |
| Multi-byte UTF-8 split across two buffers | Stateful decoder handles split without replacement characters. |
| Body exactly equal to **maxBytes** | Completes; not falsely rejected. |
| Body exceeds **maxBytes** by one byte | Cancels, fails future, does not commit data. |
| Server closes mid-response | Receives onError or InputStream read error; does not report success. |
| HTTP 404/429/503 with large body | Does not buffer errors unboundedly; preserves status and Retry-After when needed. |
| Publisher emits no data after subscribe | Deadline/cancel prevents infinite hang. |
| Subscriber never requests | Test detects stall due to missing demand. |
| Cancel mid-stream | Stops delivering data to subscriber and releases source properly. |
| Slow response, connection drops mid-way | Does not rely solely on status 200 to conclude download succeeded. |
| Many concurrent downloads | Heap, pool, disk quota, and timeouts stay bounded. |

### 11.2. Unit Testing a Custom Subscriber Without an HTTP Server

You can invoke callbacks directly to test byte-consumption logic. This JUnit 5 illustration checks that the subscriber computes SHA-256 accurately and requests data on subscription:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.List;
import java.util.concurrent.Flow;
import org.junit.jupiter.api.Test;

class Sha256BodySubscriberTest {
    private static final class RecordingSubscription
            implements Flow.Subscription {
        long requested;
        boolean cancelled;

        @Override
        public void request(long n) {
            requested += n;
        }

        @Override
        public void cancel() {
            cancelled = true;
        }
    }

    @Test
    void consumesSeveralBuffersAndCompletes() throws Exception {
        Sha256BodySubscriber subscriber =
                new Sha256BodySubscriber(1024);
        RecordingSubscription subscription = new RecordingSubscription();

        subscriber.onSubscribe(subscription);
        subscriber.onNext(List.of(
                ByteBuffer.wrap("hel".getBytes(StandardCharsets.UTF_8)),
                ByteBuffer.wrap("lo".getBytes(StandardCharsets.UTF_8))));
        subscriber.onComplete();

        byte[] expected = MessageDigest.getInstance("SHA-256")
                .digest("hello".getBytes(StandardCharsets.UTF_8));
        byte[] actual = subscriber.getBody()
                .toCompletableFuture().join();

        assertArrayEquals(expected, actual);
        assertEquals(2, subscription.requested);
        assertFalse(subscription.cancelled);
    }
}
~~~

This is a **unit test of callback logic**; it does not prove how real HTTP transport emits signals across threads or ordering. With a stricter mock publisher, also test **cancel** upon exceeding the limit and **onError** mid-read; the test needs no external lessons to understand the contract.

### 11.3. Integration Testing with a Data-Controllable Server

When using **MockWebServer**, **WireMock**, or equivalent test servers, generate responses that:

1. Return **200** with accurate **Content-Length**, sending the body across many small batches.
2. Send **HTTP/1.1 chunked** with chunks of varying sizes, including a chunk split inside a UTF-8 character.
3. Return **200** headers and **drop the connection** before sending all bytes.
4. **Pause sending data** midway to test deadlines and cancellation.
5. Return **413/429/503** with error bodies or **Retry-After**, ensuring error mapping does not ignore statuses.
6. Return a body **exceeding quota** while Content-Length is missing or wrong; the subscriber must still count bytes itself.
7. Run many concurrent responses under load, verifying no unbounded growth in heap, file descriptors, or connection occupancy.

**HTTP chunk boundaries do not necessarily match ByteBuffers** seen by BodySubscriber. To test custom subscriber logic against arbitrary buffer splits, use a unit test emitting varied buffer boundaries. To test networking/connections/timeouts, use integration tests with the real JDK HttpClient and HTTP protocol.

## 12. Observing Streaming Responses in Production

A streaming response can run for a long time even though status was ready early. Measuring only time-to-headers does not reflect total integration duration. Monitor:

- **Time to first headers** and **time to first body bytes** when measurable.
- **Total body completion time** and time from first byte to last byte.
- **Actual bytes received**, bytes processed/written to disk, and error/abort rates.
- **Active streaming responses** and connection/pool occupancy.
- **Mid-stream read errors**, quota-exceeded bodies, checksum failures, Content-Length mismatches.
- **Cancellation reason**: caller disconnect, deadline, oversized body, downstream stopped consuming.
- **Retry attempt count** and upstream request ID for server correlation, especially when outcome is ambiguous.

Never use **URIs containing specific IDs**, tokens, or body contents as high-cardinality metric labels. When logging, exclude sensitive payloads and authorization headers. A **BodySubscriber** failure should be recorded as a **response body consumption failure**, distinct from connect timeouts or server-returned HTTP error statuses.

When debugging "client received 200 but got no data," check in order:

1. Did you **subscribe** to the publisher or read the stream?
2. Did the subscriber call **request(n) with positive n**?
3. Did **onNext** arrive but hit a decoder/framing error preventing downstream progress?
4. Were **onError/onComplete** handled and the **getBody()** future completed?
5. Is a blocking callback or full downstream queue stalling progress?
6. Was the response cancelled, timed out, stream-closed, or rejected for exceeding byte limits?

## 13. Quick Selection Rules

| Integration Scenario | Appropriate Choice | Control Conditions |
| --- | --- | --- |
| Small JSON GET with clear body bound | **BodyHandlers.ofString** | Verify status, charset, JSON schema, size cap. |
| Large file download saved to disk | **ofFile** or **ofInputStream** | Temp file, quota, checksum, cleanup, deadline. |
| Reading NDJSON line by line | **ofLines** or **InputStreamReader** | Line/record limits, close stream, UTF-8 decoder. |
| Flow pipeline consuming on demand | **ofPublisher** | Subscriber with full lifecycle/cancellation; bounded downstream. |
| Checksum/byte-count without retaining body | **Custom BodySubscriber** | Complete future, count bytes, request/cancel, error branches. |
| Need status/headers only | **discarding** or alternative subscriber | Do not keep body; still enforce timeout and cap endless peers. |
| Convert small byte[] to DTO | **mapping(ofByteArray(), ...)** | Still buffers full body; use only with size cap. |

**Core Takeaway:** BodySubscriber bridges HTTP transport and how the application consumes the response body. **onNext** delivers byte batches with arbitrary boundaries, **request(n)** regulates emission counts, and **getBody()** supplies the result or ongoing read handle. Choosing the right handler, managing stream/future lifecycles, and bounding resources keeps an HTTP client stable when handling large or abnormal responses.

### References

- [Java SE 21 — HttpResponse.BodySubscriber](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscriber.html) — subscriber interface and body CompletionStage.
- [Java SE 21 — HttpResponse.BodyHandler](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandler.html) — choosing a subscriber from response metadata.
- [Java SE 21 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — ofString, ofFile, ofInputStream, ofLines, ofPublisher factories.
- [Java SE 21 — HttpResponse.BodySubscribers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html) — factories and adapters, mapping, buffering.
- [Java SE 21 — Flow](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Flow.html) — Publisher, Subscriber, Subscription, and demand.
- [Java SE 21 — ByteBuffer](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/ByteBuffer.html) — position, limit, remaining, and byte access.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — status, content length, content encoding, and partial responses.
