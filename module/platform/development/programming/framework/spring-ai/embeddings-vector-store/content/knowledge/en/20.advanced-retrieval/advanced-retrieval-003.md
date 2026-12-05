# Merging Rankings with Reciprocal Rank Fusion and Controlling Score Differences

In a semantic search system, a single query can be handled by multiple retrievers: dense vector search to capture meaning, BM25 for exact keywords, sparse vector search for rare terms, or a specialized retriever targeting titles and metadata. Each retriever returns a ranked list of documents with its own scoring scheme.

You cannot simply add those scores together by default. Cosine similarity may fall in a narrow range, BM25 scores can be much larger and vary by corpus, and vector distance may follow a "lower is better" scale. Reciprocal Rank Fusion (RRF) resolves these differences by combining the **rank position** of each document across lists rather than adding raw scores.

In Spring AI, you can collect results from multiple retrievers and merge them at the application layer. Some backends such as Qdrant also offer native fusion. Understanding the formula, rank numbering, candidate windows, weights, and limitations of each implementation helps avoid degrading retrieval quality.

## 1. Why merge multiple result lists?

A single retriever looks at data through one signal only. Dense retrieval can find a passage that paraphrases the question even without overlapping keywords. Lexical retrieval like BM25 is invaluable when queries contain error codes, class names, product names, policy numbers, or rare terminology.

For example, suppose a user asks:

> How to handle VECTOR_DIMENSION_MISMATCH error during data ingestion?

Dense retrieval may rank documentation explaining vector dimension errors highly even if the page does not contain that exact error code. BM25 can locate the exact page containing the string `VECTOR_DIMENSION_MISMATCH`. Combining both lists lets the system benefit from both meaning and exact terms.

A typical hybrid pipeline looks like this:

~~~mermaid
flowchart TD
    Q["User query"] --> D["Dense vector retriever"]
    Q --> L["BM25 / lexical retriever"]
    Q --> S["Sparse vector retriever"]
    D --> RD["Ranked list D"]
    L --> RL["Ranked list L"]
    S --> RS["Ranked list S"]
    RD --> F["RRF fusion"]
    RL --> F
    RS --> F
    F --> U["Deduplicate and sort"]
    U --> R["Optional reranker"]
    R --> K["Top-K context for RAG"]
~~~

Each retriever may use a different embedding model, index, or search engine. RRF produces a unified list from those results.

## 2. Why raw scores cannot be added directly

A score only has meaning within the algorithm that produced it.

| Source | Signal | Score Characteristics |
|---|---|---|
| Dense cosine similarity | Angle between query vector and document vector | Usually bounded; higher is generally better |
| Cosine distance | Angular distance | Lower is generally better |
| BM25 | Keyword match degree and term frequency | No fixed universal range; depends on corpus and query |
| Sparse vector similarity | Dot product or sparse vector metric | Depends on sparse vector generation and metric |
| Search score from another engine | Engine's internal score | May use a proprietary formula and scale |

Suppose the dense retriever returns document A with cosine similarity 0.82, while BM25 returns document B with score 12.4. You cannot conclude B is more relevant just because 12.4 is greater than 0.82. Conversely, you cannot multiply by an arbitrary constant and sum the two scores without calibration.

There are three common approaches:

- **Rank fusion:** convert each result into a rank and merge them. RRF belongs to this category.
- **Score normalization:** normalize scores from each list onto a common scale before combining.
- **Learned fusion:** use labeled relevance data to learn how to combine signals.

RRF is usually a strong starting point when retrievers emit incompatible scores.

## 3. Reciprocal Rank Fusion formula

Given a document `d` and multiple result lists, RRF computes:

\[
RRF(d) = \sum_{i=1}^{m} \frac{1}{k + rank_i(d)}
\]

Where:

- `m` is the number of retrievers/lists being merged.
- `rank_i(d)` is the position of document `d` in list `i`.
- `k` is the rank constant, adjusting how sharply contributions drop across positions.
- If a document does not appear in list `i`, that list contributes 0.

The formula above uses **1-based ranking**: the first result has rank 1, the second has rank 2. This is the standard convention in the original RRF paper and application code examples.

A weighted variant is:

\[
WeightedRRF(d) = \sum_{i=1}^{m} \frac{w_i}{k + rank_i(d)}
\]

Where `w_i` is the weight of retriever `i`. A higher weight increases the contribution of ranks from that retriever to the final score.

No single rank constant fits every backend. Elasticsearch commonly uses a default `rank_constant` of 60 with 1-based ranks. Qdrant uses zero-based ranks in native fusion and current documentation describes a default `k` of 2. When porting formulas across systems, verify the rank numbering convention and definition of `k` before comparing results.

## 4. Hand-worked RRF example

Suppose two retrievers return:

| Rank | Dense retrieval | BM25 retrieval |
|---:|---|---|
| 1 | A | B |
| 2 | B | D |
| 3 | C | A |
| 4 | D | E |

Choose k = 60 and use 1-based ranks.

| Document | Dense rank | BM25 rank | RRF Score |
|---|---:|---:|---:|
| A | 1 | 3 | 1/61 + 1/63 = 0.03227 |
| B | 2 | 1 | 1/62 + 1/61 = 0.03252 |
| C | 3 | None | 1/63 = 0.01587 |
| D | 4 | 2 | 1/64 + 1/62 = 0.03175 |
| E | None | 4 | 1/64 = 0.01563 |

Post-fusion ranking:

1. B
2. A
3. D
4. C
5. E

B takes the top spot because it appears very high in both lists. A also appears in both lists, though lower in BM25. C and E are found by only one retriever, so their scores fall below documents endorsed by both retrievers.

An RRF score is neither a probability that a document is correct nor a cosine similarity. It is purely an aggregate score for ordering the current result set.

## 5. Role of the rank constant k

`k` adjusts the relative influence between top and lower ranks.

- Small `k` accentuates the gap between top ranks and lower ranks; retrievers strongly favor leading results.
- Large `k` makes contributions across positions closer; documents deeper in the list still retain noticeable influence.
- `k` cannot fix a poor retriever or an overly short candidate window.
- `k` must be chosen using a validation query set, not copied blindly just because one backend defaults to it.

Example with 1-based ranks:

| Rank | k = 10 | k = 60 |
|---:|---:|---:|
| 1 | 1/11 = 0.09091 | 1/61 = 0.01639 |
| 2 | 1/12 = 0.08333 | 1/62 = 0.01613 |
| 5 | 1/15 = 0.06667 | 1/65 = 0.01538 |
| 10 | 1/20 = 0.05000 | 1/70 = 0.01429 |
| 50 | 1/60 = 0.01667 | 1/110 = 0.00909 |

The table shows that small `k` creates a relatively large gap between top and deep positions, while large `k` brings contributions across positions closer together.

Do not compare `k=60` from a 1-based implementation directly with `k=60` in a zero-based backend without converting. For instance, 1-based rank 1 corresponds to zero-based rank 0; to get the same denominator, the constants in the two formulas must differ by 1.

## 6. Weighted RRF

Unweighted RRF assumes all retrievers contribute equally. That assumption may not hold for real-world data.

For example:

- Dense search works well for naturally phrased questions.
- BM25 works well for error codes, class names, and document numbers.
- Sparse retrieval works well for rare terms or domain jargon.
- A title-focused retriever can work well for document-name queries.

Weighted RRF lets you adjust influence:

\[
Score(d) = \frac{w_{dense}}{k + rank_{dense}(d)}
+ \frac{w_{bm25}}{k + rank_{bm25}(d)}
\]

For example, set dense weight = 1.0 and BM25 weight = 1.5 when a validation set shows BM25 is more reliable for identifier-heavy workloads. Weights are empirical parameters; no single value applies to every corpus.

When tuning weights:

1. Run each retriever individually and save ranked results.
2. Identify query categories where each retriever excels.
3. Start with equal weights.
4. Vary one weight at a time on the development set.
5. Evaluate nDCG@k, Recall@k, and MRR.
6. Check other query groups so improving one group does not severely degrade another.
7. Lock the configuration before running the test set.

Some backends define weighted RRF by adjusting the denominator by the weight rather than multiplying the contribution directly. Therefore, if you need reproducible results between the application and the database, use the backend's exact formula or implement the same formula in both places.

## 7. Candidate window and topK

RRF only merges documents returned by at least one retriever. If a relevant document does not appear in any input list, RRF cannot discover it on its own.

Distinguish between:

- **Candidate window:** number of results fetched from each retriever before fusion.
- **Final topK:** number of results retained after fusion.
- **Reranker window:** number of results passed to the post-fusion reranking step.

An illustrative configuration:

| Parameter | Value |
|---|---:|
| Dense candidate window | 50 |
| BM25 candidate window | 50 |
| Sparse candidate window | 30 |
| Maximum candidate union | 130 |
| Final RRF topK | 20 |
| Reranker output | 8 |

Too small a candidate window can drop relevant documents before fusion. Too large a candidate window increases latency, memory, retrieval cost, and the number of documents to process.

A practical guideline is to choose a candidate window larger than `final topK`, then measure effectiveness across several levels. Do not increase the window indefinitely; if the underlying retriever fails to surface a document, improve the query, index, chunking, or filters.

## 8. Normalizing identity and removing duplicates

Two retrievers might return the same chunk under different stored IDs. Without identity normalization, RRF treats them as two distinct documents and fails to sum their contributions.

Use a stable identifier:

- `chunk_id` if the retrieval unit is a chunk.
- `source_id` if results are merged at the source-document level.
- `canonical_id` if multiple systems assign different internal IDs.

Do not deduplicate based solely on text content, because two identical passages may belong to different sources, tenants, or versions.

If the same document appears multiple times within a single list due to paging or join bugs, count its contribution only once for that retriever. Keep the rank position of its first occurrence.

If merging by source document while a retriever returns multiple chunks from the same source, define clearly how chunk ranks are combined—for example, taking the source's best rank. Do not sum every chunk into the source score, or a long document with many chunks will be unfairly over-rewarded.

## 9. Implementing RRF in the application layer with Spring AI

Spring AI provides `VectorStoreRetriever` for read-only retrieval. Its portable API accepts a `SearchRequest` and returns a list of `Document` objects. This portable API does not define a universal RRF method across all vector stores.

Consequently, one implementation pattern is to call separate retrievers, normalize results to a shared `Document` identity, and run RRF in a service. BM25 can come from a search engine or a dedicated lexical retriever adapter; do not assume every `VectorStore` provides BM25.

### 9.1. Declaring the retrievers

Example service with a dense retriever and a lexical retriever:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStoreRetriever;
import org.springframework.ai.vectorstore.filter.Filter;

public interface LexicalRetriever {
    List<Document> search(String query, int topK, Filter.Expression filter);
}

public class HybridCandidateService {

    private final VectorStoreRetriever denseRetriever;
    private final LexicalRetriever lexicalRetriever;

    public HybridCandidateService(
            VectorStoreRetriever denseRetriever,
            LexicalRetriever lexicalRetriever) {
        this.denseRetriever = denseRetriever;
        this.lexicalRetriever = lexicalRetriever;
    }

    public List<Document> retrieve(
            String query,
            Filter.Expression filter,
            int candidateWindow) {

        SearchRequest denseRequest = SearchRequest.builder()
            .query(query)
            .topK(candidateWindow)
            .filterExpression(filter)
            .build();

        List<Document> denseResults =
            denseRetriever.similaritySearch(denseRequest);

        List<Document> lexicalResults =
            lexicalRetriever.search(query, candidateWindow, filter);

        return ReciprocalRankFusion.fuse(
            List.of(
                new ReciprocalRankFusion.RankedList(
                    "dense", 1.0, denseResults),
                new ReciprocalRankFusion.RankedList(
                    "bm25", 1.0, lexicalResults)
            ),
            60,
            10
        ).stream()
         .map(ReciprocalRankFusion.FusedHit::document)
         .toList();
    }
}
~~~

This is an illustrative structure; implement `LexicalRetriever` according to your chosen backend. Both dense and lexical retrievers must share the same query scope, tenant/ACL filters, document granularity, and ID conventions. If one retriever drops a security filter, fusion cannot fix that bug.

### 9.2. Implementing the RRF algorithm

The following example uses 1-based ranks and weights multiplied in the numerator:

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.ai.document.Document;

public final class ReciprocalRankFusion {

    private ReciprocalRankFusion() {
    }

    public record RankedList(
            String name,
            double weight,
            List<Document> documents) {
    }

    public record FusedHit(
            String id,
            Document document,
            double score,
            Map<String, Integer> ranks) {
    }

    private static final class Accumulator {
        private final Document document;
        private final String id;
        private final Map<String, Integer> ranks = new LinkedHashMap<>();
        private double score;

        private Accumulator(Document document, String id) {
            this.document = document;
            this.id = id;
        }
    }

    public static List<FusedHit> fuse(
            List<RankedList> rankedLists,
            int rankConstant,
            int topK) {

        if (rankConstant < 1 || topK < 1) {
            throw new IllegalArgumentException(
                "rankConstant and topK must be positive");
        }

        Map<String, Accumulator> candidates = new LinkedHashMap<>();

        for (RankedList source : rankedLists) {
            if (source.name() == null || source.name().isBlank()) {
                throw new IllegalArgumentException(
                    "Retriever name must not be blank");
            }
            if (!Double.isFinite(source.weight()) || source.weight() <= 0) {
                throw new IllegalArgumentException(
                    "Retriever weight must be positive and finite");
            }

            Set<String> seenInSource = new HashSet<>();
            int rank = 0;

            for (Document document : source.documents()) {
                rank++;

                if (document == null) {
                    continue;
                }

                Object fusionId = document.getMetadata().get("fusion_id");
                String id = fusionId instanceof String value
                    && !value.isBlank()
                    ? value
                    : document.getId();

                if (id == null || id.isBlank()) {
                    throw new IllegalArgumentException(
                        "Every candidate needs a stable fusion ID");
                }

                // A candidate contributes only once per retriever.
                if (!seenInSource.add(id)) {
                    continue;
                }

                Accumulator accumulator = candidates.computeIfAbsent(
                    id,
                    key -> new Accumulator(document, key)
                );

                accumulator.score +=
                    source.weight() / (rankConstant + (double) rank);

                accumulator.ranks.put(source.name(), rank);
            }
        }

        List<FusedHit> result = new ArrayList<>();

        for (Accumulator accumulator : candidates.values()) {
            result.add(new FusedHit(
                accumulator.id,
                accumulator.document,
                accumulator.score,
                Map.copyOf(accumulator.ranks)
            ));
        }

        return result.stream()
            .sorted(
                Comparator.comparingDouble(FusedHit::score).reversed()
                    .thenComparingInt(hit ->
                        hit.ranks().values().stream()
                            .mapToInt(Integer::intValue)
                            .min()
                            .orElse(Integer.MAX_VALUE))
                    .thenComparing(FusedHit::id)
            )
            .limit(topK)
            .toList();
    }
}
~~~

Key points to note:

- The method does not read raw retriever scores; it uses list positions only.
- Each document needs a stable ID. If indexes use different IDs, set `fusion_id` metadata to the canonical ID before calling this method.
- Each document contributes at most once per list.
- Documents absent from all retrievers do not enter the candidate union.
- Ties are broken deterministically by best rank, then by canonical ID.
- This example keeps the `Document` from its first appearance. If metadata or content varies across backends, normalize `Document` objects before fusion.

### 9.3. Recording ranking explanations

In production, you can record the RRF score and per-source ranks in an internal DTO:

~~~java
public record RetrievalExplanation(
    String documentId,
    double rrfScore,
    Map<String, Integer> sourceRanks,
    Map<String, Double> sourceRawScores
) {}
~~~

RRF does not need raw scores for calculation, yet keeping raw scores separately is valuable for debugging, dashboards, and comparing against score normalization. Do not expose internal fields or sensitive data to clients unnecessarily.

## 10. Native RRF in Qdrant

Qdrant supports hybrid queries with multiple `prefetch` stages fused via RRF or DBSF. This executes fusion directly inside the query engine and avoids sending multiple result lists back to the application solely for merging.

Example query combining dense vectors and sparse vectors:

~~~json
{
  "prefetch": [
    {
      "query": [0.12, 0.34, 0.56, 0.78],
      "using": "dense",
      "limit": 50
    },
    {
      "query": {
        "indices": [12, 45, 89],
        "values": [0.8, 0.4, 0.7]
      },
      "using": "sparse",
      "limit": 50
    }
  ],
  "query": {
    "rrf": {}
  },
  "limit": 10,
  "with_payload": true
}
~~~

Qdrant uses zero-based ranking in native fusion: the first result has rank 0. Current Qdrant documentation specifies a default RRF constant of 2; you can pass `k` inside the RRF query when supported by the server version. Weighted RRF is supported starting in Qdrant 1.17.0. Check your server version before relying on newer features.

Qdrant native fusion fits well when dense and sparse vectors live in the same collection with properly configured vector names. If one retrieval branch comes from an external system outside Qdrant, the application may need to fetch ranked lists and merge them in a service.

Spring AI `QdrantVectorStore` provides the common `VectorStore` API for adding and similarity search, while also allowing access to the native `QdrantClient`. The portable `VectorStore` API does not define generic RRF fusion parameters. When multi-branch prefetch and native fusion are required, use the Qdrant Query API via the native client or a dedicated adapter; do not assume a single `similaritySearch` call automatically combines dense and BM25.

## 11. RRF vs. other score fusion methods

RRF is not the only fusion method. Choose based on score characteristics and individual retriever quality.

| Method | How it works | Pros | Cons |
|---|---|---|---|
| RRF | Sums reciprocal ranks | Does not require comparable score scales; easy to implement | Ignores magnitude of score gaps |
| Weighted RRF | Assigns weights to each ranked list | Reflects more reliable retrievers | Requires tuning weights on data |
| Min-max score fusion | Normalizes each list to 0–1 then sums | Preserves relative score differences | Sensitive to outliers and score distributions |
| Z-score fusion | Normalizes by mean and standard deviation | Can handle scores with differing distributions | Depends on distributional assumptions and stability |
| DBSF | Normalizes scores per prefetch distribution before merging | Preserves part of score margins | Depends on per-query distributions |
| Learned fusion | Learns weights or ranking model from relevance labels | Can optimize for the domain | Requires labeled data and model operations |

### 11.1. RRF ignores the magnitude of score gaps

Suppose BM25 produces:

- Document A score 25.0, rank 1.
- Document B score 24.9, rank 2.

In this list, RRF sees only that A precedes B by one rank. It does not know the score gap between the two documents is tiny.

In another query:

- Document C score 25.0, rank 1.
- Document D score 2.0, rank 2.

RRF still sees only that C precedes D by one rank. This is by design in rank fusion: avoiding incompatible score comparisons at the cost of discarding intra-retriever relevance margin information.

### 11.2. Min-max normalization

A common formula is:

\[
s' = \frac{s - s_{min}}{s_{max} - s_{min}}
\]

If a list contains only one score or all scores are equal, the denominator is zero; define a fallback. For distances where lower values are better, invert or convert to relevance before normalizing.

Min-max can be stretched by a single outlier, compressing the remaining documents into nearly identical scores. Per-query normalization also causes scores to shift whenever the candidate window changes.

### 11.3. DBSF

Distribution-Based Score Fusion normalizes scores according to each list's distribution, typically using mean and spread, before summing normalized scores. This method preserves more score-gap information than RRF.

DBSF can perform well if retriever score distributions are stable and meaningful. However, never assume DBSF always beats RRF; evaluate both on the same labeled query set.

### 11.4. When to choose which method?

- Choose RRF when retriever scores use incompatible scales or are hard to calibrate.
- Choose weighted RRF when evidence shows one retriever is more dependable for a specific workload.
- Test DBSF or score normalization when score gaps carry useful relevance signal and distributions are stable.
- Choose learned fusion when you have sufficient queries, relevance labels, and an evaluation pipeline to train and prevent overfitting.

Never add cosine similarity directly to BM25 scores without a verified calibration or normalization step.

## 12. Combining RRF with reranking

RRF is typically a candidate-merging step, not necessarily the final ranking step. You can pass the top-N after RRF through a cross-encoder or reranker to score deeper query-document relevance.

~~~mermaid
flowchart LR
    A["Dense top 50"] --> R["RRF"]
    B["BM25 top 50"] --> R
    C["Sparse top 50"] --> R
    R --> N["Top 30 candidates"]
    N --> X["Cross-encoder reranker"]
    X --> F["Final top 5-10"]
    F --> G["RAG context"]
~~~

RRF is inexpensive because it operates solely on ranks and IDs. A reranker typically incurs additional model inference, but it can boost precision once the candidate set achieves sufficient recall.

Avoid sending thousands of candidates to a reranker unnecessarily. Measure the right candidate count, p95 latency, and end-to-end RAG quality.

## 13. Handling filters, tenants, and access permissions

Every retriever must enforce the exact same data scope:

- Tenant ID and ACL filters.
- Publication status, document version, and effective dates.
- Corresponding collection or namespace.
- Rules excluding deleted or permission-revoked documents.

If dense retrieval filters for tenant A while BM25 searches the entire corpus, RRF can inject tenant B's documents into the results. Fusion is not an authorization layer.

Apply filters before generating ranked lists. You can still re-verify permissions on candidates after fusion, but post-checks do not replace source-level filtering because out-of-scope data may already pass through logs, caches, or rerankers.

## 14. Evaluating fusion quality

Never evaluate RRF based on a handful of cherry-picked examples. Build a query set with relevance labels and compare configurations on the same corpus.

Recommended baselines:

1. Dense-only.
2. BM25-only.
3. Sparse-only if available.
4. Unweighted RRF.
5. Weighted RRF.
6. DBSF or score normalization if supported by the backend.
7. RRF combined with a reranker.

Suggested metrics:

| Metric | Purpose |
|---|---|
| Recall@k | Whether the candidate set captures relevant documents |
| Precision@k | How many top results are relevant |
| MRR | How early the first relevant result appears |
| nDCG@k | Ranking quality under graded relevance |
| Hit Rate@k | Whether a query has at least one correct result in top-k |
| p50/p95 latency | Time cost of the pipeline |
| Candidate union size | Unique documents before and after fusion |
| Duplicate rate | Rate of duplicate IDs across retrievers |
| Empty result rate | Rate of queries returning zero candidates |

Break down by query type:

- Naturally phrased questions.
- Class names, APIs, error codes, and identifiers.
- Document titles or headings.
- Short queries and long queries.
- Vietnamese, English, and mixed-language queries.
- Queries with metadata filters.
- Out-of-corpus queries.

If RRF improves Recall@50 yet lowers nDCG@10, the candidate set is broader, but top-level ordering is suboptimal. In that case, test reranking or weight tuning rather than merely enlarging the candidate window.

## 15. Parameter tuning workflow

A reproducible experimental workflow:

1. Run dense-only and lexical-only on the same query set.
2. Verify each individual retriever's quality before fusion.
3. Fix an initial candidate window, such as 50 per branch.
4. Run RRF with equal weights.
5. Test several rank constants aligned with your implementation's rank convention.
6. Adjust weights based on query categories and validation metrics.
7. Try a larger candidate window if Recall@k suffers from candidate cutoff.
8. Compare RRF with DBSF or normalization if raw scores are meaningful and stably distributed.
9. Evaluate adding a reranker if top-k precision falls short.
10. Lock the configuration and run an independent test set.

Do not change rank constant, weights, candidate window, and reranker simultaneously if you want to isolate what drove a change in results.

## 16. Common pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| BM25 results overwhelm dense results | Raw scores added on incompatible scales | Use RRF or evaluated score normalization |
| One document appears twice | Different IDs across retrievers | Normalize to canonical ID before fusion |
| Relevant document missing | Candidate window too small or missed by retriever | Inspect each branch, increase candidate depth carefully |
| RRF degrades quality | One retriever returns noisy results | Improve that retriever or tune weights |
| Results change when switching backends | Different zero-based/1-based ranks or rank constant | Standardize rank convention and formula |
| One source document occupies many slots | Multiple chunks from the same source | Decide on chunk-level vs. source-level fusion |
| One tenant's query sees another tenant's docs | One retrieval branch lacks filters | Enforce tenant/ACL filters in every retriever |
| RRF score mistaken for probability | Misinterpreting score semantics | Document clearly that it is an aggregate rank score |
| Tie ordering varies across runs | No deterministic tie-breaker | Break ties by best rank, then stable ID |
| Latency spikes sharply | Candidate window too large or sequential calls | Profile each branch, run bounded parallel calls, optimize backend |

## 17. Production deployment checklist

1. Identify which retrieval signals to combine and the goal of each branch.
2. Ensure every retriever returns lists ordered consistently by relevance.
3. Normalize chunk/document identity before fusion.
4. Apply identical tenant, ACL, version, and metadata filters across all branches.
5. Establish an explicit rank convention and rank constant.
6. Define the candidate window per retriever and the final topK.
7. Start with RRF or weighted RRF before attempting complex score fusion.
8. Log per-source ranks for explainability and debugging.
9. Evaluate Recall@k, MRR, nDCG@k, latency, and duplicate rate.
10. Compare against dense-only and lexical-only baselines.
11. If using Qdrant native fusion, verify server version and zero-based/weighted RRF semantics.
12. If using the portable Spring AI API, implement fusion in a service or dedicated native adapter; never assume `VectorStore` provides RRF out of the box.
13. Monitor quality by query type after release.
14. Keep versioned configurations to roll back if retrieval quality regresses.

RRF is a practical fusion method when retrievers operate on different score scales. It exploits rank consensus, is straightforward to explain, and avoids calibrating raw scores between dense retrieval and BM25. Final quality still depends on candidate sets, identity mapping, filters, rank conventions, and evaluation data. In Spring AI, treat fusion as a distinct retrieval step with explicit configuration and metrics—using native fusion where the backend fully supports it, or application-layer fusion when coordinating multiple systems.

## References

- [Spring AI – Vector Databases and VectorStoreRetriever](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI – Qdrant Vector Store and Native Client](https://docs.spring.io/spring-ai/reference/api/vectordbs/qdrant.html)
- [Qdrant – Hybrid Queries and Reciprocal Rank Fusion](https://qdrant.tech/documentation/search/hybrid-queries/)
- [Qdrant – How to Tune Hybrid Search](https://qdrant.tech/documentation/search-tuning/how-to-tune-hybrid-search/)
- [Elasticsearch – Reciprocal Rank Fusion](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reciprocal-rank-fusion)
- [Cormack, Clarke and Buettcher – Reciprocal Rank Fusion (2009)](https://doi.org/10.1145/1571941.1572114)
