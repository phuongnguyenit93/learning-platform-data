# Separating Storage Keys from User Filenames

## 1. Why Should Filenames Never Be Used as Storage Keys?

When a user uploads a file, the multipart request typically carries a client-supplied filename such as `invoice.pdf`, `avatar.png`, or `../../config/application.yml`. While useful for display, this filename is untrusted input. Clients can alter filenames freely, inject path separators, send duplicate names, use deceptive Unicode, supply misleading extensions, or pass extremely long strings.

Using the raw filename directly as a storage path or object key exposes the application to:

- **Path traversal:** filenames containing `../`, `..\\`, or encoded variants escaping the intended directory.
- **Overwrites/collisions:** two users upload `report.pdf`; the second overwrites the first or gets served in its place.
- **Cross-tenant collisions:** Tenants A and B upload the same filename while the storage namespace fails to isolate tenants.
- **Name confusion:** Unicode normalization, control characters, trailing dots, Windows device names, or double extensions causing systems and operators to interpret names differently.
- **Unsafe content handling:** client-chosen extensions causing applications or browsers to guess the wrong content type.
- **Information disclosure:** paths containing customer names, contract numbers, or sensitive details leaking into logs, URLs, and error messages.

A secure design separates two distinct concepts:

- **Original filename:** the user-supplied name, used strictly as metadata for display or download filename suggestions after safe handling.
- **Storage key:** a unique, server-generated internal identifier independent of the filename, used to store, read, delete, and manage objects.

For example, a user uploads `Bao cao thang 11.pdf`. The server generates storage key `uploads/7f/7f3a...c91d` and records the mapping in the database. On download, the application looks up metadata and returns the friendly name `Bao cao thang 11.pdf` via `Content-Disposition`. The display name never dictates the physical location of the file.

## 2. Distinguishing Filename, Storage Key, and File ID

Systems should clearly separate at least three values:

| Value | Creator | Purpose | Safe to Use as Storage Path? |
|---|---|---|---|
| Original filename | Client/user | Original name supplied in multipart metadata. | No. |
| Storage key | Server or storage service | Locates the object/file in filesystem or object storage. | Yes, once generated and controlled by the server. |
| File ID | Server | Identifies the business/API record, typically a UUID or opaque ID. | Not necessarily; look up metadata to obtain the storage key. |

Example metadata record:

```json
{
  "fileId": "4f8e2f17-2b8a-4e50-9a9b-23e8a4c9c9a1",
  "tenantId": "tenant-42",
  "storageKey": "objects/7f/7f3a2b1c-9f4a-4a6a-8d17-7b31a7c3c91d",
  "originalFilename": "Bao cao thang 11.pdf",
  "mediaType": "application/pdf",
  "size": 248120,
  "status": "AVAILABLE"
}
```

Public APIs typically return only `fileId` or a download endpoint rather than exposing internal storage keys. A storage key is not a credential and does not replace authorization. Even when keys are hard to guess, the server must still verify that the user/tenant is authorized to read that file.

## 3. Generating Storage Keys Server-Side

Storage keys must be generated from a secure random source or a unique ID mechanism provided by the storage service. Never build keys by concatenating filenames, emails, usernames, predictable timestamps, or sensitive business IDs.

Common options:

- UUID v4 or random identifiers with sufficient entropy.
- 128 bits or more from a cryptographically secure random generator.
- Object storage-generated IDs, provided the storage API guarantees uniqueness and the application manages the mapping.
- Server-generated partition prefixes (such as shards or verified internal tenant IDs) combined with a random suffix.

Example key layout:

```text
objects/7f/7f3a2b1c-9f4a-4a6a-8d17-7b31a7c3c91d
```

The `7f` prefix can be derived from the leading characters of the random ID to distribute objects across directories. It contains no filename data. In object storage, flat keys or partitioned prefixes can be used depending on bucket organization and lifecycle rules.

Never rely on storage keys as an access control mechanism. Random UUIDs reduce guessability, but leaked URLs/keys can still be abused if buckets are public or endpoints lack authorization. Keep buckets private; enforce API authorization before returning files or issuing signed URLs.

## 4. Storing Metadata Mappings in the Database

The database holds business metadata and maps file IDs to storage keys. Example schema:

```sql
CREATE TABLE stored_file (
    file_id             UUID PRIMARY KEY,
    tenant_id           UUID NOT NULL,
    owner_id            UUID NOT NULL,
    storage_provider    VARCHAR(30) NOT NULL,
    storage_bucket      VARCHAR(120),
    storage_key         VARCHAR(500) NOT NULL,
    original_filename   VARCHAR(255) NOT NULL,
    detected_media_type VARCHAR(120) NOT NULL,
    declared_media_type VARCHAR(120),
    byte_size           BIGINT NOT NULL,
    sha256              CHAR(64) NOT NULL,
    status              VARCHAR(24) NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at          TIMESTAMPTZ,
    CONSTRAINT uq_storage_object
        UNIQUE (storage_provider, storage_bucket, storage_key)
);
```

`tenant_id` and `owner_id` support authorization and auditing. `original_filename` is untrusted display metadata that has been bounded/normalized; `declared_media_type` is the client-claimed value; `detected_media_type` is the server-determined type from actual content. Never use declared MIME types or extensions as proof of file safety.

The unique constraint guarantees the same storage key cannot map to multiple records within a provider/bucket. In multi-tenant deployments, enforce tenant isolation in queries and policies; having a `tenant_id` column alone does not protect data if a query omits the filter.

## 5. Preventing Path Traversal and Filesystem Abuse

The strongest defense is never placing the original filename into filesystem paths. The server generates storage keys using characters and structures it controls exclusively.

Unsafe example:

```java
// Never use client-supplied filenames as paths.
Path target = uploadRoot.resolve(file.getOriginalFilename());
file.transferTo(target);
```

A filename like `../../application.yml` can write files outside the upload directory if proper controls are missing. Merely stripping `../` via regex can easily miss alternative separators, encodings, or OS path normalization quirks.

Example generating a random key and writing a new file:

```java
String storageKey = UUID.randomUUID().toString();
Path root = uploadRoot.toAbsolutePath().normalize();
Path target = root.resolve(storageKey).normalize();

if (!target.startsWith(root)) {
    throw new SecurityException("Invalid storage path");
}

try (InputStream input = multipartFile.getInputStream()) {
    Files.copy(input, target); // Does not overwrite existing files.
}
```

Because `storageKey` is server-generated as a UUID, it contains no separators. Checking `startsWith(root)` serves as defense-in-depth to ensure the path stays under root; compare `Path` components rather than string prefixes. `Files.copy` fails by default if the target already exists, preventing silent overwrites.

Production systems also require:

- Creating upload directories with minimal filesystem permissions; only the necessary process may write.
- Never placing upload directories inside the web root or code execution directories.
- Protecting the root directory against symlinks or mount changes by untrusted users.
- Using `CREATE_NEW` or equivalent atomic semantics to avoid file creation races.
- Enforcing file count, capacity, duration, and total quota limits.
- Never accepting storage keys directly from requests; look up server-managed metadata records instead.

If migrating legacy imports that rely on user-supplied paths, migrate them to generated keys; do not preserve filename-based paths purely for compatibility.

## 6. Filenames Still Require Safe Handling

Separating storage keys does not mean original filenames can be stored and displayed arbitrarily. Filenames can still break logs, UIs, headers, or operational tooling.

When receiving filenames:

- Limit length in bytes/characters and reject empty values if business rules require a name.
- Strip or replace control characters, NUL, CR/LF, and characters invalid for display contexts.
- Handle `/` and `\\` separators; if only a basename is needed for display, strip client-supplied directory components without ever using that basename as a storage key.
- Normalize Unicode consistently for search/comparison while preserving original display metadata if required by business rules.
- Avoid OS device/reserved names when exporting to filesystems, such as `CON`, `NUL`, `COM1` on Windows.
- Handle trailing dots or spaces according to target filesystem behavior.
- Prohibit CR/LF in filenames to prevent header injection in `Content-Disposition`.
- Encode appropriately for the output context when rendering in HTML, JSON, logs, or HTTP headers.

Do not try to make a filename "safe as a path" using a catch-all regex. The filename is metadata; the storage key is generated independently.

## 7. Extensions, MIME Types, and File Content

A filename ending in `.pdf` may actually contain HTML, an executable, or another format. The client-sent `Content-Type` header can also be forged. Therefore:

1. Maintain a business-driven file type allowlist rather than permitting every format storage can hold.
2. Check extensions as an additional signal, never as sole proof.
3. Detect formats using magic bytes/content signatures via appropriate libraries.
4. Parse/scan files in isolated environments when formats are complex or require content extraction.
5. Limit decompressed size, entry count, archive depth, and processing time to prevent archive/decompression bombs.
6. Track states such as `QUARANTINED`, `SCANNING`, `AVAILABLE`, or `REJECTED`; forbid downloads prior to inspection completion where required.

Storage keys do not need extensions. Content can be stored under opaque keys while keeping `detected_media_type` in metadata. On download, the server sets `Content-Type` from verified types and policies. For untrusted files, consider `Content-Disposition: attachment` and `X-Content-Type-Options: nosniff`; never serve arbitrary HTML/SVG inline on origins holding sensitive cookies.

## 8. Safe Upload Example with Spring Boot

The service example below generates random storage keys, stores files in a private area, and returns metadata. It illustrates key/path separation; production systems must add streaming byte limits, signature detection, malware scanning, transactions/outbox, and storage/database error handling.

```java
@Service
public class FileStorageService {
    private final Path uploadRoot;
    private final StoredFileRepository repository;

    public FileStorageService(
            @Value("${app.upload-root}") Path uploadRoot,
            StoredFileRepository repository) {
        this.uploadRoot = uploadRoot.toAbsolutePath().normalize();
        this.repository = repository;
    }

    public StoredFileMetadata store(
            MultipartFile file,
            UUID tenantId,
            UUID ownerId) throws IOException {

        String originalName = safeDisplayFilename(file.getOriginalFilename());
        String storageKey = UUID.randomUUID().toString();
        Path target = uploadRoot.resolve(storageKey).normalize();

        if (!target.startsWith(uploadRoot)) {
            throw new SecurityException("Storage path escaped upload root");
        }

        Files.createDirectories(uploadRoot);
        try (InputStream input = file.getInputStream()) {
            Files.copy(input, target); // Fails if target already exists.
        }

        try {
            String detectedType = detectMediaType(target);
            long size = Files.size(target);
            StoredFile record = new StoredFile(
                UUID.randomUUID(), tenantId, ownerId,
                storageKey, originalName, detectedType, size,
                "QUARANTINED"
            );
            repository.save(record);
            return StoredFileMetadata.from(record);
        } catch (RuntimeException | IOException ex) {
            Files.deleteIfExists(target);
            throw ex;
        }
    }
}
```

`safeDisplayFilename` and `detectMediaType` must be implemented using proper libraries and policies rather than ad-hoc regex parsers. Production implementations must also handle database save failures after object creation, process crashes mid-flight, and concurrent multi-instance processing. Maintain temporary upload states, background reconciliation for orphaned objects, and transactions/outbox for downstream steps.

Never trust `tenantId` or `ownerId` from multipart form fields. Derive both from verified principal/tenant contexts and policies. If a file is uploaded on behalf of another user, verify explicit delegation.

## 9. Storing Files in Object Storage

With S3-compatible or cloud object storage, keys must also be server-generated. Example:

```text
bucket: private-uploads
key: objects/7f/7f3a2b1c-9f4a-4a6a-8d17-7b31a7c3c91d
```

Principles:

- Keep buckets/containers private; never enable public-read merely for download convenience.
- Use least-privilege IAM/workload identities scoped by bucket/prefix and operation.
- Never allow clients to arbitrarily pick buckets, accounts, prefixes, or object keys.
- When using direct browser uploads via pre-signed URLs, have the server generate the key upfront, constrain method, object, content length/type where supported, and keep TTLs short.
- Do not treat pre-signed URLs as durable authorization; URLs are bearer capabilities usable by anyone holding them before expiry.
- After direct upload, the backend verifies object existence, size/checksum, and scan status before promoting to `AVAILABLE`.
- Enable encryption at rest, versioning/retention, and auditing per data requirements.
- Never embed original filenames in object keys; store them in separate metadata or return via `Content-Disposition` on download.

For multipart uploads, the storage provider's upload ID and part numbers are internal technical state. Complete the multipart upload only after verifying permissions, total size, checksum, and lifecycle state. Abort abandoned uploads on TTL to prevent storage accumulation.

## 10. Download: Use Metadata for Keys, Filename for Display

Clients should request files by `fileId`:

```http
GET /api/files/4f8e2f17-2b8a-4e50-9a9b-23e8a4c9c9a1/download
Authorization: Bearer <access-token>
```

The server performs:

1. Authenticate the principal.
2. Look up the file record by `fileId` and tenant context.
3. Verify read permission, `AVAILABLE` status, and retention/deletion state.
4. Retrieve the storage key from the internal record.
5. Read the object from the private bucket/filesystem.
6. Return the content with the verified media type and safely encoded display filename.

Example response:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="Bao-cao-thang-11.pdf"; filename*=UTF-8''Bao%20cao%20thang%2011.pdf
X-Content-Type-Options: nosniff
Cache-Control: private, no-store
```

HTTP frameworks typically provide APIs to build standard-compliant `Content-Disposition` headers; prefer those APIs over manual header string concatenation. `filename*` supports UTF-8 per RFC 5987/8187 in modern frameworks. Never emit raw filenames containing CR/LF into headers. If a display name is unsafe or overly long, generate a safe download name while preserving original metadata per policy.

Never construct filesystem paths from client-supplied `fileId` or filename values. Use `fileId` strictly to look up the record post-authorization; obtain the storage key from controlled database records. Never leak internal storage keys in error messages.

## 11. Tenant Isolation and File Authorization

Separating storage keys from filenames solves object addressing, but does not by itself prevent cross-tenant access. Every upload, list, download, replace, move, and delete operation must be bound to the verified tenant context.

- Store `tenant_id` and owner/relationship on metadata records.
- Query files by both file ID and tenant scope, such as `findByFileIdAndTenantId`.
- Enforce functional permissions and object-level authorization; users within the same tenant can have different permissions.
- Never allow clients to supply storage keys to read objects directly.
- When using per-tenant prefixes in a bucket, derive prefixes server-side from identity/policy; prefixes do not replace authorization.
- For pre-signed download URLs, verify authorization before signing, scope strictly to the object/method, and keep lifetimes short.
- Audit access to sensitive files without logging signed URLs whose query parameters contain credentials.

Example repository method:

```java
Optional<StoredFile> findByFileIdAndTenantId(
    UUID fileId,
    UUID tenantId
);
```

Avoid exposing generic `findByStorageKey` repository methods directly to controllers accepting client-sent keys. If internal services need lookup by storage key, confine it within application boundaries and check permissions before returning data.

## 12. Updating, Replacing, and Deleting Files

Do not overwrite existing objects merely because a user uploads a new file with the same filename. A new upload should receive a new storage key; metadata can link it to the same business record or mark a new version.

For replace:

- Create a new object under a new key in quarantine state.
- Validate content, checksum, media type, and update permissions.
- Atomically update metadata/business references to the new object within a transaction.
- After commit and any retention/rollback window, delete the old object per lifecycle policy.

For delete:

- Verify deletion permissions and tenant/object scope.
- Mark state `DELETING` or tombstone prior to object removal to avoid races with concurrent downloads.
- Delete the object and derived copies/thumbnails per policy.
- Record audit logs, handle retries on transient storage failures, and mark `DELETED` upon completion.
- Account for backups, versioning, replication, and legal holds; immediate hard-deletion of metadata can break reconciliation.

Never reuse deleted storage keys. Non-reuse ensures old logs, audits, and stale references never accidentally point to new content.

## 13. Synchronizing Database and Storage

Filesystems/object storage and databases typically do not share an ACID transaction. Divergent states can occur:

- Object uploaded, DB insert failed: orphaned object.
- DB record created, upload failed: metadata pointing to a missing object.
- Metadata deleted, object deletion failed: orphaned object continuing to consume storage.
- Replacement object uploaded, reference update failed: users still see the old version.

Design an explicit lifecycle:

1. Create a `PENDING` upload session/record alongside a server-generated storage key.
2. Upload bytes to a private/quarantine location.
3. Verify size/checksum/content and scan the file.
4. Transition metadata to `AVAILABLE` inside a transaction; write an outbox event for any downstream processing.
5. Run reconciliation jobs to detect expired `PENDING` records, orphaned objects, and records pointing to missing objects.
6. Delete or recover per policy with auditing and retries.

Block downloads for `PENDING`, `QUARANTINED`, or `DELETING` records. Enforce upload session TTLs and clean up abandoned multipart uploads to avoid cost accumulation.

## 14. Common Anti-Patterns

| Anti-Pattern | Risk | Remediation |
|---|---|---|
| Using `getOriginalFilename()` as path/object key | Path traversal, collisions, and overwrites. | Generate opaque storage keys server-side. |
| Stripping `../` with regex only | Misses alternative separators, encodings, Unicode, and parser quirks. | Never use filenames as paths; generate independent keys. |
| Using filename as primary key | Duplicate names and renames break references. | Use dedicated file IDs and unique constraints on storage keys. |
| Treating UUIDs as authorization | Leaked keys remain accessible if endpoints/buckets are open. | Private storage and object-level authorization. |
| Trusting client-sent extension or `Content-Type` | Malicious files masquerade as safe formats. | Inspect content, enforce allowlists, scan, and quarantine. |
| Returning raw filenames in HTTP headers | CR/LF/header injection or broken encoding. | Use `Content-Disposition` builders and standard encoding. |
| Using public buckets for download convenience | Anyone knowing the URL/key can read the file. | Private buckets, backend authorization, or short-lived signed URLs. |
| Sharing prefixes across tenants without filtered queries | Cross-tenant file leakage. | Tenant-aware metadata queries and authorization. |
| Overwriting objects on duplicate filenames | Unintended data loss or content substitution. | New keys per upload/version; update mappings atomically. |
| No reconciliation | Orphaned objects and broken metadata accumulate. | Lifecycle states, retries, and reconciliation jobs. |
| Logging signed URLs or storage keys with secrets | Capability/credential leakage. | Redact URL queries; log file IDs and request IDs appropriately. |

## 15. Testing Storage Keys and Filenames

Tests must confirm that filenames never influence storage locations, separate uploads do not overwrite one another, and authorization remains enforced.

| Test Case | Input/Action | Expected Outcome |
|---|---|---|
| Normal filename | Upload `report.pdf`. | Server generates storage key; filename lives only in metadata. |
| Path traversal | `../../secret.txt`, `..\\..\\secret.txt`. | Cannot escape storage root; key contains no client input. |
| Absolute path | `C:\\Windows\\win.ini`, `/etc/passwd`. | Does not affect storage location; never used as path. |
| Separators/encoding | `%2e%2e%2f`, Unicode separators, or encoded slashes. | Storage key remains independent; filename handled as metadata. |
| Duplicate filenames | Two users upload `report.pdf`. | Distinct storage keys; no overwrites. |
| Cross-tenant same name | Tenants A and B both upload `invoice.pdf`. | Separate records/objects; no cross-tenant reads. |
| Unicode/control chars | CR/LF, NUL, bidi controls, very long names. | Bounded/normalized for display; never corrupts logs/headers. |
| Reserved filenames | `CON`, `NUL`, trailing dots/spaces. | Causes no filesystem errors; storage keys remain valid. |
| MIME spoofing | `.pdf` with non-PDF contents. | Detected/rejected or quarantined; extension not trusted. |
| Key collision | Mock generator returning an existing key. | Create-new/unique constraint rejects; no overwrite. |
| Direct object access | Request bucket/object URL without signed permission. | Denied by private storage policy. |
| File ID enumeration | User A requests Tenant B's file ID. | Rejected/hidden per policy; storage key not disclosed. |
| Partial DB/storage failure | DB insert or object upload fails mid-flight. | No falsely `AVAILABLE` file; reconciliation cleans orphans. |
| Download filename | Filename with CR/LF, quotes, or Unicode. | `Content-Disposition` safely encoded; no header injection. |
| Replace/delete race | Concurrent download during replace/delete. | Consistent state transitions; no mismatched versions returned. |

Beyond status codes, inspect actual filesystem/object keys, object contents, database mappings, tenant permissions, created/deleted object counts, and audit logs. Collision tests should mock the generator or force duplicate keys in test environments to verify create-new behavior.

## 16. Monitoring and Operations

Track metrics:

- Upload successes/failures, byte counts, file counts, and quotas by tenant/user.
- Rejected/normalized filenames, path traversal attempts, and requests with control characters.
- Storage key collisions, unique constraint violations, and object overwrite attempts.
- Aged `PENDING`/`QUARANTINED` objects, orphaned objects, and metadata/storage mismatches.
- Malware scan failures, file type mismatches, archive expansion, and parser timeouts.
- Download denials, cross-tenant access attempts, signed URL issuance, and expirations.
- Delete/replace retries, incomplete multipart uploads, and anomalous storage costs.

Logs should include file ID, verified tenant ID, operation, storage provider, status, and request ID. Never log file contents, credentials, full signed URLs, or sensitive internal paths. Log original filenames only when strictly necessary, encoded/redacted to prevent log injection.

When object overwrites or cross-tenant access are detected, identify the file ID, storage key, tenant/owner, timestamps, and accessing consumers. Revoke active signed URLs/capabilities where possible, lock down faulty endpoints or policies, preserve audit evidence, and assess read/modified data. Never fix only metadata while neglecting object storage, caches, thumbnails, backups, or downstream replicas.

## 17. Storage Key Design Checklist

- [ ] Are storage keys generated server-side with strong random/unique IDs?
- [ ] Are original filenames excluded from filesystem paths, bucket keys, and object identifiers?
- [ ] Are file IDs and storage keys separated, with APIs exposing only necessary IDs?
- [ ] Does the database store mappings alongside tenant, owner, media type, size, checksum, and lifecycle state?
- [ ] Is there a unique constraint over storage provider/bucket/key?
- [ ] Are filesystem roots/buckets private, least-privileged, and outside the web root?
- [ ] Do uploads enforce byte/file/quota limits, content detection, quarantine, and scanning?
- [ ] Do downloads resolve storage keys from metadata after authorization succeeds?
- [ ] Does `Content-Disposition` use safely sanitized/encoded filenames?
- [ ] Are pre-signed URLs scoped to object, method, and TTL, and excluded from logs?
- [ ] Is tenant isolation enforced across list/read/replace/delete and background jobs?
- [ ] Do replace/delete use lifecycle states, avoid overwriting old keys, and include reconciliation?
- [ ] Are path traversal, collisions, Unicode, MIME spoofing, cross-tenant, and partial failures tested?
- [ ] Do metrics/alerts cover orphans, mismatches, denied access, and storage abuse?

Filenames are user-supplied data and must be used solely as display metadata after proper sanitization. Storage keys must be server-generated, unique, and independent of filenames; file IDs resolve metadata only after permission checks. This separation prevents filenames from dictating storage locations, eliminates path traversal and collisions, and enables consistent management of tenants, versions, downloads, retention, and auditing.
