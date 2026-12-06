# Chunked Uploads, Resumable Transfers, and Supplementary Protocol Choices

> **Module:** `INTEGRATION_API_REST` — **Files and Large Payloads** chapter. This lesson covers designing REST APIs for large file transfers built on resources, URIs, HTTP methods, and status codes with clear data contracts. Focus: **chunked uploads, resuming after interruption, integrity verification, atomic completion, security**, and choosing between a custom protocol, **tus**, or object storage multipart. Examples use Java/Spring.

## 1. The problem: uploading 4 GiB over an unstable network

A user uploads a 4 GiB video. If `POST multipart/form-data` drops at 97%, the client may have to restart from zero; long-lived connections also strain gateways and temporary storage. **Resumable upload** requires a contract to identify received parts/offsets, prevent duplicate bytes on retry, enforce upload permissions, define publication timing, and clean up sessions.

**Learning outcomes:** design upload sessions and integrity checks; choose protocols, implement Java/Spring streaming, enforce security, and test retries, races, and expiration.

### 1.1. Do not confuse different operations

| Capability | Purpose | Common mechanism |
|---|---|---|
| **Streaming upload** | Avoid holding the full file in server RAM | Stream request body with backpressure |
| **Chunked/resumable upload** | Send parts, discover received progress, resume from stop point | Upload session, offset, or part manifest |
| **Parallel multipart upload** | Upload multiple segments concurrently | Part number + byte range + manifest |
| **HTTP chunked transfer coding** | Frame HTTP/1.1 body when length is unknown upfront | `Transfer-Encoding: chunked`; does **not** create resumable upload |
| **Range download** | Resume missing tail of an existing resource | `Range`, `206 Partial Content`, `Content-Range` |

"Chunked upload" is **not synonymous** with HTTP/1.1 chunked transfer encoding. Splitting a body into transport-layer frames/chunks does not tell the client up to **which byte the server durably persisted**.

## 2. Choosing a model: sequential offset or independent parts?

### 2.1. Sequential offset

The server maintains a single contiguous received length `offset`. The client sends bytes starting at the **exact current offset** and advances the offset after durable writes.

~~~text
12 MiB file, offset = 8 MiB:
[0..4 MiB)[4..8 MiB)[8..12 MiB)
 [received][received][unreceived]
~~~

**Pros:** simple byte concatenation and resume logic, well-suited for sequential streams. **Cons:** one session cannot upload out-of-order or parallel parts without extensions/custom contracts. The **tus** protocol uses this core offset model.

### 2.2. Numbered parts

The client fixes `partSize` (e.g., 8 MiB) and produces parts:

~~~text
part 1 = bytes [0, 8 MiB)
part 2 = bytes [8, 16 MiB)
part 3 = bytes [16, 24 MiB)
...
~~~

The server stores each part in temporary space keyed by `uploadId` and `partNumber`. Clients can upload up to a permitted number of parts in parallel, query the manifest for missing parts, and resend only those parts.

**Pros:** efficient recovery, parallel uploads, natural fit for object storage multipart APIs. **Cons:** requires maintaining a manifest, verifying duplicates/gaps, bounding concurrency, handling commits, and cleaning orphan parts.

### 2.3. When to choose which?

**tus** fits mobile/web sequential resuming with compatible clients/servers; **multipart** fits parallel uploads; **direct-to-storage** reduces API bandwidth. Small files without resume needs can use `POST multipart/form-data`. Resumable downloads use HTTP Range. Thresholds for part size, timeouts, and concurrency must be measured and documented.

## 3. Designing a REST contract for application multipart uploads

Take an example: max file 10 GiB; standard part **8 MiB**, final part may be smaller; max 4 parallel parts; 24-hour session lifetime. This is a **custom application contract**, not a standardized HTTP resumable upload protocol.

Each upload is a resource with identity and lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> OPEN: POST /uploads
    OPEN --> OPEN: Valid PUT part
    OPEN --> FINALIZING: POST /completions
    FINALIZING --> COMPLETED: verify and publish
    FINALIZING --> FAILED: validation / assembly error
    OPEN --> ABORTED: DELETE /uploads/{id}
    OPEN --> EXPIRED: TTL elapsed
    FAILED --> ABORTED: clean up data
    COMPLETED --> [*]
~~~

An `OPEN` session is not yet a downloadable file resource. Only after checking all parts, total length, checksums, content type, and safety policies does the server create/publish the file. `FINALIZING` rejects new parts to avoid races.

### 3.1. Initiating the session

~~~http
POST /v1/uploads HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: 751e6f74-431d-43d0-81d6-e47e51ed314c
Content-Type: application/json

{
  "fileName": "lesson-video.mp4",
  "contentType": "video/mp4",
  "size": 20971520,
  "sha256": "64-hex-digest-of-complete-file"
}
~~~

In a real request, `sha256` must be **64 valid hex characters**, not the placeholder string above. The server treats metadata such as fileName/contentType as **untrusted claims** and verifies them before publishing.

~~~http
HTTP/1.1 201 Created
Location: https://api.example.test/v1/uploads/up_8c42
Cache-Control: no-store
Content-Type: application/json

{
  "id": "up_8c42",
  "status": "OPEN",
  "partSize": 8388608,
  "maxParallelParts": 4,
  "expiresAt": "2026-11-19T12:00:00Z",
  "links": {
    "self": "/v1/uploads/up_8c42",
    "parts": "/v1/uploads/up_8c42/parts",
    "complete": "/v1/uploads/up_8c42/completions"
  }
}
~~~

Here `201` states that the **upload session** was created, not the finished file. `Location` must point to that session. `Idempotency-Key` prevents creating many duplicate sessions when responses drop; scope, retention, and request fingerprinting must be defined on the server.

### 3.2. Uploading each part

~~~http
PUT /v1/uploads/up_8c42/parts/1 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/octet-stream
Content-Length: 8388608
Content-Digest: sha-256=:BASE64_DIGEST_OF_THIS_PART:

<8388608 binary bytes>
~~~

`Content-Digest` conveys the digest of the **HTTP message content** per the standard digest field; syntax here is illustrative (requires real base64 and library support). If this standard field is unsupported, pass checksums in part metadata per **application contract**, clearly documenting calculation/encoding. The server computes the digest **while streaming** and compares it against the received header.

~~~http
HTTP/1.1 201 Created
ETag: "part-1-checksum-or-version"
Cache-Control: no-store
~~~

`PUT /parts/{number}` writes **that specific part resource**, not a slice directly into the target file. Knowing `partNumber`, `partSize`, and `size`, the server determines each part's byte range. For a 20 MiB file: part 1 = 8 MiB, part 2 = 8 MiB, part 3 = 4 MiB. Do not allow arbitrary-length parts when the manifest requires fixed boundaries.

**Part retry:** same `uploadId + partNumber` with **identical bytes/digest** should act as an idempotent replay per contract, returning a compatible status without duplicating data. If the part number already exists with different bytes, return `409 Conflict`; never silently overwrite the first part. Never rely on an object storage ETag as proof of SHA-256: ETag semantics vary by provider and multipart implementation.

### 3.3. GET session to recover

~~~http
GET /v1/uploads/up_8c42 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{
  "id": "up_8c42",
  "status": "OPEN",
  "partSize": 8388608,
  "receivedParts": [
    {"number":1,"size":8388608},
    {"number":3,"size":4194304}
  ],
  "missingParts": [2],
  "expiresAt": "2026-11-19T12:00:00Z"
}
~~~

Clients **must not assume part 2 arrived** just because the earlier PUT was sent. They read the manifest from the durable state store, retry only missing parts, and then trigger completion. With tens of thousands of parts, paginate the part list or return summary ranges so the manifest does not become a giant payload.

### 3.4. Completion: verify then publish atomically

~~~http
POST /v1/uploads/up_8c42/completions HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: d88bc241-14bb-4a4e-8642-a99e60921234
Content-Type: application/json

{"expectedParts":3}
~~~

The server verifies: session belongs to caller, status is `OPEN`, part count matches, zero gaps or overlaps, total bytes equal `size`, per-part checksums and full-file SHA-256 (if required by contract), format, and security scan. Only once verified and durably saved does it publish the file.

~~~http
HTTP/1.1 201 Created
Location: https://api.example.test/v1/files/file_73a2
Content-Type: application/json

{"id":"file_73a2","status":"AVAILABLE"}
~~~

If assembly, virus scanning, or media processing takes time, the server can return **`202 Accepted`** with an operation monitor to poll; never return `201` ready before processing actually completes. Completion needs idempotency/transactions/CAS so two concurrent calls never create two files or publish twice. You can atomically lock `OPEN → FINALIZING`, then create the file and record the result mapping.

### 3.5. Cancellation and expiration

~~~http
DELETE /v1/uploads/up_8c42 HTTP/1.1
Authorization: Bearer <access-token>
~~~

Can return `204 No Content` once the session is marked canceled; cleanup runs asynchronously. During `FINALIZING`, return `409` or handle per cancellation policy. Clean up expired parts while avoiding races with still-valid uploads/completions.

## 4. Consistency: never trust a single part's response alone

A minimal state store contains:

~~~text
upload_session(id, owner_id, tenant_id, size, part_size,
               expected_sha256, state, expires_at, version)
upload_part(upload_id, part_number, size, checksum,
            object_key, committed_at)
file(id, owner_id, tenant_id, object_key, state)
~~~

### 4.1. Storage-layer requirements

- Unique key `(upload_id, part_number)`; identical-byte replay succeeds safely, mismatched bytes are rejected.
- Mark `COMMITTED` only after bytes are durably written and checksum matches; clean orphan blobs if DB commit fails.
- Freeze the manifest via CAS on `OPEN → FINALIZING`; block new parts and prevent two finalizers from both publishing. Object storage and DB do not share a single ACID transaction; reconciliation is required.

### 4.2. Why not use `Content-Range` arbitrarily on file PUT?

Do not invent `PUT /files/{id}` with `Content-Range: bytes 0-.../...` and assume standard HTTP defines "partial PUT." Under HTTP semantics, **standard PUT replaces the target representation**, while `Content-Range` is primarily used in **partial content responses**; an origin server permitting PUT on a normal target must handle Content-Range in PUT according to HTTP rules rather than silently interpreting it as byte concatenation.

For partial updates, use dedicated part resources like `PUT /uploads/{id}/parts/{n}`, or a protocol with explicit **PATCH/offset** resume semantics (such as tus). Keep this distinct from `Range` on GET for downloads.

## 5. The tus protocol: standardized resumable upload conventions

**tus** is an open resumable upload protocol built on HTTP with defined headers and semantics. Interoperability comes from **both client and server implementing tus**, not merely reusing a few similar header names.

### 5.1. Creating an upload and querying offset

tus 1.0.0 example with the creation extension:

~~~http
POST /files HTTP/1.1
Host: uploads.example.test
Authorization: Bearer <access-token>
Tus-Resumable: 1.0.0
Upload-Length: 10485760
Content-Length: 0
~~~

~~~http
HTTP/1.1 201 Created
Tus-Resumable: 1.0.0
Location: /files/u_91
~~~

After a network drop, the client **must not guess the offset** from bytes it sent. It queries the server:

~~~http
HEAD /files/u_91 HTTP/1.1
Authorization: Bearer <access-token>
Tus-Resumable: 1.0.0
~~~

~~~http
HTTP/1.1 200 OK
Tus-Resumable: 1.0.0
Upload-Offset: 5242880
Upload-Length: 10485760
Cache-Control: no-store
~~~

Offset is the number of bytes the server has **accepted under the tus contract**, not what the client wrote to its socket. Depending on extensions/configuration, the server may also advertise `Upload-Expires` to communicate the resume deadline.

### 5.2. Resuming with PATCH

~~~http
PATCH /files/u_91 HTTP/1.1
Authorization: Bearer <access-token>
Tus-Resumable: 1.0.0
Content-Type: application/offset+octet-stream
Upload-Offset: 5242880
Content-Length: 5242880

<next 5 MiB bytes>
~~~

~~~http
HTTP/1.1 204 No Content
Tus-Resumable: 1.0.0
Upload-Offset: 10485760
~~~

If the client sends an `Upload-Offset` differing from the current offset, tus uses **`409 Conflict`** to report the mismatch; the client should HEAD to fetch the true offset and resume. When a PATCH response is lost, **HEAD before resending** to avoid appending duplicate bytes. Features like checksums, expiration, termination, or concatenation belong to **extensions** that server and client must negotiate/support rather than assuming every tus deployment includes them.

**Important:** `PATCH + Upload-Offset` above follows **tus semantics**, not generic REST API PATCH behavior. Adopt a compliant library or implement the full wire protocol (version, statuses, headers, discovery, errors, extensions); never build something "tus-like" and claim compatibility.

## 6. Object storage multipart and presigned URLs

At scale, `client → REST API → object storage` forces the API to ingest and re-emit every byte. An alternative architecture:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as REST API
    participant O as Private object storage
    C->>A: POST /uploads (metadata, identity)
    A->>A: Check permissions, quota, size/type
    A->>O: Create multipart upload
    A-->>C: uploadId + signed URLs for parts
    par Send part 1
        C->>O: PUT part 1 via signed URL
        O-->>C: Part receipt / ETag
    and Send part 2
        C->>O: PUT part 2 via signed URL
        O-->>C: Part receipt / ETag
    end
    C->>A: POST /uploads/{id}/completions
    A->>O: Verify parts, complete multipart
    A->>A: Scan/verify and publish file metadata
    A-->>C: 201 file or 202 monitor
~~~

In this model, the application **control plane** handles auth, quotas, metadata, ownership, and deadlines; the **data plane** streams bytes directly to storage. This reduces API bandwidth/CPU at the cost of managing signed URLs, part receipts, CORS, and provider state.

### 6.1. Differences across storage providers

**S3-compatible multipart** uses `CreateMultipartUpload`, `UploadPart`, part listing, `CompleteMultipartUpload`, and abort, requiring provider-specific part limits and receipts. **Cloud storage resumable** typically issues a session URI/token and an API to query received offsets. **Application + object store** manages manifests and cleanup directly; **tus + storage backend** needs an adapter ensuring durable writes. Never treat a provider multipart ETag as full-file MD5/SHA-256; verify checksums using the provider's official checksum APIs.

### 6.2. Signed upload URLs are time-limited capabilities

A signed URL can authorize a PUT without requiring the application's JWT at object storage. Therefore:

- Sign only the **object key belonging to an authorized upload session**, exact part/method, and short TTL.
- Never accept raw `bucket`, `objectKey`, or target URLs from clients to sign.
- Constrain size, checksum, content type, and metadata as supported by the provider; re-verify at completion.
- Never log full signed URLs; enforce HTTPS, restrict CORS and redirects; never send the API bearer token to the storage host.
- If a user's permissions are revoked, **already-issued signatures may remain usable until expiry**. When immediate revocation is required, use very short TTLs, abort the session/provider upload, or proxy with permission rechecks.
- Abort incomplete multipart uploads and run temporary-data cleanup jobs to prevent storage cost leaks.

**Completion must be executed by an authorized backend after checking the manifest.** Never let clients self-report "file is clean" or pass public-read flags bypassing antivirus, classification, and ACLs. New files should default to `QUARANTINED/PROCESSING` and transition to `AVAILABLE` only after checks pass.

## 7. Resuming **downloads** is a separate HTTP Range problem

Once a file is published and a user wants to resume after disconnecting at byte 1,048,576, HTTP supports byte ranges on GET:

~~~http
GET /v1/files/file_73a2/content HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Range: bytes=1048576-
If-Range: "file-73a2-v1"
~~~

If the server supports ranges, the file is **unchanged**, and the span is valid:

~~~http
HTTP/1.1 206 Partial Content
Accept-Ranges: bytes
Content-Range: bytes 1048576-20971519/20971520
Content-Length: 19922944
ETag: "file-73a2-v1"
Content-Type: application/octet-stream

<exact requested byte slice>
~~~

The client **appends** bytes only on `206` with matching `Content-Range` and validator. If the file changed relative to the strong ETag in `If-Range`, the server may return `200 OK` with the **full representation**; the client must restart from byte zero instead of appending onto the old file. If the range is unsatisfiable, `416 Range Not Satisfiable` may include:

~~~http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */20971520
~~~

Notes:

- Servers are not required to support Range on every representation and may return full `200` despite a `Range` header. Clients must detect this.
- `If-Range` typically uses a **strong ETag** or valid HTTP-date; weak ETags are unsuitable for byte-splicing checks.
- Range measures bytes of the **selected representation**, so content coding/variants must stay consistent; never mix compressed and uncompressed bytes.
- Every GET/range must still verify file permissions, tenant, and expiry; signed download URLs need policies similar to upload URLs.
- Limit tiny/overlapping/out-of-order multi-ranges to prevent I/O amplification; bound download concurrency.

**Clear separation:** `Range`/`206`/`Content-Range` here apply to **downloads**; they do not replace tus `Upload-Offset` or upload part manifests.

## 8. Java/Spring: streaming parts without loading whole files in RAM

This Spring MVC example focuses on the HTTP boundary. It assumes a backend `UploadService` managing tenant/owner, quotas, part size, digests, state, and durable writes. For binary bodies, read from `HttpServletRequest.getInputStream()` rather than `byte[]` or buffering full content in memory.

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.io.IOException;
import java.net.URI;
import org.springframework.http.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/v1/uploads")
class UploadController {
    private final UploadService service;
    UploadController(UploadService service) { this.service = service; }

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
    @PreAuthorize("hasAuthority('SCOPE_files.write')")
    ResponseEntity<SessionView> create(
            @AuthenticationPrincipal Jwt jwt,
            @RequestHeader("Idempotency-Key") String key,
            @Valid @RequestBody CreateUploadRequest input) {
        SessionView session = service.create(jwt.getSubject(), key, input);
        return ResponseEntity
            .created(URI.create("/v1/uploads/" + session.id()))
            .cacheControl(CacheControl.noStore())
            .body(session);
    }

    @GetMapping("/{id}")
    @PreAuthorize("hasAuthority('SCOPE_files.write')")
    ResponseEntity<SessionView> status(
            @AuthenticationPrincipal Jwt jwt,
            @PathVariable String id) {
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(service.visibleSession(jwt.getSubject(), id));
    }

    @PutMapping(path = "/{id}/parts/{part}",
                consumes = MediaType.APPLICATION_OCTET_STREAM_VALUE)
    @PreAuthorize("hasAuthority('SCOPE_files.write')")
    ResponseEntity<Void> part(
            @AuthenticationPrincipal Jwt jwt,
            @PathVariable String id,
            @PathVariable int part,
            @RequestHeader(value = "Content-Length", required = false)
                Long declaredLength,
            @RequestHeader("Content-Digest")
                String digest,
            HttpServletRequest request) throws IOException {
        if (declaredLength == null) {
            throw new LengthRequiredException(); // 411
        }
        // Count actual bytes, check digest, and write via streaming
        // in the service; never rely solely on client Content-Length.
        try (var input = request.getInputStream()) {
            boolean newlyStored = service.storePart(
                jwt.getSubject(), id, part, declaredLength,
                digest, input);
            return ResponseEntity.status(
                newlyStored ? HttpStatus.CREATED : HttpStatus.NO_CONTENT)
                .cacheControl(CacheControl.noStore())
                .build();
        }
    }
}

record CreateUploadRequest(
    @NotBlank String fileName,
    @NotBlank String contentType,
    @Min(1) long size,
    @NotBlank String sha256
) {}

record SessionView(
    String id, String status, int partSize,
    java.util.List<Integer> missingParts
) {}
~~~

This snippet is a **skeleton**; `UploadService` and `LengthRequiredException` require implementation, and exceptions must map to HTTP/Problem Details. Do not rely solely on `jwt.getSubject()` for authorization when tenants/projects exist; the service must extract verified principal/tenant claims and enforce policies on the **specific session**. `@PreAuthorize` provides coarse scope checks, not object-level ACLs.

### 8.1. Mandatory steps inside `storePart`

1. Verify the session is `OPEN`, unexpired, and matches owner/tenant; part number is within range; concurrency quota is respected.
2. Compute **expected byte count** from `partSize` and total size; reject oversized parts before consuming resources.
3. Stream to a **private, unpublished** temp file/blob; count actual received bytes and compute SHA-256 on the fly, enforcing hard limits (never trust `Content-Length` alone).
4. Verify byte count and digest. On mismatch, delete the temp part and return a contract error (e.g., `400`/`422`) without marking it received.
5. Commit part metadata with uniqueness `(uploadId, partNumber)`. Identical-content replay is safe; differing content returns `409`.
6. If blob write succeeds but DB commit fails, let reconciliation/cleanup remove the orphan blob; never mark a part succeeded before durable commit.

Never buffer a 10 GiB upload into `byte[]`, `MultipartFile.getBytes()`, or `ByteArrayOutputStream`. When behind a proxy/nginx/API gateway, check body limits and buffering: a streaming controller accomplishes little if the gateway still buffers the full body into RAM. Enforce temp disk caps, concurrent request limits, timeouts, and backpressure.

### 8.2. Completion API and consistent errors

The completion service flow:

~~~text
POST /v1/uploads/{id}/completions
  -> authenticate + authorize on upload
  -> CAS OPEN -> FINALIZING
  -> verify manifest, assemble object, whole-file checksum
  -> scan/verify type and policy
  -> publish file, COMPLETED
  -> 201 Location /v1/files/{fileId}
~~~

If processed asynchronously, return `202` with an operation monitor; clients **poll the monitor** rather than creating a new session. Return `409` on missing parts/state conflict, `413 Content Too Large` when payload exceeds limits, `411` when length is required and absent, `429` on quota/rate excess, and `401/403/404` for unauthorized or hidden resources. `422` can be used for checksum/validation failures per documented policy. Stable Problem Details error codes help clients know which part to resend.

**OpenAPI 3.1:** document session creation JSON, `Idempotency-Key`, part binary request bodies and `Content-Digest`, manifest schema, `201/204/409/413` codes, and `201 Location` or `202` on completion. OpenAPI does not enforce quotas, ACLs, checksums, or idempotency on its own: runtime tests are required.

## 9. Securing uploads and downloads

### 9.1. Do not turn uploads into arbitrary file writes

- **Authentication/authorization:** enforce permissions for session creation, part writes, manifest reads, completion, cancellation, and file downloads **against the exact owner/tenant/project**. Unguessable IDs are not ACLs.
- **Paths:** never use client `fileName` as a storage path; generate random object keys. Strip traversal (`../`), absolute paths, control characters, and dangerous filenames when building `Content-Disposition`.
- **Quotas:** cap reserved bytes, file size, part count, active sessions, staging disk, concurrent uploads per tenant, and request rate. Release quota on abort/expiry.
- **Content inspection:** client `Content-Type` and extensions are untrustworthy. Verify magic bytes/formats, scan for malware, guard against decompression bombs on extraction, and bound archive depth and media transcoding.
- **Controlled publication:** store new files in private/quarantine; never serve files before checksums and checks finish. On download, emit proper `Content-Type`, `Content-Disposition`, and `X-Content-Type-Options: nosniff`.
- **Infrastructure resources:** bound per-request size at the gateway, timeouts, stream counts, staging disk, bandwidth, and hashing/scanning CPU. Never log large bytes or traces containing payloads.
- **Signed links:** scope to object, method, TTL, and revocation rules; never send API tokens to external origins. Guard against signed URL leaks in logs/referrers.

### 9.2. Concurrent access and races

Two PUTs for the same part or a completion racing a write must be synchronized via unique constraints/CAS; **never** use single-instance in-memory locks. Issued signed URLs can remain valid after permission revocation; use short TTLs or an upload/download proxy when immediate revocation is mandatory.

## 10. Contract and network-failure testing

| Case | Verification outcome |
|---|---|
| Valid session creation | `201` + session Location, accurate partSize/expiry |
| Session creation POST times out, retried with same key/body | Only one session created |
| Upload all three parts and complete | One published file, exact byte order and SHA-256 |
| Part 2 PUT response drops after bytes committed | GET manifest shows part 2; identical retry does not duplicate |
| Retry part 2 with different bytes | `409`, original part untouched |
| Wrong size/checksum or invalid final-part boundary | Rejected, never marked committed |
| Complete while part 2 missing | Conflict, no downloadable file published |
| Two concurrent completions | At most one logical file; replay returns contracted result |
| Upload after abort/expiry | Rejected; session never reopened |
| Non-tenant owner puts part or GETs file | `403/404` per policy, zero reads/writes |
| File named .png containing executable bytes | Never published based on extension |
| Tus HEAD after lost PATCH response | Returns accurate offset; wrong-offset PATCH gets `409` |
| `Range` download with matching strong ETag | `206` and exact bytes |
| `If-Range` with stale validator | Never splices new version bytes onto old bytes |
| Signed URI expired or altered method/object | Rejected by storage |
| Staging disk full, lost connection, scan failure | Never becomes AVAILABLE; orphan blobs cleaned |

### Illustrative Java/Spring test

~~~java
// Requires @WebMvcTest/MockMvc, mocked UploadService, JWT test identity,
// exception handler, and part byte fixtures.
mockMvc.perform(put("/v1/uploads/up_8c42/parts/2")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_files.write")))
        .contentType(MediaType.APPLICATION_OCTET_STREAM)
        .content(partTwoBytes)
        .header("Content-Digest", expectedDigest))
    .andExpect(status().isCreated());

mockMvc.perform(get("/v1/uploads/up_other_tenant")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_files.write"))))
    .andExpect(status().isNotFound());
~~~

These are **illustrative assertions**, not a standalone runnable test. With MockMvc, the test harness may auto-populate `Content-Length` from `.content(...)`; configure JWTs with realistic subject/tenant claims and enforce object-level ACLs in the service. Integration tests should use a storage stub or real staging, **drop responses after bytes are written**, run concurrent PUTs/completions, restart the server, and compare manifests and final file hashes. Load test multiple sessions to confirm stable memory, throughput, and post-expiry cleanup.

## 11. Practical exercise: uploading a 1 GiB video over an unstable network

**Prompt:** A Java/Spring application lets tenant employees upload videos ≤ 1 GiB. Users may close and reopen their browsers, upload three parts in parallel, and later stream the video via HTTP Range. Videos become viewable only after safety scanning.

Complete:

1. Choose **tus offset** or **part-number multipart**; justify parallelism, resume, and storage infrastructure needs.
2. Design `POST /uploads`, part upload, `GET manifest`, completion, and abort. Specify statuses, `Location`, request schemas, permissions, and retention.
3. Choose `partSize=8 MiB`. For a 20 MiB file, determine the 3 parts and final part size; describe client recovery when parts 1 and 3 are already received.
4. Explain how per-part and full-file SHA-256 are checked; handle replays, mismatches, and concurrent completions.
5. Write pseudocode for `storePart` with stream size limits, unique constraints, and tenant/owner authorization; never use `getBytes()`.
6. Design `GET /files/{id}/content` with `Range`, strong `ETag`, `206`/`416`, and `If-Range`.
7. List at least eight tests covering dropped responses, restarts, wrong offsets, cross-tenant permissions, checksums, malware, over-quota, and expired signed URLs.

**Hint:** parts 1 and 2 are 8 MiB each, part 3 is 4 MiB. After reconnecting, **query the manifest** and resend only part 2, skipping committed parts. Block completion if the file has not passed scanning; if scanning runs asynchronously, return `202` + monitor and serve `AVAILABLE` only upon completion.

## 12. Takeaways

**Conclusion:** Chunking enables **upload recovery**, yet becomes reliable only with contracts covering **received parts, retries, integrity checks, authorization, and completion**. Choose tus when an offset protocol with compliant clients/servers is desired, object-storage multipart when throughput and offloading the REST API matter, and HTTP Range for **resumable downloads**. Whichever option you choose, correctness must be verified across the API, metadata store, and byte storage.
