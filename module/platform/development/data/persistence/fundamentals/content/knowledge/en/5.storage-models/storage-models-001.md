# Storing with Files and Directories

A Java application can persist data without starting with a database: writing configuration files, documents, images, import data, CSV exports, or job state to the filesystem. This approach is easy to understand, built into the operating system, and suitable for many types of data. However, as data grows, requires searching across multiple attributes, involves multiple concurrent writers, or requires consistent updates across multiple objects, the file-and-directory model reveals significant limitations.

This lesson belongs to the **Storage Models** chapter in the **DATA_PERSISTENCE_FUNDAMENTALS** module. The goal is to understand files and directories as a persistence model: where data resides, how it is identified and retrieved, what happens when writes or recovery fail, and what responsibilities a Java application must assume for schema, concurrency, security, backup, and performance.

## 1. Files and Directories as a Storage Model

A **file** is a storage object with byte contents and attributes managed by the filesystem. A **directory** organizes names and links to objects within a path tree. Applications interact with them through operating system APIs or Java classes such as `Path`, `Files`, and `FileChannel`.

Example of a document management application:

```text
app-data/
├── documents/
│   ├── 2026/
│   │   └── 11/
│   │       ├── 9b32a27c-...pdf
│   │       └── bf91d531-...pdf
├── imports/
│   ├── pending/
│   ├── completed/
│   └── failed/
├── exports/
│   └── 2026-11-21/
└── work/
    └── temporary/
```

In this tree, file names and directory locations already carry part of the **access semantics**: what type of data it is, which period it was created in, or which processing stage it is at. However, the filesystem does not inherently understand concepts such as "valid document", "paid", or "this user is allowed to view the document". The application must enforce those rules.

### A Filesystem Is Not Synonymous with a Single Local Disk

The same read/write APIs can point to very different environments:

- A local disk (SSD/HDD) on a single machine.
- A persistent volume attached to a virtual machine or container.
- An encrypted storage device/layer.
- A network filesystem such as NFS/SMB.
- A distributed filesystem or mount provided by a cloud service.

These environments can differ in **durability, atomicity, access permissions, file locking, cache consistency, speed, and multi-machine sharing capabilities**. You must not assume that identical Java APIs imply identical operational guarantees.

## 2. Core Components

| Component | Meaning | Impact on the Application |
| --- | --- | --- |
| **Path** | String or object representing a location | Must be normalized, permission-checked, and never concatenated directly from untrusted input |
| **Directory entry** | Maps a name in a directory to a filesystem object | Renaming, moving, and deleting affect how data is located |
| **File content** | Sequence of bytes interpreted by the application | Requires format, character encoding, schema versioning, and error checking |
| **Filesystem metadata** | Size, timestamps, permission attributes, and certain link mechanisms | Insufficient to serve as complete business metadata |
| **File descriptor/handle** | Open operating system resource | Must be closed properly; the number of handles is finite |
| **Buffers and page cache** | Caching layer between the application and storage device | A successful write to a buffer does not necessarily mean it is durable after power loss |
| **Mount/volume** | Device or filesystem boundary | Affects atomic moves, backups, and capacity limits |
| **Lock** | Access coordination mechanism | Semantics vary across operating systems, filesystems, and processes |

**A path is not a permanent identifier for content.** When a file is renamed, the same data can move to a different path. When a file is deleted and a new file is created with the same name, the path is identical, but it may represent a different business object. If the business logic needs a stable ID, define a separate ID and manage the mapping from ID to path.

### Text Files and Binary Files

- **Text:** JSON, CSV, YAML, XML, Markdown. Easy to read when diagnosing issues, but requires rules for encoding, escaping, and schema handling.
- **Binary:** PDF, images, audio, custom formats. Can be smaller and faster for certain data, but requires strict control over structure and compatibility.
- **Log/record files:** a single file containing multiple events/record frames. Suitable for append-only writes, but requires mechanisms to delimit record boundaries and recover from partial writes.

Choose the format based on access requirements, interoperability, size, tooling support, and evolution needs; do not choose merely because of a familiar file extension.

## 3. Ways to Map Business Data to Files

There are three basic models, and they can also be combined.

### 3.1. One Entity per File

```text
orders/
├── 28/
│   └── 28fa...-order.json
└── b7/
    └── b7c1...-order.json
```

Each order has its own file. Use a stable ID to construct the path, optionally sharding directories by the first few characters of the ID to avoid placing too many files in a single directory.

**Advantages:** easy to read/write a single entity, recover a single record, or export/transfer a single object.

**Limitations:** difficult to query "all orders in PAID status over the last 30 days"; a very large number of files puts pressure on metadata, inodes, directories, and backup operations; updating two entities simultaneously is hard to make transactional.

### 3.2. Multiple Records in One File

```text
logs/
├── orders-2026-11-20.log
└── orders-2026-11-21.log
```

Each file contains multiple JSON lines or length-prefixed binary records. Suitable for append-only streams, audits, or periodic exports.

**Advantages:** fewer files, efficient sequential reads/writes, convenient for batch processing.

**Limitations:** finding a single record requires scanning or building a separate index; partial writes at the end of the file must be detected; modifying or deleting an individual record may require rewriting a large chunk of data.

### 3.3. Data Files and an Index/Manifest

A system can store blobs in files while an index table or manifest maps `document_id` to file name, size, checksum, version, owner, and status.

```mermaid
flowchart LR
    A["Request to get document_id"] --> B[("Metadata / index")]
    B --> C["Check permissions and status"]
    C --> D[("Content file / volume")]
    D --> E["Return data"]
```

The manifest is also **data that must be protected**: if the file remains but the mapping is lost, the system does not know who owns which object; if the mapping is committed before the file exists, the reference is broken. When you need to update **both metadata and blob** reliably, it is usually better to use a transactional database for metadata and a file/object storage area with explicit transition states.

## 4. Designing Directory Structure

A good structure must answer: what is used to locate a file, who has permissions, can data be renamed or moved, how many files are projected, and how is lifecycle cleanup handled?

### 4.1. Ways to Partition the Directory Tree

| Partitioning Strategy | Example | When Appropriate | Points to Note |
| --- | --- | --- | --- |
| By data type | `/documents/`, `/exports/` | Groups with separate retention and permissions | Does not solve searching within each group |
| By tenant | `/tenants/{id}/documents/` | Needs isolation for organization, quotas, backups | Must authenticate tenant; never take client-supplied IDs directly to build paths |
| By time | `/2026/11/21/` | Logs, daily generated data, archive/retention | Lookup by ID requires knowing the date or having an index |
| By hash/ID | `/ab/cd/{uuid}.bin` | Large file volumes, lookup by ID | Paths are hard to read; requires a consistent mapping function |
| By processing state | `/pending/`, `/complete/` | Staging or batch workflows | Moving paths does not replace a multi-step state transaction |

For example, if a document ID is a UUID, you can use the first two characters of its canonical form as a bucket. **Do not** use sensitive information such as email addresses or access tokens as directory names when unnecessary.

### 4.2. Naming and Identification

A file name should avoid depending on frequently changing attributes such as customer name or document title. You can store the original name as metadata for display purposes while basing the physical name on an immutable `document_id`.

Do not treat `fileName == entityId` as a sufficient identification rule if IDs can collide across tenants or namespaces. Depending on the design, the logical key might be `(tenantId, documentId, version)`.

Naming constraints should define:

- Allowed characters, maximum length, Unicode encoding, and case-insensitive collisions.
- Avoiding special names, `..`, path separators, and OS-reserved names.
- Not relying on directory listing order as business order.
- Avoiding creating too many small files if the workload mainly scans the entire dataset.
- When immutable versions are needed, putting the version in the ID/path or using a manifest pointing to the new version.

### 4.3. Directory Listing Is Not a Business Query

`Files.list` or `DirectoryStream` lists names in a directory, but they do not natively support filtering, JOINs, business sorting, and stable pagination like a database. Scanning millions of paths can impose massive metadata load.

If a requirement says "find all invoices for customer A, status paid, from March to June", an **indexed table with constraints** or a DB is usually more appropriate. Do not turn a folder tree into a homegrown SQL query engine once queries reach database-level complexity.

## 5. Lifecycle of a File in an Application

A file may go through the following states:

```mermaid
flowchart TD
    A["Input / request"] --> B["Temporary staging"]
    B --> C{"Valid check?"}
    C -->|Invalid| X["Quarantine / controlled deletion"]
    C -->|Valid| D["Write complete content"]
    D --> E["Publish path/metadata"]
    E --> F["Read and serve"]
    F --> G["Create new version / archive"]
    G --> H["Delete when expired and authorized"]
```

CSV import example:

1. Receive upload into a temporary file with a server-generated name.
2. Enforce size limits and quotas; verify format, checksum, and processing permissions.
3. Parse and validate content. Unvalidated data must not be published as business data.
4. Once complete, move the file to the appropriate storage area or write valid data to the DB.
5. Record metadata about source, version, outcome, and retention period.
6. Clean up staging files even when the job fails, with appropriate retry/checkpoint procedures.

Distinguish **temporary files** from **critical files**. A staging file may need to survive restarts if a long-running job must resume; a generated report might be reproducible from source data yet still need to be retained per SLA to avoid expensive recomputation. Persistence policy depends on the consequence of data loss, not just the directory where the file sits.

## 6. Java NIO.2: Reading, Writing, and Path Operations

Modern Java prefers APIs in `java.nio.file` and `java.nio.channels` over legacy `java.io.File` operations for many path, I/O option, and error-handling needs.

### 6.1. Reading a Small Text File as UTF-8

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class DocumentReader {
    public static String readSmallText(Path storageRoot, String fileName)
            throws IOException {
        // Illustrative only when fileName is server-generated and validated.
        Path file = storageRoot.resolve(fileName);
        return Files.readString(file, StandardCharsets.UTF_8);
    }
}
```

`Files.readString` loads the entire content into memory: suitable for small, size-bounded files. For large files, use streams or `FileChannel`/`InputStream` and process in chunks to avoid consuming RAM proportional to the full file size.

### 6.2. Simple New File Creation

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class NewFileWriter {
    public static void writeNew(Path storageRoot, String fileName, String content)
            throws IOException {
        Path path = storageRoot.resolve(fileName);
        Files.writeString(
                path,
                content,
                StandardCharsets.UTF_8,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE
        );
    }
}
```

`CREATE_NEW` fails creation if the target already exists rather than silently overwriting it. This is useful when creating a new name, but it is **not** a "write complete copy then publish" protocol: another reader can still observe the created file before the writer finishes writing. To publish consistent content at a path, design a staging write followed by a rename.

### 6.3. Writing via a Temporary File and Atomic Rename

A common pattern is writing complete content to a temporary file **in the same directory/filesystem** and then attempting to move it with `ATOMIC_MOVE`.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.Objects;

public final class SnapshotFileWriter {
    private SnapshotFileWriter() {}

    // Requires an application-protected directory and only one writer
    // permitted to publish the same file name.
    public static void publish(
            Path trustedDirectory,
            String serverGeneratedFileName,
            byte[] serializedData) throws IOException {

        Objects.requireNonNull(serializedData);
        if (serverGeneratedFileName == null ||
                !serverGeneratedFileName.matches("[A-Za-z0-9_-]{1,80}\\.json")) {
            throw new IllegalArgumentException("Invalid file name");
        }

        Files.createDirectories(trustedDirectory);
        Path target = trustedDirectory.resolve(serverGeneratedFileName);
        Path temp = Files.createTempFile(trustedDirectory, ".writing-", ".tmp");
        boolean moved = false;

        try {
            try (FileChannel channel = FileChannel.open(
                    temp, StandardOpenOption.WRITE)) {
                ByteBuffer bytes = ByteBuffer.wrap(serializedData);
                while (bytes.hasRemaining()) {
                    channel.write(bytes);
                }
                channel.force(true);
            }

            // Do not silently fall back to a non-atomic move.
            // If unsupported, the exception propagates to the caller.
            Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
            moved = true;
        } catch (AtomicMoveNotSupportedException e) {
            throw new IOException("Atomic move is unavailable here", e);
        } finally {
            if (!moved) {
                Files.deleteIfExists(temp);
            }
        }
    }
}
```

**Guarantee scope and limitations of the example:**

- The temporary file is created in the same directory as the target to reduce the risk of moving across two filesystems, though **not every provider is guaranteed to support `ATOMIC_MOVE`**.
- With `ATOMIC_MOVE`, behavior **when the target already exists** can depend on the filesystem/provider; do not treat this example as a "never overwrite" or CAS protocol. The application must clearly define a single writer, update policy, and test the target provider.
- `FileChannel.force(true)` requests flushing file contents and metadata to the device according to OS/provider guarantees; it **does not automatically guarantee that directory entry changes are durable** after a power loss.
- Standard Java does not provide a uniform cross-platform directory `fsync` API. When strong data-loss prevention is required, verify on the target OS/filesystem or use a storage layer with an explicit durability protocol.
- Reading from the target path when `ATOMIC_MOVE` succeeds typically observes either a complete pre-move or post-move version; that **does not create an atomic transaction across two or more files**.
- This method only operates on file contents. It does not handle business authorization, quotas, writer locks, checksums, versions, or external metadata updates.

Calling `Files.writeString(path, newContent)` directly on an existing file can expose partial content or a truncated file to readers if the process crashes midway. Therefore, when readers require a consistent snapshot, consider publishing a new version instead of mutating in place.

### 6.4. Streaming Large Data

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

public final class StreamReader {
    public static long countBytes(Path file) throws IOException {
        long total = 0L;
        try (InputStream input = Files.newInputStream(file)) {
            byte[] buffer = new byte[64 * 1024];
            int read;
            while ((read = input.read(buffer)) != -1) {
                total = Math.addExact(total, read);
            }
        }
        return total;
    }
}
```

Most streaming APIs do not guarantee that concurrent writer modifications will be seen by readers as a consistent snapshot. If data is not immutable, you need a versioning protocol, appropriate locking, or publishing a new file according to defined rules.

To read an extremely large directory, consider `DirectoryStream` instead of `Files.list` collected into memory; always close `DirectoryStream` and streams returned by `Files.list`. When using `Files.walk`, close the stream as well and avoid traversing the whole tree if unnecessary.

## 7. Atomicity, Durability, and Consistency: Three Distinct Questions

**Atomicity:** does a reader see a complete file or a partial one? Can multiple files be updated together as a single unit?

**Durability:** if an API reports a successful write and power fails, is the data guaranteed to survive after restart?

**Consistency:** are the contents and business references valid with respect to each other, even under concurrent writers/processes?

An atomic rename can prevent readers from seeing partially written content, but it does not equal a durable commit or an ACID transaction across files.

| Scenario | Likely Outcome | Design Consideration |
| --- | --- | --- |
| Process crashes during direct write | File truncated or contains partial data | Write to staging and publish complete copy |
| Process crashes before atomic move | Old target remains; temp file left behind | Clean up staging via recovery procedure |
| Process crashes after move but before metadata stabilizes | Recoverability depends on filesystem/durability | Coordinate content and metadata flushing per platform guarantees |
| Two writers update the same path | Later writer may overwrite earlier writer's changes | Single writer, locking, or version/CAS |
| Updating two files `order` and `inventory` | Only one file updated if failure occurs between steps | Database transaction or recovery log |
| File exists but index/DB metadata not written | Orphaned data, hard to locate | Reconciliation and orphan-file cleanup process |
| DB metadata exists but file does not | Broken reference | Publish file before committing reference or use pending state |

### No Default Multi-File Transactions

Suppose a funds transfer feature stores two files:

```text
accounts/A.json : balance = 100
accounts/B.json : balance =  50

Transfer 20 from A to B:
    write A: 80
    write B: 70
```

If a crash occurs between the two steps, the total balance is wrong. Two independent atomic moves **do not form a transaction**. To achieve equivalent guarantees, you must design a write-ahead log, commit protocol, recovery, and concurrency control—most of which a transactional database management system already solves.

**Design takeaway:** data such as balances, payments, inventory, or multi-record constraints usually fit a transactional database better. File storage remains useful for snapshots, blobs, reports, batches, and artifacts when consistency boundaries are clearly defined.

## 8. Append-Only Files: Write Efficiency and Recovery Challenges

Instead of modifying files in place, an application can **append** events. This fits audit logs, ingestion, or sequential data streams.

Example event log:

```text
seq=1001 | order=O-41 | type=CREATED | payload=...
seq=1002 | order=O-41 | type=PAID    | payload=...
seq=1003 | order=O-42 | type=CREATED | payload=...
```

However, a production log needs a **record format with explicit boundaries**:

```text
[magic][format_version][payload_length][sequence][payload][checksum]
[magic][format_version][payload_length][sequence][payload][checksum]
...
```

On restart:

1. Scan from a checkpoint or already-confirmed segment.
2. Validate the header, length, and checksum of each record.
3. If the last record was truncated by a crash, accept only complete records according to the rules.
4. Identify the last valid offset and handle the incomplete tail.
5. Replay events in sequence order with an idempotent consumer.

**Do not** assume every `APPEND` call writes an atomic record across all filesystems and write sizes. Partial writes, interleaved data from multiple writers, or log corruption from device failures can occur.

Long-term operation also requires:

- Size/time-based rotation and segment naming conventions.
- Checkpoints or snapshots to avoid replaying from the beginning forever.
- Duplicate-record detection and schema versioning.
- File count limits, quotas, and retention policies.
- Controlling the number of writers; a single sequential writer usually makes ordering easier to guarantee.
- Consistent backups/copies of segments alongside their corresponding checkpoints.

If the application starts building custom indexes, transactions, compaction, concurrency control, and complex recovery on top of a log, evaluate whether a database or event platform is a better fit.

## 9. Concurrency and Access Locking

**Multiple readers, single writer** is relatively straightforward: the writer publishes a new snapshot, and readers consume the completed version. **Multiple writers to the same file** is much more complex.

### 9.1. File Locking in Java

Java provides `FileChannel.lock()` and `tryLock()` to request file region locks. However:

- Locks may be *advisory* or subject to OS/provider-specific rules.
- Not all processes or libraries are forced to honor locks in the same way.
- Semantics on network filesystems and across machines can differ from local filesystems.
- A file lock does not automatically guarantee consistency with metadata inside a separate DB.
- On crash, the OS typically releases the process's lock, but business state may still be partially written.

With multiple JVMs or machines processing the same document, establish a verifiable writer-ownership mechanism, such as a single owning writer service, a sequential queue, or a storage system with transactions/conditional updates. Do not treat `synchronized` inside one JVM as a system-wide lock.

### 9.2. Optimistic Concurrency with Versions

A JSON file can carry a `version`:

```json
{
  "schemaVersion": 2,
  "entityId": "5e2d41d9-76e1-44fe-9d85-78ae21da09b0",
  "version": 7,
  "status": "PAID"
}
```

When a client reads version 7 and wants to write version 8, the server must guarantee **no one else committed another version** between the check and publication. Simply comparing the version and calling `Files.move` does not prevent a race between two writers. A reliable **compare-and-swap** requires proper locking or a storage mechanism that supports atomic conditional updates.

When two valid updates arrive out of order, distinguish `entityId` (same record), `version` (newer state), and `messageId` (redelivered event). An event log containing only `entityId` must not discard all subsequent events for that entity.

### 9.3. Files Across Multiple Machines

If multiple Java instances use separate local directories, they **do not share data**. If moving to a shared filesystem, evaluate:

- Client cache consistency, locking, and visibility order of changes.
- Behavior when a node loses network connectivity or a mount fails.
- The difference between handling transient errors and writes with unknown outcomes.
- IOPS, throughput, and connection/client limits.
- Split-brain handling when two instances both believe they are valid writers.

Choosing a shared mount simply for "the same path on every machine" does not solve concurrency or business durability by itself.

## 10. Protecting Paths and Content

File storage is a common attack surface. Users may control upload names, export names, file paths, or file contents.

### 10.1. Path Traversal and Symbolic Links

Never do this with untrusted input:

```java
Path destination = Path.of("/srv/app-data/uploads", userSuppliedName);
Files.write(destination, bytes);
```

A name such as `../../secrets.txt` or an absolute path can escape the intended storage directory depending on the API and path joining. Fundamental defenses:

1. Place the **trusted storage root** outside directly served web directories.
2. Use server-generated IDs as physical names; store original names as validated metadata.
3. Validate or allowlist characters/formats, normalize paths, and verify the path stays within the root.
4. Do not follow symlinks controlled by untrusted parties; watch out for hard links and **time-of-check/time-of-use** races.
5. Restrict process and filesystem permissions; do not allow users to manipulate the root directory structure.
6. For high security or adversaries with directory-tree modification access, use directory-handle-based operations/`SecureDirectoryStream` if supported by the provider, or a dedicated storage layer.

`Path.normalize()` and `startsWith(root)` block many string-level traversal cases, **but do not by themselves prevent** a symlink under the root from pointing outside or changing after the check. `toRealPath` also has limits if checking and acting happen in separate steps. Combine permission controls with appropriate access mechanisms.

### 10.2. Upload Resource Limits

- Enforce size caps **before and during** streaming; do not trust `Content-Length` alone.
- Limit quotas per tenant/job and maximum file counts.
- Inspect file format from actual content when needed; do not trust `.pdf` extensions or client-declared MIME types.
- Beware compressed archives that decompress into huge data; validate ZIP entry paths safely.
- Scan/inspect files per product requirements before publishing.
- Do not log sensitive contents or paths containing unnecessary identifying information.

### 10.3. Access Control and Encryption

Applications must enforce authorization at **both the business layer and filesystem layer**. A guessable path does not imply read permission. For files containing personal or payment data, consider encryption at rest, encryption in transit, key lifecycle, auditing, least privilege, and retention policies.

When serving file downloads, the server should look up metadata and verify authorization by `documentId` before opening the file; never expose an endpoint that downloads an arbitrary client-supplied path.

## 11. Performance, Scaling, and Cost

Filesystems can be very fast for **sequential reads/writes of large files**, but not all access patterns have equal cost.

| Access Pattern | Strengths | Common Risks |
| --- | --- | --- |
| Sequential read of one large file | Good throughput, streaming friendly | Wastes I/O and bandwidth if reading too much unnecessarily |
| Many small files, frequent open/close | Easy object-like organization | Metadata lookups, inodes, file handles, and latency grow |
| Searching by attributes inside files | Simple when file count is small | Must scan everything or build custom indexes |
| Appending to a log | Fewer seeks than scattered writes | Partial writes, segment splitting, concurrency, recovery |
| Random updates to a large file | Supported via channels | Hard to keep consistent snapshots, write amplification |
| Listing huge directories | Directory iteration APIs exist | High latency and metadata cost; no native query index |
| Writing over the network | Enables sharing across machines | Network latency, locking, retries, and uncertain write outcomes |

Metrics to measure:

- Average and p95 file size, and distribution of very small/very large files.
- Files per directory; concurrently open files.
- IOPS, throughput, read/write/fsync latency, and % disk usage.
- CPU and serialization/deserialization time; compression/encryption overhead.
- Scan, backup, and restore times, and number of files requiring verification after failures.
- File creation/deletion rate and cleanup job lag.
- For network filesystems: latency, I/O stalls, mount errors, and cache consistency.

### As Storage Grows

Actual storage consumption includes not just payload bytes, but also filesystem metadata, temporary copies, old versions, self-managed indexes, snapshots/backups, and headroom for rewrite operations. With many small files, metadata can become a significant fraction. A file layout on SSD still needs headroom for new writes, rotation, compaction, staging, and recovery.

For instance, creating 100,000 small files per day yields roughly **36.5 million files** after one year before deletion. Bucketing reduces entries per directory, **but does not eliminate total object overhead**, backup duration, or search requirements.

### Choosing Individual Files vs. Packing Multiple Records

- Many individual files: simpler per-object updates, but open/close and metadata overhead.
- One large file: favorable for batch reads/writes, but editing one record may require rewriting or maintaining an index.
- Fixed-size log segments: balances file management with sequential I/O; adds compaction/replay.
- Blobs in a database: managed close to transactional metadata, but impacts DB size, replication, and backups.
- Object storage: well suited for large files or huge object counts, but has a different API, consistency model, and GET/PUT/egress pricing than a filesystem.

Base the decision on actual workload, retention, SLOs, recoverability, and total operational cost—not just stored bytes.

## 12. Backup, Recovery, and Integrity

Copying an entire directory tree while writers are active **does not automatically produce a consistent snapshot**. Between copying two files, a writer may update the first and not yet update the second. Backup strategies must match how files are published and how metadata relates to them.

### 12.1. Backup Options

| Option | Advantages | Limitations |
| --- | --- | --- |
| Pause writers then copy | Well-defined state | Causes downtime; unsuitable for large datasets |
| Filesystem/volume-level snapshot | Can capture point-in-time state | Must verify application consistency and flushing |
| Store immutable files/versions | Incremental backups, checksum verification | Must manage manifests, retention, and garbage collection |
| Log and checkpointing | Can replay events and recover by segment | Complex protocol; logs and checkpoints must be protected together |
| Dedicated backup service | Scheduled, encrypted, versioned, retention policies | Must verify permissions, limits, and actual restores |

If metadata lives in a database and content lives on a filesystem, define the **consistency point between both stores**. You can use states like `PENDING → AVAILABLE`, reconciliation and orphan cleanup, or coordinated checkpoints/snapshots across both.

### 12.2. Checksums and Verification

Compute checksums (e.g., SHA-256) on write and store them with metadata. On read or migration, verify checksums to detect unintended corruption. Distinguish:

- **Checksum:** detects data alteration, but does not prove who modified the data.
- **Digital signature/HMAC:** supports origin authenticity and tamper resistance when keys are securely managed.
- **Encryption:** protects confidentiality; depending on the scheme, add integrity authentication via authenticated encryption.

Checksums do not replace backups: if a file is completely lost, a checksum only tells you there is a problem—it cannot restore the content.

### 12.3. Post-Failure Recovery

A startup procedure might:

1. Scan remaining staging files and classify them by job/TTL and recorded state.
2. Verify published files against metadata and checksums as needed.
3. Detect broken references to missing files and orphaned files.
4. If an append-only log exists, identify the last valid record and corresponding checkpoint.
5. Reconcile against business sources, replay, or restore according to policy.
6. Write recovery audit logs and raise errors when exact state cannot be determined.

**RPO** is the maximum acceptable data loss; **RTO** is the maximum acceptable recovery time. Daily backups cannot meet an RPO of a few minutes without supplemental continuous recording. To meet RTO, test restores on realistic data volumes; copying millions of small files can take dramatically longer than copying one file of the same total byte size.

## 13. Format and Schema Evolution in Files

When a new application reads files produced by an older version, it must have a mechanism to identify the format. Do not rename JSON fields or change encoding and assume old files remain compatible automatically.

Example JSON snapshot:

```json
{
  "schemaVersion": 3,
  "documentId": "5e2d41d9-76e1-44fe-9d85-78ae21da09b0",
  "revision": 9,
  "createdAt": "2026-11-21T12:00:00Z",
  "contentType": "application/pdf",
  "contentSha256": "value-from-a-real-hash",
  "blobPath": "documents/5e/2d/5e2d41d9-76e1-44fe-9d85-78ae21da09b0.pdf"
}
```

In a real system, `contentSha256` must be the real hash of the file and `blobPath` must be validated against a trusted root or derived from the ID rather than accepted freely from a client. Paths stored in metadata can be relative references to support volume migration.

An upgrade strategy:

1. Read `schemaVersion` and select the appropriate parser/adapter.
2. Migrate on read or run a checkpointed batch conversion.
3. Write new files under the new version using staging and checksum verification.
4. Maintain rollback capability or read compatibility for old versions during rollout.
5. After verification, clean up old versions per retention policy; never delete originals before confirming conversion.

If legal or accounting data requires retaining signed/finalized copies, do not silently modify old contents to "migrate" them without an audit trail and approved policy.

## 14. Comparing File Storage with Other Persistence Models

| Criterion | File + Directory | Relational Database | Object Storage |
| --- | --- | --- | --- |
| Storage unit | Bytes/file and path | Row/table/transaction | Object and key |
| Multi-attribute queries | Requires scans/custom indexes | SQL, indexes, joins | Typically by key or supplemental metadata/index |
| Atomic multi-entity updates | Not provided by default | ACID transactions within supported scope | Typically no SQL-style multi-object transactions |
| Sequential large-file access | Favorable | Possible, depending on schema and engine | Well suited for streaming/downloading objects |
| Multi-machine access | Requires shared filesystem with clear semantics | Via DB server/cluster | Via service API, suited for distributed access |
| Schema validation | Self-implemented | DDL, constraints, transactions | Self-implemented or metadata-driven |
| Backup/restore | Depends on snapshots/application strategy | Dedicated DB recovery tools | Versioning/lifecycle depending on service |
| Concurrent writes | Requires custom locks/protocols | Isolation and concurrency control | Depends on ETags/preconditions and provider features |
| Operational cost | Cheap when simple; expensive if rebuilding DB features | Compute, storage, tuning, operations | Storage, requests, network, retrieval |

No single model is "best" in all scenarios. You can keep **metadata and business state in a database** and binary files in object storage or a volume; caches, indexes, and reports have their own lifecycles. What matters is defining the **source of truth**, transaction boundaries, and remediation when one system succeeds and another fails.

### When Is File/Directory a Reasonable Choice?

- Configuration files, build artifacts, exports, snapshots, or batch import data.
- Small products with a single writer and access patterns primarily by name/ID.
- Large files processed via streaming.
- Staging data or reproducible generated outputs.
- Offline applications or internal tools needing easy inspection of contents.

### When Should You Consider a Database?

- Multiple writers mutating interrelated state.
- Unique constraints, foreign keys, and multi-record transactions are essential.
- Complex queries, multi-column search, pagination, and frequent aggregations.
- Locking, isolation, concurrency control, and structured change history are required.
- Point-in-time recovery, replication, and data-level access control are needed.

You can start with files when requirements are simple, but recognize the signs to evolve the architecture **before** accumulating custom indexes and homegrown transaction mechanisms.

## 15. Design Scenario: Managing Order Attachments in Java

Requirements: customers upload PDF invoices; only the order owner or authorized staff may view them; the application runs multiple instances; duplicate files must be prevented; incomplete data cleanup and backups are needed.

One design option to consider:

```text
1. Upload API:
   - authenticate user and authorize access to order_id
   - assign server-generated document_id
   - stream into size-bounded staging area

2. Validation worker:
   - verify MIME/content, size limits, malware scan if needed
   - compute checksum and record metadata with PENDING status

3. Content publication:
   - publish as an immutable blob by document_id + revision
   - verify write outcome/durability per storage contract
   - update DB metadata to AVAILABLE

4. Download:
   - look up document_id, verify business authorization
   - stream blob to client or grant short-lived scoped access
   - record audit log per policy

5. Recovery & lifecycle:
   - reconcile expired PENDING records and orphaned blobs
   - archive/delete per order retention and privacy rules
   - back up metadata and blobs at coordinated consistency points
```

This design does not claim that committing the DB and publishing the blob form one ACID transaction. It uses **intermediate states and reconciliation** to recover when one step succeeds and the other fails. If files were stored on local volumes, separate instances would not see the same data; use shared storage with clear semantics or designate a single owning writer service.

### Questions to Answer Before Implementation

| Question | Why It Matters |
| --- | --- |
| Can a file change after becoming `AVAILABLE`? | Determines immutable blobs, revisions, and cache invalidation |
| What if DB commits but file write fails? | Requires `PENDING`/`FAILED` states and retries |
| What if file succeeds but DB fails? | Requires orphan cleanup or lookup by `document_id` |
| What if multiple instances upload the same document? | Requires idempotency and business constraints, not just file names |
| What if files contain sensitive data? | Requires authz, encryption, audit, retention, and deletion handling |
| What if data grows to millions of files? | Requires partitioning/bucketing, metadata indexes, backups, and inode management |
| What if metadata and blobs are restored from different timestamps? | Requires reconciliation and consistent recovery points |

## 16. Common Pitfalls

**1. Using user-supplied paths directly.** Leads to path traversal, overwriting documents, or data leaks. Use server-generated IDs and strict access boundaries.

**2. Treating "write returned" as durable.** Buffered I/O, page cache, and crashes defy expectations. Define durability requirements and verify `force`/snapshots on actual storage.

**3. Treating `ATOMIC_MOVE` as a system-wide transaction.** It only scopes a single move operation and depends on the provider; it does not guarantee consistency across two files or DB metadata.

**4. Checking file non-existence before creating without concurrency control.** Two writers can pass the check simultaneously. Use `CREATE_NEW` for new files where appropriate; for updates use reliable locks or version/CAS.

**5. Keying an entity by a mutable name.** Renaming a customer breaks links or creates duplicates. Use stable IDs and separate metadata.

**6. Placing millions of files in one directory and scanning to search.** Metadata and backups become bottlenecks. Use buckets and maintain indexes as needed.

**7. Failing to close streams or channels.** Leaks handles, locks, and resources. Use `try-with-resources` and bound concurrent access.

**8. Backing up by copying while writers mutate files without a consistent snapshot.** Produces skewed, mismatched versions. Use checkpoints/snapshots and rehearse restores.

**9. Assuming all filesystems behave identically for locking and renames.** Network mounts and OSes differ substantially; test on the real target environment.

**10. Treating checksums as complete security.** Hashes verify content integrity against accidental corruption, but do not authenticate senders or replace encryption/authorization.

**11. Modifying historical JSON files to fit new schemas without versioning.** Can break old readers or alter legal/business meaning of documents. Design versioned, verified migrations.

**12. Ignoring operational cost.** A "just write files" solution can gradually accumulate indexes, locks, logs, backups, recovery, and search logic more complex than a well-managed database.

## 17. Self-Check Questions and Exercises

1. Why is a file path not a stable business identifier for an entity?
2. When should you choose one entity per file vs. an append-only log with multiple records?
3. Why can a direct file write leave incomplete content if the process crashes?
4. What guarantees does `Files.move(..., ATOMIC_MOVE)` provide, and what does it not guarantee?
5. Why is `FileChannel.force(true)` insufficient to conclude that a rename will survive power loss?
6. If two writers both read version 7 and write version 8, does a naive version check prevent a lost update?
7. Why are `Path.normalize()` and `startsWith(root)` insufficient against a symlink tree controlled by an attacker?
8. What errors can occur if a backup contains files and metadata copied at two different points in time?
9. Why can storing millions of multi-kilobyte files differ in cost and performance from a few large files with the same total bytes?
10. Which scenarios compel you to choose a transactional database rather than building multiple file-writing protocols?
11. When recovering an event log, how do you identify the last valid record and handle a partially written tail?
12. If a system must support both attached files and order status, where should the source of truth live and how should reconciliation work?

**Hands-on exercise:** design a Java application that exports PDF reports on demand. Use a server-generated `reportId`, partition directories by date or ID, use temporary files, track job states, enforce storage limits, provide authorized downloads, and clean up after 30 days. Write a failure-handling matrix for: crash during write, duplicate job writer, missing file with metadata present, and time-skewed backup restore. Then explain why job metadata should be managed in a DB vs. manifest files.

Storing with files and directories is a pragmatic persistence model when **the unit of access is clear**, write rules are simple, and recovery mechanisms are verifiable. When the problem expands to multi-entity updates, complex searches, multiple writers, transactions, or precise point-in-time recovery, the application must add guarantees that the filesystem does not provide by default. Understanding this boundary helps Java designs place files, metadata, indexes, and business data in the right places while controlling security, performance, cost, and data durability.
