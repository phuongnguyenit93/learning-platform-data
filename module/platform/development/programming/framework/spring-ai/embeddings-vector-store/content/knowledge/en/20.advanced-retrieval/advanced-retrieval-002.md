# Combining Keyword Search and Vector Search Based on Store Capabilities

Keyword search and vector search address two different kinds of needs. Lexical search finds words, phrases, and identifiers that appear in documents; vector search finds content whose meaning is close to the question even when the phrasing differs. Combining both branches helps the system preserve keyword precision while expanding semantic document recall.

In a Spring AI application, the implementation depends on the capabilities of the `VectorStore` being used. Some backends offer native hybrid search, allowing keyword and vector queries to run in a single request with server-side ranking fusion. For backends that only expose similarity search through the `VectorStore` interface, the application can call a search adapter for lexical search, call `VectorStore` for dense retrieval, and merge the two result lists.

Never assume every `VectorStore` exposes the same hybrid API or scoring semantics. This article explains the principles of lexical and dense retrieval, two hybrid implementation approaches, Reciprocal Rank Fusion (RRF), keeping filters and access controls consistent, Spring AI integration, and a benchmarking workflow to select the right combination strategy.

## 1. Two complementary search approaches

### 1.1. Keyword search (lexical search)

Lexical search matches words and phrases in the query against indexed content. Search engines typically use an inverted index and ranking algorithms such as BM25.

Example query:

~~~text
Spring AI PgVectorStore max-document-batch-size
~~~

Lexical search can prioritize documents containing the exact names `PgVectorStore` and `max-document-batch-size`. This is advantageous when queries contain:

- Class, method, package, or API names.
- Error codes, product SKUs, contract numbers, or IDs.
- Versions, metadata field names, and configuration values.
- Exact phrases or quotes to locate verbatim.
- Rare keywords with high discriminative power.

Lexical search may miss documents that express the same idea using different words. If a user asks "how to limit the number of chunks written to the vector store," a document containing the phrase "batch size" may not rank high if it lacks overlapping keywords.

### 1.2. Vector search (dense semantic search)

Vector search converts the question and document content into embeddings. The system finds nearby vectors according to the configured metric, such as cosine similarity, dot product, or Euclidean distance.

Example query:

~~~text
How to control the number of documents written in a single batch to the vector store?
~~~

Vector search can find documents discussing `max-document-batch-size` even though the question does not contain the exact property name. It is useful when:

- Users phrase questions naturally or do not know the technical terminology.
- Queries use synonyms or wording different from the documents.
- Contextually related content needs to be found.
- Multiple complementary passages must be retrieved to answer a synthesis question.

Vector search may rank documents containing exact codes or strings poorly if the embedding does not treat those identifiers as prominent signals. It can also return documents on the same topic that lack the specific detail the user asked for.

### 1.3. Quick comparison

| Aspect | Lexical search | Dense vector search |
|---|---|---|
| Primary signal | Terms, phrases, and term statistics | Distance between embeddings |
| Strong at | Exact terms, IDs, API names, error codes | Semantics, paraphrases, intent |
| Score | E.g. BM25 | Similarity/distance per metric |
| Embedding model dependency | Not required | Yes |
| Synonym sensitivity | Depends on analyzer/synonyms | Generally handles better |
| Identifier lookup | Generally more accurate | Can be unstable |
| Language | Depends on analyzer, tokenizer | Depends on embedding model |
| Cost | Lexical index and query | Embeddings, vector index, and query |

The two search types do not compete to replace each other. For many applications, they are two candidate sources carrying complementary signals.

## 2. When should you use hybrid search?

Hybrid search is especially useful when a query combines broad semantic intent with details that require exact matching.

Examples:

| Query | Lexical search contribution | Vector search contribution |
|---|---|---|
| PGVEC-042 dimension 1536 | Captures exact error code and dimension | Finds guides explaining similar errors |
| EmbeddingModel timeout when ingesting PDF | Captures API names and terminology | Finds articles describing the same scenario with different wording |
| how to filter documents by tenant | Finds passages containing tenant, filter | Semantically finds authorization implementation patterns |
| max-document-batch-size | Finds the exact property | Finds docs explaining batch limits |
| cannot retrieve the latest version | Captures version, latest, active | Finds versioning and index update workflows |

Hybrid search is not always necessary. If the application only looks up error codes or IDs, lexical search may suffice. If users ask natural-language questions and the corpus does not depend on exact identifiers, vector search may suffice. Use hybrid search when benchmarks show the two branches add value to each other.

## 3. Hybrid retrieval architecture

A general pipeline:

~~~text
                       User Query
                           |
                   Query normalization
                           |
                Build tenant / ACL filters
                           |
              +------------+-------------+
              |                          |
              v                          v
       Lexical Search              Dense Vector Search
       BM25 / exact terms           EmbeddingModel
              |                          |
              v                          v
       Keyword candidates          Vector candidates
              |                          |
              +------------+-------------+
                           |
                    Candidate merge
                           |
                    Dedup by stable ID
                           |
                  Rank fusion (RRF / score)
                           |
                     Optional reranker
                           |
                      Final top-k
                           |
                      RAG context
~~~

Each branch can execute independently, or the backend can execute both in a single request. Either way, keep the following consistent:

- Same tenant scope and access permissions.
- Same document status and version rules.
- Stable IDs to identify the same chunk across both branches.
- Sufficiently wide candidate depth before fusion.
- A clear, benchmarkable ranking rule.

If filters are only applied after merging, candidates from one branch may include out-of-scope documents. For access-controlled data, each branch must apply server-side filters before results enter fusion.

## 4. Two implementation approaches: native hybrid vs. application-level fusion

### 4.1. Backend native hybrid search

Some search engines support lexical and vector queries within a single request. The backend is responsible for:

1. Running the lexical query.
2. Running the vector query.
3. Applying shared filters or per-branch filters depending on API capabilities.
4. Merging candidates and ranking them.
5. Returning a single ranked list.

Advantages:

- Fewer round-trips from the application to the search backend.
- The backend can optimize candidate generation and fusion.
- Filters, shards, and index context can stay within a single request.
- May provide explain/profile output for each branch.
- May support pagination and score fusion according to backend-specific semantics.

Verify whether native hybrid supports the features your application needs: ACL filters, weighting, RRF, score normalization, candidate windows, pagination, reranking, and ranking explanations.

Illustrative search-engine hybrid query example:

~~~json
{
  "size": 10,
  "query": {
    "hybrid": {
      "queries": [
        {
          "multi_match": {
            "query": "PGvector batch size",
            "fields": ["title^2", "content"]
          }
        },
        {
          "knn": {
            "content_vector": {
              "vector": [0.12, 0.08, 0.31],
              "k": 100
            }
          }
        }
      ]
    }
  }
}
~~~

This is an illustrative structure; field names, vectors, and fusion configuration must follow your specific backend. For example, OpenSearch uses a `hybrid` query combining query clauses with a search pipeline or fusion mode. Elasticsearch has corresponding retrievers and RRF mechanisms. Do not copy this exact request verbatim across all products.

### 4.2. Merging two branches at the application layer

If the backend lacks native hybrid search or the Spring AI integration does not expose that capability through the common abstraction, the application can:

1. Call lexical search via `KeywordSearchPort`.
2. Call `VectorStore.similaritySearch()` for dense retrieval.
3. Normalize IDs and metadata.
4. Merge lists via RRF or score fusion.
5. Rerank candidates if needed.

Advantages:

- Can combine multiple backends or data sources.
- Not tied to a specific native hybrid API.
- Easy control over fallback logic and feature flags.
- Lexical engine and `VectorStore` can be swapped independently.

Limitations:

- Usually requires two requests, which can increase latency.
- The application must manage timeouts, per-branch errors, and concurrency.
- Filters, pagination, and candidate windows must stay synchronized.
- Ranking fusion and deduplication must be implemented yourself.
- Cannot leverage certain backend native optimizations.

### 4.3. Which approach to choose?

| Condition | Implementation approach to evaluate |
|---|---|
| Backend has full native hybrid and suitable filtering | Prefer native hybrid |
| Backend only exposes vector similarity via Spring AI | Use lexical adapter + VectorStore, then fuse |
| Lexical and vector reside in two separate systems | Fuse in application or retrieval gateway |
| Need to combine multiple candidate sources | Fuse in application |
| Need search engine's native ranking, explain, and pagination | Use native API via adapter |
| Need portability across multiple VectorStores | Keep orchestration in application layer, isolate capability-specific code |

There is no mandatory rule that native is always better. Compare latency, relevance, filter correctness, operations, and observability on real data.

## 5. What does Spring AI provide for each branch?

Spring AI provides the `VectorStore` abstraction and `SearchRequest` for dense similarity search. A request can specify query, `topK`, similarity threshold, and metadata filter.

Example:

~~~java
SearchRequest request = SearchRequest.builder()
    .query(query)
    .topK(50)
    .similarityThreshold(0.0)
    .filterExpression("tenantId == 'tenant-01' && status == 'active'")
    .build();

List<Document> vectorCandidates =
    vectorStore.similaritySearch(request);
~~~

The snippet above executes vector search. `VectorStore` does not define a unified lexical search contract or hybrid fusion API across all backends. Lexical search must be executed through a search engine API, repository, or application adapter.

Some Spring AI providers may expose a native client to access backend-specific features. If a hybrid query is needed, the application can build an adapter around that native client. For example, Spring AI documentation for Elasticsearch and OpenSearch describes how to access the native client; verify exact features against your provider version.

One way to separate interfaces at the application layer:

~~~java
public interface KeywordSearchPort {
    List<Document> search(
        String query,
        int limit,
        SearchScope scope
    );
}

public interface HybridSearchPort {
    List<HybridHit> search(
        String query,
        SearchScope scope,
        int finalTopK
    );
}
~~~

`KeywordSearchPort` hides the search engine's query syntax. `HybridSearchPort` orchestrates both branches and fusion. Business logic does not need to depend directly on the proprietary DSL of Elasticsearch, OpenSearch, or another vendor.

## 6. Normalizing the query before running both branches

Both branches must receive a consistent query, though they may require different preparation.

### 6.1. Preserve identifier strings

Do not strip or alter critical tokens:

- Class, method, and package names.
- Error codes and product SKUs.
- Versions, dimensions, and numbers.
- Quoted strings or code literals.
- Property and configuration names.

The lexical branch needs these tokens intact for exact matching. The dense branch can use the full query, or a light query rewrite if evaluation proves a benefit.

### 6.2. Separate filters from query text

Conditions such as tenant, language, version, and status should be passed as filters rather than merely appended to prose text in hopes that embeddings will interpret them correctly.

Example:

~~~java
public record SearchScope(
    String tenantId,
    String language,
    String documentStatus
) {}
~~~

From `SearchScope`, the application constructs the filter expression or filter object appropriate for each backend. Never accept a raw filter expression from a client without validation.

### 6.3. Query expansion and synonyms

Lexical search can use synonyms, stemming, or analyzers to expand terms. Dense search can understand paraphrases without manual expansion.

If you perform query expansion:

- Keep the original query for exact matching.
- Cap the number of variants.
- Never replace identifiers with synonyms.
- Evaluate whether expansion introduces false positives.
- Log which variants contributed results.

Do not expand too many queries, which inflates candidate counts and latency without improving relevance.

## 7. Merging rankings with Reciprocal Rank Fusion

Lexical scores and vector similarity scores are usually on different scales. BM25 might return a score of 12.4, while cosine similarity sits around 0.8. Adding the two raw values directly lets one branch dominate purely due to larger numeric scale.

Reciprocal Rank Fusion (RRF) uses a document's rank position in each list rather than its raw score.

Formula:

\[
RRF(d) =
\sum_{r \in R}
\frac{1}{k + rank_r(d)}
\]

Where:

- `d` is a Document or chunk.
- `R` is the set of result lists, such as lexical and vector.
- `rank_r(d)` is the 1-based position of `d` in list `r`.
- `k` is the rank constant controlling how quickly contributions decay with rank.

If a document ranks high in both lists, it receives contributions from both branches. A document appearing in only one branch can still be retained.

### 7.1. RRF calculation example

Suppose the two branches return:

| Document | Lexical rank | Vector rank |
|---|---:|---:|
| A | 1 | 4 |
| B | 2 | 1 |
| C | 3 | None |
| D | None | 2 |
| E | 5 | 3 |

With rank constant k=60, the RRF score of A is:

\[
RRF(A) = \frac{1}{60+1} + \frac{1}{60+4}
\]

The RRF score of B is:

\[
RRF(B) = \frac{1}{60+2} + \frac{1}{60+1}
\]

B gets a higher score because it ranks well in both branches. RRF scores are not relevance probabilities and should not be compared directly across different queries.

### 7.2. Weighted RRF

If lexical and vector branches carry different importance, weights can be applied:

\[
WRRF(d) =
w_l \frac{1}{k + rank_l(d)}
+
w_v \frac{1}{k + rank_v(d)}
\]

Where `w_l` and `w_v` are the lexical and vector weights; they can be normalized to sum to 1.

For example, queries with API names or error codes can increase the lexical weight. Natural-language questions with few identifiers can increase the vector weight. Weights must be calibrated using a query set with relevance labels.

### 7.3. RRF does not preserve score margins

RRF uses only rank. It does not distinguish whether the first-ranked document beats the second by a wide margin or barely edges it out in score.

The advantage is not needing to normalize BM25 scores against cosine similarity. The drawback is discarding information about gaps between scores. If score margins are meaningful and the backend provides stable normalization, score-based fusion can be tested.

## 8. Score-based fusion and normalization

Another approach is to normalize each branch's scores onto a common range and combine them.

Example min-max normalization:

\[
s' = \frac{s - s_{\min}}{s_{\max} - s_{\min}}
\]

Then combine:

\[
S(d) = \alpha \cdot s'_{\text{lexical}}(d)
+ (1-\alpha) \cdot s'_{\text{vector}}(d)
\]

You must handle edge cases where `s_max` equals `s_min`, documents missing from one branch, and whether higher or lower scores mean better matches.

Other normalization techniques include L2 or z-score. Each technique carries its own assumptions and can be sensitive to the current candidate distribution.

Risks of score-based fusion:

- BM25 scores vary across corpora, analyzers, and queries.
- Vector scores depend on the model, metric, and backend.
- Min-max depends on the candidates in the current window.
- Different queries have different score distributions.
- A single outlier can compress the score range of the remaining candidates.

Therefore, RRF is usually a safer, easier-to-control starting point when calibration data is not yet available. Score-based fusion is worth trying when you have solid relevance judgments and want to preserve score margin information.

## 9. Example: merging two lists with RRF in Java

The following example illustrates fusion at the application layer. `KeywordSearchPort` is an application-implemented adapter; `VectorStore` is the Spring AI abstraction. Both branches must return the same stable chunk identifier.

~~~java
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class HybridRetrievalService {

    private static final int CANDIDATE_K = 50;
    private static final int RRF_K = 60;

    private final VectorStore vectorStore;
    private final KeywordSearchPort keywordSearchPort;

    public HybridRetrievalService(
            VectorStore vectorStore,
            KeywordSearchPort keywordSearchPort) {
        this.vectorStore = vectorStore;
        this.keywordSearchPort = keywordSearchPort;
    }

    public List<HybridHit> search(
            String query,
            SearchScope scope,
            int finalTopK) {

        List<Document> lexical = keywordSearchPort.search(
            query, CANDIDATE_K, scope
        );

        SearchRequest vectorRequest = SearchRequest.builder()
            .query(query)
            .topK(CANDIDATE_K)
            .similarityThreshold(0.0)
            .filterExpression(scope.toVectorFilter())
            .build();

        List<Document> semantic =
            vectorStore.similaritySearch(vectorRequest);

        Map<String, FusionEntry> fused = new HashMap<>();

        addRanks(fused, lexical, "lexical", 1.0);
        addRanks(fused, semantic, "vector", 1.0);

        return fused.values().stream()
            .sorted(Comparator.comparingDouble(
                FusionEntry::score
            ).reversed())
            .limit(finalTopK)
            .map(FusionEntry::toHit)
            .toList();
    }

    private static void addRanks(
            Map<String, FusionEntry> fused,
            List<Document> documents,
            String channel,
            double weight) {

        for (int i = 0; i < documents.size(); i++) {
            Document document = documents.get(i);
            String key = stableChunkId(document);

            FusionEntry entry = fused.computeIfAbsent(
                key, ignored -> new FusionEntry(document)
            );

            entry.add(
                channel,
                weight / (RRF_K + i + 1)
            );
        }
    }

    private static String stableChunkId(Document document) {
        Object canonicalId =
            document.getMetadata().get("canonicalChunkId");

        if (canonicalId != null) {
            return canonicalId.toString();
        }

        if (document.getId() == null || document.getId().isBlank()) {
            throw new IllegalArgumentException(
                "Search result must have a stable chunk ID"
            );
        }

        return document.getId();
    }

    private static final class FusionEntry {
        private final Document document;
        private double score;
        private final Set<String> matchedBy = new HashSet<>();

        private FusionEntry(Document document) {
            this.document = document;
        }

        private void add(
                String channel,
                double contribution) {
            this.score += contribution;
            this.matchedBy.add(channel);
        }

        private double score() {
            return score;
        }

        private HybridHit toHit() {
            return new HybridHit(
                document, score, Set.copyOf(matchedBy)
            );
        }
    }

    public record HybridHit(
        Document document,
        double score,
        Set<String> matchedBy
    ) {}
}
~~~

`KeywordSearchPort`, `SearchScope`, and the filter builder belong to the application. This snippet demonstrates the principle; when implementing, adapt APIs to your Spring AI version and backend.

The example calls the two branches sequentially for readability. In production, you can run lexical and vector search in parallel using a bounded executor, set individual timeouts per branch, and wait within a shared deadline. Avoid using the common pool or unbounded queues for large workloads.

Important notes:

- `canonicalChunkId` must identify the exact same chunk across both indexes.
- Do not use parent document ID as the fusion key if different chunks of the same document represent separate evidence.
- If lexical and vector IDs differ, map both to a canonical ID.
- Both adapters must apply the same tenant, ACL, version, and status filters.
- Candidate limit 50 and rank constant 60 are illustrative values only.
- If one branch fails, define a clear fallback policy; never silently treat a backend error as an empty list.

## 10. Using native hybrid APIs via a Spring AI adapter

If the backend supports native hybrid search, you can build an adapter around the backend's dedicated client and return `HybridHit` or an application DTO.

~~~java
public interface NativeHybridSearchAdapter {

    List<HybridResult> search(
        String query,
        SearchScope scope,
        int candidateWindow,
        int finalTopK
    );
}
~~~

The adapter is responsible for:

1. Converting the query into a lexical clause.
2. Generating the query embedding or requesting backend inference if configured.
3. Setting server-side filters for both branches.
4. Configuring the candidate window.
5. Selecting RRF or score normalization.
6. Returning results along with IDs, metadata, ranks/scores, and contributing sources.

A native hybrid configuration typically consists of:

~~~text
hybrid request
  ├── keyword clause
  │     └── BM25 / match / multi_match
  ├── vector clause
  │     └── kNN / neural query
  ├── shared filter
  └── fusion
        ├── RRF
        └── or normalized score combination
~~~

Do not scatter direct native client calls across controllers and business services. Isolating backend-specific code in an adapter makes it easier to benchmark, swap backends, and manage API versions.

## 11. Candidate depth and fusion windows

If you only fetch the top 5 from each branch before fusion, a document ranked 6th in lexical search and 1st in vector search will not be visible from the lexical branch. Too shallow a candidate depth can drop strong results before fusion.

Distinguish between:

- `finalTopK`: number of results returned to the user or RAG.
- `candidateK`: number of results fetched from each branch before fusion.
- `windowSize`: number of candidates the backend uses during native fusion.
- `rerankK`: number of results passed to the reranker.

Example:

~~~text
Lexical top-50 --------+
                       |
                       +--> RRF --> Top-20 --> Reranker --> Final top-8
                       |
Vector top-50 --------+
~~~

A `candidateK` larger than `finalTopK` increases the chance of surfacing strong results. However, too large a candidate set increases latency, memory usage, and reranking cost.

For native hybrid search, read the backend's candidate window semantics carefully. Some systems limit candidates per shard or segment; actual candidate counts may scale with shard count. Do not assume `size`, `k`, and fusion window are the same parameter.

## 12. Filters and authorization must match across both branches

This is critical in multi-tenant systems or applications with classified data.

Suppose a user belongs to tenant A. If the vector branch filters `tenantId=A` but the lexical branch omits the filter, tenant B's results can enter the candidate list and subsequently be fused or sent to the reranker.

Enforce the exact same scope on both branches:

~~~text
Authenticated identity
        |
        v
Server-side authorization
        |
        v
Build SearchScope
   |                 |
   v                 v
Lexical filter   Vector metadata filter
   |                 |
   +--------+--------+
            |
        Candidate merge
            |
        Final results
~~~

Principles:

- Derive tenant and ACLs from the security context or policy engine.
- Never trust tenant IDs or raw filters sent by the client.
- Every retrieval branch must enforce identical access permissions.
- Citation lookups and post-retrieval document fetches must also check permissions.
- Cache keys must include the appropriate tenant, user scope, or policy version.
- When fusing multiple sources, strip out-of-scope results before logging or displaying them.

Never rely on post-filtering at the end as your sole safeguard if sensitive data has already been returned from the backend or sent to another service.

## 13. Deduplication and handling multiple chunks from the same document

A document may appear in both the lexical and vector branches. In this case, merge the same chunk to accumulate rank contributions rather than returning two duplicates.

Use:

- `canonicalChunkId` to identify the same chunk.
- `parentDocumentId` to group chunks belonging to the same document.
- `sourceId` and `sourceVersion` for source traceability.
- `chunkIndex` or offset to track position within the document.

Do not collapse all chunks sharing a parent document into a single result. A question may need two distinct passages from the same document. You can cap chunks per parent when selecting `finalTopK`, but benchmark carefully to avoid losing complementary evidence.

If the lexical and vector indexes store separate copies of the same content, use a canonical ID mapping so fusion recognizes them as identical. Otherwise, RRF treats them as two different documents and duplicates can appear.

## 14. Reranking after fusion

Hybrid fusion builds a stronger candidate list from multiple signals. For high-stakes queries, you can pass the fused top-N through a reranker to re-score deeper relevance.

~~~text
Lexical candidates
        |
Vector candidates
        |
      Fusion
        |
    Deduplication
        |
   Rerank top-N
        |
   Final top-k
~~~

A reranker typically takes the query and each candidate text, scoring each query-document pair. It can improve ranking, at the cost of higher compute and latency than initial retrieval.

Choose an appropriately sized `rerankK`. Reranking 20–100 candidates may be reasonable in some workloads; reranking thousands can be expensive. All values must be benchmarked.

A reranker does not replace filtering and authorization. Only pass candidates that have already cleared access-scope checks to the reranker.

## 15. Query routing: not every query needs both branches

You can select branches based on query type:

| Query type | Strategy to try |
|---|---|
| Error code, UUID, exact property name | Lexical-first or lexical-only |
| Natural-language question | Vector-first |
| Question with both API names and descriptive intent | Hybrid |
| Query with an exact quoted phrase | Exact/phrase lexical plus vector |
| Overly short or ambiguous query | Ask for clarification or use lexical suggestions |
| Query requiring strict filtering | Choose backend guaranteeing server-side filtering |

A query classifier can start with simple rules, such as detecting error-code, package, version, or ID patterns. Do not build a complex routing model until data proves it is necessary.

A practical approach is to run hybrid by default for query groups proven to benefit, then optimize with routing for edge cases.

## 16. Error handling and fallbacks

Because hybrid search has two branches, it needs an explicit failure policy.

| Scenario | Handling |
|---|---|
| Lexical branch times out, vector branch succeeds | May return vector-only if policy permits |
| Vector branch times out, lexical branch succeeds | May return lexical-only |
| Both fail | Return a retryable retrieval error or report search unavailable |
| One branch legitimately returns empty | Fusion uses the remaining branch's results |
| One branch returns out-of-filter data | Discard and log a configuration/security error |
| Embedding provider rate limit | Bounded retry or evaluated fallback |

Distinguish errors from empty results. If the lexical adapter fails and code swallows the exception into `List.of()`, metrics may record a normal query and mask the outage.

Log structured telemetry:

- `queryId`.
- Properly masked or hashed `tenantScope`.
- `lexicalLatencyMs`.
- `vectorLatencyMs`.
- `lexicalCandidateCount`.
- `vectorCandidateCount`.
- `fusionMethod`.
- `rerankLatencyMs`.
- `fallbackReason`.
- `finalResultCount`.

Do not log sensitive query or document contents unless explicitly permitted by policy.

## 17. Evaluating hybrid retrieval quality

You cannot conclude hybrid is better simply because it returns more results. Evaluate using a query set and relevance labels.

### 17.1. Core metrics

| Metric | Purpose |
|---|---|
| Recall@k | Measures share of relevant documents found |
| Precision@k | Measures share of top-k results that are truly relevant |
| MRR | Evaluates position of the first relevant result |
| nDCG@k | Evaluates ranking considering graded relevance |
| Hit Rate@k | Whether the query has at least one correct result in top-k |
| Duplicate rate | Share of results duplicating content or the same chunk |
| Filter violation rate | Share of results violating filter/ACL scope |
| p95/p99 latency | Latency at the slow-request tail |
| Cost per query | Average cost of one retrieval operation |

### 17.2. Comparing configurations

Run the same query set across:

1. Lexical-only.
2. Vector-only.
3. Hybrid RRF with equal weights.
4. Weighted RRF.
5. Score-based fusion.
6. Hybrid plus reranker.

Hold the corpus, chunking, embedding model, and filter policy constant when comparing. Changing multiple variables at once makes it hard to isolate what caused an improvement.

### 17.3. Segmenting queries by category

The evaluation set should include:

- Queries containing error codes, IDs, and API names.
- Queries paraphrased with synonyms.
- Long queries with multiple conditions.
- Vietnamese and English queries.
- Queries with metadata filters.
- Queries requiring multiple evidence passages.
- Queries with no matching documents.
- Queries with exact phrases or critical numbers.

Analyze metrics per category rather than looking only at averages. Hybrid search might improve exact identifiers while degrading another query group if weights are poorly tuned.

## 18. Tuning weights and rank constants

### 18.1. Rank constant

In RRF, the rank constant controls how quickly contributions decrease for lower ranks.

- Smaller values give top positions greater influence.
- Larger values bring deeper positions closer in weight to the top ranks.

There is no universal optimal value. Test several values on your evaluation set and observe nDCG@k, MRR, and latency.

### 18.2. Lexical and vector weights

Starting with equal weights is an understandable baseline. Then try:

- Higher lexical weight for queries with IDs, error codes, or API names.
- Higher vector weight for naturally phrased questions.
- Per-query-type weights if routing accuracy is high enough.

Do not set weights by intuition and treat them as final. Record experiment results and select based on retrieval targets.

### 18.3. Candidate window

If the candidate window is too small, RRF cannot reward a document that ranks strongly in the other branch because it never made the cut. If it is too large, search and fusion costs rise.

Test multiple `candidateK` values under the same load conditions, measuring both quality and latency.

## 19. Common mistakes

### 19.1. Directly adding BM25 scores and cosine similarity

The two scores sit on different scales. Use RRF or benchmarked normalization instead of raw addition.

### 19.2. Assuming Spring AI VectorStore always supports native hybrid

`VectorStore` provides an abstraction for dense similarity search and metadata filters. Lexical+dense hybrid requires a dedicated native API or application orchestration.

### 19.3. Running only vector search and calling it hybrid

True hybrid search requires a real lexical signal—such as BM25, exact terms, or sparse retrieval—and a rank-merging step.

### 19.4. Fetching too few candidates

If each branch returns only `finalTopK`, strong documents from the other branch may never reach the final list. Over-fetch with a bounded cap before fusion.

### 19.5. Using different IDs across the two indexes

The same chunk may be treated as two separate results. Use a `canonicalChunkId` or stable ID mapping.

### 19.6. Applying inconsistent filters

One branch omitting a tenant/ACL filter can leak unauthorized data into results. Every branch must enforce access controls before fusion.

### 19.7. Failing to measure total query latency

Two parallel requests can still raise overall latency if one branch is slow. Measure both individual branch timings and total pipeline latency.

### 19.8. Ignoring partial failures

A branch timeout is not the same as an empty result. Record fallbacks to monitor quality and stability.

### 19.9. Reranking too many candidates

A reranker consumes more resources than initial retrieval. Only forward a bounded window of candidates that have already been fused and access-filtered.

## 20. Hybrid retrieval rollout workflow

1. **Analyze queries:** identify query groups needing exact terms and groups needing semantic recall.
2. **Assess backend capabilities:** native hybrid, lexical API, vector API, filters, and RRF/score fusion.
3. **Standardize identifiers:** ensure lexical and vector indexes share a `canonicalChunkId`.
4. **Standardize filters:** build `SearchScope` from the security context and apply it to both branches.
5. **Establish baselines:** measure lexical-only and vector-only on the same query set.
6. **Implement fusion:** prefer native hybrid if it meets requirements; otherwise, apply RRF in the application layer.
7. **Choose candidate depth:** over-fetch enough to avoid losing relevant results.
8. **Add a reranker if needed:** benchmark relevance gains against latency and cost.
9. **Design fallbacks:** handle partial failures, timeouts, and rate limits.
10. **Benchmark:** compare Recall@k, Precision@k, MRR, nDCG, p95/p99, and cost.
11. **Monitor production:** log per-branch contributions, fallbacks, filters, and candidate counts.
12. **Recalibrate periodically:** update weights when the corpus, embedding model, or query distribution changes.

## 21. Implementation checklist

- [ ] Identified which queries need lexical, vector, or hybrid search.
- [ ] Lexical branch uses appropriate analyzers, synonyms, and exact matching.
- [ ] Vector branch uses an `EmbeddingModel` compatible with the index.
- [ ] Verified whether the backend has a native hybrid API or only a dense `VectorStore` API.
- [ ] If using a native API, verified filters, candidate window, fusion, and pagination.
- [ ] If fusing in the application, implemented a lexical adapter and `VectorStore` retrieval.
- [ ] Both branches use a stable `canonicalChunkId`.
- [ ] Distinguished chunk IDs from parent document IDs.
- [ ] Tenant, ACL, version, and status filters are applied to both branches.
- [ ] Untrusted raw filters or tenant IDs from clients are rejected.
- [ ] Chose RRF or score fusion based on benchmarks.
- [ ] Tuned `candidateK` and rank constant using relevance labels.
- [ ] Handled duplicates across both lists.
- [ ] Decided whether a reranker is needed.
- [ ] Defined clear fallbacks when one branch times out or fails.
- [ ] Distinguished backend errors from valid empty results.
- [ ] Measured Recall@k, Precision@k, MRR, nDCG, and duplicate rate.
- [ ] Measured p95/p99 latency and cost per query.
- [ ] Ran benchmarks with Vietnamese, English, error-code, and exact-phrase queries.
- [ ] Added logging showing whether each result came from lexical, vector, or both.

## 22. Takeaways

- Lexical search excels at exact terms, error codes, API names, and identifiers; dense vector search excels at semantics and varied phrasing.
- Hybrid search combines both signals to improve accuracy on queries requiring both exact keywords and general meaning.
- Spring AI `VectorStore` and `SearchRequest` provide dense similarity search, top-k, thresholds, and metadata filters; there is no universal lexical+dense hybrid API across all providers.
- Use native hybrid APIs when the backend fully supports them; otherwise, call a lexical adapter and `VectorStore`, then fuse in the application layer.
- RRF combines ranks, so BM25 scores and vector similarities do not need to be on the same scale.
- Score-based fusion requires normalization and benchmarking because score distributions vary across queries and backends.
- Candidate depth must be reasonably larger than final top-k so fusion has enough documents to work with.
- Both branches require consistent `canonicalChunkId` values and consistent filters/ACLs.
- A reranker can improve post-fusion ranking, at the expense of added latency and cost.
- Evaluate hybrid retrieval using relevance labels, Recall@k, Precision@k, MRR, nDCG, p95/p99, and cost per query.

## References

- [Spring AI Reference – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI – Elasticsearch Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/elasticsearch.html)
- [Spring AI – OpenSearch Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/opensearch.html)
- [OpenSearch – Hybrid Search](https://docs.opensearch.org/latest/vector-search/ai-search/hybrid-search/)
- [OpenSearch – Reciprocal Rank Fusion](https://docs.opensearch.org/latest/vector-search/ai-search/hybrid-search/rrf/)
- [Elasticsearch – Hybrid Search](https://www.elastic.co/docs/solutions/search/hybrid-search)
- [Elasticsearch – Reciprocal Rank Fusion](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reciprocal-rank-fusion)

Native hybrid features, fusion APIs, and filter behavior vary by backend and version. Check the documentation for your exact release before implementing.
