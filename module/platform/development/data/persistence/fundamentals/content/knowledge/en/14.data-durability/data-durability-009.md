# Controlling Write Ordering of Data and Metadata

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish **data** from **metadata** on a filesystem and inside a database; explain why both must be written in an appropriate order.
- Describe the path of a write operation through application buffers, the **page cache**, the filesystem, and storage devices, as well as the meaning and limits of `flush`, `fsync`, `fdatasync`, and `FileChannel.force`.
- Build a workflow of **write temporary file → sync contents → atomic rename → sync directory** to publish a complete file version, while identifying power-loss points that can alter outcomes.
- Explain the **write-ahead logging (WAL)** rule and the relationship among logs, data pages, commits, checkpoints, and crash recovery.
- Design Java/JDBC flows to store files and descriptive metadata without publishing unready data; identify risks when one business operation writes to both a database and a filesystem.
- Plan failure tests and observe durability costs without confusing **an operation returning success** with **data guaranteed to exist after every type of failure**.

## 1. Durability Is More Than `write()` Succeeding

An application stores PDF invoices alongside records in a database. Java finishes writing `invoice-42.pdf`, the API returns HTTP `201`, and then the server loses power. Upon restart, the invoice record exists in the database, yet the PDF file is missing or cannot be opened. There is not necessarily any SQL or Java syntax bug: the application may have **published metadata before the file contents were durably written**.

Conversely, if the file was durably written while its descriptive record has not committed yet, the system may be left with an **orphan** file no user can find. Both problems stem from **write ordering and the publication point**.

In the `DATA_PERSISTENCE_FUNDAMENTALS` module, learners design persistence boundaries for Java applications, covering data models, transactions, schemas, queries, security, backups, recovery, and performance optimization. This lesson focuses on a concrete question: **When an object consists of both content and descriptive info, in what order must they be written and confirmed so a failure does not leave an inconsistent published state?**

Three observation levels must be separated:

| Observation level | What happened | What cannot yet be inferred |
| --- | --- | --- |
| `write()` API completes | The OS accepted data into the write path, often staying in buffers | That data reached durable storage devices |
| Application-level `flush` completes | Data was pushed from library/app buffers to the lower layer | That kernel, controller, and device caches are durable |
| Durable sync succeeds per system contract | The OS requested storing required data via a mechanism like `fsync` | That every hardware, filesystem, network, and virtualization layer always honors guarantees on power loss |

**Durability** is a property tied to a specific failure model and contract. A stopped Java process, an OS crash, power loss, a failed drive, and loss of an entire storage zone must be distinguished; these scenarios are not equivalent. `fsync` helps against power loss on devices honoring flush contracts, yet does not replace replicas, backups, and device-failure recovery plans.

## 2. Data, Metadata, and Filenames Are Three Related Parts

### 2.1. Data Is Content; Metadata Describes How to Identify and Use It

For an ordinary file, distinguish:

- **Data:** the file’s content bytes, e.g., PDF or JSON bytes.
- **Metadata of the file itself:** size, permissions, owner, timestamps, inode number, or equivalent structural metadata depending on filesystem.
- **Directory metadata:** mapping the name `invoice-42.pdf` to the file object; creating, renaming, and deleting files can all modify directory entries.

In a database, data can be business rows and data pages; metadata can be schemas, indexes, catalogs, and descriptive status. Separating **logical** from **physical** also matters: a row `file_asset(id, path, status)` is data inside the database, yet relative to the PDF file it acts as **business metadata** describing the file’s location and publication status.

Example:

```text
File contents:          /assets/2026/invoice-42.pdf   (PDF bytes)
Directory entry:        name invoice-42.pdf -> file object
Metadata in DB:         invoice_id=42, path=..., status='READY', sha256=...
```

For a user to download an invoice, all three parts must align. If the database already says `READY` while the directory entry did not survive a crash, the application returns a path that does not exist. If the filename exists while contents were not durably flushed, users may receive a truncated or corrupted file after reboot.

### 2.2. Why Can Metadata Become Durable at a Different Time Than Data?

Filesystems and storage devices can coalesce, defer, or reorder writes for performance. A `write()` updates file content; a `rename()` alters a directory entry; a write extending a file also updates file-size metadata. If the system crashes between those updates, only some changes may survive.

Therefore, **the order of function calls in Java is not automatically the order made durable on the device**. Applications must enforce required synchronization barriers and define precisely when success may be acknowledged to clients.

## 3. Buffer Layers and the Meaning of Sync Operations

A write command can pass through multiple layers:

```mermaid
flowchart TD
    A[Java: byte array / BufferedOutputStream] --> B[Kernel: page cache]
    B --> C[Filesystem: data + metadata + journal/CoW]
    C --> D[Block layer / device cache]
    D --> E[Durable storage device]
    A --> F[Library flush]
    F -.-> B
    B --> G[fsync / fdatasync / FileChannel.force]
    G -.-> C
    G -.-> D
```

This diagram is a conceptual model: exact steps vary by OS, filesystem, driver, virtualization, and device. Write buffers can exist at many layers; `BufferedOutputStream.flush()` only pushes bytes from Java’s buffer into the next write path, and **is not an `fsync`-equivalent guarantee**.

### Distinguishing Common Commands

| Mechanism | Primary role | Limitations to remember |
| --- | --- | --- |
| `OutputStream.flush()` | Pushes data sitting in stream buffers | Does not automatically ask kernel and device to write durably |
| `fsync(fd)` on POSIX systems | Requests syncing file data and file-related metadata per OS contract | Does not automatically sync directory entries from `rename`, `link`, or new names |
| `fdatasync(fd)` | Syncs data and metadata needed to retrieve data, often reducing non-essential metadata writes | Metadata like file size may still need syncing; exact details set by OS/filesystem |
| `FileChannel.force(true)` in Java | Requests writing content and metadata updates made via the channel to the device per API contract | Not a standard API to `fsync` directories; guarantees depend on device type and system |
| `FileChannel.force(false)` | Focuses on syncing file content; metadata may not be forced alongside | For newly created or grown files, understand required metadata; prefer `true` for a simpler, cautious flow |
| `rename` / `Files.move(..., ATOMIC_MOVE)` | Publishes filename via atomic namespace swap if supported by filesystem | **Visibility atomicity of names** differs from **post-crash durability of the name change** |

You cannot use `Thread.sleep(1000)` as a substitute for durable synchronization. The kernel periodically writing out data after an interval creates no reliable guarantee for a just-completed operation.

### Why Doesn’t `force(true)` Solve Everything?

Suppose Java creates a new file, writes it, and calls `force(true)`. Content and metadata *of the file* were requested to sync. However, the **filename entry in the parent directory** may still need its own sync operation to reliably survive a failure. The application must care about both the file object and the directory containing its name.

On supported POSIX systems, the typical sequence is `fsync(fd_file)` followed by `fsync(fd_directory)` after creation/renaming. Java NIO **has no cross-platform directory-sync API with uniform guarantees across all filesystems**. Some Unix environments allow opening a directory with `FileChannel` and calling `force`, yet that approach is not universally supported or semantically identical across platforms, especially on Windows. Implementations with strict durability needs must rely on verified platform contracts or suitable native libraries.

## 4. Principle: Write Data Before Publishing Referencing Metadata

When publishing a new file under its final name, a typical strategy is:

```text
1. Create temporary file on same filesystem as target name.
2. Write all contents to temporary file.
3. Sync contents and necessary metadata of temporary file.
4. Atomically rename/move temporary file to published name.
5. Sync directory holding new entry (and source directory if different).
6. Only once durability conditions are met, confirm READY status.
```

This workflow is often called **durable publish** or **write-then-rename**. It addresses two distinct needs:

1. **No reading half-written contents:** readers see the published name only after the file is completely written; the name switch executes atomically where supported.
2. **No losing publication after a crash:** both file and directory entry must be synced per filesystem and device contracts.

### Table of Potential Crash Points

| Crash timing | Expected state under proper design | Recovery action needed |
| --- | --- | --- |
| Before temp file finishes writing | No published filename; temp file may be partial or absent | Clean temp file, retry using stable ID |
| After writing completes but **before** syncing file | Temp file may lack durable bytes | Do not publish; discard or rewrite temp file |
| After `fsync` of file but **before** `rename` | Temp file contents requested synced; final name not present | Clean or reuse temp file after verifying checksum |
| After `rename` but **before** directory sync | Final name may have been visible pre-crash, yet entry durability is unconfirmed | Check existence and contents on restart; do not treat as durably published |
| After `rename` and directory sync succeed | Within OS/filesystem/device contract, final name and content are durably published | Verify integration, DB status, and clean any leftover work |

In the fourth row, one must not assert that *either the old or new file definitely survives* on every filesystem after power loss; recovery depends on journal/CoW mechanics and storage contracts. **Atomic rename** prevents readers from seeing *half old name, half new name* during normal operation, yet does not by itself prove every change is durable across crashes.

### New Creation, Overwriting, and Cross-Directory Moves

The workflow above is simplest when using a **new, unique target name**, without overwriting files in use. When replacing an existing file, analyze `ATOMIC_MOVE` semantics on the exact provider; combining `ATOMIC_MOVE` with an existing target can be implementation-dependent. If moving between two directories, namespace durability may require syncing **both source and destination directories**. Moving across **two different filesystems** may fail to support atomic moves altogether.

If users must never see a missing file, prefer **immutable versioned names** like `invoice-42.v3.pdf` and swap a separately managed metadata/pointer once the new version is complete. That makes rollback and checksum verification clearer than overwriting old contents directly.

## 5. Java NIO Example: Writing a Temp File and Publishing Atomically

The snippet below implements what **can be expressed portably in Java NIO**: creating a temp file in the target directory, writing all bytes, calling `FileChannel.force(true)`, and requesting `ATOMIC_MOVE`. It assumes a unique, non-existent target name; if atomic move is unsupported, it errors out rather than silently falling back to non-atomic copy/move.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.UUID;

public final class FilePublisher {
    private FilePublisher() {}

    public static Path publishBytes(Path directory, byte[] payload)
            throws IOException {
        // directory must exist on a properly configured filesystem.
        // Never accept client-supplied filenames without validation.
        String name = UUID.randomUUID() + ".bin";
        Path target = directory.resolve(name);
        Path temp = Files.createTempFile(directory, ".upload-", ".tmp");

        try {
            try (FileChannel channel = FileChannel.open(
                    temp,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {
                ByteBuffer buffer = ByteBuffer.wrap(payload);
                while (buffer.hasRemaining()) {
                    channel.write(buffer);
                }
                channel.force(true); // Request syncing file data + metadata.
            }

            // Fresh target, same directory/filesystem; no silent downgrade.
            // Provider may throw AtomicMoveNotSupportedException.
            Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);

            // MUST BE ADDED ON SUPPORTED PLATFORMS:
            // sync parent directory to make the new directory entry durable.
            // Java NIO does not guarantee portable directory fsync.
            // Do not claim power-loss durability until this step
            // has succeeded per deployment contract.
            return target;
        } catch (AtomicMoveNotSupportedException error) {
            throw new IOException("Storage does not support atomic move", error);
        } finally {
            // If move succeeded, temp is gone; if failed, clean up temp.
            Files.deleteIfExists(temp);
        }
    }
}
```

This is an **implementation skeleton**, not a universal power-loss-safe publish function across all OSs. When durable publish guarantees are required, add directory sync using platform-specific capabilities; if the environment lacks verified support, **never claim the API guarantees data survives power loss**. In addition:

- `Files.createTempFile` creates a uniquely named temp file; code must not place temp files on a different filesystem and copy to the target, as copy lacks atomic rename semantics.
- The snippet uses `byte[]` for ease of learning; for large files, stream bytes into `FileChannel`, compute hashes incrementally, and enforce sensible size limits.
- Never accept unvalidated client-supplied paths, which risks **path traversal** or writing outside allowed areas. Prefer server-generated IDs, preconfigured directories, and least-privilege permissions.
- In production error handling, preserve the **root cause**; temp cleanup in `finally` can also fail and needs logging/garbage-collection policies.
- If the contract requires the target **must not already exist**, enforce uniqueness or creation conditions strictly on the specific provider. Never rely on a standalone `Files.exists(target)` check to prevent race conditions.

### Separating Data Publication from Business Metadata Writes

Do not update `status = 'READY'` in the database solely because `Files.move` returned. Calling code must know when directory-entry sync finished, or adopt a protocol tolerant of lost filenames and able to regenerate after crash. Store `sha256`, size, and version IDs to recover and verify contents.

## 6. WAL: Write Ordering Inside a Relational Database

Relational DBMSs have their own durability mechanisms. With **write-ahead logging (WAL)**, changes on a data page are described in a log record before the modified data page is allowed to be written durably. Fundamental rule:

> **The log describing a change must be durable before the corresponding data page is durably written.**

This is the **write-ahead rule**. It does not require flushing entire data pages to disk at commit time; the database can keep dirty pages in memory and write them later. On restart, the system replays the log to reconstruct committed changes not yet present in data files.

```mermaid
sequenceDiagram
    participant App as Java Application
    participant DB as Database engine
    participant WAL as Durable WAL
    participant Data as Data pages
    App->>DB: BEGIN; UPDATE ...
    DB->>DB: Modify page in buffer + create WAL record
    DB->>WAL: Write and flush WAL per durability needs
    DB-->>App: COMMIT succeeds per configuration
    DB->>Data: Write dirty pages when convenient / at checkpoint
    Note over WAL,Data: If crash occurs before data pages are written, recovery replays WAL
```

### 6.1. Why Not Write Data Pages First and WAL Afterward?

Suppose a database writes a new data page containing transaction state, while its corresponding WAL is not yet durable and power fails. Upon restart, the database may lack information needed to identify or recover that change consistently with transaction semantics. Hence, WAL is synced **before** dependent data pages are pushed to the device.

Commit durability also depends on configuration: in PostgreSQL, with `fsync = on` and `synchronous_commit = on` on flush-compliant storage, the server typically waits for required WAL to be durably written **before reporting commit success**. With `synchronous_commit = off`, PostgreSQL can acknowledge a transaction and still lose recent commits on crash; that is a **durability-for-write-latency trade-off**, not the same guarantee.

`fsync = off` is a dangerous production setting because it can cause loss of integrity after a crash. `full_page_writes`, checksums, and page-write mechanisms serve distinct protective roles; they cannot turn a storage device that ignores flushes into an unconditionally safe one.

### 6.2. Commit, WAL Flush, Checkpoint, and Backup Are Not the Same

| Term | Purpose | Distinction to keep in mind |
| --- | --- | --- |
| **Commit** | Completes transaction and acknowledges per current durability contract | Does not mean all data pages were written to files immediately |
| **WAL flush** | Protects log records needed to recover | Depends on synchronous commit config and storage hardware |
| **Checkpoint** | Bounds recovery work by bringing state/logs to a consistent milestone | Not a replacement for commit, and standard durability need not wait for checkpoints |
| **Backup/replication** | Enables recovery when losing a device, storage zone, or server | Does not replace atomic transactions on the active node; requires restore testing |

Learners can inspect PostgreSQL settings via **read-only** queries:

```sql
SHOW fsync;
SHOW synchronous_commit;
SHOW full_page_writes;
```

Never change these parameters in production merely to run an example. Also distinguish **local durable commit** from **commit present on replicas**: synchronous replication, acknowledgements, and data-loss scopes are configured separately.

### 6.3. WAL Does Not Pull an External Filesystem into the Transaction

WAL protects changes managed by the **database engine**. A PDF file saved by Java under `/assets` does not automatically join PostgreSQL’s transaction. On `COMMIT` in JDBC, the database commits only state it manages itself; it does not simultaneously `fsync` an external PDF, `rename` it, and `fsync` an external directory.

This boundary is very often overlooked when building file storage, image processing, report generation, or document-export services.

## 7. Coordinating Files with Metadata in the Database

### 7.1. Two Dangerous Orderings

Suppose an application stores `file_asset(id, path, status)` in the database and writes contents externally.

**Approach A — publishing metadata too early:**

```text
1. INSERT file_asset(..., status = 'READY') into DB.
2. COMMIT succeeds.
3. Begin writing file.
4. Power fails mid-write.
=> Metadata READY exists, yet the file may be missing/corrupted.
```

**Approach B — file finishes, metadata not yet committed:**

```text
1. Write, sync, and publish complete file.
2. Prepare INSERT/UPDATE metadata into DB.
3. Power fails before DB COMMIT.
=> File may exist with no READY record referencing it.
```

Approach B is typically **easier to recover** if the system uses stable ID-based filenames, garbage-collects orphan files, and never serves files lacking `READY` metadata. Still, it **is not a single atomic transaction** spanning filesystem and database.

### 7.2. A Practical Protocol: `PENDING` → `READY`

Simple PostgreSQL design:

```sql
CREATE TABLE file_asset (
    id UUID PRIMARY KEY,
    relative_path TEXT NOT NULL UNIQUE,
    byte_size BIGINT NOT NULL CHECK (byte_size >= 0),
    sha256_hex CHAR(64) NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('PENDING', 'READY', 'FAILED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    ready_at TIMESTAMPTZ
);
```

Workflow:

1. **Create durable ID and `PENDING` metadata:** insert inside a DB transaction; record expected size/hash if known, or update on completion. Download APIs **serve only `READY` records**.
2. **Create temp file with unique ID and version:** write contents, verify size and checksum, sync file.
3. **Publish filename:** atomic rename/move on the same filesystem, sync directory entry per platform contract.
4. **Transition to `READY` in a DB transaction:** only after confirming required file durability; update `ready_at` and verified attributes.
5. **Failure recovery:** a reconciliation job finds stale `PENDING` records, checks corresponding files, finishes idempotently if valid or cleans files/marks `FAILED`; handles unreferenced files per retention policy.

```mermaid
flowchart TD
    A[Create file_asset PENDING in DB] --> B[Write temp file contents]
    B --> C[Verify hash / size]
    C --> D[Sync file]
    D --> E[Atomic rename]
    E --> F[Sync directory per platform]
    F --> G[Commit metadata READY]
    G --> H[API allows downloading file]
    B --> I{Crash / error?}
    E --> I
    F --> I
    I --> J[Reconciler inspects PENDING and file]
    J --> K[Complete idempotently or clean up data]
```

One way to update metadata in step 4:

```sql
UPDATE file_asset
SET status = 'READY', ready_at = now()
WHERE id = ? AND status = 'PENDING';
-- Check updated row count; use PreparedStatement in Java.
```

If `UPDATE` modifies zero rows, do not treat the operation as successful: another request may have finalized the file, the ID may be wrong, or the status may no longer be `PENDING`. Retry logic must inspect current status and checksum before deciding. To prevent files from being served directly outside the API, store them outside web-server public roots and grant access only once the DB publishes `READY`.

### 7.3. Crash Scenarios in the `PENDING` → `READY` Protocol

| Crash point | DB | Filesystem | Recovery direction |
| --- | --- | --- | --- |
| Before creating `PENDING` | No record | Unwritten or leftover temp file depending on order | Clean unowned temp files |
| After DB `PENDING`, before file complete | `PENDING` | Missing file or temp file | Retry/clean by ID |
| After durable file publish, before DB `READY` | `PENDING` | Complete file | Reconciler verifies checksum then marks `READY` or cleans per policy |
| After DB `READY` | `READY` | Durably published file per device contract | Serve reads; still need backups and hardware error monitoring |

A stuck `PENDING` row should not be ignored forever. Use a reconciliation job with **age thresholds**, **leases/owners**, or processing states to avoid deleting files actively written by another worker. When multiple workers run, coordinate concurrent updates on status records via `WHERE` conditions or appropriate locks.

### 7.4. When Should File Content Be Stored Directly in the Database?

When file sizes, access frequency, and costs fit, storing contents as `bytea` or a DB-managed blob mechanism simplifies **atomicity between metadata and content**, since one transaction governs both. In return, database size, WAL, replication, backups, and bandwidth can grow substantially. Decisions must rest on workload and backup needs, rather than always assuming external files are superior.

With object storage, follow that API’s specific contract for object creation, read-after-write behavior, versioning, and retries. Never apply POSIX directory `fsync` assumptions verbatim to remote object storage services.

## 8. Common Implementation Mistakes

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| Using stream `flush()` to claim durability | Only pushes Java buffers to lower layers | Use file sync APIs and verify platform guarantees |
| Writing directly to a filename clients currently read | Readers can observe truncated bytes or half-written versions | Write temp file, validate, and publish complete version |
| Calling `fsync` on file only, skipping directory entry | Newly created/renamed entry may not be durable | Sync directory per OS/filesystem contract |
| Believing `ATOMIC_MOVE` guarantees power-loss survival | Atomic namespace operation is not automatically durable publication | Combine file sync, rename, and directory sync |
| Committing DB `READY` before the file is ready | Metadata points to missing/corrupted content | Use `PENDING` status; transition to `READY` only after file is complete |
| Ignoring `IOException` or `SQLException` | Success may be falsely reported, creating divergent state | Log, roll back transaction, idempotent retry, reconciliation |
| Disabling DB `fsync` to boost throughput | Cuts wait time while breaking durability guarantees and risking corruption | Optimize workload/batching/IO while keeping safe configs |
| Treating RAID/replicas as backups | Replication propagates accidental deletions and logical corruption | Keep versioned backups, restore tests, and RPO/RTO plans |

### Security and Integrity Notes

Beyond durability, ensure data cannot be tampered with without authorization. Server-generated filenames mitigate path traversal; checksums like SHA-256 detect byte mismatches between files and metadata, yet **checksums do not provide origin authentication** if an attacker modifies both file and checksum. Access controls, encryption, key management, and audit logs form separate security layers.

## 9. Performance: What Is the Cost of Safe Write Ordering?

`fsync` and directory-entry sync increase latency, especially on workloads with many small files. WAL also carries write and flush costs; slow storage or slow replicas can raise commit latency.

Metrics to monitor:

| Metric | Monitoring goal |
| --- | --- |
| p50/p95/p99 file write, `force`, and publish duration | Pinpoint which step dominates latency |
| p95/p99 `COMMIT` duration | Separate transaction and WAL costs |
| Count of temp/orphan files, expired `PENDING` records | Detect failures straddling two storage systems |
| Throughput and I/O queue depth | Spot saturation when syncing many files |
| WAL bytes/sec, checkpoint I/O, replication lag | Observe database durability costs |
| `IOException`, `SQLSTATE`, and retry rates | Expose failures masked by retry logic |

Optimizations available **without dropping durability guarantees**:

- Combine multiple small business operations into one sensible transaction to leverage database **group commit** where workloads allow.
- Limit concurrent file writes to avoid saturating storage devices and inflating all queues.
- Use immutable filenames and update pointers/metadata only upon completion; avoid repeated in-place overwrites.
- Stream writes with suitable buffers for large files; compute checksums inline during writing rather than re-reading files unnecessarily.
- Define latency SLOs alongside RPO/RTO; never tweak `synchronous_commit`, `fsync`, or replication policies arbitrarily without understanding data-loss impact.

An application may intentionally choose **lower** durability for regenerable analytics logs, but must not accidentally apply that policy to invoices, transfers, or auditable records. Such choices are business contracts requiring explicit definition of what data may be lost on crash.

## 10. Testing Failures and Recovery

Durability is hard to verify with unit tests that only call `write()` and `read()`. Useful tests specify **stop points**, **simulated failure types**, and **post-recovery invariants**. For a file-publishing pipeline:

1. Stop worker after creating temp file before writing completes; verify API never exposes incomplete contents.
2. Fail after writing finishes before `force(true)`; verify `READY` status never appears.
3. Fail right after file sync before `ATOMIC_MOVE`; verify reconciler cleans/recovers temp file.
4. Fail after `ATOMIC_MOVE` before directory entry sync; verify pipeline does not treat outcome as completed durable publish.
5. Fail after durable file publish before DB `READY`; verify reconciler uses ID, hash, and size.
6. Fail after DB `READY`; verify file matches checksum and stays servable, assuming intact storage.

Fault injection at exact method boundaries works well for testing **recovery logic**. Still, `kill -9` on an application process is not equivalent to whole-machine power loss: OS page caches can survive and keep flushing. Verifying **power-loss** survival requires specialized test environments or controlled I/O simulation—never pull power on production machines.

For databases, test recoverability of committed transactions, schema consistency, and **restore from backups** in an isolated environment. Do not merely count created backups; verify restorability and real RPO/RTO compliance.

## 11. Case-Study Exercises

**Scenario A — PDF missing after restart.** Java writes `receipt.pdf` using `Files.write`, inserts into DB with `status='READY'`, and returns HTTP `201`. Power fails. After reboot, the DB has the record while the file is gone. Identify two missed durability boundaries and propose a safer ordering.

**Scenario B — Is atomic rename enough?** An app writes a temp file, calls `FileChannel.force(true)`, `Files.move(..., ATOMIC_MOVE)`, and returns success immediately. Under POSIX models, what remains unguaranteed when the directory entry is not synced?

**Scenario C — WAL and checkpoints.** PostgreSQL acknowledges `COMMIT` under proper WAL sync settings. The modified data page has not yet been checkpointed. The server crashes. Must that transaction be lost? Explain WAL’s role.

**Scenario D — Orphan file.** A file was durably published, yet the transaction updating metadata to `READY` failed. After service restart, how should recovery proceed safely without creating two records for one file?

**Scenario E — Retries and side effects.** A worker writes a file and metadata, then sends a notification email. A connection error leaves the worker unsure whether the DB commit succeeded, so it retries. What design prevents sending the email twice?

### Suggested Answers

1. `Files.write` does not guarantee both file contents and directory entry are durable; additionally, DB `READY` committed before file completion. Use temp file, file sync, atomic rename, platform-appropriate directory sync, and only then commit `READY`, or adopt a `PENDING`/`READY` protocol with reconciliation.
2. The final filename entry lacks a post-crash durability guarantee. Atomic rename ensures atomic visibility while running, not that the directory entry survives power loss.
3. **Not necessarily lost:** durable WAL lets recovery replay committed changes onto data pages, even if checkpoints before the crash had not written those pages yet.
4. Keep `PENDING` status, verify file by stable ID, size, and checksum. The reconciler can finalize `READY` via a conditional/idempotent update or clean the file per policy, avoiding minting unnecessary new IDs.
5. Insert an **outbox event** in the same DB transaction as metadata updates; a separate worker sends emails per event ID with receiver-side idempotency/deduplication. If an email sends yet the ack fails to save, the outbox may still retry, so deduplication is mandatory rather than promising absolute exactly-once from outbox alone.

## 12. Checklist Before Publishing Durable Data

- [ ] Clearly identify **failure classes** to tolerate: process crash, OS crash, power loss, device loss, or zone loss.
- [ ] Distinguish data, file metadata, directory entry, and business metadata in DB.
- [ ] Never treat library `flush()` or completed `write()` as equivalent to `fsync`.
- [ ] Write temp file, sync contents, publish atomically on same filesystem, and sync directory entry when platform contract requires.
- [ ] Confirm Java/OS/filesystem/storage genuinely support stated guarantees; never silently downgrade atomic/durable operations.
- [ ] Set `READY` metadata **after** contents are ready; maintain `PENDING`, idempotent retries, and orphan cleanup.
- [ ] Understand WAL flush, checkpoints, and commit durability settings of the active DB.
- [ ] Protect paths, access permissions, file sizes, and checksums.
- [ ] Measure sync/commit latency, monitor temp files and stale `PENDING` records; test crashes at every boundary.
- [ ] Maintain backups, run restore tests, and publish RPO/RTO aligned with business needs.

**Takeaway:** The order in which write statements are called **is not automatically** the order surviving a crash. For files, coordinate syncing **file contents and metadata**, publishing the name **atomically**, and syncing the **directory entry** per platform contract. For databases, WAL and commit settings govern transaction recovery guarantees. When Java persists content outside the database, establish an explicit metadata-publication and reconciliation protocol so failures never leave missing or corrupted data marked `READY`.
