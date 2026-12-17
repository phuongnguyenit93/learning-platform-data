# Streaming File Downloads Instead of Holding the Entire Content in Memory

## 1. Why Should an HTTP Client Download Files via Streaming?

In the **Files and streaming** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, we design reliable HTTP clients: URIs, headers, methods, responses, authentication, timeouts, retries, and connection management. A common operational risk is **reading the entire HTTP response into a `byte[]` or `String` before saving it to disk**.

A concise but error-prone way to write this:

~~~java
HttpResponse<byte[]> response = client.send(
        request, HttpResponse.BodyHandlers.ofByteArray());

Files.write(finalFile, response.body());
~~~

If a file is 300 MiB, a single response can already require a 300 MiB byte array on the heap. When there are many concurrent requests, total memory, GC overhead, and the risk of `OutOfMemoryError` rise rapidly. Even though the response is written to disk afterward, the body has already been held in full in RAM.

**Streaming download** means processing bytes as they arrive, transferring them sequentially from the network stream through a bounded buffer to a file output stream. For example:

~~~text
Remote file (2 GiB)
       |
       v
HTTP response / InputStream
       |
       v
byte[64 KiB]  --> SHA-256 / byte counter
       |
       v
File OutputStream (temporary file)
       |
       v
Integrity checks --> Atomic publish
~~~

There is no need to wait for the entire 2 GiB to enter memory. The key point is not merely calling an API with the word “stream” in its name, but **not accumulating all chunks, enforcing byte/time budgets, owning resources, and publishing the file only after success**.

### 1.1. Learning Outcomes

After this lesson, you can:

1. Compare `ofByteArray`, `ofString`, `ofInputStream`, `ofFile`, and reactive `Flux<DataBuffer>`.
2. Copy data using a fixed buffer, a byte cap, and single-pass SHA-256 computation.
3. Download files using JDK HttpClient, Spring RestClient, and WebClient.
4. Manage HTTP outcomes, Content-Length/Encoding, timeouts, redirects, and failures.
5. Write to a temporary file and commit safely; clean up files on error or cancellation.
6. Apply streaming backpressure, release pooled buffers, and manage resource ownership.
7. Verify checksums, metadata, and file paths, and avoid processing malicious files.
8. Handle retry/resume using Range/If-Range according to the contract.
9. Write unit/integration tests for long responses, mid-stream disconnects, and cancellation.

The examples use Java 17+, Spring Framework 6.1+, and Spring Boot 3.x. When referencing lifecycle APIs specific to Java 21, the lesson will point them out explicitly.

## 2. Comparing Response Body Handling Strategies

| Strategy | Application memory | Benefits | Things to watch out for |
| --- | --- | --- | --- |
| `BodyHandlers.ofByteArray()` | Proportional to full body; may incur copies | Convenient for small data | Do not use for large/arbitrary files |
| `BodyHandlers.ofString()` | Bytes and decoded text | Suitable for small text | Do not use for binary downloads |
| `BodyHandlers.ofInputStream()` | Proportional to chunks and implementation buffers | Read headers first, copy in blocks | Close stream; time/byte cap |
| `BodyHandlers.ofFile(path)` | Writes directly to path | Easy to download file to disk | May write error body; handle commit/checksum separately |
| Spring `RestClient.exchange()` | Proportional to buffer when reading InputStream | Control response status/body | Default status handlers do not run |
| WebClient `bodyToFlux(DataBuffer.class)` | Proportional to demand, buffers, and prefetch | Reactive streaming | Pooled buffers must be released properly |
| WebClient `bodyToMono(byte[].class)` | Proportional to full body | Small, capped data | Not suitable for large file downloads |

### 2.1. Capacity Math

Suppose 25 users concurrently download a 240 MiB file:

\[
25 \times 240\ \mathrm{MiB}=6000\ \mathrm{MiB}
\]

That is only the raw body portion if held completely in memory, excluding HTTP buffers, DTO copies, JVM/GC, and other applications.

If each download copies using a 64 KiB buffer:

\[
25 \times 64\ \mathrm{KiB}=1600\ \mathrm{KiB}\approx1.56\ \mathrm{MiB}
\]

The second figure counts only **buffers in the copy code**, not the total resident memory of the entire process. Transport, TLS, OS page cache, response buffers, queues, and reactive prefetch still consume memory.

### 2.2. Streaming Does Not Automatically Solve All Resource Limits

- A stream can run indefinitely if the server keeps sending data.
- 10,000 concurrent streams still consume sockets, file descriptors, and disk space.
- Calling `collectList()` or `join()` afterward can still aggregate all chunks back together.
- If the consumer reads slowly, the transport must have flow control/backpressure or bounded buffers.
- If the caller cancels and the code does not clean up, temp files and connections may be held open.

Combine streaming with **a byte cap, total deadline, concurrency quota, and clear ownership**.

## 3. Download Pipeline and Success Decision Points

~~~mermaid
flowchart TD
    A["Caller requests file ID download"] --> B["Build URI from allowed upstream"]
    B --> C["HTTP headers received"]
    C --> D{"Status / Content metadata valid?"}
    D -- "No" --> E["Reject, close response"]
    D -- "Yes" --> F["Create .part file in safe directory"]
    F --> G["Read chunk --> Check byte budget"]
    G --> H{"Over limit / error / cancel?"}
    H -- "Yes" --> I["Stop, close, delete .part"]
    H -- "No" --> J["Write chunk + update SHA-256 + count"]
    J --> K{"EOF?"}
    K -- "Not yet" --> G
    K -- "Yes" --> L["Close streams + validate length/digest"]
    L --> M{"Valid?"}
    M -- "No" --> I
    M -- "Yes" --> N["Atomic move to official file"]
    N --> O["Return success metadata"]
~~~

| Stage | What is guaranteed? |
| --- | --- |
| Response headers received | Status/headers are present; body may not be complete yet |
| EOF read | Body ended according to stream; does not yet prove the right file |
| Integrity check | Bytes, hash, and format meet the contract |
| Publish succeeded | Final file is ready for downstream |
| Durable storage | If crash-loss durability is required, fsync/storage guarantees are still needed |

A common bug is recording “download success” as soon as HTTP 200 arrives, and then losing the connection mid-transfer. Success must only be emitted after **both the body and file commit** meet requirements.

## 4. HTTP Status and Headers Before Writing the File

### 4.1. Important Statuses

| Status | Meaning | Action |
| --- | --- | --- |
| 200 OK | Full representation | Accept for full download |
| 206 Partial Content | Range response | Use only if Range/Content-Range are checked |
| 301/302/307/308 | Redirect | Origin/hop policy, do not leak credentials |
| 304 Not Modified | Cache validator; not a new file body | Use still-valid cached file |
| 401/403 | Authentication or authorization error | Do not save error response as a file |
| 404/410 | File does not exist / deleted | Return business error |
| 416 | Range not satisfiable | Reconcile partial length/ETag |
| 429 | Rate limit | Retry-After, deadline, and quota |
| 500/502/503/504 | Upstream error | Bounded retry if appropriate |

For example, downloading a **full new file** will accept only exact status `200`. Do not treat every 2xx as success: 202 is usually an accepted async task, 204 has no body, and 206 is only part of a file.

### 4.2. Content-Length Is Only Metadata

`Content-Length` may be absent; proxies, HTTP versions, and `Content-Encoding` make its semantics differ. Situations include:

- The header is missing because the response is streamed/chunked.
- The header is too large; reject immediately to save bandwidth.
- The header is smaller than the actual body; must be detected by a byte counter.
- The stream ends early; actual count must be checked against length when meaningful.
- Bytes after decompression may be larger than wire bytes.
- The header is not synonymous with a checksum or business file length.

**Always check actual bytes in the copy loop**, even when Content-Length is small or absent.

### 4.3. Content-Type, Content-Encoding, and Content-Disposition

- `Content-Type: application/pdf` is only a metadata declaration; the actual file might not be a PDF.
- `Content-Encoding: gzip` makes encoded bytes differ from decoded bytes. Determine at which layer bytes are being written/hashed.
- `Transfer-Encoding: chunked` is HTTP framing, not part of the file.
- `Content-Disposition: attachment; filename="..."` must never directly become the output path.
- `ETag` is usually a validator/cache identity, **not by default a cryptographic checksum**.

If downloading binary under a contract that allows only identity encoding, send `Accept-Encoding: identity` and reject unsupported content codings. That is a simple demo to avoid hashing compressed vs. decoded bytes by mistake, not a guarantee that the server always complies.

## 5. Anti-Patterns That Look Like Streaming

### 5.1. JDK HttpClient Receiving a Byte Array

~~~java
HttpResponse<byte[]> response = client.send(
        request, HttpResponse.BodyHandlers.ofByteArray());
Files.write(target, response.body());
~~~

This code waits for the body and holds all bytes, not bounded-memory streaming.

### 5.2. Spring RestClient Decoding the Entire Body

~~~java
byte[] bytes = restClient.get()
        .uri("/files/{id}", fileId)
        .retrieve()
        .body(byte[].class);
Files.write(target, bytes);
~~~

If the file is large, the body decoder can gather all the data into memory.

### 5.3. WebClient bodyToMono / collectList

~~~java
byte[] bytes = webClient.get()
        .uri("/files/{id}", fileId)
        .retrieve()
        .bodyToMono(byte[].class)
        .block();
~~~

Similarly, `bodyToFlux(DataBuffer.class).collectList()` or `DataBufferUtils.join(...)` without a limit can accumulate the entire response. Using a reactive API name does not mean memory is bounded.

### 5.4. Files.copy(InputStream, Path) Without a Byte Cap

~~~java
try (InputStream in = response.body()) {
    Files.copy(in, target);
}
~~~

This approach does not hold the entire body on the heap, but it can write a file large enough to fill the disk if the source returns infinite data. If the upstream may be untrusted, use a loop with an actual byte limit.

## 6. Java InputStream and OutputStream with a Fixed Buffer

~~~java
byte[] buffer = new byte[64 * 1024];

try (InputStream in = response.body();
     OutputStream out = Files.newOutputStream(tempFile)) {

    int n;
    while ((n = in.read(buffer)) != -1) {
        if (n > 0) {
            out.write(buffer, 0, n);
        }
    }
}
~~~

Only a single 64 KiB application buffer is reused. A `read(buffer)` call **may return fewer bytes than the buffer size**, for example:

~~~text
read #1: 8192 bytes
read #2: 63 bytes
read #3: 20480 bytes
read #4: 1 byte
read #5: -1 (EOF)
~~~

Always `write(buffer, 0, n)`, never write the entire array on every iteration; the remaining bytes may be stale data. Do not treat the boundaries of each read as an HTTP chunk, file block, or business message.

### 6.1. Buffer Size

16 KiB–128 KiB is a reasonable starting range for benchmarking; 64 KiB is easy to reason about. A buffer that is too small causes many read/write calls; one that is too large multiplies memory by the number of concurrent downloads. There is no single optimal value for every connector/filesystem.

## 7. Copier with Byte Cap and Incremental SHA-256

We build a utility to copy bytes from an InputStream to an OutputStream while computing byte count and SHA-256 in **a single pass**. The caller owns and closes the streams.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class BoundedCopier {
    public record Result(long bytes, String sha256Hex) {}

    private BoundedCopier() {}

    public static Result copy(
            InputStream in,
            OutputStream out,
            long maxBytes) throws IOException {

        if (maxBytes < 0) {
            throw new IllegalArgumentException("Negative maxBytes");
        }

        MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(
                    "SHA-256 is required", ex);
        }

        byte[] buffer = new byte[64 * 1024];
        long total = 0;
        int n;

        while ((n = in.read(buffer)) != -1) {
            if (n == 0) {
                continue;
            }

            // Check before writing, avoiding overflow of total + n.
            if (n > maxBytes - total) {
                throw new IOException(
                        "Downloaded body exceeds size limit");
            }

            out.write(buffer, 0, n);
            digest.update(buffer, 0, n);
            total += n;
        }

        return new Result(
                total,
                HexFormat.of().formatHex(digest.digest()));
    }
}
~~~

### 7.1. Key Properties

- Copy memory at the application layer is independent of file size.
- Does not write a chunk exceeding `maxBytes`.
- Uses `maxBytes - total` to avoid overflow when counting.
- Hashes the exact bytes sent to the output without needing to re-read the file.
- If `InputStream.read` or `OutputStream.write` throws IOException, no success Result is returned.
- Does not close streams itself: the contract requires the caller to use try-with-resources.
- If a custom InputStream repeatedly returns 0 without blocking, the loop can spin forever; a deadline and guard are needed if untrusted implementations are allowed.

SHA-256 here verifies integrity when compared against a digest **from a trusted source**. Simply computing a hash and logging it does not by itself prove the file is authentic or prevent tampering.

### 7.2. Utility Unit Tests

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

@Test
void copySmallBodyWithBoundedMemory() throws Exception {
    byte[] input = "file-stream-demo".getBytes(
            StandardCharsets.UTF_8);
    ByteArrayOutputStream out = new ByteArrayOutputStream();

    var result = BoundedCopier.copy(
            new ByteArrayInputStream(input), out, 1024);

    assertArrayEquals(input, out.toByteArray());
    assertEquals(input.length, result.bytes());
    assertEquals(64, result.sha256Hex().length());
}

@Test
void rejectAboveActualByteLimit() {
    assertThrows(IOException.class, () ->
            BoundedCopier.copy(
                    new ByteArrayInputStream(new byte[1025]),
                    new ByteArrayOutputStream(),
                    1024));
}
~~~

`ByteArrayOutputStream` in tests holds only a few bytes of test data; do not use it to receive real files of hundreds of MiB.

## 8. Write to a Temporary File First, Commit Later: Avoiding Corrupted Files Under the Official Name

Do not write directly to the destination file while downloading, because a request can disconnect after 20%. Readers would see the file existing but with incomplete contents.

Safe workflow:

1. Validate the file ID and determine the directory owned by the service.
2. Create a random temp name using `Files.createTempFile(parent, "dl-", ".part")`.
3. Copy in chunks, check bytes, and compute the digest.
4. Close the response stream and output stream.
5. Compare actual length, expected digest, and content against the file contract.
6. `Files.move(temp, target, ATOMIC_MOVE)` when supported by the filesystem.
7. If an error occurs at any step, delete the temp file in `finally`.
8. Return success only after the target is published.

~~~mermaid
stateDiagram-v2
    [*] --> TEMP_CREATED
    TEMP_CREATED --> WRITING
    WRITING --> VALIDATING: EOF
    WRITING --> REMOVED: Error / cancel
    VALIDATING --> READY: Size and digest pass
    VALIDATING --> REMOVED: Integrity fail
    READY --> PUBLISHED: Atomic move
    READY --> REMOVED: Commit fails
    PUBLISHED --> [*]
    REMOVED --> [*]
~~~

### 8.1. Filesystem Corner Cases

- Temp and target must be on the same filesystem for atomic rename to work.
- If `AtomicMoveNotSupportedException` occurs, fail closed or fall back only if policy permits; do not silently downgrade guarantees.
- With `ATOMIC_MOVE`, how an existing target is handled can vary by filesystem provider. Use a unique filename, reservation/locking, or transactional storage if non-overwrite must be guaranteed.
- Atomic rename ensures readers see either a complete filename or nothing; **it does not mean data has been durably fsynced against power loss**.
- If durability is required, consider `FileChannel.force(true)`, directory fsync, or transactional storage depending on the OS.
- Process crashes can leave `.part` files behind; design garbage collection/TTL and quotas.
- Do not take the output filename/path from `Content-Disposition` or a raw URL; use an internal ID and a directory protected against symlink manipulation.

### 8.2. Who Is Allowed to Read a File Being Downloaded?

Temporary files should reside in private storage and must not be served directly by a web server or public static file handler. Read access should be granted only after integrity checks and publish. When using object storage, the analogous logic is uploading to a staging key, verifying, and then committing/copying/publishing according to that storage's semantics.

## 9. JDK HttpClient: Downloading to a Temp File with InputStream

The example below downloads a **full file** from a fixed origin. It accepts only HTTP 200 and identity content coding; it performs a bounded copy and commits via atomic rename. It does not automatically follow redirects or retry.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.time.Duration;

public final class CatalogDownloadGateway {
    private static final long MAX_BYTES =
            128L * 1024 * 1024;

    private final HttpClient httpClient;
    private final Path storageDir;

    public CatalogDownloadGateway(
            HttpClient httpClient, Path storageDir) {
        this.httpClient = httpClient;
        this.storageDir = storageDir;
    }

    public Path download(String fileId)
            throws IOException, InterruptedException {

        if (fileId == null ||
                !fileId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException(
                    "Invalid file ID");
        }

        URI uri = URI.create(
                "https://files.partner.example/v1/files/"
                        + fileId);

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(30))
                .header("Accept-Encoding", "identity")
                .GET()
                .build();

        HttpResponse<InputStream> response = httpClient.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        // Body stream must be closed even on error status.
        try (InputStream in = response.body()) {
            if (response.statusCode() != 200) {
                throw new IOException(
                        "Unexpected download HTTP status: "
                                + response.statusCode());
            }

            String coding = response.headers()
                    .firstValue("Content-Encoding")
                    .orElse("identity");
            if (!"identity".equalsIgnoreCase(coding)) {
                throw new IOException(
                        "Unsupported content coding");
            }

            long advertised = response.headers()
                    .firstValueAsLong("Content-Length")
                    .orElse(-1L);

            if (advertised > MAX_BYTES) {
                throw new IOException(
                        "Download too large");
            }

            Path part = Files.createTempFile(
                    storageDir, "dl-", ".part");

            try {
                BoundedCopier.Result copy;

                try (OutputStream out = Files.newOutputStream(
                        part,
                        StandardOpenOption.WRITE,
                        StandardOpenOption.TRUNCATE_EXISTING)) {
                    copy = BoundedCopier.copy(
                            in, out, MAX_BYTES);
                }

                if (advertised >= 0 &&
                        copy.bytes() != advertised) {
                    throw new IOException(
                            "Content-Length mismatch");
                }

                // In production, verify expected checksum,
                // file format, and business identity here.
                Path destination = storageDir.resolve(
                        fileId + ".bin");

                Files.move(
                        part, destination,
                        StandardCopyOption.ATOMIC_MOVE);
                return destination;
            } finally {
                // Success: part was moved and no longer exists.
                // Failure: delete the incomplete file.
                Files.deleteIfExists(part);
            }
        }
    }
}
~~~

### 9.1. Why Is `BodyHandlers.ofInputStream()` Appropriate?

For JDK HttpClient, a response using `ofInputStream()` is returned after receiving the response headers, **before the entire body has necessarily arrived**. The caller reads the remaining bytes via `InputStream`.

Reading the stream to completion or **closing the stream** when not continuing is the caller's responsibility. Closing early (e.g., on 404 status or file exceeding the limit) may prevent the connection from being reused. However, do not keep the stream open just to try to keep the connection pooled when the content must not be accepted.

### 9.2. What This Example Does Not Yet Guarantee

- `storageDir` must exist, be owned by the service, and not be replaced with a symlink by an external actor.
- If the target file already exists, overwrite semantics with `ATOMIC_MOVE` depend on the filesystem provider. Policy/locking/storage manifests are needed if overwrites must be prevented.
- There is not yet a full-content checksum from a trusted source; the digest is only computed from received bytes.
- There is no malware/file-format inspection, disk quota, or crash durability yet.
- `HttpRequest.timeout(30s)` should not be treated as an **overall absolute deadline for the entire stream read duration**, because the body can continue to be consumed after headers are received.
- There is no retry; if the download disconnects mid-way, the temp file is deleted and the operation fails.
- If `deleteIfExists` cleanup also throws IOException, the cleanup error can mask the original error; production code should preserve the original failure/suppressed exception or have a cleanup subsystem.

### 9.3. Shared HttpClient Configuration

~~~java
HttpClient transport = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .connectTimeout(Duration.ofSeconds(4))
        .build();
~~~

Reuse `HttpClient` across the application lifecycle to keep pools/TLS sessions. Do not create a new client per file. Java 21 adds lifecycle methods such as `close()` and `shutdown()`; close only when the service stops, not after each download.

## 10. How Are JDK `BodyHandlers.ofFile` and `sendAsync` Different?

### 10.1. Writing Directly to a File with `ofFile`

~~~java
HttpResponse<Path> response = httpClient.send(
        request, HttpResponse.BodyHandlers.ofFile(tempPath));
~~~

`ofFile` is designed to stream the response body into a file rather than allocating a full byte array. However:

- If the upstream returns 404/500 with an HTML/JSON error body, the handler may write that body to the temp file as well.
- Once the body handler finishes and `send()` returns, you must check status, actual file size, and checksum, and publish separately.
- There is no custom byte cap inside an application loop as with `ofInputStream()`.
- You must clean up the temp file on HTTP errors, network errors, or checksum mismatches.
- If you want to choose the handler based on response status, you can write a custom `BodyHandler`/`BodySubscriber`; it is more involved, but controls the lifecycle.

`BodyHandlers.ofFileDownload(directory, ...)` and the `Content-Disposition` header must be evaluated according to JDK version and trust policy. Do not treat the server-side filename as a safe path for writing into application storage.

### 10.2. `sendAsync` and the True Lifecycle of the Stream

~~~java
CompletableFuture<HttpResponse<InputStream>> future =
        httpClient.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofInputStream());
~~~

This future can complete once headers arrive, **which does not mean the file has finished downloading**. If you immediately report job completion afterward or abandon the stream, you will leak connections/resources.

- The download layer must own the task that reads the stream and writes to disk.
- If the caller cancels, close the body stream and prevent further writes.
- `future.cancel(true)` while the future is still pending is a cancellation signal, but it does not roll back the server.
- A future that has already returned an `InputStream` does not replace closing the result's InputStream.
- Have a dedicated deadline for the whole operation, not just waiting for `sendAsync()`.

With Java 21 virtual threads, blocking stream copy can be run on a virtual thread to reduce traditional thread overhead, but concurrency, disk quota, and connection pools still must be bounded.

### 10.3. Do Not Use Text Handlers for Binary Data

`ofString()`, `ofLines()`, or converting binary to UTF-8 text and calling `getBytes()` can alter the representation; PDF/ZIP/image files should not go through a text decoding step. Only use text decoders when the contract is genuinely text.

## 11. Spring RestClient: Streaming via Exchange Callback

With Spring Framework 6.1+, `RestClient.exchange((request, response) -> ...)` provides access to the response body stream and lets you process it inside the callback.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import org.springframework.web.client.RestClient;

public Path downloadWithRestClient(
        RestClient restClient,
        Path storageDir,
        String fileId) {

    if (!fileId.matches("[A-Za-z0-9_-]{1,64}")) {
        throw new IllegalArgumentException("Invalid file ID");
    }

    return restClient.get()
            .uri("/v1/files/{id}", fileId)
            .exchange((request, response) -> {
                if (response.getStatusCode().value() != 200) {
                    throw new IOException(
                            "Unexpected download status: "
                                    + response.getStatusCode().value());
                }

                long declared =
                        response.getHeaders().getContentLength();
                if (declared > 128L * 1024 * 1024) {
                    throw new IOException(
                            "File too large");
                }

                Path part = Files.createTempFile(
                        storageDir, "dl-", ".part");

                try {
                    BoundedCopier.Result copy;
                    try (InputStream in = response.getBody();
                         OutputStream out = Files.newOutputStream(
                                 part,
                                 StandardOpenOption.WRITE,
                                 StandardOpenOption.TRUNCATE_EXISTING)) {

                        copy = BoundedCopier.copy(
                                in, out,
                                128L * 1024 * 1024);
                    }

                    if (declared >= 0 &&
                            copy.bytes() != declared) {
                        throw new IOException(
                                "Length mismatch");
                    }

                    Path target = storageDir.resolve(
                            fileId + ".bin");
                    Files.move(
                            part, target,
                            StandardCopyOption.ATOMIC_MOVE);
                    return target;
                } finally {
                    Files.deleteIfExists(part);
                }
            });
}
~~~

This is an illustrative method inside a gateway class; imports and the `BoundedCopier` dependency from section 7 are required. `RestClient` is already configured with a trusted base URL, TLS/redirect policy, and appropriate timeouts. Content-Encoding policy/checksum checks like those in the JDK example must be added if required by the contract.

### 11.1. Difference Between `exchange()` and `retrieve()`

- `retrieve()` typically applies status handlers and message converters to return a DTO/`byte[]`.
- `exchange()` gives the caller ownership over response handling inside the callback.
- **`retrieve()` status handlers are not applied when using `exchange()`.** You must manually check 200/206/401/404 and errors.
- Do not return `response.getBody()` from the callback to read outside the exchange scope; the response lifecycle may have already ended.
- Ensure the response body is consumed or closed on both success and error, and do not buffer error bodies without bounds.

### 11.2. Body Streaming Depends on the Request Factory

`ClientHttpRequestFactory` determines the transport and some buffering/streaming behaviors. Test with the production request factory, not just mocked service methods. If the HTTP client auto-decompresses or follows redirects, account for content length/digest and origin. Do not automatically write error pages under a `.pdf` extension.

### 11.3. Blocking Streams on the Caller's Thread

`RestClient` is synchronous: the callback can block for the duration of the file download. Do not invoke it on a Reactor Netty event loop. Even when running on a worker thread pool or virtual threads, still limit concurrent downloads and deadlines. Avoid performing too many blocking file operations inside callbacks running on latency-sensitive threads.

## 12. Spring WebClient: DataBuffer and Backpressure

`WebClient` can represent the response body as `Flux<DataBuffer>` instead of `Mono<byte[]>`. Each `DataBuffer` holds a slice of received bytes; Reactor demand allows the receiver to signal its consumption rate. This fits streaming pipelines well.

~~~mermaid
flowchart LR
    A["WebClient HTTP connector"] --> B["Flux<DataBuffer>"]
    B --> C["Byte limit / progress counter"]
    C --> D["DataBufferUtils.write(Path)"]
    D --> E["Async file channel"]
    E --> F["Temp file"]
    F --> G["Checksum/size verify"]
    G --> H["Publish"]
~~~

### 12.1. Why Not Use collectList or join?

~~~java
// Unsuitable for response files of untrusted size:
Mono<List<DataBuffer>> all = response
        .bodyToFlux(DataBuffer.class)
        .collectList();
~~~

It waits for all buffers and holds them in memory. With Netty's pooled `DataBuffer`, code that retains buffers may need to release them to avoid memory leaks. Even though `DataBufferUtils.join(...)` can create a composite, it still accumulates the entire logical content before downstream processing.

### 12.2. DataBufferUtils.write Has Multiple Overloads

| Overload | Result | Ownership |
| --- | --- | --- |
| `write(Publisher<DataBuffer>, Path, OpenOption...)` | `Mono<Void>` | Opens/closes file channel and releases written buffers per Spring 6.1/6.2 implementation |
| `write(Publisher<DataBuffer>, OutputStream)` | `Flux<DataBuffer>` | Does **not** auto-close OutputStream or release emitted buffers |
| `write(Publisher<DataBuffer>, WritableByteChannel)` | `Flux<DataBuffer>` | Caller owns channel, must release emitted buffers |
| `write(Publisher<DataBuffer>, AsynchronousFileChannel)` | `Flux<DataBuffer>` | Caller owns channel, must release emitted buffers |

**Do not apply one mechanical release rule to every overload.** When using `write(..., Path, ...)` in Spring 6.1+, the implementation writes to the file via `AsynchronousFileChannel`, releases the written buffers, and closes the channel according to its lifecycle. With overloads that return `Flux<DataBuffer>` and use caller-supplied channels, you must manage both releasing and closing. In addition, operators like `filter`, `handle`, `take`, and `flatMap` can discard buffers before the writer sees them; place `doOnDiscard(DataBuffer.class, DataBufferUtils::release)` appropriately according to the lifecycle.

### 12.3. Distinguishing Flow Control from Max File Size

Backpressure regulates the rate of emitting/receiving buffers, **not the total byte count**. If a publisher sends 2 TiB and the consumer keeps writing chunk by chunk, the application may not OOM, yet the disk will run out of space. A byte cap must be enforced directly in the stream before the writer.

## 13. WebClient: Temp File Write Pipeline and Byte Count Limit

The example below uses `Mono.usingWhen` to manage a temp file per subscription. It handles three branches: complete, error, and cancel. Every byte from the HTTP body is counted before writing; the file is published only after the writer completes.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.atomic.AtomicLong;

import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

public final class ReactiveFileGateway {
    private static final long MAX_BYTES =
            128L * 1024 * 1024;

    private final WebClient client;
    private final Path storageDir;

    public ReactiveFileGateway(
            WebClient client, Path storageDir) {
        this.client = client;
        this.storageDir = storageDir;
    }

    public Mono<Path> download(String fileId) {
        if (fileId == null ||
                !fileId.matches("[A-Za-z0-9_-]{1,64}")) {
            return Mono.error(
                    new IllegalArgumentException("Invalid file ID"));
        }

        return Mono.usingWhen(
                Mono.fromCallable(() ->
                        Files.createTempFile(
                                storageDir, "dl-", ".part"))
                        .subscribeOn(Schedulers.boundedElastic()),

                part -> client.get()
                        .uri("/v1/files/{id}", fileId)
                        .exchangeToMono(response -> {
                            if (response.statusCode().value() != 200) {
                                return response.releaseBody()
                                        .then(Mono.error(
                                                new IOException(
                                                        "Unexpected status")));
                            }

                            long declared = response.headers()
                                    .asHttpHeaders()
                                    .getContentLength();

                            if (declared > MAX_BYTES) {
                                return response.releaseBody()
                                        .then(Mono.error(
                                                new IOException(
                                                        "File too large")));
                            }

                            AtomicLong counted = new AtomicLong();

                            Flux<DataBuffer> limited = response
                                    .bodyToFlux(DataBuffer.class)
                                    .<DataBuffer>handle((buffer, sink) -> {
                                        int n = buffer.readableByteCount();
                                        if (n > MAX_BYTES - counted.get()) {
                                            DataBufferUtils.release(buffer);
                                            sink.error(new IOException(
                                                    "Size cap exceeded"));
                                        } else {
                                            counted.addAndGet(n);
                                            sink.next(buffer);
                                        }
                                    })
                                    .doOnDiscard(
                                            DataBuffer.class,
                                            DataBufferUtils::release);

                            return DataBufferUtils.write(
                                            limited, part,
                                            StandardOpenOption.WRITE,
                                            StandardOpenOption.TRUNCATE_EXISTING)
                                    .then(Mono.fromCallable(() -> {
                                        if (declared >= 0 &&
                                                counted.get() != declared) {
                                            throw new IOException(
                                                    "Length mismatch");
                                        }
                                        Path target = storageDir.resolve(
                                                fileId + ".bin");
                                        return Files.move(
                                                part, target,
                                                StandardCopyOption.ATOMIC_MOVE);
                                    }).subscribeOn(
                                            Schedulers.boundedElastic()));
                        }),

                part -> cleanPart(part),
                (part, error) -> cleanPart(part),
                part -> cleanPart(part));
    }

    private static Mono<Void> cleanPart(Path path) {
        return Mono.fromCallable(() ->
                        Files.deleteIfExists(path))
                .subscribeOn(Schedulers.boundedElastic())
                .then();
    }
}
~~~

### 13.1. Key Things to Understand in the Pipeline

- `Mono.usingWhen` allocates a temp file per subscription and provides cleanup for **complete/error/cancel**.
- Temp creation and `Files.move/delete` are filesystem I/O and are offloaded from the event loop via `boundedElastic`.
- `exchangeToMono` allows inspecting the response status before consuming the body. `releaseBody()` proactively discards/cleans up the body on rejected branches.
- `AtomicLong counted` is created per response subscription, avoiding mixing byte counters across concurrent downloads.
- When encountering a buffer that would exceed the cap, the current buffer is released and downstream receives an error; `doOnDiscard` protects remaining buffers discarded by operators.
- `DataBufferUtils.write(..., Path, ...)` releases written buffers per Spring 6.1/6.2; do not release the same buffer again in a subscriber.
- After the write completes, length is checked and then atomic move is executed; on failure/cancel, the temp file is deleted.
- The demo does not yet include checksum verification, Content-Encoding validation, file format scanning, disk quota, or a distinct overwrite strategy; add those before publishing.
- The demo does not set an overall operation timeout; add an appropriate deadline and test cancellation while the writer/file channel is active.

### 13.2. A Race Condition to Consider

If cancellation occurs near the time the file is being published, moving the temp file and cleanup can race; `usingWhen` helps structure the lifecycle, **but does not by itself create a multi-step filesystem transaction**. For stronger guarantees, use a state machine/commit owner and control double commits/overwrites. Do not use `doFinally` to blindly delete the published destination file, as that could delete a valid result.

### 13.3. Why Is This Not a “Just Copy to Path and It’s Safe” Demo?

- There is no arbitrary URL fetching; `WebClient` must be configured with a fixed origin, TLS, and redirect/egress policy.
- `Content-Length` may be missing or wrong; the cap is still enforced across buffers.
- Files exceeding the cap may still consume up to the cap before rejection; disk quotas are still required.
- If the response was transparently decoded by the connector, the actual byte count must be compared against a header of the same representation; otherwise skip the length comparison or define the proper translation.
- The byte cap is a per-download policy; rate/concurrency quotas apply separately at the service level.

## 14. Backpressure, Pooled DataBuffers, and Avoiding Data Aggregation

In reactive streaming, backpressure is the mechanism by which downstream signals how many elements it can accept. If the writer writes to disk slower than the network rate, the transport and Reactor operators must regulate the number of in-flight `DataBuffer`s.

### 14.1. Operators That Can Alter the Memory Profile

| Operator/pattern | Behavior | Risk for large files |
| --- | --- | --- |
| `collectList()` | Collects all elements until complete | O(file size) and pooled memory leak if released incorrectly |
| `DataBufferUtils.join(...)` | Joins buffers into one logical buffer | Holds all data unless cap is small |
| `buffer(n)` | Batches every n elements | O(n × chunk size) |
| `flatMap(fn, concurrency)` | May process multiple chunks in parallel | Introduces reordering and increases in-flight buffers |
| `publishOn(scheduler, prefetch)` | Queues buffers between threads | Increases memory by prefetch size |
| `cache()` / `replay()` | Can retain data for later subscriptions | Unsuitable for storing large binary streams |
| `doOnNext(logRawData)` | Side effect on every chunk | Data leakage / high CPU |
| `doOnDiscard(DataBuffer.class, release)` | Releases buffers dropped by operators | Necessary when discards/cancels occur |
| `DataBufferUtils.write(..., Path)` | Streams directly to file | Avoids buffering the full body |

Do not use asynchronous `flatMap` per chunk without a special requirement: chunks can be written **out of order** when I/O operations complete out of emission order. For binary files, byte order must be preserved.

### 14.2. Pooled DataBuffer Ownership

Reactor Netty may provide `DataBuffer` backed by pooled direct memory. A buffer must be released when no longer in use. You must know who owns it:

- A decoder or writer may consume and release it.
- If you inspect/handle a buffer in `map/handle` and **do not forward** it, you must release it.
- If you forward it to a downstream writer responsible for releasing, do not release early or release twice.
- If operators discard elements on error/cancel, add `doOnDiscard(DataBuffer.class, DataBufferUtils::release)` per Spring's guidance.
- When manually retaining a pooled buffer across an asynchronous boundary, release it a matching number of times and do not hold references after release.

Enable Netty leak detection in controlled test environments; pooled direct memory leaks may not show up immediately in heap usage. Read the Javadoc for the **exact overload** of `DataBufferUtils.write` and version in use.

### 14.3. Do Not Block the Event Loop with Filesystem I/O

If an operator such as `doOnNext(buffer -> Files.write(...))` executes blocking disk I/O on the event loop, it can stall processing of other connections. Use `DataBufferUtils.write(..., Path)` with an asynchronous file channel, or offload necessary blocking filesystem operations to `boundedElastic`/a worker pool.

However, `boundedElastic` also has thread and queue limits; do not treat it as a download quota mechanism. Limit concurrent operations at the service level and monitor actual disk I/O.

## 15. Resource Ownership: Who Closes the Response, File, and Connection?

Every download involves at least three distinct resources:

1. HTTP exchange/response body.
2. File output stream/channel.
3. Temporary file and operation metadata.

Each resource must have a **clear owner** to guarantee cleanup on complete, error, and cancel.

| API | Resource owner | Termination |
| --- | --- | --- |
| JDK `ofInputStream()` | Caller receiving `InputStream` | Read to EOF or `close()` |
| JDK `ofFile()` | BodyHandler writes file, caller checks file/path | Check status, clean up file |
| RestClient `exchange()` | Response lifecycle inside callback | Copy inside callback, close body |
| WebClient `Flux<DataBuffer>` | Subscriber/codec/writer depending on pipeline | Release buffers properly, cancel/discard |
| `DataBufferUtils.write(Path)` | Spring writer owns file channel | Complete/error/cancel and path cleanup |
| Temp file | Download application | Publish or delete |
| Download task | Caller/job worker | Deadline, cancellation, retry |

### 15.1. Why Not Return an InputStream and Forget the Lifecycle?

Example of a flawed API:

~~~java
// Returns the stream outward; hard to tell who is responsible for closing:
public InputStream openRemoteFile(String id) {
    return restClient.get()
            .uri("/files/{id}", id)
            .exchange((req, res) -> res.getBody());
}
~~~

Once `exchange` finishes, the framework may close the response. Code using the stream after the callback can get errors or read a body that is no longer valid. If you truly need to provide a streaming API, design an interface with clear ownership and keep the response alive until the consumer closes it; do not simply return a raw `InputStream` from a finished callback.

### 15.2. Cleanup Is Not Just Deleting the Temp File

If the caller cancels while writing, you must:

- Cancel the subscription or interrupt the task properly.
- Stop reading the HTTP body and close/cancel the exchange.
- Close the `OutputStream`/`AsynchronousFileChannel`.
- Delete the temp file once the writer is guaranteed no longer to be using it.
- Record the operation outcome as `CANCELLED`, not `SUCCESS`.
- Do not automatically retry once the caller has requested to stop.

Putting temp deletion in an unordered `doFinally` alongside an async writer can create a race condition. `usingWhen` or a resource scope with explicit sequencing is a better choice.

## 16. Integrity Checks: Content-Length, SHA-256, and Trusted Metadata

A file downloaded to EOF that matches `Content-Length` is still not guaranteed to have the expected content. When high reliability is required, verify integrity using a **trusted expected digest**.

### 16.1. Each Check Answers a Different Question

| Check | Question | Limitation |
| --- | --- | --- |
| HTTP status 200 | Did the server return a successful response? | Does not prove the body is right |
| Content-Length | Does received length match declared length? | Not a checksum, may be absent |
| File size from manifest | Byte count per business contract? | Manifest must be trusted |
| SHA-256 from trusted source | Does content match published bytes? | Must verify digest provenance |
| Content-Digest | Digest of HTTP content per RFC 9530 | Must parse properly and understand trust model |
| ETag | Resource representation/cache validator | Not by default SHA-256 |
| Magic bytes/file parser | Is the file format valid? | Does not prove the file is benign |
| Malware scanning | Reduces risk of dangerous content | Not guaranteed to catch every file |

`BoundedCopier.copy(...)` computes SHA-256 chunk by chunk; if the expected hash comes from a signed manifest or a trusted source, compare and reject mismatches **before publishing**.

### 16.2. Comparing Digests by Bytes

~~~java
import java.security.MessageDigest;
import java.util.HexFormat;

byte[] actual = HexFormat.of().parseHex(
        copyResult.sha256Hex());

byte[] expected = HexFormat.of().parseHex(
        trustedExpectedSha256Hex);

if (expected.length != 32 ||
        !MessageDigest.isEqual(actual, expected)) {
    throw new IOException(
            "Download integrity check failed");
}
~~~

In production code, bound/validate the expected hash string before parsing; do not trust a SHA-256 sent by an attacker in the same request if the goal is to defend against that attacker. `MessageDigest.isEqual` is the proper way to compare bytes when timing differences should be minimized; file security still depends on the source of the expected digest.

### 16.3. HTTP Content-Digest

RFC 9530 defines `Content-Digest` and `Repr-Digest` using Structured Fields syntax. Do not take a custom `X-SHA256` header and treat it as equivalent to the standard. Content coding, partial ranges, and representations can change how a digest must be interpreted.

If the file is auto-decompressed, you must decide whether you are storing the **decoded** or **encoded** representation, and then check the checksum/length against the same kind of bytes. Never compare a digest of a compressed response against the SHA-256 of the decompressed file.

### 16.4. Truncated Streams and Transport Semantics

When HTTP framing declares `Content-Length` and the peer disconnects early, the HTTP client typically throws an error during reading. Still, check the actual count and contract metadata. A server can return an HTTP-complete body containing a truncated business file; only a trusted manifest/hash reliably catches that case.

## 17. File Metadata, Paths, and Handling Untrusted Content

### 17.1. Do Not Trust Filename in Content-Disposition

A server may return:

~~~http
Content-Disposition: attachment; filename="invoice.pdf"
~~~

Or a very long filename, one with path separators, control characters, different Unicode normalization, or duplicate names. Do not use the raw filename directly as a filesystem path. Instead:

1. Save under an application-generated ID, e.g., `file_92f1.bin`.
2. Store the display filename **separately as metadata**, validated/sanitized for the UI.
3. Place the output in a private directory outside the web root.
4. Decouple the extension/display filename from file-type inspection results.
5. Set appropriate permissions and mitigate symlink/hardlink attacks.

### 17.2. Path Traversal and Filename Collisions

Do not concatenate:

~~~java
Path target = downloadDirectory.resolve(
        response.headers().firstValue("X-Filename").orElse("file"));
~~~

If the header contains a path or `../`, the target can escape storage. Even with `normalize()` and prefix checks, a directory writable by an attacker carries symlink/TOCTOU risks. Design a private storage directory and filenames derived from service-controlled identifiers.

### 17.3. File Type and Post-Processing

When downloading ZIPs, PDFs, images, CSVs, or executables, opening/extracting/parsing them is **a separate security boundary**:

- ZIP entries can contain `../` or absolute paths (Zip Slip).
- An overly high compression ratio can fill the disk on extraction.
- CSVs can contain formula injection when exported to Excel.
- PDF or media parsers can have vulnerabilities.
- HTML/SVG can contain active content if served with the wrong Content-Type/headers.
- Externally supplied files need AV/sandboxing if required by the threat model.

Streaming download only bounds memory while transferring bytes; it **does not by itself make the file safe for further processing**.

### 17.4. The Target URL Must Also Be Trusted

If users can supply arbitrary download URLs, there are also risks of SSRF, credential leakage via redirects, and DNS rebinding. In this lesson, examples accept a **file ID**, construct the URI from a trusted upstream, and disable redirects. A public URL fetcher must use an independent validated dialer/egress gateway.

## 18. Timeouts, Cancellation, and Deadlines for Large Files

Downloading a file has multiple stages:

~~~text
DNS → Connect → TLS → Wait headers → Read body chunks → Disk write → Validate → Commit
~~~

A `connectTimeout` only protects the initial connection; a `responseTimeout` may protect waiting for the response or idle gaps depending on the connector; `HttpRequest.timeout` does not necessarily cover the entire duration of reading `InputStream` after headers arrive.

### 18.1. Limits to Design For

| Limit | Example | Meaning |
| --- | --- | --- |
| DNS/connect timeout | A few seconds per network | Prevents connect hangs |
| Time to first byte | Per upstream SLO | Limits waiting for initial headers/body |
| Read-idle timeout | Per expected throughput | Detects peer stalling |
| Overall deadline | Whole operation | Includes retries, disk I/O, and checksum |
| Max bytes | e.g., 128 MiB | Prevents unbounded body |
| Max redirects | Best 0 for private files | Avoids host changes/loops |
| Pool acquire wait | Per worker/concurrency | Prevents unbounded queue |
| Caller cancellation | When caller no longer needs file | Stops stream and cleans up |
| Disk quota | Per tenant/global | Prevents filling storage |

### 18.2. Cancellation in Synchronous Code

If a download runs inside a task:

- The owner should hold the Future/task handle or a cancellation token.
- When cancelling, close the `InputStream` or cancel the exchange/task via the proper API to wake up a blocked read.
- When the thread is interrupted, do not swallow `InterruptedException` and keep copying.
- Do not assume `Thread.interrupt()` guarantees immediate termination for every kind of blocking file I/O/socket across all JDKs/transports.
- Record status `CANCELLED` and clean up temp without calling commit.
- If commit already completed before cancellation, clearly define the operation lifecycle and do not accidentally delete a valid file.

### 18.3. Cancellation in WebClient

In Reactor, downstream cancel is distinct from error; `retryWhen` does not run just because the caller cancelled. If the download publisher is cancelled while receiving the body, the connector must receive the cancellation; `usingWhen` cleans up temp along the `asyncCancel` path.

Tests must verify that **no writer/file handle is still using temp when deleting** and that no new retry request occurs after cancel.

### 18.4. Balancing Deadlines with File Size

Do not set a single short fixed timeout for all files and hope a 2 GiB download over a slow network succeeds. You can design:

\[
deadline = baseAllowance + expectedBytes / minAcceptableThroughput
\]

while still enforcing an upper bound set by policy and quotas. If the size is untrusted, do not let the upstream extend the deadline indefinitely via an arbitrarily large declared header.

## 19. Retry and Resume: Range Is Not “Arbitrary File Concatenation”

A download can be cut off after 80 MiB. Two strategies:

1. **Retry from the beginning:** delete the broken temp file, send a fresh GET, write to a new temp file; simplest.
2. **Resume via Range:** only when the upstream supports it, file identity/validators are stable, and the code checks `Content-Range` strictly.

For small-to-medium files, retrying from scratch after transient network errors is usually easier to prove correct. For multi-GB files, resuming can save bandwidth at the cost of extra complexity.

### 19.1. How HTTP Range Works

A client that already saved 80 MiB can send:

~~~http
GET /v1/files/file_42 HTTP/1.1
Host: files.partner.example
Range: bytes=83886080-
If-Range: "strong-etag-v3"
~~~

If the server has the same representation and accepts the range, it may return:

~~~http
HTTP/1.1 206 Partial Content
Content-Range: bytes 83886080-104857599/104857600
ETag: "strong-etag-v3"
Content-Length: 20971520
~~~

In the example, 80 MiB is already present, total is 100 MiB, and the response is the remaining 20 MiB. `Range` uses **0-based byte offsets**, and the end in `Content-Range` is inclusive.

### 19.2. What Must Be Checked When Resuming

1. From temp metadata, know **the exact number of bytes written and fsynced/committed per policy**.
2. Use a strong ETag or appropriate validator; with `If-Range`, follow HTTP semantics and do not use a weak ETag as a strong validator.
3. If the server returns `206`, parse `Content-Range`, requiring start equal to `localLength` and valid end/total.
4. Check `Content-Length` of the partial body (if present) and actual bytes received.
5. Do not append if the server returns `200` — the server may have ignored Range and sent the full file; you must **restart from byte 0**.
6. Handle `416` by checking local length and remote total/validator; do not automatically declare the file complete.
7. Do not resume if the representation changed or transparent decompression makes byte offsets incompatible.
8. Bound total size and overall deadline.
9. After assembly, verify the checksum of the **entire file**, not just the new chunk.
10. Do not publish before reconciling byte count/digest and file identity.

### 19.3. Range + Content-Encoding

Byte ranges apply to the selected representation. If the response is gzipped or the client auto-decodes, offsets of compressed and decoded bytes may not correspond. For resume, negotiate `Accept-Encoding: identity` and verify server compliance, or use a protocol with explicit representation/encoding semantics.

### 19.4. Retry and Idempotency

GET has safe semantics under HTTP, yet still must not be retried indefinitely. Rate limit 429, Retry-After, backoff/jitter, total deadline, max attempts, and origin policy all matter. If a download is a POST returning a file, retrying a side-effecting POST requires an idempotency key and a replayable request body.

Do not let an automatic retry append to the same temp file without verifying the remote representation; that is how you produce a file stitched from two different versions.

## 20. Concurrency, Throughput, and Disk Quota

Streaming reduces heap usage, **but does not eliminate pressure on other resources**.

### 20.1. Estimating the Resource Budget

Suppose each stream has:

- A 64 KiB application buffer.
- Socket/TLS/transport buffers.
- One file descriptor for temp.
- One connection lease or multiplexed HTTP/2 stream.
- Disk write bandwidth.
- One concurrency slot.

If 100 downloads are active concurrently, the copy buffers take about 6.25 MiB, yet you may also hold 100 file handles and tens of GiB of total temp storage.

### 20.2. Limiting Concurrent Downloads

A semaphore/bulkhead can limit concurrent downloads to 8–32 depending on the machine and SLO:

~~~java
Semaphore downloadSlots = new Semaphore(8);

public Path withDownloadSlot(
        Callable<Path> operation) throws Exception {
    if (!downloadSlots.tryAcquire()) {
        throw new IllegalStateException(
                "Too many concurrent downloads");
    }

    try {
        return operation.call();
    } finally {
        downloadSlots.release();
    }
}
~~~

This is a concurrency management snippet, not a complete HTTP client implementation. In a reactive pipeline, use a non-blocking bulkhead or async permit acquisition; never call `Semaphore.acquire()` directly on the event loop.

### 20.3. Disk Quota and Storage Pressure

- Reserve space for worst-case concurrent temps.
- Limit per-tenant bytes/day and per-file bytes.
- Monitor disk usage and inode exhaustion.
- Collect orphaned temps after crashes, without deleting temps of live operations.
- Monitor latency when disk writes slow down.
- For object storage, apply multipart abort/lifecycle policies; an incomplete upload can still incur costs.
- Do not treat `Files.getFileStore(...).getUsableSpace()` as a lock against filling the disk; other operations can run between check and write.

### 20.4. When to Stream Directly to Object Storage?

If files are large, accessed by multiple nodes, and require durability, you can stream bytes from the HTTP response into an object storage multipart upload. However, you must have a staging key, checksum, abort-on-error, upload part ordering, and a publish marker/DB transaction. Using object storage does not automatically solve SSRF, checksums, or retries.

## 21. Progress, Metrics, and Tracing for Streaming Downloads

A large file can take a long time to download, so the application needs to distinguish **headers received**, **reading body**, **verifying integrity**, and **published**. Do not report success upon merely seeing status 200.

### 21.1. Byte-Based Progress

If `Content-Length` accurately reflects the size in bytes the consumer is receiving:

\[
progress = 100 \times bytesWritten / expectedBytes
\]

However, if `Content-Length` is missing, progress percentage is **indeterminate**; report only bytes received, elapsed time, and throughput. If the server reports the wrong length, record a length mismatch instead of showing progress >100%. When resuming, progress should account for the already-verified partial portion.

Do not log every 64 KiB chunk: sample by time interval or byte threshold; avoid generating millions of log events for a single download.

### 21.2. Structured Event

~~~json
{
  "event": "http_file_download_finished",
  "dependency": "catalog-files",
  "operation": "downloadFile",
  "routeTemplate": "/v1/files/{id}",
  "httpStatus": 200,
  "outcome": "SUCCESS",
  "bytesReceived": 18310742,
  "durationMillis": 5128,
  "checksumVerified": true,
  "attemptCount": 1
}
~~~

Do not log Authorization/Cookie/API keys, raw URL queries containing tokens, filenames containing PII, or raw response bodies. High-cardinality operation/file IDs should appear only in protected logs/traces, not as metric labels.

| Metric | Meaning | Low-cardinality labels |
| --- | --- | --- |
| `http_download_operations_total` | Operations started/finished | dependency, outcome |
| `http_download_bytes_total` | Bytes received from upstream | dependency, operation |
| `http_download_duration_seconds` | Total elapsed time | dependency, outcome |
| `http_download_active` | Active downloads | dependency |
| `http_download_size_rejections_total` | Byte cap exceeded | dependency |
| `http_download_checksum_failures_total` | Integrity mismatch | dependency |
| `http_download_temp_cleanup_failures_total` | Failed to delete temp | storage class |
| `http_download_disk_failures_total` | Disk full/I/O/permission | failure kind |
| `http_download_retries_total` | Actual retries | dependency, reason |

One logical operation may use multiple HTTP attempts. When retrying from scratch, `bytesReceived` includes re-downloaded data, whereas `bytesCommitted` counts only the final successful file. Record both figures separately to analyze performance.

## 22. Unit Tests for Copier, Short Reads, and Mid-Stream Failures

### 22.1. InputStream Returning Very Short Reads

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import org.junit.jupiter.api.Test;

@Test
void copiesAllBytesEvenWithShortReads() throws Exception {
    byte[] input = new byte[10_000];
    for (int i = 0; i < input.length; i++) {
        input[i] = (byte) (i % 251);
    }

    ByteArrayInputStream source =
            new ByteArrayInputStream(input) {
                @Override
                public synchronized int read(
                        byte[] b, int offset, int length) {
                    return super.read(b, offset,
                            Math.min(length, 7));
                }
            };

    ByteArrayOutputStream result =
            new ByteArrayOutputStream();

    var copied = BoundedCopier.copy(
            source, result, input.length);

    assertEquals(input.length, copied.bytes());
    assertArrayEquals(input, result.toByteArray());
}
~~~

This test catches bugs such as writing `buffer.length` instead of `n` or assuming a single read always returns all requested bytes. The 10,000-byte array is only for unit tests; tests for hundreds of MiB should generate data in a streaming manner.

### 22.2. Simulated Interrupted Stream

~~~java
import java.io.IOException;
import java.io.InputStream;

InputStream broken = new InputStream() {
    private int delivered;

    @Override
    public int read() throws IOException {
        if (delivered >= 5) {
            throw new IOException(
                    "Simulated connection reset");
        }
        delivered++;
        return 0x41;
    }
};
~~~

Expected: copier throws `IOException`, does not return success. Separate gateway-layer tests must prove that the final file does not appear, temp is cleaned up, HTTP stream/output stream are closed, and metrics record a failure.

### 22.3. Byte Cap Boundaries

| Input length | Max bytes | Expected |
| --- | --- | --- |
| 0 | 0 | Succeeds with empty digest |
| 1 | 0 | Reject |
| 1024 | 1024 | Succeeds |
| 1025 | 1024 | Reject |
| 65536 | 65536 | Succeeds |
| 65537 | 65536 | Reject |
| No Content-Length | 1024 | Still reject when actual >1024 |
| Header declares less than actual body | 1024 | Do not bypass actual cap |
| EOF read before declared length | 1024 | Length mismatch |

Also test an `OutputStream` throwing `IOException` after a few bytes. Just because the upstream sent the full body does not mean the disk writer succeeded.

## 23. HTTP Integration Tests Using an In-Process Test Server

Use MockWebServer, WireMock, or a local `com.sun.net.httpserver.HttpServer` to simulate multi-chunk responses and network conditions.

| Server behavior | Must assert |
| --- | --- |
| 200, 10 MiB body, Content-Length absent | Correct file, bounded memory |
| 200, exact Content-Length | Actual bytes equal header |
| 200, Content-Length > cap | Early reject and close response |
| 200, streaming actual > cap | Reject while reading, do not publish |
| 200, cut socket after 30% | No final file, temp cleaned up |
| 404 returning large HTML | Do not save HTML as report |
| 429 + Retry-After | Backoff within budget |
| 503 then 200 | Bounded retry, publish exactly once |
| 206 when Range not requested | Reject |
| 302 to disallowed host | Do not follow and do not forward credentials |
| Unexpected gzip response | Reject/handle per contract |
| Wrong digest | Do not publish |
| Very slow peer | Read-idle/overall timeout |
| Disk write runs out of space | STORAGE_ERROR, cleanup |
| Two downloads of same file ID | Follow overwrite/locking policy |
| Shutdown during download | Cancel, do not retain file handle |

### 23.1. Checking the Connection Pool After Errors

An integration test should run a successful download, followed by a 404, a byte cap exceedance, and a cancellation; then continue sending further requests with the same client. Observe that active connections and file descriptors do not grow without bound. Closing a stream early may prevent connection reuse, but **not leaking** is the essential requirement.

### 23.2. Testing Byte Integrity

Do not just assert `Files.exists(finalPath)`. Compare SHA-256, byte count, verified response status, and file type if required by the contract, and ensure the final path does not appear before copying completes. If the server sends a truncated business file whose HTTP framing is still “complete”, only a manifest checksum reliably catches the discrepancy.

## 24. Reactor StepVerifier, Cancellation, and Pooled Buffers

### 24.1. Testing Cancellation Propagation

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

@Test
void cancelsUpstreamWhenSubscriberCancels() {
    AtomicBoolean cancelled = new AtomicBoolean();

    Flux<byte[]> source = Flux.<byte[]>never()
            .doOnCancel(() -> cancelled.set(true));

    StepVerifier.create(source)
            .thenCancel()
            .verify();

    assertTrue(cancelled.get());
}
~~~

This simple example demonstrates cancellation of a publisher, not the HTTP connector or file writer. Integration tests for `ReactiveFileGateway` must add:

- Fake HTTP response emitting chunks and then keeping the stream open.
- Caller cancels while the writer is active.
- Connector stops receiving body.
- `usingWhen` invokes cleanup on the `asyncCancel` branch.
- Temp file is deleted **after the file channel has stopped being used**.
- No final path is published.
- No further retries occur after cancellation.
- No pooled `DataBuffer` leaks or double-releases.

### 24.2. Checking Discards and Byte Cap Errors

In the pipeline using `handle`, the buffer causing the cap exceedance is released when rejected; remaining buffers discarded by operators must be cleaned up via `doOnDiscard` per contract. Buffers already handed off to `DataBufferUtils.write(..., Path)` must not be released a second time by the application. Use leak detection in test environments, and do not enable verbose raw-body logging on real data.

### 24.3. Backpressure Integration Test

Have the test server stream large data; throttle writer speed; observe heap memory, direct memory, queues, and active HTTP connections. If memory grows linearly with the full file, look for operators such as `collectList()`, `cache()`, `flatMap` with large prefetch, or an aggregating body decoder.

## 25. Error Classification to Avoid Incorrect Retries

| Error | Outcome | Retry immediately? |
| --- | --- | --- |
| HTTP 404 | NOT_FOUND | No |
| HTTP 401/403 | AUTH_ERROR | Do not retry blindly |
| HTTP 429 | RATE_LIMIT | Possibly per Retry-After and budget |
| HTTP 503 | UPSTREAM_ERROR | Possibly, bounded attempts |
| Read timeout mid-file | PARTIAL_DOWNLOAD | Retry from start or resume per contract |
| DNS/connect failure | TRANSPORT_ERROR | Possibly if deadline remains |
| Actual bytes exceed cap | SIZE_LIMIT | No |
| Checksum mismatch | INTEGRITY_FAILURE | Do not publish; handle per security policy |
| Disk full/permission | STORAGE_FAILURE | Do not immediately retry HTTP |
| Atomic move unsupported | STORAGE_POLICY_FAILURE | Fallback only if permitted |
| Caller cancel | CANCELLED | No |
| Leftover temp after crash | ABANDONED_TEMP | Clean up per TTL |
| Server returns 200 instead of 206 on resume | RANGE_IGNORED | Restart from byte 0, do not append |
| ETag changed across attempts | REPRESENTATION_CHANGED | Delete partial or re-download |

If file writing fails due to full storage, immediately repeating the HTTP request wastes bandwidth and increases overload. Separate **network/upstream**, **integrity/contract**, **caller cancellation**, and **storage** errors.

## 26. Exercise: Downloading Large Reports from Catalog

An application calls `GET /v1/reports/{reportId}/download`:

- Files can range from 2 MiB to 1.5 GiB.
- Some responses omit `Content-Length`.
- Occasionally the server disconnects or returns 429/503.
- Some files have an expected SHA-256 in a trusted manifest.
- Users may cancel; multiple users download concurrently.
- Storage has quotas, and final files are processed by other services.

Design requirements:

1. Accept only `reportId` and build the URI from Catalog configuration; do not accept arbitrary full URLs.
2. Use a shared HTTP client/pool with TLS and redirect policies.
3. Accept 200 for full downloads and 206 only for the resume flow.
4. Create temp files in a private directory or staging object-store key.
5. Copy in chunks and enforce an actual byte cap; do not hold the full body on the heap.
6. Check Content-Type/Encoding/Length per contract.
7. Compute incremental SHA-256 and verify against the trusted manifest.
8. On socket reset, retry from the beginning or resume via Range with ETag/Content-Range validation.
9. On caller cancel, stop the request/writer and clean up temp.
10. Disk full must return `STORAGE_ERROR`, without automatically retrying the request.
11. Publish only after integrity and storage commit.
12. Define an overwrite/deduplication policy when two requests target the same file ID.
13. Record bytes, duration, checksum result, attempts, temp cleanup, and disk failures.
14. Test responses without length, mid-file cuts, redirects, 404 HTML, 503, cancellation, and concurrency.

**Acceptance criteria:** memory does not grow proportionally with file size, no corrupted final file exists, resources are closed promptly, deadlines/quotas are enforced, and bytes/file identity are reconcilable.

## 27. Mistakes to Avoid

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `ofByteArray()` for large files | Heap grows with file size | `ofInputStream()` or streaming writer |
| Using `bodyToMono(byte[].class)` | Aggregates body | `Flux<DataBuffer>` and file writer |
| `collectList()` on all chunks | Memory leak/OOM | Bounded streaming pipeline |
| Not closing body on 404 | Holds connection lease | try-with-resources/releaseBody |
| Returning stream out of exchange callback | Stream lifecycle already ended | Consume inside callback |
| Assuming exchange auto-throws on 4xx/5xx | Writes error HTML as file | Handle status manually |
| Checking only Content-Length | Actual body exceeds cap | Count actual bytes |
| Not validating digest | Wrong file still published | Compare trusted expected hash |
| Writing directly to final path | Downstream sees partial file | Temp + atomic move |
| Using response filename as path | Path traversal/overwrite | Internal ID |
| Double releasing DataBuffer | Corruption/use-after-release | Follow writer ownership |
| Not releasing dropped buffers | Direct memory leak | Proper doOnDiscard/release |
| Blocking disk writes on event loop | Stalls multiple connections | Async writer/bounded worker |
| Setting only connect timeout | Body stream can hang indefinitely | Overall deadline/read-idle |
| Appending 200 to partial | Doubled file/mixed versions | Check 206/Range/validator |
| Not cleaning up on cancel | Leftover temp/file handles | usingWhen/try-with-resources |
| Retrying disk-full like a network error | Futile re-downloads | Classify storage failure |
| Following arbitrary redirects | SSRF/credential leak | Disable/allowlist per hop |

## 28. Production Checklist

1. Is the endpoint built from a trusted upstream and resource ID rather than accepting arbitrary URLs?
2. Are statuses 200/206/304 validated per contract before writing?
3. Is a streaming body used without aggregating all chunks?
4. Is the actual byte cap enforced even when Content-Length is absent or wrong?
5. Do Content-Encoding, Content-Type, and digest apply to the same representation?
6. Are copy buffers, reactive prefetch, and concurrency bounded?
7. Are temp files placed in a private directory and cleaned up on every error/cancel?
8. Is the file published only after EOF, integrity check, and close/commit?
9. Is there a plan for `ATOMIC_MOVE` unsupported / target exists?
10. If crash durability is required, are fsync/storage guarantees in place?
11. Does the expected checksum come from a trusted source without confusing ETag with a digest?
12. Are file paths/filenames, symlinks, archive bombs, and file formats controlled?
13. Are InputStream, OutputStream, HTTP response, and pooled DataBuffers released according to ownership?
14. Does WebClient handle `doOnDiscard` when operators drop buffers?
15. Does blocking disk I/O stay off the Reactor event loop?
16. Are read-idle, connect, overall deadline, and caller cancellation implemented?
17. Do retry-from-start/resume have limits, proper Range/If-Range/206/Content-Range checks?
18. Are disk quotas, pending jobs, file descriptors, and per-tenant limits enforced?
19. Do logs/metrics avoid leaking tokens, URL queries, or raw file data?
20. Are truncated streams, checksums, sizes, 404/503, redirects, cancellation, and disk-full tested?
21. Are there integration tests with production transport and connection pool settings?
22. Is there a cleanup job for orphaned temp files after crashes?

## 29. References

- [Java 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): transport, redirects, timeouts, lifecycle.
- [Java 21 — BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): `ofInputStream`, `ofFile`.
- [Java 21 — BodySubscribers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html): streaming InputStream and close responsibility.
- [Java 21 — Files](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html): temp files, output streams, and atomic move.
- [Spring Framework — REST clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient exchange and status handling.
- [Spring WebFlux — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): streaming and exchangeToMono.
- [Spring 6.1 — DataBufferUtils Javadoc](https://docs.spring.io/spring-framework/docs/6.1.11/javadoc-api/org/springframework/core/io/buffer/DataBufferUtils.html): writer overloads/release.
- [Spring — Data Buffers and Codecs](https://docs.spring.io/spring-framework/reference/core/databuffer-codec.html): pooled buffers and doOnDiscard.
- [Project Reactor — Reference](https://projectreactor.io/docs/core/release/reference/): backpressure, usingWhen, cancellation.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): status, representation, and Range.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): ETag/cache validators.
- [RFC 9530 — Digest Fields](https://www.rfc-editor.org/rfc/rfc9530): Content-Digest and Repr-Digest.

## 30. Key Takeaways

1. **Streaming saves memory only if you do not re-aggregate all chunks.**
2. **Enforce an actual byte limit**; do not rely solely on Content-Length.
3. **JDK `ofInputStream` requires the caller to read or close** the response body on every branch.
4. **`RestClient.exchange` handles status manually** and consumes the response inside the callback.
5. **WebClient `DataBuffer` has an ownership/release contract**, especially on error/cancel/discard.
6. **Write to temp, verify integrity, and atomically publish**, never leaving an incomplete final file.
7. **SHA-256 must be compared against a trusted expected source**; ETag is not by default a checksum.
8. **Deadlines and cancellation apply throughout the read**, not only until headers arrive.
9. **Retry-from-start is simpler than Range resume**; resume requires 206/Content-Range/validator checks and a final hash verification.
10. **Streaming does not replace disk/concurrency quotas**, nor file format and URL protections.
11. **Test failures and cleanup**, not just the HTTP 200 happy path.

A reliable file-downloading HTTP client combines **bounded-memory streaming, byte and time controls, proper resource closure, content verification, and controlled publishing**. By accepting resource IDs instead of arbitrary URLs, processing bodies in chunks, and publishing files only after completion, applications can download large files without sacrificing memory, connections, or business integrity.
