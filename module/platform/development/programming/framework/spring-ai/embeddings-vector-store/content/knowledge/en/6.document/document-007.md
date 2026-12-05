# Separating Authoritative Business Data from Search Copies

In an application with semantic search, business data and data inside a vector store serve two different purposes. Business data is the authoritative source (*source of truth*): the place that manages current state, ownership, transactions, and business rules. Data in the vector store is a copy created for search: selected content, split into chunks, tagged with metadata, and converted into embeddings.

For the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, define this boundary clearly before integrating `Document` and `VectorStore`. A vector store accelerates finding relevant content segments; it should not become the authority deciding order status, access permissions, product pricing, or record approval state. Once search results return, the application uses the source identifier to read authoritative data and enforce current business rules.

## 1. Why Separate Authoritative Data from Search Copies?

Consider an internal document management system. A document may have a title, body, owner, approval status, sharing scope, version, and update timestamp. These fields carry business meaning and are managed in the primary database or document management system.

For semantic search, the application extracts selected content, splits it into chunks, generates embeddings, and stores them in the vector store. Each chunk carries `sourceId`, `revision`, `chunkIndex`, `tenantId`, or other attributes required for searching and tracing back to the source.

The two data models differ in purpose:

| Aspect | Authoritative Business Data | Search Copy |
|---|---|---|
| Purpose | Manages state and business rules. | Finds semantically relevant candidates. |
| Storage | Business database, document management system, or owning service. | Vector store such as PGvector via Spring AI `VectorStore`. |
| Primary data | Full records, relationships, state, history, and ownership. | Selected text, chunks, embeddings, and retrieval metadata. |
| Updates | Via transactions and business rules. | Via events or synchronization pipelines from the authoritative source. |
| Consistency | Typically controlled within transactions of the owning system. | May lag behind the authoritative source; typically eventual consistency. |
| Business decisions | Authoritative for final decisions. | Provides candidates and reference info only. |
| Reconstructible? | Cannot be arbitrarily regenerated if it is original data. | Can be rebuilt from the authoritative source and indexing configuration. |

Storing all business state directly in the vector store makes consistent updates hard, prevents proper transactions, and risks returning stale data. Conversely, having only authoritative data without a search copy makes semantic search over large text corpora expensive in time and resources.

## 2. Two-Layer Data Architecture

A common architecture pairs a data-owning system with a search-projection pipeline. The pipeline reads authoritative records, selects searchable fields, normalizes content, chunks, generates embeddings, and updates the vector store.

```mermaid
flowchart TD
    A["API / Business Logic"] --> B["Business DB: Authoritative Source"]
    B --> C["Outbox / Change Events"]
    C --> D["Indexing Worker"]
    D --> E["Read Authoritative Snapshot"]
    E --> F["Select Fields and Normalize Content"]
    F --> G["Chunking + Metadata"]
    G --> H["EmbeddingModel"]
    H --> I["VectorStore: Search Projection"]
    Q["User Query"] --> R["VectorStore Similarity Search"]
    I --> R
    R --> S["sourceId + chunk + score"]
    S --> T["Re-read Authoritative Source"]
    T --> U["Check Current Status and Permissions"]
    U --> V["Application Results"]
```

In this architecture:

- The business database holds complete records and owns the current state.
- An outbox or event emitter announces when records are created, updated, deleted, or change permissions.
- The indexing worker turns changes into chunks and embeddings.
- The vector store holds a copy optimized for retrieval.
- The application uses `sourceId` from search results to fetch the authoritative record and verify permissions before displaying content or passing it downstream.

This is the *read projection* pattern: the copy is optimized for a specific query pattern. If chunking or embedding changes, you can rebuild the projection from the authoritative source without modifying business data.

## 3. Designing Authoritative Data and Search Projections

### 3.1. Example Authoritative Business Record

Suppose a document management system has the following entity:

```java
import java.time.Instant;

public record KnowledgeArticle(
    String id,
    String title,
    String body,
    String tenantId,
    String ownerId,
    String status,
    long revision,
    boolean searchable,
    Instant updatedAt
) {}
```

`KnowledgeArticle` represents business-owned data. Fields such as `status`, `ownerId`, `searchable`, and `revision` must be updated through business rules. For instance, a document in `DRAFT` status might not be allowed in general search; a document whose access was revoked must disappear from accessible results.

### 3.2. Example Search Projection

During indexing, the application selects only the information needed for retrieval:

```text
SearchChunk
  id: article-42:v7:chunk-003
  text: "PGvector supports storing vectors and similarity querying..."
  metadata:
    sourceId: article-42
    sourceRevision: 7
    chunkIndex: 3
    tenantId: tenant-a
    category: engineering
    visibility: internal
    contentHash: 8d1...
    chunkerVersion: chunker-v2
    embeddingModel: model-name-and-revision
```

This projection can evolve with the search strategy. It does not need the entire entity, transaction history, accounting relations, or fields unused by search.

### 3.3. Role of Spring AI Document

In Spring AI, `Document` is the object carrying text content and metadata to feed into `VectorStore`. It is a representation for the AI/search flow, not equivalent to the application's business entity.

```java
import java.util.Map;

import org.springframework.ai.document.Document;

public Document toSearchDocument(
        KnowledgeArticle article,
        int chunkIndex,
        String chunkText) {

    String chunkId = article.id()
        + ":v" + article.revision()
        + ":chunk-" + chunkIndex;

    Map<String, Object> metadata = Map.of(
        "sourceId", article.id(),
        "sourceRevision", article.revision(),
        "chunkIndex", chunkIndex,
        "tenantId", article.tenantId(),
        "category", "engineering"
    );

    return new Document(chunkId, chunkText, metadata);
}
```

In this example, the chunk ID is reproducible from source ID, revision, and chunk position. Stable IDs let workers identify records to replace or delete. If a chunking strategy can shift ordering or segment boundaries, include the chunker version or content hash in the identifier to avoid confusing old chunks with new ones.

Include only retrieval-relevant metadata on `Document`. For instance, `sourceId` fetches the authoritative record; `tenantId` and `visibility` serve as filters; `sourceRevision` detects stale results. Never place passwords, tokens, secrets, or unnecessary personal data into embedding content or metadata.

## 4. Do Not Use the Vector Store as the Authoritative Source

A vector store can store text, metadata, and embeddings, yet that data remains a copy. Several technical and business reasons argue against replacing the authoritative database with it:

1. **Business transactions:** updating status, balances, pricing, ownership, or relationships across entities requires transactions and proper constraints.
2. **Sync latency:** the search projection may not have processed the latest event yet, leaving content and metadata stale.
3. **Information loss:** projections typically retain only partial content or chunks, not full source data.
4. **Rebuildability:** indexes can be wiped and rebuilt from the authoritative source when changing models or chunkers.
5. **Permissions and state:** a vector result does not prove the current user is still allowed to read that record.

For example, a user finds a seemingly relevant document. The vector store returns `sourceId=article-42`, but the document was just moved to `ARCHIVED` or access permissions were revoked. The application must re-read the authoritative record, verify current status and permissions, and only then decide whether to display the content.

Therefore, treat vector search results as a candidate list. For authoritative facts such as current pricing, payment status, inventory, approval status, or access rights, always read the source of truth at request time.

## 5. Syncing Authoritative Data to the Vector Store

When source data changes, the search projection must be updated. Three common patterns offer different trade-offs in complexity and guarantees.

### 5.1. Dual Write

A service updates the business database and calls `VectorStore.add` within the same request flow. This is easy to implement for demos or low-criticality data, but the two systems do not share a distributed transaction. If the database commits while the vector store fails, the two drift out of sync. If the vector store updates while the business transaction rolls back, the search projection holds uncommitted data.

Do not treat two consecutive calls as an atomic transaction. If using dual writes, maintain sync state, retries, and reconciliation; when reliability matters, move to an outbox or CDC.

### 5.2. Transactional Outbox

The transactional outbox writes business changes and outgoing events in the same source database transaction. A worker reads the outbox and updates the vector store after the transaction commits.

Simple schema example:

```sql
CREATE TABLE outbox_event (
    event_id uuid PRIMARY KEY,
    aggregate_type text NOT NULL,
    aggregate_id text NOT NULL,
    aggregate_revision bigint NOT NULL,
    event_type text NOT NULL,
    payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    processed_at timestamptz
);
```

When updating an article, the source transaction updates both the entity and the outbox event:

```java
@Transactional
public void updateArticle(UpdateArticleCommand command) {
    KnowledgeArticle article = articleRepository
        .findById(command.articleId())
        .orElseThrow();

    KnowledgeArticle updated = articleService.apply(article, command);
    articleRepository.save(updated);

    outboxRepository.save(OutboxEvent.articleUpdated(
        updated.id(),
        updated.revision()
    ));
}
```

If the transaction rolls back, both the entity update and the outbox event roll back. Workers observe only committed events. Vector store calls occur outside the business transaction, so failures can be retried without losing source changes.

The worker flow can be outlined as:

1. Read a batch of unprocessed events.
2. For each event, read the latest snapshot from the authoritative repository.
3. If the record is no longer searchable or was deleted, delete the corresponding projection.
4. If the record is active, build search content, split into chunks, and attach metadata.
5. Call `VectorStore` to replace or update the chunks.
6. Mark the event processed only after the update succeeds; on error, record it and retry per policy.

An outbox typically provides *at-least-once* delivery, since a worker may reprocess events after timeouts or crashes. Consequently, indexing operations must be idempotent: re-running the same event must not create duplicate chunks or overwrite newer state.

### 5.3. Change Data Capture (CDC)

CDC reads committed changes from the database transaction log or capture mechanism and turns them into events for the indexing pipeline. This is helpful when multiple applications write to the authoritative source or when modifying every service to add an outbox is impractical.

CDC must handle event ordering, initial snapshots, schema evolution, delete tombstones, and replayability. CDC events should not be applied blindly either: the indexing worker must know the latest revision and can re-read the current snapshot before indexing.

### 5.4. Choosing a Synchronization Mechanism

| Mechanism | Advantages | Limitations | When Appropriate |
|---|---|---|---|
| Dual write | Easy to build, few moving parts. | Data can drift when either write fails. | Prototypes or small workloads with explicit reconciliation. |
| Transactional outbox | Entity and event commit in the same transaction; supports retries. | Requires worker, outbox management, and idempotency. | Applications that own the database and can add an outbox. |
| CDC | Captures changes from logs with minimal coupling to emitting services. | Requires operating connectors, handling ordering, and schema changes. | Multiple writers or data platforms with existing CDC. |
| Batch rebuild/reconciliation | Simple for fixing drift and rebuilding projections. | Not real-time; can be resource-intensive. | Periodic sync, recovery, or re-indexing. |

## 6. Updating Chunks by Revision and Ensuring Idempotency

A source record can be edited many times. If a worker only adds new chunks without removing old ones, the vector store ends up holding multiple versions of the same content. Search results may return old segments, duplicate content, or mix parts from different revisions.

Store the source revision in both metadata and chunk identifiers. Example:

```text
article-42:v7:chunk-001
article-42:v7:chunk-002
article-42:v7:chunk-003
```

When the article advances to revision 8, the pipeline produces a new group of chunks:

```text
article-42:v8:chunk-001
article-42:v8:chunk-002
```

Lifecycle can be managed in one of these ways:

- **Direct replacement:** delete old chunk IDs, then add new chunks. Simple, though there may be a brief window where the document cannot be found during replacement.
- **Revision-based indexing:** write the new chunk group first, verify success, then mark the new revision active or delete the old group. Reduces visibility gaps, though it requires filtering by active revision.
- **Index versioning/aliasing:** build a separate new index, test it, and switch the application to the new index. Suits large-scale changes to models, dimensions, or chunking strategies.

Illustrative example of direct replacement with `VectorStore`:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

public class SearchProjectionWriter {

    private final VectorStore vectorStore;

    public SearchProjectionWriter(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void replaceChunks(List<String> oldChunkIds,
                              List<Document> newChunks) {
        if (!oldChunkIds.isEmpty()) {
            vectorStore.delete(oldChunkIds);
        }
        if (!newChunks.isEmpty()) {
            vectorStore.add(newChunks);
        }
    }
}
```

This is a minimal example without a shared transaction across delete and add. In production, define clear recovery behavior if adding fails after old chunks were deleted. You can write the new revision first, verify, and switch the active revision, or persist job state for retries and reconciliation.

To keep workers idempotent and prevent stale events from overwriting newer data:

1. Include `aggregateRevision` in both events and projections.
2. Compare the current revision before applying an event; ignore events with a lower revision than the already-processed projection.
3. Use stable chunk IDs derived from source ID, revision, and position or content hash.
4. Track processing status by event ID to recognize completed events.
5. Allow re-running indexing for the same revision without creating unintended duplicates.

Never rely solely on arrival order of events. Queues, retries, or multiple workers can deliver an older revision event after a newer revision.

## 7. Deleting Data and Revoking Access

Deletion is part of data synchronization, not just an operation on the source table. When a document is deleted, marked non-searchable, or has permissions revoked, the pipeline must delete or invalidate all corresponding chunks and embeddings.

Steps to consider:

- Emit `ArticleDeleted`, `SearchDisabled`, or `AccessChanged` events within the source transaction.
- Identify all chunk IDs for the `sourceId` to delete. Store chunk ID mappings in the business/indexing database or derive IDs deterministically.
- Call the vector store's delete API and retry on failures.
- Handle caches, downstream copies, and older index versions.
- Record tombstones or deleted state so late-arriving events do not resurrect deleted data.
- Reconcile periodically to catch orphaned chunks without a matching source.

If the delete API only accepts a list of IDs, the application must be able to resolve every chunk ID. Do not assume every vector store supports identical metadata-filter deletion.

Access revocation requires fast enforcement. During the window while awaiting projection deletion, re-reading the authoritative source and checking current permissions must block results that are no longer authorized. Metadata filters in the vector store narrow candidate scope; they do not replace application-level authorization.

## 8. Retrieving and Re-reading Authoritative Data

When searching, the application receives candidate `Document` instances. Each document's metadata includes `sourceId`, `sourceRevision`, and optionally `chunkIndex`. The application uses `sourceId` to fetch the current record, then checks status, tenant, and user permissions.

High-level service example:

```java
import java.util.List;
import java.util.Objects;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class ArticleSearchService {

    private final VectorStore vectorStore;
    private final ArticleRepository articleRepository;
    private final ArticleAccessPolicy accessPolicy;

    public ArticleSearchService(
            VectorStore vectorStore,
            ArticleRepository articleRepository,
            ArticleAccessPolicy accessPolicy) {
        this.vectorStore = vectorStore;
        this.articleRepository = articleRepository;
        this.accessPolicy = accessPolicy;
    }

    public List<KnowledgeArticle> search(String query, UserContext user) {
        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(10)
            .build();

        return vectorStore.similaritySearch(request).stream()
            .map(document -> (String) document.getMetadata().get("sourceId"))
            .filter(Objects::nonNull)
            .distinct()
            .map(articleRepository::findById)
            .flatMap(java.util.Optional::stream)
            .filter(article -> article.status().equals("PUBLISHED"))
            .filter(article -> accessPolicy.canRead(user, article))
            .toList();
    }
}
```

The `ArticleRepository`, `UserContext`, and `ArticleAccessPolicy` types in this example are illustrative business components. In production applications, apply server-side tenant filters to narrow candidates right inside the query, then still verify permissions against the authoritative record. If relevance ordering must be preserved after filtering out invalid records, retain the score or rank alongside `sourceId` in a dedicated result structure instead of mapping directly to an entity list.

Additional note: when multiple chunks from the same document appear in Top K, `distinct` may leave fewer than K documents. If your goal is returning chunks for RAG, retain individual chunks and fetch only the needed source fields. If your goal is a list of documents, group by `sourceId` and select a representative excerpt.

## 9. Handling Stale Data and Sync Latency

Search projections are typically eventually consistent. After a user updates a document, it can take some time for the event to be processed and new embeddings to appear in the vector store.

Set clear product expectations:

- If fresh content must appear immediately, show an `INDEXING` status and notify when complete.
- If data was edited while the projection lags behind, the application can re-read the authoritative source to display current content or temporarily suppress results with stale revisions.
- If permissions were revoked or the document was deleted, check the authoritative source at retrieval time to block access even if the index has not finished deleting.
- If indexing stays failed for an extended period, surface sync status and allow worker retries or administrator re-runs.

`sourceRevision` metadata enables comparing a result's revision against the current revision. If the two values differ, the search result comes from an outdated projection. Depending on business requirements, drop the result, read the latest content, or wait for indexing to finish.

## 10. Rebuilding Search Projections When Changing Models or Chunking

Projections depend on many technical choices:

- Embedding model and model version.
- Vector dimensions and distance metric.
- Text normalization rules.
- Chunker, chunk size, and overlap.
- Metadata schema and chunk ID generation rules.
- Field selection policies and indexable document types.

Changing any of these factors can make old and new results incompatible. For example, switching embedding models may change dimensionality and vector space; changing the chunker can alter chunk counts and boundaries.

Safe re-indexing workflow:

1. Select the snapshot or revision of source data to index.
2. Create a new index/projection versioned for the model, chunker, and metadata schema.
3. Read authoritative data in batches, creating chunks and embeddings into the new projection.
4. Reconcile source counts, chunk counts, revisions, errors, and policy-excluded records.
5. Run an evaluation query suite to compare quality, latency, and cost.
6. Cut queries over to the new projection once criteria are met.
7. Retain the old projection for the planned rollback window before deleting it.

With PGvector, separating tables or indexes by version enables blue-green deployment. Account for the extra storage needed while both projections coexist.

## 11. Security and Sensitive Data

Search projections are easily overlooked in data governance policies because they are viewed as mere technical copies. Yet text chunks and metadata can still contain sensitive content. Apply data policies to both the authoritative source and the projection.

- Index only fields permitted for search.
- Strip or redact unnecessary sensitive data before embedding.
- Never store secrets, access tokens, passwords, or credentials in metadata.
- Control tenant, visibility, and read access using server-determined values.
- Encrypt connections and storage according to infrastructure requirements.
- Restrict database/vector store privileges for indexing workers and query applications.
- Delete or disable projections when sources are deleted or data is no longer permitted for processing.
- Audit logs, traces, and prompt payloads to avoid leaking chunks outside the user's scope.

If the application feeds chunks into an LLM, permission checks must happen before sending content to the model. A high similarity score returned by the vector store does not grant read authorization.

## 12. Observability and Sync Reconciliation

A reliable pipeline must measure latency and detect drift. Metrics to monitor:

| Metric | Meaning | Alert When |
|---|---|---|
| Outbox/queue lag | Time from source commit to worker processing. | Exceeds product freshness targets. |
| Indexing success/failure | Rate of events or batches indexed successfully. | Error spikes, prolonged retries, or dead-letter events appear. |
| Source-to-index lag | Time delta between source update and projection update. | Search frequently returns stale revisions. |
| Revision mismatch | Count of results whose `sourceRevision` differs from the current source. | Rising persistently or concentrated on a document type. |
| Orphan chunk count | Chunks with no corresponding source. | Increases after deletions or replacements. |
| Missing projection count | Searchable sources lacking chunks. | Increases after ingestion or rebuilds. |
| Reindex duration | Time required to rebuild the projection. | Exceeds maintenance windows or rollback plans. |

Periodic reconciliation can pull IDs and revisions from the authoritative source, compare them against recorded indexing state, and compile lists of items to rebuild or delete. With proper metadata mappings, you do not need to scan and download full embeddings.

## 13. Common Mistakes

- **Treating the vector store as the source of truth:** status and permissions may be stale. Use `sourceId` to re-read the authoritative source before making business decisions.
- **Dual writing without recovery mechanisms:** one write succeeds while the other fails. Use outbox/CDC or explicit retries and reconciliation.
- **Adding new chunks without cleaning old chunks:** search returns duplicate or outdated content. Track revisions and chunk IDs for controlled replacement.
- **Old events overwriting newer projections:** parallel workers or retries reorder delivery. Compare aggregate revisions and ignore stale events.
- **Deleting entities while leaving embeddings behind:** deleted data keeps appearing in search. Emit tombstones, delete all chunks, and reconcile orphans.
- **Filtering permissions solely via metadata:** metadata can lag or drift. Combine server-side filters with authoritative permission checks at retrieval time.
- **Storing too much data in Documents:** projections bloat and increase data-exposure risk. Include only content and metadata needed for retrieval.
- **Switching models without re-indexing:** old and new vectors live in incompatible spaces. Build a new projection and migrate deliberately.
- **Ignoring indexing lag:** users cannot tell why newly updated content is missing. Monitor queue lag, revision mismatches, and sync status.

## 14. Design Checklist

- [ ] Identify which system owns authoritative data and is responsible for updating it.
- [ ] Define which fields are permitted inside the search projection.
- [ ] Design `sourceId`, `sourceRevision`, `chunkId`, and filterable metadata.
- [ ] Keep `Document` as an indexing representation separate from business entities.
- [ ] Choose an appropriate sync mechanism: outbox, CDC, or batch reconciliation.
- [ ] Design idempotent workers and handle out-of-order events.
- [ ] Establish workflows for updating, deleting, and revoking access across all chunks.
- [ ] Re-read the authoritative source and check permissions before returning results or sending chunks to an LLM.
- [ ] Monitor queue lag, revision mismatches, indexing failures, and orphan chunks.
- [ ] Establish a rebuild/blue-green workflow for model, chunker, or metadata schema changes.

By cleanly separating the authoritative source from the search copy, your system can leverage Spring AI and PGvector's semantic retrieval while keeping state transitions, transactions, and data policies under the owning business system's control.
