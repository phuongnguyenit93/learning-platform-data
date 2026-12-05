# Handling Partially Failed Batches and Preserving Written Results

In a Spring AI ingestion pipeline, a batch of documents typically passes through multiple steps: reading sources, normalizing content, chunking, calling `EmbeddingModel`, writing vectors along with metadata into `VectorStore`, and updating processing status. A batch can contain dozens or hundreds of chunks; if even a single step encounters a timeout, rate limit, database error, or abrupt worker termination, the batch's state can become ambiguous.

The hardest part is not simply retrying. The system must know which parts completed, which parts have not run, and which parts have an uncertain outcome. Retrying the whole batch without stable identifiers can duplicate already-written data. Marking the entire batch succeeded when only part was saved leaves documents missing. Deleting old data too early allows a failed ingestion to break retrieval.

This article explains how to design recoverable ingestion: tracking per-chunk state, persisting durable checkpoints, using stable IDs and idempotent operations, verifying ambiguous writes, scoping transactions properly, and recovering batches without losing results that were already written successfully.

## 1. Where Do Partial Failures Occur?

A batch is not always an end-to-end atomic operation. Within a single `VectorStore.add(...)` request, the adapter may call the embedding provider and then write data to the backend. If the pipeline adds parsing, chunking, enrichment, or reranking steps, each step introduces its own failure boundary.

Common scenarios:

- One oversized chunk is rejected by the embedding provider while other chunks are valid.
- The provider returns HTTP 429 or times out after processing part of the request.
- Embeddings succeed, but writing to the vector database fails.
- The database commits, but the connection drops before the application receives the response.
- A multi-record batch insert fails because one element has invalid metadata.
- A worker restarts after writing vectors but before updating its checkpoint.
- Retries run concurrently on two workers and process the same chunk simultaneously.
- A new batch is partially written, yet the system switches the active version before the remaining chunks finish.

Therefore, a `batch=FAILED` status is insufficient to describe what happened to each document. Progress must be tracked at the chunk level or the smallest independently recoverable unit of work.

## 2. Distinguishing Succeeded, Failed, and Unknown Outcomes

A timeout does not necessarily mean the write operation failed. For example, PostgreSQL may have committed the transaction while the connection closed before the client received the acknowledgment. If the application assumes a timeout definitely means unwritten and resends under a new ID, duplicate data will appear.

At least three outcome groups should be distinguished (plus lifecycle states):

| Status | Meaning | Action |
|---|---|---|
| `SUCCEEDED` | Operation confirmed complete | Do not rerun if fingerprint is unchanged |
| `FAILED_RETRYABLE` | Known incomplete and error is recoverable | Retry with backoff and bounds |
| `FAILED_PERMANENT` | Data or configuration error that will not self-heal | Route to dead-letter; requires data/config fix |
| `UNKNOWN` | Cannot determine whether backend committed | Reconcile by ID before retrying |
| `PENDING` | Not yet started | Eligible for queueing |
| `IN_PROGRESS` | Worker currently processing | Check lease/heartbeat if worker stops responding |

`UNKNOWN` is a critical state. Never automatically convert every timeout into `FAILED_RETRYABLE`, because blind retries can create duplicates or overwrite newer data.

## 3. Tracking State at the Document and Chunk Levels

One source document can produce many chunks. Storing status only on the parent document prevents the system from knowing which chunks wrote successfully. Model a parent ingestion job and child items.

Example job fields:

| Field | Purpose |
|---|---|
| `jobId` | Identifies a single ingestion run |
| `sourceId` | Identifies the source document |
| `sourceVersion` | Source version being processed |
| `corpusGeneration` | Target generation/index |
| `status` | Aggregate job status |
| `createdAt`, `updatedAt` | Track job lifecycle |
| `lastErrorCode` | Most recent error category, containing no secrets |

Example per-chunk fields:

| Field | Purpose |
|---|---|
| `chunkId` | Stable chunk ID within the generation |
| `contentHash` | Detects changes to chunk content |
| `embeddingConfigHash` | Model and vector generation configuration |
| `status` | Processing state of the chunk |
| `attemptCount` | Number of attempts |
| `nextAttemptAt` | Next eligible retry timestamp |
| `leaseOwner`, `leaseUntil` | Worker currently holding processing rights |
| `lastErrorCode` | Classifiable error code |
| `storedAt` | Timestamp when storage was confirmed |

Job status is aggregated from its child items. For example, a job is marked `SUCCEEDED` only when every required chunk is `STORED` or in a policy-permitted terminal state. Do not mark a job successful merely because a batch request returned without verifying the required items.

## 4. Designing a Per-Chunk State Machine

A simple state machine can look like this:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> EMBEDDING
    EMBEDDING --> READY_TO_WRITE: embedding succeeded
    EMBEDDING --> FAILED_RETRYABLE: transient error
    EMBEDDING --> FAILED_PERMANENT: invalid input/model
    READY_TO_WRITE --> WRITE_IN_PROGRESS
    WRITE_IN_PROGRESS --> STORED: write confirmed
    WRITE_IN_PROGRESS --> UNKNOWN: timeout / connection lost
    WRITE_IN_PROGRESS --> FAILED_RETRYABLE: confirmed not committed
    UNKNOWN --> STORED: reconciliation found matching record
    UNKNOWN --> READY_TO_WRITE: confirmed record absent
    FAILED_RETRYABLE --> PENDING: retry time reached
    FAILED_PERMANENT --> DEAD_LETTER
    STORED --> [*]
    DEAD_LETTER --> [*]
```

States such as `EMBEDDING`, `READY_TO_WRITE`, `WRITE_IN_PROGRESS`, `UNKNOWN`, `STORED`, and `DEAD_LETTER` pinpoint the exact recovery point. You can simplify this if your implementation does not separate embedding and persistence, while still preserving the ability to distinguish `UNKNOWN` from confirmed failure.

State transitions must be conditionally guarded. For instance, a worker may transition a chunk from `PENDING` to `EMBEDDING` only if it acquires the lease; an old worker must not overwrite a new worker's state after its lease expires.

## 5. Writing Checkpoints Before and After External Calls

Checkpoints must reside in durable storage, such as an ingestion management database. In-memory variables or logs are insufficient to recover after a process restart.

A safe sequence:

1. Persist the item in `PENDING` state.
2. Worker acquires a lease and updates status to `EMBEDDING`.
3. Call the embedding provider.
4. If embedding succeeds, persist `READY_TO_WRITE` along with the fingerprint or required artifact reference.
5. Before writing vectors, persist `WRITE_IN_PROGRESS`.
6. Execute the write to the vector store.
7. Once the outcome is confirmed, persist `STORED` and `storedAt`.
8. Aggregate job status from its items.

If a worker crashes after step 6 but before step 7, the item remains in `WRITE_IN_PROGRESS` or becomes `UNKNOWN` once the lease expires. A recovery worker must reconcile against the backend by stable ID before resending the write.

Checkpoints should not be written only at the very end of a whole batch. If a batch has 100 chunks and a worker stops after 70 are saved, per-chunk or small-group checkpoints allow resuming from the unfinished items.

## 6. Separating Embedding and Persistence into Two Failure Boundaries

`VectorStore.add(List<Document>)` is a convenient API: the application passes documents in and the vector store handles embedding and storage according to its implementation. However, a single API call does not guarantee that every adapter is atomic or returns per-document success details.

For pipelines requiring fine-grained recovery control, split the two steps:

1. Use `EmbeddingModel` to generate vectors for prepared inputs.
2. Persist vectors and metadata via an application persistence adapter inside a transaction suited to the backend.

Example abstraction:

```java
public interface VectorRecordRepository {
    void upsertBatch(List<EmbeddedChunk> chunks);
    Set<String> findStoredIds(Set<String> chunkIds);
}

public record EmbeddedChunk(
        String chunkId,
        String content,
        Map<String, Object> metadata,
        float[] embedding) {}
```

`VectorRecordRepository` is an application-defined interface, not a standard Spring AI API. With PGvector, an implementation can use JDBC/`JdbcTemplate` to write multiple vectors in one transaction. With another backend, the repository uses its corresponding API.

If you continue using `VectorStore.add`, inspect the concrete implementation: how it batches, how it handles duplicate IDs, transaction boundaries, and behavior when one element fails. Do not infer guarantees from the method name `add`.

## 7. Transactions Only Protect Operations Within the Same Database

An embedding provider is typically an external HTTP service, whereas a vector store may be PostgreSQL or a standalone service. There is no shared ACID transaction spanning an HTTP embedding call and a database write.

A sound structure is:

- Call the embedding provider outside any database transaction.
- Once vectors are obtained, start a short transaction to write vectors and required persistence state.
- Commit the transaction.
- Update the job checkpoint using a reconcilable design if checkpoints and vector records live in different stores.

Example using Spring's transaction manager for application-managed persistence:

```java
import org.springframework.transaction.support.TransactionTemplate;

public class TransactionalVectorWriter {

    private final TransactionTemplate transactionTemplate;
    private final VectorRecordRepository repository;

    public void persist(List<EmbeddedChunk> chunks) {
        transactionTemplate.executeWithoutResult(status ->
                repository.upsertBatch(chunks));
    }
}
```

This snippet assumes the repository and transaction manager participate in the same database transaction. Never place an embedding provider call inside a long-running transaction; doing so holds connections and locks during network waits, reducing concurrency capacity.

If checkpoints live in a different database from the vector store, the two commits remain non-atomic. In that case, use an outbox, reconciliation, or the `UNKNOWN` state to recover when one side succeeds before the other updates.

## 8. Using Stable IDs and Idempotency Keys

Safe retries require a way to recognize the same unit of work across executions. Chunk IDs should be derived deterministically from source, version, generation, and logical position; never generate a fresh random UUID on every retry.

An idempotency key can be derived from:

```text
idempotencyKey = hash(
    sourceId + sourceVersion + generationId + chunkIdentity
)
```

If embedding configuration changes, you can include `embeddingConfigHash` in the key or create a new generation. The choice depends on your vector versioning policy.

Principles:

- The same source version and generation must produce the same chunk ID.
- Retries must never create a new logical record merely because a worker ran again.
- Upsert must overwrite the exact record matching that ID if the backend supports those semantics.
- If the backend does not support upsert, use a controlled check-and-write mechanism.
- Do not use a content-only hash as the ID if two distinct positions can hold identical text that must be managed independently.

`VectorStore` supports adding and deleting documents through a common abstraction, but how an adapter handles existing IDs depends on the implementation. Verify backend semantics before relying on upsert for idempotency.

## 9. Recovering When a Write Outcome Is UNKNOWN

The trickiest case is a client timeout during a write. The database may have committed, or it may not have committed. Never immediately retry using a new ID.

Reconciliation workflow:

1. Mark the item `UNKNOWN` and retain its ID, content hash, embedding config hash, and batch/run ID.
2. Query the vector store by stable ID or via a managed repository to inspect the record.
3. If the record exists and the fingerprint matches, transition the item to `STORED`.
4. If the record exists with a different fingerprint, do not blindly overwrite; inspect version/generation and resolve the conflict.
5. If confirmed absent, return the item to `READY_TO_WRITE` for retry.
6. If the backend cannot confirm definitively, keep `UNKNOWN`, retry reconciliation later, or escalate to operations.

Not every `VectorStore` exposes a read-by-ID API. A dedicated repository or native vector database API may be needed for verification. If verification is unavailable, deterministic IDs and idempotent upserts become even more critical.

## 10. Handling a Batch Containing One Failing Element

Suppose a batch has 20 chunks. The provider or vector store reports an error without identifying which element caused it. One strategy is reducing batch size to isolate the faulty item.

Handling options:

- **Retry whole batch:** suitable only when the error is confirmed transient and the operation is idempotent.
- **Binary split:** if a batch fails due to an invalid element, split the batch in half to locate the failing group.
- **Per-item fallback:** once a batch is small enough that it cannot be split further, try chunks individually and mark the failing item separately.
- **Controlled skip:** apply only if business rules allow optional documents to be omitted; always log skipped items.
- **Dead-letter:** move permanently failing items to an investigation queue without blocking independent items.

Example batch-splitting algorithm:

```text
process(batch):
  try:
    write(batch)
    mark all items STORED
  catch retryable error:
    retry batch with backoff if idempotent
  catch item-specific or unknown error:
    if size(batch) > 1:
      split batch into left and right
      process(left)
      process(right)
    else:
      classify single item
      retry, verify, or send to dead-letter
```

Do not apply binary splitting blindly to every error type. Credential, schema, dimension, or database-unavailable errors are systemic; shrinking batches will not resolve the root cause and only increases load.

## 11. Error-Type Retries and Backoff

The retry policy should classify errors before deciding to retry.

| Error | Classification | Action |
|---|---|---|
| HTTP 429 / temporary quota | Retryable | Honor `Retry-After`, back off, and reduce concurrency |
| HTTP 5xx from provider | Usually retryable | Exponential backoff with jitter, bounded attempts |
| Timeout, connection drop | Potentially `UNKNOWN` | Reconcile before rewriting |
| Input exceeds token limit | Permanent for current input | Split chunk or route to dead-letter |
| Invalid credentials | Configuration failure | Fail fast on retries, alert operations |
| Dimension mismatch | Configuration/schema failure | Stop job and fix model/schema |
| Invalid metadata | Data failure | Quarantine failing item and record reason |
| Database deadlock | Usually retryable | Retry small transaction with backoff |
| Missing schema/table | Configuration/migration failure | Halt writes and fix migration |

A retry policy needs:

- Maximum attempt count.
- Exponential backoff and jitter.
- Overall job deadline.
- Respect for provider retry hints when present.
- Concurrency caps so retries do not trigger a request storm.
- Separation of item-level errors from system-wide errors.

Never retry infinitely. Once limits are exceeded, record the state and move the item to dead-letter or an operator-pending state.

## 12. Dead-Letter Queue for Unrecoverable Errors

A dead-letter queue (DLQ) holds items that exceeded the retry policy or encountered errors requiring intervention. A DLQ record should store:

- `sourceId`, `sourceVersion`, `chunkId`, `generationId`.
- `jobId`, `batchId`, `attemptCount`.
- `errorCode`, `errorCategory`, timestamp of most recent error.
- Text/config fingerprints for reconciliation.
- Reference to the protected source data or artifact.
- Remediation status and assigned operator/worker.

There is no need to copy raw document text into the DLQ if content may be sensitive; storing IDs or safe references is usually enough to reconstruct it. Once fixed, an operator can replay the item with the same idempotency key or create a new version/generation depending on the root cause.

A DLQ is not a place to forget data. Maintain dashboards for item counts, item ages, error categories, and recovery rates; define SLAs for failures impacting critical documents.

## 13. Retaining Written Results When Part of a Batch Fails

A key rule: never delete chunks that were already saved successfully just because another chunk in the same job failed.

For example, a document has 50 chunks; 47 are written, 2 are retrying, and 1 has a data error. Keep the 47 written chunks in staging/an inactive generation while continuing to retry the 2 chunks and handling the remaining one in the DLQ. Activate the generation with eligible chunks only if business policy permits partial availability.

When updating a document that already has an active version, keep the old generation until the new generation finishes or meets acceptance criteria. Avoid deleting the old generation before new data is verified.

For documents where every chunk is mandatory to preserve meaning, activate only when all required chunks are `STORED`. For documents where partial omissions are acceptable, explicitly define completeness criteria, such as required chunk ratios or critical section lists.

## 14. Using Generations to Prevent Mixed States

When ingesting a new version of a document, write into a new generation instead of mutating the live serving generation directly.

Workflow:

1. Keep generation A in `ACTIVE` state.
2. Create generation B in `BUILDING` state.
3. Write each chunk into B and update checkpoints independently.
4. Retry failed items and verify `UNKNOWN` items.
5. Evaluate completeness and run a smoke search.
6. Switch B to `ACTIVE` via a controlled cutover operation.
7. Retain A for a rollback window.
8. Delete A after the retention window expires.

```mermaid
flowchart TD
    A["Generation A ACTIVE"] --> B["Create Generation B BUILDING"]
    B --> C["Write batches and checkpoint each chunk"]
    C --> D{"Any unfinished items?"}
    D -- "Yes" --> E["Retry / verify UNKNOWN / DLQ"]
    E --> C
    D -- "No" --> F["Check completeness and smoke search"]
    F --> G{"Meets policy?"}
    G -- "No" --> H["Keep A, repair or abort B"]
    G -- "Yes" --> I["Cutover B to ACTIVE"]
    I --> J["Keep A for rollback"]
    J --> K["Purge A per retention"]
```

If using a shared table, every query must filter for the active generation. If using separate tables/collections, the routing service must switch consistently across instances. Do not allow some instances to read the new generation while others read the old one unexpectedly.

## 15. Leases and Preventing Two Workers from Processing the Same Item

In multi-worker systems, two workers picking up the same chunk can cause duplicate writes or corrupted status updates. Use time-bounded leases:

- Workers claim items via an atomic database operation.
- Store `leaseOwner` and `leaseUntil`.
- Workers renew leases while actively processing.
- If a worker crashes, the lease expires and another worker claims the item.
- Before persisting results, the worker confirms it still holds the lease or uses a version/fencing token.

In-memory locks alone are insufficient across multiple instances. Database claims can use optimistic locking, `SELECT ... FOR UPDATE SKIP LOCKED`, or an equivalent queue mechanism. Exact SQL and semantics depend on your job management schema.

Fencing tokens or version counters prevent a stale worker from writing status after a new worker has acquired the lease. Checking only lease expiration without a version condition still allows a slow old worker to finish late and overwrite newer state.

## 16. Keeping Checkpoints and Vector Records Aligned

If checkpoints and vector records reside in the same PostgreSQL database, a single transaction can span both updates when sharing the same transaction manager and connection context. However, if the vector store is an external service or checkpoints live in another database, no shared transaction exists.

When atomic commits are impossible:

- Write processing intent to a durable job/outbox before calling the backend.
- Write vectors using idempotent IDs.
- Verify the vector record.
- Update the checkpoint to `STORED`.
- Run periodic reconciliation to detect records that have vectors without completed checkpoints and vice versa.

Reconciliation should be bounded, instrumented with metrics, and logged. Avoid scanning the entire vector store too frequently if costly; scope scans by generation, run ID, or time window.

## 17. Orchestration Example with Per-Chunk State

The following example illustrates separating chunk processing and checkpoints. The repository interfaces are application abstractions, not standard Spring AI APIs.

```java
enum ChunkStatus {
    PENDING,
    EMBEDDING,
    READY_TO_WRITE,
    WRITE_IN_PROGRESS,
    STORED,
    UNKNOWN,
    FAILED_RETRYABLE,
    DEAD_LETTER
}

record ChunkWork(
        String chunkId,
        String text,
        Map<String, Object> metadata,
        String contentHash,
        String embeddingConfigHash) {}

interface ChunkCheckpointRepository {
    boolean claim(String chunkId, String workerId);
    void markReadyToWrite(String chunkId, String contentHash);
    void markWriteInProgress(String chunkId);
    void markStored(String chunkId);
    void markUnknown(String chunkId, String errorCode);
    void markRetryable(String chunkId, String errorCode, Instant nextAttemptAt);
    void markDeadLetter(String chunkId, String errorCode);
}
```

A worker can process each chunk as follows:

```java
void process(ChunkWork work) {
    if (!checkpointRepository.claim(work.chunkId(), workerId)) {
        return;
    }

    try {
        checkpointRepository.markReadyToWrite(
                work.chunkId(), work.contentHash());
        checkpointRepository.markWriteInProgress(work.chunkId());

        vectorStore.add(List.of(toDocument(work)));

        checkpointRepository.markStored(work.chunkId());
    }
    catch (TimeoutException ex) {
        checkpointRepository.markUnknown(
                work.chunkId(), "VECTOR_WRITE_TIMEOUT");
    }
    catch (RetryableIngestionException ex) {
        checkpointRepository.markRetryable(
                work.chunkId(), "TEMPORARY_FAILURE", nextAttempt());
    }
    catch (Exception ex) {
        checkpointRepository.markDeadLetter(
                work.chunkId(), classify(ex));
    }
}
```

This is illustrative pseudocode; `TimeoutException`, `RetryableIngestionException`, `Instant`, `List`, `VectorStore`, `toDocument`, `nextAttempt`, and `classify` must be defined/imported according to your application. Crucially, a `vectorStore.add` timeout is marked `UNKNOWN` rather than assuming unwritten. Before retrying, a recovery worker must verify the record by `chunkId` and fingerprint.

In production implementations, mark `STORED` only after the write is confirmed or reconciled. If `VectorStore.add` returns normally while the adapter processes asynchronously, verify the adapter's completion guarantees.

## 18. Measuring and Alerting on Recovery Health

Useful metrics for ingestion reliability:

| Metric | Meaning |
|---|---|
| `ingestion.jobs.succeeded` | Count of completed jobs |
| `ingestion.jobs.partial` | Count of jobs with unfinished items |
| `ingestion.chunks.stored` | Count of chunks confirmed stored |
| `ingestion.chunks.unknown` | Count of chunks with ambiguous write outcomes |
| `ingestion.chunks.retry` | Count of chunks waiting to retry |
| `ingestion.chunks.dead_letter` | Count of chunks routed to DLQ |
| `ingestion.retry.attempts` | Retry counts by error type |
| `ingestion.reconciliation.mismatch` | Mismatches between checkpoints and backend |
| `ingestion.recovery.duration` | Job recovery duration |

Dashboards should display the age of `UNKNOWN` items, items retrying for too long, batch failure rates, and stored chunk counts versus expected totals. Alerts should prioritize items affecting the active generation or high-criticality documents.

Do not use `chunkId`, `sourceId`, `jobId`, or `traceId` as high-cardinality metric tags. Those identifiers belong in controlled logs or traces. Do not log raw document text, secrets, or sensitive metadata in error logs.

## 19. Testing Recovery and Partial Failures

Do not test only happy-path cases. Actively simulate failures at every failure boundary:

| Scenario | Expected Result |
|---|---|
| Provider rejects one oversized input | Item is quarantined; other chunks proceed |
| Provider returns 429 | Backoff, throttle rate, and bounded retries |
| Embedding succeeds but database fails | Item stays pending write; no duplicates on retry |
| Database commits but client times out | Item becomes `UNKNOWN`, reconciled by ID before retry |
| Worker crashes after write before checkpoint | New worker verifies record then updates to `STORED` |
| One invalid item in a batch | Splits batch or handles item individually; preserves written results |
| Two workers claim the same chunk | Only one worker holds a valid lease/fencing token |
| Checkpoint database temporarily unavailable | Does not declare job succeeded; reconciliation resolves drift |
| New generation missing required chunks | Does not cut over to new generation |
| DLQ item repaired and replayed | Same ID/version handled idempotently or intentionally creates new generation |

Integration tests should run against real test vector stores/backends to verify ID, upsert, delete, and transaction semantics. Mocks are suitable only for verifying retry decisions and state transitions; mocks do not prove database commits or adapter atomicity.

## 20. Common Design Mistakes

- **Marking an entire batch succeeded after a single call:** misses failed items or ambiguous writes.
- **Retrying a whole batch with new IDs:** creates duplicates for chunks already written.
- **Treating timeouts as definite failures:** risks duplicate writes when the backend committed.
- **Storing checkpoints only in RAM:** loses progress on worker restart.
- **Wrapping HTTP embedding calls inside a transaction:** holds connections/locks too long without providing true distributed transactions.
- **Deleting old data before the new generation completes:** degrades live search results.
- **Lacking a dead-letter queue:** permanently failing items retry endlessly or disappear from tracking.
- **Unbounded retries or concurrency:** causes retry storms and overloads the backend.
- **Assuming all VectorStore implementations share identical upsert/transaction semantics:** different adapters handle IDs and batches differently.
- **Never reconciling checkpoints against the vector store:** management state and actual data gradually drift apart.

## 21. Implementation Checklist

- [ ] Stable job IDs and chunk IDs tied to source/version/generation.
- [ ] Durable per-chunk state, not just batch state.
- [ ] Clear distinction between `FAILED_RETRYABLE`, `FAILED_PERMANENT`, and `UNKNOWN`.
- [ ] Checkpoints saved before and after key failure boundaries.
- [ ] Workers claim items via leases or safe concurrency controls.
- [ ] Retries have backoff, jitter, attempt caps, and deadlines.
- [ ] Write operations have verified idempotent semantics.
- [ ] `UNKNOWN` outcomes are reconciled by ID/fingerprint before retrying.
- [ ] Transactions span only operations within the same resource manager.
- [ ] DLQ and replay workflow exist after fixing root causes.
- [ ] Written results are preserved; active generations are not deleted before cutover.
- [ ] Reconciliation runs between checkpoints and the vector backend.
- [ ] Metrics, logs, and alerts cover retries, unknowns, DLQ, and recovery duration.
- [ ] Tests simulate worker crashes, post-commit timeouts, and partial failures.

## 22. Workflow for Handling a Partially Failed Batch

1. Split the batch into chunks with stable IDs and persist `PENDING` state.
2. Workers claim each chunk via a lease and record `IN_PROGRESS`.
3. Generate embeddings and persist `READY_TO_WRITE` upon success.
4. Write vectors with idempotent IDs, marking `WRITE_IN_PROGRESS` before the call.
5. On write success, confirm the record and transition the chunk to `STORED`.
6. On timeout or lost connection, transition the chunk to `UNKNOWN` and reconcile before retrying.
7. On temporary errors, retry with backoff; on data/configuration errors, route to DLQ.
8. Keep `STORED` chunks intact; reprocess only unfinished items.
9. Mark the job/generation complete only when defined completeness criteria are met.
10. Promote the new generation to active after smoke tests; retain the old generation for rollback.
11. Run periodic reconciliation to detect drift between checkpoints and the vector store.

Ingestion reliability comes not from retrying every error, but from knowing exactly which parts succeeded and recovering the rest. With Spring AI, `EmbeddingModel` and `VectorStore` provide the core operations, while the application adds checkpoints, stable IDs, retry policies, and reconciliation aligned with backend semantics. By clearly separating confirmed failures from ambiguous outcomes, preserving written chunks, and cutting over generations only once criteria are satisfied, a pipeline can recover from partial failures without losing data or creating duplicates.

## References

- [Spring AI – VectorStore API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI – EmbeddingModel API](https://docs.spring.io/spring-ai/reference/api/embeddings.html)
- [Spring Framework – Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
- [PostgreSQL – Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html)
- [AWS Builders' Library – Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/)
