# File Metadata, Processing State, and Lifecycle

A user uploads a 400 MB PDF to a records management system. Object storage returns success, yet the system still needs to verify size, format, malware, access permissions, and generate previews. If the API immediately reports "file ready," others could download unvetted content. If the client loses connectivity and re-uploads, duplicate files and duplicate processing runs could be created. If the user deletes the file right as a worker generates a thumbnail, a copy could reappear.

This is the problem of **file metadata, processing state, and lifecycle**, part of the **Files and Large Payloads** chapter in module **INTEGRATION_API_REST**. A REST API must model the **file resource** independently from its content bytes, explicitly declaring state transitions, HTTP statuses, permissions, idempotency, caching, and consistency between the database and object storage. Examples use HTTP, Java/Spring Boot, and PostgreSQL; the principles apply similarly to other stacks.

**After this lesson**, you will be able to design direct or API-proxied uploads, respond asynchronously with 201/202/200, permit downloads only when `READY`, protect completion and deletion against races, and test the lifecycle across at least two tenants.

## 1. Metadata and content are two related resources

**Metadata** stores identity, permissions, state, and verification details; **content** is the bytes inside object storage. Metadata may exist before bytes are uploaded or before they pass inspection.

| Metadata | Source | Principle |
|---|---|---|
| `id`, `tenantId`, owner, ACL | Backend | Stable ID; verified tenant/permissions, never trust client |
| `name`, `declaredMediaType`, `expectedSizeBytes` | Client | Declared hints only; never use name as storage key |
| `sizeBytes`, `mediaType`, `sha256` | Object storage/processor | Only expose as *verified* after byte inspection |
| `status`, `version`, timestamps | Database workflow | Atomic state transitions; usable for ETag |
| Storage key/version, scan findings | Internal | Never expose bucket/key or scanner engine internals |

Example metadata response after processing:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
ETag: "file-v4"

{
  "id": "4cae32d0-4f75-47c4-8aca-c482fb930873",
  "name": "hop-dong.pdf",
  "status": "READY",
  "sizeBytes": 419430400,
  "mediaType": "application/pdf",
  "version": 4,
  "readyAt": "2026-11-18T08:04:20Z"
}
```

`GET /api/v1/files/{id}` retrieves metadata; `GET /api/v1/files/{id}/content` retrieves bytes **after auth/permissions and when READY**. Do not embed large files in JSON as Base64. Any SHA-256 checksum returned to clients must be computed over **verified bytes**, not simply copied from the upload request declaration.

## 2. State is a business contract

A simple model that still handles failures well:

```mermaid
stateDiagram-v2
    [*] --> PENDING_UPLOAD: Create file record/upload session
    PENDING_UPLOAD --> VERIFYING: Client signals upload done
    PENDING_UPLOAD --> EXPIRED: Deadline passed without completion
    VERIFYING --> SCANNING: Object verified
    VERIFYING --> REJECTED: Size/checksum/policy mismatch
    SCANNING --> READY: Mandatory checks passed
    SCANNING --> REJECTED: Prohibited content detected
    SCANNING --> FAILED: Scan infrastructure error
    FAILED --> SCANNING: Controlled retry
    READY --> DELETING: Delete accepted
    REJECTED --> DELETING: Cleanup/delete decision
    EXPIRED --> DELETING: Clean up session and orphan object
    DELETING --> DELETED: Scoped data cleanup completed
    DELETED --> [*]
```

| State | Content downloadable? | Meaning to client |
|---|---|---|
| `PENDING_UPLOAD` | No | Metadata created; awaiting content bytes |
| `VERIFYING` | No | Checking actual object against upload contract |
| `SCANNING` | No | Scanning for malware, content type, policy, or mandatory processing |
| `READY` | **Yes**, if authorized | File meets defined publication criteria |
| `REJECTED` | No | Denied by policy; expose only safe reason codes |
| `FAILED` | No | Processing infrastructure failure; backend may retry |
| `EXPIRED` | No | Upload session expired before completion |
| `DELETING`/`DELETED` | No | Read access revoked; data is being or has been cleaned up |

**Critical invariant:** only `READY` grants content access; `READY` requires an exact-versioned object that has passed all **mandatory** checks. If thumbnails are optional, the file can become `READY` while the thumbnail carries its own status; if a thumbnail is a security or mandatory business requirement, wait for it before setting READY. Rules must be stated explicitly rather than relying on ambiguous state names.

Never resurrect `DELETING` back to `READY` because a scan event arrived late. Every worker must perform conditional updates keyed on state and version.

## 3. REST contract and HTTP status codes

| Action | Reference URI/method | Success |
|---|---|---|
| Create file metadata and upload session | `POST /api/v1/files/uploads` | **201 Created** + `Location`, PENDING_UPLOAD |
| Transfer bytes | Signed storage PUT or API upload endpoint | Storage 200/201/204, not yet READY |
| Confirm bytes uploaded and request scan | `POST /api/v1/files/{id}/completions` | **202 Accepted** after committing state/outbox |
| Read metadata/status | `GET /api/v1/files/{id}` | **200 OK** even during SCANNING, FAILED |
| Read content | `GET /api/v1/files/{id}/content` | **200 stream** or **302** signed redirect when READY |
| Update metadata | `PATCH /api/v1/files/{id}` | 200/204; 412 if If-Match fails |
| Delete | `DELETE /api/v1/files/{id}` | **202** if background cleanup, or 204 per contract |

Never use GET to trigger completion or scanning because GET must be semantically safe. These URIs are design conventions, not mandatory standard paths.

**Distinguishing errors:** 400 malformed data/syntax; 401 + `WWW-Authenticate` when unauthenticated; 403/404 when unauthorized; **409** when content is not READY or state conflicts; **412/428** for invalid/missing required `If-Match`; **413** when request is too large; **415** for unsupported request media type; **422** for syntactically valid content failing constraints if chosen by contract; 429/503 for rate limits/transient failures. Scanner timeouts must transition to FAILED/retry, **never** label them as malware REJECTED.

## 4. HTTP flow: create session, upload bytes, confirm

For large files, **the client uploads bytes directly to private/quarantine storage**; the API owns permissions, metadata, and state.

**1. Initiate.** The client uses one `Idempotency-Key` per upload intent and keeps it identical across retries:

```http
POST /api/v1/files/uploads HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Idempotency-Key: a0b11b3d-54d5-4d68-b623-76df12b7a681
Content-Type: application/json

{
  "name": "hop-dong.pdf",
  "expectedSizeBytes": 419430400,
  "declaredMediaType": "application/pdf"
}
```

```http
HTTP/1.1 201 Created
Location: /api/v1/files/4cae32d0-4f75-47c4-8aca-c482fb930873
Content-Type: application/json
Cache-Control: no-store

{
  "id": "4cae32d0-4f75-47c4-8aca-c482fb930873",
  "status": "PENDING_UPLOAD",
  "upload": {
    "method": "PUT",
    "url": "https://storage.example.invalid/private/upload?signature=REDACTED",
    "headers": {"Content-Type": "application/pdf"},
    "expiresAt": "2026-11-18T08:15:00Z"
  }
}
```

**2. Upload.** The client PUTs bytes to the URL with the issued headers; storage may return 200/201/204 depending on provider. **This is not READY yet.** A signed URL is a temporary bearer capability: never log/copy it, and restrict method, key, TTL, and size/checksum according to **actual provider capabilities**. With multipart uploads, complete parts per storage protocol; an object ETag is not inherently MD5/SHA-256.

**3. Confirm.** After uploading, the client asks the API to verify the object:

```http
POST /api/v1/files/4cae32d0-4f75-47c4-8aca-c482fb930873/completions HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Content-Length: 0
```

```http
HTTP/1.1 202 Accepted
Location: /api/v1/files/4cae32d0-4f75-47c4-8aca-c482fb930873
Content-Type: application/json
Cache-Control: no-store

{"id":"4cae32d0-4f75-47c4-8aca-c482fb930873","status":"SCANNING"}
```

The API returns 202 only after **independently verifying the exact object/session/size/version/checksum** and committing SCANNING + outbox. Duplicate completion requests must be recognized: return 202 when SCANNING, 200 when READY, without creating new jobs. If the object is incomplete, altered, wrong-sized, or expired, never mark READY; apply documented error codes/states and retry policies.

## 5. Choosing API upload vs. direct storage upload

| Approach | Best suited for | Controls |
|---|---|---|
| Spring `multipart/form-data` | Small/medium files; API handles upload | Limits at gateway/Servlet, stream instead of `MultipartFile.getBytes()` for larger files; clean temp |
| Signed PUT/POST to storage | Large files, offloading API | Quarantine/private bucket, scoped key/TTL/method, verify object post-upload |
| Multipart/resumable upload | Very large files, unstable mobile networks | Part/checksum/offset, resume by upload ID, abort expired sessions |

In Spring MVC, `MultipartFile` may use memory or temp files depending on config. Enforce max request/part sizes and quotas at **multiple layers**, never trusting client-sent `Content-Length`. Direct upload reduces application server load but **does not remove** authentication, vetting, or duplicate-completion protection. An ETag for multipart or encrypted objects **is not inherently MD5/SHA-256**.

## 6. Verifying metadata rather than trusting the client

Before publishing, separate **expected** (`expectedSizeBytes`, `declaredMediaType`) from **verified** (`sizeBytes`, `mediaType`, SHA-256, object version). The backend HEADs or reads the object and verifies per storage/processor capabilities; `sha256` must reflect the exact stored bytes. A file with a `.pdf` extension and `application/pdf` header can still hold other content or malware.

Client-sent names are for **display only**; never use them as paths/keys, and bound length, control characters, and separators. When returning `Content-Disposition` with Unicode/accented characters, encode per RFC 6266/8187; never concatenate raw filenames into headers. `rejectionCode` must be a safe code that hides scanner signatures or engine details. Storage keys, object versions, and scanner logs are **internal** metadata.

If transformations produce thumbnails/OCR, bind them to **file ID + content version**; never reuse derivatives from an older version or another tenant.

## 7. CAS, outbox, and races between scan and delete

PostgreSQL cannot share a single ACID transaction with object storage. Therefore, the API records **metadata and processing intent** consistently in the DB, while bytes/objects are verified and processed asynchronously.

```sql
CREATE TABLE files (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL,
  owner_id uuid NOT NULL,
  private_object_key text NOT NULL UNIQUE,
  upload_session_id uuid NOT NULL UNIQUE,
  expected_size_bytes bigint NOT NULL CHECK (expected_size_bytes > 0),
  verified_size_bytes bigint,
  object_version text,
  status text NOT NULL,
  version bigint NOT NULL DEFAULT 1,
  upload_expires_at timestamptz NOT NULL
);
CREATE TABLE file_outbox (
  id uuid PRIMARY KEY,
  file_id uuid NOT NULL REFERENCES files(id),
  event_type text NOT NULL,
  UNIQUE (file_id, event_type)
);
```

This sample schema covers **one upload attempt/file**; products supporting new versions must add an attempt ID and separate constraints. After verifying the object, the completion transaction runs:

```sql
UPDATE files
SET status = 'SCANNING',
    verified_size_bytes = :verified_size,
    object_version = :object_version,
    version = version + 1
WHERE id = :file_id
  AND tenant_id = :verified_tenant
  AND upload_session_id = :upload_session_id
  AND status = 'PENDING_UPLOAD'
  AND upload_expires_at > now()
RETURNING id;

-- Only if UPDATE returns 1 row, INSERT outbox in the SAME transaction.
INSERT INTO file_outbox(id, file_id, event_type)
VALUES (:event_id, :file_id, 'FILE_SCAN_REQUESTED');
```

If UPDATE returns 0 rows, **do not insert into outbox**: it may be a duplicate request, expired session, wrong tenant, or already deleted. Re-read within authorized scope to return the appropriate state/error. Publishers may redeliver events after a crash; the scanner deduplicates by file ID + object version/attempt.

**Avoiding races:** a storage HEAD before commit is insufficient if the client can overwrite the object afterward. Use **per-attempt immutable private keys**, store object version/checksum, restrict write permissions, and have the scanner read the **exact verified version**. Once a user DELETE transitions to DELETING, workers may transition SCANNING → READY only via **compare-and-swap on status/version**. If CAS affects 0 rows, do not publish thumbnails or files; clean up temporary derivatives. Worker timeouts must never transition to READY.

A clean scan result **does not prove uploaded bytes remain unchanged** unless the object key/version is pinned. This cross-storage–database invariant must be tested using two workers and simulated network failures.

## 8. Security: uploads must pass through quarantine

| Risk | Control |
|---|---|
| IDOR, cross-tenant bypass | Check actor/owner/tenant on metadata, completion, delete, and issuing signed URLs |
| Leaked signed URL | Short TTL, TLS, scoped method/object/version; avoid logging/copying URLs into analytics |
| Oversized files or zip bombs | Quotas and **actual byte** checks, part counts, archive depth, and decompressed size limits |
| Spoofed MIME, polyglots, macros/malware | Content sniffing, type allowlist, scanner/sandbox; never rely on extension |
| XSS/header injection | Random storage key, sanitized filename, `Content-Disposition` and `nosniff` |
| Download before scan | Quarantine/private bucket; no public ACL; issue content URL only when READY |
| Overprivileged worker/preview | Least privilege, isolation, never execute user content as trusted code |
| Search/cache file leakage | Index/preview only authorized content; enforce same tenant/permission guards |

**No scanner guarantees 100% malware detection.** If scanning fails or times out, transition to FAILED or retry safely—never "fail-open." Public errors expose only codes like `FILE_REJECTED`, omitting signatures, internal paths, raw bytes, or tokens from responses/logs. For private data, set `Cache-Control: no-store` on metadata and responses containing signed URLs.

## 9. Download: READY and authorization are required for bytes

Clients fetch metadata first:

```http
GET /api/v1/files/4cae32d0-4f75-47c4-8aca-c482fb930873 HTTP/1.1
Authorization: Bearer <access_token>
```

While SCANNING, the API returns **200 for metadata** with `"status":"SCANNING"`; early content requests can return **409 FILE_NOT_READY** (sample API convention):

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/file-not-ready",
  "title": "File is not ready",
  "status": 409,
  "code": "FILE_NOT_READY"
}
```

When READY and the actor is authorized, the API can **stream bytes** with 200 or issue a short-lived redirect:

```http
GET /api/v1/files/4cae32d0-4f75-47c4-8aca-c482fb930873/content HTTP/1.1
Authorization: Bearer <access_token>
```

```http
HTTP/1.1 302 Found
Location: https://storage.example.invalid/private/download?signature=REDACTED
Cache-Control: no-store
Referrer-Policy: no-referrer
```

Redirecting to a signed URL creates **a capability usable until it expires**, even if API permissions are revoked immediately afterward. For data requiring immediate revocation, consider streaming through a layer that rechecks permissions, very short-lived URLs, or another distribution model supporting revocation; never promise that an issued redirect can be immediately invalidated in every storage system.

If the API streams directly, enforce verified `Content-Type`, `Content-Disposition: attachment` for untrusted content, and `X-Content-Type-Options: nosniff`; bound memory/backpressure. For large downloads, HTTP Range/`206 Partial Content` and `416 Range Not Satisfiable` are helpful when genuinely supported and authorized; never advertise resume capability if unimplemented.

## 10. Deletion, retention, and orphaned resources

When a user requests deletion:

1. Authenticate/authorize and verify `If-Match` if the API requires concurrency protection.
2. Transition to `DELETING` **in the database first**, immediately blocking new content downloads through the API.
3. Write a cleanup outbox event in the same transaction; return 202 if storage cleanup is asynchronous.
4. Worker deletes the source object and derivatives/indexes/caches matching the **exact version/key** with idempotent retries, then records `DELETED` once completion criteria are met.
5. Clean up `EXPIRED` sessions and orphan objects; monitor count, size, and backlog age.

HTTP `DELETE` removes the URI–resource association per contract and **does not mandate immediate physical erasure of every copy**. Backups, logs, retention, and legal holds need separate policies; do not promise "permanently deleted" upon merely entering DELETING. A deleted file must be excluded from authorized listings/reads/searches/previews even before the cleanup worker finishes.

**Anti-pattern:** an old job running after DELETE still has permission to `PUT thumbnail` into a publicly cached path. Solution: bind derivative keys to version/attempt, have workers CAS state before publishing, make cleanup idempotent, and enforce access policies that refuse DELETING files.

## 11. Java/Spring Boot: controller and state transitions

Spring Boot 3 example using `FileWorkflow` (an application-built service) to enforce permissions, operate storage, and persist state. Large files **must never be loaded into `byte[]` in the controller**.

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.net.URI;
import java.time.Instant;
import java.util.Map;
import java.util.UUID;
import org.springframework.http.*;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

record StartUploadRequest(
    @NotBlank String name,
    @NotNull @Min(1) Long expectedSizeBytes,
    @NotBlank String declaredMediaType
) {}
record UploadInstruction(
    String method, URI url, Map<String,String> headers, Instant expiresAt) {}
record UploadTicket(UUID id, String status, UploadInstruction upload) {}
record FileView(UUID id, String status, Long sizeBytes, long version) {}
record StartResult(UploadTicket ticket, boolean created) {}

@RestController
@RequestMapping("/api/v1/files")
class FileController {
    private final FileWorkflow workflow;
    FileController(FileWorkflow workflow) { this.workflow = workflow; }

    @PostMapping("/uploads")
    ResponseEntity<UploadTicket> start(
            @Valid @RequestBody StartUploadRequest req,
            @RequestHeader("Idempotency-Key") String key,
            Authentication actor) {
        StartResult result = workflow.start(actor, key, req);
        return ResponseEntity.status(
                result.created() ? HttpStatus.CREATED : HttpStatus.OK)
            .location(URI.create("/api/v1/files/" + result.ticket().id()))
            .cacheControl(CacheControl.noStore()).body(result.ticket());
    }

    @PostMapping("/{id}/completions")
    ResponseEntity<FileView> complete(
            @PathVariable UUID id, Authentication actor) {
        FileView view = workflow.complete(actor, id);
        return ResponseEntity.status(
                "READY".equals(view.status()) ? HttpStatus.OK : HttpStatus.ACCEPTED)
            .cacheControl(CacheControl.noStore()).body(view);
    }

    @GetMapping("/{id}")
    ResponseEntity<FileView> metadata(
            @PathVariable UUID id, Authentication actor) {
        return ResponseEntity.ok().cacheControl(CacheControl.noStore())
            .body(workflow.readAuthorized(actor, id));
    }

    @GetMapping("/{id}/content")
    ResponseEntity<Void> content(@PathVariable UUID id, Authentication actor) {
        URI url = workflow.authorizeReadyDownload(actor, id);
        return ResponseEntity.status(HttpStatus.FOUND).location(url)
            .cacheControl(CacheControl.noStore())
            .header("Referrer-Policy", "no-referrer").build();
    }
}
```

These records and `FileWorkflow` are illustrative structures requiring repositories, security filters, exception mapping, and `no-store` headers on real metadata responses. `start` must verify tenant/quota/file type and compare the `Idempotency-Key` fingerprint. Retries of the same intent return the **same file ID** (e.g., 200 instead of 201), never arbitrarily issuing a new object key. `complete` returns 202 **only after** verifying the object and durably recording SCANNING + outbox; duplicate requests create no extra events. Every content download must verify current permissions and READY before issuing a signed URL.

In the service, **verify storage outside DB transactions**, then CAS by tenant/session/status/version and write the outbox **within the same transaction**; never hold a database transaction open across object storage network calls. If HEAD verified an object version but the client could overwrite it afterward, reject or lock writes via immutable object keys/versions (Section 7).

## 12. OpenAPI 3.1: primary contract

Abbreviated specification for metadata/upload; schemas use the same `upload` shape as the HTTP and Java examples above.

```yaml
openapi: 3.1.0
info: { title: File Lifecycle API, version: 1.0.0 }
paths:
  /api/v1/files/uploads:
    post:
      security: [{ bearerAuth: [] }]
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema: { type: string }
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: "#/components/schemas/StartUpload" }
      responses:
        "201":
          description: Metadata created, upload pending
          headers:
            Location: { schema: { type: string } }
          content:
            application/json:
              schema: { $ref: "#/components/schemas/UploadTicket" }
        "200": { description: Retry with existing operation }
        "409": { description: Idempotency key conflict }
  /api/v1/files/{id}/completions:
    post:
      security: [{ bearerAuth: [] }]
      parameters:
        - $ref: "#/components/parameters/FileId"
      responses:
        "202": { description: Processing accepted or running }
        "200": { description: File already READY }
        "409": { description: Incompatible state }
        "422": { description: Object failed validation }
  /api/v1/files/{id}:
    get:
      security: [{ bearerAuth: [] }]
      parameters:
        - $ref: "#/components/parameters/FileId"
      responses:
        "200":
          description: Authorized metadata and processing status
          content:
            application/json:
              schema: { $ref: "#/components/schemas/FileView" }
        "403": { description: Forbidden }
        "404": { description: Not found or hidden }
  /api/v1/files/{id}/content:
    get:
      security: [{ bearerAuth: [] }]
      parameters:
        - $ref: "#/components/parameters/FileId"
      responses:
        "302":
          description: Short-lived signed download URL
          headers:
            Location: { schema: { type: string, format: uri } }
        "409": { description: Not READY }
        "403": { description: Forbidden }
components:
  securitySchemes:
    bearerAuth: { type: http, scheme: bearer }
  parameters:
    FileId:
      name: id
      in: path
      required: true
      schema: { type: string, format: uuid }
  schemas:
    StartUpload:
      type: object
      required: [name, expectedSizeBytes, declaredMediaType]
      properties:
        name: { type: string }
        expectedSizeBytes: { type: integer, minimum: 1 }
        declaredMediaType: { type: string }
    UploadTicket:
      type: object
      required: [id, status, upload]
      properties:
        id: { type: string, format: uuid }
        status: { type: string }
        upload:
          type: object
          properties:
            method: { type: string }
            url: { type: string, format: uri }
            headers:
              type: object
              additionalProperties: { type: string }
            expiresAt: { type: string, format: date-time }
    FileView:
      type: object
      properties:
        id: { type: string, format: uuid }
        status: { type: string }
        sizeBytes: { type: [integer, "null"] }
        version: { type: integer }
```

When implementing, add `DELETE` (202), status enums, `Cache-Control: no-store`, 401/403/404/429/503, `WWW-Authenticate`, Problem Details (RFC 9457), and provider-specific upload headers/conditions. OpenAPI is a **description**; test auth, TTLs, and real responses through your gateway/CDN.

## 13. Testing lifecycle and races

| Test | Scenario | Outcome |
|---|---|---|
| UP-01 | Duplicate initiate POST with same key/body; or same key with different body | Same ID for identical intent; 409 for conflicting intent |
| UP-02 | Incomplete multipart, wrong size/checksum, spoofed MIME | Not READY; safe cleanup/quarantine |
| UP-03 | Two concurrent completions | One SCANNING transition, one scan intent |
| SCAN-01 | Duplicate event delivery; scan pass/fail/timeout | Single READY or REJECTED/FAILED, never fail-open |
| RACE-01 | DELETE arrives before scanner result | Never resurrect READY or publish derivatives |
| RACE-02 | Object overwritten between HEAD and scan | Scan only the verified object version |
| AUTH-01 | Tenant B guesses Tenant A file ID/URL | 403/404, no leaked bytes, metadata, or signed URL |
| DL-01 | Request content before READY; filename with CRLF | 409 without URL; download headers free of injection |
| CLEAN-01 | Expired upload, delete fails mid-step | Cleanup retries/alerts, never deletes wrong tenant |
| AUTH-02 | Permissions revoked while download URL active | No new URLs issued; existing URL obeys published TTL |

### 13.1. MockMvc: metadata readable while content is blocked

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class FileLifecycleContractTest {
    @Autowired MockMvc mvc;

    @Test
    void scanningContentIsBlocked() throws Exception {
        String id = "4cae32d0-4f75-47c4-8aca-c482fb930873";
        mvc.perform(get("/api/v1/files/{id}", id).with(jwt()
                .authorities(new SimpleGrantedAuthority("SCOPE_files:read"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.status").value("SCANNING"));
        mvc.perform(get("/api/v1/files/{id}/content", id).with(jwt()
                .authorities(new SimpleGrantedAuthority("SCOPE_files:read"))))
            .andExpect(status().isConflict());
    }
}
```

The test assumes a SCANNING fixture and an actor in an authorized tenant; `jwt()` only mocks a JWT without verifying signatures. Integration tests need a stateful storage stub + real DB: **storage receives bytes but completion loses ACK**, worker crashes post-scan, broker redelivers events, and DELETE races with READY. Assert DB version, outbox, object version, and **no bogus signed URLs**, not only HTTP statuses.

## 14. Exercise: 800 MB HR personnel files

A multi-tenant SaaS allows uploading PDFs, images, and ZIPs to HR records. Mobile clients may lose connectivity; every file must undergo type checking, malware scanning, and mandatory transformations. Incomplete uploads are cleaned up after 7 days; DELETE must block downloads immediately while storage cleanup runs in the background.

Design: **(1)** state machine with READY conditions; **(2)** initiate POST, signed/multipart upload, completion POST, metadata/content GET, and DELETE; **(3)** HTTP statuses for scanning, checksum mismatch, rejected file, unauthorized, over quota; **(4)** CAS + outbox and duplicate upload/scan prevention; **(5)** protections against ZIP bombs, IDOR, signed URL leakage, and orphan objects; **(6)** at least 10 test cases including tenant A/B and scan-vs-delete races.

**Hint:** 201 creates PENDING_UPLOAD metadata, completion verifies the object then commits SCANNING + outbox before 202; scanner transitions to READY only if version matches and mandatory steps pass. GET metadata returns 200 with status; GET content before READY returns 409 per contract; DELETE moves to DELETING blocking downloads immediately. Never let an upload session or late scanner resurrect a file.

## 15. Checklist and references

- [ ] Metadata separated from bytes; includes ID/tenant/owner/status/version, client-declared values separated from verified values.
- [ ] Transitions PENDING_UPLOAD → SCANNING → READY/REJECTED/FAILED and EXPIRED/DELETING verified via state machine.
- [ ] Private/quarantine bucket; signed uploads scoped by method/key/TTL per provider; content served only when READY and authorized.
- [ ] HEAD/checksum/size/object version verified; CAS + outbox in same DB transaction; duplicate events/workers produce no duplicate effects.
- [ ] Guardrails for quotas, MIME sniffing, malware, archive bombs, filenames, download headers, and signed URL leakage.
- [ ] DELETE blocks reads before cleanup; includes retries, orphan/expired session cleanup, retention/backup/legal hold, and failure monitoring.
- [ ] OpenAPI/HTTP specifies 201/202/200, 401/403/404/409, 413/415/422, 412/428 if applicable; sensitive metadata and redirects marked `no-store`.
- [ ] Tests cover two tenants, completion retries, scan-vs-delete, object overwrites, malformed input, and scanner timeouts.

**Reference standards:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html), [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html), [RFC 9457 — Problem Details](https://www.rfc-editor.org/rfc/rfc9457.html), [RFC 6266 — Content-Disposition](https://www.rfc-editor.org/rfc/rfc6266.html), [OpenAPI 3.1](https://spec.openapis.org/oas/v3.1.0). Specific behavior of signed URLs, multipart, checksums, and versioning **must be verified against your storage provider**.

**Key takeaway:** successful byte upload **does not mean the file is READY**. Metadata and the state machine govern readability; verified storage, async scanning, pre-download authorization, CAS race protection, and cleanup ensure files are neither leaked prematurely nor resurrected after deletion.
