# MultipartFile, Resource, and File Download Responses

## 1. Problem: Receiving Files Safely and Serving Accurate Bytes

An application uploads PDFs via `POST /orders/{id}/attachments` and downloads them via `GET /orders/{id}/attachments/{attachmentId}/content`. Three boundaries exist:

1. **HTTP request** carries file bytes and metadata as `multipart/form-data`.
2. **Server** checks caller permissions, limits, and content, then stores metadata and bytes in a controlled location.
3. **HTTP response** returns the stored bytes with `Content-Type`, `Content-Disposition`, length, validators, and cache policy.

In Spring MVC, `MultipartFile` represents an **uploaded file part in a request**, whereas `Resource` is an abstraction for **reading a data source** from memory, filesystem, classpath, or elsewhere. Neither automatically guarantees safety, durable storage, idempotency, or access control.

This lesson belongs to the **Spring MVC** chapter of `INTEGRATION_API_REST`, combining resource/URI design, HTTP methods/statuses, data contracts, caching, authentication/authorization, idempotency, OpenAPI, and Java/Spring REST API testing.

After this lesson, learners should be able to:

- Build upload endpoints with `MultipartFile`, using `@RequestPart` for JSON metadata and `@RequestParam` where fitting.
- Understand temp file lifecycles and the differences among `getBytes()`, `getInputStream()`, and `transferTo()`.
- Serve downloads via `ResponseEntity<Resource>`, stream efficiently, and set headers accurately.
- Distinguish 200/201/202/206/304/413/415/422 alongside error policies.
- Protect filenames, MIME types, sizes, malware scanning, tenants, caches, and retention; test **actual bytes** over HTTP.

## 2. Multipart/form-data on the Wire

A multipart request contains multiple **parts**, each with its own headers and body separated by a boundary. Example sending a PDF alongside JSON metadata:

```http
POST /orders/ord-42/attachments HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: multipart/form-data; boundary=upload_demo_7

--upload_demo_7
Content-Disposition: form-data; name="metadata"
Content-Type: application/json

{"category":"INVOICE","description":"November invoice"}
--upload_demo_7
Content-Disposition: form-data; name="file"; filename="invoice.pdf"
Content-Type: application/pdf

[%PDF-1.7 ... binary bytes ...]
--upload_demo_7--
```

This is an **illustrative** snippet: real wire payloads use CRLF line endings and exact binary bytes; the bracketed placeholder is not a real PDF. The request-level `Content-Type` boundary must match the body.

In browsers, `FormData` generates the boundary automatically:

```javascript
const form = new FormData();
form.append("metadata", new Blob(
  [JSON.stringify({category: "INVOICE", description: "November invoice"})],
  {type: "application/json"}
));
form.append("file", selectedFile, selectedFile.name);

const response = await fetch("/orders/ord-42/attachments", {
  method: "POST",
  body: form,
  credentials: "include"
});
if (!response.ok) throw new Error("Upload failed");
```

**Do not set `Content-Type: multipart/form-data` manually in this `fetch` call**; the browser must append the boundary. When using bearer tokens, handle `Authorization` appropriately; this snippet illustrates cookie/session usage.

| Component | Meaning | Trust Boundary |
| --- | --- | --- |
| `Content-Type: multipart/form-data; boundary=...` | Whole-request format | Invalid boundary breaks parsing |
| `Content-Disposition: form-data; name="file"` | Part name for Spring binding | Caller can pick arbitrary part names |
| `filename="invoice.pdf"` | Client-supplied filename | **Not a trusted storage path** |
| `Content-Type: application/pdf` on file part | Client-declared MIME | **Does not prove bytes are PDF** |
| `Content-Type: application/json` on metadata part | Selects JSON converter | DTO must still be validated after deserialization |

`multipart/form-data` is a single request carrying multiple parts; it does **not** provide multi-request resumable chunk uploads (such as chunk protocols or object-storage multipart uploads).

## 3. @RequestParam, @RequestPart, and MultipartFile

When receiving a single file:

```java
@PostMapping(path = "/files",
             consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
ResponseEntity<Void> uploadSimple(
    @RequestParam("file") MultipartFile file
) {
    // Process synchronously or persist durably before responding.
    return ResponseEntity.accepted().build();
}
```

With a JSON part carrying its own media type:

```java
record AttachmentMetadata(
    @NotNull AttachmentCategory category,
    @Size(max = 200) String description
) {}

enum AttachmentCategory { INVOICE, OTHER }

@PostMapping(path = "/orders/{id}/attachments",
             consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
ResponseEntity<?> upload(
    @PathVariable String id,
    @Valid @RequestPart("metadata") AttachmentMetadata metadata,
    @RequestPart("file") MultipartFile file,
    Authentication caller
) {
    // Call service: verify permissions, quota, persist durably, create resource.
    return ResponseEntity.accepted().build();
}
```

`@RequestParam` fits simple form fields or files. `@RequestPart` is especially helpful when using `HttpMessageConverter` to deserialize a JSON part into a DTO. The `metadata` part should declare `Content-Type: application/json`; sending JSON as `text/plain` may be rejected depending on converter/config—never assume Spring guesses JSON automatically.

| MultipartFile API | Purpose | What to Control |
| --- | --- | --- |
| `isEmpty()` | Empty/zero-content part | Are empty files valid for your domain? |
| `getSize()` | Received size in bytes | Also enforce gateway, container, and quota limits |
| `getOriginalFilename()` | Client-provided filename | May be null, contain paths, or dangerous characters |
| `getContentType()` | Declared MIME type | Never substitutes for magic-byte/format verification |
| `getInputStream()` | Stream bytes | Use try-with-resources whenever possible |
| `getBytes()` | Loads entire file into a `byte[]` | Easily exhausts memory on large files |
| `transferTo(...)` | Copy/move to destination | Implementation-dependent; pass a safe server path |

**Lifecycle:** `MultipartFile` backing data may reside in RAM or a Servlet container/multipart resolver temp file. Temporary files can be deleted once the request finishes. **Never pass `MultipartFile` into a queue or `@Async` method to read after the controller returns.** For background processing, persist bytes durably first and pass only a file/job ID to the worker.

## 4. Size Limits and Infrastructure-Layer Errors

With Spring Boot Servlet multipart handling:

```yaml
spring:
  servlet:
    multipart:
      enabled: true
      max-file-size: 15MB
      max-request-size: 18MB
      file-size-threshold: 0B
      # location: /server-managed-temp-dir
```

Numbers are illustrative. `max-file-size` applies per file; `max-request-size` caps the **entire request**, including metadata and multipart framing. `file-size-threshold` governs RAM vs. temp-file spooling, not file safety. Behind a proxy/gateway, configure limits at **every layer** and test actual client behavior.

| Situation | Appropriate Status |
| --- | --- |
| Gateway/container blocks oversized request | **413 Content Too Large** |
| Endpoint accepts multipart only, client sends `application/json` | **415 Unsupported Media Type** |
| Missing part, bad boundary, unparseable JSON metadata | **400 Bad Request** |
| Syntactically valid metadata violating domain rules | **422 Unprocessable Content** if contract chooses |
| User lacks permission to attach files to order | **403** or 404 per policy |
| Temporary quota/rate limit exceeded | **429 Too Many Requests** where applicable |

If a gateway rejects a request before it reaches Spring, `@RestControllerAdvice` **cannot** format that error response. Checking `file.getSize()` solely inside the controller is also too late to protect temp disk and parsers against giant uploads.

## 5. HTTP Contract: Creating Attachments and Downloading Bytes

Once bytes are durably stored and eligible for download, the API can return:

```http
HTTP/1.1 201 Created
Location: /orders/ord-42/attachments/att-91
Content-Type: application/json
Cache-Control: no-store

{
  "id": "att-91",
  "orderId": "ord-42",
  "fileName": "invoice.pdf",
  "mediaType": "application/pdf",
  "sizeBytes": 483621,
  "state": "AVAILABLE",
  "links": {
    "self": "/orders/ord-42/attachments/att-91",
    "content": "/orders/ord-42/attachments/att-91/content"
  }
}
```

`201` indicates the attachment was created; `Location` points to the **new metadata resource**. If asynchronous malware scanning is needed, choose `202 Accepted` or `201` with state `PENDING_SCAN` per contract, yet **never report `AVAILABLE` before content is cleared for download**.

`POST` is not inherently idempotent. If an upload succeeds and the response is lost, a retry can create a second attachment. Use `Idempotency-Key` scoped by caller/operation, payload fingerprinting, unique constraints, and TTLs; for large files, include a streaming-verified checksum. Identical filenames alone **do not** prove identical intent.

Separate endpoints:

```text
GET    /orders/ord-42/attachments/att-91         -> JSON metadata
GET    /orders/ord-42/attachments/att-91/content -> bytes
DELETE /orders/ord-42/attachments/att-91         -> delete per policy
```

Never embed large files as Base64 inside JSON without compelling justification: Base64 inflates payload size and encode/decode overhead.

## 6. Storage Pipeline: Quarantine Before Publishing

```mermaid
flowchart TD
    A["POST multipart/form-data"] --> B["Auth, permissions, quota"]
    B --> C["Size-limited parser; validate metadata"]
    C --> D["Stream to quarantine with server-generated storage key"]
    D --> E["Verify file signature, format, malware"]
    E --> F{"Passes policy?"}
    F -- "No" --> G["Delete/quarantine; return error or FAILED state"]
    F -- "Yes" --> H["Publish durable artifact + metadata/checksum"]
    H --> I["201 + Location or update job state"]
```

Never use a client filename as a storage path, and never store uploads in a public web root. Production pipelines must handle partial DB/storage failures: `PENDING_SCAN/AVAILABLE/FAILED` states, orphan cleanup, bounded retries, and auditing.

### Java: Streaming Safely to Temporary Storage

The snippet illustrates only **a server-managed directory, random keys, and byte capping**; it does not replace antivirus scanning, transactions, or object storage:

```java
@Service
class QuarantineStorage {
    private final Path quarantineDir;

    QuarantineStorage(@Value("${app.upload.quarantine-dir}") Path dir) {
        quarantineDir = dir.toAbsolutePath().normalize();
    }

    StoredTemp save(MultipartFile file) throws IOException {
        if (file.isEmpty()) throw new InvalidUploadException("empty_file");
        long max = 15L * 1024 * 1024;
        if (file.getSize() > max) throw new UploadTooLargeException();

        Files.createDirectories(quarantineDir);
        Path temp = Files.createTempFile(quarantineDir, "pending-", ".upload");
        try {
            try (InputStream in = file.getInputStream();
                 OutputStream out = Files.newOutputStream(temp)) {
                byte[] buf = new byte[64 * 1024];
                long total = 0;
                int n;
                while ((n = in.read(buf)) != -1) {
                    total += n;
                    if (total > max) throw new UploadTooLargeException();
                    out.write(buf, 0, n);
                }
            }
            return new StoredTemp(temp, Files.size(temp));
        } catch (IOException | RuntimeException ex) {
            Files.deleteIfExists(temp);
            throw ex;
        }
    }
}
record StoredTemp(Path path, long sizeBytes) {}
```

Imports, exceptions, and path configuration depend on your project. Temporary keys are generated by `Files.createTempFile` inside a managed directory—**never use `getOriginalFilename()`**. The quarantine directory needs restricted filesystem permissions, quotas, no-exec mounts, and cleanup. Never flip state to `AVAILABLE` before the artifact is verified and durably stored. Databases and filesystems/object stores **share no distributed transaction by default**, requiring compensation/reconciliation on partial failures.

## 7. Upload Security: Filenames, MIME Types, and Business Permissions

| Risk | Control |
| --- | --- |
| IDOR/tenant | Verify permission to upload to the specific order, not just login |
| Path traversal/symlinks | Generate internal storage keys; never concatenate user filenames into paths |
| MIME spoofing | Never trust `getContentType()` or `.pdf` extension alone; check magic bytes and parse format |
| Malware/active content | Quarantine, scan, allowlist file types, sanitize where appropriate |
| Zip bombs/giant images | Cap compressed/unpacked bytes, entry counts, pixel dimensions, CPU, and time |
| Temp disk exhaustion | Gateway/container/service limits, quotas, concurrency caps, cleanup |
| Filename injection | Sanitize display names, strip CR/LF; build download headers via builders |
| Mass assignment | DTO field allowlists; never bind raw form data onto entities |
| Sensitive files | Encryption at rest, read ACLs, audit logs, TTL/retention, and policy-driven deletion |

Leading bytes matching `%PDF` **do not prove a PDF is safe or structurally valid**. For sensitive documents, antivirus scanning and resource consumption limits are mandatory operational controls. For multi-file requests, bound **part counts, per-file size, and total request size**; hundreds of tiny files can still exhaust file descriptors and CPU.

## 8. Multi-File and Resumable Uploads

Multiple parts sharing a name can be bound as a list:

```java
@PostMapping(path = "/batch-uploads",
             consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
ResponseEntity<?> uploadBatch(
    @RequestPart("files") List<MultipartFile> files
) {
    // Cap file count and total bytes; pick all-or-nothing vs. partial policy.
    return ResponseEntity.accepted().build();
}
```

Batch contracts must specify **all-or-nothing vs. per-item results** and how temp files are cleaned up on mid-batch failure.

`MultipartFile` provides no **cross-request resumability**. For multi-GB uploads, use an explicit protocol: upload session, chunk index/offset and hashes, commit step, session TTL, and duplicate chunk handling—or object-storage signed URLs / multipart uploads. Never stitch multiple requests manually without versioning, checksums, and overwrite rules.

## 9. Resource: Byte-Reading Abstraction for HTTP Responses

| Spring Resource Type | Source | When to Use |
| --- | --- | --- |
| `ByteArrayResource` | In-memory `byte[]` | Small pre-built payloads |
| `FileSystemResource` | File on disk | Immutable artifacts with known length |
| `PathResource` | `java.nio.file.Path` | Convenient with NIO |
| `ClassPathResource` | Bundled app resource | Static files/templates |
| `UrlResource` | URL | Trusted sources only; guard against SSRF and surprise redirects |
| `InputStreamResource` | Single-read stream | No default `contentLength()`/retry or range support |

**Preference:** for durably stored files with stable paths, use `FileSystemResource`/`PathResource`; avoid `getBytes()` and `ByteArrayResource` for large files. `InputStreamResource` is single-use—never call `contentLength()` casually as it may drain the stream. With object storage, use managed streams or issue short-lived signed download URLs when security allows.

## 10. ResponseEntity<Resource>: Safe Downloads

Once an attachment is `AVAILABLE`, a download GET can return:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="invoice.pdf"
Content-Length: 483621
ETag: "attachment-att-91-v1"
Cache-Control: private, no-cache
X-Content-Type-Options: nosniff

[483621 PDF bytes]
```

`Content-Type` reflects the server-verified byte format; `Content-Disposition` suggests download behavior and display name; `Content-Length` matches the response body size. `Resource` must point to an immutable/properly versioned artifact, never a path or filename taken from the request.

Java 17+/Spring MVC example where `DownloadService` enforces order/tenant authorization, `AVAILABLE` state, and retention:

```java
record DownloadObject(
    Resource resource, String safeName, String mediaType,
    long sizeBytes, String strongEtag
) {}

@RestController
@RequestMapping("/orders/{orderId}/attachments")
class AttachmentDownloadController {
    private final DownloadService service;
    AttachmentDownloadController(DownloadService service) {
        this.service = service;
    }

    @GetMapping("/{attachmentId}/content")
    ResponseEntity<Resource> download(
        @PathVariable String orderId,
        @PathVariable String attachmentId,
        Authentication caller,
        WebRequest request
    ) {
        DownloadObject d = service.requireAuthorizedAvailable(
            orderId, attachmentId, caller);
        CacheControl policy = CacheControl.noCache().cachePrivate();
        if (request.checkNotModified(d.strongEtag())) {
            return ResponseEntity.status(HttpStatus.NOT_MODIFIED)
                .eTag(d.strongEtag()).cacheControl(policy).build();
        }
        ContentDisposition name = ContentDisposition.attachment()
            .filename(d.safeName(), StandardCharsets.UTF_8).build();
        return ResponseEntity.ok()
            .contentType(MediaType.parseMediaType(d.mediaType()))
            .contentDisposition(name)
            .contentLength(d.sizeBytes())
            .eTag(d.strongEtag())
            .header("X-Content-Type-Options", "nosniff")
            .cacheControl(policy)
            .body(d.resource());
    }
}
```

This sketch assumes DI/imports/service implementations. Download filenames must be sanitized and length-bounded without paths or CR/LF; use `ContentDisposition` builders supporting Unicode. Avoid `inline` for HTML/SVG or executable formats without proper sandboxing. For sensitive files that must not reside in client caches, use `CacheControl.noStore()` instead of `private, no-cache`.

Spring MVC supports `Range` requests with `ResponseEntity<Resource>` on suitable resource types; **test against your exact `Resource`, Spring version, and proxies**, especially avoiding single-read `InputStreamResource`. Never put the full file's `Content-Length` on a `206` response carrying fewer bytes; never load entire files into RAM.

## 11. HEAD, ETag, Range, and Content Coding

`HEAD` returns headers matching GET (`Content-Type`/Length, `ETag` when present) with **no response body**; test alongside custom converters and filters. `If-None-Match` on GET can yield `304 Not Modified` without a body when the validator matches; **enforce authorization before evaluating validators**.

`Cache-Control: private, no-cache` lets private caches store and revalidate, whereas `no-store` prohibits storage. Never let CDNs share private files without proper permission isolation/cache keys.

Resuming a 1,000-byte file:

```http
GET /orders/ord-42/attachments/att-91/content HTTP/1.1
Range: bytes=500-
If-Range: "attachment-att-91-v1"

HTTP/1.1 206 Partial Content
Content-Range: bytes 500-999/1000
Content-Length: 500
Accept-Ranges: bytes
ETag: "attachment-att-91-v1"

[final 500 bytes]
```

Ranges use 0-based byte offsets, inclusive on both ends. `If-Range` with a strong ETag ensures bytes are only stitched from the same representation. If the validator changed, the server ignores `Range` and returns **full 200**, and the client must replace prior data rather than **appending**. Unsatisfiable ranges receive **416** with `Content-Range: bytes */1000`. `multipart/byteranges` is a multi-range response, distinct from `multipart/form-data` requests; each part carries its own `Content-Range`.

**Compression:** if a CDN applies dynamic gzip, byte offsets refer to the encoded representation and may not align with raw file bytes. For resumable large downloads, prefer immutable artifacts, `Accept-Encoding: identity`, and non-transforming proxy policies; if multiple content codings are supported, strong validators and `Vary: Accept-Encoding` must align per selected representation. A server-computed SHA-256 checksum published in the contract lets clients verify complete files; ETags are not guaranteed to be checksums.

## 12. API Errors and Problem Details

HTTP statuses must distinguish request errors, security rejections, and file states:

| Status | Situation |
| --- | --- |
| **201/202** | Attachment created / accepted for processing, not yet `AVAILABLE` |
| **200/206/304** | Full download / byte range / unchanged conditional GET |
| **400** | Missing part, invalid multipart boundary, or invalid JSON |
| **401/403/404** | Authentication, permissions, and missing/concealed resource |
| **409/410** | File not ready yet / retention expired per contract |
| **413** | File or total request exceeds size limits |
| **415** | Unsupported multipart/media type |
| **416** | Unsatisfiable range; include `Content-Range` when size is known |
| **422** | Metadata/bytes parsed yet failed policy validation |
| **5xx** | Storage/stream/server failure, not client input error |

Spring example handling size exceptions; use `HttpStatusCode.valueOf(413)` to avoid enum name coupling:

```java
@RestControllerAdvice
class AttachmentErrors {
    @ExceptionHandler(MaxUploadSizeExceededException.class)
    ResponseEntity<ProblemDetail> tooLarge(
        MaxUploadSizeExceededException ex
    ) {
        HttpStatusCode status = HttpStatusCode.valueOf(413);
        ProblemDetail p = ProblemDetail.forStatusAndDetail(
            status, "Upload size exceeds the allowed limit.");
        p.setType(URI.create(
            "https://api.example.test/problems/upload-too-large"));
        p.setProperty("code", "upload.too_large");
        return ResponseEntity.status(status)
            .contentType(MediaType.parseMediaType("application/problem+json"))
            .cacheControl(CacheControl.noStore()).body(p);
    }
}
```

Provide handlers/contracts for `MissingServletRequestPartException`, `MethodArgumentNotValidException`, `HttpMediaTypeNotSupportedException`, authorization, scan failures, and storage errors. `code` is a custom extension on RFC 9457 Problem Details; never expose stack traces, internal paths, bucket names, or sensitive file details. When gateways block oversized uploads before Spring, error bodies may differ from Advice—test from the client perspective.

## 13. OpenAPI 3.0.3 for Multipart Uploads and Binary Downloads

The schema must declare separate JSON parts and binary files instead of modeling files as Base64 JSON. Snippet for PDFs:

```yaml
openapi: 3.0.3
info: {title: Attachments API, version: 1.0.0}
paths:
  /orders/{orderId}/attachments:
    post:
      parameters:
        - in: path
          name: orderId
          required: true
          schema: {type: string}
      requestBody:
        required: true
        content:
          multipart/form-data:
            schema:
              type: object
              required: [metadata, file]
              properties:
                metadata: {$ref: '#/components/schemas/AttachmentMetadata'}
                file: {type: string, format: binary}
            encoding:
              metadata: {contentType: application/json}
              file: {contentType: application/pdf}
      responses:
        '201':
          description: Attachment created
          headers:
            Location: {schema: {type: string}}
        '413': {description: Request/file too large}
        '415': {description: Unsupported media type}
        '422': {description: Invalid content}
  /orders/{orderId}/attachments/{attachmentId}/content:
    get:
      parameters:
        - in: path
          name: orderId
          required: true
          schema: {type: string}
        - in: path
          name: attachmentId
          required: true
          schema: {type: string}
        - in: header
          name: Range
          required: false
          schema: {type: string}
      responses:
        '200':
          description: Full PDF
          headers:
            Content-Disposition: {schema: {type: string}}
            ETag: {schema: {type: string}}
          content:
            application/pdf:
              schema: {type: string, format: binary}
        '206':
          description: Byte range if supported
          headers:
            Content-Range: {schema: {type: string}}
          content:
            application/pdf:
              schema: {type: string, format: binary}
        '304': {description: Unchanged conditional GET}
        '416': {description: Unsatisfiable range}
components:
  schemas:
    AttachmentMetadata:
      type: object
      required: [category]
      properties:
        category: {type: string, enum: [INVOICE, OTHER]}
        description: {type: string, maxLength: 200}
```

`encoding.metadata.contentType` guides clients in setting the JSON part header, and `format: binary` represents wire bytes. Production contracts also specify security schemes, 400/401/403/404, pending scan states, size limits, retention, and checksums; if the server does not support Range, **do not declare 206**. For non-PDF images/files, declare actual media types rather than defaulting to PDF.

## 14. MockMvc: Proving Bytes, Headers, and Permissions

Upload tests must prove the file was **durably persisted**, not just that 201 returned. `MockMultipartFile` simulates both JSON metadata and file parts:

```java
@Test
void multipartUploadStoresExpectedBytes() throws Exception {
    byte[] pdfBytes = validPdfFixture();
    MockMultipartFile metadata = new MockMultipartFile(
        "metadata", "", "application/json",
        "{\"category\":\"INVOICE\"}".getBytes(StandardCharsets.UTF_8));
    MockMultipartFile file = new MockMultipartFile(
        "file", "invoice.pdf", "application/pdf", pdfBytes);

    mockMvc.perform(multipart("/orders/ord-42/attachments")
            .file(metadata).file(file)
            .with(user("owner")).with(csrf()))
        .andExpect(status().isCreated())
        .andExpect(header().exists("Location"));

    assertStoredAttachmentBytesEqual(pdfBytes);
}
```

Download GET checks headers and compares byte arrays directly without decoding binary bytes as strings:

```java
@Test
void returnsAuthorizedFileBytes() throws Exception {
    byte[] expected = seedPdfFor("owner");
    byte[] actual = mockMvc.perform(get(
            "/orders/ord-42/attachments/att-91/content")
            .with(user("owner")))
        .andExpect(status().isOk())
        .andExpect(content().contentType("application/pdf"))
        .andExpect(header().exists("Content-Disposition"))
        .andExpect(header().string(
            "X-Content-Type-Options", "nosniff"))
        .andReturn().getResponse().getContentAsByteArray();
    assertArrayEquals(expected, actual);
}
```

Tests require valid PDF fixtures and consistent ID/tenant setup; helper methods are not built-in library functions. With `StreamingResponseBody`, perform `asyncDispatch` before reading bytes. When Spring Security with sessions is active, upload POSTs require `csrf()`.

| Negative / Integration Case | Expectation |
| --- | --- |
| Missing part, bad boundary, invalid JSON part | 400/415 per contract |
| Empty file, spoofed MIME, invalid metadata | 422 or matching error |
| Exceeds max-file/max-request, too many parts | 413/limit error, temp cleanup |
| Filename with path, CR/LF, long Unicode | No arbitrary path writes; safe download header |
| Different tenant uploads/downloads | 403/404; zero byte leakage |
| GET/HEAD, ETag/`If-None-Match` | 200/304, bodyless HEAD |
| `Range`/`If-Range`, version changed | 206/416/200, exact `Content-Range` and bytes |
| Scanner pending or file expired | Not `AVAILABLE`; 409/410 per contract |
| Timeout and retry upload with same key | No duplicate attachments created |
| Storage error mid-commit | Broken file unpublished, cleaned up |

With `ResponseEntity<Resource>`, test Range behavior on your **actual Spring version and `Resource` type** and through proxies if present; assert exact byte offsets, not just 206. Test expired/out-of-scope signed URLs when using object storage.

## 15. Performance and Operational Observability

For large files, **never call `getBytes()` and hold entire files in RAM**; stream/buffer payloads, cap concurrent uploads/downloads, and set connection timeouts, I/O timeouts, and temp disk quotas. When serving from object storage, consider short-lived signed URLs to avoid routing all bandwidth through application pods, provided access control and scopes remain strict.

Track `upload_size_bytes`, `upload_duration`, 413/415/422 rates, malware scan duration, `download_bytes`, 206/416 rates, timeouts, temp disk usage, and orphaned artifacts. Record trace/job/attachment IDs in access-restricted logs; **never** put filenames, per-user tenant IDs, ETags, or download tokens into high-cardinality metric labels. Audit logs must record uploader, resource, and timestamp while honoring data-protection rules.

A successfully uploaded file may remain **unpublished** until scanning completes; SLOs should measure request receipt to `AVAILABLE` and successful artifact download rates, not merely HTTP 201/202 counts.

## 16. Practice Exercise and Self-Check

**Prompt:** Invoice API for `ord-42`. Only order owners/authorized staff may upload/download PDFs up to 10 MiB; JSON metadata requires `category`; malware scan required before `AVAILABLE`; 30-day retention.

**Tasks:**

1. Write a multipart POST with `metadata` (`application/json`) and `file` (`application/pdf`), with browser clients omitting manual boundaries.
2. Use Spring `@RequestPart` + `MultipartFile`, configure max-file/max-request, and classify 400/413/415/422.
3. Store files under server-generated keys, enforcing order/tenant permissions, file type checks, scanning, checksums, and `PENDING_SCAN/AVAILABLE/FAILED` states.
4. Return `201 + Location` and serve GET via `ResponseEntity<Resource>` with `Content-Type`/`Disposition`/`Length`, caching, and ETag.
5. Write OpenAPI, MockMvc upload/download byte checks, and negative tests: traversal, spoofed MIME, oversized file, cross-tenant, pending scan, and duplicate retry.
6. If supporting resume, test `Range`/`If-Range`, 200/206/416, and stitching bytes from the same representation.

**Self-check:**

1. How do `@RequestParam` and `@RequestPart` differ for JSON parts?
2. Why are `getOriginalFilename()` and `getContentType()` untrustworthy?
3. Why must `MultipartFile` not be passed to `@Async` after the request ends?
4. How do `getBytes()` and `getInputStream()` affect RAM?
5. When should `FileSystemResource` be preferred over `InputStreamResource`?
6. How does `Content-Disposition` differ from `Content-Type`?
7. On a `206` response, what does `Content-Length` describe? When `If-Range` is stale, what must the client do with the 200 body?
8. How does securing private file downloads differ from CORS?
9. Which test proves an unscanned file cannot be downloaded?
10. Why does a DB transaction not automatically protect object storage writes?

**Key takeaway:** `MultipartFile` receives **uploaded file parts in multipart requests**; `Resource` serves **stored artifacts**. Enforce size limits, content verification, durable storage, authorization, accurate headers, streaming, and byte-level tests.
