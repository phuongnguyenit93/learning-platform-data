# Representing Large Binary Data and Metadata

A Java application lets users upload PDF invoices, profile photos, audio clips, or videos. These files can range from a few kilobytes to multiple gigabytes. The system must **store the exact byte sequence of each file**, **know whom it belongs to and how it is used**, and **search, authorize, recover, and delete data** reliably.

This lesson belongs to the **Data Representation** chapter of the `DATA_PERSISTENCE_FUNDAMENTALS` module. The focus is distinguishing **large binary data** (*Binary Large Object*, commonly called a BLOB) from **descriptive information** (*metadata*), and then designing how to store and access them in Java applications. This connects directly to data model choice, schema and index design, transactions and concurrency, connection error handling, schema evolution, security, backups, and performance tuning.

## 1. Opening Problem: One PDF Invoice and Two Kinds of Data

Suppose an order management system accepts uploads of `invoice-42.pdf`, sized 8 MiB.

From a business perspective, users want to know:

- Does the invoice belong to order `42`, and who uploaded it?
- What is the file's name, format, size, and upload timestamp?
- Which users are allowed to download or delete it?
- Are the file's bytes intact compared to when it was uploaded?
- Is the file pending processing, ready, or rejected?
- Can the file be replaced with a new version and can old versions be retrieved?

However, **the bytes of the PDF file** do not directly answer those questions. You need a set of **metadata** describing the file, its business relationships, and access policies.

| Data Part | Example | Purpose |
| --- | --- | --- |
| **Binary payload** | 8 MiB byte sequence forming the PDF | Download, view, parse, or transform |
| **Descriptive metadata** | Original filename, MIME type, size, SHA-256 | Identification, validation, and display |
| **Business metadata** | `order_id = 42`, `owner_id = 1001`, document type `INVOICE` | Links file to business entities, search, and authorization |
| **Storage metadata** | Bucket, object key, state `READY`, version | Locates bytes and tracks storage lifecycle |
| **Operational metadata** | Creation time, virus scan timestamp, processing error code | Observability, troubleshooting, and auditing |

A metadata record **does not contain the full PDF content**. It may hold only a reference to where bytes live. Conversely, a BLOB does not carry full business constraints; even when a file format contains embedded metadata, systems generally still need separate structured metadata.

~~~mermaid
flowchart LR
    U["User uploads PDF"] --> A["Java application"]
    A --> B["Check permissions, file type, size limits"]
    B --> C["Content: byte stream"]
    B --> D["Metadata: owner, state, type, size"]
    C --> E[("DB BLOB / object store / file store")]
    D --> F[("Metadata table in DB")]
    F -->|"Referenced via object key or ID"| E
~~~

**Principle:** separate **content**, **descriptive metadata**, and **business relationships** when analyzing the problem. They can be deployed in the same storage system or across separate systems depending on requirements.

## 2. What Is a BLOB? Bytes and File Formats

**BLOB** stands for *Binary Large Object*: a binary value that can grow large. In relational databases, BLOBs or equivalent binary types store **sequences of bytes** rather than individual text/numeric fields. Naming and limits depend on the DBMS, for example:

- MySQL provides `BLOB` types in multiple size variants.
- PostgreSQL provides `BYTEA` and a separate *large object* facility; each has distinct usage characteristics.
- Other databases offer `VARBINARY`, `BLOB`, or equivalent binary types.

The term **BLOB** is also used broadly to refer to large binary payloads in a system. When speaking precisely about design, distinguish **a BLOB column inside a database** from **an object inside object storage**: both hold binary data, yet their transactions, APIs, costs, and operational mechanics differ.

A binary file is an ordered sequence of bytes:

~~~text
PDF (example leading bytes in hex):
25 50 44 46 2D ... 
  %  P  D  F  -

PNG (format signature):
89 50 4E 47 0D 0A 1A 0A ...

JPEG (typically begins with):
FF D8 FF ...
~~~

Such leading bytes help identify formats, yet **do not prove the file is valid, free of malicious payloads, or matches the declared MIME type**. A file can spoof its header or admit multiple interpretations. For untrusted data, verify full structure, resource bounds, and handling policies.

### Size Units: Byte, KB, KiB, MB, and MiB

Units must be explicit:

| Unit | Bytes |
| --- | ---: |
| 1 KB | 1,000 |
| 1 KiB | 1,024 |
| 1 MB | 1,000,000 |
| 1 MiB | 1,048,576 |
| 1 GiB | 1,073,741,824 |

If the upload limit is **20 MiB**, the byte limit is `20 × 1,048,576 = 20,971,520 bytes`. In the metadata schema, store **`size_bytes` as an integer**, avoiding ambiguous strings like `"20 MB"`.

Size alone does not indicate format; an 8 MiB byte stream could be a PDF, image, video, compressed archive, or random noise. Interpreting it requires **format rules** and an appropriate reader.

## 3. Metadata: What Can Be Described and What Must Not Be Trusted?

**Metadata** is data about other data. For file uploads, metadata can originate from:

1. **Client declarations:** filename, `Content-Type`, user-supplied description.
2. **Server measurements:** actual byte count received, content hash, write timestamp.
3. **Format parsers:** image dimensions, PDF page count, codec, video duration.
4. **Business logic:** owner, linked order, retention policy, access permissions.
5. **Storage infrastructure:** object key, version ID, ETag, write status.

Track the **provenance and trustworthiness** of every field. In particular:

- `Content-Type: application/pdf` from HTTP is only a **client claim**, not proof the payload is truly a PDF.
- A filename `invoice.pdf` does not determine format and must never be used directly as a physical storage path.
- `Content-Length` may be absent or untrustworthy in some scenarios; enforce size limits while actually reading the stream.
- Timestamps from user devices are not necessarily storage times; define server-assigned timestamp fields.
- Embedded image metadata (such as EXIF) may contain GPS locations or private data; do not re-expose it automatically.
- Object storage ETags **must not be assumed to equal full-content MD5**; semantics depend on the storage provider and upload method.

### Typical Minimum Metadata Set

| Field | Suggested Type / Meaning | Source / Verification Point |
| --- | --- | --- |
| `id` | Stable application-level file ID | Server-generated; independent of filename |
| `owner_id` or `order_id` | Business relationship | Authentication, authorization, foreign key |
| `object_key` | Locator key within payload store | Server-generated; never let clients dictate paths |
| `original_filename` | Display filename | Client-supplied; sanitize/escape on display |
| `declared_media_type` | Client-declared MIME | Treat only as an initial hint |
| `detected_media_type` | Server-inspected media type | Verified via appropriate analyzer/decoder |
| `size_bytes` | Actual content byte count | Server-counted, `BIGINT` |
| `sha256_hex` | SHA-256 fingerprint over agreed bytes | Server-computed and verified |
| `state` | `PENDING`, `READY`, `REJECTED` ... | Application state machine |
| `created_at`, `ready_at` | Lifecycle timestamps | Server/database assigned |
| `version` | Contract-defined metadata or content version | Supports concurrency and conditional updates |

Not every application needs every column, yet **"payload exists"** and **"file is safe to serve to users"** are two distinct states. The `state` metadata captures this distinction.

## 4. Ways to Store Large Payloads

Three storage options are common in Java backends: **database binary columns**, **object storage**, and **the filesystem**. Some applications also **embed data in JSON via Base64**, though that is primarily a wire representation rather than a dedicated storage engine.

| Criterion | BLOB/BYTEA in Database | Object Storage | Filesystem Files |
| --- | --- | --- | --- |
| Payload location | Inside the DBMS | Object under bucket/key | File at filesystem path |
| Metadata & search | Same DB; easy `JOIN`, uses DB transactions | Typically paired with a DB metadata table | Typically paired with a DB metadata table |
| Atomicity with DB metadata | Possible in one DB transaction if supported by DB/mechanism | Requires workflow coordinating two systems | Requires workflow coordinating DB and filesystem |
| Very large files | Limited by column type bounds, driver, DB resources | Built for large objects, multipart upload APIs | Can work, but permissions, disk space, and scaling are self-managed |
| Backups, replication | Follows DB strategy; can bloat DB and backups | Dedicated versioning, lifecycle, backup policies | Backups, sharing, and recovery managed by ops |
| Download delivery | Usually flows through app/DB | Pairs well with CDNs and time-limited signed URLs | Needs app or file server delivery |
| Operations | Adds heavy I/O and footprint to DB | Depends on service/API, IAM, consistency model | Simple on one host, complex across replicas/regions |

### Option A — Storing Directly in the Database

You can declare a table in PostgreSQL:

~~~sql
CREATE TABLE file_blobs (
    file_id UUID PRIMARY KEY,
    content BYTEA NOT NULL
);
~~~

This keeps binary payloads and metadata in the same database so they can update within the **same transaction**. That helps when records and content must appear or vanish together.

However, large payloads add memory, I/O, replication, and backup load to the database. Type size limits also vary by engine; never assume every database handles multi-gigabyte values in one column smoothly.

**Avoid `SELECT *` for metadata listing queries** when the large payload column is unneeded. Query only display columns; fetch payload bytes exclusively in download endpoints.

### Option B — Object Storage

Object storage holds payloads under an **object key**, optionally alongside provider metadata. For example, an internal key:

~~~text
bucket: business-documents
key: invoices/2026/11/9d8f...-random-id
~~~

The DB can store:

~~~text
file.id = 4d0e...
file.order_id = 42
file.object_key = "invoices/2026/11/9d8f...-random-id"
file.state = "READY"
~~~

The application queries DB metadata to check permissions and location, then fetches bytes from object storage.

**Common strengths:** suits large payloads, streaming/multipart APIs, lifecycle policies, and scalable download delivery. **Limitation:** a SQL transaction **does not cover** PUT/DELETE calls against object storage; partial failures require explicit recovery design.

An object key is an **internal locator**, not an authorization mechanism. Clients must not download objects merely by guessing or knowing keys unless legitimate access has been granted.

### Option C — Storing on the Filesystem

Applications can write bytes under a server-controlled path, such as:

~~~text
/data/uploads/9d/8f/9d8f...bin
~~~

This can be simple for single-node services or embedded devices. Once deployed across multiple replicas/pods, a file written on one host **is not automatically readable** by others. You need shared storage, replication, or a dedicated store—plus self-managed locking, atomic renames, disk syncing, backups, filesystem permissions, and orphan cleanup.

## 5. Do Not Confuse Bytes, Base64, and JSON

APIs commonly use JSON. Because JSON is text, it cannot carry arbitrary raw binary bytes directly. One embedding technique is **Base64**:

~~~json
{
  "filename": "example.bin",
  "mediaType": "application/octet-stream",
  "contentBase64": "AQIDBA=="
}
~~~

Here `AQIDBA==` decodes to the four hex bytes `01 02 03 04`. Base64 **is not security encryption**, does not validate content, and does not provide durability.

For `n` input bytes, standard unpadded-line Base64 produces `4 × ceil(n / 3)` ASCII characters (excluding JSON framing). For large files, size expansion approaches **roughly 33%** before compression or runtime overhead.

For instance, a **3 MiB** payload becomes **4 MiB of Base64 characters** before adding surrounding JSON fields. Holding raw bytes, Base64 strings, and JSON objects simultaneously in RAM can multiply memory pressure substantially.

For large uploads/downloads, consider:

- Sending raw binary in the request body (`application/octet-stream`) or multipart uploads per API contract.
- Passing metadata as separate form parts or in a separate API call.
- Returning metadata as JSON while download endpoints stream raw bytes.
- Using streaming or direct-to-object-storage uploads with explicit authorization and bounds if needed.

A file **can be stored as bytes in a database** while **transported over HTTP** as a direct binary stream. Do not confuse transport encoding with storage location.

## 6. Metadata Schema Design and Constraints

Example PostgreSQL schema holding metadata while payloads live in object storage or on the filesystem:

~~~sql
CREATE TABLE stored_files (
    id UUID PRIMARY KEY,
    owner_id BIGINT NOT NULL,
    order_id BIGINT,
    object_key VARCHAR(512) NOT NULL UNIQUE,
    original_filename VARCHAR(255) NOT NULL,
    declared_media_type VARCHAR(255),
    detected_media_type VARCHAR(255),
    size_bytes BIGINT NOT NULL CHECK (size_bytes >= 0),
    sha256_hex CHAR(64),
    storage_state VARCHAR(16) NOT NULL
        CHECK (storage_state IN ('PENDING', 'READY', 'REJECTED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ready_at TIMESTAMPTZ,
    version BIGINT NOT NULL DEFAULT 0
);
~~~

This is an illustrative schema, not a substitute for user identity, authorization checks, and object versioning. In production, add **foreign keys** to relevant business tables and enforce consistency rules among `storage_state`, `ready_at`, and `sha256_hex`.

Example query for **ready metadata** by owner:

~~~sql
SELECT id, original_filename, detected_media_type,
       size_bytes, created_at
FROM stored_files
WHERE owner_id = 1001
  AND storage_state = 'READY'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

Suggested index when this query pattern is frequent:

~~~sql
CREATE INDEX idx_stored_files_owner_state_created
ON stored_files (owner_id, storage_state, created_at DESC, id DESC);
~~~

Pick indexes based on **real access paths**, rather than indexing every metadata column by default. Filenames are usually only for display; if searching by filename is required, define normalization, collation, and search strategy carefully. Payloads should never be dragged into list queries.

### Identity and Storage Location Are Not the Same

- `id` is the stable business or API identifier.
- `object_key` is the byte location reference, which can change if migrating buckets or reorganizing storage.
- `original_filename` is user-supplied display text, which can collide and contain unsafe characters.
- `sha256_hex` is a content fingerprint; **it is not automatically a business ID**.

Using content hashes as keys can support deduplication, yet two files with identical bytes can still have different owners, permissions, retention periods, and legal contexts. Never assume two business records are identical merely because their hashes match.

## 7. Complete Upload Flow: From Bytes to `READY`

An upload flow separating payload and metadata can run as follows:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Java API
    participant D as Metadata DB
    participant O as Blob/Object Store
    C->>A: Send upload + business info
    A->>A: Authenticate, authorize, check limits
    A->>D: Create PENDING metadata / request ID
    A->>O: Stream bytes to staging area or temporary object
    O-->>A: Confirm payload write
    A->>A: Verify byte count, hash, file type, policy scans
    alt Valid and payload available
        A->>D: Update metadata READY + location + hash
        D-->>A: Confirm DB transaction
        A-->>C: Return file ID and READY status
    else Failed or rejected
        A->>D: Record failure / REJECTED status
        A->>O: Clean up staged payload per policy
        A-->>C: Return appropriate error response
    end
~~~

Exact steps depend on the system. If files require asynchronous scanning, the API can return **PENDING** and transition to **READY** once processing passes. `READY` should only be published once mandatory checks succeed—readable bytes, valid hash, security checks passed, and metadata committed.

### Why Is the `PENDING` State Needed?

Suppose:

1. Java inserts a metadata record pointing to `object_key`.
2. The upload drops before all payload bytes finish writing.
3. Another request reads metadata and tries to download.

Without state tracking, the API could serve an empty file, truncated file, or confusing error. `PENDING` cleanly separates **in preparation** from **available for download**.

An alternative valid order is **writing a temporary object first**, verifying it, and then inserting `READY` metadata. That requires sweeping abandoned temporary objects lacking DB rows. Pick the order matching idempotency, recovery, and storage API needs.

## 8. Streaming: Handling Large Payloads Without Loading Everything into RAM

A naive implementation:

~~~java
byte[] all = inputStream.readAllBytes();
store(all);
~~~

This works for tightly bounded tiny inputs, yet for multi-gigabyte uploads or concurrent traffic, `readAllBytes()` scales memory consumption linearly with content size. Twenty concurrent 100 MiB uploads occupy roughly **2,000 MiB** in raw payload byte arrays alone—plus buffers, framework overhead, and GC pressure.

**Streaming** processes bytes incrementally in chunks rather than buffering the entire payload in memory:

~~~text
Client -> InputStream -> 64 KiB buffer -> OutputStream -> storage
                              |
                              +--> update byte count and SHA-256
~~~

With a fixed buffer size, **memory used in this copy loop** stays nearly independent of file size; however, HTTP servers, JDBC drivers, or storage SDKs may introduce their own buffering, so inspect and measure the entire pipeline.

### Java Example: Streaming File Save with Size Limit and SHA-256

Illustrative Java 17+ code writing to a **server-controlled directory**, naming files via UUID, enforcing real byte limits, computing SHA-256 during reads, and publishing only after completion.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.UUID;

public final class BinaryFileStore {
    private BinaryFileStore() {}

    public record StoredFile(
        String objectKey,
        long sizeBytes,
        String sha256Hex
    ) {}

    public static StoredFile store(
        InputStream source,
        Path serverControlledRoot,
        long maxBytes
    ) throws IOException {
        if (source == null || maxBytes <= 0) {
            throw new IllegalArgumentException("Invalid source or limit");
        }

        MessageDigest sha256;
        try {
            sha256 = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException impossibleOnNormalJdk) {
            throw new IllegalStateException("Missing SHA-256", impossibleOnNormalJdk);
        }

        Files.createDirectories(serverControlledRoot);
        Path temporary = Files.createTempFile(
            serverControlledRoot, ".upload-", ".part");

        boolean moved = false;
        try {
            byte[] buffer = new byte[64 * 1024];
            long total = 0;

            try (OutputStream output = Files.newOutputStream(
                    temporary,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {

                int count;
                while ((count = source.read(buffer)) != -1) {
                    if (count == 0) {
                        continue;
                    }
                    // Check before adding to avoid overflow.
                    if (count > maxBytes - total) {
                        throw new IOException("File exceeds allowed limit");
                    }

                    output.write(buffer, 0, count);
                    sha256.update(buffer, 0, count);
                    total += count;
                }
            }

            String key = UUID.randomUUID().toString() + ".bin";
            Path target = serverControlledRoot.resolve(key);

            // Fail if provider does not support atomic move.
            // Handle name collisions if target could already exist.
            Files.move(
                temporary,
                target,
                StandardCopyOption.ATOMIC_MOVE
            );
            moved = true;

            return new StoredFile(
                key,
                total,
                HexFormat.of().formatHex(sha256.digest())
            );
        } finally {
            if (!moved) {
                Files.deleteIfExists(temporary);
            }
        }
    }
}
~~~

Invocation example, where `source` comes from the HTTP layer and is closed by the caller:

~~~java
long maxBytes = 20L * 1024 * 1024;
BinaryFileStore.StoredFile result =
    BinaryFileStore.store(source, uploadRoot, maxBytes);

System.out.println(result.objectKey());
System.out.println(result.sizeBytes());
System.out.println(result.sha256Hex());
~~~

**Important limitations of this example:**

1. The code handles **only writing the payload**: it does not persist DB metadata, check authorization, detect MIME types, or scan for malicious content.
2. `source` lifecycle belongs to the caller. Never derive `serverControlledRoot` or `objectKey` from client-supplied paths or filenames.
3. Writing a temporary file via `Files.createTempFile` followed by atomic move (where filesystem-supported) helps prevent readers from seeing partially written target files. **Atomic move does not guarantee durability across power loss**; use `fsync`/force and directory metadata synchronization per OS/filesystem semantics, plus backups/recovery if business requires.
4. This example chooses to **fail if atomic move is unsupported** rather than silently degrading to a weaker operation. Distributed/object storage uses different publication mechanics.
5. SHA-256 is computed over the **original uploaded bytes**. If later compressed, encrypted, or transcoded, specify which data version the hash applies to.
6. Random UUIDs reduce collision risk, yet do not replace authorization, destination collision checks, or request deduplication. Where strict uniqueness is needed, enforce key uniqueness and conflict handling; do not rely solely on `ATOMIC_MOVE` overwrite semantics, which vary by provider.
7. Network resources and upload latency still depend on timeouts, backpressure, and client upload rates. The code does not claim total application memory is constant.

If using Spring MVC, Jakarta Servlet, or another framework, inspect framework upload limits and multipart buffering settings before assuming streaming behavior.

## 9. When Payloads Live in the Database: JDBC and Binary Streams

JDBC can stream binary content using `PreparedStatement.setBinaryStream()` or `ResultSet.getBinaryStream()`. Example using the `file_blobs` PostgreSQL table from earlier:

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.util.UUID;
import javax.sql.DataSource;

// validatedFile is a staged and validated file.
void insertBlob(
    DataSource dataSource,
    UUID fileId,
    Path validatedFile
) throws Exception {
    long knownSize = Files.size(validatedFile);
    String sql = "INSERT INTO file_blobs (file_id, content) VALUES (?, ?)";

    try (InputStream source = Files.newInputStream(validatedFile);
         Connection connection = dataSource.getConnection();
         PreparedStatement statement =
             connection.prepareStatement(sql)) {

        statement.setObject(1, fileId);
        statement.setBinaryStream(2, source, knownSize);
        statement.executeUpdate();
    }
}
~~~

This snippet illustrates streaming into the DB. Transaction commit behavior depends on `autoCommit` or the transaction manager; if metadata must be written together, wrap both in the same transaction and verify rollback behavior.

**Note:** an API named `setBinaryStream` does not guarantee the database driver avoids buffering the whole payload internally at some stage. Verify actual streaming behavior and limits for your driver, engine, connection, and configuration.

On read, `getBinaryStream()` can stream bytes back to the response in chunks instead of loading an entire `byte[]`. Keep `ResultSet`, statement, and connection open throughout reading; never return an `InputStream` tied to a closed connection and attempt to read it later at the HTTP layer.

### Avoid Accidentally Fetching Payloads via ORM

An entity carrying `@Lob byte[] content` can trigger large memory allocations or unexpected SQL reads when loading entities. Actual fetch behavior depends on the JPA provider and bytecode enhancement; never assume `@Basic(fetch = LAZY)` guarantees payloads are never loaded eagerly.

When listing files, use **metadata projections/DTOs** and fetch binary content exclusively in download endpoints. ORMs do not eliminate I/O, connection, locking, or BLOB storage costs.

## 10. Chunking, Multipart Uploads, and Byte-Range Reads

For huge payloads, a single uninterrupted request can break due to network drops or timeouts. **Chunking** splits bytes into numbered or offset-tagged pieces for transport, storage, and verification.

For example, a **1 GiB** file split into **8 MiB** chunks yields:

`1 GiB / 8 MiB = 128 parts.`

~~~text
Original file: [ chunk 0 ][ chunk 1 ][ chunk 2 ] ... [ chunk 127 ]
                0..8MiB   8..16MiB  16..24MiB          ...
~~~

Metadata for an upload session may track:

- `upload_id` and session ownership.
- `expected_total_size` and per-part size/index.
- Received parts list, offsets/part numbers, per-part checksums where applicable.
- Status: `INITIATED`, `UPLOADING`, `ASSEMBLING`, `READY`, or `ABORTED`.
- Session expiration and cleanup rules for incomplete uploads.

**Key design details:**

1. Parts must have **explicit identifiers and ordering**; receiving part 3 twice must be handled idempotently on retry, never appended twice.
2. Verify total byte count, part count, whole-object hash, and integrity before publishing.
3. With parallel uploads, **arrival order** can differ from **assembly order**; never infer order from network timestamps.
4. When clients disconnect mid-upload, enforce TTLs and cleanup jobs so abandoned parts do not accumulate indefinitely.
5. Object store multipart APIs impose min/max part sizes and max part counts; check your provider's limits.

**Byte-range reads** are a separate concept: clients request only a slice of an object, e.g., for video seeking or resuming downloads. HTTP supports `Range` requests and `206 Partial Content` responses when implemented. Never assume "multipart upload" automatically implies range-read downloads are supported.

For large videos, storing files in object storage behind a range-capable cache/CDN avoids transferring entire payloads when users seek to one segment. For tiny files or whole-file workloads, adding chunking complexity brings little benefit.

## 11. Hashes, Checksums, and Integrity

On upload, applications often ask: "Do the stored bytes match the received bytes?" A common tool is a cryptographic fingerprint:

~~~text
SHA-256(payload bytes) -> 256 bits -> 64 hex characters
~~~

Java example reading in blocks and updating a digest:

~~~java
MessageDigest digest = MessageDigest.getInstance("SHA-256");
byte[] buffer = new byte[64 * 1024];

int n;
while ((n = source.read(buffer)) != -1) {
    if (n > 0) {
        digest.update(buffer, 0, n);
        // Also process/write n bytes if needed.
    }
}

String sha256Hex = HexFormat.of().formatHex(digest.digest());
~~~

This snippet requires importing `MessageDigest`, `HexFormat`, and handling `NoSuchAlgorithmException` per application conventions. If already using `BinaryFileStore` above, do not hash a second time in the same upload stream.

Easily confused concepts:

| Concept | Purpose | Limitation |
| --- | --- | --- |
| **Checksum** | Detects accidental data corruption | Does not stop an attacker who can alter both data and checksum |
| **Cryptographic hash (SHA-256)** | Strong byte fingerprint for cross-checking content | Does not authenticate who created the data or whether it is safe |
| **HMAC** | Verifies integrity and origin via shared secret key | Requires key management and verification protocol |
| **Digital signature** | Verifies signer identity and integrity via public-key crypto | Depends on key trust, certificates, and verification policy |
| **Encryption** | Protects confidentiality, optionally with integrity under AEAD | Does not automatically enforce application-level access control |

Storing hashes in metadata helps verify downloads and backup restores. However, for sensitive files, **exposing content hashes as public keys or cross-user deduplication tokens** can leak whether two users uploaded the exact same document. Evaluate the threat model before designing cross-account deduplication.

**Which bytes are hashed?** If an image is recompressed or a PDF converted, the processed file has a different hash from the uploaded file. Keep separate metadata for **original**, **transformed**, and **thumbnail** variants—each with its own size, type, hash, and lifecycle when needed.

## 12. Consistency Between the Metadata DB and Object Storage

A single database transaction cannot automatically make two independent systems commit atomically. For example:

- Object upload succeeds, yet the metadata `INSERT` fails: leaving an **orphaned object**.
- DB metadata commits, yet the object PUT fails: leaving a **dangling reference to a missing payload**.
- DB delete succeeds, yet object DELETE fails: bytes remain in storage even though invisible in the API.
- Connection drops right after PUT/COMMIT: the client cannot tell if the operation completed and may retry.

A practical strategy is **state management and reconciliation**:

1. Attach an `upload_id` or **idempotency key** to the request.
2. Insert a `PENDING` record—not downloadable as a ready file.
3. Upload content to a staging key; measure byte count and hash, verify completion.
4. Run format and security validation per policy.
5. Move/publish the object if needed, then commit `READY` metadata in the DB.
6. Run periodic jobs scanning expired `PENDING` rows and unreferenced objects; clean up per state and retention rules.
7. On retries with the same idempotency key, inspect existing state before creating new side effects.

Step 5 can still fail halfway, so **reconciliation** must continuously detect and repair inconsistent states. Never promise "exactly once" just because there is an upload endpoint; design idempotency and handle uncertain outcomes.

### Safe Deletion and Versioning

Logical deletion typically starts by **revoking visibility/access** in metadata. Physical deletion can follow asynchronously via workers/jobs based on retention and authorization. In versioned object stores, DELETE may only create a *delete marker* while old versions remain; complete erasure must account for versioning, lifecycle, and backup policies.

When replacing live content:

- Write a **new versioned object key**, verify it, then atomically swap the metadata reference.
- Use **optimistic locking** via metadata `version` when concurrent updates occur.
- Do not delete the old version until the new version is verified if rollback is required.
- If using caches/CDNs, invalidate or use versioned URLs to prevent serving stale content.

## 13. File and Metadata Security

Binary uploads accept **untrusted input**. Alongside authentication and authorization, define strict rules per file type:

**Authentication and authorization.** Every upload, metadata read, download, replacement, and delete must enforce owner/order permissions. Never rely on unguessable object keys as access control.

**Safe filenames.** Original filenames can contain `../`, path separators, control characters, or display-breaking strings. Treat them strictly as sanitized/bounded display strings; **never use them directly as filesystem paths**, object keys, or unescaped HTML.

**Trustworthy file types.** Verify more than one signal: client-declared MIME, format signatures, proper parsers, and strict allowlists. Parsers must be kept patched and resource-bounded because malformed or weaponized files can exploit parser bugs.

**Size and resource limits.** Never trust `Content-Length` alone. Enforce byte limits while streaming, and cap decompression output, pixel counts, page counts, and processing time. Small compressed files can expand into massive payloads (*decompression bombs*).

**Malware scanning and active content.** Scan prior to `READY` if policy requires; HTML, SVG, PDF, or text files can execute active content in clients. Serve appropriately with `Content-Disposition: attachment`, `X-Content-Type-Options: nosniff`, accurate `Content-Type`, and isolated origins; never render arbitrary user uploads inline by default.

**Sensitive data in metadata.** Filenames, EXIF tags, creation timestamps, coordinates, or descriptions can leak personal details. Persist and expose only necessary fields. Protect both metadata and payloads via access control, TLS, encryption at rest, and proper key management.

**Time-limited signed URLs.** With object storage, applications can issue short-lived signed download URLs after checking permissions. Such URLs act as temporary bearer capabilities; keep them out of public logs, avoid overly long TTLs, and consider provider revocation behavior.

**Integrity does not equal antivirus.** A valid SHA-256 only confirms bytes match the expected digest under trust assumptions—not that the file is benign.

## 14. Performance and Design Optimization

Large payloads create different pressures from small metadata rows. For instance, **10,000 files averaging 20 MB** total roughly **200 GB** of payload before accounting for replication, versioning, metadata, backups, and overhead.

### Java Memory and Connections

- Avoid reading whole files into `byte[]` unnecessarily.
- Audit buffering in HTTP servers/frameworks, servlet multipart parsers, JDBC drivers, and object storage SDKs.
- Use streaming and backpressure; bound concurrent uploads to avoid exhausting RAM, file descriptors, or connection pools.
- Separate long upload transfer timeouts from short metadata query timeouts.
- Monitor concurrent uploads and DB connection hold times. Never hold a DB transaction open across a slow client upload if the workflow can separate steps.

### Database Costs

- List queries read only metadata; never fetch BLOBs.
- Index actual filter predicates: owner, order, state, created_at.
- Consider how large DB BLOBs inflate table size, WAL volume, replication lag, and backup/restore times.
- Benchmark reads/writes across varied file sizes rather than just tiny samples.
- If metadata updates frequently, avoid rewriting large binary content just to change a display name.

### Throughput and Bandwidth

- Optimize **downloads** with streaming and byte-range support for video seeking or resumable downloads.
- CDNs/caches suit immutable or infrequently changing authorized content; provide invalidation on replacements or permission revocations.
- Most JPEGs, MP4s, and PDFs are already compressed; re-compressing wastes CPU, saves little space, and complicates byte-range reads.
- Generate derived variants such as thumbnails for image lists instead of fetching multi-megabyte originals for small icons.

### Capacity and Lifecycle

Plan upfront:

| Requirement | Design Question |
| --- | --- |
| Growth | How many files and GiB are added per day? |
| Retention | How long must files and old versions be kept? |
| Backup/restore | To what point must metadata and payloads restore consistently? |
| Deduplication | Can bytes be shared across owners, and who may delete? |
| Data migration | Can buckets/keys change while keeping `id` and APIs stable? |
| Auditing | Must downloads, replacements, and deletions be logged? |
| Cost | What are storage, request, egress, background processing, and restore costs? |

## 15. Testing and Operational Observability

A binary storage design should be tested across **content**, **metadata**, **mid-flight failures**, and **unauthorized access**.

High-value tests:

1. **Byte round trip:** upload a file, download it, verify SHA-256 and exact byte count; test 0-byte files if allowed, near-limit, and over-limit files.
2. **Distrust client metadata:** submit filenames with path traversal characters, spoofed `Content-Type`, and mismatched `Content-Length` to verify server-side limits.
3. **Upload failures:** drop connections mid-transfer, hit disk/quota failures, time out object store writes; confirm no `READY` file exists with incomplete payload.
4. **Metadata transaction failures:** object stored while DB commit fails; verify orphan cleanup and retry safety.
5. **Duplicate requests:** resend the same `upload_id`/idempotency key and confirm no duplicate business entities are created.
6. **Authorization:** other users cannot download or view metadata without permission; temporary URLs expire per policy.
7. **Range reads:** test offsets, lengths, invalid range errors, and consistency when objects change versions.
8. **Recovery:** restore DB metadata and payloads from backups, then reconcile references and hashes on a representative sample.

Metrics to collect:

| Metric Group | Examples |
| --- | --- |
| Upload | Success/failure counts, bytes/sec, p95/p99 upload duration |
| Validation | Oversized rejections, invalid format counts, policy rejections |
| State | Stale `PENDING` count, `READY`, `REJECTED`, orphaned objects |
| Access | Download counts, latency, bandwidth, access denials |
| Storage | Usage by type and tenant, error rates, retries, quota limits |
| Integrity | Checksum/hash mismatch counts, payload read errors, restore errors |

Never put **filenames, signed URL tokens, customer data, or sensitive object keys** into high-cardinality metric labels or public logs. Use opaque IDs for tracing per privacy policies, and separate operational privileges from content-read privileges.

## 16. Common Misconceptions

**"BLOB is a file format like PNG or PDF."** No. BLOB describes a large binary value; its bytes can encode many different formats.

**"Having MIME metadata guarantees a valid file."** No. MIME can be client-spoofed; validate actual content and handle untrusted data safely.

**"Base64 makes data smaller and more secure."** False. Base64 expands size and is not encryption.

**"Using `InputStream` guarantees low RAM usage."** Not necessarily. Frameworks, drivers, or SDKs may buffer internally; verify the full data path.

**"A SHA-256 hash proves a file is virus-free."** False. Hashing verifies byte equality, not whether content is benign.

**"If the object upload succeeds, DB metadata commits automatically."** False. Two independent stores need explicit coordination and reconciliation.

**"Putting the entire payload on one entity is always simple and fast."** No. It risks loading unwanted bytes, inflating I/O and RAM, and hurting list queries and backups.

**"A UUID object key is enough authorization for downloads."** False. APIs must enforce access checks, and object storage must have strict access policies.

**"Deleting the metadata row means the bytes are gone forever."** Not necessarily. Versions, replicas, caches, backups, or orphaned objects may remain.

**"ETag is always MD5."** False. Never rely on ETag as a content checksum unless the storage contract guarantees it.

## 17. Self-Check Questions and Exercises

**Question 1.** Two users upload PDFs with identical bytes under different access permissions. Should they merge into a single business record just because `sha256_hex` matches?

**Answer:** No. Content hashes may inform payload deduplication, yet permissions, owners, metadata, and deletion policies remain distinct business entities. Sharing payloads also requires reference counting, lifecycle management, and security threat analysis.

**Question 2.** An API receives JSON containing a Base64 string of a 500 MiB video. What risks apply?

**Answer:** Payload size grows substantially and risks buffering multiple copies in RAM. Prefer streaming binary/multipart uploads or controlled direct uploads, enforce real byte limits, and separate upload completion from `READY` status.

**Question 3.** The database has a `READY` metadata record, yet object storage returns 404. What should the system do?

**Answer:** Never return an empty file as success. Return an appropriate error, log/alert the incident, reconcile metadata against storage, investigate retries/replication/versioning, and restore or transition status per policy.

**Question 4.** A client sends a file named `../../admin.pdf` with `Content-Type: application/pdf`. Can either field be trusted for storage paths or validity?

**Answer:** No. The server must generate safe paths/object keys, sanitize names strictly for display, and verify actual format and upload bounds per policy.

**Question 5.** Why store `size_bytes`, `sha256_hex`, and `detected_media_type` together in metadata?

**Answer:** The three serve distinct purposes: enforcing size limits, verifying byte identity, and determining safe processing formats. None replaces the others or certifies content is benign.

**Question 6.** Why does object storage often require a `PENDING` state even when SQL tables have transactions?

**Answer:** A SQL transaction does not cover writing bytes to an external object store. `PENDING` prevents exposing a file as ready before its payload completes and passes verification.

**Exercise A — Metadata design:** Write a schema for order attachments with `id`, `order_id`, `owner_id`, `object_key`, `size_bytes`, `sha256_hex`, `media_type`, `state`, and timestamps. Propose keys, constraints, and an index for "20 newest READY files of an order."

**Exercise B — Upload testing:** Design test cases for 0-byte, 19 MiB, 20 MiB, and 21 MiB uploads under a 20 MiB limit. Test dropping the network at 50%, spoofing MIME types, and resending the same request ID. Describe expected metadata, payload, and cleanup outcomes.

**Exercise C — Architecture selection:** Compare PostgreSQL BLOBs vs. object storage for a service holding 1 million images (4 MiB average) needing thumbnails, per-customer permissions, bulk downloads, and disaster recovery. Propose where metadata and payloads live, how to prevent orphaned objects, how to prevent data loss, and which performance metrics to measure.

**Exercise D — Recovery:** Suppose DB metadata backups run at 02:00 while payload backups run at 02:05. Identify reference mismatches that can occur and propose consistent snapshot procedures or post-restore reconciliation.

When designing persistence for large binary data, always separate **content bytes**, **metadata**, **business identifiers**, **processing states**, and **access controls**. This separation lets Java applications pick the right store, stream bytes efficiently, keep references consistent, and recover reliably from failures.
