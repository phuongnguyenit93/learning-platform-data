# Object Storage and Large Data

In the **Storage Models** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**, not all data belongs in small rows of relational tables. A Java application may receive product images, PDF invoices, videos, audio recordings, log files, bulk import datasets, or multi-gigabyte analytical outputs. For such payloads, **object storage** is a key model alongside transactional databases, filesystems, and other specialized stores.

Choosing object storage properly is more than "putting files in the cloud". You must define the authoritative source, design keys and metadata, cap sizes, verify integrity, enforce access control, handle connection failures and retries, synchronize with databases, and manage versions, backups, lifecycles, and costs. These choices directly affect persistence boundaries, transactions, data models, schemas, queries, indexes, and security in Java applications.

**After this lesson, learners will be able to:**

- Explain objects, buckets, keys, metadata, and versions; distinguish object storage from block storage, file storage, and database BLOBs.
- Identify suitable workloads: large files, high object counts, infrequently mutated payloads, downloads, historical archives, and asynchronous processing.
- Design streaming uploads/downloads, multipart uploads, checksums, range requests, and short-lived access URLs without loading entire files onto the Java heap.
- Combine object storage with a metadata database via stateful workflows, idempotency, and partial-failure reconciliation.
- Specify verifiable security, durability, availability, RPO/RTO, lifecycle, and cost requirements.

## 1. What Does Object Storage Store?

An **object** typically consists of three parts:

1. **Content (body):** a sequence of bytes, such as JPEG, PDF, ZIP, or Parquet data.
2. **Identifier:** a **key** inside a **bucket/container** (plus an optional version ID when versioning is enabled).
3. **Metadata:** technical attributes such as content type, byte length, last-modified timestamp, checksums, and application-defined metadata.

A system may identify an object by `bucket + key`; with versioning enabled, `bucket + key + versionId` identifies a specific version. Container naming, size limits, API operations, consistency models, and versioning support **vary by product**.

Example of an invoice image/file:

~~~text
bucket: application-documents
key: tenants/7f4a/orders/2026/11/ab/c6f9f4a7-.../original.pdf
content-type: application/pdf
size: 18,420,113 bytes
checksum: SHA-256 of the finalized content bytes
version-id: store-assigned ID (if enabled)
~~~

The key above mimics a directory hierarchy, yet in many object stores it is simply a **prefixed identifier string**. Listing by prefix does not imply full POSIX filesystem semantics. Never assume atomic directory renames, opening a file to edit bytes in the middle, appending, or local-disk-style file locking.

### 1.1. Common Operations

| Operation | Meaning | Key Points to Watch |
| --- | --- | --- |
| `PUT` / upload | Create or replace object content at a key | Enforce size caps, validate data, handle duplicate requests |
| `GET` | Retrieve object content | Enforce authorization; supports streaming or byte-range reads |
| `HEAD` | Read metadata without downloading body | Useful to verify object existence and size |
| `LIST` | List objects by bucket/prefix | Must paginate; never use as a replacement for business indexes |
| `DELETE` | Delete object or insert delete marker with versioning | Effect and recoverability depend on versioning and retention |
| Copy / compose | Create a new object from existing objects | Do not assume atomic `rename` like a filesystem |
| Multipart upload | Upload an object in multiple parts then finalize | Must complete or abort incomplete uploads; verify integrity |

APIs are typically accessed over HTTP and SDKs. An object store can be a managed cloud service or a self-hosted API-compatible system. Being "S3-compatible" does not guarantee identical endpoints, headers, semantics, or advanced features; check the exact version in use.

## 2. Comparing Object Storage with Other Models

| Model | Primary Unit of Operation | Typically Suitable For | Limitations to Evaluate |
| --- | --- | --- | --- |
| **Block storage** | Data blocks/volumes attached to a host or OS | Disks for databases, filesystems, apps needing block I/O | No built-in object catalog, HTTP API, or massive multi-client sharing |
| **File storage** | Files and directories with paths | Apps needing open, edit, rename, or filesystem semantics | Scaling, locking, sharing protocols, and management depend on solution |
| **BLOB in database** | Binary column tied to rows and transactions | Small-to-medium binary data needing constraints and atomic commits with metadata | Bloats DB size, transaction logs, backups, and I/O for large files |
| **Object storage** | Whole objects identified by key | Images, videos, documents, backups, large data files, parallel upload/download | No shared transaction with DB; limited business querying and in-place byte edits |

Object storage is not automatically faster or cheaper in every scenario. **Tiny files accessed at extreme rates**, data needing sub-millisecond random byte updates, or payloads requiring atomic commits alongside transactional rows may fit caches, databases, or file/block storage better. Conversely, large payloads, rarely mutated content, rapid growth, and network distribution are strengths of object storage.

**Principle:** choose based on *access patterns and business guarantees*, not file extensions. A 200-byte JSON payload may be a transactional record needing SQL; a multi-gigabyte JSON export should probably live in object storage.

## 3. Typical Use Cases

| Problem | Primary Data | Typical Division of Roles |
| --- | --- | --- |
| User profile avatars | JPEG/PNG/WebP | Object stores bytes; DB stores owner, status, key; CDN/cache serves reads |
| Invoices and vouchers | Transaction-finalized PDFs | Object holds immutable content; DB tracks invoice, permissions, checksum, version |
| Video/audio recordings | Large files; may need transcoding | Object stores original and derivatives; workers process asynchronously |
| Data imports | Large CSV/JSONL/Parquet | Object acts as landing zone; queue/job processes; DB stores outcomes and errors |
| Logs/archives | Time-batched files | Object handles retention; queried via suitable engines when needed |
| Backups | Snapshots, base backups, recovery logs | Object store can serve as backup target if integrity, isolation, and restore drills pass |

Never treat an object store as a **business search database**. To find "all invoices for customer X in month Y", query an indexed metadata table by `customer_id`, `created_at`, `status`, and then use the key to fetch the exact object. Never list the entire bucket and filter filenames in application code.

## 4. Designing Keys and Metadata from the Start

### 4.1. Keys Are Technical Identifiers, Not Display Names

Generate stable, unique keys containing minimal sensitive data. For example:

~~~text
tenants/{tenantId}/assets/{yyyy}/{mm}/{objectId}/original
tenants/{tenantId}/assets/{yyyy}/{mm}/{objectId}/preview
imports/{jobId}/source
exports/{jobId}/result
~~~

In these patterns, brace placeholders are server-controlled variables. A random `objectId` reduces collisions; store original filenames as sanitized metadata, **never using them directly as keys** if they may contain personal info, dangerous characters, or trigger unintended overwrites. Keys can appear in logs, URLs, and events; keep secret tokens and private emails out of them.

**Never infer authorization from knowledge of a key.** Unpredictable keys are only a secondary defense; access must rest on authentication, authorization, and bucket/object policies.

### 4.2. Technical and Business Metadata

Object stores maintain basic metadata, but applications need a **catalog table** to manage ownership, lookup, and processing state. Example PostgreSQL schema:

~~~sql
CREATE TABLE stored_object (
    object_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    request_id UUID NOT NULL,
    bucket_name TEXT NOT NULL,
    object_key TEXT NOT NULL,
    object_version TEXT,
    original_filename TEXT,
    content_type TEXT,
    byte_size BIGINT CHECK (byte_size >= 0),
    sha256_hex CHAR(64),
    status TEXT NOT NULL CHECK (
        status IN ('PENDING', 'VERIFYING', 'READY', 'REJECTED', 'DELETING')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ready_at TIMESTAMPTZ,
    UNIQUE (tenant_id, request_id),
    UNIQUE (bucket_name, object_key)
);

CREATE INDEX idx_stored_object_tenant_status_created
    ON stored_object (tenant_id, status, created_at DESC);
~~~

**Field meanings:**

- `object_id` is the internal business identifier; key is a technical location that can be migrated via controlled workflows.
- `tenant_id` anchors authorization checks and list filtering. All multi-tenant queries must bind tenant from authenticated identity.
- `request_id` identifies retried upload requests; reusing an ID with different content or purpose must be rejected.
- `byte_size`, `content_type`, and `sha256_hex` may start empty when allocated, then get verified before transitioning to `READY`.
- `object_version` is optional; when versioning is enabled, record the specific version ID to avoid accidentally serving overwritten content.
- `status` governs whether users may view/download the object. `PENDING` and `VERIFYING` do not imply content is safe.

A catalog table **holds no payload bytes**. The database uses transactions, locks, indexes, and constraints to safeguard identity, ownership, versions, and state, while the object store holds large payloads for independent streaming.

## 5. Why Decouple the Database and Object Store?

An upload flow spans two storage systems:

~~~mermaid
flowchart TB
    U["Client / Java app"] --> API["Auth API, allocate objectId"]
    API --> DB[("Metadata DB: PENDING")]
    API --> URL["Short-lived upload grant / SDK"]
    URL --> OS[("Object storage: bytes")]
    OS --> V["Worker verifies size, checksum, content type"]
    V --> SC["Security scan & policy checks"]
    SC --> DB2[("Metadata DB: READY or REJECTED")]
    DB2 --> RD["API checks authz then serves object"]
~~~

**A database and an object store do not normally share one ACID transaction.** You cannot call `INSERT metadata`, `PUT object`, and assume both always commit or roll back together. You need a **state machine**, idempotency, and reconciliation to handle partial failures.

### 5.1. Stateful Upload Workflow

1. **Initialize:** API authenticates user, checks quotas and upload permissions, accepts a stable `requestId`, and inserts a `PENDING` catalog row with a new `objectId` and `objectKey`.
2. **Grant transfer:** server uploads via SDK or issues a short-lived URL/credential scoped strictly to the exact object key. Never grant bucket-wide write credentials to clients.
3. **Transfer bytes:** client streams or uploads in parts. Track multipart state and finalize via the store's API.
4. **Verify:** server confirms object existence, byte length, trusted checksum, actual content type, ownership, and malware scan results if required.
5. **Publish:** only after passing checks, transition the row to `READY` in a database transaction. Production read paths query only `READY` objects.
6. **Recover:** a reconciler detects expired `PENDING` rows, aborted uploads, uncataloged objects, or `READY` rows missing objects, repairing or cleaning up per policy.

Example conditional publication statement:

~~~sql
UPDATE stored_object
SET status = 'READY',
    byte_size = :actual_size,
    sha256_hex = :verified_sha256,
    content_type = :verified_type,
    object_version = :confirmed_version,
    ready_at = CURRENT_TIMESTAMP
WHERE object_id = :object_id
  AND tenant_id = :tenant_id
  AND status = 'VERIFYING';
~~~

In JDBC, use `PreparedStatement` with `?` placeholders instead of `:named_parameter`. Assert the updated row count equals **1**; if 0, state already changed or the row was missing. Transition `PENDING → VERIFYING` conditionally as well, and bind verification to the **exact content version**—never verify object A and accidentally authorize downloads of an overwritten object B.

### 5.2. Partial Failure Scenarios

| Failure Point | Likely Leftover State | Handling |
| --- | --- | --- |
| `PENDING` created but client never uploads | Metadata row only | Expire request and transition/collect |
| Upload finishes but API disconnects before confirmation | Object exists; metadata stays `PENDING` | Look up by `requestId`, `HEAD`/verify object, and resume without creating duplicates |
| Updating metadata to `READY` fails | Valid object not yet published | Retry conditional update, retain audit trail, reconcile later |
| Scan flags invalid/malicious file | Temp object may still exist | Mark `REJECTED`, quarantine, and delete per policy |
| Object deleted out-of-band | Metadata still `READY` | Raise alert, block downloads, restore from version/backup if available |
| Client reuses same `requestId` with different bytes | Duplicate request ID, mismatched payload | Reject conflict; never return the prior stored result |

**Do not immediately delete any object lacking catalog metadata:** an upload or catalog commit may still be in flight, and listing semantics vary by provider. Garbage collectors need grace periods, state checks, leases where needed, logging, and idempotent deletions. If keys could be overwritten, enforce immutable keys per version or use conditional writes/versioning.

## 6. Transferring Large Data Without Exhausting the Java Heap

For an 8 GiB file, `Files.readAllBytes(path)` or `inputStream.readAllBytes()` fails badly: it attempts to buffer the entire payload in heap memory, risking `OutOfMemoryError`. Process via **bounded-buffer streams**, or use file-backed upload APIs and multipart uploads.

### 6.1. Streaming Checksum Calculation

Java 17+ example computing SHA-256 of a stabilized file:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class FileChecksum {
    public static String sha256(Path file) throws IOException {
        final MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException error) {
            throw new IllegalStateException("SHA-256 unavailable", error);
        }

        try (InputStream input = Files.newInputStream(file)) {
            byte[] buffer = new byte[64 * 1024];
            int read;
            while ((read = input.read(buffer)) != -1) {
                digest.update(buffer, 0, read);
            }
        }
        return HexFormat.of().formatHex(digest.digest());
    }
}
~~~

The buffer uses only 64 KiB regardless of multi-gigabyte file length.

### 6.2. Uploading from File via SDK

Example using **AWS SDK for Java v2** (illustrating one concrete API, not a mandatory object storage requirement):

~~~java
import java.nio.file.Path;
import software.amazon.awssdk.core.sync.RequestBody;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.PutObjectRequest;

public final class ObjectUploader {
    private final S3Client client;

    public ObjectUploader(S3Client client) {
        this.client = client;
    }

    public void uploadFile(
            String bucket, String key, Path stagedFile, String contentType) {
        PutObjectRequest request = PutObjectRequest.builder()
                .bucket(bucket)
                .key(key)
                .contentType(contentType)
                .build();
        client.putObject(request, RequestBody.fromFile(stagedFile));
    }
}
~~~

The SDK streams bytes from disk without allocating a file-sized byte array in Java. This example covers **single-request uploads within provider API limits**, omitting multipart, end-to-end checksums, idempotency, quotas, authorization, version verification, and timeouts. Production code selects upload strategies by size, retry policy, and SDK features; never assume every huge object fits a single `PutObject`.

When browsers upload directly, short-lived signed URLs (presigned URLs) avoid proxying bytes through Java servers. The server still enforces authz, assigns unique keys, limits purpose, and **verifies uploaded contents** afterward. A signed PUT URL alone does not guarantee size caps or accurate MIME types in all setups; enforce limits with appropriate policies and post-upload verification. For non-public objects, download URLs should also have short TTLs tied to user authorization.

### 6.3. Multipart Uploads and Resuming After Errors

For large files, object stores typically offer **multipart upload**:

1. Initiate an upload session and receive an `uploadId`.
2. Split data into parts within provider size/count limits.
3. Upload parts (optionally with bounded parallelism to avoid saturating network and memory).
4. Record part identifiers, status/checksums/ETags per store API requirements.
5. Complete the upload once all parts finish, or abort if abandoning.
6. Verify the assembled object before marking `READY`.

~~~mermaid
flowchart LR
    F["Large file"] --> S["Split into parts"]
    S --> P1["Part 1"]
    S --> P2["Part 2"]
    S --> PN["Part N"]
    P1 --> C["Complete multipart"]
    P2 --> C
    PN --> C
    C --> V["Verify size + checksum + version"]
    V --> D[("Catalog: READY")]
~~~

Incomplete multipart uploads consume storage and incur billing; configure policies to abort or expire stale uploads. On retries, preserve `uploadId`, part order, and session details; **never assemble an object from parts belonging to different sessions or unverified parts**.

**An ETag is not always the MD5 of raw content.** With multipart uploads, encryption, or specific configs, ETag semantics can differ. For end-to-end integrity, use the store's native checksum features and/or application-computed SHA-256 over the exact same byte sequence, clarifying whether hashes cover raw or compressed/transformed bytes.

### 6.4. Streaming Downloads and Byte Ranges

On downloads, Java must likewise avoid loading full bodies into the heap. Example using an application-defined storage interface:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

interface ObjectReader {
    InputStream open(String bucket, String key) throws IOException;
}

public final class ObjectDownloader {
    private final ObjectReader reader;

    public ObjectDownloader(ObjectReader reader) {
        this.reader = reader;
    }

    public void download(String bucket, String key, Path destination)
            throws IOException {
        try (InputStream source = reader.open(bucket, key);
             OutputStream target = Files.newOutputStream(
                     destination,
                     StandardOpenOption.CREATE_NEW,
                     StandardOpenOption.WRITE)) {
            byte[] buffer = new byte[64 * 1024];
            int size;
            while ((size = source.read(buffer)) != -1) {
                target.write(buffer, 0, size);
            }
        }
    }
}
~~~

`ObjectReader` here is an **illustrative abstraction**, not a built-in JDK API. Production code needs timeouts, size caps, byte verification, partial-file cleanup on errors, and output path validation. `destination` must be server-controlled, never constructed directly from a client-supplied filename.

For video, large PDFs, or resumable downloads, HTTP **Range requests** fetch byte slices:

~~~http
GET /assets/document HTTP/1.1
Range: bytes=0-1048575
~~~

When supported, the server can return `206 Partial Content` with `Content-Range`. Clients must verify response headers and version/ETag per the resume contract; never stitch chunks from two different object versions. Compression, encryption, CDNs, or proxies may require extra configuration for consistent range serving.

## 7. Consistency, Durability, and Write Ownership

Object storage can achieve high durability through replication or erasure coding, yet you must distinguish:

- **Durability:** do acknowledged object bytes survive a defined failure domain?
- **Availability:** can objects be accessed when a node or zone fails?
- **Consistency:** immediately after PUT/DELETE, do GET/HEAD/LIST across endpoints and regions reflect the latest state?
- **Object-level atomicity:** is replacing an object observed as an all-or-nothing content swap?
- **Multi-object transactions:** can multiple objects and DB metadata commit or roll back atomically together?

**Do not assume one universal answer across all providers.** Some services offer strong read-after-write consistency per object, while certain products or cross-region replication setups introduce lag. Read the contract and test specific operations: create, overwrite, delete, list, copy, versioning, and failover.

For writable business data, define **one authoritative source** for catalog state and prevent arbitrary concurrent overwrites to the same key. A safe pattern is an **immutable object key per version**: write new versions under new keys, then update the database reference via optimistic locking or a transaction. This simplifies caching and stops readers from downloading silently replaced content.

### 7.1. Are Multi-Object Writes Transactional?

Suppose an app generates a document and a preview image under two different keys. Never assume both objects and a DB row commit together atomically. Use explicit states:

`PENDING → UPLOADING → PROCESSING → READY`

Only transition to `READY` after all required objects exist, pass verification, and link validly. On step failure, workers retry or compensate/collect temporary objects. All steps must be **idempotent** with deadlines so records do not hang forever.

## 8. Securing Large Payloads and Upload Paths

Objects can contain PII, financial records, private images, or malware. Protect both the API and content store:

1. **Authorization:** only servers or tightly scoped credentials may mint upload URLs. On download, authorize by `tenant_id`, `object_id`, and `READY` status; never make an entire bucket public for "easier integration".
2. **Encryption:** require TLS in transit; encrypt at rest per policy; separate decryption key permissions from metadata-viewing permissions when needed.
3. **Content validation:** `Content-Type` headers and file extensions are client-declared and spoofable. Verify real file signatures, enforce decompression/zip-bomb limits, and scan for malware per risk profile before publishing.
4. **Abuse prevention:** cap total storage per user/tenant, upload rates, request counts, signed URL lifetimes, and concurrent incomplete uploads.
5. **Safe downloads:** set appropriate `Content-Disposition`, control caching of private data, and restrict executable or XSS-capable content on shared origins.
6. **Auditing:** log who uploaded, verified, and downloaded objects; never log tokens, full presigned URLs, or sensitive data.
7. **Least privilege:** preview worker accounts should only read source prefixes and write output prefixes; cleanup jobs need dedicated scoped permissions and monitoring.

When issuing download URLs to users, **authenticate at the URL-issuing API** first and restrict lifetime and scope. Anyone possessing an active signed URL can use it until expiration; keep signed URLs out of logs, referrers, and analytics trackers.

## 9. Versioning, Lifecycle, Backup, and Recovery

### 9.1. Versioning Is Not Backup

Enabling versioning preserves multiple object versions and helps recover from accidental overwrites or deletes depending on store capabilities. Yet if a compromised account deletes all versions, deletes the bucket, or a failure destroys the fault domain, **versioning alone does not replace a backup plan**.

For critical objects, verify:

- Are versioning, object lock/retention, or immutability mechanisms enabled where appropriate?
- Do backups or replication to an isolated account/location protect against accidental or malicious deletion?
- Does restore recover the **matching version**, checksum, and catalog metadata together?
- Have **RPO** (maximum acceptable data loss) and **RTO** (target recovery time) been tested across both the object store and metadata DB?
- How do personal-data deletion requests, mandatory retention, and legal holds interact across versions and replicas?

The metadata database also requires aligned backups. Restoring a full bucket while losing the `objectId → key` table leaves data unreachable. Conversely, restoring the catalog to an older timestamp after objects mutated creates dangling references. Recovery plans need **two-sided reconciliation** to a consistent point or deterministic rebuilds.

### 9.2. Lifecycle and Storage Tiering

Object stores typically offer storage tiers by access frequency—such as frequent access, infrequent access, and cold archive. Tiering saves storage fees but adds retrieval fees, restore delays, and/or minimum storage duration charges.

Illustrative policy:

| Object Category | Access Pattern | Policy to Consider |
| --- | --- | --- |
| Active product images | High reads, low latency required | Frequent tier, CDN/cache if appropriate |
| Original transcoded videos | Rarely re-read after processing | Transition to colder tier after observation window |
| Processed import files | Needed only for short-term reconciliation | TTL and controlled deletion per policy |
| Year-end reports | Rarely read, long retention required | Archive tier, accounting for restore lead times |
| Incomplete multiparts | Unusable as complete objects | Abort/expire after safe timeout |

Never apply one blanket permanent-deletion rule if retention obligations or user ownership still apply. Nor assume "deleting the catalog row" equals "erasing every version and backup"; synchronize deletion with retention policies.

## 10. What Comprises Object Storage Cost?

Total cost typically includes:

- **GB/TB-month** capacity, including old versions, derived objects, and incomplete uploads.
- PUT/GET/LIST/HEAD request counts and tier-specific operations.
- Egress bandwidth, cross-region transfers, and CDN charges.
- Cold-tier retrieval/restore fees and minimum retention penalties.
- Replication, encryption/key management, observability, and transcoding/scanning workers.
- Independent backups, logs, and recovery workflows.

For example, **500,000 files averaging 20 MB** equals roughly **10 TB (decimal)** of raw content before previews, old versions, replication, backups, and metadata. If each file adds two transcoded variants totaling 1.5× original size, content volume reaches ~**25 TB** before extra redundancy layers. This is capacity arithmetic, not a price quote.

Costs also shape key and query design. Listing an entire bucket to locate records is slow and burns API requests; an indexed catalog speeds up queries and limits downloads to needed objects. Never optimize purely for $/GB if downloads and egress dominate real spend.

## 11. Testing and Metrics

An object storage design must be validated on representative workloads, not just one small test upload.

| Test Case | What to Verify |
| --- | --- |
| Upload 1 KiB, several MB, and multi-GB files | No heap buffering of full files; size limits and multipart handled cleanly |
| Network drop mid-upload | Controlled retry/resume; incomplete objects never published |
| Network drop after store receives PUT | Reconcile via `requestId` and HEAD/checksum without duplicate business records |
| Two clients upload same `requestId` | One valid result or explicit conflict; no unintended overwrite |
| Object modified between verification and download | Version/checksum mismatch detected; unverified content blocked |
| Spoofed MIME, malware, decompression bombs | Blocked/quarantined per policy; never marked `READY` |
| Upload succeeds but DB update fails | `PENDING` row exists and reconciler/recovery resolves it |
| Catalog says `READY` but object missing | Read path fails gracefully, alerts, and follows recovery plan |
| Versioning enabled then accidental delete | Correct version and metadata restored within RPO/RTO |
| Concurrent multi-user large-file downloads | p95/p99 latency, throughput, egress cost, rate limits, Java resources |

Useful operational metrics: expired `PENDING` counts, multipart failures, upload success/failure bytes, checksum mismatch rates, orphan counts, upload-to-`READY` latency, download error rates, storage per tier, request/egress spend, and measured restore durations.

## 12. Applied Scenario: Managing Video Files

A Java e-learning platform receives raw instructor videos, transcodes them into multiple resolutions, and streams them to students. Videos can be 4–12 GiB each. The stack uses:

- PostgreSQL for courses, lessons, access permissions, and publication status.
- Object storage for source videos, transcoded variants, and thumbnails.
- Asynchronous workers and a CDN serving approved videos.

**Tasks:**

1. Design `objectId`, keys, and metadata tables for source videos and derived variants.
2. Outline the flow from `PENDING` to `READY`: who uploads, who verifies checksums, who transcodes, and when students gain access.
3. An instructor finishes uploading but loses connectivity before seeing confirmation. How do retries avoid creating duplicate videos in the course?
4. A worker finishes transcoding three resolutions but fails to update the DB. What state must be preserved and how does retry work?
5. A video is reported for prohibited content. How do you block playback immediately while retaining evidence for investigation per policy?
6. If the object store retains all videos while PostgreSQL is restored to an earlier backup, how does the system rediscover and reconcile mappings?

**Reference approach:**

- Each content version gets a fresh immutable key tied to `objectId` and a versioned/owned lesson record. Source and transcoded objects record explicit parent–child lineage.
- Clients upload via multipart or SDK mechanisms; workers verify size/checksum, format, and safety scans before entering transcoding.
- Create-video commands accept a client `requestId` backed by a unique `(tenant, requestId)` DB constraint. Retries look up prior records and reconcile existing objects.
- If transcoded objects exist before metadata commits, workers retry conditional updates keyed by job ID, or reconcile and collect leftover artifacts. Publish the lesson only when all required assets reach valid states.
- Block access in the API/catalog and invalidate CDN/cache routes; retain or purge objects under evidence, retention, and authorization policies.
- Restore the catalog, cross-check object listings/versions, source metadata, manifests, and processing logs; never infer ownership purely from key strings without authoritative verification.

## 13. Pre-Adoption Checklist for Object Storage

- [ ] Defined which payloads belong in object storage vs. transactional databases.
- [ ] Established bucket/key conventions, immutable versions, business metadata, and tenant permissions.
- [ ] Implemented streaming or multipart upload/download with timeouts, checksums, size caps, and incomplete-upload cleanup.
- [ ] Enforced that no file is published prior to content, authorization, status, and integrity checks.
- [ ] Connected database and object storage via a state machine/idempotency and partial-failure reconciliation.
- [ ] Avoided full-bucket `LIST` for business queries; metadata uses proper indexes and pagination.
- [ ] Verified provider consistency, versioning, conditional write, delete, and failover semantics.
- [ ] Controlled credentials, signed URLs, encryption, MIME checks, content scanning, auditing, and read/write/delete permissions.
- [ ] Configured lifecycle, retention/deletion policies, multipart cleanup, and backups/restores for both catalog and objects.
- [ ] Measured p95/p99 latency, throughput, storage/request/egress costs, and recovery time.

**Key takeaway:** object storage excels at **key-addressed large payloads accessed via APIs**. It scales file ingestion and delivery for Java applications, yet does not replace transactional databases, business indexes, or cross-system atomicity. Sound designs pair an authoritative metadata catalog with streaming I/O, integrity checks, idempotent stateful workflows, strict authorization, and tested reconciliation and recovery.
