# Distinguishing Similarity Scores Across Models, Metrics, and Vector Stores

In semantic search, `VectorStore` returns documents ranked by proximity to the query vector. Results typically include a score or a distance so the application can decide which documents to keep.

This score does not carry the same meaning in every situation. It depends on the embedding model, vector normalization, the selected metric, and how the vector store adapter converts backend results. Therefore, you should not pick a threshold like 0.8 and apply it universally across all models or vector stores.

## 1. What Does a Similarity Score Represent?

`EmbeddingModel` turns text into a numerical vector. The query vector is generated from the question; document vectors are generated from chunked content stored in `VectorStore`. A metric compares two vectors to rank candidate documents.

A search result may contain:

- Document: the content and metadata of the document passage.
- Score: a relevance or similarity score; typically a higher score indicates a better match.
- Distance: the distance between the query vector and the document vector; typically a smaller distance indicates closer proximity.

In Spring AI, `Document` provides the `getScore()` method to read the relevance score if supplied by the adapter. Some adapters also store the raw distance in metadata. Do not assume every `VectorStore` returns the same quantity type or the same scale.

~~~mermaid
flowchart TD
    A["Question"] --> B["EmbeddingModel"]
    B --> C["Query vector"]
    D["Document chunks"] --> E["EmbeddingModel"]
    E --> F["Document vectors"]
    C --> G["VectorStore + metric"]
    F --> G
    G --> H["Rank results"]
    H --> I["Document + score/distance"]
~~~

Scores serve for ranking and filtering results. They are not the probability that a document contains the answer, nor do they prove that the content actually resolves the question.

## 2. Three Common Metrics

### Cosine Similarity

Cosine similarity measures the angle between two vectors:

\[
\operatorname{cosine}(q,d)=
\frac{q\cdot d}{\|q\|\|d\|}
\]

Where q is the query vector, d is the document vector, the dot denotes the dot product, and norm is the vector length.

Mathematically, cosine similarity lies in the range from -1 to 1:

- Near 1: the two vectors point in nearly the same direction.
- Near 0: the two vectors are nearly orthogonal.
- Near -1: the two vectors point in nearly opposite directions.

In some embedding systems, actual scores tend to cluster within a narrower range. Thus, a universal threshold cannot be inferred from the mathematical range alone.

### Cosine Distance

A backend may store or query by cosine distance:

\[
\operatorname{cosineDistance}(q,d)
=1-\operatorname{cosine}(q,d)
\]

Higher cosine similarity corresponds to lower cosine distance. For two vectors pointing in the same direction, cosine distance equals 0. When reading results, you must know whether the backend returns similarity or distance so as not to invert the order.

### Euclidean Distance (L2)

Euclidean distance measures the straight-line distance between two vectors:

\[
d_{L2}(q,d)=
\sqrt{\sum_{i=1}^{n}(q_i-d_i)^2}
\]

Smaller distance means the two vectors are closer. This quantity is influenced by both vector direction and magnitude.

### Dot Product (Inner Product)

The dot product is computed as:

\[
q\cdot d=\sum_{i=1}^{n}q_i d_i
\]

Larger values are generally ranked higher. However, the dot product depends on vector norm. A vector with a large magnitude can receive a high score even if its direction aligns less well than another vector's.

| Metric | Quantity | Better Ranking Direction | Affected by Norm |
|---|---|---|---|
| Cosine similarity | Directional alignment | Higher | Normalized out |
| Cosine distance | Angular distance | Lower | Normalized out |
| Euclidean distance | Geometric distance | Lower | Yes |
| Dot product | Inner product | Higher | Yes |

## 3. When Do Metrics Produce the Same Ordering?

If both the query vector and document vectors are L2-normalized to unit length 1:

\[
\|\hat q\|=\|\hat d\|=1
\]

Then:

\[
\hat q\cdot\hat d
=\operatorname{cosine}(q,d)
\]

And:

\[
\|\hat q-\hat d\|^2
=2-2\operatorname{cosine}(q,d)
\]

Therefore, for normalized vectors:

- As dot product increases, cosine similarity also increases.
- As cosine similarity increases, Euclidean distance decreases.
- All three metrics produce the same ranking order under consistent conventions.

This relationship is not guaranteed when vectors are unnormalized. When changing metrics, verify whether the model normalizes embeddings and whether the backend normalizes vectors on write or search.

Normalization is not an operation you can arbitrarily add on only one side. If stored documents are unnormalized while the application normalizes only the query, the comparison geometry changes.

## 4. Why Can Two Embedding Models Produce Different Scores?

Two `EmbeddingModel` instances can both produce 768-dimensional vectors yet still represent content in two completely different spaces. Dimension count only tells you the vector size; it does not prove that coordinates share the same meaning.

Scores and rankings depend on the following factors:

**Training data and objectives.** Models trained on different datasets, languages, and tasks learn to place content near each other according to different criteria.

**Model version and configuration.** Changing the model, revision, prompt, or task type can shift the embedding distribution and similarity scores.

**Norm and normalization characteristics.** If norms vary significantly across texts, dot product can reflect vector magnitude as well. Cosine removes the direct effect of norm.

**Language and domain.** Multilingual models, code-specialized models, or domain-specific models can yield different results on the same set of questions.

**Query/document mode.** Some models support separate tasks for queries and documents. When available, use the appropriate mode during both ingestion and search.

Do not directly compare vectors from two different models just because they have the same number of dimensions. When evaluating a new model, regenerate document vectors and query vectors using the same compatible model profile.

## 5. Same Metric, Yet Scores Still Differ Across Vector Stores

`VectorStore` implementations may use the same metric yet convert raw distance into a score differently. Adapters may also store extra distance values in metadata or normalize scores for easier reading by the application.

Some examples in the Spring AI 2.1.0 ecosystem:

| Vector store | Configuration/Metric | Score Reading Note |
|---|---|---|
| PostgreSQL with pgvector | `COSINE_DISTANCE`, `EUCLIDEAN_DISTANCE`, or `NEGATIVE_INNER_PRODUCT` | `PgVectorStore` returns `Document` score using `1 - distance`; raw distance may appear in metadata under the `distance` key |
| Redis | `COSINE`, `L2`, or `IP` | Redis `VectorStore` normalizes results into scores from 0 to 1, where 1 is most similar |
| MariaDB Vector | `COSINE` or `EUCLIDEAN` | Adapter documentation describes `score = 1 - distance`, in the range 0 to 1 |

These conventions belong to specific adapters and versions. When upgrading Spring AI or switching backends, re-verify how the adapter constructs `Document` scores and how `SearchRequest` applies thresholds.

### Example Metric Configuration for pgvector

Spring AI `PgVectorStore` defaults to `COSINE_DISTANCE`. You can configure the metric in `application.yml`:

~~~yaml
spring:
  ai:
    vectorstore:
      pgvector:
        distance-type: COSINE_DISTANCE
        index-type: HNSW
        dimensions: 1536
~~~

Pgvector also supports `EUCLIDEAN_DISTANCE` and `NEGATIVE_INNER_PRODUCT`. If embeddings are L2-normalized, Euclidean distance and inner product can produce the same ranking order as cosine, following the relationships shown earlier.

When changing `distance-type`, check the index operator class and index configuration. The query metric, operator class, and how the model produces vectors must be consistent.

### Differences from Approximate Indexes

A vector store may use exact nearest-neighbor search or approximate nearest-neighbor (ANN) search such as HNSW and IVFFlat. ANN trades some retrieval accuracy for speed and scalability.

Thus, even with the same model and metric, top-k results can vary due to index configuration, vector count, search parameters, or data updates. When comparing metric quality, establish an exact-search baseline; then evaluate ANN impact separately.

## 6. Reading Score and Distance in Spring AI

`SearchRequest` allows setting `query`, `topK`, and `similarityThreshold`. The result is a list of `Document` objects:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class SearchScoreInspector {

    private final VectorStore vectorStore;

    public SearchScoreInspector(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(10)
                .similarityThreshold(0.65)
                .build();

        List<Document> results = vectorStore.similaritySearch(request);

        for (Document document : results) {
            Double score = document.getScore();
            Object rawDistance = document.getMetadata().get("distance");

            System.out.printf(
                    "id=%s, score=%s, distance=%s%n",
                    document.getId(),
                    score,
                    rawDistance
            );
        }

        return results;
    }
}
~~~

Key points to remember:

- `Document.getScore()` returns the relevance score if provided by the adapter; the return value can be `null`.
- In Spring AI 2.1.0, `PgVectorStore` provides scores following `1 - distance`. If the application needs the raw distance, it can read the `distance` metadata per adapter documentation.
- The `distance` metadata key has special meaning in `PgVectorStore`. Avoid using the same name for a business attribute on documents.
- Do not assume the `distance` metadata key always exists or has the same data type in every `VectorStore`.

## 7. Understanding similarityThreshold and topK Correctly

`topK` is the maximum number of results the application wants to retrieve. `similarityThreshold` is the minimum similarity score to retain a result under Spring AI's convention.

Example:

~~~java
SearchRequest request = SearchRequest.builder()
        .query("How to configure a PostgreSQL connection")
        .topK(8)
        .similarityThreshold(0.72)
        .build();
~~~

If more than eight documents match, `topK` limits the returned count. If no document meets the threshold, the result may be empty even when the vector store still found nearest candidates.

Spring AI validates `similarityThreshold` in the range 0 to 1. However, an API-valid value does not mean the threshold has been calibrated appropriately for the model and backend. Never assume 0.8 on model A has the same reliability as 0.8 on model B.

Calibrate thresholds on a representative query set. Examine both cases of returning irrelevant documents and cases of missing genuinely needed documents.

## 8. Evaluating Models, Metrics, and Backends Using the Same Process

To make fair comparisons, control variables that are not part of the factor being tested.

### When Comparing Embedding Models

1. Prepare a document set and a query set with relevance labels.
2. Create a separate collection for each model.
3. Use that exact model to generate embeddings for both documents and queries.
4. Keep extraction, chunking, metadata filters, and `topK` constant.
5. Run the same query set and record ranks, scores, and latency.
6. Measure Recall@k, MRR, or nDCG.
7. Compare quality, embedding cost, vector storage size, and processing time.

### When Comparing Metrics

Keep the model, document vectors, query vectors, and dataset constant. Change only the metric or distance-type configuration. If the model requires normalized vectors, ensure the exact same normalization procedure across all runs.

### When Comparing Vector Stores

Keep the model, vectors, metric, metadata, and queries constant. Verify each backend genuinely uses the same metric and score rules. Evaluate exact search and ANN separately to identify differences caused by index algorithms.

Your experiment log should record:

| Category | Information to Record |
|---|---|
| Model | Provider, model name, revision, dimensions, query/document task |
| Data | Corpus version, chunking config, preprocessing version |
| Metric | Cosine, L2, inner product, vector normalization |
| Backend | Vector store, version, index type, ANN parameters |
| Query | Query set, filter, topK, threshold |
| Results | Recall@k, MRR, nDCG, latency, result counts |
| Cost | Embedding tokens, API cost, storage footprint |

## 9. Retrieval Evaluation Metrics

Do not look only at average scores. Evaluate the ranking of relevant documents from multiple angles.

| Metric | Meaning |
|---|---|
| Precision@k | Proportion of top-k results that are actually relevant |
| Recall@k | Proportion of relevant documents found in top-k |
| HitRate@k | Proportion of queries with at least one relevant result in top-k |
| MRR | Evaluates the rank position of the first relevant result |
| nDCG@k | Evaluates ranking quality when multiple relevance levels exist |

For example, if a question has four labeled relevant documents but top-5 finds only one, Recall@5 is low even if the top-ranked document has a very high score. Conversely, top-5 may contain all relevant documents yet place them at the bottom; MRR or nDCG will reflect that ranking issue.

In RAG, also evaluate whether the answer uses the context correctly. Good retrieval is the first step; chunk content must still be complete enough and capable of answering the question.

## 10. Calibrating Thresholds on Real Data

A threshold calibration workflow can proceed as follows:

1. Run queries on a labeled validation set.
2. Collect the score and relevance label for each result.
3. Sweep a range of thresholds on that validation set.
4. Compute Precision, Recall, and empty-result rate at each threshold.
5. Select a threshold based on the business cost of false positives versus false negatives.
6. Re-verify on an independent test set before deployment.

If the system serves multiple distinct data groups, score distributions may vary by language, document type, or query length. You may need per-group calibration or an added reranker rather than a single hard threshold for every case.

Do not tune the threshold on the test set and then report that same set as an independent result. Separate validation for configuration selection and test for final performance estimation.

## 11. Common Pitfalls

**Treating scores as probabilities.** A score of 0.9 does not mean 90% certainty of being correct. It is a ranking quantity defined by the model and adapter conventions.

**Comparing scores across two different models.** Different embedding distributions mean scores are not on the same scale. Compare quality using relevance labels and retrieval metrics.

**Comparing raw distance with similarity score.** Lower distance is better; higher similarity score is better. Identify the quantity type before setting a threshold.

**Using vectors from different models in the same space.** Matching dimension counts does not guarantee compatibility. Re-embed documents and queries with the same model profile.

**Changing metrics while forgetting normalization.** Dot product, cosine, and L2 share ranking equivalence under certain normalization conditions. Do not assume that equivalence holds for unnormalized vectors.

**Comparing only topK while ignoring ANN.** HNSW and IVFFlat can change recall and latency. Measure index quality independently of the metric.

**Using one threshold across all backends.** Adapters may transform scores differently. Re-calibrate thresholds after changing backends or versions.

**Evaluating only scores without inspecting content.** High-scoring chunks may still lack essential conditions or context. Manually inspect difficult queries and evaluate RAG answer quality.

## 12. Checklist When Changing Model, Metric, or Vector Store

- [ ] Identified embedding model, revision, dimensions, and query/document mode.
- [ ] Documents and queries use the same compatible model profile.
- [ ] Confirmed whether vectors are normalized or not.
- [ ] Identified whether the metric is cosine, cosine distance, L2, or inner product.
- [ ] Confirmed whether the backend returns score or distance and how conversion works.
- [ ] Checked `Document.getScore()` and `distance` metadata per adapter.
- [ ] Checked `topK`, `similarityThreshold`, and result filtering rules.
- [ ] Evaluated exact search and ANN separately.
- [ ] Used a labeled query set to measure Precision@k, Recall@k, MRR, or nDCG.
- [ ] Calibrated threshold on a validation set.
- [ ] Measured latency, embedding cost, and index storage size.
- [ ] Re-generated embeddings when the model or embedding profile changed.

A similarity score is meaningful only when you know which model, metric, and adapter produced it. Spring AI provides a unified API for querying `VectorStore`, yet score interpretation still depends on the model, metric configuration, and backend conventions. Compare using labeled datasets, use scores for ranking within the same configuration, and calibrate thresholds before shipping changes to production.

## References

- [Spring AI 2.1.0 — Vector Databases and SearchRequest](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI 2.1.0 — Understanding Vectors](https://docs.spring.io/spring-ai/reference/api/vectordbs/understand-vectordbs.html)
- [Spring AI 2.1.0 — PGvector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Spring AI 2.1.0 — Redis Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/redis.html)
- [Spring AI 2.1.0 — MariaDB Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/mariadb.html)
- [Spring AI 2.1.0 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
