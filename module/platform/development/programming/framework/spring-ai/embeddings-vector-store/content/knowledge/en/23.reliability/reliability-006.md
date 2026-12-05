# Handling Index Visibility Lag and Verifying Data After Writes

A vector write command can return success yet an immediate search query still fails to find the newly added document. This commonly happens when the backend relies on refresh mechanisms, asynchronous update processing, replica synchronization, or read snapshots. It does not necessarily indicate data loss; the data may have been accepted or durably persisted, just not yet through the step that makes it searchable.

In a Spring AI application, clearly separate three outcomes: **the write request was accepted**, **the backend applied the data**, and **the data became visible on the query path used by the application**. `VectorStore.add()` offers a unified abstraction for writing `Document` objects, yet each backend follows its own visibility rules. This lesson explains how to design read-after-write flows, verify post-write data, and handle visibility lag without inducing unnecessary refresh load or retries.

## 1. Distinguishing Write Acknowledgment from Search Visibility

A RAG record typically passes through multiple steps before a user can find it:

1. The system of record saves the new document or revision.
2. The ingestion pipeline extracts content, normalizes it, and splits it into chunks.
3. `EmbeddingModel` generates vectors for each chunk.
4. The application sends the `Document`/embeddings to `VectorStore`.
5. The backend accepts the operation, writes logs or stores data, and schedules internal updates.
6. Indexes/segments/replicas update according to the backend's mechanism.
7. The search path can see the new data.
8. The application verifies the exact ID, revision, metadata, and retrieval results.

~~~mermaid
flowchart TD
    A["Source document / revision"] --> B["Extract + chunk"]
    B --> C["EmbeddingModel"]
    C --> D["VectorStore.add / upsert"]
    D --> E["Write accepted / acknowledged"]
    E --> F["Backend applies write"]
    F --> G["Refresh / consistency / commit"]
    G --> H["Visible to search"]
    H --> I["Verify ID + revision + payload"]
    I --> J["Mark SEARCHABLE"]
~~~

These milestones are not synonymous:

| Milestone | Meaning | Immediately Searchable? |
|---|---|---|
| `RECEIVED` | Application or queue accepted the ingestion request. | Not yet. |
| `EMBEDDED` | Vectors generated for chunks. | Not yet. |
| `ACKNOWLEDGED` | Backend confirmed receipt or recorded the operation. | Backend-dependent; not by default. |
| `APPLIED` | Backend applied the operation to its data state. | May still require a refresh/consistency barrier. |
| `SEARCHABLE` | Queries on the target read path see the record. | Yes. |
| `VERIFIED` | Application verified ID, revision, and expected content/metadata. | Yes, as of verification time. |

For example, an API returning HTTP 200 after enqueuing an event only confirms the event was received. It does not prove embeddings finished generating or vectors were written. Likewise, a backend may confirm durable WAL persistence while not yet exposing the change in the structure queried by search.

Name states after what the system has genuinely verified. If you only have a write acknowledgment, do not tell the user the document is already searchable.

## 2. Read-After-Write Is a Business Requirement

Read-after-write means that after a write operation is confirmed, a subsequent read within the promised scope must see that change. The required guarantee level depends on the business case.

| Scenario | Appropriate Guarantee Level |
|---|---|
| User uploads a document and immediately asks questions about it | Confirm searchable before reporting completion, or show an indexing-in-progress state. |
| Nightly ingestion of thousands of documents | Can accept eventual visibility and verify in batches. |
| Policy updates or revoked documents | Must ensure stale data stops appearing once completion is confirmed. |
| Product recommendations or non-critical content | Can tolerate brief staleness to keep latency low. |
| Integration testing | Use strict consistency modes or await visibility to avoid flaky tests. |

Define an SLO for elapsed time from write acknowledgment to search visibility. For instance, a system might require 99% of new documents to appear within 3 seconds. This is an illustrative target; real thresholds depend on backend, load, and product UX.

Not every request needs synchronous read-after-write. Forcing every write to refresh or wait for replica sync can sharply degrade throughput. Select guarantee levels per business workflow rather than applying the strictest mode to all ingestion.

## 3. What Does Spring AI VectorStore Guarantee?

Spring AI provides `VectorStore` for operations like `add`, `delete`, `similaritySearch`, and other implementation-specific capabilities. `VectorStoreRetriever` exposes a read-only surface. Applications can keep business logic relatively backend-agnostic when only standard vector operations are needed.

However, the common abstraction does not define a portable visibility parameter such as `refresh=wait_for`, `wait=true`, or `consistencyLevel=SESSION`. Those options belong to backend protocols and capabilities. When granular control is needed, Spring AI allows certain implementations to access the native client via `getNativeClient()`; check the documentation and version of the adapter in use.

This leads to a design principle:

- Use `VectorStore` for routine read/write flows.
- Define business states independently of specific backend responses.
- Use an adapter or native client when a specific visibility guarantee is required.
- Write integration tests against the exact production backend and version.

Do not assume `vectorStore.add(documents)` means data is immediately visible across every search replica. Read backend semantics before deciding when to return completion status.

## 4. Identifying the Exact Read Path to Verify

A write may be visible on one read path while invisible on another. Before investigating, determine:

- Which collection/index/table did the application write to?
- Which backend, cluster, replica, or alias does the search service read from?
- Does the query pass through a cache, search gateway, or read replica?
- Does the query apply tenant/category/status filters?
- Does search use the same embedding model, dimensions, and metric as the newly written data?
- Was the document excluded by similarity threshold or Top K?

For example, ingestion writes to index `knowledge-v2` while search alias `knowledge-current` still points to `knowledge-v1`. Refreshing `knowledge-v2` will never make documents appear via the old alias. That is a routing/index-version bug, not refresh lag.

Distinguish three verification checks:

1. **Backend lookup:** fetch the exact document/point by ID to verify whether data exists in the backend.
2. **Search visibility:** query through the exact production search API and filters.
3. **Retrieval quality:** verify the content appears in Top K with an appropriate rank.

A record can pass backend lookup while failing search visibility. It can also be searchable yet absent from Top K for a given question due to ranking, filters, or thresholds.

## 5. Comparing Visibility Mechanisms Across Backends

| Backend | Why Search Might Not See Data Yet | Common Wait/Verification Mechanism |
|---|---|---|
| PostgreSQL + PGvector | Uncommitted transaction, read transaction holding old snapshot, reading via lagging replica. | Commit transaction; read in appropriate transaction/snapshot; verify ID/metadata with SQL. |
| Elasticsearch | Indexing acknowledged, but no refresh has made changes searchable yet. | `refresh=wait_for`; `refresh=true` only when forcing a refresh is genuinely necessary. |
| OpenSearch | Similar to Elasticsearch: refresh interval controls when changes appear in search. | `refresh=wait_for`; avoid forced refreshes. |
| Qdrant | Write acknowledged, but update worker has not finished applying it. | `wait=true`; inspect operation and point by ID. |
| Milvus | Query node/replica has not reached required timestamp; consistency level permits staleness. | `Strong`, `Session`, `Bounded`, or `Eventually` per requirement. |

Do not apply a blanket trick like `Thread.sleep(1000)` across all backends. Visibility timing depends on refresh intervals, queues, replicas, transactions, load, and configuration. Use backend-provided signals or time-bounded checks.

## 6. PostgreSQL and PGvector: Commits Determine Cross-Transaction Visibility

PGvector stores vectors in PostgreSQL tables. With standard SQL operations, there is no search-engine-style refresh step to move rows into an inverted/search segment. What matters is whether the transaction has committed and which snapshot the query runs under.

At `READ COMMITTED`, PostgreSQL's default, a `SELECT` statement sees rows committed before that statement started. A transaction also sees changes made by itself, even before commit. Other transactions cannot see uncommitted data.

With `REPEATABLE READ`, statements within the same transaction share a snapshot established at the first snapshot-taking statement. If that snapshot was taken before a write transaction committed, the reading transaction continues not seeing new rows until it ends and starts a new transaction.

Example:

~~~sql
BEGIN;

INSERT INTO vector_store (id, content, metadata, embedding)
VALUES (
    '2f4d4e31-1f5d-4c4e-8c39-8a2a9e7f0001',
    'Vector store operations guide document',
    '{"sourceId":"guide-01","revision":7}'::json,
    '[0.12, 0.34, 0.56]'::vector
);

-- The current transaction can read changes written by itself.
SELECT id, content
FROM vector_store
WHERE id = '2f4d4e31-1f5d-4c4e-8c39-8a2a9e7f0001';

COMMIT;
~~~

After `COMMIT`, new transactions on the primary can read the row per isolation rules. If the application reads from a PostgreSQL replica, factor in replication lag; committing on the primary does not guarantee the replica has replayed WAL up to that point.

### 6.1. Verifying the Row After Writing

~~~sql
SELECT
    id,
    metadata ->> 'sourceId' AS source_id,
    metadata ->> 'revision' AS revision,
    vector_dims(embedding) AS dimensions
FROM vector_store
WHERE id = '2f4d4e31-1f5d-4c4e-8c39-8a2a9e7f0001';
~~~

This query verifies the row and dimensions. To verify semantic retrieval, also run a similarity query using the exact operator class and filters used by the application.

### 6.2. Watching `@Transactional` Boundaries

If a `@Transactional` service calls `vectorStore.add()` via `PgVectorStore`, the write may run inside the open transaction. A query inside that same transaction sees rows written by itself; other requests only see them after commit.

Do not emit a `SEARCHABLE` event before the transaction containing the write commits successfully. To emit events post-commit, use transaction synchronization or a transactional outbox so an event is never published if the write transaction rolls back.

## 7. Elasticsearch: Near-Real-Time and Refresh

Elasticsearch acknowledges index/update/delete operations before documents necessarily appear in search. Search visibility is controlled by refresh.

The `refresh` parameter has three common options:

| Value | Behavior | When to Use |
|---|---|---|
| `false` (default) | Does not request a refresh; changes become searchable after an appropriate refresh. | High-throughput ingestion accepting near-real-time visibility. |
| `wait_for` | Waits for a refresh to make changes searchable before returning the response. | Flows needing read-after-write confirmation without forcing immediate refreshes. |
| `true` | Forces an immediate refresh on affected shards right after the operation. | Very specific cases needing instant visibility with accepted performance cost. |

Example bulk indexing with `refresh=wait_for`:

~~~http
POST knowledge-chunks/_bulk?refresh=wait_for
{"index":{"_id":"guide-01:7:chunk-001"}}
{"content":"Vector store operations guide","sourceId":"guide-01","revision":7,"embedding":[0.12,0.34,0.56]}
{"index":{"_id":"guide-01:7:chunk-002"}}
{"content":"How to verify data after writes","sourceId":"guide-01","revision":7,"embedding":[0.22,0.14,0.76]}
~~~

Vectors in the example only illustrate the payload; real mappings must match embedding model dimensions. `refresh=wait_for` waits for scheduled refreshes or refreshes triggered by other operations; it does not force an immediate new refresh by itself.

Never set `refresh=true` per chunk. Frequent refreshes create many tiny segments, increasing merge overhead and search cost. When writing multiple chunks, group them into a bulk request and wait once with `refresh=wait_for`.

Additional notes:

- Refresh interval is an index setting and can differ across environments.
- If refresh is disabled via `index.refresh_interval=-1`, `wait_for` can block indefinitely until another operation refreshes the index.
- When the number of listeners waiting for refresh on a shard hits its limit, Elasticsearch may force a refresh so requests do not wait forever; the response may indicate `forced_refresh`.
- Manual Refresh API calls are synchronous and resource-intensive; never use them inside a polling loop.

Spring AI `ElasticsearchVectorStore` uses the `VectorStore` API to add and search `Document` items. If a flow requires `refresh=wait_for`, use the native Elasticsearch client or a custom adapter controlling the `refresh` parameter; do not assume `VectorStore.add()` exposes this parameter.

## 8. OpenSearch: Same Refresh Concept, Verify Version Specifics

OpenSearch likewise uses refresh to make changes from Index, Update, Delete, and Bulk APIs visible to search.

| Value | Meaning |
|---|---|
| `refresh=false` | Default; waits for automatic refresh per `index.refresh_interval`. |
| `refresh=wait_for` | Waits for a refresh to make changes searchable before returning response. |
| `refresh=true` | Forces immediate refresh; can degrade performance. |

Example:

~~~http
PUT knowledge-os/_doc/guide-01:7:chunk-001?refresh=wait_for
{
  "content": "Vector store operations guide",
  "metadata": {
    "sourceId": "guide-01",
    "revision": 7
  },
  "embedding": [0.12, 0.34, 0.56]
}
~~~

When using Spring AI `OpenSearchVectorStore`, the adapter invokes operations via the OpenSearch client. If business logic must wait for search visibility, use the native OpenSearch client or a dedicated write layer to pass `refresh=wait_for`. Do not increase refresh frequency across the whole index merely to satisfy a few requests needing read-after-write.

## 9. Qdrant: `wait` Differs from Write Ordering

Qdrant processes point updates in stages. If a request does not ask to wait, the server may return `acknowledged` once the operation is accepted. That does not guarantee the point has been applied and appears in search results; the operation may still be queued.

If points must be searchable when the write request returns, use `wait=true`:

~~~http
PUT /collections/knowledge/points?wait=true
{
  "points": [
    {
      "id": "2f4d4e31-1f5d-4c4e-8c39-8a2a9e7f0001",
      "vector": [0.12, 0.34, 0.56],
      "payload": {
        "sourceId": "guide-01",
        "revision": 7,
        "content": "Vector store operations guide"
      }
    }
  ]
}
~~~

When using `wait=false`, the response may contain an `operation_id` and `acknowledged` status. Track the operation via the operation status API of your running Qdrant version or run point lookup/search verification afterward.

Distinguish three settings:

- `wait=true`: waits for the update operation to be applied and become searchable.
- `ordering=weak|medium|strong`: controls write ordering under concurrent updates; `strong` serializes via the leader.
- `write_consistency_factor`: number of replicas that must acknowledge a write before the server responds.

`ordering=strong` does not replace `wait=true`. One governs write ordering; the other determines whether the request waits for the update to be applied. Likewise, `write_consistency_factor` is a replica acknowledgment guarantee and should not be equated with verifying the query path.

Qdrant APIs and clients may have different default `wait` settings. Check the exact client/version in use instead of relying on another SDK's default. Spring AI `QdrantVectorStore` can access the native `QdrantClient` via `getNativeClient()` to invoke operations with explicit wait or consistency parameters.

## 10. Milvus: Choosing Consistency Levels by Read Requirement

Milvus supports four consistency levels for search/query:

| Level | Guarantee | Trade-off |
|---|---|---|
| `Strong` | Reads reflect the latest writes by system timestamp. | May wait for query nodes to catch up to timestamp; higher latency. |
| `Session` | Read-your-writes within the same session/client context. | Suits users needing to see writes from their own session. |
| `Bounded` | Permits data staleness within an allowed window. | Balances latency and freshness; Milvus default. |
| `Eventually` | Skips strict freshness checks; reads currently visible state. | Lowest latency, but may miss recent writes. |

Milvus uses `GuaranteeTs` to represent the data timestamp a query node must observe before executing a search. With `Strong`, this timestamp tracks the latest system timestamp; with `Session`, the client uses the session's latest write timestamp; `Bounded` permits a staleness window; `Eventually` relaxes waiting requirements.

Example native Java SDK consistency configuration:

~~~java
SearchParam searchParam = SearchParam.newBuilder()
    .withCollectionName("knowledge")
    .withConsistencyLevel(ConsistencyLevelEnum.SESSION)
    .withMetricType(MetricType.COSINE)
    .withTopK(5)
    // queryEmbedding is a List<Float> in the same embedding space as the collection.
    .withFloatVectors(List.of(queryEmbedding))
    .withVectorFieldName("embedding")
    .build();
~~~

This uses the native SDK; types and builders may vary across Milvus Java SDK versions. Spring AI `MilvusVectorStore` lets you retrieve the native `MilvusServiceClient` via `getNativeClient()` for specialized features. Check the exact Spring AI implementation version, as the adapter may set consistency on internal requests.

Beyond consistency, collections/partitions must be loaded before searching. In modern Milvus versions, new data may reside in growing segments while historical data lives in sealed segments. Do not confuse flush/compaction/index-build timing with the sole prerequisite for searchability; rely on consistency levels and collection load state.

For read-after-write functional tests, use `Strong` or `Session` matching how the test writes data. For recommendations/search that do not need immediate visibility of every write, `Bounded` is usually a sensible starting point. Never pick `Eventually` for flows confirming a document appeared immediately after user upload.

## 11. Why Not Simply Sleep for a Fixed Duration?

Code like this provides no guarantee:

~~~java
vectorStore.add(documents);
Thread.sleep(1000);
return vectorStore.similaritySearch(request);
~~~

One second may suffice locally yet fail when a cluster is merging segments, replicas lag, ingestion backlogs grow, or the embedding provider slows down. Conversely, if a write becomes searchable in 20 ms, most of that sleep is wasted.

A fixed sleep also masks root causes:

- Refresh interval changed.
- Write sits inside an uncommitted transaction.
- Qdrant returned `acknowledged` while the operation is still pending.
- Milvus query uses a consistency level allowing staleness.
- Search alias points to a different index.
- Metadata filter excludes the newly written document.

Wait on visibility signals with a timeout, record elapsed durations, and transition timed-out requests into an investigable state.

## 12. Multi-Layer Data Verification

A thorough check does not merely ask "did search return anything?". It must verify the exact record, revision, and payload.

| Verification Layer | Question | Method |
|---|---|---|
| Write acknowledgment | Did the backend accept the operation? | Check response, exception, operation ID, or transaction outcome. |
| Backend existence | Does the point/document/row exist by ID? | Native get-by-ID or SQL query. |
| Search visibility | Can the production search API see the record? | Query via the exact collection/index, alias, and filters. |
| Payload integrity | Are content, revision, and metadata accurate? | Compare `sourceId`, `revision`, `contentHash`, dimensions, and model version. |
| Retrieval behavior | Do realistic queries find the chunk? | Run known queries and evaluate Top K/Recall@K. |
| Delete visibility | Has the deleted record disappeared? | Verify absence by ID and via filtered search after consistency barrier. |

`VectorStore` does not provide a portable `getById` method across all backends. When exact ID verification is needed, use the native client or query the backend directly. `similaritySearch` checks the search path; it is not an exact record lookup by ID.

### 12.1. Do Not Check Counts Alone

An accurate count does not prove the right records exist. An old chunk may still linger while a new chunk is missing; a batch may have the right count while missing one ID and duplicating another.

For each chunk, store verifiable metadata:

- `sourceId`: source identifier.
- `sourceRevision`: source revision.
- `chunkId` or deterministic ID.
- `contentHash`: checksum of normalized chunk content.
- `embeddingModel` or `embeddingVersion`.
- `ingestionRunId`: pipeline run identifier.

Do not put sensitive content or personal information into logs/metrics merely for verification.

## 13. Designing Stable IDs and Idempotent Operations

A write timeout does not always mean the backend failed to write data. The backend may have completed the write while the response was lost on the network. Retrying with a new ID can create duplicates.

A deterministic ID can be formed from:

~~~text
sourceId + ":" + sourceRevision + ":" + chunkIndex
~~~

When retrying the same revision, reuse the exact ID. Adapters/backends supporting upsert can replace records by ID; verify the capabilities of the implementation in use.

To prevent stale events from overwriting newer revisions:

1. Attach a monotonically increasing revision or version token to each chunk.
2. Check the active revision before applying updates.
3. Ignore events carrying a revision lower than the active revision.
4. Delete or mark chunks of old revisions inactive through a retryable workflow.
5. Mark a source revision complete only after all required chunks are verified.

Idempotency makes retries safer, but it does not replace version guards. A delayed old event arriving after a newer event can still overwrite data if the backend performs blind ID-based upserts without checking revisions.

## 14. Example Writing Documents with Verification Metadata

The service example below writes a chunk using Spring AI `VectorStore`. The ID is deterministic; metadata carries revision and a per-write verification key.

~~~java
import java.util.List;
import java.util.Map;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeIndexer {

    private final VectorStore vectorStore;

    public KnowledgeIndexer(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public String indexChunk(
            String sourceId,
            long revision,
            int chunkIndex,
            String text,
            String contentHash,
            String embeddingVersion,
            String verificationKey) {

        String documentId = sourceId + ":" + revision + ":" + chunkIndex;

        Document document = new Document(
            documentId,
            text,
            Map.of(
                "sourceId", sourceId,
                "sourceRevision", revision,
                "chunkIndex", chunkIndex,
                "contentHash", contentHash,
                "embeddingVersion", embeddingVersion,
                "verificationKey", verificationKey
            )
        );

        vectorStore.add(List.of(document));
        return verificationKey;
    }
}
~~~

The return value is the write's verification key, not proof that the document is searchable. Generate the key once, persist it with the write receipt, and pass the exact same key on retries. The caller must continue the verification flow or persist `WRITE_ACKNOWLEDGED` and let another worker verify visibility.

In production systems, compute `contentHash` from normalized chunk content and store `verificationKey` with the write receipt. Never generate a new key on a retry of the same operation if you need to look up the status of the original write accurately.

## 15. Time-Bounded Visibility Polling

If the backend lacks a suitable wait-for-visibility API or the application must exercise the full search path, poll using a unique metadata filter. The filter narrows candidates to the exact chunk; the query text traverses the same embedding/search path.

~~~java
import java.util.List;
import java.util.Objects;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public class VectorVisibilityVerifier {

    private final VectorStore vectorStore;

    public VectorVisibilityVerifier(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public boolean isSearchable(
            String documentId,
            String verificationKey,
            String originalText) {

        FilterExpressionBuilder filters = new FilterExpressionBuilder();
        var filter = filters.eq("verificationKey", verificationKey).build();

        SearchRequest request = SearchRequest.builder()
            .query(originalText)
            .topK(1)
            .filterExpression(filter)
            .build();

        List<Document> results = vectorStore.similaritySearch(request);

        return results.stream().anyMatch(document ->
            Objects.equals(document.getId(), documentId)
            && Objects.equals(
                document.getMetadata().get("verificationKey"),
                verificationKey
            )
        );
    }
}
~~~

This approach tests both the search path and metadata filtering simultaneously. It works only when the backend adapter supports that filter and the filter key is written to the matching metadata field. For large datasets or exact verification independent of similarity scoring, prefer native get-by-ID.

### 15.1. Using Exponential Backoff and Deadlines

If you choose polling, cap total time and gradually increase intervals between checks:

~~~java
public boolean awaitSearchable(
        String documentId,
        String verificationKey,
        String text,
        int maxAttempts) throws InterruptedException {

    long delayMillis = 100;

    for (int attempt = 0; attempt < maxAttempts; attempt++) {
        if (isSearchable(documentId, verificationKey, text)) {
            return true;
        }

        if (attempt < maxAttempts - 1) {
            Thread.sleep(delayMillis);
            delayMillis = Math.min(delayMillis * 2, 2000);
        }
    }

    return false;
}
~~~

This is a simple example for low-load flows. Production code should enforce a `Duration` deadline, add jitter so multiple workers do not poll in lockstep, and offload checks to an asynchronous scheduler/worker. Never block HTTP requests for long durations merely waiting on indexing.

If the deadline expires before data appears, return `PENDING_VISIBILITY` or `VERIFICATION_TIMEOUT` so verification can continue. Do not automatically conclude the write failed and immediately retry with a new ID.

## 16. Designing Ingestion States and API Responses

A document upload API can respond in two patterns:

**Asynchronous flow:**

- Receive the document and save to the system of record.
- Write an event to an outbox/queue.
- Return `202 Accepted` with an `ingestionId`.
- Worker chunks, embeds, writes vectors, and verifies.
- Client polls status until `SEARCHABLE` or `FAILED`.

**Bounded synchronous flow:**

- Run ingestion and write vectors.
- Await backend visibility using the appropriate mechanism.
- Run verification.
- Return `SEARCHABLE` only if verified before the deadline.
- If the deadline expires, return an in-progress status or a defined business status code.

A simple state machine:

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> EMBEDDING
    EMBEDDING --> WRITING
    WRITING --> WRITE_ACKNOWLEDGED
    WRITE_ACKNOWLEDGED --> VERIFYING
    VERIFYING --> SEARCHABLE
    VERIFYING --> PENDING_VISIBILITY
    PENDING_VISIBILITY --> VERIFYING
    WRITING --> FAILED
    VERIFYING --> FAILED
    SEARCHABLE --> [*]
    FAILED --> [*]
~~~

`PENDING_VISIBILITY` is a recoverable waiting state, not necessarily a permanent error. Persist `lastAttemptAt`, check count, and latest error so workers can continue without producing duplicate writes.

## 17. Handling Batches, Retries, and Partial Failures

Ingesting many chunks can yield mixed outcomes. Do not mark an entire source revision searchable merely because a few chunks have appeared.

For each batch:

1. Build the expected ID list and expected chunk count.
2. Write with a batch size suited to the embedding provider and backend.
3. Persist write/operation state per batch or per chunk.
4. Verify critical IDs and revisions.
5. Retry only failed or not-yet-visible items.
6. Mark the revision complete once defined completeness rules are met.

If the backend returns a partial failure, inspect item-level errors. Never retry an entire batch with random IDs. If a response times out, check deterministic IDs before retrying to determine whether the write was already applied.

With Elasticsearch/OpenSearch, bulk responses can carry per-item errors even when the HTTP request completed. With Qdrant, check operation status when using asynchronous writes. With Milvus, verify insert results and collection/partition/load status. With PostgreSQL, verify transaction commit/rollback and JDBC exceptions.

## 18. Deletes and Updates Also Require Visibility

Deleting a document from the system of record does not mean it vanishes from vector search immediately. Deletions must also pass through the corresponding consistency/refresh mechanism.

Safe workflow:

1. Mark the source or revision `DELETING`/`REVOKED` in the system of record.
2. Block retrieval at the authorization/source-check layer while waiting for index deletion.
3. Issue deletes by ID or metadata filter.
4. Wait for the backend-appropriate visibility barrier.
5. Verify exact absence by ID and search absence via filter.
6. Mark `DELETED` only after verification meets the SLO.

For revoked permissions or urgent deletion requests, do not rely solely on eventual vector store deletion. The authorization layer must block access even while stale vectors still appear in search candidates.

When replacing revisions, use revision-scoped IDs or an explicit active-version strategy. Writing a new revision while deleting an old revision concurrently can cause search to briefly return both. Use metadata such as `activeRevision`/`status` or index aliases/versions to govern the transition.

## 19. Reasons Verification Fails to See Data

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Write API succeeds, immediate search returns empty | Refresh/operation/consistency has not completed. | Inspect backend visibility mechanism and operation status. |
| Native get-by-ID finds point, similarity search does not | Search index/refresh not updated, or filter/threshold excluded it. | Run search with minimal filters and without high thresholds. |
| PostgreSQL primary sees row, app search does not | Transaction uncommitted, read replica lag, or stale snapshot. | Check transaction boundaries, datasource routing, and isolation level. |
| Only some chunks in batch appear | Partial failure, oversized batch, or worker retries unfinished. | Reconcile expected ID set and item-level responses. |
| Search returns old revision | Delayed old event, stale cache, or flawed ID/version strategy. | Compare source revision, write ordering, and cache keys. |
| Visible on one replica but missing on another | Replication/consistency lag. | Check replica health, consistency level, and read routing. |
| Filter returns empty despite document existing | Metadata key/type/value mismatch. | Inspect raw payload and compare data types. |
| Search alias misses document | Alias points to another index or applies a restrictive alias filter. | Inspect actual index/collection and alias target. |
| Search returns wrong document despite right ID | Incompatible embedding model/version, dimensions, or preprocessing. | Compare embedding metadata and query model. |
| Qdrant operation acknowledged but not visible | Write accepted, update not yet applied. | Check operation status and use `wait=true` where visibility is required. |
| Milvus search slow or missing recent writes | Consistency level permits staleness or collection not properly loaded. | Check consistency, `GuaranteeTs`, load state, and partitions. |

Do not increase refresh frequency or consistency levels before identifying which step blocks the request. If the bug is a wrong alias or metadata filter, forcing refreshes will not fix it.

## 20. Tracking Visibility Lag and Freshness SLOs

Record timestamps at key milestones:

- `source_committed_at`
- `embedding_completed_at`
- `write_started_at`
- `write_acknowledged_at`
- `first_searchable_at`
- `verification_completed_at`

Two useful metrics:

~~~text
write_to_searchable_lag = first_searchable_at - write_acknowledged_at
source_to_searchable_lag = first_searchable_at - source_committed_at
~~~

Track p50/p95/p99 percentiles of visibility lag rather than averages alone. A handful of very slow writes can hurt UX even while the average remains low.

Recommended metrics:

| Metric | Purpose |
|---|---|
| `vector.write.ack.count` | Count of writes acknowledged by backend. |
| `vector.visibility.success.count` | Count of documents passing search verification. |
| `vector.visibility.lag` | Time from acknowledgment to visibility. |
| `vector.visibility.pending` | Count of documents awaiting visibility. |
| `vector.verification.failure` | Count of verification failures or deadline expirations. |
| `ingestion.queue.lag` | Delay from source event to worker processing. |
| `embedding.duration` | Time spent generating embeddings. |
| `vector.backend.write.duration` | Time spent by backend handling write requests. |

Metric tags should use only low-cardinality values such as backend, operation, collection class, or environment. Never attach `documentId`, `sourceId`, tenant ID, or query text as metric tags, as they create high cardinality. Use controlled traces/logs to investigate individual operations.

Alert when p95 visibility lag exceeds the SLO, `PENDING_VISIBILITY` counts climb continuously, queue lag grows, or verification timeout rates breach thresholds. For Elasticsearch/OpenSearch, watch refresh/merge; for Qdrant, watch pending operations and optimizers; for Milvus, watch service time/replicas and load state; for PGvector, watch transactions, connection pools, and replica lag.

## 21. Read-After-Write Implementation Checklist

- [ ] Treated write acknowledgment, backend applied, and search visibility as three distinct states.
- [ ] Defined visibility lag SLOs per business workflow.
- [ ] Identified the exact index/collection/table and read route to verify.
- [ ] Used deterministic IDs and revisions for idempotent retries.
- [ ] Recorded `sourceId`, `revision`, `chunkId`, `contentHash`, and model version in metadata.
- [ ] For PGvector, verified transaction commits and reads on the intended primary/replica/snapshot.
- [ ] For Elasticsearch/OpenSearch, used `refresh=wait_for` when read-after-write is truly required; avoided per-chunk forced refreshes.
- [ ] For Qdrant, distinguished `wait=true`, write ordering, and write consistency factor.
- [ ] For Milvus, selected `Strong`, `Session`, `Bounded`, or `Eventually` per business need.
- [ ] Verified collections/partitions are loaded when required by the backend.
- [ ] Used native get-by-ID for exact verification when the generic `VectorStore` API is insufficient.
- [ ] Executed search verification through the production filters/aliases/route.
- [ ] Verified payload, revision, content hash, and embedding version rather than checking counts alone.
- [ ] Used bounded polling/backoff without blocking requests for long periods.
- [ ] Checked item-level errors and partial failures in batches.
- [ ] Never retried with new IDs after a timeout before checking whether the prior write applied.
- [ ] Verified delete visibility and enforced authorization guards while deletion is pending.
- [ ] Tracked p95/p99 visibility lag, pending counts, and verification failure rates.
- [ ] Rehearsed slow refreshes, replica lag, timeouts, partial batches, and stale events.

Vector search reliability depends on the application knowing the exact state of its data. By separating acknowledgment from search visibility, waiting with backend-appropriate mechanisms, and verifying IDs/revisions along the real read path, a system can respond honestly to users, retry safely, and catch missing new data or lingering stale data early.

## References

- [Spring AI 2.1 Reference: Vector Databases and VectorStore API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI 2.1 Reference: PGvector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Spring AI 2.1 Reference: Elasticsearch](https://docs.spring.io/spring-ai/reference/api/vectordbs/elasticsearch.html)
- [Spring AI 2.1 Reference: OpenSearch](https://docs.spring.io/spring-ai/reference/api/vectordbs/opensearch.html)
- [Spring AI 2.1 Reference: Qdrant](https://docs.spring.io/spring-ai/reference/api/vectordbs/qdrant.html)
- [Spring AI 2.1 Reference: Milvus](https://docs.spring.io/spring-ai/reference/api/vectordbs/milvus.html)
- [Elasticsearch Reference: Refresh parameter](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/refresh-parameter)
- [OpenSearch Documentation: Refresh parameter](https://docs.opensearch.org/latest/api-reference/document-apis/index/)
- [Qdrant Documentation: Points and Awaiting Result](https://qdrant.tech/documentation/manage-data/points/)
- [Qdrant Documentation: Consistency Guarantees](https://qdrant.tech/documentation/scaling/consistency-guarantees/)
- [Milvus Documentation: Consistency](https://milvus.io/docs/consistency.md)
- [PostgreSQL Documentation: Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
- [Spring Framework Reference: Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html)
