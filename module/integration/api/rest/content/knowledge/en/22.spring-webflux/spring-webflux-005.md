# Body Codecs, Buffer Limits, and Handling Large Payloads

> **Module:** `INTEGRATION_API_REST` — **Spring WebFlux** chapter. A lesson on designing REST APIs with Java/Spring WebFlux around resources, URIs, HTTP methods, and status codes, focusing on **reading/writing HTTP bodies via codecs, memory limits, streaming/backpressure, large uploads/downloads, security, and testing**. The goal is not to force every request to be reactive, but to choose representations and body-handling strategies that do not exhaust RAM, disk, or connection resources.

## 1. Scenario: An API with Valid URIs Still Crashes on Large Payloads

A system has two APIs:

- `POST /v1/documents` accepts small JSON metadata and creates a resource.
- `POST /v1/uploads` accepts an 800 MiB file. Another report endpoint can return millions of records.

Deceptively convenient code:

~~~java
@PostMapping("/v1/uploads")
Mono<String> upload(@RequestBody Mono<byte[]> data) {
    return data.map(bytes -> "received=" + bytes.length);
}
~~~

`Mono<byte[]>` buffers the entire body before processing, risking a `DataBufferLimitException`; bumping the limit to 1 GiB causes concurrent requests to exhaust RAM quickly. Returning `Mono` **does not create streaming**.

The API must decide **whether bodies are buffered or streamed**, enforce real byte limits, choose where data is stored (RAM/file/object storage), and define how to respond when clients are slow or exceed quotas.

**Learning outcomes:** choose codecs, configure buffers and quotas, stream uploads/downloads, handle HTTP errors, and test WebFlux.

## 2. Which Layers Process Bodies in WebFlux?

~~~mermaid
flowchart LR
    C["HTTP client"] --> S["Reactor Netty / HTTP server"]
    S --> M["WebFlux mapping / filters"]
    M --> R["HttpMessageReader / decoder"]
    R --> D["DataBuffer / DTO / Flux"]
    D --> L["Handler + service"]
    L --> W["HttpMessageWriter / encoder"]
    W --> C
~~~

WebFlux is built on Reactive Streams (`Publisher`, `Mono`/`Flux`). **Backpressure** lets consumers signal demand, yet intermediate layers can still buffer. Any operation that aggregates all elements forfeits streaming benefits.

| Component | Responsibility | Watch Out For |
|---|---|---|
| `HttpMessageReader` and decoders | Converts bodies into objects/strings/data streams | Some codecs must buffer bytes to decode |
| `HttpMessageWriter` and encoders | Writes objects/streams as HTTP representations | Do not force every stream into a huge JSON array |
| `DataBuffer` | A byte region passed through the reactive pipeline | May use pooled/direct memory; lifecycle must be managed |
| `Mono<T>` | 0 or 1 logical result | `Mono<byte[]>` can hold the entire body in RAM |
| `Flux<T>` | Multiple elements over time | Unsafe if `collectList()` is called |
| `DataBufferUtils` | Helpers to read/write/join/release buffers | Use proper overloads, disposal, and bounds |

### 2.1. Streaming vs. Aggregation

~~~text
800 MiB BODY:
  bodyToMono(byte[].class)   -> buffers all bytes       -> RAM risk
  DataBufferUtils.join(...) -> joins buffers into one   -> RAM risk
  flux.collectList()        -> retains every element    -> RAM risk
  Flux<DataBuffer> -> file  -> processes chunk by chunk -> can bound RAM
  Flux<DTO> via NDJSON      -> processes per record     -> bounded per record
~~~

`Flux<DataBuffer>` can still be aggregated accidentally via `buffer(100000)`, `reduce`, or `toIterable()`. Inspect the **entire pipeline**, not just the controller return type.

### 2.2. Why Not `block()` in Reactive Requests?

The event loop has very few threads: `block()`, `Thread.sleep()`, blocking JDBC, or heavy file I/O can stall many concurrent requests. Isolate unavoidable blocking tasks on `Schedulers.boundedElastic()` under strict bounds, or use R2DBC/non-blocking APIs; schedulers do not make storage faster.

## 3. `Content-Type`, `Accept`, and Choosing Body Codecs

Codecs are selected based on **media type, Java type, and WebFlux configuration**. HTTP semantics still apply:

~~~http
POST /v1/documents HTTP/1.1
Host: api.example.test
Authorization: Bearer <token>
Content-Type: application/json
Accept: application/json

{"title":"WebFlux guide"}
~~~

`Content-Type` describes the incoming body; `Accept` specifies which representations the client accepts in the response.

| Media Type | Typical Body | Appropriate Choice |
|---|---|---|
| `application/json` | One small JSON object | `Mono<CreateDocumentRequest>`, Jackson decoder |
| `application/x-ndjson` | Multiple newline-delimited JSON objects | `Flux<EventDto>`, processed record by record |
| `text/event-stream` | Server-Sent Events from server | `Flux<ServerSentEvent<T>>` |
| `application/octet-stream` | Raw binary bytes | `Flux<DataBuffer>`, streamed to storage |
| `multipart/form-data` | Metadata and file parts | `FilePart`/`Part`, spooled to disk depending on reader |
| `application/problem+json` | Structured errors | `ProblemDetail` or error DTO |

Valid JSON sent with `Content-Type: text/plain` to a handler specifying `consumes=application/json` can yield **415 Unsupported Media Type**. `Accept: application/xml` when the server only produces JSON can lead to **406 Not Acceptable**. Valid media type with malformed JSON typically yields **400 Bad Request**. Bodies exceeding size policies should return **413 Content Too Large** when the processing layer clearly identifies the cause.

`Transfer-Encoding: chunked` is strictly HTTP/1.1 framing—it does **not** support resume; resuming after network drops requires sessions, offsets, or parts.

## 4. `maxInMemorySize` and `DataBufferLimitException`

Some codecs must buffer a body or individual element before parsing; `maxInMemorySize` caps how many bytes they buffer. In many default configurations this is **256 KiB**, though you should verify your version and custom codecs.

~~~yaml
# application.yml: Spring Boot WebFlux example
spring:
  codec:
    max-in-memory-size: 512KB
~~~

This is an **aggregation limit**, **not a 512 KB upload quota**. Streaming can transfer gigabytes chunk by chunk via `DataBuffer`, yet a **single oversized JSON object** will still be rejected by the decoder.

### 4.1. Configuring WebFlux in Java

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.config.WebFluxConfigurer;
import org.springframework.http.codec.ServerCodecConfigurer;

@Configuration
class ApiCodecConfiguration implements WebFluxConfigurer {
    @Override
    public void configureHttpMessageCodecs(
            ServerCodecConfigurer configurer) {
        configurer.defaultCodecs().maxInMemorySize(512 * 1024);
    }
}
~~~

Keep Boot properties and custom codecs aligned; this setting does not cap total request size, concurrent sessions, or reverse-proxy quotas.

### 4.2. When the Limit Is Exceeded

~~~text
org.springframework.core.io.buffer.DataBufferLimitException:
Exceeded limit on max bytes to buffer
~~~

Common causes: `@RequestBody Mono<LargeDto>`, `bodyToMono(String.class)`, `bodyToMono(byte[].class)`, `DataBufferUtils.join(...)`, or a single JSON record/part buffered beyond the threshold. Never blindly raise the limit to hundreds of MiB without measuring heap and concurrency.

**Distinguish the error source:** an exception while reading a request body can be **mapped by the application to 413** per contract; a similar exception in `WebClient` while **reading a downstream response** is an integration error (5xx/502 or custom policy). Never catch all `DataBufferLimitException` instances globally and blame the client. Actual default HTTP responses depend on framework version, exception handlers, and codec paths—**always test**.

### 4.3. Three Independent Budgets

| Limit | Where Applied | What Happens If Missing |
|---|---|---|
| `maxInMemorySize` | Buffer used by codecs when decoding/encoding | A single object/element can consume too much RAM |
| **Max request body/part size** | Gateway, server, endpoint, or byte pipeline | Streaming accepts unbounded data, exhausting disk/bandwidth |
| **Total/concurrency/retention quotas** | Tenant, user, active uploads, disk/object storage | Many valid requests can still cause DoS or high costs |

Instead of setting "1 GiB `maxInMemorySize`", keep codec limits modest, use **streaming**, and enforce upload quotas at the right layers.

## 5. Large JSON: Choose Representation Before Tuning Config

For a JSON array of one million orders, consider:

- **Pagination** (`GET /orders?limit=100&cursor=...`) for querying resource collections.
- **NDJSON streaming** when records must be processed incrementally over a single connection.
- **Asynchronous export** (`POST /exports` -> `202 Location` to an operation monitor) for large, long-running exports.

### 5.1. Streaming NDJSON with `Flux`

~~~java
import org.springframework.http.MediaType;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

record OrderLine(String id, String status, String totalAmount) {}

@RestController
@RequestMapping("/v1/exports")
class OrderStreamController {
    private final OrderQuery query;
    OrderStreamController(OrderQuery query) {
        this.query = query;
    }

    @GetMapping(path = "/orders.ndjson",
                produces = "application/x-ndjson")
    @PreAuthorize("hasAuthority('SCOPE_orders.export')")
    Flux<OrderLine> export() {
        return query.visibleOrdersForCurrentCaller();
    }
}

interface OrderQuery {
    Flux<OrderLine> visibleOrdersForCurrentCaller();
}
~~~

Each `OrderLine` is emitted by the encoder as a JSON record on its own line, allowing clients to read item by item without waiting for the entire dataset. **However**, if a single record contains a 100 MiB blob field, the codec may still hit its buffer limit on **that record**. Actual output pacing also depends on downstream pressure, serialization, proxy buffering, and how fast the client reads.

In production, the service must know the trusted caller/tenant, enforce record quotas, overall timeouts, cancellation, and pagination where appropriate. Never write `Flux.fromIterable(repository.findAll())` if `findAll()` loads all rows into memory upfront.

### 5.2. When to Use SSE?

`text/event-stream` and `Flux<ServerSentEvent<T>>` fit progress updates and time-series events. SSE is not a protocol for binary file downloads or a replacement for pagination. You must manage long-lived connections, heartbeats, reconnects, auth, and subscriber counts; slow-reading clients require bounded queues and deliberate drop/disconnect policies.

## 6. Raw Binary Upload: `Flux<DataBuffer>` and Real Byte Limits

Suppose `POST /v1/uploads/raw` accepts `application/octet-stream` up to **100 MiB**. A body might omit `Content-Length` (e.g., chunked streaming), so checking the header alone **is insufficient**. The server must count **actual received bytes**, write to a private staging area, and then verify and publish.

~~~http
POST /v1/uploads/raw HTTP/1.1
Host: api.example.test
Authorization: Bearer <token>
Content-Type: application/octet-stream
Content-Length: 10485760

<10 MiB bytes>
~~~

### 6.1. Streaming Controller Example

~~~java
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.atomic.AtomicLong;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.http.*;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/v1/uploads")
class RawUploadController {
    private static final long MAX_BYTES = 100L * 1024 * 1024;
    private final UploadService service;

    RawUploadController(UploadService service) {
        this.service = service;
    }

    @PostMapping(path = "/raw",
                 consumes = MediaType.APPLICATION_OCTET_STREAM_VALUE,
                 produces = MediaType.APPLICATION_JSON_VALUE)
    Mono<ResponseEntity<UploadView>> upload(
            @AuthenticationPrincipal Jwt principal,
            @RequestHeader(value = "Content-Length",
                           required = false) Long declared,
            @RequestBody Flux<DataBuffer> body) {
        if (declared != null && declared > MAX_BYTES) {
            return Mono.error(new UploadTooLargeException());
        }
        return service.reserveAuthorized(principal.getSubject())
            .flatMap(session -> {
                AtomicLong received = new AtomicLong();
                Flux<DataBuffer> limited = body
                    .handle((buffer, sink) -> {
                        long next = received.addAndGet(
                            buffer.readableByteCount());
                        if (next > MAX_BYTES) {
                            DataBufferUtils.release(buffer);
                            sink.error(new UploadTooLargeException());
                        } else {
                            sink.next(buffer);
                        }
                    })
                    .doOnDiscard(DataBuffer.class,
                        DataBufferUtils::release);

                return DataBufferUtils.write(
                        limited, session.tempPath(),
                        StandardOpenOption.WRITE,
                        StandardOpenOption.CREATE_NEW)
                    .then(Mono.defer(() -> {
                        if (declared != null
                                && received.get() != declared) {
                            return Mono.error(
                                new UploadLengthMismatchException());
                        }
                        return service.verifyAndPublish(
                            session, received.get());
                    }))
                    .map(view -> ResponseEntity
                        .created(view.resourceUri())
                        .body(view))
                    .onErrorResume(error -> service
                        .discardStaging(session)
                        .then(Mono.error(error)));
            });
    }
}

record UploadView(String id, java.net.URI resourceUri) {}

interface UploadService {
    Mono<UploadSession> reserveAuthorized(String principal);
    Mono<UploadView> verifyAndPublish(
        UploadSession session, long bytes);
    Mono<Void> discardStaging(UploadSession session);
}

record UploadSession(String id, Path tempPath) {}
class UploadTooLargeException extends RuntimeException {}
class UploadLengthMismatchException extends RuntimeException {}
~~~

**Key points:** no `collectList`/`join`; reject declared `Content-Length` early when present, but still count actual bytes. `DataBufferUtils.write(..., Path, ...)` writes to disk without buffering in RAM; test release/discard of pooled buffers. `tempPath` is server-allocated. `verifyAndPublish` verifies permissions, checksum, and malware before publishing; isolate blocking file I/O off the event loop. `discardStaging` must be idempotent; **cancellation does not run through `onErrorResume`**, so add cancel-time cleanup and a TTL sweeper.

This is a skeleton; you must still handle DB-storage commit consistency, total quotas, concurrent cancellations, and retries. Resumable uploads require idempotent sessions/offsets/parts rather than blindly retrying a POST that creates a new file.

## 7. Multipart: `FilePart` Does Not Mean Uploads Are Bounded

For `POST /v1/attachments`, the client sends `Content-Type: multipart/form-data; boundary=...` and a file part with `Content-Disposition: form-data; name="file"; filename="report.pdf"`.

WebFlux may spool large parts to **temporary disk** depending on multipart reader configuration. Thus, codec `maxInMemorySize` cannot be treated as a per-file total quota, and an application can still run out of **disk** even with stable heap usage.

~~~java
import org.springframework.http.*;
import org.springframework.http.codec.multipart.FilePart;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;
import reactor.core.publisher.Mono;

@RestController
class AttachmentController {
    private final AttachmentService service;
    AttachmentController(AttachmentService service) {
        this.service = service;
    }

    @PostMapping(path = "/v1/attachments",
                 consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    Mono<ResponseEntity<AttachmentView>> create(
            @AuthenticationPrincipal Jwt caller,
            @RequestPart("file") FilePart part) {
        return service.reserve(caller.getSubject())
            .flatMap(slot -> part.transferTo(slot.tempPath())
                .then(service.scanAndPublish(slot, part))
                .map(view -> ResponseEntity
                    .created(view.uri()).body(view))
                .onErrorResume(error -> service
                    .discard(slot).then(Mono.error(error))));
    }
}
~~~

The service/view/slot abstractions must be implemented; count actual bytes and keep files in staging until scanned and committed. Never use `part.filename()` as the storage path.

**Multipart limits:** verify disk/part limits, part counts, staging quotas, and cleanup behavior for your reader version. `PartEvent` can stream parts directly in supported versions, provided you consume/release `DataBuffer`s and group parts properly.

## 8. Large Downloads: Stream `Resource`, Not `byte[]`

Once a file is verified and published, an endpoint can return a `Resource`. This example uses a **file on disk** for illustration; object storage apps can use streaming SDKs/HTTP clients.

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.http.*;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/v1/files")
class DownloadController {
    private final FileAccessService files;
    DownloadController(FileAccessService files) {
        this.files = files;
    }

    @GetMapping("/{id}/content")
    Mono<ResponseEntity<Resource>> download(
            @PathVariable String id,
            @AuthenticationPrincipal Jwt caller) {
        return files.authorizedFile(caller.getSubject(), id)
            .map(meta -> ResponseEntity.ok()
                .contentType(MediaType.APPLICATION_OCTET_STREAM)
                .header(HttpHeaders.CONTENT_DISPOSITION,
                    ContentDisposition.attachment()
                        .filename(meta.safeName(),
                            StandardCharsets.UTF_8)
                        .build().toString())
                .cacheControl(CacheControl.noStore())
                .body(new FileSystemResource(meta.path())));
    }
}
~~~

`FileAccessService` must verify owner/tenant, expiry, and file status before returning metadata/path. `FileSystemResource` lets WebFlux stream content via its resource writer instead of loading the file into a byte array. If resumable downloads are needed, add and test HTTP **`Range`, `206 Partial Content`, `Content-Range`, `If-Range`, strong ETag, and `416`** policies; do not assume every resource type or proxy handles ranges identically. Limit concurrency, rate, and bandwidth per caller.

Never pass client-supplied file paths into `FileSystemResource`. If using signed URLs to download directly from object storage, treat them as **bearer capabilities** with tight TTLs and scoped permissions, not unbounded access.

## 9. WebClient Also Has Independent Body Codec Limits

An application can have a well-configured WebFlux server yet still fail when calling **downstream**:

~~~java
import org.springframework.web.reactive.function.client.WebClient;

WebClient client = WebClient.builder()
    .baseUrl("https://internal-api.example.test")
    .codecs(configurer ->
        configurer.defaultCodecs()
            .maxInMemorySize(512 * 1024))
    .build();
~~~

`client.get().retrieve().bodyToMono(String.class)` or `bodyToMono(byte[].class)` can buffer the entire response. If downstream returns 50 MiB, use `bodyToFlux(DataBuffer.class)` to stream chunks to disk, or `bodyToFlux(Dto.class)` with per-record-bounded NDJSON.

~~~java
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.http.MediaType;
import reactor.core.publisher.Mono;

Mono<Void> downloadToFile(WebClient client, Path target) {
    return client.get().uri("/v1/exports/latest")
        .accept(MediaType.APPLICATION_OCTET_STREAM)
        .exchangeToMono(response -> {
            if (!response.statusCode().is2xxSuccessful()) {
                // Do not aggregate error bodies of arbitrary size.
                return response.releaseBody()
                    .then(Mono.error(
                        new IllegalStateException(
                            "Downstream export failed")));
            }
            return DataBufferUtils.write(
                response.bodyToFlux(
                    org.springframework.core.io.buffer.DataBuffer.class),
                target, StandardOpenOption.WRITE,
                StandardOpenOption.CREATE_NEW);
        });
}
~~~

`target` must be an application-controlled path, never derived from untrusted URLs. Add byte-counting limits, deadlines, partial-file cleanup on error/cancel, and checksum verification. Avoid calling `bodyToMono(byte[].class)` just to inspect `Content-Length`; headers may be missing or untrustworthy. Some `retrieve()`/`createException()` paths can also buffer **error bodies**, so test both large success and large failure responses.

**Backpressure does not block SSRF:** external URLs require host/scheme allowlists, DNS validation, redirect control, timeouts, and credential-forwarding restrictions.

## 10. HTTP Errors and Responses When Payloads Are Too Large

| Cause | Usually Appropriate Status | Condition |
|---|---|---|
| Unsupported body media type | `415 Unsupported Media Type` | E.g., sending `text/plain` to an octet-stream handler |
| Output `Accept` mismatch | `406 Not Acceptable` | API cannot produce an acceptable representation |
| Malformed JSON / contract length mismatch | `400 Bad Request` | Invalid request body |
| Body exceeds **endpoint/request limit** | `413 Content Too Large` | Rejected early or mid-stream |
| Business file type/checksum failure | `422 Unprocessable Content` per contract | Bytes received, but content rejected |
| File outside tenant permissions | `403` or `404` per policy | Must not leak unauthorized existence |
| Too many concurrent uploads | `429 Too Many Requests` | May include `Retry-After` |
| Disk/storage temporarily unavailable | `503/500` depending on cause | Infrastructure fault, not client blame |

Example where the application **explicitly detects** exceeding `MAX_BYTES` and advice maps the domain exception to 413:

~~~java
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
class UploadProblemAdvice {
    @ExceptionHandler(UploadTooLargeException.class)
    ResponseEntity<ProblemDetail> overLimit() {
        ProblemDetail p = ProblemDetail.forStatus(
            HttpStatus.PAYLOAD_TOO_LARGE);
        p.setTitle("Content too large");
        p.setProperty("code", "UPLOAD_LIMIT_EXCEEDED");
        return ResponseEntity.status(HttpStatus.PAYLOAD_TOO_LARGE)
            .contentType(MediaType.parseMediaType(
                "application/problem+json"))
            .cacheControl(CacheControl.noStore())
            .body(p);
    }
}
~~~

Never unconditionally map every `DataBufferLimitException` to 413: if the app was **reading a downstream response** or buffering in an encoder, the fault is not necessarily the caller's request. When a request exceeds size limits, the server or gateway may close the connection before the client reads an error body; clients must handle connection resets too. Do not immediately retry the exact same oversized file when a size limit error is returned.

## 11. Security and Operations When Streaming

- **Protect before consuming large bodies:** authenticate/authorize and check quotas, media type, and `Content-Length` if present; then enforce real byte limits while streaming. Guard against slow uploads and excessive open connections.
- **Object-level permissions:** sessions/files must belong to the authenticated owner/tenant; storage paths/keys are server-generated, never client `filename`s or URIs.
- **Defend against malicious payloads:** check actual MIME type, scan for malware, guard against archive/zip bombs, verify checksums and file sizes; quarantine until published.
- **Manage pooled buffers:** use `DataBufferUtils` APIs per each overload's release contract; handle discard, error, and cancellation. Unconsumed streams can leak native memory.
- **Backpressure and quotas:** limit rate/concurrency, connections, staging disk, and per-tenant storage; monitor event-loop latency, heap/direct memory, and storage write times.
- **Cancellation and cleanup:** requests can cancel mid-write; provide idempotent staging cleanup and a TTL sweeper so orphan temp files do not accumulate.
- **Observability:** track metrics for bytes in/out, throughput, `413`, `DataBufferLimitException`, cancellations, upload duration, and disk usage; log by route template and anonymized tenant, never bodies or tokens.

Reactive design does not make APIs immune to resource exhaustion. **Codec memory limits, byte limits, time budgets, and concurrency limits** are four distinct boundaries that must be configured, observed, and tested.

## 12. Testing with `WebTestClient`, Reactor, and Resource Pressure

`WebTestClient` is well suited for testing WebFlux APIs. The assertions below assume a configured app/test slice, a valid test principal, and mocked service dependencies:

~~~java
// Assumes WebTestClient client is injected and authenticated.
client.post().uri("/v1/uploads/raw")
    .contentType(MediaType.TEXT_PLAIN)
    .bodyValue("not-binary")
    .exchange()
    .expectStatus().isEqualTo(415);

client.post().uri("/v1/documents")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue("{invalid-json")
    .exchange()
    .expectStatus().isBadRequest();
~~~

To test 413 without **allocating a 100 MiB array in tests**, make `MAX_BYTES` injectable via configuration and set a small threshold in the test profile. Send the body as multiple small `DataBuffer`s to verify **cumulative byte counting** rejects payloads even when each chunk is small. Assert that the service **does not publish the file**, staging is cleaned up, and the error carries code `UPLOAD_LIMIT_EXCEEDED`. For decoder `maxInMemorySize`, send a single JSON record above the threshold and assert the **status returned by your actual exception handler**, rather than assuming the framework returns 413 automatically.

Key test matrix:

| Scenario | Expectation |
|---|---|
| Valid small JSON | Decoded to DTO, `201/200` per contract |
| JSON object over codec limit | Rejected; no OOM, status per policy |
| NDJSON with many small lines | Decoded per record, whole file not buffered |
| Single huge NDJSON record | Bounded by decoder limit |
| Raw upload without `Content-Length` | Real byte limit still enforced |
| Small header length, larger actual body | Rejected, not published |
| Large multipart file, disk nearly full | Safe error returned, staging cleaned up |
| Two uploads from same tenant over quota | Admission control/throttling triggers |
| Client cancels mid-upload | Subscription stops, buffers/temp files released |
| Download with `Range` and ETag | `206/416` and exact bytes if supported |
| WebClient large downstream error body | No unbounded buffering or caller crash |
| Cross-tenant file request | No data or path leaked |

With Reactor `StepVerifier`, verify sequences, completion/errors, and cancellation; in load tests, measure **both heap and direct memory**, event-loop latency, and temp file counts under 100 slow connections. Passing a `Flux.just(...)` unit test does not prove gateways, object storage, or Netty are not buffering in production.

## 13. OpenAPI and Practice Exercise

Example documenting a binary request and expected responses:

~~~yaml
openapi: 3.1.0
info: {title: File API, version: 1.0.0}
paths:
  /v1/uploads/raw:
    post:
      summary: Upload a byte-limited binary file
      security: [{bearerAuth: []}]
      requestBody:
        required: true
        content:
          application/octet-stream:
            schema: {type: string, format: binary}
      responses:
        '201':
          description: File verified and created
          headers:
            Location: {schema: {type: string, format: uri-reference}}
        '400': {description: Invalid body}
        '413': {description: Byte limit exceeded}
        '415': {description: Unsupported media type}
        '429': {description: Quota/concurrency exceeded}
components:
  securitySchemes:
    bearerAuth: {type: http, scheme: bearer}
~~~

### Exercise

A WebFlux API accepts files up to **200 MiB**, returns NDJSON for a 500,000-record report, and calls a downstream service to save an export. Do the following:

1. Choose an appropriate `maxInMemorySize` for small JSON metadata; explain why not to set 200 MiB.
2. Design `POST /uploads` accepting `application/octet-stream` or multipart, with real byte limits, staging, and tenant authorization.
3. Write pseudocode for streaming `Flux<DataBuffer>` -> file/object storage with backpressure, checksum, and cleanup on error/cancel.
4. Design an NDJSON endpoint using `Flux<DTO>` with per-record bounds; compare with pagination and async exports.
5. Configure `WebClient` to download a 200 MiB response without calling `bodyToMono(byte[].class)`.
6. Specify HTTP statuses for wrong media type, malformed JSON, byte quota exceeded, concurrency limit exceeded, and disk errors.
7. Write at least eight tests covering codec limits, byte counting, cross-tenant access, cancellation, cleanup, backpressure, and downstream errors.

**Hint:** keep codec limits modest, stream into staging, count bytes, and scan before publishing. NDJSON suits record-by-record reading; long-running jobs belong behind async exports + authorized result URIs.

## 14. Key Takeaways

In Spring WebFlux, **`Mono`/`Flux` alone do not guarantee safe streaming**. You must know which codecs buffer bodies, limit `maxInMemorySize` per decoded element, and enforce separate byte, disk, and concurrency quotas. For large files, use `DataBuffer` or `FilePart` with backpressure-aware writes and error/cancel cleanup; for multi-record datasets, choose NDJSON, pagination, or async exports to fit the use case.

A reliable API also requires **proper HTTP statuses, resource-level authentication and authorization, disciplined buffer lifecycle handling, server and WebClient testing**, plus metrics for RAM/direct memory and staging disk. Simply increasing codec buffers whenever `DataBufferLimitException` occurs is the fastest path to production outages.
