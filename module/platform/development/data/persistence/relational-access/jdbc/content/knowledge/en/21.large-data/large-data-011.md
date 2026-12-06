# Evaluating Storing Data in the Database vs. Storing Externally with References

## 1. The Large Data Storage Decision in JDBC Applications

Java applications using **JDBC** can store structured data in a relational database via `DataSource`, `Connection`, and `PreparedStatement`, then read it with `ResultSet`. For large data such as images, PDFs, video files, document copies, or long text content, architects must also decide whether to **store the content itself inside the database** or **store the content in an external storage system and keep only a reference in the database**.

Both approaches are valid in different scenarios:

1. **Store in DB:** binary content lives in a `BLOB`/`VARBINARY` column (or equivalent type); long text can use `CLOB`/`TEXT`. JDBC reads/writes via `setBinaryStream()`, `getBinaryStream()`, `setCharacterStream()`, or `getCharacterStream()`.
2. **Store externally:** content is uploaded to object storage or an application-managed filesystem; the relational table keeps `document_id`, `storage_key`, object version, size, checksum, state, and required metadata. JDBC manages only the metadata row and reference.

Business example: a contract document system. Transactional data (customers, contracts, approval states) requires SQL querying; attachments may be several megabytes or larger. As scale grows, routing every backup, replica, and query through a database holding all binary payloads can carry vastly different operational costs compared to storing files in object storage.

**Learning objectives:** understand the decision criteria between both options; use JDBC streaming to handle BLOBs; design safe references when storing externally; handle consistency across two systems that do not share a transaction; and evaluate performance, security, backup, recovery, and deletion.

## 2. Distinguishing Business Data, Metadata, and Large Payloads

Separate three categories of information:

- **Business data:** which contract the document belongs to, owner, read permissions, approval status, retention period.
- **File metadata:** byte size, verified content type, checksum, creation timestamp, readiness state, storage version.
- **Content (payload):** the actual bytes of a PDF, image, video, or large text body.

If storing payloads in the DB, all three can be managed inside one DBMS. If storing externally, the table still needs attributes linking the file cleanly to business entities; **never store just an arbitrary URL**.

```mermaid
flowchart LR
    App["Java Application"] --> Jdbc["JDBC / DataSource"]
    Jdbc --> Db["Relational Database"]
    App --> Store["Object storage"]
    Db --> Meta["Metadata: id, storage_key, version, size, checksum, status"]
    Store --> Payload["Payload: PDF, image, video, large file"]
    Meta -. "Referenced by key/version" .-> Payload
```

This architecture assigns querying and relational integrity to the DB; the payload store handles byte storage, durability, replication, and delivery. The link between them is a **controlled reference**, usually an immutable application-generated object key.

## 3. Comparison Table of the Two Approaches

| Criterion | Payload in DB | Payload outside DB, keeping reference |
|---|---|---|
| Transactions alongside business data | Can share one DB transaction for metadata and payload when storage engine supports it. | No JDBC transaction spans object storage; requires state machines and recovery. |
| SQL querying | Metadata and some data types can be queried in the DB. | SQL queries metadata only; cannot directly search bytes in object storage. |
| DB size, replicas, and backups | Payloads enlarge DB size, logs, replicas, and backup/restore times. | DB stays smaller; payloads require separate backup/retention and recovery policies. |
| Content access | Can stream through JDBC. | Can download via SDK, gateway, or time-limited signed URLs. |
| File transfer scalability | Increases I/O and network load through DB/connection pool. | Offloads content traffic from DB, leveraging object storage/CDN where appropriate. |
| Operational overhead | Simplifies consistency, though potentially costly at large volumes. | Adds metadata, object lifecycle, access policies, and two-system reconciliation. |
| API sharing | Backend usually reads from DB and streams to clients. | Can allow clients to download directly via short-lived signed URLs after authorization. |
| Deletion and recovery | Can roll back uncommitted DB changes; backups restore as one system. | Deleting DB and deleting object are two steps; must handle orphan files or broken references. |
| Latency | Suits small/medium payloads and moderate access rates, depending on DB load. | Efficient for large payloads or high distribution, though adds a hop through external storage. |
| Security | Leverages DB permissions, encryption, and application access checks. | Requires additional bucket/container policies, object keys, signed URLs, encryption, and storage IAM. |

**There is no universal megabyte threshold.** An application storing only a handful of 20 MB files needing simple transactions may choose the DB; a system storing millions of videos or serving downloads at scale leans toward external storage. Base the decision on total volume, read/write frequency, consistency needs, backup constraints, DB limits, and measured costs.

## 4. Option A: Storing BLOB/CLOB Directly in the Database

For binary data, file metadata and payload can reside in one table. The example below uses `BLOB` syntax compatible with systems like MySQL; PostgreSQL typically uses `BYTEA` for inline binary bytes, and size limits/LOB mechanisms vary across DBs.

```sql
CREATE TABLE document_blobs (
    id           BIGINT PRIMARY KEY,
    filename     VARCHAR(255) NOT NULL,
    content_type VARCHAR(150) NOT NULL,
    byte_size    BIGINT NOT NULL,
    payload      BLOB NOT NULL,
    created_at   TIMESTAMP NOT NULL
);
```

In MySQL specifically, standard `BLOB` has a relatively small capacity limit (roughly 64 KiB); larger payloads require `MEDIUMBLOB` or `LONGBLOB`, along with configuration/driver limits. PostgreSQL uses `BYTEA` with its own limits and storage mechanics. Therefore, **do not take this illustrative schema as proof that any large file fits into a `BLOB` column**.

When storing content in the table, business data and payload can be updated in the same JDBC transaction, for example:

```text
BEGIN TRANSACTION
  INSERT INTO documents ...
  INSERT INTO document_blobs ... (payload)
  UPDATE document_status ...
COMMIT
```

When all involved tables and statements obey DB transaction semantics, `rollback()` reverts uncommitted changes to both metadata and payload. This is a major advantage when strict consistency matters and file sizes remain within DB capabilities.

However, tables holding large payloads can make transaction logs, backups, replication, I/O, and data migrations heavier. Actual impact depends on the storage engine, configuration, data types, and how the driver handles streams.

### 4.1. Writing data via `PreparedStatement.setBinaryStream()`

```java
import java.io.InputStream;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class BlobDocumentRepository {
    private final DataSource dataSource;

    public BlobDocumentRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void insert(
            long id, String filename, String contentType,
            long byteSize, InputStream source) throws SQLException {

        if (id <= 0 || byteSize < 0 || source == null) {
            throw new IllegalArgumentException("Invalid document input");
        }

        String sql = """
                INSERT INTO document_blobs
                    (id, filename, content_type, byte_size,
                     payload, created_at)
                VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, id);
            ps.setString(2, filename);
            ps.setString(3, contentType);
            ps.setLong(4, byteSize);
            ps.setBinaryStream(5, source, byteSize);

            int inserted = ps.executeUpdate();
            if (inserted != 1) {
                throw new SQLException(
                        "Expected exactly one inserted document");
            }
        }
        // InputStream is owned by caller; method does not close source.
    }
}
```

Key takeaways:

1. `setBinaryStream(5, source, byteSize)` supplies the driver with the byte stream and its known size. Depending on implementation, the driver may truly stream, buffer, or spill to temp files; the API name alone does not guarantee constant RAM usage.
2. `executeUpdate() == 1` verifies exactly one row was inserted. When `autoCommit = false`, wait for the transaction owner to call `commit()` before considering the data durably saved.
3. Never load the whole file via `Files.readAllBytes()` or `InputStream.readAllBytes()` when the goal is saving memory on large payloads.
4. Enforce size limits, file formats, write permissions, and actual size checks. `byteSize` must match the exact byte count emitted by the stream; missing or excess bytes must be caught per application/driver contract.
5. This example assumes the caller has validated and sanitized `filename` and `contentType`. Never trust browser-declared MIME types blindly and never use the original filename as a filesystem path.

### 4.2. Reading a BLOB via `ResultSet.getBinaryStream()`

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

// Additional method inside BlobDocumentRepository.
public boolean streamTo(long id, OutputStream destination)
        throws SQLException, IOException {
    String sql = "SELECT payload FROM document_blobs WHERE id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setLong(1, id);

        try (ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                return false;
            }
            try (InputStream data = rs.getBinaryStream("payload")) {
                if (data == null) {
                    throw new SQLException("Unexpected NULL payload");
                }
                data.transferTo(destination);
            }
        }
        return true;
    }
}
```

`getBinaryStream()` allows streaming retrieval. **You must finish reading the stream while `ResultSet`, `PreparedStatement`, and `Connection` remain open**; never return a connection-dependent `InputStream` out of the repository after closing the connection. `destination` is owned by the caller, so the example does not close it.

This snippet illustrates the read path; production applications must verify document access permissions before streaming bytes and handle mid-transfer client disconnects. When using `BLOB`/`CLOB` via `getBlob()` or `getClob()`, also manage LOB resource lifecycles and `free()` per JDBC/driver rules.

### 4.3. Long text content: `CLOB` and character streams

When data is large text needing **character** semantics rather than raw-byte preservation, JDBC offers these APIs:

```java
// When column long_text is CLOB or an equivalent text type.
ps.setCharacterStream(2, reader, characterCount);

// After SELECT:
try (java.io.Reader reader = rs.getCharacterStream("long_text")) {
    // Read characters incrementally; no need to load everything into String.
}
```

Note that `characterCount` is the **character** count, not UTF-8 byte count. For PDFs, images, videos, or files requiring exact byte fidelity, use the binary path rather than passing through `Reader`/`Writer`.

## 5. Option B: Keeping Only a Reference in the DB

With object storage, payloads do not reside in SQL rows. Instead, the table must describe enough information to locate, verify, authorize, and manage object lifecycles.

```sql
CREATE TABLE document_objects (
    id              VARCHAR(36) PRIMARY KEY,
    storage_key     VARCHAR(300) NOT NULL UNIQUE,
    storage_version VARCHAR(180),
    byte_size       BIGINT NOT NULL,
    sha256_hex      CHAR(64),
    content_type    VARCHAR(150) NOT NULL,
    state           VARCHAR(20) NOT NULL,
    created_at      TIMESTAMP NOT NULL,
    updated_at      TIMESTAMP NOT NULL
);
```

This table is only an illustrative schema; production systems can add owner/tenant, contract ID, malware scan status, retention, data classification, and `CHECK` constraints on state.

| Attribute | Purpose |
|---|---|
| `id` | Document identifier referenced by business tables and APIs. |
| `storage_key` | Internal key used to locate the object; not necessarily a public URL. |
| `storage_version` | Version/version ID if storage provides versioning. |
| `byte_size` | Limit checks, reconciliation, and size display. |
| `sha256_hex` | Content integrity verification when computed and checked over actual bytes. |
| `content_type` | Format hint for serving downloads; not proof that the content is safe. |
| `state` | Drives lifecycle: `PENDING`, `READY`, `FAILED`, `DELETING`, ... |
| `created_at`, `updated_at` | Supports auditing, cleanup of failed records, and retention policies. |

Generate `storage_key` to be **random, unpredictable, and content-stable** (e.g., `documents/<uuid>`), never building paths from user-supplied filenames. Objects should be treated as **immutable**: when replacing content, allocate a new key or version instead of silently overwriting bytes while the DB row still points to old metadata.

**Do not store long-lived signed URLs** as DB references. Signed URLs can expire or embed temporary access credentials; keep internal keys and mint short-lived URLs after authorization checks if your architecture permits direct downloads.

## 6. Consistency Challenge: JDBC Transactions Do Not Cover Object Storage

This is the hardest difference between the two approaches.

If you execute in this order:

```text
1. Upload file to object storage.
2. INSERT metadata referencing the file into the database.
```

and step 2 fails, the file exists in object storage with **no DB row referencing it**: that is an **orphan object**.

If you reverse the order:

```text
1. INSERT metadata into the database.
2. Upload file to object storage.
```

and step 2 fails, the database holds a **dangling reference** (a reference pointing to no usable payload).

`Connection.rollback()` only undoes work inside the JDBC transaction; **it does not delete already-uploaded content**. Likewise, `commit()` does not cause object storage to participate in the database's ACID guarantees.

### 6.1. Using intermediate states to avoid publishing unready documents

A pragmatic approach:

```mermaid
flowchart TD
    Start["Receive save document request"] --> Validate["Check permissions, file type, size limits"]
    Validate --> Pending["DB: INSERT metadata state=PENDING"]
    Pending --> Upload["Upload payload to object storage"]
    Upload --> Check{"Upload confirmed successful?"}
    Check -->|No| Retry["Keep PENDING for retry/cleanup, report incomplete"]
    Check -->|Yes| Ready["DB: UPDATE metadata state=READY, version/checksum"]
    Ready --> DbOk{"UPDATE metadata succeeded?"}
    DbOk -->|No/uncertain| Reconcile["Reconcile; do not blindly assume object must be deleted"]
    DbOk -->|Yes| Publish["Allow downloading READY document"]
```

Meaning of each state:

- **`PENDING`:** record exists, yet payload is not yet confirmed available to users. Download queries **exclude these rows**.
- **`READY`:** application received the upload receipt, saved complete metadata, and confirmed the DB persisted the ready state.
- **`FAILED` or pending-cleanup states:** depending on design, indicate an upload could not finish after retries. Never automatically delete a reference needing recovery while DB state remains uncertain.
- **`DELETING`:** marks an object for deletion; a background job deletes the actual file (with proper authorization) and then finishes removing/updating metadata. To avoid deleting data still in use, factor in reference counts, versioning, and retention policies.

### 6.2. Failure modes to plan for

| Failure mode | Possible state | Handling approach |
|---|---|---|
| `INSERT PENDING` fails | No metadata and no upload | Return error; do not invoke upload. |
| Upload fails after `PENDING` committed | `PENDING` row exists; file may be absent or partial | Controlled retry or temp-object cleanup via reconciliation task. |
| Upload succeeds, `UPDATE READY` fails | Object exists, DB still `PENDING` | Reconcile by key, checksum/size, and DB state; keep downloads disabled. |
| Connection drops while updating `READY` | Uncertain whether DB committed `READY` | Re-read state over a fresh connection before deciding to retry/delete. |
| DB is `READY`, yet storage is unreachable | Temporary broken access or storage outage | Retry reads, raise operational alerts, and recover; never serve bogus content. |
| Delete requested while upload is in flight | Race between state and new file | Use state locks, versions, `WHERE` guards, and lifecycle cleanup. |

This approach **does not create a distributed transaction** across DB and object storage. It manages consistency as a multi-step, recoverable workflow. Larger systems often add job queues, outboxes, orphan-cleanup jobs, periodic reconciliation, and idempotency checks.

## 7. Java Example: JDBC Metadata and Object Storage Adapter

JDBC defines no object storage API. Applications must use a dedicated SDK or interface for the file store, then pair it with JDBC to manage metadata.

To keep the example vendor-neutral, we define an adapter contract. The `ObjectStorage` implementation handles transferring data, verifying completion, checking byte counts/checksums, and managing keys/versions for the chosen storage backend.

```java
import java.io.IOException;
import java.io.InputStream;

interface ObjectStorage {
    UploadReceipt put(String key, InputStream source, long expectedSize)
            throws IOException;

    InputStream open(String key, String version)
            throws IOException;

    void delete(String key, String version)
            throws IOException;
}

record UploadReceipt(String version, long bytesWritten, String sha256Hex) {}
```

This is an **illustrative interface**, not a built-in JDBC API. `sha256Hex` must be the SHA-256 digest of the transferred bytes, computed and verified accurately by the adapter; **never blindly substitute storage ETags for SHA-256**, because ETags can vary with multipart uploads or provider rules.

### 7.1. Write `PENDING`, upload, then transition to `READY`

```java
import java.io.IOException;
import java.io.InputStream;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Types;
import java.util.Objects;
import java.util.UUID;
import javax.sql.DataSource;

public final class ExternalDocumentService {
    private final DataSource dataSource;
    private final ObjectStorage storage;

    public ExternalDocumentService(
            DataSource dataSource, ObjectStorage storage) {
        this.dataSource = Objects.requireNonNull(dataSource);
        this.storage = Objects.requireNonNull(storage);
    }

    public String upload(
            String contentType, long size, InputStream source)
            throws SQLException, IOException {
        if (source == null || contentType == null
                || contentType.isBlank() || size < 0) {
            throw new IllegalArgumentException("Invalid upload input");
        }

        // In production: check permissions, MIME, size limits,
        // security scans, and business constraints before publishing.
        String id = UUID.randomUUID().toString();
        String key = "documents/" + id;

        // Step 1: create PENDING metadata.
        // Example assumes DataSource provides auto-commit connections.
        String insert = """
                INSERT INTO document_objects
                    (id, storage_key, storage_version,
                     byte_size, sha256_hex, content_type,
                     state, created_at, updated_at)
                VALUES (?, ?, NULL, ?, NULL, ?,
                        'PENDING', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                """;
        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(insert)) {
            if (!connection.getAutoCommit()) {
                throw new SQLException("Expected auto-commit connection");
            }
            ps.setString(1, id);
            ps.setString(2, key);
            ps.setLong(3, size);
            ps.setString(4, contentType);
            if (ps.executeUpdate() != 1) {
                throw new SQLException("Cannot create PENDING metadata");
            }
        }

        // Step 2: upload data. JDBC cannot roll back this step.
        // On failure, the PENDING record remains for reconciliation/cleanup.
        UploadReceipt receipt = storage.put(key, source, size);
        if (receipt == null || receipt.bytesWritten() != size
                || receipt.sha256Hex() == null
                || !receipt.sha256Hex().matches("[a-fA-F0-9]{64}")) {
            throw new IOException("Upload verification failed");
        }

        // Step 3: transition to READY only after adapter confirms upload.
        String update = """
                UPDATE document_objects
                SET storage_version = ?,
                    sha256_hex = ?,
                    state = 'READY',
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                  AND storage_key = ?
                  AND state = 'PENDING'
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(update)) {
            if (!connection.getAutoCommit()) {
                throw new SQLException("Expected auto-commit connection");
            }
            if (receipt.version() == null) {
                ps.setNull(1, Types.VARCHAR);
            } else {
                ps.setString(1, receipt.version());
            }
            ps.setString(2, receipt.sha256Hex());
            ps.setString(3, id);
            ps.setString(4, key);
            if (ps.executeUpdate() != 1) {
                throw new SQLException("Cannot mark document READY");
            }
        }
        return id;
    }
}
```

Limitations to understand before adapting this example to production:

1. Both SQL statements run on separate auto-commit connections so `PENDING` is persisted before starting the upload. **No single transaction** spans both the DB and object storage.
2. `contentType` is passed in purely to illustrate the contract. Before publishing content, the system must verify actual content type, byte limits, upload policies, and user permissions.
3. `ObjectStorage.put(...)` must verify transferred data and byte count. If the service blindly trusts client-reported size without counting actual bytes, `byte_size` cannot be trusted.
4. When an upload is interrupted, `PENDING` may linger; background jobs inspect update timestamps and state to retry, mark failed, or clean up temporary objects. Do not delete the file immediately inside `catch`, since you may not know whether `UPDATE READY` committed.
5. If storage does not support versioning, `storage_version` may be null, yet keys must be protected from overwrites by users or unexpected re-uploads. The adapter should support create-only preconditions or immutability checks.
6. Publish documents only when metadata is `READY`. This example omits user authentication, malware scanning, outboxes, reconciliation jobs, and idempotency policies; those components are needed depending on operational requirements.

### 7.2. Reading a `READY` document

To retrieve a file, query metadata via JDBC and then open the object via the adapter. The two operations happen on two separate systems:

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

// Additional method for ExternalDocumentService.
public boolean download(String id, OutputStream destination)
        throws SQLException, IOException {
    String sql = """
            SELECT storage_key, storage_version
            FROM document_objects
            WHERE id = ? AND state = 'READY'
            """;

    String key;
    String version;
    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setString(1, id);
        try (ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                return false;
            }
            key = rs.getString("storage_key");
            version = rs.getString("storage_version");
        }
    }

    // Check document access permissions before returning bytes.
    // This interface assumes the calling layer already verified access.
    try (InputStream source = storage.open(key, version)) {
        source.transferTo(destination);
    }
    return true;
}
```

Never pass a client-supplied key straight to `storage.open()`. APIs should take a **document ID** and look up metadata with permission/tenant checks. Production systems may also verify checksums on download, handle storage failures, and abort transfers per policy.

`destination` is owned by the caller and is not closed in this example. Never store signed URLs in the DB; to support direct downloads from storage, the backend should authorize the user, mint a short-lived signed URL, and restrict unintended sharing.

## 8. Deleting and Updating Content When Stored Externally

### 8.1. Deletion is a multi-step workflow

Suppose a user requests deleting a document. If you do:

```text
DELETE FROM document_objects WHERE id = ?;
storage.delete(key);
```

and deleting the object fails, the DB has lost the reference; the payload can remain indefinitely. Reversing the order risks leaving the DB pointing to an already-deleted object.

A more recoverable workflow:

1. In the DB, mark the document `DELETING`; APIs stop serving it to users.
2. A background job receives the authorized key/version to purge, calls storage to delete or applies retention policies.
3. Once purge is confirmed, update to `DELETED` or remove metadata per audit policy.
4. On transient storage errors, retry idempotently; never delete a version still referenced by another document.

If **multiple documents reference the same object** via content-addressable storage, never delete a payload while valid references remain. Use reference counting or concurrency-safe garbage collection; never run an unlocked `COUNT(*)` check and delete arbitrarily.

### 8.2. Replacing content should create a new version or key

When a document's content is replaced:

```text
Upload new object with new key/version
  -> verify bytes/size/checksum
  -> UPDATE metadata to new key/version guarded by state/version predicate
  -> publish new version
  -> clean up old object only after confirming no references remain
```

Never overwrite the old object before the DB updates the reference; if metadata has not committed, readers could see new content while the record still describes the old version. For applications with concurrent updates, add a version column to metadata and use `UPDATE ... WHERE version = ?` to detect conflicts.

## 9. Security, Integrity, and Data Governance

### 9.1. Access control

Storing externally does not mean objects must be public. You should:

- Keep buckets/containers private by default with least-privilege permissions for the service.
- Always verify the caller's authorization for the **document ID and tenant/owner** before opening an object or issuing a signed URL.
- Never trust client-sent paths, storage keys, or URLs as sources of truth; authoritative references live in the DB and are validated.
- Avoid accepting arbitrary user-supplied URLs for the backend to fetch from; this creates SSRF risks and internal resource exposure.
- Apply encryption keys, access policies, and auditing suited to data sensitivity. Never write signed URLs, tokens, connection strings, or sensitive file data into general logs.

### 9.2. Content validation and checksums

Client-supplied `content_type` and filename extensions are just inputs; validate actual MIME types or formats, cap sizes, and scan for malware when required by business rules. Avoid executing or rendering unverified files directly.

`SHA-256` detects content tampering when you have a digest computed from real bytes and can re-verify against read data. It does not replace user authentication, digital signatures, or DB integrity constraints.

When critical documents need tamper resistance, combine checksums, immutable object versions, encryption, auditing, and retention policies. Whenever content changes, update checksum and version in metadata consistently.

### 9.3. Backup and recovery

Storing in the DB simplifies backing up metadata and payloads together from one source, though backups can grow huge. External storage offloads DB backups from payloads, yet recovery requires **coordinating two systems**:

- A restored DB backup must point to objects/versions that still exist.
- If object storage purged objects per retention before the DB restore point, the restored DB can point to deleted files.
- If storage is rolled back to a different timestamp than the DB, reconcile references and versions.
- Test actual end-to-end restores rather than merely checking that each system's backup reported "success."

For data-deletion compliance, define policies across replicas, object versions, caches, CDNs, and logs; deleting a DB row does not guarantee all bytes in storage or backups vanish immediately.

## 10. Performance: Streaming, Pools, and Metadata Pagination

### 10.1. Streaming does not mean zero memory cost

`setBinaryStream()`/`getBinaryStream()` let applications use a streaming model, yet drivers can still buffer data or require specific cursor/connection modes. With object storage, SDKs may buffer parts or use multipart uploads. Measure in a realistic environment:

| Metric | Significance |
|---|---|
| Average/maximum payload size | Impacts RAM, storage, upload duration, and API limits |
| Read/write throughput | Bytes/sec transferred through DB or object storage |
| p95/p99 latency | User-perceived latency on large transfers |
| Connection hold time | Long DB streaming occupies the pool, increasing wait times for regular CRUD |
| Transaction log size | Large payloads increase log volume, replication traffic, and recovery time |
| Storage and egress cost | DB storage typically has a different cost model from object storage/CDN |
| Retry, pending, and orphan rates | Especially critical metrics when storing outside the DB |

When storing BLOBs in the DB, avoid keeping transactions open throughout slow user transfers when unnecessary; yet still retain required JDBC resources until stream reading completes. High concurrent downloads can strain the DB pool. With external storage, the backend can query metadata via JDBC and let storage/gateways serve payloads to free DB connections sooner.

### 10.2. Do not mix payloads into list queries

Queries displaying document lists should fetch only metadata:

```sql
SELECT id, filename, content_type, byte_size, created_at
FROM document_blobs
WHERE created_at >= ?
ORDER BY created_at DESC, id DESC;
```

Avoid `SELECT *` which pulls BLOB columns even when the screen only needs names and sizes. Add pagination and indexes on filter/sort columns where appropriate. With external storage, metadata tables are far smaller than payloads, making list queries much easier to tune.

**Batching is not a silver bullet for large files:** `PreparedStatement.addBatch()` helps with many metadata rows or small statements, yet huge batches containing BLOBs increase memory and driver pressure. For file uploads, consider bounded concurrency, retries, timeouts, and quotas instead of simply increasing batch size.

## 11. Scenario-Based Decision Matrix

| Scenario | Recommended leaning | Rationale |
|---|---|---|
| Small/medium files needing atomic commit with a SQL operation | Store in DB | Shared transactions and backups are simpler if total volume fits comfortably |
| Large videos/images, high read traffic or distribution | Store externally | Offloads payload bandwidth and storage from DB; supports storage/CDN delivery |
| Very large volume of files rarely queried by content | Store externally | DB holds metadata and relations; storage optimizes raw bytes |
| Long text requiring SQL search | Consider DB or dedicated search engine | Evaluate `CLOB`/`TEXT`, indexing, and real query needs |
| Simple consistent deletion/recovery with minimal moving parts | DB may be favorable | Avoids two-system orphan cleanup |
| Existing object storage, CDN, lifecycle, and security pipelines | External storage is usually favorable | Reuses existing infrastructure, though still requires state and reference management |
| Sensitive records with strict audit and retention | Depends on control architecture | Either can be secure with proper authorization, encryption, backups, and deletion workflows |

**Practical selection process:** quantify byte scale, read/write frequency, search needs, transaction scope, latency targets, storage/transfer costs, and recovery requirements. Then prototype both paths with representative data and measure. Never decide solely on myths like "BLOBs are always slow" or "object storage is always cheaper."

## 12. Hands-On Self-Verification Exercises

### Exercise A — Storing BLOBs directly

1. Create `document_blobs` in a test database using the binary column type suited to your DB.
2. Insert a test file via `setBinaryStream()`, check the count from `executeUpdate()`, and inspect name, MIME, and size via metadata columns.
3. Download the file to a test output via `getBinaryStream()`; compare bytes or checksums with the source.
4. Repeat inside a transaction with `setAutoCommit(false)` followed by `rollback()`; confirm both row and uncommitted payload are reverted.
5. Scale up test sizes incrementally; observe upload duration, connection hold time, and memory while the driver streams.

### Exercise B — Storing externally with DB references

1. Create `document_objects`. Replace `ObjectStorage` with a test adapter storing files in a safe temporary directory (or a test object store) using application-generated keys.
2. Test a successful upload: `PENDING` → write payload → `READY`; ensure downloads query only `READY` rows.
3. Simulate a storage failure right after `INSERT PENDING`; verify metadata is not `READY` and no API serves the payload.
4. Simulate a successful upload followed by a failed `UPDATE READY`. Confirm the object may exist; write a reconciliation routine using `storage_key`, checksum, size, and DB state.
5. Test deletion via `DELETING` and a cleanup job. Verify safe retries when storage returns transient errors.
6. Test two concurrent updates to the same document; ensure each version uses its own key or checks `version` in metadata to avoid overwrites.

### Self-assessment questions

- What is the main advantage of storing BLOBs in the DB when updating alongside business metadata?
- Why cannot `Connection.rollback()` undo an object already uploaded to external storage?
- Why should you use a `PENDING` state and expose only `READY` records?
- Why should `storage_key` be system-generated rather than using the original filename or a client-sent URL?
- When the DB loses connection while updating to `READY`, why should you not delete the object immediately?
- Which metrics should be measured before claiming the two options differ in performance or cost?
- Why can restoring a DB backup and an object storage backup from different timestamps create broken references?

### Remember

When working with **large data in JDBC**, decide explicitly where bytes live and where business relationships live. **Storing BLOBs/CLOBs in the database** keeps content and metadata under one transaction, yet can increase database load and cost. **Storing payloads externally and keeping references** decouples storage/delivery from SQL, yet introduces cross-system consistency challenges. Use JDBC to manage metadata and state, use specialized adapters/SDKs to store bytes, publish only verified `READY` records, and maintain retry/reconciliation/orphan-cleanup workflows. Combine access control, checksums, versioning, retention, and real performance measurements to choose the right architecture rather than following a rigid rule.
