# Partial Uploads, Network Failures, and Cleanup Behavior

> **Chapter:** Files and Storage  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Learning Scope:** Learn to design integration tests verifying real interactions across APIs, services, databases, messaging, and external dependencies. Practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a stable CI suite.

## Learning Objectives

After this lesson, you will be able to:

1. Trace the path of an **HTTP multipart upload**, server-side streaming, and direct-to-object-storage uploads; distinguish request completion, object existence, and verified metadata.
2. Design upload states such as **RECEIVING → READY**, **FAILED**, **CLEANING → ABORTED** and understand timeouts, cancellations, retries, and idempotency keys.
3. Analyze failure windows across **PostgreSQL transactions**, **S3-compatible object stores**, and HTTP responses; explain why **`@Transactional` does not roll back a PUT/DELETE object**.
4. Understand **single PUT**, **object-storage multipart uploads**, presigned URLs, upload parts, `CompleteMultipartUpload`, and `AbortMultipartUpload`; never confuse **S3 multipart uploads** with **HTTP `multipart/form-data`**.
5. Build **conditional cleanup**, leases/claims, and reconciliation to sweep orphan objects without deleting `READY` objects; understand lease limits when a stale writer still completes a `PUT` after a `DELETE`.
6. Write **JUnit, Spring TestContext, MockMvc, PostgreSQL Testcontainers, and MinIO/S3-compatible Testcontainers** tests verifying file bytes, SHA-256, metadata, retries, rollbacks, network failures, and real cleanup.
7. Protect filenames/keys, content types, size limits, credentials, tenant isolation, download policies, and test data in CI.

## 1. Why Is a Successful Upload Not Just HTTP 200?

Suppose an application accepts contract documents:

~~~http
POST /v1/uploads?uploadId=6fbd8537-cafe-4c42-9c4d-ff19842f6f01
Authorization: Bearer <token>
Content-Type: multipart/form-data; boundary=...

--...
Content-Disposition: form-data; name="file"; filename="contract.pdf"
Content-Type: application/pdf

<file contents>
--...--
~~~

The backend may need to:

1. Authenticate the caller and check tenant upload permissions.
2. Read the multipart request, enforce size limits, and validate format.
3. Persist metadata for an upload session in PostgreSQL.
4. Stream bytes to S3/MinIO or another file store.
5. Verify size and checksum.
6. Mark the upload ready for use.
7. Return a receipt to the client.

A test checking only **HTTP 201** can miss a missing file, a truncated file, half-written metadata, or a stored object nothing references. Conversely, an HTTP client timing out does not guarantee the object **was not saved**.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Upload API
    participant DB as PostgreSQL
    participant S as S3-compatible storage
    C->>A: POST multipart bytes + uploadId
    A->>DB: INSERT upload_sessions RECEIVING
    DB-->>A: COMMIT
    A->>S: PutObject bytes
    S-->>A: PUT acknowledged
    A->>DB: UPDATE status=READY, sha256, size
    DB-->>A: COMMIT
    A-->>C: HTTP 201 + upload receipt
~~~

**The happy path** must be verified across three layers: **the API response**, **the database metadata row**, and **the real object bytes in storage**. If the domain adds antivirus scanning, thumbnailing, video transcoding, or Kafka events, each step adds its own state and evidence.

### 1.1. Two Types of Multipart Easily Confused

| Concept | Purpose | Start / End |
|---|---|---|
| **HTTP `multipart/form-data`** | Sends form fields and one or more files from client to HTTP API | HTTP request with boundaries/parts |
| **S3 multipart upload** | Splits a large object into multiple parts in the object store under an S3-issued `uploadId` | `CreateMultipartUpload` → `UploadPart` → `Complete`/`Abort` |
| **Resumable upload protocol** | Lets clients resume chunks after disconnects | API protocols like tus or custom chunk protocols |
| **Single `PutObject`** | Sends one object in a single storage request | `PUT` object with key and payload |

An HTTP multipart request can be stored via **one** S3 `PutObject`. Conversely, a client can use presigned URLs to upload individual S3 parts without sending file bytes through Spring MVC. **Similar names do not imply identical retry or cleanup semantics.**

### 1.2. Distinct Outcomes You Must Separate

- **Client finished sending bytes:** the HTTP client/library may believe it wrote all bytes to the socket, yet the server has not necessarily processed or committed them.
- **Storage acknowledged PUT:** the object store accepted the object per its response or subsequent `HEAD`/`GET` verification.
- **Metadata READY:** the DB committed the state permitting the API to serve the file.
- **File processed by business pipeline:** antivirus, transcoding, or indexing completed if required by contract.
- **Client knows it succeeded:** the HTTP response reached the client; it can be lost after server commit.

Never collapse all of these into a single boolean `uploaded` without stating its exact meaning.

## 2. Upload Failure Windows

### 2.1. Failure Before PostgreSQL Creates a Session

~~~text
HTTP validation/authentication fails
  → no upload_sessions row created
  → PutObject never called
  → returns 400/401/403/413 per contract
~~~

Tests must verify **zero unexpected objects** and **zero metadata written**. Oversized files should be rejected as early as possible, while still protecting reverse proxies, HTTP parsers, and storage layers against exhausting resources before validation runs.

### 2.2. DB Created `RECEIVING`, Connection to Object Storage Drops

~~~text
HTTP multipart handled by servlet resolver
Controller → INSERT RECEIVING → COMMIT
Backend streams to S3 PutObject
Connection to object storage drops or times out
Upload row stays RECEIVING / may transition to FAILED
~~~

With **Spring MVC `MultipartFile`** in this example, the servlet multipart resolver usually reads/parses or spools the HTTP body **before the controller runs**. If the client drops **while sending the HTTP body to the servlet**, the controller may never execute and no DB session exists. The scenario above occurs **after `begin()` commits, while the backend transfers data to object storage**.

On **single PUT** storage, when the backend encounters an I/O failure, you cannot infer `PUT` definitely created no object. A connection can drop **after storage accepted all bytes** and before the caller receives the ACK. Verification or idempotent cleanup is required. With reactive/custom streaming endpoints that open a session before buffering the body, the timeline shifts and must be tested against that exact implementation.

### 2.3. Object Saved, Metadata Not Yet `READY`

~~~mermaid
sequenceDiagram
    participant A as Upload API
    participant DB as PostgreSQL
    participant S as Object store
    A->>DB: CREATE RECEIVING
    DB-->>A: COMMIT
    A->>S: PutObject
    S-->>A: 200 OK
    A->>DB: UPDATE READY
    DB--xA: Connection failure / rollback
    Note over DB,S: Object exists yet DB does not mark it READY
~~~

This is an **orphan candidate**: an object may exist while the DB does not recognize it as a ready file. **PostgreSQL transactions do not delete the object** when `UPDATE READY` fails.

### 2.4. `READY` Committed, Response to Client Lost

~~~text
Storage PUT succeeds
DB status=READY COMMITS
Server attempts to send 201, TCP connection cuts
Client sees timeout
~~~

If the client invents a new `uploadId` and retries, duplicate objects/metadata are created. If the client **retries the same `uploadId`**, the server can return the `READY` session's receipt without calling `PUT` again. That is why upload **idempotency keys** or status lookups matter.

### 2.5. Failures During Cleanup

~~~text
Upload expires → cleanup claims session
DeleteObject sent to S3
S3 deletes object yet response is lost
Worker retries DELETE
~~~

An **idempotent DELETE** on the same object key can safely rerun to clear the current key, **as long as no other writer is permitted to recreate an object at that key**. If a stale writer is still running and its `PUT` lands late, an earlier `DELETE` does not protect that object key forever.

## 3. State Matrix and Business Invariants

### 3.1. Minimal State Machine

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVING: INSERT session, commit
    RECEIVING --> READY: PUT acknowledged + DB finalize
    RECEIVING --> FAILED: Stream/storage error recorded
    RECEIVING --> CLEANING: Expired and claimed
    FAILED --> CLEANING: Expired and claimed
    CLEANING --> ABORTED: Delete/cleanup complete and DB marked
    CLEANING --> CLEANING: Lease expired, another worker reclaims
    READY --> [*]: Accessible per access policy
    ABORTED --> [*]: Retention/archival policy
~~~

This represents a **server-mediated upload**: the client sends the file through Spring MVC, and the app server writes to storage. Direct presigned-URL uploads should use distinct states like **INITIATED/UPLOADED/VERIFYING** or equivalent, because the server never handles a single multipart HTTP upload request.

| State | Might Object Exist? | API Download Allowed? | Auto-Cleanup? |
|---|---|---|---|
| **RECEIVING** | Maybe not, maybe PUT in flight or done | No | Only after timeout/grace/valid claim |
| **FAILED** | Maybe not, or present due to ambiguous outcome | No | Yes, per safe policy |
| **READY** | Expected verified object exists | Yes, if user/tenant authorized | Never by stale-upload cleanup |
| **CLEANING** | Object may still exist or be mid-deletion | No | Worker processing / reclaimable |
| **ABORTED** | Expected absent, yet needs late-PUT reconciliation | No | Can sweep for orphans afterward |

### 3.2. Invariants to Test

1. **`READY` ⇒ complete metadata:** tenant, `objectKey`, size, checksum, and policy fields are committed.
2. **Not `READY` ⇒ download endpoint denies object reads.** A guessable key is never a valid capability.
3. **No duplicate uploads for the same `uploadId`** once an earlier request reached `READY`; retries return the same receipt.
4. **Two clients racing with the same `uploadId`:** at most one owns the initial upload session; the other cannot overwrite the object during `RECEIVING`.
5. **Cleanup never deletes `READY` objects** per current DB state.
6. **Claiming `CLEANING` and finalizing `READY` cannot both win** on the same session across concurrent workers.
7. **When S3 `DELETE` or DB marking fails**, cleanup still has a retry/reconciliation path rather than treating an exception as cleaned up.
8. **Orphaned objects are eventually discovered** via listing/inventory/lifecycle policies, including late stale `PUT`s.

### 3.3. Guarantees That Never Happen Automatically

- **`@Transactional`** on a service does not make PostgreSQL + S3 atomic.
- **Expired lease** does not mean an old worker or writer stopped its network request.
- **Object `HEAD` = 404** does not prove an object cannot appear moments later.
- **Successful S3 `DELETE`** does not prove no `PutObject` is still in flight on that key.
- **TTL/cron** does not guarantee cleanup finishes on schedule during outages.
- **ETag** is not always content MD5, especially with multipart, SSE, or different providers.

## 4. Designing Object Keys, Idempotency, and Metadata

### 4.1. Server-Constructed Keys, Never Raw Filenames

Avoid:

~~~text
bucket key = tenantId + "/" + multipartFile.getOriginalFilename()
~~~

Original filenames are client-controlled input; they can carry slashes, backslashes, Unicode control characters, special characters, duplicate names, or sensitive details. Reusing names lets one upload overwrite another.

In this example, **the client supplies a UUID `uploadId`**, while the server derives the key deterministically:

~~~text
private-uploads/6fbd8537-cafe-4c42-9c4d-ff19842f6f01
~~~

The server uses the **parsed UUID**, never interpolating raw filenames or tenant headers into the key. Tenant scope is persisted and checked in metadata via verified identity.

**A UUID is not authorization.** Knowing or guessing an `uploadId` must never let another user inspect metadata or bytes; every status, download, and cancel route must filter by tenant/owner and check permissions.

### 4.2. Idempotency Keys Must Be Scoped

One design uses **`uploadId` itself as the idempotency key**, stored with **`PRIMARY KEY(upload_id)`**. On requests sharing that UUID:

- **`READY` + same tenant:** return existing receipt without writing the object again.
- **`RECEIVING` + same tenant:** return **`409 UPLOAD_IN_PROGRESS`** or a retryable status per contract; never run a concurrent `PUT` on that key.
- **`FAILED`/`CLEANING`/`ABORTED`:** never silently reopen the same UUID while cleanup may be running; require a new session per policy.
- **`uploadId` owned by another tenant:** never reveal metadata; return **`404`** to prevent resource enumeration.

When a protocol supports resuming individual chunks, add **attempt/generation**, offsets, part numbers, checksums, and fencing—never simply drop duplicate checks and overwrite the same key.

### 4.3. Verify Checksums for the Right Purpose

A server-side upload can compute **SHA-256** while streaming actual bytes. Persist the checksum in the database after a successful PUT and verify it on download or integrity audits.

| Value | Meaning | Sufficient to Verify Bytes? |
|---|---|---|
| **Content-Length** | Expected byte count | Misses same-length tampering |
| **Original filename** | Client-suggested name | No |
| **Content-Type** | Client-declared or server-resolved type | No; does not prove file format |
| **ETag** | Provider-specific storage entity tag | Never assume it is MD5 |
| **SHA-256 computed from bytes** | Cryptographic hash of byte stream | Verifies byte match per algorithm |
| **S3 checksum headers** | Storage-validated checksum if supported by API/config | Requires understanding algorithm and scope |

Avoid putting sensitive checksums in public URLs. When objects have versions (S3 versioning), metadata may need `versionId` to avoid reading the wrong version after overwrites or deletes.

### 4.4. Database and Object Storage Have Independent Lifecycles

In our PostgreSQL example, migrations manage `upload_sessions`, while the object store holds blobs outside DB transactions. The application is **authoritative for `READY` metadata**, whereas storage remains **authoritative for physical bytes**.

If a `READY` object vanishes unexpectedly due to an operator or lifecycle rule, the DB will not know automatically. Run **integrity/reconciliation jobs** or alert when `GET`/`HEAD` fails—never return `200` with empty bytes and treat the file as valid.

## 5. PostgreSQL Schema for Upload Sessions and Cleanup

### 5.1. Example Migration

~~~sql
CREATE TABLE upload_sessions (
    upload_id UUID PRIMARY KEY,
    tenant_id VARCHAR(100) NOT NULL,
    object_key VARCHAR(240) NOT NULL UNIQUE,
    status VARCHAR(24) NOT NULL
        CHECK (status IN (
            'RECEIVING', 'READY', 'FAILED', 'CLEANING', 'ABORTED'
        )),
    expected_size BIGINT NOT NULL
        CHECK (expected_size > 0),
    expected_sha256 CHAR(64) NOT NULL,
    actual_sha256 CHAR(64),
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    ready_at TIMESTAMPTZ,
    cleanup_owner VARCHAR(120),
    cleanup_lease_until TIMESTAMPTZ,
    cleanup_generation BIGINT NOT NULL DEFAULT 0,
    last_error_code VARCHAR(80),
    CONSTRAINT ck_ready_has_checksum CHECK (
        status <> 'READY'
        OR (actual_sha256 IS NOT NULL AND ready_at IS NOT NULL)
    )
);

CREATE INDEX idx_upload_cleanup_waiting
    ON upload_sessions(expires_at, created_at, upload_id)
    WHERE status IN ('RECEIVING', 'FAILED');

CREATE INDEX idx_upload_cleanup_leased
    ON upload_sessions(cleanup_lease_until, upload_id)
    WHERE status = 'CLEANING';

CREATE INDEX idx_upload_tenant_ready
    ON upload_sessions(tenant_id, created_at DESC)
    WHERE status = 'READY';
~~~

This schema targets the **server-mediated upload model in this lesson**. Production columns often add `ownerId`, checksum algorithm, `storageVersionId`, `detectedMediaType`, scan status, `retentionUntil`, content classification, and audit fields.

**Never mark `READY` just because a row was inserted.** `actual_sha256` and `ready_at` populate only after storage `PUT` completes and the app validates the checksum. The database constraint preserves part of this invariant even if application code regresses.

### 5.2. Why Use Database Time?

State-transition SQL uses PostgreSQL `clock_timestamp()` to minimize clock-skew issues across application pods. `expires_at` sets the upload processing deadline, while `cleanup_lease_until` caps ownership of a cleanup attempt:

- An expired upload (`expires_at <= now`) does not prove all network requests have stopped.
- A cleaner holding a valid lease may actively be executing `DeleteObject`.
- A crashed cleaner can leave a row in `CLEANING` until another worker reclaims it after the lease expires.

Never delete `READY` rows simply because `created_at` is old; that belongs to **completed-document retention**, governed by a separate deletion policy.

### 5.3. Identifiers

`upload_id` is a client-supplied UUID for idempotency, while `object_key` is always built on the backend from the parsed UUID:

~~~java
static String objectKey(UUID uploadId) {
    return "private-uploads/" + uploadId;
}
~~~

On retries with the same UUID, both the upload session and key stay identical; the database never holds two rows for one operation. Yet **`uploadId` is not a Bearer capability**: another user holding that ID still cannot view the `READY` receipt or file bytes without passing authorization.

### 5.4. SQL Cannot Roll Back S3

The following is an anti-pattern pretending a transaction spans both services:

~~~java
@Transactional
void upload(MultipartFile file) {
    storage.put(file);          // S3 does not participate in JDBC.
    repository.save(metadata);  // JDBC transaction.
}
~~~

If PostgreSQL commit fails **after storage `PUT`**, the object remains stored. If storage `PUT` fails **after DB `INSERT`**, rolling back the DB erases the row and makes it harder to track down an object with an ambiguous outcome. Persist a **durable session/intent before `PUT`** or implement explicit object-inventory reconciliation.

## 6. Spring Boot + AWS SDK v2: S3-Compatible Adapter

### 6.1. Relevant Dependencies

With Spring Boot 3.x, Java 17+, and AWS SDK for Java v2, examples use:

- **`spring-boot-starter-web`** for the HTTP multipart controller.
- **`spring-boot-starter-jdbc`** and the PostgreSQL JDBC driver.
- **`spring-boot-starter-security`**, **`spring-security-test`** when testing authenticated/authorized endpoints.
- **`software.amazon.awssdk:s3`** for `S3Client`/`PutObject`/`GetObject`/`HeadObject`/`DeleteObject`.
- **`spring-boot-starter-test`**, JUnit Jupiter, and **Testcontainers PostgreSQL/`GenericContainer`**.
- **Flyway/Liquibase** if the application manages migrations.

Select versions matching your project's BOM, JDK, and framework. **No AWS CLI installation or production AWS connectivity is needed** to run integration tests against MinIO Testcontainers.

### 6.2. `S3Client` Bean

Example configuration reading endpoint and credentials from environment properties:

~~~java
import java.net.URI;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import software.amazon.awssdk.auth.credentials.AwsBasicCredentials;
import software.amazon.awssdk.auth.credentials.StaticCredentialsProvider;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.S3Configuration;

@Configuration
class StorageConfiguration {

    @Bean(destroyMethod = "close")
    S3Client s3Client(
            @Value("#{environment.getRequiredProperty('app.storage.endpoint')}")
            String endpoint,
            @Value("#{environment.getRequiredProperty('app.storage.access-key')}")
            String accessKey,
            @Value("#{environment.getRequiredProperty('app.storage.secret-key')}")
            String secretKey) {

        return S3Client.builder()
            .endpointOverride(URI.create(endpoint))
            .region(Region.US_EAST_1)
            .credentialsProvider(
                StaticCredentialsProvider.create(
                    AwsBasicCredentials.create(
                        accessKey, secretKey
                    )
                )
            )
            .serviceConfiguration(
                S3Configuration.builder()
                    .pathStyleAccessEnabled(true)
                    .build()
            )
            .build();
    }
}
~~~

**This credential configuration is for MinIO tests.** In AWS production, prefer IAM roles, workload identity, or the default credential chain instead of long-lived static keys in environment config. Never hardcode real keys in source, logs, or responses.

`endpointOverride` and `pathStyleAccessEnabled(true)` connect to local MinIO. Against AWS S3 or another S3-compatible provider, configure endpoint, region, TLS, and path vs. virtual-host addressing for the real environment.

### 6.3. Adapter Streaming Bytes and Computing Checksums

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.security.DigestInputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.web.multipart.MultipartFile;

import software.amazon.awssdk.core.sync.RequestBody;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.DeleteObjectRequest;
import software.amazon.awssdk.services.s3.model.HeadObjectRequest;
import software.amazon.awssdk.services.s3.model.PutObjectRequest;

@Component
class ObjectStorageGateway {
    private final S3Client s3;
    private final String bucket;

    ObjectStorageGateway(
            S3Client s3,
            @Value("#{environment.getRequiredProperty('app.storage.bucket')}")
            String bucket) {
        this.s3 = s3;
        this.bucket = bucket;
    }

    String putAndSha256(String objectKey, MultipartFile file)
            throws IOException {
        MessageDigest sha256;
        try {
            sha256 = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException(
                "SHA-256 unavailable", impossible
            );
        }

        try (InputStream source = file.getInputStream();
             DigestInputStream digestInput =
                 new DigestInputStream(source, sha256)) {

            s3.putObject(
                PutObjectRequest.builder()
                    .bucket(bucket)
                    .key(objectKey)
                    .contentLength(file.getSize())
                    .contentType("application/octet-stream")
                    .build(),
                RequestBody.fromInputStream(
                    digestInput, file.getSize()
                )
            );
        }
        return HexFormat.of().formatHex(sha256.digest());
    }

    void deleteObject(String objectKey) {
        s3.deleteObject(
            DeleteObjectRequest.builder()
                .bucket(bucket)
                .key(objectKey)
                .build()
        );
    }

    long headSize(String objectKey) {
        return s3.headObject(
            HeadObjectRequest.builder()
                .bucket(bucket)
                .key(objectKey)
                .build()
        ).contentLength();
    }
}
~~~

**Key point:** The example uses a **single `PutObject`** streaming the input. `MessageDigest` hashes the exact bytes the SDK reads through `DigestInputStream`. Only after `PUT` succeeds is the digest compared against the client's expected checksum. If the connection drops and `putObject` throws, object existence remains **uncertain**.

**Never assume** content length is always known upfront in a streaming system. `MultipartFile.getSize()` is available because the servlet multipart resolver received/spooled the file; for reactive streaming uploads of unknown length, use an SDK streaming/multipart strategy instead of supplying a guessed length.

### 6.4. Production Limitations of the Illustrative Adapter

The sample adapter omits:

- Antivirus/content scanning, MIME sniffing, and file-format allowlists.
- Server-side encryption, Object Lock/versioning, lifecycle/retention, or legal holds.
- Retry/backoff policies for ambiguous `PUT` outcomes.
- Object metadata, AWS checksum headers, and read-back verification.
- Bucket/permission separation between staging and `READY` files.
- Request timeouts, connection pool caps, backpressure, and disk spool quotas.

Basic tests verify bytes, size, SHA-256, and states; **never treat them as tests of malware scanning or multi-region S3 durability** when those components are absent.

## 7. JDBC Repository: Creating Sessions, Finalizing, and Recording Failures

### 7.1. DTOs, Receipt, and Exceptions

~~~java
import java.util.UUID;

record UploadReceipt(
    UUID uploadId,
    String status,
    long size,
    String sha256
) {}

record BeginUploadResult(
    boolean created,
    UploadReceipt alreadyReady
) {}

record ExistingUpload(
    String tenantId,
    String status,
    long expectedSize,
    String expectedSha256,
    String actualSha256
) {}

class UploadInProgressException extends RuntimeException {}
class UploadIdConflictException extends RuntimeException {}
class UploadNotFinalizedException extends RuntimeException {}
class ChecksumMismatchException extends RuntimeException {}
class UploadTooLargeException extends RuntimeException {}
class UploadStorageUnavailableException extends RuntimeException {
    UploadStorageUnavailableException(Throwable cause) {
        super("Storage request was not confirmed", cause);
    }
}
class UploadNotFoundException extends RuntimeException {}
~~~

Exceptions may retain internal technical causes, yet **HTTP error handlers must emit safe messages**, never returning raw `cause.toString()` to clients.

### 7.2. `begin` Using `INSERT ON CONFLICT` and Idempotency

~~~java
import java.util.List;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

@Repository
class UploadSessionStore {
    private final JdbcTemplate jdbc;

    UploadSessionStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    static String keyFor(UUID uploadId) {
        return "private-uploads/" + uploadId;
    }

    @Transactional
    public BeginUploadResult begin(
            UUID uploadId,
            String tenantId,
            long expectedSize,
            String expectedSha256) {

        int inserted = jdbc.update(
            """
            INSERT INTO upload_sessions(
                upload_id, tenant_id, object_key, status,
                expected_size, expected_sha256, expires_at
            )
            VALUES (?, ?, ?, 'RECEIVING', ?, ?,
                    clock_timestamp() + INTERVAL '2 hours')
            ON CONFLICT (upload_id) DO NOTHING
            """,
            uploadId, tenantId, keyFor(uploadId),
            expectedSize, expectedSha256
        );

        if (inserted == 1) {
            return new BeginUploadResult(true, null);
        }

        List<ExistingUpload> rows = jdbc.query(
            """
            SELECT tenant_id, status, expected_size,
                   expected_sha256, actual_sha256
            FROM upload_sessions
            WHERE upload_id = ?
            """,
            (rs, row) -> new ExistingUpload(
                rs.getString("tenant_id"),
                rs.getString("status"),
                rs.getLong("expected_size"),
                rs.getString("expected_sha256"),
                rs.getString("actual_sha256")
            ),
            uploadId
        );
        if (rows.isEmpty() ||
                !rows.get(0).tenantId().equals(tenantId)) {
            // Never confirm whether an ID belonging to another tenant exists.
            throw new UploadNotFoundException();
        }

        ExistingUpload previous = rows.get(0);
        if (previous.expectedSize() != expectedSize
                || !previous.expectedSha256()
                    .equalsIgnoreCase(expectedSha256)) {
            throw new UploadIdConflictException();
        }

        if ("READY".equals(previous.status())) {
            return new BeginUploadResult(
                false,
                new UploadReceipt(
                    uploadId, "READY",
                    previous.expectedSize(),
                    previous.actualSha256()
                )
            );
        }
        // Same ID in RECEIVING/FAILED/CLEANING/ABORTED:
        // forbid another request from overwriting the old session via PUT.
        throw new UploadInProgressException();
    }

    @Transactional
    public int markReady(
            UUID uploadId, String tenantId, String actualSha256) {
        return jdbc.update(
            """
            UPDATE upload_sessions
            SET status = 'READY',
                actual_sha256 = ?,
                ready_at = clock_timestamp(),
                updated_at = clock_timestamp()
            WHERE upload_id = ?
              AND tenant_id = ?
              AND status = 'RECEIVING'
              AND expires_at > clock_timestamp()
            """,
            actualSha256, uploadId, tenantId
        );
    }

    @Transactional
    public int markFailed(
            UUID uploadId, String tenantId, String safeCode) {
        return jdbc.update(
            """
            UPDATE upload_sessions
            SET status = 'FAILED',
                last_error_code = ?,
                updated_at = clock_timestamp()
            WHERE upload_id = ? AND tenant_id = ?
              AND status = 'RECEIVING'
            """,
            safeCode, uploadId, tenantId
        );
    }
}
~~~

**Why are `begin` and `markReady` two separate transactions?** Holding one DB transaction open across an S3 `PUT` of hundreds of MB ties up connections and locks far too long. Splitting them prevents network I/O from holding DB locks, while introducing a **`RECEIVING`/orphan window** handled by cleanup.

**Execution note:** `UploadSessionStore` is a separate Spring bean from `FileUploadService`; invoke methods through the Spring proxy so `@Transactional` applies. `begin()` commits before the service starts `PutObject`. Under concurrent requests with the same `uploadId`, PostgreSQL's unique constraint serializes creation cleanly.

### 7.3. Idempotency Contract Prevents Overwritten Data

If a client retries a `READY` UUID with **identical size and expected SHA-256**, `begin()` returns the existing receipt without calling S3. If the UUID matches yet size or checksum differs, it raises a conflict. `expected_sha256` from the client helps compare retry intent, yet the client **is not trusted on file contents**—the server still computes and verifies the actual checksum.

While a row is `FAILED`, `RECEIVING`, or `CLEANING`, the app **never** re-PUTs to that same key. This keeps retry semantics crisp: the client can query status, wait for cleanup, and start with a **new `uploadId`**. True resumable uploads require a separate protocol tracking part numbers, offsets, versions, and fencing.

## 8. Application Service and Controller: Three Commit Boundaries

### 8.1. Service Never Opens One Transaction Wrapping S3

~~~java
import java.io.IOException;
import java.util.UUID;
import java.util.regex.Pattern;

import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;

import software.amazon.awssdk.core.exception.SdkException;

@Service
class FileUploadService {
    private static final long MAX_BYTES = 20L * 1024 * 1024;
    private static final Pattern SHA256 =
        Pattern.compile("[0-9a-fA-F]{64}");

    private final UploadSessionStore sessions;
    private final ObjectStorageGateway objects;

    FileUploadService(
            UploadSessionStore sessions,
            ObjectStorageGateway objects) {
        this.sessions = sessions;
        this.objects = objects;
    }

    public UploadReceipt upload(
            UUID uploadId,
            String authenticatedTenant,
            MultipartFile file,
            String expectedSha256) {

        if (file.isEmpty()) {
            throw new IllegalArgumentException(
                "Upload must not be empty"
            );
        }
        if (file.getSize() > MAX_BYTES) {
            throw new UploadTooLargeException();
        }
        if (expectedSha256 == null ||
                !SHA256.matcher(expectedSha256).matches()) {
            throw new IllegalArgumentException(
                "Invalid SHA-256 format"
            );
        }

        BeginUploadResult began = sessions.begin(
            uploadId, authenticatedTenant, file.getSize(),
            expectedSha256.toLowerCase(java.util.Locale.ROOT)
        );
        if (!began.created()) {
            return began.alreadyReady();
        }

        String key = UploadSessionStore.keyFor(uploadId);
        String actualSha256;
        try {
            actualSha256 = objects.putAndSha256(key, file);
        } catch (IOException | SdkException transportFailure) {
            // Storage may already have committed the PUT
            // even though the caller saw a timeout or connection reset.
            bestEffortMarkFailed(
                uploadId, authenticatedTenant, "STORAGE_UNCONFIRMED"
            );
            throw new UploadStorageUnavailableException(
                transportFailure
            );
        }

        if (!actualSha256.equalsIgnoreCase(expectedSha256)) {
            bestEffortMarkFailed(
                uploadId, authenticatedTenant, "CHECKSUM_MISMATCH"
            );
            // Object may exist; the cleaner will delete it later.
            throw new ChecksumMismatchException();
        }

        int changed = sessions.markReady(
            uploadId, authenticatedTenant, actualSha256
        );
        if (changed != 1) {
            // Cleaner may have claimed it or deadline may have passed.
            // Never return READY if the DB did not record it.
            throw new UploadNotFinalizedException();
        }
        return new UploadReceipt(
            uploadId, "READY", file.getSize(), actualSha256
        );
    }

    private void bestEffortMarkFailed(
            UUID id, String tenant, String safeCode) {
        try {
            sessions.markFailed(id, tenant, safeCode);
        } catch (RuntimeException databaseUnavailable) {
            // Production: emit redacted metric/structured log.
            // Row may stay RECEIVING; cleanup relies on timeout/retry.
        }
    }
}
~~~

**Three distinct boundaries:** **(1)** `INSERT RECEIVING` commit, **(2)** storage `PutObject` completion or ambiguous outcome, and **(3)** `UPDATE READY` commit. They do not share an ACID transaction.

If `markReady()` throws because PostgreSQL is unavailable, the object may already exist while the row remains `RECEIVING`. The client gets a server/timeout error, and **cleanup or reconciliation** resolves the state once the DB recovers.

### 8.2. Controller with Authentication and Tenant Scoping

~~~java
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

@RestController
@RequestMapping("/v1/uploads")
class UploadController {
    private final FileUploadService uploads;

    UploadController(FileUploadService uploads) {
        this.uploads = uploads;
    }

    @PreAuthorize("hasAuthority('SCOPE_files.write')")
    @PostMapping(consumes = "multipart/form-data")
    ResponseEntity<UploadReceipt> upload(
            @RequestParam("uploadId") UUID uploadId,
            @RequestParam("sha256") String sha256,
            @RequestPart("file") MultipartFile file,
            @AuthenticationPrincipal Jwt jwt) {

        String tenant = jwt.getClaimAsString("tenant_id");
        if (tenant == null || tenant.isBlank()) {
            throw new AccessDeniedException(
                "Verified tenant identity required"
            );
        }

        UploadReceipt receipt = uploads.upload(
            uploadId, tenant, file, sha256
        );
        return ResponseEntity
            .status(HttpStatus.CREATED)
            .body(receipt);
    }
}
~~~

This is the HTTP contract for our learning example. Each request carries a **client-generated UUID `uploadId`** and the **client's expected SHA-256**; the server hashes the bytes itself rather than trusting the client blindly. `tenant_id` is extracted from the **Spring Security-validated `Jwt` principal**, never from a multipart field or arbitrary client header.

`@PreAuthorize` takes effect only when method security is enabled and invoked through a Spring proxy. Spring Security must configure a resource server/filter chain, 401/403 handlers, and authentication. In the main integration suite, `spring-security-test` `jwt()` constructs test principals to focus on storage/DB behavior; it **does not** verify real JWT signatures—test real signature verification separately when in scope.

### 8.3. Never Echo Storage Exceptions to Clients

Suggested error mapping:

| Case | HTTP Status | Code | Public Detail |
|---|---:|---|---|
| Missing/invalid JWT | **401** | `AUTHENTICATION_REQUIRED` | Authentication required |
| Valid JWT missing scope/tenant claim | **403** | `ACCESS_DENIED` | Access denied |
| Missing file / invalid hash format | **400** | `INVALID_UPLOAD_REQUEST` | Upload request invalid |
| File exceeds max size | **413** | `UPLOAD_TOO_LARGE` | Upload exceeds permitted size |
| Same UUID currently uploading | **409** | `UPLOAD_IN_PROGRESS` | Upload not finalized |
| Same UUID with different checksum/size | **409** | `UPLOAD_ID_CONFLICT` | Upload ID already used |
| Checksum mismatch | **422** | `CHECKSUM_MISMATCH` | Content checksum mismatch |
| Storage timeout or unavailability | **503** | `STORAGE_UNAVAILABLE` | Storage temporarily unavailable |
| `READY` transition failed | **409/503** per cause | `UPLOAD_NOT_FINALIZED` | Upload not finalized |
| Looking up receipt for another tenant | **404** | `UPLOAD_NOT_FOUND` | Resource not found |

**Never include** the S3 endpoint, private bucket, access key, object key, JWT, SQL stack trace, or raw original filename in public error bodies. When REST endpoints emit Problem Details, use **`application/problem+json`** per RFC 9457. Status `409` vs. `503` for `READY` transition failures should be distinguished precisely: 0 updated rows due to state conflict differs from a JDBC exception due to DB unavailability.

### 8.4. Upload Limits at HTTP Ingress

For Spring MVC servlet multipart:

~~~yaml
spring:
  servlet:
    multipart:
      max-file-size: 20MB
      max-request-size: 22MB
~~~

Values are illustrative. Enforce **limits at the reverse proxy/gateway**, servlet parser, application service, and storage policy; if an oversized file is rejected **before the controller runs**, the exception hits a servlet/MVC exception resolver rather than the service's `UploadTooLargeException`.

With huge files, streaming and reading traffic still consumes CPU, sockets, disk spool, and bandwidth. Checking `file.getSize()` only after the multipart parser spooled a temp file does not fully stop ingress DoS.

### 8.5. This Workflow Is Not Antivirus or Content Scanning

A PDF or image can pass basic checks yet embed malicious payloads. When antivirus is required, add **`STORED_UNSCANNED` / `SCANNING` / `READY` / `QUARANTINED`** states. Downloads must require passing scan verdicts, tested with benign scanner test fixtures and worker/queue pipelines. Making `READY` follow directly after `PUT` + hash here illustrates systems without scanning requirements.

## 9. Cleanup Worker: Claim, Delete, Mark, and Retry

### 9.1. Why Not Simply DELETE Every Old Row?

A naive cron job often looks like:

~~~java
for (UploadSession row : findOlderThanOneHour()) {
    s3.deleteObject(row.objectKey());
    database.delete(row.uploadId());
}
~~~

If the query omits status filters, it can delete **`READY`** files. If two workers run concurrently, both process the same session. If the object store times out after deleting, deleting the DB row immediately destroys traceability. If a request is still executing `PUT` past `expires_at`, the object can reappear after `DELETE`.

**Better strategy:** Claim a session via a **conditional `UPDATE` in PostgreSQL**, execute storage `DELETE` outside the transaction, and mark **`ABORTED`** only after storage ACKs. Use leases so another worker can reclaim on cleaner crashes, and run reconciliation for late writes.

### 9.2. Claiming with `FOR UPDATE SKIP LOCKED`

~~~sql
WITH eligible AS (
    SELECT upload_id
    FROM upload_sessions
    WHERE (
        status IN ('RECEIVING', 'FAILED')
        AND expires_at <= clock_timestamp()
    ) OR (
        status = 'CLEANING'
        AND cleanup_lease_until < clock_timestamp()
    )
    ORDER BY expires_at, upload_id
    FOR UPDATE SKIP LOCKED
    LIMIT :batch_size
)
UPDATE upload_sessions AS u
SET status = 'CLEANING',
    cleanup_owner = :worker_id,
    cleanup_lease_until =
        clock_timestamp() + (:lease_seconds * INTERVAL '1 second'),
    cleanup_generation = cleanup_generation + 1,
    updated_at = clock_timestamp()
FROM eligible
WHERE u.upload_id = eligible.upload_id
RETURNING
    u.upload_id,
    u.object_key,
    u.cleanup_generation;
~~~

This PostgreSQL query uses named parameters bound via `NamedParameterJdbcTemplate`. Execute it in a short transaction that commits before calling S3 `DELETE`.

### 9.3. Real Cleaner Repository

~~~java
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

record CleanupClaim(
    UUID uploadId,
    String objectKey,
    long generation
) {}

@Repository
class UploadCleanupStore {
    private final NamedParameterJdbcTemplate jdbc;

    UploadCleanupStore(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public List<CleanupClaim> claim(
            String workerId, int batchSize, int leaseSeconds) {
        if (batchSize < 1 || batchSize > 100 ||
                leaseSeconds < 1) {
            throw new IllegalArgumentException(
                "Invalid cleanup parameters"
            );
        }
        return jdbc.query(
            """
            WITH eligible AS (
                SELECT upload_id
                FROM upload_sessions
                WHERE
                    (status IN ('RECEIVING','FAILED')
                     AND expires_at <= clock_timestamp())
                    OR
                    (status = 'CLEANING'
                     AND cleanup_lease_until < clock_timestamp())
                ORDER BY expires_at, upload_id
                FOR UPDATE SKIP LOCKED
                LIMIT :batchSize
            )
            UPDATE upload_sessions AS u
            SET status = 'CLEANING',
                cleanup_owner = :workerId,
                cleanup_lease_until = clock_timestamp()
                    + (:leaseSeconds * INTERVAL '1 second'),
                cleanup_generation = cleanup_generation + 1,
                updated_at = clock_timestamp()
            FROM eligible
            WHERE u.upload_id = eligible.upload_id
            RETURNING u.upload_id, u.object_key,
                      u.cleanup_generation
            """,
            Map.of(
                "workerId", workerId,
                "batchSize", batchSize,
                "leaseSeconds", leaseSeconds
            ),
            (rs, index) -> new CleanupClaim(
                rs.getObject("upload_id", UUID.class),
                rs.getString("object_key"),
                rs.getLong("cleanup_generation")
            )
        );
    }

    @Transactional
    public int markAborted(
            String workerId, CleanupClaim claim) {
        return jdbc.update(
            """
            UPDATE upload_sessions
            SET status = 'ABORTED',
                cleanup_owner = NULL,
                cleanup_lease_until = NULL,
                updated_at = clock_timestamp()
            WHERE upload_id = :uploadId
              AND status = 'CLEANING'
              AND cleanup_owner = :workerId
              AND cleanup_generation = :generation
            """,
            Map.of(
                "uploadId", claim.uploadId(),
                "workerId", workerId,
                "generation", claim.generation()
            )
        );
    }
}
~~~

In this example, `cleanup_generation` acts as a fencing token on **PostgreSQL status updates**. A stale worker cannot overwrite state from a newer claim. It **cannot**, however, recall an S3 `DELETE` already dispatched over the network.

### 9.4. Worker Executes `DELETE` Outside the JDBC Transaction

~~~java
import java.util.UUID;

import org.springframework.stereotype.Component;
import software.amazon.awssdk.core.exception.SdkException;

@Component
class StaleUploadCleaner {
    private final UploadCleanupStore claims;
    private final ObjectStorageGateway storage;
    private final String workerId =
        "cleanup-" + UUID.randomUUID();

    StaleUploadCleaner(
            UploadCleanupStore claims,
            ObjectStorageGateway storage) {
        this.claims = claims;
        this.storage = storage;
    }

    public int runOneBatch() {
        int markedAborted = 0;
        for (CleanupClaim claim :
                claims.claim(workerId, 10, 90)) {
            try {
                // S3 I/O happens after the claim transaction commits.
                storage.deleteObject(claim.objectKey());
                markedAborted +=
                    claims.markAborted(workerId, claim);
            } catch (SdkException storageProblem) {
                // DELETE unconfirmed; lease expiry allows reclaim/retry.
                // Production: emit redacted error-code metric/log.
            } catch (RuntimeException databaseProblem) {
                // DELETE may have succeeded yet DB mark failed.
                // Retrying DELETE must remain safe/idempotent.
                // Production: alert rather than swallowing silently forever.
            }
        }
        return markedAborted;
    }
}
~~~

If `markAborted` returns 0, lease/owner/generation changed; never report a DB-committed success. Workers should track **DeleteObject ACK** and **markAborted committed** metrics separately rather than conflating the two steps.

Batch size 10 and a 90-second lease here are illustrative. With long storage timeouts, sequential processing can cause trailing claims in a batch to **expire their leases before `DELETE` runs**. Tune timeouts, batch sizes, concurrency/backpressure, or conditional lease renewals for your real workload.

### 9.5. Scheduler Toggleable by Environment

~~~java
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(
    name = "app.upload.cleanup-enabled",
    havingValue = "true"
)
class UploadCleanupSchedule {
    private final StaleUploadCleaner cleaner;

    UploadCleanupSchedule(StaleUploadCleaner cleaner) {
        this.cleaner = cleaner;
    }

    @Scheduled(fixedDelay = 60_000)
    void tick() {
        cleaner.runOneBatch();
    }
}
~~~

Enable `@EnableScheduling` in the right configuration when running scheduled jobs. In integration tests, set `app.upload.cleanup-enabled=false` so tests invoke `runOneBatch()` deterministically rather than letting background crons delete fixtures mid-assertion.

### 9.6. How Idempotent Is Cleanup `DELETE`?

On an unversioned object bucket, `DeleteObject` on an already-absent key typically returns success/no-op per S3 semantics. However:

- Buckets with **versioning** may insert a **delete marker** instead of removing historical versions.
- Object Lock/legal holds can block deleting real versions.
- IAM/storage permissions can deny `DELETE`.
- A stale writer may recreate the object after the cleaner deleted it.
- Repeated `DELETE` calls do nothing for data outside the managed prefix/bucket.

Therefore, tests against an unversioned MinIO bucket **do not automatically prove** production AWS S3 lifecycle, versioning, or compliance semantics.

## 10. Race Between Upload Completion and Cleanup

### 10.1. Two Valid Competing Transactions

Suppose a `RECEIVING` session expires and two workers act simultaneously:

~~~text
Uploader:
  PutObject succeeded
  UPDATE status=READY WHERE status=RECEIVING

Cleaner:
  UPDATE status=CLEANING
  WHERE status=RECEIVING AND expires_at<=now
~~~

Because both `UPDATE`s target the same PostgreSQL row, only one transition commits first; the `WHERE status=...` predicates prevent both `READY` and `CLEANING` from winning:

- Uploader runs `markReady` before expiry and before cleaner claims → `READY`; cleaner does not claim.
- Cleaner claims first → `CLEANING`; uploader's `markReady` updates 0 rows and must not return a `READY` receipt.
- Once expired, `markReady` in this example rejects even before the cleaner runs; cleanup handles the session afterward.

**Never** write a detached **`SELECT status; if status != READY then delete`** without locking or conditional updates, as status can flip between `SELECT` and `DELETE`.

### 10.2. Yet the Object Key Faces a Race Outside PostgreSQL

~~~mermaid
sequenceDiagram
    participant U as Upload worker A
    participant C as Cleaner B
    participant DB as PostgreSQL
    participant S as Object store
    U->>DB: Session RECEIVING, expires
    U->>S: PutObject starts (very slow network)
    C->>DB: Claim CLEANING COMMIT
    C->>S: DeleteObject key
    S-->>C: DELETE ACK (key absent)
    C->>DB: Mark ABORTED COMMIT
    S-->>U: PutObject ACKs late, creating object
    U->>DB: markReady WHERE status=RECEIVING
    DB-->>U: 0 rows
    Note over S,DB: ABORTED in DB yet object exists
~~~

This is a **late PUT orphan**. DB leases and conditional updates stopped PostgreSQL from wrongly marking `READY`, yet **cannot stop an in-flight S3 request from finishing after `DeleteObject`**. Because object storage sits outside DB transactions, full cleanup requires **reconciliation and lifecycle policies**.

### 10.3. Ways to Shrink Late-PUT Risk

1. **Set `expires_at` longer than reasonable network deadlines** and use heartbeats/progress updates for very long uploads instead of letting cleaners claim prematurely on an arbitrary clock.
2. **Never let retries overwrite the same key** once a session is `FAILED`/`CLEANING`/`ABORTED`.
3. **Allocate a fresh key per attempt** if the protocol supports retries/resumes; never reuse an aborted session's object key.
4. **Account for presigned URL expiry**: start cleanup only after URL expiry plus a grace period, knowing uploads accepted just before expiry may still be streaming.
5. **Post-grace reconciliation**: list/inventory objects under the upload prefix, cross-check the DB, and delete expired `ABORTED`/`FAILED` objects unprotected by other policies.
6. **S3 lifecycle / `AbortIncompleteMultipartUpload`** as a final safety net, never replacing state machines or access control.

**Never claim a `DELETE` ACK guarantees the object cannot appear afterward.** Leases and conditional SQL updates alone cannot provide that guarantee.

### 10.4. Orphan Reconciliation Differs from Stale-Session Cleanup

**Stale-session cleanup** starts from non-`READY` DB rows and cleans up the object keys recorded in those rows. **Orphan reconciliation** can start from the object-storage listing and query the database:

~~~text
For each object under private-uploads/:
  parse UUID from server-managed key
  DB row READY?          → Keep; alert if bytes/checksum mismatch
  DB row RECEIVING?      → Handle only past expiry/grace without valid lease
  DB row CLEANING?       → Do not interfere with active lease; retry later
  DB row FAILED/ABORTED? → Candidate; age/grace + policy govern DELETE
  No DB row exists?      → Orphan candidate; audit then clean after grace
~~~

Reconcilers must **paginate `ListObjectsV2`/object inventories**, rate-limit calls, enforce bucket/prefix scoping, and understand key versioning. Re-verify DB state right before deleting; if object keys were ever reused by new uploads, "row missing in an earlier query" **is unsafe** as a deletion trigger. Our example uses immutable UUID keys never reused after `ABORTED`.

### 10.5. Preventing Accidental Deletion of `READY` Objects via DB Conditions

Per Section 9's cleanup SQL, only **expired `RECEIVING`/`FAILED` rows** or **`CLEANING` rows with expired leases** can be claimed. `READY` rows are **never** eligible, regardless of how old `expires_at` is.

In tests, explicitly set a `READY` row's `expires_at` into the past and invoke the cleaner. **The `READY` object must survive in both DB and MinIO.** That proves far more than asserting a mocked repository returned 0 claims.

## 11. Differences Between HTTP Timeouts, Storage Timeouts, and Uncertain Outcomes

### 11.1. Client Disconnect Does Not Mean the Server Stopped

A request may proceed like this:

~~~text
Client finishes sending bytes
Proxy times out after 30s and returns 504
Upload API is still running PutObject or finalizing
S3 ACKs and DB commits READY after the proxy closed the client socket
~~~

Clients must **not** treat `504` as proof the upload failed. Expose an authenticated **`GET` status by `uploadId`** or let clients retry with the **exact same idempotency key**. If the earlier attempt reached `READY`, retries return the same receipt; if still `RECEIVING`, clients back off and poll again.

### 11.2. Storage `PutObject` Timeout Is an Ambiguous Outcome

A TCP timeout awaiting an S3 response has two possible histories:

~~~text
History A:
  PUT was not completely persisted by object store
  SDK throws exception; object does not exist

History B:
  Object store accepted/committed bytes
  ACK was lost or arrived too late
  SDK throws exception; object still exists
~~~

Tests must handle **both possible outcomes**, never hardcoding that timeout always yields `HEAD 404`. The app records `FAILED`/`RECEIVING` with a safe error code, leaving cleanup/reconciliation after timeout/grace. Where appropriate, `HEAD` + checksum can guide recovery, yet **a single point-in-time `HEAD`** does not lock an in-flight `PUT` or replace state fencing.

### 11.3. Database Timeout After Storage ACK

When `markReady` fails because PostgreSQL is unavailable:

~~~text
S3 object: may already exist in full
DB upload_sessions: RECEIVING
HTTP response: 5xx/timeout
~~~

A `try/catch` block cannot make a succeeded `PUT` "never happen." You may issue a **compensating `DeleteObject`** if policy allows, knowing `DELETE` itself can time out or ACK late. Durable cleanup and audits/retries remain mandatory.

### 11.4. Never Retry S3 Infinitely

If a synchronous upload service retries `PutObject` repeatedly on the same key, objects can overwrite or accumulate old versions under bucket versioning. Retries require deadlines, backoff, checksums, request IDs, and verification paths when outcomes are ambiguous.

In this lesson's design, **client retries after `READY`** never invoke `PutObject` again; **client retries during `RECEIVING`** get `409`, wait for completion, or start a new session per policy. This simple rule keeps two concurrent uploaders from racing on one key.

### 11.5. HTTP Status Codes Do Not Tell the Whole Upload Story

| Client Observation | Possible Reality | How to Verify |
|---|---|---|
| HTTP 201 and `READY` receipt | DB committed `READY`, storage `PUT` ACKed | Read back DB + `HEAD`/`GET` bytes |
| HTTP 409 `IN_PROGRESS` | Earlier request still unfinished | Authenticated `GET` status, retry/backoff |
| HTTP 422 `CHECKSUM_MISMATCH` | S3 saved bytes whose checksum differed | DB `FAILED` and cleanup must remove it |
| HTTP 503 `STORAGE_UNAVAILABLE` | S3 never received or ACK was lost | Do not assume object absent; clean up/reconcile |
| HTTP 504 from proxy | App may still finish | Status lookup by `uploadId` |
| HTTP 200 from S3 `HEAD` | Object currently exists at read key/version | Does not prove `READY` metadata or authorization |
| S3 `HEAD` 404 | Object currently absent per request | Does not rule out a late `PUT` arriving |

**Only an authenticated, tenant-scoped public status API** is a valid status source for clients. Never grant bucket `ListObjects` to clients to probe keys or guess other tenants.

## 12. S3 Multipart Upload: Parts Are Not Complete Objects

### 12.1. S3 Multipart Protocol

For large objects, S3-compatible storage provides:

~~~text
CreateMultipartUpload(bucket, key)
  → storageUploadId = UPLOAD-S3-XYZ
UploadPart(partNumber=1, uploadId=UPLOAD-S3-XYZ, bytes...)
UploadPart(partNumber=2, uploadId=UPLOAD-S3-XYZ, bytes...)
...
CompleteMultipartUpload(uploadId, completedParts)
  → object finalized at key
~~~

Or on cancellation:

~~~text
AbortMultipartUpload(uploadId=UPLOAD-S3-XYZ)
  → reclaims uncommitted parts per provider semantics
~~~

The **S3 `storageUploadId`** issued by object storage is distinct from the business API's **`uploadId`/idempotency UUID**. Persist the mapping in metadata and enforce ownership; never accept an arbitrary S3 `uploadId` from a client to abort another tenant's session.

### 12.2. Why `DeleteObject` Alone Is Not Enough

Uploaded parts awaiting `CompleteMultipartUpload` normally do not appear as a readable object at the key. Calling `DeleteObject(bucket, key)` does not replace `AbortMultipartUpload(bucket, key, uploadId)` for cleaning up unfinished parts.

| Storage State | `GET`/`HEAD` Object? | Required Cleanup |
|---|---|---|
| Before `CreateMultipartUpload` | Absent | No abort needed |
| Created, uploaded part 1/2 | No complete object | **`AbortMultipartUpload`** |
| All parts uploaded, not completed | No complete object | Complete or abort per policy |
| Complete acknowledged | Object exists | On business rollback, `DeleteObject`/version-aware cleanup |
| Complete timed out | Outcome uncertain | `HEAD`/metadata/version + multipart status; retry/reconcile |
| Abort timed out | Parts may still be uploading | Retry abort; list multipart uploads after grace |

### 12.3. AWS SDK v2: Aborting a Multipart Upload

~~~java
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.AbortMultipartUploadRequest;

void abortMultipart(
        S3Client s3,
        String bucket,
        String key,
        String s3UploadId) {
    s3.abortMultipartUpload(
        AbortMultipartUploadRequest.builder()
            .bucket(bucket)
            .key(key)
            .uploadId(s3UploadId)
            .build()
    );
}
~~~

On AWS S3, **parts uploaded concurrently with `Abort`** can still finish; ensure in-flight `UploadPart` calls have ended and be prepared to call abort again to clear stragglers. Never treat a single Abort ACK as guaranteeing zero leftover parts while clients still hold `PUT` part rights.

### 12.4. Multipart ETag and Checksums

An object produced by `CompleteMultipartUpload` often has an ETag that is not the MD5 of the assembled file. ETag depends on multipart structure, encryption, provider implementation, and checksum modes. When verifying contents, read back bytes or use provider-appropriate checksum APIs checking **SHA-256 over the full payload** per contract.

Asserting only `ETag != null` proves neither correct part ordering nor absence of truncation.

### 12.5. Deleting Completed Objects

On versioned buckets, `DeleteObject` without `versionId` may create a **delete marker** while retaining and billing old object versions. Under legal hold or Object Lock, deleting data may be blocked during the retention period.

For GDPR/data-retention compliance, distinguish **hiding objects behind delete markers** from **permanently purging versions** per permissions, policies, and legal obligations. Unversioned MinIO tests cover only a subset of those semantics.

### 12.6. Lifecycle Rules for Incomplete Parts

S3-compatible object storage often supports lifecycle rules like **`AbortIncompleteMultipartUpload`** after N days. That serves as a safety net when apps/workers stay dead for long periods—never as a substitute for:

- DB upload-session state.
- User access control.
- Prompt abort after user cancellation within SLA.
- Metrics on incomplete multiparts and storage cost.
- Reconciliation when complete succeeded yet metadata stayed non-`READY`.

## 13. Direct-to-Storage Uploads and Presigned URLs

### 13.1. Two Upload Models

<table>
<tr><th>Path</th><th>Advantages</th><th>Risks / Testing</th></tr>
<tr><td>Client → Spring MVC → S3</td><td>Server controls auth, checksums, bytes, and workflow</td><td>App bears bandwidth, disk spool, and timeouts; requires end-to-end API testing</td></tr>
<tr><td>Client → S3 via presigned URL, then API complete</td><td>Offloads bandwidth from app; supports huge/chunked uploads</td><td>URL expiry, scope/method/key, partial uploads, missing finalize calls, late PUTs, orphan cleanup</td></tr>
</table>

With presigned URLs, services typically coordinate:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant DB as PostgreSQL
    participant S as Object store
    C->>A: POST /uploads/init
    A->>DB: INSERT INITIATED + object key
    DB-->>A: COMMIT
    A-->>C: Presigned PUT URL + uploadId + expiry
    C->>S: PUT bytes via signed URL
    S-->>C: Storage ACK (may be lost)
    C->>A: POST /uploads/{id}/complete
    A->>S: HEAD/checksum/size
    S-->>A: Object metadata
    A->>DB: UPDATE READY if state/lease valid
    DB-->>A: COMMIT
    A-->>C: READY receipt
~~~

### 13.2. Signed URLs Are Not Unrestricted Privileges

A presigned URL is a **bearer capability URL**: anyone possessing it can run the signed request until it expires or another policy blocks it. Enforce:

- Short TTLs sized appropriately for expected upload sizes.
- Restricting to exact intended **method, bucket, and key**.
- Binding `Content-Type`/checksum/size through mechanisms actually enforced by the provider; never assume a URL caps upload size without configuring the corresponding signing/policy conditions.
- Never logging query-signed URLs in frontend analytics, server logs, or traces.
- Never issuing download URLs for non-`READY`/quarantined objects or unauthorized tenants.
- Clear revocation/cancellation behavior; an already-signed URL **remains usable** until expiry unless keys/policies invalidate it.

### 13.3. Uploads Started Before Expiry Can Still Be Running Past Expiry

A `PUT` accepted by object storage just before URL expiration can keep streaming after the expiry timestamp passes. That is another reason for **grace windows + reconciliation** rather than immediately deleting as soon as the clock crosses expiry.

With presigned multipart uploads, per-part `UploadPart` URLs carry their own expiry while the S3 `uploadId` persists independently; the backend must manage both.

### 13.4. The Complete Endpoint Must Verify Real State

Never blindly trust a client payload like:

~~~json
{"uploadId":"...","completed":true}
~~~

The backend must verify:

1. Session belongs to the authenticated tenant/owner and is in a finalizable state.
2. Object key matches server-generated metadata.
3. Storage `HEAD`/`GET`/checksum/part completion pass.
4. Size, expected content hash, and content policies match the contract.
5. DB **`UPDATE READY`** uses conditions preventing concurrent cleanup transitions to `CLEANING`.

If `HEAD` confirms the object yet the service crashes before DB commit, state stays non-`READY` and cleanup/reconciliation handles it later. Never issue `GET` URLs solely because the client reported `uploaded=true`.

### 13.5. Explicit Resumable Retry Contracts

Apps supporting resume must persist:

- Upload session ID and **generation/attempt ID**.
- Storage-ACKed part numbers/offsets and per-part checksums/ETags.
- Backend-managed S3 `uploadId` and object key.
- In-flight complete/abort state so two finalizers cannot both win.
- TTL, quotas, and tenant permissions when clients reconnect.

If using the **tus** protocol, tests must verify exact **`HEAD` offsets**, **`PATCH` offsets**, **`Upload-Offset`**, **`Upload-Length`**, and concurrency semantics per implementation. Never add a `PATCH` endpoint and call it resumable without testing offset mismatches, replayed chunks, and finish races.

## 14. Error Handler and `SecurityFilterChain` for HTTP Integration Tests

### 14.1. Problem Details Without Leaking Technical Exceptions

An illustrative `@RestControllerAdvice`:

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class UploadErrorAdvice {

    @ExceptionHandler(IllegalArgumentException.class)
    ResponseEntity<ProblemDetail> invalid(
            IllegalArgumentException ex) {
        return problem(
            HttpStatus.BAD_REQUEST,
            "Invalid upload request", "INVALID_UPLOAD_REQUEST"
        );
    }

    @ExceptionHandler(UploadTooLargeException.class)
    ResponseEntity<ProblemDetail> tooLarge(UploadTooLargeException ex) {
        return problem(
            HttpStatus.PAYLOAD_TOO_LARGE,
            "Upload exceeds permitted size", "UPLOAD_TOO_LARGE"
        );
    }

    @ExceptionHandler(ChecksumMismatchException.class)
    ResponseEntity<ProblemDetail> checksum(ChecksumMismatchException ex) {
        return problem(
            HttpStatus.UNPROCESSABLE_ENTITY,
            "Content checksum mismatch", "CHECKSUM_MISMATCH"
        );
    }

    @ExceptionHandler(UploadInProgressException.class)
    ResponseEntity<ProblemDetail> inProgress(
            UploadInProgressException ex) {
        return problem(
            HttpStatus.CONFLICT,
            "Upload not finalized", "UPLOAD_IN_PROGRESS"
        );
    }

    @ExceptionHandler(UploadIdConflictException.class)
    ResponseEntity<ProblemDetail> idConflict(
            UploadIdConflictException ex) {
        return problem(
            HttpStatus.CONFLICT,
            "Upload ID already used", "UPLOAD_ID_CONFLICT"
        );
    }

    @ExceptionHandler(UploadNotFinalizedException.class)
    ResponseEntity<ProblemDetail> stateConflict(
            UploadNotFinalizedException ex) {
        return problem(
            HttpStatus.CONFLICT,
            "Upload not finalized", "UPLOAD_NOT_FINALIZED"
        );
    }

    @ExceptionHandler(UploadNotFoundException.class)
    ResponseEntity<ProblemDetail> hidden(UploadNotFoundException ex) {
        return problem(
            HttpStatus.NOT_FOUND,
            "Resource not found", "UPLOAD_NOT_FOUND"
        );
    }

    @ExceptionHandler(UploadStorageUnavailableException.class)
    ResponseEntity<ProblemDetail> unavailable(
            UploadStorageUnavailableException ex) {
        return problem(
            HttpStatus.SERVICE_UNAVAILABLE,
            "Storage temporarily unavailable", "STORAGE_UNAVAILABLE"
        );
    }

    private ResponseEntity<ProblemDetail> problem(
            HttpStatus status,
            String safeDetail,
            String code) {
        ProblemDetail body =
            ProblemDetail.forStatusAndDetail(status, safeDetail);
        body.setProperty("code", code);
        return ResponseEntity
            .status(status)
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .cacheControl(CacheControl.noStore())
            .body(body);
    }
}
~~~

Missing multipart parts, servlet parser size errors, and unreadable request bodies occur **before `FileUploadService` ever runs**. When the contract requires consistent Problem Details, add handlers for framework exceptions matching your Spring version (such as multipart size limits and missing parts) instead of handling only service-thrown exceptions.

**Never use `exception.getMessage()` as public detail** for storage or SQL failures. `SdkException` messages may expose endpoints, HTTP metadata, or identifiers. Technical diagnostics belong solely in redacted logs and traces.

### 14.2. `SecurityFilterChain`

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
class UploadApiSecurity {
    @Bean
    SecurityFilterChain uploadsSecurity(HttpSecurity http)
            throws Exception {
        http
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session ->
                session.sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS
                )
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/v1/uploads", "/v1/uploads/**")
                    .authenticated()
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults())
            );
        return http.build();
    }
}
~~~

**`csrf.disable()`** here suits stateless **`Authorization: Bearer`** APIs that do not authenticate via cookies/sessions. Never copy this into cookie-session web applications, which require CSRF protection.

### 14.3. What Security Level Is Tested?

Using **`spring-security-test` `jwt()`** in `MockMvc` injects principals and scopes so tests can focus on **upload logic + SQL + S3**. It **does not prove** the resource server verifies real JWT signatures, `exp`, `iss`, or `aud`. Verify those in a separate authentication suite using test-key-signed JWTs and a real `JwtDecoder`.

Any request rejected at filter or method security must **create no DB session** and **send zero bytes to S3**, even if the client included a full multipart payload.

## 15. Testcontainers: Real PostgreSQL + MinIO for an Upload

### 15.1. Why Not Mock `S3Client` Alone?

Mocking `S3Client` verifies the app **called** `PutObject`, yet fails to check:

- Whether stored object bytes match the original file.
- Whether object keys, buckets, and path-style addressing actually work.
- `HEAD`/`GET`/`Delete` semantics of S3-compatible storage.
- Whether database status aligns with the real object after commits and cleanup.
- Whether SDK serializers, endpoints, credentials, and regions are compatible.

Therefore we use **PostgreSQL Testcontainers** for metadata and a **MinIO `GenericContainer`** for S3 APIs. Results still represent **MinIO tests**—not full verification of every production AWS S3 semantic (versioning, IAM, KMS, cross-region, lifecycle).

### 15.2. Container Startup and Dynamic Properties

Example integration test class using a pinned MinIO release image; confirm the image/tag, SDK, and Testcontainers version exist in your permitted registry before running in CI:

~~~java
import java.net.URI;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.UUID;

import org.junit.jupiter.api.BeforeAll;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Primary;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtException;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import software.amazon.awssdk.auth.credentials.AwsBasicCredentials;
import software.amazon.awssdk.auth.credentials.StaticCredentialsProvider;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.S3Configuration;
import software.amazon.awssdk.services.s3.model.CreateBucketRequest;
import software.amazon.awssdk.services.s3.model.DeleteObjectRequest;
import software.amazon.awssdk.services.s3.model.GetObjectRequest;
import software.amazon.awssdk.services.s3.model.HeadObjectRequest;
import software.amazon.awssdk.services.s3.model.NoSuchKeyException;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@TestConfiguration(proxyBeanMethods = false)
class TestOnlyJwtDecoder {
    @Bean
    @Primary
    JwtDecoder testJwtDecoder() {
        return token -> {
            throw new JwtException(
                "Use test principal postprocessor in this suite"
            );
        };
    }
}

@Testcontainers
@SpringBootTest(properties = {
    "app.upload.cleanup-enabled=false"
})
@AutoConfigureMockMvc
@Import(TestOnlyJwtDecoder.class)
class FileUploadIntegrationIT {

    private static final String BUCKET = "uploads-it";
    private static final String ACCESS = "test-access-key";
    private static final String SECRET = "test-secret-key";

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final GenericContainer<?> minio =
        new GenericContainer<>(
            DockerImageName.parse(
                "minio/minio:RELEASE.2024-04-06T05-26-02Z"
            )
        )
        .withEnv("MINIO_ROOT_USER", ACCESS)
        .withEnv("MINIO_ROOT_PASSWORD", SECRET)
        .withCommand("server", "/data")
        .withExposedPorts(9000)
        .waitingFor(
            Wait.forHttp("/minio/health/ready").forPort(9000)
        );

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url", postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username", postgres::getUsername
        );
        registry.add(
            "spring.datasource.password", postgres::getPassword
        );
        registry.add(
            "app.storage.endpoint", () ->
                "http://" + minio.getHost() + ":" +
                    minio.getMappedPort(9000)
        );
        registry.add("app.storage.access-key", () -> ACCESS);
        registry.add("app.storage.secret-key", () -> SECRET);
        registry.add("app.storage.bucket", () -> BUCKET);
    }

    @BeforeAll
    static void createTestBucket() {
        try (S3Client client = S3Client.builder()
                .endpointOverride(URI.create(
                    "http://" + minio.getHost() + ":" +
                        minio.getMappedPort(9000)
                ))
                .region(Region.US_EAST_1)
                .credentialsProvider(
                    StaticCredentialsProvider.create(
                        AwsBasicCredentials.create(
                            ACCESS, SECRET
                        )
                    )
                )
                .serviceConfiguration(
                    S3Configuration.builder()
                        .pathStyleAccessEnabled(true)
                        .build()
                )
                .build()) {
            client.createBucket(
                CreateBucketRequest.builder()
                    .bucket(BUCKET)
                    .build()
            );
        }
    }

    @Autowired MockMvc mvc;
    @Autowired S3Client s3;
    @Autowired org.springframework.jdbc.core.JdbcTemplate jdbc;
    @Autowired UploadSessionStore sessions;
    @Autowired UploadCleanupStore cleanupStore;
    @Autowired StaleUploadCleaner cleaner;
    @Autowired ObjectStorageGateway storage;

    private final UUID uploadId = UUID.randomUUID();
    private final String tenant =
        "TENANT-IT-" + UUID.randomUUID();

    private String sha256(byte[] data) throws Exception {
        return HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(data)
        );
    }

    private MockMultipartFile file(byte[] data) {
        return new MockMultipartFile(
            "file", "safe-name.txt", "text/plain", data
        );
    }

    private MvcResult upload(
            MockMultipartFile part,
            String expectedSha256) throws Exception {
        return mvc.perform(
            multipart("/v1/uploads")
                .file(part)
                .param("uploadId", uploadId.toString())
                .param("sha256", expectedSha256)
                .with(jwt()
                    .jwt(claims ->
                        claims.claim("tenant_id", tenant)
                    )
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_files.write"
                    )))
        ).andReturn();
    }

    private String statusInDb() {
        return jdbc.queryForObject(
            """
            SELECT status FROM upload_sessions
            WHERE tenant_id = ? AND upload_id = ?
            """,
            String.class, tenant, uploadId
        );
    }

    private boolean objectExists() {
        try {
            s3.headObject(
                HeadObjectRequest.builder()
                    .bucket(BUCKET)
                    .key(UploadSessionStore.keyFor(uploadId))
                    .build()
            );
            return true;
        } catch (NoSuchKeyException missing) {
            return false;
        } catch (
            software.amazon.awssdk.services.s3.model.S3Exception error
        ) {
            if (error.statusCode() == 404) return false;
            throw error;
        }
    }

    @org.junit.jupiter.api.AfterEach
    void cleanupFixture() {
        // Only this method's key and row. Never use FLUSH/TRUNCATE.
        s3.deleteObject(
            DeleteObjectRequest.builder()
                .bucket(BUCKET)
                .key(UploadSessionStore.keyFor(uploadId))
                .build()
        );
        jdbc.update(
            "DELETE FROM upload_sessions WHERE tenant_id = ?",
            tenant
        );
    }
}
~~~

This class is the **setup skeleton**; the test methods in Sections 16–17 go inside this same class before the closing brace. In the lesson text they are split into separate code blocks for readability. In your project, merge imports, fields, and methods into one valid class rather than creating duplicate classes with the same name.

### 15.3. External Prerequisites for the Test Class

- The Spring Boot app, `SecurityFilterChain`, controller, service, store, gateway, and advice from Sections 6–14.
- Flyway/Liquibase migrations creating `upload_sessions`; tests should not bypass migrations with ad-hoc DDL.
- Testcontainers JUnit Jupiter / PostgreSQL and a MinIO image pullable from CI's registry.
- Dependencies: JUnit, Spring Security Test, MockMvc, AWS SDK v2 S3, and PostgreSQL driver.
- An available **Docker runtime**; environments lacking Docker need a suitable runner rather than swapping in mocks and reporting full integration passed.

`TestOnlyJwtDecoder` simply satisfies Spring's resource-server filter chain with a `JwtDecoder` bean in suites using security postprocessors. HTTP JWTs in this suite **do not undergo cryptographic signature checks**; it tests API/authz and storage, not JWT signature verification.

## 16. JUnit Tests: Real Bytes, SHA-256, and Idempotency

Add these methods inside `FileUploadIntegrationIT` from Section 15 along with JUnit `@Test` and Jackson `ObjectMapper` imports:

~~~java
import org.junit.jupiter.api.Test;
import com.fasterxml.jackson.databind.ObjectMapper;

@Autowired ObjectMapper json;

@Test
void successPersistsReadyMetadataAndExactObjectBytes()
        throws Exception {
    byte[] body = new byte[] {
        0x00, 0x01, 0x02, 0x7f, 0x20,
        (byte) 0xc3, (byte) 0xa9, 0x0a
    };
    String expected = sha256(body);

    MvcResult response = upload(file(body), expected);
    assertEquals(201, response.getResponse().getStatus());

    var payload = json.readTree(
        response.getResponse().getContentAsString()
    );
    assertEquals(
        uploadId.toString(), payload.path("uploadId").asText()
    );
    assertEquals("READY", payload.path("status").asText());
    assertEquals(body.length, payload.path("size").asLong());
    assertEquals(expected, payload.path("sha256").asText());

    assertEquals("READY", statusInDb());
    String persistedSha = jdbc.queryForObject(
        """
        SELECT actual_sha256 FROM upload_sessions
        WHERE upload_id = ? AND tenant_id = ?
        """,
        String.class, uploadId, tenant
    );
    assertEquals(expected, persistedSha);

    assertEquals(body.length, s3.headObject(
        HeadObjectRequest.builder()
            .bucket(BUCKET)
            .key(UploadSessionStore.keyFor(uploadId))
            .build()
    ).contentLength());

    byte[] stored = s3.getObjectAsBytes(
        GetObjectRequest.builder()
            .bucket(BUCKET)
            .key(UploadSessionStore.keyFor(uploadId))
            .build()
    ).asByteArray();

    assertArrayEquals(body, stored);
    assertEquals(expected, sha256(stored));
}

@Test
void sameUploadIdAndSameChecksumReturnsExistingReceipt()
        throws Exception {
    byte[] body = "a file with stable contents".getBytes(
        java.nio.charset.StandardCharsets.UTF_8
    );
    String digest = sha256(body);

    MvcResult first = upload(file(body), digest);
    MvcResult replay = upload(file(body), digest);

    assertEquals(201, first.getResponse().getStatus());
    assertEquals(201, replay.getResponse().getStatus());
    assertEquals(
        json.readTree(first.getResponse().getContentAsString()),
        json.readTree(replay.getResponse().getContentAsString())
    );

    Integer rows = jdbc.queryForObject(
        """
        SELECT count(*) FROM upload_sessions
        WHERE tenant_id = ? AND upload_id = ?
        """,
        Integer.class, tenant, uploadId
    );
    assertEquals(1, rows);
    assertEquals("READY", statusInDb());
    assertArrayEquals(
        body,
        s3.getObjectAsBytes(
            GetObjectRequest.builder()
                .bucket(BUCKET)
                .key(UploadSessionStore.keyFor(uploadId))
                .build()
        ).asByteArray()
    );
}

@Test
void sameUploadIdWithDifferentPayloadIsConflict()
        throws Exception {
    byte[] first = "original".getBytes(
        java.nio.charset.StandardCharsets.UTF_8
    );
    byte[] second = "modified".getBytes(
        java.nio.charset.StandardCharsets.UTF_8
    );

    assertEquals(
        201, upload(file(first), sha256(first))
            .getResponse().getStatus()
    );
    MvcResult rejected = upload(file(second), sha256(second));

    assertEquals(409, rejected.getResponse().getStatus());
    assertEquals(
        "UPLOAD_ID_CONFLICT",
        json.readTree(
            rejected.getResponse().getContentAsString()
        ).path("code").asText()
    );
    assertEquals("READY", statusInDb());
    assertArrayEquals(
        first,
        s3.getObjectAsBytes(
            GetObjectRequest.builder()
                .bucket(BUCKET)
                .key(UploadSessionStore.keyFor(uploadId))
                .build()
        ).asByteArray()
    );
}

@Test
void checksumMismatchDoesNotBecomeReady()
        throws Exception {
    byte[] body = "REAL_BYTES".getBytes(
        java.nio.charset.StandardCharsets.UTF_8
    );
    byte[] claimed = "OTHER_BYTES".getBytes(
        java.nio.charset.StandardCharsets.UTF_8
    );

    MvcResult rejected = upload(file(body), sha256(claimed));

    assertEquals(422, rejected.getResponse().getStatus());
    assertEquals(
        "CHECKSUM_MISMATCH",
        json.readTree(
            rejected.getResponse().getContentAsString()
        ).path("code").asText()
    );
    assertEquals("FAILED", statusInDb());
    assertTrue(objectExists()); // PUT may already have succeeded.

    // Never sleep two hours; trigger expiry deterministically.
    jdbc.update(
        """
        UPDATE upload_sessions
        SET expires_at = clock_timestamp() - INTERVAL '1 second'
        WHERE upload_id = ? AND tenant_id = ?
        """,
        uploadId, tenant
    );

    cleaner.runOneBatch();
    assertEquals("ABORTED", statusInDb());
    assertFalse(objectExists());
}

@Test
void invalidChecksumFormatCreatesNeitherRowNorObject()
        throws Exception {
    byte[] bytes = "anything".getBytes(
        java.nio.charset.StandardCharsets.UTF_8
    );

    MvcResult rejected = upload(file(bytes), "not-a-sha256");
    assertEquals(400, rejected.getResponse().getStatus());
    assertEquals(
        0,
        jdbc.queryForObject(
            "SELECT count(*) FROM upload_sessions WHERE upload_id = ?",
            Integer.class, uploadId
        )
    );
    assertFalse(objectExists());
}
~~~

### 16.1. Why Use Binary Bytes Instead of a Simple ASCII String?

The first test includes **`0x00`**, high bytes, and multi-byte sequences. It catches code that accidentally decodes file bytes into a `String` with an incompatible charset, truncates at `NUL`, or alters line endings. **Content hash + byte-for-byte GET** is far stronger than checking filenames and HTTP status codes.

### 16.2. What Does the Retry Test Prove?

The retry test verifies **one DB row** and **an identical receipt**, while service logic returns early on `READY` before `PutObject`. To **count actual storage `PUT` invocations** under concurrency, add adapter instrumentation/test hooks or controlled bucket versioning; seeing identical bytes alone does not prove a second `PutObject` never occurred.

### 16.3. Checksum Mismatch Cannot Pretend Storage Rolled Back

In Section 8's service code, **checksums are computed as the stream passes through `PutObject`**. When the comparison fails, the object already sits in storage even though the DB says `FAILED`. The test deliberately asserts the object exists before cleanup, then forces expiry via SQL to test worker `DELETE` and `ABORTED` marking.

In production setups where client and storage validate SHA-256 on the request before persisting, behavior differs; tests must match the real adapter. Either way, **never forget to clean up persisted bytes** when business validation fails post-PUT.

## 17. JUnit Tests: Authorization, Cleanup, and Races

### 17.1. Missing Scopes or Unauthenticated Requests Must Create No Object

~~~java
@Test
void anonymousUploadIsDeniedBeforePersistence()
        throws Exception {
    byte[] content = "secret".getBytes(
        java.nio.charset.StandardCharsets.UTF_8
    );
    MvcResult response = mvc.perform(
        multipart("/v1/uploads")
            .file(file(content))
            .param("uploadId", uploadId.toString())
            .param("sha256", sha256(content))
    ).andReturn();

    assertEquals(401, response.getResponse().getStatus());
    assertEquals(
        0,
        jdbc.queryForObject(
            "SELECT count(*) FROM upload_sessions WHERE upload_id = ?",
            Integer.class, uploadId
        )
    );
    assertFalse(objectExists());
}

@Test
void readOnlyPrincipalCannotUpload() throws Exception {
    byte[] content = "secret".getBytes(
        java.nio.charset.StandardCharsets.UTF_8
    );
    MvcResult response = mvc.perform(
        multipart("/v1/uploads")
            .file(file(content))
            .param("uploadId", uploadId.toString())
            .param("sha256", sha256(content))
            .with(jwt()
                .jwt(claims -> claims.claim("tenant_id", tenant))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_files.read"
                )))
    ).andReturn();

    assertEquals(403, response.getResponse().getStatus());
    assertEquals(
        0,
        jdbc.queryForObject(
            "SELECT count(*) FROM upload_sessions WHERE upload_id = ?",
            Integer.class, uploadId
        )
    );
    assertFalse(objectExists());
}
~~~

An HTTP `401`/`403` assertion alone does not prove zero side effects ran. Reading **PostgreSQL** and **MinIO** catches applications that accidentally run `PUT` before checking permissions in the controller/service. **`MockMvc` `jwt()` does not validate real signatures**, yet effectively tests method authorization alongside business/storage logic.

### 17.2. `READY` Sessions Must Never Be Deleted by Stale-Upload Cleanup

~~~java
@Test
void expiredTimestampCannotMakeCleanerDeleteReadyObject()
        throws Exception {
    byte[] data = "keep READY content".getBytes(
        java.nio.charset.StandardCharsets.UTF_8
    );
    assertEquals(
        201, upload(file(data), sha256(data))
            .getResponse().getStatus()
    );

    // Deliberately backdate expiry to catch buggy cleanup queries.
    jdbc.update(
        """
        UPDATE upload_sessions
        SET expires_at = clock_timestamp() - INTERVAL '1 day'
        WHERE upload_id = ?
        """,
        uploadId
    );

    cleaner.runOneBatch();

    assertEquals("READY", statusInDb());
    assertTrue(objectExists());
    assertArrayEquals(
        data,
        s3.getObjectAsBytes(
            GetObjectRequest.builder()
                .bucket(BUCKET)
                .key(UploadSessionStore.keyFor(uploadId))
                .build()
        ).asByteArray()
    );
}
~~~

### 17.3. Cleaner Claims First, Uploader Cannot Finalize

~~~java
@Test
void cleanupClaimFencesLateReadyTransition()
        throws Exception {
    byte[] bytes = "race-fixture".getBytes(
        java.nio.charset.StandardCharsets.UTF_8
    );
    String digest = sha256(bytes);
    sessions.begin(uploadId, tenant, bytes.length, digest);

    // Real object already PUT, yet READY has not committed.
    assertEquals(
        digest,
        storage.putAndSha256(
            UploadSessionStore.keyFor(uploadId), file(bytes)
        )
    );

    // Expire session right before cleaner claims it.
    jdbc.update(
        """
        UPDATE upload_sessions
        SET expires_at = clock_timestamp() - INTERVAL '1 second'
        WHERE upload_id = ?
        """,
        uploadId
    );

    CleanupClaim claim = cleanupStore
        .claim("cleaner-test-A", 1, 60).get(0);
    assertEquals(uploadId, claim.uploadId());
    assertEquals("CLEANING", statusInDb());

    // Simulate uploader proceeding after cleaner claimed.
    assertEquals(
        0, sessions.markReady(uploadId, tenant, digest)
    );

    storage.deleteObject(claim.objectKey());
    assertEquals(
        1, cleanupStore.markAborted("cleaner-test-A", claim)
    );
    assertEquals("ABORTED", statusInDb());
    assertFalse(objectExists());
}
~~~

This is a **deterministic interleaving between two state transitions** without `Thread.sleep`. Two threads are unnecessary here: explicit test sequencing verifies the **SQL conditions** and real object state. To test low-level socket/SDK races, use dedicated test hooks or fault proxies.

### 17.4. Lease Expiry and Stale Cleanup Owner Cannot Mark `ABORTED`

~~~java
@Test
void expiredCleanerLeaseCanBeReclaimedButOldOwnerCannotMark()
        throws Exception {
    byte[] bytes = "abandoned".getBytes(
        java.nio.charset.StandardCharsets.UTF_8
    );
    sessions.begin(uploadId, tenant, bytes.length, sha256(bytes));

    jdbc.update(
        """
        UPDATE upload_sessions
        SET expires_at = clock_timestamp() - INTERVAL '1 second'
        WHERE upload_id = ?
        """,
        uploadId
    );

    CleanupClaim a = cleanupStore.claim("worker-A", 1, 90).get(0);
    assertEquals(1L, a.generation());
    assertTrue(
        cleanupStore.claim("worker-B", 1, 90).isEmpty()
    );

    jdbc.update(
        """
        UPDATE upload_sessions
        SET cleanup_lease_until =
            clock_timestamp() - INTERVAL '1 second'
        WHERE upload_id = ?
        """,
        uploadId
    );

    CleanupClaim b = cleanupStore.claim("worker-B", 1, 90).get(0);
    assertEquals(uploadId, b.uploadId());
    assertEquals(2L, b.generation());
    assertEquals(0, cleanupStore.markAborted("worker-A", a));

    storage.deleteObject(b.objectKey());
    assertEquals(1, cleanupStore.markAborted("worker-B", b));
    assertEquals("ABORTED", statusInDb());
}
~~~

**Owner/generation fencing protects only the database mark**; it cannot prevent A from having dispatched `DeleteObject` before its lease expired. Because `CLEANING` forbids transitioning back to `READY`, that cannot delete a `READY` object, though any mid-flight `PUT` can still create a **late orphan** handled by reconciliation.

### 17.5. Scoping Concurrency Tests to the Right Evidence

Running two threads calling `markReady` and `claim()` concurrently can help, yet overlap is not guaranteed if you just submit tasks and wait. To force exact schedules, use **`CountDownLatch`**, **`Phaser`**, or pre-SQL hooks with finite timeouts and `finally` worker cleanup.

The accurate conclusion for Section 17.3 is: **once cleanup claims a session, SQL conditions block `READY` and delete the exact key**. It does not prove every network/lease interleaving is safe—especially the late `PutObject` after `DELETE` scenario in Section 10.

## 18. Fault Injection: `PUT` Persisted Bytes Yet Caller Received an Error

### 18.1. Do Not Only Mock S3 Failing Before Persisting

A mock like:

~~~java
when(s3.putObject(any(PutObjectRequest.class), any(RequestBody.class)))
    .thenThrow(new RuntimeException("timeout"));
~~~

exercises the service's exception branch, yet **never tests the data path when the object actually exists**. If the service mistakenly assumes storage failure implies no object exists, such a mock misses the orphan completely.

A fault adapter can **issue the real `PUT` to MinIO, receive the ACK, and then throw a controlled error**, reproducing the caller's perspective when storage succeeded yet the app saw a failure.

### 18.2. Test-Only Adapter Injecting Failure After Storage ACK

~~~java
import java.io.IOException;
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import org.springframework.web.multipart.MultipartFile;

import software.amazon.awssdk.core.exception.SdkClientException;
import software.amazon.awssdk.services.s3.S3Client;

class FaultAfterPutGateway extends ObjectStorageGateway {
    private final AtomicBoolean throwAfterAck =
        new AtomicBoolean(false);

    FaultAfterPutGateway(S3Client s3, String bucket) {
        super(s3, bucket);
    }

    void failAfterNextSuccessfulPut() {
        throwAfterAck.set(true);
    }

    @Override
    String putAndSha256(String key, MultipartFile file)
            throws IOException {
        String digest = super.putAndSha256(key, file);
        if (throwAfterAck.getAndSet(false)) {
            throw SdkClientException.builder()
                .message("INJECTED_AFTER_STORAGE_ACK")
                .build();
        }
        return digest;
    }
}

@TestConfiguration(proxyBeanMethods = false)
class FaultAfterPutConfiguration {
    @Bean
    @Primary
    FaultAfterPutGateway faultGateway(
            S3Client s3,
            @Value("#{environment.getRequiredProperty('app.storage.bucket')}")
            String bucket) {
        return new FaultAfterPutGateway(s3, bucket);
    }
}
~~~

To wire it into the sample suite, update **`FileUploadIntegrationIT`**:

~~~java
@Import({
    TestOnlyJwtDecoder.class,
    FaultAfterPutConfiguration.class
})
// ...other annotations and FileUploadIntegrationIT class

@Autowired FaultAfterPutGateway faultGateway;
~~~

**This is an intentional test-configuration addition**, not a production bean. Because `FaultAfterPutGateway` is `@Primary` and extends `ObjectStorageGateway`, the service uses it in integration tests; when the flag is off, it delegates straight to real MinIO.

### 18.3. Testing When Storage ACKed Yet the Service Treated It as an Error

~~~java
@Test
void objectCanExistEvenWhenUploadReturnsStorageError()
        throws Exception {
    byte[] content = "object already committed".getBytes(
        java.nio.charset.StandardCharsets.UTF_8
    );
    String expectedSha = sha256(content);
    faultGateway.failAfterNextSuccessfulPut();

    MvcResult response = upload(file(content), expectedSha);

    assertEquals(503, response.getResponse().getStatus());
    String body = response.getResponse().getContentAsString();
    assertEquals(
        "STORAGE_UNAVAILABLE",
        json.readTree(body).path("code").asText()
    );
    assertFalse(body.contains("INJECTED_AFTER_STORAGE_ACK"));

    // Never assume 503 means the object does not exist.
    assertTrue(objectExists());
    assertEquals("FAILED", statusInDb());

    jdbc.update(
        """
        UPDATE upload_sessions
        SET expires_at = clock_timestamp() - INTERVAL '1 second'
        WHERE upload_id = ?
        """,
        uploadId
    );
    cleaner.runOneBatch();

    assertEquals("ABORTED", statusInDb());
    assertFalse(objectExists());
}
~~~

**Scope:** This test uses real MinIO and injects a fault right after `PutObject` ACK. It proves **the caller saw an error while bytes persisted**, and state/cleanup still converged properly. It **does not** test TCP packet loss, packet duplication, or SDK behavior when broker/storage processes crash mid-protocol—those require fault proxies, network toxics, or dedicated topologies.

### 18.4. S3 `DELETE` Succeeds Yet DB Mark `ABORTED` Fails

An interleaving constructed deterministically without shutting down PostgreSQL:

~~~java
@Test
void deleteAckWithoutDbMarkIsRetryableAfterLease()
        throws Exception {
    byte[] bytes = "temporary-blob".getBytes(
        java.nio.charset.StandardCharsets.UTF_8
    );
    sessions.begin(uploadId, tenant, bytes.length, sha256(bytes));
    storage.putAndSha256(
        UploadSessionStore.keyFor(uploadId), file(bytes)
    );
    jdbc.update(
        """
        UPDATE upload_sessions
        SET expires_at = clock_timestamp() - INTERVAL '1 second'
        WHERE upload_id = ?
        """,
        uploadId
    );

    CleanupClaim first = cleanupStore
        .claim("lost-mark-worker", 1, 60).get(0);
    storage.deleteObject(first.objectKey());
    assertFalse(objectExists());

    // Deliberately skip markAborted to simulate process crash.
    assertEquals("CLEANING", statusInDb());
    jdbc.update(
        """
        UPDATE upload_sessions
        SET cleanup_lease_until =
            clock_timestamp() - INTERVAL '1 second'
        WHERE upload_id = ?
        """,
        uploadId
    );

    cleaner.runOneBatch(); // Repeats DELETE, then marks ABORTED.
    assertEquals("ABORTED", statusInDb());
    assertFalse(objectExists());
}
~~~

This tests **idempotent `DELETE` + DB state recovery** without guessing how many bytes `DeleteObject` removed. On versioned, legal-hold, or differently configured buckets, test version-deletion semantics separately.

## 19. Reconciliation When a Late `PUT` Lands After Initial Cleanup

### 19.1. Why Is a Second Sweep Needed?

Consider the sequence:

~~~text
T1: Upload request gets id=U, starts a very slow S3 PutObject.
T2: DB row U expires; cleaner claims CLEANING.
T3: Cleaner DELETEs U → ACK (object absent), marks ABORTED.
T4: Slow S3 PUT from old request finishes; object key U appears.
T5: Uploader calls markReady WHERE status=RECEIVING → 0 rows.
~~~

The DB is `ABORTED`, yet object `U` still consumes storage. If the cleaner scans only `PENDING`/`FAILED`/`CLEANING`, **it will never revisit this `ABORTED` row**. Independent reconciliation is required.

### 19.2. A Minimal Reconciler for `ABORTED` Rows

In this lesson's model, **`ABORTED` is terminal**, and that `uploadId`'s object key **is never reused**. We can periodically sweep `ABORTED` rows past a grace period and re-issue `DELETE`:

~~~java
import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;
import software.amazon.awssdk.core.exception.SdkException;

@Component
class AbortedObjectReconciler {
    private final JdbcTemplate jdbc;
    private final ObjectStorageGateway storage;

    AbortedObjectReconciler(
            JdbcTemplate jdbc,
            ObjectStorageGateway storage) {
        this.jdbc = jdbc;
        this.storage = storage;
    }

    int reconcileBatch() {
        List<String> keys = jdbc.query(
            """
            SELECT object_key
            FROM upload_sessions
            WHERE status = 'ABORTED'
              AND updated_at <
                  clock_timestamp() - INTERVAL '15 minutes'
            ORDER BY updated_at, upload_id
            LIMIT 100
            """,
            (rs, index) -> rs.getString("object_key")
        );

        int deleteAcks = 0;
        for (String key : keys) {
            try {
                // Safe for terminal ABORTED when keys are never reused.
                storage.deleteObject(key);
                deleteAcks++;
            } catch (SdkException ex) {
                // Production: metrics/alerts/backoff and safe error code.
            }
        }
        return deleteAcks;
    }
}
~~~

This is a **DB-driven reconciliation** pattern. It incurs repeated `DELETE` calls on old `ABORTED` keys unless paired with a reconciled marker or retention window, so production adds batch pacing, audits, `last_reconciled` timestamps, retention, or object-inventory sweeps. For objects **missing any DB row** due to corruption/purges, list/inventory storage and reconcile to catch remaining orphans.

### 19.3. JUnit Reproducing Late `PUT` and Reconciliation

Add `@Autowired AbortedObjectReconciler reconciler` to `FileUploadIntegrationIT`:

~~~java
@Test
void latePutAfterCleanupIsReconciledNotMarkedReady()
        throws Exception {
    byte[] bytes = "late-after-delete".getBytes(
        java.nio.charset.StandardCharsets.UTF_8
    );
    String hash = sha256(bytes);
    sessions.begin(uploadId, tenant, bytes.length, hash);

    jdbc.update(
        """
        UPDATE upload_sessions
        SET expires_at = clock_timestamp() - INTERVAL '1 second'
        WHERE upload_id = ?
        """,
        uploadId
    );

    cleaner.runOneBatch();
    assertEquals("ABORTED", statusInDb());
    assertFalse(objectExists());

    // Simulate the tail end of a PUT started before
    // cleaner DELETE whose ACK arrives late.
    storage.putAndSha256(
        UploadSessionStore.keyFor(uploadId), file(bytes)
    );
    assertTrue(objectExists());
    assertEquals(0, sessions.markReady(uploadId, tenant, hash));

    // Test alters timestamp only for deterministic triggering.
    jdbc.update(
        """
        UPDATE upload_sessions
        SET updated_at = clock_timestamp() - INTERVAL '16 minutes'
        WHERE upload_id = ? AND status = 'ABORTED'
        """,
        uploadId
    );

    reconciler.reconcileBatch();
    assertEquals("ABORTED", statusInDb());
    assertFalse(objectExists());
}
~~~

**Limitation to state explicitly:** This test issues `PUT` **after `DELETE`** directly to establish the same end state as a late-write race. It does not inject packet-level concurrency into a live running HTTP upload. Still, it verifies the crucial invariant: **`ABORTED` never becomes `READY`**, and a late-created object has a cleanup path.

### 19.4. Why Can Reconciliation Not Run Just Once?

If a very slow `PUT` finishes right after the reconciler sweeps, the object reappears. Therefore you need:

- Protocol/gateway time limits on `PUT` and part uploads.
- Retaining `ABORTED` metadata long enough.
- Repeated reconciliation sweeps governed by grace and retention policies.
- Object inventories/lifecycles as a safety net with orphan-count/age metrics.
- Never reusing an `ABORTED` object key for a new upload.

Only when storage itself blocks late writers (e.g., unique immutable keys + conditional operations/version policies plus verified credential revocation) can you strengthen guarantees. **DB fencing never automatically fences an in-flight S3 `PutObject` over the network.**

## 20. JUnit Testing Incomplete S3 Multipart Uploads

### 20.1. What Can MinIO Test?

MinIO exposes S3-compatible APIs to test:

- **`CreateMultipartUpload`** returning an S3 `uploadId`.
- **`UploadPart`** persisting individual part bytes.
- **`HEAD` object before Complete** sees no complete object.
- **`AbortMultipartUpload`** cleaning up the multipart session and parts.
- **`CompleteMultipartUpload`** assembling parts in order of `partNumber`/`ETag`.
- **`GET` after Complete** verifying real bytes.

Avoid sending non-final parts smaller than **5 MiB** under standard S3 rules—a constraint distinct from HTTP `MultipartFile`.

### 20.2. Testing Abort of an Incomplete Multipart Upload

Add these methods to `FileUploadIntegrationIT` with the relevant AWS SDK v2 imports:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.TimeUnit;

import software.amazon.awssdk.core.sync.RequestBody;
import software.amazon.awssdk.services.s3.model.CreateMultipartUploadRequest;
import software.amazon.awssdk.services.s3.model.UploadPartRequest;
import software.amazon.awssdk.services.s3.model.AbortMultipartUploadRequest;
import software.amazon.awssdk.services.s3.model.ListMultipartUploadsRequest;

@Test
void unfinishedMultipartPartsCanBeAborted()
        throws Exception {
    String key = UploadSessionStore.keyFor(uploadId);
    String storageUploadId = s3.createMultipartUpload(
        CreateMultipartUploadRequest.builder()
            .bucket(BUCKET)
            .key(key)
            .build()
    ).uploadId();

    boolean aborted = false;
    try {
        byte[] firstPart = new byte[5 * 1024 * 1024];
        Arrays.fill(firstPart, (byte) 0x42);

        s3.uploadPart(
            UploadPartRequest.builder()
                .bucket(BUCKET)
                .key(key)
                .uploadId(storageUploadId)
                .partNumber(1)
                .contentLength((long) firstPart.length)
                .build(),
            RequestBody.fromBytes(firstPart)
        );

        // Uncompleted parts are not a readable object.
        assertFalse(objectExists());

        s3.abortMultipartUpload(
            AbortMultipartUploadRequest.builder()
                .bucket(BUCKET)
                .key(key)
                .uploadId(storageUploadId)
                .build()
        );
        aborted = true;

        // Verify multipart session disappears from listings
        // using a deadline instead of a fixed sleep.
        boolean stillListed;
        long deadline =
            System.nanoTime() + TimeUnit.SECONDS.toNanos(10);
        do {
            stillListed = s3.listMultipartUploads(
                ListMultipartUploadsRequest.builder()
                    .bucket(BUCKET)
                    .prefix(key)
                    .build()
            ).uploads().stream().anyMatch(
                item -> storageUploadId.equals(item.uploadId())
            );
            if (!stillListed) break;
        } while (System.nanoTime() < deadline);

        assertFalse(stillListed);
        assertFalse(objectExists());
    } finally {
        if (!aborted) {
            // Best-effort fixture cleanup if assertions fail.
            try {
                s3.abortMultipartUpload(
                    AbortMultipartUploadRequest.builder()
                        .bucket(BUCKET)
                        .key(key)
                        .uploadId(storageUploadId)
                        .build()
                );
            } catch (RuntimeException ignored) {
                // If cleanup fails, CI should retain diagnostics.
            }
        }
    }
}
~~~

**Scope:** This test invokes real MinIO multipart APIs rather than faking SDK responses. It does not spin up a client uploading parts concurrently with `Abort`; in-flight parts finishing after `Abort` require fault injection or dedicated transport tests.

### 20.3. Testing Complete Assembling All Bytes

~~~java
import software.amazon.awssdk.services.s3.model.CompletedPart;
import software.amazon.awssdk.services.s3.model.CompletedMultipartUpload;
import software.amazon.awssdk.services.s3.model.CompleteMultipartUploadRequest;

@Test
void completedMultipartObjectContainsExactOrderedBytes()
        throws Exception {
    String key = UploadSessionStore.keyFor(uploadId);
    String storageUploadId = s3.createMultipartUpload(
        CreateMultipartUploadRequest.builder()
            .bucket(BUCKET)
            .key(key)
            .build()
    ).uploadId();

    boolean completed = false;
    try {
        byte[] firstPart = new byte[5 * 1024 * 1024];
        Arrays.fill(firstPart, (byte) 0x31);
        byte[] lastPart = "LAST_PART".getBytes(
            java.nio.charset.StandardCharsets.UTF_8
        );

        String etagOne = s3.uploadPart(
            UploadPartRequest.builder()
                .bucket(BUCKET)
                .key(key)
                .uploadId(storageUploadId)
                .partNumber(1)
                .contentLength((long) firstPart.length)
                .build(),
            RequestBody.fromBytes(firstPart)
        ).eTag();
        String etagTwo = s3.uploadPart(
            UploadPartRequest.builder()
                .bucket(BUCKET)
                .key(key)
                .uploadId(storageUploadId)
                .partNumber(2)
                .contentLength((long) lastPart.length)
                .build(),
            RequestBody.fromBytes(lastPart)
        ).eTag();

        s3.completeMultipartUpload(
            CompleteMultipartUploadRequest.builder()
                .bucket(BUCKET)
                .key(key)
                .uploadId(storageUploadId)
                .multipartUpload(
                    CompletedMultipartUpload.builder()
                        .parts(
                            CompletedPart.builder()
                                .partNumber(1)
                                .eTag(etagOne).build(),
                            CompletedPart.builder()
                                .partNumber(2)
                                .eTag(etagTwo).build()
                        ).build()
                )
                .build()
        );
        completed = true;

        byte[] actual = s3.getObjectAsBytes(
            GetObjectRequest.builder()
                .bucket(BUCKET).key(key).build()
        ).asByteArray();

        byte[] expected = new byte[
            firstPart.length + lastPart.length
        ];
        System.arraycopy(
            firstPart, 0, expected, 0, firstPart.length
        );
        System.arraycopy(
            lastPart, 0, expected,
            firstPart.length, lastPart.length
        );

        assertArrayEquals(expected, actual);
        assertEquals(sha256(expected), sha256(actual));
    } finally {
        if (!completed) {
            s3.abortMultipartUpload(
                AbortMultipartUploadRequest.builder()
                    .bucket(BUCKET).key(key)
                    .uploadId(storageUploadId).build()
            );
        }
        // @AfterEach also deletes the completed object if completed.
    }
}
~~~

This test allocates slightly over 5 MiB for the first part's bytes; keep it in the **integration suite** and avoid multiplying memory-heavy cases to the point of exhausting CI RAM. Multi-GB upload stress tests belong in a separate performance tier.

### 20.4. Why Abort Tests Alone Are Not Enough for Production

In production:

- A client can keep sending **`UploadPart`** while the backend calls **`AbortMultipartUpload`**.
- A `CompleteMultipartUpload` timeout can leave an **uncertain outcome**.
- Object stores enforce versioning, lifecycle, and policies absent from standalone MinIO.
- Uploaded parts may linger in in-flight requests or replication pipelines.
- Buckets with IAM restrictions or Object Lock can reject aborts/deletes.

Alongside S3-compatible API tests, enforce **revoking presigned URL issuance, draining in-flight uploads, controlled abort retries, and inventory/lifecycle reconciliation**.

## 21. Security and Data Isolation During Upload and Cleanup

### 21.1. Filenames and Object Keys Are Untrusted Inputs

Clients may supply filenames like:

~~~text
../../private/tenant-B-report.pdf
...%2f...%2fsecret.txt
file-with-control-characters
invoice.pdf.exe
~~~

Never concatenate raw filenames into filesystem paths or object keys. On local filesystems, canonicalize and enforce containment inside the storage root after resolving; on S3 object stores, slashes are just key characters yet **can still cause namespace or access confusion**.

Server-generated keys use UUIDs, while `fileName` metadata for display is normalized/sanitized and length-capped. Never use original filenames for authorization decisions.

### 21.2. `Content-Type` Does Not Prove Content Is Safe

~~~text
filename = photo.png
Content-Type = image/png
body = HTML/script or arbitrary bytes
~~~

Clients can spoof MIME types. When permitting downloads:

- Consider sniffing/format detection for supported types.
- Set **`Content-Disposition: attachment`** whenever browsers must not render inline.
- Set **`X-Content-Type-Options: nosniff`** and CSP when serving via web browsers.
- Isolate untrusted user content onto a separate domain/bucket away from the app origin where appropriate.
- Run malware scans before reaching `READY` if required by policy.
- Cap decompression bombs, archive nesting, and media processing timeouts.

Tests must verify **file delivery and content headers**, not only `PutObject`.

### 21.3. Authentication and Authorization on Every Endpoint

Not only `POST` upload—all of these need tenant scoping:

- `GET` upload status (prevent probing another tenant's UUIDs).
- `GET` file/download URL (only `READY`, post-scan if applicable).
- `POST` complete (never finalize another tenant's session).
- `DELETE`/cancel session (never abort someone else's `storageUploadId`).
- `LIST` file metadata (filter by tenant/owner and cursor).
- Worker cleanup / admin replay (system privileges and auditing).

Once an authorized presigned URL is issued, it acts as a bearer capability within its signature. Keep URLs out of logs, `Referer` headers, analytics, and untrusted clipboards; tighten TTLs and scope.

### 21.4. Never Leak Existence Across Different Statuses or Errors

Suppose tenant-A owns `uploadId U` and tenant-B guesses `U`:

- Tenant-B `GET U`: return generic `404` per anti-enumeration policy.
- Tenant-B `POST U`: never disclose private filename, size, hash, or owner.
- Even if `U` is `READY`, tenant-B's response must never include A's receipt.
- Backend **never calls S3** using a raw key chosen by tenant-B.
- Audit logs may keep safe IDs while public error bodies expose neither buckets nor keys.

Asserting only **`403`/`404`** is insufficient if the response body leaks `ownerTenant` or `objectKey`. Inspect response bodies, headers, and confirm MinIO state stays untouched after rejected requests.

### 21.5. Quotas and Abuse

A user can open millions of `RECEIVING` sessions without sending a single byte, bloating outbox/metadata tables and storage parts. Enforce:

- **Max concurrent uploads** and total storage quotas per tenant.
- Max file size, rate limits, bytes/minute, and session TTLs.
- Max incomplete multipart uploads/parts per tenant where supported by the provider.
- Bounded retries and backpressure so JDBC pools, HTTP workers, and object-store connections never starve.
- Monitor whether cleanup keeps pace with newly opened sessions.

**Cleanup never replaces quotas.** Cleaning files after two hours still lets an attacker exhaust resources for two full hours without admission control.

### 21.6. Object Metadata and Retention

Metadata may include:

~~~text
content hash
mime type
original filename
tenant/owner identifiers
virus scan result
retention/legal-hold flags
created/ready timestamps
~~~

Never expose all metadata blindly through APIs. If objects fall under retention or legal holds, cleaners **must not bypass** policies solely due to session expiry, and version deletions must be audited. Production must separate **technical cleanup of aborted uploads** from **user-requested data deletion**, since retention windows and permissions differ.

## 22. Observability: Stuck Uploads, Orphaned Bytes, and Storage Cost

### 22.1. Metrics to Collect

| Metric | Question Answered | Notes |
|---|---|---|
| **`upload_sessions_by_status`** | How many `RECEIVING`/`FAILED`/`CLEANING`/`READY`/`ABORTED`? | Separate active vs. terminal sessions |
| **`upload_oldest_receiving_age_seconds`** | How old is the oldest unfinalized session? | Alerts on stuck requests |
| **`upload_failed_total{cause}`** | Storage timeout, bad checksum, client disconnect? | Use safe low-cardinality error codes only |
| **`upload_bytes_received_total`** | How much data entered HTTP ingress? | Distinguish from bytes actually persisted in S3 |
| **`storage_put_success/failure_total`** | Did S3 `PUT` ACK or time out? | Timeouts still imply unknown outcomes |
| **`storage_put_duration_seconds`** | How slow is storage right now? | Track P95/P99 per environment |
| **`cleanup_claimed_total`** | How many sessions did workers claim? | Does not mean `DELETE` succeeded |
| **`cleanup_delete_ack_total`** | How many `DELETE` ACKs came from storage? | Does not mean DB marked `ABORTED` |
| **`cleanup_mark_aborted_total`** | Did DB commit `ABORTED`? | May trail `DELETE` ACKs during retries |
| **`cleanup_expired_lease_count`** | Are workers crashing or getting stuck? | Could indicate timeouts or oversized batches |
| **`reconcile_orphan_found_total`** | Were late `PUT`s or orphans discovered? | Measured from inventory + DB cross-check |
| **`incomplete_multipart_upload_count/age`** | Are leftover parts burning storage? | Per provider/inventory |
| **`storage_bytes_unreferenced_estimate`** | Bytes lacking `READY` metadata? | Estimate; not always real-time exact |
| **`ready_missing_object_total`** | DB `READY` yet `HEAD`/`GET` fails? | Data correctness incident |

An upload backend can return **`201`** on 99% of requests while leaking terabytes of orphans from the remaining 1% if cleanup breaks. Tracking only HTTP success/error rates **cannot catch cost and consistency drift**.

### 22.2. SQL to Spot Stuck Sessions

~~~sql
SELECT status, count(*) AS total
FROM upload_sessions
GROUP BY status
ORDER BY status;
~~~

~~~sql
SELECT
    count(*) AS stale_receiving,
    MIN(created_at) AS oldest_created_at
FROM upload_sessions
WHERE status = 'RECEIVING'
  AND expires_at <= clock_timestamp();
~~~

~~~sql
SELECT
    count(*) AS expired_cleanup_leases
FROM upload_sessions
WHERE status = 'CLEANING'
  AND cleanup_lease_until < clock_timestamp();
~~~

Never treat **`count(status = 'FAILED')`** as the sole proxy for orphans; an object may have succeeded `PUT` while the DB stayed `RECEIVING` during a DB outage, or conversely be `FAILED` with zero bytes in storage.

### 22.3. Tracing Across Three Identifier Domains

A request trace links:

~~~text
HTTP requestId / traceId
  → authenticated tenant + uploadId
  → database upload_sessions row
  → objectKey (internal)
  → S3 requestId / part uploadId
  → cleanup workerId + generation
  → reconciliation actions
~~~

Correlating by **`uploadId`** is invaluable, yet `objectKey`, presigned URLs, and storage credentials must never leak into public error payloads. When internal object keys are logged, apply ACLs, retention, and redaction matching data sensitivity.

### 22.4. Runbook for Growing Orphans

**Symptom:** `upload_sessions` `READY` count grows slowly while bucket usage spikes and many objects lack `READY` rows.

Procedure:

1. Separate usage across **completed objects**, **incomplete multipart parts**, old versions, and orphans; tooling counts each differently.
2. Check counts of expired `RECEIVING`/`FAILED`/`CLEANING` rows.
3. Verify whether the cleanup scheduler is running and workers are claiming rows.
4. Inspect `DELETE` ACKs, `markAborted` counts, lease expirations, and sanitized error codes.
5. For multipart parts, inspect **`ListMultipartUploads`/`ListParts`** or inventory/lifecycle rules.
6. For `ABORTED` sessions whose key still exists, check late `PUT`s and reconciliation gaps.
7. For missing `READY` objects, verify cleanup queries never claimed `READY` rows, and audit IAM/lifecycle/object versioning.
8. If bulk cleanup is needed, scope strictly to verified prefixes, produce a dry-run report, require approval, and never run bucket-wide deletes.
9. After remediation, add an integration test reproducing the buggy interleaving and alert on orphan age/storage growth.

### 22.5. Backpressure and Connection Pools

Server-mediated uploads consume:

- HTTP request threads/connections or reactive event-loop resources.
- Multipart memory and temp disk spool.
- S3 client connection pools and network bandwidth.
- CPU for checksums and scanning.
- Short PostgreSQL connections for begin/finalize.

Holding JDBC transactions open while streaming huge files starves DB connections for minutes. Separating state transitions from network `PUT`s fixes that bottleneck in exchange for **needing cleanup of unfinished sessions**.

Never scan the entire bucket every minute or send hundreds of thousands of concurrent `DELETE`s that trigger storage rate limits and lengthen user upload timeouts.

## 23. Testing Strategy and Stable CI

### 23.1. Different Suites Need Different Real Components

| Suite | Tools | Evidence Obtained | Not Yet Proved |
|---|---|---|---|
| **Unit validation** | JUnit + test doubles | Size/hash formats, filename policy, error mapping | Bytes in real object store |
| **Spring MVC slice** | `@WebMvcTest` + `MockMvc` | Multipart binding, validation, security mapping | S3/PostgreSQL transactions |
| **DB integration** | Spring TestContext + PostgreSQL Testcontainers | Session states, idempotency/conditional updates | Storage bytes |
| **Object store integration** | AWS SDK v2 + MinIO Testcontainers | `PUT`/`GET`/`HEAD`/`DELETE`, multipart complete/abort | Spring controller + DB |
| **Full upload integration** | `@SpringBootTest` + `MockMvc` + PostgreSQL + MinIO | HTTP response + metadata + bytes + cleanup | Public gateway/TLS/AWS-specific IAM |
| **Fault-injection integration** | Fault adapter or network proxy + real storage/DB | Ambiguous outcomes, retries, stale-write cleanup | All production network partition modes |
| **Presigned/direct upload E2E** | HTTP client + S3-compatible store + backend | URL signature/scope, complete/abort workflow | All provider-specific storage policies |
| **Resilience/performance** | Multi-instance/gateway/load tools | Backpressure, timeouts, throughput/lag | Every production workload |

**You do not need MinIO for every unit test**, yet you cannot prove `DeleteObject`/`AbortMultipartUpload` works using a mocked repository.

### 23.2. JUnit / Spring TestContext Lifecycle

In our example, static **`@Container`** MinIO and PostgreSQL instances are scoped per test class. Spring TestContext may **cache the `ApplicationContext`** across classes sharing configuration. If a cached context outlives the previous class's stopped container, `DataSource` and `S3Client` point at closed ports.

Keep synchronized:

- Container lifecycles and Spring context caching.
- `app.storage.endpoint` dynamically bound to the running container.
- Bucket creation **after the container is ready** and before the first test.
- Per-UUID object/row cleanup.
- Never slap **`@DirtiesContext`** around as a substitute for cleaning up databases and buckets.

When multiple test classes run concurrently against a shared bucket, never **`DeleteBucket` or list+delete a shared prefix** in `@AfterEach`. Use isolated keys/namespaces and worker ownership.

### 23.3. `@Transactional` on JUnit Methods Can Falsify Tests

If a JUnit method is annotated with **`@Transactional`** and inserts a session in an uncommitted test transaction, a background cleaner or HTTP server thread cannot see it. When the test rolls back, any completed S3 `PUT` **does not roll back**, leaving an orphan the test assumes was cleaned up.

In full integration tests:

1. Seed DB rows and commit before invoking workers or background processes.
2. Never expect test-managed transaction rollbacks to undo S3 objects.
3. Re-query the DB after methods and inspect MinIO directly.
4. Clean up only after workers/async tasks finish or are cleanly canceled.

### 23.4. Never Hardcode Ports or Real Credentials

Testcontainers assigns dynamic mapped ports. MinIO credentials in this lesson are **synthetic test-only container credentials**, not production secrets. Tests configure `S3Client` `endpointOverride` via `@DynamicPropertySource`, never hardcoding `localhost:9000`.

In CI:

- Provide a compatible Docker/container runtime.
- Pin image tags after confirming registry availability and SDK compatibility.
- Never print `Authorization: Bearer`, presigned URLs, or object-store secret keys in logs.
- Never target production S3 buckets, AWS IAM credentials, or production databases.
- Bound concurrency/resources when running MinIO, PostgreSQL, and 5 MiB multipart tests in parallel.

### 23.5. Proper Gradle / JUnit Task Configuration

Suggested layout:

~~~text
src/test/java/
  UploadValidationTest.java
  UploadControllerWebSliceTest.java

src/integrationTest/java/
  FileUploadIntegrationIT.java
  S3MultipartLifecycleIT.java
  UploadCleanupRaceIT.java

src/main/resources/db/migration/
  V1__upload_sessions.sql
~~~

`src/integrationTest/java` runs in Gradle only when a JVM Test Suite or dedicated source set/task is configured. Reference CI command:

~~~bash
./gradlew test integrationTest
~~~

This command **does not imply** every project already defines an `integrationTest` task. If a project uses only `test`, organize or configure tasks to fit your build. Never enable `ignoreFailures` on core data-integrity and security tests.

### 23.6. Network Tests Must Never Rely on Random Sleeps

For failure windows:

- Use a **test hook** after `PutObject` ACK before DB finalization to test orphan paths.
- Use **latches/barriers** to align cleanup claims cleanly between two operations.
- Use **Toxiproxy/traffic shaping** in dedicated test environments when genuinely testing socket timeouts, packet loss, or network partitions.
- Use deadline-bounded polling over **real state** for async tasks.
- Backdate expiry/lease timestamps via SQL in DB tests instead of sleeping for hours.
- Clean up workers, abort S3 multipart sessions, and remove test resources in `finally`/teardown.

**Never embed `Thread.sleep(100)` in production code** to "make races easier to hit" or stabilize timings—it changes system timing without providing real proof across CPUs and networks.

### 23.7. Distinguish Correctness Tests from Performance Tests

A JUnit assertion like "uploading 20 MiB must finish under 200 ms" flakes under Docker startup, CI CPU contention, disk spooling, TCP handshakes, and GC. Correctness tests need generous timeouts solely to catch hangs; performance belongs in a dedicated suite measuring:

- Representative file sizes and concurrency levels.
- Realistic retry and client disconnect rates.
- Bandwidth across proxy ↔ app ↔ object store.
- Disk spool usage, heap, S3 connection pool, and PostgreSQL pool utilization.
- P50/P95/P99 latency, throughput, error rate, and orphan accumulation rate.
- Cleanup throughput/backlog and age-to-delete.

Never assume a fast `PUT` in standalone MinIO guarantees identical production S3 latency or durability.

## 24. Failure-Injection Matrix and Boundary-Based Diagnostics

### 24.1. Given–When–Then for Critical Failure Scenarios

| Failure Window | Given | When | Must Prove | Test Layer |
|---|---|---|---|---|
| Missing authentication | Empty DB/bucket | POST without Bearer | 401, no row and no object | MockMvc + PostgreSQL/MinIO |
| Missing permission | Token with only `files.read` | POST bytes | 403, zero side effects | Spring Security + real stores |
| Invalid checksum format | Valid file, malformed hash | POST | 400, no session/object created | MVC + DB/MinIO |
| Oversized file | Max-size policy | Send large multipart | 413/contract error, nothing persisted | Gateway/MVC integration |
| Client drops mid-HTTP body to MVC parser | Controller may not run | Cut HTTP socket mid-parse | Likely no session/object; never `READY` | `RANDOM_PORT` + fault proxy |
| Backend → S3 drops after DB begin | `RECEIVING` session | Cut S3 socket | Not `READY`; ambiguous outcome eventually cleaned | S3 fault proxy + DB |
| S3 PUT fails before commit | `RECEIVING` session | Storage fault | `FAILED`/retryable `RECEIVING`, not `READY` | Fault adapter + MinIO |
| S3 PUT ACKs then caller errors | S3 holds bytes | Throw after `PutObject` | 503, orphan candidate cleaned up | Section 18 test |
| Checksum mismatch after PUT | Bytes stored | Compare expected vs. actual | 422, `FAILED`, then `ABORTED` post-cleanup | Section 16 test |
| DB finalize fails after PUT | S3 holds object | `markReady` throws/rolls back | Not `READY`, eventually cleaned up | DB fault hook + MinIO |
| HTTP response lost after `READY` | DB `READY`, S3 has object | Cut response | Client retry with old ID gets old receipt | `RANDOM_PORT` + proxy |
| Retry same ID, altered content | `READY` ID | POST different size/hash | 409, old object untouched | Section 16 test |
| Cleanup claims before finalize | Expired `RECEIVING` | Cleaner claims then uploader marks | 0 updated rows, never `READY` | Section 17 test |
| Cleaner `DELETE`s then crashes | `CLEANING` session | Skip DB mark, lease expires | Reclaimed; repeated `DELETE`; `ABORTED` | Section 18 test |
| Late `PUT` lands after `DELETE` | DB `ABORTED` | Slow S3 PUT finishes late | Reconciler cleans up orphan | Section 19 test |
| `READY` row past timestamp | `READY` with object | Run stale cleaner | Never deleted by mistake | Section 17 test |
| Incomplete S3 multipart | Multiple parts uploaded | `AbortMultipartUpload` | No `READY` object, parts removed | Section 20 test |
| S3 Complete times out | All parts uploaded | Drop Complete ACK | Ambiguous outcome; inspect object/parts/version | Fault proxy + S3 API |
| `READY` object deleted externally | DB `READY` | Storage lifecycle/operator delete | Safe download failure, integrity alert | Resilience integration |
| Versioned delete | Versioning enabled | `DeleteObject` | Distinguish markers vs. versions per policy | Provider-specific suite |
| Another tenant guesses UUID | A's object/row | B calls status/download | Leaks neither receipt nor object | AuthZ + DB/MinIO |

**Do not cram every row into a single JUnit test.** Each case has its own boundary and harness. Checksums and SQL claims on local MinIO run fast and often; fault proxies, real TCP drops, and AWS versioning fit specialized suites.

### 24.2. Symptom → Cause → How to Check

| Symptom | Common Cause | How to Investigate |
|---|---|---|
| HTTP 201 yet S3 `HEAD` 404 | Wrong PUT key/bucket or object deleted | Compare internal key, S3 `requestId`, DB `READY` |
| Object in S3 yet DB not `READY` | `markReady` failed, checksum mismatch, cleanup race | Inspect `upload_sessions`, `last_error_code`, expiry |
| Sessions stuck `RECEIVING` for hours | Dropped clients, crashed workers, failed DB marks | Age/lease, request logs, storage inventory |
| `FAILED` sessions while bucket grows | PUT committed before timeout, cleanup not running | `HEAD`/list keys, failed counts, cleaner |
| Cleanup reports success yet object returns | Late `PutObject`, presigned URL still used | Object `LastModified`, upload request timeline |
| `READY` objects getting deleted | Buggy cleanup query filter or lifecycle rule | State transitions, storage audit logs, versioning |
| `CLEANING` never reaches `ABORTED` | `DeleteObject` timeout, DB mark error, expired leases | Worker logs, `cleanup_generation`, metrics |
| One `uploadId` spawns multiple versions | Concurrent retries/overwrites on same key | Idempotency guard, bucket versioning |
| Multipart parts grow with no visible object | Never completed, missing/failed abort | `ListMultipartUploads`/parts, lifecycle |
| Download serves wrong tenant's file | Broken tenant-scoped SQL/key policy | Security principal, DB query, key ownership |
| Passes alone, suite gets MinIO connection refused | TestContext reused stopped container endpoint | Lifecycle/context reuse, dynamic properties |
| `@Transactional` test misses cleanup | Uncommitted fixture, background thread in separate tx | Commit boundaries and transaction visibility |
| CI disk fills during upload tests | Uncleaned multipart spool/parts | Temp dirs, container volumes, `finally` aborts |
| ETag differs from file hash | Multipart upload/SSE/provider-specific ETag | Compute SHA-256 on actual bytes |

### 24.3. Real-World Investigation Case

**Symptom:** 500 expired `RECEIVING` sessions sit in PostgreSQL while MinIO holds 400 objects under `private-uploads`. Users report intermittent `503` errors and occasional `201` responses whose files fail to download.

Investigation workflow:

1. Group sessions by status, `createdAt`, `expiresAt`, and error code—do not delete everything blindly.
2. For `503` sessions, resolve `objectKey` by `uploadId` and check whether storage `PUT` actually committed.
3. For `201` sessions failing downloads, verify `READY` metadata, tenant scope, `HEAD`/`GET`, checksums, and bucket/versions.
4. Inspect **cleanup workers**: claim generations, expired leases, `DeleteObject` ACKs vs. `markAborted` commits.
5. Check access logs for **late `PUT`s**: object `LastModified` timestamps newer than `ABORTED` timestamps.
6. If using presigned URLs, audit TTLs, `PUT` start times, in-flight parts, and complete/abort paths.
7. Run reconciliation in dry-run or narrow scope; never bulk-delete an unverified prefix.
8. Add regression tests for the discovered failure window and alert on orphan age and storage growth.

The right fix is never simply "bump HTTP timeouts" or "run `DELETE` more often." Longer timeouts mask symptoms without making DB and object storage atomic; aggressive cleanup without state guards risks deleting active uploads.

## 25. Practical Exercises

### Exercise A — Build the Upload State Machine

A system uploads PDFs via Spring MVC to MinIO with PostgreSQL metadata. Successful requests must make files downloadable; failed uploads must clean up bytes.

Tasks:

1. Diagram states **`RECEIVING`, `READY`, `FAILED`, `CLEANING`, `ABORTED`**.
2. Define the sole condition allowing transition to `READY`.
3. Place transaction boundaries across `INSERT` session, S3 `PUT`, and `UPDATE READY`.
4. Explain why a single `@Transactional` Java method cannot safely guard all three steps.
5. Write a PostgreSQL/MinIO integration test verifying status, file bytes, and checksum on success.
6. Write a negative test with a bad checksum and prove cleanup actually removes the object.

### Exercise B — DB Commit Fails After `PutObject`

Given:

~~~text
PostgreSQL INSERT RECEIVING → COMMIT
MinIO PutObject → ACK
PostgreSQL UPDATE READY → connection refused
Client receives 503
~~~

Design:

- What state remains in the database, and how might the object exist?
- What public HTTP error body and machine-readable code are safe?
- What should a client retrying the same `uploadId` receive per contract?
- How long should the reaper wait before cleaning up?
- How do you guarantee `READY` is never returned when DB `UPDATE` fails to commit?
- Why does calling **`DeleteObject` inside `catch`** still fail to create an atomic transaction?

Add a fault-injection test against real MinIO injecting the DB failure at that exact boundary—do not mock both systems.

### Exercise C — Never Delete a `READY` Object by Mistake

Given:

~~~text
Upload U1: READY, expires_at in the past.
Upload U2: FAILED, expires_at in the past.
Upload U3: RECEIVING, expires_at in the future.
~~~

When the cleanup worker runs:

1. U1 **must not** be claimed or deleted.
2. U2 is eligible to be claimed and deleted.
3. U3 is not yet eligible for cleanup.

Write the SQL **`FOR UPDATE SKIP LOCKED` + conditional `UPDATE`** and a JUnit test querying PostgreSQL/MinIO afterward. Explain why `SELECT` followed by `DELETE` fails if U1 changes state between the two statements.

### Exercise D — Late `PUT` After `ABORTED`

Given:

~~~text
T1 Uploader starts S3 PUT.
T2 Cleaner sees expired session, moves to CLEANING.
T3 Cleaner DELETEs key, gets ACK, marks ABORTED.
T4 Slow PUT finishes, object appears.
~~~

Tasks:

1. Explain why **PostgreSQL leases/fencing** cannot stop T4.
2. Prove the uploader cannot transition `ABORTED` to `READY`.
3. Write a test simulating a late storage `PUT` and assert the orphan state.
4. Design a reconciliation worker running after grace, cross-checking DB and deleting the exact key.
5. Identify risks if an old `uploadId`/key were reused and how to eliminate them.
6. Specify the final lifecycle safety net for orphans lacking any DB row.

### Exercise E — HTTP Timeout Does Not Prove Failure

A client sends `uploadId=U` and receives `504` from a reverse proxy. The server had already completed S3 `PUT` and committed `READY` before the response dropped.

Tasks:

- Design authenticated **`GET status(U)`** with tenant scoping.
- Define behavior when retrying `U` with identical size/SHA.
- Define behavior when retrying `U` with different bytes.
- Describe backoff handling if the server is still `RECEIVING`.
- Design an integration test with `RANDOM_PORT` and a fault proxy dropping responses post-commit.
- Explain why `MockMvc` cannot prove real TCP disconnect handling.

### Exercise F — Incomplete Multipart Parts

A 200 MiB video splits into 20 parts; the client drops off the network after part 7.

Design:

1. Metadata needed for S3 `uploadId`, object key, part numbers/ETags, and owner.
2. When to retry `UploadPart` vs. call `AbortMultipartUpload`.
3. Why `DeleteObject` cannot substitute for `AbortMultipartUpload`.
4. Why a multipart object's `ETag` must not be treated as whole-file MD5.
5. Write a MinIO JUnit test: create, upload part, abort, verify no incomplete upload remains.
6. Identify the risk of `UploadPart` still in flight when `Abort` ACKs.
7. Design lifecycle rules to sweep incomplete multiparts if the backend stays down.

### Exercise G — Presigned URLs and Tenant Rights

A frontend wants to upload straight to object storage.

Propose a contract:

~~~text
POST /uploads/init → uploadId + presigned URL + expiresAt
PUT bytes to storage
POST /uploads/{uploadId}/complete
GET /uploads/{uploadId}/status
~~~

Answer:

- Which method, key, bucket, and headers are signed into the URL?
- Where does the tenant ID come from?
- Why must clients never pick `objectKey` freely?
- How does `complete` verify `HEAD`, size, checksum, and DB state?
- Once a URL expires, can an already-accepted `PUT` keep running?
- If the client never calls `complete`, what cleans up and after how long?
- How do you keep signed presigned URLs out of logs and analytics?

### Exercise H — Reconciliation on Versioned Buckets

A `READY` file had two object versions. After the user deletes it, the server calls **`DeleteObject` without `versionId`** and gets an ACK.

Tasks:

1. Distinguish delete markers from physical deletion of object versions.
2. Account for Object Lock, legal holds, and retention policies.
3. Propose metadata to store when binding a receipt to a specific `versionId`.
4. Describe provider-specific tests supplementing unversioned MinIO tests.
5. Identify when compliance/retention forbids physical erasure altogether.

### Exercise I — Upload Succeeds Yet Payload Is Malicious

A user uploads a file named `.jpg` whose contents are HTML.

Tasks:

- Define size limits, MIME allowlists, content sniffing, and virus scanning.
- Add **`STORED_UNSCANNED`/`SCANNING`/`QUARANTINED`** states prior to `READY`.
- Restrict downloads to `READY` files and authorized users.
- Verify **`Content-Disposition`**, **`nosniff`**, and separate download origins for untrusted content.
- Write a safe spoofed-file test proving client MIME headers are never trusted blindly.

### Exercise J — When Cleanup Breaks in CI

In CI, upload tests pass individually yet occasionally delete each other's objects or hit S3 connection refused under parallel runs.

Investigate:

1. Are two tests colliding on object keys or bucket prefixes?
2. Is any test running `ListObjects` and deleting the whole bucket?
3. Is Spring TestContext caching a stopped MinIO container's endpoint?
4. Is the cleanup scheduler accidentally enabled during tests?
5. Were fixtures committed before background workers started?
6. Do `finally` blocks run `DELETE`/`Abort` when tests fail mid-way?
7. Do JUnit reports leak secrets, presigned URLs, or file contents?

**Passing criteria:** Never "fix" by adding random `Thread.sleep` calls or disabling cleanup assertions.

## 26. Review Checklist for Partial Uploads, Network Failures, and Cleanup

### 26.1. Upload Protocols and Data

- [ ] Clearly separates **HTTP `multipart/form-data`**, **S3 multipart uploads**, resumable protocols, and single `PutObject`.
- [ ] Explicit states exist: `RECEIVING`/`READY`/`FAILED`/`CLEANING`/`ABORTED` or equivalent workflow.
- [ ] `READY` commits only after bytes, checksum, and validation pass the contract.
- [ ] DB metadata determines **whether a file is downloadable**, not mere object existence.
- [ ] Clear `uploadId`/idempotency key exists; retrying identical payloads after `READY` never re-PUTs.
- [ ] Retrying the same `uploadId` with differing size/hash is rejected without overwriting the existing object.
- [ ] Object keys are server-generated from safe identifiers, never raw filenames.
- [ ] Size and SHA-256 are verified on actual bytes, never trusting client `Content-Length`/MIME blindly.
- [ ] ETag is never assumed to be whole-file MD5 across storage, multipart, or SSE modes.
- [ ] Limits and backpressure apply across proxy, servlet, service, and storage for large uploads.
- [ ] Access control and scanning states exist when hazardous files must be checked.

### 26.2. Transactions, Timeouts, and Failure Windows

- [ ] Explicitly accounts for **PostgreSQL not sharing an ACID transaction with S3**.
- [ ] Session `INSERT` commits before slow network `PUT`s; DB locks/connections are not held open.
- [ ] `markReady` updates only rows matching state, tenant, and deadline.
- [ ] S3 `PUT` success + DB finalize error never returns `READY`.
- [ ] Storage/client timeouts are treated as **unknown outcomes** where appropriate rather than assuming objects are absent.
- [ ] Clients losing HTTP responses after `READY` can query status or retry with the same `uploadId`.
- [ ] Checksum mismatches after `PUT` mark cleanup-eligible states rather than abandoning objects.
- [ ] No infinite retries or unguarded overwrites on storage timeouts.
- [ ] Public errors never leak original filenames, JWTs, credentials, internal hosts, or SQL.

### 26.3. Cleanup, Leases, and Reconciliation

- [ ] Cleanup queries **never select `READY`**, even when `createdAt`/`expiresAt` is old.
- [ ] Claims use PostgreSQL conditional updates + `FOR UPDATE SKIP LOCKED` across multiple workers.
- [ ] Lease owner, deadline, and generation enforce clear semantics and finite timeouts.
- [ ] Workers `DELETE` objects outside the claim DB transaction and mark `ABORTED` only after storage ACK.
- [ ] Conditional `ABORTED` marking guards against stale cleanup owners.
- [ ] Cleaner crashes after `DELETE` before DB mark recover via idempotent `DELETE` retries.
- [ ] Cleaner crashes after claim are reclaimed once leases expire.
- [ ] Tests verify **cleanup claim before `READY`** blocks uploader finalization.
- [ ] Tests verify **`READY` objects** are never deleted by stale-upload cleaners.
- [ ] Expired leases are never assumed to mean old workers' S3 `PUT`/`DELETE` stopped.
- [ ] **Late `PUT`s after `DELETE`** (objects appearing on `ABORTED` rows) are handled.
- [ ] Periodic reconciliation or object inventories/lifecycles sweep orphans from late writes.
- [ ] `ABORTED` keys are never reused in this reconciliation model.
- [ ] Cleanup enforces retention, audits, backoff, and quotas—never wiping shared buckets.
- [ ] Versioned buckets account for delete markers, `versionId`, and Object Lock.
- [ ] Metrics track expired leases, orphan ages, failed deletions, and `READY`-but-missing objects.

### 26.4. Multipart and Presigned URLs

- [ ] S3 multipart persists storage `uploadId`, parts, and ETags scoped by tenant.
- [ ] `AbortIncompleteMultipartUpload`/lifecycle rules are configured for multipart parts.
- [ ] `AbortMultipartUpload` cleans up incomplete parts rather than relying on `DeleteObject`.
- [ ] `CompleteMultipartUpload` tests ordered byte assembly and full-file checksums.
- [ ] Policies cover in-flight `UploadPart` requests finishing after `Abort` ACKs.
- [ ] Direct presigned upload URLs enforce tight scope, method, key, TTL, and quotas.
- [ ] `complete` endpoints verify storage and DB state instead of trusting `uploaded=true` from clients.
- [ ] Signed URLs are never logged or leaked via queries/traces; expiry does not guarantee running `PUT`s stopped.
- [ ] Download status and presigned `GET` are issued only to authorized tenants on `READY` objects.

### 26.5. JUnit, Testcontainers, and CI

- [ ] Integration tests run **`MockMvc` → Spring service → real PostgreSQL and MinIO**.
- [ ] Successful uploads verify DB `READY`, S3 `HEAD`/`GET`, exact bytes, and SHA-256.
- [ ] Tests verify idempotent retries and conflicts for same `uploadId` with altered hash/size.
- [ ] Invalid checksum/multipart requests persist neither objects nor metadata.
- [ ] `401`/`403` tests assert both HTTP statuses and **zero side effects**.
- [ ] Checksum mismatch tests verify `FAILED`, cleanup to `ABORTED`, and object deletion.
- [ ] Fault injection after `PutObject` ACK before finalization exercises orphan candidates.
- [ ] Cleanup `DELETE` ACK without DB mark tests verify lease expiration and reclaim.
- [ ] Late `PUT` after `ABORTED` tests verify reconciler cleanup.
- [ ] Real MinIO S3 multipart abort/complete tests run; abort failures clean up parts in `finally`.
- [ ] Presigned URL/real socket tests run when in scope; `MockMvc` is never treated as a TCP disconnect test.
- [ ] Spring TestContext caching aligns with MinIO/PostgreSQL container lifetimes without hitting stopped endpoints.
- [ ] Fixtures use isolated UUIDs/prefixes; `@AfterEach` deletes only test-owned files and rows.
- [ ] JUnit rollbacks are never relied upon to undo S3 side effects.
- [ ] Async/fault tests use hooks, barriers, timeouts, and state-driven polling rather than `Thread.sleep`.
- [ ] CI provides a Testcontainers runtime, pinned images, dynamic ports, and proper Gradle/JUnit tasks.
- [ ] Tests never target production buckets/databases; secrets and presigned URLs are redacted from logs/reports.
- [ ] Reports state exact verified boundaries: DB state, MinIO behavior, HTTP auth, S3 multipart, fault injection, or provider-specific behavior.

**Remember:** Uploading is a **workflow spanning HTTP, databases, and object storage**, not an atomic file write. An error response or timeout **does not prove bytes were not persisted**, and a succeeded `PUT` **does not prove `READY` metadata committed**. Combine **idempotent `uploadId`s, byte-level checksums, conditional state transitions, lease/owner-fenced cleanup, and late-write reconciliation**, while keeping **single `PUT`, S3 multipart, and presigned uploads** clearly distinct. Use **JUnit, Spring TestContext, `MockMvc`, PostgreSQL, and MinIO Testcontainers** to verify both metadata and real objects, isolate fixtures, and state exact CI evidence boundaries.
