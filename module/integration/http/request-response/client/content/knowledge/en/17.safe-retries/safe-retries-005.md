# Replayable Bodies and Limits of InputStream or One-Shot Data

## 1. Context: a request may have to send its body multiple times

Suppose a sales service sends an HTTP POST with a JSON body to create an order. The client starts sending the request, but the TCP connection resets before receiving a response. From the client side, it is unclear how many bytes the server received and whether the server already created the order.

If retrying automatically, there are at least two **independent** questions:

1. **Can the body be recreated for the next send?** A byte array, fixed file, or re-openable stream source differs from an already-read `InputStream` or event data emitted only once.
2. **Is re-executing the HTTP operation permitted?** A body can be replayed perfectly, yet a POST creating an order can still create duplicate orders if the server already processed the first send.

These two conditions are often conflated, leading to hard-to-reproduce bugs: retries sending an empty body, signatures becoming invalid, multipart uploads losing files, or payment logic running twice.

This lesson is in the **Safe Retries** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The module focuses on designing reliable HTTP clients—from URIs, headers, HTTP methods, and responses to authentication, timeouts, retries, connection management, observability, and testing abnormal network conditions. The focus here is **request-body replayability**, particularly with `InputStream` and single-read data sources.

**After this lesson, you will be able to:**

- Distinguish a request with a **replayable body**, an **idempotent** operation, and a **retryable** failure.
- Identify one-shot sources: `InputStream`, generators, message broker streams, user uploads, reactive hot publishers, and side-effecting bodies.
- Design reopenable body providers using file snapshots, operation-scoped immutable byte arrays, or `Supplier<InputStream>`.
- Understand the impact of 307/308 redirects, 401/407 authentication, proxies, and HTTP transport-level retries.
- Apply corresponding patterns to JDK HttpClient, Apache HttpClient 5, OkHttp, Spring RestClient/WebClient, and Spring Cloud OpenFeign.
- Build a retry policy with deadlines, backoff, idempotency keys, response cleanup, and tests verifying body bytes across attempts.

Examples use Java 17, Spring Framework 6.x, Reactor 3.x, Apache HttpClient 5, and common OkHttp/Feign APIs. **Always verify exact versions** when configuring automatic retries, upload handlers, or streaming transports: a Spring abstraction can swap HTTP backends without changing method signatures.

## 2. Three conditions that must be satisfied before retrying

A request should only be replayed when it passes all three gates:

| Gate | Question | PASS examples | FAIL examples |
|---|---|---|---|
| **Recoverable failure** | Might the status/error disappear on resend? | Transient 503, contract-permitted 429, connection reset | 400 invalid schema payload, 403 missing permissions |
| **Recreatable body** | Does every attempt receive a valid body with stable content? | `byte[]` snapshot, unchanged reopenable file | Same consumed `InputStream`, hot Flux |
| **Safely repeatable behavior** | Will two executions cause unwanted side effects? | Resource-reading GET; PUT with idempotent semantics and compatible contract | Transaction-creating POST without deduplication |

Add a **fourth gate for time budget**: does enough remaining deadline exist to wait out backoff, acquire a connection, send the body, and read the response?

```mermaid
flowchart TD
    A["Initial attempt fails"] --> B{"Error eligible for retry?"}
    B -->|No| F["Return root-cause error / handle business logic"]
    B -->|Yes| C{"Can body be replayed accurately?"}
    C -->|No| G["Do not retry; recover source or stop"]
    C -->|Yes| D{"Is operation safe to resend?"}
    D -->|No| H["Query status/idempotency before retrying"]
    D -->|Yes| E{"Budget and permit remain?"}
    E -->|No| I["Stop per deadline / retry budget"]
    E -->|Yes| J["Backoff + jitter; create new attempt"]
    J --> K["Resend exact body and key"]
```

**Replayability is a necessary condition, not a sufficient one.** Do not attach `retryWhen(...)`, `@Retryable`, or a Feign Retryer to every write method merely because the payload is currently a JSON DTO.

## 3. What state can a TCP failure leave the server in?

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant N as Network
    participant S as Server
    C->>N: POST /orders + request headers
    N->>S: Headers reach server
    C->>N: Initial part of body
    N->>S: Partial body
    Note over C,S: Connection resets before response
    C-xN: IOException / timeout
    Note over S: May not have processed, rejected, or already committed
    C->>S: Retry? Requires body replay and idempotency
    S-->>C: Response per key/contract
```

These possibilities can all produce the same client-side exception:

- The request **never left the machine**: DNS failure, pool acquire failure, connect refused.
- The server only received part of the body and could not process it.
- The server received the full body, executed and committed the transaction, then response headers were lost.
- The server returned status/headers, but the client hit a reset while reading the response body.
- A proxy forwarded the request upstream and then dropped its connection with the client.

You cannot conclude "no side effect occurred" based solely on `SocketTimeoutException`. Safe retries for write operations require a business contract: idempotency keys, fixed transaction IDs, unique constraints, status-lookup APIs, or reconciliation mechanisms.

### 3.1. The transport may replay the request before your retry code runs

Some HTTP clients have built-in retry mechanisms for certain network failures, redirects, or auth challenges. Depending on the library and configuration, a request might be resent inside `client.execute()` before an outer `RetryTemplate`/`retryWhen` ever triggers.

Therefore, verify the **actual HTTP attempt count at upstream**, not just how many times your adapter method ran. If two retry layers operate simultaneously, total attempts can multiply and exceed the budget.

## 4. What does "repeatable" actually mean?

A body is **repeatable** when its source/producer can supply valid data **for each request execution** without relying on already-consumed state. Some backends expose dedicated checks like Apache `HttpEntity.isRepeatable()` or OkHttp `RequestBody.isOneShot()`.

Distinguish three levels:

1. **Byte-sequence repeatable:** every open reads from the start and sends the exact same bytes. Required for byte-based content digests/signatures.
2. **Semantically equivalent content recreatable:** JSON or multipart may vary property ordering or boundaries while expressing the same request; insufficient if the server validates payload digests.
3. **Action re-executable:** creating/updating preserves the business outcome when repeated; this is the idempotency requirement, independent of the two levels above.

**Example:** `FileEntity` may be classified by a library as repeatable because it reopens the file; if another process modifies the file contents between two attempts, the payload is no longer identical. Thus an `isRepeatable()` flag does not itself guarantee **immutable** data.

### 4.1. Stateful bodies

```java
InputStream source = Files.newInputStream(path);

// First read consumes part of it; internal position in source has moved.
byte[] firstChunk = source.readNBytes(8192);

// Next read from the same source: does not rewind to the start of the file.
byte[] nextChunk = source.readNBytes(8192);
```

A standard `InputStream` is a cursor over a byte stream with read state. Once it reaches EOF or is closed, you cannot assume it can be re-read from the start.

`mark(int)`/`reset()` is **not** a general replay solution either: many streams do not support marking, read limits can be exceeded, network connections cannot rewind time, and the HTTP library may have already closed the stream.

### 4.2. "Re-reading an object" can also change the payload

```java
record UploadCommand(String id, Instant createdAt) {}

// If each attempt generates Instant.now(), the requests are no longer identical.
UploadCommand attempt1 = new UploadCommand("x-7", Instant.now());
UploadCommand attempt2 = new UploadCommand("x-7", Instant.now());
```

Do not arbitrarily regenerate timestamps, nonces, sequences, idempotency keys, or HMAC signatures on each retry if the contract requires a single logical operation. Each attempt may carry its own trace/span ID, but the **operation ID** and business data must remain stable per policy.

## 5. Classification table of request body sources

| Source | Typical replayability | Main risk | Solution |
|---|---|---|---|
| Fixed `String` | Usually repeatable | Different charset across attempts | Encode with consistent UTF-8/media type |
| `byte[]` | Usually repeatable | Array mutated/large memory footprint | Snapshot/copy at start of operation |
| Immutable JSON DTO | Can be re-serialized | Jackson config, random timestamps, mutated fields | Freeze DTO/config before retrying, test bytes |
| Fresh `ByteArrayInputStream` from `byte[]` | Repeatable if created **fresh per attempt** | Sharing one already-read stream | Supplier creating a new instance |
| **Same instance** of `ByteArrayInputStream` | Practically one-shot regarding read position | Next attempt starts at EOF | Do not share; create fresh |
| `Path` to unchanged file | Usually reopenable | File written/modified/deleted | File snapshot + checksum/size |
| Open `FileInputStream` | One-shot | Position, close, concurrent reads | Open a new stream per attempt |
| `InputStreamResource` wrapping an open stream | Usually single-use | Cannot reopen safely | `FileSystemResource` or new source if suitable |
| HTTP multipart with static files | Potentially repeatable | Part streaming, boundary, token, file mutation | Snapshot every part, test transport |
| Multipart with camera/live stream | One-shot | Cannot rewind emitted data | Do not retry or spool beforehand |
| Reactive `Flux.just(...)` with stable data | Cold/re-subscribable in simple cases | Mutable data; generates bytes later each time | Verify each subscription re-emits |
| Reactive hot `Flux`/unicast sink | Potentially one-shot | Already emitted/lost data before new subscriber | Snapshot or replayable source |
| Kafka consumer / queue message stream | Usually single-consume | Offset/ack, ordering, side effects | Durable snapshot, operation ID |
| Random or time-based generator | Replayable but produces different data | Generates different payload on retry | Freeze seed/output at operation level |

This is an **assessment of data sources**, not a promise that every HTTP library interprets them identically. A theoretically repeatable DTO can still fail if an encoder writes directly from a one-shot InputStream or receives a one-shot multipart part.

## 6. InputStream: limits of single-read data

### 6.1. Reusing the same InputStream can produce an empty body

Pattern to avoid:

```java
InputStream stream = Files.newInputStream(uploadPath);

for (int attempt = 1; attempt <= 3; attempt++) {
    // Pseudocode: if this function consumes/closes the stream on attempt 1,
    // attempt 2 cannot assume the stream is still at the beginning.
    sendBody(stream);
}
```

`sendBody` is an illustrative function, **not** a Spring/JDK API. It demonstrates the architectural flaw: the retry loop repeats the call without **recreating the body source**.

Consequences depend on the backend:

- Subsequent attempt sends empty bytes and the server receives mismatched Content-Length/byte count.
- Stream is already closed; writing the body throws `IOException`.
- Half the payload is sent, causing the server to return 400, 408, or reset.
- Library detects non-repeatability and immediately refuses to retry.
- Failure happens before the handler sees a status, complicating diagnostics.

### 6.2. When can a new stream be opened?

A `Path` pointing to an immutable file can act as a **factory for multiple InputStreams**:

```java
Path snapshotFile = Path.of("/data/outbox/order-42.json");

Supplier<InputStream> openFresh = () -> {
    try {
        return Files.newInputStream(snapshotFile);
    } catch (IOException ex) {
        throw new UncheckedIOException(ex);
    }
};
```

Each call to `openFresh.get()` must produce a new stream. The creator or HTTP client must be responsible for closing the stream via the proper API. **Never** return the same pre-opened `FileInputStream` from outside the supplier.

A supplier only guarantees re-openability, not that the **file contents remain unchanged**. If the file is being modified, you need an independent snapshot, appropriate permissions, size/checksum checks, and lifecycle management until all attempts finish.

### 6.3. What if the source is a socket, stdin, or live user stream?

With `System.in`, live cameras, upload bodies currently streaming from a browser, websocket feeds, or a response body piped from another upstream, it may be **impossible to retrieve bytes from the beginning**.

Options:

- **Stop retrying** for errors occurring after body transmission begins.
- **Buffer in RAM** if the payload is small and size-bounded.
- **Spool to a temporary file on disk** and only issue the HTTP request once the snapshot is complete.
- **Design a resumable protocol** with offsets/chunk IDs/checksums or an upload session API.
- **Pass a stored object reference** instead of streaming directly multiple times.

Do not call a source "repeatable" merely because its Java class has a `read()` method.

### 6.4. Buffering is a resource and security decision

Buffering the whole body can provide replayability, but introduces:

- Heap pressure/GC pauses and OutOfMemoryErrors under hundreds of concurrent uploads.
- Disk exhaustion if spool files lack quotas, TTLs, and cleanup.
- Writing sensitive data to unencrypted disk; requires appropriate file permissions and encryption/retention.
- Increased latency since the entire body must be read before starting the HTTP request.
- Inability to support infinite continuous streams such as live SSE/telemetry.

Explicitly set `maxBodyBytes`, `maxSpoolBytes`, total concurrency, and deadlines. Clean up snapshots on completion, failure, cancellation, or timeout. Do not keep temporary files indefinitely just because the server has not responded yet.

## 7. Designing a reopenable BodySource

A useful pattern separates **the description of the data source** from **the read cursor of a single attempt**:

```java
public interface ReplayableBodySource {
    InputStream openStream() throws IOException;
    long size() throws IOException;
}
```

Implementation backed by a `byte[]` snapshot:

```java
public final class ByteArrayBodySource implements ReplayableBodySource {
    private final byte[] bytes;

    public ByteArrayBodySource(byte[] input) {
        this.bytes = Arrays.copyOf(input, input.length);
    }

    @Override
    public InputStream openStream() {
        return new ByteArrayInputStream(bytes);
    }

    @Override
    public long size() {
        return bytes.length;
    }
}
```

This class creates a **new InputStream** over the same private byte array, preventing caller mutation. Returning a `ByteArrayInputStream` alone does not guarantee the HTTP library closes it properly; wire it into the appropriate body-publishing API.

A file-based implementation:

```java
public record FileSnapshotBodySource(Path snapshot)
        implements ReplayableBodySource {

    @Override
    public InputStream openStream() throws IOException {
        return Files.newInputStream(snapshot);
    }

    @Override
    public long size() throws IOException {
        return Files.size(snapshot);
    }
}
```

This is merely the **source-reopening mechanism**. Production must ensure the snapshot file is not modified; you can record SHA-256 and size at the start of the operation and verify them, or use object storage with immutable version IDs/generations.

### 7.1. Invariants to preserve across attempts

For one logical operation:

```text
Operation ID = op-42
Idempotency-Key = op-42
HTTP method = POST
URI = /orders
Content-Type = application/json
Logical body = snapshot #sha256:...
Attempt 1 = same operation + same body
Attempt 2 = same operation + same body
```

Values such as `traceparent`/`X-Request-Attempt` may vary per attempt if the contract permits, but the operation identifier, business data, signatures, and hashes must be managed consistently.

If an HMAC signature depends on a per-attempt timestamp/nonce, you may need to re-sign the **exact bytes of that attempt**. Never change payload bytes while sending an old checksum/signature. Separate *request body snapshot* from *per-attempt authentication metadata*.

## 8. How do Content-Length, chunked transfer, and multipart affect this?

### 8.1. Content-Length does not mean repeatable

Knowing `Content-Length: 1024` only states the intention to send 1024 octets. A consumed `InputStream` still cannot be replayed even though its length was known in advance.

On retry, if the stream only has 400 bytes left while the header still says 1024, the HTTP client may throw framing errors or the server will wait for more bytes. Never retain an old Content-Length when changing the body source.

### 8.2. Chunked encoding does not make a stream rewindable either

`Transfer-Encoding: chunked` allows streaming a body of unknown total size under HTTP/1.1 framing. It **does not provide replay**. HTTP/2 does not use chunked transfer coding; DATA frames and stream flow control are separate from the application's byte source.

### 8.3. Multipart is more complex than a single file

A multipart POST can contain:

- A JSON metadata part.
- A file part.
- Filenames, media types, and part headers.
- A boundary generated by the encoder.
- A single-use streaming part.

If only the file part can be reopened while the metadata generator changed, the overall request is no longer stable. With signed payloads, differing boundaries across attempts can also change the body digest even though the meaning of the parts did not change. When **byte-for-byte replay** is needed, snapshot the **entire multipart representation** or have a process that re-signs the exact emitted body.

Do not manually set a `multipart/form-data` Content-Type with a hardcoded boundary that mismatches the body encoder. Let the encoder manage the boundary and test it in practice.

### 8.4. Compression, encryption, and signatures

If the request body is compressed (`Content-Encoding: gzip`), encrypted, or signed, clarify whether replay happens **before** or **after** the transformation step. A gzip encoder with timestamp headers, random IVs, or nondeterministic output can produce different bytes even from identical source JSON.

Choose an explicit contract:

- Does the server accept equivalent content after decompression/decryption?
- Or does the server require exact bytes + digest + signature matching the prior attempt?

Safe retries must satisfy the real contract, not merely compare DTO fields.

## 9. Why do redirects and authentication challenges require replay?

Not only 503 retries; a client may also need to resend a body within the same logical request:

| Situation | Reason body must be replayed | Warning |
|---|---|---|
| `307 Temporary Redirect` | Resend same method and body to new URI | Only follow permitted hosts; check Authorization |
| `308 Permanent Redirect` | Similar to 307, permanent | Do not forward credentials to unfamiliar origins |
| `301/302` | Some clients may change POST to GET per policy | Do not assume body always replays; test final method |
| `401 Unauthorized` + challenge | Auth mechanism may require re-executing the request | Client may already have sent the body on the first attempt |
| `407 Proxy Authentication Required` | Proxy may require re-authentication | Do not leak upstream tokens/auth to the proxy |
| Stale connection retry | Transport retries after socket closes | Server-side side effect may be uncertain |
| `Expect: 100-continue` | Server may reject early before body | Does not guarantee body was never sent |

**Do not** automatically follow redirects with Authorization, cookies, tokens, or sensitive payloads to URIs outside an allowlist. Idempotency and replayability logic must still be evaluated even when the library handles resending automatically.

### 9.1. Expect: 100-continue does not solve replay

With `Expect: 100-continue`, the client can wait for a `100 Continue` response before streaming a large body. The server gets a chance to return 401, 413, or reject early. However:

- Servers/proxies do not necessarily support it as expected.
- The client has a timeout waiting for 100 and may proceed to send the body per policy.
- Once body transmission begins, network errors can still happen.

This is a technique to reduce wasted data transmission, **not a substitute** for replayable bodies or idempotency keys.

## 10. JDK HttpClient: BodyPublisher and Supplier<InputStream>

`java.net.http.HttpRequest.BodyPublishers` provides factories with varying repeatability.

### 10.1. Small bodies: ofString, ofByteArray

```java
byte[] bodySnapshot =
    "{\"orderId\":\"o-42\",\"quantity\":2}"
        .getBytes(StandardCharsets.UTF_8);

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://orders.example/api/orders"))
    .timeout(Duration.ofSeconds(4))
    .header("Content-Type", "application/json")
    .header("Idempotency-Key", operationId)
    .POST(HttpRequest.BodyPublishers.ofByteArray(bodySnapshot))
    .build();
```

`BodyPublishers.ofString(...)` and `ofByteArray(...)` can re-supply content if the HTTP transport requests re-subscription. However, callers should not mutate `bodySnapshot` after creating the publisher. To guarantee stability, make a private copy dedicated to the operation.

**Do not** load gigabyte uploads into a `byte[]` just to get replayability. Use files/suppliers when payloads are large and stable.

### 10.2. Large bodies: ofFile(Path)

```java
Path snapshot = Path.of("/data/outbox/order-42.bin");

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://upload.example/api/imports"))
    .header("Content-Type", "application/octet-stream")
    .header("Idempotency-Key", operationId)
    .POST(HttpRequest.BodyPublishers.ofFile(snapshot))
    .build();
```

`ofFile` reads file data when the request body is emitted; the file must exist, be readable, and maintain proper content across retries. If the file is modified between attempts, "re-openable" does not mean "unchanged payload."

For sensitive cases, create a snapshot with clear ownership before building the request, store its checksum, and lock the file's lifecycle until the operation finishes.

### 10.3. ofInputStream(Supplier): each invocation must open a new stream

`BodyPublishers.ofInputStream(...)` takes a `Supplier<? extends InputStream>` **specifically to support resending the request when needed**, because the JDK does not buffer the entire stream automatically.

```java
Path snapshot = Path.of("/data/outbox/order-42.bin");

Supplier<InputStream> freshStream = () -> {
    try {
        return Files.newInputStream(snapshot);
    } catch (IOException e) {
        throw new UncheckedIOException(e);
    }
};

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://upload.example/api/imports"))
    .header("Content-Type", "application/octet-stream")
    .header("Idempotency-Key", operationId)
    .POST(HttpRequest.BodyPublishers.ofInputStream(freshStream))
    .build();
```

The JDK Javadoc notes the supplier **may be called multiple times** if the request must be resent. If the supplier returns `null` on a subsequent invocation, the request may fail; this is not a safe fallback strategy.

**WRONG:**

```java
InputStream same = Files.newInputStream(snapshot);

// Same stream returned every time; does not guarantee replay:
Supplier<InputStream> broken = () -> same;
```

A valid supplier must create a **new input stream** each time; both the current stream and the snapshot file must be closed/cleaned up under proper ownership. The producer may be cancelled mid-read, so test cancellation and avoid suppliers holding unsynchronized shared state.

### 10.4. fromPublisher is only repeatable if the Publisher supports re-subscription

JDK `BodyPublishers.fromPublisher(Flow.Publisher<? extends ByteBuffer>)` does not prove the `publisher` supports repeat subscriptions. If the publisher reads from a single-emit network queue or retains cursor position across subscriptions, the request cannot automatically replay.

Do not assume: "using `Flow.Publisher` means repeatable by default." Verify both the source and behavior when a second subscription begins.

### 10.5. Note on auto-redirects and HTTP request timeout

`HttpClient` has a redirect policy configured on the builder; that does not mean every request should follow redirects. `HttpRequest.timeout(...)` bounds time per JDK semantics and is no substitute for guaranteeing the server had no side effects.

Even when a BodyPublisher can reopen, **never** automatically enable POST retries when the server may have written data. Combine with operation IDs and API deduplication.

## 11. Apache HttpClient 5: HttpEntity.isRepeatable()

Apache HC5 provides a direct predicate to check entity replayability: `HttpEntity.isRepeatable()`.

| Common entity | `isRepeatable()` typically returns | Notes |
|---|---|---|
| `StringEntity` | `true` | Text whose content is stored internally |
| `ByteArrayEntity` | `true` | Byte data held in memory |
| `FileEntity` | `true` | Reopens file; content may change if file is not a snapshot |
| `InputStreamEntity` | **`false`** | Holds a stateful-position stream; does not auto-rewind |
| `BufferedHttpEntity` | Depends on wrapper; can buffer a non-repeatable source | Watch memory limits and actual behavior |

Apache Javadoc confirms `InputStreamEntity.isRepeatable()` returns `false` and `FileEntity.isRepeatable()` returns `true`. This is a helpful signal so the backend recognizes a request is unsafe to auto-replay at the transport level. Even so, not every retry policy queries this flag identically.

### 11.1. Creating a repeatable file entity

```java
Path snapshot = Path.of("/data/outbox/order-42.bin");

HttpPost request = new HttpPost(
    "https://upload.example/api/imports"
);
request.setHeader(
    HttpHeaders.CONTENT_TYPE, "application/octet-stream"
);
request.setHeader("Idempotency-Key", operationId);
request.setEntity(
    new FileEntity(
        snapshot.toFile(),
        ContentType.APPLICATION_OCTET_STREAM
    )
);
```

`FileEntity` can recreate content from the file. For application-level retries, it is better to build a **new HttpPost per attempt**, with the same file snapshot and operation key. Apache docs warn that classic request/entity objects must not be shared concurrently across threads or freely re-executed if state has changed.

### 11.2. Non-repeatable InputStreamEntity

```java
InputStream oneShot = Files.newInputStream(snapshot);

HttpPost request = new HttpPost(
    "https://upload.example/api/imports"
);
request.setEntity(
    new InputStreamEntity(
        oneShot, ContentType.APPLICATION_OCTET_STREAM
    )
);

// Entity holds a one-shot stream:
boolean repeatable = request.getEntity().isRepeatable();
// repeatable == false
```

This illustrative snippet **does not execute an HTTP request**; if code executes it, stream and response closing must be managed per API. Do not catch an exception and reuse the same entity in a `for` loop.

### 11.3. Response handler and resources

```java
int status = apacheClient.execute(
    request,
    response -> {
        int code = response.getCode();
        // Read or consume response body per contract.
        EntityUtils.consume(response.getEntity());
        return code;
    }
);
```

The example assumes `apacheClient` is a shared `CloseableHttpClient`. A response handler helps release resources per Apache's API. For error bodies needing parsing, read with a size limit and handle the status—do not discard all error bodies and return false success.

**Never** treat `isRepeatable()==true` as the final retry decision: POST can create duplicate data, and retries require deadlines/backoff/idempotency.

## 12. OkHttp: RequestBody.isOneShot() and duplex

In OkHttp, request bodies can be implemented via a custom `RequestBody`. The `isOneShot()` method signals that the body may only be transmitted once. In certain configurations, OkHttp may retry on route failures, proxy authentication, or redirects; with a one-shot body, automatic replay may not be possible.

### 12.1. A one-shot body from InputStream

OkHttp 4.x example in Java:

```java
InputStream source = Files.newInputStream(snapshot);

RequestBody oneShot = new RequestBody() {
    @Override
    public MediaType contentType() {
        return MediaType.get("application/octet-stream");
    }

    @Override
    public boolean isOneShot() {
        return true;
    }

    @Override
    public void writeTo(BufferedSink sink) throws IOException {
        try (InputStream in = source) {
            byte[] buffer = new byte[16 * 1024];
            int n;
            while ((n = in.read(buffer)) != -1) {
                sink.write(buffer, 0, n);
            }
        }
    }
};
```

This code clearly states the **one-shot contract**; ensure the stream is closed even if the request is never sent or is cancelled before `writeTo` executes. Production implementations should have a dedicated lifecycle owner rather than relying solely on `writeTo` to clean up the stream.

**Do not** invoke `writeTo` again on the same body expecting `source` to have rewound to the beginning. Never omit `isOneShot()==true` to "force the library to retry"; instead, build the body from truly replayable data or refuse to retry.

### 12.2. File and byte bodies

OkHttp provides factories creating `RequestBody` from bytes, text, or files. When the source is stable, these are better suited than sharing an open `InputStream`. Still, if the file is updated during resends, the content can differ.

`RequestBody.isDuplex()` is a separate contract: duplex allows simultaneous request and response interaction over compatible protocols (such as HTTP/2). Do not mistake duplex streaming for a replayable payload just because of a flag. Check your OkHttp version and design one-shot/duplex behavior together.

### 12.3. ResponseBody must also be closed

```java
Call call = okHttpClient.newCall(request);

try (Response response = call.execute()) {
    if (!response.isSuccessful()) {
        throw new IOException(
            "HTTP " + response.code()
        );
    }
    // Consume response body before exiting scope,
    // or close() to avoid keeping the connection leased.
}
```

When retrying at the application level, **each attempt must create a new `Call`** because a `Call` can only be executed once. You may reuse the same immutable `Request` containing a genuinely replayable body per policy, but never execute a `Call` a second time. Close the response before backoff/the next attempt to avoid pool starvation.

## 13. Spring RestClient and RestTemplate: Resources also have lifecycles

Spring uses `HttpMessageConverter` and `ClientHttpRequestFactory` to write request bodies. For JSON DTOs, the converter can re-serialize the object if it remains stable. For uploads from `Resource`, source differences are critical:

| Resource/input | Characteristics | Caution when retrying |
|---|---|---|
| `ByteArrayResource` | Data in memory; `getInputStream()` can create a new stream | Size, memory, immutability of `byte[]` |
| `FileSystemResource` | Opens file from filesystem | File must exist and remain unchanged; close handles properly |
| `InputStreamResource` | Wraps an already-open `InputStream`; typically single-use | Do not assume re-openable |
| Standard DTO | Encoded by converter | Fields/mappers and operation context must remain stable |
| Streaming body callback | Writes directly to output stream | If callback reads an already-used stream, not replayable |

### 13.1. RestClient with body from byte[] snapshot

```java
byte[] bodySnapshot = Files.readAllBytes(snapshotFile);

ResponseEntity<Void> result = restClient.post()
    .uri("/api/uploads")
    .contentType(MediaType.APPLICATION_OCTET_STREAM)
    .header("Idempotency-Key", operationId)
    .body(bodySnapshot)
    .retrieve()
    .toBodilessEntity();
```

This example illustrates a small body fitting within RAM limits. For large files, `Files.readAllBytes` can exhaust heap; use `FileSystemResource` and a suitable transport when the contract expects streaming. Do not automatically retry POST without an idempotency agreement.

### 13.2. InputStreamResource is a trap when a request is sent a second time

```java
InputStream input = Files.newInputStream(snapshotFile);
InputStreamResource resource = new InputStreamResource(input);

// Do not reuse this resource across multiple sends:
// source is an already-open stream with stateful read position.
```

Some converters have special behavior with `InputStreamResource` because `contentLength()` may consume the stream. Spring provides `FileSystemResource` or `ByteArrayResource` when a source capable of creating fresh streams is required. Still, the **actual HTTP backend and encoder** must be tested: a Resource being reopenable does not prove a request callback built from a one-shot stream is repeatable.

### 13.3. Retries belong in the adapter, not scattered across call sites

If you want to retry a PUT with a stable JSON body, create the snapshot once before the retry scope and rebuild the request on each attempt. Never generate `Instant.now()` or share a mutable body inside the loop.

`RestClient` does not apply a global automatic retry policy to all calls by default; if using Spring Retry/Resilience4j, define clear boundaries and avoid two layers retrying together.

## 14. Spring WebClient: re-subscribing does not guarantee the source is repeatable

`WebClient` returns `Mono`/`Flux`, and Reactor's `retryWhen` performs **resubscription** to the upstream publisher on qualifying errors. However, being able to re-subscribe to the HTTP publisher does not mean every **inner body publisher** re-emits its data.

### 14.1. Stable DTO and bounded retry

```java
CreateOrderDto command = new CreateOrderDto(
    "order-42", 2
);

Mono<OrderDto> result = Mono.defer(() ->
    webClient.post()
        .uri("/api/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .header("Idempotency-Key", operationId)
        .bodyValue(command)
        .retrieve()
        .bodyToMono(OrderDto.class)
).retryWhen(
    Retry.backoff(2, Duration.ofMillis(200))
        .filter(error ->
            error instanceof WebClientResponseException ex
                && ex.getStatusCode().value() == 503
        )
).timeout(Duration.ofSeconds(4));
```

`CreateOrderDto` and `OrderDto` are hypothetical DTOs. **Only use this POST retry style if the server recognizes `operationId`/idempotency key and guarantees deduplication.** For a request unable to guarantee idempotency, this pattern is **unsafe** even though `command` can be serialized multiple times.

`Mono.defer(...)` creates a **new HTTP request spec upon resubscription**, yet only solves **pipeline creation**; if the request body itself pulls from an already-consumed stream, `defer` cannot rescue that source.

### 14.2. Passing an already-consumed stream into a Flux is wrong

```java
InputStream source = Files.newInputStream(snapshot);

// Pseudocode: shared InputStream source already holds a read position.
// Even if Flux is subscribed multiple times, source does not rewind.
Flux<DataBuffer> broken = someAdapterUsing(source);
```

`someAdapterUsing` is an illustrative function, not a Spring API. A **hot** publisher, `Sinks.Many`, legacy `UnicastProcessor`, or data pulled from a live queue may also fail to replay past events when a second subscriber arrives.

### 14.3. Using DataBufferUtils.read(Path) from a snapshot file

```java
Path snapshotFile =
    Path.of("/data/outbox/order-42.bin");

Mono<Void> upload = Mono.defer(() -> {
    Flux<DataBuffer> bytes = DataBufferUtils.read(
        snapshotFile,
        new DefaultDataBufferFactory(),
        16 * 1024
    );

    return webClient.put()
        .uri("/api/imports/{id}", importId)
        .contentType(MediaType.APPLICATION_OCTET_STREAM)
        .body(BodyInserters.fromDataBuffers(bytes))
        .retrieve()
        .bodyToMono(Void.class);
});
```

`DataBufferUtils.read(Path,...)` provides a publisher that reads from a file and opens/closes resources according to subscription lifecycle. Each subscription to the pipeline from `Mono.defer` recreates the file source instead of sharing a pre-opened `InputStream`. Ensure the snapshot file stays unchanged and undeleted until all attempts conclude.

**Retries are not yet attached to the snippet above** because separate business policy, idempotency, and deadline are required. When adding them, place `retryWhen` outside `Mono.defer` with appropriate limits and error filters.

### 14.4. DataBuffer, pooled memory, and cancellation

`DataBuffer` can be backed by Netty pooled/reference-counted buffers. Do not cache a `DataBuffer` already released downstream to replay on the next attempt. When constructing publishers from `DataBuffer` manually, determine who retains/releases buffers and handle error/cancel/discard paths.

Avoid:

- `Flux.just(dataBuffer)` followed by retrying with the same object after release.
- Collecting DataBuffers into an unbounded collection to "self-buffer."
- Omitting cancellation cleanup of file channels or streams.
- `doOnNext` reading or advancing buffer positions before the HTTP writer consumes them.

If you need to replay a small payload, cache **immutable bytes** and create fresh DataBuffers from bytes on each subscription per policy. For large files, re-read the snapshot file.

### 14.5. Cold, hot, cache, and replay operators

`Flux.defer(...)` creates a fresh pipeline; `Flux.cache()` or `replay()` retains emitted items for new subscribers, but carries memory costs and retention rules. Never use unbounded `cache()` for large uploads or live feeds.

A publisher can be **cold** yet still non-repeatable if its closure captures the same one-shot stream. The real requirement is that **each subscription gets a fresh source or a replayable snapshot**, not just the operator name.

## 15. Spring Cloud OpenFeign and Request bodies

Spring Cloud OpenFeign typically uses `SpringEncoder` and `HttpMessageConverter`s to convert request DTOs into bytes. For small JSON DTOs, encoding can work well for replay when the object and configuration remain stable. However:

- `@RequestBody InputStream` or custom streaming encoders may be one-shot.
- Multipart with `MultipartFile`, `Resource`, or custom streaming parts requires testing reopenability.
- Feign core, transport, and `Retryer` determine retry behavior; do not infer behavior from annotations alone.
- Spring Cloud OpenFeign uses `Retryer.NEVER_RETRY` as its documented default configuration, **unlike pure Feign Core's default**; also check external Spring Retry/Resilience4j retries.

Interface example:

```java
@FeignClient(
    name = "documentApi",
    url = "${clients.document.base-url}"
)
interface DocumentClient {
    @PostMapping(
        value = "/api/documents",
        consumes = MediaType.APPLICATION_JSON_VALUE
    )
    DocumentResult create(
        @RequestHeader("Idempotency-Key") String operationId,
        @RequestBody DocumentCommand command
    );
}
```

`DocumentResult` and `DocumentCommand` are application-defined. Keep `operationId` and `command` stable if the policy truly retries POST. Do not place a configuration class overriding `Retryer` globally assuming only this client is affected; Spring Cloud OpenFeign has per-client contexts/properties that must be verified.

## 16. Idempotency key: solving business safety

An API may accept the header:

```http
POST /api/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: op-42

{"productId":"p-7","quantity":2}
```

The second call with the same key must obey the **server-published rules**, such as returning the same result for requests with equivalent payloads and rejecting requests with the same key but different payloads. **HTTP RFCs do not automatically guarantee every server supports this header**; the application must read the contract and test it.

### 16.1. When should the key be generated?

Generate **once before the logical operation** and retain it across all attempts:

```java
String operationId = UUID.randomUUID().toString();
byte[] bodySnapshot = serializeOnce(command);

// Retry each attempt with the same operationId and bodySnapshot.
```

`serializeOnce` is a hypothetical helper, not a Spring/Jackson API. The key must have uniqueness appropriate to the business scope, tied to user/tenant and server retention. Never put secrets inside the key.

### 16.2. Deduplication must happen on the server

A robust server-side design can:

1. Persist the key + hash/canonical representation of the request inside an appropriate transaction.
2. Assign `PROCESSING`/`SUCCEEDED`/`FAILED` state per policy.
3. Ensure two concurrent requests with the same key do not both create records.
4. Return a consistent outcome or an in-progress code.
5. Define TTL and behavior when the key expires.
6. Reject a key reused with a different payload.

If the client merely preserves the header while the server does not deduplicate, retries can still create duplicates. On an unknown-outcome timeout, prefer an API **querying by operation ID** or reconciliation.

### 16.3. An idempotent HTTP method does not mean every real integration is harmless

Under HTTP semantics, GET/HEAD/OPTIONS/TRACE are intended safe methods, PUT and DELETE have idempotent semantics, and POST/PATCH are not idempotent by default. However:

- GET might be misimplemented with side effects, or the endpoint might return data that changes between attempts.
- PUT re-writing the same representation might trigger audit events, notifications, or version increments if the server does not implement idempotency per contract.
- Repeated DELETE might return statuses other than 204/404, yet the desired effect "resource is gone" may already be achieved.
- POST/PATCH can be safe to retry **if** the API provides an idempotency contract.

You must distinguish **idempotent effect** from "attempt 1 and attempt 2 status/body are completely identical."

## 17. Choosing retries by outcome and body-sending state

| Attempt outcome | Should retry? | Body condition | Business condition |
|---|---|---|---|
| Pool-acquire timeout before sending | Possibly | Body not necessarily used; still must build a valid new request | Deadline and admission remain |
| DNS failure/connect refused | Possibly per policy | Body not sent in many cases, though do not assume every exception is alike | Check host/config, do not retry infinitely |
| TCP reset during upload | Not automatically | Must recreate full body | Side effect uncertain, especially POST |
| Timeout waiting for response headers | Only when safe | Full body may have been sent | Must have idempotency/dedup or suitable method |
| Response body truncated after 200 | Depends on operation | If resending request, request body must be replayable | GET can re-download/Range; POST may have committed |
| 400 / 422 validation | Usually no | Cannot rescue bad payload | Must fix request |
| 401 challenge | Possibly after valid refresh | Body must be resendable if already sent | Cap refresh/retries; protect token |
| 403 | Usually no | Irrelevant | Needs new permissions/policy |
| 409 / 412 | Do not retry as-is | May have body, but state precondition is wrong | Resolve conflict/ETag |
| 429 | Possibly | Replayable | `Retry-After`, quota, deadline |
| 503 | Possibly | Replayable | Backoff, capacity, and idempotency |
| 500 | Not always advisable | Replayable | May be a permanent bug; requires contract |
| 307/308 redirect | Possibly per policy | Body replayable | Permitted new URI, safe auth |

**Never** equate "network exception" with "zero bytes sent" without clear telemetry. For side-effecting operations, when you cannot tell whether upstream committed, querying status is better than retrying blindly.

## 18. Retry budget, backoff, and Retry-After

Even when a request is repeatable and idempotent, retrying too much can cause retry storms and saturate connection pools.

Suppose total business deadline is 5 seconds:

- Attempt 1: pool wait 500 ms + send 300 ms + response wait 1.5 s.
- Backoff: 400 ms.
- Remaining budget is roughly 2.3 s.
- If attempt 2 is expected to need 3 s, it makes no sense to grant a full 3 s timeout and breach the SLO.

### 18.1. Exponential backoff with jitter

An example sequence: 200 ms, 400 ms, 800 ms, adding jitter so clients do not retry in phase. Cap delays, attempt counts, and total deadline. Immediate retries on 503 are not recommended.

### 18.2. Retry-After does not replace the business deadline

The `Retry-After` header can use delta-seconds or HTTP-date. On 429/503, if the server asks to wait longer than the remaining deadline, **stop/defer the workflow** instead of holding threads/connections indefinitely.

When the server returns HTTP-date, pay attention to clocks between client and server, the Date header, and calculating wait duration; never parse the raw string as milliseconds.

### 18.3. Do not multiply retries across layers

If the HTTP transport has 1 hidden retry, application retries up to 3 times, and the gateway also retries, attempts hitting upstream can be far higher than each layer's individual setting. Design **one primary retry policy**, or at least a shared retry budget.

Track `logical_operations` and `http_attempts` separately to spot amplification.

## 19. When a body is not replayable, what are the options?

| Option | When appropriate | Cost/risk |
|---|---|---|
| **Do not retry** | Live streams, side-effecting commands without dedup | May have to fail/await reconciliation |
| **Small snapshot in RAM** | DTO/JSON/`byte[]` under limit | Heap, concurrency |
| **Temporary file spool** | Large uploads needing replay with sufficient disk | I/O, quotas, encryption, cleanup |
| **Originate from replayable source** | Versioned file/object store, replayable queue | Must pin version/offset |
| **Chunked/resumable upload protocol** | Very large files, unstable networks | Complex session/offset/checksum API |
| **Outbox/work queue** | Async commands needing reconcilable delivery | Effectively-once effect needs server dedup |
| **GET status then decide** | POST with operation ID, server supports lookup | Adds API and transaction states |

**There is no universal way to turn an already-consumed live InputStream into a fresh stream.** To replay, you need a durable source or a mechanism saving the data before it disappears.

### 19.1. Safe spooling strategy

Procedure:

1. Check expected size and disk quota.
2. Create temp file with minimal access permissions.
3. Stream data to temp file recording `size`/checksum; reject if exceeding limit.
4. Flush/close file, marking snapshot valid only after successful EOF.
5. Create each HTTP attempt from the immutable snapshot.
6. Apply idempotency/deadlines.
7. Once no attempts need the file, delete in `finally`/lifecycle cleanup; run a cleanup job for orphan files after crashes.

An incomplete temp file must **never** be used as a retry body: attempts could see varying lengths and send incomplete data.

## 20. Testing "replayability" with real bytes

Writing unit tests that only assert `retryWhen` ran twice **is insufficient**. You must check at a stub server that every attempt actually received a valid body.

### 20.1. Essential test matrix

| Test | Input/simulation | Assertion |
|---|---|---|
| Byte array two attempts | 503 then 201 | Body bytes identical both times |
| File snapshot | Two attempts, unchanged file | Size/hash identical |
| File modified mid-attempts | Tampered snapshot | Detects invariant violation and stops |
| One-shot InputStream | Consumed once | Attempt 2 not sent or fails cleanly; no false success |
| JDK fresh Supplier | Server forces resend per policy | Supplier creates a new stream on every invocation |
| Supplier returns old stream | Failing fixture | Test catches empty/truncated payload |
| Multipart upload | JSON part + file part | All parts, checksum, valid boundary |
| WebClient cold publisher | Retry 503 | Body publisher re-emits completely |
| WebClient hot/unicast source | Retry | Fails cleanly; does not assume resubscription replays |
| OkHttp RequestBody isOneShot | Simulate follow-up/network | Does not re-execute one-shot body per policy |
| Apache InputStreamEntity | isRepeatable false | Does not force automatic replay |
| 401/407 challenge | Auth handshake | No credential leak, proper body policy |
| 307/308 redirect | Redirect to permitted host | Method/body per contract; host allowlist |
| 429 Retry-After | Header with seconds/date | Backoff and deadline accurate |
| Timeout after POST commit | Server saves order then drops response | Retry same key creates no duplicate |
| GET 503 | Retry at most N | Attempts ≤ budget |
| 400/422 | Invalid request | Only one attempt |
| Unclosed response body | Retry from 503 | Does not exhaust pool |
| Cancel mid-upload | Cancel/cut socket | Stream/file handles closed |
| Multi-pod test | N concurrent requests | Server dedup preserves single effect |

### 20.2. Sample HTTP stub test: 503 then 201

With MockWebServer 4.x, you can enqueue sequential responses:

```java
MockWebServer server = new MockWebServer();
server.start();

try {
    server.enqueue(
        new MockResponse().setResponseCode(503)
    );
    server.enqueue(
        new MockResponse().setResponseCode(201)
    );

    // Invoke adapter with application-defined retry policy here.
    // Adapter should target server.url("/orders") and send the same snapshot.
    invokeUploadWithRetry(server.url("/orders").toString());

    RecordedRequest first = server.takeRequest(
        3, TimeUnit.SECONDS
    );
    RecordedRequest second = server.takeRequest(
        3, TimeUnit.SECONDS
    );

    assertNotNull(first);
    assertNotNull(second);
    assertEquals(
        first.getBody().readByteString(),
        second.getBody().readByteString()
    );
} finally {
    server.shutdown();
}
```

`invokeUploadWithRetry` is an **application-defined** test helper, not a MockWebServer method. Imports/JUnit fixtures are omitted in the sample. To test idempotency, also assert HTTP method, `Idempotency-Key`, Content-Type, and result code. For multipart with regenerated boundaries, avoid asserting raw whole-body byte equality if the contract only requires identical part contents; parse and compare each part. If byte-based request signatures are used, verify the corresponding signature.

### 20.3. Testing network reset after the server read the body

To prove retries do not create duplicate side effects:

1. Stub server receives the entire body and writes the key into simulated state.
2. Server intentionally cuts the connection **before responding** or returns an incomplete response.
3. Client records an uncertain state and decides to retry/reconcile per policy.
4. On retry, server sees the same `Idempotency-Key` and payload, returning the same operation outcome.
5. Assert **business creations** equals 1, even though HTTP attempt count may be 2.
6. Assert the body source is freshly opened per attempt and streams close upon completion.

This test differs completely from merely stubbing 503 before reading the body: that does not test the dangerous "server committed but response lost" region.

### 20.4. Testing cancellation and resources

- Instrument `openStreamCount` and `closeStreamCount` with a test wrapper; assert zero leaks after cancel/error.
- For file snapshots, verify the file exists across all attempts and is deleted once the operation ends.
- Feed a slow body stream gated by a latch and cancel before EOF; verify the application does not treat the outcome as success.
- With Spring WebClient/Netty pooled buffers, enable leak detection in integration tests and monitor memory usage.
- Verify body bytes/hashes **on the server**, not just at the encoder before network transmission.

## 21. Three production failure scenarios

### 21.1. A single 503 drops the uploaded file

**Symptom:** first file POST fails with 503; immediate retry returns 201, yet the server stores a 0-byte file.

**Likely cause:** code reused a `FileInputStream` or `InputStreamResource` already at EOF. The retry re-invoked the method without reopening the data.

**Fix:** create a snapshot and open a new stream on each attempt; verify byte count + checksum upstream; if the endpoint does not support safe retries, stop/reconcile instead of resending.

### 21.2. JSON PUT retries but signature is invalid

**Symptom:** DTO keeps identical business fields, yet attempt 2 gets 401/403 because the signature mismatches the body.

**Likely cause:** encoder generates a changing timestamp field, different JSON field order, different gzip/nonce, or the signature was computed over old bytes.

**Fix:** clarify the signing contract. Snapshot payload bytes or re-sign the exact bytes actually transmitted on each attempt; avoid altering operation semantics. Verify UTF-8 encoding and content headers.

### 21.3. Payment POST creates two transactions

**Symptom:** client times out waiting for response, body retry succeeds, yet payment provider records two transactions.

**Cause:** request body was repeatable, but the server did not enforce idempotency; the first call may have committed.

**Fix:** use an idempotency key per provider contract, an immutable payment operation ID, status-lookup APIs, and reconciliation; never retry timeouts just because of `IOException` or `503`. If the provider lacks deduplication, transition state to an "UNKNOWN / NEEDS_RECONCILIATION" workflow.

## 22. Observability and security

### 22.1. Recommended metrics

| Metric | Meaning |
|---|---|
| `logical_operation_count` | Number of business requests, not HTTP attempts |
| `http_attempt_count` | Total actual HTTP requests sent |
| `retry_count` and `retry_reason` | Retry amplification and causes |
| `body_source_type` | JSON, byte[], immutable file, InputStream, multipart, reactive |
| `body_replayable_policy` | Flag/evaluation of source per contract |
| `body_bytes_per_attempt` | Detects when attempt 2 has a different size from attempt 1 |
| `body_open_count` / `body_close_count` | Detects stream leaks in tests/telemetry |
| `idempotency_conflict_count` | Same key with different payload or server conflict |
| `deadline_exceeded_count` | Overall budget exhausted |
| `pool_acquire_timeout` | Resource bottleneck before sending |
| `downstream_status` and `network_error_category` | Distinguishes real 503s from sockets/resets |

Never put `Idempotency-Key`, full URLs, tokens, or raw bodies in metric labels. An operation ID may be logged for tracing in protected environments, while restricting PII and secret headers.

### 22.2. Security when spooling bodies

- Temp files must reside in a dedicated directory protected against path traversal with minimal permissions.
- Bound file sizes, concurrency, and total disk usage.
- Do not write plaintext secrets to disk when data policies require encryption.
- Implement crash and shutdown cleanup mechanisms.
- Never auto-follow redirects to replay sensitive bodies to unknown hosts.
- HMAC/digests must cover the exact bytes and use a contract-approved algorithm.
- Do not treat `Content-Length` as proof of a trustworthy payload: verify hashes/formats as required.

## 23. Project workflow for retry and replay decisions

An operational checklist in execution order:

1. **Identify endpoint:** GET/PUT/DELETE/POST/PATCH, side effects, and idempotency contract.
2. **Identify body source:** bytes, JSON DTO, file, InputStream, multipart, or reactive publisher.
3. **Lock representation:** snapshot content, charset, Content-Type, filename/parts, operation ID, digest if any.
4. **Assign ownership:** who opens/closes streams, who deletes temp files, who stops writing on cancel.
5. **Audit libraries:** auto-retries, redirects, auth challenges, request body one-shot flags, and actual backend.
6. **Classify errors:** pre-send transport errors, retryable statuses, non-retryable decode/validation errors.
7. **Define budget:** max attempts, backoff/jitter, Retry-After, remaining deadline.
8. **Set concurrency limits:** prevent retries from exceeding upstream quotas or saturating pools.
9. **Create fresh request per attempt:** stable body, operation key; never share mutable streams/request specs unsafely.
10. **Close response before retry:** release sockets/bodies, preserve telemetry.
11. **Test for real:** server receives full bytes/hash on every attempt, side effects remain accurate.
12. **Observe post-deploy:** HTTP attempt amplification, idempotency conflicts, and throughput/latency.

**Stop rule:** if any of *retryable failure*, *replayable body*, or *safe semantics* fails to hold, do not retry automatically. Route the outcome to a stateful error/reconciliation workflow.

## 24. Common misconceptions

1. **"An InputStream can be re-read simply by calling read() again."** No: the cursor has advanced to EOF.
2. **"mark/reset always makes a stream repeatable."** No: some streams lack support, and read limits or closing invalidate it.
3. **"Any Supplier<InputStream> is enough, even if it returns the same stream."** No: it must create a genuinely new instance.
4. **"Having Content-Length makes the body replayable."** No: length grants no rewind capability.
5. **"Chunked encoding enables automatic retries."** No: chunking is merely framing.
6. **"FileEntity being repeatable means the file won't change."** No: you need an immutable snapshot.
7. **"ByteArrayEntity is repeatable, so POST is safe."** No: idempotency is an independent gate.
8. **"retryWhen resubscribes, so every Flux body replays."** No: hot/one-shot sources do not re-emit old data.
9. **"Flux.cache() solves all large uploads."** No: memory/retention can become unbounded.
10. **"InputStreamResource is suitable for multiple retries."** No: it is usually single-use.
11. **"Feign Core Retryer and Spring Cloud OpenFeign behave identically."** Not necessarily; verify defaults and config.
12. **"OkHttp ConnectionPool and Dispatcher automatically make bodies repeatable."** No: network/pools are separate from request-body sources.
13. **"OkHttp Call can execute() a second time."** No: create a new Call for every attempt.
14. **"Retry immediately upon seeing 503."** No: check Retry-After, budget, and side effects.
15. **"Response timeout proves the server hasn't processed the request."** No: the server may have committed.
16. **"Idempotency-Key is a standard automatically understood by every API."** No: requires a contract and server dedup.
17. **"307/308 redirects only change the URL, unrelated to the body."** Wrong: method/body must be resent.
18. **"100-continue guarantees the request body was never sent on any error."** No: depends on transport/timeouts.
19. **"Stable multipart files mean byte-for-byte signatures stay identical."** Not certain: boundaries and transformations can vary.
20. **"One network retry creates only one server-side retry."** Not if transports/gateways also retry.
21. **"Closing a 200 response means the upload body was closed properly too."** No: request and response resource owners are two separate checks.
22. **"A passing mock converter test proves attempt 2's payload is right."** No: inspect bytes at a real HTTP stub.

## 25. Pre-production deployment checklist

- [ ] Separate **retryable failure**, **replayable body**, and **safe side effect**.
- [ ] Identify route, HTTP method, and idempotency contract per endpoint.
- [ ] Fix operation ID/idempotency key before the first attempt.
- [ ] DTO, JSON, filename, multipart parts, and checksum stay stable across attempts.
- [ ] Never reuse an already-consumed `InputStream` or one-shot resource.
- [ ] JDK `ofInputStream` supplier opens a new stream on every invocation.
- [ ] For files, maintain immutable snapshots and check size/hash as needed.
- [ ] For Apache, distinguish `InputStreamEntity.isRepeatable()==false` from `FileEntity==true`.
- [ ] For OkHttp, declare one-shot accurately, create a new `Call` per attempt, and close responses.
- [ ] For WebClient, retry only when the body publisher genuinely supports re-subscription; never reuse pooled DataBuffers.
- [ ] For RestClient, do not assume `InputStreamResource` can reopen.
- [ ] For OpenFeign, verify Encoder/Retryer/backend and actual attempt counts.
- [ ] Test 307/308 redirects and 401/407 challenges if they can resend bodies.
- [ ] Never forward Authorization or sensitive bodies to unknown redirect hosts.
- [ ] Cap RAM bytes, disk spooling, and concurrent uploads.
- [ ] Clean up input streams, HTTP responses, and snapshot files on cancellation.
- [ ] Retry classified statuses/errors only; never loop 400/422 endlessly.
- [ ] Enforce bounded attempts, exponential backoff + jitter, Retry-After, and total deadline.
- [ ] POST/PATCH retries must have API deduplication/idempotency or a reconciliation workflow.
- [ ] Track logical operations vs. actual HTTP attempts.
- [ ] Test lost response after server commit and assert only one side effect.
- [ ] Test payload bytes/hashes across at least two attempts on a real stub server.
- [ ] Test mid-upload cancellation, file mutation, partial writes, and stream leaks.
- [ ] Never log raw payloads, tokens, or put idempotency keys in metric labels.

## 26. Self-test exercises

1. A request has an already-opened `ByteArrayInputStream` body. Sending fails after 100 bytes. Why is retrying with the same instance wrong?
2. A `Supplier<InputStream>` returns the same `FileInputStream`. Does it satisfy `BodyPublishers.ofInputStream`? Why?
3. How does Apache `HttpEntity.isRepeatable()` differ between `InputStreamEntity` and `FileEntity`? What can still break file replay?
4. In OkHttp, when is `RequestBody.isOneShot()` used, and why must you never set it to false to "force retries"?
5. Can OkHttp's `Call.execute()` be run again on the exact same `Call`?
6. A GET `bodyToFlux` receives a hot stream from a queue: why can `retryWhen` miss data?
7. Can `Mono.defer` turn a shared InputStream into a repeatable source?
8. Why can't an already-released `DataBuffer` be replayed on another attempt?
9. An idempotent PUT whose payload embeds `Instant.now()` on each attempt faces what risk?
10. A POST has an identical byte-for-byte body but no idempotency key. Is it safe after a response-wait timeout?
11. How do `307` and `308` affect request methods/bodies?
12. When a server returns 401 after reading part of a request, what conditions might an auth challenge need to resend?
13. Why does `Expect: 100-continue` only reduce the risk of sending unnecessary bodies rather than guaranteeing replay?
14. For multipart, why might comparing whole byte arrays across two attempts be unsuitable if boundaries are regenerated?
15. When should uploads be spooled to a temporary file, and what do cleanup/quota mechanisms need?
16. How do you verify the server created only one order even when the client sent two HTTP attempts?
17. In your view, how should a 429 with `Retry-After: 30` and 4 seconds left on the deadline be handled?
18. If a transport silently retries once and the service allows max 3 attempts, what metrics must you measure to spot amplification?
19. Propose a test using a real HTTP server to distinguish "server hasn't read body" from "server committed but response lost."
20. Design a 500 MB upload adapter with file snapshots, checksums, storage quotas, idempotency keys, and budgeted retries.

## 27. References

- **Java SE 17 — HttpRequest.BodyPublishers:** `ofByteArray`, `ofFile`, `ofInputStream(Supplier)`, `fromPublisher`, and the purpose of suppliers when resending is needed. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html
- **Java SE 17 — HttpRequest.Builder:** method/body configuration, timeouts, `expectContinue`. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html
- **Apache HttpComponents Core — HttpEntity:** `isRepeatable()`, `getContent()`, `writeTo()`, resource lifecycle. https://hc.apache.org/httpcomponents-core-5.4.x/current/httpcore5/apidocs/org/apache/hc/core5/http/HttpEntity.html
- **Apache HttpComponents — InputStreamEntity:** `isRepeatable() == false` flag. https://hc.apache.org/httpcomponents-core-5.4.x/current/httpcore5/apidocs/org/apache/hc/core5/http/io/entity/InputStreamEntity.html
- **Apache HttpComponents — FileEntity:** `isRepeatable() == true` flag and opening files. https://hc.apache.org/httpcomponents-core-5.4.x/current/httpcore5/apidocs/org/apache/hc/core5/http/io/entity/FileEntity.html
- **Apache HttpClient 5 — Getting Started:** classic request/entity lifecycle and warnings on thread-safety/re-execution. https://hc.apache.org/httpcomponents-client-5.7.x/getting-started.html
- **OkHttp — RequestBody:** `isOneShot()`, `isDuplex()`, and `writeTo()` by version. https://square.github.io/okhttp/
- **OkHttp — Calls:** one-shot Call, cancellation, and closing response bodies. https://square.github.io/okhttp/features/calls/
- **Spring Framework — WebClient Request Body:** `bodyValue`, `BodyInserters`, form/multipart, and streams. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-body.html
- **Spring Framework — DataBufferUtils:** reading files as `Flux<DataBuffer>`, releasing, and resource lifecycle. https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/core/io/buffer/DataBufferUtils.html
- **Spring Framework — REST Clients:** RestClient/RestTemplate, request factories, and message conversion. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Cloud OpenFeign — Reference:** SpringEncoder, Retryer config, transport, and client-specific settings. https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html
- **Project Reactor — Retry & Publisher Semantics:** `retryWhen`, `defer`, cold/hot publishers, and cancellation. https://projectreactor.io/docs/core/release/reference/
- **RFC 9110 — HTTP Semantics:** idempotent methods, redirects, 100 Continue, 429/503, and `Retry-After`. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9112 — HTTP/1.1:** Content-Length, transfer encoding, request framing. https://www.rfc-editor.org/rfc/rfc9112

**Conclusion:** A request can be retried safely only when **the failure merits retrying**, **the request body can be recreated completely**, **the business operation permits repeated execution**, and **time budget remains**. `InputStream`, one-shot data sources, hot publishers, and streaming parts **do not automatically become repeatable** by adding a `retry` loop. Deliberately snapshot or reopen sources, keep operation/idempotency keys stable, clean up resources properly, and test both payload bytes and real side effects against an HTTP server.
