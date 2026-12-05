# File Locking Across Multiple Processes

When a Spring Batch job reads thousands of large files, a natural scaling approach is running **multiple workers/processes** that scan a shared directory or process files dispatched by a manager. If two processes pick up the same file, both can read and write results for the exact same records. The consequence is not merely wasted CPU/I/O: outputs can be **written twice, double-counted, partially written, or falsely marked completed when one worker actually failed**. Therefore, you need a mechanism defining **which process is authorized to process which file, how long that authority lasts, and what happens if the process dies mid-flight**.

This lesson belongs to the **File scaling** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module focuses on scaling Spring Batch for large data workloads with multi-threaded steps, parallel steps, partitioning, and appropriate distributed patterns; learning how to measure bottlenecks, ensure thread safety, handle retry/restart, operate jobs, and select architectures based on real-world resources. The **"File Locking Across Multiple Processes"** topic dives into OS-level file locking, database claim/lease alternatives, keeping input snapshots stable, and duplicate-prevention measures in Spring Batch.

**Core principle:** **a file lock is an access coordination mechanism**, not an exactly-once processing guarantee. A lock can stop two cooperative processes from reading the same file at the same time, but it **does not roll back committed outputs, replace `JobRepository`, protect external side effects, or guarantee correctness across every network filesystem**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify race conditions when multiple JVMs, workers, or containers scan the same directory.
2. Distinguish **advisory OS file locks**, **sidecar lock files**, **atomic rename**, **manifest/DB claims**, and **lease + fencing tokens**.
3. Use Java NIO `FileChannel.tryLock()` / `FileLock` with proper lifecycle management, understanding `OverlappingFileLockException`, process crashes, and OS differences.
4. Explain why checking `Files.exists(path)` before creating a file, or seeing a `.lock` file exist, **is insufficient for safe locking**.
5. Design immutable file handoffs from producer to Spring Batch so workers never read files still being written.
6. Combine file-level splitting with `Partitioner`, `ExecutionContext`, `@StepScope`, `JobRepository`, and immutable input snapshots.
7. Implement database-backed claims/leases with atomic operations and know when **fencing** is needed to block stale workers.
8. Design idempotent writers and `READY → PROCESSING → COMPLETED` state manifests so restarts never misprocess work.
9. Test with **two real processes**, crashes, network failures, lock expirations, stale workers, and two workers racing for the same file.
10. Evaluate throughput, file skew, I/O contention, locking overhead, and scalability trade-offs to choose the right scaling model.

**Running scenario:** an inbox directory receives 8,000 CSV files per hour; each file carries a version ID and thousands of transactions. Two Spring Batch managers run simultaneously on two pods during a rolling deployment; each manager has multiple workers. If both scan the inbox and grab `transactions-042.csv`, that file's records can be ingested twice. We need an explicit coordination contract: files must be **published completely**, one worker must claim ownership, data must be processed with safe checkpoints/replays, and files must be marked completed only once business outcomes are durable.

## 2. Why Do Multiple Processes Collide on One File?

A typical scenario when every worker scans the same directory:

~~~text
12:00:00.000 Worker A: list inbox/*.csv
12:00:00.001 Worker B: list inbox/*.csv
12:00:00.002 Worker A: sees file-042.csv is READY
12:00:00.003 Worker B: sees file-042.csv is READY
12:00:00.004 Worker A: opens file-042.csv
12:00:00.005 Worker B: opens file-042.csv
12:00:00.100 Both A and B write transactions from file-042.csv
~~~

This is a **check-then-act / TOCTOU** bug: observing that a file is free at check time **does not guarantee** it remains free when processing starts.

~~~mermaid
sequenceDiagram
    participant A as Worker A
    participant F as Shared File
    participant B as Worker B
    A->>F: exists / status = READY?
    B->>F: exists / status = READY?
    F-->>A: Yes
    F-->>B: Yes
    A->>F: Read and process
    B->>F: Read and process
    Note over A,B: Both believe they are the owner
~~~

**Other forms of contention:**

- **Two readers** reading the same immutable file: physically reading may succeed without error, but **executing business effects twice** causes duplicate processing.
- **Reader and producer** opening a file still being written: the reader may see incomplete data, a premature EOF, or truncated records.
- **Two writers** writing to the same output file: bytes can interleave, overwrite, break renames, or corrupt the file.
- **New worker and old worker** processing concurrently after timeout/lease expiry: both processes can keep running without fencing.
- **Two `JobExecution` runs** sharing the same inbox and business DB: Java thread-level locking is insufficient.

## 3. File Locking, Job Ownership, and Idempotency Are Three Separate Problems

| Mechanism | Question it answers | Typical scope | What it does NOT guarantee |
| --- | --- | --- | --- |
| **OS FileLock** | Who holds the lock on a file byte range? | Processes/JVMs on supported OS and filesystems | Exactly-once business effects, fencing across network partitions |
| **Sidecar lock file** | Is there a coordination object tied to the file? | `.lck` file path; valid only with an atomic operation/protocol | File existence alone does not prove the owner is alive |
| **Atomic rename/claim** | Who moved the file into processing state first? | A single filesystem with suitable rename semantics | Crash restart, lease expiry, external DB side effects |
| **DB manifest claim** | Which worker owns the logical file entry in the catalog? | All processes sharing the DB | Stopping an old worker from writing if the sink lacks fencing |
| **Lease** | Is processing authority still valid? | State with controlled expiration | That the old worker has actually stopped on expiration |
| **Fencing token** | Which ownership generation is currently permitted to write? | Sink must verify the token | Has no effect if the writer ignores the token |
| **Idempotent writer** | Does replaying the same logical record create duplicate effects? | Business DB/API with operation keys | Assigning ownership or preserving snapshots |
| **JobRepository** | How far did the Step/JobExecution progress? | Spring Batch metadata | Replacing business dedup or OS locks |

For file scaling, combine multiple layers: **producer handoff → file identity/manifest → worker ownership → transactional processing + checkpoints → idempotent sink → completion/reconciliation**. Simply adding `synchronized` in a Java service does not resolve contention across JVMs.

## 4. How Do OS File Locks Actually Work?

Java NIO provides `FileChannel.lock()` and `FileChannel.tryLock()`, returning `java.nio.channels.FileLock`. The lock attaches to a byte range of an open file and is governed by the **operating system / file provider**.

~~~text
Process A                       File system                       Process B
   | FileChannel.tryLock()           |                                |
   |-------------------------------->|                                |
   |  lock acquired                  |                                |
   |<--------------------------------|                                |
   |                                 |<-------------------------------|
   |                                 |           tryLock()
   |                                 |------------------------------->|
   |                                 |          lock unavailable      |
   | process exits/closes lock       |                                |
   |-------------------------------->|                                |
   |                                 |          Process B can retry
~~~

### Important Properties

- `tryLock()` attempts to acquire the lock **immediately**, returning `null` if another process holds it; `lock()` blocks according to API semantics.
- Within the same JVM, requesting an overlapping lock throws `OverlappingFileLockException` rather than returning `null`. Java file locks are **JVM-scoped**, not per-thread mutexes.
- `FileLock` must be **released/closed**; closing the underlying channel also releases the lock. When a process dies, the OS normally releases its internal lock, **though a sidecar `.lck` file may remain on disk**.
- On many POSIX systems, file locks are **advisory**: a process that does not participate in the protocol can still read/write the file. Some platforms/filesystems exhibit mandatory locking or different access errors—always test.
- The API does not inherently guarantee locks across all network filesystems, object storage, container mounts, or failover states. NFS/SMB each have their own semantics, caches, and timeouts.

**Acquiring a lock only proves the OS/filesystem granted the lock at that instant.** It does not prove the input file is completely written, does not prove business data is ingested only once, and does not replace checkpoints/restarts.

## 5. Java NIO Sidecar Lock Snippet with Proper Lifecycle

A pragmatic pattern for **processes on the same host or a shared filesystem with verified lock semantics** is locking a **fixed-path sidecar file** paired with the input file. Advantage: you never open the input file for writing, and every worker shares the same lock target.

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.Callable;

final class LocalFileLockCoordinator {
    /**
     * Returns false if another owner holds the OS lock.
     * The action runs synchronously to completion before releasing.
     */
    boolean tryProcess(Path inputFile, Callable<Void> action)
            throws Exception {
        Path lockPath = inputFile.resolveSibling(
                inputFile.getFileName().toString() + ".lck");

        try (FileChannel channel = FileChannel.open(
                lockPath,
                StandardOpenOption.CREATE,
                StandardOpenOption.WRITE)) {
            FileLock acquired;
            try {
                acquired = channel.tryLock();
            } catch (OverlappingFileLockException busyInSameJvm) {
                return false;
            }
            if (acquired == null) {
                return false; // Another process holds this region.
            }

            try (FileLock ignored = acquired) {
                action.call();
                return true;
            }
        }
    }
}
~~~

Invocation example:

~~~java
Path input = Path.of("/data/inbox/transactions-042.csv");
boolean owner = new LocalFileLockCoordinator().tryProcess(
        input,
        () -> {
            // Read snapshot file, process synchronously, and verify outcome.
            // JobRepository/business DB determines whether work is COMPLETED.
            runFileImportSynchronously(input);
            return null;
        });

if (!owner) {
    // Do not treat as a data error; skip the file held by another owner
    // or schedule retry/backoff according to policy.
}
~~~

**Scope note:** `runFileImportSynchronously` is a domain method you must implement yourself. Do not merely call an **async job launch** method and return: once `action.call()` returns, the `FileLock` is released, and another worker can acquire the lock while the job is still running. The lock must span **the entire duration requiring exclusivity**.

### Essential Rules for Sidecar Locks

1. **Every** process must compute **the exact same lock path** for the same logical input. Normalize source, version, path, and tenant namespace before deriving the key.
2. **Never delete the `.lck` file on lock release**. On inode-based filesystems, Process A may hold a lock on the old inode, unlink the file, and Process B creates a new inode at the same name and also acquires a lock: **split-brain**.
3. Never rely on `Files.exists(lockPath)` to infer lock state; **the file can exist without any active OS lock**. Keep the sidecar file persistent while processing authority is determined by holding the lock itself.
4. Never use `CREATE_NEW` alone without stale cleanup: if a process dies, the file stays behind and blocks everyone forever. Stale removal is itself a race without a proper protocol.
5. Never place lock files in world-writable directories or allow arbitrary symlinks. Validate canonical roots, permissions, and threat models—especially across Windows/Linux differences.
6. Closing another `FileChannel` pointing to the same lock file can affect lock semantics on some OSes. Keep lock and channel lifecycles clean and avoid unnecessary sharing/overlap.
7. `tryLock()` can throw `IOException` due to I/O or permission errors. **Never classify infrastructure errors as "file busy"**; fail/alert or apply bounded retries per policy.

## 6. A File Lock Is Not a Business Lock

Suppose both workers A and B obey the sidecar lock. A acquires the lock, imports 99% of records across multiple DB-committed chunks, then crashes. The OS releases the lock. B acquires the lock and restarts the file from the beginning:

~~~text
Worker A: lock acquired
  chunks 1..20 COMMIT
  process crash

OS: file lock released

Worker B: lock acquired
  starts file from beginning
  chunks 1..20 replay
~~~

If the writer executes `UPDATE balance SET amount = amount + :delta`, the same transaction can be added twice. **`FileLock` does not roll back 20 committed chunks**. The solution is `JobInstance` checkpoints where appropriate, immutable input files, and a writer **idempotent by business key**.

### Distinguishing Three Milestones

| Milestone | What it means | What it does NOT prove |
| --- | --- | --- |
| Holding a file lock | Process holds protocol authority to interact with the file | Whether the file was processed or DB committed |
| Chunk DB commit | Some business effects are durable | Whole file completed, or manifest marked COMPLETED |
| File COMPLETED in manifest | Application contract for the file is complete | External APIs/events ran once without dedup |

Reliable results require **ownership, checkpoints, business idempotency, and state manifests** designed consistently together—not merely locking a file.

## 7. Never Read a File While the Producer Is Still Writing

Even a **single reader** can read incomplete data if the producer is appending to the file and **does not participate in the same lock**. The inbox handoff contract is just as important as locking.

**Producer handoff pattern within the same filesystem:**

~~~text
Producer writes:
  incoming/transactions-042.csv.part
  -> flush/close, verify checksum and record count as needed
  -> Files.move(.part, ready/transactions-042.csv, ATOMIC_MOVE)

Consumer sees:
  scan only ready/*.csv
  -> validate manifest/snapshot
  -> claim file, read immutable content
~~~

~~~java
Files.move(tempFile, readyFile,
           StandardCopyOption.ATOMIC_MOVE);
~~~

**Conditions/limits:** `ATOMIC_MOVE` is supported only where the filesystem/file provider allows it (typically same filesystem); otherwise it throws `AtomicMoveNotSupportedException`. It makes the name transition atomic per FS semantics, **does not automatically guarantee fsync of file data and directory metadata across power loss**, and does not replace multi-consumer file ownership. Overwrite behavior when the target already exists with `ATOMIC_MOVE` is provider-dependent; choose non-colliding names/versions and an explicit policy.

**Never** rely on `Thread.sleep(500)` after seeing a file to decide writing is finished. Writing may pause longer or the producer may reopen the file. For object storage, use **object versions/ETags/manifests/ready markers** and an appropriate publish contract; never assume POSIX rename/lock exists.

## 8. Why Is an Existing `.lock` File Not Enough?

A common broken implementation:

~~~java
if (!Files.exists(lockPath)) {
    Files.createFile(lockPath);
    process(inputFile);
}
~~~

Two processes can both see "does not exist" and race to create the file. `createFile` (similar to `CREATE_NEW`) lets **one process win creation** on filesystems supporting atomic create, yet **merely creating a file** provides no ownership recovery. When the winner dies, the file remains forever.

Another broken implementation:

~~~text
If .lock has existed for over 10 minutes:
  Process B deletes .lock and recreates it.

But Process A might still be processing slowly or hit a network pause.
Process A and B may both think they own the file.
~~~

**Deleting stale locks by file age** is valid only within a protocol that already solves **liveness, fencing, atomic owner transfer, and sink behavior**. Checking timestamps and deleting a file does not stop the old worker from continuing to commit.

## 9. Atomic Rename to Claim Files: Strengths and Limits

Another pattern moves a file from `ready/` to `processing/<worker-id>/`. If the rename executes **atomically** on a suitable filesystem, two workers cannot both successfully move the same file out of the source directory under the same protocol.

~~~text
ready/file-042.csv
   -> Worker A atomic rename ->
processing/worker-A/file-042.csv

Worker B tries to rename old source -> source no longer exists, claim fails.
~~~

**Strengths:** simple, effective on local filesystems/same mounts, and reduces the number of workers opening the same file. **Limits:**

- Rename **does not solve crash recovery**: the file stays in `processing` after a worker dies; you must decide when to move it back to `ready`, who is allowed to do so, and how to stop a lingering old worker.
- `Files.move` across **different filesystems** cannot be assumed atomic; copy+delete is not an atomic claim.
- Never assume `ATOMIC_MOVE` provides no-overwrite compare-and-swap semantics; prevent target collisions and test the provider.
- On NFS/SMB, test exact rename visibility and failover semantics; on S3/object storage there is no true POSIX rename.
- If downstream references inputs by fixed paths, moving breaks paths/snapshots. A manifest + read-only immutable objects may fit better.

**When a job restarts**, a file sitting in `processing` does not prove it failed or succeeded; inspect outputs/checkpoints/`JobRepository` and ownership before deciding to requeue.

## 10. Why Do NFS, SMB, and Object Storage Need Dedicated Designs?

Not every shared storage environment offers local-disk locking semantics.

| Environment | Conditions to verify | Risks |
| --- | --- | --- |
| Local ext4/XFS/NTFS | OS lock behavior, permissions, path canonicalization, process crash | Advisory access, same-JVM overlap, stale sidecars |
| NFS | Server-side lock manager/protocol version, sessions, reconnect, node failover | Lock loss or recovery delays, client caching, split-brain on network faults |
| SMB | Share modes, leases/oplocks, reconnect, server failover | Lock/rename differences across clients, servers, and OSes |
| Kubernetes shared volume | CSI driver, mount options, network FS semantics, pod rescheduling | Pods may see files at different times; locks may not behave like local disk |
| S3/Blob/Object storage | Versioning, ETags, conditional requests, provider consistency | No `FileChannel` POSIX locks; rename is usually copy/delete |

**Never claim "NFS never supports locks" or "NFS locks are always safe"**: verify the exact NFS version, server, mount options, failover behavior, and libraries. During prolonged disconnects, an old client may **believe it still holds authority** while the coordinator grants authority to another worker. When business effects matter, move ownership into a database/coordination service and enforce **fencing tokens checked by the sink**.

With object storage, you can use **conditional PUT / `If-Match` / `If-None-Match`** when supported and tested against provider semantics, or more simply a database manifest. Never emulate POSIX locks by checking whether a `.lock` object exists and overwriting it arbitrarily.

## 11. File Identity Must Be Stable Before Choosing a Lock

One file can appear under multiple paths (symlinks, mount aliases, relative paths), or keep the same name while contents/versions change. If lock paths are constructed from arbitrary names, two workers can lock **two different sidecars** while reading **the same underlying data**.

**An ideal manifest entry** includes:

- `fileId`: immutable ID of a logical source artifact or an immutable version.
- `sourceUri`: canonical path/URI within an allowed namespace.
- `sourceVersion`: object version, generation, or checksum/manifest version.
- `sizeBytes`, `expectedRecords`, `checksum` when integrity verification is needed.
- `batchKey`, `tenantId`, `partitionKey`: job scope and ownership.
- `status`, `claimedBy`, `leaseEpoch`, `leaseUntil`, timestamps, and error reason.

Example:

~~~json
{
  "fileId": "inbox-20261126-0042",
  "batchKey": "settlement-2026-11-26",
  "sourceUri": "file:///data/ready/transactions-042.csv",
  "sourceVersion": "sha256:20cb...87a9",
  "expectedRecords": 25000,
  "tenantId": "tenant-a",
  "partitionKey": "file-0042"
}
~~~

This is an **illustrative envelope**, not a Spring Batch built-in type. When a file's contents change, never accidentally reuse `fileId` as if the old input were intact. On object storage, a version ID is usually stronger than filename comparisons; ETags may not be whole-file checksums under all upload modes, so understand your provider's contract.

### Immutable Inputs Are a Prerequisite for Restart

Spring Batch readers persist checkpoints in `ExecutionContext`, but checkpoints are valid only when the file **keeps the exact same contents and record order**. If a producer appends to or replaces a file mid-job, "resuming from record 20,001" can skip or duplicate records because offsets have shifted. Freeze the snapshot/version before claiming, and **fail/reconcile** if checksum/size/metadata changes violate the contract.

## 12. Database Manifest: Coordinating Across Multiple Machines

When workers run across multiple nodes and the filesystem cannot provide strong enough locking, a database can act as the **ownership arbiter**. Each file is one manifest row; claiming uses a single atomic transactional operation—never an unlocked "SELECT READY then UPDATE."

~~~sql
CREATE TABLE file_manifest (
    file_id          VARCHAR(160) PRIMARY KEY,
    batch_key        VARCHAR(100) NOT NULL,
    source_uri       VARCHAR(500) NOT NULL,
    source_version   VARCHAR(160) NOT NULL,
    tenant_id        VARCHAR(100),
    expected_records BIGINT NOT NULL CHECK (expected_records >= 0),
    state            VARCHAR(20) NOT NULL
                     CHECK (state IN (
                         'READY', 'PROCESSING', 'COMPLETED',
                         'FAILED', 'QUARANTINED')),
    claimed_by       VARCHAR(160),
    lease_epoch      BIGINT NOT NULL DEFAULT 0,
    lease_until      TIMESTAMPTZ,
    completed_at     TIMESTAMPTZ,
    last_error_code  VARCHAR(80),
    UNIQUE (batch_key, source_uri, source_version)
);

CREATE INDEX idx_file_claim
    ON file_manifest (state, lease_until, file_id);
~~~

**Important:** a file is **not** a per-Java-object lock; it is a work item authorized by `file_id`/`source_version`. Workers sharing the database compete for claims via unique constraints and transactional updates. However, the manifest only records **who is currently supposed to be the owner**; it **does not automatically stop** an old worker from writing to the sink after its lease expires.

### A Valid File Lifecycle State Machine

~~~mermaid
stateDiagram-v2
    [*] --> READY: producer publish immutable file
    READY --> PROCESSING: worker claim
    PROCESSING --> COMPLETED: verified output + CAS completion
    PROCESSING --> FAILED: permanent failure/policy
    PROCESSING --> READY: recoverable failure / safe requeue
    PROCESSING --> PROCESSING: lease renewal or safe re-claim
    FAILED --> READY: approved repair/replay
    FAILED --> QUARANTINED: manual review
~~~

This is an **illustrative application state machine**. Never reset `COMPLETED` back to `READY` within the same snapshot once downstream has consumed the output; replays require business idempotency or a separately versioned correction job.

## 13. Claiming a File in PostgreSQL: One Atomic UPDATE

A worker claiming `file-0042` can run inside a **short transaction**:

~~~sql
UPDATE file_manifest
SET state = 'PROCESSING',
    claimed_by = :workerId,
    lease_epoch = lease_epoch + 1,
    lease_until = CURRENT_TIMESTAMP + INTERVAL '90 seconds'
WHERE file_id = :fileId
  AND (
      state = 'READY'
      OR (
          state = 'PROCESSING'
          AND lease_until < CURRENT_TIMESTAMP
      )
  )
RETURNING file_id, source_uri, source_version, lease_epoch, lease_until;
~~~

**Explanation:**

- PostgreSQL acquires a row lock during `UPDATE`; if two workers race to claim, only one can satisfy the predicate and transition state at a time.
- Zero rows returned: the file is **not claimable under current conditions**; do not process it.
- One row returned: the worker receives the new `lease_epoch` and source metadata to begin.
- Every re-claim after lease expiry increments the epoch; the new token represents a **new owner generation**.

Size the lease TTL for your workload and implement **heartbeat renewal**. Never assume "this file will definitely finish within 90 seconds" if processors can be slow or hit GC pauses. Use **DB clock time** to avoid clock skew across pods.

### Do Not Hold a DB Row Lock for the Entire File Processing Duration

**Operationally wrong:** opening a transaction, running `SELECT FOR UPDATE` on the manifest row, and holding that DB lock for hours while reading/writing the file. That pins connections and locks far too long, causing contention and timeout failures.

**Right:** claim in a short transaction, **commit the claim**, process the file, renew the lease periodically, and CAS-update completion once the outcome is verified. When strong fencing is required, the business sink must verify owner generation **inside each write transaction** or use an equivalent fencing mechanism.

## 14. Heartbeat and Completion Keyed by Owner/Epoch

An active worker can renew its lease:

~~~sql
UPDATE file_manifest
SET lease_until = CURRENT_TIMESTAMP + INTERVAL '90 seconds'
WHERE file_id = :fileId
  AND claimed_by = :workerId
  AND lease_epoch = :epoch
  AND state = 'PROCESSING'
  AND lease_until >= CURRENT_TIMESTAMP;
~~~

**Rows updated must equal 1.** If 0, the worker has lost ownership per protocol; it must **stop writing/refuse to commit** or switch to reconciliation rather than silently processing millions more records.

Upon completion and reconciliation:

~~~sql
UPDATE file_manifest
SET state = 'COMPLETED',
    completed_at = CURRENT_TIMESTAMP,
    lease_until = NULL
WHERE file_id = :fileId
  AND claimed_by = :workerId
  AND lease_epoch = :epoch
  AND state = 'PROCESSING'
  AND lease_until >= CURRENT_TIMESTAMP;
~~~

If the completion update returns 0, **never assume valid ownership completion**. The lease may have expired, another worker may have taken over, or state may have changed. Inspect outputs, stale workers, and recovery policies.

**Common bug:** heartbeats run on a background thread while the business writer never checks the lease/token. Worker A loses ownership during a network pause, B claims a new epoch, and A keeps committing to the DB because its writer thread is unaware. Heartbeats detect ownership loss sooner, but **are not absolute fencing**.

## 15. Lease Expiry Does Not Mean the Old Worker Is Dead

A split-brain scenario:

~~~text
T0 Worker A claims file-042, epoch=7, TTL 90s.
T1 Worker A stalls due to GC pause/network partition.
T2 Lease expires; Worker B claims epoch=8.
T3 Worker B begins writing output.
T4 Worker A wakes up, still holding buffered records.
T5 If the sink does not check epoch, A also writes output.
~~~

~~~mermaid
sequenceDiagram
    participant A as Worker A (epoch 7)
    participant DB as Manifest DB
    participant B as Worker B (epoch 8)
    participant S as Business Sink
    A->>DB: claim(epoch 7)
    Note over A: GC pause / network loss
    B->>DB: claim(expired) -> epoch 8
    B->>S: write(epoch 8)
    A->>S: write(epoch 7, stale)
    Note over S: Must reject epoch 7 per fencing protocol
~~~

A **fencing token** is a monotonically increasing generation number (such as `lease_epoch`). The sink must be designed to **reject effects from an older epoch** once a newer owner has been issued a higher token.

### Conditions for Meaningful Fencing

- Every ownership grant for the same file **increments the epoch**.
- Every business write exposed to stale-worker risk **carries the epoch** or is authorized inside a properly coordinated transaction.
- The sink **actually rejects stale epochs**; merely logging `epoch` is not enough.
- If the sink is another DB, external API, or output file, enforce fencing at **that sink itself**, or make operations idempotent / publish only after bounded validation.
- **Fencing and idempotency solve different problems**: fencing blocks an old owner from writing; idempotency stops the same logical effect from being applied twice.

A manifest DB row storing an epoch is **useless** if the output writer ignores it. For critical effects, consider checking the manifest lock/epoch in the same database transaction before writing, or having the sink track `last_accepted_epoch` per key and reject older requests.

## 16. Fencing Illustration When Manifest and Sink Share the Same Database

An easier-to-reason-about approach in PostgreSQL is forcing every write transaction to **verify ownership under the manifest row lock**, then apply business effects in **the same transaction**:

~~~text
BEGIN business transaction
  SELECT file_id, lease_epoch, claimed_by, state, lease_until
  FROM file_manifest WHERE file_id = :fileId FOR UPDATE

  Verify:
    claimed_by == workerId
    lease_epoch == acquiredEpoch
    state == PROCESSING
    lease_until >= DB current time

  If invalid: ROLLBACK, stop/abort worker
  If valid: write idempotent records of this chunk
COMMIT
~~~

**Why this works:** a new claim must also `UPDATE` that same manifest row; while a write transaction holds the row lock, a new claim cannot bump the epoch until the write commits. On its next transaction, the old worker sees the higher epoch and is rejected. Manage transaction isolation, timeouts, lock ordering, and keep chunks **short** to avoid over-serializing throughput.

**Never perform an unlocked `SELECT` before writing and assume ownership holds throughout the transaction**: ownership can change between the check and the business write. For outputs outside the manifest database, no shared atomic transaction exists—so enforce **fencing at the sink** or a stronger protocol.

### Example Result Update with a Business Key

~~~sql
CREATE TABLE imported_sale (
    batch_key      VARCHAR(100) NOT NULL,
    file_id        VARCHAR(160) NOT NULL,
    transaction_id VARCHAR(120) NOT NULL,
    net_amount     NUMERIC(18, 2) NOT NULL,
    source_version VARCHAR(160) NOT NULL,
    PRIMARY KEY (batch_key, transaction_id)
);

INSERT INTO imported_sale (
    batch_key, file_id, transaction_id, net_amount, source_version)
VALUES (
    :batchKey, :fileId, :transactionId, :netAmount, :sourceVersion)
ON CONFLICT (batch_key, transaction_id) DO NOTHING;
~~~

`DO NOTHING` prevents two **rows** with the same key, yet you must **verify value and file owner/source version on conflict** so you do not silently hide cases where the same `transactionId` appears with a different amount or in the wrong file. For balance increments/decrements, you need a ledger operation ID updated in the same transaction; file locking alone is not enough.

## 17. A Simpler Model: Pre-Splitting Files for PartitionStep

If a single **manager** builds an immutable file list and partitions them **without overlap**, each worker `StepExecution` can receive **one or more distinct files** via `ExecutionContext`. When only **one manager** owns the job, not every file needs its own OS lock.

~~~mermaid
flowchart TD
    M["Spring Batch Manager Step"]
    P["Partitioner builds immutable file set"]
    M --> P
    P --> W0["worker:partition0 → file-A.csv"]
    P --> W1["worker:partition1 → file-B.csv"]
    P --> W2["worker:partition2 → file-C.csv"]
    W0 --> DB[("Business DB")]
    W1 --> DB
    W2 --> DB
~~~

**Conditions:** the manager never assigns the same file to multiple partitions, two independent managers cannot run concurrently over the same list, the `JobRepository`/restart contract is clear, and the sink is idempotent. If two separate `JobExecution` runs (from duplicate scheduler triggers, concurrent deploys, or rolling updates) scan the same inbox, partitioning alone **does not** stop them from processing the same file; you need a **global manifest claim** or job-level coordination.

### Comparison Table of Where to Lock

| Model | Primary coordination mechanism | When is `FileLock` useful? |
| --- | --- | --- |
| Single JVM, sequential reader | Spring Batch checkpoints + `JobRepository` | Rarely needed, unless producer/consumer share a file |
| Local partitioning, static manifest | Non-overlapping partition map | Defensive guard if external processes exist outside the manager |
| Multi-process on one host, tested lock semantics | Sidecar `FileLock` | Simple way to prevent concurrent processing of one file |
| Remote partitioning across pods | DB claim/lease/fencing + `JobRepository` | Only supplemental if shared FS supports and needs it |
| NFS/SMB with strict failover | Durable DB/coordination service + sink fencing | Never use OS locks as the sole barrier |
| Versioned files on object storage | Immutable object manifest + DB ownership | `FileChannel` does not apply directly |

## 18. A `Partitioner` Must Not Distribute Files from a Mutable Scan

When creating Spring Batch partitions, a clean approach is taking a **closed manifest snapshot**, sorting by file ID, and assigning a set of files per worker:

~~~text
batchKey = settlement-2026-11-26
snapshotVersion = manifest-v3

partition0 -> file-0001, file-0002
partition1 -> file-0003, file-0004
partition2 -> file-0005, file-0006
~~~

Never construct `partition0` from "the first two files returned by `Files.list()` right now" without snapshotting, sorting, and persisting, because on restart the directory may contain new files, missing files, or a different listing order. `ExecutionContext` must reference the **file identity + source version**, not just the name `partition0`.

### Illustrative Java Partitioner for One File per Partition

~~~java
record ImmutableFileRef(
        String fileId, String uri, String version) {}

final class SnapshotFilePartitioner implements Partitioner {
    private final List<ImmutableFileRef> manifestSnapshot;

    SnapshotFilePartitioner(List<ImmutableFileRef> snapshot) {
        this.manifestSnapshot = List.copyOf(snapshot);
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        Map<String, ExecutionContext> result = new LinkedHashMap<>();
        List<ImmutableFileRef> ordered = manifestSnapshot.stream()
                .sorted(Comparator.comparing(ImmutableFileRef::fileId))
                .toList();

        for (ImmutableFileRef file : ordered) {
            ExecutionContext ctx = new ExecutionContext();
            ctx.putString("fileId", file.fileId());
            ctx.putString("sourceUri", file.uri());
            ctx.putString("sourceVersion", file.version());
            result.put("file-" + file.fileId(), ctx);
        }
        return result;
    }
}
~~~

**Note:** this is a **one `StepExecution` per file** pattern, not chunked `gridSize` partitions. With 8,000 files, creating 8,000 `StepExecution` rows adds `JobRepository` overhead; you can bundle multiple files per partition or use a manifest claim loop where workers pull files. `gridSize` in the API **does not force** the partition count to equal that value, yet your implementation should stay within your metadata budget and actual concurrency.

**Never stuff an oversized custom file list into a single `ExecutionContext`**. For very large lists, persist the manifest externally and pass an ID or stable key range through the context.

## 19. `@StepScope` and Readers Bound to Assigned Files

In a worker step, the reader must receive **that partition's file**, never sharing a mutable reader across workers:

~~~java
@Bean
@StepScope
FlatFileItemReader<SaleInput> saleFileReader(
        @Value("#{stepExecutionContext['sourceUri']}") String sourceUri,
        @Value("#{stepExecutionContext['fileId']}") String fileId,
        @Value("#{stepExecutionContext['sourceVersion']}") String version) {

    Path file = Path.of(URI.create(sourceUri));
    // Add logic to verify fileId/version/checksum against the manifest.

    return new FlatFileItemReaderBuilder<SaleInput>()
            .name("saleFileReader-" + fileId)
            .resource(new FileSystemResource(file))
            .linesToSkip(1)
            .lineMapper(saleLineMapper()) // Bean provided by the exercise.
            .saveState(true)
            .build();
}
~~~

This snippet is a **Spring Batch 5.x / Java 17+ skeleton** requiring `SaleInput`, `saleLineMapper()`, imports, validation logic, and appropriate bean wiring. `@StepScope` creates one instance per `StepExecution`; reader state checkpoints into `ExecutionContext` per the `JobRepository` contract.

**Key points:**

- A single `FlatFileItemReader` is generally unsafe for concurrent threads sharing state.
- Do not treat `@StepScope` as a distributed lock; it only controls Spring bean scoping.
- If the file is unchanged and the `JobExecution` restarts, checkpoints help resume; **if the file was edited or reader mapping changed**, checkpoints are not guaranteed valid.
- When each file has a distinct ID, `ItemStream` names and state keys must be managed without collisions inside the worker `StepExecution` structure.
- If a worker fails before commit, the reader may re-read some items; the business writer must still be idempotent.

## 20. Locks and JobRepository Must Align on Restart

Spring Batch manages `JobInstance`, `JobExecution`, `StepExecution`, and `ExecutionContext`. File locks/manifests manage **resource ownership**. The two layers can diverge in time:

~~~text
T0 worker A claims file-042.
T1 worker A commits chunks 1..5.
T2 worker A crashes before updating COMPLETED.
T3 OS lock is released, DB lease expires.
T4 worker B claims file-042.
T5 JobRepository indicates checkpoint reached chunk 5,
   or metadata was partially persisted depending on failure boundary.
~~~

**Never act on a single signal alone:**

- **Outputs may already be committed** while the manifest still says `PROCESSING`.
- `JobRepository` may record a checkpoint while the business DB was not in the same transaction (misconfigured datasource).
- The old process may not actually be dead after a timeout—just disconnected from the manager.
- The same file may be claimed by another `JobInstance` due to an unguarded scheduler/launcher.

Recovery design must **verify owner, committed data, checkpoints, snapshots, and business idempotency** before replaying a file.

### Do Not Hold a File Lock Across an Entire JobExecution Unnecessarily

If a multi-hour job processes many independent files, locking the entire inbox end-to-end starves other workers. Choose **per-file or per-file-group lock granularity** when the contract allows, holding locks only while reading/writing the corresponding unit. Conversely, a single file spans multiple chunks and must remain locked **across commits** if only one owner may actively process it; releasing the lock after each chunk lets another worker cut in.

## 21. Idempotent Writer: File Locks Cannot Prevent Duplicate Business Effects

Consider two runs over the same file after Worker A crashes and Worker B restarts. If the transaction runs a plain `INSERT` without a unique constraint, two passes create duplicate rows. If it runs `balance = balance + amount`, the same record adds twice. You need **business-level operation keys** independent of `fileId`/broker message IDs.

PostgreSQL example:

~~~sql
CREATE TABLE normalized_transaction (
    batch_key       VARCHAR(100) NOT NULL,
    transaction_id  VARCHAR(120) NOT NULL,
    source_file_id  VARCHAR(160) NOT NULL,
    source_version  VARCHAR(160) NOT NULL,
    net_amount      NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (batch_key, transaction_id)
);

INSERT INTO normalized_transaction (
    batch_key, transaction_id, source_file_id,
    source_version, net_amount)
VALUES (
    :batchKey, :transactionId, :fileId,
    :sourceVersion, :netAmount)
ON CONFLICT (batch_key, transaction_id) DO NOTHING;
~~~

The primary key guarantees at most one **row** per `(batchKey,transactionId)`. Yet `DO NOTHING` is **not enough** for data quality: if the same key arrives with a different amount or from a different file/version, you must **flag a conflict** rather than silently ignoring it. Inspect existing rows against version/hash rules and design transactions safely for concurrent conflicts.

### For Balance Credit/Debit Effects

~~~sql
CREATE TABLE applied_file_operation (
    batch_key       VARCHAR(100) NOT NULL,
    operation_id    VARCHAR(180) NOT NULL,
    payload_hash    VARCHAR(128) NOT NULL,
    PRIMARY KEY (batch_key, operation_id)
);
~~~

Inside **the same transaction**:

~~~text
INSERT operationId with unique constraint
If operation is new: write business effect to sink
If already exists: verify payload_hash and do not reapply
COMMIT
~~~

An operation ID should map to a **logical business effect**, such as `batchKey/transactionId/capture`, not merely `workerId` or `lease_epoch`. Worker epochs can change across valid retries, while the business effect must still apply **once**. When emitting events or calling APIs, use downstream idempotency keys or a transactional outbox.

### Fencing Does Not Replace Idempotency

- **Fencing**: rejects stale worker epoch 7 once epoch 8 is granted ownership.
- **Idempotency**: worker epoch 8 can reprocess records already committed by epoch 7 **without producing duplicate side effects**.
- **Reconciliation**: confirms every expected business key has exactly one outcome with the expected value.

In reliable systems, you usually need all three.

## 22. When Multiple Processes Create Output Files

If the job **merges/transforms files** rather than only writing to a DB, you must establish output ownership. Two workers appending to `output/result.csv` simultaneously can interleave lines or produce truncated records, even when reading distinct input files.

**Safer pattern:** each partition/worker writes to an **isolated temporary file**, verifies completeness, and a controlled merge/publish step promotes the output:

~~~text
input:
  file-A.csv, file-B.csv, file-C.csv

worker 1 -> staging/run-845/p0/part-0001.csv.tmp
worker 2 -> staging/run-845/p1/part-0002.csv.tmp
worker 3 -> staging/run-845/p2/part-0003.csv.tmp

After each output is complete and verified:
  staging manifest verifies checksum/count of each part
  publish step creates a versioned result manifest
  downstream reads only parts listed in the PUBLISHED manifest
~~~

**Avoid having multiple workers append to the same file** unless you have a true concurrent-write protocol (covering filesystem semantics, record atomicity, ordering, and recovery). `synchronized` in one JVM does not coordinate two pods; `FileLock` only coordinates cooperative processes and does not repair partial outputs after a crash.

### Using Temp Files, Checksums, and Atomic Publishing When Appropriate

~~~java
Path temporary = outputRoot.resolve("run-845-p0.csv.part");
Path finalName = outputRoot.resolve("run-845-p0.csv");

// Write temporary completely; flush/close, verify size/hash.
writeResultToTemporaryFile(temporary);
verifyChecksumAndCount(temporary);

Files.move(temporary, finalName,
           StandardCopyOption.ATOMIC_MOVE);
~~~

This snippet illustrates the workflow; you must provide `writeResultToTemporaryFile` and `verifyChecksumAndCount`. Rename/failover behavior depends on the filesystem, and `ATOMIC_MOVE` does not handle crashes **after the move but before manifest completion**. On restart, detect whether final output for the same logical operation already exists, verify its checksum, and never overwrite a different version without a CAS/protocol check.

**Never share a generic temp name** like `output.tmp` across workers; two workers will collide immediately during writing.

## 23. No Single Transaction Spans Files, DB, and JobRepository

With file inputs and PostgreSQL outputs, the following steps are not a single ACID transaction:

~~~mermaid
sequenceDiagram
    participant W as Worker
    participant F as File System
    participant B as Business DB
    participant M as Manifest DB
    participant J as JobRepository
    W->>M: claim file / epoch 8
    M-->>W: owner granted
    W->>F: read immutable file
    W->>B: write chunk 1 / COMMIT
    W->>B: write chunk 2 / COMMIT
    W->>J: checkpoint/StepExecution state
    W->>M: mark COMPLETED
    Note over W,M: Disconnection can happen between any steps
~~~

This is a logical diagram; actual metadata transactions depend on datasource and Spring Batch configuration. If `JobRepository` uses a different database than the business sink, never assume checkpoints and output commits are atomic.

### Four Typical Crash Scenarios

| Crash point | Possible state | Recovery principle |
| --- | --- | --- |
| Before claim | File still READY | Another worker claims it |
| After claim, before output write | PROCESSING, no output yet | Safe lease/owner recovery |
| After committing several chunks | Partial output; `StepExecution` may lag behind | Checkpoint restart + idempotent writer |
| After all output, before marking COMPLETED | DB complete, manifest still PROCESSING | Reconcile and safe CAS completion/replay |

**A `FileLock` released when a process dies does not prove the file is unprocessed**. Conversely, `PROCESSING` in the manifest does not prove the worker is still alive, because it may have died before updating state. You therefore need a **recovery state machine** and reconciliation—not just lock inspection.

## 24. Choosing a Locking Mechanism by Environment

| Context | Option to consider | What to verify |
| --- | --- | --- |
| Two JVMs on same host, shared local filesystem | Sidecar `FileChannel.tryLock` + idempotent sink | OS lock, crash/release, path consistency |
| Producer and consumer on same FS | `.part` → ready atomic handoff | Producer closed/flushed; reader reads only immutable ready files |
| Multiple workers in one Spring Batch Job | Stable file manifest + partitioning/`StepScope` | No partition overlap, restart metadata |
| Multiple managers/pods pulling from inbox | DB claim + lease/epoch/fencing | Races, stale workers, shared DB availability |
| NFS/SMB with possible network partitions | Durable coordination + sink fencing | Actual server lock/failover semantics |
| S3/Object storage | Versioned object manifest + conditional claim or DB | Version identity, provider conditional semantics |
| Multiple writers producing one output | Per-worker parts + publish/merge | No concurrent append, atomic manifest publish |

**Never use one design for every scenario**. When input files are read-only and distributed without overlap by a single manager, adding complex OS locks may add zero correctness. When multiple managers scan the inbox, **partitioning inside each manager alone** will not prevent duplicates across two jobs. The ownership model must match the **actual contention boundary**.

## 25. Lock Contention and Backpressure Design

When thousands of workers repeatedly try to lock the same hot file, a "thundering herd" can occur:

~~~text
100 workers poll ready/file-042.csv every 100 ms.
Only 1 worker actually needs to process that file.
99 workers waste metadata I/O and CPU.
~~~

Instead:

1. Split work into **many immutable file IDs** rather than having all workers scan the entire directory in the exact same order.
2. When `tryLock()` returns busy, use **bounded backoff with jitter** instead of tight spin loops.
3. Use a manifest/queue as the **assignment source** so workers pick up other files when one is busy.
4. Bound active workers to match **disk throughput, network FS IOPS, DB pools, and downstream capacity**.
5. Monitor file size skew: one 100 GiB file behaves completely differently from 1,000 1 MiB files.

### File Skew

If each worker processes one file and one file is 100× larger than the others, tail latency is dominated by that huge file while most workers sit idle. Options:

- Pre-split files into **multiple immutable shards** using a record-boundary-indexed pipeline.
- Use **byte-range partitioning** only when format, parser, and seek/record boundaries allow; CSVs with quoted newlines cannot be split at arbitrary byte offsets.
- Partition by **staged logical record index** instead of slicing raw files.
- Consider local/remote partitioning so workers read stable regions, or remote chunking if the manager reads fast and processing/writing is the bottleneck.

**Do not use locks to compensate for poor partitioning**. Locking an entire 100 GiB file ensures a single owner, but cannot leverage multiple workers on that file.

## 26. Security: File Locking Is Also an Attack Surface

Filenames and directory entries from untrusted sources can contain `..`, symlinks, hardlinks, or collisions after normalization. If a worker has broad write permissions and constructs `.lck` paths via unchecked string concatenation, it could lock/touch files outside the inbox or violate policy.

**Minimum safeguards:**

- Accept `fileId`/paths only from a **validated manifest**, never directly from unsanitized client-supplied filenames.
- Restrict the input root; normalize and verify paths reside under **the true canonical root**. For directories vulnerable to symlink swaps between check and open, guard against TOCTOU with filesystem permissions, no-follow semantics, or descriptor-based open APIs.
- Separate **ready**, **processing**, **locks**, and **output staging** directories with least-privilege permissions; workers must not arbitrarily alter source manifests.
- Never embed tenant secrets, tokens, signed URLs, or PII directly in lock filenames or logs.
- Namespace lock paths safely by **tenant + file identity** when two tenants share filenames, avoiding naming collisions or hash collisions.
- Never let one worker delete another process's `.lck` file; with sidecar OS locks, files should normally **persist**.
- Restrict who can transition `FAILED → READY`, alter checksums/snapshots, or finalize manifests.
- For DB claims, use parameterized SQL, transactions, DB roles, and audit logs of owner transitions.

**Never treat "holding a file lock" as proof that a user is authorized to read that tenant's data**. Authorization and locking are separate layers.

## 27. Monitoring: Do Not Measure Only Inbox File Counts

| Metric/signal | Question it helps answer | When abnormal |
| --- | --- | --- |
| `ready_file_count` | How many files remain unclaimed? | Backlog grows continuously |
| `ready_oldest_age` | How long has the oldest file been waiting? | Exceeds ingestion SLA |
| `file_claim_success_total` | Are workers claiming files successfully? | Abnormally low despite READY files |
| `file_claim_conflict_total` | Are multiple workers fighting over files? | Races, overly aggressive polling |
| `lease_renew_failure_total` | Are workers losing ownership mid-run? | Network/DB issue, stale owner |
| `stale_worker_write_rejected_total` | Is the sink rejecting old epochs? | Split-brain occurring |
| `file_processing_duration` | Which files are slow? | Tail latency / file size skew |
| `file_bytes_processed_total` | What is actual read throughput? | I/O bottleneck |
| `worker_db_commit_latency` | Is the sink saturated? | Pool waits, lock contention |
| `file_completed_count` | How many logical files are verified? | Mismatch with output |
| `duplicate_business_key_total` | Are replays/overlaps happening? | Duplicates with differing values must alert |
| `manifest_snapshot_mismatch` | Was a source file modified? | Any mismatch |
| `restart_recovery_lag` | How long does batch convergence take after failure? | Exceeds recovery SLA |

**Never use per-file `fileId`/source path as a time-series metric tag** when handling millions of files: cardinality will explode. Emit file identities in logs/traces and the manifest; aggregate metrics by batch, worker, error type, file size bucket, and source class.

### Distinguishing Real States

~~~text
FILE LOCK HELD     = a process holds the OS lock (if FS guarantees it)
FILE CLAIMED       = DB manifest grants ownership by epoch
FILE PROCESSED     = worker finished reading data (may still roll back)
FILE DB COMMITTED  = business data committed
FILE COMPLETED     = manifest confirms outcome per policy
FILE PUBLISHED     = downstream is allowed to read the result version
~~~

These states **are not synonymous**. A process holding a lock may not have written any items yet; a `DB COMMITTED` file may not yet be `COMPLETED` if the manager missed the reply; a `COMPLETED` file may not yet be readable downstream if a batch-wide publication barrier is active.

## 28. Testing `FileLock` Requires Two Real Processes

A unit test with two threads in the same JVM may trigger `OverlappingFileLockException`, yet **does not prove** locking works across two JVMs. To test file locks, launch **two separate OS processes** targeting the exact same sidecar path.

### A Minimal Probe Program

~~~java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class FileLockProbe {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Require sidecar lock path");
        }

        try (FileChannel channel = FileChannel.open(
                Path.of(args[0]),
                StandardOpenOption.CREATE,
                StandardOpenOption.WRITE)) {

            FileLock lock = channel.tryLock();
            if (lock == null) {
                System.out.println("BUSY");
                System.exit(10);
            }

            try (FileLock ignored = lock) {
                System.out.println("ACQUIRED");
                System.out.flush();
                // Hold the lock until the test runner sends a newline
                // or kills the process to simulate a crash.
                new BufferedReader(new InputStreamReader(System.in))
                        .readLine();
            }
        }
    }
}
~~~

With **two separate processes** and the same sidecar path:

~~~text
Process A starts, prints ACQUIRED, keeps stdin open.
Process B starts, expects BUSY, exit code 10.
Test runner kills Process A.
Process C starts, expects ACQUIRED.

After A dies, the .lck file may still remain,
but the OS lock has been released.
~~~

**Test runner details:** when using `ProcessBuilder`, keep A's stdin stream open so `readLine()` stays blocked; closing stdin makes A exit early and yields false positives. Synchronize on the `ACQUIRED` line rather than guessing delays with `Thread.sleep`; genuinely kill/terminate the process when testing crashes. Run B on the **same machine** first, then across **two different hosts/pods** if production uses shared NFS/SMB/CSI mounts.

**Note:** `System.exit(10)` in the probe terminates the test process and must never appear inside a Spring Batch application's lock library. In production, return a status or throw an exception per policy.

## 29. Testing Spring Batch with Two JobExecutions or Two Managers

A test running **a single `JobInstance` on one JVM** is insufficient when production runs two managers scanning the inbox concurrently. Use a production-like DB/`JobRepository` and shared storage:

1. Create a manifest with immutable file IDs/versions and business records carrying unique source keys.
2. Start **two manager JVMs** or two concurrent `JobExecution` runs as configured, letting both observe a `READY` file.
3. For DB claims, verify **only one claim `UPDATE` returns a row** at a time.
4. For sidecar `FileLock`, verify **only one process prints `ACQUIRED`** and the losing worker writes no data.
5. Verify the claim loser **does not mark the file `COMPLETED`** and moves to another file or retries per policy.
6. Inject a failure after several DB chunks commit but before manifest `COMPLETED`.
7. Restart with the matching `JobInstance` and input snapshot; verify the writer does not duplicate effects.
8. Reconcile input keys, output keys, values, `StepExecution` status, and manifest state after recovery.

### Never Treat Lock-Busy as "Done"

If a worker receives a file in `ExecutionContext` and `tryLock()` returns busy, never silently **return `COMPLETED`** for the `StepExecution` as if it had processed the file. Fail, park in a waiting state, requeue, or dispatch another task per your **scheduling contract**, and mark completed only with verified output evidence. Retry/busy outcomes must stay distinct from **bad files** or business data exceptions.

### Spring Batch Partition Names and Restart

In local/remote partitioning, partition identities must remain stable across restarts—for example, `file-0042` pinned to the exact source version. **A `COMPLETED` `StepExecution` may be skipped by the framework on restart** depending on the job/step contract. Never arbitrarily alter the file list or partition mapping within the same `JobInstance`, and never launch new `JobParameters` to "re-run" already-output files without clear idempotency/recovery rules.

## 30. Testing Crashes, Lease Expiry, and Stale Workers

| Scenario | Failure injection | What must be proven |
| --- | --- | --- |
| A. Two processes lock simultaneously | Have A hold lock, B calls `tryLock` on same sidecar | Only one `ACQUIRED`; B does not process |
| B. Process dies while holding OS lock | `kill -9` / `TerminateProcess` A | B acquires lock after OS cleanup without deleting `.lck` |
| C. Producer leaves partial input | Keep `.part` open in producer | Worker never reads files not in ready manifest |
| D. Move file to processing then crash | Kill after rename, before DB write | Orphan processing recovery recovers without losing file |
| E. Crash after several committed chunks | Kill worker before file completion | Restart/replay does not duplicate business effects |
| F. Lease expires while worker A pauses | Stop A's heartbeat; B claims new epoch | A cannot write once it resumes |
| G. Two writers with different epochs | Attempt writes from A(epoch 7) and B(epoch 8) | Sink rejects old epoch per fencing contract |
| H. Manifest DB network loss | Worker cannot renew lease | Worker does not commit indefinitely without clear ownership |
| I. Input file content mutated | Modify source after claim | Checksum/version mismatch triggers failure/reconciliation |
| J. Two managers + shared reply queue | Run concurrent remote partitioning | No misattributed completions or duplicate file dispatch |
| K. Lost reply after business commit | Drop broker reply and replay | Business output remains idempotent |
| L. Partial temp output file | Kill mid-write/rename | Downstream never sees partial results |

**Hardest part:** testing stale workers requires not just pausing **worker A**, but proving A **is rejected by the sink** after B acquires a new epoch. Logging a `stale` flag does not prevent A from applying business effects.

### Using Latches for Same-JVM Race Tests

In tests of business writer/claim code, use `CountDownLatch` to force a deterministic race:

~~~java
final class OwnerRaceProbe {
    final CountDownLatch ownerACheckedLease =
            new CountDownLatch(1);
    final CountDownLatch allowOwnerAWrite =
            new CountDownLatch(1);

    void pauseAfterLeaseCheck() throws InterruptedException {
        ownerACheckedLease.countDown();
        if (!allowOwnerAWrite.await(15, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Test timeout");
        }
    }
}
~~~

A **negative** test intentionally checks the lease via an unlocked `SELECT` before writing, pauses A in between, lets B claim a new epoch, and unblocks A—buggy code lets A commit. A **positive** test using atomic fencing (such as locking the manifest row inside the DB write transaction) must reject A. **Never use `Thread.sleep` to prove a race happened**; always bound latches with timeouts and release them in `finally` to avoid CI hangs.

### Do Not Confuse a Crash Test with "Delete Volume"

Restarting a broker/process/container **against the same storage** is completely different from wiping the volume and starting clean. If you delete input/lock/manifest data, the test no longer reflects real crash/restart semantics.

## 31. Testing I/O, Checksums, and Real Filesystems

In file scaling, a major factor is the **storage layer**, not just Spring Batch code. Your verification matrix should cover:

| Platform | Test | Results to record |
| --- | --- | --- |
| Local Linux | Two processes `tryLock` same path, kill owner | Busy/lock release, inode and permissions |
| Windows | Two Java processes same sidecar, close channel | Lock conflicts, permission/access behavior |
| NFS | Two hosts/pods, network disconnect, reconnect/failover | Actual lock lease/recovery semantics |
| SMB | Two hosts/containers, server reconnect | Share mode/oplock behavior, visibility |
| Kubernetes CSI | Two pods mount same volume | Lock/path consistency, pod rescheduling |
| Object storage | Concurrent conditional claim/ETag, versioned reads | CAS semantics, version mismatches, and retries |

**Never extrapolate a test from a local temp directory to production NFS and assume equivalence.** For decisions affecting money or customer data, test on the **exact FS type, mount options, and topology** used in production.

### Pre- and Post-Processing Integrity Checks

When a manifest checksum exists, verify **the exact input version** after producer handoff and when the worker finishes reading. Never emit `COMPLETED` if checksums or record counts mismatch. However, re-hashing massive files creates I/O overhead: you can rely on producer-supplied checksums under a trusted protocol plus sampled or full verification per SLA, yet **never skip source-version consistency**.

## 32. Runbook: File Stuck in PROCESSING or Multiple Workers Duplicating Work

When dashboards show a file stuck in `PROCESSING` too long or duplicate outputs:

1. **Scope it:** collect `batchKey`, `fileId`, `sourceVersion`, `partitionKey`, worker owner, claim epoch, and claim timestamp.
2. **Verify input:** did the producer hand off an immutable file, and do checksum/size/manifest match?
3. **Locate active workers:** which containers/JVMs are still running, what state are the corresponding `JobExecution`/`StepExecution` records in, and is an old worker alive despite missing heartbeats?
4. **Inspect locks:** if using sidecar OS locks, `.lck` **existing does not mean it is locked**; verify via the actual protocol/process. Never delete the sidecar to "unlock."
5. **Inspect manifest/lease:** check `claimed_by`, `lease_epoch`, `lease_until`, and last heartbeat; is there a newer epoch, and are stale worker writes rejected?
6. **Inspect business sink:** how many records/keys are committed, are there conflicts with differing payloads/rule versions, and are checkpoints compatible?
7. **Inspect broker/manager:** in remote partitioning, are requests/replies missing, duplicated, or delayed? A timeout does not prove the worker is dead.
8. **Stop dual writes:** stop/quiesce the old owner or rely on verified sink fencing, and pause new claims while outcomes are unclear.
9. **Choose recovery:** retry/restart the same `JobInstance`/snapshot if valid, or run a policy-approved correction batch; never silently mutate file versions.
10. **Reconcile:** verify source keys, output values, manifest state, `StepExecution`, and side effects. Mark `COMPLETED` only after verification passes.
11. **Close the incident:** document root cause, storage semantics, lock contention, lost ownership, recovery duration, and missing tests to add.

**Never bulk-delete `.lck` files, reset all `PROCESSING` files to `READY`, `DELETE` business outputs, or manually force `JobRepository` rows to `COMPLETED`** before determining committed side effects. Those shortcuts amplify duplicates or hide data loss.

## 33. Common Design Mistakes

| Symptom | Root cause | Fix |
| --- | --- | --- |
| Two JVMs process the same file | Using only `synchronized` or `exists` check | Use OS locks or shared DB claims across processes |
| Process dies, file stays stuck forever | Using `CREATE_NEW` and leaving `.lock` behind | OS lock on persistent sidecar or recoverable lease/claim |
| Two processes hold the "lock" simultaneously | Deleting sidecar while another process holds old inode | Never unlink sidecars; use canonical path and proper OS locks |
| Reader sees partial file during inbox scan | Producer writes directly to ready path | Immutable publish handoff `.part` → ready |
| Restart reads different contents | File modified/appended after checkpoint | Immutable snapshots/versions/checksums and stable manifest |
| Job `COMPLETED` but DB has duplicates | `FileLock` does not stop replay after crash | Business-key idempotency and reconciliation |
| Stale worker writes after lease expiry | No fencing at the sink | Epoch-based fencing or ownership check atomic with writes |
| NFS behaves differently from local tests | Assumed generic POSIX lock semantics | Test exact FS/protocol/mount/failover |
| Multiple workers append to one output | Shared output path; only input was locked | Per-worker parts + merge/publish manifest |
| Lock-busy treated as file processed | Worker skips file and returns `COMPLETED` | Requeue/retry; mark done only on verified outcome |
| `JobRepository` out of sync with DB | Two resources not in same transaction | Idempotency, checkpoints, and reconciliation |
| Extreme claim contention | Every worker scans in same order every 100ms | DB assignment/partition map, bounded backoff |
| One huge file slows the whole job | Skewed file not split | Pre-shard logical records or partition by index |
| Same-named files from two tenants collide | Lock/manifest key lacks namespace | Stable tenant-scoped identity |
| Object storage "rename" loses data | Treated copy+delete as POSIX atomic move | Versioned manifest + conditional publish |

## 34. Capstone Hands-On Exercise

**Exercise:** ingest 1 million transactions from 100 immutable CSV files, each carrying `fileId` and `sourceVersion`. Run four worker JVMs on the same host to test `FileLock`, then two managers across two nodes/pods to test **DB claims + lease/epoch**. Target PostgreSQL with a unique business key; downstream consumes only reconciled batches.

Exercise runs:

1. **Baseline:** run one worker, measure import time, and verify output accuracy per business key.
2. **Two JVMs racing for a lock:** point both at one sidecar; one prints `ACQUIRED`, the other `BUSY`.
3. **Crash while holding lock:** kill the owner; another worker takes over once the OS releases the lock, without deleting `.lck`.
4. **Handoff:** keep an unclosed `.part` file in the producer; workers must ignore it. After publishing to ready, workers claim the immutable file.
5. **Contending DB claims:** two workers `UPDATE` the same `file_id`; one wins, the loser produces zero output.
6. **Lease timeout:** pause the epoch-7 owner, let a new owner claim epoch 8; verify epoch 7 is rejected at the sink when it resumes.
7. **Mid-chunk crash:** kill a worker after partial commits; verify restart/checkpoint and idempotency create no duplicates.
8. **Output publication:** workers write isolated parts; final files/results are published only after checksums and record coverage pass.
9. **NFS/CSI negative test:** run two pods over shared FS; document actual lock semantics or switch to DB ownership if unreliable.
10. **Load test:** compare 1/2/4/8 workers across chunk sizes, IOPS, lock contention, DB pools, file skew, and recovery duration.

### Pre-Production Checklist

- [ ] Identified whether actual contention is **across threads, JVMs, pods, or managers**.
- [ ] Input files are handed off **immutably** by producers with manifest ID/version/checksum.
- [ ] Never using `Files.exists` plus processing as an atomic lock.
- [ ] If using Java `FileLock`, all processes compute the exact same sidecar path, use `tryLock`, and follow proper release lifecycle.
- [ ] Never deleting `.lck` to release; file existence does not mean an OS lock is held.
- [ ] Explicit policy for lock-busy; never falsely mark `StepExecution`/file completed.
- [ ] NFS/SMB/CSI or object storage tested on **the exact production topology** for locks, renames, and failover.
- [ ] With multiple managers/nodes, manifest claim/lease and **sink-enforced fencing** are used where needed.
- [ ] Never treating an expired lease as proof the old worker is dead; protocol blocks stale writes.
- [ ] `@StepScope` workers bind exact file identity; `ExecutionContext`/partition map stays stable across restarts.
- [ ] Writer is idempotent by business key and detects duplicates with **conflicting payloads**.
- [ ] Output files write to isolated temp parts with verification and a publication barrier.
- [ ] Reconciliation covers inputs/outputs/manifest/`JobRepository`, not just queue/file counts.
- [ ] Tested with **two real processes**, crashes, lease expiry, stale workers, concurrent claims, and source mutation.
- [ ] Metrics cover lock contention, claim conflicts, lease failures, output duplicates, and recovery latency.
- [ ] Runbook preserves evidence before replaying, deleting files, or editing metadata.

**Key takeaway:** when multiple processes handle files, **locking is only one coordination layer**. `FileChannel.tryLock()` helps on filesystems that support it when every process cooperates; **atomic rename** provides simple handoff/claiming within a guaranteed scope; **manifest claims + leases/fencing** fit multi-node setups, network partitions, and strict failover. For Spring Batch to recover cleanly after crashes or restarts, always combine **immutable input snapshots, `JobRepository`/`ExecutionContext`, idempotent writers, reconciliation, and controlled publishing**—never assume holding a file lock gives you exactly-once processing.
