# Codec Memory Limits and DataBuffer When Receiving Large Payloads

An endpoint can return HTTP `200 OK` and completely valid JSON, yet a Spring `WebClient` application still throws `DataBufferLimitException: Exceeded limit on max bytes to buffer`. Conversely, raising `maxInMemorySize` to hundreds of megabytes may let a file-download call pass in testing while exhausting JVM heap when multiple users download concurrently. The root cause is failing to distinguish **codec buffering limits**, **`DataBuffer` ownership and release**, **total response size**, and **concurrent request volume**.

This lesson belongs to the **Spring WebClient** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module: designing reliable HTTP clients from URIs, headers, requests/responses through authentication, timeouts, retries, connection management, observability, and testing abnormal network scenarios. The focus is how `WebClient` receives small bodies, large JSON payloads, item streams, or large files without leaking direct/off-heap memory.

> **Core principle:** `maxInMemorySize` limits **HTTP message codec buffering operations**, not **total downloaded bytes**, not a JVM-wide heap quota, and not concurrency. For large payloads, design APIs for pagination or streaming and manage `DataBuffer` lifecycles properly rather than simply bumping the limit.

Java examples use Spring Framework 6.1+ / Reactor and Reactor Netty when discussing transport. Verify APIs and dependencies against your project's actual Spring version; illustrative snippets depict one integration approach rather than replacing security, quota, and business error policies.

## 1. Looking accurately at memory management layers

An HTTP response travels from socket to Java objects through several layers:

```mermaid
flowchart TD
    A[Server or gateway] -->|HTTP body chunks| B[Transport: Reactor Netty / connector]
    B --> C[ByteBuf and DataBuffer]
    C --> D[HttpMessageReader / Decoder]
    D --> E{Body read mode}
    E -->|Aggregation| F[bodyToMono DTO / String / byte array]
    E -->|Per element| G[bodyToFlux DTO]
    E -->|Byte streaming| H[bodyToFlux DataBuffer]
    F --> I[Heap objects]
    G --> J[Backpressure-driven item consumption]
    H --> K[Write file / stream / enforce byte quota]
    I --> L[Business logic]
    J --> L
    K --> L
```

| Component | Role | Common risks |
| --- | --- | --- |
| **Reactor Netty / connector** | Reads sockets, receives bytes, manages connections and transport buffers | Too many connections, direct memory pressure, pending reads, unreleased connections |
| **`DataBuffer`** | Spring abstraction representing a readable/writable byte region | Retained buffer references; unreleased Netty pooled buffers |
| **`HttpMessageReader` / codec** | Decodes bytes into Strings, JSON DTOs, forms, SSE, etc. | Buffering bytes for one value; hitting `maxInMemorySize` |
| **`bodyToMono(T.class)`** | Emits a single `T` result | On large bodies, may buffer many bytes before producing `T` |
| **`bodyToFlux(T.class)`** | Emits multiple `T` items via Publisher | Individual items can still be large; `collectList()` retains everything |
| **`bodyToFlux(DataBuffer.class)`** | Reads raw byte chunks without DTO conversion | Caller or consumer utility must manage ownership/release and total byte limits |
| **Application logic** | Filtering, mapping, batching, file saving, DB calls | `collectList`, `cache`, unbounded buffers, or slow processing growing RAM |

**Backpressure** communicates downstream demand in Reactive Streams. However, backpressure does not enforce an **absolute byte cap** on a body, and code using `collectList()` or unbounded `onBackpressureBuffer()` can still accumulate vast amounts of data.

### Distinguishing heap and direct memory

With Reactor Netty, buffers may be allocated in **direct/off-heap** memory depending on the allocator and transport policy. A JVM can show moderate heap usage while still suffering native memory pressure from unreleased I/O buffers. Conversely, once decoders materialize responses into Strings, collections, or DTOs, heap usage climbs. Monitoring heap alone is **insufficient** to diagnose memory issues during file transfers.

Monitor heap, direct memory, retained `DataBuffer`/`ByteBuf` counts, transfer times, concurrency, GC, and connection pool health. Seeing `DataBufferLimitException` usually signals **hitting a specific codec cap**, not necessarily that the JVM is out of physical memory.

## 2. What limit is `maxInMemorySize`?

Default Spring WebFlux codecs enforce a size cap when buffering data in memory for decoding. In many Spring Framework 6.x setups, the default is around **256 KiB (262,144 bytes)** for relevant buffering operations; applications may override it via Spring Boot or custom `ExchangeStrategies`, so **do not assume the actual runtime value solely from default examples**.

When exceeded, Spring can throw `org.springframework.core.io.buffer.DataBufferLimitException`, for example when materializing a long body into `String`, `byte[]`, or buffering a large JSON object. The exact limit and affected operations depend on the codec.

| Read method | Subject to bounded buffering? | Explanation |
| --- | --- | --- |
| `bodyToMono(String.class)` | Yes | Buffers the body into a single complete String |
| `bodyToMono(byte[].class)` | Yes | Materializes one byte array from the full body |
| `bodyToMono(MyDto.class)` | Yes | JSON decoder may need to buffer an entire object representation |
| `bodyToFlux(MyDto.class)` | Yes, per decoding unit | For supported JSON arrays or NDJSON, decodes item-by-item; **each item** can still exceed the cap |
| `bodyToFlux(DataBuffer.class)` | Not subject to the same aggregate codec cap | Emits byte chunks; **does not cap total response size** |
| `DataBufferUtils.join(publisher, maxBytes)` | Yes, per `maxBytes` | Joins buffers with an explicit total cap |
| `bodyToFlux(MyDto.class).collectList()` | Codec may bound single items, yet the collected list is not bounded by `maxInMemorySize` | Easily grows heap with item count |

**Common misconception:** "I set `maxInMemorySize = 1 MiB`, so each request uses at most 1 MiB of RAM." In reality, there are decoder object graphs, multiple in-flight pipeline buffers, internal chunks, deserialized objects, retries, concurrency, and application-retained data. A streamed response can transfer gigabytes while the codec buffers only a small slice at any instant.

### Why does a large JSON array sometimes work with `Flux`?

If the upstream returns a JSON array of thousands of **small objects**, Jackson's streaming decoder can emit elements incrementally with `bodyToFlux(ItemDto.class)` without buffering the entire array upfront. Yet if **a single object** contains a huge string field or deep nesting, the codec can still hit the limit while assembling that one item.

An API returning **one huge JSON object** does not magically become memory-efficient streaming merely by switching `Mono<Object>` to `Flux<Object>`. Granularity must exist in the API contract—via pagination, JSON arrays of independent elements, NDJSON, SSE, or file endpoints.

## 3. Configuring codec limits on `WebClient`

A common Spring Framework 6.x approach configures `ClientCodecConfigurer` via `WebClient.Builder.codecs(...)`:

```java
import org.springframework.web.reactive.function.client.WebClient;

WebClient client = WebClient.builder()
        .baseUrl("https://inventory.example")
        .codecs(configurer -> configurer.defaultCodecs()
                .maxInMemorySize(512 * 1024)) // 512 KiB
        .build();
```

This raises the buffer cap on compatible default codecs; it **does not** enable streaming for code calling `bodyToMono(byte[].class)`. Pick the threshold from the **largest valid contract response**, concurrent request count, and memory headroom—not blindly from the first failure.

You can also configure via `ExchangeStrategies` when sharing strategies:

```java
import org.springframework.web.reactive.function.client.ExchangeStrategies;
import org.springframework.web.reactive.function.client.WebClient;

ExchangeStrategies strategies = ExchangeStrategies.builder()
        .codecs(configurer -> configurer.defaultCodecs()
                .maxInMemorySize(512 * 1024))
        .build();

WebClient client = WebClient.builder()
        .exchangeStrategies(strategies)
        .baseUrl("https://inventory.example")
        .build();
```

These are **two alternative ways**, not settings to stack together. In Spring Boot, use the framework-provided builder with `WebClientCustomizer` beans or codec properties (such as `spring.codec.max-in-memory-size` in supported Boot versions). Verify that the actual builder picked up the setting; properties targeting one codec path do not automatically apply to every manually constructed `WebClient`.

**Do not raise the global cap enormously just to fix one file-download endpoint.** If a small JSON API has a 256 KiB contract while a reporting API returns multi-GB artifacts, route large downloads through a streaming path or split `WebClient` configurations per API group. Blanket high limits increase exposure to oversized error payloads and memory-exhaustion attacks.

### Decision check table

| Symptom | Does raising `maxInMemorySize` solve the root issue? |
| --- | --- |
| Valid 300 KiB JSON object where contract allows up to 512 KiB | Potentially yes, with a bounded cap and memory/concurrency checks |
| Downloading a 700 MiB ZIP/PDF | **No**; do not use `bodyToMono(byte[].class)` with a 700 MiB cap—switch to streaming |
| 100,000 small JSON objects with `collectList()` | **No**; switch to incremental stream consumption or pagination |
| Single JSON object containing a 20 MiB base64 field | Consider splitting binary out to a streaming endpoint; raise cap only if cost is accepted |
| Partner returns wrong `Content-Type` | Fix contract/codec alignment instead of increasing memory to mask media-type bugs |
| Huge HTML error response | Bound error body reading; avoid decoding entire error into exception |
| Pooled `DataBuffer` leak | **No**; fix buffer ownership, release, and cancellation |

## 4. Recognizing and classifying `DataBufferLimitException`

Suppose a server returns a JSON object containing a string exceeding the codec limit. Decoding fails:

```java
import org.springframework.core.io.buffer.DataBufferLimitException;
import reactor.core.publisher.Mono;

record ReportDto(String content) {}

Mono<ReportDto> report = client.get()
        .uri("/v1/reports/42")
        .retrieve()
        .bodyToMono(ReportDto.class)
        .onErrorMap(
                DataBufferLimitException.class,
                cause -> new IllegalStateException(
                        "Report exceeds the configured codec buffer limit",
                        cause));
```

`onErrorMap` does not fix the cause; it maps the error so callers classify it cleanly. Normally this is **not an error to retry indefinitely**: the same oversized response will hit the limit again and amplify load. Revisit the API contract and choose among bounding valid JSON, raising the codec cap deliberately, paginating, or streaming files/records.

Note also that not every buffer error surfaces at the top level as the exact same exception class: it may be wrapped inside another decoder or HTTP client exception. Preserve `cause` and pipeline context during diagnostics without logging raw payloads.

### Distinguishing from other failures

| Symptom | Initial interpretation |
| --- | --- |
| `DataBufferLimitException` | Codec or join operation exceeded its allowed byte buffer cap |
| `OutOfMemoryError: Java heap space` | JVM truly exhausted heap; check object graphs, collections, caches, buffering |
| Direct buffer memory pressure | Excessive native/Netty buffers; check leaks or high concurrency |
| `WebClientResponseException: 413` | Server/gateway rejected **request** size; not response decoder limit |
| HTTP `502`/`504` | Gateway error response; does not prove upstream failed to process |
| `DecodingException` or JSON parse error | Invalid schema/syntax; not automatically caused by size |
| Read/response timeout | Response or bytes stalled; does not mean memory ran out |

Assign failures to **the right layer**, avoiding catch-all `onErrorResume(Throwable.class, ...)` handlers that turn failures into empty/fake-success results. For side-effecting POSTs, timeouts or truncated bodies **do not prove the server never committed**; rely on idempotency and reconciliation when outcomes are unknown.

## 5. Backpressure does not mean total memory is bounded

Distinguish three levels:

1. **Per chunk:** `Flux<DataBuffer>` represents byte regions arriving over time, not one array holding the entire file.
2. **Per element:** `Flux<ItemDto>` decodes JSON items one by one, yet each item and pipeline stage still consumes memory.
3. **Total items:** calling `collectList()` retains every element until the source completes, even if codecs never breach `maxInMemorySize`.

Memory-exploding example:

```java
import reactor.core.publisher.Mono;
import java.util.List;

Mono<List<ItemDto>> all = client.get()
        .uri("/v1/items")
        .retrieve()
        .bodyToFlux(ItemDto.class)
        .collectList(); // Retains every response item in RAM.
```

Bounded-concurrency item processing example:

```java
import reactor.core.publisher.Flux;

Flux<Void> processed = client.get()
        .uri("/v1/items")
        .retrieve()
        .bodyToFlux(ItemDto.class)
        // saveAsync is an application async method returning Mono<Void>
        // with bounded resources.
        .flatMap(item -> saveAsync(item), 4);
```

In the second snippet, `flatMap(..., 4)` bounds concurrent saves in that operator, yet **does not** cap total downloaded bytes, individual item sizes, or internal limits inside `saveAsync`. Handle per-item/batch errors, cancellation, and duplicates per business rules; `Flux<Void>` represents save completion signals rather than the final dataset.

Avoid unbounded `onBackpressureBuffer()` or `cache()` on infinite streams, which retain items on the heap. When upstream returns a massive array to a slow consumer, **cursor/limit pagination** or NDJSON/streaming endpoints with clear backpressure beat one gigantic request.

## 6. Receiving large files via `Flux<DataBuffer>` instead of `bodyToMono(byte[].class)`

For large CSV, ZIP, PDF, or binary payloads, avoid:

```java
byte[] bytes = client.get()
        .uri("/v1/exports/monthly.zip")
        .retrieve()
        .bodyToMono(byte[].class)
        .block(); // Buffers the entire file; risks hitting codec limit or heap.
```

Beyond hitting `maxInMemorySize`, holding complete files in byte arrays multiplies memory by concurrent downloads. On a 200 MiB file endpoint, just 10 concurrent buffered downloads consume roughly 2 GiB of raw arrays before counting buffers, objects, and overhead.

Instead, stream `bodyToFlux(DataBuffer.class)` to disk via Spring utilities:

```java
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

WebClient client = WebClient.create("https://files.example");
Path target = Path.of("/data/downloads/monthly.zip");

// Byte stream from the HTTP response.
Flux<DataBuffer> chunks = client.get()
        .uri("/v1/exports/monthly.zip")
        .retrieve()
        .bodyToFlux(DataBuffer.class);

// Write asynchronously to disk without materializing the ZIP as byte[].
Mono<Void> written = DataBufferUtils.write(
        chunks,
        target,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING);
```

`Mono<Void>` remains **lazy**: runtime/caller subscription triggers the actual download. This snippet illustrates the write mechanism and assumes the target directory exists and is writable. **It is not yet production-ready**, as it still needs HTTP status handling, byte quotas, timeouts, safe filenames, temp files, cleanup on error/cancel, and content verification.

The `DataBufferUtils.write(Publisher<DataBuffer>, Path, OpenOption...)` overload writes to a file path, unlike overloads writing to `OutputStream`/`WritableByteChannel` that return `Flux<DataBuffer>` for downstream handling. Check the release contract for the **exact overload and Spring version**; never inject an extra `release()` on a buffer still used by an async writer, and never leave owned buffers unreleased.

### When you need to check HTTP status before writing

Use `exchangeToMono` to inspect status and consume the response within scope:

```java
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

Path tempPath = Path.of("/data/downloads/monthly.zip.part");

Mono<Path> download = client.get()
        .uri("/v1/exports/monthly.zip")
        .exchangeToMono(response -> {
            if (!response.statusCode().is2xxSuccessful()) {
                int status = response.statusCode().value();
                // Do not buffer a huge error body just to read the status.
                return response.releaseBody()
                        .then(Mono.error(new IllegalStateException(
                                "Export API HTTP " + status)));
            }

            return DataBufferUtils.write(
                    response.bodyToFlux(DataBuffer.class),
                    tempPath,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.TRUNCATE_EXISTING)
                    .thenReturn(tempPath);
        });
```

Unlike `retrieve()`, `exchangeToMono(...)` lets the application decide how every status is handled. This callback discards the error body instead of calling `bodyToMono(String.class)`, avoiding buffering megabytes of HTML/JSON error pages. Because endpoints may return `206 Partial Content` or other statuses, tighten `is2xxSuccessful()` to match the contract: e.g., accept only `200` for non-range requests or validate `Content-Range` on `206`.

**The `.part` file is temporary data.** Promote it to the final path only after stream completion and byte/checksum verification; blocking `Files` operations like rename or metadata writes should run on an appropriate scheduler such as `Schedulers.boundedElastic()`. On error or cancellation, clean up temp files—even for mid-transfer aborts—so incomplete files are never read as successful downloads.

### Can Resource be used instead of DataBuffer?

`Resource` suits certain responses, yet never assume `bodyToMono(Resource.class)` streams without buffering across every codec and connector. For reliable **large-file writes**, prefer explicit streaming with clear buffer ownership and measured memory usage. Synchronous HTTP clients or JDK `HttpClient` use different body-streaming APIs; this lesson focuses on WebClient and Spring `DataBuffer`.

## 7. Capping **total byte count** while streaming

`maxInMemorySize` places no quota on an entire `Flux<DataBuffer>`. A server can hold the connection open and stream endlessly, growing the output file indefinitely. Count and cap actual received bytes, especially from untrusted sources.

A per-subscription byte-limiting operator:

```java
import java.util.concurrent.atomic.AtomicLong;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import reactor.core.publisher.Flux;

final long MAX_BYTES = 100L * 1024 * 1024;

Flux<DataBuffer> limitedBody = Flux.defer(() -> {
    AtomicLong seen = new AtomicLong();

    return response.bodyToFlux(DataBuffer.class)
            .<DataBuffer>handle((buffer, sink) -> {
                int size = buffer.readableByteCount();

                // Subtract to avoid integer addition overflow.
                if (size > MAX_BYTES - seen.get()) {
                    // Current chunk will not pass downstream.
                    DataBufferUtils.release(buffer);
                    sink.error(new IllegalStateException(
                            "Download exceeds 100 MiB"));
                    return;
                }

                seen.addAndGet(size);
                sink.next(buffer);
            })
            // If an operator cancels and discards unforwarded DataBuffers,
            // release discarded buffers where Reactor invokes this hook.
            .doOnDiscard(DataBuffer.class, DataBufferUtils::release);
});
```

This snippet assumes `response` comes from an `exchangeToMono(...)` callback. `Flux.defer(...)` allocates a fresh counter per subscription; sharing a single `AtomicLong` across downloads would mix byte counts across requests. `handle(...)` explicitly releases any chunk exceeding the quota **because it is not forwarded**; downstream handles consuming/releasing forwarded chunks per the writer/reader API used.

Pass `limitedBody` to `DataBufferUtils.write(..., Path, ...)` to write to disk. Any custom consumer must clearly track buffer ownership, release after use, and avoid releasing before async I/O completes.

**Limit by bytes, not just element count.** `take(1000)` only bounds 1,000 `DataBuffer` instances whose sizes vary arbitrarily; total quotas must sum `readableByteCount()`. Slow downstream consumers also prolong connection hold times, requiring timeouts and concurrency limits.

### Checking `Content-Length` is an early optimization, not sufficient proof

You can reject a response upfront when a valid `Content-Length` exceeds the quota:

```java
long announcedLength =
        response.headers().contentLength().orElse(-1L);

if (announcedLength > MAX_BYTES) {
    return response.releaseBody()
            .then(Mono.error(new IllegalStateException(
                    "Content-Length exceeds download quota")));
}
```

Yet `Content-Length` **may be absent**, may reflect encoded transfer length under content coding, or may be wrong from a buggy server. Chunked HTTP streams often omit declared length. With gzip, wire bytes and decompressed bytes can differ dramatically. Treat header checks purely as fast-fail rejections; **enforce limits on actual received/written bytes**, disk quotas, and decompressed sizes when decompressing.

## 8. Who owns `DataBuffer` and when must `release` be called?

Spring `DataBuffer` abstracts byte memory. With Reactor Netty, many buffers are **pooled and reference-counted**; memory returns to the pool for reuse once its reference count hits zero. Forgetting to release in custom code leaks memory; releasing twice or too early causes corrupt access to freed memory.

| Use case | Resource handling approach |
| --- | --- |
| `bodyToMono(MyDto.class)`, `bodyToFlux(MyDto.class)` | Message decoders and framework manage buffers per API contract; app consumes DTOs without releasing underlying `DataBuffer`s |
| `bodyToFlux(DataBuffer.class)` with custom handling | Ownership must be explicit: subscriber/utility holds and releases buffer after processing |
| `DataBufferUtils.join(...)` | Joined source buffers transfer into one owned result; consumer must release the joined buffer if reference-counted |
| `DataBufferUtils.write(..., Path, ...)` | Follow the file-write overload contract for your Spring version, handling completion/error/cancel |
| `DataBufferUtils.write(..., WritableByteChannel)` | Overload returns `Flux<DataBuffer>`; release emitted buffers once writing finishes |
| Allocating `DataBuffer` from a pooled factory | Release when no longer held; use `retain` when transferring retained references |
| Chunks dropped by filter/map or cancellation | Ensure unforwarded buffers are released; `doOnDiscard(...)` helps on supporting operators |

### Consumer reading a single chunk directly

In code consuming buffers directly, release typically sits in `finally`:

```java
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;

void processBuffer(DataBuffer buffer) {
    try {
        int readable = buffer.readableByteCount();
        // Read/process readable bytes only while holding the buffer.
        // Do not store the buffer in a cache past this method.
        System.out.println("Received chunk bytes: " + readable);
    } finally {
        DataBufferUtils.release(buffer);
    }
}
```

This pattern is for a **consumer owning the buffer**, not advice to sprinkle `doOnNext(DataBufferUtils::release)` onto arbitrary pipelines. If an async writer still needs the bytes, releasing early corrupts data. In Reactor chains, `doOnDiscard(DataBuffer.class, DataBufferUtils::release)` covers operators dropping buffers, without replacing normal consumer release responsibility.

### `DataBufferUtils.join` and bounds when aggregation is truly necessary

When a small response genuinely must be gathered to verify a signature or build a single payload, use the bounded overload:

```java
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import reactor.core.publisher.Mono;

Mono<Integer> totalBytes = DataBufferUtils.join(
        response.bodyToFlux(DataBuffer.class),
        512 * 1024)
        .map(joined -> {
            try {
                return joined.readableByteCount();
            } finally {
                DataBufferUtils.release(joined);
            }
        });
```

Note that `join` **still aggregates in memory**; `maxByteCount` rejects payloads past the threshold rather than making it streaming. With `DataBufferUtils.join(..., maxByteCount)`, accumulated buffers are cleaned up per library contract on error/cancellation, while the **resulting joined buffer** handed to the consumer must be released after use. Prefer `DataBufferUtils.release(...)` over raw Netty `ByteBuf` calls when working through Spring abstractions.

## 9. Cancellation, errors, and buffer leaks in reactive streams

A reactive stream ends in three main ways: **complete**, **error**, or **cancel**. File downloads may cancel when a user leaves, `timeout(...)` fires, the app shuts down, or the caller drops interest. In all three cases:

1. Stop consuming the response and release connections and byte buffers per contract.
2. Never treat partial temp files or metadata as successful results.
3. Never leave counters, quotas, or locks permanently held.
4. Never auto-retry a side-effecting POST when the outcome is uncertain.

`doFinally(signal -> ...)` observes `ON_COMPLETE`, `ON_ERROR`, or `CANCEL`. However, **never perform blocking file I/O directly inside a callback running on a Netty event loop**. For temp-file cleanup, use `usingWhen(...)`, an async/`boundedElastic` cleanup workflow, or an expiration reaper.

Example logging terminal signal (without blocking cleanup):

```java
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

Mono<Path> monitored = download.doFinally(signal -> {
    if (signal == SignalType.CANCEL) {
        System.err.println("Download cancelled");
    } else if (signal == SignalType.ON_ERROR) {
        System.err.println("Download failed");
    }
    // A dedicated workflow cleans up .part files and partial state.
});
```

With `exchangeToMono(...)`, **consume the response body within the publisher returned by the callback**, never retaining `ClientResponse` to read later after scope exits. `exchangeToMono`/`exchangeToFlux` help release remaining unconsumed body data when the returned publisher ends, while **buffers handed to custom consumers** remain subject to ownership contracts.

**Never catch errors and return `Mono.empty()`** if upper layers interpret that as "no error, file complete". For large downloads, failing at 95% is still a **failed download**. Keep the file under its temporary name until the stream completes cleanly and all checks pass.

## 10. Large JSON payloads: pagination, NDJSON, and SSE

Not every API can be turned into a file download. For business data, format and response shape govern streamability.

| API style | Typical media type | Appropriate consumption |
| --- | --- | --- |
| Single JSON object, a few KB | `application/json` | `bodyToMono(MyDto.class)` with tight codec limit and validation |
| Single JSON object, 30 MiB | `application/json` | Consider splitting endpoint/fields, separate file download, or controlled local limit |
| JSON array of many small objects | `application/json` with `[...]` | `bodyToFlux(MyDto.class)` if decoder supports per-item reading; avoid `collectList()` |
| NDJSON, one record per line | `application/x-ndjson` | `bodyToFlux(MyDto.class)` with compatible decoder, processing per record |
| Server-Sent Events | `text/event-stream` | `bodyToFlux(ServerSentEvent<MyDto>)` with lifecycle and reconnect policy |
| Very large CSV/PDF/ZIP | Text/binary media type | `bodyToFlux(DataBuffer.class)` writing/streaming with byte quota |
| Historical dataset, millions of rows | Pagination/cursor | Many small requests with clear retries, backpressure, and load budget |

### NDJSON per-record processing example

Server emits independent lines:

```http
HTTP/1.1 200 OK
Content-Type: application/x-ndjson

{"id":"a1","status":"READY"}
{"id":"a2","status":"READY"}
{"id":"a3","status":"FAILED"}
```

Client:

```java
import org.springframework.http.MediaType;
import reactor.core.publisher.Mono;

record JobEvent(String id, String status) {}

Mono<Void> done = client.get()
        .uri("/v1/jobs/events")
        .accept(MediaType.parseMediaType("application/x-ndjson"))
        .retrieve()
        .bodyToFlux(JobEvent.class)
        .concatMap(event -> persistEventAsync(event))
        .then();
```

Here `persistEventAsync(...)` is an application function returning `Mono<Void>`. `concatMap` preserves order and bounds concurrency at this step to one at a time, yet the system still needs deduplication/replay handling if the stream reconnects. Oversized single lines can still trip `maxInMemorySize`; cap **record size**, **total record count/duration**, and schema errors.

### SSE and unbounded streams

With SSE, responses may stay open for hours; the goal is never "wait until complete and collect into a list". Enforce controlled cancellation, bounded reconnects, event ID tracking, deduplication, and load-aware metrics. Specifically, never raise `maxInMemorySize` expecting to buffer an entire SSE stream—an infinite stream has no final size to preallocate.

**Separate transport streaming from business transactions.** Receiving an event does not mean downstream persisted it; design consumer ack/replay semantics per system requirements. That is an integration concern, not something codecs solve.

## 11. Transport, timeouts, and compression: limits outside codecs

Setting `maxInMemorySize` neither caps connections nor limits target disk files, nor guarantees the server responds in time. With Reactor Netty—a common `WebClient` transport—manage connection pools and timeouts separately.

Two-layer transport and codec configuration example:

```java
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider provider = ConnectionProvider.builder("reports-http")
        .maxConnections(40)
        .pendingAcquireTimeout(Duration.ofSeconds(1))
        .build();

HttpClient netty = HttpClient.create(provider)
        .responseTimeout(Duration.ofSeconds(15));

WebClient reportsClient = WebClient.builder()
        .baseUrl("https://reports.example")
        .clientConnector(new ReactorClientHttpConnector(netty))
        .codecs(configurer -> configurer.defaultCodecs()
                .maxInMemorySize(256 * 1024))
        .build();
```

These are **two independent control layers**:

- `maxConnections` caps connections managed by the provider per transport configuration, **not bytes per response**.
- `pendingAcquireTimeout` caps time spent waiting for a free connection, preventing runaway queues.
- `responseTimeout` bounds transport response waits per Reactor Netty semantics, **not the absolute total download time of a huge file**.
- `maxInMemorySize` bounds codec buffering, not Netty direct memory or file size.
- A logical operation may include retries or multiple calls; enforce an **overall deadline** at the application layer across the whole sequence.

Manage lifecycle disposal of `ConnectionProvider`, HTTP clients, and event-loop resources on shutdown. Never build a new provider per file-download request, which breaks connection reuse and makes global resource caps impossible. If the application already configures Reactor Netty/Boot resources, reuse existing bean/lifecycle management instead of creating two unmonitored pool hierarchies.

### Bounding total download duration

A server trickling a few bytes per second for hours may never trip certain per-read timeouts. For SLA-bound APIs, cap the entire pipeline:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;

// download is the streaming/file-writing Mono<Path> from section 6.
Mono<Path> boundedDuration = download
        .timeout(Duration.ofMinutes(2));
```

Reactor's timeout **cancels the subscription** on expiration; it does not automatically delete temp files, force the server to stop immediately, or roll back business jobs. Combine with lifecycle cleanup from section 9 and choose deadlines based on file size, real bandwidth, and product targets.

### Response compression can inflate decompressed size

If gzip responses decompress automatically in transport or codecs, wire `Content-Length` reflects compressed bytes while bytes entering decoders or written to disk reflect decompressed bytes. A few MB compressed can expand into hundreds of MB decompressed; checking `Content-Length` alone cannot bound resource cost.

Cap:

1. Actual received or written bytes at the right layer.
2. Decompressed size when handling compressed content.
3. Record count, JSON depth, or per-element size per API contract.
4. Total concurrency, duration, and storage resources.

Never manually alter `Content-Encoding` or compression settings without understanding whether the connector performs transparent decompression. In metrics, distinguish wire bytes from application-processed bytes.

## 12. Error responses can also be huge

A reporting endpoint may normally return 400 MiB files yet emit a 30 MiB HTML error page when a gateway fails. If the client unconditionally calls `retrieve().bodyToMono(String.class)` on errors to log them, the error path spikes memory or throws `DataBufferLimitException`, masking the original HTTP status.

For file-download endpoints, a clean approach is **preserving the status while discarding the error body**:

```java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

Mono<Void> checked = reportsClient.get()
        .uri("/v1/exports/42")
        .exchangeToMono(response -> {
            int code = response.statusCode().value();

            if (code >= 400) {
                return response.releaseBody()
                        .then(Mono.error(new RemoteStatusException(code)));
            }
            return response.releaseBody();
        });
```

Here `RemoteStatusException` is an application exception taking `int status`; the snippet focuses on **discarding the body**, not download handling. In real APIs, handle 3xx, 204, 206, and headers per contract. Call `releaseBody()` to free unread responses; never merely return `Mono.error(...)` while abandoning the body in manually managed paths.

### When a short error body must be read

An API may return `application/problem+json` with stable error codes. Enforce a contract cap and read safely—for example, allowing at most 8 KiB for error payloads. If upstream exceeds the cap, prefer surfacing **HTTP status + category** over decoding the entire payload.

`DataBufferUtils.join(body, 8 * 1024)` can cap error-body aggregation when genuinely needed, releasing the buffer right after parsing. Error bodies may be compressed or contain PII/tokens; never log raw bodies. With `retrieve()`, default error handling builds `WebClientResponseException` retaining error bytes; when stricter caps are needed, use `onStatus(...)` or `exchangeToMono(...)`.

**Never trigger automatic retries on codec errors.** An API returning the exact same oversized body will hit the codec cap again. For side-effecting requests, losing a response after server processing can cause retries to duplicate work; combine server-supported idempotency keys and status lookups.

## 13. Observing sizes, timings, and memory

A dashboard showing only `WebClient request count` and HTTP status hides bottlenecks when handling large payloads. Track across these axes:

| Metric group | Suggestions | Purpose |
| --- | --- | --- |
| HTTP attempt | Method, route template, response status or failure category | Separate gateway errors, HTTP codec errors, and transport failures |
| Body bytes | Actual received bytes, written file bytes, final size | Detect unexpected payload growth and quota breaches |
| Timings | Connect/acquire, TTFB, total download, disk write time | Isolate network vs. storage bottlenecks |
| Reactor Netty | Active/idle/pending connections, event-loop latency | Diagnose pools and I/O |
| Memory | Heap used, GC pause, direct/native memory (when instrumented) | Distinguish aggregation, collection leaks, and pooled buffer leaks |
| Codec | `DataBufferLimitException` count per endpoint | Detect endpoints breaching size contracts |
| Reactive pipeline | Backpressure, items/sec, concurrency, buffered items | Catch `collectList`/unbounded buffers |
| Download lifecycle | In progress, completed, cancelled, errored, expired temp files | Prevent partial files from appearing complete |
| Business operation | Correlation ID, operation ID, retries/reconciliations | Link transport failures to business outcomes |

Use low-cardinality metric labels such as dependency name, route template, and error class; **never put URLs with random IDs or operation IDs into labels**, as high cardinality overwhelms metrics backends. In logs and traces, preserve correlation IDs and attempt IDs after redacting sensitive fields. Never log raw file bytes, JSON payloads, tokens, cookies, or personal data.

### Three misinterpretations to avoid

- **"HTTP 200 means the download succeeded."** If the connection drops mid-body, codecs, parsers, or file writers fail after 200 headers arrived.
- **"No more DataBufferLimitException means no more OOM risk."** `collectList()`, application caches, direct memory leaks, and concurrency can still cause OOM.
- **"Raising the memory limit makes the server faster."** Raising the buffering cap only allows buffering more bytes; it changes neither bandwidth, server latency, nor upstream capacity.

For POST requests generating upstream reports, if `202 Accepted` returns an operation ID, the business state is PENDING; start downloading only once the status API confirms the artifact is ready. Losing a job-creation response leaves state UNKNOWN and requires idempotency/reconciliation. **Separating job submission from artifact download** keeps retries and resource bounds clean.

## 14. Testing codec limits, DataBuffer, and abnormal network behavior

Tests should prove two distinct properties: **aggregation past the limit fails**, whereas **chunked byte streaming processes responses larger than the codec limit** as long as the consumer releases buffers and enforces its own quota. Use a local HTTP server such as MockWebServer or WireMock for network paths, and Reactor `StepVerifier` for `DataBuffer` operators.

### JUnit + MockWebServer: aggregation fails, streaming succeeds

Example for Spring WebFlux 6.x, MockWebServer 4.x, and JUnit Jupiter:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferLimitException;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.web.reactive.function.client.WebClient;

class WebClientLargeBodyTest {
    @Test
    void aggregateFailsButStreamingCountsBytes() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            String payload = "a".repeat(700_000);
            server.enqueue(new MockResponse()
                    .addHeader("Content-Type", "text/plain")
                    .setBody(payload));
            server.enqueue(new MockResponse()
                    .addHeader("Content-Type", "text/plain")
                    .setBody(payload));
            server.start();

            WebClient client = WebClient.builder()
                    .baseUrl(server.url("/").toString())
                    .codecs(configurer -> configurer.defaultCodecs()
                            .maxInMemorySize(64 * 1024))
                    .build();

            assertThrows(DataBufferLimitException.class,
                    () -> client.get().uri("/large").retrieve()
                            .bodyToMono(String.class)
                            .block(Duration.ofSeconds(5)));

            Long total = client.get().uri("/large").retrieve()
                    .bodyToFlux(DataBuffer.class)
                    .map(buffer -> {
                        try {
                            return (long) buffer.readableByteCount();
                        } finally {
                            // Consumer reads buffer and releases immediately.
                            DataBufferUtils.release(buffer);
                        }
                    })
                    .reduce(0L, Long::sum)
                    .block(Duration.ofSeconds(5));

            assertEquals(700_000L, total);
            assertEquals(2, server.getRequestCount());
        }
    }
}
```

`block(...)` here is used strictly at the **JUnit** boundary, never on a reactive app's Netty event loop. The test proves streaming can read beyond 64 KiB without full-`String` aggregation; **it does not yet verify** total byte quotas, file cleanup, timeouts, or cancellation. Some versions may wrap decoder exceptions; inspect causes rather than asserting only the outer exception class.

### Testing bounded `DataBufferUtils.join`

```java
import org.junit.jupiter.api.Test;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferLimitException;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.core.io.buffer.DefaultDataBufferFactory;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class BoundedJoinTest {
    @Test
    void rejectsSevenBytesWithFiveByteLimit() {
        var factory = new DefaultDataBufferFactory();
        DataBuffer first = factory.wrap(new byte[3]);
        DataBuffer second = factory.wrap(new byte[4]);

        StepVerifier.create(DataBufferUtils.join(
                        Flux.just(first, second), 5))
                .expectError(DataBufferLimitException.class)
                .verify();
    }
}
```

When 7 total bytes exceed `maxByteCount=5`, `join` must error. For pooled buffers, add tests verifying references are released on error and cancellation; here an unpooled factory suffices to test limit logic.

### Mandatory test matrix

| Scenario | What to verify |
| --- | --- |
| 512 KiB text body, 64 KiB codec, `bodyToMono(String.class)` | Rejected by buffer limit |
| Same body via `bodyToFlux(DataBuffer.class)` | Read chunk by chunk with buffers released |
| Very long JSON array of small items | Processed incrementally; no accidental `collectList()` |
| Single JSON item exceeding codec limit | Still blocked during element decoding |
| `Content-Length` exceeding quota | Rejected early; response released |
| Chunked response without `Content-Length` | Actual-received-bytes quota still enforces cap |
| Abnormally expanding gzip | Decompressed size and storage bounded |
| HTTP error returning huge HTML | Error body not buffered; status preserved |
| HTTP 200 yet socket closes mid-body | Download fails; partial file never published |
| Cancelled subscription | Buffers/connections released; temp files cleaned up |
| Concurrent downloads | Concurrency, connection pool, and disk quotas enforced |
| Server trickles slow stream indefinitely | Overall deadline terminates transfer |
| Job-creation POST loses response | Idempotency and reconciliation prevent duplicate jobs |

`MockRestServiceServer` works well for testing Spring statuses and codecs, yet **truncated responses, slow sockets, connection pooling, and cancellation** require integration tests against real HTTP servers or fault-injecting proxies. Test concurrent requests and verify resource release, not just status assertions.

## 15. Practical scenario: two-gigabyte report export

A system allows downloading revenue reports up to **2 GiB**, with 20 concurrent users downloading. Originally the API returned a JSON array of millions of transactions; the client used:

```java
Mono<List<SaleDto>> allSales = webClient.get()
        .uri("/reports/monthly")
        .retrieve()
        .bodyToFlux(SaleDto.class)
        .collectList();
```

The team bumped `maxInMemorySize` from 256 KiB to 256 MiB. Some requests stopped throwing `DataBufferLimitException`, yet heap usage spiked and multiple downloads timed out.

### Analysis

1. `maxInMemorySize` caps decoder buffering, not `collectList()` retaining millions of `SaleDto` instances.
2. Across 20 downloads, memory and connections exhaust resources even if a single isolated test passes.
3. If upstream returns **one single giant object**, switching to `bodyToFlux(SaleDto.class)` cannot split that object into multiple valid items.
4. HTTP 200 does not verify the entire file was written and checksum-valid.
5. If `POST /reports` starts a job, timeouts can hit after the server creates it; resending with a fresh operation ID creates duplicate jobs.

### Improved design

- Change the API to pagination, NDJSON, or streamed CSV/ZIP endpoints; separate job creation from artifact download.
- For binary files, stream `Flux<DataBuffer>` into a temp file, capping **actual received bytes**, deadlines, and concurrent downloads.
- For records, use `bodyToFlux(SaleDto.class)` and process sequentially or in bounded batches instead of `collectList()`.
- Keep `maxInMemorySize` sized for **one valid JSON unit**, never scaled to the 2 GiB total file.
- Monitor heap, direct memory, disk quotas, Netty pools, p95/p99 download durations, and cancellation rates.
- Rename temp files to final destinations only after complete body verification; delete partial files on error or cancellation.
- For side-effecting report-creation commands, persist operation IDs/idempotency keys and query status before retrying undetermined outcomes.

### Self-check questions

1. Why does `bodyToFlux(DataBuffer.class)` not cap the total response at `maxInMemorySize`?
2. How does `DataBufferLimitException` differ from `OutOfMemoryError`?
3. Why can `bodyToFlux(SaleDto.class).collectList()` still consume gigabytes of heap?
4. When consuming pooled `DataBuffer` instances manually, who owns releasing them?
5. Why must a buffer not be released before asynchronous writing completes?
6. If `Content-Length` is absent or wrong, what must the quota enforce against?
7. Why can gzip cause in-memory size to far exceed wire size?
8. When a download cancels, is a `.part` file holding 95% of bytes considered successful?
9. Which two resources do `maxConnections` and `maxInMemorySize` control?
10. Does `202 Accepted` confirm the final artifact is ready to download?

**Suggested answers:** (1) Flux emits chunk by chunk; enforce a dedicated byte cap. (2) One is a codec cap, the other is true JVM memory exhaustion. (3) `collectList` accumulates every DTO. (4) The consumer or utility holding ownership per API contract. (5) The writer still needs the bytes. (6) Count actual received bytes. (7) Decompressed payloads can expand dramatically. (8) No; it must be cleaned up. (9) Connection pool and codec buffering memory. (10) No; poll job status first.

## 16. Operational checklist and references

- [ ] Distinguish `maxInMemorySize`, total body quota, heap, direct memory, and connection pools.
- [ ] Never raise codec limits excessively for file downloads or unbounded lists.
- [ ] Use `bodyToMono(Dto.class)` for small responses and `bodyToFlux(Dto.class)` for independent items without unguarded `collectList()`.
- [ ] Use `bodyToFlux(DataBuffer.class)` for large files with explicit streaming and buffer lifecycles.
- [ ] Verify ownership, release, cancellation, and `doOnDiscard` when handling pooled `DataBuffer`s directly.
- [ ] When aggregation is required, use `DataBufferUtils.join` with `maxByteCount` and release the result.
- [ ] Cap actual received bytes, including missing `Content-Length` and gzip expansion cases.
- [ ] Enforce temp files, quotas, checksums if contracted, and cleanup on error/cancel.
- [ ] Configure codecs, connection pools, timeouts, and overall deadlines independently.
- [ ] Never call `block()` or run blocking file I/O directly on Netty event loops.
- [ ] Bound error bodies tightly; never retry codec errors indefinitely.
- [ ] Separate HTTP, decode, transport, and file-write errors.
- [ ] For side-effecting POSTs, timeouts or lost responses may be UNKNOWN; use idempotency/reconciliation.
- [ ] Track download sizes, heap, direct memory, `DataBufferLimitException`, connections, and stale temp files.
- [ ] Test over-limit aggregation, streaming, byte quotas, chunked transfer, gzip, socket resets, cancellation, and concurrency.

### References

- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — request/response handling, codecs, and error handling.
- [Spring Framework — WebClient Configuration](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html) — codec and connector configuration.
- [Spring Framework — Data Buffers and Codecs](https://docs.spring.io/spring-framework/reference/core/databuffer-codec.html) — pooled buffers, `DataBuffer`, `join`, `release`.
- [Spring Framework — DataBufferUtils Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/io/buffer/DataBufferUtils.html) — `write`, `join`, `release` overloads and ownership.
- [Spring Framework — DataBufferLimitException Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/io/buffer/DataBufferLimitException.html) — buffer limit exception.
- [Project Reactor Reference Guide](https://projectreactor.io/docs/core/release/reference/) — backpressure, cancellation, and scheduling.
- [Reactor Netty HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — pools, timeouts, and I/O resources.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — content encoding, statuses, and HTTP responses.
