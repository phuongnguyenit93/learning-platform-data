# Authorization, Link Expiration, and Cleaning Up Incomplete Files

A customer uploads a 3 GB file via a signed URL. The network drops mid-transfer, the link expires, and the client retries with a new session, leaving old parts behind. If a link leaks or the API lacks authorization checks, data can be accessed out of scope. A safe design must combine **authorization, TTLs, consistency, and cleanup**.

This lesson belongs to the **Files and Large Payloads** chapter of **INTEGRATION_API_REST**: uniting resources/URIs/HTTP statuses with Java/Spring, security, and practical testing.

## 1. Objectives and three protective invariants

After this lesson, learners will be able to:

1. Design upload sessions, metadata, finalization, and downloads over HTTP without holding entire files in application memory.
2. Distinguish **API access permissions** from **signed URL capabilities**; restrict access by user/tenant, operation, and object.
3. Choose link expiration windows for uploads/downloads, understand renewal, and recognize the limits of early revocation.
4. Build cleanup mechanisms for staging objects, incomplete multipart uploads, and orphaned metadata when clients abandon transfers or systems restart.
5. Guard against races across finalization, retries, and cleanup; publish files only after thorough verification.
6. Build Spring MVC contracts backed by services/repositories enforcing permissions, TTLs, idempotency, and durable state.
7. Test cross-tenant access, leaked links, expirations, crashes, and garbage-collection cycles.

Three overarching invariants:

- **A — Access:** only authorized principals can initiate, view, complete, or download a file; files in staging **never become public resources automatically**.
- **B — Publish:** a file is published as **READY** only when data and security checks pass, with a durable metadata record linked to the exact owner/tenant.
- **C — Cleanup:** incomplete sessions eventually release quota and temporary data, even across server/worker crashes; cleanup **must never delete a validly finalized file**.

## 2. Choosing the right file-transfer flow

| Model | Byte path | Best suited for | Trade-offs |
|---|---|---|---|
| **API-proxied upload** | Client → Spring → storage | Small/medium files, direct inspection | API bandwidth/connection pools absorb the load |
| **Direct upload via signed URL** | Client → object storage; API manages permissions/metadata | Large files, many concurrent uploads | URL is a temporary capability; must verify before publishing |
| **Multipart/resumable** | Client uploads multiple parts then completes | Very large files, unstable networks | Orphan parts, part states/ETags/checksums, abort and recovery |

Examples use **direct-to-object-storage** with private staging keys, without handing storage credentials to clients. Details of URL signing, checksums, and multipart **depend on the provider**.

~~~mermaid
sequenceDiagram
    autonumber
    actor C as Client
    participant A as Spring API
    participant D as Database
    participant S as Private object storage
    participant W as Verify / Cleanup worker
    C->>A: POST /v1/uploads + metadata + auth
    A->>D: Save INITIATED session + owner + expiry
    A-->>C: 201 + uploadId + short-lived PUT URL
    C->>S: PUT bytes to staging object
    S-->>C: 200/201 per provider
    C->>A: POST /v1/uploads/{id}/complete
    A->>D: Conditionally transition to VERIFYING
    W->>S: HEAD/checksum, scan, inspect data
    W->>D: Commit READY + final object reference
    C->>A: GET /v1/files/{id}
    A-->>C: Metadata or short-lived download link
~~~

Storage reporting write success **does not mean the file is READY**; the backend still must verify content, session, size, and security.

## 3. HTTP contract for upload sessions

### 3.1. Creating a session

~~~http
POST /v1/uploads HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: upload-invoice-2026-118

{
  "fileName": "invoice-118.pdf",
  "contentType": "application/pdf",
  "sizeBytes": 7340032,
  "purpose": "INVOICE_ATTACHMENT"
}
~~~

After checking permissions, quota, type, and expected size, the API persists the session durably:

~~~http
HTTP/1.1 201 Created
Location: /v1/uploads/upl-8d9
Content-Type: application/json
Cache-Control: no-store

{
  "uploadId": "upl-8d9",
  "status": "INITIATED",
  "expiresAt": "2026-11-18T11:00:00Z",
  "upload": {
    "method": "PUT",
    "url": "https://storage.example.test/staging/opaque-key?signature=REDACTED",
    "expiresAt": "2026-11-18T10:15:00Z",
    "headers": {
      "Content-Type": "application/pdf"
    }
  },
  "_links": {
    "self": "/v1/uploads/upl-8d9",
    "complete": "/v1/uploads/upl-8d9/complete"
  }
}
~~~

The **session** lasts until 11:00, while the **PUT URL** expires at 10:15. Illustrative timestamps use UTC, and validity is enforced by the signer/provider.

**_links** is a custom JSON convention, not standard HAL; **complete** uses POST per contract. Signed URLs are temporary secrets: never log signature query strings in logs/metrics.

### 3.2. Transferring bytes to storage

The client uses the **exact method, URL, and signed headers** from the contract:

~~~http
PUT /staging/opaque-key?signature=... HTTP/1.1
Host: storage.example.test
Content-Type: application/pdf
Content-Length: 7340032

<binary bytes>
~~~

Depending on the provider, certain headers (Content-Type, checksum, Content-Length, or write preconditions) may be part of the signature. **Never assume having the right URL lets you alter headers.** Also never send the application access token to the storage host; the signed URL and storage policy authorize this operation.

### 3.3. Finalize and check status

~~~http
POST /v1/uploads/upl-8d9/complete HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: complete-upl-8d9

{"expectedSize":7340032,"expectedSha256":"<64 hex digits>"}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/uploads/upl-8d9
Cache-Control: no-store
Content-Type: application/json

{"uploadId":"upl-8d9","status":"VERIFYING"}
~~~

The server **does not trust** client-supplied checksums or expectedSize as proof of stored content. It checks metadata and content via storage capabilities, computes/verifies checksums at a trusted boundary, and applies scans/domain rules before transitioning to **READY**. With S3 multipart, **ETag is not always MD5**; never treat ETag as a SHA-256 checksum by assumption.

~~~http
GET /v1/uploads/upl-8d9 HTTP/1.1
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{"uploadId":"upl-8d9","status":"READY","fileId":"file-2a6"}
~~~

| Operation | Illustrative HTTP status | Meaning |
|---|---|---|
| Upload session created | **201 Created** + Location | Session resource exists |
| Finalization under verification | **202 Accepted** | File not yet published |
| Read session status | **200 OK** | Body holds INITIATED/VERIFYING/READY/EXPIRED… |
| Cancel valid session | **204 No Content** | Stops accepting new data; cleanup may run later |
| Session expired | **410 Gone** or 404 per contract | Cannot complete |
| Complete in wrong state | **409 Conflict** | Preserves valid session integrity |
| File exceeds size limit | **413 Content Too Large** | Blocked at appropriate tier; may be caught from metadata |
| Unsupported media type | **415 Unsupported Media Type** or validation error | Distinguishes JSON request from actual file type |
| Rate/quota or transient issue | **429/503** | Include Retry-After where suitable |

**201/202 does not mean the file is published.** After a timeout, retry with the **same Idempotency-Key** or query the existing session; never invent a new key automatically.

## 4. Authorization: two boundaries, two types of proof

**At the Spring API**, every create/read/renew/complete/cancel session request must authenticate the principal and check permissions by **tenant, owner, purpose, and state**. Someone authorized to attach invoices to contract X is not automatically allowed to download files from contract Y.

**At object storage**, signed URLs act as **bearer capabilities**: anyone holding an unexpired URL can perform the signed operation within storage policy limits **without needing the application's access token**. Therefore:

- Links leaked via logs, browser history, analytics, chat, or Referer headers can be replayed.
- Hard-to-guess IDs, hard-to-guess URLs, or CORS **never replace authorization**.
- Sign only the exact **method, staging object key, required headers/conditions, and short TTL**.
- Never generate presigned URLs against a public bucket or an object key built straight from a client filename.
- Every time a **new link** is issued, recheck permissions, tenant, quota, and session state.

Object keys should be server-generated without PII, such as **staging/{opaqueTenant}/{uploadId}/{attemptId}**. A filename can contain **../../secrets.pdf**; treat it as untrusted metadata and never join it into filesystem paths or storage keys.

### 4.1. Required checks per resource

| Resource/operation | Mandatory checks | Must NOT rely solely on |
|---|---|---|
| POST /uploads | Principal, tenant, role, purpose, size/quota | Client-supplied filename or tenantId |
| GET /uploads/{id} | Owner/tenant, status read permission | UUID-formatted upload ID |
| POST /uploads/{id}/complete | Owner/tenant, state, deadline, session/version | Client possessing presigned PUT |
| POST /uploads/{id}/renew | Owner/tenant, unexpired session, renew limit | Old URL having expired |
| GET /files/{id} | Current permission on business document | Permission at file creation time |
| GET /files/{id}/download | Current permission, READY state | Hard-to-guess ID or previously issued URL |

Queries must filter by **tenant_id + upload_id** and business-resource permissions. Returning 404 instead of 403 may be used to hide existence per policy.

### 4.2. Content-Type and rendering are untrusted inputs

Client-declared **Content-Type: application/pdf** does not prove bytes are PDF. Post-upload, verify format structure, scan for malware per policy, cap decompression, and optionally transform before publishing. On download:

- Consider **Content-Disposition: attachment**; sanitize/encode filenames and never echo raw filenames into headers.
- Set **X-Content-Type-Options: nosniff** wherever bytes are served, when appropriate.
- Use only the Content-Type of **verified content**; never blindly trust client-declared metadata.
- Directly viewed HTML/SVG files require an isolated/sandboxed origin and proper CSP to mitigate XSS.

Protective headers must be applied by the **storage or proxy actually serving the bytes**, not solely by the API returning JSON or redirects.

## 5. Signed URL expiration, renewal, and revocation

### 5.1. URL expiration differs from upload session expiration

| Component | Illustrative TTL | On expiration |
|---|---|---|
| **Presigned PUT** | 5–15 minutes | Cannot start new requests with the old link per storage policy |
| **Upload session** | 1 hour | Cannot renew/finalize; enters cleanup |
| **READY file** | Per document retention | Independent of signed URL TTL |

Effective URL validity can also be capped by the **signing credential, bucket policy, or provider rules**. Some storage systems check expiration **when a request begins**, meaning transfers started prior to expiry may continue running. Never use URL expiry as proof that bytes are no longer being written. Use absolute UTC timestamps with clock-skew buffer; clients cannot extend signatures themselves.

### 5.2. Renewing through the authenticated API

~~~http
POST /v1/uploads/upl-8d9/renew HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json

{}
~~~

The server issues a new URL only if the session is still **INITIATED**, unexpired, the caller retains permission, and the renewal limit has not been exceeded. The new URL targets only that session's exact staging object/part and **never extends the session deadline indefinitely**. The response can be 200 with the new URL/expiry and **Cache-Control: no-store**.

Issuing a new URL **does not automatically revoke the old link**. Early invalidation relies on provider-specific mechanisms like rotating credentials or policies, whose blast radius and propagation delay must be understood. By default, rely on **short TTLs, isolated staging, pre-publication verification**, and never granting clients PUT permission on final keys.

### 5.3. Preventing overwrites while links remain valid

A presigned PUT can often **be replayed**; if storage permits overwriting the same key, a client or holder of a leaked URL could alter staging **after server HEAD/scan but before publication** (a TOCTOU race). Defenses:

1. Issue a unique key per **upload attempt**, using write-once conditions if supported by the provider.
2. At finalization, pin an **immutable object version/snapshot**, verified size, and trusted checksum.
3. Scan and copy that exact version to a **separate final key without client write permissions**.
4. Commit READY only once the final copy is verified; READY files never reference mutable staging.
5. Clean up staging independently, including late uploads arriving via old URLs.

**A multipart object's ETag must never be assumed to be MD5/SHA-256.** Verify checksums via provider-supported mechanisms or compute them in a trusted, resource-bounded process.

### 5.4. Downloading after permission checks

~~~http
GET /v1/files/file-2a6/download HTTP/1.1
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 303 See Other
Location: https://storage.example.test/private/final-object?signature=REDACTED
Cache-Control: no-store
Referrer-Policy: no-referrer
~~~

This is a redirect approach; the API could also return the URL in JSON or proxy-stream. Signed GETs must constrain **object/version, method, and TTL**. A recipient can normally reuse a link until it expires, even if app permissions change afterward. When instant revocation or **per-Range-request** authorization is needed, consider authenticated proxy downloads or tested provider revocation mechanisms.

**`no-store` on 303 does not propagate to the storage response**: configure cache and Content-Disposition headers where bytes are served. Large downloads may need **Range/206/416**; pay attention to which headers are bound into the signature.

## 6. Durable state and safe finalization

~~~mermaid
stateDiagram-v2
    [*] --> INITIATED: Create session
    INITIATED --> VERIFYING: Valid complete
    VERIFYING --> READY: Verify + scan + publish
    VERIFYING --> REJECTED: Content failed checks
    INITIATED --> CANCELLED: Client cancels
    INITIATED --> EXPIRED: Deadline
    VERIFYING --> FAILED: Permanent failure
    CANCELLED --> CLEANING
    EXPIRED --> CLEANING
    REJECTED --> CLEANING
    FAILED --> CLEANING
    CLEANING --> CLEANED: Delete temporary data
    READY --> [*]
    CLEANED --> [*]
~~~

State lives in the **DB**, not just RAM. With direct uploads, the backend may not know precisely when PUT started, so the session stays **INITIATED** until complete. Never trust a client-supplied **uploaded=true** boolean to jump straight to READY.

Core metadata:

~~~text
uploads(
  upload_id, tenant_id, owner_id, purpose, idempotency_key,
  staging_key, multipart_upload_id, declared_size, declared_type,
  expected_hash, status, expires_at, state_version,
  lease_owner, lease_until, final_key, file_id,
  quota_reservation_id, created_at, updated_at
)
UNIQUE (tenant_id, purpose, idempotency_key)
~~~

The unique constraint blocks two concurrent POSTs with the same key. When a key already exists, compare a **canonicalized request fingerprint** (purpose, size, type, target, checksum…) before returning the existing session; a matching key with a different payload returns 409. Scope may also need operation/user depending on requirements; never widen access via a client-guessed key.

### 6.1. Race: complete and cleanup arriving right at expiry

These two transitions must compete via **atomic conditional updates**, never separate SELECT-then-UPDATE logic:

~~~sql
-- Complete may transition only while the session is unexpired.
UPDATE uploads
SET status = 'VERIFYING', state_version = state_version + 1
WHERE upload_id = :id AND tenant_id = :tenant
  AND status = 'INITIATED' AND expires_at > now();
~~~

~~~sql
-- Sweeper may claim only unfinalized expired sessions.
UPDATE uploads
SET status = 'EXPIRED', state_version = state_version + 1
WHERE upload_id = :id
  AND status = 'INITIATED' AND expires_at <= now();
~~~

If affected row count is 0, re-read state and respond per contract. **Never delete objects before winning cleanup ownership**; similarly, block stale finalizer workers from marking READY after the session shifted to REJECTED/CLEANING. Workers need leases/fencing tokens or compare-and-set on state version.

### 6.2. DB and storage lack a shared transaction

A durable publication workflow:

1. Transition DB to VERIFYING and write an outbox event (or let scanner poll).
2. Worker inspects exact staging copy, scans, and copies to an **immutable final key**.
3. Commit READY metadata including file ID, owner/tenant, key/version, and checksum; allow downloads only after this commit.
4. If copy succeeds but DB commit fails, reconciliation detects the **orphaned final object**; if DB stays VERIFYING after a crash, the worker can resume idempotently.

Because storage copies and DB commits **are not atomic**, design durable checkpoints/states and cleanup for both failure directions. Never hold DB transactions open while streaming gigabytes or scanning files.

## 7. Cleaning up incomplete files: sweeper + storage lifecycle

Clients close tabs, lose power, or never call complete. Periodic garbage collection (*sweeper*) is a core design component, not manual cleanup after disks fill up.

**Recommended process:**

1. Scanner finds **INITIATED sessions past expires_at**; uses compare-and-set to transition to **EXPIRED/CLEANING** and acquire a worker lease.
2. Block new renewals/completions for claimed sessions. Wait a **grace period** sufficient for PUTs started near the deadline, based on SLAs and provider behavior.
3. List staging object versions/parts belonging to the session, **abort incomplete multipart uploads**, and delete staging objects by stored key/version.
4. Persist cleanup progress durably; on provider timeout, **retry idempotently** rather than marking CLEANED prematurely.
5. Once temporary data release is confirmed per policy, update to **CLEANED**, release quota reservations, and retain tombstone metadata long enough to block accidental recreation on retry.
6. An independent scanner audits **staging orphans** and **final object orphans** against DB/manifests to catch crashes between storage and DB.

Never assume sending DELETE means the object is gone: the call can time out after or before deletion. **Repeating deletes on the exact key/version** is typically safe if supported by provider/contract; never wipe keys using overly broad prefixes that could delete READY files.

### 7.1. Two complementary cleanup mechanisms

| Mechanism | Role | Limitations |
|---|---|---|
| **Application sweeper** | Understands owner, session status, quota, uploadId, leases; makes business decisions | Can pause if DB/workers go down |
| **Object storage lifecycle** | Deletes aged staging objects, aborts incomplete multipart uploads by age | Unaware of business transactions/statuses |
| **Reconciliation job** | Compares DB manifests with actual objects/parts to detect orphans | Must protect list/delete permissions and control scan costs |

Set storage lifecycle rules **past valid session duration + grace buffer** so active uploads never lose parts. Providers may measure multipart age from **upload initiation**, which differs from signed URL refresh time; configure lifecycle against absolute total session duration, not individual link TTLs.

### 7.2. Preventing races between cleanup and late client PUTs

Even after the sweeper deletes a staging key, a PUT started before URL expiration can finish **after cleanup runs** and recreate the object. Do not delete once and assume staging stays clean:

- **READY never points into staging**; final keys are strictly backend-controlled.
- Keep session tombstones and **re-run sweeper/lifecycle** past the late-upload window.
- Where supported by the provider, use write conditions/versioning/policies to curb late writes.
- Separate staging and final prefixes, and restrict cleanup worker DeleteObject permissions to the staging prefix and proper identity.

Metrics to track: **orphan bytes, open multipart upload count, incomplete job age, cleanup errors/retries, unreleased quota**. The goal is not just "delete everything," but **never delete the wrong file and recover cleanly after restarts**.

## 8. Multipart/resumable: incomplete parts require dedicated management

For multi-GB files, providers may support multipart:

~~~text
POST /v1/uploads (metadata, auth, idempotency key)
  -> server creates session and storage multipart upload ID
  -> issues signed URLs for specific partNumbers
PUT part 1, PUT part 2, ... directly to storage
POST /v1/uploads/{id}/complete (client reports sent parts)
  -> server cross-checks part list/size/checksums
  -> provider completes multipart; server verifies/scans/publishes
~~~

The **storage multipart upload ID** must also be durably stored in metadata. If a client uploaded 20/30 parts before dropping offline, the server can re-sign URLs for missing parts after verifying permissions and active session state. Never create a brand-new multipart upload for the same logical session on every client refresh.

If the client cancels mid-way, invoke the provider's **abort multipart upload** API and run repeated cleanup per policy. Some providers may leave *in-flight* parts running during abort, making re-sweeps/lifecycle essential. **Part ETags** are typically needed for completing multipart, yet do not replace security-meaningful whole-file checksums.

Never trust the client's part list unconditionally: the server verifies **part numbers, checksums, ordering, total size, completeness, and session status** before calling complete. Provider completion can time out after assembling the object; **HEAD/query status** to reconcile before starting another upload.

## 9. Java/Spring Boot: session management API without transferring all bytes

Example using **Spring Boot 3 / Java 17** with provider-independent interfaces. The controller defines the HTTP contract; transactions, storage signing, scanning, leases, and authorization must be implemented in the service layer.

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;
import java.net.URI;
import java.time.Instant;
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

record NewUpload(
        @NotBlank String fileName,
        @NotBlank String contentType,
        @Positive long sizeBytes,
        @NotBlank String purpose) {}
record PutLink(URI url, Instant expiresAt,
        Map<String, String> requiredHeaders) {}
record UploadView(String uploadId, String status,
        Instant expiresAt, PutLink uploadLink, String fileId) {}
record CompleteUpload(@NotBlank String expectedSha256) {}

interface UploadWorkflow {
    UploadView create(Authentication user, String key, NewUpload request);
    UploadView get(Authentication user, String uploadId);
    PutLink renew(Authentication user, String uploadId);
    UploadView complete(Authentication user, String uploadId,
            CompleteUpload request);
    void cancel(Authentication user, String uploadId);
    URI issueSignedDownload(Authentication user, String fileId);
}

@RestController
@RequestMapping("/v1")
class UploadController {
    private final UploadWorkflow workflow;

    UploadController(UploadWorkflow workflow) {
        this.workflow = workflow;
    }

    @PostMapping("/uploads")
    ResponseEntity<UploadView> create(
            @Valid @RequestBody NewUpload request,
            @RequestHeader("Idempotency-Key") String key,
            Authentication user) {
        UploadView view = workflow.create(user, key, request);
        return ResponseEntity.created(
                URI.create("/v1/uploads/" + view.uploadId()))
                .cacheControl(CacheControl.noStore()).body(view);
    }

    @GetMapping("/uploads/{id}")
    ResponseEntity<UploadView> get(
            @PathVariable String id, Authentication user) {
        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(workflow.get(user, id));
    }

    @PostMapping("/uploads/{id}/renew")
    ResponseEntity<PutLink> renew(
            @PathVariable String id, Authentication user) {
        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(workflow.renew(user, id));
    }

    @PostMapping("/uploads/{id}/complete")
    ResponseEntity<UploadView> complete(
            @PathVariable String id,
            @Valid @RequestBody CompleteUpload request,
            Authentication user) {
        UploadView view = workflow.complete(user, id, request);
        HttpStatus code = "READY".equals(view.status())
                ? HttpStatus.OK : HttpStatus.ACCEPTED;
        return ResponseEntity.status(code)
                .location(URI.create("/v1/uploads/" + id))
                .cacheControl(CacheControl.noStore()).body(view);
    }

    @DeleteMapping("/uploads/{id}")
    ResponseEntity<Void> cancel(
            @PathVariable String id, Authentication user) {
        workflow.cancel(user, id);
        return ResponseEntity.noContent()
                .cacheControl(CacheControl.noStore()).build();
    }

    @GetMapping("/files/{id}/download")
    ResponseEntity<Void> download(
            @PathVariable String id, Authentication user) {
        URI signedGet = workflow.issueSignedDownload(user, id);
        return ResponseEntity.status(HttpStatus.SEE_OTHER)
                .location(signedGet)
                .cacheControl(CacheControl.noStore())
                .header("Referrer-Policy", "no-referrer").build();
    }
}
~~~

**Conditions UploadWorkflow must enforce:**

- **create:** check permissions/quota; payload fingerprint, UNIQUE key, and DB transaction. Retries with same key/payload return **same uploadId**. The illustrative controller always returns 201 even on replay; APIs may return 200 if specified by contract.
- **get/renew/complete/cancel:** extract tenant from Authentication, query within authorized scope; never issue new URLs for READY/CANCELLED/EXPIRED sessions.
- **complete:** use compare-and-set; verify/scan/publish asynchronously; duplicate requests never create a second READY file.
- **issueSignedDownload:** check current permissions, READY state, object/version, TTL; never log signed URLs.
- **Worker:** short DB transactions; storage copies/scans checkpointed separately, with retries and crash recovery.

This is a code template, **not standalone runnable**: it needs service implementations, DB, storage SDK, Spring Security/Validation, and error handlers. Production REST APIs should return **Problem Details** with stable application codes. If transferring files via Spring **MultipartFile**, enforce size limits, timeouts, and streaming—never load large files into the heap.

## 10. Test matrix and fault injection

| Scenario | Passing evidence |
|---|---|
| Two concurrent POSTs with same key/payload | Only one session/quota reservation |
| Existing key, differing payload | 409, original session untouched |
| Tenant B guesses Tenant A's uploadId/fileId | Cannot read, renew, complete, or download |
| Presigned PUT leaked while still valid | Writes only to signed staging key/method, cannot read final |
| Signed URL expired | No new PUT accepted; renew works only through authenticated API |
| Late PUT arrives after cancel/expiry | Never published; sweeper cleans up late object |
| Complete and sweeper race simultaneously | Only one state transition wins |
| Worker crashes after copy before READY commit | Reconciliation neither mis-publishes nor leaves final orphan |
| Incomplete multipart, storage/broker restarts | Resumes/aborts exact upload ID; orphan parts cleaned |
| Spoofed PDF / malware / size mismatch | REJECTED, no READY download |
| Permissions revoked after signed GET issued | API issues no new links; old link lives only within published TTL |
| Cleanup times out or runs twice | Safely retried, never deletes READY files, releases quota |

Spring MockMvc tests verify status/Location/authorization, yet **cannot prove crash recovery** without a fault-injecting storage stub or real staging environment. Specifically drop connections **after PUT succeeds** and crash workers **between copy and DB commit**.

## 11. Practical exercise

A recruiting system accepts applicant files up to **5 GB**, supporting **300 concurrent upload sessions**. Sessions last 2 hours, PUT links live 10 minutes, and files become downloadable only after scanning. A client loses connectivity at part 8/12 and may retry after an app restart.

Design: **(1)** POST/GET/renew/complete/download contract; **(2)** state table and unique key preventing duplicates; **(3)** per-user/tenant permissions; **(4)** cleanup leases and storage lifecycle; **(5)** overwrite-proof scan/publish pipeline; **(6)** six critical failure tests.

**Hint:** persist multipartUploadId and part/checksum lists durably, re-sign URLs for missing parts while the session is valid, and never treat a signed URL as proof of ownership. At complete, verify the snapshot before moving to VERIFYING; mark READY only after scanning. The sweeper marks expired via compare-and-set before aborting parts; add lifecycle rules to catch orphans.

## 12. Checklist and references

- [ ] Auth/tenant/owner checked on every metadata operation and before issuing links.
- [ ] Signed URLs scoped by method/key/TTL; staging separated from final; never log signatures.
- [ ] Finalize verifies size/checksum/scan on a stable object version.
- [ ] Session, multipart ID, lease, quota, and outcomes stored durably.
- [ ] Competing complete/cleanup operations are atomic; sweeper, lifecycle, and reconciliation exist.
- [ ] Tests cover cross-tenant access, expired links, races, restarts, and late uploads.

References: **RFC 9110 HTTP Semantics** (201/202/303, Range), https://www.rfc-editor.org/rfc/rfc9110.html; **RFC 9457 Problem Details**, https://www.rfc-editor.org/rfc/rfc9457.html; **OWASP File Upload Cheat Sheet**, https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html; **Spring MVC Multipart**, https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-servlet/multipart.html; and URL-signing and multipart-abort documentation of the **object storage provider in use**.

**Conclusion:** signed URLs alone are not enough to protect large files. Enforce authorization before issuing links, separate link TTL from session TTL, verify before publishing, and clean up incomplete uploads after crashes. **Authorization, durable state, and race-safe cleanup** determine the correctness of a file-management REST API.
