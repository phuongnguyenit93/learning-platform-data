# Streaming Reads, Writes, and Memory Control

## 1. Objectives and real-world problem

In the **INTEGRATION_API_REST** module, beyond resources, URIs, HTTP methods, status codes, and data contracts, learners must handle large requests and responses **correctly, safely, and operationally**. The **Files and Large Payloads** chapter focuses on streaming reads and writes so every upload or download does not turn into a giant byte array inside the JVM.

Example: a multi-tenant document service receives 500 MiB PDFs, scans for malware, stores them in object storage, and lets authorized users download them. Calling **MultipartFile.getBytes()** for 20 concurrent uploads could require roughly **10 GiB** of RAM for the payloads alone, excluding application heap, buffer copies, and garbage collection overhead. Streaming processes small chunks at a time, though connections, threads, disk space, bandwidth, and timeouts must still be controlled.

After this lesson, you will be able to:

- Distinguish **streaming**, **buffering/spooling**, **backpressure**, and **zero-copy**.
- Use InputStream/OutputStream, MultipartFile, and StreamingResponseBody with proper lifecycles.
- Design REST contracts for uploads, downloads, scanning, size errors, and binary content.
- Bound actual bytes read, file/request sizes, concurrency, staging disk, and timeouts.
- Protect tenant permissions, formats, storage paths, checksums, malware handling, and signed URLs.
- Document OpenAPI, test timeouts/cancellation and concurrent load, and complete a practical exercise.

**Running scenario:** each organization can upload documents; only documents in the **READY** state and matching permissions may be downloaded.

## 2. Streaming does not mean zero buffering

**Pattern unsuitable for large files:**

~~~java
byte[] payload = multipartFile.getBytes(); // Heap grows with the entire file
storage.save(payload);
~~~

**Sequential chunked processing pattern:**

~~~java
try (InputStream in = source.open();
     OutputStream out = destination.open()) {
    byte[] buffer = new byte[64 * 1024];
    int n;
    while ((n = in.read(buffer)) != -1) {
        if (n > 0) out.write(buffer, 0, n);
    }
}
~~~

Each request holds a single **64 KiB** buffer instead of allocating an array sized to the full file. Yet that is only this loop's buffer; the HTTP server, TLS layer, storage SDK, and other components still allocate their own memory.

| Concept | Meaning |
| --- | --- |
| **Streaming** | Reading/writing data chunks sequentially without holding the entire payload in heap |
| **Buffering** | Temporarily holding data in RAM or an intermediate layer's memory buffer |
| **Spooling** | Writing received data to temporary files on disk for later processing |
| **Backpressure** | A slow consumer throttling the data production rate of the producer |
| **Zero-copy** | Optimization avoiding some data copies; not automatic just by using streams |
| **Cancellation** | Releasing work/resources when a request or client disconnects |

~~~mermaid
flowchart LR
    C[Client] --> G[Gateway / proxy]
    G --> S[Servlet container / multipart parser]
    S --> A[Spring API]
    A --> T[Staging / scan]
    T --> O[(Object storage)]
~~~

**Common pitfall:** Spring MVC's **MultipartFile.getInputStream()** does not guarantee the stream flows straight from the socket to the controller. The Servlet multipart parser may already buffer the part in RAM or **spool it to disk**; gateways may also buffer requests. Check settings across **all tiers** when evaluating end-to-end streaming.

**Example memory budget:** 500 downloads × 64 KiB buffer ≈ **31.25 MiB just for these loop buffers**. Actual total memory also includes thread stacks, TLS, native/direct buffers, libraries, and application objects. A slow streaming request also ties up a connection and worker thread even when its buffer is small.

## 3. REST contract for the file resource

| Purpose | Method and URI | Semantics |
| --- | --- | --- |
| Create file resource | **POST /api/v1/files** | 201 when creation completes, includes Location |
| View metadata/status | **GET /api/v1/files/{id}** | 200 JSON containing state, size, checksum when authorized |
| Download content | **GET /api/v1/files/{id}/content** | 200 binary, or 206 if Range is genuinely supported |
| Delete file | **DELETE /api/v1/files/{id}** | 204 once operation completes per contract |
| Create upload session | **POST /api/v1/upload-sessions** | For resumable/large uploads |

If a file is saved but **not yet malware-scanned**, the resource can be in **PENDING_SCAN**. The API may return **201 Created** with that status once the resource exists, or **202 Accepted** if work is merely queued and incomplete. Never let GET content on a PENDING_SCAN file serve unvetted bytes.

### 3.1. multipart/form-data upload

~~~http
POST /api/v1/files HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: multipart/form-data; boundary=abc123

--abc123
Content-Disposition: form-data; name="file"; filename="report.pdf"
Content-Type: application/pdf

[file bytes]
--abc123--
~~~

Once a downloadable file has been created:

~~~http
HTTP/1.1 201 Created
Location: /api/v1/files/7f18
Content-Type: application/json
Cache-Control: no-store

{"id":"7f18","state":"READY","size":7340032}
~~~

**Filename** and **Content-Type** inside multipart come from the client and do not prove a safe path or file type.

### 3.2. Binary download

~~~http
GET /api/v1/files/7f18/content HTTP/1.1
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="report.pdf"
Content-Length: 7340032
Cache-Control: private, no-store
X-Content-Type-Options: nosniff

[file bytes]
~~~

**Content-Length** must only be set when the exact byte count to be transmitted is known. When unknown, omit Content-Length so the HTTP stack handles framing. HTTP/1.1 may use chunked transfer encoding; never manually add **Transfer-Encoding: chunked** on HTTP/2. Downloads must enforce authentication, authorization, and state checks **before streaming begins**.

## 4. Multi-layer size limits

Checking **file.getSize()** only in the controller can be too late if the container already spooled the entire request. Enforce limits simultaneously at:

1. **Gateway:** body size, request timeout, concurrent uploads, rate limits.
2. **Servlet multipart parser:** max file, max request, part count, and RAM/temp-disk policies.
3. **Service:** count **actual received bytes**, not just relying on Content-Length.
4. **Storage:** tenant quotas, staging disk, object counts, and cleanup.
5. **Business:** file type, document rules, authorized users/tenants.

Illustrative Spring Boot configuration:

~~~yaml
spring:
  servlet:
    multipart:
      max-file-size: 100MB
      max-request-size: 105MB
      file-size-threshold: 0B
~~~

Thresholds are **examples** to tailor to your product and container version. **file-size-threshold: 0B** typically directs multipart file content to temporary storage instead of keeping large amounts in RAM, though it **does not** guarantee no other layer buffers.

**Content-Length is a request hint**, which may be absent or inaccurate compared to actual data; always count bytes while reading. For ZIP/image/compressed files, also enforce **decompressed size**, entry count, nesting depth, and processing time. A small compressed file can trigger huge resource consumption.

### 4.1. Rejection cases

| Reason | Suggested HTTP status |
| --- | --- |
| Request body exceeds limit | **413 Content Too Large** |
| Unsupported media type | **415 Unsupported Media Type** |
| Content violates schema/business rules | **400 or 422**, per contract |
| Unauthenticated | **401** with appropriate challenge |
| Unauthorized or hidden file | **403/404** per policy |
| Rate limit exceeded | **429 Too Many Requests** |
| Storage temporarily unavailable | **503 Service Unavailable** where appropriate |

The gateway may return 413 **before the controller runs**. If the API publishes Problem Details, standardize errors at the gateway as well, not only in @RestControllerAdvice.

## 5. Spring Boot: bounded streaming upload

Java 17+, Spring MVC example: file is **streamed from MultipartFile to private staging**, hashed incrementally with SHA-256, and scanned before producing a READY file.

### 5.1. Controller

~~~java
@RestController
@RequestMapping("/api/v1/files")
public class FileController {
    private final UploadService uploads;

    public FileController(UploadService uploads) {
        this.uploads = uploads;
    }

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public ResponseEntity<FileReceipt> upload(
            @RequestPart("file") MultipartFile file,
            Authentication authentication) throws IOException {

        FileReceipt receipt = uploads.accept(file, authentication);
        return ResponseEntity
                .created(URI.create("/api/v1/files/" + receipt.id()))
                .body(receipt);
    }
}

public record FileReceipt(UUID id, String state, long size, String sha256) {}
~~~

### 5.2. Service reading in chunks and enforcing byte count

~~~java
@Service
public class UploadService {
    private static final long MAX_BYTES = 100L * 1024 * 1024;
    private static final int BUFFER_SIZE = 64 * 1024;

    private final Path stagingDirectory;
    private final UploadAuthorization acl;
    private final MalwareScanner scanner;
    private final FileStorage storage;

    // Dependencies are constructor-injected in a real application.

    public FileReceipt accept(
            MultipartFile file, Authentication principal) throws IOException {

        UploadScope scope = acl.requireCanUpload(principal);
        Path staged = Files.createTempFile(
                stagingDirectory, "upload-", ".part");

        try {
            MessageDigest digest;
            try {
                digest = MessageDigest.getInstance("SHA-256");
            } catch (NoSuchAlgorithmException ex) {
                throw new IllegalStateException("SHA-256 unavailable", ex);
            }

            long total = 0;
            try (InputStream in = file.getInputStream();
                 OutputStream out = Files.newOutputStream(
                         staged, StandardOpenOption.TRUNCATE_EXISTING)) {

                byte[] buffer = new byte[BUFFER_SIZE];
                int n;
                while ((n = in.read(buffer)) != -1) {
                    if (n == 0) continue;
                    if (n > MAX_BYTES - total) {
                        throw new FileTooLargeException();
                    }
                    out.write(buffer, 0, n);
                    digest.update(buffer, 0, n);
                    total += n;
                }
            }

            scanner.requireSafe(staged);
            String sha256 = HexFormat.of().formatHex(digest.digest());
            return storage.persistStaged(
                    staged, scope.tenantId(), total, sha256);
        } finally {
            Files.deleteIfExists(staged);
        }
    }
}
~~~

**Key points:** fixed buffer; byte-count limit; try-with-resources; server-generated temp name; incremental checksum; staging cleanup on error paths too. **Never use MultipartFile.getBytes() or InputStream.readAllBytes().**

**Additions needed for production:**

- Configure staging directory with least-privilege filesystem permissions, quotas, and post-crash orphan cleanup.
- **UploadAuthorization**, **MalwareScanner**, **FileStorage**, and **FileTooLargeException** are abstractions requiring implementation. Limit exceptions should map to 413.
- Unresponsive scanners must keep the file **quarantined/failed**, never default to READY; enforce timeouts and allowed formats.
- **persistStaged** must coordinate object storage and metadata consistently. Those two systems typically lack a shared transaction: use durable states, reconciliation, and orphan deletion if DB commit fails.
- Never use **getOriginalFilename()** as a path/object key; normalize any stored download name.
- Enforce total multipart request size, part counts, concurrency, and quotas beyond the 100 MiB limit.
- SHA-256 checks **integrity** only; it does not prove a file is harmless.

The code is simplified for instruction; imports, constructors, and exception mappings are omitted and not runnable as a standalone project.

## 6. Storage and publication lifecycle

~~~mermaid
flowchart TD
    A[Streamed upload] --> B[Staging / quarantine]
    B --> C[Validate + hash + malware scan]
    C --> D{Meets criteria?}
    D -- No --> E[REJECTED / cleanup]
    D -- Yes --> F[Persist object + metadata]
    F --> G[READY and downloadable]
~~~

Suggested state machine: **UPLOADING → PENDING_SCAN → READY**, or **FAILED/REJECTED**. Never issue signed download URLs, cache entries, or READY metadata before the object is verified safe and permissions are checked.

**Object storage and DB are not atomic like a single SQL transaction.** When a step fails, use intermediate states, cleanup jobs, bounded retries, and reconciliation checks. For async workflows, use an outbox/event ID so worker retries do not cause duplicate effects.

Scanned files must be protected against silent replacement before download: bind scan results to the **object key/generation/checksum** of those exact bytes. If an object is overwritten after scanning, it must be re-scanned or stored using immutable object versions.

## 7. Streaming download with StreamingResponseBody

Spring MVC provides **StreamingResponseBody** to write to an OutputStream without allocating a **byte[]** for the whole file.

~~~java
@GetMapping(value = "/{id}/content",
            produces = MediaType.APPLICATION_OCTET_STREAM_VALUE)
public ResponseEntity<StreamingResponseBody> download(
        @PathVariable UUID id,
        Authentication authentication) {

    StoredFile file = fileService.requireReadable(id, authentication);
    // Verified tenant, permissions, READY state, and metadata.

    StreamingResponseBody body = output -> {
        try (InputStream in = storage.open(file.objectKey())) {
            byte[] buffer = new byte[64 * 1024];
            int n;
            while ((n = in.read(buffer)) != -1) {
                if (n > 0) output.write(buffer, 0, n);
            }
        }
    };

    ContentDisposition attachment = ContentDisposition.attachment()
            .filename(file.safeDownloadName(), StandardCharsets.UTF_8)
            .build();

    return ResponseEntity.ok()
            .contentType(MediaType.APPLICATION_OCTET_STREAM)
            .contentLength(file.size())
            .header(HttpHeaders.CONTENT_DISPOSITION, attachment.toString())
            .header(HttpHeaders.CACHE_CONTROL, "private, no-store")
            .header("X-Content-Type-Options", "nosniff")
            .body(body);
}
~~~

**fileService, storage, StoredFile** are abstractions. You need a **bounded thread/queue AsyncTaskExecutor** for MVC streaming. Small streams do not help if thousands of slow clients tie up threads and sockets indefinitely.

**Client disconnect:** writing may throw IOException. Try-with-resources closes the InputStream; record metrics/correlation ID, abort work, and avoid retrying the whole transfer on the server. Once a **200 response has sent headers/body**, you cannot switch to a JSON 500/Problem Details error. Clients must check Content-Length/checksum to detect incomplete files.

**Async context:** security context/MDC/tracing do not automatically propagate to worker threads by default. Authorize before streaming, capture trusted metadata, and use controlled context propagation. Define a clear policy for permissions revoked mid-download.

### 7.1. HEAD, Range, and resume download

The example supports **full-file GET only**. If advertising **Range**, handle it accurately:

~~~http
GET /api/v1/files/7f18/content HTTP/1.1
Range: bytes=0-1048575
~~~

~~~http
HTTP/1.1 206 Partial Content
Accept-Ranges: bytes
Content-Range: bytes 0-1048575/7340032
Content-Length: 1048576
Content-Type: application/octet-stream

[first 1 MiB]
~~~

You must support the semantics of **206**, **416 Range Not Satisfiable**, **If-Range**, validators, and potentially multiple ranges per contract. **Do not add Accept-Ranges: bytes to the StreamingResponseBody code above**, because that sample does not implement Range handling. For large videos/resumes, prefer object storage/CDNs with tested Range support. **HEAD** should return the same representation metadata without a body.

## 8. Backpressure, concurrency, and resources

When a client reads slowly, writing to OutputStream can **block**, slowing the next read iteration: a form of backpressure in blocking pipelines. However, it still holds a thread and connection. You must bound:

| Resource | Control |
| --- | --- |
| Heap and native buffers | Fixed buffers, never accumulate entire payload |
| Threads/queues | Bounded executor, bulkheads, and timeouts |
| Sockets/bandwidth | Concurrent stream limits, idle timeouts, rate limits |
| Staging disk | Quotas, headroom, orphan cleanup |
| Multipart parser | File/request limits, spool config |
| Storage SDK | Connection pools, bounded retries/backoff |
| Database | Short metadata transactions, never hold locks during streams |

**Spring WebFlux** can use **Flux<DataBuffer>** and reactive backpressure when all components support it. Yet WebFlux alone does not prevent OOM if DataBuffers are collected unboundedly, buffers are leaked without release, or the storage client still blocks. **Zero-copy/sendfile** is an optimization depending on server, TLS, and data source; it is not required for correct stream handling.

### 8.1. Streaming does not solve every large-load issue

A loop streaming 64 KiB chunks from object storage may still stay alive for minutes due to slow clients. Track **active streams**, p95 duration, throughput, queue depth, GC, file descriptors, socket errors, and staging disk usage. A system with high cache hit ratios or raw transfer speed can still overload if slow downloads are unbounded.

## 9. Upload/download security

Uploads are **untrusted input**. Key rules:

1. **Resource/tenant authorization:** validate upload/download/scan status from the authenticated principal; never trust client-supplied tenantId in queries or headers.
2. **Format validation:** client Content-Type and extensions can be spoofed; check magic bytes/signatures, use bounded parsers, and allowlists.
3. **Malware scan/quarantine:** never serve unscanned or scan-failed bytes; enforce timeouts and retry mechanisms.
4. **Path traversal:** never use user filenames in paths; generate server-side UUID/object keys and sanitize display names.
5. **Archive bombs:** limit decompressed bytes, entry count, nesting depth, CPU/time; block symlinks/path traversal on extraction.
6. **Stored XSS/content sniffing:** for untrusted files, prefer attachment, octet-stream, nosniff, and properly encoded Content-Disposition.
7. **Encryption/quotas:** HTTPS, encryption at rest, least-privilege storage ACLs, and quotas including in-flight uploads.
8. **Audit:** actor, tenant, ID, size, outcome, request ID; never log tokens, binary contents, or presigned URLs.
9. **SSRF:** when APIs accept a URL for server-side file fetching, restrict target IPs/DNS, redirects, and network egress; streaming does not prevent SSRF.
10. **Checksums:** hash the exact stored/served bytes; verify against trusted sources when needed, without treating hashes as malware scanners.

**Do not merely hide content from JSON listings:** if the object store exposes public URLs or unrevoked old links, files can still be fetched directly. Enforce authorization on the **actual byte-serving path**, including signed URLs.

## 10. Very large files: upload sessions and object storage

For multi-GiB files, avoid routing every byte through the application. A common architecture:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant O as Object Storage
    participant W as Scan Worker
    C->>A: POST /upload-sessions
    A-->>C: Session + scoped upload URL
    C->>O: PUT parts / bytes
    O-->>C: Part receipts
    C->>A: Complete session
    A->>O: Verify size/checksum/object generation
    A->>W: Request scan
    W-->>A: Scan result
    A-->>C: READY once requirements pass
~~~

A **pre-signed URL** is a time-limited bearer capability: anyone holding it can act within the signed scope. Restrict method, object key, TTL, upload conditions, and never log the URL. Issue signed **download** URLs only for READY files with active permissions.

A **resumable upload** requires uploadSessionId, part ID/offset, per-part checksums, TTL, commit/abort semantics, and duplicate-part handling. A plain HTTP multipart request cannot be resumed unless the protocol supports it.

~~~http
POST /api/v1/upload-sessions HTTP/1.1
Content-Type: application/json

{"filename":"archive.zip","expectedSize":1073741824}
~~~

~~~http
HTTP/1.1 201 Created
Location: /api/v1/upload-sessions/us-91
Content-Type: application/json

{"id":"us-91","state":"UPLOADING","maxPartSize":8388608}
~~~

This is an **illustrative contract**, not a standardized resumable protocol. Quotas must account for **in-progress** uploads so clients cannot bypass limits with multiple parallel sessions.

### 10.1. Retries and idempotency

**POST uploads are not inherently idempotent.** If a client times out after the server saved the object, issuing a new POST can create a duplicate. Use an **Idempotency-Key** with fingerprint/tenant scope/TTL and operation state; for multipart, deduplicate by uploadSessionId + partId/offset + checksum.

Never interpret 504/connection reset as "not committed." Clients should query the upload session or file metadata before starting a new intent. Retry with backoff and caps; avoid infinite loops.

## 11. Describing the binary contract in OpenAPI 3.1

~~~yaml
openapi: 3.1.0
info:
  title: File Streaming API
  version: 1.0.0
paths:
  /api/v1/files:
    post:
      operationId: uploadFile
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          multipart/form-data:
            schema:
              type: object
              required: [file]
              properties:
                file:
                  type: string
                  format: binary
      responses:
        '201':
          description: File resource created
          headers:
            Location:
              schema:
                type: string
        '202':
          description: Accepted for asynchronous processing
        '413':
          description: Payload exceeds limit
        '415':
          description: Unsupported content type
        '401':
          description: Unauthenticated
        '403':
          description: Forbidden
  /api/v1/files/{id}/content:
    get:
      operationId: downloadFile
      security:
        - bearerAuth: []
      parameters:
        - in: path
          name: id
          required: true
          schema:
            type: string
            format: uuid
      responses:
        '200':
          description: Full file stream
          headers:
            Content-Length:
              schema:
                type: integer
            Content-Disposition:
              schema:
                type: string
            Cache-Control:
              schema:
                type: string
          content:
            application/octet-stream:
              schema:
                type: string
                format: binary
        '401':
          description: Unauthenticated
        '403':
          description: Forbidden
        '404':
          description: Not found or not published
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
~~~

**OpenAPI does not enforce streaming.** If the API supports Range, explicitly document 206/416, Content-Range, and preconditions. For errors, add **RFC 9457 Problem Details** matching each error source (gateway, servlet, application).

## 12. Functional and load testing matrix

| Test | Setup / action | Outcome to prove |
| --- | --- | --- |
| Valid small file | Upload test PDF | 201, Location, accurate metadata, matching bytes |
| Exact threshold | Upload MAX_BYTES | Not falsely rejected |
| One byte over | Upload MAX_BYTES+1 | 413, not READY, staging cleaned up |
| Missing Content-Length | Stream with unknown length | Byte-read limit still enforced |
| Multi-part request | Send multiple fields/files | Total size, part count, quota bounded |
| Spoofed MIME / malware | Send invalid format file | Quarantined/REJECTED, cannot download |
| Malicious filename | ../, CRLF, special characters | No path traversal or header injection |
| Tenant B accesses Tenant A file | Use Tenant B token | 403/404, no bytes/metadata exposed |
| Client cancels download | Close socket mid-stream | InputStream closed, thread/connection freed |
| Storage fails mid-stream | Throw IOException after partial bytes | Never inject JSON into binary body |
| Upload timeout after commit | Retry with same key/session | No unintended duplicate files/parts |
| Scan/DB failure | Crash mid-step | No false READY, cleanup or reconciliation |
| Slow client | Read response slowly byte by byte | Bounded concurrency/timeouts work |
| Concurrent load | Many large uploads/downloads | Heap, GC, disk, pools, queues stay stable |
| Range/If-Range | When supported by API | Accurate 206/416, Content-Range |

**Memory unit test:** use a **synthetic InputStream generating chunks** up to MAX_BYTES+1 instead of allocating a large file in RAM; assert the service throws FileTooLargeException and deletes temp files. This proves the byte-count limit does not rely on Content-Length.

**End-to-end test:** must pass through production-like gateway/multipart parser and storage; service-only unit tests do not show whether the proxy buffers, returns 413, or enforces timeouts properly. Measure heap/native memory, active streams, p95/p99, staging disk, file descriptors, cancellation, checksum mismatches, and throughput.

## 13. Practical exercise: 2 GiB upload for multi-tenant SaaS

**Context:** a platform hosts 200 tenants with separate storage quotas. Customers upload up to **2 GiB**, connections may drop, and files become downloadable only after scanner approval. The API runs Spring Boot behind a gateway and stores objects in cloud object storage.

### Tasks (100 points)

1. **REST contract – 25 points:** design upload session, part upload, complete, metadata/status, and download; distinguish 201/202/413/409/422, expiry, and retries.
2. **Resources – 25 points:** pick buffer/chunk size, concurrency, RAM/disk quotas, upload timeouts, and slow-client handling. Contrast application streaming with gateway/container buffering.
3. **Security/consistency – 25 points:** tenant ACLs, scoped signed URLs, staging/quarantine, scanning, checksums, generated object keys, cleanup/reconciliation, and READY criteria.
4. **Testing – 25 points:** write at least eight tests, requiring +1 byte overflow, missing Content-Length, cross-tenant, ZIP bomb, part retry, client cancellation, storage error, and scan failure. Name four operational metrics.

**Solution guide:** create an upload session after verifying permissions/quotas; clients upload parts directly to storage via TTL-scoped capabilities; API confirms complete only after checking object generation/size/checksum. Workers move **PENDING_SCAN → READY** on scan pass; deny download URLs until READY. Parts carry identifiers/checksums for safe retry; expired sessions are cleaned up. Monitor active sessions, staging usage, scan queue lag, and upload failure rates.

## 14. Summary checklist

- [ ] Never use **getBytes/readAllBytes/byte[]** for unbounded files.
- [ ] Distinguish application streaming from gateway/servlet buffering.
- [ ] Use fixed buffers, byte-count limits, and try-with-resources.
- [ ] Enforce file/request/part limits, timeouts, concurrency, quotas, and staging disk bounds.
- [ ] Authorize, format-check, and scan files before marking READY.
- [ ] Never trust client-declared filename, MIME, Content-Length, or tenant.
- [ ] Downloads enforce cache control, Content-Disposition, and nosniff.
- [ ] Understand that errors after sending partial body bytes cannot be turned into JSON 500.
- [ ] Never advertise Range without true 206/416 support.
- [ ] Include retry/idempotency and reconciliation when storage and DB diverge.
- [ ] Maintain OpenAPI, HTTP/gateway tests, load tests, and resource profiling.

**Takeaway:** streaming keeps **memory independent of file size**, yet does not by itself protect the system from thread, disk, or connection exhaustion or data leaks. A reliable large-file REST API combines **HTTP contracts, multi-layer limits, authorization, scanning, consistency, backpressure, and load testing**.

### Reference standards

- **RFC 9110 – HTTP Semantics:** HTTP Range, Content-Length, 206/413/415/416, and headers.
- **RFC 7578 – multipart/form-data:** multipart upload framing.
- **RFC 9111 – HTTP Caching:** sensitive data storage and cache control.
- **RFC 9457 – Problem Details for HTTP APIs:** consistent JSON error bodies.
- **OpenAPI Specification 3.1:** binary requests and responses.
- **Spring Framework / Spring Boot:** MultipartFile, StreamingResponseBody, async MVC, and multipart config.
