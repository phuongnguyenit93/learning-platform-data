# Distance, Similarity, and Score Differences Across Backends

During vector retrieval, a question is converted into a vector and compared against vectors of document segments in the store. Results are typically ranked by a metric such as cosine similarity, dot product, or Euclidean distance. However, vector databases and backends can return different kinds of scores: some return similarity where higher is better, some return distance where lower is better, and some transform scores onto a custom scale.

Consequently, you cannot take a score threshold from one backend and apply it verbatim to another. A result scoring 0.82 in one system is not necessarily more relevant than one scoring 0.74 in another. Configuring Spring AI RAG reliably requires understanding metrics, score conventions, vector normalization, how each backend executes search, and how to calibrate thresholds using evaluation data.

This lesson covers vector geometry, common metrics, score interpretation, why scores differ across backends, and a fair comparison methodology. The goal is to help SPRING_AI_RAG applications choose appropriate retrieval configurations, avoid misreading scores, and measure quality with empirical evidence.

## 1. What Is Vector Retrieval Measuring?

An embedding model turns questions and document passages into numeric vectors. For example, a vector might have hundreds or thousands of dimensions. Each dimension does not correspond directly to a single word; the entire vector represents semantic features learned by the model.

Suppose the question has vector q and a document has vector d. The vector store computes a metric between q and d and ranks candidates. There are two common perspectives:

- **Similarity:** higher numbers generally indicate the two vectors are more alike.
- **Distance:** lower numbers generally indicate the two vectors are closer together.

The same pair of vectors can be expressed as a corresponding similarity or distance, yet the scale and transformation depend on the metric.

~~~mermaid
flowchart LR
    A["Question"] --> B["Query embedding"]
    C["Document chunk"] --> D["Document embedding"]
    B --> E["Metric / vector index"]
    D --> E
    E --> F["Score or distance"]
    F --> G["Rank top-k"]
    G --> H["Filter and build context"]
~~~

Scores describe only geometric relationships in embedding space. They do not directly tell you:

- Whether the passage accurately answers the question.
- Whether the content is still in effect.
- Whether the document is an authoritative source.
- Whether the user has permission to access the document.
- Whether the final answer is supported by evidence.

A chunk with a very high score can still contain incorrect, outdated, or unauthorized information. Thus, a retrieval score is a ranking signal, not a certification of correctness.

## 2. Cosine Similarity and Cosine Distance

Cosine similarity measures the cosine of the angle between two vectors:

\[
\operatorname{cosSim}(q,d)=
\frac{q \cdot d}{\|q\|\|d\|}
\]

Where:

- q · d is the dot product.
- ||q|| and ||d|| are the lengths (norms) of the two vectors.
- A smaller angle brings cosine similarity closer to 1.

For non-zero vectors, cosine similarity has a mathematical range of -1 to 1. In some text embedding systems, scores tend to cluster in a narrower band, but you must not assume every model returns values strictly between 0 and 1.

Cosine distance is often simply defined as:

\[
\operatorname{cosDist}(q,d)=1-\operatorname{cosSim}(q,d)
\]

Under this definition, lower distance means closer. When cosine similarity is in [-1,1], cosine distance falls in [0,2]. Some systems may use angular distance variants or other transformations, so check the backend's exact definition.

### When Is Cosine Suitable?

Cosine focuses on vector direction rather than directly on vector magnitude. It is generally suitable when directional semantic representation matters more than magnitude, and when the embedding model was designed for cosine.

Multiplying a vector by a positive scalar leaves its direction unchanged, so cosine similarity stays unchanged. This makes cosine less sensitive to vector magnitude than dot product.

Do not pick cosine merely because it is popular. Check the embedding model's recommendations and how vectors are stored in the backend. If a model is optimized for dot product or specifies a normalization pipeline, another metric may fit better.

## 3. Dot Product and Inner Product

Dot product is computed as the sum of products of corresponding components:

\[
q \cdot d = \sum_{i=1}^{n} q_i d_i
\]

If vectors point in the same direction and magnitude grows, dot product can increase. Hence, dot product depends on both direction and vector magnitude.

When both the query vector and document vector are normalized to unit norm (length 1):

\[
\|q\|=\|d\|=1
\]

then:

\[
q \cdot d = \operatorname{cosSim}(q,d)
\]

In that case, dot product and cosine similarity yield identical rankings. If vectors are unnormalized, the two metrics can produce different rankings.

Some backends refer to this metric as inner product or maximum inner product search (MIPS). Check the optimization convention: some backends treat larger inner product as better; others convert it into a distance to minimize or transform it into a score.

### Example of Magnitude Effect

Consider query vector q=(1,0) and three document vectors:

- A=(0.8,0.6), norm equals 1.
- B=(0.6,0.8), norm equals 1.
- C=(2,0), norm equals 2.

Dot products are 0.8, 0.6, and 2, respectively. Using dot product, C ranks first. Cosine similarities are 0.8, 0.6, and 1; C also ranks first due to alignment. However, if C were simply vector A scaled up in magnitude without changing content, dot product would increase with norm while cosine would remain constant.

This shows dot product can reflect magnitude produced by the model. If magnitude carries no meaning for your problem, normalize vectors or choose a different metric per model recommendations.

## 4. Euclidean Distance and Squared L2

Euclidean distance (L2 distance) measures the straight-line distance between two points in vector space:

\[
d_{L2}(q,d)=
\sqrt{\sum_{i=1}^{n}(q_i-d_i)^2}
\]

The value is 0 when two vectors are identical; larger values indicate vectors are farther apart. When ranking by L2 distance, pick results with the lowest distance.

Some backends use squared L2:

\[
d_{L2^2}(q,d)=
\sum_{i=1}^{n}(q_i-d_i)^2
\]

Squared L2 omits the square root. Because square root is monotonically increasing on non-negative inputs, L2 and squared L2 yield identical rankings for the exact same vectors without extra transforms. However, the numeric values differ, so thresholds cannot be shared.

### Relationship with Cosine for Normalized Vectors

For two vectors of norm 1:

\[
\|q-d\|^2
= \|q\|^2+\|d\|^2-2(q\cdot d)
= 2-2\operatorname{cosSim}(q,d)
\]

Therefore, for normalized vectors, L2 distance and cosine similarity produce equivalent rankings: higher cosine means lower L2. If vectors are unnormalized, this relationship no longer holds.

### When Is L2 Suitable?

L2 is suitable when the embedding model or backend was designed and evaluated with Euclidean distance. It is also a standard geometric metric for continuous vector spaces. However, do not assume every model is optimized for L2.

An L2 score is a distance, not a probability. A value of 0.2 does not mean “20% different,” and 2.0 does not mean “twice as irrelevant” in any cross-embedding sense.

## 5. Quick Metric Comparison

| Metric | Quantity | Typical Ranking Direction | Sensitive to Norm? |
|---|---|---|---|
| Cosine similarity | Cosine of angle between vectors | Higher is better | Independent of positive scaling |
| Cosine distance | 1 minus cosine similarity by common definition | Lower is better | Independent of positive scaling |
| Dot product / inner product | Sum of component products | Higher is better if backend returns raw similarity | Yes |
| Euclidean / L2 distance | Geometric distance | Lower is better | Yes |
| Squared L2 | Squared L2 distance | Lower is better | Yes |

Not every backend directly returns the quantity in the first column. An adapter may convert distance to similarity, normalize scores, or return scores under a custom convention. Confirm three things before using a score: which metric is computed, the better/worse direction of the score, and what transformation is applied before the application receives results.

## 6. Why the Same Query Yields Different Scores Across Backends

The same question and document set can yield different scores when switching from one backend to another. Common reasons include:

### Different Metrics

One backend may use cosine while another uses inner product or L2. Metrics may produce identical rankings under specific normalization conditions, yet their scales differ. If vectors are unnormalized, even the rankings can differ.

### Different Score Conventions

One backend may return raw distance while another returns similarity. An adapter may convert distance into a score for API convenience. There is no universal conversion standard.

Illustrative examples of score forms you may encounter:

| Backend Return Type | Interpretation | Better Direction |
|---|---|---|
| Cosine similarity | Cosine similarity value | Higher |
| Cosine distance | Cosine-based distance | Lower |
| Raw L2 distance | Euclidean distance | Lower |
| Squared L2 | Squared distance | Lower |
| Raw inner product | Inner product | Higher |
| Transformed score | A function of similarity or distance | Must read backend documentation |

Never guess score direction from field names like score, distance, or relevance. Check the documentation for the vector store, Spring AI adapter, and version in use.

### Different Vector Normalization

One pipeline may normalize vectors before storage, while another preserves raw norms. The same embedding model with different normalization can noticeably change dot product and L2 scores.

Determine:

- Does the embedding model normalize outputs automatically?
- Does the application normalize vectors before writing?
- Does the backend normalize vectors automatically on insert or search?
- Does the query vector follow the same normalization policy as document vectors?

If only one side normalizes or the policy changes between ingestions, comparisons can become inconsistent.

### Different Embedding Models and Revisions

Vectors from two different models generally live in different representation spaces. Having the same dimension count does not mean sharing the same coordinate system. You cannot take vectors produced by model A and query them with vectors from model B expecting meaningful scores.

Even when the model name stays the same, a provider may update revisions or backend configurations. Store model/provider/revision and an embedding fingerprint in an index manifest.

### Approximate Nearest Neighbor Algorithms

Backends commonly use approximate indexes such as HNSW or IVF to reduce search time. Parameters like candidate count, search breadth, or probe count influence which neighbors are explored. Top-k results can differ from exact search, especially when search settings favor speed.

Approximate search does not necessarily change pairwise distance formulas, yet it can miss the nearest candidate or alter ordering among returned results. Therefore, evaluate Recall@k against exact search on a test set when possible.

### Filters and Hybrid Search Strategies

Metadata filters change the eligible candidate pool. A query filtered by tenant or version can return a different set than an unfiltered query. Hybrid search combining vectors and keywords may use weighted scores, reciprocal rank fusion, or other algorithms; the final score is no longer pure cosine similarity.

Do not directly compare vector-only search scores against hybrid search scores. Evaluate the quality of the overall retrieval strategy on the same query set.

## 7. Scores Are Not Relevance Probabilities

A frequent error is interpreting a score of 0.9 as a 90% probability that the document answers correctly. Vector similarity is not automatically calibrated as a probability.

A score of 0.9 may simply be cosine similarity; it does not prove:

- That the document contains the answer.
- That the answer is fully supported.
- That the document is currently effective.
- That the source is authoritative.
- That the user has access permission.

A threshold can help weed out overly distant results in a specific setup. However, a threshold does not replace an evaluation query set or evidence verification.

### Why Must Thresholds Be Calibrated?

Suppose one cosine setup yields many correct answers with scores in the 0.72–0.84 range. Another backend returns cosine distance, placing the corresponding results in the 0.16–0.28 range. Keeping a 0.75 threshold on the second backend could drop nearly all good results because lower distance means closer.

Even when both backends return similarity, vector normalization, models, or adapters can produce different score distributions. Thresholds must be recalibrated using validation data and the specific backend.

## 8. Interpreting SearchRequest in Spring AI

Spring AI provides the VectorStore abstraction so applications can invoke retrieval through a relatively unified API. A query typically specifies the question, result count, and similarity threshold:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("What is the time limit for requesting a refund?")
    .topK(5)
    .similarityThreshold(0.72)
    .build();

List<Document> matches = vectorStore.similaritySearch(request);
~~~

This snippet illustrates building a query; the exact semantics and how the adapter applies the threshold must be checked against your Spring AI version and chosen vector store. Do not assume a threshold value shares the same scale or behavior across every backend.

When integrating a new backend, verify:

1. Whether the index metric is configured as cosine, dot product, or L2.
2. Whether the backend returns raw distance, raw similarity, or a transformed score.
3. Whether the adapter applies the threshold before or after score transformation.
4. Whether results carry a score on Document or in metadata, and that field's name and meaning.
5. Whether topK is applied before or after metadata filters in the implementation.
6. Whether the backend supports exact search to serve as a baseline.
7. Which approximate search parameters affect recall.

If the application needs a unified score for the UI, build a separate adapter layer with a clearly named field, such as normalizedRelevance, and document the conversion formula. Never overwrite the raw score; retain the raw value, metric, and backend for troubleshooting.

## 9. Can You Normalize Scores for Display?

You can create an internal scale for display or reporting, provided you recognize that transformations do not produce true probabilities unless calibrated on labeled data.

Illustrative transformations:

- Cosine distance d can be converted to cosine similarity via 1-d if the backend uses that exact definition of cosine distance.
- Squared L2 can be converted to L2 via square root.
- Inner product can be kept as similarity if the backend defines larger values as better.
- A function such as 1/(1+d) can map non-negative distances into (0,1], though it does not make the score a probability.

Only transform when you know the exact raw value definition. Do not apply one shared formula across all backends or metrics.

If you want to interpret a score as the probability that a document is relevant, you need a labeled dataset and a dedicated calibration step, such as isotonic regression or logistic calibration. Calibration must be verified on held-out data and may need to be performed separately per query type or document group.

## 10. Fair Comparison Workflow Between Two Backends

To tell which backend retrieves better, keep all other variables as identical as possible. If you simultaneously change the embedding model, chunking, metric, and vector store, you cannot isolate what caused improvements or regressions.

An empirical workflow:

1. Fix the corpus and record the corpus version.
2. Use the same parser, normalizer, and splitter to produce identical chunk contents.
3. Write identical source IDs, chunk IDs, and metadata.
4. Use the same embedding model/revision and the same vector normalization policy if supported by the backends.
5. Create indexes with explicitly specified metrics.
6. Use the same validation question set and identical permission/filter scopes.
7. Run with a large enough top-k to compare candidate pools.
8. Record raw score, score direction, metric, backend, and search parameters.
9. Evaluate retrieval against evidence labels rather than ranking backends by average raw score.
10. Calibrate thresholds separately per backend on the validation set.
11. Re-run on a test set not used for threshold tuning.
12. Also measure latency, throughput, cost, and stability as data grows.

### Result Recording Table

| Field | Example |
|---|---|
| backend | Backend A |
| indexVersion | policies-v4 |
| embeddingModel | model-name@revision |
| dimensions | 1024 |
| metric | cosine |
| vectorNormalization | unit-norm |
| rawScoreType | cosine similarity |
| scoreDirection | higher-is-better |
| topK | 10 |
| searchParameters | specific ANN parameters |
| metadataFilter | tenant and version |
| latencyMs | retrieval duration |
| recallAtK | proportion of evidence found |
| precisionAtK | proportion of relevant results |
| threshold | calibrated threshold |

For Backend B, keep the same corpus, model, chunking, and questions while recording B's metric, score type, and parameters. Only compare raw scores directly when both systems are proven to use the same definition, the same vectors, and the same normalization.

## 11. Evaluating with Recall@k, Precision@k, and Rank

A geometric metric does not indicate whether results are actually relevant to real questions. You need a query set labeled with supporting documents or chunks.

**Recall@k** measures the proportion of relevant evidence found in the top k results. If a question needs two documents and only one appears in top-k, document-level recall is 1/2.

**Precision@k** measures the proportion of top-k results labeled relevant. If top-5 contains three relevant results, precision@5 is 3/5.

**MRR** evaluates the rank of the first relevant result. If the first relevant result is at rank two, reciprocal rank is 1/2.

**nDCG** evaluates ranking quality when graded relevance levels exist, such as highly relevant, partially relevant, and irrelevant.

In addition to these metrics, track:

- Rate of questions missing evidence even though the corpus holds an answer.
- Rate of unanswerable queries still receiving seemingly relevant segments.
- Citation accuracy after the LLM generates an answer.
- Rate of duplicate sources or duplicate chunks.
- p50/p95 latency and cost per query.

A backend with higher raw scores does not necessarily have better Recall@k or Precision@k. If a backend produces high scores yet ranks poorly or frequently returns off-topic chunks, retrieval quality remains low.

## 12. Threshold, top-k, and Abstention Policy

top-k defines the maximum number of candidates to fetch. Threshold limits acceptable scores under the backend's convention. These two parameters work together:

- Too low a top-k can miss required evidence.
- Too high a top-k can introduce noisy chunks into context.
- Too strict a threshold can discard valid evidence.
- Too loose a threshold can keep many irrelevant results.

Do not set thresholds from a few demo questions. Use a validation set containing direct answers, multi-document questions, paraphrases, ambiguous queries, and out-of-corpus questions.

Thresholds can reflect business goals. If missing evidence is costly, prioritize recall and let downstream steps evaluate evidence. If context is tightly constrained, favor precision. In either case, establish an abstention policy: when strong enough evidence is lacking, the application explicitly states that no suitable information was found instead of forcing the LLM to answer.

Thresholds must not act as an access-control layer. Access permissions must be enforced via server-side filters/authorization before content enters the context. Results with low or high scores alike must obey the same access policy.

## 13. Impact of Approximate Search and Metadata Filters

Vector databases commonly use approximate nearest neighbor (ANN) algorithms to cut query latency. HNSW, IVF, and similar configurations have parameters affecting speed, memory, and accuracy in finding true nearest neighbors.

When comparing:

- Use exact search if the backend supports it to establish a baseline.
- If using ANN, record search and index-build parameters.
- Increase search breadth or probes to inspect the recall/latency trade-off.
- Re-run the same query set multiple times if the backend is non-deterministic or updates indexes dynamically.
- Measure results under identical filter conditions.

Metadata filters are vital for data partitioned by tenant, permissions, version, or document type. Verify whether the backend applies filters before or after candidate generation, as execution strategy can alter eligible result counts and recall. Even when filters shrink the result set, they must never weaken authorization rules.

Hybrid retrieval combining vector search and keywords can improve queries containing product codes, clause numbers, API names, or exact strings. However, hybrid scores may be weighted sums, normalized scores, or fused ranks. Do not interpret them as pure cosine scores.

## 14. Common Issues and How to Investigate

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Old threshold drops nearly all results after switching backends | Different score direction or scale | Verify metric and raw score |
| High score yet irrelevant content | Treating score as probability or unsuitable embedding model | Inspect chunk content and evaluate with labels |
| Same model gives different rankings after changing metric | Unnormalized vectors or different metric | Check norms and formula |
| Backend returns scores greater than 1 | Dot product or custom unbounded score | Read score definition; do not force into percentages |
| Larger L2 score mistakenly treated as better | Confusing distance with similarity | Verify ranking direction |
| Results change after index rebuild | ANN parameters, insert order, or index version changed | Record manifest and search parameters |
| Hybrid score cannot be compared to vector score | Different fusion mechanism | Evaluate full pipeline on same query set |
| Results missing tenant documents | Incorrect filter or candidate search | Inspect filter and authorization |
| Raw scores stable while answer quality drops | Chunking, prompt, or context assembly changed | Compare retrieved chunks and actual context |

When a query produces a wrong answer, log the query, embedding model/revision, metric, raw score, score direction, top-k, threshold, filters, and returned content. Then check whether each chunk actually contains supporting evidence. Never look solely at a single aggregate metric.

## 15. Lab Exercise: Comparing Cosine and L2 on the Same Corpus

Use a small corpus containing passages about refunds, shipping, and warranties. Build a set of answerable questions labeled with relevant docId/chunkId values.

1. Fix the corpus version, parser, chunking, and embedding model.
2. Generate embeddings for all chunks and save vector norms for verification.
3. Build a test index using cosine similarity.
4. Record top-k, raw score, score direction, and latency for each query.
5. Build another index using L2 distance, reusing the exact same vectors if the backend permits.
6. Compare rankings along with Recall@k and Precision@k.
7. Normalize vectors to unit norm (norm 1) and repeat the experiment to verify the relationship between cosine and L2.
8. If the backend uses ANN, also run exact search or an ANN setting with higher search breadth as a reference.
9. Select separate thresholds for each metric using the validation set.
10. Run the held-out test set not used during threshold calibration.
11. Test out-of-scope questions to verify the abstention rule.
12. Record results, index configuration, and fingerprints in a manifest.

The expected outcome is not that all scores match numerically. Learners should be able to explain why scores and rankings change, identify which metric suits the embedding model, and justify the choice via retrieval quality on a labeled question set.

## 16. Pre-Release Retrieval Configuration Checklist

- [ ] Verified the exact metric used by the vector index.
- [ ] Confirmed whether the backend returns distance, similarity, or a transformed score.
- [ ] Documented score direction: higher-is-better or lower-is-better.
- [ ] Verified vector normalization for both queries and documents.
- [ ] Confirmed embedding model, revision, and dimensions match the index.
- [ ] Avoided mixing vectors from incompatible embedding spaces.
- [ ] Calibrated thresholds separately per backend and metric.
- [ ] Evaluated top-k and threshold on a validation set.
- [ ] Used a separate held-out test set after selecting the configuration.
- [ ] Compared Recall@k, Precision@k, MRR/nDCG, and citation accuracy.
- [ ] Recorded ANN parameters, filters, and hybrid retrieval settings if used.
- [ ] Enforced authorization and tenant filters independently of scores.
- [ ] Implemented an abstention policy when strong evidence is absent.
- [ ] Saved backend, metric, model, normalization, and search parameters in a manifest.
- [ ] Included raw scores and necessary metadata in logs without exposing sensitive data.

Scores across backends can only be interpreted accurately when you know the metric, vector normalization, and result-reporting conventions. With SPRING_AI_RAG, use raw scores for diagnostics, labeled query sets for quality evaluation, and per-configuration threshold calibration. This approach lets you select backends on retrieval evidence while preserving explainability and reproducibility.
