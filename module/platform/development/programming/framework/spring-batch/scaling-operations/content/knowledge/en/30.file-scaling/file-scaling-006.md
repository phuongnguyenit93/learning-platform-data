# Process Indicator for Files

A Spring Batch job processing 50,000 CSV files routinely needs to answer deceptively simple questions: **which files are ready, which are currently being processed by a worker, which are genuinely complete, and which failed and can be retried?** Simply listing `inbox/*.csv` and letting multiple processes read causes two workers to process the same file twice. Moving a file to `processed/` as soon as its last line is read leaves you vulnerable if the database write transaction still rolls back or another worker is active. A **process indicator for files** attaches **progress and processing-outcome state** to an **immutable file identity**, enabling coordinated, observable, and evidence-backed recovery.

This lesson belongs to the **File scaling** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module covers scaling Spring Batch for large data workloads via multi-threaded steps, parallel steps, partitioning, and distributed patterns, alongside measuring bottlenecks, ensuring thread safety, handling retry/restart, operating jobs, and choosing architectures based on real-world resources. This lesson focuses on **file-level process indicators**: marker files, manifest tables, state machines, claims/leases, relationships with `JobRepository` and `ExecutionContext`, preventing duplicate writes when workers fail, and multi-process testing.

> **Keep in mind immediately:** a process indicator is **state evidence under an agreed protocol**, not automatically a transaction, a file lock, or an exactly-once guarantee. A `PROCESSED` flag is trustworthy only when the application defines **who is permitted to flip it, under what preconditions, and what happens if outputs committed before the flag updated**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define a process indicator and distinguish indicators **on the filesystem**, **in a database**, **in object metadata**, and **in `JobRepository`**.
2. Design a `READY → PROCESSING → PROCESSED` state lifecycle with clear `FAILED`, `RETRYABLE`, and `QUARANTINED` branches.
3. Explain **file identity** by `batchKey`, `fileId`, and `version/checksum`, and why a bare filename is insufficient.
4. Distinguish **marker files, OS `FileLock`, atomic moves, DB claims, leases, and fencing**.
5. Implement atomic claim/heartbeat/completion operations in PostgreSQL, including `workerId` and `leaseEpoch` checks.
6. Combine `@StepScope` readers, `ExecutionContext`, `StepExecution`, and Spring Batch 5.x checkpoints.
7. Correctly handle cases where the business DB commit succeeds while updating the process indicator fails.
8. Prevent stale workers after lease expiry, duplicate business effects, and premature success indicators.
9. Design archiving/publishing, record coverage checks, checksums, skip/retry rules, and reconciliation.
10. Build multi-JVM/multi-process tests, crash injection, recovery/replay, and operational runbooks.

**Running scenario:** every day, 12,000 immutable CSV files arrive in `/data/ready/`. Two Spring Batch managers and eight worker JVMs share visibility into the storage. Each file holds several thousand transactions to import into PostgreSQL. If `orders-042.csv` is picked up by Worker A, Worker B must know it is already owned; if A dies after committing 70% of the data, B must recover safely instead of importing duplicates or falsely marking the file complete.

## 2. What Is a Process Indicator?

A **process indicator** records whether a unit of work is **unprocessed, in progress, or processed**. At the file level, that unit must be **a logical file version**, never just a mutable path whose contents can change.

Common implementations:

| Form | Example | Strengths | Limitations |
| --- | --- | --- | --- |
| **Marker file (sidecar)** | `file.csv.ready`, `file.csv.processing`, `file.csv.done` | Intuitive, easy shell/legacy integration | Races, stale markers, no shared transaction with DB |
| **Directory/state move** | `ready/file.csv → processing/file.csv → archive/file.csv` | Easy to inspect; can use atomic rename | Cross-filesystem issues, stale owners, reveals nothing about DB commit |
| **Database manifest** | `file_ingestion` row with `state=PROCESSING` | Atomic query/CAS/claim, auditable, shared across JVMs | Requires healthy DB; state diverges from business commit if separate resources |
| **Object metadata/tag** | `status=processed`, object version | Useful on cloud object stores | Tag/metadata updates are not atomic CAS/transactions with a DB by default |
| **`JobRepository`** | `JobExecution`, `StepExecution`, `ExecutionContext` | Framework tracks steps, checkpoints, restarts | Not a full status catalog of all inbox files on its own |

**An indicator is not the sole source of truth for everything.** When business output lives in a DB and files live on NFS/S3, the optimal truth model combines **indicator + transactions/checkpoints + input snapshot + business reconciliation**.

## 3. Differences Between Indicators, Locks, and Completion

| Tool | Question answered | What must NOT be inferred |
| --- | --- | --- |
| `state=READY` | Is the file eligible to be picked up per policy? | That no process started if claiming is non-atomic |
| `state=PROCESSING` | Is an owner recorded as holding/processing the file? | That the process is definitely alive with unbounded authority |
| `state=PROCESSED` | Has the file met defined processing criteria? | That every external event/API ran exactly once |
| `state=FAILED` | Did the current attempt fail? | That all previously committed chunks rolled back |
| `FileLock` | Is a process holding an OS lock? | That the file was processed or DB committed |
| `ATOMIC_MOVE` | Did the filename transition atomically where FS supports it? | A shared commit boundary with `JobRepository` |
| `leaseEpoch` | Which ownership generation is newer? | That stale workers cannot write if the sink ignores epochs |
| `BatchStatus.COMPLETED` | Did the framework finish execution per flow? | That all business keys are reconciled |

Subtlety: a file can show **PROCESSING** in the manifest after the worker died; or **business output can be complete** while the manifest still shows **PROCESSING** because the worker died before updating it. That is not necessarily data corruption—it is a **cross-resource gap** that recovery protocols must resolve.

## 4. Two Indicator Levels: File vs. Record

In the Spring Batch ecosystem, the term *process indicator* is sometimes used for **per-record processing flags** in a database, such as `processed_flag` or `status` on a source table. This lesson focuses on **file-level indicators**, though you should understand the distinction:

~~~text
File indicator:
  file-42.csv  PROCESSING

Record indicators inside the file:
  record-001  COMMITTED
  record-002  COMMITTED
  record-003  BAD_RECORD
  record-004  PENDING
~~~

**File `PROCESSING`** does not tell you exactly how many records committed. **File `PROCESSED`** must result from **verifying the entire record set** per policy: valid outputs + valid filtered records + approved quarantined records, or another explicitly defined outcome set.

When a file holds millions of records, a file-level indicator typically pairs with **Spring Batch reader checkpoints**, **unique keys at the sink**, and optionally a **record-level ledger** if business rules demand it. Do not generate millions of per-record flags merely to replace reader checkpoints when unnecessary.

## 5. Defining the State Machine of a Logical File

An illustrative set of states:

~~~mermaid
stateDiagram-v2
    [*] --> DISCOVERED
    DISCOVERED --> READY: producer sealed and validated
    READY --> PROCESSING: atomic claim
    PROCESSING --> VERIFYING: all worker chunks finished
    VERIFYING --> PROCESSED: coverage and business validation OK
    PROCESSING --> FAILED: non-retryable failure
    VERIFYING --> FAILED: validation mismatch
    PROCESSING --> RETRYABLE: recoverable failure
    RETRYABLE --> PROCESSING: new claim / epoch
    FAILED --> QUARANTINED: manual review
    QUARANTINED --> READY: approved correction/new version
    PROCESSED --> ARCHIVED: move/retention completed
~~~

This is an **application state machine**, not a built-in Spring Batch enum or automatic mechanism.

| State | Minimum contract | Who may transition? |
| --- | --- | --- |
| `DISCOVERED` | Metadata/file seen; producer might still be writing | Ingestion coordinator |
| `READY` | Immutable source published with identity/version | Producer/ingestion service after verification |
| `PROCESSING` | Owner/lease claimed; chunks may commit | Authorized worker |
| `VERIFYING` | Processing ended; undergoing reconciliation | Authorized worker/coordinator |
| `PROCESSED` | Entire file satisfies output, skip, and coverage policy | Verifier/coordinator |
| `RETRYABLE` | Can be retried against same snapshot without losing correctness | Recovery coordinator |
| `FAILED` | Must not be treated as complete; needs investigation | Worker/coordinator |
| `QUARANTINED` | Isolated due to integrity/security/schema issues | Authorized operator/workflow |
| `ARCHIVED` | File archived and target verified | Archive coordinator |

**Never mark `PROCESSED` merely when the reader hits EOF**. EOF can occur before the final chunk commits, before the worker replies to the manager, before skip policy evaluation, or before report validation passes.

## 6. File Identity Must Be Immutable and Distinguishable

For example, two same-named files can arrive from a producer on consecutive days:

~~~text
2026-11-26 /tenant-a/orders.csv  sha256=aaa...
2026-11-27 /tenant-a/orders.csv  sha256=bbb...
~~~

If the indicator keys only on `orders.csv`, yesterday's `PROCESSED` status can cause the system to **skip today's file**. Likewise, two tenants may submit files with identical names.

Model it explicitly:

~~~json
{
  "fileId": "tenant-a/2026-11-26/orders-v3",
  "batchKey": "daily-orders-2026-11-26",
  "tenantId": "tenant-a",
  "sourceUri": "file:///data/ready/tenant-a/orders.csv",
  "sourceVersion": "sha256:4df5...91ac",
  "expectedLogicalRecords": 25000,
  "schemaVersion": "orders-v3"
}
~~~

This is an **application metadata envelope**. On object stores, include object version/generation (and checksum where needed), never assuming ETag always equals content SHA-256. In CSVs with multiline quoted fields, `expectedLogicalRecords` differs from physical line count.

**Rule:** a given `fileId` must reference **one immutable source version** by contract. If bytes change, assign a new `sourceVersion`/`fileId` or correction batch—never mutate silently after a `StepExecution` has checkpointed.

## 7. Marker Files: Simplest Approach, Easy to Get Wrong

A legacy system might use sidecars:

~~~text
inbox/orders-42.csv
inbox/orders-42.csv.ready
inbox/orders-42.csv.processing
inbox/orders-42.csv.done
inbox/orders-42.csv.failed
~~~

Not all markers coexist at once. You need an **explicit protocol for existence and state transitions**:

- `.ready`: producer closed the file and checksum/manifest can be verified; consumers may now claim it.
- `.processing`: a worker is holding/processing the file under the claim protocol.
- `.done`: the file satisfied **completed business processing**, not merely "finished reading."
- `.failed`: processing did not succeed; carries reason and owner/attempt for investigation.

**Two critical pitfalls:**

1. Checking `Files.exists(processingMarker)` then creating the file **is not atomic**; two workers can both see the marker absent.
2. `.processing` existing after a worker crash **does not prove the worker is still alive**. Blindly deleting by file age can create two owners when an old worker merely stalled.

### Minimal Example Claiming with `CREATE_NEW`

~~~java
Path marker = Path.of("/data/markers/orders-42.processing");
try {
    Files.createFile(marker); // Atomic create if supported by the filesystem provider.
    // Acquiring the marker does not mean the business file has finished processing.
} catch (FileAlreadyExistsException alreadyClaimed) {
    // Another worker already created the marker, or a stale marker requires recovery.
}
~~~

`Files.createFile` performs an **atomic check-and-create per API/provider**, which is better than `if (!Files.exists(...)) Files.createFile(...)`. Yet `CREATE_NEW` provides **no automatic lease, fencing, or recovery**, and its semantics must not be assumed across all remote FSs/object stores. If a process dies, the marker remains and blocks the file indefinitely.

## 8. `.done` Markers Must Be Published as Complete Artifacts

If a `.done` sidecar holds status, checksum, record count, and version, **never write directly to the `.done` filename** where downstream could read a half-written file.

~~~text
orders-42.done.tmp.attempt-17
   -> write complete JSON
   -> close/verify
   -> Files.move(temp, orders-42.done, ATOMIC_MOVE)
~~~

Illustrative JSON payload:

~~~json
{
  "fileId": "tenant-a/orders-42-v1",
  "sourceVersion": "sha256:4df5...91ac",
  "batchKey": "daily-orders-2026-11-26",
  "outcome": "PROCESSED",
  "processedRecords": 24997,
  "quarantinedRecords": 3,
  "verified": true
}
~~~

**Note:** `ATOMIC_MOVE` only provides atomic visibility on filesystems that support it; **when the target already exists, replace/fail behavior is provider-dependent** and lacks automatic no-clobber/CAS. If two concurrent attempts could publish the same `.done`, enforce a **single owner/publisher**, per-version targets, and content verification. Nor is there a shared transaction between `.done` files and database business outputs.

## 9. Before Using Markers, Decide the Source of Truth

For a single batch script on a local filesystem where manual reprocessing is acceptable, sidecar markers may be simple enough. With multiple JVMs/pods, leases/restarts, and reconciliation requirements, a **database manifest** is usually far easier to govern.

| Requirement | Choose marker files | Choose DB manifest |
| --- | --- | --- |
| Single process, small local folder | May be reasonable | May be unnecessary overhead |
| Multiple processes on same host | Only if create/lock/recovery protocol is tested | Usually easier to manage |
| Multiple managers/pods | Never rely on bare marker existence | Shared CAS claims, leases/epochs |
| Files on NFS/SMB/CSI | Must test create/rename/lock semantics | DB claims + stable file identity |
| S3/Blob | Never use Java `FileLock` as POSIX | Versioned objects + manifest or conditional requests |
| Need SLA/reconciliation queries | Must scan and parse many markers | Indexed queries, status auditing |
| Need strong stale-worker protection | Markers have no built-in fencing | Manifest combined with sink fencing |

Never maintain **two independent sources of truth** (`.done` and database state) without a reconciliation protocol. You can keep the DB authoritative and emit markers as a **projection** for legacy consumers; if projection updates lag, the system must repair/reconcile rather than assuming one resource always matches the other.

## 10. PostgreSQL Schema for a Process Indicator

An illustrative table supporting file identity, ownership, and operations:

~~~sql
CREATE TABLE file_processing (
    file_id          VARCHAR(180) PRIMARY KEY,
    batch_key        VARCHAR(120) NOT NULL,
    tenant_id        VARCHAR(120),
    source_uri       VARCHAR(600) NOT NULL,
    source_version   VARCHAR(160) NOT NULL,
    expected_records BIGINT NOT NULL CHECK (expected_records >= 0),
    state            VARCHAR(24) NOT NULL
                     CHECK (state IN (
                         'DISCOVERED','READY','PROCESSING','VERIFYING',
                         'PROCESSED','RETRYABLE','FAILED',
                         'QUARANTINED','ARCHIVED')),
    claimed_by       VARCHAR(180),
    lease_epoch      BIGINT NOT NULL DEFAULT 0,
    lease_until      TIMESTAMPTZ,
    processed_count  BIGINT,
    skip_count       BIGINT,
    output_hash      VARCHAR(128),
    last_error_code  VARCHAR(100),
    processed_at     TIMESTAMPTZ,
    archived_at      TIMESTAMPTZ,
    UNIQUE (batch_key, tenant_id, source_uri, source_version)
);

CREATE INDEX idx_file_processing_claim
    ON file_processing (state, lease_until, file_id);

CREATE INDEX idx_file_processing_batch
    ON file_processing (batch_key, state);
~~~

**Data caveat:** `tenant_id` in the unique key is nullable; PostgreSQL treats multiple `NULL` values as distinct in unique constraints by default. If you need duplicate prevention when tenant is absent, enforce a **validated non-null tenant scope** or a unique index/`NULLS NOT DISTINCT` appropriate to your DB version and business contract—never blindly trust unique constraints over nullable columns.

This schema is an **example contract**, not auto-generated by Spring Batch. `processed_count` and `skip_count` are supporting evidence, **not sufficient** to prove every business key is right. For high-volume workloads, add a separate audit event table recording every claim/transition instead of overwriting history in a single row.

## 11. Claiming a File Must Be Atomic

**Broken under concurrency:**

~~~text
Worker A: SELECT state = READY
Worker B: SELECT state = READY
Worker A: UPDATE state = PROCESSING
Worker B: UPDATE state = PROCESSING
Both workers believe they hold ownership.
~~~

Replace it with an **atomic database compare-and-set (CAS)**:

~~~sql
UPDATE file_processing
SET state = 'PROCESSING',
    claimed_by = :workerId,
    lease_epoch = lease_epoch + 1,
    lease_until = CURRENT_TIMESTAMP + INTERVAL '120 seconds'
WHERE file_id = :fileId
  AND state IN ('READY', 'RETRYABLE')
RETURNING file_id, batch_key, source_uri,
          source_version, expected_records,
          lease_epoch, lease_until;
~~~

When two workers race for one `READY` row, PostgreSQL serializes row locking and predicate evaluation; only **one valid transition from `READY` to `PROCESSING`** returns a row for that claim. A worker receiving zero rows from `RETURNING` must **not process the file**, nor treat it as already completed.

**Operational rules:**

- Only authorized components may move a file into `READY`/`RETRYABLE` after validating inputs.
- Workers use only claim metadata returned by the database; never substitute `sourceUri` or `sourceVersion` independently.
- `claimed_by` identifies a **specific attempt/owner**, not a static hostname reused across restarts.
- `lease_epoch` increments on every ownership transfer; it provides real fencing when the sink **actually validates** the token.
- Never launch a second worker just because a file stayed `PROCESSING` for over a minute; make an explicit recovery decision.

## 12. Discovering Work with `FOR UPDATE SKIP LOCKED`

With thousands of files, workers should not scan the whole directory and all race to claim `file-001`. The database can **hand out distinct `READY` rows** to workers:

~~~sql
WITH candidate AS (
    SELECT file_id
    FROM file_processing
    WHERE state IN ('READY', 'RETRYABLE')
    ORDER BY file_id
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
UPDATE file_processing AS f
SET state = 'PROCESSING',
    claimed_by = :workerId,
    lease_epoch = f.lease_epoch + 1,
    lease_until = CURRENT_TIMESTAMP + INTERVAL '120 seconds'
FROM candidate AS c
WHERE f.file_id = c.file_id
RETURNING f.file_id, f.source_uri, f.source_version,
          f.batch_key, f.lease_epoch;
~~~

`FOR UPDATE SKIP LOCKED` lets concurrent workers **skip already-locked rows** instead of blocking on the same file. This is a PostgreSQL queue-style work-claiming pattern, not a built-in Spring Batch reader API.

Run it inside a **short transaction**: claim and commit before starting long file processing. Never hold a DB transaction with `FOR UPDATE` open for hours while reading a huge CSV; that pins connections/locks and stalls other workers.

### Failures Right After Claiming

If the claim commits and the worker crashes **before opening the file**, the manifest sits in `PROCESSING` with an aging `lease_until`. The recovery coordinator must check liveness/worker ownership or enforce **fencing** before returning the file to `RETRYABLE`/issuing a new epoch. Never delete manifest rows to "let it scan again."

## 13. Heartbeat and Lease: Time-Bounded Authority

A worker processing a 50 GiB file can take hours. A 120-second lease works only if the worker **renews it periodically**, detects ownership loss, and stops unprotected writes.

~~~sql
UPDATE file_processing
SET lease_until = CURRENT_TIMESTAMP + INTERVAL '120 seconds'
WHERE file_id = :fileId
  AND state = 'PROCESSING'
  AND claimed_by = :workerId
  AND lease_epoch = :epoch
  AND lease_until >= CURRENT_TIMESTAMP;
~~~

If the update affects **0 rows**, the worker can no longer prove ownership: the lease may have expired, state transitioned, or epoch advanced. It must **halt writes per protocol**—never keep running and arbitrarily mark `PROCESSED`.

### Why Lease Expiry Does Not Prove the Old Worker Is Dead

~~~text
T0: Worker A claims file-42, epoch = 7.
T1: Worker A processes and commits 20 chunks.
T2: A enters a 4-minute GC pause or temporarily loses coordinator connectivity.
T3: A's lease expires.
T4: Worker B is granted new authority, epoch = 8.
T5: A recovers, still holding buffered data and a DB connection.
T6: If the sink lacks fencing, both A and B can write.
~~~

**Never rely on a background heartbeat thread alone for data correctness.** When A pauses or drops connectivity, heartbeats fail while its business thread can keep writing unless writes check authority; a lease is a **coordinator-worker contract** that requires **fencing at the write-accepting resource** to be strong.

## 14. Fencing Tokens: Blocking Old Workers After Ownership Changes

`lease_epoch` is a **monotonically increasing fencing token**: epoch 8 supersedes epoch 7 for **the same `fileId`**. Yet storing a token in the manifest is insufficient. Every operation that must block stale workers must be checked by the sink.

~~~mermaid
sequenceDiagram
    participant A as Worker A epoch=7
    participant M as Manifest DB
    participant B as Worker B epoch=8
    participant O as Business sink
    A->>M: claim epoch 7
    Note over A: pause / network loss
    B->>M: recovery claim epoch 8
    B->>O: write authorized epoch 8
    A->>O: stale write epoch 7
    O-->>A: REJECT / transaction rollback
~~~

**A straightforward approach when manifest and output share the same PostgreSQL database:** every chunk write transaction locks the manifest row and verifies owner/epoch **within the same transaction** before writing outputs.

~~~sql
BEGIN;

SELECT state, claimed_by, lease_epoch, lease_until
FROM file_processing
WHERE file_id = :fileId
FOR UPDATE;

-- Within the same application transaction:
-- VERIFY state='PROCESSING'
--    AND claimed_by=:workerId
--    AND lease_epoch=:epoch
--    AND lease_until >= CURRENT_TIMESTAMP
-- If invalid: ROLLBACK/throw; DO NOT write business data.

-- Write the chunk's business effects within the same transaction.

COMMIT;
~~~

A Worker B bumping the epoch must `UPDATE` that same row and wait for any active write transaction holding the row lock to finish. In its **next transaction**, Worker A sees the newer authority and must stop. Keep chunks short, and manage lock ordering and timeouts so the manifest row does not become a long-lived bottleneck.

**Limitation:** if the business sink lives in another DB, API, or output file, a PostgreSQL row lock on the manifest **does not directly block writes to that external resource**. The sink itself must check epochs, or use a serialized publisher/coordinator, immutable versioned outputs, and idempotency. Fencing does not replace business deduplication.

## 15. When Should the Indicator Transition to `PROCESSED`?

Never rely solely on `reader.read() == null` or `processor.process()` succeeding to declare completion. Sound completion conditions for a file:

1. The worker held valid ownership for the exact `fileId/sourceVersion` throughout and when transitioning state.
2. The reader processed an **immutable** source never appended to or replaced across checkpoints.
3. **Every chunk transaction committed** or has a safely recovered outcome; zero chunks remain pending/unknown.
4. The corresponding `StepExecution` reached the expected completed state or equivalent orchestration proof.
5. Filtered/skipped records follow policy and audit rules; infrastructure errors were not mistakenly skipped.
6. Business output is reconciled **by key set and values**—not merely a `writeCount` counter.
7. No stale worker retains permission to modify the file's output after validation.
8. Transition to `PROCESSED` via CAS/transaction with owner/epoch and verified evidence.

Workflow:

~~~mermaid
flowchart TD
    A["Worker processing chunks"] --> B{"Worker StepExecution succeeded?"}
    B -- "No" --> F["FAILED / RETRYABLE, preserve commit evidence"]
    B -- "Yes" --> C["VERIFYING: reconcile input/output/filter/skip"]
    C --> D{"Full records, accurate data?"}
    D -- "No" --> F
    D -- "Yes" --> E["PROCESSED: owner/epoch CAS + durable evidence"]
    E --> G["Archive/publish per separate protocol"]
~~~

If business rules require **publishing only when the entire batch is complete**, `file.state=PROCESSED` means only that the individual file is complete; the batch still needs a **global publication barrier**.

## 16. SQL Transition from `VERIFYING` to `PROCESSED`

Only an authorized verifier/coordinator should write the final status:

~~~sql
UPDATE file_processing
SET state = 'PROCESSED',
    processed_count = :validatedOutputCount,
    skip_count = :approvedSkipCount,
    output_hash = :verifiedOutputHash,
    processed_at = CURRENT_TIMESTAMP,
    lease_until = NULL
WHERE file_id = :fileId
  AND state = 'VERIFYING'
  AND claimed_by = :ownerId
  AND lease_epoch = :epoch
RETURNING file_id, processed_at;
~~~

**A succeeding CAS is necessary, not sufficient.** Validation must complete cleanly and **writers must no longer be able to mutate output** before the transition runs. If validation checked output while another writer modified it between the check and the `UPDATE`, you have a race. Enforce proven **writer quiescence or locking/publication protocols**.

### Why Not Update `PROCESSED` Inside `ChunkListener.afterChunk`?

`afterChunk` runs after one chunk, **not after the whole file**. A 2,000,000-record file with chunk size 200 has ten thousand chunks; the first chunk succeeding does not mean the file is finished.

`ItemReadListener.afterRead` and `ItemWriteListener.afterWrite` are even easier to misuse because they fire mid-item or mid-chunk before the step can prove overall completion. Place completion updates in a **post-step/flow validation step** or coordinator driven by Spring Batch metadata rather than updating indicators from arbitrary listeners.

## 17. Spring Batch 5.x: `@StepScope` Readers and `ExecutionContext`

In file partitioning, the manager creates one `ExecutionContext` per file (or file group). The worker step instantiates an isolated reader for its assigned file.

~~~java
record FileWork(String fileId, String sourceUri, String sourceVersion) {}

final class FileManifestPartitioner implements Partitioner {
    private final List<FileWork> files;

    FileManifestPartitioner(List<FileWork> immutableSnapshot) {
        this.files = List.copyOf(immutableSnapshot);
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        Map<String, ExecutionContext> parts = new LinkedHashMap<>();
        for (FileWork file : files.stream()
                .sorted(Comparator.comparing(FileWork::fileId))
                .toList()) {
            ExecutionContext ctx = new ExecutionContext();
            ctx.putString("fileId", file.fileId());
            ctx.putString("sourceUri", file.sourceUri());
            ctx.putString("sourceVersion", file.sourceVersion());
            parts.put("file-" + file.fileId(), ctx);
        }
        return parts;
    }
}
~~~

**Limitation of this example:** one `StepExecution` per **file**, not bounded to `gridSize` partitions. With 50,000 files, 50,000 `StepExecution` rows add `JobRepository` overhead; consider grouping files into a stable number of partitions or using a manifest claim loop. File IDs must be normalized so partition names stay stable and collision-free.

### `@StepScope` Reader

~~~java
@Bean
@StepScope
FlatFileItemReader<OrderInput> fileReader(
        @Value("#{stepExecutionContext['fileId']}") String fileId,
        @Value("#{stepExecutionContext['sourceUri']}") String sourceUri,
        @Value("#{stepExecutionContext['sourceVersion']}") String version) {

    Path file = Path.of(URI.create(sourceUri));
    // Validate fileId/version/checksum against immutable manifest.
    return new FlatFileItemReaderBuilder<OrderInput>()
            .name("fileReader-" + fileId)
            .resource(new FileSystemResource(file))
            .linesToSkip(1)
            .lineMapper(orderLineMapper())  // Bean provided by the application.
            .saveState(true)
            .build();
}

@Bean
Step importFileWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager businessTx,
        ItemReader<OrderInput> fileReader,
        ItemProcessor<OrderInput, OrderOutput> processor,
        ItemWriter<OrderOutput> writer) {
    return new StepBuilder("importFileWorkerStep", jobRepository)
            .<OrderInput, OrderOutput>chunk(200, businessTx)
            .reader(fileReader)
            .processor(processor)
            .writer(writer)
            .build();
}
~~~

This is a **skeleton** requiring `OrderInput`/`OrderOutput`/`orderLineMapper`, datasource/`JobRepository`, imports, Job flow, and ownership wiring from the application. `@StepScope` creates one reader per `StepExecution`—it is **not** a distributed lock. If the same file is mistakenly assigned to two `StepExecution` instances, step scope happily creates **two readers**; you still need manifest claims/unique partitions.

**Reader checkpoints** in `ExecutionContext` track read position/`ItemStream` state for restarts per the Spring Batch contract, whereas the process indicator tracks **the whole file**. They operate at different granularities; `saveState(true)` cannot salvage a restart if source contents mutated or changed order.

## 18. `JobRepository` and the Process Indicator Do Not Share One Transaction

Spring Batch manages `JobInstance`, `JobExecution`, `StepExecution`, counters, and `ExecutionContext` in `JobRepository`. The business output DB and `file_processing` table may or may not share a database with metadata.

~~~mermaid
sequenceDiagram
    participant W as Worker
    participant B as Business DB
    participant J as JobRepository
    participant M as Process indicator
    W->>M: Claim file PROCESSING
    M-->>W: Owner/epoch
    W->>B: Chunk 1 COMMIT
    W->>B: Chunk 2 COMMIT
    W->>J: Batch checkpoint and state
    W->>B: Final chunk COMMIT
    W->>J: StepExecution COMPLETED
    W->>M: VERIFYING -> PROCESSED
~~~

This diagram is a **logical model**. In a given setup, `JobRepository` may share some transactions with the business writer when configured on the same resource/transaction manager, yet **never assume** all metadata updates, chunk commits, and process indicator transitions form one job-wide ACID transaction.

### Distinguishing Statuses

| Observation | What you can conclude | What you must NOT conclude |
| --- | --- | --- |
| `JobExecution FAILED` | Orchestration flow failed | All earlier chunks rolled back |
| Worker `StepExecution COMPLETED` | Step finished per framework | All inputs/outputs reconciled in business terms |
| `file_processing.PROCESSING` | A claim is recorded | Owner is definitely still alive |
| `file_processing.PROCESSED` | Application protocol marked file complete | External broker/API ran exactly once |
| `archive/*.csv` exists | An artifact exists at destination | Business processing of that file succeeded |

Never manually edit `BATCH_STEP_EXECUTION` to `COMPLETED` to "match" an apparently done process indicator. Run a recovery/reconciliation step or operational procedure grounded in actual state.

## 19. Preventing Duplicates When the Indicator Lags Behind a Commit

Dangerous scenario:

~~~text
T0: file-42 PROCESSING, worker A epoch 7
T1: chunks 1..20 COMMIT to PostgreSQL
T2: worker A crashes before updating VERIFYING/PROCESSED
T3: Recovery worker B takes over the same file/version
T4: B may re-read part or all of the file
~~~

**The fix is not simply "if PROCESSING, skip forever."** Preserve correctness across partial runs and replays:

1. **Immutable input snapshot** with fixed `fileId`/version and partition mapping.
2. **Chunk checkpoints** tied to the `JobInstance` when feasible, designed to tolerate metadata lagging behind the business DB.
3. **Writer idempotent by business operation**, never keyed only on `leaseEpoch` or hostname.
4. **Fencing** so old workers cannot keep writing after B acquires ownership.
5. **Business reconciliation** before marking `PROCESSED`, never just counting executed chunks.

PostgreSQL example:

~~~sql
CREATE TABLE imported_order (
    batch_key    VARCHAR(120) NOT NULL,
    order_id     BIGINT NOT NULL,
    source_file  VARCHAR(180) NOT NULL,
    source_hash  VARCHAR(128) NOT NULL,
    net_amount   NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (batch_key, order_id)
);

INSERT INTO imported_order(
    batch_key, order_id, source_file, source_hash, net_amount)
VALUES (
    :batchKey, :orderId, :fileId, :sourceHash, :netAmount)
ON CONFLICT (batch_key, order_id) DO NOTHING;
~~~

The primary key prevents **two rows** for one order within a batch, yet `DO NOTHING` can mask a new record with a **different amount or source hash**. Production code must verify existing data matches expectations or **fail/alert** on conflicting payloads. For balance credit/debit operations, record a ledger `operationId` and update the balance in **the same transaction**; an unguarded atomic increment can still apply twice on replay.

## 20. When to Use the Process Indicator Pattern at the Record Level?

When the job source is a **database table** rather than files, a `process_indicator`/`processed` column on each row lets workers claim, process, and mark rows complete. There are similarities:

~~~sql
CREATE TABLE staged_record (
    batch_key       VARCHAR(120) NOT NULL,
    record_id       BIGINT NOT NULL,
    processing_state VARCHAR(20) NOT NULL
                     CHECK (processing_state IN (
                         'READY','PROCESSING','PROCESSED','FAILED')),
    PRIMARY KEY (batch_key, record_id)
);
~~~

A row-level Process Indicator Pattern can reduce reliance on read-position checkpoints **if the reader consistently queries unprocessed rows and state updates atomically with proper claims**. Still, unlocked `SELECT WHERE processed=false` followed by `UPDATE` has races; mutable sources and transaction boundaries remain critical.

With **file inputs**, a single `PROCESSED` manifest column cannot tell you which lines were written. File-level indicators require **checkpoints or a per-record ledger** for partial recovery. When designing, identify the **actual unit of replay**: whole file, chunk, range, or individual record.

## 21. Java Code: Claiming a File with `NamedParameterJdbcTemplate`

Example using Java 17+, Spring JDBC, and PostgreSQL. This is an **application adapter**, not a built-in Spring Batch API:

~~~java
record ClaimedFile(
        String fileId,
        String batchKey,
        String sourceUri,
        String sourceVersion,
        long epoch) {}

final class FileClaimRepository {
    private final NamedParameterJdbcTemplate jdbc;

    FileClaimRepository(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    Optional<ClaimedFile> claim(String fileId, String workerId) {
        String sql = """
                UPDATE file_processing
                SET state = 'PROCESSING',
                    claimed_by = :worker,
                    lease_epoch = lease_epoch + 1,
                    lease_until = CURRENT_TIMESTAMP + INTERVAL '120 seconds'
                WHERE file_id = :id
                  AND state IN ('READY','RETRYABLE')
                RETURNING file_id, batch_key, source_uri,
                          source_version, lease_epoch
                """;

        MapSqlParameterSource params = new MapSqlParameterSource()
                .addValue("id", fileId)
                .addValue("worker", workerId);

        List<ClaimedFile> candidates = jdbc.query(
                sql, params, (rs, index) -> new ClaimedFile(
                        rs.getString("file_id"),
                        rs.getString("batch_key"),
                        rs.getString("source_uri"),
                        rs.getString("source_version"),
                        rs.getLong("lease_epoch")));

        return candidates.stream().findFirst();
    }
}
~~~

**Notes:**

- `Optional.empty()` means **claim failed**, not that the file is already `PROCESSED`.
- `workerId` must uniquely identify the attempt/caller, never reusing identical static IDs across live instances.
- Uses parameterized SQL—never concatenate `fileId` into SQL strings.
- Keep the claim transaction **short**; start long processing only after the claim commits.
- Winning a claim never replaces **source checksum/version validation**.

In production with schedulers and leases, this adapter also needs heartbeats, CAS transitions, failure handling, metrics, and DB permissions. Never deploy this snippet alone and claim full failover readiness.

## 22. Handling Multi-Step Progress: Reader EOF ≠ `PROCESSING` Finished

In a 10-million-record file, the reader may hit EOF while several chunks are still awaiting DB commits or side effects. Safe workflow:

~~~text
Worker CLAIM PROCESSING
  - open exact immutable file version
  - read + process + write in chunks
  - every chunk has an explicit commit outcome or recovery
  - Spring Batch worker step finishes per contract
  - verify input/output/skip/filter

Coordinator/Verifier:
  PROCESSING -> VERIFYING
  VERIFYING -> PROCESSED (owner/epoch CAS)
~~~

Never use file size, final byte offset, `reader.read() == null`, or `StepContribution.writeCount` alone to mark `PROCESSED`. A file may legitimately filter/skip records so `writeCount` does not equal expected input count; conversely, matching counts can hide **duplicate keys cancelling out missing keys**.

### When `StepExecution` Succeeds but File Status Has Not Changed

A worker may finish the step and commit metadata, then lose connectivity to the manifest DB before updating `PROCESSED`. The recovery coordinator should recognize the **verified outcome** and **complete the status transition** if owner/epoch and source version are still valid—no need to re-run the reader needlessly.

## 23. Producer Handoff and Immutable Inputs

A `READY` process indicator must mean more than "a path appeared."

~~~text
Producer writes: incoming/file-42.csv.part
  -> flush/close, verify format/size/checksum
  -> promote to immutable ready file/version or publish manifest
  -> update file_processing READY

Worker claims only from READY
  -> reads exact fileId/sourceVersion
~~~

If the producer appends data after `READY`, `FlatFileItemReader` checkpoints lose validity and workers reading at different times observe different record sets.

**Never use "file size unchanged for 2 seconds" to prove a producer is done.** Producers can pause I/O or flush intermittently. Prefer a **ready marker / immutable snapshot / versioned object** published by the producer per contract.

### Rules on Object Storage

On S3/Blob/GCS, one object key can point to different versions if overwritten. The file indicator must track the exact **version/generation ID**. "Object exists" is not enough to prove a reader opens the same bytes the producer verified. Object metadata/tag updates do not share transactions with business DBs or Spring Batch `JobRepository`.

## 24. Indicator Updates and Atomic Move/Archive Are Separate Steps

A pipeline may progress through:

~~~text
READY
  -> PROCESSING
  -> VERIFYING
  -> PROCESSED
  -> ARCHIVED
~~~

**`PROCESSED`**: file contents were processed and reconciled per policy. **`ARCHIVED`**: source artifact was moved/stored in the archive location per retention contract. If moving fails, a file can remain **`PROCESSED` but not yet `ARCHIVED`**; never blindly re-import a file because archiving failed.

~~~mermaid
sequenceDiagram
    participant W as Worker Step
    participant B as Business DB
    participant M as Manifest DB
    participant F as File System
    W->>B: Chunks COMMIT
    W->>M: VERIFYING
    W->>B: Reconcile output
    W->>M: PROCESSED
    W->>F: Atomic move ready -> archive (if supported)
    W->>M: ARCHIVED
    Note over W,M: Crash can happen between any operations
~~~

Note: this diagram depicts a **logical sequence**, not a shared transaction across DB and FS. If a worker dies after moving but before updating `ARCHIVED`, recovery must recognize **source missing, target exists, checksum/version matches**, then complete the status rather than re-importing.

**Never emit a `.done` marker solely because a file moved into the archive.** Another process might have moved it erroneously before outputs passed validation. Downstream must rely on an authoritative source of truth backed by verified evidence.

## 25. Indicators When Multiple Files Publish as One Batch

In a 4-file batch, you can encounter:

~~~text
file-A PROCESSED
file-B PROCESSED
file-C PROCESSED
file-D FAILED

=> Whole batch is NOT COMPLETE under the all-or-nothing contract.
~~~

File-level indicators handle **per-file** recovery, while downstream consistency across the whole batch needs a **global quality/publication gate**:

- File count in the manifest matches the **expected snapshot**—never just `COUNT(*) WHERE state='PROCESSED'`.
- Every expected file holds a valid final state and no active writer is still mutating outputs.
- Source records of every file reconcile against business outputs plus allowed filtered/quarantined records.
- No unresolved critical consistency/security errors remain.
- Batch-wide business totals, references, and rule versions validate cleanly.
- Only then does the batch manifest/pointer transition to `PUBLISHED` via controlled CAS/transaction.

**Per-file `.done` markers** do not create atomic visibility for an entire batch. If downstream scans `.done` files and builds reports right away, it may read a partial batch; query the **batch publication state** or a published immutable manifest version instead.

## 26. Per-File Skip/Retry Control and Dead-Lettering

In Spring Batch, a file can contain bad records while the step still finishes `COMPLETED` if errors are **skipped per policy**. Therefore `file.state=PROCESSED` should not mean **100% of input rows produced output rows** when business rules permit quarantine.

Example:

~~~text
Expected logical records = 25,000
Valid processed records  = 24,990
Approved filtered        = 5
Approved quarantined     = 5
Total coverage           = 25,000

If business rules allow 5 quarantined -> file can become PROCESSED
per policy; yet the batch may still be blocked by a quality gate.
~~~

If policy forbids skipping or skips exceed budget, set state to `FAILED`/`QUARANTINED` per verification outcome. Spring Batch's `skipLimit` is **per `StepExecution`**; if one file spans multiple worker steps, aggregate across them rather than reading one counter and assuming it reflects the whole file's budget.

**Never classify DB timeouts as bad records just to push a file to `PROCESSED` faster.** Infrastructure errors belong to retry/fail policies, while data-quality skips require reason codes and durable quarantine records.

## 27. File Status Alone Is Insufficient for Chunk-Level Recovery

Suppose a file has 40,000 records at chunk size 200; the worker commits 120 chunks and crashes.

~~~text
File indicator: PROCESSING
JobRepository: checkpoint may sit at chunk 120 or lag behind
Business DB: data for several chunks already committed
~~~

If restart re-reads from the beginning with an additive writer, results corrupt. If it skips the file because of a premature `PROCESSED` flag, data is lost. Combine:

1. Reader state in `ExecutionContext` paired with an immutable source snapshot.
2. Business unique keys / idempotent operation ledgers.
3. `StepExecution`/`JobExecution` metadata scoped to the right `JobInstance`.
4. File indicators as **scheduling units**, not checkpoint replacements.
5. Per-file reconciliation before final status transitions.

When checkpoints track CSV offsets, watch record separators, encodings, and input ordering; if the file is rewritten, the same offset points to different data. If the source snapshot is compromised, **fail/quarantine** rather than blindly resuming.

## 28. Where Do Indicators Live in Remote Partitioning vs. Remote Chunking?

| Aspect | Remote partitioning | Remote chunking |
| --- | --- | --- |
| Primary `ItemReader` | Typically on worker | Typically on manager |
| File identity | In worker `ExecutionContext`/manifest | In manager's reader/source manifest |
| Where file indicator updates | Worker/coordinator upon whole-file completion | Manager/coordinator once all chunk outcomes arrive |
| Risk when reply is lost | Worker committed, manager unaware | Worker chunk committed, reply lost |
| What never to do | Re-dispatch same partition while old owner may write | Mark file `PROCESSED` merely upon sending all chunks |

**Remote partitioning:** a worker `StepExecution` receives one or more files, processes them, and commits in chunks. A broker timeout does not prove the worker died; the coordinator must not assign a new owner without quiescence/fencing. File indicators in a shared DB give JVMs visibility into shared state, yet **do not act as a distributed lock** if claim `UPDATE`s are flawed.

**Remote chunking:** the manager reads the file and dispatches `ChunkRequest` messages to workers. Even after the manager hits EOF, chunks may still be in flight awaiting `ChunkResponse`. Mark a file `PROCESSED` only after **every chunk for that file returns a valid outcome**, business effects reconcile, and metadata aligns. A worker processing one random chunk should never flip the whole file's status.

## 29. Two Concurrent Managers: Process Indicators Must Be Global

Suppose a scheduler accidentally launches **JobExecution 845** and **JobExecution 846** for the same batch, both scanning `/ready`. If each manager keeps a private `HashMap<fileId,status>` or inspects only its own job's `StepExecution`s, both managers can build partitions containing the exact same file.

**Required:**

- A **shared catalog** of logical file identities (manifest DB or coordination store).
- File-level atomic claiming, **never keyed solely on `JobExecution` ID** when two jobs share the same source.
- Stable `batchKey`, tenant scope, and immutable `sourceVersion`.
- A duplicate-launch policy: fail, wait, or skip **only with verified processed proof**—never emit fake success.
- Worker ownership/lease/fencing on recovery; each process uses a distinct caller identity for claim attempts.
- Idempotent business writers to stay safe across legitimate replays.

**Reminder:** `synchronized`, `ConcurrentHashMap`, `@StepScope`, and local `FileLock` do not protect JVMs on different hosts; use coordination tested on your real topology.

## 30. Stale or Conflicting Marker Files

With sidecars, you might observe:

~~~text
orders-42.csv.ready      EXISTS
orders-42.csv.processing EXISTS
orders-42.csv.done       MISSING
~~~

Never immediately assume the worker is still running. Inspect **worker heartbeats/status**, **`JobRepository`**, **manifest owner**, **business DB**, and source version.

| Symptom | Possibilities | Safe action |
| --- | --- | --- |
| `.processing` lingers long | Worker died, paused, or stale sidecar lock | Check liveness/ownership; never delete blindly by age |
| `.done` exists, manifest `PROCESSING` | Marker published before DB update, or written in error | Verify marker payload + DB output; CAS reconcile |
| Manifest `PROCESSED`, `.done` missing | Projection marker unsent, filesystem error | **Idempotently** regenerate marker after verification |
| `.done` exists with wrong checksum | Different file version or corruption | Quarantine/alert; never mark success |
| Both `.failed` and `.done` exist | Different attempts or broken marker cleanup | Compare `fileId`/version/epoch and audit trail |
| Source file disappeared | Archived, failed move, or deleted | Check archive/backups; never fabricate empty inputs |

When markers are projections of the DB, **the designated source of truth** must win on conflict; repair projections carefully so you never overwrite a newer marker version.

## 31. Reconciling Per-File Records Before `PROCESSED`

Define a fixed input snapshot and an output set carrying business keys and source identities. Example:

~~~sql
CREATE TABLE file_source_record (
    batch_key      VARCHAR(120) NOT NULL,
    file_id        VARCHAR(180) NOT NULL,
    record_id      BIGINT NOT NULL,
    PRIMARY KEY (batch_key, file_id, record_id)
);

-- This example assumes imported_order has batch_key, order_id,
-- and source_file as in the idempotent writer section.
~~~

Check **inputs missing outputs**:

~~~sql
SELECT s.record_id
FROM file_source_record AS s
LEFT JOIN imported_order AS o
  ON o.batch_key = s.batch_key
 AND o.source_file = s.file_id
 AND o.order_id = s.record_id
WHERE s.batch_key = :batchKey
  AND s.file_id = :fileId
  AND o.order_id IS NULL;
~~~

Check **outputs not in the input file snapshot**:

~~~sql
SELECT o.order_id
FROM imported_order AS o
LEFT JOIN file_source_record AS s
  ON s.batch_key = o.batch_key
 AND s.file_id = o.source_file
 AND s.record_id = o.order_id
WHERE o.batch_key = :batchKey
  AND o.source_file = :fileId
  AND s.record_id IS NULL;
~~~

**Illustration limit:** this assumes `record_id` in the file maps 1:1 to `order_id` in the output; real schemas may vary. If business rules allow **filtering/quarantining**, reconciliation must account for those sets too, ensuring every input lands in **exactly one valid final state**. When one record fans out to multiple outputs, keys and checks must model that cardinality.

### Never Check Only `COUNT(*)`

25,000 input keys and 25,000 output rows do not prove the key sets match. One source record may be missing while another was written under the wrong file/tenant—the totals still tie. Combine **set differences, source version hashes, values/checksums, business totals, and ownership**.

**Record-level quarantine** must also be durable with reason codes. Never assume `skipCount` accounts for everything if the dead-letter store failed or listeners did not participate in chunk transactions.

## 32. Persisting Transition History for Evidence-Based Recovery

Storing only the latest state makes incidents hard to explain: a file might have been claimed 3 times, the first worker died after 800 chunks, the second hit a source mismatch, and the third succeeded. An event/audit table shows **who changed state and why**.

~~~sql
CREATE TABLE file_processing_event (
    event_id       VARCHAR(160) PRIMARY KEY,
    file_id        VARCHAR(180) NOT NULL,
    batch_key      VARCHAR(120) NOT NULL,
    owner_id       VARCHAR(180),
    lease_epoch    BIGINT,
    from_state     VARCHAR(24),
    to_state       VARCHAR(24) NOT NULL,
    reason_code    VARCHAR(100),
    observed_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_file_event_timeline
    ON file_processing_event(file_id, observed_at);
~~~

Persist **the state change and audit event in the same DB transaction**. If auditing publishes to a separate broker resource, use an outbox or reconciliation so ownership grants or completions are never lost during network blips. `event_id` can be a transition UUID if each transition truly commits once, though audit dedup/retry still needs a clear policy when update outcomes are uncertain.

**Audit trails do not replace authoritative state.** An event-stream consumer can lag; workers claiming files must still execute CAS against the authoritative state store.

## 33. Unit/Integration Testing Concurrent Claims

A worthwhile concurrency test starts two workers simultaneously, asserting against **atomic DB claims** rather than `Thread.sleep`:

~~~java
@Test
void onlyOneWorkerCanClaimReadyFile() throws Exception {
    // Arrange: file_processing(file_id='f42', state='READY')
    // against a real DB / Testcontainers PostgreSQL.
    CountDownLatch start = new CountDownLatch(1);
    ExecutorService executor = Executors.newFixedThreadPool(2);

    Callable<Boolean> a = () -> {
        start.await();
        return fileClaimRepository.claim("f42", "worker-A")
                .isPresent();
    };
    Callable<Boolean> b = () -> {
        start.await();
        return fileClaimRepository.claim("f42", "worker-B")
                .isPresent();
    };

    try {
        Future<Boolean> fa = executor.submit(a);
        Future<Boolean> fb = executor.submit(b);
        start.countDown();

        int winners = (fa.get(15, TimeUnit.SECONDS) ? 1 : 0)
                    + (fb.get(15, TimeUnit.SECONDS) ? 1 : 0);
        assertEquals(1, winners);
    } finally {
        start.countDown();
        executor.shutdownNow();
    }
}
~~~

This is a JUnit 5 / Java 17 example requiring `fileClaimRepository` and a DB fixture from the test setup. Also assert **`state=PROCESSING`, `epoch` incremented by exactly 1, `claimed_by` set to the winner**, and zero business writes from the loser. PostgreSQL Testcontainers tests row locking and `UPDATE RETURNING` far more faithfully than H2 when targeting PostgreSQL in production.

### `CREATE_NEW` Marker Tests Are Insufficient for Restarts

Testing two processes calling `Files.createFile(processingMarker)` yields one winner, yet killing that winner leaves the marker behind. That proves **marker existence does not equal a live worker** and recovery is mandatory. Local filesystem tests do not substitute for testing on NFS/SMB/CSI when production uses those storage types.

## 34. Failure Injection: Commit-to-Indicator Gaps

| Scenario | Injection point | Outcome to verify |
| --- | --- | --- |
| A. Crash before claim | Worker has not left `READY` | File remains claimable |
| B. Crash after claim, before read | Manifest `PROCESSING`, no output | Safe lease/owner recovery |
| C. Crash mid-chunks | Some chunks committed | Restart/replay produces zero duplicate business effects |
| D. Business DB committed, indicator update fails | Output complete, manifest `PROCESSING`/`VERIFYING` | Reconcile then transition; no blind re-import |
| E. Premature `PROCESSED` indicator | Chunks still pending | Test catches it and blocks publication |
| F. Source file content mutated | Checksum/version changed | Fails/quarantines; never resumes old checkpoint |
| G. Two workers race to claim | Concurrent SQL | Single owner; loser writes nothing |
| H. Lease expires while owner A pauses | B claims new epoch | Stale A cannot commit after resuming |
| I. Broker reply lost | Worker committed, manager unaware | Correlation/restart + business dedup |
| J. `.done` marker published, DB update fails | `.done` present, DB state stale | Reconcile and repair projection/manifest |
| K. Partial marker written | Killed before atomic rename | Downstream never sees fake complete `.done` |
| L. Archive move done, manifest not `ARCHIVED` | Source missing / target exists | Verify target then CAS; no re-import |
| M. Quarantine DB failure | Skip triggered but evidence unsaved | Step fails/rolls back per contract; no fake `PROCESSED` |
| N. Global quality gate fails | File steps `COMPLETED` | Batch remains un-`PUBLISHED` |

Create test pauses using **hooks after actual transaction commits**, `CountDownLatch` (same JVM), or inter-process handshakes; `writer.write()` returning **does not** prove a commit succeeded.

### Probe Before Updating `PROCESSED`

~~~java
final class CompletionProbe {
    final CountDownLatch businessCommitConfirmed =
            new CountDownLatch(1);
    final CountDownLatch allowIndicatorUpdate =
            new CountDownLatch(1);

    void afterVerifiedCommitBeforeIndicator()
            throws InterruptedException {
        businessCommitConfirmed.countDown();
        if (!allowIndicatorUpdate.await(15, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Test timed out");
        }
    }
}
~~~

The test runner awaits `businessCommitConfirmed`, inspects DB output in a separate transaction, and then kills the worker or fails the manifest update. After restart, assert **exact business keys** and the final indicator—not merely `BatchStatus.COMPLETED`. Always release latches in `finally` when the test does not kill the real process.

## 35. Testing Two Real JVMs/Managers

For distributed workloads, two threads in one JVM do not prove manifest/global indicators work. An integration test should:

1. Prepare an immutable file version, PostgreSQL manifest/`JobRepository`/business DB, and a broker if used by the architecture.
2. Start **two worker/manager JVMs** with identical `batchKey` and `fileId` against shared storage.
3. Release both simultaneously via an external barrier or test coordinator.
4. Assert **one claim wins** and the losing worker never invokes the business writer.
5. Have Worker A commit several chunks, then kill A before the final process indicator update.
6. Recover `JobInstance`/ownership per protocol; verify idempotent records and final status.
7. Force A to disconnect just long enough for lease expiry while B receives a higher epoch; restore A and verify **the sink rejects stale-epoch writes**.
8. With remote messaging, inject duplicate/late replies or broker redeliveries; file status must never update twice or flip the wrong file.
9. Verify `.done` marker projections and archive paths if used.

**A same-JVM `DirectChannel` test does not simulate real broker ACKs, durability, or redelivery**. If production uses RabbitMQ/Kafka/JMS or NFS, test against that transport/storage rather than extrapolating from mocks.

### Passing Criteria Matter More Than Retry Counts

Never assume brokers redeliver at most **once**. What is mandatory is that **across any number of policy-allowed replays**, final business effects and process indicators stay consistent. Good tests intentionally inject duplicate requests and ambiguous commit outcomes.

## 36. Performance: Large File Counts and Manifest Overhead

With 50,000 files, creating a `StepExecution` per file, a manifest row, audit events, and periodic heartbeats carries measurable cost. Common symptoms:

- `JobRepository` flooded with `StepExecution` and `ExecutionContext` updates.
- Manifest DB CPU rising as thousands of workers poll the same `READY` rows.
- `FOR UPDATE SKIP LOCKED` improves distribution, yet queries/indexes/transactions still add overhead.
- Overly frequent lease heartbeats drive write IOPS and lock contention.
- File size skew leaves workers idle while one giant file grinds on.
- Sidecar marker files inflate directory entries and metadata I/O on NFS.
- Full checksums on thousands of huge files consume I/O; trust producer-provided version/checksum proof according to SLA.

| Organization | Best suited when | Trade-offs |
| --- | --- | --- |
| One `StepExecution` / file | Hundreds to a few thousand medium files | Clear restarts, high metadata volume |
| One partition / file group | Huge numbers of tiny files | Fewer `StepExecution`s, trickier per-file checkpoints/indicators |
| Dynamic manifest claim loop | Continuous arrivals, flexible worker pulling | Requires clear ownership/lease/recovery |
| Pre-shard large files | A few massive files | Requires record-boundary indexing and source snapshots |
| Remote partitioning | Workers read files/regions themselves | Coordinator/network/`JobRepository` complexity |
| Remote chunking | Manager reads files, workers process/write | Chunk request/reply, broker, replay semantics |

**Measure the right metrics:** not just `records/second`, but **latency from `READY` to `PROCESSED`/`PUBLISHED`**, stuck file count, DB commit latency, indicator contention, retry overhead, and recovery time after worker crashes.

## 37. Monitoring and Alerting

| Metric | Operational question | Warning sign |
| --- | --- | --- |
| `files_ready_total` | What is the eligible backlog? | Continuously growing relative to ingestion SLA |
| `files_processing_total` | How many files currently have owners? | Exceeds concurrency budget or stays stuck |
| `files_processing_oldest_age` | How long has the oldest file been `PROCESSING`? | Exceeds threshold for its file size |
| `lease_renew_failure_total` | Are workers losing ownership? | Spikes during DB/network incidents |
| `file_claim_conflict_total` | Are too many workers fighting over one file? | Rising due to polling or duplicate managers |
| `files_verifying_total` | How many files await quality checks? | Accumulating from validation bottlenecks |
| `files_processed_total` | How many logical files are verified? | Deviates from expected manifest |
| `files_failed_total` | Which files failed by reason? | Systemic or source-specific spikes |
| `stale_owner_write_rejected_total` | Is fencing blocking old epochs? | Any spike warrants investigation |
| `indicator_cas_failure_total` | Are status updates rejected due to stale owner/state? | Races or retry storms |
| `source_version_mismatch_total` | Was an input modified after handoff? | Any uncontracted mismatch |
| `reconciliation_mismatch_total` | Are inputs/outputs missing, duplicated, or wrong? | Blocks `PROCESSED`/`PUBLISHED` |
| `archive_pending_total` | Files `PROCESSED` but not `ARCHIVED`? | Exceeds archive SLA |
| `job_restart_recovery_lag` | How fast does workload converge after a crash? | Exceeds recovery objective |

**Cardinality:** never use `fileId`, source paths, or IDs of millions of input files as metric tags. Keep those in secured logs/traces/manifests, and aggregate metrics by batch, source class, tenant group, worker pool, state, and controlled reason codes.

### Logs/Traces Should Separate Milestones

~~~text
FILE_READY       fileId=f042 sourceVersion=v3
CLAIM_GRANTED    fileId=f042 owner=worker-A epoch=7
CHUNK_COMMITTED  fileId=f042 committedRecords=200
VERIFY_STARTED   fileId=f042 epoch=7
VERIFY_OK        fileId=f042 coverage=100% valueMatch=true
FILE_PROCESSED   fileId=f042 epoch=7
ARCHIVE_OK       fileId=f042 archiveVersion=av1
~~~

**Never log `FILE_PROCESSED` just because SQL was invoked before transaction commit**, and never increment `CHUNK_COMMITTED` when the processor returns while the transaction is still open.

## 38. Security, Tenant Isolation, and Retention

Process indicators are privileged orchestration data: anyone able to flip `PROCESSED` or alter source URIs can make a job **skip unprocessed data** or route one tenant's data into another tenant.

**Protection requirements:**

1. Validate `fileId`, `batchKey`, `tenantId`, and sources from the manifest; never accept raw external absolute paths.
2. Worker DB roles should hold only **restricted claim/renew/transition privileges**; operator overrides like `FAILED → READY` must be audited.
3. Source URIs must reside inside **approved roots/namespaces**. Guard against `..`, symlinks, and TOCTOU on untrusted paths.
4. Store marker files in tightly permissioned directories—avoid world-writable `.processing`/`.done` folders where rogue processes can forge markers.
5. Never store tokens, signed URLs, passwords, raw PII, or secret-bearing full exception messages in indicators, markers, or logs.
6. Namespace tenant scope inside logical file IDs; same-named files across two tenants must never share status.
7. Apply retention, backups, and correction workflows to `DONE`/`PUBLISHED` files; never allow workers to delete or overwrite published immutable artifacts.
8. Audit all operator-driven state changes, especially `PROCESSED`, `ARCHIVED`, and `QUARANTINED`.
9. On object storage, enforce version/generation and proper bucket/container IAM; never treat tag writes as authorization or fencing.

**Indicator status is not access authorization.** A worker holding a valid claim is not automatically authorized to read arbitrary tenant data; authorization is an independent layer that must be enforced.

## 39. Runbook When a File Is Stuck in `PROCESSING`

A common incident: the dashboard shows file `f042` in `PROCESSING` for over two hours, the old worker stopped sending heartbeats, yet the DB already holds 70% of the results.

1. **Scope it:** collect `fileId`, `batchKey`, tenant, `sourceVersion`, `JobInstance`/`JobExecution`, worker `StepExecution`, and owner/epoch.
2. **Inspect input:** did the producer hand off an immutable file, do checksum/size match, and is the source still readable?
3. **Verify liveness:** is the old worker alive, merely disconnected, or in a GC pause? Is another instance also processing the file?
4. **Verify ownership:** inspect `state`, `claimed_by`, `lease_epoch`, `lease_until`; has any recovery attempt acquired a higher epoch?
5. **Inspect DB output and `JobRepository`:** which chunks committed, which checkpoints are durable, and is `StepExecution` `COMPLETED`/`FAILED`/`STARTED`/`UNKNOWN`?
6. **Inspect sidecar markers if used:** `.processing` existing does not prove an OS lock is held; `.done` existing is insufficient if checksum/DB disagree.
7. **Reconcile record coverage:** source keys vs. output/filter/quarantine, business totals, and rule/snapshot versions.
8. **Classify the case:** resume from checkpoint, idempotently reprocess, reconcile and mark `PROCESSED`, or quarantine due to source mismatch?
9. **Block stale owners:** never grant ownership to a new worker while an old worker can still write unless fencing/quiescence is enforced.
10. **Execute recovery:** use audited coordinator/state CAS transitions; preserve the `JobInstance`'s snapshot and identifying `JobParameters` on restart.
11. **Confirm outcome:** single valid owner, accurate data, aligned `StepExecution`/indicator final states; only then archive/publish if applicable.
12. **Close the incident:** document root cause, recovery latency, replay count, duplicate conflicts, lock/lease gaps, and missing tests to add.

### Scenario A — Full Commit Completed, Only Indicator Lagged

~~~text
manifest state = VERIFYING
worker StepExecution = COMPLETED
source version = match
business output = all expected keys and values
no active stale writer

=> Recovery coordinator can transition to PROCESSED
   via valid CAS; do not re-run the file just to flip a flag.
~~~

### Scenario B — Partial Output, Previous Owner Dead

~~~text
manifest state = PROCESSING
worker StepExecution = FAILED / UNKNOWN
output = partial committed chunks
source version = match
old worker confirmed stopped or sink fencing active

=> Recover via JobRepository/checkpoint and idempotent writer.
   Mark PROCESSED only after all records satisfy policy and reconcile.
~~~

**Never delete stale markers by age, bulk-reset all `PROCESSING` files to `READY`, force `JobRepository` rows to `COMPLETED`, or `DELETE` all business output** before determining which side effects already committed. Those shortcuts create duplicates or destroy recovery evidence.

## 40. Common Design Pitfalls

| Symptom | Root cause | Fix |
| --- | --- | --- |
| File processed twice | Two workers checked `state=READY` then both updated | Atomic CAS claim/`RETURNING` and owner epochs |
| File stuck `PROCESSING` forever | `.processing` marker with no recovery | Leases, liveness checks, and recovery coordinator |
| Stale worker writes after timeout | Lease expired without sink fencing | Sink-level epoch enforcement / quiescence |
| `PROCESSED` yet missing records | Flag flipped at reader EOF or bare counts | Step completion + coverage/value validation |
| DB complete while state `PROCESSING` | Crash after commit before indicator update | Reconcile and idempotently transition |
| Job `FAILED` yet outputs remain | Assumed `JobExecution` wraps whole file in one tx | Accept chunk commits; use idempotent replay |
| New file silently skipped | Keyed only on filename | `fileId` + immutable version + batch/tenant |
| `.done` marker contains partial content | Written directly to `.done` | Temp write + atomic publish / manifest |
| Two managers grab the same file | Indicator kept only in in-JVM `HashMap` | Global manifest/coordination store |
| Restart reads wrong records | Source CSV edited or partition map changed | Immutable snapshots, stable `ExecutionContext` |
| Writer doubles monetary amounts | Replay without operation ledger | Business idempotency + unique constraints |
| Low skip count despite many bad files | Checked only one `StepExecution` | Per-file and global quality gates |
| Processed unarchived file re-imported | Scanned folder instead of authoritative state | Separate `PROCESSED` → `ARCHIVED` and recovery |
| Broker message in DLQ yet file `PROCESSED` | Marked on dispatch/ACK instead of outcome | Correlation/replies, per-file completion barrier |
| Wrong tenant's file marked done | Identity/authorization lacked tenant scope | Validated owners and namespaced keys |
| DB indicator and sidecars permanently diverge | Two sources of truth without reconciliation | Authoritative state + projection repair |

## 41. Capstone Hands-On Exercise

Build a pipeline ingesting **100 immutable CSV files** (~1,000,000 records total) split across **four workers**. Each logical file has `fileId`, `batchKey`, `sourceVersion`, expected record count, and an indicator row in PostgreSQL. Outputs use unique business keys, and downstream reads only `PUBLISHED` batches.

**Part A — State and Claiming**

1. Producer publishes immutable files and creates `READY` indicators.
2. Two workers race to claim the same file via `UPDATE ... RETURNING`; assert only one owner wins.
3. Worker drops heartbeats; recovery coordinator verifies and transfers ownership per protocol.
4. Inject a stale worker with an old epoch; verify the business sink rejects writes once a new owner takes over.

**Part B — Spring Batch and Completion**

5. Pass `fileId/sourceUri/sourceVersion` to each worker via `ExecutionContext`; `@StepScope` reader reads the assigned file.
6. Use chunk size 200 and idempotent writes. Kill a worker after several chunks commit.
7. Restart the same `JobInstance` and input snapshot; verify zero duplicate business effects.
8. Build a verifier: input keys must map to output/filter/quarantine per policy with matching business values.
9. Transition to `PROCESSED` only after `StepExecution` succeeds and validation passes; include negative tests against premature marking.

**Part C — Markers, Archiving, and Monitoring**

10. Write `.done` via temp + atomic move on a supported filesystem, detecting duplicate targets.
11. Simulate a crash after business commit before `PROCESSED`; recovery reconciles instead of blindly re-importing.
12. Simulate a crash after archiving before `ARCHIVED`; verify target then update state.
13. Run two manager JVMs observing the same file; confirm global claims never overlap.
14. Measure claim success/conflicts, lease renewal failures, `PROCESSING` age, per-file validation latency, and full batch publication latency.

**Passing criteria:** every logical file's state matches durable evidence; a file can replay **without duplicating business effects**, data reconciles completely, stale owners are blocked, and batches never publish merely because `.done` markers exist.

## 42. Pre-Production Checklist

- [ ] Defined **file-level process indicators** and separated them from record-level indicators/checkpoints.
- [ ] `fileId`, batch/tenant scope, source version, and checksum/manifest remain immutable across restarts.
- [ ] `READY` appears only after producer handoff/validation; never read files still being written.
- [ ] Files claimed via **atomic operations** in the coordination store, never separate `SELECT` then `UPDATE`.
- [ ] `.processing` markers are not treated as strong locks without atomic creation, recovery, and liveness checks.
- [ ] `.done` markers published atomically and protected against stale-attempt overwrites.
- [ ] Owner/lease/epoch and reclaim policies defined; timeouts never treated as proof a worker died.
- [ ] Fencing **actually enforced by the sink** where strong stale-worker protection is required.
- [ ] `@StepScope` readers, `ExecutionContext`, and `JobRepository` never misused as distributed locks.
- [ ] Never mark `PROCESSED` on reader EOF, writer callbacks, or first chunk success.
- [ ] Completion grounded in **committed outcomes, `StepExecution`, and explicit reconciliation**.
- [ ] Writer idempotent by logical business key and detects duplicates with differing content/values.
- [ ] Separate states for `PROCESSED` and `ARCHIVED`; never re-import merely because archiving failed.
- [ ] Remote chunking/partitioning preserves correlation and tolerates duplicate/late replies.
- [ ] Global quality/publication gate does not rely solely on per-file `.done` markers.
- [ ] Recovery distinguishes complete-but-lagging-indicator, partial-committed, and source-mismatch cases.
- [ ] Tested two JVMs/processes, crashes between commits and indicators, lease expiry, stale writers, and source mutations.
- [ ] Metrics track per-state counts, oldest age, claim failures, reconciliation mismatches, and recovery SLA.
- [ ] Tenant/path security, audited state transitions, and retention policies enforced.
- [ ] Runbook forbids blindly resetting/deleting indicators, `JobRepository`, or business outputs.

**Key takeaway:** **a file process indicator** tells a file-scaling system **who owns each logical file and what outcome it reached**, yet is trustworthy only with **immutable input identities, atomic claims, owner/lease/fencing, clear transaction boundaries, and pre-completion validation**. Spring Batch provides `JobRepository`/`ExecutionContext` for checkpoints and restarts; the indicator is a complementary **file-level** coordination layer, not a replacement. When a process dies after committing business writes but before flipping the flag, the system must **reconcile, replay safely, and transition conditionally**, rather than inferring completion from marker existence or a lone status flag.
