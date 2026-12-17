# Binary Data and Storing Files Outside the Database

## 1. Why Is Binary Data a Design Decision?

A learning platform can store course titles, instructor info, and scores using text, numeric, or temporal fields. However, when learners upload PDF assignments, diagrams, audio recordings, or videos, the data to store is no longer an ordinary string of characters: it is a **sequence of bytes**.

Designers must answer two separate questions:

1. **What data type represents the file?** Use a binary/BLOB column, or only store an identifier and path pointing to the file?
2. **Where do the file's bytes actually live?** Inside the database, on a server filesystem, or in an *object storage* service?

Within the **Data Types** chapter of **DATABASE_FUNDAMENTALS**, this lesson clarifies those options in the broader context of relational/non-relational models, transactions, integrity constraints, indexes, and database operations.

**After this lesson, learners will be able to:**

- Distinguish bytes, character strings, character encodings, Base64, and BLOB/`BYTEA` types.
- Design tables that store files directly in the DBMS or store only metadata and keys to external storage.
- Explain trade-offs in transactions, cost, read/write speed, scalability, backup, and recovery.
- Build upload/download flows with authorization and integrity verification.
- Spot pitfalls such as permanently saving temporary signed URLs, orphaned metadata/files, or exposing files via public buckets.

Main example: an educational application managing **lesson thumbnails**, **PDF assignment files**, and **lecture videos**. SQL statements use **PostgreSQL** for illustration; other DBMSs have their own types and limits.

## 2. Understanding Binary Data Correctly

### 2.1. How Do Bytes Differ from Characters?

Computers store content as bits grouped into **bytes** (8 bits). A PNG, PDF, ZIP, or MP4 file is a sequence of bytes; how those bytes are interpreted depends on the **file format**. In contrast, a `TEXT` column in a DBMS represents character data governed by character encoding and *collation* rules.

Examples:

| Value | Interpretation | Notes |
| --- | --- | --- |
| `"Xin chào"` | Unicode character string | Can span multiple bytes when UTF-8 encoded. |
| `0x00 0x01 0x02 0xFF` | Four raw bytes | Cannot arbitrarily be treated as valid UTF-8 text. |
| `"AAEC/w=="` | Base64 string of those four bytes | A character **encoding representation** of bytes, not a different file format. |
| `"report.pdf"` | Filename | Does not contain the PDF content. |
| `"files/2026/abc123"` | Object location key in storage | A reference to content, not the content itself. |

**Never use a text column to store arbitrary bytes as if they were a UTF-8 string.** Binary data can contain null bytes (`0x00`), invalid byte sequences for the encoding, or non-textual patterns. When raw bytes are needed, use a DBMS binary type or store files outside the database.

### 2.2. What Is a BLOB?

**BLOB** stands for *Binary Large Object*: a potentially large block of binary data. Depending on the DBMS:

- PostgreSQL provides **`BYTEA`**, plus a separate **Large Object** facility accessed via API and object OIDs. Both mechanisms have distinct management rules.
- MySQL offers **`BLOB`**, **`MEDIUMBLOB`**, and **`LONGBLOB`** with different capacity caps.
- SQL Server provides **`VARBINARY(MAX)`**.
- Document systems may store binary fields directly or use chunking/specialized file storage depending on the product.

**No single BLOB size limit applies to every DBMS.** Check docs for your version, storage engine, and configuration. "The type allows large files" also does not prove it is an **efficient** way to store every large file.

### 2.3. Base64 Is Not a Storage Solution

When binary data must cross a text-oriented protocol (such as a JSON field), applications may encode it with **Base64**.

For the four bytes `00 01 02 FF`:

```text
Raw bytes (hex): 00 01 02 FF
Base64:          AAEC/w==
```

Base64 is a **reversible representation encoding**, not security encryption, compression, or a storage replacement. It inflates payload length by roughly **33%** for non-trivial inputs (before JSON/HTTP wrapping and buffer memory). For example, 3 MiB of raw data becomes roughly 4 MiB of Base64 characters.

If an API routinely passes videos as Base64 inside JSON, the system incurs extra memory allocation, decoding CPU, and higher network traffic. Prefer **direct binary transfers** over HTTP bodies/streams, or authorized direct-to-storage uploads.

### 2.4. MIME Type Does Not Prove Safe Content

A file can carry:

- Display name: `bai-tap.pdf`.
- MIME type: `application/pdf`.
- Byte size: `184320`.
- Content hash: SHA-256.
- Actual byte contents.

Filenames and MIME headers sent by browsers or users **can be spoofed**. Never conclude a file is safe just because its name ends in `.pdf` or its `Content-Type` header claims PDF. An ingestion pipeline must inspect actual file signatures/formats, enforce size caps, and run malware scanning per system policy.

## 3. Two Fundamental File Storage Architectures

There are two main options:

1. **Store inside the DBMS:** byte contents reside in table columns or DBMS-managed large objects alongside metadata in the DB.
2. **Store outside the DBMS:** the DB holds metadata and a **reference key**, while file bytes reside in file storage or object storage.

```mermaid
flowchart TB
    U["Learning Application"] --> A{"Where are file bytes stored?"}
    A --> B["Option A: DBMS"]
    B --> C["Metadata table + bytea/BLOB"]
    A --> D["Option B: External Storage"]
    D --> E["DBMS: metadata, object_key, status"]
    D --> F["Object storage / file storage: file bytes"]
    E -. "referenced via object_key" .-> F
```

In both options, the database remains essential: identifying **which lesson owns the file**, who has access, current version, upload time, and searchable attributes.

**Key takeaway:** storing bytes outside the DBMS **does not mean discarding the database**; business relationships and metadata still require consistent storage.

## 4. Option A: Storing Bytes Directly in the Database

### 4.1. Example Schema with `BYTEA`

To keep the example self-contained, we create a `lessons` table and an attachments table storing file bytes directly:

```sql
CREATE TABLE lessons (
    lesson_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title     TEXT NOT NULL
);

CREATE TABLE lesson_files_db (
    file_id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    lesson_id          BIGINT NOT NULL
                       REFERENCES lessons(lesson_id),
    original_filename  TEXT NOT NULL,
    content_type       TEXT NOT NULL,
    size_bytes         BIGINT NOT NULL CHECK (size_bytes >= 0),
    sha256_hex         CHAR(64),
    file_data          BYTEA NOT NULL,
    uploaded_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT matching_byte_count
        CHECK (octet_length(file_data) = size_bytes),
    CONSTRAINT valid_sha256_hex
        CHECK (
            sha256_hex IS NULL
            OR sha256_hex ~ '^[0-9a-f]{64}$'
        )
);
```

Explanation:

| Field | Meaning |
| --- | --- |
| `file_id` | Dedicated file ID, avoiding dependence on filename. |
| `lesson_id` | FK linking the file to a lesson. |
| `original_filename` | Name for display or download; never trust as a server path. |
| `content_type` | Content type verified/determined by the system. |
| `size_bytes` | Byte size; verifiable via `octet_length` in the DBMS. |
| `sha256_hex` | Hex SHA-256 digest if computed and verified by the application. |
| `file_data` | Actual binary content. |
| `uploaded_at` | Time the record was stored. |

**Constraint note:** `valid_sha256_hex` only checks **64-character hex formatting**; it **does not** prove the hash matches `file_data`. To guarantee content matches, compute and compare the hash reliably or use DBMS functions/mechanisms.

### 4.2. Writing and Reading Binary Data

Example inserting tiny byte data to observe syntax; this is **test data**, not a complete PDF or image:

```sql
INSERT INTO lessons (title)
VALUES ('Giới thiệu cơ sở dữ liệu')
RETURNING lesson_id;

-- Assume returned lesson_id is 1.
INSERT INTO lesson_files_db (
    lesson_id, original_filename, content_type,
    size_bytes, file_data
)
VALUES (
    1, 'sample.bin', 'application/octet-stream',
    4, decode('000102ff', 'hex')
);
```

PostgreSQL's `decode(..., 'hex')` converts a hex string to `BYTEA`. On read, you can inspect size and hex representation:

```sql
SELECT
    file_id,
    original_filename,
    size_bytes,
    encode(file_data, 'hex') AS content_hex
FROM lesson_files_db
WHERE lesson_id = 1;
```

`content_hex` returns `000102ff`. In real applications, use **parameterized queries** to bind bytes, streaming or appropriate driver APIs; never concatenate megabytes into SQL strings manually.

**Not every query should fetch the BLOB.** When listing files, select metadata only:

```sql
SELECT
    file_id, lesson_id, original_filename,
    content_type, size_bytes, uploaded_at
FROM lesson_files_db
WHERE lesson_id = 1
ORDER BY uploaded_at DESC;
```

Selecting only metadata columns avoids transferring and buffering byte payloads unnecessarily. Exact underlying page I/O still depends on the storage engine and query plan.

### 4.3. Benefits of Storing Files in the DBMS

- **Single transaction with business data:** Updating metadata and bytes in one transactional DB commits atomically.
- **Clear relationships and constraints:** FKs guarantee files tie to existing lessons; PKs, `CHECK`, and permissions come from the DBMS.
- **Unified backup/restore:** If full DB backups include BLOBs, bytes and metadata restore to the same point in time, provided backups are consistent and tested.
- **Simpler small-scale setup:** No need to coordinate two storage services when creating a file.

This fits **small files, moderate counts, strict transactional needs**, and environments where existing DB infrastructure handles the load easily.

### 4.4. Costs and Limitations

- **Database bloat:** backups, restores, replication, migrations, and maintenance operations take longer and need more disk.
- **I/O and network pressure:** serving large videos from the DBMS consumes connections, memory, and bandwidth meant for transactional queries.
- **Not naturally edge-distributed:** requires building file endpoints, caches, or CDNs for geographically distributed users.
- **Storage engine limits and quirks:** very large files can hit row/column/protocol caps or cause memory pressure.
- **Granular access separation:** read rights for metadata vs. byte downloads require careful API design, especially for personal data.

PostgreSQL uses **TOAST** to manage large column values internally; this is not a promise that storing every video in `BYTEA` is optimal. For very large files, evaluate the architecture rather than assuming a binary column solves everything.

## 5. Option B: Storing Files Externally, Keeping Metadata in the DBMS

### 5.1. Metadata and Content Live in Two Places

Example storing a lecture video in object storage:

```text
DB record:
  file_id           = "7f8c..."
  lesson_id         = 42
  original_filename = "gioi-thieu.mp4"
  object_key        = "lessons/42/7f8c.../original"
  size_bytes        = 235929600
  content_type      = "video/mp4"
  status            = "READY"

Object in storage:
  key               = "lessons/42/7f8c.../original"
  content           = <actual video byte stream>
```

**`object_key` is a stable location identifier inside configured storage**, not a temporary authorized URL. A *presigned/signed URL* typically **expires** and should not be stored as a permanent path in metadata.

Traditional file storage may use filesystem paths (e.g., network shares); object storage typically operates via **bucket/container + object key** over APIs. Both differ in sharing, permissions, and operations, yet follow the same principle: the DBMS holds business relationships, external storage holds bytes.

### 5.2. Sample Metadata Table Design

Reusing `lessons` from earlier, we can store metadata for externally stored files:

```sql
CREATE TABLE lesson_files_external (
    file_id            UUID PRIMARY KEY,
    lesson_id          BIGINT NOT NULL
                       REFERENCES lessons(lesson_id),
    original_filename  TEXT NOT NULL,
    content_type       TEXT,
    size_bytes         BIGINT CHECK (size_bytes >= 0),
    sha256_hex         CHAR(64),
    object_key         TEXT NOT NULL UNIQUE,
    object_version     TEXT,
    status             TEXT NOT NULL DEFAULT 'PENDING'
                       CHECK (status IN (
                           'PENDING', 'VERIFYING', 'READY',
                           'FAILED', 'DELETING'
                       )),
    created_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ready_at           TIMESTAMPTZ,
    CONSTRAINT external_file_hash_format
        CHECK (
            sha256_hex IS NULL
            OR sha256_hex ~ '^[0-9a-f]{64}$'
        ),
    CONSTRAINT ready_file_has_metadata
        CHECK (
            status <> 'READY'
            OR (
                size_bytes IS NOT NULL
                AND content_type IS NOT NULL
                AND sha256_hex IS NOT NULL
                AND ready_at IS NOT NULL
            )
        )
);

CREATE INDEX idx_lesson_files_external_lesson_status
    ON lesson_files_external (lesson_id, status);
```

The UUID `file_id` is generated by the application before inserting, avoiding reliance on a specific UUID extension. `object_key` should be system-generated to avoid collisions and path guessing rather than directly using user-supplied `original_filename`.

The `status` column distinguishes **pending uploads** from **ready files**. Publishing a metadata row immediately before upload completion and verification exposes broken or unverified files to users.

**Schema limitation:** these constraints validate metadata shape; they **cannot verify whether the object actually exists or has the matching hash in external storage**. Cross-system verification must be handled by the application workflow and reconciliation jobs.

### 5.3. Verified Upload Flow Diagram

```mermaid
sequenceDiagram
    actor U as User
    participant API as Application API
    participant DB as Metadata DBMS
    participant OS as Object Storage
    U->>API: Request upload (name, type, expected size)
    API->>API: Authenticate, check permissions & quota
    API->>DB: Create file_id, object_key, status=PENDING
    DB-->>API: Metadata saved
    API-->>U: Return time-limited upload credentials
    U->>OS: Upload bytes using granted permissions
    OS-->>U: Upload result
    U->>API: Notify upload complete
    API->>OS: Inspect object, size, checksum / content
    API->>API: Validate format, scan per policy
    API->>DB: Transition status=READY & save verified metadata
    DB-->>API: Saved successfully
    API-->>U: File ready
```

**Recommended practical steps:**

1. **Initialize:** API authenticates the user, checks authorization on the lesson, size quotas, and allowed content types; generates `file_id` and `object_key`.
2. **Register metadata:** DBMS writes `PENDING` to track progress. Repeated requests can carry an **idempotency key** to prevent duplicate rows.
3. **Transfer bytes:** API grants short-lived, tightly scoped upload permissions (key, operation, conditions); client uploads straight to storage or streams through the API depending on architecture.
4. **Verify:** System checks object existence, byte size, actual hash/magic-byte format, and malware scan where required. **Trusting client-supplied metadata alone does not verify integrity.** For multipart uploads, do not assume ETag equals the whole-file MD5.
5. **Publish:** Once checks pass, transition to `READY` so normal reads see it. On failure, record `FAILED` or keep retryable state per policy.
6. **Cleanup:** Run scheduled jobs to purge abandoned uploads and unreferenced objects with safe grace windows, permissions, and audit logs.

Depending on the storage service, checksum verification may be computed natively by storage or require streaming/reading bytes in the app. Define this policy explicitly before marking files valid.

### 5.4. Downloads Must Check Authorization Before Issuing URLs

A typical read flow:

1. User requests a file by `file_id`, never by supplying arbitrary filesystem paths.
2. API fetches metadata, verifies `status = 'READY'`, and checks **user permissions** on the lesson/file.
3. API issues a short-lived signed download URL or streams bytes directly to the client.
4. Client downloads content; system logs access if required for operations or auditing.

**Signed URLs act like temporary bearer passes:** anyone holding the URL can access the file while it remains valid. Never write signed URLs to public logs or easily leaked locations, and issue them only after authentication and authorization. Never treat hard-to-guess object keys as sufficient access control.

## 6. Key Difference: Transactions Do Not Automatically Span Two Systems

With direct BLOB storage, one DBMS transaction modifies metadata and bytes atomically. When bytes live in object storage, a DBMS `COMMIT` **cannot automatically guarantee** that writes or deletes in the external storage service also succeed.

Examples:

- **Case A:** object upload succeeds, but updating metadata to `READY` fails → object exists without a published DB record.
- **Case B:** metadata marked `READY` before upload finishes → users receive broken links to missing bytes.
- **Case C:** metadata deleted first, then object deletion fails → orphaned object keeps incurring storage bills.
- **Case D:** object deleted first, then DB update fails → DB row points to missing data.

This is **cross-system consistency**. The remedy is a **stateful multi-step workflow** supporting idempotent retries and reconciliation, rather than pretending SQL transactions wrap external storage.

### 6.1. Upload and Deletion State Machine

```mermaid
stateDiagram-v2
    [*] --> PENDING: Create metadata
    PENDING --> VERIFYING: Upload done / start checks
    VERIFYING --> READY: Checks passed
    PENDING --> FAILED: Expired / error
    VERIFYING --> FAILED: Checks failed
    FAILED --> PENDING: Controlled retry
    READY --> DELETING: Valid delete request
    DELETING --> [*]: Object and metadata cleaned up
```

This diagram is a **design pattern**, not something enforced automatically by adding a `status` column. Applications must validate allowed state transitions and prevent concurrent workers from racing to conflicting outcomes.

### 6.2. Safe Deletion and Handling Orphaned Objects

A deletion workflow can work as follows:

1. Mark `DELETING` in the DBMS and block issuing new download URLs.
2. Enqueue the object-deletion task durably (e.g., via a **transactional outbox** written in the same transaction as the state change).
3. Worker attempts object deletion; on failure, retries safely using the same `file_id`/`object_key`.
4. Once the object is confirmed deleted or absent, delete metadata or retain a tombstoned audit record per policy.
5. Run periodic reconciliation to detect metadata missing objects and objects missing metadata.

Never delete an object merely because a transient query missed it while an upload is active, previous versions are retained for recovery, or retention policies apply. Also note that object-storage **versioning** means a delete marker may not immediately free prior versions or billing.

## 7. When to Store Inside vs. Outside the DBMS?

| Criterion | Store Bytes **Inside DBMS** | Store Bytes **Outside DBMS** |
| --- | --- | --- |
| Metadata + byte atomicity | Single DBMS transaction possible | Must coordinate DBMS + storage via workflow |
| Initial simplicity | Simple for small files and low traffic | Must manage object keys, permissions, states, cleanup |
| Backup/restore | Bytes travel with DB backups | Must coordinate backups/versioning across DBMS and object store |
| Database size | Grows with file byte volume | Holds metadata only |
| Serving large files | Can overload DBMS/API | Storage/CDN handles large payloads and high download rates better |
| Capacity scaling | Bound by DBMS scaling limits and cost | Object storage scales easily to massive byte volumes |
| Cost profile | DB storage, WAL/logs, replication, backups | Storage tier, requests, egress/CDN, lifecycle management |
| Security | DBMS/API authorization; download checks still needed | Coordinate DBMS, storage policies, signed URLs, audit logs |
| Queryability | Easy metadata queries; content search still needs indexing | DBMS queries metadata; content read from storage |
| Typical fit | Small files, low density, strict transactional needs | Large PDFs, many images, videos, broadly distributed assets |

**There is no fixed size threshold** (e.g., "everything > 1 MB goes external") true for every system. Decide from actual workloads, operational maturity, and DBMS/storage limits.

### 7.1. Choosing by File Type in a Learning Platform

| Use Case | Suggested Starting Choice | Rationale |
| --- | --- | --- |
| Small icons, few items, internal-only | DBMS BLOB is viable | Simple, transactional with metadata if helpful |
| Avatars and thumbnails with high views | Object storage + CDN as scale grows | Efficient caching/delivery, offloads DBMS |
| Assignment PDFs (few to tens of MB) | Object storage + DBMS metadata | Easy streaming/downloading, permission & version control |
| Long lecture videos | Object storage + video delivery/streaming solution | Large size, byte-range streaming, high concurrency |
| Small binary config updated with a record | DBMS BLOB is viable | Needs strict atomicity and sync |
| Untrusted user uploads needing scanning | Isolated quarantine storage + verification states | Separates untrusted bytes from published assets |

These are architectural starting points; validate with measurements and security requirements.

## 8. Capacity, Bandwidth, and Cost: Back-of-the-Envelope Math

Suppose a platform has **100,000 lessons**, each with one PDF averaging **5 MiB**. Raw content volume is roughly:

\[
100{,}000 \times 5\ \text{MiB} = 500{,}000\ \text{MiB} \approx 488.3\ \text{GiB}.
\]

This excludes filesystem/DBMS overhead, replicas, logs, backups, old versions, and other assets. If the same content passes through an API as Base64, payload size before transmission grows by roughly one-third.

Suppose there are **200,000 downloads**, each reading 5 MiB—total egress is around **976.6 GiB** before overhead and caching.

Cost estimates must account for:

| Cost Source | Inside DBMS | Outside DBMS |
| --- | --- | --- |
| Raw content | Table/large-object storage | Object/file storage capacity |
| Redundancy & durability | DB replication, WAL/logs, backups | Storage redundancy/versioning, backups per policy |
| Writes | DBMS I/O and transaction logs | Upload requests, DBMS metadata, scanning/checks |
| Reads/downloads | DBMS → API/client bandwidth, external cache if any | Download requests, egress, CDN, streaming |
| Operations | Large DB backup/restore, table maintenance | Bucket management, IAM policies, lifecycle, two-system reconciliation |

You cannot declare one option **cheaper** from raw GiB alone. Pricing depends on provider, storage class, request counts, egress fees, replication, backup retention, and latency targets.

### 8.1. Streaming and Range Requests

When serving videos or large files, buffering the entire byte payload in RAM before sending exhausts application memory. **Streaming** transfers chunks incrementally, keeping memory steady.

HTTP **Range requests** let clients request byte slices for resumable downloads or video seeking when supported by server/storage. Range support does not make a file safe on its own; still enforce authorization, rate limits, and abuse protection.

### 8.2. Metadata and Indexing

Files are managed via `lesson_id`, `created_at`, `status`, and `content_type`. Index **real query predicates**, for example:

```sql
-- Ready files belonging to a lesson.
CREATE INDEX idx_external_files_ready_by_lesson
    ON lesson_files_external (lesson_id, created_at DESC)
    WHERE status = 'READY';
```

This query can leverage the index depending on the execution plan:

```sql
SELECT file_id, original_filename, content_type,
       size_bytes, created_at
FROM lesson_files_external
WHERE lesson_id = 42
  AND status = 'READY'
ORDER BY created_at DESC;
```

Never create a B-tree index on raw BLOB bytes hoping to search "inside all PDF text." Searching PDF contents requires **text extraction** and building a full-text search index in an appropriate query engine.

## 9. Content Integrity, Hashing, and Versioning

### 9.1. What Is SHA-256 Hashing Good For?

Content hashing computes a fixed fingerprint of a byte sequence. With SHA-256, a system can:

- Verify uploaded bytes match stored bytes.
- Detect accidental corruption by recomputing and comparing.
- Support duplicate-content detection alongside byte size and policy checks.

However, **hashes do not authenticate authorship, detect malware, or replace digital signatures**. If the hash source itself is untrusted, matching hashes do not prove provenance.

Pseudocode illustration:

```text
// Streams chunks to storage while computing SHA-256 inline.
upload_ok, expected_hash = upload_stream_and_compute_sha256(
    storage, object_key, client_stream
)

stored_hash = verify_hash_from_trusted_storage_or_readback(object_key)

if upload_ok and stored_hash == expected_hash and content_checks_passed:
    database.mark_ready(file_id, size_bytes, stored_hash)
else:
    database.mark_failed(file_id)
```

This expresses logical flow. In production, specify when hashes are computed, who verifies them, and exact storage mechanisms. Never mark a file "verified" simply by trusting a client-submitted checksum field.

### 9.2. Deduplication Helps, Yet Is Not Free

If multiple users upload the exact same file, you may want one stored byte copy referenced by many metadata rows. Separate:

- **Logical file:** the file owned by a learner/lesson, with its own permissions and filename.
- **Physical object:** the actual stored byte blob.

Multiple logical files can point to one physical object. Deleting a logical file **must not delete the physical object** while other logical references remain. You need reference counting or safe garbage collection, race-condition protection, and clear retention rules.

Never use a hash as an access credential: **knowing a hash does not grant download rights**. Cross-tenant deduplication or exposing duplicate detection can also leak sensitive existence information if misapplied.

### 9.3. Versioning and Immutability

Suppose an instructor replaces `de-bai.pdf` with a corrected version. Two choices:

1. **Overwrite the same `object_key`:** simple to implement, but risks stale CDN/client caches and loses history.
2. **Immutable object key per version:** metadata tracks the current active version while older versions follow retention rules. Easier auditing, rollbacks, and hash verification.

If using **object versioning** in storage, understand provider version IDs and deletion semantics. Not all buckets or filesystems provide automatic versioning.

When a learning platform must prove "which version did the student download?", a `file_versions` table or equivalent design preserves history far more reliably than overwriting files in place.

## 10. File Security Is Part of Data Design

Uploaded files are **untrusted input**. Whether bytes live in BLOBs or object storage, guard against these risks:

| Risk | Mitigation |
| --- | --- |
| Learners accessing unauthorized files | Check permissions in API before reading BLOBs or issuing URLs |
| Accidentally public bucket/directory | Default private, least privilege, test access policies |
| Malicious filenames like `../secret` | Generate storage keys independently; never concatenate filenames into paths |
| Spoofed MIME, malware, active payloads | Inspect magic bytes/format, restrict types & sizes, scan when required, serve safe headers |
| Scripts rendered as HTML unintentionally | Serve from safe origins; use `Content-Disposition` and `X-Content-Type-Options: nosniff` appropriately |
| Leaked signed download URLs | Short TTL, authorize before issuing, never log sensitive URLs |
| Personal data inside files | Encrypt in transit/at rest per policy, audit access, enforce retention/deletion |
| Oversized files or upload floods | Per-user size, count, rate, and storage quotas plus cost controls |

**Never treat user filenames or paths as proof of ownership.** Use system-managed `file_id` linked to `lesson_id` and authorized users/roles in the DBMS. Storage serves objects solely per API-granted policies.

For sensitive flows, separate *quarantine* storage from published storage, isolate scanning workers, bind scan results to content versions, and refuse downloads while `PENDING`/`VERIFYING`.

## 11. Backups, Recovery, and Data Lifecycle

### 11.1. When Files Live Inside the DBMS

A consistent DBMS backup captures metadata and bytes at the same recovery point. However, account for:

- Larger backup sizes when storing many files.
- Longer restore durations.
- Replication/WAL logs transferring large binary changes.
- Point-in-time recovery capabilities depending on backup/log configuration.

**Having a backup does not prove you can restore.** Run regular restore drills and verify byte integrity.

### 11.2. When Files Live Outside the DBMS

You need a **two-sided recovery plan**:

- Backup/restore **DBMS metadata** (IDs, keys, permissions, versions, statuses).
- Appropriate durability/versioning/backups for **object/file storage**.
- Ability to reconcile both sides to a consistent point in time.
- Verifying objects recover cleanly for keys stored in the DBMS.

Suppose metadata restores to 09:00 while object storage remains at 11:00. Objects deleted or overwritten between 09:00 and 11:00 may be gone. Versioning, soft retention, coordinated snapshots, or reconciliation policies address this gap.

**Replication is not backup.** Accidental deletes propagate to replicas. Even redundant external storage will not undo an authorized accidental deletion.

### 11.3. Lifecycle and Tiered Storage

Files move through phases:

- Newly uploaded, frequently accessed.
- Rarely accessed after some time.
- Retained long-term for academic, legal, or audit compliance.
- Expired and eligible for deletion.

Object storage offers storage tiers with different storage prices vs. retrieval latencies/fees. Archiving cold files saves money, yet incurs slow retrieval or restore costs. Match policies to access patterns; never archive active course assets into slow retrieval tiers.

### 11.4. Practical Operational Metrics

| Metric | Operational Meaning |
| --- | --- |
| Total bytes and file count by type | Forecast capacity, cost, and growth |
| P95/P99 upload & download latency | Monitor user experience |
| Expired `PENDING` upload rate | Detect abandoned or stuck uploads |
| `VERIFYING` failure rate | Track malformed uploads, checksum mismatches, scan hits |
| Metadata pointing to missing objects | Detect data loss or workflow bugs |
| Objects without valid metadata | Detect orphaned storage and wasted spend |
| Request/egress spend & CDN hit ratio | Spot cost and performance bottlenecks |
| Restore drill results | Confirm backups meet RPO/RTO targets |

Do not watch disk gigabytes alone. Millions of tiny objects can drive high request/management fees, while video workloads demand watching egress, caching, and streaming costs.

## 12. Decision Process: Look Beyond File Size

Before picking an architecture, assess:

1. **Sizes and counts:** average, maximum, growth rate, size distribution.
2. **Access pattern:** read-heavy vs. write-heavy, full download vs. range streaming, CDN needed?
3. **Transaction boundary:** how strictly must metadata and bytes commit atomically?
4. **Criticality:** impact of file loss, RPO/RTO targets?
5. **Security and permissions:** who downloads, sensitive data, malware scanning, retention?
6. **Operational capacity:** can the team run two systems and cleanup/reconciliation jobs?
7. **Total cost:** DB storage/logs/backups vs. object requests/egress/CDN and engineering effort.

Initial decision flowchart:

```mermaid
flowchart TD
    A["Need to store file bytes"] --> B{"Small files, limited count,<br/>must commit atomically with business data?"}
    B -->|"Yes"| C["Consider BLOB/BYTEA in DBMS"]
    B -->|"No / unsure"| D{"Large files, heavy downloads,<br/>need CDN/streaming/scaling?"}
    D -->|"Yes"| E["Prefer external storage + DBMS metadata"]
    D -->|"No"| F["Benchmark workload, backup/restore, and total cost of both"]
    C --> F
    E --> G["Design upload, verification, auth, reconciliation, and deletion states"]
    F --> H["Decide from SLAs and measurements"]
    G --> H
```

The answer need not be one-size-fits-all across the entire platform: small icons might live in the DBMS while PDFs and videos use object storage. What matters is a **consistent, well-documented file policy** so applications know where to read, how to authorize, and how to handle failures.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Writing raw bytes into a `TEXT` column | Encoding errors, corrupted data | Use BLOB/`BYTEA` or external storage |
| Storing Base64 thinking it compresses or encrypts | ~33% bloat, zero security | Transfer binary cleanly; secure via auth/encryption |
| Using user filenames as `object_key` | Collisions, path traversal, hard renames | Generate independent IDs/storage keys |
| Saving signed URLs in the DB as permanent links | URLs expire or leak access | Store stable object keys; mint URLs on demand |
| Marking `READY` before verifying the file | Broken, missing, or malicious downloads | Enforce `PENDING → VERIFYING → READY` |
| Assuming SQL transactions span object storage | Metadata and objects drift after failures | Stateful workflow, retries, outbox/reconciliation |
| Deleting metadata and forgetting the file | Orphaned objects waste money | Mark deleting, worker cleanup, periodic reconciliation |
| Making buckets public for easy sharing | Leaks course assets or private data | Keep private; authorize in API and mint short-TTL URLs |
| Backing up DBMS but forgetting object storage | Restores have rows pointing to missing content | Coordinated backup/restore plan |
| Storing huge videos in DB without benchmarking | Heavy DBMS load, slow backups & replication | Benchmark or offload to object storage/CDN |
| Treating hash format checks as content verification | Altered content goes undetected | Compute/compare hashes from trusted sources |
| Pulling BLOBs/URLs inside listing `SELECT *` | Wasteful I/O and transfer | Fetch metadata for lists; load bytes on demand |

## 14. Practice Exercises

### Exercise 1 — Choosing Where to Store

A learning platform has: (a) 50 small icons at 8 KiB each; (b) 20,000 PDFs averaging 12 MiB; (c) 800 lecture videos averaging 450 MiB.

**Task:** Propose how to store bytes, manage metadata, and identify what metrics to measure before finalizing.

**Hint:** Small icons can live in BLOBs if simplicity helps; PDFs and especially videos suit object storage + DBMS metadata with auth checks and streaming/CDN as needed. Measure download bandwidth, egress costs, DBMS cost, backup/restore times, and operational overhead.

### Exercise 2 — Why Is Base64 Expensive?

An API takes a 9 MiB file and embeds it as a Base64 field inside JSON before forwarding. Ignoring other overhead, roughly how many MiB is the Base64 representation?

**Hint:** Roughly 12 MiB, an increase of nearly 3 MiB (one-third), plus extra CPU/memory to encode, decode, and parse JSON.

### Exercise 3 — Metadata Exists Without the Object

An API writes `status = 'READY'` before telling the client to upload a video. A network drop aborts the upload, and another user hits an error opening the video.

**Task:** Identify the architectural flaw and propose a fixed flow.

**Hint:** `READY` was published too early. Create `PENDING`, transfer bytes, verify hash/size/format, and only then transition to `READY`; add retries and orphan cleanup.

### Exercise 4 — Replacing Versioned Documents

An instructor replaces `de-bai.pdf` three times in a month. A student claims the prompt changed after their submission.

**Task:** How do you determine which version the student actually viewed?

**Hint:** Use content IDs or explicit versions, retain historical version metadata, and record which version the learner viewed/downloaded per audit requirements. A single filename cannot prove which bytes were served earlier.

### Exercise 5 — Asynchronous Restore Mismatch

A DBMS backup at 20:00 references `lessons/42/fileA`. At 21:00 that object is overwritten in storage. Next day an admin restores the DBMS to 20:00 without restoring storage.

**Task:** Are metadata and bytes guaranteed to match the 20:00 version? What mechanisms are needed?

**Hint:** No. You need object versioning, storage backups, or immutable object keys combined with coordinated recovery. Hashes/versions in metadata detect mismatches and aid reconciliation, but cannot recover overwritten bytes by themselves.

### Exercise 6 — File Authorization

Videos sit in a private bucket. An endpoint returns a signed URL solely from a user-supplied `file_id`, without checking course enrollment.

**Task:** Does the private bucket fully protect the videos?

**Hint:** No. The API can hand signed URLs to unauthorized callers. Always authenticate, authorize access to the `lesson_id` and file before minting URLs, and limit TTL and scope.

## 15. Takeaways

**Binary data is bytes**, requiring storage and transfer mechanisms built for bytes rather than text assumptions. **BLOB/`BYTEA`** columns keep bytes inside the DBMS, benefiting from single-DB transactions, relational constraints, and unified backups. **External storage** isolates heavy payloads and high-volume delivery, yet demands workflows to keep metadata and objects consistent.

When designing, clarify **three layers**: (1) business data and access rights, (2) file metadata, and (3) content bytes. Choose where bytes live based on size, access patterns, durability, atomicity, cost, and operational capacity. Either way, ensure **content verification, coordinated backup/restore, authorization, versioning where required, and controlled deletion**.

This exemplifies core **DATABASE_FUNDAMENTALS** thinking: data types shape schemas and queries, yet storage choices only hold up when evaluated across transactions, integrity, performance, security, and operations.
