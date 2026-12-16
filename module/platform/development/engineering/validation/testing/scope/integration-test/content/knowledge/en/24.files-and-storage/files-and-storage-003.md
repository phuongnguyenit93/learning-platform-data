# Large Files, Streaming, and Closing Resources After Processing

> **Chapter:** Files and Storage  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Focus:** Design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies. Practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a stable CI suite.

An API that accepts a 5 MB file may run smoothly on a developer's machine yet fail on 5 GB: the JVM runs out of heap, temporary disks fill up, requests time out, or the process leaks hundreds of file descriptors because streams stay unclosed after errors. Even when an upload returns HTTP 201, the file may be truncated, metadata may commit while the object does not exist, or the file may persist while the PostgreSQL transaction rolls back leaving orphaned data.

The core principle of integration testing large files is **verifying the byte path and the lifecycle of every real resource**: request body, servlet multipart parser, Java `InputStream`/`OutputStream`, temporary files, filesystem or object storage, database metadata, HTTP response, and background workers. A unit test mocking `MultipartFile` cannot prove this entire path is safe.

This lesson uses Spring Boot MVC, JUnit 5, Spring TestContext, Java NIO, PostgreSQL, and S3-protocol object storage to show how to design discriminating tests: never loading whole files into RAM, never closing resources prematurely, never leaking resources when clients cancel requests, and never mistaking one object write plus one DB write for a distributed transaction.

## Learning Objectives

After this lesson, you will be able to:

1. Describe clearly the **data source – buffer – storage target – metadata – response** path of uploads and downloads.
2. Distinguish chunked transfer, buffering in servlet/container/SDK layers, end-to-end streaming, and S3 multipart uploads.
3. Use Java `InputStream`, `OutputStream`, `Files.copy`, `DigestInputStream`, and `try-with-resources` with clear resource ownership.
4. Build Spring MVC upload endpoints using `MultipartFile` and download endpoints using `StreamingResponseBody` without holding whole files in heap.
5. Enforce size limits, checksums, file naming, content types, path traversal checks, quotas, timeouts, and truncated-request handling.
6. Design temporary file writes, conditional-rename publishing, and partial-file cleanup; understand atomicity limits between PostgreSQL and filesystems/S3.
7. Write JUnit/Testcontainers tests checking byte-level integrity, resource closure on success/failure, large streams with bounded memory, and real object storage interactions.
8. Separate failure scenarios: out-of-disk, mid-stream errors, network resets, metadata commit failures, retries, concurrent download/delete, and eventual visibility.
9. Observe open file handles, connection pools, time to first byte, transfer rates, checksums, and orphan objects in CI.
10. State explicitly what `MockMvc`, a temp filesystem test, real HTTP sockets, PostgreSQL Testcontainers, or an S3-compatible container **do and do not prove**.

## 1. Context: Document Storage Service with Metadata in PostgreSQL

Suppose a document service exposes two APIs:

- `POST /api/documents` accepts a file from an authorized tenant user; returns `201 Created` with `documentId`, `size`, and `sha256` once the file is stored and metadata is queryable.
- `GET /api/documents/{id}/content` returns bytes per access control without loading the full payload into heap.

Two storage backends are supported: local filesystem for certain internal deployments, and S3-compatible object storage for multi-instance deployments.

```mermaid
flowchart LR
    U["Client sends multipart / downloads file"] --> H["Spring MVC / Servlet container"]
    H --> C["DocumentController"]
    C --> S["DocumentService"]
    S --> T["Streaming storage adapter"]
    T --> L[("Filesystem / S3 object store")]
    S --> DB[("PostgreSQL metadata")]
    DB -.-> O["Outbox: DocumentReady"]
    O -.-> K[("Kafka / scanner worker")]
```

Critical milestones:

| Milestone | What Exists? | What **Cannot** Yet Be Inferred |
|---|---|---|
| Upload request arrives at server | Bytes begin entering web server | Whether file is parsed, saved, or validated |
| Servlet finishes receiving multipart | Multipart part may reside in RAM/temp disk | Whether object storage has been written |
| Storage copy completes | Bytes written to storage API | Whether metadata DB committed; disk durability/replication unverified |
| Metadata `READY` state commits | Record exists exposing object as readable per contract | Whether scanner, Kafka consumer, or CDN processed it |
| Download HTTP 200 begins | Server sent status and headers | Whether client received all bytes |
| Downloader reads full stream | Client has valid byte count/checksum | Whether all downstream processing completed |

**Asserting `status=201` does not prove data integrity; asserting `status=200` does not prove the full response body transferred.** Integration tests must verify length, checksum or bytes, committed metadata, and cleanup.

## 2. What Makes "Large Files" Different from Small Files?

Consider `N` concurrent uploads, each of size `S`. If the application calls `multipartFile.getBytes()` or `inputStream.readAllBytes()`, at least one full copy of the content can sit on the heap per request. Minimum transient memory approaches `N × S`, before counting container buffering, serialization, and GC overhead.

| Implementation Approach | 20 Concurrent Requests × 200 MB File | Risk |
|---|---|---|
| Read entire file into `byte[]` | May demand multiple GB of heap just for byte arrays | `OutOfMemoryError`/GC pauses |
| 64 KiB buffer per request | Roughly 1.25 MiB of Java app copy buffers | Still needs concurrent request caps and parser temp disk bounds |
| Servlet multipart spooling | May consume multiple GB of **temp disk** | `No space left on device` |
| S3 SDK multipart with concurrent parts | RAM and network buffers scale with part size × concurrency | Pool/SDK buffering if misconfigured |

Numbers in the table illustrate the math only. "Streaming with a small buffer" **does not mean the whole pipeline uses just 64 KiB**: reverse proxies, servlet multipart parsers, TLS clients, SDKs, and the OS all maintain separate buffers.

### Forms of Streaming to Distinguish

- **Application chunked copying:** Java never holds the whole file in heap, e.g., `InputStream.transferTo(OutputStream)` or a 64 KiB buffer loop.
- **Inbound HTTP streaming:** bytes are processed as they arrive without waiting for a multipart parser to spool the whole part. Spring MVC's `MultipartFile` **does not guarantee** end-to-end streaming at the HTTP request level; servlet containers may parse or spool before invoking the controller.
- **Outbound HTTP streaming:** server writes the body in chunks instead of building a full `byte[]`.
- **Object storage multipart upload:** splits an object into protocol-managed parts suitable for huge objects, per-part retries, and explicit completion tracking.
- **Reactive streaming:** data flows by demand/backpressure via `Flux<DataBuffer>`; requires strict reference-count/ownership handling—switching from servlet to reactive does not eliminate leaks automatically.

To claim "end-to-end streaming," verify every layer and proxy/container/SDK configuration rather than trusting a method named `stream()`.

## 3. Resource Map: Who Opens, Who Closes?

A single upload/download can open multiple resources:

| Resource | Typically Created By | Who Must Close / Release It? |
|---|---|---|
| HTTP request body socket | Servlet container / HTTP framework | Framework manages sockets; app must not close request sockets arbitrarily |
| `MultipartFile.getInputStream()` | Multipart implementation / calling service | Code opening the stream must close it; container manages temp parts per request lifecycle |
| Local `Files.newOutputStream(temp)` | Storage adapter | Adapter closes via `try-with-resources` on both success and failure |
| `Files.newInputStream(path)` for download | Storage adapter / callback | Stream opener must close it after copying finishes |
| S3 `ResponseInputStream<GetObjectResponse>` | AWS S3 SDK | Caller must close/abort per SDK and HTTP transport semantics |
| S3 upload HTTP request body | Client SDK + supplied input stream | Define ownership clearly; adapter usually opens/closes streams it owns |
| JDBC connection/transaction | Spring transaction manager / data source | Spring manages inside transactions; never hold connections across slow download streams |
| `StreamingResponseBody` output stream | Servlet response | Container owns it; callback **must not close** the container's output stream |
| Temp upload file | Multipart container or application | Container cleans up parts; app cleans up **self-created** temp files |
| WebFlux `DataBuffer` | Netty/Spring buffer factory | Follow reference-count/release/cancel semantics |

An easy ownership rule: **whichever component creates a stream or explicitly takes ownership must guarantee closure on every branch**. Never treat `flush()` as `close()`; `flush()` only pushes buffered bytes downstream without releasing sockets/file descriptors or guaranteeing fsync.

### Anti-Pattern: Returning a Download Stream That Is Already Closed

```java
// WRONG: the stream closes before the framework writes the HTTP body.
InputStreamResource broken() throws IOException {
    try (InputStream in = Files.newInputStream(filePath)) {
        return new InputStreamResource(in);
    } // resource holds a reference to a closed stream
}
```

Instead, choose an abstraction matching the lifecycle—such as returning `PathResource` so the framework opens and closes it when serving, or opening the `InputStream` **inside the `StreamingResponseBody` callback** and closing it once the callback finishes (see Section 9). Never open a file on the controller request thread and forget that the response body may be written asynchronously on another thread.

## 4. `try-with-resources` Is Essential, Yet Must Be Placed Right

```java
try (InputStream source = Files.newInputStream(sourcePath);
     OutputStream target = Files.newOutputStream(tempPath)) {
    byte[] buffer = new byte[64 * 1024];
    int read;
    while ((read = source.read(buffer)) != -1) {
        if (read == 0) continue;
        target.write(buffer, 0, read);
    }
    target.flush();
} // target and source close even if write or read throws IOException
```

**Right:** both streams open in the same scope and close in reverse order. If `write` fails, `close` still runs; any secondary exception during close is attached by Java to `getSuppressed()`.

**Not enough:** `try-with-resources` does not delete half-written temporary files. For mid-copy failures, pair it with `finally`/compensation to remove application-created temp paths. Nor does it undo side effects already committed in PostgreSQL or S3.

### Should You Use `InputStream.transferTo`?

```java
try (InputStream in = Files.newInputStream(sourcePath);
     OutputStream out = Files.newOutputStream(targetPath)) {
    long copied = in.transferTo(out); // Java 9+
}
```

`transferTo` generally copies in chunks without requiring the application to allocate a full-file `byte[]`. However:

- It does not compute checksums or enforce custom `maxBytes` limits mid-copy.
- It does not close `in` or `out` (the `try` block handles that).
- It does not guarantee zero-copy; implementations may buffer/copy in runtime memory.
- If writing to `target` fails partway through, `target` may contain a **partial file**.

When you need simultaneous checksum calculation, quota enforcement, and progress tracking, write an explicit bounded `read/write` loop or use appropriate stream wrappers.

## 5. Upload/Download Architecture: Storage Keys Are Not User Filenames

Clients may upload names like `../../secrets.txt`, `CON`, names with control characters, unusual Unicode, or names colliding with another tenant's files. Never pass `MultipartFile.getOriginalFilename()` directly as a storage path.

Clean designs separate:

- **Server-generated storage key**, e.g., `tenant-a/6d2e.../blob` or a standalone UUID.
- **Display filename** for UI display/`Content-Disposition`, normalized and safely encoded, never used to construct paths.
- **Public document ID** for metadata lookups and authorization, never forcing clients to guess storage keys.
- **SHA-256 + byte size** for integrity checks and domain-level auditing/dedup.
- **Content type** determined or verified by policy, never blindly trusting `MultipartFile.getContentType()`.

```mermaid
sequenceDiagram
    participant U as HTTP client
    participant S as UploadService
    participant FS as Storage adapter
    participant DB as PostgreSQL
    U->>S: POST /documents multipart file
    S->>DB: Create PENDING intent / metadata
    S->>FS: Copy stream to temp object, checksum + size
    FS-->>S: Stored key + digest + length
    S->>DB: Transition to READY when conditions pass
    DB-->>S: COMMIT metadata
    S-->>U: 201 documentId, size, sha256
    Note over S,FS: Failure between steps needs cleanup/reconciliation
```

Returning `201` from `POST` must carry a **consistent contract**: can the user read the file right away, or does it stay `PROCESSING` until virus scanning finishes? If async scanning is mandatory before public downloads, never mark `READY` early—use `PENDING_SCAN`, `READY`, or `REJECTED` and test per contract.

## 6. Relationship Between Size, Checksum, Time, and Memory

When reading streams, measure bytes **actually read**, never trusting client-declared `Content-Length` alone:

```text
expectedLength = Content-Length or multipart metadata (may be missing/wrong)
actualLength   = total bytes read inside copy loop
maxAllowed     = limit per tenant/file policy

Accept when:
  actualLength > 0 (if domain forbids empty files)
  actualLength <= maxAllowed
  expectedLength valid/matching if required by protocol
  SHA-256(actual bytes) matches client checksum if provided and required
  all security/scanner checks pass per contract
```

If `actualLength` exceeds quota mid-stream, **stop immediately**, close resources, and delete temp files. Never keep reading 10 GB just to report a 100 MB limit violation.

### Integrity Differs from Identity and Deduplication

SHA-256 indicates two byte streams match with vanishingly low collision risk under standard cryptographic assumptions, yet **does not authenticate the sender** or imply identical permissions/states. Content-hash deduplication still requires strict tenant isolation, ACLs, metadata ownership, and sensitive-data policies; hashing at the storage layer never replaces authorization.

### ETag Is Not Always SHA-256

In S3-compatible object storage, `ETag` may reflect multipart structure, encryption, or provider specifics; **never assume `ETag = MD5` or `SHA-256`**. For end-to-end integrity, compute and store SHA-256 at the application layer or use provider checksum APIs with explicitly verified semantics.

## 7. Spring MVC Multipart: Understand the Parser and Limits Before the Controller

Spring MVC uses Servlet multipart handling, which may buffer parts in RAM or spool them to temp disk depending on container, threshold, and resolver. Receiving a `MultipartFile` in a controller **does not prove the request body streamed straight from network to storage**.

Example service configuration:

```properties
spring.servlet.multipart.enabled=true
spring.servlet.multipart.max-file-size=256MB
spring.servlet.multipart.max-request-size=270MB
spring.servlet.multipart.file-size-threshold=0B
spring.servlet.multipart.location=/var/app/upload-tmp
spring.mvc.async.request-timeout=120s
```

These values are examples, not universal SLOs. Setting `file-size-threshold=0B` typically tells the parser to favor temp disk, yet exact behavior and cleanup depend on the servlet container and config. `location` must exist with sufficient permissions, quotas, and disk space; Kubernetes ephemeral storage or `/tmp` may have lower caps than expected.

### Limits Across Multiple Layers

| Layer | Limits to Inspect | If You Configure Only Downstream Layers |
|---|---|---|
| CDN / ingress / reverse proxy | Body size, upload timeout, request buffering | Requests can be blocked before reaching the app |
| Servlet multipart parser | `max-file-size`, `max-request-size`, temp directory | Controller is never invoked if parsing fails |
| Application streaming | Per-tenant quota, actual bytes, MIME/content policy | Risk of trusting client-supplied length |
| Storage adapter | Disk capacity, S3 part/object limits, request timeouts | Mid-way uploads can leave partial state |
| Database | Row quotas, state transitions, transaction timeouts | Object exists while metadata fails |
| Background scanner / worker | Time budget, verdicts, retry policies | File published too early or stuck forever |

`MockMvc.multipart(...)` tests controller binding and validation, yet **does not faithfully reproduce** HTTP request streaming, socket disconnects, or servlet container spooling. To test real inbound HTTP limits, use `@SpringBootTest(RANDOM_PORT)` with a real HTTP client.

## 8. Java NIO Storage Adapter: Sequential Writes, Checksums, and Partial-File Cleanup

A storage adapter should accept a stream and needed metadata, mint an **internal storage key**, enforce limits while copying, and return size/hash. The ownership contract in this example is: **`save` takes ownership of and closes the passed `InputStream`**, even on failure. Callers must not arbitrarily close the stream from another thread.

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.Objects;
import java.util.UUID;

public final class LocalBlobStore {
    public record StoredBlob(
        String key, long size, String sha256
    ) {}

    private final Path root;

    public LocalBlobStore(Path root) throws IOException {
        this.root = root.toAbsolutePath().normalize();
        Files.createDirectories(this.root);
    }

    public StoredBlob save(InputStream source, long maxBytes)
            throws IOException {
        Objects.requireNonNull(source, "source");
        String key = UUID.randomUUID() + ".blob";
        Path destination = root.resolve(key);
        Path temporary = null;
        boolean published = false;

        try (source) {
            if (maxBytes < 0) {
                throw new IllegalArgumentException("maxBytes < 0");
            }
            temporary = Files.createTempFile(
                root, ".upload-", ".part");
            MessageDigest sha256 = sha256();
            long copied = 0;
            byte[] buffer = new byte[64 * 1024];

            try (OutputStream target = Files.newOutputStream(
                     temporary,
                     StandardOpenOption.WRITE,
                     StandardOpenOption.TRUNCATE_EXISTING)) {

                int n;
                while ((n = source.read(buffer)) != -1) {
                    if (n == 0) continue;
                    if (n > maxBytes - copied) {
                        throw new FileTooLargeException(
                            "File exceeds quota: " + maxBytes);
                    }
                    target.write(buffer, 0, n);
                    sha256.update(buffer, 0, n);
                    copied += n;
                }
                target.flush();
            }

            // Policy in this example: requires same-FS atomic rename.
            // Never silently fall back to non-atomic copy when unsupported.
            Files.move(temporary, destination,
                StandardCopyOption.ATOMIC_MOVE);
            published = true;
            return new StoredBlob(
                key, copied,
                HexFormat.of().formatHex(sha256.digest()));
        } catch (AtomicMoveNotSupportedException e) {
            throw new IOException(
                "Storage does not support atomic publication", e);
        } finally {
            if (!published && temporary != null) {
                Files.deleteIfExists(temporary);
            }
        }
    }

    public InputStream open(String key) throws IOException {
        // Key must always come from trusted metadata, never client paths.
        if (!key.matches("[a-fA-F0-9-]{36}\\.blob")) {
            throw new IllegalArgumentException("Invalid storage key");
        }
        return Files.newInputStream(
            root.resolve(key), StandardOpenOption.READ);
    }

    public void delete(String key) throws IOException {
        if (!key.matches("[a-fA-F0-9-]{36}\\.blob")) {
            throw new IllegalArgumentException("Invalid storage key");
        }
        Files.deleteIfExists(root.resolve(key));
    }

    private static MessageDigest sha256() {
        try {
            return MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(
                "JRE lacks SHA-256", ex);
        }
    }

    public static final class FileTooLargeException
            extends IOException {
        public FileTooLargeException(String message) {
            super(message);
        }
    }
}
```

### Boundary-by-Boundary Analysis of the Example

1. `Files.createTempFile(root, ...)` creates the temp file in the **same directory** as destination, making `ATOMIC_MOVE` likely to succeed. Across separate mounts/volumes, atomic renames generally fail.
2. Each request uses **one 64 KiB buffer** and one `MessageDigest`; no whole-file `byte[]` is allocated.
3. Checking `n > maxBytes - copied` before adding enforces the quota while preventing integer overflow whenever `copied ≤ maxBytes`.
4. `try (source)` wraps temp file creation too, guaranteeing `source` closes even if temp allocation fails; `try (target)` closes output if `read`/`write`/`flush` throws.
5. `finally` deletes the temp file if publication did not complete. It never deletes `destination` after `ATOMIC_MOVE` succeeds, because callers need the persisted file.
6. `open/delete` validate server-generated storage keys. **Authorization does not live in this adapter**; the service must verify user/tenant via database before fetching the key.
7. Publication happens only after the output stream closes; downloaders never read half-written temp files.

### Two Production Limitations to Address

**Physical durability:** closing and atomic renaming do not mean bytes were `fsync`ed to disk to survive power loss. When fsync durability is required, call `FileChannel.force(...)` on file data and handle directory metadata durability per OS/filesystem alongside fault recovery tests. This example aims **not to publish partial files during normal operation**, not to promise full power-loss durability.

**Filesystem security:** `root` must be application-controlled with strict permissions, shielded from untrusted symlink replacements, and safe against following dangerous symlinks. Generating UUID keys eliminates most traversal paths, yet an adversary with direct write access to the storage directory can still mount symlink races. Under that threat model, harden OS directories, use secure directory APIs, or isolate storage behind a separate service; testing `../` alone does not prove symlink immunity.

### Distinguish "File Written" from "201 Returned"

`save(...)` returns `StoredBlob` right after publishing the file. Yet if the next step—`INSERT documents` and DB commit—fails, the final file exists with **no `READY` metadata**. Section 11 handles consistency via states and reconciliation rather than wrapping `Files.move` inside `@Transactional` and pretending two resources are atomic.

## 9. Spring MVC Downloads: Open the Stream Inside `StreamingResponseBody`

Assume metadata was loaded and tenant/owner permissions verified before building the response. The file has internal `storedBlob.key()`; `displayName` is sanitized, and stored length may be cross-checked against storage.

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.servlet.mvc.method.annotation.StreamingResponseBody;

public ResponseEntity<StreamingResponseBody> streamDownload(
        String storageKey, String safeDisplayName,
        long verifiedLength) {

    StreamingResponseBody body = output -> {
        // Open stream inside the async task, not before returning.
        try (InputStream source = localBlobStore.open(storageKey)) {
            byte[] buffer = new byte[64 * 1024];
            int n;
            while ((n = source.read(buffer)) != -1) {
                if (n > 0) {
                    output.write(buffer, 0, n);
                }
            }
            output.flush();
        }
        // Do not close output: the servlet container owns the response.
    };

    ContentDisposition disposition = ContentDisposition
        .attachment()
        .filename(safeDisplayName, StandardCharsets.UTF_8)
        .build();

    return ResponseEntity.ok()
        .contentType(MediaType.APPLICATION_OCTET_STREAM)
        .contentLength(verifiedLength)
        .header(HttpHeaders.CONTENT_DISPOSITION,
            disposition.toString())
        .body(body);
}
```

This is an **illustrative method inside a controller/service adapter**, not a complete Java class. It assumes `localBlobStore` is injected, `storageKey` comes from authorized metadata, `verifiedLength` is trusted stored length, and `safeDisplayName` stripped invalid chars. Never fetch arbitrary files from request paths or serve files that have not passed scan/`READY` policies.

### Why Open the Stream Inside the Callback?

`StreamingResponseBody` writes the body **asynchronously** on a thread managed by Spring MVC's `TaskExecutor`. If the controller opens an `InputStream` inside a `@Transactional` service and closes the transaction or request scope before the async task executes, you risk closed resources, expired transactions, or connection leaks. Load authorization and metadata on the request thread, then open the storage stream **right when body writing begins**.

### Never Hold a JDBC Transaction Open Across a Full Download

A slow client downloading a 2 GiB file can take minutes or hours. Holding `@Transactional` and a JDBC connection open the whole time starves the connection pool, retains locks/snapshots, and breaks concurrent requests. Validate metadata first, rely on object versions or immutable keys to prevent mid-download mutations, and stream via the storage adapter. If content can be deleted mid-download, define clear consistency, reference, or retention policies.

### When Should You Set `Content-Length`?

Set `verifiedLength` only when the storage object is expected to hold that **exact** byte count. If the stream ends early due to file corruption, clients observe a `Content-Length` mismatch. When total length is unknown, let the framework use chunked transfer or HTTP/2 framing; never invent a length just to make progress bars look nice.

Setting `Content-Disposition: attachment` stops browsers from rendering dangerous content inline, yet you still need sniffing defenses (`X-Content-Type-Options: nosniff`), scanning, and authorization. Never rely on file extensions to judge safety.

## 10. Upload Controller: Never Call `MultipartFile.getBytes()`

```java
import java.io.IOException;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;

record UploadResult(
    UUID documentId, long size, String sha256
) {}

@RestController
@RequestMapping("/api/documents")
class DocumentUploadController {
    private final DocumentApplicationService service;

    DocumentUploadController(DocumentApplicationService service) {
        this.service = service;
    }

    @PostMapping(
        consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    @ResponseStatus(HttpStatus.CREATED)
    UploadResult upload(
            @RequestPart("file") MultipartFile file)
            throws IOException {
        if (file.isEmpty()) {
            throw new IllegalArgumentException("Empty file");
        }
        return service.storeMultipart(file);
    }
}
```

`DocumentApplicationService` coordinates auth, quotas, metadata, and storage as described in Section 11; this example deliberately avoids `getBytes()` in the controller. The service opens `file.getInputStream()` and hands ownership to the storage adapter for chunked copying.

**Scope of `MultipartFile`:** With Spring MVC's servlet parser, `getInputStream()` typically reads from a temp file or byte buffer the container created **after receiving the part**. That avoids heap peaks in the service, yet does not guarantee proxies/containers avoided buffering the full request. For true inbound streaming of massive files, evaluate raw request-body uploads, streaming multipart parsers, resumable protocols, or direct-to-object-storage uploads per policy.

### Configuring Upload Size Errors

`MaxUploadSizeExceededException` can fire during servlet multipart parsing—**before the controller method ever runs**. Add `@ControllerAdvice`/web-layer error handling to return HTTP `413 Payload Too Large`, and test over real HTTP to verify:

- The parser returns the expected status code; no `READY` document row is created.
- No application-created temp files linger.
- Container temp parts are cleaned up after the request ends per real lifecycle.
- When a client cuts the upload mid-way, temp files and transaction states do not leak permanently.

If a reverse proxy blocks the request earlier, the proxy generates the `413`; test at the appropriate layer when verifying controller behavior specifically.

## 11. PostgreSQL Metadata + Filesystem/S3: No Default Atomic Transaction

Example state model:

```sql
CREATE TABLE documents (
    id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    display_name TEXT NOT NULL,
    storage_key TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL
        CHECK (status IN (
            'PENDING', 'PENDING_SCAN', 'READY',
            'FAILED', 'DELETING'
        )),
    size_bytes BIGINT,
    sha256 CHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_documents_status_created
    ON documents(status, created_at);
```

### A Recoverable Application Workflow

1. **Authorize** user/tenant and check quotas before consuming storage.
2. Transaction DB-A creates a `PENDING` document with `documentId` and planned storage key. **Commit DB-A** so workers/reconcilers see the intent.
3. Stream input to a temp file or unpublished object key; compute size and checksum.
4. Once storage confirms completion and validations pass, transaction DB-B updates to `PENDING_SCAN` or `READY` with hash and size. **Commit DB-B**.
5. If step 3 fails, clean up partial objects and mark `FAILED`/retryable. If step 4 fails after the file saved, rely on **compensating delete or reconciler**, since the file cannot roll back with the DB.
6. With async scanning, transition to `READY` only on a passing scan verdict; Kafka events can be written to a transactional outbox inside the `READY` DB update.

```mermaid
stateDiagram-v2
    [*] --> PENDING: DB reserve
    PENDING --> PENDING_SCAN: storage complete
    PENDING --> READY: allowed without scan
    PENDING_SCAN --> READY: scanner accepted
    PENDING --> FAILED: upload error
    PENDING_SCAN --> FAILED: scan/retry exhausted
    READY --> DELETING: delete requested
    DELETING --> [*]: storage delete and metadata finalized
    FAILED --> [*]: cleanup policy
```

### Crash Windows to Reconcile

| Crash / Failure | Database | Storage | Risk | Recovery |
|---|---|---|---|---|
| Before DB-A commit | No row | No file | None | Client retries |
| After PENDING commit, before storage write | PENDING | No object | Stuck intent | Timeout/reconciler → FAILED |
| Mid-stream | PENDING | Partial temp or multipart parts | Resource/quota leak | Cleanup + abort multipart |
| Storage complete, before DB-B commit | PENDING | Complete object | Orphan object | Reconciler checks key/hash, finalizes or deletes |
| DB-B fails after file finishes | PENDING or rolled back | Complete object | Missing READY metadata | Compensating delete/retry/reconcile |
| READY commits, before outbox publish | READY + outbox row if well-designed | Complete object | Event not yet delivered | Outbox publisher retries |
| Client loses response after READY commit | READY | Complete object | Client retries and creates duplicate object | Idempotency key on HTTP command |
| DB deleted first, storage delete fails | Metadata gone | Object remains | Hard-to-trace orphan | `DELETING` state, retry |

**Never slap `@Transactional` on a 5 GB copy method expecting file and DB to commit atomically.** The DB transaction would hold connections and locks for minutes while the filesystem/S3 ignores PostgreSQL's transaction manager. Design explicit state machines and testable compensation/reconciliation.

### HTTP Upload Idempotency Differs from Checksum Deduplication

If a client disconnects **after the backend commits `READY`**, it may retry uploading the same file. Use an `Idempotency-Key` or server-defined upload session ID backed by a tenant/operation unique constraint in the DB to return the existing result on valid retries. Identical SHA-256 digests **do not prove** two uploads share the same intent or owner.

### Scanner and Outbox State

When antivirus scanning is mandatory, store `PENDING_SCAN` after the storage write, have a worker stream-read the object, save the verdict in the DB, and only then transition to `READY`. Scanner failures and network timeouts need retry and dead-letter policies. An integration test receiving HTTP `202` and seeing `PENDING_SCAN` **does not prove** the file was scanned or is safe to download.

## 12. Temporary File Cleanup: Exceptions and Request Cancellations Alike

`finally` is essential, yet not every failure executes Java cleanup blocks:

| Failure | Does `finally` Run? | What Else Is Needed? |
|---|---|---|
| `IOException` during copy | Usually yes, via stack unwind | Delete temp, rollback/FAILED marker |
| Checksum mismatch | Yes, if exception thrown | Never publish file; clean up |
| Storage SDK timeout/exception | Usually yes | Close/abort SDK response/request; bounded retry |
| Client HTTP disconnect | May throw on read/write | Clean up temp files and partial DB state |
| Container killed / OOM | **Not guaranteed** | Startup/periodic orphan scan, TTL, disk quotas |
| Host crash / power loss | **No** | Durable metadata, post-restart recovery |
| Abandoned S3 multipart upload | Does not auto-delete all parts | `AbortMultipartUpload`/lifecycle rules, multipart audits |

A reconciliation job should identify expired `PENDING` rows, aged temp files, objects matching upload-session prefixes without `READY` rows, and unfinished multipart sessions. However, cleanup must **avoid deleting active in-flight uploads** or objects awaiting scans—use leases/heartbeats, grace periods, and explicit ownership.

### Never Use "Delete the Whole Directory" Cleanup

In parallel CI runs, a test calling `Files.walk(root)` to delete everything under a shared root wipes another test's files. In production, wiping `tmp` by prefix/age without ownership checks deletes active uploads. Tests must use isolated `@TempDir`/namespaces; production needs upload session IDs and state-aware cleanup.

## 13. JUnit + `@TempDir`: Testing Large Files Without Large Byte Arrays

For a local filesystem adapter, start with an integration test that **genuinely writes and reads files on disk**, without servlet or PostgreSQL overhead. Goal: pass a tens-of-MiB stream through the adapter, verify exact byte count and digest, confirm the input stream closed, and confirm no temp files remain.

### Generating a Deterministic Stream via Formula

```java
import java.io.IOException;
import java.io.InputStream;
import java.util.Objects;

final class GeneratedPatternInputStream extends InputStream {
    private long remaining;
    private long index;
    private boolean closed;

    GeneratedPatternInputStream(long size) {
        if (size < 0) throw new IllegalArgumentException("size");
        this.remaining = size;
    }

    @Override
    public int read() throws IOException {
        if (closed) throw new IOException("already closed");
        if (remaining == 0) return -1;
        int value = (int) ((index * 31L + 7L) & 0xff);
        index++;
        remaining--;
        return value;
    }

    @Override
    public int read(byte[] bytes, int off, int len)
            throws IOException {
        Objects.checkFromIndexSize(off, len, bytes.length);
        if (closed) throw new IOException("already closed");
        if (len == 0) return 0;
        if (remaining == 0) return -1;

        int n = (int) Math.min((long) len, remaining);
        for (int i = 0; i < n; i++) {
            bytes[off + i] =
                (byte) ((index * 31L + 7L) & 0xff);
            index++;
        }
        remaining -= n;
        return n;
    }

    @Override
    public void close() {
        closed = true;
    }

    boolean wasClosed() {
        return closed;
    }
}
```

This stream computes bytes on the fly from position without allocating `byte[48 * 1024 * 1024]`. It serves solely as a **deterministic fixture**, carrying no cryptographic or security value.

### Integration Test on a Real Filesystem

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.DigestInputStream;
import java.security.MessageDigest;
import java.util.HexFormat;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.assertj.core.api.Assertions.assertThat;

class LocalBlobStoreIT {
    @TempDir Path tempDirectory;

    @Test
    void stores48MiBWithBoundedApplicationBufferAndDigest()
            throws Exception {
        LocalBlobStore store =
            new LocalBlobStore(tempDirectory);
        long expectedSize = 48L * 1024 * 1024;
        GeneratedPatternInputStream generated =
            new GeneratedPatternInputStream(expectedSize);

        LocalBlobStore.StoredBlob stored =
            store.save(generated, expectedSize);

        assertThat(generated.wasClosed()).isTrue();
        assertThat(stored.size()).isEqualTo(expectedSize);
        assertThat(Files.size(
            tempDirectory.resolve(stored.key())))
            .isEqualTo(expectedSize);

        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        try (InputStream disk = store.open(stored.key());
             DigestInputStream hashing =
                 new DigestInputStream(disk, digest)) {
            hashing.transferTo(OutputStream.nullOutputStream());
        }
        assertThat(HexFormat.of().formatHex(digest.digest()))
            .isEqualTo(stored.sha256());

        try (var files = Files.list(tempDirectory)) {
            assertThat(files.filter(p ->
                p.getFileName().toString().endsWith(".part"))
                .count()).isZero();
        }
    }
}
```

**Evidence obtained:** Java code read and wrote **48 MiB** over a real filesystem, the input stream closed, file size and hash matched, and no `.part` files remained after success. The application copy buffer in `LocalBlobStore` stays bounded at 64 KiB per invocation.

**Not yet proved:** that servlet multipart parsing uses no extra RAM/disk, HTTP sockets do not buffer, the OS skips page caching, GC heap peak stays below a fixed cap, or S3 uploads work. To quantify memory/RSS/file descriptors under load, run dedicated resource tests with container limits/metrics rather than inferring solely from a 64 KiB buffer in code.

### Why Not Use `Files.readAllBytes` to Compute the Hash?

Reading 48 MiB into RAM inside the **test** might still pass, yet sets the wrong pattern when scaling to 5 GiB. Using `DigestInputStream`/`transferTo(OutputStream.nullOutputStream())` verifies integrity without accumulating the whole file on the heap.

## 14. Testing Mid-Stream Errors and Verifying Closure/Cleanup

A valuable test forces `read` or `write` to fail after **partial progress**, not merely throwing before starting. On mid-copy failure:

- The final object **must not be published**.
- Adapter-created temp files must be deleted.
- The `InputStream` must close.
- If `PENDING` DB metadata exists, it must have a path to `FAILED`/retry/reconciliation.

### Controlled Fault-Injecting Stream

```java
import java.io.IOException;
import java.io.InputStream;
import java.util.Objects;

final class FailingAfterInputStream extends InputStream {
    private long remainingBeforeFailure;
    private boolean closed;

    FailingAfterInputStream(long bytesBeforeFailure) {
        remainingBeforeFailure = bytesBeforeFailure;
    }

    @Override
    public int read(byte[] b, int off, int len)
            throws IOException {
        Objects.checkFromIndexSize(off, len, b.length);
        if (closed) throw new IOException("Closed");
        if (len == 0) return 0;
        if (remainingBeforeFailure == 0) {
            throw new IOException("Injected source disconnection");
        }
        int n = (int) Math.min(
            (long) len, remainingBeforeFailure);
        java.util.Arrays.fill(b, off, off + n, (byte) 0x5a);
        remainingBeforeFailure -= n;
        return n;
    }

    @Override
    public int read() throws IOException {
        if (closed) throw new IOException("Closed");
        if (remainingBeforeFailure == 0) {
            throw new IOException("Injected source disconnection");
        }
        remainingBeforeFailure--;
        return 0x5a;
    }

    @Override
    public void close() {
        closed = true;
    }

    boolean wasClosed() { return closed; }
}
```

Test:

```java
@Test
void sourceFailsAfterPartialCopyAndNoFileIsPublished()
        throws Exception {
    LocalBlobStore store =
        new LocalBlobStore(tempDirectory);
    FailingAfterInputStream source =
        new FailingAfterInputStream(256 * 1024);

    assertThatThrownBy(
        () -> store.save(source, 20L * 1024 * 1024))
        .isInstanceOf(IOException.class)
        .hasMessageContaining("Injected source disconnection");

    assertThat(source.wasClosed()).isTrue();
    try (var files = Files.list(tempDirectory)) {
        assertThat(files.count()).isZero();
    }
}
```

These `@Test` methods belong inside `LocalBlobStoreIT` with the `@TempDir` field and require AssertJ/JUnit/`Files`/`IOException` imports; they are illustrative snippets rather than compiled files generated during authoring.

### Testing Quota Exceeded Mid-Copy

Pass a 12 MiB `GeneratedPatternInputStream` with `maxBytes = 10 MiB`. Expect `FileTooLargeException`, closed stream, **no final file, and no `.part` file**. This proves **actual bytes** are enforced rather than trusting declared multipart length alone.

### Failure Opening Destination

If creating the temp file fails (permission denied / out of space) **before the copy loop begins**, the ownership contract still requires closing the input stream. Our local adapter in Section 8 places `Files.createTempFile` inside `try (source)`, closing `source` even if temp allocation fails. Supplement this fault test using filesystem permission tests or an injectable temp-file factory. Never rely on `chmod` in CI running as a privileged user where results may be inconsistent.

### Never Verify Resource Closure via GC

Never call `System.gc()` waiting for file handles to vanish. `InputStream`/`OutputStream` must be **closed explicitly**, not left to finalizers or cleaners. Tracking wrappers verify `close()` calls, while filesystem/file-descriptor metrics catch real leaks over repeated requests.

## 15. Download Tests: Verify Bytes Over HTTP Sockets, Not Only `MockMvc`

For large downloads, `MockMvc` checks headers, status codes, error mapping, and async dispatch, yet **proves neither TCP response streaming nor client disconnect behavior**. To test the network boundary, use `@SpringBootTest(RANDOM_PORT)` with a streaming HTTP client.

### Example Reading HTTP Body Without Buffering into `byte[]`

```java
import java.io.InputStream;
import java.net.URI;
import java.security.DigestInputStream;
import java.security.MessageDigest;
import java.util.HexFormat;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.http.HttpMethod;
import org.springframework.web.client.RestTemplate;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class DocumentDownloadHttpIT {
    @LocalServerPort int port;

    // Assumes fixture created a READY document with id, size, and sha256.
    void assertLargeDownload(UUID documentId,
            long expectedLength, String expectedSha256)
            throws Exception {
        String uri = "http://127.0.0.1:" + port +
            "/api/documents/" + documentId + "/content";

        RestTemplate http = new RestTemplate();
        MessageDigest sha = MessageDigest.getInstance("SHA-256");

        long byteCount = http.execute(
            URI.create(uri), HttpMethod.GET,
            null,
            response -> {
                assertThat(response.getStatusCode().value())
                    .isEqualTo(200);
                long copied;
                try (InputStream input =
                         new DigestInputStream(
                             response.getBody(), sha)) {
                    copied = input.transferTo(
                        java.io.OutputStream.nullOutputStream());
                }
                return copied;
            });

        assertThat(byteCount).isEqualTo(expectedLength);
        assertThat(HexFormat.of().formatHex(sha.digest()))
            .isEqualTo(expectedSha256);
    }
}
```

This is an **illustrative oracle helper**, requiring `UUID`, AssertJ, and real DB/storage fixtures. Because `RestTemplate.execute` with a `ResponseExtractor` streams `response.getBody()` inside the callback, the test avoids allocating a full-file array. If using another HTTP client, verify it streams rather than buffering the whole body before invoking your extractor.

### What `StreamingResponseBody` Tests Should Cover

| Test | Oracle | Still Unproved |
|---|---|---|
| 1 KiB download | Body bytes, `Content-Disposition`, content type, status | Large-file streaming |
| 64 MiB download | Total bytes and SHA-256 over real socket | Memory peak/RSS unless measured |
| Parallel downloads | Per-request byte integrity, pool doesn't exhaust | Thousands of concurrent clients |
| Download another tenant's ID | 403/404, zero secret bytes sent | Leaks in logs/CDNs |
| Storage file missing while metadata READY | Error contract or repair/alert | DB rollback not guaranteed |
| Source fails mid-response | Client detects partial transfer; stream closes | No clean "JSON error" after headers committed |
| Client cancels mid-download | I/O task terminates/stream closes; metrics cleaned up | All network reset modes if using only JDK client |

## 16. Mid-Download Cancellation: You Cannot Return JSON Errors After Headers Are Sent

Suppose the server starts sending HTTP 200 with `Content-Length: 1073741824` and writes 20 MiB, then the client closes the socket. The Spring callback sees `IOException: Broken pipe` or connection reset; the server **cannot reliably swap status 200 for 500** once headers have flushed.

The application should:

1. Ensure the source `InputStream` closes in `finally`/`try-with-resources`.
2. Never manually close the container-managed servlet `OutputStream`.
3. Track "transfer canceled / partial bytes" metrics separately from "storage read failure."
4. Never retry sending the entire response **into the same output stream** after partial bytes went out.
5. When clients need resume, support HTTP `Range` or an explicit download session protocol.
6. Separate "server started response" from "client acknowledged full receipt" in telemetry.

### Testing the Callback with a Faulting OutputStream

```java
import java.io.IOException;
import java.io.OutputStream;

final class AbortAfterOutputStream extends OutputStream {
    private long budget;
    AbortAfterOutputStream(long bytesUntilAbort) {
        budget = bytesUntilAbort;
    }

    @Override
    public void write(int b) throws IOException {
        if (budget <= 0) {
            throw new IOException("Synthetic client abort");
        }
        budget--;
    }

    @Override
    public void write(byte[] bytes, int off, int len)
            throws IOException {
        for (int i = 0; i < len; i++) {
            write(bytes[off + i]);
        }
    }
}
```

Calling `StreamingResponseBody.writeTo(new AbortAfterOutputStream(4096))` directly lets you verify the source `InputStream` closes even when the destination throws `IOException`. This checks the **callback's resource lifecycle** well, yet does not simulate real TCP disconnects; HTTP integration tests should add a real client aborting mid-body and observe server task completion and cleanup.

### Never Promise "Stream Closed Equals Client Received Everything"

A server can close its source because the copy loop finished and OS socket buffers accepted the bytes, without proof that the client processed or persisted every byte durably. For critical workflows, downloaders should verify content length/hash and acknowledge separately when required by contract.

## 17. Async Execution and Resources of `StreamingResponseBody`

Spring MVC `StreamingResponseBody` typically offloads body writing to async execution. Leaving the thread pool unbounded or sharing a general executor lets 1,000 slow downloads starve threads and streams.

### Configuring a Bounded Executor

```java
import java.util.concurrent.Executor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.web.servlet.config.annotation.AsyncSupportConfigurer;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
class StreamingMvcConfig implements WebMvcConfigurer {
    @Bean("documentStreamExecutor")
    ThreadPoolTaskExecutor documentStreamExecutor() {
        ThreadPoolTaskExecutor e = new ThreadPoolTaskExecutor();
        e.setCorePoolSize(8);
        e.setMaxPoolSize(16);
        e.setQueueCapacity(32);
        e.setThreadNamePrefix("document-stream-");
        e.initialize();
        return e;
    }

    @Override
    public void configureAsyncSupport(AsyncSupportConfigurer c) {
        c.setTaskExecutor(documentStreamExecutor());
        c.setDefaultTimeout(120_000L);
    }
}
```

This is an **illustrative configuration**; tune for your real workload rather than treating 8/16/32/120s as universal defaults. In Spring MVC, `configureAsyncSupport` affects other MVC async endpoints too, so isolate download runtimes or apply admission control where needed.

### When Requests Cancel or Time Out

Never assume a timeout immediately **interrupts a blocking storage read**. Depending on Servlet container, SDK, and transport, the callback may stay blocked until read/write fails or a socket timeout fires. Configure underlying timeouts (disk/network, S3 SDK read/acquire), monitor active streams, and test that resources close within reasonable bounds. A proxy returning `504` does not guarantee the app thread stopped reading the object.

### Never Hold Transactions or `EntityManager` Across Callbacks

Load metadata and evaluate authorization before returning the body. For download auditing, record events/intents at the appropriate reliability level—never keep lazy JPA entities alive onto callback threads. If tracking "download completed," define explicitly whether that means server copy finished or client confirmed receipt.

## 18. S3-Protocol Object Storage: Streaming Requires Length Awareness and Ownership

In multi-instance deployments, saving files on one pod's local disk prevents other pods from reading them. S3-compatible object storage decouples object lifecycle from pod instances, introducing a network boundary with HTTPS/TLS, credentials, retries, connection pools, upload-part lifecycles, and transient failures.

AWS SDK for Java v2 offers synchronous `S3Client`, `S3AsyncClient`, and transfer APIs. A single-object PUT streaming an input with **known content length**:

```java
import java.io.InputStream;
import software.amazon.awssdk.core.sync.RequestBody;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.PutObjectRequest;

void putKnownLength(
        S3Client s3, String bucket, String key,
        InputStream source, long actualKnownLength)
        throws Exception {
    try (source) {
        s3.putObject(
            PutObjectRequest.builder()
                .bucket(bucket)
                .key(key)
                .contentType("application/octet-stream")
                .build(),
            RequestBody.fromInputStream(
                source, actualKnownLength));
    }
}
```

**Condition:** In AWS SDK for Java **v2**, the stream length **must match** the exact number of bytes supplied. If longer or shorter, requests may truncate, hang, fail, or mismatch checksums depending on transport/SDK. With `MultipartFile`, `getSize()` reflects the parser-measured length, though the application should still verify upload outcomes and byte integrity.

**Never say "S3 SDK streaming" while ignoring hidden buffering:** for inputs of **unknown content length**, certain overloads or request factories may buffer the full body or stage it locally before sending. Choose multipart APIs, async transfer managers, or multipart-aware uploads rather than allocating whole-file `byte[]` buffers. Check the exact behavior of your SDK version.

### S3 Downloads Must Close the Response Stream

```java
import java.io.OutputStream;
import software.amazon.awssdk.core.ResponseInputStream;
import software.amazon.awssdk.services.s3.model.GetObjectRequest;
import software.amazon.awssdk.services.s3.model.GetObjectResponse;

void copyS3Object(
        S3Client s3, String bucket, String key,
        OutputStream destination) throws Exception {
    var request = GetObjectRequest.builder()
        .bucket(bucket).key(key).build();

    try (ResponseInputStream<GetObjectResponse> source =
             s3.getObject(request)) {
        byte[] chunk = new byte[64 * 1024];
        int n;
        while ((n = source.read(chunk)) != -1) {
            if (n > 0) destination.write(chunk, 0, n);
        }
        destination.flush();
    }
    // Never close destination if the HTTP container owns it.
}
```

Forgetting to close `ResponseInputStream` when a client cancels a download leaks connections in the S3 SDK's HTTP pool. Some SDK HTTP transports behave differently on **close after full EOF** vs. **abort before consuming the full body**; if cancellations are frequent, inspect your SDK/HTTP transport's `abort()` vs. `close()` semantics and test connection-pool recovery instead of assuming identical behavior.

### Timeouts and Retries

- Connection acquisition timeout: request waiting for a pooled socket in the SDK HTTP pool.
- Connection/TLS timeout: inability to establish HTTPS within budget.
- Read/socket timeout: object store stalls mid-download.
- Total attempt/call timeout: SDK requests may auto-retry; total duration must stay within the API budget.
- Retries: **GET** can often retry at the request level before HTTP headers flush to the client; **never splice bytes from two different object versions** after partial response delivery.
- PUT retries: account for key identity, object versions/checksums, and the possibility that storage already committed bytes before the client got an ACK.

The goal is not merely catching exceptions, but **releasing streams/HTTP connections, determining object state, and returning contract-accurate responses**.

## 19. Multipart Upload for Very Large Objects: Parts, Abort, and Complete

For huge objects or streams of unknown length, S3 Multipart Upload provides:

1. `CreateMultipartUpload` returning an `uploadId`.
2. `UploadPart` per part number; every non-final part must meet S3's minimum part size (typically 5 MiB per S3 API rules).
3. Tracking `partNumber` and `ETag`/checksums per SDK format.
4. `CompleteMultipartUpload` with the ordered list of parts.
5. On failure or abandonment, `AbortMultipartUpload` plus **lifecycle cleanup rules** for sessions killed before calling abort.

```mermaid
sequenceDiagram
    participant App as Upload service
    participant S3 as S3-compatible store
    participant DB as PostgreSQL
    App->>DB: Reserve upload session PENDING
    App->>S3: CreateMultipartUpload(key)
    S3-->>App: uploadId
    loop Bounded parts, never holding whole file
        App->>S3: UploadPart(uploadId, partNumber, bytes)
        S3-->>App: part ETag / checksum
    end
    App->>S3: CompleteMultipartUpload(parts)
    S3-->>App: Object complete
    App->>DB: Store size/hash, state READY
    Note over App,S3: Failure => abort or reconciler
```

### A Bounded-Memory Algorithm

```text
PART_SIZE = 8 MiB  (example, >= 5 MiB except final part)
MAX_IN_FLIGHT_PARTS = 3

while not EOF:
    read at most PART_SIZE bytes
    update full-object SHA-256
    upload one part, retain only etag/part number
    release part bytes once upload finishes

on all parts succeeding:
    complete multipart with ordered list
    confirm full-object properties/checksum as required

on exception/cancellation:
    best-effort abort multipart uploadId
    record cleanup task if abort fails
```

Uploading 3 parts × 8 MiB in parallel holds ~24 MiB of part buffers plus SDK/network overhead; never promise O(64 KiB) heap just because the input is an `InputStream`. Balance throughput against memory budget. For extreme file sizes, observe **maximum object limits, maximum part counts**, checksums, and compatible provider server-side encryption settings.

### Easy-to-Miss Bug: Complete Succeeds Yet HTTP Response Is Lost

If S3 finishes assembling the object yet the SDK misses the `CompleteMultipartUpload` response, retries must not blindly launch a brand-new upload and abandon the first object. Use session IDs, immutable object keys/versions, and `HeadObject`/checksum/status checks per policy to reconcile uncertain outcomes before finalizing metadata or cleaning up.

### Meaningful Multipart Tests Inject Faults at Multiple Stages

| Moment | Scenario | Oracle |
|---|---|---|
| Before `CreateMultipartUpload` | Invalid credentials/endpoint | No upload session or object |
| After create, before part 1 | Process exception | Aborted or visible to reconciler |
| Mid-way through part N | Network timeout | Never marked READY; retried/aborted per policy |
| After all parts uploaded, before complete | Crash | Object not READY; orphan multipart lifecycle cleans up |
| After complete, before DB READY | DB failure | Orphan object reconciled |
| After DB READY, client response lost | Client retry | Idempotency key/session returns prior result |
| During GET object | Output client aborts | S3 response stream closed/aborted; connection pool intact |

## 20. Testcontainers with S3-Compatible Storage: Testing Real HTTP Clients and Object Bytes

For S3 adapters, use a test-controlled MinIO/S3-compatible container or LocalStack matching compatibility needs. Keep **real AWS SDK calls over HTTP sockets** for PUT, HEAD, GET, and DELETE instead of mocking `S3Client` with Mockito.

Example JUnit skeleton using MinIO Testcontainers:

```java
import java.net.URI;
import java.util.UUID;
import java.io.InputStream;
import java.io.OutputStream;
import java.security.DigestInputStream;
import java.security.MessageDigest;
import java.util.HexFormat;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import software.amazon.awssdk.auth.credentials.AwsBasicCredentials;
import software.amazon.awssdk.auth.credentials.StaticCredentialsProvider;
import software.amazon.awssdk.core.sync.RequestBody;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.S3Configuration;
import software.amazon.awssdk.services.s3.model.*;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
class S3StreamStorageIT {
    static final String BUCKET = "it-documents";
    static final String ACCESS = "it-access";
    static final String SECRET = "it-secret-only";

    // Use a pinned image tag verified compatible with the SDK.
    @Container
    static final GenericContainer<?> minio =
        new GenericContainer<>(
            DockerImageName.parse(
                "minio/minio:RELEASE.2024-07-16T23-46-41Z"))
            .withExposedPorts(9000)
            .withEnv("MINIO_ROOT_USER", ACCESS)
            .withEnv("MINIO_ROOT_PASSWORD", SECRET)
            .withCommand("server", "/data", "--address", ":9000");

    static S3Client s3;

    @BeforeAll
    static void connect() {
        URI endpoint = URI.create(
            "http://" + minio.getHost() + ":" +
            minio.getMappedPort(9000));
        s3 = S3Client.builder()
            .endpointOverride(endpoint)
            .credentialsProvider(
                StaticCredentialsProvider.create(
                    AwsBasicCredentials.create(ACCESS, SECRET)))
            .region(Region.US_EAST_1)
            .serviceConfiguration(
                S3Configuration.builder()
                    .pathStyleAccessEnabled(true).build())
            .build();
        s3.createBucket(
            CreateBucketRequest.builder()
                .bucket(BUCKET).build());
    }

    @AfterAll
    static void releaseClient() {
        if (s3 != null) s3.close();
    }

    @Test
    void streamedPutGetMaintainsByteCountAndSha256()
            throws Exception {
        String key = "it/" + UUID.randomUUID();
        long length = 24L * 1024 * 1024;

        try (InputStream source =
                new GeneratedPatternInputStream(length)) {
            s3.putObject(
                PutObjectRequest.builder()
                    .bucket(BUCKET).key(key).build(),
                RequestBody.fromInputStream(source, length));
        }

        long headSize = s3.headObject(
            HeadObjectRequest.builder()
                .bucket(BUCKET).key(key).build())
            .contentLength();
        assertThat(headSize).isEqualTo(length);

        MessageDigest actual = MessageDigest.getInstance("SHA-256");
        long downloaded;
        try (var response = s3.getObject(
                GetObjectRequest.builder()
                    .bucket(BUCKET).key(key).build())) {
            DigestInputStream hashed =
                new DigestInputStream(response, actual);
            downloaded = hashed.transferTo(
                OutputStream.nullOutputStream());
        }
        assertThat(downloaded).isEqualTo(length);

        MessageDigest expected = MessageDigest.getInstance("SHA-256");
        try (InputStream synthetic =
                new GeneratedPatternInputStream(length);
             DigestInputStream hash =
                new DigestInputStream(synthetic, expected)) {
            hash.transferTo(OutputStream.nullOutputStream());
        }
        assertThat(HexFormat.of().formatHex(actual.digest()))
            .isEqualTo(
                HexFormat.of().formatHex(expected.digest()));
    }
}
```

**Prerequisites:** The project provides JUnit Jupiter, Testcontainers, AWS SDK for Java v2 (S3 module), AssertJ, Docker engine, and `GeneratedPatternInputStream` from Section 13. This snippet was **not built/executed in a repository**; verify the MinIO tag is pullable/compatible with your SDK and configure explicit health-endpoint readiness waits instead of relying on lucky startup timing. When testing a 24 MiB single PUT, confirm the runtime/object store supports that single-PUT limit.

### Evidence Obtained vs. Still Unproved

| Evidence Obtained | Not Yet Proved |
|---|---|
| HTTP SDK connects to a real MinIO container | Full parity with production AWS S3/IAM policies |
| 24 MiB PUT and GET bytes match SHA-256 | Multipart uploads >5 GiB |
| `ResponseInputStream` closed via `try` | Pool leak immunity under 1,000 aborts without stress tests |
| Dynamic mapped port and synthetic credentials | TLS/HTTPS certificate validation if MinIO uses plain HTTP |
| `HeadObject` length matches | PostgreSQL metadata transactions or Kafka scans |

MinIO and LocalStack are **protocol-level service doubles** ideal for CI isolation, yet they can differ from AWS S3 on IAM, encryption, versioning, lifecycle, redirects, consistency, and performance. Whenever changing those areas, add targeted provider contract/sandbox tests.

## 21. Full-Path Testing: API → Storage → PostgreSQL and Back

A thorough upload/download test requires **three real participants**:

```mermaid
flowchart LR
    T["JUnit HTTP client"] -->|"multipart/GET stream"| API["Spring Boot RANDOM_PORT"]
    API --> S["DocumentApplicationService"]
    S --> OBJ[("MinIO Testcontainers / test filesystem")]
    S --> DB[("PostgreSQL Testcontainers")]
    DB -.-> K["Outbox/Scanner if in scope"]
```

### Fixture Data and Setup

- PostgreSQL schema includes `documents`, tenant ownership, `READY`/`PENDING` states, and `Idempotency-Key` if retries are supported.
- MinIO bucket is created in test bootstrap with the endpoint injected via `@DynamicPropertySource` or equivalent Spring config.
- Every test uses its own `documentId`/`objectKey`/`Idempotency-Key`. Generate binary payloads via a stream generator rather than a 1 GiB `byte[]`.
- Configure isolated multipart limits and Servlet temp directories; never disable authentication/authorization when testing access control.

### Scenario A: Upload → Download Integrity

```text
GIVEN healthy PostgreSQL and object store
AND authenticated tenant-a user
AND 16 MiB data with known checksum
WHEN client POSTs multipart /api/documents to real HTTP server
THEN status 201 and matching documentId/sha256/size
AND DB documents(id) = READY, tenant_id=tenant-a
AND S3 HeadObject(key) = expected length
WHEN client GETs /api/documents/{id}/content
THEN HTTP 200; streamed body length and SHA-256 match source
AND no temporary part files remain
```

### Scenario B: Interrupted Upload

```text
GIVEN client begins streaming a large chunked body
WHEN client closes upload socket mid-way
THEN no READY row exists for that upload
AND no final object is published
AND temp/upload parts are cleaned up or backed by a durable cleanup task
AND active upload/stream counters return to baseline
```

With `MultipartFile`, the parser may reject or clean up before the application method runs; distinguish **whether the fault happened before or after the controller was invoked**. An aborted socket test will not verify application storage cleanup if the parser never handed a file to the controller.

### Scenario C: Database Commit Fails After Storage Succeeds

```text
GIVEN storage PUT succeeded and object exists
WHEN DB-B transaction transitioning to READY fails deterministically
THEN never return fake 201 "READY"
AND object is not publicly downloadable via unready ID
AND compensating cleanup or reconciler identifies the orphan object
```

To inject faults **right after storage succeeds**, hook the application orchestration layer or transaction boundary in test configuration rather than stopping PostgreSQL at request start (which would fail DB-A reserve before storage is ever written).

### Scenario D: Canceled Download

```text
GIVEN READY document with a 128 MiB object
WHEN client starts GET and cancels after a few MiB
THEN server does not hold the storage stream open indefinitely
AND S3 pool / HTTP connection resources return to steady baseline
AND READY metadata stays uncorrupted
AND restarting from scratch or via Range (if supported) yields valid checksums
```

Never treat a completed `GET 200` as proof of the cancellation path; actively abort connections and probe server metrics/resources.

## 22. Resuming Downloads with HTTP Range: Support It Fully or Don't Advertise It

Large downloads are often resumed after network drops via HTTP `Range`. However, the simple `StreamingResponseBody` in Section 9 **does not automatically handle** Range semantics; returning the whole file with status 200 causes clients to splice corrupt bytes or restart from zero.

### HTTP Statuses and Headers to Distinguish

| Request | Response When Range Supported | Meaning |
|---|---|---|
| GET without `Range` | `200 OK`, full object | Download from start |
| `Range: bytes=0-1023` | `206 Partial Content`, 1024 bytes | Leading slice |
| `Range: bytes=1048576-` | `206` from offset to EOF | Resume from existing offset |
| `Range: bytes=-4096` | `206`, trailing 4096 bytes | Suffix range |
| Range outside file bounds | `416 Range Not Satisfiable`, `Content-Range: bytes */N` | Invalid requested range |
| `If-Range` validator mismatch | Typically `200` full file per HTTP semantics | Prevents client from splicing segments across versions |
| `HEAD` | Headers/length/validators, **no body** | Helps client plan resume |

For a single-slice range:

```http
GET /api/documents/123/content HTTP/1.1
Range: bytes=1024-2047
If-Range: "object-version-7"
```

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 1024-2047/10000000
Content-Length: 1024
Accept-Ranges: bytes
ETag: "object-version-7"
```

This is a **protocol template**, not actual execution output. Serve the exact 1024 selected bytes and validate version/ETag; merely emitting `Accept-Ranges: bytes` without implementing Range handling creates a broken contract.

### Reading an Exact Slice Properly

On local files:

```java
try (var channel = java.nio.channels.FileChannel.open(
        path, java.nio.file.StandardOpenOption.READ)) {
    channel.position(startOffset);
    // Copy exact count bytes with a bounded ByteBuffer;
    // handle premature EOF and avoid reading past requested range.
}
```

On S3, `GetObjectRequest.range("bytes=1024-2047")` requests the desired byte slice. When calling `S3Client.getObject(...)`, validate the response content-range/length and close the stream normally. Never call `InputStream.skip(n)` once and assume it skipped `n` bytes: `skip` may skip fewer bytes and requires looping, seeking, or proper range APIs.

### Version-Change Race During Resume

Suppose a client downloads bytes 0–999,999 of version A, then the object at that key is replaced by version B. Resuming bytes 1,000,000–end from B produces a corrupted hybrid belonging to **neither version**. Mitigations:

- Use immutable object keys or explicit `versionId` when versioning is enabled.
- Enforce strong ETag/object-version validators and proper `If-Range` semantics; never pretend a multipart ETag is a SHA.
- Only serve `READY` downloads from a single confirmed object version.
- Test uploading version B between two range requests and assert the client never splices mismatched version bytes.

If resuming is not required and the server does not implement Range, **do not advertise `Accept-Ranges`**; let clients re-download cleanly under a simpler contract.

## 23. Security: Large Files Are a Distinct Attack Surface

Large-file testing goes beyond performance. Attackers exploit filenames, traversal, MIME spoofing, quotas, decompression bombs, metadata ownership, and denial of service.

### Path and Filename Validation

- **Never join `originalFilename` onto local paths**; use server-generated storage keys.
- Never rely on `Path.normalize()` alone if attackers can swap symlinks inside storage directories.
- Test long display names, `..`, Windows/Unix separators, CR/LF, NUL, confusing Unicode, and spoofed extensions.
- Use `ContentDisposition.attachment().filename(..., UTF_8)` or supported header encoders; never concatenate raw user input into `Content-Disposition`.
- When unzipping or converting archives, validate every entry stays inside the extraction root with no escaping links; cap file count, total expanded bytes, recursion depth, and CPU/time.

### MIME Types and Content Sniffing

A client-supplied `file.getContentType()` of `image/png` may hide an executable, script, or polyglot. Validate per domain using magic bytes, safe parsers, format allowlists, extensions, malware scanners, and malformed-file handling. Serving `application/octet-stream` with `attachment` lowers inline-execution risk yet **never replaces scanning or authorization**.

### Quotas and Resources

| Risk | Mitigation | Integration Oracle |
|---|---|---|
| Oversized multipart | Reverse proxy + servlet limits + actual byte counting | 413, no `READY` row, no temp leak |
| N concurrent uploads | Admission control, bounded threads, tenant quotas | No heap/FD/DB-pool exhaustion |
| Slow upload (Slowloris) | Read/header/request timeouts, proxy controls | Connection bounded and cleaned up |
| Slow download | Bounded async workers, storage read timeouts | Streams/threads never hang forever |
| Zip bomb | Expanded-bytes/entries/depth/ratio caps | Rejected before exceeding quota |
| Path traversal | UUID keys, secure root, filename validation | Nothing read/written outside root |
| Cross-tenant IDOR | DB authorization before opening storage | 403/404, no other tenant's body served |
| Upload scanner failure | `PENDING_SCAN`/`FAILED` state | File not `READY` before passing |
| Overbroad S3 presigned URL | Short TTL, exact key/version, method, scope | URL cannot touch other objects or work past expiry |

### Authorize Before Opening the Stream

`GET /api/documents/{id}/content` must confirm the principal owns **the document ID within their tenant** before retrieving the storage key. Even if asserting `HTTP 404` for another tenant's file, verify the storage adapter **was never called with that tenant's key** or at minimum zero bytes were sent. Choose `403` vs. `404` intentionally per anti-enumeration policy.

On upload, never read tenant ID or quotas from an arbitrary JSON field instead of the verified principal. Even if object keys include tenant prefixes, prefixes never replace database owner/ACL checks.

### Presigned URLs Shift the Trust Boundary

Applications can issue **presigned URLs** so browsers upload/download directly with S3 instead of proxying bytes through Spring. In that flow the backend never touches the byte stream, so backend tests must verify:

- Users/tenants receive the right object key and HTTP method.
- TTL, content length/checksum, and content type constraints match what signing/policies actually enforce.
- Clients only transition to `READY` after the backend **verifies the real object exists with matching properties**, never blindly trusting client "upload finished" claims.
- URLs never leak through logs/referrers or grant bucket-wide permissions.
- Retries and orphan multiparts still have cleanup paths.

Never claim "Spring closes the `InputStream` after upload" when bytes go **directly from browser to S3**: the boundary moved, and stream ownership belongs to the client/browser and storage service.

## 24. Byte Integrity: Checksums, Partial Writes, and Storage Corruption

With checksums, specify **which side computes and which side verifies**. A client-sent hash merely saved by the service without recomputation is not a meaningful integrity check.

### Three Types of Comparisons

| Comparison | What It Proves | What It Does Not Prove |
|---|---|---|
| Generated source hash == stored object hash | Bytes crossing storage adapter stayed intact | PostgreSQL metadata or public HTTP download |
| Source hash == HTTP download hash | End-to-end download bytes intact | Live provider matches test storage |
| Metadata hash == actual object hash | Metadata matches stored bytes | Object survives power loss or retention expiry |

### Checksum Mismatch Handling

```text
Client claims: SHA256 = A
Server streams actual bytes, computes = B
If A != B:
  reject per contract (4xx / domain error)
  do not mark READY
  remove temporary file / abort upload
  record sanitized integrity-failure metric
```

Write a test flipping **one single byte** between expected source and uploaded bytes. Tests comparing only file sizes will pass falsely on same-length corruption.

### ETag and Conditional Requests

`ETag` works as a representation validator when bound to the **actual content revision**. With S3 multipart/transforms/encryption, never treat `ETag` as the file's digest. When clients need SHA-256 verification, expose a dedicated metadata hash under proper access rules—never treating user-supplied hashes as truth without recomputation.

### Premature EOF (Truncated Reads)

If metadata records length 100 MiB while the file holds only 70 MiB, a `Content-Length: 100 MiB` response terminates early. Tests should verify:

1. Server/client detects received bytes < expected.
2. Server never records the download as completed.
3. Storage corruption is measured and handled per policy (quarantine/recheck) rather than serving truncated files as valid.
4. Source stream still closes on exceptions or early EOF.

With object versioning and replication, recording object version/checksum helps verify the right version was read; tests should query by explicit `versionId` instead of key alone.

## 25. Concurrency: Hundreds of Streams Exhaust Resources Before CPU

One downloader using a 64 KiB buffer is tiny, yet 1,000 concurrent downloads allocate at least 64 MiB of app copy buffers **plus threads, SDK buffers, file handles, and connections**. Under synchronous blocking `StreamingResponseBody` I/O, every slow client pins a worker thread.

### Budgeting Resources

Example budget:

```text
Max active download streams:       16
Per-stream Java copy buffer:       64 KiB
Approx. application copy buffers:  1 MiB
Per-stream S3 connections:         <=1 (blocking GetObject)
Async task queue capacity:         32
Overflow:                          429/503 or bounded queue per policy
```

Numbers are illustrative. Account separately for SDK HTTP connection pools, servlet output buffers, TLS buffers, thread stacks, and OS disk caches—never mistake 1 MiB for total service memory footprint.

### Targeted Load Tests

- 16 clients downloading distinct objects concurrently; every response hash must match.
- One ultra-slow client alongside healthy clients; service must prevent it from monopolizing all resources.
- Abort 8 clients mid-download; active streams, file handles, and connections return to baseline within deadline.
- Slow storage GET with a 4-connection pool; excess requests queue boundedly or fail per policy.
- Upload 20 distinct files concurrently; temp files and metadata never overwrite each other.
- Two clients retry the same `Idempotency-Key`; DB unique constraints preserve a single logical document.
- Concurrent upload and delete on the same document; state machine avoids `READY` pointing to a deleted object.

### Concurrent Tests with a Bounded `ExecutorService`

```java
int users = 12;
var pool = java.util.concurrent.Executors
    .newFixedThreadPool(users);
var gate = new java.util.concurrent.CountDownLatch(1);
var futures = new java.util.ArrayList<
    java.util.concurrent.Future<String>>();
try {
    for (int i = 0; i < users; i++) {
        futures.add(pool.submit(() -> {
            if (!gate.await(5, java.util.concurrent.TimeUnit.SECONDS)) {
                throw new IllegalStateException("Gate timeout");
            }
            return downloadAndComputeSha256ViaHttp(documentId);
        }));
    }
    gate.countDown();
    for (var f : futures) {
        assertThat(f.get(
            30, java.util.concurrent.TimeUnit.SECONDS))
            .isEqualTo(expectedSha256);
    }
} finally {
    gate.countDown();
    pool.shutdownNow();
}
```

This is a **sample test harness** requiring `downloadAndComputeSha256ViaHttp(...)`, `documentId`, `expectedSha256`, and imports; the helper must stream HTTP responses instead of calling `getForObject(..., byte[].class)`. The latch aligns near-simultaneous starts without claiming every thread hits peak overlap at the exact same nanosecond.

### Avoid Turning Tests into Uncontrolled Benchmarks

CI runners share CPU and Docker resources; asserting exact p99 latency or RSS in short tests turns flaky. Rather than asserting "all requests finish under 50 ms," enforce **bounded completion**, zero deadlocks, byte integrity, zero leaks, and consistent DB state. Quantitative perf/SLO benchmarks belong in stable, isolated load environments reporting percentiles alongside load parameters.

## 26. Observing and Diagnosing Resource Leaks

An endpoint returning 200 while leaking file descriptors or sockets will crash after hundreds of requests. Useful telemetry:

| Signal | Why Needed | Notes |
|---|---|---|
| `active_upload_streams` / `active_download_streams` | Spot unfinished streams | Decrement in `finally`; avoid going negative if callback never ran |
| `upload_bytes_total` / `download_bytes_total` | Throughput and partial transfers | Distinguish bytes read/written from client-acknowledged receipt |
| `upload_failures_total` by reason | Quotas, checksums, I/O, storage, DB | Never put raw filenames or tokens in metric labels |
| `temporary_files_count/bytes` | Spot orphans or full temp disks | Count only service-owned namespace |
| `storage_http_connections_leased` | S3 SDK pool connections not returned | Metric availability depends on transport/SDK |
| `open_file_descriptors` | OS-level leaks | Metrics differ across Windows and Linux |
| `async_stream_executor_active/queued` | Downloads saturating worker pool | Monitor queue timeouts and rejections |
| `storage_get_latency/put_latency` | Slow downstream network/SDK | Separate connect, first byte, completion |
| `time_to_first_byte` | Fast download start | Does not replace total transfer time |
| `download_canceled_total` | Client resets/cancels | Keep separate from storage corruption |
| `documents_pending_age` | Stuck uploads or scanners | Drive alerts/reconciler thresholds |
| `orphan_object_count/bytes` | Object storage and DB drift | Cleanup must spare in-flight uploads |
| `multipart_uploads_incomplete` | Abandoned S3 parts | Pair with lifecycle abort rules/TTLs |

Metric names are **suggestions**—Spring Boot does not emit these exact names automatically. Instrument with Micrometer/SDK/Prometheus per stack. Never log file bytes, sensitive paths, or PII-bearing filenames; use `documentId`/correlation IDs respecting logging policies and label cardinality.

### Leak Detection Must Exercise Failure Paths

Even if 100 successful GETs leave FD counts flat, 50 mid-stream client aborts can leak handles. Strong suites mix **success, failure, timeout, and cancellation**, asserting active streams return to baseline after terminal states. For the S3 SDK, check leased HTTP connections after cancels; for local FS, instrument `InputStream.close` and FD counts.

### "Active Streams == 0" Is Not Enough

If a callback decrements `active_streams` in `finally` without closing the underlying stream, the metric hits 0 while **masking a real leak**. Pair close tracking with SDK pool / OS handle probes and verify subsequent requests still succeed on a tiny connection pool.

## 27. Failure Test Matrix: Each Boundary Has Its Own Oracle

Instead of one giant test killing PostgreSQL, stopping MinIO, and dropping HTTP sockets simultaneously, inject **one targeted fault at one boundary** while keeping other dependencies healthy. Follow up with selected cross-boundary failure scenarios for recovery and consistency.

| ID | Context | Fault / When | Must Observe |
|---|---|---|---|
| `FILE-01` | Healthy local storage | Stream 48 MiB | Exact size/hash, input closed, no `.part` |
| `FILE-02` | Fresh local store | Source read fails after 256 KiB | No final object, temp deleted, input closed |
| `FILE-03` | 10 MiB quota | 12 MiB source | `FileTooLarge`, cleaned up, not `READY` |
| `FILE-04` | Temp dir permission/space error | Upload starts | Source still closes per ownership; controlled error |
| `FILE-05` | Destination FS lacks atomic rename | Publish | Fails loudly; never publishes partial object |
| `FILE-06` | Healthy Spring MVC multipart parser | Small file via HTTP | Right controller mapping and storage write |
| `FILE-07` | HTTP multipart limit = 8 MiB | 9 MiB body | HTTP 413 at right layer; no `READY`/orphan |
| `FILE-08` | Mid-upload from client | Close socket | Request/parser temp cleaned or durable orphan detection |
| `FILE-09` | DB `PENDING` committed | Storage PUT fails | `FAILED`/retry state, never `READY` |
| `FILE-10` | Storage finishes | DB `READY` transition fails | No false publish; object reconciled |
| `FILE-11` | `READY` committed, response lost | Client retries same `Idempotency-Key` | Single logical document; prior result returned |
| `FILE-12` | `READY` metadata + valid object | GET over HTTP socket | Bytes and SHA-256 match source |
| `FILE-13` | Tenant B's document | Tenant A GETs | 403/404; zero leaked body/metadata |
| `FILE-14` | 128 MiB downloading | Client aborts after a few MiB | S3/file input closed; active stream/pool recovered |
| `FILE-15` | Actual source < metadata length | Download | Client detects truncation; no fake success |
| `FILE-16` | Range-enabled download | GET `bytes=1024-2047` | 206, exact 1024-byte body, `Content-Range` |
| `FILE-17` | Out-of-bounds range | `bytes=999999999-` | 416, `Content-Range */N` |
| `FILE-18` | Object updated A → B | Resume with `If-Range: A` | Never splices A + B into one file |
| `FILE-19` | S3-compatible store | PUT/GET/HEAD 24 MiB | Exact key/length/checksum |
| `FILE-20` | S3 multipart | Fails uploading part N | Aborted or durable cleanup task |
| `FILE-21` | S3 multipart complete, DB error | Commit `READY` | No permanent orphan; reconciler/compensation |
| `FILE-22` | 16 download workers + slow clients | Concurrent GETs | Bounded queue/timeouts; zero leaks |
| `FILE-23` | Antivirus scanner transient failure | `PENDING_SCAN` | Blocks premature `READY` download |
| `FILE-24` | Concurrent delete and download | Simultaneous mutation | Clear snapshot/version/lease policy; never reads wrong object |
| `FILE-25` | Client sends traversal filename | Upload | Storage key stays inside root; display name handled safely |
| `FILE-26` | Controlled zip bomb fixture | Scan/extract | Aborts before exceeding `max-expanded-bytes` |
| `FILE-27` | Background scanner/outbox | `READY` + event published | Measure handler completion/DB state; outbox row != worker done |
| `FILE-28` | Restart after crash | Leftover `PENDING`/partial files | Recovery job detects and cleans up safely |

### Four Non-Interchangeable Oracle Layers

| Layer | Can Prove | Cannot Prove Alone |
|---|---|---|
| HTTP status/headers | Client-visible contract at start/completion | Stored/read payload integrity |
| Bytes + digest | End-to-end payload integrity | DB commit or access control |
| Storage metadata/object | Object exists with size, version, parts | User authorization or Kafka scan completion |
| PostgreSQL transaction/state | `READY`/`PENDING`/`FAILED` and tenant | Client received all bytes |
| Resource metrics + close tracking | Stream/connection cleanup | Correct bytes or non-stale object |
| Messaging/worker terminal state | Scanner/outbox consumer finished | Whether direct HTTP upload bypassed rules |

**Measurements must discriminate:** A test checking `201` without reading back misses corruption. A download with a valid checksum executed under another tenant's token is an authorization failure even though integrity passed. If `active_streams` returns to 0 while streams remain open, add explicit close, FD, and pool probes.

## 28. Running in CI: Temp Directories, Dynamic Ports, and Spring Context Lifecycle

### Suggested Suite Structure

| Suite | Real Dependencies | Purpose |
|---|---|---|
| `LocalBlobStoreIT` | `@TempDir` filesystem + Java streams | Size, hash, quota, close, cleanup |
| `DocumentControllerSliceTest` | MVC mapping, mock service | Multipart validation, headers, error mapping |
| `DocumentUploadHttpIT` | Spring Boot `RANDOM_PORT` + local test storage | Real HTTP multipart and parser behavior |
| `DocumentDownloadHttpIT` | Real HTTP server + storage | Streaming response bytes, hashes, cancels |
| `S3StreamStorageIT` | AWS SDK + MinIO Testcontainers | PUT/GET/HEAD, stream closure |
| `DocumentMetadataIT` | Spring service + PostgreSQL Testcontainers + storage | `PENDING→READY/FAILED`, compensation |
| `DocumentFullPathIT` | HTTP + MinIO + PostgreSQL | End-to-end upload, download, tenant state |
| `DocumentCrashRecoveryIT` | Durable metadata + FS/S3, restarted worker | Orphan detection and reconciliation |
| `DocumentScannerIT` | Scanner/worker + message bus if needed | Verdicts, `READY` transitions, retries |
| `DocumentLoadIT` | Controlled environment + metrics | Throughput, FD/pool/heap/resource limits |

A `@WebMvcTest` with mocked services skips Docker and runs fast—ideal for response-contract PRs. Changes to storage adapters require `LocalBlobStoreIT` or `S3StreamStorageIT`. Changes to transactions/reconciliation require PostgreSQL plus storage. Changes to Kafka/scanners must exercise workers/brokers per scope—never use `@MockitoBean` and claim the scanner executed.

### Dynamic Paths and Ports

- Use `@TempDir` for local files; **never** target shared host/production upload directories.
- In Spring TestContext, configure a dedicated storage root via test properties or test beans so two contexts never share one folder.
- For MinIO, read `getHost()` and `getMappedPort(9000)` from Testcontainers rather than hardcoding `localhost:9000` across parallel CI jobs.
- When Spring Boot also runs inside a Docker network, use **network aliases + internal ports** instead of host-mapped ports; `localhost` inside a container refers to that container itself.
- PostgreSQL Testcontainers supplies dynamic JDBC URLs/credentials via `@DynamicPropertySource` or `@ServiceConnection` per Spring Boot version.
- Verify object-store startup readiness and bucket creation before sending requests rather than guessing with random sleeps.
- If using class-scoped static `@Container` fields while Spring TestContext caches contexts across classes, align lifecycles or apply `@DirtiesContext` where genuinely needed so contexts never hold stopped container endpoints.

### Ownership-Scoped Cleanup in CI

| Resource | How to Clean | Avoid |
|---|---|---|
| Local files | `@TempDir` auto-cleans after test; adapter deletes partials | Wiping a shared suite root |
| Multipart parser temp | Servlet lifecycle + per-test temp location | Inspecting temp files before request finishes |
| PostgreSQL rows | Delete by `documentId`/tenant fixture or separate schema/container | Relying on test-thread rollback with HTTP servers |
| S3 objects | Test-specific prefixes and cleanup of owned keys | Deleting entire shared buckets |
| Multipart upload sessions | Abort/TTL/lifecycle cleanup | Leaving in-flight parts forever |
| `S3Client`/HTTP pools | Close client after suite/context; close response streams per request | Reusing closed singletons in later test classes |
| Async executors | Shut down when context closes | Leaving background stream tasks running past cleanup |
| Scanner/outbox workers | Disable when out of scope or await terminal state when in scope | Racing against rows/files under test assertion |

### Measuring Resources at the Right Precision

Windows handles deleting open files differently from Linux; using `Files.delete` alone to "prove a stream closed" behaves inconsistently across OSes. Combine adapter **close tracking** with end-to-end resource metrics instead of treating one OS behavior as universal proof.

Peak heap and RSS fluctuate with JIT, GC, and OS page caches. For correctness paths, first assert zero `getBytes()`/`readAllBytes()` calls on large files, zero OOM, exact byte counts, and stream closure; enforce quantitative memory limits via container caps and profiling in dedicated load pipelines rather than fragile assertions in unit CI.

### Example Streaming HTTP Multipart Request

JDK `java.net.http.HttpClient` supports passing an `InputStream`-backed `BodyPublisher`. For a single-part multipart upload, assemble three streams: small header, generated data stream, small trailer.

```java
import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.io.SequenceInputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.UUID;
import java.util.Collections;

String boundary = "it-boundary-" + UUID.randomUUID();
String header = "--" + boundary + "\r\n" +
    "Content-Disposition: form-data; name=\"file\"; " +
    "filename=\"large.bin\"\r\n" +
    "Content-Type: application/octet-stream\r\n\r\n";
String trailer = "\r\n--" + boundary + "--\r\n";
long testBytes = 16L * 1024 * 1024;

HttpRequest.BodyPublisher multipart =
    HttpRequest.BodyPublishers.ofInputStream(() -> {
        List<InputStream> parts = List.of(
            new ByteArrayInputStream(
                header.getBytes(StandardCharsets.UTF_8)),
            new GeneratedPatternInputStream(testBytes),
            new ByteArrayInputStream(
                trailer.getBytes(StandardCharsets.UTF_8)));
        return new SequenceInputStream(
            Collections.enumeration(parts));
    });

HttpRequest upload = HttpRequest.newBuilder()
    .uri(URI.create("http://127.0.0.1:" + serverPort +
        "/api/documents"))
    .header("Content-Type",
        "multipart/form-data; boundary=" + boundary)
    .timeout(Duration.ofMinutes(2))
    .POST(multipart)
    .build();

HttpResponse<String> response = HttpClient.newHttpClient()
    .send(upload, HttpResponse.BodyHandlers.ofString());
assertThat(response.statusCode()).isEqualTo(201);
```

**Conditions:** This snippet lives inside a JUnit HTTP integration test where `serverPort` comes from `@LocalServerPort`, `GeneratedPatternInputStream` is from Section 13, the web server permits 16 MiB requests, and auth tokens/tenant headers are configured if endpoints are protected. Because `BodyPublishers.ofInputStream` does not know total body length ahead of time, HTTP framing may use chunked transfer; some proxies block chunked uploads, so test real topologies. Small JSON responses can safely use `ofString()` without buffering the upload body in test-client RAM.

To test truncated uploads, inject an error in the input stream or cancel the client socket/request and verify the **server** handled the partial body cleanly. Never instantiate a 1 GiB `ByteArrayResource` and call it a "streaming" test when the client already buffered everything in RAM.

### Sample Run Commands (Not Executed During Documentation Authoring)

When using Maven Failsafe with `*IT` naming:

```bash
./mvnw "-Dit.test=LocalBlobStoreIT" verify
./mvnw "-Dit.test=S3StreamStorageIT" verify
```

When Gradle defines an `integrationTest` task:

```bash
./gradlew integrationTest --tests "com.example.files.LocalBlobStoreIT"
./gradlew integrationTest --tests "com.example.files.S3StreamStorageIT"
```

Tasks, plugins, and package names must exist in the real project. Maven `verify` may run other checks before Failsafe; Gradle `integrationTest` is not built in by default. **Inspect the JUnit report to verify test methods actually executed**, rather than mistaking green builds with 0 or skipped tests for coverage.

## 29. Practical Exercises: Proving Streaming, Cleanup, and Storage Consistency

**Context:** A Document API enforces: regular uploads up to 100 MiB; larger files via multipart/resumable flows; PostgreSQL metadata; S3-compatible storage; mandatory scanning before download; and tenant-scoped read access. Clients may drop connections mid-transfer, and servers/workers may restart.

### Exercise 1 — Distinguish Three Meanings of "Streaming"

Given three snippets:

```java
byte[] all = file.getBytes();
storage.upload(all);
```

```java
try (InputStream in = file.getInputStream()) {
    storage.copyWithSmallBuffer(in);
}
```

```java
// Browser PUTs directly to an object-storage presigned URL.
// Backend receives a /complete callback when client finishes.
```

Answer:

1. Which snippet holds the full file inside a single `byte[]`?
2. Does the second snippet guarantee the Servlet container did not spool the entire file to disk?
3. In the third snippet, does the backend directly manage the upload stream?
4. For presigned uploads, what must be verified before marking the DB `READY`?

**Guidance:** (1) the first snippet buffers the whole file; (2) no, `MultipartFile` may already sit on temp disk; (3) no, browser and S3 own byte transfer; (4) verify object key, version, size, hash, quota, ownership, and scanner verdict per contract rather than trusting client claims.

### Exercise 2 — Large Local Storage and SHA-256

Implement `LocalBlobStore` using a 64 KiB buffer, `try-with-resources`, and temp publication.

Requirements:

- Create a 48 MiB `GeneratedPatternInputStream`.
- Save to `@TempDir` and assert `size == 48 MiB`.
- Stream-read the file back, compute SHA-256, and compare with the adapter's digest.
- Assert `source.wasClosed() == true`.
- Confirm zero `.part` files remain on success and no 48 MiB `byte[]` is allocated in the test.

**Guidance:** Sections 8 and 13 illustrate the structure. An implementation calling `readAllBytes()` might still pass at 48 MiB while violating the bounded-memory requirement; inspect code paths and stress-test under tight memory caps to prove bounded memory.

### Exercise 3 — Read Failure at Byte 256 KiB

Use `FailingAfterInputStream(256 * 1024)`:

1. Catch the `IOException` raised by the input.
2. Confirm `source` closed.
3. Verify the storage root holds neither a final blob nor a temp `.part` file.
4. If a `PENDING` DB row exists, confirm it moves to `FAILED` or is handled by the reconciler.
5. Repeat with output failures (disk full/permissions) and temp allocation errors.

**Guidance:** An adapter that only closes streams on the happy path fails this test. If cleanup throws a second exception, log/suppress cleanly without masking the root cause or pretending cleanup succeeded. Never rely on `System.gc()`.

### Exercise 4 — Real HTTP Upload and Parser Limits

Run `@SpringBootTest(RANDOM_PORT)` with temp spooling and an 8 MiB limit:

- Send a 1 MiB multipart request from JDK `HttpClient` → expect `201`, `READY` metadata, exact read-back bytes.
- Send 9 MiB → expect `413` per error contract with no `READY` document.
- Separate client disconnects **before the controller** from disconnects **after storage copying begins**; explain how to ensure faults hit the intended layer.
- Verify temp files, DB rows, and active streams return to baseline after each request.

**Guidance:** `MockMvc.multipart` cannot substitute for real HTTP sockets. When the parser rejects before the controller, the application storage adapter never runs—you can verify only parser/proxy cleanup. To inject faults past the controller, use a fault-injecting stream adapter, fault proxy, or raw streaming endpoint.

### Exercise 5 — 64 MiB Download and Client Cancel After 4 MiB

Create a `READY` document and read it via an HTTP `ResponseExtractor` computing SHA-256 on the stream.

Scenario A: read full body → matching length and hash.

Scenario B: cancel after 4 MiB → server closes the source `InputStream` and releases worker/SDK connections promptly. Add a reliable probe/hook recording callback completion instead of sleeping and guessing from status codes.

**Guidance:** Once headers commit, an `OutputStream.write` exception cannot turn the response into a "JSON 500." Record canceled transfer metrics, close sources, and support retries/resumes per contract.

### Exercise 6 — Non-Atomicity Between DB and Object Storage

Fill in expected states across failures:

| Fault | DB After Fault | Storage After Fault | Required Action |
|---|---|---|---|
| DB-A reserve fails | No `PENDING` | No object created | Never upload |
| Upload fails mid-way | `PENDING`/`FAILED` | Partial temp/parts | Cleanup, retry/`FAILED` |
| Object completes, DB-B `READY` rolls back | `PENDING` | Object may exist | Compensation/reconciler |
| `READY` commits, client response lost | `READY` | Complete object | `Idempotency-Key`/status lookup |
| DB deleted first, S3 delete times out | Row may be missing | Orphan object | `DELETING` state + retries |

**Guidance:** Never wrap filesystem/S3 inside PostgreSQL `@Transactional` claiming rollback deletes objects. Define auditable recovery procedures and orphan-age limits.

### Exercise 7 — S3 Multipart Fails on Part 3

For a 50 MiB file with 8 MiB parts against an S3-compatible endpoint:

1. Create a multipart session and upload parts 1 and 2.
2. Inject a network timeout during part 3.
3. Never call Complete as if all parts succeeded.
4. Best-effort `AbortMultipartUpload`; if abort fails, persist a cleanup task or rely on lifecycle rules.
5. Record `uploadId`, owner, age, and retry count (without logging credentials).
6. Assert no `READY` document exists based on just two parts.

**Guidance:** Multipart uploads do not auto-delete parts when the app process dies. Enforce abort/lifecycle policies, and measure object visibility and incomplete-upload listings per provider.

### Exercise 8 — Resuming a File After Object Replacement

A client downloads the first 1 MiB of version A, then the server saves version B at the same key. The client sends `Range: bytes=1048576-` and `If-Range: "etag-A"`.

Describe the proper response and why splicing half A + half B corrupts the file. Design a storage key/versioning strategy ensuring consistent resumes, and test valid `206` ranges alongside invalid `416` ranges.

**Guidance:** When validators mismatch, conditional Range semantics typically return the full `200` representation rather than a partial slice from B—or retain immutable object version A when policy allows. Never treat a multipart S3 ETag as a whole-file SHA-256 unless explicitly contracted.

### Exercise 9 — Security: Filenames, Tenants, and Zip Bombs

Test uploading `../../admin.csv`, a very long Unicode name, a file declaring `image/png` with non-PNG bytes, and a ZIP expanding thousands of times beyond compressed size.

Requirements:

- Nothing writes outside the storage root.
- Stored/displayed filenames never break `Content-Disposition`.
- Invalid formats/scanner rejections never reach `READY`.
- Tenant B's body is never served to tenant A, even when guessing `documentId`.
- ZIP decompressor stops within quota/time/depth limits without writing outside root.

**Guidance:** UUID storage keys mitigate traversal, yet DB ownership checks, path/symlink isolation, MIME/scanning, and post-decompression quotas remain essential. Client-declared content types never prove safety.

### Exercise 10 — Stress Testing 12 Concurrent Downloads and 6 Cancels

With a bounded async executor and storage client pool:

1. Start 12 HTTP clients behind a latch.
2. Let 6 finish downloading and cancel 6 mid-way.
3. Await terminal states (complete/cancel callbacks) without fixed sleeps.
4. Assert all 6 complete downloads match hashes, and canceled requests never leave active streams or leased connections growing.
5. Run 2 more downloads afterward to confirm the pool remains healthy.

**Guidance:** Measuring only `active_streams == 0` can mask unclosed file descriptors. Combine close tracking, pool metrics, and follow-up requests.

### Exercise 11 — Decoupling Scan Workers from Upload Tests

Document upload returns `202 Accepted` with `PENDING_SCAN` and writes `DocumentUploaded` to a Kafka outbox. A worker stream-scans the file and marks `READY` or `REJECTED`.

Choose boundaries carefully:

- Upload tests need only PostgreSQL + storage + outbox, not necessarily Kafka.
- Worker tests need Kafka/consumers plus a scanner stub or real engine per scope.
- Full-pipeline tests must await event processing/terminal verdicts—never treat writing an outbox row as scanner completion.
- On scanner timeouts, input streams close, rows stay non-`READY`, and retry policies apply clearly.

**Guidance:** Stream closure and transactional consistency must be verified at **every consumer and adapter**, not inferred from HTTP upload tests.

### Exercise 12 — Writing an Evidence-Backed Coverage Report

Complete the template:

```text
Requirement: FILE-STREAM-003
Test: DocumentFullPathIT.uploadThenDownloadLargeFile
Real:
  Spring Boot HTTP server RANDOM_PORT
  Servlet multipart parser
  Java storage adapter + S3 SDK
  MinIO Testcontainers
  PostgreSQL Testcontainers + transaction manager
Stimulus:
  Streamed multipart body 16 MiB with synthetic random documentId
Evidence:
  201 response; database READY; object Head length;
  GET response exact size + SHA-256
Excluded:
  Provider AWS S3 IAM/TLS production, live antivirus,
  Kafka outbox consumer, process kill, 1 GiB memory stress
Residual:
  In-flight upload cleanup after OS crash;
  SDK pool leak on client abort; multi-instance races;
  resumable Range across versions
```

**Passing bar:** a reviewer can answer *which layers bytes traversed*, *which streams closed on error*, *when metadata committed*, and *what the test does and does not prove about real object storage and workers*.

### Exercise Acceptance Matrix

| Criteria Group | Mandatory Evidence |
|---|---|
| Data integrity | Size/hash across source, stored object, and HTTP download |
| Bounded memory | No whole-file `byte[]`; generated streams + bounded copy buffers |
| Resource lifecycle | Closed on success, read/write error, timeout, and cancellation |
| Temp cleanup | No uncontrolled partial temp files or unfinished multiparts |
| HTTP | Multipart limits/413, response headers, real streaming bodies |
| DB consistency | Transactional `PENDING→READY/FAILED`, orphan reconciliation |
| Storage | Real local FS or S3-compatible container per scope |
| Authorization | Tenant ACL before streaming; filename/path/MIME policies |
| Concurrency | Multiple streams and cancels do not exhaust pools/threads |
| CI | Dynamic ports, `@TempDir`, isolated fixtures, executed reports |

## 30. Checklist Before Marking File/Stream Integration Tests Complete

- [ ] Identified target boundaries: HTTP parser, service copy, FS/S3, DB metadata, scanner, or full pipeline.
- [ ] No `getBytes()` or `readAllBytes()` on large-file application request paths.
- [ ] Bounded chunk copy buffers used without claiming containers/SDKs use only that exact buffer.
- [ ] `MultipartFile` understood accurately: parsers may spool before invoking the controller.
- [ ] Quotas/limits enforced across proxy, servlet, application, and storage rather than trusting declared length alone.
- [ ] `InputStream` closes on success and every tested exception path.
- [ ] Application-opened `OutputStream` closes; container-owned servlet response output is not closed improperly.
- [ ] `StreamingResponseBody` opens streams inside its callback rather than returning already-closed references.
- [ ] JDBC/JPA transactions are never held open across long downloads.
- [ ] Length and SHA-256 are computed from **actual bytes** read and cross-checked as needed.
- [ ] Display filenames and storage keys are separated; raw original filenames never form paths.
- [ ] Filesystem root isolated; permissions/symlinks/traversal tested per threat model.
- [ ] Local uploads stage to temp files and publish cleanly without exposing half-written files.
- [ ] When atomic renames are required, unsupported-filesystem behavior is handled explicitly.
- [ ] Close + rename is not mistaken for power-loss fsync/durability without real fsync mechanisms.
- [ ] Partial temp files are deleted on exceptions, with recovery jobs for killed processes.
- [ ] S3 `ResponseInputStream` closes/aborts per SDK so HTTP connections never leak.
- [ ] Streamed S3 PUTs supply exact content lengths or use appropriate multipart transfers.
- [ ] Multipart uploads enforce abort/lifecycle cleanup rather than leaving incomplete parts forever.
- [ ] S3 ETag is never assumed to be SHA-256 or MD5.
- [ ] HTTP 201/200 assertions pair with byte-integrity and committed-state oracles, never status alone.
- [ ] Mid-download source errors and client aborts are tested explicitly without expecting status swaps after headers send.
- [ ] Async executors, request timeouts, SDK connect/read/acquire timeouts, and concurrent streams are bounded.
- [ ] `Range`/206/416/`If-Range` are implemented accurately whenever advertised.
- [ ] Resumes enforce object versions/validators so bytes from two versions never splice.
- [ ] Downloads verify tenant/owner and `READY` scan state before opening storage streams.
- [ ] MIME, extension, zip-bomb, and malware policies are enforced where required by the domain.
- [ ] PostgreSQL metadata and FS/S3 are treated as **two commit domains**, never atomic under one `@Transactional`.
- [ ] `PENDING`/`READY`/`FAILED`/`DELETING` states and compensation/reconcilers handle storage/DB drift.
- [ ] HTTP retries after lost responses use durable idempotency keys when preventing duplicate files.
- [ ] Scanners/outbox/Kafka are claimed tested only when consumers actually run with terminal oracles.
- [ ] Large-file fixtures stream-generate bytes instead of allocating hundreds of MiB in test arrays.
- [ ] JUnit `@TempDir`, namespaced object keys, DB fixture IDs, and Kafka topic/consumer isolation are enforced.
- [ ] Spring TestContext never reuses connections to stopped containers; mapped ports are dynamic.
- [ ] Mid-upload failures leave no `READY` rows or public objects; DB failures after S3 completion are handled.
- [ ] Tests exercise concurrent uploads/downloads, client cancellations, and post-failure resource cleanup.
- [ ] Metrics/logging separate byte counts, active streams, temp files, leased connections, and orphans without leaking PII/credentials.
- [ ] JUnit reports confirm target test methods actually ran (no skipped or 0-test false greens).
- [ ] Reports state unverified boundaries clearly: production storage, TLS/identity, CDN/proxy, scan engines, Kafka, or stress load.

## 31. Summary

**Large files, streaming, and post-processing resource closure** form an integration challenge spanning systems with very different semantics. Java `try-with-resources`, small copy buffers, and checksums lay the groundwork, yet production readiness demands recognizing that multipart parsers may spool, `StreamingResponseBody` executes asynchronously, S3 SDKs manage connection pools and multipart lifecycles, and PostgreSQL metadata **never commits atomically** with filesystems or object storage.

A trustworthy integration suite combines a **byte-level oracle** (size and SHA-256), a **resource-lifecycle oracle** (closure on success, exceptions, timeouts, and cancellations), and a **consistency oracle** (`READY`/`FAILED`/partial-object state across commits and crashes). Start with `@TempDir` and JUnit for local streams, progress to real HTTP sockets and MinIO/PostgreSQL Testcontainers for network and storage boundaries, and add workers, Kafka, or provider contract tests whenever they enter scope.

**Self-assessment questions:** If the server returned 200 yet the client received 10 MiB too little, how would you detect the truncated file? If object storage PUT finished yet DB commit failed, what cleans up the orphan object? If a user drops the socket mid-download from S3, when does `ResponseInputStream` close and return the connection to the pool? If 2 GiB flows through `MultipartFile.getInputStream()`, how do you know proxies or servlet containers did not spool the entire file first? Accurate answers rest on **resource boundaries and test evidence**, never on API names containing the word "stream."
