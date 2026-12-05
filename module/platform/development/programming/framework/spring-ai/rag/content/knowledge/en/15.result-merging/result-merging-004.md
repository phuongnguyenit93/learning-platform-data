# Preserving Original Scores and the Cross-Scale Comparison Problem

When a RAG application combines multiple retrieval sources, each source can return a different type of score. Vector search may return similarity or distance; keyword search may return BM25; a reranker may return a model-computed relevance score. These numbers are not automatically on the same scale. For example, a BM25 score of `12.4` does not mean a document is more relevant than a vector result with similarity `0.82`.

To merge results properly, the application must preserve the original score alongside its source and calculation method, determine each score's better direction, and then choose an appropriate merging method. You can normalize scores per source or use rankings such as Reciprocal Rank Fusion (RRF). The post-merge score must be stored separately from the original score so results can be explained, inspected, and tuned.

In Spring AI, `Document` has an optional relevance score field. `Document.getScore()` can return `null` if unset; `Document.Builder.score(Double)` assigns the score. The Javadoc states that a higher score generally indicates higher relevance or similarity. However, scores provided by individual adapters or custom retrievers still need to be interpreted according to the source's contract. Never infer the underlying metric solely from a bare number in `Document`.

## 1. Distinguishing Raw Score, Distance, Rank, and Fused Score

Before merging results, distinguish these concepts:

| Value | Meaning | Example |
|---|---|---|
| Raw score | Original score returned by the retrieval source | BM25 `12.4`, cosine similarity `0.82` |
| Distance | Distance between query vector and document vector; usually lower is better | Cosine distance `0.18`, Euclidean distance `2.7` |
| Rank | Position of the document in a source's sorted list | `1` is the top result |
| Normalized score | Score transformed according to a rule for a source or evaluation set | Min-max `0.91` |
| Fused score | Score computed after combining multiple sources | RRF `0.032` or weighted score `0.87` |

A single document can have multiple raw scores at once: vector similarity, BM25, and a reranker score. Do not write all of them into the same `score` field, as that loses provenance and makes it unclear which value is driving ranking.

Store at least the following information for each result:

- `source`: retrieval source, such as `vector`, `keyword`, or `reranker`.
- `metric`: metric name, such as `cosine_similarity`, `cosine_distance`, or `bm25`.
- `raw_score`: original score before normalization.
- `score_direction`: `HIGHER_IS_BETTER` or `LOWER_IS_BETTER`.
- `rank`: rank within the source's list.
- `normalized_score` or `fused_score`: present only when computed by the application under a defined rule.

Keeping these values allows operators to explain why a document ranked highly, reproduce the merge, and change algorithms without re-fetching source data.

## 2. Why Scores from Multiple Sources Cannot Be Compared Directly

Each algorithm produces scores with different scales and distributions:

| Source | Common Score Type | Better Direction | Merging Issue |
|---|---|---|---|
| Vector search | Cosine similarity | Higher | Scale depends on model, metric, and adapter |
| Vector search | Cosine/Euclidean distance | Lower | Opposite direction to similarity; ranges differ |
| Keyword search | BM25 or variants | Higher | Unbounded outside `[0,1]`; distribution depends on corpus and query |
| Reranker | Relevance logit or probability | Usually higher | Logits may not be calibrated probabilities |
| Business rule | Custom priority score | Rule-dependent | May be a classification score rather than semantic relevance |

For example, a retrieval pass might return:

| Document | Cosine similarity | BM25 |
|---|---:|---:|
| A | 0.86 | 3.1 |
| B | 0.78 | 11.7 |
| C | 0.73 | 5.4 |

If sorted together by raw score, the larger BM25 values overwhelm the vector scores. That ordering reflects arithmetic units rather than which document is actually more suitable. Conversely, prioritizing only vector scores can lose exact keyword, error-code, or API-name match signals.

Even when two sources both return scores in `[0,1]`, they are not necessarily comparable. One source might cluster scores around `0.8–0.9`, while another clusters around `0.2–0.4`; the number `0.8` does not necessarily carry the same meaning in terms of relevance probability.

## 3. Determine Score Direction Before Normalizing

First, know whether higher or lower scores are better. Inverting the direction mistakenly pushes poor documents to the top.

Examples:

- For cosine similarity, larger values typically indicate closer vectors.
- For cosine distance or Euclidean distance, smaller values indicate shorter distances.
- For BM25, larger values typically indicate stronger keyword matching.
- For a reranker, read the model contract to know whether the score is a logit, a probability, or another relevance measure.

Do not apply a single universal conversion across all distance types. The formula `similarity = 1 - distance` is only valid when the metric and adapter define distance over an appropriate domain. For example, some Spring AI vector store adapters normalize certain results into a relevance score, while other adapters may additionally store distance in metadata. Check the documentation for your specific implementation.

In Spring AI 2.1.0, `SearchRequest.similarityThreshold` is defined in `[0,1]`, and vector store documentation describes higher thresholds as corresponding to higher similarity. This is a threshold for vector queries under Spring AI's abstraction; do not apply a value like `0.7` directly to raw BM25 or an unconverted distance.

## 4. Preserving Original Scores in Spring AI Document

`Document` provides `getScore()` and `Document.Builder.score(Double)`. The score may be absent, so always handle `null`. When adding metadata or transforming a `Document`, preserve the score if it remains meaningful.

Example creating a document with a score:

```java
Document result = Document.builder()
    .id("chunk-17")
    .text("Readiness probe must succeed before receiving traffic.")
    .metadata("source_id", "deployment-guide")
    .metadata("retrieval_source", "vector")
    .score(0.86)
    .build();
```

Example adding metadata while preserving the ID, content, and score from the retrieved document:

```java
Document enriched = retrievedDocument.mutate()
    .metadata("retrieval_source", "vector")
    .score(retrievedDocument.getScore())
    .build();
```

`mutate()` creates a builder from the current document for selective updates. Calling `.score(...)` explicitly makes it clear to readers that the score is being preserved. If the original score is a lower-is-better distance, do not put the raw distance into `Document.score` and treat it as a relevance score; store the distance in a separate structure or a clearly named metadata field.

### Using an Intermediate Structure to Retain Multiple Scores

When a document comes from multiple sources, `Document.score` holds only a single score field. To avoid losing each source's original score, use an intermediate structure:

```java
enum ScoreDirection {
    HIGHER_IS_BETTER,
    LOWER_IS_BETTER
}

record ScoredCandidate(
    Document document,
    String source,
    String metric,
    Double rawScore,
    ScoreDirection direction,
    int rank
) {}
```

Keep `ScoredCandidate` during merging so each source retains its own score, metric, and rank. After computing a fused score, the application can create a new `Document` via `document.mutate().score(fusedScore).build()` if the fused score is defined with higher-is-better direction. Original scores remain in the intermediate structure or audit record.

If you need to store a few source scores in `Document` metadata, use distinct names such as `vector_raw_score`, `bm25_raw_score`, and `reranker_raw_score` with simple numeric types supported by the vector store. For many dynamic sources or full provenance tracking, an intermediate structure is cleaner than inventing arbitrary metadata keys.

## 5. Normalizing Scores with Min-Max

Min-max scales a source's scores into `[0,1]` based on the minimum and maximum values within that source's own candidate set.

For scores where higher is better:

\[
s_{norm} = \frac{s - s_{min}}{s_{max} - s_{min}}
\]

For distances where lower is better, invert first or use the equivalent formula:

\[
s_{norm} = \frac{d_{max} - d}{d_{max} - d_{min}}
\]

Example normalizing BM25 in a query with three candidates `3.1`, `11.7`, and `5.4`:

| Document | Raw BM25 | Min-max BM25 |
|---|---:|---:|
| A | 3.1 | 0.00 |
| B | 11.7 | 1.00 |
| C | 5.4 | 0.27 |

If vector similarities are `0.86`, `0.78`, and `0.73` respectively, the min-max vector scores are:

| Document | Cosine similarity | Min-max vector |
|---|---:|---:|
| A | 0.86 | 1.00 |
| B | 0.78 | 0.38 |
| C | 0.73 | 0.00 |

After normalization, scores can be combined with weights if the weights have been evaluated:

\[
s_{fused} = w_v s_{vector} + w_k s_{keyword},
\quad w_v + w_k = 1
\]

If both weights are `0.5`, the illustrative fused scores are A `0.50`, B roughly `0.69`, and C roughly `0.14`; B takes the top spot due to its strong keyword signal, while A is still retained thanks to vector similarity. This is purely a calculation example, not a default weight set for every application.

### Limitations of Min-Max

- A single outlier can stretch the score range and compress the remaining candidates together.
- If all scores are equal, the denominator is 0; define a uniform neutral value for the group or drop that signal from the merge pass.
- Normalized scores depend on each query's candidate set; `0.8` in one query is not necessarily equivalent to `0.8` in another.
- When the candidate pool changes, min/max shifts and rankings can change even when a document's own score does not.
- If a document does not appear in a source, do not assume its raw score is `0` and normalize it as a real result. Explicitly specify that the source does not contribute, or define how weights are redistributed across sources that returned results.

Therefore, Min-Max is suited for combining candidate lists within a single query when the candidate pool is controlled. It does not produce relevance probabilities comparable across queries.

## 6. Other Normalization and Calibration Methods

Min-Max is not the only option. Depending on data characteristics, consider:

| Method | Approach | Caveats |
|---|---|---|
| Z-score | Subtract the source mean and divide by standard deviation | Can be negative; sensitive to distribution and small candidate counts |
| Percentile | Convert score to percentile within the source's list | Preserves relative position, loses score magnitude gaps |
| Rank normalization | Convert rank to a score, e.g., `1/rank` | Ignores the magnitude of differences between scores |
| Logistic/sigmoid | Map scores through a chosen or learned function | Parameters must be calibrated; an arbitrary sigmoid does not calibrate |
| Learned calibration | Learn a score-to-probability/relevance mapping on labeled data | Requires representative evaluation data and drift monitoring |

If the goal is solely merging rankings, rank fusion is usually simpler than trying to force all raw scores onto a common scale. If a meaningful threshold such as "relevance probability of at least 0.8" is required, calibration on labeled data is necessary; it cannot be inferred from min-max or an arbitrary sigmoid alone.

## 7. Rank-Based Merging with Reciprocal Rank Fusion

Reciprocal Rank Fusion (RRF) does not compare raw scores. It sums contributions based on a document's rank in each list:

\[
RRF(d) = \sum_{i=1}^{m} \frac{1}{k + rank_i(d)}
\]

Where:

- `d` is the document to rank.
- `m` is the number of retrieval sources.
- `rank_i(d)` is the 1-based rank of the document in source `i`.
- `k` is a constant that dampens differences between top and lower positions; choose via evaluation.

If a document is absent from a list, that source contributes nothing to the document from that list. Documents ranked highly across multiple sources accumulate more contributions.

Example:

| Document | Vector rank | Keyword rank |
|---|---:|---:|
| A | 1 | 3 |
| B | 2 | 1 |
| C | 3 | 4 |
| D | 4 | 2 |

With `k = 60`, RRF yields approximately:

| Document | RRF |
|---|---:|
| B | 0.03252 |
| A | 0.03227 |
| D | 0.03175 |
| C | 0.03150 |

B ranks first because it performs well in both vector and keyword search. The RRF score is a fused ranking score; it is not the probability that the document answers the question correctly.

Weighted RRF can be used when one source is more reliable in a specific domain:

\[
WRRF(d) = \sum_{i=1}^{m} \frac{w_i}{k + rank_i(d)}
\]

Weights must be chosen based on an evaluation dataset rather than guesswork. If a source frequently produces errors or stale data, fix source quality before increasing its weight.

## 8. Preserving Ranks and Scores Through the Merge Step

A merging pipeline should preserve both the original lists and the final result:

```mermaid
flowchart TD
    A[Query] --> B[Vector retriever]
    A --> C[Keyword retriever]
    B --> D[Preserve raw score, metric, direction, rank]
    C --> E[Preserve raw score, metric, direction, rank]
    D --> F[Normalization or rank fusion]
    E --> F
    F --> G[Deduplication and tie-breaking]
    G --> H[Assign fused score]
    H --> I[Merged Document list]
```

Do not overwrite raw scores immediately upon receiving results. Create candidate records holding the original score, then compute `normalizedScore` or `fusedScore` as separate fields. After ranking, you can transfer the fused score into `Document.score` so downstream steps use a single consistent value.

Illustrative Java skeleton:

```java
record RankedHit(
    Document document,
    String source,
    String metric,
    Double rawScore,
    ScoreDirection direction,
    int rank
) {}

record FusedHit(
    Document document,
    double fusedScore,
    Map<String, Double> sourceScores
) {}

List<FusedHit> fused = rankFusion.merge(vectorHits, keywordHits);

List<Document> results = fused.stream()
    .map(hit -> hit.document().mutate()
        .score(hit.fusedScore())
        .metadata("fusion_method", "rrf")
        .build())
    .toList();
```

`rankFusion.merge` is application logic. `sourceScores` can be saved in logs/traces or a separate evaluation store; there is no need to stuff the entire map into vector store metadata. If metadata must remain on `Document`, keep only simple fields with clear conventions. Original scores should still be preserved in `RankedHit` or audit records before building the final list.

When merging the same chunk from multiple sources, the deduplication key should be based on a stable ID plus source version. Do not merge two documents with identical text belonging to different tenants, permissions, or versions. If two sources return the same chunk but one has richer provenance metadata, pick the richer one or merge metadata under tested rules.

## 9. Tie-Breaking and Missing Scores

Not every source returns a score. A source may return only an ordered list, or an adapter may return `Document.getScore() == null`. Define how to handle this instead of arbitrarily assigning `0.0`.

- If a source only provides ranks, use rank fusion; do not fabricate synthetic raw scores.
- If a result lacks a score but has a reliable rank, its rank can still be used.
- If neither score nor rank is available, define a default ordering or exclude results according to the source contract.
- Do not treat `null` as equivalent to the lowest score without an explicit policy.
- When fused scores tie, use deterministic tie-breakers such as best rank, predefined source priority, and then `Document.id`.

A collection's iteration order is not a reliable tie-breaker if the provider does not guarantee ordering. Deterministic sorting makes results reproducible, reduces run-to-run jitter, and simplifies debugging.

## 10. Thresholds Must Be Applied on the Right Scale

Filtering thresholds are often used to drop weak results before merging. However, each source needs its own threshold if raw scores use different metrics or distributions.

Examples:

- A vector adapter has similarity scores in `[0,1]` and uses `SearchRequest.similarityThreshold` per the Spring AI contract.
- A keyword retriever uses BM25; the BM25 threshold must be evaluated against the corpus and search algorithm.
- A reranker outputs logits; do not treat a logit of `0.7` as a 70% probability without calibration.
- Lower-is-better distances require a distance threshold in the matching metric, not a similarity threshold applied directly.

Filtering too early can drop a document from one source before another source can reinforce it. You can fetch a sufficiently wide candidate pool, merge, and then apply an evaluated fused-score threshold. For security requirements or document status, mandatory metadata filters must still run inside the query itself; never defer access control until after merging.

## 11. Evaluating Merging Strategies

No single method is always best. Compare merging approaches on the same evaluation question set with ground-truth evidence.

| Method | When to Try | Risks to Monitor |
|---|---|---|
| Choose one primary source | That source is already strong and stable | Missing complementary signals from other sources |
| Min-Max + weighted sum | Score distributions are stable enough to normalize | Sensitivity to outliers and candidate pool size |
| Z-score/percentile | Want relative position comparison per source | Small samples or shifting distributions cause score swings |
| RRF | Sources have incompatible scales but reliable ranks | Ignores score gaps and may weight sources equally by default |
| Learned calibration/fusion | Sufficient labeled relevance data exists | Requires data maintenance, overfitting checks, and drift monitoring |

Metrics to track include Recall@k, Precision@k, MRR, and nDCG@k. For questions requiring multiple evidence passages, add Evidence Recall@k. Measure individual source quality, post-fusion results, and final answers separately to see where gains come from.

Evaluate by query slice: semantic questions, exact error codes or identifiers, multilingual questions, multi-step questions, and unanswerable questions. A method may improve the average while severely degrading an important slice.

## 12. Score Observability and Tracing

To explain a result, traces should capture:

- Query ID and retrieval configuration version.
- Which sources ran and which failed or timed out.
- Candidate ID, raw score, metric, score direction, and rank per source.
- Normalization or fusion rule, weights, and parameter version.
- Fused score, final rank, and tie-break reason if any.
- Which documents actually entered the context after token budgeting.

Do not log full sensitive document contents or questions. Use IDs, masked metadata, and scores for diagnostics. If storing data for offline evaluation, use an access-controlled store with explicit retention limits.

Do not use a generic metadata key like `score` to mix business distance, BM25 score, and vector score. With PgVector in current Spring AI versions, `distance` can be technical metadata used by the adapter; if source documents already have a field of the same name, avoid conflicts and use `Document.getScore()` for relevance scores per the provided API.

## 13. Common Pitfalls

| Symptom | Cause | Remedy |
|---|---|---|
| BM25 results always rank above vector | Sorting cross-scale raw scores directly | Normalize per source or use RRF |
| Farthest document ranks first | Confused distance direction with similarity | Declare `score_direction` and invert properly |
| Scores fluctuate wildly across queries | Using per-pool min-max and comparing across queries | Do not treat per-query normalized scores as global probabilities |
| Many tied scores | Rounding scores too early or source lacks granularity | Keep original precision and use deterministic tie-breaking |
| Score lost after adding metadata | Creating a new `Document` without copying the score | Use `mutate()` or pass score explicitly |
| `null` score treated as 0 | Unhandled missing scores | Use rank if available or define an explicit fallback |
| RRF favors noisy sources | Poor weights and candidate depth | Evaluate by query slice, tune weights, and cap candidates |
| Threshold drops good documents | Sharing one threshold across different metrics | Set per-source thresholds or apply after calibrated fusion |
| Fused score interpreted as probability | Confusing fusion score with calibration | Name clearly and interpret only as rank/fusion score |

## 14. Implementation Workflow

When building result merging, start by documenting each retriever's score contract: source, metric, better direction, range, and missing-score handling. Capture raw scores and ranks as soon as results arrive. Next, pick an appropriate strategy: RRF when only ranks are reliable; normalization and weighted sum when score distributions can be controlled; learned fusion when sufficient labeled relevance data exists.

Then deduplicate by ID and version, apply deterministic tie-breaking, and attach the fused score to the final results if downstream steps need it. Evaluate retrieval on a benchmark question set and inspect the final context after token budgeting. Record fusion parameters so any specific result can be reproduced.

Preserving original scores retains evidence of how each source evaluated a document. Normalization or fusion should only add a perspective for ranking; it must never erase the original metric or turn an uncalibrated number into a trusted probability.

## References

- [Spring AI 2.1.0 — Vector Databases and SearchRequest](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI 2.1.0 — Document API](https://docs.spring.io/spring-ai/docs/2.1.0-SNAPSHOT/api/org/springframework/ai/document/Document.html)
- [Spring AI 2.1.0 — Document.Builder API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/document/Document.Builder.html)
- [Spring AI — Vector Store Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
