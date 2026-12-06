# Streaming Upload and Download with Access and Size Controls

> **Chapter:** Integrated Exercises  
> **Module:** **INTEGRATION_API_REST** — designing REST APIs around resources, URIs, HTTP methods and statuses, and clear data contracts; practicing pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and testing with Java/Spring or equivalent stacks.
>
> **Mission:** Build an API that receives files **as a stream** (streaming upload), writes them to an unpublished private area, enforces size and access controls, and supports **streaming downloads** without loading the whole file onto the heap. You must prove that a user from another tenant cannot download a file by guessing its ID, oversized files are halted mid-stream, and failures leave no stray temp files or inconsistent metadata.

## 1. Practice Context and Deliverables

An e-commerce platform needs to store order attachments: invoices, certificates, or files uploaded by internal staff. Assume each account belongs to a tenant, each file has an owner, and users may only access files within tenants they are authorized for.

Requirements flow:

```mermaid
flowchart LR
    C[Client] -->|POST bytes| A[REST API]
    A --> AU[AuthN + tenant/object AuthZ]
    AU --> Q[Admission + quota]
    Q --> B[Bounded stream copy]
    B --> T[(Private staging)]
    T --> V[Validation / malware scan]
    V --> O[(Immutable object storage)]
    O --> M[(Metadata READY)]
    C -->|GET file ID| D[AuthZ + metadata lookup]
    D --> S[Streaming response]
    O --> S
    S --> C
```

This exercise model uses Spring Boot 3, Java 17+, Spring MVC/Servlet, and a private filesystem to clearly expose stream handling. In production, the filesystem can be replaced with object storage while keeping **authorization, quotas, actual-byte enforcement, lifecycle, and the API contract**.

### 1.1. Competencies to Achieve

After this exercise, learners will be able to:

1. Distinguish streaming from buffering the whole request via `byte[]` or `MultipartFile.getBytes()`; explain multipart parser limitations.
2. Design the HTTP contract for file creation, metadata reads, downloads, `401`/`403`/`404`/`413`/`415`/`429`/`503` errors, and interrupted uploads.
3. Enforce limits on **actually read bytes** instead of trusting `Content-Length`; compute checksums while writing, clean up staging on failure, and bound durations, concurrent uploads, and tenant storage.
4. Verify the authenticated principal and tenant/owner **before emitting bytes**; never rely on client-supplied IDs, filenames, or paths as access control.
5. Produce a `StreamingResponseBody`/binary response with accurate `Content-Type`, `Content-Length` (when guaranteed), `Content-Disposition`, and `X-Content-Type-Options`.
6. Write tests proving 0-byte rejection, exact-limit acceptance, over-limit rejection without declared size, cross-tenant isolation, mid-download file removal, and error cleanup.
7. Explain metadata ↔ blob consistency, retry idempotency, large-file/Range downloads, observability, and real resource limits.

### 1.2. Illustrative Policy

These thresholds are **for learning design**, not universal defaults:

| Rule | Example value | Meaning |
|---|---|---|
| Maximum file size | 16 MiB = 16,777,216 bytes | Reject on byte 16,777,217 regardless of headers. |
| Concurrent uploads per tenant | 3 | Prevent one tenant from monopolizing I/O and temp disk. |
| Concurrent download streams per instance | 32 | Protect file descriptors, bandwidth, and async executor. |
| Storage quota per tenant | 512 MiB | Includes in-flight/quarantined uploads and stored files. |
| Maximum upload duration | 60 seconds | Stop slow clients from holding requests indefinitely. |
| Maximum download duration | Per SLA, e.g., 120 seconds | Abort/clean up when clients read too slowly. |
| Failed/hung staging retention | Controlled TTL, e.g., 1 hour | Clean up orphan files after crashes. |
| Sample API content type | `application/octet-stream` | Files download as attachments, never rendered inline. |
| Permissions | `files.write`, `files.read`, tenant/owner check | Scopes do not replace per-file authorization. |

This reference model **does not itself implement** antivirus scanning or distributed quota persistence. Adapter integration points are highlighted; never mark `READY` before mandatory content inspection runs.

## 2. Constraints and Threat Model

### 2.1. Why Are Upload/Download Surfaces High-Risk?

| Threat | Attack / failure behavior | Required control |
|---|---|---|
| **Excessive upload** | Sending a body without `Content-Length`, streaming past 16 MiB. | Count actual bytes in stream + cap at gateway/container. |
| **Memory exhaustion** | Controller uses `@RequestBody byte[]` or calls `getBytes()` on large files. | Copy using a fixed buffer, stream end-to-end, and cap concurrency. |
| **Slow upload / slow download** | Client drips/reads a few bytes per second, tying up sockets/workers. | Deadlines, idle timeouts, bandwidth and in-flight caps. |
| **Path traversal** | Filename `../../secrets.txt` or client-chosen paths. | Server generates random IDs/keys; never join raw filenames into paths. |
| **Symlink/path race** | File on disk swapped with a symlink or altered in place. | Private directory, OS permissions, immutable blobs, no untrusted writes. |
| **IDOR / BOLA** | Guessing another tenant's `fileId` and calling GET. | Look up by ID **and** tenant/owner from security context. |
| **Malware / active content** | Uploading HTML/script/ZIP bombs disguised as `image/png`. | Quarantine, allowlists, sniffing/scanning, decode limits, attachment downloads. |
| **Quota bypass** | Splitting 1 GiB into parallel 10 MiB uploads/retries. | **Atomic** per-tenant reservation and total usage quota. |
| **TOCTOU / orphans** | Blob moved while DB isn't `READY`, or vice versa. | State machine, publication order, reconciler, and TTL cleanup. |
| **Replay / duplicate** | POST times out after commit; client retries and creates a second blob. | Idempotency key or durable stateful upload sessions. |
| **Leak over HTTP** | Sensitive files rendered inline or cached in shared proxies. | `Content-Disposition: attachment`, `nosniff`, `Cache-Control: no-store`. |
| **Broken download** | File disappears mid-stream after server already sent `200`. | Immutable storage, leases/lifecycle, checksums, logs, and alerts. |
| **Credential leak** | Logging raw bearer tokens, signed URLs, or file contents. | Structured logs containing only policy-safe routes, statuses, and IDs. |

### 2.2. Streaming in the App Does Not Mean Zero Buffering Everywhere

```text
Browser/File
    -> CDN / WAF / ingress
    -> Servlet connector / filters
    -> Controller InputStream
    -> staging storage
```

Having the controller read `request.getInputStream()` in chunks **does not guarantee** the gateway/ingress streamed the body end-to-end: proxies may buffer or spool bodies to disk before forwarding to the application. Enforce size limits and timeouts across **gateway, HTTP container, and copy loop**.

With `multipart/form-data`, Spring MVC/Servlet multipart parsers may already spool parts to disk before the controller receives `MultipartFile`. Calling `MultipartFile.getInputStream()` avoids `getBytes()` in the controller, **but it is not end-to-end streaming ahead of the parser**. This exercise chooses a **raw `application/octet-stream` body** to demonstrate direct stream consumption.

## 3. Proposed HTTP Contract

The API comprises three resources/operations:

| Operation | Request | Normal response | Notes |
|---|---|---|---|
| Create file | `POST /v1/files`, binary body, `Content-Type: application/octet-stream` | `201 Created` + `Location` + JSON metadata | Server generates ID; unpublished until scan/quota pass. |
| Read metadata | `GET /v1/files/{id}` | `200 OK` + JSON metadata | Enforces tenant/owner and read permission. |
| Download | `GET /v1/files/{id}/content` | `200 OK` + binary stream | Attachment response; never buffers full file. |

The core exercise does not require `DELETE` or `Range`; those are extensions with their own test criteria—never advertise support if unimplemented.

### 3.1. Successful Upload

```http
POST /v1/files HTTP/1.1
Host: api.example.test
Authorization: Bearer <trusted-access-token>
Content-Type: application/octet-stream
Accept: application/json
Content-Length: 1048576

<1 MiB raw bytes>
```

```http
HTTP/1.1 201 Created
Location: /v1/files/f8d85389-0a9e-4bb2-ab21-3cce02ba73c1
Content-Type: application/json
Cache-Control: no-store

{
  "id": "f8d85389-0a9e-4bb2-ab21-3cce02ba73c1",
  "state": "READY",
  "sizeBytes": 1048576,
  "sha256": "3e7cae8a...example-truncated"
}
```

The truncated SHA-256 string above is **not a complete valid digest**; real implementations must return the full 64-character hex string computed from actual bytes. If content scanning runs asynchronously, never fake `READY`: return `202 Accepted` with a `SCANNING/QUARANTINED` status resource and allow downloads only once `READY`.

### 3.2. Successful Download

```http
GET /v1/files/f8d85389-0a9e-4bb2-ab21-3cce02ba73c1/content HTTP/1.1
Authorization: Bearer <trusted-access-token>
Accept: application/octet-stream
```

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 1048576
Content-Disposition: attachment; filename="download-f8d85389.bin"
X-Content-Type-Options: nosniff
Cache-Control: no-store

<1 MiB raw bytes>
```

`Content-Length` must come from verified metadata for an **immutable** stored object. If actual size mismatches or the file vanishes after the response starts, you cannot rewind to send JSON `404`/`500`; close the stream, log the incident, and let clients detect incomplete downloads via size/checksum.

### 3.3. HTTP Error Matrix and Client Reactions

| Scenario | HTTP status | Proper reaction |
|---|---|---|
| Missing/invalid token | `401 Unauthorized` | Obtain/refresh valid credentials; never write files before auth. |
| Valid token lacking `files.write`/`files.read` | `403 Forbidden` | Stop or request permission; do not retry forever. |
| File missing or belongs to another tenant | `404 Not Found` per concealment policy | Never leak owner/tenant, including via timing or client logs. |
| JSON/multipart sent to binary-only endpoint | `415 Unsupported Media Type` | Use the right protocol or a separate multipart route. |
| File exceeds 16 MiB | `413 Content Too Large` | Shrink/split using a supported upload protocol. |
| 0-byte body (exercise policy) | `400 Bad Request` | Choose a non-empty file; do not store empty objects. |
| Tenant exceeds concurrent uploads/quota | `429 Too Many Requests` or `403`/`409` per quota contract | Do not split files to evade quota; wait or free space. |
| Server out of stream slots/temp storage | `503 Service Unavailable` | Bounded backoff; do not start uploads without capacity. |
| Client aborts connection mid-upload | May receive no response | Server cleans up and records metrics; client checks state before retrying. |
| Upload succeeded but client timed out before `201` | State **unknown** to client | Use idempotency/sessions; never blindly fire a fresh POST. |
| Scan fails or file quarantined | `422`/`409` or job state per contract | Disallow downloads until `READY`. |

`413` may be returned by the gateway before reaching the application; `@RestControllerAdvice` does not intercept errors raised outside Spring MVC. For caller-quota `429` and capacity `503`, `Retry-After` may be returned per policy. Choices among `400`/`409`/`422` depend on business design; document them in OpenAPI and test them.

## 4. Decoupled Metadata and Blob Architecture

A file storage system needs two parts:

- **Metadata** in the DB: `id` (UUID), `tenant_id`, `owner_subject`, `state`, `size_bytes`, `sha256`, `storage_key`, `created_at`, `expires_at`/`deleted_at`, scan result, and quota state.
- **Blob** on filesystem/object storage under a **server-generated key**, never a client-supplied filename.

Example:

```text
/private-files/
  staging/
    4da1a4a9-b5a4-4a3d-9723-5e0fc3cfb572.part
  objects/
    4da1a4a9-b5a4-4a3d-9723-5e0fc3cfb572.bin
```

This directory **must never reside under `static/`, `public/`, a reverse proxy document root, or any directly browsable path**. The OS should restrict read/write permissions to the app service account; container volumes, backups, and secrets/configs must not share the same area.

### 4.1. Basic State Machine

```mermaid
stateDiagram-v2
    [*] --> RESERVED: AuthZ + quota atomically reserved
    RESERVED --> UPLOADING: Start byte stream
    UPLOADING --> STAGED: Size + checksum complete
    UPLOADING --> FAILED: Oversize / disconnect / timeout
    STAGED --> SCANNING: Content validation
    SCANNING --> REJECTED: Invalid / malware
    SCANNING --> READY: Publish immutable blob + metadata
    READY --> DELETING: Authorized delete / retention
    DELETING --> DELETED: Storage + metadata reconciled
    FAILED --> [*]: Cleanup
    REJECTED --> [*]: Quarantine retention + cleanup
    DELETED --> [*]: Audit/TTL cleanup
```

Only `READY` files may be downloaded. If publication crashes partway, files may sit in `staging` or `objects` while the DB is not `READY`; a **reconciliation job** must detect orphans/hung records and either finish processing or safely delete them.

### 4.2. Consistency Is Not a Simple Single Transaction

You cannot open a DB transaction and expect `Files.move` or an object-storage write to roll back with the DB. A recoverable sequence is:

1. Authenticate/authorize, place an atomic quota **reservation**, and insert a DB ID.
2. Stream into staging while computing checksum/size.
3. Verify content and run scanning/quarantine per policy.
4. Move to a server-managed immutable object/key (atomically within the same filesystem where possible).
5. Transition metadata to `READY` via conditional update/optimistic lock.
6. Settle quota to actual bytes and emit audit/events; clean up by TTL if any step fails mid-way.

Never return `201 READY` before steps 4–5 are durably committed per contract. If object storage is eventually consistent or multi-step, implement retries/reconciliation/idempotency and prevent clients from accessing uninspected objects.

## 5. Spring Boot: Minimal Configuration for the Exercise

### 5.1. Dependencies

Example using Java 17+, Spring Boot 3.x with MVC, Security, and Validation:

```kotlin
// build.gradle.kts (illustrative dependency declarations; versions from Boot BOM)
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    implementation("org.springframework.boot:spring-boot-starter-validation")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

For real tokens, configure a trusted issuer/JWKS and validate audience and scopes. MockMvc tests can use `jwt()` to simulate `Authentication` for authorization cases; it **does not prove** JWT signatures/issuer/audience are verified in real runtime.

### 5.2. Reference Configuration

```yaml
# application.yml
app:
  files:
    root: /var/lib/orders-private-files
    max-bytes: 16777216

spring:
  servlet:
    multipart:
      max-file-size: 16MB
      max-request-size: 18MB

# Illustrative when integrating the resource server:
# spring.security.oauth2.resourceserver.jwt.issuer-uri: ...
```

**Important note:** `spring.servlet.multipart.*` applies only to the **multipart parser**, not this exercise's raw `application/octet-stream`. Raw uploads need byte caps at the gateway/connector and inside the application copy loop. Tenant quotas and total temp bytes must live in the service/database or infrastructure, not just multipart settings.

An ingress can cap request bodies, idle timeouts, concurrent connections, and bandwidth. Ingress limits should align tightly with the protocol, adding framing overhead if multipart is used. Reverse proxies may spool bodies before the controller; verify your actual deployment path.

## 6. Streaming Upload: Reading `InputStream` and Bounding Actual Bytes

### 6.1. Why Not `@RequestBody byte[]`?

Risky pattern:

```java
@PostMapping("/v1/files")
void bad(@RequestBody byte[] allBytes) {
    fileRepository.save(allBytes); // Allocates the entire body on the heap.
}
```

Reading the entire body causes RAM usage to scale with file size × concurrent requests, before even counting converter copies or object graphs. When clients omit `Content-Length` or stream slowly, the whole instance can run out of memory or worker threads.

For raw binary, use `HttpServletRequest.getInputStream()` and copy with a fixed buffer. Check the **cumulative byte limit** on every read before writing.

### 6.2. Bounded Copy Helper with Checksum and Cleanup

This primitive is Spring-independent and easy to unit-test. It **does not** authenticate principals, pick paths, scan for viruses, or enforce tenant quotas; the service must invoke those steps. Put the result record in `CopyResult.java` so other packages can access it:

```java
package example.files.storage;

public record CopyResult(long sizeBytes, String sha256) {}
```

Contents of `BoundedFileCopy.java`:

```java
package example.files.storage;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class BoundedFileCopy {
    private BoundedFileCopy() {}

    public static CopyResult copy(InputStream source, Path destination,
                                  long maxBytes) throws IOException {
        if (maxBytes < 1) throw new IllegalArgumentException("maxBytes");

        final MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }

        boolean createdByUs = false;
        long total = 0L;
        byte[] buffer = new byte[64 * 1024];

        try (OutputStream target = Files.newOutputStream(
                destination,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE)) {
            createdByUs = true;
            int n;
            while ((n = source.read(buffer)) != -1) {
                if (n == 0) continue;

                // Subtraction avoids long overflow; NEVER write past cap.
                if (n > maxBytes - total) {
                    throw new UploadTooLargeException();
                }
                target.write(buffer, 0, n);
                digest.update(buffer, 0, n);
                total += n;
            }
            if (total == 0) {
                throw new EmptyUploadException();
            }
        } catch (IOException | RuntimeException ex) {
            // If CREATE_NEW failed because file existed, do not delete it.
            if (createdByUs) {
                try {
                    Files.deleteIfExists(destination);
                } catch (IOException cleanupFailure) {
                    ex.addSuppressed(cleanupFailure);
                }
            }
            throw ex;
        }

        return new CopyResult(
            total, HexFormat.of().formatHex(digest.digest()));
    }
}
```

Two domain exceptions (put each public type in its own Java file if used across packages):

```java
package example.files.storage;

public final class UploadTooLargeException extends RuntimeException {
    public UploadTooLargeException() {
        super("upload_limit_exceeded");
    }
}
```

```java
package example.files.storage;

public final class EmptyUploadException extends RuntimeException {
    public EmptyUploadException() {
        super("empty_upload");
    }
}
```

**Key points to explain:**

- The 64 KiB buffer is independent of total file size; a 16 MiB stream never allocates a 16 MiB buffer.
- `source.read(...)` counts actual bytes arriving past proxies/containers; `Content-Length` only enables early rejection when reliable, never replacing stream counting.
- `n > maxBytes - total` prevents `long` overflow during addition and halts **before writing** an over-limit chunk.
- `MessageDigest` updates inline during writing instead of re-reading the file just to compute SHA-256.
- `CREATE_NEW` refuses to overwrite an existing file. Cleanup **deletes the target only if this call created it**, avoiding deleting another request's file.
- `copy` does not close `source` because the Servlet/controller manages the request stream lifecycle. The example only closes the output file. **In production, ensure the input stream is properly released at the ingestion layer when the framework completes/aborts the request.**
- If the OS crashes mid-write, temp files can remain; a reconciler/TTL cleanup is mandatory. For strict durability, configure flush/fsync and appropriate filesystem/object-storage semantics.
- `SHA-256` detects modification/corruption; **it does not prove a file is benign** and does not replace digital signatures or TLS.

### 6.3. Should You Trust `Content-Length`?

No. A client may use `Transfer-Encoding: chunked` with no declared total length, or a proxy may re-frame the body. Even when present, the header states **declared bytes**, not guaranteed actual bytes read and written. You can perform an early check:

```java
long declared = request.getContentLengthLong();
if (declared > MAX_BYTES) {
    throw new UploadTooLargeException();
}
```

Then **still** invoke `BoundedFileCopy.copy(...)`. If the declared length is smaller than actual bytes, HTTP parsers/gateways may reject the framing or truncate; your code must not rely on the header always being truthful. Also reject unsupported `Content-Encoding` (e.g., gzip) when the API expects raw bytes and the pipeline does not decode them.

### 6.4. Constructing Safe Paths

Never write:

```java
Path target = root.resolve(request.getHeader("X-Filename"));
```

Clients can send `../`, path separators, special filenames, or Unicode control characters. Use server-generated IDs/keys:

```java
UUID fileId = UUID.randomUUID();
Path temp = privateRoot.resolve("staging")
    .resolve(fileId.toString() + ".part");
Path finalBlob = privateRoot.resolve("objects")
    .resolve(fileId.toString() + ".bin");
```

With a securely configured private root writable only by the app account, server-generated UUIDs prevent header-based path traversal. Defend further against symlink/path replacement via OS permissions, mount isolation, and non-symlink open options where supported. **Never accept a raw `storage_key` or filesystem path over HTTP** and open it directly.

### 6.5. Orchestrator: From Stream to `READY`

A service can coordinate these interfaces (this is a **design skeleton**; DB/quota/scanner adapters must be implemented in the exercise). First, create `UploadReceipt.java` in the application package so the controller can access the return type:

```java
package example.files.application;

import java.util.UUID;

public record UploadReceipt(UUID id, long sizeBytes, String sha256) {}
```

Next is `FileUploadWorkflow.java`. The package-private interfaces below can be implemented in the **same package**, or promoted to public interfaces in separate files if adapters reside in other packages:

```java
package example.files.application;

import example.files.storage.BoundedFileCopy;
import example.files.storage.CopyResult;
import example.files.storage.UploadTooLargeException;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Path;
import java.util.UUID;
import org.springframework.security.core.Authentication;

record Actor(String subjectId, String tenantId) {}

interface VerifiedIdentity {
    Actor requireActor(Authentication authentication);
}
interface FileQuota {
    QuotaReservation reserve(Actor actor, long maxBytes);
    void settle(QuotaReservation reservation, long actualBytes);
    void release(QuotaReservation reservation);
}
interface QuotaReservation {}

interface FileRegistry {
    void insertReserved(UUID id, Actor actor);
    void markReady(UUID id, long sizeBytes, String sha256);
    void markFailed(UUID id);
    void flagReconciliation(UUID id);
}
interface ContentScanner {
    // Must check file type, policy, and malware per real requirements.
    // Fail closed if mandatory scanning is unavailable.
    void validateOrReject(Path quarantinedFile) throws IOException;
}
interface PrivateBlobStore {
    Path stagingPath(UUID id);
    void publish(UUID id) throws IOException; // atomic/immutable where possible
    void cleanup(UUID id);
}

public final class FileUploadWorkflow {
    private static final long MAX_BYTES = 16L * 1024 * 1024;
    private final VerifiedIdentity identities;
    private final FileQuota quota;
    private final FileRegistry registry;
    private final ContentScanner scanner;
    private final PrivateBlobStore blobs;

    public FileUploadWorkflow(VerifiedIdentity identities,
                              FileQuota quota,
                              FileRegistry registry,
                              ContentScanner scanner,
                              PrivateBlobStore blobs) {
        this.identities = identities;
        this.quota = quota;
        this.registry = registry;
        this.scanner = scanner;
        this.blobs = blobs;
    }

    public UploadReceipt upload(Authentication auth, InputStream input,
                                long declaredLength)
            throws IOException {
        Actor actor = identities.requireActor(auth);
        if (declaredLength > MAX_BYTES) {
            throw new UploadTooLargeException();
        }

        // reserve() must be atomic, covering active uploads +
        // staging/quarantine/READY bytes of the tenant.
        QuotaReservation reservation = quota.reserve(actor, MAX_BYTES);
        UUID id = UUID.randomUUID();
        boolean blobPublished = false;
        try {
            registry.insertReserved(id, actor);
            Path temp = blobs.stagingPath(id);
            CopyResult copy = BoundedFileCopy.copy(
                input, temp, MAX_BYTES);

            scanner.validateOrReject(temp);
            blobs.publish(id);  // immutable object under server key
            blobPublished = true;
            // Blob published -> settle quota -> mark READY.
            quota.settle(reservation, copy.sizeBytes());
            registry.markReady(id, copy.sizeBytes(), copy.sha256());
            return new UploadReceipt(
                id, copy.sizeBytes(), copy.sha256());
        } catch (IOException | RuntimeException failure) {
            if (!blobPublished) {
                // Before publish: cleanup + release per actual state.
                // Cleanup operations must be idempotent and owner-checked.
                try { blobs.cleanup(id); }
                catch (RuntimeException cleanup) {
                    failure.addSuppressed(cleanup);
                }
                try { registry.markFailed(id); }
                catch (RuntimeException cleanup) {
                    failure.addSuppressed(cleanup);
                }
                try { quota.release(reservation); }
                catch (RuntimeException cleanup) {
                    failure.addSuppressed(cleanup);
                }
            } else {
                // After publish, DB/quota may be out of sync.
                // Do not delete blob prematurely; record may already be READY.
                try { registry.flagReconciliation(id); }
                catch (RuntimeException cleanup) {
                    failure.addSuppressed(cleanup);
                }
            }
            throw failure;
        }
    }
}
```

This is a **skeleton for learners to complete**, without DB/quota/scanner/storage implementations. On failures **before publish**, the code cleans up and releases the reservation while preserving the original error and suppressed cleanup exceptions. On failures **after publish**, it flags reconciliation: if `quota.settle` committed while `markReady` failed, it must not blindly delete the blob or double-subtract quota. Adapters must be idempotent, use outbox/reconciliation, and never arbitrarily flip `READY` backward while downloads are active. Even if `publish` throws, storage may have partially moved; `cleanup` must inspect actual state. **Never treat this skeleton as an ACID transaction spanning DB and filesystem.**

**Why reserve the full `MAX_BYTES` before streaming?** When a request omits `Content-Length`, waiting until completion to check quota allows multiple concurrent uploads to exhaust disk. Reserve worst-case upfront, settle to actual bytes on success, and release on failure. The quota store must bound concurrency and update state **atomically** across replicas—never merely an `AtomicLong` in one JVM.

### 6.6. Raw Body REST Controller

```java
package example.files.api;

import example.files.application.FileUploadWorkflow;
import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;
import java.net.URI;
import org.springframework.http.*;
import org.springframework.security.core.Authentication;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/v1/files")
class FileUploadController {
    private final FileUploadWorkflow workflow;

    FileUploadController(FileUploadWorkflow workflow) {
        this.workflow = workflow;
    }

    @PostMapping(consumes = MediaType.APPLICATION_OCTET_STREAM_VALUE,
                 produces = MediaType.APPLICATION_JSON_VALUE)
    @PreAuthorize("hasAuthority('SCOPE_files.write')")
    public ResponseEntity<UploadResult> upload(
            HttpServletRequest request,
            Authentication authentication) throws IOException {

        var created = workflow.upload(
            authentication,
            request.getInputStream(),
            request.getContentLengthLong());

        UploadResult body = new UploadResult(
            created.id().toString(), "READY",
            created.sizeBytes(), created.sha256());

        return ResponseEntity.created(
                URI.create("/v1/files/" + created.id()))
            .cacheControl(CacheControl.noStore())
            .body(body);
    }
}

record UploadResult(
    String id, String state, long sizeBytes, String sha256) {}
```

**Exception/authorization path:** `@PreAuthorize` requires `@EnableMethodSecurity` and invocation through a Spring proxy. For `401/403`, Spring Security may reject before the controller runs. To prevent BOLA and enforce quotas, `FileUploadWorkflow` resolves the actor from the verified principal—never trusting `X-Tenant-Id` or body `tenantId`.

`@PostMapping(consumes=application/octet-stream)` rejects JSON/multipart with `415` before reading raw bytes. To support multipart uploads, **create a dedicated endpoint/contract** or deliberately extend the controller and test the parser; never set wildcard `consumes="*/*"` to "fix 415."

A minimal handler maps oversize and empty-body errors to appropriate HTTP statuses without exposing stack traces or storage paths:

```java
package example.files.api;

import example.files.storage.EmptyUploadException;
import example.files.storage.UploadTooLargeException;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
class FileUploadErrors {
    @ExceptionHandler(UploadTooLargeException.class)
    ResponseEntity<ProblemDetail> tooLarge(UploadTooLargeException ex) {
        var p = ProblemDetail.forStatusAndDetail(
            HttpStatusCode.valueOf(413), "File exceeds maximum size");
        return ResponseEntity.status(413)
            .cacheControl(CacheControl.noStore())
            .body(p);
    }

    @ExceptionHandler(EmptyUploadException.class)
    ResponseEntity<ProblemDetail> empty(EmptyUploadException ex) {
        var p = ProblemDetail.forStatusAndDetail(
            HttpStatus.BAD_REQUEST, "File must not be empty");
        return ResponseEntity.badRequest().body(p);
    }
}
```

Gateway-level `413` or connection aborts happen before the controller and bypass this advice. Quota, scan, and storage failures need dedicated handlers per policy; never map every `IOException` to `413`.

### 6.7. Incomplete Uploads Must Never Count as Success

Mid-stream failures:

- Client disconnects: `InputStream.read` may throw `IOException`; clean up and release quota per protocol.
- Oversize: `UploadTooLargeException`; stop reading/writing and return `413` if a response can still be sent.
- Scanner failure: never publish `READY`; return an error per policy or hold in `SCANNING` for controlled retries.
- Disk full: fail closed, return `503`/capacity error, never `201`.
- Thread interrupted/timed out: client may not receive status; track via upload ID/session if supported by protocol.

**Do not drain the rest of an oversized body merely to keep the connection alive.** The server/gateway may close the connection. Clients must expect a connection reset instead of a `413` body when the server aborts early.

## 7. Streaming Download: Check Permissions Before Emitting Bytes

### 7.1. Mandatory Authorization Path

```mermaid
flowchart TD
    G[GET /v1/files/{id}/content] --> A[Authenticated principal]
    A --> S{Scope files.read?}
    S -->|No| E403[403]
    S -->|Yes| R[Lookup metadata by ID]
    R --> X{Record READY and readable?}
    X -->|No| E404[404]
    X -->|Yes| T{Tenant + owner/ACL allowed?}
    T -->|No| H404[404 / 403 per policy]
    T -->|Yes| P[Prepared download ticket]
    P --> B[Stream immutable blob by server key]
    B --> OK[200 + binary bytes]
```

**Scope checks alone are not enough.** If tenant A has a valid token with `files.read`, that token must **never** download tenant B's file simply by guessing its ID. Preferably query metadata by `id AND tenant_id` from the authenticated identity, then enforce owner/ACL checks. When no matching record exists, consistently return `404` to avoid disclosing that another tenant's file exists.

### 7.2. Never Take Paths from the URL

Never expose `/v1/files?path=/var/private/secrets` or accept `filename` in a query and run `Files.newInputStream(filename)`. The API takes an **opaque ID**, and the repository resolves the server-owned storage key. With object storage, internal blob keys in metadata must never double as authorization tokens.

Record representing a prepared download:

```java
package example.files.application;

import java.nio.file.Path;
import java.util.UUID;

public record DownloadTicket(
    UUID fileId,
    Path immutablePath,
    long sizeBytes,
    String sha256
) {}
```

Service responsibilities:

1. Resolve actor from verified `Authentication`.
2. Query metadata with tenant/owner/ACL, verifying state `READY`, not deleted, and not expired.
3. Return `404`/`403` **before** creating `StreamingResponseBody`.
4. Issue a ticket referencing the immutable blob in the private root, never a raw user path.
5. Prevent garbage collection/retention jobs from deleting the blob while valid streams run (leases/reference counts/grace windows), or explicitly observe stream failures.

To define the extension point to implement, declare `FileReadService.java`:

```java
package example.files.application;

import org.springframework.security.core.Authentication;

public interface FileReadService {
    // Parse UUID, query (id, tenant), READY, owner/ACL and
    // resolve immutable path using server-controlled storage key.
    DownloadTicket prepareDownload(String id, Authentication actor);
}
```

### 7.3. Controller Returning `StreamingResponseBody`

Spring MVC runs `StreamingResponseBody` on an async executor. The code below streams using a fixed buffer without loading the file into memory before sending:

```java
package example.files.api;

import example.files.application.DownloadTicket;
import example.files.application.FileReadService;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import org.springframework.http.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.servlet.mvc.method.annotation.StreamingResponseBody;

@RestController
@RequestMapping("/v1/files")
class FileDownloadController {
    private final FileReadService files;

    FileDownloadController(FileReadService files) {
        this.files = files;
    }

    @GetMapping(path = "/{id}/content",
                produces = MediaType.APPLICATION_OCTET_STREAM_VALUE)
    @PreAuthorize("hasAuthority('SCOPE_files.read')")
    public ResponseEntity<StreamingResponseBody> download(
            @PathVariable String id,
            Authentication authentication) {

        // MUST complete authz/tenant/READY checks before returning 200.
        DownloadTicket ticket = files.prepareDownload(
            id, authentication);

        StreamingResponseBody stream = output -> {
            // Open inside the callback; file storage must be immutable
            // and retention must not delete during an authorized download.
            try (InputStream input = Files.newInputStream(
                    ticket.immutablePath())) {
                byte[] buf = new byte[64 * 1024];
                long sent = 0;
                int n;
                while ((n = input.read(buf)) != -1) {
                    if (n == 0) continue;
                    if (n > ticket.sizeBytes() - sent) {
                        throw new java.io.IOException(
                            "stored_blob_larger_than_metadata");
                    }
                    output.write(buf, 0, n);
                    sent += n;
                }
                if (sent != ticket.sizeBytes()) {
                    throw new java.io.IOException(
                        "stored_blob_shorter_than_metadata");
                }
                output.flush();
            }
        };

        String safeName =
            "download-" + ticket.fileId().toString() + ".bin";

        return ResponseEntity.ok()
            .contentType(MediaType.APPLICATION_OCTET_STREAM)
            .contentLength(ticket.sizeBytes())
            .header(HttpHeaders.CONTENT_DISPOSITION,
                ContentDisposition.attachment()
                    .filename(safeName, StandardCharsets.UTF_8)
                    .build().toString())
            .header("X-Content-Type-Options", "nosniff")
            .cacheControl(CacheControl.noStore())
            .body(stream);
    }
}
```

`FileReadService` is the service you implement (per the boundary interface above). In production code, configure a **bounded** async executor/bulkhead, idle/response timeouts, disconnect handling, and active-download tracking. Never hold a DB transaction open for the duration of the stream.

**Why authorize before the callback?** The callback may execute after Spring has already committed status and headers; if you defer authorization into the callback, you cannot reliably return `403`/`404` before emitting bytes. Therefore `prepareDownload` must verify permissions and `READY` first.

**Why never open files from client paths?** `ticket.immutablePath()` must originate from the private blob store and **tenant-checked** metadata, never from HTTP parameters. The controller alone cannot prove a path safe; that is the storage adapter's responsibility.

### 7.4. Race When the File Disappears After Authorization

There is a window between `prepareDownload` and the callback opening the file. If the file is deleted/moved in between, the callback may throw `NoSuchFileException` **after `200` headers are prepared**. Mitigations:

- Keep blobs immutable; soft-delete metadata first and defer physical deletion until active downloads finish or a safe grace TTL passes.
- Use download leases/reference counters or versioned object-store IDs.
- On local filesystems, you can open the handle before committing the response, provided you guarantee closing the handle if the async callback never runs or the executor rejects—never leak file descriptors.
- Emit `download.stream.failed`, bytes sent, and error codes; clients verify `Content-Length`/checksum and never treat truncated streams as valid downloads.
- Avoid re-reading huge files to recompute checksums on every GET; store checksums at upload and run periodic integrity audits as needed.

**Never try returning `ResponseEntity.status(500)` inside the callback after bytes have been written.** The HTTP response may already be committed; stop the stream, release resources, and log the failure.

### 7.5. How to Handle `Range` and `HEAD`

The core exercise only guarantees full-file `200` downloads. If a client sends `Range: bytes=100-999` and the endpoint has not implemented `206`, **never return a fake `206 Partial Content`**. The server may ignore `Range` and return the full `200` file per HTTP, while making sure API and clients document and test the behavior. When adding resume support:

- Parse and validate ranges (start/end/size) without allocating buffers sized to the range.
- Return `206 Partial Content` with accurate `Content-Range` and the exact byte slice.
- Return `416 Range Not Satisfiable` for unsatisfiable ranges with appropriate headers.
- Combine with `If-Range` and ETag/`Last-Modified` semantics to avoid splicing two different file versions.
- Enforce authorization on **every** range, `HEAD`, and conditional request.
- Restrict multi-range or complex multipart responses when unnecessary.

`HEAD` should not download the entire file only to discard the body; verify response headers mirror `GET` with zero body bytes. Spring may automatically support `HEAD` on `@GetMapping`, yet with streaming/async handlers always **test** rather than assuming every version/config avoids running the stream.

## 8. Security: Authentication, Authorization, Tenant Isolation, and Signed URLs

### 8.1. A Scope-Based Security Chain

Stateless Bearer JWT example:

```java
package example.files.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
class FileApiSecurity {
    @Bean
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/v1/files/**").authenticated()
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth -> oauth.jwt(
                Customizer.withDefaults()))
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(AbstractHttpConfigurer::disable)
            .build();
    }
}
```

**Disable CSRF only for stateless Bearer APIs that do not rely on cookies/sessions as credentials.** If browsers use cookies/SSO, configure appropriate CSRF, `SameSite`, CORS, and session rules. `@EnableMethodSecurity` activates `@PreAuthorize` on controllers, while tenant/owner authorization still lives in `FileReadService`/`FileUploadWorkflow`.

JWT resource server config must verify signature, issuer, audience, expiration, and provider-specific scope mappings. **`tenantId` from request body, query params, or self-asserted headers must never serve as an authorized identity**; extract a signed claim from a trusted issuer after verifying membership, or look up the tenant in the DB by `subject`.

### 8.2. Database Query Pattern Against IDOR

Metadata queries must include the authenticated tenant:

```sql
SELECT id, tenant_id, owner_subject, state,
       size_bytes, sha256, storage_key
FROM stored_files
WHERE id = :file_id
  AND tenant_id = :authenticated_tenant
  AND state = 'READY'
  AND deleted_at IS NULL;
```

Then check owner/ACL if required by caller role. Never write:

```java
FileRecord file = repository.findById(fileId);
return download(file); // Missing tenant/owner check!
```

Implement object-level authorization in the service; returning `404` for cross-tenant files per policy hides existence, and must be applied consistently. Server logs should still record authorization denials without echoing another tenant's owner/tenant in HTTP responses.

### 8.3. Neither Random IDs Nor Signed URLs Are Enough on Their Own

Unguessable UUIDs reduce enumeration risk, but **do not replace authorization**. If allowing direct downloads from object storage via presigned URLs:

1. Verify identity/tenant/owner in the API before issuing a short-lived URL.
2. Scope the URL strictly to the target object/version, HTTP method, and TTL—never grant bucket-wide listing.
3. Never log URLs or leak them via uncontrolled analytics/referrers; anyone holding a live URL effectively holds a bearer capability.
4. Establish revocation/expiry, antivirus/quarantine, caching, and ownership re-check policies where needed.
5. Verify provider-specific limits: presigned PUT, POST policies, and multipart uploads enforce size/checksum constraints differently; verify the object upon completion.

**Direct downloads** offload API bandwidth, yet never make downloads public or exempt from quotas.

## 9. Quotas, Timeouts, Concurrency, and Interruption Handling

### 9.1. Three Simultaneous Limits

- **Per-request:** 16 MiB file limit, declared cap at ingress and actual-byte count in stream.
- **Per-tenant:** max 3 concurrent uploads, 512 MiB total used + reserved, and user/role permissions.
- **Global capacity:** bounds on disk space, open file descriptors, active streams/downloads, network throughput, and async workers.

A single `Semaphore(3)` inside one pod fails to protect the tenant across 10 replicas (becoming 30 slots). For cluster-wide quotas, use DB transactions, atomic counters, or distributed admission control plus crash reconciliation.

### 9.2. Quotas Must Reserve Before Streaming

Suppose a tenant has 20 MiB remaining and sends two 16 MiB uploads concurrently. Checking usage **only after** copying finishes lets both exceed quota. Instead:

```text
Atomic transaction:
  check tenant.used + tenant.reserved + MAX_UPLOAD_BYTES <= tenant.quota
  increment tenant.reserved by MAX_UPLOAD_BYTES
  create RESERVED file row
Then stream:
  on success: decrement reserved by MAX, increment used by actual size
  on failure: decrement reserved by MAX, mark FAILED
```

Use atomic updates and unique idempotency keys; expired reservations require a periodic reconciler rather than relying solely on `finally` blocks, which do not run if a process crashes. With dynamic quotas, policy may reserve based on declared size and reject large discrepancies, while **still** enforcing the real-byte cap.

### 9.3. Deadlines and Slow Clients

For streaming requests:

- Gateway/read idle timeouts prevent clients from trickling bytes over minutes.
- Servlet async download executors must bound workers/queues and reject overload gracefully.
- Disk I/O, scanning, and object storage need timeouts and circuit breakers.
- Never hold DB connections/transactions open for the full duration of a stream.
- On client disconnect, catch `IOException`, abort work, release permits per policy, and emit metrics without leaking data.
- Browser downloads can fail due to CORS or `Content-Disposition` exposure; that is separate from server authorization.

Virtual threads reduce platform-thread overhead during I/O waits, yet **do not** expand disk IOPS, bandwidth, or file-descriptor limits. A thousand concurrent streams can still exhaust open FDs and network buffers.

### 9.4. Upload Retries and Idempotency

If `POST /v1/files` succeeds on the server yet the response drops in transit, the client does not know if the file was created. Retrying `POST` can create **two blobs and charge quota twice**.

Advanced solutions:

- Clients pass `Idempotency-Key` per upload intent, atomically bound to principal/tenant + checksum/metadata/fingerprint with `RESERVED/UPLOADING/READY` states.
- Retrying with the same key returns the existing file ID/receipt or resumes the session per contract; reusing a key for a different request returns `409 Conflict`.
- For very large files, use `POST /v1/upload-sessions` then `PUT /v1/upload-sessions/{id}/chunks` or direct object storage with part limits and complete/abort calls.
- Because a replay may be detected before reading the body, the server/gateway needs HTTP connection handling rules that do not accidentally load the entire file into RAM just to check fingerprints. Clients can declare a checksum upfront **and** the server verifies actual bytes on new uploads.
- Rely on DB unique constraints, durable states, and a reconciler—not a single-JVM `ConcurrentHashMap`.

**Never slap `@Transactional` around an entire 60-second stream.** Long transactions pin connections/locks and cannot roll back filesystem/object writes if the DB fails.

## 10. Tests Required Before Declaring Upload/Download Safe

### 10.1. Copy Unit Tests: Exact Limit, Over Limit, Empty, and Cleanup

`BoundedFileCopy` can be unit-tested with small in-memory streams; this is a **primitive unit test** with no security or networking. JUnit 5 example:

```java
package example.files.storage;

import static org.junit.jupiter.api.Assertions.*;
import java.io.ByteArrayInputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class BoundedFileCopyTest {
    @TempDir Path directory;

    @Test
    void copiesExactlyAtLimitAndComputesDigest() throws Exception {
        byte[] source = new byte[] {1, 2, 3, 4};
        Path destination = directory.resolve("one.part");

        CopyResult result = BoundedFileCopy.copy(
            new ByteArrayInputStream(source), destination, 4);

        assertEquals(4, result.sizeBytes());
        assertArrayEquals(source, Files.readAllBytes(destination));
        String expected = HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(source));
        assertEquals(expected, result.sha256());
    }

    @Test
    void rejectsByteOverLimitAndRemovesItsPartialFile() {
        byte[] source = new byte[] {1, 2, 3, 4, 5};
        Path destination = directory.resolve("too-big.part");

        assertThrows(UploadTooLargeException.class, () ->
            BoundedFileCopy.copy(
                new ByteArrayInputStream(source), destination, 4));

        assertFalse(Files.exists(destination));
    }

    @Test
    void rejectsEmptyUploadWithoutLeavingFile() {
        Path destination = directory.resolve("empty.part");

        assertThrows(EmptyUploadException.class, () ->
            BoundedFileCopy.copy(
                new ByteArrayInputStream(new byte[0]),
                destination, 4));

        assertFalse(Files.exists(destination));
    }

    @Test
    void neverDeletesPreexistingDestination() throws Exception {
        Path destination = directory.resolve("existing.part");
        Files.write(destination, new byte[] {9});

        assertThrows(java.nio.file.FileAlreadyExistsException.class,
            () -> BoundedFileCopy.copy(
                new ByteArrayInputStream(new byte[] {1}),
                destination, 4));

        assertArrayEquals(new byte[] {9},
            Files.readAllBytes(destination));
    }
}
```

The first test calls `Files.readAllBytes` on **4 bytes** in a unit test, not on the production upload path; this does not violate streaming rules. The critical fourth test catches a cleanup bug that deletes a preexisting file when `CREATE_NEW` fails.

### 10.2. Streaming Upload Exceeding 16 MiB Without `Content-Length`

A genuine integration test must stream/chunk a body exceeding 16 MiB through a production-like gateway/container configuration. Assertions:

1. API rejects with `413` or closes the connection per policy once size exceeds limit (observed behavior may differ if the gateway rejects first).
2. No `READY` file record is created.
3. Staging file is deleted or marked for cleanup, and quota reservation is released/reconciled.
4. Heap does not grow proportionally to file size, and bytes written by the app **never exceed** max.
5. Logs record only safe error codes and request/tenant IDs, never binary body data.
6. Test both omitted `Content-Length` and large declared `Content-Length` to prove both enforcement layers work.

**Never test only with a tiny `MockMultipartFile`** and claim raw streaming works. MockMvc can materialize bodies in RAM; only real HTTP client/proxy tests exercise chunked framing and disconnects.

### 10.3. Object-Level Authorization Tests

Minimum matrix:

| Principal | Scope | File tenant/owner | Expected |
|---|---|---|---|
| Anonymous | None | Any | `401`; zero bytes emitted. |
| User A | Lacks `files.read` | Tenant A | `403`; zero bytes emitted. |
| User A | Has `files.read` | Own file in Tenant A | `200`; exact bytes. |
| User A | Has `files.read` | File B in Tenant B | `404` or `403` per policy; zero bytes emitted. |
| User A | Has `files.read` | Same tenant, ACL denied | `404`/`403` per policy. |
| User A | Has `files.write` | Uploads claiming Tenant B in header | Cannot target B; tenant taken from verified identity. |
| Admin service | Dedicated scope | Permitted file per role/scope | Follows policy with audit trail. |

**Check both status and body/side effects:** do not assert only `404`; verify zero bytes of file B appeared on the wire, no headers leaked B's filename/hash, and the blob store was never invoked when authz failed.

### 10.4. MockMvc Security Scope Example

This test mocks authentication using fake services/repositories returning seeded test fixtures. To run it, `FileReadService` and `DownloadTicket` must be implemented in the project.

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
class FileDownloadSecurityTest {
    @Autowired MockMvc mvc;

    @Test
    void missingReadScopeIsForbidden() throws Exception {
        mvc.perform(get("/v1/files/test-id/content")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_files.write"))))
            .andExpect(status().isForbidden());
    }

    @Test
    void anonymousRequestRequiresAuthentication() throws Exception {
        mvc.perform(get("/v1/files/test-id/content"))
            .andExpect(status().isUnauthorized());
    }

    // Cross-tenant tests need real DB/fixtures modeling owners,
    // not just @WithMockUser bypassing service authorization.
}
```

`jwt()` in `spring-security-test` builds an `Authentication` for testing filters/policies and **does not verify real JWT signatures**. Write security integration tests passing real signed tokens (or a trusted mock JWKS) through `JwtDecoder`/introspection to verify issuer, audience, expiration, and permissions. When using `@PreAuthorize`, confirm method security is enabled and invoked through the Spring proxy.

### 10.5. Streaming Download: Byte Integrity and Zero OOM

Assertions:

- For an exact 4 MiB file, response body SHA-256 matches stored hash and `Content-Length` is exact.
- `Content-Type=application/octet-stream`, `Content-Disposition=attachment`, `nosniff`, and `Cache-Control=no-store`.
- When client disconnects after 100 KiB, server closes the `InputStream`, frees file descriptors/permits, and logs the event rather than retrying from byte 0.
- When the underlying storage file is altered/truncated (fault test), the server does not silently report success; the client detects mismatch via length/hash.
- 1,000 concurrent downloads allow at most 32 active per instance per policy; excess requests fail fast (`503`/backpressure) instead of queuing unboundedly.
- No DB connection or transaction is held open while a slow client reads.
- For browser clients, verify `Content-Disposition`, CORS exposed headers, and attachment handling; CORS **never replaces authorization**.

**MockMvc caution:** `StreamingResponseBody` executes asynchronously; use `asyncDispatch` in tests when appropriate. Calling only `mvc.perform(...).andExpect(status().isOk())` without awaiting stream completion does not prove bytes were actually written or streams closed.

### 10.6. Multi-Layer Testing

| Layer | Tests | Evidence |
|---|---|---|
| Unit | `BoundedFileCopy`, quota policies, path rules | Byte counting, hashing, cleanup, no overwrites. |
| MVC slice | Routes, consumes/produces, validation, security annotations | HTTP 201/400/403/413/415 per contract. |
| DB integration | Atomic quotas, owner/tenant lookup, state transitions | Race-free, zero cross-tenant leaks. |
| Storage integration | Move/publish, scanner/quarantine, immutable blobs | `READY` only with valid blob, orphan cleanup. |
| HTTP integration | Chunked uploads, download streams, disconnects | No whole-file buffering, proper status/headers/sizes. |
| Gateway/staging | Proxy body caps, timeouts, concurrency, CORS | Rejects early without bypassing auth. |
| Load/chaos | Disk full, killed instances, scanner down, 1,000 streams | No data leaks, negative quotas, or stale `READY`. |

## 11. Extensions: Multipart, Content Scanning, Large Video, and Cloud Object Storage

### 11.1. Multipart with Metadata and File

When clients must upload filename, description, and binary together in one request:

```http
POST /v1/files/multipart HTTP/1.1
Content-Type: multipart/form-data; boundary=----demo
Authorization: Bearer <trusted-access-token>

------demo
Content-Disposition: form-data; name="metadata"
Content-Type: application/json

{"description":"Hoa don"}
------demo
Content-Disposition: form-data; name="file"; filename="invoice.pdf"
Content-Type: application/pdf

<binary bytes>
------demo--
```

Spring MVC:

```java
@PostMapping(
    path = "/v1/files/multipart",
    consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
ResponseEntity<?> multipart(
        @RequestPart("file") MultipartFile file,
        @RequestPart("metadata") MetadataDto metadata,
        Authentication authentication) throws IOException {

    // Multipart parser may have spooled to disk BEFORE the controller.
    // Never call file.getBytes() for large files.
    try (InputStream in = file.getInputStream()) {
        // Check permissions, byte cap, quota, type, scan, publish
        // using the same workflow as raw upload.
    }
    return ResponseEntity.accepted().build(); // e.g., if scanning async
}
```

**Configure** `spring.servlet.multipart.max-file-size`, `max-request-size`, part count limits, temp directory, and gateway body limits. `MultipartFile.getOriginalFilename()` is untrusted data; never use it as a storage path. If scanning runs synchronously before `201`, return `READY` only after all checks pass; if asynchronous, return `202` and a job status resource.

### 11.2. Content Identification and Inspection

A file declaring `Content-Type: image/png` may contain something else entirely. If the service permits only PDF/PNG:

- Inspect magic bytes with proper parsers/decoders and bound page counts, pixel dimensions, and nesting depth.
- For ZIPs, defend against zip slip and zip bombs: cap decompressed bytes, entry counts, depth, and compression ratio.
- Run virus scanning in quarantine; fail closed if a mandatory scanner is unavailable.
- For PDFs, account for embedded JS/macros/links, text extraction, and sanitization per use case.
- Never serve uninspected files from a public CDN; never trust client-provided MIME types.
- Even after type sniffing succeeds, serve user-uploaded files with `attachment` disposition if active content could be present.

Peeking at the first few bytes for `%PDF` or a PNG header **does not prove** a file is safe. Use validation and scanning commensurate with risk.

### 11.3. Direct-to-Object-Storage Upload

When files exceed hundreds of MiB, proxying streams through the API wastes bandwidth and ties up connections. Consider:

```text
POST /v1/upload-sessions
   -> reserve quota + create object key/session
   -> return short-lived upload authorization
Client uploads directly to object storage
POST /v1/upload-sessions/{id}/complete
   -> verify actual object bytes/checksum/content
   -> scan/quarantine -> READY
GET /v1/files/{id}/content
   -> authorize -> proxy stream OR issue short-lived signed download URL
```

Do not assume presigned PUT, POST policies, and multipart uploads enforce **max size and checksums** identically across cloud providers. Check provider documentation, policy conditions, object versioning, complete/abort handling, orphan parts, quotas, and bucket permissions. For direct downloads, a signed URL is a TTL-bound bearer capability—never log it or leak it via referrers, and issue it only after authz.

## 12. OpenAPI 3.1: Describing Binary Payloads and Errors

Compact spec for raw upload/download:

```yaml
openapi: 3.1.0
info:
  title: Private File API
  version: 1.0.0
paths:
  /v1/files:
    post:
      summary: Upload raw file bytes
      operationId: createFile
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          application/octet-stream:
            schema:
              type: string
              format: binary
      responses:
        "201":
          description: File published and ready
          headers:
            Location:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/FileReceipt"
        "400": { description: Empty upload }
        "401": { description: Unauthenticated }
        "403": { description: Forbidden }
        "413": { description: File exceeds maximum size }
        "415": { description: Unsupported request media type }
        "429": { description: Tenant quota exceeded }
        "503": { description: Storage or global capacity unavailable }
  /v1/files/{id}:
    get:
      operationId: getFileMetadata
      security:
        - bearerAuth: []
      parameters:
        - $ref: "#/components/parameters/FileId"
      responses:
        "200":
          description: File metadata visible to caller
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/FileReceipt"
        "401": { description: Unauthenticated }
        "403": { description: Forbidden }
        "404": { description: File hidden or not found }
  /v1/files/{id}/content:
    get:
      operationId: downloadFile
      security:
        - bearerAuth: []
      parameters:
        - $ref: "#/components/parameters/FileId"
      responses:
        "200":
          description: Binary file stream
          headers:
            Content-Disposition:
              schema:
                type: string
            Content-Length:
              schema:
                type: integer
                format: int64
          content:
            application/octet-stream:
              schema:
                type: string
                format: binary
        "401": { description: Unauthenticated }
        "403": { description: Forbidden }
        "404": { description: File hidden or not found }
components:
  parameters:
    FileId:
      in: path
      name: id
      required: true
      schema:
        type: string
        format: uuid
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    FileReceipt:
      type: object
      required: [id, state, sizeBytes, sha256]
      properties:
        id:
          type: string
          format: uuid
        state:
          type: string
          enum: [READY]
        sizeBytes:
          type: integer
          format: int64
          minimum: 1
          maximum: 16777216
        sha256:
          type: string
          pattern: "^[0-9a-f]{64}$"
```

OpenAPI describes the **protocol contract**; it does not enforce streaming, tenant ACLs, scanning, quotas, or TLS by itself. Run provider integration tests against actual responses. For binary payloads, `type: string, format: binary` is standard in OpenAPI 3.x; ensure generated clients support streaming rather than buffering entire payloads in RAM. Metadata media types should also be standardized.

**Important:** the sample download spec does not declare `Range/206`, because the base exercise does not promise partial downloads. When adding Range later, update OpenAPI and thoroughly test caching/ETag/`If-Range`.

## 13. Operations and Observability

### 13.1. Structured Logging Without Binary Payloads

A completion event should contain:

```json
{
  "event.name": "files.upload.completed",
  "http.route": "/v1/files",
  "http.response.status_code": 201,
  "file.size_bytes": 1048576,
  "file.state": "READY",
  "duration_ms": 735,
  "request.id": "req-abc123",
  "outcome": "success"
}
```

On failure:

```json
{
  "event.name": "files.upload.failed",
  "http.route": "/v1/files",
  "error.code": "UPLOAD_TOO_LARGE",
  "file.bytes_received": 16777217,
  "outcome": "rejected"
}
```

Never log bearer tokens, raw PII filenames, body bytes, presigned URLs, or financial details. `fileId` may be a protected identifier; log it under appropriate access/retention controls and never use dynamic IDs as metric labels.

### 13.2. Suggested Metrics and Alerts

| Metric | Purpose |
|---|---|
| `files_upload_bytes_total` | Volume of bytes received/processed. |
| `files_upload_rejected_total{reason}` | Rate of 413/quota/scanner/invalid-content rejections. |
| `files_upload_inflight` | Concurrent upload count and resource exhaustion risk. |
| `files_staging_bytes` / `files_staging_age_seconds` | Detect orphans and broken cleanup. |
| `files_download_inflight` | Track file handles and bandwidth usage. |
| `files_download_stream_failures_total{reason}` | Client disconnects, missing blobs, I/O errors. |
| `files_scan_duration_seconds` | Detect slow or unavailable scanners. |
| `files_quota_reserved_bytes` | Detect stuck quota reservations. |
| HTTP p95/p99 per route | Measure latency and backpressure. |

Never put arbitrary tenant IDs in metric labels if cardinality is high or workload leakage is a risk; store per-tenant usage stats in the access-controlled quota database instead. When staging nears capacity or the scanner goes down, **reject early** rather than accepting uploads that fill disk.

### 13.3. Incident Runbook

**Spike in 413 responses:** check gateway cap, app byte cap, whether clients send oversized files or chunked encoding, or MiB vs. MB confusion; never remove the cap just to "silence errors."

**Download returns 404 despite DB row:** verify `READY` state, tenant/owner permissions, blob lifecycle, and metadata/outbox sync; never flip rows to `READY` or expose a public bucket indiscriminately.

**Staging disk full:** pause admissions, inspect reservation counts/ages, run owner- and state-checked cleanup, and reconcile DB against filesystem; avoid deleting active `.part` files currently uploading.

**200 response yet client receives truncated file:** check client disconnects, proxy buffering, `Content-Length` mismatches, storage mutations, and async executor errors; verify SHA-256/size, add metrics, and ensure immutability/leases.

**Browser receives CORS errors:** check `OPTIONS` preflight, `Authorization`, `Content-Type: application/octet-stream`, CORS response headers, and cookies/CSRF. `curl` succeeding does not prove browsers work. CORS is not an authorization boundary.

## 14. Exercises Assigned to Learners

### Exercise 1 — Raw Streaming Upload with Byte Cap

Build `POST /v1/files` accepting `application/octet-stream`, capped at 16 MiB, handling 1 KiB, exact 16 MiB, over 16 MiB, omitted `Content-Length`, and empty bodies. Compute SHA-256 while copying; confirm `@RequestBody byte[]` and `getBytes()` do not appear on production paths.

**Criteria:** zero bytes written past the limit; temp files cleaned on error; successful requests return `201`/`Location`/receipt with accurate size and hash.

### Exercise 2 — Download with Object Authorization

Use a metadata DB with `tenant_id`, `owner_subject`, `state`, and server-generated keys. Build `GET /v1/files/{id}/content` with `StreamingResponseBody`, `Content-Disposition: attachment`, `nosniff`, and `no-store`. Test user A reading file A and being blocked from Tenant B's file.

**Criteria:** authorization completes before the callback emits bytes; no data leaks when guessing IDs; file is never opened on denial.

### Exercise 3 — Atomic Quotas and Rollback

Give a tenant 20 MiB remaining quota and send two concurrent 16 MiB uploads across two replicas. Design transactions/counters to accept only valid work, reserve before copying, settle after publishing, and clean up on failures/crashes. Add a reconciler for `UPLOADING` files past TTL.

**Criteria:** no race exceeding quota; no negative quota reservations, false `READY` rows, or permanent orphan blobs.

### Exercise 4 — Fault Injection

Simulate failure points: client disconnect after 3 MiB, disk full, scanner outage, DB failure after blob publish, storage file deleted mid-download, and async executor rejection. Document responses/metrics/cleanup/retries and prove uninspected files are never served.

**Criteria:** do not promise naive ACID rollback across DB and filesystem; implement clear lifecycle and reconciliation.

### Exercise 5 — Multipart and Cloud Storage

Add an endpoint accepting JSON metadata and a multipart file; configure max request/file/part limits, bound bytes post-parser, and reject filename traversal and active content. Then propose an upload-session/direct-object-storage design for 2 GiB files with presigned policies, chunks, complete, and abort.

**Criteria:** recognize that `MultipartFile.getInputStream()` does not prevent prior disk spooling; verify object size/checksum after upload.

### Exercise 6 — Idempotent Retries, Range, and Caching

Design `Idempotency-Key` for uploads when `201` is lost in transit, ensuring retries do not create duplicate blobs for the same intent. Add `Range`/`206`/`416` and ETag/`If-Range` for immutable blob downloads while keeping authz on every request. For sensitive files, explain why `no-store` applies.

**Criteria:** POST retries are safe across replicas, Range returns exact bytes/headers, and partial requests never bypass permissions.

### Self-Check Questions

1. Why cannot `Content-Length` serve as the sole upload size control?
2. Why is `@RequestBody byte[]` unsuitable for large files?
3. Does `MultipartFile.getInputStream()` guarantee zero disk spooling before the controller?
4. How do you cap streamed bytes while avoiding integer overflow and over-limit writes?
5. Why must cleanup avoid deleting preexisting files when `CREATE_NEW` fails?
6. When is `201 READY` valid, and when must you return `202` instead?
7. Why does a UUID file ID still require object-level authorization?
8. Should you use the user's original filename as a filesystem path?
9. What risks do `Content-Disposition: attachment` and `nosniff` mitigate?
10. Why must permissions be verified **before** `StreamingResponseBody`?
11. Can you switch a response from `200` to `404` after writing part of the file?
12. If a client loses a `201` response, how should retries work without creating duplicate files?
13. Why must quota be reserved before reading the body when uploads arrive concurrently?
14. Do virtual threads automatically increase bandwidth, IOPS, or file-descriptor limits?
15. When should you return `206`, `416`, and check `If-Range`?
16. Why does SHA-256 not replace antivirus/content validation?
17. How do you prove mock tests aren't hiding gateway/ingress request buffering bugs?
18. If a blob is saved yet the DB `READY` update fails, what step restores consistency?

## 15. Evaluation Rubric and Completion Checklist

| Category | Max points | Passing evidence |
|---|---:|---|
| HTTP contract and OpenAPI | 15 | Defines 201/200/400/401/403/404/413/415/429/503, binary schemas, Location, and headers. |
| Streaming upload + size bound | 20 | Fixed buffer, counts actual bytes, no whole-body buffering, proper cleanup/sha256. |
| Object authorization | 20 | JWT/scopes + tenant/owner/ACL, cross-tenant/anonymous tests, zero leaked bytes. |
| Streaming download | 15 | `StreamingResponseBody`/equivalent, attachment/nosniff/no-store, size/checksum, cleanup. |
| Quota/lifecycle/idempotency | 15 | Atomic reservation, STAGED/SCANNING/READY, reconciliation, post-timeout retry handling. |
| Testing, observability, operations | 15 | Concurrency/disconnect/oversize/disk-full tests plus metrics and runbook. |
| **Total** | **100** | Complete and verifiable against a real API. |

Checklist:

- [ ] Chosen raw binary or multipart **explicitly by contract**, without mixing `Content-Type`s.
- [ ] Gateway/Servlet and service enforce aligned body size, deadline, and concurrency limits.
- [ ] Uploads measure **actual bytes**, compute checksums, and never retain whole files on the heap.
- [ ] Staging sits outside web roots, paths use only server-generated keys, and OS permissions are private.
- [ ] Files are never published before policy-required validation/quarantine/scanning passes.
- [ ] Tenant quotas and global storage/concurrency use atomic reserve/settle with TTL cleanup.
- [ ] `201` is never returned before metadata and blob are consistently `READY`; reconciler and audits exist.
- [ ] Downloads enforce token/scope/tenant/owner before streaming.
- [ ] Untrusted paths, filenames, or signed URLs never act as access control.
- [ ] Downloads include accurate `Content-Type`, `Content-Disposition`, `nosniff`, `Cache-Control`, and size/hash.
- [ ] Streaming/download callbacks handle disconnects and I/O failures without holding long DB transactions.
- [ ] Range/HEAD/ETag have an explicit contract or do not falsely advertise support.
- [ ] Tests cover anonymous, wrong scope, wrong tenant, over-limit, chunked upload, and stream disconnects.
- [ ] Tests cover post-exception cleanup and quota/job races, including restarts.
- [ ] Logs contain no raw payloads/credentials; metrics maintain low cardinality.
- [ ] OpenAPI and SDKs reflect binary semantics; clients do not default to buffering whole files.
- [ ] Runbooks exist for 413 spikes, scanner outages, full staging, `READY` missing blobs, and truncated downloads.

## 16. Conclusion and References

**Streaming** keeps memory bounded when receiving and serving large data, yet an API still needs **stream byte limits, admission/quotas, timeouts, storage lifecycles, and object-level authorization**. A successful upload combines an HTTP contract, identity/permission checks, blob streaming, content validation, publication, and consistent metadata. A successful download must authorize before emitting bytes, send safe headers, and allow detecting truncated streams.

References for further study:

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — Content-Type, Content-Length, 200/201/202/206/413/416, and Range.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) — structured error bodies.
- [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) — file type verification, storage, and scanning.
- [OWASP API Security Top 10: Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/) — IDOR/BOLA.
- [OWASP API Security Top 10: Unrestricted Resource Consumption](https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/) — size/quota/cost limits.
- [Spring Framework — StreamingResponseBody](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-async.html) — async response streaming in Spring MVC.
- [Spring Framework — Multipart](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-servlet/multipart.html) — multipart parsing and uploads.
- [Spring Boot — Servlet Web Applications](https://docs.spring.io/spring-boot/reference/web/servlet.html) — multipart configuration.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html) — method-level scope checks.
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) — binary request/response media types.
- [Java 17 — InputStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/InputStream.html) — streaming reads and close semantics.
