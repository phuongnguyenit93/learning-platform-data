# Memory-Bounded Batch Ingestion and Per-Batch Progress Tracking

When ingesting thousands or millions of documents into a Spring AI `VectorStore`, reading an entire source into a single `List<Document>` and then embedding and storing it in one shot can cause memory spikes, prolong processing time, and allow a minor failure to force the application to restart from scratch. A better approach is breaking ingestion into bounded batches, persisting progress after each batch, and resuming from a checkpoint if the process is interrupted.

A solid batch pipeline must simultaneously control document count, token or byte volume, concurrent task count, and queue capacity. It also requires clear rules for retries, malformed data, duplicate updates, and when progress is committed. In Spring AI, `DocumentReader`, `DocumentTransformer`, `DocumentWriter`, and `VectorStore` provide useful abstractions; source pagination, checkpointing, and batch orchestration are typically owned by the application.

## 1. Why Is Batch Ingestion Needed?

Suppose a system must ingest 500,000 document chunks. If the application reads all data into RAM before calling `VectorStore.add()`, memory may end up holding simultaneously:

- Original content and metadata of every document.
- Documents after cleaning or chunking.
- Strings prepared for dispatch to the embedding provider.
- Output vectors and intermediate objects.
- Write results, logs, and processing states.

At high document volumes, the application can hit `OutOfMemoryError`, constant GC pressure, rising latency, or OS-level container kills. Oversized calls can also breach input count, token, request size, or rate limits of the embedding provider and vector database.

Batch ingestion partitions data into small groups. Each group goes through reading, transformation, embedding, writing, and progress tracking. Once a group completes, its memory can be reclaimed before processing the next group.

```mermaid
flowchart TD
    A[Large data source] --> B[Read a bounded batch]
    B --> C[Normalize and chunk]
    C --> D[Validate data and size]
    D --> E[Generate embeddings / write to VectorStore]
    E --> F{Batch write succeeded?}
    F -- Yes --> G[Save checkpoint and progress]
    G --> H{More data?}
    H -- Yes --> B
    H -- No --> I[Mark ingestion completed]
    F -- No --> J[Retry / quarantine error / stop]
    J --> K[Keep checkpoint at incomplete batch]
```

## 2. Batching Is Not Just a Document Count Limit

A limit of `batchSize = 100` may suffice for short documents, yet fail to guarantee safety when one document spans hundreds of PDF pages or an enormous block of text. Two batches with the same document count can differ dramatically in token count and memory footprint.

At least three limits should be controlled:

| Limit | Purpose | Example |
|---|---|---:|
| Document count | Limit object count in a single batch | 100 documents |
| Total tokens | Limit cost and embedding request size | 40,000 tokens |
| Estimated total bytes | Limit memory and transport payload | 8 MB |

These numbers are configuration examples, not Spring AI or provider defaults. Determine actual values based on your embedding model, vector store, JVM configuration, and real data sizes.

### 2.1. Token-Based Batch Sizing

Embedding providers commonly enforce token limits per input and/or total tokens per request. Therefore, beyond document counts, the application should count tokens using a tokenizer compatible with the model. If no compatible tokenizer is available, use a conservative estimate while verifying against provider limits.

For example, a batch of 50 documents at ~100 tokens each totals only ~5,000 tokens. Another batch of 50 documents at ~4,000 tokens each totals ~200,000 tokens. Both batches have the same document count, yet completely different embedding loads.

### 2.2. Byte-Based Batch Sizing

Token counts control embedding requests, while byte counts control memory and network transport. Vietnamese text, JSON metadata, code, and Unicode strings can occupy different byte counts for similar character counts.

Account for significant metadata alongside transformed content. An application-level byte estimate does not need to equal exact heap object bytes; it serves as an operational threshold to prevent unbounded batch growth.

### 2.3. Controlling Post-Chunking Size

One source document can split into many chunks. Thus, bounding input document counts does not bound output chunk counts. For instance, 20 PDF files can produce thousands of chunks.

The pipeline must bound both source batches and output chunk batches. For very large documents, transformers should emit chunks or bounded chunk groups incrementally rather than assembling a massive in-memory list. A single oversized document must be broken down further, handled separately, or routed to an error quarantine.

## 3. Reading Sources via Pagination or Streaming

### 3.1. Limitations of Reading Everything with DocumentReader

In Spring AI, `DocumentReader` is commonly used to fetch a list of documents via `get()`. This is convenient for small sources or already-bounded documents. However, if a reader materializes the entire list before returning, calling `get()` on a huge source still loads all content into RAM.

Never assume that merely using `DocumentReader` makes a pipeline streaming. Check how each specific reader reads data. For large sources, use a paged reader, paginated queries, continuation-token APIs, or an application-managed batch-reading abstraction.

### 3.2. Cursor-Based Pagination

For databases, keyset pagination is generally more stable than offset pagination when records can be inserted or deleted during ingestion. For example:

```sql
SELECT id, content, updated_at
FROM knowledge_documents
WHERE id > :last_seen_id
  AND id <= :high_water_mark
ORDER BY id
LIMIT :page_size;
```

`last_seen_id` is the last key successfully read; `high_water_mark` is an upper bound locked when an ingestion run starts. This prevents continuously arriving records from causing a run to never terminate. If the source syncs by update timestamp, use a composite cursor like `(updated_at, id)` to handle records sharing the same timestamp.

Cursors must have a deterministic and unique ordering. Offset pagination can work for static sources, yet when data shifts between pages, records can be skipped or read twice due to row drift.

### 3.3. Application-Defined Batch-Reading Abstraction

You can define a dedicated contract to read a group of documents and return the next cursor:

```java
import java.util.List;

public interface DocumentBatchSource {
    SourceBatch readBatch(String cursor, BatchLimits limits);
}

public record BatchLimits(
        int maxDocuments,
        long maxTokens,
        long maxEstimatedBytes) {
}

public record SourceBatch(
        List<Document> documents,
        String nextCursor,
        boolean endOfSource,
        long estimatedTokens,
        long estimatedBytes) {
}
```

This is an application abstraction, not a built-in Spring AI API. Implementations can read from JDBC via keyset pagination, object storage via continuation tokens, message brokers via offsets, or PDF extractors by page. The contract should guarantee returned batches respect agreed limits, except when a single record exceeds limits and is flagged for special handling.

Do not store only a page number if the source can mutate. Cursors should be tied to a source identifier and a version/snapshot so resumption reads the exact dataset that was started.

## 4. Choosing Batch Size and Memory Bounds

Batch size is an operational tuning parameter. Batches that are too small increase call counts, network overhead, and checkpoint writes; batches that are too large increase memory usage, retry duration, and risk of exceeding provider limits.

A rough estimate for peak memory during concurrent processing:

\[
M_{peak} \approx M_{base} + W \times B \times M_{item} + Q \times M_{queued}
\]

Where:

- `M_base`: baseline memory of the JVM and application.
- `W`: number of concurrent workers processing batches.
- `B`: number of documents or chunks held per worker in one batch.
- `M_item`: average memory per item including intermediate copies.
- `Q`: number of batches waiting in the queue.
- `M_queued`: average memory of one queued batch.

This is an estimation model, not an exact heap measurement formula. Increasing workers, batch size, and queue capacity simultaneously can cause memory usage to grow rapidly.

### 4.1. Starting with Sequential Processing

For a new pipeline, sequential batch processing is usually easiest to control:

1. Read a bounded batch.
2. Normalize and transform the batch.
3. Write to the vector store.
4. Update the checkpoint only after the write succeeds.
5. Release references to the batch, then read the next batch.

Only after measuring read, embedding, write, and checkpoint timings should you consider increasing batch size or parallelism. Never add concurrency before knowing which stage is the bottleneck.

### 4.2. Backpressure During Parallel Processing

If reading the source outpaces embedding or vector writes, batches pile up in queues and continue consuming RAM. Backpressure caps how much work is allowed to wait so producers slow down when consumers fall behind.

A common design:

```text
Source reader
    -> bounded queue (capacity = Q)
    -> W embedding/writer workers
    -> VectorStore
    -> checkpoint/progress recorder
```

The queue must have a bounded capacity. In Java, you can use a bounded `BlockingQueue` or a reactive mechanism with backpressure. Avoid unbounded queues during traffic bursts.

When using multiple workers, ensure checkpoints never leap over an incomplete batch. If batch 12 finishes before batch 11, never save batch 12's cursor as the sole marker and skip batch 11 on restart. You can process sequentially, track completion status per batch, or advance the committed cursor only up to the highest contiguous completed batch.

## 5. Recording Per-Batch Progress

Useful progress tracking must answer:

- Which source and version are currently being ingested?
- Up to which cursor or batch has been read?
- How many documents/chunks have been read, written, skipped, or failed?
- Which batch was last written successfully?
- Where can the run resume from?
- Is the job running, completed, or failed?

Never keep only an in-memory percentage counter. When the process restarts or a container is replaced, that state is lost.

### 5.1. Checkpoint Model

A checkpoint can include:

| Field | Meaning |
|---|---|
| `sourceId` | Data source identifier |
| `sourceVersion` | Source version, snapshot, or high-water mark |
| `runId` | Identifier for a single ingestion run |
| `cursor` | Position to resume reading after the committed batch |
| `lastCompletedBatch` | Last completed batch number |
| `documentsRead` | Total documents read |
| `chunksWritten` | Total chunks written successfully |
| `documentsSkipped` | Count of intentionally skipped documents |
| `failedItems` | Count of failed or quarantined items |
| `status` | `RUNNING`, `COMPLETED`, or `FAILED` |
| `updatedAt` | Timestamp when the checkpoint was updated |

Example Java record:

```java
import java.time.Instant;

public record IngestionCheckpoint(
        String sourceId,
        String sourceVersion,
        String runId,
        String cursor,
        long lastCompletedBatch,
        long documentsRead,
        long chunksWritten,
        long documentsSkipped,
        long failedItems,
        String status,
        Instant updatedAt) {
}
```

This is an application-defined data model. It can be stored in PostgreSQL, a job management table, or a task orchestrator. If multiple workers update a checkpoint, use optimistic locking, a version column, or proper locking to prevent overwriting each other's progress.

### 5.2. Critical Rule: Write Before Advancing the Checkpoint

The safe application-level processing order is:

1. Read the batch at the current cursor.
2. Transform and validate the data.
3. Write all documents/chunks in the batch to the vector store.
4. Confirm the write succeeded per the backend contract.
5. Persist the checkpoint with the next cursor and updated counters.

If you save the checkpoint before writing vectors, the process may crash after the checkpoint advances while data remains unwritten; upon restart, that batch would be skipped. If the vector write succeeds and the process crashes before saving the checkpoint, the batch may be reprocessed. The second case is safer when writes are idempotent.

Spring AI's `VectorStore` does not guarantee identical transaction or upsert semantics across all backends. If the checkpoint and vector store live in separate systems, never assume the two operations commit atomically. Design for at-least-once delivery with idempotent writes, or use transactions/outbox patterns where the backend supports them.

## 6. Example Batch Orchestration in Java

The example below illustrates a sequential loop. `DocumentBatchSource`, `CheckpointStore`, `BatchWriter`, and `DocumentBatchTransformer` are application abstractions; `VectorStore` can sit behind `BatchWriter`.

```java
import java.time.Instant;
import java.util.List;

public class BatchIngestionService {

    private final DocumentBatchSource source;
    private final DocumentBatchTransformer transformer;
    private final BatchWriter writer;
    private final CheckpointStore checkpointStore;
    private final BatchLimits limits;

    public BatchIngestionService(
            DocumentBatchSource source,
            DocumentBatchTransformer transformer,
            BatchWriter writer,
            CheckpointStore checkpointStore,
            BatchLimits limits) {
        this.source = source;
        this.transformer = transformer;
        this.writer = writer;
        this.checkpointStore = checkpointStore;
        this.limits = limits;
    }

    public void ingest(String sourceId, String sourceVersion, String runId) {
        IngestionCheckpoint checkpoint = checkpointStore.loadOrStart(
                sourceId, sourceVersion, runId);

        String cursor = checkpoint.cursor();
        long batchNumber = checkpoint.lastCompletedBatch();
        long documentsRead = checkpoint.documentsRead();
        long chunksWritten = checkpoint.chunksWritten();
        long documentsSkipped = checkpoint.documentsSkipped();

        while (true) {
            SourceBatch batch = source.readBatch(cursor, limits);

            if (batch.documents().isEmpty()) {
                if (batch.endOfSource()) {
                    checkpointStore.markCompleted(sourceId, runId, Instant.now());
                    return;
                }
                throw new IllegalStateException("Source returned an empty non-terminal batch");
            }

            List<Document> prepared = transformer.transform(batch.documents());
            writer.write(prepared);

            // Only update cursor after the entire batch has been confirmed successful by the writer.
            batchNumber++;
            documentsRead += batch.documents().size();
            chunksWritten += prepared.size();
            cursor = batch.nextCursor();

            checkpointStore.save(new IngestionCheckpoint(
                    sourceId,
                    sourceVersion,
                    runId,
                    cursor,
                    batchNumber,
                    documentsRead,
                    chunksWritten,
                    documentsSkipped,
                    0,
                    "RUNNING",
                    Instant.now()
            ));

            if (batch.endOfSource()) {
                checkpointStore.markCompleted(sourceId, runId, Instant.now());
                return;
            }
        }
    }
}
```

This is an orchestration example; add constructors, imports, and concrete implementations tailored to your application. `transformer.transform()` must keep its output bounded; if one source batch can expand into too many chunks, use a transformer that emits small sub-groups and writes incrementally rather than holding the full output in RAM. `writer.write()` must return success only after the backend confirms the operation under the contract chosen by the application.

This example intentionally uses a single thread to make commit boundaries clear. When moving to parallel processing, maintain per-batch state and an ordered cursor-commit mechanism rather than blindly committing the cursor of whichever task finishes last.

### 6.1. Wrapping VectorStore as a BatchWriter

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

public final class VectorStoreBatchWriter implements BatchWriter {

    private final VectorStore vectorStore;

    public VectorStoreBatchWriter(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    @Override
    public void write(List<Document> documents) {
        if (documents.isEmpty()) {
            return;
        }
        vectorStore.add(documents);
    }
}
```

`VectorStore.add()` accepts a list of documents to store via the configured adapter. This method does not return a detailed per-document result; if the application needs per-item failure reporting, use an application-layer adapter or writer capable of returning status by ID. Verify how your specific backend behaves when a batch write fails mid-flight.

## 7. Idempotency and Resuming After Errors

A batch may be re-executed due to timeouts, process restarts, or unsaved checkpoints. If a prior write succeeded remotely while the client missed the acknowledgment, retrying can cause duplicate writes.

### 7.1. Stable IDs for Documents and Chunks

IDs should be derived from the source identifier, content version, and logical chunk position. For example:

```text
source:employee-handbook
revision:2026-11
chunk:000042
```

Or a hash key from stable components:

```text
employee-handbook:2026-11:chunk-000042
```

When retrying the same batch, the same document/chunk must produce the exact same ID. When content changes, the revision or content hash should change according to the re-indexing policy.

### 7.2. Stable IDs Alone Do Not Guarantee Idempotency

Backends may handle duplicate IDs differently: updating, skipping, throwing errors, or creating new records depending on the adapter and configuration. Verify the semantics of `VectorStore.add()` on your chosen backend. If upsert is not guaranteed, use a dedicated upsert operation, check/delete existing records, or employ an idempotency-key write mechanism.

### 7.3. Retries with Backoff

Only retry likely transient errors such as timeouts, rate limits, or network errors. Data errors like oversized text, invalid metadata, or wrong vector dimensions must be fixed or quarantined rather than retried indefinitely.

A retry policy should include:

- Maximum retry attempts.
- Exponential backoff and jitter.
- Respecting `Retry-After` if returned by the provider.
- Total retry time budget.
- Logging error codes, batch IDs, and attempt counts.
- Never advancing the checkpoint until the batch write is confirmed successful.

If a batch fails due to one bad document, you can split the batch to isolate the offending item. Keep IDs stable while splitting and rewriting so duplicate records are not created.

## 8. Partial Failures and Dead Letter Queues

Not every error should halt the entire ingestion job. Errors can be classified as:

| Error Category | Examples | Handling |
|---|---|---|
| Transient errors | Timeouts, rate limits, dropped connections | Bounded retries |
| Data errors | Empty documents, encoding errors, oversized text | Quarantine, fix, or skip per policy |
| Configuration errors | Dimension mismatch, wrong model, incompatible filter/schema | Stop pipeline and fix configuration |
| Permission errors | Unauthorized source read or vector write | Stop affected scope and fix permissions |
| Backend errors | Vector database unavailable or schema errors | Bounded retries or pause batch |

### 8.1. Dead Letter Queue

Documents that cannot be processed after allowed retries can be written to a quarantine area (dead letter queue, DLQ). Each error record should store:

- Source ID and document/chunk ID.
- Source version and batch ID.
- Error category, error code, and sanitized message.
- Retry count and last attempt timestamp.
- Next action status.

Avoid storing full sensitive content in error logs unnecessarily. Store a reference key pointing back to the original source along with enough context to reprocess.

### 8.2. When Can the Checkpoint Advance When Items Fail?

This depends on your data quality policy:

- **Strict batch:** advance the checkpoint only when every item succeeds. One bad item forces the batch to retry or stop.
- **Quarantine-and-continue:** failed items are durably written to the DLQ, valid items succeed, and the checkpoint records both the cursor and quarantined item state.

Never silently drop failed documents and advance the cursor as if all data were ingested. Progress reports must separate `written`, `skipped`, and `failed/quarantined`.

## 9. Progress Monitoring and Observability

Progress is more than a completion percentage. Track metrics that reveal bottlenecks and estimate remaining duration:

| Metric | Meaning |
|---|---|
| `ingestion_batches_total` | Number of batches processed |
| `ingestion_documents_read_total` | Number of documents read |
| `ingestion_chunks_written_total` | Number of chunks written successfully |
| `ingestion_documents_skipped_total` | Number of skipped documents |
| `ingestion_items_failed_total` | Number of failed or quarantined items |
| `ingestion_tokens_total` | Total tokens sent to the embedding model |
| `ingestion_batch_duration` | Processing duration of one batch |
| `ingestion_queue_depth` | Number of waiting batches |
| `ingestion_retry_total` | Number of retries |
| `ingestion_checkpoint_age` | Time elapsed since the last checkpoint |

Attach `runId`, `sourceId`, `batchNumber`, and `cursor` to logs to trace an ingestion run. Avoid putting document content, access tokens, or sensitive metadata into high-cardinality metric labels.

A progress view might display:

```text
Run: handbook-2026-11
Status: RUNNING
Source: employee-handbook.pdf
Batches completed: 42 / 80 (estimated)
Documents read: 4,200
Chunks written: 8,760
Skipped: 3
Quarantined: 1
Embedding tokens: 2,450,000
Last checkpoint: 2026-11-28T10:30:00Z
```

Total batch count is only an estimate if the source can change or post-transform chunk counts are unknown beforehand. Clearly label progress percentages when they are estimates.

## 10. Source Updates and Re-Running Ingestion

A pipeline must handle not only initial ingestion, but also new documents, modified documents, and deleted documents.

### 10.1. Incremental Sync

You can query sources by `updatedAt` or a change sequence, provided you handle records sharing the same timestamp and replication lag. A composite cursor `(updatedAt, id)` or change data capture (CDC) helps prevent missed events.

### 10.2. Revision-Based Re-Indexing

When content changes, assign a new revision and new chunk IDs according to your chosen strategy. Once the new revision is written and verified, switch active status to the new revision and then delete the old revision. A blue-green rollout prevents windows where the vector store lacks documents or mixes two versions.

### 10.3. Handling Deletions

When a source document is deleted, detect the deletion event and remove associated chunks by `parentId` or source key. Without tombstone handling, stale vectors can still surface in retrieval even after the original document is no longer valid.

## 11. Common Batch Ingestion Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Reading entire source into RAM | OOM and GC spikes | Paginate or stream reads |
| Limiting only by document count | A batch with a few huge documents still blows RAM/tokens | Add token and byte limits |
| Transformer expands into too many chunks | Output swells after reading | Cap output chunks and emit small groups |
| Unbounded queue | Producer fills heap when consumer slows down | Use bounded queue and backpressure |
| Saving checkpoint before write | Risk skipping unsaved batches | Write successfully before advancing checkpoint |
| Unstable cursor | Skipped or duplicate reads when source changes | Keyset cursor, snapshot, or high-water mark |
| Non-idempotent retries | Duplicate records or corrupted overwrites | Stable IDs and backend-verified upserts |
| Workers finishing out of order | Checkpoint skips incomplete batches | Commit cursor in order or track per-batch state |
| Dropping errors silently | Inaccurate completion reports | DLQ and separate skipped/failed counters |
| Logging only percentages | Cannot resume after restart | Persist durable checkpoints and cursors |
| Not tracking token usage | Unexplained cost spikes | Log tokens, batch duration, and provider errors |

## 12. Recommended Implementation Workflow

1. **Identify source and snapshot:** choose source ID, version, high-water mark, and cursor rules.
2. **Set batch bounds:** document count, tokens, bytes, and output chunk size.
3. **Read boundedly:** use keyset pagination, continuation tokens, or a streaming reader.
4. **Transform and validate:** clean, chunk, validate metadata, and check token limits.
5. **Write idempotently:** use stable IDs and verified upsert semantics.
6. **Persist checkpoints:** only after the batch write succeeds or all failures are durably quarantined per policy.
7. **Control retries:** separate transient errors from data/configuration errors.
8. **Track progress:** batches, documents, chunks, tokens, retries, queue depth, and checkpoint age.
9. **Resume after interruption:** restore source version and last committed cursor.
10. **Reconcile upon completion:** compare read, written, skipped, failed counts, and actual chunk count in the vector store.

## 13. Pre-Production Checklist

- [ ] Large sources are never loaded wholly into RAM.
- [ ] Batches are bounded by document count, tokens, and bytes.
- [ ] Post-chunking size is also bounded.
- [ ] Dedicated handling exists for oversized single documents.
- [ ] Queue depth and worker count have explicit bounds.
- [ ] Cursors are stable and tied to a source version/snapshot.
- [ ] Checkpoints are persisted durably after batch writes.
- [ ] Retries use backoff, attempt caps, and error classification.
- [ ] Writes are idempotent under verified backend semantics.
- [ ] A DLQ or item quarantine workflow is in place.
- [ ] Separate counts are reported for read, written, skipped, and failed items.
- [ ] Recovery after process restart loses no data.
- [ ] Memory, token usage, queue depth, batch duration, and latency are measured.
- [ ] Post-ingestion count reconciliation runs after completion.

## 14. Key Takeaways

- Batch ingestion bounds how much data is held and processed at one time.
- Limiting document count alone is insufficient; add token, byte, and post-transform chunk limits.
- `DocumentReader.get()` may return a full list; for large sources, use proper pagination or streaming readers.
- Backpressure and bounded queues prevent producers from building memory-exhausting backlogs.
- Checkpoints should store cursor, source version, batch number, and progress counters.
- Advance checkpoints only after batch data is written successfully or failures are durably quarantined per policy.
- Retries can re-run batches; use stable IDs and idempotent writes.
- Spring AI `VectorStore` is a storage/search abstraction; transactions, upserts, and partial error handling depend on the adapter/backend.
- Tracking tokens, chunk counts, batch durations, and errors optimizes both cost and operability.

A reliable ingestion pipeline not only gets data into the vector store, but also controls memory, accurately records completed work, and recovers safely from failures. Combining bounded batching, checkpointing, and idempotency enables Spring AI applications to process large data sources in an observable, recoverable, and scalable manner.
