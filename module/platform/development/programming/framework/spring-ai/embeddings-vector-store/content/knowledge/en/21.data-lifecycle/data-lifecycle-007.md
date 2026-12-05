# Building a New Index in Parallel, Switching Queries, and Maintaining a Rollback Plan

When changing the embedding model, vector dimensions, chunking strategy, metadata, or search configuration, an application often has to rebuild its vector index. Deleting the active index before loading new data can leave the system unable to retrieve anything for an extended period. Loading can also fail mid-way, leaving behind an incomplete index that is hard to recover.

A safer implementation is creating a new index generation alongside the currently serving generation. The application keeps reading from the old index while ingesting data and syncing changes into the new index. After verifying completeness, retrieval quality, and responsiveness, the system shifts query traffic to the new generation through a reversible routing change. The old index is retained for a defined rollback window.

In Spring AI, `VectorStore` provides a common API for adding documents, running similarity search, and deleting vectors. How separate namespaces, collections, tables, or indexes are created depends on the backend, such as PGvector or another vector database. Therefore, the application architecture must explicitly manage index generations and routing, and each `VectorStore` configuration must be bound to the corresponding storage location and embedding configuration for that generation.

## 1. Why Build in Parallel?

A vector index is more than a collection of vectors. Retrieval results also depend on many decisions made during data preparation:

- Embedding model, model version, provider, and vector dimensions.
- Text normalization, parser, and preprocessor.
- Chunk size, overlap, ID generation rules, and metadata attachment.
- Distance metric, index configuration, and metadata filters.
- Document schema version and access control rules by tenant, owner, or project.

If any of these factors change, old and new data may no longer be compatible. For example, vectors produced by two different embedding models should not be mixed in the same search space merely because they share the same dimension count. Similarly, when changing dimensions, the backend may require a new schema or table.

Building in parallel creates two clear scopes:

| Generation | Role | Typical Status |
|---|---|---|
| `generation-17` | Index currently serving queries | `ACTIVE` |
| `generation-18` | Index being built and validated | `BUILDING`, then `READY` |

During the transition, the old index continues serving users. The new index receives an initial data snapshot plus changes occurring after the snapshot point. Once readiness criteria are met, the application switches the active generation pointer to the new index. If issues appear after switching, the pointer can be reverted to the old index while operations investigates.

## 2. Index Generation Architecture

Each generation should have a stable identifier and a record describing how it was built. You can store the manifest in the business database:

```text
IndexGeneration
  generation_id          = generation-18
  status                 = BUILDING
  vector_store_location  = embeddings_v18
  embedding_model        = embedding-model-b
  embedding_dimensions   = 1024
  chunking_version       = chunk-v4
  metadata_schema        = metadata-v3
  distance_metric        = cosine
  source_snapshot        = 2026-11-29T00:00:00Z
  source_change_position = 845120
  indexed_documents      = 0
  last_applied_position  = 845120
  created_at             = 2026-11-29T00:02:00Z
```

This structure is illustrative; actual data types and field names are decided by the application. The manifest tells operations which data source built the index, which embedding configuration it uses, and up to which change position it has processed.

Commonly used states:

| Status | Meaning |
|---|---|
| `BUILDING` | Loading snapshot or processing new changes |
| `CATCHING_UP` | Loaded bulk data and catching up to the change stream |
| `VALIDATING` | Verifying completeness, quality, and performance |
| `READY` | Meets criteria to receive query cutover |
| `ACTIVE` | Selected as the primary serving generation |
| `RETIRED` | Stopped serving, but retained for rollback or reconciliation |
| `FAILED` | Cannot proceed; requires investigation or recreation |

An overall deployment diagram:

```mermaid
flowchart TD
    SRC[Source data store] --> SNAP[Snapshot at mark W0]
    SRC --> OUTBOX[Outbox or CDC]
    SNAP --> BUILD[Batch loading and embedding]
    BUILD --> NEW[(New generation index)]
    OUTBOX --> REPLAY[Replay changes after W0]
    REPLAY --> NEW
    OLD[(Current generation index)] --> READ[Query routing]
    NEW --> CHECK[Validation and canary]
    CHECK --> SWITCH[Switch active generation pointer]
    SWITCH --> READ
    READ --> CLIENT[Application]
    OLD --> ROLLBACK[Rollback if needed]
    ROLLBACK --> READ
```

The old and new indexes must have independent storage scopes, such as two collections, two tables, or two namespaces. If two generations share one table, there must be a reliable generation partitioning mechanism and every query must filter for the right generation. For incompatible dimension or schema changes, separating tables or collections is usually easier to control.

## 3. Capturing a Snapshot and Recording New Changes

This is the most critical step to prevent the new index from missing data while the source continues changing.

### 3.1. Locking the Snapshot Watermark W0

Suppose the source data has a monotonically advancing change stream. The system must establish a consistent position `W0` so it knows what point in time the snapshot reflects. Depending on the data platform, this position can be a transaction snapshot, log sequence number, CDC offset, or watermark generated by an outbox mechanism.

General workflow:

1. Create the new index generation in `BUILDING` status.
2. Pin the snapshot and change position `W0` using the source store's consistency mechanism.
3. Start retaining or consuming every change positioned after `W0`.
4. Read all documents belonging to the snapshot and load them into the new generation.
5. Replay events after `W0` in order or by each document's version.

If the system reads the snapshot using ordinary pagination while data is continuously updated, pages can duplicate or skip records. Use an appropriate transaction snapshot, CDC mechanism, or versioned query with consistency guarantees. Never treat `updated_at` alone as an absolute watermark if clock drift, timestamp resolution, or concurrent write transactions can misorder same-timestamp updates.

### 3.2. Using Transactional Outbox or CDC

With a transactional outbox, the application writes business changes and events within the same database transaction. Workers read the outbox and update the index generations requiring synchronization. If a process stops after the source transaction commits, the event remains available for reprocessing.

Example event payload:

```json
{
  "eventId": "evt-845121",
  "aggregateType": "document",
  "aggregateId": "doc-2048",
  "aggregateVersion": 12,
  "operation": "UPSERT",
  "sourcePosition": 845121
}
```

Deletion events should be represented with a tombstone or a `DELETE` operation so the new generation can delete the corresponding document even if the initial snapshot still contained the old version. Do not remove an event from the outbox simply because one generation finished processing it if another generation still needs that event.

When starting a migration, the system must guarantee no gap between the snapshot and the event stream. For example, if the snapshot is pinned at `W0`, the consumer must start from the position immediately after `W0`; events arriving before the snapshot finishes must be retained or replayable. Log retention must be long enough to finish loading and catching up.

## 4. Loading Data into the New Generation

### 4.1. Pinning Processing Configuration

Before loading, lock down the parser, chunker, embedding model, ID generation rules, and metadata schema in the manifest. If configuration changes mid-way, the same generation can end up containing data created under different rules. When configuration must change, create another new generation or mark the current generation `FAILED` and restart through a controlled workflow.

Example of a document converted into `Document` objects with metadata:

```java
import java.util.Map;
import org.springframework.ai.document.Document;

Document chunk = new Document(
        "Normalized passage content...",
        Map.of(
                "document_id", "doc-2048",
                "tenant_id", "tenant-42",
                "chunk_number", 3,
                "chunking_version", "chunk-v4",
                "source_version", 12
        )
);
```

Authorization fields like `tenant_id` must be populated from verified source data, never taken directly from user-submitted content. If access filtering is needed at query time, the new generation's metadata must preserve the required fields per the defined schema.

### 4.2. Using Stable IDs and Recording Checkpoints

A load run can be interrupted after the vector store wrote data but before the worker recorded its checkpoint. Upon restart, the same document may be processed again. Therefore, write operations must be repeatable safely.

Vector IDs should be deterministically derived from components such as `documentId`, document version, and chunk identifier. For example:

```text
vectorId = hash(documentId + sourceVersion + chunkIdentity)
```

If two generations reside in separate collections, the same vector ID can exist independently in each collection. If sharing a table with `generation_id` metadata, the ID must be unique across the table, such as by incorporating the generation into the key.

Do not assume every `VectorStore.add(...)` implementation shares identical upsert semantics. Check your backend's behavior and provide a matching idempotent write adapter. Some backends overwrite by ID, some throw errors on existing IDs, and some have a separate upsert mechanism.

Example batch writer at the Spring AI level:

```java
import java.util.List;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

public class GenerationBatchWriter {

    private final VectorStore targetStore;
    private final BatchCheckpointRepository checkpoints;
    private final IdempotentVectorWriter idempotentWriter;

    public GenerationBatchWriter(
            VectorStore targetStore,
            BatchCheckpointRepository checkpoints,
            IdempotentVectorWriter idempotentWriter) {
        this.targetStore = targetStore;
        this.checkpoints = checkpoints;
        this.idempotentWriter = idempotentWriter;
    }

    public void writeBatch(String generationId, String batchId,
                           List<Document> documents) {
        if (checkpoints.isCompleted(generationId, batchId)) {
            return;
        }

        // Adapter uses write semantics matching the selected backend.
        idempotentWriter.write(targetStore, documents);

        // Checkpoint only after the backend confirms the batch was written.
        checkpoints.markCompleted(generationId, batchId);
    }
}
```

`BatchCheckpointRepository` and `IdempotentVectorWriter` are application-implemented components. This example demonstrates the order to preserve: check the checkpoint, write vectors, and only then mark complete. If vector writing succeeds while checkpointing fails, a rerun will rewrite the same batch; the adapter must ensure repeated writes do not create duplicates or corrupt content.

Checkpoints should store generation, batch or document, source version, chunk count, checksum, status, attempt count, and processing timestamp. When a batch fails, the worker can retry that batch instead of rerunning the entire snapshot.

### 4.3. Handling Updates and Deletes During Build

While the snapshot is loading, a document may be edited or deleted. Two common approaches:

- Load the snapshot first, then replay events after `W0` in order and by source version.
- Run a continuous sync worker applying events to the new generation as snapshot data loads, with fencing to prevent older versions from overwriting newer ones.

In both approaches, store `aggregateVersion` or the source version. If a version 11 event arrives late after version 12, the worker must not let version 11 content overwrite newer vectors. For deletions, tombstones must carry a version so a late-arriving upsert event cannot resurrect a deleted document.

If chunking changes, an update can change both chunk count and chunk identifiers. The workflow must delete old chunks belonging to that document in the new generation before or alongside writing the new chunk set via a recoverable operation. Never leave old chunks behind to appear alongside new chunks in search results.

## 5. Catching Up Changes and Confirming Readiness

Once the snapshot completes, transition status to `CATCHING_UP`. The consumer processes outbox or CDC events up to the latest position. A key metric is the lag between the source's current change position and the new generation's `last_applied_position`.

A generation can move to `VALIDATING` when:

- All snapshot batches have completed.
- No documents or batches remain in an unhandled error state.
- Events after `W0` have replayed up to the target watermark.
- Document counts, chunk counts, and checksums match the pipeline's calculation rules.
- No errors exist around dimensions, schema, required metadata, or permissions.

### 5.1. Completeness Checks

Counting vectors in the backend is only one signal. Vector count can differ from document count because each document yields multiple chunks, some documents are filtered out by policy, or some documents produce no embeddable content. Compare across multiple levels:

| Verification Level | Comparison Example |
|---|---|
| Source documents | Total documents in snapshot and processing status |
| Pipeline | Succeeded, deliberately skipped, retrying, or failed documents |
| Chunks | Expected vs. written chunk counts per document |
| Vector store | Vector counts by generation, tenant, and schema |
| Incremental changes | Events received, applied, retried, and dead-lettered |

Checksums can be computed from document IDs, source versions, normalized content, or chunk ID lists. The calculation must be deterministic and stored alongside the manifest. If a checksum relies on counts alone, two different datasets with the same item count can still pass verification.

### 5.2. Retrieval Quality Checks

The new index must be evaluated with a representative query set. Run identical queries against the old and new indexes, then compare:

- Recall@K or metrics suited to the evaluation dataset.
- Top-result relevance, document ordering, and empty-result query rate.
- p50, p95, p99 latencies, throughput, and error rates.
- Behavior of metadata filters, tenant isolation, and access controls.
- Quality when combined with retrieval, reranking, or downstream processing steps.

If the embedding model changed, queries used to test the new generation must be embedded using the model corresponding to that generation. Never take query vectors from the old model and feed them directly to the new index just because both vectors have the same dimensions.

The evaluation set should cover common queries, hard queries, multilingual queries if supported, filtered queries, and zero-match cases. Evaluate both high-volume tenants and low-volume tenants to detect partitioning bugs or imbalance.

## 6. Switching Queries to the New Generation

### 6.1. Routing Through an Active Generation Pointer

The application should have a single source of truth indicating which generation is serving. This pointer can live in a control table, managed configuration, or coordination service. Updating the pointer must be atomic so instances never observe a half-switched state.

Application-layer routing example:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class RoutedVectorSearchService {

    private final ActiveGenerationRepository activeGenerationRepository;
    private final Map<String, VectorStore> storesByGeneration;

    public RoutedVectorSearchService(
            ActiveGenerationRepository activeGenerationRepository,
            Map<String, VectorStore> storesByGeneration) {
        this.activeGenerationRepository = activeGenerationRepository;
        this.storesByGeneration = storesByGeneration;
    }

    public List<Document> search(String query, int topK) {
        String generationId = activeGenerationRepository.getActiveGeneration();
        VectorStore store = storesByGeneration.get(generationId);
        if (store == null) {
            throw new IllegalStateException(
                    "VectorStore not found for the active generation");
        }

        SearchRequest request = SearchRequest.builder()
                .query(query)
                .topK(topK)
                .build();
        return store.similaritySearch(request);
    }
}
```

`ActiveGenerationRepository` is an application abstraction. `storesByGeneration` holds preconfigured `VectorStore` instances per generation. Each store must point to the right storage namespace and use the matching embedding model. Specific bean wiring depends on your backend and Spring AI version.

In multi-step retrieval systems, read the generation once at the start of the request and keep that choice for the entire request. If a search flow calls multiple stores or multiple similarity searches, re-reading the pointer mid-request can mix results from the old generation with results from the new generation.

### 6.2. Atomic Pointer Switch

When using a relational database, a control record can store `active_generation` and `version`. Cutover executes via an atomic update statement or a short version-checked transaction. Conceptual example:

```sql
UPDATE vector_index_control
SET active_generation = 'generation-18',
    version = version + 1,
    changed_at = CURRENT_TIMESTAMP
WHERE control_id = 'default'
  AND active_generation = 'generation-17'
  AND version = 42;
```

The application considers cutover successful only when exactly one row is updated. The version condition prevents a stale process from accidentally overwriting a newer routing decision. Across multiple instances, provide cache refresh or configuration event propagation so all instances pick up the new pointer within a bounded window.

Query caches and retrieval result caches should include `generationId` in the cache key. If caches key solely on query text, results from the old generation may keep returning after cutover. Explicitly define TTLs and cache invalidation when switching generations.

### 6.3. Canary and Phased Rollout

Before shifting all queries, route a small share of requests to test the new generation. Select a sticky canary group by user, tenant, or request key so the same user does not flip back and forth between two indexes. You can also run shadow queries: send queries to the new generation to measure quality while still returning responses from the active generation.

During the canary phase, monitor each generation separately:

- Error rates and timeouts.
- p95/p99 latency and throughput.
- Empty-query rate or anomalous results.
- Recall or relevance evaluations on a controlled query set.
- Filter error rates and tenant isolation checks.
- Query embedding, storage, and index resource costs.

Increase traffic share only when all predefined thresholds are met. If any authorization bug or cross-tenant leak occurs, halt the canary immediately and investigate before continuing.

## 7. Synchronizing Writes During Transition

Switching the read path is only half of cutover. The system must ensure source changes keep flowing into the new generation and that falling back to the old generation remains viable during the rollback window.

A common pattern is keeping outbox/CDC as the canonical event source. Consumers fan out each event to every generation still needing synchronization. During build, the new generation receives the snapshot and events. After cutover, the new generation becomes the primary write target; the old generation can keep receiving events during the rollback window.

Do not implement direct dual-write inside business requests by writing to store one and then store two without recovery mechanisms. If store one succeeds while store two fails, the two generations drift apart and the request may return an error even though part of the data was written. An outbox or durable queue supports controlled retries and reconciliation.

For each generation, record the last applied event position. Upon rollback, compare this position against the current event source. If the old generation was not synced continuously, replay missing events before bringing it back into service. If catching up within the allowed time is impossible, rollback can restore availability while serving older data; that trade-off must align with the system's freshness requirements.

## 8. Designing a Rollback Plan

Rollback can be simple from a routing perspective, yet it is safe only when the old index remains operational and holds sufficiently fresh data.

### 8.1. Pre-Rollback Conditions

Before reverting the pointer to the old generation, verify:

1. The old collection or table still exists and its schema has not been incompatibly altered.
2. The old `VectorStore` and corresponding embedding model can still be initialized and queried.
3. Source changes occurring after cutover have already been applied to the old generation, or a concrete replay plan is ready.
4. Caches are isolated by generation and can be invalidated.
5. Application instances can receive the rollback pointer and do not retain stale routes beyond the allowed window.

### 8.2. Executing Rollback

When errors exceed thresholds, stop increasing canary traffic or stop querying the new generation. Once the old index has caught up, update the active pointer back to the old generation using the same atomic mechanism used for cutover. Then confirm all instances adopted the reverted route, and check latency, error rates, and retrieval quality.

Preserve the new generation in an investigable state. Record the rollback timestamp, source and target generations, synced event position, error codes, impacted user scope, and follow-up actions. Do not delete the new index immediately after rollback because it may contain evidence needed for root-cause analysis.

### 8.3. Rollback Window and Retirement Timing

Set the retention period for the old generation based on system criticality, defect detection speed, and recovery time. During this window, keep syncing the old generation or retain enough events for replay. Once the window expires and the new generation runs stably, transition the old generation to `RETIRED`, stop its dedicated consumers, and schedule deletion per data retention policy.

Deleting an old generation is a separate data lifecycle operation requiring checks on references, retention, backups, and audit requirements. Never delete an old index solely because the active pointer moved to a new generation.

## 9. Common Mistakes and How to Prevent Them

| Mistake | Consequence | Prevention |
|---|---|---|
| Not pinning a snapshot watermark | Misses changes occurring during build | Use a consistent snapshot combined with CDC/outbox from `W0` |
| Writing checkpoints before vector writes finish | Worker skips batches that were never persisted | Checkpoint only after confirmed write success |
| Retries create duplicate vectors | Search results contain duplicates | Stable IDs and backend-appropriate idempotent write adapter |
| Old events arrive after new events | Stale content overwrites newer data | Check aggregate version and enforce fencing |
| Ignoring tombstones | Deleted documents reappear | Replay versioned DELETE events |
| Using the wrong embedding model at query time | Vector distances lose meaning | Bind model and store per generation |
| Switching routes before catch-up finishes | Queries miss recently updated documents | Enforce freshness thresholds and watermark gates |
| Cache keys omit generation | Returns old-index results after cutover | Include generation in cache keys and invalidate caches |
| Deleting the old index too early | Fast rollback becomes impossible | Enforce rollback window and retention checks |
| Checking record counts alone | Misses corrupted or missing data matching count | Reconcile checksums, chunks, metadata, and sample queries |

## 10. Testing and Operating Migrations

Migrations should be tested as workflows interruptible at any point. Scenarios to rehearse include:

- Worker stops before writing a batch, after writing a batch but before checkpointing, and after checkpointing.
- Outbox or CDC lags, replays duplicate events, or emits events out of order.
- Documents are updated multiple times or deleted while the snapshot is still running.
- New vector store runs out of storage, loses connectivity, or rejects batches due to dimension/schema mismatches.
- Some tenants have missing or malformed metadata.
- Canary shows increased latency, elevated error rates, or degraded retrieval quality.
- Rollback when the old generation is fully caught up vs. lagging behind.
- Multiple application instances caching different active pointers.

A migration dashboard should display generation, status, documents and chunks processed, failed batches, snapshot position, last applied event position, event lag, build duration, canary query ratio, latency, and per-backend errors. Logs must include `generationId`, `documentId`, or correlation IDs for tracing; avoid logging document contents, embeddings, or sensitive metadata.

A pre-cutover checklist:

- [ ] New generation manifest is complete and configuration is locked.
- [ ] Snapshot and watermark are recorded with no event gaps.
- [ ] Snapshot completed; failed batches handled or explicitly excluded by decision.
- [ ] Event lag is within acceptable bounds and tombstones are applied.
- [ ] Dimension, schema, metadata, and tenant isolation checks pass.
- [ ] Completeness metrics and checksums meet thresholds.
- [ ] Evaluation query set meets quality and performance targets.
- [ ] Canary meets criteria; alerts and dashboards are active.
- [ ] Old generation remains queryable with a sync plan for rollback.
- [ ] Operators know how to switch the active pointer and verify every instance.

## 11. End-to-End Reference Workflow

A controlled migration can execute in the following sequence:

1. Define the reason for change, new embedding/chunking/schema configuration, and success criteria.
2. Create a new generation with an independent storage namespace and a manifest in `BUILDING` status.
3. Pin snapshot `W0` and begin retaining or consuming events after `W0`.
4. Load the snapshot in batches, generate embeddings, write vectors idempotently, and save checkpoints.
5. Replay versioned updates/deletes until the new generation catches up to the source.
6. Verify completeness, metadata, permissions, retrieval quality, and performance.
7. Move the generation to `READY`, running shadow queries or a small-percentage canary.
8. Switch the active pointer atomically once thresholds pass; monitor the new generation separately.
9. Keep the old generation synchronized during the rollback window; if issues arise, revert the pointer to the old generation and verify catch-up.
10. Once the rollback window expires and stability is proven, retire the old generation and delete it per data lifecycle policy.

With Spring AI, `VectorStore` gives the application a unified interface for vector operations, while running multiple generations requires adding manifests, snapshot/change capture, checkpoints, idempotent write adapters, and generation-aware routing. When these components are coordinated together, changing embedding models or index structures can happen while the system continues serving queries, all while maintaining a verifiable path back.
