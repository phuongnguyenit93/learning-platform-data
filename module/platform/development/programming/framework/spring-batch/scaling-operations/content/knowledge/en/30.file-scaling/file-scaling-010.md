# Preventing Two Workers from Processing the Same File in Spring Batch

> **Chapter:** File scaling  
> **Goal:** Prevent two workers from reading and applying business effects to **the exact same file version** when using multi-threaded steps, parallel steps, local/remote partitioning, and multiple `JobExecution`s/JVMs. This lesson focuses on immutable manifests, atomic claims, leases/fencing tokens, `@StepScope`, checkpoints/restarts, idempotent writers, observability, and fault injection. Examples target **Spring Batch 5.2.x**, Java 17, PostgreSQL, and Spring JDBC.

## 1. The Problem: Both Workers See an Unprocessed File

A system receives 40,000 CSV files every night; to meet the SLA, operations scales up to 16 workers. If every worker scans the same folder and picks an unprocessed file on its own:

```text
Worker A: list /incoming → invoice-042.csv
Worker B: list /incoming → invoice-042.csv

Worker A: SELECT is_processed(file042) → false
Worker B: SELECT is_processed(file042) → false

Worker A: reads and writes 50,000 items to DB
Worker B: reads and writes the same 50,000 items to DB
```

The bug is not necessarily in the reader or writer. It lies in **work ownership**: checking status and then deciding to read the file is not atomic across processes.

Consequences include duplicate inserts, double-credited balances, interleaved output file appends, database deadlocks, conflicting checkpoints, and `JobRepository` metadata that is hard to recover. In remote execution, a worker may finish processing a file and lose its reply, causing the coordinator to reassign the exact same work to another worker.

**`gridSize`, `@StepScope`, and `retryLimit` do not lock files cluster-wide on their own.** They handle work splitting, bean scoping, and retries; file ownership control must be designed explicitly.

## 2. Three Protection Layers and Four Invariants

Separate three layers:

| Layer | Question | Mechanism |
| --- | --- | --- |
| **Assignment** | Which partition owns this file in this snapshot? | Immutable manifest, `Partitioner`, stable partition names |
| **Runtime ownership** | Which worker is currently authorized to process this file/version? | Atomic claim, owner ID, lease, fencing token |
| **Business effect** | If the file or items replay, will output duplicate? | Unique business key, idempotent writer, transaction/outbox |

Four invariants to verify:

1. **At-most-one valid owner:** A file/version has at most one active valid claim at any time.
2. **No stale writes:** An old owner cannot commit effects after its claim has been superseded.
3. **Recoverability:** A dead worker never leaves a file locked forever; it can be reclaimed/restarted under control.
4. **No duplicate business effects:** Replayed events still apply their valid business effect only once.

You cannot promise each file is "opened strictly once" and still recover from crashes. An **at-least-once** system may re-read a file, yet must block old owners at the write boundary and deduplicate outputs.

### Assignment Is Not Ownership

A `Partitioner` can produce a map with one key per file during **a single split**, yet two different `JobInstance`s can still consume the same manifest. Conversely, an atomic claim ensures one owner in the DB, yet cannot stop an old JVM waking up from a GC pause and trying to write. You therefore need **claim + fencing**.

## 3. File Identity: Path and Filename Are Insufficient

Identical bytes can appear under multiple paths; the same object key can hold different bytes after being overwritten.

| Attribute | Why is it needed? |
| --- | --- |
| `sourceSystem` / `tenantId` | Separates namespaces across sources |
| `bucketName` / canonical logical path | Locates the file |
| `objectVersionId` / generation | Distinguishes publishes at the same path |
| `manifestFileId` | Stable ID for partitioning and restarts |
| `expectedSize` | Detects truncation or appending |
| `sha256` | Verifies the exact bytes of the version |
| `publishedAt` | Consumes only files completely published by producers |

With versioned object storage:

```text
fileIdentity = (sourceSystem, bucket, objectKey, objectVersionId)
```

On filesystems lacking versioning, use a published generation/manifest ID **plus an immutable file guarantee**. A bare path `/incoming/a.csv` is insufficient if producers can overwrite it.

**An ETag is not always a content MD5**, especially for multipart uploads; when byte-level verification is needed, use a checksum guaranteed by your storage/producer contract.

### Unique File Identity Differs from Unique Business Event

Suppose both file A and file B contain event `PAY-42`. The claim table allows two workers to process the two files independently, while the output table must decide whether event `PAY-42` can apply twice. A unique key on **file ID** does not replace a unique key on **business event ID**.

## 4. Publishing Files as Immutable Snapshots

If a producer is still appending to a file when a worker starts reading, checkpoints become unreliable even with a single owner.

Recommended workflow:

```mermaid
flowchart TD
    P["Producer writes staging temporary file"] --> C["Close + checksum + size"]
    C --> PUB["Publish immutable generation"]
    PUB --> M["Insert manifest entry READY"]
    M --> CLAIM["Worker atomic claim"]
    CLAIM --> VER["Verify version / checksum"]
    VER --> READ["Read from immutable snapshot"]
    READ --> COMMIT["Idempotent business commit"]
    COMMIT --> DONE["Reconcile then mark DONE"]
```

- On POSIX filesystems, atomic rename can work **within the same filesystem** if the FS truly supports it. Cross-filesystem/volume moves and object stores have different semantics.
- On object stores, use object **versions/generations** or content-addressed immutable keys; never assume rename is atomic.
- Workers must not dynamically scan `/latest` on restart; pin an immutable manifest to identifying `JobParameters`.
- Verify size/hash/version before processing and guarantee bytes cannot change under the reader (e.g., stage an immutable copy or read a pinned object version).
- Never delete source files immediately upon claiming; archive/clean up per retention rules only after business effects are verified and the file is `DONE`.

## 5. File-Splitting Patterns and Duplicate Risks

| Model | Benefit | Duplicate risk |
| --- | --- | --- |
| Single sequential step with `MultiResourceItemReader` | Simple | Two `JobExecution`s share the same resource list |
| One file / one local partition | Isolated reader, clear checkpoint | Partitioner assigns the same file across two runs |
| N files / partition | Lowers metadata overhead | File list/groups shift on restart |
| Remote partitioning | Scales across JVMs | Duplicate dispatch, lingering old workers |
| Workers poll a queue table | Balances skewed file sizes | `SELECT`-then-`UPDATE` race if non-atomic |
| Broker delivers file-ID messages | At-least-once delivery | Redelivery after worker commit before ACK |
| Multiple CronJobs / pods | Automated launches | Overlapping schedulers for the same business date |

**Two primary strategies:**

- **Static partition map:** the manager loads an **immutable manifest** and assigns specific `fileId`s to workers; pairs cleanly with `ExecutionContext` restarts.
- **Dynamic claiming queue:** workers pull `READY` files from the DB via atomic claims; balances load well when file counts are huge and sizes skew widely.

You can combine a partition map with a global file claim to block overlapping `JobInstance`s, but never let a worker assigned file A unilaterally claim file B without aligning metadata and ownership contracts.

## 6. Anti-Pattern: `SELECT` Then `UPDATE`

```java
// ANTI-PATTERN: two JVMs can pass this check concurrently.
if (!fileRepository.isDone(fileId)) {
    fileRepository.markProcessing(fileId, workerId);
    processFile(fileId);
}
```

`synchronized` or `ReentrantLock` only locks threads **inside the same JVM**. Two pods have separate locks. `FileChannel.lock()` can work on verified filesystems, yet is not a universal distributed lock across NFS, SMB, object storage, or container environments.

```mermaid
sequenceDiagram
    participant A as Worker A
    participant DB as Shared database
    participant B as Worker B
    A->>DB: SELECT file42 → READY
    B->>DB: SELECT file42 → READY
    A->>DB: UPDATE owner=A
    B->>DB: UPDATE owner=B
    A->>A: Read + write file42
    B->>B: Read + write file42
```

Even if `markProcessing` is `@Transactional`, two separate SQL statements do not form a valid compare-and-set. You need a **single-row atomic claim** paired with a unique identity constraint.

## 7. File Registry Table with Leases and Fencing Tokens

PostgreSQL example:

```sql
CREATE TABLE ingest_file (
    file_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    source_system VARCHAR(80) NOT NULL,
    bucket_name VARCHAR(255) NOT NULL,
    object_key VARCHAR(1024) NOT NULL,
    object_version VARCHAR(160) NOT NULL,
    expected_size BIGINT NOT NULL CHECK (expected_size >= 0),
    expected_sha256 CHAR(64) NOT NULL,

    status VARCHAR(20) NOT NULL DEFAULT 'READY'
        CHECK (status IN ('READY', 'CLAIMED', 'DONE', 'FAILED')),
    owner_id VARCHAR(160),
    claim_token BIGINT NOT NULL DEFAULT 0,
    lease_until TIMESTAMPTZ,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uk_ingest_file_version UNIQUE (
        source_system, bucket_name, object_key, object_version
    )
);

CREATE INDEX idx_ingest_file_queue
    ON ingest_file (status, lease_until, file_id);
```

**Why each column matters:**

- The unique constraint prevents two scanners from registering **the same file version** as two separate jobs.
- `status='READY'` is claimable; `'CLAIMED'` binds an owner and lease; `'DONE'` cannot be claimed again as new work.
- `claim_token` increments by 1 on **every claim/reclaim**, blocking stale owners.
- `lease_until` uses the DB clock to avoid host clock skew.
- `attempt_count` bounds replays, routing deterministic bad-data files to quarantine instead of looping forever.

Never use `JobExecution ID` as a file identity: valid restarts mint new execution IDs while the file must keep one immutable identity.

## 8. Atomic Claim by File ID Using `UPDATE ... RETURNING`

A worker assigned `fileId=42` must claim it **before opening the file**:

```sql
UPDATE ingest_file
SET status = 'CLAIMED',
    owner_id = :owner_id,
    claim_token = claim_token + 1,
    lease_until = CURRENT_TIMESTAMP + INTERVAL '2 minutes',
    attempt_count = attempt_count + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE file_id = :file_id
  AND (
      status = 'READY'
      OR (
          status = 'CLAIMED'
          AND lease_until < CURRENT_TIMESTAMP
      )
  )
RETURNING file_id, owner_id, claim_token, lease_until;
```

Outcomes:

- **1 row returned:** ownership granted; save the token for processing.
- **0 rows:** the file is already `DONE`, `FAILED`, or held by a valid owner; **do not read the file**.
- DB exception or timeout on the claim statement: **unknown whether ownership was granted**; query/reconcile the claim by owner/request ID or retry the claim transaction per contract—never proceed with "claim errored, run anyway."
- Keep this statement in a **short transaction**; never hold locks until a 50 GB file finishes.

Under PostgreSQL `READ COMMITTED`, concurrent conditional `UPDATE`s are serialized by row locks and re-evaluated against updated rows. Under stricter isolation levels, serialization errors can occur—handle them with bounded retries at the **claim layer**, never turning a claim error into permission to process.

### Dynamic Queue with `SKIP LOCKED`

```sql
WITH candidate AS (
    SELECT file_id
    FROM ingest_file
    WHERE status = 'READY'
       OR (
           status = 'CLAIMED'
           AND lease_until < CURRENT_TIMESTAMP
       )
    ORDER BY file_id
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
UPDATE ingest_file AS f
SET status = 'CLAIMED',
    owner_id = :owner_id,
    claim_token = f.claim_token + 1,
    lease_until = CURRENT_TIMESTAMP + INTERVAL '2 minutes',
    attempt_count = f.attempt_count + 1,
    updated_at = CURRENT_TIMESTAMP
FROM candidate c
WHERE f.file_id = c.file_id
RETURNING f.file_id, f.object_key, f.object_version,
          f.owner_id, f.claim_token, f.lease_until;
```

`FOR UPDATE SKIP LOCKED` prevents workers from blocking on the same row, yet **does not guarantee strict FIFO or fairness**. It does not replace leases when workers die, fencing against zombie workers, or caps on reclaims.

## 9. Java 17 + Spring JDBC: Claim, Renew, and `markDone`

Sample repository claiming **one file ID** via `NamedParameterJdbcTemplate`:

```java
package com.example.batch.files;

import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Optional;

import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class FileClaimRepository {

    private final NamedParameterJdbcTemplate jdbc;

    public FileClaimRepository(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public record Claim(long fileId, String ownerId,
                        long token, Instant leaseUntil) {}

    public Optional<Claim> tryClaim(long fileId, String ownerId) {
        List<Claim> rows = jdbc.query("""
            UPDATE ingest_file
            SET status = 'CLAIMED',
                owner_id = :owner,
                claim_token = claim_token + 1,
                lease_until = CURRENT_TIMESTAMP + INTERVAL '2 minutes',
                attempt_count = attempt_count + 1,
                updated_at = CURRENT_TIMESTAMP
            WHERE file_id = :id
              AND (status = 'READY'
                  OR (status = 'CLAIMED'
                      AND lease_until < CURRENT_TIMESTAMP))
            RETURNING file_id, owner_id, claim_token, lease_until
            """,
            Map.of("id", fileId, "owner", ownerId),
            (rs, rowNum) -> new Claim(
                    rs.getLong("file_id"),
                    rs.getString("owner_id"),
                    rs.getLong("claim_token"),
                    rs.getTimestamp("lease_until").toInstant()));

        return rows.stream().findFirst();
    }

    public boolean renew(Claim claim) {
        return jdbc.update("""
            UPDATE ingest_file
            SET lease_until = CURRENT_TIMESTAMP + INTERVAL '2 minutes',
                updated_at = CURRENT_TIMESTAMP
            WHERE file_id = :id
              AND owner_id = :owner
              AND claim_token = :token
              AND status = 'CLAIMED'
              AND lease_until > CURRENT_TIMESTAMP
            """, params(claim)) == 1;
    }

    public boolean markDone(Claim claim) {
        return jdbc.update("""
            UPDATE ingest_file
            SET status = 'DONE', owner_id = NULL,
                lease_until = NULL,
                updated_at = CURRENT_TIMESTAMP
            WHERE file_id = :id
              AND owner_id = :owner
              AND claim_token = :token
              AND status = 'CLAIMED'
              AND lease_until > CURRENT_TIMESTAMP
            """, params(claim)) == 1;
    }

    private Map<String, Object> params(Claim claim) {
        return Map.of(
                "id", claim.fileId(),
                "owner", claim.ownerId(),
                "token", claim.token());
    }
}
```

**This sample is not a complete ownership system:**

1. `ownerId` must uniquely identify a **single grant attempt**, not just a hostname. Include node ID, `JobExecution`/`StepExecution` ID, and a distinct attempt ID.
2. When `tryClaim` returns `Optional.empty()`, the worker **must not read or write the file**.
3. `renew() == false` means **lost ownership**: halt side effects and signal failure/reconciliation—never treat it as a harmless warning.
4. `markDone() == false` must never be treated as `DONE`; reconcile before retrying or failing.
5. Invoke these updates inside **short transactions**; never keep one transaction open from claim until file completion.
6. If a connection times out after an `UPDATE`, the outcome is uncertain; reconcile by claim request ID / owner identity before re-claiming.
7. If an old worker is still running with an **old token**, the registry table alone cannot stop it from committing—you must enforce fencing at the destination.
8. This demo omits max attempts / `FAILED` transitions, claim request deduplication, and backpressure; implement and integration-test those separately.

## 10. Lease Expiry and Zombie Workers: Only Fencing Stops Duplicate Writes

Timeline:

```text
t0  Worker A claims file=42, token=7, 2-minute lease
t1  Worker A hits a 3-minute GC pause or network partition
t2  A's lease expires; Worker B reclaims, token=8
t3  Worker B reads and writes the exact file version
t4  Worker A wakes up, thinking it still holds token=7
t5  If the writer does not check the token, both A and B can write
```

`lease_until` is an **authorization deadline**, not an OS signal killing the worker. A **fencing token** is a generation counter incremented on each grant and verified at **the exact boundary where side effects commit**.

### Fencing Within the Same PostgreSQL Database

When business output and `ingest_file` share **the same database and transaction manager**, at the start of every chunk transaction:

```sql
BEGIN;

SELECT file_id
FROM ingest_file
WHERE file_id = :file_id
  AND status = 'CLAIMED'
  AND owner_id = :owner_id
  AND claim_token = :claim_token
  AND lease_until > CURRENT_TIMESTAMP
FOR UPDATE;

-- If SELECT returns no row: ROLLBACK, throw StaleOwnershipException.
-- If a row is returned: hold the row lock until the business transaction completes.

-- INSERT/UPDATE business rows in the same transaction,
-- with unique business key and conflict validation.

COMMIT;
```

Why is `FOR UPDATE` critical? If you merely read the token and release the lock, a new owner could reclaim **between** the check and the old worker's write. Holding the row lock until commit forces any reclaimer to wait for the in-flight write transaction; the old worker's next chunk must re-verify the token and gets rejected.

**Mandatory conditions:**

- Ownership check and business writes execute inside **the same physical DB transaction**.
- Never proceed if `SELECT` returns no rows; roll back and fail/stop.
- Verify on **every side-effecting chunk**, not just once in `beforeStep`.
- Keep chunk transactions short; tune lease TTL well above chunk tail latency.
- Never report business success or call `markDone` when an ownership check fails.
- For HTTP, object storage, or separate DBs, a DB row lock cannot fence downstream directly; check tokens at the sink or use outbox/idempotency/equivalent protocols.

**Fencing does not replace idempotency:** if a valid worker crashes right after a business commit, a new token may replay that chunk; unique business keys are still required to block double effects.

## 11. Renewing Leases and Handling Heartbeat Failures

Suppose a file takes 40 minutes to process while the TTL is 2 minutes. Without renewals, another worker will reclaim the file while the owner is still running.

Illustrative settings (must be benchmarked on real workloads):

```text
Lease TTL                   = 120 seconds
Heartbeat interval          = 30 seconds
P99 single-chunk duration   = 8 seconds
Comparison clock            = PostgreSQL CURRENT_TIMESTAMP
Action on denied renew      = stop writing / fail worker
Fencing                     = checked inside every chunk TX
```

Renew between chunks or on a dedicated thread/connection under a clear contract. **Caution:** if a chunk transaction holds `FOR UPDATE` on `ingest_file`, a heartbeat `UPDATE` on another connection touching the same row **can block**. Set TTL comfortably above chunk tail latency, renew between chunks, or design non-blocking coordination carefully.

PostgreSQL's `CURRENT_TIMESTAMP` is fixed at **transaction start**; run claims/heartbeats in short transactions. Never compare machine A's clock against machine B's clock to declare a lease expired.

When `renew` returns 0, the token/owner/status/lease is no longer valid. Never keep reading/writing hoping the next renewal works. Stop fail-safe and reconcile committed chunks.

## 12. File State Model and Valid Transitions

```mermaid
stateDiagram-v2
    [*] --> READY: producer publish + manifest
    READY --> CLAIMED: atomic claim(token++)
    CLAIMED --> CLAIMED: renew current token
    CLAIMED --> CLAIMED: expired + reclaim(token++)
    CLAIMED --> DONE: verified completion + ownership
    CLAIMED --> FAILED: permanent failure/max attempts
    FAILED --> READY: repair + approved retry
    DONE --> [*]
```

| State | Behavior of other workers |
| --- | --- |
| `READY` | Eligible to claim |
| `CLAIMED` with valid lease | Do not process; wait or report duplicate schedule |
| `CLAIMED` with expired lease | Reclaimable with new token; fencing blocks old token |
| `DONE` | No-op after reconciliation; never re-treat as a new file |
| `FAILED` | Quarantine/investigate; never loop endlessly |

Never automatically transition `DONE → READY` simply because a scheduler re-fires the same file. When a producer updates contents, emit a **new object version/manifest** or a dedicated correction job with explicit semantics. If errors are limited to invalid rows, fold `skipLimit` and quarantine into your `DONE` contract: `DONE` means data-quality gates **passed**, not merely reaching EOF.

## 13. Spring Batch 5.2: `Partitioner` Splitting Non-Overlapping Files

`Partitioner` contract:

```java
public interface Partitioner {
    Map<String, ExecutionContext> partition(int gridSize);
}
```

Each returned entry maps **partition name → worker `ExecutionContext`**. Map keys cannot collide, yet map values **can still contain duplicate `fileId`s** if application code is buggy. Validate file-identity uniqueness before returning.

Example `Partitioner` reading **from a published manifest** (never listing directories dynamically per run):

```java
package com.example.batch.files;

import java.util.Comparator;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class SnapshotFilePartitioner implements Partitioner {

    public record FileEntry(
            long fileId,
            String trustedLocalPath,
            String objectVersion) {}

    private final List<FileEntry> files;

    public SnapshotFilePartitioner(List<FileEntry> files) {
        this.files = List.copyOf(files);
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        Map<String, ExecutionContext> result =
                new LinkedHashMap<>();
        Set<Long> seen = new HashSet<>();

        for (FileEntry file : files.stream()
                .sorted(Comparator.comparingLong(FileEntry::fileId))
                .toList()) {

            if (!seen.add(file.fileId())) {
                throw new IllegalStateException(
                        "Duplicate fileId: " + file.fileId());
            }

            ExecutionContext context = new ExecutionContext();
            context.putLong("fileId", file.fileId());
            context.putString("localFilePath",
                    file.trustedLocalPath());
            context.putString("objectVersion",
                    file.objectVersion());

            // Stable name across restarts, independent of index or thread name.
            result.put("file-" + file.fileId(), context);
        }
        return result;
    }
}
```

**Careful notes:**

1. `files` must come from a **published manifest of one `JobInstance`**, with immutable `fileId`/version. The constructor never pulls a changing directory listing.
2. `gridSize` is a *hint* for partitioning/handlers; the `Partitioner` may emit one partition per file, so map size does not have to equal `gridSize`. With hundreds of thousands of tiny files, use stable grouping or a dynamic queue.
3. A partition name like `file-42` becomes `fileWorker:file-42` in worker step metadata; keep names deterministic across restarts.
4. `trustedLocalPath` illustrates **local partitioning on a shared filesystem** supplied from a verified manifest. For remote workers, pass logical object URI/version and stage locally before opening readers—never assume every pod sees the same path.
5. This `Partitioner` **does not claim files**; ownership stays in the registry/lease layer. Never confuse map-key uniqueness with a global lock.
6. Never use unvalidated user-supplied paths; prevent path traversal, symlink swaps, and reads outside allowlisted roots.
7. On restart, `StepExecutionSplitter` can reuse existing partition state. Keep input versions/names stable and test across worker-count changes.

### Why Not Name Partitions by Dynamic Index?

```text
Run #1:
    partition0 -> a.csv
    partition1 -> b.csv

Restart after aa.csv arrives in directory:
    partition0 -> a.csv
    partition1 -> aa.csv
    partition2 -> b.csv
```

If `partition1`'s checkpoint points to line 5,000 of `b.csv`, remapping it to `aa.csv` drops or duplicates data. Always **freeze the manifest and partition layout per logical `JobInstance`**, never relying on directory re-listing on restart.

### `PartitionNameProvider`

Spring Batch provides `PartitionNameProvider` for custom partition naming and supporting restarts without recomputing full partition values. **Returned names must match those from `Partitioner`**. Never use this mechanism as an excuse to remap names from a changed directory; manifest consistency remains foundational.

## 14. `@StepScope`: One Reader per `StepExecution`, Not a Distributed Lock

In the worker step, bind the reader to the partition's `ExecutionContext`:

```java
package com.example.batch.files;

import java.math.BigDecimal;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.file.FlatFileItemReader;
import org.springframework.batch.item.file.builder.FlatFileItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.FileSystemResource;

@Configuration(proxyBeanMethods = false)
public class PerFileReaderConfig {

    public record InvoiceRow(
            String eventId, BigDecimal amount) {}

    @Bean
    @StepScope
    public FlatFileItemReader<InvoiceRow> invoiceFileReader(
            @Value("#{stepExecutionContext['localFilePath']}")
                    String path) {

        return new FlatFileItemReaderBuilder<InvoiceRow>()
                .name("invoiceFileReader")
                .resource(new FileSystemResource(path))
                .linesToSkip(1)
                .delimited()
                .names("eventId", "amount")
                .fieldSetMapper(fs -> new InvoiceRow(
                        fs.readString("eventId"),
                        fs.readBigDecimal("amount")))
                .build();
    }
}
```

In Spring Batch, `FlatFileItemReader` is a stateful `ItemStream` tracking position for restarts. In Java configuration, the `@StepScope` bean's return type should expose `ItemStream` (here returning `FlatFileItemReader` directly) so the proxy preserves the full `open/update/close` lifecycle.

**Distinguish these cases:**

- Local partitioning creates **multiple `StepExecution`s**, each with its own step-scoped reader.
- A multi-threaded chunk step **without partitioning** still has **one `StepExecution`**; multiple threads share that single step-scoped reader. `@StepScope` does not create one reader per thread.
- Two distinct `StepExecution`s can still hold **the exact same `localFilePath`** if partition mapping or claiming is buggy. `@StepScope` does not prevent duplicates.
- When splitting one huge file into byte ranges, each worker reader needs its own offset/range and record-boundary logic—not multiple `FlatFileItemReader`s reading from byte 0.
- If source file bytes change between runs, line-number checkpoints point to the wrong records. Enforce source versions, stable manifests, and content verification.

### Does `MultiResourceItemReader` Stop Two Workers from Reading the Same File?

No. `MultiResourceItemReader` reads multiple resources sequentially within a single step, and a comparator stabilizes resource order on restart. Yet if two workers receive overlapping resource lists, both still process duplicates. To scale safely, assign **disjoint** resource sets or claim individual files with clean checkpoints.

## 15. Spring Batch 5.2 Manager and Worker Step Example

Configuring local partitioning so each file runs in its own worker `StepExecution`:

```java
package com.example.batch.files;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemWriter;
import org.springframework.batch.item.file.FlatFileItemReader;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration(proxyBeanMethods = false)
public class PartitionedFileSteps {

    @Bean
    ThreadPoolTaskExecutor fileWorkerExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(64);
        executor.setThreadNamePrefix("file-worker-");
        return executor;
    }

    @Bean
    Step fileWorker(
            JobRepository repository,
            PlatformTransactionManager transactionManager,
            @Qualifier("invoiceFileReader")
                    FlatFileItemReader<PerFileReaderConfig.InvoiceRow> reader,
            @Qualifier("guardedInvoiceWriter")
                    ItemWriter<PerFileReaderConfig.InvoiceRow> writer) {

        return new StepBuilder("fileWorker", repository)
                .<PerFileReaderConfig.InvoiceRow,
                  PerFileReaderConfig.InvoiceRow>
                        chunk(200, transactionManager)
                .reader(reader)
                .writer(writer)
                .build();
    }

    @Bean
    Step fileManager(
            JobRepository repository,
            @Qualifier("snapshotFilePartitioner")
                    Partitioner partitioner,
            @Qualifier("fileWorker") Step workerStep,
            @Qualifier("fileWorkerExecutor")
                    ThreadPoolTaskExecutor executor) {

        return new StepBuilder("fileManager", repository)
                .partitioner("fileWorker", partitioner)
                .step(workerStep)
                .gridSize(8)
                .taskExecutor(executor)
                .build();
    }
}
```

**This code shows Step API wiring, not a full application.** You still need to define:

- `snapshotFilePartitioner` built from **the `JobInstance`'s exact manifest version**, never hardcoding a snapshot that drifts between launches.
- `guardedInvoiceWriter` enforcing token checks and real idempotency (section 16).
- A **claim-before-open** mechanism placing token/owner into worker context, renewing, and finalizing—never letting a reader start if claiming failed.
- A `Job`, JDBC `JobRepository`, datasource, schema, and compatible transaction manager.
- Handling when a partition's claim is denied, when the manifest includes `DONE` files, when files are missing/mismatched, and when `JobExecution` restarts.
- If workers run in separate JVMs, resolve/stage `localFilePath` on that worker machine—never pass a manager-local path.

`gridSize(8)` is a handler hint, **not** a guarantee of eight files or a global owner cap. Size the thread pool and `gridSize` around CPU/I/O/DB pool limits, not max file count.

## 16. Worker Execution Order: Claim First, Fence Inside Every Chunk

A worker lifecycle should follow this order:

```mermaid
flowchart TD
    A["Receive fileId + manifest/version"] --> B["Validate published immutable file"]
    B --> C{"Atomic claim succeeded?"}
    C -->|No| D["Do not read/write; return error or verified no-op"]
    C -->|Yes| E["Store owner + claimToken<br/>Stage immutable file / verify"]
    E --> F["Reader opens with exact checkpoint"]
    F --> G["BEGIN chunk TX"]
    G --> H{"Fencing token still valid?"}
    H -->|No| I["ROLLBACK + STOP/FAIL"]
    H -->|Yes| J["Idempotent ItemWriter.write"]
    J --> K["COMMIT chunk TX"]
    K --> L{"More input?"}
    L -->|Yes| M["Renew lease on schedule"]
    M --> G
    L -->|No| N{"Reconcile business result and mark DONE?"}
    N -->|Yes| O["Worker COMPLETED"]
    N -->|No| P["Fail / reconcile; never silently COMPLETE"]
```

Claiming can live in `StepExecutionListener.beforeStep`, a dedicated claim/staging step, or an explicit stateful worker wrapper. Always verify **lifecycle ordering** across listeners, scoped beans, and `ItemStream.open`—never assume an arbitrary listener guarantees claiming ran before all I/O.

### Idempotent Writers Need a Unique Business Key

PostgreSQL output example:

```sql
CREATE TABLE imported_invoice_event (
    source_system VARCHAR(80) NOT NULL,
    event_id VARCHAR(160) NOT NULL,
    payload_sha256 CHAR(64) NOT NULL,
    amount NUMERIC(18,2) NOT NULL,
    PRIMARY KEY (source_system, event_id)
);
```

Writer path **inside the chunk DB transaction**:

```text
BEGIN;

-- 1. Lock owner row + verify claimToken/owner/lease (section 10).
--    No row ⇒ ROLLBACK; throw StaleFileOwnershipException.

-- 2. For each item:
INSERT INTO imported_invoice_event(
    source_system, event_id, payload_sha256, amount
) VALUES (:source, :event, :hash, :amount)
ON CONFLICT (source_system, event_id) DO NOTHING;

-- 3. If duplicate (update count 0):
--      SELECT stored payload_sha256 + canonical payload.
--      If identical payload: idempotent no-op.
--      If different: business conflict ⇒ rollback/fail.

COMMIT;
```

This is **processing-flow pseudocode**, not runnable SQL with parameterized comments. Build an `ItemWriter<InvoiceRow>` sharing the chunk's datasource and transaction manager. Never check the token only **before opening the file**; after a GC pause or lease expiry, that token may already be stale.

### Never Use `StepExecution` ID to Prevent Double Inserts

A new `JobExecution` on restart gets a new ID, and a partition can also be re-executed. If your unique key is `(jobExecutionId, rowIndex)`, replays insert a second copy. Key on `(sourceSystem, eventId)` or a truly run-invariant business identity.

### When Output Lives Outside the Claim Database

`SELECT ... FOR UPDATE` in a PostgreSQL registry **does not stop** a stale worker from calling a payment API or writing to object storage. You need:

- Downstream token/fencing generation checks where contracts support them;
- or stable idempotency keys, request state tracking, and reconciliation;
- or a transactional outbox when business state and outbox share a DB;
- or saga/compensation protocols when atomic cross-system commits do not exist.

**Tokens and idempotency solve two distinct problems:** tokens block stale owners; idempotency blocks replaying an already-committed business event.

## 17. Crashes, Checkpoints, and Restarts: Duplicate Data Windows

| Where worker died | Registry state | Business effects | Recovery |
| --- | --- | --- | --- |
| Before claim | `READY` | None | Another worker claims |
| After claim, before opening file | `CLAIMED` | None | Lease expires; new token |
| Mid-chunk before commit | `CLAIMED` | Same-DB transaction rolls back | Restart/replay from checkpoint |
| After chunk commit, before checkpoint persisted | `CLAIMED` | Some items committed | Idempotent replay; zero double effects |
| Finished file, before `markDone` | `CLAIMED` | Outputs may all be written | Reclaim/reconcile then `DONE` |
| After `markDone`, before broker ACK | `DONE` | Outputs exist | Redelivery sees `DONE`; no re-write |
| Worker long pause, loses lease, wakes up | Stale token | New worker may be writing | Fencing rejects stale token |
| File version mutated mid-run | Claim on old version | Risk of mixed reads | Fail integrity; never proceed silently |

`JobRepository` stores `StepExecution` and `ExecutionContext` for restarts—it is not a distributed file lock. If two different `JobInstance`s process the same file version, both have valid `StepExecution`s while the claim registry prevents concurrent effects.

### Differences Between Step Retries and File Reclaims

- **Chunk retry:** rolls back one chunk and re-invokes reader/processor/writer inside the same `StepExecution`.
- **Job restart:** creates a new `JobExecution` for the same `JobInstance`; incomplete steps resume from checkpoints.
- **File reclaim:** another worker takes over the file after lease expiry under a new token.
- **Broker redelivery:** a message is resent due to missing ACK/reply; does not necessarily recreate the previous Batch retry context.

Every layer can cause the same bytes to be re-read. Never treat `retryLimit(3)` as a cluster-wide cap on how many times a file is processed across crashes.

### Idempotency Does Not Make Corrupt Data Valid

If checkpoints or manifests are broken, a writer no-oping on event ID can mask missing items or newer conflicting payloads. Enforce checksums, row counts, payload hashes/versions, source-to-target reconciliation, and quarantine on conflicts.

## 18. Preventing Overlapping Schedulers and File Owners

At the control plane:

1. Use identifying `JobParameters` such as `businessDate` and `immutableManifestId`—never a random UUID on every re-launch of the same dataset.
2. Enforce distributed leader election / scheduler locking if multiple pods run `@Scheduled`.
3. Let JDBC `JobRepository` and unique constraints serialize races on **the same `JobInstance`**.
4. Use a shared file claim registry to prevent **two different `JobInstance`s** from processing the same version.
5. If a prior `JobExecution` remains `STARTED` after a process crash, execute a runbook proving the old worker can no longer write effects before recovering.
6. Never use `startNextInstance` to bypass already-running errors and reprocess the same source without checking outputs.

Checking `JobExplorer.getRunningJobExecutions(...)` followed by `JobLauncher.run(...)` **is not atomic** across two schedulers—both can observe an empty list simultaneously.

### Remote Partitioning and Lost Replies

The manager may miss an old worker's reply even though the worker committed to the DB. If the dispatcher re-sends the partition, two workers can see the same file. Ownership, leases, and fencing must hold at workers and sinks—not just in the local manager.

## 19. Filesystem Locks, Renames, NFS, and Object Storage

| Storage | Key characteristic | Recommendation |
| --- | --- | --- |
| Local disk, single JVM | OS-scoped file locks available | Still requires restarts and idempotency |
| Shared POSIX filesystem | Renames can be atomic within same FS | Test in reality; add recovery for `processing` |
| NFS/SMB | Lock/visibility/cache depend on server/mounts | Never rely solely on in-memory or file locks |
| Versioned object store | Stable object version ID/generation | Versioned manifest + DB claims |
| Unversioned object store | Same key can be overwritten | Content-addressed immutable copies |
| Queues / file-ready messages | At-least-once; ACKs/replies can drop | Idempotency + registry + DLQ |
| Multi-pod containers | Each pod has a separate local filesystem | Stage by version on workers; never pass blind local paths |

Another technique is **atomic rename from inbox to a processing directory**:

```text
/incoming/a.csv
  → /processing/owner-A/a.csv
  → /done/a.csv
```

This acts as a claim when storage supports atomic renames and a shared namespace, yet leaves gaps:

- Cross-device moves are usually not atomic.
- On object storage, rename is typically copy + delete.
- A worker dying after rename leaves the file stranded in `processing`.
- A worker holding an open file descriptor can keep reading after the path moves.
- A job restart can re-apply already-committed side effects.

Choose DB claims when you need cross-JVM/cross-cluster ownership with audit trails and lease-based recovery. If using file renames, pair them with a reaper/lease and idempotent writers.

### Path Security

Never let workers open arbitrary paths from user-supplied messages. Map file IDs through a trusted manifest, validate canonical paths remain inside allowlisted roots, guard against symlinks/traversal, and verify bytes against published checksums/versions.

## 20. Tuning: Handling Hundreds of Thousands of Small Files

One partition per file across 300,000 files creates 300,000 `StepExecution` rows, pressuring `JobRepository` and memory. Match strategy to file size and skew:

| Approach | Metadata overhead | Restart granularity | Best fit |
| --- | --- | --- | --- |
| One file / partition | High with many files | Per file | Large files / moderate count |
| Batch N files / partition | Moderate | Per group; needs per-file checkpoint | Huge counts of tiny files |
| Dynamic file claim queue | Few Batch `StepExecution`s; more claim DB ops | Registry per file | High size skew |
| Sequential `MultiResourceItemReader` | Low | Resource index + item offset | Single worker or pre-assigned group |
| Range partitions on one large file | Depends on range count | Per range | Clean record boundaries |

When grouping files, **freeze the ordered group → file-list mapping** for the entire `JobInstance`. Workers should still claim individual files before reading rather than using a coarse "directory processing" flag when multiple owners could collide.

### What to Measure When Scaling Workers

- Successful files/hour and bytes/hour—not just thread count.
- File size / record count skew and staging duration.
- DB locks, deadlocks, pool waits, and `rollbackCount`.
- Claim denials, reclaims, and renewal failures.
- Stale fencing rejections.
- Business duplicate no-ops and payload conflicts.
- Network/storage throughput and object GET latencies.
- `JobRepository` write volume and `StepExecution` count.

If every worker updates the same **hot business key**, unique file ownership does not stop DB contention across files. You may need business-key partitioning or local pre-aggregation before merging.

## 21. Observability and Runbook for Duplicate File Processing

Logs should include `fileId`, `manifestId`, `objectVersion`, `ownerId`, `claimToken`, `stepExecutionId`, claim/renew/revoke timestamps, and business output reconciliation status.

```text
event=FILE_CLAIM_GRANTED
fileId=42 objectVersion=v007
owner=pod-3:step-901:attempt-a5
claimToken=18 status=CLAIMED

event=FILE_CLAIM_DENIED
fileId=42 requester=pod-4 reason=ACTIVE_OWNER

event=STALE_FILE_OWNER_REJECTED
fileId=42 staleToken=17 currentToken=18
action=ROLLBACK_CHUNK

event=FILE_DONE
fileId=42 claimToken=18
read=50000 applied=49999 duplicateNoop=1
reconciliation=PASS
```

These are **sample structured logs**, not Spring Batch default output.

| Metric | Meaning |
| --- | --- |
| `file_claim_attempt_total` | How often workers attempt claims |
| `file_claim_denied_total` | Contention or duplicate schedulers |
| `file_lease_reclaimed_total` | Crashes, pauses, or overly short TTLs |
| `file_lease_renew_failed_total` | Ownership lost mid-processing |
| `file_stale_token_rejected_total` | Zombie workers blocked by fencing |
| `file_hash_mismatch_total` | Content differs from manifest |
| `file_processing_duration_seconds` | Latency and size skew |
| `file_done_total` | Reconciled completed files |
| `business_duplicate_noop_total` | Replayed events with zero new effect |
| `business_payload_conflict_total` | Same key with non-matching payload |
| `broker_redelivery_total` | Remote message replays |
| `db_lock_wait_seconds` | Contention during claims or output writes |

**Never use `fileId`/`objectKey`/`claimToken` as Prometheus metric labels** across millions of files; keep those IDs in access-controlled structured logs/traces. Keep metric labels low-cardinality: `jobName`, `sourceSystem`, `workerRole`, `result`.

### Runbook When Two Workers Process the Same File

1. Gather **complete file identity**: source, key, version, size/hash, and manifest ID.
2. Inspect the registry: status, owner, claim token, lease deadline, and attempt count.
3. Inspect both workers: live pods/JVMs, job/`StepExecution` IDs, logs, and broker correlations.
4. Determine whether the old worker with a stale token **still committed outputs**.
5. If fencing is missing, **halt new side effects**, isolate the system, and reconcile.
6. Verify source bytes and published version—not just filename.
7. Reconcile business outputs, duplicates, conflicts, partial commits, and outbox/DLQ entries.
8. Reclaim or restart only after confirming the old owner is inactive and checkpoints/data are verified.
9. Tune lease TTL/heartbeats/partition mapping/worker protocols and add a regression test.
10. Audit recovery decisions; never arbitrarily edit `JobRepository` SQL metadata.

Never force `BATCH_STEP_EXECUTION.STATUS='COMPLETED'` or bump `VERSION` to "unblock a file." `JobRepository` and the claim registry track distinct states with independent lifecycles.

## 22. Incident Matrix and Fixes

| Symptom | Root cause | Fix |
| --- | --- | --- |
| Two workers claim the same file | Non-atomic `SELECT`-then-`UPDATE` or missing constraint | `UPDATE ... RETURNING` + unique identity |
| One worker claims yet another still writes | Lease expired without sink fencing | Monotonic tokens + sink-side validation |
| Wrong file read after restart | Manifest shifted; index-based partition names | Freeze manifest; use stable `fileId`/partition names |
| Duplicates despite `@StepScope` | Separate readers sharing identical path | Unique partition mapping + global claims |
| Worker gets 0 claim rows yet reads anyway | Claim result unchecked | Fail/skip cleanly; never open the file |
| Active file reclaimed prematurely | TTL too short or heartbeats blocked | Size renew/TTL above tail latency; monitor locks |
| Worker dies, file never retried | Expired leases never reclaimed | Reaper + bounded retries |
| Claim succeeds then file contents change | Producer overwrites live file | Object versions/immutable snapshots + hashes |
| Job `COMPLETED` while file stays `CLAIMED` | Finalizer failed or `afterStep` skipped | Reconcile registry/outputs and safely retry `markDone` |
| Broker redelivery creates duplicate output | Non-idempotent writer | Stable business keys / dedup / outbox |
| DB lock contention spikes when scaling | Hot business keys, excessive concurrent chunks | Change partitioning strategy or lower workers |
| 100,000 files bloat metadata | One partition per tiny file | Stable file grouping or dynamic queue |
| Uncertain commit after timeout | Business DB and registry on separate resources | Reconcile by business key; never retry blindly |
| Object rename not atomic | Storage only copies + deletes | Versioned immutable publish protocol |
| `JobRepository` optimistic locking errors | Two processes updating same `StepExecution` | Fix ownership/dispatch; never edit `VERSION` manually |
| Marked `DONE` yet output incomplete | Missing quality gate / reconciliation | Checksum/count/event-ledger checks before `DONE` |

## 23. Hands-On Exercises and Fault Injection

**Exercise A — `SELECT`-then-`UPDATE` race.** Have two JVMs or threads read `READY` before updating, proving both believe they own the file. Replace with a conditional `UPDATE` and verify only one claim succeeds.

**Exercise B — Unique file version.** Register the same `(sourceSystem, bucket, objectKey, version)` from two concurrent scanners. Only one row is created. Registering a new version creates new work per contract.

**Exercise C — Two-JVM atomic claim.** Against shared PostgreSQL, claim the same `fileId` and verify only one worker receives a token while the loser never opens its reader.

**Exercise D — Dynamic `SKIP LOCKED` queue.** Seed 200 `READY` files and run 8 claim workers. Verify no file ever has two simultaneous valid owners and completed counts reconcile.

**Exercise E — Zombie worker.** Pause Worker A (token 7) past TTL so Worker B reclaims (token 8); wake A and attempt writes. Fencing must roll back/reject A's transaction.

**Exercise F — Heartbeat starvation.** Have a chunk transaction hold the row lock longer than the heartbeat interval and observe blocked renewals; tune TTL/chunk size or heartbeat design.

**Exercise G — Restart after directory change.** Initial manifest has A/B. Insert AA before restarting; worker partition/checkpoint mappings must stay pinned to old A/B.

**Exercise H — Step-scoped reader.** Two partitions read A and B independently; misconfigure both to point at A and observe that `@StepScope` alone does not stop duplicate reads.

**Exercise I — `MultiResourceItemReader` order.** Read three files under a fixed comparator, kill mid-second file, and restart with the exact same resource list; inspect checkpoints. Mutating the list between runs must be blocked.

**Exercise J — 50 GB file.** Split a large file by byte/line ranges with explicit record boundaries, never slicing multiline CSVs or multi-byte UTF-8; verify non-overlapping ranges and clean restarts.

**Exercise K — Crash after business commit before `markDone`.** Worker commits all rows and dies leaving `CLAIMED` in the registry. After reclaim/replay, outputs contain one effect/event and the registry reaches `DONE`.

**Exercise L — Remote partition duplicate dispatch.** Broker delivers the same partition twice; claims/fencing/dedup prevent two workers from committing, and `JobRepository` stays consistent.

**Exercise M — Object version mismatch.** Producer overwrites a key while the job processes v1. Workers must read v1 by version or fail integrity checks—never silently reading v2.

**Exercise N — File rename.** Test atomic rename on the same filesystem vs. non-atomic copy/move across volumes; build recovery for crashes right after moving.

**Exercise O — Business duplicates across files.** Two distinct files contain the same event ID/payload: output applies one effect. If payloads differ, fail/quarantine rather than silent `ON CONFLICT DO NOTHING`.

**Exercise P — 100,000 small files.** Compare 1 partition/file, 100 files/partition, and dynamic queue; measure `StepExecution` rows, claim QPS, DB pools, throughput, and restart cost.

**Exercise Q — Overlapping schedulers.** Launch two different `JobInstance`s on the same manifest. The registry keeps one valid owner; inspect duplicate-launch and correlation logs.

**Exercise R — Observability.** Configure alerts on reclaims/stale tokens, checksum mismatches, and output reconciliation rather than relying solely on `Job COMPLETED`.

### Production Acceptance Checklist

- [ ] File identity includes source namespace and immutable version/generation.
- [ ] Producers publish manifests only once files are complete.
- [ ] Manifests and partition mappings stay fixed across restarts.
- [ ] Atomic DB claims replace `SELECT`-then-`UPDATE`.
- [ ] Owner ID, lease TTL, renewals, bounded reclaims, and fencing generations are implemented.
- [ ] Stale workers cannot commit downstream business effects.
- [ ] Dedicated reader per `StepExecution` with checkpoints and file version checks.
- [ ] `@StepScope`, `gridSize`, and `JobRepository` are never treated as global file locks.
- [ ] Writers are idempotent by business key and detect payload conflicts.
- [ ] Strategy defined for side effects outside the claim/business database transaction.
- [ ] Tested kills/restarts, long pauses, duplicate dispatches, and lost ACKs.
- [ ] Never mark `DONE` without reconciled outputs.
- [ ] Metrics cover claims/renewals/fencing, throughput, and data quality.
- [ ] Batch metadata is never manually edited to force completion.

## 24. Official References

- [Spring Batch 5.2 — Scaling and Parallel Processing: Partitioning](https://docs.spring.io/spring-batch/reference/5.2/scalability.html)
- [Spring Batch 5.2 — Late Binding of Job and Step Attributes](https://docs.spring.io/spring-batch/reference/5.2/step/late-binding.html)
- [Spring Batch 5.2 — Multi-File Input](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/multi-file-input.html)
- [Spring Batch 5.2 — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html)
- [Spring Batch 5.2 — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/5.2/job/configuring-repository.html)
- [Spring Batch 5.2 — Chunk-Oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html)
- [Spring Batch 5.2.6 — Partitioner API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/support/Partitioner.html)
- [Spring Batch 5.2.6 — PartitionStepBuilder API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/step/builder/PartitionStepBuilder.html)
- [Spring Batch 5.2.6 — MultiResourceItemReader API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/item/file/MultiResourceItemReader.html)
- [Spring Batch 5.2.6 — TaskExecutorPartitionHandler API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/support/TaskExecutorPartitionHandler.html)
- [PostgreSQL — UPDATE RETURNING](https://www.postgresql.org/docs/current/sql-update.html)
- [PostgreSQL — SELECT FOR UPDATE / SKIP LOCKED](https://www.postgresql.org/docs/current/sql-select.html)
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
- [Spring Framework — Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html)

> **Version and scope limits:** this lesson targets Spring Batch 5.2.x and PostgreSQL. Other databases differ in locking, `RETURNING`, and `SKIP LOCKED` semantics. Java snippets illustrate specific components rather than a complete runnable application: you must provide the manifest loader, claim lifecycle, staging, guarded writer, `Job`, bean wiring, and integration tests. Do not assume Spring Batch 6 shares identical APIs. Performance tables and numbers here are design examples, not project benchmarks.

**Key takeaway:** to stop two workers from processing the same file, combine **immutable file identity + stable manifest + atomic claims + leases/fencing tokens + idempotent business writers**. `Partitioner` and `@StepScope` organize workers—they are not distributed locks. An old worker can wake up after losing its lease; only **fencing at the commit boundary** blocks stale writes. During retries, restarts, or broker redeliveries, a file may be re-read, so business effects must stay safe and outputs must reconcile before marking `DONE`.
