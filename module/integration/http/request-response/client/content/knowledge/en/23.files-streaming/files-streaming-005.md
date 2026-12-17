# Closing Resources, Deleting Temporary Files, and Handling Interrupted Downloads

## 1. Why Do File and Response Body Lifecycles Matter?

This lesson belongs to the **Files and streaming** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. A reliable HTTP client does more than send a request and receive a status code. When uploading/downloading files or reading streaming responses, the application must manage the lifecycle of multiple resources: response body, input/output streams, file channels, pooled buffers, connections, temporary files, and download metadata.

Suppose an application downloads a 2 GB report from a Partner API. The client receives a 200 response, writes 600 MB, and then the network disconnects. If the code gives the target file its final report name immediately, users or other jobs may mistakenly read an incomplete file. If the response stream is not closed, the connection may not be returned to the pool. If temporary files are not deleted, the disk fills up after repeated failures. If the code accumulates the entire body into a byte array, the heap can be exhausted before the download finishes.

**Lesson goal:** publish files only after the data has been downloaded and verified; always release responses, streams, channels, and buffers; clean up temporary files on error/cancellation; and resume only when the protocol allows confirming that the continuation data belongs to the same resource version.

After this lesson, you can:

- Manage response bodies and streams in JDK HttpClient, Spring RestClient, and WebClient.
- Stream files in chunks, enforce actual size limits, and avoid loading whole files onto the heap.
- Write to a temporary file on the same filesystem, verify data, and atomically move to the destination file.
- Handle HTTP errors, mid-body network failures, disk full, timeouts, and caller cancellation.
- Distinguish deleting temporary files from retaining partial downloads for resume.
- Resume safely with Range/If-Range, ETag, and Content-Range when supported by the server.
- Manage pooled DataBuffers in Reactor, avoiding leaks and double releases.
- Design replayable uploads, multipart uploads, and cleanup.
- Test interrupted downloads, truncated responses, mid-stream cancellation, restarts, and disk exhaustion.

**Scope:** Java 17+, JDK HttpClient, Spring Framework 6.x, WebClient/Reactor Netty. Exact APIs should be checked against your project's dependency versions. Code snippets use placeholder paths and hosts; apply your real environment's allowlists, filesystem permissions, TLS, and resource limits.

## 2. Which Resources Must Be Released?

An HTTP download can hold multiple resources simultaneously:

| Resource | Where created/received | When must it be released? |
|---|---|---|
| HTTP response body | BodyHandler or response object | After reading finishes, body is skipped, or error/cancel occurs |
| InputStream | `BodyHandlers.ofInputStream`, `ClientHttpResponse` | After copying finishes or reading stops |
| OutputStream / FileChannel | File API | After writing finishes or an error occurs |
| AsynchronousFileChannel | Reactive file writer | After publisher completes/errors/cancels |
| Pooled DataBuffer | WebClient/Reactor Netty | After buffer has been written/consumed or discarded |
| HTTP connection | Connection pool | When body is consumed/closed or response is released |
| Temporary file | Download/upload workflow | After successful publish, error, cancellation, or retention expiry |
| Sidecar metadata | Resume workflow | On completion, resume cancellation, or metadata expiry |

**Closing the response body is part of connection management.** With connection pooling, if the caller neither consumes nor closes the body, the transport may not reuse the connection properly. A request with a successful status that leaves its body open can still gradually exhaust the pool.

Not every API requires calling `close` on the same object. Some framework callbacks/response handlers manage lifecycle when the callback exits; some streams must be closed directly. Read the contract of the exact API and designate a single clear owner for closing resources.

### 2.1. Three Principles

1. **One clear owner:** identify which method/component owns the response stream, output stream, channel, and temp file.
2. **Cleanup on every exit path:** success, HTTP error, parse/write error, timeout, interruption, and cancellation.
3. **Never publish incomplete data:** a temp file becomes the destination file only after the body completes and required checks pass.

```mermaid
flowchart TD
    A[Receive response] --> B{HTTP status valid?}
    B -->|No| C[Read bounded error body or release]
    C --> Z[Close response / cleanup]
    B -->|Yes| D[Create temporary file]
    D --> E[Stream chunks into temp]
    E --> F{Body complete and valid?}
    F -->|No: error/cancel/oversize| G[Delete temp or retain per resume policy]
    G --> Z
    F -->|Yes| H[Check length/checksum/type]
    H --> I{Validation passes?}
    I -->|No| G
    I -->|Yes| J[Atomic move to destination file]
    J --> K[Mark complete]
    K --> Z
```

## 3. Do Not Read Large Files into Memory

Dangerous approach:

```java
byte[] allBytes = response.bodyToMono(byte[].class).block();
Files.write(target, allBytes);
```

This keeps the entire file on the heap. With large files or many concurrent downloads, memory usage scales with total payload size plus buffer and object overhead. A 500 MB file does not mean only 500 MB of heap; there are also copies, decoding, aggregation, and other requests.

**Streaming** processes chunks incrementally:

```text
network -> response body -> bounded buffer -> file channel
                       chunk by chunk
```

Memory required stays close to the bounded buffer/concurrency rather than total file size. However, streaming does not automatically guarantee bounded resources: you still need limits on concurrent downloads, bytes, time, disk usage, and queues.

### 3.1. Check Content-Length and Count Actual Bytes

`Content-Length` is useful for rejecting oversized files early, but the header may be absent (chunked transfer), wrong, or untrusted. Always count the actual bytes received:

- If `Content-Length` is present and exceeds `maxBytes`, reject before writing.
- While streaming, add `readableByteCount`/bytes read; stop immediately when exceeding the limit.
- After completion, compare actual bytes with expected length if required by the contract.
- For HTTP 206, `Content-Length` is the size of the partial response; the total resource size is in `Content-Range`.
- If content encoding/compression is used, clarify whether the limit applies to wire representation bytes or decompressed bytes; defend against decompression bombs.

Do not trust `Content-Type` or the server-supplied file extension as proof of safe content. For sensitive files, verify magic bytes/signatures, checksums, and business rules.

## 4. JDK HttpClient: Reading InputStream and Closing Explicitly

`BodyHandlers.ofInputStream` allows processing the body as a stream instead of buffering it entirely onto the heap. The client receives the response along with an `InputStream`; the application is responsible for closing the stream after use.

Example of downloading to a temp file, bounding bytes, and publishing only after writing completes:

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.time.Duration;

public final class StreamingDownloader {
    private final HttpClient client;

    public StreamingDownloader(HttpClient client) {
        this.client = client;
    }

    public Path download(
            URI uri, Path target, long maxBytes)
            throws IOException, InterruptedException {

        if (maxBytes <= 0) {
            throw new IllegalArgumentException("maxBytes must be positive");
        }

        Path absoluteTarget = target.toAbsolutePath().normalize();
        Path parent = absoluteTarget.getParent();
        Files.createDirectories(parent);

        Path temp = Files.createTempFile(parent, ".download-", ".part");
        boolean published = false;

        try {
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofMinutes(10))
                    .header("Accept", "application/octet-stream")
                    .GET()
                    .build();

            HttpResponse<InputStream> response = client.send(
                    request, HttpResponse.BodyHandlers.ofInputStream());

            try (InputStream input = response.body()) {
                if (response.statusCode() != 200) {
                    throw new IOException(
                            "Unexpected download status: "
                                    + response.statusCode());
                }

                long declaredLength = response.headers()
                        .firstValueAsLong("Content-Length")
                        .orElse(-1L);

                if (declaredLength > maxBytes) {
                    throw new IOException("Download exceeds size limit");
                }

                long total = 0L;
                byte[] buffer = new byte[64 * 1024];

                try (OutputStream output = Files.newOutputStream(
                        temp,
                        StandardOpenOption.WRITE,
                        StandardOpenOption.TRUNCATE_EXISTING)) {

                    int count;
                    while ((count = input.read(buffer)) != -1) {
                        total += count;
                        if (total > maxBytes) {
                            throw new IOException(
                                    "Download exceeded actual byte limit");
                        }
                        output.write(buffer, 0, count);
                    }
                    output.flush();
                }

                if (declaredLength >= 0 && total != declaredLength) {
                    throw new IOException(
                            "Incomplete body: expected " + declaredLength
                                    + " bytes, received " + total);
                }
            }

            try {
                Files.move(temp, absoluteTarget,
                        StandardCopyOption.ATOMIC_MOVE);
            } catch (AtomicMoveNotSupportedException error) {
                throw new IOException(
                        "Filesystem does not support atomic publication",
                        error);
            }

            published = true;
            return absoluteTarget;
        } finally {
            if (!published) {
                Files.deleteIfExists(temp);
            }
        }
    }
}
```

Key points to understand:

- try-with-resources closes `InputStream` and `OutputStream` even if reading/writing throws an exception.
- HTTP status is checked before accepting the body as a successful file.
- `Content-Length` is only an early check; the loop still counts actual bytes.
- The temp file is placed next to the target to avoid cross-filesystem moves.
- `ATOMIC_MOVE` prevents readers from seeing the destination file in a half-written state. If the filesystem does not support it, the example stops rather than silently publishing non-atomically.
- The example does not overwrite an existing target. If business requirements allow replacement, define it explicitly and verify filesystem semantics when combining `ATOMIC_MOVE` with `REPLACE_EXISTING`.
- `Files.deleteIfExists` in `finally` cleans up temp on failure. If the process is killed or power is lost, `finally` does not run; a janitor mechanism is needed for orphaned files.
- Request timeout does not replace a deadline for the entire stream read duration. Set an overall deadline and a mechanism to cancel/close the stream when exceeded; `InputStream.read` can block and does not provide a general per-read timeout.

### 4.1. Can `BodyHandlers.ofFile` Be Used?

`BodyHandlers.ofFile` writes the body to a file instead of holding it all in memory. This is useful when you want the client to complete body handling before returning the response. However, **do not write directly to the final file path** if the file is valid only after the download completes.

Use a unique temp path, specify explicit `OpenOption`s, check status/headers, and verify the file after the response completes. On an error status, the body handler may still write the error body to the file; you must delete the temp file and not publish it. If you need to choose the body handler based on status, use a custom `BodyHandler`/`BodySubscriber` or receive an `InputStream` as in the example above.

### 4.2. Timeouts and Cancellation While the Stream Is Reading

With a streaming body, the moment headers arrive does not mean the body has finished being read. `HttpRequest.timeout` should not be regarded as an end-to-end deadline for all file processing if the application keeps reading the stream after receiving the response.

A safe design needs:

1. A deadline created before sending the request.
2. Each read iteration checking remaining time or running under a deadline mechanism capable of closing the stream.
3. On caller cancel/interruption/deadline expiry, closing both the input stream and output stream.
4. Deleting temp or retaining the partial file according to an explicit resume policy.
5. Not publishing the file when the body is interrupted mid-stream.

Do not just call `Future.get(timeout)` and leave a blocking task running in the background. If the task is still reading the socket/writing to disk, resources remain occupied. Cancellation must wire through to the stream/transport and cleanup.

## 5. Spring RestClient: Reading the Body Inside a Callback with Clear Lifecycle

With Spring `RestClient`, `exchange(...)` lets you handle `ClientHttpResponse` directly. This is the right option when you need to stream the body to a file, inspect status, and close the stream within the same callback.

Condensed template:

```java
Path downloadWithRestClient(
        RestClient restClient, String fileId, Path temp)
        throws IOException {

    return restClient.get()
            .uri("/files/{id}", fileId)
            .exchange((request, response) -> {
                if (!response.getStatusCode().is2xxSuccessful()) {
                    // Do not treat error body as the destination file.
                    try (InputStream errorBody = response.getBody()) {
                        byte[] smallError = errorBody.readNBytes(4096);
                    }
                    throw new IllegalStateException(
                            "Download failed: " + response.getStatusCode());
                }

                try (InputStream input = response.getBody();
                     OutputStream output = Files.newOutputStream(
                             temp, StandardOpenOption.TRUNCATE_EXISTING,
                             StandardOpenOption.WRITE)) {
                    input.transferTo(output);
                }

                return temp;
            });
}
```

This is a skeleton for a temp file already created by the caller. In production, add byte limits, Content-Length/checksum checks, deadlines, atomic move, and cleanup in `finally`. For untrusted error bodies, read only a small bounded amount for diagnostics or close/release the response per contract.

`exchange` puts the caller in charge of status handling. Do not both read the body inside the callback and attempt to read it again through another extractor. With `retrieve`, status handlers may consume the error body; clearly define which component owns the stream.

## 6. WebClient: DataBuffer Is a Resource with a Lifecycle

`WebClient` returns the body as `Flux<DataBuffer>` when streaming is needed. In Reactor Netty, a `DataBuffer` can wrap pooled/direct memory. If a buffer is retained without releasing it, the application can suffer an off-heap memory leak; if released twice or used after release, memory access errors can occur.

Principles:

- When passing buffers to `DataBufferUtils.write`, wait for writing to complete before releasing buffers.
- If a write API returns the written buffers, release them exactly once after writing.
- Buffers discarded due to cancel/filter/error must be released via an appropriate `doOnDiscard`.
- Do not retain `DataBuffer`s in collections/caches after the pipeline terminates.
- Do not use `DataBufferUtils.join` for large files without a size limit; `join` can aggregate many buffers into one large buffer.
- When writing with an application-opened channel, the application owns it and must close the channel on success/error/cancel.

Skeleton WebClient streaming file download example. Check the `Path` overload of `DataBufferUtils.write` and buffer management against your Spring version; this snippet illustrates ownership: write each buffer, release after write, and clean up temp on every terminal signal.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.atomic.AtomicLong;

import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.core.io.buffer.PooledDataBuffer;
import org.springframework.web.reactive.function.client.WebClient;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

public final class ReactiveFileDownloader {
    private final WebClient webClient;

    public ReactiveFileDownloader(WebClient webClient) {
        this.webClient = webClient;
    }

    public Mono<Path> download(String fileId, Path target, long maxBytes) {
        Path absoluteTarget = target.toAbsolutePath().normalize();
        Path parent = absoluteTarget.getParent();

        return Mono.fromCallable(() -> {
                    Files.createDirectories(parent);
                    return Files.createTempFile(parent, ".download-", ".part");
                })
                .subscribeOn(Schedulers.boundedElastic())
                .flatMap(temp ->
                        webClient.get()
                                .uri("/files/{id}", fileId)
                                .exchangeToMono(response -> {
                                    if (!response.statusCode()
                                            .is2xxSuccessful()) {
                                        return response.releaseBody()
                                                .then(Mono.error(
                                                        new IllegalStateException(
                                                                "Download failed: "
                                                                + response.statusCode())));
                                    }

                                    AtomicLong received = new AtomicLong();

                                    Flux<DataBuffer> boundedBody =
                                            response.bodyToFlux(DataBuffer.class)
                                                    .doOnNext(buffer -> {
                                                        long total = received
                                                                .addAndGet(buffer
                                                                        .readableByteCount());
                                                        if (total > maxBytes) {
                                                            throw new IllegalStateException(
                                                                    "File exceeds size limit");
                                                        }
                                                    })
                                                    .doOnDiscard(
                                                            PooledDataBuffer.class,
                                                            DataBufferUtils::release);

                                    return DataBufferUtils.write(
                                                    boundedBody,
                                                    temp,
                                                    StandardOpenOption.WRITE,
                                                    StandardOpenOption.TRUNCATE_EXISTING)
                                            .doOnNext(DataBufferUtils::release)
                                            .then(Mono.fromCallable(() -> {
                                                if (received.get() == 0) {
                                                    throw new IllegalStateException(
                                                            "Unexpected empty file");
                                                }
                                                return Files.move(
                                                        temp, absoluteTarget,
                                                        StandardCopyOption.ATOMIC_MOVE);
                                            }).subscribeOn(Schedulers.boundedElastic()));
                                })
                                .doFinally(signal -> {
                                    if (signal != reactor.core.publisher.SignalType.ON_COMPLETE) {
                                        Schedulers.boundedElastic().schedule(() -> {
                                            try {
                                                Files.deleteIfExists(temp);
                                            } catch (IOException ignored) {
                                                // Record redacted metric/log.
                                            }
                                        });
                                    }
                                })
                );
    }
}
```

**This is an illustrative skeleton and must be completed before production use:**

- Temp cleanup is needed on write errors, HTTP errors, move errors, and cancellation. `doFinally` in the example schedules best-effort deletion; a strict implementation should use `Mono.usingWhen` with async cleanup for complete/error/cancel and return only after required resource cleanup/closing finishes.
- Check `Content-Length` before streaming if present, count actual bytes as in the example, verify checksum/type after writing, and enforce an overall deadline.
- If using the `Path` write overload, verify channel open/close behavior and buffer ownership in your Spring version. With overloads taking an application-opened channel, close the channel in the cleanup callback.
- `doOnDiscard` handles buffers dropped out of the pipeline; it does not replace releasing buffers already written and emitted.
- Release only once. If a specific version/overload releases buffers automatically, do not add manual releases; check the API contract and test for leaks.
- `Files.move` and file creation/deletion are filesystem I/O; move blocking operations onto an appropriate scheduler, never on the Netty event loop.
- If move is not atomic, do not silently publish a partial file. Define a filesystem-appropriate fallback or report an error.
- Response status is checked before reading the body as a file. For error responses, release/consume the body with bounds.

### 6.1. Asynchronous Cleanup with `usingWhen`

In a reactive pipeline, cleanup needs to run and be awaited on complete, error, or cancel. You can manage the temp path as a resource using `Mono.usingWhen`:

```java
private Mono<Void> deleteTemp(Path temp) {
    return Mono.fromRunnable(() -> {
        try {
            Files.deleteIfExists(temp);
        } catch (IOException error) {
            throw new UncheckedIOException(error);
        }
    }).subscribeOn(Schedulers.boundedElastic()).then();
}

Mono<Path> downloadAndPublish(Path target) {
    Path parent = target.toAbsolutePath().normalize().getParent();

    return Mono.usingWhen(
            Mono.fromCallable(() -> {
                Files.createDirectories(parent);
                return Files.createTempFile(parent, ".download-", ".part");
            }).subscribeOn(Schedulers.boundedElastic()),
            temp -> downloadBodyToTemp(temp)
                    .then(Mono.fromCallable(() -> Files.move(
                            temp, target, StandardCopyOption.ATOMIC_MOVE))
                            .subscribeOn(Schedulers.boundedElastic())),
            this::deleteTemp,
            (temp, error) -> deleteTemp(temp),
            this::deleteTemp
    );
}
```

`downloadBodyToTemp` must complete status checking, byte limiting, buffer writing, and channel closing before the `Mono` completes. On successful publish, the temp path has been moved so the completion cleanup `deleteIfExists` is a no-op. On error/cancel, the cleanup callback runs and the `Mono` waits for cleanup to finish. If cleanup also fails, record redacted metrics/audit logs and preserve the original error per application policy. The example still needs checksum verification, deadlines, and `AtomicMoveNotSupportedException` handling.

### 6.2. Why Not Call `block` in WebFlux?

Calling `block` inside a `WebClient` pipeline can block the event loop. When writing files, use reactive operators and an appropriate scheduler for filesystem I/O; do not turn a reactive stream into a sequence of blocking reads/writes on a Netty thread.

`boundedElastic` is a scheduler bounded according to configuration/version for blocking tasks, not a license to create unbounded queues. Limit download concurrency and total disk/buffer usage.

## 7. Temporary Files and Atomic Publication

A downloaded file should transition through states:

```text
NEW
  -> DOWNLOADING (.part)
  -> DOWNLOADED (body complete)
  -> VALIDATED (size/hash/type pass)
  -> PUBLISHED (atomic move to final name)

Error/cancel:
  DOWNLOADING -> ABORTED -> DELETE
or
  DOWNLOADING -> PAUSED -> RESUMABLE (if valid metadata exists)
```

### 7.1. Why Must Temp Be on the Same Filesystem?

Atomic rename/move is generally guaranteed only within the same filesystem. If temp is in the OS temp directory on another drive while target is on another volume, `ATOMIC_MOVE` can fail. Create temp in **the target directory or a staging directory on the same volume**, restrict read permissions, and prevent users from accessing `.part` files.

### 7.2. Filenames and Path Traversal

Do not use the raw `filename` from `Content-Disposition` as a path. A server might send:

```http
Content-Disposition: attachment; filename="../../../../sensitive.txt"
```

Instead:

- Generate an internal name from a validated resource ID/UUID or an application-chosen name.
- If the original filename must be displayed, parse it properly, stripping `/` and `\` separators, control characters, dot segments, and invalid characters.
- Normalize the path and verify the final path stays under the allowed directory.
- Defend against symlink/path races in directories writable by attackers; use strict directory permissions and appropriate filesystem APIs.
- Do not let tenant A specify a write path inside tenant B's directory.

### 7.3. Permissions and Cleanup

- Only the required service account should have read/write access to the staging directory.
- Temporary files should have minimal permissions and must not be public via a static file server.
- Enforce per-tenant/user and instance-wide quotas; limit concurrent downloads.
- Delete temp on error/cancel and run a janitor to clean up orphaned files after process crashes.
- The janitor should delete only files matching the defined prefix/ownership and older than the TTL; do not delete all `.tmp` files in a shared directory.
- If files contain sensitive data, apply encryption at rest and retention/deletion policies.
- `deleteOnExit` is insufficient for long-running servers: files are deleted only on normal JVM exit and the hook list is bounded.

## 8. Handling Interrupted Downloads: Delete or Keep to Resume?

Not every failed download should be resumed. There are two policies:

| Policy | When appropriate? | Handling |
|---|---|---|
| **Restart from zero** | Small files, server lacks Range/validator support, data changes frequently | Delete `.part`, retry a new download with deadline/backoff |
| **Resume** | Large files, server supports byte ranges and has a stable validator | Keep `.part` with metadata; resume at exact offset and verify same resource version |

If the temp file exists only within request scope and has no durable resume metadata, delete it on error/cancel. **Never keep a partial file and later append bytes without verifying that the resource is still identical.**

### 8.1. `Range` and `If-Range`

An HTTP range request can ask for the remaining portion:

```http
GET /exports/report.bin HTTP/1.1
Host: partner.example.com
Range: bytes=1048576-
If-Range: "strong-etag-v42"
```

If the server supports it and the validator matches, the response is typically:

```http
HTTP/1.1 206 Partial Content
Accept-Ranges: bytes
Content-Range: bytes 1048576-4194303/4194304
ETag: "strong-etag-v42"
Content-Length: 3145728
```

The client must verify:

- Status is `206` for an accepted partial response.
- `Content-Range` starts at the exact offset present in `.part`.
- The validator (preferring strong ETag) matches the saved version.
- Total size is consistent.
- Actual new bytes received match the range length when required by the contract.
- Whole-file or per-part checksum is verified if provided by the server.

**If the server returns 200 to a Range request**, the server may have ignored the range or the validator no longer matches. Do not append the 200 body to the partial file; truncate/restart or handle per contract. If the server returns 416, inspect `Content-Range: bytes */total`; the offset may have exceeded total or partial metadata may be invalid. Do not assume the file is complete solely from 416.

### 8.2. Metadata to Persist for Resume

Example sidecar:

```json
{
  "resourceId": "export-42",
  "strongEtag": "\"strong-etag-v42\"",
  "lastModified": "Wed, 10 Dec 2026 10:00:00 GMT",
  "totalLength": 4194304,
  "bytesPresent": 1048576,
  "partialFile": "report-42.part",
  "createdAt": "2026-12-10T10:00:00Z"
}
```

Metadata must be stored securely and tied to the right tenant/operation. Do not allow the caller to choose the sidecar path. After a restart, check that the actual file size matches `bytesPresent`, metadata has not expired, and the target resource still belongs to the operation. If not, delete and start over.

Strong ETag is preferable to Last-Modified for version checking. `If-Range` with a weak ETag is not a strong byte-identity check; without a reliable validator, restarting from scratch is safer.

### 8.3. When to Delete the Partial File?

- The user cancels the download and does not choose to resume.
- URL/resource/tenant/authorization changes.
- ETag or Last-Modified does not match.
- `Content-Range` is invalid or the server returns a new representation.
- Checksum fails.
- File exceeds quota or metadata is corrupted.
- Partial file exceeds TTL.
- User/session no longer has permission to continue the operation per policy.

If kept, a partial file is still sensitive data. Apply permissions, encryption, retention, quotas, and auditing just like a complete file.

## 9. Streaming Uploads and Closing the Data Source

Large uploads must also avoid `Files.readAllBytes`. With JDK HttpClient, `BodyPublishers.ofFile(path)` creates a publisher from a file:

```java
HttpRequest request = HttpRequest.newBuilder(uploadUri)
        .header("Content-Type", "application/octet-stream")
        .PUT(HttpRequest.BodyPublishers.ofFile(sourceFile))
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
```

Do not modify the source file concurrently while the publisher is reading it. The caller must ensure the source file remains present for the entire upload duration.

With `BodyPublishers.ofInputStream(Supplier<InputStream>)`, the supplier must create a **new stream** for each subscription/send if the request body needs to be replayable. Do not reuse an already-exhausted `InputStream`. For upload retries, ensure the source file is immutable, size/checksum are stable, and the endpoint has an idempotency contract.

### 9.1. Multipart Upload

Spring WebClient can stream files from `FileSystemResource`/an appropriate resource instead of loading the entire file into a byte array. Set limits on total request size, per-part size, part count, and timeouts. Filename, Content-Type, and multipart metadata are all untrusted inputs; the receiving server must validate independently.

After uploading:

- Close the source stream and release resources per owner.
- If the upload fails, decide whether to keep the source for retry or delete the staging copy per contract.
- If the upload is chunked, store the upload session ID and offset/part checksums; do not guess how many bytes the server received when a response is lost.
- A POST that creates an upload session/resource needs an idempotency key or an upload protocol with a session ID so retries do not create duplicate records.

### 9.2. Retrying Uploads Is Not Safe by Default

If the client times out after sending the body, the server may have already received and saved the entire file. Resending may create a duplicate object or process the file twice. Use an upload ID, idempotency key, checksum, and status query API. With resumable uploads, send only the parts the server confirms it has not received; do not rely on how many bytes the client wrote to the socket.

## 10. HTTP Errors and Error Bodies: Read with Bounds, Then Close

When the server returns 4xx/5xx, the body may contain helpful error JSON, or it may be huge or contain sensitive information. Policy:

- Read a small bounded amount if an error code or correlation ID is needed.
- Never save an error body into the destination download file.
- Never log raw bodies, `Authorization`, cookies, or PII.
- Close/release the response body immediately after handling.
- For 3xx, follow redirects per allowlist and do not forward credentials to another host.
- For 401/403, classify authn/authz; never write an error response as a valid file.
- For 429/503, retry only if method/idempotency/deadline permit; close the body before backing off.

An ignored error response that is not closed can render a pooled connection unusable. With streaming clients, you do not always need to drain the whole error body; you can release/cancel the body per the API, provided the transport is cleaned up properly.

## 11. Timeouts, Cancellation, and Ordered Cleanup

A download operation has an overall deadline covering:

```text
queue wait
+ connection acquire
+ DNS/connect/TLS
+ response headers
+ body transfer
+ file flush/close
+ validation/checksum
+ atomic move
```

Set separate connect/response/pool-acquire timeouts to diagnose phases; the overall deadline governs the entire operation. A body stream trickling one byte at a time may not trigger inter-read timeouts yet still exceed the overall deadline.

On cancel or timeout:

1. Stop receiving new chunks and cancel the HTTP exchange/subscription.
2. Close the response body/stream and file channel/output stream.
3. Wait for in-flight writes to finish or handle channel closure per transport.
4. If policy is restart-from-zero: delete `.part` and metadata.
5. If policy is resume: flush/close the file, write consistent metadata, and keep the partial file per TTL.
6. Do not atomic move or mark complete.
7. Record distinct metrics for `cancelled`, `deadline_exceeded`, `body_truncated`, or `disk_error` outcomes.

**Do not delete the file while a writer is still writing to it.** Coordinate cancellation and closing first, and only then clean up. On some operating systems, deleting an open file can fail or have different semantics.

### 11.1. Disk Full and Filesystem Errors

If `OutputStream.write`, `FileChannel.write`, `flush`, or `move` throws `IOException`, do not consider the response complete. Delete temp when possible, retain a redacted error cause, and emit a disk capacity alert. Do not immediately retry onto the same full volume.

Monitor:

- Free bytes and inodes/quotas.
- Total temp bytes and `.part` file count.
- Age of the oldest temp file.
- Write rate and permission errors.
- Concurrent downloads and bytes per tenant.
- Cleanup duration and failed cleanup count.

### 11.2. Process Crashes and the Janitor

`finally` does not run on `kill -9`, host reboots, or power loss. A janitor can scan the dedicated staging directory:

- Process only prefixes/metadata created by the application.
- Delete only files past TTL that have no active lease.
- Never follow symlinks outside the staging directory.
- Do not delete files belonging to active resume operations.
- Record audit logs/metrics for the number of files and bytes cleaned up.
- Rate-limit each scan pass so the janitor itself does not cause an I/O spike.

Do not run a cron job that deletes every `.part` file in a shared directory; it can accidentally delete active files or files belonging to another service.

## 12. Observability and Security for File Streaming

Metrics should separate transfer and cleanup stages:

| Metric | Purpose |
|---|---|
| `http_download_active` | Number of downloads in progress |
| `http_download_bytes_total` | Bytes received |
| `http_download_duration` | Time from request to body complete |
| `http_download_body_truncated_total` | Responses ended early |
| `http_download_validation_failed_total` | Length/hash/type mismatches |
| `http_download_cancelled_total` | Caller cancellations |
| `http_temp_file_bytes` | Total staging storage used |
| `http_temp_file_cleanup_failed_total` | Temp files that failed to delete |
| `http_upload_bytes_total` | Bytes uploaded |
| `http_pool_pending` | Requests waiting for a connection |

Do not use filenames, user IDs, full URLs, high-cardinality tenant IDs, or checksums as metric labels. Traces/logs should use pseudonymized resource references, operation IDs, and outcomes; never record file payloads, signed URLs, tokens, or cookies.

File downloads/uploads require additional controls:

- **Authorization:** the user/tenant is permitted to download the specific resource.
- **Path safety:** filenames and destinations cannot escape the staging directory.
- **Size/quota:** limits on bytes, concurrent transfers, and disk usage.
- **Content validation:** MIME sniffing, magic bytes, checksums, and malware scanning where appropriate.
- **Retention:** explicit lifetimes for temp and completed files.
- **Encryption:** at rest and in transit per sensitivity level.
- **No public temp access:** unverified files must never be served over static routes.

## 13. Testing Interrupted Downloads and Resource Leaks

### 13.1. Server Sends Body and Closes the Connection

Using a local test server:

1. Return status 200 and a `Content-Length` larger than the bytes actually sent.
2. Send part of the body and close the socket.
3. Client must receive an error/truncated body failure.
4. Destination file does not appear or preserves its previous version.
5. Temp file is deleted (or marked resumable per policy).
6. Connection/stream is released; subsequent requests still succeed.

Do not assert only the exception. Assert filesystem state, temp file count, response body closure, and connection pool health.

### 13.2. Testing Cancellation

- Start a slow streaming download.
- Wait for the server to send a few chunks.
- Cancel the caller/Subscription.
- Verify the server sees disconnect/cancel if supported by the transport.
- Verify file writer/channel closes and temp is deleted or kept with metadata per policy.
- Verify no atomic move to the target occurred.
- Send a new request through the same HTTP client and verify the pool is not exhausted.

### 13.3. Testing Limits and Validation

| Scenario | Expected result |
|---|---|
| `Content-Length` larger than `maxBytes` | Rejected before writing a large body |
| `Content-Length` absent but actual bytes exceed limit | Stream stopped, temp cleaned up |
| Body shorter than `Content-Length` | Treated as incomplete, not published |
| Checksum mismatch | Deleted/marked invalid, not published |
| Disk full while writing | Resources closed, best-effort cleanup, disk error metric |
| Atomic move unsupported | Does not silently publish incomplete file |
| HTTP 404/500 | Does not create successful download file; error body released |
| Server returns 200 to Range request | Restart/truncate; do not append to partial |
| 206 `Content-Range` wrong offset | Reject, do not concatenate data |
| ETag changes between attempts | Abort resume and re-download from scratch |
| Caller cancels mid-write | Channel closed, buffers released, cleanup runs |
| Process crash leaves temp behind | Janitor cleans files past TTL, ignores active files |
| `Content-Disposition` contains `../` | Filename sanitized; nothing written outside directory |
| Many concurrent downloads | Memory/disk/concurrency stay within quota |
| Upload timeout after server receives body | Query upload status or retry via upload ID/idempotency contract |

### 13.4. Testing DataBuffer Leaks

With WebClient/Reactor Netty, enable leak detection in appropriate test/debug runs, execute repeated cancel/error download loops, and verify pooled buffers are released. Specifically test:

- Body stream cancelled while buffers are pending write.
- Writer throwing `IOException`.
- Error status before body is consumed.
- Downstream operator filtering/dropping buffers.
- Never releasing the same buffer twice.
- Never retaining buffers past a terminal signal.

Testing a single successful request is insufficient to catch leaks that only accumulate over hundreds of downloads.

## 14. Exercise: Downloading Large Reports with Resume and Cleanup

**Scenario:** Order Service downloads report files from a Partner API. Files can be up to 2 GB; the client uses WebClient or JDK HttpClient. Users can cancel downloads; pods can restart; the Partner supports `Range` and strong ETags. The staging directory has a quota, and the final file may be published only when the checksum matches.

Implement:

1. Use a unique `.part` file in staging on the same filesystem as the target; never write directly to the final file.
2. Stream the body in chunks; no `readAllBytes`/`bodyToMono(byte[])`.
3. Check status, `Content-Length`, max bytes, and count actual bytes.
4. Close the response body, input/output streams, channels, and release `DataBuffer`s per lifecycle.
5. Compute SHA-256 or verify the checksum provided by the Partner.
6. Atomically move only after the body completes and size/hash/type checks pass.
7. On caller cancel or network error, delete partial per policy or save a sidecar with resource ID, strong ETag, total length, and offset.
8. Resume using `Range` + `If-Range`; append only when 206, offset, ETag, and `Content-Range` match.
9. If the server returns 200, ETag changes, or `Content-Range` is wrong, restart safely; never stitch bytes from different versions.
10. Run a janitor to clean temp files past TTL while skipping files with active leases.
11. Bound concurrency, per-tenant disk quota, transfer deadline, and retry rate.
12. Test mid-body response drops, cancellation, disk full, pod restarts, checksum mismatches, Range 200/206/416, and upload timeouts.

**Acceptance criteria:** No incomplete file is ever published; responses/streams/channels/buffers are released; temp files are deleted or retained with explicit resume metadata; resume never mixes two resource versions; memory, disk, and concurrency are bounded.

## 15. Common Mistakes

- **Using `bodyToMono(byte[])` for large files.** Accumulates the entire file on the heap, risking OOM.
- **Writing directly to the final filename.** Readers can see a partial file.
- **Checking only `Content-Length`.** The header may be missing/wrong; actual bytes must be counted.
- **Closing output but forgetting response `InputStream`.** Connections may not be returned to the pool.
- **Reading an error status and dropping the body without releasing it.** Can exhaust the connection pool.
- **Using `DataBuffer` without releasing it.** Leaks pooled memory.
- **Releasing `DataBuffer` twice.** Can trigger errors accessing already-freed pooled buffers.
- **Using `DataBufferUtils.join` for very large files.** Buffers the body in memory.
- **Assuming request timeout bounds the entire stream read time.** Deadlines and cancellation are needed for body consumption.
- **Using `finally` for cleanup while ignoring cancellation/crashes.** Reactive cleanup and a janitor are needed.
- **Deleting temp while a writer is still active.** Races between file I/O and cleanup.
- **Appending a Range response without checking ETag/`Content-Range`.** Can stitch bytes from two different versions.
- **Server returns 200 yet still appending to partial.** Corrupts the file; must restart/truncate.
- **Using `filename` from `Content-Disposition` as a path.** Risk of path traversal.
- **Using `deleteOnExit` as a server cleanup strategy.** Unsuitable for long-lived processes and crashes.
- **Retrying an upload after timeout without upload ID/idempotency.** Can create duplicate objects or side effects.
- **Using an unbounded download queue/pool.** Can exhaust disk, buffers, and connections across concurrent files.

## 16. Key Takeaways and Self-Check Questions

**Key takeaway:** A file is complete only when the response body has ended, byte count/checksum/type are verified, and the file is published. Every stream, response, channel, and pooled buffer must have an owner closing/releasing it on success, error, and cancellation. A temporary file is the safety boundary between **data in flight** and **data ready for users**. Resume is safe only when the server supports ranges and the client verifies the validator and offset of the same resource version.

**Self-check:**

1. Why does HTTP 200 not prove that a file download finished?
2. Why must actual bytes be counted even when `Content-Length` is present?
3. If `BodyHandlers.ofInputStream` returns headers and then the body disconnects, who closes the stream and handles the temp file?
4. Why should atomic move happen after checksum validation?
5. When WebClient uses pooled `DataBuffer`s, when should you release and when is `doOnDiscard` needed?
6. If the server returns 200 to a Range request, should the client append or restart?
7. If ETag changes between two download attempts, what can happen if you still append bytes?
8. Why is `finally` insufficient to clean up files after a process crash?
9. When an upload times out, why are an upload ID/idempotency needed instead of blindly resending POST?
10. How do you prove that cancellation leaves no lingering connections, channels, or temp files?
