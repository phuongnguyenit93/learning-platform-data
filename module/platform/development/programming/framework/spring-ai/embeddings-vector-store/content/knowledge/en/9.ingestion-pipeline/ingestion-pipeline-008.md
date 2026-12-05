# Designing the Ingestion Flow Independent of the Query Path

In a semantic search system, the **ingestion pipeline** and **query pipeline** have different goals, processing cadences, and resource requirements. Ingestion receives documents, extracts content, normalizes text, splits into chunks, generates embeddings, and updates the vector store. The query pipeline receives user questions, generates query embeddings, finds relevant chunks, and returns results within a short latency window.

For the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, these two flows should be designed as independent components connected via data contracts and the vector store. This organization lets ingestion handle heavy workloads and re-run on failures, while keeping query pipeline latency steady without waiting on document extraction or re-embedding source data.

## 1. Two Flows Solving Two Different Problems

Ingestion is typically triggered when new documents arrive, content changes, access permissions are updated, or re-indexing is required. A single document may require multiple CPU, I/O, embedding provider, and database write steps. The work can take anywhere from a few seconds to several minutes and can run asynchronously.

The query pipeline is triggered when users search. It typically authenticates the user, applies filters, generates a query embedding, queries the vector store, and verifies source permissions. This path is latency-sensitive and must serve steadily even when ingestion is running a heavy load.

| Aspect | Ingestion Pipeline | Query Pipeline |
|---|---|---|
| Trigger | New documents, updates, deletions, permission changes, reindexing. | User submits a question or query. |
| Core work | Extraction, normalization, chunking, embedding, index upsert/delete. | Embed query, similarity search, filtering, source verification, and response. |
| Cadence | Event-driven, batched, or scheduled. | Driven by user interaction traffic. |
| Load profile | Can spike heavily during bulk imports/rebuilds. | Typically requires low, predictable latency. |
| Resources | CPU, memory, file I/O, embedding throughput, and DB writes. | Query embedding CPU/GPU, DB connections, and search latency. |
| Error handling | Retries, checkpoints, dead-lettering, resumption, and reconciliation. | Timeouts, fallbacks, time budgets, and graceful error responses. |
| Output | Search projection consisting of chunks, embeddings, and metadata. | List of relevant chunks/documents with source info. |
| Deployment rhythm | Can run dedicated workers and scale by queue depth. | Can run dedicated APIs/services and scale by request rate. |

Separating the two flows does not mean they share no data. They share metadata contracts, compatible embedding models, and the vector store. Independence lies in responsibilities, processing lifecycles, scaling capabilities, and fault tolerance.

## 2. Overall Architecture

A reference architecture comprises the document-owning system, an event queue, ingestion workers, and a query service. The vector store is where the two flows meet: ingestion writes the search projection, and query reads that projection.

```mermaid
flowchart LR
    subgraph SOURCE["Business Source"]
        A["Document management API"] --> B["Canonical source DB"]
        B --> C["Transactional outbox"]
    end

    subgraph INGEST["Ingestion pipeline"]
        C --> D["Event dispatcher / queue"]
        D --> E["Ingestion workers"]
        E --> F["Fetch + extract + normalize"]
        F --> G["Chunk + metadata"]
        G --> H["EmbeddingModel"]
        H --> I["VectorStore.add / delete"]
    end

    subgraph QUERY["Query pipeline"]
        Q["User query"] --> R["Query API + authorization"]
        R --> S["EmbeddingModel query"]
        S --> T["VectorStore similaritySearch"]
        T --> U["Validate source + access"]
        U --> V["Relevant chunks / response"]
    end

    I --> VS[("Vector store / PGvector")]
    VS --> T
```

In the diagram, workers and the query service can be two independent deployments. They may share the same `EmbeddingModel` implementation or run the same model/version across two processes. If embeddings run via a remote API, both flows can share a provider while maintaining separate quota and concurrency budgets. If embeddings run locally, each deployment must provision its corresponding model and runtime resources.

## 3. Responsibilities of the Ingestion Pipeline

Ingestion workers are responsible for turning source data into a retrievable search projection. A typical flow includes:

1. Receive an event containing `sourceId`, revision, and change type.
2. Read the canonical source snapshot or document artifact for the target revision.
3. Check status, tenant scope, and indexing eligibility policy.
4. Extract content from PDF, HTML, Office, Markdown, or other supported formats.
5. Normalize text, strip boilerplate, and fix deterministic extraction errors.
6. Split content into chunks according to structure and token budgets.
7. Build `Document` instances with stable IDs and source metadata.
8. Call `VectorStore.add` to generate embeddings and write chunks, or use a dedicated embedding flow if finer control is needed.
9. Confirm the revision is indexed, record job state, and emit metrics.

Ingestion does not need to serve user search requests. Workers can process more slowly, retry, and resume from checkpoints. However, they must ensure stale events never overwrite newer revisions and old chunks do not linger indefinitely.

### 3.1. Ingestion State Model

Track indexing state separately from the document's business state. For example:

| Indexing State | Meaning |
|---|---|
| `PENDING` | Indexing request received, waiting for a worker. |
| `PROCESSING` | Worker is extracting, chunking, or generating embeddings. |
| `INDEXED` | Corresponding revision was successfully written to the vector store. |
| `FAILED_RETRYABLE` | Transient error; eligible for retry. |
| `FAILED_FINAL` | Data or configuration error requiring intervention. |
| `DELETE_PENDING` | Source was deleted/revoked and projection cleanup is underway. |
| `DELETED` | Chunks belonging to the target projection have been removed or invalidated. |

Indexing state does not replace `PUBLISHED`, `ARCHIVED`, or other business states. A document can be `PUBLISHED` while indexing is still `PROCESSING`; the query pipeline must know how to handle this window per product requirements.

## 4. Responsibilities of the Query Pipeline

The query service should perform just enough steps to respond rapidly while enforcing authorization:

1. Authenticate the user and obtain tenant/roles from a trusted identity.
2. Normalize the query using rules compatible with ingestion.
3. Generate the query embedding using a model and version compatible with stored vectors.
4. Construct a `SearchRequest` with Top K and server-determined filters.
5. Call `VectorStore.similaritySearch` to retrieve candidate chunks.
6. Re-read the canonical source or verify current status/permissions before using results.
7. Preserve scores, ordering, and required metadata; then return chunks, group by document, or pass into reranking/RAG.

The query pipeline should never re-extract source files, run chunkers, or embed whole documents while the user waits. Those steps belong to ingestion and must finish before content becomes searchable.

## 5. Connecting the Two Flows via Events and Search Projections

Do not force a document update API to wait for the entire embedding process to finish. The business API can commit changes and write an outbox event in the same transaction. A dispatcher forwards events to a queue; workers consume events and process asynchronously.

Events should carry identifiers and version info, for example:

```json
{
  "eventId": "evt-01J...",
  "eventType": "DocumentUpdated",
  "sourceId": "guide-42",
  "sourceRevision": 8,
  "tenantId": "tenant-a",
  "occurredAt": "2026-11-28T10:00:00Z"
}
```

It is unnecessary to put full document content into the message. Typically, send `sourceId` and revision and let workers read the canonical source or stored artifact. This keeps messages small and avoids creating another content copy with an unclear lifecycle. If the source can change before the worker reads it, the worker must read the exact requested revision or check the current revision and skip stale events.

A transactional outbox ensures source changes and events commit in the same transaction. Queues usually deliver events at least once, so workers must be idempotent. Late arrivals or retries must never revert the projection back to an older revision.

## 6. Designing Shared Metadata for Ingestion and Query

Both flows must agree on a metadata schema. Ingestion populates metadata; query uses those fields for filtering, traceability, and freshness checks.

A reference schema:

| Field | Written by Ingestion | Used by Query |
|---|---|---|
| `sourceId` | Source document identifier. | Re-read canonical record and group chunks by document. |
| `sourceRevision` | Source revision at indexing time. | Detect results belonging to stale revisions. |
| `tenantId` | Tenant resolved from canonical source. | Filter by tenant from authenticated identity. |
| `visibility` / `accessScope` | Access scope allowed for indexing. | Narrow candidates and enforce permissions. |
| `chunkId` | Stable ID per chunk. | Deduplicate, trace, and manage deletions. |
| `chunkIndex` | Chunk position within the revision. | Reorder or display source location. |
| `headingPath` / `page` | Document structure and location. | Display source citations and select context. |
| `embeddingModelVersion` | Model/version used to generate vectors. | Ensure query vectors use a compatible model. |
| `chunkerVersion` | Chunking ruleset. | Distinguish projections produced by different strategies. |

Metadata filters do not replace authorization. The query service must obtain tenant and permissions from server-side identity, never trusting filter values submitted by clients. Before returning content or sending chunks to an LLM, verify current status on the canonical source.

## 7. Spring AI Example: Ingestion Worker Writing Vectors

The example below illustrates a service invoked by a queue consumer or worker scheduler. `DocumentChunker` and `SourceDocumentRepository` are application business abstractions.

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class DocumentIndexingWorker {

    private final SourceDocumentRepository sourceRepository;
    private final DocumentChunker chunker;
    private final VectorStore vectorStore;
    private final IndexingStateRepository stateRepository;

    public DocumentIndexingWorker(
            SourceDocumentRepository sourceRepository,
            DocumentChunker chunker,
            VectorStore vectorStore,
            IndexingStateRepository stateRepository) {
        this.sourceRepository = sourceRepository;
        this.chunker = chunker;
        this.vectorStore = vectorStore;
        this.stateRepository = stateRepository;
    }

    public void index(String sourceId, long requestedRevision) {
        SourceDocument source = sourceRepository
            .findRevision(sourceId, requestedRevision)
            .orElseThrow();

        if (!source.isSearchable()) {
            stateRepository.markDeletePending(sourceId, requestedRevision);
            return;
        }

        List<String> chunkTexts = chunker.split(source.text());
        List<Document> chunks = java.util.stream.IntStream
            .range(0, chunkTexts.size())
            .mapToObj(index -> new Document(
                sourceId + ":v" + requestedRevision + ":" + index,
                chunkTexts.get(index),
                Map.of(
                    "sourceId", sourceId,
                    "sourceRevision", requestedRevision,
                    "tenantId", source.tenantId(),
                    "chunkIndex", index,
                    "chunkerVersion", "semantic-v1"
                )
            ))
            .toList();

        vectorStore.add(chunks);
        stateRepository.markIndexed(sourceId, requestedRevision, chunks.size());
    }
}
```

This is a high-level example. In production, handle missing documents, outdated revisions, empty chunk lists, deleting old projections, and retries when `vectorStore.add` fails. When replacing by revision, write the new revision first, then switch the active revision or clean up the old revision via a recoverable workflow. Do not treat adding multiple documents as an atomic transaction unless the backend explicitly guarantees it.

## 8. Spring AI Example: Read-Only Query Service

The query service uses the same `VectorStore` abstraction, yet executes a short request-serving flow:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class DocumentQueryService {

    private final VectorStore vectorStore;
    private final QueryFilterFactory filterFactory;
    private final DocumentAccessPolicy accessPolicy;

    public DocumentQueryService(
            VectorStore vectorStore,
            QueryFilterFactory filterFactory,
            DocumentAccessPolicy accessPolicy) {
        this.vectorStore = vectorStore;
        this.filterFactory = filterFactory;
        this.accessPolicy = accessPolicy;
    }

    public List<Document> search(String query, UserContext user) {
        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(8)
            .filterExpression(filterFactory.forUser(user))
            .build();

        return vectorStore.similaritySearch(request).stream()
            .filter(document -> accessPolicy.canRead(user, document))
            .toList();
    }
}
```

`UserContext`, `QueryFilterFactory`, and `DocumentAccessPolicy` are illustrative components. `QueryFilterFactory` builds filters from authenticated tenant and access scope while serializing/escaping values according to the syntax supported by the vector store. `DocumentAccessPolicy` checks current permissions against the canonical source after retrieval. In multi-tenant systems, never run an unrestricted query and rely solely on in-memory post-filtering.

The two services can share the same `VectorStore` abstraction while running in separate processes or deployments. Sharing an interface does not require sharing thread pools, queues, autoscaling rules, or resource budgets.

## 9. Independent Deployment and Resource Scaling

Ingestion and query have distinct load profiles, so they should scale independently.

### 9.1. Scaling Ingestion by Queue Depth

During large imports, queue depth and indexing wait times rise. You can scale up ingestion workers or concurrency within embedding provider, CPU/GPU, and database limits. When the queue drains, scale workers down to save resources.

Limits to monitor:

- Pending documents and chunks.
- In-flight embedding batches.
- Provider rate limits and quotas.
- CPU, RAM/native memory, and cache capacity if running local models.
- PostgreSQL/PGvector connection pools and write throughput.
- Average processing time per document and per chunk.

### 9.2. Scaling Query by Request Rate and Latency

The query service typically scales by request rate, p95 latency, concurrent queries, and connection pool limits. It must be shielded from heavy ingestion write bursts competing for database resources.

Measures you can apply:

- Separate connection pools or workload budgets where infrastructure supports them.
- Caps on Top K, timeouts, and query concurrency.
- Time-bounded caching for popular queries when data and permissions permit.
- Dedicated read replicas or separate search infrastructure when backend and consistency requirements support them.
- Prioritizing interactive requests during resource contention based on defined SLOs.

Do not scale ingestion concurrency solely by adding workers. If the provider or database is already saturated, adding workers increases queue lag, retries, and query latency together.

## 10. Data Consistency and Search Readiness

Because ingestion runs asynchronously, the query pipeline may briefly observe stale data. Explicitly define what level of freshness the product requires.

| Scenario | Suggested Handling |
|---|---|
| Newly created document | Return indexing status; only announce searchable once projection is ready. |
| Recently updated document | Compare `sourceRevision` with current revision; drop or verify stale results. |
| Deleted document | Emit tombstone/delete event; verify canonical source to block results even before index deletion finishes. |
| Permissions recently revoked | Enforce authorization at query time; never rely solely on cached metadata. |
| Worker retrying | Keep indexing status and monitor lag; never mark `INDEXED` before confirming write success. |
| Reindexing new model | Use a separate projection version and switch queries only to the verified version. |

Track state by `sourceId`, `sourceRevision`, `embeddingModelVersion`, and `chunkerVersion`. The query service can use this state to decide whether to drop stale results, show an updating notice, or continue using the active revision.

## 11. Changing Models and Re-Indexing Without Disrupting Queries

When changing embedding models, vector dimensions, or chunking logic, never update vectors in place if doing so mixes vectors from two incompatible spaces in the same index. Build a new projection in parallel instead.

Reference blue-green workflow:

1. Keep the query service reading the current projection (blue).
2. Create a new projection (green) with explicitly identified model, dimension, metric, and chunker version.
3. Run an ingestion rebuild from a canonical source snapshot into green.
4. Continue routing new change events to green as well, or replay events emitted during the rebuild.
5. Reconcile source counts, chunk counts, revisions, errors, and access permissions.
6. Run retrieval benchmarks and check latency on green.
7. Switch the query service to green via configuration/alias or an appropriate routing mechanism.
8. Monitor post-cutover, retain blue during the rollback window, and only then clean up.

Throughout the process, ensure new changes arriving after the snapshot are not lost. Use outbox offsets, CDC positions, or event sequences to replay changes that occurred during the rebuild.

## 12. Security Between the Two Flows

Ingestion holds permission to read source documents and write search projections; the query service holds permission to search and read sources authorized for the user. Grant these two permission sets separately under the principle of least privilege.

- Ingestion workers read only sources and fields authorized for indexing.
- The query service has no permission to mutate source content or arbitrarily write to the index unless required.
- Tenant, visibility, and access scope metadata must be populated server-side from trusted sources.
- Query filters must be constructed from authenticated identities rather than accepting arbitrary client filter expressions verbatim.
- Before passing chunks to an LLM or returning content to users, verify current permissions against the canonical source.
- Deletions or permission revocations must emit events to purge search projections and related copies.
- Logs should avoid recording full sensitive document contents or chunks unnecessarily.

Separating deployments also enables distinct network policies, secrets, and service accounts. Ingestion may need file store and queue access; the query service may need only queue/status read (if needed) and vector store query access.

## 13. Observing Both Flows with Separate SLIs/SLOs

Monitoring only overall application health makes it hard to tell whether an incident lies in indexing or retrieval. Define separate metrics for each flow and monitor their intersection.

| Group | Metric | Operational Question |
|---|---|---|
| Ingestion | Queue depth and queue lag | How long do documents wait for indexing? |
| Ingestion | Success/failure/retry rate | Are workers processing reliably? |
| Ingestion | Documents/chunks per second | Is ingestion throughput meeting targets? |
| Ingestion | Embedding latency and provider quota | Is the provider/model becoming a bottleneck? |
| Ingestion | Index write latency | Is PGvector keeping pace with ingestion writes? |
| Query | Request rate and error rate | Is the query service handling traffic cleanly? |
| Query | Latency p50/p95/p99 | Is response latency within SLO? |
| Query | Retrieval result count and empty-result rate | Are queries frequently returning no matches? |
| Query | Search latency and query embedding latency | Is slowness in embedding or vector search? |
| Intersection | Index freshness and revision mismatch | How fresh is the data seen by queries? |
| Intersection | Post-retrieval authorization rejections | Are many candidates stale or no longer authorized? |

Attach `traceId`, `eventId`, `sourceId`, and revision to logs/traces at an appropriate level to link a source change to its indexing status. For queries, log the index/model version and result count while avoiding sensitive content.

## 14. Common Architectural Mistakes

- **Making query requests extract and index documents:** response latency becomes tied to file parsing and embedding. Move that work to ingestion workers.
- **Sharing a single processing flow and unbounded thread pool:** bulk imports starve search resources. Separate worker pools, concurrency, and resource budgets.
- **Blocking update APIs until embedding completes:** users wait on heavy background work. Use an outbox/queue and asynchronous indexing states.
- **Lacking searchable status:** queries return unpredictable results while documents are half-indexed. Track revisions and projection states.
- **Old events overwriting newer index state:** retries or parallel workers process out of order. Compare revisions and make workers idempotent.
- **Using incompatible models across the two flows:** query vectors live in a different space from stored vectors. Version models and reindex on changes.
- **Treating query metadata filters as authorization:** permissions may change after indexing. Re-verify current permissions on the canonical source.
- **Re-indexing in place when changing dimensions:** mixes incompatible vectors or causes downtime. Build a new projection version and perform a controlled cutover.
- **Leaving ingestion uncapped:** overloaded queues and databases drive up query latency. Apply backpressure and worker limits.
- **Measuring only worker health without measuring freshness:** workers appear healthy while projections lag behind. Track source-to-index lag and revision mismatches.

## 15. Design Checklist

- [ ] Clearly defined responsibilities and boundaries between ingestion and query pipelines.
- [ ] Process ingestion asynchronously via an outbox/queue or equivalent mechanism.
- [ ] Keep the query path short; never parse documents or index inside search requests.
- [ ] Define indexing status separately from business status.
- [ ] Align metadata schema and embedding/chunker versions across both flows.
- [ ] Use stable chunk IDs, revisions, and idempotency to guard against duplicate or stale events.
- [ ] Design projection updates, deletions, and permission revocations.
- [ ] Verify current permissions post-retrieval before returning or sending chunks to an LLM.
- [ ] Scale workers by queue depth and query services by requests/latency under separate limits.
- [ ] Measure queue lag, indexing throughput, query p95, and index freshness.
- [ ] Maintain a blue-green reindexing and rollback procedure for model or chunking changes.
- [ ] Test worker crashes, provider rate limits, queue spikes, and slow databases while queries remain under load.

Designing the two flows independently enables the system to ingest and update documents at ingestion's pace while serving searches under its own SLOs. Shared metadata contracts, revisions, and index status provide the essential bridge so the query pipeline knows which data is ready and still valid.
