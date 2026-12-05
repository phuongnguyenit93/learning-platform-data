# Batch Writing and Verifying Persisted Document Counts

In a Retrieval-Augmented Generation (RAG) application built with Spring AI, after documents are read, normalized, split into chunks, and enriched with metadata, the pipeline needs to write those chunks to a vector store for retrieval. Writing one chunk at a time usually creates many requests, increasing latency and communication overhead. Writing all data in a single request, on the other hand, can exceed payload size limits, vector count limits, processing timeouts, or embedding provider limits.

Batch writing balances throughput and resource usage. However, a successful write call alone does not prove that every document was properly saved. The application needs to know the expected chunk count, accepted chunk count, number of records actually present in the index, which batches failed, and how to handle requests that time out when the backend may already have persisted the data.

Spring AI provides the `VectorStore` abstraction for adding a list of `Document` objects. Batching behavior, embedding limits, upsert semantics, consistency guarantees, and record-counting APIs depend on the chosen vector store and provider. This lesson covers organizing batch writes, controlling errors, and reconciling persisted document counts in an operable, debuggable ingestion pipeline.

## 1. Where Does Batching Fit in the Indexing Flow?

A source document is typically split into multiple chunks. Each chunk becomes a `Document` carrying content, an ID, and metadata. The vector store may generate embeddings for the documents and store the vectors, text, and metadata in the index.

```mermaid
flowchart TD
    A[Source document] --> B[Reader and normalization]
    B --> C[Chunking and metadata]
    C --> D[Validate chunk contract]
    D --> E[Partition list into batches]
    E --> F[VectorStore.add(batch)]
    F --> G[Embedding and index write]
    G --> H[Reconcile per-batch results]
    H --> I[Verify persisted record count]
    I --> J[Mark ingestion complete]
```

Three units should be distinguished:

- **Source document:** the file or business record uploaded by a user or synced by a system.
- **Chunk/Document:** the unit of content embedded and stored in the vector store. One source document can produce many chunks.
- **Batch:** a group of chunks sent in a single write call. A batch is a transport and processing unit, not necessarily an atomic transaction unit.

For example, 120 PDF files might produce 3,600 chunks. If each batch holds 100 chunks, the pipeline needs to send 36 batches. When checking the record count in the vector store, the number to reconcile is 3,600 chunks (or the count of valid chunks after validation), not 120 PDF files.

## 2. Writing Document Lists with Spring AI

`VectorStore` provides an operation to add a list of `Document` objects. At a basic usage level:

```java
List<Document> chunks = documentPipeline.createChunks(sourceDocuments);
vectorStore.add(chunks);
```

The `add` call takes a list of documents. Depending on the implementation, the Spring AI vector store may call the embedding model and send data to the backend in its own way. For large datasets, the application should proactively partition the list into appropriately sized batches rather than relying on an implementation to handle all limits automatically.

Example of partitioning the list at the application layer:

```java
static <T> List<List<T>> partition(List<T> items, int batchSize) {
    if (batchSize <= 0) {
        throw new IllegalArgumentException("batchSize must be greater than 0");
    }

    List<List<T>> batches = new ArrayList<>();
    for (int start = 0; start < items.size(); start += batchSize) {
        int end = Math.min(start + batchSize, items.size());
        batches.add(List.copyOf(items.subList(start, end)));
    }
    return batches;
}

List<List<Document>> batches = partition(chunks, 100);
for (List<Document> batch : batches) {
    vectorStore.add(batch);
}
```

This is an example of in-memory batching. The value 100 is illustrative only; batch size should be determined by system limits and benchmark measurements. For very large datasets, avoid holding every file, extracted text, and chunk list in memory before splitting. Instead, stream or process document by document, enqueue chunks, and write batches incrementally.

### 2.1. Application-level batching vs. provider batching

A pipeline can have multiple independent batching layers:

| Layer | Grouped Data | Limits to Watch |
|---|---|---|
| Ingestion worker | Chunks queued for indexing | Memory, concurrency count, and processing time |
| Embedding model | Text awaiting vectorization | Input count, tokens per input, total tokens, and request limits |
| Vector store adapter | Vectors, text, and metadata to write | Record count, payload bytes, request size, and rate limits |
| Backend storage | Records written to the index | Throughput, shards/partitions, write capacity, and consistency |

A batch of 100 documents at the application layer does not mean the embedding provider receives all 100 inputs in one request. The adapter may sub-batch according to model or backend limits. Conversely, a batch with few documents containing long text segments can still exceed token or payload limits.

Do not configure purely by document count. Monitor total tokens, total bytes, and metadata size as well. For documents of varying lengths, use a dual limit: maximum document count and maximum estimated payload/token budget per batch.

## 3. Choosing an Appropriate Batch Size

Batch size directly affects throughput, latency, memory usage, and failure recovery.

**Batches that are too small** increase request count, connection overhead, authentication overhead, and total ingestion duration. **Batches that are too large** increase memory consumption, payload size, single-request duration, timeout risk, and the amount of data needing reprocessing on failure.

Start from the lowest limit among the involved systems, then measure under realistic load. For example:

| Test Config | Documents per Batch | Purpose |
|---|---:|---|
| A | 25 | Small baseline, easy to observe errors |
| B | 50 | Test throughput as size increases |
| C | 100 | Evaluate efficiency with larger batches |

These values are test starting points, not fixed recommendations. Check the official limits of your embedding model and vector database. Measure average latency, p95/p99, error rates, tokens, payload size, memory, and successful write rate.

### 3.1. Factors to consider

- **Embedding limits:** number of texts per call, max tokens per text, and total tokens per request.
- **Vector store limits:** max vectors per upsert, max payload size, and API timeouts.
- **Chunk length:** 100 short chunks differ significantly from 100 long chunks.
- **Metadata:** large metadata increases request size and storage cost.
- **Concurrency:** multiple parallel workers can exceed rate limits even when individual batches are valid.
- **Retryability:** large failed batches widen the scope that must be verified or resent.
- **Visibility delay:** some backends take time before new records appear in queries or count APIs.

### 3.2. Tuning through measurement

Increase batch size incrementally in a test environment with representative data. If throughput stops rising while p95 latency or error rate climbs, larger batches offer no benefit. If the embedding provider enforces token limits, group chunks by both count and estimated tokens rather than only slicing fixed counts via `List.subList`.

When documents vary widely in size, build batches until hitting either threshold: max document count or estimated token/payload budget. Separately guard against a single document that already exceeds limits; a batcher cannot make an oversized input valid just by setting batch size to one.

## 4. Preparing Data Before Writing

Do not place chunks into a batch without validating the data contract. At minimum, each chunk requires:

- A non-empty ID that is unique within the index scope.
- Non-null content meeting indexing criteria.
- `document_id` and `document_version` to trace back to the source document.
- Positional metadata such as page, section, or chunk index if citations are needed.
- Authorization metadata such as tenant and access group if the knowledge base enforces access partitioning.
- Size within embedding and storage limits.

Example pre-batch validation:

```java
void validateIndexDocuments(List<Document> documents) {
    Set<String> ids = new HashSet<>();

    for (Document document : documents) {
        if (document.getId() == null || document.getId().isBlank()) {
            throw new IllegalArgumentException("Document is missing ID");
        }
        if (!ids.add(document.getId())) {
            throw new IllegalArgumentException("Duplicate Document ID");
        }
        if (document.getText() == null || document.getText().isBlank()) {
            throw new IllegalArgumentException("Document has no content");
        }
        if (!document.getMetadata().containsKey("document_id")) {
            throw new IllegalArgumentException("Missing document_id");
        }
    }
}
```

This is an illustrative check. Depending on source type, you may also require version, tenant, source URI, and position. Do not write sensitive content into exceptions or logs. For access-controlled data, halt before writing if required metadata is missing or invalid; never allow unprotected vectors without filter fields into the index.

## 5. Batch Writing with Progress Tracking

When ingestion spans thousands or millions of chunks, track per-batch status. A progress record can store:

| Field | Meaning |
|---|---|
| `ingestion_id` | Identifies the entire ingestion run |
| `batch_id` | Identifies the batch within the run |
| `document_count` | Number of chunks sent in the batch |
| `first_document_id`, `last_document_id` | ID range for investigation, if meaningful |
| `status` | `PENDING`, `WRITING`, `SUCCEEDED`, `FAILED`, or `UNKNOWN` |
| `attempt` | Attempt count |
| `started_at`, `completed_at` | Processing timestamps |
| `error_code` | Standardized error code containing no secrets |

A simple orchestration pattern:

```java
for (int index = 0; index < batches.size(); index++) {
    List<Document> batch = batches.get(index);
    BatchRecord record = batchTracker.start(ingestionId, index, batch.size());

    try {
        vectorStore.add(batch);
        batchTracker.succeeded(record.batchId());
    }
    catch (RuntimeException exception) {
        batchTracker.failed(record.batchId(), classify(exception));
        throw exception;
    }
}
```

`batchTracker` and `classify` are application-defined components. This example shows progress recording and does not yet include retries, backoff, or handling timeouts with unknown outcomes. In production systems, batch state must be persisted durably so workers can resume after a process restart.

Do not track only a `processed++` counter. A batch can fail after some records are written, or a request can time out even though the backend finished processing it. The `UNKNOWN` state models cases where the outcome cannot yet be determined instead of arbitrarily marking success or failure.

## 6. Error Handling, Retries, and Idempotency

Batch writes over a network can encounter auth errors, rate limits, timeouts, embedding failures, metadata schema errors, or storage failures. Each category requires different handling.

| Error Category | Example | Handling Strategy |
|---|---|---|
| Data error | Empty text, wrong metadata type, duplicate ID | Put batch or document into data-error state; fix source before retrying |
| Auth/permission error | Expired API key, missing write permissions | Stop worker and fix configuration/permissions |
| Rate limit | HTTP 429 or quota exceeded | Reduce concurrency, wait per provider guidance, then bounded retry |
| Transient error | Network blip, overloaded service | Retry with exponential backoff and jitter |
| Ambiguous timeout | Client received no response | Reconcile IDs in backend before deciding to resend |
| Configuration error | Vector dimension mismatch with collection | Stop batch and fix configuration/index |
| Permanent single-document error | Content exceeds limits or unsupported | Quarantine that document; do not retry indefinitely |

### 6.1. Why are stable IDs required?

A request may be written successfully by the backend while the response is lost on the return path. The worker sees a timeout and resends the batch. If each write generates a new random ID, data can be duplicated. Using stable IDs with a backend that supports ID-based upserts allows the retry to update the same record instead of creating duplicates.

Chunk IDs should be derived from the document, version, and segment identifier, for example:

```text
policy-hr-042:v7:section-4.2:chunk-0003
```

This is only an illustrative convention. Ensure IDs do not expose sensitive data, stay within backend length/character limits, and remain deterministic across retries of the same content. If the chunking algorithm changes, the pipeline version or content hash may need to be included in the ID or version metadata.

### 6.2. Bounded retries

Retries should target potentially transient errors, with a max attempt count, increasing wait times, and jitter so multiple workers do not retry simultaneously. Do not retry data errors or authentication errors indefinitely. On rate limits, honor `Retry-After` if returned by the provider and throttle send rates.

Do not wrap the entire ingestion in one coarse retry loop without checkpoints. If batch 35 fails after 34 batches succeeded, the pipeline should resume from the unresolved batch after reconciliation rather than regenerating all 34 prior batches.

### 6.3. Batches are not inherently atomic transactions

A `vectorStore.add(batch)` call does not guarantee every backend writes all-or-nothing. Some implementations fail at the request level, some backends return per-item results, and some only acknowledge that the operation was accepted. Check the specific adapter's semantics.

If the backend does not report per-item results, reconcile by ID or metadata after an error to determine which records exist. Never assume an entire batch was not saved solely because the client caught an exception.

## 7. Verifying Persisted Document Counts

This is a critical verification step after batch writing. Distinguish at least three counts:

1. **Expected:** the number of valid chunks the pipeline intends to index.
2. **Submitted/accepted:** the number of chunks sent or acknowledged by the API.
3. **Persisted/visible:** the number of records actually saved by the backend and observable via inspection or query APIs.

These three numbers can differ. A successful API response may only confirm request receipt; the backend may process asynchronously. A count API may lag due to eventual consistency. If records already existed and the operation is an upsert, the index count will not grow by the number of submitted chunks.

### 7.1. There is no single universal count API across every VectorStore

Spring AI's `VectorStore` abstraction focuses on document operations such as add, delete, and similarity search. Do not assume every implementation provides a `count()` method with identical semantics.

To verify counts, use the appropriate backend observability mechanism:

- The vector database's statistics/count API.
- Querying by `ingestion_id`, `document_id`, or `document_version` if the backend supports metadata filter/count.
- An index management table or dedicated repository maintained by the application.
- Checking existence for a list of IDs via a native API or an application-built verification adapter.

Do not run `similaritySearch` with an arbitrary query and treat the returned result count as the total record count. Similarity search is constrained by top-K, similarity thresholds, and filters; it is not a full index count.

### 7.2. Reconciling by ingestion ID

Attach the same `ingestion_id` to the metadata of every chunk in a run. After writing, use the backend's native API to count records carrying that `ingestion_id`. This is useful when an index holds data from multiple runs or multiple documents.

Example of an application-defined verification contract:

```java
public interface IndexInspector {
    long countByIngestionId(String ingestionId);

    Set<String> findExistingIds(Collection<String> documentIds);
}
```

`IndexInspector` is not a standard Spring AI API; it is an internal port implemented by a vector database adapter using native count or query APIs. If the backend does not support metadata-filtered counts, the adapter can verify by ID or rely on a reliably synchronized state-tracking table.

### 7.3. Count reconciliation example

```java
long expected = indexedChunks.size();
long persisted = indexInspector.countByIngestionId(ingestionId);

if (persisted != expected) {
    throw new IndexingVerificationException(
        "Chunk count in index does not match expected count"
    );
}
```

This snippet assumes `ingestion_id` exclusively represents the chunk set of the run under verification and that the backend has reached a consistent-read state. If the index may contain prior records with the same ingestion ID due to retries or upserts, compute `expected` over the set of unique IDs rather than summing submission attempts.

For eventually consistent backends, verify after a wait interval or bounded polling. Never use an unbounded wait loop. Record the time from API acceptance until counts or queries observe the records; this is also an important operational metric.

## 8. Verifying IDs and Metadata, Not Just Totals

Matching the total record count to `expected` is not enough to prove data correctness. For example, an index might contain 100 records where some chunks were duplicated under different IDs and others are missing; the total could still equal 100 if old data was not cleaned up.

A stronger reconciliation workflow can verify:

- Number of unique IDs in the input list.
- Number of IDs confirmed or found by the backend.
- Missing IDs and extra IDs compared to the planned batch.
- `ingestion_id`, `document_id`, `document_version`, and tenant on stored records.
- Positional metadata needed for citations.
- Content hashes if the system needs to confirm data was not miswritten.

Example of comparing ID sets:

```java
Set<String> expectedIds = indexedChunks.stream()
    .map(Document::getId)
    .collect(Collectors.toSet());

Set<String> existingIds = indexInspector.findExistingIds(expectedIds);

Set<String> missingIds = new HashSet<>(expectedIds);
missingIds.removeAll(existingIds);

if (!missingIds.isEmpty()) {
    indexingTracker.markNeedsReconciliation(ingestionId, missingIds);
}
```

This example uses an application-defined inspection port. Backends may cap the number of IDs per query, so `findExistingIds` may itself need batching. Do not log full content or sensitive metadata for missing IDs; store IDs and error codes under access policies.

## 9. Handling Updates and Upserts

When a document is updated, the pipeline usually generates new chunks and writes them again. If the vector store supports ID-based upsert, writing with the same ID can replace the existing record; if IDs change, old data may remain and surface during retrieval.

One usable strategy:

1. Identify the `document_id` and new version.
2. Generate chunks with stable IDs scoped to the version.
3. Write chunks into a new index or versioned data partition.
4. Reconcile IDs, metadata, and counts.
5. Flip the new version status to active.
6. Delete or deactivate chunks of the old version per retention policy.

For systems that must avoid availability gaps during updates, use collection/version aliases or an active-version metadata flag. Details depend on the backend. Avoid deleting old data before the new data is verified if doing so could leave the knowledge base unable to serve queries.

If updating via upsert under the same IDs, remember the index count may stay unchanged even when content changes. Therefore, checking `persisted == expected` is only valid when the run's semantics are clear. To confirm updated content, check version/hash fields or read back representative IDs.

## 10. Controlling Concurrency and Throughput

Writing multiple batches in parallel can boost throughput, but excessive concurrency easily triggers rate limits, exhausts connection pools, raises latency, and strains the embedding provider. Start with a small worker count, measure load, and scale up gradually.

Operational principles:

- Cap the number of batches writing concurrently.
- Apply backpressure when queues grow faster than processing speed.
- Separate concurrency limits for the embedding provider and the vector database if the two services have different quotas.
- Use connection pools and timeouts sized for batch requests.
- Never hold a business database transaction open while waiting on embedding or vector store calls.
- Write checkpoints after each verified batch so work can resume after a restart.

If using a message queue, a worker can consume a batch, write to the index, and then acknowledge the message. Design for at-least-once delivery: messages may be redelivered, making stable IDs and idempotent operations essential.

## 11. Observing and Reporting Indexing Status

Each ingestion run should carry a correlation ID across the reader, chunking, embedding, and vector store write stages. Useful metrics include:

| Metric | Meaning |
|---|---|
| `documents_expected` | Valid chunks expected to be written |
| `documents_submitted` | Chunks sent to the vector store |
| `documents_persisted` | Chunks confirmed present in the index |
| `batches_total` / `batches_succeeded` / `batches_failed` | Batch write progress |
| `batch_latency_ms` | Processing time per batch |
| `embedding_tokens` | Tokens consumed for embedding if reported by provider |
| `payload_bytes` | Write request payload size |
| `retry_count` | Number of retries |
| `reconciliation_missing` | Number of IDs not found during reconciliation |
| `visibility_delay_ms` | Time from submission until records become readable |

Do not log full chunk content, prompts, or sensitive details. Use `ingestion_id`, `batch_id`, controlled document IDs, error codes, and aggregate metrics for investigation. If sample data must be saved, mask sensitive fields and restrict access.

Ingestion status can be modeled as:

| Status | Condition |
|---|---|
| `PENDING` | Request created but no batch written yet |
| `RUNNING` | At least one batch is processing |
| `PARTIAL` | Some batches succeeded while others failed or have unknown outcomes |
| `VERIFYING` | All batches submitted and currently reconciling with the index |
| `COMPLETED` | ID set and metadata meet verification criteria |
| `FAILED` | Unrecoverable error under policy |
| `NEEDS_RECONCILIATION` | Exact count or persisted content cannot yet be confirmed |

Only transition to `COMPLETED` when verification criteria are met. If the backend only acknowledges request receipt and offers no persistence check, name the status to reflect actual confirmation level rather than claiming full persistence.

## 12. Common Issues and How to Investigate

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Batch writes frequently time out | Batch too large, heavy payload, or overloaded backend | Measure payload, batch latency, p95, and provider limits |
| Fewer records than expected | Partial batch failure, chunk limit hit, or wrong count filter | Cross-check batch tracker and ID sets |
| More records than expected | Retries created new IDs, old data unpurged, or count includes other runs | Filter by ingestion/version and check unique IDs |
| Request succeeds but queries miss data | Backend processes asynchronously or index not yet refreshed | Measure visibility delay and check provider semantics |
| Retries create duplicates | Unstable IDs or backend does not upsert by ID | Inspect ID generation, upsert API, and retry policy |
| One failed batch halts entire ingestion | Missing checkpoints or error classification | Check per-batch state and resume logic |
| Count matches but retrieval is wrong | Wrong text, embeddings, or metadata | Inspect text, version, filters, and representative queries |
| Unusual spike in embedding cost | Duplicate ingestion, overly tiny chunks, or repeated retries | Compare checksums, IDs, token usage, and retry counts |

When investigating, trace a single `ingestion_id`: input chunk count, batch plan, per-batch status, sent requests, backend responses, existing ID set, and verification queries. This distinguishes batching bugs, write errors, visibility lag, and data defects.

## 13. Recommended Implementation Workflow

When implementing batch writes for Spring AI RAG, follow this sequence:

1. Determine valid chunk count after validation and attach `ingestion_id`.
2. Generate stable chunk IDs from document and version.
3. Identify token, input-count, payload, and concurrency limits across providers.
4. Choose an initial batch size and partition by both item count and data size.
5. Write each batch via `VectorStore.add` and persist progress state durably.
6. Classify errors, apply bounded retries, and mark `UNKNOWN` on ambiguous timeouts.
7. After writing, reconcile using a backend-appropriate count or ID-check API.
8. Verify metadata, versions, and representative retrieval queries.
9. Mark ingestion complete only after verification criteria pass.

Record batch size, Spring AI version, embedding model, vector store provider, parser version, and chunking configuration. Changing any of these factors can alter throughput, chunk count, and storage behavior.

## 14. Hands-on Exercise

Suppose an ingestion run produces 2,450 chunks from 75 source documents. The system plans to write 100 chunks per batch into the vector store.

Design and test these scenarios:

1. Calculate the number of batches to send and the chunk count in the final batch.
2. Select the metadata needed to accurately count chunks belonging to this ingestion run.
3. Define stable ID generation so retries do not create duplicates.
4. Handle the case where batch 8 times out even though the backend may have succeeded.
5. Reconcile the expected count against the count by `ingestion_id` or ID set in the backend.
6. Distinguish a lagging count due to eventual consistency from genuinely missing records.
7. Design the ingestion state when 24 batches are verified successful and the final batch still has an unknown outcome.

Then try changing the batch size from 100 to 50 in a test environment. Compare throughput, p95 latency, retry count, payload size, embedding tokens, and time until all records become queryable. Choose the configuration based on measurements rather than a single run's total wall-clock time.

## Conclusion

Batch writing helps Spring AI RAG applications index more efficiently, but batch size must align with embedding limits, payload budgets, vector store constraints, and recovery capabilities. Validate data before writing, use stable IDs, track per-batch state, apply bounded retries, and reconcile results once the backend makes records observable. Submitted document count does not equal persisted chunk count; verify counts or ID sets using provider-appropriate mechanisms and confirm metadata and retrievability before marking ingestion complete.
