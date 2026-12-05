# Atomic Move After Processing

A Spring Batch pipeline processing thousands of files can execute every calculation accurately and still fail when **delivering results downstream** or **moving source files into an archive**. For example, a worker imports 100,000 transactions successfully and dies right before moving the CSV file; on the next run, the scheduler sees the file still sitting in the inbox and may re-import everything. The reverse is equally dangerous: a worker moves the file to the archive before the DB commits, then the transaction rolls back; the system no longer sees the file in the inbox even though the data was never saved.

**Atomic move after processing** is a technique for changing a file's name or location in a single step so observers never see a "half-moved file" state, **when the filesystem truly supports atomicity for that operation**. Yet an atomic rename **is not equivalent** to an ACID transaction spanning Spring Batch, the database, a broker, and other files.

This lesson belongs to the **File scaling** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module focuses on scaling Spring Batch for large data workloads via multi-threaded steps, parallel steps, partitioning, and appropriate distributed processing models; measuring bottlenecks, ensuring thread safety, handling retry/restart, operating jobs, and choosing architectures suited to actual resources. The content here focuses on **Java NIO `Files.move(..., ATOMIC_MOVE)`, publication patterns, post-processing source archiving, commit boundaries, multi-process races, recovery, and testing on real filesystems**.

> **Core principle:** an atomic move transitions a file from an old name/path to a new name/path **atomically at the filesystem level**. It **does not roll back** rows already written to a database and does not inherently stop another worker from processing the same logical file. Therefore, it must be paired with **immutable inputs, ownership/claims, idempotent business writers, recovery states, and reconciliation**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Understand which **visibility** problem atomic rename/move solves and which **durability** or global-commit problems it does not solve.
2. Distinguish two separate flows: **producer publishing output files** and **consumer archiving source files after processing**.
3. Use `Files.move(source, target, StandardCopyOption.ATOMIC_MOVE)` under valid preconditions, handling `AtomicMoveNotSupportedException` without swapping semantics.
4. Explain why moving files **across two filesystems or to object storage** typically lacks the same atomic move semantics.
5. Design temp files, checksums, close/flush, atomic renames, and manifests so downstream never reads partial records.
6. Identify failure windows between **DB commit, `JobRepository` checkpoint, file move, manifest `COMPLETED`, and broker reply**.
7. Build an archive tasklet that is **idempotent across crashes/restarts**, including when the source is gone and the target exists.
8. Coordinate multiple JVMs/processes using stable file identities and claims/leases/fencing rather than using `Files.exists` as a lock.
9. Test failure injection, atomic visibility, process crashes, duplicate processing, and recovery on the exact production filesystem.
10. Measure throughput, archive backlog, move latency, and duplicate/unknown outcomes to select an approach matching real file volumes.

**Running scenario:** every night, Spring Batch ingests 10,000 CSV files handed off by producers into `/data/ready/`, each carrying a `fileId` and checksum. Multiple workers process distinct files and move them into `/data/archive/`. In parallel, another step aggregates CSV reports into `/data/staging/` and publishes them to `/data/published/`. The system must survive worker kills before/after the move, retries on the same file, rolling deployments with two managers, and differences across local disk, NFS/SMB, and object storage.

## 2. What Does "Atomic" Mean Here Exactly?

Intuitively, an atomic move on a filesystem with appropriate semantics makes observers see:

~~~text
Before successful move: /staging/result.part exists
                       /published/result.csv does not exist

After successful move:  /staging/result.part is no longer under the old name
                       /published/result.csv appears
~~~

Within the guarantees provided by the filesystem, observers never witness a **35% partial copy** from `staging` to `published` when the operation is actually an **atomic rename**.

~~~mermaid
flowchart LR
    W["Writer creates .part file"] --> V["Close + validate checksum/count"]
    V --> M["Atomic move"]
    M --> P[("Published filename appears")]
    P --> D["Downstream opens complete file"]
~~~

**Distinguishing five different properties:**

| Property | Question | Does atomic move guarantee it? |
| --- | --- | --- |
| **Atomic visibility** | Can downstream see a partially copied file? | Yes, **if the filesystem supports atomic moves for that specific case** |
| **Crash durability** | After OS/broker/storage power loss, do the rename and bytes survive? | **Not by default**; depends on flush/fsync, journaling, hardware, and filesystem |
| **Cross-resource atomicity** | Do the rename and business DB `COMMIT` succeed or roll back together? | **No**; they are two separate resources/transactions |
| **Exclusive ownership** | Does it guarantee only one worker is authorized to perform the move? | **No**; requires claims/locks/target identity |
| **Exactly-once effect** | Does retrying the same file's import avoid duplicate records? | **No**; requires business idempotency |

Never interpret "the file was renamed" as "all related side effects and metadata have committed."

## 3. Two Applications to Distinguish: Publish vs. Archive

**A. Publishing results:** a worker creates `report.csv.part`, validates data, then atomically moves it to `report.csv`. The goal is **preventing downstream from seeing an in-progress file**.

**B. Archiving sources:** a job has finished processing input `ready/input-42.csv` and moves it to `archive/input-42.csv`. The goal is **removing the file from the ready pool** and preserving the original for audit/replay.

| Move direction | Precondition before move | Meaning after move | Main risks |
| --- | --- | --- | --- |
| `staging/output.part → published/output.csv` | Output complete, file closed, version/checksum verified | Output is visible to downstream | Publishing before validation; overwriting another result; crash after rename before manifest |
| `ready/input.csv → archive/input.csv` | Business processing committed and per-file reconciliation passed | Input is no longer under ready name | Crash after DB commit before archive; DB rollback after archive; duplicate processing |
| `incoming/file.part → ready/file.csv` | Producer finished and verified input | Workers are allowed to read the immutable file | Producer reopening/editing file after publish |
| `ready/file.csv → processing/file.csv` | Worker claimed ownership | Temporary dispatch marker | Crash in processing; stale worker; does not prove completion |

In particular, `ready → processing` is a **pre-processing claim/handoff**, distinct from **atomic move after processing**. The two should not be conflated in operational runbooks because their state recovery and business-commit risks differ.

## 4. Java NIO: `Files.move` and `ATOMIC_MOVE`

In Java 17+, the basic form is:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

Path source = Path.of("/data/staging/report-42.csv.part");
Path target = Path.of("/data/published/report-42.csv");

Files.move(source, target, StandardCopyOption.ATOMIC_MOVE);
~~~

`StandardCopyOption.ATOMIC_MOVE` requests that the file provider perform an **atomic filesystem move**. If it cannot satisfy those semantics, `Files.move` throws `AtomicMoveNotSupportedException`; other I/O, permission, target, or file-locking errors throw `IOException` or related exceptions.

**Three important rules under the Java NIO contract:**

1. When `ATOMIC_MOVE` is specified, **other copy options are ignored** for the atomic move operation; do not assume combining `REPLACE_EXISTING` with `ATOMIC_MOVE` gives the overwrite or compare-and-swap semantics you want.
2. **When the target already exists, behavior is implementation/provider-dependent**: it may replace the target or fail. Never build no-overwrite/claim logic solely on target existence.
3. Even with a **non-atomic** move, if an error is thrown mid-operation, source/target state may be indeterminate. Re-inspect the filesystem and reconcile rather than assuming the source is intact.

### Catching the Error Meaningfully

~~~java
try {
    Files.move(source, target, StandardCopyOption.ATOMIC_MOVE);
} catch (AtomicMoveNotSupportedException unsupported) {
    // Atomicity is part of the contract:
    // FAIL and switch to a dedicated copy/verify/publish workflow,
    // do not silently degrade.
    throw new IllegalStateException(
            "Atomic move is required for this filesystem", unsupported);
}
~~~

A common yet **dangerous** fallback is catching `AtomicMoveNotSupportedException` and automatically running `Files.copy(source, finalTarget)`. During the copy, downstream can open `finalTarget` and read an **incomplete file**. If cross-filesystem transfer is unavoidable, **copy to a temporary file on the destination filesystem**, verify it, and then **atomically rename within the destination filesystem** or publish via a controlled manifest/DB.

## 5. Why Both Paths Must Share a Filesystem and Understanding `FileStore`

On many POSIX filesystems, an atomic rename simply updates directory entries within **one filesystem**. If `source` and `target` sit on two different mounts/filesystems, that change usually cannot be performed as an atomic rename; Java throws `AtomicMoveNotSupportedException`.

~~~text
Typically feasible (if provider supports it):
  /mnt/data/staging/report.part
  /mnt/data/published/report.csv

Cannot default to atomic:
  /mnt/fast-ssd/staging/report.part
  /mnt/archive-hdd/published/report.csv
~~~

You can perform a **preflight** check, though it never replaces testing an actual move:

~~~java
FileStore srcStore = Files.getFileStore(source);
FileStore dstStore = Files.getFileStore(target.getParent());

if (!srcStore.equals(dstStore)) {
    // Suggests different filesystems.
    // Depending on the provider, this check alone is not definitive.
}
~~~

`target.getParent()` must **already exist** with proper permissions. `FileStore.equals` is a provider-level hint, not full proof that atomic move will succeed. Beyond sharing a mount, also check filesystem type, rename semantics, network server behavior, ACLs, and provider restrictions.

## 6. Publication Pattern: Write Temp, Verify, Then Move

A safe pipeline when **producing output files**:

~~~text
1. Generate a stable logical output name/version.
2. Each worker writes to a unique temp path on the target filesystem.
3. Close writer/stream; flush data per durability policy.
4. Validate file: format, checksum, record count, business totals.
5. Ensure no old writer still holds authority to modify the temp file.
6. Atomic move from temp to the public/final name.
7. Reconcile the move result and update the publication manifest.
8. Downstream reads only validly published files/versions.
~~~

~~~mermaid
stateDiagram-v2
    [*] --> WRITING
    WRITING --> SEALED: close and finalize
    SEALED --> VALIDATED: checksum and business validation
    VALIDATED --> PUBLISHED: atomic move + policy
    VALIDATED --> FAILED: verification error
    PUBLISHED --> [*]
~~~

This is an application state machine, **not a built-in Spring Batch enum**. In systems with two commit steps (file move followed by DB manifest update), you need intermediate states and recovery when one step succeeded and the other did not, rather than treating the whole sequence as one transaction.

## 7. Writing Temp Outputs with Per-Attempt Unique Names

Suppose two workers both try to build `report.csv.part`. Even if only one eventually publishes, they can overwrite or corrupt each other's temp file. Assign a **unique temp name per attempt/owner**, alongside a **fixed logical final identity**.

~~~text
Logical final:
  /data/published/run-845/part-0007.csv

Worker A attempt 1:
  /data/staging/run-845/part-0007.worker-A.attempt-1.tmp

Worker B attempt 2:
  /data/staging/run-845/part-0007.worker-B.attempt-2.tmp
~~~

**Separate two kinds of keys:**

- Distinct `attempt temp path` values so workers never collide while writing.
- Identical `logical output key` across retries so the system knows two attempts are competing for **the same business output**.

Unique temp paths alone **do not prevent two processes from overwriting the logical final path**. Before publishing, enforce ownership/claims or a winner-selection protocol with content idempotency checks.

## 8. Flush, Close, Fsync, and Atomic Rename Are Not the Same

When `BufferedWriter.close()` returns, Java-layer buffers are flushed per stream semantics, yet that does not guarantee all data and directory entries have reached **stable storage** if the hardware or OS suddenly loses power.

On supported local filesystems, a **durability-aware** sequence may include:

1. Write the temp file via a channel/stream.
2. Call `FileChannel.force(true)` to flush data and associated metadata to the storage device per provider contract.
3. Close/release the writer and verify checksum/record count.
4. `Files.move(temp, target, ATOMIC_MOVE)`.
5. When strong power-loss durability is required, consider syncing the **directory** metadata where supported by the OS/API.

Example using `force` with `FileChannel`:

~~~java
try (FileChannel channel = FileChannel.open(
        temporary,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE)) {
    ByteBuffer bytes = StandardCharsets.UTF_8.encode(content);
    while (bytes.hasRemaining()) {
        channel.write(bytes);
    }
    channel.force(true);
}
Files.move(temporary, target, StandardCopyOption.ATOMIC_MOVE);
~~~

**Important limitations:** `FileChannel.force(true)` is not a universal guarantee across network filesystems, object storage, or all storage hardware. Opening and calling `force` on a **directory** in Java may not be supported by the provider; never assume a single portable Java snippet guarantees directory fsync everywhere. If power-loss durability is mandatory, document and test it for your exact filesystem and OS.

**Distinguish clearly:** atomic rename ensures **visibility of the name change** per contract; `force/fsync` targets **crash durability**. Using one never replaces the other.

## 9. Cross-Filesystem Copies Must Never Write Directly to the Final Path

When input and output sit on different filesystems, copying is required. If you copy straight to the final name:

~~~text
/mnt/ssd/source.csv --copy 10%--> /mnt/archive/report.csv
                                 downstream already sees the final name
                                 and can read incomplete data
~~~

A safer workflow:

~~~text
Source filesystem:
  /mnt/ssd/source.csv

Target filesystem:
  /mnt/archive/staging/report.csv.tmp
     <- copy bytes
     <- flush/close
     <- verify checksum/count
  /mnt/archive/published/report.csv
     <- internal ATOMIC_MOVE on target filesystem (if supported)
~~~

Only **after the target is verified and published** should the source be considered for deletion/archiving under retention policy. If the move fails due to a cross-device boundary, never delete the source and hope the target is complete. If the source is needed for audits or restarts, **never delete it immediately** before business results are durable and reconciled.

### Never Assume Two-Step Copy + Rename Is Atomic

Copy + verify + rename provides **atomic visibility at the destination** for one file, **not an atomic move between two filesystems**. Source and target can coexist simultaneously. If deleting the source fails, recover using the state manifest rather than misclassifying it as a fatal error that triggers overwriting the published output.

## 10. A Populated `published` Directory Does Not Always Mean "Whole Batch Done"

When a job runs multiple partitions, each partition might atomically publish its own file:

~~~text
T0: part-0001.csv PUBLISHED
T1: part-0002.csv PUBLISHED
T2: part-0003.csv missing due to worker failure
~~~

Downstream scanning `published/*.csv` at T1 sees **an incomplete result set** even though every individual file move was atomic. When business rules require **all-or-nothing batch visibility**, you need a **batch-level publication barrier**.

~~~mermaid
flowchart TD
    P0["Worker P0 → part-0001 ready"] --> V["Batch-wide validation"]
    P1["Worker P1 → part-0002 ready"] --> V
    P2["Worker P2 → part-0003 ready"] --> V
    V --> Q{"Full coverage + checksum + rules?"}
    Q -- "Not yet" --> H["Keep UNPUBLISHED state"]
    Q -- "Passed" --> M["Commit PUBLISHED manifest"]
    M --> D["Downstream reads versions in manifest"]
~~~

Workers can write final/versioned files early while downstream **consumes only files referenced by a `PUBLISHED` manifest**. Publishing a manifest flag in a DB transaction or updating a **manifest pointer/version** via compare-and-swap achieves **atomic logical visibility of the entire file set** without needing to rename thousands of files at once.

**There is no single atomic rename across an entire set of files on multiple filesystems.** Even when renaming a whole directory on one filesystem, you must verify target-directory rules, OS/provider semantics, state manifests, and writer permissions—never treat it as a global commit tied to the business DB.

## 11. Archiving Input Files **After Processing**: What Order Is Safe?

In file import jobs, a common requirement is "once reading and DB writes finish, move the file to archive." Distinguish **reaching the last line** from **committing and reconciling the business transaction**.

~~~text
Wrong:
  worker opens input
  reads last line
  moves input -> archive
  DB transaction is still open
  DB COMMIT fails

Result: input is gone from ready, output may be incomplete.
~~~

Recommended sequence for a single file:

~~~text
1. Producer handed off immutable input.
2. Worker received valid ownership.
3. Spring Batch reads/transforms/writes chunks.
4. Last chunk COMMITs; the file's StepExecution reaches COMPLETED
   per the Batch/JobRepository contract.
5. Reconcile record set, checksum, skip/filter counts, and business output.
6. Move ready -> archive via atomic move if supported.
7. Verify source/target state and record ARCHIVED in manifest.
8. Only when the entire batch meets publish rules, mark FINAL.
~~~

**Failure windows still exist between steps 4, 6, and 7.** Because the move lives on the filesystem while `StepExecution` and manifest state typically live in a database, they do not share a single transaction. Design **idempotent restarts** so any step that already succeeded is recognized on the next run.

### When One Step Reads Multiple Files

If a single `StepExecution` streams sequentially across multiple files via `MultiResourceItemReader`, **never treat a "finished reading file" callback as proof that the DB committed every chunk of that file**, because a chunk transaction may span two files or checkpoints may not be persisted yet. Safer options are **one worker step per file / per-file completion protocol** with explicit boundaries, or **archiving the file set only after the entire step completes and reconciles**.

## 12. Failure Windows Between DB, Filesystem, and Metadata

~~~mermaid
sequenceDiagram
    participant W as Spring Batch Worker
    participant DB as Business DB
    participant J as JobRepository
    participant FS as Filesystem
    participant M as File Manifest
    W->>DB: Commit business chunks
    DB-->>W: Commit OK
    W->>J: Step status COMPLETED
    W->>M: READY_TO_ARCHIVE
    W->>FS: Files.move(ready, archive, ATOMIC_MOVE)
    FS-->>W: Move OK
    W->>M: ARCHIVED
    Note over W,M: Crash can happen between any steps
~~~

The diagram illustrates **logical milestones**, not a universal JDBC metadata commit order across all Spring Batch configurations. In real systems, verify business transaction commits and metadata state on your exact transaction manager and datasource.

| Worker crash point | Source in ready | File in archive | Possible DB/metadata state | Recovery |
| --- | --- | --- | --- | --- |
| Before DB write | Yes | No | No effects yet | Restart import with valid owner |
| Mid-chunks | Yes | No | Partial DB commits | Checkpoint + idempotent writer |
| DB done, before move | Yes | No | Step finished processing | Perform archive; **do not re-import blindly** |
| Move done, before manifest update | No | Yes | Manifest still `READY_TO_ARCHIVE` | Verify target then mark `ARCHIVED` |
| Manifest updated, reply lost | No | Yes | May be re-dispatched | Reconcile; idempotent no-op |
| Rename failed, unclear state | Maybe | Maybe | Unknown | Inspect source/target/hash; never guess |
| Target altered after move | No | Yes, wrong hash | Metadata may say `ARCHIVED` | Fail/alert; do not treat as recovered |

**Recovery rule:** `READY_TO_ARCHIVE` is only an **intent**, not proof that the rename happened. `ARCHIVED` also requires inspecting actual data whenever storage corruption or path changes are suspected.

## 13. Spring Batch 5.x Archive Tasklet: Idempotent Across Source/Target

A clean way to reason about this is separating the **import step** from the **archive step**: run archiving only after the import step succeeds. The code below is a skeleton for **one file with clear ownership/manifest**—it does not replace broker/DB coordination in multi-manager setups.

~~~java
@Bean
@StepScope
Tasklet archiveFileTasklet(
        @Value("#{jobParameters['sourceUri']}") String sourceUri,
        @Value("#{jobParameters['archiveUri']}") String archiveUri,
        @Value("#{jobParameters['expectedSha256']}") String expectedSha256) {

    return (contribution, chunkContext) -> {
        Path source = Path.of(URI.create(sourceUri));
        Path archive = Path.of(URI.create(archiveUri));
        boolean sourceExists = Files.isRegularFile(source);
        boolean archiveExists = Files.isRegularFile(archive);

        if (!sourceExists && archiveExists) {
            // A previous run may have succeeded in moving and then crashed.
            verifySha256(archive, expectedSha256);
            return RepeatStatus.FINISHED;
        }
        if (!sourceExists && !archiveExists) {
            throw new IllegalStateException(
                    "Source and archive both missing");
        }
        if (sourceExists && archiveExists) {
            // Do not overwrite an existing artifact without investigating.
            throw new IllegalStateException(
                    "Ambiguous: source and archive both exist");
        }

        // Valid path by state: source exists, archive does not.
        // Do not use the state check above as a lock against other processes.
        verifySha256(source, expectedSha256);
        Files.move(source, archive, StandardCopyOption.ATOMIC_MOVE);
        verifySha256(archive, expectedSha256);
        return RepeatStatus.FINISHED;
    };
}

@Bean
Step archiveFileStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        @Qualifier("archiveFileTasklet") Tasklet tasklet) {
    return new StepBuilder("archiveFileStep", jobRepository)
            .tasklet(tasklet, transactionManager)
            .build();
}
~~~

`verifySha256(Path,String)` is an application helper you must implement: read the **exact file version**, compare against the expected SHA-256 hash from the validated manifest, and fail on mismatch. The code intentionally **does not fall back non-atomically**, **does not overwrite an existing target**, and supports recovery when the source moved before metadata committed.

**Critical limitation:** checking `Files.isRegularFile` twice and calling `Files.move` **are not atomic together**. If two processes run the tasklet without a claim/lock, both can pass the precheck. Passing `ATOMIC_MOVE` **does not guarantee no-clobber when the target already exists**. Enforce global ownership by file identity or reserve unique final/version paths via the manifest, and guard against stale workers where needed.

### Why Doesn't a Tasklet's `transactionManager` Roll Back the Rename?

`new StepBuilder(...).tasklet(tasklet, transactionManager)` configures a transaction for the Tasklet step in Spring Batch. However, a filesystem rename **does not participate in the JDBC transaction**. If the move succeeds and then the metadata transaction rolls back, the file stays moved on disk. That is why the "source missing / archive exists / checksum matches" branch is not cosmetic—it is part of the **recovery contract**.

### Configuring a Single-File Flow

~~~java
@Bean
Job importThenArchive(
        JobRepository jobRepository,
        @Qualifier("importFileStep") Step importStep,
        @Qualifier("archiveFileStep") Step archiveStep) {
    return new JobBuilder("importThenArchive", jobRepository)
            .start(importStep)
            .next(archiveStep)
            .build();
}
~~~

This example fits a **job processing one logical file** with `sourceUri`, `archiveUri`, and `expectedSha256` in `JobParameters` and a defined `importFileStep`. When processing multiple files within one `JobExecution` or partitioned step, pass file references via `ExecutionContext`/manifest at the matching scope—never use a single global set of `JobParameters` across all partitions.

## 14. Do Not Let Archiving Remove a Path While Another Worker Is Still Reading

On many Unix systems, renaming does not revoke read access for processes holding an open file descriptor: another reader can **keep reading the old inode**. On Windows or network filesystems, moves can fail due to open handles/share modes. **Never treat a rename as a signal that stops all active readers.**

~~~text
Worker A opens /ready/input-42.csv and reads 40% of the file.
Worker B (due to duplicate scheduler) assumes the file is done,
moves /ready/input-42.csv to /archive/input-42.csv.
Worker A can continue reading from its open file handle.
~~~

Meanwhile, a new process scanning `/ready` no longer sees the file. Both observations can be true simultaneously on a given filesystem. Therefore:

- Workers must **claim ownership** before processing, not merely scan file paths.
- Once the import step finishes, close readers/streams before archiving per protocol.
- Stale workers must be blocked from writing by ownership/fencing or business idempotency.
- Never treat "file gone from ready" as proof that "all workers stopped and the business DB is consistent."
- If a move fails because the file is open, treat it as a bounded retryable error; never force-delete the file.

## 15. State Manifest for Multiple Processes

In multi-JVM/multi-pod deployments, a manifest table is far clearer than watching directories:

~~~sql
CREATE TABLE file_ingestion (
    file_id          VARCHAR(160) PRIMARY KEY,
    batch_key        VARCHAR(100) NOT NULL,
    source_uri       VARCHAR(500) NOT NULL,
    archive_uri      VARCHAR(500) NOT NULL,
    source_version   VARCHAR(160) NOT NULL,
    checksum_sha256  VARCHAR(64) NOT NULL,
    state            VARCHAR(24) NOT NULL
                     CHECK (state IN (
                         'READY','PROCESSING','READY_TO_ARCHIVE',
                         'ARCHIVED','FAILED','QUARANTINED')),
    claimed_by       VARCHAR(160),
    lease_epoch      BIGINT NOT NULL DEFAULT 0,
    lease_until      TIMESTAMPTZ,
    completed_at     TIMESTAMPTZ,
    last_error_code  VARCHAR(100)
);

CREATE INDEX idx_ingestion_state
    ON file_ingestion(state, lease_until, file_id);
~~~

**Distinguish state meanings:**

- `READY`: producer handed off an immutable input and the file is eligible to be claimed.
- `PROCESSING`: a worker holds authority via claim/lease.
- `READY_TO_ARCHIVE`: business processing and validation passed; archiving still needs to run.
- `ARCHIVED`: archive target verified and administrative state updated.
- `FAILED`: requires root-cause remediation / controlled recovery.
- `QUARANTINED`: file needs investigation due to schema/hash/permission/ownership anomalies.

Never overload a single `processed=true` flag for all milestones. If a crash happens between import and move, you need to know **which business stage** it reached so you can resume without re-importing wrongly.

## 16. Claim, Lease, and Fencing Before Archiving

A basic claim in PostgreSQL:

~~~sql
UPDATE file_ingestion
SET state = 'PROCESSING',
    claimed_by = :workerId,
    lease_epoch = lease_epoch + 1,
    lease_until = CURRENT_TIMESTAMP + INTERVAL '120 seconds'
WHERE file_id = :fileId
  AND (
      state = 'READY'
      OR (
          state = 'PROCESSING'
          AND lease_until < CURRENT_TIMESTAMP
      )
  )
RETURNING file_id, source_uri, archive_uri,
          checksum_sha256, lease_epoch;
~~~

This is an **atomic database claim** for workers sharing a database. If claiming fails (0 rows), the worker **must not** import or archive the file. Use DB clock time to avoid clock skew across pods; heartbeats must renew the lease during long processing.

When processing finishes, the worker transitions state with a CAS check on owner/epoch:

~~~sql
UPDATE file_ingestion
SET state = 'READY_TO_ARCHIVE'
WHERE file_id = :fileId
  AND claimed_by = :workerId
  AND lease_epoch = :epoch
  AND state = 'PROCESSING'
  AND lease_until >= CURRENT_TIMESTAMP;
~~~

**One updated row** proves only a valid state transition; it does not prove the business DB committed if called prematurely. Call it only after proper verification. After the atomic move and target verification:

~~~sql
UPDATE file_ingestion
SET state = 'ARCHIVED',
    completed_at = CURRENT_TIMESTAMP,
    lease_until = NULL
WHERE file_id = :fileId
  AND claimed_by = :workerId
  AND lease_epoch = :epoch
  AND state = 'READY_TO_ARCHIVE';
~~~

**Production caveat:** when ownership can be reclaimed while in `READY_TO_ARCHIVE`, you need a dedicated **archive claim** policy, consistent heartbeat/CAS authority, and recovery fencing. The final `UPDATE` above is a **sketch**—insufficient against stale workers if an admin or recovery process can transfer ownership without incrementing the epoch.

### Why Lease Expiry Alone Is Not Enough

Worker A can hit a GC pause after reading `lease_epoch=7`; its lease expires and Worker B is granted epoch 8. A wakes up and executes a move on the same source path. The DB may reject A's state update, **but the file was already moved before `UPDATE` returned 0**.

Because filesystem rename **does not check DB epochs**, you need an **ownership/quiescence protocol** stopping stale workers from performing dangerous operations. Practical approaches include a single coordinator performing archives, a batch/file transaction lock wrapping a short publish step (with awareness of I/O hold times), immutable temp/final versions with CAS manifests, or a fencing-aware sink/filesystem proxy. Never treat `lease_epoch` in logs as active fencing.

## 17. Database Fencing and Its Limits with Rename

When business output lives in the same DB as the manifest, a worker can hold a manifest row lock inside a **short chunk write transaction**, verify owner/epoch before business writes, and commit. Yet `Files.move` **does not participate in that transaction**.

~~~text
DB fencing:
  BEGIN
  SELECT file_ingestion FOR UPDATE
  VERIFY lease_epoch == workerEpoch
  WRITE business data
  COMMIT

Filesystem:
  Files.move(source, archive, ATOMIC_MOVE)

Manifest:
  UPDATE state = ARCHIVED
~~~

Between **DB validation and rename**, ownership can still shift unless administrative actions are serialized. Therefore, if archive files are critical assets:

1. Let **only one administrative component** perform archiving (a file mover/coordinator); workers only set `READY_TO_ARCHIVE`.
2. That administrative component claims archive tasks under its own lock/CAS, verifies no active worker remains, and executes the move/reconciliation.
3. Use **versioned/unique archive destinations** so stale processes never overwrite an existing target.
4. If the system requires strong filesystem fencing, use a tested shared-storage/lock-manager protocol; never promise a DB epoch alone stops another process's `rename()`.
5. When a move outcome is uncertain, **inspect the actual source, target, and checksum** before deciding next steps.

**Idempotent retries** and **strong fencing** are separate layers: idempotency ensures replays do not duplicate effects; fencing blocks a deposed process from causing new effects.

## 18. Output Publication via Manifest Instead of Overwriting Final Files

When multiple processes might regenerate the same `report.csv`, a more resilient design is **publishing immutable content-addressed/versioned artifacts** and then updating a pointer/manifest:

~~~text
Worker A:
  staging/report-run845-attempt1.tmp
  -> artifacts/report-run845-sha256-abc.csv

Worker B (retry):
  staging/report-run845-attempt2.tmp
  -> artifacts/report-run845-sha256-abc.csv

Manifest:
  logicalReport=report-run845
  selectedVersion=sha256-abc
  state=PUBLISHED
~~~

Note that **identical hash-derived artifact names** do not guarantee no-clobber: concurrent moves to an existing target still require overwrite prevention, content checks, and race protection. Rather than letting two processes race to rename, require **a single publisher** to pick the winner in the DB, or write each attempt to a unique physical filename and publish a pointer to the chosen artifact.

Example DB state:

~~~sql
CREATE TABLE report_publication (
    report_key     VARCHAR(160) PRIMARY KEY,
    artifact_uri   VARCHAR(600),
    artifact_hash  VARCHAR(64),
    state          VARCHAR(20) NOT NULL
                   CHECK (state IN (
                       'PREPARING','VALIDATING','PUBLISHED','FAILED')),
    published_at   TIMESTAMPTZ
);

UPDATE report_publication
SET artifact_uri = :verifiedArtifactUri,
    artifact_hash = :verifiedHash,
    state = 'PUBLISHED',
    published_at = CURRENT_TIMESTAMP
WHERE report_key = :reportKey
  AND state = 'VALIDATING';
~~~

**Important:** both the `UPDATE` query and calling service must prove the **artifact is immutable, checksummed, covers all partitions, and has no active writer mutating it**. Updating the pointer before the file exists or replicates to required readers still causes broken references downstream. In distributed systems, publishers and readers must align with the storage's availability and consistency contract.

## 19. Verifying Checksums and Real Record Counts

When encountering `source missing / target exists` after a restart, merely seeing a file in the archive **is insufficient** to conclude the prior move succeeded. The target file could belong to another batch or have been replaced by an operator. Always verify **file identity, source version/checksum, and expected metadata**.

Java 17 SHA-256 helper example:

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;

static void verifySha256(Path file, String expectedHex)
        throws Exception {
    MessageDigest digest = MessageDigest.getInstance("SHA-256");
    try (InputStream in = Files.newInputStream(file)) {
        byte[] buffer = new byte[64 * 1024];
        int n;
        while ((n = in.read(buffer)) != -1) {
            digest.update(buffer, 0, n);
        }
    }
    String actual = HexFormat.of().formatHex(digest.digest());
    if (!actual.equalsIgnoreCase(expectedHex)) {
        throw new IllegalStateException("Input/archive checksum mismatch");
    }
}
~~~

This is a **full-file checksum**: on a 200 GiB file, re-reading every byte consumes significant I/O and hurts throughput. You can use a hash computed during writing alongside trusted producer metadata, yet **if guaranteeing archive bytes are intact is required**, an appropriate end-to-end verification mechanism is still needed. Object storage ETags are not always content SHA-256 hashes.

For business data, a byte checksum **does not prove** all records were written accurately to the DB. When archiving source files after import, also verify:

- `expectedRecords` from the manifest/producer per the logical record definition.
- `readCount`, `writeCount`, `filterCount`, `skipCount`, and `StepExecution` status per Spring Batch semantics.
- Business key sets in input versus output + approved filters + quarantine.
- Rule/snapshot versions and domain monetary/control totals where required.
- External side effects outside the DB (events, payments/APIs) have their own idempotency and reconciliation.

**Never use `File.size` or `COUNT(*)` alone as sufficient data proof**: files of identical byte size can hold different bytes, and outputs with identical row counts can miss one key while duplicating another.

## 20. Moving Files on Local Disk, NFS, SMB, and Kubernetes Volumes

| Storage | Is atomic move possible? | What must be verified |
| --- | --- | --- |
| Local ext4/XFS | Usually supports atomic rename **within the same filesystem** | Target directory, fsync/durability, open handles, crash recovery |
| NTFS/Windows | Supports rename/move subject to Windows share modes/permissions | Open reader handles, antivirus/indexer, provider behavior |
| NFS | Depends on version/protocol, server/mount, and rename scope | Cross-mount boundaries, caching, client failover, rename visibility, power-loss behavior |
| SMB | Depends on server/share configuration and client OS | Open handles, leases/oplocks, reconnects, target collisions |
| Kubernetes shared PVC | Depends on actual CSI backend, not just PVC name | Do two pods mount the same underlying FS? What are rename/lock semantics? |
| Object storage S3/Blob | **No general POSIX atomic rename** | Copy/delete/version/conditional PUT APIs, manifest publication |

**Never conclude from a passing test in a laptop's temp directory that production NFS/CSI is also atomic.** Test on the exact filesystem type, mount options, node count, and failover behavior.

### Two Mounts on the Same Server

Two paths may reside on the same storage server while mounted separately; this **does not guarantee** the Java provider treats `Files.move` between them as an internal rename. With NFS and SMB, client/server behavior also varies by version and configuration. If atomic move is mandatory, test **the exact source/target directory pair** before deployment and re-test whenever infrastructure changes.

### Open Files and Antivirus

On Windows, readers, antivirus scanners, or indexing services can hold file handles that cause renames to fail. On Unix, processes with open descriptors can keep reading contents after the file is renamed. Both behaviors lead to the same lesson: **close readers upon completion and never use move as a lock against uncooperative processes**.

## 21. Object Storage: Replace Rename with Immutable Objects + Pointers

In S3/GCS/Azure Blob, "move" is typically implemented as **copy followed by delete**, not a POSIX atomic rename. Mid-copy/delete, systems may observe both source and target or an intermediate state; never rely on `ready`/`archive` names to assume exactly one object exists.

A safer design:

~~~text
Producer:
  upload immutable objects/<version-id>
  verify provider checksum/size/version

Workers:
  process the exact locked object version
  write versioned output objects, verify completeness

Publisher:
  manifest/batch pointer -> VERIFIED object versions
  transition PUBLISHED state via DB CAS or
  storage conditional write per provider contract

Retention:
  archive/expire source object per independent lifecycle
~~~

The benefit is that downstream reads only **object versions referenced by the manifest**, without scanning `.tmp` names or guessing whether a file was moved. **Atomicity lives at manifest/pointer publication**, not in "atomically copying an object" between two keys.

If storage supports conditional requests (`If-Match`, `If-None-Match`, generation-match, versioned writes), use them strictly according to the provider's **exact API and consistency contract**. Never blindly emulate `.lock` files via `Files.createFile` on object storage.

### Never Delete the Source Before the Target Is Verified

In cross-bucket/cross-region archives, copying can take minutes. Deleting the source right after a copy API returns "request accepted" before the target is truly ready risks data loss. Require **completion evidence, checksum/version checks, retention/lifecycle rules, and recovery states**. On versioned buckets, a delete marker does not mean source bytes are physically removed; operational runbooks must account for lifecycle semantics.

## 22. Remote Partitioning, Remote Chunking, and Atomic Move

In Spring Batch **remote partitioning**, each worker usually owns its own `ItemReader` and receives an `ExecutionContext` with file ID/URI/version. A worker can process the file and emit outputs or report partition completion; tie **file ownership and archive tasks** to the exact worker `StepExecution`/manifest rather than letting nodes scan the inbox independently.

In **remote chunking**, the manager typically reads the input (such as a CSV file), wraps items in `ChunkRequest` messages, and sends them to workers. Workers mainly process/write and may not even have access to the physical input file. Consequently, **archiving source files is normally a manager-side orchestration responsibility**, performed after all related chunks have valid outcomes and verified outputs—not triggered arbitrarily by whichever worker handles a random chunk.

| Question | Remote partitioning | Remote chunking |
| --- | --- | --- |
| Who owns the source `ItemReader`? | Worker step | Manager |
| Where does the file path live? | `ExecutionContext`/manifest for worker | Manager's reader/config |
| Who decides when to archive? | Worker/coordinator per file completion protocol | Manager/coordinator after verifying all work for the file |
| When a broker reply is lost? | Partition committed, manager unaware | Worker chunk committed, manager has not correlated response |
| Can you move just because the request was ACKed? | **No** | **No** |

**Request ACK, business DB commit, Spring Batch `StepExecution` `COMPLETED`, `Files.move`, and manager receiving the reply are events spanning different resources/transactions.** If a worker committed and the reply was lost, the manager may replay work; archiving must never discard inputs before safe restart/reconciliation handles it.

### When One File Produces Many Chunks

Never archive an input when its **first chunk** finishes, nor simply because the reader finished emitting items before knowing whether the worker committed the last chunk. You need a **per-file completion barrier** confirming every request/chunk for that file reached a valid outcome and side effects reconciled; if the manager reader checkpoint differs from worker DB transactions, the writer must be replay-safe.

## 23. Multi-Threaded Steps and Parallel Steps: Who Performs the Move?

If multiple threads inside one step share data from a single `FlatFileItemReader`, reader state and file pointers may not be thread-safe. Triggering a move from an arbitrary listener on "EOF" can fire while another thread is still writing/committing.

**Options to consider:**

- **Per-file worker `StepExecution`**: the archive step runs only after the corresponding worker step genuinely finishes and passes per-file validation.
- **Manager/coordinator archive step**: receives eligible files from the manifest and archives them after all relevant workers finish.
- **Separate immutable output parts**: each worker writes its own output, and a single publisher publishes the whole set after validation.

In **parallel flows**, Flow A can finish file A and move it to archive before Flow B fails. There is no global rollback. If the business requires batch-wide consistency, use **staging and a publication barrier** rather than expecting a single `JobExecution` transaction.

### Never Use `ItemReadListener.afterRead` to Archive

`afterRead` fires when an item is read successfully; it does **not** mean business effects have committed. Similarly, before/after-write listeners can fire inside a transaction that still rolls back. Knowing a file is done requires a **post-commit completion/validation step** defined in your pipeline, never a read callback.

## 24. Verify Ownership Before Moving: Avoid Two Processes Archiving the Same File

A realistic race:

~~~text
Worker A reads manifest state=READY_TO_ARCHIVE.
Worker B also reads the same state.
A verifies source checksum.
B verifies source checksum.
A atomically moves source -> archive, succeeds.
B moves source -> archive, hits missing source.
~~~

Worker B **should not** blindly treat a missing source as a permanent failure, nor **should it** blindly assume A succeeded validly. B must inspect the target, contents, and ownership before deciding.

**Across multiple processes:**

1. Allow only a process with a valid **archive claim/token** to execute the move.
2. Reserve logical target paths/versions in the manifest; avoid targets reused by other producers.
3. Before moving, confirm source version still matches, owner is still valid, and writers on the source have stopped.
4. After moving, verify the target and CAS-update the manifest by owner/version.
5. If ownership was lost, **do not retry blindly**; hand off to the recovery coordinator and reconcile.
6. If the target already contains valid contents, follow the idempotent reconciliation branch rather than overwriting automatically.

**A DB CAS after the move does not fully protect the filesystem move** because a worker can lose ownership right in between. When strong fencing is required, serialize publication at a single coordinator or enforce fencing at the storage/publish layer instead of letting every worker freely call `Files.move` with only a logged epoch.

## 25. `FileLock` and Atomic Move: Complementary Tools, Not Equivalents

A `FileLock` coordinates cooperative processes accessing local/shared filesystems that support locking. `Files.move` publishes a file atomically. They answer different questions:

~~~text
FileLock:
  "Who is permitted to process/move this logical file right now?"

ATOMIC_MOVE:
  "Does an observer see the filename transition as a single step?"
~~~

With a persistent sidecar `.lck`: a worker acquires the lock, verifies state/ownership, performs the move, then releases. Still:

- `FileLock` is typically advisory; non-participating processes can still call rename.
- OS locks have varying semantics across NFS/SMB/Windows and can fail during network partitions.
- **Never delete the sidecar lock file** on release: another process may hold a lock on the old inode while a new file with the same name is created, yielding two active "owners" on two inodes.
- When a process dies, the OS releases its lock while `.lck` stays behind. File existence is not proof the lock is held.
- `FileLock` also does not roll back DB transactions committed before a crash.

In multi-node systems, **DB claims + single coordinator + idempotent storage publication** are usually far easier to audit than relying solely on OS locks over unverified network filesystems.

## 26. Failure Procedure When Atomic Move Is Not Supported

If `Files.move(..., ATOMIC_MOVE)` throws `AtomicMoveNotSupportedException`:

1. **Do not delete the source.**
2. Log the error with source/target logical IDs and filesystem type **without secrets**.
3. Mark work `NEEDS_COPY_PUBLISH` or `FAILED` per your state machine (if supported by schema); never report a fake `StepExecution` `COMPLETED`.
4. Hand off to a **separate workflow**: copy to a temp file **on the destination filesystem**, close/verify checksum, then perform an internal atomic rename on the destination **if supported**.
5. If even destination-internal rename lacks atomic semantics, use **manifest/pointer publication** as the visibility boundary; downstream must not scan temp/final files directly.
6. After the target is verified, update the manifest; retiring/deleting the source is a separate retryable action.

**Never simply catch and call `Files.move(source,target)` with no options.** Non-atomic behavior can leave partial targets or uncertain states on failure. Also never **silently fall back** if your SLA promises downstream never reads partial files.

### Decision Table by Infrastructure Conditions

| Check result | Strategy |
| --- | --- |
| Atomic move supported on same FS | Temp + validate + atomic rename |
| Source on different FS, destination supports internal atomic rename | Copy → dest temp → verify → internal rename |
| Object storage without POSIX rename | Immutable versioned objects + conditional manifest pointer |
| Cannot prevent downstream from reading partial files | Halt publish / change reader contract; never fake atomicity |
| Multiple workers contend for same target name | Global claim/CAS, unique physical artifact, single selected publisher |

## 27. Testing Atomic Visibility on a Real Filesystem

Testing `ATOMIC_MOVE` must use **the actual source and destination directories** on the same filesystem type as production. A JUnit `@TempDir` test on local disk proves only local provider behavior, not a network mount.

JUnit 5 example for a small file:

~~~java
@Test
void atomicMovePublishesCompletedFile(@TempDir Path dir)
        throws Exception {
    Path staging = Files.createDirectory(dir.resolve("staging"));
    Path published = Files.createDirectory(dir.resolve("published"));
    Path temporary = staging.resolve("report.csv.part");
    Path target = published.resolve("report.csv");

    byte[] expected = "id,amount\\n1,100\\n2,200\\n"
            .replace("\\n", "\n")
            .getBytes(StandardCharsets.UTF_8);
    Files.write(temporary, expected,
            StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE);

    assertFalse(Files.exists(target));
    Files.move(temporary, target, StandardCopyOption.ATOMIC_MOVE);

    assertFalse(Files.exists(temporary));
    assertArrayEquals(expected, Files.readAllBytes(target));
}
~~~

**Test limitation:** this verifies that the rename succeeded, the old name disappeared, and bytes at the target match **after the call**. It **does not prove** concurrent observers never see partial targets, crash durability across power loss, or NFS/SMB behavior.

To test visibility under concurrency:

1. Generate a temp file large enough that a partial copy would be observable in a buggy implementation.
2. Run one publisher process/worker and a reader process repeatedly opening the **final filename**.
3. Whenever the reader sees the final file, it must observe **only the exact sealed length/hash/manifest version**—never partial bytes.
4. Also test direct non-atomic copying into the final path as a **negative control** to prove your test catches partial visibility.
5. Record filesystem type, mount options, and environment; never extrapolate guarantees beyond the provider contract.

**`WatchService` events are not transaction boundaries either.** Receiving `ENTRY_CREATE` in `published` does not verify checksums or DB output correctness; downstream must follow the publication contract.

## 28. Testing the Archive Tasklet on Crash After Rename

A critical recovery test simulates:

~~~text
File import step is COMPLETED.
Archive Tasklet calls Files.move(source, archive, ATOMIC_MOVE) and succeeds.
Process is killed before Spring Batch records archive StepExecution COMPLETED.
Restart same JobInstance and input snapshot.
Archive Tasklet is re-invoked per JobRepository.
  source missing, archive exists, checksum matches
  -> treats archive operation as already complete, does not move again.
~~~

**Critical assertions:**

- No re-import of business data just because the archive step needed a retry.
- Target file has matching SHA-256, source version/tenant, and expected records.
- Manifest transitions to `ARCHIVED` via valid CAS during recovery.
- No duplicate logical file appears in archive, and no other artifact is overwritten.
- `StepExecution`/`JobExecution` finish in the proper status after recovery.

### Must Also Test All Source/Target State Combinations

| Source in ready | Archive target | Target checksum | Behavior |
| --- | --- | --- | --- |
| Present | Absent | — | Verify source then move if owner valid |
| Absent | Present | **Matches** | Idempotent success after verifying processing outcome |
| Absent | Present | **Mismatch** | **Fail/quarantine**; never treat as processed |
| Present | Present | Matches or not | **Ambiguous**; never overwrite/delete without policy |
| Absent | Absent | — | **Missing input**; fail and reconcile storage |

**Note:** the "source missing + target exists + checksum matches" branch in the Tasklet is safe only when **import step/completion evidence is verified**. If someone moved a file manually before import, matching checksum alone does not prove business output was written; metadata/DB validation remains mandatory.

## 29. Failure-Injection Matrix to Run

| Scenario | Injection point | What to verify |
| --- | --- | --- |
| A. Crash while writing temp | Writer has not closed `.part` | Downstream never sees `final`; temp is cleaned/recovered |
| B. Validation failure | Hash/count/business totals wrong | Not published; forensic evidence preserved |
| C. Atomic move unsupported | Source/target on different filesystems | Fails explicitly or uses copy-to-dest-temp/manifest; never direct final copy |
| D. Crash right before move | DB committed, source still in ready | Does not blindly re-import; archive can proceed |
| E. Crash right after move | Source gone, target present | Restart recognizes state and verifies checksum |
| F. Target already exists | Two attempts share logical output | Never blindly overwrites; ownership/CAS and content check |
| G. Both source and target exist | Partial fallback copy or alternate move | Never auto-deletes source/target; routes to reconciliation |
| H. Multi-worker race | Two JVMs grab same file/attempt | Only valid owner publishes/archives |
| I. Lease expired, old worker alive | A pauses, B gets new authority | Stale worker blocked from altering public state or overwriting target |
| J. Windows open handle | Reader holds target/source open | Access error follows policy without losing the file |
| K. NFS/network failure | Drop mount between verify and rename | Never assumes source/target; reconciles after reconnect |
| L. Metadata DB failure after move | Rename done, manifest `UPDATE` fails | Recovery updates state from target evidence |
| M. Broker reply lost after commit | Worker processed/moved, manager unaware | Correlate/restart, idempotency, zero duplicates |
| N. Partial partition completion | One report file missing | Manifest does not prematurely publish whole batch |
| O. Input source mutated | Checksum/version changed between runs | Fails; never resumes checkpoint on mutated source |

To hit these exact failure windows, use **hooks/harnesses before and after rename/DB commit** instead of calling `Thread.sleep(500)` and killing processes by guesswork. Use `CountDownLatch` in same-JVM tests; for real crashes, spawn child JVMs/processes with handshakes and terminate at exact points.

### Probe with Pauses Before and After Rename

~~~java
final class MoveBoundaryProbe {
    final CountDownLatch beforeMove =
            new CountDownLatch(1);
    final CountDownLatch allowMove =
            new CountDownLatch(1);
    final CountDownLatch afterMove =
            new CountDownLatch(1);

    void pauseBeforeMove() throws InterruptedException {
        beforeMove.countDown();
        if (!allowMove.await(15, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Timeout before move");
        }
    }

    void signalAfterMove() {
        afterMove.countDown();
    }
}
~~~

This snippet is **test instrumentation**, not a production lock. When testing a kill **after move**, ensure `afterMove` signals only **after `Files.move` returns successfully**, and kill before `StepExecution`/manifest markers commit. Across child JVMs, replace latches with stdout/socket/test-broker handshakes since separate processes do not share an in-memory `CountDownLatch`.

## 30. Testing Two Processes and Two Managers

A `Files.move` on the right filesystem can succeed in one JVM while the pipeline still duplicates work because **two `JobExecution` runs** scan the inbox concurrently. Integration tests should verify:

1. Two manager/worker JVMs both see a manifest file in `READY`.
2. Both processes attempt to claim the same file ID; the DB lets **only one claim win**.
3. The losing process never calls the writer, move, or returns a fake `StepExecution` success.
4. Let the owner process and move; verify business records appear once and target/manifest match.
5. Kill the owner after DB commit before move, then let a recovery owner archive without duplicate importing.
6. Inject lease expiry / GC pause: the old owner tries to move after the new owner holds authority; the system must **prevent public state corruption**, not merely log a mismatched epoch.
7. Verify routing isolation if remote partitioning uses a broker: late replies from an old execution must not trigger early archiving by a new manager.
8. Verify that when a target already exists with different contents, the pipeline fails/alerts rather than overwriting.

### Never Check Only Queue Depth or File Counts

After recovery, an empty `ready` directory and 100 files in `archive` do not prove 100 logical inputs were processed accurately. One file may be duplicated, another missing, and another corrupted. Always **join on file ID/source version**, business keys, and `JobRepository` status.

## 31. Performance: Atomic Move Is Usually Cheap, Validation Is Expensive

Within the same filesystem supporting renames, an atomic move mostly updates **filename metadata** rather than copying every byte. Renaming a 100 GiB file can therefore be vastly faster than copying 100 GiB. However:

- Re-hashing a 100 GiB file to verify can consume heavy I/O.
- Cross-filesystem copies still consume network/disk bandwidth proportional to bytes.
- Open file handles or tight permissions can cause retries/backoff.
- Manifest DB CAS/lock contention becomes a bottleneck if tens of thousands of workers hammer one queue.
- Many tiny files create heavy directory metadata overhead, large directory entries, and stat calls.
- Antivirus, indexers, or network FS latency can unexpectedly slow or fail moves.

| Scenario | File size | File count | Primary factor to measure |
| --- | --- | --- | --- |
| Small and numerous | 100 KiB | 1,000,000 | Directory metadata IOPS, manifest DB, scheduler |
| Medium | 50 MiB | 20,000 | Hash/copy overhead, worker throughput |
| Very large | 100 GiB | 20 | I/O bandwidth, sharding strategy, recovery time |
| Cross-filesystem archive | 10 GiB | 500 | Copy bandwidth, temp disk space, checksums |
| Multi-pod network FS | 200 MiB | 10,000 | Server latency, failover/rename semantics, open handles |

**Adding workers does not make an atomic rename "more atomic."** Tune concurrency around CPU, source/target throughput, DB connection pool, file skew, broker capacity, and recovery time; measure both **correctness** and throughput.

### Should You Re-Hash Every File After Moving?

If a file is renamed within the same filesystem (no byte copy) and the source was already verified by the producer, re-reading the entire file to hash after moving adds extra I/O cost. You can verify the hash before moving and rely on metadata reconciliation afterward, or re-hash based on risk/SLA. When copying across filesystems or crossing storage trust boundaries, **verifying target bytes** is usually far more important. Base the decision on threat model, hardware failure modes, and audit requirements.

## 32. Observability and Alerting for File Moves

| Metric | Meaning | When abnormal |
| --- | --- | --- |
| `files_ready_total` | Unclaimed files waiting | Steadily rising; producer outpacing consumer |
| `files_ready_to_archive` | Business processing passed, archive pending | Archive backlog and I/O bottleneck |
| `files_archived_total` | Archives confirmed in manifest | Mismatch with completed files |
| `atomic_move_success_total` | Moves accepted by provider | Sudden drop after deployment |
| `atomic_move_unsupported_total` | Filesystem lacks support | **Any occurrence** when atomicity is contractual |
| `atomic_move_error_total` | Rename I/O/permission/collision errors | Spike after deploy or storage change |
| `atomic_move_latency_seconds` | Move duration | Rising due to filesystem/server issues |
| `archive_checksum_mismatch_total` | Target differs from expected bytes | Must alert and quarantine |
| `archive_ambiguous_state_total` | Source/target both present or both missing | Recovery incidents |
| `stale_owner_move_attempt_total` | Deposed worker still trying to move | Split-brain indicator |
| `manifest_state_age_seconds` | File stuck in a state too long | `READY_TO_ARCHIVE` exceeding SLA |
| `reconciliation_mismatch_total` | Input/output/manifest discrepancy | Block batch publication |
| `job_restart_recovery_duration` | Time to converge on recovery | Exceeds recovery SLA |

**Never put per-file `fileId`, full paths, tenant secrets, or checksums into metric labels** when dealing with millions of files. Put those details in secured logs/traces/manifests. Aggregate metrics by batch, step, storage class, error type, size bucket, or worker pool.

### Logging Only Confirmed States

~~~text
worker A  PROCESS_COMPLETED  fileId=f042 outputCount=25000
worker A  ARCHIVE_INTENT     fileId=f042 epoch=8
worker A  ATOMIC_MOVE_OK     fileId=f042 archiveVersion=v1
worker A  ARCHIVE_VERIFIED   fileId=f042 checksum=match
worker A  MANIFEST_ARCHIVED  fileId=f042 epoch=8
~~~

Event names are illustrative. **Never log `MANIFEST_ARCHIVED` before DB `COMMIT` succeeds**, and never log `ATOMIC_MOVE_OK` before `Files.move` returns cleanly. If checksums carry sensitivity or leak information, log `match/mismatch` status rather than full hashes or raw metadata.

## 33. Security, Path Traversal, and File Write Permissions

A source/target path supplied by an external system can contain `..`, symlinks, relative names, or paths escaping allowed mounts. If a worker can call `Files.move` on arbitrary paths, malicious input could make the job move files outside the batch.

**Implementation rules:**

1. Derive `fileId` values only from a **validated manifest**; never let raw requests dictate absolute target paths.
2. Keep `ready`, `staging`, `archive`, and `published` inside **permissioned roots** namespaced by tenant/batch.
3. Normalize paths, reject `..`, and verify resolved paths remain under the expected root.
4. Watch for symlinks/hardlinks and **TOCTOU** between path validation and open/move; enforce strict filesystem permissions, `NOFOLLOW_LINKS`, or descriptor-based APIs as supported by the provider.
5. Processing workers should hold permissions only to **read inputs**, **write temp**, and call controlled publication APIs; not every worker needs move/overwrite permissions on `published`.
6. Never allow application service accounts to delete/overwrite published archive objects under retention if immutability is required.
7. Verify ACLs/ownership on target directories before moving; on permission failures, fail/alert rather than falling back to copying into a less-protected directory.
8. Never log tokens, signed URLs, secrets embedded in URIs, customer PII, or sensitive filenames.

**Atomicity does not equal authorization.** A worker holding a lock or write permission on a path is not proof it is authorized to process that tenant's data.

### Should Deleting Source Files After Archiving Require Approval?

If sources are audit records or needed for repeated replays, **retain an immutable archive** with retention and backups instead of deleting immediately. With cross-filesystem copies, deleting the source is a **separate audited step** after target verification, manifest completion, and policy approval. When legal holds, retention rules, or downstream source-URI dependencies apply, deletion must honor those constraints.

## 34. Runbook When a Move Fails or State Is Stuck

When a file is stuck in `READY_TO_ARCHIVE`, hits `AtomicMoveNotSupportedException`, or the source vanishes before the manifest reaches `ARCHIVED`:

1. **Scope it:** collect `JobInstance`/`JobExecution`, worker `StepExecution`, `fileId`, source version, checksum, owner epoch, source/target URIs, and failure timestamp.
2. **Confirm processing outcome:** did the business DB commit all expected keys/values, were skips/filters approved, and what state is `StepExecution` actually in?
3. **Inspect manifest:** prior/current state, `claimed_by`, `lease_epoch`, `lease_until`, and whether a new recovery owner exists or the old worker is still active.
4. **Inspect source/target:** is the file in ready, is the target present, and do checksums/sizes of each file match expectations?
5. **Check filesystem:** are source and target on the same provider/mount, does the destination directory exist and permit writes, and are there open handles, full quotas, NFS/SMB errors, or connectivity drops?
6. **Classify the error:** unsupported atomic move, permissions, target collision, missing source, ambiguous both-exist, storage corruption, or timeout/transport.
7. **Never overwrite an existing target:** if another attempt already created the logical target path, verify identity/content and owner before taking any action.
8. **Choose recovery:** retry atomic move with a valid owner; run the separate copy-dest-temp-verify-publish flow; or validate an already-accurate target and CAS the manifest.
9. **Block stale workers:** stop/quiesce lingering processes and guarantee no worker with an expired lease can modify results/archives.
10. **Reconcile:** cross-check source manifest, business output, archive target, `JobRepository`, and any broker replies/outbox.
11. **Publish/close incident:** only after all checks pass; document logs, root cause, metrics, and missing tests to add.

**Never manually move all `ready` files into `archive` to drain backlog**, purge `.part`/`.tmp` files without knowing whether attempts are still alive, force `JobRepository` rows to `COMPLETED`, or delete sources to hide missing targets.

### Illustrative Operational Decision

~~~text
fileId = f042
manifest = READY_TO_ARCHIVE
business output = VERIFIED
ready/source.csv = MISSING
archive/source.csv = EXISTS
archive checksum = MATCH
active owner = NONE

=> Recovery coordinator can confirm the move already happened
   per protocol, CAS manifest -> ARCHIVED.
   Do not re-import the file just because the manifest lagged.
~~~

Conversely, if the checksum fails or both source and archive are missing, **never** mark `ARCHIVED`. Investigate storage/copy behavior and restore from immutable source/backups.

## 35. Common Design Mistakes

| Symptom | Root cause | Fix |
| --- | --- | --- |
| Downstream sees half-copied CSV | Copying straight to public filename | Write temp on destination, verify, then atomic publish or manifest |
| File archived while DB lacks records | Moving before commit/validation | Run archive step after processing success and reconciliation |
| DB complete yet scheduler re-imports file | Crash before move; treated ready as unprocessed | Manifest + `JobRepository` + idempotent writer |
| Source gone while archive step `FAILED` | Crash after move before metadata commit | Idempotent Tasklet verifies target then recovers |
| Two workers overwrite final file | Assumed `ATOMIC_MOVE` forbids overwriting existing target | Ownership/CAS + unique artifacts; never rely on provider overwrite behavior |
| Cross-filesystem `ATOMIC_MOVE` fails | Renames not supported across mounts | Copy to temp on destination FS, verify + publish |
| Move succeeded then file lost on power failure | Relied only on atomic rename, ignored durability | Appropriate fsync/persistence contract and crash tests |
| Moving file while reader still uses it | Did not wait for stream close or owner quiescence | Close/verify ownership; separate archive step |
| Job `COMPLETED` while 1 partition output is missing | Per-file publish before global validation | Batch publication barrier/manifest |
| Output file contents change on retry | Same logical key with different source/rule version | Fail/alert; version + hash reconciliation |
| NFS behaves differently from local | Assumed all mounts share identical rename semantics | Test exact storage topology and failover |
| Object storage archive not atomic | Called copy+delete a "move" | Immutable versions + conditional pointers |
| Lock gone yet worker dead | Checked `.lck` existence instead of lock state | OS lock ownership; never delete sidecars recklessly |
| Stale worker moves after lease expiry | Storage does not check DB epoch | Single publisher / quiescence / enforced fencing |
| Too many orphaned `.tmp` files | No recovery retention policy | Clean up based on manifest attempt + owner status |
| Rename fails due to target directory | Missing directory creation or permissions | Preflight directory/ACL, fail fast, no unsafe fallback |
| Archive file bytes match yet DB data wrong | Verified only file SHA-256 | Business key/value reconciliation and `StepExecution` |

## 36. End-of-Lesson Hands-On Exercise

Build a Spring Batch 5.x / Java 17+ pipeline ingesting 100 immutable CSV files totaling 1,000,000 records. Each file has `fileId`, `sourceVersion`, checksum, and expected record count in a PostgreSQL manifest; business output enforces unique key `(batchKey, transactionId)`.

**Part A — Atomic Output Publication**

1. Each worker writes output to an isolated temp name keyed by `fileId/attemptId` on the same filesystem as `published`.
2. Close the writer, verify checksum/count, and move via `ATOMIC_MOVE`.
3. Write a reader test opening only the final name; verify it never sees a partial CSV on a supported filesystem.
4. Trigger `AtomicMoveNotSupportedException` across two volumes; **never** copy straight to final—switch to copy-dest-temp + verify.
5. Use a `PUBLISHED` manifest to keep the whole batch hidden until all partitions succeed.

**Part B — Archiving Inputs After Spring Batch**

6. Have the import step write to DB in chunks of 200; run the archive tasklet only after import success/validation.
7. Simulate a crash **before move**; restart the same `JobInstance`, reconcile, and archive without duplicate imports.
8. Simulate a crash **after move but before metadata commit**; restarting the tasklet recognizes the target with matching checksum.
9. Create a state where both source and target exist; the pipeline must fail/quarantine instead of overwriting.

**Part C — Multiple Processes and Operations**

10. Run two manager JVMs racing for one `fileId`; DB claims let only one owner win.
11. Pause Worker A until its lease expires and Worker B takes over; test that stale A cannot publish corrupt state/outputs.
12. Test NFS/SMB/CSI if used in production; document whether atomic move is supported and how process crashes behave.
13. Measure import, hashing, move, manifest CAS, DB commit, and end-to-end time to `PUBLISHED`.
14. Reconcile per-file coverage, business values, archive hashes, `JobRepository` statuses, and orphaned temp files.

**Passing criteria:** no final file is read partially, no business operation is wrongly applied twice on retry, archived files verify cleanly after crashes, and the entire batch transitions to `PUBLISHED` only after full validation. Seeing an empty `ready` folder **must not** be treated as passing.

## 37. Pre-Production Checklist

- [ ] Distinguished **output publishing**, **input archiving**, and **pre-processing file claims**.
- [ ] Tested that the filesystem/provider of the exact source/target pair supports atomic moves per contract.
- [ ] Never assumed `ATOMIC_MOVE` combined with `REPLACE_EXISTING` provides no-overwrite or CAS semantics.
- [ ] When atomic rename is unsupported, no silent fallback to copying straight to the final path.
- [ ] Output files write to per-attempt isolated temps, close/flush, and validate before publication.
- [ ] Where strong crash durability is required, proper `force/fsync`/storage policy is applied with Java and network-FS limits understood.
- [ ] Source files handed off immutably by producers with reliable `fileId`/snapshot/version and checksums.
- [ ] Archiving runs only after business processing commits and per-file validation passes.
- [ ] Intermediate `READY_TO_ARCHIVE` state and recovery branch for missing-source / matching-target implemented.
- [ ] Explicit handling for both-exist, both-missing, or checksum-mismatch states.
- [ ] Workers/processes hold valid ownership/claims and never treat `Files.exists` as a lock.
- [ ] With multiple managers, leases/epochs, a single publisher, or enforced fencing protect critical operations.
- [ ] Business writer is idempotent per logical operation and detects duplicates with differing payloads.
- [ ] `JobRepository`/`ExecutionContext`, broker replies, and filesystem moves are never treated as one transaction.
- [ ] When one file spans multiple chunks or partitions, never archive while only part of the work is complete.
- [ ] A batch publication barrier protects downstream whenever **whole-batch visibility** is required.
- [ ] For S3/Blob, immutable objects/versions + manifests/pointers are used without calling copy+delete an atomic rename.
- [ ] Tested crashes before/after rename, target collisions, cross-volume, NFS/SMB, dual processes, and stale workers.
- [ ] Metrics track move failures, `READY_TO_ARCHIVE` age, target mismatches, ownership conflicts, and recovery duration.
- [ ] Runbook checks source/target/DB/metadata before deleting, replaying, or publishing.

**Key takeaway:** **atomic move after processing** is a powerful tool for **publishing complete files** or **archiving processed inputs via an atomic rename** where the filesystem supports it. It does not turn an entire Spring Batch job into a single transaction. A sound solution links **immutable inputs, clear commits and checkpoints, claims/ownership, idempotent writers, checksums, retryable archive steps, state manifests, and publication barriers**. When a crash lands between DB commit, move, and metadata updates, the system must **inspect reality on both the filesystem and database and recover under control**, rather than guessing from whether a path exists or vanished.
