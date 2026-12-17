# Buffering and Streaming Across Every Client, Converter, or Codec

A Java application downloads a 2 GB report from a partner API. Even though HTTP transmits data in many small packets, calling `body(byte[].class)` or `BodyHandlers.ofByteArray()` can still aggregate **the entire body** onto the heap. With 20 concurrent requests, the backing byte arrays alone can reach 40 GB. Another team switched to `WebClient.bodyToFlux(DataBuffer.class)` yet called `collectList()`; memory still grew with file size. Another team used Spring `RestClient` and returned an `InputStream` out of the `exchange(...)` callback; the response was closed before the caller could read it.

This lesson belongs to the `Files and streaming` chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module. The goal is to understand **buffering and streaming at every layer** of JDK HttpClient (Java 21), Spring Framework 6.1 / Spring Boot 3.3 `RestClient`, `RestTemplate`, `WebClient`/Reactor Netty, Apache HttpClient 5, message converters, and codecs. The examples connect with URI design, headers, methods, responses, timeouts, retries, TLS/proxies, connection management, observability, and testing abnormal network conditions.

**Core thesis:** You cannot conclude an HTTP exchange is “streaming” merely because HTTP/1.1 has `Transfer-Encoding: chunked`, HTTP/2 uses DATA frames, code returns a `Flux`, or a client supplies an `InputStream`. **Any single layer** — business code, serializer, interceptor, converter, codec, or sink — can still accumulate the entire body.

## 1. Distinguishing Buffering, Streaming, and Chunking

**Buffering** means holding an amount of data in memory or temporary storage before processing further. Buffering can be bounded (64 KiB), fixed-size per record, or **unbounded across the whole body**.

**Streaming** means processing data incrementally before the entire content has been received or produced. A proper streaming pipeline typically uses **bounded memory** and ensures the producer does not overrun the consumer uncontrollably.

**Chunking/framing** is how the transport protocol splits bytes on the wire; it does not by itself decide whether the application accumulates data on the heap.

```text
A. Application buffers entire body:
Socket -> multiple network chunks -> String/byte[1 GiB] -> Files.write(...)

B. Streaming file by chunks:
Socket -> [64 KiB] -> File
       -> [64 KiB] -> File
       -> ... -> EOF

C. Stream then re-aggregate:
Socket -> Flux<DataBuffer> -> collectList()/join() -> Huge heap

D. Streaming records:
Socket -> NDJSON decoder -> Record 1 -> process
                         -> Record 2 -> process
                         -> ...
```

Buffering **is not always wrong**: a few-KiB JSON DTO is usually easy to handle and fits `bodyToMono(MyDto.class)`. Streaming **is not always simple**: it requires closing streams, cleaning up incomplete files, cancellation, deadlines, backpressure, and checksums.

### 1.1. Bounded Streaming Still Uses Buffers

Even when streaming, the kernel socket, TLS records, HTTP parser, decoder, file channel, and application all have buffers. The goal is not **zero bytes of buffering**, but **avoiding storing $O(\text{totalBodySize})$ bytes in RAM**.

Rough estimate:

\[
M_{\text{peak}} \approx C(B_{\text{transport}}+B_{\text{codec}}+B_{\text{application}})+M_{\text{other}}
\]

where \(C\) is the number of concurrent requests. If a 100 MiB file is materialized into `byte[]` across 50 requests, the application holds around **5,000 MiB**, excluding copies in codecs, logging, and GC. Streaming with 64 KiB per operation has a completely different memory profile, though direct-memory allocations and queues still must be controlled.

### 1.2. HTTP with `Content-Length` Can Still Stream

| Mechanism | Meaning | Proves application streaming? |
|---|---|---|
| `Content-Length: 104857600` | Representation/body size per HTTP semantics | **No** |
| HTTP/1.1 `Transfer-Encoding: chunked` | Framing body into chunks when length is unknown ahead of time | **No** |
| HTTP/2 DATA frames | Splits body into frames with flow control | **No** |
| TLS records | Encrypted byte encapsulation | **No** |
| `Flux<DataBuffer>` | Publisher emitting buffers | Only if downstream does not aggregate them |
| `InputStream` | Interface for reading bytes incrementally | Only while lifecycle stays open, with no full-buffering wrapper |

**Do not manually set `Content-Length=0`** when the size is unknown. Let the transport choose appropriate framing per HTTP version. HTTP/2 does not use HTTP/1.1-style chunked transfer coding.

## 2. Streaming Must Be Verified End-to-End

```mermaid
flowchart TD
    A["Source file / DTO / Publisher"] --> B["Application: build request body"]
    B --> C["HttpMessageConverter / Encoder"]
    C --> D["Interceptors / logging / filters"]
    D --> E["RequestFactory / JDK / Apache / Reactor"]
    E --> F["HTTP + TLS + TCP + proxy"]
    F --> G["Upstream server"]
    G --> H["Response HTTP transport"]
    H --> I["BodyHandler / Converter / Decoder"]
    I --> J["Sink: byte[], DTO, stream, file, queue"]
```

| Layer | Full-body buffering example | Streaming approach |
|---|---|---|
| Business source | `Files.readAllBytes(path)` | `Files.newInputStream(path)` or file publisher |
| JSON serialization | `writeValueAsString(hugeObject)` | Encode per item/record when contract allows |
| Spring converter | Convert body to `byte[]`/String | Callback/Resource with proper streaming |
| Request interceptor | Capture entire request to log | Log metadata and a bounded prefix |
| Request factory wrapper | `BufferingClientHttpRequestFactory` | Factory that does not force full-body buffering |
| JDK response handler | `ofByteArray()/ofString()` | `ofInputStream()/ofFile()/ofPublisher()` |
| WebClient decoder | `bodyToMono(String.class)` | `bodyToFlux(DataBuffer.class)` |
| Reactive operator | `collectList()/join()` | Bounded consumer, write-to-file |
| Business sink | `new ByteArrayOutputStream()` for GB files | Temporary file + size limit |

Any single layer can introduce an unintended copy even if every other layer streams. Therefore, measure memory, bytes received over time, and resource release via integration tests.

## 3. When to Buffer, When to Stream?

| Use case | Starting choice | What to check |
|---|---|---|
| 3 KiB config JSON | Buffer/DTO | Status, `Content-Type`, and max error body |
| 100–500 KiB JSON | Normal decoder | Codec max memory and schema |
| 2 GiB PDF | Stream to temp file | File size, disk quota, digest, deadline |
| 120 MiB multipart upload | `FileSystemResource` or file publisher | Converter/transport and repeatability |
| Single 200 MiB JSON object | Avoid materializing whole object if possible | Change contract to pagination/NDJSON |
| Millions of NDJSON records | Decode per record | Max record size, backlog, checkpoint |
| Multi-hour SSE stream | Flux of events | Reconnect/heartbeat/cancel |
| Multi-MB 4xx HTML error body | Status + bounded snippet | Never log the entire body |
| Gzip compressed then decoded | Can stream decode | Cap decoded bytes / compression ratio |

The goal is **memory bounded proportionally to concurrency**, not raising heap and `maxInMemorySize` to match the largest possible file.

## 4. JDK HttpClient (Java 21): `BodyHandlers` Determine How the Body Is Received

JDK HttpClient separates `HttpRequest.BodyPublisher` for sending and `HttpResponse.BodyHandler`/`BodySubscriber` for receiving.

| BodyHandler | Return type | Buffering level |
|---|---|---|
| `BodyHandlers.ofString()` | `String` | Entire body read/decoded before `send()` returns |
| `BodyHandlers.ofByteArray()` | `byte[]` | Entire body onto heap |
| `BodyHandlers.ofInputStream()` | `InputStream` | Returns response once headers finish; body still arriving |
| `BodyHandlers.ofFile(path)` | `Path` | Writes body to file without requiring full `byte[]` |
| `BodyHandlers.ofLines()` | `Stream<String>` | Reads lines on demand; stream must be closed |
| `BodyHandlers.ofPublisher()` | `Flow.Publisher<List<ByteBuffer>>` | Flow streaming; must subscribe and manage demand |
| Custom `BodyHandler` | Custom | Can choose subscriber based on status/headers |

**Key point:** with `ofInputStream()`, the HTTP response can be returned **after headers complete** while the body **has not yet fully arrived**. Timing measured around `send()` in this case is not the total download time.

### 4.1. Anti-Pattern: Loading a Large File into `byte[]`

```java
HttpResponse<byte[]> response = client.send(
        request, HttpResponse.BodyHandlers.ofByteArray());

Files.write(finalPath, response.body());
```

This pattern is simple to read but lacks bounded-memory behavior with respect to file size. With untrusted files or servers, it can also cause memory exhaustion if no size limit exists.

### 4.2. Bounded Streaming Download and Temp File

The Java 21 pattern below checks status, limits bytes, closes the body, and never publishes the file until EOF is reached and the move completes.

```java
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
import java.time.Duration;

public final class DownloadGateway {
    private static final int CHUNK = 64 * 1024;
    private static final long MAX_BYTES = 2L * 1024 * 1024 * 1024;
    private final HttpClient client;

    public DownloadGateway(HttpClient client) {
        this.client = client;
    }

    public long download(URI trustedUri, Path finalPath)
            throws IOException, InterruptedException {

        Path part = Files.createTempFile(
                finalPath.getParent(), ".report-", ".part");
        boolean published = false;
        try {
            HttpRequest request = HttpRequest.newBuilder(trustedUri)
                    .timeout(Duration.ofMinutes(10))
                    .header("Accept", "application/octet-stream")
                    .GET().build();

            HttpResponse<InputStream> response = client.send(
                    request, HttpResponse.BodyHandlers.ofInputStream());

            try (InputStream in = response.body()) {
                if (response.statusCode() != 200) {
                    throw new IOException(
                            "Unexpected HTTP " + response.statusCode());
                }

                long total = 0;
                byte[] buffer = new byte[CHUNK];

                try (OutputStream out = Files.newOutputStream(part)) {
                    int read;
                    while ((read = in.read(buffer)) != -1) {
                        if (total > MAX_BYTES - read) {
                            throw new IOException(
                                    "Report exceeds max size");
                        }
                        out.write(buffer, 0, read);
                        total += read;
                    }
                }

                // Production: verify digest, expected Content-Length,
                // Content-Type and allowed file magic before publish.
                Files.move(part, finalPath,
                        StandardCopyOption.ATOMIC_MOVE);
                published = true;
                return total;
            }
        } finally {
            if (!published) {
                Files.deleteIfExists(part);
            }
        }
    }
}
```

What must be added for production use:

- `trustedUri` must match a scheme/host/port allowlist; never let callers choose arbitrary URLs and never follow redirects to untrusted hosts.
- `finalPath` must belong to an approved directory with verified write permissions; never take raw filenames from `Content-Disposition`.
- `ATOMIC_MOVE` may not be supported by the filesystem. The sample intentionally fails if unsupported to avoid publishing an uncommitted file; any fallback must have an explicit policy.
- Check expected `Content-Length` if present, digest/checksum, MIME/magic bytes, and handle status 206/redirects per contract.
- `HttpRequest.timeout` does not replace an overall deadline covering the entire stream-read/disk-write duration.
- `InputStream.read` can fail mid-body or complete with fewer bytes than `Content-Length`; do not treat EOF alone as sufficient when the contract includes length/digest.
- If the download is cancelled, close the stream and clean up the partial file. The sample's `finally` ensures `.part` cleanup on failure.

### 4.3. Closing the Stream to Return Resources to the Transport

Java 21 Javadoc requires that with `BodyHandlers.ofInputStream()`, the caller **read to EOF or close the `InputStream`** if not reading further so HTTP exchange resources are released.

```java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    if (response.statusCode() != 200) {
        throw new IOException("Status " + response.statusCode());
    }
    body.transferTo(outputStream);
}
```

`outputStream` is owned by the caller; `transferTo` enforces no max bytes and may be unsafe for untrusted files without an added cap.

### 4.4. `BodyHandlers.ofFile` Must Also Check Status

```java
HttpResponse<Path> response = client.send(
        request, HttpResponse.BodyHandlers.ofFile(tempPath));

if (response.statusCode() != 200) {
    Files.deleteIfExists(tempPath);
    throw new IOException("Unexpected HTTP " + response.statusCode());
}
```

Predefined `BodyHandler`s **do not automatically check HTTP status**. If the API returns 404 with HTML, `ofFile(tempPath)` can write the error content into the file. Never publish it as a successful PDF merely because `send()` returned a `Path`.

When an early decision based on status/headers is required, use a custom `BodyHandler` or `ofInputStream()` to inspect headers before writing.

## 5. JDK HttpClient: `BodyPublishers` and Request Replayability

| BodyPublisher | Source | Risk |
|---|---|---|
| `ofString(...)` | Already-built string | Buffers String in application |
| `ofByteArray(...)` | Existing byte array | Buffers whole body |
| `ofFile(path)` | File | Source must exist and stay stable across attempts |
| `ofInputStream(supplier)` | Supplier opening a stream | Must return a fresh stream whenever supplier is invoked |
| `fromPublisher(...)` | `Flow.Publisher<ByteBuffer>` | Backpressure, length, cancellation |
| `concat(...)` | Concatenates multiple publishers | Repeatability and framing when used for multipart |

Example raw file upload (not multipart):

```java
Path source = Path.of("/approved/files/upload.bin");

HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://files.example.com/v1/blobs/r1"))
        .timeout(Duration.ofMinutes(5))
        .header("Content-Type", "application/octet-stream")
        .PUT(HttpRequest.BodyPublishers.ofFile(source))
        .build();

HttpResponse<Void> result = client.send(
        request, HttpResponse.BodyHandlers.discarding());

if (result.statusCode() < 200 || result.statusCode() >= 300) {
    throw new IOException("Upload HTTP " + result.statusCode());
}
```

No `Files.readAllBytes(source)` is needed. However, you must ensure the file remains immutable while sending, enforce a deadline, and align HTTP method/idempotency and response handling with the contract.

Example opening a fresh `InputStream` per invocation:

```java
HttpRequest.BodyPublisher body =
        HttpRequest.BodyPublishers.ofInputStream(() -> {
            try {
                return Files.newInputStream(source);
            } catch (IOException ex) {
                throw new UncheckedIOException(ex);
            }
        });
```

Never return the same exhausted `InputStream` across attempts. **Being able to reopen the file does not mean `POST` is safe to retry**: the server may already have saved the data from the prior attempt, leaving the remote outcome unknown when a response is lost. Use an idempotency key, upload session, or API reconciliation.

## 6. Spring Framework 6.1: Converters, Factories, and Interceptors

In Spring `RestClient`/`RestTemplate`:

- `ClientHttpRequestFactory` governs request/connection transport.
- `HttpMessageConverter` serializes/deserializes Java objects, `Resource`, `String`, and `byte[]`.
- `ClientHttpRequestInterceptor` adds logging/auth/metrics and **may buffer/copy the body**.
- Business code selects the return representation: DTO, `byte[]`, `Resource`, stream, or file.
- The underlying Apache HC5 or JDK client still maintains its own connection pool and timeouts.

Spring Framework **6.1** deprecated `setBufferRequestBody(boolean)` on `SimpleClientHttpRequestFactory` and `HttpComponentsClientHttpRequestFactory`: the Javadoc states request bodies **are not buffered by those factories**, equivalent to `false`.

**Do not generalize this to mean every request streams end-to-end.** A `byte[]` already materialized before the factory still consumes heap, converters can build large bodies, and wrappers can still buffer.

### 6.1. `BufferingClientHttpRequestFactory` Is a Separate Wrapper

`BufferingClientHttpRequestFactory` in Spring 6.1 intentionally **buffers all outgoing and incoming streams in memory**, enabling the response body to be read multiple times.

```java
ClientHttpRequestFactory base =
        new HttpComponentsClientHttpRequestFactory(apacheClient);

ClientHttpRequestFactory buffered =
        new BufferingClientHttpRequestFactory(base);

RestClient client = RestClient.builder()
        .requestFactory(buffered)
        .build();
```

With multi-GB downloads, this can be the direct cause of OOM. Distinguish clearly: the HC5 factory itself does not buffer request bodies per the legacy property, yet the **`BufferingClientHttpRequestFactory` wrapper** still buffers.

### 6.2. `HttpMessageConverter` Can Change Memory Characteristics

| Converter / data type | Common behavior | Recommendation |
|---|---|---|
| `byte[].class` | Holds whole body on heap | Only for small, bounded responses |
| `String.class` | Decodes entire text body | Do not use for large binary files |
| Jackson DTO/List | Materializes object graph | Paginate or use NDJSON if too large |
| `ResourceHttpMessageConverter` | Reads/writes `Resource` | Check subtype and lifecycle |
| `FileSystemResource` | Re-openable file source | Better than large `byte[]` for uploads |
| `InputStreamResource` | One-shot stream | Beware repeatability and content length |
| Custom converter | Depends on code | Check for `ByteArrayOutputStream`/`readAllBytes` |

Buffering inside a converter differs from **buffering in network transport**; measure each layer to pinpoint where memory grows.

## 7. `RestClient`: Downloading Inside the `exchange` Callback

Spring Framework 6.1 `RestClient.RequestHeadersSpec.exchange(...)` lets you process the response inside a callback. Per Javadoc, the default `exchange(ExchangeFunction)` **closes the response after the callback completes**.

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import org.springframework.web.client.RestClient;

public final class ReportRestGateway {
    private final RestClient client;

    public ReportRestGateway(RestClient client) {
        this.client = client;
    }

    public Path download(String id, Path temporary) {
        return client.get()
                .uri("/v1/reports/{id}/content", id)
                .exchange((request, response) -> {
                    if (!response.getStatusCode().is2xxSuccessful()) {
                        throw new java.io.IOException(
                                "Report HTTP " +
                                response.getStatusCode().value());
                    }
                    Files.copy(response.getBody(), temporary,
                            StandardCopyOption.REPLACE_EXISTING);
                    return temporary;
                });
    }
}
```

This streams into a file inside the callback, though production code must add byte caps, Content-Length/checksum verification, partial file cleanup, path policies, and atomic commit.

**Incorrect lifecycle:**

```java
InputStream leaked = client.get()
        .uri("/v1/reports/r1")
        .exchange((request, response) -> response.getBody());

// The callback has ended; RestClient may have closed the response,
// so this InputStream must not be assumed safe to use.
```

Do not treat `retrieve().body(Resource.class)` as a guarantee that a stream remains usable arbitrarily after the HTTP exchange: behavior and lifecycle depend on the converter and `Resource` subtype. Use the callback or an abstraction that actively owns the response.

### 7.1. `exchange` Differs from `retrieve` Status Mapping

`exchange(...)` delegates response status handling to the callback, so it **does not automatically apply the same flow as `retrieve().onStatus(...)`**. You must handle status, `Content-Type`, and bounded error bodies manually; never save a 404 response as a report file.

## 8. `RestClient` Streaming Upload via `OutputStream` Writer Callback

Spring Framework 6.1 includes the `RestClient.RequestBodySpec.body(StreamingHttpOutputMessage.Body)` overload, taking a callback that writes bytes to an `OutputStream`.

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import org.springframework.http.MediaType;
import org.springframework.http.StreamingHttpOutputMessage;

Path file = Path.of("/approved/uploads/invoice.pdf");
long length = Files.size(file);

restClient.put()
        .uri("/v1/blobs/{id}", "invoice-123")
        .contentType(MediaType.APPLICATION_OCTET_STREAM)
        .contentLength(length)
        .body((StreamingHttpOutputMessage.Body) out -> {
            try (InputStream in = Files.newInputStream(file)) {
                in.transferTo(out);
            }
        })
        .retrieve()
        .toBodilessEntity();
```

Notes:

1. Business code does not allocate a full-file `byte[]`; the callback reads incrementally from disk.
2. Converters, factories, wrappers, or interceptors can still alter streaming, so verify on the real transport.
3. `contentLength(length)` is accurate only if the file does not change between measuring and sending.
4. If size is unknown, do not set a fake `Content-Length`; let the transport frame it.
5. The callback may be invoked again if the request is replayed; the source must be replayable and **the operation must be idempotent** if retries are enabled.
6. `transferTo` sets no max byte limit; enforce file size/source contracts.
7. On HTTP error, `retrieve()` handles status per configured handlers; do not assume error response bodies are always tiny.

## 9. `RestTemplate`: `execute`/`ResponseExtractor` for Legacy Code

`RestTemplate` still supports low-level streaming via callbacks:

```java
import java.net.URI;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import org.springframework.http.HttpMethod;

Path result = restTemplate.execute(
        URI.create("https://reports.example.com/v1/reports/r1"),
        HttpMethod.GET,
        null,
        response -> {
            Files.copy(response.getBody(), temporary,
                    StandardCopyOption.REPLACE_EXISTING);
            return temporary;
        });
```

Spring owns the response lifecycle around `execute(...)`. Conversely, `getForObject(url, byte[].class)` materializes the entire body. For large responses, consume bytes inside `ResponseExtractor`, never returning an `InputStream` out of the closed scope.

In production, configure an HTTP error handler, temp file cleanup, max bytes, checksum, path policy, and transport timeouts.

## 10. `WebClient`/Reactor Netty: `Flux` Can Stream or Aggregate

Spring `WebClient` uses `HttpMessageReader`, `Decoder`, and Reactor publishers, enabling asynchronous processing of bytes or records. However, the requested return type dictates buffering.

| WebClient API | Result | Memory behavior to watch |
|---|---|---|
| `bodyToMono(String.class)` | Single `String` | Accumulates entire body or single value |
| `bodyToMono(byte[].class)` | Single byte array | Accumulates entire body |
| `bodyToMono(MyDto.class)` | JSON DTO | Must decode object; may buffer whole JSON value |
| `bodyToMono(List<MyDto>)` | List | Materializes large object graph |
| `bodyToFlux(DataBuffer.class)` | Flux of bytes | Streams buffers; requires ownership management |
| `bodyToFlux(MyDto.class)` | Flux of DTOs | Can emit per element; decoder still buffers per element |
| `bodyToFlux(DataBuffer).collectList()` | List of buffers | **Re-aggregates entire response in application** |
| `bodyToFlux(MyDto).collectList()` | List of DTOs | Loses per-record streaming benefit |
| `DataBufferUtils.join(flux)` | Single combined buffer | Aggregates; requires max count and proper release |

**Never assume `Flux` = $O(1)$ memory.** A `Flux` can emit millions of records while the application calls `collectList()` and pins everything on the heap. Moreover, pipelines can prefetch, cache, or reorder in downstream operators.

### 10.1. `maxInMemorySize` and `DataBufferLimitException`

In Spring Framework 6.1, many default `WebClient` codecs cap buffering at roughly **256 KiB (262,144 bytes)** when buffering is required. With Jackson decoders, the limit may apply to a single full JSON value or a top-level element in a JSON stream, not necessarily to every HTTP response as a whole.

When exceeded, the application may encounter:

```text
org.springframework.core.io.buffer.DataBufferLimitException:
Exceeded limit on max bytes to buffer
```

This is a **local codec buffering error**, not an upstream HTTP 413.

Example configuration:

```java
WebClient client = WebClient.builder()
        .baseUrl("https://inventory.example.com")
        .codecs(configurer -> configurer.defaultCodecs()
                .maxInMemorySize(2 * 1024 * 1024))
        .build();
```

Raising it to 2 MiB may be reasonable if business logic needs a valid 1 MiB JSON object, yet raising it to 2 GiB to receive large files is usually wrong. Choose `Flux<DataBuffer>` or a file sink when the contract allows.

**Codec limits do not replace max file bytes, disk quotas, or business deadlines.** A `Flux<DataBuffer>` can stream terabytes if you do not enforce your own cap.

## 11. `WebClient` File Download with `DataBufferUtils.write(Path)`

Spring Framework 6.1 provides `DataBufferUtils.write(Publisher<DataBuffer>, Path, OpenOption...)` returning `Mono<Void>` to signal completion or failure of the file write.

Example:

```java
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public final class ReactiveReportGateway {
    private final WebClient client;

    public ReactiveReportGateway(WebClient client) {
        this.client = client;
    }

    public Mono<Path> download(String id, Path temporary) {
        return client.get()
                .uri("/v1/reports/{id}/content", id)
                .exchangeToMono(response -> {
                    if (!response.statusCode().is2xxSuccessful()) {
                        int status = response.statusCode().value();
                        return response.releaseBody()
                                .then(Mono.error(
                                    new IllegalStateException(
                                        "Report HTTP " + status)));
                    }

                    Flux<DataBuffer> source =
                            response.bodyToFlux(DataBuffer.class);

                    return DataBufferUtils.write(
                            source, temporary,
                            StandardOpenOption.CREATE,
                            StandardOpenOption.TRUNCATE_EXISTING,
                            StandardOpenOption.WRITE)
                            .thenReturn(temporary);
                });
    }
}
```

This template illustrates only **buffer-based transfer**, not a complete production file downloader:

1. `temporary` must reside in a trusted directory with a validated filename.
2. `2xx` statuses include `206 Partial Content`. Handle 200 vs. 206 distinctly per contract.
3. `response.releaseBody()` is appropriate when discarding unused error bodies so open error streams do not leak connections.
4. Cap **total bytes received** and verify `Content-Type`, `Content-Length`, and checksum.
5. If the pipeline errors or cancels, the `.part` file may contain incomplete bytes; **delete or mark invalid** before publishing.
6. Rename/move to the final path **only after the stream completes and validates**.
7. Avoid heavy blocking file operations on the Reactor Netty event loop; use async file APIs or `boundedElastic` for blocking portions.
8. Test response header/body mismatches, gzip bombs, slow downstreams, and socket resets.

### 11.1. Buffer Lifecycle: Read the Exact Overload

Reactor Netty may use reference-counted `PooledDataBuffer` instances. If custom code retains a `DataBuffer` without releasing it properly, it causes a **direct memory leak**. If released before downstream finishes using it, reference-count errors occur.

Per Spring 6.1 Javadoc:

| `DataBufferUtils` method | Return type | What to remember |
|---|---|---|
| `write(source, Path, options...)` | `Mono<Void>` | File-destination API; check ownership per overload |
| `write(source, OutputStream)` | `Flux<DataBuffer>` | Does not close `OutputStream` or release source buffers |
| `write(source, WritableByteChannel)` | `Flux<DataBuffer>` | Does not close channel or release source buffers |
| `read(Path, factory, bufferSize)` | `Flux<DataBuffer>` | Closes channel when `Flux` terminates |
| `readInputStream(supplier, factory, size)` | `Flux<DataBuffer>` | Closes input stream when `Flux` terminates |
| `join(buffers, maxBytes)` | `Mono<DataBuffer>` | Joins buffers up to a limit; manage returned buffer's ownership |
| `release(buffer)` | `boolean` | Releases pooled/closeable buffer per contract |

**Do not release mechanically in every operator.** Spring codecs and file writers may assume ownership; double-releasing is also dangerous. When using `write(OutputStream)` manually, the caller must both close the `OutputStream` and release emitted buffers at the right moment.

```java
Flux<DataBuffer> writeResults =
        DataBufferUtils.write(source, outputStream);

// Nothing is written yet until the Flux is subscribed to.
// The OutputStream overload does not close the stream or
// automatically release the source DataBuffers.
```

For normal file outputs, the `Path` overload is more convenient, though cancellation/error cleanup must still be tested.

## 12. `WebClient` Upload from File and `Flux<DataBuffer>`

To upload a raw file via `WebClient`:

```java
import java.nio.file.Path;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.BodyInserters;
import reactor.core.publisher.Mono;

public Mono<Void> upload(Path file) {
    return webClient.put()
            .uri("/v1/blobs/{id}", "blob-123")
            .contentType(MediaType.APPLICATION_OCTET_STREAM)
            .body(BodyInserters.fromResource(
                    new FileSystemResource(file)))
            .retrieve()
            .toBodilessEntity()
            .then();
}
```

This path avoids forcing the business layer to create a full-file `byte[]`. Zero-copy is possible only in specific transports/connectors and configurations (e.g., TLS or transforms can preclude zero-copy); **never promise that every `FileSystemResource` upload is zero-copy**.

When a byte publisher from a file is needed:

```java
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.core.io.buffer.DefaultDataBufferFactory;
import org.springframework.web.reactive.function.BodyInserters;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<DataBuffer> chunks = DataBufferUtils.read(
        file,
        new DefaultDataBufferFactory(),
        64 * 1024);

Mono<Void> uploaded = webClient.put()
        .uri("/v1/blobs/{id}", "blob-123")
        .contentType(MediaType.APPLICATION_OCTET_STREAM)
        .body(BodyInserters.fromDataBuffers(chunks))
        .retrieve()
        .toBodilessEntity()
        .then();
```

`DataBufferUtils.read(Path)` closes the file channel when the `Flux` finishes. A custom transform holding `DataBuffer`s outside the publisher must manage ref counts and cancellation per ownership. Upload retries require a **re-openable** source, an unchanged file, and an endpoint idempotency contract.

### 12.1. Backpressure Must Propagate Across Operators and Transport

Reactor downstream can use demand signals (`request(n)`) to throttle upstream, yet:

- HTTP sockets and TLS still have internal buffers.
- HTTP/2 has its own flow-control windows.
- `flatMap`, `publishOn`, `buffer`, and `prefetch` can retain multiple items.
- Slow disk writes can cause queues to accumulate.
- Codecs may need to buffer a full JSON record.
- A custom subscriber requesting too many elements can defeat bounded consumption.

**Backpressure is not a certificate of constant memory.** Testing slow disk/slow consumer scenarios, memory, and active buffer counts proves whether a pipeline behaves properly.

## 13. Streaming JSON, NDJSON, and SSE by Data Unit

File streaming is usually a byte stream. JSON streaming transmits **valid values/records** over time.

### 13.1. Large JSON Array

```http
Content-Type: application/json

[{"sku":"A1","quantity":3},{"sku":"B2","quantity":8}]
```

Can be consumed as a DTO `Flux`:

```java
Flux<StockEvent> records = webClient.get()
        .uri("/v1/stock/events")
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .bodyToFlux(StockEvent.class);
```

With an appropriate decoder, each top-level array element can be emitted incrementally. Still, a huge individual element requires lots of memory, so codec limits remain important. `bodyToMono(new ParameterizedTypeReference<List<StockEvent>>() {})` generally materializes the entire list.

### 13.2. NDJSON

```http
Content-Type: application/x-ndjson

{"sku":"A1","quantity":3}
{"sku":"B2","quantity":8}
```

```java
Flux<StockEvent> events = webClient.get()
        .uri("/v1/stock/events.ndjson")
        .accept(MediaType.APPLICATION_NDJSON)
        .retrieve()
        .bodyToFlux(StockEvent.class);
```

NDJSON enables per-record parsing without wrapping everything in one JSON array. Still:

- A single record can be large; cap max size per record.
- One line can span multiple TCP packets and `DataBuffer`s.
- Never assume one `DataBuffer` = one JSON line.
- Handle malformed/truncated lines and checkpoint/reconnect cleanly.
- Slow consumers need bounded queues or appropriate throttling.

### 13.3. Server-Sent Events (SSE)

```http
Content-Type: text/event-stream

id: event-42
event: stock-changed
data: {"sku":"A1","quantity":2}

```

Example:

```java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import reactor.core.publisher.Flux;

Flux<ServerSentEvent<String>> updates =
        webClient.get()
                .uri("/v1/notifications")
                .accept(MediaType.TEXT_EVENT_STREAM)
                .retrieve()
                .bodyToFlux(new ParameterizedTypeReference<
                        ServerSentEvent<String>>() {});
```

SSE streams can stay open for hours; never call `collectList()` waiting for completion. Account for heartbeats/idle timeouts, cancellation, reconnection, `Last-Event-ID`, and duplicate-event policies per contract. Event framing differs from network chunk boundaries.

## 14. `multipart/form-data`: Large Files and Small Metadata Fields

Multipart lets a single HTTP request carry multiple parts: text, JSON metadata, and binary files.

```http
POST /v1/documents HTTP/1.1
Content-Type: multipart/form-data; boundary=sample-boundary

--sample-boundary
Content-Disposition: form-data; name="documentType"

invoice
--sample-boundary
Content-Disposition: form-data; name="file"; filename="invoice.pdf"
Content-Type: application/pdf

<binary bytes>
--sample-boundary--
```

This illustrates framing; never hand-craft multipart boundaries when the framework provides a standard writer/converter. Raw `application/octet-stream` uploads differ from `multipart/form-data`.

### 14.1. `RestClient` Multipart with `FileSystemResource`

```java
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;

MultiValueMap<String, Object> form =
        new LinkedMultiValueMap<>();

form.add("documentType", "invoice");
form.add("file", new FileSystemResource(sourceFile));

restClient.post()
        .uri("/v1/documents")
        .contentType(MediaType.MULTIPART_FORM_DATA)
        .body(form)
        .retrieve()
        .toBodilessEntity();
```

Spring's message converter generates part headers and the multipart boundary. `FileSystemResource` provides a file source without the business layer holding a full-file byte array. Still, test the converter, interceptors, and request factory on the real transport to confirm streaming.

### 14.2. `WebClient` Multipart

```java
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.client.MultipartBodyBuilder;
import org.springframework.web.reactive.function.BodyInserters;
import reactor.core.publisher.Mono;

MultipartBodyBuilder parts = new MultipartBodyBuilder();
parts.part("documentType", "invoice");
parts.part("file", new FileSystemResource(sourceFile));

Mono<Void> saved = webClient.post()
        .uri("/v1/documents")
        .body(BodyInserters.fromMultipartData(parts.build()))
        .retrieve()
        .toBodilessEntity()
        .then();
```

`MultipartBodyBuilder` constructs the parts/metadata; whether bytes stream incrementally depends on the resource type, encoder, and connector.

### 14.3. Multipart Pitfalls

| Component | Risk | Mitigation |
|---|---|---|
| `ByteArrayResource(Files.readAllBytes(...))` | Materializes file on heap | Use `FileSystemResource` |
| One-shot `InputStreamResource` | Cannot replay upload | Reopen stream / spool, or forbid retries |
| Manually setting boundary | Header/body mismatch | Let the multipart writer generate the boundary |
| Unknown total multipart size | Cannot set exact `Content-Length` | Let transport choose framing or adjust contract |
| Server max part size | May reject early or mid-body | Check 413 and contract |
| Logging multipart | Exposes binary/PII and allocates copies | Log bounded metadata only |
| Retrying after timeout | Remote may have already saved document | Idempotency key / upload session |
| Many concurrent uploads | Consumes sockets, disk I/O, upstream slots | Bulkhead / rate limit |
| User-supplied multipart filename | Path traversal or corrupted metadata | Validate/sanitize; never use as a local path |

**A replayable body source alone is not enough for safe operation retries:** the business intent must be idempotent or support reconciliation.

## 15. Where Streaming Disappears Unintentionally

The following anti-patterns can occur in any client:

```java
// 1. Reading whole file before upload:
byte[] allBytes = Files.readAllBytes(file);

// 2. RestClient accumulating whole response:
byte[] bytes = restClient.get()
        .uri("/huge-file")
        .retrieve()
        .body(byte[].class);

// 3. WebClient emitting chunks then collecting:
Mono<List<DataBuffer>> buffered =
        webClient.get()
                .uri("/huge-file")
                .retrieve()
                .bodyToFlux(DataBuffer.class)
                .collectList();

// 4. JSON records turned into unbounded list:
Mono<List<StockEvent>> allEvents =
        webClient.get()
                .uri("/events")
                .retrieve()
                .bodyToFlux(StockEvent.class)
                .collectList();
```

Additionally, a custom interceptor might do:

```java
byte[] body = response.getBody().readAllBytes();
log.debug("response body bytes={}", body.length);
```

`readAllBytes()` alone buffers the entire body even if the log line does not print the contents. If no wrapper replays the stream, downstream converters after the interceptor may find no data left to read.

### 15.1. Guarding Error Bodies

An HTTP 500 response can contain massive HTML, large error JSON, or binary data. Logging/status handlers should only:

1. Record status, `Content-Type`, and correlation ID.
2. Read a preview capped at a few KiB per policy, never the entire body.
3. Avoid leaking tokens, cookies, user info, or payment payloads.
4. Discard/close the body properly to free the connection.
5. Avoid blindly retrying codec/contract errors.

Never let an unexpectedly large error response trigger OOM inside your error handler.

## 16. `Content-Length`, `Transfer-Encoding`, Compression, and Byte Limits

| Header / concept | Meaning | Does NOT prove |
|---|---|---|
| `Content-Length` | Body octet count per HTTP semantics | Body is not buffered |
| HTTP/1.1 chunked | Chunk-based wire framing | Application processes chunk by chunk |
| HTTP/2 DATA | Frames and flow control | Decoder does not aggregate a JSON value |
| `Content-Encoding: gzip` | Compressed representation | Decoded size is small |
| `Content-Type` | Media type hint for codecs | Body satisfies contract |
| `Content-Disposition` | Filename/attachment metadata | Filename is safe for writing files |
| `Accept-Encoding` | Encodings accepted by client | Max decoded size is bounded |
| `Range`/`Content-Range` | Portion of a representation | Resume belongs to the same version |
| `ETag`/`If-Range` | Validator/version during resume | Whole-file checksum matches |

### 16.1. Compression Bombs

A 5 MiB compressed body can decompress into several GiB. When the HTTP client or business layer decompresses:

- Cap **compressed bytes** and **decoded bytes**.
- Monitor compression ratio and CPU time.
- Cap disk quota and output file count when extracting archives.
- Never extract ZIP entries containing path traversal (Zip Slip).
- Clarify per contract whether checksums apply to the wire/encoded representation or the decoded file.

Never rely solely on the compressed representation's `Content-Length` to guarantee the output fits within quota.

### 16.2. `Content-Length` Is Not Actual Byte Count

Servers can send wrong `Content-Length` values, connections can drop, or proxies can alter responses. Clients should **count actual bytes** while streaming and compare against expected size when known. For HTTP/2 or streaming content of unknown length, enforce other explicit caps.

**Never treat HTTP headers as unconditionally trusted data** for sizing allocations or naming files.

## 17. Streaming Extends the Lifetime of an HTTP Exchange

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant P as Connection pool
    participant S as Upstream
    C->>P: Acquire lease
    P-->>C: Connection
    C->>S: GET /reports/large
    S-->>C: Status + headers
    Note over C: Body may still be streaming
    loop Chunks
        S-->>C: Data
        C->>C: Decode or write incrementally
    end
    C->>C: EOF / close / cancel
    C->>P: Return/close connection per transport
```

If a caller receives an `InputStream` and forgets to close it, the pooled connection remains held and other requests stall waiting for a lease. With HTTP/2 multiplexing, stream lifecycle and physical connection lifecycle differ; never assume cancelling one stream closes the underlying socket.

### 17.1. Timeouts and Cancellation

Multiple timers exist:

- Pool acquire timeout.
- TCP connect timeout.
- TLS handshake timeout.
- Response/read timeout or idle timeout.
- Business deadline for the entire transfer.
- Retry/backoff deadline.

A server sending **one byte per second** can evade certain idle/read timeouts while keeping a download alive for hours. Therefore, enforce both an overall deadline and a byte budget, not just a “2-second data wait”.

With `BodyHandlers.ofInputStream()`, `send()` can return after headers; code still needs deadlines while reading the body and writing to disk.

### 17.2. Cancellation Is Not Remote Rollback

Cancelling a GET response typically stops download demand; resources should be released. With side-effecting POST uploads, the client may already have sent the body and the server may already have committed even if the response was lost.

Retry only when:

- The operation is permitted to retry per method/contract.
- The body can be **replayed identically**.
- An idempotency key or upload session exists when needed.
- Deadline and retry budget remain.
- The previous attempt closed/cancelled its stream and handled temp state.

Never sleep in backoff while the previous attempt's response stream is still open.

## 18. Resuming via `Range`: Assemble the Right File, Never Append Blindly

HTTP `Range` lets you request part of a representation:

```http
GET /v1/reports/r1 HTTP/1.1
Range: bytes=1048576-
If-Range: "version-42"
```

When honoring it, the server may reply:

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 1048576-2097151/2097152
ETag: "version-42"
```

To resume safely:

1. The server supports byte ranges per contract.
2. Status is `206`, never confused with a `200` full response.
3. `Content-Range` starts at the exact offset and has a sensible total size.
4. `ETag`/Last-Modified/`If-Range` detect representation changes.
5. Compression and representation encoding do not shift byte offsets.
6. Append only to a verified `.part` file.
7. Afterward, verify length and full-file digest.

If the server ignores `Range` and returns `200 OK`, **never append** the full file onto the partial file. If `ETag` changed, usually start a fresh download. Part/session-based resumable uploads are a separate API and should not be inferred from HTTP `Range` downloads.

## 19. Streaming Reduces Heap Usage, Yet Resources Remain Finite

| Resource | Risk with large files/streams | Mitigation |
|---|---|---|
| Java heap | Large `byte[]`, Lists, JSON trees | Avoid unbounded aggregation; cap max body/record size |
| Direct/native memory | Unreleased Netty pooled buffers | Clear ownership, leak detection |
| HTTP connection pool | Unclosed/non-EOF streams holding leases | Close/cancel, limit concurrent streams |
| File descriptors | Unclosed `FileChannel`/`InputStream` | try-with-resources, lifecycle callbacks |
| Disk space | `.part` files filling TB | Disk quota, size limits, cleanup jobs |
| CPU | Checksums, compression, JSON decode | Limit concurrency, CPU budgets |
| Network egress | Repeated retries/re-downloads | Max attempts, conditional requests, resume |
| Threads | Many blocking I/O calls | Bounded executor or Java 21 virtual threads |
| Reactor event loops | Blocking disk writes directly on loop | Async file / `boundedElastic` |
| Upstream quota | Many simultaneous uploads | Bulkhead, rate limiter |
| Observability | Huge body logging/tracing | Bounded metadata, sizes, and prefixes |

### 19.1. Atomic Publish Instead of Writing Directly to the Final File

Follow this flow:

```text
HTTP bytes
  ↓
Temp file in safe directory (.part)
  ↓
Read to EOF + verify Content-Length/checksum + MIME
  ↓
Close stream/file channel
  ↓
Atomic move or reliable publish protocol
  ↓
Final file permitted for consumption
```

If the download fails or cancels, the temp portion must be deleted or marked invalid. Never announce “report available” when only 40% downloaded. If the filesystem lacks atomic move, design a dedicated publish protocol (versioned filenames/manifests) instead of overwriting a file currently open by readers.

### 19.2. Protecting File Paths

Never take `Content-Disposition: filename="../../../etc/passwd"` or an upstream URL path/tenant ID directly to construct a local `Path`. Use internally generated filenames or sanitize + canonical-path checks, restricting directory, extension, and write permissions.

Never trust `Content-Type` to decide a file is harmless; if the API handles PDFs/images, enforce magic-byte checks and antivirus/content scanning per product requirements.

### 19.3. In-Flight Stream Count Differs from TCP Connection Count

HTTP/1.1 typically ties one active response read to one connection. HTTP/2 can multiplex many streams over one physical connection. Consequently:

- `bulkhead.maxConcurrentCalls` should measure protected operations.
- Pool `leased` metrics measure transport-level connections.
- Stream count can differ from connection count.
- Cancelling a single HTTP/2 stream does not necessarily close the socket.
- Many long-lived streams can exhaust resources even when connection count is low.

Set limits according to **upstream capacity and memory/disk sinks**, not merely physical connection counts.

## 20. Observing Streaming: Measure Bytes and Lifecycles

For a 2 GB file download, you need to know far more than HTTP 200:

| Suggested metric/field | Example | Purpose |
|---|---|---|
| `downstream.service` | `report-api` | Identify upstream |
| `operation` | `download-report` | Fixed use case |
| `http.status_code` | 200/206/503 | Actual status |
| `transfer.bytes_received` | 2,147,483,648 | Check actual bytes |
| `transfer.bytes_expected` | from valid `Content-Length` | Reconcile |
| `transfer.duration` | 45s | Whole body, not just headers |
| `transfer.outcome` | success/partial/cancelled | Avoid treating partial as success |
| `active_streams` | 7 | Concurrency |
| `pool.leased/pending` | Per route | Pool pressure |
| `codec.max_in_memory` | 262144 | Visibility into aggregation limits |
| `buffer.direct_memory` | Per runtime | Leaks / pressure |
| `disk.temp_bytes` | Per tenant/service | Quota |
| `retry.attempt` | 1,2,3 | Surface retry amplification |
| `checksum.verification` | passed/failed | Integrity |
| `cancellation.reason` | deadline/client_cancel | Resource lifecycle |

These names are conceptual; actual Micrometer/Actuator/Netty/JDK registries may differ. Never attach raw filenames, SKUs, order IDs, tokens, or full paths as metric labels due to cardinality and security risks.

### 20.1. Capture Two Distinct Timing Milestones

1. **Time to headers:** from request start until status/headers arrive.
2. **Time to body complete:** from request start until EOF and file flush/verification complete.

With streaming, these two milestones can be minutes or hours apart. A dashboard measuring only header latency can report a fast upstream even while file downloads crawl.

### 20.2. Tracking Partials and Cleanup

Outcomes to distinguish:

- `SUCCESS_VERIFIED`: fully received and integrity verified.
- `HTTP_ERROR`: invalid status; no final file written.
- `TRANSPORT_ERROR`: socket reset or unexpected EOF.
- `BODY_LIMIT_EXCEEDED`: byte budget exceeded.
- `DECODE_ERROR`: invalid NDJSON or codec failure.
- `LOCAL_DISK_ERROR`: unable to write file.
- `CANCELLED`: caller no longer needs content.
- `DEADLINE_EXCEEDED`: business time budget exhausted.
- `UNKNOWN_REMOTE_OUTCOME`: side-effecting upload with unclear remote result.

Proper classification drives correct retry/cleanup actions instead of lumping every failure under `HTTP 500`.

## 21. Integration Test and Fault Injection Matrix

A unit test over `ByteArrayInputStream` does not prove the HTTP transport truly streams. Use a mock server, slow producers, slow consumers, and measure resource lifetimes.

| Scenario | Test setup | Expectation |
|---|---|---|
| GET 1 GiB file | Server sends incrementally in chunks | Sink receives incrementally; never allocates 1 GiB array |
| GET 200, cut body | Server resets mid-stream | Final file not published |
| GET wrong `Content-Length` | Header and bytes disagree | Reports incomplete / mismatch |
| GET 404 with large HTML | Long error response | Does not save HTML as PDF; bounded error body |
| GET slow drip | Server sends 1 byte/sec | Deadline triggers |
| GET high-ratio gzip | Few compressed bytes, huge decoded size | Decoded byte limit triggers |
| GET HTTP/1.1 chunked | Chunked wire framing | App handles cleanly, not inferred solely from header |
| GET HTTP/2 | Multiplexed DATA frames | Proper stream/resource behavior |
| GET Range 206 | With `Content-Range`/ETag | Appends at exact offset |
| GET Range returns 200 | Server ignores Range | Does not append erroneously |
| File write disk full | Simulate write error | Closes response, cleans up temp |
| Slow disk | Throttle write speed | Queues/buffers stay bounded |
| 30 parallel downloads | Controlled load | Pool, bulkhead, memory, and disk quota bounded |
| Cancel mid-stream | Dispose subscription / interrupt | File, network, and buffers cleaned up |
| 10 MiB NDJSON record | Record exceeds codec limit | Typed error, no OOM |
| NDJSON chunk split mid-character | Arbitrary packet boundaries | Decoder still parses accurately |
| Unending SSE | Server holds stream open | Subscriber receives events and cancels cleanly |
| 200 MiB multipart | `FileSystemResource` | Does not materialize full file |
| Retry one-shot upload | Server drops response | Does not replay invalidly or duplicate |
| TLS certificate mismatch | HTTPS mock server | Fails TLS; never retries insecurely |
| Proxy alters framing | HTTP CONNECT proxy | Client handles response and cancellation |
| Logging interceptor enabled | Compare with interceptor off | Spot hidden buffering copies |
| Low WebClient `maxInMemorySize` | Large JSON value | Clean `DataBufferLimitException`, not confused with HTTP status |

### 21.1. Streaming Tests Must Prove Incremental Progress

The mock server sends chunk 1, pauses on a latch, and only then sends chunk 2. After chunk 1 is sent, the sink must show progress **before the server finishes sending the body**. If file bytes only appear after the server closes, an intermediate layer is buffering the entire body.

Also measure heap, direct memory, and queued buffers when the server emits faster than the sink consumes; do not rely solely on HTTP 200 and a chunked header.

### 21.2. Test Termination on Every Branch

For every transport/client, test at minimum:

- Successful EOF.
- HTTP non-2xx.
- Response timeout.
- Caller cancellation.
- Mid-body connection reset.
- JSON/codec exception.
- Local disk error.
- Shutdown / graceful close.
- Retry/backoff after error.

After each exit branch, verify connection leases/stream counts return to baseline, `.part` files are handled, direct memory does not leak, and no hidden subscriber keeps running.

## 22. Unit Testing the Bounded-Buffer Copy Helper

To isolate byte limiting from transport code, use a helper:

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

public final class BoundedCopy {
    private BoundedCopy() {}

    public static long transfer(
            InputStream source,
            OutputStream target,
            long maxBytes) throws IOException {

        if (maxBytes < 0) {
            throw new IllegalArgumentException("maxBytes < 0");
        }

        byte[] buffer = new byte[64 * 1024];
        long total = 0;
        int count;

        while ((count = source.read(buffer)) != -1) {
            if (count == 0) {
                throw new IOException("Input stream made no progress");
            }
            if (total > maxBytes - count) {
                throw new IOException("Payload exceeds maxBytes");
            }
            target.write(buffer, 0, count);
            total += count;
        }
        return total;
    }
}
```

A minimal unit test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import org.junit.jupiter.api.Test;

class BoundedCopyTest {

    @Test
    void copiesWithinBudget() throws Exception {
        byte[] bytes = {1, 2, 3, 4};
        ByteArrayOutputStream output = new ByteArrayOutputStream();

        long copied = BoundedCopy.transfer(
                new ByteArrayInputStream(bytes), output, 4);

        assertEquals(4L, copied);
        assertEquals(4, output.size());
    }

    @Test
    void failsWhenBudgetExceeded() {
        byte[] bytes = {1, 2, 3, 4, 5};

        assertThrows(IOException.class, () ->
                BoundedCopy.transfer(
                        new ByteArrayInputStream(bytes),
                        new ByteArrayOutputStream(), 4));
    }
}
```

The helper **does not close source/target** because ownership belongs to the caller; an outer `try-with-resources` must close them. When the limit is exceeded, the output may already contain partial bytes; therefore write to a temp path and never publish partial files.

This unit test checks the byte budget, **not whether JDK `HttpClient`/`RestClient`/`WebClient` buffer**. Separate network integration tests are required.

### 22.1. Reactor `StepVerifier` for Cancellation

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

Flux<byte[]> chunks = Flux.concat(
        Flux.just(new byte[1024]),
        Flux.never());

StepVerifier.create(chunks)
        .expectNextCount(1)
        .thenCancel()
        .verify(Duration.ofSeconds(2));
```

This test proves Reactor cancellation signal propagation, not directly that the socket or `FileChannel` closed. Use a `WebClient` mock server and inspect actual cleanup to verify the full pipeline.

## 23. Review Checklist by Client, Converter, and Codec

- [ ] Typical body size, max body size, concurrency, and deadlines identified.
- [ ] Buffering chosen for small DTOs or streaming for large files/records.
- [ ] JDK response handler: `ofByteArray/ofString` vs. `ofInputStream/ofFile/ofPublisher`?
- [ ] JDK upload: `ofFile/ofInputStream(supplier)`, file snapshot, and repeatability accurate?
- [ ] Spring `RestClient`/`RestTemplate`: response consumed inside callback/`ResponseExtractor`?
- [ ] No `InputStream` returned out of a callback that already closed the response.
- [ ] Verified whether `HttpMessageConverter` converts the entire body into `byte[]`/`String`?
- [ ] Audited request factories, `BufferingClientHttpRequestFactory`, and logging interceptors.
- [ ] Aware of Spring Framework 6.1 `setBufferRequestBody(boolean)` changes.
- [ ] WebClient: `bodyToMono` vs. `bodyToFlux`, and no hidden `collectList()/join()`?
- [ ] Codec `maxInMemorySize` and per-record max size configured properly?
- [ ] WebClient `DataBuffer` ownership and `DataBufferUtils.write` overload verified?
- [ ] Disk I/O does not block the Reactor Netty event loop.
- [ ] Multipart: `FileSystemResource` instead of `Files.readAllBytes`, boundary encoder-managed?
- [ ] No fake `Content-Length` or blind trust in `Content-Disposition` filenames.
- [ ] Response status, `Content-Type`, `Content-Length`, and checksum validated?
- [ ] Limits set on **actual bytes** and **decoded bytes** alongside headers?
- [ ] Files written to temp, published atomically after verification, cleaned up on error/cancel?
- [ ] Pool acquire/connect/response timeouts distinguished from overall deadline?
- [ ] Retries/backoff close previous attempt streams before starting a new attempt?
- [ ] Side-effecting uploads use idempotency/upload sessions/reconciliation?
- [ ] Range resume checks 206, `Content-Range`, ETag, and checksum?
- [ ] Bulkhead/rate limits applied to concurrent transfers and disk quotas?
- [ ] Logs capture metadata only, avoiding holding full files or secrets in memory?
- [ ] Integration tests cover slow streams, partial bodies, proxies, disk errors, and cancellation?
- [ ] Heap, direct memory, pool leased/pending, bytes, and completion latency measured?

## 24. Case Study: Report, Inventory, and Document APIs

A Java 21 / Spring Boot 3.3 application has three flows:

1. `GET Report API`: 1.5 GB reports, PDF or ZIP.
2. `GET Inventory API`: NDJSON stream of hundreds of thousands of inventory updates.
3. `POST Document API`: 80 MiB PDF multipart upload.

```mermaid
flowchart TB
    O["OrderService"] --> R["ReportGateway"]
    O --> I["InventoryGateway"]
    O --> D["DocumentGateway"]
    R --> J["JDK ofInputStream / RestClient exchange"]
    J --> F["Temp file + validate + atomic publish"]
    I --> W["WebClient Flux<Record>"]
    W --> Q["Bounded record processing"]
    D --> M["Multipart FileSystemResource"]
    M --> U["Document API"]
    O -.-> L["Bulkheads / pool limits / deadline / retry budget"]
```

### 24.1. Download Report

- Status 200 and body belonging to the requested report.
- No `byte[]`; copy from `InputStream`/`DataBuffer`s into a temp file.
- Bounded max bytes and disk quota; verify `Content-Length`/digest/MIME.
- If reset at 70%, never publish the final path.
- If Range is supported, resume with ETag/`If-Range`; otherwise retry from zero when GET is safe and deadline remains.
- Close/dispose all streams properly upon finishing.

### 24.2. Inventory NDJSON

- Use `bodyToFlux(StockEvent.class)` matching the API's media type.
- Never call `collectList()` on millions of records.
- Validate each record and enforce a max per-object size.
- Throttle workers/queues by concurrency and checkpoint if available.
- On reconnect, handle duplicate/missed events per contract.
- Measure processing lag and cancellation.

### 24.3. Upload Document

- Use `FileSystemResource`/file publisher instead of `Files.readAllBytes`.
- Ensure the file is not modified while sending.
- Verify memory behavior of the multipart writer and transport.
- For document-creating POSTs, use an idempotency key or upload session if supported upstream.
- If response times out after sending, remote outcome may be `UNKNOWN`; never auto-retry with a new ID.

### 24.4. Prevent Transfers from Starving the Whole System

Long report downloads need a dedicated bulkhead and disk quota; long-lived Inventory event streams need separate connection/timeout budgets; Document uploads need max concurrency; Payment outbound calls need isolated SLAs and connection capacity.

Use **separate clients when isolation is justified** (TLS credentials, pool limits, codecs, proxies) and reuse each across the application lifecycle. Never create a new HTTP client or connection pool per file.

## 25. Common Mistakes

| Anti-pattern | Consequence | Fix |
|---|---|---|
| `BodyHandlers.ofByteArray` for GBs | Heap exhaustion | `ofInputStream`/`ofFile` |
| Seeing `chunked` and assuming streaming | Converters may still aggregate | Audit every layer |
| `BufferingClientHttpRequestFactory` for large files | Buffers request/response in RAM | Isolate client or remove wrapper |
| Setting only `setBufferRequestBody(false)` on Spring 6.1 | Does not affect business/converter buffering | Inspect real execution path |
| Returning `response.getBody` out of `RestClient.exchange` | Stream already closed | Consume inside callback |
| WebClient `Flux` followed by `collectList` | Aggregates whole stream | Process chunk by chunk / record by record |
| Unreleased `DataBuffer` | Native memory leak | Manage ownership |
| Releasing `DataBuffer` twice | Reference count error | Read exact overload contract |
| `ofFile` without checking status | Saves 404 HTML as file | Validate status before publish |
| Using HTTP header `filename` as local `Path` | Path traversal / overwrite | Trusted filename mapping |
| Trusting `Content-Length` alone | Truncated/malicious payload | Count bytes and verify checksum |
| Unbounded decoded bytes | Compression bomb | Decoded limit + quota |
| Not cleaning up temp | Disk exhaustion | Error/cancel cleanup |
| Retrying a one-shot stream | Empty/corrupt body on next attempt | Replayable file / snapshot |
| Blindly retrying POST upload | Duplicate side effects | Idempotency / reconciliation |
| Blocking disk writes on Reactor event loop | Stalls I/O | Async file / `boundedElastic` |
| Using only read timeout | Slow-drip downloads hang | Overall deadline |
| Not closing stream before retry | Pool starvation | Close/cancel previous response |
| Logging full binary bodies | Leaks PII and adds buffers | Bounded metadata/prefix |
| Testing only HTTP 200 | Misses partial/cancel/leaks | Fault injection and load tests |

## 26. Self-Check Questions

1. How do buffering and streaming differ?
2. Why does HTTP/1.1 `chunked` not prove application-level streaming?
3. Does a known `Content-Length` force the body to reside in RAM?
4. Which layers of a Spring HTTP client can buffer?
5. When does `BodyHandlers.ofInputStream()` return the response compared to `ofByteArray()`?
6. Why must JDK `ofInputStream` be read to EOF or closed?
7. Why can JDK `ofFile` still write a 404 body into a file?
8. What advantage does JDK `BodyPublishers.ofFile` have when sending large files?
9. What conditions are required to use an `InputStream` supplier across retries?
10. Why can a POST upload create duplicates even when the body is replayable?
11. What changed in Spring 6.1 regarding `setBufferRequestBody(boolean)`?
12. Where can `BufferingClientHttpRequestFactory` break streaming?
13. How does `HttpMessageConverter` differ from `ClientHttpRequestFactory`?
14. When does `RestClient.exchange` close the response?
15. Why should you not return an `InputStream` out of a `RestClient.exchange` callback?
16. What can `RestTemplate.execute` do that makes `getForObject(byte[].class)` unsuitable for large files?
17. What does `StreamingHttpOutputMessage.Body` do for uploads?
18. In `WebClient`, how do `bodyToMono(String.class)` and `bodyToFlux(DataBuffer.class)` differ?
19. Is WebClient `DataBufferLimitException` an HTTP status or a local codec error?
20. Is the default 256 KiB limit on many decoders a maximum file size limit?
21. Why can `Flux<MyDto>` still buffer a large JSON record?
22. What happens when `Flux<DataBuffer>` is passed to `collectList()`?
23. How do `DataBufferUtils.write(Path)` and `write(OutputStream)` differ in lifecycle?
24. Why can improper `DataBuffer` releases cause native memory leaks or corruption?
25. How does NDJSON differ from a single large JSON array document?
26. Does one network chunk necessarily match one NDJSON line?
27. Why should SSE never use `collectList`?
28. How does `multipart/form-data` differ from raw `application/octet-stream`?
29. Why is `FileSystemResource` preferable to `ByteArrayResource` for large files?
30. If `Content-Length` is unknown, should you set it to 0 yourself?
31. Why can a small gzip file still consume huge disk/memory?
32. When a body disconnects at 80%, may you publish the final file?
33. Why must both time-to-headers and time-to-body-complete be tracked?
34. Which headers and validators must Range resume verify?
35. If the server returns 200 instead of 206 for Range, may you append to `.part`?
36. Why does cancellation not guarantee a POST upload did not commit on the server?
37. Which resources can leak when a stream is abandoned?
38. What test proves the sink receives the first chunk before the server sends EOF?
39. Why is measuring heap alone insufficient with Reactor Netty?
40. How do you prevent streaming downloads from starving a Payment API?

## 27. Technical References

- **Java SE 21 `HttpResponse.BodyHandlers`:** [Oracle Javadoc](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html), differences between `ofByteArray`/`ofString` and `ofInputStream`/`ofFile`/`ofPublisher`.
- **Java SE 21 `HttpResponse.BodySubscribers`:** [Oracle Javadoc](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html), duty to read to completion or close `InputStream`.
- **Java SE 21 `HttpRequest.BodyPublishers`:** [Oracle Javadoc](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html), body sources from file, stream, publisher.
- **Spring Framework 6.1 `RestClient.RequestBodySpec`:** [Javadoc](https://docs.spring.io/spring-framework/docs/6.1.0/javadoc-api/org/springframework/web/client/RestClient.RequestBodySpec.html), `body(StreamingHttpOutputMessage.Body)` overload.
- **Spring Framework 6.1 `RestClient.RequestHeadersSpec`:** [Javadoc](https://docs.spring.io/spring-framework/docs/6.1.0/javadoc-api/org/springframework/web/client/RestClient.RequestHeadersSpec.html), response lifecycle of `exchange(...)`.
- **Spring Framework 6.1 Request Factory:** [SimpleClientHttpRequestFactory](https://docs.spring.io/spring-framework/docs/6.1.0/javadoc-api/org/springframework/http/client/SimpleClientHttpRequestFactory.html) and [BufferingClientHttpRequestFactory](https://docs.spring.io/spring-framework/docs/6.1.0/javadoc-api/org/springframework/http/client/BufferingClientHttpRequestFactory.html).
- **Spring Framework 6.1 `RestTemplate`:** [Javadoc](https://docs.spring.io/spring-framework/docs/6.1.0/javadoc-api/org/springframework/web/client/RestTemplate.html), `execute`/`ResponseExtractor`.
- **Spring Framework 6.1 `DataBufferUtils`:** [Javadoc](https://docs.spring.io/spring-framework/docs/6.1.0/javadoc-api/org/springframework/core/io/buffer/DataBufferUtils.html), read/write/join/release.
- **Spring Framework 6.1 Jackson Decoder:** [Javadoc](https://docs.spring.io/spring-framework/docs/6.1.15/javadoc-api/org/springframework/http/codec/json/AbstractJackson2Decoder.html), `maxInMemorySize` and errors when exceeded.
- **Spring WebClient:** [Configuration reference](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html), codec limits and HTTP connectors.
- **HTTP standards:** [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110) on HTTP semantics and Range; [RFC 9112](https://www.rfc-editor.org/rfc/rfc9112) on HTTP/1.1 framing; [RFC 9113](https://www.rfc-editor.org/rfc/rfc9113) on HTTP/2.

The examples follow **Java 21, Spring Framework 6.1, and Spring Boot 3.3**, yet you still must verify transports, codecs, interceptors, proxies, and upstream contracts in your actual project. Writing the lesson at STEP 4 completes the technical artifact; subject-matter content QA is performed at STEP 6.

**Key takeaway:** **End-to-end streaming** is not merely reading or writing bytes in chunks over the network. You must verify that the **business layer, converter/codec, interceptor, request factory, response handler, and sink** do not buffer the whole body unboundedly. For large files, prefer JDK `ofInputStream/ofFile`, `RestClient` `exchange` callbacks, `WebClient` `Flux<DataBuffer>` + file sinks, and multipart `FileSystemResource`. Simultaneously enforce **max actual/decoded bytes, disk quotas, concurrency limits, deadlines, checksums, temp + atomic publish, close/cancel cleanup, and upload retry idempotency**. A reliable HTTP client not only prevents OOM, but also never publishes partial files, leaks connections, or replays side-effecting uploads when remote outcomes are unknown.
