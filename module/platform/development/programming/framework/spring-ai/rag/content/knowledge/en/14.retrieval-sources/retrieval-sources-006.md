# Combining Multiple Stores or Independent Document Collections

A Retrieval-Augmented Generation (RAG) application typically starts with a single knowledge store. As business scope expands, information may reside across multiple places: internal policies, technical guides, product documentation, departmental knowledge bases, or data managed by separate teams. A single question may then require evidence from several independent document collections. For example, "Can a customer exchange an activated device, and what is the branch handling process?" might require a return policy from one store, an operational guide from another, and order status information from a business service.

Combining multiple sources broadens coverage, yet also increases complexity: each source may use a different embedding model, vector dimension, metric, metadata schema, access permissions, and update cycle. Querying every source without a strategy risks returning duplicate results, mixing out-of-scope documents, or misranking results when scores across backends do not share a scale.

In **SPRING_AI_RAG**, Spring AI provides the `VectorStore` abstraction for working with vector stores, while `Document` carries document content and metadata. Multiple `VectorStore` instances, multiple collections within one store, or multiple retrieval source types can be combined through an application-built orchestration layer. This lesson covers choosing an architecture, routing queries, parallel searching, merging results, preserving provenance, protecting access permissions, and operating multiple sources observably.

## 1. Why Are Multiple Stores or Document Collections Needed?

Multiple sources arise when knowledge has differing governance, security, or technical boundaries.

| Reason | Example | Consideration |
|---|---|---|
| Different owners | HR, legal, and engineering documents managed by separate teams | Differing update and access permissions |
| Data classification | Public, internal, and restricted documents | Prevent queries from crossing classification levels |
| Tenants or customers | Each organization has its own knowledge store | Data isolation and tenant-based routing |
| Language or embedding model | English and Vietnamese documents indexed with different models | Queries must be transformed or sent to multiple models |
| Lifecycle and freshness | Policy documents update frequently; archived records rarely change | Indexing and deletion on separate schedules |
| Storage technology | One source in a vector database, another in PostgreSQL or a search service | Different adapters, filters, and score semantics |
| Business domain boundaries | Product guides, operational runbooks, and contracts | May need intent routing or concurrent search |

Having multiple folders or document groups does not automatically require creating multiple vector databases. If data shares the same embedding model, permissions, and lifecycle, one vector store with metadata filters can be simpler. Splitting into multiple stores fits when governance, security, vector configuration, or operational requirements genuinely differ.

## 2. Distinguishing Multiple Corpora in One Store vs. Multiple VectorStores

There are two main models.

### One VectorStore, Multiple Logical Collections

Documents are stored together in one backend, carrying metadata to distinguish source, business domain, tenant, language, or version. For example:

```text
Shared VectorStore
  ├── source_id = product-guides
  ├── source_id = support-runbooks
  ├── source_id = security-policies
  └── source_id = release-notes
```

The advantage is simpler connection management and search, making it easy to query multiple corpora at once. However, you must ensure metadata filters are applied properly and the backend can handle the data volume, indexes, and authorization policies.

### Multiple Independent VectorStores

Each corpus or group of corpora has its own `VectorStore`. Stores can use different backends, collections, embedding models, or schemas. The application orchestrates queries across one or more stores and merges results.

The advantage is clear isolation of data, governance, and lifecycle; each source can be tuned independently. In exchange, the application must manage multiple connections, configurations, timeouts, retries, filters, result normalization, and rank fusion.

| Criterion | One Store, Multiple Corpora | Multiple VectorStores |
|---|---|---|
| Operations | Fewer components | More connections and backends |
| Isolation | Relies mainly on metadata and application-layer permissions | Can isolate at the collection, database, or service level |
| Embeddings | Most convenient when sharing model and dimension | Can use separate models or dimensions per source |
| Querying | One request can filter multiple corpora | Requires routing or fan-out across multiple stores |
| Result merging | Single ranking within the same backend | Must normalize and merge results across sources |
| Lifecycle | Typically shares an operational schedule | Can update, back up, and delete each source independently |

The choice should be driven by permission boundaries, embedding configurations, operational needs, and data ownership. Avoid splitting stores merely to organize code by package; clear metadata and adapters may suffice.

## 3. Choosing a Query Strategy: Routing or Multi-Source Search?

With multiple sources, the application must decide where each query goes.

### Intent-Based Routing

The system analyzes the question and selects one or several matching sources. For example, a deployment process question goes to the runbook store; a warranty policy question goes to the product policy store.

Routing reduces call volume and avoids pulling results from irrelevant sources. However, a router can misclassify, especially on questions spanning multiple domains.

### Fan-Out: Querying Multiple Sources

The application sends the same question or tailored variants to multiple sources, then merges results. Fan-out is useful when questions require cross-checking or when which source holds the evidence cannot be determined upfront.

In return, fan-out increases latency, embedding/search cost, and the number of results to process. Querying every source for every question lets weakly relevant sources introduce noise.

### Hybrid Strategy

You can classify intent to pick a group of sources, then fan out within that group. For instance, a support ticket question might concurrently query product documentation and support runbooks, calling the legal policy store only when the question mentions terms or entitlements.

```mermaid
flowchart TD
    Q[Question] --> I[Analyze intent and scope]
    I --> R{Choose strategy}
    R -->|Single clear domain| A[Router selects source]
    R -->|Needs cross-checking| B[Fan-out to multiple sources]
    R -->|Mixed question| C[Select source group then fan-out]
    A --> S1[Matching VectorStore / corpus]
    B --> S2[Stores A, B, C]
    C --> S3[Selected group of stores]
    S1 --> M[Normalize and merge]
    S2 --> M
    S3 --> M
    M --> V[Verify permissions, source, and relevance]
    V --> L[LLM generates grounded answer with citations]
```

The router should return a structured decision such as permitted source IDs, routing rationale, and confidence. Whether the router uses an LLM or rules, access permissions remain determined by the server; the model must never add sources outside the permitted list.

## 4. Standardizing Each Source's Contract

Each source needs a uniform description so the orchestration layer knows how to query it and interpret results. You can define attributes such as:

| Attribute | Purpose |
|---|---|
| `sourceId` | Stable identifier, unique across the application |
| `displayName` | Source name suitable for display to users or in logs |
| `sourceType` | Vector store, keyword search, SQL/API, or other source type |
| `language` | Primary document language or supported language set |
| `embeddingModel` | Model used at index time and for query embeddings |
| `metric` | Cosine, dot product, L2, or backend measurement method |
| `filterCapabilities` | Supported metadata keys and operators |
| `accessPolicy` | Permissions or user scopes allowed to access |
| `freshnessPolicy` | Update cycle and validity status |
| `timeout` | Maximum duration for a single query to the source |
| `required` | Whether the source is mandatory or skippable on error |

This contract prevents the application from assuming every source shares the same filter grammar, scores, or query capabilities. For example, one source may support integer and boolean filters while another supports only string matching. The orchestration layer must map shared conditions onto each adapter's actual capabilities.

## 5. Common Result Model and Provenance

Results from different sources should be converted into a common structure before merging. Preserve each chunk's origin for citations and conflict resolution.

Example of a normalized application-layer result:

```java
import java.util.Map;

record RetrievalHit(
    String sourceId,
    String documentId,
    String chunkId,
    String text,
    Map<String, Object> metadata,
    Integer rank,
    Double rawScore,
    String scoreType
) {}
```

`rawScore` must be accompanied by `scoreType` because one backend may return similarity while another returns distance. Never treat these values as having the same direction or scale. `rank` represents position within that source's own results and is typically useful when merging by rank.

Minimum metadata to preserve:

- `source_id`: retrieval source.
- `document_id` or source document ID.
- `chunk_id`: chunk identifier within the source.
- `title`, `version`, `language`, and `effective_at` if present.
- `page_number`, `section`, or locator to reopen the original passage.
- `retrieved_at` and index version information if auditing is required.

Document identifiers can collide between two stores. Therefore, keys used in the merging system should be namespaced, such as `sourceId + ":" + documentId + ":" + chunkId`. Do not deduplicate two chunks solely because they share the same local ID.

## 6. Querying Multiple VectorStores in Spring AI

Spring AI provides the `VectorStore` interface for interacting with vector backends. This interface does not automatically execute a federated query across all instances. When an application has multiple stores, the service layer must call each store or a group of stores according to a routing strategy.

Example adapter for a single source:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

class VectorStoreSource {

    private final String sourceId;
    private final VectorStore vectorStore;
    private final int candidateK;

    VectorStoreSource(
            String sourceId,
            VectorStore vectorStore,
            int candidateK) {
        this.sourceId = sourceId;
        this.vectorStore = vectorStore;
        this.candidateK = candidateK;
    }

    List<RetrievalHit> search(String query, String trustedFilter) {
        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(candidateK)
            .filterExpression(trustedFilter)
            .build();

        List<Document> documents = vectorStore.similaritySearch(request);
        // Convert Document to RetrievalHit and attach sourceId.
        return mapResults(sourceId, documents);
    }
}
```

`mapResults(...)` in the example is an application-defined mapping function. `trustedFilter` must be constructed following the backend's filter grammar and verified permissions. Never pass an arbitrary user-supplied filter string to the adapter.

The application can register multiple adapters as Spring beans with distinct names or qualifiers and inject them into a `RetrievalCoordinator`. For example:

```java
@Service
class RetrievalCoordinator {

    private final List<VectorStoreSource> sources;

    RetrievalCoordinator(List<VectorStoreSource> sources) {
        this.sources = List.copyOf(sources);
    }

    List<RetrievalHit> searchSelected(
            String query,
            List<String> allowedSourceIds,
            Map<String, String> filtersBySource) {

        return sources.stream()
            .filter(source -> allowedSourceIds.contains(source.sourceId()))
            .flatMap(source -> source.search(
                query,
                filtersBySource.get(source.sourceId())
            ).stream())
            .toList();
    }
}
```

This is an illustrative architecture. In production code, define a common interface for all sources rather than depending directly on a concrete class; check whether a filter exists before calling; handle per-source timeouts and failures individually; and avoid creating beans with mutable state shared across concurrent requests.

## 7. Parallel Search and Source Failure Isolation

When multiple sources are independent, sequential calls can push total latency close to the sum of each source's time. If source A takes 300 ms, B takes 500 ms, and C takes 700 ms, sequential calls may take around 1,500 ms before merging. Parallel search can bring latency close to the slowest source plus orchestration overhead, provided infrastructure and quotas allow.

However, do not spawn an unbounded number of tasks. Each source needs its own timeout, concurrency limit, and retry policy. Use a bounded executor or an async mechanism suited to the application platform.

Illustrative example using `CompletableFuture`:

```java
List<CompletableFuture<SourceSearchOutcome>> futures = selectedSources.stream()
    .map(source -> CompletableFuture.supplyAsync(
        () -> source.search(query, trustedFilterFor(source)),
        retrievalExecutor
    ).completeOnTimeout(
        SourceSearchOutcome.timeout(source.sourceId()),
        source.timeout().toMillis(),
        TimeUnit.MILLISECONDS
    ).exceptionally(error ->
        SourceSearchOutcome.failed(source.sourceId(), error)
    ))
    .toList();

List<SourceSearchOutcome> outcomes = futures.stream()
    .map(CompletableFuture::join)
    .toList();
```

`SourceSearchOutcome`, `retrievalExecutor`, `trustedFilterFor`, and `source.timeout()` are illustrative application components, not built-in Spring AI APIs. Choose a bounded executor, configure realistic timeouts, and ensure canceling or skipping slow tasks does not leak resources.

### Required Sources and Optional Sources

Not every source carries the same criticality. They can be classified as:

- **Required source:** if this source is unreachable, the system lacks sufficient basis to answer a given class of questions.
- **Optional source:** can be skipped on error, provided the answer clearly states the missing evidence scope if that affects the conclusion.

If a required source times out, never interpret results from the remaining sources as if a full search had completed. Return a partial status, ask to retry, or clearly state which source was unreachable. Never report "no documents found" when a source actually failed to respond.

## 8. Merging Results from Multiple Sources

After querying multiple sources, the system must deduplicate and re-rank results. This step is critical because raw scores across backends may not be directly comparable.

### Do Not Add Raw Scores Directly When Semantics Differ

For example:

| Source | Metric | Raw Score | Interpretation |
|---|---|---:|---|
| Store A | Cosine similarity | 0.82 | Higher generally means more relevant |
| Store B | Cosine distance | 0.18 | Lower generally means closer |
| Store C | Dot product | 14.2 | Depends on vector magnitude and configuration |

You cannot conclude Store C is more relevant merely because `14.2` is larger than `0.82`. Even when two sources both use cosine similarity, score distributions can still differ due to models, data, chunking, and index settings.

### Rank Fusion with Reciprocal Rank Fusion

Reciprocal Rank Fusion (RRF) combines result lists based on rank rather than adding raw scores. Common formula:

\[
RRF(d) = \sum_{s \in S} \frac{1}{k_0 + rank_s(d)}
\]

Where:

- (d) is a document or chunk.
- (S) is the set of sources or result lists.
- (rank_s(d)) is the rank of (d) in the results from source (s).
- (k_0) is a constant reducing differences among top positions.

Simple Java example:

```java
Map<String, Double> rrfScores = new HashMap<>();
int rankConstant = 60;

for (List<RetrievalHit> sourceResults : resultsBySource) {
    for (int index = 0; index < sourceResults.size(); index++) {
        RetrievalHit hit = sourceResults.get(index);
        String key = hit.sourceId() + ":" + hit.documentId() + ":" + hit.chunkId();
        int rank = index + 1;
        rrfScores.merge(
            key,
            1.0 / (rankConstant + rank),
            Double::sum
        );
    }
}
```

The example illustrates scoring only. The application must retain the association between the key and `RetrievalHit`, handle a chunk appearing multiple times in the same list, and decide whether to normalize weights across sources. If one source returns more candidates or is queried with more variants, it may carry greater influence; verify this during evaluation.

### Deduplicating and Merging Chunks

Two kinds of duplicates can occur:

- The same chunk returned by multiple queries or search branches.
- Two chunks with different IDs containing identical or near-identical text because the same document was ingested into two sources.

For the same canonical chunk, use namespaced IDs to remove duplicates. For duplicated content across two sources, check which source is authoritative, which version is effective, and which metadata is trustworthy. Never discard a copy solely because text matches if the two sources have different ownership or effective dates.

After merging, you can rerank the candidate set with a shared reranker model, or re-score using the original query. A reranker can improve ordering while also increasing latency and cost; measure before enabling it for every request.

## 9. Preserving Provenance and Citations Across Multiple Stores

When an answer synthesizes multiple sources, users need to know where each claim came from. Every `RetrievalHit` must retain `sourceId`, document, version, and chunk location. When displaying, you can generate namespaced citation IDs such as:

```text
[policy-store:refund-policy-v3:section-4]
[support-runbook:device-return:step-2]
```

Citations must link only to documents the user is permitted to view. Never expose internal URLs, file paths, other tenant names, or sensitive metadata. If a source is accessible only by a specific group, check permissions at citation display time, not only at retrieval time.

When multiple sources conflict, do not let the model arbitrarily pick one passage by order of appearance. Define domain precedence policies:

- Active policy documents are the source of truth for rules.
- Transactional systems are the source of truth for current state.
- Runbooks provide operational instructions, but cannot override policy.
- Archived documents or drafts must never take precedence over published versions.

If no authoritative source can be resolved, the answer must explicitly state the conflict, the relevant source names/versions, and the scope limitation. Never silently merge two incompatible conditions into a fabricated rule.

## 10. Security and Authorization Per Source

Each source may have its own access policy. Being permitted to read corpus A does not mean the user is permitted to read corpus B. The orchestration layer must determine the permitted source list prior to fan-out.

A secure flow:

1. Authenticate the user and obtain tenant, roles, groups, and document permissions from a trusted security context.
2. Build the `allowedSourceIds` list from server-side policy.
3. For each source, translate permissions into a filter matching the backend's metadata schema and grammar.
4. Query each source within its permitted scope.
5. Re-verify permissions and document status before placing content into the prompt or displaying citations.
6. Log source IDs, results, and access status without storing unnecessary sensitive content.

Never take source IDs, tenant IDs, or filter expressions directly from query expansion or user input. Never query every store and then ask the LLM to ignore documents the user is unauthorized to read. Data placed into the prompt can influence the answer and cannot be secured merely by instructing the model to ignore it.

With multiple tenants, also inspect fallback paths, reranking, caching, and stored results. Cache keys must include the appropriate permission scope or tenant; never share retrieval caches across users with differing permissions if result contents differ.

## 11. Updates, Versioning, and Freshness Across Multiple Sources

Independent sources rarely update at the same time. One source may already index a new version while another still holds an old copy. When synthesizing, track:

- When the source document was updated.
- When the document was ingested and embedded.
- Content version and index version.
- Validity status: draft, published, archived, or expired.
- Authoritative source when multiple copies exist.

When a document changes, update or delete stale chunks in the exact store holding it. If the same document is replicated into multiple stores, maintain a synchronization mechanism and confirm all copies have been updated. If one source lags behind, results should reflect data timestamps or exclude the lagging source.

Never compare documents solely by score to determine the newest version. Use metadata version, effective date, and authoritative source. For real-time data such as inventory or order status, prefer business APIs instead of waiting for vector index synchronization.

## 12. Evaluating Multi-Source Retrieval Quality

Evaluation datasets must identify the ground-truth source for each question, not just a flat list of relevant chunks. For each question, you can annotate:

- Required sources that must be queried.
- Optional sources that can supply additional evidence.
- Relevant documents/chunks within each source.
- Authoritative source if information conflicts.
- Expected outcome when a source is unavailable.

Metrics to track:

| Metric | Meaning in Multi-Source Retrieval |
|---|---|
| Recall@k per source | Do ground-truth sources or chunks appear in top-k? |
| Precision@k | How many results are genuinely relevant? |
| Source coverage | Were all required sources retrieved? |
| Source diversity | Do results cover the necessary independent sources? |
| Duplicate ratio | How many results repeat identical content or the same chunk? |
| Fusion quality | Does RRF/reranking improve the ranking of authoritative sources? |
| Citation coverage | Do key claims have citations from appropriate sources? |
| Answer faithfulness | Does the answer stay grounded in sources and handle conflicts properly? |
| Partial failure rate | Proportion of requests missing a source due to timeout/error |
| Latency and cost | Latency, query count, embedding tokens, and generation cost |

Compare at least three configurations: router-selected sources only; fan-out to all sources; and a hybrid strategy. Keep the question set, embedding model, per-source `topK`, and prompt fixed during comparison. If adding a reranker or changing RRF, record it as a separate change.

## 13. Observability and Per-Source Error Handling

With multiple stores, one failure should not obscure visibility into the remaining sources. Each retrieval needs a trace ID and per-source status.

Suggested metrics:

| Group | Metrics |
|---|---|
| Routing | Number of selected sources, routing rationale, router misclassification rate on test sets |
| Per source | Latency, timeouts, connection errors, result count, score distribution |
| Fusion | Input candidate count, post-dedup result count, post-RRF/rerank rankings |
| Security | Sources blocked by permissions, filter errors, results dropped during re-verification |
| Quality | Per-source recall, source coverage, citation coverage, and answer faithfulness |
| Cost | Search calls, query embeddings, reranker calls, context tokens, and cost per request |

Source statuses can be `SUCCESS`, `EMPTY`, `TIMEOUT`, `UNAVAILABLE`, or `DENIED`. Distinguish `EMPTY` from `UNAVAILABLE`: a source returning empty after a successful query differs from a source that failed to respond. If a required source is unavailable, the answer must reflect that the search was incomplete.

Never log full document contents. You can log source IDs, anonymized document IDs, result counts, durations, statuses, and error codes. Restrict trace viewing permissions because source metadata can also reveal internal structure.

## 14. Common Mistakes

- **Fan-out to every source for every question:** increases cost and noise without corresponding quality gains.
- **Using a single threshold across all stores:** scores may have different metrics, directions, and distributions.
- **Adding unnormalized raw scores:** cross-source rankings can become wrong.
- **Not namespacing document IDs:** mistakenly deduplicates two independent documents sharing the same local ID.
- **Dropping provenance:** makes it impossible to cite sources or trace where results came from.
- **Ignoring single-source errors:** answers look complete even though a required source was never queried.
- **Putting all sources into the prompt before enforcing authorization:** data may already be exposed to the model.
- **Ignoring versions and freshness:** outdated documents can outrank newer ones due to higher scores.
- **Caching without permission scope:** users may receive results retrieved under a different permission context.
- **Not evaluating per source:** aggregate metrics hide a single poorly performing corpus.

## 15. Implementation Workflow in a Spring AI RAG Application

When combining multiple stores or independent document collections, follow this sequence:

1. Define corpus boundaries, owners, access permissions, languages, lifecycles, and authoritative sources.
2. Decide between one `VectorStore` with metadata or multiple independent store instances.
3. Define the source contract: source ID, adapter, embedding model, metric, filters, timeout, and required/optional policy.
4. Build a router or fan-out strategy by question type; always resolve permitted sources on the server.
5. Query each source with an appropriate `SearchRequest`; never reuse one threshold or filter grammar if semantics differ.
6. Normalize results into a common structure and namespace IDs.
7. Deduplicate and merge rankings with RRF or a reranker; preserve provenance metadata.
8. Verify permissions, version, freshness, and total tokens before building context.
9. Handle timeouts/errors per source and clearly surface partial results.
10. Evaluate source coverage, recall, precision, citations, answer faithfulness, latency, and cost.
11. Monitor drift, synchronize versions, and recalibrate routing/fusion as the corpus evolves.

Combining multiple sources is more than calling multiple `VectorStore` instances. The application needs an orchestration layer that knows which sources fit, which are permitted, how to interpret scores, and how to merge evidence. When provenance, permissions, score semantics, and per-source status stay explicit, Spring AI RAG can answer questions across multiple knowledge stores while keeping quality and cost under control.

## 16. Self-Check

1. When should you use one `VectorStore` with metadata filters, and when should you split into multiple stores?
2. How does routing differ from fan-out, and what are the trade-offs of each?
3. Why should raw scores from two backends using different metrics not be added directly?
4. Based on what information does RRF merge results?
5. Why must document IDs be namespaced with source ID when merging multiple sources?
6. How must the system distinguish `EMPTY` from `UNAVAILABLE` when a source returns no results?
7. Why must access permissions be determined prior to fan-out rather than filtered after placing documents into the prompt?
