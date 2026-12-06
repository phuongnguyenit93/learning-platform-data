# Direct Upload vs. Time-Limited Presigned URL Upload

> **Module:** INTEGRATION_API_REST — designing REST APIs around resources, URIs, HTTP methods, and status codes; practicing data contracts, caching, idempotency, authentication, authorization, error handling, and testing with Java/Spring.  
> **Chapter:** Files and Large Payloads.  
> **Focus:** Comparing **backend-proxied uploads** and **direct uploads to object storage using time-limited presigned URLs**, designing the initiate–transfer–complete contract, handling security, and testing large file transfers.

## 1. The problem: users upload 200 MB files to a REST API

An application allows sellers to upload PDF documents or product images. If all bytes flow through the web server:

```text
Browser ── 200 MB ──> Spring API ── 200 MB ──> Object storage
```

The API must ingest large data streams, hold connections open longer, and absorb extra bandwidth, timeouts, memory/temp-file overhead, and scaling costs. An alternative is for **the server to issue only a temporary upload permission**, letting the client send bytes directly to storage:

```text
Browser ── metadata ──> Spring API ── issue presigned URL ──> Browser
Browser ── 200 MB + signed URL ─────────────────────────────> Object storage
Browser ── completion notice ──> Spring API ── verify object
```

Both approaches are valid. The right choice depends on file size, virus-scanning requirements, payload inspection, client network conditions, cost, operations, and storage capabilities.

**Learning objectives:** After this lesson, you will be able to design appropriate upload endpoints, understand that **a presigned URL is a narrow, time-limited capability**, distinguish **upload success** from **system acceptance of the file**, write Spring examples, and build tests for size limits, signatures, permissions, timeouts, and retries.

## 2. Two flows and their differences

In this lesson, two clear terms are used:

- **Backend-proxied upload:** the client sends `multipart/form-data` or a byte stream to the API; the backend authenticates, receives the content, and saves it to storage.
- **Presigned URL upload (direct-to-storage):** the client requests a short-lived URL from the API and calls object storage directly, typically with `PUT`. The API still manages **permissions and file lifecycle**, without proxying the main byte stream.

| Criterion | Via backend | Presigned URL to storage |
|---|---|---|
| Byte path | Through API and storage | Client → storage; API handles metadata only |
| API load | Bandwidth/connections scale with files | Lighter, control plane scales easily |
| Size/content control | Enforced while reading the stream | Storage policies and mandatory post-verification |
| Browser/CORS | Same-origin is usually simple | Requires storage CORS for PUT/headers |
| Multi-GB files | Needs streaming/chunking | Storage supports multipart/resumable |

Do not describe a presigned URL as "giving bucket admin permissions to the browser." The URL should grant only **a specific operation on a single object key**, bounded by time and accompanying constraints.

## 3. Backend-proxied upload contract

An API receiving a form upload:

```http
POST /api/files HTTP/1.1
Host: api.example.com
Authorization: Bearer <token>
Content-Type: multipart/form-data; boundary=----abc

------abc
Content-Disposition: form-data; name="file"; filename="catalog.pdf"
Content-Type: application/pdf

<binary PDF>
------abc--
```

Once the backend has received and stored the temporary copy:

```http
HTTP/1.1 201 Created
Location: /api/files/file-87
Content-Type: application/json
Cache-Control: no-store

{
  "fileId": "file-87",
  "status": "PENDING_SCAN",
  "size": 1048576
}
```

Here `201` confirms **the file management resource has been created**; it does **not** assert the file has passed security checks. If background tasks have not finished, the response can return status `PENDING_SCAN`. The API must document when the file transitions to `READY` and becomes allowed to attach to business resources.

### 3.1. Spring MVC implementation

```java
@RestController
@RequestMapping("/api/files")
class FileUploadController {
    private final FileStorageService service;

    FileUploadController(FileStorageService service) {
        this.service = service;
    }

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    ResponseEntity<FileView> upload(
            @RequestPart("file") MultipartFile file,
            Authentication authentication) throws IOException {

        String tenantId = TenantIdentity.require(authentication);
        if (file.isEmpty()) {
            throw new InvalidUploadException("Empty file");
        }

        // Permissions/quota and byte limits are enforced in the service.
        try (InputStream input = file.getInputStream()) {
            FileView result = service.receive(
                    tenantId,
                    input,
                    file.getSize(),
                    file.getOriginalFilename(),
                    file.getContentType());
            return ResponseEntity.created(
                    URI.create("/api/files/" + result.fileId())
                ).body(result);
        }
    }
}
```

`FileStorageService`, `TenantIdentity`, and DTOs are application components you must implement yourself. The service must issue a **server-managed random object key**, never use the raw filename as a storage path, bound actual bytes read, enforce quota/content-type checks, and save state `PENDING_SCAN`.

In Spring Boot, you can configure multipart limits:

```yaml
spring:
  servlet:
    multipart:
      max-file-size: 25MB
      max-request-size: 26MB
```

Thresholds are illustrative only. Gateways/reverse proxies may also have their own limits. When the body exceeds the limit, the API should return **413 Content Too Large** (formerly `Payload Too Large`) per contract; Spring may throw an exception at the multipart layer **before the controller runs**, so a corresponding handler is needed.

**Performance note:** `MultipartFile` may be buffered in RAM or temp files by the multipart resolver/container; calling `getInputStream()` does not mean the application is streaming end-to-end from the socket to storage. For multi-GB files, use a proper streaming architecture or presigned URLs. Avoid `file.getBytes()` because it easily creates a full-payload copy in memory.

## 4. Presigned URL upload: three phases

The recommended flow is **initiate → upload bytes → complete/verify**, with dedicated backend state.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Spring API
    participant D as Database
    participant S as Private object storage
    C->>A: POST /api/uploads (name, size, type, checksum?)
    A->>A: AuthN/AuthZ, quota, policy
    A->>D: Create upload intent (AWAITING_UPLOAD)
    A-->>C: 201 uploadId + PUT URL + headers + expiresAt
    C->>S: PUT bytes to staging key, using signed headers
    S-->>C: 200/204 from storage
    C->>A: POST /api/uploads/{id}/complete
    A->>S: HEAD/metadata + checksum/version checks
    A->>D: Mark PENDING_SCAN (or REJECTED)
    A-->>C: 202 Accepted + status resource
    Note over A,S: Scan and verify; only READY may be used
```

### 4.1. Initiate: client sends metadata, not bytes

```http
POST /api/uploads HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json
Idempotency-Key: 3fcfb443-17de-46a4-98df-99c2e7953b69

{
  "fileName": "catalog.pdf",
  "contentType": "application/pdf",
  "size": 1048576,
  "sha256": "base64-of-sha256-if-supported"
}
```

The server authenticates the caller and tenant; checks upload permissions, quota, declared file type, maximum size, and concurrent active uploads. It then generates `uploadId` and an **isolated staging object key**, for example:

```text
staging/<tenant-internal-id>/<random-upload-id>/payload
```

Do not let clients supply arbitrary bucket names, object keys, regions, or signing hosts. The original filename is only sanitized display metadata.

Illustrative response:

```http
HTTP/1.1 201 Created
Location: /api/uploads/up-912
Content-Type: application/json
Cache-Control: no-store

{
  "uploadId": "up-912",
  "status": "AWAITING_UPLOAD",
  "method": "PUT",
  "url": "https://storage.example.com/private-bucket/staging/...?...signature...",
  "headers": {
    "Content-Type": "application/pdf"
  },
  "expiresAt": "2026-11-18T10:10:00Z",
  "maxSize": 10485760,
  "completeUrl": "/api/uploads/up-912/complete"
}
```

The URL above is **structural only**, not a valid signed URL. `maxSize` is a **contract limit** and does not mean a PUT URL enforces that constraint by default; actual enforcement depends on the presign/storage type and is verified in later steps. Expiration follows the server clock, though clients must account for network delay and clock skew.

### 4.2. Client sends bytes directly to storage

```http
PUT /private-bucket/staging/...?...signature... HTTP/1.1
Host: storage.example.com
Content-Type: application/pdf
Content-Length: 1048576

<binary PDF>
```

The client must use the **exact HTTP method, URL, and signed headers**. Changing `Content-Type`, altering query parameters, swapping keys, or using the wrong method can cause storage to reject the signature, typically with 403.

Example with curl:

```bash
curl --fail-with-body -X PUT \
  -H 'Content-Type: application/pdf' \
  --upload-file catalog.pdf \
  'https://storage.example.com/...?...signature...'
```

Do not send the API bearer token to storage; the signed URL itself carries the required scoped permission. In browsers, configure appropriate CORS rules for the origin, `PUT` method, and required headers. **CORS is not an authentication or authorization mechanism**: storage enforces its own signatures and policies.

### 4.3. Complete: server verifies the object before accepting

```http
POST /api/uploads/up-912/complete HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json

{}
```

The server needs to:

1. Verify tenant/permissions; use a short transaction to **claim** a valid intent into `VERIFYING`, preventing two concurrent completes from processing simultaneously.
2. Outside the transaction, check the object at the **exact key**, its size, metadata, and committed checksum.
3. Pin the **object version** or copy/promote the exact version to an immutable destination key, preventing an old URL from overwriting after verification.
4. In another short transaction, verify the claim is still valid, transition to `PENDING_SCAN`, and write an outbox/job; if verification fails, mark `REJECTED` or allow retry per contract.
5. Scan content/format/malware; transition to `READY` only after passing checks, and only then allow attaching to business resources.

Example response for asynchronous verification:

```http
HTTP/1.1 202 Accepted
Location: /api/uploads/up-912
Content-Type: application/json

{"uploadId":"up-912","status":"PENDING_SCAN"}
```

`202` means processing has been accepted but is not yet finished. The API should provide `GET /api/uploads/{id}` so clients can poll and receive `READY` or `REJECTED` with a safe reason. Do not use `202` when everything is actually already done and tracking has no meaning.

## 5. What exact permissions does a presigned URL grant?

A presigned URL is a **capability URL**: anyone holding an unexpired URL can use it within the signature scope and storage policy. It is **not automatically bound to a user** once the request hits storage, unless the provider/configuration adds explicit conditions.

Required constraints:

| Factor | Policy |
|---|---|
| Method | `PUT` only for upload (never reuse as a GET/download URL) |
| Bucket and key | A private staging area, random backend-generated key |
| Expiration | Short, e.g., 10 minutes, sufficient for connection and reasonable retries |
| Signed headers | Client must send exact `Content-Type`, checksum, or signed metadata if used |
| Signer credential/policy | Least privilege, write-only to the staging prefix |
| Upload intent | Bound to tenant, expected size/type/hash, and status in DB |
| Replay/overwrite | Does not inherently block multiple PUTs to the same URL; requires key/version locking |
| Finalize | Backend independently verifies the object before allowing use |

**Signature expiration does not automatically delete files or reliably terminate an already-started upload.** Behavior depends on the provider; lifecycle cleanup is necessary. Issued URLs are typically hard to revoke individually without corresponding policy/credential/key revocation mechanisms.

### 5.1. Size limits with PUT and presigned POST

A standard **presigned PUT** does not inherently enforce `content-length-range`: returning `maxSize` in JSON **is not enforcement**. You may sign `Content-Length`/checksum if the provider supports it, but test thoroughly. A **presigned POST policy** uses form uploads and can enforce `content-length-range` and policy fields; it is a different protocol from PUT. If oversized bytes must be blocked **directly at storage**, choose an enforceable policy or upload through a controlled proxy layer. Either way, the backend must still verify actual size after upload.

### 5.2. Signed headers and checksums

Some object stores provide checksum mechanisms such as SHA-256/CRC. If the client knows the hash prior to upload, the backend can require a signed checksum header that storage validates. However:

- `ETag` is not always a full-file MD5, especially with multipart or encryption. Never combine part hashes into a whole-file hash on your own.
- `Content-Type` is only metadata; a valid signature does not prove the file is truly a PDF.
- A client-supplied checksum helps detect corrupted bytes; **it does not prove the content is safe**.

## 6. Java/Spring: generating a presigned PUT with AWS SDK v2

The example below illustrates the **`S3Presigner`** API in AWS SDK for Java v2. The project must configure credentials, region, endpoint/bucket, and relevant dependencies. The code focuses on signing behavior, **not a complete production application**.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Map;

import org.springframework.stereotype.Service;
import software.amazon.awssdk.services.s3.S3Presigner;
import software.amazon.awssdk.services.s3.model.PutObjectRequest;
import software.amazon.awssdk.services.s3.presigner.model.PutObjectPresignRequest;
import software.amazon.awssdk.services.s3.presigner.model.PresignedPutObjectRequest;

@Service
public class PresignedUploadService {
    private final S3Presigner presigner;
    private final UploadIntentRepository intents;
    private final String stagingBucket = "private-staging-bucket";

    public PresignedUploadService(
            S3Presigner presigner,
            UploadIntentRepository intents) {
        this.presigner = presigner;
        this.intents = intents;
    }

    public UploadTicket initiate(
            String authenticatedTenant,
            UploadStartRequest request) {

        // Validate authz/quota/type/size in the main service.
        validatePolicy(authenticatedTenant, request);

        String uploadId = java.util.UUID.randomUUID().toString();
        String objectKey = "staging/"
                + authenticatedTenant + "/" + uploadId + "/payload";

        // Persist AWAITING_UPLOAD intent durably, including expected
        // size/type, key, owner, and finalize deadline; ensure unique key.
        intents.create(uploadId, authenticatedTenant,
                objectKey, request.size(), request.contentType());

        PutObjectRequest put = PutObjectRequest.builder()
                .bucket(stagingBucket)
                .key(objectKey)
                .contentType(request.contentType())
                .build();

        PresignedPutObjectRequest signed =
                presigner.presignPutObject(
                    PutObjectPresignRequest.builder()
                        .signatureDuration(Duration.ofMinutes(10))
                        .putObjectRequest(put)
                        .build());

        return new UploadTicket(
                uploadId,
                "PUT",
                signed.url().toExternalForm(),
                Map.of("Content-Type", request.contentType()),
                Instant.now().plus(Duration.ofMinutes(10)));
    }

    // validatePolicy and DTO/Repository are application-defined.
}
```

**Two practical implementation caveats:**

1. With presigned requests, **every signed header must be sent accurately by the client**. During development, inspect `signed.signedHeaders()` and test a real PUT against your storage. `Host` is normally set by the HTTP client from the URL, not forced manually as an arbitrary header.
2. The example saves the intent before signing. If signing fails, an `AWAITING_UPLOAD` record may remain without a URL issued to the client; add timeout/cleanup or controlled failure transitions. `expiresAt` should be computed from the same timestamp as signing/TTL configuration; computing it separately may drift slightly, so treat it as client guidance and rely on the storage signature as the final enforcement source.

### 6.1. API controller for initiate

```java
@RestController
@RequestMapping("/api/uploads")
class UploadController {
    private final UploadWorkflow workflow;

    UploadController(UploadWorkflow workflow) {
        this.workflow = workflow;
    }

    @PostMapping
    ResponseEntity<UploadTicket> initiate(
            @Valid @RequestBody UploadStartRequest request,
            Authentication authentication) {
        String tenant = TenantIdentity.require(authentication);
        UploadTicket ticket = workflow.initiate(tenant, request);

        return ResponseEntity.created(
            URI.create("/api/uploads/" + ticket.uploadId())
        ).cacheControl(CacheControl.noStore()).body(ticket);
    }

    @PostMapping("/{uploadId}/complete")
    ResponseEntity<UploadStatus> complete(
            @PathVariable String uploadId,
            Authentication authentication) {
        String tenant = TenantIdentity.require(authentication);
        UploadStatus status = workflow.complete(tenant, uploadId);

        return ResponseEntity.accepted()
            .location(URI.create("/api/uploads/" + uploadId))
            .cacheControl(CacheControl.noStore())
            .body(status);
    }
}
```

`UploadWorkflow.complete` here is assumed to **start an asynchronous verification workflow**, so it returns `202`. If the workflow is synchronous and already finished, the controller must use a status and body reflecting the actual outcome. Both methods must verify tenant/permissions; knowing `uploadId` never implies authorization.

### 6.2. Pseudocode for complete/verify

```text
complete(uploadId, authenticatedTenant):
  authenticate, authorize and check tenant
  transaction A:
      if READY/PENDING_SCAN: return status (idempotent)
      claim AWAITING_UPLOAD -> VERIFYING using CAS; get claimVersion
  outside transaction:
      object = storage.head(exactBucket, intent.objectKey)
      if missing: set retryable state and return 409
      verify size, checksum and metadata
      pin versionId or promote exact version to immutable destination
  transaction B:
      require state == VERIFYING and claimVersion still matches
      persist pinned version + PENDING_SCAN + outbox scan job
  on failure: mark REJECTED or recover claim by policy

  async scanner reads pinned version:
       validate file signature/structure + malware policy
       READY or REJECTED
  client may reference file only if READY
```

`HEAD` does not prove clean content. Use versioning or a copy targeting an exact pinned version to prevent **TOCTOU**, and **do not hold a DB row lock while calling storage over the network**. If a crash happens during `VERIFYING`, recovery must verify the claim and object before proceeding.

## 7. Security: presigned URLs do not replace authorization

### 7.1. Minimum threat model

| Threat | Mitigation |
|---|---|
| Leaked URL or `uploadId` | HTTPS, short TTL, never log signed URLs; API verifies tenant |
| Key/method tampering, staging overwrite | Operation-scoped signature; random key, versioning, and immutable finalize |
| Quota/size overrun | Pre-sign quota check; storage policy where supported; post-upload size verify and cleanup |
| Spoofed MIME, scripts, zip bombs | Magic bytes, safe parsers, scanning, and decompression limits |
| Filename path traversal | Never use filename as an object key/path |
| Orphaned uploads | Intent expiry, lifecycle cleanup, orphan alerting |
| Misconfigured bucket/scanner permissions | Private-by-default, least privilege, isolated quarantine |
| Host tampering on URL | Client calls only trusted storage origin, never sends Bearer token |

### 7.2. Uploaded files are untrusted territory

Verify the **actual content** instead of trusting `filename`, extension, and `Content-Type`. A `.jpg` file may hold another format; even genuine image files can trigger parser bugs or decompression bombs. Typical pipeline steps:

- Check bytes, format parsers, and malware; limit CPU/time/decompressed size.
- Never render unvalidated HTML/SVG inline on the main origin; set `Content-Disposition` and safe download media types.
- Keep files in private/quarantine until `READY`; `REJECTED` files must be cleaned up and audited.

For sensitive data, require encryption at rest, retention/deletion policies, tenant-scoped download authorization, and avoid issuing overly long-lived read URLs.

### 7.3. CORS, CSRF, and SSRF

**CORS** must allow the frontend origin, PUT, and signed headers; it does **not** authenticate or prevent curl from using a leaked URL. **CSRF** must still be considered for initiate/complete if cookies are used. To prevent **SSRF**, complete must never accept an arbitrary URL to HEAD, but look up bucket/key from the DB; storage callbacks must verify origin and match the intent.

## 8. State, retries, and consistency

A minimal model:

```mermaid
stateDiagram-v2
    [*] --> AWAITING_UPLOAD: Create intent
    AWAITING_UPLOAD --> VERIFYING: Claim complete
    VERIFYING --> PENDING_SCAN: Verify + pin version
    VERIFYING --> REJECTED: Invalid object
    VERIFYING --> AWAITING_UPLOAD: Retryable failure
    AWAITING_UPLOAD --> EXPIRED: No upload / timeout
    PENDING_SCAN --> READY: Accepted by scanner
    PENDING_SCAN --> REJECTED: Malware/format/policy fails
    READY --> [*]: Business attach
    EXPIRED --> [*]: Cleanup
    REJECTED --> [*]: Quarantine/cleanup
```

- **Retry PUT:** a timeout does not prove PUT failed; retry when permitted, but prevent overwrites after verification and cross-check object version/checksum.
- **Retry initiate:** use `Idempotency-Key` or an intent ID so one user click never spawns multiple business files.
- **Retry complete:** idempotent per `uploadId`, never enqueue duplicate scan jobs; guard concurrent completes via CAS/transactions.
- **Expiration/crash:** request a new URL per contract; a reconciler finds stuck intents, a sweeper deletes orphaned staging objects, and the scanner reads only the pinned version.

Keep **workflow idempotency** separate from `PUT` idempotency on an object key. The same object key may be overwritten, whereas the same `uploadId` must never create two approved files.

## 9. Multi-GB uploads: multipart/resumable

For multi-GB files or poor networks, use storage **multipart/resumable** uploads:

1. Create an intent and multipart session; issue time-limited URLs **per part**.
2. Client uploads parts and records each provider ETag/checksum.
3. Backend verifies parts, completes multipart, checks the final object, and moves it to `PENDING_SCAN`.
4. Scan before `READY`; abort and clean up incomplete parts to avoid storage charges.

Never assume a multipart `ETag` is the full-file MD5 checksum. Part size/count limits, total quota, parallel part count, and session lifecycle must match the storage provider. Completing multipart in storage **does not replace** the complete endpoint or business verification.

Providers other than S3 may use their own resumable sessions/offsets; the object must still be verified before use.

## 10. Status codes and Problem Details

| Scenario | Suggested HTTP status | Meaning |
|---|---|---|
| Backend upload, file record created | `201 Created` | File resource created, may be `PENDING_SCAN` |
| Initiate, upload intent created | `201 Created` | Returns `uploadId`/signed URL |
| Complete accepted, async scan | `202 Accepted` | Includes status endpoint for tracking |
| Malformed request/metadata | `400 Bad Request` | Contract violation |
| Unauthenticated / unauthorized | `401/403` | Never leak unauthorized bucket/key details |
| File exceeds limit at backend/gateway | `413 Content Too Large` | Reject oversized payload |
| Unsupported content type | `415 Unsupported Media Type` | Media type validation per contract |
| File uploaded but metadata/checksum failed | `422 Unprocessable Content` | Reject invalid payload |
| Complete called before object exists | `409 Conflict` | State does not allow completion yet |
| Upload intent expired | `410 Gone` or `409` per contract | Restart or acquire a new ticket |
| Signed URL expired/invalid signature | Usually `403` from storage | Provider error, not a Spring response |
| Temporary storage outage | `503` or appropriate error | Retry with backoff; do not infer file is missing |

For errors generated by Spring, the API can use `application/problem+json`:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/upload-content-invalid",
  "title": "Invalid file",
  "status": 422,
  "detail": "Content does not match permitted file types.",
  "instance": "/problems/occurrences/req-21a"
}
```

**Do not expect object storage to return the same Problem Details as Spring.** Clients must distinguish direct storage `PUT` failures from initiate/complete API errors; SDKs should interpret statuses, guide retries, and emit corresponding telemetry.

## 11. Testing the upload flow closely

### 11.1. Test matrix

| Test | Scenario | Expectation |
|---|---|---|
| UP-01 | Backend multipart within/over size | 201 or 413, no bogus READY file |
| UP-02 | Unprivileged caller, wrong tenant | No URL issued / complete blocked, no metadata leak |
| UP-03 | Initiate over size/quota or disallowed MIME | 400/413/415 per contract |
| UP-04 | Two intents | Distinct staging keys, no overwrites |
| UP-05 | PUT with valid/invalid headers, key, method | Storage verifies signature |
| UP-06 | PUT after expiration | Storage rejects; client requests new URL |
| UP-07 | PUT oversized payload | Storage policy if configured; complete always rejects |
| UP-08 | Complete before PUT | 409, not READY |
| UP-09 | Complete with valid data | PENDING_SCAN then READY after checks |
| UP-10 | Malware / spoofed PDF | REJECTED, no download link |
| UP-11 | Concurrent complete and overwrite during verify | Single job, pins exact object version |
| UP-12 | Never completed / abandoned multipart | Staging cleanup and part abort |
| UP-13 | Retry after PUT timeout | No duplicate business file |

### 11.2. MockMvc for initiate

The example below is a contract test for a hypothetical `UploadWorkflow` controller with configured tenant security; it is not an executed test from this lesson:

```java
@SpringBootTest
@AutoConfigureMockMvc
class UploadContractTest {
    @Autowired MockMvc mvc;

    @Test
    void rejectsUnsupportedUploadType() throws Exception {
        mvc.perform(post("/api/uploads")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"fileName":"script.sh",
                     "contentType":"application/x-sh",
                     "size":2048}
                    """))
            .andExpect(status().isUnsupportedMediaType());
    }

    @Test
    void initiateReturnsShortLivedPutTicket() throws Exception {
        mvc.perform(post("/api/uploads")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"fileName":"catalog.pdf",
                     "contentType":"application/pdf",
                     "size":102400}
                    """))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.uploadId").isString())
            .andExpect(jsonPath("$.method").value("PUT"))
            .andExpect(jsonPath("$.url").isString())
            .andExpect(jsonPath("$.expiresAt").isString());
    }
}
```

To run this test, provide principal/tenant fixtures, configure policies, and mock signing/intent persistence. The `415` error in the example is a **contract choice** when the file type is unsupported, not Spring's default for a JSON body with an arbitrary `contentType` field; handlers/services must map it explicitly.

**Mandatory integration test:** use a storage sandbox or S3-compatible test environment to perform a **real PUT using a presigned URL**, verifying signatures with valid/invalid headers, CORS, expiration, and HEAD/size/checksum verification. Mocking `S3Presigner` alone does not prove clients send the right request.

## 12. Hands-on exercises

### Exercise A — Choosing an architecture

A system accepts images under 5 MB, 200 MB PDFs, and 8 GB videos. Choose between backend upload, presigned PUT, or multipart/resumable for each type. Address bandwidth, timeouts, virus scanning, CDN/bucket policies, and UX under unstable connections.

### Exercise B — Designing three endpoints

Design `POST /api/uploads`, `POST /api/uploads/{id}/complete`, and `GET /api/uploads/{id}` with: tenant scope, 100 MB quota, 10-minute signed URL, states `AWAITING_UPLOAD → PENDING_SCAN → READY/REJECTED`, and file usage allowed only when READY. Write requests/responses and Problem Details for oversized files, missing uploads, expired sessions, or insufficient permissions.

### Exercise C — Threat model and tests

Propose at least eight tests to prevent: signed URL leakage, object key tampering, cross-tenant uploadId access, spoofed MIME, oversized uploads, staging overwrites after verification, double completion, and orphaned multiparts. Explain why **CORS, signed URLs, and Content-Type** cannot replace backend content inspection.

## 13. Checklist and takeaways

- [ ] Backend verifies auth/authorization/quota **before issuing URLs** or accepting bytes.
- [ ] Private bucket; server-generated random staging key; never trust client filename/path.
- [ ] Presigned URL has **method, object key, and short TTL**, accurate signed headers; never log raw URLs.
- [ ] Distinguish **signature expiry**, **upload intent deadline**, and **staging object retention**.
- [ ] Enforce byte limits at appropriate layers; never just return `maxSize` in JSON.
- [ ] Complete fetches bucket/key from DB, verifies object size/checksum, and pins version against TOCTOU.
- [ ] Files pass through scanning/inspection states; only `READY` may be used or downloaded.
- [ ] Retries for initiate/PUT/complete are contracted, race-guarded, and orphan-cleaned.
- [ ] CORS only assists browsers; every initiate/complete/status API still enforces permissions.
- [ ] Multipart/resumable flows can finalize and abort incomplete parts.
- [ ] Tested over real HTTP against storage, not just Spring unit tests.

**Direct backend uploads** give centralized byte-stream control at the cost of API bandwidth and connection load. **Presigned URLs** offload the backend, shifting signature enforcement to storage and requiring an **initiate → upload to staging → verify → scan → READY** workflow. A time-limited signature is a **temporary write capability**, not proof of a valid file or read authorization; correctness and safety live in scope restrictions, post-upload verification, and lifecycle management.
