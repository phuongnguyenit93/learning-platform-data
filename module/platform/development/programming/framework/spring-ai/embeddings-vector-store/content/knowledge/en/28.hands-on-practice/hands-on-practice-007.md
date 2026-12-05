# Migrating to a New Embeddings Model with Parallel Indexing and Rollback

In the **Spring AI Embeddings & Vector Store** module, the embedding model determines how text is represented as vectors. When changing models, model versions, or chunking configurations, old and new vectors can inhabit incompatible representation spaces. Therefore, rolling out a new model requires a controlled migration workflow: create a new index in parallel, backfill data, compare retrieval quality, switch traffic, and retain the ability to roll back to the old model.

This hands-on practice simulates a system currently running embedding generation **v1** that needs to migrate to **v2**. The application uses Spring AI's `EmbeddingModel` to generate embeddings and `VectorStore` to store and search documents. We will maintain two separate indexes, synchronize changes during migration, run shadow searches, route queries via configuration, and execute a rollback when needed.

The goal is to complete a migration where the primary data source remains the source of truth, queries always use the exact embedding model matching the target index, and the team has sufficient metrics to decide when to cut over.

## 1. Scenario and Initial Conditions

Suppose a knowledge assistant stores documents in the `vector_store_v1` index. Each document is split into chunks and sent to embedding model v1. The engineering team wants to move to model v2 because the new model offers better retrieval quality or better cost efficiency.

Before starting, record both the current and target configurations:

| Attribute | Generation v1 | Generation v2 |
|---|---|---|
| Embedding model | Currently running model | Planned replacement model |
| Vector dimensions | Per model v1 | Per model v2 |
| Similarity metric | e.g. cosine | Compatible configuration for v2 |
| Chunk size/overlap | Current configuration | Kept constant or intentionally updated |
| Text preprocessing | Current version | Controlled version |
| Vector index | `vector_store_v1` | `vector_store_v2` |
| Status | Serving live queries | Backfilling and evaluating |

Record the model ID, version or snapshot, vector dimensions, text normalization rules, tokenizer, chunk size, chunk overlap, metadata schema, and similarity metric. Together, these define an identifiable **embedding generation**. Do not record only the model name, because a tokenizer or preprocessing change can also alter vectors.

**Never mix v1 and v2 vectors in the same search space.** Two models may produce different dimensions or incompatible representations. Even if dimensions match, similarity scores between vectors from different models cannot be meaningfully ranked together. Use two independent tables, collections, or namespaces. Each vector store must be configured with the exact embedding model used to generate that index's vectors.

## 2. Parallel Migration Architecture

During migration, the application's database or content repository remains the primary source of truth. Backfill reads from this source to populate the v2 index. Any new or modified documents continue syncing to both generations. User queries keep reading v1 until v2 meets cutover criteria.

```mermaid
flowchart TD
    A["Primary data source"] --> B["Document events / Outbox"]
    B --> C["Indexing worker"]
    C --> D["Chunking and metadata"]
    D --> E["EmbeddingModel v1"]
    D --> F["EmbeddingModel v2"]
    E --> G["Vector index v1"]
    F --> H["Vector index v2"]
    I["Backfill worker"] --> A
    I --> F
    J["User query"] --> K["Search router"]
    K --> L["Active generation"]
    L --> G
    K -. "Shadow search" .-> H
    M["Evaluation and dashboard"] --> H
    M --> G
    M --> K
```

This architecture has three independent flows:

- **Backfill** loads all existing data into v2 page by page or batch by batch, using checkpoints to resume after failures.
- **Dual-write** syncs new documents, updates, and deletes to both v1 and v2 during migration.
- **Shadow search** executes identical queries against v1 and v2 to compare results. v2 results are not returned to users until approved.

Dual-write does not create a distributed transaction across two vector stores. v1 can succeed while v2 fails, or vice versa. The system must track sync status per generation and provide retries. In production, a transactional outbox or durable queue ensures events are not lost if the application stops between writes.

## 3. Creating Two Embedding Models and Two Vector Stores

Name beans explicitly to avoid injecting the wrong model. The example below uses `SimpleVectorStore` for local lab work; two separate stores are created and bound to two different embedding models.

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.SimpleVectorStore;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class EmbeddingMigrationConfiguration {

    @Bean("v1VectorStore")
    VectorStore v1VectorStore(
            @Qualifier("v1EmbeddingModel") EmbeddingModel v1Model) {
        return SimpleVectorStore.builder(v1Model).build();
    }

    @Bean("v2VectorStore")
    VectorStore v2VectorStore(
            @Qualifier("v2EmbeddingModel") EmbeddingModel v2Model) {
        return SimpleVectorStore.builder(v2Model).build();
    }
}
```

The `v1EmbeddingModel` and `v2EmbeddingModel` beans are configured from their respective embedding providers in the application. They must maintain independent model settings, credentials, and request limits if required by the provider.

`SimpleVectorStore` holds data in memory, which works well for practicing migration flows and testing logic. It is not a durable storage choice for a production migration. When using PGvector or another persistent vector store, create two separate tables or collections—such as `vector_store_v1` and `vector_store_v2`—each sized to match its model's dimensions. Keep the `VectorStore` abstraction so the dual-write service and search router remain implementation-agnostic.

An application configuration can store the active generation and metadata per generation:

```yaml
app:
  embeddings:
    active-generation: v1
    generations:
      v1:
        model: embedding-model-v1
        index: vector_store_v1
        dimensions: 1536
      v2:
        model: embedding-model-v2
        index: vector_store_v2
        dimensions: 3072
```

The dimensions in the YAML are illustrative only. Replace them with the actual dimensions returned by your models. Never share a single default dimension across two models. In real systems, also store chunker version, preprocessing version, and similarity metric so indexes remain reproducible.

## 4. Standardizing IDs and Metadata Before Loading Data

Each chunk needs a stable ID within its generation. A common approach derives the ID from the source document ID, chunk key, and content hash. Metadata should carry traceability fields such as:

- `sourceId`: document ID in the source system.
- `sourceVersion`: document version or update timestamp.
- `chunkIndex`: chunk position within the document.
- `contentHash`: hash of the chunk text.
- `embeddingGeneration`: generation that produced the vector.
- `chunkerVersion`: chunking algorithm version.
- `tenantId`, `category`, `status`: business metadata used for filtering.

Example of building a chunk:

```java
import java.util.Map;

import org.springframework.ai.document.Document;

Document chunk = new Document(
    "guide-42-chunk-a81f",
    "VectorStore stores vectors and metadata for semantic retrieval.",
    Map.of(
        "sourceId", "guide-42",
        "sourceVersion", 7,
        "chunkIndex", 0,
        "contentHash", "a81f",
        "embeddingGeneration", "v2",
        "chunkerVersion", "chunker-2",
        "tenantId", "tenant-a"
    )
);
```

The ID above illustrates structure only. In production applications, use a strong hash and deterministic ID rules so re-indexing identical content does not create duplicates. If the v2 chunker alters chunk boundaries, chunk IDs may change; maintain a manifest mapping `sourceId` to chunk IDs per generation so stale chunks can be deleted after new chunks are written successfully.

Do not rely on `embeddingGeneration` metadata to mix two vector types inside one index. Metadata aids traceability and auditing, whereas physical isolation between indexes guarantees queries never compare incompatible vectors.

## 5. Dual-Write for New and Updated Documents

While migration is underway, all source changes must be sent to both indexes. The snippet below illustrates attempting writes independently to each store and returning per-store status:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
class DualIndexWriter {

    private final VectorStore v1;
    private final VectorStore v2;

    DualIndexWriter(
            @Qualifier("v1VectorStore") VectorStore v1,
            @Qualifier("v2VectorStore") VectorStore v2) {
        this.v1 = v1;
        this.v2 = v2;
    }

    record WriteResult(boolean v1Succeeded, boolean v2Succeeded) {
        boolean fullySynchronized() {
            return v1Succeeded && v2Succeeded;
        }
    }

    WriteResult addToBoth(List<Document> chunks) {
        boolean v1Succeeded = tryAdd(v1, chunks);
        boolean v2Succeeded = tryAdd(v2, chunks);
        return new WriteResult(v1Succeeded, v2Succeeded);
    }

    private boolean tryAdd(VectorStore store, List<Document> chunks) {
        try {
            store.add(chunks);
            return true;
        } catch (RuntimeException exception) {
            // Log error code and generation; do not log document contents.
            return false;
        }
    }
}
```

This example shows two independent write outcomes; error handling is simplified to highlight the flow. A real application must record failures in an outbox or sync table, retry with backoff, cap retry attempts, and route persistent failures to a dead-letter queue. Never ignore a `false` outcome and mark a document fully synchronized.

Ensure operations are idempotent. The same event may be redelivered after a timeout or worker restart. Verify the `add` behavior of your vector store: does the backend upsert by ID or insert duplicate records? If it does not upsert, implement recoverable delete-and-reinsert logic or use the backend's native update API.

When deleting a source document, send delete events to both generations. Deleting only from v1 lets deleted content linger in shadow search results or reappear after cutting over to v2. Track delete status per generation and complete the event only after both indexes confirm.

## 6. Backfilling the v2 Index with Checkpoints

Backfill reads documents from the primary data source page by page, chunks content using the v2 configuration, and writes to v2. There is no need to load the entire corpus into memory. Checkpoints let the worker resume from the last successfully processed position.

A simple data source interface might look like:

```java
import java.util.List;

record SourceDocument(String id, long version, String text) {}

record SourcePage(
    List<SourceDocument> documents,
    String nextCursor,
    boolean hasNext
) {}

interface SourceRepository {
    SourcePage fetchAfter(String cursor, int pageSize);
}

interface V2Chunker {
    List<org.springframework.ai.document.Document> split(SourceDocument source);
}

interface MigrationCheckpoint {
    String loadCursor();
    void saveCursor(String cursor);
}
```

The backfill worker writes only to the v2 index:

```java
import org.springframework.ai.vectorstore.VectorStore;

class V2BackfillWorker {

    private final SourceRepository sourceRepository;
    private final V2Chunker chunker;
    private final MigrationCheckpoint checkpoint;
    private final VectorStore v2VectorStore;

    V2BackfillWorker(
            SourceRepository sourceRepository,
            V2Chunker chunker,
            MigrationCheckpoint checkpoint,
            VectorStore v2VectorStore) {
        this.sourceRepository = sourceRepository;
        this.chunker = chunker;
        this.checkpoint = checkpoint;
        this.v2VectorStore = v2VectorStore;
    }

    void run(int pageSize) {
        String cursor = checkpoint.loadCursor();

        while (true) {
            SourcePage page = sourceRepository.fetchAfter(cursor, pageSize);
            if (page.documents().isEmpty()) {
                break;
            }

            for (SourceDocument source : page.documents()) {
                var chunks = chunker.split(source);
                v2VectorStore.add(chunks);
            }

            // Save checkpoint only after the entire page succeeds.
            cursor = page.nextCursor();
            checkpoint.saveCursor(cursor);

            if (!page.hasNext()) {
                break;
            }
        }
    }
}
```

In this example, the checkpoint is saved after the full page finishes. If any chunk in the page fails, an exception halts the page and the worker retries from the prior checkpoint. Writes must therefore be idempotent. For large datasets, checkpoint per document or per confirmed batch to reduce rework on retry.

Backfill must handle concurrency with dual-write. A document may be updated after backfill has already read an older version. To avoid overwriting newer data with stale data, store `sourceVersion` or `updatedAt` in metadata and enforce a rule accepting only newer versions. Use a watermark or CDC to capture changes occurring after backfill begins. Before cutover, drain all remaining changes.

If v2 uses different chunking than v1, never copy v1 vectors into v2. Re-chunk and re-embed from source text using the v2 pipeline. Once new chunks are confirmed written, reconcile with the manifest to delete old v2 chunks belonging to prior source versions.

## 7. Running Shadow Search and Comparing Quality

Once v2 holds most of the corpus, send identical queries to both vector stores. Each store embeds the query using its own configured model. v1 results continue serving users; v2 results are used solely for evaluation.

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Qualifier;

class ShadowSearchService {

    private final VectorStore v1;
    private final VectorStore v2;

    ShadowSearchService(
            @Qualifier("v1VectorStore") VectorStore v1,
            @Qualifier("v2VectorStore") VectorStore v2) {
        this.v1 = v1;
        this.v2 = v2;
    }

    record Comparison(List<Document> v1Results, List<Document> v2Results) {}

    Comparison compare(String query, int topK) {
        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(topK)
            .build();

        List<Document> oldResults = v1.similaritySearch(request);
        List<Document> newResults = v2.similaritySearch(request);

        return new Comparison(oldResults, newResults);
    }
}
```

This snippet runs sequentially for easy observation in the lab. In production, shadow search typically runs asynchronously or on a sampled fraction of requests, bounded by timeouts and concurrency limits. Failures or latency in v2 must never slow down or break primary results from v1. Do not write query text or document contents into metric logs; use trace IDs or anonymized query IDs when correlating results.

Do not merely compare two ID lists and pick the longer one. Use an evaluation query set with expert-verified relevance labels. Common metrics include:

- **Recall@k**: ratio of relevant documents found in top k to total known relevant documents.
- **MRR**: reciprocal rank of the first relevant result, averaged across the query set.
- **nDCG@k**: evaluates ranking when results have graded relevance levels.
- **Latency p95/p99**: high-percentile search latency.
- **Coverage**: percentage of current source documents present in the v2 index.
- **Error rate and cost**: error rates, token usage, and cost of the new model.

For instance, if a query has 4 labeled relevant documents and v2 finds 3 of them in the top 5, Recall@5 is `3 / 4 = 0.75`. Evaluate quality, latency, cost, and metadata filters together. A new model might improve Vietnamese queries while regressing on a specialized domain group; therefore, the evaluation set must reflect real languages, document types, and use cases.

Verify security conditions separately: the same query must enforce identical tenant filters and access permissions on both generations. Shadow search must never broaden the data scope a user is permitted to view. When metadata filters apply, verify every v1 and v2 result satisfies those conditions.

## 8. Pre-Cutover Readiness Gates

Switch traffic only after v2 clears agreed readiness gates. A checklist can include:

| Gate | Required Evidence |
|---|---|
| Coverage | All active documents up to the watermark exist in v2 |
| Sync | No unprocessed outbox or dead-letter events exceed threshold |
| Freshness | Latest updates and deletes have been applied to v2 |
| Compatibility | v2 dimensions, metric, and model match index configuration |
| Quality | Recall@k, MRR, or nDCG meet targets on the evaluation set |
| Performance | p95/p99 meet SLA under representative load |
| Cost | Estimated cost stays within budget |
| Security | Tenant filters, metadata filters, and access rules are verified |
| Operations | Dashboards, alerts, runbooks, and rollback owner are in place |

Beyond aggregate record counts, spot-check samples per document group and tenant. A 100% total coverage figure can still hide a missing tenant or document category. Reconcile source IDs, source versions, and chunk lists against the manifest. Verify deleted documents no longer appear in v2.

Set a clear freeze point or watermark for final reconciliation. If the system continues accepting writes during verification, ensure all post-watermark changes are dual-written and confirmed before routing traffic.

## 9. Cutting Over with a Search Router

Never swap models by modifying a shared bean while the old index is still serving queries. Instead, a search router selects a vector store paired with its matching embedding model. The active generation setting can be controlled via a feature flag or centralized configuration.

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Qualifier;

interface ActiveEmbeddingGeneration {
    String current();
}

class EmbeddingSearchRouter {

    private final VectorStore v1;
    private final VectorStore v2;
    private final ActiveEmbeddingGeneration activeGeneration;

    EmbeddingSearchRouter(
            @Qualifier("v1VectorStore") VectorStore v1,
            @Qualifier("v2VectorStore") VectorStore v2,
            ActiveEmbeddingGeneration activeGeneration) {
        this.v1 = v1;
        this.v2 = v2;
        this.activeGeneration = activeGeneration;
    }

    List<Document> search(String query, int topK) {
        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(topK)
            .build();

        return switch (activeGeneration.current()) {
            case "v1" -> v1.similaritySearch(request);
            case "v2" -> v2.similaritySearch(request);
            default -> throw new IllegalStateException(
                "Unknown embedding generation"
            );
        };
    }
}
```

`ActiveEmbeddingGeneration` is an abstraction reading a feature flag or centralized config. In the lab, it can be backed by a simple config property; in production, provide controlled updates, audit logs, and verification that all instances picked up the new generation.

Execute cutover step by step:

1. Confirm v2 passes every gate from the previous section.
2. Keep dual-write enabled so both v1 and v2 continue receiving changes.
3. Shift a small percentage of traffic to v2 if the system supports canary routing.
4. Monitor errors, latency, result quality, and cost.
5. Gradually ramp up to 100% as metrics remain healthy.
6. Record cutover timestamp, generation, config version, and approver.

With canary routing, each request must route to exactly one primary generation for returning results. You can run shadow search against the other generation to keep comparing, but never mix results from two indexes inside a single ranked list.

## 10. Rolling Back to Generation v1

Prepare rollback before cutover. During the post-cutover observation window, keep the v1 index intact and keep dual-writing all changes to both generations. If you write only to v2 after cutover, v1 grows stale and ceases to be a reliable rollback target.

When a severe issue occurs, roll back by switching the active generation from v2 back to v1. The search router resumes using the v1 vector store and v1 embedding model; there is no need to convert v2 vectors back to v1. Because the two indexes are independent, rollback is primarily a routing switch.

Rollback procedure:

1. Define trigger conditions, such as error rate above threshold, p95 breaching SLA, Recall@k regression, or filter/tenant bugs.
2. Switch the `active-generation` feature flag back to `v1`.
3. Confirm all serving instances picked up the updated configuration.
4. Run smoke test queries and verify results come from v1.
5. Keep dual-write running to keep v1 synchronized with the data source.
6. Record root cause, timestamp, and impact; preserve v2 for investigation and remediation.

Rolling back traffic does not mean deleting the v2 index. Retain v2 data and metrics for analysis. Once the root cause is fixed, you can resume shadow search and canary rollout. Only stop dual-write and schedule deletion of the old index after the rollback window closes, an explicit operational decision is made, and zero dependencies remain on the old generation.

If migration fails midway through backfill, do not immediately wipe everything and start over. Use checkpoints, manifests, source versions, and per-generation status to resume or re-run only the failed portion. Before re-running, confirm writes are idempotent and no stale chunks remain.

## 11. Monitoring Migration Progress and Cost

Migration adds load because the application may invoke two embedding models, write to two vector stores, and run shadow searches. Split metrics by generation and operation to observe the added overhead.

| Metric to Track | Purpose |
|---|---|
| Source documents scanned | Measure backfill progress |
| Chunks written to v2 | Track volume of vectors generated |
| Remaining missing documents | Measure remaining coverage gap |
| Checkpoint or watermark | Know confirmed backfill position |
| Failed dual-write events | Detect index drift |
| Sync lag | Measure gap between source update and index |
| Tokens by generation | Separate v1 and v2 embedding costs |
| Shadow search latency | Monitor impact of parallel execution |
| Error rate by index | Spot failures specific to one generation |

Estimate migration cost by summing v2 backfill tokens, dual-write tokens during transition, and shadow query tokens. Avoid double-counting tokens if an indexer-level metric counts business batches while a provider-level metric counts retried requests. Clarify each counter's boundary before aggregating.

Throttle backfill rate according to provider quotas and vector database load. Tune page size, batch size, concurrency, and inter-batch pauses. When rate limits or timeouts hit, retry with exponential backoff and jitter; never keep increasing concurrency while the system is overloaded.

## 12. Phased Lab Walkthrough

Run in a lab environment with two configured embedding models and two independent vector stores. If using a single provider, use two distinct models or two distinct model versions; never use a single embedding model while pretending changing a generation label creates new vectors.

**Phase A — Preparation**

1. Create two `EmbeddingModel` beans qualified as `v1EmbeddingModel` and `v2EmbeddingModel`.
2. Create two separate `VectorStore` beans, each wired to its matching model.
3. Record model IDs, dimensions, similarity metrics, and chunking settings.
4. Create a source dataset spanning multiple documents with tenant and category metadata.
5. Index the initial dataset into v1 and verify baseline queries work.

**Phase B — Parallel Loading**

1. Enable dual-write for new documents and updates.
2. Run backfill from the primary source into v2 page by page.
3. Save a checkpoint after each successfully written page.
4. Simulate a batch failure, verify the worker resumes from the checkpoint without creating duplicates.
5. Update and then delete a document during backfill; verify final state in both indexes matches the source.

**Phase C — Evaluation**

1. Build a query set with labeled relevant documents.
2. Run the same queries against v1 and v2.
3. Compute Recall@k or MRR for each generation.
4. Compare latency, error rates, tokens, and estimated cost.
5. Verify tenant and category filters on both indexes.
6. Confirm v2 includes the latest updates and excludes deleted documents.

**Phase D — Cutover and Rollback**

1. Switch the router from v1 to v2 in the lab environment.
2. Run smoke tests and confirm queries execute against v2.
3. Simulate a v2 failure or quality drop below threshold.
4. Switch active generation back to v1.
5. Verify queries continue working on v1 while dual-write keeps both indexes synchronized.

## 13. Completion Criteria

This practice is complete when you can demonstrate:

- Both generations have dedicated embedding models and vector indexes without mixing vectors.
- v2 backfill reads from the primary source, chunks with v2 settings, and checkpoints progress.
- New documents, updates, and deletes sync to both generations; sync failures are retryable and observable.
- Shadow search uses each index's matching embedding model without impacting primary results.
- Retrieval quality is evaluated on a labeled query set alongside latency, error rate, and cost.
- The search router can switch from v1 to v2 and roll back to v1 via configuration or feature flag.
- The v1 index stays synchronized throughout the rollback window.
- Logs, metrics, checkpoints, and generation metadata are sufficient to audit a migration run.

After completing this practice, you can structure an embedding model upgrade as a verifiable operational workflow: build a new index, load data in parallel, evaluate results, shift traffic incrementally, and fall back to the prior generation when needed. This is an essential technique for upgrading embedding quality in Spring AI applications while preserving retrieval reliability and controlling change risk.
