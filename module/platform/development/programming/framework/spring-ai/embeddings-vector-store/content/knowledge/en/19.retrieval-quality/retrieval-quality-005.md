# Tuning topK and Similarity Threshold Using Evaluation Data

A vector query typically returns a list of documents ranked by similarity. Two parameters directly control this list: `topK`—the maximum number of results to fetch—and `similarityThreshold`—the minimum similarity score required to retain a result. Choosing `topK` too small risks missing evidence; choosing it too large introduces noisy passages into the context and increases token cost. Setting the threshold too low admits irrelevant results; setting it too high causes under-retrieval or empty result sets.

With **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, these two parameters should not be chosen by intuition or copied from a popular default. You need a representative query set, relevance judgments, evaluation metrics, and experiments across multiple configurations. Then select a configuration that balances coverage, precision, ranking quality, latency, and context budget according to your application's goals.

## 1. Roles of topK and similarity threshold

`topK` specifies the maximum number of documents requested from the vector store for a query. If `topK = 5`, the system considers at most the top five results by similarity rank. The actual returned count can be fewer due to metadata filters, thresholds, or insufficient matching points in the collection.

`similarityThreshold` is the minimum similarity score cutoff. In Spring AI 2.1.x, `SearchRequest.Builder.similarityThreshold(double)` accepts values from `0.0` to `1.0`; only documents with a score greater than or equal to the threshold are kept. `0.0` disables threshold filtering and accepts all scores; `1.0` requires an exact match under the score semantics. `SearchRequest` defaults to `topK = 4` and threshold `0.0`.

The two parameters address two different questions:

| Parameter | Question | Impact |
|---|---|---|
| `topK` | How many top results should be considered? | Controls candidate list width and maximum context volume |
| `similarityThreshold` | Is a result close enough to accept? | Filters out documents scoring below the cutoff |

`topK` does not guarantee every returned result is relevant. Likewise, `similarityThreshold` cannot recover relevant documents falling outside `topK`. Both parameters must therefore be tuned together on the same evaluation set.

## 2. Understanding scores before setting a threshold

Spring AI exposes a document's relevance score via `Document.getScore()`, which returns a `Double` that may be null if the store does not supply scores. In implementations that normalize scores, larger values indicate closer matches to the query. For example, PgVector in Spring AI 2.1 converts distance to score using `1.0 - distance`.

Do not interpret a score as the probability that a document is right or that an answer is correct. Scores depend on the embedding model, distance metric, backend normalization, and vector store implementation. A score of `0.78` on one backend/model is not necessarily equivalent to `0.78` on another. Whenever you change embedding models, dimensions, distance metrics, or vector stores, re-evaluate the threshold.

In Spring AI 2.1.x, the `SearchRequest` threshold is applied as a client-side post-processing step per the API documentation. That means the store retrieves candidates up to `topK`, and then the threshold discards entries that fall short. If `topK = 5` and only two documents pass the threshold, the request returns two results; it does not automatically issue another query to backfill five slots. Thresholding also does not replace backend-enforced metadata filters.

## 3. Building an evaluation dataset

An evaluation set consists of queries representing how real users search, paired with labels indicating which documents are relevant to each query. This is often called a *golden set* or *test collection*.

Each query should include:

- Original query text, never edited to suit the retriever.
- Required business context such as tenant, access permissions, or metadata filters.
- List of relevant documents/chunks.
- Degree of relevance per document if using graded relevance.
- Query category for segmented analysis, such as FAQ, procedures, policies, multi-step questions, or questions with no answer in the corpus.

Example evaluation dataset in JSONL format:

```json
{"queryId":"q-001","query":"How far in advance must employees submit a leave request?","tenantId":"acme","relevant":{"leave-policy-chunk-03":3,"leave-faq-chunk-02":2,"manager-guide-chunk-11":1}}
{"queryId":"q-002","query":"Who approves customer data access requests?","tenantId":"acme","relevant":{"data-access-policy-07":3,"security-roles-04":2}}
{"queryId":"q-003","query":"Does the company subsidize private yacht rentals?","tenantId":"acme","relevant":{}}
```

You can use a 0–3 relevance scale:

| Label | Meaning |
|---:|---|
| 0 | Not relevant or wrong content |
| 1 | Weakly relevant, provides secondary background |
| 2 | Clearly relevant, supports answering part of the query |
| 3 | Highly relevant, directly contains the required evidence |

The third query is an example of a *no-answer query*: the corpus currently holds no supporting evidence. This query type is essential when tuning thresholds because the retriever must be able to return fewer or zero results rather than always picking the nearest document even when it is irrelevant.

## 4. Choosing representative queries and preventing leakage

The evaluation set should reflect production workload diversity:

- Short and long questions, synonyms, abbreviations, or typos.
- Single-fact questions and questions requiring synthesis across multiple passages.
- Questions about current, legacy, expired, or multi-versioned documents.
- Queries with metadata filters such as tenant, document type, status, or time range.
- Queries with scarce evidence and queries with many relevant pieces of evidence.
- Queries with no answer in the corpus.

Do not collect only queries the current system answers well. Evaluating only on easy queries yields inflated metrics that miss difficult cases. You can draw queries from anonymized logs, support tickets, business test suites, and expert-authored scenarios.

Split the dataset into partitions:

| Split | Purpose | Usage |
|---|---|---|
| Development/tuning | Test multiple `topK` and threshold configurations | Used to locate promising parameter regions |
| Validation | Pick the final configuration and verify stability | Not used for iterative per-query tweaking |
| Test holdout | Estimate final performance | Opened only after locking configuration |

If queries or documents from the same scenario appear in both tuning and test splits, metrics can become overly optimistic. When possible, split by time, document group, or business domain to reduce information leakage.

## 5. Creating reliable relevance judgments

Relevance judgments (qrels) are the ground truth used to compare retrieval outputs against what users actually need. Labels should be assigned by domain-knowledgeable reviewers based on document content, not on scores from the retriever being evaluated.

Recommended workflow:

1. Define an independent query set.
2. Gather candidate documents from multiple sources: lexical search, broad-`topK` vector search, expert-nominated documents, and current production outputs.
3. Hide ranking/score details from the system under evaluation while annotators review content.
4. Assign relevance grades using a consistent rubric.
5. Have two independent annotators label a subset of data and adjudicate disagreements.
6. Version qrels alongside the corpus snapshot and labeling rules.

If qrels omit relevant documents, Recall@k will be underestimated or rankings misjudged. Therefore, when a new configuration surfaces relevant documents missing from qrels, review and update labels through an independent review process instead of automatically assuming new outputs are right.

## 6. Metrics to use

No single metric captures full retrieval quality. Combine accuracy, coverage, and ranking metrics.

### Precision@k

Precision@k measures the fraction of relevant results in the first k positions:

\[
Precision@k = \frac{|R_k \cap Rel|}{k}
\]

Where `R_k` is the top-k result set and `Rel` is the set of documents labeled relevant. High precision means low noise in the list. Under a fixed-k convention, if thresholding returns only two results when k = 5, the three empty slots count as non-relevant; apply one consistent convention across all configuration comparisons.

### Recall@k

Recall@k measures the fraction of relevant documents found within the top-k:

\[
Recall@k = \frac{|R_k \cap Rel|}{|Rel|}
\]

High recall means the retriever misses little known evidence. This metric is crucial when answers require multiple sources or passages for completeness.

### HitRate@k

HitRate@k measures the proportion of queries with at least one relevant result in the top-k:

\[
HitRate@k = \frac{1}{|Q|}\sum_{q \in Q} \mathbb{1}[R_{q,k} \cap Rel_q \neq \emptyset]
\]

This metric is useful when you only need to know whether each question found at least one piece of evidence.

### Mean Reciprocal Rank (MRR)

MRR evaluates the position of the first relevant result:

\[
MRR = \frac{1}{|Q|}\sum_{q \in Q}\frac{1}{rank_q}
\]

`rank_q` is the position of the first relevant document; if none is found, the query's reciprocal rank is 0. High MRR means users typically encounter a useful result early.

For queries with no relevant documents (`|Rel| = 0`), Recall@k is undefined because the denominator is 0. MRR is conventionally 0 when no relevant result exists, yet the no-answer group must still be reported separately since its goal is proper refusal rather than finding a document. Never set Recall = 1 or silently drop these queries. Measure false-positive rate, true empty-result rate, and system abstention rate separately on the no-answer group.

### nDCG@k

nDCG@k evaluates ranking when documents carry varying degrees of relevance. A highly useful document near the top earns more credit than a partially relevant one or one near the bottom.

\[
DCG@k = \sum_{i=1}^{k}\frac{2^{rel_i}-1}{\log_2(i+1)}
\]

\[
nDCG@k = \frac{DCG@k}{IDCG@k}
\]

`rel_i` is the relevance grade of the result at rank i; `IDCG@k` is the ideal DCG obtained by sorting documents by their best possible grades. nDCG lies between 0 and 1; closer to 1 indicates ranking closer to ideal.

## 7. Worked example computing metrics

Suppose a query has four relevant documents with relevance grades:

| Document | Relevance |
|---|---:|
| `doc-A` | 3 |
| `doc-B` | 2 |
| `doc-C` | 1 |
| `doc-D` | 1 |

The retriever returns the following top-5 order:

| Rank | Document | Relevance |
|---:|---|---:|
| 1 | `doc-X` | 0 |
| 2 | `doc-A` | 3 |
| 3 | `doc-Y` | 0 |
| 4 | `doc-B` | 2 |
| 5 | `doc-Z` | 0 |

Results:

- `Precision@5 = 2/5 = 0.40`.
- `Recall@5 = 2/4 = 0.50`.
- `HitRate@5 = 1` because at least one relevant document appeared.
- `MRR = 1/2 = 0.50` because the first relevant document is at rank 2.
- `DCG@5 = 7/log2(3) + 3/log2(5) ≈ 5.71`; `IDCG@5 = 7 + 3/log2(3) + 1/log2(4) + 1/log2(5) ≈ 9.82`, hence `nDCG@5 ≈ 0.58`.

This example shows a query can have strong HitRate while Precision and Recall remain low. Reporting only “a result was found” is insufficient to assess list quality.

## 8. Finding the right topK range

Setting `topK` too low can cut off relevant documents before thresholding even runs. Setting `topK` too high increases candidates to process, prompt token count, and risk of duplicate or noisy context passages.

Test a range suited to your context budget and workload, for example:

```text
topK ∈ {2, 3, 5, 8, 10, 15, 20}
```

This is an illustrative sweep range, not a fixed recommendation. For each value, measure at least:

- Recall@k and HitRate@k for coverage.
- Precision@k and nDCG@k for quality and ranking.
- Actual document count returned after thresholding.
- Total context tokens and retrieval latency.
- Rate of queries returning empty or containing only irrelevant results.

If using a reranker, vector search `topK` typically serves as the input candidate pool to the reranker. Distinguish `candidateK` from `finalK`: fetch enough candidates so the reranker can find strong evidence, then pass only a small number of reranked items into the prompt. Do not treat `candidateK` as the final document count sent to the LLM.

## 9. Tuning the similarity threshold

The threshold acts as an acceptance gate. Raising the threshold generally reduces returned document counts and can improve Precision; at the same time, Recall can drop if moderately scored yet useful passages are filtered out.

Sweep a range of thresholds on the tuning set, for example:

```text
threshold ∈ {0.00, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90}
```

Do not treat `0.70` or `0.80` as a universal cutoff. Good thresholds depend on embedding model, metric, corpus, chunk quality, language, query type, filters, and backend score normalization.

For each threshold:

1. Run retrieval with identical corpus snapshot, query set, and `topK`.
2. Record IDs, ranks, and scores of each document.
3. Apply the threshold using exact production semantics.
4. Compute Precision@k, Recall@k, MRR, nDCG@k, HitRate@k, and empty-result rate.
5. Analyze answerable queries and no-answer queries separately.
6. Check latency and context token budget.

If thresholding runs client-side after fetching `topK`, measure how many results survive filtering. A threshold that raises Precision while leaving most queries with 0–1 documents may fail RAG tasks needing multiple pieces of evidence.

## 10. Choosing thresholds by business objective

Do not tune thresholds by maximizing a single metric if that metric fails to reflect the cost of errors in your application.

| Objective | Priority metrics | Parameter selection strategy |
|---|---|---|
| Avoid missing critical evidence | Recall@k, HitRate@k | Pick sufficiently wide K; avoid overly high threshold |
| Concise results with low noise | Precision@k, nDCG@k | Raise threshold carefully; consider a reranker |
| Useful result appears early | MRR, nDCG@k | Improve ranking and pick appropriate K |
| Questions may be unanswerable | No-answer false-positive rate, precision | Calibrate threshold and abstention mechanism |
| Tight context token budget | Recall@k at `finalK`, tokens/query | Tune `candidateK` and `finalK` separately, drop redundant chunks |
| Multi-tenant or multi-document-type search | Per-filter-slice metrics | Tune per slice, ensure accurate filtering |

In RAG systems, teams often prioritize recall during candidate retrieval to avoid missing evidence, then apply reranking, deduplication, and context selection to preserve precision in the final list. However, when documents are sensitive or feeding wrong context carries high risk, prioritize precision and tighten no-answer controls.

## 11. Evaluating no-answer and abstention behavior

Vector search can always find a nearest vector even when the corpus contains no answer. Thus, “returning results” does not mean “having evidence.”

The evaluation set should include queries with no answer in the corpus. On this group, measure:

- Rate of returning at least one irrelevant document.
- Rate at which the threshold filters out all results.
- Rate at which the system still generates an answer despite lacking evidence.
- Rate of proper refusal or fallback to clarification requests.

You can define `NoAnswerFalsePositiveRate` as the number of no-answer queries returning at least one document above the threshold divided by total no-answer queries. `CorrectAbstentionRate` is the number of no-answer queries returning an empty list where the system does not generate an unsupported answer divided by total no-answer queries. Lock these definitions in reports so benchmarks follow the same convention.

Thresholds can assist abstention decisions, but they are neither an authorization mechanism nor a fact-checking tool. Applications must define clearly when to reply “no sufficiently relevant documents found,” when to ask the user for clarification, and when to route to another data source.

## 12. Notes on metadata filters

Retrieval quality must be evaluated under production-like filter conditions. For example, a query from tenant `acme` must search only documents that tenant is allowed to read. Evaluating over an unfiltered corpus can show high metrics while production fails to return results once ACL/tenant filters apply.

Report metrics broken down by slice:

- Tenant or permission group.
- Document type and effective status.
- Short/long queries, Vietnamese/multilingual queries.
- Old/new sources and short/long chunks.
- Single-evidence, multi-evidence, and no-answer queries.

Broken or overly strict filters can depress Recall even with a strong embedding model. Separate metadata/filter defects from vector ranking issues during analysis.

## 13. Using SearchRequest in Spring AI

Spring AI provides `SearchRequest` to control `topK`, `similarityThreshold`, and metadata filters. Example:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.stereotype.Service;

@Service
public class EvaluatedRetrievalService {

    private final VectorStore vectorStore;

    public EvaluatedRetrievalService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> retrieve(
            String query,
            int topK,
            double threshold,
            String tenantId) {

        FilterExpressionBuilder b = new FilterExpressionBuilder();
        Filter.Expression tenantFilter = b.eq("tenantId", tenantId).build();

        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(topK)
            .similarityThreshold(threshold)
            .filterExpression(tenantFilter)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

The example illustrates retrieval parameters. In production, the tenant value must come from an authenticated principal; `FilterExpressionBuilder` builds typed expressions instead of concatenating untrusted input directly into filter strings.

`SearchRequest` currently defines `DEFAULT_TOP_K = 4`, `SIMILARITY_THRESHOLD_ACCEPT_ALL = 0.0`, and builder method `similarityThresholdAll()` to disable thresholding. Set values explicitly in benchmarks so runs stay reproducible and do not depend on defaults that may change across versions.

## 14. Collecting scores and results for evaluation

`Document.getScore()` returns the relevance score when provided by the vector store. The value may be null; do not coerce null to 0 silently, as doing so skews metrics and score-distribution analysis.

```java
List<Document> documents = vectorStore.similaritySearch(request);

for (int rank = 0; rank < documents.size(); rank++) {
    Document document = documents.get(rank);
    Double score = document.getScore();

    System.out.printf(
        "rank=%d id=%s score=%s%n",
        rank + 1,
        document.getId(),
        score == null ? "unavailable" : score
    );
}
```

Benchmark logs should store `queryId`, `corpusVersion`, `embeddingModel`, `vectorStore`, metric, `topK`, threshold, filter version, document IDs, ranks, scores, latency, and token counts. You do not need to log full sensitive document content; rely on IDs and snapshot references so authorized reviewers can inspect exact evidence.

## 15. Distinguishing retrieval quality from answer quality

Retrieval metrics measure whether the right evidence is found and ranked well. They do not directly measure whether the LLM's answer is accurate or properly cited.

Evaluate across two layers:

| Layer | Question | Example metrics |
|---|---|---|
| Retrieval | Were the right chunks found and ranked appropriately? | Recall@k, Precision@k, MRR, nDCG@k |
| Generation | Is the answer supported by context and does it answer the question? | Faithfulness, answer relevance, citation correctness, task success |

If retrieval is strong yet answers fail, inspect prompts, context formatting, context truncation, and the generation model. If answers fail due to missing evidence, inspect retrieval first. Never substitute answer-level scores for retrieval metrics.

## 16. Reranking and final context selection

When vector search achieves good Recall@k but nDCG or Precision falls short, add a reranker. Vector search gathers a broad candidate pool; the reranker reads the query alongside each candidate and re-scores relevance in greater detail.

An illustrative pipeline:

```mermaid
flowchart TD
    A[Query] --> B[Vector search: candidateK]
    B --> C[Metadata/ACL filter]
    C --> D[Reranker]
    D --> E[Deduplicate and select finalK]
    E --> F[Context token budget]
    F --> G[LLM generation]
    G --> H[Answer + citations]
```

Evaluate each stage independently:

- Candidate retrieval: Recall@`candidateK`.
- Reranker: nDCG@`finalK`, MRR, and Precision@`finalK`.
- Context selection: token count, duplication rate, evidence coverage.
- Generation: faithfulness and citation correctness.

If `candidateK` is too small, the reranker cannot recover omitted documents. If `finalK` is too large, context can become noisy or get truncated by the token budget.

## 17. Benchmarking and tuning workflow

A reproducible workflow:

1. Freeze corpus snapshot, parser/chunker version, embedding model, and vector index configuration.
2. Select representative evaluation queries, including no-answer and filtered groups.
3. Finalize qrels and the relevance rubric.
4. Run a baseline with threshold `0.0` across several `topK` values.
5. Compute Recall@k, Precision@k, HitRate@k, MRR, and nDCG@k.
6. Sweep thresholds at fixed `topK` values and record post-filter result counts.
7. Pick candidate configurations along the Pareto frontier balancing recall, precision, latency, and token cost.
8. Validate configurations on the validation set and inspect query slices.
9. Run the test holdout set once after locking the configuration.
10. Deploy to staging, compare against the production baseline, and monitor empty-result queries.
11. Archive results, qrels, parameters, and model versions for future reproducibility.

Do not blindly pick the configuration with the highest nDCG if it pushes latency or token cost over budget. Use the Pareto frontier to identify options not strictly dominated across all criteria.

## 18. Example experiment matrix

Suppose you are testing three `topK` values and four thresholds. A results table might look like:

| topK | Threshold | Recall@k | Precision@k | nDCG@k | Empty rate | p95 latency |
|---:|---:|---:|---:|---:|---:|---:|
| 5 | 0.00 | 0.71 | 0.62 | 0.68 | 0.0% | 42 ms |
| 5 | 0.70 | 0.59 | 0.79 | 0.72 | 14.0% | 43 ms |
| 10 | 0.00 | 0.86 | 0.48 | 0.73 | 0.0% | 48 ms |
| 10 | 0.70 | 0.76 | 0.72 | 0.81 | 8.0% | 49 ms |
| 20 | 0.00 | 0.94 | 0.31 | 0.75 | 0.0% | 61 ms |
| 20 | 0.70 | 0.84 | 0.65 | 0.83 | 4.0% | 62 ms |

Figures in this table are illustrative examples explaining how to read results, not benchmarks for any specific provider or vector store. `topK=20`, threshold `0.70` might look attractive if recall and nDCG are prioritized, yet token cost and the actual count of documents entering context must be checked before deciding.

## 19. Post-deployment monitoring

After selecting a configuration, monitor metrics over time to catch drift:

- Rate of queries returning at least one result.
- Average and per-query distribution of returned document counts.
- Score distributions of accepted and rejected results.
- Rate of queries hitting the `topK` ceiling.
- p50/p95/p99 latency of vector search and reranker.
- Average context token count.
- Rate at which users open/click sources, rate helpfulness, or re-ask questions.
- Periodic offline metrics on a fixed golden set.

If score distributions shift after updating embedding models, chunkers, corpora, or indexes, old thresholds may no longer hold. Do not automatically raise or lower thresholds just because mean scores moved; rerun the golden set to determine whether the shift stems from ranking, corpus, filters, or normalization.

## 20. Common pitfalls

| Pitfall | Consequence | Mitigation |
|---|---|---|
| Choosing `topK` by guesswork | Misses evidence or floods prompt with chunks | Benchmark multiple K values against qrels |
| Using one threshold across models/stores | Scores lack shared scale and semantics | Recalibrate per model, metric, and backend |
| Treating scores as probabilities | Misinterprets confidence | Treat scores as ranking signals, not probabilities |
| High threshold with small `topK` | Empty or incomplete result lists | Sweep K and threshold together |
| Evaluating only Precision | Misses undiscovered relevant documents | Report Recall and ranking metrics too |
| Evaluating only HitRate | A single lucky hit alongside noise counts as success | Combine Precision, Recall, MRR, and nDCG |
| Omitting no-answer queries | Retriever always returns nearest docs without evidence | Add unanswerable queries and measure false positives |
| Incomplete qrels | Metrics misjudge configurations | Review independently and maintain versioned qrels |
| Ignoring production filters | High offline metrics, missing production results | Apply exact tenant/ACL/filters in benchmarks |
| Mixing retrieval and answer metrics | Cannot isolate failing layer | Measure retrieval and generation separately |

## 21. Tuning checklist

- [ ] Corpus snapshot and embedding model are locked for each benchmark run.
- [ ] Evaluation set includes representative, hard, and no-answer queries.
- [ ] Qrels have a clear rubric and independent review.
- [ ] Measured Precision@k, Recall@k, HitRate@k, MRR, and nDCG@k.
- [ ] Swept multiple `topK` values.
- [ ] Swept thresholds and recorded surviving result counts after filtering.
- [ ] Analyzed score distributions across relevance grades.
- [ ] Evaluated separately by tenant, metadata filter, and query group.
- [ ] Measured latency, context token cost, and empty-result rate.
- [ ] Separated `candidateK` and `finalK` if a reranker is used.
- [ ] Verified configuration on validation and holdout sets.
- [ ] Versioned golden set, qrels, parameters, and outputs for regression testing.

## 22. Conclusion

`topK` governs result list breadth; `similarityThreshold` sets the minimum accepted score. Both must be calibrated with labeled evaluation data containing representative queries and unanswerable cases. Precision@k and Recall@k measure quality and coverage; MRR and nDCG@k assess ranking; HitRate@k checks whether at least one piece of evidence is found. In Spring AI, `SearchRequest` exposes both parameters alongside metadata filters, though thresholding happens as post-processing and scores are not probabilities. Benchmark multiple K/threshold combinations, slice by query group, balance retrieval quality against latency and token budget, and lock your configuration on a holdout set before deploying.

## Official references

- [Spring AI Vector Store API — SearchRequest, topK and similarity threshold](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/rag/vector-store/index.html)
- [Spring AI SearchRequest API 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/SearchRequest.html)
- [Spring AI SearchRequest.Builder API](https://docs.spring.io/spring-ai/docs/2.1.0-M1/api/org/springframework/ai/vectorstore/SearchRequest.Builder.html)
- [Spring AI Document API — getScore](https://docs.spring.io/spring-ai/docs/2.1.0-M1/api/org/springframework/ai/document/Document.html)
- [Microsoft Research — Fundamentals of Text Retrieval](https://www.microsoft.com/en-us/research/wp-content/uploads/2017/06/fntir2018-neuralir-mitra.pdf)
- [Microsoft Learn — Evaluate AI Search Retrieval Quality](https://learn.microsoft.com/en-us/azure/databricks/ai-search/retrieval-quality-eval)
