# Designing Checkpoints for Interrupted Ingestion Runs

A vector ingestion run can take anywhere from several minutes to many hours. During that time, the application may encounter network errors, embedding provider rate limits, temporary unavailability of Milvus/Redis/PostgreSQL, container restarts, or process termination mid-batch. Without durable progress tracking, the application has to restart from scratch, wasting embedding costs and risking duplicate data or skipped chunks.

**Checkpoints** are durable state records indicating how far each unit of data in an ingestion job has progressed. When a process restarts, it reads the checkpoints, picks up unfinished items, and resumes processing. With Spring AI, you can use `VectorStore` to write `Document` items alongside a dedicated state store to manage jobs, chunks, attempts, and verification results.

A reliable design coordinates three mechanisms: stable chunk identifiers for safe replay, checkpoints persisted only after the vector store confirms a write, and a controlled retry workflow. Because the checkpoint database and vector database rarely participate in a single shared transaction, the system should be designed for **at-least-once delivery with idempotent writes**, rather than assuming cross-system exactly-once guarantees.

## 1. Why Does Ingestion Need Checkpoints?

An ingestion pipeline typically consists of:

1. Reading data sources.
2. Normalizing and splitting documents into chunks.
3. Generating embeddings via `EmbeddingModel`.
4. Writing `Document`, vectors, and metadata into `VectorStore`.
5. Verifying that data is ready for retrieval.
6. Marking the source or generation complete.

If a job processes 100,000 chunks and fails at chunk 80,000, rerunning everything could repeat tens of thousands of embedding calls and vector writes. Checkpoints ensure only unfinished items are processed.

Checkpoints also address scenarios harder than a simple process stop:

- A batch writes partially and then the request times out.
- The vector store accepts the data, but the application loses the response.
- The application writes vectors successfully, then crashes before updating the checkpoint.
- Two workers simultaneously observe the same unfinished chunk.
- Source documents change while an older job is still running.
- The embedding model or chunking configuration changes between runs.
- The backend confirms the write, yet data does not appear immediately in search due to eventual consistency or asynchronous indexing.

An in-memory counter or log file is insufficient for these scenarios. Progress must be stored durably across restarts and reconciled per chunk.

## 2. Distinguishing Job, Source, Chunk, and Checkpoint

Keep four concepts distinct:

| Concept | Meaning | Example |
|---|---|---|
| Ingestion job | A single run for a specific snapshot and pipeline | November knowledge base import |
| Source | Source document to be indexed | handbook.pdf |
| Chunk | A small segment derived from a source | chunk 12 of handbook.pdf |
| Checkpoint | Durable processing state of a chunk or batch | chunk 12 written to vector store |

One source can have multiple versions. Each version can yield multiple chunks. An ingestion job can process one or multiple sources, but every chunk needs a stable identifier scoped to its generation.

Do not store only a single `lastProcessedIndex` field when running in parallel. For example, if chunks 1 and 3 finish while chunk 2 fails, recording the highest index as 3 may skip chunk 2 on resume. Persist per-chunk state, or use a watermark only when processing is strictly sequential and the watermark advances solely over a contiguous completed prefix.

## 3. Durable Checkpoint Architecture

A common architecture uses a relational database to manage job state while the vector database stores embeddings and `Document` records:

~~~mermaid
flowchart TD
    S["Document source and source version"] --> P["Build chunk manifest"]
    P --> C["Checkpoint database"]
    C --> W["Worker claims batch"]
    W --> E["EmbeddingModel"]
    E --> V["Spring AI VectorStore"]
    V --> D["Vector database"]
    V --> A["Record write success"]
    A --> C
    C --> R["Resume after restart"]
    R --> W
    D --> Q["Verify count / sample / search"]
    Q --> G["Activate generation"]
~~~

Components:

- **Chunk manifest:** list of chunks to process, IDs, ordering, source version, and content hashes.
- **Checkpoint repository:** stores chunk state, attempt counts, leases, and latest errors.
- **Worker:** claims a batch of chunks, writes vectors, and updates checkpoints.
- **VectorStore:** writes `Document` objects via Spring AI.
- **Verifier:** checks that written data is persisted and queryable per backend requirements.
- **Generation manager:** promotes a data version to active status upon completion.

The checkpoint database can be PostgreSQL or another relational database already operated by the application. Do not force the vector store itself to store checkpoints: ingestion state requires per-job queries, concurrency locks, retries, and error history, which suit a transactional state store.

## 4. Designing the Checkpoint Schema

### 4.1. Ingestion Job Table

The job table records metadata so subsequent runs know exactly which pipeline produced the data:

~~~sql
CREATE TABLE vector_ingestion_job (
    job_id               UUID PRIMARY KEY,
    source_id            TEXT NOT NULL,
    source_version       TEXT NOT NULL,
    pipeline_fingerprint TEXT NOT NULL,
    target_collection    TEXT NOT NULL,
    target_namespace     TEXT,
    status               VARCHAR(32) NOT NULL,
    total_chunks         INTEGER,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    started_at           TIMESTAMPTZ,
    completed_at         TIMESTAMPTZ,
    last_error           TEXT,
    UNIQUE (source_id, source_version, pipeline_fingerprint)
);
~~~

The `source_version` field should reflect the source snapshot, such as an ETag, revision, document system version, or checksum of normalized content. If the source changes, create a new version/job instead of reusing checkpoints from the old snapshot.

### 4.2. Per-Chunk Checkpoint Table

~~~sql
CREATE TABLE vector_ingestion_checkpoint (
    job_id          UUID NOT NULL REFERENCES vector_ingestion_job(job_id),
    chunk_id        TEXT NOT NULL,
    chunk_index     INTEGER NOT NULL,
    content_hash    CHAR(64) NOT NULL,
    payload_ref     TEXT,
    status          VARCHAR(32) NOT NULL,
    attempt_count   INTEGER NOT NULL DEFAULT 0,
    lease_owner     TEXT,
    lease_token     UUID,
    lease_until     TIMESTAMPTZ,
    next_attempt_at TIMESTAMPTZ,
    last_error      TEXT,
    written_at      TIMESTAMPTZ,
    verified_at     TIMESTAMPTZ,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (job_id, chunk_id)
);

CREATE INDEX idx_vector_checkpoint_resume
ON vector_ingestion_checkpoint (job_id, status, chunk_index);
~~~

Field definitions:

| Field | Purpose |
|---|---|
| `job_id` | Links chunk to ingestion job |
| `chunk_id` | Stable ID used when writing vectors |
| `chunk_index` | Chunk order within the source version |
| `content_hash` | Detects unexpected payload changes |
| `payload_ref` | Durable storage location for chunk content if not stored inline |
| `status` | Current processing state |
| `attempt_count` | Number of worker attempts |
| `lease_owner` | Worker currently holding processing rights |
| `lease_token` | Token distinguishing claims so stale workers cannot overwrite newer workers |
| `lease_until` | Lease expiration timestamp |
| `next_attempt_at` | Earliest time the chunk may retry after backoff |
| `last_error` | Most recent sanitized error summary without sensitive data |
| `written_at` | Timestamp when vector store confirmed write |
| `verified_at` | Timestamp when verification completed |

If payloads are not stored inside the checkpoint table, `payload_ref` must point to durable storage such as object storage or a staging table. Never hold chunk content solely in worker memory; after a restart, workers must reconstruct the exact payload from the source snapshot or manifest.

## 5. Designing States and State Transitions

A straightforward per-chunk state machine:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PROCESSING: claim
    RETRYABLE_FAILED --> PROCESSING: retry
    PROCESSING --> WRITTEN: vector store accepted
    PROCESSING --> RETRYABLE_FAILED: transient error
    PROCESSING --> PERMANENT_FAILED: non-retryable error
    PROCESSING --> PROCESSING: lease expired / reclaim
    WRITTEN --> VERIFIED: readback or consistency check
    VERIFIED --> [*]
~~~

State meanings:

- **PENDING:** registered in the manifest, not yet processed.
- **PROCESSING:** a worker holds an active lease.
- **RETRYABLE_FAILED:** hit a temporary error, eligible for retry.
- **PERMANENT_FAILED:** data or configuration error requiring human intervention.
- **WRITTEN:** vector store confirmed the write operation.
- **VERIFIED:** verification checks required by the job policy passed.

The overall job can use `PREPARING`, `RUNNING`, `VERIFYING`, `COMPLETED`, `FAILED`, and `CANCELLED`. Transition the job to `COMPLETED` only when every required chunk has reached the required state, no chunks are missing, and verification has completed.

Do not mark `VERIFIED` immediately when `VectorStore.add(...)` returns. Some backends perform asynchronous indexing or eventual consistency; write acceptance and search visibility are two distinct events.

## 6. Generating Stable IDs for Safe Replay

On retry, the exact same chunk must be identified by the exact same ID. If every run generates random IDs, a write that timed out despite succeeding will create a duplicate record on retry.

Chunk IDs should be derived from deterministic components:

- Tenant or data scope.
- Source ID.
- Source version.
- Chunker version.
- Embedding pipeline fingerprint or generation ID.
- Chunk index and content hash.

Example:

~~~text
tenant-a:handbook:v7:chunker-v2:chunk-0012:8d5f...
~~~

In production, hash these components into a fixed-length ID to avoid overly long IDs or leaking source details. Java example:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class StableChunkId {

    private StableChunkId() {
    }

    public static String create(
            String tenantId,
            String sourceId,
            String sourceVersion,
            String chunkerVersion,
            String pipelineFingerprint,
            int chunkIndex,
            String contentHash
    ) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            update(digest, tenantId);
            update(digest, sourceId);
            update(digest, sourceVersion);
            update(digest, chunkerVersion);
            update(digest, pipelineFingerprint);
            update(digest, Integer.toString(chunkIndex));
            update(digest, contentHash);
            return HexFormat.of().formatHex(digest.digest());
        }
        catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 is unavailable", ex);
        }
    }

    private static void update(MessageDigest digest, String value) {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        digest.update(ByteBuffer.allocate(Integer.BYTES)
                .putInt(bytes.length)
                .array());
        digest.update(bytes);
    }
}
~~~

ID stability depends on normalizing input components identically across runs. If the chunker changes, chunk indexes or content hashes may shift; that represents a new generation rather than resuming the old job.

Stable IDs only establish the foundation for idempotency. Verify how the backend executes upsert/replace by ID. If the adapter or backend does not guarantee that rewriting the same ID replaces the old record, use native upsert APIs or a dedicated generation mechanism. Do not assume all `VectorStore` implementations share identical duplicate-ID semantics.

## 7. Writing and Updating Checkpoints in the Right Order

The most important ordering:

1. Claim the chunk and commit `PROCESSING` status in the checkpoint database.
2. Call `VectorStore` to write the `Document`.
3. Only after the write is confirmed, update the checkpoint to `WRITTEN`.
4. After readback/consistency verification, update to `VERIFIED`.

Never update the checkpoint to `WRITTEN` before calling the vector store. If the worker crashes after marking it written but before writing the vector, subsequent runs will skip non-existent data.

Conversely, if the vector store completes the write but the worker crashes before updating the checkpoint, the chunk will be reclaimed once the lease expires. Deterministic IDs and idempotent upserts ensure the same logical record is safely rewritten.

The checkpoint database and vector store typically do not share a transaction. Therefore, a single `@Transactional` annotation around both operations cannot provide a distributed atomic commit. Treat "write succeeded but checkpoint not yet updated" as a normal failure mode the system must recover from.

## 8. Claiming Batches with Leases and Concurrency Locks

With multiple workers, prevent two workers from processing the same chunk concurrently. One approach is claiming checkpoint rows inside a short transaction using row locks and time-bounded leases.

PostgreSQL example:

~~~sql
WITH picked AS (
    SELECT job_id, chunk_id
    FROM vector_ingestion_checkpoint
    WHERE job_id = :job_id
      AND (
          status = 'PENDING'
          OR (
              status = 'RETRYABLE_FAILED'
              AND (next_attempt_at IS NULL OR next_attempt_at <= now())
          )
          OR (
              status = 'PROCESSING'
              AND lease_until < now()
          )
      )
    ORDER BY chunk_index
    LIMIT :batch_size
    FOR UPDATE SKIP LOCKED
)
UPDATE vector_ingestion_checkpoint AS checkpoint
SET status = 'PROCESSING',
    lease_owner = :worker_id,
    lease_token = :lease_token,
    lease_until = now() + make_interval(secs => :lease_seconds),
    next_attempt_at = NULL,
    attempt_count = attempt_count + 1,
    updated_at = now()
FROM picked
WHERE checkpoint.job_id = picked.job_id
  AND checkpoint.chunk_id = picked.chunk_id
RETURNING checkpoint.*;
~~~

The claim must commit before the worker invokes `EmbeddingModel` or `VectorStore`. This ensures the database transaction is not held open during external service calls.

### 8.1. Lease Tokens and Stale Workers

Suppose worker A holds a lease and stalls. The lease expires, and worker B reclaims the same chunk. Later worker A wakes up and finishes writing. If A updates the checkpoint without verifying ownership, it can overwrite B's newer state.

When updating a checkpoint, always check `lease_token`:

~~~sql
UPDATE vector_ingestion_checkpoint
SET status = 'WRITTEN',
    written_at = now(),
    lease_owner = NULL,
    lease_token = NULL,
    lease_until = NULL,
    updated_at = now()
WHERE job_id = :job_id
  AND chunk_id = :chunk_id
  AND status = 'PROCESSING'
  AND lease_token = :lease_token;
~~~

If the updated row count is 0, the worker lost its lease or the state already changed. Do not treat that update as successful. Since the vector write may already have occurred, the new worker still relies on idempotent IDs when reprocessing.

### 8.2. Renewing Leases

If embedding or writing vectors takes longer than the lease duration, the worker must renew the lease before it expires. Periodically extend `lease_until` conditioned on `lease_token` still matching. Lease duration should exceed typical batch processing time with headroom for network latency.

Do not set leases so long that stalled jobs sit for hours before recovery. Likewise, do not set them so short that healthy workers are constantly reclaimed.

## 9. Spring AI Service Example with Checkpoints

Spring AI provides `VectorStore.add(List<Document>)` to insert `Document` objects. The checkpoint repository is an application-built component for persisting ingestion state; it is not a built-in `VectorStore` API.

A prepared record holding content and metadata:

~~~java
import java.util.Map;
import java.util.UUID;

public record ChunkWorkItem(
        UUID jobId,
        String chunkId,
        int chunkIndex,
        String content,
        Map<String, Object> metadata,
        UUID leaseToken
) {
}
~~~

Repository managing claims and state transitions:

~~~java
import java.util.List;
import java.util.UUID;

public interface IngestionCheckpointRepository {

    List<ChunkWorkItem> claimBatch(
            UUID jobId,
            String workerId,
            UUID leaseToken,
            int batchSize
    );

    void markWritten(
            UUID jobId,
            List<String> chunkIds,
            UUID leaseToken
    );

    void markRetryableFailure(
            UUID jobId,
            List<String> chunkIds,
            UUID leaseToken,
            String errorCode
    );
}
~~~

Service executing the vector write before updating the checkpoint:

~~~java
import java.util.List;
import java.util.UUID;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class ResumableVectorIngestionService {

    private final VectorStore vectorStore;
    private final IngestionCheckpointRepository checkpoints;

    public ResumableVectorIngestionService(
            VectorStore vectorStore,
            IngestionCheckpointRepository checkpoints
    ) {
        this.vectorStore = vectorStore;
        this.checkpoints = checkpoints;
    }

    public int writeNextBatch(
            UUID jobId,
            String workerId,
            int batchSize
    ) {
        UUID leaseToken = UUID.randomUUID();
        List<ChunkWorkItem> batch = checkpoints.claimBatch(
                jobId, workerId, leaseToken, batchSize);

        if (batch.isEmpty()) {
            return 0;
        }

        List<Document> documents = batch.stream()
                .map(item -> new Document(
                        item.chunkId(),
                        item.content(),
                        item.metadata()
                ))
                .toList();

        List<String> ids = batch.stream()
                .map(ChunkWorkItem::chunkId)
                .toList();

        try {
            vectorStore.add(documents);
        }
        catch (RuntimeException ex) {
            checkpoints.markRetryableFailure(
                    jobId,
                    ids,
                    leaseToken,
                    classifyError(ex)
            );
            throw ex;
        }

        // If checkpoint update fails after vector write succeeds,
        // let the lease expire and replay with the same ID; do not mark the write failed.
        checkpoints.markWritten(jobId, ids, leaseToken);
        return batch.size();
    }

    private String classifyError(RuntimeException ex) {
        // Application maps provider/backend errors to stable codes,
        // avoiding credentials or sensitive payloads in last_error.
        return ex.getClass().getSimpleName();
    }
}
~~~

This is an integration skeleton: repository methods must execute claims and completions in separate short transactions as described earlier. In production, also handle cases where `markWritten` fails after `vectorStore.add` succeeded. When that occurs, the lease expires or the chunk is reclaimed; the replay must write the exact same ID and obey the backend's upsert semantics.

Do not wrap both `vectorStore.add` and the checkpoint update inside a long-running database transaction. A relational transaction cannot automatically roll back an operation already accepted by a vector database.

## 10. Recovering by Failure Point

| Interruption Point | Likely Remaining State | How to Resume |
|---|---|---|
| Before saving manifest | No chunk checkpoints exist | Reread source snapshot and create manifest |
| After saving manifest, before claim | Chunks in `PENDING` | Workers claim batches normally |
| After claim, before calling vector store | Chunks in `PROCESSING` | Wait for lease expiration then reclaim |
| During embedding provider call | Results may not be persisted | Retry chunk; to save cost, use durable embedding staging |
| Vector store partial write then timeout | Some IDs may already exist | Retry same IDs under upsert/idempotent contract |
| Vector store write finished, before `markWritten` | Vectors exist, checkpoint still `PROCESSING` | Reclaim and replay same IDs, then update checkpoint |
| After `markWritten`, before verification | Chunks in `WRITTEN` | Run verification step only |
| After verification, before job completion | Chunks already `VERIFIED` | Recompute overall status and complete job |

This table shows why checkpoints must store granular state. On restart, the application must not infer progress solely from the latest log line or total vector count.

## 11. Retries, Backoff, and Unrecoverable Errors

Not every error should be retried:

| Error Group | Example | Handling |
|---|---|---|
| Transient | Connection reset, timeout, 429, 5xx | Retry with backoff and jitter |
| Overload | Rate limits from embedding provider or vector DB | Reduce concurrency, adjust batch size, retry after wait |
| Configuration | Wrong endpoint, missing collection, schema mismatch | Halt job and require configuration fix |
| Authentication | Expired API key, missing permissions | Fail retries quickly, alert operations |
| Data | Empty document, invalid metadata type, exceeds limit | Mark `PERMANENT_FAILED` or route to dead-letter workflow |
| Unknown outcome | Timeout after sending write | Treat as uncertain; replay idempotently with same ID |

Exponential backoff with jitter reduces simultaneous worker retries:

\[
delay_n = \min(delay_{max}, delay_{base} \times 2^n) + jitter
\]

Cap attempt counts and persist `attempt_count`. Once exceeded, transition the chunk to `PERMANENT_FAILED` or an operator-review state. Never leave chunks stuck in `PROCESSING` indefinitely.

For systemic failures such as a disconnected vector database, a circuit breaker can temporarily pause claiming new batches. This avoids claiming work and generating failing requests while the backend is still down.

## 12. Choosing Batch Size and Checkpoint Frequency

Large batches reduce request overhead but increase the amount of work replayed upon failure. Small batches shrink replay scope but increase vector store calls and checkpoint update transactions.

| Batch Size | Advantages | Risks |
|---|---|---|
| Small | Minimal replay volume, granular progress tracking | Higher request and transaction counts |
| Medium | Balances throughput and recoverability | Must be measured against `Document` sizes |
| Large | Can boost throughput when backend optimizes batches | Higher timeout, memory pressure, and costly replays |

Size batches by `Document` count, total tokens, total payload bytes, and backend limits. Do not rely on `Document` count alone, because a 200-token chunk and a 20,000-token chunk carry very different costs.

Per-batch checkpoints usually make sense when a batch is claimed and written as one unit. However, the manifest should still track per-chunk state to recover from partial successes or per-record backend errors.

## 13. Preventing Data Mixing When the Pipeline Changes

A checkpoint is valid only for the pipeline that created it. Store a **pipeline fingerprint** including:

- Embedding provider, model, and model revision if available.
- Embedding dimensions and output options.
- Chunker version, chunk size, and overlap.
- Text normalization rules and metadata mappings.
- Distance metric and relevant index settings.
- Target collection/index/namespace.
- Ingestion code version or schema manifest.

If the fingerprint differs, do not resume an old job with a new pipeline. Create a new job/generation and re-ingest the data cleanly.

### 13.1. Using Generations for Safe Updates

When source documents change or the embedding model is upgraded, use a generation strategy:

1. Keep the current generation serving live queries.
2. Create a new generation with the new source version and pipeline fingerprint.
3. Ingest data into a separate collection, namespace, or generation.
4. Verify counts, metadata, dimensions, and sample queries.
5. Switch the active pointer/alias to the new generation.
6. Retain the old generation during the rollback window.
7. Purge the old generation per retention policy.

If the backend lacks aliases, use separate collections/indexes or a `generation_id` metadata field with mandatory query filters. Never let some queries read the old generation while others read the new generation unintentionally.

### 13.2. Handling Deleted or Modified Chunks

If a new source version produces fewer chunks than the previous version, simply upserting new chunks leaves stale chunks behind. Diff the new and old manifests:

- Existing IDs: retain or update according to `content_hash`.
- New IDs: write newly.
- IDs no longer in the manifest: tombstone or delete via a verified cleanup process.

Do not delete old chunks before the new generation is ready if the application must maintain continuous search availability.

## 14. Verifying After Resuming

`WRITTEN` means the vector store acknowledged the write according to the adapter's contract. It does not necessarily prove the data is queryable yet.

Before marking a job `COMPLETED`, perform:

- Count chunks in the manifest for the source version.
- Reconcile `WRITTEN`/`VERIFIED` chunk counts against total expected chunks.
- Confirm representative IDs can be fetched or searched per backend capabilities.
- Check `source_id`, `source_version`, and `generation_id` metadata.
- Verify dimensions and metrics of the collection/index.
- Run smoke queries with proper tenant/filter constraints.
- Confirm no chunks remain stuck in `PROCESSING` with expired leases or unresolved errors.

Some backends have eventual consistency or require explicit flush/load operations. If native APIs must be called to wait for search visibility, encapsulate that step in an adapter/backend helper. Do not assume `VectorStore` exposes a portable `flush` method across all implementations.

## 15. Observing Progress and Alerting

Track these metrics:

| Metric | Meaning |
|---|---|
| `ingestion_chunks_total` | Total chunks in the manifest |
| `ingestion_chunks_pending` | Unclaimed chunks |
| `ingestion_chunks_processing` | Chunks currently holding a lease |
| `ingestion_chunks_written` | Chunks confirmed written by the vector store |
| `ingestion_chunks_verified` | Chunks that passed verification |
| `ingestion_chunks_retryable_failed` | Chunks awaiting retry |
| `ingestion_chunks_permanent_failed` | Chunks requiring manual intervention |
| `ingestion_retry_total` | Total retry attempts |
| `ingestion_batch_duration` | Batch processing duration |
| `ingestion_checkpoint_lag` | Lag between write and checkpoint update |
| `ingestion_job_age` | Elapsed time since job creation |

Alert when:

- A job makes no progress for an extended period.
- Retryable or permanent failure counts spike unexpectedly.
- Leases expire repeatedly.
- Embedding or vector store error rates cross thresholds.
- A job stays in `VERIFYING` too long.
- Actual vector counts diverge from the manifest after the backend reaches required consistency.

Logs should include `job_id`, `source_id`, `source_version`, `chunk_id`, `batch_id`, `worker_id`, and backend operation. Never log API keys, access tokens, or sensitive document contents.

## 16. Resume Flow Example on Application Restart

The application does not need to create a new job on every process restart. It can query `RUNNING`/`VERIFYING` jobs and resume from checkpoints:

~~~java
import java.util.List;
import java.util.UUID;

public class IngestionRecoveryCoordinator {

    private final IngestionJobRepository jobs;
    private final ResumableVectorIngestionService ingestion;

    public IngestionRecoveryCoordinator(
            IngestionJobRepository jobs,
            ResumableVectorIngestionService ingestion
    ) {
        this.jobs = jobs;
        this.ingestion = ingestion;
    }

    public void resumeInterruptedJobs(String workerId) {
        List<UUID> jobIds = jobs.findRunnableJobs();

        for (UUID jobId : jobIds) {
            while (ingestion.writeNextBatch(jobId, workerId, 100) > 0) {
                // Each batch is claimed and checkpointed independently.
            }
        }
    }
}
~~~

This is a coordination skeleton; `IngestionJobRepository.findRunnableJobs()` must select only active runnable jobs by status and lease state. In multi-replica deployments, claiming chunks inside the checkpoint repository provides the true concurrency guard; do not rely on the startup loop to guarantee a single active worker.

Once no more batches can be claimed, the coordinator must check:

- Whether any `PROCESSING` chunks still hold unexpired leases.
- Whether any `RETRYABLE_FAILED` chunks are waiting on backoff.
- Whether any `PERMANENT_FAILED` chunks require intervention.
- Whether all chunks are `WRITTEN`/`VERIFIED`.

Do not mark a job complete merely because `writeNextBatch()` returned 0. There may simply be no claimable chunks right now because other workers hold leases on them or they are waiting for retry backoff.

## 17. Common Checkpoint Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Storing only last chunk index during parallel runs | Skips late-finishing or failed chunks | Track per-chunk state or contiguous watermarks |
| Marking complete before vector write | Restart skips unwritten data | Write vectors first, checkpoint afterward |
| Random IDs on every retry | Creates duplicate records | Generate deterministic IDs from source/version/chunk |
| Assuming identical upsert behavior across backends | Replay may duplicate or fail on conflicts | Verify adapter/backend semantics |
| Wrapping long RPCs inside DB transactions | Holds locks and connections open too long | Claim and complete in separate short transactions |
| No leases | Two workers process the same chunk | Atomic claim, leases, and lease tokens |
| No pipeline fingerprint | Mixes embeddings from different models/chunkers | Create new job/generation when pipeline changes |
| Keeping payloads only in RAM | Cannot reconstruct exact chunks after restart | Persist manifests/payloads durably |
| Infinite retries | Wastes resources and hides configuration bugs | Backoff, max attempts, and permanent failure states |
| Treating write accepted as searchable | Job finishes before data is retrievable | Add a dedicated verification step |
| Deleting old chunks before new generation finishes | Search disruption or data loss | Build and verify new generation before switching |

## 18. Implementation Checklist

- Define `source_version` and `pipeline_fingerprint`.
- Persist a durable manifest before starting vector writes.
- Use stable chunk IDs and content hashes.
- Store checkpoint state per chunk.
- Claim chunks via short transactions, leases, and lease tokens.
- Write to the vector store before marking `WRITTEN`.
- Confirm backend upsert/idempotency semantics support safe replay.
- Treat timeouts as uncertain outcomes and replay with the same ID.
- Separate transient errors from permanent errors.
- Apply retries with backoff, jitter, and max attempts.
- Tune batch sizes for tokens, payload bytes, and backend limits.
- Never mix checkpoints when models, chunkers, or schemas change.
- Run readback/consistency verification before completing a job.
- Monitor lease expirations, checkpoint lag, and permanent failures.
- Promote the active generation only after all new data is verified.

## 19. Conclusion

Checkpoints allow ingestion pipelines to resume unfinished work after interruptions. With Spring AI, combine `VectorStore` for persisting `Document` records with a dedicated checkpoint repository tracking manifests, chunk states, leases, attempt counts, and errors.

A safe design updates checkpoints only after the vector store confirms writes, uses deterministic IDs for replay, and never assumes a single transaction can span both a relational database and a vector database. Under parallel processing, atomic claims, leases, and lease tokens prevent stale workers from overwriting newer state. When models or chunking rules change, create a new generation instead of continuing old checkpoints.

Finally, separate `WRITTEN` from `VERIFIED`. Mark a job complete only once every required chunk is written, data satisfies the backend's consistency contract, and retrieval checks pass. That way, ingestion can retry and resume without losing progress or creating unintended duplicates.
