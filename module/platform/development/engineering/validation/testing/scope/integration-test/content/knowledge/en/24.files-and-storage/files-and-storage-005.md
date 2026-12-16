# Metadata, Content Type, and Upload Data Integrity

A file upload API can return HTTP `201 Created` while the file saved in object storage is truncated by a few bytes; the database records `image/png` while the real payload is a PDF; the original filename contains path segments or control characters; or user-supplied metadata is echoed verbatim in `Content-Disposition` on download. These bugs rarely surface in unit tests that mock `MultipartFile` or `StorageClient`, because the risks live along the **HTTP → parser → validation → storage → database → download** boundaries.

**Metadata, content type, and upload data integrity** are about designing and testing contracts covering both byte payloads and accompanying metadata: how declared content types differ from byte-detected types, when checksums are computed, how data and metadata commit across two separate systems, and whether clients can download the exact **content and access controls** back. A solid integration test suite verifies real data flowing across the API, storage, and database—not merely that a Java method was called.

This lesson belongs to the **Files and Storage** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module. The module focuses on integration testing APIs, services, databases, messaging, and external dependencies with JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for stable CI execution. Examples use Java/Spring Boot, PostgreSQL, and S3-compatible object storage; adapter/SDK details, validation, and status codes should match your application contract.

**After this lesson, learners will be able to:**

- Distinguish client-declared metadata, server-computed metadata, and object-store-returned attributes.
- Verify multipart boundaries, part headers, filenames, `Content-Type`, byte length, extensions, and magic bytes.
- Build file-type allowlist policies, size limits, path-traversal/HTML-execution defenses, and untrusted-upload handling.
- Compute and verify SHA-256 checksums on actual bytes, and understand limitations of ETags and storage-provided checksums.
- Test uploads over HTTP to real/stubbed object storage, then download and cross-check contents, metadata, digests, and access control.
- Design transactions, outboxes, and upload states when PostgreSQL and object storage cannot commit atomically as a single database.
- Build JUnit/Spring TestContext/Testcontainers fixtures for uploads, streaming failures, retries, partial failures, concurrency, and CI.
- Distinguish data-integrity checks from virus scanning, authorization, encryption, and external storage availability checks.

## 1. An Upload Flow Has Multiple Contracts, Not Just One POST

A common backend-orchestrated upload flow:

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant A as Spring MVC API
    participant V as Upload Validator
    participant S as Storage Adapter
    participant O as S3-compatible Store
    participant DB as PostgreSQL
    C->>A: POST multipart/form-data
    A->>V: filename, declared MIME, bytes
    V-->>A: MIME allowlist, length, SHA-256
    A->>S: Put object (opaque storage key)
    S->>O: Upload actual bytes + safe metadata
    O-->>S: PutObject response
    A->>DB: Save file record + digest + status
    DB-->>A: Commit
    A-->>C: 201 Created + fileId + status
    C->>A: GET /files/{fileId}
    A->>DB: Check tenant and status
    A->>O: Read object by stored key
    O-->>A: Bytes
    A-->>C: Headers + bytes
```

Not every project proxies uploads through the backend: some models issue a **presigned URL** so clients upload directly to object storage. In that model, the API never sees bytes when issuing the URL and must verify the object after upload in a separate finalize step. Each model requires a different integration test suite.

### 1.1. Information Layers Must Never Be Conflated

| Layer | Example Value | Primary Controller | Initial Trust Level |
|---|---|---|---|
| HTTP request `Content-Type` | `multipart/form-data; boundary=...` | Client | Untrusted |
| Multipart part `Content-Type` | `image/png` | Client | Untrusted |
| Multipart filename | `invoice.png` | Client | Untrusted |
| Multipart form metadata | `description`, `category` | Client | Untrusted |
| Payload bytes | PNG signature/actual content | Client | Untrusted; must inspect |
| Detected media type | `image/png` from detector | Server detector | Limited; classification only |
| Computed size | Bytes actually read | Server | More trustworthy than declared |
| Computed digest | SHA-256 of bytes read | Server | Valuable if verified at right boundary |
| Storage object key | `tenant/uuid/opaque-id` | Server | Never use raw filename |
| Storage ETag/version ID | ETag, VersionId | Storage | Never assume SHA-256 checksum |
| DB file status | `PENDING`/`AVAILABLE`/`FAILED` | Application | Must follow lifecycle accurately |
| Response MIME/filename | `Content-Type`, `Content-Disposition` | Server | Must escape and enforce policy |

Principle: **the client describes what it claims to send; the server must verify what it actually receives, what it actually stores, and what it actually permits for download.**

## 2. Metadata Is Part of the Contract, Yet Has Different Trust Than Bytes

A file record often contains:

```json
{
  "fileId": "b0a470fb-e449-4e27-9a86-09c62476ff03",
  "tenantId": "06449918-eb6a-47a4-a154-43d45ef89eca",
  "originalFilename": "Báo cáo tháng 12.pdf",
  "displayFilename": "Bao-cao-thang-12.pdf",
  "declaredContentType": "application/pdf",
  "detectedContentType": "application/pdf",
  "sizeBytes": 18423,
  "sha256Hex": "a17b0d4a5a3e4b8f1fddc421ec9c6bb4afabddfcbbd4f3f49f9a09b59be66ca0",
  "storageKey": "uploads/tenant-06449918/file-b0a470fb",
  "storageVersionId": null,
  "status": "AVAILABLE",
  "uploadedAt": "2026-12-12T03:00:00Z"
}
```

The digest, size, and storage key here are **format illustrations**, not a real checksum of a concrete file. In real tests, compute checksums from fixture bytes and compare end-to-end.

### 2.1. Separate Field Provenance

A clean schema clarifies where each field comes from:

- `originalFilename`: client-supplied; may be stored for display after length capping and normalization, yet **never used directly as a filesystem path or object key**.
- `declaredContentType`: client-supplied; useful for auditing or *cross-check* policies, never treated as proof of content.
- `detectedContentType`: server-determined from bytes using a detector suited to the required rigor.
- `sizeBytes`: server-counted actual bytes.
- `sha256Hex`: server-computed over the **exact bytes stored** or read back, never blindly accepted from a client header.
- `storageKey`: server-generated using unguessable IDs or ownership-scoped layouts; never lets clients access another tenant's objects.
- `status`: reflects completion of upload and all required validation/security steps.
- `storageVersionId`: when bucket versioning is used by the adapter, stored to read the right object version per contract.

### 2.2. Never Expose Internal Metadata in Public APIs

Public API responses may return only `fileId`, display name, size, media type, digest if allowed, and processing status. There is no need to expose bucket names, raw object keys, storage credentials, internal endpoints, malware scan logs, or internal tenant details. Responses must enforce authorization; holding a `fileId` does not grant permission to download bytes.

## 3. HTTP `Content-Type`: Request Envelope vs. Part Content Type

Conceptual HTTP multipart example:

```http
POST /api/v1/files HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: multipart/form-data; boundary=example-boundary

--example-boundary
Content-Disposition: form-data; name="file"; filename="avatar.png"
Content-Type: image/png

<binary file bytes>
--example-boundary
Content-Disposition: form-data; name="description"

Ảnh đại diện
--example-boundary--
```

This is a readable diagram rather than exact wire bytes for a binary fixture. With real clients, HTTP/multipart encoders write boundaries and CRLFs properly.

Distinguish:

1. **Request `Content-Type: multipart/form-data`** specifies the framing encoding of the whole request.
2. **Part `Content-Type: image/png`** is a declaration about the file part alone.
3. **Filename in `Content-Disposition`** is part metadata.
4. **Actual bytes** could be PNG, JPEG, PDF, plain text, HTML, ZIP, corrupted data, or a polyglot.

### 3.1. Behavior on Missing or Invalid HTTP Content-Type

Cases to test across the HTTP layer:

| Request | Common Expectation (Finalize per API) |
|---|---|
| Valid multipart, expected file part name | Proceed to content validation |
| `Content-Type: application/json` to multipart-only endpoint | 415 Unsupported Media Type or binding error per config |
| Malformed multipart boundary | 400 or defined parser error; never calls storage |
| Missing required file part | 400 per validation/binding |
| Empty file part | 400/422 if contract forbids empty files |
| Two file parts when only one allowed | Reject/define explicitly; never pick randomly |
| Extra form metadata fields outside allowlist | Ignore or reject per contract; never grant privileges |
| Spoofed part MIME | Never stored as valid media type |

Exact status codes depend on Spring MVC, exception handlers, and web servers; never write tests assuming frameworks **always** pick 415/400/422 across all versions. Lock down the contract first, then assert precisely.

## 4. Filenames Are Dangerous Input, Not Paths

Multipart `getOriginalFilename()` can carry path segments, Unicode, control characters, or payloads exploitable in HTTP responses. Examples to test:

```text
report.pdf
../report.pdf
../../etc/passwd
..\..\Windows\system.ini
C:\fakepath\photo.png
..%2Fsecret.txt
a%0D%0ASet-Cookie:%20dangerous
"onerror=alert(1).png
nghiệm-thu-12-2026.pdf
.hidden
very-very-long-name....png
```

Not every string above is dangerous in every storage medium: risks shift depending on parsers, URL decoders, filesystems, browsers, and loggers. However, **never concatenate raw filenames into storage paths**:

```java
// Unsafe:
Path target = uploadRoot.resolve(
    multipartFile.getOriginalFilename()
);
multipartFile.transferTo(target);
```

Clients control filenames. Generate an independent opaque key:

```java
String fileId = UUID.randomUUID().toString();
String storageKey = "uploads/" + tenantId
    + "/" + fileId;
```

If storing locally on disk, resolve/normalize, verify `target` remains inside `root`, prevent symlink escapes per threat model, apply tight permissions, and use a dedicated temp directory. On object storage, never treat `/` in keys as a security sandbox; enforce authorization via **metadata/application principal**, not prefixes alone.

### 4.1. Display Names Must Be Normalized and Escaped in the Right Places

A Vietnamese Unicode name can be preserved as a display name yet must:

- Cap characters and encoded byte length.
- Strip or escape CR/LF/control chars, NUL, and path separators if disallowed by policy.
- Specify Unicode normalization for comparison, logging, and uniqueness.
- Escape appropriately for HTML output to prevent XSS on display.
- Use a compliant helper to construct `Content-Disposition` instead of raw string concatenation with quotes.
- Never rely on file extensions to judge content safety.

Tests should download files with Vietnamese names and embedded quotes, verifying headers suffer no injection or truncation.

## 5. MIME Type: Declared, Detected, and Allowed Policy

A **MIME/media type** like `image/png` or `application/pdf` describes the expected format. There are three distinct concepts:

- **Declared**: `Content-Type` sent by the client on the part.
- **Detected**: determined by the service reading headers/magic bytes or running a detector library.
- **Validated**: application policy concluding whether that content is acceptable in this context.

For instance, PDFs normally start with `%PDF-`; PNGs have a standard signature; JPEGs have leading markers. Magic bytes help, yet **do not prove a file is benign** or structurally valid end-to-end.

### 5.1. Three Claims Often Conflated

| Claim | Proven By... | Insufficient to Conclude |
|---|---|---|
| "Client declared PNG" | Part `Content-Type: image/png` | Payload is actually PNG |
| "Signature looks like PNG" | Leading magic bytes | Whole file parses cleanly and is safe |
| "PNG parses cleanly" | Format decoder/structure check | No exploits, sensitive metadata, or resource bombs |
| "File stayed intact in pipeline" | End-to-end digest comparison | File is free of malware |
| "User may upload PNG" | Authorization/tenant policy | File is safe for others to download |
| "Storage returned `ETag`" | `PutObject` response | End-to-end SHA-256 was verified |

### 5.2. Content-Type Policies by Use Case

| Use Case | Policies to Consider |
|---|---|
| Avatar | Allow only specific image formats; decode and re-encode if needed |
| PDF contract | MIME + PDF structure validation, malware scan, restrict active content per policy |
| CSV import | Text encoding, row/column limits, parser validation, and formula-injection protection on export |
| ZIP attachment | Validate archive entry paths, zip bombs, nesting depth/expanded size |
| Media upload | Size limits, stream constraints, sandboxed metadata extraction, transcoding |
| Executable attachments | Usually forbid public serving or force download/scan with dedicated security policy |
| Markdown/HTML | Avoid inline rendering under trusted origins without sanitization/sandboxing |
| Generic document store | May accept `application/octet-stream` yet serve safely as forced attachment |

"Accepting PDF" does not mean "rendering inline in the browser under the app's origin." For user-controlled files, serving policies must guard against unwanted active content and sniffing.

## 6. Magic Bytes and Content Sniffing Have Limits

You can use Apache Tika or an appropriate MIME detection library to inspect content. An illustrative helper:

```java
import org.apache.tika.Tika;

public final class FileTypeDetector {
    private final Tika tika = new Tika();

    public String detect(byte[] content) {
        return tika.detect(content);
    }
}
```

Exact APIs and inspection depth vary by Tika version and configuration. Inspecting leading bytes or running a Tika detector does not equal **full parsing**; certain formats require deep parsing. For very large files, avoid loading the entire payload into RAM just for type detection.

### 6.1. Negative Tests Must Send Spoofed Bytes

```text
Declared image/png + actual PDF bytes
Declared application/pdf + HTML bytes
Filename photo.png + actual JavaScript/HTML
Filename doc.pdf + truncated PDF
Declared image/jpeg + zero-length bytes
Declared application/octet-stream + valid PNG bytes
```

The application must enforce one consistent policy:

1. **Strict match**: declared media type must match detected type (with normalized aliases whitelisted).
2. **Server authoritative**: ignore declared MIME and store detected type.
3. **Unrecognized generic**: accept as binary, yet always serve as `attachment` from a restricted endpoint.
4. **Reject unsafe types**: return a validation error before creating any public object.

Never allow an active HTML file merely because the client declared `image/png`. Normalize aliases such as `image/jpg` vs. `image/jpeg` per contract rather than treating harmless string variations as errors if policy supports them.

### 6.2. Polyglot Files and Parser Differences

One file can be interpreted differently by different parsers (polyglots) or embed metadata/scripts. Magic bytes alone cannot determine whether a browser will execute active content. Consider **how content is served** (inline vs. attachment, `X-Content-Type-Options: nosniff`, Content-Security-Policy, isolated download origins) and safe downstream parsing.

## 7. Accepting Uploads Should Follow a Validation Pipeline

Suggested validation order:

```mermaid
flowchart TD
    A["Authenticated upload request"] --> B{"User/tenant allowed?"}
    B -- No --> E403["403 Forbidden"]
    B -- Yes --> C{"Request/multipart valid?"}
    C -- No --> E400["400 / 415 by contract"]
    C -- Yes --> D{"Size within limits?"}
    D -- No --> E413["413 Payload Too Large"]
    D -- Yes --> E["Parse allowed metadata + safe filename"]
    E --> F["Stream bytes, count size, SHA-256"]
    F --> G{"MIME/format policy passes?"}
    G -- No --> E422["Reject + cleanup staging"]
    G -- Yes --> H["Store object (private staging)"]
    H --> I["Persist metadata + status"]
    I --> J["Scan / finalize when required"]
    J --> K["AVAILABLE or QUARANTINED"]
```

Not every API returns the exact same codes; `400`/`415`/`413`/`422` are contract choices to define. Some systems scan asynchronously and return `202 Accepted`/`PENDING` before publishing the object.

### 7.1. Validate Early Without Losing Final Verification

- Check AuthN/AuthZ and request types before heavy I/O whenever possible.
- Enforce streaming byte limits while reading, not only via client `Content-Length`.
- Magic bytes can be inspected on the leading buffer, while full structure, decompression, and malware scans need dedicated stages.
- Compute digests on **actual stored bytes**; never substitute client-declared checksums unconditionally.
- When streaming upload fails, clean up staging/keys/DB states per contract.
- When storage succeeds yet database commit fails, run orphan cleanup/reconciliation.

## 8. Size and Streaming: Actual Size vs. Declared Size

HTTP `Content-Length` may be absent (chunked transfer) or differ from an inner file part's length inside a multipart envelope. `MultipartFile.getSize()` reflects what the framework parser measured, yet if the app streams an `InputStream` to storage, it should still count bytes read and enforce limits right along the stream.

### 8.1. Two-Tier Limits

1. **Container/framework limit**: e.g., Spring multipart `max-file-size` and `max-request-size`.
2. **Business/storage limit**: a tenant may upload files up to 15 MiB, at most 10 files per request, or within a total quota per policy.

```yaml
spring:
  servlet:
    multipart:
      max-file-size: 15MB
      max-request-size: 18MB
```

These limits apply as an example for Spring MVC Servlet; Spring WebFlux uses different mechanisms. Servers/proxies may reject requests before Spring ever sees them; `MockMvc` tests do not necessarily reproduce servlet container or proxy multipart size limits.

### 8.2. Counting Bytes in a Bounded Stream

```java
public static long copyWithLimitAndDigest(
        InputStream in,
        OutputStream out,
        long maxBytes,
        MessageDigest digest) throws IOException {

    byte[] buf = new byte[8192];
    long count = 0;

    int read;
    while ((read = in.read(buf)) != -1) {
        if (read == 0) {
            continue;
        }
        if (count > maxBytes - read) {
            throw new FileTooLargeException(maxBytes);
        }

        out.write(buf, 0, read);
        digest.update(buf, 0, read);
        count += read;
    }

    return count;
}
```

This assumes `maxBytes` is non-negative, `FileTooLargeException` is an application-defined exception, and `MessageDigest` was initialized for SHA-256 before calling. Checking `count > maxBytes - read` avoids integer overflow on addition. Production code needs timeouts, quotas, cancellation, backpressure, appropriate handling of zero-byte reads per source, and closing streams per ownership rules.

**Important:** this helper guarantees only that bytes were written to `OutputStream` and the digest matches bytes read at that stream boundary; it **does not** prove the object store persisted those exact bytes unless you check responses, checksums, or read-backs at the storage boundary.

### 8.3. Avoid Loading Whole Files into Memory Unnecessarily

`MultipartFile.getBytes()` can work for small fixtures or tiny size caps, yet 500 MiB × dozens of concurrent uploads will blow the heap. For large files:

- Stream through bounded buffers.
- Use temporary files or quota-controlled private staging.
- Compute digests while copying.
- Define cleanup when clients cancel or network writes fail.
- Tune upload timeouts and connection pools.
- Test exact size boundaries and concurrent uploads.

## 9. SHA-256 Checksum: What It Verifies and Where to Compute It

A cryptographic checksum like SHA-256 verifies **byte-content integrity** across boundaries. It does not prove malware absence, uploader authorization, semantic validity, or that a trusted source didn't alter content intentionally.

Java example:

```java
MessageDigest sha = MessageDigest.getInstance("SHA-256");
byte[] bytes = "xin chào".getBytes(StandardCharsets.UTF_8);
byte[] digest = sha.digest(bytes);
String hex = HexFormat.of().formatHex(digest);
```

`HexFormat` requires a supporting Java version; older projects may use another hex utility. In integration tests, always compute SHA-256 from fixture bytes and compare against stored digests rather than hardcoding mismatched dummy hex strings.

### 9.1. Three Digests Commonly Confused

| Digest | Supplied By | Meaning |
|---|---|---|
| `clientProvidedSha256` | Client | Claim to verify; not inherently trusted |
| `serverComputedSha256` | Server upload path | SHA-256 of bytes actually read by server |
| `storedObjectSha256` | Object store checksum API or server read-back | Storage-boundary evidence if semantics match |

If the client supplies a SHA-256, the server should **compare it against its own computed digest**, not merely save it. When object stores support request/trailer checksums, verify algorithm, encoding (hex vs. base64), scope of hashed data, and whether the SDK operation actually sends and checks it.

### 9.2. ETag Is Not SHA-256 or Guaranteed MD5

In S3-protocol object storage, **ETag** is an opaque entity/version identifier; for simple single-part uploads on certain systems it may match MD5, yet with multipart uploads, encryption, copies, and provider variations you cannot assume that. **Never write**:

```java
assertThat(putResponse.eTag()).isEqualTo(sha256Hex);
```

Instead, use explicit checksum features with clear contracts or download bytes from the object store and compute SHA-256 independently when proving end-to-end integrity. S3 `VersionId` (on versioned buckets) also never substitutes for SHA-256.

### 9.3. Never Blindly Use Checksums as Multi-Tenant Object Keys

Content-addressable keys derived from SHA-256 enable deduplication yet create privacy and cross-tenant risks: if a user guesses or knows the digest of a sensitive document, the key or existence check leaks whether that document exists. Global content deduplication requires careful authorization, reference counting, encryption, tenant isolation, and deletion semantics; cross-tenant tests must verify matching digests never imply shared access.

## 10. Integrity Must Be Tested Through the Download Round-Trip Too

An upload endpoint returning `201` after `PutObject` is not enough. End-to-end tests should:

1. Create known deterministic fixture bytes.
2. Send a real multipart request or presigned upload.
3. Receive `fileId` and contract status.
4. Query DB metadata: size, type, digest, object key, tenant, status.
5. Read from object storage via adapter/SDK or `GET /files/{fileId}`.
6. Compare **full byte arrays**, not only length.
7. Compute SHA-256 from downloaded bytes and match stored digest.
8. Verify response `Content-Type`, `Content-Disposition`, and `Content-Length` when present.
9. Verify authorization: a user in another tenant cannot download the object.
10. Clean up by test-owned `fileId`/storage key.

### 10.1. Layer-by-Layer Assertion Table

| Layer | Primary Assertions | Bugs Prevented |
|---|---|---|
| Upload API | Status, validation errors, response ID | Binding/contract bugs |
| Storage adapter | Bucket/key and real bytes | Misplaced or truncated objects |
| Database | Committed metadata | Metadata-to-object mismatches |
| Download API | Headers and body bytes | Wrong MIME, filename, or corrupted payload |
| Security | Tenant/object ownership | IDOR/ACL leakage |
| Retry/concurrency | Single logical object or valid version | Double writes, duplicate DB rows |
| Failure recovery | Orphans/`FAILED`/`PENDING` handled | Storage/DB divergence |
| Event processor | Scan/thumbnail/indexing bound to right file ID/version | Eventual consistency/side-effect bugs |

## 11. Designing API Contracts for Upload and Download

A file REST API might expose:

| Endpoint | Request | Outcome |
|---|---|---|
| `POST /api/v1/files` | `multipart/form-data` with `file` and metadata | `201 Created` if `AVAILABLE`; `202 Accepted` if async scan |
| `GET /api/v1/files/{id}` | Credentials + file ID | Bytes + safe download headers |
| `GET /api/v1/files/{id}/metadata` | Credentials | Sanitized metadata per permissions |
| `DELETE /api/v1/files/{id}` | Credentials + precondition/version if needed | Soft delete / deletion job |
| `POST /api/v1/uploads/initiate` | Upload intent, type/size/quota | Upload session / presigned URL |
| `POST /api/v1/uploads/{id}/complete` | Session, checksum, and parts | Server verifies object then finalizes |

If scanning has not finished yet the API returns `201` and `AVAILABLE` for immediate public download, unverified files can leak. With asynchronous scanning, `202 Accepted` and `PENDING_SCAN` represent state honestly; the contract must define exactly when downloads become permitted.

### 11.1. Metadata Response

```json
{
  "id": "7d5fd65a-aefb-4e9a-a3ab-a72ae2d2aab3",
  "filename": "Chung-tu-giao-hang.pdf",
  "contentType": "application/pdf",
  "sizeBytes": 43210,
  "sha256": "<computed-64-hex-characters>",
  "status": "AVAILABLE"
}
```

`sha256` here is a placeholder for the server-computed value, **not** a real digest; tests must compute it from the fixture and assert 64 hex characters (or the declared encoding).

### 11.2. When Returning Content, Headers Are Also Contract

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="invoice.pdf"
X-Content-Type-Options: nosniff
Content-Length: 12345

<exact stored PDF bytes>
```

Length is illustrative; streamed/chunked responses may omit `Content-Length`. For user-controlled content that browsers could execute, `attachment`, `nosniff`, and isolated CSP/origins add defense-in-depth without replacing scanning or sandboxing.

### 11.3. Unicode and `Content-Disposition`

```java
ContentDisposition cd = ContentDisposition
    .attachment()
    .filename(safeDisplayName, StandardCharsets.UTF_8)
    .build();

headers.setContentDisposition(cd);
headers.setContentType(
    MediaType.parseMediaType(verifiedContentType)
);
headers.add("X-Content-Type-Options", "nosniff");
```

Use your Spring/HTTP library's version-appropriate builder to escape/encode rather than concatenating raw filenames into headers. Test Vietnamese names, quotes, CR/LF, and very long names, verifying no extra headers are injected. If using inline browser rendering, test permissions and active-content risks per media type.

## 12. PostgreSQL Schema Binding Metadata to Objects

```sql
CREATE TABLE stored_files (
    file_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    original_filename TEXT NOT NULL,
    safe_filename TEXT NOT NULL,
    declared_content_type TEXT,
    detected_content_type TEXT NOT NULL,
    size_bytes BIGINT NOT NULL CHECK (size_bytes >= 0),
    sha256_hex CHAR(64) NOT NULL,
    storage_bucket TEXT NOT NULL,
    storage_key TEXT NOT NULL,
    storage_version_id TEXT,
    status VARCHAR(32) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    ready_at TIMESTAMPTZ,
    deleted_at TIMESTAMPTZ,
    UNIQUE (storage_bucket, storage_key),
    CONSTRAINT ck_stored_files_status CHECK (
        status IN (
            'PENDING_UPLOAD',
            'PENDING_SCAN',
            'AVAILABLE',
            'QUARANTINED',
            'FAILED',
            'DELETING',
            'DELETED'
        )
    )
);

CREATE INDEX idx_stored_files_tenant_status
    ON stored_files (tenant_id, status);
```

This schema is an example; real applications may add version tables, legal holds, audit rows, and upload sessions. Never set `AVAILABLE` merely because a DB row inserted while the object remains unverified or unscanned.

### 12.1. File Lifecycle

```mermaid
stateDiagram-v2
    [*] --> PENDING_UPLOAD
    PENDING_UPLOAD --> PENDING_SCAN: Verified object bytes
    PENDING_UPLOAD --> FAILED: Upload/validation error
    PENDING_SCAN --> AVAILABLE: Safe scan result
    PENDING_SCAN --> QUARANTINED: Unsafe content
    PENDING_SCAN --> FAILED: Scan service error
    AVAILABLE --> DELETING: Authorized deletion
    QUARANTINED --> DELETING: Cleanup policy
    FAILED --> DELETING: Cleanup policy
    DELETING --> DELETED: Object delete confirmed
```

Without scanning, a flow may transition `PENDING_UPLOAD → AVAILABLE` once conditions pass. Tests must forbid public `GET` during `PENDING_SCAN` or `QUARANTINED` when required by policy.

### 12.2. Object Overwrites Corrupt Old Metadata

A row holding V1's `sha256Hex` while its key was overwritten with V2 breaks integrity even though the DB stayed untouched. Solutions:

- Fresh immutable opaque keys for each upload/version.
- Object versioning storing and reading exact `versionId`.
- Atomic conditional writes when supported by storage/API.
- Upload request idempotency keys so retries do not create or overwrite wrong objects.
- Never let clients specify keys or copy objects across permissions.

Separate `HEAD` then `PUT` does not protect against two concurrent writers. To prevent overwrites, use real storage preconditions or immutability and test concurrency.

## 13. PostgreSQL Transactions Do Not Span Object Storage

Two fundamental failure windows:

```text
PutObject succeeds; DB COMMIT fails
=> Orphan object with no DB row/fileId.

DB row AVAILABLE commits; PutObject fails
=> File marked available yet bytes do not exist.
```

Spring `@Transactional` does not automatically roll back `PutObject` when a DB transaction rolls back. Object storage and PostgreSQL are two distinct resource managers requiring state machines, compensation, and reconciliation.

### 13.1. Two Lifecycle Patterns

**Pattern A — Upload then finalize DB:**

1. Validate authorization and request.
2. Stream into a private staging object and compute digest.
3. Verify object/checksum; scan if needed.
4. Commit `AVAILABLE` or `PENDING_SCAN` metadata.
5. If DB commit fails, perform controlled staging deletion or schedule orphan cleanup.
6. Background reconciliation deletes only expired objects it owns.

**Pattern B — DB intent then upload:**

1. Commit a `PENDING_UPLOAD` row with `fileId`/idempotency key.
2. Upload to a dedicated object key.
3. Verify bytes and metadata.
4. Transition via optimistic update/CAS to `PENDING_SCAN` or `AVAILABLE`.
5. On storage error, mark `FAILED`/retryable per contract.
6. Reconciler sweeps abandoned upload intents.

Pick a pattern based on direct-upload needs, scan costs, latency, quotas, and audit requirements. Fault-inject both sides in tests instead of verifying only success.

### 13.2. Orphan Cleanup Requires Ownership

A job wiping everything under `staging/*` in a shared bucket can delete someone else's active upload. Track owner, creation time/lease, object key/version, and safety checks; clean up only expired objects owned by that job/test. When buckets enable versioning or legal holds, deleting a key vs. deleting an object version carry different semantics; test the exact policy.

### 13.3. Async Scans Must Bind to Object Versions

```text
File F, object version V1 -> PENDING_SCAN
Scanner processes V1 (slowly)
Client updates F -> object version V2
Scanner reports V1 = SAFE

Must NOT mark V2 = AVAILABLE based on V1's scan result.
```

Scanner and thumbnail workers receive `fileId` plus an immutable object version or content digest; on callback, update DB state with a CAS check matching the current version. Retried messages must be idempotent without duplicating thumbnails or emails. If workers emit `FileScanned`, outbox/inbox records must tie to the same logical file version.

## 14. Access Control and Malware Scanning Are Separate Boundaries

Even when checksums match, user A must never read tenant B's files. APIs must verify ownership/tenant ACLs **before** returning bytes or presigned URLs.

```text
Authenticated subject=user-A, tenant=tenant-A
GET /api/v1/files/{fileIdOfTenantB}
Expected: 403 or 404 per privacy contract.
No object bytes, storage key, or tenant B metadata leaked.
```

Never treat an unguessable UUID `fileId` as authorization. Presigned URLs act as bearer capabilities: anyone with the URL can access until expiry within signed permissions; keep TTLs short, scope keys/versions tightly, and never leak URLs into public logs or analytics.

### 14.1. MIME Inspection Is Not Malware Scanning

A structurally valid PDF can still embed active content or parser exploits; a valid-header PNG can hide sensitive metadata. Pipelines may require antivirus scanning, sandboxed parsing, media transcoding, archive nesting/expanded-size caps, EXIF stripping, DLP, quarantine, and isolated download origins.

Never execute real malware on shared CI. Use a scanner stub or approved harmless test signatures per policy, and make sure tests **claim only the level of scanning actually exercised**. For ZIP/decompression bombs, craft small bounded fixtures or controlled mock decoders instead of exhausting CI memory.

### 14.2. Archive Path Traversal and Decompression Risks

When servers unpack ZIPs, an entry named `../outside.txt` must never escape the extraction root. Small compressed ZIPs can expand enormously; cap **entry counts, depth, expanded bytes, nesting, and execution time**, not upload size alone. Tests must verify safe rejection/truncation and temporary file cleanup. For images, also cap `width × height` and frame counts against decode bombs.

## 15. Testing Multipart at the Spring MVC Layer with MockMvc

Suppose we have an endpoint:

```java
@RestController
@RequestMapping("/api/v1/files")
final class FileController {

    private final FileUploadService uploads;

    FileController(FileUploadService uploads) {
        this.uploads = uploads;
    }

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    ResponseEntity<FileResponse> upload(
            @RequestPart("file") MultipartFile file,
            @RequestParam(
                name = "description", required = false
            ) String description,
            Authentication authentication) {

        String tenantId = tenantFromVerifiedPrincipal(
            authentication
        );

        FileResponse result = uploads.upload(
            tenantId, file, description
        );

        return ResponseEntity
            .created(URI.create("/api/v1/files/" + result.id()))
            .body(result);
    }
}
```

`FileUploadService`, `FileResponse`, and `tenantFromVerifiedPrincipal` are domain collaborators to implement; never read `tenantId` from a form field while ignoring the authenticated principal.

### 15.1. Uploading a PNG Fixture with Real Bytes

```java
@Test
void acceptsValidPngWithCorrectMetadata() throws Exception {
    byte[] png = readFixture("fixtures/valid-tiny-image.png");

    MockMultipartFile part = new MockMultipartFile(
        "file", "Ảnh hồ sơ.png", "image/png", png
    );

    mvc.perform(multipart("/api/v1/files")
            .file(part)
            .param("description", "Ảnh thử nghiệm")
            .with(jwt().jwt(token -> token
                .subject("user-A")
                .claim("tenant_id", "tenant-A")
            ))
        )
        .andExpect(status().isCreated())
        .andExpect(
            jsonPath("$.contentType").value("image/png")
        )
        .andExpect(
            jsonPath("$.sizeBytes").value(png.length)
        );
}
```

`readFixture` loads a real valid PNG image, not `"PNG".getBytes()`. `jwt()` constructs a test principal for authorization checks without verifying JWT signatures.

### 15.2. MIME Mismatch

```java
@Test
void refusesHtmlDisguisedAsPng() throws Exception {
    byte[] html = (
        "<html><script>alert(1)</script></html>"
    ).getBytes(StandardCharsets.UTF_8);

    MockMultipartFile fakePng = new MockMultipartFile(
        "file", "photo.png", "image/png", html
    );

    mvc.perform(multipart("/api/v1/files")
            .file(fakePng)
            .with(jwt())
        )
        .andExpect(status().isUnprocessableEntity());

    verifyNoInteractions(storageWriter);
}
```

`422` is illustrative **when** an API uses Unprocessable Entity for MIME mismatches; many APIs choose `400` or `415`. `storageWriter` is a mock suitable for a **slice test**, not proof that real storage received nothing along alternate paths. Also test wrong declared MIME, missing parts, zero-length files, tricky filenames, duplicate file parts, and part size boundaries.

### 15.3. MockMvc Is Not a Network Multipart Parser

`MockMultipartFile` bypasses raw HTTP multipart framing, reverse proxies, and servlet request limits. To test malformed boundaries, chunked uploads, request cancellations, container-level `413 Payload Too Large`, or TCP streaming, use Spring Boot `RANDOM_PORT` + a real HTTP client. Never conclude a 16 MiB `MockMvc` test proves production nginx/Tomcat limits behave identically.

## 16. Computing SHA-256 on Actual Bytes and Testing Streaming

A helper copying a stream while enforcing limits:

```java
static long copyAndDigest(
        InputStream input,
        OutputStream output,
        long maxBytes,
        MessageDigest digest) throws IOException {

    byte[] buffer = new byte[8192];
    long count = 0L;

    int n;
    while ((n = input.read(buffer)) != -1) {
        if (n == 0) {
            continue;
        }
        if (count > maxBytes - n) {
            throw new UploadTooLargeException(maxBytes);
        }

        output.write(buffer, 0, n);
        digest.update(buffer, 0, n);
        count += n;
    }
    return count;
}
```

Assumes `maxBytes >= 0`, `digest` is SHA-256, and `UploadTooLargeException` is app-defined. The digest reflects bytes **passing through this output boundary**, not yet proof that the object store persisted them intact.

### 16.1. Independent Digest Test

```java
@Test
void copiedBytesMatchOriginalAndDigest() throws Exception {
    byte[] original = {
        0, 1, 2, 3, (byte) 255, 10, 13
    };

    MessageDigest digest =
        MessageDigest.getInstance("SHA-256");

    ByteArrayOutputStream out =
        new ByteArrayOutputStream();

    long size = copyAndDigest(
        new ByteArrayInputStream(original),
        out, 1024, digest
    );

    String calculated =
        HexFormat.of().formatHex(digest.digest());

    String expected = HexFormat.of().formatHex(
        MessageDigest.getInstance("SHA-256")
            .digest(original)
    );

    assertThat(size).isEqualTo(original.length);
    assertThat(out.toByteArray()).isEqualTo(original);
    assertThat(calculated).isEqualTo(expected);
}
```

This is a unit-level stream test. Integration tests must compare the digest stored in PostgreSQL against the **file fetched via GET from object storage**, not just a hash of the pre-PUT buffer.

### 16.2. Stream Failing After N Bytes

A test `InputStream` throwing `IOException` after N bytes lets you assert: upload fails per contract; row is not `AVAILABLE`; partial objects are cleaned up or quarantined; truncated digest/size is never saved as a complete file; streams/temp files close; and retries do not append onto the wrong key. With storage multipart uploads, also verify aborting multipart sessions/parts per policy; a failed `PUT` does not imply all temporary resources disappeared automatically.

## 17. Testing S3-Compatible Storage via Testcontainers

Choose the backend matching your test boundary:

| Backend | Can Verify | Cannot Prove Alone |
|---|---|---|
| Mockito `StorageClient` | Method calls / validation paths | Real SDK/network/object bytes |
| In-memory fake | Fast business flows | Provider metadata/statuses |
| LocalStack | Many S3 operations / SDK wiring | Full AWS IAM, lifecycle, encryption |
| MinIO | S3-compatible object operations | AWS-specific provider features |
| AWS sandbox | Real credentials/region/policies | Production deployment route |
| Deployment smoke | DNS/TLS/roles/proxies | Destructive fault injection |

### 17.1. AWS SDK v2 with a LocalStack Container

Example following Testcontainers Java 1.x conventions:

```java
@Container
static final LocalStackContainer store =
    new LocalStackContainer(
        DockerImageName.parse("localstack/localstack:3.8")
    ).withServices(LocalStackContainer.Service.S3);

static S3Client createTestClient() {
    return S3Client.builder()
        .endpointOverride(
            store.getEndpointOverride(
                LocalStackContainer.Service.S3
            )
        )
        .region(Region.of(store.getRegion()))
        .credentialsProvider(
            StaticCredentialsProvider.create(
                AwsBasicCredentials.create(
                    store.getAccessKey(),
                    store.getSecretKey()
                )
            )
        )
        .forcePathStyle(true)
        .build();
}
```

Packages, classes, and APIs can vary across Testcontainers/AWS SDK major versions. Pin dependencies and ensure a container runtime is ready; this skeleton omits imports and lifecycle hooks needed for standalone compilation.

### 17.2. PUT/HEAD/GET: Metadata Does Not Replace Bytes

```java
String bucket = "files-it-" + UUID.randomUUID();
String key = "tenant-A/" + UUID.randomUUID();
byte[] content = "nội dung thử".getBytes(
    StandardCharsets.UTF_8
);

s3.createBucket(
    CreateBucketRequest.builder()
        .bucket(bucket)
        .build()
);

s3.putObject(
    PutObjectRequest.builder()
        .bucket(bucket)
        .key(key)
        .contentType("text/plain; charset=UTF-8")
        .metadata(Map.of("test-owner", "integration"))
        .build(),
    RequestBody.fromBytes(content)
);

HeadObjectResponse head = s3.headObject(
    HeadObjectRequest.builder()
        .bucket(bucket)
        .key(key)
        .build()
);

assertThat(head.contentLength())
    .isEqualTo((long) content.length);

byte[] downloaded = s3.getObjectAsBytes(
    GetObjectRequest.builder()
        .bucket(bucket)
        .key(key)
        .build()
).asByteArray();

assertThat(downloaded).isEqualTo(content);
assertThat(sha256Hex(downloaded))
    .isEqualTo(sha256Hex(content));
```

`sha256Hex` is a test helper. Object `Content-Type` and custom user metadata are **attached by PUT**; storage does not verify magic bytes itself. `HEAD` checks size/metadata yet not full bytes; `GET`/hashing verifies content. Never compare `ETag` to `sha256Hex`: ETag is not guaranteed to be SHA-256, especially with multipart uploads or encryption.

## 18. Spring TestContext + PostgreSQL + LocalStack Integration

A thorough integration test needs a real multipart API, Spring service/storage adapter, migrated PostgreSQL, and a test-owned S3-compatible store.

### 18.1. Spring Boot / Testcontainers Skeleton

```java
@Testcontainers
@SpringBootTest(
    classes = FilesApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
class FileUploadStorageIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("files_it");

    @Container
    static final LocalStackContainer store =
        new LocalStackContainer(
            DockerImageName.parse("localstack/localstack:3.8")
        ).withServices(LocalStackContainer.Service.S3);

    @DynamicPropertySource
    static void props(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
        registry.add(
            "app.storage.endpoint",
            () -> store.getEndpointOverride(
                LocalStackContainer.Service.S3
            ).toString()
        );
        registry.add("app.storage.region", store::getRegion);
        registry.add(
            "app.storage.access-key", store::getAccessKey
        );
        registry.add(
            "app.storage.secret-key", store::getSecretKey
        );
        registry.add("app.storage.bucket", () -> "files-it");
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired S3Client s3;
    @Autowired ObjectMapper mapper;

    // Setup creates the bucket before uploading.
}
```

The `app.storage.*` properties are app-defined and only take effect if the `S3Client`/storage bean reads them. `FilesApplication`, domain migrations, and bucket creation are prerequisites; Testcontainers major versions and LocalStack images must align. Cached Spring contexts must never point to stopped containers.

### 18.2. Verifying HTTP Request, DB Record, and Object Bytes

```java
@Test
void uploadPersistsIdenticalContentAndDigest()
        throws Exception {

    byte[] png = readFixture(
        "fixtures/valid-tiny-image.png"
    );

    MockMultipartFile part = new MockMultipartFile(
        "file", "ảnh thí nghiệm.png", "image/png", png
    );

    MvcResult result = mvc.perform(
            multipart("/api/v1/files")
                .file(part)
                .with(jwt().jwt(token -> token
                    .subject("it-user")
                    .claim("tenant_id", "it-tenant")
                ))
        )
        .andExpect(status().isCreated())
        .andReturn();

    FileResponse uploaded = mapper.readValue(
        result.getResponse().getContentAsByteArray(),
        FileResponse.class
    );

    Map<String, Object> metadata = jdbc.queryForMap(
        """
        SELECT storage_bucket, storage_key, sha256_hex,
               size_bytes, detected_content_type, status
          FROM stored_files
         WHERE file_id = ?
        """,
        uploaded.id()
    );

    assertThat(metadata.get("status"))
        .isEqualTo("AVAILABLE");
    assertThat(metadata.get("detected_content_type"))
        .isEqualTo("image/png");
    assertThat(((Number) metadata.get("size_bytes")).longValue())
        .isEqualTo((long) png.length);
    assertThat(metadata.get("sha256_hex"))
        .isEqualTo(sha256Hex(png));

    byte[] fromStore = s3.getObjectAsBytes(
        GetObjectRequest.builder()
            .bucket((String) metadata.get("storage_bucket"))
            .key((String) metadata.get("storage_key"))
            .build()
    ).asByteArray();

    assertThat(fromStore).isEqualTo(png);
    assertThat(sha256Hex(fromStore))
        .isEqualTo(metadata.get("sha256_hex"));
}
```

This skeleton relies on real app models, migrations, bucket setup, and Spring Security test fixtures. If scanning is async, await `AVAILABLE` via bounded polling instead of asserting immediately. For downloads, add `GET /files/{id}` asserting `content().bytes(png)`, `Content-Type`, safe filename, `nosniff`, and that tenant A cannot read tenant B's file.

**Evidence obtained:** `MockMvc` → Spring service → committed PostgreSQL row → S3-compatible object bytes. **Missing:** raw HTTP sockets, AWS IAM/TLS, gateway multipart parsing, production malware scanner.

## 19. Direct Upload via Presigned URL: API Does Not See Bytes Immediately

For large files, the backend can issue a presigned PUT URL so the client uploads straight to S3-compatible storage and then reports completion.

```mermaid
sequenceDiagram
    participant C as Browser/Mobile
    participant API as Upload API
    participant DB as PostgreSQL
    participant O as Object Storage
    C->>API: POST /uploads/initiate (metadata, declared digest)
    API->>DB: Create PENDING_UPLOAD + opaque key
    API-->>C: uploadId + presigned URL + conditions
    C->>O: PUT bytes using presigned URL
    O-->>C: 2xx storage result
    C->>API: POST /uploads/{uploadId}/complete
    API->>O: HEAD / checksum or GET verify
    O-->>API: Actual size/metadata/version/checksum
    API->>DB: Transition to PENDING_SCAN/AVAILABLE
    API-->>C: File ID + status
```

**Trust boundary:** a client-sent `complete` request is not proof the object was uploaded completely. The API must verify object key, owner, size, content-type policy, and checksum before finalizing. If storage offers only HEAD length while ETag does not equal a digest, proving **exact bytes** requires trusted storage checksum semantics or a GET/stream digest check depending on policy and cost.

### 19.1. Presigned URLs Are Time-Bounded Capabilities

Tests must verify:

- The URL signs only the right bucket/key, HTTP method, headers/conditions, and duration.
- Clients cannot specify another tenant's key.
- Invalid signatures or expired URLs are rejected per provider/protocol.
- Callers cannot overwrite objects of finalized upload sessions or other users.
- If `Content-Type` or checksum headers are signed, clients must send exact matching headers; storage enforces **signed headers**, not byte-level format validation.
- URLs are never logged, emitted to analytics, or leaked to untrusted origins.
- CORS/proxy/network policies fit real clients, recognizing LocalStack may not emulate all AWS policies.

### 19.2. Testing Finalization When the Object Does Not Exist

```text
Given:
  DB uploadId=U, status=PENDING_UPLOAD.
  Object key K is absent from bucket.

When:
  Client calls POST /uploads/U/complete.

Then:
  Does NOT transition status to AVAILABLE.
  Response is an error or PENDING per contract.
  Does NOT emit FileReady event.
  Does NOT generate public download URL.
```

Also test wrong object size, wrong checksum, expired upload session, another user calling finalize, and an object overwritten between HEAD and DB finalize. Use version IDs, immutable keys, or CAS on upload session state to prevent TOCTOU races.

## 20. Object Storage Multipart Upload Differs from HTTP Multipart Form

Two distinct uses of **multipart**:

- HTTP `multipart/form-data`: a single HTTP request carrying client-encoded form parts.
- S3 multipart upload: a single object uploaded across separate parts via `CreateMultipartUpload`, `UploadPart`, `CompleteMultipartUpload`.

A small HTTP `multipart/form-data` request may be forwarded to S3 as a **single PUT**. A huge file using presigned URLs may use S3 multipart upload **without** HTTP form multipart at the storage endpoint. Tests must not conflate the two layers.

### 20.1. S3 Multipart ETag Is Even Less Likely to Be MD5

Completed multipart ETags are generally not whole-file MD5s; across providers, encryption, and multipart checksums, never derive cryptographic digests from ETag. When using S3 checksum features, verify the checksum algorithm, composite vs. full-object semantics, encoding, and SDK/provider versions. Some checksum APIs use base64 rather than hex.

### 20.2. Complete Multipart Only When Every Part Is Valid

Scenarios:

| Case | Assertion |
|---|---|
| All parts in right order/ETags | Complete produces object with exact concatenated bytes |
| Missing part | Complete fails per storage API; DB not finalized |
| Duplicate part number | Contract selects last uploaded part or rejects per flow |
| Altered part content | Checksum mismatch or read-back detects difference |
| Complete times out yet storage has object | Reconcile via upload session; never create second object |
| Abort multipart after failure | Temporary uploaded parts are not kept forever |
| Client tries completing another tenant's `uploadId` | App authorization blocks without leaking key |
| Part upload retried | Stable upload session/part number; verify final object |
| Part smaller than provider minimum | Appropriate storage error; no internal details leaked |
| Concurrent complete requests | Only one logical file ready; state CAS |

Never use `Thread.sleep` hoping multipart completion settled. When the API succeeds, verify via `HEAD`/`GET` per provider guarantees and lifecycle design; modern AWS S3 provides strong consistency for object PUT/GET/HEAD/list, which must be distinguished from **S3-compatible emulators and external replication/CDN layers** rather than assuming identical timing everywhere.

## 21. File Downloads, Range Requests, and Partial Integrity

Large files are frequently downloaded using HTTP range requests. A full `GET` returning exact bytes does not guarantee `Range: bytes=100-199` serves the right slice.

### 21.1. Range Contract

| Request | Typical Return |
|---|---|
| No Range header | `200 OK` + full body |
| `Range: bytes=0-99`, file long enough | `206 Partial Content` + `Content-Range` + exact 100 bytes |
| `Range: bytes=100-` | Offset 100 through EOF |
| `Range: bytes=-100` | Last 100 bytes |
| Range past file size | `416 Range Not Satisfiable` per HTTP semantics |
| `If-Range` validator mismatch | Typically returns full `200` object per semantics |
| `HEAD` | Metadata/headers, no body |

Not every API needs range support; if unsupported, document behavior rather than advertising it falsely. For range responses, the **whole object's** SHA-256 cannot be compared directly to the downloaded slice's SHA-256; compare the slice bytes against the expected subset or range checksum policy.

### 21.2. Check Encoding and Compression

Transparent HTTP compression can change **wire bytes** relative to stored bytes; ETag, `Content-Length`, and digest assertions must clarify which representation they target. Already-compressed formats like PNG/JPEG/ZIP rarely benefit from HTTP compression; if a gateway compresses automatically, tests must consistently compare either decoded bodies or raw wire bytes.

### 21.3. Content Sniffing on Download

If HTML is stored as `application/octet-stream` and a browser sniffs it as HTML when rendered inline under a trusted origin, XSS risk spikes. Tests for untrusted content downloads should verify `attachment`, `nosniff`, and restricted origin/CSP policies so active content never renders as an app page. Never rely on file extensions to guarantee safe browser handling.

## 22. Idempotency of Upload Requests and File Versions

Clients may resend `POST /files` after a timeout right after both object and DB committed. If the server mints a new `fileId`/key each time, one logical upload turns into two objects despite identical bytes.

A contract may accept `Idempotency-Key`:

```http
POST /api/v1/files
Idempotency-Key: up-unique-request-123
Content-Type: multipart/form-data; boundary=...

...
```

In the database, scope the key to caller/tenant/operation with an appropriate unique constraint:

```sql
CREATE TABLE upload_requests (
    tenant_id UUID NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_fingerprint CHAR(64) NOT NULL,
    file_id UUID NOT NULL,
    status VARCHAR(24) NOT NULL,
    PRIMARY KEY (tenant_id, idempotency_key)
);
```

**Request fingerprint** needs a canonicalization contract—typically hashing payload bytes plus outcome-affecting metadata, not client-supplied filenames alone. If the same idempotency key arrives with altered bytes or metadata, return a conflict per policy rather than silently reusing the prior result.

### 22.1. Two Retries Produce One Logical Result

```text
Given:
  User A, tenant A, request key K.
  Payload bytes B, normalized metadata M.

When:
  POST(B,M,K) attempt 1 stores file F and commits.
  Client times out before seeing response.
  POST(B,M,K) attempt 2.

Then:
  API returns F or status of the same logical upload.
  No file F2 or extra storage object violating contract.
  DB has exactly one upload request row for tenant+K.
  Object content/hash remains B.
```

If no idempotency key is supplied, duplicate uploads may legitimately create two files; that is not automatically a bug. Define the contract before testing.

### 22.2. Overwriting an Old File Is a Distinct Operation

"Upload a new version of file F" differs from "upload a new file named F." When versioning is supported, APIs may require `If-Match`/expected version or CAS. Concurrent updates must produce a clear winner or semantic conflict—never new-version metadata pointing to old-version storage bytes.

## 23. Fault Injection Between Object Storage and PostgreSQL

Place failure tests in the right sequence rather than mocking an exception before code executes any side effects.

| Failure Point | Possible Existing State | Expectation |
|---|---|---|
| Request validation | No object/row yet | 4xx, zero bytes stored |
| Client disconnects mid-stream | Partial/staging data | Not `AVAILABLE`; cleaned up/quarantined |
| S3 PUT fails before persisting | Likely no object | DB `FAILED`/`PENDING` per design |
| S3 PUT times out after persisting | Unknown outcome | HEAD/GET reconcile; no blind retry |
| DB insert fails after S3 PUT succeeds | Orphan object | Delete/track reconciliation task |
| DB COMMIT fails after upload | Object exists, row not ready | Orphan detection; API never returns fake 201 |
| DB row ready yet object deleted out-of-band | Missing stored object | Download returns safe error; incident/repair |
| Scanner fails/times out | `PENDING_SCAN` | Not public; retry/`QUARANTINE` per policy |
| Scanner returns old version verdict | Newer version may exist | CAS ignores stale scan result |
| Object delete succeeds yet DB commit fails | Tombstone/DB out of sync | Retry/reconcile |
| DB row deleted before object deletion | Orphan may remain | Retention/garbage-collection policy |
| Retry after response timeout | Result may already be committed | Idempotency guard |
| Expired AWS/SDK credentials | Upload not executed | Fail closed without leaking secrets |

### 23.1. Do Not Assume Exception = Zero Side Effects

If `PutObject` throws a timeout, bytes may already have been persisted by storage. A test asserting "exception thrown → storage empty" only tests fakes rigged to fail **before** persisting. Add another test: a storage adapter fake that saves the object and then throws a timeout, or controlled network fault injection after write. The API must reconcile outcomes by upload ID/object key without mis-overwriting or mis-deduplicating.

### 23.2. Testing DB Commit Failure After S3 PUT

Scenario:

1. Use a test-owned S3 bucket and opaque key.
2. Let `PutObject` succeed and verify object bytes exist.
3. Inject an error in the metadata repository/transaction right at DB insert/commit.
4. Assert the request never marks the file `AVAILABLE`.
5. Verify the object is deleted or has a durable cleanup intent.
6. Run the reconciliation worker and await terminal state with a timeout.
7. Verify other objects and other workers' objects remain untouched.

If a mocked DB repository fails **before** `PutObject` runs, the test misses this window entirely. Place a test hook or transaction failpoint at the boundary right after the storage write.

### 23.3. Storing a Checksum Alone Does Not Prove Current Object Health

Object bytes can be overwritten or corrupted after DB commit, or a network/API can serve a different representation. When strict integrity is required, define periodic audits, immutable versioning, and checksum checks on download or before consumer processing, plus repair/quarantine on mismatch. Never read S3 HEAD ETag and claim SHA-256 was verified.

## 24. Metadata Returned by the Object Store: How Trustworthy Is It?

`HEAD Object` can return `Content-Length`, `Content-Type`, `ETag`, `VersionId`, custom user metadata, and checksum fields when supported by the provider. Know who sets each field.

| Field | Source | Watch Out For |
|---|---|---|
| `Content-Length` | Object store | Says nothing about file format |
| `Content-Type` | PUT metadata | May have been set wrongly by uploader |
| `ETag` | Provider | Opaque; not guaranteed MD5/SHA-256 |
| `VersionId` | Versioned bucket | Must request explicit version |
| `x-amz-meta-*` | Custom metadata set by caller/SDK | Not inherently trusted |
| `ChecksumSHA256` or equivalent | Provider checksum feature | Encoding/algorithm/full-object vs. composite |
| `Last-Modified` | Store | Does not establish business version |
| Encryption headers | Provider config | Does not prove consumer authorization |

### 24.1. Testing Metadata Overwrites and Immutability

- PUT object V1 with `Content-Type: image/png`; HEAD returns PNG.
- PUT V2 to the same key with PDF bytes and PDF MIME if overwrites are allowed.
- Verify a DB row holding V1's digest **is not** returned as V2.
- With immutable keys/versioning, verify V1 reads still return V1 or overwrites are blocked.
- Test concurrent uploads with conditional/precondition checks per policy.
- Test that changing object metadata does not alter bytes; keep integrity and provenance separate.

### 24.2. Never Treat User-Provided Metadata as Authorization

If a client gets a presigned PUT URL permitting custom `x-amz-meta-tenant-id`, seeing a `tenant_id` header on the object does not prove the uploader belonged to that tenant. Determine domain ownership from the authenticated upload session and DB, never from client-writable object metadata.

## 25. Upload Test Matrix: Metadata, Types, and Byte Integrity

A structured matrix keeps layers clean and prevents overclaiming coverage:

| ID | Scenario | Boundary | Core Assertion |
|---|---|---|---|
| F01 | Valid PNG, declared PNG | `MockMvc` + real store | 201/202, bytes, digest, metadata |
| F02 | Part declares PNG yet bytes are HTML | Controller/service | Rejected per MIME policy |
| F03 | Filename `photo.png` yet PDF bytes | MIME detection | Never trusts extension |
| F04 | Declared `application/octet-stream` with PNG | Policy | Detected/rejected/allowed per contract |
| F05 | Missing file part | Multipart binding | 400, no object written |
| F06 | Two file parts with same name | Multipart binding | Explicit behavior; never picks randomly |
| F07 | 0-byte file | Validation | Rejected or allowed per policy |
| F08 | File at exact max size | HTTP/service | Inclusive/exclusive boundary accurate |
| F09 | File 1 byte over max | Streaming/container | Rejected, not `AVAILABLE` |
| F10 | Chunked upload missing `Content-Length` | Real HTTP server | Actual byte count, quota enforced |
| F11 | Corrupted multipart boundary | Real HTTP server | Parser error, no side effects |
| F12 | Uppercase/aliased MIME type | Normalization | Consistent policy |
| F13 | Vietnamese Unicode filename | Metadata/download | No encoding corruption |
| F14 | Filename `../../secret` | Key generation | No path traversal |
| F15 | Filename with CR/LF | Response headers | No response splitting |
| F16 | Filename with HTML/JS markers | UI/download | Escaped, no active execution |
| F17 | Valid bytes, wrong client SHA | Checksum contract | Rejected; never trusts client digest |
| F18 | Matching SHA, wrong MIME bytes | Format policy | Checksum never overrides validation |
| F19 | SDK PUT right metadata yet altered bytes | Object read-back | Digest mismatch detected |
| F20 | Object HEAD length matches, bytes differ | Storage integrity | Exact byte comparison catches mismatch |
| F21 | Object ETag differs from MD5/SHA-256 | SDK/storage | Never fails by assuming ETag is hash |
| F22 | PostgreSQL commit fails after `PutObject` | Storage + DB | Orphan cleanup/reconciliation |
| F23 | Storage times out after persisting | Fault injection | Reconciles without duplicating |
| F24 | Stream `IOException` after N bytes | Streaming | Not `READY`, partial cleaned up |
| F25 | Scanner flags unsafe content | Scan lifecycle | `QUARANTINED`, download denied |
| F26 | Scanner times out | Async job | `PENDING`/`FAILED` per policy |
| F27 | V1 scan result arrives after V2 upload | Version/CAS | Never mistakenly approves V2 |
| F28 | Tenant A downloads tenant B's file | AuthZ + DB/store | 403/404, zero leaked bytes |
| F29 | Same idempotency key, same bytes | Retry semantics | Single logical file |
| F30 | Same key, changed bytes | Upload dedupe | Conflict, no overwrite |
| F31 | Two parallel uploads with same logical key | DB/store constraints | Clear winner/behavior |
| F32 | Expired presigned URL | S3-compatible/provider | Request rejected |
| F33 | Finalize with missing object | API + storage | Never `AVAILABLE` |
| F34 | Finalize object with wrong size/checksum | API + storage | Rejected/quarantined |
| F35 | S3 multipart missing part | Storage API | DB not finalized |
| F36 | Multipart complete times out after success | Storage + DB | Reconciled by `uploadId` |
| F37 | Full file GET | HTTP download | Exact body and headers |
| F38 | Byte-range GET | HTTP range | 206/416 per contract |
| F39 | Object deleted out-of-band | Download/reconcile | Never returns fake 200 |
| F40 | Retried delete | Storage + metadata | Idempotent/tombstone accurate |
| F41 | ZIP entry `../` | Archive parser | Never writes outside extraction root |
| F42 | Tiny compressed archive, huge expanded size | Format parser | Resource limits trigger |
| F43 | Malware scan job delivered twice | Messaging/idempotency | Single terminal transition |
| F44 | 4 CI workers upload same filename | Isolation | Separate opaque keys/tenants; no conflict |
| F45 | Context cached after container stop | Spring TestContext | Never hits dead endpoint |
| F46 | Proxy body size limit | Deployment/network | 413/policy accurate |
| F47 | Browser direct upload CORS | Gateway/S3 config | Matching origins/methods/headers |
| F48 | Presigned URL misused across tenants | Session auth/security | Capability never issued without permission |

**You do not need all 48 cases on a deployment sandbox.** F01–F20 cover core validation/integrity; F21–F36 cover storage failures/transactions; F37–F43 cover downloads and scanning; F44–F48 focus on CI/deployment operations. Rules requiring only validation belong in test slices, while cross-boundary tests use PostgreSQL + object-store containers.

## 26. Test Data Fixtures: Valid Formats and Adversarial Inputs

Fixtures should be **representative**, **verifiable byte-for-byte**, and **free of sensitive data**.

### 26.1. Recommended Fixture Groups

| Group | Fixture | Purpose |
|---|---|---|
| Tiny valid PNG | Small decoder-verified image | Happy path, binary checksum |
| Tiny valid JPEG | Image with minimal EXIF | Format detection/metadata |
| Valid PDF | Small parseable PDF | PDF accept/download |
| UTF-8 text | Contains Vietnamese and Unicode chars | Encoding/checksum |
| Arbitrary bytes | NUL/`0xFF`/CRLF | Never treat binary as text |
| Truncated PNG/PDF | Valid header, truncated body | Full parse/size integrity |
| HTML disguised as PNG | PNG part MIME, HTML bytes | MIME sniffing/allowlist |
| ZIP with traversal entry | Entry `../out.txt` | Path sandboxing |
| Bounded compression expansion | Test-controlled small→moderate zip | Expanded size cap |
| Exact max-size bytes | Byte count right at limit | Quota/413 handling |
| Empty file | Zero bytes | Zero-length policy |
| Unusual filename | Unicode/quotes/control chars | Metadata/header sanitization |
| Duplicate upload bytes | Identical bytes/key | Idempotency |
| Two equal-length byte arrays | Variants A/B with different bytes | Digest catches equal-length corruption |

### 26.2. Hash Fixtures Right Inside the Test

```java
static String sha256Hex(byte[] bytes) {
    try {
        MessageDigest digest =
            MessageDigest.getInstance("SHA-256");
        return HexFormat.of()
            .formatHex(digest.digest(bytes));
    } catch (NoSuchAlgorithmException e) {
        throw new IllegalStateException(
            "SHA-256 unavailable", e
        );
    }
}
```

Never just copy expected digests from documentation if fixture bytes might change. For regression checks aiming to **detect accidental fixture edits**, keep a precomputed golden checksum reviewed in code; still, integration tests must hash bytes **downloaded from storage** rather than hashing the fixture against itself twice and calling the pipeline tested.

### 26.3. Never Use Real Uncontrolled Malware

To test scanner contracts, use a scanner stub returning `UNSAFE` or engine-approved benign test signatures. Never generate live malware payloads, never store real customer documents in test repos/buckets, and never build resource bombs that exhaust shared CI. For archive parsers, test traversal with harmless entry names and assert nothing appears outside the temp root.

## 27. Concurrency, Versions, and Race Conditions

Two clients can act on the same logical file or upload session concurrently:

```mermaid
sequenceDiagram
    participant C1 as Client A
    participant C2 as Client B
    participant API as Files API
    participant DB as PostgreSQL
    participant STORE as Object Store
    C1->>API: Upload(file F, expectedVersion=4)
    C2->>API: Upload(file F, expectedVersion=4)
    API->>DB: Compare-and-swap version 4
    DB-->>API: One writer wins
    API->>STORE: Write immutable object V5
    Note over API,STORE: Winner's content bound to V5
    API-->>C1: Success or conflict per winner
    API-->>C2: Conflict or success per winner
```

This diagram is conceptual: real designs often upload the object **before** DB CAS, meaning the loser needs orphan cleanup. A DB CAS never automatically stops another writer from uploading bytes to a shared mutable key. Safe designs use **immutable keys per attempt** and commit a pointer to the winner's key.

### 27.1. Testing Two Writers Sharing an Expected Version

1. Seed file metadata at version 4 and object V4.
2. Start two threads/calls with the same expected version.
3. Have each writer send distinct bytes under its own opaque storage key.
4. Wait for both to finish with a timeout.
5. Per policy, one succeeds and the other gets `409 Conflict` (or two versions under an append-only contract).
6. Query the final DB pointer/version; GET that exact object and verify SHA.
7. Clean up the loser's staged object per policy.
8. Keep object V4 intact until read/cross-version retention policies permit deletion.

Use `CountDownLatch`/barriers or test failpoints to align the race window; never rely on fixed sleeps and guess the winner. If the service includes automatic retries, assert invariants (no byte/metadata mismatch) instead of forcing specific thread scheduling.

### 27.2. Idempotency and Concurrency Are Different Problems

Idempotency key `K` ensures two requests for **the same logical upload** produce one result; version CAS ensures two **distinct update intents** do not overwrite each other. Test both.

Multiple clients uploading the same **filename** are not necessarily in conflict because display names are not storage identities. A system allowing multiple attachments named `invoice.pdf` needs distinct keys and file IDs; never enforce a unique constraint on filename as a business key unless the product requires it.

## 28. Where Does Filesystem Storage Testing Differ from Object Storage?

When storing files on a local filesystem or NFS, additional boundaries apply:

- Atomic rename of temporary files to final locations on the same filesystem when supported.
- `fsync`/durability and crash consistency per filesystem/deployment requirements.
- File permissions, ownership, symlink traversal, and directory traversal.
- Filename collisions, Windows/Linux case sensitivity, and Unicode normalization.
- Volume mounts, container ephemeral storage, and storage quotas.
- Shared filesystem/NFS consistency across multiple app instances.
- Temporary file cleanup after JVM crashes.
- Virus scanner/thumbnail worker read/write file permissions.

Unsafe example:

```java
Path path = root.resolve(originalFilename);
Files.write(path, bytes);
```

Safer key-generation example:

```java
Path target = root.resolve(
    UUID.randomUUID().toString() + ".bin"
).normalize();

if (!target.startsWith(root.normalize())) {
    throw new SecurityException("Path escapes root");
}
```

**Warning:** `normalize()`/`startsWith()` alone does not fully prevent symlink/TOCTOU escapes when directories are modifiable by attackers. Under high-risk threat models, use secure directory streams/open flags, tight filesystem permissions, dedicated temp roots, and atomic operations; never assume path-prefix checks suffice across all platforms. Test on the deployment's actual filesystem/container when this is a critical risk.

## 29. Observing Upload/Download Integrity in Operations

### 29.1. Essential Metrics

| Metric | Meaning |
|---|---|
| `uploads_started_total` | How many requests started |
| `uploads_completed_total` | How many files reached `AVAILABLE` |
| `uploads_rejected_total` | Rejected by validation/security reason |
| `uploads_failed_total` | Network/storage/DB errors |
| `checksum_mismatch_total` | Byte integrity failures |
| `content_type_mismatch_total` | Declared vs. detected type policy failures |
| `files_pending_scan_count` | Files awaiting download clearance |
| `oldest_pending_upload_age` | Stuck upload sessions |
| `orphan_objects_detected_total` | Objects lacking valid DB records |
| `orphan_cleanup_failed_total` | Incomplete reconciliation |
| `storage_put_latency_seconds` | Storage write latency |
| `storage_get_latency_seconds` | Read latency |
| `upload_bytes_total` | Volume and quotas |
| `storage_5xx_total` | Provider/network failures |
| `download_forbidden_total` | Authorization denials |
| `idempotency_conflict_total` | Same key with differing payloads |
| `scan_quarantined_total` | Unsafe files flagged by scanner |

Never attach raw `fileId`, `originalFilename`, user email, or object keys as high-cardinality metric labels. Use trace/correlation IDs in structured logs with retention and redaction; never log raw Bearer tokens, presigned URLs, storage credentials, or sensitive file bytes.

### 29.2. On Failure, Log Which Boundaries Were Crossed

A diagnostic record should capture policy-safe `uploadId`/`fileId`, sanitized tenant ID, request content-type, detected type, computed size, storage operation, DB state, lifecycle status, checksum mismatch flag, and error category. Avoid logging full original filenames if they contain PII, and never dump multipart binaries into logs.

Categories:

- `VALIDATION_REJECTED`: rejected before persistence.
- `STORAGE_FAILED_BEFORE_PERSIST`: failed before write.
- `STORAGE_OUTCOME_UNKNOWN`: timeout requiring reconciliation.
- `DB_COMMIT_FAILED_AFTER_PUT`: orphan candidate.
- `SCAN_PENDING/QUARANTINED`: not yet downloadable.
- `CHECKSUM_MISMATCH`: quarantine/repair and investigate.
- `DOWNLOAD_FORBIDDEN`: unauthorized; zero object content leaked.

## 30. Parallel CI: Ownership of Buckets, Objects, and Database Rows

Under parallel workers, scope every resource:

| Resource | Recommended Ownership | Avoid |
|---|---|---|
| `fileId`/`uploadId` | UUID per invocation | Fixed file IDs |
| Tenant/user fixture | Dedicated tenant per scenario | Reusing production identities |
| Storage bucket | Dedicated container/test class or dedicated bucket | Deleting a shared bucket |
| Object key | Run/worker/invocation prefix + UUID | Raw original filenames |
| PostgreSQL file rows | Invocation-scoped `fileId`/tenant | Full-table `DELETE FROM stored_files` |
| Scan request/event | `fileId` + object version/digest | Applying scan verdict to wrong version |
| Idempotency key | Reused only within same logical retry | Sharing one key across all workers |
| Local temp directory | Per-invocation directory | Shared paths where cleanups collide |
| Presigned upload session | Short TTL + owner | Shared URLs/capabilities |
| Storage emulator port | Dynamic mapped port | Hardcoding 4566 across workers |
| Spring TestContext | Aligned with backend container lifetime | Cached client hitting closed port |
| Reconciler/thumbnail worker | Test-owned with explicit stop signal | Writing objects after cleanup |

### 30.1. Clean Up Only After Async Writers Stop

A test might delete a DB row/object right after an API call while a scan/thumbnail worker is still running, causing the worker to recreate metadata or derivative files after cleanup. Safe order:

1. Wait for expected terminal state or capture failure.
2. Stop/await test-owned async workers, outbox relays, scanner pollers, and downloads.
3. Delete rows, objects, and temp files by owner.
4. For versioned buckets, clean up versions per policy.
5. Reset fault hooks, test registries, and job queues.
6. Never delete another worker's data.

Running dedicated containers per suite can make teardown simpler than scrubbing a shared bucket, provided no cached Spring clients keep calling stopped containers.

### 30.2. Test Context Caching and Container Lifetimes

Static `@Container` fields managed by JUnit extensions generally have class scope; Spring TestContext may cache an `ApplicationContext` longer. If class B reuses class A's context after class A's PostgreSQL or LocalStack stopped, `Connection refused` breaks the suite. Synchronize container and context lifecycles cleanly rather than blindly sprinkling `@DirtiesContext` and assuming background resources closed.

### 30.3. Do Not Require Real Cloud for Every Test

Fast validation and header-normalization tests do not need LocalStack. Full-stack integration tests can use PostgreSQL + LocalStack/MinIO. Reserve a small set of deployment smoke tests for real AWS/S3 sandboxes—testing real TLS, IAM, presigned URLs, and CORS against test-owned buckets with authorized cleanup. Never run fault injection or destructive deletes on production or unowned shared buckets.

## 31. Boundary-Based Upload/Download Failure Troubleshooting Table

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `MockMvc` passes, real HTTP client gets 413 | Gateway/Servlet request limit | Test `RANDOM_PORT` + proxy |
| Client declares PNG, HTML gets stored | Trusting part `Content-Type` | Inspect detected MIME and bytes |
| PNG signature valid yet parsing fails | Truncated or polyglot payload | Full parser / safe decoder |
| Vietnamese filename mangled | Unicode/header encoding | Multipart → DB → download |
| `../../name` produces bad key | Raw filename used as key/path | Opaque key generation |
| DB SHA matches, object bytes differ | Stream truncation/overwrite | S3 GET + SHA-256 + version |
| S3 ETag differs from MD5 | Multipart/encryption/provider | Never treat ETag as checksum |
| DB says `AVAILABLE` yet object 404 | Dual-write failure | State machine / reconcile |
| Object exists without DB row | S3 PUT succeeded, DB commit failed | Orphan detection |
| `PENDING_SCAN` still downloadable | Missing state gate | Download authorization |
| V2 marked `SAFE` using V1 verdict | Missing object version guard | CAS on `fileId`/version/digest |
| 403 yet storage still received file | AuthZ ran after side effect | Authorization ordering |
| Other tenant downloads file | Query lacks tenant scope | IDOR regression test |
| Presigned complete without PUT | Trusting client complete request | Server HEAD/GET verification |
| Upload timeout creates two file IDs | Missing idempotency contract | DB uniqueness / request fingerprint |
| Same key yet altered bytes accepted | Fingerprint unchecked | Conflict branch |
| Two uploads corrupt shared metadata | Mutable storage key | Immutable keys + CAS |
| Deleted file still downloadable | Tombstone/CDN/storage version | State/version/cache checks |
| Passes alone, `Connection refused` in suite | Spring context reused stopped container | Context/container lifecycle |
| File reappears after cleanup | Async scanner/thumbnail still running | Stop workers before cleanup |
| Small ZIP causes heap exhaustion | Unbounded expanded bytes | Parser sandbox/quotas |
| Browser executes unwanted HTML | Missing `attachment`/`nosniff` | Response headers policy |

### 31.1. Practical Investigation Sequence

1. Identify the upload path: HTTP multipart via backend, direct presigned PUT, or S3 multipart.
2. Record request ID, `fileId`/`uploadId`, authenticated tenant, declared MIME, and actual body size.
3. Check parsing, filename normalization, MIME detector, full-format validation, and size policy.
4. Trace streamed byte counts, computed SHA-256, cancellations, and stream closure.
5. Inspect object storage `HEAD`/`GET`, bucket/key/version, and checksum of downloaded bytes.
6. Query committed PostgreSQL metadata and lifecycle status.
7. Check scan verdicts, outbox, thumbnail jobs, and which object version they processed.
8. If CI-only, check bucket ownership, container port mappings, cached contexts, and async cleanup.
9. Add a regression test at the narrowest appropriate layer; add full integration if the bug spans two systems.

Never "fix" "201 yet wrong object bytes" by relaxing HTTP assertions or raising timeouts.

## 32. Practical Exercise: Invoice Attachment API

**Context:** Checkout lets users upload PDF/PNG/JPEG up to 10 MiB. The API authenticates the tenant, stores private objects in an S3-compatible store, tracks metadata in PostgreSQL, and emits `FileUploaded` to an outbox. Scanning runs asynchronously; only after the scanner returns `SAFE` for **the exact object version** may users in the same tenant download it.

### 32.1. Given–When–Then

```text
Given:
  PostgreSQL Testcontainers and LocalStack are running.
  Migrations created stored_files + outbox.
  Tenant T and principal P have upload permission.
  PNG fixture B has actual size N, SHA-256 H.
  Unique file/upload IDs for this invocation.
  Fake scanner will return SAFE for object version V.

When:
  P POSTs multipart(file=B, declared=image/png,
                    filename="Ảnh hóa đơn.png").
  API stores object B, DB metadata, and PENDING_SCAN.
  Scanner processes exact fileId/version V.
  API transitions status to AVAILABLE.
  P GETs /files/{fileId}.

Then:
  DB size=N, sha256=H, content type=image/png.
  S3 GET returns B byte-for-byte.
  HTTP download returns exact B + safe headers.
  One logical file, one FileUploaded event.
  Users in other tenants cannot read it.
```

### 32.2. Extended Practical Exercises

**Exercise 1:** Declared PNG yet HTML bytes: reject before public storage; assert never `AVAILABLE`.

**Exercise 2:** Filename `../../x.pdf` and CR/LF: server uses an opaque key, and response headers suffer no injection.

**Exercise 3:** Stream truncated mid-transfer: partial checksum/size is never recorded as complete; staging is cleaned up.

**Exercise 4:** `PutObject` succeeds yet DB `COMMIT` fails: orphan cleanup/reconciliation runs without deleting other objects.

**Exercise 5:** V1 scan verdict arrives after V2 replaces it: V2 is never mistakenly marked `AVAILABLE`.

**Exercise 6:** Retried upload with same idempotency key and bytes: single file ID; same key with different bytes conflicts.

**Exercise 7:** Direct presigned upload complete called when object is missing or checksum differs: never finalizes.

**Exercise 8:** Two concurrent writers sharing an expected version: one winner or valid versioned outcome per contract; DB digest always matches the pointed object.

**Exercise 9:** Valid upload, yet tenant B user GETs tenant A's file: `403`/`404`, zero leaked bytes or metadata.

**Exercise 10:** ZIP entry path traversal and bounded expanded size: writes nothing outside root, no exhaustion.

### 32.3. Self-Assessment Questions

1. Why does `Content-Type: image/png` not prove the payload is a PNG?
2. When can `getOriginalFilename()` lead to path traversal or header injection?
3. Distinguish declared MIME, detected MIME, and validated file type.
4. Are magic bytes enough to prove a file is safe from malware?
5. What does SHA-256 verify, and what does it **not** verify?
6. Why does hashing bytes before PUT differ from proving the stored bytes persisted intact?
7. Why is S3 ETag not guaranteed to be the whole file's SHA-256 or MD5?
8. Does `HEAD Object` returning `Content-Type` mean S3 parsed the file format?
9. Is client `Content-Length` enough to stop a chunked stream exceeding quota?
10. How do HTTP multipart forms and S3 multipart uploads differ?
11. With direct presigned uploads, why must the API run a finalize and verification step?
12. Can another user use a presigned URL while it remains valid?
13. Does Spring `@Transactional` roll back `PutObject`?
14. If a scanner reports V1's verdict after V2 was uploaded, what must be checked?
15. Should a `PENDING_SCAN` file be publicly downloadable immediately?
16. Why can the same `Idempotency-Key` with different bytes not simply return the old result?
17. Should identical filenames across two tenants generate identical storage keys?
18. How do you verify byte-for-byte integrity from upload request through download?
19. Is `MockMvc` sufficient to test proxy/nginx body-size limits?
20. Why must cleanup wait for async scan/thumbnail workers to stop?
21. How does object versioning change `DELETE` semantics compared to unversioned buckets?
22. Can a Range GET for bytes 100–199 be verified against the whole object's SHA-256?
23. If a test stores an object into LocalStack successfully, has it verified production AWS IAM policies?
24. When DB metadata is wrong yet object bytes are right, can the upload be considered consistent?

## 33. Pre-CI Enablement Checklist

- [ ] Client filenames, MIME, sizes, and checksums are all treated as untrusted inputs.
- [ ] HTTP multipart request `Content-Type` is distinguished from file-part `Content-Type`.
- [ ] Storage keys are opaque; raw filenames are never concatenated into paths.
- [ ] Filenames are normalized/sanitized/escaped for database, responses, and logs.
- [ ] Detected MIME/format validation inspects real bytes rather than extensions/magic bytes alone.
- [ ] Size limits enforce actual bytes and expanded archive/image resource bounds.
- [ ] Tests cover empty, truncated, spoofed, Unicode, path-traversal, and exact-size boundaries.
- [ ] SHA-256 is computed over exact bytes and re-verified on object GET.
- [ ] Neither ETag nor VersionId is used as SHA-256 without an explicit contract.
- [ ] Tests verify both `HEAD` metadata and `GET` content bytes.
- [ ] PostgreSQL records store owner/tenant, key/version, content type, size, digest, and lifecycle status.
- [ ] Status `AVAILABLE` occurs only after required validation/scanning.
- [ ] Downloads check tenant/ACL and status before reading bytes.
- [ ] Downloads return safe `Content-Type`, `Content-Disposition`, and `nosniff`.
- [ ] Range downloads have dedicated tests if supported.
- [ ] Presigned URLs enforce tight scope/key/TTL/signed headers; capabilities are never logged.
- [ ] Direct upload finalization verifies the real storage object rather than trusting client callbacks.
- [ ] Incomplete/failed S3 multipart sessions are aborted/reconciled.
- [ ] Upload retries enforce idempotency and payload fingerprints per business contract.
- [ ] Concurrent uploads/updates enforce immutable keys/versions/CAS or conflict policies.
- [ ] DB/S3 dual-write failures have orphan cleanup and state reconciliation.
- [ ] Stream failures never produce `AVAILABLE` files with partial bytes.
- [ ] Scanner/thumbnail jobs are idempotent and check exact object versions.
- [ ] Retried events never duplicate external side effects.
- [ ] Core tests run against real PostgreSQL and S3-compatible Testcontainers.
- [ ] Network/gateway/parser limits have dedicated HTTP tests where in scope.
- [ ] JUnit tests never use `@Transactional` to fake DB commit evidence.
- [ ] Context caching and container lifecycles stay compatible across the full suite.
- [ ] Byte/digest/metadata fixtures are deterministic and never use real user files.
- [ ] Test-owned buckets, object keys, DB rows, temp directories, and tenants are cleanly namespaced.
- [ ] Never wipe shared buckets or truncate DB tables used by parallel CI workers.
- [ ] Stop background writers/relays/scanners before cleanup.
- [ ] Never log raw file bytes, tokens, presigned URLs, secrets, or PII.
- [ ] Async waits enforce finite deadlines instead of fixed `Thread.sleep`.
- [ ] Reports state exact coverage boundaries: `MockMvc`, HTTP network, PostgreSQL, object store, scanner, or AWS sandbox.
- [ ] Suite runs independently, repeatably, and in parallel without order dependencies.

## Conclusion

**Metadata, content types, and checksums carry value only when bound to the right bytes, the right object version, and authorized principals.** Part `Content-Type` and filenames are client claims; magic bytes aid classification yet do not replace format validation or malware scanning; ETag is not SHA-256 by default; and an HTTP success status proves neither database nor object-store consistency.

A resilient upload strategy relies on opaque storage keys, actual byte limits, digests computed at trusted boundaries, lifecycle-driven metadata, post-upload object verification, and download verification per contract. Because PostgreSQL and object storage do not share transactions, systems need idempotency, object versioning, failure handling, and orphan reconciliation; scan and thumbnail jobs must also bind strictly to exact file versions.

In **integration tests**, use **JUnit, Spring TestContext, PostgreSQL Testcontainers, and S3-compatible LocalStack/MinIO** to send real binary fixtures, check declared vs. detected MIME, compute SHA-256, GET back exact bytes, and assert committed metadata. When APIs, storage, databases, and scanners are verified at their real boundaries with test-owned fixtures in CI, your suite catches content corruption, metadata drift, and access leaks without breaking parallel workers.
