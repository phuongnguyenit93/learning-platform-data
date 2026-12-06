# Choosing Binary Data, multipart/form-data, or a File Resource

## 1. The problem: a file can be request content or an independent resource

REST APIs do not necessarily transfer everything in JSON. Users may upload a profile picture, attach a PDF invoice, submit a video, download a document, or submit a form containing both a description and a file. For these cases, you need to choose the **HTTP representation format** and the **resource lifecycle** before picking a Java library.

Three primary choices:

1. **Direct binary body:** the request or response body contains the bytes of a single file, with an appropriate Content-Type.
2. **multipart/form-data:** a single request contains multiple independent parts, such as JSON metadata and one or more files.
3. **Dedicated file resource:** the file has an ID, URI, metadata, state, access permissions, and lifecycle; the data can be transferred using binary or multipart during a create/update operation.

**Key point:** The third option is a **resource model**, not a body format competing with the first two choices. An API can certainly use POST multipart to create the resource /api/files/{id}, and then GET /api/files/{id}/content to download the bytes. You must distinguish **how data is transferred** from **how files are managed**.

In the **INTEGRATION_API_REST** module, this decision connects directly to URIs, GET/POST/PUT methods, status codes 201/202/206/413/415, OpenAPI contracts, authentication/authorization, caching, idempotency, and Java/Spring testing.

## 2. Quick decision matrix

| Need | Reasonable starting design | Why |
|---|---|---|
| Replace avatar content at a fixed URI | **PUT image/jpeg or image/png body** | A single binary representation, URI is already known |
| Create a file with title, category, and content in one small/medium request | **POST multipart/form-data** | Metadata and bytes are transferred together in a single request |
| Manage attachments with authorization, scan state, history, or deletion | **/api/files/{id} resource** | Has identity, lifecycle, metadata, and a content endpoint |
| Download a PDF or image from a resource | **GET with actual media type** | Response is bytes, no JSON/base64 needed |
| Large files, slow connections, resumable upload, or object storage | **Upload session/direct upload + file resource** | Proxy limits, per-part retry, reduced application load |
| Submit a list of multiple documents with per-document details | **Multipart or multiple separate resources** | Must clearly define atomic/partial success |
| Client sends metadata only; file is already in object storage | **POST JSON metadata/internal link** | No need to re-transmit bytes if permissions and integrity are verified |

Ask yourself: **one file or multiple files? Is the metadata complex? Who owns the resource? Maximum size? Does it need scanning, re-downloading, retry, versioning, or share links?** If a document has an independent lifespan, give it a resource ID rather than just holding a file field inside another request.

## 3. Sending a direct binary body

### 3.1. Content-Type indicates the byte type

Example of replacing an avatar:

~~~http
PUT /api/users/me/avatar/content HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: image/png
If-Match: "avatar-v3"
Content-Length: 123456

<123456 bytes PNG>
~~~

If the URI represents the user's own image content and PUT is defined as **full replacement**, re-sending the same bytes normally does not duplicate the resource. To prevent lost updates, use **If-Match** with a strong ETag and atomic version checking; a mismatch returns **412 Precondition Failed**.

Response on a successful replacement:

~~~http
HTTP/1.1 204 No Content
ETag: "avatar-v4"
Cache-Control: no-store
~~~

This is an **illustrative API convention**, not a rule that PUT must always return 204. If the URI does not yet have a resource and PUT creates a new one successfully, **201 Created** is usually appropriate. For a replacing PUT, ensure the new ETag version corresponds to the stored representation; do not emit an invalid validator when bytes are transformed or re-encoded.

If the exact content type cannot be identified, **application/octet-stream** can be used for generic bytes. However, when you know the file is PNG, PDF, or JPEG, the actual media type (image/png, application/pdf, image/jpeg) is more useful. **A .png filename or a client-declared Content-Type does not prove the bytes are actually a PNG.**

### 3.2. Pros and cons

**Pros:** low protocol overhead, suitable for streaming, endpoint easily described with a single media type, downloadable via standard HTTP. **Limitations:** hard to send complex structured metadata alongside the body; usually requires a separate metadata endpoint, predefined query/headers, or a prior resource creation step.

Do not cram all business metadata into custom headers—such as dozens of address fields, approval states, or tags; when data is complex, POST multipart or creating metadata via JSON first is much easier to maintain.

### 3.3. Do not encode files as base64 in JSON by default

~~~json
{"fileName":"scan.pdf","contentBase64":"JVBERi0xLjQK..."}
~~~

This approach is sometimes necessary when a system only supports JSON, but base64 typically increases representation size by about **33% before JSON overhead**, while also potentially increasing in-memory data copies. For practical uploads, prefer binary/multipart and streaming. Do not claim JSON base64 is strictly forbidden: it is a trade-off for small files and constrained contracts.

## 4. multipart/form-data: a single request with multiple parts

### 4.1. Example of a file and JSON metadata

~~~http
POST /api/files HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: multipart/form-data; boundary=example-boundary

--example-boundary
Content-Disposition: form-data; name="metadata"
Content-Type: application/json

{"title":"November receipt","category":"invoice"}
--example-boundary
Content-Disposition: form-data; name="file"; filename="receipt.pdf"
Content-Type: application/pdf

<PDF bytes>
--example-boundary--
~~~

Each part has a **Content-Disposition** with its own name; a file part may include filename and Content-Type. **The boundary is a mandatory part of multipart framing**; when using browser FormData/curl/HTTP client libraries, let the library generate the boundary and corresponding header automatically instead of typing a Content-Type missing the boundary.

Response if the API has stored, performed necessary verification, and completed resource creation:

~~~http
HTTP/1.1 201 Created
Location: /api/files/f-742
Content-Type: application/json
Cache-Control: no-store

{
  "id": "f-742",
  "title": "November receipt",
  "mediaType": "application/pdf",
  "size": 248310,
  "state": "READY",
  "contentUrl": "/api/files/f-742/content"
}
~~~

If the file has only been accepted for malware scanning or post-processing, do not falsely return **READY**. The API can return **202 Accepted** with a status URI, or create the metadata resource with **201** in state PENDING_SCAN; it must clearly explain the conditions for downloading the content.

### 4.2. Sending with curl

~~~bash
curl -i -X POST 'https://api.example.test/api/files' \
  -H 'Authorization: Bearer <test-token>' \
  -F 'metadata={"title":"Receipt","category":"invoice"};type=application/json' \
  -F 'file=@./receipt.pdf;type=application/pdf'
~~~

For multiple files, you can use parts with the same name (e.g., files) if the API permits. **Part order, part count limits, total size, matching metadata to the corresponding file, and atomicity** must be specified in the contract; do not assume every multi-file upload is all-or-nothing.

### 4.3. When not to use multipart

Multipart is unnecessary if the body is just a single file and the URI already exists (a raw PUT is usually simpler). Likewise, do not treat multipart as the default solution for very large videos that require chunk-based resuming; you may need a dedicated **upload session** or direct upload to object storage.

## 5. Designing the file resource and lifecycle

A file typically has two distinct representations:

~~~http
GET /api/files/f-742 HTTP/1.1
Accept: application/json
~~~

~~~json
{
  "id": "f-742",
  "fileName": "receipt.pdf",
  "mediaType": "application/pdf",
  "size": 248310,
  "state": "READY",
  "sha256": "..."
}
~~~

And bytes:

~~~http
GET /api/files/f-742/content HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 248310
Content-Disposition: attachment; filename="receipt.pdf"
X-Content-Type-Options: nosniff
Cache-Control: no-store

<PDF bytes>
~~~

Separating **JSON metadata** from **content bytes** clarifies the schema, cache policy, and lifecycle. The ID should be server-issued; never use the filename as a trusted storage path. Different URIs may be used; the two URIs above are an example design.

### 5.1. Resource state machine

~~~mermaid
stateDiagram-v2
    [*] --> INITIATED
    INITIATED --> UPLOADING
    UPLOADING --> PENDING_SCAN: All bytes received and verified
    PENDING_SCAN --> READY: Scan/policy passed
    PENDING_SCAN --> REJECTED: Scan/policy failed
    UPLOADING --> FAILED: Transfer incomplete
    READY --> DELETED: Authorized principal deletes
    REJECTED --> DELETED
    FAILED --> DELETED
~~~

These states **are the application model**, not HTTP statuses. For example, a resource in PENDING_SCAN may allow reading metadata via GET 200, while GET content is not yet permitted; the API needs to define returning 409/423 or a code appropriate to the state and permissions, without accidentally exposing unscanned bytes.

### 5.2. Suggested action contract

| Endpoint | Meaning | Typical response |
|---|---|---|
| POST /api/files | Create file via multipart | 201 + Location when complete; 202 if accepted for async processing |
| GET /api/files/{id} | View metadata/status | 200 JSON |
| GET /api/files/{id}/content | Download bytes when READY and authorized | 200 or 206 if Range is supported |
| HEAD /api/files/{id}/content | Inspect headers without body | 200 with corresponding metadata |
| PUT /api/files/{id}/content | Replace all bytes per contract | 204 or 200; 412 if If-Match fails |
| DELETE /api/files/{id} | Discontinue serving/delete per policy | 204, 202, or contract-defined status code |

**Deleting a resource via the API does not automatically guarantee immediate removal from backups or object-store versions.** A separate retention and data-deletion policy is required. The /content link must still enforce authorization checks at download time, even if the caller previously read the metadata.

## 6. Headers, HTTP statuses, and caching to understand

| Component | Meaning | Notes |
|---|---|---|
| **Content-Type** | Media type of bytes or multipart | Do not trust client-declared MIME as sufficient |
| **Content-Length** | Number of bytes in the HTTP message when known | May be absent with chunked transfer; do not omit size limits |
| **Content-Disposition** | inline or attachment and download filename | Safely escape the name; never use directly as a server path |
| **ETag** | Validator of the selected representation | Must change accurately whenever content changes |
| **If-None-Match** | Revalidate GET/HEAD | Match can return 304 without body |
| **If-Match** | Replacement precondition to prevent overwriting | Mismatch: 412, requires atomic check |
| **Range** | Request a byte slice when server supports it | Can return 206; not a resumable upload mechanism |
| **Cache-Control** | Storage/revalidation policy | Private files typically use private/no-store depending on classification |
| **Location** | URI of the related resource/operation | Sent when creating a resource or tracking status |

Error codes to document: **400** malformed data/multipart; **401/403/404** authentication, permissions, and concealment; **409** state conflict; **412** If-Match precondition failed; **413 Content Too Large** when exceeding limits; **415 Unsupported Media Type** when content type is not accepted; **422 Unprocessable Content** when structure is valid but content fails business rules. **500/503** are for server/storage errors—do not turn them into 400 to blame the client.

### 6.1. Range download does not mean chunked upload

A client may send:

~~~http
GET /api/files/f-742/content HTTP/1.1
Range: bytes=0-1023
~~~

If the server supports byte ranges and the file is long enough, it responds:

~~~http
HTTP/1.1 206 Partial Content
Accept-Ranges: bytes
Content-Range: bytes 0-1023/248310
Content-Length: 1024
Content-Type: application/pdf

<first 1024 bytes>
~~~

If the range is unsatisfiable, the server may return **416 Range Not Satisfiable** with a Content-Range of **bytes */248310**. Do not claim Range support just because an endpoint returns a Resource; test against the actual storage/gateway. Resumable upload is **a different protocol**, requiring an upload session, offset/part IDs, chunk verification, and conditional completion.

## 7. Security: content, filename, permissions, and resource consumption

File upload is an **attack surface**, not just a stream-reading operation. Thorough checks require multiple layers:

1. **Authentication/authorization:** is the caller authorized to create a file in the parent tenant/folder/record? GET/download/delete must also verify ACLs. An ID is not a credential.
2. **Limits:** enforce request body, per-file, total parts, file count, transfer duration, concurrent uploads, and storage quota. Do not rely solely on client-declared Content-Length.
3. **Media type and true content:** allowlist permitted types; inspect signatures/magic bytes or dedicated parsers where appropriate. Client-declared MIME and file extensions are merely hints.
4. **Untrusted filenames:** filename in Content-Disposition may contain path segments, control characters, unusual Unicode, or header-injection characters. Generate a **server-side random storage key**, normalize the display name, and escape it on response.
5. **Malware and dangerous files:** scan/check policy before publishing READY; use quarantine; check for archive bombs, zip-slip, and decompression ratios when extracting.
6. **Browser-executable content:** do not casually serve user-uploaded HTML/SVG or scripts on the same origin as the application; consider Content-Disposition: attachment, nosniff, separate origin, and context-appropriate CSP.
7. **Data protection:** encrypt in transit and at rest per policy; do not log bodies/tokens; define retention, cache authorization, and deletion/reconciliation.

**No single check guarantees a file is safe.** For example, a file declared as image/png that actually contains unwanted content can still bypass extension checks; both content and serving behavior must be verified.

### 7.1. Filename is not a path

Do not do this:

~~~java
// Unsafe: client-sent filename determines storage path.
Path destination = uploadRoot.resolve(file.getOriginalFilename());
Files.copy(file.getInputStream(), destination);
~~~

Instead, store bytes under a server-generated **opaque object key** and keep the client filename only as validated display metadata. When downloading, build Content-Disposition using your framework's header builder; never concatenate raw filenames into headers. If the app allows downloading files stored on a filesystem, validate the canonical path and ensure IDs/filenames cannot escape the storage root.

### 7.2. Do not expose files via guessable URLs

GET /api/files/{id}/content must verify **owner/tenant/ACL at request time**, even if the caller previously uploaded the file. If files are stored in object storage and accessed via signed URLs:

- A signed URL is a **bearer capability** while valid; anyone possessing the URL can use it according to its granted permissions.
- Issue URLs with **short expiration, restricted HTTP method, object key, permission scope, and content type/size when supported by the provider**.
- Never put signed URLs into logs, analytics, error details, or public documentation.
- Check permissions **before issuing the URL**, and consider revocation/quarantine if file state changes; unexpired URLs are not automatically invalidated across all storage providers.
- Configure CORS on storage when browsers upload directly, but **CORS does not replace authentication/authorization**.

### 7.3. Data integrity

Clients may send a SHA-256 checksum in a metadata field/header **defined by the contract**. The server computes the checksum from the actually received bytes and compares; for multipart/chunked uploads, specify whether the checksum applies to the **entire file or each part**. Never trust a client-provided hash as proof of file safety; checksums detect transmission/storage corruption, not replace antivirus or ACLs. When uploading via signed URL, the server must confirm the actual object has the expected size, content type, and checksum before transitioning to READY.

## 8. Large files: streaming, sessions, and timeouts

### 8.1. Memory limits and reverse proxies

A common anti-pattern is reading the entire file into a byte[] before writing:

~~~java
byte[] all = multipartFile.getBytes(); // can consume huge RAM
storage.save(all);
~~~

For large files, process with bounded **InputStream/streaming** without holding the entire content in the heap. However, MultipartFile may be temporarily spooled to disk or memory by the container depending on configuration; streaming from MultipartFile **does not mean the entire HTTP→container pipeline is completely unbuffered**. Check spool thresholds, multipart parser, reverse proxy buffering, JVM memory, temp disk, connection timeouts, and object storage client settings.

Example Spring Boot application configuration (thresholds are illustrative only):

~~~yaml
spring:
  servlet:
    multipart:
      max-file-size: 20MB
      max-request-size: 22MB
~~~

This is not an absolute system-wide limit: proxies, web servers, gateways, and storage may enforce different thresholds. When handling raw binary streams, you still must **count bytes while reading the stream** and abort when exceeding the limit, even when Content-Length is absent.

### 8.2. Session-based direct upload

For multi-GB files, a common pattern is:

1. Client POSTs **/api/uploads** with size, media type, and checksum; API checks permissions/quota and issues a session and upload instructions.
2. Client uploads each part to storage using scoped permissions, retaining part receipts for retries.
3. Client POSTs **/api/uploads/{id}/complete**; API verifies the object, size, and checksum, submits it for scanning, and returns **PENDING_SCAN**.
4. Once checks pass, the resource transitions to **READY**; client GETs metadata to learn when content can be downloaded.

Clients must not treat upload completion as meaning the resource is READY: the server must **verify the object and permissions** in the complete step. You need cleanup for abandoned uploads, session count limits, expiration, quotas, and idempotent complete retry handling.

**Do not confuse resume download with resume upload.** HTTP Range applies to fetching part of a representation; chunked upload requires conventions for offset/part number, checksum, commit/complete, and duplicate handling. You may choose an agreed resumable protocol with the client or a custom API; do not assume multipart/form-data provides resumability.

### 8.3. Streaming still needs a failure plan

If an upload is interrupted mid-way, delete/quarantine the temporary object and never publish a READY file; if a 201 response is lost **after the server created the file**, retrying POST could create two files. For resource creation with side effects, require an **Idempotency-Key** or unique client upload ID with clear scope/TTL/fingerprint. Replacing a fixed URI via PUT is typically easier to retry, though version conditions and mid-write failures must still be handled.

Once a download has started, the server cannot change the HTTP status after sending headers if the stream fails mid-way. Clients should verify byte count/checksum when important, and retry/use Range if supported by the server. Metrics should record **actual bytes transferred** and streaming errors, not just requests that initially returned 200.

## 9. Java/Spring: two upload paths and one download path

The examples below use modern Spring MVC/Boot. Service interfaces are clearly defined but **require implementations** for persistence, object storage, antivirus, quotas, and policies; this is not a complete deployable application.

### 9.1. POST multipart: JSON metadata + file

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import java.net.URI;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

record FileMetadata(
        @NotBlank String title,
        @NotBlank String category) {}

record CreatedFile(String id, String state) {}

interface FileUploadService {
    // Must check ACL/quota, content type, actual size,
    // metadata, and scan/policy before committing READY state.
    CreatedFile create(
            Authentication caller,
            FileMetadata metadata,
            MultipartFile content);
}

@RestController
@RequestMapping("/api/files")
class FileUploadController {
    private final FileUploadService uploads;

    FileUploadController(FileUploadService uploads) {
        this.uploads = uploads;
    }

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    ResponseEntity<CreatedFile> create(
            @Valid @RequestPart("metadata") FileMetadata metadata,
            @RequestPart("file") MultipartFile file,
            Authentication caller) {

        CreatedFile created = uploads.create(caller, metadata, file);
        // Example only returns 201 once resource is created and response
        // reflects actual state (READY or PENDING_SCAN).
        return ResponseEntity.created(
                URI.create("/api/files/" + created.id()))
                .body(created);
    }
}
~~~

**Technical note:** the metadata part must have Content-Type: application/json for the converter to deserialize JSON; the file part is received via MultipartFile. **@Valid** applies constraints to the metadata DTO. Non-empty file checks, media type, actual byte count, scanning, permissions, and quota must be validated separately—DTO annotations do not handle those.

If the service only queues a request and **has not created the resource yet**, you can choose 202 with an operation URI. If the resource has already been created in PENDING_SCAN state, 201 with that state is also valid when clearly documented; clients must not interpret 201 as meaning bytes are safe to download.

### 9.2. Direct PUT bytes

~~~java
// Fragment inside a controller with injected FileContentWriter writer;
// using corresponding Spring MVC and jakarta.servlet imports.
@PutMapping(path = "/api/files/{id}/content",
        consumes = {"application/octet-stream", "image/png", "image/jpeg"})
ResponseEntity<Void> replace(
        @PathVariable String id,
        @RequestHeader(HttpHeaders.CONTENT_TYPE) String mediaType,
        @RequestHeader(name = HttpHeaders.IF_MATCH, required = false)
        String ifMatch,
        HttpServletRequest request, Authentication caller)
        throws IOException {
    writer.replace(id, caller, request.getInputStream(), mediaType,
            ifMatch, request.getContentLengthLong());
    return ResponseEntity.noContent().build();
}
~~~

FileContentWriter is an application service that must verify permissions/tenant, content type, size, and strong ETag **atomically with the replacement**, writing to staging and then committing. Missing If-Match when required may return 428; mismatch returns 412. **Content-Length can be -1**, so bytes must be counted while reading; never expose a partially written file.

### 9.3. GET bytes via Resource

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.core.io.Resource;
import org.springframework.http.CacheControl;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

record DownloadFile(
        Resource resource,
        String mediaType,
        String displayFileName,
        long byteLength) {}

interface AuthorizedFileReader {
    // Must check READY resource and current ACL/tenant.
    DownloadFile open(String fileId, Authentication caller);
}

@RestController
class FileContentReadController {
    private final AuthorizedFileReader reader;

    FileContentReadController(AuthorizedFileReader reader) {
        this.reader = reader;
    }

    @GetMapping("/api/files/{id}/content")
    ResponseEntity<Resource> download(
            @PathVariable String id, Authentication caller) {

        DownloadFile file = reader.open(id, caller);
        String disposition = ContentDisposition.attachment()
                .filename(file.displayFileName(), StandardCharsets.UTF_8)
                .build().toString();

        return ResponseEntity.ok()
                .contentType(MediaType.parseMediaType(file.mediaType()))
                .contentLength(file.byteLength())
                .header(HttpHeaders.CONTENT_DISPOSITION, disposition)
                .header("X-Content-Type-Options", "nosniff")
                .cacheControl(CacheControl.noStore())
                .body(file.resource());
    }
}
~~~

The application must ensure the Resource fits Spring's streaming mechanism; a **single-read InputStreamResource** cannot seek arbitrarily and may have limitations with contentLength/range handling. The example **does not automatically support Range/206**, ETag, or signed downloads: those features require storage adapters and dedicated tests. MediaType must come from **verified metadata**, never forwarding arbitrary client values; the display filename must also be normalized.

## 10. Documenting the contract in OpenAPI

Abbreviated OpenAPI 3.0.3 example; binary schemas use type: string, format: binary per this version's convention:

~~~yaml
openapi: 3.0.3
info:
  title: Files API
  version: 1.0.0
paths:
  /api/files:
    post:
      summary: Create a file with JSON metadata
      requestBody:
        required: true
        content:
          multipart/form-data:
            schema:
              type: object
              required: [metadata, file]
              properties:
                metadata:
                  $ref: '#/components/schemas/FileMetadata'
                file:
                  type: string
                  format: binary
            encoding:
              metadata:
                contentType: application/json
      responses:
        '201':
          description: File resource created; check state before download
          headers:
            Location:
              schema:
                type: string
        '413':
          description: Content Too Large
        '415':
          description: Unsupported Media Type
  /api/files/{id}/content:
    get:
      summary: Download authorized file bytes
      parameters:
        - in: path
          name: id
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Full file representation
          content:
            application/octet-stream:
              schema:
                type: string
                format: binary
        '404':
          description: Not found or deliberately hidden
components:
  schemas:
    FileMetadata:
      type: object
      required: [title, category]
      properties:
        title:
          type: string
        category:
          type: string
~~~

In a real API, add raw binary PUT (requestBody application/octet-stream with schema format: binary; If-Match; response 204/412), securitySchemes, size limits, 401/403/202/409/422, metadata schema, Range/206 if supported, and idempotency. **OpenAPI describes the contract; it does not block malicious files or enforce ACLs on its own.**

## 11. Testing by failure scenario

| Scenario | Verification |
|---|---|
| Valid JSON metadata and file multipart | 201, Location, accurate mediaType/size, resource ID present |
| Invalid metadata or missing file part | 400/422 per contract, no READY resource created |
| MIME declared as PNG but content is not an image | Rejected/quarantined per policy, not served as trusted image |
| File larger than limit; stream without Content-Length | 413 and temp object cleanup; no RAM exhaustion |
| Client disconnects mid-upload | Incomplete file not published; cleaned up or resumable via session |
| Tenant B user guesses Tenant A file ID | 403/404 per policy; cannot download bytes |
| File in PENDING_SCAN or REJECTED | Content download blocked per policy |
| PUT with stale If-Match after update | 412; newer version not overwritten |
| GET content with valid/invalid Range | 206/416 **only if the API advertises support** |
| Download file whose filename contains `/`, CRLF, Unicode | No path traversal or header injection |
| Retry POST after losing 201 response | No duplicate file created if contract supports idempotency |
| Signed link expired or used with wrong object/method | Storage rejects; ACL cannot be bypassed |

Example MockMvc multipart controller test (assuming mock service and appropriate test security are configured):

~~~java
MockMultipartFile metadata = new MockMultipartFile(
    "metadata", "", "application/json",
    "{\"title\":\"Receipt\",\"category\":\"invoice\"}"
        .getBytes(StandardCharsets.UTF_8));
MockMultipartFile file = new MockMultipartFile(
    "file", "receipt.pdf", "application/pdf", validPdfFixtureBytes());

mockMvc.perform(multipart("/api/files")
        .file(metadata)
        .file(file))
    .andExpect(status().isCreated())
    .andExpect(jsonPath("$.state").value("READY"));
~~~

The snippet above is a **test fragment**: it requires importing MockMultipartFile, multipart, status/jsonPath, creating a valid PDF fixture, and configuring authentication. If the real service scans asynchronously, the expected state may be PENDING_SCAN rather than READY. **Do not test status alone:** verify permissions, bytes/hash, storage write count, cleanup after failure, memory peak, and gateway limits with integration tests.

## 12. Exercises and suggested answers

**Exercise 1.** An app replaces a profile avatar with no new metadata. What should you choose? **Hint:** PUT raw bytes directly to a known URI, media type image/png or image/jpeg, If-Match if concurrent update protection is needed; GET content returns bytes.

**Exercise 2.** A form submits a PDF invoice along with title and category. What should you choose? **Hint:** POST multipart/form-data, one metadata part with application/json and one file part with application/pdf; create a resource ID and Location.

**Exercise 3.** A 5 GB video file must resume uploading after a network drop. Is single-request multipart enough? **Hint:** It does not provide resumability automatically; choose an upload session/object storage multipart with part IDs, checksums, complete, and scan state before READY.

**Exercise 4.** A private PDF is downloaded via a guessable URL. Is using an unguessable UUID enough? **Hint:** No; enforce tenant/ACL checks on GET, constrain signed links, set cache policies, safe MIME/headers, and audit logging.

## 13. Checklist and conclusion

- [ ] Clearly separated **byte transfer format** from **file resource identity/lifecycle**?
- [ ] Chose raw body, multipart, or upload session based on metadata, size, and retry requirements?
- [ ] Contract publishes method, Content-Type, response status, Location, errors, and size limits?
- [ ] Implemented auth/ACL, quotas, MIME inspection, filename normalization, quarantine/scan, and integrity checks?
- [ ] Avoided holding entire large files in heap; checked proxy, parser, temp disk, and object storage?
- [ ] Files with incomplete bytes or pending scans are never published as READY?
- [ ] Downloads use proper Content-Disposition/nosniff/cache policies; Range is only advertised when truly supported?
- [ ] PUT/POST retries have versioning/idempotency and cleanup for failure windows?
- [ ] OpenAPI and tests cover happy paths, interrupted uploads, exceeded limits, and cross-tenant access?

**Conclusion:** Choose a **binary body** when transferring a single simple byte representation; choose **multipart/form-data** when sending multiple parts in one request; choose a **file resource with its own URI/ID** when the file needs permissions, metadata, status, re-downloading, or lifecycle management. For large files, add streaming or upload sessions as needed, along with security controls, resilience, and testing close to real infrastructure.
