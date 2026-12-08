# Building a File Management Service with OSS and Expiring URLs on Alibaba Cloud

## 1. Capstone Problem Statement and Deliverables

In the **CLOUD_PROVIDERS_ALIBABA** module, learners study how to design and operate applications on Alibaba Cloud, from accounts, RAM, VPC, ECS, OSS, and RDS to containers, serverless, monitoring, security, and costs. This lesson in the **Capstone Projects** chapter combines that knowledge to build **a file management service using Object Storage Service (OSS) and expiring URLs**.

An e-commerce application needs to let customers and employees upload images, invoices, and contracts, view file lists, download files, and delete files they own. Files must remain private, without issuing long-lived AccessKeys to browsers, without routing every byte through the Spring Boot API, and with a data inspection workflow before publication.

**Functional requirements:**

1. Users authenticate and interact only with files belonging to their tenant/owner or granted ACL.
2. The frontend requests a short-lived **presigned PUT URL** from the Spring Boot backend.
3. The frontend uses HTTP PUT to send file bytes directly to **OSS staging**.
4. The backend verifies object existence, size, format, and content scan status.
5. Valid files are promoted to the **OSS final private** area, and metadata transitions to READY.
6. The frontend requests a short-lived **presigned GET URL** to download authorized files.
7. Support listing, processing status checks, logical deletion, and physical cleanup per retention rules.
8. Include logging, metrics, alerts, cost estimates, and tests for common failures and abuse cases.

**Scope:** uses Java/Spring Boot, a metadata database (RDS MySQL/PostgreSQL), OSS in a single region, and small files—for example, a maximum of **20 MiB enforced by the application**. Do not use real sensitive data in the lab. Large files requiring multipart/STS are covered as an extension.

### 1.1. Deliverables

| Item | Result |
| --- | --- |
| File API | Upload intent, complete, list, detail, download URL, delete |
| OSS | Private buckets, Signature V4, staging/final |
| Database | Metadata, owner, tenant, state machine, and lifecycle |
| Auth | Authentication and authorization check before every URL |
| Validator | HEAD size check, content validation, malware scan/quarantine |
| Operations | Audit, metrics, alerts, cleanup, runbook |
| Tests | Unit, integration, expiry, replay, cross-tenant, failure cases |
| Delivery | IaC, CI/CD, operations guide, cost estimate, and rubric |

## 2. Why Use Expiring URLs?

### 2.1. Two Upload Approaches

~~~text
Approach 1: Browser --file bytes--> Spring Boot --file bytes--> OSS
Approach 2: Browser --request PUT URL--> Spring Boot
            Browser <--short-lived URL-- Spring Boot
            Browser ------raw bytes------> OSS
            Browser --complete/verify--> Spring Boot --HEAD--> OSS
~~~

Approach 1 forces the JVM to handle streaming, memory, temporary storage, request body sizes, and bandwidth. Approach 2 lets the backend decide only **permissions, keys, and state**, while file bytes go directly to OSS. The same applies to downloads: the backend issues a GET URL so data does not have to pass through the app server.

### 2.2. A Presigned URL Is a Temporary Capability

A presigned URL contains a signature bound to an HTTP method, bucket, object key, expiration time, and signed request components. Anyone holding the URL can perform the corresponding operation before it expires without knowing the AccessKey Secret.

Key points:

- **PUT and GET are distinct**; signing a PUT does not implicitly allow GET.
- URLs are **not single-use by default**. A presigned PUT can be reused to overwrite the staging object within its validity window.
- A URL is a **bearer capability**: anyone possessing it can use it, so never log raw URLs into logs, analytics, or chat.
- Changing metadata from READY to DELETED does not immediately invalidate all previously issued GET URLs; short TTLs and object/key/credential revocation policies are required.
- When signing with **STS credentials**, effective validity cannot exceed the STS session lifetime, even if the URL's expiry field is longer.
- URL signature computation happens locally; when the actual PUT/GET request arrives, OSS checks the RAM permissions of the signing principal.

2026 OSS documentation describes **Signature V4**, with OSS SDK-signed URLs valid for up to **7 days**. In the lab, use **5 minutes for PUT** and **60 seconds for GET** as an illustrative policy. Short TTLs reduce leakage risk but do not replace authorization.

### 2.3. Choosing an Upload Authorization Method

| Method | What the Client Does | Best Suited For |
| --- | --- | --- |
| **Presigned PUT** | HTTP PUT with raw bytes | Simple, small files |
| **POST Policy/Form** | HTTP POST form per signed policy | Enforcing conditions like length directly at OSS |
| **STS temporary credentials** | Client OSS SDK signs requests | Multipart/resumable uploads, large files |
| Upload via backend | Multipart to Spring Boot | Full server-side content processing required |

**Presigned PUT does not use FormData.** For browser uploads, send the raw File/Blob in the PUT body. Presigned PUT does not guarantee blocking excess bytes at signing time; verify actual size after upload and isolate staging. If enforcing **content-length-range** before receiving bytes is mandatory, consider POST Policy.

## 3. Overall Architecture

### 3.1. Components and Flow

- **Frontend**: authenticated web/mobile client calling the File API and uploading/downloading directly with OSS.
- **Spring Boot File API**: checks user, tenant, ACL, and quota; issues presigned URLs; manages metadata.
- **RDS database**: stores file records, owner, object keys, status, timestamps, and audit references.
- **OSS staging**: private area accepting only pending files awaiting verification.
- **Validation worker**: verifies HEAD, file type, malware, and checksum if required; promotes to final.
- **OSS final**: private area holding vetted objects, serving authorized GET requests.
- **RAM/STS/KMS**: OSS permissions, short-lived identities, encryption.
- **CloudMonitor/SLS/ARMS** or equivalent tools: monitoring and incident troubleshooting.

~~~mermaid
flowchart TB
    U["Browser / Mobile"] -->|"Auth token"| API["Spring Boot File API"]
    API -->|"Metadata"| DB["RDS"]
    API -->|"Sign PUT / GET"| Sign["OSS V4 signer"]
    API -->|"PUT URL"| U
    U -->|"PUT raw bytes"| ST["Private staging OSS"]
    U -->|"POST complete"| API
    API -->|"Validation job"| W["Worker"]
    W -->|"HEAD + scan"| ST
    W -->|"Copy verified object"| F["Private final OSS"]
    W -->|"READY / QUARANTINED"| DB
    API -->|"GET URL for READY"| U
    U -->|"GET file bytes"| F
    API -.-> OBS["Metrics / logs / audit"]
    W -.-> OBS
~~~

### 3.2. Trust Boundaries

| Data | Trust Directly? | Rule |
| --- | --- | --- |
| Client-submitted filename | No | Store for display only after sanitization |
| Declared MIME, size | No | Reject early, but always verify actual values |
| Backend-generated object key | Yes within app scope | Never use client-chosen keys |
| Signed URL | Temporary secret | Never log/cache/share |
| OSS HEAD metadata | Yes for existence/size/headers | Does not prove clean content |
| ETag | Not a universal SHA-256 | Do not rely on ETag to verify all upload types |
| User tenant/owner from token | Per server auth result | Always enforce authz in DB queries |
| Malware scan result | Per configured scanner | READY only after policy passes |

OSS stores content, while the **metadata database is the source of truth** for access permissions and processing state. Never use object listing as an ACL. Browsers receive only **fileId and URL**, with no ability to pick arbitrary buckets or final object keys.

### 3.3. One Bucket or Two Buckets?

In the lab, two private buckets in the same region can be used:

~~~text
shop-staging-private/
    staging/<tenant-uuid>/<upload-session-uuid>

shop-final-private/
    objects/<tenant-uuid>/<file-uuid>/<revision-uuid>
~~~

Two buckets make IAM separation, cleanup, and encryption simpler; a single bucket with two prefixes can also suit a lab if policies are configured carefully. **Never put filenames, emails, phone numbers, or personal data into object keys**. The destination bucket's region must be compatible with the copy operation used.

## 4. Configuring OSS and RAM Before Writing Code

### 4.1. Bucket Configuration

1. Choose a region matching latency, data residency, supporting services, and cost needs.
2. Create buckets with **private ACL** and block public access as supported.
3. Enable HTTPS; configure server-side encryption or KMS per security requirements.
4. Configure CORS with the exact browser origin, HTTP methods, and headers actually needed.
5. Configure lifecycle rules for abandoned staging objects, incomplete multiparts, and deleted records per retention policy.
6. Assess the impact of versioning, noncurrent objects, delete markers, and costs.
7. Enable metrics/access logs/auditing per approved permissions and policies.
8. Never enable public-read to work around CORS or AccessDenied errors.

### 4.2. RAM Least Privilege

Separate roles clearly:

| Role | Minimum Scope |
| --- | --- |
| API upload signer | `oss:PutObject` on staging keys |
| Validation worker | Read/HEAD staging, copy/write final, clean up staging per workflow |
| API download signer | `oss:GetObject` on final keys only |
| Auditor | Read permissions for configs/logs, no delete permissions |
| Lifecycle operator | Delete per approved retention and scope |

**Illustrative policy structure** for an upload signer; verify exact ARN syntax and actions against OSS/RAM documentation before granting permissions:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["oss:PutObject"],
      "Resource": ["acs:oss:*:*:shop-staging-private/staging/*"]
    }
  ]
}
~~~

Never grant **`oss:*` across all buckets**. On ECS prefer instance RAM roles; on ACK use workload identity/OIDC RAM roles where supported. For sensitive files, the API and worker may need separate identities. Never hardcode root AccessKeys or place credentials in the frontend.

### 4.3. CORS for Browsers

| Field | Example |
| --- | --- |
| Origin | `https://app.example.com` |
| Allowed Methods | PUT, GET, HEAD only when genuinely needed |
| Allowed Headers | `Content-Type` and `x-oss-*` or `Content-MD5` if used |
| Expose Headers | `ETag`, `x-oss-request-id` |
| Max-age | 600 seconds |

Browsers typically send a preflight **OPTIONS** request for cross-origin PUTs. OSS must have a matching CORS rule. **CORS is not authentication**: scripts outside a browser can still use a signed URL while it remains valid.

### 4.4. Region and Endpoint

Backend services on ECS/ACK in the same region can use internal/private endpoints for OSS operations as designed. **Presigned URLs returned to browsers** must use an endpoint the browser can actually reach. Signing a URL with a VPC-only private endpoint and sending it to Internet users will cause requests to time out. Signature V4 must use the bucket's exact **region ID**; never guess hostnames by arbitrary string concatenation.

## 5. Metadata and State Machine Design

### 5.1. FileRecord

| Field | Purpose |
| --- | --- |
| `id` | Public UUID, not the OSS key |
| `tenant_id`, `owner_id` | Authorization boundary |
| `original_filename` | Sanitized display name |
| `declared_content_type` | Client-reported MIME |
| `detected_content_type` | MIME verified during scan |
| `expected_size_bytes` | Declared size and quota reservation |
| `actual_size_bytes` | Size from OSS HEAD |
| `staging_key`, `final_key` | Backend-generated and managed keys |
| `upload_session_id` | Identifies a single upload session |
| `intent_expires_at` | Expiration of the URL issued to client |
| `checksum_sha256` | Verified hash if required |
| `status` | `UPLOADING`, `PROCESSING`, `READY`, `QUARANTINED`, `FAILED`, `DELETED` |
| `version` | Optimistic locking/concurrency |
| `created_at`, `updated_at`, `deleted_at` | Audit/lifecycle |

### 5.2. Illustrative SQL Schema (PostgreSQL)

~~~sql
CREATE TABLE file_records (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    owner_id UUID NOT NULL,
    upload_session_id UUID NOT NULL UNIQUE,
    original_filename VARCHAR(255) NOT NULL,
    declared_content_type VARCHAR(128),
    detected_content_type VARCHAR(128),
    expected_size_bytes BIGINT NOT NULL,
    actual_size_bytes BIGINT,
    staging_key VARCHAR(800) NOT NULL UNIQUE,
    final_key VARCHAR(800) UNIQUE,
    checksum_sha256 CHAR(64),
    status VARCHAR(24) NOT NULL,
    intent_expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    deleted_at TIMESTAMPTZ,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT size_allowed CHECK (
      expected_size_bytes > 0 AND expected_size_bytes <= 20971520
    ),
    CONSTRAINT file_status_allowed CHECK (
      status IN ('UPLOADING', 'PROCESSING', 'READY',
                 'QUARANTINED', 'FAILED', 'DELETED')
    )
);
CREATE INDEX idx_file_owner
  ON file_records(tenant_id, owner_id, created_at DESC);
CREATE INDEX idx_file_cleanup
  ON file_records(status, intent_expires_at);
~~~

SQL requires migrations, data types, and constraints tailored to your actual database. For RDS MySQL, adapt `UUID` and `TIMESTAMPTZ` syntax accordingly. Every query must include a tenant/owner predicate or approved ACL check rather than relying solely on hard-to-guess UUIDs.

### 5.3. File Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> UPLOADING: create intent
    UPLOADING --> PROCESSING: complete + HEAD exists
    UPLOADING --> FAILED: expire / reject
    PROCESSING --> READY: scan and promote verified object
    PROCESSING --> QUARANTINED: unsafe content
    PROCESSING --> FAILED: unrecoverable error
    READY --> DELETED: soft delete
    FAILED --> [*]: retention cleanup
    QUARANTINED --> [*]: controlled cleanup
    DELETED --> [*]: retention cleanup
~~~

Never issue a GET URL for `UPLOADING`, `PROCESSING`, `QUARANTINED`, or `DELETED`. On transient worker errors, keep the state in `PROCESSING` with bounded retries and auditing; do not mark `FAILED` until the error is classified.

### 5.4. Race Conditions to Resolve

- Complete called twice: only one worker claims the job via version/CAS.
- Retried create-intent: use an idempotency key to avoid generating stray objects.
- PUT URL reused before expiry: affects only staging, cannot alter final.
- DELETE during PROCESSING: worker checks state before transitioning to READY.
- OSS copy succeeds but DB commit fails: reconciliation detects the orphan.
- UPLOADING never completed: clean up after expiry plus a grace period.
- GET issued concurrently with DELETE: recognize that an already-issued URL may remain valid until expiry.

**OSS and RDS do not share a single ACID transaction**, so a state machine, idempotency, outbox/jobs, cleanup, and recovery tests are required.

## 6. REST API Contract

### 6.1. Endpoints

| Method | Endpoint | Function |
| --- | --- | --- |
| POST | `/api/v1/files/upload-intents` | Check auth/quota, issue PUT URL |
| POST | `/api/v1/files/{id}/complete` | Verify object, start scan |
| GET | `/api/v1/files` | List metadata scoped by tenant/owner |
| GET | `/api/v1/files/{id}` | Status and metadata |
| POST | `/api/v1/files/{id}/download-url` | Issue GET URL after authz |
| DELETE | `/api/v1/files/{id}` | Soft-delete and schedule cleanup |
| GET | `/api/v1/files/{id}/status` | Poll during async validation |

### 6.2. Creating an Upload Intent

~~~http
POST /api/v1/files/upload-intents HTTP/1.1
Authorization: Bearer <user-token>
Content-Type: application/json
Idempotency-Key: <logical-upload-id>

{
  "filename": "invoice-2026.pdf",
  "contentType": "application/pdf",
  "sizeBytes": 1048576
}
~~~

The server authenticates the user, derives tenant/owner **from the authenticated principal**, checks size/type/quota, generates `fileId + sessionId + staging key`, saves `UPLOADING` status, and signs the URL.

~~~json
{
  "fileId": "f5c77e04-76de-4338-8e7f-59465b6c2e36",
  "status": "UPLOADING",
  "upload": {
    "method": "PUT",
    "url": "<PRESIGNED_PUT_URL>",
    "expiresAt": "2026-11-29T08:05:00Z",
    "headers": {}
  }
}
~~~

The URL must be treated as a temporary secret, and the response must include **Cache-Control: no-store**. If signed headers such as `Content-Type` or `Content-MD5` are included, the API must return them explicitly and the client must send those exact values unmodified.

### 6.3. Frontend Uploading Raw Bytes

~~~javascript
async function uploadRaw(file, uploadInfo) {
  const response = await fetch(uploadInfo.url, {
    method: "PUT",
    headers: uploadInfo.headers,
    body: file
  });
  if (!response.ok) {
    throw new Error("OSS upload failed: " + response.status);
  }
}
~~~

Do not use `FormData`. Browsers may attach default headers depending on the `File`/`Blob` type; CORS rules and signed headers must match. A successful PUT only places the file in staging; it does not mean the file is READY.

### 6.4. Complete and Status

~~~http
POST /api/v1/files/f5c77e04-76de-4338-8e7f-59465b6c2e36/complete
Authorization: Bearer <user-token>
Content-Type: application/json

{ "uploadSessionId": "<session-uuid>" }
~~~

The backend verifies permissions, session, status, and HEAD on the staging object. If valid, it returns **202 Accepted**:

~~~json
{
  "fileId": "f5c77e04-76de-4338-8e7f-59465b6c2e36",
  "status": "PROCESSING",
  "statusUrl": "/api/v1/files/f5c77e04-76de-4338-8e7f-59465b6c2e36/status"
}
~~~

The client polls `GET status` at a reasonable interval rather than hammering every few milliseconds. Repeated `complete` calls with the same session should return the current status idempotently without enqueuing duplicate worker jobs.

### 6.5. Issuing a GET URL

~~~http
POST /api/v1/files/f5c77e04-76de-4338-8e7f-59465b6c2e36/download-url
Authorization: Bearer <user-token>
~~~

~~~json
{
  "method": "GET",
  "url": "<PRESIGNED_GET_URL>",
  "expiresAt": "2026-11-29T08:01:00Z"
}
~~~

The backend issues URLs only for READY files with verified authorization. For files posing XSS risks, use **Content-Disposition: attachment** where appropriate; response header overrides must be **signed into the request** per SDK/OSS rules rather than appended to the query string after signing. Sanitize filenames to prevent header injection.

### 6.6. Error Responses

| Scenario | Suggested File API HTTP Code | Action |
| --- | --- | --- |
| Unauthenticated | 401 | Do not issue URL |
| Unauthorized | 403/404 per policy | Do not leak files of other tenants |
| Declared size exceeds policy | 413/422 | Reject before signing |
| Disallowed MIME/extension | 422 | Verify actual content after upload |
| Intent created | 201 | Return URL and expiry |
| Complete accepted | 202 | Return PROCESSING |
| State conflict | 409 | e.g., DELETED or wrong session |
| API rate limit | 429 | Retry per policy |
| Temporary OSS/DB error | 503/500 | Correlation ID, never expose signed URL |

These status codes reflect **this lesson's API design**, not fixed OSS codes for every operation.

## 7. Java OSS SDK: Signing PUT/GET URLs with Signature V4

### 7.1. Selecting the Right SDK Family

This lab uses **OSS SDK for Java V1** under namespace **`com.aliyun.oss`**, matching the official V4 presigned examples. It is distinct from **Alibaba Cloud OpenAPI Java SDK V2** (Tea/Darabonba) used for ECS/RDS. Do not mix the two APIs or assume identically named classes belong to the same SDK.

Per OSS documentation, Java SDK V1 version **3.15.0 or higher** supports Signature V4; use a version tested against your project's JDK and dependencies. Replace the placeholder in the Maven snippet below with a real version—never use `LATEST` in production:

~~~xml
<dependency>
  <groupId>com.aliyun.oss</groupId>
  <artifactId>aliyun-sdk-oss</artifactId>
  <version>PIN_A_TESTED_VERSION_HERE</version>
</dependency>
~~~

### 7.2. Initializing the Client with V4 and Region

~~~java
import com.aliyun.oss.ClientBuilderConfiguration;
import com.aliyun.oss.OSS;
import com.aliyun.oss.OSSClientBuilder;
import com.aliyun.oss.common.auth.CredentialsProviderFactory;
import com.aliyun.oss.common.comm.SignVersion;

public final class OssClientFactory {
    private OssClientFactory() {}

    public static OSS createForLab(
            String endpoint, String region) {
        ClientBuilderConfiguration options =
                new ClientBuilderConfiguration();
        options.setSignatureVersion(SignVersion.V4);

        return OSSClientBuilder.create()
                .endpoint(endpoint)
                .region(region)
                .clientConfiguration(options)
                .credentialsProvider(
                    CredentialsProviderFactory
                        .newEnvironmentVariableCredentialsProvider())
                .build();
    }
}
~~~

This snippet demonstrates `EnvironmentVariableCredentialsProvider` for a protected lab. In production, use a provider backed by ECS/ACK RAM roles/STS with proper **credential refresh**; never embed AccessKeys in source code, Docker images, or the frontend. Manage the OSS client as a singleton with a clear lifecycle and call **`shutdown()`** on application exit to release HTTP resources.

Illustrative endpoint/region example:

~~~text
endpoint = https://oss-cn-hangzhou.aliyuncs.com
region   = cn-hangzhou
bucket   = <your-private-bucket>
~~~

For Signature V4, the region must match the actual bucket. If you sign a URL using a VPC-internal endpoint while the client is an Internet browser, the browser will not be able to connect; use the hostname reachable along the network path where the signed URL will be **used**.

### 7.3. URL Signing Service

~~~java
import com.aliyun.oss.HttpMethod;
import com.aliyun.oss.OSS;
import com.aliyun.oss.model.GeneratePresignedUrlRequest;
import com.aliyun.oss.model.ObjectMetadata;
import java.net.URL;
import java.time.Duration;
import java.time.Instant;
import java.util.Date;
import java.util.Objects;

public final class OssUrlService {
    private final OSS oss;
    private final String stagingBucket;
    private final String finalBucket;

    public OssUrlService(
            OSS oss, String stagingBucket, String finalBucket) {
        this.oss = Objects.requireNonNull(oss);
        this.stagingBucket = Objects.requireNonNull(stagingBucket);
        this.finalBucket = Objects.requireNonNull(finalBucket);
    }

    public URL presignPut(String serverOwnedStagingKey) {
        GeneratePresignedUrlRequest request =
                new GeneratePresignedUrlRequest(
                    stagingBucket, serverOwnedStagingKey, HttpMethod.PUT);
        request.setExpiration(Date.from(
                Instant.now().plus(Duration.ofMinutes(5))));
        return oss.generatePresignedUrl(request);
    }

    public URL presignGet(String serverOwnedFinalKey) {
        GeneratePresignedUrlRequest request =
                new GeneratePresignedUrlRequest(
                    finalBucket, serverOwnedFinalKey, HttpMethod.GET);
        request.setExpiration(Date.from(
                Instant.now().plus(Duration.ofSeconds(60))));
        return oss.generatePresignedUrl(request);
    }

    public ObjectMetadata headStaging(String key) {
        return oss.getObjectMetadata(stagingBucket, key);
    }
}
~~~

**Important:** keys must come from backend-generated metadata after authorization checks, never from client requests. This code shows only the signing core; a complete system needs exception handling, retry policies, redacted logs, and proper RAM permissions. Signing a URL does not require the object to exist yet and does not verify that the signer actually holds permissions; OSS checks permissions when the URL is used.

### 7.4. Generating New Object Keys

~~~java
import java.util.UUID;

public final class FileKeys {
    private FileKeys() {}

    public static String staging(UUID tenantId, UUID sessionId) {
        return "staging/" + tenantId + "/" + sessionId;
    }

    public static String finalKey(UUID tenantId, UUID fileId) {
        return "objects/" + tenantId + "/" + fileId
                + "/" + UUID.randomUUID();
    }
}
~~~

UUIDs do not replace authentication/authorization; they only reduce guessing and collision risks. Object keys must not contain original document filenames or personal information.

### 7.5. When Headers Need to Be Signed

If you need to bind `Content-Type`, `Content-MD5`, or `x-oss-meta` headers using SDK-supported mechanisms:

1. Add those headers to the request being signed.
2. Return the exact key/value pairs in the upload-intent response.
3. Have the browser send those **exact** headers, the PUT method, and the unmodified URL.
4. Ensure OSS CORS allows those headers.
5. Keep verifying actual file content and checksums from a trusted source on the backend.

The simple sample code above does not sign extra headers. **Never append arbitrary query parameters or alter the hostname** on a signed URL, as doing so can trigger `SignatureDoesNotMatch`. A signed `Content-Type` proves only that the header matches the signature, not that the actual MIME content is safe.

## 8. Object Verification and Safe Promotion

### 8.1. HEAD After Upload

Receiving `POST complete` does not mean the object actually reached OSS. You must check:

~~~java
import com.aliyun.oss.model.ObjectMetadata;

public void validateSize(
        OssUrlService ossUrls, String serverOwnedKey,
        long expectedSizeBytes) {
    ObjectMetadata metadata = ossUrls.headStaging(serverOwnedKey);
    long actual = metadata.getContentLength();
    long max = 20L * 1024 * 1024;
    if (actual <= 0 || actual > max
            || actual != expectedSizeBytes) {
        throw new IllegalStateException(
                "Uploaded object size violates policy");
    }
}
~~~

HEAD proves the object exists and exposes metadata at check time; **it does not prove the bytes are clean**. Client-supplied filenames and MIME types can be forged. Perform content sniffing/magic-byte checks, allowlist validation, and malware scanning inside an isolated worker with CPU, memory, and timeout caps. Never treat **ETag** as a general SHA-256 content hash across multipart or encrypted uploads; if an integrity hash is required, compute/verify it from trusted content.

### 8.2. Why Staging and Final Must Be Separate

A presigned PUT URL can be reused before expiration; if the backend scans staging and then serves GETs from the same staging key, an attacker can overwrite the content after scanning using the old URL.

A better flow:

1. PUT URLs target only the **staging key**.
2. On `complete`, the backend transitions the record to `PROCESSING` using optimistic locking.
3. The worker retrieves a **stable object version**, checks size, format, and malware.
4. Copy the exact vetted bytes/version to a **new final key**; clients have no PUT access to final.
5. HEAD final, verify metadata/hash as required, then commit `READY`.
6. Only `READY` files can receive GET URLs pointing to final keys.
7. Clean up staging after a grace period/retention window.

**Critical race condition:** staging can still be overwritten between scan and copy. Use **version IDs, conditional copy/read, or upload session locks** per the actual OSS API/SDK to guarantee copying the exact scanned data. A simple lab approach might wait for the PUT URL to expire before promotion, yet still verify bytes/versions; waiting for expiration alone does not replace application security or handling in-flight transfers.

### 8.3. Worker Pseudocode

~~~text
claim(fileId, expected=PROCESSING, versionCheck=true)
validateOwnerAndSessionMetadata()
source = HEAD(stagingBucket, stagingKey)
assertSizePolicy(source)
sourceVersion = identifyStableVersionIfSupported()

scanExactVersion(sourceVersion)
if scanRejected:
    setStatus(QUARANTINED)
    neverIssueGetUrl()
    return

finalKey = newUniqueFinalKey()
copyVerifiedObjectToFinal(sourceVersion, finalKey)
HEAD(finalBucket, finalKey)
verifyFinalMetadataAndContentIntegrity()

transaction:
    ensureStillPROCESSING()
    save(finalKey, actualSize, detectedMime)
    changeStatus(READY)

scheduleStagingCleanup()
~~~

Standard **CopyObject** has object size limits and works within the same region; large files or cross-region transfers require appropriate multipart/copy/replication APIs. OSS and RDS do not share an ACID transaction; if copy succeeds but DB commit fails, reconciliation is required.

### 8.4. Partial Failure Table

| Failure | Risk | Mitigation |
| --- | --- | --- |
| PUT succeeds, client skips `complete` | Orphaned staging object | Lifecycle cleanup |
| `complete` called twice | Duplicate worker execution | CAS and idempotency |
| Worker crashes after scan | Stuck in `PROCESSING` | Resume/retry against same version |
| Final copy succeeds, DB update fails | Orphaned final object | Reconciliation, never blind-delete |
| `READY` but final object missing | 404 on download | Alert, block GET, recover |
| `DELETE` concurrent with processing | Worker promotes file back to `READY` | State/version check |
| PUT URL reused | Staging altered | Block changes to final; check version |

## 9. Spring Boot Service Layer and Authorization

### 9.1. Separation of Responsibilities

~~~text
controller/    FileController
service/       FileService, OssUrlService
worker/        FileValidationWorker
repository/    FileRecordRepository
domain/        FileRecord, FileStatus, UploadSession
security/      CurrentUser, TenantAuthorizer
jobs/          StagingCleanup, MetadataReconciler
config/        OssConfiguration
~~~

Controllers parse DTOs/auth and call services; they never sign URLs from client-supplied object keys. DTOs, domain models, and persistence must be implemented by the learner per contract:

~~~java
public interface FileService {
    UploadIntentResponse createUploadIntent(
            AuthenticatedUser user,
            UploadIntentRequest request,
            String idempotencyKey);

    FileStatusResponse completeUpload(
            AuthenticatedUser user,
            java.util.UUID fileId,
            java.util.UUID sessionId);

    DownloadUrlResponse issueDownloadUrl(
            AuthenticatedUser user,
            java.util.UUID fileId);

    void deleteFile(
            AuthenticatedUser user, java.util.UUID fileId);
}
~~~

The DTO types in this interface are an **illustrative contract**, not an existing library; you must create the classes and implementations. Separate DTOs, domain objects, repositories, application services, and the OSS integration adapter.

### 9.2. Creating an Upload Intent

1. Extract authenticated `tenantId` and `ownerId` **from a server-verified token/session**.
2. Validate file type, size, pending upload count, per-user/tenant byte quotas, and rate limits.
3. Generate new `fileId`, `sessionId`, and staging key; never allow clients to pick buckets or keys.
4. Save `UPLOADING`, `expiresAt`, and reserved bytes inside a database transaction.
5. Sign the PUT URL and return `expiresAt`, `signedHeaders`, and `no-store` response headers.
6. If signing fails or the client abandons the upload, rely on idempotent retries and post-expiry cleanup.

### 9.3. Complete, Download, Delete

**Complete:** query by `fileId + tenant/owner`, validate session, state, and HEAD staging size, transition to `PROCESSING` via CAS, and enqueue validation. Return HTTP 202 for async processing; repeated `complete` calls simply return the current state.

**Download:** query by `tenant/owner/ACL`, allow only `READY`, and sign a GET URL for the final key valid for up to 60 seconds per lesson policy. Return `no-store`, audit `DOWNLOAD_URL_ISSUED`, and never grant access to unscanned or `DELETED` files.

**Delete:** soft-delete in the DB and schedule object deletion per retention. Already-issued signed GET URLs may continue working until expiration; if immediate revocation is required, consider changing objects/keys/policies/credentials based on risk. Deleting a DB row does not erase noncurrent OSS versions or backups.

### 9.4. Preventing IDOR

~~~sql
SELECT id, final_key, status
FROM file_records
WHERE id = :file_id
  AND tenant_id = :current_tenant
  AND owner_id = :current_owner
  AND status = 'READY'
  AND deleted_at IS NULL;
~~~

If files are shared within a tenant, design audited ACLs and business rules. **Hard-to-guess UUIDs do not replace authorization checks.** Never look up records by `fileId` alone.

## 10. Content Security and Signed URLs

### 10.1. Threats

- Forged MIME types, malicious HTML/JS or PDF/ZIP payloads, zip bombs.
- Filenames containing CRLF, control characters, or path traversal sequences.
- Staging content overwritten after scanning via a still-valid PUT URL.
- Tenant B guessing/swapping `fileId` to access Tenant A's files.
- Signed URLs leaking into access logs, monitoring, `Referer` headers, or tickets.
- Flooding upload intents to inflate bills or fill staging storage.
- Clients declaring smaller sizes or false hashes.

### 10.2. Controls

- Private buckets, HTTPS, encryption, and RAM least privilege.
- Server-generated UUID object keys containing no PII or filenames.
- Authz on every request; issue GET only for `READY`.
- Actual size and format verification, malware scanning in an isolated worker.
- Separate staging/final areas; copy only scanned versions.
- Short TTLs, signed URL redaction, `Cache-Control: no-store`.
- For untrusted content, consider **Content-Disposition: attachment** and an isolated download domain.
- Rate limits, quotas, cleanup/retention, auditing, and cost monitoring.

### 10.3. When an Issued URL Leaks

A signed URL is a bearer capability with no default per-signature revocation API. If a leak is detected:

1. Determine the HTTP method, scope, and expiration.
2. Inspect OSS access logs/audits and impact.
3. Revoke access via object/key/policy/credential changes as appropriate, accounting for other active URLs.
4. Consider rotating the final object key to invalidate the old path while respecting retention rules.
5. Fix the leak source in logs, referrers, dashboards, and tickets.

Never print full signed query strings in production exceptions or HTTP debug traces.

## 11. Troubleshooting CORS and Signatures

| Symptom | Cause | Resolution |
| --- | --- | --- |
| CORS preflight blocked | Origin/method/headers mismatch | Fix bucket CORS; do not make bucket public |
| `SignatureDoesNotMatch` | HTTP method, headers, host, or URL query altered | Compare signed request vs actual request |
| `AccessDenied` | RAM principal lacks `oss:PutObject`/`GetObject` | Check IAM and bucket policies |
| URL expired | V4 or STS expiration elapsed | Check `expiresAt`/UTC/session lifetime |
| `NoSuchKey` | PUT incomplete, wrong key, or cleaned up | HEAD staging/final |
| Browser sent FormData | Incompatible with raw presigned PUT | Set `body = File/Blob` |
| Browser cannot reach VPC endpoint | Endpoint reachable only from private network | Use an endpoint reachable by the client |
| HEAD size mismatch | Client lied or staging was overwritten | Reject and re-scan the exact version |
| GET 404 despite `READY` metadata | Final object missing | Incident + reconciliation |
| Complete returns 409 | Wrong upload session or state | Check idempotency/version |

**CORS is not an access permission:** it lets JavaScript on an allowed origin read responses, not grant `oss:GetObject`/`PutObject`. Never "fix" CORS by setting `public-read`. If the HTTP method or signed headers do not match, extending URL expiry will not help either.

### 11.1. Response Filenames and Previews

If you want browsers to download a file rather than previewing script-capable content inline, set **Content-Disposition: attachment** using OSS response overrides and sign those overrides properly. Never manually append query parameters after signing. Sanitize filenames so they contain no CRLF or header-injection characters.

## 12. Large Files, Multipart, and STS

### 12.1. The 20 MiB Lab Limit

This limit simplifies content scanning and testing. It is **not an OSS limit**: OSS documentation notes that a single `PutObject` supports up to roughly **5 GiB**, while multipart/resumable uploads handle larger objects within product limits.

### 12.2. When Multipart Is Required

1. `InitiateMultipartUpload` to obtain an `uploadId`.
2. Use scoped STS credentials (action/prefix/expiry) or presigned part URLs per supported APIs.
3. Upload parts in parallel with bounded retries, concurrency, and bandwidth.
4. Record part numbers/ETags, complete the upload, HEAD the final object, and verify its hash.
5. Abort incomplete multipart uploads and clean up after timeout.
6. Transition to `READY` only after the same content validation/scanning/promotion workflow.

A multipart ETag is not a universal SHA-256 checksum. Do not issue a single simple PUT URL and assume browsers get resumable upload behavior. If you must enforce size **before upload**, consider POST Policy with `content-length-range`, and still verify the uploaded content afterward.

## 13. Observability, Alerts, and Operations

### 13.1. Recommended Metrics

| Internal Metric | Role |
| --- | --- |
| `file_upload_intents_total` | Number of PUT URLs issued |
| `file_upload_completed_total` | Number of valid completions |
| `file_validation_failed_total` | Number of validation/scan failures |
| `file_ready_total` | Number of files reaching READY |
| `file_processing_duration_seconds` | Time from complete to READY |
| `file_signed_urls_issued_total` | Number of GET/PUT capabilities issued |
| `file_staging_age_seconds` | Age of staging objects/sessions awaiting cleanup |
| `oss_head_errors_total` | Metadata check errors |
| `oss_signature_errors_total` | Signature/endpoint/header errors |
| `stored_bytes_by_tenant` | Storage consumed per tenant |
| `orphan_objects_total` | Objects lacking a valid DB record |

These names are **application-defined internal metrics**, not built-in OSS/CloudMonitor metrics. In Prometheus, avoid putting signed URLs, object keys, `fileId`, or `requestId` into labels to prevent high cardinality and data leaks.

### 13.2. Audit Logs

Example redacted log entry:

~~~json
{
  "event": "DOWNLOAD_URL_ISSUED",
  "fileId": "<redacted-file-id>",
  "tenantRef": "<redacted>",
  "actorRef": "<internal-reference>",
  "timestampUtc": "2026-11-29T08:00:00Z",
  "result": "allowed",
  "requestId": "<correlation-id>"
}
~~~

Never log URLs with query signatures, AccessKeys, security tokens, sensitive filenames, or file contents. **OSS access logging, ActionTrail, application audits, SLS, and ARMS** serve different purposes and scopes; configure them according to your environment's permissions, retention, and policies.

### 13.3. Actionable Alerts

| Signal | Severity per SLO | Investigation |
| --- | --- | --- |
| `PROCESSING` backlog growing | Warning/critical | Worker, scanner, queue |
| Expired staging not cleaned | Warning | Cleanup job/lifecycle |
| Spike in `SignatureDoesNotMatch` | Warning | Signed headers, host, region |
| Widespread `AccessDenied` | Critical | RAM role/STS refresh |
| Sharp rise in OSS egress/request costs | FinOps alert | Download volume, unusual access |
| `READY` with missing final object | Data incident | Temporarily block GET, reconcile |
| Unusual rise in `QUARANTINED` | Security alert | Upload source, scanner |
| Rising DB pending sessions | Capacity warning | API/DB bottleneck, rate limits |

Thresholds must reflect your SLO, load, retention, and budget rather than arbitrary static defaults. Use CloudMonitor/SLS/ARMS/OSS metrics where integrated, checking availability by region and tier.

### 13.4. Cleanup and Reconciliation

A scheduled job:

1. Find `UPLOADING` records past expiry plus a reasonable grace period.
2. HEAD staging to distinguish never-uploaded, uploaded without calling `complete`, or missing key.
3. Clean up idle staging objects without deleting objects currently being scanned or copied.
4. Find stale `PROCESSING` jobs and retry from checkpoint with locking and attempt limits.
5. Detect `READY` records missing their final object; alert and block new URL issuance.
6. Detect orphaned final objects; retain an audit record before deleting after review.
7. Process `DELETED`/`QUARANTINED` per retention, legal hold, and object versioning rules.
8. Reconcile byte counts and tenant quotas in the DB against OSS usage/billing.

Never bulk-delete based solely on a single bucket listing. Races, noncurrent versions, replicas, backups, and legal requirements may apply.

## 14. Costs and Performance Limits

### 14.1. Cost Drivers

- **Storage** for staging, final, versions, and replicas.
- **PUT/GET/HEAD requests**, copy/scan operations, and multipart operations.
- **Public egress/download bytes** or cross-region traffic.
- **RDS metadata database**, connections, backups.
- **ECS/ACK/Function Compute** for API and validation workers.
- **KMS/logging/monitoring** for enabled features.
- **Incomplete multiparts** or uncleaned temporary objects.

Presigned URLs offload bandwidth and compute from Spring Boot, but they do not make OSS bandwidth or requests free. A widely shared GET URL can drive many downloads while still valid.

### 14.2. Illustrative Sizing

Assume:

~~~text
Active users                 = 2,000
Uploads/user/month           = 3
Average file size            = 4 MiB
Downloads/new file/month     = 5
Retention                    = 6 months
~~~

Rough calculation:

~~~text
New files/month       = 2,000 * 3 = 6,000
New bytes/month       = 6,000 * 4 MiB = 24,000 MiB
                      ≈ 23.44 GiB
Steady-state storage  ≈ 6 * 23.44 = 140.64 GiB
Downloads/month       = 6,000 * 5 = 30,000
Download bytes/month  ≈ 30,000 * 4 MiB = 117.19 GiB
~~~

These are **hypothetical usage figures, not OSS pricing**. Check actual rate cards by region, storage class, PUT/GET requests, outbound traffic, encryption, and billing cycle. The model assumes only new files are downloaded 5 times a month; if older files are downloaded repeatedly, traffic can be much higher.

### 14.3. Optimizing Without Sacrificing Safety

1. Configure lifecycle rules to remove incomplete staging objects after an appropriate retention period.
2. Enforce size limits, rate limits, and user quotas to prevent abuse.
3. Reduce redundant HEAD/list calls while preserving safety checks during `complete`.
4. Use worker batching and concurrency limits to stay within QPS budgets.
5. Evaluate storage classes and lifecycle transitions based on access frequency and RTO.
6. Use CDN for **authorized public content**; private files need separate signed access rather than arbitrary public caching.
7. Track cost per uploaded GiB, cost per ready file, abandoned upload rate, and egress.

## 15. Functional, Failure, and Security Testing

### 15.1. Unit Tests

| Test | Expected Result |
| --- | --- |
| Valid user creates intent | `UPLOADING`, short-lived PUT URL |
| Declared size 0 / over limit | Reject without signing |
| Filename with control chars | Sanitize/reject |
| Cross-tenant user requests download | Do not issue URL |
| `complete` called twice for same session | No duplicate promotion |
| Download while `PROCESSING` | Reject |
| Download when `READY` and ACL matches | Issue GET URL |
| `DELETE` then download | Do not issue new URL |
| Worker fails then retries | State recovers cleanly |
| Wrong `uploadSessionId` | 409/403 per contract |

### 15.2. Integration Tests Against OSS Staging

In an approved test account using non-production data:

1. Create intent, upload raw bytes via presigned PUT.
2. HEAD staging, call `complete`, wait for `READY`.
3. Download via GET URL and verify hash against test data.
4. Test an expired PUT URL and a wrong GET method against a PUT signature.
5. Alter hostname, query, or signed headers and verify rejection.
6. Disable CORS in test to observe preflight failure, then re-enable for the right origin.
7. Request a Tenant A download using Tenant B's token; verify backend rejection.
8. Upload a mismatched-MIME file and safe security test fixtures; verify `QUARANTINED`.
9. Crash worker after OSS copy but before DB commit; verify reconciliation.
10. Reuse the staging PUT URL before expiry; verify the final object remains unchanged.

Never upload real malware or intentionally generate heavy traffic to stress OSS. For scanner tests, use safe fixtures approved by your organization's security policy.

### 15.3. Performance

- Simulate concurrent users within lab quotas and budgets.
- Measure p95 URL-issuance API latency, p95 `PROCESSING → READY` duration, and 4xx/5xx rates.
- Verify file bytes flow browser → OSS directly without JVM memory spikes.
- Monitor worker backlog, DB pool usage, and OSS HEAD/Copy latency.
- Simulate throttling with mocks rather than spamming real OSS APIs.
- Verify cleanup and storage growth under test workloads.

### 15.4. Mandatory Security Review

- No URL-issuing API is accessible unauthenticated.
- `tenantId`/`ownerId` cannot be spoofed via request bodies.
- Buckets have no public-read or public-write access.
- Clients cannot alter object keys or buckets through signed URLs.
- Signed GETs are never issued for non-`READY` files.
- Old staging PUTs cannot modify `READY` final objects.
- URLs are never logged; TTLs expire as configured.
- Spoofed file formats are caught and quarantined.
- Signer RAM role has no excessive permissions outside scope.
- Deleted data is handled consistently with retention, versioning, and backups.

## 16. IaC, CI/CD, and Environment Deployment

### 16.1. Reference Pipeline

~~~mermaid
flowchart LR
    G["Git push"] --> T["Unit/security tests"]
    T --> B["Build API/worker image"]
    B --> P["IaC plan: OSS/RAM/RDS"]
    P --> A["Review + approval"]
    A --> D["Deploy ECS/ACK"]
    D --> E["Integration smoke test"]
    E --> M["Monitoring + cost alerts"]
~~~

The Alibaba Cloud Terraform provider can manage resources such as buckets, CORS, lifecycle rules, RAM roles, and VPCs where supported; exact syntax depends on provider/version. Always inspect the **plan** and perform a security review before `apply`. Never push an unverified IAM policy straight to a production account.

### 16.2. Environments and Data Boundaries

| Environment | Bucket / Database | Permissions |
| --- | --- | --- |
| local | OSS mock or lab bucket | Test credentials, no real data |
| staging | Dedicated bucket/RDS | Dedicated RAM role for testing |
| production | Private prod bucket/RDS | Least-privilege RAM role, approvals |

Never share production AccessKeys with CI, or mix staging and production buckets unintentionally. Isolate encryption keys and policies when handling sensitive data.

### 16.3. Safe Release

1. Apply backward-compatible DB migrations.
2. Deploy API and worker using verified image digests/artifacts.
3. Verify OSS endpoint/region, RAM role, CORS, and private bucket posture.
4. Run smoke tests with synthetic files; confirm no production credentials in the frontend.
5. Verify metrics/alerts and cleanup jobs.
6. Ramp traffic gradually while monitoring SLOs and costs.
7. Maintain application rollback while preserving metadata/object states; never delete a bucket to roll back.

## 17. Milestone-Based Practice Roadmap

### Milestone 1 — Infrastructure and Data

Create private staging/final buckets, metadata schema, RAM roles, Java OSS V4 client, and Spring Boot health checks. Provide diagrams and evidence of private settings; do not deploy unverified assets to production.

### Milestone 2 — Direct Upload

Implement `POST upload-intents` with authz/quotas, random object key generation, 5-minute PUT URL signing, proper CORS, and raw `File` byte uploads from the frontend. Prove URL expiration and verify PUT cannot target other keys.

### Milestone 3 — Validation and Promotion

Implement `POST complete`, HEAD size check, worker scanning, staging → final copy, `READY` update, and retries/cleanup. Prove an old PUT URL cannot alter an approved final object.

### Milestone 4 — Download, List, Delete

Implement paginated listing, metadata/status endpoints, authorized 60-second GET URLs, soft delete/retention, and auditing. Test two tenants, and verify deleted or non-`READY` files cannot obtain GET URLs.

### Milestone 5 — Operations and Handover

Set up redacted logs, metrics, cleanup, alerts, runbooks for CORS/403/URL expired/worker backlog, and cost estimates. Run unit/integration/security tests and summarize findings in the capstone report.

## 18. Project Grading Rubric

| Area | Points | Criteria |
| --- | ---: | --- |
| Architecture and metadata | 15 | State machine, staging/final, owner/tenant |
| Presigned PUT + CORS | 15 | V4, short TTL, raw PUT, no key exposure |
| Validate + promotion | 15 | HEAD, scan, `READY` only for valid data |
| Authentication/authorization | 15 | Cross-tenant isolation, RAM least privilege |
| GET and DELETE | 10 | Expiring GET, `READY` only, clear retention |
| Idempotency and recovery | 10 | Safe repeated complete, staging PUT cannot alter final |
| Testing | 10 | Unit, integration, negative/security |
| Operations and cost | 10 | Metrics, audit, cleanup, budget |
| **Total** | **100** | Backed by hands-on evidence |

**Non-negotiable requirements regardless of total score:** buckets must be private, no credentials leaked, no cross-tenant file access, no GET URLs for unvetted files, and old PUT URLs must not alter `READY` final objects.

## 19. Common Pitfalls

1. **Enabling `public-read` to fix CORS.** CORS does not replace IAM.
2. **Letting clients pick object keys.** Risks overwrites or exposing other files.
3. **Treating presigned PUT as a one-time token.** It can be reused within its TTL.
4. **Using real filenames as object keys.** Leaks PII and causes collisions.
5. **Trusting a 200 upload response alone.** Backend must HEAD and validate.
6. **Trusting declared `Content-Type`.** Malware can spoof MIME headers.
7. **Setting `READY` before scanning.** Users could download unvetted content.
8. **Serving directly from scanned staging.** Old PUT URLs could overwrite it.
9. **Ignoring scan/copy races.** Different bytes from the scanned version could be promoted.
10. **Treating ETag as a general SHA-256.** Not valid for all upload modes.
11. **Sending `FormData` with presigned PUT.** Breaks the HTTP contract.
12. **Modifying signed headers/hostname.** Triggers `SignatureDoesNotMatch`.
13. **Returning private VPC URLs to Internet browsers.** Clients cannot connect.
14. **Printing URLs into logs.** Leaks an active bearer capability.
15. **Skipping tenant/owner filters.** Leads to IDOR vulnerabilities.
16. **Skipping staging/multipart cleanup.** Drives up storage costs.
17. **Unmonitored download egress.** Bills can exceed budgets.
18. **Using root AccessKeys on the frontend.** Violates least privilege.
19. **Deleting metadata and assuming data is gone.** OSS versions/backups may remain.
20. **Failing to test worker crash / DB failure.** Leaves `PROCESSING` stuck and objects orphaned.

## 20. Pre-Production Checklist

- [ ] Allowed file types, sizes, retention, and sensitive data rules defined.
- [ ] Buckets private, public access blocked, HTTPS/encryption properly enabled.
- [ ] Staging/final separated, keys backend-generated without PII.
- [ ] Least-privilege RAM roles and short-lived credentials with refresh.
- [ ] Presigned URLs use V4 with short TTLs; URLs never logged.
- [ ] Browsers use raw PUT, not FormData; signed headers match.
- [ ] CORS restricted by origin/method/header; no public buckets.
- [ ] Tenant/owner authz enforced on all endpoints; clients cannot choose bucket/key.
- [ ] Metadata state machine has optimistic locking/idempotency/cleanup.
- [ ] `complete` verifies HEAD/size; client MIME/hash is untrusted.
- [ ] Content validation, malware scan, and quarantine implemented per policy.
- [ ] Final object verified as the scanned version and immune to old PUT overwrites.
- [ ] GET allowed only for `READY`, with expiry and `Cache-Control: no-store`.
- [ ] Delete respects retention, versioning, backups, and legal holds.
- [ ] Rate limits and quotas enforced on `upload-intents`/`download-url`.
- [ ] Metrics/audits redact signed URLs, secrets, and sensitive data.
- [ ] Alerts configured for worker backlog, IAM/CORS errors, orphan objects, and cost.
- [ ] Tests cover expiry, replay, cross-tenant access, worker crashes, and cleanup.
- [ ] IaC/CI/CD reviewed; staging isolated from production.
- [ ] Metadata backup/restore and object recovery strategy aligned with RPO/RTO.
- [ ] Storage, requests, egress, budget, and lifecycle costs estimated.

**Conclusion:** Building a file management service with OSS and expiring URLs lets learners practice integrating **Spring Boot, RAM, OSS, RDS, security, operations, and cost control** on Alibaba Cloud. Success goes beyond generating a PUT/GET URL: the system must **verify ownership, scope URL capabilities, inspect actual data, prevent PUT replays from altering vetted objects, and manage storage lifecycles**. The pattern of **private OSS + authenticated API + short-lived presigned URLs + metadata state machine + staging/validation/final promotion** forms a solid foundation for scaling to multipart uploads, STS, and multi-tenant production.

## 21. References

- [Alibaba Cloud OSS — Use a presigned URL to upload objects](https://www.alibabacloud.com/help/en/oss/user-guide/upload-files-using-presigned-urls) — PUT URLs, permissions, expiry, FormData.
- [Alibaba Cloud OSS — Java SDK V1: Presigned PUT](https://www.alibabacloud.com/help/en/oss/developer-reference/upload-an-object-using-a-signed-url-generated-with-oss-sdk-for-java) — Java `GeneratePresignedUrlRequest`, V4.
- [Alibaba Cloud OSS — Java SDK V1: Presigned GET](https://www.alibabacloud.com/help/en/oss/developer-reference/download-using-a-presigned-url) — GET URLs, expiry.
- [Alibaba Cloud OSS — Java SDK initialization](https://www.alibabacloud.com/help/en/oss/developer-reference/oss-java-sdk/) — V4, endpoints, regions, credential providers.
- [Alibaba Cloud OSS — V4 signatures](https://www.alibabacloud.com/help/en/oss/developer-reference/add-signatures-to-urls) — Signature V4.
- [Alibaba Cloud OSS — Browser authorization methods](https://www.alibabacloud.com/help/en/oss/developer-reference/authorize-access-6) — STS, PostPolicy, presigned PUT.
- [Alibaba Cloud OSS — CORS](https://www.alibabacloud.com/help/en/oss/user-guide/configure-cross-origin-resource-sharing) — Origins, headers, methods.
- [Alibaba Cloud OSS — Basic object operations](https://www.alibabacloud.com/help/en/oss/developer-reference/basic-operations-1/) — `HeadObject`, `CopyObject`, `DeleteObject`.
- [Alibaba Cloud OSS — Upload methods](https://www.alibabacloud.com/help/en/oss/user-guide/upload-objects-to-oss/) — `PutObject`, multipart, and resumable.
- [Alibaba Cloud RAM](https://www.alibabacloud.com/help/en/ram/) — IAM/RAM roles and OSS permissions.
- [Alibaba Cloud Expenses and Costs](https://www.alibabacloud.com/help/en/user-center/) — Cost analysis, budgets, and alerts.

**Reference baseline:** presigned URL, Signature V4, Java SDK V1, CORS, and upload method concepts were verified against Alibaba Cloud documentation available as of **November 2026**. Before live deployment, check OSS SDK versions, regions, IAM policies, endpoints, pricing, and service limits at operation time. All code snippets, bucket names, and figures in this lesson are for educational purposes; add full DTO implementations, error handling, authentication, scanning, and security testing before production use.
