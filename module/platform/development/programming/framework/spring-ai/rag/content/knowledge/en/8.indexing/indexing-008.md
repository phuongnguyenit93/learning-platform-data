# Recovering from Mid-Batch Failures and Resumability

In a Retrieval-Augmented Generation (RAG) pipeline, indexing often processes hundreds or thousands of chunks in batches. Each batch can pass through multiple steps: embedding generation, vector writes, status updates, and progress persistence. If a worker stops mid-run due to a timeout, dropped connection, quota exhaustion, or process restart, the system needs to know exactly what succeeded so it can resume without skipping data or creating duplicates.

With Spring AI, `Document` carries content and metadata, `EmbeddingModel` generates vectors, and `VectorStore` provides add and search operations. These abstractions do not manage full progress tracking for a long-running indexing job by themselves. The application needs durable checkpointing, deterministic chunk identifiers, retry rules, and reconciliation steps to recover from mid-batch failures.

## 1. Why Can a Batch Stop in an Ambiguous State?

Suppose a job has 10,000 chunks partitioned into 100 batches of 100 chunks each. A worker sent batch 37 to the embedding provider and wrote to the vector store, then crashed before updating progress in the database. On restart, the system does not know whether batch 37 succeeded.

Common failure windows include:

1. **Before calling embedding:** the worker claimed the batch but has not sent the request yet. The batch has no output and must run again.
2. **During the embedding call:** the request times out. The provider may have processed it while the response never reached the worker; the outcome is unknown.
3. **After receiving embeddings, before writing vectors:** vectors exist in memory but are not durably saved. If the worker dies, embeddings must be regenerated or read from a durable cache.
4. **During vector writes:** some records may be written while others fail. Never assume an entire batch always succeeds or fails atomically.
5. **After writing vectors, before committing checkpoint:** vectors exist in the store while job state still says incomplete. Re-running can create duplicate records if writes are not idempotent.
6. **After checkpointing, before emitting the next event:** the job finished a step, yet the orchestrator never received notification.

Causes are not limited to software bugs. Workers can be redeployed, hosts can run out of resources, databases can drop connections temporarily, providers can return HTTP 429, vector stores can undergo maintenance, or operators can manually cancel jobs.

## 2. Principles for Designing Resumability

A recoverable pipeline must uphold four properties:

- **Durable progress:** state and checkpoints must live outside worker memory so a new process can read them after a restart.
- **Deterministic identifiers:** the same document, version, and chunking rules must yield the same `chunkId` on reprocessing.
- **Idempotent operations:** running a batch multiple times must not leave duplicate vectors or corrupt the index.
- **Reconcilability:** the system can compare the source manifest against the vector store to detect missing, surplus, or wrong-version chunks.

Do not rely on an in-memory counter like `currentBatch = 37`. That value vanishes when the process stops and does not indicate how far inside the batch writes progressed. Nor should you store only the last batch number when a batch write can partially succeed.

The practical goal is usually **at-least-once execution combined with idempotent writes**: a unit of work may execute multiple times, yet write outcomes remain safe on repetition. Distributed systems rarely guarantee exactly-once across an embedding provider, checkpoint database, and vector store because those systems do not share one transaction. Design for re-execution and control the impact of retries.

## 3. Defining the Checkpoint Unit

Checkpoints belong at the smallest unit the application can independently identify and recover. In RAG, multiple levels can be tracked:

| Level | Identifier | State to Persist |
|---|---|---|
| Job | `jobId` | Total documents/chunks, generation, overall status |
| Document | `sourceId` + `sourceVersion` | Read status, chunked status, succeeded/failed chunk counts |
| Batch | `batchId` | Chunk range or chunk list, attempt count, batch status |
| Chunk | `chunkId` | Embedded status, vector write status, last error |
| Generation/index | `indexGeneration` | Building, ready, active, or failed |

If a vector store only offers batch operations without per-record results, you can checkpoint by batch while using deterministic IDs and post-write reconciliation. If the adapter returns per-item results, tracking state per chunk enables finer-grained resumption.

A manifest record can contain these fields:

| Field | Purpose |
|---|---|
| `jobId` | Indexing run identifier |
| `sourceId`, `sourceVersion` | Identifies source document and snapshot |
| `chunkId` | Stable chunk key |
| `contentHash` | Detects chunk content changes |
| `chunkerVersion` | Identifies splitting rules |
| `embeddingModelId`, `embeddingConfigVersion` | Identifies vector configuration |
| `indexGeneration` | Identifies target collection/index |
| `status` | `PENDING`, `IN_PROGRESS`, `INDEXED`, `RETRY_WAIT`, `FAILED` |
| `attemptCount`, `lastErrorCode` | Tracks retries and failures |
| `updatedAt`, `leaseUntil` | Recovers dead workers and prevents concurrent processing |

`chunkId` should remain stable within a given source version and chunker version. `indexGeneration` separates write targets. When switching embedding models, create a new generation and separate manifest so vectors from two models never mix.

## 4. Job and Chunk State Models

A job can hold states `QUEUED`, `RUNNING`, `PAUSED`, `COMPLETED`, `COMPLETED_WITH_ERRORS`, `FAILED`, and `CANCELLED`. Chunks follow a finer-grained lifecycle:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> IN_PROGRESS: Worker acquires lease
    IN_PROGRESS --> INDEXED: Vector verified
    IN_PROGRESS --> RETRY_WAIT: Transient error
    IN_PROGRESS --> FAILED: Non-retryable error
    RETRY_WAIT --> PENDING: Retry time reached
    IN_PROGRESS --> PENDING: Lease expired
    FAILED --> PENDING: Operator authorizes retry
    INDEXED --> [*]
```

`IN_PROGRESS` requires a lease or ownership deadline. If a worker dies before recording failure, lease expiration lets another worker reclaim the chunk. When renewing a lease, the worker must verify it still holds that lease; otherwise, a stalled old worker could keep writing after a new worker took over.

`INDEXED` should be recorded only after the application obtains evidence that vectors were successfully persisted per the adapter's contract. If the vector store does not return sufficiently detailed confirmation, record `WRITE_SUBMITTED` or `VERIFY_PENDING`, then verify IDs in the store before marking complete.

## 5. Deterministic Batching and Manifest Persistence

Batches must be formed in a deterministic order. Never partition batches from an unordered collection or a query lacking `ORDER BY`, because re-running the same job could yield different batch groupings.

One batch-creation approach:

1. Take normalized chunks sorted by `sourceId`, `sourceVersion`, and `chunkIndex`.
2. Compute deterministic `chunkId` from source, version, chunker version, position, and content checksum.
3. Persist the manifest for all chunks before starting embedding.
4. Partition the manifest into batches with stable IDs, e.g., derived from `jobId` and batch sequence.
5. Only a worker holding a valid lease may process a batch/chunk.

Example batch keys:

```text
batchId = SHA256(jobId + indexGeneration + batchSequence)
chunkId = SHA256(sourceId + sourceVersion + chunkerVersion + ordinal + contentHash)
```

Never use an index in an arbitrarily ordered list as a long-term identifier. When new documents arrive, a new job's manifest may group batches differently; what matters is that chunk IDs for existing content remain deterministic under the chosen rule.

## 6. Persisting Durable Checkpoints

Checkpoints are typically stored in a relational database or another durable state store. Minimal example schema:

```sql
CREATE TABLE rag_index_job (
    job_id              VARCHAR(100) PRIMARY KEY,
    index_generation    VARCHAR(100) NOT NULL,
    status              VARCHAR(32) NOT NULL,
    total_chunks        BIGINT NOT NULL,
    indexed_chunks      BIGINT NOT NULL DEFAULT 0,
    created_at          TIMESTAMP NOT NULL,
    updated_at          TIMESTAMP NOT NULL
);

CREATE TABLE rag_index_chunk (
    job_id              VARCHAR(100) NOT NULL,
    chunk_id            VARCHAR(200) NOT NULL,
    source_id           VARCHAR(200) NOT NULL,
    source_version      VARCHAR(200) NOT NULL,
    index_generation    VARCHAR(100) NOT NULL,
    status              VARCHAR(32) NOT NULL,
    attempt_count       INTEGER NOT NULL DEFAULT 0,
    lease_owner         VARCHAR(100),
    lease_until         TIMESTAMP,
    last_error_code     VARCHAR(100),
    updated_at          TIMESTAMP NOT NULL,
    PRIMARY KEY (job_id, chunk_id)
);
```

This is an illustrative schema. In production, index columns queried for `PENDING` work or expired leases, add foreign keys where appropriate, and store `contentHash`, `chunkerVersion`, and model/config versions for reconciliation. Storing full chunk text in the checkpoint table is unnecessary if content can be re-read from a durable source.

When a worker claims a chunk, update status conditionally—for example, transitioning only from `PENDING` or an expired lease to `IN_PROGRESS`. The update guard must prevent two workers from claiming the same chunk. Use row locking, `UPDATE ... WHERE status = 'PENDING'`, `SKIP LOCKED`, or an equivalent lease mechanism depending on the database.

After vector writes succeed, record `INDEXED` in the checkpoint. Update job counters based on actual state transitions rather than incrementing on every retry. For instance, increment `indexed_chunks` only on the first transition from non-indexed to `INDEXED`.

## 7. Designing Idempotent Vector Writes

This is the most critical requirement for recovering from failures in the "vectors written, checkpoint not yet updated" window. On retry, the same chunk must resolve to the same record.

With Spring AI, set `chunkId` as `Document.id` and keep `sourceId`, `sourceVersion`, and `indexGeneration` in metadata:

```java
Document document = Document.builder()
    .id(chunk.chunkId())
    .text(chunk.text())
    .metadata(Map.of(
        "sourceId", chunk.sourceId(),
        "sourceVersion", chunk.sourceVersion(),
        "chunkerVersion", chunk.chunkerVersion(),
        "indexGeneration", generationId,
        "contentHash", chunk.contentHash()
    ))
    .build();

vectorStore.add(List.of(document));
```

This snippet shows how to carry IDs and metadata into the vector store. Verify how the specific adapter handles duplicate IDs: upsert, overwrite, reject, or insert a new record. Not all `VectorStore` implementations share the same write semantics. If an adapter does not guarantee ID-based upsert, use a dedicated upsert API, delete by ID before re-adding, or maintain an appropriate mapping/deduplication layer.

When retrying a chunk, never generate a new random ID. If `chunkId` changes on every run, the vector store cannot recognize the same content and will accumulate duplicates. Conversely, never reuse a `chunkId` for different content; checksums and source versions detect changes.

If vectors must be generated prior to writing, persist embedding outputs in a durable cache keyed by `chunkId`, `embeddingModelId`, and `embeddingConfigVersion`. If a worker dies after embedding but before writing, the next worker reuses the exact-config vector. Never reuse vectors from a different model merely because dimensions match.

## 8. Batch Processing Sequence

A processing flow can be organized as follows:

```mermaid
flowchart TD
    A[Read manifest] --> B[Claim chunk via lease]
    B --> C[Read text and verify version/hash]
    C --> D[Embed in batch]
    D --> E[Write VectorStore with stable ID]
    E --> F[Verify write result]
    F --> G[Commit INDEXED checkpoint]
    G --> H{More chunks?}
    H -->|Yes| B
    H -->|No| I[Reconcile job]
    D -->|Error| J[Classify error]
    E -->|Error or unknown outcome| J
    J --> K{Retryable?}
    K -->|Yes| L[RETRY_WAIT and backoff]
    K -->|No| M[FAILED or quarantine]
    L --> B
```

Steps should execute in order:

1. Claim chunks/batch via a time-bounded lease.
2. Check the manifest and confirm source version, content hash, and pipeline version still match.
3. Read content from a durable source or verified cache.
4. Generate embeddings using the target generation's model/config.
5. Write vectors to the right collection/index using stable IDs.
6. Verify write results per adapter capabilities.
7. Commit the checkpoint and update progress metrics.
8. Release the lease or let it expire under worker management rules.

If vector writes succeed while checkpointing fails, keep the chunk in an incomplete state. On rerun, the idempotent write brings the index to the desired state and then the checkpoint commits. This safely handles the failure window that cannot be covered by a distributed transaction.

## 9. Error Classification and Retry Strategy

Not every error should be retried. Classifying by recoverability avoids futile loops:

| Error Type | Example | Action |
|---|---|---|
| Transient provider error | HTTP 429, 5xx, timeout | Retry with exponential backoff and jitter |
| Network or vector store error | Connection reset, database temporarily unavailable | Bounded retry; re-check write state before resending |
| Configuration error | Dimension mismatch, missing credentials, missing collection | Stop job or generation; require config fix |
| Data error | Empty chunk, missing required metadata, token limit exceeded | Mark chunk failed; fix data or chunking rules |
| Access permission error | Source returns 401/403 or access revoked | Do not retry indefinitely; check identity/policy |
| Unknown-outcome error | Request timeout after sending vector write | Reconcile by ID before retrying |
| Quota exhausted | Token or storage quota exceeded | Pause job or transition to waiting-for-quota |

Exponential backoff increases wait times with attempt count, adding jitter so multiple workers do not retry in lockstep. Cap both attempt counts and total elapsed duration. If the provider returns `Retry-After`, honor that value within job policy bounds.

Once retry budget is exhausted, move the chunk to `FAILED` or a dead-letter queue with `errorCode`, attempt count, and correlation ID. Never store full document text or secrets in error payloads. Operators can fix the root cause and trigger a controlled retry.

## 10. Handling Partially Succeeded Batches

A batch of 100 chunks might succeed on 96 chunks and fail on 4. If the adapter throws only a generic batch error, do not mark the whole batch `INDEXED` merely because most succeeded. Nor is it necessary to delete the 96 written vectors if writes are idempotent.

Strategies:

- **Per-chunk tracking:** persist per-item outcomes and retry only incomplete chunks.
- **Reconciliation by ID:** when given only a generic batch error, query the vector store by ID list to find existing chunks and retry missing ones.
- **Idempotent full-batch retry:** rerun all chunks if the adapter upserts by ID and duplicate work cost is acceptable.
- **Write to staging generation:** withhold publishing the index until every required chunk reaches valid state.

Never delete all vectors in a batch when one chunk fails if the remaining chunks are verified and still required. Mass delete-and-rewrite adds failure surface and raises embedding costs. Use batch rollback only when the adapter and workflow can pinpoint exact records created by that batch.

## 11. Recovering Dead Workers and Preventing Concurrent Processing

A worker can die while holding a batch. Leases allow another worker to take over after a timeout. A lease record should carry `leaseOwner`, `leaseUntil`, and optionally a monotonically increasing `leaseVersion` or fencing token.

When worker A claims a chunk, it receives token 41. The lease expires, worker B reclaims it and receives token 42. If worker A wakes up later, any checkpoint update from A must be rejected because token 41 is older than the current token. Fencing tokens stop stale workers from overwriting state managed by newer workers.

If the vector store does not support fencing tokens, still enforce idempotent writes by chunk ID and source version checks. A stale worker might send a delayed write; that operation must not overwrite a newer version with old content. Separate index generations by job/version or validate metadata versions before accepting results.

Never set lease duration shorter than normal batch processing time. If a batch can run long due to OCR or slow providers, workers must heartbeat to extend leases. If renewal fails, the worker must halt before issuing further writes.

## 12. Restarting Jobs and Picking Remaining Work

When a job restarts, do not rerun everything from scratch by default. A resume workflow:

1. Load the job and verify `indexGeneration`, embedding model/config, and chunker version.
2. Query chunks in `PENDING`, due `RETRY_WAIT`, or `IN_PROGRESS` with expired leases.
3. Skip chunks already `INDEXED` if metadata and generation still match.
4. Claim a bounded set of chunks under a fresh lease.
5. Re-verify source, checksum, and version before generating embeddings.
6. Process and update checkpoints per chunk or per batch with granular outcomes.
7. Continue until no eligible work remains; summarize remaining failures.

If the source changed after the manifest was created, never silently process new content under the old `sourceVersion`. Cancel or create a new job for the new version, or update the manifest under explicit versioning rules. If the embedding model or index generation changed, incomplete chunks from an old job must not move into the new index without a migration workflow.

Example SQL query for chunks needing resumption:

```sql
SELECT job_id, chunk_id, source_id, source_version
FROM rag_index_chunk
WHERE job_id = :jobId
  AND (
      status IN ('PENDING', 'RETRY_WAIT')
      OR (status = 'IN_PROGRESS' AND lease_until < CURRENT_TIMESTAMP)
  )
ORDER BY source_id, chunk_id
FETCH FIRST 100 ROWS ONLY;
```

This is an illustrative query; row-limit syntax and locking semantics depend on your database. In multi-worker deployments, claim atomically rather than running `SELECT` followed by `UPDATE`, or two workers could read and process the same chunk.

## 13. Orchestration Example with Spring AI

Batch processing can be encapsulated in a service. The example below focuses on the boundary between vector writes and checkpointing:

```java
@Service
public class IndexBatchProcessor {

    private final VectorStore vectorStore;
    private final IndexCheckpointRepository checkpoints;

    public IndexBatchProcessor(
        VectorStore vectorStore,
        IndexCheckpointRepository checkpoints
    ) {
        this.vectorStore = vectorStore;
        this.checkpoints = checkpoints;
    }

    public void process(ClaimedBatch batch) {
        List<Document> documents = batch.chunks().stream()
            .map(this::toDocument)
            .toList();

        try {
            vectorStore.add(documents);
            checkpoints.markIndexed(
                batch.jobId(),
                batch.chunkIds(),
                batch.leaseToken()
            );
        } catch (RuntimeException exception) {
            checkpoints.scheduleRetry(
                batch.jobId(),
                batch.chunkIds(),
                batch.leaseToken(),
                classifyError(exception)
            );
            throw exception;
        }
    }

    private Document toDocument(Chunk chunk) {
        return Document.builder()
            .id(chunk.chunkId())
            .text(chunk.text())
            .metadata(Map.of(
                "sourceId", chunk.sourceId(),
                "sourceVersion", chunk.sourceVersion(),
                "indexGeneration", chunk.indexGeneration(),
                "embeddingModelId", chunk.embeddingModelId(),
                "contentHash", chunk.contentHash()
            ))
            .build();
    }
}
```

`ClaimedBatch`, `IndexCheckpointRepository`, `Chunk`, and `classifyError` are illustrative application types, not Spring AI APIs. The example assumes `VectorStore` is configured with the target generation's `EmbeddingModel`. `markIndexed` must validate the lease token and transition only incomplete chunks to `INDEXED`.

In production, do not catch every error and schedule retries identically. Classify errors, check write status when outcomes are ambiguous, and ensure `scheduleRetry` never overwrites an `INDEXED` state verified by another worker. If `vectorStore.add` can partially write, the repository must not mark all chunks succeeded merely because no generic exception was thrown; understand your adapter's contract and add reconciliation.

Additional note: `VectorStore.add(...)` typically invokes the embedding model configured with the vector store before persisting vectors. If the application invokes `EmbeddingModel` beforehand, use the adapter's precomputed-embedding write API or a custom storage layer; avoid accidentally embedding twice.

## 14. Post-Recovery Reconciliation

A job should transition to `COMPLETED` only after verifying conditions. Reconciliation can check:

- Manifest chunk count equals `INDEXED` chunk count for the generation.
- Zero remaining chunks in `PENDING`, `IN_PROGRESS` with valid leases, or unhandled `RETRY_WAIT`.
- `FAILED` chunks handled per policy: fixed and retried, excluded with justification, or approved partial acceptance.
- Every vector carries `sourceId`, `sourceVersion`, `chunkId`, `indexGeneration`, and required access-control metadata.
- No vectors from revoked versions or other generations exist in the active collection.
- Chunk checksums and content match the manifest.

If the vector store supports querying by ID or metadata filter, use it to spot-check critical chunks. For large datasets, reconcile in batches and save a verification report instead of downloading the entire index into application memory.

Final statuses should distinguish:

| Status | Meaning |
|---|---|
| `COMPLETED` | All required chunks written and verified |
| `COMPLETED_WITH_ERRORS` | Job finished under a policy permitting partial success, with errors logged |
| `PAUSED` | Job paused with remaining resumable work |
| `FAILED` | Job cannot proceed without configuration or data fixes |
| `CANCELLED` | Job cancelled via controlled request |

Never mark `COMPLETED` for a job with unindexed required chunks. If the product permits partial indexing, statuses and user-facing indicators must clearly state the indexed data scope.

## 15. Observing Progress and Alerting

To operate resumability, measure both progress and per-stage latency:

| Metric | Meaning |
|---|---|
| `chunks_total` | Total chunks in manifest |
| `chunks_indexed` | Written and verified chunks |
| `chunks_retry_wait` | Chunks waiting to retry |
| `chunks_failed` | Unrecoverable failed chunks |
| `batch_duration` | Time to process a batch |
| `embedding_latency` | Embedding provider latency |
| `vector_write_latency` | Vector store write latency |
| `checkpoint_lag` | Gap between vector write and checkpoint commit |
| `lease_expired_count` | Chunks abandoned by stalled workers |
| `resume_count` | Times the job had to resume after interruption |
| `duplicate_write_count` | Writes encountering an already-existing ID |

Logs should include `jobId`, `batchId`, `chunkId`, `indexGeneration`, `attemptCount`, and correlation IDs. Never log document contents, API keys, or tokens by default. Alert when jobs stall without progress, lease expirations spike, retries exceed thresholds, or failed chunk counts breach policy.

## 16. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Storing only the last batch number in memory | Restarts lose progress or misprocess batches | Persist manifest and checkpoints durably |
| Writing vectors with newly generated random IDs | Retries create duplicate records | Compute deterministic chunk IDs before writing |
| Marking an entire batch succeeded despite partial failure | Job reports complete while index misses data | Track per-chunk results or reconcile by ID |
| Updating checkpoint before vectors are persisted | Job reports complete while vectors are absent | Commit `INDEXED` only after verifying writes |
| Retrying every error indefinitely | Job wastes resources and never terminates | Classify errors, bound retries, and dead-letter |
| Two workers processing the same chunk | Overwrites or inconsistent state updates | Atomic claims, leases, and fencing tokens |
| Ignoring source version checks on resume | Index mixes old and new content | Verify version/hash before processing |
| Sharing checkpoints across two generations | Old-model index state confused with new model | Bind checkpoints to generation and model config |
| Assuming write timeouts always mean failure | Blind retries duplicate vectors | Reconcile IDs before resending |

## 17. Resumability Implementation Checklist

1. Create `jobId`, `indexGeneration`, and an immutable manifest prior to processing.
2. Identify data using `sourceId`, `sourceVersion`, `chunkId`, `contentHash`, and pipeline version.
3. Persist chunk/batch state in durable storage, never solely in worker memory.
4. Claim work via atomic transactions or bounded leases; use fencing tokens if needed against stale workers.
5. Partition batches deterministically and bound size/concurrency per provider and vector store limits.
6. Write vectors with deterministic IDs and verify adapter upsert semantics.
7. Mark `INDEXED` only after write confirmation; reconcile when outcomes are unknown.
8. Classify errors, apply backoff/jitter, cap retries, and dead-letter persistent failures.
9. On restart, claim only missing chunks or expired leases; re-verify version/hash before resuming.
10. Reconcile the manifest against the vector store prior to publishing the generation.
11. Monitor checkpoint lag, retries, lease expirations, batch latency, and failed chunk counts.
12. Test every failure window: pre-embedding, post-embedding, mid-vector-write, and post-write pre-checkpoint.

Resumability does not come from remembering which batch number a worker stopped at. It comes from a manifest with stable identifiers, durably persisted checkpoints, and repeatable vector writes. When Spring AI `VectorStore` is paired with leases, classified retries, and reconciliation, a RAG pipeline can recover from incidents without full re-indexing while preserving data consistency.
