# Oversized Bodies, Codec Memory Limits, and Decompressed Data

> **Chapter:** Operations and Incidents  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Designing reliable HTTP clients for service integration applications, covering URIs, headers, methods, and responses through authentication, timeouts, retries, and connection management. Practicing JDK HttpClient, Spring RestClient/WebClient, error handling, observability, and testing abnormal network scenarios.  
> **Scope:** Diagnosing and preventing oversized response/request bodies, codec memory exhaustion, uncontrolled compression/decompression, unbounded streaming, and resource leaks in Java/Spring HTTP clients. Reference examples use Java 17+, Spring Framework 6.x, Spring Boot 3.x, JDK HttpClient, Reactor Netty/WebClient, Spring RestClient, Apache HttpClient 5, OkHttp, and Micrometer. API names, defaults, and meters depend on the actual version; examples serve as a design baseline and must be tested against the deployed connector.

## 1. Opening Incident: A 50 KB Response Costs a Pod Hundreds of MB

The OrderService application receives JSON from the Catalog API:

```http
GET /v1/catalog/export HTTP/1.1
Host: catalog.partner.example
Accept: application/json
Accept-Encoding: gzip
```

The server responds:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 52347
```

A response of only about **52 KB on the wire** can decompress into **100 MB of JSON**, and then parse into an object graph that consumes even more memory. If 20 calls run concurrently, the instantaneous memory demand can be far greater than `20 × 52 KB`.

Another scenario: the server returns `Transfer-Encoding: chunked`, with no `Content-Length`; the response keeps sending until the client runs out of heap. Or a WebClient reading a JSON payload of only a few hundred KB throws `DataBufferLimitException` because the codec configuration limits the data that needs to be aggregated.

At the operations level, all three may be vaguely described as "oversized body". However, the root causes, limit locations, and fixes differ:

- **Wire payload too large** relative to the provider load quota.
- **Decompressed payload too large**, even though bytes transferred over the network are small.
- **Codec aggregation limit** smaller than the content size that needs to be buffered at once.
- **Deserialized object graph** causes allocation/GC/OOM, even when the byte buffer is not yet overly large.
- **Unbounded streaming** causes disk exhaustion, backpressure, connection pinning, or infinite transfers.
- **Oversized upload request/body** creates retry replay, buffering, or uncontrolled side effects.

**Goal:** build independent limits, place them at the right layer, and verify them with tests, instead of increasing `maxInMemorySize` or `-Xmx` until the application "works".

### 1.1. Learning Objectives

After this lesson, you can:

1. Distinguish `Content-Length`, wire bytes, compressed bytes, decoded bytes, character count, and object graph size.
2. Understand the meaning of `DataBufferLimitException` and Spring codecs' `maxInMemorySize`.
3. Choose bounded aggregation, quota-enforced streaming, pagination, or rejection according to the endpoint contract.
4. Control gzip/deflate/br/zip bombs, expansion ratios, and nested archives using post-decompression budgets.
5. Implement bounded reading with JDK HttpClient/RestClient/OkHttp and handle DataBuffer ownership in WebClient.
6. Distinguish local limits, upstream `413`, corrupt compression streams, timeouts, and OutOfMemoryError.
7. Measure encoded/decoded bytes, allocation, GC, direct memory, body lifetime, and concurrent call count.
8. Write unit/integration tests for wrong Content-Length, unbounded chunked responses, small gzip payloads expanding hugely, slow bodies, cancellation, and cleanup.
9. Handle production incidents without disabling protections or replaying unsafe POSTs.

## 2. Which Layers Does an HTTP Body Pass Through?

```mermaid
flowchart LR
    A["Origin bytes"] --> B["HTTP/2 frames / HTTP/1.1 chunks"]
    B --> C["Transport buffers"]
    C --> D["Content decoding gzip/br/deflate"]
    D --> E["Codec buffer / aggregate"]
    E --> F["JSON/XML/Protobuf decoder"]
    F --> G["DTO object graph"]
    G --> H["Business mapping / persistence"]
    C -. "Wire budget" .-> W["Encoded bytes"]
    D -. "Inflation budget" .-> X["Decoded bytes"]
    E -. "Codec maxInMemorySize" .-> Y["Aggregate capacity"]
    G -. "Object/field limits" .-> Z["Heap & CPU budget"]
```

Not all layers necessarily exist in a single configuration: JDK HttpClient `BodyHandlers.ofString()` and the Spring WebClient codec are two different pipelines; an HTTP client may auto-decompress gzip, or leave decoding to the application. Therefore, the first step when investigating is determining **whether bytes are counted before or after decompression**, and which body handler/codec is actually invoked.

### 2.1. Six Quantities Commonly Confused

| Quantity | Example | Common Mistake |
| --- | --- | --- |
| Transfer bytes | Bytes on HTTP transport, including framing | Confusing with `Content-Length` or JSON size |
| Encoded representation bytes | 52 KB gzip file | Assuming this is post-decompression memory |
| Decoded bytes | 100 MB UTF-8 JSON after gzip | Leaving unbounded because wire size is small |
| Codec aggregation | Bytes/DataBuffers or objects to collect | Raising the cap to GBs to decode one field |
| Character/code point count | A Unicode string after UTF-8 decode | Confusing byte count with Java String length |
| Deserialized object graph | DTOs, collections, indexes, temporary strings | Assuming 100 MB JSON only costs 100 MB heap |

In particular, `Content-Length` describes the size of the corresponding **message content representation** at the HTTP layer, which may be **compressed content** if `Content-Encoding: gzip` is present. It does not declare the post-decompression size. When HTTP/1.1 chunked or HTTP/2 is used, a useful full-size header may not exist.

### 2.2. Auto-Decompression Changes the Observation Point

```text
Client A: receives raw gzip 50 KB -> application decompresses manually
Client B: HTTP transport auto-decompresses -> app sees 100 MB body
Client C: proxy decompresses then sends plain JSON -> app receives 100 MB on the wire
```

All three configurations may return the same DTO, but the counters and limit locations are not identical. Do not name a metric `response.bytes` without defining whether it measures **encoded** or **decoded** bytes.

### 2.3. Multipart, Streams, and Concurrent Responses

Approximate memory footprint does not depend on a single response alone:

\[
M_{\text{peak}}\approx
N_{\text{concurrent}}\times
(M_{\text{buffers}}+M_{\text{decoder}}+M_{\text{objects}}) + M_{\text{baseline}}
\]

This is an estimate for capacity awareness, not an exact predictive formula. Off-heap Netty direct buffers, GC allocation bursts, TLS buffers, and downstream queues can push RSS even higher. Concurrency caps and streaming ownership matter just as much as body size limits.

## 3. Designing a Multi-Layer Size Budget

### 3.1. Example Policy for a JSON API

Suppose the Catalog API has a contract returning at most a few thousand items per page:

| Boundary | Example Budget | Enforcement |
| --- | ---: | --- |
| Response headers | 16 KiB total headers | HTTP parser/proxy/client limit |
| Encoded body (wire content) | 2 MiB | Transport-level count or trusted proxy |
| Decoded/decompressed body | 16 MiB | Counter **after all content decoders** |
| Codec aggregate in-memory | 2 MiB per value/aggregate | Per-endpoint Spring codec config |
| JSON string token | 64 KiB | Parser stream constraints |
| Nesting depth | 64 levels | Parser constraints |
| Items per page | 2,000 | Schema/business validation |
| Concurrent downloads | 8 per instance | Bulkhead |
| Total logical deadline | 10 seconds | End-to-end deadline/cancellation |

All numbers above are **illustrative**, not standard defaults. If decoding an entire 16 MiB response into a `Mono<List<ItemDto>>`, a 2 MiB codec cap may block before the business parser receives the data; if a 16 MiB aggregate is genuinely required, raise the cap **in a controlled way with memory concurrency accounted for**, or switch to smaller pages/streaming.

### 3.2. Rules for Applying Limits

1. **Header precheck:** if `Content-Length` is valid and exceeds the encoded budget, reject early.
2. **Streaming encoded count:** count actual bytes, even when `Content-Length` is missing or wrong.
3. **Decompression count:** count bytes **after** the gzip/deflate/br decoder, stopping when the decoded budget is exceeded.
4. **Codec aggregate cap:** restrict buffering per value/response appropriate for the pipeline.
5. **Schema/decoder limits:** limit nesting, string lengths, arrays, and total fields/items.
6. **Concurrency/time/disk budgets:** total resource budget across N concurrent requests and stream lifetimes.

Do not use a single generic `maxResponseSize` number without defining where it applies.

### 3.3. Enforce Limits Even Before Content-Length Is Known

Anti-pattern:

```java
if (response.headers().firstValue("Content-Length")
        .map(Long::parseLong).orElse(0L) <= maxBytes) {
    return response.body(); // Does not limit actual bytes read.
}
```

A response without the header defaults to 0 and can be infinitely long. `Content-Length` can also be wrong, modified by a proxy, or represent the compressed body representation. The header is a **fail-fast hint**, not proof that the body is safe.

### 3.4. Expansion Ratio Does Not Replace an Absolute Decoded Limit

Example:

```text
encoded bytes  = 50 KB
decoded bytes  = 100 MB
ratio          ~= 2000:1
```

A ratio guardrail like `decodedBytes > 100 * encodedBytes` can help detect anomalies, but it is insufficient:

- Just 1 encoded byte creates a near-zero denominator.
- A legitimate payload can compress very well.
- A 100 MB encoded, 500 MB decoded payload is only a 5:1 ratio yet still dangerous.
- During streaming, total encoded bytes may not yet be known while the decoder is receiving data.

**A hard decoded byte cap is required** even when a ratio cap is in place. For nested archives, also set caps on **depth**, **entry count**, and **cumulative total decoded bytes**.

### 3.5. Budgets Must Match the Operation Class

A status-check endpoint might be capped at 64 KiB, whereas a legitimate file export can reach 500 MiB while **streaming straight to storage with a disk quota**, without aggregating on the heap. Do not raise the global codec cap to 512 MiB just because one endpoint downloads files; doing so allows every other endpoint to hold larger buffers.

## 4. Headers and Protocol: Knowing Size Ahead of Time Does Not Mean Trusting It

### 4.1. `Content-Length`

```http
HTTP/1.1 200 OK
Content-Length: 1048576
Content-Type: application/json
```

If an endpoint only allows 128 KiB encoded, it can reject as soon as headers are read. However, actual bytes must still be checked afterward. Do not trust a negative, overflowed, malformed, or duplicate conflicting value; standard HTTP parsers typically reject invalid framing, yet the application should never parse ambiguous values on its own.

### 4.2. HTTP/1.1 `Transfer-Encoding: chunked`

```http
HTTP/1.1 200 OK
Transfer-Encoding: chunked
Content-Type: application/json
```

No total body size is declared up front. Each chunk may be small while the total is infinite. The counter must sum the **content bytes** actually received across the entire response (and decoded bytes if compressed), using `long`, rather than capping **per-chunk** size alone.

### 4.3. HTTP/2 and HTTP/3

Framing uses DATA frames and flow control rather than HTTP/1.1 chunked encoding. An HTTP/2 stream can keep transmitting data for minutes. Limits must follow the **HTTP message/stream lifetime** and combine backpressure, connection/stream concurrency, deadlines, and cancellation.

### 4.4. Content-Type Does Not Guarantee a Safe Body

A server may declare `application/json` yet send HTML, binary data, or deeply nested JSON. Codecs must be selected based on the expected contract; validate MIME type and schema instead of "best-effort parsing" into an arbitrary object graph. For an endpoint expecting `application/problem+json` on errors, apply an error-body budget as well; a tens-of-MB error page must not bypass limits just because the HTTP status is 500.

### 4.5. Status Code 413 vs. Local Oversized Body

`413 Content Too Large` is an HTTP response emitted by a server/proxy when the **request body sent by the client** exceeds its limit. If the HTTP client downloads a 10 MiB **response** when the application only allows 1 MiB, the client should fail locally with an exception or domain error such as `REMOTE_RESPONSE_TOO_LARGE` without receiving HTTP 413 from upstream.

**Do not emit a `provider.status=413` metric for a local event that aborted downloading a response.** If your caller is an internal REST API, map the error appropriately per contract, but distinguish a local outbound capacity failure from an inbound request-body violation in logs/traces.

### 4.6. Error Bodies Must Also Be Bounded

An HTTP 500 can return a 100 MB HTML stack trace generated by a reverse proxy. Common code:

```java
if (status >= 400) {
    String error = readEntireBodyAsString();
    throw new ProviderError(error);
}
```

On error paths, usually only status, safe headers, a bounded prefix, and Problem Details parsing **within limits** are needed. Do not retain/log the entire error body, and do not mark truncated remote error JSON as valid.

## 5. Gzip/Deflate/Br, Nested Archives, and Decompression Bombs

### 5.1. `Content-Encoding` Is the Representation Layer

```http
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 52000
```

An application may request gzip via `Accept-Encoding`. Some clients handle compression/decompression automatically while others require explicit configuration; `br`/`zstd` cannot be assumed to have identical support across JDK, OkHttp, Apache HC5, and Reactor Netty. When changing backends, re-test auto-decompression and the point of measurement.

### 5.2. Gzip Bomb

A string with massive character repetition compresses extremely well:

```text
wire body ~ 10 KiB
gzip decoded body ~ 10 MiB
decoded JSON object graph ~ tens of MiB
```

An attacker does not need to send a 1 GB file. Sending a highly compressible payload suffices to push the HTTP client past its codec cap, cause excessive allocation, or trigger OOM. Never decompress into an unbounded `ByteArrayOutputStream` and check `decoded.length` afterward — that is already too late.

### 5.3. Correct Order

```text
encoded stream:
  count raw bytes (bounded)
    -> decompressor
      -> count decoded bytes (bounded)
        -> parser with token/nesting constraints
          -> bounded model/processing
```

If the client auto-decompresses **before the application sees the body**, a wrapper around the returned InputStream may only count decoded bytes. To measure raw wire bytes accurately, hook at the transport/proxy before the content decoder. Do not record inferred compressed bytes from `Content-Length` as actual raw bytes for every connection.

### 5.4. Nested ZIP/Tar/Archives Differ from Gzip Content-Encoding

An HTTP body can be a ZIP file; after downloading, the application extracts 100,000 entries itself. HTTP codec limits only guard the compressed ZIP on the wire, **not** extracting file entries. When processing archives, limit:

- Total size of all extracted entries.
- Individual entry size.
- Entry count.
- Nested archive depth.
- Expansion ratio and maximum runtime.
- Disk quota, paths, and write permissions (zip slip, symlinks, traversal).
- Concurrency and cleanup on failure.

A compressed response body can also contain further compressed archives; decoded byte budgets must be accounted for correctly at each layer.

### 5.5. "Double Decompression" Is Also a Bug

If the HTTP client has already auto-decompressed gzip and removed `Content-Encoding` or adjusted headers per library behavior, the application must not unconditionally wrap the body in another `GZIPInputStream`. That causes `Not in GZIP format` errors or double-decodes data against the wrong contract. Test:

1. Gzip response with auto-decompress enabled.
2. Gzip response with auto-decompress disabled.
3. Unsupported `Content-Encoding`.
4. Corrupt/truncated gzip.
5. Header claiming gzip when the body is not gzip.

**Do not hand-roll a gzip parser** when the library provides a trusted decoder; place limits properly **after** the decoder.

## 6. Spring WebClient: Why Does DataBufferLimitException Occur?

### 6.1. Codec Aggregation Is the Usual Trigger

Spring WebFlux/WebClient limits the number of bytes that can be buffered when a codec needs to aggregate data. When exceeded, you typically see:

```text
org.springframework.core.io.buffer.DataBufferLimitException:
Exceeded limit on max bytes to buffer
```

The default limit in Spring WebFlux has historically been **256 KiB** for many codec buffering scenarios; the exact value and behavior depend on the Spring version and configuration. This is **not a hard cap on all network bytes, all ObjectDecoders, or every streaming pipeline**.

It can occur when:

- `bodyToMono(String.class)`, `bodyToMono(byte[].class)`, or a DTO decoder must aggregate.
- `DataBufferUtils.join(...)` aggregates buffers.
- A JSON value/object/array is buffered by design in the codec.
- A response error body is handled by `retrieve()` default error mapping, depending on version.
- Multipart/form codecs buffer parts.

### 6.2. Distinguish Three Types of Limits

| Limit | What Is Limited? | Stops a Decompression Bomb? |
| --- | --- | --- |
| HTTP parser headers/chunks | Headers, framing, or individual chunk size | Not sufficient |
| WebFlux codec `maxInMemorySize` | Bytes aggregated per codec operation | Can stop a large aggregate, **does not** protect all streaming/chunk flows |
| Explicit decoded byte counter | Total decoded bytes on the operation stream | Yes, if placed **after** content decoding |

**Do not treat raising the codec cap to 50 MB as the default fix.** It allows a caller to retain more heap data; under concurrency, memory pressure multiplies.

### 6.3. Configuring Per WebClient

```java
import org.springframework.web.reactive.function.client.WebClient;

WebClient catalogClient = WebClient.builder()
        .baseUrl("https://catalog.partner.example")
        .codecs(configurer ->
                configurer.defaultCodecs()
                        .maxInMemorySize(512 * 1024))
        .build();
```

This example sets roughly **512 KiB** for codec aggregation cases governed by this configuration. It does not limit total bytes of a streaming `Flux<DataBuffer>`, is not a disk quota, and is not a parsed object-count cap.

If the application talks to multiple providers/endpoints, separate clients/policies: a small JSON client with a low cap; a media/download client using streaming and size quotas. Avoid a very large global cap across all WebClients.

### 6.4. Spring Boot Property

In Spring Boot 3.x, a common shared property is used:

```yaml
spring:
  codec:
    max-in-memory-size: 512KB
```

This setting applies to **codec configuration within auto-configuration scope**; a manually constructed `WebClient.builder()` outside Boot customizers may not pick up the configuration you expect. For WebClients built via an auto-configured `WebClient.Builder`, verify the effective config and test at runtime. Do not rely on the property name alone to assume all transports, servers, and custom codecs are bounded.

### 6.5. Aggregation Is Not Required for Every Response

```java
// Convenience API; usually needs to aggregate the entire JSON representation.
Mono<CatalogDto> dto = catalogClient.get()
        .uri("/v1/catalog/export")
        .retrieve()
        .bodyToMono(CatalogDto.class);
```

For an API returning a single huge JSON object, `bodyToMono` can consume massive memory; switching to `Flux<CatalogDto>` does not automatically guarantee streaming **one giant object** item by item. For useful streaming, the server must support a schema/format such as NDJSON, SSE, array streaming with a matching decoder, or pagination. Understanding the **token/value unit** buffered by the codec is essential.

### 6.6. DataBufferLimitException Is Not Always HTTP 413

If WebClient reads a 200 response and the codec limit is exceeded:

```text
HTTP status received: 200
local decoding/aggregation: DataBufferLimitException
business outcome: REMOTE_RESPONSE_TOO_LARGE / CODEC_LIMIT_EXCEEDED
```

The caller receives an exception instead of a DTO. Never handle it with `onErrorReturn(new CatalogDto())` and treat synchronization as complete; if data is missing, the job must become FAILED/DEFERRED/PARTIAL according to the domain contract.

## 7. Detecting Post-Decode Memory Spikes Beyond Just the Codec

### 7.1. A JSON Object Graph Can Be Larger Than Raw JSON

An 8 MiB JSON array can allocate:

- Arrays/lists/maps/DTO instances.
- Java Strings and char/byte arrays.
- Jackson intermediate buffers/tokens.
- DTO copies during validation and mapping.
- Caches/indexes, boxed primitives, and metadata.

Peak memory also depends on concurrent calls and GC lifetime. `maxInMemorySize=16MB` does not promise the heap will use at most 16 MB.

### 7.2. JSON Nesting, String Length, and Collection Counts

Use Jackson stream read constraints when supported by the version (Jackson Core 2.15+ provides `StreamReadConstraints`):

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.ObjectMapper;

StreamReadConstraints constraints =
        StreamReadConstraints.builder()
                .maxNestingDepth(64)
                .maxStringLength(64 * 1024)
                .maxNumberLength(128)
                .build();

JsonFactory factory = JsonFactory.builder()
        .streamReadConstraints(constraints)
        .build();

ObjectMapper mapper = new ObjectMapper(factory);
```

**Scope warning:** ensure this ObjectMapper/JsonFactory is **actually used by the WebClient/RestClient codec** (or standalone stream parser), not instantiated and left uninjected. Token limits do not replace total decoded bytes, total array elements, or business object counts; an array containing millions of tiny objects still requires an overall guardrail.

### 7.3. XML, Protobuf, CSV, and Other Parsers

- XML: limit entity expansion, external entities/XXE, nesting, document size, and parser resources; enable secure processing.
- Protobuf: message size, recursion limit, and stream framing.
- CSV: row count, field length, column count, encoding, and streaming parser.
- NDJSON: bounded line length + total stream bytes/records/time.
- Multipart: per-part and total quotas.

Do not apply JSON parser constraints and declare all content types safe.

### 7.4. Counting Records After Decode

```text
decoded bytes <= 16 MiB
record count <= 2,000
individual field length <= 64 KiB
nested depth <= 64
deadline <= 10s
```

These limits protect different dimensions. For example, 100,000 tiny JSON records can stay under 16 MiB yet breach a business cap designed to prevent a DB write flood; conversely, a single huge string can breach the string cap even when total bytes remain under the max.

## 8. Spring WebClient: Streaming Bodies and DataBuffer Release Responsibility

### 8.1. `Flux<DataBuffer>` Is Not Automatically a Hard Size Limit

```java
Flux<DataBuffer> data = client.get()
        .uri("/v1/exports/latest")
        .retrieve()
        .bodyToFlux(DataBuffer.class);
```

This snippet merely represents a stream of chunks/buffers. It does not enforce a total body quota on its own. Nor should it be turned into:

```java
return data.collectList(); // Holds every DataBuffer in RAM.
```

With Netty pooled buffers, retaining/aggregating without releasing also risks direct memory leaks. You need a pipeline with a **per-subscription byte counter**, concurrency cap, buffer release, and a downstream consumer respecting backpressure.

### 8.2. A Bounded Byte Flux After Transport Decoding

```java
import java.util.concurrent.atomic.AtomicLong;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;

public final class BoundedReactiveBody {
    public static Flux<byte[]> download(
            WebClient client, long maxDecodedBytes) {
        return limit(client.get()
                .uri("/v1/exports/latest")
                .retrieve()
                .bodyToFlux(DataBuffer.class), maxDecodedBytes);
    }

    public static Flux<byte[]> limit(
            Flux<DataBuffer> source, long maxDecodedBytes) {
        if (maxDecodedBytes < 0) {
            return Flux.error(new IllegalArgumentException(
                    "maxDecodedBytes must be nonnegative"));
        }

        return Flux.defer(() -> {
            AtomicLong consumed = new AtomicLong();
            return source.<byte[]>handle((buffer, sink) -> {
                        try {
                            int n = buffer.readableByteCount();
                            long current = consumed.get();
                            if (n > maxDecodedBytes - current) {
                                sink.error(new BodySizeExceededException(
                                        "Decoded response exceeds limit"));
                                return;
                            }
                            byte[] chunk = new byte[n];
                            buffer.read(chunk);
                            consumed.addAndGet(n);
                            sink.next(chunk);
                        } finally {
                            DataBufferUtils.release(buffer);
                        }
                    })
                    .doOnDiscard(DataBuffer.class,
                            DataBufferUtils::release);
        });
    }
}

class BodySizeExceededException extends RuntimeException {
    public BodySizeExceededException(String message) {
        super(message);
    }
}
```

**Example scope:**

- `Flux.defer` creates a counter **per subscription**; never share an `AtomicLong` across requests.
- `DataBufferUtils.release` in `finally` frees the consumed buffer on both normal and error paths. `doOnDiscard` cleans up buffers discarded by operators that support discard semantics; it is not guaranteed to rescue leaks across all custom operators.
- A `byte[]` chunk still allocates on the heap; use for payloads with finite chunk sizes and chunk-by-chunk consumers. For very large files, prefer streaming write APIs/paths with clear ownership instead of making multiple copies.
- The counter measures bytes **presented by `DataBuffer` to the application**. If Reactor Netty is configured to auto-decompress before emitting DataBuffers, those are decoded representation bytes; otherwise, they are encoded bytes. **Never assert "always decoded"** without testing the connector configuration.
- If upstream blocks or cancels, the subscription must release network resources. Test under slow-body, error, and cancellation conditions.
- If the server returns an HTTP error, `retrieve()` handles status per Spring semantics; error bodies must also be bounded. A status-aware response example appears below.

For downloaded files, add a **disk quota** and completion deadline. Do not call `collectList()`/`reduce(ByteArrayOutputStream)` and treat it as bounded streaming; that is heap aggregation.

### 8.3. Limit at the Right Stage: Before or After Decompression?

```text
Netty raw compressed bytes -> decompressor -> DataBuffers -> counter
                           ^
                      raw budget
                                           ^
                                      decoded budget
```

To enforce both quotas, you need instrumentation/hooks at the raw channel/HTTP codec or an egress proxy capping compressed bytes, plus a decoded counter before the parser. If middleware decompresses before the app receives the body, a WebClient `ExchangeFilterFunction` seeing only `ClientResponse`/decoded bodies may not measure raw wire bytes. **Do not record Content-Length as a measurement of actual raw bytes.**

### 8.4. Aggregating a Bounded DTO

```java
WebClient tinyJsonClient = WebClient.builder()
        .baseUrl("https://inventory.partner.example")
        .codecs(c -> c.defaultCodecs()
                .maxInMemorySize(256 * 1024))
        .build();

Mono<ItemDto> item = tinyJsonClient.get()
        .uri("/v1/items/{id}", "item-42")
        .retrieve()
        .bodyToMono(ItemDto.class);
```

A small DTO with a stable schema fits `bodyToMono`. If an endpoint can return a multi-MB list, move to pagination or a streamable format instead of increasing the global cap. Even when the codec cap applies, keep max nesting/string limits and business data validation.

### 8.5. `exchangeToFlux` for Per-Status Response Policies

```java
Flux<byte[]> result = client.get()
        .uri("/v1/exports/latest")
        .exchangeToFlux(response -> {
            if (response.statusCode().is2xxSuccessful()) {
                return BoundedReactiveBody.limit(
                        response.bodyToFlux(DataBuffer.class),
                        16L * 1024 * 1024);
            }
            return Flux.error(new IllegalStateException(
                    "Provider HTTP status "
                            + response.statusCode().value()));
        });
```

This example reuses `BoundedReactiveBody.limit` from Section 8.2, keeping counting, release, and quotas consistent. In production, replace `IllegalStateException` with a typed provider error and suitable metric; the goal here is to avoid aggregating error bodies automatically. `exchangeToFlux` defines a contract to release the body when the returned publisher completes per Spring API semantics. With custom raw responses, still verify ownership/discard/cancel and error-body behavior on your specific version.

### 8.6. Do Not Equate DataBufferLimitException with OOM

- `DataBufferLimitException`: proactive Spring codec/storage guardrail preventing aggregation larger than configured.
- `OutOfMemoryError: Java heap space`: heap cannot satisfy allocations/retained data.
- `OutOfMemoryError: Direct buffer memory` or Netty native memory errors: off-heap/direct memory pressure.
- Container `OOMKilled`: total resident memory exceeds cgroup/OS limit; the JVM may not even have time to log an OOME.

Increasing the codec cap can make `DataBufferLimitException` disappear while making OOM/GC worse. That is not a real improvement if business SLOs and resource headroom degrade.

## 9. JDK HttpClient: Never Let a BodyHandler Aggregate Without Bounds

### 9.1. BodyHandlers Have Different Characteristics

| Handler | Behavior | Risk |
| --- | --- | --- |
| `BodyHandlers.ofString()` | Converts response to String | Accumulates body, charset decode/copy on heap |
| `BodyHandlers.ofByteArray()` | Aggregates bytes in heap | Unbounded body causes heap pressure/OOM |
| `BodyHandlers.ofInputStream()` | Future returns stream for app to read | Caller must consume/close and limit total |
| `BodyHandlers.ofFile(path)` | Writes directly to file | Disk quota, cleanup, and exposure if saved wrongly |
| `BodyHandlers.discarding()` | Discards body from business logic | Still needs transport/time budgets; unusable if data is needed |
| Custom `BodySubscriber` | Can enforce API-level bounds/streaming | Complex; requires testing backpressure/cancel/release |

`HttpResponse<InputStream>` may yield response headers before the entire stream finishes reading. **Returning from `send` does not mean the body has been fully consumed** with `ofInputStream()`. Do not measure full-body latency solely up to obtaining the response object.

### 9.2. Reading with an Actual Byte Limit

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;

public final class BoundedBodyReader {
    public static byte[] readAtMost(
            InputStream input, long maxBytes)
            throws IOException {
        if (maxBytes < 0 || maxBytes > Integer.MAX_VALUE) {
            throw new IllegalArgumentException(
                    "In-memory buffer limit out of range");
        }
        try (ByteArrayOutputStream out =
                new ByteArrayOutputStream()) {
            byte[] chunk = new byte[8192];
            long used = 0;
            int n;
            while ((n = input.read(chunk)) != -1) {
                if (n > maxBytes - used) {
                    throw new BodySizeExceededIOException(
                            "Decoded body exceeds configured budget");
                }
                out.write(chunk, 0, n);
                used += n;
            }
            return out.toByteArray();
        }
    }
}

class BodySizeExceededIOException extends IOException {
    public BodySizeExceededIOException(String message) {
        super(message);
    }
}
```

**Note:** This example performs **bounded** heap aggregation (and `toByteArray()` makes an extra copy). Use only for small budgets; for 500 MiB downloads, do not set `maxBytes=500_000_000` and return `byte[]` — stream to a file/object storage sink with a quota instead. Use `n > maxBytes - used` to prevent integer overflow; `used` is tracked as a `long`.

### 9.3. Attaching a Bounded Reader to the JDK Client

```java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.URI;
import java.time.Duration;
import java.io.InputStream;

HttpClient http = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://catalog.partner.example/v1/items"))
        .timeout(Duration.ofSeconds(5))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<InputStream> response = http.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    if (response.statusCode() != 200) {
        // Do not aggregate error body without bounds.
        throw new IllegalStateException(
                "Unexpected HTTP status " + response.statusCode());
    }
    byte[] bytes = BoundedBodyReader.readAtMost(
            body, 2L * 1024 * 1024);
    // Decode/validate bounded JSON here.
}
```

This simple example does not handle `Content-Encoding: gzip`; if the server returns raw gzip, add a decoder with bounded decompressed bytes per Section 10 and verify whether the HTTP client auto-decompresses. Connect timeout and request timeout are distinct; for streaming bodies, design an **overall deadline** covering the full consumption phase instead of assuming `request.timeout` protects a consumer holding an InputStream open for minutes.

### 9.4. HTTP 200 Does Not Guarantee a Complete Body

A server can send `200` headers and then truncate the body mid-stream, send a corrupt gzip checksum, or time out on the stream. Business status must transition to SUCCESS **only after the body has been fully read, validated, and persisted**, never immediately upon `response.statusCode()==200`.

### 9.5. When BodyHandler Writes Directly to a File

`BodyHandlers.ofFile` avoids aggregating the entire payload on the heap, but it does not block unbounded files. If you need quotas/hard disk reservations, write a custom bounded stream/file writer using a temp file and atomic commit after body completion. Never expose an incomplete file as an official downloaded artifact.

## 10. Two-Layer Byte Counting with Gzip: Standalone Java Example

### 10.1. InputStream Limiting Bytes Before the Decoder

```java
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Objects;

public final class StrictLimitedInputStream extends FilterInputStream {
    private final long maxBytes;
    private long used;

    public StrictLimitedInputStream(InputStream input, long maxBytes) {
        super(Objects.requireNonNull(input));
        if (maxBytes < 0) {
            throw new IllegalArgumentException("maxBytes");
        }
        this.maxBytes = maxBytes;
    }

    @Override
    public int read() throws IOException {
        int value = in.read();
        if (value == -1) {
            return -1;
        }
        if (used >= maxBytes) {
            throw new BodySizeExceededIOException(
                    "Input stream byte limit exceeded");
        }
        used++;
        return value;
    }

    @Override
    public int read(byte[] b, int off, int len) throws IOException {
        Objects.checkFromIndexSize(off, len, b.length);
        if (len == 0) {
            return 0;
        }
        long remaining = maxBytes - used;
        int maxRead = remaining >= len
                ? len
                : (int) remaining + 1; // Extra byte detects overflow.
        int n = in.read(b, off, maxRead);
        if (n <= 0) {
            return n;
        }
        if (n > remaining) {
            throw new BodySizeExceededIOException(
                    "Input stream byte limit exceeded");
        }
        used += n;
        return n;
    }

    @Override
    public long skip(long n) throws IOException {
        if (n <= 0) {
            return 0;
        }
        byte[] discard = new byte[8192];
        long skipped = 0;
        while (skipped < n) {
            int wanted = (int) Math.min(
                    (long) discard.length, n - skipped);
            int count = read(discard, 0, wanted);
            if (count == -1) {
                break;
            }
            skipped += count;
        }
        return skipped;
    }

    public long consumedBytes() {
        return used;
    }
}
```

The `FilterInputStream` wrapper is responsible for closing the underlying stream when the wrapper closes (per `FilterInputStream.close`). When wrapping with `GZIPInputStream`, close the outermost stream in try-with-resources. Override `skip` to use quota-checked `read` instead of `in.skip` directly so callers cannot inadvertently bypass the budget. The wrapper reads at most one byte past the budget to detect an overflow rather than downloading a huge body before rejecting.

**Implementation limitation:** Reading an `InputStream` can block indefinitely if the transport lacks read/overall deadlines. Programs must enforce deadlines/cancellation, not byte quotas alone. If the decoder performs buffered read-ahead, `consumedBytes()` reflects source bytes read by the decoder at that instant, not necessarily all transport bytes buffered in the kernel.

### 10.2. Applying Separate Encoded and Decoded Caps

```java
import java.io.InputStream;
import java.util.zip.GZIPInputStream;

static byte[] decodeGzipWithBudgets(
        InputStream rawEncoded,
        long encodedMax,
        long decodedMax) throws java.io.IOException {
    try (StrictLimitedInputStream encoded =
                 new StrictLimitedInputStream(
                         rawEncoded, encodedMax);
         GZIPInputStream inflated = new GZIPInputStream(encoded)) {
        return BoundedBodyReader.readAtMost(
                inflated, decodedMax);
    }
}
```

These are two separate quotas:

1. `StrictLimitedInputStream` bounds **encoded bytes** pulled from the source by the gzip reader.
2. `BoundedBodyReader` bounds **decoded bytes** before further allocation.

`GZIPInputStream` can read ahead, so a slight discrepancy may exist between raw bytes read and bytes inflated at any given moment. This snippet omits a ratio guardrail or max compression member count; add them if your threat model requires them.

### 10.3. Selecting a Decoder by Allowed Content-Encoding

Do not accept arbitrary `Content-Encoding` headers and attempt to decode them indiscriminately:

```text
Content-Encoding: identity -> count as decoded bytes
Content-Encoding: gzip     -> gzip decoder + decoded cap
Content-Encoding: br       -> only if installed/supported
Content-Encoding: deflate  -> verify standards/client behavior
Content-Encoding: unknown  -> reject or handle per explicit contract
```

If multiple encodings are stacked, process them in reverse order of compression and enforce caps **after each stage** or at pipeline output; nested encodings increase CPU/memory cost. Never brute-force decode untrusted payloads by trying dozens of algorithms automatically.

### 10.4. Encoded Caps Cannot Be Inferred from Decoded Caps

An uncompressed 20 MB response violates both a 2 MB encoded cap and a 16 MB decoded cap; a 10 KB gzip expanding to 100 MB violates only the decoded cap. If the transport auto-decompresses before handing off the stream, an application-level encoded wrapper is actually measuring decoded bytes: name your meters and configure policies accurately so you do not create a false sense of dual-layer protection.

## 11. Spring RestClient/RestTemplate: Prefer Bounded Response Streams

### 11.1. DTO/`byte[]` Convenience Methods May Aggregate

```java
byte[] body = restClient.get()
        .uri("/v1/large-export")
        .retrieve()
        .body(byte[].class);
```

For large bodies, this can aggregate the entire response onto the heap. Depending on the request factory, decompression, interceptors, and error handlers may buffer further. `RestClient` is a facade; always test the actual underlying JDK/Apache HC5 request factory.

### 11.2. `exchange` and Processing the Body Inside the Callback

```java
import java.io.InputStream;
import org.springframework.web.client.RestClient;

byte[] bounded = restClient.get()
        .uri("/v1/items")
        .exchange((request, response) -> {
            if (response.getStatusCode().value() != 200) {
                throw new IllegalStateException(
                        "Unexpected provider HTTP status "
                        + response.getStatusCode().value());
            }
            try (InputStream input = response.getBody()) {
                return BoundedBodyReader.readAtMost(
                        input, 512L * 1024);
            }
        });
```

Process all content inside the callback scope while the response remains open; do not return the `InputStream` outside the callback to use after the response lifecycle ends. `exchange` bypasses some default status-handler behavior of `retrieve`, so provide error mapping per contract. If the HTTP factory auto-decompresses, determine whether `response.getBody()` delivers encoded or decoded bytes.

### 11.3. Response Size Checks in Interceptors

An interceptor can inspect headers, but **cannot turn `Content-Length` into absolute protection**. To enforce body quotas, wrap the stream or use an appropriate request factory/decompressor while preserving cleanup. If a logging interceptor reads the entire body via `copyToByteArray` for logging, it becomes an independent source of OOM even when business code streams.

### 11.4. Apache HttpClient 5: Compressed Entities and Response Lifecycle

Apache HC5 supports content compression depending on client configuration; the backend/version may decompress responses before the application reads the entity stream. `EntityUtils.toByteArray` and `EntityUtils.toString` are convenient for small responses but **must not be used for large untrusted bodies** without bounded streaming/size handling.

```java
try (var response = apacheClient.execute(
        new org.apache.hc.client5.http.classic.methods.HttpGet(url))) {
    if (response.getEntity() == null) {
        throw new IllegalStateException("Empty response");
    }
    try (InputStream input =
                 response.getEntity().getContent()) {
        byte[] safeBytes =
                BoundedBodyReader.readAtMost(input, 1024 * 1024);
        // Validate Content-Type/schema, then parse.
    }
}
```

This uses a classic response directly to illustrate stream ownership; in HC5, prefer the API-recommended response-handler pattern when it ensures resource release. Never replace a shared manager/client lifecycle with a new client per call. Because content decoding may already run before `getContent()`, an encoded cap needs a lower-level hook if enforced separately.

## 12. OkHttp: byteStream, Transparent Gzip, and response.close()

### 12.1. `body.string()` Is Not a Streaming Guardrail

```java
try (okhttp3.Response response =
        client.newCall(request).execute()) {
    String text = response.body().string();
}
```

`string()` and `bytes()` materialize the full body (OkHttp may check certain lengths depending on implementation, yet **this is not an endpoint-specific business size cap**). For untrusted sizes, use `byteStream()`/`source()` combined with bounded reading/streaming.

### 12.2. Reading a Bounded Response with OkHttp

```java
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;
import java.io.InputStream;

Request request = new Request.Builder()
        .url("https://catalog.partner.example/v1/items")
        .build();

try (Response response = client.newCall(request).execute()) {
    if (!response.isSuccessful()) {
        throw new IllegalStateException(
                "Provider HTTP status " + response.code());
    }
    ResponseBody responseBody = response.body();
    if (responseBody == null) {
        throw new IllegalStateException("Missing response body");
    }
    try (InputStream input = responseBody.byteStream()) {
        byte[] data =
                BoundedBodyReader.readAtMost(input, 2L * 1024 * 1024);
        // Parse and validate only after bounded read succeeds.
    }
}
```

`try (Response response = ...)` closes the response/body even if the limit is exceeded or the parser fails. Never early-return and skip `response.close()`. For very large responses, replace `byte[]` with a bounded file sink.

### 12.3. Conditional Transparent Gzip

OkHttp generally supports transparent gzip when the client adds `Accept-Encoding: gzip` itself; if the caller explicitly sets the header or uses a Range request, behavior can differ. When transparent gzip is active, the application normally sees **decompressed bytes** in `ResponseBody.byteStream()` and response headers may be stripped/adjusted. Do not assume `responseBody.contentLength()` always equals the original compressed `Content-Length` or decoded size; verify exact semantics for your OkHttp version and test it.

### 12.4. With Proxies/Interceptors or Network Interceptors

An OkHttp network interceptor observes raw network exchanges differently from an application interceptor; if measuring raw compressed bytes, understand interceptor placement, transfer encoding, and body lifecycle. **Never perform full-buffer logging** inside interceptors: reading the response body to log and reconstructing it multiplies memory cost or leaves the stream unreadable.

## 13. File Downloads: Streaming Does Not Mean Safe

### 13.1. Risks Shift from Heap to Disk

Without aggregating the body, Java heap may remain fine, yet you can still:

- Write an infinite file that fills the volume.
- Hold a connection/HTTP stream for hours during slow provider transfers.
- Lose ownership of temp files when a job is canceled.
- Publish a partial file as complete.
- Collide across jobs writing to the same filename.
- Download sensitive data to an unprotected path.
- Retry uploads or resume partial downloads with wrong `Content-Range`.

You need file quotas, total byte caps, deadlines, checksum/length validation, and atomic commits.

### 13.2. Copying a Stream with a Hard Quota

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

public final class QuotaCopy {
    public static long copyAtMost(
            InputStream source, OutputStream target,
            long maxBytes) throws IOException {
        if (maxBytes < 0) {
            throw new IllegalArgumentException("maxBytes");
        }
        byte[] buffer = new byte[8192];
        long copied = 0;
        int n;
        while ((n = source.read(buffer)) != -1) {
            if (n > maxBytes - copied) {
                throw new BodySizeExceededIOException(
                        "File download exceeds quota");
            }
            target.write(buffer, 0, n);
            copied += n;
        }
        return copied;
    }
}
```

This function does not load the entire body onto the heap, using an 8 KiB buffer instead. It still requires:

- A total call deadline.
- Filesystem quota and retry rules.
- Backpressure compatible with the producer.
- Cleaning up partial output on failure.
- Limiting concurrent writers.
- HTTPS, redirect, and auth policy checks.

### 13.3. Temp File First, Commit Only on Success

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

Path directory = Path.of("/secure/downloads");
Path partial = Files.createTempFile(
        directory, "export-", ".partial");
boolean committed = false;
try {
    try (InputStream body = response.body();
         var out = Files.newOutputStream(partial)) {
        long bytes = QuotaCopy.copyAtMost(
                body, out, 500L * 1024 * 1024);
        // Optional: checksum, content type and record count checks.
    }
    Path destination = directory.resolve("export-validated.bin");
    Files.move(partial, destination,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING);
    committed = true;
} finally {
    if (!committed) {
        Files.deleteIfExists(partial);
    }
}
```

This example focuses on the principle, assuming a valid `HttpResponse<InputStream>` and that `directory` already exists with proper permissions. `ATOMIC_MOVE` is not supported by every filesystem; if unsupported, handle it explicitly per domain correctness instead of silently falling back to a non-atomic move and treating the result as committed. Production code must avoid fixed filenames across concurrent jobs; use unique operation IDs and business-level atomic mapping, enforce disk quotas/ownership/checksums, and never expose files before commit.

### 13.4. Should You Check Content-Length?

Yes, but only to fail fast and compare expected transfer size **when header semantics allow**. With chunked/gzip or decompression, compressed length does not match decoded bytes. When resuming downloads via `Range`/`Content-Range`, validate HTTP 206, byte ranges, and checksums; never blindly append a 200 response to a partial file.

## 14. Timeouts, Cancellation, and Backpressure for Very Large Bodies

### 14.1. A Size Cap Does Not Guarantee a Stream Finishes

A server can send **1 byte/second** forever. After 10 minutes the client has only received 600 bytes, well below a 2 MiB quota, yet a connection/stream, worker, or operation slot has been held for a very long time.

Therefore, enforce all of the following simultaneously:

- **Connect timeout:** DNS/TCP/TLS/connect phase per client.
- **Response/header timeout:** server fails to return headers in time.
- **Read idle timeout:** no bytes received within the configured interval.
- **Overall deadline:** the entire logical operation, including pool queue, retries, body, and decode.
- **Maximum body bytes:** encoded + decoded budgets.
- **Maximum body items/records:** business/schema limit.
- **Concurrency cap:** number of active streams/downloads.

Do not assume a transport `responseTimeout=5s` acts as the completion deadline for **the entire file**, especially for slow trickle responses. Test exact timeout semantics for each library and version.

### 14.2. Streaming Holds Resources Throughout Reading

```text
request written  -> headers received -> 1st chunk -> ... -> last chunk
                                     |                       |
                           connection/HTTP2 stream active    release
```

With `BodyHandlers.ofInputStream()`, `ResponseBody.byteStream()`, and `Flux<DataBuffer>`, receiving response headers does not mean the request is "done". If a caller returns status 200 to the user before the downloaded body is validated/committed, a trailing truncation corrupts data. Measure full-body completion separately from time-to-first-byte.

### 14.3. Cancellation Must Propagate to the Transport

An async pipeline can time out at the business layer while the network request keeps running if cancellation does not propagate. Consequences:

- Connections/streams continue occupying capacity.
- Bytes continue downloading and writing to disk.
- Direct/heap buffers retain references.
- The remote API keeps charging quota.
- A POST may already have side effects even though the caller saw a timeout.

Tests must observe mock server request counts, download progress, resource disposal, and total in-flight permits. Cancellation does not mean "remote execution did not happen", especially when retrying side-effecting operations.

### 14.4. WebClient Reactive Timeout

```java
import java.time.Duration;
import reactor.core.publisher.Mono;

Mono<ItemDto> item = webClient.get()
        .uri("/v1/items/42")
        .retrieve()
        .bodyToMono(ItemDto.class)
        .timeout(Duration.ofSeconds(5));
```

Reactor's `timeout` operator counts from subscription start and monitors upstream progress according to Publisher semantics. For a `Mono` completing after body decoding, timeout bounds slow aggregation. For a long-lived `Flux` emitting data continuously, `timeout(Duration)` typically checks the **gap without signals**, not total elapsed deadline for the whole stream. For a hard 10-second stream deadline, implement an explicit deadline/timer and test it so incoming chunks do not reset the overall budget.

### 14.5. `doFinally` and Resource Ownership

`doFinally` is useful for recording timers/cancel outcomes and releasing resources **owned by your layer**. However, never use `doFinally` to release the same pooled DataBuffer already released inside `handle`, as that causes double-release. Every buffer must have a single clear ownership/release contract; Reactor operator discard semantics and reference counting must be understood against the Spring/Netty APIs.

### 14.6. Retrying After a Truncated Response

A GET download may retry if the contract permits and the target supports safe resume, checksum, or Range validation. Never append bytes from a new retry onto an old partial file if the response changed. For POST uploads, if the connection drops mid-way, the server may have already received and processed the body; use idempotency/status lookup rather than resending with a new key.

## 15. Large Request Uploads and Sender-Side Buffering

### 15.1. Responses Are Not the Only Kind of Body

An integration client may also upload files/media/multipart payloads or send tens of MB of JSON. Sources of pressure include:

- Serializing the entire DTO before sending.
- Multipart builders copying whole files into `byte[]`.
- HTTP clients buffering the request body to compute `Content-Length`.
- Signing/compression middleware re-reading the request body.
- `307`/`308` redirects or retries requiring body replay.
- One-shot `InputStream` instances that cannot rewind.
- Slow connections causing outbound send queues to hold many buffers.

### 15.2. Chunked Uploads and Server `413`

If the client does not know length ahead of time, it may use streaming/chunked transfer per protocol/transport. Servers/proxies can return `413 Content Too Large` when the body exceeds their limit. The client must abort sending if the transport errors/cancels, release stream/input resources, and classify per contract.

Never spoof `Content-Length` or claim a smaller length to bypass quotas. The server must enforce actual bytes received; the client needs an application upload budget and file validation.

### 15.3. One-Shot Bodies and Retries

If the application sends an `InputStream` from a file and the provider returns `307`/`308`, preserving method/body may fail because the consumed stream cannot replay. Two options exist:

1. **Disable automatic redirect/retry for POST** unless contract-approved, and report a typed error.
2. If business requirements demand resumable uploads, use a dedicated upload protocol/multipart session, persisted offsets, checksums, idempotency, and a controlled replay source.

Never buffer an entire 500 MiB file onto the heap just to satisfy an automatic HTTP redirect.

### 15.4. Bounded In-Flight Uploads

```text
max upload bytes/file   = 100 MiB
max parallel uploads    = 4
max queued upload jobs  = 20 (or durable external queue)
max operation duration  = 5 min
max temporary disk      = 1 GiB
```

These numbers are examples. When a provider is slow, total in-flight bytes and open file handle durations grow rapidly; enforce admission/queue limits and cleanup. Never hold a DB transaction open across an upload.

## 16. Error Taxonomy: "Oversized Body" Has Many Root Causes

| Symptom | Detection Point | Meaning | Action |
| --- | --- | --- | --- |
| HTTP 413 from provider/proxy | Remote HTTP status | Outbound request body too large for upstream | Do not retry identically; adjust payload/chunking per contract |
| `DataBufferLimitException` | Spring codec | Aggregate exceeded configured cap | Switch codec/stream/pagination or verified cap |
| `REMOTE_RESPONSE_TOO_LARGE` | Application/transport policy | Download exceeded encoded/decoded hard budget | Fail locally, close/cancel, record outcome |
| `GZIP_DECODE_ERROR` | Decompressor | Truncated/corrupt/unsupported compressed body | Treat as invalid response; no partial commit |
| `JSON_PARSE_LIMIT` | Jackson/parser | Depth/string/number/record cap or bad schema | Reject bad payload; do not loosen global limits |
| `OutOfMemoryError: heap` | JVM | Heap allocation failed | Incident; heap/allocation analysis, guardrails |
| Direct buffer memory error | JVM/Netty native | Off-heap/direct memory pressure | Leak/allocator/stream lifecycle analysis |
| Container OOMKilled | OS/cgroup | RSS exceeded container limit | Analyze heap+native+disk/page cache properly |
| Pool acquire timeout | HTTP connection provider | No connection/stream permit before deadline | Local capacity or stuck body |
| Response/read timeout | HTTP client | Stream/server missed phase deadline | Diagnose slow transfer/target; cancel |
| Checksum/length mismatch | File/business layer | Incomplete download or corrupt content | Delete partial, safe reconcile/retry |
| Disk full/quota | Filesystem/object storage | Streaming target exhausted storage | Cleanup, durable defer, alert |

### 16.1. Do Not Reduce Every Error to HTTP 500

If the application calls upstream and the codec throws `DataBufferLimitException`, the upstream HTTP status may be 200. Record two separate fields:

```text
upstream_http_status="200"
local_outcome="codec_limit_exceeded"
error_class="response_too_large"
```

Never record a provider status of 413 if the provider actually returned 200. When exposing errors to callers, map to `502`/`503`/`5xx` or a domain error depending on your internal API contract; there is no single mandatory status for all client-side oversized responses. What matters is never turning it into success.

### 16.2. `OutOfMemoryError` Is Not a Simple Retryable Business Error

OOM can destabilize the JVM/pod; never `catch (Throwable t)` and keep parsing thousands of requests. Production requires a runtime process restart policy/circuit breaker/admission control, incident diagnostics, and root-cause fixes. Even when catchable, never treat it as a transient remote error to retry the exact same request.

### 16.3. Distinguish Size Caps from Deserialization Failures

If 100 KiB valid JSON hits a 64 KiB codec cap, the cause is a buffer limit. If 20 KiB JSON nests 10,000 levels deep, the parser depth cap must stop it. If 20 KiB JSON has the wrong schema, that is a contract/data validation failure. These failures require distinct error codes to select the right mitigation.

### 16.4. Idempotency When a Response Is Too Large

For a POST creating a reservation, the server may commit the reservation and return a 20 MB response exceeding the client limit. **Do not retry POST with a new idempotency key** merely because parsing the response failed. Look up status by operation ID/idempotency key or reconcile per contract.

## 17. Observability: Measuring Pre/Post-Decompression Bytes and Memory Cost

### 17.1. Metrics Model

| Suggested Meter | Type | Purpose |
| --- | --- | --- |
| `integration.http.body.encoded.bytes` | DistributionSummary | Encoded bytes received or sent, when an accurate layer source exists |
| `integration.http.body.decoded.bytes` | DistributionSummary | Decoded bytes per request |
| `integration.http.body.expansion.ratio` | DistributionSummary | Expansion anomalies; does not replace hard limit |
| `integration.http.body.limit.rejected` | Counter | Local encoded/decoded/codec/file quota rejections |
| `integration.http.body.download.time` | Timer | Full body completion, not just headers |
| `integration.http.body.inflight` | Gauge | Concurrent active streams/downloads |
| `integration.http.body.cancelled` | Counter | Request/stream cancellations |
| `integration.http.body.parse.errors` | Counter | Corrupt gzip/schema/token limit errors |
| `integration.http.body.bytes.per.second` | Derived rate | Transfer throughput |
| `integration.http.body.disk.bytes` | Gauge | Temp downloads/pending outputs |
| `jvm.memory.used` / `jvm.gc.pause` | JVM metrics | Heap/GC impact |
| HTTP pool active/pending | Connector metrics | Slow bodies holding connections/streams |

**Names in this table are suggested metric contracts**, not built-in Spring/Micrometer/Netty defaults. If the transport only exposes decoded bytes, **do not name it `encoded.bytes`**. Full-body duration must include streaming consumption/validation rather than stopping at header arrival.

### 17.2. Limiting Cardinality

Acceptable tags typically include:

```text
provider="catalog-partner"
client="catalog-download"
operation="catalog.export"
content_encoding="gzip|identity|other"
result="completed|too_large|timeout|corrupt|cancelled"
limit_type="encoded|decoded|codec|records|disk"
http_status_class="2xx|4xx|5xx|none"
```

Do not use:

```text
raw URL / query string / signed URL
itemId / orderId / tenantId / userId
Authorization / Cookie
full Content-Disposition filename supplied by remote
raw exception message / body preview
```

These sensitive values can appear in server responses and logs; redaction is mandatory. If correlation is needed, emit opaque IDs in traces/logs with retention/access policies, not dynamic metric tags.

### 17.3. A Simple Micrometer Recorder

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.DistributionSummary;

public final class BodySizeMetrics {
    private final DistributionSummary decoded;
    private final MeterRegistry registry;

    public BodySizeMetrics(
            MeterRegistry registry, String clientAlias) {
        this.registry = registry;
        this.decoded = DistributionSummary.builder(
                        "integration.http.body.decoded.bytes")
                .baseUnit("bytes")
                .tag("client", clientAlias)
                .register(registry);
    }

    public void recordCompletedDecodedBytes(long byteCount) {
        if (byteCount >= 0) {
            decoded.record(byteCount);
        }
    }

    public void recordLocalLimit(String kind) {
        // 'kind' must be fixed enum/allowlisted value.
        registry.counter("integration.http.body.limit.rejected",
                "limit_type", kind).increment();
    }
}
```

This example records decoded bytes only upon body completion. To inspect payloads rejected before completion, record attempted/cumulative bytes at rejection time under a separate meter/outcome `too_large` rather than faking completion. Never create a new recorder per request or tag with dynamic paths. For ratios, if encoded count is 0 or unavailable, **do not record synthetic ratios**.

### 17.4. What to Watch on Dashboards

```text
ROW A — Outcome:
  operation goodput, HTTP attempt p50/p95/p99,
  body too large/codec/parse errors, cancellations

ROW B — Body sizes:
  encoded p50/p95/p99, decoded p50/p95/p99,
  expansion ratio p95/p99 where measurable

ROW C — Memory/GC:
  heap allocation rate, live set, GC pauses,
  direct buffer / RSS, OOMKilled

ROW D — Streaming:
  full-body completion time, bytes/s, active streams,
  pending connection pool, slow consumers

ROW E — Storage:
  temp files count/size, disk free/quota,
  checksum failures and incomplete downloads
```

Correlate timestamps. If encoded p95 stays flat while decoded p99/heap/GC spike, suspect compression expansion or payload shape changes. If decoded bytes remain small while codec limit errors rise, inspect per-value codec caps and mapping instead of increasing network bandwidth.

### 17.5. Multi-Signal Alerting

Example alert:

```text
body_limit_rejections increases
AND affected operation failure rate breaches budget

OR

decoded_body_p99 increases sharply
AND GC pause p99 or RSS increases

OR

active_downloads at cap
AND full_body_p99 + HTTP pool pending increase
```

Thresholds must be rooted in SLOs and baselines; do not page just because a single legitimately rejected oversized response hit a quota. Security-relevant events (suspected compression bombs) may warrant a separate security signal while avoiding logging bodies/secrets.

## 18. Capacity Formula: Peak Memory Depends on More Than One Body

### 18.1. Estimation Model

Suppose each request requires:

```text
decoded response peak:          8 MiB
DTO + JSON temporary objects:  12 MiB
other buffers/overhead:         4 MiB
concurrent requests:            20
------------------------------------
incremental pressure:          ~480 MiB
```

That excludes baseline heap, thread stacks, direct buffers, GC retained generations, JVM metaspace, and replication/caches. A container capped at 512 MiB will easily OOM. Measure empirically with JFR/JVM metrics and size for expected concurrency.

### 18.2. Heap Cap and Codec Cap Must Be Consistent

If each request can aggregate 100 MiB and 10 calls run in flight, payload buffers alone can take ~1 GiB, excluding DTO copies. A 100 MiB codec cap is not "safe" on a 2 GiB pod if concurrent requests and GC/other services occupy most of the heap. Keep caps small per contract alongside concurrency/bulkhead limits.

### 18.3. Direct Memory Does Not Fully Appear in Heap Used

Reactor Netty pooled `ByteBuf`/`DataBuffer` instances can use direct memory; process RSS rises even while `jvm.memory.used` on heap looks flat. Inspect direct buffer metrics, Netty allocator stats, native memory, and cgroup RSS/OOM events. If a leak stems from un-released buffers, raising `-Xmx` solves nothing.

### 18.4. Queues and Retries Amplify Memory

An application queue retaining 1,000 pending response byte arrays or DTO references drives retained memory up. Retries can retain replay buffers or closures, increasing live object counts. Bounded queues and retry budgets matter just as much as codec caps. Never push raw body content onto a message queue merely to "defer" when size/quotas are unsuitable; use object storage with a reference/TTL instead.

## 19. Testing Size Limits: Layering Unit, HTTP Integration, and Runtime Checks

### 19.1. Unit Tests for the Bounded Reader

```java
import static org.junit.jupiter.api.Assertions.*;
import java.io.ByteArrayInputStream;
import org.junit.jupiter.api.Test;

class BoundedBodyReaderTest {
    @Test
    void acceptsExactlyTheLimit() throws Exception {
        byte[] data = new byte[100];
        byte[] result = BoundedBodyReader.readAtMost(
                new ByteArrayInputStream(data), 100);
        assertEquals(100, result.length);
    }

    @Test
    void rejectsOneByteOver() {
        byte[] data = new byte[101];
        assertThrows(BodySizeExceededIOException.class,
                () -> BoundedBodyReader.readAtMost(
                        new ByteArrayInputStream(data), 100));
    }

    @Test
    void acceptsEmptyBodyAndZeroLimit() throws Exception {
        assertEquals(0, BoundedBodyReader.readAtMost(
                new ByteArrayInputStream(new byte[0]), 0).length);
    }

    @Test
    void rejectsNonemptyBodyWithZeroLimit() {
        assertThrows(BodySizeExceededIOException.class,
                () -> BoundedBodyReader.readAtMost(
                        new ByteArrayInputStream(new byte[1]), 0));
    }
}
```

Add tests for streams returning small chunks of 1/3/8192 bytes, streams throwing `IOException` mid-body, and cancellation. Test `maxBytes=Integer.MAX_VALUE` without actually allocating gigabytes; use a controlled fake `InputStream` with time/CPU bounds.

### 19.2. Gzip Bomb Small on Wire, Large After Decompression

```java
import static org.junit.jupiter.api.Assertions.*;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.zip.GZIPOutputStream;
import org.junit.jupiter.api.Test;

class GzipBudgetTest {
    private static byte[] gzip(byte[] source) throws Exception {
        ByteArrayOutputStream encoded =
                new ByteArrayOutputStream();
        try (GZIPOutputStream gzip =
                     new GZIPOutputStream(encoded)) {
            gzip.write(source);
        }
        return encoded.toByteArray();
    }

    @Test
    void smallCompressedBodyStillExceedsDecodedBudget()
            throws Exception {
        byte[] original = "A".repeat(4 * 1024 * 1024)
                .getBytes(StandardCharsets.UTF_8);
        byte[] compressed = gzip(original);
        assertTrue(compressed.length < 64 * 1024);

        assertThrows(BodySizeExceededIOException.class,
                () -> decodeGzipWithBudgets(
                        new ByteArrayInputStream(compressed),
                        64 * 1024,
                        1 * 1024 * 1024));
    }

    @Test
    void corruptGzipMustFailWithoutPartialSuccess() {
        byte[] invalid = {1, 2, 3, 4};
        assertThrows(java.io.IOException.class,
                () -> decodeGzipWithBudgets(
                        new ByteArrayInputStream(invalid),
                        1024, 1024));
    }
}
```

This test expects `decodeGzipWithBudgets` from Section 10.2 to be accessible as a static method; place it in a test utility/class with appropriate imports. The 4 MiB input uses benign local repeating data; never generate or embed infinite "bombs". The test verifies that the **1 MiB decoded limit genuinely halts execution** before aggregating 4 MiB.

### 19.3. WebClient DataBufferLimitException with MockWebServer

With MockWebServer 4.x in package `okhttp3.mockwebserver`:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.core.io.buffer.DataBufferLimitException;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.test.StepVerifier;

class WebClientCodecLimitTest {
    private static boolean hasCause(
            Throwable error, Class<?> type) {
        for (Throwable t = error; t != null; t = t.getCause()) {
            if (type.isInstance(t)) {
                return true;
            }
        }
        return false;
    }

    @Test
    void largeTextFailsCodecLimit() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.start();
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type",
                            "text/plain; charset=utf-8")
                    .setBody("A".repeat(128 * 1024)));

            WebClient client = WebClient.builder()
                    .codecs(c -> c.defaultCodecs()
                            .maxInMemorySize(32 * 1024))
                    .build();

            StepVerifier.create(client.get()
                            .uri(server.url("/large").uri())
                            .retrieve()
                            .bodyToMono(String.class))
                    .expectErrorMatches(ex ->
                            hasCause(ex,
                                    DataBufferLimitException.class))
                    .verify(Duration.ofSeconds(10));

            assertEquals(1, server.getRequestCount());
        }
    }
}
```

Expect the failure at codec aggregation, **not** HTTP 413. The test uses localhost and fake bodies; dependencies include compatible Spring WebFlux, Reactor Test, JUnit, and MockWebServer versions. If the framework wraps the exception, `hasCause` inspects the cause chain; another failure like a connect failure must not be counted as PASS.

### 19.4. Testing Hard Body Quotas on a Streaming Flux

Scenario:

```text
Mock server -> 200, chunked body 5 MiB
WebClient -> BoundedReactiveBody.download(..., 1 MiB)
Expected:
  - local BodySizeExceededException
  - no collectList/aggregate of entire body
  - subscription cancelled, buffers released
  - response not marked business SUCCESS
  - next small request completes (no resource starvation)
```

A test asserting only the exception is insufficient to prove leak-freedom. Use Netty allocator/pool telemetry, outstanding in-flight counters, or a subsequent small request after cancellation; keep-alive TCP connections remaining idle in the pool is normal.

### 19.5. Testing Wrong and Missing `Content-Length`

| Fixture | Header | Actual Bytes | Expected |
| --- | --- | ---: | --- |
| C1 | `Content-Length: 100` | 100 | PASS if limit ≥100 |
| C2 | `Content-Length: 10_000` | 100 | May reject early if declared > limit |
| C3 | Missing Content-Length, chunked | >limit | Stream counter rejects |
| C4 | Header smaller than actual body, ambiguous framing | More than declared | Transport framing/protocol error; do not accept silently |
| C5 | `Content-Encoding: gzip` | 10 KiB compressed, 10 MiB decoded | Decoded cap rejects |
| C6 | Duplicate/conflicting Content-Length | N/A | Parser/proxy rejects per security policy |

Tests C4/C6 require a raw isolated server/proxy fixture because high-level MockWebServer may normalize headers/framing, preventing your intended wire bytes from being transmitted faithfully. Never fuzz live partner endpoints.

### 19.6. Testing Slow Trickle and Cancellation

Mock server:

```text
HTTP 200 headers at 50ms
send 1 KiB chunk every 2s for 60s

Client:
  decoded body cap: 2 MiB (never reached)
  total download deadline: 5s

Expected:
  - deadline/cancel triggers near budget
  - no unbounded wait because byte quota not reached
  - transport/stream resources released
  - no partial file published
```

Here, size limits behave properly, yet **time limits** are the decisive guardrail. Test slow bodies separately from delayed headers and TCP connect timeouts; never lump all network delays into a single case.

### 19.7. Testing Retries and Stream Resume

Sequence:

1. Server returns `206 Partial Content` or chunked data, then disconnects mid-stream.
2. Client keeps the partial file safely **without committing**.
3. If the contract supports resume, send the proper `Range` header.
4. Verify `Content-Range`, ETag/`If-Range`, checksum, and total bytes.
5. If the response mismatches, delete the partial file or restart per policy.

Never concatenate files before validating the response. For POST uploads, implement separate idempotency/outcome handling rather than assuming GET retry semantics apply.

## 20. Testing Parsers, Disk Quotas, and Multi-Layer Expansion

### 20.1. Small JSON with Deep Nesting

```text
{"a":{"a":{"a":{"a": ... }}}}
```

Encoded byte counts may be small, yet parser recursion or object mapping can burn CPU/stack. Enable max nesting depth, max string/number length, and total record counts. Tests should generate **just enough depth to cross the guardrail** — e.g., 65 levels for a policy max of 64 — without triggering unbounded stack overflows.

### 20.2. A Very Long Field

```text
{"description":"AAAA...repeated...AAAA"}
```

If the total decoded cap is 8 MiB while business logic only allows 2 KiB descriptions, enforce field-length validation separately. Parser token constraints stop oversized strings before DTO instantiation; application schema validation enforces domain constraints. Do not equate "every String under 8 MiB" with safe.

### 20.3. Many Tiny Items

```text
{"items":[{}, {}, {}, ... 100000 tiny objects ...]}
```

Many items can still fit under a decoded byte cap while creating a huge object graph and DB write flood. Unit/schema tests must cover max items/page, duplicate keys, pagination cursors, and total records. For sync jobs, exceeding the limit must preserve a FAILED/PARTIAL checkpoint rather than treating it as "last page".

### 20.4. Disk Quota Test

Use a temporary directory managed by the test framework:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import org.junit.jupiter.api.Test;

class QuotaCopyTest {
    @Test
    void rejectsAtOutputBudget() throws Exception {
        byte[] source = new byte[1025];
        ByteArrayOutputStream target =
                new ByteArrayOutputStream();

        assertThrows(BodySizeExceededIOException.class,
                () -> QuotaCopy.copyAtMost(
                        new ByteArrayInputStream(source),
                        target, 1024));
    }
}
```

This test verifies only the quota copier; **it does not verify filesystem quotas, atomic moves, partial file cleanup, or disk full conditions**. Add integration tests with a temp directory, a fake `InputStream` throwing `IOException` after N bytes, and assertions that output is not published; volume-full/`ENOSPC` tests must run inside an isolated sandbox/container.

### 20.5. Nested Archive Quotas

Scenario:

```text
archive.zip: 5 MiB
  entry1.csv: 100 MiB extracted
  entry2.zip:
    entry3.json: 200 MiB extracted
  10,000 tiny files
```

Limits must accumulate **across all entries**; a 100 MiB per-entry cap will not stop 10,000 entries × 50 MiB. Test zip slip/traversal, symlinks, expansion ratios, total uncompressed bytes, entry counts, and nested depth. For gzip HTTP content wrapping an inner ZIP, account for compressed/decoded HTTP content before passing to the ZIP parser, then enforce extraction quotas separately.

### 20.6. Do Not Break CI with Negative Tests

Never allocate 5 GiB files, huge arrays, or real OOMs in unit tests merely to prove a cap works. Use small thresholds (1 KiB/1 MiB) and streams generating repeating bytes on demand; verify the cap terminates early. For fault injection, bound time, memory, disk, and the test environment.

## 21. Production Incidents: Runbook from Symptom to Mitigation

### Step 1 — Establish Impact First

Collect:

```text
service / endpoint / provider alias
business operation affected
time of first failure
HTTP method and response status if present
body delivery mode (aggregate vs stream)
active downloads/concurrency
error type and count
heap/GC/RSS/direct memory trends
connection pool active/pending
retries and idempotency risks
```

If pods have already been `OOMKilled`, prioritize keeping critical traffic healthy, protecting outstanding jobs, and investigating existing telemetry/dumps. Stop continuously replaying requests that crashed the pods.

### Step 2 — Classify the Error Correctly

| Observed Output | Investigation Path |
| --- | --- |
| `DataBufferLimitException` | Codec config/aggregate value size, per-endpoint schema |
| Heap OOM and allocation↑ | Body materialization, JSON copies, queues, object graphs |
| RSS↑ while heap is normal | Direct buffers, Netty pooled buffers, native allocations |
| HTTP 413 | Outbound request too large for upstream |
| Checksum/truncated gzip exception | Corrupt/incomplete response, network reset, transfer interruption |
| Disk full | Streaming output missing file quota/cleanup |
| HTTP pool pending↑ and slow body | Stream lifetime/close/cancel, provider throughput |
| Provider 200 yet business job failed | Local codec/size/parse error; do not mark success |

Do not infer a single cause from the exception name alone. For instance, `DataBufferLimitException` can come from error-body handling paths, multipart, JSON aggregation, or custom `DataBufferUtils.join`.

### Step 3 — Find Sizes at Each Boundary

1. What `Content-Length` did the response declare, and was `Content-Encoding` set?
2. Can actual raw encoded bytes received be measured?
3. What were the decoded bytes before the parser/codec?
4. What was the effective codec `maxInMemorySize` on this request?
5. Did JSON token/record counts breach schema limits?
6. Is there a streaming sink or is code calling `collectList`/`toByteArray`?
7. How many concurrent requests and live buffered objects are present?
8. Was the body closed/canceled after failure?

If no raw encoded byte metric exists, **record unknown** rather than quoting `Content-Length` as actual raw bytes received.

### Step 4 — Inspect Recent Changes

- Provider started returning more fields/items or dropped pagination.
- CDN/proxy enabled gzip/br or changed compression level.
- API switched from small JSON to a large export.
- Application changed `bodyToFlux` to `bodyToMono`.
- A logging filter started reading the whole body.
- Spring Boot/WebClient codec config changed, or a new client bypassed Boot builder customizers.
- Added retries/concurrency against a slow provider.
- HTTP/2/stream/proxy behavior changed.
- JDK, Netty, or codec version upgraded.

Preserve changelog/config diffs and synthetic reproduction samples; never log raw customer data or signed URLs.

### Step 5 — Safe Mitigation

| Situation | Priority Action |
| --- | --- |
| Provider sends oversized export | Pause/defer bulk sync, paginate/stream |
| Codec cap smaller than **known valid payload** | Optionally tune per-client cap to capacity, load test |
| Abnormal gzip expansion | Enforce decoded byte cap, rate/circuit block suspicious source |
| Huge error body | Bounded error preview, typed error, no raw body log |
| Heap/GC pressure | Lower concurrency, stop aggregation, reduce copies |
| Direct memory pressure | Check DataBuffer release/leaks and stream cleanup |
| Disk quota | Stop streams, delete partial files safely, defer jobs |
| Connections held by slow bodies | Deadline/throughput guard, cancellation, max active streams |
| POST outcome unknown | Query status/idempotency reconciliation; never retry with a new key |

**Never** disable codec limits globally or raise `-Xmx`/`maxDirectMemorySize` without calculating workload impact. A change letting 1 request succeed can OOM 100 concurrent requests.

### Step 6 — Verify Resource Cleanup

After local rejection/body-size breach:

- Response body/stream is closed/canceled.
- HTTP pool active/in-flight streams return to baseline.
- DataBuffer references are released.
- Temp files are deleted or marked PARTIAL properly.
- Disk usage/heap/RSS do not climb indefinitely across retries.
- No duplicate side effects on POST.
- Subsequent small requests succeed.

Idle keep-alive TCP connections remaining open in the pool are **not** a connection leak; what matters is that resource leases/stream ownership are never held indefinitely.

### Step 7 — Verify SLOs and Correctness

```text
business goodput recovers
body_limit_errors match legitimate policy expectations
heap/RSS/GC pauses stabilize
provider request rate remains within quota
HTTP pool pending and in-flight body count normalize
no partial files published as complete
failed operations can be retried/reconciled safely
```

Do not close an incident merely because `DataBufferLimitException` stopped appearing if requests are now OOMing or silently dropping data.

### Step 8 — Regression Tests and Documentation

Save reproduction cases with fake payloads, exact Spring/Netty/JDK versions, effective codecs, encoded/decoded budgets, concurrency, timer boundaries, and expected outcomes. Add integration tests for gzip bombs/chunked streams/error bodies/cancellations, dashboard panels, and runbook links.

## 22. Deciding Between Config Adjustments and API Redesign

### 22.1. When Is Increasing `maxInMemorySize` Justifiable?

Increasing it can be reasonable when:

- The endpoint contract specifies an aggregated response slightly above the current limit.
- The **valid maximum** size is known and enforced pre/post-decompression.
- Concurrency is bounded; peak heap/direct memory and GC have headroom.
- No better streaming/pagination format exists for this use case.
- It is raised only on the needed client/operation, with tests and a rollback plan.

For instance, if an endpoint returns at most 600 KiB of signed JSON against a 512 KiB cap, raising the **per-client cap to 768 KiB** may be justified if object graph/memory budgets permit. However, an unbounded endpoint occasionally returning 80 MB should never prompt a 100 MB global cap.

### 22.2. When to Move to Pagination or Streaming?

- Response size grows with data volume without a stable ceiling.
- Data can be processed per record/page.
- Large arrays/DTO copies risk GC pressure.
- Bodies are legitimately large files/media/archives.
- Business workflows support checkpoints/deferrals without aggregating everything at once.
- Output can go to durable storage with quotas.

Streaming lowers peak heap when consumers honor backpressure, though it introduces requirements for body lifetime, error rollback, checksums, and partial progress.

### 22.3. An API Contract Is Not a "Suggestion"

Even if an API provider documents `max pageSize=2000`, `Content-Encoding=gzip`, and `max response=10 MiB`, the client must still enforce actual limits rather than dropping protections because the provider is "trusted". Contracts inform budget selection; runtime enforcement protects when providers have bugs, gateways are misconfigured, or responses grow.

### 22.4. When to Use File/Object Storage Instead of Memory?

When bodies are large yet still need downstream processing:

1. Stream to temp file/object storage with size + time quotas.
2. Validate checksum, content type, file format, and business signatures.
3. Commit atomically or persist a durable pointer.
4. Process the file in batches/streams within resource budgets.
5. Clean up partial/orphan files using a retention policy.

If a 500 MiB decompressed JSON file needs analysis, consider a streaming JSON parser instead of loading the full object graph.

## 23. Twelve Anti-Patterns That Let Bodies Exceed Limits

### 23.1. Trusting `Content-Length` as the Decompressed Size

**Wrong:** A 50 KB gzip payload is treated as a safe 50 KB response.  
**Fix:** Enforce a hard decoded byte cap plus schema/object limits.

### 23.2. Checking Body Size Only After Reading Everything

**Wrong:** `byte[] all = readAllBytes(); if (all.length > max) ...`.  
**Fix:** Count streamed bytes and reject before aggregating past the budget.

### 23.3. Raising Global Codec Caps to Gigabytes

**Wrong:** Eliminating the exception while multiplying peak memory by concurrency.  
**Fix:** Use per-client/per-operation limits, streaming/pagination, and load testing.

### 23.4. Treating `bodyToFlux` as Automatically Safe

**Wrong:** `bodyToFlux(DataBuffer.class).collectList()` holds every buffer.  
**Fix:** Enforce bounded total counts, backpressure, release ownership, and downstream streaming.

### 23.5. Not Releasing Pooled DataBuffers

**Wrong:** Holding references or throwing before cleanup; direct memory climbs even with flat heap.  
**Fix:** `finally`, discard handling, cancel/error tests, and allocator telemetry.

### 23.6. Limiting Individual Chunks Instead of Total Body Size

**Wrong:** 1,000,000 chunks × 1 KiB, each chunk below max.  
**Fix:** Maintain a total byte counter per response stream.

### 23.7. Relying Solely on Expansion Ratios

**Wrong:** A 5:1 ratio on 500 MiB decoded still slips through.  
**Fix:** Use an absolute decoded byte cap, with ratio as an auxiliary signal.

### 23.8. Bounding Codec Size Without Bounding Parser Shape

**Wrong:** Deeply nested JSON or arrays with massive record counts.  
**Fix:** Enforce nesting/string/number/items/field constraints plus total decoded budget.

### 23.9. Bounding Bytes Without Bounding Time

**Wrong:** A 1 byte/s slow trickle holds connections open for hours below the byte cap.  
**Fix:** Overall deadline, idle timeout, and rate/backpressure monitoring.

### 23.10. Writing Full Files to Disk Without Quotas

**Wrong:** Heap is healthy yet `/tmp` fills up, impacting the service.  
**Fix:** Disk quotas, temp + atomic commit, cleanup, and max concurrent downloads.

### 23.11. Logging Full Error Responses

**Wrong:** A 50 MB HTTP 500 HTML body is buffered/logged; sensitive data leaks.  
**Fix:** Bounded redacted prefix, status/reason codes, no raw bodies.

### 23.12. Retrying POST When the Response Exceeds Limits

**Wrong:** Server committed the POST, client failed parsing a 20 MB response, then retried with a new idempotency key.  
**Fix:** Status lookup, stable idempotency, reconciliation; never auto-retry local policy failures.

## 24. Scenario Exercises with Solutions

### A — 40 KB Gzip, 200 MB Decoded

Client only checked `Content-Length < 1MB` and called `readAllBytes` after a gzip decoder.

**Answer:** `Content-Length` applies to the compressed representation and does not guard decoded size; add a post-decoder counter and hard decoded cap, reject while streaming, and never aggregate before checking.

### B — WebClient Throws DataBufferLimitException on a 300 KB Body

Code uses `bodyToMono(String.class)` with a 256 KiB codec cap.

**Answer:** This may be the expected codec guardrail. Verify effective `maxInMemorySize`, contract response sizes, and concurrency. If legitimate payloads require 300 KB, consider a 512 KiB per-client cap backed by load testing; if unbounded, move to pagination/streaming.

### C — Raising Cap from 256 KiB to 100 MiB Causes OOM

20 concurrent requests each receive 50 MiB plus JSON object graphs.

**Answer:** The codec cap only bounds one aggregation buffer; peak memory is ~concurrency × (buffers + DTOs), exceeding 1 GiB. Reduce concurrency, use streaming/pagination, and size caps to capacity.

### D — Chunked Transfer with 1,000 Small Chunks Totaling 500 MB

Client only checks each 16 KB chunk size.

**Answer:** Maintain a per-operation running total using `long` with a hard cap; per-chunk size limits do not replace total byte budgets.

### E — HTTP 500 Returns a 30 MB HTML Error

The error handler calls `readAllBytes` to log the message.

**Answer:** Bound the error-body prefix, redact secrets, and classify the remote error. Never aggregate or log entire bodies on error paths.

### F — Flat Heap, Growing RSS/Direct Memory

A custom WebClient filter passes `DataBuffer` across an async boundary and fails to release on cancel.

**Answer:** Suspect a pooled direct memory leak; inspect Netty allocator metrics, `DataBuffer` reference counts, `doOnDiscard`/`finally` ownership, and cancellation tests. Do not increase heap.

### G — JDK HttpClient `ofInputStream()` Returns Fast While Download Takes 5 Minutes

Dashboard reports 40 ms latency.

**Answer:** The future/method returned once headers/stream became ready, not measuring full-body completion. Add a timer covering consume + validation, an overall deadline, and stream close.

### H — 2 MiB ZIP Extracts to 10 GB

HTTP decoded cap is 8 MiB; the ZIP bytes are small enough to pass.

**Answer:** HTTP caps do not replace extraction caps. Limit entry count, total extracted bytes, per-entry size, nesting depth, paths, and disk quota.

### I — 10 KB JSON Nested 1,000 Levels Deep

Content byte limit is 64 KiB so it is not stopped.

**Answer:** Configure Jackson `StreamReadConstraints.maxNestingDepth` and schema validation; byte limits do not replace parser depth/CPU/stack guardrails.

### J — MockWebServer 200 with Corrupt Gzip Checksum

Headers arrive cleanly, then the body throws `IOException` at stream end.

**Answer:** Never commit partial output or mark 200 as business success. Classify decompress/transfer errors, close/clean up, and run safe retry/status lookup per HTTP method.

### K — App Passes File Stream into `Flux<DataBuffer>` Then Calls `collectList()`

A developer calls this streaming.

**Answer:** The Flux source streams, yet `collectList` aggregates all buffers in memory; use a consumer writing/parsing chunk by chunk with quotas and release.

### L — Body Capped at 2 MiB, Server Sends 1 Byte/Second

Requests hang for a long time without hitting the quota.

**Answer:** Size caps do not replace overall deadlines/idle timeouts. Test slow trickle transfers and cancellation.

### M — POST Creating a Reservation Receives an Oversized Response

The server committed, while the client hit a local codec limit error.

**Answer:** Never retry POST with a new key; reconcile via operation ID/idempotency/status lookup and treat the outcome as unknown until verified.

### N — RestClient Configures a 512 KB Cap Yet Receives a 50 MB Payload

Execution uses a blocking JDK request factory and `bodyToByteArray`; Spring WebFlux codec properties do not govern it.

**Answer:** WebFlux codec properties are not a universal response body cap. Identify the actual transport/handler and enforce a bounded reader on the response stream.

### O — Codec Limit Error Vanishes After Switching WebClient

The new WebClient was built manually with a different codec config; heap suddenly spikes.

**Answer:** Inspect the effective builder/codec configuration. Never declare "error gone" a fix when default guardrails were dropped and OOM risk increased.

### P — CDN Enables Brotli (`br`) Instead of Gzip

The JDK client app has no `br` decoder, yet the server sends `br`.

**Answer:** Advertise only supported encodings; validate `Content-Encoding`, reject or negotiate fallback per contract, and never parse compressed bytes as JSON.

### Q — HTTP Response Status 413

Client uploads 100 MiB when the provider only permits 20 MiB.

**Answer:** This is an upstream request-body limit, distinct from a local oversized response. Split uploads/batches per provider contract; do not resend the identical payload.

### R — Raw Gzip Count Equals Decoded Count

Reactor Netty auto-decompresses before the application sees the stream; an interceptor measures post-decoder bytes and labels them raw.

**Answer:** Metric instrumentation is at the wrong layer. Raw metrics require a transport-level hook/proxy; fix the metric name or hook location instead of inferring raw bytes from decoded bytes.

### S — File Download Reports Success Then Fails Checksum

Code moves the temp file to the final path before verifying the checksum.

**Answer:** Validate checksum, size, and content contract prior to atomic commit, and delete partial files on failure. Never publish corrupt files.

### T — 10,000 Small Files Inside a ZIP

Each entry is under 1 MiB, yet total size exceeds disk and inode quotas.

**Answer:** Enforce per-entry + aggregate bytes + entry count + nesting depth + disk/inode quotas; streaming extraction alone is insufficient without aggregate quotas.

## 25. Minimum Pre-Production Test Matrix

| ID | Case | Input | Expected |
| --- | --- | --- | --- |
| B01 | Exact limit body | 1024 bytes, budget=1024 | PASS |
| B02 | One byte over | 1025 bytes, budget=1024 | Local size exception |
| B03 | Empty body | 0 bytes | PASS if contract permits |
| B04 | Missing Content-Length | Chunked longer than limit | Counter rejects |
| B05 | Length smaller than actual | Invalid HTTP framing | Protocol error, no partial commit |
| B06 | Length larger than budget | Header declares 1 GiB, limit 1 MiB | Reject early if possible |
| B07 | Highly compressible gzip | 10 KiB → 10 MiB | Decoded budget rejects |
| B08 | Corrupt gzip | Truncated/invalid trailer | Decode error, cleanup |
| B09 | Unknown compression | Unsupported `Content-Encoding: br` | Explicit reject / no bogus JSON parse |
| B10 | Double decompression | Client auto-decompress + app decompressor | Does not decode twice |
| B11 | Deep JSON nesting | >64 levels | Parser-depth error |
| B12 | Giant JSON string | >64 KiB token | Parser token-limit error |
| B13 | Many JSON items | >business count cap | Business-validation error |
| B14 | WebClient codec limit | 128 KiB text, cap 32 KiB | `DataBufferLimitException` |
| B15 | WebClient streaming | 5 MiB chunks, total cap 1 MiB | Local reject + buffer release |
| B16 | Huge error body | HTTP 500 + 30 MiB HTML | No unbounded logging/aggregation |
| B17 | Slow trickle | 1 KiB/2s, total deadline 5s | Timeout/cancel, no hang |
| B18 | Canceled response | Mid-body cancel | Permit/stream/buffer cleanup |
| B19 | Full file download | Within quota | Checksum + atomic commit |
| B20 | Disk quota exceeded | Stream >disk cap | Partial deleted, no final file |
| B21 | Interrupted file stream | `IOException` mid-download | No success/partial publish |
| B22 | Range resume mismatch | Wrong `Content-Range` | Reject/resync, no corrupt append |
| B23 | Nested ZIP bomb | Small archive, huge extracted | Extract caps reject |
| B24 | Huge archive entry count | 10,000 entries | Total entries cap rejects |
| B25 | Concurrent bodies | N requests near max | Heap/RSS/GC within budget |
| B26 | Retry after body breach | Local response too large | No blind retry amplification |
| B27 | POST response too large | POST side effect may commit | Reconcile, no new key |
| B28 | HTTP 413 upload | Provider rejects outbound request | Typed provider status, no identical resend |
| B29 | HTTPS redirect to large media | Unapproved origin | Redirect/security policy rejects |
| B30 | Sensitive body logging | Fake marker in request/response | Logs/metrics do not expose marker |

### 25.1. Separating Tests by Execution Level

- B01–B03, B07–B08, B11–B13: unit tests covering bounded parsers/decompressors.
- B04–B06, B09–B10, B14–B18: connector integration tests using MockWebServer/WireMock and the real client factory.
- B19–B24: storage/archive integration tests using temp filesystems and disk quotas in an isolated environment.
- B25–B27: load tests/fault injection with CPU/heap/GC/direct memory telemetry.
- B28–B29: provider/status/redirect contract tests; never issue real expensive POSTs.
- B30: structured log/metric redaction tests using synthetic canary markers.

**Never** claim network/transport safety merely because `BoundedBodyReader` unit tests pass. In particular, if the connector auto-decompresses before the counter, add tests proving decoded bytes are genuinely bounded.

### 25.2. Re-Run Tests on Version Upgrades

When upgrading Spring Boot/WebFlux, Reactor Netty, Jackson, JDK, Apache HC5, or OkHttp:

- Codec defaults or `maxInMemorySize` customizers may change.
- Auto content decoding, transparent gzip, or error-body buffering may change.
- DataBuffer lifecycle and cancellation semantics may change.
- Default parser constraints may change.
- HTTP/2 multiplexing/streaming behavior may change.

Run the connector integration suite against the **actual production binary/configuration**, not solely against a differently constructed WebClient.

## 26. Deployment Checklist to Prevent Oversized Bodies from Taking Down Services

### 26.1. Contracts and Limits

- [ ] Define max body sizes per endpoint/method rather than arbitrary caps.
- [ ] Separate encoded bytes, decoded bytes, codec aggregates, and DTO object graphs.
- [ ] Enforce encoded limits when needed and observable at raw transport.
- [ ] Enforce hard decoded byte limits after all decompressors.
- [ ] Set parser max string/number/nesting/records/fields limits matching the format.
- [ ] Set max per-file, per-entry, total archive, nesting depth, and entry count when unpacking.
- [ ] Cap concurrent downloads/uploads, queue sizes, and maximum total operation duration.
- [ ] Enforce temp disk/inode quotas and data retention/cleanup policies.
- [ ] Do not rely exclusively on `Content-Length`, as it may be absent, wrong, or represent compressed bytes.
- [ ] Validate `Content-Type`/`Content-Encoding` and never decompress twice.

### 26.2. Spring WebClient and Codecs

- [ ] Identify effective `maxInMemorySize` on the **active WebClient bean**.
- [ ] Do not raise `spring.codec.max-in-memory-size` globally without control.
- [ ] Treat `DataBufferLimitException` as a local codec failure, not a provider HTTP 413.
- [ ] Restrict `bodyToMono(String/byte[]/DTO)` aggregation to bounded payloads only.
- [ ] Never use `bodyToFlux(...).collectList()` on unbounded streams.
- [ ] Verify `Flux<DataBuffer>` ownership/release/cancel/discard via tests.
- [ ] Scope decoded byte counters per subscription rather than using shared global counters.
- [ ] Know per connector whether the body stream arrives pre- or post-decompression.
- [ ] Avoid full-buffer body interceptors/filters for debugging.
- [ ] Ensure error bodies and `onStatus` paths do not bypass size limits.

### 26.3. JDK, RestClient, Apache HC5, and OkHttp

- [ ] Never use JDK `BodyHandlers.ofString/ofByteArray` on unbounded bodies.
- [ ] With `ofInputStream()`, ensure the proper owner consumes and closes the body.
- [ ] Inside RestClient `exchange`, read the body in the callback and close after processing.
- [ ] Consume/close Apache HC5 entity streams and test the compression phase.
- [ ] Close OkHttp `Response` inside try-with-resources.
- [ ] Verify OkHttp transparent gzip/`Accept-Encoding` behavior for the exact version.
- [ ] Never confuse compressed `Content-Length` with decoded body length.
- [ ] Keep header/error response parsing memory-bounded.
- [ ] Confirm connection pool active/pending counts do not grow abnormally after rejected bodies.

### 26.4. Timeouts, Retries, and Correctness

- [ ] Cover the entire response body with an overall deadline, not only time-to-headers.
- [ ] Ensure slow trickles cannot hold streams indefinitely below the byte cap.
- [ ] Propagate cancellation to network, buffers, output files, and permits.
- [ ] Verify checksum/`Range`/ETag on GET download resume retries.
- [ ] Never trigger duplicate side effects on POST response body failures.
- [ ] Distinguish upstream 413 from local oversized response failures.
- [ ] Transition business status to SUCCESS only after full body validation/commit.
- [ ] Never publish partial pages/files as complete results.

### 26.5. Observability and Incident Response

- [ ] Collect decoded/encoded size metrics (where measurable at the right layer) and limit rejections.
- [ ] Track full-body completion time and bytes/s per traffic class.
- [ ] Monitor JVM heap, allocation rate, GC pauses, direct/native memory, and RSS.
- [ ] Monitor HTTP pool pending/active connections and in-flight stream/download counts.
- [ ] Set compound alerts when oversized errors breach SLOs or drive memory pressure.
- [ ] Exclude raw response bodies, signed URLs, and PII from logs/traces.
- [ ] Maintain a runbook distinguishing `DataBufferLimitException`, heap OOM, direct memory leaks, and disk full.
- [ ] Maintain regression tests for gzip bombs, chunked transfers without length, huge error bodies, cancellations, and ZIP extraction.
- [ ] Calculate `concurrency × buffers × object graph` memory cost in load tests.
- [ ] Keep a rollback plan ready if raising a per-client codec cap causes GC/heap regression.

## 27. Oversized-Body Incident Troubleshooting Flowchart

```mermaid
flowchart TD
    A["HTTP client body processing fails"] --> B{"Provider returned HTTP 413?"}
    B -- "Yes" --> C["Outbound request too large: API contract / upload batching"]
    B -- "No" --> D{"Spring DataBufferLimitException?"}
    D -- "Yes" --> E["Identify codec aggregation + effective maxInMemorySize"]
    E --> F{"Legitimate bounded aggregate?"}
    F -- "Yes" --> G["Tune per-client cap + measure concurrency/memory"]
    F -- "No / unbounded" --> H["Pagination / streaming + decoded quota"]
    D -- "No" --> I{"OOM / GC / RSS pressure?"}
    I -- "Yes" --> J["Heap allocation / object graph / direct buffers / queue"]
    I -- "No" --> K{"Decompression / parse error?"}
    K -- "Yes" --> L["Content-Encoding + raw/decoded budgets + JSON limits"]
    K -- "No" --> M{"Slow stream / disk / timeout?"}
    M -- "Yes" --> N["Deadline, disk quota, cancel/cleanup, pool hold"]
    M -- "No" --> O["Inspect transport error, malformed headers and traces"]
    C --> P["Verify goodput, no data loss and resource release"]
    G --> P
    H --> P
    J --> P
    L --> P
    N --> P
    O --> P
```

This flowchart illustrates an investigation sequence rather than failure probabilities. A single gzip bomb can trigger both codec errors and heap/GC pressure; a slow response can cause pool pending spikes alongside disk quota problems. Always follow event ordering and inspect the proper layer.

### 27.1. Six Code-Review Questions Before Merging

1. **How big is each body allowed to get?** Are encoded, decompressed, aggregate, and object graph budgets defined separately?
2. **If the server omits Content-Length or sends infinite chunked data**, where does the client stop?
3. **If 20 KB of gzip expands to 100 MB**, is a hard decoded limit tested?
4. **If the WebClient codec throws DataBufferLimitException**, are streams, DataBuffers, and partial outputs cleaned up?
5. **If HTTP 200 suffers corruption, cancellation, or a size breach**, is business state prevented from falsely marking success?
6. **If 100 concurrent requests run near the cap**, do heap, direct memory, disk, HTTP pools, and overall deadlines have enough headroom?

## 28. Conclusion

**Oversized bodies, codec memory limits, and decompressed data** are three interrelated yet distinct aspects of an HTTP integration incident. A tiny gzip response on the wire can expand into tens of MB of JSON after decompression and an even larger object graph; a chunked body without `Content-Length` can stream endlessly; and a `DataBufferLimitException` indicates the codec blocked aggregation rather than meaning the provider returned HTTP 413.

Safe design requires **layered guardrails**: bounding wire bytes where measurable, a hard decoded-size cap after content decoding, per-endpoint codec aggregation caps, parser token/nesting/record limits, and concurrency/time/disk budgets. With JDK HttpClient/RestClient/Apache HC5/OkHttp, use bounded streams and clear response lifecycles; with WebClient/Reactor Netty, understand `DataBuffer`, reference counting, backpressure, cancellation, and where auto-decompression runs. For ZIP/archives, HTTP size limits never substitute for extraction quotas.

An incident is handled properly when the application can **detect early, fail with accurate classification, release resources, refrain from publishing incomplete data, and avoid retries causing duplicate side effects**. Raising global `maxInMemorySize` or `-Xmx` is not a default fix; moving to pagination, bounded streaming, and concurrency-aware load testing is far safer when payloads have no stable upper bound.

**Final rule:** measure and cap data at the exact layer where it can expand, verify with tests for gzip/chunked/slow-body/cancellation scenarios, and monitor business goodput, heap/GC/RSS, HTTP pools, and full-body completion. A reliable HTTP client does more than receive a response — it knows **how much data is permitted, when to stop, and how to preserve transaction correctness**.