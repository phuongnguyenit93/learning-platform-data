# The Role of DocumentJoiner After Multiple Queries or Multiple Sources

In a **SPRING_AI_RAG** application, a single question can generate multiple expanded queries, or the system can search simultaneously across multiple data sources such as vector stores, search engines, and business catalogs. Each retrieval branch returns an ordered list of `Document` objects. Before placing evidence into the model's context, the application needs to merge these lists, handle duplicate documents, and produce a unified result set.

Spring AI provides the `DocumentJoiner` interface for that step. It receives results per query and per source, then returns a single list of `Document` objects. `ConcatenationDocumentJoiner` is the built-in implementation, which concatenates lists, deduplicates by ID, and sorts by score. When rankings from multiple lists need to be merged using Reciprocal Rank Fusion (RRF), the application can implement a custom `DocumentJoiner`.

## 1. Why Is Retrieval Result Merging Needed?

A vector search typically starts from a single query and a single data source. However, a production RAG pipeline can expand a question into multiple queries or retrieve evidence from multiple systems:

- `MultiQueryExpander` generates multiple phrasings to increase the likelihood of finding relevant documents.
- A single question can be queried across multiple vector stores or multiple collections.
- The system can combine vector search with full-text search, SQL, a knowledge graph, or a business API.
- One source may contain policy documents, while another contains runbooks, FAQs, or product records.

For example, suppose a user asks "How do I handle HTTP 429 errors when generating embeddings?". The pipeline might run three branches:

1. Vector search with the original question finds retry guidelines.
2. Vector search with the expanded query "embedding API rate limit and backoff" finds the throttling runbook.
3. Full-text search finds a page containing the error name `Too Many Requests` and request-limit configurations.

Each branch has its own ordering and score. If all three lists are sent as-is into the prompt, a passage may appear multiple times, documents with identical content may consume the entire context, or the result order may depend on the order in which sources were called. `DocumentJoiner` consolidates the lists into a single set so subsequent steps can filter, rerank, limit tokens, and generate an answer.

```mermaid
flowchart TD
    Q[User question] --> E[Query expansion]
    E --> Q1[Original query]
    E --> Q2[Variant query 1]
    E --> Q3[Variant query 2]
    Q1 --> R1[Vector store]
    Q2 --> R2[Vector store]
    Q3 --> R3[Full-text search]
    R1 --> L1[Document list 1]
    R2 --> L2[Document list 2]
    R3 --> L3[Document list 3]
    L1 --> J[DocumentJoiner]
    L2 --> J
    L3 --> J
    J --> P[Post-processing / rerank]
    P --> C[Context selection]
    C --> G[Chat model]
```

## 2. Where Does DocumentJoiner Fit in the RAG Pipeline?

`DocumentJoiner` belongs to the Retrieval stage of Modular RAG. It runs after the `DocumentRetriever` instances return their results and before the `DocumentPostProcessor` instances process the merged document set.

| Stage | Component | Responsibility |
| --- | --- | --- |
| Pre-retrieval | `QueryTransformer`, `QueryExpander` | Normalize or generate multiple queries |
| Retrieval | `DocumentRetriever` | Query a source and return a list of Documents |
| Retrieval | `DocumentJoiner` | Merge lists per query/source, handle duplicates, and rank merged results |
| Post-retrieval | `DocumentPostProcessor` | Rerank, filter, remove redundant content, or compress documents |
| Generation | `QueryAugmenter` | Append selected Documents to the query sent to the chat model |

In `RetrievalAugmentationAdvisor`, when a `QueryExpander` is configured, the advisor runs retrieval for the queries on a `TaskExecutor`, then passes the results to the joiner. If there is no query expander, the advisor executes only a single query. The default joiner is `ConcatenationDocumentJoiner`. You can replace the implementation using `.documentJoiner(...)` on the builder. [Spring AI Reference — Retrieval Augmentation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)

The joiner neither replaces the retriever nor generates embeddings. It takes the retrieved Documents and normalizes them into a single list for the pipeline to continue processing. "Concatenation" here means concatenating result lists; the joiner does not merge the text of multiple Documents into a single new passage.

## 3. DocumentJoiner Contract and Input Data Structure

The Spring AI `DocumentJoiner` interface has the following general form:

```java
import java.util.List;
import java.util.Map;
import java.util.function.Function;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;

public interface DocumentJoiner
        extends Function<Map<Query, List<List<Document>>>, List<Document>> {

    List<Document> join(Map<Query, List<List<Document>>> documentsForQuery);

    @Override
    default List<Document> apply(Map<Query, List<List<Document>>> documentsForQuery) {
        return join(documentsForQuery);
    }
}
```

The `apply(...)` method is provided via `Function` and delegates to `join(...)`. The `Map<Query, List<List<Document>>>` structure represents:

- **Key `Query`**: the query used for a retrieval branch.
- **Inner `List`**: the result lists corresponding to the sources/retrievers invoked for that query.
- **Document in each list**: a document returned by retrieval, typically already carrying an ID, metadata, and possibly a relevance score.
- **Return value**: a single merged list of Documents.

Example illustrating the input data:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.retrieval.join.ConcatenationDocumentJoiner;
import org.springframework.ai.rag.retrieval.join.DocumentJoiner;

Query originalQuery = new Query("Handle HTTP 429 when calling embedding API");
Query expandedQuery = new Query("Embedding provider rate limit and retry backoff");

Map<Query, List<List<Document>>> results = Map.of(
        originalQuery, List.of(
                vectorStoreResultsForOriginal,
                fullTextResultsForOriginal
        ),
        expandedQuery, List.of(
                vectorStoreResultsForExpanded,
                runbookResultsForExpanded
        )
);

DocumentJoiner joiner = new ConcatenationDocumentJoiner();
List<Document> merged = joiner.join(results);
```

In this example, each query has two result lists from two sources. In practice, `RetrievalAugmentationAdvisor` and the retrieval modules are responsible for constructing this input structure. When calling the joiner directly, the application must preserve the query–source relationship so results can be traced and each branch can be tested.

See the [DocumentJoiner API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/retrieval/join/DocumentJoiner.html) for exact signatures and package details.

## 4. How Does ConcatenationDocumentJoiner Work?

`ConcatenationDocumentJoiner` is Spring AI's built-in implementation. It concatenates Document lists into a single result set, deduplicates documents by `Document.id`, keeps the first occurrence, retains the score of that occurrence, and sorts unique Documents in descending order by score.

Key rules to remember:

1. **Deduplicate by ID**: two Documents with the same ID are treated as the same document.
2. **Keep the first occurrence**: when IDs collide, the first occurrence is retained.
3. **Preserve the original score**: the joiner does not sum or average the scores of occurrences.
4. **Sort descending**: unique results are sorted by score. `Document.getScore()` may return `null` if the source does not assign a score; normalize or handle this case according to your adapter and deployed version before relying on result ordering.

Example:

| Result Source | Rank | Document ID | Score |
| --- | ---: | --- | ---: |
| Original query / Vector | 1 | `policy-429` | 0.91 |
| Original query / Vector | 2 | `runbook-rate-limit` | 0.84 |
| Expanded query / Vector | 1 | `runbook-rate-limit` | 0.88 |
| Expanded query / Vector | 2 | `faq-embedding` | 0.81 |
| Original query / Full-text | 1 | `faq-embedding` | No score |

After merging, `policy-429` keeps score `0.91`; `runbook-rate-limit` keeps its first occurrence with score `0.84`; `faq-embedding` keeps its first occurrence with score `0.81`. The remaining occurrences are discarded. The joiner does not replace score `0.84` with `0.88` even though the later occurrence has a higher score.

This matters when multiple retrievers return scores on different scales. `ConcatenationDocumentJoiner` neither normalizes scores nor computes a composite score. "First occurrence" depends on the iteration order over the input lists; if the application requires reproducible results, provide an input structure with deterministic ordering and do not rely on the arbitrary iteration order of an unordered `Map`. This behavior is documented in the [ConcatenationDocumentJoiner API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/retrieval/join/ConcatenationDocumentJoiner.html).

## 5. Deduplicating by Document ID: Prerequisites for Correct Merging

Because the joiner identifies duplicates using `Document.id`, the ID must stably represent the same unit of content across all retrieval branches. If the same chunk is found in both a vector store and full-text search, but the two adapters generate different IDs, the joiner will treat them as two separate documents even though their content is identical.

Conversely, if two independent documents happen to share the same ID, the joiner may mistakenly drop one of them. This easily happens when multiple sources auto-generate IDs like `1`, `doc-001`, or use local keys that are only unique within a single collection.

You should define IDs namespaced by source or canonical IDs in your catalog:

```text
tenant_id : source_system : source_document_id : document_version : chunk_id
```

If the same chunk is synced to multiple sources and needs to be deduplicated, those sources must map to the same canonical ID. If two records share identical text but have different source semantics, keep separate IDs and use metadata to indicate their similarity relationship.

You should not deduplicate solely by plain-text comparison. Two passages with identical content can differ in version, tenant, access permissions, or source location. Before merging, verify identity and provenance attributes. For versioned documents, include `document_version` or revision in the ID so an older version is not accidentally merged with a newer one.

## 6. Joining Multiple Queries and Joining Multiple Sources

These two scenarios can occur separately or simultaneously:

### Multiple Queries, Single Source

`MultiQueryExpander` generates variants of the question. Each query is sent to the same vector store. A chunk may appear in multiple lists because different queries retrieve it. The joiner needs to remove duplicate occurrences so they do not occupy the context multiple times.

### Single Query, Multiple Sources

A single query is sent to a vector store, full-text search, and a catalog. Each source has its own ranking method. The joiner consolidates the results so the next stage can evaluate them over a single document set.

### Multiple Queries, Multiple Sources

Each query can be sent to multiple retrievers. This is the general structure represented by `Map<Query, List<List<Document>>>`. The number of input lists can grow by the number of queries multiplied by the number of sources; monitor load and cap candidate counts before constructing the context.

```mermaid
flowchart TD
    Q[Input query] --> E[QueryExpander]
    E --> Q1[Query A]
    E --> Q2[Query B]
    Q1 --> V1[Vector Store]
    Q1 --> F1[Full-text Search]
    Q2 --> V2[Vector Store]
    Q2 --> F2[Full-text Search]
    V1 --> J[DocumentJoiner]
    F1 --> J
    V2 --> J
    F2 --> J
    J --> D[Unique Document list]
```

## 7. Example: Configuring a Joiner in RetrievalAugmentationAdvisor

In Spring AI, you can explicitly configure `ConcatenationDocumentJoiner` in `RetrievalAugmentationAdvisor`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.preretrieval.query.expansion.MultiQueryExpander;
import org.springframework.ai.rag.retrieval.join.ConcatenationDocumentJoiner;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RagJoinConfiguration {

    @Bean
    RetrievalAugmentationAdvisor retrievalAugmentationAdvisor(
            ChatModel queryExpansionChatModel,
            VectorStore vectorStore) {

        var queryExpander = MultiQueryExpander.builder()
                .chatClientBuilder(ChatClient.builder(queryExpansionChatModel))
                .numberOfQueries(2)
                .includeOriginal(true)
                .build();

        var retriever = VectorStoreDocumentRetriever.builder()
                .vectorStore(vectorStore)
                .topK(5)
                .similarityThreshold(0.60)
                .build();

        return RetrievalAugmentationAdvisor.builder()
                .queryExpander(queryExpander)
                .documentRetriever(retriever)
                .documentJoiner(new ConcatenationDocumentJoiner())
                .build();
    }

    @Bean
    ChatClient ragChatClient(
            ChatClient.Builder chatClientBuilder,
            RetrievalAugmentationAdvisor retrievalAugmentationAdvisor) {
        return chatClientBuilder
                .defaultAdvisors(retrievalAugmentationAdvisor)
                .build();
    }
}
```

With `numberOfQueries(2)` and `includeOriginal(true)`, the expander generates two variants and keeps the original query, resulting in three retrieval branches. `topK(5)` limits each branch to at most five Documents. Before joining, there can be up to 15 occurrences; after joining, the number of unique Documents is usually lower because multiple queries retrieve the same chunks.

In this configuration, if no joiner is specified, `RetrievalAugmentationAdvisor` defaults to `ConcatenationDocumentJoiner`. Declaring it explicitly makes the merge point clear to readers and makes it easy to swap in another strategy when needed. [Spring AI Reference — RetrievalAugmentationAdvisor](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)

## 8. When Is ConcatenationDocumentJoiner Enough?

Concatenation is usually sufficient when:

- The lists come from the same vector store and use the same similarity score calculation.
- The sources share the same score scale and have comparable semantics.
- The main goal is to merge results, deduplicate IDs, and preserve existing scores.
- A subsequent reranking or post-processing step after joining determines the final ordering.

For example, multiple expanded queries are all searched against the same embedding model, the same vector store, and the same metric. Scores across branches are relatively homogeneous, so keeping the first score can satisfy straightforward requirements.

However, when lists come from different engines, scores may not be directly comparable. A vector store might produce cosine scores where values close to 1 are best, whereas a search engine has an unbounded `_score` outside that range. Simply sorting those scores numerically allows the source with the larger scale to dominate the top of the list even if its actual relevance is no higher.

In such cases, use rank fusion, per-source score normalization, or rerank the merged set using a shared model. Never sum raw scores directly across backends without proving they share the same meaning.

## 9. Reciprocal Rank Fusion When Scores Across Sources Are Incompatible

Reciprocal Rank Fusion (RRF) combines rankings instead of adding raw scores. A document ranked highly across multiple lists receives a higher fused score. The standard formula is:

\[
RRF(d) = \sum_{r \in R} \frac{1}{k + rank_r(d)}
\]

Where:

- `d` is a Document.
- `R` is the set of result lists (each query or each source produces a ranking list).
- `rank_r(d)` is the 1-based rank of the Document in list `r`.
- `k` is a constant that dampens differences among top positions; a commonly used value in RRF is 60.
- If a Document does not appear in a list, that list contributes nothing to the Document's score.

Example with `k = 60`:

| Document | Rank in vector | Rank in full-text | Approximate RRF score |
| --- | ---: | ---: | ---: |
| `policy-429` | 1 | 4 | `1/61 + 1/64 = 0.0320` |
| `runbook-429` | 2 | 1 | `1/62 + 1/61 = 0.0325` |
| `faq-embedding` | 3 | Not present | `1/63 = 0.0159` |

`runbook-429` ranks second in vector search but first in full-text search, so its total RRF score edges out `policy-429`. This prioritizes documents that rank consistently well across multiple sources, even when the sources' raw scores are on incompatible scales.

In Spring AI 2.1.0, `DocumentJoiner` serves as the extension point for implementing merging and ranking strategies like RRF. The public API lists `ConcatenationDocumentJoiner` as the built-in implementation; do not assume a `ReciprocalRankFusionDocumentJoiner` exists in the standard dependency. If you need RRF, write your own implementation or use a library selected and verified by your project. [DocumentJoiner API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/retrieval/join/DocumentJoiner.html)

## 10. Example: Implementing RRF with a Custom DocumentJoiner

The example below illustrates a minimal implementation. It uses IDs to group duplicate Documents, sums rank-based contributions from each list, and assigns the RRF score to the first Document representing that ID.

```java
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.retrieval.join.DocumentJoiner;

public final class ReciprocalRankFusionDocumentJoiner implements DocumentJoiner {

    private final int rankConstant;

    public ReciprocalRankFusionDocumentJoiner(int rankConstant) {
        if (rankConstant <= 0) {
            throw new IllegalArgumentException("rankConstant must be positive");
        }
        this.rankConstant = rankConstant;
    }

    @Override
    public List<Document> join(Map<Query, List<List<Document>>> documentsForQuery) {
        Map<String, Candidate> candidates = new HashMap<>();

        for (List<List<Document>> sourceResults : documentsForQuery.values()) {
            for (List<Document> rankedDocuments : sourceResults) {
                Set<String> seenInThisList = new HashSet<>();

                for (int index = 0; index < rankedDocuments.size(); index++) {
                    Document document = rankedDocuments.get(index);

                    // An ID contributes only once within the same ranking list.
                    if (!seenInThisList.add(document.getId())) {
                        continue;
                    }

                    Candidate candidate = candidates.computeIfAbsent(
                            document.getId(),
                            ignored -> new Candidate(document));

                    int rank = index + 1; // RRF uses 1-based ranking.
                    candidate.addScore(1.0 / (this.rankConstant + rank));
                }
            }
        }

        return candidates.values().stream()
                .sorted(Comparator
                        .comparingDouble(Candidate::score)
                        .reversed()
                        .thenComparing(candidate -> candidate.document().getId()))
                .map(candidate -> candidate.document()
                        .mutate()
                        .score(candidate.score())
                        .build())
                .toList();
    }

    private static final class Candidate {
        private final Document document;
        private double score;

        private Candidate(Document document) {
            this.document = document;
        }

        private void addScore(double contribution) {
            this.score += contribution;
        }

        private Document document() {
            return this.document;
        }

        private double score() {
            return this.score;
        }
    }
}
```

You can attach the custom joiner to the advisor:

```java
return RetrievalAugmentationAdvisor.builder()
        .queryExpander(queryExpander)
        .documentRetriever(documentRetriever)
        .documentJoiner(new ReciprocalRankFusionDocumentJoiner(60))
        .build();
```

This is an illustrative example of implementing the contract and should be tested against your project's actual Spring AI version and Document types. `Document.score` after joining is the RRF score, no longer the raw similarity score from the vector store. If you need to keep the original score for analysis, store it separately in metadata or telemetry before fusion and clearly label the score type.

## 11. Deduplication, Metadata Merging, and Provenance Preservation

A joiner typically selects one Document to represent each ID. However, multiple sources may attach different metadata for the same content:

- A vector store provides `similarity` and `embedding_model`.
- Full-text search provides `highlight` or `matched_fields`.
- A catalog provides `canonical_url`, `document_version`, and `owner`.
- An authorization system provides classification labels or access groups.

`ConcatenationDocumentJoiner` keeps the first Document intact, so metadata from other occurrences is not automatically merged. If you need to aggregate metadata, implement a custom joiner or use an enrichment step after joining. Never overwrite trusted source metadata with unverified data from another retriever.

Metadata should be separated into categories:

| Metadata Group | Examples | Handling During Join |
| --- | --- | --- |
| Identity/provenance | `source_document_id`, `document_version`, `chunk_id`, `source_ref` | Must stay consistent with canonical ID; do not arbitrarily pick another source |
| Access control | `tenant_id`, `access_group`, `classification` | Keep the strictest constraints; verify before placing into context |
| Retrieval-source specific | `retrieval_source`, `matched_query`, `raw_score`, `rank` | Can store source/rank lists in a separate structure for analysis |
| Citation display | `title`, `page_number`, `section_path`, `url` | Merge according to catalog and verify access permissions when opening |

Metadata in a Spring AI `Document` is typically restricted to scalar types for vector database compatibility. If you need to record the list of sources that found a Document, store it in telemetry or a separate catalog rather than stuffing a complex object array into vector store metadata.

## 12. Scores Differ Across Sources

A common mistake is assuming every `Document.score` has the same meaning. In reality:

- A vector store may return similarity scores in the 0–1 range, depending on the distance metric and adapter.
- A search engine may return relevance scores that are not bounded within that range.
- A SQL retriever may have no score at all, or assign a score based on business rules.
- One source may return distance where smaller values are better, while another returns similarity where larger values are better.

`ConcatenationDocumentJoiner` sorts in descending order by score and keeps the first score. Therefore, before using it with multiple backends, determine:

1. Do scores share the same higher-is-better / lower-is-better direction?
2. Are scores on the same scale and computed using the same metric?
3. How are null scores handled?
4. Are input lists already sorted with the best results first?
5. Is normalization, rank fusion, or reranking by a shared model needed?

If you cannot prove that scores are compatible, use rank-based RRF or a shared reranker after joining. Never sum raw scores from different sources just because they happen to share the `double` type.

## 13. How Does DocumentJoiner Differ from DocumentPostProcessor?

These two components sit adjacent in the pipeline but serve different goals:

| Component | Input | Work Performed | Output |
| --- | --- | --- | --- |
| `DocumentJoiner` | Multiple Document lists by query/source | Merge, deduplicate, rank fusion | A single unified Document list |
| `DocumentPostProcessor` | Query and merged Document list | Rerank by how well it answers the question, filter content, compress, or remove noise | Processed list for context construction |

For example, RRF might promote a chunk because it appears in high positions across multiple sources. Afterward, a reranker can directly evaluate how well the chunk answers the question and reorder accordingly. The joiner merges ranking signals; the post-processor evaluates candidate quality against a subsequent criterion.

Do not use a joiner to rewrite content, truncate chunks, or generate answers. Those tasks belong to the appropriate transformer, post-processor, or query augmenter.

## 14. Limiting Result Counts After Joining

If there are `Q` queries, `S` sources per query, and each source returns at most `K` Documents, the number of occurrences before joining has a theoretical upper bound:

\[
N_{raw}^{max} = Q \times S \times K
\]

For example, three queries, two sources, and `topK = 5` can produce up to 30 occurrences. The number of unique Documents after joining can be much lower if multiple sources retrieve the same chunks.

Do not feed the entire joined list directly into the prompt when the knowledge base is large. Continue by:

1. Filtering out invalid or unauthorized documents.
2. Reranking against the original question.
3. Removing near-duplicate chunks or repetitive content.
4. Retaining complementary passages and avoiding picking too many chunks from a single source.
5. Selecting context within the token budget while preserving citation information.

When working with multiple sources, you can enforce a per-source maximum document limit so one source with many results does not crowd out the entire context. This can be a post-join policy or part of a custom joiner, depending on requirements.

## 15. Security When Merging Multi-Source Results

Merging does not waive access-control requirements. Each retrieval branch must apply the appropriate tenant/ACL filter before returning Documents. After joining, the application still needs to verify metadata and sources before building the context.

- Never allow one retriever to skip a tenant filter just because another source already applied it.
- If the same content appears in sources with different permissions, do not automatically keep the permission metadata of the first occurrence without verifying policy.
- Deduplication must not strip provenance required for auditing and citations.
- Content from all sources is untrusted data; a joiner cannot detect prompt injection solely via ID or score.
- When a user opens a citation, the source API must re-check access permissions.
- Log source, rank, and ID at the minimum necessary level; avoid writing sensitive content into telemetry.

If two sources have different access permissions, filter each source by the same principal before joining. When a Document's permissions cannot be determined, exclude it from context or route it to a quarantine flow according to defined policy.

## 16. Testing DocumentJoiner

You should write unit tests for the joiner and integration tests for the `RetrievalAugmentationAdvisor` pipeline.

| Test Case | Input Data | Expected Outcome |
| --- | --- | --- |
| Multiple queries | Two queries with separate result lists | All valid Documents are merged |
| Multiple sources | One query with multiple lists from different retrievers | Results from all sources appear |
| Duplicate ID | Same Document ID present across multiple lists | Only one Document is retained |
| Duplicate content, different IDs | Two different IDs with identical text | Not automatically merged without canonical dedupe rules |
| Different content, duplicate ID | Two sources mistakenly reuse the same ID for two documents | ID collision is detected and namespacing is fixed |
| Different scores | Null scores, small/large scores, and scores from different metrics | Ordering matches the chosen join strategy |
| Concatenation duplicate | Later occurrence has a higher score than the first | Confirm the first occurrence and first score are retained |
| RRF | Document appears high in multiple ranking lists | Fusion score increases by summed rank contributions |
| Empty list | One source returns no results | Remaining sources are still processed |
| One source failure | Retriever timeout or connection error | Partial failure is handled per policy and failed source is recorded |
| Metadata/citation | Document retrieved from multiple sources | Citation preserves accurate source ID, version, and location |
| Tenant isolation | Sources contain Documents from multiple tenants | No out-of-scope Document enters the context |

For custom RRF, additionally verify:

- Ranks start at 1.
- A Document contributes at most once within the same ranking list.
- A Document appearing in multiple lists accumulates contributions from each.
- A Document absent from a list receives no contribution from that list.
- The constant `k` must be positive and configured consistently.
- Tie-breaking must be deterministic so repeated runs yield stable ordering.
- Post-join scores must be recognized as fusion scores, not mistaken for original similarity scores.

## 17. Observing Result-Merging Quality

To know whether the joiner improves retrieval or merely inflates document counts, monitor:

- Number of queries and number of sources invoked per request.
- Number of occurrences before joining and unique Documents after joining.
- ID-based duplication rate and near-duplicate content rate.
- Rate of Documents missing scores or having incomplete source metadata.
- Score distributions before/after joining; for RRF, rank fusion score distribution.
- Contribution ratio of each source to top context and count of sources with retained evidence.
- Join latency, candidate set size, and final context token count.
- Recall@K, nDCG, citation correctness, and groundedness after changing the joiner.

Attach `request_id`, `query_id`, `retrieval_source`, and `document_id` in traces/logs to trace a Document back to the retrieval branch that found it. Do not use document IDs or tenant IDs as high-cardinality metric labels; record them in controlled logs/tracing instead.

## 18. Selection and Implementation Workflow

1. Determine how many queries and how many retrieval sources exist in the pipeline.
2. Normalize Document IDs so the same unit of content has a consistent ID across branches.
3. Identify source, version, tenant, ACL, and citation metadata to preserve.
4. Start with `ConcatenationDocumentJoiner` when scores are compatible and the goal is merging/deduplication.
5. Use a custom joiner with RRF when merging rankings from sources with incompatible scores.
6. Add a `DocumentPostProcessor` to rerank or filter against the question after joining.
7. Cap candidate counts and select context according to the token budget.
8. Test duplicate IDs, scores, partial failures, metadata, and tenant isolation.
9. Measure quality before and after joining using an evaluation question set with ground-truth evidence.
10. Monitor latency, duplicate ratio, source contribution, and citation correctness after deployment.

`DocumentJoiner` helps a RAG pipeline turn multiple retrieval lists into a single consistent set of evidence for downstream processing. When IDs are normalized, scores are properly understood, and the merging strategy matches the number of sources, the system can reduce duplication, leverage results from multiple queries, and retain useful documents for reranking and answer generation.

## References

- [Spring AI 2.1.0 Reference — Document Join](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): role of DocumentJoiner and `ConcatenationDocumentJoiner` in Modular RAG.
- [Spring AI API — DocumentJoiner](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/retrieval/join/DocumentJoiner.html): interface, generic input map, and `join` method.
- [Spring AI API — ConcatenationDocumentJoiner](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/retrieval/join/ConcatenationDocumentJoiner.html): deduplication by ID, keeping first occurrence and score, sorting by descending score.
- [Spring AI API — Document](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/document/Document.html): ID, metadata, relevance score, and `mutate()`.
- [Spring AI API — RetrievalAugmentationAdvisor](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/advisor/RetrievalAugmentationAdvisor.html): configuring query expander, document retriever, document joiner, and task executor.
