# Testing Create, Read, Update, and Delete File Flows Through an Adapter

## Learning Objectives

A user uploads an invoice file to the application. The API returns `201 Created`, yet reading it back yields an empty file; on update, the old version is deleted before the new version finishes writing; on delete, metadata in PostgreSQL disappears while the object stays in storage; or another user guesses an ID to download a document they do not own. These failures happen because **a file flow crosses multiple independent boundaries**: HTTP multipart, input validation, service logic, the metadata database, the storage adapter, and sometimes an object store over the network.

This lesson belongs to the **Files and Storage** chapter of the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module. Its goal is integration testing to verify real interactions across APIs, services, databases, messaging, and external dependencies using JUnit 5, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a stable CI suite.

After this lesson, you will be able to:

- Describe accurately **create, read, update/replace, and delete** file operations through a `StorageAdapter`, from the HTTP request down to the real bytes in storage.
- Distinguish **file contents (blob/object)** from **metadata** such as owner, tenant, display name, content type, checksum, and version.
- Build an adapter contract so services can work with either a local filesystem or S3-compatible object storage without coupling to provider details.
- Verify evidence after every operation: bytes, checksum, size, metadata, HTTP headers, authorization, version, and storage state.
- Understand why PostgreSQL transactions **do not automatically roll back file/object operations**; design staging, invariants, cleanup jobs, outbox, and reconciliation for partial-success failures.
- Write integration tests across Spring MVC + service + JPA/PostgreSQL Testcontainers + a real adapter; use `@TempDir` or an isolated test storage service where appropriate.
- Control risks from path traversal, filename injection, spoofed MIME types, oversized uploads, ZIP bombs, symlinks, IDOR, signed URLs, and mid-read/write failures.
- Organize reliable fixtures and cleanup for CI, including under concurrent uploads or asynchronous storage APIs.

## 1. A File Is Not Just a Database Row

Consider a document API with three layers of data:

1. **Logical file/resource:** a stable file ID such as `9f...`, used by clients and authorization checks.
2. **Metadata:** tenant, owner, display name, content type, byte length, SHA-256, version, ACTIVE/DELETING/DELETED status, and the current storage key.
3. **Blob:** the actual byte sequence stored on the local filesystem, S3/MinIO, or another storage provider.

Example metadata:

~~~json
{
  "id": "43d9d558-7c36-4b71-a82c-bd97552cc750",
  "fileName": "hoa-don-thang-12.pdf",
  "contentType": "application/pdf",
  "size": 98124,
  "sha256": "d0b4e4f30f09bcd3...",
  "version": 0,
  "status": "ACTIVE"
}
~~~

The SHA-256 value here is only a **shortened illustration**; a real hex-encoded SHA-256 digest is typically 64 characters long.

An internal storage key might look like:

~~~text
45bb358f-9fa9-4981-9905-f509e96568fa.blob
~~~

**Never use a client-supplied filename as a storage key or physical path.** User-submitted names can collide, contain `../`, OS path separators, unusual Unicode, reserved device names, or characters that make HTTP headers unsafe. Storage keys must be server-generated and treated as opaque internal identifiers.

### Different States of Success

| Observation | Actually Proves | Does Not Yet Prove |
| --- | --- | --- |
| Controller returns `201` | The HTTP path returned that status | Bytes were stored properly, DB committed, or file is readable |
| Repository `save()` was called | Intent to persist metadata | Whether DB actually committed |
| Adapter `put()` was called | Intent to store blob | Whether the provider received all bytes |
| Adapter returns receipt | Adapter reported write success | Whether DB metadata points to the right key |
| Storage `HEAD` or `exists` returns true | An object exists at that key per contract | Whether contents and checksum are right |
| GET returns `200` | Download response started/was constructed | Whether streamed bytes match uploaded bytes |
| DELETE returns `202` | System accepted deletion request | Whether blob has been physically deleted |

When writing tests, assert across **two or more layers** (API + database + storage) so a mock or stale state cannot accidentally turn a test green.

## 2. CRUD Flows to Test Through the Adapter

Example API:

| Operation | HTTP | Preconditions | Target Behavior |
| --- | --- | --- | --- |
| Create | `POST /api/files` multipart | User authorized to upload, valid byte stream | Write new blob key, commit metadata, return ID/ETag |
| Read metadata | `GET /api/files/{id}/metadata` | User authorized to read resource | Return right public metadata without exposing storage key |
| Download | `GET /api/files/{id}/content` | Same resource read permission | Return exact bytes and safe headers |
| Update content | `POST /api/files/{id}/revisions` multipart + `If-Match` | Owner authorized to write, non-stale version | Write new blob key, atomically swap metadata pointer, clean up old key |
| Delete | `DELETE /api/files/{id}` + `If-Match` | Owner authorized to delete, valid version | Logical delete followed by physical cleanup, return `202 Accepted` |
| Check deletion status | `GET /api/files/{id}/deletion` (per contract) | Owner/admin | Track whether deletion finished or is retrying |

Using HTTP `POST /{id}/revisions` is an illustrative choice to avoid inconsistent multipart PUT support across HTTP stacks. If an API uses `PUT /{id}/content` with a raw byte stream instead of multipart, you still need to test the same invariants for byte content, versions, and side effects.

### A Minimal State Machine

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE: Commit metadata after blob put
    ACTIVE --> ACTIVE: Replace: write new blob and swap key/version
    ACTIVE --> DELETING: Accept DELETE
    DELETING --> DELETED: Blob deletion confirmed
    DELETING --> DELETING: Transient delete error / retry
    DELETED --> [*]
~~~

In this example, the API treats both `DELETING` and `DELETED` as no longer downloadable. Physical deletion may happen later; hence HTTP `202` is more accurate than claiming physical deletion is already finished. If a product returns `204 No Content` after synchronous deletion finishes, tests must verify the blob is actually gone before the response returns.

## 3. End-to-End Architecture: HTTP → service → adapter → storage

~~~mermaid
flowchart LR
    C["HTTP client"] --> M["Spring MVC multipart controller"]
    M --> S["FileApplicationService"]
    S --> R["FileMetadataRepository"]
    R --> D["PostgreSQL"]
    S --> A["BlobStorageAdapter"]
    A --> L["Private filesystem root"]
    A -. "Production alternative" .-> O["S3-compatible object store"]
    S --> J["Cleanup job / outbox"]
    J --> W["Cleanup worker"]
    W --> A
~~~

Intentional design points:

- The controller handles HTTP transport, authentication/principal, request fields, and public responses.
- The service enforces tenant/owner authorization, workflows, optimistic versioning, metadata–blob ordering, and error mapping.
- The repository interacts with the metadata database within local transactions.
- The adapter performs only **byte operations**: put, open, delete, and exists/head if needed; it has no knowledge of HTTP principals or JPA entities.
- The cleanup worker completes non-atomic work across SQL and external storage.
- Local storage and S3 adapters share a common contract, yet tests must also verify implementation-specific characteristics.

If everything is crammed into a controller with `Files.write(...)` and a `repository.save(...)`, unit tests will struggle to catch partial-success, duplicate, and security bugs.

## 4. Defining the StorageAdapter Contract

Keep the interface small enough to swap implementations:

~~~java
import java.io.IOException;
import java.io.InputStream;

public interface BlobStorage {

    StoredBlob put(InputStream source, long maxBytes)
            throws IOException;

    InputStream open(String storageKey) throws IOException;

    boolean exists(String storageKey) throws IOException;

    void delete(String storageKey) throws IOException;
}

public record StoredBlob(
        String storageKey,
        long sizeBytes,
        String sha256
) {}
~~~

### Semantics to Specify Explicitly

| Method | Contract | Test |
| --- | --- | --- |
| `put` | Read full stream within limit, write new object under a **key generated by the adapter**, return key/size/SHA-256 of written bytes | Upload bytes containing nulls/Unicode and verify digest |
| `open` | Open read stream for valid key; throw error when object is missing or unreadable | Byte-for-byte download, missing blob |
| `exists` | Return true/false per storage semantics | After put, after delete; never rely on it as checksum proof |
| `delete` | Idempotent: repeating with same key does not error when object is already absent per chosen contract | Delete twice and inspect state |
| Any method | Accept only valid internal storage keys; forbid directory escape | `../`, absolute path, backslash, symlink |

**Do not** pass `MultipartFile` directly into the adapter if you want to reuse it from consumers, import jobs, or other HTTP endpoints. Multipart is a Spring MVC boundary type; the adapter should accept `InputStream`/`byte[]`/`Path` or a system-chosen stream abstraction.

### Explicitly Define What the Interface Does Not Guarantee

- `put` and `delete` **do not** participate in PostgreSQL transactions.
- `exists` may be unsuitable for deciding races under concurrency; never use `exists=false` followed by `put` as a distributed lock.
- Successfully opening a stream does not guarantee the client receives all bytes if the connection drops mid-transfer.
- S3 `403/404` responses, timeouts, multipart uploads, and versioning must be translated clearly by the adapter; do not map every failure to `FileNotFoundException`.
- If storage uses encryption, retention/object lock, or versioning, the contract must clarify what deleting a key means.

## 5. Defining Allowed Upload Data

Define an example contract:

- Maximum file size **10 MiB** (10 × 1,024 × 1,024 bytes).
- Zero-byte files are rejected in this use case.
- Only PDF/PNG are permitted by **business policy**.
- Display name at most 180 characters after normalization; never used as a path.
- Data is stored under server-generated key `{UUID}.blob`; duplicate display names can still coexist.
- `sha256` is computed from the **actual bytes** received by the adapter, never trusting client-declared checksums.
- Download API always returns `Content-Disposition: attachment` and `X-Content-Type-Options: nosniff`; choose content type reliably.
- Tenant/owner authentication and authorization are mandatory.

### Do Not Confuse Client-Declared MIME with Actual Content

A request may send:

~~~http
POST /api/files HTTP/1.1
Content-Type: multipart/form-data; boundary=...
Authorization: Bearer ...
~~~

A part:

~~~text
Content-Disposition: form-data; name="file"; filename="invoice.pdf"
Content-Type: application/pdf

%PDF-...
~~~

`MultipartFile.getContentType()` is a **client declaration**, not proof that the actual content is PDF. When protection is needed, inspect magic bytes/file format (and optionally antivirus/sandbox or safe decompression) on the received bytes. Never trust file extensions or MIME headers to decide a file is safe.

### Three Layers of Size Limits

1. Gateway/reverse proxy or server connector limits request size.
2. Spring multipart config sets upload thresholds; if rejected before the controller, tests must verify this layer's HTTP error.
3. The storage adapter **counts actual bytes while streaming**, never trusting `Content-Length`/`MultipartFile.getSize()` alone.

Example configuration:

~~~yaml
spring:
  servlet:
    multipart:
      max-file-size: 10MB
      max-request-size: 12MB

app:
  storage:
    root: /var/private-files
    max-bytes: 10485760
~~~

`10MB` in some libraries may represent a different unit depending on syntax/runtime; `10485760` above is the exact 10 MiB limit used in this example. Tests should verify exact byte boundaries `max-1`, `max`, and `max+1` through the service/adapter; the HTTP layer may reject before reaching the adapter.

## 6. A Real Local Filesystem Adapter: Write to Temp File and Rename

The adapter uses a private directory, random keys, temporary files on the same filesystem, and `ATOMIC_MOVE` to avoid exposing partially written objects. Illustrative Java 17 code:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.*;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.UUID;

final class LocalBlobStorage implements BlobStorage {
    private final Path root;

    LocalBlobStorage(Path configuredRoot) throws IOException {
        Files.createDirectories(configuredRoot);
        // The directory must be privately owned by the service.
        root = configuredRoot.toRealPath(
                LinkOption.NOFOLLOW_LINKS);
    }

    @Override
    public StoredBlob put(InputStream source, long maxBytes)
            throws IOException {
        if (source == null || maxBytes <= 0) {
            throw new IllegalArgumentException(
                    "Invalid stream/limit");
        }

        String key = UUID.randomUUID() + ".blob";
        Path target = pathFor(key);
        Path temp = Files.createTempFile(
                root, "upload-", ".part");

        long count = 0;
        MessageDigest digest = sha256();

        try {
            try (OutputStream output = Files.newOutputStream(
                    temp, StandardOpenOption.WRITE)) {

                byte[] buffer = new byte[8192];
                int n;
                while ((n = source.read(buffer)) != -1) {
                    if (n == 0) {
                        continue;
                    }
                    if (n > maxBytes - count) {
                        throw new FileTooLargeException();
                    }

                    output.write(buffer, 0, n);
                    digest.update(buffer, 0, n);
                    count += n;
                }
            }

            if (count == 0) {
                throw new EmptyFileException();
            }

            // Same-directory atomic move: fail closed if the
            // filesystem does not support this requirement.
            Files.move(temp, target,
                    StandardCopyOption.ATOMIC_MOVE);

            return new StoredBlob(
                    key, count,
                    HexFormat.of().formatHex(digest.digest()));

        } finally {
            // Once move succeeds, temp no longer exists.
            Files.deleteIfExists(temp);
        }
    }

    @Override
    public InputStream open(String storageKey)
            throws IOException {
        return Files.newInputStream(
                pathFor(storageKey),
                LinkOption.NOFOLLOW_LINKS);
    }

    @Override
    public boolean exists(String storageKey)
            throws IOException {
        return Files.isRegularFile(
                pathFor(storageKey),
                LinkOption.NOFOLLOW_LINKS);
    }

    @Override
    public void delete(String storageKey)
            throws IOException {
        Files.deleteIfExists(pathFor(storageKey));
    }

    private Path pathFor(String key) {
        if (key == null
                || !key.matches(
                    "[0-9a-fA-F-]{36}\\.blob")) {
            throw new IllegalArgumentException(
                    "Invalid storage key");
        }

        Path result = root.resolve(key).normalize();
        if (!result.getParent().equals(root)) {
            throw new IllegalArgumentException(
                    "Key escapes storage root");
        }
        return result;
    }

    private static MessageDigest sha256() {
        try {
            return MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(
                    "SHA-256 not installed", ex);
        }
    }
}

class FileTooLargeException extends RuntimeException {}
class EmptyFileException extends RuntimeException {}
~~~

### Assumptions You Must Understand Before Using in Production

- `root` is a **private directory controlled by the service**; no untrusted user/process may create symlinks or rename files inside it. Key validation and `NOFOLLOW_LINKS` on reads mitigate path traversal/symlinks, but do not replace OS/filesystem permissions.
- `ATOMIC_MOVE` is atomic only if supported by the filesystem/FS provider; APIs may behave differently if the target already exists. Because UUID keys are freshly generated, collisions are extremely rare, yet production needs an explicit key-collision/`FileAlreadyExistsException` policy and must **never** intentionally overwrite objects. Test path failures and collisions in the adapter if write-once immutability is required.
- Atomic rename **does not mean durable fsync** across power loss; disk durability requires fsyncing files/directories per OS/filesystem if SLAs demand it. On an object store, you cannot use local `Files.move`; instead, use complete upload/multipart-finalize and dedicated policies.
- The temp file is deleted in `finally` even when oversized, empty, or move fails. A mid-process kill may leave `upload-*.part` files behind; run an age-conditioned sweep.
- `deleteIfExists` is chosen to be idempotent per contract, yet only deletes **service-generated keys**. If a symlink appears at a key because an attacker has write access to `root`, the primary bug is directory permissions; never expose `root` via static file serving.
- Regarding stream ownership, this `put` contract consumes the stream while the caller closes `source`; `MultipartFile`/controller/service closes the stream via try-with-resources.

### Test the Adapter Directly Before Testing HTTP

With `@TempDir Path root` and a `LocalBlobStorage(root)` instance:

- Upload `byte[]{0,1,2,-1}`: get size 4, matching digest, and `open` reads exact 4 bytes.
- Upload zero bytes: `EmptyFileException`, no leftover `*.part` or `*.blob`.
- Upload exceeding limit: `FileTooLargeException`, no "half-written" blob.
- Read nonexistent key: `NoSuchFileException` or a consistent exception translated by the adapter.
- Delete same key twice: no exception thrown, `exists=false`.
- Read `../secrets`, `/etc/passwd`, `..\\..\\secret`: rejected before touching the filesystem.
- Simulate move failure: do not leave a destination blob looking complete; clean up staging per contract.

**These tests verify the real filesystem adapter**, not a mocked `BlobStorage`. They verify local traits, yet **do not** prove an S3 adapter behaves identically.

## 7. PostgreSQL Metadata and Deletion States

Sample schema:

~~~sql
CREATE TABLE stored_files (
    id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    owner_sub VARCHAR(120) NOT NULL,
    display_name VARCHAR(180) NOT NULL,
    content_type VARCHAR(100) NOT NULL,
    storage_key VARCHAR(100) NOT NULL UNIQUE,
    size_bytes BIGINT NOT NULL CHECK (size_bytes > 0),
    sha256 CHAR(64) NOT NULL,
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('ACTIVE','DELETING','DELETED')),
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_files_owner
    ON stored_files(tenant_id, owner_sub, status);

CREATE TABLE blob_cleanup_jobs (
    job_id UUID PRIMARY KEY,
    file_id UUID NOT NULL REFERENCES stored_files(id),
    blob_key VARCHAR(100) NOT NULL,
    job_type VARCHAR(20) NOT NULL
        CHECK (job_type IN ('REPLACE_OLD','DELETE_FILE')),
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('PENDING','DONE','RETRY')),
    attempt_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ
);

CREATE INDEX idx_blob_cleanup_pending
    ON blob_cleanup_jobs(created_at, job_id)
    WHERE status IN ('PENDING','RETRY');
~~~

### Why Not Store Only `file_path` in the Table?

An absolute path couples metadata directly to the deployment environment and can leak disk layout. An opaque storage key lets you migrate from local filesystem to an S3 adapter while the API keeps stable file IDs. Never expose the storage key in JSON if clients do not need it.

### Why Not Delete the Row Immediately on DELETE?

When deleting the blob in storage fails transiently, deleting the row immediately erases the audit trail for retries/reconciliation and may leave an orphan blob containing sensitive data. In this example, `DELETING` acts as a tombstone; the cleanup job still references metadata to know which object to delete. Once physical deletion is confirmed, the worker transitions to `DELETED` and marks the job `DONE`, keeping or purging tombstones per retention/privacy policy.

**Security boundary:** As soon as `DELETING` commits, GET must stop allowing downloads even before physical deletion completes. Physical cleanup may be eventual, yet logical read permission must be revoked immediately.

## 8. Entity and Repository with @Version

Example Java metadata entity (Jakarta Persistence):

~~~java
import jakarta.persistence.*;
import java.util.UUID;

enum FileStatus {
    ACTIVE, DELETING, DELETED
}

@Entity
@Table(name = "stored_files")
class StoredFileEntity {
    @Id
    private UUID id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(name = "owner_sub", nullable = false)
    private String ownerSub;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    @Column(name = "content_type", nullable = false)
    private String contentType;

    @Column(name = "storage_key", nullable = false)
    private String storageKey;

    @Column(name = "size_bytes", nullable = false)
    private long sizeBytes;

    @Column(name = "sha256", nullable = false)
    private String sha256;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private FileStatus status;

    @Version
    private long version;

    protected StoredFileEntity() {}

    StoredFileEntity(
            UUID id, String tenantId, String ownerSub,
            String displayName, String contentType,
            StoredBlob blob) {
        this.id = id;
        this.tenantId = tenantId;
        this.ownerSub = ownerSub;
        this.displayName = displayName;
        this.contentType = contentType;
        this.storageKey = blob.storageKey();
        this.sizeBytes = blob.sizeBytes();
        this.sha256 = blob.sha256();
        this.status = FileStatus.ACTIVE;
    }

    void replace(
            String newName, String newType, StoredBlob blob) {
        if (status != FileStatus.ACTIVE) {
            throw new IllegalStateException("File not active");
        }
        this.displayName = newName;
        this.contentType = newType;
        this.storageKey = blob.storageKey();
        this.sizeBytes = blob.sizeBytes();
        this.sha256 = blob.sha256();
    }

    void markDeleting() {
        if (status != FileStatus.ACTIVE) {
            throw new IllegalStateException("File not active");
        }
        status = FileStatus.DELETING;
    }

    void markDeleted() {
        if (status != FileStatus.DELETING) {
            throw new IllegalStateException("Not deleting");
        }
        status = FileStatus.DELETED;
    }

    UUID getId() { return id; }
    String getTenantId() { return tenantId; }
    String getOwnerSub() { return ownerSub; }
    String getDisplayName() { return displayName; }
    String getContentType() { return contentType; }
    String getStorageKey() { return storageKey; }
    long getSizeBytes() { return sizeBytes; }
    String getSha256() { return sha256; }
    FileStatus getStatus() { return status; }
    long getVersion() { return version; }
}
~~~

~~~java
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

interface StoredFileRepository
        extends JpaRepository<StoredFileEntity, UUID> {

    Optional<StoredFileEntity>
        findByIdAndTenantIdAndOwnerSubAndStatus(
            UUID id,
            String tenantId,
            String ownerSub,
            FileStatus status);
}
~~~

**Never fetch a file with `findById(id)` and forget tenant/owner.** A valid ID belonging to someone else is not authorization to access it. When a `404` policy is desired to hide file existence, a scoped query like the one above both enforces data isolation and yields uniform responses for nonexistent and out-of-scope IDs.

### What Does @Version Protect?

`@Version` detects concurrent updates via optimistic locking when Hibernate executes SQL updates/deletes. It is not a distributed lock for storage. Two concurrent replace requests may **both create new blobs**, yet only one metadata transaction succeeds in swapping the pointer. The losing request's blob must be cleaned up, or it becomes an orphan.

## 9. Metadata Writer: Dedicated Database Transaction

Separate a `@Transactional` Spring bean to handle metadata commits, keeping the storage adapter outside long SQL transactions. Example create method:

~~~java
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record UserScope(String tenantId, String subject) {}

record FileInfo(
        UUID id, String fileName, String contentType,
        long sizeBytes, String sha256, long version
) {}

@Service
class FileMetadataWriter {
    private final StoredFileRepository files;

    FileMetadataWriter(StoredFileRepository files) {
        this.files = files;
    }

    @Transactional
    public FileInfo create(
            UserScope caller,
            String displayName,
            String safeContentType,
            StoredBlob blob) {

        StoredFileEntity row = files.saveAndFlush(
            new StoredFileEntity(
                UUID.randomUUID(),
                caller.tenantId(),
                caller.subject(),
                displayName,
                safeContentType,
                blob));

        return toInfo(row);
    }

    @Transactional(readOnly = true)
    public StoredFileEntity loadActive(
            UUID id, UserScope caller) {
        return files.findByIdAndTenantIdAndOwnerSubAndStatus(
                id, caller.tenantId(),
                caller.subject(), FileStatus.ACTIVE)
            .orElseThrow(FileNotVisibleException::new);
    }

    static FileInfo toInfo(StoredFileEntity row) {
        return new FileInfo(
            row.getId(),
            row.getDisplayName(),
            row.getContentType(),
            row.getSizeBytes(),
            row.getSha256(),
            row.getVersion());
    }
}

class FileNotVisibleException extends RuntimeException {}
~~~

Note that `loadActive` returns an entity outside the transaction; if only already-loaded scalar fields are read, it may work, yet production code should return an **immutable snapshot DTO** containing key/size/type/version instead of exposing a JPA entity to adapters/HTTP. A DTO prevents lazy-loading outside transactions and avoids references to concurrently mutated state.

`saveAndFlush` emits SQL early, yet **flush does not equal commit**. Calling `FileMetadataWriter` through a Spring proxy from a service **with no outer test/business transaction** typically commits before the method returns. If the method joins an outer transaction, that assumption no longer holds; design explicit transaction boundaries and verify after commit.

## 10. Create: Write Blob First, Commit Metadata Second

Example flow:

~~~mermaid
sequenceDiagram
    participant U as Client
    participant C as FileController
    participant S as FileApplicationService
    participant B as BlobStorageAdapter
    participant D as PostgreSQL
    U->>C: POST /api/files (multipart)
    C->>S: create(file, trusted caller)
    S->>S: Validate name, MIME, size, owner
    S->>B: put(bytes)
    B-->>S: StoredBlob(key, length, sha256)
    S->>D: Transaction INSERT metadata ACTIVE
    D-->>S: COMMIT
    S-->>C: FileInfo(id, version)
    C-->>U: 201 Created + Location/ETag
~~~

A simple orchestration service:

~~~java
import java.io.IOException;
import java.io.InputStream;

import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;

@Service
class FileApplicationService {
    private final BlobStorage storage;
    private final FileMetadataWriter writer;
    private final FileInputPolicy policy;

    FileApplicationService(
            BlobStorage storage,
            FileMetadataWriter writer,
            FileInputPolicy policy) {
        this.storage = storage;
        this.writer = writer;
        this.policy = policy;
    }

    public FileInfo create(
            MultipartFile part, UserScope caller)
            throws IOException {

        ValidatedFileInput input = policy.validate(
                part, caller);

        StoredBlob blob;
        try (InputStream source = part.getInputStream()) {
            blob = storage.put(source, 10L * 1024 * 1024);
        }

        try {
            // Writer is a separate Spring bean; transaction commits
            // before returning if there is no outer transaction.
            return writer.create(
                    caller, input.displayName(),
                    input.contentType(), blob);

        } catch (RuntimeException dbFailure) {
            // Best-effort cleanup without masking the original DB error.
            try {
                storage.delete(blob.storageKey());
            } catch (IOException cleanupFailure) {
                dbFailure.addSuppressed(cleanupFailure);
                // Production: alert + reconcile orphan blob.
            }
            throw dbFailure;
        }
    }
}

record ValidatedFileInput(
        String displayName,
        String contentType
) {}

interface FileInputPolicy {
    ValidatedFileInput validate(
        MultipartFile part, UserScope caller);
}
~~~

`FileInputPolicy` is the policy-layer abstraction to implement (display name, actual extension/MIME, size, owner, malware rules per product). A single check like `part.getContentType().equals("application/pdf")` is **insufficient**.

### Why Is This Still Not a Complete Atomic Transaction?

Between `storage.put` succeeding and metadata committing, there is a failure window:

1. The blob already exists.
2. The JVM/process crashes before INSERT/COMMIT.
3. No metadata row exists for the application to know who owns the blob.
4. An orphan object sits in storage.

A `catch` block only helps while code is still running; it **does not run on `kill -9`, power loss, or process crash**. Therefore, systems need **staging, reconciliation, or an orphan sweeper** keyed off object age/namespace and metadata to clean up orphans. With an external object store, lifecycle rules on staging prefixes and object tags can be used.

### Mandatory Create Tests

- `201`, `Location` header containing the file ID, and version `ETag`.
- DB metadata matches caller tenant/owner, display name, SHA, byte length, and `ACTIVE` status.
- Adapter returns/opens the exact **bytes** uploaded.
- Two uploads with the same display name produce **two distinct file IDs/storage keys**.
- Zero-byte or over-limit uploads are rejected with no partial blob or metadata left behind.
- When a PostgreSQL constraint or commit fails after `put`, best-effort blob cleanup runs, and reconciliation still covers the crash window if cleanup fails.

## 11. Read: Check Authorization and Read Back the Exact Byte Stream

Download flow:

~~~mermaid
sequenceDiagram
    participant U as Client
    participant C as FileController
    participant S as FileReadService
    participant D as PostgreSQL
    participant B as StorageAdapter
    U->>C: GET /api/files/{id}/content
    C->>S: loadVisibleFile(id, principal)
    S->>D: SELECT by id+tenant+owner+ACTIVE
    D-->>S: Storage key, checksum, size, safe name
    S->>B: open(storageKey)
    B-->>S: InputStream
    S-->>C: Stream + metadata
    C-->>U: 200 attachment + bytes
~~~

An illustrative HTTP endpoint using `InputStreamResource` to avoid loading the entire file into a `byte[]`:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.UUID;

import org.springframework.core.io.InputStreamResource;
import org.springframework.core.io.Resource;
import org.springframework.http.CacheControl;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

record FileDownload(
        String fileName,
        long size,
        long version,
        InputStream content
) {}

@GetMapping("/{id}/content")
ResponseEntity<Resource> download(
        @PathVariable UUID id,
        @AuthenticationPrincipal Jwt jwt) throws IOException {

    UserScope caller = scopeFromValidatedJwt(jwt);
    FileDownload file = fileService.open(id, caller);

    String disposition = ContentDisposition.attachment()
        .filename(file.fileName(), StandardCharsets.UTF_8)
        .build()
        .toString();

    return ResponseEntity.ok()
        .contentType(MediaType.APPLICATION_OCTET_STREAM)
        .header(HttpHeaders.CONTENT_DISPOSITION, disposition)
        .header("X-Content-Type-Options", "nosniff")
        .cacheControl(CacheControl.noStore())
        .eTag("\"v" + file.version() + "\"")
        .contentLength(file.size())
        .body(new InputStreamResource(file.content()));
}
~~~

**This is a controller method snippet**, not a complete class. It requires `@RestController`, `@RequestMapping("/api/files")`, the `fileService` field, `Jwt` imports, `@AuthenticationPrincipal`, and `scopeFromValidatedJwt` matching your security adapter. `fileService.open` must verify authorization via metadata before opening the storage stream, close the stream across the response lifecycle, and handle missing blobs per policy.

### Streaming Traits to Verify

- Large files must never be buffered wholly in heap via `getBytes()` creating a huge `byte[]`.
- Once an HTTP response starts sending bytes, a mid-stream I/O error can no longer turn into a clean JSON `502`; use metrics/tracing to detect truncated transfers.
- If metadata states size 100 KB while the actual blob has 60 KB, HTTP `Content-Length` will be wrong. Tests should cross-check length/digest and apply an integrity policy on read.
- `Content-Disposition` must be built/sanitized safely rather than concatenating raw filenames into headers.
- Avoid inline rendering of client-uploaded HTML/SVG/scripts under the application origin, especially when the content type is client-declared.
- For object-store streaming, close the remote body/response stream to return connections to the pool.
- Only enable `If-None-Match`/`Range` when the implementation supports stable semantics. Never advertise range support simply because a client sends the header.

### Missing Blob While Metadata Remains

An `ACTIVE` metadata row pointing to a missing `storageKey` is a **consistency violation**, not automatically "the user sent a bad ID." If the authorized resource has metadata yet the adapter reports the key missing, that is a storage/corruption error requiring detection and reconciliation; the API may return `502/503/500` per policy and log internally rather than masking a system failure as `404`.

## 12. Update: Write New Object First, Then Atomically Swap Pointer

**Never mutate the same storage key in place** if readers must never observe half-written files. Instead of overwriting:

1. Validate write permission and the metadata `If-Match` version.
2. Have the adapter `put` the **new blob under a new key**.
3. Inside one metadata transaction, check version, update `storage_key`, `size`, `sha256`, display name, and insert a cleanup job for the old blob.
4. Commit the transaction.
5. Worker deletes the old blob **after commit**, idempotently with retries.
6. If the metadata update conflicts or fails, clean up the new blob.
7. If the process crashes between put and commit, an orphan sweeper cleans up the new blob; if it crashes after commit before cleanup, the job ensures the old blob is deleted.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant S as FileService
    participant B as BlobStorage
    participant D as PostgreSQL
    participant W as Cleanup Worker
    U->>S: Update + If-Match "v3"
    S->>B: put(new bytes)
    B-->>S: newKey
    S->>D: Tx: compare version=3, set newKey, insert cleanup oldKey
    D-->>S: COMMIT version=4
    S-->>U: 200, ETag "v4"
    W->>D: Load pending cleanup oldKey
    W->>B: delete(oldKey)
    B-->>W: Success
    W->>D: Mark cleanup DONE
~~~

### Optimistic Concurrency with ETag and @Version

Suppose GET metadata returns `ETag: "v3"`. Two browser tabs edit simultaneously:

- Request A sends `If-Match: "v3"`, metadata commits version 4, returning `ETag: "v4"`.
- Request B still sends `If-Match: "v3"` and is rejected with **412 Precondition Failed**; A's contents are not overwritten.
- The new blob already uploaded by B before discovering the conflict must be cleaned up, even though the DB transaction rolled back.

Use a **strong opaque ETag** per the representation/revision contract. `"v3"` is illustrative; if a metadata version can change without changing bytes, it tags the **resource revision**, not necessarily the blob's SHA-256. Store the content digest separately. If the API requires `If-Match` and the client omits it, return `428 Precondition Required`.

### Do Not Rely on Version Checks Outside a Transaction

An anti-pattern:

~~~java
if (expectedVersion == row.getVersion()) {
    storage.overwrite(row.getStorageKey(), bytes);
    repository.save(row);
}
~~~

Two concurrent requests can both read the old version, overwrite the original object, and only then fail one DB commit. Readers may already have received corrupted bytes, and the losing request destroyed the winner's object. Choose **immutable blob keys + database CAS/@Version + cleanup**.

## 13. Delete: Logical Delete and Physical Cleanup Are Separate

A DELETE command may involve:

- Immediately hiding the resource from read endpoints (logical delete).
- Disallowing further updates.
- Persisting a durable cleanup job to delete the physical blob.
- Marking `DELETED` once the adapter confirms the key no longer exists.
- On transient storage errors, keeping retry/alerting rather than returning `204` implying physical deletion is complete when it is not.

~~~mermaid
flowchart TD
    A["DELETE /api/files/{id} If-Match"] --> B["DB tx: ACTIVE→DELETING + cleanup job"]
    B --> C["202 Accepted"]
    B --> W["Cleanup worker"]
    W --> D{"Adapter.delete(key) succeeds?"}
    D -->|No| R["PENDING/RETRY + backoff/alert"]
    R --> W
    D -->|Yes| E["DB tx: job DONE + metadata DELETED"]
    E --> F["GET content -> 404 per contract"]
~~~

### Deletion Invariants

- Immediately after `DELETING` commits, even the owner's `GET /content` is rejected per policy.
- No active metadata may point to a blob deleted **by a stale worker** after a concurrent update succeeded.
- `delete(key)` is idempotent; a worker crashing after delete but before marking `DONE` can safely retry.
- Concurrent update and delete must use a version guard; never let an old job delete the new blob by querying the current pointer.
- DB cleanup jobs always store the **exact old blob key** and job type, never just the file ID for the worker to look up and delete the current key.
- When deleting for GDPR/retention compliance, object-store versioning, backups, or replicas may retain data; enforce real erasure policies rather than just delete markers.

### Why Is Deleting the File Before DB Commit Risky?

If a worker or controller deletes the blob first and the DB transaction then rolls back, metadata remains `ACTIVE` while the file is gone. Writing the metadata tombstone + cleanup job first in one transaction blocks readers immediately and preserves recovery state. However, DB commit and blob deletion remain non-atomic; retries and reconciliation are still required.

## 14. HTTP Status Codes Must Accurately Reflect Storage and Metadata State

| Situation | Illustrative HTTP Status | Meaning |
| --- | --- | --- |
| Upload, metadata committed | `201 Created` | New file ID, `Location`, and `ETag` |
| GET metadata/content | `200 OK` | Exact version, bytes, and headers |
| Successful replace | `200 OK` | Metadata points to new blob, `ETag` incremented |
| Asynchronous delete | `202 Accepted` | Logically deleted; physical cleanup pending |
| Missing authentication | `401 Unauthorized` | Request lacks valid identity |
| Missing read/write scope | `403 Forbidden` | Principal exists but lacks operation permission |
| File missing / wrong owner | `404 Not Found` | Per policy hiding resource existence |
| Missing required `If-Match` | `428 Precondition Required` | Client must supply revision |
| Stale version | `412 Precondition Failed` | Prevent overwriting another user's change |
| Over size limit | `413 Content Too Large` | Blocked at proxy/Servlet/adapter |
| Disallowed MIME | `415 Unsupported Media Type` | Format policy |
| Invalid file content format | `422 Unprocessable Content` | Payload violates contract |
| Storage timed out | `503 Service Unavailable` | Retry/reconcile without leaking internal paths |
| ACTIVE metadata, missing blob | `502` or `500` per contract | System consistency error; do not fake user 404 |

This is an **illustrative contract table**, not a mandatory rule for all APIs. With Spring Security Resource Server, `401`/`403` may be produced in filters before the controller; `@ControllerAdvice` handles remaining service/adapter exceptions. Assert status codes, headers, public error codes, and **what did or did not happen in the database and storage**.

Example public error response:

~~~json
{
  "type": "about:blank",
  "title": "Service Unavailable",
  "status": 503,
  "detail": "File storage is temporarily unavailable",
  "code": "FILE_STORAGE_TEMPORARILY_UNAVAILABLE"
}
~~~

Never return raw exceptions such as paths like `C:\\private\\storage`, private bucket names, access keys, stack traces, or raw cloud provider error bodies.

## 15. Sample Controller: HTTP CRUD Preserving Identity

The controller separates upload/download transport from the file service, extracting owner/tenant solely from the JWT **verified by security filters**:

~~~java
import java.io.IOException;
import java.net.URI;
import java.util.UUID;

import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;

@RestController
@RequestMapping("/api/files")
class FileController {
    private final FileApplicationService uploads;
    private final FileRevisionService revisions;

    FileController(
            FileApplicationService uploads,
            FileRevisionService revisions) {
        this.uploads = uploads;
        this.revisions = revisions;
    }

    @PostMapping(consumes =
            MediaType.MULTIPART_FORM_DATA_VALUE)
    ResponseEntity<FileInfo> create(
            @RequestPart("file") MultipartFile file,
            @AuthenticationPrincipal Jwt jwt)
            throws IOException {
        FileInfo result = uploads.create(
                file, trustedScope(jwt));

        return ResponseEntity
            .created(URI.create(
                "/api/files/" + result.id() + "/metadata"))
            .eTag(tag(result.version()))
            .body(result);
    }

    @PostMapping(
        path = "/{id}/revisions",
        consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    ResponseEntity<FileInfo> update(
            @PathVariable UUID id,
            @RequestHeader(HttpHeaders.IF_MATCH) String ifMatch,
            @RequestPart("file") MultipartFile file,
            @AuthenticationPrincipal Jwt jwt)
            throws IOException {
        FileInfo result = revisions.replace(
                id, trustedScope(jwt), ifMatch, file);

        return ResponseEntity.ok()
            .eTag(tag(result.version()))
            .body(result);
    }

    @DeleteMapping("/{id}")
    ResponseEntity<Void> delete(
            @PathVariable UUID id,
            @RequestHeader(HttpHeaders.IF_MATCH) String ifMatch,
            @AuthenticationPrincipal Jwt jwt) {
        revisions.requestDelete(
                id, trustedScope(jwt), ifMatch);
        return ResponseEntity.accepted().build();
    }

    private static UserScope trustedScope(Jwt jwt) {
        if (jwt == null
                || jwt.getSubject() == null
                || jwt.getSubject().isBlank()
                || jwt.getClaimAsString("tenant_id") == null) {
            throw new IllegalArgumentException(
                "Missing validated identity");
        }
        return new UserScope(
            jwt.getClaimAsString("tenant_id"),
            jwt.getSubject());
    }

    private static String tag(long version) {
        return "\"v" + version + "\"";
    }

    // GET /{id}/metadata and /{id}/content are implemented
    // using FileReadService, see Section 11.
}
~~~

`FileRevisionService`, `FileReadService`, and helpers are application components to implement per the lesson workflow; the snippet above is an illustrative controller, not a complete project. Even if a client sends `tenant_id` or `owner_sub` in form fields or JSON bodies, the controller **must never** trust them as identity.

Enforce security policies such as `SCOPE_files.read` for GET, `SCOPE_files.write` for POST/DELETE, and tenant/owner-scoped repository queries for every logical file ID.

## 16. Writer Transaction for Update and Delete

Neither operation may delete the blob before metadata commits. The writer performs only SQL updates and inserts the cleanup job:

~~~java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

class StaleFileVersionException extends RuntimeException {}

@Service
class FileRevisionWriter {
    private final StoredFileRepository files;
    private final JdbcTemplate jdbc;

    FileRevisionWriter(
            StoredFileRepository files, JdbcTemplate jdbc) {
        this.files = files;
        this.jdbc = jdbc;
    }

    @Transactional
    public FileInfo replace(
            UUID fileId, UserScope caller,
            long expectedVersion,
            String name, String type, StoredBlob newBlob) {

        StoredFileEntity file =
            files.findByIdAndTenantIdAndOwnerSubAndStatus(
                fileId, caller.tenantId(),
                caller.subject(), FileStatus.ACTIVE)
            .orElseThrow(FileNotVisibleException::new);

        if (file.getVersion() != expectedVersion) {
            throw new StaleFileVersionException();
        }

        String oldKey = file.getStorageKey();
        file.replace(name, type, newBlob);
        files.flush(); // SQL UPDATE + optimistic version

        jdbc.update("""
            INSERT INTO blob_cleanup_jobs
              (job_id, file_id, blob_key, job_type, status)
            VALUES (?, ?, ?, 'REPLACE_OLD', 'PENDING')
            """, UUID.randomUUID(), fileId, oldKey);

        return FileMetadataWriter.toInfo(file);
    }

    @Transactional
    public void requestDelete(
            UUID fileId, UserScope caller,
            long expectedVersion) {

        StoredFileEntity file =
            files.findByIdAndTenantIdAndOwnerSubAndStatus(
                fileId, caller.tenantId(),
                caller.subject(), FileStatus.ACTIVE)
            .orElseThrow(FileNotVisibleException::new);

        if (file.getVersion() != expectedVersion) {
            throw new StaleFileVersionException();
        }

        file.markDeleting();
        files.flush();

        jdbc.update("""
            INSERT INTO blob_cleanup_jobs
              (job_id, file_id, blob_key, job_type, status)
            VALUES (?, ?, ?, 'DELETE_FILE', 'PENDING')
            """, UUID.randomUUID(), fileId,
            file.getStorageKey());
    }
}
~~~

Conditions of the example: `@Version` is incremented by Hibernate/JPA during dirty checking and flush; the method runs through a Spring proxy against a real database with no outer transaction altering commit boundaries. `ObjectOptimisticLockingFailureException` or optimistic conflicts at flush/commit must map to `412` per contract; never rely solely on the Java `version` comparison, since two requests can still read the same stale version.

Service orchestration wrapping the writer:

~~~java
public FileInfo replace(
        UUID id, UserScope scope, String ifMatch,
        MultipartFile file) throws IOException {

    long expectedVersion = parseRequiredEtag(ifMatch);
    ValidatedFileInput input = policy.validate(file, scope);

    StoredBlob newBlob;
    try (var in = file.getInputStream()) {
        newBlob = storage.put(in, MAX_BYTES);
    }

    try {
        return writer.replace(
            id, scope, expectedVersion,
            input.displayName(), input.contentType(), newBlob);

    } catch (RuntimeException dbFailure) {
        try {
            storage.delete(newBlob.storageKey());
        } catch (IOException cleanupFailure) {
            dbFailure.addSuppressed(cleanupFailure);
            // Record metric/alert; orphan sweeper handles later.
        }
        throw dbFailure;
    }
}

public void requestDelete(
        UUID id, UserScope scope, String ifMatch) {
    writer.requestDelete(
        id, scope, parseRequiredEtag(ifMatch));
}
~~~

These are illustrative methods in `FileRevisionService`, requiring declarations for `storage`/`writer`/`policy`, `MAX_BYTES`, and a typed ETag parser. You may pre-check the version before `put` to avoid unnecessary blob writes, **but re-checking inside the transaction remains mandatory**.

Note: a stale request may already have uploaded a new blob before being rejected by the DB. Cleanup in `catch` is best-effort; process crashes require an orphan sweeper.

## 17. Cleanup Worker: Idempotent and Protecting Active Keys

~~~mermaid
flowchart TD
    A["Load pending/retry cleanup job"] --> B["Claim job via lease/CAS"]
    B --> C{"Is key deletable per metadata state?"}
    C -->|No| Q["Quarantine/alert invariant violation"]
    C -->|Yes| D["BlobStorage.delete(exact blob_key)"]
    D --> E{"Succeeded or key already absent?"}
    E -->|No| F["RETRY + backoff, keep job"]
    F --> A
    E -->|Yes| G["SQL: job DONE; DELETE_FILE -> DELETED"]
~~~

Core rules:

- The worker must use the job's **exact `blob_key`**, never querying "current storage key" and deleting it, since an update may have swapped the pointer.
- For `REPLACE_OLD`, verify the old key is no longer referenced by any `ACTIVE` metadata row.
- For `DELETE_FILE`, file metadata must be `DELETING` before physical deletion.
- With multiple workers, use claim/lease, `SELECT ... FOR UPDATE SKIP LOCKED`, or an equivalent mechanism; never hold a SQL transaction or row lock across slow network calls.
- Adapter `delete` is **idempotent**, allowing safe retries if the worker crashes after physical deletion but before marking `DONE`.
- When delete fails, keep `RETRY` status, increment attempt count, set next-attempt time/alert; never mark `DELETED`.
- If storage supports versioning, retention, or legal holds, `DeleteObject` may not purge all versions; define "deletion complete" accurately.

| Failure Window | Metadata | Blob | Recovery |
| --- | --- | --- | --- |
| `put` fails mid-stream | No new ACTIVE | Temp/part may remain | Clean up staging |
| Blob put OK, DB commit fails | No new pointer | Orphan blob | Best-effort cleanup/sweeper |
| Update DB commits, old delete fails | New pointer ACTIVE | Old blob remains | Job retry |
| DELETE metadata commits, blob delete fails | DELETING, GET blocked | Blob remains | Retry |
| Blob delete OK, mark job DONE fails | DELETING or pending job | Blob absent | Idempotent delete and finalize |
| ACTIVE metadata yet blob unexpectedly missing | ACTIVE | Missing | Integrity incident, reconcile/alert |

Do not confuse **logical deletion** with **physical erasure**; test both phases.

## 18. Full-Context Test: Spring MVC, PostgreSQL, Real Adapter

Example using JUnit 5 + Spring TestContext + PostgreSQL Testcontainers + an isolated local filesystem root:

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class FileCrudIntegrationIT {
    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    private static final Path ROOT = createRoot();

    private static Path createRoot() {
        try {
            return Files.createTempDirectory("file-crud-it-");
        } catch (IOException ex) {
            throw new UncheckedIOException(ex);
        }
    }

    @DynamicPropertySource
    static void storageConfig(DynamicPropertyRegistry registry) {
        registry.add("app.storage.root", ROOT::toString);
        registry.add("app.storage.cleanup.enabled",
                () -> "false");
    }

    @Autowired MockMvc mvc;
    @Autowired StoredFileRepository repository;
    @Autowired BlobStorage blobs;
    @Autowired JdbcTemplate jdbc;
    @Autowired com.fasterxml.jackson.databind.ObjectMapper json;

    private final List<UUID> fileIds = new ArrayList<>();

    // Subsequent @Test methods run in this class.
}
~~~

Integration prerequisites: the application must provide a `BlobStorage` bean configured from `app.storage.root`, implement policy/controller/metadata writer/cleanup worker, run PostgreSQL migrations before tests, and configure security appropriately. `@ServiceConnection` for PostgreSQL requires Spring Boot 3.1+. The test class creates no application files outside isolated temporary test directories while running.

**Important:** Never use `@AutoConfigureMockMvc(addFilters=false)` to test authorization. `MockMvc` simulates inbound servlet requests without opening a real socket port; for proxy upload size limits, HTTP chunking, or network disconnects, use a separate `RANDOM_PORT` test suite.

### Fixture-Scoped Cleanup

- Each test tracks the IDs and storage keys it creates. After replacements, also query `blob_cleanup_jobs.blob_key` before deleting rows.
- Stop or wait for async cleanup workers before cleaning up so late cleanup does not overwrite test state.
- Delete only the fixture's job and metadata rows respecting FKs, along with its blob keys/temporary files. Never wipe a shared directory or bucket.
- If a cached context still holds an adapter pointing to `ROOT`, do not delete `ROOT` before the context shuts down.
- Use unique `UUID`s/tenants under parallel execution; never assume DB sequences start at 1.
- Never wrap tests needing real commits in `@Transactional`; test-thread rollback hides `AFTER_COMMIT` bugs and does not affect worker threads.

## 19. Test 1: Upload Then Byte-for-Byte Download

A meaningful test compares **bytes**, not just HTTP status codes.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.*;

import java.io.InputStream;
import java.util.Base64;
import java.util.UUID;

import org.springframework.mock.web.MockMultipartFile;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

private static byte[] tinyPng() {
    return Base64.getDecoder().decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwC" +
        "AAAAC0lEQVR42mP8/x8AAwMCAO9Lw14AAAAASUVORK5CYII=");
}

private static org.springframework.test.web.servlet.request
        .RequestPostProcessor asUser(String permission) {
    return jwt().jwt(t -> t
        .subject("user-a")
        .claim("tenant_id", "tenant-a"))
        .authorities(new SimpleGrantedAuthority(
            "SCOPE_files." + permission));
}

@Test
void createAndDownloadHasIdenticalBytes() throws Exception {
    byte[] original = tinyPng();

    var result = mvc.perform(multipart("/api/files")
            .file(new MockMultipartFile(
                "file", "invoice.png",
                "image/png", original))
            .with(asUser("write")))
        .andExpect(status().isCreated())
        .andExpect(header().exists("ETag"))
        .andReturn();

    UUID id = UUID.fromString(
        json.readTree(
            result.getResponse().getContentAsString())
            .path("id").asText());
    fileIds.add(id);

    StoredFileEntity row = repository.findById(id)
            .orElseThrow();

    assertThat(row.getTenantId()).isEqualTo("tenant-a");
    assertThat(row.getOwnerSub()).isEqualTo("user-a");
    assertThat(row.getStatus()).isEqualTo(FileStatus.ACTIVE);
    assertThat(row.getStorageKey()).isNotEqualTo("invoice.png");
    assertThat(row.getSizeBytes()).isEqualTo(original.length);

    try (InputStream in = blobs.open(row.getStorageKey())) {
        assertThat(in.readAllBytes()).isEqualTo(original);
    }

    mvc.perform(get("/api/files/{id}/content", id)
            .with(asUser("read")))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "X-Content-Type-Options", "nosniff"))
        .andExpect(content().bytes(original));
}
~~~

This test assumes the class configures Spring Security JWT and `FileReadService`/download controller from Section 11. `with(jwt())` tests the permission matrix with a test principal, **not** production token signature/issuer/audience validation by the decoder.

Additional tests:

- Verify metadata SHA-256 via `MessageDigest` from original bytes, not only length.
- Two files with the same display name → two IDs/keys; never overwrite the old version.
- Binary payloads containing `0x00`, bytes >127, and compressed content; never convert bytes to `String` for comparison.
- Unicode filenames → properly encoded `Content-Disposition` without newlines or header injection.
- Reading back through both the adapter and HTTP must match identically.

## 20. Test 2: Update Creates a New Revision and Enqueues Old Key Cleanup

Run create → read `ETag: "v0"` → upload new revision. Tests should verify:

1. Returns `200` with incremented version ETag.
2. Metadata `storage_key` changes; `size_bytes`/`sha256` match new bytes.
3. Download returns the **complete new bytes**, with no leftover bytes from the old version.
4. Old key appears in a `REPLACE_OLD` cleanup job after DB commit.
5. After running the worker, the old key is deleted while the active key remains.
6. A request using the stale ETag gets `412`; the winning revision is preserved.
7. When metadata commit fails, the new blob is cleaned up or reconciled.

~~~java
@Test
void updateSwapsStorageKeyAndEnqueuesOldBlobCleanup()
        throws Exception {
    UUID id = uploadPngFixture("original.png");
    StoredFileEntity original =
            repository.findById(id).orElseThrow();
    String oldKey = original.getStorageKey();
    long version = original.getVersion();

    byte[] nextVersion = anotherValidPngFixture();

    mvc.perform(multipart(
                "/api/files/{id}/revisions", id)
            .file(new MockMultipartFile(
                "file", "v2.png", "image/png", nextVersion))
            .header("If-Match", "\"v" + version + "\"")
            .with(asUser("write")))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "ETag", "\"v" + (version + 1) + "\""));

    StoredFileEntity updated =
            repository.findById(id).orElseThrow();

    assertThat(updated.getVersion()).isEqualTo(version + 1);
    assertThat(updated.getStorageKey()).isNotEqualTo(oldKey);

    try (var stream = blobs.open(updated.getStorageKey())) {
        assertThat(stream.readAllBytes()).isEqualTo(nextVersion);
    }

    Integer pending = jdbc.queryForObject("""
        SELECT COUNT(*) FROM blob_cleanup_jobs
        WHERE file_id = ? AND blob_key = ?
          AND job_type = 'REPLACE_OLD'
          AND status = 'PENDING'
        """, Integer.class, id, oldKey);

    assertThat(pending).isEqualTo(1);
}
~~~

`uploadPngFixture` and `anotherValidPngFixture` are test-suite helpers that perform a valid upload, register the ID for fixture cleanup, and supply distinct valid PNG bytes. Do not assume these helper names are Spring APIs.

For real concurrency, use a barrier so two requests read version 0 together and race for the transaction; assert **only one revision commits** via `@Version` and the loser does not delete the winner's active blob. Never run two updates sequentially and claim you tested the race.

## 21. Test 3: Logical Delete Followed by Physical Cleanup

Disable the cleanup scheduler in the test context to observe both stages:

~~~java
@Test
void deleteHidesResourceBeforePhysicalBlobCleanup()
        throws Exception {
    UUID id = uploadPngFixture("delete-me.png");
    StoredFileEntity original =
            repository.findById(id).orElseThrow();
    String key = original.getStorageKey();

    mvc.perform(
            org.springframework.test.web.servlet.request
                .MockMvcRequestBuilders.delete(
                    "/api/files/{id}", id)
                .header("If-Match",
                    "\"v" + original.getVersion() + "\"")
                .with(asUser("write")))
        .andExpect(status().isAccepted());

    assertThat(repository.findById(id)
            .orElseThrow().getStatus())
        .isEqualTo(FileStatus.DELETING);

    mvc.perform(get("/api/files/{id}/content", id)
            .with(asUser("read")))
        .andExpect(status().isNotFound());

    // Blob may still exist because the worker has not run yet.
    assertThat(blobs.exists(key)).isTrue();

    cleanupWorker.runPendingOnce();

    await().atMost(java.time.Duration.ofSeconds(10))
        .untilAsserted(() -> {
            assertThat(blobs.exists(key)).isFalse();
            assertThat(repository.findById(id)
                    .orElseThrow().getStatus())
                .isEqualTo(FileStatus.DELETED);
        });
}
~~~

`cleanupWorker.runPendingOnce()` is an **illustrative test hook** to implement for triggering the cleanup worker on demand; it is not a built-in Spring method. In production, the worker may be driven by a scheduler, queue, or event consumer, yet tests benefit from an explicit trigger/synchronization hook rather than fixed sleeps.

If `delete` throws `IOException` once, metadata must remain `DELETING`, the job `RETRY`, and GET must return `404`; once storage recovers, a retry transitions state to `DELETED`. Re-running the worker must not delete a new object or fail when the old key is already gone.

## 22. Authorization, Path Traversal, and Dangerous Filenames

Tests must verify not only successful uploads, but also that **unauthorized users cannot read or delete anyone else's data**.

| Request | Principal | Expected |
| --- | --- | --- |
| Upload without token | Anonymous | 401, no blob/DB row |
| Upload with read-only scope | Authenticated | 403, no blob |
| Download user B's ID | User A, same tenant and read scope | 404 per owner policy |
| Download tenant B's ID | User A, tenant A, with read scope | 404; no bytes leaked |
| Replace another tenant's ID | Has write scope | 404, active blob unchanged |
| Delete another owner's ID | Has write scope | 404, no cleanup job created |
| Matching owner | Matching read/write scope | CRUD behaves per contract |

**Never expose storage keys** or serve the storage root via `staticResources`. Download endpoints must accept a logical ID and perform a scoped tenant/owner lookup **before** the adapter opens any blob. When presigned URLs are used, restrict key, method, expiry, and context per policy, and never log full signed URLs.

Test tricky names:

~~~text
../../tenant-b/private.pdf
..\..\Windows\system.ini
/etc/passwd
CON
báo cáo tháng 12.pdf
evil
Content-Disposition: attachment; filename=x
~~~

Expected: display names are validated/normalized/encoded; storage keys remain server-generated UUIDs, and no file outside the root is read, written, or deleted. Verify `NOFOLLOW_LINKS` and OS permissions when testing symlinks on supported platforms. If `root` is writable by untrusted processes, string-based path checks alone cannot prevent symlink races; lock down directory permissions at the OS level.

A client-declared `application/pdf` MIME does not prove the bytes are a PDF. Test renaming an executable to `invoice.pdf` and verify content validation rejects it. For ZIP/PDF parsers, test decompression limits and timeouts; if antivirus scanning is enabled, files must stay `SCANNING`/`QUARANTINED` until confirmed safe.

## 23. Fault Injection: Verifying State After Failures at Each Step

Some faults can be injected with a test-only storage decorator:

~~~java
final class FailingBlobStorage implements BlobStorage {
    private final BlobStorage delegate;
    private final java.util.concurrent.atomic.AtomicBoolean
            failNextDelete = new java.util.concurrent.atomic.AtomicBoolean();

    FailingBlobStorage(BlobStorage delegate) {
        this.delegate = delegate;
    }

    void failOneDelete() {
        failNextDelete.set(true);
    }

    @Override
    public void delete(String key) throws IOException {
        if (failNextDelete.compareAndSet(true, false)) {
            throw new IOException("Simulated storage failure");
        }
        delegate.delete(key);
    }

    @Override
    public StoredBlob put(InputStream stream, long maxBytes)
            throws IOException {
        return delegate.put(stream, maxBytes);
    }

    @Override
    public InputStream open(String key) throws IOException {
        return delegate.open(key);
    }

    @Override
    public boolean exists(String key) throws IOException {
        return delegate.exists(key);
    }
}
~~~

This is an illustrative fault decorator for a **sequential test context**. Under parallel tests, avoid global booleans; scope failures by file ID/key or per-test bean instances. Always reset injection state after each test.

| Failure Point | HTTP Assertion | DB + Storage Assertion |
| --- | --- | --- |
| Stream fails mid-upload | Normalized error | No ACTIVE metadata, no complete blob |
| Storage out-of-space/quota | 503/507 per contract | No new ACTIVE row |
| `put` OK, DB insert/commit fails | Error, not 201 | New blob cleaned up or swept |
| Blob missing while metadata ACTIVE | Storage error, no fake user 404 | Integrity incident logged |
| Replace DB optimistic conflict | 412 | Winner's active key unchanged; loser cleaned up |
| Old blob cleanup fails after replace | Replace still succeeds | New ACTIVE, old job retries |
| DELETE metadata committed, storage 503 | 202 per contract | DELETING, GET blocked, retry pending |
| Delete OK yet mark DONE fails | Does not corrupt logical state | Idempotent retry reaches DONE |
| Two workers pick same cleanup job | No erroneous duplicate effects | Lease/CAS protects; never deletes new key |

To test real DB failures, introduce controlled constraint/fault points in PostgreSQL Testcontainers and query state **after the transaction**; repository mocks are useful for unit tests but do not prove JDBC rollback behavior.

## 24. Concurrency: Simultaneous Read, Replace, and Delete

| Race | Allowed Outcomes | Bugs to Catch |
| --- | --- | --- |
| Two replaces with stale ETag | One commits; one gets 412 | Lost update or two active blobs |
| Concurrent replace and delete | One valid state transition | ACTIVE file pointing to deleted blob |
| Read started before update commit | May return complete old version per policy | Mixed old and new bytes |
| Read started after update commit | Exact new version | New metadata paired with old bytes |
| Read after delete commit | 404/410 per policy | Still downloadable because physical blob exists |
| Stale cleanup job runs after new update | Deletes exact old key | Deletes current active blob |
| Two cleanup workers on same job | Idempotent delete, one marks DONE | Race causing wrong deletion |
| Two uploads with same display name | Two logical IDs/keys | Overwrite by filename |

A stream already opened prior to a replace/delete may continue reading depending on the filesystem/provider. If the contract requires in-flight downloads of old revisions to finish, retain old blobs for a **grace period**, reference count, or lease before deleting. On S3, account for versioning/retention and active GETs. Never assume `Files.delete` behaves identically for open files on Windows and Linux.

Use test barriers/latches to hold execution right at the race point; avoid `Thread.sleep` hoping thread scheduling reproduces it. Verify outcomes across bytes, versions, and cleanup jobs.

## 25. S3-Compatible Adapter: Provider-Specific Behavior to Test Separately

Even behind the same `BlobStorage` interface, S3/MinIO differs from a local filesystem:

| Contract | Local FS | S3-Style Object Store |
| --- | --- | --- |
| Put | Write temp then move | `PutObject` or multipart complete |
| Read | `InputStream` from file | Remote `GetObject` response stream |
| Exists | `Files.isRegularFile` | `HeadObject`, permission/404 semantics |
| Delete | `deleteIfExists` | `DeleteObject` may create a delete marker |
| Checksum | SHA-256 computed on stream | Independent SHA-256; S3 ETag is **not** always MD5/digest of logical bytes |
| Update | Put new key, DB pointer swap | Put new key, DB pointer swap |
| Transient failure | `IOException`/disk quota | Network/TLS/403/429/503/timeout |
| Cleanup | Old file/temp files | Aborted multipart uploads, old object versions |

What to test via MinIO/LocalStack **Testcontainers** when production uses S3-compatible storage:

- Test-created bucket, dynamic endpoint/port, and test-only credentials.
- Upload/download matching exact bytes, size, and app-computed SHA-256.
- Missing object vs. access denied not misclassified as the same error.
- Multipart upload and abort on mid-part failure.
- Timeouts, provider 5xx responses, and retry budgets.
- Bucket versioning/retention: `DeleteObject` may not delete older versions.
- Presigned GET/PUT expiry and scope without leaking unauthorized buckets/keys.
- Never use real production buckets or credentials in CI.

Example reading an object with AWS SDK for Java 2.x:

~~~java
import software.amazon.awssdk.core.ResponseInputStream;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.GetObjectRequest;
import software.amazon.awssdk.services.s3.model.GetObjectResponse;

ResponseInputStream<GetObjectResponse> stream =
    s3Client.getObject(GetObjectRequest.builder()
        .bucket(testBucket)
        .key(storageKey)
        .build());

try (stream) {
    // Read/stream bytes and always close the stream to return
    // the HTTP connection to the client pool.
}
~~~

Production adapters must configure endpoint, region, path-style, TLS, and credentials per provider. Never copy S3 logic into a local adapter and assume identical guarantees. Different S3-compatible providers can diverge from Amazon S3 on consistency and versioning; integration tests must verify the actual backend your system relies on.

## 26. Presigned Uploads, Scanning, and Asynchronous Completion

A system may issue a URL for browsers to upload directly to object storage:

~~~mermaid
flowchart LR
    A["POST /upload-sessions"] --> B["DB: PENDING session"]
    B --> C["Presigned PUT URL"]
    U["Client"] --> C
    C --> O["Staging object"]
    U --> D["POST /upload-sessions/{id}/complete"]
    D --> E["Verify HEAD/GET length/checksum/ownership"]
    E --> F["Scan/validate"]
    F --> G["DB: ACTIVE metadata"]
    G --> H["Cleanup expired sessions"]
~~~

Tests must prove:

- Issuing a URL **does not** mean the object exists yet.
- Clients cannot alter key, bucket, or tenant in the complete request.
- Completion succeeds only after the object actually exists and size/checksum match.
- If the malware scanner times out or flags a threat, the file stays `QUARANTINED`/`PENDING` and cannot be downloaded.
- Expired URLs, altered methods, oversized content lengths, or out-of-prefix keys are rejected per signed URL contract.
- If upload succeeds but the client never calls complete → staging objects are cleaned up after the deadline.
- Retrying complete does not create duplicate metadata rows or duplicate events.
- When DB commit fails after upload, orphan reconciliation still cleans up the object.

If emitting `FileUploaded`/`FileDeleted` events over Kafka, use a transactional outbox in the same DB transaction; test idempotent consumers with Kafka Testcontainers when messaging is part of the use case. A broker ack does not prove the file passed antivirus scanning or physical deletion.

## 27. Security and Sensitive Data

Scenarios that commonly need testing:

- **IDOR/BOLA:** a user holding someone else's ID cannot download or delete it.
- **Path traversal:** keys/names containing `../` or absolute paths never escape the root.
- **Symlink attack:** private root, adapter refuses symlinks per policy, proper OS permissions.
- **Content-type spoofing:** `file.pdf` whose real bytes are HTML/script/executable.
- **Content-Disposition injection:** filenames containing CRLF or header-like strings.
- **ZIP bomb:** limit decompressed bytes, entry count, recursion depth, and time when handling archives.
- **Upload flood:** per-user/tenant total quotas, request limits, rate limiting.
- **Credential leakage:** never log signed URLs, `Authorization` headers, or object-store access keys.
- **Storage retention/versioning:** logical deletion does not guarantee backup/version erasure; obey data retention and legal-hold rules.
- **Untrusted SVG/HTML:** never serve inline under an origin holding session credentials; use `attachment`/`nosniff` or a separate download origin.
- **Malware scan:** quarantined objects must remain non-downloadable until cleared as safe.

Never use `originalFilename` as a physical path even after "replacing `../`", due to Unicode, device names, OS-specific separators, and races. Opaque server-generated keys plus server-side authorization are foundational.

## 28. CI Isolation and Testing Strategy

| Issue | Solution |
| --- | --- |
| Two tests share a storage root | Dedicated temp root/namespace; clean up exact keys |
| Kafka/cleanup worker runs late | Wait for terminal state/quiescence, disable scheduler, or trigger test hook |
| Test uses `@Transactional` for cleanup | Never expect test-thread rollback to undo worker/server commits |
| Unclosed file streams | Try-with-resources; ensure response completes |
| Test compares Strings instead of binary | Exact byte arrays or stream digest + length |
| Shared S3 bucket/credentials | Test-only bucket/prefix/credentials; never production |
| Tests use fixed IDs/sequences | Separate UUIDs/namespaces |
| Races from global fault flag | Fault injection keyed by `fileId` or per-test instance |
| Tests rely on sleep | Awaitility, barriers, bounded polling |
| DB migrations differ from production | PostgreSQL Testcontainers + Hibernate `validate` |
| Cached Spring context holds stale adapter | Manage container/root lifecycle or isolate context |
| Test wipes entire DB/storage | Delete only created fixtures; never `deleteAll` on shared resources |

Split suites by purpose:

- Unit: filename/MIME/ETag parsers and policies.
- Adapter integration: local FS with `@TempDir` and S3-compatible provider with Testcontainers.
- Service/DB integration: Spring context + PostgreSQL for metadata/CAS/cleanup jobs.
- HTTP integration: `MockMvc`, plus `RANDOM_PORT` where socket/upload-limit/proxy behavior must be verified.
- Reliability integration: failed storage I/O, DB commit failures, concurrent replace/delete, and cleanup recovery.
- Security integration: auth/scopes/tenant/owner and presigned URLs when applicable.

## 29. Minimum CRUD Test Matrix

| Case | HTTP/Service | Database | Blob/Storage |
| --- | --- | --- | --- |
| Valid create | 201, ID/ETag | ACTIVE, matching SHA/size/owner | Exact bytes, new key |
| Same filename twice | Two IDs | Two rows | Two keys |
| Zero-byte/oversize | 4xx per policy | No new ACTIVE | No partial blob |
| Invalid MIME/content | 415/422 | No row | No blob stored |
| Put succeeds, DB fails | Normalized error | Not committed | Orphan cleaned up/reconciled |
| GET valid owner | 200 + exact bytes | Scoped ACTIVE lookup | Opens right key |
| GET wrong tenant | 404 | Unchanged | Never opens blob |
| Metadata ACTIVE, blob missing | Storage integrity error | Incident/reconcile | Missing blob detected |
| Replace valid ETag | 200 + incremented version | New pointer + old cleanup job | Complete new blob |
| Replace stale ETag | 412 | Winner pointer unchanged | Loser blob cleaned up |
| Concurrent replaces | One commits | CAS/`@Version` works | No overwrite |
| DELETE valid ETag | 202 | DELETING + cleanup job | May remain temporarily |
| GET after logical delete | 404 | DELETING | Returns no bytes |
| Worker delete succeeds | Job DONE | DELETED | Blob absent |
| Worker delete 503 | Retry/alert | DELETING/RETRY | Blob remains inaccessible |
| Worker crashes after delete | Recovery reruns | Eventually DONE | Idempotent delete |
| Cross-tenant attempts | 403/404 | Unmodified | Key neither opened nor deleted |
| Expired presigned upload | Cannot complete | Pending/expired session | Staging cleaned up |

An HTTP 201/200/202 assertion alone is not enough; tests must inspect **DB metadata and stored content/objects** to prove correctness through the adapter.

## 30. Practical Exercise

**Context:** A Documents API accepts uploads, reads files, creates new revisions, and deletes files. PostgreSQL stores metadata; a local filesystem adapter stores blobs in development/test and an S3-compatible adapter can be swapped in for production.

Tasks:

1. Define `BlobStorage.put/open/exists/delete` with error contracts, byte limits, checksums, and opaque keys.
2. Implement the local adapter using a private root, UUID keys, staging files, SHA-256, atomic rename, and strict path validation.
3. Create migrations for `stored_files` + `blob_cleanup_jobs`, an entity with `@Version`, and scoped repository queries.
4. Implement create via HTTP multipart → adapter put → metadata transaction commit, with best-effort cleanup and an orphan sweeper.
5. Implement GET metadata/content with tenant/owner authorization, exact bytes, and attachment/no-sniff/cache headers.
6. Implement multipart revision updates + `If-Match`, putting an immutable new blob key followed by a transactional pointer swap + cleanup job.
7. Implement DELETE transitioning to `DELETING`, returning `202`, with an idempotent cleanup worker transitioning to `DELETED` after adapter confirmation.
8. Use JUnit 5 `@TempDir` to test the local adapter: exact bytes, SHA, zero-byte, oversized, traversal, missing key, and repeated delete.
9. Use `@SpringBootTest + MockMvc`, PostgreSQL Testcontainers, and an isolated test root to test create → read → replace → delete.
10. Add tests for MIME spoofing, Unicode filenames, header injection, and cross-tenant/owner IDOR.
11. Inject storage put/delete failures, DB update conflicts, and worker failures; verify DB/blob/job state, not just HTTP status codes.
12. Test two concurrent updates with the same ETag using barriers and optimistic locking.
13. If production uses S3, add MinIO/LocalStack Testcontainers tests for Put/Get/Delete/multipart/permissions/versioning.
14. If using presigned uploads or antivirus, add `PENDING`/`SCANNING`/`QUARANTINED` states and corresponding tests.
15. Run the suite twice, clean up only owned IDs/keys, and verify no orphans remain past the deadline.

**Passing criteria:** Every CRUD operation has evidence across **the HTTP contract, database metadata, and physical bytes/objects**; versions are never lost under concurrency; deletes recover from storage failures; unauthorized access is blocked; and no orphan blobs are abandoned without cleanup/reconciliation.

## 31. Pre-Review Checklist

| Question | Expected Evidence |
| --- | --- |
| Are logical file ID, metadata, and blob separated? | Clear schema + adapter + controller |
| Does the adapter persist exact bytes and checksums? | Binary round-trip, SHA-256 assertions |
| Are oversized/zero-byte staging files cleaned up? | Negative stream tests |
| Are storage keys server-generated and private? | UUID keys, path validation |
| Are real MIME, filenames, and attachment headers enforced? | Content validation + header tests |
| Does download perform scoped tenant/owner lookup? | IDOR/cross-tenant tests |
| Are raw paths/buckets/credentials kept hidden? | Response/error shapes |
| Does create handle DB failure after put? | Orphan cleanup/sweeper tests |
| Does download distinguish missing blob from missing metadata? | Integrity error vs. resource 404 |
| Does update use immutable new keys, ETag, and CAS? | 412 stale, pointer swap, optimistic lock |
| Is old-key cleanup backed by a durable job? | Metadata transaction + cleanup row |
| Does logical delete block GET immediately? | DELETING + 404 |
| Is physical cleanup idempotent and retryable? | Failure injection + eventually DELETED |
| Does the worker avoid deleting current active keys? | Exact job key + guard |
| Do tests stream instead of buffering huge files? | `InputStream`/`Resource` + limits |
| Do concurrent read/update/delete have explicit policies? | Barriers, versioned bytes |
| Are there adapter tests against a real object store? | S3-compatible Testcontainers |
| Is S3 ETag not mistaken for SHA-256? | Independent app digest |
| Are presigned URLs expiry/scope-checked? | URL/complete validation |
| Does PostgreSQL run real migrations? | Testcontainers + schema validation |
| Do tests avoid rollback masking real commits? | Post-request queries, explicit cleanup |
| Does CI isolate roots/buckets/IDs/fault gates? | Temp paths, UUIDs, bounded polling |
| Is it clear storage and DB are non-atomic? | Partial-success recovery tests |

**Remember:** Testing file CRUD is not just checking whether the API accepts multipart requests. You must prove **bytes are stored intact, metadata points to the right version, users can only download/delete authorized documents, updates never corrupt committed versions, and deletes can finish after storage outages**. Since PostgreSQL and storage do not share a transaction, design cleanup/reconciliation and verify each boundary through real adapters and databases.
